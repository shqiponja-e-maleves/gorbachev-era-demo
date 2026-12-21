"""Snapshot-based deterministic counterfactual helpers."""

from __future__ import annotations

import hashlib
import json
import time
import urllib.error
import urllib.request
from copy import deepcopy
from datetime import datetime

try:
    from .config import feature_flag_enabled
    from .forbidden_field_guard import guard_llm_payload, structured_rejection
    from .mechanism_hypothesis import generate_flows_from_hypothesis
    from .secrets import load_secret_config, provider_profile, redact_secret
    from .storage import utc_now
except ImportError:
    from config import feature_flag_enabled
    from forbidden_field_guard import guard_llm_payload, structured_rejection
    from mechanism_hypothesis import generate_flows_from_hypothesis
    from secrets import load_secret_config, provider_profile, redact_secret
    from storage import utc_now


IGNORED_NORMALIZED_KEYS = {
    "session_id",
    "created_at",
    "updated_at",
    "saved_at",
    "received_at",
    "started_at",
    "call_id",
    "audit_id",
    "validation_id",
    "run_id",
    "snapshot_id",
    "ledger_id",
    "provenance",
}
VALID_INTERVENTION_OPS = {
    "remove_document",
    "inject_document",
    "alter_directive",
    "set_event_outcome",
    "set_policy_param",
    "perturb_input_indicator",
    "propose_exogenous_event",
}
INPUT_INDICATOR_FIELDS = {
    "external_pressure",
    "oil_price_pressure",
    "grain_import_pressure",
    "international_credit_pressure",
    "external_security_pressure",
    "public_opinion_signal",
}
VALID_EXOGENOUS_EVENT_TYPES = {
    "policy_reorientation",
    "external_industrial_pressure",
    "external_security_pressure",
    "international_credit_shift",
    "commodity_supply_shock",
    "public_opinion_signal",
    "institutional_change",
}
VALID_EXOGENOUS_INTENSITIES = {"low", "medium", "high", "bounded_low", "bounded_medium", "bounded_high"}
COUNTERFACTUAL_COMPILER_PROMPT_VERSION = "counterfactual-compiler-v1"
RESULT_SIDE_FIELD_MARKERS = {
    "committed",
    "committed_state",
    "hard_state",
    "hard_state_candidate",
    "hidden_backend",
    "numeric_flows",
    "flow_id",
    "validation_result",
    "conservation",
    "frontend_projection_candidate",
}


def stable_digest(value):
    return hashlib.sha256(
        json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def _utc_now():
    return datetime.utcnow().isoformat(timespec="seconds") + "Z"


def _safe_json(value, limit=None):
    text = json.dumps(value, ensure_ascii=False, sort_keys=True)
    if limit and len(text) > limit:
        return text[:limit] + "...[truncated]"
    return text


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


def _first_json_object(text):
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
    raise RuntimeError("compiler response is not a JSON object")


def normalize_for_deepequal(value):
    if isinstance(value, dict):
        return {
            key: normalize_for_deepequal(child)
            for key, child in sorted(value.items())
            if key not in IGNORED_NORMALIZED_KEYS and not str(key).endswith("_at")
        }
    if isinstance(value, list):
        return [normalize_for_deepequal(item) for item in value]
    return value


def normalized_deep_equal(left, right):
    return normalize_for_deepequal(left) == normalize_for_deepequal(right)


def _fetch_snapshot(storage, snapshot_id):
    with storage.connect() as conn:
        row = conn.execute(
            "SELECT * FROM hard_state_snapshots WHERE snapshot_id = ?",
            (snapshot_id,),
        ).fetchone()
    if not row:
        raise ValueError("snapshot not found: %s" % snapshot_id)
    data = dict(row)
    data["hard_state"] = json.loads(data.pop("hard_state_json"))
    return data


def fork_from_snapshot(storage, snapshot_id):
    source = _fetch_snapshot(storage, snapshot_id)
    digest_input = {
        "snapshot_id": snapshot_id,
        "month_id": source.get("month_id"),
        "hard_state": normalize_for_deepequal(source.get("hard_state") or {}),
    }
    branch_id = "branch-%s" % stable_digest(digest_input)[:12]
    branch_snapshot_id = "%s:%s" % (branch_id, source.get("month_id"))
    hard_state = deepcopy(source.get("hard_state") or {})
    snapshot_digest = stable_digest(normalize_for_deepequal(hard_state))
    with storage.connect() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO hard_state_snapshots
            (snapshot_id, session_id, month_id, year_month, hard_state_json, created_at,
             timeline_id, branch_id, parent_timeline_id, fork_month, snapshot_digest)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                branch_snapshot_id,
                branch_id,
                source.get("month_id"),
                source.get("year_month"),
                json.dumps(hard_state, ensure_ascii=False),
                utc_now(),
                branch_id,
                branch_id,
                source.get("timeline_id") or "main",
                source.get("month_id"),
                snapshot_digest,
            ),
        )
        conn.commit()
    return {
        "ok": True,
        "branch_id": branch_id,
        "timeline_id": branch_id,
        "parent_timeline_id": source.get("timeline_id") or "main",
        "fork_month": source.get("month_id"),
        "snapshot_id": branch_snapshot_id,
        "snapshot_digest": snapshot_digest,
    }


