"""Structural state firewall before engine/projection ingestion."""

from __future__ import annotations

from copy import deepcopy

try:
    from .config import feature_flag_enabled
    from .forbidden_field_guard import scan_forbidden_field_paths, stable_digest
    from .llm_gateway import route_llm_output
    from .numeric_flow_guard import numeric_flows_as_list
except ImportError:
    from config import feature_flag_enabled
    from forbidden_field_guard import scan_forbidden_field_paths, stable_digest
    from llm_gateway import route_llm_output
    from numeric_flow_guard import numeric_flows_as_list


STRUCTURAL_FIELDS = {
    "numeric_flows",
    "indicators",
    "union_indicators",
    "hard_state",
    "hard_state_candidate",
    "hidden_backend",
    "committed_state",
    "validation_result",
    "state_delta",
}

ALLOWED_CANDIDATE_SOURCES = {
    "deterministic_source",
    "deterministic_adapter",
    "replay_engine",
    "mock_regression_adapter",
    "source_regression_candidate",
    "opening_seed",
    "local_engine",
    "local_mock",
    "source_opening_seed",
    "deterministic_source_primary",
    "unknown_local",
}


class StructuralStateFirewallError(ValueError):
    def __init__(self, report):
        self.report = report
        super().__init__("StructuralStateFirewall blocked candidate: %s" % ", ".join(report.get("failures") or []))


def inspect_structural_state(candidate, *, raw_llm_response=None, context="", allow_legacy=False):
    failures = []
    warnings = []
    if not isinstance(candidate, dict):
        return _report(False, ["candidate_not_object"], warnings, candidate={}, context=context)
    hidden = candidate.get("hidden_backend") or {}
    source = (
        candidate.get("candidate_source")
        or hidden.get("candidate_source")
        or hidden.get("structure_source")
        or hidden.get("adapter_source")
        or hidden.get("model_source")
        or ((hidden.get("model_call") or {}).get("source") if isinstance(hidden.get("model_call"), dict) else "")
        or "unknown_local"
    )
    if source == "legacy_remote_candidate" and not (allow_legacy or feature_flag_enabled("LEGACY_REMOTE_CANDIDATE_ENABLED")):
        failures.append("legacy_remote_candidate_source_disabled")
    if source not in ALLOWED_CANDIDATE_SOURCES and source != "legacy_remote_candidate":
        warnings.append("unrecognized_candidate_source:%s" % source)
    flows = candidate.get("numeric_flows")
    if not isinstance(flows, list):
        failures.append("numeric_flows_not_list")
    else:
        for index, flow in enumerate(numeric_flows_as_list(candidate, context="state_firewall")):
            if not isinstance(flow, dict):
                failures.append("numeric_flows[%d]_not_dict" % index)
                continue
            provenance = flow.get("provenance") or {}
            snapshot = flow.get("input_snapshot") or {}
            source_type = flow.get("source_type") or provenance.get("source_type") or snapshot.get("source_type") or ""
            if source_type == "llm_raw_response":
                failures.append("numeric_flows[%d]_from_llm_raw_response" % index)
    raw_report = None
    if raw_llm_response is not None:
        raw_report = route_llm_output(raw_llm_response, context="structural_state_firewall.raw_llm_response")
        if not raw_report.get("accepted"):
            failures.append("raw_llm_response_forbidden:%s" % raw_report.get("reason"))
        if isinstance(raw_llm_response, dict):
            for field in STRUCTURAL_FIELDS:
                if field in raw_llm_response:
                    failures.append("raw_llm_response_contains_structural_field:%s" % field)
    for path in scan_forbidden_field_paths(hidden.get("llm_raw_response") or {}, forbidden_keys=STRUCTURAL_FIELDS):
        failures.append("hidden_backend_contains_llm_raw_structural_path:%s" % path)
    if hidden.get("llm_raw_response_attached_to_candidate"):
        failures.append("llm_raw_response_attached_to_candidate")
    return _report(not failures, failures, warnings, candidate=candidate, context=context, raw_report=raw_report, source=source)


def _report(accepted, failures, warnings, *, candidate, context="", raw_report=None, source=""):
    return {
        "firewall": "StructuralStateFirewall",
        "accepted": bool(accepted),
        "decision": "accept" if accepted else "block",
        "context": context,
        "candidate_source": source,
        "failures": sorted(set(failures)),
        "warnings": sorted(set(warnings)),
        "candidate_digest": stable_digest(candidate),
        "raw_llm_gateway_report": raw_report,
        "fallback_required": not accepted,
        "policy": "Only deterministic source, approved mechanism executor, replay engine, or whitelisted text merger may reach structural state.",
    }


def require_structural_state_clean(candidate, **kwargs):
    report = inspect_structural_state(candidate, **kwargs)
    if not report.get("accepted"):
        raise StructuralStateFirewallError(report)
    return report


def attach_firewall_report(candidate, report):
    if not isinstance(candidate, dict):
        return candidate
    result = deepcopy(candidate)
    result.setdefault("hidden_backend", {})["structural_state_firewall"] = report
    return result
