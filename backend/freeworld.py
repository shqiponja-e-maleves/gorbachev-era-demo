"""Freeworld/exploratory proposal compiler and local adjudicator."""

from __future__ import annotations

import hashlib
import json
from copy import deepcopy

try:
    from .auto_adjudication import decide_effect_admission, mechanism_gap_ledger_entry, scenario_bundle_for_gap
    from .config import feature_flag_enabled
    from .forbidden_field_guard import guard_llm_payload, structured_rejection
    from .mechanism_hypothesis import assumption_ledger_payload, mechanism_hypothesis_guard
except ImportError:
    from auto_adjudication import decide_effect_admission, mechanism_gap_ledger_entry, scenario_bundle_for_gap
    from config import feature_flag_enabled
    from forbidden_field_guard import guard_llm_payload, structured_rejection
    from mechanism_hypothesis import assumption_ledger_payload, mechanism_hypothesis_guard


VALID_PROPOSAL_TYPES = {"open_world_counterfactual", "exploratory_scenario", "external_context_shift"}
VALID_EPISTEMIC_STATUS = {"speculative", "assumed", "corroborated", "verified"}
VALID_EVENT_TYPES = {
    "external_industrial_pressure",
    "external_security_pressure",
    "international_credit_shift",
    "commodity_supply_shock",
    "public_opinion_signal",
    "institutional_change",
    "other",
}
VALID_INTENSITIES = {"low", "medium", "high"}
VALID_DIRECTIONS = {"increase", "decrease", "neutral", "mixed"}
VALID_POLICY_AREAS = {"economy", "security", "international", "party", "republic", "social", "other"}
VALID_INTERVENTION_OPS = {
    "remove_document",
    "inject_document",
    "alter_directive",
    "set_event_outcome",
    "set_policy_param",
    "perturb_input_indicator",
}


def canonical_json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def stable_digest(value, length=16):
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()[:length]


def _disabled():
    return {
        "ok": False,
        "decision": "disabled",
        "code": "FREEWORLD-DISABLED",
        "message": "FREEWORLD_ENABLED is false; exploratory world proposals are disabled.",
        "main_timeline_unchanged": True,
    }


def _safe_list(value):
    return value if isinstance(value, list) else []


def compile_intervention_spec(row):
    guard = guard_llm_payload(row or {}, context="freeworld_intervention", output_type="InterventionSpec")
    if guard.get("forbidden_paths"):
        return None, ["intervention_contains_forbidden_fields:%s" % ",".join(guard.get("forbidden_paths") or [])]
    if not isinstance(row, dict):
        return None, ["intervention_not_object"]
    op = str(row.get("op") or row.get("operation") or "")
    if op not in VALID_INTERVENTION_OPS:
        return None, ["intervention_op_not_allowed:%s" % op]
    field = str(row.get("field") or "")
    if any(token in field for token in ("committed", "hard_state", "numeric_flows", "conservation")):
        return None, ["intervention_targets_result_side:%s" % field]
    spec = {
        "op": op,
        "target": deepcopy(row.get("target") or {}),
        "field": field,
        "value": deepcopy(row.get("value")),
        "requires_confirmation": True,
    }
    return spec, []


def compile_proposed_exogenous_event(row):
    guard = guard_llm_payload(row or {}, context="proposed_exogenous_event", output_type="ProposedExogenousEvent")
    if guard.get("forbidden_paths"):
        return None, ["event_contains_forbidden_fields:%s" % ",".join(guard.get("forbidden_paths") or [])]
    if not isinstance(row, dict):
        return None, ["event_not_object"]
    event_type = str(row.get("event_type") or "other")
    if event_type not in VALID_EVENT_TYPES:
        event_type = "other"
    intensity = str(row.get("intensity") or "low")
    if intensity not in VALID_INTENSITIES:
        intensity = "low"
    direction = str(row.get("direction") or "mixed")
    if direction not in VALID_DIRECTIONS:
        direction = "mixed"
    policy_area = str(row.get("policy_area") or "other")
    if policy_area not in VALID_POLICY_AREAS:
        policy_area = "other"
    event = {
        "event_id": str(row.get("event_id") or "PXE-%s" % stable_digest(row, 10).upper()),
        "event_type": event_type,
        "scope": str(row.get("scope") or "sandbox_branch"),
        "intensity": intensity,
        "policy_area": policy_area,
        "applicable_month": str(row.get("applicable_month") or ""),
        "direction": direction,
        "directional_hints": deepcopy(_safe_list(row.get("directional_hints"))),
        "proposed_by": "llm",
        "requires_confirmation": True,
    }
    return event, []


