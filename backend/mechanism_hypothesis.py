"""Mechanism hypothesis schema, guards, registry, and deterministic flow builder."""

from __future__ import annotations

import hashlib
import json
from copy import deepcopy

try:
    from .auto_adjudication import decide_effect_admission, mechanism_gap_ledger_entry, mechanism_status_from_hypothesis
    from .forbidden_field_guard import FORBIDDEN_FIELD_KEYS, guard_llm_payload, strip_forbidden_fields
except ImportError:
    from auto_adjudication import decide_effect_admission, mechanism_gap_ledger_entry, mechanism_status_from_hypothesis
    from forbidden_field_guard import FORBIDDEN_FIELD_KEYS, guard_llm_payload, strip_forbidden_fields

UNION_INDICATORS = [
    "全党团结",
    "总书记权威",
    "机关执行率",
    "财政压力",
    "供应稳定",
    "企业执行力",
    "群众支持",
    "保守派压力",
    "共和国离心风险",
    "军队服从",
    "公开性压力",
    "国际环境",
    "危机热度",
]
FORBIDDEN_HYPOTHESIS_FIELDS = set(FORBIDDEN_FIELD_KEYS) | {"frontend_projection"}

VALID_DIRECTIONS = {"increase", "decrease", "mixed", "neutral"}
VALID_CONFIDENCE = {"low", "medium", "high"}
VALID_STATUS = {"missing", "draft", "safe_draft", "auto_validated", "validated", "approved", "rejected"}
MAX_EFFECT_BOUND = 3


def _stable_digest(value, length=16):
    data = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode("utf-8")).hexdigest()[:length]


def _track_a_state_keys():
    try:
        from .model_adapter import _TRACK_A_MECH_SPECS
    except ImportError:
        try:
            from model_adapter import _TRACK_A_MECH_SPECS
        except Exception:
            _TRACK_A_MECH_SPECS = []
    return [row[0] for row in _TRACK_A_MECH_SPECS]


def allowed_hypothesis_fields():
    return set(UNION_INDICATORS) | set(_track_a_state_keys())


def approved_mechanism_registry():
    rows = []
    try:
        from .model_adapter import _TRACK_A_MECH_SPECS
    except ImportError:
        try:
            from model_adapter import _TRACK_A_MECH_SPECS
        except Exception:
            _TRACK_A_MECH_SPECS = []
    for key, formula_id, mechanism_id, bands, tab, source_id, basis in _TRACK_A_MECH_SPECS:
        rows.append(
            {
                "registry_status": "approved",
                "state_key": key,
                "formula_id": formula_id,
                "mechanism_id": mechanism_id,
                "tab": tab,
                "source_id": source_id,
                "basis": basis,
                "band_count": len(bands or []),
            }
        )
    return {
        "registry_id": "mechanism-registry-v1",
        "approved_count": len(rows),
        "draft_count": 0,
        "approved": rows,
        "draft": [],
    }


def _advisory(code, message, details=None):
    return {
        "code": code,
        "message": message,
        "details": details or [],
        "severity": "soft",
    }


