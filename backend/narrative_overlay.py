"""Narrative/structure separation helpers for candidate assembly."""

from __future__ import annotations

import hashlib
import json
import re
import time
import urllib.error
import urllib.request
from copy import deepcopy
from datetime import datetime

try:
    from .forbidden_field_guard import FORBIDDEN_FIELD_KEYS, scan_forbidden_field_paths, validate_slot_text
    from .numeric_flow_guard import numeric_flows_as_list
    from .secrets import load_secret_config, provider_profile, redact_secret
except ImportError:
    from forbidden_field_guard import FORBIDDEN_FIELD_KEYS, scan_forbidden_field_paths, validate_slot_text
    from numeric_flow_guard import numeric_flows_as_list
    from secrets import load_secret_config, provider_profile, redact_secret


STRUCTURE_KEYS = set(FORBIDDEN_FIELD_KEYS) | {
    "fiscal_ledger",
    "republic_ledger",
    "policy_effect_matrix",
}

ALLOWED_TOP_LEVEL_TEXT_KEYS = {
    "monthly_report_prose",
    "document_bodies",
    "directive_phrasings",
    "frontend_blurbs",
}
ALLOWED_MONTHLY_REPORT_KEYS = {"summary", "analysis", "risk_note", "recommended_framing"}
NARRATIVE_PROMPT_VERSION = "narrative-response-v3"
MAX_TEXT_LENGTHS = {
    "monthly_report_prose": 1800,
    "document_body": 3200,
    "directive_phrasing": 1000,
    "frontend_blurb": 420,
}

SLOT_PATTERN = re.compile(r"\{\{([A-Z]+):([^}]+)\}\}")


def _digest(value):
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


def _slot(value, *, source, path, label=None):
    return {
        "value": value,
        "source": source,
        "path": path,
        "label": label or path,
    }


def _flow_slots(candidate):
    slots = {}
    for index, flow in enumerate(numeric_flows_as_list(candidate, context="narrative_overlay._flow_slots")):
        if not isinstance(flow, dict):
            continue
        flow_id = flow.get("flow_id")
        field = flow.get("field")
        if flow_id:
            for key in ("old_value", "new_value", "delta_value", "field"):
                slots["FLOW:%s.%s" % (flow_id, key)] = _slot(
                    flow.get(key),
                    source="numeric_flows",
                    path="numeric_flows[%d].%s" % (index, key),
                    label="%s.%s" % (flow_id, key),
                )
        if field:
            for key in ("old_value", "new_value", "delta_value"):
                slots["IND:%s.%s" % (field, key.replace("_value", ""))] = _slot(
                    flow.get(key),
                    source="numeric_flows",
                    path="numeric_flows[%d].%s" % (index, key),
                    label="%s %s" % (field, key),
                )
    return slots


def build_slot_registry(candidate):
    registry = {
        "MONTH:current": _slot(candidate.get("month_id"), source="candidate", path="month_id"),
        "MONTH:year_month": _slot(candidate.get("year_month"), source="candidate", path="year_month"),
    }
    registry.update(_flow_slots(candidate))
    for index, doc in enumerate(candidate.get("documents") or []):
        if isinstance(doc, dict) and doc.get("document_id"):
            registry["DOC:%s.title" % doc["document_id"]] = _slot(
                doc.get("title"),
                source="documents",
                path="documents[%d].title" % index,
                label=doc.get("document_id"),
            )
    for index, event in enumerate(candidate.get("events") or []):
        if isinstance(event, dict) and event.get("event_id"):
            registry["EVENT:%s.summary" % event["event_id"]] = _slot(
                event.get("summary") or event.get("title"),
                source="events",
                path="events[%d].summary" % index,
                label=event.get("event_id"),
            )
    return registry


def _slot_value(slot_registry, key):
    value = slot_registry.get(key)
    if isinstance(value, dict) and "value" in value:
        return value.get("value")
    return value


def _direction(delta):
    try:
        value = float(delta)
    except (TypeError, ValueError):
        return "neutral"
    if value > 0:
        return "increase"
    if value < 0:
        return "decrease"
    return "neutral"


_DOCUMENT_BODY_FIELDS = (
    "official_full_text",
    "post_meeting_document_text",
    "resolution_text",
    "body",
    "narrative_body",
)


def _compact_public_text(value, limit=260):
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    text = re.sub(r"\d{4}年\d{1,2}月", "本月", text)
    text = re.sub(r"[+-]\d+(?:\.\d+)?\s*(?:%|个百分点|点)?", "相应变化", text)
    text = re.sub(r"\d+(?:\.\d+)?\s*(?:%|个百分点|点)", "相应幅度", text)
    text = re.sub(r"\d+(?:\.\d+)?\s*(?:卢布|美元|亿|万)", "相应金额", text)
    text = re.sub(r"\d+(?:\.\d+)?\s*(?:吨|人|户|件|次|辆|公里|分钟|小时|日|天)", "相关事项", text)
    text = re.sub(r"\d+(?:\.\d+)?", "相关情况", text)
    if len(text) > limit:
        return text[:limit].rstrip("，。；、 ") + "。"
    return text


def _document_existing_body(doc):
    if not isinstance(doc, dict):
        return ""
    for key in _DOCUMENT_BODY_FIELDS:
        text = str(doc.get(key) or "").strip()
        if text:
            return text
    return ""


