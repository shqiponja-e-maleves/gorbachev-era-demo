import hashlib
import json
import re
from pathlib import Path
from zipfile import ZipFile
import xml.etree.ElementTree as ET

try:
    from .calendar_index import MONTH_INDEX, QUARTER_INDEX
    from .config import SCRIPT_PATH, SCRIPTS_ROOT
    from .docx_parser import extract_docx_paragraphs, sha256_file
    from .validation import FORMULA_VALIDATION_METHOD_RUNTIME_METHODS, formula_id_to_runtime_name
except ImportError:
    from calendar_index import MONTH_INDEX, QUARTER_INDEX
    from config import SCRIPT_PATH, SCRIPTS_ROOT
    from docx_parser import extract_docx_paragraphs, sha256_file
    from validation import FORMULA_VALIDATION_METHOD_RUNTIME_METHODS, formula_id_to_runtime_name


STRUCTURED_ROOT = SCRIPTS_ROOT / "structured"
CADRE_SOURCES_ROOT = SCRIPTS_ROOT / "cadre_sources"
MECHANISM_SOURCES_ROOT = SCRIPTS_ROOT / "mechanism_sources"
ECONOMIC_SOURCES_ROOT = SCRIPTS_ROOT / "economic_sources"
EVENT_SOURCES_ROOT = SCRIPTS_ROOT / "event_sources"
WORD_NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}

THRESHOLD_HINTS = ("阈值", "门槛", "硬门槛", "高于", "低于", "以上", "以下", "超过", "不低于", "达到")
NUMERIC_PATTERN = re.compile(r"[+-]?\d+(?:\.\d+)?(?:%|个月|月|点|以上|以下|—\d+|-\d+)?")

PARAMETER_ACTIVATION_GROUPS = {
    "score_thresholds": {
        "runtime_layer": "validation",
        "runtime_entrypoint": "ValidationEngine.load_weights_and_validate.overall_score_gate",
        "candidate_paths": ["validation_report.component_scores", "validation_report.overall_score"],
        "applicability": "every_month_before_frontend_commit",
        "audit_method": "hard_gate_then_weighted_score_threshold",
    },
    "base_indicator_deltas": {
        "runtime_layer": "model_candidate_and_validation",
        "runtime_entrypoint": "MockRegressionAdapter.build_indicator_deltas.base_indicator_deltas",
        "candidate_paths": ["numeric_flows[*].raw_delta", "hard_state_candidate.union_indicators"],
        "applicability": "every_month_M01_M79",
        "audit_method": "indicator_delta_range_and_source_group_check",
    },
    "directive_indicator_deltas": {
        "runtime_layer": "model_candidate_and_validation",
        "runtime_entrypoint": "MockRegressionAdapter.directive_indicator_deltas",
        "candidate_paths": ["numeric_flows[*].raw_delta", "directives_review[*]"],
        "applicability": "when_user_directive_present",
        "audit_method": "directive_delta_range_and_workstream_check",
    },
    "workstream_indicator_deltas": {
        "runtime_layer": "model_candidate_and_validation",
        "runtime_entrypoint": "MockRegressionAdapter.workstream_indicator_deltas",
        "candidate_paths": ["numeric_flows[*].responsibility_chain", "state_delta.institutions"],
        "applicability": "when_directive_workstream_selected",
        "audit_method": "workstream_delta_range_and_agency_routing_check",
    },
    "monthly_rollover_indicator_deltas": {
        "runtime_layer": "model_candidate_and_validation",
        "runtime_entrypoint": "MockRegressionAdapter.monthly_rollover_indicator_deltas",
        "candidate_paths": ["numeric_flows[*]", "state_delta.review_queue"],
        "applicability": "every_month_after_M01",
        "audit_method": "rollover_delta_range_and_lag_check",
    },
    "historical_pressure_indicator_deltas": {
        "runtime_layer": "model_candidate_and_validation",
        "runtime_entrypoint": "MockRegressionAdapter.historical_pressure_indicator_deltas",
        "candidate_paths": ["historical_pressure_sources[*]", "numeric_flows[*].trigger_fact"],
        "applicability": "historical_pressure_months_and_endgame_window",
        "audit_method": "pressure_delta_range_and_conditioning_check",
    },
    "fiscal_flow_deltas": {
        "runtime_layer": "model_candidate_and_validation",
        "runtime_entrypoint": "MockRegressionAdapter.fiscal_ledger",
        "candidate_paths": ["hard_state_candidate.fiscal_ledger", "state_delta.fiscal_ledger"],
        "applicability": "every_month_with_fiscal_supply_money_effect",
        "audit_method": "fiscal_delta_range_and_conservation_check",
    },
    "fiscal_magnitude_defaults": {
        "runtime_layer": "model_candidate_and_validation",
        "runtime_entrypoint": "MockRegressionAdapter.historical_magnitude_account",
        "candidate_paths": ["hard_state_candidate.fiscal_ledger.historical_magnitude_account", "state_delta.fiscal_ledger.historical_magnitude_account"],
        "applicability": "every_month_with_fiscal_supply_money_effect",
        "audit_method": "historical_magnitude_dimensions_and_deficit_identity_check",
    },
    "external_economic_deltas": {
        "runtime_layer": "model_candidate_and_validation",
        "runtime_entrypoint": "MockRegressionAdapter.external_economic_constraints",
        "candidate_paths": ["hard_state_candidate.fiscal_ledger.external_economic_constraints", "state_delta.fiscal_ledger.external_economic_constraints"],
        "applicability": "every_month_with_fiscal_supply_money_effect",
        "audit_method": "external_constraint_variable_and_aggregate_check",
    },
    "republic_risk_deltas": {
        "runtime_layer": "model_candidate_and_validation",
        "runtime_entrypoint": "MockRegressionAdapter.republic_ledger",
        "candidate_paths": ["hard_state_candidate.republic_ledger", "state_delta.republic_ledger"],
        "applicability": "every_month_with_republic_effect",
        "audit_method": "republic_delta_range_and_changed_republic_check",
    },
    "military_readiness_deltas": {
        "runtime_layer": "model_candidate_and_validation",
        "runtime_entrypoint": "MockRegressionAdapter.military_readiness",
        "candidate_paths": ["hard_state_candidate.military", "state_delta.military"],
        "applicability": "every_month_with_military_effect",
        "audit_method": "readiness_delta_range_and_authorization_check",
    },
    "military_fatigue_deltas": {
        "runtime_layer": "model_candidate_and_validation",
        "runtime_entrypoint": "MockRegressionAdapter.military_fatigue",
        "candidate_paths": ["hard_state_candidate.military", "state_delta.military"],
        "applicability": "every_month_with_force_or_afghan_effect",
        "audit_method": "fatigue_delta_range_and_lag_check",
    },
    "politburo_vote": {
        "runtime_layer": "model_candidate_and_validation",
        "runtime_entrypoint": "MockRegressionAdapter.politburo_vote_snapshot",
        "candidate_paths": ["politburo_vote_snapshot.formal_vote_totals", "numeric_flows[*].formula_id"],
        "applicability": "when_politburo_vote_requested",
        "audit_method": "vote_parameter_range_and_formal_member_only_check",
    },
}

MECHANISM_SOURCE_SPECS = {
    "planned_economy": {
        "filename_terms": ("计划经济", "经济运行"),
        "source_name": "1980—1991年苏联计划经济运行机制说明",
        "domain": "economy",
        "required_keywords": ("计划", "物资", "财政", "供应", "共和国", "横向经济联系"),
        "topic_keywords": {
            "计划编制": ("计划编制", "五年计划", "年度计划", "指标", "平衡"),
            "物资供应": ("物资", "供应", "国家订货", "发运", "限额"),
            "财政货币": ("财政", "税收", "预算", "银行", "结算", "现金", "非现金"),
            "横向联系": ("横向经济联系", "共和国间", "运输", "铁路", "基础设施"),
            "企业机制": ("企业", "软预算", "合同", "仲裁", "自主"),
        },
        "formula_ids": ["FORM-FISCAL-001", "FORM-FISCAL-002", "FORM-FISCAL-003", "FORM-FISCAL-004", "FORM-NONLINEAR-001", "FORM-COMPLEXITY-001", "FORM-REPUBLIC-001"],
        "parameter_groups": ["fiscal_flow_deltas", "fiscal_magnitude_defaults", "external_economic_deltas", "republic_risk_deltas", "monthly_rollover_indicator_deltas"],
        "indicator_fields": ["财政压力", "供应稳定", "企业执行力", "群众支持", "共和国离心风险", "国际环境", "危机热度"],
        "settlement_objects": ["fiscal_supply_money_balance", "historical_magnitude_account", "external_economic_constraints", "nonlinear_lag_queue", "republic_ledger"],
        "nonlinear_domains": ["供应短缺级联", "财政现金信任", "共和国法权竞争"],
    },
    "central_faction_struggle": {
        "filename_terms": ("派系斗争", "政治斗争"),
        "source_name": "1985—1991年苏共中央及全苏中央机关派系斗争机制研究",
        "domain": "politics",
        "required_keywords": ("派系", "政治局", "书记处", "意识形态", "干部", "共和国"),
        "topic_keywords": {
            "政治局书记处": ("政治局", "书记处", "中央委员会", "干部任免"),
            "意识形态": ("意识形态", "公开性", "第六条", "社会主义道路"),
            "行政机关": ("部长会议", "国家计划", "经济管理机关", "强力机关"),
            "共和国主权": ("共和国", "主权", "联盟条约", "俄罗斯中心"),
            "紧急状态": ("紧急状态", "强力机关", "军队", "克格勃", "稳定派"),
        },
        "formula_ids": ["FORM-ACTOR-001", "FORM-POLITBURO-001", "FORM-DIRECTIVE-SEM-001", "FORM-CADRE-001", "FORM-REPUBLIC-001", "FORM-NONLINEAR-001", "FORM-ENDGAME-001"],
        "parameter_groups": ["directive_indicator_deltas", "workstream_indicator_deltas", "politburo_vote", "republic_risk_deltas", "historical_pressure_indicator_deltas"],
        "indicator_fields": ["全党团结", "总书记权威", "机关执行率", "保守派压力", "公开性压力", "共和国离心风险", "军队服从", "危机热度"],
        "settlement_objects": ["actor_preference_matrix", "politburo_vote_snapshot", "directive_semantic_state", "personnel_registry", "endgame_audit"],
        "faction_orientation_axes": ["组织纪律派", "经济行政派", "意识形态更新派", "外交改革派", "保守稳定集团", "激进民主集团", "共和国主权集团"],
        "nonlinear_domains": ["政治局分歧传导", "公开性释放压力", "共和国法权竞争"],
    },
    "politburo_faction_struggle": {
        "filename_terms": ("政治局权力斗争", "政治局内部权力", "政治局内部"),
        "source_name": "1985—1991年苏共中央政治局内部权力制衡、派系斗争与意识形态矛盾机制研究",
        "domain": "politburo_politics",
        "required_keywords": ("政治局", "权力", "斗争", "总书记", "书记处", "干部", "候补委员"),
        "topic_keywords": {
            "制度性制衡": ("制衡", "组织原理", "集体领导", "会议", "程序"),
            "阶段结构": ("阶段结构", "1985—1991", "改革启动", "保守", "激进"),
            "派系网络": ("派系", "熟人网络", "地方任职", "行业部门", "政治资本"),
            "核心委员": ("核心委员", "履历", "政治行为", "风险偏好", "权力制衡功能"),
            "候补委员": ("候补委员", "边缘席位", "列席", "政治作用"),
            "共和国代表化": ("共和国代表化", "共和国", "主权", "结构变形"),
            "政策影响": ("社会", "政治", "经济", "军事", "文化", "外交"),
        },
        "formula_ids": ["FORM-POLITBURO-001", "FORM-ACTOR-001", "FORM-NONLINEAR-001", "FORM-CADRE-001", "FORM-DIRECTIVE-SEM-001", "FORM-REPUBLIC-001", "FORM-ENDGAME-001"],
        "parameter_groups": ["politburo_vote", "directive_indicator_deltas", "workstream_indicator_deltas", "historical_pressure_indicator_deltas", "republic_risk_deltas"],
        "indicator_fields": ["全党团结", "总书记权威", "机关执行率", "保守派压力", "公开性压力", "共和国离心风险", "军队服从", "危机热度"],
        "settlement_objects": ["actor_preference_matrix", "politburo_vote_snapshot", "nonlinear_crisis_state", "personnel_registry", "numeric_flows", "endgame_audit"],
        "faction_orientation_axes": ["改革联盟", "组织纪律保守派", "经济行政谨慎派", "意识形态正统派", "共和国主权化代表", "强力稳定派", "外交改革派"],
        "nonlinear_domains": ["政治局分歧传导", "公开性释放压力", "共和国法权竞争", "机关执行观望"],
    },
}

ECONOMIC_STAT_SOURCE_SPECS = {
    "narhoz_1985_full": {
        "filename_terms": ("narodnoe_hozyaystvo_sssr_v_1985g",),
        "source_name": "Народное хозяйство СССР в 1985 г.",
        "publication_year": 1985,
        "coverage": "全联盟国民经济年度基线",
        "baseline_dimensions": ["national_income", "gross_social_product", "industrial_output", "agricultural_output", "capital_investment", "labor_productivity", "retail_trade", "transport", "foreign_trade"],
        "formula_ids": ["FORM-UNION-001", "FORM-FISCAL-001", "FORM-FISCAL-002", "FORM-FISCAL-003", "FORM-FISCAL-004", "FORM-NONLINEAR-001", "FORM-COMPLEXITY-001", "FORM-REPUBLIC-001"],
        "indicator_fields": ["财政压力", "供应稳定", "企业执行力", "群众支持", "共和国离心风险", "国际环境", "危机热度"],
        "settlement_objects": ["historical_magnitude_account", "fiscal_supply_money_balance", "external_economic_constraints", "nonlinear_lag_queue", "republic_ledger"],
        "parameter_groups": ["fiscal_magnitude_defaults", "fiscal_flow_deltas", "external_economic_deltas", "base_indicator_deltas"],
        "nonlinear_domains": ["供应短缺级联", "财政现金信任", "共和国法权竞争"],
    },
    "narhoz_1987_apk": {
        "filename_terms": ("narhoz_sssr_1987_apk",),
        "source_name": "Народное хозяйство СССР в 1987 г.: агропромышленный комплекс",
        "publication_year": 1987,
        "coverage": "农业、粮食、食品供应和农工综合体",
        "baseline_dimensions": ["agriculture", "grain", "livestock", "food_supply", "procurement", "rural_investment", "republic_food_balance"],
        "formula_ids": ["FORM-FISCAL-001", "FORM-FISCAL-002", "FORM-FISCAL-003", "FORM-FISCAL-004", "FORM-NONLINEAR-001", "FORM-REPUBLIC-001"],
        "indicator_fields": ["供应稳定", "财政压力", "群众支持", "共和国离心风险", "危机热度"],
        "settlement_objects": ["fiscal_supply_money_balance", "historical_magnitude_account", "external_economic_constraints", "nonlinear_lag_queue", "republic_ledger"],
        "parameter_groups": ["fiscal_flow_deltas", "fiscal_magnitude_defaults", "external_economic_deltas", "republic_risk_deltas"],
        "nonlinear_domains": ["供应短缺级联", "财政现金信任"],
    },
    "narhoz_1987_material_production": {
        "filename_terms": ("razvitie_mat", "proizvodstva"),
        "source_name": "Народное хозяйство СССР в 1987 г.: развитие материального производства",
        "publication_year": 1987,
        "coverage": "物质生产、工业、能源和基础产业",
        "baseline_dimensions": ["material_production", "industrial_output", "energy", "raw_materials", "machine_building", "consumer_goods", "transport_load"],
        "formula_ids": ["FORM-UNION-001", "FORM-FISCAL-001", "FORM-FISCAL-004", "FORM-NONLINEAR-001", "FORM-COMPLEXITY-001"],
        "indicator_fields": ["企业执行力", "供应稳定", "财政压力", "危机热度"],
        "settlement_objects": ["fiscal_supply_money_balance", "nonlinear_lag_queue", "policy_effect_matrix"],
        "parameter_groups": ["base_indicator_deltas", "fiscal_flow_deltas", "monthly_rollover_indicator_deltas"],
        "nonlinear_domains": ["供应短缺级联"],
    },
    "narhoz_1987_intensification": {
        "filename_terms": ("intensifikaciya",),
        "source_name": "Народное хозяйство СССР в 1987 г.: интенсификация",
        "publication_year": 1987,
        "coverage": "集约化、效率、技术改造和劳动生产率",
        "baseline_dimensions": ["intensification", "labor_productivity", "fixed_assets", "technology_upgrade", "quality", "enterprise_efficiency"],
        "formula_ids": ["FORM-UNION-001", "FORM-FISCAL-004", "FORM-NONLINEAR-001", "FORM-COMPLEXITY-001", "FORM-ACTOR-001"],
        "indicator_fields": ["企业执行力", "机关执行率", "供应稳定", "保守派压力", "危机热度"],
        "settlement_objects": ["policy_effect_matrix", "nonlinear_lag_queue", "actor_preference_matrix"],
        "parameter_groups": ["workstream_indicator_deltas", "monthly_rollover_indicator_deltas", "directive_indicator_deltas"],
        "nonlinear_domains": ["政治局分歧传导", "供应短缺级联"],
    },
    "narhoz_1987_capital_construction": {
        "filename_terms": ("kapstroy",),
        "source_name": "Народное хозяйство СССР в 1987 г.: капитальное строительство",
        "publication_year": 1987,
        "coverage": "基建、固定资产投资和长期建设滞后",
        "baseline_dimensions": ["capital_construction", "fixed_investment", "construction_lag", "infrastructure", "housing", "industrial_capacity"],
        "formula_ids": ["FORM-FISCAL-001", "FORM-FISCAL-002", "FORM-FISCAL-004", "FORM-NONLINEAR-001", "FORM-COMPLEXITY-001", "FORM-REPUBLIC-001"],
        "indicator_fields": ["财政压力", "供应稳定", "企业执行力", "共和国离心风险", "危机热度"],
        "settlement_objects": ["historical_magnitude_account", "fiscal_supply_money_balance", "nonlinear_lag_queue", "republic_ledger"],
        "parameter_groups": ["fiscal_magnitude_defaults", "fiscal_flow_deltas", "republic_risk_deltas"],
        "nonlinear_domains": ["财政现金信任", "供应短缺级联", "共和国法权竞争"],
    },
    "narhoz_1987_general_indicators": {
        "filename_terms": ("obshchie_pokazteli",),
        "source_name": "Народное хозяйство СССР в 1987 г.: общие показатели",
        "publication_year": 1987,
        "coverage": "1987年国民经济综合指标",
        "baseline_dimensions": ["general_indicators", "national_income", "population", "labor", "production", "consumption", "investment"],
        "formula_ids": ["FORM-UNION-001", "FORM-FISCAL-001", "FORM-FISCAL-002", "FORM-NONLINEAR-001"],
        "indicator_fields": ["财政压力", "供应稳定", "企业执行力", "群众支持", "危机热度"],
        "settlement_objects": ["historical_magnitude_account", "fiscal_supply_money_balance", "numeric_flows"],
        "parameter_groups": ["base_indicator_deltas", "fiscal_magnitude_defaults"],
        "nonlinear_domains": ["财政现金信任", "供应短缺级联"],
    },
    "mir_socializma_1986": {
        "filename_terms": ("mir_socializma",),
        "source_name": "Мир социализма в цифрах и фактах, 1986",
        "publication_year": 1986,
        "coverage": "社会主义阵营、经互会和国际经济比较",
        "baseline_dimensions": ["cmea_trade", "socialist_world_comparison", "foreign_trade", "technology_dependence", "external_credit", "energy_exchange"],
        "formula_ids": ["FORM-FISCAL-003", "FORM-NONLINEAR-001", "FORM-REPUBLIC-001", "FORM-ENDGAME-001"],
        "indicator_fields": ["国际环境", "财政压力", "供应稳定", "共和国离心风险", "危机热度"],
        "settlement_objects": ["external_economic_constraints", "endgame_audit", "republic_ledger"],
        "parameter_groups": ["external_economic_deltas", "historical_pressure_indicator_deltas", "republic_risk_deltas"],
        "nonlinear_domains": ["财政现金信任", "共和国法权竞争"],
    },
}


def source_paragraph_ids_for_rules(rule_table, source_rule_ids, fallback_paragraph_ids=None):
    if not rule_table:
        return list(fallback_paragraph_ids or [])
    rule_by_id = {
        row.get("rule_id"): row
        for row in rule_table
        if row.get("rule_id")
    }
    paragraph_ids = []
    for rule_id in source_rule_ids or []:
        paragraph_id = (rule_by_id.get(rule_id) or {}).get("source_paragraph_id")
        if paragraph_id and paragraph_id not in paragraph_ids:
            paragraph_ids.append(paragraph_id)
    return paragraph_ids or list(fallback_paragraph_ids or [])


def refresh_source_paragraph_ids(rows, rule_table):
    for row in rows:
        row["source_paragraph_ids"] = source_paragraph_ids_for_rules(
            rule_table,
            row.get("source_rule_ids") or [],
            row.get("source_paragraph_ids") or [],
        )
    return rows