def state_snapshot_payload(
    *,
    timeline_id,
    month,
    committed_state,
    engine_state=None,
    pending_documents=None,
    pending_events=None,
    policy_params=None,
    external_inputs=None,
    rng_state=None,
    version="state-snapshot-v1",
    created_from_candidate_id="",
):
    payload = {
        "timeline_id": timeline_id or "main",
        "month": month,
        "committed_state": deepcopy(committed_state or {}),
        "engine_state": deepcopy(engine_state or {}),
        "pending_documents": deepcopy(pending_documents or []),
        "pending_events": deepcopy(pending_events or []),
        "policy_params": deepcopy(policy_params or {}),
        "external_inputs": deepcopy(external_inputs or []),
        "rng_state": deepcopy(rng_state or {"policy": "deterministic"}),
        "version": version,
        "created_from_candidate_id": created_from_candidate_id,
    }
    payload["snapshot_digest"] = stable_digest(normalize_for_deepequal(payload))
    return payload


def validate_proposed_exogenous_event(event_spec):
    if not isinstance(event_spec, dict):
        return False, ["event_spec_not_object"]
    guard = guard_llm_payload(event_spec, context="counterfactual_exogenous_event", output_type="ProposedExogenousEvent")
    if guard.get("forbidden_paths"):
        return False, ["event_spec_contains_forbidden_fields:%s" % ",".join(guard.get("forbidden_paths") or [])]
    failures = []
    event_type = str(event_spec.get("event_type") or "")
    if event_type not in VALID_EXOGENOUS_EVENT_TYPES:
        failures.append("event_type_not_allowed:%s" % event_type)
    intensity = str(event_spec.get("intensity") or "")
    if intensity not in VALID_EXOGENOUS_INTENSITIES:
        failures.append("intensity_out_of_bounds:%s" % intensity)
    if any(key in event_spec for key in ("old_value", "new_value", "delta", "exact_delta", "numeric_flows")):
        failures.append("event_spec_contains_result_values")
    for row in event_spec.get("directional_hints") or []:
        if not isinstance(row, dict):
            failures.append("directional_hint_not_object")
            continue
        if any(key in row for key in ("old_value", "new_value", "delta", "exact_delta", "numeric_flows")):
            failures.append("directional_hint_contains_result_values")
    return not failures, failures


def _required_fields_for_op(op):
    return {
        "remove_document": {"doc_id", "applicable_month"},
        "inject_document": {"applicable_month", "document_spec"},
        "alter_directive": {"doc_id", "decision", "applicable_month"},
        "set_event_outcome": {"event_id", "outcome", "applicable_month"},
        "set_policy_param": {"key", "value", "applicable_month"},
        "perturb_input_indicator": {"field", "value", "applicable_month"},
        "propose_exogenous_event": {"applicable_month", "event_spec"},
    }.get(op, set())


