"""Canonical directive compiler: directive text -> adjudicated input specs."""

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
    from .forbidden_field_guard import FORBIDDEN_FIELD_KEYS, guard_llm_payload, structured_rejection
    from .secrets import load_secret_config, provider_profile, redact_secret
except ImportError:
    from forbidden_field_guard import FORBIDDEN_FIELD_KEYS, guard_llm_payload, structured_rejection
    from secrets import load_secret_config, provider_profile, redact_secret


DIRECTIVE_COMPILER_VERSION = "directive-compiler-v1"
DIRECTIVE_ADJUDICATOR_VERSION = "directive-adjudicator-v1"

ALLOWED_DIRECTIVE_SOURCE_TYPES = {
    "player_submitted_directive",
    "scripted_fixture_directive",
    "confirmed_ai_drafted_directive",
    "imported_canonical_directive",
}
DISALLOWED_DIRECTIVE_SOURCE_TYPES = {
    "monthly_report_narrative",
    "frontend_blurb",
    "llm_decorative_text",
    "posthoc_analysis",
    "counterfactual_report",
    "freeworld_report",
    "narrative_artifact",
}
ALLOWED_DECISIONS = {
    "approve",
    "reject",
    "delay",
    "pilot",
    "revise",
    "conditioned_approval",
    "escalate_review",
    "delegate",
    "request_report",
    "unclear",
}
ALLOWED_INTENSITY = {"none", "low", "medium", "high", "unclear"}
ALLOWED_IMPLEMENTATION_MODE = {"immediate", "phased", "pilot", "conditional", "deferred", "unclear"}
ALLOWED_INSTRUMENT_TYPES = {
    "order",
    "instruction",
    "approval",
    "veto",
    "request_for_revision",
    "pilot_authorization",
    "implementation_constraint",
    "coordination_request",
    "unclear",
}
ALLOWED_POLICY_AREAS = {
    "industrial",
    "fiscal",
    "supply",
    "cadre",
    "party",
    "glasnost",
    "republic",
    "security",
    "foreign",
    "agriculture",
    "consumer",
    "constitutional",
    "general",
    "unclear",
}
ALLOWED_DEPARTMENTS = {
    "industrial",
    "fiscal",
    "planning",
    "organization",
    "secretariat",
    "council_ministers",
    "gosplan",
    "finance_ministry",
    "party_apparatus",
    "local_authority",
    "security",
    "agriculture",
}
ALLOWED_POLICY_PARAMS = {
    "execution_pace",
    "pilot_scope",
    "coordination_level",
    "review_intensity",
    "implementation_constraint",
    "central_policy_orientation",
}
ALLOWED_INPUT_INDICATORS = {
    "external_pressure",
    "oil_price_pressure",
    "grain_import_pressure",
    "international_credit_pressure",
    "external_security_pressure",
    "public_opinion_signal",
}
ALLOWED_SPEC_OPS = {
    "set_policy_param",
    "enqueue_policy_signal",
    "alter_document_decision",
    "request_followup_document",
    "set_event_handling_mode",
    "perturb_input_indicator",
    "create_directive_input_event",
}
ALLOWED_SIGNALS = {"tighten", "relax", "delay", "coordinate", "pilot", "review", "delegate", "escalate"}
ALLOWED_EVENT_TYPES = {
    "implementation_constraint",
    "coordination_order",
    "pilot_instruction",
    "review_request",
    "risk_warning",
}
ALLOWED_EVENT_HANDLING_MODES = {"suppress", "escalate", "monitor", "delegate", "investigate", "coordinate"}
ALLOWED_INPUT_CONSTRAINT_TYPES = {"deadline", "budget_cap", "quota", "scope", "stated_goal"}
ALLOWED_FEASIBILITY_GRADES = {"A", "B", "C", "D", "unknown"}
ALLOWED_RESIDUAL_POLICIES = {"none", "review_next_month", "multi_month_monitoring", "until_revoked", "unknown"}
FORBIDDEN_DIRECTIVE_FIELDS = set(FORBIDDEN_FIELD_KEYS) | {
    "frontend_projection",
    "candidate_state",
    "actual_result",
    "result_indicator",
    "industrial_order",
}
RESULT_TARGET_TERMS = {"提升至", "提高到", "达到", "降至", "降低到", "分以上", "分以下"}
NAKED_NUMBER_PATTERN = re.compile(r"\d+(?:\.\d+)?")


