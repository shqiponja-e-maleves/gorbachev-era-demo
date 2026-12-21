"""Shared guards for the MonthlyCandidateJSON numeric_flows contract."""

from __future__ import annotations

from copy import deepcopy


REQUIRED_NUMERIC_FLOW_KEYS = ("field", "flow_id")
EXTENDED_NUMERIC_FLOW_KEYS = (
    "flow_id",
    "month_id",
    "field",
    "mechanism_id",
    "formula_id",
    "old_value",
    "raw_delta",
    "modifier",
    "delta_value",
    "new_value",
    "input_snapshot",
    "calculation_basis",
    "runtime_function",
    "recompute_status",
)
NUMERIC_FLOW_INT_FIELDS = ("old_value", "raw_delta", "modifier", "delta_value", "new_value")
REMOTE_NUMERIC_FLOW_OBJECT_KEYS = (
    "previous_indicators",
    "event_effects",
    "post_event_indicators",
    "pending_document_effects",
)


def _value_shape(value):
    if value is None:
        return "none"
    if isinstance(value, list):
        return "list"
    if isinstance(value, dict):
        return "dict"
    return type(value).__name__


def _safe_keys(value):
    if isinstance(value, dict):
        return sorted(str(key) for key in value.keys())
    return []


def _guard_state(candidate):
    hidden = candidate.setdefault("hidden_backend", {})
    guard = hidden.setdefault("numeric_flows_shape_guard", {})
    guard.setdefault("version", 1)
    guard.setdefault("events", [])
    return guard


def _record_guard(candidate, *, context, original_value, reason, fallback_required):
    guard = _guard_state(candidate)
    event = {
        "context": context or "numeric_flows_guard",
        "original_shape": _value_shape(original_value),
        "original_keys": _safe_keys(original_value),
        "reason": reason,
        "normalized_shape": "list",
        "fallback_required": bool(fallback_required),
        "raw_value_retained": False,
    }
    if isinstance(original_value, dict):
        known = [key for key in REMOTE_NUMERIC_FLOW_OBJECT_KEYS if key in original_value]
        if known:
            event["recognized_remote_object_keys"] = known
    guard["events"].append(event)
    guard["latest_reason"] = reason
    guard["fallback_required"] = bool(guard.get("fallback_required") or fallback_required)
    return guard


def normalize_candidate_numeric_flows(candidate, *, context="", strict=False, fallback_required=False):
    """Return candidate with numeric_flows safe for list consumers.

    The guard never converts aggregate model objects into flow rows because that
    would require inventing the old/raw/modifier/new contract. Raw rejected
    values are not retained in hidden_backend; only shape metadata is recorded.
    """

    if not isinstance(candidate, dict):
        return candidate
    original = candidate.get("numeric_flows")
    if isinstance(original, list):
        if not strict:
            safe = [flow for flow in original if isinstance(flow, dict)]
            if len(safe) != len(original):
                _record_guard(
                    candidate,
                    context=context,
                    original_value=original,
                    reason="numeric_flows_list_contains_non_object_elements",
                    fallback_required=fallback_required,
                )
                candidate["numeric_flows"] = safe
            return candidate
        safe = []
        invalid = []
        for index, flow in enumerate(original):
            if not isinstance(flow, dict):
                invalid.append({"index": index, "reason": "element_not_object"})
                continue
            missing = [key for key in REQUIRED_NUMERIC_FLOW_KEYS if key not in flow]
            if missing:
                invalid.append({"index": index, "reason": "missing_required_keys", "missing_keys": missing})
                continue
            schema_failures = numeric_flow_schema_failures(flow)
            if schema_failures:
                invalid.append({"index": index, "reason": "extended_schema_failed", "failures": schema_failures[:8]})
                continue
            safe.append(flow)
        if invalid:
            guard = _record_guard(
                candidate,
                context=context,
                original_value=original,
                reason="numeric_flows_list_elements_failed_contract",
                fallback_required=True,
            )
            guard.setdefault("invalid_elements", []).extend(invalid)
            candidate["numeric_flows"] = safe
        return candidate
    _record_guard(
        candidate,
        context=context,
        original_value=original,
        reason="numeric_flows_not_list",
        fallback_required=fallback_required or strict,
    )
    candidate["numeric_flows"] = []
    return candidate