def scenario_bundle_from_proposal(proposal):
    variants = _safe_list((proposal or {}).get("scenario_variants"))
    if not variants:
        variants = [
            {"name": "low_effect", "epistemic_status": "assumed", "mechanism_params": {}},
            {"name": "medium_effect", "epistemic_status": "assumed", "mechanism_params": {}},
            {"name": "high_effect", "epistemic_status": "assumed", "mechanism_params": {}},
            {"name": "adverse_feedback", "epistemic_status": "assumed", "mechanism_params": {}},
            {"name": "conservative_fallback", "epistemic_status": "assumed", "mechanism_params": {}},
            {"name": "reformist_interpretation", "epistemic_status": "assumed", "mechanism_params": {}},
            {"name": "security_interpretation", "epistemic_status": "assumed", "mechanism_params": {}},
            {"name": "fiscal_constraint_interpretation", "epistemic_status": "assumed", "mechanism_params": {}},
        ]
    sanitized = []
    for row in variants:
        if not isinstance(row, dict):
            continue
        guard = guard_llm_payload(row, context="scenario_variant", output_type="ScenarioBundle")
        if guard.get("forbidden_paths"):
            continue
        status = str(row.get("epistemic_status") or "assumed")
        if status not in VALID_EPISTEMIC_STATUS:
            status = "assumed"
        sanitized.append(
            {
                "name": str(row.get("name") or "variant"),
                "mechanism_params": deepcopy(row.get("mechanism_params") or {}),
                "epistemic_status": status,
            }
        )
    bundle = {
        "scenario_bundle_id": "SCEN-%s" % stable_digest({"proposal": proposal, "variants": sanitized}, 12).upper(),
        "base_proposal_id": (proposal or {}).get("proposal_id"),
        "variants": sanitized,
        "requires_confirmation": True,
    }
    return bundle


class LocalWorldCompiler:
    def compile(self, proposal):
        if not feature_flag_enabled("FREEWORLD_ENABLED"):
            return _disabled()
        if not isinstance(proposal, dict):
            return structured_rejection("world_proposal_not_object", context="freeworld", output_type="WorldProposal", payload={})
        guard = guard_llm_payload(proposal, context="freeworld", output_type="WorldProposal")
        if guard.get("forbidden_paths"):
            return structured_rejection("world_proposal_contains_forbidden_fields", context="freeworld", output_type="WorldProposal", payload=proposal)
        proposal_id = str(proposal.get("proposal_id") or "WP-%s" % stable_digest(proposal, 12).upper())
        proposal_type = str(proposal.get("proposal_type") or "exploratory_scenario")
        if proposal_type not in VALID_PROPOSAL_TYPES:
            proposal_type = "exploratory_scenario"
        epistemic_status = str(proposal.get("epistemic_status") or "speculative")
        if epistemic_status not in VALID_EPISTEMIC_STATUS:
            epistemic_status = "speculative"
        blockers = []
        interventions = []
        for row in _safe_list(proposal.get("proposed_interventions")):
            spec, failures = compile_intervention_spec(row)
            blockers.extend(failures)
            if spec:
                interventions.append(spec)
        exogenous_events = []
        for row in _safe_list(proposal.get("proposed_exogenous_events")):
            event, failures = compile_proposed_exogenous_event(row)
            blockers.extend(failures)
            if event:
                exogenous_events.append(event)
        mechanisms = []
        mechanism_gaps = []
        for row in _safe_list(proposal.get("proposed_mechanisms")):
            hypothesis, advisories = mechanism_hypothesis_guard(row)
            if not hypothesis or hypothesis.get("status") == "rejected":
                blockers.append("mechanism_hypothesis_rejected")
            elif hypothesis.get("status") != "draft":
                hypothesis = deepcopy(hypothesis)
                hypothesis["status"] = "draft"
                mechanisms.append(hypothesis)
            else:
                mechanisms.append(hypothesis)
            if advisories:
                blockers.extend(
                    "mechanism_advisory:%s" % advisory.get("code")
                    for advisory in advisories
                    if isinstance(advisory, dict) and advisory.get("code") == "MECHANISM-HYPOTHESIS-FORBIDDEN-FIELD"
                )
        if proposal.get("requires_new_mechanism") or (proposal.get("evidence_needs") and not mechanisms):
            mechanism_gaps.append(
                mechanism_gap_ledger_entry(
                    {"proposal_id": proposal_id, "proposal_type": proposal_type},
                    month_id=str(proposal.get("applicable_month") or ""),
                    fallback="scenario_bundle",
                )
            )
        assumptions = []
        for event in exogenous_events:
            assumptions.append(
                {
                    "assumption_id": event.get("event_id"),
                    "type": "speculative_event",
                    "statement": "%s:%s" % (event.get("event_type"), event.get("intensity")),
                    "confidence": "low",
                    "epistemic_status": epistemic_status,
                    "used_in": ["exploratory_branch"],
                }
            )
        assumptions.extend(mechanisms)
        ledger = assumption_ledger_payload("exploratory", proposal.get("applicable_month") or "", assumptions)
        bundle = scenario_bundle_from_proposal({"proposal_id": proposal_id, **proposal})
        evidence_grade = {
            "verified": "A_verified",
            "corroborated": "B_corroborated",
            "assumed": "D_speculative",
            "speculative": "D_speculative",
        }.get(epistemic_status, "unknown")
        mechanism_status = "approved" if not mechanisms and not mechanism_gaps else ("draft" if mechanisms else "missing")
        effect_admission = decide_effect_admission(evidence_grade, mechanism_status, source_type="speculative")
        canonical_safe_inputs = []
        if effect_admission in {"exact", "bounded", "coarse"}:
            canonical_safe_inputs = [
                {
                    "input_id": "FWIN-%s" % stable_digest({"proposal_id": proposal_id, "event": event}, 10).upper(),
                    "input_type": "freeworld_exogenous_input",
                    "source_proposal_id": proposal_id,
                    "payload": deepcopy(event),
                    "effect_admission": effect_admission,
                }
                for event in exogenous_events
            ]
        compiled = {
            "ok": not blockers,
            "decision": "compiled" if not blockers else "reject",
            "mode": "freeworld",
            "branch_scope": "sandbox_only",
            "proposal_id": proposal_id,
            "proposal_type": proposal_type,
            "natural_language_summary": str(proposal.get("natural_language_summary") or ""),
            "timeline_context": deepcopy(proposal.get("timeline_context") or {}),
            "applicable_month": str(proposal.get("applicable_month") or ""),
            "intervention_specs": interventions,
            "proposed_exogenous_events": exogenous_events,
            "mechanism_hypotheses": mechanisms,
            "mechanism_gap_ledger": mechanism_gaps,
            "scenario_bundle": bundle,
            "default_gap_scenario_bundle": scenario_bundle_for_gap(
                {"proposal_id": proposal_id, "proposal_type": proposal_type},
                month_id=str(proposal.get("applicable_month") or ""),
            ),
            "evidence_needs": deepcopy(_safe_list(proposal.get("evidence_needs"))),
            "epistemic_status": epistemic_status,
            "evidence_grade": evidence_grade,
            "mechanism_status": mechanism_status,
            "effect_admission": effect_admission,
            "canonical_safe_inputs": canonical_safe_inputs,
            "requires_confirmation": True,
            "assumption_ledger": ledger,
            "limitations": [str(item) for item in proposal.get("limitations") or [] if item],
            "blockers": blockers,
            "main_timeline_unchanged": True,
            "proposal_digest": stable_digest(proposal, 24),
        }
        compiled["adjudication_input_digest"] = stable_digest(compiled, 24)
        return compiled