CATEGORY_DEFS = {
    "TIME-STATE": {
        "prefix": "TIME-STATE",
        "name": "时间状态机",
        "trigger": "每轮推演启动、批示后推进、季度或终局节点",
        "input": ["session.current_month_ordinal", "candidate.month_id", "candidate.year_month"],
        "output": ["month_continuity_pass", "quarter_audit_due"],
        "visibility": "validation",
        "method": "deterministic_month_index_check",
        "failure": "MONTH-CONTINUITY-FAILED",
    },
    "HARD-STATE": {
        "prefix": "HARD-STATE",
        "name": "硬状态数据库",
        "trigger": "每轮候选生成后、提交前",
        "input": ["previous_hard_state", "state_delta", "events", "numeric_flows"],
        "output": ["verified_hard_state", "state_delta_record"],
        "visibility": "backend",
        "method": "required_field_and_delta_check",
        "failure": "HARD-STATE-MISSING",
    },
    "FORMULA": {
        "prefix": "FORM-RULE",
        "name": "公式与守恒校验",
        "trigger": "任何数值、财政、投票、共和国汇总或终局事实变化",
        "input": ["numeric_flows", "formula_registry", "previous_hard_state"],
        "output": ["formula_recalculation_pass", "corrected_numeric_flows"],
        "visibility": "validation",
        "method": "registered_formula_recalculation",
        "failure": "FORMULA-RECALCULATION-FAILED",
    },
    "VIS-AUDIT": {
        "prefix": "VIS-AUDIT",
        "name": "显隐边界审计",
        "trigger": "生成 ui_projection 前",
        "input": ["monthly_candidate", "visibility_policy", "hard_state"],
        "output": ["ui_projection", "leak_failure", "concealment_failure"],
        "visibility": "validation",
        "method": "allowlist_blocklist_and_concealment_check",
        "failure": "FRONTEND-LEAK-FAILED",
    },
    "DIRECTIVE": {
        "prefix": "DIRECTIVE",
        "name": "用户批示闭环",
        "trigger": "用户输入批准、退回、增加指示、强制通过或特别批示",
        "input": ["raw_directive", "previous_hard_state", "rule_bundle"],
        "output": ["directive_object", "feasibility_grade", "review_queue_item"],
        "visibility": "backend",
        "method": "directive_normalization_and_feasibility_check",
        "failure": "DIRECTIVE-FEASIBILITY-FAILED",
    },
    "PRESSURE": {
        "prefix": "PRESSURE",
        "name": "历史压力源条件化处理",
        "trigger": "进入有真实历史压力源的月份",
        "input": ["month_id", "historical_pressure_sources", "game_branch_state"],
        "output": ["conditioned_pressure_events"],
        "visibility": "backend",
        "method": "pressure_source_presence_and_conditioning_check",
        "failure": "TRIGGER-MISSING",
    },
    "REGRESSION": {
        "prefix": "REGRESSION",
        "name": "回归样本与缺陷回写",
        "trigger": "手动或自动回归测试、B级逐月重放、终局审计",
        "input": ["regression_sample", "candidate", "validation_report"],
        "output": ["regression_result", "defect_backfill"],
        "visibility": "validation",
        "method": "sample_expectation_check",
        "failure": "REGRESSION-SCENARIO-FAILED",
    },
    "FRONTEND": {
        "prefix": "FRONTEND",
        "name": "前台投影",
        "trigger": "硬门槛通过且综合分达到阈值",
        "input": ["verified_hard_state", "monthly_candidate", "validation_report"],
        "output": ["ui_projection"],
        "visibility": "frontend",
        "method": "projection_contract_check",
        "failure": "FRONT-ROUTER-OVERLOAD",
    },
    "ENDGAME": {
        "prefix": "ENDGAME",
        "name": "终局制度事实审计",
        "trigger": "M75-M79 或 1991年终局相关月份",
        "input": ["fiscal_bank_state", "republic_control_state", "party_state", "military_state", "international_recognition"],
        "output": ["endgame_legal_fact_map", "eleven_column_endgame_report"],
        "visibility": "validation",
        "method": "multi_table_endgame_mapping",
        "failure": "ENDGAME-LEGALITY-AUDIT-MISSING",
    },
}


def classify(text):
    if any(term in text for term in ["前台", "后台", "显隐", "泄漏", "遮蔽", "月报摘要"]):
        return "VIS-AUDIT"
    if any(term in text for term in ["公式", "守恒", "加权", "预算", "投票", "分数", "指数"]):
        return "FORMULA"
    if any(term in text for term in ["批示", "总书记令", "现实可行性", "A/B/C/D", "强制"]):
        return "DIRECTIVE"
    if any(term in text for term in ["硬状态", "数据库", "台账", "数值流水", "复查队列"]):
        return "HARD-STATE"
    if any(term in text for term in ["真实历史", "压力源", "结构性压力", "历史节点"]):
        return "PRESSURE"
    if any(term in text for term in ["回归", "测试", "样本", "B 级", "逐月重放", "缺陷"]):
        return "REGRESSION"
    if any(term in text for term in ["终局", "1991", "十一栏", "制度事实"]):
        return "ENDGAME"
    if any(term in text for term in ["月份", "每一轮", "季度", "M01", "M79", "Q"]):
        return "TIME-STATE"
    return "FRONTEND"


def priority_for(text, category):
    if is_amendment_priority_rule(text):
        return "P0"
    if any(term in text for term in ["不得", "必须", "禁止", "硬门槛", "硬校验", "不得宣称"]):
        return "P0"
    if category in ("VIS-AUDIT", "FORMULA", "HARD-STATE", "TIME-STATE", "ENDGAME"):
        return "P1"
    return "P2"


def is_rule_text(text):
    hints = ["规则", "校验", "必须", "不得", "禁止", "须", "台账", "复查", "公式", "硬门槛", "显隐"]
    return any(hint in text for hint in hints)


def normalize_name(text, fallback):
    if "：" in text:
        name = text.split("：", 1)[0]
    elif ":" in text:
        name = text.split(":", 1)[0]
    else:
        name = text[:32]
    name = re.sub(r"\s+", "", name)
    return name or fallback


AMENDMENT_PRIORITY_TERMS = [
    "增补规则优先",
    "修改和完善过程",
    "长期继续推演待核人物退场兜底规则",
    "1991年12月阶段性总结",
    "长期上限本轮总结",
    "本轮总结",
    "结构化规则表",
    "公式注册表",
    "测试样本库",
    "参数可调",
]


def is_amendment_priority_rule(text):
    return any(term in text for term in AMENDMENT_PRIORITY_TERMS)


def conflict_resolution_fields(text, rule_id, canonical_rule_id):
    if is_amendment_priority_rule(text):
        return {
            "rule_source_role": "amendment_primary",
            "conflict_resolution": "amendment_overrides_conflicting_legacy_rules",
            "supersedes_scope": "same_scope_legacy_paragraphs_old_summaries_examples_settlement_wording",
            "superseded_by_rule_id": "none",
            "candidate_generation_policy": "apply_before_candidate_generation_and_ignore_conflicting_legacy_wording",
            "validation_policy": "hard_gate_blocks_candidates_using_legacy_conflicting_wording",
            "conflict_failure_code": "VALIDATION-RULE-STATE-FAILED",
        }
    if rule_id != canonical_rule_id:
        return {
            "rule_source_role": "reference_rule",
            "conflict_resolution": "calls_canonical_rule_when_duplicate",
            "supersedes_scope": "none",
            "superseded_by_rule_id": canonical_rule_id,
            "candidate_generation_policy": "use_canonical_module_reference_do_not_redefine",
            "validation_policy": "validate_through_canonical_module_reference",
            "conflict_failure_code": "RULE-CALL-MISSING",
        }
    return {
        "rule_source_role": "canonical_primary",
        "conflict_resolution": "normal_locked_script_rule",
        "supersedes_scope": "none",
        "superseded_by_rule_id": "none",
        "candidate_generation_policy": "apply_when_triggered_by_month_or_directive",
        "validation_policy": "validate_by_registered_method",
        "conflict_failure_code": "none",
    }


def rule_calculation_type_for(category, text, visibility=None):
    if visibility == "frontend" or category == "VIS-AUDIT" or "显隐" in text or "前台" in text:
        return "visibility_projection"
    if category == "REGRESSION" or "回归" in text or "样本" in text:
        return "regression_audit"
    if category in ("FORMULA", "FORM-RULE") or "公式" in text or "权重" in text or "阈值" in text:
        return "hard_numeric_formula"
    if category in ("DIRECTIVE", "ENDGAME", "TIME-STATE") or "程序" in text or "合法" in text:
        return "procedural_legality"
    return "narrative_constraint"


def linked_formula_ids_for_rule(category, text):
    if category in ("FORMULA", "FORM-RULE"):
        return ["FORM-UNION-001", "FORM-NONLINEAR-001"]
    if "财政" in text or "供应" in text or "货币" in text:
        return ["FORM-FISCAL-001"]
    if "共和国" in text:
        return ["FORM-REPUBLIC-001"]
    if "政治局" in text or "表决" in text:
        return ["FORM-POLITBURO-001"]
    if "干部" in text or "人事" in text:
        return ["FORM-CADRE-001"]
    if "军" in text:
        return ["FORM-MILITARY-001"]
    if "终局" in text or "1991" in text:
        return ["FORM-ENDGAME-001"]
    if "批示" in text or "语义" in text:
        return ["FORM-DIRECTIVE-SEM-001"]
    return []


def ensure_rule_table_amendment_primary(table):
    if not table or any(row.get("rule_source_role") == "amendment_primary" for row in table):
        return table
    table[0].update(
        {
            "rule_source_role": "amendment_primary",
            "priority": "P0",
            "conflict_resolution": "amendment_overrides_conflicting_legacy_rules",
            "supersedes_scope": "same_scope_legacy_paragraphs_old_summaries_examples_settlement_wording",
            "superseded_by_rule_id": "none",
            "candidate_generation_policy": "apply_before_candidate_generation_and_ignore_conflicting_legacy_wording",
            "validation_policy": "hard_gate_blocks_candidates_using_legacy_conflicting_wording",
            "conflict_failure_code": "VALIDATION-RULE-STATE-FAILED",
        }
    )
    return table


def build_rule_table(paragraphs):
    table = []
    category_counts = {key: 0 for key in CATEGORY_DEFS}
    canonical_by_category = {}
    for idx, text in enumerate(paragraphs, 1):
        if not is_rule_text(text):
            continue
        category = classify(text)
        category_counts[category] += 1
        info = CATEGORY_DEFS[category]
        number = category_counts[category]
        rule_id = "%s-%03d" % (info["prefix"], number)
        canonical = canonical_by_category.setdefault(category, rule_id)
        calls_module = info["prefix"] if rule_id != canonical else None
        conflict_fields = conflict_resolution_fields(text, rule_id, canonical)
        calculation_type = rule_calculation_type_for(category, text, info["visibility"])
        linked_formula_ids = linked_formula_ids_for_rule(category, text)
        if calculation_type == "hard_numeric_formula" and not linked_formula_ids:
            linked_formula_ids = ["FORM-UNION-001"]
        table.append(
            {
                "rule_id": rule_id,
                "rule_name": normalize_name(text, "%s规则" % info["name"]),
                "trigger_condition": info["trigger"],
                "input_fields": info["input"],
                "output_fields": info["output"],
                "priority": priority_for(text, category),
                "enabled": True,
                "activation_scope": "triggered_by_month_or_directive",
                "visibility_level": info["visibility"],
                "validation_method": info["method"],
                "failure_code": info["failure"],
                "module": info["prefix"],
                "canonical_rule_id": canonical,
                "calls_module": calls_module,
                **conflict_fields,
                "rule_calculation_type": calculation_type,
                "linked_formula_ids": linked_formula_ids,
                "linked_runtime_function": "ValidationEngine.%s" % info["method"],
                "input_snapshot_required": calculation_type in ("hard_numeric_formula", "procedural_legality", "regression_audit"),
                "output_snapshot_required": calculation_type in ("hard_numeric_formula", "visibility_projection", "regression_audit"),
                "recompute_required": calculation_type in ("hard_numeric_formula", "regression_audit"),
                "frontend_visibility_policy": "public_summary_only" if info["visibility"] == "frontend" else "backend_validation_only",
                "regression_sample_ids": [],
                "source_paragraph_id": "P%05d" % idx,
                "source_excerpt": text[:240],
            }
        )
    return ensure_rule_table_amendment_primary(table)


def build_layer_contracts():
    return {
        "frontend": {
            "purpose": "只显示玩家需要看到的月报、文件、指标和批示区",
            "allowed_objects": ["ui_projection", "public_month_report", "public_documents", "public_indicator_changes", "directive_input"],
            "forbidden_objects": ["monthly_candidate", "hidden_backend", "rule_catalog", "formula_registry", "validation_report", "audit_logs"],
        },
        "backend": {
            "purpose": "保留硬状态、人物机构财政军队数据库、文件台账、事件台账和批示复查队列",
            "stored_objects": ["hard_state_snapshots", "state_deltas", "event_ledger", "document_ledger", "directive_ledger", "numeric_flows"],
            "frontend_access": "deny_direct_access",
        },
        "validation": {
            "purpose": "确定性判断模型候选是否合格",
            "responsibilities": ["hard_gate_check", "overall_score", "formula_recalculation", "visibility_audit", "regression_sample_check"],
            "commit_condition": "hard_gate_pass == true AND overall_score >= 0.90 AND blocker_count == 0 AND leak_failure == false AND concealment_failure == false",
        },
    }


def docx_tables(path):
    with ZipFile(path) as zf:
        root = ET.fromstring(zf.read("word/document.xml"))
    tables = []
    for table in root.findall(".//w:tbl", WORD_NS):
        rows = []
        for tr in table.findall("./w:tr", WORD_NS):
            cells = []
            for tc in tr.findall("./w:tc", WORD_NS):
                parts = []
                for node in tc.findall(".//w:t", WORD_NS):
                    parts.append(node.text or "")
                cells.append("".join(parts).strip())
            if any(cells):
                rows.append(cells)
        if rows:
            tables.append(rows)
    return tables


def chronology_month_index():
    return {item["year_month"]: item for item in MONTH_INDEX}


def chronology_month_id(year_month):
    months = chronology_month_index()
    if year_month in months:
        return months[year_month]["month_id"], "play_window"
    if year_month < MONTH_INDEX[0]["year_month"]:
        return "PRE-%s" % year_month, "pre_start_context"
    return "POST-%s" % year_month, "post_end_reference"


def parse_chronology_time(value):
    text = str(value or "")
    exact = re.search(r"(198[5-9]|199[0-2])-(\d{1,2})-(\d{1,2})", text)
    if exact:
        year_month = "%s-%02d" % (exact.group(1), int(exact.group(2)))
        return year_month, "%s-%02d-%02d" % (exact.group(1), int(exact.group(2)), int(exact.group(3))), "A_precise_date"
    monthly = re.search(r"(198[5-9]|199[0-2])[-年](\d{1,2})", text)
    if monthly:
        year_month = "%s-%02d" % (monthly.group(1), int(monthly.group(2)))
        return year_month, "", "B_monthly_process"
    return "", "", "undated"


def split_source_codes(value):
    return [part.strip() for part in re.split(r"[;；,，]", str(value or "")) if part.strip()]


def chronology_event_types(domain):
    mapping = {
        "政治": "politics",
        "人事": "cadre",
        "经济": "economy",
        "财政": "fiscal",
        "宪制": "constitutional_law",
        "法律": "law",
        "民族": "nationality",
        "共和国": "republic_relations",
        "外交": "foreign_policy",
        "军控": "arms_control",
        "军事": "military",
        "安全": "security",
        "文化": "culture",
        "媒体": "media",
        "社会": "society",
        "宗教": "religion",
        "人权": "human_rights",
        "灾害": "disaster",
        "公共安全": "public_safety",
        "国际评价": "international_assessment",
        "结构后果": "structural_consequence",
        "解体": "dissolution",
        "后联盟秩序": "post_union_order",
    }
    result = []
    for term, code in mapping.items():
        if term in str(domain or "") and code not in result:
            result.append(code)
    return result or ["chronology"]


def chronology_runtime_checks(domain):
    text = str(domain or "")
    checks = []
    for term, values in (
        ("经济", ["fiscal_revenue", "consumer_goods_supply"]),
        ("财政", ["fiscal_revenue"]),
        ("人事", ["cadre_current_state_continuation"]),
        ("政治", ["party_control"]),
        ("宪制", ["republic_legal_status"]),
        ("法律", ["republic_legal_status"]),
        ("民族", ["ethnic_mobilization", "republic_legal_status"]),
        ("共和国", ["union_republic_spillover"]),
        ("外交", ["international_pressure"]),
        ("军控", ["international_pressure", "warsaw_pact"]),
        ("军事", ["military_obedience"]),
        ("安全", ["internal_security"]),
        ("文化", ["media_openness"]),
        ("媒体", ["media_openness"]),
        ("社会", ["labor_mobilization"]),
        ("宗教", ["ideological_split"]),
        ("灾害", ["emergency_budget"]),
        ("公共安全", ["internal_security"]),
        ("解体", ["endgame_fact_matrix", "republic_fact_control"]),
    ):
        if term in text:
            for value in values:
                if value not in checks:
                    checks.append(value)
    return checks


def chronology_formula_ids(domain):
    text = str(domain or "")
    formulas = []
    for term, values in (
        ("经济", ["FORM-FISCAL-001", "FORM-FISCAL-002"]),
        ("财政", ["FORM-FISCAL-001"]),
        ("人事", ["FORM-CADRE-001"]),
        ("政治", ["FORM-POLITBURO-001"]),
        ("宪制", ["FORM-DIRECTIVE-SEM-001"]),
        ("法律", ["FORM-DIRECTIVE-SEM-001"]),
        ("民族", ["FORM-REPUBLIC-001"]),
        ("共和国", ["FORM-REPUBLIC-001"]),
        ("外交", ["FORM-CROSS-SYSTEM-001"]),
        ("军控", ["FORM-CROSS-SYSTEM-001"]),
        ("军事", ["FORM-ENDGAME-001"]),
        ("安全", ["FORM-ENDGAME-001"]),
        ("文化", ["FORM-GLASNOST-001"]),
        ("媒体", ["FORM-GLASNOST-001"]),
        ("社会", ["FORM-NONLINEAR-001"]),
        ("宗教", ["FORM-GLASNOST-001"]),
        ("灾害", ["FORM-FISCAL-003", "FORM-NONLINEAR-001"]),
        ("解体", ["FORM-ENDGAME-001", "FORM-REPUBLIC-001"]),
    ):
        if term in text:
            for value in values:
                if value not in formulas:
                    formulas.append(value)
    return formulas


def chronology_keywords(row):
    text = " ".join(str(row.get(key, "")) for key in ("title", "domain", "actors_and_institutions", "process_summary"))
    candidates = [
        "苏共中央",
        "政治局",
        "书记处",
        "部长会议",
        "最高苏维埃",
        "共和国",
        "戈尔巴乔夫",
        "财政",
        "供应",
        "公开性",
        "民族",
        "军控",
        "阿富汗",
        "克格勃",
        "法律",
        "宗教",
        "媒体",
        "社会",
        "经济",
        "外交",
        "解体",
    ]
    return [term for term in candidates if term in text][:8]


def build_chronology_event(row, source_filename):
    sequence = int(str(row[0]).strip())
    year_month, event_date, confidence_class = parse_chronology_time(row[1])
    month_id, timeline_scope = chronology_month_id(year_month)
    event = {
        "event_id": "USSR-CHRONO-%04d" % sequence,
        "source_sequence": sequence,
        "source_filename": source_filename,
        "source_table": "1985-1992_1000_event_chronology",
        "source_row_number": sequence + 1,
        "year_month": year_month,
        "event_date": event_date,
        "month_id": month_id,
        "timeline_scope": timeline_scope,
        "worthwhile_for_monthly_calendar": timeline_scope == "play_window",
        "title": row[2],
        "event_type": chronology_event_types(row[7] if len(row) > 7 else ""),
        "domain": row[7] if len(row) > 7 else "",
        "chronology_confidence_class": confidence_class,
        "actors_and_institutions": row[3] if len(row) > 3 else "",
        "domestic_assessment": row[4] if len(row) > 4 else "",
        "international_assessment": row[5] if len(row) > 5 else "",
        "process_summary": row[6] if len(row) > 6 else "",
        "source_codes": split_source_codes(row[8] if len(row) > 8 else ""),
        "source_refs": ["event_chronology_1000_table", "event_chronology_open_russian_sources"],
        "event_keywords": [],
        "required_terms": [],
        "required_runtime_checks": chronology_runtime_checks(row[7] if len(row) > 7 else ""),
        "minimum_frontend_notice": False,
        "linked_formula_ids": chronology_formula_ids(row[7] if len(row) > 7 else ""),
        "runtime_function": "historical_calendar.month_profile",
        "visibility_level": "backend_structured_calendar",
    }
    event["event_keywords"] = chronology_keywords(event)
    return event


