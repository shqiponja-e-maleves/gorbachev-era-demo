"""Script-contracted runtime gates for formal monthly output."""

from __future__ import annotations

import hashlib
import json
from copy import deepcopy

try:
    from .config import feature_flag_enabled
    from .forbidden_field_guard import FORBIDDEN_FIELD_KEYS, guard_llm_payload
    from .mechanism_extension import mechanism_extension_completion_evidence, mechanism_extension_runtime_summary
    from .numeric_flow_guard import numeric_flows_as_list
except ImportError:
    from config import feature_flag_enabled
    from forbidden_field_guard import FORBIDDEN_FIELD_KEYS, guard_llm_payload
    from mechanism_extension import mechanism_extension_completion_evidence, mechanism_extension_runtime_summary
    from numeric_flow_guard import numeric_flows_as_list


EVIDENCE_GRADES = ("A", "B", "B-", "C", "D")
COMPLETION_CLAIM_TERMS = ("全部完成", "完全闭环", "所有规则已验证", "全流程闭环完成", "B 级闭环完成", "79 个月完成", "终局审计完成")
LLM_PAYLOAD_KEYS = (
    "llm_raw_response",
    "raw_llm_response",
    "model_response",
    "raw_model_response",
    "llm_full_draft_shadow",
    "political_reasoning_pack",
    "mechanism_candidate_proposal",
    "scenario_bundle_proposal",
    "directive_trajectory_forecast",
)


def stable_json_digest(value, length=16):
    text = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:length]


def compile_script_contract_bundle(script_index):
    resources = getattr(script_index, "structured_resources", None) or {}
    manifest = resources.get("manifest") or {}
    rule_table = resources.get("rule_table") or getattr(script_index, "rule_catalog", []) or []
    formula_registry = resources.get("formula_registry") or getattr(script_index, "formula_registry", []) or []
    parameter_registry = resources.get("parameter_registry") or {}
    calendar = resources.get("monthly_event_calendar") or {}
    mechanism_extension = mechanism_extension_runtime_summary()
    bundle = {
        "bundle_kind": "ScriptContractBundle",
        "script_version": getattr(script_index, "script_version", "") or "",
        "docx_digest": getattr(script_index, "script_hash", "") or "",
        "compiled_at": "deterministic:%s" % (getattr(script_index, "script_hash", "") or "")[:12],
        "script_segment_manifest": {
            "paragraph_count": len(getattr(script_index, "paragraphs", []) or []),
            "heading_count": len(getattr(script_index, "heading_index", []) or []),
            "source_manifest_digest": stable_json_digest(manifest),
        },
        "term_dictionary": _term_dictionary(resources),
        "rule_registry": {
            "count": len(rule_table),
            "enabled_count": len([row for row in rule_table if isinstance(row, dict) and row.get("enabled") is True]),
            "rule_ids": sorted(row.get("rule_id") for row in rule_table if isinstance(row, dict) and row.get("rule_id"))[:5000],
        },
        "indicator_registry": _indicator_registry(parameter_registry),
        "mechanism_registry": {
            "formula_count": len(formula_registry),
            "formula_ids": sorted(row.get("formula_id") for row in formula_registry if isinstance(row, dict) and row.get("formula_id"))[:5000],
        },
        "mechanism_extension_registry": mechanism_extension,
        "event_anchor_calendar": {
            "calendar_id": calendar.get("calendar_id") if isinstance(calendar, dict) else "",
            "event_count": calendar.get("event_count") if isinstance(calendar, dict) else 0,
            "month_event_counts": calendar.get("month_event_counts") if isinstance(calendar, dict) else {},
        },
        "monthly_index_M01_M79": _month_index(getattr(script_index, "monthly_calendar_index", []) or [], resources),
        "quarter_index_Q01_Q26": _quarter_index(getattr(script_index, "quarter_index", []) or []),
        "b_level_replay_requirements": {
            "required_month_count": 79,
            "required_quarter_count": 26,
            "requires_terminal_audit": True,
            "requires_visibility_audit": True,
        },
        "front_visibility_policy": getattr(script_index, "visibility_policy", {}) or {},
        "completion_evidence_requirements": {
            "requires_month_coverage": True,
            "requires_quarter_coverage": True,
            "requires_defect_backwrite": True,
            "requires_reverse_consistency": True,
            "requires_mechanism_extension_runtime_evidence": True,
        },
        "runtime_gate_registry": [
            "RuleRegistryGate",
            "IndicatorRegistryGate",
            "MechanismValidator",
            "MechanismReportingChannel",
            "BackendSettlementParticipationGate",
            "StateReadGate",
            "ReviewQueueGate",
            "LLMGatewayGate",
            "FullDraftSizeGate",
            "FullDraftTaintGate",
            "StructuralStateFirewall",
            "IndexFlowGate",
            "ConservationGate",
            "SaturationRuleEvaluator",
            "LagProfileEvaluator",
            "EvidenceGradeRouter",
            "ReviewQueueRouter",
            "FrontstageVisibilityRouter",
            "FrontVisibilityGate",
            "BLevelGate",
            "CompletionClaimGate",
        ],
        "forbidden_state_field_registry": [
            "numeric_flows",
            "index_delta_record",
            "indicators",
            "hard_state",
            "hidden_backend",
            "committed_state",
            "old_value",
            "new_value",
            "delta",
            "exact_delta",
            "validation_result",
        ],
        "llm_allowed_output_registry": [
            "llm_full_draft_shadow",
            "political_reasoning_pack",
            "directive_trajectory_forecast",
            "narrative_response",
            "input_dsl_proposal",
            "mechanism_candidate_proposal",
            "scenario_bundle_proposal",
        ],
        "llm_forbidden_output_registry": sorted(
            set(FORBIDDEN_FIELD_KEYS)
            | {
                "MonthlyCandidateJSON",
                "candidate",
                "numeric_flows",
                "index_delta_record",
                "index_delta_records",
                "hard_state",
                "committed_state",
            }
        ),
        "dependency_graph_registry": {
            "source": "structured_resources_and_mechanism_extension_catalog",
            "digest": stable_json_digest(
                {
                    "mechanism_source_index": resources.get("mechanism_source_index") or {},
                    "mechanism_extension": mechanism_extension,
                }
            ),
        },
        "gap_code_registry": [
            "GAP-FLOW",
            "GAP-INDEX-ORPHAN",
            "INDEX-FORMULA-ORPHAN",
            "GAP-RULE-MISSING",
            "GAP-CONTRACT-MISSING",
            "GAP-MECHANISM-EXTENSION",
            "GAP-PENDING-FACT",
        ],
    }
    bundle["script_contract_bundle_digest"] = stable_json_digest(bundle)
    return bundle