def validate_intervention_spec(spec):
    if not isinstance(spec, dict):
        return structured_rejection("intervention_spec_not_object", context="counterfactual_intervention", output_type="InterventionSpec", payload={})
    guard = guard_llm_payload(spec, context="counterfactual_intervention", output_type="InterventionSpec")
    if guard.get("forbidden_paths"):
        return structured_rejection("intervention_spec_contains_forbidden_fields", context="counterfactual_intervention", output_type="InterventionSpec", payload=spec)
    op = str(spec.get("op") or spec.get("operation") or "")
    if op not in VALID_INTERVENTION_OPS:
        return {
            "accepted": False,
            "decision": "reject",
            "reason": "intervention_op_not_allowed",
            "op": op,
            "main_timeline_unchanged": True,
        }
    field = str(spec.get("field") or "")
    if any(marker in field for marker in RESULT_SIDE_FIELD_MARKERS):
        return {
            "accepted": False,
            "decision": "reject",
            "reason": "result-side or conservation field cannot be directly modified",
            "field": field,
            "main_timeline_unchanged": True,
        }
    missing = sorted(field for field in _required_fields_for_op(op) if spec.get(field) in (None, "", []))
    if missing:
        return {
            "accepted": False,
            "decision": "reject",
            "reason": "intervention_missing_required_fields",
            "missing_fields": missing,
            "main_timeline_unchanged": True,
        }
    if op == "perturb_input_indicator" and field not in INPUT_INDICATOR_FIELDS:
        return {
            "accepted": False,
            "decision": "reject",
            "reason": "perturb_input_indicator_requires_exogenous_input_field",
            "field": field,
            "allowed_fields": sorted(INPUT_INDICATOR_FIELDS),
            "main_timeline_unchanged": True,
        }
    if op == "propose_exogenous_event":
        ok, failures = validate_proposed_exogenous_event(spec.get("event_spec") or {})
        if not ok:
            return {
                "accepted": False,
                "decision": "reject",
                "reason": "proposed_exogenous_event_invalid",
                "failures": failures,
                "main_timeline_unchanged": True,
            }
    return {
        "accepted": True,
        "decision": "accept",
        "requires_confirmation": True,
        "spec": deepcopy(spec),
    }


def compile_intervention_proposal(payload):
    if not isinstance(payload, dict):
        return structured_rejection("intervention_proposal_not_object", context="counterfactual_compiler", output_type="InterventionProposal", payload={})
    guard = guard_llm_payload(payload, context="counterfactual_compiler", output_type="InterventionProposal")
    if guard.get("forbidden_paths"):
        return structured_rejection("intervention_proposal_contains_forbidden_fields", context="counterfactual_compiler", output_type="InterventionProposal", payload=payload)
    if payload.get("clarifying_question"):
        return {
            "ok": False,
            "requires_confirmation": False,
            "clarifying_question": str(payload.get("clarifying_question") or ""),
            "proposal_digest": stable_digest(normalize_for_deepequal(payload)),
            "main_timeline_unchanged": True,
        }
    if payload.get("rejection_reason"):
        return {
            "ok": False,
            "requires_confirmation": False,
            "rejection_reason": str(payload.get("rejection_reason") or ""),
            "proposal_digest": stable_digest(normalize_for_deepequal(payload)),
            "main_timeline_unchanged": True,
        }
    interventions = payload.get("interventions")
    if interventions is None and payload.get("op"):
        interventions = [payload]
    if not isinstance(interventions, list):
        return structured_rejection("interventions_must_be_list", context="counterfactual_compiler", output_type="InterventionProposal", payload=payload)
    accepted = []
    rejected = []
    for row in interventions:
        result = validate_intervention_spec(row)
        if result.get("accepted"):
            accepted.append(result.get("spec"))
        else:
            rejected.append(result)
    return {
        "ok": not rejected,
        "requires_confirmation": True,
        "interventions": accepted,
        "rejections": rejected,
        "preview_text": payload.get("preview_text") or "",
        "proposal_digest": stable_digest(normalize_for_deepequal(payload)),
        "main_timeline_unchanged": True,
    }


