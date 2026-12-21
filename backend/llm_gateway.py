"""Unified gateway for all LLM outputs before local compilation/adjudication."""

from __future__ import annotations

import json
from copy import deepcopy

try:
    from .forbidden_field_guard import FORBIDDEN_FIELD_KEYS, guard_llm_payload, stable_digest
except ImportError:
    from forbidden_field_guard import FORBIDDEN_FIELD_KEYS, guard_llm_payload, stable_digest


ALLOWED_LLM_OUTPUT_KINDS = {
    "political_reasoning_pack",
    "player_route_inference",
    "directive_trajectory_forecast",
    "agenda_proposal_set",
    "secretariat_advice_set",
    "political_system_reaction_forecast",
    "directive_impact_hypothesis",
    "mechanism_candidate_proposal",
    "scenario_bundle_proposal",
    "evidence_need",
    "query_plan",
    "input_dsl_proposal",
    "narrative_response",
    "counterfactual_report",
    "freeworld_report",
    "directive_input_hypothesis",
    "llm_full_draft_shadow",
}

REJECTED_LLM_OUTPUT_KINDS = {
    "MonthlyCandidateJSON",
    "monthly_candidate",
    "candidate",
}

GATEWAY_FORBIDDEN_FIELDS = set(FORBIDDEN_FIELD_KEYS) | {
    "MonthlyCandidateJSON",
    "frontend_numeric_projection",
    "conservation_fields",
    "index_delta_record",
    "index_delta_records",
}


class LLMGatewayError(ValueError):
    def __init__(self, report):
        self.report = report
        super().__init__(report.get("reason") or "LLMReasoningGateway rejected output")


def extract_first_json_object(text):
    if isinstance(text, dict):
        return deepcopy(text)
    cleaned = str(text or "").strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].strip().startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    decoder = json.JSONDecoder()
    first = cleaned.find("{")
    if first >= 0:
        try:
            parsed, _ = decoder.raw_decode(cleaned[first:])
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            # 最外层对象被截断时,优先补齐最外层(保住 {"turns":[...]} 形状),
            # 不要退而返回某个内层子对象(那会让会议解析只拿到单条 turn 而失败)。
            salvaged = _salvage_truncated_json_object(cleaned)
            if isinstance(salvaged, dict):
                return salvaged
    for index, char in enumerate(cleaned):
        if char != "{":
            continue
        try:
            parsed, _ = decoder.raw_decode(cleaned[index:])
        except Exception:
            continue
        if isinstance(parsed, dict):
            return parsed
    salvaged = _salvage_truncated_json_object(cleaned)
    if isinstance(salvaged, dict):
        return salvaged
    raise ValueError("no JSON object found in LLM response")


def _salvage_truncated_json_object(cleaned):
    """A2:推理模型/token 截断导致 JSON 被切断时,尽力回收已完整的部分(如已闭合的 turns)。
    字符串感知扫描,在最后一个安全边界截断(丢弃尾部不完整元素),再补齐开放的 [ 和 { 后解析。
    失败返回 None,绝不抛错,也绝不影响合法 JSON(仅在主流程找不到完整对象时作最后兜底)。"""
    text = str(cleaned or "")
    start = text.find("{")
    if start < 0:
        return None
    s = text[start:]
    in_str = False
    esc = False
    cut = 0
    for i, ch in enumerate(s):
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch in "}]":
            # 完整闭合的嵌套对象/数组之后是安全截断点
            cut = i + 1
        elif ch == ",":
            # 元素分隔符之前是安全截断点(丢弃逗号后尾部不完整的元素);
            # 不在字符串闭合后设截断点,因为该字符串可能是后随冒号的键。
            cut = i
    candidate = s[:cut].rstrip().rstrip(",").rstrip()
    if not candidate:
        return None
    stack = []
    in_str = False
    esc = False
    for ch in candidate:
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch in "{[":
            stack.append(ch)
        elif ch in "}]":
            if stack:
                stack.pop()
    if in_str:
        return None
    closing = "".join("}" if c == "{" else "]" for c in reversed(stack))
    try:
        parsed = json.loads(candidate + closing)
    except Exception:
        return None
    return parsed if isinstance(parsed, dict) else None


def classify_state_fields(payload):
    guard = guard_llm_payload(
        payload if isinstance(payload, dict) else {},
        context="llm_reasoning_gateway",
        output_type="LLMOutput",
        forbidden_keys=GATEWAY_FORBIDDEN_FIELDS,
    )
    return {
        "classifier": "StateFieldClassifier",
        "contains_state_fields": not guard.get("accepted"),
        "forbidden_paths": guard.get("forbidden_paths") or [],
        "forbidden_count": guard.get("forbidden_count") or 0,
        "payload_digest": guard.get("payload_digest"),
    }


def output_kind(payload):
    if not isinstance(payload, dict):
        return ""
    kind = payload.get("llm_output_kind") or payload.get("output_kind") or payload.get("kind") or ""
    if kind:
        return str(kind)
    if "numeric_flows" in payload or "hard_state_candidate" in payload or "monthly_report_candidate" in payload:
        return "candidate"
    return ""


def route_llm_output(payload, *, expected_kind=None, allowed_kinds=None, context=""):
    """Validate and classify an LLM JSON object before specialized handlers run."""
    if not isinstance(payload, dict):
        return _reject("payload_not_object", payload={}, context=context)
    kind = output_kind(payload)
    allowed = set(allowed_kinds or ALLOWED_LLM_OUTPUT_KINDS)
    classifier = classify_state_fields(payload)
    rejected_kind = kind in REJECTED_LLM_OUTPUT_KINDS or kind == "candidate"
    if classifier["contains_state_fields"]:
        return _reject("forbidden_state_fields_present", payload=payload, context=context, classifier=classifier, kind=kind)
    if rejected_kind:
        return _reject("candidate_like_output_forbidden", payload=payload, context=context, classifier=classifier, kind=kind)
    if expected_kind and kind != expected_kind:
        return _reject("unexpected_output_kind:%s" % kind, payload=payload, context=context, classifier=classifier, kind=kind)
    if kind and kind not in allowed:
        return _reject("output_kind_not_allowed:%s" % kind, payload=payload, context=context, classifier=classifier, kind=kind)
    return {
        "gateway": "LLMReasoningGateway",
        "accepted": True,
        "decision": "accept",
        "output_kind": kind,
        "context": context,
        "payload_digest": stable_digest(payload),
        "state_field_classifier": classifier,
        "policy": "LLM output may be routed to local validators/compilers only; local engine alone writes accepted state.",
    }


def _reject(reason, *, payload, context="", classifier=None, kind=""):
    classifier = classifier or classify_state_fields(payload)
    return {
        "gateway": "LLMReasoningGateway",
        "accepted": False,
        "decision": "reject",
        "reason": reason,
        "output_kind": kind or output_kind(payload),
        "context": context,
        "payload_digest": stable_digest(payload),
        "state_field_classifier": classifier,
        "main_timeline_unchanged": True,
        "fallback_required": True,
    }


def require_gateway_acceptance(payload, **kwargs):
    report = route_llm_output(payload, **kwargs)
    if not report.get("accepted"):
        raise LLMGatewayError(report)
    return report