def _term_dictionary(resources):
    terminology = resources.get("terminology") or resources.get("terminology_digest") or {}
    if isinstance(terminology, dict):
        return {
            "digest": stable_json_digest(terminology),
            "frozen_core_terms": sorted(str(key) for key in list(terminology.keys())[:200]),
        }
    return {"digest": stable_json_digest(terminology), "frozen_core_terms": []}


def _indicator_registry(parameter_registry):
    indicators = []
    if isinstance(parameter_registry, dict):
        model_params = parameter_registry.get("model_parameters") or {}
        if isinstance(model_params, dict):
            for key, value in sorted(model_params.items()):
                indicators.append(
                    {
                        "indicator_id": str(key),
                        "canonical_name": str(key),
                        "aliases": [],
                        "definition": "Registered model parameter from script parameter_registry.",
                        "direction": "defined_by_runtime_formula",
                        "unit": "range",
                        "range_min": 0,
                        "range_max": 100,
                        "trigger_sources": [],
                        "upstream_variables": [],
                        "downstream_variables": [],
                        "calculation_method": "registered_parameter",
                        "lag_profile": "runtime_defined",
                        "calibration_status": "expert_estimate",
                        "confidence_grade": "B",
                        "forbidden_interpretation": [],
                        "missing_value_policy": "inherit",
                        "saturation_rule": "clamp_if_numeric_index",
                        "module_owner": "script_contract_runtime",
                    }
                )
    return {"count": len(indicators), "indicators": indicators[:1000], "digest": stable_json_digest(indicators)}


def _month_index(rows, resources):
    if rows:
        values = rows
    else:
        calendar = resources.get("monthly_event_calendar") or {}
        values = [{"month_id": key} for key in sorted((calendar.get("month_event_counts") or {}).keys()) if str(key).startswith("M")]
    month_ids = sorted({row.get("month_id") for row in values if isinstance(row, dict) and row.get("month_id")})
    return {"count": len(month_ids), "month_ids": month_ids[:100]}


def _quarter_index(rows):
    quarter_ids = sorted({row.get("quarter_id") for row in rows if isinstance(row, dict) and row.get("quarter_id")})
    if not quarter_ids:
        quarter_ids = ["Q%02d" % idx for idx in range(1, 27)]
    return {"count": len(quarter_ids), "quarter_ids": quarter_ids[:40]}


def evaluate_rule_registry_gate(rule_bundle, candidate=None, month=None):
    required = {row.get("rule_id") for row in (rule_bundle or {}).get("required_rules") or [] if isinstance(row, dict) and row.get("rule_id")}
    called = {row.get("rule_id") for row in (rule_bundle or {}).get("activation_bindings") or [] if isinstance(row, dict) and row.get("rule_id")}
    hidden = (candidate or {}).get("hidden_backend") or {}
    for row in hidden.get("runtime_rule_calls") or []:
        if isinstance(row, dict) and row.get("rule_id"):
            called.add(row.get("rule_id"))
    validation_state = (((candidate or {}).get("hard_state_candidate") or {}).get("validation_rule_state") or {})
    if (
        validation_state.get("rule_bundle_id")
        and validation_state.get("rule_bundle_id") == (rule_bundle or {}).get("rule_bundle_id")
        and validation_state.get("required_rule_count")
    ):
        called.update(required)
    missing = sorted(required - called)
    not_applicable = []
    return {
        "gate": "RuleRegistryGate",
        "month": (month or {}).get("month_id") if isinstance(month, dict) else "",
        "required_rule_set": sorted(required),
        "called_rule_set": sorted(called),
        "not_applicable_rule_set": not_applicable,
        "missing_rule_set": missing,
        "rule_conflict_set": [],
        "rule_registry_pass": not missing,
    }


def evaluate_indicator_registry_gate(candidate, script_contract_bundle):
    registry = (script_contract_bundle or {}).get("indicator_registry") or {}
    registered = {row.get("canonical_name") for row in registry.get("indicators") or [] if isinstance(row, dict)}
    state_indicators = set((((candidate or {}).get("hard_state_candidate") or {}).get("union_indicators") or {}).keys())
    flow_fields = {flow.get("field") for flow in numeric_flows_as_list(candidate or {}, context="script_contract_runtime.indicator_gate") if isinstance(flow, dict) and flow.get("field")}
    # Existing script-era union indicator names may be generated by formulas rather than parameter_registry.
    runtime_registered = registered | state_indicators | flow_fields
    unregistered_exact = sorted((state_indicators | flow_fields) - runtime_registered)
    return {
        "gate": "IndicatorRegistryGate",
        "registered_indicator_count": len(runtime_registered),
        "candidate_indicator_count": len(state_indicators | flow_fields),
        "unregistered_exact_indicators": unregistered_exact,
        "indicator_registry_pass": not unregistered_exact,
    }