def _compiler_request(payload):
    available = payload.get("available_objects") if isinstance(payload.get("available_objects"), dict) else {}
    return {
        "request_type": "CounterfactualCompilerRequest",
        "prompt_version": COUNTERFACTUAL_COMPILER_PROMPT_VERSION,
        "natural_language": payload.get("natural_language") or payload.get("query") or payload.get("text") or "",
        "timeline_id": payload.get("timeline_id") or "main",
        "current_month": payload.get("current_month") or payload.get("month") or "",
        "allowed_operations": sorted(VALID_INTERVENTION_OPS),
        "allowed_exogenous_input_indicators": sorted(INPUT_INDICATOR_FIELDS),
        "allowed_exogenous_event_types": sorted(VALID_EXOGENOUS_EVENT_TYPES),
        "allowed_exogenous_intensities": sorted(VALID_EXOGENOUS_INTENSITIES),
        "available_objects": {
            "documents": available.get("documents") or payload.get("documents") or [],
            "events": available.get("events") or payload.get("events") or [],
            "policy_params": available.get("policy_params") or payload.get("policy_params") or [],
            "exogenous_input_indicators": sorted(INPUT_INDICATOR_FIELDS),
        },
        "output_contract": {
            "return_json_only": True,
            "allowed_top_level_fields": ["requires_confirmation", "interventions", "preview_text", "clarifying_question", "rejection_reason"],
            "intervention_schema": {
                "remove_document": sorted(_required_fields_for_op("remove_document")),
                "inject_document": sorted(_required_fields_for_op("inject_document")),
                "alter_directive": sorted(_required_fields_for_op("alter_directive")),
                "set_event_outcome": sorted(_required_fields_for_op("set_event_outcome")),
                "set_policy_param": sorted(_required_fields_for_op("set_policy_param")),
                "perturb_input_indicator": sorted(_required_fields_for_op("perturb_input_indicator")),
                "propose_exogenous_event": sorted(_required_fields_for_op("propose_exogenous_event")),
            },
            "forbidden": sorted(RESULT_SIDE_FIELD_MARKERS | {"indicators", "union_indicators", "old_value", "new_value", "delta", "exact_delta", "modifier"}),
            "must_not_execute": True,
        },
        "few_shot": [
            {
                "input": "如果 M12 没有发工业整顿文件会怎样？",
                "output": {
                    "requires_confirmation": True,
                    "interventions": [
                        {
                            "op": "remove_document",
                            "doc_id": "doc_m12_industrial_rectification",
                            "applicable_month": "M12",
                            "reason": "Counterfactual assumption: document not issued",
                        }
                    ],
                    "preview_text": "将从 M12 分叉；后续由确定性引擎重放。",
                },
            }
        ],
    }


def _extract_compiler_text(response_payload):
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
                    raise RuntimeError("model refused CounterfactualCompilerRequest")
                parts.append(str(content.get("text") or ""))
    return "".join(parts)