def _looks_like_mechanical_body(text):
    compact = re.sub(r"\s+", "", str(text or ""))
    if not compact:
        return False
    if len(compact) < 90:
        return True
    line_count = len([line for line in str(text or "").splitlines() if line.strip()])
    sentence_count = len([part for part in re.split(r"[。；;!?！？\n]+", str(text or "")) if part.strip()])
    mechanical_terms = (
        "请批示",
        "按中央统一口径",
        "由有关机关",
        "已登记",
        "列入后续汇报",
        "形成正文",
        "办理",
        "组织落实",
    )
    return line_count <= 2 and sentence_count <= 2 and any(term in compact for term in mechanical_terms)


def _document_body_status(doc):
    body = _document_existing_body(doc)
    if not body:
        return "missing"
    if _looks_like_mechanical_body(body):
        return "mechanical"
    return "substantive"


def _document_voice(doc):
    text = " ".join(
        str(doc.get(key) or "")
        for key in (
            "document_type",
            "type",
            "title",
            "issuer",
            "source",
            "petitioner",
            "receiving_agency",
            "submission_agency",
            "basic_content",
        )
    )
    if "政治局" in text and "决议" in text:
        return "cpsu_politburo_resolution"
    if any(term in text for term in ("外交部", "财政部", "内务部", "国防部", "部长会议", "国家计划委员会", "国家银行", "物资技术供应", "食品工业部", "对外贸易部")):
        return "soviet_ministry_file"
    if any(term in text for term in ("苏共中央", "书记处", "中央委员会", "组织部", "宣传部", "监察委员会")):
        return "cpsu_central_department_file"
    return "submitted_report"


def _body_gap_reason(status, voice):
    if status == "missing":
        return "full_body_absent"
    if status == "mechanical":
        return "mechanical_or_one_line_body"
    if voice in {"soviet_ministry_file", "cpsu_politburo_resolution", "cpsu_central_department_file"}:
        return "frontstage_body_can_be_made_more_period_specific"
    return "body_already_substantive"


def _body_style_requirements(voice):
    if voice == "cpsu_politburo_resolution":
        return [
            "use CPSU Central Committee resolution voice after collective Politburo review",
            "include basis, lead organ, cosigning boundary, implementation limit, and next review",
            "avoid a single slogan or administrative instruction",
        ]
    if voice == "soviet_ministry_file":
        return [
            "use the voice of a Soviet ministry or all-Union state committee reporting upward",
            "state observed phenomena, responsible organs, handling boundary, and follow-up language",
            "keep local and technical details as phenomena rather than raw figures",
        ]
    if voice == "cpsu_central_department_file":
        return [
            "use the voice of a CPSU Central Committee department or Secretariat office",
            "state party procedure, cadre or ideological responsibility boundary, and review language",
            "write as a formal file, not a modern game summary",
        ]
    return [
        "use formal Soviet party-state report style",
        "state procedural basis, observed phenomena, responsible organs, and follow-up language",
        "avoid modern commentary and raw technical fields",
    ]


def extract_narrative_facts(candidate):
    registry = build_slot_registry(candidate)
    flows = [flow for flow in numeric_flows_as_list(candidate, context="narrative_overlay.extract_narrative_facts") if isinstance(flow, dict)]
    docs = [doc for doc in candidate.get("documents") or [] if isinstance(doc, dict)]
    events = [event for event in candidate.get("events") or [] if isinstance(event, dict)]
    indicator_changes = []
    for flow in flows:
        flow_id = flow.get("flow_id") or ""
        field = flow.get("field") or ""
        if not flow_id or not field:
            continue
        delta = flow.get("delta_value")
        indicator_changes.append(
            {
                "flow_id": flow_id,
                "field": field,
                "label": field,
                "old_value_slot": "FLOW:%s.old_value" % flow_id,
                "new_value_slot": "FLOW:%s.new_value" % flow_id,
                "delta_slot": "FLOW:%s.delta_value" % flow_id,
                "direction": _direction(delta),
                "source_doc_id": flow.get("document_id") or ((flow.get("input_snapshot") or {}).get("document_id")),
                "source_event_id": flow.get("event_id"),
                "political_meaning_tags": flow.get("political_meaning_tags") or flow.get("source_ledgers") or [],
            }
        )
    document_rows = []
    required_body_targets = []
    for doc in docs:
        if not doc.get("document_id"):
            continue
        doc_id = doc.get("document_id")
        status = _document_body_status(doc)
        voice = _document_voice(doc)
        enhancement_required = status in {"missing", "mechanical"} or voice == "cpsu_politburo_resolution"
        if enhancement_required:
            required_body_targets.append(doc_id)
        document_rows.append(
            {
                "doc_id": doc_id,
                "doc_type": doc.get("document_type") or doc.get("type") or "",
                "title": doc.get("title") or "",
                "title_slot": "DOC:%s.title" % doc_id,
                "issuer": doc.get("issuer") or doc.get("source") or doc.get("petitioner") or "",
                "receiving_agency": doc.get("receiving_agency") or "",
                "topic": doc.get("topic") or doc.get("policy_area") or "",
                "topic_summary": _compact_public_text(doc.get("basic_content") or doc.get("recommended_plan") or doc.get("decision") or ""),
                "decision": doc.get("decision") or doc.get("recommended_plan") or "",
                "political_meaning_tags": doc.get("political_meaning_tags") or doc.get("tags") or [],
                "body_status": status,
                "body_gap_reason": _body_gap_reason(status, voice),
                "narrative_voice": voice,
                "enhancement_required": enhancement_required,
                "body_style_requirements": _body_style_requirements(voice),
                "allowed_slots": ["DOC:%s.title" % doc_id],
            }
        )
    facts = {
        "month": candidate.get("month_id"),
        "timeline_id": ((candidate.get("hidden_backend") or {}).get("timeline_id") or "main"),
        "candidate_id": "%s:%s" % (candidate.get("session_id"), candidate.get("month_id")),
        "indicator_changes": indicator_changes,
        "slot_registry": registry,
        "documents": document_rows,
        "required_document_body_targets": required_body_targets,
        "body_enhancement_policy": {
            "trigger": "missing, empty, mechanical, one-line, ministry-file, or CPSU Politburo-resolution body",
            "target_collection": "document_bodies",
            "frontstage_rule": "write immersive official prose only; local deterministic state remains authoritative",
            "period_style": "Soviet party-state and all-Union ministry document style of the 1980s",
        },
        "events": [
            {
                "event_id": event.get("event_id"),
                "event_type": event.get("event_type") or event.get("type") or "",
                "summary": event.get("summary") or event.get("title") or "",
                "summary_slot": "EVENT:%s.summary" % event.get("event_id"),
                "outcome": event.get("outcome") or "",
                "affected_fields": event.get("affected_fields") or [],
            }
            for event in events
            if event.get("event_id")
        ],
        "constraints": {
            "voice": "official Soviet party-state Chinese prose",
            "forbidden_phrases": ["后台", "硬状态", "numeric_flows", "hidden_backend", "FORM-", "RULE-"],
            "max_lengths": deepcopy(MAX_TEXT_LENGTHS),
            "style_anchor": "formal monthly political report and document prose",
            "numeric_policy": "gameplay numbers must be emitted through registered slots only",
            "no_structure_fields": sorted(STRUCTURE_KEYS),
            "no_unknown_slots": True,
            "no_unauthorized_gameplay_numbers": True,
        },
        "provenance": {
            "source_candidate_id": "%s:%s" % (candidate.get("session_id"), candidate.get("month_id")),
            "engine_version": ((candidate.get("hidden_backend") or {}).get("engine_version") or "local-deterministic"),
            "extraction_version": "narrative-facts-v2",
        },
    }
    facts["slot_registry_digest"] = _digest(registry)
    facts["facts_digest"] = _digest(facts)
    return facts