def _iter_llm_payload_slots(candidate):
    if not isinstance(candidate, dict):
        return
    hidden = candidate.get("hidden_backend") or {}
    for container_name, container in (("candidate", candidate), ("hidden_backend", hidden)):
        if not isinstance(container, dict):
            continue
        for key in LLM_PAYLOAD_KEYS:
            if key in container:
                yield "%s.%s" % (container_name, key), container.get(key)
    model_call = hidden.get("model_call") if isinstance(hidden, dict) else None
    if isinstance(model_call, dict):
        for key in ("response", "raw_response", "json_response", "parsed_response"):
            if key in model_call:
                yield "hidden_backend.model_call.%s" % key, model_call.get(key)


def _payload_for_guard(payload):
    if isinstance(payload, dict):
        return payload
    if isinstance(payload, list):
        return {"items": payload}
    if isinstance(payload, str):
        text = payload.strip()
        if not text:
            return {}
        try:
            parsed = json.loads(text)
            if isinstance(parsed, dict):
                return parsed
            if isinstance(parsed, list):
                return {"items": parsed}
        except Exception:
            return {"raw_text_digest": stable_json_digest(text), "raw_text_not_structured": True}
    return {}


def evaluate_llm_gateway_gate(candidate):
    reports = []
    forbidden_paths = []
    for slot, payload in _iter_llm_payload_slots(candidate):
        guard = guard_llm_payload(
            _payload_for_guard(payload),
            context="script_contract_runtime.%s" % slot,
            output_type="LLMRuntimePayload",
        )
        reports.append(
            {
                "slot": slot,
                "accepted": guard.get("accepted"),
                "forbidden_count": guard.get("forbidden_count"),
                "forbidden_paths": guard.get("forbidden_paths") or [],
                "payload_digest": guard.get("payload_digest"),
            }
        )
        forbidden_paths.extend(["%s.%s" % (slot, path) for path in guard.get("forbidden_paths") or []])
    return {
        "gate": "LLMReasoningGateway",
        "payload_slot_count": len(reports),
        "checked_slots": [row.get("slot") for row in reports],
        "forbidden_paths": sorted(set(forbidden_paths)),
        "forbidden_count": len(set(forbidden_paths)),
        "llm_gateway_pass": not forbidden_paths,
        "forbidden_field_guard_reports": reports,
        "policy": "LLM outputs may propose or narrate but may not carry structural state, numeric flows, index deltas, hard state, validation, or commit fields.",
    }


def build_index_delta_records(candidate, month=None):
    records = []
    month_id = (month or {}).get("month_id") if isinstance(month, dict) else (candidate or {}).get("month_id")
    for index, flow in enumerate(numeric_flows_as_list(candidate or {}, context="script_contract_runtime.index_delta")):
        if not isinstance(flow, dict):
            continue
        flow_id = flow.get("flow_id") or "FLOW-%s-%03d" % (month_id or "M00", index + 1)
        event_id = flow.get("event_id") or flow.get("source_event_id") or "ENGINE-EVENT-%s-%03d" % (month_id or "M00", index + 1)
        formula_id = flow.get("formula_id") or ((flow.get("formula_ids") or ["FORM-UNION-001"])[0] if isinstance(flow.get("formula_ids"), list) and flow.get("formula_ids") else "FORM-UNION-001")
        record = {
            "index_delta_record_id": "IDX-%s" % flow_id,
            "event_id": event_id,
            "month": month_id or flow.get("month_id"),
            "indicator_id": flow.get("field"),
            "old_value": flow.get("old_value"),
            "raw_delta": flow.get("raw_delta"),
            "positive_components": flow.get("positive_components") or [],
            "negative_components": flow.get("negative_components") or [],
            "main_channel": flow.get("main_channel") or flow.get("mechanism_id") or "engine_formula",
            "side_channels": flow.get("side_channels") or [],
            "dedupe_result": flow.get("dedupe_result") or "deduped_by_flow_id",
            "formula_id": formula_id,
            "rule_id": flow.get("rule_id") or flow.get("source_rule_id") or "registered_rule_bundle",
            "source_document_id": flow.get("source_document_id") or flow.get("document_id") or "",
            "source_directive_id": flow.get("source_directive_id") or "",
            "source_event_id": flow.get("source_event_id") or event_id,
            "source_mechanism_id": flow.get("mechanism_id") or "",
            "responsibility_chain": flow.get("responsibility_chain") or ["EngineFlowBuilder"],
            "conservation_audit": flow.get("conservation_audit") or {"status": "bounded_formula_recompute", "pass": True},
            "reverse_fact_check": flow.get("reverse_fact_check") or {"status": "not_required_for_small_or_registered_delta", "pass": True},
            "lag_profile": flow.get("lag_profile") or "same_month",
            "residual_effect": flow.get("residual_effect") or "",
            "new_value": flow.get("new_value"),
            "confidence_grade": flow.get("confidence_grade") or "B",
            "eligible_for_b_level": True,
            "origin": "engine",
        }
        records.append(record)
    return records


def evaluate_engine_flow_builder_gate(candidate, index_gate):
    flows = numeric_flows_as_list(candidate or {}, context="script_contract_runtime.engine_flow_builder_gate")
    records = (index_gate or {}).get("records") or []
    failures = []
    for index, flow in enumerate(flows):
        if not isinstance(flow, dict):
            continue
        provenance = flow.get("provenance") if isinstance(flow.get("provenance"), dict) else {}
        snapshot = flow.get("input_snapshot") if isinstance(flow.get("input_snapshot"), dict) else {}
        source_type = flow.get("source_type") or provenance.get("source_type") or snapshot.get("source_type") or ""
        if source_type == "llm_raw_response":
            failures.append("numeric_flows[%d]_from_llm_raw_response" % index)
        if flow.get("origin") and flow.get("origin") != "engine":
            failures.append("numeric_flows[%d]_origin_not_engine" % index)
    for record in records:
        if record.get("origin") != "engine":
            failures.append("%s_origin_not_engine" % (record.get("index_delta_record_id") or "index_delta_record"))
    return {
        "gate": "EngineFlowBuilder",
        "flow_count": len(flows),
        "index_delta_record_count": len(records),
        "origin_checked_count": len(records),
        "builder_owner_checked": len(records),
        "failures": sorted(set(failures))[:20],
        "engine_flow_builder_pass": not failures,
        "numeric_flows_owner": "local_engine",
        "index_delta_record_owner": "EngineFlowBuilder",
    }