class LocalAdjudicator:
    def adjudicate(self, compiled, *, confirmed=False):
        if not isinstance(compiled, dict):
            return structured_rejection("compiled_world_not_object", context="freeworld_adjudicator", output_type="CompiledWorldProposal", payload={})
        if compiled.get("decision") == "disabled":
            return compiled
        if compiled.get("blockers"):
            return {
                "ok": False,
                "decision": "reject",
                "reason": "compiled_world_has_blockers",
                "blockers": deepcopy(compiled.get("blockers") or []),
                "main_timeline_unchanged": True,
            }
        guard = guard_llm_payload(compiled, context="freeworld_adjudicator", output_type="CompiledWorldProposal")
        if guard.get("forbidden_paths"):
            return structured_rejection("compiled_world_contains_forbidden_fields", context="freeworld_adjudicator", output_type="CompiledWorldProposal", payload=compiled)
        if not confirmed and not feature_flag_enabled("AUTO_ADJUDICATION_ENABLED"):
            return {
                "ok": False,
                "decision": "revise_to_safe_spec",
                "reason": "human_confirmation_required_before_sandbox_replay",
                "requires_confirmation": True,
                "safe_spec": deepcopy(compiled),
                "main_timeline_unchanged": True,
            }
        return {
            "ok": True,
            "decision": "accept",
            "branch_scope": "sandbox_only",
            "requires_confirmation": False if confirmed or feature_flag_enabled("AUTO_ADJUDICATION_ENABLED") else True,
            "auto_adjudicated": bool(not confirmed and feature_flag_enabled("AUTO_ADJUDICATION_ENABLED")),
            "compiled_world": deepcopy(compiled),
            "adjudication_digest": stable_digest(compiled, 24),
            "main_timeline_unchanged": True,
        }


def freeworld_entrypoint(proposal, *, confirmed=False):
    compiler = LocalWorldCompiler()
    compiled = compiler.compile(proposal)
    return LocalAdjudicator().adjudicate(compiled, confirmed=confirmed)