def sanitize_mechanism_hypothesis(payload, *, default_status="draft"):
    if not isinstance(payload, dict):
        return None, [_advisory("MECHANISM-HYPOTHESIS-ADVISORY", "hypothesis payload is not an object")]
    data = deepcopy(payload)
    advisories = []
    guard_report = guard_llm_payload(
        data,
        context="mechanism_hypothesis",
        output_type="MechanismHypothesis",
        forbidden_keys=FORBIDDEN_HYPOTHESIS_FIELDS,
    )
    forced_reject = bool(guard_report.get("forbidden_paths"))
    if forced_reject:
        advisories.append(
            _advisory(
                "MECHANISM-HYPOTHESIS-FORBIDDEN-FIELD",
                "forbidden structure or numeric result fields make this mechanism hypothesis non-executable",
                guard_report.get("forbidden_paths") or [],
            )
        )
        data = strip_forbidden_fields(data, forbidden_keys=FORBIDDEN_HYPOTHESIS_FIELDS)
    allowed_fields = allowed_hypothesis_fields()
    affected = []
    for row in data.get("affected_fields") or []:
        if not isinstance(row, dict):
            continue
        field = str(row.get("field") or "")
        if field not in allowed_fields:
            advisories.append(
                _advisory("MECHANISM-HYPOTHESIS-ADVISORY", "affected field is outside the registered closure", [field])
            )
            continue
        direction = str(row.get("direction") or "neutral")
        if direction not in VALID_DIRECTIONS:
            direction = "neutral"
        try:
            lag_months = max(0, int(row.get("lag_months") or 0))
        except (TypeError, ValueError):
            lag_months = 0
        bound = row.get("effect_bound") if isinstance(row.get("effect_bound"), dict) else {}
        try:
            low = max(0, min(MAX_EFFECT_BOUND, int(bound.get("min") or 0)))
            high = max(0, min(MAX_EFFECT_BOUND, int(bound.get("max") if bound.get("max") is not None else low)))
        except (TypeError, ValueError):
            low, high = 0, 0
        if high < low:
            low, high = high, low
        affected.append(
            {
                "field": field,
                "direction": direction,
                "lag_months": lag_months,
                "effect_bound": {"min": low, "max": high},
            }
        )
    status = str(data.get("status") or default_status or "draft")
    if status not in VALID_STATUS:
        status = "draft"
    if forced_reject:
        status = "rejected"
    confidence = str(data.get("confidence") or "low")
    if confidence not in VALID_CONFIDENCE:
        confidence = "low"
    hypothesis = {
        "hypothesis_id": str(data.get("hypothesis_id") or ""),
        "name": str(data.get("name") or "未命名机制假设"),
        "description": str(data.get("description") or ""),
        "input_conditions": [str(item) for item in data.get("input_conditions") or [] if item],
        "affected_fields": [] if forced_reject else affected,
        "evidence_claim_ids": [str(item) for item in data.get("evidence_claim_ids") or [] if item],
        "confidence": confidence,
        "status": status if affected and not forced_reject else "rejected",
        "requires_human_confirmation": True,
    }
    if forced_reject:
        hypothesis["rejection_reason"] = "forbidden_result_or_state_field"
        hypothesis["forbidden_field_guard"] = guard_report
    if not hypothesis["hypothesis_id"]:
        hypothesis["hypothesis_id"] = "HYP-%s" % _stable_digest(hypothesis, length=12)
    if not affected or forced_reject:
        advisories.append(
            _advisory("MECHANISM-HYPOTHESIS-ADVISORY", "hypothesis has no legal affected fields after guarding")
        )
    if confidence == "low":
        advisories.append(
            _advisory("MECHANISM-HYPOTHESIS-LOW-CONFIDENCE", "hypothesis confidence is low and must stay exploratory")
        )
    return hypothesis, advisories


def mechanism_hypothesis_guard(payload, *, default_status="draft"):
    return sanitize_mechanism_hypothesis(payload, default_status=default_status)


def hypothesis_can_enter_main(hypothesis):
    return isinstance(hypothesis, dict) and hypothesis.get("status") == "approved" and hypothesis.get("requires_human_confirmation") is True


class MechanismRouter:
    def __init__(self, registry=None):
        self.registry = registry or approved_mechanism_registry()

    def route(self, source, *, month_id="", evidence_grade="unknown", proposed_hypothesis=None):
        source = deepcopy(source or {})
        approved = self.registry.get("approved") or []
        status = "missing"
        selected = None
        policy_area = str(source.get("policy_area") or source.get("field") or "")
        for row in approved:
            if policy_area and policy_area in json.dumps(row, ensure_ascii=False):
                selected = deepcopy(row)
                status = "approved"
                break
        hypothesis = None
        advisories = []
        if selected is None and proposed_hypothesis is not None:
            hypothesis, advisories = mechanism_hypothesis_guard(proposed_hypothesis)
            status = mechanism_status_from_hypothesis(hypothesis)
        admission = decide_effect_admission(evidence_grade, status)
        gaps = []
        if status in {"missing", "draft", "safe_draft"}:
            gaps.append(
                mechanism_gap_ledger_entry(
                    {"source": source, "hypothesis": hypothesis},
                    month_id=month_id,
                    fallback="pending_or_coarse" if status != "missing" else "scenario_bundle",
                )
            )
        return {
            "mechanism_status": status,
            "selected_mechanism": selected,
            "mechanism_hypothesis": hypothesis,
            "advisories": advisories,
            "effect_admission": admission,
            "mechanism_gap_ledger": gaps,
            "exact_claim_allowed": admission == "exact",
            "main_progression_blocked": False,
        }