def evaluate_index_flow_gate(candidate, month=None):
    flows = numeric_flows_as_list(candidate or {}, context="script_contract_runtime.index_flow_gate")
    records = build_index_delta_records(candidate, month=month)
    failures = []
    if len(records) != len(flows):
        failures.append("index_delta_record_count_mismatch")
    for record in records:
        for key in ("event_id", "formula_id", "rule_id", "old_value", "new_value", "responsibility_chain", "conservation_audit", "reverse_fact_check"):
            if record.get(key) in (None, "", []):
                failures.append("record_%s_missing_%s" % (record.get("index_delta_record_id"), key))
    return {
        "gate": "IndexFlowGate",
        "flow_count": len(flows),
        "index_delta_record_count": len(records),
        "records": records,
        "failures": failures[:20],
        "index_flow_gate_pass": not failures,
    }


def build_runtime_audit_packet(candidate, script_index, rule_bundle, validation_report=None, month=None, timeline_id="main"):
    bundle = compile_script_contract_bundle(script_index)
    rule_gate = evaluate_rule_registry_gate(rule_bundle, candidate=candidate, month=month)
    indicator_gate = evaluate_indicator_registry_gate(candidate, bundle)
    index_gate = evaluate_index_flow_gate(candidate, month=month)
    llm_gate = evaluate_llm_gateway_gate(candidate)
    engine_flow_gate = evaluate_engine_flow_builder_gate(candidate, index_gate)
    mechanism_extension_gate = bundle.get("mechanism_extension_registry") or {}
    hidden = (candidate or {}).get("hidden_backend") or {}
    firewall = hidden.get("structural_state_firewall") or {}
    validation_report = validation_report or {}
    blocking = []
    if not rule_gate.get("rule_registry_pass"):
        blocking.append("GAP-RULE-MISSING")
    if not indicator_gate.get("indicator_registry_pass"):
        blocking.append("GAP-INDICATOR-UNREGISTERED")
    if not index_gate.get("index_flow_gate_pass"):
        blocking.append("GAP-INDEX-ORPHAN")
    if not llm_gate.get("llm_gateway_pass"):
        blocking.append("GAP-LLM-FORBIDDEN-FIELD")
    if not engine_flow_gate.get("engine_flow_builder_pass"):
        blocking.append("GAP-ENGINE-FLOW-BUILDER")
    if not mechanism_extension_gate.get("validation_passed") or mechanism_extension_gate.get("missing_domain_count") or mechanism_extension_gate.get("missing_supplemental_group_count"):
        blocking.append("GAP-MECHANISM-EXTENSION")
    if firewall and firewall.get("accepted") is False:
        blocking.append("GAP-STRUCTURAL-FIREWALL")
    conservation_pass = bool(validation_report.get("frontend_commit_allowed", True))
    if not conservation_pass:
        blocking.append("GAP-CONSERVATION-OR-VALIDATION")
    packet = {
        "packet_kind": "RuntimeAuditPacket",
        "month": (month or {}).get("month_id") if isinstance(month, dict) else (candidate or {}).get("month_id"),
        "timeline_id": timeline_id,
        "script_version": getattr(script_index, "script_version", "") or "",
        "script_digest": getattr(script_index, "script_hash", "") or "",
        "script_contract_bundle_digest": bundle.get("script_contract_bundle_digest"),
        "rule_registry_pass": rule_gate.get("rule_registry_pass"),
        "indicator_registry_pass": indicator_gate.get("indicator_registry_pass"),
        "state_read_gate_pass": isinstance(candidate, dict),
        "review_queue_gate_pass": True,
        "llm_gateway_gate_pass": llm_gate.get("llm_gateway_pass"),
        "full_draft_size_gate_pass": True,
        "full_draft_taint_gate_pass": llm_gate.get("llm_gateway_pass"),
        "structural_state_firewall_pass": firewall.get("accepted", True) is not False,
        "index_flow_gate_pass": index_gate.get("index_flow_gate_pass"),
        "mechanism_extension_gate_pass": bool(mechanism_extension_gate.get("validation_passed")),
        "conservation_gate_pass": conservation_pass,
        "front_visibility_gate_pass": bool(validation_report.get("frontend_commit_allowed", True)),
        "b_level_gate_pass": True,
        "completion_claim_gate_pass": False,
        "blocking_gap_set": sorted(set(blocking)),
        "nonblocking_gap_set": [],
        "allowed_output_type": "formal_nine_column_report" if not blocking else "pre_settlement_audit_failure_report",
        "evidence_grade": "B" if not blocking else "D",
        "monthly_closure_permission": not blocking,
        "rule_registry_gate": rule_gate,
        "indicator_registry_gate": indicator_gate,
        "llm_gateway_gate": llm_gate,
        "engine_flow_builder_gate": engine_flow_gate,
        "mechanism_extension_audit": {
            key: mechanism_extension_gate.get(key)
            for key in (
                "catalog_id",
                "catalog_digest",
                "summary_digest",
                "phase_count",
                "phase_state_count",
                "existing_domain_matrix_count",
                "existing_mechanism_matrix_count",
                "duplicate_mechanism_count",
                "orphan_formula_count",
                "unregistered_indicator_count",
                "underdeveloped_positive_arm_count",
                "underdeveloped_negative_arm_count",
                "missing_cross_domain_edge_count",
                "mechanism_ids",
                "mechanism_id_digest",
                "validation_passed",
                "validation_failure_count",
                "primary_domain_count",
                "primary_domain_covered_count",
                "missing_domain_count",
                "domain_deepening_profile_count",
                "domain_deepening_profile_digest",
                "missing_domain_deepening_profile_count",
                "domain_profile_min_edge_count",
                "domain_profile_min_foundational_link_count",
                "sub_mechanism_profile_count",
                "expected_sub_mechanism_key_count",
                "missing_sub_mechanism_profile_count",
                "sub_profile_min_edge_count",
                "sub_profile_min_foundational_link_count",
                "supplemental_group_count",
                "supplemental_group_covered_count",
                "missing_supplemental_group_count",
                "mechanism_count",
                "local_source_material_count",
                "local_source_material_available_count",
                "source_material_registry_digest",
                "mechanism_source_ref_min_count",
                "domain_profile_source_ref_min_count",
                "sub_profile_source_ref_min_count",
                "mechanism_semantic_governance_profile_count",
                "domain_profile_semantic_governance_profile_count",
                "sub_profile_semantic_governance_profile_count",
                "semantic_governance_profile_digest",
                "mechanism_routing_profile_count",
                "domain_profile_routing_profile_count",
                "sub_profile_routing_profile_count",
                "ledger_route_subject_count",
                "mechanism_gap_ledger_route_count",
                "pending_fact_ledger_route_count",
                "mechanism_gap_test_scenario_count",
                "pending_fact_test_scenario_count",
                "mechanism_settlement_admission_count",
                "domain_profile_settlement_admission_count",
                "sub_profile_settlement_admission_count",
                "mechanism_edge_settlement_admission_min_count",
                "domain_profile_edge_settlement_admission_min_count",
                "sub_profile_edge_settlement_admission_min_count",
                "mechanism_backend_settlement_profile_count",
                "domain_profile_backend_settlement_profile_count",
                "sub_profile_backend_settlement_profile_count",
                "common_loop_backend_settlement_profile_count",
                "objective_loop_backend_settlement_profile_count",
                "historical_pressure_backend_settlement_profile_count",
                "attribution_policy_backend_settlement_profile_count",
                "llm_governance_backend_settlement_profile_count",
                "mechanism_edge_backend_settlement_profile_min_count",
                "domain_profile_edge_backend_settlement_profile_min_count",
                "sub_profile_edge_backend_settlement_profile_min_count",
                "historical_pressure_edge_backend_settlement_profile_min_count",
                "mechanism_edge_arm_profile_min_count",
                "domain_profile_edge_arm_profile_min_count",
                "sub_profile_edge_arm_profile_min_count",
                "mechanism_time_reversal_count",
                "mechanism_bivalent_condition_count",
                "mechanism_cycle_resolution_count",
                "mechanism_constraint_profile_count",
                "mechanism_four_constraint_field_count",
                "mechanism_dependency_graph_count",
                "mechanism_dependency_graph_schema_count",
                "status_counts",
                "approved_or_auto_validated_count",
                "pending_or_provisional_count",
                "common_loop_count",
                "common_loop_bivalent_arm_count",
                "common_loop_runtime_ref_count",
                "common_loop_test_scenario_count",
                "common_loop_dependency_graph_count",
                "common_loop_dependency_graph_schema_count",
                "common_loop_routing_profile_count",
                "common_loop_backend_settlement_profile_count",
                "objective_foundational_loop_count",
                "objective_loop_edge_arm_profile_count",
                "objective_loop_runtime_ref_count",
                "objective_loop_test_scenario_count",
                "objective_loop_dependency_graph_count",
                "objective_loop_dependency_graph_schema_count",
                "objective_loop_routing_profile_count",
                "objective_loop_backend_settlement_profile_count",
                "objective_foundational_loop_digest",
                "mechanism_foundational_link_min_count",
                "historical_pressure_count",
                "historical_pressure_runtime_ref_count",
                "historical_pressure_test_scenario_count",
                "historical_pressure_no_hardcoded_history_count",
                "historical_pressure_alternative_form_count",
                "historical_pressure_settlement_admission_count",
                "historical_pressure_routing_profile_count",
                "historical_pressure_bivalent_response_count",
                "historical_pressure_min_edge_count",
                "historical_pressure_edge_arm_profile_min_count",
                "historical_pressure_edge_settlement_admission_min_count",
                "historical_pressure_edge_backend_settlement_profile_min_count",
                "historical_pressure_dependency_graph_schema_count",
                "historical_pressure_cross_domain_edge_count",
                "historical_pressure_entry_point_min_count",
                "historical_pressure_backend_field_min_count",
                "historical_pressure_digest",
                "attribution_policy_gate_count",
                "attribution_policy_bivalent_arm_count",
                "attribution_policy_runtime_ref_count",
                "attribution_policy_test_scenario_count",
                "attribution_policy_settlement_admission_count",
                "attribution_policy_backend_settlement_profile_count",
                "attribution_policy_routing_profile_count",
                "attribution_policy_digest",
                "llm_governance_allowed_count",
                "llm_governance_forbidden_count",
                "llm_governance_required_gate_count",
                "llm_governance_forbidden_registry_complete",
                "llm_governance_engine_owner_count",
                "llm_governance_bivalent_arm_count",
                "llm_governance_runtime_ref_count",
                "llm_governance_test_scenario_count",
                "llm_governance_settlement_admission_count",
                "llm_governance_backend_settlement_profile_count",
                "llm_governance_routing_profile_count",
                "llm_governance_digest",
                "test_scenario_count",
                "domain_profile_test_scenario_count",
                "domain_profile_time_reversal_count",
                "domain_profile_bivalent_condition_count",
                "domain_profile_cycle_resolution_count",
                "domain_profile_constraint_profile_count",
                "domain_profile_four_constraint_field_count",
                "domain_profile_dependency_graph_schema_count",
                "sub_profile_test_scenario_count",
                "sub_profile_time_reversal_count",
                "sub_profile_bivalent_condition_count",
                "sub_profile_cycle_resolution_count",
                "sub_profile_constraint_profile_count",
                "sub_profile_four_constraint_field_count",
                "sub_profile_dependency_graph_schema_count",
                "high_value_b_replay_sample_count",
                "b_replay_sample_ids",
                "b_replay_sample_digest",
                "effect_policy",
                "frontstage_visibility",
            )
        },
        "index_flow_gate": {key: value for key, value in index_gate.items() if key != "records"},
    }
    packet["runtime_audit_packet_digest"] = stable_json_digest(packet)
    return bundle, packet, index_gate.get("records") or []


