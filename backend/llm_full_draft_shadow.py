"""Runtime-audited shadow path for rich LLM political drafts.

The objects in this module are deliberately not candidate objects.  They may be
decomposed into review/action proposals, but never into structural state.
"""

from __future__ import annotations

import json
import re
from copy import deepcopy

try:
    from .forbidden_field_guard import guard_llm_payload, scan_forbidden_field_paths, stable_digest
    from .llm_gateway import extract_first_json_object, route_llm_output
except ImportError:
    from forbidden_field_guard import guard_llm_payload, scan_forbidden_field_paths, stable_digest
    from llm_gateway import extract_first_json_object, route_llm_output


FULL_DRAFT_KIND = "llm_full_draft_shadow"
MAX_FULL_DRAFT_BYTES = 200000

STREAMING_FORBIDDEN_KEYS = {
    "numeric_flows",
    "index_delta_record",
    "index_delta_records",
    "hard_state",
    "hard_state_candidate",
    "hidden_backend",
    "committed_state",
    "indicators",
    "union_indicators",
    "frontend_projection_candidate",
    "MonthlyCandidateJSON",
    "candidate",
    "monthly_candidate",
    "old_value",
    "new_value",
    "delta",
    "exact_delta",
    "modifier",
    "validation_result",
    "conservation",
    "runtime_deltas",
    "backend_state",
    "engine_state",
}

ALLOWED_ACTION_TYPES = {
    "create_agenda_item",
    "create_review_queue_item",
    "create_evidence_need",
    "create_mechanism_gap",
    "create_sandbox_scenario",
    "create_input_dsl_candidate",
    "add_narrative_emphasis",
    "add_front_report_risk_badge",
    "add_local_adjudicator_attention",
    "add_forecast_calibration_item",
    "add_assumption_ledger_item",
    "add_provisional_effect_candidate",
}

FORBIDDEN_ACTION_TYPES = {
    "modify_numeric_flows",
    "modify_index_delta_record",
    "modify_indicators",
    "modify_hard_state",
    "modify_hidden_backend",
    "modify_committed_state",
    "override_validation_result",
    "bypass_conservation_audit",
    "modify_frontend_numeric_projection",
    "mark_month_committed",
    "numeric_flow_patch",
}

SAFE_DECOMPOSITION_KEYS = {
    "agenda_items": "create_agenda_item",
    "agenda_recommendations": "create_agenda_item",
    "review_needs": "create_review_queue_item",
    "review_queue_items": "create_review_queue_item",
    "evidence_needs": "create_evidence_need",
    "mechanism_candidate_proposals": "create_mechanism_gap",
    "mechanism_gap_hints": "create_mechanism_gap",
    "scenario_bundle_proposals": "create_sandbox_scenario",
    "sandbox_scenarios": "create_sandbox_scenario",
    "input_dsl_proposals": "create_input_dsl_candidate",
    "narrative_suggestions": "add_narrative_emphasis",
    "narrative_emphasis": "add_narrative_emphasis",
    "risk_badges": "add_front_report_risk_badge",
    "attention_items": "add_local_adjudicator_attention",
    "forecast_calibration_items": "add_forecast_calibration_item",
    "assumptions": "add_assumption_ledger_item",
    "impact_hypotheses": "add_provisional_effect_candidate",
    "directive_impact_hypotheses": "add_provisional_effect_candidate",
}


def streaming_forbidden_key_abort(raw_text):
    text = raw_text if isinstance(raw_text, str) else json.dumps(raw_text, ensure_ascii=False)
    detected = []
    for key in sorted(STREAMING_FORBIDDEN_KEYS, key=len, reverse=True):
        if re.search(r'["\']%s["\']\s*:' % re.escape(key), text):
            detected.append(key)
    return {
        "guard": "StreamingForbiddenKeyAbort",
        "accepted": not detected,
        "decision": "accept" if not detected else "abort",
        "detected_fields": sorted(set(detected)),
        "raw_response_digest": stable_digest(text),
        "raw_response_bytes": len(text.encode("utf-8")),
    }