def build_narrative_request(facts):
    return {
        "request_type": "NarrativeRequest",
        "prompt_version": NARRATIVE_PROMPT_VERSION,
        "narrative_facts": deepcopy(facts),
        "response_contract": {
            "return_json_only": True,
            "allowed_top_level_fields": sorted(ALLOWED_TOP_LEVEL_TEXT_KEYS),
            "monthly_report_prose_allowed_keys": sorted(ALLOWED_MONTHLY_REPORT_KEYS),
            "document_body_fields": ["doc_id", "body"],
            "document_bodies_required_for": list(facts.get("required_document_body_targets") or []),
            "directive_phrasing_fields": ["doc_id", "text"],
            "frontend_blurb_fields": ["target_id", "text"],
            "forbidden_structure_fields": sorted(STRUCTURE_KEYS),
            "slot_rule": "All gameplay numbers must use slot references from narrative_facts.slot_registry.",
            "body_enhancement_rule": "Every doc_id in document_bodies_required_for must receive a short formal body in document_bodies unless no safe public prose can be written.",
        },
        "few_shot": [
            {
                "monthly_report_prose": {
                    "summary": "本月 {{MONTH:year_month}} 的材料已按既定程序形成。",
                    "risk_note": "变化必须引用 {{FLOW:example.delta_value}} 这样的槽位；不要裸写游戏数字。",
                }
            }
        ],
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


def _extract_response_text(payload):
    if isinstance(payload, dict) and isinstance(payload.get("output_text"), str):
        return payload.get("output_text") or ""
    if not isinstance(payload, dict):
        return str(payload or "")
    choices = payload.get("choices") or []
    if choices:
        message = (choices[0] or {}).get("message") or {}
        content = message.get("content")
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            return "".join(str(item.get("text") or item.get("content") or "") for item in content if isinstance(item, dict))
    output = payload.get("output") or []
    parts = []
    for item in output:
        for content in item.get("content") or []:
            if isinstance(content, dict):
                if content.get("type") == "refusal" or content.get("refusal"):
                    raise RuntimeError("model refused NarrativeResponse")
                parts.append(str(content.get("text") or ""))
    return "".join(parts)


def parse_narrative_response_text(text):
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
    raise RuntimeError("model response is not a JSON object")


def _narrative_request_body(config, narrative_request):
    profile = provider_profile(config.get("provider"))
    model = config.get("primary_model") or profile.get("default_model")
    effort = config.get("reasoning_effort") or profile.get("reasoning_effort") or "high"
    instructions = (
        "You are a narrative-only JSON writer for a deterministic simulation. "
        "Return exactly one NarrativeResponse JSON object and no Markdown. "
        "You may write prose for monthly_report_prose, document_bodies, directive_phrasings, and frontend_blurbs only. "
        "When a submitted report, ministry file, or Politburo resolution lacks a natural body, or only has a mechanical one-line body, use document_bodies to provide immersive official prose in the style of Soviet party-state files of the 1980s. "
        "For every doc_id listed in narrative_facts.required_document_body_targets, provide one document_bodies row unless the facts are insufficient for safe public prose. "
        "Write document_bodies as short formal files, not commentary: title line, procedural basis, responsible organs, observed phenomena, handling boundary, and follow-up language. "
        "For ministry files, use the voice of a Soviet ministry or CPSU department reporting upward; for Politburo resolutions, use the voice of a CPSU Central Committee decision after collective review. "
        "Use sober Chinese official document style; do not sound like a modern game summary. "
        "Never write or mention structural state fields such as indicators, numeric_flows, hard_state, hidden_backend, committed_state, validation_result, old_value, new_value, or delta. "
        "Every gameplay number, month number, score, document count, rank, change amount, or indicator value must be a registered slot from narrative_facts.slot_registry. "
        "Unknown slots, naked gameplay numbers, extra fields, or structure fields will cause local fallback."
    )
    prompt_text = _safe_json(narrative_request, limit=70000)
    if config.get("api_style") == "responses":
        return {
            "model": model,
            "instructions": instructions,
            "input": prompt_text,
            "reasoning": {"effort": effort},
            "text": {"format": {"type": "json_object"}},
            "max_output_tokens": 4000,
        }
    return {
        "model": model,
        "messages": [
            {"role": "system", "content": instructions},
            {"role": "user", "content": prompt_text},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.2,
        "max_tokens": 4000,
    }


def call_narrative_llm(facts, *, retries=1):
    config = load_secret_config()
    profile = provider_profile(config.get("provider"))
    api_key = config.get("openai_api_key") or ""
    if not api_key:
        raise RuntimeError("narrative LLM has no configured API key")
    narrative_request = build_narrative_request(facts)
    body = _narrative_request_body(config, narrative_request)
    request_bytes = json.dumps(body, ensure_ascii=False).encode("utf-8")
    call_log = {
        "phase": "narrative_response",
        "month": facts.get("month"),
        "timeline_id": facts.get("timeline_id"),
        "facts_digest": facts.get("facts_digest"),
        "prompt_version": NARRATIVE_PROMPT_VERSION,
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
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer %s" % api_key,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=int(config.get("timeout_seconds") or 180)) as response:
                response_payload = json.loads(response.read().decode("utf-8"))
            text = _extract_response_text(response_payload)
            parsed = parse_narrative_response_text(text)
            call_log["attempts"].append(
                {
                    "attempt": attempt + 1,
                    "started_at": started_at,
                    "finished_at": _utc_now(),
                    "ok": True,
                    "response_id": response_payload.get("id") if isinstance(response_payload, dict) else "",
                    "response_length": len(text or ""),
                    "parse_result": "ok",
                }
            )
            parsed["_narrative_source"] = "llm"
            parsed["_prompt_version"] = NARRATIVE_PROMPT_VERSION
            parsed["_provider"] = config.get("provider")
            parsed["_model"] = config.get("primary_model") or profile.get("default_model")
            parsed["_narrative_call_log"] = call_log
            return parsed
        except urllib.error.HTTPError as exc:
            try:
                safe_error = redact_secret(exc.read().decode("utf-8", errors="replace")[:1200], api_key)
            except Exception:
                safe_error = redact_secret(str(exc), api_key)
            last_error = RuntimeError("narrative model HTTP %s: %s" % (getattr(exc, "code", ""), safe_error))
        except (urllib.error.URLError, TimeoutError, OSError, ValueError, RuntimeError, json.JSONDecodeError) as exc:
            last_error = RuntimeError(redact_secret(str(exc), api_key))
        call_log["attempts"].append(
            {
                "attempt": attempt + 1,
                "started_at": started_at,
                "finished_at": _utc_now(),
                "ok": False,
                "parse_result": "failed",
                "safe_error": str(last_error),
            }
        )
        if attempt < int(retries):
            time.sleep(min(2.0, 0.5 * (2 ** attempt)))
    raise last_error or RuntimeError("narrative model failed")


def _collect_forbidden_paths(value, path=""):
    return scan_forbidden_field_paths(value, path=path, forbidden_keys=STRUCTURE_KEYS)


def validate_text_slots(text, slot_registry):
    return validate_slot_text(text, slot_registry)


def _render_text(text, slot_registry):
    def repl(match):
        key = "%s:%s" % (match.group(1), match.group(2))
        return str(_slot_value(slot_registry, key) if key in slot_registry else match.group(0))

    return SLOT_PATTERN.sub(repl, text or "")


def _render_narrative_unit(text, slot_registry, facts, *, limit=0):
    rendered = _render_text(text, slot_registry)
    failures = _forbidden_phrase_failures(rendered, facts)
    if SLOT_PATTERN.search(rendered):
        failures.append("rendered text contains unresolved slot")
    if _text_too_long(rendered, limit):
        failures.append("rendered text too long")
    return rendered, failures


def _unit_failure(report, code, message, details=None):
    report.setdefault("unit_failures", []).append(
        {"code": code, "message": message, "details": details or [], "severity": "soft"}
    )


def _text_too_long(text, limit):
    return isinstance(text, str) and limit and len(text) > int(limit)


def _forbidden_phrase_failures(text, facts):
    if not isinstance(text, str):
        return ["text is not a string"]
    phrases = (((facts or {}).get("constraints") or {}).get("forbidden_phrases") or [])
    return ["forbidden phrase %s" % phrase for phrase in phrases if phrase and phrase in text]


def _validate_narrative_text(text, slot_registry, facts, *, limit=0):
    failures = validate_text_slots(text, slot_registry)
    failures.extend(_forbidden_phrase_failures(text, facts))
    if _text_too_long(text, limit):
        failures.append("text too long")
    return failures


def validate_narrative_response(response, facts):
    report = {
        "schema": "NarrativeResponse",
        "prompt_version": NARRATIVE_PROMPT_VERSION,
        "accepted": True,
        "fallback_required": False,
        "unit_failures": [],
        "forbidden_paths": [],
        "response_digest": _digest(response if isinstance(response, dict) else {"invalid": str(type(response))}),
    }
    sanitized = {}
    if not isinstance(response, dict):
        report["accepted"] = False
        report["fallback_required"] = True
        _unit_failure(report, "NARRATIVE-RESPONSE-NOT-OBJECT", "response root is not an object")
        return sanitized, report
    forbidden = _collect_forbidden_paths(response)
    if forbidden:
        report["accepted"] = False
        report["fallback_required"] = True
        report["forbidden_paths"] = forbidden
        _unit_failure(report, "NARRATIVE-STRUCTURE-WRITE-REJECTED", "response attempted to write structure fields", forbidden)
        return sanitized, report
    unknown = sorted(key for key in response.keys() if key not in ALLOWED_TOP_LEVEL_TEXT_KEYS and not str(key).startswith("_"))
    if unknown:
        report["accepted"] = False
        report["fallback_required"] = True
        _unit_failure(report, "NARRATIVE-UNKNOWN-TOP-LEVEL-FIELD", "unknown top-level response fields", unknown)
        return sanitized, report
    slot_registry = facts.get("slot_registry") or {}
    doc_ids = {row.get("doc_id") for row in facts.get("documents") or []}
    report_rows = {}
    monthly = response.get("monthly_report_prose")
    if isinstance(monthly, dict):
        for key, text in monthly.items():
            if key not in ALLOWED_MONTHLY_REPORT_KEYS:
                _unit_failure(report, "NARRATIVE-UNKNOWN-REPORT-FIELD", key)
                continue
            failures = _validate_narrative_text(text, slot_registry, facts, limit=MAX_TEXT_LENGTHS["monthly_report_prose"])
            if failures:
                _unit_failure(report, "NARRATIVE-TEXT-VALIDATION-FAILED", key, failures)
                continue
            report_rows[key] = text
    if report_rows:
        sanitized["monthly_report_prose"] = report_rows
    doc_rows = []
    for row in response.get("document_bodies") or []:
        if not isinstance(row, dict):
            _unit_failure(report, "NARRATIVE-DOCUMENT-BODY-NOT-OBJECT", "document_bodies row")
            continue
        unknown_row = sorted(key for key in row.keys() if key not in {"doc_id", "body"})
        if unknown_row:
            _unit_failure(report, "NARRATIVE-DOCUMENT-BODY-UNKNOWN-FIELD", row.get("doc_id") or "", unknown_row)
            continue
        doc_id = row.get("doc_id")
        text = row.get("body") or ""
        if doc_id not in doc_ids:
            _unit_failure(report, "NARRATIVE-TARGET-MISSING", "document id not found", [doc_id])
            continue
        failures = _validate_narrative_text(text, slot_registry, facts, limit=MAX_TEXT_LENGTHS["document_body"])
        if failures:
            _unit_failure(report, "NARRATIVE-TEXT-VALIDATION-FAILED", doc_id, failures)
            continue
        doc_rows.append({"doc_id": doc_id, "body": text})
    if doc_rows:
        sanitized["document_bodies"] = doc_rows
    directive_rows = []
    for row in response.get("directive_phrasings") or []:
        if not isinstance(row, dict):
            _unit_failure(report, "NARRATIVE-DIRECTIVE-PHRASING-NOT-OBJECT", "directive_phrasings row")
            continue
        unknown_row = sorted(key for key in row.keys() if key not in {"doc_id", "text"})
        if unknown_row:
            _unit_failure(report, "NARRATIVE-DIRECTIVE-PHRASING-UNKNOWN-FIELD", row.get("doc_id") or "", unknown_row)
            continue
        doc_id = row.get("doc_id")
        text = row.get("text") or ""
        if doc_id not in doc_ids:
            _unit_failure(report, "NARRATIVE-TARGET-MISSING", "directive doc id not found", [doc_id])
            continue
        failures = _validate_narrative_text(text, slot_registry, facts, limit=MAX_TEXT_LENGTHS["directive_phrasing"])
        if failures:
            _unit_failure(report, "NARRATIVE-TEXT-VALIDATION-FAILED", doc_id, failures)
            continue
        directive_rows.append({"doc_id": doc_id, "text": text})
    if directive_rows:
        sanitized["directive_phrasings"] = directive_rows
    blurb_rows = []
    for row in response.get("frontend_blurbs") or []:
        if not isinstance(row, dict):
            _unit_failure(report, "NARRATIVE-FRONTEND-BLURB-NOT-OBJECT", "frontend_blurbs row")
            continue
        unknown_row = sorted(key for key in row.keys() if key not in {"target_id", "text"})
        if unknown_row:
            _unit_failure(report, "NARRATIVE-FRONTEND-BLURB-UNKNOWN-FIELD", row.get("target_id") or "", unknown_row)
            continue
        target_id = row.get("target_id") or ""
        allowed_targets = doc_ids | {row.get("event_id") for row in facts.get("events") or []} | {"monthly_report", facts.get("candidate_id")}
        if target_id not in allowed_targets:
            _unit_failure(report, "NARRATIVE-TARGET-MISSING", "frontend target id not found", [target_id])
            continue
        text = row.get("text") or ""
        failures = _validate_narrative_text(text, slot_registry, facts, limit=MAX_TEXT_LENGTHS["frontend_blurb"])
        if failures:
            _unit_failure(report, "NARRATIVE-TEXT-VALIDATION-FAILED", target_id, failures)
            continue
        blurb_rows.append({"target_id": target_id, "text": text})
    if blurb_rows:
        sanitized["frontend_blurbs"] = blurb_rows
    return sanitized, report


def _with_template_fallback_units(primary, template):
    primary = deepcopy(primary or {})
    template = deepcopy(template or {})
    fallback_units = {}
    report = primary.setdefault("monthly_report_prose", {})
    template_report = template.get("monthly_report_prose") or {}
    if isinstance(report, dict) and isinstance(template_report, dict):
        for key, text in template_report.items():
            if key not in report:
                report[key] = text
                fallback_units["monthly_report_prose.%s" % key] = "template_fallback"
    for collection, id_key, text_key in (
        ("document_bodies", "doc_id", "body"),
        ("directive_phrasings", "doc_id", "text"),
        ("frontend_blurbs", "target_id", "text"),
    ):
        rows = primary.setdefault(collection, [])
        if not isinstance(rows, list):
            rows = []
            primary[collection] = rows
        existing = {row.get(id_key) for row in rows if isinstance(row, dict)}
        for row in template.get(collection) or []:
            if not isinstance(row, dict):
                continue
            row_id = row.get(id_key)
            if row_id not in existing:
                rows.append(row)
                fallback_units["%s.%s" % (collection, row_id)] = "template_fallback"
    return primary, fallback_units


def merge_candidate(narrative_fill, engine_structure):
    merged = deepcopy(engine_structure or {})
    facts = extract_narrative_facts(merged)
    slot_registry = facts["slot_registry"]
    advisories = []
    if not isinstance(narrative_fill, dict):
        narrative_fill = {}
    narrative_source = str(narrative_fill.get("_narrative_source") or "llm")
    prompt_version = str(narrative_fill.get("_prompt_version") or "")
    provider = str(narrative_fill.get("_provider") or "")
    model = str(narrative_fill.get("_model") or "")
    call_log = narrative_fill.get("_narrative_call_log") if isinstance(narrative_fill.get("_narrative_call_log"), dict) else {}
    sanitized, validation = validate_narrative_response(narrative_fill, facts)
    advisories.extend(validation.get("unit_failures") or [])
    fallback_units = {}
    if narrative_source == "llm":
        template_fill = template_fallback_renderer(merged)
        template_sanitized, template_validation = validate_narrative_response(template_fill, facts)
        if template_validation.get("unit_failures"):
            advisories.extend(template_validation.get("unit_failures") or [])
        sanitized, fallback_units = _with_template_fallback_units(sanitized, template_sanitized)
        for unit in sorted(fallback_units):
            advisories.append(
                {
                    "code": "NARRATIVE-UNIT-TEMPLATE-FALLBACK",
                    "message": unit,
                    "details": ["LLM unit missing or invalid; local template used"],
                    "severity": "soft",
                }
            )
    allowed = {key: deepcopy(sanitized.get(key)) for key in ALLOWED_TOP_LEVEL_TEXT_KEYS if key in sanitized}
    unit_sources = {}
    llm_unit_count = 0
    fallback_unit_count = 0
    report = allowed.get("monthly_report_prose")
    if isinstance(report, dict):
        target = merged.setdefault("monthly_report_candidate", {})
        overlay = {}
        for key, text in report.items():
            unit_key = "monthly_report_prose.%s" % key
            failures = _validate_narrative_text(text, slot_registry, facts, limit=MAX_TEXT_LENGTHS["monthly_report_prose"])
            if failures:
                advisories.append({"code": "NARRATIVE-TEXT-VALIDATION-FAILED", "message": key, "details": failures, "severity": "soft"})
                continue
            rendered, render_failures = _render_narrative_unit(text, slot_registry, facts, limit=MAX_TEXT_LENGTHS["monthly_report_prose"])
            if render_failures:
                advisories.append({"code": "NARRATIVE-RENDER-VALIDATION-FAILED", "message": key, "details": render_failures, "severity": "soft"})
                continue
            overlay[key] = rendered
            unit_source = fallback_units.get(unit_key) or narrative_source
            unit_sources[unit_key] = unit_source
            if unit_source == "llm":
                llm_unit_count += 1
            elif unit_source == "template_fallback":
                fallback_unit_count += 1
        if overlay:
            target["narrative_overlay"] = overlay
    doc_bodies = allowed.get("document_bodies")
    if isinstance(doc_bodies, list):
        docs = {doc.get("document_id"): doc for doc in merged.get("documents") or [] if isinstance(doc, dict)}
        for row in doc_bodies:
            if not isinstance(row, dict):
                continue
            doc_id = row.get("doc_id")
            if doc_id not in docs:
                advisories.append({"code": "NARRATIVE-TARGET-MISSING", "message": "document id not found", "details": [doc_id], "severity": "soft"})
                continue
            text = row.get("body") or ""
            unit_key = "document_bodies.%s" % doc_id
            failures = _validate_narrative_text(text, slot_registry, facts, limit=MAX_TEXT_LENGTHS["document_body"])
            if failures:
                advisories.append({"code": "NARRATIVE-TEXT-VALIDATION-FAILED", "message": doc_id, "details": failures, "severity": "soft"})
                continue
            rendered, render_failures = _render_narrative_unit(text, slot_registry, facts, limit=MAX_TEXT_LENGTHS["document_body"])
            if render_failures:
                advisories.append({"code": "NARRATIVE-RENDER-VALIDATION-FAILED", "message": doc_id, "details": render_failures, "severity": "soft"})
                continue
            docs[doc_id]["narrative_body"] = rendered
            unit_source = fallback_units.get(unit_key) or narrative_source
            unit_sources[unit_key] = unit_source
            if unit_source == "llm":
                llm_unit_count += 1
            elif unit_source == "template_fallback":
                fallback_unit_count += 1
    directive_rows = allowed.get("directive_phrasings")
    if isinstance(directive_rows, list):
        docs = {doc.get("document_id"): doc for doc in merged.get("documents") or [] if isinstance(doc, dict)}
        for row in directive_rows:
            if not isinstance(row, dict):
                continue
            doc_id = row.get("doc_id")
            if doc_id not in docs:
                advisories.append({"code": "NARRATIVE-TARGET-MISSING", "message": "directive doc id not found", "details": [doc_id], "severity": "soft"})
                continue
            text = row.get("text") or ""
            unit_key = "directive_phrasings.%s" % doc_id
            failures = _validate_narrative_text(text, slot_registry, facts, limit=MAX_TEXT_LENGTHS["directive_phrasing"])
            if failures:
                advisories.append({"code": "NARRATIVE-TEXT-VALIDATION-FAILED", "message": doc_id, "details": failures, "severity": "soft"})
                continue
            rendered, render_failures = _render_narrative_unit(text, slot_registry, facts, limit=MAX_TEXT_LENGTHS["directive_phrasing"])
            if render_failures:
                advisories.append({"code": "NARRATIVE-RENDER-VALIDATION-FAILED", "message": doc_id, "details": render_failures, "severity": "soft"})
                continue
            docs[doc_id]["narrative_directive_phrasing"] = rendered
            unit_source = fallback_units.get(unit_key) or narrative_source
            unit_sources[unit_key] = unit_source
            if unit_source == "llm":
                llm_unit_count += 1
            elif unit_source == "template_fallback":
                fallback_unit_count += 1
    frontend_blurbs = allowed.get("frontend_blurbs")
    if isinstance(frontend_blurbs, list):
        overlay = []
        for row in frontend_blurbs:
            if not isinstance(row, dict):
                continue
            target_id = row.get("target_id") or ""
            text = row.get("text") or ""
            unit_key = "frontend_blurbs.%s" % target_id
            failures = _validate_narrative_text(text, slot_registry, facts, limit=MAX_TEXT_LENGTHS["frontend_blurb"])
            if failures:
                advisories.append({"code": "NARRATIVE-TEXT-VALIDATION-FAILED", "message": target_id, "details": failures, "severity": "soft"})
                continue
            rendered, render_failures = _render_narrative_unit(text, slot_registry, facts, limit=MAX_TEXT_LENGTHS["frontend_blurb"])
            if render_failures:
                advisories.append({"code": "NARRATIVE-RENDER-VALIDATION-FAILED", "message": target_id, "details": render_failures, "severity": "soft"})
                continue
            overlay.append({"target_id": target_id, "text": rendered})
            unit_source = fallback_units.get(unit_key) or narrative_source
            unit_sources[unit_key] = unit_source
            if unit_source == "llm":
                llm_unit_count += 1
            elif unit_source == "template_fallback":
                fallback_unit_count += 1
        if overlay:
            merged.setdefault("monthly_report_candidate", {})["frontend_blurbs_overlay"] = overlay
    if narrative_source == "llm":
        if llm_unit_count and fallback_unit_count:
            final_source = "mixed"
        elif llm_unit_count:
            final_source = "llm"
        else:
            final_source = "template_fallback"
    elif narrative_source == "disabled":
        final_source = "disabled"
    else:
        final_source = "template_fallback"
    hidden = merged.setdefault("hidden_backend", {})
    hidden["narrative_overlay"] = {
        "narrative_source": final_source,
        "provider": provider or None,
        "model": model or None,
        "prompt_version": prompt_version or NARRATIVE_PROMPT_VERSION,
        "facts_digest": facts["facts_digest"],
        "slot_registry_digest": facts.get("slot_registry_digest"),
        "response_digest": validation.get("response_digest"),
        "validation_result": {
            "advisories": advisories,
            "accepted": validation.get("accepted") is True,
            "fallback_unit_count": fallback_unit_count,
            "llm_unit_count": llm_unit_count,
            "forbidden_paths": validation.get("forbidden_paths") or [],
        },
        "fallback_reasons": [row.get("code") for row in advisories],
        "unit_sources": unit_sources,
    }
    if call_log:
        hidden["narrative_overlay"]["call_log"] = call_log
    if advisories:
        hidden.setdefault("advisory_notes", []).extend(advisories)
    return merged


def template_fallback_renderer(candidate):
    facts = extract_narrative_facts(candidate)
    doc_bodies = []
    directive_rows = []
    for doc in facts.get("documents") or []:
        doc_id = doc.get("doc_id")
        if not doc_id:
            continue
        doc_bodies.append(
            {
                "doc_id": doc_id,
                "body": _template_document_body(doc),
            }
        )
        directive_rows.append(
            {
                "doc_id": doc_id,
                "text": _template_directive_phrase(doc),
            }
        )
    return {
        "_narrative_source": "template_fallback",
        "_prompt_version": "template-fallback-v1",
        "monthly_report_prose": {
            "summary": "本月为 {{MONTH:year_month}}，各机关来文已经按总书记办公室收文程序汇总。",
            "analysis": "本月呈阅文字以承办机关来文、会议材料和后续检查责任为基础，只整理可公开阅处的正式表述。",
            "risk_note": "凡涉及执行、财政、共和国和干部事项，均应写明责任机关和复查期限。",
            "recommended_framing": "文件口径应采用苏共中央和苏联国家机关正式文风，突出程序、职责、现象和连续办理。",
        },
        "document_bodies": doc_bodies,
        "directive_phrasings": directive_rows,
        "frontend_blurbs": [
            {
                "target_id": "monthly_report",
                "text": "本月材料已形成，公开说明以程序性文字为准。",
            }
        ],
    }


def _template_document_body(doc):
    doc_id = doc.get("doc_id")
    issuer = doc.get("issuer") or doc.get("receiving_agency") or "呈报机关"
    receiving = doc.get("receiving_agency") or "苏共中央书记处"
    topic_summary = doc.get("topic_summary") or "有关现象已由承办机关列入本月材料，须按中央办公程序核明。"
    voice = doc.get("narrative_voice")
    if voice == "cpsu_politburo_resolution":
        return (
            "密级：内部\n"
            "苏共中央政治局决议稿\n"
            "题名：{{DOC:%s.title}}\n\n"
            "一、审议根据\n"
            "本件根据总书记阅批材料、书记处传阅意见和政治局会议集体审议情况整理。原呈文只作为事实来源，承办权限须依中央机关职责另行核明。\n\n"
            "二、决议正文\n"
            "苏共中央政治局认为，%s 有必要纳入党的中央委员会统一口径处理。责成有关牵头机关会同会签机关补明责任边界、办理期限和执行条件；凡涉及干部、共和国权限、财政物资或法律程序者，不得以一般批示替代正式程序。\n\n"
            "三、检查办法\n"
            "书记处负责将本决议列入下月检查，承办机关须以正式文件报告执行中已经显露的现象、阻滞和需中央再定事项。"
        ) % (doc_id, topic_summary)
    if voice == "soviet_ministry_file":
        return (
            "密级：内部\n"
            "呈送机关：%s\n"
            "收文机关：%s\n"
            "题名：{{DOC:%s.title}}\n\n"
            "一、上报根据\n"
            "本件由%s依照全联盟机关职责整理上报，供中央按部长会议和苏共中央书记处程序阅处。材料只陈述已经进入机关渠道的现象，不以地方零散事务替代中央办理事项。\n\n"
            "二、所见情况\n"
            "%s 报告称，相关问题已经在部门承接、共和国协同、财政物资或群众反应中出现连带影响。需继续区分部委职责、共和国执行和中央再定事项，避免把技术性细节扩大为一般政治结论。\n\n"
            "三、办理意见\n"
            "建议由%s按职责提出办理办法，会同相关机关列明责任边界、会签范围和下月复查口径；需政治局或书记处审定的事项，另按中央文件程序办理。"
        ) % (issuer, receiving, doc_id, issuer, issuer, issuer)
    if voice == "cpsu_central_department_file":
        return (
            "密级：内部\n"
            "苏共中央机关内部呈阅件\n"
            "题名：{{DOC:%s.title}}\n\n"
            "一、文件形成根据\n"
            "本件依据本月已登记的中央机关材料和书记处办公程序整理，供总书记和有关书记阅处。凡牵涉干部、宣传、组织纪律、共和国党委承接或群众工作者，均须写明党的机关责任边界。\n\n"
            "二、情况说明\n"
            "%s 材料显示，相关现象已在机关执行、地方党组织承接和后续检查安排中显露影响。文件只列入已登记事实和程序意见，不以概括口号代替组织处理。\n\n"
            "三、办理口径\n"
            "建议责成有关中央部门按职责提出落实办法；涉及政治局、书记处或组织程序继续审定的，另按中央文件程序办理，并列入下月复查。"
        ) % (doc_id, issuer)
    return (
        "密级：内部\n"
        "题名：{{DOC:%s.title}}\n"
        "收文机关：%s\n\n"
        "一、文件形成根据\n"
        "本件依据本月已登记的呈文、部委来文和会议材料整理，供中央按既定办公程序阅处。来文所涉事项不作为一般事务摘录处理，凡牵涉联盟机关、共和国承接、财政物资或干部程序者，均需写明责任机关和办理边界。\n\n"
        "二、所见情况\n"
        "%s 有关承办机关报告，相关现象已在机关执行、地方承接和后续检查安排中显露影响。材料只陈述已经进入卷宗的情况，不以概括口号替代事实和程序。\n\n"
        "三、办理意见\n"
        "建议责成有关机关按职责提出落实办法，列明牵头机关、协同机关、办理期限和下月复查口径；需要政治局或书记处继续审定的事项，另按中央文件程序办理。"
    ) % (doc_id, receiving, topic_summary)


def _template_directive_phrase(doc):
    doc_id = doc.get("doc_id")
    voice = doc.get("narrative_voice")
    if voice == "cpsu_politburo_resolution":
        return "请按《{{DOC:%s.title}}》所列政治局集体审议口径办理，先核明牵头机关、会签边界和下月检查事项。" % doc_id
    if voice == "soviet_ministry_file":
        return "请按《{{DOC:%s.title}}》所列部委上报口径审慎办理，并由有关机关补明执行条件和复查期限。" % doc_id
    return "请按《{{DOC:%s.title}}》所列程序审慎办理，并将执行情况列入后续汇报。" % doc_id