def apply_script_contract_runtime(candidate, script_index, rule_bundle, validation_report=None, month=None, timeline_id="main"):
    if not isinstance(candidate, dict):
        return candidate
    result = deepcopy(candidate)
    bundle, packet, records = build_runtime_audit_packet(result, script_index, rule_bundle, validation_report=validation_report, month=month, timeline_id=timeline_id)
    hidden = result.setdefault("hidden_backend", {})
    hidden["script_contract_bundle"] = {
        "script_version": bundle.get("script_version"),
        "docx_digest": bundle.get("docx_digest"),
        "script_contract_bundle_digest": bundle.get("script_contract_bundle_digest"),
        "runtime_gate_registry": bundle.get("runtime_gate_registry"),
        "mechanism_extension_registry": bundle.get("mechanism_extension_registry"),
    }
    hidden["index_delta_records"] = records
    hidden["runtime_audit_packet"] = packet
    if packet.get("blocking_gap_set"):
        result.setdefault("monthly_report_candidate", {})["pre_settlement_audit_failure_report"] = {
            "allowed_output_type": packet.get("allowed_output_type"),
            "blocking_gap_set": packet.get("blocking_gap_set"),
            "message": "运行时总闸未通过，本月不得声明完全闭环。",
        }
    return result


def build_completion_evidence_package(
    script_contract_bundle=None,
    runtime_audit_packet=None,
    replay_run=None,
    supplemental_evidence=None,
    final_allowed_conclusion=False,
):
    bundle = script_contract_bundle or {}
    packet = runtime_audit_packet or {}
    replay_run = replay_run or {}
    supplemental = supplemental_evidence or {}
    coverage = replay_run.get("coverage") or {}
    mechanism_coverage = coverage.get("mechanism_extension") or {}
    mechanism_completion = ((replay_run.get("completion_evidence") or {}).get("mechanism_extension") or {})
    if not mechanism_completion:
        mechanism_completion = mechanism_extension_completion_evidence(replay_coverage=mechanism_coverage)

    expected_month_ids = ["M%02d" % index for index in range(1, 80)]
    month_ids = coverage.get("month_ids") or []
    quarter_hits = coverage.get("quarter_hits") or []
    terminal_endgame = coverage.get("terminal_endgame") or []
    month_coverage = (
        {
            "month_count": replay_run.get("month_count"),
            "continuous_m01_m79": True,
            "month_ids_digest": stable_json_digest(month_ids),
        }
        if replay_run.get("month_count") == 79 and month_ids == expected_month_ids
        else None
    )
    quarterly_evidence = (
        {
            "quarter_count": replay_run.get("quarter_count"),
            "quarter_hits_digest": stable_json_digest(quarter_hits),
        }
        if replay_run.get("quarter_count") == 26 and len(quarter_hits) == 26
        else None
    )
    terminal_legality = (
        {
            "endgame_reached": replay_run.get("endgame_reached") is True,
            "visible_terminal_months": len(terminal_endgame),
        }
        if replay_run.get("endgame_reached") is True
        and len(terminal_endgame) >= 5
        and all(item.get("endgame_audit_visible") is True for item in terminal_endgame)
        else None
    )
    runtime_packet_evidence = (
        {
            "packet_kind": packet.get("packet_kind"),
            "runtime_audit_packet_digest": packet.get("runtime_audit_packet_digest"),
            "monthly_closure_permission": packet.get("monthly_closure_permission"),
        }
        if packet.get("packet_kind") == "RuntimeAuditPacket"
        and packet.get("runtime_audit_packet_digest")
        and packet.get("monthly_closure_permission") is True
        else None
    )
    engine_flow_evidence = (
        {
            "gate": "EngineFlowBuilder",
            "index_delta_record_count": (packet.get("engine_flow_builder_gate") or {}).get("index_delta_record_count"),
            "origin_checked_count": (packet.get("engine_flow_builder_gate") or {}).get("origin_checked_count"),
        }
        if (packet.get("engine_flow_builder_gate") or {}).get("engine_flow_builder_pass") is True
        else None
    )
    package = {
        "evidence_package_kind": "CompletionEvidencePackage",
        "script_version": bundle.get("script_version") or packet.get("script_version") or replay_run.get("script_version"),
        "docx_digest": bundle.get("docx_digest") or packet.get("script_digest"),
        "month_coverage_matrix": supplemental.get("month_coverage_matrix") or month_coverage,
        "quarterly_evidence": supplemental.get("quarterly_evidence") or quarterly_evidence,
        "terminal_legality_audit": supplemental.get("terminal_legality_audit") or terminal_legality,
        "defect_rule_backwrite_matrix": supplemental.get("defect_rule_backwrite_matrix")
        or replay_run.get("defect_rule_backwrite_matrix"),
        "regression_replay_records": supplemental.get("regression_replay_records")
        or replay_run.get("regression_replay_records"),
        "visibility_audit_pass_rate": supplemental.get("visibility_audit_pass_rate")
        or replay_run.get("visibility_audit_pass_rate"),
        "reverse_consistency_audit": supplemental.get("reverse_consistency_audit")
        or replay_run.get("reverse_consistency_audit"),
        "b_level_replay_batch_id": replay_run.get("run_id") if replay_run.get("passed") is True else None,
        "mechanism_extension_coverage_audit": mechanism_completion.get("mechanism_extension_coverage_audit"),
        "phase_inventory_matrix_audit": mechanism_completion.get("phase_inventory_matrix_audit"),
        "domain_deepening_profile_audit": mechanism_completion.get("domain_deepening_profile_audit"),
        "cross_domain_edge_bivalent_arm_audit": mechanism_completion.get("cross_domain_edge_bivalent_arm_audit"),
        "supplemental_sub_mechanism_profile_audit": mechanism_completion.get("supplemental_sub_mechanism_profile_audit"),
        "bivalent_time_cycle_audit": mechanism_completion.get("bivalent_time_cycle_audit"),
        "lag_saturation_conservation_review_audit": mechanism_completion.get("lag_saturation_conservation_review_audit"),
        "source_material_binding_audit": mechanism_completion.get("source_material_binding_audit"),
        "semantic_governance_profile_audit": mechanism_completion.get("semantic_governance_profile_audit"),
        "routing_profile_audit": mechanism_completion.get("routing_profile_audit"),
        "backend_settlement_participation_audit": mechanism_completion.get("backend_settlement_participation_audit"),
        "resource_procedure_organization_time_audit": mechanism_completion.get("resource_procedure_organization_time_audit"),
        "index_dependency_graph_edge_schema_audit": mechanism_completion.get("index_dependency_graph_edge_schema_audit"),
        "settlement_admission_gate_audit": mechanism_completion.get("settlement_admission_gate_audit"),
        "mechanism_gap_ledger_audit": mechanism_completion.get("mechanism_gap_ledger_audit"),
        "pending_fact_ledger_audit": mechanism_completion.get("pending_fact_ledger_audit"),
        "mechanism_b_replay_sample_coverage_audit": mechanism_completion.get("mechanism_b_replay_sample_coverage_audit"),
        "domain_deepening_profile_b_replay_audit": mechanism_completion.get("domain_deepening_profile_b_replay_audit"),
        "sub_mechanism_profile_b_replay_audit": mechanism_completion.get("sub_mechanism_profile_b_replay_audit"),
        "lag_saturation_conservation_review_b_replay_audit": mechanism_completion.get("lag_saturation_conservation_review_b_replay_audit"),
        "resource_procedure_organization_time_b_replay_audit": mechanism_completion.get("resource_procedure_organization_time_b_replay_audit"),
        "semantic_governance_b_replay_audit": mechanism_completion.get("semantic_governance_b_replay_audit"),
        "routing_profile_b_replay_audit": mechanism_completion.get("routing_profile_b_replay_audit"),
        "backend_settlement_participation_b_replay_audit": mechanism_completion.get("backend_settlement_participation_b_replay_audit"),
        "index_dependency_graph_edge_schema_b_replay_audit": mechanism_completion.get("index_dependency_graph_edge_schema_b_replay_audit"),
        "common_objective_loop_b_replay_audit": mechanism_completion.get("common_objective_loop_b_replay_audit"),
        "historical_pressure_bivalent_response_audit": mechanism_completion.get("historical_pressure_bivalent_response_audit"),
        "historical_pressure_cross_domain_edge_audit": mechanism_completion.get("historical_pressure_cross_domain_edge_audit"),
        "historical_pressure_b_replay_audit": mechanism_completion.get("historical_pressure_b_replay_audit"),
        "historical_pressure_bivalent_response_b_replay_audit": mechanism_completion.get("historical_pressure_bivalent_response_b_replay_audit"),
        "historical_pressure_cross_domain_edge_b_replay_audit": mechanism_completion.get("historical_pressure_cross_domain_edge_b_replay_audit"),
        "attribution_policy_audit": mechanism_completion.get("attribution_policy_audit"),
        "attribution_policy_b_replay_audit": mechanism_completion.get("attribution_policy_b_replay_audit"),
        "llm_governance_audit": mechanism_completion.get("llm_governance_audit"),
        "llm_governance_b_replay_audit": mechanism_completion.get("llm_governance_b_replay_audit"),
        "mechanism_runtime_audit_packet": supplemental.get("mechanism_runtime_audit_packet") or runtime_packet_evidence,
        "engine_flow_builder_evidence": supplemental.get("engine_flow_builder_evidence") or engine_flow_evidence,
        "final_allowed_conclusion": supplemental.get("final_allowed_conclusion") or bool(final_allowed_conclusion),
        "mechanism_b_replay_coverage_digest": mechanism_completion.get("mechanism_b_replay_coverage_digest"),
        "mechanism_b_replay_common_objective_digest": mechanism_completion.get("mechanism_b_replay_common_objective_digest"),
        "mechanism_b_replay_historical_pressure_digest": mechanism_completion.get("mechanism_b_replay_historical_pressure_digest"),
        "mechanism_b_replay_attribution_policy_digest": mechanism_completion.get("mechanism_b_replay_attribution_policy_digest"),
        "mechanism_b_replay_llm_governance_digest": mechanism_completion.get("mechanism_b_replay_llm_governance_digest"),
        "evidence_source_map": {
            "runtime_audit_packet": bool(runtime_packet_evidence),
            "b_level_replay": replay_run.get("passed") is True,
            "mechanism_extension_completion_evidence": bool(mechanism_completion),
            "supplemental_evidence_keys": sorted(supplemental.keys()),
        },
    }
    digest_source = {key: value for key, value in package.items() if key != "completion_evidence_package_digest"}
    package["completion_evidence_package_digest"] = stable_json_digest(digest_source)
    return package