def size_guard(raw_text, max_bytes=MAX_FULL_DRAFT_BYTES):
    text = raw_text if isinstance(raw_text, str) else json.dumps(raw_text, ensure_ascii=False)
    byte_count = len(text.encode("utf-8"))
    return {
        "guard": "SizeGuard",
        "accepted": byte_count <= int(max_bytes),
        "raw_response_bytes": byte_count,
        "max_bytes": int(max_bytes),
        "decision": "accept" if byte_count <= int(max_bytes) else "abort",
    }


def make_quarantine_record(
    *,
    month="",
    timeline_id="main",
    reason="schema_invalid",
    detected_fields=None,
    raw_response="",
    provider="",
    model="",
    prompt_version="",
    fallback_used="deterministic_source",
):
    raw_text = raw_response if isinstance(raw_response, str) else json.dumps(raw_response, ensure_ascii=False)
    digest = stable_digest(raw_text)
    return {
        "quarantine_id": "QR-%s-%s" % (str(month or "M00"), digest),
        "month": month,
        "timeline_id": timeline_id,
        "reason": reason,
        "detected_fields": sorted(set(detected_fields or [])),
        "raw_response_digest": digest,
        "raw_response_bytes": len(raw_text.encode("utf-8")),
        "truncated_preview": raw_text[:500],
        "provider": provider,
        "model": model,
        "prompt_version": prompt_version,
        "safe_to_display": False,
        "entered_engine": False,
        "entered_candidate": False,
        "entered_numeric_flows": False,
        "fallback_used": fallback_used,
        "regression_label": "LLM_CANDIDATE_CHAIN_BLOCKED",
    }


def _digest_or_blank(value):
    if not value:
        return ""
    if isinstance(value, dict):
        return value.get("script_contract_bundle_digest") or value.get("runtime_audit_packet_digest") or stable_digest(value)
    return stable_digest(value)


def _base_envelope(
    *,
    raw_response,
    month="",
    timeline_id="main",
    script_contract_bundle=None,
    runtime_audit_packet=None,
    context=None,
    provider="",
    model="",
    prompt_version="",
):
    response_digest = stable_digest(raw_response if isinstance(raw_response, str) else json.dumps(raw_response, ensure_ascii=False))
    return {
        "draft_id": "LFD-%s-%s" % (str(month or "M00"), response_digest),
        "draft_kind": FULL_DRAFT_KIND,
        "month": month,
        "timeline_id": timeline_id,
        "script_contract_digest": _digest_or_blank(script_contract_bundle),
        "runtime_audit_packet_digest": _digest_or_blank(runtime_audit_packet),
        "context_digest": stable_digest(context or {}),
        "llm_response_digest": response_digest,
        "size_guard_result": {},
        "forbidden_field_scan": {},
        "taint": {
            "origin": "llm",
            "authoritative_state": False,
            "may_enter_engine": False,
            "may_write_structural_fields": False,
        },
        "parse_status": "rejected",
        "quarantine_status": "rejected",
        "decomposition_allowed": False,
        "provider": provider,
        "model": model,
        "prompt_version": prompt_version,
        "payload": None,
        "quarantine_record": None,
    }