def numeric_flows_as_list(candidate, *, context=""):
    if not isinstance(candidate, dict):
        return []
    normalize_candidate_numeric_flows(candidate, context=context, strict=False, fallback_required=False)
    flows = candidate.get("numeric_flows")
    return flows if isinstance(flows, list) else []


def numeric_flows_shape_requires_fallback(candidate):
    if not isinstance(candidate, dict):
        return False
    guard = (candidate.get("hidden_backend") or {}).get("numeric_flows_shape_guard") or {}
    return guard.get("fallback_required") is True


def numeric_flows_guard_summary(candidate):
    if not isinstance(candidate, dict):
        return {}
    guard = (candidate.get("hidden_backend") or {}).get("numeric_flows_shape_guard") or {}
    if not isinstance(guard, dict):
        return {}
    return deepcopy(
        {
            "version": guard.get("version"),
            "latest_reason": guard.get("latest_reason"),
            "fallback_required": guard.get("fallback_required") is True,
            "events": guard.get("events") or [],
            "invalid_elements": guard.get("invalid_elements") or [],
        }
    )


def _is_int_like(value):
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return True
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return False
        if text.startswith("-"):
            text = text[1:]
        return text.isdigit()
    return False


def _to_int(value):
    return int(str(value).strip())


def numeric_flow_schema_failures(flow):
    failures = []
    if not isinstance(flow, dict):
        return ["flow_not_object"]
    for key in EXTENDED_NUMERIC_FLOW_KEYS:
        if key not in flow:
            failures.append("missing:%s" % key)
    if failures:
        return failures
    for key in NUMERIC_FLOW_INT_FIELDS:
        if not _is_int_like(flow.get(key)):
            failures.append("not_int:%s" % key)
    if failures:
        return failures
    old_value = _to_int(flow.get("old_value"))
    raw_delta = _to_int(flow.get("raw_delta"))
    modifier = _to_int(flow.get("modifier"))
    delta_value = _to_int(flow.get("delta_value"))
    new_value = _to_int(flow.get("new_value"))
    if not (0 <= old_value <= 100):
        failures.append("old_value_out_of_range")
    if not (0 <= new_value <= 100):
        failures.append("new_value_out_of_range")
    expected_new = max(0, min(100, old_value + raw_delta + modifier))
    expected_delta = expected_new - old_value
    if new_value != expected_new:
        failures.append("new_value_formula_mismatch")
    if delta_value != expected_delta:
        failures.append("delta_value_formula_mismatch")
    if not isinstance(flow.get("input_snapshot"), dict):
        failures.append("input_snapshot_not_object")
    if flow.get("formula_ids") is not None and not isinstance(flow.get("formula_ids"), list):
        failures.append("formula_ids_not_list")
    if flow.get("source_ledgers") is not None and not isinstance(flow.get("source_ledgers"), list):
        failures.append("source_ledgers_not_list")
    return failures


def numeric_flows_contract_failures(candidate, *, context=""):
    if not isinstance(candidate, dict):
        return ["candidate_not_object"]
    normalize_candidate_numeric_flows(candidate, context=context, strict=False, fallback_required=False)
    flows = candidate.get("numeric_flows")
    if not isinstance(flows, list):
        return ["numeric_flows_not_list"]
    failures = []
    seen = set()
    for index, flow in enumerate(flows):
        row_failures = numeric_flow_schema_failures(flow)
        flow_id = flow.get("flow_id") if isinstance(flow, dict) else ""
        if flow_id:
            if flow_id in seen:
                row_failures.append("duplicate_flow_id")
            seen.add(flow_id)
        if row_failures:
            failures.append("numeric_flows[%d]:%s" % (index, ",".join(row_failures[:8])))
    return failures