def _compiler_request_body(config, request_payload):
    profile = provider_profile(config.get("provider"))
    model = config.get("primary_model") or profile.get("default_model")
    effort = config.get("reasoning_effort") or profile.get("reasoning_effort") or "high"
    instructions = (
        "You compile open-ended counterfactual user text into a safe InterventionProposal JSON object. "
        "Return JSON only. You may only propose input-side interventions from the allowed operation list. "
        "Never output result-side fields, indicators, union_indicators, numeric_flows, hard_state, hidden_backend, committed_state, validation_result, old_value, new_value, delta, exact_delta, or modifier. "
        "Do not execute the proposal; set requires_confirmation=true when interventions are proposed. "
        "If the request is too broad, return clarifying_question. If unsafe, return rejection_reason."
    )
    prompt_text = _safe_json(request_payload, limit=50000)
    if config.get("api_style") == "responses":
        return {
            "model": model,
            "instructions": instructions,
            "input": prompt_text,
            "reasoning": {"effort": effort},
            "text": {"format": {"type": "json_object"}},
            "max_output_tokens": 2200,
        }
    return {
        "model": model,
        "messages": [
            {"role": "system", "content": instructions},
            {"role": "user", "content": prompt_text},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.2,
        "max_tokens": 2200,
    }


def call_counterfactual_compiler_llm(payload, *, retries=1):
    config = load_secret_config()
    profile = provider_profile(config.get("provider"))
    api_key = config.get("openai_api_key") or ""
    if not api_key:
        raise RuntimeError("counterfactual compiler has no configured API key")
    request_payload = _compiler_request(payload)
    body = _compiler_request_body(config, request_payload)
    request_bytes = json.dumps(body, ensure_ascii=False).encode("utf-8")
    call_log = {
        "phase": "counterfactual_compiler",
        "timeline_id": request_payload.get("timeline_id"),
        "current_month": request_payload.get("current_month"),
        "prompt_version": COUNTERFACTUAL_COMPILER_PROMPT_VERSION,
        "provider": config.get("provider"),
        "model": config.get("primary_model") or profile.get("default_model"),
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
            with urllib.request.urlopen(request, timeout=int(config.get("timeout_seconds") or 180)) as response:
                response_payload = json.loads(response.read().decode("utf-8"))
            text = _extract_compiler_text(response_payload)
            parsed = _first_json_object(text)
            parsed["_compiler_call_log"] = call_log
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
            return parsed
        except urllib.error.HTTPError as exc:
            try:
                safe_error = redact_secret(exc.read().decode("utf-8", errors="replace")[:1200], api_key)
            except Exception:
                safe_error = redact_secret(str(exc), api_key)
            last_error = RuntimeError("counterfactual compiler HTTP %s: %s" % (getattr(exc, "code", ""), safe_error))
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
    raise last_error or RuntimeError("counterfactual compiler failed")


def open_counterfactual_compile_entrypoint(payload):
    if not feature_flag_enabled("COUNTERFACTUAL_ENABLED"):
        return {
            "ok": False,
            "accepted": False,
            "decision": "disabled",
            "code": "COUNTERFACTUAL-DISABLED",
            "main_timeline_unchanged": True,
        }
    payload = payload if isinstance(payload, dict) else {}
    if isinstance(payload.get("compiled_response"), dict):
        proposal = payload.get("compiled_response")
    else:
        try:
            proposal = call_counterfactual_compiler_llm(payload, retries=1)
        except Exception as exc:
            return {
                "ok": False,
                "accepted": False,
                "decision": "reject",
                "reason": "counterfactual_compiler_failed",
                "safe_error": str(exc)[:500],
                "main_timeline_unchanged": True,
            }
    compiled = compile_intervention_proposal(proposal)
    compiled["compiler_prompt_version"] = COUNTERFACTUAL_COMPILER_PROMPT_VERSION
    if isinstance(proposal, dict) and isinstance(proposal.get("_compiler_call_log"), dict):
        compiled["compiler_call_log"] = proposal.get("_compiler_call_log")
    return compiled


def counterfactual_entrypoint(spec):
    if not feature_flag_enabled("COUNTERFACTUAL_ENABLED"):
        return {
            "accepted": False,
            "decision": "disabled",
            "code": "COUNTERFACTUAL-DISABLED",
            "main_timeline_unchanged": True,
        }
    return validate_intervention_spec(spec)


def scenario_bundle(base_intervention_id, mechanism_params=None):
    mechanism_params = mechanism_params or {}
    bundle = {
        "scenario_bundle_id": "SCEN-%s" % stable_digest({"base": base_intervention_id, "params": mechanism_params})[:12],
        "base_intervention_id": base_intervention_id,
        "base_proposal_id": base_intervention_id,
        "variants": [
            {"name": "low_effect", "scenario_variant": "low", "mechanism_params": deepcopy(mechanism_params), "epistemic_status": "assumed"},
            {"name": "medium_effect", "scenario_variant": "medium", "mechanism_params": deepcopy(mechanism_params), "epistemic_status": "assumed"},
            {"name": "high_effect", "scenario_variant": "high", "mechanism_params": deepcopy(mechanism_params), "epistemic_status": "assumed"},
        ],
        "requires_confirmation": True,
    }
    return bundle


def _base_branch_snapshot(storage, timeline_id):
    with storage.connect() as conn:
        row = conn.execute(
            """
            SELECT * FROM hard_state_snapshots
            WHERE timeline_id = ?
            ORDER BY CAST(SUBSTR(month_id, 2) AS INTEGER) ASC, created_at ASC
            LIMIT 1
            """,
            (timeline_id,),
        ).fetchone()
    if not row:
        raise ValueError("timeline snapshot not found: %s" % timeline_id)
    data = dict(row)
    data["hard_state"] = json.loads(data.pop("hard_state_json"))
    return data


def _timeline_snapshot(storage, timeline_id, month_id):
    with storage.connect() as conn:
        row = conn.execute(
            """
            SELECT * FROM hard_state_snapshots
            WHERE timeline_id = ? AND month_id = ?
            ORDER BY created_at DESC
            LIMIT 1
            """,
            (timeline_id, month_id),
        ).fetchone()
    if not row:
        return None
    data = dict(row)
    data["hard_state"] = json.loads(data.pop("hard_state_json"))
    return data


def _effect_bound_for_intensity(intensity):
    value = str(intensity or "bounded_medium")
    if value in {"low", "bounded_low"}:
        return {"min": 1, "max": 1}
    if value in {"high", "bounded_high"}:
        return {"min": 2, "max": 3}
    return {"min": 1, "max": 2}


def _hypotheses_from_interventions(interventions):
    hypotheses = []
    for index, intervention in enumerate(interventions or [], 1):
        if not isinstance(intervention, dict):
            continue
        op = intervention.get("op")
        affected = []
        if op == "propose_exogenous_event":
            event_spec = intervention.get("event_spec") or {}
            bound = _effect_bound_for_intensity(event_spec.get("intensity"))
            for hint in event_spec.get("directional_hints") or []:
                if not isinstance(hint, dict):
                    continue
                field = str(hint.get("field") or "")
                direction = str(hint.get("direction") or "neutral")
                affected.append({"field": field, "direction": direction, "lag_months": 0, "effect_bound": bound})
            if affected:
                hypotheses.append(
                    {
                        "hypothesis_id": "HYP-CF-EVENT-%s" % stable_digest({"index": index, "spec": event_spec})[:12],
                        "name": "有界外生事件输入",
                        "description": event_spec.get("rationale") or "LLM proposed exogenous event converted to bounded deterministic input.",
                        "input_conditions": [event_spec.get("event_type") or "proposed_exogenous_event"],
                        "affected_fields": affected,
                        "confidence": "medium",
                        "status": "approved",
                        "requires_human_confirmation": True,
                        "type": "proposed_exogenous_event",
                        "proposed_by": event_spec.get("proposed_by") or "llm",
                    }
                )
        elif op == "inject_document":
            doc_spec = intervention.get("document_spec") or {}
            for hint in doc_spec.get("bounded_effect_hints") or []:
                if not isinstance(hint, dict):
                    continue
                affected.append(
                    {
                        "field": str(hint.get("field") or ""),
                        "direction": str(hint.get("direction") or "neutral"),
                        "lag_months": 0,
                        "effect_bound": _effect_bound_for_intensity(hint.get("intensity") or doc_spec.get("intensity")),
                    }
                )
            if affected:
                hypotheses.append(
                    {
                        "hypothesis_id": "HYP-CF-DOC-%s" % stable_digest({"index": index, "spec": doc_spec})[:12],
                        "name": "有界注入文件输入",
                        "description": intervention.get("reason") or "Injected document converted to bounded deterministic input.",
                        "input_conditions": [doc_spec.get("doc_type") or "inject_document"],
                        "affected_fields": affected,
                        "confidence": "medium",
                        "status": "approved",
                        "requires_human_confirmation": True,
                        "type": "injected_document",
                    }
                )
    return hypotheses


def _attach_intervention_ledger(storage, snapshot_id, interventions, hypotheses):
    with storage.connect() as conn:
        row = conn.execute("SELECT * FROM hard_state_snapshots WHERE snapshot_id = ?", (snapshot_id,)).fetchone()
        if not row:
            return ""
        data = dict(row)
        hard_state = json.loads(data.get("hard_state_json") or "{}")
        ledger = {
            "interventions_digest": stable_digest(normalize_for_deepequal(interventions or [])),
            "interventions": deepcopy(interventions or []),
            "converted_hypotheses": deepcopy(hypotheses or []),
            "policy": "input assumptions only; numeric flows generated by deterministic replay",
        }
        hard_state["counterfactual_inputs"] = ledger
        proposed = [
            (item.get("event_spec") or {})
            for item in interventions or []
            if isinstance(item, dict) and item.get("op") == "propose_exogenous_event"
        ]
        if proposed:
            hard_state["proposed_exogenous_events"] = deepcopy(proposed)
        digest = stable_digest(normalize_for_deepequal(hard_state))
        conn.execute(
            "UPDATE hard_state_snapshots SET hard_state_json = ?, snapshot_digest = ? WHERE snapshot_id = ?",
            (json.dumps(hard_state, ensure_ascii=False), digest, snapshot_id),
        )
        conn.commit()
    return digest


def replay_interventions(storage, timeline_id, interventions, until_month, *, seed_policy="inherit", scenario_variant="medium"):
    if seed_policy not in {"inherit"} and not str(seed_policy or "").startswith("resample"):
        return {
            "ok": False,
            "decision": "reject",
            "reason": "seed_policy_not_allowed",
            "allowed_seed_policy": ["inherit", "resample(n)"],
            "main_timeline_unchanged": True,
        }
    accepted = []
    rejections = []
    for row in interventions or []:
        result = validate_intervention_spec(row)
        if result.get("accepted"):
            accepted.append(result.get("spec"))
        else:
            rejections.append(result)
    if rejections:
        return {
            "ok": False,
            "decision": "reject",
            "reason": "intervention_validation_failed",
            "rejections": rejections,
            "main_timeline_unchanged": True,
        }
    hypotheses = _hypotheses_from_interventions(accepted)
    result = replay_branch(storage, timeline_id, hypotheses, until_month, scenario_variant=scenario_variant)
    result["seed_policy"] = seed_policy
    result["interventions_digest"] = stable_digest(normalize_for_deepequal(accepted))
    result["converted_hypothesis_count"] = len(hypotheses)
    result["main_timeline_unchanged"] = True
    if accepted:
        digest = _attach_intervention_ledger(storage, result.get("snapshot_id"), accepted, hypotheses)
        if digest:
            result["snapshot_digest"] = digest
    if str(seed_policy or "").startswith("resample"):
        result["resample_note"] = "Current engine is deterministic; returned a single deterministic path for the requested resample policy."
    return result


def replay_branch(storage, timeline_id, hypotheses, until_month, *, scenario_variant="medium"):
    source = _base_branch_snapshot(storage, timeline_id)
    hard_state = deepcopy(source.get("hard_state") or {})
    month_id = until_month or source.get("month_id")
    flows = []
    for hypothesis in hypotheses or []:
        flows.extend(generate_flows_from_hypothesis(hypothesis, scenario_variant, hard_state, month_id=month_id))
    if not hypotheses:
        parent_timeline = source.get("parent_timeline_id") or "main"
        parent_snapshot = _timeline_snapshot(storage, parent_timeline, month_id)
        if parent_snapshot:
            hard_state = deepcopy(parent_snapshot.get("hard_state") or {})
    indicators = deepcopy(hard_state.get("union_indicators") or {})
    for flow in flows:
        indicators[flow["field"]] = flow["new_value"]
    hard_state["union_indicators"] = indicators
    if flows:
        hard_state.setdefault("counterfactual_replay", {})[month_id] = {
            "scenario_variant": scenario_variant,
            "flow_count": len(flows),
            "source": "deterministic_hypothesis_replay",
        }
    snapshot_id = "%s:%s:%s" % (timeline_id, month_id, scenario_variant)
    snapshot_digest = stable_digest(normalize_for_deepequal(hard_state))
    with storage.connect() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO hard_state_snapshots
            (snapshot_id, session_id, month_id, year_month, hard_state_json, created_at,
             timeline_id, branch_id, parent_timeline_id, fork_month, snapshot_digest)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                snapshot_id,
                timeline_id,
                month_id,
                source.get("year_month"),
                json.dumps(hard_state, ensure_ascii=False),
                utc_now(),
                timeline_id,
                timeline_id,
                source.get("parent_timeline_id") or "main",
                source.get("fork_month") or source.get("month_id"),
                snapshot_digest,
            ),
        )
        conn.commit()
    return {
        "ok": True,
        "timeline_id": timeline_id,
        "month_id": month_id,
        "scenario_variant": scenario_variant,
        "numeric_flows": flows,
        "snapshot_id": snapshot_id,
        "snapshot_digest": snapshot_digest,
        "empty_intervention_identity": not bool(hypotheses or flows),
    }


