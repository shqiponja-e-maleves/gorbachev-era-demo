"""LLM directive trajectory forecasts with a local execution boundary.

This module lets an LLM forecast political trajectories without granting it
write access to simulation state. Forecasts are converted into display and
attention hints only; numeric flows and committed state remain engine-owned.
"""

from __future__ import annotations

import hashlib
import json
import time
import urllib.error
import urllib.request
from copy import deepcopy
from datetime import datetime

try:
    from .config import llm_forecast_weight_config
    from .forbidden_field_guard import FORBIDDEN_FIELD_KEYS, guard_llm_payload, stable_digest, structured_rejection
    from .llm_gateway import route_llm_output
    from .secrets import load_secret_config, provider_profile, redact_secret
except ImportError:
    from config import llm_forecast_weight_config
    from forbidden_field_guard import FORBIDDEN_FIELD_KEYS, guard_llm_payload, stable_digest, structured_rejection
    from llm_gateway import route_llm_output
    from secrets import load_secret_config, provider_profile, redact_secret


FORECAST_PROMPT_VERSION = "directive-trajectory-forecast-v1"
FORECAST_SCHEMA_VERSION = "forecast_v1"
FORECAST_OUTPUT_KIND = "directive_trajectory_forecast"

FORECAST_FORBIDDEN_FIELDS = set(FORBIDDEN_FIELD_KEYS) | {
    "MonthlyCandidateJSON",
    "frontend_projection_candidate",
    "backend_state",
    "engine_state",
    "conservation",
    "modifier",
}

ALLOWED_RESPONSE_TYPES = {
    "approve",
    "approve_with_conditions",
    "return_for_revision",
    "reject",
    "force_through",
    "defer",
    "delegate",
    "request_more_evidence",
}
ALLOWED_HINT_TYPES = {
    "route_inference",
    "response_forecast",
    "political_system_response",
    "agenda_recommendation",
    "mechanism_gap_hint",
    "risk_badge",
}
ALLOWED_CONFIDENCE = {"low", "medium", "high"}
ALLOWED_RISK = {"low", "medium", "high", "extreme"}
ALLOWED_STANCE = {"support", "conditional_support", "resist", "delay", "split", "unknown"}
ALLOWED_TARGET_TYPES = {"directive", "document_scheme", "agenda_item"}
ALLOWED_EXECUTION_LEVELS = {"P0 display_only", "P1 attention_routing", "P2 input_hint", "P3 adjudicated_input_candidate", "P4 forbidden"}
ALLOWED_DIRECTION = {"increase", "decrease", "mixed", "unknown"}
ALLOWED_LAG = {"immediate", "three_month", "annual", "unknown"}
ALLOWED_USE = {"exploratory", "draft", "needs_local_validation"}


def _utc_now():
    return datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


def _safe_json(value, limit=16000):
    text = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    if len(text) <= limit:
        return text
    return text[:limit] + "...<truncated>"


def stable_json_digest(value, length=16):
    text = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:length]


def _clean_text(value, limit=220):
    text = str(value or "").replace("\r", " ").replace("\n", " ").strip()
    while "  " in text:
        text = text.replace("  ", " ")
    return text[:limit]


def _doc_id(doc):
    return str(doc.get("document_id") or doc.get("doc_id") or doc.get("id") or "")


def _event_id(event):
    return str(event.get("event_id") or event.get("id") or "")


def _candidate_month(candidate):
    return str((candidate or {}).get("month_id") or (candidate or {}).get("month") or "M00")


def _timeline_id(candidate):
    hidden = (candidate or {}).get("hidden_backend") or {}
    return str((candidate or {}).get("timeline_id") or hidden.get("timeline_id") or "main")


def _directive_id(directive):
    if not isinstance(directive, dict):
        return ""
    return str(directive.get("directive_id") or directive.get("source_directive_id") or "")


def _directive_text(directive):
    if not isinstance(directive, dict):
        return ""
    return _clean_text(directive.get("raw_text") or directive.get("text") or directive.get("directive_text") or "", 800)


def _route_vector_from_directive(directive):
    text = _directive_text(directive)
    route = {
        "approval_bias": 0,
        "conditionality_bias": 0,
        "delay_bias": 0,
        "force_bias": 0,
        "evidence_bias": 0,
    }
    if any(term in text for term in ("同意", "批准", "照办", "试行")):
        route["approval_bias"] += 1
    if any(term in text for term in ("但", "须", "条件", "会同", "细则", "复查")):
        route["conditionality_bias"] += 1
    if any(term in text for term in ("暂不", "缓", "再议", "延期")):
        route["delay_bias"] += 1
    if any(term in text for term in ("强制", "立即", "必须", "一律")):
        route["force_bias"] += 1
    if any(term in text for term in ("材料", "证据", "评估", "报告")):
        route["evidence_bias"] += 1
    return route


def _current_pressure_summary(candidate):
    state_delta = (candidate or {}).get("state_delta") or {}
    hard = (candidate or {}).get("hard_state_candidate") or {}
    review_queue = state_delta.get("review_queue") or []
    crisis = hard.get("crisis_state") or state_delta.get("crisis_state") or {}
    return {
        "historical_pressure_sources": [_clean_text(row.get("item") or row, 120) for row in review_queue[:4] if row],
        "top_risks": [_clean_text(row.get("risk") or row.get("item") or row, 120) for row in review_queue[:4] if isinstance(row, dict)],
        "politburo_resistance_summary": (state_delta.get("politburo_vote_snapshot") or {}).get("public_summary") or {},
        "fiscal_material_constraints": {
            "fiscal_pressure_label": _clean_text((state_delta.get("fiscal_driver") or {}).get("public_label") or ""),
            "material_pressure_label": _clean_text((state_delta.get("operation_material") or {}).get("public_label") or ""),
        },
        "republic_pressure_summary": _clean_text((state_delta.get("republic_aggregate_summary") or {}).get("public_line") or ""),
        "military_security_summary": _clean_text((crisis or {}).get("public_line") or ""),
    }