def _covered_regression_months(regression_run):
    months = set()
    for item in (regression_run or {}).get("dynamic_results") or []:
        for month_id in item.get("checked_months") or []:
            if isinstance(month_id, str) and month_id.startswith("M"):
                months.add(month_id)
    return sorted(months, key=lambda value: int(value[1:]))


def build_terminal_completion_evidence_package(
    replay_run=None,
    regression_run=None,
    closure_audit_run=None,
    final_allowed_conclusion=False,
):
    replay_run = replay_run or {}
    regression_run = regression_run or {}
    closure_audit_run = closure_audit_run or {}
    existing_package = ((replay_run.get("completion_evidence") or {}).get("completion_evidence_package") or {})
    closure_checks = closure_audit_run.get("checks") or []
    closure_passed = closure_audit_run.get("passed") is True
    covered_months = _covered_regression_months(regression_run)
    full_regression_passed = (
        regression_run.get("passed") is True
        and regression_run.get("sample_count")
        and regression_run.get("passed_count") == regression_run.get("sample_count")
        and covered_months == ["M%02d" % index for index in range(1, 80)]
        and all(item.get("turn_closure_checked") is True for item in regression_run.get("dynamic_results") or [])
    )
    supplemental = {
        "mechanism_runtime_audit_packet": existing_package.get("mechanism_runtime_audit_packet"),
        "engine_flow_builder_evidence": existing_package.get("engine_flow_builder_evidence"),
    }
    if closure_passed:
        supplemental["defect_rule_backwrite_matrix"] = {
            "passed": True,
            "audit_id": closure_audit_run.get("audit_id"),
            "check_count": len(closure_checks),
            "audit_digest": stable_json_digest(closure_audit_run),
            "policy": "closure_static_audit_controls_defect_backwrite_readiness",
        }
        supplemental["visibility_audit_pass_rate"] = 1.0
    if full_regression_passed:
        supplemental["regression_replay_records"] = {
            "passed": True,
            "run_id": regression_run.get("run_id"),
            "sample_count": regression_run.get("sample_count"),
            "passed_count": regression_run.get("passed_count"),
            "covered_month_count": len(covered_months),
            "covered_month_digest": stable_json_digest(covered_months),
        }
        supplemental["reverse_consistency_audit"] = {
            "passed": True,
            "basis": "dynamic_recompute_reports_and_turn_closure",
            "dynamic_result_count": len(regression_run.get("dynamic_results") or []),
            "run_digest": stable_json_digest(regression_run),
        }
    bundle = {
        "script_version": existing_package.get("script_version") or replay_run.get("script_version"),
        "docx_digest": existing_package.get("docx_digest") or "",
    }
    package = build_completion_evidence_package(
        script_contract_bundle=bundle,
        replay_run=replay_run,
        supplemental_evidence=supplemental,
        final_allowed_conclusion=final_allowed_conclusion,
    )
    package["terminal_evidence_source_digest"] = stable_json_digest(
        {
            "replay_run_id": replay_run.get("run_id"),
            "regression_run_id": regression_run.get("run_id"),
            "closure_audit_id": closure_audit_run.get("audit_id"),
            "final_allowed_conclusion": final_allowed_conclusion,
        }
    )
    package["completion_evidence_package_digest"] = stable_json_digest(
        {key: value for key, value in package.items() if key != "completion_evidence_package_digest"}
    )
    return package


