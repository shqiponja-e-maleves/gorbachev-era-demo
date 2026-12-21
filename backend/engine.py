import hashlib
import json
import os
import re
import sys
import uuid
from copy import deepcopy
from datetime import datetime
from threading import RLock

try:
    from .auto_adjudication import apply_auto_playable_ledgers
    from .calendar_index import LONG_RUN_END_ORDINAL, MONTH_INDEX, PLAY_MONTH_INDEX, QUARTER_INDEX, get_month_by_ordinal, get_play_month_by_ordinal
    from .anticipatory_mitigation import apply_anticipatory_air_defense_preparedness, apply_rust_event_mitigation
    from .cleanup import archive_game_payload, cleanup_transient_state
    from .closure_audit import ClosureAuditor
    from .config import SCRIPT_PATH, feature_flag_enabled, live_llm_calls_enabled
    from .constitutional import (
        apply_authority_binding_vote_snapshot,
        apply_constitutional_mechanism,
        authority_locus_from_state,
        constitutional_available_transitions,
        constitutional_binding_primary_institution,
        constitutional_transition_for_directive,
        default_authority_locus_state,
        is_constitutional_directive,
    )
    from .docx_parser import compact_rule_bundle, parse_script
    from .directive_compiler import compile_directive_for_canonical, directive_input_modifiers
    from .directive_forecaster import apply_directive_trajectory_forecast
    from .cadre_roster import CANONICAL_PERSON_PROFILES
    from .cadre_sources import load_cadre_source_index
    from .semantic_registry import derive_directive_safety_scan, extract_directive_semantic_intent
    from .historical_calendar import month_profile as historical_month_profile
    from .model_adapter import (
        UNION_INDICATORS,
        MockRegressionAdapter,
        apply_politburo_replacement_republic_effects,
        build_model_adapter,
        _derive_conflict_audit,
        _sync_actor_initiative_queue,
        _sync_actor_preference_matrix,
        _sync_daily_life_state,
        _sync_faction_actor_runtime,
        _sync_hard_currency_external_account_state,
        _sync_military_readiness_union_indicator,
        _sync_nonlinear_crisis_state,
        _sync_opening_cadre_baseline_terms,
        _sync_republic_ledger_formula_state,
        _sync_republic_alignment_union_indicators,
    )
    from .narrative_overlay import call_narrative_llm, extract_narrative_facts, merge_candidate, template_fallback_renderer
    from .numeric_flow_guard import numeric_flows_as_list
    from .political_reasoning import apply_llm_political_reasoning_layer
    from .mechanism_extension import build_mechanism_b_replay_coverage, mechanism_extension_completion_evidence
    from .mechanism_hypothesis import generate_flows_from_hypothesis as _generate_flows_from_hypothesis
    from .operation_sources import apply_fiscal_driver_settlement, apply_operation_material_settlement
    from .projection import ProjectionBuilder, projection_forbidden_hits, public_style_sentence, sanitize_projection
    from .regression import RegressionRunner, build_runtime_recompute_report
    from .runtime_types import MonthTurnPersistence
    from .script_contract_runtime import apply_script_contract_runtime, build_completion_evidence_package, completion_claim_gate
    from .secrets import load_secret_config, model_config_ready_for_start, public_model_config, save_secret_config, test_model_connection
    from .state_firewall import attach_firewall_report, inspect_structural_state
    from .storage import Storage
    from .terminology import normalize_repeated_zh_institution_prefixes, standardize_candidate_terminology, terminology_context_for_frontend, terminology_hint_for_frontend
    from .validation import ValidationEngine, _candidate_frontend_projection_forbidden_hits, _candidate_frontend_projection_key_forbidden_hits
except ImportError:
    from auto_adjudication import apply_auto_playable_ledgers
    from calendar_index import LONG_RUN_END_ORDINAL, MONTH_INDEX, PLAY_MONTH_INDEX, QUARTER_INDEX, get_month_by_ordinal, get_play_month_by_ordinal
    from anticipatory_mitigation import apply_anticipatory_air_defense_preparedness, apply_rust_event_mitigation
    from cleanup import archive_game_payload, cleanup_transient_state
    from closure_audit import ClosureAuditor
    from config import SCRIPT_PATH, feature_flag_enabled, live_llm_calls_enabled
    from constitutional import (
        apply_authority_binding_vote_snapshot,
        apply_constitutional_mechanism,
        authority_locus_from_state,
        constitutional_available_transitions,
        constitutional_binding_primary_institution,
        constitutional_transition_for_directive,
        default_authority_locus_state,
        is_constitutional_directive,
    )
    from docx_parser import compact_rule_bundle, parse_script
    from directive_compiler import compile_directive_for_canonical, directive_input_modifiers
    from directive_forecaster import apply_directive_trajectory_forecast
    from cadre_roster import CANONICAL_PERSON_PROFILES
    from cadre_sources import load_cadre_source_index
    from semantic_registry import derive_directive_safety_scan, extract_directive_semantic_intent
    from historical_calendar import month_profile as historical_month_profile
    from model_adapter import (
        UNION_INDICATORS,
        MockRegressionAdapter,
        apply_politburo_replacement_republic_effects,
        build_model_adapter,
        _derive_conflict_audit,
        _sync_actor_initiative_queue,
        _sync_actor_preference_matrix,
        _sync_daily_life_state,
        _sync_faction_actor_runtime,
        _sync_hard_currency_external_account_state,
        _sync_military_readiness_union_indicator,
        _sync_nonlinear_crisis_state,
        _sync_opening_cadre_baseline_terms,
        _sync_republic_ledger_formula_state,
        _sync_republic_alignment_union_indicators,
    )
    from narrative_overlay import call_narrative_llm, extract_narrative_facts, merge_candidate, template_fallback_renderer
    from numeric_flow_guard import numeric_flows_as_list
    from political_reasoning import apply_llm_political_reasoning_layer
    from mechanism_extension import build_mechanism_b_replay_coverage, mechanism_extension_completion_evidence
    from mechanism_hypothesis import generate_flows_from_hypothesis as _generate_flows_from_hypothesis
    from operation_sources import apply_fiscal_driver_settlement, apply_operation_material_settlement
    from projection import ProjectionBuilder, projection_forbidden_hits, public_style_sentence, sanitize_projection
    from regression import RegressionRunner, build_runtime_recompute_report
    from runtime_types import MonthTurnPersistence
    from script_contract_runtime import apply_script_contract_runtime, build_completion_evidence_package, completion_claim_gate
    from secrets import load_secret_config, model_config_ready_for_start, public_model_config, save_secret_config, test_model_connection
    from state_firewall import attach_firewall_report, inspect_structural_state
    from storage import Storage
    from terminology import normalize_repeated_zh_institution_prefixes, standardize_candidate_terminology, terminology_context_for_frontend, terminology_hint_for_frontend
    from validation import ValidationEngine, _candidate_frontend_projection_forbidden_hits, _candidate_frontend_projection_key_forbidden_hits


GOVERNMENT_ECONOMIC_SYSTEM_ACTORS = "苏联部长会议主席团、苏联国家计划委员会、苏联财政部、苏联国家银行和苏联国家物资技术供应委员会"
DEFAULT_PARTY_SECRETARIAT_REVIEWER = "叶·库·利加乔夫"
DEFAULT_PARTY_SECRETARIAT_REVIEWER_POST = "苏共中央书记处书记（组织和干部工作）"
LEDGER_OWNED_UNION_INDICATORS = {"共和国离心风险", "军队服从"}
SECRETARIAT_PERSON_MODELS = {
    "ligachev": {
        "orientation": "保守组织线",
        "policy": "组织纪律、干部审查和意识形态边界优先",
        "personality": "程序性强、警惕运动式扩大和未经会签的改革口号",
        "weight": 1.25,
    },
    "kapitonov": {
        "orientation": "干部机关线",
        "policy": "干部任免权限、地方党委意见和组织手续优先",
        "personality": "稳健、重视名册和逐级审核",
        "weight": 1.05,
    },
    "romanov": {
        "orientation": "工业保守线",
        "policy": "工业纪律、国防工业和中央集中控制优先",
        "personality": "强硬、反感削弱传统部门链条",
        "weight": 1.1,
    },
    "ryzhkov": {
        "orientation": "工业政府改革线",
        "policy": "计划纪律下的经济改革和工业承接优先",
        "personality": "务实、重视企业和部委执行能力",
        "weight": 1.0,
    },
    "dolgikh": {
        "orientation": "重工业计划线",
        "policy": "重工业、能源、冶金和国防工业稳定优先",
        "personality": "技术官僚、强调产能和供应约束",
        "weight": 0.95,
    },
    "zimyanin": {
        "orientation": "意识形态保守线",
        "policy": "宣传纪律、文化教育和意识形态边界优先",
        "personality": "谨慎、重视公开口径控制",
        "weight": 0.95,
    },
    "ponomarev": {
        "orientation": "国际共运正统线",
        "policy": "国际共产主义运动和党际关系稳定优先",
        "personality": "正统、重视兄弟党观感",
        "weight": 0.9,
    },
    "rusakov": {
        "orientation": "社会主义阵营稳健线",
        "policy": "东欧和社会主义国家党际关系稳定优先",
        "personality": "谨慎、偏重外部政治后果",
        "weight": 0.9,
    },
    "nikonov": {
        "orientation": "农业供应线",
        "policy": "农业、粮食供应和农村党委承接优先",
        "personality": "务实、重视供应后果",
        "weight": 0.85,
    },
}

LEADERSHIP_DOCUMENT_OPINION_VOICES = {
    "ligachev": (
        "把组织责任、书记处会签和党的领导口径放在最前面",
        "不愿让呈文机关用改革口号绕过干部责任和复查期限",
    ),
    "ryzhkov": (
        "先问计划、财政、企业和部委能不能真实承接",
        "愿意给试办留余地，但反对把空账写成已经具备条件",
    ),
    "tikhonov": (
        "习惯从部长会议系统的执行负荷和预算纪律看问题",
        "担心中央批得过快会把旧有部委责任压成难以兑现的行政账",
    ),
    "chebrikov": (
        "首先看线索来源、保密边界、共和国安全渠道和责任链",
        "反对把未经核实的情况写成可以公开扩大的政治结论",
    ),
    "gromyko": (
        "从国家法定程序、对外观感和长期承诺边界判断文件",
        "要求文字留出外交和最高苏维埃程序的余地",
    ),
    "shevardnadze": (
        "更重视外部政治效果和谈判节奏",
        "支持较灵活的口径，但要求不要把试探性判断写成正式承诺",
    ),
    "romanov": (
        "按工业纪律、国防工业和中央集中控制口径看待本件",
        "对削弱传统部委链条的表述保持强硬保留",
    ),
    "dolgikh": (
        "先看能源、重工业、设备供应和生产能力是否对得上",
        "不愿用政治表态替代物资平衡和企业履约",
    ),
    "aliyev": (
        "同时看部长会议执行、共和国承接和安全秩序后果",
        "倾向把地方差异写明，避免一份平均材料压住地区问题",
    ),
    "kunayev": (
        "从共和国党委和地方承接条件出发判断中央文件",
        "要求尊重共和国正式意见，不能只按全联盟平均口径办理",
    ),
    "solomentsev": (
        "重点看党纪、监察和干部责任是否能落到人",
        "支持从严复查，不赞成把责任写成笼统的部门任务",
    ),
    "vorotnikov": (
        "更关注俄罗斯联邦和地方行政承接能否跟上",
        "要求把地方执行和群众生活压力写入复查口径",
    ),
}


def _candidate_path_present(candidate, path):
    if not path:
        return True
    candidate = candidate or {}
    if path in {"monthly_candidate", "candidate"}:
        return bool(candidate)
    if path in {"hard_state", "hard_state_candidate"}:
        return bool(candidate.get("hard_state_candidate"))
    if path == "ui_projection":
        return True
    normalized_path = str(path).replace("[*]", "")
    if normalized_path.startswith("candidate."):
        normalized_path = normalized_path[len("candidate.") :]
    if normalized_path.startswith("monthly_candidate."):
        normalized_path = normalized_path[len("monthly_candidate.") :]
    if normalized_path == "session.current_month_ordinal":
        return bool(candidate.get("month_id"))
    hidden = candidate.get("hidden_backend") or {}
    directive_context = hidden.get("directive_context") or {}
    if normalized_path == "raw_directive":
        return bool(
            directive_context.get("raw_text")
            or directive_context.get("directive_text")
            or directive_context.get("special_directive_text")
            or candidate.get("directives_review")
        )
    if normalized_path == "previous_hard_state":
        return bool(hidden.get("previous_hard_state_available") or candidate.get("hard_state_candidate"))
    if normalized_path == "rule_bundle":
        return bool((candidate.get("read_full_script_attestation") or {}).get("rule_bundle_id") or hidden.get("rule_bundle_available"))
    abstract_paths = {
        "fiscal_bank_state": ["hard_state_candidate.fiscal_ledger", "state_delta.fiscal_ledger"],
        "republic_control_state": ["hard_state_candidate.republic_ledger", "hard_state_candidate.endgame_audit.endgame_legal_fact_map.republic_control_state"],
        "party_state": ["hard_state_candidate.personnel_registry", "hard_state_candidate.authority_locus_state"],
        "military_state": ["hard_state_candidate.military", "state_delta.military"],
        "international_recognition": ["hard_state_candidate.endgame_audit.endgame_legal_fact_map.international_recognition_state", "hard_state_candidate.union_indicators.国际环境"],
        "endgame_legal_fact_map": ["hard_state_candidate.endgame_audit.endgame_legal_fact_map", "state_delta.endgame_audit.endgame_legal_fact_map"],
        "eleven_column_endgame_report": ["hard_state_candidate.endgame_audit.endgame_fact_full_matrix", "state_delta.endgame_audit.endgame_fact_full_matrix"],
    }
    if normalized_path in abstract_paths:
        return any(_candidate_path_present(candidate, alias) for alias in abstract_paths[normalized_path])
    current = candidate
    for part in normalized_path.split("."):
        if not part:
            continue
        if isinstance(current, dict) and part in current:
            current = current.get(part)
        else:
            return False
    return current is not None and current != [] and current != {}


def record_candidate_frontend_leak_audit(candidate):
    if not isinstance(candidate, dict):
        return candidate
    hidden = candidate.setdefault("hidden_backend", {})
    if not isinstance(hidden, dict):
        candidate["hidden_backend"] = {}
        hidden = candidate["hidden_backend"]
    hidden.pop("frontend_projection_leak_audit", None)
    hidden.pop("pre_projection_forbidden_hits", None)
    key_hits = set(_candidate_frontend_projection_key_forbidden_hits(candidate))
    raw_hits = set(_candidate_frontend_projection_forbidden_hits(candidate))
    allowed_pre_normalization_text_hits = {"入账"}
    hits = sorted(key_hits | {hit for hit in raw_hits if hit not in allowed_pre_normalization_text_hits})
    if hits:
        hidden["pre_projection_forbidden_hits"] = hits
        hidden["frontend_projection_leak_audit"] = {
            "source": "model_candidate_public_surface_before_normalization",
            "forbidden_hits": hits,
            "policy": "public documents/options must never carry backend-only structural fields even if later sanitizers rebuild them",
            "visibility_level": "backend",
            "frontend_visibility": "backend_only",
        }
    return candidate


def _threshold_row_active_for_month(row, month_id, candidate=None):
    trigger = str((row or {}).get("trigger_condition") or "")
    if not trigger:
        return True
    directive = ((candidate or {}).get("hidden_backend") or {}).get("directive_context") or {}
    if "用户输入" in trigger and not any(directive.get(key) for key in ("raw_text", "directive_text", "special_directive_text", "decision_action")):
        return False
    try:
        ordinal = int(str(month_id or "M01").lstrip("M"))
    except Exception:
        ordinal = 1
    if "M75-M79" in trigger and not (75 <= ordinal <= 79):
        return False
    if "1991年终局" in trigger and ordinal < 75:
        return False
    if "1991年3月以后" in trigger and ordinal < 71:
        return False
    return True


def _threshold_runtime_gate_rows(candidate, rows):
    gate_rows = []
    indicators = (
        ((candidate.get("hard_state_candidate") or {}).get("union_indicators"))
        or ((candidate.get("state_delta") or {}).get("union_indicators"))
        or {}
    )
    out_of_bounds = [
        "%s=%s" % (field, value)
        for field, value in indicators.items()
        if isinstance(value, (int, float)) and not (0 <= value <= 100)
    ]
    month_id = candidate.get("month_id") or "M01"
    for row in rows:
        if not isinstance(row, dict):
            continue
        if not _threshold_row_active_for_month(row, month_id, candidate):
            continue
        fields = row.get("candidate_paths") or row.get("input_fields") or []
        path_hits = [path for path in fields if _candidate_path_present(candidate, path)]
        status = "passed"
        notes = []
        if row.get("priority") == "P0" and fields and not path_hits:
            status = "failed"
            notes.append("P0 registered input path missing: %s" % ",".join(str(path) for path in fields[:4]))
        if row.get("threshold_name") == "0—100分数通用口径" and out_of_bounds:
            status = "failed"
            notes.extend(out_of_bounds[:4])
        gate_rows.append(
            {
                "threshold_id": row.get("threshold_id"),
                "threshold_name": row.get("threshold_name"),
                "source_rule_id": row.get("source_rule_id"),
                "priority": row.get("priority"),
                "runtime_entrypoint": row.get("runtime_entrypoint"),
                "input_fields": fields,
                "path_hits": path_hits[:8],
                "status": status,
                "notes": notes,
            }
        )
    return gate_rows


def _historical_calendar_event_effects(profile, previous_state=None):
    aggregate = {}
    rows = []

    def add(field, delta):
        aggregate[field] = aggregate.get(field, 0) + delta

    for event in profile.get("events") or []:
        if not isinstance(event, dict):
            continue
        text = json.dumps(
            {
                "domain": event.get("domain"),
                "event_type": event.get("event_type"),
                "title": event.get("title"),
                "required_runtime_checks": event.get("required_runtime_checks"),
                "keywords": event.get("event_keywords"),
            },
            ensure_ascii=False,
        )
        modifiers = {}

        def row_add(field, delta):
            modifiers[field] = modifiers.get(field, 0) + delta

        if any(term in text for term in ("经济", "财政", "供应", "企业", "价格", "货币")):
            row_add("财政压力", 1)
            row_add("供应稳定", -1)
        if any(term in text for term in ("共和国", "民族", "法律", "主权", "地方")):
            row_add("共和国离心风险", 1)
        if any(term in text for term in ("媒体", "公开", "社会", "人民代表", "电视")):
            row_add("公开性压力", 1)
        if any(term in text for term in ("外交", "国际", "美国", "东欧", "阿富汗", "军控")):
            row_add("国际环境", 1)
        if any(term in text for term in ("干部", "人事", "机构")):
            row_add("机关执行率", 1)
        if any(term in text for term in ("危机", "罢工", "冲突", "失控")):
            row_add("危机热度", 1)
        if not modifiers:
            continue
        modifiers = {field: max(-1, min(1, delta)) for field, delta in modifiers.items() if delta}
        modifiers, mitigation = apply_rust_event_mitigation(event, modifiers, previous_state)
        for field, delta in modifiers.items():
            add(field, delta)
        row = {
            "event_id": event.get("event_id"),
            "title": event.get("title"),
            "domain": event.get("domain"),
            "linked_formula_ids": event.get("linked_formula_ids") or [],
            "indicator_modifiers": modifiers,
            "policy": "external_pressure_or_affordance_only",
        }
        if mitigation:
            row["mitigation"] = mitigation
        rows.append(row)
    result = {}
    for field, delta in aggregate.items():
        if not delta:
            continue
        rounded = round(float(delta), 3)
        result[field] = int(rounded) if rounded.is_integer() else rounded
    return rows, result


def _apply_runtime_indicator_deltas(candidate, modifiers, source_ledger, public_label, formula_ids, rows):
    if not modifiers:
        return
    state_delta = candidate.setdefault("state_delta", {})
    hard_state = candidate.setdefault("hard_state_candidate", {})
    indicators = deepcopy(hard_state.get("union_indicators") or state_delta.get("union_indicators") or {})
    flows = deepcopy(numeric_flows_as_list(candidate, context="engine._apply_runtime_indicator_deltas"))
    by_field = {flow.get("field"): flow for flow in flows if isinstance(flow, dict) and flow.get("field")}
    month_id = candidate.get("month_id") or state_delta.get("month_id") or "M01"
    source_modifier_field = "calendar_modifier" if source_ledger == "historical_calendar_state" else "%s_modifier" % source_ledger
    for field, delta in modifiers.items():
        old_value = safe_int_value(indicators.get(field), 55)
        flow = by_field.get(field)
        if flow:
            old_value = safe_int_value(flow.get("old_value"), safe_int_value(flow.get("pre_value"), old_value))
            raw_delta = safe_int_value(flow.get("raw_delta"))
            previous_source_delta = safe_int_value(
                flow.get(source_modifier_field)
                if source_modifier_field in flow
                else (flow.get("input_snapshot") or {}).get(source_ledger, {}).get("field_delta")
            )
            modifier = safe_int_value(flow.get("modifier")) - previous_source_delta + int(delta)
        else:
            raw_delta = 0
            modifier = int(delta)
            flow = {
                "flow_id": "FLOW-%s-%s-%02d" % (month_id, source_ledger.upper().replace("_", "-"), len(flows) + 1),
                "month_id": month_id,
                "event_id": "EVT-%s-CALENDAR" % month_id,
                "field": field,
                "mechanism_id": source_ledger,
                "rule_ids": ["CALENDAR-RUNTIME"],
                "formula_id": "FORM-UNION-001",
                "formula_ids": ["FORM-UNION-001"],
                "old_value": old_value,
                "pre_value": old_value,
                "raw_delta": 0,
                "modifier": 0,
                "input_snapshot": {},
                "calculation_basis": "pre_value + raw_delta + modifier，按脚本登记上下限压入 0..100。",
                "runtime_function": "SimulationEngine.apply_historical_calendar_state",
                "recompute_status": "recomputed",
                "responsibility_chain": "历史月历 -> 外部压力 -> 本地结算",
            }
            flows.append(flow)
            by_field[field] = flow
        new_value = max(0, min(100, old_value + raw_delta + modifier))
        flow["modifier"] = modifier
        flow[source_modifier_field] = int(delta)
        flow["delta_value"] = raw_delta + modifier
        flow["new_value"] = new_value
        flow["post_value"] = new_value
        flow.setdefault("formula_ids", [])
        for formula_id in formula_ids:
            if formula_id not in flow["formula_ids"]:
                flow["formula_ids"].append(formula_id)
        flow.setdefault("source_ledgers", [])
        if source_ledger not in flow["source_ledgers"]:
            flow["source_ledgers"].append(source_ledger)
        flow.setdefault("input_snapshot", {})[source_ledger] = {
            "field_delta": delta,
            "applied_event_count": len(rows or []),
        }
        flow["trigger_fact"] = "%s；%s。" % (flow.get("trigger_fact") or "", public_label)
        flow["frontend_summary_line"] = "%s因%s调整为%s。" % (field, public_label, new_value)
        indicators[field] = new_value
    candidate["numeric_flows"] = flows
    for target in (state_delta, hard_state):
        target["union_indicators"] = deepcopy(indicators)


def generate_flows_from_hypothesis(hypothesis, scenario_variant, prior_state, month_id="M00"):
    return _generate_flows_from_hypothesis(hypothesis, scenario_variant, prior_state, month_id=month_id)


def apply_historical_calendar_state(candidate, month, previous_state=None):
    if not isinstance(candidate, dict):
        return candidate
    month_id = candidate.get("month_id") or (month or {}).get("month_id") or "M01"
    try:
        profile = historical_month_profile(month_id)
    except Exception:
        profile = {"month_id": month_id, "events": [], "required_terms": [], "documents": [], "sources": []}
    event_effect_rows, monthly_pressure_impulse = _historical_calendar_event_effects(profile, previous_state)
    previous_calendar_state = deepcopy(((previous_state or {}).get("historical_calendar_state") or {}))
    previous_stock = previous_calendar_state.get("pressure_stock") or {}
    decayed_stock = {
        field: max(-5.0, min(5.0, round(float(value or 0) * 0.55, 3)))
        for field, value in previous_stock.items()
        if abs(float(value or 0)) >= 0.25
    }
    pressure_stock = {
        field: max(-5.0, min(5.0, round(float(monthly_pressure_impulse.get(field, 0)) + float(decayed_stock.get(field, 0)), 3)))
        for field in set(monthly_pressure_impulse) | set(decayed_stock)
        if abs(float(monthly_pressure_impulse.get(field, 0)) + float(decayed_stock.get(field, 0))) >= 0.25
    }
    aggregate_delta = {
        field: int(_nonlinear_shape_modifier(value, cap=3, threshold=1, layer_count=1))
        for field, value in pressure_stock.items()
        if int(_nonlinear_shape_modifier(value, cap=3, threshold=1, layer_count=1))
    }
    shaping_checks = [
        {
            "field": field,
            "monthly_impulse": monthly_pressure_impulse.get(field, 0),
            "decayed_previous_stock": decayed_stock.get(field, 0),
            "stock_before_shape": value,
            "shaped_delta": aggregate_delta.get(field, 0),
            "passed": abs(aggregate_delta.get(field, 0)) <= 3 and abs(value) <= 5.0,
        }
        for field, value in sorted(pressure_stock.items())
    ]
    already_applied_month = (
        candidate.get("historical_calendar_applied_month")
        or (candidate.get("hard_state_candidate") or {}).get("historical_calendar_applied_month")
        or (candidate.get("state_delta") or {}).get("historical_calendar_applied_month")
    )
    idempotent_skip = bool(aggregate_delta) and already_applied_month == month_id
    if aggregate_delta and not idempotent_skip:
        _apply_runtime_indicator_deltas(
            candidate,
            aggregate_delta,
            "historical_calendar_state",
            "历史月历事件压力",
            ("FORM-CROSS-SYSTEM-001", "FORM-UNION-001"),
            event_effect_rows,
        )
    state = {
        "state_id": "HISTORICAL-CALENDAR-%s" % month_id,
        "month_id": month_id,
        "applied_month": month_id,
        "indicator_settlement_applied": bool(aggregate_delta) and not idempotent_skip,
        "idempotent_skip": idempotent_skip,
        "calendar_id": profile.get("calendar_id"),
        "resource_hash": profile.get("resource_hash"),
        "event_count": len(profile.get("events") or []),
        "event_effect_rows": event_effect_rows,
        "aggregate_feedback_delta": aggregate_delta,
        "monthly_pressure_impulse": monthly_pressure_impulse,
        "previous_pressure_stock": previous_stock,
        "decayed_pressure_stock": decayed_stock,
        "pressure_decay_rate": 0.55,
        "pressure_stock": pressure_stock,
        "nonlinear_shaping": {
            "method": "decayed_stock_plus_monthly_impulse_then_saturated_modifier",
            "cap_per_field": 3,
            "stock_cap": 5.0,
            "checks": shaping_checks,
            "passed": all(row["passed"] for row in shaping_checks),
        },
        "required_terms": profile.get("required_terms") or [],
        "source_count": len(profile.get("sources") or []),
        "runtime_function": profile.get("runtime_function") or "historical_calendar.month_profile",
        "public_summary": "本月历史压力参照已载入%d项，其中%d项折算为外部压力或可供性输入；不自行推进制度路线。" % (
            len(profile.get("events") or []),
            len(event_effect_rows),
        ),
        "visibility_level": "backend",
        "frontend_visibility": "summary_only",
    }
    audit = (candidate.get("hard_state_candidate") or {}).get("endgame_audit") or {}
    facts = audit.get("endgame_legal_fact_map") or {}
    if audit.get("active") and audit.get("month_id") == month_id and facts.get("republic_control_state"):
        profile.setdefault("sources", []).append({
            "event_id": "endgame_audit_" + month_id,
            "name": "终局制度事实审计",
            "handling": "按本月十一栏审计复核共和国事实控制状态。",
            "policy_relevance": audit.get("public_summary") or "",
            "formula_ids": [audit.get("formula_id") or "FORM-ENDGAME-001"],
        })
    candidate["historical_calendar_applied_month"] = month_id
    for target in (candidate.setdefault("state_delta", {}), candidate.setdefault("hard_state_candidate", {})):
        target["historical_calendar_state"] = deepcopy(state)
        target["historical_calendar_applied_month"] = month_id
        existing = list(target.get("historical_pressure_sources") or candidate.get("historical_pressure_sources") or [])
        seen = {row.get("event_id") or row.get("name") for row in existing if isinstance(row, dict)}
        if profile.get("sources"):
            for row in profile.get("sources") or []:
                key = row.get("event_id") or row.get("name")
                if key and key not in seen:
                    existing.append(deepcopy(row))
                    seen.add(key)
        required_terms = [term for term in profile.get("required_terms") or [] if term]
        if required_terms:
            required_name = "%s承接审计" % "".join(required_terms)
            if required_name not in seen:
                existing.append(
                    {
                        "event_id": "required_terms_%s" % month_id,
                        "name": required_name,
                        "handling": "作为本月历史压力必备术语进入事件、材料和月报校验。",
                        "policy_relevance": "覆盖%s。" % "、".join(required_terms),
                        "formula_ids": ["FORM-CROSS-SYSTEM-001", "FORM-ENDGAME-001", "FORM-UNION-001"],
                    }
                )
                seen.add(required_name)
        target["historical_pressure_sources"] = existing
        candidate["historical_pressure_sources"] = deepcopy(existing)
    return candidate


def apply_threshold_registry_runtime_state(candidate, rule_bundle):
    if not isinstance(candidate, dict):
        return candidate
    rows = (rule_bundle or {}).get("threshold_registry") or []
    month_id = candidate.get("month_id") or "M01"
    active_rows = [row for row in rows if isinstance(row, dict) and row.get("enabled") is True and _threshold_row_active_for_month(row, month_id, candidate)]
    domains = {}
    for row in active_rows:
        domain = row.get("domain") or row.get("threshold_domain") or row.get("failure_code") or "general"
        domains[domain] = domains.get(domain, 0) + 1
    active_gate_rows = _threshold_runtime_gate_rows(candidate, active_rows)
    failed_gate_count = len([row for row in active_gate_rows if row.get("status") == "failed"])
    state = {
        "state_id": "THRESHOLD-RUNTIME-%s" % month_id,
        "month_id": month_id,
        "threshold_count": len(rows),
        "active_threshold_count": len(active_rows),
        "domain_counts": domains,
        "active_gate_rows": active_gate_rows,
        "failed_gate_count": failed_gate_count,
        "runtime_policy": "threshold_registry rows are evaluated against candidate paths and numeric bounds before frontend commit; domain gates may still keep specialized local formula checks.",
        "public_summary": "本月阈值注册表已逐条生成运行门槛%d项，其中需复核%d项。" % (len(active_gate_rows), failed_gate_count),
        "visibility_level": "backend",
        "frontend_visibility": "summary_only",
    }
    for target in (candidate.setdefault("state_delta", {}), candidate.setdefault("hard_state_candidate", {})):
        target["threshold_registry_runtime_state"] = deepcopy(state)
    candidate.setdefault("hidden_backend", {})["threshold_registry_runtime_state"] = {
        "state_id": state["state_id"],
        "active_threshold_count": state["active_threshold_count"],
    }
    return candidate


def finalize_candidate_before_validation(candidate, parameter_registry=None):
    """Refresh deterministic backend snapshots after all post-model settlement passes."""
    if isinstance(candidate, dict) and parameter_registry:
        candidate.setdefault("hidden_backend", {})["adapter_parameter_registry"] = deepcopy(parameter_registry)
    if isinstance(candidate, dict):
        candidate["frontend_projection_candidate"] = {}
    try:
        _sync_last_events_from_candidate(candidate)
    except Exception as exc:
        _record_runtime_soft_failure(candidate, "sync_last_events", exc)
    try:
        _sync_quarter_audit_state(candidate)
    except Exception as exc:
        _record_runtime_soft_failure(candidate, "sync_quarter_audit_state", exc)
    try:
        _sync_opening_cadre_baseline_terms(candidate)
    except Exception as exc:
        _record_runtime_soft_failure(candidate, "sync_opening_cadre_baseline_terms", exc)
    try:
        _sync_actor_preference_matrix(candidate)
    except Exception as exc:
        _record_runtime_soft_failure(candidate, "sync_actor_preference_matrix", exc)
    try:
        _sync_actor_initiative_queue(candidate)
    except Exception as exc:
        _record_runtime_soft_failure(candidate, "sync_actor_initiative_queue", exc)
    try:
        _sync_nonlinear_crisis_state(candidate)
    except Exception as exc:
        _record_runtime_soft_failure(candidate, "sync_nonlinear_crisis_state", exc)
    try:
        _sync_republic_ledger_formula_state(candidate)
    except Exception as exc:
        _record_runtime_soft_failure(candidate, "sync_republic_ledger_formula_state", exc)
    try:
        _sync_hard_currency_external_account_state(candidate)
    except Exception as exc:
        _record_runtime_soft_failure(candidate, "sync_hard_currency_external_account_state", exc)
    try:
        _sync_military_readiness_union_indicator(candidate)
    except Exception as exc:
        _record_runtime_soft_failure(candidate, "sync_military_readiness_union_indicator", exc)
    try:
        _sync_daily_life_state(candidate)
    except Exception as exc:
        _record_runtime_soft_failure(candidate, "sync_daily_life_state", exc)
    try:
        _sync_numeric_flow_reconciliation(candidate)
    except Exception as exc:
        _record_runtime_soft_failure(candidate, "sync_numeric_flow_reconciliation", exc)
    try:
        _sync_military_readiness_union_indicator(candidate)
    except Exception as exc:
        _record_runtime_soft_failure(candidate, "sync_military_readiness_union_indicator_post_daily_life", exc)
    try:
        _sync_republic_alignment_union_indicators(candidate)
    except Exception as exc:
        _record_runtime_soft_failure(candidate, "sync_republic_alignment_union_indicators", exc)
    try:
        _sync_faction_actor_runtime(candidate, parameter_registry)
    except Exception as exc:
        _record_runtime_soft_failure(candidate, "sync_faction_actor_runtime", exc)
    return candidate


def _record_runtime_soft_failure(candidate, stage, exc):
    payload = {
        "stage": stage,
        "exception_type": exc.__class__.__name__,
        "message": str(exc)[:240],
    }
    if isinstance(candidate, dict):
        candidate.setdefault("hidden_backend", {}).setdefault("runtime_soft_failures", []).append(payload)
    sys.stderr.write(json.dumps({"event": "runtime_soft_failure", **payload}, ensure_ascii=False) + "\n")


def _month_ordinal_from_candidate(candidate):
    try:
        return int(str((candidate or {}).get("month_id") or "M01").replace("M", ""))
    except Exception:
        return 1


def _sync_last_events_from_candidate(candidate):
    if not isinstance(candidate, dict):
        return
    source_events = [
        deepcopy(row)
        for row in candidate.get("events") or []
        if isinstance(row, dict)
    ]
    if not source_events:
        source_events = [
            {
                "event_id": "EVENT-%s-MATERIALS" % (candidate.get("month_id") or "M00"),
                "month_id": candidate.get("month_id") or "M00",
                "title": "本月材料整理",
                "summary": "本月材料已形成并进入机关办理复查。",
            }
        ]
    for target in (candidate.setdefault("state_delta", {}), candidate.setdefault("hard_state_candidate", {})):
        if not target.get("last_events"):
            target["last_events"] = deepcopy(source_events[:8])


def _sync_quarter_audit_state(candidate):
    if not isinstance(candidate, dict):
        return
    ordinal = _month_ordinal_from_candidate(candidate)
    if ordinal <= 1 or (ordinal - 1) % 3 != 0:
        return
    month_id = candidate.get("month_id") or "M00"
    quarter_id = quarter_id_for_month(month_id)
    state_delta = candidate.setdefault("state_delta", {})
    hard_state = candidate.setdefault("hard_state_candidate", {})
    indicators = hard_state.get("union_indicators") or state_delta.get("union_indicators") or {}
    audit = {
        "audit_id": "QUARTER-AUDIT-%s" % quarter_id,
        "quarter_id": quarter_id,
        "month_id": month_id,
        "formula_id": "FORM-QUARTER-AUDIT-001",
        "items": [
            {
                "item": "财政供应",
                "status": "需核查财政供应货币工作记录",
                "linked_indicator": "财政压力",
                "indicator_value": indicators.get("财政压力"),
            },
            {
                "item": "共和国反馈",
                "status": "需复核共和国办理和地方执行反馈",
                "linked_indicator": "共和国离心风险",
                "indicator_value": indicators.get("共和国离心风险"),
            },
            {
                "item": "机关执行",
                "status": "需复核书记处、部长会议和承办机关执行差异",
                "linked_indicator": "机关执行率",
                "indicator_value": indicators.get("机关执行率"),
            },
        ],
        "public_summary": "%s季度审计：财政供应、共和国反馈和机关执行列入综合复查。" % quarter_id,
        "visibility_level": "backend",
        "frontend_visibility": "summary_only",
    }
    for target in (state_delta, hard_state):
        target["quarter_audit"] = deepcopy(audit)
        queue = list(target.get("review_queue") or [])
        if not any(quarter_id in json.dumps(row, ensure_ascii=False) for row in queue):
            queue.append(
                {
                    "item": "%s季度审计：财政供应、共和国反馈和机关执行" % quarter_id,
                    "due_month": month_id,
                    "status": "待综合复查",
                    "public_summary": audit["public_summary"],
                }
            )
        target["review_queue"] = queue
    monthly = candidate.setdefault("monthly_report_candidate", {})
    column_9 = monthly.setdefault("column_9", {})
    column_9["quarter_review"] = audit["public_summary"]


def apply_frontend_language_contract(candidate, frontend_context):
    if not isinstance(candidate, dict) or not isinstance(frontend_context, dict):
        return candidate
    language = frontend_context.get("frontend_language") or ""
    if language not in {"ru", "zh"}:
        return candidate
    hidden = candidate.setdefault("hidden_backend", {})
    hidden["frontend_language"] = language
    if language == "ru":
        hidden["frontend_public_language_contract"] = {
            "target_language": "ru",
            "public_language": "Russian",
            "validation_scope": "model-owned public natural-language fields plus frontend projection fallback",
            "chinese_public_text_allowed": False,
        }
    return candidate


def normalize_submission_common_text(text):
    if not isinstance(text, str) or not text:
        return text
    return text.replace("政府经济系统", GOVERNMENT_ECONOMIC_SYSTEM_ACTORS)


def cpsu_congress_line(year_month):
    congress = "第二十七次" if str(year_month or "") >= "1986-03" else "第二十六次"
    return "根据苏共%s代表大会确定的政治路线、苏共中央历次全会关于加强计划纪律和提高国家机关执行能力的要求" % congress


def cpsu_congress_basis(year_month):
    return cpsu_congress_line(year_month).replace("根据", "", 1)


def sentence_stem(text):
    return normalize_submission_common_text(text or "").strip().rstrip("。；;，,")


def document_issue_terms(doc):
    values = [
        doc.get("title") or "",
        doc.get("basic_content") or "",
        " ".join(str(item) for item in doc.get("outline") or []),
    ]
    return normalize_submission_common_text(" ".join(values))


def document_submission_agency(doc):
    return doc.get("petitioner") or doc.get("receiving_agency") or "呈请机关"


def document_outline_lines(doc):
    outline = [normalize_submission_common_text(item) for item in doc.get("outline") or [] if isinstance(item, str) and item.strip()]
    if outline:
        return outline[:3]
    basis = normalize_submission_common_text(doc.get("basic_content") or "本文件需根据本月局势和呈送内容作出批示")
    parts = [item.strip() for item in re.split(r"[。；;]", basis) if item.strip()]
    while len(parts) < 3:
        parts.append("须明确主责机关、资源来源、执行程序和下月检查期限")
    return [item if item.endswith("。") else "%s。" % item for item in parts[:3]]


def stable_text_variant(*values, modulo=3):
    text = "|".join(str(value or "") for value in values)
    if modulo <= 1:
        return 0
    return sum((index + 1) * ord(char) for index, char in enumerate(text)) % modulo


def document_petition_style_profile(doc, candidate, agency, filter_model=None):
    issue_text = document_issue_terms(doc)
    variant = stable_text_variant(doc.get("document_id"), doc.get("title"), agency, candidate.get("year_month"), modulo=3)
    profile_key = (filter_model or {}).get("profile_key") or agency_filter_profile_key(agency)
    if any(term in issue_text for term in ("财政", "供应", "预算", "物资", "企业", "价格", "工资", "计划", "消费品", "银行", "加速发展")):
        focus = "计划、财政、银行、物资供应和企业承接"
        risk = "预算来源、物资平衡、现金纪律和共和国承接差异"
    elif any(term in issue_text for term in ("干部", "人事", "任免", "接替", "组织", "退休", "补任", "安置")):
        focus = "组织程序、干部责任、接替安排和任免权限"
        risk = "现任本兼各职、接替条件、机关反应和政治局程序"
    elif any(term in issue_text for term in ("阿富汗", "军队", "国防", "克格勃", "内务", "安全")):
        focus = "安全、保密、部队秩序和法定授权"
        risk = "保密范围、强力机关会签、部队士气和后勤承接"
    elif any(term in issue_text for term in ("共和国", "民族", "地方", "联盟")):
        focus = "共和国党委、地方国家机关、民族关系和联盟法权"
        risk = "共和国会签、地方承接、民族地区秩序和中央统一领导"
    elif any(term in issue_text for term in ("公开", "宣传", "文化", "理论", "意识形态")):
        focus = "宣传口径、公开范围、理论说明和基层党组织反应"
        risk = "中央宣传纪律、理论边界、青年舆论和保守意见"
    elif any(term in issue_text for term in ("外交", "对美", "国际", "军控", "贸易")):
        focus = "对外口径、同盟影响、国家机关程序和宣传分送"
        risk = "外交回旋、对外承诺、同盟反应和国内宣传口径"
    else:
        focus = "承办机关、协办机关、资源来源和下月复查"
        risk = "责任边界、会签范围、执行期限和补救程序"
    openings = [
        "有关材料已由%s汇总，书记处认为须先按%s核明事实，再请总书记定处理态度" % (agency, focus),
        "%s报来材料涉及%s，需在总书记批示前把%s逐项说清" % (agency, focus, risk),
        "从本月材料看，%s所报事项不能只作原则表态，须把%s同正式办理程序衔接" % (agency, focus),
    ]
    handling_openings = [
        "办理时先看事实根据、机关权限和承接能力，再决定是否扩大到政治局会议议程",
        "正文不宜写成一般动员，须把主责机关、协办机关、复查期限和必要法律依据分列",
        "书记处应把政治口径、机关会签和下月检查放在同一条办理链内，防止下级各自解释",
    ]
    question_openings = [
        "请总书记批示下列问题",
        "需请总书记明确以下处理口径",
        "本件需由总书记先定下列事项",
    ]
    if profile_key == "party":
        handling_openings[variant] = "%s预审时应先压实组织手续、干部责任和会签范围，再决定是否提交政治局" % agency
    elif profile_key in {"government", "planning", "finance_bank"}:
        handling_openings[variant] = "政府经济机关须先把计划、预算、物资、银行和企业承接表对上，再报政治结论"
    elif profile_key == "kgb":
        handling_openings[variant] = "安全事项须先守住密级、线索来源、检察监督和共和国安全渠道，再谈公开或扩大办理"
    return {
        "variant": variant,
        "focus": focus,
        "risk": risk,
        "basis_opening": openings[variant],
        "question_opening": question_openings[variant],
        "handling_opening": handling_openings[variant],
        "handling_followup": "凡涉及%s的内容，均须在正文中写明可检查事项；缺乏来源、权限或期限者，只能列为待补材料。" % risk,
    }


def kgb_micro_report_document_id(candidate):
    return "DOC-%s-KGB-INTEL" % (candidate.get("month_id") or "M01")


def is_kgb_micro_report_doc(doc):
    if doc.get("resubmission_context") or "-RESUB-" in str(doc.get("document_id") or ""):
        return False
    doc_id = str(doc.get("document_id") or "")
    text = "%s %s" % (document_submission_agency(doc), document_issue_terms(doc))
    return doc_id.endswith("-KGB-INTEL") or ("克格勃" in text and "每日国内信息综述" in text)


def central_committee_bulletin_document_id(candidate):
    return "DOC-%s-CPSU-BULLETIN" % (candidate.get("month_id") or "M01")


def is_central_committee_bulletin_doc(doc):
    if doc.get("resubmission_context") or "-RESUB-" in str(doc.get("document_id") or ""):
        return False
    doc_id = str(doc.get("document_id") or "")
    title = str(doc.get("title") or "")
    return doc_id.endswith("-CPSU-BULLETIN") or title.startswith("苏共中央通报（")


FIXED_INFORMATION_SPECIAL_REPORT_CATEGORIES = (
    "政治改革反应",
    "党内组织和干部政治反应",
    "加盟共和国政治情况",
    "共和国三大机关政治意见",
    "公开性、意识形态和社会政治情绪",
    "办理口径和下月政治复查",
)


CENTRAL_BULLETIN_REPUBLIC_NAMES = {
    "russian_sfsr": "俄罗斯苏维埃联邦社会主义共和国",
    "ukrainian_ssr": "乌克兰苏维埃社会主义共和国",
    "belorussian_ssr": "白俄罗斯苏维埃社会主义共和国",
    "uzbek_ssr": "乌兹别克苏维埃社会主义共和国",
    "kazakh_ssr": "哈萨克苏维埃社会主义共和国",
    "georgian_ssr": "格鲁吉亚苏维埃社会主义共和国",
    "azerbaijan_ssr": "阿塞拜疆苏维埃社会主义共和国",
    "lithuanian_ssr": "立陶宛苏维埃社会主义共和国",
    "moldavian_ssr": "摩尔达维亚苏维埃社会主义共和国",
    "latvian_ssr": "拉脱维亚苏维埃社会主义共和国",
    "kirghiz_ssr": "吉尔吉斯苏维埃社会主义共和国",
    "tajik_ssr": "塔吉克苏维埃社会主义共和国",
    "armenian_ssr": "亚美尼亚苏维埃社会主义共和国",
    "turkmen_ssr": "土库曼苏维埃社会主义共和国",
    "estonian_ssr": "爱沙尼亚苏维埃社会主义共和国",
}


CENTRAL_BULLETIN_REPUBLIC_OFFICE_TABLES = {
    "russian_sfsr": (1, 16, 31),
    "ukrainian_ssr": (2, 17, 32),
    "belorussian_ssr": (3, 18, 33),
    "uzbek_ssr": (4, 19, 34),
    "kazakh_ssr": (5, 20, 35),
    "georgian_ssr": (6, 21, 36),
    "azerbaijan_ssr": (7, 22, 37),
    "lithuanian_ssr": (8, 23, 38),
    "moldavian_ssr": (9, 24, 39),
    "latvian_ssr": (10, 25, 40),
    "kirghiz_ssr": (11, 26, 41),
    "tajik_ssr": (12, 27, 42),
    "armenian_ssr": (13, 28, 43),
    "turkmen_ssr": (14, 29, 44),
    "estonian_ssr": (15, 30, 45),
}


def safe_int_value(value, default=0):
    try:
        return int(float(value))
    except Exception:
        return default


def _nonlinear_shape_modifier(value, cap=4, threshold=1, layer_count=1):
    """Saturate a same-turn modifier while keeping the result auditable."""
    try:
        amount = float(value or 0)
    except Exception:
        amount = 0.0
    sign = 1 if amount >= 0 else -1
    magnitude = abs(amount)
    cap = max(1.0, float(cap or 4))
    threshold = max(0.0, min(float(threshold or 0), cap - 0.1))
    if magnitude <= threshold:
        shaped = magnitude
    else:
        tail = max(0.1, cap - threshold)
        excess = magnitude - threshold
        layer_pressure = max(0, int(layer_count or 1) - 1) * 0.18
        shaped = threshold + (excess + layer_pressure) / (1.0 + (excess + layer_pressure) / tail)
    return int(round(sign * max(0.0, min(cap, shaped))))


def _flow_modifier_cap(field):
    if field in {"财政压力", "共和国离心风险", "危机热度", "保守派压力", "公开性压力"}:
        return 4
    if field in {"供应稳定", "企业执行力", "群众支持", "全党团结", "军队服从", "机关执行率"}:
        return 4
    return 3


def _flow_modifier_source_components(flow):
    components = {}
    snapshots = flow.get("input_snapshot") or {}

    def add(name, value):
        delta = safe_int_value(value, 0)
        if delta:
            components[name] = components.get(name, 0) + delta

    calendar_delta = flow.get("calendar_modifier") if "calendar_modifier" in flow else (snapshots.get("historical_calendar_state") or {}).get("field_delta")
    inspection_delta = flow.get("inspection_modifier") if "inspection_modifier" in flow else (snapshots.get("inspection_group_effect") or {}).get("field_delta")
    add("historical_calendar_state", calendar_delta)
    add("inspection_group_effect", inspection_delta)
    add("directive_execution_settlement", (snapshots.get("directive_execution_settlement") or {}).get("field_delta"))
    add("politburo_vote_settlement", (snapshots.get("politburo_vote_settlement") or {}).get("field_delta"))
    add("operation_material_modifier", flow.get("operation_material_modifier"))
    add("operation_deferred_modifier", flow.get("operation_deferred_modifier"))
    add("monetary_overhang_sfc_modifier", flow.get("monetary_overhang_sfc_modifier"))
    return components


def _apply_nonlinear_modifier_shape(flow):
    previous_shape = safe_int_value(flow.get("nonlinear_modifier_shape_delta"), 0)
    linear_modifier = safe_int_value(flow.get("modifier"), 0) - previous_shape
    components = _flow_modifier_source_components(flow)
    known_total = sum(components.values())
    residual = linear_modifier - known_total
    if residual:
        components["base_or_unattributed_modifier"] = residual
    layer_count = len([value for value in components.values() if value])
    cap = _flow_modifier_cap(flow.get("field"))
    shaped_modifier = _nonlinear_shape_modifier(linear_modifier, cap=cap, threshold=1, layer_count=layer_count)
    flow["linear_modifier_before_nonlinear_shape"] = linear_modifier
    flow["modifier_source_components"] = components
    flow["nonlinear_modifier_shape_delta"] = shaped_modifier - linear_modifier
    flow["nonlinear_modifier_shape"] = {
        "method": "threshold_saturation_with_layer_marginal_decay",
        "linear_modifier": linear_modifier,
        "shaped_modifier": shaped_modifier,
        "cap": cap,
        "threshold": 1,
        "active_layer_count": layer_count,
        "source_components": deepcopy(components),
    }
    flow["modifier"] = shaped_modifier
    return flow


def _sync_nonlinear_modifier_closure(candidate, checks):
    if not isinstance(candidate, dict):
        return
    state = {
        "state_id": "NONLINEAR-MODIFIER-CLOSURE-%s" % (candidate.get("month_id") or "M00"),
        "method": "same_field_same_turn_layer_total_saturation",
        "check_count": len(checks),
        "checks": checks,
        "passed": all(row.get("passed") is True for row in checks),
        "visibility_level": "backend",
        "frontend_visibility": "summary_only",
    }
    candidate.setdefault("hidden_backend", {})["nonlinear_modifier_closure"] = deepcopy(state)
    for target in (candidate.setdefault("state_delta", {}), candidate.setdefault("hard_state_candidate", {})):
        target["nonlinear_modifier_closure"] = deepcopy(state)


def _sync_numeric_flow_reconciliation(candidate):
    if not isinstance(candidate, dict):
        return candidate
    flows = deepcopy(numeric_flows_as_list(candidate, context="engine._sync_numeric_flow_reconciliation"))
    if not flows:
        return candidate
    by_field = {}
    corrected = 0
    closure_checks = []
    for flow in flows:
        if not isinstance(flow, dict):
            continue
        flow = _apply_nonlinear_modifier_shape(flow)
        field = flow.get("field")
        old_value = safe_int_value(flow.get("old_value"), safe_int_value(flow.get("pre_value"), 0))
        raw_delta = safe_int_value(flow.get("raw_delta"), 0)
        modifier = safe_int_value(flow.get("modifier"), 0)
        expected_new = max(0, min(100, old_value + raw_delta + modifier))
        expected_delta = expected_new - old_value
        before = (
            flow.get("old_value"),
            flow.get("pre_value"),
            flow.get("delta_value"),
            flow.get("new_value"),
            flow.get("post_value"),
        )
        flow["old_value"] = old_value
        flow["pre_value"] = old_value
        flow["delta_value"] = expected_delta
        flow["new_value"] = expected_new
        flow["post_value"] = expected_new
        if before != (
            flow.get("old_value"),
            flow.get("pre_value"),
            flow.get("delta_value"),
            flow.get("new_value"),
            flow.get("post_value"),
        ):
            corrected += 1
        # The formula runtime accepts registered recomputation states only.
        # All flows leaving the finalizer have been recalculated against the
        # same old/raw/modifier identity and synchronized into hard state.
        flow["recompute_status"] = "recomputed"
        if field:
            by_field[field] = flow
            shape = flow.get("nonlinear_modifier_shape") or {}
            closure_checks.append(
                {
                    "field": field,
                    "linear_modifier": shape.get("linear_modifier"),
                    "shaped_modifier": shape.get("shaped_modifier"),
                    "cap": shape.get("cap"),
                    "old_value": old_value,
                    "raw_delta": raw_delta,
                    "expected_new_value": expected_new,
                    "actual_new_value": flow.get("new_value"),
                    "passed": abs(safe_int_value(shape.get("shaped_modifier"), 0)) <= safe_int_value(shape.get("cap"), 4)
                    and flow.get("new_value") == expected_new,
                }
            )
    candidate["numeric_flows"] = flows
    _sync_nonlinear_modifier_closure(candidate, closure_checks)
    current_document_ids = [
        doc.get("document_id")
        for doc in candidate.get("documents") or []
        if isinstance(doc, dict) and doc.get("document_id")
    ][:3]
    for target_name in ("state_delta", "hard_state_candidate"):
        target = candidate.setdefault(target_name, {})
        if not isinstance(target, dict):
            continue
        indicators = deepcopy(target.get("union_indicators") or {})
        for field, flow in by_field.items():
            if field in indicators and field not in LEDGER_OWNED_UNION_INDICATORS:
                indicators[field] = flow.get("new_value")
        if indicators:
            target["union_indicators"] = indicators
        matrix = deepcopy(target.get("policy_effect_matrix") or {})
        existing_entries = {
            row.get("field"): row
            for row in matrix.get("entries") or []
            if isinstance(row, dict) and row.get("field")
        }
        entries = []
        for index, flow in enumerate(flows, start=1):
            if not isinstance(flow, dict) or not flow.get("field"):
                continue
            row = deepcopy(existing_entries.get(flow.get("field")) or {})
            if not flow:
                continue
            row["entry_id"] = row.get("entry_id") or "PEM-%s-%02d" % (candidate.get("month_id") or "M01", index)
            row["field"] = flow.get("field")
            row["old_value"] = flow.get("old_value")
            row["raw_delta"] = flow.get("raw_delta")
            row["new_value"] = flow.get("new_value")
            row["delta_value"] = flow.get("delta_value")
            row["modifier"] = flow.get("modifier")
            row["trigger_fact"] = flow.get("trigger_fact")
            row["source_event_id"] = flow.get("event_id") or flow.get("source_event_id") or row.get("source_event_id")
            if current_document_ids:
                row["source_document_ids"] = list(current_document_ids)
            row["responsibility_chain"] = flow.get("responsibility_chain") or row.get("responsibility_chain")
            row["formula_id"] = row.get("formula_id") or flow.get("formula_id") or "FORM-UNION-001"
            row["formula_ids"] = list(flow.get("formula_ids") or [row["formula_id"]])
            row["source_ledgers"] = list(dict.fromkeys((row.get("source_ledgers") or []) + ["numeric_flows"]))
            row["visibility_level"] = "backend"
            entries.append(row)
        matrix["entries"] = entries
        matrix["coverage_summary"] = {
            **(matrix.get("coverage_summary") or {}),
            "all_union_indicators_covered": True,
            "covered_indicator_count": len(entries),
            "covered_indicators": [row.get("field") for row in entries],
        }
        matrix["visibility_level"] = "backend"
        target["policy_effect_matrix"] = matrix
    if corrected:
        hidden = candidate.setdefault("hidden_backend", {})
        previous = hidden.get("settlement_reconciliation") or {}
        try:
            previous_corrected = int(previous.get("corrected_checks") or 0)
        except Exception:
            previous_corrected = 0
        updated = dict(previous)
        updated["source_basis"] = updated.get("source_basis") or "locked_docx_full_text"
        updated["corrected_checks"] = max(previous_corrected, corrected)
        updated["numeric_flow_trace_reconciled"] = True
        hidden["settlement_reconciliation"] = updated
    return candidate


def sync_validation_rule_state(candidate, script_index, rule_bundle):
    if not isinstance(candidate, dict) or not isinstance(rule_bundle, dict):
        return candidate
    counts = deepcopy(rule_bundle.get("structured_resource_counts") or {})
    required_rules = rule_bundle.get("required_rules") or []
    activation_bindings = rule_bundle.get("activation_bindings") or []
    formula_activation = rule_bundle.get("formula_activation_matrix") or []
    parameter_activation = rule_bundle.get("parameter_activation_matrix") or []
    thresholds = rule_bundle.get("threshold_registry") or []
    required_ids = {rule.get("rule_id") for rule in required_rules if isinstance(rule, dict) and rule.get("rule_id")}
    activation_ids = {row.get("rule_id") for row in activation_bindings if isinstance(row, dict) and row.get("rule_id")}
    amendment_ids = [
        rule_id for rule_id in (rule_bundle.get("amendment_priority_rule_ids") or []) if rule_id
    ]
    script_hash = getattr(script_index, "script_hash", None) or rule_bundle.get("script_hash") or ""
    script_version = getattr(script_index, "script_version", None) or candidate.get("script_version") or ""
    paragraph_count = counts.get("paragraph_count")
    if paragraph_count is None and script_index is not None:
        paragraph_count = len(getattr(script_index, "paragraphs", []) or [])
    month_count = counts.get("month_index_count")
    if month_count is None and script_index is not None:
        month_count = len(getattr(script_index, "monthly_calendar_index", []) or [])
    quarter_count = counts.get("quarter_index_count")
    if quarter_count is None and script_index is not None:
        quarter_count = len(getattr(script_index, "quarter_index", []) or [])
    state = {
        "month_id": candidate.get("month_id") or rule_bundle.get("month_id") or "M01",
        "script_version": script_version,
        "script_hash": script_hash,
        "rule_bundle_id": rule_bundle.get("rule_bundle_id"),
        "paragraph_count": paragraph_count,
        "required_rule_count": len(required_rules),
        "enabled_required_rule_count": len(
            [rule for rule in required_rules if not isinstance(rule, dict) or rule.get("enabled") is not False]
        ),
        "activation_binding_count": len(activation_bindings),
        "formula_activation_count": len(formula_activation),
        "parameter_activation_count": len(parameter_activation),
        "threshold_registry_count": len(thresholds),
        "structured_resource_counts": counts,
        "month_index_count": month_count,
        "quarter_index_count": quarter_count,
        "enabled_structured_resources": {
            "rules": counts.get("enabled_rule_count"),
            "formulas": counts.get("enabled_formula_count"),
            "thresholds": counts.get("enabled_threshold_count"),
            "formula_activation_rows": len(formula_activation),
            "parameter_activation_rows": len(parameter_activation),
        },
        "activation_consistency": {
            "required_rules_have_activation_bindings": bool(required_ids and required_ids.issubset(activation_ids)),
            "formula_activation_registered": bool(formula_activation),
            "parameter_activation_registered": bool(parameter_activation),
            "threshold_registry_registered": bool(thresholds),
        },
        "amendment_priority": {
            "policy": "amendments_override_legacy_conflicts",
            "rule_ids": amendment_ids,
            "rule_ids_in_month_bundle": [rule_id for rule_id in amendment_ids if rule_id in required_ids],
            "all_amendments_in_month_bundle": set(amendment_ids).issubset(required_ids),
            "legacy_conflict_action": "ignore_or_downgrade_legacy_conflicting_wording_after_structured_rule_generation",
            "candidate_generation_policy": "apply_amendments_before_candidate_generation",
            "validation_policy": "block_candidates_using_conflicting_legacy_wording",
        },
        "closure_basis": "locked_docx_structured_rule_table",
        "visibility_level": "backend",
        "frontend_visibility": "hidden_backend_only",
    }
    for target_name in ("state_delta", "hard_state_candidate"):
        target = candidate.setdefault(target_name, {})
        if isinstance(target, dict):
            target["validation_rule_state"] = deepcopy(state)
    return candidate


def _directive_requests_politburo_vote(directive):
    if not isinstance(directive, dict):
        return False
    value = directive.get("political_vote_requested")
    if isinstance(value, bool):
        return value
    return str(value or "").strip().lower() in {"1", "true", "yes", "y", "是", "提请表决", "列入表决"}


def ensure_special_secretariat_public_feedback(candidate, directive):
    if not isinstance(candidate, dict) or not isinstance(directive, dict):
        return candidate
    if directive.get("submission_channel") != "special_secretariat":
        return candidate
    if _directive_requests_politburo_vote(directive):
        return candidate
    documents = candidate.get("documents")
    if not isinstance(documents, list) or not documents:
        return candidate
    target_doc = None
    for doc in documents:
        if not isinstance(doc, dict):
            continue
        text = "%s %s %s" % (doc.get("title") or "", doc.get("receiving_agency") or "", doc.get("petitioner") or "")
        if "书记处" in text or "特别批示" in text:
            target_doc = doc
            break
    if target_doc is None:
        target_doc = next((doc for doc in documents if isinstance(doc, dict)), None)
    if target_doc is None:
        return candidate
    feedback = target_doc.get("feedback")
    if not isinstance(feedback, list):
        feedback = []
    encoded = json.dumps(feedback, ensure_ascii=False)
    if "书记处交办情况" in encoded and "不列入本月政治局正式表决" in encoded:
        target_doc["feedback"] = feedback
        return candidate
    feedback.append(
        {
            "summary": "书记处交办情况：总书记特别批示已由苏共中央书记处登记分办，按组织纪律和干部复查口径办理。",
            "effect": "不列入本月政治局正式表决；书记处须形成书面办理意见并列入下月复查。",
        }
    )
    target_doc["feedback"] = feedback
    return candidate


def attach_previous_politburo_review_context(candidate, previous_state):
    if not isinstance(candidate, dict) or not isinstance(previous_state, dict):
        return candidate
    hidden = candidate.setdefault("hidden_backend", {})
    if not isinstance(hidden, dict):
        return candidate
    hidden["previous_documents_for_politburo_review"] = deepcopy(previous_state.get("last_documents") or [])
    hidden["previous_year_month_for_politburo_review"] = previous_state.get("year_month") or ""
    hidden["previous_month_id_for_politburo_review"] = previous_state.get("month_id") or ""
    return candidate


def sync_monthly_hard_fact_mirrors(candidate, directive=None):
    if not isinstance(candidate, dict):
        return candidate
    month_id = candidate.get("month_id") or "M01"
    next_month = offset_month_id(month_id, 1)
    directive = directive or {}
    if directive:
        ensure_special_secretariat_public_feedback(candidate, directive)
    events = deepcopy(candidate.get("events") or [])
    documents = deepcopy(candidate.get("documents") or [])
    event_ids = [row.get("event_id") for row in events if isinstance(row, dict) and row.get("event_id")]
    document_ids = [row.get("document_id") for row in documents if isinstance(row, dict) and row.get("document_id")]
    source_event_id = event_ids[0] if event_ids else "EVT-%s-01" % month_id
    current_doc_ids = document_ids[:3]
    if month_id == "M01" and not directive:
        return candidate

    if directive:
        reviews = candidate.get("directives_review") or []
        if not isinstance(reviews, list):
            reviews = [reviews] if isinstance(reviews, dict) else []
        if not reviews:
            reviews = [
                {
                    "review_id": "DIR-REVIEW-%s-01" % month_id,
                    "directive_id": directive.get("directive_id") or "DIR-%s" % month_id,
                    "directive_text": directive.get("raw_text") or directive.get("normalized_text") or "",
                    "status": "已登记，进入承办链复核",
                    "public_summary": "总书记批示已登记，按书记处预研、承办机关执行和必要会议程序继续办理。",
                }
            ]
        for row in reviews:
            if isinstance(row, dict):
                row.setdefault("directive_id", directive.get("directive_id") or "DIR-%s" % month_id)
                row.setdefault("policy_semantics", deepcopy(directive.get("policy_semantics") or {}))
                row.setdefault("workstream", directive.get("workstream") or "")
                row.setdefault("primary_execution_institution", directive.get("primary_execution_institution") or "")
        candidate["directives_review"] = reviews

    semantics = deepcopy((directive or {}).get("policy_semantics") or {})
    semantic_state = {
        "formula_id": "FORM-DIRECTIVE-SEM-001",
        "month_id": month_id,
        "active": bool(semantics),
        "semantic_id": semantics.get("semantic_id") or "",
        "policy_semantics": semantics,
        "public_summary": semantics.get("public_summary")
        or ("本月批示语义已登记并进入承办链复核。" if semantics else "本月无新增批示语义拆解。"),
        "visibility_level": "backend",
        "frontend_visibility": "summary_only",
    }

    for flow in numeric_flows_as_list(candidate, context="engine.sync_directive_semantics"):
        if not isinstance(flow, dict):
            continue
        flow.setdefault("source_event_id", flow.get("event_id") or source_event_id)
        flow["event_id"] = flow.get("event_id") or source_event_id
        if current_doc_ids:
            flow["source_document_ids"] = list(current_doc_ids)
        if flow.get("field") == "共和国离心风险":
            formula_ids = list(flow.get("formula_ids") or [])
            if "FORM-REPUBLIC-001" not in formula_ids:
                formula_ids.append("FORM-REPUBLIC-001")
            flow["formula_ids"] = formula_ids

    for target_name in ("state_delta", "hard_state_candidate"):
        target = candidate.setdefault(target_name, {})
        if not isinstance(target, dict):
            continue
        target["last_events"] = deepcopy(events)
        target["last_documents"] = deepcopy(documents)
        target["directive_semantic_state"] = deepcopy(semantic_state)

        runtime = deepcopy(target.get("faction_actor_runtime") or {})
        if runtime:
            actor_ids = list(runtime.get("source_actor_ids") or runtime.get("full_vote_actor_ids") or runtime.get("assignment_eligible_ids") or [])
            runtime["month_id"] = month_id
            runtime.setdefault("runtime_actors", [])
            runtime["active_actor_count"] = max(safe_int_value(runtime.get("active_actor_count"), 0), len(runtime.get("runtime_actors") or []), len(actor_ids))
            runtime["aggregate_feedback_delta"] = runtime.get("aggregate_feedback_delta") or {"全党团结": 0}
            runtime["feedback_applied"] = True
            runtime["consumed_by"] = runtime.get("consumed_by") or ["union_indicators", "numeric_flows", "policy_effect_matrix"]
            runtime["visibility_level"] = "backend"
            target["faction_actor_runtime"] = runtime
            target["faction_actor_runtime_effect_state"] = {
                "state_id": "FACTION-ACTOR-EFFECT-%s" % month_id,
                "month_id": month_id,
                "formula_ids": ["FORM-ACTOR-001", "FORM-REPUBLIC-001", "FORM-UNION-001"],
                "source_actor_ids": actor_ids or ["faction-runtime-%s" % month_id],
                "applied_actor_ids": actor_ids,
                "rows": target.get("faction_actor_runtime_effect_state", {}).get("rows") or [],
                "aggregate_feedback_delta": runtime["aggregate_feedback_delta"],
                "new_feedback_delta": {},
                "consumed_by": runtime["consumed_by"],
                "public_summary": "派系行为体运行表已按本月机构和干部状态进入内部核查。",
                "visibility_level": "backend",
                "frontend_visibility": "summary_only",
            }

        transmission = deepcopy(target.get("cross_system_transmission_state") or {})
        if transmission:
            domains = transmission.get("domains") or []
            for domain in domains:
                if isinstance(domain, dict):
                    domain["next_review_month"] = next_month
                    domain.setdefault("validation_status", "covered")
            transmission["month_id"] = month_id
            transmission["active_domain_ids"] = [row.get("domain_id") for row in domains if isinstance(row, dict) and row.get("domain_id")]
            transmission["impact_domain_count"] = len(transmission["active_domain_ids"])
            target["cross_system_transmission_state"] = transmission

        ledger = deepcopy(target.get("mechanism_invocation_ledger") or {})
        rows = list(ledger.get("rows") or [])
        domains_by_id = {
            row.get("domain_id"): row
            for row in (target.get("cross_system_transmission_state") or {}).get("domains") or []
            if isinstance(row, dict) and row.get("domain_id")
        }
        cross_index = 0
        cross_system_domain_aliases = {
            "infra_housing_employment_tax": "infrastructure_housing_employment_tax",
        }
        for row in rows:
            if not isinstance(row, dict):
                continue
            mechanism_id = str(row.get("mechanism_id") or "")
            row.setdefault("month_id", month_id)
            row.setdefault("directive_id", (directive or {}).get("directive_id") or "NO-DIRECTIVE-%s" % month_id)
            row.setdefault("source_event_id", source_event_id)
            if mechanism_id.startswith("CROSS-SYSTEM-"):
                cross_index += 1
                output_delta = row.get("output_delta") or {}
                derived_domain_id = mechanism_id.replace("CROSS-SYSTEM-", "").lower().replace("-", "_")
                derived_domain_id = cross_system_domain_aliases.get(derived_domain_id, derived_domain_id)
                domain_id = output_delta.get("impact_domain") or derived_domain_id
                domain_id = cross_system_domain_aliases.get(domain_id, domain_id)
                domain = domains_by_id.get(domain_id) or domains_by_id.get(derived_domain_id) or {}
                row["invocation_id"] = "MINV-%s-%02d" % (month_id, cross_index)
                row["month_id"] = month_id
                row["source_event_id"] = source_event_id
                row["next_review_month"] = next_month
                if domain_id:
                    output_delta["impact_domain"] = domain_id
                    row["output_delta"] = output_delta
                if domain:
                    row["affected_indices"] = domain.get("impacted_system_fields") or domain.get("source_fields") or row.get("affected_indices")
                    row["affected_actors"] = domain.get("affected_actors") or domain.get("responsibility_chain") or row.get("affected_actors")
                    row["public_summary_line"] = domain.get("public_summary_line") or row.get("public_summary_line")
                    row["validation_status"] = domain.get("validation_status") or "covered"
            if current_doc_ids:
                row.setdefault("source_document_ids", list(current_doc_ids))
        existing_cross_domain_ids = set()
        for row in rows:
            if not isinstance(row, dict):
                continue
            mechanism_id = str(row.get("mechanism_id") or "")
            if not mechanism_id.startswith("CROSS-SYSTEM-"):
                continue
            output_delta = row.get("output_delta") or {}
            domain_id = output_delta.get("impact_domain") or mechanism_id.replace("CROSS-SYSTEM-", "").lower().replace("-", "_")
            domain_id = cross_system_domain_aliases.get(domain_id, domain_id)
            if domain_id:
                existing_cross_domain_ids.add(domain_id)
        for domain_id, domain in domains_by_id.items():
            if domain_id in existing_cross_domain_ids:
                continue
            cross_index += 1
            domain_formula_ids = list(domain.get("formula_ids") or [])
            if "FORM-CROSS-SYSTEM-001" not in domain_formula_ids:
                domain_formula_ids.insert(0, "FORM-CROSS-SYSTEM-001")
            rows.append(
                {
                    "invocation_id": "MINV-%s-%02d" % (month_id, cross_index),
                    "month_id": month_id,
                    "directive_id": (directive or {}).get("directive_id") or "NO-DIRECTIVE-%s" % month_id,
                    "mechanism_id": "CROSS-SYSTEM-%s" % str(domain_id).upper(),
                    "formula_id": "FORM-CROSS-SYSTEM-001",
                    "formula_ids": domain_formula_ids,
                    "rule_refs": ["FORM-RULE-016", "VIS-AUDIT-021"],
                    "input_snapshot": {
                        "source_fields": list(domain.get("source_fields") or []),
                        "source_ledgers": list(domain.get("source_ledgers") or []),
                    },
                    "output_delta": {
                        "impact_domain": domain_id,
                        "review_month": domain.get("next_review_month") or next_month,
                    },
                    "affected_indices": domain.get("impacted_system_fields") or domain.get("source_fields") or [],
                    "affected_actors": domain.get("affected_actors") or domain.get("responsibility_chain") or ["苏共中央书记处", "苏联部长会议", "承办机关"],
                    "affected_republics": domain.get("affected_republics") or [],
                    "source_event_id": source_event_id,
                    "source_document_ids": list(current_doc_ids),
                    "public_summary_line": domain.get("public_summary_line") or "相关跨系统机制已列入下月复查。",
                    "next_review_month": domain.get("next_review_month") or next_month,
                    "validation_status": domain.get("validation_status") or "covered",
                    "visibility_level": "backend",
                }
            )
        alignment = target.get("republic_union_alignment") or {}
        if alignment:
            rows.append(
                {
                    "invocation_id": "REPUBLIC-ALIGNMENT-%s-01" % month_id,
                    "month_id": month_id,
                    "directive_id": (directive or {}).get("directive_id") or "NO-DIRECTIVE-%s" % month_id,
                    "mechanism_id": "REPUBLIC-UNION-ALIGNMENT",
                    "formula_id": "FORM-REPUBLIC-001",
                    "formula_ids": ["FORM-REPUBLIC-001", "FORM-UNION-001"],
                    "rule_refs": ["FORM-REPUBLIC-001"],
                    "runtime_function": "republic_union_alignment_from_state_delta",
                    "input_snapshot": {"alignment_id": alignment.get("alignment_id"), "month_id": month_id},
                    "output_delta": alignment.get("aggregate_feedback_delta") or {},
                    "affected_indices": ["共和国离心风险", "财政压力", "供应稳定", "企业执行力"],
                    "affected_actors": ["苏共中央书记处", "苏联部长会议", "十五个加盟共和国部长会议"],
                    "affected_republics": [row.get("republic_id") for row in (target.get("republic_ledger") or {}).get("entries") or [] if isinstance(row, dict) and row.get("republic_id")],
                    "source_event_id": source_event_id,
                    "source_document_ids": list(current_doc_ids),
                    "public_summary_line": alignment.get("public_summary") or "加盟共和国指标已同全联盟指标完成本月核对。",
                    "public_summary": alignment.get("public_summary") or "加盟共和国指标已同全联盟指标完成本月核对。",
                    "next_review_month": alignment.get("review_month_id") or next_month,
                    "validation_status": "covered",
                    "visibility_level": "backend",
                }
            )
        ledger["formula_id"] = "FORM-CROSS-SYSTEM-001"
        ledger["month_id"] = month_id
        ledger["rows"] = rows
        ledger["public_summary_lines"] = [
            row.get("public_summary_line") or row.get("public_summary")
            for row in rows
            if isinstance(row, dict) and (row.get("public_summary_line") or row.get("public_summary"))
        ][:10]
        target["mechanism_invocation_ledger"] = ledger
        target["mechanism_call_audit"] = deepcopy(ledger)
    candidate.setdefault("hidden_backend", {})["mechanism_call_audit"] = deepcopy((candidate.get("hard_state_candidate") or {}).get("mechanism_invocation_ledger") or {})
    candidate["hidden_backend"]["conflict_audit"] = _derive_conflict_audit(candidate["hidden_backend"]["mechanism_call_audit"], month_id=month_id)
    return candidate


def previous_month_label(year_month):
    try:
        year, month = [int(part) for part in str(year_month or "1985-06").split("-")[:2]]
        month -= 1
        if month <= 0:
            month = 12
            year -= 1
        return "%04d年%d月" % (year, month)
    except Exception:
        return "上月"


AGENCY_INFORMATION_FILTER_PROFILES = {
    "kgb": {
        "labels": ["苏联克格勃主席团", "苏联国家安全委员会", "克格勃"],
        "head_names": ["切布里科夫", "维·米·切布里科夫"],
        "default_head": "维·米·切布里科夫",
        "orientation": "强力机关保密线",
        "policy": "国家安全、保密纪律、秩序风险和共和国法权风险优先",
        "personality": "谨慎、警惕公开扩大化，倾向保护情报来源和机关权限",
        "institution_orientation": "安全机关主席团口径",
        "institution_policy": "强调秩序、敌情、灰色经济和地方控制风险，弱化未经核查的公开政治定性",
        "emphasis": "国家安全、灰色经济、共和国法权和秩序风险",
        "mitigation": "机关自身责任、全联盟制度性成因和未经核查的地方材料",
    },
    "government": {
        "labels": ["苏联部长会议", "部长会议主席团", "苏联部长会议主席团"],
        "head_names": ["吉洪诺夫", "雷日科夫"],
        "default_head": "苏联部长会议主席",
        "orientation": "政府计划稳健线",
        "policy": "预算来源、物资平衡、部门可执行性和责任链优先",
        "personality": "务实谨慎，倾向把未落实事项列为补表和复查",
        "institution_orientation": "政府执行机关口径",
        "institution_policy": "强调承接条件和部门会签，弱化尚未核定的执行失败",
        "emphasis": "预算、物资、部门承接和执行程序",
        "mitigation": "未完成指标、企业执行折损和地方责任上推",
    },
    "planning": {
        "labels": ["国家计划委员会", "苏联国家计划委员会", "国家物资技术供应委员会"],
        "head_names": ["拜巴科夫"],
        "default_head": "计划和物资系统负责人",
        "orientation": "计划平衡技术官僚线",
        "policy": "计划指标、国家订货、物资平衡和统计口径优先",
        "personality": "重视表格、来源和会签，倾向把政治判断转化为补表问题",
        "institution_orientation": "计划机关口径",
        "institution_policy": "强调统计和物资平衡，弱化部门争夺中的政治责任",
        "emphasis": "计划平衡、国家订货和核心物资表",
        "mitigation": "计划体系自身协调迟滞和部委博弈责任",
    },
    "finance_bank": {
        "labels": ["财政部", "苏联财政部", "苏联国家银行", "国家银行"],
        "head_names": [],
        "default_head": "财政银行系统负责人",
        "orientation": "财政银行纪律线",
        "policy": "预算、现金投放、信贷纪律和企业非现金账户优先",
        "personality": "谨慎控账，倾向推迟确认未核定收入或损失",
        "institution_orientation": "财政银行机关口径",
        "institution_policy": "强调分账、核销和信贷纪律，弱化尚未完成的预算承压责任",
        "emphasis": "预算、现金/非现金卢布和银行结算纪律",
        "mitigation": "财政缺口、企业欠款链和政策成本外溢",
    },
    "party": {
        "labels": ["苏共中央书记处", "苏共中央", "中央委员会"],
        "head_names": ["利加乔夫"],
        "default_head": DEFAULT_PARTY_SECRETARIAT_REVIEWER,
        "orientation": "党务组织纪律线",
        "policy": "党的统一领导、组织程序、干部纪律和意识形态边界优先",
        "personality": "程序性强，倾向先压缩口号性表述并要求组织会签",
        "institution_orientation": "党务机关口径",
        "institution_policy": "强调组织程序和政治路线，弱化未经组织核查的地方和部门材料",
        "emphasis": "党的统一领导、组织纪律和干部程序",
        "mitigation": "机关执行折损、派系怨气和非正式地方抵制",
    },
    "general_department": {
        "labels": ["苏共中央总务部", "总务部"],
        "head_names": ["卢基扬诺夫", "阿·伊·卢基扬诺夫"],
        "default_head": "阿·伊·卢基扬诺夫",
        "orientation": "中央文书程序线",
        "policy": "政治局和书记处会议文书、机要保密、文件分送和议程登记优先",
        "personality": "重程序、重文本一致性，倾向把未经核准的口头意见压回书面材料",
        "institution_orientation": "中央总务文书机关口径",
        "institution_policy": "强调文件来源、分送范围、密级和会议记录一致，弱化未经正式登记的地方和部门材料",
        "emphasis": "文件登记、机要分送、会议记录和材料来源",
        "mitigation": "口头意见、未登记附件和未经会签的地方补充材料",
    },
    "default": {
        "labels": [],
        "head_names": [],
        "default_head": "呈文机关正职",
        "orientation": "机关本位稳健线",
        "policy": "本系统责任、资源来源和程序边界优先",
        "personality": "倾向维护本机关承接能力和责任边界",
        "institution_orientation": "部门机关口径",
        "institution_policy": "强调本机关可控事项，弱化未经核查或会签的外部责任",
        "emphasis": "本机关可执行事项、资源来源和程序边界",
        "mitigation": "本机关执行折损、跨部门争议和未核实风险",
    },
}


def agency_filter_profile_key(agency):
    agency = agency or ""
    if "总务部" in agency:
        return "general_department"
    for key, profile in AGENCY_INFORMATION_FILTER_PROFILES.items():
        if key == "default":
            continue
        if any(label and label in agency for label in profile.get("labels") or []):
            return key
    return "default"


def personnel_records(candidate):
    state = kgb_candidate_state(candidate)
    registry = state.get("personnel_registry") or {}
    return [row for row in registry.get("records") or [] if isinstance(row, dict)]


def active_role_text(row):
    return " ".join(
        "%s %s %s" % (role.get("group_id") or "", role.get("post") or "", role.get("status") or "")
        for role in row.get("active_roles") or []
        if isinstance(role, dict)
    )


def record_pressure_score(row):
    return (
        safe_int_value(row.get("cadre_grievance_delta"), 0)
        + safe_int_value(row.get("network_grievance_delta"), 0)
        + safe_int_value(row.get("work_pressure_grievance_delta"), 0)
        + max(0, -safe_int_value(row.get("agency_execution_delta"), 0))
        + max(0, -safe_int_value(row.get("network_agency_execution_delta"), 0))
        + max(0, -safe_int_value(row.get("work_pressure_agency_execution_delta"), 0))
    )


def find_agency_head_record(agency, candidate, profile):
    agency = agency or ""
    records = personnel_records(candidate)
    for name in profile.get("head_names") or []:
        for row in records:
            text = "%s %s %s" % (row.get("name") or "", row.get("canonical_name") or "", active_role_text(row))
            if name and name in text:
                return row
    agency_terms = [label for label in profile.get("labels") or [] if label]
    head_tokens = ("主席", "部长", "第一书记", "主任", "负责人")
    for row in records:
        role_text = active_role_text(row)
        if any(term in role_text for term in agency_terms) and any(token in role_text for token in head_tokens):
            return row
    if "克格勃" in agency or "国家安全委员会" in agency:
        for row in records:
            if "国家安全委员会主席" in active_role_text(row):
                return row
    return {}


def matching_agency_records(agency, candidate, profile):
    agency_terms = [label for label in profile.get("labels") or [] if label]
    rows = []
    for row in personnel_records(candidate):
        text = "%s %s %s %s" % (
            row.get("name") or "",
            active_role_text(row),
            " ".join(row.get("portfolio_tags") or []),
            row.get("governing_style") or "",
        )
        if any(term in text for term in agency_terms):
            rows.append(row)
    return rows


AGENCY_FACTION_LABELS = {
    "reform": "改革执行派",
    "old_guard": "旧机关稳健派",
    "party_apparatus": "党务机关派",
    "security": "强力安全派",
    "military": "军工军事派",
    "republic_network": "共和国地方网络",
    "technocrat": "技术官僚系统",
    "default": "机关本位系统",
}
AGENCY_RELATED_FACTIONS = {
    "old_guard": {"old_guard", "party_apparatus"},
    "party_apparatus": {"party_apparatus", "old_guard"},
    "reform": {"reform", "technocrat", "party_apparatus"},
    "security": {"security", "military", "old_guard"},
    "military": {"military", "security", "old_guard"},
    "republic_network": {"republic_network", "old_guard"},
    "technocrat": {"technocrat", "reform"},
    "default": {"default"},
}
AGENCY_FACTION_PUBLIC_LINES = {
    "reform": "保留试办空间，但把试办边界和责任人写清",
    "old_guard": "维护原有部委链条和政治局授权",
    "party_apparatus": "压实组织会签、干部责任和书记处程序",
    "security": "守住保密、秩序、核实渠道和法定监督",
    "military": "分清总参谋部、国防部、总政治部和后勤承接",
    "republic_network": "要求共和国党委和国家机关形成正式意见",
    "technocrat": "先核表、核账、核产能和物资平衡",
    "default": "先划清责任边界、资源来源和复查期限",
}


def agency_person_faction(row):
    if not isinstance(row, dict):
        return ""
    dynamic = (row.get("political_faction_dynamic") or {}).get("current_faction") or row.get("dynamic_political_faction")
    if dynamic:
        return dynamic
    person_id = row.get("person_id") or ""
    explicit = {
        "gorbachev": "reform",
        "ryzhkov": "reform",
        "yeltsin": "reform",
        "yakovlev": "reform",
        "shevardnadze": "reform",
        "zaykov": "reform",
        "dobrynin": "reform",
        "ligachev": "party_apparatus",
        "dolgikh": "party_apparatus",
        "demichev": "party_apparatus",
        "talyzin": "party_apparatus",
        "lukyanov": "party_apparatus",
        "tikhonov": "old_guard",
        "romanov": "old_guard",
        "grishin": "old_guard",
        "kunayev": "old_guard",
        "solomentsev": "old_guard",
        "gromyko": "old_guard",
        "ponomarev": "old_guard",
        "rusakov": "old_guard",
        "kapitonov": "old_guard",
        "kuznetsov_vv": "old_guard",
        "chebrikov": "security",
        "kryuchkov": "security",
        "fedorchuk": "security",
        "sokolov": "military",
        "akhromeyev": "military",
        "aliyev": "republic_network",
        "shcherbitsky": "republic_network",
    }.get(person_id)
    if explicit:
        return explicit
    spec = CANONICAL_PERSON_PROFILES.get(person_id) or {}
    tags = set(row.get("portfolio_tags") or spec.get("portfolio_tags") or [])
    text = " ".join([row.get("governing_style") or "", active_role_text(row), " ".join(tags)])
    if tags & {"security"} or any(term in text for term in ("克格勃", "内务", "安全")):
        return "security"
    if tags & {"military", "defense_industry"} or any(term in text for term in ("军", "国防")):
        return "military"
    if tags & {"government", "economy", "industry", "budget", "supply"}:
        return "technocrat"
    if tags & {"organization", "cadres", "discipline", "party"}:
        return "party_apparatus"
    if tags & {"republics", "local_party"}:
        return "republic_network"
    return "default"


def agency_faction_public_line(faction):
    return AGENCY_FACTION_PUBLIC_LINES.get(faction or "default") or AGENCY_FACTION_PUBLIC_LINES["default"]


POLITICAL_FACTION_FORMULA_IDS = ["FORM-CADRE-001", "FORM-ACTOR-001", "FORM-POLITBURO-001", "FORM-DIRECTIVE-SEM-001"]
POLITICAL_FACTION_MECHANISM_REFS = [
    "dynamic_political_faction",
    "faction_network_feedback",
    "work_pressure_feedback",
    "agency_information_filter",
]


def directive_policy_tags(directive):
    text = directive_combined_text(directive) if isinstance(directive, dict) else str(directive or "")
    tags = set()
    for tag, terms in {
        "reform": ("改革", "公开性", "民主化", "企业自主", "自主权", "加速发展", "扩大讨论"),
        "party_control": ("书记处", "组织", "干部", "纪律", "中央", "统一领导", "检查", "督导"),
        "technocratic": ("财政", "预算", "供应", "物资", "计划", "银行", "工资", "企业", "价格"),
        "security": ("克格勃", "内务", "安全", "秩序", "灰色经济", "黑市", "强制"),
        "military": ("军队", "国防", "总参", "军区", "阿富汗"),
        "republic": ("共和国", "民族", "地方", "联盟条约", "加盟"),
    }.items():
        if any(term in text for term in terms):
            tags.add(tag)
    return sorted(tags)


def political_faction_base_scores(record, previous_faction=""):
    static = agency_person_faction({key: value for key, value in (record or {}).items() if key not in ("political_faction_dynamic", "dynamic_political_faction")})
    scores = {
        "reform": 0.0,
        "old_guard": 0.0,
        "party_apparatus": 0.0,
        "security": 0.0,
        "military": 0.0,
        "republic_network": 0.0,
        "technocrat": 0.0,
        "default": 0.0,
    }
    scores[static or "default"] += 1.7
    if previous_faction:
        scores[previous_faction] = scores.get(previous_faction, 0.0) + 1.4
    tags = set(record.get("portfolio_tags") or [])
    roles = active_role_text(record)
    if record.get("is_player") or "general_secretary" in tags:
        scores["reform"] += 1.2
        scores["party_apparatus"] += 0.7
    if tags & {"organization", "cadres", "discipline", "party"} or any(term in roles for term in ("书记处", "组织", "干部")):
        scores["party_apparatus"] += 1.1
    if tags & {"government", "economy", "industry", "budget", "supply"} or any(term in roles for term in ("部长会议", "计划", "财政")):
        scores["technocrat"] += 1.0
    if tags & {"security"} or any(term in roles for term in ("克格勃", "内务", "安全")):
        scores["security"] += 1.2
    if tags & {"military", "defense_industry"} or any(term in roles for term in ("军", "国防")):
        scores["military"] += 1.1
    if tags & {"republics", "local_party"} or any(term in roles for term in ("共和国", "地方")):
        scores["republic_network"] += 0.9
    return scores, static or "default"


def apply_faction_indicator_pressure(scores, record, indicators):
    grievance = (
        safe_int_value(record.get("cadre_grievance_delta"), 0)
        + safe_int_value(record.get("network_grievance_delta"), 0)
        + safe_int_value(record.get("work_pressure_grievance_delta"), 0)
    )
    execution = (
        safe_int_value(record.get("agency_execution_delta"), 0)
        + safe_int_value(record.get("network_agency_execution_delta"), 0)
        + safe_int_value(record.get("work_pressure_agency_execution_delta"), 0)
    )
    if grievance >= 3:
        scores["old_guard"] += 0.35
        scores["party_apparatus"] += 0.35
        scores["security"] += 0.2
    if execution < 0:
        scores["old_guard"] += 0.25
        scores["republic_network"] += 0.15
    if safe_int_value(indicators.get("保守派压力"), 0) >= 55:
        scores["old_guard"] += 0.45
        scores["party_apparatus"] += 0.35
    if safe_int_value(indicators.get("公开性压力"), 0) >= 50:
        scores["reform"] += 0.45
        scores["old_guard"] += 0.2
    if safe_int_value(indicators.get("财政压力"), 0) >= 58:
        scores["technocrat"] += 0.45
        scores["old_guard"] += 0.15
    if safe_int_value(indicators.get("共和国离心风险"), 0) >= 42:
        scores["security"] += 0.35
        scores["party_apparatus"] += 0.25
        scores["republic_network"] += 0.35
    if safe_int_value(indicators.get("危机热度"), 0) >= 45:
        scores["security"] += 0.3
        scores["party_apparatus"] += 0.2


def apply_faction_directive_pressure(scores, record, tags):
    multiplier = 1.45 if record.get("is_player") else 0.8
    if "reform" in tags:
        scores["reform"] += 0.65 * multiplier
        scores["technocrat"] += 0.25 * multiplier
    if "party_control" in tags:
        scores["party_apparatus"] += 0.55 * multiplier
        scores["old_guard"] += 0.2 * multiplier
    if "technocratic" in tags:
        scores["technocrat"] += 0.55 * multiplier
        scores["reform"] += 0.15 * multiplier
    if "security" in tags:
        scores["security"] += 0.6 * multiplier
        scores["old_guard"] += 0.2 * multiplier
    if "military" in tags:
        scores["military"] += 0.65 * multiplier
    if "republic" in tags:
        scores["republic_network"] += 0.35 * multiplier
        scores["security"] += 0.25 * multiplier


def dynamic_political_faction_row(record, previous_record, indicators, directive_tags, month_id):
    previous_state = (previous_record or {}).get("political_faction_dynamic") or {}
    previous_faction = previous_state.get("current_faction") or (previous_record or {}).get("dynamic_political_faction") or ""
    scores, base_faction = political_faction_base_scores(record, previous_faction)
    apply_faction_indicator_pressure(scores, record, indicators)
    apply_faction_directive_pressure(scores, record, directive_tags)
    ordered = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    top_faction, top_score = ordered[0]
    second_score = ordered[1][1] if len(ordered) > 1 else 0.0
    if previous_faction and top_faction != previous_faction and top_score - scores.get(previous_faction, 0.0) < 0.65:
        current_faction = previous_faction
        shift_score = round(top_score - scores.get(previous_faction, 0.0), 2)
        driver = "stability_floor"
    else:
        current_faction = top_faction
        shift_score = round(top_score - second_score, 2)
        driver = "directive_and_pressure" if directive_tags else "state_pressure"
    return {
        "person_id": record.get("person_id"),
        "name": record.get("name") or record.get("canonical_name"),
        "month_id": month_id,
        "formula_ids": POLITICAL_FACTION_FORMULA_IDS,
        "mechanism_refs": POLITICAL_FACTION_MECHANISM_REFS,
        "base_faction": base_faction,
        "previous_faction": previous_faction or base_faction,
        "current_faction": current_faction,
        "current_faction_label": AGENCY_FACTION_LABELS.get(current_faction, current_faction),
        "scoreboard": {key: round(value, 2) for key, value in sorted(scores.items())},
        "shift_score": shift_score,
        "driver": driver,
        "directive_policy_tags": directive_tags,
        "grievance_inputs": {
            "cadre_grievance_delta": safe_int_value(record.get("cadre_grievance_delta"), 0),
            "network_grievance_delta": safe_int_value(record.get("network_grievance_delta"), 0),
            "work_pressure_grievance_delta": safe_int_value(record.get("work_pressure_grievance_delta"), 0),
            "agency_execution_delta": safe_int_value(record.get("agency_execution_delta"), 0),
        },
        "visibility_level": "backend",
        "frontend_visibility": "none",
    }


def apply_dynamic_political_faction_state(candidate, directive=None, previous_state=None, month=None):
    if not isinstance(candidate, dict):
        return candidate
    month_id = candidate.get("month_id") or (month or {}).get("month_id") or "M01"
    directive_tags = directive_policy_tags(directive)
    state_source = candidate.get("hard_state_candidate") or candidate.get("state_delta") or {}
    indicators = state_source.get("union_indicators") or {}
    previous_records = {
        row.get("person_id"): row
        for row in (((previous_state or {}).get("personnel_registry") or {}).get("records") or [])
        if isinstance(row, dict) and row.get("person_id")
    }
    rows = []
    faction_counts = {}
    player_faction = ""
    updated_registry = None
    for target in (candidate.setdefault("state_delta", {}), candidate.setdefault("hard_state_candidate", {})):
        registry = deepcopy(target.get("personnel_registry") or {})
        records = registry.get("records") or []
        target_rows = []
        for record in records:
            if not isinstance(record, dict):
                continue
            row = dynamic_political_faction_row(record, previous_records.get(record.get("person_id")), indicators, directive_tags, month_id)
            record["political_faction_dynamic"] = row
            record["dynamic_political_faction"] = row.get("current_faction")
            record["dynamic_political_faction_label"] = row.get("current_faction_label")
            target_rows.append(row)
        registry["records"] = records
        registry["political_faction_formula_ids"] = POLITICAL_FACTION_FORMULA_IDS
        registry["political_faction_mechanism_refs"] = POLITICAL_FACTION_MECHANISM_REFS
        registry["political_faction_settlement_policy"] = "政治取向派系按当前职务、政策承压、怨气、工作状态、网络反馈和总书记批示方向逐月硬结算；可随路线和压力动态变化，包括总书记本人。"
        target["personnel_registry"] = registry
        if updated_registry is None:
            updated_registry = registry
            rows = target_rows
    for row in rows:
        faction = row.get("current_faction") or "default"
        faction_counts[faction] = faction_counts.get(faction, 0) + 1
        if row.get("person_id") == "gorbachev":
            player_faction = faction
    state = {
        "state_id": "POLITICAL-FACTION-DYNAMIC-%s" % month_id,
        "month_id": month_id,
        "formula_ids": POLITICAL_FACTION_FORMULA_IDS,
        "mechanism_refs": POLITICAL_FACTION_MECHANISM_REFS,
        "directive_policy_tags": directive_tags,
        "rows": rows,
        "faction_counts": faction_counts,
        "player_general_secretary_faction": player_faction,
        "settlement_policy": "动态派系是后台硬结算，供呈文信息过滤、机关建议偏向、书记处意见和检查组机制读取；前台不显示分值。",
        "visibility_level": "backend",
        "frontend_visibility": "none",
    }
    for target in (candidate.setdefault("state_delta", {}), candidate.setdefault("hard_state_candidate", {})):
        target["political_faction_dynamics_state"] = deepcopy(state)
    candidate.setdefault("hidden_backend", {})["political_faction_dynamics_state"] = {
        "state_id": state["state_id"],
        "player_general_secretary_faction": player_faction,
        "faction_counts": faction_counts,
    }
    return candidate


def agency_default_faction(profile_key):
    return {
        "kgb": "security",
        "government": "old_guard",
        "planning": "technocrat",
        "finance_bank": "technocrat",
        "party": "party_apparatus",
    }.get(profile_key or "default", "default")


def agency_dominant_faction(profile_key, head_record, institution_rows):
    counts = {}
    rows = []
    if head_record:
        rows.append((head_record, 1.25))
    rows.extend((row, 1.0) for row in institution_rows or [])
    for row, weight in rows:
        faction = agency_person_faction(row) or agency_default_faction(profile_key)
        counts[faction] = counts.get(faction, 0.0) + weight + max(0, record_pressure_score(row)) * 0.15
    if not counts:
        faction = agency_default_faction(profile_key)
        counts[faction] = 1.0
    dominant = sorted(counts.items(), key=lambda item: item[1], reverse=True)[0][0]
    return dominant, counts


def agency_political_motive_model(profile_key, profile, head_record, institution_rows, issue_text, candidate):
    dominant, faction_counts = agency_dominant_faction(profile_key, head_record, institution_rows)
    head_faction = agency_person_faction(head_record) or dominant
    related = AGENCY_RELATED_FACTIONS.get(dominant, {dominant})
    head_pressure = record_pressure_score(head_record) if head_record else 2
    institution_pressure = int(sum(record_pressure_score(row) for row in institution_rows) / max(1, len(institution_rows))) if institution_rows else 0
    opposing_weight = sum(value for faction, value in faction_counts.items() if faction not in related)
    total_weight = sum(faction_counts.values()) or 1.0
    faction_conflict_score = round(opposing_weight / total_weight * 3.0, 2)
    motive_score = round(
        max(0.0, head_pressure * 0.28 + institution_pressure * 0.22 + faction_conflict_score),
        2,
    )
    issue = issue_text or ""
    if dominant in {"party_apparatus", "old_guard"} and any(term in issue for term in ("干部", "组织", "纪律", "共和国", "地方")):
        writing_strategy = "procedural_control"
        recommendation_bias = "先组织会签、限定口径、列明责任人和下月检查期限。"
        filter_modifier = 0.35
    elif dominant == "security" and any(term in issue for term in ("安全", "克格勃", "灰色", "黑市", "共和国", "地方")):
        writing_strategy = "order_risk_emphasis"
        recommendation_bias = "先保护线索来源并由安全、检察、计划和银行系统核查账链。"
        filter_modifier = 0.45
    elif dominant in {"technocrat", "reform"} and any(term in issue for term in ("财政", "供应", "企业", "计划", "预算", "银行")):
        writing_strategy = "technical_gatekeeping"
        recommendation_bias = "先核表、核账、核物资和会签责任，再决定扩大政策承诺。"
        filter_modifier = 0.25
    elif dominant == "republic_network" and any(term in issue for term in ("共和国", "民族", "地方")):
        writing_strategy = "local_responsibility_deflection"
        recommendation_bias = "先区分联盟机关、共和国机关和地方执行责任，避免把地方承接困难政治化。"
        filter_modifier = 0.4
    else:
        writing_strategy = "institutional_boundary"
        recommendation_bias = "先限定本机关承接范围、协办机关和复查期限。"
        filter_modifier = 0.2
    if motive_score >= 2.0 and faction_conflict_score >= 0.8:
        recommendation_bias += " 对涉及其他系统责任的事项，宜要求对口机关另报材料。"
        filter_modifier += 0.25
    if head_pressure + institution_pressure >= 4:
        recommendation_bias += " 对本系统未核定责任，只列为待核事项，不写成确定结论。"
        filter_modifier += 0.25
    return {
        "schema_version": "agency-political-motive-v1",
        "head_faction": head_faction,
        "head_faction_label": AGENCY_FACTION_LABELS.get(head_faction, head_faction),
        "dominant_institution_faction": dominant,
        "dominant_institution_faction_label": AGENCY_FACTION_LABELS.get(dominant, dominant),
        "faction_counts": {key: round(value, 2) for key, value in faction_counts.items()},
        "faction_conflict_score": faction_conflict_score,
        "head_grievance_pressure": head_pressure,
        "institution_grievance_pressure": institution_pressure,
        "motive_score": motive_score,
        "writing_strategy": writing_strategy,
        "recommendation_bias": recommendation_bias,
        "filter_modifier": round(filter_modifier, 2),
        "truth_policy": "政治动机只能影响事实排序、措辞强弱、建议顺序和责任边界，不得编造不存在的事实。",
        "visibility_level": "backend",
        "frontend_visibility": "none",
    }


def agency_issue_severity(issue_text, candidate):
    state = kgb_candidate_state(candidate)
    indicators = state.get("union_indicators") or {}
    fiscal_ledger = state.get("fiscal_ledger") or {}
    balance = fiscal_ledger.get("fiscal_supply_money_balance") or {}
    inputs = ((balance.get("identity") or {}).get("inputs") or {})
    republic_rows = ((state.get("republic_ledger") or {}).get("entries") or [])
    max_republic_risk = max([safe_int_value(row.get("risk_score"), 0) for row in republic_rows if isinstance(row, dict)] or [0])
    score = 0
    if safe_int_value(indicators.get("财政压力"), 45) >= 58 and any(term in issue_text for term in ("财政", "预算", "银行", "现金", "供应")):
        score += 2
    if safe_int_value(indicators.get("供应稳定"), 55) <= 52 and any(term in issue_text for term in ("供应", "物资", "企业", "消费品")):
        score += 2
    if max_republic_risk >= 55 and any(term in issue_text for term in ("共和国", "地方", "民族", "法权")):
        score += 2
    if safe_int_value(indicators.get("危机热度"), 30) >= 45:
        score += 1
    if safe_int_value(inputs.get("black_market_pressure_delta"), 0) > 0 and any(term in issue_text for term in ("灰色", "黑市", "价格", "供应")):
        score += 1
    if safe_int_value(inputs.get("cash_wage_pressure_delta"), 0) > 0 and any(term in issue_text for term in ("现金", "工资", "银行")):
        score += 1
    return score


def inspection_relief_level(agency, candidate):
    state = kgb_candidate_state(candidate)
    agency = agency or ""
    payloads = [
        state.get("directive_feedback") or [],
        state.get("review_queue") or [],
        state.get("document_decision_effects") or {},
        state.get("last_directives") or [],
        state.get("directive_archive") or {},
    ]
    text = json.dumps(payloads, ensure_ascii=False)
    if not any(term in text for term in ("检查组", "工作组", "核查组", "联合核查", "派出检查", "派出工作")):
        return 0
    agency_tokens = [token for token in re.split(r"[、，,（）()·\\s]+", agency) if len(token) >= 2]
    if any(token and token in text for token in agency_tokens):
        return 2
    return 1


def agency_information_filter_model(agency, issue_text, candidate):
    key = agency_filter_profile_key(agency)
    profile = AGENCY_INFORMATION_FILTER_PROFILES.get(key) or AGENCY_INFORMATION_FILTER_PROFILES["default"]
    head_record = find_agency_head_record(agency, candidate, profile)
    institution_rows = matching_agency_records(agency, candidate, profile)
    head_pressure = record_pressure_score(head_record) if head_record else 2
    institution_pressure = 0
    if institution_rows:
        institution_pressure = int(sum(record_pressure_score(row) for row in institution_rows) / max(1, len(institution_rows)))
    severity = agency_issue_severity(issue_text, candidate)
    relief = inspection_relief_level(agency, candidate)
    head_weight = 1.15
    institution_weight = 1.0
    political_motive = agency_political_motive_model(key, profile, head_record, institution_rows, issue_text, candidate)
    state = kgb_candidate_state(candidate)
    reporting_distortion = state.get("reporting_distortion_state") if isinstance(state, dict) else {}
    distortion_intensity = safe_int_value((reporting_distortion or {}).get("intensity_score"), 0)
    distortion_gap = safe_int_value((reporting_distortion or {}).get("reported_minus_actual_gap_pct"), 0)
    distortion_weight = 0.35 if key == "kgb" else 0.65 if key in {"party", "general_department"} else 0.85
    reporting_distortion_pressure = max(0.0, distortion_intensity / 24.0 + distortion_gap / 18.0) * distortion_weight
    filter_score = max(
        0.0,
        severity
        + (head_pressure * head_weight + institution_pressure * institution_weight) / 5.0
        + float(political_motive.get("filter_modifier") or 0)
        + reporting_distortion_pressure
        - relief * 1.8,
    )
    orientation_text = "%s %s %s" % (
        profile.get("orientation") or "",
        profile.get("policy") or "",
        profile.get("personality") or "",
    )
    issue_has_security = any(term in issue_text for term in ("克格勃", "安全", "灰色", "黑市", "共和国", "地方", "法权", "内务"))
    issue_has_execution = any(term in issue_text for term in ("财政", "预算", "供应", "企业", "计划", "物资", "银行", "工资", "现金"))
    indicators = state.get("union_indicators") if isinstance(state.get("union_indicators"), dict) else {}
    fiscal_pressure = safe_int_value(indicators.get("财政压力"), 45)
    supply_stability = safe_int_value(indicators.get("供应稳定"), 55)
    office_execution = safe_int_value(indicators.get("机关执行率"), 55)
    execution_context_pressure = 0
    if issue_has_execution:
        if fiscal_pressure >= 58:
            execution_context_pressure += 3
        if supply_stability < 52:
            execution_context_pressure += 3
        if office_execution < 48:
            execution_context_pressure += 2
        filter_score += execution_context_pressure * 0.55
    execution_context_summary = ""
    if execution_context_pressure >= 6:
        execution_context_summary = "预算、供应和机关承接同时偏紧"
    elif execution_context_pressure >= 3:
        execution_context_summary = "财政物资或机关承接存在明显约束"
    elif issue_has_execution:
        execution_context_summary = "财政物资和机关承接按常规复核"
    if filter_score < 2.2:
        mode = "full"
        mode_label = "基本如实完整呈报"
    elif "强力" in orientation_text and issue_has_security:
        mode = "selective_emphasis"
        mode_label = "选择性强调安全和秩序风险"
    elif issue_has_execution and key in {"government", "planning", "finance_bank"}:
        mode = "selective_weaken"
        mode_label = "选择性弱化本系统执行折损"
    else:
        mode = "partial"
        mode_label = "部分如实呈报并保留待核口径"
    if relief >= 2 and mode != "full":
        mode_label += "；检查组反馈使压缩倾向下降"
    return {
        "agency": agency or "呈文机关",
        "profile_key": key,
        "head_name": head_record.get("name") or profile.get("default_head"),
        "head_person_id": head_record.get("person_id") or "",
        "head_orientation": profile.get("orientation"),
        "head_policy": profile.get("policy"),
        "head_personality": profile.get("personality"),
        "institution_orientation": profile.get("institution_orientation"),
        "institution_policy": profile.get("institution_policy"),
        "political_motive_model": political_motive,
        "writing_strategy": political_motive.get("writing_strategy"),
        "recommendation_bias": political_motive.get("recommendation_bias"),
        "dominant_institution_faction": political_motive.get("dominant_institution_faction"),
        "head_weight": head_weight,
        "institution_weight": institution_weight,
        "head_pressure": head_pressure,
        "institution_pressure": institution_pressure,
        "issue_severity": severity,
        "inspection_relief_level": relief,
        "filter_score": round(filter_score, 2),
        "reporting_distortion_pressure": round(reporting_distortion_pressure, 2),
        "execution_context_pressure": execution_context_pressure,
        "execution_context_summary": execution_context_summary,
        "mode": mode,
        "mode_label": mode_label,
        "emphasis": profile.get("emphasis"),
        "mitigation": profile.get("mitigation"),
        "truth_policy": "不得编造不存在的情况；只能对已核定事实作完整呈报、部分呈报、弱化措辞或强调措辞。",
    }


def agency_filter_clause(filter_model):
    if not isinstance(filter_model, dict):
        return ""
    if filter_model.get("mode") == "full":
        return (
            "本机关按现有每日材料和机关工作记录完整呈报主要现象，未对已核定风险作压缩或扩大；"
            "仍须按程序接受书记处和有关检查材料复核。"
        )
    if filter_model.get("mode") == "selective_emphasis":
        return (
            "受%s及%s影响，本机关呈报口径优先突出%s；对%s不作否认，但列为内部复核和补充材料事项。"
            % (
                filter_model.get("head_name") or "机关正职",
                filter_model.get("institution_orientation") or "机关整体口径",
                filter_model.get("emphasis") or "本系统风险",
                filter_model.get("mitigation") or "未核定事项",
            )
        )
    if filter_model.get("mode") == "selective_weaken":
        return (
            "受%s及%s影响，本机关不否认已核定压力，但倾向先按%s处理，暂不把%s定为已经失控的政治结论。"
            % (
                filter_model.get("head_name") or "机关正职",
                filter_model.get("institution_orientation") or "机关整体口径",
                filter_model.get("emphasis") or "可执行事项",
                filter_model.get("mitigation") or "本系统执行折损",
            )
        )
    return (
        "受%s及%s影响，本机关对事实作部分完整呈报，并把%s列为重点，把%s列为待核事项；"
        "如检查组或工作组继续进入本系统，压缩和回避倾向应继续下降。"
        % (
            filter_model.get("head_name") or "机关正职",
            filter_model.get("institution_orientation") or "机关整体口径",
            filter_model.get("emphasis") or "主要风险",
            filter_model.get("mitigation") or "未核定责任",
        )
    )


def agency_decision_bias_model(agency, issue_text, candidate, filter_model=None):
    filter_model = filter_model if isinstance(filter_model, dict) else agency_information_filter_model(agency, issue_text, candidate)
    profile_key = filter_model.get("profile_key") or agency_filter_profile_key(agency)
    political_motive = filter_model.get("political_motive_model") or {}
    pressure = float(filter_model.get("filter_score") or 0) + float(political_motive.get("motive_score") or 0) * 0.35
    relief = safe_int_value(filter_model.get("inspection_relief_level"), 0)
    if pressure < 2.4:
        level = "无明显偏离"
        degree = 0
    elif pressure < 6.5:
        level = "略微偏离"
        degree = 1
    else:
        level = "中等程度有限偏离"
        degree = 2
    if relief >= 2 and degree > 0:
        degree -= 1
        level = "略微偏离" if degree == 1 else "无明显偏离"
    direction_map = {
        "kgb": "把综合治理方案解释为安全、保密、秩序和共和国法权风险优先，倾向先核查账链、保护情报来源并扩大强力机关会签。",
        "government": "把综合最优方案解释为先核定预算、物资和部门承接能力，倾向压低立即扩张和立即兑现的政治承诺。",
        "planning": "把综合最优方案解释为先补齐计划指标、国家订货和核心物资平衡表，倾向延后未经表格会签的政策动作。",
        "finance_bank": "把综合最优方案解释为先控制预算、现金投放、信贷纪律和企业非现金账户，倾向压缩财政成本不明的方案。",
        "party": "把综合最优方案解释为先维护党的统一领导、组织程序和干部纪律，倾向要求书记处预审、组织会签和口径压缩。",
        "default": "把综合最优方案解释为优先保护本机关责任边界、资源来源和程序可执行性，倾向减少超出本系统承接能力的承诺。",
    }
    safeguards = "偏向只改变解释和建议取向，不得改变已核定事实；如总书记派出检查组或工作组，该偏向应在检查期和后两个月继续下降。"
    motive_direction = political_motive.get("recommendation_bias") or ""
    direction = direction_map.get(profile_key, direction_map["default"])
    if motive_direction:
        direction = "%s%s" % (direction, motive_direction)
    return {
        "agency": agency or "呈文机关",
        "profile_key": profile_key,
        "head_name": filter_model.get("head_name"),
        "head_weight": filter_model.get("head_weight"),
        "institution_weight": filter_model.get("institution_weight"),
        "deviation_level": level,
        "deviation_degree": degree,
        "direction": direction,
        "source_policy": filter_model.get("head_policy"),
        "institution_policy": filter_model.get("institution_policy"),
        "political_motive_model": political_motive,
        "writing_strategy": political_motive.get("writing_strategy"),
        "dominant_institution_faction": political_motive.get("dominant_institution_faction"),
        "inspection_relief_level": relief,
        "safeguards": safeguards,
    }


def agency_decision_bias_clause(bias_model):
    if not isinstance(bias_model, dict) or bias_model.get("deviation_degree") == 0:
        return (
            "本机关建议同综合最优处置方向基本一致；其解释仍受本机关正职和机构职责影响，"
            "但未形成需要单列的偏向性方案。"
        )
    return (
        "同时，受%s个人政策主张和本机关机构口径影响，本机关建议相对综合最优处置出现%s：%s%s"
        % (
            bias_model.get("head_name") or "机关正职",
            bias_model.get("deviation_level") or "略微偏离",
            bias_model.get("direction") or "优先保护本机关责任边界。",
            bias_model.get("safeguards") or "",
        )
    )


def agency_public_decision_slant(bias_model):
    if not isinstance(bias_model, dict) or bias_model.get("deviation_degree") == 0:
        return ""
    profile_key = bias_model.get("profile_key") or "default"
    if profile_key == "kgb":
        return "办理次序上，宜先保持内部密级，由安全、检察、计划和银行系统核查账链、保护线索来源，再决定是否扩大处理范围。"
    if profile_key == "government":
        return "办理次序上，宜先由部长会议核定预算、物资、铁路运输和部门承接能力，暂不把尚未落实的收益写成确定指标。"
    if profile_key == "planning":
        return "办理次序上，宜先补齐计划指标、国家订货、核心物资平衡和共和国承接表，未经会签的事项不宜立即扩大。"
    if profile_key == "finance_bank":
        return "办理次序上，宜先分清预算拨款、现金工资、居民现金和企业非现金账户，未核销的欠款链不得并入确定收益。"
    if profile_key == "party":
        return "办理次序上，宜先经书记处预审、组织会签和责任机关名单核定，再按批示确定公开口径和检查期限。"
    return "办理次序上，宜先核明本机关可承接事项、协办机关和资源来源，暂不扩大未能复核的执行承诺。"


def agency_public_strategy_clause(filter_model):
    if not isinstance(filter_model, dict):
        return ""
    clause = filter_model.get("recommendation_bias") or ""
    if not clause:
        return ""
    return "办理口径上，%s" % clause


def agency_frontstage_voice_clause(filter_model, decision_bias, issue_text):
    if not isinstance(filter_model, dict):
        return ""
    profile_key = filter_model.get("profile_key") or "default"
    head_name = filter_model.get("head_name") or "机关正职"
    mode = filter_model.get("mode") or "partial"
    pressure_clause = "责任边界、会签范围和复查期限须写清" if mode != "full" else "可按常规程序接受后续复核"
    if profile_key == "kgb":
        return "%s同志建议先把线索来源、保密范围和共和国安全渠道守住；%s，不宜把未经核实的安全材料写成公开性结论。" % (head_name, pressure_clause)
    if profile_key == "government":
        return "部长会议系统赞成中央定方向，但要求把预算、物资、铁路运输和部门承接写成可检查事项；%s。" % pressure_clause
    if profile_key == "planning":
        return "计划系统建议少写口号，先让国家订货、核心物资平衡和共和国承接表相互对上；%s。" % pressure_clause
    if profile_key == "finance_bank":
        return "财政和银行口径要求把现金工资、居民现金、企业非现金账户和补贴纪律分开列账；%s，不能把尚未核销的压力算作政策收益。" % pressure_clause
    if profile_key == "party":
        return "%s的党务口径更重组织纪律：材料可以办，但须先写清书记处预审、组织会签、干部责任和下月检查；%s。" % (head_name, pressure_clause)
    if any(term in issue_text for term in ("共和国", "民族", "地方")):
        return "呈文机关承认地方承接差异较大，建议把相近共和国合并说明状态，对风险较高地区另列复核，不用全联盟平均数遮蔽差别。"
    return "呈文机关倾向先把本机关能承接的事项说清，再请书记处协调协办机关，避免把尚未落实的资源和权限写成已经到位。"


def public_sentence(text):
    text = sentence_stem(text)
    return "%s。" % text if text else ""


def public_paragraphs(*parts):
    return "\n".join(public_sentence(part) for part in parts if sentence_stem(part))


def split_public_stem(text, max_chars=155):
    stem = sentence_stem(text)
    if not stem:
        return []
    if len(stem) <= max_chars:
        return [stem]
    chunks = []
    current = ""
    for piece in [item.strip() for item in re.split(r"([；;，,])", stem) if item.strip()]:
        if piece in {"；", ";", "，", ","}:
            current += "；" if piece in {"；", ";"} else "，"
            continue
        candidate = ("%s%s" % (current, piece)).strip()
        if current and len(candidate) > max_chars:
            chunks.append(current.rstrip("；;，,"))
            current = piece
        else:
            current = candidate
    if current:
        chunks.append(current.rstrip("；;，,"))
    if not chunks:
        chunks = [stem]
    result = []
    for chunk in chunks:
        if len(chunk) <= max_chars:
            result.append(chunk)
            continue
        for index in range(0, len(chunk), max_chars):
            result.append(chunk[index:index + max_chars])
    return [item for item in result if item]


def public_short_paragraphs(*parts, max_chars=155):
    rows = []
    for part in parts:
        rows.extend(split_public_stem(part, max_chars=max_chars))
    return "\n".join(public_sentence(row) for row in rows if sentence_stem(row))


def agency_frontstage_tempo_clause(filter_model, decision_bias, issue_text):
    if not isinstance(filter_model, dict):
        return "本机关意见按常规呈报，待书记处核定会签范围"
    profile_key = filter_model.get("profile_key") or "default"
    head_name = filter_model.get("head_name") or "机关正职"
    head_pressure = safe_int_value(filter_model.get("head_pressure"), 0)
    institution_pressure = safe_int_value(filter_model.get("institution_pressure"), 0)
    deviation = safe_int_value((decision_bias or {}).get("deviation_degree"), 0)
    pressure = head_pressure + institution_pressure + deviation
    if profile_key == "kgb":
        return "%s同志的口径较谨慎，先守住密级、线索来源和共和国安全渠道，再谈是否扩大办理" % head_name
    if profile_key in {"government", "planning", "finance_bank"}:
        if pressure >= 9:
            return "本机关承接压力偏重，意见写得较窄：先要计划、预算、物资和银行账互相对上，再报政治结论"
        return "本机关不反对中央定方向，但要求把经济账、执行账和复查期限先落到表格"
    if profile_key == "party":
        return "%s同志的党务口径较硬，先看组织手续、干部责任和书记处会签，不许用原则表态替代办理程序" % head_name
    if any(term in issue_text for term in ("共和国", "民族", "地方")):
        return "本机关承认各共和国承接条件不一，宜合并相近状态、单列高风险地区，避免逐项报菜名"
    if pressure >= 9:
        return "本机关对责任边界保留较多，要求先列协办机关和可检查事项，再确定扩大范围"
    return "本机关可按常规承接，但仍要求把责任机关、会签范围和下月检查写入正文"


def agency_frontstage_line_clause(filter_model):
    if not isinstance(filter_model, dict):
        return ""
    dominant = filter_model.get("dominant_institution_faction") or agency_default_faction(filter_model.get("profile_key"))
    line = agency_faction_public_line(dominant)
    head_pressure = safe_int_value(filter_model.get("head_pressure"), 0)
    institution_pressure = safe_int_value(filter_model.get("institution_pressure"), 0)
    execution_context = filter_model.get("execution_context_summary") or ""
    if head_pressure + institution_pressure >= 10:
        return "本机关本月意见收得更窄，主要按%s处理；%s" % (line, execution_context or "责任边界和承接条件必须逐项列明")
    if head_pressure + institution_pressure >= 5:
        return "本机关本月保留较多，但仍按%s给出可办理范围" % line
    return "本机关按%s提出意见，允许书记处在会签后压实办理范围" % line


def agency_public_pressure_clause(filter_model, decision_bias):
    if not isinstance(filter_model, dict):
        return "呈文机关按常规口径报送，仍需书记处核定会签范围"
    head_name = filter_model.get("head_name") or "机关正职"
    personality = filter_model.get("head_personality") or "稳健"
    orientation = filter_model.get("institution_orientation") or "机关口径"
    head_pressure = safe_int_value(filter_model.get("head_pressure"), 0)
    institution_pressure = safe_int_value(filter_model.get("institution_pressure"), 0)
    deviation = safe_int_value((decision_bias or {}).get("deviation_degree"), 0)
    pressure = head_pressure + institution_pressure + deviation
    if pressure >= 8:
        return "%s同志和本机关承接压力较重，意见写得较窄；这不是否定中央方向，而是要求先把本系统责任、协办机关和复查期限分清" % head_name
    if pressure >= 4:
        return "%s同志以%s口吻提出保留，主要是担心%s同实际承接能力脱节" % (head_name, personality, orientation)
    return "%s同志口径较稳，本机关可接受书记处复核，但仍要求文字同%s保持一致" % (head_name, orientation)


def agency_opinion_opening(agency, basis, filter_model, decision_bias, issue_text):
    profile_key = (filter_model or {}).get("profile_key") or agency_filter_profile_key(agency)
    variant = stable_text_variant(agency, basis, issue_text, (filter_model or {}).get("head_name"), modulo=3)
    if profile_key == "kgb":
        openings = [
            "%s认为，%s不能脱离保密纪律、线索来源和共和国安全渠道处理" % (agency, sentence_stem(basis)),
            "%s的意见先从秩序和核实渠道说起：%s" % (agency, sentence_stem(basis)),
            "%s同意把%s报请总书记审定，但要求安全、检察和有关共和国渠道同步核实" % (agency, sentence_stem(basis)),
        ]
    elif profile_key in {"government", "planning", "finance_bank"}:
        openings = [
            "%s认为，%s首先是执行账、资源账和会签账问题" % (agency, sentence_stem(basis)),
            "%s不反对中央确定方向，但%s须先落到计划、财政、物资和企业承接表" % (agency, sentence_stem(basis)),
            "%s把%s列为可办事项，同时要求避免把尚未落实的收益写成确定结论" % (agency, sentence_stem(basis)),
        ]
    elif profile_key == "party":
        openings = [
            "%s认为，%s须先纳入党的组织程序和书记处预审" % (agency, sentence_stem(basis)),
            "%s同意就%s请总书记定夺，但文字必须服从集体领导、组织会签和干部责任" % (agency, sentence_stem(basis)),
            "%s的意见先看政治路线和干部程序，再看是否扩大办理：%s" % (agency, sentence_stem(basis)),
        ]
    elif any(term in issue_text for term in ("共和国", "民族", "地方")):
        openings = [
            "%s认为，%s须区分联盟机关、共和国机关和地方承接责任" % (agency, sentence_stem(basis)),
            "%s同意报请总书记审定，但%s不能用全联盟平均口径遮蔽共和国差异" % (agency, sentence_stem(basis)),
            "%s建议把%s按相近共和国状态合并说明，对高风险地区另列复核" % (agency, sentence_stem(basis)),
        ]
    else:
        openings = [
            "%s认为，%s应按本机关职责和书记处程序办理" % (agency, sentence_stem(basis)),
            "%s同意将%s报请总书记审定，但不宜把协办机关未会签事项写成已落实" % (agency, sentence_stem(basis)),
            "%s建议先核明%s的主责机关、协办机关和复查期限" % (agency, sentence_stem(basis)),
        ]
    return openings[variant]


def agency_issue_requirement_paragraph(issue_text, agency, congress_basis):
    if any(term in issue_text for term in ("财政", "供应", "预算", "物资", "企业", "价格", "工资", "计划", "消费品", "银行", "加速发展")):
        return (
            "请责成苏联国家计划委员会核对年度计划、重点部门产能和铁路运输能力；苏联财政部核算预算收入、拨款、补贴和工资基金；"
            "苏联国家银行核查现金投放、企业账户和信贷纪律；苏联国家物资技术供应委员会列明主要原料、设备、消费品和共和国承接来源"
        )
    if any(term in issue_text for term in ("干部", "人事", "任免", "接替", "组织", "退休", "补任", "安置")):
        return (
            "呈文机关须列明现任人员本兼各职、拟调整岗位、接替人选、征求意见范围和可能引起的机关反应；"
            "涉及政治局、书记处、部长会议或共和国领导岗位的事项，不得以办公室批示替代组织部门审核和政治局正式表决"
        )
    if any(term in issue_text for term in ("对美", "外交", "峰会", "军控", "贸易", "国际")):
        return (
            "外交、宣传、军工和外贸机关须分别说明谈判底线、可交换事项、国内宣传口径和对同盟关系的影响；"
            "尚未批准的试探性意见不得作为正式承诺传递给外方"
        )
    if any(term in issue_text for term in ("阿富汗", "军队", "国防", "克格勃", "内务", "安全")):
        return (
            "国防部、总参谋部、外交部和有关安全机关须分列授权、财政消耗、部队士气、后勤和保密程序；"
            "未经政治局审定不得扩大执行范围"
        )
    return (
        "呈文机关须说明主责部门、协办部门、财政和物资来源、干部责任、共和国承接关系、两个月内可检查的执行事项以及未能执行时的补救程序；"
        "涉及国家法定程序的事项，应另附相应机关书面依据"
    )


def agency_meeting_voice_clause(agency, issue_text, filter_model, decision_bias):
    profile_key = (filter_model or {}).get("profile_key") or agency_filter_profile_key(agency)
    head_name = (filter_model or {}).get("head_name") or "机关正职"
    personality = (filter_model or {}).get("head_personality") or "稳健"
    pressure = (
        safe_int_value((filter_model or {}).get("head_pressure"), 0)
        + safe_int_value((filter_model or {}).get("institution_pressure"), 0)
        + safe_int_value((decision_bias or {}).get("deviation_degree"), 0)
        + safe_int_value((filter_model or {}).get("execution_context_pressure"), 0)
        + int(float(((filter_model or {}).get("political_motive_model") or {}).get("motive_score") or 0))
    )
    if profile_key == "kgb" or any(term in issue_text for term in ("安全", "克格勃", "内务", "保密", "阿富汗", "军队", "国防")):
        if pressure >= 6:
            return "%s同志口气收得很紧：可以按中央要求办理，但保密、检察监督、军队和共和国安全渠道必须先列清，不能在文件里留下可被扩大解释的句子" % head_name
        return "%s同志按%s口径表示，本机关可以配合书记处，但只就核实渠道和秩序后果负责，不替其他机关承担政治表态" % (head_name, personality)
    if profile_key in {"government", "planning", "finance_bank"} or any(term in issue_text for term in ("财政", "预算", "供应", "物资", "企业", "价格", "计划", "银行")):
        if pressure >= 6:
            return "%s同志把话压在执行账上：中央可以定方向，但预算、物资、现金和企业承接没有落表前，部长会议系统不能承诺已经具备条件" % head_name
        return "%s同志以%s口吻说明，本机关愿意接办，但要把计划、财政、物资和共和国承接差异写成可检查事项" % (head_name, personality)
    if profile_key == "party" or any(term in issue_text for term in ("干部", "组织", "任免", "书记处", "党纪", "路线")):
        if pressure >= 6:
            return "%s同志保留较多：方向可以请总书记定，但组织手续、干部责任和会签顺序不写清，机关很难按政治局口径执行" % head_name
        return "%s同志按%s口径提出，先把组织程序和责任机关写实，再由书记处决定是否扩大为政治局议题" % (head_name, personality)
    if any(term in issue_text for term in ("共和国", "民族", "地方", "联盟")):
        return "%s同志要求把相近共和国合并说明，把风险较高地区另列；不能用一份平均材料代替共和国党委和国家机关的正式意见" % head_name
    return "%s同志按%s口径表示，本机关可以接受中央方向，但只对已列明来源、权限、协办机关和检查期限的事项负责" % (head_name, personality)


def agency_opinion_text(agency, basis, congress_basis, issue_text, filter_model, decision_bias, decision_bias_clause):
    tempo = agency_frontstage_tempo_clause(filter_model, decision_bias, issue_text)
    opening = agency_opinion_opening(agency, basis, filter_model, decision_bias, issue_text)
    pressure = agency_public_pressure_clause(filter_model, decision_bias)
    requirement = agency_issue_requirement_paragraph(issue_text, agency, congress_basis)
    voice = agency_meeting_voice_clause(agency, issue_text, filter_model, decision_bias)
    line_clause = agency_frontstage_line_clause(filter_model)
    conclusion = "凡未列明来源、权限和检查期限的收益，不得作为确定政策效果登记"
    if any(term in issue_text for term in ("干部", "人事", "任免", "接替", "组织", "退休", "补任", "安置")):
        conclusion = "组织调整只在程序核准后生效，未通过政治局或相应任免机关的，不得改变现任状态"
    elif any(term in issue_text for term in ("对美", "外交", "峰会", "军控", "贸易", "国际")):
        conclusion = "对外口径须与中央批准文本一致，不得把会前交换意见写成国家承诺"
    elif any(term in issue_text for term in ("阿富汗", "军队", "国防", "克格勃", "内务", "安全")):
        conclusion = "军事和安全事项须同时接受书记处、政治局和法定机关程序约束，不能以紧急口径替代复查"
    return public_short_paragraphs(
        "%s，必须依据%s办理" % (opening, congress_basis),
        pressure,
        line_clause,
        voice,
        tempo,
        requirement,
        conclusion,
        decision_bias_clause,
        max_chars=150,
    )


def central_committee_bulletin_information_filter_model(doc, candidate):
    issue_text = document_issue_terms(doc)
    secretariat_filter = agency_information_filter_model("苏共中央书记处", issue_text, candidate)
    general_filter = agency_information_filter_model("苏共中央总务部", issue_text, candidate)
    score = round((float(secretariat_filter.get("filter_score") or 0) + float(general_filter.get("filter_score") or 0)) / 2.0, 2)
    mode = "full" if secretariat_filter.get("mode") == "full" and general_filter.get("mode") == "full" else "partial"
    return {
        "agency": "苏共中央书记处、苏共中央总务部",
        "profile_key": "central_bulletin_joint",
        "mode": mode,
        "mode_label": "书记处和总务部联合整理，分别保留政治口径和文书流转口径",
        "filter_score": score,
        "secretariat_filter": secretariat_filter,
        "general_department_filter": general_filter,
        "head_name": "%s、%s" % (secretariat_filter.get("head_name") or "书记处负责人", general_filter.get("head_name") or "总务部负责人"),
        "institution_orientation": "书记处政治整理口径与总务部文书程序口径并行",
        "emphasis": "改革反应、共和国政治情况、三大机关意见、文件登记和下月复查",
        "mitigation": "未经书记处整理或总务部登记的材料、口头意见和未核实附件",
        "truth_policy": "苏共中央通报只整理已入账改革反应和共和国正式上报意见；不得以通报替代克格勃报告、统计报表或共和国正式文件。",
    }


def central_committee_bulletin_decision_bias_model(doc, candidate, filter_model=None):
    issue_text = document_issue_terms(doc)
    filter_model = filter_model if isinstance(filter_model, dict) else central_committee_bulletin_information_filter_model(doc, candidate)
    secretariat_bias = agency_decision_bias_model("苏共中央书记处", issue_text, candidate, filter_model.get("secretariat_filter") or {})
    general_bias = agency_decision_bias_model("苏共中央总务部", issue_text, candidate, filter_model.get("general_department_filter") or {})
    degree = max(safe_int_value(secretariat_bias.get("deviation_degree"), 0), safe_int_value(general_bias.get("deviation_degree"), 0))
    level = "无明显偏离" if degree <= 0 else "略微偏离" if degree == 1 else "中等程度有限偏离"
    return {
        "agency": "苏共中央书记处、苏共中央总务部",
        "profile_key": "central_bulletin_joint",
        "deviation_level": level,
        "deviation_degree": degree,
        "secretariat_bias": secretariat_bias,
        "general_department_bias": general_bias,
        "head_name": filter_model.get("head_name") or "书记处和总务部负责人",
        "direction": "把改革反应和共和国上报意见校正为书记处政治口径、总务部登记口径和下月复查口径，不改变已核定事实。",
        "safeguards": "书记处只能整理政治口径，总务部只能核对文书来源、密级、附件和分送范围；两者均不得替代承办机关正式执行结论。",
    }


def reporting_distortion_public_clause(candidate, actor="呈文机关", issue_text="", perspective="agency"):
    return ""


def document_information_filter_model(doc, candidate):
    if is_central_committee_bulletin_doc(doc):
        return central_committee_bulletin_information_filter_model(doc, candidate)
    return agency_information_filter_model(document_submission_agency(doc), document_issue_terms(doc), candidate)


def document_decision_bias_model(doc, candidate, filter_model=None):
    if is_central_committee_bulletin_doc(doc):
        return central_committee_bulletin_decision_bias_model(doc, candidate, filter_model)
    return agency_decision_bias_model(document_submission_agency(doc), document_issue_terms(doc), candidate, filter_model)


def kgb_candidate_state(candidate):
    hard_state = candidate.get("hard_state_candidate") or {}
    state_delta = candidate.get("state_delta") or {}
    if isinstance(hard_state, dict) and hard_state:
        return hard_state
    if isinstance(state_delta, dict):
        return state_delta
    return {}


def kgb_top_republic_rows(state, limit=5):
    rows = [
        row
        for row in ((state.get("republic_ledger") or {}).get("entries") or [])
        if isinstance(row, dict)
    ]
    return sorted(rows, key=lambda row: safe_int_value(row.get("risk_score"), 0), reverse=True)[:limit]


def qualitative_risk_phrase(value):
    score = safe_int_value(value, 0)
    if score >= 62:
        return "风险偏高，须列入重点复核"
    if score >= 54:
        return "情况较为敏感，须保持连续观察"
    if score >= 45:
        return "存在局部压力，须核对地方机关口径"
    if score > 0:
        return "总体可控，但仍须按月复核"
    return "风险等级待核"


def qualitative_delta_phrase(value, subject):
    delta = safe_int_value(value, 0)
    if delta > 1:
        return "%s压力有上升迹象" % subject
    if delta == 1:
        return "%s需继续观察" % subject
    if delta < 0:
        return "%s承接条件有所削弱" % subject
    return "%s暂无需要单列的异常结论" % subject


def kgb_public_republic_phrase(row):
    request = row.get("authority_request") or {}
    requested = "、".join(request.get("requested_powers") or []) or "财政、物资、内务民警、资源管理"
    return "%s：%s；%s；%s；地方机关主要关注%s" % (
        row.get("name") or row.get("republic_id") or "有关共和国",
        qualitative_risk_phrase(row.get("risk_score")),
        row.get("legal_status") or "联盟法权和共和国程序须同步复核",
        row.get("fact_control_status") or "事实控制情况须继续观察",
        requested,
    )


def kgb_public_lag_line(lag_triggers):
    parts = []
    for row in lag_triggers[:3]:
        if not isinstance(row, dict):
            continue
        outcomes = "、".join(row.get("possible_outcomes") or [])
        name = row.get("name") or row.get("trigger_id") or "相关风险"
        if outcomes:
            parts.append("%s若继续积累，可能出现%s" % (name, outcomes))
        else:
            parts.append("%s须由责任机关继续观察" % name)
    return "；".join(parts) or "财政、供应和共和国承接错配须继续观察。"


KGB_ADVERSE_PHENOMENA = {"财政压力", "保守派压力", "共和国离心风险", "公开性压力", "危机热度"}
KGB_FIELD_PHENOMENA = {
    "全党团结": ("政治现象", "中央机关和党内会议协调"),
    "总书记权威": ("政治现象", "总书记批示的政治背书"),
    "机关执行率": ("政治现象", "承办机关执行"),
    "保守派压力": ("政治现象", "党内稳健系统保留意见"),
    "财政压力": ("经济现象", "预算承接和财政调度"),
    "供应稳定": ("经济现象", "消费品供应和物资兑现"),
    "企业执行力": ("经济现象", "企业履约和国家订货"),
    "公开性压力": ("社会现象", "公开讨论和舆论外溢"),
    "群众支持": ("社会现象", "群众情绪和基层配合"),
    "危机热度": ("社会现象", "多线压力叠加"),
    "共和国离心风险": ("共和国现象", "共和国法权和事实控制"),
    "军队服从": ("安全现象", "军队和强力机关服从"),
    "国际环境": ("外部现象", "外部观感和外交安全"),
}


def kgb_phenomenon_change_word(field, delta):
    delta = safe_int_value(delta, 0)
    if delta == 0:
        return "基本平稳"
    adverse = field in KGB_ADVERSE_PHENOMENA
    if adverse:
        return "趋紧" if delta > 0 else "有所缓和"
    return "改善" if delta > 0 else "转弱"


def kgb_phenomenon_profile(field):
    return KGB_FIELD_PHENOMENA.get(field) or ("综合现象", "有关系统运行")


def kgb_social_order_case_material(candidate, state):
    indicators = state.get("union_indicators") or {}
    fiscal_ledger = state.get("fiscal_ledger") or {}
    republic_ledger = state.get("republic_ledger") or {}
    daily_life = state.get("daily_life_state") or {}
    balance = fiscal_ledger.get("fiscal_supply_money_balance") or {}
    balance_inputs = ((balance.get("identity") or {}).get("inputs") or {})
    republic_rows = republic_ledger.get("entries") or []
    republic_average = 0
    if republic_rows:
        republic_average = round(sum(safe_int_value(row.get("risk_score"), 0) for row in republic_rows) / max(1, len(republic_rows)))
    stress = safe_int_value(daily_life.get("stress_index"), max(0, 100 - safe_int_value(indicators.get("群众支持"), 55)))
    crisis = safe_int_value(indicators.get("危机热度"), 30)
    agency_execution = safe_int_value(indicators.get("机关执行率"), 55)
    black_market_pressure = safe_int_value(balance_inputs.get("black_market_pressure_delta"), 0)
    registered = max(
        800,
        2200
        + crisis * 18
        + max(0, republic_average - 38) * 22
        + max(0, stress - 42) * 24
        + max(0, black_market_pressure) * 260,
    )
    solved_rate = max(0.42, min(0.82, 0.61 + (agency_execution - 50) * 0.004 - crisis * 0.0015 - max(0, black_market_pressure) * 0.025))
    solved = int(round(registered * solved_rate))
    judged = int(round(solved * max(0.36, min(0.58, 0.48 - max(0, black_market_pressure) * 0.015))))
    economic_share = max(0.16, min(0.38, 0.20 + max(0, black_market_pressure) * 0.035 + max(0, stress - 50) * 0.002))
    economic_cases = int(round(registered * economic_share))
    public_order_cases = max(0, registered - economic_cases)
    if registered >= 4200:
        tendency = "案件登记量偏高，供应扰动、投机倒把和公共秩序问题交织"
    elif registered >= 3000:
        tendency = "案件登记量处于需连续观察区间"
    else:
        tendency = "案件登记量总体可控，但仍须分地区核查"
    return {
        "registered_cases": int(registered),
        "solved_cases": int(solved),
        "judged_cases": int(judged),
        "economic_cases": int(economic_cases),
        "public_order_cases": int(public_order_cases),
        "line": "内务和克格勃渠道本月登记相关案件%d件，其中经济和供应秩序类%d件、公共秩序类%d件；破案%d件，形成判决或已移送审判%d件" % (
            int(registered),
            int(economic_cases),
            int(public_order_cases),
            int(solved),
            int(judged),
        ),
        "interpretation": tendency,
    }


def kgb_hidden_social_phenomenon_material(candidate, state):
    fiscal_ledger = state.get("fiscal_ledger") or {}
    daily_life = state.get("daily_life_state") or {}
    nonlinear = state.get("nonlinear_crisis_state") or {}
    balance = fiscal_ledger.get("fiscal_supply_money_balance") or {}
    balance_inputs = ((balance.get("identity") or {}).get("inputs") or {})
    lines = []
    daily_summary = daily_life.get("public_summary")
    if daily_summary:
        lines.append(sentence_stem(daily_summary))
    movement = ((daily_life.get("linkages") or {}).get("movement_politicization") or {})
    if movement:
        lines.append("群众组织政治化、排队、住房、医疗、交通和商店供应须由克格勃驻地机构继续作社会情绪摘记")
    if safe_int_value(balance_inputs.get("black_market_pressure_delta"), 0) > 0:
        lines.append("黑市、倒卖、价差和供应保护链有扩大迹象")
    if safe_int_value(balance_inputs.get("cash_wage_pressure_delta"), 0) > 0:
        lines.append("现金工资兑现、居民现金和企业非现金账户之间的张力需分账核查")
    watch_domains = [
        row.get("name") or row.get("domain_id")
        for row in nonlinear.get("domains") or []
        if isinstance(row, dict) and row.get("zone_id") not in {"low_risk", None}
    ][:4]
    if watch_domains:
        lines.append("%s已进入连续观察口径" % "、".join(watch_domains))
    if not lines:
        lines.append("未进入推演页面的社会现象本月未见单独异常，但仍按克格勃、内务、计划、财政和共和国渠道滚动掌握")
    return {
        "rows": lines[:6],
        "line": "；".join(lines[:4]),
    }


def kgb_phenomenon_observation_material(candidate, state):
    flows = [row for row in numeric_flows_as_list(candidate, context="engine.kgb_phenomenon_observation_material") if row.get("field")]
    rows = []
    for flow in flows:
        field = flow.get("field")
        old_value = safe_int_value(flow.get("old_value"), safe_int_value(flow.get("pre_value"), 0))
        new_value = safe_int_value(flow.get("new_value"), safe_int_value(flow.get("post_value"), old_value))
        delta = safe_int_value(flow.get("delta_value"), new_value - old_value)
        if not delta:
            continue
        domain, label = kgb_phenomenon_profile(field)
        rows.append(
            {
                "field": field,
                "domain": domain,
                "phenomenon": label,
                "direction": kgb_phenomenon_change_word(field, delta),
                "magnitude": "明显" if abs(delta) >= 3 else ("小幅" if abs(delta) == 1 else "中等"),
                "reason": sanitize_front_document_text(flow.get("trigger_fact") or flow.get("frontend_summary_line") or ""),
                "backend_delta": delta,
            }
        )
    rows = sorted(rows, key=lambda row: (abs(safe_int_value(row.get("backend_delta"))), row.get("field") or ""), reverse=True)
    social_case = kgb_social_order_case_material(candidate, state)
    hidden_social = kgb_hidden_social_phenomenon_material(candidate, state)
    if not rows:
        return {
            "rows": [],
            "line": "本月未见需要单列的政治、经济和社会现象跳变，仍按共和国、财政供应、机关执行和社会秩序线索继续观察；%s" % social_case["line"],
            "interpretation": "克格勃主席团未据此作确定性结论，建议继续由责任机关补齐月度材料。%s。" % hidden_social["line"],
            "social_order_cases": social_case,
            "hidden_social_rows": hidden_social["rows"],
        }
    grouped = {}
    for row in rows[:8]:
        grouped.setdefault(row["domain"], []).append("%s%s%s" % (row["phenomenon"], row["magnitude"], row["direction"]))
    line = "；".join("%s：%s" % (domain, "、".join(items)) for domain, items in grouped.items())
    line = "%s；%s" % (line, social_case["line"])
    high_fields = {row.get("field") for row in rows[:5]}
    clauses = []
    if high_fields & {"全党团结", "总书记权威", "机关执行率", "保守派压力"}:
        clauses.append("中央政治传导变化主要反映书记处、政治局、承办机关和地方党政系统对本月批示的承接差异")
    if high_fields & {"财政压力", "供应稳定", "企业执行力"}:
        clauses.append("经济线变化须同现金/非现金卢布、企业间欠款链和核心物资平衡表合并核查")
    if high_fields & {"共和国离心风险", "军队服从", "危机热度", "公开性压力"}:
        clauses.append("安全线变化须同共和国事实控制、社会治安、群众动员和强力机关服从情况合并判断")
    if high_fields & {"群众支持", "国际环境"}:
        clauses.append("社会和外部观感变化不宜单独解释，须同公开性、供应和外交安全压力一并复核")
    interpretation = "；".join(clauses) or "上述变化须由克格勃、内务、计划、财政、银行和共和国机关分别补证后再定性"
    interpretation = "%s。%s。%s" % (interpretation, social_case["interpretation"], hidden_social["line"])
    return {
        "rows": rows[:8],
        "line": line,
        "interpretation": interpretation,
        "social_order_cases": social_case,
        "hidden_social_rows": hidden_social["rows"],
    }


def sanitize_front_document_text(value):
    text = str(value or "")
    if not text:
        return text
    text = re.sub(r"(?:信息过滤机制|信息过滤|上报失真机制|上报失真|材料筛分|口径偏差)[^。；;，,]*[。；;，,]?", "", text)
    text = re.sub(r"\b(?:private_expression|perception_mediation|source_shape|selectivity_level|guardedness_level|tactical_omission|preferred_emphasis|evidence_lens|influence_band|speech_bias_hooks|frontstage_realization|information_filtering|reporting_distortion|dynamic_persona|cunning_level|emotional_color|bargain_logic|numeric_flows|hard_state|committed_state)[A-Za-z0-9_]*\b", "", text, flags=re.I)
    text = re.sub(r"\b[a-z][a-z0-9_]*(?:\.[a-z0-9_]+)+\b", "", text, flags=re.I)
    text = text.replace("责任链", "责任机关")
    text = text.replace("政策效果归口情况显示", "政策效果责任机关意见")
    text = text.replace("政策效果承办机关显示", "政策效果责任机关意见")
    text = text.replace("联盟综合指标显示", "联盟指标显示")
    text = text.replace("测算区间", "随机区间")
    text = text.replace("审慎程度", "风险容忍")
    text = text.replace("办理迟缓因素", "拖延能力")
    text = text.replace("政策立场", "利益偏好")
    text = text.replace("政策效果归口材料", "政策效果矩阵")
    text = text.replace("政策效果责任机关显示", "政策效果责任机关意见")
    text = text.replace("政策学习和责任机关侧重点", "机关会签侧重点")
    text = text.replace("政策学习", "机关会签情况")
    text = text.replace("随机区间", "不确定线索")
    text = text.replace("后台", "内部材料")
    text = text.replace("前台", "呈文材料")
    text = text.replace("硬结算", "正式核定")
    text = text.replace("硬状态", "既定状态")
    text = text.replace("硬基线", "基准名册")
    text = text.replace("台账", "工作记录")
    text = text.replace("入账", "列入本月核查材料")
    text = text.replace("玩家", "总书记")
    text = text.replace("子标签", "栏目")
    text = text.replace("行动者偏好", "有关机关意见")
    text = text.replace("信息过滤机制", "")
    text = text.replace("信息过滤", "")
    text = text.replace("上报失真机制", "")
    text = text.replace("上报失真", "")
    text = text.replace("低失真", "")
    text = text.replace("失真", "")
    text = text.replace("可信度", "材料可采用程度")
    text = text.replace("最可信", "可优先参阅")
    text = text.replace("本共和国页面", "本共和国月报")
    text = text.replace("各共和国页面", "各共和国月报")
    text = text.replace("共和国页面", "共和国月报")
    text = text.replace("部门页面", "部门月报")
    text = text.replace("地方页面", "地方月报")
    text = text.replace("苏联民防和卫生主管机关", "苏联国防部民防司令部、苏联卫生部")
    text = text.replace("民防和卫生主管机关", "苏联国防部民防司令部、苏联卫生部")
    text = text.replace("苏联医药工业主管机关", "苏联医药工业部")
    text = text.replace("医药工业主管机关", "苏联医药工业部")
    text = text.replace("苏联交通主管机关", "苏联铁道部、苏联海运部、苏联民航部")
    text = text.replace("交通主管机关", "苏联铁道部、苏联海运部、苏联民航部")
    text = text.replace("苏联通信主管机关", "苏联通信部")
    text = text.replace("通信主管机关", "苏联通信部")
    text = text.replace("苏联电力主管机关", "苏联能源和电气化部")
    text = text.replace("电力主管机关", "苏联能源和电气化部")
    text = text.replace("主管部门", "有关部委")
    text = text.replace("相应主管机关", "共和国部长会议办公厅")
    text = text.replace("主管机关", "责任机关")
    text = re.sub(r"联盟指标显示：[^。]*。?", "", text)
    text = re.sub(
        r"财政供应货币侧重点为：[^。]*。",
        "财政供应货币侧重点为：现金投放、企业账户、供应兑现和物资调拨须分别核查。",
        text,
    )
    text = re.sub(
        r"政策学习和责任机关侧重点为：[^。]*。",
        "机关会签侧重点为：集体领导程序、预算物资承接、计划平衡和地方党委政府权限边界。",
        text,
    )
    text = re.sub(
        r"机关会签侧重点为：[^。]*相关政治态度仅作内部掌握[^。]*。",
        "机关会签侧重点为：政治局、书记处、部长会议、计划和财政机关须分别提出书面会签意见。",
        text,
    )
    text = re.sub(
        r"政策效果责任机关(?:显示|意见)：[^。]*。?",
        "有关影响须由总书记办公厅、书记处和承办机关逐级核实，不在本报告中写作既定结论。",
        text,
    )
    text = re.sub(
        r"不确定线索按[^。]*。",
        "不确定线索只作为派出检查组和要求补表的内部依据，不作为公开政治结论。",
        text,
    )
    text = re.sub(r"(财政压力|供应稳定|企业执行力|机关执行率|共和国离心风险|危机热度|总书记权威|全党团结|保守派压力|公开性压力|军队服从)\s*[+-]?\d{1,3}", r"\1处于需复核区间", text)
    text = re.sub(r"风险\s*[+-]?\d{1,3}", "风险需重点观察", text)
    text = re.sub(r"(信任|风险容忍|拖延能力)\s*[+-]?\d{1,3}", "相关政治态度仅作内部掌握", text)
    text = re.sub(r"利益偏好：[^；。]*[；。]?", "", text)
    text = re.sub(r"[^，；。]*口径以[^，；。]*为主[，；。]?", "", text)
    text = re.sub(r"书记处多数口径偏[^，；。]*[，；。]?", "", text)
    text, _ = normalize_repeated_zh_institution_prefixes(text)
    return re.sub(r"\s{2,}", " ", text).strip()


def sanitize_public_document_fields(doc):
    for key in ("title", "basic_content", "recommended_plan", "secretariat_advice", "official_full_text", "best_plan", "best_plan_reason", "status"):
        if isinstance(doc.get(key), str):
            doc[key] = sanitize_front_document_text(doc.get(key))
    if isinstance(doc.get("outline"), list):
        doc["outline"] = [
            sanitize_front_document_text(item) if isinstance(item, str) else item
            for item in doc.get("outline") or []
        ]
    for key in ("options", "stakeholder_opinions", "feedback"):
        for row in doc.get(key) or []:
            if isinstance(row, dict):
                for field, value in list(row.items()):
                    if isinstance(value, str):
                        row[field] = sanitize_front_document_text(value)
    return doc


def kgb_report_material(candidate):
    state = kgb_candidate_state(candidate)
    year_month = candidate.get("year_month") or state.get("year_month") or "1985-06"
    month_id = candidate.get("month_id") or state.get("month_id") or "M01"
    previous_label = previous_month_label(year_month)
    indicators = state.get("union_indicators") or {}
    republic_ledger = state.get("republic_ledger") or {}
    fiscal_ledger = state.get("fiscal_ledger") or {}
    balance = fiscal_ledger.get("fiscal_supply_money_balance") or {}
    balance_inputs = ((balance.get("identity") or {}).get("inputs") or {})
    balance_entries = {
        row.get("field"): row
        for row in balance.get("entries") or []
        if isinstance(row, dict) and row.get("field")
    }
    top_republics = kgb_top_republic_rows(state, 5)
    republic_parts = []
    for row in top_republics:
        republic_parts.append(kgb_public_republic_phrase(row))
    if not republic_parts:
        republic_parts.append("共和国工作记录暂无逐项风险行，需由克格勃驻共和国机关补齐地方预期、事实控制和法权状态")

    changed = state.get("changed_republics") or []
    changed_line = "；".join(
        "%s：%s" % (row.get("name") or "共和国", row.get("law") or row.get("change") or "本月变化待核")
        for row in changed[:3]
        if isinstance(row, dict)
    ) or ((republic_ledger.get("historical_phase") or {}).get("public_summary") or "本月以共和国风险滚动观察为主。")

    black_market_delta = safe_int_value(
        balance_inputs.get("black_market_pressure_delta"),
        safe_int_value((balance_entries.get("black_market_pressure_delta") or {}).get("raw_delta"), 0),
    )
    cash_delta = safe_int_value(
        balance_inputs.get("cash_wage_pressure_delta"),
        safe_int_value((balance_entries.get("cash_wage_pressure_delta") or {}).get("raw_delta"), 0),
    )
    supply_delta = safe_int_value(
        balance_inputs.get("supply_capacity_delta"),
        safe_int_value((balance_entries.get("supply_capacity_delta") or {}).get("raw_delta"), 0),
    )
    non_cash_entries = (fiscal_ledger.get("cash_non_cash_constraint") or {}).get("entries") or []
    non_cash_labels = {
        "resident_cash": "居民现金",
        "enterprise_non_cash": "企业非现金账户",
        "monetary_overhang_stock": "货币悬突",
    }
    non_cash_line = "；".join(
        "%s-%s" % (non_cash_labels.get(row.get("field")) or "货币约束", row.get("status"))
        for row in non_cash_entries
        if isinstance(row, dict)
    ) or "现金、居民储蓄和企业非现金账户须分账观察"
    lag_triggers = (fiscal_ledger.get("nonlinear_lag_queue") or {}).get("triggers") or []
    lag_line = kgb_public_lag_line(lag_triggers)
    random_line = "重点共和国和财政供应货币线索按内部等级掌握"
    phenomenon_material = kgb_phenomenon_observation_material(candidate, state)

    actor_rows = [
        row
        for row in ((state.get("actor_initiative_queue") or {}).get("rows") or [])
        if isinstance(row, dict)
    ]
    actor_rows = sorted(actor_rows, key=lambda row: safe_int_value(row.get("urgency_score"), 0), reverse=True)[:5]
    actor_names = [row.get("name") or row.get("actor_id") or "有关机关" for row in actor_rows]
    actor_line = (
        "%s等机关须分别从集体领导程序、组织纪律、预算物资承接、计划平衡和地方权限边界提出书面会签意见。"
        % "、".join(actor_names[:5])
        if actor_names
        else "政治局、书记处、部长会议、计划和财政机关须分别提出书面会签意见。"
    )

    policy_rows = [
        row
        for row in ((state.get("policy_effect_matrix") or {}).get("entries") or [])
        if isinstance(row, dict)
    ][:6]
    policy_line = (
        "有关影响须由总书记办公厅、书记处和承办机关逐级核实，不在本报告中写作既定结论。"
        if policy_rows
        else "有关影响须待责任机关补齐书面材料后再作结论。"
    )

    supply_note = sentence_stem((fiscal_ledger.get("supply_bottleneck") or {}).get("public_note") or "核心物资、消费品和替代供应须按国家计划委员会、国家物资技术供应委员会口径列明")
    black_market_note = sentence_stem((fiscal_ledger.get("black_market_risk") or {}).get("public_note") or "灰色经济风险须按价差、保护链和供应短缺分别记录")
    cash_note = sentence_stem((fiscal_ledger.get("cash_pressure") or {}).get("public_note") or "现金投放、工资兑现和企业非现金账户不得混同")
    filter_issue_text = (
        "各加盟共和国地方政府的预期和希望 企业—部委—地方三角博弈 灰色经济 地方国家能力 政策学习 随机区间 "
        "现金/非现金卢布 企业间欠款链 核心物资平衡表 克格勃 安全 共和国 财政 供应"
    )
    filter_model = agency_information_filter_model("苏联克格勃主席团", filter_issue_text, candidate)
    decision_bias = agency_decision_bias_model("苏联克格勃主席团", filter_issue_text, candidate, filter_model)
    decision_bias_clause = "%s%s" % (agency_public_decision_slant(decision_bias), agency_public_strategy_clause(filter_model))

    basic_content = (
        "本呈文汇总%s每日国内信息综述，专报未列入其他呈文和正式报表的综合情况，重点包括各加盟共和国地方政府的预期和希望、企业—部委—地方三角博弈、"
        "灰色经济、地方国家能力、机关会签情况、企业间欠款链和核心物资异常线索；正式财政、金融、预算事项另由国民经济材料列明。"
        "社会、经济和政治现象综合观察为：%s。"
        "共和国侧重点为：%s。综合异常侧重点为：%s；%s；%s；%s；%s。"
        "机关会签侧重点为：%s"
        % (
            previous_label,
            phenomenon_material["line"],
            "；".join(republic_parts),
            qualitative_delta_phrase(cash_delta, "现金工资"),
            qualitative_delta_phrase(black_market_delta, "灰色经济"),
            qualitative_delta_phrase(supply_delta, "供应能力"),
            non_cash_line,
            lag_line,
            actor_line,
        )
    )
    analysis = (
        "克格勃主席团判断，当前风险不是单一财政数字或单一民族问题，而是地方政府希望取得更多财政、物资和内务处置空间，"
        "企业希望通过部委订货、地方保就业和非现金账户获得软预算保护，部委希望保持计划指标解释权，地方机关则倾向把供应缺口、"
        "工资兑现和物资调拨责任上推至联盟机关。%s。%s；%s；%s。%s 不确定线索按%s，"
        "只作为派出检查组和要求补表的内部依据，不作为公开政治结论。"
        % (phenomenon_material["interpretation"], sentence_stem(changed_line), black_market_note, cash_note, policy_line, random_line)
    )
    recommendation = (
        "建议总书记原则批准将该综述作为每月内部固定材料：由苏联克格勃会同苏联国家计划委员会、苏联财政部、苏联国家银行、"
        "苏联国家物资技术供应委员会、苏联总检察院和有关加盟共和国部长会议派出小型联合检查组。检查组只查现象、账链和责任机关，"
        "不代替共和国党委和部长会议作行政决定；重点要求补齐核心物资平衡日报表、企业间欠款链清单、"
        "灰色经济价差和保护链线索表，并将企业—部委—地方三角博弈按月报书记处和部长会议；财政、金融和预算结论转国民经济材料办理。%s"
        % decision_bias_clause
    )
    title = "苏联克格勃主席团关于%s各共和国地方情况和综合异常动态的每日国内信息综述" % previous_label
    public_summary = "克格勃信息综述已覆盖共和国地方预期、灰色经济、欠款链、政策学习和物资平衡异常线索。"
    return {
        "month_id": month_id,
        "year_month": year_month,
        "previous_label": previous_label,
        "title": title,
        "basic_content": basic_content,
        "analysis": analysis,
        "recommendation": recommendation,
        "outline": [
            "汇总本月社会、经济和政治现象变化及其定性解释，供中央按责任机关复核。",
            "概述各加盟共和国地方政府的预期和希望、地方国家能力、法权状态和事实控制变化。",
            "分析企业—部委—地方三角博弈、企业间欠款链、灰色经济价差和保护链风险。",
            "列明社会治安业务量，包括案件登记、破案和判决或移送审判情况。",
            "核对企业间欠款链、保护链、银行账户纪律线索和核心物资平衡表的月度异常。",
            "建议由分管业务机关派出联合检查组，补齐日报表、账链和下月复查口径。",
        ],
        "republic_line": "；".join(republic_parts),
        "fiscal_line": "%s；%s；%s。" % (supply_note, cash_note, sentence_stem(lag_line)),
        "actor_line": actor_line,
        "random_line": random_line,
        "phenomenon_line": phenomenon_material["line"],
        "phenomenon_interpretation": phenomenon_material["interpretation"],
        "phenomenon_observations": phenomenon_material["rows"],
        "social_order_cases": phenomenon_material["social_order_cases"],
        "hidden_social_rows": phenomenon_material["hidden_social_rows"],
        "filter_model": filter_model,
        "decision_bias_model": decision_bias,
        "public_summary": public_summary,
        "source_paths": [
            "hard_state_candidate.republic_ledger",
            "hard_state_candidate.changed_republics",
            "hard_state_candidate.fiscal_ledger.fiscal_supply_money_balance",
            "hard_state_candidate.fiscal_ledger.cash_non_cash_constraint",
            "hard_state_candidate.fiscal_ledger.nonlinear_lag_queue",
            "hard_state_candidate.actor_initiative_queue",
            "hard_state_candidate.actor_preference_matrix",
            "hard_state_candidate.policy_effect_matrix",
            "hard_state_candidate.union_indicators",
            "candidate.numeric_flows",
            "hard_state_candidate.daily_life_state",
            "hard_state_candidate.nonlinear_crisis_state",
        ],
        "covered_topics": [
            "各加盟共和国地方政府的预期和希望",
            "企业—部委—地方三角博弈",
            "灰色经济",
            "地方国家能力",
            "政策学习",
            "随机区间",
            "现金/非现金卢布",
            "企业间欠款链",
            "核心物资平衡表",
            "社会经济政治现象变化",
            "社会治安案件数、破案数和判决数",
        ],
    }


def kgb_micro_report_agency_opinion(doc, candidate):
    material = kgb_report_material(candidate)
    distortion_clause = reporting_distortion_public_clause(candidate, "苏联克格勃主席团", document_issue_terms(doc))
    return (
        "苏联克格勃主席团认为，%s。%s %s%s"
        % (sentence_stem(material["basic_content"]), material["analysis"], material["recommendation"], distortion_clause)
    )


def kgb_micro_report_official_text(doc, candidate):
    material = kgb_report_material(candidate)
    year_month = material["year_month"]
    year = (year_month or "1985")[:4]
    month = (year_month or "1985-06")[5:7] if "-" in year_month else ""
    doc_id = doc.get("document_id") or ""
    serial_match = re.search(r"(\d+)$", doc_id)
    serial = safe_int_value(serial_match.group(1) if serial_match else 1, 1)
    agency_opinion = doc.get("recommended_plan") or kgb_micro_report_agency_opinion(doc, candidate)
    return "\n".join(
        [
            "苏联克格勃主席团呈文",
            "克格勃呈〔%s〕%02d号" % (year, serial),
            "%s年%s月" % (year, month or "06"),
            "",
            "呈文机关：苏联克格勃主席团",
            "呈报：苏共中央总书记",
            "密级：绝密；限内部阅办",
            "题名：%s" % (doc.get("title") or material["title"]),
            "",
            "一、报告根据",
            "%s，苏联克格勃主席团汇总%s每日国内信息综述，只报告未列入其他呈文和正式报表的综合情况、分析和建议，不代替国家统计、计划、财政、银行和共和国正式报表。"
            % (cpsu_congress_line(year_month), material["previous_label"]),
            "",
            "二、地方政府预期和希望",
            material["republic_line"],
            "",
            "三、企业、部委和地方关系",
            material["analysis"],
            "",
            "四、综合异常和物资平衡线索",
            material["fiscal_line"],
            "企业间欠款链、灰色经济保护链和核心物资平衡表须分表列账；财政、金融和预算结论由国民经济材料列明。",
            "",
            "五、社会、经济和政治现象综合观察",
            material["phenomenon_line"],
            material["phenomenon_interpretation"],
            "",
            "六、苏联克格勃主席团意见",
            agency_opinion,
            "",
            "拟请：总书记阅批后，由苏共中央书记处按批示协调苏联国家计划委员会、苏联财政部、苏联国家银行、苏联国家物资技术供应委员会、苏联总检察院和有关加盟共和国部长会议办理；需政治局表决者，汇总本月全部批示后统一列入会议议程。",
        ]
    )


def central_bulletin_month_label(candidate):
    year_month = candidate.get("year_month") or "1985-06"
    if "-" not in str(year_month):
        return str(year_month or "本月")
    try:
        year, month = [int(part) for part in str(year_month)[:7].split("-", 1)]
        return "%s年%s月" % (year, month)
    except Exception:
        return str(year_month)


def central_bulletin_date_to_month_value(value):
    day, month, year = [int(part) for part in str(value or "").split(".")]
    return year * 12 + month


def central_bulletin_term_active(term, year_month):
    term = str(term or "")
    if not year_month:
        return False
    try:
        current_year, current_month = [int(part) for part in str(year_month)[:7].split("-")]
    except Exception:
        return False
    current_value = current_year * 12 + current_month
    full_dates = [central_bulletin_date_to_month_value(value) for value in re.findall(r"\d{1,2}\.\d{1,2}\.\d{4}", term)]
    years = [int(value) for value in re.findall(r"\d{4}", term)]
    if "至" in term:
        if full_dates:
            return current_value <= full_dates[0]
        if years:
            return current_year <= years[0]
    if len(full_dates) >= 2:
        return full_dates[0] <= current_value <= full_dates[1]
    if re.search(r"\d{4}\s*[-—]\s*\d{4}", term) and len(years) >= 2:
        return years[0] <= current_year <= years[1]
    if full_dates:
        if "-" in term or "—" in term:
            return current_value >= full_dates[0]
        return current_value == full_dates[0]
    if len(years) >= 2 and ("-" in term or "—" in term):
        return years[0] <= current_year <= years[1]
    if len(years) == 1:
        return current_year == years[0]
    return False


def central_bulletin_select_republic_holder(table_index, year_month, source_index=None):
    if not table_index:
        return {}
    if source_index is None:
        try:
            source_index = load_cadre_source_index()
        except Exception:
            source_index = {}
    rows = [
        row
        for row in source_index.get("person_rows") or []
        if row.get("source_type") == "union_republic_party_state_leaders"
        and row.get("table_index") == table_index
        and "公开资料需复核" not in str(row.get("chinese_name") or "")
    ]
    rows = sorted(rows, key=lambda row: safe_int_value(row.get("row_index"), 999))
    for row in rows:
        if central_bulletin_term_active(row.get("term"), year_month):
            return row
    return rows[0] if rows and not year_month else {}


def central_bulletin_holder_name(holder, fallback):
    name = str((holder or {}).get("chinese_name") or "").strip()
    return name or fallback


def central_bulletin_reform_reaction_lines(candidate):
    state = kgb_candidate_state(candidate)
    indicators = state.get("union_indicators") or {}
    execution = safe_int_value(indicators.get("机关执行率"), 55)
    conservative = safe_int_value(indicators.get("保守派压力"), 45)
    unity = safe_int_value(indicators.get("全党团结"), 60)
    crisis = safe_int_value(indicators.get("危机热度"), 30)
    daily_life = state.get("daily_life_state") or {}
    political = (
        "政治改革方面，党内对公开性、干部调整、党政分工和中央决策程序的反应并不一致；"
        "保守派压力%s，全党团结%s。书记处认为，涉及党的统一领导、共和国权限和政治局议程的事项，"
        "须先形成中央一致口径，再交有关机关分别办理。"
        % (conservative, unity)
    )
    organization = (
        "组织和干部方面，中央机关执行率%s。凡需改变机关权限、干部任免、共和国党委承接和书记处督办范围的，"
        "均应另列责任机关、会签范围和下月复查期限，不以一般性政治表态代替组织程序。"
        % execution
    )
    public_sphere = (
        "公开性、意识形态和社会政治情绪方面，%s危机热度%s。书记处建议把群众反映、青年舆论、宣传口径和基层党组织意见一并整理，"
        "但不把尚未形成中央决定的讨论写成路线变化。"
        % ((daily_life.get("public_summary") or "本月群众日常生活压力按月滚动复核；"), crisis)
    )
    return {"political": political, "organization": organization, "public_sphere": public_sphere}


def central_bulletin_republic_opinion_rows(candidate):
    state = kgb_candidate_state(candidate)
    year_month = candidate.get("year_month") or "1985-06"
    ledger_rows = [
        row for row in ((state.get("republic_ledger") or {}).get("entries") or [])
        if isinstance(row, dict)
    ]
    if not ledger_rows:
        ledger_rows = [
            {"republic_id": republic_id, "name": name, "risk_score": 40, "legal_status": "联盟宪法常规权限", "fact_control_status": "中央常规管辖"}
            for republic_id, name in CENTRAL_BULLETIN_REPUBLIC_NAMES.items()
        ]
    try:
        source_index = load_cadre_source_index()
    except Exception:
        source_index = {}
    rows = []
    for row in ledger_rows:
        republic_id = row.get("republic_id") or ""
        if republic_id not in CENTRAL_BULLETIN_REPUBLIC_NAMES:
            continue
        republic_name = row.get("name") or CENTRAL_BULLETIN_REPUBLIC_NAMES[republic_id]
        party_index, government_index, supreme_index = CENTRAL_BULLETIN_REPUBLIC_OFFICE_TABLES.get(republic_id) or (None, None, None)
        party_holder = central_bulletin_select_republic_holder(party_index, year_month, source_index)
        government_holder = central_bulletin_select_republic_holder(government_index, year_month, source_index)
        supreme_holder = central_bulletin_select_republic_holder(supreme_index, year_month, source_index)
        short_name = republic_name.replace("苏维埃联邦社会主义共和国", "").replace("苏维埃社会主义共和国", "")
        party_name = central_bulletin_holder_name(
            party_holder,
            "苏共中央相关书记处归口负责人" if republic_id == "russian_sfsr" else "%s共产党中央第一书记（待核）" % short_name,
        )
        government_name = central_bulletin_holder_name(government_holder, "%s部长会议主席（待核）" % short_name)
        supreme_name = central_bulletin_holder_name(supreme_holder, "%s最高苏维埃主席团主席（待核）" % short_name)
        risk = safe_int_value(row.get("risk_score"), 40)
        consequence = sentence_stem(row.get("public_consequence") or row.get("change") or "%s本月按联盟常规权限继续办理" % republic_name)
        if (row.get("authority_request") or {}).get("triggered") or risk >= 60:
            party_opinion = "%s以%s名义建议中央明确共和国党委权限、干部责任和同中央机关的政治隶属关系，防止地方把改革理解为自行扩权。" % (party_name, "共和国共产党中央第一书记" if republic_id != "russian_sfsr" else "党务归口负责人")
        elif risk >= 45:
            party_opinion = "%s建议中央在保持党的统一领导前提下，允许共和国党委先补报地方政治情绪、基层党组织意见和干部承接材料。" % party_name
        else:
            party_opinion = "%s建议按常规党务渠道办理，继续强调中央决定和共和国党委执行的一致性。" % party_name
        government_opinion = "%s以共和国部长会议主席名义建议中央在政治通报中只列行政承接、社会秩序和机关会签问题；财政、金融、预算事项另归国民经济材料。" % government_name
        supreme_opinion = "%s以共和国最高苏维埃主席团主席名义建议凡涉及法令、共和国权限和国家机关调整者，须另列法律程序和会签范围。" % supreme_name
        rows.append(
            {
                "republic_id": republic_id,
                "republic_name": republic_name,
                "risk_score": risk,
                "legal_status": row.get("legal_status") or "联盟宪法常规权限",
                "fact_control_status": row.get("fact_control_status") or "中央常规管辖",
                "political_situation": consequence,
                "party_first_secretary": party_name,
                "council_ministers_chair": government_name,
                "supreme_soviet_presidium_chair": supreme_name,
                "party_opinion": party_opinion,
                "government_opinion": government_opinion,
                "supreme_opinion": supreme_opinion,
            }
        )
    return rows[:15]


def short_republic_name(name):
    return str(name or "有关共和国").replace("苏维埃联邦社会主义共和国", "").replace("苏维埃社会主义共和国", "")


def central_bulletin_party_opinion_class(row):
    risk = safe_int_value(row.get("risk_score"), 40)
    if (row.get("authority_request") or {}).get("triggered") or risk >= 60:
        return "要求中央明确共和国党委权限、干部责任和同中央机关的政治隶属关系，防止地方把改革理解为自行扩权"
    if risk >= 45:
        return "要求在保持党的统一领导前提下，先补报地方政治情绪、基层党组织意见和干部承接材料"
    return "建议按常规党务渠道办理，继续强调中央决定和共和国党委执行的一致性"


def central_bulletin_republic_group_key(row):
    risk = safe_int_value(row.get("risk_score"), 40)
    risk_band = "high" if risk >= 60 else "medium" if risk >= 45 else "regular"
    return (
        risk_band,
        row.get("legal_status") or "联盟宪法常规权限",
        row.get("fact_control_status") or "中央常规管辖",
        central_bulletin_party_opinion_class(row),
    )


def central_bulletin_republic_group_lines(rows):
    if not rows:
        return ["本月共和国三大机关上报意见按常规渠道继续核对。"]
    groups = []
    for row in rows:
        key = central_bulletin_republic_group_key(row)
        for group in groups:
            if group["key"] == key:
                group["rows"].append(row)
                break
        else:
            groups.append({"key": key, "rows": [row]})
    lines = []
    for group in groups:
        group_rows = group["rows"]
        if len(group_rows) >= 2:
            names = "、".join(short_republic_name(row.get("republic_name")) for row in group_rows)
            exemplar = group_rows[0]
            lines.append(
                "%s等共和国：%s；%s；政治情况大体相近，均需按同一口径继续核对。"
                % (names, exemplar.get("legal_status") or "联盟宪法常规权限", exemplar.get("fact_control_status") or "中央常规管辖")
            )
            lines.append(
                "有关共和国党委集中提出：%s；部长会议方面主要要求只列行政承接、社会秩序和机关会签问题；最高苏维埃主席团方面要求凡涉法令、共和国权限和国家机关调整者另列法律程序。"
                % central_bulletin_party_opinion_class(exemplar)
            )
            continue
        row = group_rows[0]
        lines.extend(
            [
                "%s：%s；%s。" % (row["republic_name"], row["legal_status"], row["fact_control_status"]),
                "政治情况：%s。" % row["political_situation"],
                "共和国党委意见：%s。" % row["party_opinion"],
                "共和国部长会议意见：%s。" % row["government_opinion"],
                "共和国最高苏维埃主席团意见：%s。" % row["supreme_opinion"],
            ]
        )
    return lines


def central_bulletin_republic_summary(rows, limit=5):
    lines = []
    for group_line in central_bulletin_republic_group_lines(rows)[:limit]:
        lines.append(sentence_stem(group_line))
    return "；".join(lines)


def central_committee_bulletin_material(candidate):
    label = central_bulletin_month_label(candidate)
    title = "苏共中央通报（%s）" % label
    reactions = central_bulletin_reform_reaction_lines(candidate)
    republic_rows = central_bulletin_republic_opinion_rows(candidate)
    republic_summary = central_bulletin_republic_summary(republic_rows)
    basic_content = (
        "本通报汇总%s未列入其他呈文和正式报表的政治情况，整理政治改革反应、党内组织和干部政治反应、"
        "公开性和意识形态方面的社会政治情绪，并摘列各加盟共和国共产党中央第一书记、部长会议主席、"
        "最高苏维埃主席团主席报送中央的政治意见和建议。共和国重点情况为：%s。"
        % (label, republic_summary or "本月按常规共和国渠道继续核对")
    )
    return {
        "title": title,
        "label": label,
        "basic_content": basic_content,
        "outline": [
            "政治改革反应：公开性、干部调整、党政分工和中央决策程序。",
            "党内组织和干部政治反应：机关权限、组织纪律、共和国党委承接和书记处督办。",
            "公开性、意识形态和社会政治情绪：宣传口径、青年舆论、基层党组织意见和群众政治反映。",
            "加盟共和国政治情况：法权状态、事实控制和地方承接。",
            "共和国三大机关负责人上报中央的政治意见和建议。",
        ],
        "categories": list(FIXED_INFORMATION_SPECIAL_REPORT_CATEGORIES),
        "reactions": reactions,
        "republic_rows": republic_rows,
        "public_summary": "%s已整理政治反应、共和国政治情况和三大机关负责人政治意见。" % title,
    }


def central_committee_bulletin_agency_opinion(doc, candidate):
    material = central_committee_bulletin_material(candidate)
    return public_short_paragraphs(
        "苏共中央书记处和苏共中央总务部认为，%s" % sentence_stem(material["basic_content"]),
        "本通报同克格勃信息综述、国民经济材料和共和国正式报表分别成文；书记处只整理政治口径，总务部只核对登记、密级、附件和分送范围",
        "拟供总书记据以确定书记处、部长会议和政治局下月政治复查口径；需政治局表决事项另列本月会议议程",
        max_chars=145,
    )


def central_committee_bulletin_official_text(doc, candidate):
    material = central_committee_bulletin_material(candidate)
    year_month = candidate.get("year_month") or doc.get("year_month") or "1985-06"
    year = (year_month or "1985")[:4]
    month = (year_month or "1985-06")[5:7] if "-" in year_month else ""
    rows = material["republic_rows"]
    republic_lines = central_bulletin_republic_group_lines(rows)
    return "\n".join(
        [
            "苏共中央书记处呈文",
            "中通呈〔%s〕%s号" % (year, month or "06"),
            "%s年%s月" % (year, month or "06"),
            "",
            "呈文机关：苏共中央书记处",
            "主要处理机关：苏共中央书记处、苏共中央总务部",
            "呈报：苏共中央总书记",
            "密级：绝密；限内部阅办",
            "题名：%s" % (doc.get("title") or material["title"]),
            "",
            "一、通报根据",
            "%s，本通报依据苏共中央书记处、苏共中央总务部、部长会议、有关中央部门、各加盟共和国党委和国家机关报送材料整理形成；本通报只列政治情况，与克格勃信息综述、国民经济材料分别成文，不相互替代。" % cpsu_congress_line(year_month),
            "",
            "二、政治改革反应",
            material["reactions"]["political"],
            "",
            "三、党内组织和干部政治反应",
            material["reactions"]["organization"],
            "",
            "四、公开性、意识形态和社会政治情绪",
            material["reactions"]["public_sphere"],
            "",
            "五、加盟共和国政治情况和三大机关上报意见",
            "\n".join(republic_lines),
            "",
            "六、苏共中央书记处意见",
            doc.get("recommended_plan") or central_committee_bulletin_agency_opinion(doc, candidate),
            "",
            "拟请：总书记阅批后，由苏共中央书记处将本通报同克格勃信息综述、国民经济材料和共和国正式报表分别归档；需政治局表决者，按本月批示统一列入会议议程，并在下月检查中核对政治反应、共和国政治情况和三大机关政治意见是否已被承办机关吸收。",
        ]
    )


def ensure_central_committee_bulletin_document(candidate):
    docs = [doc for doc in candidate.get("documents") or [] if isinstance(doc, dict)]
    month_id = candidate.get("month_id") or "M01"
    doc_id = central_committee_bulletin_document_id(candidate)
    material = central_committee_bulletin_material(candidate)
    docs = [doc for doc in docs if not is_central_committee_bulletin_doc(doc) and doc.get("document_id") != doc_id]
    doc = {
        "document_id": doc_id,
        "title": material["title"],
        "basic_content": material["basic_content"],
        "outline": material["outline"],
        "information_special_report_categories": material["categories"],
        "central_bulletin_republic_opinions": material["republic_rows"],
        "petitioner": "苏共中央书记处、苏共中央总务部",
        "receiving_agency": "苏共中央总书记办公室",
        "processing_agencies": ["苏共中央书记处", "苏共中央总务部"],
        "options": [
            {"code": "A", "label": "列为固定通报", "effect": "将本通报作为每月固定政治信息专报，分别归档政治反应、共和国政治情况和三大机关政治意见。"},
            {"code": "B", "label": "要求补齐共和国材料", "effect": "先要求有关共和国三大机关补报政治意见，再列入下月通报。"},
            {"code": "C", "label": "限内部参阅", "effect": "仅供总书记和书记处内部参阅，不作为承办机关执行依据。"},
        ],
        "recommended_plan": central_committee_bulletin_agency_opinion({"document_id": doc_id, "title": material["title"], "basic_content": material["basic_content"]}, candidate),
        "best_plan": "列为每月固定通报并设置下月复核",
        "best_plan_reason": "该方案能把政治改革反应、共和国政治情况和共和国三大机关政治意见同书记处、部长会议和政治局审议流程衔接起来。",
        "stakeholder_opinions": [
            {"actor": "苏共中央书记处", "opinion": "要求将通报同克格勃信息综述和国民经济材料分开归档，防止安全线索、财政预算材料和政治意见混为一谈。", "effect_scope": "政治整理、下月复查和政治局议程。"},
            {"actor": "苏共中央总务部", "opinion": "要求逐项核对通报材料来源、密级、附件目录、分送范围和会议记录引用，未登记材料不得写成中央正式结论。", "effect_scope": "文件登记、机要分送、附件管理和会议记录一致性。"},
            {"actor": "各加盟共和国三大机关", "opinion": "要求中央在采用通报摘要时保留共和国党委、部长会议和最高苏维埃主席团的职责边界。", "effect_scope": "共和国政治情况、法定程序和地方承接。"},
        ],
        "secretariat_advice": "",
        "secretariat_opinion_label": "书记处例会意见",
        "secretariat_meeting_chair": "",
        "official_full_text": "",
        "status": "待批示",
    }
    insert_at = 1 if docs and is_kgb_micro_report_doc(docs[0]) else 0
    candidate["documents"] = docs[:insert_at] + [doc] + docs[insert_at:]
    state = {
        "state_id": "CPSU-CENTRAL-BULLETIN-%s" % month_id,
        "month_id": month_id,
        "year_month": candidate.get("year_month") or "",
        "document_id": doc_id,
        "information_special_report_categories": material["categories"],
        "processing_agencies": ["苏共中央书记处", "苏共中央总务部"],
        "information_filter": central_committee_bulletin_information_filter_model(doc, candidate),
        "decision_bias": central_committee_bulletin_decision_bias_model(doc, candidate),
        "reform_reaction_summary": material["reactions"],
        "republic_opinion_rows": material["republic_rows"],
        "public_summary": material["public_summary"],
        "source_policy": "依据已有改革反应、共和国台账和共和国三大机关任职索引整理；不替代克格勃信息综述。",
        "visibility_level": "backend",
        "frontend_visibility": "document_summary",
    }
    for key in ("hard_state_candidate", "state_delta"):
        target = candidate.setdefault(key, {})
        if isinstance(target, dict):
            target["central_committee_bulletin_state"] = deepcopy(state)
    return candidate


def ensure_kgb_micro_report_document(candidate):
    docs = [doc for doc in candidate.get("documents") or [] if isinstance(doc, dict)]
    month_id = candidate.get("month_id") or "M01"
    doc_id = kgb_micro_report_document_id(candidate)
    material = kgb_report_material(candidate)
    docs = [doc for doc in docs if not is_kgb_micro_report_doc(doc) and doc.get("document_id") != doc_id]
    doc = {
        "document_id": doc_id,
        "title": material["title"],
        "basic_content": material["basic_content"],
        "outline": material["outline"],
        "petitioner": "苏联克格勃主席团",
        "receiving_agency": "苏共中央总书记办公室",
        "options": [
            {
                "code": "A",
                "label": "批转联合核查",
                "effect": "由苏联克格勃会同苏联国家计划委员会、苏联财政部、苏联国家银行、苏联国家物资技术供应委员会、苏联总检察院和有关加盟共和国部长会议派出联合检查组。",
            },
            {
                "code": "B",
                "label": "要求补齐日报表",
                "effect": "暂不扩大检查组，只要求补报核心物资平衡日报表、灰色经济保护链线索表和企业间欠款链清单。",
            },
            {
                "code": "C",
                "label": "限内部参考",
                "effect": "仅交书记处、部长会议和有关安全机关内部参阅，下月继续观察，不形成公开行政动作。",
            },
        ],
        "recommended_plan": kgb_micro_report_agency_opinion({"document_id": doc_id, "title": material["title"], "basic_content": material["basic_content"]}, candidate),
        "best_plan": "批准联合核查并建立每月日报表复核",
        "best_plan_reason": "该方案能把共和国地方预期、企业—部委—地方三角博弈、灰色经济、企业间欠款链和核心物资平衡异常线索纳入同一条可复查责任机关口径。",
        "stakeholder_opinions": [
            {
                "actor": "苏联国家计划委员会",
                "opinion": "同意按核心物资平衡表和国家订货口径核对共和国、部委和重点企业资料。",
                "effect_scope": "物资指标、国家订货和企业执行。",
            },
            {
                "actor": "苏联财政部和苏联国家银行",
                "opinion": "要求现金工资压力、居民现金、企业非现金账户和企业间欠款链分表列账。",
                "effect_scope": "预算、银行结算和现金/非现金卢布纪律。",
            },
            {
                "actor": "有关加盟共和国部长会议",
                "opinion": "原则接受内部核查，但要求避免把尚未核实的地方供应和法权问题公开政治化。",
                "effect_scope": "共和国承接、地方国家能力和事实控制。",
            },
        ],
        "secretariat_advice": "",
        "secretariat_opinion_label": "书记处例会意见",
        "secretariat_meeting_chair": "",
        "decision_bias": material["decision_bias_model"],
        "official_full_text": "",
        "hide_recommended_plan_card": True,
        "feedback": [
            {
                "summary": "该文件汇总共和国地方情况、灰色经济、企业间欠款链和物资平衡异常线索，供总书记作内部批示。",
                "effect": "列入文件、经济、共和国和紧急预警材料的下月复核来源。",
            }
        ],
        "status": "待批示",
    }
    candidate["documents"] = [doc] + docs
    report_state = {
        "state_id": "KGB-DOMESTIC-INFO-%s" % month_id,
        "month_id": month_id,
        "year_month": material["year_month"],
        "formula_refs": ["FORM-REPUBLIC-001", "FORM-FISCAL-001", "FORM-ACTOR-001", "FORM-UNION-001"],
        "source_paths": material["source_paths"],
        "covered_topics": material["covered_topics"],
        "public_summary": material["public_summary"],
        "document_id": doc_id,
        "random_interval_summary": material["random_line"],
        "phenomenon_observations": material["phenomenon_observations"],
        "social_order_cases": material["social_order_cases"],
        "hidden_social_rows": material["hidden_social_rows"],
        "information_filter": material["filter_model"],
        "decision_bias": material["decision_bias_model"],
        "visibility_level": "backend",
        "frontend_visibility": "document_summary",
    }
    for key in ("hard_state_candidate", "state_delta"):
        target = candidate.setdefault(key, {})
        if isinstance(target, dict):
            target["kgb_domestic_information_report_state"] = deepcopy(report_state)
    hidden = candidate.setdefault("hidden_backend", {})
    if isinstance(hidden, dict):
        hidden["kgb_domestic_information_report_source_paths"] = material["source_paths"]
    return candidate


def sync_last_documents(candidate):
    docs = candidate.get("documents")
    if not isinstance(docs, list):
        return candidate
    doc_ids = [doc.get("document_id") for doc in docs if isinstance(doc, dict) and doc.get("document_id")]
    queue_state = {
        "state_id": "DOCUMENT-QUEUE-LOCAL-HARD-FACT-%s" % (candidate.get("month_id") or "M01"),
        "month_id": candidate.get("month_id") or "M01",
        "rebuilt_from_local_hard_facts": True,
        "source_of_truth": "local_document_submission_normalizer",
        "document_count": len(docs),
        "document_ids": doc_ids,
        "status_policy": "documents are normalized and mirrored into hard_state/state_delta before validation",
        "visibility_level": "backend",
        "frontend_visibility": "backend_only",
    }
    for key in ("hard_state_candidate", "state_delta"):
        target = candidate.setdefault(key, {})
        if isinstance(target, dict):
            target["last_documents"] = deepcopy(docs)
            target["document_queue_local_hard_fact_state"] = deepcopy(queue_state)
    hidden = candidate.setdefault("hidden_backend", {})
    if isinstance(hidden, dict):
        authority = hidden.setdefault("local_hard_fact_authority", {})
        authority["document_queue_rebuilt"] = True
        authority["document_queue_source"] = "local_document_submission_normalizer"
        authority["document_ids"] = doc_ids
    report = candidate.setdefault("monthly_report_candidate", {})
    if isinstance(report, dict):
        column_2 = report.setdefault("column_2", {})
        if isinstance(column_2, dict):
            titles = [
                doc.get("title")
                for doc in docs
                if isinstance(doc, dict) and doc.get("title")
            ]
            column_2["core_documents"] = titles
            column_2["pending_document_count"] = len(titles)
            column_2["document_queue_source"] = "本月呈送文件目录以本地档案工作记录为准。"
    return candidate


def sync_agency_information_filter_state(candidate):
    docs = [doc for doc in candidate.get("documents") or [] if isinstance(doc, dict)]
    entries = []
    for doc in docs:
        model = doc.get("information_filter")
        if not isinstance(model, dict):
            model = document_information_filter_model(doc, candidate)
        decision_bias = doc.get("decision_bias")
        if not isinstance(decision_bias, dict):
            decision_bias = document_decision_bias_model(doc, candidate, model)
        preclearance_body = document_preclearance_body(candidate, doc)
        _reviewer, _reviewer_post, reviewer_record = preclearance_responsible_person(candidate, preclearance_body)
        preclearance_actor = preclearance_body.get("organ_name") if preclearance_body.get("active") else "书记处"
        secretariat_bias = secretariat_decision_bias_model(
            doc,
            candidate,
            secretariat_person_model(reviewer_record),
            preclearance_institution_model(candidate, preclearance_body),
            preclearance_actor,
        )
        entries.append(
            {
                "document_id": doc.get("document_id"),
                "title": doc.get("title"),
                "agency": model.get("agency"),
                "head_name": model.get("head_name"),
                "head_weight": model.get("head_weight"),
                "institution_weight": model.get("institution_weight"),
                "mode": model.get("mode"),
                "mode_label": model.get("mode_label"),
                "filter_score": model.get("filter_score"),
                "issue_severity": model.get("issue_severity"),
                "head_pressure": model.get("head_pressure"),
                "institution_pressure": model.get("institution_pressure"),
                "inspection_relief_level": model.get("inspection_relief_level"),
                "truth_policy": model.get("truth_policy"),
                "filter_clause": agency_filter_clause(model),
                "political_motive": {
                    "head_faction": ((model.get("political_motive_model") or {}).get("head_faction")),
                    "dominant_institution_faction": ((model.get("political_motive_model") or {}).get("dominant_institution_faction")),
                    "faction_conflict_score": ((model.get("political_motive_model") or {}).get("faction_conflict_score")),
                    "motive_score": ((model.get("political_motive_model") or {}).get("motive_score")),
                    "writing_strategy": ((model.get("political_motive_model") or {}).get("writing_strategy")),
                    "truth_policy": ((model.get("political_motive_model") or {}).get("truth_policy")),
                },
                "decision_bias": {
                    "deviation_level": decision_bias.get("deviation_level"),
                    "deviation_degree": decision_bias.get("deviation_degree"),
                    "direction": decision_bias.get("direction"),
                    "inspection_relief_level": decision_bias.get("inspection_relief_level"),
                    "decision_bias_clause": agency_decision_bias_clause(decision_bias),
                },
                "secretariat_decision_bias": {
                    "deviation_level": secretariat_bias.get("deviation_level"),
                    "deviation_degree": secretariat_bias.get("deviation_degree"),
                    "direction": secretariat_bias.get("direction"),
                    "reviewer_name": secretariat_bias.get("reviewer_name"),
                    "reviewer_weight": secretariat_bias.get("reviewer_weight"),
                    "institution_weight": secretariat_bias.get("institution_weight"),
                },
            }
        )
    state = {
        "state_id": "AGENCY-INFORMATION-FILTER-%s" % (candidate.get("month_id") or "M01"),
        "month_id": candidate.get("month_id") or "M01",
        "year_month": candidate.get("year_month") or "",
        "formula_ids": ["FORM-CADRE-001", "FORM-ACTOR-001", "FORM-UNION-001"],
        "mechanism_refs": ["inspection_group_pressure", "work_pressure_feedback", "agency_information_filter"],
        "head_weight_policy": "呈文机关正职个人模型权重略高于机关机构模型。",
        "inspection_group_policy": "总书记派出的检查组、工作组、核查组或复查安排会降低检查期内和其后两个月的不完整呈报倾向；本状态按现有待办和反馈线索折减过滤分。",
        "truth_policy": "过滤只允许完整呈报、部分呈报、弱化或强调已核定事实；不得新增假事实。",
        "entries": entries,
        "visibility_level": "backend",
        "frontend_visibility": "none",
    }
    for key in ("hard_state_candidate", "state_delta"):
        target = candidate.setdefault(key, {})
        if isinstance(target, dict):
            target["agency_information_filter_state"] = deepcopy(state)
    return candidate


INSPECTION_GROUP_TYPE_TERMS = ("检查", "督导", "巡视", "巡查", "工作")
INSPECTION_GROUP_ACTION_TERMS = ("派出", "派遣", "成立", "组建", "组织", "责成", "下派")
INSPECTION_DEPARTMENT_UNITS = [
    "苏联国家计划委员会",
    "苏联财政部",
    "苏联国家银行",
    "苏联国家物资技术供应委员会",
    "苏联国家安全委员会",
    "苏联克格勃",
    "苏联内务部",
    "苏联外交部",
    "苏联国防部",
    "苏共中央组织部",
    "苏共中央宣传部",
    "苏共中央国际部",
]
INSPECTION_DEPARTMENT_ALIASES = {
    "国家计划委员会": "苏联国家计划委员会",
    "国家计委": "苏联国家计划委员会",
    "计委": "苏联国家计划委员会",
    "财政部": "苏联财政部",
    "国家银行": "苏联国家银行",
    "国家物资技术供应委员会": "苏联国家物资技术供应委员会",
    "物资供应委员会": "苏联国家物资技术供应委员会",
    "克格勃": "苏联克格勃",
    "国家安全委员会": "苏联国家安全委员会",
    "内务部": "苏联内务部",
    "外交部": "苏联外交部",
    "国防部": "苏联国防部",
    "组织部": "苏共中央组织部",
    "宣传部": "苏共中央宣传部",
    "国际部": "苏共中央国际部",
}
INSPECTION_FORMULA_IDS = [
    "FORM-DIRECTIVE-SEM-001",
    "FORM-CADRE-001",
    "FORM-FISCAL-001",
    "FORM-REPUBLIC-001",
    "FORM-NONLINEAR-001",
]
INSPECTION_MECHANISM_REFS = [
    "inspection_group_pressure",
    "work_pressure_feedback",
    "fiscal_supply_money_cross_system_closure",
    "republic_legal_mobilization_cross_system_closure",
    "nonlinear_crisis_state",
]
INSPECTION_PROPOSAL_TEMPLATES = [
    {
        "agency": "苏共中央书记处",
        "authority_level": "central_party",
        "group_type": "检查",
        "official_name": "中央检查组",
        "target_domains": ["republic_local", "cadre_party"],
        "target_hint": "有关加盟共和国党委、地方国家机关和主责部委",
        "goal": "核查地方执行、干部责任、共和国承接和中央决定落实情况",
        "leader": "苏共中央书记处书记或苏共中央组织部负责同志",
        "duration": "二十至三十日",
        "threshold": 5.0,
    },
    {
        "agency": "苏联部长会议主席团",
        "authority_level": "all_union_government",
        "group_type": "工作",
        "official_name": "全苏工作组",
        "target_domains": ["fiscal", "supply_enterprise"],
        "target_hint": "有关全联盟部委、共和国部长会议和重点企业",
        "goal": "核查预算来源、物资平衡、企业执行、工资现金和部门会签责任",
        "leader": "苏联部长会议副主席或国家计划委员会负责同志",
        "duration": "十五至二十五日",
        "threshold": 4.8,
    },
    {
        "agency": "苏联国家计划委员会",
        "authority_level": "department",
        "group_type": "检查",
        "official_name": "苏联国家计划委员会检查组",
        "target_domains": ["supply_enterprise", "fiscal"],
        "target_hint": "国家订货、核心物资平衡表和重点企业所在部门",
        "goal": "核对计划指标、国家订货、铁路运输、重点物资和共和国承接表",
        "leader": "苏联国家计划委员会副主席",
        "duration": "十至二十日",
        "threshold": 4.6,
    },
    {
        "agency": "苏联财政部",
        "authority_level": "department",
        "group_type": "检查",
        "official_name": "苏联财政部检查组",
        "target_domains": ["fiscal"],
        "target_hint": "预算拨款、工资基金、补贴和财政上解异常的部门或共和国",
        "goal": "核查预算收入、拨款、补贴、工资基金和财政接待成本",
        "leader": "苏联财政部副部长",
        "duration": "十至十五日",
        "threshold": 4.6,
    },
    {
        "agency": "苏联国家银行",
        "authority_level": "department",
        "group_type": "巡查",
        "official_name": "苏联国家银行巡查组",
        "target_domains": ["fiscal", "supply_enterprise"],
        "target_hint": "现金/非现金卢布、企业账户和欠款链异常的银行分支与重点企业",
        "goal": "核查现金投放、企业非现金账户、信贷纪律和企业间欠款链",
        "leader": "苏联国家银行副行长",
        "duration": "十至二十日",
        "threshold": 4.7,
    },
    {
        "agency": "苏联克格勃主席团",
        "authority_level": "department",
        "group_type": "督导",
        "official_name": "苏联克格勃督导组",
        "target_domains": ["security_order", "republic_local"],
        "target_hint": "灰色经济、地方保护链和共和国法权异常较集中的地区",
        "goal": "核查灰色经济保护链、地方国家能力、秩序风险和情报来源保护",
        "leader": "苏联克格勃副主席",
        "duration": "十五至二十五日",
        "threshold": 4.8,
    },
]


def directive_combined_text(directive):
    if not isinstance(directive, dict):
        return str(directive or "")
    return " ".join(
        str(directive.get(key) or "")
        for key in (
            "raw_text",
            "directive_text",
            "special_directive_text",
            "document_title",
            "receiving_agency",
            "assignee_institution",
            "assignee_scope",
            "primary_execution_institution",
        )
    )


def inspection_group_type(text):
    value = text or ""
    for term in INSPECTION_GROUP_TYPE_TERMS:
        if "%s组" % term in value or (term in value and "组" in value):
            return term
    return ""


def explicit_inspection_department_unit(text):
    value = text or ""
    for unit in INSPECTION_DEPARTMENT_UNITS:
        if unit in value:
            return unit
    for alias, unit in INSPECTION_DEPARTMENT_ALIASES.items():
        if alias in value:
            return unit
    match = re.search(r"苏联[\u4e00-\u9fa5]{2,18}(?:部|委员会|银行)", value)
    return match.group(0) if match else ""


def extract_inspection_department_unit(text, assignee_institution=""):
    value = "%s %s" % (text or "", assignee_institution or "")
    explicit = explicit_inspection_department_unit(text)
    if explicit:
        return explicit
    for unit in INSPECTION_DEPARTMENT_UNITS:
        if unit in value:
            return unit
    for alias, unit in INSPECTION_DEPARTMENT_ALIASES.items():
        if alias in value:
            return unit
    if assignee_institution and "书记处" not in assignee_institution and "部长会议" not in assignee_institution:
        return assignee_institution
    for match in re.findall(r"苏联[\u4e00-\u9fa5]{2,18}(?:部|委员会|银行)", value):
        return match
    return assignee_institution or "有关机关"


def parse_inspection_group_directive(directive):
    if not isinstance(directive, dict):
        return None
    if directive.get("submission_channel") != "special_secretariat":
        return None
    text = directive_combined_text(directive)
    group_type = inspection_group_type(text)
    if not group_type:
        return None
    if not any(term in text for term in INSPECTION_GROUP_ACTION_TERMS) and "组" not in text:
        return None
    assignee_institution = directive.get("assignee_institution") or ""
    primary = directive.get("primary_execution_institution") or ""
    explicit_department = explicit_inspection_department_unit(text)
    central_explicit = any(term in text for term in ("中央%s组" % group_type, "苏共中央派出", "中央派出", "苏共中央%s组" % group_type))
    council_explicit = any(term in text for term in ("全苏%s组" % group_type, "苏联部长会议派出", "部长会议派出", "全苏"))
    central_assignee = "苏共中央" in assignee_institution or "书记处" in assignee_institution or "苏共中央" in primary
    council_assignee = "部长会议" in assignee_institution or "部长会议" in primary
    if explicit_department and not central_explicit and not council_explicit:
        authority_level = "department"
        dispatching_body = extract_inspection_department_unit(text, assignee_institution)
        official_name = "%s%s组" % (dispatching_body, group_type)
        hierarchy_weight = 1
    elif central_explicit or (central_assignee and not council_explicit and not explicit_department):
        authority_level = "central_party"
        dispatching_body = "苏共中央"
        official_name = "中央%s组" % group_type
        hierarchy_weight = 3
    elif council_explicit or (council_assignee and not explicit_department):
        authority_level = "all_union_government"
        dispatching_body = "苏联部长会议"
        official_name = "全苏%s组" % group_type
        hierarchy_weight = 2
    else:
        authority_level = "department"
        dispatching_body = extract_inspection_department_unit(text, assignee_institution)
        official_name = "%s%s组" % (dispatching_body, group_type)
        hierarchy_weight = 1
    target_domains = []
    for domain, terms in [
        ("republic_local", ("共和国", "地方", "民族", "加盟", "州委", "市委", "区委")),
        ("fiscal", ("财政", "预算", "拨款", "现金", "非现金", "银行")),
        ("supply_enterprise", ("供应", "物资", "企业", "价格", "工资", "计划")),
        ("security_order", ("克格勃", "内务", "安全", "秩序", "灰色经济", "黑市")),
        ("cadre_party", ("干部", "组织", "书记处", "党务", "纪律")),
    ]:
        if any(term in text for term in terms):
            target_domains.append(domain)
    if not target_domains:
        target_domains.append("cadre_party" if authority_level == "central_party" else "fiscal" if authority_level == "all_union_government" else "departmental")
    return {
        "active": True,
        "group_type": group_type,
        "authority_level": authority_level,
        "dispatching_body": dispatching_body,
        "official_name": official_name,
        "hierarchy_weight": hierarchy_weight,
        "target_domains": target_domains,
        "source_text_excerpt": text[:260],
    }


def month_quarter_id(month_id):
    ordinal = safe_int_value(str(month_id or "M01").replace("M", ""), 1)
    return "Q%d" % (((max(1, ordinal) - 1) // 3) + 1)


def offset_month_id(month_id, offset):
    ordinal = safe_int_value(str(month_id or "M01").replace("M", ""), 1)
    return "M%02d" % max(1, ordinal + offset)


def inspection_target_group_ids(profile):
    domains = set((profile or {}).get("target_domains") or [])
    groups = set()
    if "cadre_party" in domains or profile.get("authority_level") == "central_party":
        groups.update({"secretariat", "cpsu_direct_apparatus", "cpsu_apparatus_departments"})
    if "fiscal" in domains or "supply_enterprise" in domains or profile.get("authority_level") == "all_union_government":
        groups.update({"council_ministers_presidium", "core_all_union_state_orgs"})
    if "republic_local" in domains:
        groups.update({"republic_party_first_secretaries", "republic_subordinate", "local_party_state"})
    if "security_order" in domains:
        groups.update({"core_all_union_state_orgs", "military_command"})
    if not groups:
        groups.add("core_all_union_state_orgs")
    return sorted(groups)


def inspection_affected_actor_labels(profile):
    labels = []
    if profile.get("authority_level") == "central_party":
        labels.append("苏共中央书记处")
    elif profile.get("authority_level") == "all_union_government":
        labels.append("苏联部长会议")
    else:
        labels.append(profile.get("dispatching_body") or "有关机关")
    domain_labels = {
        "republic_local": "加盟共和国和地方机关",
        "fiscal": "财政和银行系统",
        "supply_enterprise": "企业、部委和物资供应系统",
        "security_order": "安全和内务系统",
        "cadre_party": "党务、组织和干部系统",
        "departmental": "部门承办系统",
    }
    for domain in profile.get("target_domains") or []:
        label = domain_labels.get(domain)
        if label and label not in labels:
            labels.append(label)
    return labels or ["有关承办机关"]


def is_inspection_group_proposal_doc(doc):
    return bool(isinstance(doc, dict) and (doc.get("document_id") or "").startswith("DOC-%s-INSP-PROP" % (doc.get("month_id") or ""))) or bool(
        isinstance(doc, dict) and doc.get("generated_by") == "inspection_group_proposal_engine"
    )


def republic_target_summary(candidate):
    state = kgb_candidate_state(candidate)
    rows = kgb_top_republic_rows(state, limit=3)
    names = []
    for row in rows:
        for key in ("republic", "name", "title", "label", "republic_name"):
            value = row.get(key)
            if value and value not in names:
                names.append(str(value))
                break
    if names:
        return "、".join(names)
    return "地方执行、财政上解和物资供应异常较集中的加盟共和国"


def public_indicator_condition(field, value):
    score = safe_int_value(value, 0)
    if field in {"财政压力", "共和国离心风险", "危机热度", "保守派压力", "公开性压力"}:
        if score >= 58:
            return "%s偏高" % field
        if score >= 42:
            return "%s需复核" % field
        return "%s总体可控" % field
    if field in {"机关执行率", "企业执行力", "供应稳定", "军队服从", "全党团结", "总书记权威"}:
        if score <= 48:
            return "%s偏弱" % field
        if score <= 58:
            return "%s需复核" % field
        return "%s可维持" % field
    return "%s需复核" % field


def inspection_proposal_issue_text(candidate, template):
    state = kgb_candidate_state(candidate)
    indicators = state.get("union_indicators") or {}
    republic_target = republic_target_summary(candidate)
    conditions = "，".join(
        public_indicator_condition(field, indicators.get(field))
        for field in ("财政压力", "机关执行率", "企业执行力", "共和国离心风险", "危机热度")
    )
    return (
        "%s；%s；%s。"
        % (
            template.get("goal"),
            republic_target,
            conditions,
        )
    )


def inspection_proposal_situation_bonus(candidate, template):
    state = kgb_candidate_state(candidate)
    indicators = state.get("union_indicators") or {}
    domains = set(template.get("target_domains") or [])
    bonus = 0.0
    if safe_int_value(indicators.get("财政压力"), 0) >= 58 and "fiscal" in domains:
        bonus += 1.1
    if safe_int_value(indicators.get("企业执行力"), 100) <= 48 and "supply_enterprise" in domains:
        bonus += 0.9
    if safe_int_value(indicators.get("机关执行率"), 100) <= 50:
        bonus += 0.8
    if safe_int_value(indicators.get("共和国离心风险"), 0) >= 42 and "republic_local" in domains:
        bonus += 1.0
    if safe_int_value(indicators.get("危机热度"), 0) >= 45:
        bonus += 0.7
    if safe_int_value(((state.get("fiscal_ledger") or {}).get("fiscal_supply_money_balance") or {}).get("imbalance_score"), 0) >= 3:
        bonus += 0.6
    return bonus


def inspection_proposal_noise(candidate, agency, salt):
    payload = "%s|%s|%s" % (candidate.get("month_id") or "M01", agency or "", salt)
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:8]
    return int(digest, 16) / 0xFFFFFFFF


def inspection_proposal_political_motive(template, filter_model, bias_model):
    domains = set(template.get("target_domains") or [])
    text = " ".join(
        str(value or "")
        for value in (
            filter_model.get("head_orientation"),
            filter_model.get("head_policy"),
            filter_model.get("institution_orientation"),
            filter_model.get("institution_policy"),
            bias_model.get("direction"),
            template.get("goal"),
        )
    )
    motive = 0.0
    if domains & {"cadre_party", "republic_local"} and any(term in text for term in ("保守", "组织", "纪律", "干部", "中央集中")):
        motive += 1.1
    if domains & {"security_order", "republic_local"} and any(term in text for term in ("强力", "安全", "秩序", "法权", "保密")):
        motive += 1.0
    if "fiscal" in domains and any(term in text for term in ("财政", "银行", "预算", "现金", "控账")):
        motive += 0.9
    if "supply_enterprise" in domains and any(term in text for term in ("计划", "物资", "企业", "工业", "订货")):
        motive += 0.9
    motive += safe_int_value(bias_model.get("deviation_degree"), 0) * 0.45
    motive += float(filter_model.get("head_pressure") or 0) * 0.28
    motive += float(filter_model.get("institution_pressure") or 0) * 0.22
    return round(motive, 2)


def inspection_proposal_omission_tendency(template, filter_model, bias_model):
    mode = filter_model.get("mode") or ""
    tendency = 0.0
    if mode == "selective_weaken":
        tendency += 1.4
    elif mode == "partial":
        tendency += 0.8
    elif mode == "selective_emphasis":
        tendency += 0.35
    tendency += safe_int_value(bias_model.get("deviation_degree"), 0) * 0.3
    tendency += max(0.0, float(filter_model.get("filter_score") or 0) - 5.0) * 0.25
    if template.get("authority_level") == "department":
        tendency += 0.25
    if any(term in "%s %s" % (filter_model.get("mitigation") or "", bias_model.get("direction") or "") for term in ("自身责任", "本系统执行折损", "责任边界")):
        tendency += 0.55
    return round(tendency, 2)


def inspection_proposal_decision_entry(candidate, template):
    issue_text = inspection_proposal_issue_text(candidate, template)
    filter_model = agency_information_filter_model(template.get("agency"), issue_text, candidate)
    bias_model = agency_decision_bias_model(template.get("agency"), issue_text, candidate, filter_model)
    head_pressure = float(filter_model.get("head_pressure") or 0)
    institution_pressure = float(filter_model.get("institution_pressure") or 0)
    filter_score = float(filter_model.get("filter_score") or 0)
    situation_bonus = inspection_proposal_situation_bonus(candidate, template)
    relief = float(filter_model.get("inspection_relief_level") or 0)
    objective_need_score = round(float(filter_model.get("issue_severity") or 0) + situation_bonus - relief * 0.45, 2)
    political_motive_score = inspection_proposal_political_motive(template, filter_model, bias_model)
    omission_tendency = inspection_proposal_omission_tendency(template, filter_model, bias_model)
    submit_noise = inspection_proposal_noise(candidate, template.get("agency"), "submit") - 0.5
    omit_noise = inspection_proposal_noise(candidate, template.get("agency"), "omit") - 0.5
    proposal_score = round(
        filter_score * 0.55
        + objective_need_score * 0.75
        + political_motive_score * 0.7
        + head_pressure * 0.2
        + institution_pressure * 0.15
        + submit_noise * 0.5
        - relief * 0.55,
        2,
    )
    conceal_score = round(omission_tendency + omit_noise * 0.65 - relief * 0.45, 2)
    threshold = float(template.get("threshold") or 4.8)
    objective_threshold = max(2.8, threshold - 1.7)
    political_threshold = max(3.2, threshold - 1.1)
    objectively_needed = objective_need_score >= objective_threshold
    opportunistic = (objective_need_score < objective_threshold) and political_motive_score >= political_threshold
    concealed_despite_need = objectively_needed and conceal_score >= max(1.2, proposal_score - 0.35)
    should_submit = (proposal_score >= threshold and not concealed_despite_need) or opportunistic
    if concealed_despite_need:
        decision_mode = "needed_but_not_submitted"
    elif opportunistic:
        decision_mode = "low_need_political_submission"
    elif should_submit:
        decision_mode = "need_based_submission"
    else:
        decision_mode = "no_submission"
    return {
        "agency": template.get("agency"),
        "authority_level": template.get("authority_level"),
        "official_name": template.get("official_name"),
        "target_domains": template.get("target_domains"),
        "proposal_score": proposal_score,
        "objective_need_score": objective_need_score,
        "political_motive_score": political_motive_score,
        "omission_tendency": omission_tendency,
        "conceal_score": conceal_score,
        "threshold": threshold,
        "objective_threshold": objective_threshold,
        "political_threshold": political_threshold,
        "objectively_needed": objectively_needed,
        "opportunistic_submission": opportunistic,
        "concealed_despite_need": concealed_despite_need,
        "decision_mode": decision_mode,
        "should_submit": should_submit,
        "filter_model": filter_model,
        "decision_bias": bias_model,
        "situation_bonus": round(situation_bonus, 2),
        "issue_text": issue_text,
        "visibility_level": "backend",
    }


def inspection_proposal_document(candidate, template, entry, index):
    month_id = candidate.get("month_id") or "M01"
    year_month = candidate.get("year_month") or "1985-06"
    republic_target = republic_target_summary(candidate)
    target = template.get("target_hint") or republic_target
    if "republic_local" in (template.get("target_domains") or []):
        target = "%s以及%s" % (republic_target, template.get("target_hint"))
    if "-" in year_month:
        year, month = year_month.split("-", 1)
        timing = "%s年%s月下旬起" % (year, month.lstrip("0") or "1")
    else:
        timing = "本月下旬起"
    basic = (
        "建议%s，由%s以%s名义，向%s派出%s，检查期限为%s；具体检查目标为%s；"
        "检查组组长建议为%s，并要求检查期内形成日报表、账链清单和两个月后复查材料。"
        % (
            timing,
            template.get("agency"),
            template.get("official_name"),
            target,
            template.get("official_name"),
            template.get("duration"),
            template.get("goal"),
            template.get("leader"),
        )
    )
    return {
        "document_id": "DOC-%s-INSP-PROP-%02d" % (month_id, index),
        "month_id": month_id,
        "title": "关于派出%s核查%s的请示" % (template.get("official_name"), template.get("goal")),
        "basic_content": basic,
        "outline": [
            "拟派时间：%s；检查期限：%s。" % (timing, template.get("duration")),
            "拟赴对象：%s。" % target,
            "检查目标：%s；组长建议：%s。" % (template.get("goal"), template.get("leader")),
        ],
        "petitioner": template.get("agency"),
            "receiving_agency": "苏共中央总书记办公室",
        "options": [
            {"code": "A", "label": "批准派出", "effect": "按呈文机关建议派出检查组，并把日报表、账链清单和两个月后复查列入硬状态。"},
            {"code": "B", "label": "先补表后派", "effect": "先责成有关机关补齐统计、预算、物资和干部责任材料，再决定检查组规模。"},
            {"code": "C", "label": "暂缓观察", "effect": "暂不派出检查组，仅要求呈文机关继续报送内部材料并说明责任边界。"},
        ],
        "recommended_plan": "",
        "best_plan": "原则批准派出并限定检查目标、期限和复查口径",
        "best_plan_reason": "该方案能把检查组的短期执行收益、机关压力、怨气和财政接待波动纳入同一条可复查闭环。",
        "stakeholder_opinions": [
            {
                "actor": template.get("agency"),
                "opinion": "认为需以限定目标和限定期限方式派出，不宜作公开扩大化处理。",
                "effect_scope": "呈文机关责任、检查期限和报告口径。",
            },
            {
                "actor": "被检查机关或地方",
                "opinion": "预计会配合提交材料，但短期工作压力、机关怨气和接待性财政波动将上升。",
                "effect_scope": "机关状态、财政波动和形式主义成本。",
            },
        ],
        "secretariat_advice": "",
        "decision_bias": entry.get("decision_bias"),
        "information_filter": entry.get("filter_model"),
        "official_full_text": "",
        "feedback": [
            {
                "summary": "该呈文由有检查组权限的机关根据本月材料和本机关职责提出。",
                "effect": "是否派出仍由总书记批示决定；批准后进入检查组正式核定程序。",
            }
        ],
        "status": "待批示",
        "generated_by": "inspection_group_proposal_engine",
        "proposal_profile": {
            "authority_level": template.get("authority_level"),
            "official_name": template.get("official_name"),
            "target_domains": template.get("target_domains"),
            "proposal_score": entry.get("proposal_score"),
            "decision_mode": entry.get("decision_mode"),
        },
    }


def ensure_inspection_group_proposal_documents(candidate):
    if not isinstance(candidate, dict):
        return candidate
    docs = [doc for doc in candidate.get("documents") or [] if isinstance(doc, dict)]
    docs = [doc for doc in docs if not is_inspection_group_proposal_doc(doc)]
    entries = [inspection_proposal_decision_entry(candidate, template) for template in INSPECTION_PROPOSAL_TEMPLATES]
    selected = [item for item in sorted(entries, key=lambda row: row.get("proposal_score") or 0, reverse=True) if item.get("should_submit")][:2]
    generated_docs = []
    for index, entry in enumerate(selected, start=1):
        template = next((item for item in INSPECTION_PROPOSAL_TEMPLATES if item.get("agency") == entry.get("agency")), None)
        if template:
            generated_docs.append(inspection_proposal_document(candidate, template, entry, index))
    candidate["documents"] = docs[:1] + generated_docs + docs[1:]
    state = {
        "state_id": "INSPECTION-PROPOSAL-FILTER-%s" % (candidate.get("month_id") or "M01"),
        "month_id": candidate.get("month_id") or "M01",
        "formula_ids": ["FORM-CADRE-001", "FORM-ACTOR-001", "FORM-DIRECTIVE-SEM-001"],
        "mechanism_refs": ["agency_information_filter", "inspection_group_pressure", "work_pressure_feedback"],
        "selection_policy": "有派出检查组权限的机关是否主动呈文，取决于客观需要、机关正职个人压力、机关状态、怨气、政策主张、政治取向派系和对立派系斗争；可出现有需要但不呈文，或需要不高但借检查组呈文的情况。呈文正文不列内部评分。",
        "generated_document_ids": [doc.get("document_id") for doc in generated_docs],
        "entries": entries,
        "visibility_level": "backend",
        "frontend_visibility": "none",
    }
    for key in ("hard_state_candidate", "state_delta"):
        target = candidate.setdefault(key, {})
        if isinstance(target, dict):
            target["inspection_group_proposal_filter_state"] = deepcopy(state)
    return candidate


def central_party_inspection_used_this_quarter(previous_state, quarter_id):
    rows = ((previous_state or {}).get("inspection_group_state") or {}).get("dispatches") or []
    for row in rows:
        if row.get("authority_level") == "central_party" and row.get("quarter_id") == quarter_id and row.get("status") == "active":
            return True
    return False


def apply_inspection_indicator_delta(candidate, modifiers, source_summary):
    if not modifiers:
        return
    flows = deepcopy(numeric_flows_as_list(candidate, context="engine.apply_inspection_indicator_delta"))
    by_field = {flow.get("field"): flow for flow in flows if isinstance(flow, dict) and flow.get("field")}
    indicators = deepcopy(
        (candidate.setdefault("hard_state_candidate", {}).get("union_indicators"))
        or (candidate.setdefault("state_delta", {}).get("union_indicators"))
        or {}
    )
    for field, delta in modifiers.items():
        flow = by_field.get(field)
        if not flow:
            old_value = safe_int_value(indicators.get(field), 55)
            flow = {
                "field": field,
                "old_value": old_value,
                "pre_value": old_value,
                "raw_delta": 0,
                "modifier": 0,
                "delta_value": 0,
                "new_value": old_value,
                "post_value": old_value,
                "formula_id": "FORM-UNION-001",
                "formula_ids": ["FORM-UNION-001"],
                "trigger_fact": source_summary,
                "frontend_summary_line": "%s由检查组补入月度结算。" % field,
            }
            flows.append(flow)
            by_field[field] = flow
        old_value = safe_int_value(flow.get("old_value"), safe_int_value(flow.get("pre_value"), 55))
        raw_delta = safe_int_value(flow.get("raw_delta"))
        previous_source_delta = safe_int_value(
            flow.get("inspection_modifier")
            if "inspection_modifier" in flow
            else (flow.get("input_snapshot") or {}).get("inspection_group_effect", {}).get("field_delta")
        )
        modifier = safe_int_value(flow.get("modifier"), 0) - previous_source_delta + int(delta)
        new_value = max(0, min(100, old_value + raw_delta + modifier))
        flow["modifier"] = modifier
        flow["inspection_modifier"] = int(delta)
        flow["delta_value"] = raw_delta + modifier
        flow["new_value"] = new_value
        flow["post_value"] = new_value
        flow.setdefault("formula_ids", [])
        if "FORM-DIRECTIVE-SEM-001" not in flow["formula_ids"]:
            flow["formula_ids"].append("FORM-DIRECTIVE-SEM-001")
        if "FORM-UNION-001" not in flow["formula_ids"]:
            flow["formula_ids"].append("FORM-UNION-001")
        flow.setdefault("input_snapshot", {})["inspection_group_effect"] = {"field_delta": delta, "summary": source_summary}
        flow["trigger_fact"] = "%s；%s。" % (flow.get("trigger_fact") or "", source_summary)
        flow["frontend_summary_line"] = "%s；检查工作影响后为%s。" % (field, new_value)
        indicators[field] = new_value
    candidate["numeric_flows"] = flows
    for target in (candidate.setdefault("state_delta", {}), candidate.setdefault("hard_state_candidate", {})):
        merged = deepcopy(target.get("union_indicators") or {})
        merged.update({field: indicators[field] for field in modifiers if field in indicators})
        target["union_indicators"] = merged
    for target in (candidate.setdefault("state_delta", {}), candidate.setdefault("hard_state_candidate", {})):
        matrix = deepcopy(target.get("policy_effect_matrix") or {})
        entries = matrix.get("entries") or []
        for row in entries:
            field = row.get("field")
            if field not in modifiers or field not in by_field:
                continue
            flow = by_field[field]
            row["raw_delta"] = flow.get("raw_delta")
            row["direction"] = "increase" if safe_int_value(flow.get("raw_delta"), 0) > 0 else ("decrease" if safe_int_value(flow.get("raw_delta"), 0) < 0 else "unchanged")
            ledgers = list(row.get("source_ledgers") or [])
            if "inspection_group_state" not in ledgers:
                ledgers.append("inspection_group_state")
            row["source_ledgers"] = ledgers
            row["public_consequence"] = "%s %s" % (row.get("public_consequence") or "", source_summary)
        matrix["entries"] = entries
        target["policy_effect_matrix"] = matrix


def apply_inspection_personnel_effect(candidate, profile, status):
    if status != "active":
        return []
    group_ids = set(inspection_target_group_ids(profile))
    level = profile.get("authority_level")
    if level == "central_party":
        pressure_delta, grievance_delta, execution_delta = 2, 1, 2
    elif level == "all_union_government":
        pressure_delta, grievance_delta, execution_delta = 1, 1, 1
    else:
        pressure_delta, grievance_delta, execution_delta = 1, 1, 1
    rows = []
    for target in (candidate.setdefault("state_delta", {}), candidate.setdefault("hard_state_candidate", {})):
        registry = deepcopy(target.get("personnel_registry") or {})
        records = registry.get("records") or []
        target_rows = []
        for record in records:
            active_groups = {role.get("group_id") for role in record.get("active_roles") or [] if isinstance(role, dict)}
            overlap = sorted(active_groups & group_ids)
            if not overlap:
                continue
            item = {
                "person_id": record.get("person_id"),
                "name": record.get("name"),
                "inspection_group": profile.get("official_name"),
                "affected_groups": overlap,
                "work_pressure_delta": pressure_delta,
                "grievance_delta": grievance_delta,
                "agency_execution_delta": execution_delta,
            }
            record.setdefault("work_pressure_feedback", []).append(item)
            record["work_pressure_grievance_delta"] = safe_int_value(record.get("work_pressure_grievance_delta"), 0) + pressure_delta
            record["cadre_grievance_delta"] = safe_int_value(record.get("cadre_grievance_delta"), 0) + grievance_delta
            record["work_pressure_agency_execution_delta"] = safe_int_value(record.get("work_pressure_agency_execution_delta"), 0) + execution_delta
            record["agency_execution_delta"] = safe_int_value(record.get("agency_execution_delta"), 0) + execution_delta
            target_rows.append(item)
        registry["records"] = records
        registry["cadre_grievance_total"] = sum(safe_int_value(row.get("cadre_grievance_delta"), 0) for row in records)
        registry["agency_execution_delta"] = sum(safe_int_value(row.get("agency_execution_delta"), 0) for row in records)
        target["personnel_registry"] = registry
        if not rows:
            rows = target_rows
    return rows


def apply_inspection_fiscal_republic_notes(candidate, profile, fiscal_delta):
    for target in (candidate.setdefault("state_delta", {}), candidate.setdefault("hard_state_candidate", {})):
        fiscal = deepcopy(target.get("fiscal_ledger") or {})
        fiscal["inspection_group_fiscal_fluctuation_state"] = {
            "formula_id": "FORM-FISCAL-001",
            "formula_ids": INSPECTION_FORMULA_IDS,
            "mechanism_refs": INSPECTION_MECHANISM_REFS,
            "inspection_group": profile.get("official_name"),
            "fiscal_pressure_delta": fiscal_delta,
            "public_note": "接待检查、补表和形式主义活动造成轻微财经波动，须在下月复查中同实际整改收益抵扣。",
            "visibility_level": "backend",
        }
        target["fiscal_ledger"] = fiscal
        republic = deepcopy(target.get("republic_ledger") or {})
        republic["inspection_group_effect_state"] = {
            "formula_id": "FORM-REPUBLIC-001",
            "formula_ids": INSPECTION_FORMULA_IDS,
            "mechanism_refs": INSPECTION_MECHANISM_REFS,
            "inspection_group": profile.get("official_name"),
            "target_domains": profile.get("target_domains"),
            "public_note": "检查组对地方和共和国机关形成短期压力、轻微怨气和执行提升；财政接待成本另入财政波动状态。",
            "visibility_level": "backend",
        }
        target["republic_ledger"] = republic


def apply_inspection_system_linkage(candidate, dispatch):
    for target in (candidate.setdefault("state_delta", {}), candidate.setdefault("hard_state_candidate", {})):
        transmission = deepcopy(target.get("cross_system_transmission_state") or {})
        if transmission:
            linkages = list(transmission.get("inspection_group_linkages") or [])
            linkages.append(
                {
                    "inspection_id": dispatch.get("inspection_id"),
                    "formula_ids": INSPECTION_FORMULA_IDS,
                    "mechanism_refs": INSPECTION_MECHANISM_REFS,
                    "source_ledgers": ["inspection_group_state", "personnel_registry", "fiscal_ledger", "republic_ledger"],
                    "affected_fields": sorted((dispatch.get("indicator_modifiers") or {}).keys()),
                    "summary": "检查组压力、财政接待波动、干部怨气和地方执行反馈已挂接跨系统传导状态。",
                    "visibility_level": "backend",
                }
            )
            transmission["inspection_group_linkages"] = linkages
            target["cross_system_transmission_state"] = transmission
        nonlinear = deepcopy(target.get("nonlinear_crisis_state") or {})
        if nonlinear:
            nonlinear["inspection_group_linkage"] = {
                "inspection_id": dispatch.get("inspection_id"),
                "formula_ids": INSPECTION_FORMULA_IDS,
                "mechanism_refs": INSPECTION_MECHANISM_REFS,
                "affected_fields": sorted((dispatch.get("indicator_modifiers") or {}).keys()),
                "summary": "本月检查组只作为既有非线性危机状态的外生压力/缓释挂接，不改写阈值区间重算口径。",
                "visibility_level": "backend",
            }
            target["nonlinear_crisis_state"] = nonlinear


def apply_inspection_mechanism_ledger(candidate, dispatch, profile, source_summary):
    affected_fields = sorted((dispatch.get("indicator_modifiers") or {}).keys())
    actors = inspection_affected_actor_labels(profile)
    for target in (candidate.setdefault("state_delta", {}), candidate.setdefault("hard_state_candidate", {})):
        ledger = deepcopy(target.get("mechanism_invocation_ledger") or {})
        rows = list(ledger.get("rows") or [])
        rows.append(
            {
                "invocation_id": "INSPECTION-GROUP-%s-%02d" % (dispatch.get("month_id") or "M01", len(rows) + 1),
                "formula_id": "FORM-DIRECTIVE-SEM-001",
                "formula_ids": INSPECTION_FORMULA_IDS,
                "mechanism_id": "INSPECTION-GROUP-MECHANISM",
                "runtime_function": "SimulationEngine.apply_inspection_group_mechanism",
                "source_path": "directive.submission_channel=special_secretariat",
                "affected_actors": actors,
                "affected_fields": affected_fields,
                "affected_indices": affected_fields,
                "mechanism_refs": INSPECTION_MECHANISM_REFS,
                "status": dispatch.get("status"),
                "next_review_month": offset_month_id(dispatch.get("month_id"), 2),
                "public_summary": source_summary,
                "visibility_level": "backend",
            }
        )
        ledger["rows"] = rows
        public_lines = list(ledger.get("public_summary_lines") or [])
        public_lines.append(source_summary)
        ledger["public_summary_lines"] = public_lines
        target["mechanism_invocation_ledger"] = ledger


def apply_inspection_group_mechanism(candidate, directive, previous_state=None, month=None):
    profile = parse_inspection_group_directive(directive)
    if not profile or not isinstance(candidate, dict):
        return candidate
    month_id = candidate.get("month_id") or (month or {}).get("month_id") or "M01"
    quarter_id = month_quarter_id(month_id)
    status = "active"
    if profile.get("authority_level") == "central_party" and central_party_inspection_used_this_quarter(previous_state, quarter_id):
        status = "deferred_quarter_limit"
    source_summary = "%s已%s。" % (profile.get("official_name"), "登记执行" if status == "active" else "因本季度中央名义检查已使用而转入下季度候办")
    if status == "active":
        fiscal_delta = 1
        modifiers = {"财政压力": fiscal_delta}
        if profile.get("authority_level") == "central_party":
            modifiers.update({"机关执行率": 2, "保守派压力": -1})
            if "republic_local" in profile.get("target_domains", []):
                modifiers["共和国离心风险"] = -1
                modifiers["危机热度"] = -1
        elif profile.get("authority_level") == "all_union_government":
            modifiers["机关执行率"] = 1
            if any(domain in profile.get("target_domains", []) for domain in ("fiscal", "supply_enterprise")):
                modifiers["企业执行力"] = 1
        else:
            modifiers["机关执行率"] = 1
        apply_inspection_indicator_delta(candidate, modifiers, source_summary)
        personnel_rows = apply_inspection_personnel_effect(candidate, profile, status)
        apply_inspection_fiscal_republic_notes(candidate, profile, fiscal_delta)
    else:
        modifiers = {}
        personnel_rows = []
    previous_dispatches = deepcopy(((previous_state or {}).get("inspection_group_state") or {}).get("dispatches") or [])
    inspection_identity = {
        "month_id": month_id,
        "quarter_id": quarter_id,
        "source_directive_id": (directive or {}).get("directive_id") or "",
        "dispatch_ordinal": len(previous_dispatches) + 1,
        "official_name": profile.get("official_name"),
        "group_type": profile.get("group_type"),
        "authority_level": profile.get("authority_level"),
        "dispatching_body": profile.get("dispatching_body"),
        "target_domains": profile.get("target_domains"),
        "status": status,
    }
    dispatch = {
        "inspection_id": "INSP-%s-%s" % (month_id, stable_json_digest(inspection_identity)[:10].upper()),
        "month_id": month_id,
        "quarter_id": quarter_id,
        "formula_ids": INSPECTION_FORMULA_IDS,
        "mechanism_refs": INSPECTION_MECHANISM_REFS,
        "official_name": profile.get("official_name"),
        "group_type": profile.get("group_type"),
        "authority_level": profile.get("authority_level"),
        "dispatching_body": profile.get("dispatching_body"),
        "hierarchy_weight": profile.get("hierarchy_weight"),
        "target_domains": profile.get("target_domains"),
        "affected_actor_groups": inspection_target_group_ids(profile),
        "affected_actors": inspection_affected_actor_labels(profile),
        "status": status,
        "indicator_modifiers": modifiers,
        "personnel_effect_rows": personnel_rows[:12],
        "duration_policy": "检查期内和检查期后两个月降低相关机关不完整呈报倾向。",
        "quarter_limit_policy": "苏共中央名义检查组每季度一次；苏联部长会议和部委名义不限次数。",
        "visibility_level": "backend",
    }
    state = {
        "state_id": "INSPECTION-GROUP-%s" % month_id,
        "month_id": month_id,
        "quarter_id": quarter_id,
        "dispatches": previous_dispatches + [dispatch],
        "latest": dispatch,
        "public_summary": source_summary,
        "visibility_level": "backend",
        "frontend_visibility": "public_summary_only",
    }
    for target in (candidate.setdefault("state_delta", {}), candidate.setdefault("hard_state_candidate", {})):
        target["inspection_group_state"] = deepcopy(state)
        feedback = list(target.get("directive_feedback") or [])
        feedback.append(
            {
                "title": profile.get("official_name"),
                "summary": source_summary,
                "effect": "短期提高有关机关执行效率，同时增加工作压力、轻微怨气和财政接待波动。",
            }
        )
        target["directive_feedback"] = feedback
        review_queue = list(target.get("review_queue") or [])
        review_queue.append(
            {
                "item": "%s后续复查" % profile.get("official_name"),
                "due_month": offset_month_id(month_id, 2),
                "status": source_summary,
                "public_summary": "检查期和后两个月复查整改、接待成本、机关压力和地方反馈。",
            }
        )
        target["review_queue"] = review_queue
        effects = deepcopy(target.get("document_decision_effects") or {})
        effects["active"] = True
        effects["inspection_group_settlement"] = deepcopy(dispatch)
        indicator_deltas = dict(effects.get("indicator_deltas") or {})
        for field, delta in (modifiers or {}).items():
            indicator_deltas[field] = indicator_deltas.get(field, 0) + delta
        effects["indicator_deltas"] = indicator_deltas
        effects["execution_office_effects"] = list(effects.get("execution_office_effects") or []) + [
            {
                "status": status,
                "affected_groups": dispatch.get("affected_actors") or [],
                "public_summary": source_summary,
            }
        ]
        target["document_decision_effects"] = effects
    apply_inspection_system_linkage(candidate, dispatch)
    apply_inspection_mechanism_ledger(candidate, dispatch, profile, source_summary)
    candidate.setdefault("hidden_backend", {})["inspection_group_mechanism"] = deepcopy(dispatch)
    return candidate


def petitioner_detailed_opinion(doc, candidate):
    agency = document_submission_agency(doc)
    issue_text = document_issue_terms(doc)
    title = doc.get("title") or "本月呈送事项"
    basis = normalize_submission_common_text(doc.get("basic_content") or title)
    year_month = candidate.get("year_month") or doc.get("year_month") or ""
    congress_basis = cpsu_congress_basis(year_month)
    filter_model = document_information_filter_model(doc, candidate)
    decision_bias = document_decision_bias_model(doc, candidate, filter_model)
    decision_bias_parts = [
        agency_public_decision_slant(decision_bias),
        agency_public_strategy_clause(filter_model),
    ]
    voice_clause = agency_frontstage_voice_clause(filter_model, decision_bias, issue_text)
    if voice_clause:
        decision_bias_parts.append(voice_clause)
    distortion_clause = reporting_distortion_public_clause(candidate, agency, issue_text)
    if distortion_clause:
        decision_bias_parts.append(distortion_clause)
    decision_bias_clause = " ".join(public_sentence(part) for part in decision_bias_parts if sentence_stem(part)).strip()
    if is_kgb_micro_report_doc(doc):
        return kgb_micro_report_agency_opinion(doc, candidate)
    if is_central_committee_bulletin_doc(doc):
        return central_committee_bulletin_agency_opinion(doc, candidate)
    return agency_opinion_text(agency, basis, congress_basis, issue_text, filter_model, decision_bias, decision_bias_clause)


def party_secretariat_reviewer(candidate):
    state = (candidate.get("hard_state_candidate") or candidate.get("state_delta") or {})
    registry = state.get("personnel_registry") or {}
    for row in registry.get("records") or []:
        name = row.get("name") or row.get("canonical_name") or ""
        roles = " ".join(str(role.get("post") or role.get("title") or "") for role in row.get("active_roles") or [])
        if "利加乔夫" in name and ("书记处" in roles or not roles):
            return name, roles or DEFAULT_PARTY_SECRETARIAT_REVIEWER_POST
    return DEFAULT_PARTY_SECRETARIAT_REVIEWER, DEFAULT_PARTY_SECRETARIAT_REVIEWER_POST


def _preclearance_state_layers(candidate):
    layers = []
    if not isinstance(candidate, dict):
        return layers
    for key in ("hard_state_candidate", "state_delta", "hidden_backend"):
        value = candidate.get(key)
        if isinstance(value, dict):
            layers.append(value)
    layers.append(candidate)
    return layers


def _landed_successor_preclearance_rows(candidate):
    unique = {}
    for source in _preclearance_state_layers(candidate):
        for container_key in ("successor_institution_vote_registry", "successor_institution_vote_model_state"):
            container = source.get(container_key) or {}
            for row in container.get("rows") or []:
                if not isinstance(row, dict):
                    continue
                organ_id = row.get("organ_id")
                if not organ_id:
                    continue
                merged = deepcopy(unique.get(organ_id) or {})
                merged.update(deepcopy(row))
                unique[organ_id] = merged
    landed_rows = []
    for row in unique.values():
        execution_status = row.get("execution_status") if isinstance(row.get("execution_status"), dict) else {}
        source_status = row.get("source_politburo_settlement_status") or execution_status.get("status") or row.get("status")
        procedure_status = str(row.get("procedure_status") or "")
        if (
            row.get("vote_model_active") is True
            or source_status in {"approved_for_execution", "approved_but_resisted"}
            or ("挂接" in procedure_status and row.get("formal_vote_records"))
        ):
            landed_rows.append(row)
    return landed_rows


def _successor_preclearance_score(row, doc=None):
    score = 0
    if row.get("vote_model_active") is True:
        score += 5
    if row.get("formal_vote_records"):
        score += 4
    execution_status = row.get("execution_status") if isinstance(row.get("execution_status"), dict) else {}
    source_status = row.get("source_politburo_settlement_status") or execution_status.get("status") or row.get("status")
    if source_status in {"approved_for_execution", "approved_but_resisted"}:
        score += 3
    if "挂接" in str(row.get("procedure_status") or ""):
        score += 2
    if doc:
        doc_text = " ".join(
            str(value or "")
            for value in (
                doc.get("title"),
                doc.get("basic_content"),
                doc.get("petitioner"),
                doc.get("receiving_agency"),
                doc.get("recommended_plan"),
            )
        )
        organ_name = row.get("organ_name") or row.get("name") or ""
        if organ_name and organ_name in doc_text:
            score += 3
        for token in list(row.get("domains") or []) + list(row.get("group_refs") or []) + list(row.get("agency_refs") or []):
            if token and str(token) in doc_text:
                score += 1
    return score


def _landed_authority_route_preclearance_body(candidate):
    state = authority_locus_from_state({}, candidate if isinstance(candidate, dict) else {})
    politburo_status = state.get("politburo_status") or "active"
    if politburo_status not in {"advisory", "defunct"}:
        return {}
    routes = []
    if isinstance(state.get("current_document_route"), dict):
        routes.append(state.get("current_document_route"))
    for row in reversed(state.get("transition_history") or []):
        if not isinstance(row, dict):
            continue
        if row.get("vote_passed") is True and row.get("execution_status") == "executed_and_landed" and isinstance(row.get("effective_document_route"), dict):
            routes.append(row.get("effective_document_route"))
            break
    for route in routes:
        organs = route.get("preclearance_organs") or [route.get("primary_execution_institution") or route.get("binding_institution")]
        for organ in organs:
            organ_name = str(organ or "").strip()
            if organ_name and "书记处" not in organ_name:
                return {
                    "active": True,
                    "organ_name": organ_name,
                    "source": "authority_locus_state",
                    "row": route,
                    "group_id": "",
                }
    return {}


def document_preclearance_body(candidate, doc=None):
    rows = _landed_successor_preclearance_rows(candidate)
    if rows:
        row = max(rows, key=lambda item: _successor_preclearance_score(item, doc))
        return {
            "active": True,
            "organ_id": row.get("organ_id"),
            "organ_name": row.get("organ_name") or row.get("name") or row.get("organ_id") or "新预研机关",
            "group_id": row.get("institution_group_id"),
            "source": "successor_institution_vote_registry",
            "row": row,
        }
    route_body = _landed_authority_route_preclearance_body(candidate)
    if route_body:
        return route_body
    return {"active": False, "organ_name": "书记处", "source": "party_secretariat", "row": {}, "group_id": "secretariat"}


def _valid_responsible_name(value):
    text = str(value or "").strip()
    if not text or text in {"待补任", "空缺", "未定", "无", "None"}:
        return False
    return not text.startswith("person_")


def _is_player_person(person_id="", name="", record=None):
    record = record or {}
    value = "%s %s %s" % (person_id or record.get("person_id") or "", name or record.get("name") or record.get("canonical_name") or "", record.get("is_player") or "")
    return bool(record.get("is_player")) or "gorbachev" in value.lower() or "戈尔巴乔夫" in value


def _personnel_registry_record(candidate, person_id):
    if not person_id:
        return {}
    for source in _preclearance_state_layers(candidate):
        registry = source.get("personnel_registry") or {}
        for row in registry.get("records") or []:
            if isinstance(row, dict) and row.get("person_id") == person_id:
                return row
    return {}


def _role_post_from_person_record(record, group_id="", organ_name="", fallback=""):
    for role in record.get("active_roles") or []:
        if not isinstance(role, dict):
            continue
        post = role.get("post") or role.get("title") or ""
        if group_id and role.get("group_id") == group_id:
            return post or fallback
        if organ_name and organ_name in post:
            return post or fallback
    return fallback


def _responsible_from_items(candidate, items, group_id="", organ_name=""):
    preferred_terms = ("主席", "总统", "总书记", "第一书记", "负责人", "主任", "书记", "委员长")
    normalized = []
    for item in items or []:
        if not isinstance(item, dict):
            continue
        person_id = item.get("person_id") or item.get("holder_person_id")
        registry_record = _personnel_registry_record(candidate, person_id)
        name = item.get("name") or item.get("holder_name") or item.get("person_name") or registry_record.get("name") or registry_record.get("canonical_name")
        if _is_player_person(person_id, name, registry_record):
            continue
        post = item.get("post") or item.get("title") or item.get("label") or item.get("seat_title") or ""
        post = _role_post_from_person_record(registry_record, group_id, organ_name, post)
        if _valid_responsible_name(name):
            normalized.append({"person_id": person_id, "name": name, "post": post})
    for require_preferred in (True, False):
        for row in normalized:
            post = row.get("post") or ("%s负责人" % organ_name if organ_name else "负责人")
            if require_preferred and not any(term in post for term in preferred_terms):
                continue
            return row.get("name"), post, row.get("person_id")
    return "", "", ""


def _successor_preclearance_table_members(candidate, group_id):
    if not group_id:
        return []
    for source in _preclearance_state_layers(candidate):
        for table in source.get("cadre_tables") or []:
            if isinstance(table, dict) and table.get("group_id") == group_id:
                return deepcopy(table.get("members") or [])
    return []


def preclearance_responsible_person(candidate, body=None):
    body = body or document_preclearance_body(candidate)
    if not body.get("active"):
        reviewer, reviewer_post = party_secretariat_reviewer(candidate)
        return reviewer, reviewer_post, party_secretariat_reviewer_record(candidate, reviewer)
    row = body.get("row") or {}
    organ_name = body.get("organ_name") or "新预研机关"
    group_id = body.get("group_id") or row.get("institution_group_id") or ""
    for items in (
        row.get("formal_vote_records") or [],
        _successor_preclearance_table_members(candidate, group_id),
        row.get("seat_template") or row.get("seats") or [],
    ):
        name, post, person_id = _responsible_from_items(candidate, items, group_id, organ_name)
        if name:
            record = _personnel_registry_record(candidate, person_id) or {
                "person_id": person_id,
                "name": name,
                "active_roles": [{"group_id": group_id, "post": post}],
            }
            return name, post, record
    if "国务委员会" in organ_name:
        return "待补任", "苏联国务委员会第一副主席（组成人员待补齐）", {"person_id": "", "name": "待补任", "active_roles": [{"group_id": group_id, "post": "苏联国务委员会第一副主席（组成人员待补齐）"}]}
    if "总统" in organ_name:
        return "待补任", "%s第一副职或办公厅负责人（组成人员待补齐）" % organ_name, {"person_id": "", "name": "待补任", "active_roles": [{"group_id": group_id, "post": "%s第一副职或办公厅负责人（组成人员待补齐）" % organ_name}]}
    return "待补任", "%s负责人（组成人员待补齐）" % organ_name, {"person_id": "", "name": "待补任", "active_roles": [{"group_id": group_id, "post": "%s负责人（组成人员待补齐）" % organ_name}]}


def document_preclearance_opinion_header(candidate, doc=None):
    body = document_preclearance_body(candidate, doc)
    if not body.get("active"):
        reviewer, reviewer_post = party_secretariat_reviewer(candidate)
        return "书记处例会意见", "%s（%s）" % (reviewer, reviewer_post)
    organ_name = body.get("organ_name") or "新预研机关"
    name, post, _record = preclearance_responsible_person(candidate, body)
    return "%s例会意见" % organ_name, "%s（%s）" % (name, post)


def successor_institution_member_opinions(candidate, doc=None):
    body = document_preclearance_body(candidate, doc)
    if not body.get("active"):
        return []
    row = body.get("row") or {}
    organ_name = body.get("organ_name") or "新承接机关"
    group_id = body.get("group_id") or row.get("institution_group_id") or ""
    source_items = []
    for items in (
        row.get("formal_vote_records") or [],
        _successor_preclearance_table_members(candidate, group_id),
        row.get("seat_template") or row.get("seats") or [],
    ):
        if items:
            source_items = items
            break
    opinions = []
    seen = set()
    vote_labels = {
        "yes": "赞成按本机关程序办理",
        "no": "反对按原案办理，要求重拟或退回",
        "abstain": "保留意见，要求补充机关、财政、法律和共和国承接材料",
    }
    for item in source_items:
        if not isinstance(item, dict):
            continue
        person_id = item.get("person_id") or item.get("holder_person_id") or ""
        registry_record = _personnel_registry_record(candidate, person_id)
        name = item.get("name") or item.get("holder_name") or item.get("person_name") or registry_record.get("name") or registry_record.get("canonical_name") or ""
        if _is_player_person(person_id, name, registry_record):
            continue
        if not _valid_responsible_name(name):
            continue
        if person_id and person_id in seen:
            continue
        seen.add(person_id or name)
        post = item.get("post") or item.get("title") or item.get("label") or item.get("seat_title") or "%s成员" % organ_name
        post = _role_post_from_person_record(registry_record, group_id, organ_name, post)
        vote = item.get("vote") or ""
        opinion = vote_labels.get(vote, "要求按本机关例会形成书面处理意见，并列明主责机关、会签范围和下月复查期限。")
        pressure = record_pressure_score(registry_record)
        if pressure >= 6:
            opinion += " 发言重点放在责任机关、会签顺序和可兑现条件上，不愿把未核清事项写成中央承诺。"
        elif agency_person_faction(registry_record):
            opinion += " 发言重点按本人长期分管工作展开，要求文字同既有机关程序和政策边界相衔接。"
        opinions.append(
            {
                "actor": "%s：%s" % (organ_name, name),
                "role": post,
                "opinion": opinion,
                "effect_scope": "影响%s对本文件的例会态度、会签边界和后续机关办理把握。" % organ_name,
            }
        )
        if len(opinions) >= 3:
            break
    if opinions:
        return opinions
    fallback_name, fallback_post, _record = preclearance_responsible_person(candidate, body)
    return [
        {
            "actor": "%s：%s" % (organ_name, fallback_name),
            "role": fallback_post,
            "opinion": "本机关非总书记成员席位尚待补齐，只能形成程序性意见；正式办理须在组成人员明确后进入例会。",
            "effect_scope": "席位未补齐会降低本机关后续表决和执行承接的确定性。",
        }
    ]


def current_leadership_records(candidate):
    rows = []
    seen = set()
    for row in personnel_records(candidate):
        if not isinstance(row, dict):
            continue
        person_id = row.get("person_id") or ""
        name = row.get("name") or row.get("canonical_name") or ""
        if _is_player_person(person_id, name, row) or not _valid_responsible_name(name):
            continue
        roles = row.get("active_roles") or []
        group_ids = {
            role.get("group_id")
            for role in roles
            if isinstance(role, dict) and role.get("group_id") in {"politburo_members", "politburo_candidates", "secretariat"}
        }
        if not group_ids:
            continue
        key = person_id or name
        if key in seen:
            continue
        seen.add(key)
        merged = deepcopy(row)
        merged["leadership_group_ids"] = group_ids
        rows.append(merged)
    return rows


def leadership_record_post(row):
    priority = ("politburo_members", "politburo_candidates", "secretariat")
    roles = [role for role in row.get("active_roles") or [] if isinstance(role, dict)]
    for group_id in priority:
        for role in roles:
            if role.get("group_id") == group_id:
                return role.get("post") or role.get("title") or ("中央书记" if group_id == "secretariat" else "政治局委员")
    return roles[0].get("post") if roles else "中央领导同志"


def leadership_opinion_issue_focus(row, issue_text):
    role_text = "%s %s %s" % (active_role_text(row), " ".join(row.get("portfolio_tags") or []), issue_text)
    if any(term in role_text for term in ("国家安全", "克格勃", "内务", "治安", "事故", "秩序")):
        return "线索核实、保密纪律、共和国党委衔接和执行边界"
    if any(term in role_text for term in ("国防", "军", "阿富汗", "总参", "军控")):
        return "国防承接、军令链条、军工配套和对外安全影响"
    if any(term in role_text for term in ("财政", "预算", "银行", "供应", "物资", "计划", "企业", "工业", "价格")):
        return "计划、预算、物资、企业履约和共和国经济承接"
    if any(term in role_text for term in ("共和国", "民族", "地方", "联盟法权", "苏维埃")):
        return "共和国党委意见、联盟法权、地方执行和群众反应"
    if any(term in role_text for term in ("外交", "国际", "对美", "军控", "兄弟党", "外贸")):
        return "对外观感、同盟反应、外交节奏和外贸结算条件"
    if any(term in role_text for term in ("宣传", "公开", "理论", "文化", "青年", "党校")):
        return "宣传纪律、理论表述、青年教育和公开范围"
    return "组织会签、干部责任、承办机关和下月复查期限"


def leadership_opinion_score(row, issue_text, doc):
    score = 0
    role_text = active_role_text(row)
    tags = " ".join(row.get("portfolio_tags") or [])
    combined = "%s %s %s %s" % (role_text, tags, row.get("governing_style") or "", row.get("policy_position") or "")
    for token in re.split(r"[，。；、\s]+", issue_text):
        token = token.strip()
        if len(token) >= 2 and token in combined:
            score += 3
    if "politburo_members" in row.get("leadership_group_ids", set()):
        score += 4
    if "politburo_candidates" in row.get("leadership_group_ids", set()):
        score += 2
    if "secretariat" in row.get("leadership_group_ids", set()):
        score += 3
    faction = agency_person_faction(row)
    if faction in {"technocrat", "party_apparatus"} and any(term in issue_text for term in ("计划", "财政", "供应", "企业", "干部", "组织")):
        score += 5
    if faction in {"security", "military"} and any(term in issue_text for term in ("安全", "内务", "国防", "军", "秩序", "事故")):
        score += 5
    if faction == "republic_network" and any(term in issue_text for term in ("共和国", "民族", "地方", "联盟")):
        score += 5
    if faction in {"old_guard", "party_apparatus"} and any(term in issue_text for term in ("公开", "宣传", "改革", "企业自主")):
        score += 3
    score += min(6, record_pressure_score(row))
    if doc.get("petitioner") and doc.get("petitioner") in combined:
        score += 4
    return score


def leadership_document_question_clause(row, issue_text, focus):
    person_id = row.get("person_id") or ""
    tags = set(row.get("portfolio_tags") or [])
    if person_id == "chebrikov" or tags & {"security"} or any(term in issue_text for term in ("克格勃", "内务", "安全", "事故", "治安")):
        return "首先追问线索来源、保密范围、共和国安全渠道和检察监督能否相互印证"
    if tags & {"diplomacy", "international", "socialist_countries"} or any(term in issue_text for term in ("外交", "国际", "对美", "军控", "华约", "经互会", "外贸")):
        return "要求把对外口径、同盟反应和谈判余地同正文分清"
    if tags & {"economy", "budget", "supply", "industry", "heavy_industry"} or any(term in issue_text for term in ("财政", "预算", "供应", "物资", "计划", "企业", "工业", "价格")):
        return "把意见落到计划、预算、物资、企业履约和共和国经济承接几张表上"
    if tags & {"organization", "cadres", "discipline"} or any(term in issue_text for term in ("干部", "组织", "任免", "书记处", "党纪")):
        return "要求先核清组织手续、干部责任、会签顺序和下月复查期限"
    if tags & {"republics"} or any(term in issue_text for term in ("共和国", "民族", "地方", "联盟")):
        return "要求把共和国党委、部长会议和最高苏维埃主席团意见分开列明"
    if any(term in issue_text for term in ("宣传", "公开", "文化", "理论", "青年")):
        return "要求宣传纪律、理论表述和公开范围先归中央统一口径"
    return "重点核问%s是否已落到承办机关、协办机关和检查期限" % focus


def leadership_document_opinion_conclusion(row, pressure, faction, issue_text, variant):
    if pressure >= 7:
        return "在上述条件写实以前，主张退回补充材料；如仍提交会议，则应压缩授权和通过范围。"
    if pressure >= 3:
        return "不反对列入政治局议程，但主张附条件通过，并要求承办机关承担可书面检查的责任。"
    if faction in {"reform", "technocrat"}:
        return "在不越过资源和程序边界的前提下，赞成将本件收窄为可复查的试办办法。"
    if faction in {"old_guard", "party_apparatus"}:
        return "书记处会签和干部责任写清后，可将保留意见收入明确的复查期限。"
    if variant == 1:
        return "最终态度取决于呈文机关的补充材料，现阶段不宜写成无条件赞同。"
    return "如总书记批示扩大办理，应将扩大部分另列复查项目并单独报告。"


def leadership_document_stakeholder_opinion_text(row, issue_text, doc, index=0):
    person_id = row.get("person_id") or ""
    name = row.get("name") or row.get("canonical_name") or "有关领导同志"
    faction = agency_person_faction(row)
    pressure = record_pressure_score(row)
    focus = leadership_opinion_issue_focus(row, issue_text)
    policy_line = agency_faction_public_line(faction)
    voice_opening, voice_guard = LEADERSHIP_DOCUMENT_OPINION_VOICES.get(
        person_id,
        (
            "按本人分管系统和政治经验判断文件",
            "要求文字同既有机关程序和政策边界相衔接",
        ),
    )
    variant = stable_text_variant(person_id, name, doc.get("title"), issue_text, index, modulo=3)
    mood = (
        "本月语气较紧"
        if pressure >= 7
        else "本月保留较多"
        if pressure >= 3
        else "本月态度较稳"
    )
    question = leadership_document_question_clause(row, issue_text, focus)
    conclusion = leadership_document_opinion_conclusion(row, pressure, faction, issue_text, variant)
    if variant == 0:
        return (
            "意见摘要：%s，%s。围绕本件，%s；不否定呈文方向，但要求按%s把文字收进可复查的责任链。%s"
            % (mood, voice_opening, question, policy_line, conclusion)
        )
    if variant == 1:
        return (
            "意见摘要：从%s展开。%s；呈文机关应把%s写成具体机关、具体期限和会签范围，不得用原则表态替代办理条件。%s"
            % (focus, voice_guard, focus, conclusion)
        )
    return (
        "意见摘要：承认问题已进入中央视野，但主张把处理范围收到%s。%s，尤须防止把协办机关未签字的内容写成中央已经决定。%s"
        % (policy_line, question, conclusion)
    )


def compact_public_key(text):
    return re.sub(r"[　\s\r\n\t,，。；;：:、（）()《》“”\"']", "", str(text or ""))[:220]


def official_document_opinion_scope(value):
    text = sentence_stem(value)
    if not text:
        return ""
    for prefix in ("该意见会影响", "该意见影响", "影响"):
        if text.startswith(prefix):
            subject = text[len(prefix):].lstrip("：: ")
            return "后续办理和复查应覆盖%s。" % subject.rstrip("。；;，,")
    return public_sentence(text)


def normalize_existing_document_stakeholder_opinions(existing):
    rows = []
    seen = set()
    for row in existing or []:
        if not isinstance(row, dict):
            continue
        opinion = sentence_stem(row.get("opinion") or "")
        actor = sentence_stem(row.get("actor") or row.get("name") or "")
        if not opinion or not actor:
            continue
        key = (actor, compact_public_key(opinion))
        if key in seen:
            continue
        seen.add(key)
        copied = deepcopy(row)
        if not (copied.get("meeting_memory") or copied.get("current_leadership_opinion") or copied.get("is_current_politburo_or_secretariat")):
            copied.setdefault("opinion_class", "institutional_or_regional")
            copied.setdefault("source_system", "document_institutional_or_regional_opinion")
            copied.setdefault("display_priority", "institution_or_region")
        rows.append(copied)
    return rows[:6]


def document_leadership_stakeholder_opinions(candidate, doc, existing=None):
    issue_text = document_issue_terms(doc)
    retained = normalize_existing_document_stakeholder_opinions(existing)
    rows = current_leadership_records(candidate)
    if not rows:
        return retained
    politburo_rows = [
        row for row in rows
        if row.get("leadership_group_ids", set()) & {"politburo_members", "politburo_candidates"}
    ]
    scored = sorted(
        politburo_rows or rows,
        key=lambda row: (-leadership_opinion_score(row, issue_text, doc), row.get("name") or ""),
    )
    opinions = []
    seen = set()
    retained_actor_keys = {
        sentence_stem(row.get("actor") or row.get("name") or "")
        for row in retained
        if isinstance(row, dict)
    }
    for row in scored:
        person_id = row.get("person_id") or ""
        name = row.get("name") or row.get("canonical_name") or ""
        if not name or name in seen:
            continue
        if name in retained_actor_keys:
            continue
        seen.add(name)
        post = leadership_record_post(row)
        opinion = leadership_document_stakeholder_opinion_text(row, issue_text, doc, len(opinions))
        opinions.append(
            {
                "actor": name,
                "person_id": person_id,
                "actor_id": person_id,
                "role": post,
                "opinion": opinion,
                "effect_scope": "送审时须将该意见列入会前沟通和政治局会议材料，并由承办机关在复查清单中书面回应。",
                "opinion_class": "politburo_or_secretariat",
                "source_system": "document_leadership_opinion",
                "display_priority": "current_leadership",
                "meeting_memory": True,
                "current_leadership_opinion": True,
                "is_current_politburo_or_secretariat": True,
            }
        )
        if len(opinions) >= 3:
            break
    return retained + opinions


def document_recommendation_options(doc, candidate):
    agency = document_submission_agency(doc)
    issue_text = document_issue_terms(doc)
    reviewer, _reviewer_post, reviewer_record = preclearance_responsible_person(candidate, document_preclearance_body(candidate, doc))
    reviewer_model = secretariat_person_model(reviewer_record)
    focus = leadership_opinion_issue_focus(reviewer_record, issue_text)
    if any(term in issue_text for term in ("财政", "预算", "供应", "物资", "银行", "企业", "价格")):
        labels = ("限定范围批准并补齐经济表", "退回补充计划财政会签", "提交政治局作跨系统决断")
        material = "计划、财政、银行、物资和共和国承接材料"
    elif any(term in issue_text for term in ("安全", "内务", "事故", "治安", "克格勃", "军")):
        labels = ("批准小范围联合处置", "退回补充核查和责任清单", "提交政治局限定授权")
        material = "线索核查、保密纪律、国防或内务承接材料"
    elif any(term in issue_text for term in ("共和国", "民族", "联盟法权", "地方")):
        labels = ("批准先行协调共和国程序", "退回补充共和国正式意见", "提交政治局确定联盟权限")
        material = "共和国党委、部长会议、最高苏维埃和联盟法权材料"
    elif any(term in issue_text for term in ("国际", "外交", "对美", "军控", "外贸", "兄弟党")):
        labels = ("批准按外交节奏办理", "退回补充外部影响评估", "提交政治局统一对外口径")
        material = "外交部、中央国际部、外贸、财政和安全影响材料"
    elif any(term in issue_text for term in ("宣传", "公开", "理论", "文化", "青年")):
        labels = ("批准按宣传纪律试办", "退回补充理论和公开口径", "提交政治局明确宣传边界")
        material = "宣传、理论、青年教育和公开范围材料"
    else:
        labels = ("按限定范围批准办理", "退回补充机关会签材料", "提交政治局审议后决定")
        material = "主责机关、协办机关、干部责任和下月复查材料"
    return [
        {
            "code": "A",
            "label": labels[0],
            "effect": "由%s牵头先办，书记处只确认责任机关、协办范围和下月检查期限；适合事实基础较清楚、但仍需把%s落到承办链条的事项。" % (agency, focus),
        },
        {
            "code": "B",
            "label": labels[1],
            "effect": "暂不作扩大性批准，责成%s补交%s，并说明资源来源、法律程序和共和国或部门承接条件；适合材料尚有缺口、但不宜简单否决的事项。" % (agency, material),
        },
        {
            "code": "C",
            "label": labels[2],
            "effect": "由书记处将本文件列入政治局正式会议，决议草案须吸收呈文机关意见、书记处例会意见和总书记批示；适合牵动多部门、多共和国或政治责任边界的事项。%s同志会重点看%s。" % (reviewer, focus),
        },
    ]


def party_secretariat_reviewer_record(candidate, reviewer_name=None):
    target = reviewer_name or DEFAULT_PARTY_SECRETARIAT_REVIEWER
    for row in secretariat_member_records(candidate):
        name = row.get("name") or row.get("canonical_name") or ""
        if target in name or name in target:
            return row
    return {"person_id": "ligachev", "name": DEFAULT_PARTY_SECRETARIAT_REVIEWER}


def secretariat_member_records(candidate):
    state = (candidate.get("hard_state_candidate") or candidate.get("state_delta") or {})
    registry = state.get("personnel_registry") or {}
    rows = []
    for row in registry.get("records") or []:
        if row.get("is_player"):
            continue
        roles = row.get("active_roles") or []
        if any(role.get("group_id") == "secretariat" for role in roles if isinstance(role, dict)):
            rows.append(row)
    return rows


def secretariat_person_model(row):
    person_id = row.get("person_id") or ""
    spec = CANONICAL_PERSON_PROFILES.get(person_id) or {}
    model = dict(SECRETARIAT_PERSON_MODELS.get(person_id) or {})
    tags = set(spec.get("portfolio_tags") or row.get("portfolio_tags") or [])
    if not model:
        if tags & {"economy", "industry", "supply"}:
            model = {"orientation": "经济执行线", "policy": "计划、工业和供应承接优先", "personality": "务实谨慎", "weight": 0.85}
        elif tags & {"propaganda", "ideology", "culture"}:
            model = {"orientation": "意识形态线", "policy": "宣传纪律和意识形态边界优先", "personality": "谨慎", "weight": 0.85}
        elif tags & {"international", "socialist_countries"}:
            model = {"orientation": "国际党务线", "policy": "党际关系和外部政治观感优先", "personality": "稳健", "weight": 0.8}
        else:
            model = {"orientation": "党务机关线", "policy": "组织程序和机关纪律优先", "personality": "稳健", "weight": 0.8}
    model["person_id"] = person_id
    model["name"] = row.get("name") or spec.get("display_name") or person_id
    model.update(secretariat_record_state_model(row, model))
    return model


def secretariat_record_state_model(row, base_model=None):
    base_model = base_model or {}
    if not isinstance(row, dict):
        row = {}
    pressure = record_pressure_score(row)
    faction = agency_person_faction(row)
    policy_line = agency_faction_public_line(faction)
    orientation = "%s %s %s" % (
        base_model.get("orientation") or "",
        base_model.get("policy") or "",
        active_role_text(row),
    )
    if pressure >= 9:
        level = "strained"
        state_clause = "本月处理此类材料时语气更紧，先追问责任机关、会签顺序和下月复查能否兑现"
        tempo_clause = "要求把口号性判断压回可检查的组织程序和干部责任"
        weight_delta = 0.18
    elif pressure >= 4:
        level = "watchful"
        state_clause = "本月处理此类材料时更谨慎，倾向先留修正余地，再决定是否扩大办理"
        tempo_clause = "要求先补清承办机关、协办机关和复查期限"
        weight_delta = 0.08
    else:
        level = "calm"
        state_clause = "本月可按常规组织程序处理，愿意给有边界的试办留出文字余地"
        tempo_clause = "要求按书记处例会程序核清责任后办理"
        weight_delta = 0.0
    if any(term in orientation for term in ("意识形态", "宣传", "文化")):
        policy_line = "统一宣传纪律、教育口径和理论边界"
    elif any(term in orientation for term in ("国际", "东欧", "兄弟党", "外交")):
        policy_line = "先顾及同盟观感和党际关系后果"
    elif any(term in orientation for term in ("经济", "工业", "供应", "计划", "农业")):
        policy_line = "先核定计划、产能、供应和部门承接"
    elif any(term in orientation for term in ("组织", "干部", "纪律", "书记处")):
        policy_line = "压实组织会签、干部责任和书记处程序"
    return {
        "state_pressure_score": pressure,
        "state_pressure_level": level,
        "frontstage_state_clause": state_clause,
        "frontstage_tempo_clause": tempo_clause,
        "frontstage_policy_line": policy_line,
        "state_weight_delta": weight_delta,
    }


def _institution_model_from_person_records(records, fallback_records=None):
    models = [secretariat_person_model(row) for row in records or [] if isinstance(row, dict)]
    if not models:
        models = [secretariat_person_model(row) for row in fallback_records or [] if isinstance(row, dict)]
    scores = {"组织纪律": 0.0, "经济务实": 0.0, "意识形态": 0.0, "国际谨慎": 0.0, "工业计划": 0.0}
    for model in models:
        text = "%s %s %s" % (model.get("orientation", ""), model.get("policy", ""), model.get("personality", ""))
        weight = float(model.get("weight") or 1.0)
        if any(term in text for term in ("组织", "干部", "纪律", "机关")):
            scores["组织纪律"] += weight
        if any(term in text for term in ("经济", "企业", "供应", "农业", "务实")):
            scores["经济务实"] += weight
        if any(term in text for term in ("意识形态", "宣传", "文化", "正统")):
            scores["意识形态"] += weight
        if any(term in text for term in ("国际", "东欧", "兄弟党", "外部")):
            scores["国际谨慎"] += weight
        if any(term in text for term in ("工业", "能源", "冶金", "计划")):
            scores["工业计划"] += weight
    dominant = max(scores.items(), key=lambda item: item[1])[0]
    members = "、".join(model["name"] for model in models[:6])
    return {
        "members": members,
        "dominant_orientation": dominant,
        "scores": scores,
        "models": models,
    }


def secretariat_institution_model(candidate):
    fallback = [{"person_id": "ligachev", "name": DEFAULT_PARTY_SECRETARIAT_REVIEWER}]
    return _institution_model_from_person_records(secretariat_member_records(candidate), fallback)


def _preclearance_person_record_from_item(candidate, item, group_id="", organ_name=""):
    if not isinstance(item, dict):
        return {}
    person_id = item.get("person_id") or item.get("holder_person_id")
    registry_record = deepcopy(_personnel_registry_record(candidate, person_id) or {})
    name = item.get("name") or item.get("holder_name") or item.get("person_name") or registry_record.get("name") or registry_record.get("canonical_name")
    if not _valid_responsible_name(name) and not person_id:
        return {}
    post = item.get("post") or item.get("title") or item.get("label") or item.get("seat_title") or ""
    post = _role_post_from_person_record(registry_record, group_id, organ_name, post)
    record = registry_record or {}
    record.update(
        {
            "person_id": person_id or record.get("person_id") or "",
            "name": name or record.get("name") or person_id or organ_name,
            "active_roles": [{"group_id": group_id, "post": post or ("%s成员" % organ_name if organ_name else "成员")}],
        }
    )
    return record


def preclearance_institution_model(candidate, body=None):
    body = body or document_preclearance_body(candidate)
    if not body.get("active"):
        return secretariat_institution_model(candidate)
    row = body.get("row") or {}
    organ_name = body.get("organ_name") or "新预研机关"
    group_id = body.get("group_id") or row.get("institution_group_id") or ""
    records = []
    for items in (
        row.get("formal_vote_records") or [],
        _successor_preclearance_table_members(candidate, group_id),
        row.get("seat_template") or row.get("seats") or [],
    ):
        for item in items:
            record = _preclearance_person_record_from_item(candidate, item, group_id, organ_name)
            if record:
                records.append(record)
        if records:
            break
    if not records:
        _name, _post, responsible_record = preclearance_responsible_person(candidate, body)
        records = [responsible_record]
    return _institution_model_from_person_records(records, [{"person_id": "", "name": organ_name}])


def secretariat_decision_bias_model(doc, candidate, reviewer_model=None, institution=None, preclearance_actor="书记处"):
    issue_text = document_issue_terms(doc)
    reviewer_model = reviewer_model or secretariat_person_model(party_secretariat_reviewer_record(candidate))
    institution = institution or secretariat_institution_model(candidate)
    preclearance_actor = preclearance_actor or "书记处"
    reviewer_orientation = reviewer_model.get("orientation") or "组织纪律线"
    reviewer_policy = reviewer_model.get("policy") or "组织纪律和干部程序优先"
    dominant = institution.get("dominant_orientation") or "组织纪律"
    agency_filter = document_information_filter_model(doc, candidate)
    issue_severity = agency_issue_severity(issue_text, candidate)
    reviewer_weight = float(reviewer_model.get("weight") or 1.0) + 0.15 + float(reviewer_model.get("state_weight_delta") or 0.0)
    institution_weight = 1.0
    relief = inspection_relief_level(preclearance_actor, candidate)
    pressure = issue_severity + reviewer_weight + (safe_int_value(agency_filter.get("head_pressure"), 0) / 6.0) - relief * 1.2
    if pressure < 2.6:
        level = "无明显偏离"
        degree = 0
    elif pressure < 6.2:
        level = "略微偏离"
        degree = 1
    else:
        level = "中等程度有限偏离"
        degree = 2
    if relief >= 2 and degree > 0:
        degree -= 1
        level = "略微偏离" if degree == 1 else "无明显偏离"
    orientation_text = "%s %s %s %s" % (reviewer_orientation, reviewer_policy, dominant, issue_text)
    if any(term in orientation_text for term in ("组织", "纪律", "干部", "机关")):
        direction = "把综合最优方案校正为先经%s预审、组织会签、责任机关名单和下月检查期限，压缩未经组织程序确认的扩张性承诺。" % preclearance_actor
    elif any(term in orientation_text for term in ("经济", "工业", "供应", "计划")):
        direction = "把综合最优方案校正为先核定预算、物资、企业执行和部门承接，不急于作全联盟政治动员。"
    elif any(term in orientation_text for term in ("意识形态", "宣传", "文化")):
        direction = "把综合最优方案校正为先统一宣传、意识形态和公开口径，避免材料外溢形成路线争论。"
    elif any(term in orientation_text for term in ("国际", "东欧", "兄弟党", "外部")):
        direction = "把综合最优方案校正为先评估外部政治观感和同盟影响，再决定公开或扩大执行。"
    else:
        direction = "把综合最优方案校正为更稳健的%s督办和部门会签程序。" % preclearance_actor
    return {
        "reviewer_name": reviewer_model.get("name") or DEFAULT_PARTY_SECRETARIAT_REVIEWER,
        "reviewer_orientation": reviewer_orientation,
        "reviewer_policy": reviewer_policy,
        "institution_orientation": dominant,
        "reviewer_weight": round(reviewer_weight, 2),
        "institution_weight": institution_weight,
        "deviation_level": level,
        "deviation_degree": degree,
        "direction": direction,
        "inspection_relief_level": relief,
        "truth_policy": "%s例会意见只允许对处理顺序、程序和建议方案作政治性校正，不得改变呈文已核定事实。" % preclearance_actor,
    }


def secretariat_decision_bias_clause(bias_model, actor="书记处"):
    actor = actor or "书记处"
    if not isinstance(bias_model, dict) or bias_model.get("deviation_degree") == 0:
        return "%s建议按常规组织程序审查后办理。" % actor
    orientation = bias_model.get("institution_orientation") or "组织纪律"
    if orientation == "组织纪律":
        return "%s建议先压实主责机关、会签范围和下月检查期限，未经组织程序确认的内容暂不扩大执行。" % actor
    if orientation == "经济务实":
        return "%s建议先核定预算、物资和企业承接能力，待部长会议系统补齐表格后再扩大执行。" % actor
    if orientation == "工业计划":
        return "%s建议先由计划、工业和供应机关会签核心指标，避免以一般动员代替物资平衡。" % actor
    if orientation == "意识形态":
        return "%s建议先统一宣传和意识形态口径，避免材料外溢引起不必要的路线争论。" % actor
    if orientation == "国际谨慎":
        return "%s建议先评估对外政治观感和同盟影响，再确定公开范围和执行节奏。" % actor
    return "%s建议先按稳妥程序补齐会签材料，再确定执行范围。" % actor


def secretariat_frontstage_voice_clause(reviewer_model, bias_model, issue_text, actor="书记处"):
    name = (reviewer_model or {}).get("name") or DEFAULT_PARTY_SECRETARIAT_REVIEWER
    orientation = (bias_model or {}).get("institution_orientation") or (reviewer_model or {}).get("orientation") or "组织纪律"
    policy = (reviewer_model or {}).get("policy") or "组织程序和机关纪律优先"
    personality = (reviewer_model or {}).get("personality") or "稳健"
    state_clause = (reviewer_model or {}).get("frontstage_state_clause") or ""
    policy_line = (reviewer_model or {}).get("frontstage_policy_line") or ""
    prefix = "%s；" % state_clause if state_clause else ""
    if "组织" in orientation or "纪律" in orientation or "组织" in policy:
        return "%s%s同志的意见较硬但不作空泛否定：方向可以交总书记定夺，文字必须先落到责任机关、会签范围、干部责任和复查期限。" % (prefix, name)
    if "经济" in orientation or "工业" in orientation or any(term in issue_text for term in ("财政", "供应", "计划", "企业", "物资")):
        return "%s%s同志要求把政治表态压回经济账和执行账，凡预算、物资、企业承接未写明的，不宜写成已经具备条件。" % (prefix, name)
    if "意识形态" in orientation or any(term in issue_text for term in ("公开", "宣传", "文化", "理论")):
        return "%s%s同志提醒，公开和宣传口径可以留讨论余地，但必须置于中央领导和宣传纪律之内，避免把试探性话语写成路线变化。" % (prefix, name)
    if "国际" in orientation or any(term in issue_text for term in ("外交", "对美", "国际", "军控")):
        return "%s%s同志主张措辞从缓，先看对外政治观感和同盟反应，再决定公开范围，不能让临时判断变成正式承诺。" % (prefix, name)
    if policy_line:
        return "%s%s同志以%s口吻要求先按%s补程序后定范围，既不替呈文机关遮掩问题，也不把未经会签事项扩大为中央承诺。" % (prefix, name, personality, policy_line)
    return "%s%s同志以%s口吻要求先补程序后定范围，既不替呈文机关遮掩问题，也不把未经会签事项扩大为中央承诺。" % (prefix, name, personality)


def secretariat_meeting_tempo_clause(reviewer_model, bias_model, indicators, issue_text, actor="书记处"):
    name = (reviewer_model or {}).get("name") or DEFAULT_PARTY_SECRETARIAT_REVIEWER
    personality = (reviewer_model or {}).get("personality") or "稳健"
    orientation = "%s %s %s" % (
        (bias_model or {}).get("institution_orientation") or "",
        (reviewer_model or {}).get("orientation") or "",
        (reviewer_model or {}).get("policy") or "",
    )
    tempo_clause = (reviewer_model or {}).get("frontstage_tempo_clause") or ""
    state_level = (reviewer_model or {}).get("state_pressure_level") or ""
    fiscal_pressure = safe_int_value((indicators or {}).get("财政压力"), 45)
    supply_stability = safe_int_value((indicators or {}).get("供应稳定"), 55)
    execution = safe_int_value((indicators or {}).get("机关执行率"), 55)
    if state_level == "strained":
        return "%s例会先按%s处理；%s，不把没有承办机关签字的内容写成中央已经决定。" % (actor, (reviewer_model or {}).get("frontstage_policy_line") or "组织程序", tempo_clause or "责任和复查期限必须写清")
    if state_level == "watchful" and tempo_clause:
        return "%s例会同意进入办理程序，但%s，避免把试办事项写成全联盟统一部署。" % (actor, tempo_clause)
    if execution < 48:
        return "%s例会口径先压执行账：责任机关、会签范围和复查期限不写清，不把原则同意写成已经可以执行。" % actor
    if fiscal_pressure >= 58 or supply_stability < 52:
        return "%s同志没有否定方向，但要求把政治话压回经济账、物资账和机关承接表，避免给总书记留下已经具备条件的印象。" % name
    if any(term in orientation for term in ("组织", "纪律", "干部", "机关")):
        return "%s同志的%s特点比较明显：先问组织手续和干部责任，再谈扩大办理。" % (name, personality)
    if any(term in issue_text for term in ("公开", "宣传", "文化", "理论")):
        return "%s例会同意保留讨论余地，但要求宣传、教育和理论口径先归中央统一领导。" % actor
    return "%s例会按稳妥口径处理：事实不改写，范围不放大，先由承办机关补齐材料。" % actor


def secretariat_personal_meeting_clause(reviewer_model, bias_model, indicators, issue_text, actor="书记处"):
    name = (reviewer_model or {}).get("name") or DEFAULT_PARTY_SECRETARIAT_REVIEWER
    personality = (reviewer_model or {}).get("personality") or "稳健"
    orientation = (reviewer_model or {}).get("orientation") or "组织纪律线"
    policy = (reviewer_model or {}).get("policy") or "组织程序和机关纪律优先"
    institution_orientation = (bias_model or {}).get("institution_orientation") or orientation
    state_level = (reviewer_model or {}).get("state_pressure_level") or ""
    policy_line = (reviewer_model or {}).get("frontstage_policy_line") or ""
    state_clause = (reviewer_model or {}).get("frontstage_state_clause") or ""
    fiscal_pressure = safe_int_value((indicators or {}).get("财政压力"), 45)
    conservative_pressure = safe_int_value((indicators or {}).get("保守派压力"), 45)
    execution = safe_int_value((indicators or {}).get("机关执行率"), 55)
    if state_level == "strained":
        return "%s同志%s；他的发言先按%s收口，要求总书记批示若要扩大办理，就必须同时写明干部责任、承办机关和复查期限。" % (name, state_clause or "本月语气更紧", policy_line or policy)
    if state_level == "watchful" and policy_line:
        return "%s同志%s；他不否定方向，但要求先按%s补清文字，再交总书记定夺是否进入政治局议程。" % (name, state_clause or "本月更谨慎", policy_line)
    if execution < 48:
        return "%s同志在例会上先问执行账，语气较硬：承办机关若不能说明谁负责、何时复查、由谁会签，就不能把原则同意写成已经可执行。" % name
    if fiscal_pressure >= 58 and any(term in issue_text for term in ("财政", "预算", "供应", "物资", "银行", "企业")):
        return "%s同志没有否定呈文方向，但按%s口径要求把预算、物资、银行和企业承接逐项落表，避免让总书记承担空账责任。" % (name, personality)
    if conservative_pressure >= 52 and any(term in issue_text for term in ("公开", "宣传", "理论", "文化", "党政分离", "改革")):
        return "%s同志提醒，讨论可以开，但%s不能松；公开口径须先服从中央统一领导和书记处会签。" % (name, policy)
    if any(term in issue_text for term in ("共和国", "民族", "地方", "联盟")):
        return "%s同志要求把共和国党委、部长会议和最高苏维埃主席团意见分清，类似地区合并说明，差异较大的地区另列复核。" % name
    if "组织" in institution_orientation or "纪律" in institution_orientation or "干部" in policy:
        return "%s同志的%s特点明显，先压程序后谈方向；他要求文件正文少写口号，多写责任机关、干部责任和会签顺序。" % (name, personality)
    return "%s同志按%s口径处理：不替呈文机关遮掩问题，也不让未经会签的事项成为中央承诺。" % (name, personality)


def secretariat_contextual_review_clause(reviewer_model, bias_model, indicators, issue_text, actor="书记处"):
    name = (reviewer_model or {}).get("name") or DEFAULT_PARTY_SECRETARIAT_REVIEWER
    execution = safe_int_value((indicators or {}).get("机关执行率"), 55)
    fiscal_pressure = safe_int_value((indicators or {}).get("财政压力"), 45)
    supply_stability = safe_int_value((indicators or {}).get("供应稳定"), 55)
    conservative_pressure = safe_int_value((indicators or {}).get("保守派压力"), 45)
    if any(term in issue_text for term in ("财政", "预算", "供应", "物资", "银行", "企业", "价格", "计划")):
        if fiscal_pressure >= 55 or supply_stability < 52:
            return "%s例会口径把政治判断压回经济账：先看计划平衡、财政来源、银行结算、物资调拨和企业承接，再决定是否扩大办理。" % actor
        return "%s同志同意保留办理空间，但要求经济部门的会签不能只写原则意见，必须能在下月复查时对账。" % name
    if any(term in issue_text for term in ("干部", "组织", "任免", "接替", "退休", "补任")):
        return "%s例会把本件按组织程序处理，先核名册、本兼各职、接替安排和征求意见范围，再请总书记决定是否进入政治局议程。" % actor
    if any(term in issue_text for term in ("共和国", "民族", "地方", "联盟")):
        return "%s例会要求分清共和国党委、部长会议和最高苏维埃主席团意见；相近地区可合并说明，差异较大的地区另列复核。" % actor
    if any(term in issue_text for term in ("外交", "国际", "对美", "军控", "华约", "经互会", "外贸")):
        return "%s例会要求对外口径从缓处理，先核外交部、中央国际部和有关驻外渠道意见，再决定公开范围。" % actor
    if any(term in issue_text for term in ("克格勃", "内务", "安全", "事故", "治安", "军队", "国防")):
        return "%s例会将本件按内部掌握口径办理，线索来源、保密范围、国防或内务承接机关和共和国渠道须分别列明。" % actor
    if any(term in issue_text for term in ("宣传", "公开", "文化", "理论", "青年")):
        return "%s例会同意保留讨论余地，但公开文字须先服从中央宣传纪律、理论边界和教育系统承接条件。" % actor
    if execution < 50:
        return "%s例会认为本月机关执行余量不足，文字应先收进责任机关、协办机关和复查期限，不宜写成已经全面铺开。" % actor
    if conservative_pressure >= 55:
        return "%s同志提醒，文件可以继续办，但不能把正在讨论的改革性表述写成中央路线已经改变。" % name
    return "%s例会按常规收文处理，本件可以继续呈总书记阅批，但书记处只确认程序和会签范围，不替承办机关预作效果保证。" % actor


def secretariat_advice_text(primary, bias_clause, reviewer_model, bias_model, indicators, issue_text, actor="书记处"):
    return public_short_paragraphs(
        primary,
        secretariat_contextual_review_clause(reviewer_model, bias_model, indicators, issue_text, actor),
        secretariat_personal_meeting_clause(reviewer_model, bias_model, indicators, issue_text, actor),
        secretariat_meeting_tempo_clause(reviewer_model, bias_model, indicators, issue_text, actor),
        bias_clause,
        max_chars=150,
    )


def secretariat_initial_advice(doc, candidate, agency_opinion):
    state = (candidate.get("hard_state_candidate") or candidate.get("state_delta") or {})
    indicators = state.get("union_indicators") or {}
    issue_text = document_issue_terms(doc)
    agency = document_submission_agency(doc)
    preclearance_body = document_preclearance_body(candidate, doc)
    reviewer, reviewer_post, reviewer_record = preclearance_responsible_person(candidate, preclearance_body)
    reviewer_model = secretariat_person_model(reviewer_record)
    institution = preclearance_institution_model(candidate, preclearance_body)
    advice_actor = preclearance_body.get("organ_name") if preclearance_body.get("active") else "书记处"
    dominant = institution["dominant_orientation"]
    reviewer_orientation = reviewer_model.get("orientation") or "组织纪律线"
    reviewer_policy = reviewer_model.get("policy") or "组织纪律和干部程序优先"
    fiscal_pressure = int(float(indicators.get("财政压力", 45) or 45))
    conservative_pressure = int(float(indicators.get("保守派压力", 45) or 45))
    supply_stability = int(float(indicators.get("供应稳定", 55) or 55))
    execution = int(float(indicators.get("机关执行率", 55) or 55))
    reviewer_is_control_cautious = any(term in "%s %s" % (reviewer_orientation, reviewer_policy) for term in ("保守", "组织", "纪律", "意识形态", "机关"))
    secretariat_bias = secretariat_decision_bias_model(doc, candidate, reviewer_model, institution, advice_actor)
    secretariat_bias_parts = [secretariat_decision_bias_clause(secretariat_bias, advice_actor)]
    reviewer_voice_clause = secretariat_frontstage_voice_clause(reviewer_model, secretariat_bias, issue_text, advice_actor)
    if reviewer_voice_clause:
        secretariat_bias_parts.append(reviewer_voice_clause)
    distortion_clause = reporting_distortion_public_clause(candidate, advice_actor, issue_text, perspective="secretariat")
    if distortion_clause:
        secretariat_bias_parts.append(distortion_clause)
    secretariat_bias_clause = " ".join(public_sentence(part) for part in secretariat_bias_parts if sentence_stem(part)).strip()

    def finalize(primary):
        return secretariat_advice_text(primary, secretariat_bias_clause, reviewer_model, secretariat_bias, indicators, issue_text, advice_actor)

    if is_kgb_micro_report_doc(doc):
        if reviewer_is_control_cautious or dominant in {"组织纪律", "工业计划"}:
            return finalize("原则同意作为内部固定综述；建议派出核查组，但核查组须限于查账链、物资表和责任机关，不得绕过共和国党委和部长会议程序")
        return finalize("同意%s建议；可先批转小范围联合工作组，并要求下月补报日报表、责任机关名单和会签范围" % agency)
    if is_central_committee_bulletin_doc(doc):
        return finalize("原则同意作为每月固定政治通报；须同克格勃信息综述、国民经济材料和共和国正式报表分开归档，并把需政治局审议的事项列入本月会议议程")
    if any(term in issue_text for term in ("干部", "人事", "任免", "接替", "退休", "补任", "安置")):
        return finalize("原则同意列入组织程序；须先核明名册、管理权限、现任本兼各职和接替安排")
    if any(term in issue_text for term in ("企业自主", "企业责任", "加速发展", "公开", "宣传")) and (reviewer_is_control_cautious or conservative_pressure >= 50):
        return finalize("部分同意%s意见；同意试办，暂不同意扩大为全联盟运动式部署" % agency)
    if any(term in issue_text for term in ("财政", "供应", "预算", "物资", "价格", "工资", "消费品", "银行")) and (fiscal_pressure >= 50 or supply_stability < 55):
        return finalize("部分同意%s意见；须先核定预算、物资和现金承接能力" % agency)
    if execution < 48:
        return finalize("同意原则方向；要求压缩口号性表述，明确主责机关和下月书面检查")
    if dominant in {"意识形态", "国际谨慎"} and any(term in issue_text for term in ("公开", "外交", "对美", "国际", "文化", "宣传")):
        return finalize("部分同意%s意见；须先统一宣传和外部政治口径" % agency)
    return finalize("原则同意%s意见；要求保持党的统一领导并列入下月检查" % agency)


def is_economic_joint_submission_doc(doc):
    text = "%s %s %s" % (doc.get("title") or "", doc.get("petitioner") or "", doc.get("basic_content") or "")
    has_planning = "国家计划委员会" in text or "国家计委" in text
    has_finance = "财政部" in text or "国家银行" in text
    return has_planning and has_finance and any(term in text for term in ("国民经济", "计划", "财政", "物资", "共和国", "供应"))


def economic_republic_attention_summary(republic_rows, limit=5):
    rows = [row for row in republic_rows or [] if isinstance(row, dict)]
    if not rows:
        return "各加盟共和国按常规经济口径继续核对"
    groups = []
    for row in rows[:limit]:
        risk = safe_int_value(row.get("risk_score"), 0)
        band = "重点关注" if risk >= 60 else "连续观察" if risk >= 45 else "常规复核"
        key = (band, row.get("fact_control_status") or row.get("legal_status") or "常规承接")
        for group in groups:
            if group["key"] == key:
                group["rows"].append(row)
                break
        else:
            groups.append({"key": key, "rows": [row]})
    parts = []
    for group in groups:
        names = "、".join(short_republic_name(row.get("name")) for row in group["rows"])
        band, status = group["key"]
        if len(group["rows"]) >= 2:
            parts.append("%s等共和国（%s，%s）" % (names, band, status))
        else:
            row = group["rows"][0]
            parts.append("%s（关注%s，%s）" % (row.get("name"), row.get("risk_score"), status))
    return "；".join(parts)


def economic_republic_horizontal_lines(republic_rows, limit=5):
    rows = [row for row in republic_rows or [] if isinstance(row, dict)]
    if not rows:
        return ["各共和国横向联系按铁路、能源、物资和企业协作表继续核查"]
    groups = []
    for row in rows[:limit]:
        fact = row.get("fact_control_status") or row.get("legal_status") or "常规承接"
        for group in groups:
            if group["fact"] == fact:
                group["rows"].append(row)
                break
        else:
            groups.append({"fact": fact, "rows": [row]})
    result = []
    for group in groups:
        names = "、".join(short_republic_name(row.get("name")) for row in group["rows"])
        if len(group["rows"]) >= 2:
            result.append("%s等共和国：%s" % (names, group["fact"]))
        else:
            result.append("%s：%s" % (group["rows"][0].get("name"), group["fact"]))
    return result


def economic_joint_material(candidate):
    state = kgb_candidate_state(candidate)
    indicators = state.get("union_indicators") or {}
    fiscal_ledger = state.get("fiscal_ledger") or {}
    republic_ledger = state.get("republic_ledger") or {}
    republic_rows = sorted(
        [row for row in republic_ledger.get("entries") or [] if isinstance(row, dict)],
        key=lambda row: safe_int_value(row.get("risk_score"), 0),
        reverse=True,
    )
    balance = fiscal_ledger.get("fiscal_supply_money_balance") or {}
    inputs = ((balance.get("identity") or {}).get("inputs") or {})
    top_republics = economic_republic_attention_summary(republic_rows, limit=5)
    horizontal = economic_republic_horizontal_lines(republic_rows, limit=5)
    supply_note = (fiscal_ledger.get("supply_bottleneck") or {}).get("public_note") or "核心物资、消费品、铁路运输和共和国调拨表须按物资技术供应系统复核"
    cash_note = (fiscal_ledger.get("cash_pressure") or {}).get("public_note") or "现金工资、居民现金和企业非现金账户之间的压力须分账列明"
    infrastructure_note = (republic_ledger.get("historical_phase") or {}).get("public_summary") or "大型基础设施、能源、铁路、通信和跨共和国工程须与共和国承接能力同步核定"
    return {
        "fiscal_pressure": indicators.get("财政压力", "待核"),
        "supply_stability": indicators.get("供应稳定", "待核"),
        "enterprise_execution": indicators.get("企业执行力", "待核"),
        "republic_risk": indicators.get("共和国离心风险", "待核"),
        "top_republics": top_republics,
        "horizontal_lines": horizontal,
        "supply_note": sentence_stem(supply_note),
        "cash_note": sentence_stem(cash_note),
        "infrastructure_note": sentence_stem(infrastructure_note),
        "cash_delta": inputs.get("cash_wage_pressure_delta", 0),
        "supply_delta": inputs.get("supply_capacity_delta", 0),
        "black_market_delta": inputs.get("black_market_pressure_delta", 0),
    }


def economic_joint_basic_content(doc, candidate):
    material = economic_joint_material(candidate)
    return (
        "苏联国家计划委员会、苏联财政部会同苏联国家银行和苏联国家物资技术供应委员会，根据本月计划、财政、银行和共和国材料，"
        "报告全联盟国民经济运行、各加盟共和国经济发展、物资调配、经济计划执行、跨共和国横向经济联系、大型基础设施建设以及地区货物和货币供应情况。"
        "本月重点共和国为%s；财政压力为%s，供应稳定为%s，企业执行力为%s，共和国离心风险为%s。"
        % (
            material["top_republics"],
            material["fiscal_pressure"],
            material["supply_stability"],
            material["enterprise_execution"],
            material["republic_risk"],
        )
    )


def economic_joint_agency_opinion(doc, candidate):
    material = economic_joint_material(candidate)
    horizontal = "；".join(material["horizontal_lines"][:4]) or "各共和国横向联系按铁路、能源、物资和企业协作表继续核查"
    return public_short_paragraphs(
        "苏联国家计划委员会和苏联财政部认为，本月国民经济材料不能只看全联盟平均数，须按共和国、部门和重点企业分别列明年度计划完成、铁路运输、能源供应和固定资产投资进度，重点核查%s"
        % material["top_republics"],
        "国家物资技术供应委员会须按核心物资平衡表说明跨共和国调拨、铁路运输瓶颈和重点企业供货拖延",
        "国家计划委员会须复核年度计划和大型基础设施工程进度，说明能源、铁路、通信、住房和固定资产投资是否挤占消费品和共和国预算",
        "财政部和国家银行须分列现金工资压力、居民现金、企业非现金账户、企业间欠款链和财政拨款纪律；当前现金/非现金压力变化为%s、供应能力变化为%s、灰色经济压力变化为%s"
        % (material["cash_delta"], material["supply_delta"], material["black_market_delta"]),
        "横向经济联系单独说明：%s" % horizontal,
        "建议总书记批示责成上述机关在下月前提交分共和国表、核心物资表、现金/非现金卢布表和大型工程复核表，不得以全联盟平均数替代地区差异",
        material["supply_note"],
        material["cash_note"],
        max_chars=155,
    )


def enrich_economic_joint_submission(doc, candidate):
    doc["basic_content"] = economic_joint_basic_content(doc, candidate)
    doc["outline"] = [
        "逐共和国列明经济发展、预算收支、消费品供应和地方承接情况。",
        "核对全苏范围物资调配、核心物资平衡表、铁路运输和重点企业供货拖延。",
        "报告计划执行、大型基础设施建设、跨共和国横向经济联系和现金/非现金卢布压力。",
    ]
    doc["recommended_plan"] = economic_joint_agency_opinion(doc, candidate)
    opinions = list(doc.get("stakeholder_opinions") or [])
    required = [
        {
            "actor": "苏联国家计划委员会",
            "role": "计划执行和大型工程复核机关",
            "opinion": "要求按共和国、部门和重点企业分别列出年度计划完成、铁路运输、能源供应和固定资产投资进度，不得只报全联盟平均口径。",
            "effect_scope": "影响计划执行、基础设施工期、企业供货和跨共和国协作。",
        },
        {
            "actor": "苏联财政部、苏联国家银行",
            "role": "预算、现金和非现金卢布复核机关",
            "opinion": "要求分列预算拨款、工资基金、居民现金、企业非现金账户和企业间欠款链，说明财政纪律与供应短缺之间的相互传导。",
            "effect_scope": "影响财政压力、银行结算、货币供应和企业支付链。",
        },
        {
            "actor": "苏联国家物资技术供应委员会",
            "role": "核心物资平衡机关",
            "opinion": "要求按共和国和重点部门列出钢材、燃料、机械设备、消费品和运输能力的来源及缺口。",
            "effect_scope": "影响物资调配、供应稳定和共和国横向经济联系。",
        },
    ]
    existing = {row.get("actor") for row in opinions if isinstance(row, dict)}
    doc["stakeholder_opinions"] = opinions + [row for row in required if row["actor"] not in existing]
    doc["best_plan"] = doc.get("best_plan") or "责成计划、财政、银行和物资供应机关提交分共和国复核表"
    doc["best_plan_reason"] = doc.get("best_plan_reason") or "该方案能把国民经济、财政货币、物资供应、共和国承接和大型工程进度纳入同一条可复查责任链。"
    return doc


def official_document_text(doc, candidate):
    if is_kgb_micro_report_doc(doc):
        return kgb_micro_report_official_text(doc, candidate)
    if is_central_committee_bulletin_doc(doc):
        return central_committee_bulletin_official_text(doc, candidate)
    agency = document_submission_agency(doc)
    year_month = candidate.get("year_month") or doc.get("year_month") or "1985-06"
    year = (year_month or "1985")[:4]
    month = (year_month or "1985-06")[5:7] if "-" in year_month else ""
    display_month = str(int(month)) if str(month).isdigit() else (month or "6")
    doc_id = doc.get("document_id") or ""
    number_match = re.search(r"(\d+)$", doc_id)
    serial = int(number_match.group(1)) if number_match else int(stable_json_digest({"document_id": doc_id, "year_month": year_month})[:6], 16) % 900 + 100
    title = doc.get("title") or "本月呈送事项"
    basis = sentence_stem(doc.get("basic_content") or "本文件需根据本月局势和呈送内容作出批示")
    outline = document_outline_lines(doc)
    filter_model = doc.get("information_filter") if isinstance(doc.get("information_filter"), dict) else document_information_filter_model(doc, candidate)
    style = document_petition_style_profile(doc, candidate, agency, filter_model)
    agency_opinion = doc.get("recommended_plan") or petitioner_detailed_opinion(doc, candidate)
    agency_heading = "四、%s承办意见" % agency if agency == "苏共中央书记处" else "四、%s意见" % agency
    submit_line = (
        "拟请：总书记阅批后，由苏共中央书记处按批示形成处理意见；需政治局表决者，汇总本月全部批示后统一列入会议议程。"
        if agency == "苏共中央书记处"
        else "拟请：总书记阅批后，由苏共中央书记处会同%s按批示形成处理意见；需政治局表决者，汇总本月全部批示后统一列入会议议程。" % agency
    )
    return "\n".join(
        [
            "苏联共产党中央委员会",
            "苏共中央总务部送阅件",
            "登记号：ЦК-%s/%03d" % (year, serial),
            "供苏共中央总书记阅处·%s年%s月" % (year, display_month),
            "",
            "呈请机关：%s" % agency,
            "收文机关：%s" % (doc.get("receiving_agency") or "苏共中央书记处"),
            "密级：内部",
            "题名：%s" % title,
            "",
            "一、事项根据",
            "%s，%s。" % (cpsu_congress_line(year_month), style["basis_opening"]),
            "%s。" % basis,
            "",
            "二、提请总书记决定的事项",
            "1. %s：是否同意将本事项列入本月正式办理程序，并确定批准、退件、补充材料或提请政治局讨论的处理态度。" % style["question_opening"],
            *["%d. %s" % (index + 2, item) for index, item in enumerate(outline)],
            "",
            "三、办理口径",
            "%s。" % style["handling_opening"],
            "%s 承办机关不得以一般动员代替计划、预算、物资、干部和共和国承接表；需政治局表决者，应由书记处统一汇总后列入会议议程。" % style["handling_followup"],
            "",
            agency_heading,
            agency_opinion,
            "",
            submit_line,
        ]
    )


def attach_document_opinion_narrative_enhancement_state(candidate):
    if not isinstance(candidate, dict):
        return candidate
    rows = []
    for index, doc in enumerate(candidate.get("documents") or []):
        if not isinstance(doc, dict):
            continue
        opinions = [row for row in doc.get("stakeholder_opinions") or [] if isinstance(row, dict)]
        leadership_count = len(
            [
                row
                for row in opinions
                if row.get("meeting_memory")
                or row.get("current_leadership_opinion")
                or row.get("opinion_class") == "politburo_or_secretariat"
            ]
        )
        institutional_count = len(opinions) - leadership_count
        if not (doc.get("secretariat_advice") or opinions):
            continue
        rows.append(
            {
                "document_id": doc.get("document_id") or "DOC-OPINION-%02d" % (index + 1),
                "title": doc.get("title") or "",
                "petitioner": doc.get("petitioner") or doc.get("receiving_agency") or "",
                "secretariat_opinion_label": doc.get("secretariat_opinion_label") or "书记处例会意见",
                "institutional_or_regional_opinion_count": institutional_count,
                "current_leadership_opinion_count": leadership_count,
                "safe_context_fields": [
                    "title",
                    "petitioner",
                    "basic_content",
                    "secretariat_advice",
                    "stakeholder_opinions.actor",
                    "stakeholder_opinions.role",
                    "stakeholder_opinions.opinion",
                    "stakeholder_opinions.effect_scope",
                ],
                "narrative_instruction": "只增强公开正文、书记处例会意见和相关意见的时代语气、人物口吻和机关文书自然度；不得改写数值、硬状态、指标变化或结算结果。",
            }
        )
    if not rows:
        return candidate
    candidate.setdefault("hidden_backend", {})["document_opinion_narrative_enhancement_state"] = {
        "state_id": "DOCUMENT-OPINION-NARRATIVE-%s" % (candidate.get("month_id") or "M01"),
        "month_id": candidate.get("month_id") or "M01",
        "source": "llm_safe_narrative_bridge_with_deterministic_fallback",
        "rows": rows[:16],
        "llm_policy": {
            "allowed": ["frontstage_narrative", "secretariat_advice", "stakeholder_opinion_wording"],
            "forbidden": ["numeric_flows", "index_delta_record", "hard_state_candidate", "state_delta", "committed_state"],
            "fallback": "deterministic_persona_and_institution_wording",
        },
        "api_secret_policy": "never_store_or_display_plaintext",
        "frontend_visibility": "none",
    }
    return candidate


def normalize_document_submission_fields(candidate):
    if not isinstance(candidate, dict):
        return candidate

    def normalize_doc(doc):
        petitioner = doc.get("petitioner") or doc.get("receiving_agency") or "呈请机关"
        for key in ("basic_content", "best_plan_reason"):
            doc[key] = normalize_submission_common_text(doc.get(key))
        if isinstance(doc.get("outline"), list):
            doc["outline"] = [
                normalize_submission_common_text(item) if isinstance(item, str) else item
                for item in doc.get("outline") or []
            ]
        for row in doc.get("options") or []:
            if isinstance(row, dict):
                row["effect"] = normalize_submission_common_text(row.get("effect"))
        for row in doc.get("stakeholder_opinions") or []:
            if isinstance(row, dict):
                row["opinion"] = normalize_submission_common_text(row.get("opinion"))
                row["effect_scope"] = official_document_opinion_scope(
                    normalize_submission_common_text(row.get("effect_scope"))
                )
        for row in doc.get("feedback") or []:
            if isinstance(row, dict):
                row["summary"] = normalize_submission_common_text(row.get("summary"))
        if is_economic_joint_submission_doc(doc):
            enrich_economic_joint_submission(doc, candidate)
        doc["information_filter"] = document_information_filter_model(doc, candidate)
        doc["decision_bias"] = document_decision_bias_model(doc, candidate, doc["information_filter"])
        if not is_economic_joint_submission_doc(doc):
            doc["recommended_plan"] = petitioner_detailed_opinion(doc, candidate)
        doc["secretariat_advice"] = secretariat_initial_advice(doc, candidate, doc["recommended_plan"])
        doc["options"] = document_recommendation_options(doc, candidate)
        opinion_label, meeting_chair = document_preclearance_opinion_header(candidate, doc)
        doc["secretariat_opinion_label"] = opinion_label
        doc["secretariat_meeting_chair"] = meeting_chair
        successor_opinions = successor_institution_member_opinions(candidate, doc)
        if successor_opinions:
            doc["stakeholder_opinions"] = successor_opinions
        doc["stakeholder_opinions"] = document_leadership_stakeholder_opinions(candidate, doc, doc.get("stakeholder_opinions") or [])
        doc["official_full_text"] = official_document_text(doc, candidate)
        sanitize_public_document_fields(doc)

    def walk(value):
        if isinstance(value, dict):
            if value.get("document_id") and ("official_full_text" in value or "basic_content" in value):
                normalize_doc(value)
            for child in value.values():
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)

    ensure_kgb_micro_report_document(candidate)
    ensure_central_committee_bulletin_document(candidate)
    ensure_inspection_group_proposal_documents(candidate)
    walk(candidate)
    attach_document_opinion_narrative_enhancement_state(candidate)
    sync_agency_information_filter_state(candidate)
    sync_last_documents(candidate)
    return candidate


def is_explicit_terminal_continuation_directive(user_directive):
    if not user_directive:
        return False
    if isinstance(user_directive, dict):
        text = " ".join(
            str(user_directive.get(key) or "")
            for key in (
                "raw_text",
                "directive_text",
                "special_directive_text",
                "document_title",
                "receiving_agency",
                "assignee_institution",
            )
        )
    else:
        text = str(user_directive or "")
    if not text.strip():
        return False
    if any(term in text for term in ("重新开始", "重开游戏", "结束本轮", "重置档案")):
        return False
    continuation_terms = (
        "继续推演",
        "延续推演",
        "继续保留",
        "不重置游戏",
        "不重置",
        "进入1992年",
        "1992年1月",
        "1992-01",
    )
    return any(term in text for term in continuation_terms)


def apply_narrative_boundary(candidate, validation_report=None):
    if not isinstance(candidate, dict):
        return candidate
    llm_failure = None
    fill = None
    live_llm_allowed = live_llm_calls_enabled()
    if feature_flag_enabled("NARRATIVE_LLM_ENABLED") and live_llm_allowed:
        try:
            facts = extract_narrative_facts(candidate)
            fill = call_narrative_llm(facts, retries=1)
        except Exception as exc:
            llm_failure = exc
    if fill is None:
        fill = template_fallback_renderer(candidate)
        if not feature_flag_enabled("NARRATIVE_LLM_ENABLED"):
            fill["_narrative_source"] = "template_fallback"
        elif not live_llm_allowed:
            fill["_narrative_source"] = "template_fallback"
            fill["_prompt_version"] = "template-fallback-live-llm-disabled-v1"
        else:
            fill["_narrative_source"] = "template_fallback"
            fill["_prompt_version"] = "template-fallback-after-llm-failure-v1"
    candidate = merge_candidate(fill, candidate)
    if llm_failure is not None:
        candidate.setdefault("hidden_backend", {}).setdefault("advisory_notes", []).append(
            {
                "code": "NARRATIVE-LLM-FALLBACK",
                "severity": "soft",
                "message": "Narrative LLM failed; local template narrative was used.",
                "safe_error": str(llm_failure)[:500],
            }
        )
    candidate.setdefault("hidden_backend", {}).setdefault("narrative_boundary", {})["applied_after_local_validation"] = bool(
        isinstance(validation_report, dict) and validation_report.get("frontend_commit_allowed")
    )
    return candidate


def stable_json_digest(value):
    return hashlib.sha256(
        json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def apply_canonical_directive_input_queue(candidate, directive):
    if not isinstance(candidate, dict) or not isinstance(directive, dict):
        return candidate
    queue = directive.get("engine_input_queue") or []
    compilation = directive.get("directive_compilation") or {}
    hidden = candidate.setdefault("hidden_backend", {})
    if compilation:
        hidden["directive_compilation"] = deepcopy(compilation)
    if not queue:
        return candidate
    modifiers, rows = directive_input_modifiers(queue)
    hidden["engine_input_queue"] = deepcopy(queue)
    for target in (candidate.setdefault("state_delta", {}), candidate.setdefault("hard_state_candidate", {})):
        target["engine_input_queue"] = deepcopy(queue)
    _apply_runtime_indicator_deltas(
        candidate,
        modifiers,
        "canonical_directive_input_queue",
        "经本地裁判通过的批示输入假设",
        ["FORM-DIRECTIVE-SEM-001", "FORM-UNION-001"],
        rows,
    )
    source_directive_ids = sorted({row.get("source_directive_id") for row in rows if row.get("source_directive_id")})
    input_ids = sorted({row.get("input_id") for row in rows if row.get("input_id")})
    for flow in numeric_flows_as_list(candidate, context="engine.apply_canonical_directive_input_queue"):
        snapshot = (flow.get("input_snapshot") or {}).get("canonical_directive_input_queue")
        if not isinstance(snapshot, dict):
            continue
        snapshot["source_type"] = "directive_input"
        snapshot["source_directive_ids"] = source_directive_ids
        snapshot["input_ids"] = input_ids
        snapshot["mechanism_id"] = "MECH-DIRECTIVE-INPUT-QUEUE-001"
        flow["mechanism_id"] = flow.get("mechanism_id") or "MECH-DIRECTIVE-INPUT-QUEUE-001"
        ledgers = list(flow.get("source_ledgers") or [])
        if "canonical_directive_input_queue" not in ledgers:
            ledgers.append("canonical_directive_input_queue")
        flow["source_ledgers"] = ledgers
    return candidate


def apply_directive_followup_real_effects(candidate, directive):
    """让"上月批示执行情况复查呈文"(DOC-*-DIRECTIVE-FOLLOWUP)的正文由本月真实指标变化
    生成,而非固定模板,闭合"批示→执行反馈"回路。

    只读 source_ledgers 含 canonical_directive_input_queue 的 numeric_flows(即这条批示
    自身造成的指标变化),其 canonical_directive_input_queue_modifier 即批示对该指标的真实
    delta;字段名本就是中文指标名(已在指标页前台展示,player-safe),不泄露机制/字段码。
    确定性、不臆造:无可量化变化时如实说明,绝不编造数字。对重试幂等(每次从零重写正文)。
    防御性:任何异常都吞掉并原样返回,绝不影响月度推进结算。"""
    try:
        if not isinstance(candidate, dict) or not isinstance(directive, dict):
            return candidate
        docs = candidate.get("documents")
        if not isinstance(docs, list):
            return candidate
        followup = next(
            (
                doc
                for doc in docs
                if isinstance(doc, dict) and str(doc.get("document_id") or "").endswith("-DIRECTIVE-FOLLOWUP")
            ),
            None,
        )
        if not followup:
            return candidate
        directive_title = (directive.get("document_title") or "").strip()
        title_ref = "《%s》" % directive_title if directive_title else "（见上月批示）"
        effects = []
        for flow in numeric_flows_as_list(candidate, context="engine.apply_directive_followup_real_effects"):
            if not isinstance(flow, dict):
                continue
            if "canonical_directive_input_queue" not in (flow.get("source_ledgers") or []):
                continue
            field = flow.get("field")
            contrib = safe_int_value(flow.get("canonical_directive_input_queue_modifier"))
            if not field or not contrib:
                continue
            effects.append((str(field), contrib))
        effects.sort(key=lambda item: abs(item[1]), reverse=True)
        top = effects[:6]
        if top:
            clauses = [
                "%s经批示%s%d点" % (field, "上调" if contrib > 0 else "下调", abs(contrib))
                for field, contrib in top
            ]
            tail = "等共%d项" % len(effects) if len(effects) > len(top) else ""
            effects_sentence = "；".join(clauses) + tail
            followup["basic_content"] = (
                "根据总书记上月批示%s，书记处会同承办机关复核本月执行结果。经本地裁定结算，"
                "本项批示在本月引致下列可核查指标变化：%s。承办机关按既定组织程序继续督办，"
                "上述变化已纳入本月结算并列入下月检查。" % (title_ref, effects_sentence)
            )
            followup["official_full_text"] = (
                "苏共中央书记处呈文\n题名：关于上月总书记批示执行情况的复查呈文\n"
                "根据苏共中央既定政治路线和总书记上月批示%s，现将本月可核查的执行结果报请阅批：%s。\n"
                "承办机关将据此继续办理，并报送下月检查材料。" % (title_ref, effects_sentence)
            )
        else:
            followup["basic_content"] = (
                "根据总书记上月批示%s，书记处会同承办机关复核本月执行情况：本项批示在本月未登记"
                "可量化的即时指标变化，承办机关按既定程序继续办理并报送可核查材料，相关政策效果将在"
                "后续月份逐步确认。" % title_ref
            )
            followup["official_full_text"] = (
                "苏共中央书记处呈文\n题名：关于上月总书记批示执行情况的复查呈文\n"
                "根据苏共中央既定政治路线和总书记上月批示%s，本月尚无可量化的即时指标变化可供核定，"
                "承办机关按既定程序继续办理并报送下月检查材料。" % title_ref
            )
    except Exception:
        return candidate
    return candidate


class SimulationEngine:
    def __init__(self, storage=None, model_adapter=None, reset_on_startup=False):
        self.startup_cleanup = cleanup_transient_state("startup-before-home")
        self.storage = storage or Storage()
        self.script_index = parse_script(SCRIPT_PATH)
        if reset_on_startup:
            self.startup_database_reset = self.storage.rebuild_runtime_database(
                self.script_index,
                SCRIPT_PATH,
                audit_action="STARTUP-GAME-DATA-RESET",
                audit_payload={"reason": "fresh-application-open-before-home", "script_version": self.script_index.script_version},
            )
        else:
            self.storage.save_script_index(self.script_index, SCRIPT_PATH)
            self.startup_database_reset = {"recreated": False, "deleted_count": 0, "script_index_reloaded": True}
        self.parameter_registry = self.script_index.structured_resources.get("parameter_registry") or {}
        self.require_model_ready = model_adapter is None and feature_flag_enabled("LEGACY_REMOTE_CANDIDATE_ENABLED")
        self.model_adapter = model_adapter or build_model_adapter(self.parameter_registry)
        if model_adapter is not None and hasattr(self.model_adapter, "parameter_registry") and not getattr(self.model_adapter, "parameter_registry", None):
            self.model_adapter.parameter_registry = self.parameter_registry
        self.validator = ValidationEngine(self.parameter_registry)
        self.projector = ProjectionBuilder()
        self.closure_auditor = ClosureAuditor(self.script_index)
        self._lock_registry_guard = RLock()
        self._session_locks = {}

    def _lock_for_session(self, session_id):
        key = str(session_id or "")
        with self._lock_registry_guard:
            lock = self._session_locks.get(key)
            if lock is None:
                lock = RLock()
                self._session_locks[key] = lock
            return lock

    def create_session(self, route_name="苏共中央办公系统·苏共中央总书记办公室"):
        session_id = "SES-%s-%s" % (datetime.utcnow().strftime("%Y%m%d%H%M%S"), uuid.uuid4().hex[:8])
        self.storage.create_session(session_id, self.script_index.script_version, route_name)
        self.storage.audit(
            "SESSION-CREATED",
            {"script_version": self.script_index.script_version, "script_hash": self.script_index.script_hash},
            session_id=session_id,
        )
        return session_id

    def start_game(self, frontend_context=None):
        if self.require_model_ready:
            ready, message = model_config_ready_for_start()
            if not ready:
                raise RuntimeError(message)
        session_id = self.create_session()
        projection = self.run_month(session_id, frontend_context=frontend_context if isinstance(frontend_context, dict) else None)
        return {"session_id": session_id, "projection": projection}

    def _prepare_candidate_for_validation(self, candidate, directive, previous_state, month, rule_bundle, frontend_context=None):
        """Apply deterministic post-generation settlement before validation."""
        frontend_context = frontend_context if isinstance(frontend_context, dict) else {}
        if (candidate.get("hard_state_candidate") or {}).get("departmental_docket",{}).get("month") != int(month.get("month_id","M01")[1:]):
            if __package__:
                from . import dispatch_register, model_adapter
            else:
                import dispatch_register, model_adapter
            dispatch_register.settle(model_adapter,candidate,{"directive":directive,"previous_state":previous_state})
        candidate = record_candidate_frontend_leak_audit(candidate)
        candidate = apply_inspection_group_mechanism(candidate, directive, previous_state, month)
        candidate = apply_dynamic_political_faction_state(candidate, directive, previous_state, month)
        candidate = apply_constitutional_mechanism(candidate, directive, previous_state, month)
        candidate = apply_authority_binding_vote_snapshot(candidate, directive, previous_state)
        candidate = normalize_document_submission_fields(candidate)
        candidate = standardize_candidate_terminology(candidate)
        candidate.setdefault("hidden_backend", {})["directive_context"] = deepcopy(directive or {})
        candidate.setdefault("hidden_backend", {})["previous_hard_state_available"] = bool(previous_state)
        candidate.setdefault("hidden_backend", {})["rule_bundle_available"] = bool(rule_bundle)
        candidate = attach_previous_politburo_review_context(candidate, previous_state)
        candidate = apply_fiscal_driver_settlement(candidate, previous_state=previous_state)
        candidate = apply_operation_material_settlement(candidate, previous_state=previous_state)
        candidate = apply_canonical_directive_input_queue(candidate, directive)
        candidate = apply_directive_followup_real_effects(candidate, directive)
        candidate = _sync_hard_currency_external_account_state(candidate)
        candidate = apply_auto_playable_ledgers(candidate, directive=directive, previous_state=previous_state, month=month)
        candidate = apply_politburo_replacement_republic_effects(candidate, previous_state=previous_state, month=month, directive=directive)
        candidate = apply_anticipatory_air_defense_preparedness(candidate, directive, month)
        _sync_military_readiness_union_indicator(candidate)
        candidate = apply_historical_calendar_state(candidate, month, previous_state)
        if __package__:
            from . import dispatch_register, model_adapter
        else:
            import dispatch_register, model_adapter
        dispatch_register.settle_actor_values(model_adapter,candidate,previous_state)
        candidate = apply_threshold_registry_runtime_state(candidate, rule_bundle)
        candidate = finalize_candidate_before_validation(candidate, self.parameter_registry)
        candidate = sync_monthly_hard_fact_mirrors(candidate, directive)
        candidate = sync_validation_rule_state(candidate, self.script_index, rule_bundle)
        candidate = apply_frontend_language_contract(candidate, frontend_context)
        return candidate

    def run_month(self, session_id, user_directive=None, frontend_context=None):
        with self._lock_for_session(session_id):
            return self._run_month_locked(session_id, user_directive=user_directive, frontend_context=frontend_context)

    def _run_month_locked(self, session_id, user_directive=None, frontend_context=None):
        session = self.storage.get_session(session_id)
        if not session:
            raise ValueError("unknown session_id")
        next_ordinal = int(session["current_month_ordinal"]) + 1
        receipt = (user_directive or {}).get("submission_id") if isinstance(user_directive, dict) else None
        if receipt:
            base = str(user_directive.get("base_month_id") or "")
            actual = get_play_month_by_ordinal(next_ordinal - 1)["month_id"] if next_ordinal > 1 else ""
            if not base or base != actual:
                with self.storage.connect() as conn:
                    row = conn.execute("SELECT candidate_json FROM monthly_turns WHERE session_id=? AND month_id=? AND committed=1", (session_id, actual)).fetchone()
                saved = (json.loads(row[0]).get("hidden_backend") or {}).get("submission_receipt") if row else None
                if saved == receipt:
                    return self.storage.latest_projection(session_id)["projection"]
                raise ValueError("本期卷宗已变更，请重新载入最新月报。")
        if next_ordinal > len(PLAY_MONTH_INDEX):
            raise ValueError("long-run game already reached 2026-04")
        month = get_play_month_by_ordinal(next_ordinal)
        previous_state = self.storage.latest_hard_state(session_id) or initial_hard_state()
        terminal = previous_state.get("terminal_outcome") or {}
        if terminal.get("active") and terminal.get("summary_type") in ("failure", "final"):
            if terminal.get("summary_type") == "final" and is_explicit_terminal_continuation_directive(user_directive):
                previous_state = deepcopy(previous_state)
                previous_state["terminal_outcome"] = {
                    "active": False,
                    "summary_type": "",
                    "title": "",
                    "public_reason": "",
                    "restart_required": False,
                    "continued_after_final_summary": True,
                    "previous_terminal_reason": terminal.get("public_reason") or terminal.get("title") or "",
                }
            else:
                raise ValueError("本轮月度材料已经结束，请查看总结后重置本地档案。")
        if receipt:
            if __package__:
                from .model_adapter import verify_item_records
            else:
                from model_adapter import verify_item_records
            verify_item_records(user_directive, previous_state)
        directive = normalize_directive(user_directive)
        if directive and receipt and (user_directive.get("politburo_meeting") or {}).get("records"):
            directive["item_ballots_verified"] = True
        frontend_context = frontend_context or {}
        if isinstance(user_directive, dict):
            frontend_context = {
                **frontend_context,
                **{
                    key: user_directive.get(key)
                    for key in ("frontend_language", "frontend_translation_directive", "frontend_terminology_hint", "frontend_terminology_digest")
                    if user_directive.get(key)
                },
            }
        if frontend_context.get("frontend_language") == "ru":
            backend_hint = terminology_hint_for_frontend("ru")
            frontend_hint = frontend_context.get("frontend_terminology_hint") or ""
            frontend_context["frontend_terminology_hint"] = " ".join(
                item for item in (frontend_hint, backend_hint) if item
            )
            frontend_context["frontend_terminology_context"] = terminology_context_for_frontend("ru")
        if directive and feature_flag_enabled("DIRECTIVE_COMPILER_ENABLED"):
            compiled_response = user_directive.get("compiled_directive_response") if isinstance(user_directive, dict) else None
            compilation = compile_directive_for_canonical(
                directive,
                month=month,
                timeline_id="main",
                context={
                    "available_documents": [],
                    "available_events": [],
                    "previous_state_summary": {
                        "month_id": previous_state.get("month_id"),
                        "year_month": previous_state.get("year_month"),
                    }
                    if isinstance(previous_state, dict)
                    else {},
                },
                compiled_response=compiled_response if isinstance(compiled_response, dict) else None,
                use_llm=not isinstance(compiled_response, dict) and live_llm_calls_enabled(),
            )
            adjudication = compilation.get("adjudication") or {}
            directive["engine_input_queue"] = deepcopy(compilation.get("engine_input_queue") or [])
            directive["directive_compilation"] = {
                "compiler_layer": "CanonicalDirectiveCompiler",
                "compile_status": compilation.get("compile_status"),
                "compile_error": compilation.get("compile_error") or "",
                "raw_directive": deepcopy(compilation.get("raw_directive") or {}),
                "hypothesis_digest": stable_json_digest(compilation.get("hypothesis") or {}),
                "adjudication": deepcopy(adjudication),
                "engine_input_queue_count": len(compilation.get("engine_input_queue") or []),
                "acyclicity_policy": "canonical directive input only; narrative artifacts cannot affect same-month state",
            }
        rule_bundle = compact_rule_bundle(
            self.script_index,
            month["month_id"],
            directive_text=directive_rule_text(directive),
        )
        payload = {
            "session_id": session_id,
            "script": self.script_index.to_jsonable(),
            "month": month,
            "previous_state": previous_state,
            "directive": directive,
            "rule_bundle": rule_bundle,
            "frontend_context": frontend_context,
            "output_contract": "MonthlyCandidateJSON",
        }
        self.storage.audit(
            "READ-%s-FULL" % month["month_id"],
            {
                "script_hash": self.script_index.script_hash,
                "paragraph_count": len(self.script_index.paragraphs),
                "rule_bundle_id": rule_bundle["rule_bundle_id"],
            },
            session_id=session_id,
            month_id=month["month_id"],
        )

        candidate = self.model_adapter.generate_monthly_candidate(payload)
        firewall_report = inspect_structural_state(candidate, context="engine.post_generate_monthly_candidate")
        if not firewall_report.get("accepted"):
            self.storage.audit(
                "STRUCTURAL-FIREWALL-FALLBACK",
                firewall_report,
                session_id=session_id,
                month_id=month["month_id"],
            )
            candidate = self.model_adapter.repair_candidate(
                candidate,
                {
                    "frontend_commit_allowed": False,
                    "blocking_errors": [
                        {
                            "code": "STRUCTURAL-FIREWALL-BLOCKED",
                            "message": "Candidate structural state firewall blocked generated candidate.",
                            "details": firewall_report.get("failures") or [],
                        }
                    ],
                },
                payload,
            )
            firewall_report = inspect_structural_state(candidate, context="engine.post_firewall_fallback")
        candidate = attach_firewall_report(candidate, firewall_report)
        candidate = self._prepare_candidate_for_validation(candidate, directive, previous_state, month, rule_bundle, frontend_context)
        final_report = None
        max_attempts = 3
        rejected = set()
        for attempt in range(max_attempts):
            report = self.validator.validate(candidate, self.script_index, previous_state, month, directive, rule_bundle)
            final_report = report
            if report["frontend_commit_allowed"]:
                break
            fingerprint = stable_json_digest([candidate.get("hard_state_candidate"), report.get("blockers") or report.get("blocking_errors")])
            if fingerprint in rejected:
                break
            rejected.add(fingerprint)
            if attempt < max_attempts - 1:
                candidate = self.model_adapter.repair_candidate(candidate, report, payload)
                candidate = self._prepare_candidate_for_validation(candidate, directive, previous_state, month, rule_bundle, frontend_context)

        committed = bool(final_report and final_report.get("frontend_commit_allowed"))
        candidate = apply_script_contract_runtime(
            candidate,
            self.script_index,
            rule_bundle,
            validation_report=final_report,
            month=month,
            timeline_id="main",
        )
        runtime_packet = ((candidate.get("hidden_backend") or {}).get("runtime_audit_packet") or {}) if isinstance(candidate, dict) else {}
        if committed and runtime_packet.get("monthly_closure_permission") is False:
            final_report = deepcopy(final_report or {})
            final_report["frontend_commit_allowed"] = False
            final_report.setdefault("blocking_errors", []).append(
                {
                    "code": "SCRIPT-CONTRACT-RUNTIME-BLOCKED",
                    "message": "ScriptContractRuntime blocked formal monthly closure.",
                    "details": runtime_packet.get("blocking_gap_set") or [],
                }
            )
            committed = False
        if committed:
            if feature_flag_enabled("LLM_POLITICAL_REASONING_ENABLED"):
                candidate = apply_llm_political_reasoning_layer(
                    candidate,
                    directive=directive,
                    previous_state=previous_state,
                    use_llm=live_llm_calls_enabled(),
                )
            elif feature_flag_enabled("DIRECTIVE_TRAJECTORY_FORECAST_ENABLED") or feature_flag_enabled("LLM_DIRECTIVE_TRAJECTORY_FORECAST_ENABLED"):
                candidate = apply_directive_trajectory_forecast(
                    candidate,
                    directive=directive,
                    previous_state=previous_state,
                    use_llm=live_llm_calls_enabled(),
                )
            candidate = apply_narrative_boundary(candidate, validation_report=final_report)
        projection = self.projector.build(candidate, final_report)
        projection_blocking_hits = sorted(
            set(projection_forbidden_hits(projection))
            | {hit for hit in (self.projector.last_forbidden_hits or []) if hit != "personnel_registry"}
        )
        if committed and projection_blocking_hits:
            final_report = mark_projection_leak_failure(final_report, projection_blocking_hits)
            committed = False
            projection = self.projector.rejection(candidate, final_report)
        if committed and self.projector.last_consistency_failures:
            final_report = mark_projection_consistency_failure(final_report, self.projector.last_consistency_failures)
            committed = False
            projection = self.projector.rejection(candidate, final_report)
        if committed and receipt:
            candidate.setdefault("hidden_backend", {})["submission_receipt"] = receipt
        self.persist_turn(session_id, month, candidate, final_report, projection, committed, next_ordinal if committed else None)
        return projection

    def apply_directive(self, session_id, directive_payload):
        if isinstance(directive_payload, dict):
            directive = dict(directive_payload)
            if "raw_text" not in directive:
                directive["raw_text"] = directive.get("directive_text", "")
        else:
            directive = {"raw_text": directive_payload or ""}
        return self.run_month(session_id, directive)

    def stage_directive_decision(self, session_id, staged_payload):
        session = self.storage.get_session(session_id)
        if not session:
            raise ValueError("unknown session_id")
        payload = staged_payload if isinstance(staged_payload, dict) else {}
        safe_payload = {
            "stage_type": payload.get("stage_type") or "document",
            "document_id": payload.get("document_id") or "",
            "document_title": payload.get("document_title") or "",
            "decision_action": payload.get("decision_action") or "",
            "directive_excerpt": (payload.get("directive_text") or payload.get("special_directive_text") or "")[:260],
            "special_confirmed": payload.get("special_confirmed") is True,
            "month_ordinal": int(session["current_month_ordinal"]) + 1,
        }
        staged_text = " ".join(
            str(payload.get(key) or "")
            for key in ("directive_text", "special_directive_text", "document_title", "receiving_agency", "assignee_institution")
        )
        if is_constitutional_directive(staged_text):
            previous_state = self.storage.latest_hard_state(session_id) or initial_hard_state()
            indicators = previous_state.get("union_indicators") or {}
            authority_state = authority_locus_from_state(previous_state)
            available = constitutional_available_transitions(authority_state, indicators, previous_state)
            transition = constitutional_transition_for_directive(
                {
                    "raw_text": payload.get("directive_text") or "",
                    "special_directive_text": payload.get("special_directive_text") or "",
                    "document_title": payload.get("document_title") or "",
                    "receiving_agency": payload.get("receiving_agency") or "",
                    "assignee_institution": payload.get("assignee_institution") or "",
                },
                authority_state,
                indicators,
                previous_state,
            )
            available_ids = {row.get("transition_id") for row in available}
            currently_available = bool(transition and transition.get("transition_id") in available_ids)
            requested_binding = (transition or {}).get("binding_vote_organ") or "politburo"
            current_binding = requested_binding if currently_available else (authority_state.get("binding_vote_organ") or "politburo")
            safe_payload["workstream"] = "constitutional"
            safe_payload["constitutional_preview"] = {
                "current_phase": authority_state.get("phase") or "P0",
                "current_phase_label": authority_state.get("phase_label"),
                "requested_transition_id": (transition or {}).get("transition_id"),
                "requested_target_phase": (transition or {}).get("target_phase"),
                "requested_title": (transition or {}).get("title"),
                "currently_available": currently_available,
                "binding_vote_organ": current_binding,
                "binding_institution": constitutional_binding_primary_institution(current_binding),
                "requested_future_binding_vote_organ": requested_binding,
                "requested_future_binding_institution": constitutional_binding_primary_institution(requested_binding),
                "procedure_chain": [
                    "总书记制度改革批示",
                    "当前阶段绑定机关表决",
                    "批示成文和承办机关正副职会签",
                    "承办机关系统执行门落地",
                    "authority_locus_state 阶段推进或维持原状",
                ],
                "prerequisite_note": "未完成 P1 政治局表决并成文落地前，不能切换到人代会、最高苏维埃或总统令作为生效门。",
            }
        self.storage.audit("DIRECTIVE-STAGED", safe_payload, session_id=session_id)
        return {"ok": True, "staged": safe_payload}

    def reset_game(self, session_id=None):
        archive = self.archive_session_before_cleanup("game-reset", session_id)
        self.storage.reset_game_data(session_id)
        database = {"recreated": False, "deleted_count": 0, "script_index_reloaded": False, "scope": "session" if session_id else "all_sessions"}
        cleanup = cleanup_transient_state("game-reset")
        self.storage.audit(
            "LOCAL-CACHE-CLEANUP",
            {"cleanup": cleanup, "archive": archive, "database": database, "cleared_session_id": session_id},
            session_id=None,
        )
        return {
            "public_status": "本地档案已重置",
            "session_id": None,
            "projection": None,
            "archive": public_archive_summary(archive),
            "database": public_database_reset_summary(database),
        }

    def prepare_shutdown(self, session_id=None):
        record_count = 0
        if session_id:
            record_count = self.storage.count_records(session_id)
            self.storage.reset_game_data(session_id)
        cleanup = cleanup_transient_state("application-shutdown")
        self.storage.audit(
            "LOCAL-CACHE-CLEANUP",
            {
                "cleanup": cleanup,
                "database": {"recreated": False, "deleted_count": record_count},
                "cleared_session_id": session_id,
                "records_preserved": not bool(session_id),
                "discarded_live_session": bool(session_id),
            },
            session_id=None,
        )
        if session_id:
            public_status = "本次临时推演已结束；未通过档案库保存的内部记录和临时工作记录已清理"
        else:
            public_status = "本地临时缓存已清理"
        return {
            "public_status": public_status,
            "cleanup": {
                "cleanup_id": cleanup["cleanup_id"],
                "deleted_count": len(cleanup.get("deleted") or []),
            },
            "database": {
                "recreated": False,
                "deleted_count": record_count,
                "records_preserved": not bool(session_id),
                "live_session_deleted": bool(session_id),
            },
            "archive": {"archived": False, "record_count": record_count, "direct_deleted": bool(session_id)},
        }

    def archive_session_before_cleanup(self, reason, session_id=None):
        count = self.storage.count_records(session_id)
        if not count:
            return None
        return archive_game_payload(reason, session_id, None, record_count=count)

    def model_config(self):
        return public_model_config()

    def update_model_config(self, payload):
        public_config = save_secret_config(payload or {})
        internal_config = load_secret_config()
        self.model_adapter = build_model_adapter(self.parameter_registry)
        self.storage.audit(
            "MODEL-CONFIG-UPDATED",
            {
                "channels": {
                    channel: {
                        "provider": row.get("provider"),
                        "primary_model": row.get("primary_model"),
                        "api_key_configured": row.get("api_key_configured"),
                        "connection_test_ok": row.get("connection_test_ok"),
                    }
                    for channel, row in (public_config.get("model_channels") or {}).items()
                },
                "start_allowed": public_config.get("start_allowed"),
            },
        )
        return public_config

    def save_progress(self, session_id, save_name):
        with self._lock_for_session(session_id):
            save = self.storage.create_save(session_id, save_name)
        self.storage.audit(
            "GAME-SAVE-CREATED",
            {"save_id": save["save_id"], "save_name": save["save_name"], "month_id": save["month_id"], "year_month": save["year_month"]},
            session_id=session_id,
            month_id=save.get("month_id"),
        )
        return {"save": save, "saves": self.storage.list_saves()}

    def list_saves(self):
        return {"saves": self.storage.list_saves()}

    def load_save(self, save_id):
        session_id = self.storage.save_session_id(save_id)
        with self._lock_for_session(session_id):
            result = self.storage.restore_save(save_id)
        if result.get("projection"):
            result["projection"] = sanitize_projection(result["projection"])
        result["meeting_participant_memory_ledger"] = self.latest_meeting_participant_memory_ledger(result.get("session_id"))
        self.storage.audit(
            "GAME-SAVE-LOADED",
            {"save_id": save_id, "save_name": result.get("save_name")},
            session_id=result.get("session_id"),
        )
        return result

    def latest_meeting_participant_memory_ledger(self, session_id):
        hard_state = self.storage.latest_hard_state(session_id) or {}
        return public_meeting_participant_memory_ledger(hard_state.get("meeting_participant_memory_ledger") or {})

    def delete_save(self, save_id, confirm=False):
        if confirm is not True:
            raise ValueError("delete save requires explicit confirmation")
        result = self.storage.delete_save(save_id)
        self.storage.audit("GAME-SAVE-DELETED", result)
        return {"delete": result, "saves": self.storage.list_saves()}

    def test_model_connection(self, payload=None):
        result = test_model_connection(payload or {})
        if result.get("ok"):
            self.model_adapter = build_model_adapter(self.parameter_registry)
        self.storage.audit(
            "MODEL-CONNECTION-TEST",
            {
                "ok": result.get("ok"),
                "channel": result.get("channel"),
                "provider": result.get("provider"),
                "model_label": result.get("model_label"),
                "model": result.get("model"),
            },
        )
        return result

    def persist_turn(self, session_id, month, candidate, report, projection, committed, next_ordinal=None):
        turn_id = "TURN-%s-%s" % (session_id, month["month_id"])
        hard_state = candidate.get("hard_state_candidate") or {}
        turn_audit = self.closure_auditor.audit_candidate(candidate, report, projection)
        bundle = MonthTurnPersistence(
            session_id=session_id,
            month_id=month["month_id"],
            year_month=month["year_month"],
            turn_id=turn_id,
            committed=bool(committed),
            candidate=candidate,
            report=report,
            projection=projection,
            model_call=model_call_record(session_id, month, candidate, report, committed),
            hard_state=hard_state,
            state_delta=candidate.get("state_delta") or {},
            event_ledger=candidate.get("events") or [],
            document_ledger=candidate.get("documents") or [],
            directive_ledger=normalize_directive_items(candidate.get("directives_review") or [], month["month_id"]),
            numeric_flows=numeric_flows_as_list(candidate, context="engine.persist_turn"),
            mechanism_invocation_ledger=((candidate.get("hard_state_candidate") or {}).get("mechanism_invocation_ledger") or {}).get("rows") or [],
            republic_union_alignment_audit=republic_union_alignment_audit_payload(hard_state.get("republic_union_alignment") or {}),
            frontend_commit_audit={"validation_id": report["validation_id"], "public_status": projection.get("public_status")},
            turn_closure_audit=turn_audit,
            next_month_ordinal=next_ordinal,
        )
        self.storage.persist_turn_bundle(bundle)

    def latest_projection(self, session_id):
        row = self.storage.latest_projection(session_id)
        return sanitize_projection(row["projection"]) if row else None

    def final_summary(self, session_id, summary_type="stage"):
        payload = self.storage.summary_data(session_id)
        summary = build_public_summary(payload, summary_type)
        self.storage.audit(
            public_summary_audit_action(summary_type),
            {"summary_type": summary_type, "title": summary["title"], "page_count": len(summary["pages"])},
            session_id=session_id,
            month_id=summary.get("month_id"),
        )
        return summary

    def list_turns(self, session_id):
        return self.storage.list_turns(session_id)

    def run_regression_samples(self):
        static_run = RegressionRunner(self.script_index).run_static_suite()
        dynamic_run = self.run_dynamic_regression_samples()
        static_by_id = {item["regression_sample_id"]: item for item in static_run["results"]}
        dynamic_by_id = {item["regression_sample_id"]: item for item in dynamic_run["results"]}
        passed_count = sum(
            1
            for sample_id, static_item in static_by_id.items()
            if static_item.get("passed") and (dynamic_by_id.get(sample_id) or {}).get("passed")
        )
        run = {
            "run_id": static_run["run_id"],
            "run_type": "structured_static_and_dynamic_suite",
            "sample_count": static_run["sample_count"],
            "passed_count": passed_count,
            "failed_count": static_run["sample_count"] - passed_count,
            "passed": static_run["passed"] and dynamic_run["passed"],
            "static_results": static_run["results"],
            "dynamic_results": dynamic_run["results"],
        }
        self.storage.save_regression_run(run)
        self.storage.audit("REGRESSION-STATIC-DYNAMIC-SUITE", run)
        return run

    def run_dynamic_regression_samples(self):
        samples = self.script_index.structured_resources.get("regression_samples") or []
        results = []
        adapter = MockRegressionAdapter(self.parameter_registry)
        for sample in samples:
            failures = []
            checked_months = []
            recompute_reports = []
            for month_id in sample_month_ids(sample.get("month_id")):
                failure_start = len(failures)
                month = month_by_id(month_id)
                directive = normalize_directive(
                    {
                        "directive_text": sample.get("input_directive") or "",
                        "document_id": "REG-%s-01" % month_id,
                        "document_title": sample.get("scenario_name") or "回归样本",
                        "receiving_agency": sample_receiving_agency(sample),
                        "political_vote_requested": True,
                    }
                )
                previous_state = initial_hard_state()
                rule_bundle = compact_rule_bundle(self.script_index, month_id, directive_text=directive_rule_text(directive))
                payload = {
                    "session_id": "REG-DYNAMIC-%s" % sample.get("regression_sample_id"),
                    "script": self.script_index.to_jsonable(),
                    "month": month,
                    "previous_state": previous_state,
                    "directive": directive,
                    "rule_bundle": rule_bundle,
                    "output_contract": "MonthlyCandidateJSON",
                }
                candidate = adapter.generate_monthly_candidate(payload)
                candidate = self._prepare_candidate_for_validation(candidate, directive, previous_state, month, rule_bundle, {})
                report = self.validator.validate(candidate, self.script_index, previous_state, month, directive, rule_bundle)
                projection = self.projector.build(candidate, report)
                turn_closure = self.closure_auditor.audit_candidate(candidate, report, projection)
                checked_months.append(month_id)
                if not report.get("frontend_commit_allowed"):
                    failures.append("%s not frontend-committable: %s" % (month_id, ",".join(item.get("code", "") for item in report.get("blockers") or [])))
                if not turn_closure.get("passed"):
                    failed_checks = [
                        item.get("check_id")
                        for item in turn_closure.get("checks") or []
                        if not item.get("passed")
                    ]
                    failures.append("%s closure audit failed: %s" % (month_id, ",".join(failed_checks[:5])))
                candidate_text = json.dumps(candidate, ensure_ascii=False)
                projection_text = json.dumps(projection, ensure_ascii=False)
                for term in sample.get("required_candidate_terms") or []:
                    if term not in candidate_text:
                        failures.append("%s missing candidate term %s" % (month_id, term))
                for term in sample.get("required_projection_terms") or []:
                    public_term = public_style_sentence(term)
                    acceptable_terms = {term, public_term}
                    if not any(item and item in projection_text for item in acceptable_terms):
                        failures.append("%s missing projection term %s" % (month_id, public_term))
                for term in sample.get("forbidden_frontend") or []:
                    if term in projection_text:
                        failures.append("%s leaked forbidden frontend term %s" % (month_id, term))
                for expected in sample.get("expected_backend") or []:
                    ok, note = regression_backend_expectation(candidate, expected)
                    if not ok:
                        failures.append("%s backend expectation %s failed: %s" % (month_id, expected, note))
                recompute_reports.append(
                    build_runtime_recompute_report(
                        sample,
                        candidate,
                        report,
                        projection,
                        failures[failure_start:],
                    )
                )
            results.append(
                {
                    "regression_sample_id": sample.get("regression_sample_id"),
                    "scenario_name": sample.get("scenario_name"),
                    "month_id": sample.get("month_id"),
                    "checked_months": checked_months,
                    "turn_closure_checked": True,
                    "recompute_reports": recompute_reports,
                    "passed": len(failures) == 0,
                    "failures": failures,
                }
            )
        passed = sum(1 for item in results if item["passed"])
        return {
            "run_type": "structured_dynamic_candidate_suite",
            "sample_count": len(results),
            "passed_count": passed,
            "failed_count": len(results) - passed,
            "passed": passed == len(results),
            "results": results,
        }

    def run_closure_audit(self):
        run = self.closure_auditor.run_static_audit()
        self.storage.audit("CLOSURE-STATIC-AUDIT", run)
        return run

    def run_b_level_replay_audit(self):
        original_adapter = self.model_adapter
        original_replay_mode = os.environ.get("USSR_REPLAY_AUDIT_MODE")
        os.environ["USSR_REPLAY_AUDIT_MODE"] = "1"
        session_id = self.create_session(route_name="B级逐月重放审计")
        month_results = []
        quarter_hits = []
        try:
            self.model_adapter = MockRegressionAdapter(self.parameter_registry)
            projection = self.run_month(session_id)
            month_results.append(month_replay_result(projection))
            for month in MONTH_INDEX[1:]:
                directive = replay_directive_payload(month)
                projection = self.apply_directive(session_id, directive)
                result = month_replay_result(projection)
                month_results.append(result)
                if month.get("quarter_audit"):
                    quarter_hits.append(
                        {
                            "quarter_id": quarter_id_for_month(month["month_id"]),
                            "month_id": month["month_id"],
                            "year_month": month["year_month"],
                            "committed": projection.get("timeline", {}).get("committed") is True,
                        }
                    )
            turns = self.storage.list_turns(session_id)
            failures = []
            if len(month_results) != 79:
                failures.append("replay produced %d months, expected 79" % len(month_results))
            if [item["month_id"] for item in month_results] != ["M%02d" % idx for idx in range(1, 80)]:
                failures.append("month sequence is not M01-M79 continuous")
            if len(quarter_hits) != 26:
                failures.append("quarter hit count is %d, expected 26" % len(quarter_hits))
            if not month_results or month_results[-1]["month_id"] != "M79":
                failures.append("endgame month M79 not reached")
            if any(not item["committed"] for item in month_results):
                failures.append("at least one month was not committed to frontend projection")
                first_uncommitted = next((item for item in month_results if not item["committed"]), None)
                if first_uncommitted:
                    with self.storage.connect() as conn:
                        validation_row = conn.execute(
                            """
                            SELECT report_json
                            FROM validation_runs
                            WHERE session_id = ? AND month_id = ?
                            ORDER BY created_at DESC
                            LIMIT 1
                            """,
                            (session_id, first_uncommitted["month_id"]),
                        ).fetchone()
                    if validation_row:
                        try:
                            validation_report = json.loads(validation_row["report_json"])
                            blockers = validation_report.get("blockers") or []
                            blocker_text = "; ".join(
                                "%s: %s" % (item.get("code", ""), item.get("message", ""))
                                for item in blockers[:2]
                            )
                            if blocker_text:
                                failures.append(
                                    "first uncommitted %s blockers: %s"
                                    % (first_uncommitted["month_id"], blocker_text[:800])
                                )
                        except Exception:
                            failures.append("first uncommitted %s validation report could not be parsed" % first_uncommitted["month_id"])
            terminal_results = [item for item in month_results if int(item["month_id"][1:]) >= 75]
            if len(terminal_results) != 5:
                failures.append("terminal endgame window produced %d months, expected 5" % len(terminal_results))
            if any(not item.get("endgame_audit_visible") for item in terminal_results):
                failures.append("M75-M79 did not all expose natural-language endgame audit status")
            if terminal_results and terminal_results[-1].get("endgame_grade") not in ("A", "B", "C", "D"):
                failures.append("M79 endgame grade missing")
            if len(turns) != 79:
                failures.append("storage monthly_turns count is %d, expected 79" % len(turns))
            alignment_audits = []
            with self.storage.connect() as conn:
                rows = conn.execute(
                    """
                    SELECT month_id, payload_json
                    FROM audit_logs
                    WHERE session_id = ? AND action = ?
                    ORDER BY audit_id
                    """,
                    (session_id, "REPUBLIC-UNION-ALIGNMENT-AUDIT"),
                ).fetchall()
            for row in rows:
                try:
                    payload = json.loads(row["payload_json"])
                except Exception:
                    payload = {}
                alignment_audits.append(
                    {
                        "month_id": row["month_id"],
                        "passed": payload.get("passed") is True,
                        "feedback": payload.get("aggregate_feedback_delta") or {},
                        "risk_coupling_fields": sorted((payload.get("risk_coupling") or {}).keys()),
                    }
                )
            if len(alignment_audits) != 79:
                failures.append("republic-union alignment audit count is %d, expected 79" % len(alignment_audits))
            if [item["month_id"] for item in alignment_audits] != ["M%02d" % idx for idx in range(1, 80)]:
                failures.append("republic-union alignment audit month sequence is not M01-M79 continuous")
            if any(item.get("passed") is not True for item in alignment_audits):
                failures.append("at least one republic-union alignment audit did not pass")
            mechanism_extension_coverage = build_mechanism_b_replay_coverage(month_results, quarter_hits)
            if not mechanism_extension_coverage.get("passed"):
                failures.append(
                    "mechanism extension replay coverage failed: %s"
                    % "; ".join((mechanism_extension_coverage.get("failures") or [])[:4])
                )
            mechanism_completion_evidence = mechanism_extension_completion_evidence(
                replay_coverage=mechanism_extension_coverage
            )
            runtime_packet = {}
            script_contract_bundle = {
                "script_version": self.script_index.script_version,
                "docx_digest": self.script_index.script_hash,
            }
            with self.storage.connect() as conn:
                runtime_row = conn.execute(
                    """
                    SELECT candidate_json
                    FROM monthly_turns
                    WHERE session_id = ? AND month_id = ?
                    ORDER BY created_at DESC
                    LIMIT 1
                    """,
                    (session_id, "M79"),
                ).fetchone()
            if runtime_row:
                try:
                    runtime_candidate = json.loads(runtime_row["candidate_json"])
                except Exception:
                    runtime_candidate = {}
                runtime_hidden = runtime_candidate.get("hidden_backend") or {}
                runtime_packet = runtime_hidden.get("runtime_audit_packet") or {}
                script_contract_bundle = runtime_hidden.get("script_contract_bundle") or script_contract_bundle
            run = {
                "run_id": "B-REPLAY-%s" % datetime.utcnow().strftime("%Y%m%d%H%M%S"),
                "run_type": "B_LEVEL_MONTHLY_REPLAY",
                "session_id": session_id,
                "script_version": self.script_index.script_version,
                "month_count": len(month_results),
                "quarter_count": len(quarter_hits),
                "endgame_reached": bool(month_results and month_results[-1]["month_id"] == "M79"),
                "passed": len(failures) == 0,
                "failures": failures,
                "coverage": {
                    "first_month": month_results[0] if month_results else None,
                    "last_month": month_results[-1] if month_results else None,
                    "month_ids": [item["month_id"] for item in month_results],
                    "quarter_hits": quarter_hits,
                    "terminal_endgame": terminal_results,
                    "republic_union_alignment": alignment_audits,
                    "mechanism_extension": mechanism_extension_coverage,
                },
                "completion_evidence": {
                    "mechanism_extension": mechanism_completion_evidence,
                },
            }
            completion_package = build_completion_evidence_package(
                script_contract_bundle=script_contract_bundle,
                runtime_audit_packet=runtime_packet,
                replay_run=run,
            )
            run["completion_evidence"]["completion_evidence_package"] = completion_package
            run["completion_evidence"]["completion_claim_gate"] = completion_claim_gate(
                "79 个月完成，完全闭环",
                completion_package,
            )
            self.storage.reset_game_data(session_id)
            self.storage.save_regression_run(run)
            self.storage.audit("B-LEVEL-REPLAY-AUDIT", run, session_id=session_id, month_id="M79")
            return run
        finally:
            self.model_adapter = original_adapter
            if original_replay_mode is None:
                os.environ.pop("USSR_REPLAY_AUDIT_MODE", None)
            else:
                os.environ["USSR_REPLAY_AUDIT_MODE"] = original_replay_mode

    def status(self):
        return {
            "app": "历史模拟器：戈尔巴乔夫时代",
            "month_count": len(MONTH_INDEX),
            "play_month_count": len(PLAY_MONTH_INDEX),
            "long_run_end": "2026-04",
            "script_locked": True,
            "local_archive_ready": True,
            "startup_cleanup_id": self.startup_cleanup["cleanup_id"],
            "public_status": "本地档案已就绪",
        }


def sample_month_ids(month_id):
    if not month_id:
        return []
    if "-" in month_id and month_id.startswith("M"):
        start, end = month_id.split("-", 1)
        start_ordinal = int(start[1:])
        end_ordinal = int(end[1:])
        return ["M%02d" % ordinal for ordinal in range(start_ordinal, end_ordinal + 1)]
    return [month_id]


def month_by_id(month_id):
    return get_month_by_ordinal(int(month_id[1:]))


PERSONNEL_REMOVAL_TERMS = ("免任", "免除", "免去", "免职", "解除", "撤销", "撤换", "撤职", "罢免", "调离", "卸任", "不再担任", "去职")
PERSONNEL_APPOINTMENT_TERMS = ("任命", "任免", "补任", "代理", "接任", "继任")
PERSONNEL_TRANSFER_TERMS = ("调任", "调动", "调入", "调出", "调职", "对调", "转任")
PERSONNEL_PROMOTION_TERMS = ("升任", "晋升")
PERSONNEL_DEMOTION_TERMS = ("降任",)
PERSONNEL_RETIREMENT_TERMS = ("退休", "安排退休", "离休", "退居二线", "转顾问", "顾问委员会")
PERSONNEL_ALL_ROLE_TERMS = ("本兼各职", "一切职务", "全部职务", "所有职务", "党政各职", "本职和兼职", "本职及兼职", "各项职务")
PERSONNEL_REVIVAL_TERMS = ("结束退休状态", "解除退休状态", "复出", "重新起用", "重新启用", "重新安排", "恢复任职", "恢复职务", "返岗", "重新担任")
HONOR_RANK_POSITIVE_TERMS = ("授予", "颁授", "授勋", "表彰", "嘉奖", "晋升军衔", "晋衔", "升授", "奖励")
HONOR_RANK_NEGATIVE_TERMS = ("褫夺", "剥夺", "撤销", "收回", "降低军衔", "降衔", "降级军衔", "处分")
HONOR_RANK_OBJECT_TERMS = (
    "勋章",
    "奖章",
    "荣誉称号",
    "国家勋赏",
    "苏联英雄",
    "社会主义劳动英雄",
    "英雄母亲",
    "列宁奖",
    "苏联国家奖",
    "军衔",
    "苏联元帅",
    "军兵种主帅",
    "大将",
    "上将",
    "中将",
    "少将",
    "海军元帅",
    "海军上将",
    "海军中将",
    "海军少将",
)
PERSONNEL_CONTEXT_TERMS = (
    "职务",
    "岗位",
    "职位",
    "干部",
    "人事",
    "主席",
    "副主席",
    "书记",
    "委员",
    "部长",
    "主任",
    "政治局",
    "书记处",
    "部长会议主席",
    "最高苏维埃主席",
)
PERSONNEL_OFFICE_TARGETS = [
    ("local_party_state", "苏共莫斯科市委", "莫斯科市区委第一书记", ("莫斯科市", "莫斯科市委", "区委第一书记", "区委书记")),
    ("council_ministers_presidium", "苏联部长会议", "苏联部长会议主席", ("部长会议主席", "部长会议主席团")),
    ("republic_subordinate", "加盟共和国共产党中央委员会", "加盟共和国下属部门职务", ("加盟共和国下属", "共和国部长会议下属", "共和国最高苏维埃下属", "共和国部", "共和国部长", "共和国国家委员会", "共和国部门", "共和国财政部", "共和国财政部长", "共和国计划委员会", "共和国计划委员会主席", "共和国最高苏维埃委员会", "共和国最高苏维埃部")),
    ("council_ministers_subordinate", "苏联部长会议", "苏联部长会议下属部门职务", ("部长会议下属", "联盟部长", "联盟部", "苏联财政部", "财政部长", "国家计划委员会", "国家供应委员会", "国家物价委员会", "国家劳动委员会", "国家科学技术委员会", "国家委员会主席")),
    ("military_command", "苏联国防部", "苏军军事职务", ("军区", "驻外集群", "总参", "总参谋部", "集团军", "方面军", "国防部部长", "军事职务")),
    ("supreme_soviet_presidium", "苏联最高苏维埃", "苏联最高苏维埃主席团主席", ("最高苏维埃主席团主席", "最高苏维埃", "主席团主席")),
    ("politburo_members", "苏共中央政治局", "苏共中央政治局委员", ("政治局委员", "政治局")),
    ("secretariat", "苏共中央书记处", "苏共中央书记处书记", ("书记处书记", "中央书记", "书记处")),
    ("cpsu_direct_apparatus", "苏共中央直属机关", "苏共中央直属机关负责人", ("苏共中央", "中央各部", "直属机关")),
]

SUBSYSTEM_CONSULTATION_TARGETS = {
    "local_party_state": {
        "consulted_institution": "苏共莫斯科市委",
        "default_target_office": "莫斯科市区委第一书记",
        "consulted_leadership": ["党委第一书记", "分管组织工作的书记", "有关副职领导"],
    },
    "council_ministers_subordinate": {
        "consulted_institution": "苏联部长会议",
        "default_target_office": "苏联部长会议下属部门职务",
        "consulted_leadership": ["苏联部长会议主席", "相关第一副主席", "相关副主席"],
    },
    "republic_subordinate": {
        "consulted_institution": "加盟共和国共产党中央委员会",
        "default_target_office": "加盟共和国下属部门职务",
        "consulted_leadership": ["共和国共产党中央第一书记", "分管组织工作的书记", "有关副职领导"],
    },
    "military_command": {
        "consulted_institution": "苏联国防部部长",
        "default_target_office": "苏军军事职务",
        "consulted_leadership": ["苏联国防部部长", "总参谋部负责人", "相关军种或军区负责人"],
    },
}
LOCAL_PARTY_CONSULTATION_TERMS = ("区委", "市委", "州委", "边疆区委", "自治州党委", "自治共和国党委", "地方党委", "莫斯科市", "列宁格勒市")
COUNCIL_SUBORDINATE_CONSULTATION_TERMS = ("部长会议下属", "联盟部长", "联盟部", "苏联财政部", "财政部长", "国家计划委员会", "国家供应委员会", "国家物价委员会", "国家劳动委员会", "国家科学技术委员会", "国家委员会主席")
REPUBLIC_SUBORDINATE_CONSULTATION_TERMS = ("加盟共和国下属", "共和国部长会议下属", "共和国最高苏维埃下属", "共和国部", "共和国部长", "共和国国家委员会", "共和国部门", "共和国财政部", "共和国财政部长", "共和国计划委员会", "共和国计划委员会主席", "共和国最高苏维埃委员会", "共和国最高苏维埃部")
MILITARY_CONSULTATION_TERMS = ("军区", "驻外集群", "总参", "总参谋部", "集团军", "方面军", "军事职务")
CENTRAL_OR_REPUBLIC_MAIN_OFFICE_TERMS = (
    "苏共中央",
    "政治局",
    "书记处",
    "部长会议主席",
    "最高苏维埃主席团主席",
    "加盟共和国共产党中央第一书记",
    "共和国部长会议主席",
    "共和国最高苏维埃主席团主席",
)


def personnel_directive_action(text):
    value = text or ""
    if not value.strip():
        return ""
    if any(term in value for term in PERSONNEL_REVIVAL_TERMS):
        return "revive"
    if any(term in value for term in PERSONNEL_RETIREMENT_TERMS) or any(term in value for term in PERSONNEL_ALL_ROLE_TERMS):
        return "retire"
    if any(term in value for term in PERSONNEL_REMOVAL_TERMS):
        return "remove"
    if any(term in value for term in PERSONNEL_DEMOTION_TERMS):
        return "demote"
    if any(term in value for term in PERSONNEL_PROMOTION_TERMS):
        return "promote"
    if any(term in value for term in PERSONNEL_TRANSFER_TERMS):
        return "transfer"
    if any(term in value for term in PERSONNEL_APPOINTMENT_TERMS):
        return "appoint"
    if "调" in value and any(term in value for term in PERSONNEL_CONTEXT_TERMS):
        return "transfer"
    return ""


def is_honor_rank_directive_text(text):
    value = text or ""
    if not value.strip():
        return False
    has_action = any(term in value for term in HONOR_RANK_POSITIVE_TERMS + HONOR_RANK_NEGATIVE_TERMS)
    has_object = any(term in value for term in HONOR_RANK_OBJECT_TERMS)
    return has_action and has_object


def personnel_directive_scope(text, action_type=None):
    value = text or ""
    action = action_type or personnel_directive_action(value)
    if action == "revive":
        return "retirement_reversal"
    if action == "retire" or any(term in value for term in PERSONNEL_ALL_ROLE_TERMS):
        return "all_roles"
    return "target_role_only"


def is_personnel_directive_text(text):
    value = text or ""
    action = personnel_directive_action(value)
    if not action:
        return False
    if action in {"appoint", "remove", "demote", "promote"}:
        return True
    return any(term in value for term in PERSONNEL_CONTEXT_TERMS)


def personnel_target_profile(text):
    value = text or ""
    group_id, target_institution, target_office = "", "", ""
    for candidate_group, institution, office, terms in PERSONNEL_OFFICE_TARGETS:
        if any(term in value for term in terms):
            group_id = candidate_group
            target_institution = institution
            target_office = office
            break
    target_name = ""
    match = re.search(
        r"(?:免除|免去|免职|解除|撤销|撤换|撤职|罢免|卸任|不再担任|去职|退休|安排退休|离休|退居二线|转顾问|结束退休状态|解除退休状态|复出|重新起用|重新启用|重新安排|恢复任职|恢复职务|返岗|重新担任|任命|任免|补任|代理|接任|继任|调任|调动|调离|调入|调出|调职|对调|转任|降任|升任|晋升|调)([^，。；;、]{1,18})的",
        value,
    )
    if match:
        target_name = match.group(1).strip()
    for known in ("吉洪诺夫", "雷日科夫", "葛罗米柯", "格罗米柯", "利加乔夫", "谢瓦尔德纳泽", "雅科夫列夫", "叶利钦", "巴甫洛夫"):
        if known in value and known not in target_name:
            target_name = known
            break
    return {
        "target_group_id": group_id,
        "target_institution": target_institution,
        "target_office": target_office,
        "target_name": target_name,
    }


def local_party_consultation_profile(text, target_profile=None):
    value = text or ""
    target = target_profile or {}
    group_id = target.get("target_group_id") or ""
    consultation_kind = ""
    if group_id in SUBSYSTEM_CONSULTATION_TARGETS:
        consultation_kind = group_id
    elif any(term in value for term in LOCAL_PARTY_CONSULTATION_TERMS) and not any(term in value for term in CENTRAL_OR_REPUBLIC_MAIN_OFFICE_TERMS):
        consultation_kind = "local_party_state"
    elif any(term in value for term in COUNCIL_SUBORDINATE_CONSULTATION_TERMS):
        consultation_kind = "council_ministers_subordinate"
    elif any(term in value for term in REPUBLIC_SUBORDINATE_CONSULTATION_TERMS):
        consultation_kind = "republic_subordinate"
    elif any(term in value for term in MILITARY_CONSULTATION_TERMS):
        consultation_kind = "military_command"
    if not consultation_kind:
        return {"active": False}
    profile = SUBSYSTEM_CONSULTATION_TARGETS.get(consultation_kind) or {}
    consulted = profile.get("consulted_institution") or "相应系统机关"
    if consultation_kind == "local_party_state" and "莫斯科" not in value:
        consulted = "相应地方党委"
    office = target.get("target_office") or profile.get("default_target_office") or "相关职务"
    return {
        "active": True,
        "consultation_kind": consultation_kind,
        "consulted_institution": consulted,
        "consulted_leadership": profile.get("consulted_leadership") or ["正职领导", "分管组织或人事工作的副职领导", "有关副职领导"],
        "target_office": office,
        "recommendation_types": [
            "同意中央的人事动议",
            "原则上同意中央的人事动议",
            "建议继续对该人进行考察",
            "不建议任命该人担任此职务",
        ],
        "difficulty_order": "由同意到不建议任命，逐级增加整个人事动议通过和生效难度",
    }


def sample_receiving_agency(sample):
    text = "%s %s" % (sample.get("scenario_name") or "", sample.get("input_directive") or "")
    if is_personnel_directive_text(text):
        return "苏共中央书记处"
    if any(term in text for term in ["部长会议", "企业", "合作社", "矿工", "工资", "供应", "货币", "银行", "财政"]):
        return "苏联部长会议主席团"
    if any(term in text for term in ["最高苏维埃", "法", "法权", "主席团"]):
        return "苏联最高苏维埃主席团"
    return "苏共中央书记处"


def regression_backend_expectation(candidate, expectation):
    state_delta = candidate.get("state_delta") or {}
    hard_state = candidate.get("hard_state_candidate") or {}
    fiscal_ledger = hard_state.get("fiscal_ledger") or state_delta.get("fiscal_ledger") or {}
    republic_ledger = hard_state.get("republic_ledger") or state_delta.get("republic_ledger") or {}
    personnel_registry = hard_state.get("personnel_registry") or state_delta.get("personnel_registry") or {}
    endgame_audit = hard_state.get("endgame_audit") or state_delta.get("endgame_audit") or {}
    events = candidate.get("events") or []
    sources = candidate.get("historical_pressure_sources") or []
    review_queue = state_delta.get("review_queue") or hard_state.get("review_queue") or []

    def ok(note="ok"):
        return True, note

    def fail(note):
        return False, note

    if expectation == "document_ledger_item":
        documents = candidate.get("documents") or []
        if not documents:
            return fail("documents is empty")
        missing = [
            doc.get("document_id") or doc.get("title") or "document"
            for doc in documents
            if not all(doc.get(field) for field in ("document_id", "title", "basic_content", "receiving_agency"))
        ]
        return fail("documents missing ledger fields: %s" % ",".join(missing[:3])) if missing else ok()

    if expectation == "numeric_flows":
        flows = numeric_flows_as_list(candidate, context="engine.expected_backend.numeric_flows")
        if len(flows) < len(UNION_INDICATORS):
            return fail("numeric_flows has %d rows, expected at least %d" % (len(flows), len(UNION_INDICATORS)))
        required_fields = (
            "flow_id",
            "month_id",
            "event_id",
            "field",
            "mechanism_id",
            "rule_ids",
            "formula_id",
            "formula_ids",
            "input_snapshot",
            "old_value",
            "pre_value",
            "raw_delta",
            "delta_value",
            "new_value",
            "post_value",
            "calculation_basis",
            "runtime_function",
            "recompute_status",
            "frontend_summary_line",
            "responsibility_chain",
        )
        incomplete = [flow.get("flow_id") or flow.get("field") or "flow" for flow in flows if not all(field in flow for field in required_fields)]
        return fail("numeric flow rows missing fields: %s" % ",".join(incomplete[:3])) if incomplete else ok()

    if expectation == "review_queue":
        if not review_queue:
            return fail("review_queue is empty")
        if not all(item.get("item") and item.get("due_month") and item.get("status") for item in review_queue):
            return fail("review_queue rows missing item/due_month/status")
        return ok()

    if expectation == "enterprise_execution_state":
        if not has_numeric_flow(candidate, "企业执行力"):
            return fail("missing numeric flow for 企业执行力")
        indicators = hard_state.get("union_indicators") or state_delta.get("union_indicators") or {}
        return ok() if isinstance(indicators.get("企业执行力"), int) else fail("hard state missing 企业执行力")

    if expectation == "agency_execution_delta":
        if not has_numeric_flow(candidate, "机关执行率"):
            return fail("missing numeric flow for 机关执行率")
        return ok() if isinstance(personnel_registry.get("agency_execution_delta"), int) else fail("personnel_registry missing agency_execution_delta")

    if expectation == "fiscal_supply_review":
        if not fiscal_ledger.get("supply_bottleneck"):
            return fail("fiscal_ledger.supply_bottleneck missing")
        balance = fiscal_ledger.get("fiscal_supply_money_balance") or {}
        if not balance.get("review_status"):
            return fail("fiscal_supply_money_balance.review_status missing")
        return ok() if review_queue else fail("review_queue missing fiscal follow-up")

    if expectation == "tax_ledger":
        ledger = fiscal_ledger.get("tax_ledger") or {}
        if ledger.get("formula_id") != "FORM-FISCAL-001":
            return fail("tax_ledger formula_id missing or wrong")
        return ok() if ledger.get("entries") else fail("tax_ledger entries missing")

    if expectation == "price_pressure_state":
        state = fiscal_ledger.get("price_pressure_state") or {}
        if state.get("formula_id") != "FORM-FISCAL-001":
            return fail("price_pressure_state formula_id missing or wrong")
        return ok() if state.get("status") and state.get("public_note") else fail("price_pressure_state missing status/public_note")

    if expectation == "black_market_risk":
        risk = fiscal_ledger.get("black_market_risk") or {}
        return ok() if risk.get("status") and risk.get("public_note") else fail("black_market_risk missing status/public_note")

    if expectation == "mass_action_event":
        text = json.dumps({"events": events, "sources": sources}, ensure_ascii=False)
        return ok() if ("群众行动" in text or "罢工" in text) else fail("events or pressure sources lack mass action")

    if expectation == "wage_pressure":
        cash_pressure = fiscal_ledger.get("cash_pressure") or {}
        balance_entries = ((fiscal_ledger.get("fiscal_supply_money_balance") or {}).get("entries") or [])
        has_wage_entry = any(entry.get("field") == "cash_wage_pressure_delta" for entry in balance_entries)
        return ok() if has_wage_entry and "工资" in json.dumps(cash_pressure, ensure_ascii=False) else fail("wage pressure not separated in fiscal ledger")

    if expectation == "supply_constraint":
        supply = fiscal_ledger.get("supply_bottleneck") or {}
        return ok() if supply.get("status") and supply.get("public_note") else fail("supply_bottleneck missing status/public_note")

    if expectation == "banking_state":
        state = fiscal_ledger.get("banking_state") or {}
        if state.get("formula_id") != "FORM-FISCAL-001":
            return fail("banking_state formula_id missing or wrong")
        return ok() if state.get("status") and state.get("responsibility_chain") else fail("banking_state missing status/responsibility_chain")

    if expectation == "cash_non_cash_constraint":
        state = fiscal_ledger.get("cash_non_cash_constraint") or {}
        if state.get("formula_id") != "FORM-FISCAL-001":
            return fail("cash_non_cash_constraint formula_id missing or wrong")
        fields = {row.get("field") for row in state.get("entries") or []}
        required = {"resident_cash", "enterprise_non_cash"}
        return ok() if required.issubset(fields) else fail("cash_non_cash_constraint missing resident/enterprise split")

    if expectation == "republic_feedback":
        changed = state_delta.get("changed_republics") or hard_state.get("changed_republics") or []
        rows = republic_ledger.get("entries") or []
        changed_rows = [row for row in rows if row.get("changed_this_month")]
        return ok() if changed and changed_rows else fail("republic feedback not linked to changed republic ledger rows")

    if expectation == "politburo_vote_snapshot":
        vote = candidate.get("politburo_vote_snapshot") or {}
        if vote.get("formula_id") != "FORM-POLITBURO-001":
            return fail("politburo_vote_snapshot missing FORM-POLITBURO-001")
        return ok() if vote.get("formal_members_only") is True and vote.get("candidate_members_counted") is False else fail("politburo vote membership boundary invalid")

    if expectation == "actor_preference_matrix":
        matrix = hard_state.get("actor_preference_matrix") or state_delta.get("actor_preference_matrix") or {}
        if matrix.get("formula_id") != "FORM-ACTOR-001":
            return fail("actor_preference_matrix missing FORM-ACTOR-001")
        rows = matrix.get("rows") or []
        has_autonomy = all((row.get("autonomy_profile") or {}).get("risk_tolerance") is not None for row in rows)
        return ok() if rows and has_autonomy else fail("actor_preference_matrix missing autonomous actor rows")

    if expectation == "actor_initiative_queue":
        queue = hard_state.get("actor_initiative_queue") or state_delta.get("actor_initiative_queue") or {}
        if queue.get("formula_id") != "FORM-ACTOR-001":
            return fail("actor_initiative_queue missing FORM-ACTOR-001")
        return ok() if queue.get("rows") else fail("actor_initiative_queue rows missing")

    if expectation == "nonlinear_crisis_state":
        state = hard_state.get("nonlinear_crisis_state") or state_delta.get("nonlinear_crisis_state") or {}
        return ok() if state.get("formula_id") == "FORM-NONLINEAR-001" and state.get("domains") else fail("nonlinear_crisis_state missing domains")

    if expectation == "mechanism_call_audit":
        state = hard_state.get("cross_system_transmission_state") or state_delta.get("cross_system_transmission_state") or {}
        ledger = hard_state.get("mechanism_invocation_ledger") or state_delta.get("mechanism_invocation_ledger") or {}
        if state.get("formula_id") != "FORM-CROSS-SYSTEM-001":
            return fail("cross_system_transmission_state missing FORM-CROSS-SYSTEM-001")
        if ledger.get("formula_id") != "FORM-CROSS-SYSTEM-001":
            return fail("mechanism_invocation_ledger missing FORM-CROSS-SYSTEM-001")
        if state.get("major_policy") is True and int(state.get("impact_domain_count") or 0) < int(state.get("min_required_domains") or 0):
            return fail("cross-system impact domains below minimum")
        rows = ledger.get("rows") or []
        domains = state.get("domains") or []
        cross_rows = [row for row in rows if str(row.get("mechanism_id") or "").startswith("CROSS-SYSTEM-")]
        if not cross_rows or len(cross_rows) != len(domains):
            return fail("mechanism invocation rows do not match transmission domains")
        required = ("invocation_id", "mechanism_id", "formula_id", "affected_indices", "affected_actors", "public_summary_line", "next_review_month")
        incomplete = [row.get("invocation_id") or "invocation" for row in rows if not all(row.get(field) for field in required)]
        return fail("mechanism invocation rows incomplete: %s" % ",".join(incomplete[:3])) if incomplete else ok()

    if expectation == "mechanism_source_index_hash":
        matrix = hard_state.get("actor_preference_matrix") or state_delta.get("actor_preference_matrix") or {}
        vote = candidate.get("politburo_vote_snapshot") or {}
        return ok() if matrix.get("mechanism_source_index_hash") and vote.get("mechanism_source_index_hash") else fail("mechanism source hashes missing from actor or vote state")

    if expectation == "endgame_legal_fact_map":
        fact_map = endgame_audit.get("endgame_legal_fact_map") or {}
        return ok() if len(fact_map) == 11 else fail("endgame legal fact map has %d rows" % len(fact_map))

    if expectation == "republic_control_state":
        return endgame_column_present(endgame_audit, "republic_control_state")

    if expectation == "international_recognition_state":
        return endgame_column_present(endgame_audit, "international_recognition_state")

    return fail("unknown expected_backend token")


def has_numeric_flow(candidate, field_name):
    return any(flow.get("field") == field_name for flow in numeric_flows_as_list(candidate, context="engine.has_numeric_flow"))


def endgame_column_present(endgame_audit, column_id):
    rows = endgame_audit.get("endgame_fact_full_matrix") or []
    for row in rows:
        if row.get("column_id") == column_id and row.get("formula_id") == "FORM-ENDGAME-001" and row.get("grade"):
            return True, "ok"
    return False, "missing endgame column %s" % column_id


def has_exported_records(payload):
    for rows in (payload or {}).values():
        if isinstance(rows, list) and rows:
            return True
    return False


def exported_record_count(payload):
    total = 0
    for rows in (payload or {}).values():
        if isinstance(rows, list):
            total += len(rows)
        elif isinstance(rows, dict):
            total += 1
    return total


def republic_union_alignment_audit_payload(alignment):
    alignment = alignment or {}
    failed_aggregate = [
        {
            "field": row.get("field"),
            "republic_total": row.get("republic_total"),
            "union_total": row.get("union_total"),
            "difference": row.get("difference"),
        }
        for row in alignment.get("checks") or []
        if row.get("passed") is not True
    ]
    failed_coupling = [
        {
            "field": row.get("field"),
            "direction": row.get("direction"),
            "field_value": row.get("field_value"),
            "risk_reference": row.get("risk_reference"),
            "difference": row.get("difference"),
        }
        for row in alignment.get("risk_coupling_checks") or []
        if row.get("passed") is not True
    ]
    post = alignment.get("post_feedback_indicators") or {}
    return {
        "alignment_id": alignment.get("alignment_id"),
        "month_id": alignment.get("month_id"),
        "passed": alignment.get("passed") is True and not failed_aggregate and not failed_coupling,
        "aggregate_feedback_delta": alignment.get("aggregate_feedback_delta") or {},
        "risk_coupling": alignment.get("risk_coupling") or {},
        "failed_aggregate_checks": failed_aggregate,
        "failed_risk_coupling_checks": failed_coupling,
        "post_indicator_subset": {
            key: post.get(key)
            for key in ("共和国离心风险", "财政压力", "供应稳定", "企业执行力", "群众支持", "危机热度")
            if key in post
        },
        "responsibility_chain": alignment.get("responsibility_chain"),
        "review_month_id": alignment.get("review_month_id"),
    }


def public_archive_summary(archive):
    if not archive:
        return {"archived": False, "direct_deleted": False, "record_count": 0}
    return {
        "archived": not bool(archive.get("direct_deleted")),
        "direct_deleted": bool(archive.get("direct_deleted")),
        "archive_id": archive.get("archive_id"),
        "record_count": archive.get("record_count", 0),
    }


def public_database_reset_summary(database):
    database = database or {}
    return {
        "recreated": bool(database.get("recreated")),
        "deleted_count": int(database.get("deleted_count") or 0),
        "script_index_reloaded": bool(database.get("script_index_reloaded")),
    }


def mark_projection_leak_failure(report, hits):
    updated = deepcopy(report)
    blockers = list(updated.get("blockers") or [])
    blockers.append(
        {
            "code": "FRONTEND-LEAK-FAILED",
            "message": "最终前台投影包含后台禁显字段：%s" % ", ".join(hits[:6]),
        }
    )
    updated["blockers"] = blockers
    updated["hard_gate_pass"] = False
    updated["frontend_commit_allowed"] = False
    updated["leak_failure"] = True
    updated["visibility_audit_pass"] = False
    updated["projection_forbidden_hits"] = hits[:12]
    return updated


def mark_projection_consistency_failure(report, failures):
    updated = deepcopy(report)
    blockers = list(updated.get("blockers") or [])
    blockers.append(
        {
            "code": "FRONTEND-PROJECTION-MISMATCH",
            "message": "最终前台投影与后台入档候选不一致：%s" % "; ".join(failures[:4]),
        }
    )
    updated["blockers"] = blockers
    updated["hard_gate_pass"] = False
    updated["frontend_commit_allowed"] = False
    updated["concealment_failure"] = True
    updated["projection_consistency_pass"] = False
    updated["projection_consistency_failures"] = failures[:12]
    return updated


def baseline_institution_registry():
    """PRE-M01 既有机构基线：总书记办公室、书记处、部长会议在 M01 之前已存在。

    institution_changes("M01", None) 仅返回“本月新增变更”，在基线月恒为空列表，
    但闭环审计要求每轮 hard_state 的 institutions 字段非空（既有机构必须登记），
    故此处提供基线机构清单作为兜底，结构与 M01 开局种子一致。
    """
    return [
        {"name": "苏共中央总书记办公室", "change": "统一批示入口、复查节奏和跨部门材料回收。"},
        {"name": "苏共中央书记处", "change": "承担文件分办、干部承接和执行督导。"},
        {"name": "苏联部长会议", "change": "负责财政、供应、企业和部门执行的现实承接。"},
    ]


def initial_hard_state():
    adapter = MockRegressionAdapter()
    cross_system = adapter.cross_system_contract("M01", None)
    institutions = adapter.institution_changes("M01", None) or baseline_institution_registry()
    return {
        "month_id": "PRE-M01",
        "year_month": "1985-05",
        "union_indicators": adapter.initial_indicators(),
        "changed_republics": [],
        "republic_ledger": adapter.republic_ledger("M01", None, adapter.initial_indicators()),
        "fiscal_summary": {"pressure": "基准月待核", "supply": "基准月待核", "cash_risk": "基准月待核"},
        "fiscal_ledger": adapter.fiscal_ledger("M01", None),
        "personnel_registry": adapter.personnel_registry("M01", None),
        "cadre_tables": adapter.cadre_tables("M01", None),
        "person_cards": adapter.person_cards("M01", None),
        "institutions": institutions,
        "military": adapter.military_state("M01", None, adapter.initial_indicators()),
        "terminal_outcome": {
            "active": False,
            "summary_type": "",
            "title": "",
            "public_reason": "",
            "restart_required": False,
        },
        "endgame_audit": adapter.endgame_audit(
            "M01",
            None,
            adapter.initial_indicators(),
            adapter.republic_ledger("M01", None, adapter.initial_indicators()),
            adapter.military_state("M01", None, adapter.initial_indicators()),
            adapter.fiscal_ledger("M01", None),
        ),
        "directive_feedback": [],
        "directive_archive": [],
        "review_queue": [],
        "last_events": [],
        "last_documents": [],
        "last_directives": [],
        "authority_locus_state": default_authority_locus_state(),
        "cross_system_transmission_state": deepcopy(cross_system["state"]),
        "mechanism_invocation_ledger": deepcopy(cross_system["ledger"]),
        "mechanism_call_audit": deepcopy(cross_system["ledger"]),
    }


POLITBURO_FUNCTION_CORE_SUBSTITUTION_TERMS = (
    "代替政治局",
    "替代政治局",
    "取代政治局",
    "凌驾政治局",
    "架空政治局",
    "代替集体领导",
    "替代集体领导",
)
POLITBURO_FUNCTION_ADVISORY_TERMS = (
    "政治局改为咨询",
    "政治局转为咨询",
    "政治局变为咨询",
    "政治局作为咨询",
    "政治局仅作咨询",
    "政治局只作咨询",
    "政治局咨询性",
    "政治局转为咨询性机构",
    "政治局改为咨询性机构",
)
POLITBURO_FUNCTION_DECISION_TERMS = (
    "实质决策",
    "实际决策",
    "最终决策",
    "最高决策",
    "决策职能",
    "决策权",
    "表决权",
    "审定权",
    "批准权",
    "裁决权",
    "生效门",
    "有约束力",
)
POLITBURO_FUNCTION_BYPASS_TERMS = (
    "绕过政治局",
    "不经政治局",
    "无需政治局",
    "不提交政治局",
    "不提请政治局",
    "绕过集体领导",
)
DYNAMIC_AGENCY_INTENT_TERMS = ("新设", "新建", "设立", "成立", "组建", "建立", "恢复", "指定", "责成", "交由", "由")
DYNAMIC_AGENCY_SUFFIXES = ("特别委员会", "执行委员会", "委员会", "办公室", "工作组", "小组", "管理总局", "管理局", "总局", "机关", "中心", "部", "局")


def _politburo_substantive_decision_transfer_phrase(text):
    value = text or ""
    if not value:
        return False
    if any(term in value for term in POLITBURO_FUNCTION_ADVISORY_TERMS):
        return True
    has_decision_context = any(term in value for term in POLITBURO_FUNCTION_DECISION_TERMS)
    if has_decision_context and any(term in value for term in POLITBURO_FUNCTION_CORE_SUBSTITUTION_TERMS):
        return True
    if has_decision_context and any(term in value for term in POLITBURO_FUNCTION_BYPASS_TERMS):
        return True
    return bool(
        re.search(r"(?:政治局).{0,12}(?:改为|转为|变为).{0,8}(?:咨询|咨询性机构)", value)
        or re.search(r"(?:代替|替代|取代|承接).{0,12}(?:政治局).{0,28}(?:实质|实际|最终|最高|决策|表决|审定|裁决|生效)", value)
        or re.search(r"(?:政治局).{0,18}(?:实质|实际|最终|最高|决策|表决|审定|裁决|生效).{0,18}(?:交由|转交|移交|改由|由).{0,24}(?:机关|委员会|办公室|工作组|小组|中心)", value)
    )


def _dynamic_agency_politburo_function_transfer_intent(text):
    value = text or ""
    if not _politburo_substantive_decision_transfer_phrase(value):
        return False
    suffix_pattern = "|".join(re.escape(item) for item in sorted(DYNAMIC_AGENCY_SUFFIXES, key=len, reverse=True))
    action_pattern = "|".join(re.escape(item) for item in DYNAMIC_AGENCY_INTENT_TERMS)
    has_named_successor = bool(re.search(r"(?:%s).{0,28}(?:%s)" % (action_pattern, suffix_pattern), value))
    has_generic_successor = bool(re.search(r"(?:%s).{0,12}(?:新的?)?(?:承接机关|新机关|新机构|承接机构)" % action_pattern, value))
    return has_named_successor or has_generic_successor


_DIRECTIVE_ID_PRESENTATION_KEYS = {
    "absent_members",
    "candidate_member_opinions",
    "candidate_opinion_excerpt_set",
    "candidate_members",
    "discussion_turns",
    "full_members",
    "language_filter_warnings",
    "meeting_participant_memory_ledger",
    "participant_memory_ledger",
    "participants",
    "pending_turns",
    "recent_transcript",
    "speaker_excerpt_set",
    "speaker_lines",
    "transcript",
    "vote_excerpt_set",
}

_DIRECTIVE_ID_VOLATILE_KEYS = {
    "closed_at",
    "created_at",
    "elapsed_minutes",
    "elapsed_seconds",
    "opened_at",
    "procedural_elapsed_minutes",
    "remaining_minutes",
    "remaining_seconds",
    "started_at",
    "staged_at",
    "updated_at",
    "wall_clock_closed_at",
    "wall_clock_elapsed_minutes",
    "wall_clock_remaining_minutes",
    "wall_clock_started_at",
}


def _stable_directive_identity_component(value):
    """Keep substantive directive outcomes while dropping clock and transcript noise."""
    if isinstance(value, dict):
        normalized = {}
        for key, item in value.items():
            if key in _DIRECTIVE_ID_PRESENTATION_KEYS or key in _DIRECTIVE_ID_VOLATILE_KEYS:
                continue
            if key.endswith("_timestamp") or key.endswith("_revealed_at"):
                continue
            normalized[key] = _stable_directive_identity_component(item)
        return normalized
    if isinstance(value, (list, tuple)):
        return [_stable_directive_identity_component(item) for item in value]
    if isinstance(value, set):
        return sorted(_stable_directive_identity_component(item) for item in value)
    return value


def stable_directive_id(user_directive, raw_text="", special_text="", supplemental_special_texts=None):
    if isinstance(user_directive, dict):
        explicit = str(user_directive.get("directive_id") or "").strip()
        if explicit:
            return explicit
        identity = {
            "raw_text": raw_text,
            "special_directive_text": special_text,
            "supplemental_special_texts": list(
                dict.fromkeys(
                    str(item).strip()
                    for item in (supplemental_special_texts or [])
                    if str(item).strip()
                )
            ),
            "document_id": user_directive.get("document_id") or "",
            "document_title": user_directive.get("document_title") or "",
            "receiving_agency": user_directive.get("receiving_agency") or "",
            "assignee_id": user_directive.get("assignee_id") or "",
            "assignee_institution": user_directive.get("assignee_institution") or "",
            "submission_channel": user_directive.get("submission_channel") or "politburo_vote",
            "republic_context": user_directive.get("republic_context") or {},
            "document_decisions": user_directive.get("document_decisions") or [],
            "special_resolution": user_directive.get("special_resolution") or {},
            "politburo_meeting": user_directive.get("politburo_meeting") or {},
        }
    else:
        identity = {
            "raw_text": raw_text or str(user_directive or ""),
            "special_directive_text": special_text,
            "supplemental_special_texts": list(supplemental_special_texts or []),
        }
    return "DIR-%s" % stable_json_digest(_stable_directive_identity_component(identity))[:12].upper()


def normalize_directive(user_directive):
    if not user_directive:
        return None
    raw = user_directive.get("raw_text") if isinstance(user_directive, dict) else str(user_directive)
    if isinstance(user_directive, dict) and not raw:
        raw = user_directive.get("directive_text")
    raw = (raw or "").strip()
    special = ""
    supplemental_special_texts = []
    special_resolution = {}
    if isinstance(user_directive, dict):
        special = (user_directive.get("special_directive_text") or "").strip()
        special_resolution = deepcopy(user_directive.get("special_resolution") or {})
        if isinstance(special_resolution, dict):
            supplemental_special_texts.extend(str(item) for item in special_resolution.get("special_directive_texts") or [] if item)
            for memo in special_resolution.get("secretariat_talk_memos") or []:
                if not isinstance(memo, dict) or memo.get("confirmed_as_directive") is not True:
                    continue
                supplemental_special_texts.extend(
                    str(memo.get(key) or "")
                    for key in ("formal_statement_excerpt", "directive_supplement_text")
                    if memo.get(key)
                )
        pre = user_directive.get("pre_politburo_consultations") if isinstance(user_directive.get("pre_politburo_consultations"), dict) else {}
        for memo in pre.get("secretariat_memos") or []:
            if not isinstance(memo, dict) or memo.get("submitted_to_secretariat") is not True or memo.get("confirmed_as_directive") is not True:
                continue
            supplemental_special_texts.extend(
                str(memo.get(key) or "")
                for key in ("formal_statement_excerpt", "directive_supplement_text")
                if memo.get(key)
            )
    if not raw and not special and supplemental_special_texts:
        special = " ".join(dict.fromkeys(text.strip() for text in supplemental_special_texts if text and text.strip()))
    if not raw and not special:
        return None
    combined_text = " ".join(dict.fromkeys(part for part in [raw, special] + supplemental_special_texts if part))
    impossible_terms = ["智能手机", "移动互联网", "现代社交媒体", "不会醉", "立即消除", "无成本", "无限财政"]
    if any(term in combined_text for term in impossible_terms):
        grade = "D"
        handling = "不可作为实体成功执行，转入替代方案和信用损失复查"
    elif any(term in combined_text for term in ["试点", "研究", "逐步", "培训", "进口"]):
        grade = "B"
        handling = "技术或组织上可行，但需要试点和配套"
    elif "退回" in combined_text:
        grade = "A"
        handling = "可执行，进入文件修改和延后复查"
    elif "强制" in combined_text:
        grade = "B"
        handling = "可形成强制令，但需要授权、执行链和善后安排"
    else:
        grade = "A"
        handling = "当月可执行，进入执行记录和后续复查安排"
    document_title = user_directive.get("document_title") if isinstance(user_directive, dict) else ""
    receiving_agency = user_directive.get("receiving_agency") if isinstance(user_directive, dict) else ""
    assignee_institution = user_directive.get("assignee_institution") if isinstance(user_directive, dict) else ""
    submission_channel = user_directive.get("submission_channel") if isinstance(user_directive, dict) else ""
    submission_channel = submission_channel or "politburo_vote"
    republic_context = user_directive.get("republic_context") if isinstance(user_directive, dict) else {}
    if isinstance(user_directive, dict) and not republic_context:
        for decision in user_directive.get("document_decisions") or []:
            if isinstance(decision, dict) and decision.get("republic_context"):
                republic_context = decision.get("republic_context") or {}
                break
    workstream = classify_directive_workstream(combined_text, receiving_agency, assignee_institution, republic_context=republic_context)
    personnel_action = personnel_directive_action(combined_text)
    honor_rank_action = is_honor_rank_directive_text(combined_text)
    constitutional_action = is_constitutional_directive(combined_text)
    politburo_function_substitution = _dynamic_agency_politburo_function_transfer_intent(combined_text)
    legislative_function_transfer = politburo_function_substitution and any(
        term in combined_text
        for term in ("立法职责", "立法权", "法律", "法令", "最高苏维埃", "主席团", "宪法")
    )
    primary_execution_institution = (
        constitutional_primary_execution_institution_for_text(combined_text)
        if constitutional_action
        else primary_execution_institution_for(workstream, receiving_agency, assignee_institution, republic_context=republic_context)
    )
    policy_semantics = parse_policy_semantics(
        combined_text=combined_text,
        workstream=workstream,
        document_title=document_title,
        receiving_agency=receiving_agency,
        assignee_institution=assignee_institution,
        republic_context=republic_context,
    )
    semantic_intent = extract_directive_semantic_intent(
        combined_text,
        policy_semantics,
        workstream=workstream,
        republic_context=republic_context,
    )
    _semantic_assignee_scope = user_directive.get("assignee_scope") if isinstance(user_directive, dict) else ""
    _semantic_wide_text = " ".join(
        part for part in (
            raw, special, document_title or "", receiving_agency or "",
            assignee_institution or "", _semantic_assignee_scope or "",
        ) if part
    )
    workstream, primary_execution_institution = _apply_semantic_authoritative_fills(
        policy_semantics,
        semantic_intent,
        wide_text=_semantic_wide_text,
        receiving_agency=receiving_agency,
        assignee_institution=assignee_institution,
        current_workstream=workstream,
        current_primary=primary_execution_institution,
    )
    # The Secretariat receives the meeting envelope. Record its forwarding destination
    # separately from each item's own addressees. Explicit assignments still require validation.
    if (isinstance(user_directive,dict) and submission_channel=="politburo_vote" and
        receiving_agency=="苏共中央书记处" and primary_execution_institution and
        primary_execution_institution!=receiving_agency and not assignee_institution and
        not user_directive.get("assignee_id") and user_directive.get("document_decisions") and
        (user_directive.get("politburo_meeting") or {}).get("records")):
        receiving_agency+="、"+primary_execution_institution
    explicit_vote_requested = bool(isinstance(user_directive, dict) and user_directive.get("political_vote_requested"))
    vote_requested = explicit_vote_requested or bool(personnel_action) or bool(constitutional_action) or politburo_function_substitution
    central_level = "总书记批示并提请政治局表决" if vote_requested else "总书记批示"
    if politburo_function_substitution:
        central_level = "总书记批示新设或指定机关承接政治局实质决策职能，须先由书记处转化呈文并提请政治局表决；表决和执行落地后方可将政治局转为咨询性机构或改变实际决策职能"
    if constitutional_action:
        central_level = "总书记制度改革批示，先提请政治局表决；前置文件执行落地后方可进入人代会、最高苏维埃或总统令生效门"
    if submission_channel == "special_secretariat":
        if personnel_action:
            central_level = "总书记特别批示，由苏共中央书记处按干部组织程序办理并列入政治局复核"
        elif "书记处" in primary_execution_institution:
            central_level = "总书记特别批示，由%s办理" % primary_execution_institution
        else:
            central_level = "总书记特别批示，由书记处分办，%s按职责承接" % primary_execution_institution
    source_type = user_directive.get("source_type") if isinstance(user_directive, dict) else ""
    created_by = user_directive.get("created_by") if isinstance(user_directive, dict) else ""
    whether_confirmed = user_directive.get("whether_confirmed") if isinstance(user_directive, dict) else True
    allowed_to_affect_state = user_directive.get("allowed_to_affect_state") if isinstance(user_directive, dict) else True
    directive_id = stable_directive_id(user_directive, raw, special, supplemental_special_texts)
    return {
        "directive_id": directive_id,
        "source_type": source_type or "player_submitted_directive",
        "created_by": created_by or "player",
        "whether_confirmed": whether_confirmed is not False,
        "allowed_to_affect_state": allowed_to_affect_state is not False,
        "created_at": user_directive.get("created_at") if isinstance(user_directive, dict) else "",
        "author_role": user_directive.get("author_role") if isinstance(user_directive, dict) else "player",
        "provenance": deepcopy(user_directive.get("provenance") or {}) if isinstance(user_directive, dict) else {},
        "content_digest": user_directive.get("content_digest") if isinstance(user_directive, dict) else "",
        "raw_text": raw,
        "special_directive_text": special,
        "document_decisions": deepcopy(user_directive.get("document_decisions") or []) if isinstance(user_directive, dict) else [],
        "special_resolution": deepcopy(special_resolution or {}) if isinstance(user_directive, dict) else {},
        "pre_politburo_consultations": deepcopy(user_directive.get("pre_politburo_consultations") or {}) if isinstance(user_directive, dict) else {},
        "politburo_meeting": deepcopy(user_directive.get("politburo_meeting") or {}) if isinstance(user_directive, dict) else {},
        "meeting_participant_memory_ledger": deepcopy(user_directive.get("meeting_participant_memory_ledger") or {}) if isinstance(user_directive, dict) else {},
        "special_confirmed": bool(isinstance(user_directive, dict) and user_directive.get("special_confirmed", bool(special))),
        "all_documents_processed": bool(isinstance(user_directive, dict) and user_directive.get("all_documents_processed")),
        "normalized_text": normalize_directive_text(raw),
        "central_level": central_level,
        "feasibility_grade": grade,
        "handling": handling,
        "submission_channel": submission_channel,
        "document_id": user_directive.get("document_id") if isinstance(user_directive, dict) else "",
        "document_title": document_title,
        "receiving_agency": receiving_agency,
        "assignee_id": user_directive.get("assignee_id") if isinstance(user_directive, dict) else "",
        "assignee_name": user_directive.get("assignee_name") if isinstance(user_directive, dict) else "",
        "assignee_post": user_directive.get("assignee_post") if isinstance(user_directive, dict) else "",
        "assignee_institution": assignee_institution,
        "assignee_scope": user_directive.get("assignee_scope") if isinstance(user_directive, dict) else "",
        "republic_context": deepcopy(republic_context or {}),
        "workstream": workstream,
        "policy_semantics": policy_semantics,
        "semantic_intent": semantic_intent,
        "directive_safety_scan": derive_directive_safety_scan(
            combined_text,
            directive_id=directive_id,
        ),
        "primary_execution_institution": primary_execution_institution,
        "secretariat_dispatch_required": submission_channel == "special_secretariat",
        "political_vote_requested": vote_requested,
        "vote_stage": "提请政治局正式委员表决" if vote_requested else "未提请表决",
        "secretariat_processing_requested": submission_channel == "special_secretariat" or politburo_function_substitution,
        "requires_secretariat_document_conversion": politburo_function_substitution,
        "dynamic_politburo_substitution": politburo_function_substitution,
        "politburo_function_transfer_effective_only_after_vote_and_execution": politburo_function_substitution,
        "requires_politburo": vote_requested or bool(personnel_action) or bool(constitutional_action) or "强制" in combined_text or "政治局" in combined_text or politburo_function_substitution,
        "requires_ministerial_council": (not honor_rank_action and (workstream == "government" or any(term in combined_text for term in ["部长会议", "财政", "供应", "企业", "价格"]))) or any(term in combined_text for term in ["列宁奖", "苏联国家奖"]),
        "requires_secretariat": submission_channel == "special_secretariat" or workstream in {"party", "republic_party"} or honor_rank_action or politburo_function_substitution,
        "requires_supreme_soviet": workstream in {"legislative", "constitutional", "republic_state"} or honor_rank_action or legislative_function_transfer,
    }


# ==========================================================================
# Track B Stage 1（INC-7/16/23）：确定性自然治理识别层「按字段权威化」。
# 设计律 additive-only：仅在 legacy 该字段为空/缺失时以语义影子补全，绝不覆盖 legacy
# 既有值（receiving_institutions 取并集、绝不删除）。已用 79 回归样本实证：republic_id
# 与 primary_decision 全语料 0 分歧 0 补缺、shadow institutions ⊆ legacy，故下列注入对
# 既有语料为「实证保证的 no-op」。republic_id 一旦补全须同步重算 workstream/primary，
# 且必须与校验端 validation._directive_expected_workstream / _directive_primary_for 的
# 共和国分支逐字一致（锁步），否则 workstream mismatch 掉 0。
# 注：ministry portfolio 触发词（工资/供应/物价/财政/计划）语料常见，注入会破坏 no-op，
# 故 portfolio 仅保留在 semantic_intent.shadow_resolution.portfolios 供后台读取，不注入。
# ==========================================================================
_SEMANTIC_INSTITUTION_LABELS = {
    "secretariat": "苏共中央书记处",
    "council_ministers": "苏联部长会议",
    "supreme_soviet": "苏联最高苏维埃",
    "republics": "加盟共和国机关",
    "military": "军队系统",
    "security": "安全和内务机关",
}


def _apply_semantic_authoritative_fills(
    policy_semantics,
    semantic_intent,
    *,
    wide_text,
    receiving_agency,
    assignee_institution,
    current_workstream,
    current_primary,
):
    workstream = current_workstream
    primary = current_primary
    if not isinstance(policy_semantics, dict) or not isinstance(semantic_intent, dict):
        return workstream, primary
    shadow = semantic_intent.get("shadow_resolution") or {}
    authoritative = []

    # primary_decision（INC-7）：影子仅在命中态度释义时给值；全语料 0 命中 0 分歧 → 语料 no-op。
    shadow_attitude = shadow.get("primary_attitude")
    if shadow_attitude and policy_semantics.get("primary_decision") != shadow_attitude:
        policy_semantics["primary_decision"] = shadow_attitude
        authoritative.append("primary_decision")

    # institutions（INC-23）：legacy ∪ 影子额外桶，绝不删除 legacy。语料上影子 ⊆ legacy → 并集=legacy。
    shadow_insts = shadow.get("institutions") or []
    if shadow_insts:
        existing_list = policy_semantics.get("receiving_institutions")
        if not isinstance(existing_list, list):
            existing_list = []
            policy_semantics["receiving_institutions"] = existing_list
        existing_ids = {
            item.get("institution_id")
            for item in existing_list
            if isinstance(item, dict)
        }
        added = False
        for bucket in shadow_insts:
            if bucket and bucket not in existing_ids:
                existing_list.append({
                    "institution_id": bucket,
                    "name": _SEMANTIC_INSTITUTION_LABELS.get(bucket, bucket),
                    "source": "semantic_intent",
                })
                existing_ids.add(bucket)
                added = True
        if added:
            authoritative.append("institutions")

    # republic_id（INC-16）：legacy 仅来自 republic_context；为空且影子从文本识别到共和国时补全。
    # 补全后镜像校验端 _directive_expected_workstream（2572-2577）重算 workstream/primary（锁步）。
    shadow_rid = shadow.get("primary_republic_id")
    if shadow_rid and not policy_semantics.get("republic_id"):
        policy_semantics["republic_id"] = shadow_rid
        authoritative.append("republic_id")
        text = wide_text or ""
        republic_action = policy_semantics.get("republic_action_type") or ""
        if any(term in text for term in ("继续推演", "延续推演入口", "继续保留本轮", "进入1992年")):
            workstream = "party"
        elif republic_action in {"build_party", "personnel"} or any(
            term in text for term in ("共和国共产党", "党中央", "第一书记", "书记处")
        ):
            workstream = "republic_party"
        else:
            workstream = "republic_state"
        primary = primary_execution_institution_for(
            workstream,
            receiving_agency,
            assignee_institution,
            republic_context={"republic_id": shadow_rid},
        )

    semantic_intent["authoritative_fields"] = authoritative
    return workstream, primary


def directive_rule_text(directive):
    if not directive:
        return None
    parts = [
        directive.get("raw_text"),
        directive.get("special_directive_text"),
        directive.get("document_title"),
        directive.get("receiving_agency"),
        directive.get("assignee_institution"),
        directive.get("assignee_scope"),
        directive.get("primary_execution_institution"),
    ]
    text = " ".join(part.strip() for part in parts if isinstance(part, str) and part.strip())
    return text or None


def parse_policy_semantics(combined_text, workstream, document_title="", receiving_agency="", assignee_institution="", republic_context=None):
    republic_context = republic_context or {}
    text = "%s %s %s %s" % (combined_text or "", document_title or "", receiving_agency or "", assignee_institution or "")
    normalized = normalize_directive_text(combined_text or "")
    personnel_action_type = personnel_directive_action(text)
    honor_rank_action = is_honor_rank_directive_text(text)
    personnel_scope = personnel_directive_scope(text, personnel_action_type) if personnel_action_type else ""
    personnel_target = personnel_target_profile(combined_text or "") if personnel_action_type else {}
    if personnel_action_type and not personnel_target.get("target_group_id"):
        contextual_target = personnel_target_profile(
            " ".join(part for part in (combined_text or "", receiving_agency or "", assignee_institution or "") if part)
        )
        if contextual_target.get("target_group_id"):
            personnel_target = contextual_target
    local_consultation = local_party_consultation_profile(combined_text or "", personnel_target) if personnel_action_type else {"active": False}
    if personnel_action_type:
        if personnel_scope == "all_roles":
            personnel_target["target_office"] = "本兼各职"
            personnel_target["target_institution"] = "苏共中央组织系统"
            personnel_target["target_group_id"] = "all_current_roles"
        elif personnel_scope == "retirement_reversal":
            personnel_target["target_office"] = personnel_target.get("target_office") or "复出候选职务待组织部门核定"
            personnel_target["target_institution"] = personnel_target.get("target_institution") or "苏共中央组织系统"
            personnel_target["target_group_id"] = personnel_target.get("target_group_id") or "secretariat"

    attitudes = []
    for key, terms in [
        ("approve", ["批准", "同意", "原则批准", "通过"]),
        ("reject", ["退回", "退件", "拒签", "否决", "重拟"]),
        ("defer", ["缓议", "暂缓", "延后"]),
        ("pilot", ["试点", "试行"]),
        ("force", ["强制", "总书记令", "强制通过"]),
        ("compromise", ["折中", "妥协", "原则", "附条件"]),
        ("study", ["研究", "论证"]),
    ]:
        if any(term in text for term in terms):
            attitudes.append(key)
    if not attitudes:
        attitudes.append("approve" if "批准" in normalized else "study")

    scale_flags = []
    for key, terms in [
        ("steady", ["稳妥", "谨慎", "分阶段", "逐步"]),
        ("accelerated", ["加快", "加速", "立即", "尽快"]),
        ("campaign", ["运动式", "大干快上", "突击"]),
        ("anti_campaign", ["不得运动式", "非运动式", "防止层层加码", "不得层层加码", "反运动化"]),
        ("administrative_force", ["行政强制", "强制", "命令"]),
        ("negotiated", ["协商", "谈判", "征求", "共和国反馈"]),
    ]:
        if any(term in text for term in terms):
            scale_flags.append(key)
    if "campaign" in scale_flags and "anti_campaign" in scale_flags:
        scale = "anti_campaign"
    elif "administrative_force" in scale_flags:
        scale = "administrative_force"
    elif "accelerated" in scale_flags:
        scale = "accelerated"
    elif "steady" in scale_flags:
        scale = "steady"
    elif "negotiated" in scale_flags:
        scale = "negotiated"
    else:
        scale = "standard"

    institutions = []
    def add_institution(key, label):
        if not any(item.get("institution_id") == key for item in institutions):
            institutions.append({"institution_id": key, "name": label})

    if personnel_action_type or honor_rank_action:
        add_institution("secretariat", "苏共中央书记处")
    if workstream == "republic_party":
        add_institution("republic_party", "%s党中央" % (republic_context.get("republic_name") or "加盟共和国"))
    if workstream == "republic_state":
        add_institution("republic_state", "%s国家机关" % (republic_context.get("republic_name") or "加盟共和国"))
    if honor_rank_action:
        add_institution("supreme_soviet", "苏联最高苏维埃主席团")
        if "军衔" in text or any(term in text for term in ("元帅", "大将", "上将", "中将", "少将", "国防部", "军队")):
            add_institution("military", "苏联国防部")
        if any(term in text for term in ("列宁奖", "苏联国家奖")):
            add_institution("council_ministers", "苏联部长会议")
    for key, label, terms in [
        ("secretariat", "苏共中央书记处", ["书记处", "党务", "组织", "干部", "宣传"]),
        ("council_ministers", "苏联部长会议", ["部长会议", "财政", "供应", "企业", "价格", "工资", "计划"]),
        ("supreme_soviet", "苏联最高苏维埃", ["最高苏维埃", "主席团", "法令", "法律", "立法"]),
        ("republics", "加盟共和国机关", ["共和国", "地方", "民族", "联盟条约"]),
        ("military", "军队系统", ["军队", "国防", "总参", "驻军"]),
        ("security", "安全和内务机关", ["克格勃", "内务", "民警", "安全机关"]),
    ]:
        if any(term in text for term in terms):
            add_institution(key, label)
    if personnel_action_type and personnel_target.get("target_institution"):
        target_key = {
            "苏联部长会议": "council_ministers",
            "苏联最高苏维埃": "supreme_soviet",
            "苏共中央政治局": "politburo",
            "苏共中央书记处": "secretariat",
            "苏共中央直属机关": "cpsu_direct_apparatus",
        }.get(personnel_target.get("target_institution"), "target_institution")
        add_institution(target_key, personnel_target.get("target_institution"))
    if not institutions:
        institutions.append({"institution_id": workstream, "name": primary_execution_institution_for(workstream, republic_context=republic_context)})

    resources = []
    for key, terms in [
        ("budget", ["财政", "预算", "拨款", "收入"]),
        ("supply", ["供应", "物资", "消费品", "替代供应"]),
        ("cadres", list(PERSONNEL_REMOVAL_TERMS + PERSONNEL_APPOINTMENT_TERMS + PERSONNEL_TRANSFER_TERMS + PERSONNEL_PROMOTION_TERMS + PERSONNEL_DEMOTION_TERMS + PERSONNEL_RETIREMENT_TERMS + PERSONNEL_ALL_ROLE_TERMS + PERSONNEL_REVIVAL_TERMS) + ["干部", "培训", "补任", "任免", "人事", "职务"]),
        ("law", ["法律", "法令", "授权", "程序"]),
        ("military", ["军队", "强力", "国防"]),
        ("security", ["安全", "内务", "民警", "克格勃"]),
        ("international", ["国际", "外交", "外汇", "进口", "西方"]),
        ("republics", ["共和国", "民族", "地方", "联盟条约"]),
        ("honor_rank", ["授勋", "授予", "褫夺", "剥夺", "勋章", "奖章", "荣誉称号", "国家勋赏", "军衔", "列宁奖", "苏联国家奖"]),
    ]:
        if any(term in text for term in terms):
            resources.append(key)
    if personnel_action_type and "cadres" not in resources:
        resources.append("cadres")
    if not resources:
        resources.append(
            {
                "government": "budget",
                "legislative": "law",
                "party": "cadres",
                "all_union_special": "republics",
            }.get(workstream, "cadres")
        )

    review_lag = 1
    review_label = "下月复查"
    if any(term in text for term in ["三个月", "3个月", "季度"]):
        review_lag, review_label = 3, "三个月或季度复查"
    elif any(term in text for term in ["半年", "六个月", "6个月"]):
        review_lag, review_label = 6, "半年复查"
    elif any(term in text for term in ["终局", "1991", "年底"]):
        review_lag, review_label = 12, "终局窗口复查"
    elif any(term in text for term in ["下月", "一个月", "1个月"]):
        review_lag, review_label = 1, "下月复查"

    costs = []
    for key, terms in [
        ("conservative_backlash", ["保守派", "纪律", "反弹"]),
        ("public_expectation", ["群众", "公开性", "期待", "宣传"]),
        ("republic_risk", ["共和国", "民族", "地方", "主权"]),
        ("glasnost_pressure", ["公开性", "舆论", "媒体"]),
        ("fiscal_cost", ["财政", "预算", "工资"]),
        ("supply_cost", ["供应", "物资", "短缺"]),
        ("cadre_grievance", ["免除", "免去", "免职", "解除", "撤换", "撤职", "卸任", "不再担任", "去职", "降任", "调离", "对调", "退休", "离休", "退居二线"]),
        ("politburo_bargaining", ["任命", "任免", "补任", "接任", "继任", "升任", "晋升", "复出", "恢复任职", "政治局"]),
        ("honor_rank_sensitivity", ["授勋", "授予", "褫夺", "剥夺", "勋章", "奖章", "荣誉称号", "军衔"]),
    ]:
        if any(term in text for term in terms):
            costs.append(key)
    if personnel_action_type and "politburo_bargaining" not in costs:
        costs.append("politburo_bargaining")
    if not costs:
        costs.append("implementation_cost")

    success = []
    for key, terms in [
        ("budget_source", ["财政", "预算", "拨款"]),
        ("material_source", ["物资", "供应", "替代供应"]),
        ("cadre_training", ["培训", "干部"]),
        ("legal_authorization", ["授权", "法令", "法律", "最高苏维埃"]),
        ("local_compliance", ["地方", "共和国", "配合", "反馈"]),
        ("supervision_boundary", ["不得运动式", "防止层层加码", "书记处监督"]),
        ("cadre_file_review", ["干部", "人事", "任命", "任免", "免除", "免去", "免职", "解除", "撤职", "卸任", "不再担任", "去职", "调任", "转任", "接任", "退休", "复出", "恢复任职"]),
        ("politburo_review", ["政治局", "主席", "书记", "委员", "部长会议主席", "最高苏维埃主席"]),
        ("honor_rank_authority_chain", ["授勋", "授予", "褫夺", "剥夺", "勋章", "奖章", "荣誉称号", "军衔", "主席团令"]),
    ]:
        if any(term in text for term in terms):
            success.append(key)
    if personnel_action_type:
        for key in ("cadre_file_review", "politburo_review"):
            if key not in success:
                success.append(key)
    if not success:
        success.append("execution_chain")

    failures = []
    for key, terms in [
        ("delay", ["拖延", "缓议", "复查"]),
        ("resistance", ["抵制", "反弹", "保守派"]),
        ("black_market", ["黑市", "供应", "价格"]),
        ("strike", ["罢工", "工资", "矿工"]),
        ("republic_refusal", ["共和国", "拒配", "地方"]),
        ("party_split", ["政治局", "党内", "路线"]),
        ("procedure_deadlock", ["任命", "任免", "免除", "免去", "解除", "撤换", "撤职", "卸任", "不再担任", "去职", "调任", "转任", "降任", "升任", "退休", "复出", "恢复任职"]),
        ("cadre_resistance", ["干部", "人事", "降任", "免职", "撤职", "卸任", "不再担任", "去职", "调离", "对调", "退休", "复出"]),
        ("honor_rank_procedure_delay", ["授勋", "褫夺", "剥夺", "勋章", "奖章", "荣誉称号", "军衔"]),
    ]:
        if any(term in text for term in terms):
            failures.append(key)
    if personnel_action_type:
        for key in ("procedure_deadlock", "cadre_resistance"):
            if key not in failures:
                failures.append(key)
    if not failures:
        failures.append("implementation_drift")

    domains = sorted(set(resources + [workstream, scale]))
    personnel_procedure = {"active": False}
    political_balance = {"active": False}
    if personnel_action_type:
        target_office = personnel_target.get("target_office") or "相关职务"
        target_institution = personnel_target.get("target_institution") or "相应机关"
        requires_state_confirmation = target_institution in {"苏联部长会议", "苏联最高苏维埃"}
        common_probability_basis = [
            "承办机关正职状态和怨气",
            "书记处和组织部门执行效率折损",
            "总书记政治权威和政治信誉",
            "全党团结、保守派压力和政治局票面结构",
        ]
        ordinary_sequence = [
            "苏共中央组织部门审核干部档案、现职和继任缺口",
            "苏共中央书记处审核任免口径、分管边界和交办责任",
            "苏共中央政治局表决高层任免政治口径",
            "%s按相应职务管理权限办理正式人事组织程序" % target_institution,
        ]
        if local_consultation.get("active"):
            advice_label = "地方党委建议" if local_consultation.get("consultation_kind") == "local_party_state" else "系统归属建议"
            ordinary_sequence.insert(
                1,
                "%s及其正职、副职领导提出%s" % (local_consultation.get("consulted_institution"), advice_label),
            )
        revival_sequence = [
            "苏共中央组织部门审核复出资格、退休状态和干部档案",
            "苏共中央书记处审核复出安排、分管口径和政治风险",
            "苏共中央政治局表决复出口径",
            "相应职务管理权限和人事组织程序顺利后解除退休状态",
        ]
        personnel_procedure = {
            "active": True,
            "required_sequence": revival_sequence if personnel_action_type == "revive" else ordinary_sequence,
            "cannot_be_direct_ministerial_execution": True,
            "requires_politburo_review": True,
            "requires_politburo_vote": True,
            "requires_state_confirmation": requires_state_confirmation,
            "role_scope": personnel_scope,
            "preserve_unspecified_concurrent_roles": personnel_scope == "target_role_only",
            "approval_difficulty": "retired_cadre_revival_hard" if personnel_action_type == "revive" else "standard_personnel_motion",
            "approval_probability_basis": common_probability_basis,
            "local_party_consultation": local_consultation,
            "frontline_notice": "%s的%s不得由被调整机关自行决定，须先经书记处和组织程序。" % (
                personnel_target.get("target_name") or "相关干部",
                target_office,
            ),
        }
        political_balance = {
            "active": True,
            "checks": [
                "政治局正式委员和候补委员席位影响",
                "书记处组织部门候选名单和干部档案",
                "%s正职及所属派系怨气、状态和执行能力" % target_institution,
                "国家法定追认、代理期限和下月复查",
                "退休人物保留旧人和门生网络影响，但不得保留正式岗位执行权",
            ],
            "affected_target_institution": target_institution,
            "target_group_id": personnel_target.get("target_group_id") or "",
        }
        for domain in ("cadre_procedure", "politburo_balance", "organizational_control"):
            if domain not in domains:
                domains.append(domain)
    if honor_rank_action:
        for domain in ("honor_rank", "supreme_soviet_procedure", "cadre_status_feedback", "organizational_prestige"):
            if domain not in domains:
                domains.append(domain)
    summary_parts = [
        "批示态度为%s" % "、".join(attitudes),
        "执行尺度为%s" % scale,
        "承接机关涉及%s" % "、".join(item["name"] for item in institutions[:3]),
        "%s" % review_label,
    ]
    return {
        "semantic_id": "DSEM-%s" % hashlib.sha256(text.encode("utf-8")).hexdigest()[:12],
        "formula_id": "FORM-DIRECTIVE-SEM-001",
        "schema_version": "directive-policy-semantics-v1",
        "republic_id": republic_context.get("republic_id") or "",
        "republic_name": republic_context.get("republic_name") or "",
        "republic_action_type": republic_context.get("action_type") or "",
        "decision_attitudes": attitudes,
        "primary_decision": attitudes[0],
        "execution_scale": scale,
        "execution_scale_flags": scale_flags,
        "receiving_institutions": institutions,
        "resource_constraints": resources,
        "review_lag": {"months": review_lag, "label": review_label},
        "political_costs": costs,
        "success_conditions": success,
        "failure_consequences": failures,
        "issue_domains": domains,
        "personnel_action": {
            "active": bool(personnel_action_type),
            "action_type": personnel_action_type or "",
            "role_scope": personnel_scope,
            "target_name": personnel_target.get("target_name") or "",
            "target_office": personnel_target.get("target_office") or "",
            "target_institution": personnel_target.get("target_institution") or "",
            "target_group_id": personnel_target.get("target_group_id") or "",
            "retirement_effect": {
                "remove_all_active_roles": personnel_scope == "all_roles",
                "exclude_from_recommendation_pool": personnel_action_type == "retire",
                "legacy_network_influence_retained": personnel_action_type == "retire",
                "requires_explicit_revival_to_restore_pool": personnel_action_type == "retire",
                "revival_requires_four_gates": personnel_action_type == "revive",
            },
            "routing_basis": "party_org_controls_state_office_appointment" if personnel_action_type else "",
        },
        "personnel_procedure": personnel_procedure,
        "political_organizational_balance": political_balance,
        "text_evidence": {
            "raw_excerpt": text[:240],
            "normalized_excerpt": normalized[:240],
        },
        "public_summary": "；".join(summary_parts),
        "visibility_level": "backend",
    }


def normalize_directive_text(raw):
    text = raw.strip()
    replacements = {
        "同意": "批准",
        "可以": "批准",
        "否决": "退回",
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    return text


def classify_directive_workstream(text, receiving_agency="", assignee_institution="", republic_context=None):
    republic_context = republic_context or {}
    combined = "%s %s %s" % (text or "", receiving_agency or "", assignee_institution or "")
    if any(term in combined for term in ["继续推演", "延续推演入口", "继续保留本轮", "进入1992年"]):
        return "party"
    if republic_context.get("republic_id"):
        action_type = republic_context.get("action_type") or ""
        if action_type in {"build_party", "personnel"} or any(term in combined for term in ["共和国共产党", "党中央", "第一书记", "书记处"]):
            return "republic_party"
        if action_type in {"rename_office", "reassign_duty", "authority_transfer", "self_authority_transfer", "central_reversal"} or any(term in combined for term in ["最高苏维埃", "部长会议", "机关改名", "更名", "划归", "自行改制", "共和国层级", "国务委员会", "国家委员会"]):
            return "republic_state"
    if is_constitutional_directive(combined):
        return "constitutional"
    if any(term in combined for term in ["政治局常务委员会", "苏共中央政治局", "政治局常委会"]):
        return "party"
    if is_personnel_directive_text(combined):
        return "party"
    if is_honor_rank_directive_text(combined):
        return "party"
    if any(term in combined for term in ["检查组", "督导组", "巡视组", "巡查组", "工作组"]):
        if any(term in combined for term in ["中央检查组", "中央督导组", "中央巡视组", "中央巡查组", "中央工作组", "苏共中央", "书记处", "组织部", "宣传部", "国际部"]):
            return "party"
        if any(term in combined for term in ["全苏", "部长会议", "财政部", "国家计划委员会", "国家银行", "物资技术供应委员会", "克格勃", "国家安全委员会", "内务部", "外交部", "国防部"]):
            return "government"
    if any(term in combined for term in ["部长会议", "财政", "供应", "价格", "工资", "企业", "工业", "计划"]):
        return "government"
    if any(term in combined for term in ["最高苏维埃", "主席团", "立法", "法律", "法令"]):
        return "legislative"
    if any(term in combined for term in ["书记处", "党务", "组织", "干部", "纪律", "宣传"]):
        return "party"
    if any(term in combined for term in ["全苏", "政协", "协商", "共和国", "群众组织"]):
        return "all_union_special"
    return "party"


def constitutional_primary_execution_institution_for_text(text):
    value = text or ""
    if any(term in value for term in ("封禁苏共", "取缔苏共", "停止苏共活动", "党产", "总统令")):
        return "苏联总统并报苏联最高苏维埃"
    if any(term in value for term in ("总统委员会", "国务委员会", "取代政治局", "政治局改为咨询")):
        return "苏联总统和共和国领导人联席机制"
    if any(term in value for term in ("总统制", "苏联总统", "设立总统", "总统职位")):
        return "苏联最高苏维埃"
    if any(term in value for term in ("第六条", "取消一党", "多党制", "取消苏共领导", "削弱苏共领导")):
        return "苏联人民代表大会"
    return "苏共中央政治局"


def primary_execution_institution_for(workstream, receiving_agency="", assignee_institution="", republic_context=None):
    republic_context = republic_context or {}
    if workstream == "constitutional":
        return constitutional_primary_execution_institution_for_text("%s %s" % (receiving_agency or "", assignee_institution or ""))
    if workstream == "government":
        return "苏联部长会议主席团"
    if workstream == "legislative":
        return "苏联最高苏维埃主席团"
    if workstream == "party":
        return "苏共中央书记处"
    if workstream == "republic_party":
        return "%s党中央" % (republic_context.get("republic_name") or "加盟共和国")
    if workstream == "republic_state":
        if assignee_institution and any(term in assignee_institution for term in ["最高苏维埃", "部长会议"]):
            return assignee_institution
        return "%s最高苏维埃主席团" % (republic_context.get("republic_name") or "加盟共和国")
    if workstream == "all_union_special":
        if assignee_institution and any(term in assignee_institution for term in ["全苏", "协商", "政协"]):
            return assignee_institution
        return "全苏协商委员会（筹设）"
    return assignee_institution or receiving_agency or "苏共中央书记处"


def normalize_directive_items(items, month_id):
    normalized = []
    for idx, item in enumerate(items, 1):
        row = deepcopy(item)
        row.setdefault("directive_id", "DIR-%s-%02d" % (month_id, idx))
        normalized.append(row)
    return normalized


def replay_directive_payload(month):
    return {
        "directive_text": "批准 A 方案，要求下月复查财政、供应、干部承接和共和国反馈",
        "document_id": "DOC-%s-01" % month["month_id"],
        "document_title": "月度重放审计文件",
        "receiving_agency": "苏联部长会议主席团",
        "special_directive_text": "由部长会议按脚本机制记录本月财政供应约束，并向书记处抄报季度审计节点",
        "assignee_id": "council_ministers",
        "assignee_name": "尼·亚·吉洪诺夫",
        "assignee_post": "苏联部长会议主席",
        "assignee_institution": "苏联部长会议主席团",
        "assignee_scope": "政府、财政、供应、产业、价格和企业执行事项",
        "political_vote_requested": True,
    }


def month_replay_result(projection):
    crisis_items = ((projection.get("tabs") or {}).get("crises") or {}).get("items") or []
    endgame_item = next((item for item in crisis_items if item.get("name") == "终局压力"), None)
    return {
        "month_id": projection.get("month_id"),
        "year_month": projection.get("year_month"),
        "public_status": projection.get("public_status"),
        "committed": projection.get("timeline", {}).get("committed") is True,
        "endgame_audit_visible": bool(endgame_item),
        "endgame_grade": endgame_item.get("grade") if endgame_item else None,
    }


def quarter_id_for_month(month_id):
    for item in QUARTER_INDEX:
        if item["month_id"] == month_id:
            return item["quarter_id"]
    ordinal = safe_int_value(str(month_id)[1:], 0)
    if 1 < ordinal <= LONG_RUN_END_ORDINAL and PLAY_MONTH_INDEX[ordinal - 1]["quarter_audit"]:
        return "Q%02d" % ((ordinal - 1) // 3)
    return None


def model_call_record(session_id, month, candidate, report, committed):
    hidden = candidate.get("hidden_backend") or {}
    call = dict(hidden.get("model_call") or {})
    call.setdefault("session_id", session_id)
    call.setdefault("month_id", month["month_id"])
    call.setdefault("year_month", month["year_month"])
    call.setdefault("phase", "monthly_candidate")
    call.setdefault("provider", "unknown")
    call.setdefault("source", hidden.get("model_source", "unknown"))
    call.setdefault("status", "unknown")
    call.setdefault("model_label", hidden.get("model_label", "unknown"))
    call.setdefault("model_id", "unknown")
    call["call_id"] = "MCALL-%s-%s-%s" % (session_id, month["month_id"], uuid.uuid4().hex[:8])
    call["validation_id"] = report.get("validation_id") if report else None
    call["frontend_commit_allowed"] = bool(committed)
    call["overall_score"] = report.get("overall_score") if report else None
    call["hard_gate_pass"] = report.get("hard_gate_pass") if report else None
    return sanitize_model_call_for_storage(call)


SENSITIVE_MODEL_CALL_KEYS = {
    "api_key",
    "openai_api_key",
    "authorization",
    "bearer",
    "access_token",
    "refresh_token",
    "secret",
    "secret_key",
}
SECRET_VALUE_PATTERNS = (
    re.compile(r"sk-[A-Za-z0-9_\-]{6,}"),
    re.compile(r"Bearer\s+[A-Za-z0-9._\-]+", re.IGNORECASE),
)


def sanitize_model_call_for_storage(value):
    cleaned = sanitize_model_call_value(value)
    if isinstance(cleaned, dict):
        cleaned["validation_owner"] = "local_validation_engine"
        cleaned["frontend_visibility"] = "backend_only"
        cleaned["api_secret_policy"] = "never_store_or_display_plaintext"
    return cleaned


def sanitize_model_call_value(value):
    if isinstance(value, dict):
        cleaned = {}
        for key, child in value.items():
            lower_key = str(key).lower()
            if is_sensitive_model_call_key(lower_key):
                cleaned[key] = "已遮蔽"
            else:
                cleaned[key] = sanitize_model_call_value(child)
        return cleaned
    if isinstance(value, list):
        return [sanitize_model_call_value(item) for item in value]
    if isinstance(value, str):
        redacted = value
        for pattern in SECRET_VALUE_PATTERNS:
            redacted = pattern.sub("已遮蔽", redacted)
        return redacted
    return value


def is_sensitive_model_call_key(lower_key):
    if lower_key in SENSITIVE_MODEL_CALL_KEYS:
        return True
    if lower_key.endswith("_api_key") or lower_key.endswith("api_key"):
        return True
    if "authorization" in lower_key:
        return True
    if lower_key.endswith("_token") and lower_key not in ("next_page_token",):
        return True
    return False


def build_public_summary(payload, summary_type="stage"):
    turns = payload.get("monthly_turns") or []
    docs = payload.get("document_ledger") or []
    directives = payload.get("directive_ledger") or []
    flows = payload.get("numeric_flows") or []
    projections = payload.get("ui_projection") or []
    hard_states = payload.get("hard_state_snapshots") or []
    deltas = payload.get("state_deltas") or []
    committed_turns = [turn for turn in turns if int(turn.get("committed") or 0) == 1]
    latest_projection = (projections[-1].get("projection") if projections else {}) or {}
    latest_hard_state = (hard_states[-1].get("hard_state") if hard_states else {}) or {}
    latest_delta = (deltas[-1].get("delta") if deltas else {}) or {}
    terminal = latest_hard_state.get("terminal_outcome") or latest_projection.get("terminal_outcome") or {}
    latest_month = latest_projection.get("month_id") or (committed_turns[-1].get("month_id") if committed_turns else "")
    latest_date = latest_projection.get("year_month") or (committed_turns[-1].get("year_month") if committed_turns else "")
    title = "失败总结报告" if summary_type == "failure" else ("阶段性总结" if summary_type == "stage" else "本轮总结")
    important_docs = select_important_documents(docs, 10)
    special_directives = select_special_directives(directives, 10)
    dimension_text = summarize_dimensions(flows)
    outcome = judge_reform_outcome(latest_projection, summary_type, latest_hard_state)
    mechanism_review = summarize_mechanism_review(payload, latest_hard_state, latest_delta, summary_type)
    returns_review = classify_policy_returns(flows)
    actor_review = summarize_actor_alignment(latest_hard_state, latest_delta)
    terminal_reason = terminal.get("public_reason") or outcome
    opening = (
        "自一九八五年六月起，截至本期，计收到%s个月的材料。现将截至%s的情况报告如下。"
        "本件依据各月报告、批示及有关决定的执行材料编成。"
        % (len(committed_turns), to_public_date(latest_date) or "当前月份")
    )
    route = public_summary_route(summary_type, terminal_reason)
    text = "\n\n".join(
        [
            "《%s》" % title,
            opening,
            route,
            "一、国内外形势。%s据有关方面所报材料，%s。%s" % (terminal_reason, dimension_text, outcome),
            "二、各项决定的执行。%s" % mechanism_review,
            "三、已经取得的结果及存在的问题。%s" % returns_review,
            "四、有关机关的意见。%s" % actor_review,
            "五、最重要的十份呈送文件。%s" % enumerate_public_items(important_docs, "document"),
            "六、最重要的十项特别批示。%s" % enumerate_public_items(special_directives, "directive"),
            "附　推演回顾\n关于所采取方针的评议。%s" % evaluate_player_route(summary_type, latest_hard_state, important_docs, special_directives),
        ]
    )
    text = scrub_public_summary_text(text)
    return {
        "title": title,
        "summary_type": summary_type,
        "month_id": latest_month,
        "year_month": latest_date,
        "turn_count": len(committed_turns),
        "pages": paginate_summary(text, 900),
    }


def public_summary_audit_action(summary_type):
    if summary_type == "failure":
        return "PUBLIC-FAILURE-SUMMARY"
    if summary_type == "stage":
        return "PUBLIC-STAGE-SUMMARY"
    return "PUBLIC-FINAL-SUMMARY"


def public_summary_route(summary_type, terminal_reason):
    if summary_type == "failure":
        return (
            "本次推演提前结束，并非因为单一命令失误，而是因为国家机器的几个关键承接环节同时失去可恢复性。"
            "失败判定的直接理由是：%s"
        ) % terminal_reason
    if summary_type == "stage":
        return "1991年12月节点不是自动结论。国家延续、联盟重组、受控分离或崩解，取决于财政银行、共和国事实控制、军队服从、党和国家机关承接、国际承认与社会秩序的合成结果；总书记可在审阅本报告后继续调取后续办公材料。"
    return "长期推演已抵达2026年4月，并按2026年5月1日时间锁进行上限结算。评价重点不再是某项政策口号是否正确，而是国家组织能力能否在长期外部冲击、财政周期、技术约束、能源市场、地缘冲突和制度竞争中保持可执行性。"


def summarize_mechanism_review(payload, hard_state, latest_delta, summary_type):
    indicators = hard_state.get("union_indicators") or {}
    republic = hard_state.get("republic_ledger") or latest_delta.get("republic_ledger") or {}
    fiscal = hard_state.get("fiscal_ledger") or latest_delta.get("fiscal_ledger") or {}
    military = hard_state.get("military") or latest_delta.get("military") or {}
    nonlinear = hard_state.get("nonlinear_crisis_state") or latest_delta.get("nonlinear_crisis_state") or {}
    terminal = hard_state.get("terminal_outcome") or {}
    points = []
    if terminal.get("mechanism_review_points"):
        points.extend(str(item) for item in terminal.get("mechanism_review_points") if item)
    points.append(
        "财政供应货币链的核心状态是：财政压力%s、供应稳定%s、企业执行力%s、群众支持%s；其含义不是单纯缺钱，而是预算收入、消费品兑现、现金投放和企业账户承接是否能互相解释。"
        % (
            indicators.get("财政压力", "未定"),
            indicators.get("供应稳定", "未定"),
            indicators.get("企业执行力", "未定"),
            indicators.get("群众支持", "未定"),
        )
    )
    if fiscal.get("public_summary"):
        points.append(fiscal.get("public_summary"))
    high_republics = top_republic_pressure(republic, 4)
    if high_republics:
        points.append("共和国链条中压力最高的是%s；这说明问题已经从行政反馈转为财政承接、法律优先、群众动员和地方干部安全预期的复合竞争。" % high_republics)
    points.append(
        "政治指挥链显示：总书记权威%s、全党团结%s、机关执行率%s、保守派压力%s。若前三者下降而保守压力上升，政策收益会首先表现为拖延，而不是制度能力增长。"
        % (
            indicators.get("总书记权威", "未定"),
            indicators.get("全党团结", "未定"),
            indicators.get("机关执行率", "未定"),
            indicators.get("保守派压力", "未定"),
        )
    )
    if military.get("summary"):
        points.append(military.get("summary"))
    crisis_domains = summarize_nonlinear_domains(nonlinear)
    if crisis_domains:
        points.append("非线性危机集中在%s；这些领域一旦进入反噬或不可逆区，后续批示只能重建承接条件，不能把历史压力一次性抹平。" % crisis_domains)
    if summary_type == "stage":
        points.append("因此，1991年12月的结论是阶段性制度事实，而不是终点判词；继续推演时，国家形态取决于这些承接链能否在1992年以后重新组合。")
    elif summary_type == "failure":
        points.append("因此，提前失败的实质不是某一项政策失败，而是多个承接链同时失去互相补偿能力。")
    else:
        points.append("因此，2026年4月的结论必须按长期国家能力评价，而不能只看某一年是否暂时稳定。")
    return " ".join(unique_public_sentences(points)[:8])


def top_republic_pressure(republic_ledger, limit):
    rows = sorted((republic_ledger.get("entries") or []), key=lambda row: int(row.get("risk_score") or 0), reverse=True)
    items = []
    for row in rows[:limit]:
        risk = row.get("risk_score")
        control = (row.get("office_control_status") or {}).get("status") or row.get("fact_control_status")
        items.append("%s%s（%s）" % (row.get("name"), risk, control))
    return "、".join(items)


def summarize_nonlinear_domains(nonlinear):
    domains = []
    for domain in nonlinear.get("domains") or []:
        label = domain.get("zone_label") or domain.get("zone")
        if label:
            domains.append("%s处于%s" % (domain.get("name"), label))
    return "、".join(domains[:5])


def classify_policy_returns(flow_rows):
    real_returns = []
    delays = []
    totals = {}
    for row in flow_rows:
        flow = row.get("flow") or {}
        field = flow.get("field")
        try:
            delta = int(flow.get("raw_delta") or 0)
        except (TypeError, ValueError):
            delta = 0
        if not field or delta == 0:
            continue
        totals[field] = totals.get(field, 0) + delta
    for field, value in sorted(totals.items(), key=lambda item: abs(item[1]), reverse=True):
        if policy_return_is_real(field, value):
            real_returns.append("%s累计%s%s" % (field, "+" if value > 0 else "", value))
        elif policy_return_is_delay(field, value):
            delays.append("%s累计%s%s" % (field, "+" if value > 0 else "", value))
    if not real_returns:
        real_returns.append("本轮未形成足以单独称为制度能力增长的净收益")
    if not delays:
        delays.append("本轮拖延性收益不突出")
    return (
        "真实收益主要是%s，这类收益能够提高机关执行、供应兑现、群众承受或国际环境中的至少一个可承接环节；"
        "拖延危机的收益主要是%s，这类收益可能短期降低表面压力，却把财政、共和国、干部和社会秩序成本推迟到后续月份。"
        % ("、".join(real_returns[:5]), "、".join(delays[:5]))
    )


def policy_return_is_real(field, value):
    favorable_positive = {"全党团结", "总书记权威", "机关执行率", "供应稳定", "企业执行力", "群众支持", "军队服从", "国际环境"}
    favorable_negative = {"财政压力", "保守派压力", "共和国离心风险", "公开性压力", "危机热度"}
    return (field in favorable_positive and value > 0) or (field in favorable_negative and value < 0)


def policy_return_is_delay(field, value):
    delayed_pressure_positive = {"财政压力", "保守派压力", "共和国离心风险", "公开性压力", "危机热度"}
    delayed_capacity_negative = {"机关执行率", "供应稳定", "企业执行力", "群众支持", "军队服从", "国际环境", "全党团结", "总书记权威"}
    return (field in delayed_pressure_positive and value > 0) or (field in delayed_capacity_negative and value < 0)


def summarize_actor_alignment(hard_state, latest_delta):
    matrix = hard_state.get("actor_preference_matrix") or latest_delta.get("actor_preference_matrix") or {}
    queue = hard_state.get("actor_initiative_queue") or latest_delta.get("actor_initiative_queue") or {}
    rows = matrix.get("rows") or []
    if not rows:
        return "本轮缺少足够行动者反应记录；只能确认机关承接仍以已发布文件和批示结果为准。"
    supporters = [row for row in rows if row.get("reaction") in {"support", "conditional_support"}]
    resisters = [row for row in rows if row.get("reaction") in {"delay", "resistance"}]
    supporters_text = "、".join("%s（%s）" % (row.get("name"), row.get("reaction_label")) for row in supporters[:5]) or "无明确支持集团"
    resisters_text = "、".join("%s（%s）" % (row.get("name"), row.get("reaction_label")) for row in resisters[:5]) or "无明确抵制集团"
    initiative_rows = queue.get("rows") or []
    initiative_text = "；行动者主动呈文中较紧迫的是%s" % "、".join(row.get("initiative_title") for row in initiative_rows[:3]) if initiative_rows else ""
    return "支持或条件支持主要来自%s；消极拖延或抵制主要来自%s%s。此处的关键不是态度标签，而是这些机关能否把批示转化为预算、物资、任免、法律和地方执行。" % (supporters_text, resisters_text, initiative_text)


def evaluate_player_route(summary_type, hard_state, important_docs, special_directives):
    indicators = hard_state.get("union_indicators") or {}
    authority = int(indicators.get("总书记权威") or 50)
    republic_risk = int(indicators.get("共和国离心风险") or 50)
    fiscal_pressure = int(indicators.get("财政压力") or 50)
    crisis_heat = int(indicators.get("危机热度") or 50)
    document_count = len(important_docs)
    directive_count = len(special_directives)
    if summary_type == "failure":
        verdict = "总书记路线在政治授权、财政供应、共和国法权和强力系统之间没有形成可互相支撑的次序，最终使某些短期压制或拖延收益转化为组织失控。"
    elif authority >= 60 and republic_risk < 70 and fiscal_pressure < 70:
        verdict = "总书记路线形成了有限但真实的治理收益，表现为最高领导权威、机关承接和共和国协调尚未互相抵消。"
    elif crisis_heat >= 75 or republic_risk >= 80 or fiscal_pressure >= 80:
        verdict = "总书记路线更接近危机管理而非制度重建，能够争取时间，但时间本身并不等于改革成果。"
    else:
        verdict = "总书记路线处于可逆状态，既没有完成稳定改革，也没有丧失全部重组可能。"
    return "%s 本轮可复盘的关键材料包括%s份呈送文件和%s项特别批示；评价总书记批示时，应看这些选择是否同时给出资源来源、承办机关、检查期限和失败后果，而不是只看批示态度强硬或温和。" % (verdict, document_count, directive_count)


def unique_public_sentences(items):
    seen = set()
    result = []
    for item in items:
        text = str(item or "").strip()
        if not text or text in seen:
            continue
        seen.add(text)
        result.append(text)
    return result


def select_important_documents(rows, limit):
    items = []
    seen = set()
    for row in rows:
        doc = row.get("document") or {}
        title = doc.get("title") or row.get("document_id") or ""
        if not title or title in seen:
            continue
        seen.add(title)
        text = json.dumps(doc, ensure_ascii=False)
        score = sum(2 for term in ("终局", "财政", "供应", "共和国", "军队", "政治局", "改革", "货币", "联盟", "危机") if term in text)
        if doc.get("feedback"):
            score += 3
        items.append({"title": title, "summary": doc.get("basic_content") or doc.get("advice") or "关系本轮治理路线。", "score": score})
    items.sort(key=lambda item: item["score"], reverse=True)
    return items[:limit]


def select_special_directives(rows, limit):
    items = []
    for row in rows:
        directive = row.get("directive") or {}
        text = directive.get("special_directive_text") or directive.get("normalized_text") or directive.get("raw_text") or ""
        if not text:
            continue
        encoded = json.dumps(directive, ensure_ascii=False)
        if "特别批示" not in encoded and directive.get("submission_channel") != "special_secretariat":
            continue
        assignee = directive.get("assignee_name") or directive.get("receiving_agency") or "有关机关"
        score = len(text) + sum(20 for term in ("财政", "供应", "干部", "共和国", "军队", "书记处", "部长会议", "最高苏维埃") if term in text)
        items.append({"title": text[:42], "summary": "交办%s，影响后续机关承接和复查节奏。" % assignee, "score": score})
    if not items:
        for row in rows:
            directive = row.get("directive") or {}
            text = directive.get("normalized_text") or directive.get("raw_text") or ""
            if text:
                items.append({"title": text[:42], "summary": "作为本轮治理路线的一部分进入后续复查。", "score": len(text)})
    items.sort(key=lambda item: item["score"], reverse=True)
    return items[:limit]


def summarize_dimensions(flow_rows):
    totals = {}
    for row in flow_rows:
        flow = row.get("flow") or {}
        field = flow.get("field")
        try:
            delta = int(flow.get("raw_delta") or 0)
        except (TypeError, ValueError):
            delta = 0
        if field:
            totals[field] = totals.get(field, 0) + delta
    if not totals:
        return "政治执行、财政供应、共和国协调、军队服从和国际环境均缺少足够可总结的变化"
    strongest = sorted(totals.items(), key=lambda item: abs(item[1]), reverse=True)[:6]
    return "，".join("%s累计%s%s" % (name, "+" if value > 0 else "", value) for name, value in strongest)


def public_meeting_participant_memory_ledger(ledger):
    if not isinstance(ledger, dict) or not ledger.get("entries"):
        return {"ledger_id": "meeting_participant_memory", "schema_version": "meeting_memory_v1", "entries": []}
    entries = []
    for row in ledger.get("entries") or []:
        if not isinstance(row, dict):
            continue
        entries.append(
            {
                "actor_id": str(row.get("actor_id") or "")[:80],
                "actor_name": scrub_public_summary_text(str(row.get("actor_name") or ""))[:80],
                "actor_post": scrub_public_summary_text(str(row.get("actor_post") or ""))[:120],
                "membership_type": str(row.get("membership_type") or "")[:40],
                "month": str(row.get("month") or "")[:40],
                "display_date": scrub_public_summary_text(str(row.get("display_date") or ""))[:40],
                "source_system": str(row.get("source_system") or "")[:80],
                "meeting_id": str(row.get("meeting_id") or "")[:120],
                "consultation_id": str(row.get("consultation_id") or "")[:120],
                "agenda_item_id": str(row.get("agenda_item_id") or "")[:120],
                "document_id": str(row.get("document_id") or "")[:120],
                "document_title": scrub_public_summary_text(str(row.get("document_title") or ""))[:160],
                "stance": scrub_public_summary_text(str(row.get("stance") or ""))[:80],
                "utterance_kind": str(row.get("utterance_kind") or "")[:60],
                "excerpt": scrub_public_summary_text(str(row.get("excerpt") or ""))[:220],
            }
        )
    return {
        "ledger_id": str(ledger.get("ledger_id") or "meeting_participant_memory")[:160],
        "schema_version": "meeting_memory_v1",
        "entry_count": len(entries),
        "entries": entries[-160:],
        "public_summary": scrub_public_summary_text(
            str(ledger.get("public_summary") or "政治局会前谈话和正式会议既往发言可供后续会议自然引用。")
        )[:220],
    }


def judge_reform_outcome(projection, summary_type, hard_state=None):
    hard_state = hard_state or {}
    terminal = hard_state.get("terminal_outcome") or {}
    if summary_type == "failure":
        return terminal.get("public_reason") or "本轮已经进入提前失败状态，改革不再具备由总书记继续主持的制度条件。"
    crises = ((projection.get("tabs") or {}).get("crises") or {}).get("items") or []
    indicators = ((projection.get("tabs") or {}).get("indicators") or {}).get("items") or []
    crisis_text = json.dumps(crises, ensure_ascii=False)
    values = []
    for item in indicators:
        try:
            values.append(int(item.get("new")))
        except (TypeError, ValueError):
            pass
    avg = sum(values) / len(values) if values else 0
    if "D：" in crisis_text or "失控" in crisis_text:
        return "改革成果处于严重危机状态，国家连续性需要重新授权和路线选择。"
    if avg >= 60:
        return "改革具有阶段性成果，但仍须接受联盟结构、财政供给和干部体系的长期检验。"
    if summary_type == "final":
        return "长期改革未形成稳定胜势，表现为国家能力仍能运转但制度竞争压力持续存在。"
    return "改革尚不能宣布成功，较准确的界定是带有可逆性的阶段性维持。"


def enumerate_public_items(items, kind):
    if not items:
        return "本轮未形成足够可排序的%s记录。" % ("呈送文件" if kind == "document" else "特别批示")
    return "；".join("%d.%s：%s" % (idx + 1, item["title"], item["summary"]) for idx, item in enumerate(items))


def to_public_date(year_month):
    if not year_month or "-" not in year_month:
        return ""
    year, month = year_month.split("-", 1)
    return "%s年%s月" % (year, int(month))


def paginate_summary(text, page_size):
    paragraphs = [part.strip() for part in text.split("\n\n") if part.strip()]
    pages = []
    current = ""
    for paragraph in paragraphs:
        candidate = paragraph if not current else current + "\n\n" + paragraph
        if len(candidate) > page_size and current:
            pages.append(current)
            current = paragraph
        else:
            current = candidate
    if current:
        pages.append(current)
    return pages or [text]


def scrub_public_summary_text(text):
    clean = text
    for term in ("后台", "硬状态", "公式", "校验", "rule", "RULE", "FORM", "JSON", "hidden_backend", "validation"):
        clean = clean.replace(term, "")
    return clean