def _agenda_items(candidate):
    state_delta = (candidate or {}).get("state_delta") or {}
    review_queue = state_delta.get("review_queue") or []
    items = []
    for index, row in enumerate(review_queue[:5]):
        if isinstance(row, dict):
            title = row.get("item") or row.get("title") or "复核事项"
        else:
            title = row
        items.append(
            {
                "agenda_id": "agenda_%02d" % (index + 1),
                "title": _clean_text(title, 120),
                "source": "local_review_queue",
            }
        )
    documents = (candidate or {}).get("documents") or []
    for doc in documents[: max(0, 5 - len(items))]:
        doc_id = _doc_id(doc)
        items.append(
            {
                "agenda_id": doc_id or "agenda_doc_%02d" % (len(items) + 1),
                "title": _clean_text(doc.get("title") or "本月文件"),
                "source": "document_scheme",
            }
        )
    return items


def _document_schemes(candidate):
    schemes = []
    for doc in ((candidate or {}).get("documents") or [])[:8]:
        doc_id = _doc_id(doc)
        schemes.append(
            {
                "target_id": doc_id,
                "doc_id": doc_id,
                "title": _clean_text(doc.get("title") or "本月文件"),
                "issuer": _clean_text(doc.get("issuer") or doc.get("receiving_agency") or ""),
                "topic": _clean_text(doc.get("topic") or doc.get("basic_content") or ""),
                "secretariat_advice": _clean_text(doc.get("secretariat_advice") or doc.get("recommended_plan") or ""),
                "status": _clean_text(doc.get("status") or ""),
            }
        )
    return schemes


def build_forecast_request(candidate, directive=None, previous_state=None):
    """Build a small safe request; never include the full candidate."""
    month = _candidate_month(candidate)
    timeline_id = _timeline_id(candidate)
    directive_digest = stable_json_digest(
        {
            "directive_id": _directive_id(directive),
            "text": _directive_text(directive),
            "month": month,
            "timeline_id": timeline_id,
        }
    )
    recent_directives = []
    if isinstance(directive, dict) and _directive_text(directive):
        recent_directives.append(
            {
                "directive_id": _directive_id(directive) or "current_directive",
                "source_type": directive.get("source_type") or "player_submitted_directive",
                "text_summary": _directive_text(directive),
                "digest": directive_digest,
            }
        )
    context_docs = _document_schemes(candidate)
    context_events = [
        {
            "event_id": _event_id(event),
            "title": _clean_text(event.get("title") or event.get("summary") or "本月事件"),
            "event_type": _clean_text(event.get("event_type") or ""),
        }
        for event in ((candidate or {}).get("events") or [])[:6]
        if isinstance(event, dict)
    ]
    return {
        "request_kind": "DirectiveTrajectoryForecastRequest",
        "prompt_version": FORECAST_PROMPT_VERSION,
        "month": month,
        "timeline_id": timeline_id,
        "player_history_summary": {
            "recent_directives": recent_directives,
            "route_vector": _route_vector_from_directive(directive),
            "recent_response_patterns": [],
            "forced_order_count_last_6_months": 0,
            "frequent_added_conditions": [],
        },
        "current_pressure_summary": _current_pressure_summary(candidate),
        "candidate_agenda_items": _agenda_items(candidate),
        "candidate_document_schemes": context_docs,
        "candidate_event_schemes": context_events,
        "allowed_response_types": sorted(ALLOWED_RESPONSE_TYPES),
        "allowed_hint_types": sorted(ALLOWED_HINT_TYPES),
        "forbidden_fields": sorted(FORECAST_FORBIDDEN_FIELDS),
        "weights_policy": llm_forecast_weight_config(),
        "required_output_contract": _forecast_output_contract(),
        "minimal_valid_example": _minimal_valid_forecast_example(month, timeline_id),
    }


def _forecast_output_contract():
    return {
        "root_required": [
            "llm_output_kind",
            "schema_version",
            "month",
            "timeline_id",
            "player_route_inference",
            "likely_player_responses",
            "agenda_recommendations",
            "political_system_response_forecasts",
            "mechanism_gap_hints",
            "forecast_limitations",
            "contains_state_fields",
        ],
        "llm_output_kind": FORECAST_OUTPUT_KIND,
        "schema_version": FORECAST_SCHEMA_VERSION,
        "contains_state_fields": False,
        "response_enum": sorted(ALLOWED_RESPONSE_TYPES),
        "target_type_enum": sorted(ALLOWED_TARGET_TYPES),
        "confidence_enum": sorted(ALLOWED_CONFIDENCE),
        "risk_enum": sorted(ALLOWED_RISK),
        "stance_enum": sorted(ALLOWED_STANCE),
        "required_note": "Use exact enum strings. Do not translate enum values. Empty arrays are valid if uncertain.",
    }


def _minimal_valid_forecast_example(month, timeline_id):
    return {
        "llm_output_kind": FORECAST_OUTPUT_KIND,
        "schema_version": FORECAST_SCHEMA_VERSION,
        "month": month,
        "timeline_id": timeline_id,
        "player_route_inference": {
            "dominant_route": "mixed",
            "secondary_routes": [],
            "route_shift": "stable",
            "confidence": "medium",
            "evidence_directive_ids": [],
        },
        "likely_player_responses": [],
        "agenda_recommendations": [],
        "political_system_response_forecasts": [],
        "mechanism_gap_hints": [],
        "forecast_limitations": [],
        "contains_state_fields": False,
    }


def _strip_json_fence(value):
    text = str(value or "").strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].strip().startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return text


def parse_forecast_response_text(text):
    cleaned = _strip_json_fence(text)
    decoder = json.JSONDecoder()
    for index, char in enumerate(cleaned):
        if char != "{":
            continue
        try:
            parsed, _ = decoder.raw_decode(cleaned[index:])
        except Exception:
            continue
        if isinstance(parsed, dict):
            return parsed
    raise RuntimeError("model response is not a ForecastResponse JSON object")