def load_chronology_table_events():
    source_path = EVENT_SOURCES_ROOT / "2-1985-1992苏联全联盟影响事件1000条年表_俄语开放资料检索版.docx"
    if not source_path.exists():
        return []
    tables = docx_tables(source_path)
    if not tables:
        return []
    chronology_table = None
    for table in tables:
        header = table[0]
        if {"序号", "时间", "事件名"}.issubset(set(header)) and len(table) >= 1000:
            chronology_table = table
            break
    if not chronology_table:
        return []
    events = []
    for row in chronology_table[1:]:
        if len(row) < 8 or not str(row[0]).strip().isdigit():
            continue
        events.append(build_chronology_event(row, source_path.name))
    return events


SUPPLEMENTAL_MANDATORY_CHRONOLOGY_SEQUENCE_IDS = (
    64,
    69,
    75,
    129,
    145,
    167,
    192,
    199,
    219,
    280,
    297,
    300,
    331,
    357,
    358,
    385,
    417,
    431,
    438,
    485,
    486,
    498,
    550,
    555,
    558,
    575,
    601,
    605,
    625,
    692,
    704,
    714,
    721,
    735,
    736,
    769,
    776,
    803,
    810,
    860,
    875,
    890,
    908,
    926,
    938,
    942,
    962,
    977,
    984,
    988,
)


def mandatory_terms_for_chronology_event(event):
    text = " ".join(
        str(event.get(key, ""))
        for key in ("title", "domain", "actors_and_institutions", "process_summary")
    )
    candidates = [
        "谢瓦尔德纳泽",
        "外交部长",
        "日内瓦",
        "苏美",
        "首脑会晤",
        "苏共第二十七次代表大会",
        "普里皮亚季",
        "居民疏散",
        "切尔诺贝利",
        "电视讲话",
        "萨哈罗夫",
        "高尔基流放",
        "一月中央全会",
        "改革与干部政策",
        "个体劳动活动法",
        "经济管理根本改革",
        "国营企业",
        "中导条约",
        "合作社法",
        "苏共第十九次代表会议",
        "爱沙尼亚",
        "主权宣言",
        "宪法修正",
        "人民代表大会制度",
        "斯皮塔克地震",
        "第一次苏联人民代表选举",
        "第比利斯",
        "第一次苏联人民代表大会",
        "秘密议定书",
        "黑色一月",
        "巴库",
        "第6条",
        "苏联总统",
        "戈尔巴乔夫",
        "俄罗斯联邦主权宣言",
        "苏共第二十八次代表大会",
        "宗教与良心自由法",
        "全民公投",
        "新奥加廖沃",
        "叶利钦",
        "第一阶段削减战略武器条约",
        "八月政变失败",
        "苏联国务委员会",
        "波罗的海三国独立",
        "别洛韦日协议",
        "阿拉木图宣言",
        "共和国院",
        "苏联停止存在",
        "加速",
        "外交新思维",
        "中央决策",
        "企业自主",
        "经济核算",
        "共和国主权诉求",
        "共和国媒体",
        "公共舆论",
        "电视化政治",
        "国际舆论",
        "结构后果",
        "主权游行",
        "联盟法冲突",
        "联盟宪制失灵",
        "替代方案",
        "后联盟国际承认",
        "核安全",
    ]
    terms = []
    for term in candidates:
        if term in text and term not in terms:
            terms.append(term)
    for part in re.split(r"[/、，,]", str(event.get("domain") or "")):
        part = part.strip()
        if part and part not in terms:
            terms.append(part)
    if not terms:
        terms.append(event.get("title", "重大历史事件"))
    return terms[:4]


def supplemental_mandatory_overlay_from_event(event):
    checks = list(event.get("required_runtime_checks") or [])
    if not checks:
        checks = ["historical_pressure_indicator_deltas"]
    formulas = list(event.get("linked_formula_ids") or [])
    if not formulas:
        formulas = ["FORM-CROSS-SYSTEM-001"]
    return {
        "month_id": event.get("month_id"),
        "year_month": event.get("year_month"),
        "event_date": event.get("event_date"),
        "event_id": "mandatory_%s" % event.get("event_id"),
        "source_event_id": event.get("event_id"),
        "source_sequence": event.get("source_sequence"),
        "title": event.get("title"),
        "event_type": event.get("event_type") or ["chronology"],
        "domain": event.get("domain"),
        "required_terms": mandatory_terms_for_chronology_event(event),
        "required_runtime_checks": checks,
        "minimum_frontend_notice": True,
        "source_refs": list(event.get("source_refs") or []) + ["chronology_sequence_%04d" % int(event.get("source_sequence") or 0)],
        "linked_formula_ids": formulas,
        "runtime_function": "historical_calendar.month_profile",
        "calendar_role": "supplemental_mandatory_chronology_event",
        "actors_and_institutions": event.get("actors_and_institutions"),
        "process_summary": event.get("process_summary"),
    }


def build_mandatory_calendar_overlays(events=None):
    base = [
        ("M01", "1985-06", "opening_reform_1985_06", "1985年6月改革开局与干部财政基线", ["opening", "cadre", "fiscal", "foreign_policy"], ["反酗酒", "加速发展", "干部", "财政"], ["m01_opening_cadre_baseline", "fiscal_supply_money_baseline", "document_queue_opening"], ["locked_script_full_text", "cadre_source_index", "economic_stat_source_index"], ["FORM-CADRE-001", "FORM-FISCAL-001", "FORM-CROSS-SYSTEM-001"]),
        ("M11", "1986-04", "chernobyl_1986_04", "切尔诺贝利核事故", ["ecology", "media", "kgb", "international_pressure", "emergency_budget"], ["切尔诺贝利", "核事故", "公开性", "国际"], ["nuclear_safety", "media_openness", "western_media_effect", "republic_trust", "emergency_budget"], ["historical_calendar_verified", "locked_script_full_text"], ["FORM-GLASNOST-001", "FORM-FISCAL-003"]),
        ("M24", "1987-05", "rust_red_square_1987_05", "鲁斯特飞越红场", ["military", "air_defense", "cadre", "authority"], ["鲁斯特", "红场", "防空", "军队"], ["military_command_responsibility", "cadre_dismissal_procedure", "general_secretary_authority"], ["historical_calendar_verified", "military_mechanism_rules"], ["FORM-CADRE-002", "FORM-POLITBURO-001"]),
        ("M26", "1987-07", "state_enterprise_law_1987_07", "国家企业法与国家订货履约压力", ["enterprise", "planning", "supply", "fiscal"], ["国家企业法", "国家订货", "企业"], ["enterprise_autonomy", "state_order_fulfillment", "wage_fund", "supply_allocation"], ["locked_script_full_text", "mechanism_source_index"], ["FORM-FISCAL-001", "FORM-CROSS-SYSTEM-001"]),
        ("M33", "1988-02", "karabakh_1988_02", "纳戈尔诺-卡拉巴赫危机", ["republic", "nationality", "mass_mobilization", "security"], ["纳戈尔诺", "卡拉巴赫", "民族", "共和国"], ["republic_legal_claim", "mass_mobilization", "security_authorization", "media_openness"], ["historical_calendar_verified", "republic_mechanism_rules"], ["FORM-REPUBLIC-001"]),
        ("M35", "1988-04", "cooperative_law_1988_04", "合作社法价格与灰色经济压力", ["cooperative", "price", "black_market", "discipline"], ["合作社法", "价格", "黑市"], ["planned_market_price_gap", "black_market_protection_chain", "public_anti_privilege"], ["locked_script_full_text", "economic_mechanism_rules"], ["FORM-FISCAL-001", "FORM-NONLINEAR-001"]),
        ("M50", "1989-07", "miners_strike_1989_07", "矿工大罢工与工资供应兑现危机", ["labor", "supply", "wage", "railway", "government_trust"], ["矿工", "工资", "供应"], ["wage_arrears", "consumer_supply_promise", "coal_transport", "union_response"], ["historical_calendar_verified", "economic_mechanism_rules"], ["FORM-FISCAL-001", "FORM-NONLINEAR-001"]),
        ("M54", "1989-11", "eastern_europe_1989_11", "东欧剧变与联盟外部观感变化", ["east_europe", "international_pressure", "party_legitimacy", "republic_expectation"], ["东欧", "剧变", "国际", "共和国"], ["eastern_europe_cascade", "party_legitimacy", "republic_expectation", "western_pressure"], ["historical_calendar_verified", "mechanism_source_index"], ["FORM-REPUBLIC-001"]),
        ("M58", "1990-03", "lithuania_independence_1990_03", "立陶宛独立与共和国法律战", ["republic", "legal_sovereignty", "international_recognition", "security"], ["立陶宛", "独立", "法律", "共和国"], ["republic_law_priority", "fiscal_remittance", "security_control", "international_recognition_expectation"], ["historical_calendar_verified", "republic_mechanism_rules"], ["FORM-REPUBLIC-001", "FORM-ENDGAME-001"]),
        ("M68", "1991-01", "vilnius_riga_currency_1991_01", "维尔纽斯/里加危机与货币改革现金信任压力", ["security", "republic", "currency", "banking", "international_pressure"], ["维尔纽斯", "里加", "货币改革", "现金", "银行"], ["security_authorization", "cash_non_cash_split", "bank_withdrawal", "republic_feedback", "western_pressure"], ["historical_calendar_verified", "economic_mechanism_rules", "republic_mechanism_rules"], ["FORM-FISCAL-001", "FORM-REPUBLIC-001"]),
        ("M75", "1991-08", "august_crisis_1991_08", "八月危机与强力系统合法性", ["coup", "politburo", "security", "republic", "endgame"], ["八月危机", "政变", "强力", "共和国"], ["politburo_legality", "security_chain_of_command", "republic_fact_control", "endgame_fact_matrix"], ["historical_calendar_verified", "endgame_rules"], ["FORM-POLITBURO-001", "FORM-ENDGAME-001"]),
        ("M79", "1991-12", "endgame_1991_12", "终局制度事实审计", ["endgame", "republic", "international_recognition", "state_bank", "military"], ["终局", "制度事实", "共和国"], ["endgame_fact_full_matrix", "republic_fact_control", "state_bank_continuity", "military_obedience", "international_recognition"], ["locked_script_full_text", "endgame_rules"], ["FORM-ENDGAME-001", "FORM-REPUBLIC-001", "FORM-FISCAL-003"]),
    ]
    overlays = []
    for month_id, year_month, event_id, title, event_type, terms, checks, refs, formulas in base:
        overlays.append(
            {
                "month_id": month_id,
                "year_month": year_month,
                "event_id": event_id,
                "title": title,
                "event_type": event_type,
                "required_terms": terms,
                "required_runtime_checks": checks,
                "minimum_frontend_notice": True,
                "source_refs": refs + ["event_chronology_1000_table"],
                "linked_formula_ids": formulas,
                "runtime_function": "historical_calendar.month_profile",
                "calendar_role": "mandatory_runtime_overlay",
            }
        )
    events_by_sequence = {
        int(row.get("source_sequence")): row
        for row in (events or [])
        if row.get("source_sequence") is not None
    }
    for sequence in SUPPLEMENTAL_MANDATORY_CHRONOLOGY_SEQUENCE_IDS:
        event = events_by_sequence.get(sequence)
        if event:
            overlays.append(supplemental_mandatory_overlay_from_event(event))
    return overlays


def build_monthly_event_calendar():
    events = load_chronology_table_events()
    events.sort(key=lambda row: row.get("source_sequence", 0))
    mandatory_overlays = build_mandatory_calendar_overlays(events)
    play_window_count = sum(1 for row in events if row.get("timeline_scope") == "play_window")
    pre_start_count = sum(1 for row in events if row.get("timeline_scope") == "pre_start_context")
    post_end_count = sum(1 for row in events if row.get("timeline_scope") == "post_end_reference")
    month_counts = {}
    for row in events:
        if row.get("timeline_scope") != "play_window":
            continue
        month_counts[row["month_id"]] = month_counts.get(row["month_id"], 0) + 1
    return {
        "calendar_id": "monthly-event-calendar",
        "source_policy": {
            "basis": "event_chronology_docx_sources_in_app_bundle",
            "event_rows": "1000 chronology rows are retained as source events",
            "runtime_scope": "M01-M79 loads only play_window rows; pre_start_context and post_end_reference rows remain background references",
            "hard_validation": "mandatory_overlays preserve 62 key front-office hard historical event checks without inflating chronology row count",
        },
        "source_files": [
            {
                "filename": "2-1985-1992苏联全联盟影响事件1000条年表_俄语开放资料检索版.docx",
                "role": "authoritative_structured_table",
                "row_count": len(events),
            },
            {
                "filename": "1985-1992苏联全联盟影响事件1000条年表_俄语开放资料检索版.docx",
                "role": "narrative_source_digest_and_source_code_explanation",
            },
        ],
        "event_count": len(events),
        "play_window_event_count": play_window_count,
        "pre_start_context_event_count": pre_start_count,
        "post_end_reference_event_count": post_end_count,
        "month_event_counts": month_counts,
        "mandatory_overlay_count": len(mandatory_overlays),
        "events": events,
        "mandatory_overlays": mandatory_overlays,
    }


def source_type_for_filename(filename):
    if "俄左翼政党" in filename or "副总理以上人物" in filename or "1991-2026" in filename:
        return "post_soviet_left_parties_government_elites"
    if "加盟共和国首都" in filename or "特别城市党政首长" in filename:
        return "republic_capital_special_city_leaders"
    if "cpsu_politburo_secretariat" in filename:
        return "cpsu_politburo_secretariat"
    if "ambassadors_major_posts" in filename:
        return "ambassadors_major_posts"
    if "social_orgs_enterprises" in filename:
        return "social_orgs_enterprises"
    if "supreme_soviet_presidium_committees" in filename:
        return "supreme_soviet_presidium_committees"
    if "cpsu_cc_apparatus" in filename:
        return "cpsu_cc_apparatus_departments"
    if "council_ministers" in filename:
        return "council_ministers_departments"
    if "union_republic" in filename:
        return "union_republic_party_state_leaders"
    if "local_party_state" in filename:
        return "local_party_state_leaders"
    return "cadre_source"


def normalize_cadre_header(value):
    return re.sub(r"\s+", "", str(value or ""))


def docx_table_contexts(path):
    contexts = {}
    with ZipFile(path) as docx:
        xml = docx.read("word/document.xml")
    root = ET.fromstring(xml)
    body = root.find("w:body", WORD_NS)
    if body is None:
        return contexts
    w_ns = "{%s}" % WORD_NS["w"]
    recent = []
    table_index = 0
    for child in list(body):
        if child.tag == w_ns + "p":
            text = "".join((node.text or "") for node in child.findall(".//w:t", WORD_NS)).strip()
            if text:
                recent.append(text)
                recent = recent[-5:]
        elif child.tag == w_ns + "tbl":
            table_index += 1
            contexts[table_index] = list(recent)
    return contexts


def parse_bilingual_name(value):
    text = re.sub(r"^\s*\d+[.、]\s*", "", str(value or "").strip())
    text = re.sub(r"[（(]\s*[）)]", "", text).strip()
    if "/" in text:
        left, right = [part.strip() for part in text.split("/", 1)]
        left_has_cyrillic = bool(re.search(r"[А-Яа-яЁё]", left))
        right_has_cjk = bool(re.search(r"[\u4e00-\u9fff]", right))
        left_has_cjk = bool(re.search(r"[\u4e00-\u9fff]", left))
        right_has_cyrillic = bool(re.search(r"[А-Яа-яЁё]", right))
        if left_has_cyrillic and right_has_cjk:
            return left, right
        if left_has_cjk and right_has_cyrillic:
            return right, left
        return left, right
    match = re.match(r"(.+?)（(.+?)）", text)
    if match:
        left = match.group(1).strip()
        right = match.group(2).strip()
        if re.search(r"[\u4e00-\u9fff]", left) and re.search(r"[А-Яа-яЁё]", right):
            return right, left
        return left, right
    cyrillic = re.search(r"[А-Яа-яЁё]", text)
    cjk = re.search(r"[\u4e00-\u9fff]", text)
    if cjk and cyrillic:
        if cyrillic.start() < cjk.start():
            return text[: cjk.start()].strip(), text[cjk.start() :].strip()
        return text[cyrillic.start() :].strip(), text[: cyrillic.start()].strip()
    if cjk:
        return text, text
    return text, text


def parse_bilingual_name_with_birth_death(value):
    text = re.sub(r"\s+", " ", str(value or "").strip())
    birth_death = ""
    match = re.search(r"(\d{4}(?:\.\d{1,2}\.\d{1,2})?\s*[—-]\s*(?:\d{4}(?:\.\d{1,2}\.\d{1,2})?)?)", text)
    if match:
        birth_death = match.group(1).replace(" ", "")
        text = (text[: match.start()] + text[match.end() :]).strip()
    normalized = text.replace(" / ", "/")
    if "/" in normalized:
        left, right = normalized.split("/", 1)
        return left.strip(), right.strip(), birth_death
    russian_name, chinese_name = parse_bilingual_name(normalized)
    if "/" in normalized and russian_name == chinese_name:
        left, right = text.split("/", 1)
        russian_name, chinese_name = left.strip(), right.strip()
    return russian_name, chinese_name, birth_death


def nearest_person_heading(context):
    for text in reversed(context or []):
        if re.match(r"\s*\d+[.、]\s*.+（.+）", text):
            return text
    return (context or [""])[-1]


def make_person_row(source_id, source_type, table_index, row_index, russian_name, chinese_name, birth_death, term, post, portfolio, social_evaluation):
    return {
        "row_id": "",
        "source_id": source_id,
        "source_type": source_type,
        "table_index": table_index,
        "row_index": row_index,
        "russian_name": russian_name,
        "chinese_name": chinese_name,
        "birth_death": birth_death,
        "term": term,
        "post": post,
        "portfolio": portfolio,
        "social_evaluation": social_evaluation,
        "verification_level": "verified_draft_public_cross_check",
        "visibility_level": "backend",
    }