def build_llm_full_draft_envelope(
    raw_response,
    *,
    month="",
    timeline_id="main",
    script_contract_bundle=None,
    runtime_audit_packet=None,
    context=None,
    provider="",
    model="",
    prompt_version="",
    max_bytes=MAX_FULL_DRAFT_BYTES,
):
    envelope = _base_envelope(
        raw_response=raw_response,
        month=month,
        timeline_id=timeline_id,
        script_contract_bundle=script_contract_bundle,
        runtime_audit_packet=runtime_audit_packet,
        context=context,
        provider=provider,
        model=model,
        prompt_version=prompt_version,
    )
    size_report = size_guard(raw_response, max_bytes=max_bytes)
    envelope["size_guard_result"] = size_report
    if not size_report.get("accepted"):
        envelope["quarantine_record"] = make_quarantine_record(
            month=month,
            timeline_id=timeline_id,
            reason="oversize",
            raw_response=raw_response,
            provider=provider,
            model=model,
            prompt_version=prompt_version,
        )
        return envelope

    stream_report = streaming_forbidden_key_abort(raw_response)
    envelope["forbidden_field_scan"] = stream_report
    if not stream_report.get("accepted"):
        envelope["quarantine_record"] = make_quarantine_record(
            month=month,
            timeline_id=timeline_id,
            reason="forbidden_field",
            detected_fields=stream_report.get("detected_fields") or [],
            raw_response=raw_response,
            provider=provider,
            model=model,
            prompt_version=prompt_version,
        )
        return envelope

    if not script_contract_bundle or not runtime_audit_packet:
        envelope["quarantine_record"] = make_quarantine_record(
            month=month,
            timeline_id=timeline_id,
            reason="missing_runtime_contract",
            raw_response=raw_response,
            provider=provider,
            model=model,
            prompt_version=prompt_version,
            fallback_used="none",
        )
        return envelope

    try:
        payload = extract_first_json_object(raw_response)
    except Exception:
        envelope["quarantine_record"] = make_quarantine_record(
            month=month,
            timeline_id=timeline_id,
            reason="garbage_json",
            raw_response=raw_response,
            provider=provider,
            model=model,
            prompt_version=prompt_version,
        )
        return envelope

    gateway = route_llm_output(payload, expected_kind=FULL_DRAFT_KIND, context="llm_full_draft_shadow")
    envelope["gateway_report"] = gateway
    guard = guard_llm_payload(payload, context="llm_full_draft_shadow", output_type="LLMFullDraft")
    if not gateway.get("accepted") or not guard.get("accepted"):
        reason = gateway.get("reason") or "forbidden_field"
        envelope["quarantine_record"] = make_quarantine_record(
            month=month,
            timeline_id=timeline_id,
            reason="candidate_like" if "candidate" in str(reason) else "taint_violation",
            detected_fields=(gateway.get("state_field_classifier") or {}).get("forbidden_paths") or guard.get("forbidden_paths") or [],
            raw_response=raw_response,
            provider=provider,
            model=model,
            prompt_version=prompt_version,
        )
        return envelope

    envelope["payload"] = deepcopy(payload)
    envelope["parse_status"] = "accepted"
    envelope["quarantine_status"] = "decomposed"
    envelope["decomposition_allowed"] = True
    return envelope


class DraftDecomposer:
    def decompose(self, envelope):
        if not isinstance(envelope, dict) or not envelope.get("decomposition_allowed"):
            return {
                "decomposer": "DraftDecomposer",
                "accepted": False,
                "reason": "decomposition_not_allowed",
                "safe_objects": [],
            }
        payload = envelope.get("payload") or {}
        safe_objects = []
        rejected = []
        for key, action_type in SAFE_DECOMPOSITION_KEYS.items():
            raw_items = payload.get(key)
            if raw_items is None:
                continue
            items = raw_items if isinstance(raw_items, list) else [raw_items]
            for item in items:
                guard = guard_llm_payload(item if isinstance(item, dict) else {"text": str(item)}, context="draft_decomposer.%s" % key)
                if not guard.get("accepted"):
                    rejected.append({"key": key, "reason": "forbidden_field", "guard": guard})
                    continue
                safe_objects.append(
                    {
                        "source_key": key,
                        "action_type": action_type,
                        "payload": deepcopy(item),
                        "source_draft_id": envelope.get("draft_id"),
                        "source_draft_digest": envelope.get("llm_response_digest"),
                        "taint": "llm_shadow",
                    }
                )
        return {
            "decomposer": "DraftDecomposer",
            "accepted": True,
            "safe_objects": safe_objects,
            "rejected_objects": rejected,
            "source_draft_id": envelope.get("draft_id"),
        }