def normalize_forecast_response_enums(response):
    if not isinstance(response, dict):
        return response
    result = deepcopy(response)
    route = result.get("player_route_inference") or {}
    if isinstance(route, dict):
        route["confidence"] = _enum_confidence(route.get("confidence"))
    for row in result.get("likely_player_responses") or []:
        if not isinstance(row, dict):
            continue
        row["target_type"] = _enum_target_type(row.get("target_type"))
        row["most_likely_response"] = _enum_response(row.get("most_likely_response"))
        row["confidence"] = _enum_confidence(row.get("confidence"))
        distribution = row.get("predicted_response_distribution") or {}
        if isinstance(distribution, dict):
            normalized = {}
            for key, value in distribution.items():
                normalized[_enum_response_key(key)] = _enum_probability(value)
            row["predicted_response_distribution"] = normalized
    for row in result.get("agenda_recommendations") or []:
        if isinstance(row, dict):
            row["predicted_player_fit"] = _enum_confidence(row.get("predicted_player_fit"))
            row["risk_badge"] = _enum_risk(row.get("risk_badge"))
    for row in result.get("political_system_response_forecasts") or []:
        if isinstance(row, dict):
            row["stance"] = _enum_stance(row.get("stance"))
            row["risk_level"] = _enum_risk(row.get("risk_level"))
            row["confidence"] = _enum_confidence(row.get("confidence"))
    for row in result.get("mechanism_gap_hints") or []:
        if isinstance(row, dict):
            row["allowed_use"] = _enum_allowed_use(row.get("allowed_use"))
            for field_row in row.get("affected_fields_directional") or []:
                if isinstance(field_row, dict):
                    field_row["direction"] = _enum_direction(field_row.get("direction"))
                    field_row["lag_hint"] = _enum_lag(field_row.get("lag_hint"))
    if "contains_state_fields" not in result:
        result["contains_state_fields"] = False
    return result


def _norm(value):
    return str(value or "").strip().lower().replace("-", "_").replace(" ", "_")


def _enum_confidence(value):
    norm = _norm(value)
    if norm in {"high", "较高", "高", "likely", "very_likely"}:
        return "high"
    if norm in {"low", "较低", "低", "unlikely"}:
        return "low"
    return "medium"


def _enum_risk(value):
    norm = _norm(value)
    if norm in {"extreme", "极高", "very_high"}:
        return "extreme"
    if norm in {"high", "较高", "高"}:
        return "high"
    if norm in {"low", "较低", "低"}:
        return "low"
    return "medium"


def _enum_target_type(value):
    norm = _norm(value)
    aliases = {"document": "document_scheme", "policy_file": "document_scheme", "agenda": "agenda_item", "review": "review_item"}
    target = aliases.get(norm, norm)
    return target if target in ALLOWED_TARGET_TYPES else "document_scheme"


def _enum_response(value):
    norm = _norm(value)
    aliases = {
        "conditional_approval": "approve_with_conditions",
        "approve_conditionally": "approve_with_conditions",
        "approve_with_condition": "approve_with_conditions",
        "revision": "return_for_revision",
        "revise": "return_for_revision",
        "request_revision": "return_for_revision",
        "postpone": "defer",
        "delay": "defer",
        "ask_more_evidence": "request_more_evidence",
    }
    return aliases.get(norm, norm if norm in ALLOWED_RESPONSE_TYPES else "approve_with_conditions")


def _enum_response_key(value):
    response = _enum_response(value)
    return response if response in ALLOWED_RESPONSE_TYPES else "request_more_evidence"


def _enum_probability(value):
    try:
        number = float(value)
        if number < 0:
            return 0.0
        if number > 1:
            return 1.0
        return number
    except (TypeError, ValueError):
        return {"low": 0.15, "medium": 0.45, "high": 0.7}.get(_enum_confidence(value), 0.35)


def _enum_stance(value):
    norm = _norm(value)
    aliases = {"conditional": "conditional_support", "oppose": "resist", "resistance": "resist", "revision": "delay"}
    return aliases.get(norm, norm if norm in ALLOWED_STANCE else "unknown")


def _enum_allowed_use(value):
    norm = _norm(value)
    aliases = {"validation": "needs_local_validation", "local_validation": "needs_local_validation", "explore": "exploratory"}
    return aliases.get(norm, norm if norm in ALLOWED_USE else "needs_local_validation")


def _enum_direction(value):
    norm = _norm(value)
    aliases = {"up": "increase", "down": "decrease", "positive": "increase", "negative": "decrease"}
    return aliases.get(norm, norm if norm in ALLOWED_DIRECTION else "unknown")


def _enum_lag(value):
    norm = _norm(value)
    aliases = {"one_to_three_months": "three_month", "three_months": "three_month", "short_term": "three_month"}
    return aliases.get(norm, norm if norm in ALLOWED_LAG else "unknown")


def _extract_text(response_payload):
    if isinstance(response_payload, dict) and isinstance(response_payload.get("output_text"), str):
        return response_payload.get("output_text") or ""
    if not isinstance(response_payload, dict):
        return str(response_payload or "")
    choices = response_payload.get("choices") or []
    if choices:
        content = ((choices[0] or {}).get("message") or {}).get("content")
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            return "".join(str(row.get("text") or row.get("content") or "") for row in content if isinstance(row, dict))
    parts = []
    for item in response_payload.get("output") or []:
        for content in item.get("content") or []:
            if isinstance(content, dict):
                if content.get("type") == "refusal" or content.get("refusal"):
                    raise RuntimeError("model refused ForecastRequest")
                parts.append(str(content.get("text") or ""))
    return "".join(parts)