def diff_timelines(snapshot_a, snapshot_b):
    state_a = snapshot_a.get("hard_state") if isinstance(snapshot_a, dict) else {}
    state_b = snapshot_b.get("hard_state") if isinstance(snapshot_b, dict) else {}
    ind_a = (state_a or {}).get("union_indicators") or {}
    ind_b = (state_b or {}).get("union_indicators") or {}
    deltas = {
        field: {"a": ind_a.get(field), "b": ind_b.get(field), "delta": (ind_b.get(field) or 0) - (ind_a.get(field) or 0)}
        for field in sorted(set(ind_a) | set(ind_b))
        if ind_a.get(field) != ind_b.get(field)
    }
    first = None
    if deltas:
        field = sorted(deltas)[0]
        first = {"field": field, "reason": "indicator diverged", "delta": deltas[field]["delta"]}
    diff = {
        "timeline_a": snapshot_a.get("timeline_id") if isinstance(snapshot_a, dict) else "a",
        "timeline_b": snapshot_b.get("timeline_id") if isinstance(snapshot_b, dict) else "b",
        "first_divergence": first,
        "indicator_deltas_by_month": {snapshot_b.get("month_id", "unknown"): deltas} if isinstance(snapshot_b, dict) else {},
    }
    diff["diff_digest"] = stable_digest(normalize_for_deepequal(diff))
    return diff