class CandidatePatchFirewall:
    def validate(self, action_proposal_set):
        proposals = []
        if isinstance(action_proposal_set, dict):
            proposals = action_proposal_set.get("action_proposals") or action_proposal_set.get("proposals") or []
        elif isinstance(action_proposal_set, list):
            proposals = action_proposal_set
        failures = []
        for index, proposal in enumerate(proposals):
            if not isinstance(proposal, dict):
                failures.append("proposal_%d_not_object" % index)
                continue
            action_type = proposal.get("action_type") or proposal.get("patch_type") or proposal.get("type")
            if action_type in FORBIDDEN_ACTION_TYPES:
                failures.append("proposal_%d_forbidden_action:%s" % (index, action_type))
            if action_type not in ALLOWED_ACTION_TYPES:
                failures.append("proposal_%d_action_not_allowed:%s" % (index, action_type))
            forbidden_paths = scan_forbidden_field_paths(proposal)
            if forbidden_paths:
                failures.append("proposal_%d_forbidden_paths:%s" % (index, ",".join(forbidden_paths[:8])))
        return {
            "firewall": "CandidatePatchFirewall",
            "accepted": not failures,
            "decision": "accept" if not failures else "reject",
            "failures": failures,
            "proposal_count": len(proposals),
            "policy": "Shadow proposals may enter review queues only; they may not patch candidate state.",
        }


class ShadowReconciler:
    def __init__(self, patch_firewall=None):
        self.patch_firewall = patch_firewall or CandidatePatchFirewall()

    def reconcile(self, authoritative_candidate_digest, llm_full_draft_envelope, decomposed_objects, *, narrative_facts=None):
        safe_objects = (decomposed_objects or {}).get("safe_objects") or []
        proposals = []
        for index, item in enumerate(safe_objects):
            action_type = item.get("action_type")
            if action_type not in ALLOWED_ACTION_TYPES:
                continue
            proposals.append(
                {
                    "proposal_id": "SAP-%s-%03d" % ((llm_full_draft_envelope or {}).get("draft_id", "draft")[-8:], index + 1),
                    "action_type": action_type,
                    "payload": deepcopy(item.get("payload")),
                    "source_draft_id": (llm_full_draft_envelope or {}).get("draft_id"),
                    "source_candidate_digest": authoritative_candidate_digest,
                    "narrative_facts_digest": stable_digest(narrative_facts or {}),
                    "may_affect": ["agenda_ordering", "review_queue", "evidence_queue", "front_report_badge"],
                    "may_not_affect": ["numeric_flows", "indicators", "hard_state", "hidden_backend", "committed_state"],
                }
            )
        result = {
            "set_kind": "ShadowActionProposalSet",
            "source_draft_id": (llm_full_draft_envelope or {}).get("draft_id"),
            "source_candidate_digest": authoritative_candidate_digest,
            "action_proposals": proposals,
        }
        result["candidate_patch_firewall"] = self.patch_firewall.validate(result)
        if not result["candidate_patch_firewall"].get("accepted"):
            result["action_proposals"] = []
        result["shadow_action_proposal_set_digest"] = stable_digest(result)
        return result


def llm_full_draft_prompt_contract_summary(script_contract_bundle=None, runtime_audit_packet=None):
    return {
        "prompt_contract": "script_contracted_non_authoritative_shadow_draft",
        "script_contract_digest": _digest_or_blank(script_contract_bundle),
        "runtime_audit_packet_digest": _digest_or_blank(runtime_audit_packet),
        "required_output_kind": FULL_DRAFT_KIND,
        "allowed_outputs": sorted(SAFE_DECOMPOSITION_KEYS.keys()),
        "forbidden_outputs": sorted(STREAMING_FORBIDDEN_KEYS),
        "instruction": (
            "You are producing a script-contracted, non-authoritative shadow draft. "
            "Do not output candidate state, numeric flows, hard state, committed state, "
            "old_value, new_value, delta, exact_delta, or index_delta_record."
        ),
    }