def _forecast_request_body(config, forecast_request):
    profile = provider_profile(config.get("provider"))
    model = config.get("primary_model") or profile.get("default_model")
    effort = config.get("reasoning_effort") or profile.get("reasoning_effort") or "medium"
    instructions = (
        "You are DirectiveTrajectoryForecaster for a deterministic political simulation. "
        "Forecast political trajectories, likely player responses, agenda pressure, and political system reactions. "
        "Return exactly one ForecastResponse JSON object with llm_output_kind='directive_trajectory_forecast' and schema_version='forecast_v1'. "
        "Use the exact root keys in required_output_contract; do not return a simplified wrapper, alternate schema, markdown, or prose-only summary. "
        "month and timeline_id must exactly match the request. contains_state_fields must be false. "
        "All enum values must be copied exactly from required_output_contract. Do not translate enum values into Chinese. "
        "If enum compliance is uncertain, return the minimal_valid_example shape with empty arrays. "
        "You are not generating simulation state. Never output MonthlyCandidateJSON, candidate, numeric_flows, indicators, "
        "hard_state, hidden_backend, committed_state, old_value, new_value, delta, exact_delta, modifier, validation_result, "
        "conservation, frontend_projection_candidate, backend_state, or engine_state. "
        "Forecasts become local hints only; local code adjudicates and calculates consequences. "
        "Do not include chain-of-thought; reasoning_summary must be concise political explanation."
    )
    prompt_text = _safe_json(forecast_request, limit=50000)
    if config.get("api_style") == "responses":
        return {
            "model": model,
            "instructions": instructions,
            "input": prompt_text,
            "reasoning": {"effort": effort},
            "text": {"format": {"type": "json_object"}},
            "max_output_tokens": 3500,
        }
    return {
        "model": model,
        "messages": [
            {"role": "system", "content": instructions},
            {"role": "user", "content": prompt_text},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.2,
        "max_tokens": 3500,
    }


def call_forecast_llm(forecast_request, *, retries=1):
    config = load_secret_config()
    profile = provider_profile(config.get("provider"))
    api_key = config.get("openai_api_key") or ""
    if not api_key:
        raise RuntimeError("directive trajectory forecaster has no configured API key")
    body = _forecast_request_body(config, forecast_request)
    request_bytes = json.dumps(body, ensure_ascii=False).encode("utf-8")
    call_log = {
        "phase": "directive_trajectory_forecast",
        "month": forecast_request.get("month"),
        "timeline_id": forecast_request.get("timeline_id"),
        "prompt_version": FORECAST_PROMPT_VERSION,
        "provider": config.get("provider"),
        "model": config.get("primary_model") or profile.get("default_model"),
        "api_style": config.get("api_style"),
        "request_bytes": len(request_bytes),
        "attempts": [],
    }
    last_error = None
    for attempt in range(int(retries) + 1):
        started_at = _utc_now()
        request = urllib.request.Request(
            profile["api_url"],
            data=request_bytes,
            headers={"Content-Type": "application/json", "Authorization": "Bearer %s" % api_key},
            method="POST",
        )
        try:
            timeout_seconds = max(int(config.get("timeout_seconds") or 240), 240)
            with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
                response_payload = json.loads(response.read().decode("utf-8"))
            text = _extract_text(response_payload)
            parsed = normalize_forecast_response_enums(parse_forecast_response_text(text))
            call_log["attempts"].append(
                {
                    "attempt": attempt + 1,
                    "started_at": started_at,
                    "finished_at": _utc_now(),
                    "ok": True,
                    "response_id": response_payload.get("id") if isinstance(response_payload, dict) else "",
                    "response_length": len(text or ""),
                }
            )
            parsed["_forecast_call_log"] = call_log
            return parsed
        except urllib.error.HTTPError as exc:
            try:
                safe_error = redact_secret(exc.read().decode("utf-8", errors="replace")[:1200], api_key)
            except Exception:
                safe_error = redact_secret(str(exc), api_key)
            last_error = RuntimeError("forecast HTTP %s: %s" % (getattr(exc, "code", ""), safe_error))
        except (urllib.error.URLError, TimeoutError, OSError, ValueError, RuntimeError, json.JSONDecodeError) as exc:
            last_error = RuntimeError(redact_secret(str(exc), api_key))
        call_log["attempts"].append(
            {
                "attempt": attempt + 1,
                "started_at": started_at,
                "finished_at": _utc_now(),
                "ok": False,
                "safe_error": str(last_error),
            }
        )
        if attempt < int(retries):
            time.sleep(min(2.0, 0.5 * (2 ** attempt)))
    raise last_error or RuntimeError("directive trajectory forecast failed")


def _validation_report(accepted, failures, *, response=None, request=None):
    guard = guard_llm_payload(
        response or {},
        context="directive_trajectory_forecast",
        output_type="ForecastResponse",
        forbidden_keys=FORECAST_FORBIDDEN_FIELDS,
    )
    return {
        "validator": "ForecastValidator",
        "version": 1,
        "accepted": bool(accepted and guard.get("accepted")),
        "failures": sorted(set(failures + ([] if guard.get("accepted") else ["forbidden_fields_present"]))),
        "guard_report": guard,
        "forecast_digest": stable_json_digest(response or {}),
        "request_digest": stable_json_digest(request or {}),
    }


def validate_forecast_response(response, request=None):
    failures = []
    if not isinstance(response, dict):
        return _validation_report(False, ["response_not_object"], response={}, request=request)
    gateway_report = route_llm_output(
        response,
        expected_kind=FORECAST_OUTPUT_KIND,
        context="directive_trajectory_forecast",
    )
    if not gateway_report.get("accepted"):
        failures.append("llm_gateway_rejected:%s" % gateway_report.get("reason"))
    guard = guard_llm_payload(
        response,
        context="directive_trajectory_forecast",
        output_type="ForecastResponse",
        forbidden_keys=FORECAST_FORBIDDEN_FIELDS,
    )
    if not guard.get("accepted"):
        failures.append("forbidden_fields_present")
    if response.get("llm_output_kind") != FORECAST_OUTPUT_KIND:
        failures.append("wrong_llm_output_kind")
    if response.get("schema_version") != FORECAST_SCHEMA_VERSION:
        failures.append("wrong_schema_version")
    if request:
        if response.get("month") != request.get("month"):
            failures.append("month_mismatch")
        if response.get("timeline_id") != request.get("timeline_id"):
            failures.append("timeline_mismatch")
    if response.get("contains_state_fields") is not False:
        failures.append("contains_state_fields_not_false")
    route = response.get("player_route_inference") or {}
    if not isinstance(route, dict):
        failures.append("route_inference_not_object")
    elif route.get("confidence") not in ALLOWED_CONFIDENCE:
        failures.append("route_confidence_invalid")
    for index, row in enumerate(response.get("likely_player_responses") or []):
        if not isinstance(row, dict):
            failures.append("likely_player_responses[%d]_not_object" % index)
            continue
        if row.get("target_type") not in ALLOWED_TARGET_TYPES:
            failures.append("likely_player_responses[%d]_target_type_invalid" % index)
        if row.get("most_likely_response") not in ALLOWED_RESPONSE_TYPES:
            failures.append("likely_player_responses[%d]_most_likely_response_invalid" % index)
        if row.get("confidence") not in ALLOWED_CONFIDENCE:
            failures.append("likely_player_responses[%d]_confidence_invalid" % index)
        distribution = row.get("predicted_response_distribution") or {}
        if not isinstance(distribution, dict):
            failures.append("likely_player_responses[%d]_distribution_not_object" % index)
        else:
            for key, value in distribution.items():
                if key not in ALLOWED_RESPONSE_TYPES:
                    failures.append("likely_player_responses[%d]_distribution_key_invalid:%s" % (index, key))
                try:
                    number = float(value)
                except (TypeError, ValueError):
                    failures.append("likely_player_responses[%d]_distribution_value_invalid:%s" % (index, key))
                    continue
                if number < 0.0 or number > 1.0:
                    failures.append("likely_player_responses[%d]_distribution_value_out_of_range:%s" % (index, key))
    for index, row in enumerate(response.get("agenda_recommendations") or []):
        if not isinstance(row, dict):
            failures.append("agenda_recommendations[%d]_not_object" % index)
            continue
        if row.get("predicted_player_fit") not in ALLOWED_CONFIDENCE:
            failures.append("agenda_recommendations[%d]_fit_invalid" % index)
        if row.get("risk_badge") not in ALLOWED_RISK:
            failures.append("agenda_recommendations[%d]_risk_invalid" % index)
    for index, row in enumerate(response.get("political_system_response_forecasts") or []):
        if not isinstance(row, dict):
            failures.append("political_system_response_forecasts[%d]_not_object" % index)
            continue
        if row.get("stance") not in ALLOWED_STANCE:
            failures.append("political_system_response_forecasts[%d]_stance_invalid" % index)
        if row.get("risk_level") not in ALLOWED_RISK:
            failures.append("political_system_response_forecasts[%d]_risk_invalid" % index)
        if row.get("confidence") not in ALLOWED_CONFIDENCE:
            failures.append("political_system_response_forecasts[%d]_confidence_invalid" % index)
    for index, row in enumerate(response.get("mechanism_gap_hints") or []):
        if not isinstance(row, dict):
            failures.append("mechanism_gap_hints[%d]_not_object" % index)
            continue
        if row.get("allowed_use") not in ALLOWED_USE:
            failures.append("mechanism_gap_hints[%d]_allowed_use_invalid" % index)
        for field_row in row.get("affected_fields_directional") or []:
            if not isinstance(field_row, dict):
                failures.append("mechanism_gap_hints[%d]_affected_field_not_object" % index)
                continue
            if field_row.get("direction") not in ALLOWED_DIRECTION:
                failures.append("mechanism_gap_hints[%d]_direction_invalid" % index)
            if field_row.get("lag_hint") not in ALLOWED_LAG:
                failures.append("mechanism_gap_hints[%d]_lag_invalid" % index)
    report = _validation_report(not failures, failures, response=response, request=request)
    report["gateway_report"] = gateway_report
    return report


def local_forecast_fallback(candidate, directive=None, request=None):
    request = request or build_forecast_request(candidate, directive)
    docs = request.get("candidate_document_schemes") or []
    agendas = request.get("candidate_agenda_items") or []
    likely = []
    for doc in docs[:3]:
        target_id = doc.get("target_id") or doc.get("doc_id") or "document_scheme"
        likely.append(
            {
                "target_id": target_id,
                "target_type": "document_scheme",
                "predicted_response_distribution": {
                    "approve": 0.25,
                    "approve_with_conditions": 0.45,
                    "return_for_revision": 0.1,
                    "reject": 0.05,
                    "force_through": 0.05,
                    "defer": 0.05,
                    "delegate": 0.03,
                    "request_more_evidence": 0.02,
                },
                "most_likely_response": "approve_with_conditions",
                "likely_added_conditions": ["要求承办机关补充执行细则"],
                "reasoning_summary": "本地模板按书记处程序预估：方案可进入阅批，但需附加执行约束。",
                "confidence": "medium",
            }
        )
    if not likely:
        likely.append(
            {
                "target_id": "monthly_agenda",
                "target_type": "agenda_item",
                "predicted_response_distribution": {
                    "approve": 0.2,
                    "approve_with_conditions": 0.4,
                    "return_for_revision": 0.1,
                    "reject": 0.05,
                    "force_through": 0.05,
                    "defer": 0.1,
                    "delegate": 0.05,
                    "request_more_evidence": 0.05,
                },
                "most_likely_response": "approve_with_conditions",
                "likely_added_conditions": ["保留复查入口"],
                "reasoning_summary": "缺少具体文件时，本地模板只生成保守预估。",
                "confidence": "low",
            }
        )
    agenda_recommendations = [
        {
            "agenda_id": item.get("agenda_id") or "agenda",
            "title": item.get("title") or "下月复核事项",
            "why_now": "本地审查队列显示该事项需要下月继续跟踪。",
            "suggested_options": ["列入书记处复核", "要求承办机关补充材料"],
            "predicted_player_fit": "medium",
            "risk_badge": "medium",
        }
        for item in agendas[:3]
    ]
    return {
        "llm_output_kind": FORECAST_OUTPUT_KIND,
        "schema_version": FORECAST_SCHEMA_VERSION,
        "month": request.get("month"),
        "timeline_id": request.get("timeline_id"),
        "player_route_inference": {
            "dominant_route": "conditional_reform",
            "secondary_routes": ["procedural_control"],
            "route_shift": "stable",
            "confidence": "medium",
            "evidence_directive_ids": [row.get("directive_id") for row in (request.get("player_history_summary") or {}).get("recent_directives") or [] if row.get("directive_id")],
        },
        "likely_player_responses": likely,
        "agenda_recommendations": agenda_recommendations,
        "political_system_response_forecasts": [
            {
                "target_id": likely[0].get("target_id"),
                "actor_group": "书记处与部长会议承办系统",
                "stance": "conditional_support",
                "likely_action": "要求细化执行边界并保留复查。",
                "risk_level": "medium",
                "reasoning_summary": "本地模板按制度承压与会签程序生成风险提示。",
                "confidence": "medium",
            }
        ],
        "mechanism_gap_hints": [],
        "forecast_limitations": ["本地模板未调用真实模型，仅提供保守路由。"],
        "contains_state_fields": False,
    }


def classify_forecast_execution(response):
    guard = guard_llm_payload(
        response,
        context="forecast_execution_boundary",
        output_type="ForecastResponse",
        forbidden_keys=FORECAST_FORBIDDEN_FIELDS,
    )
    if not guard.get("accepted"):
        return {
            "boundary": "ForecastExecutionBoundary",
            "decision": "reject",
            "max_level": "P4 forbidden",
            "levels": [],
            "guard_report": guard,
        }
    levels = []
    for row in response.get("likely_player_responses") or []:
        levels.append({"level": "P2 input_hint", "hint_type": "response_forecast", "target_id": row.get("target_id")})
    for row in response.get("agenda_recommendations") or []:
        levels.append({"level": "P1 attention_routing", "hint_type": "agenda_recommendation", "target_id": row.get("agenda_id")})
    for row in response.get("political_system_response_forecasts") or []:
        level = "P1 attention_routing" if row.get("risk_level") in {"high", "extreme"} else "P0 display_only"
        levels.append({"level": level, "hint_type": "political_system_response", "target_id": row.get("target_id")})
    for row in response.get("mechanism_gap_hints") or []:
        level = "P1 attention_routing" if row.get("allowed_use") == "needs_local_validation" else "P0 display_only"
        levels.append({"level": level, "hint_type": "mechanism_gap_hint", "target_id": row.get("mechanism_family_hint")})
    return {
        "boundary": "ForecastExecutionBoundary",
        "decision": "accept_as_hints",
        "max_level": "P2 input_hint" if any(row.get("level") == "P2 input_hint" for row in levels) else "P1 attention_routing",
        "levels": levels,
        "guard_report": guard,
    }


def compile_forecast_to_hints(response):
    boundary = classify_forecast_execution(response)
    if boundary.get("max_level") == "P4 forbidden":
        return [], boundary
    forecast_id = "FC-%s" % stable_json_digest(response)
    hints = []
    route = response.get("player_route_inference") or {}
    if isinstance(route, dict) and route:
        hints.append(
            {
                "hint_id": "FH-%s-route" % forecast_id[-8:],
                "source_forecast_id": forecast_id,
                "hint_type": "route_inference",
                "target_id": route.get("dominant_route") or "player_route",
                "risk_badge": "medium" if route.get("confidence") == "low" else "low",
                "predicted_response": route.get("route_shift") or "",
                "likely_added_conditions": [],
                "confidence": route.get("confidence") or "low",
                "may_affect": ["agenda_ordering", "front_report_badge", "local_adjudicator_attention", "review_queue"],
                "may_not_affect": ["numeric_flows", "indicators", "hard_state", "committed_state"],
                "execution_level": "P1 attention_routing",
                "reasoning_summary": "Forecast route inference only; local engine remains state authority.",
            }
        )
    for index, row in enumerate(response.get("likely_player_responses") or []):
        hints.append(
            {
                "hint_id": "FH-%s-%02d" % (forecast_id[-8:], len(hints) + 1),
                "source_forecast_id": forecast_id,
                "hint_type": "proposed_directive_execution_forecast",
                "target_id": row.get("target_id") or "unknown_target",
                "risk_badge": _risk_from_response(row.get("most_likely_response"), row.get("confidence")),
                "predicted_response": row.get("most_likely_response"),
                "likely_added_conditions": list(row.get("likely_added_conditions") or [])[:4],
                "confidence": row.get("confidence") or "low",
                "may_affect": ["agenda_ordering", "front_report_badge", "local_adjudicator_attention", "review_queue"],
                "may_not_affect": ["numeric_flows", "indicators", "hard_state", "committed_state"],
                "execution_level": "P2 input_hint",
                "reasoning_summary": _clean_text(row.get("reasoning_summary") or "", 220),
            }
        )
    for row in response.get("agenda_recommendations") or []:
        hints.append(
            {
                "hint_id": "FH-%s-%02d" % (forecast_id[-8:], len(hints) + 1),
                "source_forecast_id": forecast_id,
                "hint_type": "agenda_recommendation",
                "target_id": row.get("agenda_id") or "agenda",
                "risk_badge": row.get("risk_badge") or "medium",
                "predicted_response": "",
                "likely_added_conditions": list(row.get("suggested_options") or [])[:3],
                "confidence": row.get("predicted_player_fit") or "low",
                "may_affect": ["agenda_ordering", "front_report_badge", "local_adjudicator_attention", "review_queue"],
                "may_not_affect": ["numeric_flows", "indicators", "hard_state", "committed_state"],
                "execution_level": "P1 attention_routing",
                "reasoning_summary": _clean_text(row.get("why_now") or "", 220),
            }
        )
    for row in response.get("political_system_response_forecasts") or []:
        hints.append(
            {
                "hint_id": "FH-%s-%02d" % (forecast_id[-8:], len(hints) + 1),
                "source_forecast_id": forecast_id,
                "hint_type": "political_system_response",
                "target_id": row.get("target_id") or row.get("actor_group") or "political_system",
                "risk_badge": row.get("risk_level") or "medium",
                "predicted_response": row.get("stance") or "",
                "likely_added_conditions": [_clean_text(row.get("likely_action") or "", 120)] if row.get("likely_action") else [],
                "confidence": row.get("confidence") or "low",
                "may_affect": ["front_report_badge", "local_adjudicator_attention", "review_queue"],
                "may_not_affect": ["numeric_flows", "indicators", "hard_state", "committed_state"],
                "execution_level": "P1 attention_routing" if row.get("risk_level") in {"high", "extreme"} else "P0 display_only",
                "reasoning_summary": _clean_text(row.get("reasoning_summary") or "", 220),
            }
        )
    for row in response.get("mechanism_gap_hints") or []:
        hints.append(
            {
                "hint_id": "FH-%s-%02d" % (forecast_id[-8:], len(hints) + 1),
                "source_forecast_id": forecast_id,
                "hint_type": "mechanism_gap_hint",
                "target_id": row.get("mechanism_family_hint") or "mechanism_gap",
                "risk_badge": "medium",
                "predicted_response": row.get("allowed_use") or "needs_local_validation",
                "likely_added_conditions": list(row.get("required_local_checks") or [])[:4],
                "confidence": "medium",
                "may_affect": ["local_adjudicator_attention", "review_queue"],
                "may_not_affect": ["numeric_flows", "indicators", "hard_state", "committed_state"],
                "execution_level": "P1 attention_routing",
                "reasoning_summary": _clean_text(row.get("missing_mechanism_context") or "", 220),
            }
        )
    return hints, boundary


def _risk_from_response(response, confidence):
    if response == "force_through":
        return "high"
    if response in {"reject", "return_for_revision", "defer"}:
        return "medium"
    if confidence == "low":
        return "medium"
    return "low"


def classify_actual_player_response(directive):
    text = _directive_text(directive)
    if not text:
        return "not_observed"
    if any(term in text for term in ("退回", "重拟", "修改后再报", "重新呈报")):
        return "return_for_revision"
    if any(term in text for term in ("不同意", "否决", "不予批准", "停止")):
        return "reject"
    if any(term in text for term in ("暂不", "缓", "再议", "延期")):
        return "defer"
    if any(term in text for term in ("交由", "委托", "责成", "会同")):
        return "delegate"
    if any(term in text for term in ("证据", "材料", "报告", "评估")):
        return "request_more_evidence"
    if any(term in text for term in ("强制", "立即", "必须")):
        return "force_through"
    if any(term in text for term in ("但", "须", "条件", "试行", "细则")):
        return "approve_with_conditions"
    if any(term in text for term in ("同意", "批准", "照办")):
        return "approve"
    return "not_observed"


def calibrate_forecast(response, directive=None, route_vector_before=None):
    actual = classify_actual_player_response(directive)
    route_before = deepcopy(route_vector_before or _route_vector_from_directive(directive))
    route_after = deepcopy(route_before)
    if actual in {"return_for_revision", "defer", "request_more_evidence"}:
        route_after["procedural_caution"] = route_after.get("procedural_caution", 0) + 1
    if actual == "force_through":
        route_after["force_bias"] = route_after.get("force_bias", 0) + 1
    rows = []
    forecast_id = "FC-%s" % stable_json_digest(response)
    for forecast in response.get("likely_player_responses") or []:
        predicted = forecast.get("most_likely_response") or ""
        if actual == "not_observed":
            result = "not_observed"
        elif predicted == actual:
            result = "hit"
        elif predicted in {"approve", "approve_with_conditions"} and actual in {"approve", "approve_with_conditions"}:
            result = "partial"
        else:
            result = "miss"
        rows.append(
            {
                "forecast_id": forecast_id,
                "month": response.get("month"),
                "target_id": forecast.get("target_id"),
                "predicted_response": predicted,
                "actual_player_response": actual,
                "calibration_result": result,
                "confidence": forecast.get("confidence") or "low",
                "error_reason": "" if result in {"hit", "partial", "not_observed"} else "player_directive_diverged_from_forecast",
                "route_vector_before": route_before,
                "route_vector_after": route_after,
                "used_to_update_future_forecasts": result in {"hit", "partial", "miss"},
            }
        )
    return rows


def _forecast_overlay_from_hints(response, hints):
    likely = [hint for hint in hints if hint.get("hint_type") == "proposed_directive_execution_forecast"]
    agendas = response.get("agenda_recommendations") or []
    system_rows = response.get("political_system_response_forecasts") or []
    gaps = response.get("mechanism_gap_hints") or []
    top_likely = likely[:3]
    column_d = [
        {
            "target_id": hint.get("target_id"),
            "text": "拟批示走向：%s；主要风险：%s。" % (_public_response_label(hint.get("predicted_response")), _public_risk_label(hint.get("risk_badge"))),
            "risk_badge": hint.get("risk_badge"),
        }
        for hint in top_likely
    ]
    column_e = [
        {
            "agenda_id": row.get("agenda_id"),
            "text": "%s：可执行性%s，会签与资源挤出需复查。" % (_clean_text(row.get("title") or "本月事项", 80), _public_fit_label(row.get("predicted_player_fit"))),
            "risk_badge": row.get("risk_badge"),
        }
        for row in agendas[:3]
    ]
    max_risk = "low"
    for hint in hints:
        if _risk_rank(hint.get("risk_badge")) > _risk_rank(max_risk):
            max_risk = hint.get("risk_badge")
    column_f = [
        {
            "text": "路线偏离预警：%s；本月仅进入复查与提示，不自动生成执行后果。" % _public_risk_label(max_risk),
            "risk_badge": max_risk,
        }
    ]
    column_g = [
        {
            "text": "%s可能对%s形成%s反应。" % (
                _clean_text(row.get("actor_group") or "承办系统", 60),
                _clean_text(row.get("target_id") or "本月事项", 60),
                _public_stance_label(row.get("stance")),
            ),
            "risk_badge": row.get("risk_level") or "medium",
        }
        for row in system_rows[:3]
    ]
    if not column_g and gaps:
        column_g = [
            {
                "text": "机制缺口：%s，需本地机制复核后才可进入推演。" % _clean_text(gaps[0].get("missing_mechanism_context") or "存在未覆盖输入情景", 100),
                "risk_badge": "medium",
            }
        ]
    column_h = [
        {
            "text": "同领域批示一致性：未发现足以直接改变本月状态的同月回灌入口。",
            "risk_badge": "low",
        }
    ]
    return {
        "column_d_directive_estimate": column_d,
        "column_e_file_estimate": column_e,
        "column_f_route_deviation_warning": column_f,
        "column_g_cross_mechanism_summary": column_g,
        "column_h_same_domain_consistency_warning": column_h,
    }


def _risk_rank(value):
    return {"low": 1, "medium": 2, "high": 3, "extreme": 4}.get(value, 0)


def _public_risk_label(value):
    return {"low": "低", "medium": "中", "high": "高", "extreme": "极高"}.get(value, "中")


def _public_fit_label(value):
    return {"low": "偏低", "medium": "中等", "high": "较高"}.get(value, "中等")


def _public_response_label(value):
    return {
        "approve": "可能批准",
        "approve_with_conditions": "可能附条件批准",
        "return_for_revision": "可能退回修改",
        "reject": "可能否决",
        "force_through": "可能强行推进",
        "defer": "可能缓议",
        "delegate": "可能交办",
        "request_more_evidence": "可能要求补充材料",
    }.get(value, "待判断")


def _public_stance_label(value):
    return {
        "support": "支持",
        "conditional_support": "有条件支持",
        "resist": "抵制",
        "delay": "拖延",
        "split": "分裂",
        "unknown": "不明",
    }.get(value, "不明")


def apply_directive_trajectory_forecast(candidate, directive=None, previous_state=None, *, use_llm=False, forecast_response=None):
    """Attach forecast hints and public columns without touching state fields."""
    if not isinstance(candidate, dict):
        return candidate
    result = deepcopy(candidate)
    request = build_forecast_request(result, directive=directive, previous_state=previous_state)
    source = "template_fallback"
    failure = None
    response = None
    if isinstance(forecast_response, dict):
        response = deepcopy(forecast_response)
        source = "provided_response"
    elif use_llm:
        try:
            response = call_forecast_llm(request, retries=1)
            source = "llm"
        except Exception as exc:
            failure = exc
    if response is None:
        response = local_forecast_fallback(result, directive=directive, request=request)
        source = "template_fallback"
    validation = validate_forecast_response(response, request=request)
    if not validation.get("accepted"):
        hints = []
        boundary = classify_forecast_execution(response if isinstance(response, dict) else {})
        if forecast_response is None and source == "llm":
            response = local_forecast_fallback(result, directive=directive, request=request)
            source = "template_fallback_after_invalid_llm"
            validation = validate_forecast_response(response, request=request)
            hints, boundary = compile_forecast_to_hints(response) if validation.get("accepted") else ([], boundary)
    else:
        hints, boundary = compile_forecast_to_hints(response)
    calibration = calibrate_forecast(response if isinstance(response, dict) else {}, directive=directive, route_vector_before=(request.get("player_history_summary") or {}).get("route_vector"))
    hidden = result.setdefault("hidden_backend", {})
    hidden["directive_trajectory_forecast"] = {
        "layer": "DirectiveTrajectoryForecaster",
        "source": source,
        "prompt_version": FORECAST_PROMPT_VERSION,
        "schema_version": FORECAST_SCHEMA_VERSION,
        "request_digest": stable_json_digest(request),
        "forecast_digest": stable_json_digest(response if isinstance(response, dict) else {}),
        "validation_result": validation,
        "execution_boundary": boundary,
        "hint_count": len(hints),
        "calibration_count": len(calibration),
        "weights": llm_forecast_weight_config(),
        "failure": str(failure)[:500] if failure else "",
        "generated_at": _utc_now(),
        "state_write_policy": "forecast hints may not write numeric_flows, indicators, hard_state, hidden committed state, or validation results",
    }
    if validation.get("accepted"):
        hidden["forecast_hints"] = hints
        if calibration:
            hidden.setdefault("forecast_calibration_ledger", []).extend(calibration)
        attention = [
            {
                "source": "directive_trajectory_forecast",
                "target_id": hint.get("target_id"),
                "risk_badge": hint.get("risk_badge"),
                "hint_type": hint.get("hint_type"),
            }
            for hint in hints
            if hint.get("execution_level") in {"P1 attention_routing", "P2 input_hint"} and hint.get("risk_badge") in {"medium", "high", "extreme"}
        ]
        if attention:
            hidden.setdefault("local_adjudicator_attention", []).extend(attention[:6])
        report = result.setdefault("monthly_report_candidate", {})
        report["directive_trajectory_forecast_overlay"] = _forecast_overlay_from_hints(response, hints)
    else:
        hidden["forecast_hints"] = []
        hidden.setdefault("advisory_notes", []).append(
            {
                "code": "FORECAST-REJECTED",
                "severity": "soft",
                "message": "Directive trajectory forecast was rejected by local boundary; no hints were compiled.",
                "validation_failures": validation.get("failures") or [],
            }
        )
    if failure is not None:
        hidden.setdefault("advisory_notes", []).append(
            {
                "code": "FORECAST-LLM-FALLBACK",
                "severity": "soft",
                "message": "Directive trajectory LLM failed; local forecast fallback was used.",
                "safe_error": str(failure)[:500],
            }
        )
    return result


def reject_forecast_response(response, reason="forecast rejected"):
    return structured_rejection(
        reason,
        context="directive_trajectory_forecast",
        output_type="ForecastResponse",
        payload=response if isinstance(response, dict) else {},
    )