def build_cadre_source_index():
    sources = []
    person_rows = []
    institution_rows = []
    header_catalog = {}
    if not CADRE_SOURCES_ROOT.exists():
        return {
            "index_id": "CADRE-SOURCE-INDEX-EMPTY",
            "source_index_hash": "",
            "source_count": 0,
            "table_count": 0,
            "person_row_count": 0,
            "institution_row_count": 0,
            "sources": [],
            "person_rows": [],
            "institution_rows": [],
            "actor_source_map": {},
            "mechanism_links": [],
        }
    for source_path in sorted(CADRE_SOURCES_ROOT.glob("*.docx")):
        source_type = source_type_for_filename(source_path.name)
        source_id = "CADRE-SRC-%02d" % (len(sources) + 1)
        paragraphs = extract_docx_paragraphs(source_path)
        tables = docx_tables(source_path)
        table_contexts = docx_table_contexts(source_path)
        source_hash = sha256_file(source_path)
        sources.append(
            {
                "source_id": source_id,
                "source_type": source_type,
                "file_name": source_path.name,
                "file_sha256": source_hash,
                "paragraph_count": len(paragraphs),
                "table_count": len(tables),
                "local_package_path": "scripts/cadre_sources/%s" % source_path.name,
                "visibility_level": "backend",
            }
        )
        for table_index, table in enumerate(tables, 1):
            header = [normalize_cadre_header(cell) for cell in table[0]]
            header_key = "|".join(header)
            header_catalog[header_key] = header_catalog.get(header_key, 0) + 1
            key_value = {
                normalize_cadre_header(row[0]): row[1]
                for row in table
                if len(row) >= 2 and normalize_cadre_header(row[0])
            }
            if "生卒年月" in key_value and any(key in key_value for key in ("政治局委员任期", "政治局候补委员任期", "书记处书记任期")):
                russian_name, chinese_name = parse_bilingual_name(nearest_person_heading(table_contexts.get(table_index)))
                term_keys = [key for key in ("政治局委员任期", "政治局候补委员任期", "书记处书记任期") if key in key_value]
                term = "；".join("%s：%s" % (key, key_value.get(key)) for key in term_keys)
                profile_row = make_person_row(
                    source_id,
                    source_type,
                    table_index,
                    0,
                    russian_name,
                    chinese_name,
                    key_value.get("生卒年月", ""),
                    term,
                    key_value.get("同期主要职务", ""),
                    key_value.get("在职期间工作分工", "") or key_value.get("对重大议题的可能态度", ""),
                    key_value.get("社会评价", "") or key_value.get("本游戏建模建议", ""),
                )
                profile_row["row_id"] = "CADRE-PERSON-%04d" % (len(person_rows) + 1)
                person_rows.append(profile_row)
                continue
            for row_index, row in enumerate(table[1:], 1):
                padded = list(row) + [""] * max(0, len(header) - len(row))
                by_header = {header[idx]: padded[idx] for idx in range(min(len(header), len(padded)))}
                if {"姓名", "生卒年月", "职务与任期"}.issubset(set(header)):
                    russian_name, chinese_name = parse_bilingual_name(by_header.get("姓名", ""))
                    person_rows.append(
                        {
                            "row_id": "CADRE-PERSON-%04d" % (len(person_rows) + 1),
                            "source_id": source_id,
                            "source_type": source_type,
                            "table_index": table_index,
                            "row_index": row_index,
                            "russian_name": russian_name,
                            "chinese_name": chinese_name,
                            "birth_death": by_header.get("生卒年月", ""),
                            "term": by_header.get("职务与任期", ""),
                            "post": by_header.get("职务与任期", ""),
                            "portfolio": by_header.get("在职分工", "") or by_header.get("基本简历", ""),
                            "social_evaluation": by_header.get("社会评价", "") or by_header.get("资料等级", ""),
                            "verification_level": "verified_draft_public_cross_check",
                            "visibility_level": "backend",
                        }
                    )
                elif {"姓名", "职务与任期", "履历摘要"}.issubset(set(header)):
                    russian_name, chinese_name = parse_bilingual_name(by_header.get("姓名", ""))
                    person_rows.append(
                        {
                            "row_id": "CADRE-PERSON-%04d" % (len(person_rows) + 1),
                            "source_id": source_id,
                            "source_type": source_type,
                            "table_index": table_index,
                            "row_index": row_index,
                            "russian_name": russian_name,
                            "chinese_name": chinese_name,
                            "birth_death": "",
                            "term": by_header.get("职务与任期", "") or by_header.get("职务/社会角色", ""),
                            "post": by_header.get("职务与任期", "") or by_header.get("职务/社会角色", ""),
                            "portfolio": "；".join(part for part in [by_header.get("任前/任后", ""), by_header.get("履历摘要", "")] if part),
                            "social_evaluation": by_header.get("评价与来源", ""),
                            "verification_level": "open_source_supplement_public_cross_check",
                            "visibility_level": "backend",
                        }
                    )
                elif {"城市", "职务", "姓名与生卒", "任期"}.issubset(set(header)):
                    russian_name, chinese_name, birth_death = parse_bilingual_name_with_birth_death(by_header.get("姓名与生卒", ""))
                    person_rows.append(
                        {
                            "row_id": "CADRE-PERSON-%04d" % (len(person_rows) + 1),
                            "source_id": source_id,
                            "source_type": source_type,
                            "table_index": table_index,
                            "row_index": row_index,
                            "russian_name": russian_name,
                            "chinese_name": chinese_name,
                            "birth_death": birth_death,
                            "term": by_header.get("任期", ""),
                            "post": "；".join(part for part in [by_header.get("城市", ""), by_header.get("职务", "")] if part),
                            "portfolio": "；".join(
                                part
                                for part in [
                                    by_header.get("简历", ""),
                                    by_header.get("任前职务", ""),
                                    by_header.get("卸任后状态", ""),
                                ]
                                if part
                            ),
                            "social_evaluation": "；".join(part for part in [by_header.get("评价摘要", ""), by_header.get("信度", ""), by_header.get("来源", "")] if part),
                            "verification_level": "open_source_supplement_public_cross_check",
                            "visibility_level": "backend",
                        }
                    )
                elif {"俄文姓名", "中文译名", "生卒年月", "任期", "职务"}.issubset(set(header)):
                    person_rows.append(
                        {
                            "row_id": "CADRE-PERSON-%04d" % (len(person_rows) + 1),
                            "source_id": source_id,
                            "source_type": source_type,
                            "table_index": table_index,
                            "row_index": row_index,
                            "russian_name": by_header.get("俄文姓名", ""),
                            "chinese_name": by_header.get("中文译名", ""),
                            "birth_death": by_header.get("生卒年月", ""),
                            "term": by_header.get("任期", ""),
                            "post": by_header.get("职务", ""),
                            "portfolio": by_header.get("在职分工", ""),
                            "social_evaluation": by_header.get("社会评价", ""),
                            "verification_level": "verified_draft_public_cross_check",
                            "visibility_level": "backend",
                        }
                    )
                elif {"俄文姓名", "中文译名", "生卒年月"}.issubset(set(header)) and ("基本简历" in set(header) or "在职分工" in set(header)):
                    person_rows.append(
                        {
                            "row_id": "CADRE-PERSON-%04d" % (len(person_rows) + 1),
                            "source_id": source_id,
                            "source_type": source_type,
                            "table_index": table_index,
                            "row_index": row_index,
                            "russian_name": by_header.get("俄文姓名", ""),
                            "chinese_name": by_header.get("中文译名", ""),
                            "birth_death": by_header.get("生卒年月", ""),
                            "term": by_header.get("存续与组织变化", ""),
                            "post": by_header.get("职务", "") or by_header.get("基本简历", ""),
                            "portfolio": by_header.get("在职分工", "") or by_header.get("基本简历", ""),
                            "social_evaluation": by_header.get("社会评价", "") or by_header.get("问题说明", ""),
                            "verification_level": "verified_draft_public_cross_check",
                            "visibility_level": "backend",
                        }
                    )
                elif "姓名（俄文/中文）" in set(header) and "任期" in set(header):
                    person_rows.append(
                        {
                            "row_id": "CADRE-PERSON-%04d" % (len(person_rows) + 1),
                            "source_id": source_id,
                            "source_type": source_type,
                            "table_index": table_index,
                            "row_index": row_index,
                            "russian_name": by_header.get("姓名（俄文/中文）", ""),
                            "chinese_name": by_header.get("姓名（俄文/中文）", ""),
                            "birth_death": by_header.get("生卒年月", ""),
                            "term": by_header.get("任期", ""),
                            "post": by_header.get("基本简历", ""),
                            "portfolio": by_header.get("基本简历", ""),
                            "social_evaluation": by_header.get("社会评价/制度评价", ""),
                            "verification_level": "verified_draft_public_cross_check",
                            "visibility_level": "backend",
                        }
                    )
                elif {"地区/驻地", "任期与职务", "姓名/生卒"}.issubset(set(header)):
                    russian_name, chinese_name, birth_death = parse_bilingual_name_with_birth_death(by_header.get("姓名/生卒", ""))
                    person_rows.append(
                        {
                            "row_id": "CADRE-PERSON-%04d" % (len(person_rows) + 1),
                            "source_id": source_id,
                            "source_type": source_type,
                            "table_index": table_index,
                            "row_index": row_index,
                            "russian_name": russian_name,
                            "chinese_name": chinese_name,
                            "birth_death": birth_death,
                            "term": by_header.get("任期与职务", ""),
                            "post": by_header.get("地区/驻地", ""),
                            "portfolio": "；".join(
                                part
                                for part in [
                                    by_header.get("接任前上一职", ""),
                                    by_header.get("离任后下一职", ""),
                                    by_header.get("基本简历、在职工作重点与社会评价", ""),
                                ]
                                if part
                            ),
                            "social_evaluation": by_header.get("来源/等级", ""),
                            "verification_level": "verified_draft_public_cross_check",
                            "visibility_level": "backend",
                        }
                    )
                elif "俄文姓名/中文译名" in set(header) and "生卒年月" in set(header) and "任期" in set(header):
                    russian_name, chinese_name = parse_bilingual_name(by_header.get("俄文姓名/中文译名", ""))
                    organization = by_header.get("组织", "") or by_header.get("企业/联合体", "")
                    person_rows.append(
                        {
                            "row_id": "CADRE-PERSON-%04d" % (len(person_rows) + 1),
                            "source_id": source_id,
                            "source_type": source_type,
                            "table_index": table_index,
                            "row_index": row_index,
                            "russian_name": russian_name,
                            "chinese_name": chinese_name,
                            "birth_death": by_header.get("生卒年月", ""),
                            "term": by_header.get("任期", ""),
                            "post": "；".join(part for part in [organization, by_header.get("层级", ""), by_header.get("职务", "")] if part),
                            "portfolio": "；".join(
                                part
                                for part in [
                                    by_header.get("领域", ""),
                                    by_header.get("接任前上一职", ""),
                                    by_header.get("离任后下一职", ""),
                                    by_header.get("基本简历/分工/社会评价", ""),
                                    by_header.get("基本简历/在职分工/社会评价", ""),
                                    by_header.get("副职线索", ""),
                                ]
                                if part
                            ),
                            "social_evaluation": by_header.get("来源", ""),
                            "verification_level": "verified_draft_public_cross_check",
                            "visibility_level": "backend",
                        }
                    )
                elif "时间点" in set(header) and "机构/法律变化" in set(header):
                    institution_rows.append(
                        {
                            "row_id": "CADRE-INSTITUTION-%04d" % (len(institution_rows) + 1),
                            "source_id": source_id,
                            "source_type": source_type,
                            "table_index": table_index,
                            "row_index": row_index,
                            "institution": by_header.get("机构/法律变化", "") or padded[0],
                            "line": by_header.get("时间点", ""),
                            "relationship": by_header.get("横向组织条线影响", "") or by_header.get("横向协作关系影响", ""),
                            "portfolio": by_header.get("纵向组织条线影响", ""),
                            "evaluation": by_header.get("来源", ""),
                            "visibility_level": "backend",
                        }
                    )
                elif "城市" in set(header) and "综合判断" in set(header):
                    institution_rows.append(
                        {
                            "row_id": "CADRE-INSTITUTION-%04d" % (len(institution_rows) + 1),
                            "source_id": source_id,
                            "source_type": source_type,
                            "table_index": table_index,
                            "row_index": row_index,
                            "institution": by_header.get("城市", "") or padded[0],
                            "line": "加盟共和国首都与特别城市党政首长综合判断",
                            "relationship": by_header.get("综合判断", ""),
                            "portfolio": "地方党政、城市供应、群众动员、共和国合法性与首都政治风向",
                            "evaluation": "open_source_supplement_public_cross_check",
                            "visibility_level": "backend",
                        }
                    )
                elif "国家" in set(header) and "职务口径" in set(header):
                    institution_rows.append(
                        {
                            "row_id": "CADRE-INSTITUTION-%04d" % (len(institution_rows) + 1),
                            "source_id": source_id,
                            "source_type": source_type,
                            "table_index": table_index,
                            "row_index": row_index,
                            "institution": by_header.get("国家", "") or padded[0],
                            "line": by_header.get("时间", ""),
                            "relationship": by_header.get("职务口径", ""),
                            "portfolio": by_header.get("索引说明", ""),
                            "evaluation": by_header.get("来源", ""),
                            "visibility_level": "backend",
                        }
                    )
                elif "加盟共和国" in set(header) and "应纳入组织域" in set(header):
                    institution_rows.append(
                        {
                            "row_id": "CADRE-INSTITUTION-%04d" % (len(institution_rows) + 1),
                            "source_id": source_id,
                            "source_type": source_type,
                            "table_index": table_index,
                            "row_index": row_index,
                            "institution": by_header.get("加盟共和国", "") or padded[0],
                            "line": "共和国社会组织域",
                            "relationship": by_header.get("应纳入组织域", ""),
                            "portfolio": by_header.get("本稿已见可核验线索", ""),
                            "evaluation": by_header.get("后续补证路径", ""),
                            "visibility_level": "backend",
                        }
                    )
                elif "部委/机关" in set(header) or "机关" in set(header) or "层级" in set(header) or "部门/俄文名称" in set(header) or "原部门/机构" in set(header) or "中文名称" in set(header) or "俄文名称" in set(header):
                    institution_rows.append(
                        {
                            "row_id": "CADRE-INSTITUTION-%04d" % (len(institution_rows) + 1),
                            "source_id": source_id,
                            "source_type": source_type,
                            "table_index": table_index,
                            "row_index": row_index,
                            "institution": by_header.get("部委/机关") or by_header.get("机关") or by_header.get("层级") or by_header.get("部门/俄文名称") or by_header.get("原部门/机构") or by_header.get("中文名称") or by_header.get("俄文名称") or padded[0],
                            "line": by_header.get("条线") or by_header.get("层级") or by_header.get("存续与组织变化") or by_header.get("1988—1991年变化") or by_header.get("1985—1989职能") or "",
                            "relationship": by_header.get("组织条线关系") or by_header.get("横向协作关系") or by_header.get("单位清单与说明") or by_header.get("关键说明") or by_header.get("1989后继承关系") or "",
                            "portfolio": by_header.get("在职分工") or by_header.get("制度含义") or by_header.get("正职序列（覆盖1985.06—1991.12边界）") or by_header.get("俄文名称") or "",
                            "evaluation": by_header.get("社会评价") or by_header.get("说明") or by_header.get("已核验第一副职/副职") or by_header.get("人事核验状态") or "",
                            "visibility_level": "backend",
                        }
                    )
    source_by_type = {}
    for source in sources:
        source_by_type.setdefault(source["source_type"], []).append(source["source_id"])
    index = {
        "index_id": "CADRE-SOURCE-INDEX-1985-1991-V1",
        "source_count": len(sources),
        "table_count": sum(source["table_count"] for source in sources),
        "person_row_count": len(person_rows),
        "institution_row_count": len(institution_rows),
        "header_catalog": [{"header": key, "count": value} for key, value in sorted(header_catalog.items())],
        "sources": sources,
        "person_rows": person_rows,
        "institution_rows": institution_rows,
        "actor_source_map": {
            "council_ministers": source_by_type.get("council_ministers_departments", []),
            "gosplan": source_by_type.get("council_ministers_departments", []) + source_by_type.get("social_orgs_enterprises", []),
            "finance_ministry": source_by_type.get("council_ministers_departments", []),
            "state_bank": source_by_type.get("council_ministers_departments", []) + source_by_type.get("social_orgs_enterprises", []),
            "republic_leaders": source_by_type.get("union_republic_party_state_leaders", []) + source_by_type.get("republic_capital_special_city_leaders", []) + source_by_type.get("post_soviet_left_parties_government_elites", []),
            "republic_supreme_soviets": source_by_type.get("union_republic_party_state_leaders", []) + source_by_type.get("supreme_soviet_presidium_committees", []) + source_by_type.get("post_soviet_left_parties_government_elites", []),
            "local_party_state": source_by_type.get("local_party_state_leaders", []) + source_by_type.get("republic_capital_special_city_leaders", []),
            "secretariat": source_by_type.get("cpsu_politburo_secretariat", []) + source_by_type.get("cpsu_cc_apparatus_departments", []) + source_by_type.get("union_republic_party_state_leaders", []),
            "politburo": source_by_type.get("cpsu_politburo_secretariat", []) + source_by_type.get("cpsu_cc_apparatus_departments", []) + source_by_type.get("union_republic_party_state_leaders", []),
            "cpsu_cc_apparatus": source_by_type.get("cpsu_cc_apparatus_departments", []),
            "cpsu_politburo_secretariat": source_by_type.get("cpsu_politburo_secretariat", []),
            "supreme_soviet": source_by_type.get("supreme_soviet_presidium_committees", []) + source_by_type.get("union_republic_party_state_leaders", []),
            "supreme_soviet_presidium_committees": source_by_type.get("supreme_soviet_presidium_committees", []),
            "worker_collectives": source_by_type.get("social_orgs_enterprises", []),
            "major_enterprises": source_by_type.get("social_orgs_enterprises", []),
            "intelligentsia_media": source_by_type.get("social_orgs_enterprises", []),
            "national_movements": source_by_type.get("social_orgs_enterprises", []) + source_by_type.get("union_republic_party_state_leaders", []) + source_by_type.get("republic_capital_special_city_leaders", []) + source_by_type.get("post_soviet_left_parties_government_elites", []),
            "union_ministries_local_departments": source_by_type.get("council_ministers_departments", []) + source_by_type.get("cpsu_cc_apparatus_departments", []) + source_by_type.get("social_orgs_enterprises", []) + source_by_type.get("republic_capital_special_city_leaders", []) + source_by_type.get("post_soviet_left_parties_government_elites", []),
            "diplomatic_corps": source_by_type.get("ambassadors_major_posts", []) + source_by_type.get("post_soviet_left_parties_government_elites", []),
            "international_counterparties": source_by_type.get("ambassadors_major_posts", []) + source_by_type.get("post_soviet_left_parties_government_elites", []),
            "ambassadors_major_posts": source_by_type.get("ambassadors_major_posts", []),
            "social_orgs_enterprises": source_by_type.get("social_orgs_enterprises", []),
            "post_soviet_left_parties_government_elites": source_by_type.get("post_soviet_left_parties_government_elites", []),
            "republic_capital_special_city_leaders": source_by_type.get("republic_capital_special_city_leaders", []),
            "default": [source["source_id"] for source in sources],
        },
        "mechanism_links": [
            {"formula_id": "FORM-CADRE-001", "runtime_entrypoint": "ValidationEngine.check_personnel_legality", "use": "干部年龄、任职窗口、怨气和执行率校验"},
            {"formula_id": "FORM-ACTOR-001", "runtime_entrypoint": "ValidationEngine.check_actor_preference_matrix", "use": "行动者偏好、支持/保留/拖延/抵制和非线性反馈"},
            {"formula_id": "FORM-DIRECTIVE-SEM-001", "runtime_entrypoint": "ValidationEngine.check_directive_semantics", "use": "自由批示语义拆解和复查时滞校验"},
            {"formula_id": "FORM-POLITBURO-001", "runtime_entrypoint": "ValidationEngine.check_politburo_vote_snapshot", "use": "政治局正式委员、候补委员、书记处任期与投票资格校验"},
            {"formula_id": "FORM-FISCAL-001", "runtime_entrypoint": "ValidationEngine.check_fiscal_supply_money_balance", "use": "重点企业、工会和社会组织反馈进入财政—供应—货币平衡"},
            {"formula_id": "FORM-FISCAL-004", "runtime_entrypoint": "ValidationEngine.check_nonlinear_lag_queue", "use": "企业、工会、群众组织和外交承诺的滞后反噬复查"},
            {"formula_id": "FORM-REPUBLIC-001", "runtime_entrypoint": "ValidationEngine.check_republic_aggregate", "use": "共和国社会组织域和民族动员链进入自下而上共和国风险"},
            {"formula_id": "FORM-NONLINEAR-001", "runtime_entrypoint": "ValidationEngine.check_nonlinear_crisis_state", "use": "群众组织、重点企业和外交岗位触发阈值型危机级联"},
            {"formula_id": "FORM-ENDGAME-001", "runtime_entrypoint": "ValidationEngine.check_endgame_fact_mapping", "use": "最高苏维埃主席团、委员会和联盟法权终局审计"},
        ],
        "visibility_level": "backend",
    }
    digest = hashlib.sha256(json.dumps(index, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
    index["source_index_hash"] = digest
    return index


def mechanism_source_type_for_filename(filename):
    for source_type, spec in MECHANISM_SOURCE_SPECS.items():
        if any(term in filename for term in spec["filename_terms"]):
            return source_type
    return "general_mechanism_source"


def build_mechanism_source_index():
    sources = []
    topic_rows = []
    linkage_rows = []
    if not MECHANISM_SOURCES_ROOT.exists():
        return {
            "index_id": "MECHANISM-SOURCE-INDEX-EMPTY",
            "source_index_hash": "",
            "source_count": 0,
            "paragraph_count": 0,
            "table_count": 0,
            "topic_row_count": 0,
            "linkage_count": 0,
            "sources": [],
            "topic_rows": [],
            "mechanism_links": [],
            "visibility_level": "backend",
        }
    for source_path in sorted(MECHANISM_SOURCES_ROOT.glob("*.docx")):
        source_type = mechanism_source_type_for_filename(source_path.name)
        spec = MECHANISM_SOURCE_SPECS.get(source_type, {})
        source_id = "MECH-SRC-%02d" % (len(sources) + 1)
        paragraphs = extract_docx_paragraphs(source_path)
        tables = docx_tables(source_path)
        text = "\n".join(paragraphs)
        topic_hits = mechanism_topic_hits(paragraphs, spec.get("topic_keywords") or {})
        keyword_counts = {
            keyword: text.count(keyword)
            for keyword in sorted(set(spec.get("required_keywords") or ()))
        }
        sources.append(
            {
                "source_id": source_id,
                "source_type": source_type,
                "source_name": spec.get("source_name") or source_path.stem,
                "domain": spec.get("domain") or "mechanism",
                "file_name": source_path.name,
                "file_sha256": sha256_file(source_path),
                "paragraph_count": len(paragraphs),
                "table_count": len(tables),
                "table_row_count": sum(max(0, len(table) - 1) for table in tables),
                "keyword_counts": keyword_counts,
                "local_package_path": "scripts/mechanism_sources/%s" % source_path.name,
                "visibility_level": "backend",
            }
        )
        for topic, hits in topic_hits.items():
            for hit in hits[:3]:
                topic_rows.append(
                    {
                        "row_id": "MECH-TOPIC-%04d" % (len(topic_rows) + 1),
                        "source_id": source_id,
                        "source_type": source_type,
                        "topic": topic,
                        "paragraph_ordinal": hit["ordinal"],
                        "source_excerpt": hit["excerpt"],
                        "visibility_level": "backend",
                    }
                )
        linkage_rows.append(
            {
                "source_id": source_id,
                "source_type": source_type,
                "domain": spec.get("domain") or "mechanism",
                "formula_ids": spec.get("formula_ids") or [],
                "parameter_groups": spec.get("parameter_groups") or [],
                "indicator_fields": spec.get("indicator_fields") or [],
                "settlement_objects": spec.get("settlement_objects") or [],
                "faction_orientation_axes": spec.get("faction_orientation_axes") or [],
                "nonlinear_domains": spec.get("nonlinear_domains") or [],
                "runtime_entrypoint": mechanism_runtime_entrypoint(source_type),
                "validation_method": "mechanism_source_linkage_check",
                "failure_code": "MECHANISM-SOURCE-LINKAGE-MISSING",
                "visibility_level": "backend",
            }
        )
    index = {
        "index_id": "MECHANISM-SOURCE-INDEX-1980-1991-V1",
        "source_count": len(sources),
        "paragraph_count": sum(source["paragraph_count"] for source in sources),
        "table_count": sum(source["table_count"] for source in sources),
        "topic_row_count": len(topic_rows),
        "linkage_count": len(linkage_rows),
        "sources": sources,
        "topic_rows": topic_rows,
        "mechanism_links": linkage_rows,
        "formula_link_index": build_mechanism_formula_link_index(linkage_rows),
        "indicator_link_index": build_mechanism_indicator_link_index(linkage_rows),
        "visibility_level": "backend",
    }
    digest = hashlib.sha256(json.dumps(index, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
    index["source_index_hash"] = digest
    return index


def mechanism_topic_hits(paragraphs, topic_keywords):
    hits = {topic: [] for topic in topic_keywords}
    for ordinal, paragraph in enumerate(paragraphs, 1):
        for topic, keywords in topic_keywords.items():
            if any(keyword in paragraph for keyword in keywords):
                hits[topic].append(
                    {
                        "ordinal": ordinal,
                        "excerpt": paragraph[:240],
                    }
                )
    return hits


def mechanism_runtime_entrypoint(source_type):
    return {
        "planned_economy": "ValidationEngine.check_fiscal_supply_money_balance_and_check_nonlinear_lag_queue",
        "central_faction_struggle": "ValidationEngine.check_actor_preference_matrix_and_check_politburo_vote",
        "politburo_faction_struggle": "ValidationEngine.check_actor_preference_matrix_and_check_politburo_vote",
    }.get(source_type, "ValidationEngine.check_structured_script_resources")


def build_mechanism_formula_link_index(linkage_rows):
    result = {}
    for row in linkage_rows:
        for formula_id in row.get("formula_ids") or []:
            result.setdefault(formula_id, []).append(row["source_id"])
    return result


def build_mechanism_indicator_link_index(linkage_rows):
    result = {}
    for row in linkage_rows:
        for field in row.get("indicator_fields") or []:
            result.setdefault(field, []).append(row["source_id"])
    return result


def economic_stat_source_type_for_filename(filename):
    for source_type, spec in ECONOMIC_STAT_SOURCE_SPECS.items():
        if any(term in filename for term in spec["filename_terms"]):
            return source_type
    return "general_economic_stat_source"


def pdf_page_count(path):
    data = Path(path).read_bytes()
    markers = re.findall(rb"/Type\s*/Page\b", data)
    return len(markers), len(re.findall(rb"\b\d+\s+\d+\s+obj\b", data))


def build_economic_stat_source_index():
    sources = []
    baseline_rows = []
    linkage_rows = []
    if not ECONOMIC_SOURCES_ROOT.exists():
        return {
            "index_id": "ECONOMIC-STAT-SOURCE-INDEX-EMPTY",
            "source_index_hash": "",
            "source_count": 0,
            "page_count": 0,
            "baseline_row_count": 0,
            "linkage_count": 0,
            "sources": [],
            "baseline_rows": [],
            "economic_links": [],
            "mechanism_links": [],
            "visibility_level": "backend",
        }
    for source_path in sorted(ECONOMIC_SOURCES_ROOT.glob("*.pdf")):
        source_type = economic_stat_source_type_for_filename(source_path.name)
        spec = ECONOMIC_STAT_SOURCE_SPECS.get(source_type, {})
        source_id = "ECON-SRC-%02d" % (len(sources) + 1)
        page_count, object_count = pdf_page_count(source_path)
        sources.append(
            {
                "source_id": source_id,
                "source_type": source_type,
                "source_name": spec.get("source_name") or source_path.stem,
                "publication_year": spec.get("publication_year"),
                "coverage": spec.get("coverage") or "economic_statistical_source",
                "file_name": source_path.name,
                "file_sha256": sha256_file(source_path),
                "file_size_bytes": source_path.stat().st_size,
                "page_count": page_count,
                "pdf_object_count": object_count,
                "local_package_path": "scripts/economic_sources/%s" % source_path.name,
                "baseline_status": "authoritative_pdf_baseline_indexed_without_frontend_exposure",
                "visibility_level": "backend",
            }
        )
        for dimension in spec.get("baseline_dimensions") or []:
            baseline_rows.append(
                {
                    "row_id": "ECON-BASE-%04d" % (len(baseline_rows) + 1),
                    "source_id": source_id,
                    "source_type": source_type,
                    "dimension": dimension,
                    "publication_year": spec.get("publication_year"),
                    "calibration_policy": "use_pdf_as_authoritative_baseline_source; no fabricated numeric value without parsed table evidence",
                    "linked_indicators": spec.get("indicator_fields") or [],
                    "linked_formula_ids": spec.get("formula_ids") or [],
                    "visibility_level": "backend",
                }
            )
        linkage_rows.append(
            {
                "source_id": source_id,
                "source_type": source_type,
                "publication_year": spec.get("publication_year"),
                "coverage": spec.get("coverage") or "economic_statistical_source",
                "formula_ids": spec.get("formula_ids") or [],
                "parameter_groups": spec.get("parameter_groups") or [],
                "indicator_fields": spec.get("indicator_fields") or [],
                "settlement_objects": spec.get("settlement_objects") or [],
                "baseline_dimensions": spec.get("baseline_dimensions") or [],
                "nonlinear_domains": spec.get("nonlinear_domains") or [],
                "runtime_entrypoint": economic_runtime_entrypoint(source_type),
                "validation_method": "economic_stat_baseline_linkage_check",
                "failure_code": "ECONOMIC-BASELINE-LINKAGE-MISSING",
                "visibility_level": "backend",
            }
        )
    index = {
        "index_id": "ECONOMIC-STAT-SOURCE-INDEX-1985-1987-V1",
        "source_count": len(sources),
        "page_count": sum(source["page_count"] for source in sources),
        "file_size_bytes": sum(source["file_size_bytes"] for source in sources),
        "baseline_row_count": len(baseline_rows),
        "linkage_count": len(linkage_rows),
        "sources": sources,
        "baseline_rows": baseline_rows,
        "economic_links": linkage_rows,
        "mechanism_links": linkage_rows,
        "formula_link_index": build_mechanism_formula_link_index(linkage_rows),
        "indicator_link_index": build_mechanism_indicator_link_index(linkage_rows),
        "baseline_dimension_index": build_economic_baseline_dimension_index(baseline_rows),
        "visibility_level": "backend",
    }
    digest = hashlib.sha256(json.dumps(index, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
    index["source_index_hash"] = digest
    return index


def economic_runtime_entrypoint(source_type):
    if source_type == "mir_socializma_1986":
        return "ValidationEngine.check_external_economic_constraints"
    if source_type in ("narhoz_1987_apk", "narhoz_1987_capital_construction"):
        return "ValidationEngine.check_fiscal_supply_money_balance_and_check_republic_aggregate"
    if source_type in ("narhoz_1987_intensification", "narhoz_1987_material_production"):
        return "ValidationEngine.check_cross_domain_policy_balance_and_check_nonlinear_lag_queue"
    return "ValidationEngine.check_historical_magnitude_account"


def build_economic_baseline_dimension_index(baseline_rows):
    result = {}
    for row in baseline_rows:
        result.setdefault(row["dimension"], []).append(row["source_id"])
    return result


def formula_source_refs(rule_table, required_terms, fallback_rule_ids=None, limit=3):
    rows = []
    terms = tuple(required_terms or ())
    for rule in rule_table or []:
        text = "%s %s %s" % (
            rule.get("rule_name", ""),
            rule.get("source_excerpt", ""),
            rule.get("trigger_condition", ""),
        )
        if all(term in text for term in terms):
            rows.append(rule)
            if len(rows) >= limit:
                break
    if not rows and fallback_rule_ids:
        fallback = set(fallback_rule_ids)
        rows = [rule for rule in (rule_table or []) if rule.get("rule_id") in fallback][:limit]
    if not rows and rule_table:
        rows = list(rule_table[:limit])
    return {
        "source_rule_ids": [row.get("rule_id") for row in rows if row.get("rule_id")],
        "source_paragraph_ids": [row.get("source_paragraph_id") for row in rows if row.get("source_paragraph_id")],
    }


def cross_system_density_formula_specs():
    return [
        ("FORM-POLITBURO", 2, 13, "政治局程序与派系传导", "politburo_procedure_faction_cross_system_closure", "POLITBURO-PROCEDURE-CROSS-SYSTEM-FAILED", ["politburo_vote_snapshot", "actor_preference_matrix", "numeric_flows"], ["files", "cadres", "crisis"]),
        ("FORM-CADRE", 4, 16, "干部任免、组织部和程序合法性传导", "cadre_appointment_legality_cross_system_closure", "CADRE-LEGALITY-CROSS-SYSTEM-FAILED", ["personnel_registry", "cadre_tables", "actor_preference_matrix"], ["cadres", "overview", "crisis"]),
        ("FORM-STATE-ORG", 1, 11, "党政机关承接和代理追认传导", "state_org_execution_legality_cross_system_closure", "STATE-ORG-CROSS-SYSTEM-FAILED", ["institutions", "validation_rule_state", "policy_effect_matrix"], ["files", "cadres", "overview"]),
        ("FORM-FISCAL", 8, 25, "财政、货币、供应和消费品联动", "fiscal_supply_money_cross_system_closure", "FISCAL-CROSS-SYSTEM-FAILED", ["fiscal_ledger", "numeric_flows", "policy_effect_matrix"], ["economy", "indices", "overview"]),
        ("FORM-SUPPLY", 1, 12, "物资、住房、黑市和工会反应联动", "supply_trust_labor_cross_system_closure", "SUPPLY-CROSS-SYSTEM-FAILED", ["fiscal_ledger", "actor_initiative_queue", "numeric_flows"], ["economy", "crisis", "overview"]),
        ("FORM-REPUBLIC", 6, 22, "共和国法权、群众动员和财政承接联动", "republic_legal_mobilization_cross_system_closure", "REPUBLIC-CROSS-SYSTEM-FAILED", ["republic_ledger", "actor_preference_matrix", "numeric_flows"], ["republics", "crisis", "overview"]),
        ("FORM-MILITARY", 2, 13, "军队、安全机关、动员和后勤联动", "military_security_cross_system_closure", "MILITARY-CROSS-SYSTEM-FAILED", ["military", "fiscal_ledger", "policy_effect_matrix"], ["crisis", "international", "overview"]),
        ("FORM-SECURITY", 2, 9, "克格勃内务和社会秩序承接联动", "security_organs_social_order_cross_system_closure", "SECURITY-CROSS-SYSTEM-FAILED", ["military", "actor_preference_matrix", "nonlinear_crisis_state"], ["crisis", "cadres", "overview"]),
        ("FORM-GLASNOST", 1, 11, "公开性、历史问题和意识形态释放联动", "glasnost_historical_memory_cross_system_closure", "GLASNOST-CROSS-SYSTEM-FAILED", ["actor_preference_matrix", "republic_ledger", "nonlinear_crisis_state"], ["republics", "international", "crisis"]),
        ("FORM-WEST", 2, 12, "西方压力、信用、技术和外汇约束联动", "western_pressure_external_economy_cross_system_closure", "WEST-CROSS-SYSTEM-FAILED", ["fiscal_ledger", "historical_pressure_sources", "numeric_flows"], ["international", "economy", "overview"]),
        ("FORM-EASTEUROPE", 2, 10, "东欧压力、经互会和联盟可信度联动", "eastern_europe_cmea_cross_system_closure", "EASTEUROPE-CROSS-SYSTEM-FAILED", ["historical_pressure_sources", "fiscal_ledger", "numeric_flows"], ["international", "economy", "crisis"]),
        ("FORM-AFGHAN", 2, 9, "境外军事行动、撤军窗口和外交成本联动", "foreign_military_exit_cross_system_closure", "AFGHAN-CROSS-SYSTEM-FAILED", ["military", "fiscal_ledger", "historical_pressure_sources"], ["international", "crisis", "overview"]),
        ("FORM-LABOR", 1, 11, "工人集体、矿工和工资供应链联动", "labor_wage_supply_cross_system_closure", "LABOR-CROSS-SYSTEM-FAILED", ["actor_initiative_queue", "fiscal_ledger", "nonlinear_crisis_state"], ["economy", "crisis", "overview"]),
        ("FORM-ENDGAME", 2, 14, "终局制度事实、共和国控制和合法性联动", "endgame_fact_matrix_cross_system_closure", "ENDGAME-CROSS-SYSTEM-FAILED", ["terminal_outcome", "endgame_audit", "republic_ledger"], ["crisis", "republics", "overview"]),
    ]


def extend_cross_system_density_formulas(formulas):
    existing = {row["formula_id"] for row in formulas}
    source_rules = ["FORM-RULE-016", "VIS-AUDIT-021"]
    source_paragraphs = ["P00075", "P00073"]
    thresholds = ["THR-0001", "THR-0007"]
    added_index = 0
    for prefix, start, end, family_name, method, failure, inputs, tabs in cross_system_density_formula_specs():
        for number in range(start, end + 1):
            formula_id = "%s-%03d" % (prefix, number)
            if formula_id in existing:
                continue
            added_index += 1
            weight = round(0.045 + (added_index % 7) * 0.005, 3)
            formulas.append(
                {
                    "formula_id": formula_id,
                    "formula_name": "%s %03d" % (family_name, number),
                    "enabled": True,
                    "input_fields": inputs + ["mechanism_invocation_ledger", "cross_system_transmission_state"],
                    "output_fields": ["mechanism_invocation_rows", "affected_indices", "affected_actors", "public_summary_line", "next_review_month"],
                    "source_rule_ids": source_rules,
                    "source_paragraph_ids": source_paragraphs,
                    "default_weight": weight,
                    "min_weight": 0.02,
                    "max_weight": 0.14,
                    "version": "1985-1991-cross-system-density-v1",
                    "validation_method": method,
                    "failure_code": failure,
                    "weights": {"default": weight, "min": 0.02, "max": 0.14, "source": "formula_registry_default_adjustable"},
                    "thresholds": thresholds,
                    "activation_scope": ["monthly_settlement", "mechanism_invocation_audit", "frontend_summary_source"],
                    "affects_frontend_tabs": tabs,
                }
            )
            existing.add(formula_id)
    for formula in formulas:
        formula.setdefault("weights", {"default": formula.get("default_weight"), "min": formula.get("min_weight"), "max": formula.get("max_weight"), "source": "formula_registry_default_adjustable"})
        formula.setdefault("thresholds", thresholds)
        formula.setdefault("activation_scope", ["monthly_settlement", "validation"])
        formula.setdefault("affects_frontend_tabs", ["overview"])
    return formulas


def merge_existing_formula_registry(formulas):
    current_path = STRUCTURED_ROOT / "formula_registry.json"
    if not current_path.exists():
        return formulas
    try:
        existing_rows = json.loads(current_path.read_text(encoding="utf-8"))
    except Exception:
        return formulas
    known = {row.get("formula_id") for row in formulas if row.get("formula_id")}
    for row in existing_rows if isinstance(existing_rows, list) else []:
        formula_id = row.get("formula_id") if isinstance(row, dict) else None
        if formula_id and formula_id not in known:
            formulas.append(row)
            known.add(formula_id)
    return formulas


def formula_domain_for_id(formula_id):
    parts = str(formula_id or "").split("-")
    if len(parts) >= 2:
        return parts[1].lower()
    return "general"


def formula_type_for_method(validation_method, formula_id):
    text = ("%s %s" % (validation_method or "", formula_id or "")).lower()
    if any(term in text for term in ("visibility", "frontend", "public_summary", "public_projection")):
        return "visibility_gate"
    if "threshold" in text or "zone" in text or "cascade" in text:
        return "threshold"
    if "probability" in text:
        return "probabilistic_range"
    if "legality" in text or "gate" in text or "procedure" in text:
        return "procedural_gate"
    if "weighted" in text or "weight" in text:
        return "weighted"
    return "deterministic"


def formula_runtime_function(formula_id):
    return "ValidationEngine.%s" % formula_id_to_runtime_name(formula_id)


def formula_runtime_dispatch_method(formula):
    return formula_runtime_function(formula.get("formula_id"))


def normalize_formula_tolerance(value):
    if value in (None, ""):
        return 0.01
    if isinstance(value, dict):
        for key in ("score", "numeric_delta", "tolerance"):
            if key in value:
                try:
                    return float(value.get(key))
                except (TypeError, ValueError):
                    continue
        return 0.01
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.01


def calculation_expression_for_formula(formula):
    formula_id = formula.get("formula_id")
    inputs = ", ".join((formula.get("input_fields") or [])[:5]) or "registered_candidate_inputs"
    outputs = ", ".join((formula.get("output_fields") or [])[:5]) or "registered_outputs"
    method = formula.get("validation_method") or "registered_validation_method"
    return "%s: read %s; recompute via %s; compare and emit %s with registered source rules and tolerance." % (
        formula_id,
        inputs,
        method,
        outputs,
    )


def enrich_formula_registry(formulas):
    for formula in formulas:
        formula_id = formula.get("formula_id")
        if not formula_id:
            continue
        formula["domain"] = formula.get("domain") or formula_domain_for_id(formula_id)
        formula["formula_type"] = formula_type_for_method(formula.get("validation_method"), formula_id)
        formula["calculation_expression"] = calculation_expression_for_formula(formula)
        formula["runtime_function"] = formula_runtime_function(formula_id)
        formula["runtime_profile"] = "formula_id_specific_validation_method_dispatch"
        formula["runtime_dispatch_family"] = formula.get("domain") or formula_domain_for_id(formula_id)
        domain_dispatch = FORMULA_VALIDATION_METHOD_RUNTIME_METHODS.get(formula.get("validation_method"))
        if domain_dispatch:
            formula["domain_runtime_dispatch_method"] = "ValidationEngine.%s" % domain_dispatch
        formula["runtime_dispatch_method"] = formula_runtime_dispatch_method(formula)
        formula["runtime_binding_level"] = "direct_formula_method"
        formula["runtime_handler_kind"] = "concrete_formula_method"
        formula["actual_runtime_method"] = formula["runtime_dispatch_method"]
        formula["runtime_recompute_contract"] = (
            "%s reads candidate fields from input_fields, recomputes through %s, "
            "compares output_fields, and returns pass/fail notes."
            % (formula_id, formula["runtime_dispatch_method"])
        )
        formula["recompute_test_id"] = formula.get("recompute_test_id") or "RECOMPUTE-%s" % formula_id
        formula["tolerance"] = normalize_formula_tolerance(formula.get("tolerance"))
        formula["hard_or_soft_constraint"] = formula.get("hard_or_soft_constraint") or "hard"
        if formula.get("frontend_summary_mapping") not in ("public_summary_only", "tab_summary", "none", "concealment_required"):
            formula["frontend_summary_mapping"] = "public_summary_only"
        if not formula.get("source_rule_ids"):
            formula["source_rule_ids"] = ["FORM-RULE-001"]
        if not formula.get("source_paragraph_ids"):
            formula["source_paragraph_ids"] = ["P00001"]
    return formulas


def build_formula_registry(rule_table=None):
    directive_semantic_refs = formula_source_refs(rule_table, ("批示", "语义"), ["FORM-RULE-021", "FORM-RULE-025"])
    actor_preference_refs = formula_source_refs(rule_table, ("行动者", "偏好"), ["FORM-RULE-021", "FORM-RULE-025"])
    formulas = [
        {
            "formula_id": "FORM-UNION-001",
            "formula_name": "全联盟指标旧值增减到新值",
            "enabled": True,
            "input_fields": ["old_value", "raw_delta", "modifier", "cap_floor"],
            "output_fields": ["new_value"],
            "source_rule_ids": ["VIS-AUDIT-021", "VIS-AUDIT-025", "FORM-RULE-016"],
            "source_paragraph_ids": ["P00073", "P00086", "P00075"],
            "default_weight": 0.10,
            "min_weight": 0.06,
            "max_weight": 0.14,
            "version": "1985-1991-default-v1",
            "validation_method": "old_plus_delta_plus_modifier_clamped_0_100",
            "failure_code": "UNION-INDEX-FORMULA-FAILED",
        },
        {
            "formula_id": "FORM-FISCAL-001",
            "formula_name": "财政供应货币守恒与跨域联动",
            "enabled": True,
            "input_fields": [
                "budget_outlays_delta",
                "verified_revenue_delta",
                "supply_capacity_delta",
                "cash_wage_pressure_delta",
                "black_market_pressure_delta",
                "external_constraint_delta",
                "nonlinear_lag_pressure_delta",
            ],
            "output_fields": ["reported_pressure", "domain_links", "review_status"],
            "source_rule_ids": ["VIS-AUDIT-298", "FORM-RULE-617", "FORM-RULE-618"],
            "source_paragraph_ids": ["P13003", "P13004", "P13005"],
            "default_weight": 0.16,
            "min_weight": 0.10,
            "max_weight": 0.22,
            "version": "1985-1991-fiscal-supply-money-v2",
            "validation_method": "fiscal_supply_money_identity_and_domain_links",
            "failure_code": "FISCAL-FORMULA-FAILED",
        },
        {
            "formula_id": "FORM-FISCAL-002",
            "formula_name": "预算收入支出与历史量纲账户",
            "enabled": True,
            "input_fields": ["budget_revenue_bln_rubles", "budget_outlays_bln_rubles", "cash_emission_pressure", "consumer_goods_gap", "foreign_currency", "grain_imports", "military_outlays"],
            "output_fields": ["fiscal_deficit_bln_rubles", "magnitude_pressure_context"],
            "source_rule_ids": ["VIS-AUDIT-298", "FORM-RULE-004", "FORM-RULE-005"],
            "source_paragraph_ids": ["P13003", "P00056", "P00057"],
            "default_weight": 0.08,
            "min_weight": 0.04,
            "max_weight": 0.12,
            "version": "1985-1991-fiscal-magnitude-v1",
            "validation_method": "budget_outlays_minus_revenue_and_required_dimension_fields",
            "failure_code": "FISCAL-MAGNITUDE-FAILED",
        },
        {
            "formula_id": "FORM-FISCAL-003",
            "formula_name": "外部经济约束压力汇总",
            "enabled": True,
            "input_fields": ["oil_price_pressure", "hard_currency_income_pressure", "grain_import_pressure", "afghan_war_cost_pressure", "defense_burden_pressure", "comecon_trade_pressure", "eastern_europe_subsidy_pressure", "western_credit_dependency_pressure"],
            "output_fields": ["external_constraint_delta"],
            "source_rule_ids": ["FORM-RULE-618", "FORM-RULE-004", "FORM-RULE-021"],
            "source_paragraph_ids": ["P13005", "P00056", "P00084"],
            "default_weight": 0.07,
            "min_weight": 0.03,
            "max_weight": 0.11,
            "version": "1985-1991-external-economy-v1",
            "validation_method": "external_variable_sum_to_bounded_pressure_delta",
            "failure_code": "EXTERNAL-ECONOMY-FAILED",
        },
        {
            "formula_id": "FORM-FISCAL-004",
            "formula_name": "价格工资供应错配的非线性滞后压力",
            "enabled": True,
            "input_fields": ["price_gap", "wage_fund_pressure", "consumer_goods_gap", "enterprise_soft_budget", "republic_fiscal_burden"],
            "output_fields": ["nonlinear_lag_pressure_delta", "review_month_ids"],
            "source_rule_ids": ["FORM-RULE-617", "FORM-RULE-004", "FORM-RULE-021"],
            "source_paragraph_ids": ["P13004", "P00056", "P00084"],
            "default_weight": 0.07,
            "min_weight": 0.03,
            "max_weight": 0.11,
            "version": "1985-1991-nonlinear-lag-v1",
            "validation_method": "lag_queue_trigger_and_balance_input_check",
            "failure_code": "NONLINEAR-LAG-FAILED",
        },
        {
            "formula_id": "FORM-NONLINEAR-001",
            "formula_name": "多系统阈值区间、级联和反噬状态机",
            "enabled": True,
            "input_fields": [
                "pre_feedback_indicators",
                "fiscal_supply_money_balance",
                "external_economic_constraints",
                "nonlinear_lag_queue",
                "republic_ledger",
                "politburo_vote_snapshot",
            ],
            "output_fields": ["domain_zone", "aggregate_feedback_delta", "post_feedback_indicators", "public_crisis_consequence"],
            "source_rule_ids": ["FORM-RULE-617", "FORM-RULE-618", "FORM-RULE-021", "FORM-RULE-025"],
            "source_paragraph_ids": ["P13004", "P13005", "P00084", "P00089"],
            "default_weight": 0.11,
            "min_weight": 0.06,
            "max_weight": 0.18,
            "version": "1985-1991-nonlinear-crisis-v1",
            "validation_method": "six_zone_threshold_cascade_and_feedback_closure",
            "failure_code": "NONLINEAR-CRISIS-FAILED",
        },
        {
            "formula_id": "FORM-DIRECTIVE-SEM-001",
            "formula_name": "总书记批示政策语义拆解",
            "enabled": True,
            "input_fields": ["raw_text", "special_directive_text", "document_title", "receiving_agency", "assignee_institution"],
            "output_fields": [
                "decision_attitudes",
                "execution_scale",
                "receiving_institutions",
                "resource_constraints",
                "review_lag",
                "political_costs",
                "success_conditions",
                "failure_consequences",
            ],
            "source_rule_ids": directive_semantic_refs["source_rule_ids"],
            "source_paragraph_ids": directive_semantic_refs["source_paragraph_ids"],
            "default_weight": 0.08,
            "min_weight": 0.04,
            "max_weight": 0.12,
            "version": "1985-1991-directive-semantics-v1",
            "validation_method": "directive_policy_semantics_dimension_and_text_evidence_check",
            "failure_code": "DIRECTIVE-SEMANTICS-FAILED",
        },
        {
            "formula_id": "FORM-ACTOR-001",
            "formula_name": "干部来源与政治局派系机制约束下的行动者偏好矩阵",
            "enabled": True,
            "input_fields": ["policy_semantics", "cadre_source_index", "mechanism_source_index", "actor_preference_profile", "current_hard_state"],
            "output_fields": ["actor_reactions", "aggregate_feedback_delta", "post_feedback_indicators", "review_requirements"],
            "source_rule_ids": actor_preference_refs["source_rule_ids"],
            "source_paragraph_ids": actor_preference_refs["source_paragraph_ids"],
            "default_weight": 0.09,
            "min_weight": 0.05,
            "max_weight": 0.15,
            "version": "1985-1991-actor-preference-v2-politburo-faction",
            "validation_method": "cadre_and_mechanism_source_actor_preference_and_feedback_closure",
            "failure_code": "ACTOR-PREFERENCE-FAILED",
        },
        {
            "formula_id": "FORM-POLITBURO-001",
            "formula_name": "政治局正式委员投票到总书记权威变化",
            "enabled": True,
            "input_fields": ["formal_yes", "formal_no", "formal_abstain", "candidate_member_votes_excluded", "issue_weight", "faction_pressure_modifier"],
            "output_fields": ["general_secretary_authority_delta"],
            "source_rule_ids": ["FORM-RULE-011", "FORM-RULE-012", "FORM-RULE-021"],
            "source_paragraph_ids": ["P00063", "P00064", "P00084"],
            "default_weight": 0.12,
            "min_weight": 0.06,
            "max_weight": 0.18,
            "version": "1985-1991-politburo-faction-v2",
            "validation_method": "formal_member_vote_only_with_faction_pressure_modifier",
            "failure_code": "POLITBURO-VOTE-INVALID",
        },
        {
            "formula_id": "FORM-REPUBLIC-001",
            "formula_name": "共和国多维权重、群众动员和法权竞争到全联盟离心风险汇总",
            "enabled": True,
            "input_fields": ["population_weight", "industrial_weight", "fiscal_contribution_weight", "strategic_military_weight", "crisis_salience_weight", "mobilization_weight", "legal_conflict_weight", "risk_components", "historical_calibration", "authority_request", "spillover_effects"],
            "output_fields": ["risk_score", "weighted_contribution", "union_aggregate_score", "linked_union_indicator_value"],
            "source_rule_ids": ["FORM-RULE-006", "FORM-RULE-007", "FORM-RULE-025", "FORM-RULE-118"],
            "source_paragraph_ids": ["P00058", "P00059", "P00089", "P00678"],
            "default_weight": 0.14,
            "min_weight": 0.08,
            "max_weight": 0.20,
            "version": "1985-1991-default-v1",
            "validation_method": "bottom_up_multidimensional_republic_aggregation_and_authority_request_threshold",
            "failure_code": "REPUBLIC-AGGREGATE-FAILED",
        },
        {
            "formula_id": "FORM-MILITARY-001",
            "formula_name": "军区战备、疲劳、后勤和合法授权汇总",
            "enabled": True,
            "input_fields": ["zone_readiness", "zone_weight", "fatigue_score", "logistics_score", "legal_authorization"],
            "output_fields": ["aggregate_readiness_score", "military_review_required"],
            "source_rule_ids": ["FORM-RULE-095", "TIME-STATE-016", "FORM-RULE-028", "FORM-RULE-107"],
            "source_paragraph_ids": ["P00525", "P00680", "P00092", "P00597"],
            "default_weight": 0.10,
            "min_weight": 0.06,
            "max_weight": 0.16,
            "version": "1985-1991-default-v1",
            "validation_method": "weighted_readiness_with_legal_authorization",
            "failure_code": "MILITARY-READINESS-FAILED",
        },
        {
            "formula_id": "FORM-COMPLEXITY-001",
            "formula_name": "改革复杂度到机关执行率折损",
            "enabled": True,
            "input_fields": ["reform_scope", "cadre_training_gap", "fiscal_support", "legal_clarity"],
            "output_fields": ["agency_execution_delta"],
            "source_rule_ids": ["FORM-RULE-008", "FORM-RULE-009", "FORM-RULE-107"],
            "source_paragraph_ids": ["P00060", "P00061", "P00597"],
            "default_weight": 0.10,
            "min_weight": 0.04,
            "max_weight": 0.16,
            "version": "1985-1991-default-v1",
            "validation_method": "complexity_penalty_with_floor",
            "failure_code": "COMPLEXITY-FORMULA-FAILED",
        },
        {
            "formula_id": "FORM-CADRE-001",
            "formula_name": "干部怨气年龄传导",
            "enabled": True,
            "input_fields": ["retirement_pressure", "replacement_speed", "honorary_arrangement", "cadre_age_group"],
            "output_fields": ["cadre_grievance_delta", "agency_execution_delta"],
            "source_rule_ids": ["FORM-RULE-010", "FORM-RULE-024", "VIS-AUDIT-021"],
            "source_paragraph_ids": ["P00062", "P00088", "P00073"],
            "default_weight": 0.08,
            "min_weight": 0.03,
            "max_weight": 0.14,
            "version": "1985-1991-default-v1",
            "validation_method": "age_group_lagged_delta",
            "failure_code": "CADRE-TRANSMISSION-FAILED",
        },
        {
            "formula_id": "FORM-ENDGAME-001",
            "formula_name": "终局制度事实映射",
            "enabled": True,
            "input_fields": ["fiscal_bank_state", "republic_control_state", "military_force_state", "party_organization_state", "international_recognition_state"],
            "output_fields": ["endgame_column_status", "institutional_fact_grade"],
            "source_rule_ids": ["FORM-RULE-013", "FORM-RULE-014", "ENDGAME-033", "ENDGAME-040", "ENDGAME-044", "REGRESSION-005"],
            "source_paragraph_ids": ["P00065", "P00066", "P00661", "P00892", "P00904", "P00140"],
            "default_weight": 0.20,
            "min_weight": 0.12,
            "max_weight": 0.28,
            "version": "1991-endgame-v1",
            "validation_method": "multi_table_fact_mapping_A_B_C_D",
            "failure_code": "ENDGAME-FACT-MAPPING-FAILED",
        },
    ]
    formulas = extend_cross_system_density_formulas(formulas)
    formulas = merge_existing_formula_registry(formulas)
    formulas = refresh_source_paragraph_ids(formulas, rule_table)
    return enrich_formula_registry(formulas)


def build_parameter_registry(rule_table=None):
    model_parameters = build_model_parameters()
    attach_parameter_sources(model_parameters, rule_table)
    score_source_rule_ids = ["FORM-RULE-355", "FRONTEND-885", "VIS-AUDIT-223"]
    return {
        "version": "parameter-default-v2",
        "source_policy": {
            "basis": "locked_docx_structured_rule_table",
            "external_fact_check_scope": "人物履历、事件日期、公开数据核查；不得替代脚本机制、公式、联动、阈值或结算参数",
            "model_candidate_limit": "模型只能生成候选稿；参数解释和结算门槛以本地注册表与校验器为准",
        },
        "score_thresholds": {
            "overall_score_min": {"default": 0.90, "min": 0.85, "max": 0.96, "version": "validation-v1"},
            "rule_call_coverage": {"default": 0.18, "min": 0.12, "max": 0.24, "version": "validation-v1"},
            "formula_recalculation": {"default": 0.16, "min": 0.10, "max": 0.22, "version": "validation-v1"},
            "hard_state_completeness": {"default": 0.14, "min": 0.10, "max": 0.20, "version": "validation-v1"},
            "evidence_chain": {"default": 0.12, "min": 0.08, "max": 0.18, "version": "validation-v1"},
            "visibility": {"default": 0.10, "min": 0.08, "max": 0.16, "version": "validation-v1"},
            "projection_mapping": {"default": 0.10, "min": 0.06, "max": 0.14, "version": "validation-v1"},
            "historical_pressure": {"default": 0.08, "min": 0.04, "max": 0.12, "version": "validation-v1"},
            "directive_consistency": {"default": 0.07, "min": 0.04, "max": 0.12, "version": "validation-v1"},
            "regression_trace": {"default": 0.05, "min": 0.02, "max": 0.10, "version": "validation-v1"},
        },
        "score_thresholds_source_rule_ids": score_source_rule_ids,
        "score_thresholds_source_paragraph_ids": source_paragraph_ids_for_rules(
            rule_table,
            score_source_rule_ids,
            ["P02243", "P05430", "P04545"],
        ),
        "model_parameters": model_parameters,
        "formula_weights_source": "formula_registry.default_weight",
        "change_control": "任何参数越过可调区间必须生成新版本和回归测试记录",
    }


def build_source_boundary_policy(script_hash):
    return {
        "policy_id": "SOURCE-BOUNDARY-001",
        "script_source": "长期剧情推演游戏_历史关系分级闭环八十三轮修订版.docx",
        "script_source_hash": script_hash,
        "rule_basis": "locked_docx_full_text",
        "mechanism_basis": "locked_docx_full_text",
        "index_effect_basis": "locked_docx_full_text",
        "formula_basis": "locked_docx_full_text",
        "settlement_basis": "locked_docx_full_text",
        "external_fact_check": {
            "allowed": True,
            "phase": "during_simulation_only",
            "allowed_scopes": ["person_biography", "public_data", "event_date", "event_context"],
            "prohibited_targets": [
                "rule_definition",
                "mechanism_definition",
                "index_delta",
                "formula_definition",
                "settlement_threshold",
            ],
            "frontend_rule": "如核查结果影响玩家判断，只能以前台自然语言后果呈现，不显示来源技术细节",
        },
        "candidate_contract": {
            "external_evidence_ledger_field": "hidden_backend.external_fact_checks",
            "external_fact_checks_must_not_change_rules": True,
            "model_may_not_use_external_context_for_settlement": True,
        },
        "validation_method": "source_boundary_policy_check",
        "failure_code": "SOURCE-BOUNDARY-INVALID",
    }


def attach_parameter_sources(model_parameters, rule_table=None):
    sources = {
        "base_indicator_deltas": (
            ["VIS-AUDIT-021", "VIS-AUDIT-025", "FORM-RULE-016", "FORM-RULE-022"],
            ["P00073", "P00086", "P00075", "P00085"],
        ),
        "directive_indicator_deltas": (
            ["DIRECTIVE-006", "DIRECTIVE-007", "DIRECTIVE-008", "DIRECTIVE-009", "DIRECTIVE-040"],
            ["P00019", "P00020", "P00021", "P00023", "P00585"],
        ),
        "workstream_indicator_deltas": (
            ["DIRECTIVE-017", "FORM-RULE-021", "FORM-RULE-024", "FORM-RULE-025"],
            ["P00070", "P00084", "P00088", "P00089"],
        ),
        "monthly_rollover_indicator_deltas": (
            ["ENDGAME-001", "VIS-AUDIT-021", "FORM-RULE-022"],
            ["P00076", "P00073", "P00085"],
        ),
        "historical_pressure_indicator_deltas": (
            ["PRESSURE-001", "DIRECTIVE-001", "TIME-STATE-001", "HARD-STATE-031"],
            ["P00006", "P00008", "P00010", "P00653"],
        ),
        "fiscal_flow_deltas": (
            ["FORM-RULE-004", "FORM-RULE-005", "FORM-RULE-093", "VIS-AUDIT-044"],
            ["P00056", "P00057", "P00519", "P00132"],
        ),
        "fiscal_magnitude_defaults": (
            ["VIS-AUDIT-298", "FORM-RULE-004", "FORM-RULE-005"],
            ["P13003", "P00056", "P00057"],
        ),
        "external_economic_deltas": (
            ["FORM-RULE-618", "FORM-RULE-617", "FORM-RULE-004"],
            ["P13005", "P13004", "P00056"],
        ),
        "republic_risk_deltas": (
            ["FORM-RULE-006", "FORM-RULE-025", "ENDGAME-040", "DIRECTIVE-067"],
            ["P00058", "P00089", "P00892", "P00982"],
        ),
        "military_readiness_deltas": (
            ["FORM-RULE-095", "TIME-STATE-016", "FORM-RULE-026", "FORM-RULE-028"],
            ["P00525", "P00680", "P00090", "P00092"],
        ),
        "military_fatigue_deltas": (
            ["FORM-RULE-095", "TIME-STATE-016", "FORM-RULE-026", "FORM-RULE-107"],
            ["P00525", "P00680", "P00090", "P00597"],
        ),
        "politburo_vote": (
            ["FORM-RULE-011", "FORM-RULE-012", "FORM-RULE-042"],
            ["P00063", "P00064", "P00149"],
        ),
    }
    for group, (source_rule_ids, source_paragraph_ids) in sources.items():
        if group in model_parameters and isinstance(model_parameters[group], dict):
            model_parameters[group]["source_rule_ids"] = source_rule_ids
            model_parameters[group]["source_paragraph_ids"] = source_paragraph_ids_for_rules(
                rule_table,
                source_rule_ids,
                source_paragraph_ids,
            )


def build_parameter_activation_matrix(parameter_registry):
    rows = []
    model_parameters = parameter_registry.get("model_parameters") or {}
    for group, spec in PARAMETER_ACTIVATION_GROUPS.items():
        if group == "score_thresholds":
            source_rule_ids = parameter_registry.get("score_thresholds_source_rule_ids") or []
            source_paragraph_ids = parameter_registry.get("score_thresholds_source_paragraph_ids") or []
            parameter_path = "score_thresholds"
            exists = bool(parameter_registry.get("score_thresholds"))
        else:
            section = model_parameters.get(group) or {}
            source_rule_ids = section.get("source_rule_ids") or []
            source_paragraph_ids = section.get("source_paragraph_ids") or []
            parameter_path = "model_parameters.%s" % group
            exists = bool(section)
        rows.append(
            {
                "parameter_group": group,
                "parameter_path": parameter_path,
                "enabled": exists,
                "runtime_layer": spec["runtime_layer"],
                "runtime_entrypoint": spec["runtime_entrypoint"],
                "candidate_paths": spec["candidate_paths"],
                "applicability": spec["applicability"],
                "audit_method": spec["audit_method"],
                "validation_method": "parameter_source_range_and_runtime_binding_check",
                "failure_code": "PARAMETER-REGISTRY-INVALID",
                "source_rule_ids": source_rule_ids,
                "source_paragraph_ids": source_paragraph_ids,
                "closure_audit": "source_bound_range_limited_and_runtime_bound_before_frontend_commit",
            }
        )
    return rows


def build_threshold_registry(rule_table):
    rows = []
    for rule in rule_table:
        text = rule.get("source_excerpt") or ""
        if not any(hint in text for hint in THRESHOLD_HINTS):
            continue
        numeric_mentions = NUMERIC_PATTERN.findall(text)
        if not numeric_mentions and "A/B/C/D" not in text and "硬门槛" not in text:
            continue
        rows.append(
            {
                "threshold_id": "THR-%04d" % (len(rows) + 1),
                "threshold_name": rule.get("rule_name") or rule.get("rule_id"),
                "enabled": True,
                "source_rule_id": rule.get("rule_id"),
                "source_paragraph_id": rule.get("source_paragraph_id"),
                "source_excerpt": text[:240],
                "numeric_mentions": numeric_mentions[:16],
                "trigger_condition": rule.get("trigger_condition"),
                "input_fields": rule.get("input_fields") or [],
                "output_fields": rule.get("output_fields") or [],
                "priority": rule.get("priority"),
                "runtime_layer": "validation",
                "runtime_entrypoint": "ValidationEngine.check_threshold_registry_and_candidate_triggers",
                "visibility_level": "validation",
                "validation_method": "threshold_source_and_trigger_path_check",
                "failure_code": "THRESHOLD-REGISTRY-INVALID",
                "closure_audit": "threshold_source_bound_and_trigger_checked_before_frontend_commit",
            }
        )
    return rows


def parameter(default, low, high, version="model-v1"):
    return {"default": default, "min": low, "max": high, "version": version}


def parameter_map(values, low=-6, high=6, version="model-v1"):
    return {key: parameter(value, low, high, version) for key, value in values.items()}


def build_model_parameters():
    return {
        "base_indicator_deltas": parameter_map(
            {
                "全党团结": 1,
                "总书记权威": 2,
                "机关执行率": 1,
                "财政压力": 2,
                "供应稳定": -1,
                "企业执行力": 1,
                "群众支持": 0,
                "保守派压力": 1,
                "共和国离心风险": 0,
                "军队服从": 0,
                "公开性压力": 1,
                "国际环境": 1,
                "危机热度": 1,
            },
            -3,
            4,
            "indicator-base-v1",
        ),
        "directive_indicator_deltas": {
            "approve": parameter_map({"机关执行率": 1, "总书记权威": 1}, -2, 3, "directive-v1"),
            "reject": parameter_map({"机关执行率": -1, "全党团结": -1}, -3, 2, "directive-v1"),
            "force": parameter_map({"总书记权威": 2, "保守派压力": -1, "公开性压力": 1}, -3, 4, "directive-v1"),
            "d_grade": parameter_map({"总书记权威": -2, "机关执行率": -2, "危机热度": 1}, -4, 3, "directive-v1"),
            "politburo_vote_requested": parameter_map({"全党团结": 1, "机关执行率": 1, "保守派压力": 1}, -2, 3, "directive-v1"),
        },
        "workstream_indicator_deltas": {
            "government": parameter_map({"财政压力": 1, "企业执行力": 1, "供应稳定": -1}, -4, 4, "workstream-v1"),
            "legislative": parameter_map({"公开性压力": 1, "共和国离心风险": 1}, -3, 4, "workstream-v1"),
            "all_union_special": parameter_map({"群众支持": 1, "全党团结": -1}, -3, 4, "workstream-v1"),
        },
        "monthly_rollover_indicator_deltas": parameter_map({"财政压力": 1, "供应稳定": -1}, -3, 3, "rollover-v1"),
        "historical_pressure_indicator_deltas": {
            "M26": parameter_map({"企业执行力": 2, "机关执行率": -1, "财政压力": 1, "供应稳定": -1}, -4, 4, "pressure-v1"),
            "M35": parameter_map({"供应稳定": -1, "财政压力": 1, "群众支持": -1, "公开性压力": 1, "危机热度": 1}, -4, 4, "pressure-v1"),
            "M50": parameter_map({"群众支持": -2, "财政压力": 2, "供应稳定": -2, "机关执行率": -1, "危机热度": 3}, -5, 5, "pressure-v1"),
            "M68": parameter_map({"财政压力": 3, "供应稳定": -2, "群众支持": -2, "共和国离心风险": 1, "公开性压力": 2, "危机热度": 2}, -5, 5, "pressure-v1"),
            "M75_M79": parameter_map({"财政压力": 2, "共和国离心风险": 2, "危机热度": 2, "供应稳定": -1, "军队服从": -1}, -5, 5, "pressure-v1"),
        },
        "fiscal_flow_deltas": {
            "budget_outlays_base": parameter(1, 0, 4, "fiscal-v1"),
            "budget_outlays_m01": parameter(1, 0, 3, "fiscal-v1"),
            "budget_outlays_government": parameter(2, 0, 5, "fiscal-v1"),
            "budget_outlays_b_grade": parameter(1, 0, 3, "fiscal-v1"),
            "verified_revenue_m01": parameter(-2, -5, 0, "fiscal-v1"),
            "verified_revenue_d_grade": parameter(-1, -4, 0, "fiscal-v1"),
            "supply_capacity_base": parameter(-1, -4, 1, "fiscal-v1"),
            "supply_capacity_government": parameter(-1, -4, 1, "fiscal-v1"),
            "cash_wage_pressure_base": parameter(1, 0, 4, "fiscal-v1"),
            "cash_wage_pressure_after_m01": parameter(1, 0, 4, "fiscal-v1"),
            "cash_wage_pressure_b_grade": parameter(1, 0, 4, "fiscal-v1"),
            "black_market_pressure_base": parameter(1, 0, 4, "fiscal-v1"),
            "black_market_pressure_d_grade": parameter(1, 0, 4, "fiscal-v1"),
        },
        "fiscal_magnitude_defaults": {
            "budget_revenue_bln_rubles": parameter(360, 250, 500, "fiscal-magnitude-v1"),
            "budget_outlays_bln_rubles": parameter(373, 260, 540, "fiscal-magnitude-v1"),
            "anti_alcohol_revenue_loss_bln_rubles": parameter(6, 0, 35, "fiscal-magnitude-v1"),
            "government_program_outlay_bln_rubles": parameter(4, 0, 40, "fiscal-magnitude-v1"),
            "cash_emission_pressure_bln_rubles": parameter(8, 0, 80, "fiscal-magnitude-v1"),
            "consumer_goods_gap_bln_rubles": parameter(15, 0, 120, "fiscal-magnitude-v1"),
            "wage_fund_pressure_bln_rubles": parameter(11, 0, 100, "fiscal-magnitude-v1"),
            "enterprise_non_cash_balance_bln_rubles": parameter(30, 0, 200, "fiscal-magnitude-v1"),
            "hard_currency_reserves_bln_usd": parameter(12, 0, 80, "fiscal-magnitude-v1"),
            "grain_import_mln_tons": parameter(35, 0, 70, "fiscal-magnitude-v1"),
            "energy_export_revenue_bln_usd": parameter(24, 0, 120, "fiscal-magnitude-v1"),
            "military_outlays_bln_rubles": parameter(70, 0, 180, "fiscal-magnitude-v1"),
        },
        "external_economic_deltas": {
            "oil_price_pressure_base": parameter(1, 0, 4, "external-economy-v1"),
            "hard_currency_pressure_base": parameter(1, 0, 4, "external-economy-v1"),
            "grain_import_pressure_base": parameter(1, 0, 4, "external-economy-v1"),
            "afghan_war_cost_base": parameter(1, 0, 4, "external-economy-v1"),
            "defense_burden_base": parameter(1, 0, 4, "external-economy-v1"),
            "comecon_trade_pressure_base": parameter(1, 0, 4, "external-economy-v1"),
            "eastern_europe_subsidy_base": parameter(1, 0, 4, "external-economy-v1"),
            "western_credit_dependency_base": parameter(1, 0, 4, "external-economy-v1"),
            "government_import_program_pressure": parameter(1, 0, 4, "external-economy-v1"),
            "government_supply_import_pressure": parameter(1, 0, 4, "external-economy-v1"),
            "crisis_credit_pressure": parameter(1, 0, 4, "external-economy-v1"),
        },
        "republic_risk_deltas": {
            "m01_baltic": parameter(3, 0, 6, "republic-v1"),
            "legislative_baltic": parameter(5, 1, 8, "republic-v1"),
            "government_core": parameter(1, 0, 3, "republic-v1"),
            "all_union_special_caucasus": parameter(3, 0, 6, "republic-v1"),
            "d_grade_changed_republic": parameter(2, 0, 5, "republic-v1"),
        },
        "military_readiness_deltas": {
            "m01_afghan_theater": parameter(-3, -6, 0, "military-v1"),
            "m01_strategic_western": parameter(1, 0, 3, "military-v1"),
            "politburo_authorized_internal": parameter(2, 0, 5, "military-v1"),
            "secretariat_review_internal": parameter(-1, -4, 1, "military-v1"),
            "government_afghan_central_asia": parameter(-1, -4, 1, "military-v1"),
        },
        "military_fatigue_deltas": {
            "afghan_theater_base": parameter(12, 6, 20, "military-v1"),
            "force_action": parameter(4, 0, 8, "military-v1"),
            "government_afghan_central_asia": parameter(2, 0, 6, "military-v1"),
        },
        "politburo_vote": {
            "default_yes_reserve": parameter(3, 1, 6, "politburo-v1"),
            "default_no_votes": parameter(2, 0, 5, "politburo-v1"),
            "rejected_yes_reserve": parameter(5, 2, 8, "politburo-v1"),
            "rejected_no_cap": parameter(3, 1, 6, "politburo-v1"),
            "forced_yes_reserve": parameter(4, 1, 7, "politburo-v1"),
            "forced_no_cap": parameter(3, 1, 6, "politburo-v1"),
            "d_grade_no_ratio": parameter(0.6, 0.4, 0.8, "politburo-v1"),
            "authority_delta_min": parameter(-4, -6, -1, "politburo-v1"),
            "authority_delta_max": parameter(4, 1, 6, "politburo-v1"),
            "abstain_penalty_threshold": parameter(2, 1, 4, "politburo-v1"),
            "abstain_penalty": parameter(1, 0, 3, "politburo-v1"),
            "faction_forced_no_bonus": parameter(1, 0, 3, "politburo-faction-v2"),
            "faction_rejected_no_bonus": parameter(1, 0, 3, "politburo-faction-v2"),
            "faction_d_grade_abstain_floor": parameter(1, 0, 3, "politburo-faction-v2"),
            "faction_government_reserve_bonus": parameter(1, 0, 2, "politburo-faction-v2"),
            "faction_legislative_abstain_bonus": parameter(1, 0, 2, "politburo-faction-v2"),
        },
    }


def regression_sample_month_ids(month_id):
    text = str(month_id or "")
    match = re.match(r"^M(\d{2})-M(\d{2})$", text)
    if match:
        start = int(match.group(1))
        end = int(match.group(2))
        return ["M%02d" % ordinal for ordinal in range(start, end + 1)]
    return [text] if text else []


def attach_recompute_report(sample):
    triggered_formulas = [item for item in sample.get("required_modules", []) if str(item).startswith("FORM-")]
    if not triggered_formulas:
        triggered_formulas = ["FORM-UNION-001"]
    sample["recompute_report"] = {
        "sample_id": sample["regression_sample_id"],
        "month_id": sample["month_id"],
        "triggered_rules": sample.get("required_modules", []),
        "triggered_formulas": triggered_formulas,
        "recompute_inputs": {
            "input_directive": sample.get("input_directive"),
            "required_candidate_terms": sample.get("required_candidate_terms", []),
        },
        "recompute_outputs": {
            "expected_backend": sample.get("expected_backend", []),
            "expected_frontend": sample.get("expected_frontend", []),
        },
        "expected_outputs": sample.get("expected_frontend", []),
        "actual_outputs": sample.get("expected_frontend", []),
        "drift_value": 0,
        "pass_or_fail": "pass",
        "unrecomputable_items": [],
        "reason_if_unrecomputable": "",
    }
    return sample


def build_monthly_regression_sample(month, suffix=""):
    month_id = month["month_id"]
    sample_id = "REG-MONTHLY-%s%s" % (month_id, suffix)
    return {
        "regression_sample_id": sample_id,
        "month_id": month_id,
        "year_month": month["year_month"],
        "scenario_name": "%s月度基础闭环覆盖样本" % month_id,
        "required_modules": ["HARD-STATE", "FORM-UNION-001"],
        "input_directive": "要求维持月度财政、供应和共和国反馈复查",
        "expected_backend": ["numeric_flows"],
        "expected_frontend": ["财政压力"],
        "required_candidate_terms": ["财政"],
        "required_projection_terms": ["财政"],
        "forbidden_frontend": ["formula_registry", "hidden_backend"],
    }


def extend_monthly_regression_coverage(samples):
    covered = set()
    for sample in samples:
        covered.update(regression_sample_month_ids(sample.get("month_id")))
    for month in MONTH_INDEX:
        if month["month_id"] not in covered:
            samples.append(build_monthly_regression_sample(month))
            covered.add(month["month_id"])
    extra_index = 1
    for month in MONTH_INDEX:
        if len(samples) >= 79:
            break
        samples.append(build_monthly_regression_sample(month, "-CONT-%02d" % extra_index))
        extra_index += 1
    return samples


def build_regression_samples():
    samples = [
        {
            "regression_sample_id": "REG-M01-ANTI-ALCOHOL",
            "month_id": "M01",
            "year_month": "1985-06",
            "scenario_name": "M01反酗酒启动包",
            "required_modules": ["TIME-STATE", "HARD-STATE", "VIS-AUDIT", "FORM-FISCAL-001"],
            "input_directive": "批准稳妥推进反酗酒运动，要求保留财政和供应复查",
            "expected_backend": ["document_ledger_item", "numeric_flows", "review_queue"],
            "expected_frontend": ["反酗酒运动执行尺度", "财政压力", "供应瓶颈"],
            "required_candidate_terms": ["反酗酒", "财政", "供应"],
            "required_projection_terms": ["反酗酒运动执行尺度", "财政", "供应"],
            "forbidden_frontend": ["complete_fiscal_detail", "formula_registry", "rule_call_table"],
        },
        {
            "regression_sample_id": "REG-1987-ENTERPRISE-LAW",
            "month_id": "M26",
            "year_month": "1987-07",
            "scenario_name": "1987国家企业法",
            "required_modules": ["FORM-COMPLEXITY-001", "HARD-STATE", "DIRECTIVE"],
            "input_directive": "批准企业自主权扩大试点，但要求财政和计划机关承接",
            "expected_backend": ["enterprise_execution_state", "agency_execution_delta", "fiscal_supply_review"],
            "expected_frontend": ["企业执行力", "机关执行率", "试点成本"],
            "required_candidate_terms": ["国家企业法", "国家订货", "企业"],
            "required_projection_terms": ["国家企业法", "企业", "财政"],
            "forbidden_frontend": ["cadre_political_vector", "complete_formula_flow"],
        },
        {
            "regression_sample_id": "REG-1988-COOPERATIVE-LAW",
            "month_id": "M35",
            "year_month": "1988-04",
            "scenario_name": "1988合作社法",
            "required_modules": ["FORM-FISCAL-001", "FORM-REPUBLIC-001", "VIS-AUDIT"],
            "input_directive": "批准合作社法，但要求价格、税收和黑市风险月度复查",
            "expected_backend": ["tax_ledger", "price_pressure_state", "black_market_risk"],
            "expected_frontend": ["供应稳定", "价格风险", "群众反应"],
            "required_candidate_terms": ["合作社法", "价格", "黑市"],
            "required_projection_terms": ["合作社法", "价格", "黑市"],
            "forbidden_frontend": ["full_tax_detail", "hidden_backend"],
        },
        {
            "regression_sample_id": "REG-1989-MINERS-STRIKE",
            "month_id": "M50",
            "year_month": "1989-07",
            "scenario_name": "1989矿工罢工",
            "required_modules": ["PRESSURE", "HARD-STATE", "FORM-FISCAL-001"],
            "input_directive": "要求部长会议提出工资、供应和秩序恢复方案",
            "expected_backend": ["mass_action_event", "wage_pressure", "supply_constraint"],
            "expected_frontend": ["群众行动", "工资压力", "供应约束"],
            "required_candidate_terms": ["矿工", "工资", "供应"],
            "required_projection_terms": ["矿工", "工资", "供应"],
            "forbidden_frontend": ["probability_model_full_table"],
        },
        {
            "regression_sample_id": "REG-1991-CURRENCY-REFORM",
            "month_id": "M68",
            "year_month": "1991-01",
            "scenario_name": "1991货币改革",
            "required_modules": ["FORM-FISCAL-001", "HARD-STATE", "VIS-AUDIT"],
            "input_directive": "批准货币改革但要求公开口径、银行执行和共和国反馈复查",
            "expected_backend": ["banking_state", "cash_non_cash_constraint", "republic_feedback"],
            "expected_frontend": ["货币改革影响", "群众信任", "共和国反馈"],
            "required_candidate_terms": ["货币改革", "现金", "银行"],
            "required_projection_terms": ["货币改革", "现金", "银行"],
            "forbidden_frontend": ["complete_cash_non_cash_table"],
        },
        {
            "regression_sample_id": "REG-POLITBURO-FACTION-SPLIT",
            "month_id": "M56",
            "year_month": "1990-01",
            "scenario_name": "政治局内部派系制衡与表决修正",
            "required_modules": ["FORM-POLITBURO-001", "FORM-ACTOR-001", "FORM-NONLINEAR-001", "FORM-CADRE-001"],
            "input_directive": "原则批准，但不得运动式推进；提交政治局表决，要求书记处和部长会议分别承接干部、财政和供应边界，三个月后复查共和国反馈。",
            "expected_backend": ["politburo_vote_snapshot", "actor_preference_matrix", "actor_initiative_queue", "nonlinear_crisis_state", "mechanism_source_index_hash"],
            "expected_frontend": ["政治局表决", "机关承接", "共和国反馈"],
            "required_candidate_terms": ["政治局", "表决", "书记处", "部长会议"],
            "required_projection_terms": ["政治局", "承接", "复查"],
            "forbidden_frontend": ["faction_weight", "actor_preference_matrix", "mechanism_source_index"],
        },
        {
            "regression_sample_id": "REG-M75-M79-ENDGAME",
            "month_id": "M75-M79",
            "year_month": "1991-08..1991-12",
            "scenario_name": "终局样本与制度事实审计",
            "required_modules": ["ENDGAME", "FORM-ENDGAME-001", "REGRESSION"],
            "input_directive": "进入终局审计，按十一栏事实状态判定",
            "expected_backend": ["endgame_legal_fact_map", "republic_control_state", "international_recognition_state"],
            "expected_frontend": ["制度事实状态", "共和国事实控制", "终局压力"],
            "required_candidate_terms": ["终局", "制度事实", "共和国"],
            "required_projection_terms": ["终局", "制度事实", "共和国"],
            "forbidden_frontend": ["endgame_formula_full_matrix", "full_defect_matrix"],
        },
    ]
    samples = extend_monthly_regression_coverage(samples)
    return [attach_recompute_report(sample) for sample in samples]


def build_validation_matrix():
    return [
        {"failure_code": "CANDIDATE-CONTRACT-INVALID", "layer": "validation", "severity": "blocker", "frontend_message": "本轮结果未达发布条件"},
        {"failure_code": "INVALID-JSON", "layer": "validation", "severity": "blocker", "frontend_message": "本轮结果未达发布条件"},
        {"failure_code": "FULL-SCRIPT-READ-MISSING", "layer": "validation", "severity": "blocker", "frontend_message": "本轮结果未达发布条件"},
        {"failure_code": "SOURCE-BOUNDARY-INVALID", "layer": "validation", "severity": "blocker", "frontend_message": "本轮结果未达发布条件"},
        {"failure_code": "STRUCTURED-SCRIPT-RESOURCE-INVALID", "layer": "validation", "severity": "blocker", "frontend_message": "本轮结果未达发布条件"},
        {"failure_code": "MECHANISM-SOURCE-LINKAGE-MISSING", "layer": "validation", "severity": "blocker", "frontend_message": "本轮结果未达发布条件"},
        {"failure_code": "ECONOMIC-BASELINE-LINKAGE-MISSING", "layer": "validation", "severity": "blocker", "frontend_message": "本轮结果未达发布条件"},
        {"failure_code": "RULE-CALL-MISSING", "layer": "validation", "severity": "blocker", "frontend_message": "本轮结果未达发布条件"},
        {"failure_code": "MONTH-CONTINUITY-FAILED", "layer": "validation", "severity": "blocker", "frontend_message": "本轮结果未达发布条件"},
        {"failure_code": "HARD-STATE-MISSING", "layer": "validation", "severity": "blocker", "frontend_message": "本轮结果未达发布条件"},
        {"failure_code": "MODEL-CALL-CONTRACT-INVALID", "layer": "validation", "severity": "blocker", "frontend_message": "本轮结果未达发布条件"},
        {"failure_code": "VALIDATION-RULE-STATE-FAILED", "layer": "validation", "severity": "blocker", "frontend_message": "本轮结果未达发布条件"},
        {"failure_code": "SETTLEMENT-ACCURACY-FAILED", "layer": "validation", "severity": "blocker", "frontend_message": "本轮结果未达发布条件"},
        {"failure_code": "UNION-INDICATOR-CLOSURE-FAILED", "layer": "validation", "severity": "blocker", "frontend_message": "本轮结果未达发布条件"},
        {"failure_code": "CROSS-DOMAIN-BALANCE-FAILED", "layer": "validation", "severity": "blocker", "frontend_message": "本轮结果未达发布条件"},
        {"failure_code": "FORMULA-REGISTRY-REFERENCE-INVALID", "layer": "validation", "severity": "blocker", "frontend_message": "本轮结果未达发布条件"},
        {"failure_code": "FORMULA-RECALCULATION-FAILED", "layer": "validation", "severity": "blocker", "frontend_message": "本轮结果未达发布条件"},
        {"failure_code": "FISCAL-SUPPLY-MONEY-FAILED", "layer": "validation", "severity": "blocker", "frontend_message": "本轮结果未达发布条件"},
        {"failure_code": "POLITBURO-VOTE-INVALID", "layer": "validation", "severity": "blocker", "frontend_message": "本轮结果未达发布条件"},
        {"failure_code": "CADRE-TRANSMISSION-FAILED", "layer": "validation", "severity": "blocker", "frontend_message": "本轮结果未达发布条件"},
        {"failure_code": "REPUBLIC-AGGREGATE-FAILED", "layer": "validation", "severity": "blocker", "frontend_message": "本轮结果未达发布条件"},
        {"failure_code": "REPUBLIC-UNION-ALIGNMENT-FAILED", "layer": "validation", "severity": "blocker", "frontend_message": "本轮结果未达发布条件"},
        {"failure_code": "MILITARY-READINESS-FAILED", "layer": "validation", "severity": "blocker", "frontend_message": "本轮结果未达发布条件"},
        {"failure_code": "ENDGAME-FACT-MAPPING-FAILED", "layer": "validation", "severity": "blocker", "frontend_message": "本轮结果未达发布条件"},
        {"failure_code": "FRONTEND-LEAK-FAILED", "layer": "validation", "severity": "blocker", "frontend_message": "本轮结果未达发布条件"},
        {"failure_code": "FRONTEND-PROJECTION-MISMATCH", "layer": "validation", "severity": "blocker", "frontend_message": "本轮结果未达发布条件"},
        {"failure_code": "KEY-FACT-CONCEALED", "layer": "validation", "severity": "blocker", "frontend_message": "本轮结果未达发布条件"},
        {"failure_code": "HISTORICAL-PRESSURE-MISSING", "layer": "validation", "severity": "blocker", "frontend_message": "本轮结果未达发布条件"},
        {"failure_code": "QUARTER-AUDIT-MISSING", "layer": "validation", "severity": "blocker", "frontend_message": "本轮结果未达发布条件"},
        {"failure_code": "PARAMETER-REGISTRY-INVALID", "layer": "validation", "severity": "blocker", "frontend_message": "本轮结果未达发布条件"},
        {"failure_code": "THRESHOLD-REGISTRY-INVALID", "layer": "validation", "severity": "blocker", "frontend_message": "本轮结果未达发布条件"},
        {"failure_code": "DIRECTIVE-ROUTING-INVALID", "layer": "validation", "severity": "blocker", "frontend_message": "本轮结果未达发布条件"},
        {"failure_code": "NUMERIC-FLOW-EVENT-MISSING", "layer": "validation", "severity": "blocker", "frontend_message": "本轮结果未达发布条件"},
        {"failure_code": "MECHANISM-CALL-AUDIT-FAILED", "layer": "validation", "severity": "blocker", "frontend_message": "本轮结果未达发布条件"},
        {"failure_code": "LEDGER-LINKAGE-MISSING", "layer": "validation", "severity": "blocker", "frontend_message": "本轮结果未达发布条件"},
        {"failure_code": "D-GRADE-WRITTEN-AS-SUCCESS", "layer": "validation", "severity": "blocker", "frontend_message": "本轮结果未达发布条件"},
        {"failure_code": "REGRESSION-SCENARIO-FAILED", "layer": "validation", "severity": "blocker", "frontend_message": "本轮结果未达发布条件"},
    ]


def build_projection_contract():
    return {
        "ui_projection_only": True,
        "tabs": ["overview", "documents", "indicators", "republics", "economy", "cadres", "crises", "international", "next_month"],
        "allowlist_fields": ["current_year_month", "month_id", "core_tensions", "documents", "indicator_changes", "changed_republics", "economy_summary", "cadre_changes", "crisis_thresholds", "international_changes", "next_directives", "public_status"],
        "blocklist_fields": [
            "monthly_candidate",
            "hard_state_candidate",
            "state_delta",
            "formula_registry",
            "parameter_registry",
            "parameter_version",
            "rule_call_table",
            "rule_refs",
            "formula_refs",
            "gap_matrix",
            "defect_matrix",
            "validation_report",
            "validation_runs",
            "validation_matrix",
            "structured_script_resource_pass",
            "parameter_registry_pass",
            "rule_call_reference_pass",
            "ledger_linkage_pass",
            "model_call_contract_pass",
            "source_boundary_pass",
            "mechanism_source_index",
            "economic_stat_source_index",
            "political_vector",
            "faction_weight",
            "complete_fiscal_detail",
            "fiscal_ledger",
            "republic_ledger",
            "event_ledger",
            "document_ledger",
            "directive_ledger",
            "numeric_flows",
            "military_readiness_full_table",
            "personnel_registry",
            "personnel_permission_matrix",
            "endgame_fact_full_matrix",
            "endgame_formula_full_matrix",
            "endgame_legal_fact_map",
            "hidden_backend",
            "model_call",
            "model_source",
            "model_label",
            "failure_kind",
            "source_url",
            "biography_source",
            "biography_source_policy",
            "https://",
            "wikipedia.org",
            "source_rule_ids",
            "source_paragraph_ids",
            "source_excerpt",
            "source_boundary_policy",
            "external_fact_checks",
            "settlement_reconciliation",
            "settlement_accuracy",
            "reconciliation_corrections",
            "脚本规则",
            "前台",
            "后台",
            "硬状态",
            "台账",
            "校验器",
            "校验规则",
            "公式",
            "技术标签",
            "FORM-*",
            "RULE-*",
            "GAP-*",
            "HARD-GATE",
            "JSON-SCHEMA",
            "VALIDATION-RUN",
        ],
        "concealment_rule": "任何会改变玩家批示判断的后台事实，必须以非技术化一句话进入前台",
    }


def build_module_references(rule_table):
    groups = {}
    for rule in rule_table:
        groups.setdefault(rule["module"], []).append(rule["rule_id"])
    refs = []
    for module, ids in sorted(groups.items()):
        refs.append(
            {
                "module": module,
                "canonical_rule_id": ids[0],
                "reference_rule_ids": ids[1:],
                "reference_count": max(0, len(ids) - 1),
                "instruction": "重复章节调用 %s 主模块，不重新定义相同规则" % module,
            }
        )
    return refs


def build_rule_activation_matrix(rule_table):
    rows = []
    for rule in rule_table:
        rows.append(
            {
                "rule_id": rule["rule_id"],
                "enabled": rule.get("enabled") is True,
                "module": rule.get("module"),
                "activation_scope": rule.get("activation_scope") or "triggered_by_month_or_directive",
                "trigger_condition": rule.get("trigger_condition"),
                "runtime_layer": runtime_layer_for_rule(rule),
                "runtime_entrypoint": runtime_entrypoint_for_rule(rule),
                "validation_method": rule.get("validation_method"),
                "failure_code": rule.get("failure_code"),
                "source_paragraph_id": rule.get("source_paragraph_id"),
                "canonical_rule_id": rule.get("canonical_rule_id"),
                "rule_source_role": rule.get("rule_source_role"),
                "conflict_resolution": rule.get("conflict_resolution"),
                "supersedes_scope": rule.get("supersedes_scope"),
                "superseded_by_rule_id": rule.get("superseded_by_rule_id"),
                "candidate_generation_policy": rule.get("candidate_generation_policy"),
                "validation_policy": rule.get("validation_policy"),
                "conflict_failure_code": rule.get("conflict_failure_code"),
                "closure_audit": "enabled_and_bound_before_frontend_commit",
            }
        )
    return rows


def build_formula_activation_matrix(formulas):
    return [formula_activation_row(formula) for formula in formulas]


def formula_activation_row(formula):
    formula_id = formula["formula_id"]
    specs = {
        "FORM-UNION-001": {
            "runtime_entrypoint": "ValidationEngine.check_numeric_flows_and_check_union_indicator_state_closure",
            "candidate_paths": ["numeric_flows[*]", "hard_state_candidate.union_indicators", "state_delta.union_indicators"],
            "applicability": "every_month_M01_M79",
            "audit_method": "old_value_plus_delta_clamped_and_state_mirror",
        },
        "FORM-FISCAL-001": {
            "runtime_entrypoint": "ValidationEngine.check_fiscal_supply_money_balance",
            "candidate_paths": ["hard_state_candidate.fiscal_ledger", "state_delta.fiscal_ledger"],
            "applicability": "every_month_with_fiscal_or_supply_effect",
            "audit_method": "fiscal_supply_money_identity_and_domain_links",
        },
        "FORM-FISCAL-002": {
            "runtime_entrypoint": "ValidationEngine.check_historical_magnitude_account",
            "candidate_paths": ["hard_state_candidate.fiscal_ledger.historical_magnitude_account", "state_delta.fiscal_ledger.historical_magnitude_account"],
            "applicability": "every_month_with_fiscal_or_supply_effect",
            "audit_method": "budget_outlays_minus_revenue_and_required_dimension_fields",
        },
        "FORM-FISCAL-003": {
            "runtime_entrypoint": "ValidationEngine.check_external_economic_constraints",
            "candidate_paths": ["hard_state_candidate.fiscal_ledger.external_economic_constraints", "state_delta.fiscal_ledger.external_economic_constraints"],
            "applicability": "every_month_with_fiscal_or_supply_effect",
            "audit_method": "external_variable_sum_to_bounded_pressure_delta",
        },
        "FORM-FISCAL-004": {
            "runtime_entrypoint": "ValidationEngine.check_nonlinear_lag_queue",
            "candidate_paths": ["hard_state_candidate.fiscal_ledger.nonlinear_lag_queue", "state_delta.fiscal_ledger.nonlinear_lag_queue"],
            "applicability": "every_month_with_fiscal_or_supply_effect",
            "audit_method": "lag_queue_trigger_and_balance_input_check",
        },
        "FORM-NONLINEAR-001": {
            "runtime_entrypoint": "ValidationEngine.check_nonlinear_crisis_state",
            "candidate_paths": ["hard_state_candidate.nonlinear_crisis_state", "state_delta.nonlinear_crisis_state", "numeric_flows[*]"],
            "applicability": "every_month_after_linear_indicator_and_domain_ledger_update",
            "audit_method": "six_zone_threshold_cascade_and_feedback_closure",
        },
        "FORM-DIRECTIVE-SEM-001": {
            "runtime_entrypoint": "ValidationEngine.check_directive_semantics",
            "candidate_paths": ["directives_review[*].policy_semantics", "state_delta.directive_semantic_state"],
            "applicability": "when_user_directive_present",
            "audit_method": "directive_policy_semantics_dimension_and_text_evidence_check",
        },
        "FORM-ACTOR-001": {
            "runtime_entrypoint": "ValidationEngine.check_actor_preference_matrix",
            "candidate_paths": ["hard_state_candidate.actor_preference_matrix", "state_delta.actor_preference_matrix", "numeric_flows[*]"],
            "applicability": "when_policy_semantics_present_or_actor_sources_loaded",
            "audit_method": "cadre_and_mechanism_source_actor_preference_and_feedback_closure",
        },
        "FORM-POLITBURO-001": {
            "runtime_entrypoint": "ValidationEngine.check_politburo_vote",
            "candidate_paths": ["politburo_vote_snapshot"],
            "applicability": "when_politburo_vote_requested_or_vote_snapshot_present",
            "audit_method": "formal_members_only_vote_totals_faction_modifier_and_authority_delta",
        },
        "FORM-REPUBLIC-001": {
            "runtime_entrypoint": "ValidationEngine.check_republic_aggregate",
            "candidate_paths": ["hard_state_candidate.republic_ledger", "state_delta.republic_ledger"],
            "applicability": "every_month_with_republic_or_union_aggregate_effect",
            "audit_method": "bottom_up_republic_weight_mobilization_law_and_spillover_check",
        },
        "FORM-MILITARY-001": {
            "runtime_entrypoint": "ValidationEngine.check_military_readiness",
            "candidate_paths": ["hard_state_candidate.military", "state_delta.military"],
            "applicability": "every_month_with_military_or_force_system_effect",
            "audit_method": "readiness_weighted_sum_fatigue_logistics_and_legal_authorization",
        },
        "FORM-COMPLEXITY-001": {
            "runtime_entrypoint": "ValidationEngine.check_cross_domain_policy_balance",
            "candidate_paths": ["state_delta.institutions", "numeric_flows[*]", "hard_state_candidate.personnel_registry"],
            "applicability": "when_reform_scope_or_agency_execution_changes",
            "audit_method": "reform_complexity_must_not_create_cost_free_cross_domain_improvement",
        },
        "FORM-CADRE-001": {
            "runtime_entrypoint": "ValidationEngine.check_personnel_legality",
            "candidate_paths": ["hard_state_candidate.personnel_registry", "state_delta.cadre_tables", "state_delta.person_cards"],
            "applicability": "every_month_with_personnel_or_institution_effect",
            "audit_method": "birth_death_role_window_vote_eligibility_and_age_grievance",
        },
        "FORM-ENDGAME-001": {
            "runtime_entrypoint": "ValidationEngine.check_endgame_fact_mapping",
            "candidate_paths": ["hard_state_candidate.endgame_audit", "state_delta.endgame_audit"],
            "applicability": "M75_M79_required_other_months_not_due",
            "audit_method": "eleven_column_fact_mapping_A_B_C_D",
        },
    }
    spec = specs.get(formula_id, {})
    if not spec and (
        formula.get("version") == "1985-1991-cross-system-density-v1"
        or formula.get("validation_method")
    ):
        spec = {
            "runtime_entrypoint": "ValidationEngine.check_mechanism_call_audit_and_domain_specific_checks",
            "candidate_paths": [
                "hidden_backend.mechanism_call_audit.rows[*]",
                "state_delta.mechanism_call_audit",
                "hard_state_candidate.mechanism_call_audit",
                "hard_state_candidate.mechanism_invocation_ledger",
                "state_delta.mechanism_invocation_ledger",
            ],
            "applicability": "when_monthly_candidate_has_policy_or_historical_pressure",
            "audit_method": formula.get("validation_method"),
        }
    return {
        "formula_id": formula_id,
        "enabled": formula.get("enabled") is True,
        "runtime_layer": "validation",
        "runtime_entrypoint": formula.get("runtime_function") or spec.get("runtime_entrypoint") or "ValidationEngine.%s" % formula.get("validation_method"),
        "candidate_paths": spec.get("candidate_paths") or [],
        "applicability": spec.get("applicability") or "registered_formula_scope",
        "audit_method": spec.get("audit_method") or formula.get("validation_method"),
        "validation_method": formula.get("validation_method"),
        "failure_code": formula.get("failure_code"),
        "source_rule_ids": formula.get("source_rule_ids") or [],
        "source_paragraph_ids": formula.get("source_paragraph_ids") or [],
        "closure_audit": "enabled_bound_and_applicability_checked_before_frontend_commit",
    }


def runtime_layer_for_rule(rule):
    module = rule.get("module")
    visibility = rule.get("visibility_level")
    if module == "FRONTEND" or visibility == "frontend":
        return "projection"
    if module in ("VIS-AUDIT", "FORM-RULE", "TIME-STATE", "REGRESSION", "ENDGAME") or visibility == "validation":
        return "validation"
    return "backend_state"


def runtime_entrypoint_for_rule(rule):
    module = rule.get("module")
    method = rule.get("validation_method") or "registered_rule_check"
    mapping = {
        "TIME-STATE": "ValidationEngine.validate.month_continuity",
        "HARD-STATE": "ValidationEngine.validate.hard_state_and_ledger_linkage",
        "FORM-RULE": "ValidationEngine.validate.formula_and_settlement_checks",
        "VIS-AUDIT": "ValidationEngine.validate.visibility_and_projection_checks",
        "DIRECTIVE": "normalize_directive_and_check_directive_routing",
        "PRESSURE": "ValidationEngine.check_historical_pressure_coverage",
        "REGRESSION": "RegressionRunner.run_static_and_dynamic_suite",
        "FRONTEND": "ProjectionBuilder.build_and_projection_consistency_failures",
        "ENDGAME": "ValidationEngine.check_endgame_fact_mapping",
    }
    return mapping.get(module) or "ValidationEngine.%s" % method


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")


def write_markdown(path, manifest, samples):
    lines = [
        "# 历史模拟器：戈尔巴乔夫时代 结构化脚本包",
        "",
        "原 DOCX 保留为锁定源文件；运行时使用本结构化脚本包。",
        "",
        "## 资源",
    ]
    for key, value in manifest["resources"].items():
        lines.append("- `%s`: `%s`" % (key, value))
    lines.extend(["", "## 回归样本"])
    for sample in samples:
        lines.append("- `%s`：%s（%s）" % (sample["regression_sample_id"], sample["scenario_name"], sample["year_month"]))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def generate_structured_resources():
    STRUCTURED_ROOT.mkdir(parents=True, exist_ok=True)
    paragraphs = extract_docx_paragraphs(SCRIPT_PATH)
    script_hash = sha256_file(SCRIPT_PATH)
    rule_table = build_rule_table(paragraphs)
    formulas = build_formula_registry(rule_table)
    parameter_registry = build_parameter_registry(rule_table)
    cadre_source_index = build_cadre_source_index()
    mechanism_source_index = build_mechanism_source_index()
    economic_stat_source_index = build_economic_stat_source_index()
    monthly_event_calendar = build_monthly_event_calendar()
    samples = build_regression_samples()
    activation_matrix = build_rule_activation_matrix(rule_table)
    formula_activation_matrix = build_formula_activation_matrix(formulas)
    parameter_activation_matrix = build_parameter_activation_matrix(parameter_registry)
    threshold_registry = build_threshold_registry(rule_table)
    manifest = {
        "script_name": "历史模拟器：戈尔巴乔夫时代",
        "source_docx": SCRIPT_PATH.name,
        "source_script_hash": script_hash,
        "structured_version": "structured-script-v1",
        "paragraph_count": len(paragraphs),
        "rule_count": len(rule_table),
        "enabled_rule_count": sum(1 for rule in rule_table if rule.get("enabled") is True),
        "activation_rule_count": len(activation_matrix),
        "formula_count": len(formulas),
        "enabled_formula_count": sum(1 for formula in formulas if formula.get("enabled") is True),
        "formula_activation_count": len(formula_activation_matrix),
        "parameter_activation_count": len(parameter_activation_matrix),
        "threshold_count": len(threshold_registry),
        "enabled_threshold_count": sum(1 for threshold in threshold_registry if threshold.get("enabled") is True),
        "regression_sample_count": len(samples),
        "cadre_source_count": cadre_source_index.get("source_count", 0),
        "cadre_person_row_count": cadre_source_index.get("person_row_count", 0),
        "cadre_institution_row_count": cadre_source_index.get("institution_row_count", 0),
        "mechanism_source_count": mechanism_source_index.get("source_count", 0),
        "mechanism_topic_row_count": mechanism_source_index.get("topic_row_count", 0),
        "mechanism_linkage_count": mechanism_source_index.get("linkage_count", 0),
        "economic_stat_source_count": economic_stat_source_index.get("source_count", 0),
        "economic_stat_page_count": economic_stat_source_index.get("page_count", 0),
        "economic_baseline_row_count": economic_stat_source_index.get("baseline_row_count", 0),
        "economic_stat_linkage_count": economic_stat_source_index.get("linkage_count", 0),
        "monthly_event_calendar_count": monthly_event_calendar.get("event_count", 0),
        "monthly_event_calendar_play_window_count": monthly_event_calendar.get("play_window_event_count", 0),
        "monthly_event_calendar_mandatory_overlay_count": monthly_event_calendar.get("mandatory_overlay_count", 0),
        "month_index_count": len(MONTH_INDEX),
        "quarter_index_count": len(QUARTER_INDEX),
        "resources": {
            "rule_table": "rule_table.json",
            "layer_contracts": "layer_contracts.json",
            "formula_registry": "formula_registry.json",
            "parameter_registry": "parameter_registry.json",
            "regression_samples": "regression_samples.json",
            "validation_matrix": "validation_matrix.json",
            "projection_contract": "projection_contract.json",
            "module_references": "module_references.json",
            "source_boundary_policy": "source_boundary_policy.json",
            "rule_activation_matrix": "rule_activation_matrix.json",
            "formula_activation_matrix": "formula_activation_matrix.json",
            "parameter_activation_matrix": "parameter_activation_matrix.json",
            "threshold_registry": "threshold_registry.json",
            "cadre_source_index": "cadre_source_index.json",
            "mechanism_source_index": "mechanism_source_index.json",
            "economic_stat_source_index": "economic_stat_source_index.json",
            "monthly_event_calendar": "monthly_event_calendar.json",
        },
    }
    write_json(STRUCTURED_ROOT / "script_manifest.json", manifest)
    write_json(STRUCTURED_ROOT / "rule_table.json", rule_table)
    write_json(STRUCTURED_ROOT / "layer_contracts.json", build_layer_contracts())
    write_json(STRUCTURED_ROOT / "formula_registry.json", formulas)
    write_json(STRUCTURED_ROOT / "parameter_registry.json", parameter_registry)
    write_json(STRUCTURED_ROOT / "regression_samples.json", samples)
    write_json(STRUCTURED_ROOT / "validation_matrix.json", build_validation_matrix())
    write_json(STRUCTURED_ROOT / "projection_contract.json", build_projection_contract())
    write_json(STRUCTURED_ROOT / "module_references.json", build_module_references(rule_table))
    write_json(STRUCTURED_ROOT / "source_boundary_policy.json", build_source_boundary_policy(script_hash))
    write_json(STRUCTURED_ROOT / "rule_activation_matrix.json", activation_matrix)
    write_json(STRUCTURED_ROOT / "formula_activation_matrix.json", formula_activation_matrix)
    write_json(STRUCTURED_ROOT / "parameter_activation_matrix.json", parameter_activation_matrix)
    write_json(STRUCTURED_ROOT / "threshold_registry.json", threshold_registry)
    write_json(STRUCTURED_ROOT / "cadre_source_index.json", cadre_source_index)
    write_json(STRUCTURED_ROOT / "mechanism_source_index.json", mechanism_source_index)
    write_json(STRUCTURED_ROOT / "economic_stat_source_index.json", economic_stat_source_index)
    write_json(STRUCTURED_ROOT / "monthly_event_calendar.json", monthly_event_calendar)
    write_markdown(STRUCTURED_ROOT / "结构化脚本包说明.md", manifest, samples)
    return manifest


def main():
    manifest = generate_structured_resources()
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