def stable_digest(value):
    return hashlib.sha256(
        json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def _utc_now():
    return datetime.utcnow().isoformat(timespec="seconds") + "Z"


def _text_digest(text):
    normalized = re.sub(r"\s+", " ", str(text or "").strip())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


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


def first_json_object(text):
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
    raise RuntimeError("directive compiler response is not a JSON object")


def build_raw_directive_document(directive, *, month, timeline_id="main"):
    directive = directive if isinstance(directive, dict) else {}
    text = " ".join(
        part
        for part in (
            directive.get("raw_text") or "",
            directive.get("special_directive_text") or "",
            directive.get("directive_text") or "",
        )
        if str(part or "").strip()
    ).strip()
    source_type = str(directive.get("source_type") or "player_submitted_directive")
    created_by = str(directive.get("created_by") or ("llm_confirmed" if source_type == "confirmed_ai_drafted_directive" else "player"))
    raw = {
        "directive_id": directive.get("directive_id") or "DIR-%s" % stable_digest({"text": text, "month": month.get("month_id")})[:12],
        "month": month.get("month_id") if isinstance(month, dict) else str(month or ""),
        "timeline_id": timeline_id or "main",
        "source_type": source_type,
        "author_role": directive.get("author_role") or "player",
        "text": text,
        "related_doc_ids": [str(item) for item in directive.get("related_doc_ids") or ([directive.get("document_id")] if directive.get("document_id") else []) if item],
        "related_event_ids": [str(item) for item in directive.get("related_event_ids") or [] if item],
        "created_by": created_by,
        "created_at": directive.get("created_at") or "",
        "whether_confirmed": directive.get("whether_confirmed") is not False,
        "allowed_to_affect_state": directive.get("allowed_to_affect_state") is not False,
        "provenance": deepcopy(directive.get("provenance") or {}),
    }
    raw["content_digest"] = directive.get("content_digest") or _text_digest(text)
    return raw


def build_directive_compilation_request(raw_directive, context=None):
    context = context if isinstance(context, dict) else {}
    return {
        "request_type": "DirectiveCompilationRequest",
        "compiler_version": DIRECTIVE_COMPILER_VERSION,
        "directive": deepcopy(raw_directive or {}),
        "context": {
            "month": raw_directive.get("month") if isinstance(raw_directive, dict) else "",
            "timeline_id": raw_directive.get("timeline_id") if isinstance(raw_directive, dict) else "main",
            "available_documents": context.get("available_documents") or [],
            "available_events": context.get("available_events") or [],
            "allowed_policy_areas": sorted(ALLOWED_POLICY_AREAS),
            "allowed_departments": sorted(ALLOWED_DEPARTMENTS),
            "allowed_policy_params": sorted(ALLOWED_POLICY_PARAMS),
            "allowed_input_indicators": sorted(ALLOWED_INPUT_INDICATORS),
            "allowed_decisions": sorted(ALLOWED_DECISIONS),
            "allowed_intensity": sorted(ALLOWED_INTENSITY),
            "allowed_feasibility_grades": sorted(ALLOWED_FEASIBILITY_GRADES),
            "allowed_residual_policies": sorted(ALLOWED_RESIDUAL_POLICIES),
        },
        "output_schema": "DirectiveInputHypothesis",
        "required_output_fields": [
            "directive_id",
            "month",
            "timeline_id",
            "compiler_version",
            "parsed_intent",
            "proposed_input_specs",
            "mechanism_selector_hints",
            "quoted_text_spans",
            "uncertainties",
            "confidence",
            "requires_human_review",
            "operational_metadata",
        ],
        "allowed_input_ops": sorted(ALLOWED_SPEC_OPS),
        "forbidden_fields": sorted(FORBIDDEN_DIRECTIVE_FIELDS),
        "few_shot": [
            {
                "input": "同意试行，由工业部门会同财政部门提出执行细则，先在两地试点。",
                "output": {
                    "confidence": "medium",
                    "requires_human_review": False,
                    "parsed_intent": {
                        "decision": "pilot",
                        "policy_area": "industrial",
                        "responsible_departments": ["industrial", "fiscal"],
                        "implementation_mode": "pilot",
                        "intensity": "medium",
                        "feasibility_grade": "B",
                        "review_month": "next_month",
                        "residual_effect": {"policy": "review_next_month"},
                    },
                    "proposed_input_specs": [
                        {
                            "op": "enqueue_policy_signal",
                            "signal_type": "pilot",
                            "policy_area": "industrial",
                            "intensity": "medium",
                            "executing_agencies": ["industrial", "fiscal"],
                            "review_month": "next_month",
                            "residual_effect": {"policy": "review_next_month"},
                        },
                        {
                            "op": "request_followup_document",
                            "topic": "执行细则",
                            "responsible_departments": ["industrial", "fiscal"],
                            "due_month": "next_month",
                        },
                    ],
                    "mechanism_selector_hints": [],
                    "quoted_text_spans": [],
                    "uncertainties": [],
                },
            },
            {
                "input": "要在三个月内将工业秩序提升至 80 分以上。",
                "output": {
                    "confidence": "medium",
                    "requires_human_review": False,
                    "parsed_intent": {"decision": "approve", "policy_area": "industrial", "intensity": "high"},
                    "input_constraints": [
                        {
                            "constraint_type": "deadline",
                            "raw_text": "三个月内",
                            "normalized_value": "3 months",
                            "is_result_target": False,
                            "may_affect_engine_result_directly": False,
                        },
                        {
                            "constraint_type": "stated_goal",
                            "raw_text": "工业秩序提升至 80 分以上",
                            "normalized_value": "quoted target only",
                            "is_result_target": True,
                            "may_affect_engine_result_directly": False,
                        },
                    ],
                    "proposed_input_specs": [
                        {
                            "op": "create_directive_input_event",
                            "event_type": "implementation_constraint",
                            "policy_area": "industrial",
                            "intensity": "high",
                        }
                    ],
                    "mechanism_selector_hints": [],
                    "quoted_text_spans": [{"span_id": "span-goal-1", "text": "工业秩序提升至 80 分以上", "supports_field": "input_constraints[1]"}],
                    "uncertainties": [],
                },
            },
        ],
    }


def _compiler_request_body(config, request_payload):
    profile = provider_profile(config.get("provider"))
    model = config.get("primary_model") or profile.get("default_model")
    effort = config.get("reasoning_effort") or profile.get("reasoning_effort") or "high"
    instructions = (
        "You are not generating simulation state. You only extract structured input hypotheses from canonical directive text. "
        "Return exactly one JSON object matching DirectiveInputHypothesis. "
        "Always include directive_id, month, timeline_id, compiler_version, parsed_intent, proposed_input_specs, "
        "mechanism_selector_hints, quoted_text_spans, uncertainties, confidence, and requires_human_review. "
        "For clear approve, pilot, delay, or reject directives, set confidence to medium or high and requires_human_review to false. "
        "Do not output indicators, numeric_flows, hard_state, hidden_backend, committed_state, old_value, new_value, delta, exact_delta, modifier, or candidate state. "
        "If the directive states a numerical goal, preserve it as input_constraints or quoted_text_spans, not as actual result. "
        "For every proposed input spec, include input-side operational metadata when inferable: feasibility_grade A/B/C/D, executing_agencies, review_month, and residual_effect policy. "
        "If ambiguous, set confidence low and requires_human_review true. Unknown content goes to uncertainties."
    )
    prompt_text = _safe_json(request_payload, limit=50000)
    if config.get("api_style") == "responses":
        return {
            "model": model,
            "instructions": instructions,
            "input": prompt_text,
            "reasoning": {"effort": effort},
            "text": {"format": {"type": "json_object"}},
            "max_output_tokens": 2600,
        }
    return {
        "model": model,
        "messages": [
            {"role": "system", "content": instructions},
            {"role": "user", "content": prompt_text},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.2,
        "max_tokens": 2600,
    }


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
                    raise RuntimeError("model refused DirectiveCompilationRequest")
                parts.append(str(content.get("text") or ""))
    return "".join(parts)


def call_directive_compiler_llm(raw_directive, context=None, *, retries=1):
    config = load_secret_config()
    profile = provider_profile(config.get("provider"))
    api_key = config.get("openai_api_key") or ""
    if not api_key:
        raise RuntimeError("directive compiler has no configured API key")
    request_payload = build_directive_compilation_request(raw_directive, context)
    body = _compiler_request_body(config, request_payload)
    request_bytes = json.dumps(body, ensure_ascii=False).encode("utf-8")
    call_log = {
        "phase": "directive_compiler",
        "directive_id": raw_directive.get("directive_id"),
        "directive_digest": raw_directive.get("content_digest"),
        "compiler_version": DIRECTIVE_COMPILER_VERSION,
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
            text = _extract_text(response_payload)
            parsed = first_json_object(text)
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
            parsed["_compiler_call_log"] = call_log
            return parsed
        except urllib.error.HTTPError as exc:
            try:
                safe_error = redact_secret(exc.read().decode("utf-8", errors="replace")[:1200], api_key)
            except Exception:
                safe_error = redact_secret(str(exc), api_key)
            last_error = RuntimeError("directive compiler HTTP %s: %s" % (getattr(exc, "code", ""), safe_error))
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
    raise last_error or RuntimeError("directive compiler failed")


def _source_validation(raw_directive):
    failures = []
    if not isinstance(raw_directive, dict):
        return ["directive_not_object"]
    source_type = raw_directive.get("source_type")
    if source_type in DISALLOWED_DIRECTIVE_SOURCE_TYPES:
        failures.append("directive_source_type_cannot_affect_state:%s" % source_type)
    if source_type not in ALLOWED_DIRECTIVE_SOURCE_TYPES:
        failures.append("directive_source_type_not_allowed:%s" % source_type)
    if raw_directive.get("whether_confirmed") is not True:
        failures.append("directive_not_confirmed")
    if raw_directive.get("allowed_to_affect_state") is not True:
        failures.append("directive_not_allowed_to_affect_state")
    if not raw_directive.get("content_digest"):
        failures.append("directive_missing_content_digest")
    if not raw_directive.get("month"):
        failures.append("directive_missing_month")
    if not raw_directive.get("text"):
        failures.append("directive_empty_text")
    return failures


def _known_root_fields():
    return {
        "directive_id",
        "month",
        "timeline_id",
        "compiler_version",
        "parsed_intent",
        "proposed_input_specs",
        "mechanism_selector_hints",
        "quoted_text_spans",
        "input_constraints",
        "uncertainties",
        "confidence",
        "requires_human_review",
        "operational_metadata",
        "_compiler_call_log",
    }


def _safe_list(value):
    return value if isinstance(value, list) else []


def _as_string_list(value):
    return [str(item) for item in _safe_list(value) if item not in (None, "")]


class LocalDirectiveAdjudicator:
    def __init__(self, context=None):
        self.context = context if isinstance(context, dict) else {}
        self.current_hypothesis = {}

    def adjudicate(self, raw_directive, hypothesis):
        self.current_hypothesis = hypothesis if isinstance(hypothesis, dict) else {}
        rejected = []
        warnings = []
        source_failures = _source_validation(raw_directive)
        for failure in source_failures:
            rejected.append({"reason": failure, "path": "directive.source"})
        if not isinstance(hypothesis, dict):
            return self._result("reject", raw_directive, [], rejected + [{"reason": "hypothesis_not_object", "path": "$"}], warnings)
        guard = guard_llm_payload(hypothesis, context="directive_compiler", output_type="DirectiveInputHypothesis", forbidden_keys=FORBIDDEN_DIRECTIVE_FIELDS)
        if guard.get("forbidden_paths"):
            return self._result(
                "reject",
                raw_directive,
                [],
                rejected + [{"reason": "forbidden_result_or_state_field", "path": path} for path in guard.get("forbidden_paths") or []],
                warnings,
                extra={"guard_report": guard},
            )
        unknown = sorted(key for key in hypothesis.keys() if key not in _known_root_fields())
        for key in unknown:
            rejected.append({"reason": "unknown_root_field", "path": key})
        if hypothesis.get("directive_id") not in (None, "", raw_directive.get("directive_id")):
            rejected.append({"reason": "directive_id_mismatch", "path": "directive_id"})
        if hypothesis.get("month") not in (None, "", raw_directive.get("month")):
            rejected.append({"reason": "month_mismatch", "path": "month"})
        intent = hypothesis.get("parsed_intent") if isinstance(hypothesis.get("parsed_intent"), dict) else {}
        self._validate_intent(intent, rejected, warnings)
        self._validate_quoted_numbers(raw_directive, hypothesis, warnings)
        specs = []
        for index, spec in enumerate(_safe_list(hypothesis.get("proposed_input_specs"))):
            validated, failures = self._validate_spec(raw_directive, spec, index)
            if failures:
                rejected.extend(failures)
            elif validated:
                specs.append(validated)
        confidence = str(hypothesis.get("confidence") or "low")
        requires_review = hypothesis.get("requires_human_review") is True or confidence == "low"
        if confidence not in {"low", "medium", "high"}:
            rejected.append({"reason": "confidence_not_allowed", "path": "confidence"})
        if rejected:
            return self._result("reject", raw_directive, [], rejected, warnings, extra={"guard_report": guard})
        if requires_review:
            return self._result("needs_human_review", raw_directive, [], [], warnings, requires_confirmation=True)
        if not specs:
            return self._result("needs_mechanism", raw_directive, [], [], warnings + [{"reason": "no_validated_input_specs"}])
        return self._result("accept", raw_directive, specs, [], warnings)

    def _validate_intent(self, intent, rejected, warnings):
        decision = str(intent.get("decision") or "unclear")
        if decision not in ALLOWED_DECISIONS:
            rejected.append({"reason": "decision_not_allowed", "path": "parsed_intent.decision"})
        policy_area = str(intent.get("policy_area") or "unclear")
        if policy_area not in ALLOWED_POLICY_AREAS:
            rejected.append({"reason": "policy_area_not_allowed", "path": "parsed_intent.policy_area"})
        intensity = str(intent.get("intensity") or "unclear")
        if intensity not in ALLOWED_INTENSITY:
            rejected.append({"reason": "intensity_not_allowed", "path": "parsed_intent.intensity"})
        implementation = str(intent.get("implementation_mode") or "unclear")
        if implementation not in ALLOWED_IMPLEMENTATION_MODE:
            rejected.append({"reason": "implementation_mode_not_allowed", "path": "parsed_intent.implementation_mode"})
        instrument = str(intent.get("instrument_type") or "unclear")
        if instrument not in ALLOWED_INSTRUMENT_TYPES:
            rejected.append({"reason": "instrument_type_not_allowed", "path": "parsed_intent.instrument_type"})
        for department in _as_string_list(intent.get("responsible_departments")):
            if department not in ALLOWED_DEPARTMENTS:
                rejected.append({"reason": "department_not_allowed", "path": "parsed_intent.responsible_departments"})
        feasibility = str(intent.get("feasibility_grade") or "unknown")
        if feasibility not in ALLOWED_FEASIBILITY_GRADES:
            rejected.append({"reason": "feasibility_grade_not_allowed", "path": "parsed_intent.feasibility_grade"})
        for constraint in _safe_list(intent.get("input_constraints")) + _safe_list(intent.get("constraints")):
            if isinstance(constraint, dict) and constraint.get("may_affect_engine_result_directly") is True:
                rejected.append({"reason": "input_constraint_may_not_directly_affect_result", "path": "parsed_intent.input_constraints"})
        if decision == "unclear":
            warnings.append({"reason": "directive_intent_unclear"})

    def _validate_quoted_numbers(self, raw_directive, hypothesis, warnings):
        text = raw_directive.get("text") or ""
        if not NAKED_NUMBER_PATTERN.search(text):
            return
        constraints = _safe_list(hypothesis.get("input_constraints")) + _safe_list((hypothesis.get("parsed_intent") or {}).get("input_constraints"))
        quoted = _safe_list(hypothesis.get("quoted_text_spans"))
        if not constraints and not quoted:
            warnings.append({"reason": "directive_contains_numbers_without_explicit_input_constraint"})
        for constraint in constraints:
            if not isinstance(constraint, dict):
                continue
            if constraint.get("constraint_type") not in ALLOWED_INPUT_CONSTRAINT_TYPES:
                warnings.append({"reason": "input_constraint_type_not_registered", "value": constraint.get("constraint_type")})
            if constraint.get("is_result_target") is True and constraint.get("may_affect_engine_result_directly") is not False:
                warnings.append({"reason": "result_target_preserved_as_quote_only"})

    def _validate_spec(self, raw_directive, spec, index):
        path = "proposed_input_specs[%d]" % index
        if not isinstance(spec, dict):
            return None, [{"reason": "input_spec_not_object", "path": path}]
        guard = guard_llm_payload(spec, context="directive_input_spec", output_type="DirectiveInputSpec", forbidden_keys=FORBIDDEN_DIRECTIVE_FIELDS)
        if guard.get("forbidden_paths"):
            return None, [{"reason": "forbidden_result_or_state_field", "path": "%s.%s" % (path, item)} for item in guard.get("forbidden_paths") or []]
        op = str(spec.get("op") or "")
        failures = []
        if op not in ALLOWED_SPEC_OPS:
            failures.append({"reason": "input_spec_op_not_allowed", "path": "%s.op" % path})
            return None, failures
        month = spec.get("applicable_month") or raw_directive.get("month")
        if str(month) != str(raw_directive.get("month")) and op != "request_followup_document":
            failures.append({"reason": "applicable_month_mismatch", "path": "%s.applicable_month" % path})
        source_id = spec.get("source_directive_id") or raw_directive.get("directive_id")
        if source_id != raw_directive.get("directive_id"):
            failures.append({"reason": "source_directive_id_mismatch", "path": "%s.source_directive_id" % path})
        payload = deepcopy(spec)
        payload["source_directive_id"] = raw_directive.get("directive_id")
        payload["applicable_month"] = month
        metadata_context = dict(self.context)
        metadata_context["parsed_intent"] = (self.current_hypothesis.get("parsed_intent") or {})
        metadata_context["confidence"] = self.current_hypothesis.get("confidence")
        metadata = directive_operational_metadata(raw_directive, spec, metadata_context)
        for department in metadata.get("executing_agencies") or []:
            if department not in ALLOWED_DEPARTMENTS:
                failures.append({"reason": "executing_agency_not_allowed", "path": "%s.executing_agencies" % path})
        if metadata.get("feasibility_grade") not in ALLOWED_FEASIBILITY_GRADES:
            failures.append({"reason": "feasibility_grade_not_allowed", "path": "%s.feasibility_grade" % path})
        residual_policy = (metadata.get("residual_effect") or {}).get("policy")
        if residual_policy not in ALLOWED_RESIDUAL_POLICIES:
            failures.append({"reason": "residual_effect_policy_not_allowed", "path": "%s.residual_effect.policy" % path})
        if op == "set_policy_param":
            if payload.get("key") not in ALLOWED_POLICY_PARAMS:
                failures.append({"reason": "policy_param_not_allowed", "path": "%s.key" % path})
        elif op == "enqueue_policy_signal":
            if payload.get("signal_type") not in ALLOWED_SIGNALS:
                failures.append({"reason": "signal_type_not_allowed", "path": "%s.signal_type" % path})
            if payload.get("policy_area") not in ALLOWED_POLICY_AREAS:
                failures.append({"reason": "policy_area_not_allowed", "path": "%s.policy_area" % path})
            if payload.get("intensity") not in {"low", "medium", "high"}:
                failures.append({"reason": "intensity_not_allowed", "path": "%s.intensity" % path})
        elif op == "alter_document_decision":
            if not payload.get("doc_id"):
                failures.append({"reason": "doc_id_required", "path": "%s.doc_id" % path})
            if payload.get("decision") not in {"approve", "reject", "delay", "revise", "pilot", "conditioned_approval"}:
                failures.append({"reason": "document_decision_not_allowed", "path": "%s.decision" % path})
        elif op == "request_followup_document":
            if not payload.get("topic"):
                failures.append({"reason": "topic_required", "path": "%s.topic" % path})
            for department in _as_string_list(payload.get("responsible_departments")):
                if department not in ALLOWED_DEPARTMENTS:
                    failures.append({"reason": "department_not_allowed", "path": "%s.responsible_departments" % path})
        elif op == "set_event_handling_mode":
            if not payload.get("event_id"):
                failures.append({"reason": "event_id_required", "path": "%s.event_id" % path})
            if payload.get("mode") not in ALLOWED_EVENT_HANDLING_MODES:
                failures.append({"reason": "event_handling_mode_not_allowed", "path": "%s.mode" % path})
        elif op == "perturb_input_indicator":
            if payload.get("field") not in ALLOWED_INPUT_INDICATORS:
                failures.append({"reason": "perturb_input_indicator_requires_exogenous_input_field", "path": "%s.field" % path})
        elif op == "create_directive_input_event":
            if payload.get("event_type") not in ALLOWED_EVENT_TYPES:
                failures.append({"reason": "directive_input_event_type_not_allowed", "path": "%s.event_type" % path})
            if payload.get("policy_area") not in ALLOWED_POLICY_AREAS:
                failures.append({"reason": "policy_area_not_allowed", "path": "%s.policy_area" % path})
            if payload.get("intensity") not in {"low", "medium", "high"}:
                failures.append({"reason": "intensity_not_allowed", "path": "%s.intensity" % path})
        if failures:
            return None, failures
        return validated_input_spec(raw_directive, payload, path, metadata=metadata), []

    def _result(self, decision, raw_directive, specs, rejected, warnings, *, requires_confirmation=False, extra=None):
        payload = {
            "decision": decision,
            "validated_input_specs": specs,
            "rejected_parts": rejected,
            "warnings": warnings,
            "requires_confirmation": bool(requires_confirmation),
            "reason": decision,
            "provenance": {
                "directive_id": (raw_directive or {}).get("directive_id"),
                "directive_digest": (raw_directive or {}).get("content_digest"),
                "compiler_version": DIRECTIVE_COMPILER_VERSION,
                "adjudicator_version": DIRECTIVE_ADJUDICATOR_VERSION,
            },
        }
        payload["adjudication_digest"] = stable_digest(payload)
        if isinstance(extra, dict):
            payload.update(extra)
        return payload


def _month_number(month_id):
    try:
        return int(str(month_id or "").replace("M", ""))
    except (TypeError, ValueError):
        return 0


def next_month_id(month_id):
    number = _month_number(month_id)
    if number <= 0:
        return "next_month"
    return "M%02d" % (number + 1)


def _derive_feasibility_grade(spec):
    grade = str(spec.get("feasibility_grade") or "")
    if grade in ALLOWED_FEASIBILITY_GRADES:
        return grade
    confidence = str(spec.get("confidence") or "")
    intensity = str(spec.get("intensity") or "")
    op = str(spec.get("op") or "")
    if confidence == "high" and intensity in {"low", "medium"}:
        return "A"
    if op in {"request_followup_document", "set_event_handling_mode"}:
        return "A"
    if intensity == "high":
        return "C"
    if op in {"enqueue_policy_signal", "alter_document_decision", "create_directive_input_event"}:
        return "B"
    return "unknown"


def directive_operational_metadata(raw_directive, spec, context=None):
    context = context if isinstance(context, dict) else {}
    intent = context.get("parsed_intent") if isinstance(context.get("parsed_intent"), dict) else {}
    month_id = raw_directive.get("month")
    agencies = _as_string_list(spec.get("executing_agencies")) or _as_string_list(spec.get("responsible_departments"))
    agencies = agencies or _as_string_list(intent.get("responsible_departments"))
    if not agencies:
        agencies = ["planning"]
    review_month = str(spec.get("review_month") or spec.get("due_month") or intent.get("review_month") or "")
    if review_month in {"", "next_month"}:
        review_month = next_month_id(month_id)
    residual = spec.get("residual_effect") if isinstance(spec.get("residual_effect"), dict) else {}
    if not residual:
        residual = intent.get("residual_effect") if isinstance(intent.get("residual_effect"), dict) else {}
    residual_policy = str(residual.get("policy") or "")
    if not residual_policy:
        residual_policy = "review_next_month" if review_month else "unknown"
    metadata = {
        "feasibility_grade": _derive_feasibility_grade({**spec, "confidence": context.get("confidence") or spec.get("confidence")}),
        "executing_agencies": agencies,
        "review_month": review_month,
        "residual_effect": {
            "policy": residual_policy,
            "review_month": review_month,
            "description": str(residual.get("description") or "Residual effects remain input-side assumptions and require local engine settlement."),
        },
    }
    metadata["operational_metadata_digest"] = stable_digest(metadata)
    return metadata


def validated_input_spec(raw_directive, spec, source_path, *, metadata=None):
    payload = deepcopy(spec)
    operational_metadata = deepcopy(metadata or directive_operational_metadata(raw_directive, spec, {}))
    payload["operational_metadata"] = deepcopy(operational_metadata)
    input_type = {
        "set_policy_param": "directive_policy_param",
        "enqueue_policy_signal": "directive_policy_signal",
        "alter_document_decision": "document_decision",
        "request_followup_document": "followup_request",
        "set_event_handling_mode": "event_handling_mode",
        "perturb_input_indicator": "input_indicator_perturbation",
        "create_directive_input_event": "directive_input_event",
    }.get(spec.get("op"), "directive_input")
    result = {
        "input_id": "DIN-%s" % stable_digest({"directive": raw_directive.get("directive_id"), "spec": spec})[:12].upper(),
        "input_type": input_type,
        "applicable_month": spec.get("applicable_month") or raw_directive.get("month"),
        "source_directive_id": raw_directive.get("directive_id"),
        "source_span_ids": [source_path],
        "payload": payload,
        "operational_metadata": operational_metadata,
        "feasibility_grade": operational_metadata.get("feasibility_grade"),
        "executing_agencies": operational_metadata.get("executing_agencies") or [],
        "review_month": operational_metadata.get("review_month"),
        "residual_effect": operational_metadata.get("residual_effect") or {},
        "epistemic_status": "canonical_input",
        "confidence": "medium",
    }
    result["adjudication_digest"] = stable_digest(result)
    return result


def engine_input_queue_from_adjudication(adjudication):
    if not isinstance(adjudication, dict) or adjudication.get("decision") != "accept":
        return []
    rows = []
    for spec in adjudication.get("validated_input_specs") or []:
        if not isinstance(spec, dict):
            continue
        guard = guard_llm_payload(spec, context="engine_input_queue", output_type="ValidatedDirectiveInputSpec", forbidden_keys=FORBIDDEN_DIRECTIVE_FIELDS)
        if guard.get("forbidden_paths"):
            continue
        rows.append(deepcopy(spec))
    return rows


def _local_rule_hypothesis(raw_directive):
    text = raw_directive.get("text") or ""
    decision = "unclear"
    signal = "review"
    mode = "unclear"
    intensity = "medium"
    if any(term in text for term in ("不同意", "否决", "暂不实施", "缓议", "待", "再议")):
        decision = "delay"
        signal = "delay"
        mode = "deferred"
    elif any(term in text for term in ("试点", "试行")):
        decision = "pilot"
        signal = "pilot"
        mode = "pilot"
    elif any(term in text for term in ("同意", "批准", "原则同意")):
        decision = "approve"
        signal = "coordinate" if "会同" in text else "tighten"
        mode = "conditional" if any(term in text for term in ("须", "防止", "条件")) else "immediate"
    if any(term in text for term in ("强力", "必须", "三个月", "80", "以上")):
        intensity = "high"
    elif any(term in text for term in ("审慎", "原则上", "可考虑")):
        intensity = "low"
    policy_area = "industrial" if any(term in text for term in ("工业", "企业", "生产")) else ("fiscal" if "财政" in text else "general")
    departments = []
    if "工业" in text:
        departments.append("industrial")
    if "财政" in text:
        departments.append("fiscal")
    constraints = []
    if NAKED_NUMBER_PATTERN.search(text):
        constraints.append(
            {
                "constraint_type": "stated_goal" if any(term in text for term in RESULT_TARGET_TERMS) else "deadline",
                "raw_text": text,
                "normalized_value": "quoted directive number",
                "is_result_target": any(term in text for term in RESULT_TARGET_TERMS),
                "may_affect_engine_result_directly": False,
            }
        )
    requires_review = decision == "unclear" or ("原则上可考虑" in text)
    specs = []
    if decision in {"approve", "pilot", "delay"}:
        specs.append(
            {
                "op": "enqueue_policy_signal",
                "signal_type": signal,
                "policy_area": policy_area,
                "intensity": intensity,
                "applicable_month": raw_directive.get("month"),
                "source_directive_id": raw_directive.get("directive_id"),
                "executing_agencies": departments or ["planning"],
                "review_month": next_month_id(raw_directive.get("month")),
                "residual_effect": {"policy": "review_next_month"},
                "feasibility_grade": "C" if intensity == "high" else ("D" if requires_review else "B"),
            }
        )
    if "细则" in text or "报告" in text:
        specs.append(
            {
                "op": "request_followup_document",
                "topic": "执行细则" if "细则" in text else "后续报告",
                "responsible_departments": departments or ["planning"],
                "due_month": "next_month",
                "source_directive_id": raw_directive.get("directive_id"),
                "executing_agencies": departments or ["planning"],
                "review_month": next_month_id(raw_directive.get("month")),
                "residual_effect": {"policy": "review_next_month"},
                "feasibility_grade": "A",
            }
        )
    return {
        "directive_id": raw_directive.get("directive_id"),
        "month": raw_directive.get("month"),
        "timeline_id": raw_directive.get("timeline_id"),
        "compiler_version": "local-rule-fallback-v1",
        "parsed_intent": {
            "decision": decision,
            "policy_area": policy_area,
            "target_entities": [],
            "responsible_departments": departments,
            "instrument_type": "pilot_authorization" if decision == "pilot" else "instruction",
            "temporal_scope": {"effective_month": raw_directive.get("month"), "duration": "unclear"},
            "intensity": intensity if decision != "unclear" else "unclear",
            "implementation_mode": mode,
            "feasibility_grade": "D" if requires_review else ("C" if intensity == "high" else "B"),
            "executing_agencies": departments or ["planning"],
            "review_month": next_month_id(raw_directive.get("month")),
            "residual_effect": {"policy": "review_next_month"},
            "constraints": [],
            "risk_flags": ["ambiguous"] if requires_review else [],
            "requires_followup_document": bool("细则" in text or "报告" in text),
        },
        "input_constraints": constraints,
        "proposed_input_specs": specs,
        "mechanism_selector_hints": [],
        "quoted_text_spans": [{"span_id": "span-1", "text": text[:180], "supports_field": "parsed_intent.decision"}],
        "uncertainties": ["directive requires human review"] if requires_review else [],
        "confidence": "low" if requires_review else "medium",
        "requires_human_review": requires_review,
    }


def compile_directive_for_canonical(directive, *, month, timeline_id="main", context=None, compiled_response=None, use_llm=True):
    raw = build_raw_directive_document(directive, month=month, timeline_id=timeline_id)
    if compiled_response is not None:
        hypothesis = deepcopy(compiled_response)
        compile_status = "mocked"
        compile_error = ""
    elif use_llm:
        try:
            hypothesis = call_directive_compiler_llm(raw, context=context, retries=1)
            compile_status = "llm"
            compile_error = ""
        except Exception as exc:
            hypothesis = _local_rule_hypothesis(raw)
            compile_status = "local_rule_fallback_after_llm_failure"
            compile_error = str(exc)[:500]
    else:
        hypothesis = _local_rule_hypothesis(raw)
        compile_status = "local_rule_fallback"
        compile_error = ""
    adjudication = LocalDirectiveAdjudicator(context=context).adjudicate(raw, hypothesis)
    queue = engine_input_queue_from_adjudication(adjudication)
    return {
        "raw_directive": raw,
        "hypothesis": hypothesis,
        "adjudication": adjudication,
        "engine_input_queue": queue,
        "compile_status": compile_status,
        "compile_error": compile_error,
        "main_timeline_unchanged_until_engine": True,
    }


def directive_input_modifiers(engine_input_queue):
    modifiers = {}
    rows = []
    for item in engine_input_queue or []:
        if not isinstance(item, dict):
            continue
        payload = item.get("payload") or {}
        op = payload.get("op")
        intensity = payload.get("intensity") or "medium"
        magnitude = {"low": 1, "medium": 2, "high": 3}.get(str(intensity), 1)
        fields = []
        sign = 0
        if op == "enqueue_policy_signal":
            signal = payload.get("signal_type")
            area = payload.get("policy_area")
            if signal in {"tighten", "coordinate", "pilot", "review", "delegate", "escalate"}:
                sign = 1
            elif signal == "delay":
                sign = -1
            elif signal == "relax":
                sign = -1
            if area in {"industrial", "supply", "consumer"}:
                fields = ["企业执行力", "供应稳定"]
            elif area == "fiscal":
                fields = ["财政压力", "机关执行率"]
                sign = -1 if signal in {"coordinate", "review", "pilot"} else sign
            elif area in {"party", "cadre"}:
                fields = ["机关执行率", "全党团结"]
            else:
                fields = ["机关执行率"]
        elif op == "alter_document_decision":
            decision = payload.get("decision")
            fields = ["机关执行率"]
            sign = -1 if decision in {"reject", "delay", "revise"} else 1
        elif op == "request_followup_document":
            fields = ["机关执行率"]
            sign = 1
            magnitude = 1
        elif op == "set_event_handling_mode":
            fields = ["危机热度"]
            sign = -1 if payload.get("mode") in {"monitor", "investigate", "coordinate"} else 1
        elif op == "create_directive_input_event":
            area = payload.get("policy_area")
            fields = ["企业执行力", "供应稳定"] if area == "industrial" else ["机关执行率"]
            sign = 1
        if sign:
            for field in fields:
                delta = magnitude * sign
                if field == "财政压力":
                    delta = -abs(delta)
                modifiers[field] = modifiers.get(field, 0) + delta
        rows.append(
            {
                "input_id": item.get("input_id"),
                "op": op,
                "payload": deepcopy(payload),
                "source_directive_id": item.get("source_directive_id"),
                "operational_metadata": deepcopy(item.get("operational_metadata") or payload.get("operational_metadata") or {}),
                "feasibility_grade": item.get("feasibility_grade"),
                "executing_agencies": deepcopy(item.get("executing_agencies") or []),
                "review_month": item.get("review_month"),
                "residual_effect": deepcopy(item.get("residual_effect") or {}),
            }
        )
    capped = {field: max(-3, min(3, int(delta))) for field, delta in modifiers.items() if delta}
    return capped, rows