def _variant_magnitude(bound, scenario_variant):
    low = int((bound or {}).get("min") or 0)
    high = int((bound or {}).get("max") or low)
    if scenario_variant == "low":
        return low
    if scenario_variant == "high":
        return high
    return int(round((low + high) / 2.0))


def _direction_sign(field, direction):
    if direction == "increase":
        return 1
    if direction == "decrease":
        return -1
    if direction == "neutral":
        return 0
    pressure_fields = {"财政压力", "保守派压力", "共和国离心风险", "公开性压力", "危机热度"}
    return -1 if field in pressure_fields else 1


def generate_flows_from_hypothesis(hypothesis, scenario_variant, prior_state, *, month_id="M00"):
    if not isinstance(hypothesis, dict):
        return []
    indicators = (prior_state or {}).get("union_indicators") or {}
    flows = []
    for index, row in enumerate(hypothesis.get("affected_fields") or [], 1):
        field = row.get("field")
        if field not in UNION_INDICATORS:
            continue
        magnitude = _variant_magnitude(row.get("effect_bound"), scenario_variant)
        sign = _direction_sign(field, row.get("direction"))
        raw_delta = max(-MAX_EFFECT_BOUND, min(MAX_EFFECT_BOUND, sign * magnitude))
        old_value = int(indicators.get(field, 55) or 55)
        new_value = max(0, min(100, old_value + raw_delta))
        flow_basis = {
            "hypothesis_id": hypothesis.get("hypothesis_id"),
            "scenario_variant": scenario_variant,
            "lag_months": int(row.get("lag_months") or 0),
            "effect_bound": row.get("effect_bound") or {},
        }
        flow_id = "FLOW-%s-HYP-%s-%02d" % (month_id, _stable_digest(flow_basis, length=8).upper(), index)
        flows.append(
            {
                "flow_id": flow_id,
                "month_id": month_id,
                "event_id": "EVT-%s-HYPOTHESIS" % month_id,
                "field": field,
                "mechanism_id": "MECH-HYPOTHESIS-LAYER",
                "rule_ids": ["MECHANISM-HYPOTHESIS"],
                "formula_id": "FORM-UNION-001",
                "formula_ids": ["FORM-UNION-001"],
                "old_value": old_value,
                "pre_value": old_value,
                "raw_delta": raw_delta,
                "modifier": 0,
                "delta_value": new_value - old_value,
                "new_value": new_value,
                "post_value": new_value,
                "cap_floor": "0..100",
                "input_snapshot": {"mechanism_hypothesis": flow_basis},
                "trigger_fact": "已确认的机制假设在情景重放中作为输入条件进入确定性结算。",
                "calculation_basis": "由冻结机制假设的方向和有界幅度生成；不读取 LLM 数值结果。",
                "runtime_function": "mechanism_hypothesis.generate_flows_from_hypothesis",
                "recompute_status": "recomputed",
                "frontend_summary_line": "%s按情景假设调整为%s。" % (field, new_value),
                "responsibility_chain": "机制假设层 -> 确定性引擎 -> 数值结算",
                "source_ledgers": ["assumption_ledger"],
            }
        )
    return flows


def assumption_ledger_payload(timeline_id, month_id, assumptions):
    rows = []
    for item in assumptions or []:
        if not isinstance(item, dict):
            continue
        rows.append(
            {
                "assumption_id": item.get("hypothesis_id") or item.get("assumption_id") or "ASM-%s" % _stable_digest(item, 10),
                "type": item.get("type") or "mechanism_hypothesis",
                "statement": item.get("description") or item.get("name") or item.get("statement") or "",
                "basis": item.get("evidence_claim_ids") or item.get("basis") or [],
                "confidence": item.get("confidence") or "low",
                "used_in": item.get("used_in") or [],
                "status": item.get("status") or "draft",
            }
        )
    payload = {
        "timeline_id": timeline_id or "main",
        "month_id": month_id,
        "assumptions": rows,
    }
    payload["ledger_id"] = "ASMLED-%s-%s" % (payload["timeline_id"], _stable_digest(payload, 12).upper())
    return payload