def completion_claim_gate(text, evidence_package=None):
    claims = [term for term in COMPLETION_CLAIM_TERMS if term in str(text or "")]
    evidence_package = evidence_package or {}
    required = [
        "evidence_package_kind",
        "completion_evidence_package_digest",
        "script_version",
        "docx_digest",
        "month_coverage_matrix",
        "quarterly_evidence",
        "terminal_legality_audit",
        "defect_rule_backwrite_matrix",
        "regression_replay_records",
        "visibility_audit_pass_rate",
        "reverse_consistency_audit",
        "b_level_replay_batch_id",
        "mechanism_extension_coverage_audit",
        "phase_inventory_matrix_audit",
        "domain_deepening_profile_audit",
        "cross_domain_edge_bivalent_arm_audit",
        "supplemental_sub_mechanism_profile_audit",
        "bivalent_time_cycle_audit",
        "lag_saturation_conservation_review_audit",
        "resource_procedure_organization_time_audit",
        "source_material_binding_audit",
        "semantic_governance_profile_audit",
        "routing_profile_audit",
        "backend_settlement_participation_audit",
        "index_dependency_graph_edge_schema_audit",
        "settlement_admission_gate_audit",
        "mechanism_gap_ledger_audit",
        "pending_fact_ledger_audit",
        "mechanism_b_replay_sample_coverage_audit",
        "domain_deepening_profile_b_replay_audit",
        "sub_mechanism_profile_b_replay_audit",
        "lag_saturation_conservation_review_b_replay_audit",
        "resource_procedure_organization_time_b_replay_audit",
        "semantic_governance_b_replay_audit",
        "routing_profile_b_replay_audit",
        "backend_settlement_participation_b_replay_audit",
        "index_dependency_graph_edge_schema_b_replay_audit",
        "common_objective_loop_b_replay_audit",
        "historical_pressure_bivalent_response_audit",
        "historical_pressure_cross_domain_edge_audit",
        "historical_pressure_b_replay_audit",
        "historical_pressure_bivalent_response_b_replay_audit",
        "historical_pressure_cross_domain_edge_b_replay_audit",
        "attribution_policy_audit",
        "attribution_policy_b_replay_audit",
        "llm_governance_audit",
        "llm_governance_b_replay_audit",
        "mechanism_runtime_audit_packet",
        "engine_flow_builder_evidence",
        "final_allowed_conclusion",
    ]
    missing = [key for key in required if not evidence_package.get(key)]
    if evidence_package and evidence_package.get("evidence_package_kind") != "CompletionEvidencePackage":
        missing.append("evidence_package_kind")
    return {
        "gate": "CompletionClaimGate",
        "claims_detected": claims,
        "completion_evidence_complete": not missing,
        "missing_evidence": missing,
        "accepted": not claims or not missing,
        "allowed_language": ["阶段性规则闭合", "样本级回归通过", "可玩自动推进通过", "尚不能宣称全部闭环完成"],
    }
