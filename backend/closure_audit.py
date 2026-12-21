import hashlib
import re
from collections import Counter
from datetime import datetime
from pathlib import Path

try:
    from .calendar_index import MONTH_INDEX, QUARTER_INDEX
    from .model_adapter import politburo_faction_pressure_modifier
    from .numeric_flow_guard import numeric_flows_as_list
except ImportError:
    from calendar_index import MONTH_INDEX, QUARTER_INDEX
    from model_adapter import politburo_faction_pressure_modifier
    from numeric_flow_guard import numeric_flows_as_list


REQUIRED_RULE_FIELDS = [
    "rule_id",
    "rule_name",
    "trigger_condition",
    "input_fields",
    "output_fields",
    "priority",
    "enabled",
    "visibility_level",
    "validation_method",
    "failure_code",
    "rule_source_role",
    "conflict_resolution",
    "supersedes_scope",
    "superseded_by_rule_id",
    "candidate_generation_policy",
    "validation_policy",
    "conflict_failure_code",
    "source_paragraph_id",
    "source_excerpt",
    "rule_calculation_type",
    "linked_formula_ids",
    "linked_runtime_function",
    "input_snapshot_required",
    "output_snapshot_required",
    "recompute_required",
    "frontend_visibility_policy",
    "regression_sample_ids",
]

REQUIRED_FORMULA_FIELDS = [
    "formula_id",
    "formula_name",
    "formula_type",
    "calculation_expression",
    "runtime_function",
    "input_fields",
    "output_fields",
    "source_rule_ids",
    "source_paragraph_ids",
    "validation_method",
    "recompute_test_id",
    "tolerance",
    "hard_or_soft_constraint",
    "frontend_summary_mapping",
    "failure_code",
    "enabled",
    "runtime_binding_level",
    "runtime_handler_kind",
    "runtime_dispatch_family",
    "actual_runtime_method",
    "runtime_recompute_contract",
]

ALLOWED_FORMULA_TYPES = {
    "deterministic",
    "weighted",
    "threshold",
    "probabilistic_range",
    "procedural_gate",
    "visibility_gate",
}

ALLOWED_RULE_CALCULATION_TYPES = {
    "hard_numeric_formula",
    "procedural_legality",
    "visibility_projection",
    "narrative_constraint",
    "regression_audit",
}

REQUIRED_FORMULA_IDS = [
    "FORM-UNION-001",
    "FORM-FISCAL-001",
    "FORM-FISCAL-002",
    "FORM-FISCAL-003",
    "FORM-FISCAL-004",
    "FORM-NONLINEAR-001",
    "FORM-DIRECTIVE-SEM-001",
    "FORM-ACTOR-001",
    "FORM-POLITBURO-001",
    "FORM-REPUBLIC-001",
    "FORM-MILITARY-001",
    "FORM-COMPLEXITY-001",
    "FORM-CADRE-001",
    "FORM-ENDGAME-001",
    "FORM-CROSS-SYSTEM-001",
    "FORM-AUTHORITY-LOCUS-001",
]

REQUIRED_REGRESSION_SAMPLE_WINDOWS = {
    "REG-M01-ANTI-ALCOHOL": ("M01", "1985-06"),
    "REG-1987-ENTERPRISE-LAW": ("M26", "1987-07"),
    "REG-1988-COOPERATIVE-LAW": ("M36", "1988-05"),
    "REG-1989-MINERS-STRIKE": ("M50", "1989-07"),
    "REG-1991-CURRENCY-REFORM": ("M68", "1991-01"),
    "REG-POLITBURO-FACTION-SPLIT": ("M56", "1990-01"),
    "REG-M75-M79-ENDGAME": ("M75-M79", "1991-08..1991-12"),
}

CONTROLLED_AGGREGATE_RUNTIME_ENTRYPOINTS = {
    "ProjectionBuilder.build_and_projection_consistency_failures",
    "RegressionRunner.run_static_and_dynamic_suite",
    "ValidationEngine.check_numeric_flows_and_check_union_indicator_state_closure",
    "ValidationEngine.load_weights_and_validate.overall_score_gate",
    "ValidationEngine.validate.formula_and_settlement_checks",
    "ValidationEngine.validate.hard_state_and_ledger_linkage",
    "ValidationEngine.validate.month_continuity",
    "ValidationEngine.validate.visibility_and_projection_checks",
    "ValidationEngine.check_mechanism_call_audit_and_domain_specific_checks",
    "ValidationEngine.check_cross_system_transmission",
    "MockRegressionAdapter.build_indicator_deltas.base_indicator_deltas",
    "MockRegressionAdapter.directive_indicator_deltas",
    "MockRegressionAdapter.historical_pressure_indicator_deltas",
    "MockRegressionAdapter.military_fatigue",
    "MockRegressionAdapter.military_readiness",
    "MockRegressionAdapter.monthly_rollover_indicator_deltas",
    "MockRegressionAdapter.workstream_indicator_deltas",
    "normalize_directive_and_check_directive_routing",
}

UNVERIFIED_EXIT_WINDOW_START = "2001-02"
UNVERIFIED_EXIT_WINDOW_END = "2004-01"
APP_ROOT = Path(__file__).resolve().parents[1]
UNVERIFIED_EXIT_REASONS = {
    "长期病休",
    "交通事故",
    "到龄退休",
    "严重心血管疾病",
    "手术后长期康复",
    "家庭健康原因",
    "地方任职调整后离岗",
    "纪律审查期间停止履职",
    "疗养期间不再返岗",
    "专业岗位改聘顾问",
    "机构撤并后退出实职",
    "海外医疗滞留",
}

REQUIRED_RULE_ACTIVATION_FIELDS = [
    "rule_id",
    "enabled",
    "module",
    "activation_scope",
    "runtime_layer",
    "runtime_entrypoint",
    "validation_method",
    "failure_code",
    "source_paragraph_id",
    "rule_source_role",
    "conflict_resolution",
    "supersedes_scope",
    "superseded_by_rule_id",
    "candidate_generation_policy",
    "validation_policy",
    "conflict_failure_code",
    "closure_audit",
]

REQUIRED_FORMULA_ACTIVATION_FIELDS = [
    "formula_id",
    "enabled",
    "runtime_layer",
    "runtime_entrypoint",
    "candidate_paths",
    "applicability",
    "audit_method",
    "validation_method",
    "failure_code",
    "source_rule_ids",
    "source_paragraph_ids",
    "closure_audit",
]

REQUIRED_PARAMETER_ACTIVATION_FIELDS = [
    "parameter_group",
    "parameter_path",
    "enabled",
    "runtime_layer",
    "runtime_entrypoint",
    "candidate_paths",
    "applicability",
    "audit_method",
    "validation_method",
    "failure_code",
    "source_rule_ids",
    "source_paragraph_ids",
    "closure_audit",
]

REQUIRED_THRESHOLD_FIELDS = [
    "threshold_id",
    "threshold_name",
    "enabled",
    "source_rule_id",
    "source_paragraph_id",
    "source_excerpt",
    "trigger_condition",
    "input_fields",
    "output_fields",
    "runtime_layer",
    "runtime_entrypoint",
    "visibility_level",
    "validation_method",
    "failure_code",
    "closure_audit",
]

REQUIRED_PARAMETER_SOURCE_GROUPS = [
    "base_indicator_deltas",
    "directive_indicator_deltas",
    "workstream_indicator_deltas",
    "monthly_rollover_indicator_deltas",
    "historical_pressure_indicator_deltas",
    "fiscal_flow_deltas",
    "fiscal_magnitude_defaults",
    "external_economic_deltas",
    "republic_risk_deltas",
    "military_readiness_deltas",
    "military_fatigue_deltas",
    "politburo_vote",
]

FORBIDDEN_FRONTEND_KEYS = [
    "hidden_backend",
    "monthly_candidate",
    "hard_state_candidate",
    "state_delta",
    "formula_registry",
    "parameter_registry",
    "rule_call_table",
    "rule_refs",
    "formula_refs",
    "gap_matrix",
    "defect_matrix",
    "validation_report",
    "model_call",
    "model_source",
    "model_label",
    "failure_kind",
    "source_rule_ids",
    "source_paragraph_ids",
    "source_excerpt",
    "source_boundary_policy",
    "external_fact_checks",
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
    "policy_effect_matrix",
    "cross_system_transmission_state",
    "mechanism_invocation_ledger",
    "mechanism_call_audit",
    "actor_preference_matrix",
    "actor_initiative_queue",
    "mechanism_source_index",
    "economic_stat_source_index",
    "validation_rule_state",
    "personnel_registry",
    "personnel_permission_matrix",
    "endgame_fact_full_matrix",
    "endgame_formula_full_matrix",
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
]

FORBIDDEN_FRONTEND_PATTERNS = [
    ("FORM-*", re.compile(r"\bFORM-[A-Z0-9-]+", re.IGNORECASE)),
    ("RULE-*", re.compile(r"\bRULE-[A-Z0-9-]+", re.IGNORECASE)),
    ("GAP-*", re.compile(r"\bGAP-[A-Z0-9-]+", re.IGNORECASE)),
    ("HARD-GATE", re.compile(r"\bHARD-GATE(?:-[A-Z0-9-]+)?", re.IGNORECASE)),
    ("JSON-SCHEMA", re.compile(r"\bJSON\s+Schema\b", re.IGNORECASE)),
    ("VALIDATION-RUN", re.compile(r"\bvalidation[_ -]?run[s]?\b", re.IGNORECASE)),
]


class ClosureAuditor:
    def __init__(self, script_index):
        self.script_index = script_index
        self.resources = script_index.structured_resources or {}

    def run_static_audit(self):
        checks = [
            self.audit_month_index(),
            self.audit_quarter_index(),
            self.audit_rule_table(),
            self.audit_rule_activation_matrix(),
            self.audit_formula_registry(),
            self.audit_formula_activation_matrix(),
            self.audit_parameter_registry(),
            self.audit_parameter_activation_matrix(),
            self.audit_threshold_registry(),
            self.audit_runtime_entrypoints(),
            self.audit_source_boundary_policy(),
            self.audit_model_adapter_contract(),
            self.audit_cadre_source_index(),
            self.audit_mechanism_source_index(),
            self.audit_economic_stat_source_index(),
            self.audit_monthly_event_calendar(),
            self.audit_layer_contracts(),
            self.audit_regression_samples(),
            self.audit_visibility_contract(),
        ]
        passed = sum(1 for item in checks if item["passed"])
        return {
            "audit_id": "CLOSURE-%s" % datetime.utcnow().strftime("%Y%m%d%H%M%S"),
            "audit_type": "script_static_closure",
            "passed": passed == len(checks),
            "passed_count": passed,
            "failed_count": len(checks) - passed,
            "checks": checks,
        }

    def audit_candidate(self, candidate, validation_report, projection):
        checks = [
            self.audit_candidate_source_boundary(candidate),
            self.audit_candidate_hard_state(candidate),
            self.audit_candidate_numeric_flows(candidate),
            self.audit_candidate_historical_pressure(candidate),
            self.audit_candidate_fiscal_balance(candidate),
            self.audit_candidate_policy_effect_matrix(candidate),
            self.audit_candidate_validation_rule_state(candidate),
            self.audit_candidate_politburo_vote(candidate),
            self.audit_candidate_binding_vote_snapshots(candidate),
            self.audit_candidate_successor_composition_gate(candidate),
            self.audit_candidate_cadre_feedback_memory(candidate),
            self.audit_candidate_membership_snapshot(candidate),
            self.audit_candidate_personnel_legality(candidate),
            self.audit_candidate_republic_aggregate(candidate),
            self.audit_candidate_military_readiness(candidate),
            self.audit_candidate_endgame_fact_mapping(candidate),
            self.audit_candidate_policy_balance(candidate),
            self.audit_candidate_visibility(projection),
            self.audit_candidate_validation(validation_report),
        ]
        passed = sum(1 for item in checks if item["passed"])
        return {
            "audit_id": "TURN-CLOSURE-%s-%s"
            % (candidate.get("month_id", "UNKNOWN"), datetime.utcnow().strftime("%Y%m%d%H%M%S")),
            "audit_type": "monthly_turn_closure",
            "month_id": candidate.get("month_id"),
            "passed": passed == len(checks),
            "passed_count": passed,
            "failed_count": len(checks) - passed,
            "checks": checks,
        }

    def audit_month_index(self):
        failures = []
        if len(MONTH_INDEX) != 79:
            failures.append("month index count is %d, expected 79" % len(MONTH_INDEX))
        if MONTH_INDEX[0]["month_id"] != "M01" or MONTH_INDEX[0]["year_month"] != "1985-06":
            failures.append("month index must start at M01 / 1985-06")
        if MONTH_INDEX[-1]["month_id"] != "M79" or MONTH_INDEX[-1]["year_month"] != "1991-12":
            failures.append("month index must end at M79 / 1991-12")
        for idx, item in enumerate(MONTH_INDEX, 1):
            expected_id = "M%02d" % idx
            if item["month_id"] != expected_id or item["ordinal"] != idx:
                failures.append("month ordinal mismatch at %s" % expected_id)
                break
            if idx > 1 and not next_year_month(MONTH_INDEX[idx - 2]["year_month"]) == item["year_month"]:
                failures.append("calendar gap before %s" % item["month_id"])
                break
        return check("month_index_M01_M79", failures, "M01-M79 月份索引必须连续且不可跳月")

    def audit_quarter_index(self):
        failures = []
        if len(QUARTER_INDEX) != 26:
            failures.append("quarter index count is %d, expected 26" % len(QUARTER_INDEX))
        for idx, item in enumerate(QUARTER_INDEX, 1):
            expected_id = "Q%02d" % idx
            if item["quarter_id"] != expected_id:
                failures.append("quarter id mismatch at %s" % expected_id)
                break
            if not item["month_id"].startswith("M"):
                failures.append("quarter %s missing month link" % expected_id)
                break
        if QUARTER_INDEX and QUARTER_INDEX[-1]["month_id"] != "M79":
            failures.append("Q26 must bind to M79 endgame quarter audit")
        return check("quarter_index_Q01_Q26", failures, "Q01-Q26 季度审计节点必须完整")

    def audit_rule_table(self):
        rules = self.resources.get("rule_table") or self.script_index.rule_catalog or []
        failures = []
        if not rules:
            failures.append("rule table is empty")
        missing = 0
        amendment_rules = []
        for rule in rules:
            absent = [field for field in REQUIRED_RULE_FIELDS if field not in rule or rule.get(field) in (None, "")]
            if absent:
                missing += 1
                continue
            role = rule.get("rule_source_role")
            if role not in ("canonical_primary", "reference_rule", "amendment_primary"):
                failures.append("rule %s has invalid rule_source_role" % rule.get("rule_id"))
                break
            if role == "amendment_primary":
                amendment_rules.append(rule.get("rule_id"))
                if rule.get("priority") != "P0" or rule.get("conflict_resolution") != "amendment_overrides_conflicting_legacy_rules":
                    failures.append("amendment rule %s lacks override priority" % rule.get("rule_id"))
                    break
            if role == "reference_rule" and rule.get("superseded_by_rule_id") != rule.get("canonical_rule_id"):
                failures.append("reference rule %s does not point to canonical rule" % rule.get("rule_id"))
                break
            if rule.get("rule_calculation_type") not in ALLOWED_RULE_CALCULATION_TYPES:
                failures.append("rule %s has invalid rule_calculation_type" % rule.get("rule_id"))
                break
            if not rule.get("linked_formula_ids") and rule.get("rule_calculation_type") == "hard_numeric_formula":
                failures.append("numeric rule %s lacks linked_formula_ids" % rule.get("rule_id"))
                break
            if not rule.get("linked_runtime_function"):
                failures.append("rule %s lacks linked_runtime_function" % rule.get("rule_id"))
                break
        if missing:
            failures.append("%d rules miss required structured fields" % missing)
        if not amendment_rules:
            failures.append("no amendment_primary rules found")
        if len(rules) < 100:
            failures.append("rule table too small to represent full script")
        disabled = [rule.get("rule_id") for rule in rules if rule.get("enabled") is not True]
        if disabled:
            failures.append("disabled rules found: %s" % ", ".join(str(x) for x in disabled[:8]))
        return check("structured_rule_table", failures, "自然语言规则必须转为带字段的规则表")

    def audit_formula_registry(self):
        formulas = self.resources.get("formula_registry") or self.script_index.formula_registry or []
        formula_ids = set(item.get("formula_id") for item in formulas)
        failures = [formula_id for formula_id in REQUIRED_FORMULA_IDS if formula_id not in formula_ids]
        bad_rows = [
            item.get("formula_id")
            for item in formulas
            if any(item.get(field) in (None, "", [], {}) for field in REQUIRED_FORMULA_FIELDS)
        ]
        messages = []
        if failures:
            messages.append("missing formulas: %s" % ", ".join(failures))
        if bad_rows:
            messages.append("formula rows missing executable closure fields: %s" % ", ".join(str(x) for x in bad_rows[:8]))
        invalid_types = [
            item.get("formula_id")
            for item in formulas
            if item.get("formula_type") not in ALLOWED_FORMULA_TYPES
        ]
        if invalid_types:
            messages.append("formula rows have invalid formula_type: %s" % ", ".join(str(x) for x in invalid_types[:8]))
        invalid_runtime_bindings = [
            item.get("formula_id")
            for item in formulas
            if item.get("runtime_binding_level") not in {"direct_formula_method", "formula_id_alias_to_domain_dispatch"}
            or item.get("runtime_handler_kind") not in {"concrete_formula_method", "domain_specific_method"}
            or item.get("actual_runtime_method") != item.get("runtime_dispatch_method")
            or not str(item.get("runtime_recompute_contract") or "").startswith(str(item.get("formula_id") or ""))
        ]
        if invalid_runtime_bindings:
            messages.append("formula runtime binding metadata invalid: %s" % ", ".join(str(x) for x in invalid_runtime_bindings[:8]))
        expressions = Counter(str(item.get("calculation_expression") or "") for item in formulas)
        runtimes = Counter(str(item.get("runtime_function") or "") for item in formulas)
        binding_levels = Counter(str(item.get("runtime_binding_level") or "") for item in formulas)
        old_templates = {
            "weighted_delta = sum(input_i * versioned_weight_i); apply registered min/default/max weights, threshold bands, lag and clamp; no net benefit may appear without offset source.",
            "deterministic_gate: verify authority, eligible actors, formal procedure, quorum or appointment path; output legality_grade and block success when gate fails.",
            "threshold_zone = registered_threshold(input_fields); zone transition controls output state, lag, review month and irreversible/critical flags.",
            "output = deterministic_runtime_function(input_snapshot); numeric values use clamp(pre_value + raw_delta + modifier, 0, 100) where applicable.",
        }
        old_template_count = sum(expressions.get(template, 0) for template in old_templates)
        if old_template_count:
            messages.append("formula registry still uses %d generic calculation templates" % old_template_count)
        if formulas and len(expressions) < min(40, max(12, len(formulas) // 4)):
            messages.append("calculation_expression diversity too low: %d unique for %d formulas" % (len(expressions), len(formulas)))
        if formulas:
            top_expression, top_expression_count = expressions.most_common(1)[0]
            if top_expression_count > max(30, len(formulas) // 4):
                messages.append("one calculation_expression is reused by %d formulas" % top_expression_count)
            top_runtime, top_runtime_count = runtimes.most_common(1)[0]
            if top_runtime == "ValidationEngine.check_mechanism_call_audit_and_domain_specific_checks" and top_runtime_count > max(25, len(formulas) // 5):
                messages.append("generic mechanism audit runtime is reused by %d formulas" % top_runtime_count)
            if top_runtime_count > max(6, len(formulas) // 20):
                messages.append("one runtime_function is reused by %d formulas" % top_runtime_count)
            formula_specific = [
                item.get("formula_id")
                for item in formulas
                if str(item.get("runtime_function") or "").startswith("ValidationEngine.recompute_formula_")
            ]
            if len(formula_specific) < int(len(formulas) * 0.80):
                messages.append("formula-specific runtime coverage too low: %d/%d" % (len(formula_specific), len(formulas)))
            mismatched_specific = []
            for item in formulas:
                formula_id = item.get("formula_id") or ""
                expected_runtime = "ValidationEngine.recompute_formula_%s" % formula_id.replace("-", "_")
                runtime = item.get("runtime_function")
                if runtime and str(runtime).startswith("ValidationEngine.recompute_formula_") and runtime != expected_runtime:
                    mismatched_specific.append(formula_id)
                    break
            if mismatched_specific:
                messages.append("formula-specific runtime naming mismatch: %s" % ",".join(mismatched_specific[:5]))
            if len(runtimes) < 20:
                messages.append("runtime_function diversity too low: %d unique runtime functions" % len(runtimes))
            if binding_levels.get("direct_formula_method", 0) == 0:
                messages.append("formula registry lacks any direct formula runtime binding")
            if binding_levels.get("formula_id_alias_to_domain_dispatch", 0) == len(formulas):
                messages.append("formula registry only aliases formula ids to domain dispatch methods")
        return check("formula_registry", messages, "核心公式必须统一编号并可复核")

    def audit_formula_activation_matrix(self):
        formulas = self.resources.get("formula_registry") or []
        rows = self.resources.get("formula_activation_matrix") or []
        failures = []
        if not rows:
            failures.append("formula_activation_matrix missing")
            return check("formula_activation_matrix", failures, "每个登记公式必须绑定运行入口、候选字段路径和适用范围")
        formulas_by_id = {formula.get("formula_id"): formula for formula in formulas if formula.get("formula_id")}
        formula_ids = set(formulas_by_id)
        row_ids = set()
        for row in rows:
            formula_id = row.get("formula_id")
            row_ids.add(formula_id)
            missing = [field for field in REQUIRED_FORMULA_ACTIVATION_FIELDS if row.get(field) in (None, "", [], {})]
            if missing:
                failures.append("formula activation row %s missing %s" % (formula_id, ",".join(missing)))
                break
            if row.get("enabled") is not True:
                failures.append("formula activation row %s disabled" % formula_id)
                break
            if row.get("runtime_layer") != "validation":
                failures.append("formula activation row %s runtime_layer invalid" % formula_id)
                break
            if not row.get("runtime_entrypoint") or not row.get("candidate_paths"):
                failures.append("formula activation row %s runtime binding incomplete" % formula_id)
                break
            formula = formulas_by_id.get(formula_id)
            if not formula:
                failures.append("formula activation row %s outside formula registry" % formula_id)
                break
            if row.get("runtime_entrypoint") != formula.get("runtime_function"):
                failures.append("formula activation row %s runtime_entrypoint does not match formula runtime_function" % formula_id)
                break
            for key in ("validation_method", "failure_code", "source_rule_ids", "source_paragraph_ids"):
                if row.get(key) != formula.get(key):
                    failures.append("formula activation row %s %s mismatch" % (formula_id, key))
                    break
            if failures and failures[-1].startswith("formula activation row %s " % formula_id):
                break
        missing_rows = sorted(formula_ids.difference(row_ids))
        extra_rows = sorted(row_id for row_id in row_ids.difference(formula_ids) if row_id)
        if missing_rows:
            failures.append("formulas missing activation rows: %s" % ", ".join(missing_rows[:8]))
        if extra_rows:
            failures.append("formula activation rows outside registry: %s" % ", ".join(extra_rows[:8]))
        if len(rows) != len(formulas):
            failures.append("formula activation row count %d does not match formula count %d" % (len(rows), len(formulas)))
        return check("formula_activation_matrix", failures, "每个登记公式必须绑定运行入口、候选字段路径和适用范围")

    def audit_rule_activation_matrix(self):
        rules = self.resources.get("rule_table") or []
        rows = self.resources.get("rule_activation_matrix") or []
        failures = []
        if not rows:
            failures.append("rule_activation_matrix missing")
            return check("rule_activation_matrix", failures, "每条结构化规则必须绑定运行层、入口和审计方式")
        rule_ids = {rule.get("rule_id") for rule in rules if rule.get("rule_id")}
        rule_by_id = {rule.get("rule_id"): rule for rule in rules if rule.get("rule_id")}
        row_ids = set()
        for row in rows:
            rule_id = row.get("rule_id")
            row_ids.add(rule_id)
            missing = [field for field in REQUIRED_RULE_ACTIVATION_FIELDS if row.get(field) in (None, "", [], {})]
            if missing:
                failures.append("activation row %s missing %s" % (rule_id, ",".join(missing)))
                break
            if row.get("enabled") is not True:
                failures.append("activation row %s disabled" % rule_id)
                break
            if row.get("runtime_layer") not in ("backend_state", "validation", "projection"):
                failures.append("activation row %s runtime_layer invalid" % rule_id)
                break
            if not row.get("runtime_entrypoint"):
                failures.append("activation row %s runtime_entrypoint missing" % rule_id)
                break
            source_rule = rule_by_id.get(rule_id) or {}
            for key in (
                "rule_source_role",
                "conflict_resolution",
                "supersedes_scope",
                "superseded_by_rule_id",
                "candidate_generation_policy",
                "validation_policy",
                "conflict_failure_code",
            ):
                if row.get(key) != source_rule.get(key):
                    failures.append("activation row %s %s mismatch" % (rule_id, key))
                    break
            if failures and failures[-1].startswith("activation row %s " % rule_id):
                break
        missing_rows = sorted(rule_ids.difference(row_ids))
        extra_rows = sorted(row_id for row_id in row_ids.difference(rule_ids) if row_id)
        if missing_rows:
            failures.append("rules missing activation rows: %s" % ", ".join(missing_rows[:8]))
        if extra_rows:
            failures.append("activation rows outside rule table: %s" % ", ".join(extra_rows[:8]))
        if len(rows) != len(rules):
            failures.append("activation row count %d does not match rule count %d" % (len(rows), len(rules)))
        return check("rule_activation_matrix", failures, "每条结构化规则必须绑定运行层、入口和审计方式")

    def audit_parameter_registry(self):
        registry = self.resources.get("parameter_registry") or {}
        model_parameters = registry.get("model_parameters") or {}
        messages = []
        source_policy = registry.get("source_policy") or {}
        if source_policy.get("basis") != "locked_docx_structured_rule_table":
            messages.append("parameter source policy does not bind to locked DOCX rule table")
        missing = []
        for group in REQUIRED_PARAMETER_SOURCE_GROUPS:
            row = model_parameters.get(group) or {}
            if not row.get("source_rule_ids") or not row.get("source_paragraph_ids"):
                missing.append(group)
        if missing:
            messages.append("parameter groups missing script source: %s" % ", ".join(missing[:8]))
        return check("parameter_registry_sources", messages, "数值参数必须来自锁定脚本规则并限定外部资料用途")

    def audit_parameter_activation_matrix(self):
        rows = self.resources.get("parameter_activation_matrix") or []
        expected_groups = set(REQUIRED_PARAMETER_SOURCE_GROUPS + ["score_thresholds"])
        failures = []
        if not rows:
            failures.append("parameter_activation_matrix missing")
            return check("parameter_activation_matrix", failures, "每组可调参数必须绑定运行入口、候选字段路径和来源规则")
        row_groups = set()
        for row in rows:
            group = row.get("parameter_group")
            row_groups.add(group)
            missing = [field for field in REQUIRED_PARAMETER_ACTIVATION_FIELDS if row.get(field) in (None, "", [], {})]
            if missing:
                failures.append("parameter activation row %s missing %s" % (group, ",".join(missing)))
                break
            if row.get("enabled") is not True:
                failures.append("parameter activation row %s disabled" % group)
                break
            if row.get("runtime_layer") not in ("validation", "model_candidate_and_validation"):
                failures.append("parameter activation row %s runtime_layer invalid" % group)
                break
            if group not in expected_groups:
                failures.append("parameter activation row %s outside required groups" % group)
                break
        missing_groups = sorted(expected_groups.difference(row_groups))
        if missing_groups:
            failures.append("parameter groups missing activation rows: %s" % ", ".join(missing_groups[:8]))
        if len(rows) != len(expected_groups):
            failures.append("parameter activation row count %d does not match expected %d" % (len(rows), len(expected_groups)))
        return check("parameter_activation_matrix", failures, "每组可调参数必须绑定运行入口、候选字段路径和来源规则")

    def audit_threshold_registry(self):
        thresholds = self.resources.get("threshold_registry") or []
        rules = self.resources.get("rule_table") or []
        rule_ids = {rule.get("rule_id") for rule in rules if rule.get("rule_id")}
        failures = []
        if not thresholds:
            failures.append("threshold_registry missing")
            return check("threshold_registry", failures, "脚本中的触发阈值和硬门槛必须登记并绑定校验入口")
        seen = set()
        for row in thresholds:
            threshold_id = row.get("threshold_id")
            if threshold_id in seen:
                failures.append("duplicate threshold row %s" % threshold_id)
                break
            seen.add(threshold_id)
            missing = [field for field in REQUIRED_THRESHOLD_FIELDS if row.get(field) in (None, "", [], {})]
            if missing:
                failures.append("threshold row %s missing %s" % (threshold_id, ",".join(missing)))
                break
            if row.get("enabled") is not True:
                failures.append("threshold row %s disabled" % threshold_id)
                break
            if row.get("runtime_layer") != "validation" or row.get("visibility_level") != "validation":
                failures.append("threshold row %s runtime/visibility invalid" % threshold_id)
                break
            if row.get("source_rule_id") not in rule_ids:
                failures.append("threshold row %s source rule outside rule table" % threshold_id)
                break
        return check("threshold_registry", failures, "脚本中的触发阈值和硬门槛必须登记并绑定校验入口")

    def audit_runtime_entrypoints(self):
        failures = []
        rows = []
        for resource_name in (
            "rule_activation_matrix",
            "formula_activation_matrix",
            "parameter_activation_matrix",
            "threshold_registry",
        ):
            for row in self.resources.get(resource_name) or []:
                rows.append((resource_name, row.get("runtime_entrypoint")))
        if not rows:
            failures.append("no runtime entrypoints registered")
        checked = set()
        for resource_name, entrypoint in rows:
            if entrypoint in checked:
                continue
            checked.add(entrypoint)
            if not runtime_entrypoint_is_bound(entrypoint):
                failures.append("%s has unbound runtime_entrypoint: %s" % (resource_name, entrypoint))
                break
        return check(
            "runtime_entrypoints_bound",
            failures,
            "结构化规则、公式、参数和阈值的运行入口必须解析到真实代码或受控聚合入口",
        )

    def audit_source_boundary_policy(self):
        policy = self.resources.get("source_boundary_policy") or {}
        failures = []
        if not policy:
            failures.append("source_boundary_policy missing")
            return check(
                "source_boundary_policy",
                failures,
                "规则、机制、指数影响、公式和结算只能建立在锁定脚本全文之上",
            )
        for key in ("rule_basis", "mechanism_basis", "index_effect_basis", "formula_basis", "settlement_basis"):
            if policy.get(key) != "locked_docx_full_text":
                failures.append("%s is not locked_docx_full_text" % key)
        fact_policy = policy.get("external_fact_check") or {}
        if fact_policy.get("phase") != "during_simulation_only":
            failures.append("external fact check phase is not during_simulation_only")
        prohibited = set(fact_policy.get("prohibited_targets") or [])
        for key in ("rule_definition", "mechanism_definition", "index_delta", "formula_definition", "settlement_threshold"):
            if key not in prohibited:
                failures.append("external fact check prohibited targets missing %s" % key)
                break
        if policy.get("failure_code") != "SOURCE-BOUNDARY-INVALID":
            failures.append("source boundary failure code invalid")
        return check(
            "source_boundary_policy",
            failures,
            "联网核查只可作为推演过程中的人物、数据和事件资料核对，不能替代脚本规则或结算",
        )

    def audit_model_adapter_contract(self):
        failures = []
        files = {}
        for name in ("secrets.py", "model_adapter.py", "validation.py", "projection.py", "engine.py"):
            path = APP_ROOT / "backend" / name
            if not path.exists():
                failures.append("backend/%s missing" % name)
                continue
            files[name] = path.read_text(encoding="utf-8")
        if failures:
            return check("model_adapter_contract", failures, "模型只生成候选，本地校验器裁判并投影")

        secrets_text = files["secrets.py"]
        adapter_text = files["model_adapter.py"]
        validation_text = files["validation.py"]
        projection_text = files["projection.py"]
        engine_text = files["engine.py"]
        expected_snippets = [
            (secrets_text, "SUPPORTED_MODEL_PROFILES", "supported provider registry missing"),
            (secrets_text, '"qwen_3_5_plus"', "Qwen-3.5-plus provider missing"),
            (secrets_text, '"deepseek_v4_pro"', "Deepseek V4 Pro provider missing"),
            (secrets_text, '"qwen_3_6_plus"', "Qwen 3.6 Plus provider missing"),
            (secrets_text, '"deepseek_v4_flash"', "Deepseek V4 Flash provider missing"),
            (secrets_text, "model_config_ready_for_start", "start readiness gate missing"),
            (secrets_text, "connection_test_ok", "connection test state missing"),
            (secrets_text, "tested_key_hash", "tested key fingerprint missing"),
            (secrets_text, "https://api.openai.com/v1/responses", "Responses API endpoint missing"),
            (secrets_text, "chat/completions", "chat completions endpoint support missing"),
            (adapter_text, '"type": "json_schema"', "JSON schema response format missing"),
            (adapter_text, '"name": "MonthlyCandidateJSON"', "MonthlyCandidateJSON contract missing"),
            (adapter_text, "frontend_projection_candidate 只能为空对象", "model prompt must forbid direct frontend projection"),
            (adapter_text, "remote_first_no_sourceless_fallback", "source-first no-sourceless fallback policy missing"),
            (adapter_text, "never_store_or_display_plaintext", "secret no-plaintext policy missing"),
            (adapter_text, "local_validation_engine", "local validation owner missing"),
            (adapter_text, "legacy_pyc_requires_USSR_ALLOW_LEGACY_PYC", "legacy pyc explicit opt-in policy missing"),
            (adapter_text, "USSR_ALLOW_LEGACY_PYC", "legacy pyc environment gate missing"),
            (validation_text, "check_model_call_contract", "model call validator missing"),
            (validation_text, "model_call contains an API key pattern", "model call secret leak gate missing"),
            (validation_text, "source_validation_default", "source validation default policy missing"),
            (validation_text, "local_full_validation_runtime", "local full validation runtime contract missing"),
            (validation_text, "compatibility stub cannot pass without data", "validation compatibility methods must not be unconditional pass stubs"),
            (projection_text, "projection_forbidden_hits", "projection forbidden hit reporting missing"),
            (engine_text, "model_config_ready_for_start", "engine start gate missing"),
        ]
        for text, snippet, message in expected_snippets:
            if snippet not in text:
                failures.append(message)
        return check("model_adapter_contract", failures, "玩家选择远程接口，测试通过后启动，本地校验器裁判并投影")

    def audit_cadre_source_index(self):
        source_index = self.resources.get("cadre_source_index") or {}
        failures = []
        if not source_index:
            return check("cadre_source_index", ["cadre_source_index missing"], "干部来源 DOCX 必须进入后台机制闭环")

        sources = source_index.get("sources") or []
        if int(source_index.get("source_count") or 0) < 8 or len(sources) < 8:
            failures.append("cadre source index must include eight supplied DOCX files")
        source_types = {row.get("source_type") for row in sources}
        if "cpsu_cc_apparatus_departments" not in source_types:
            failures.append("CPSU CC apparatus source is not indexed")
        if "cpsu_politburo_secretariat" not in source_types:
            failures.append("CPSU politburo and secretariat source is not indexed")
        if "supreme_soviet_presidium_committees" not in source_types:
            failures.append("Supreme Soviet presidium and committees source is not indexed")
        if "ambassadors_major_posts" not in source_types:
            failures.append("ambassadors and major overseas posts source is not indexed")
        if "social_orgs_enterprises" not in source_types:
            failures.append("social organizations and major enterprises source is not indexed")
        if int(source_index.get("table_count") or 0) < 180:
            failures.append("cadre table count below expected floor")
        if int(source_index.get("person_row_count") or 0) < 250:
            failures.append("cadre person row count below expected floor")
        if int(source_index.get("institution_row_count") or 0) < 130:
            failures.append("cadre institution row count below expected floor")

        cpsu_source_ids = {
            row.get("source_id")
            for row in sources
            if row.get("source_type") == "cpsu_cc_apparatus_departments"
        }
        politburo_secretariat_source_ids = {
            row.get("source_id")
            for row in sources
            if row.get("source_type") == "cpsu_politburo_secretariat"
        }
        supreme_soviet_source_ids = {
            row.get("source_id")
            for row in sources
            if row.get("source_type") == "supreme_soviet_presidium_committees"
        }
        ambassadors_source_ids = {
            row.get("source_id")
            for row in sources
            if row.get("source_type") == "ambassadors_major_posts"
        }
        social_enterprise_source_ids = {
            row.get("source_id")
            for row in sources
            if row.get("source_type") == "social_orgs_enterprises"
        }
        for row in sources:
            package_path = row.get("local_package_path")
            expected_hash = row.get("file_sha256")
            if not package_path or not expected_hash:
                failures.append("cadre source %s missing local path or hash" % row.get("source_id"))
                break
            source_path = APP_ROOT / package_path
            if not source_path.exists():
                failures.append("cadre source file missing: %s" % package_path)
                break
            actual_hash = sha256_file(source_path)
            if actual_hash != expected_hash:
                failures.append("cadre source hash mismatch: %s" % package_path)
                break

        actor_source_map = source_index.get("actor_source_map") or {}
        for actor_key in ("secretariat", "politburo"):
            actor_sources = set(actor_source_map.get(actor_key) or [])
            if not cpsu_source_ids.intersection(actor_sources):
                failures.append("%s actor source map missing CPSU CC apparatus source" % actor_key)
            if not politburo_secretariat_source_ids.intersection(actor_sources):
                failures.append("%s actor source map missing CPSU politburo-secretariat source" % actor_key)
        supreme_soviet_sources = set(actor_source_map.get("supreme_soviet") or [])
        if not supreme_soviet_source_ids.intersection(supreme_soviet_sources):
            failures.append("supreme_soviet actor source map missing Supreme Soviet source")
        international_sources = set(actor_source_map.get("international_counterparties") or [])
        if not ambassadors_source_ids.intersection(international_sources):
            failures.append("international_counterparties actor source map missing ambassadors source")
        diplomatic_sources = set(actor_source_map.get("diplomatic_corps") or [])
        if not ambassadors_source_ids.intersection(diplomatic_sources):
            failures.append("diplomatic_corps actor source map missing ambassadors source")
        for actor_key in ("worker_collectives", "major_enterprises", "intelligentsia_media", "national_movements", "union_ministries_local_departments"):
            actor_sources = set(actor_source_map.get(actor_key) or [])
            if not social_enterprise_source_ids.intersection(actor_sources):
                failures.append("%s actor source map missing social organizations and enterprises source" % actor_key)

        linked_formulas = {row.get("formula_id") for row in source_index.get("mechanism_links") or []}
        required_links = {"FORM-CADRE-001", "FORM-ACTOR-001", "FORM-DIRECTIVE-SEM-001", "FORM-POLITBURO-001", "FORM-FISCAL-001", "FORM-FISCAL-004", "FORM-REPUBLIC-001", "FORM-NONLINEAR-001", "FORM-ENDGAME-001"}
        if not required_links.issubset(linked_formulas):
            failures.append("cadre source mechanism links incomplete")
        return check("cadre_source_index", failures, "干部来源文件、人物机构行和行动者机制必须物理一致")

    def audit_mechanism_source_index(self):
        source_index = self.resources.get("mechanism_source_index") or {}
        failures = []
        if not source_index:
            return check("mechanism_source_index", ["mechanism_source_index missing"], "经济运行和政治派系机制材料必须进入后台公式闭环")

        sources = source_index.get("sources") or []
        if int(source_index.get("source_count") or 0) < 2 or len(sources) < 2:
            failures.append("mechanism source index must include two supplied DOCX files")
        if int(source_index.get("paragraph_count") or 0) < 300:
            failures.append("mechanism source paragraph count below expected floor")
        if int(source_index.get("table_count") or 0) < 15:
            failures.append("mechanism source table count below expected floor")
        if int(source_index.get("topic_row_count") or 0) < 20:
            failures.append("mechanism source topic row count below expected floor")

        source_types = {row.get("source_type") for row in sources}
        if "planned_economy" not in source_types:
            failures.append("planned economy mechanism source is not indexed")
        if "central_faction_struggle" not in source_types:
            failures.append("central faction struggle mechanism source is not indexed")

        for row in sources:
            package_path = row.get("local_package_path")
            expected_hash = row.get("file_sha256")
            if not package_path or not expected_hash:
                failures.append("mechanism source %s missing local path or hash" % row.get("source_id"))
                break
            source_path = APP_ROOT / package_path
            if not source_path.exists():
                failures.append("mechanism source file missing: %s" % package_path)
                break
            actual_hash = sha256_file(source_path)
            if actual_hash != expected_hash:
                failures.append("mechanism source hash mismatch: %s" % package_path)
                break
            if not any(int(count or 0) > 0 for count in (row.get("keyword_counts") or {}).values()):
                failures.append("mechanism source has no keyword evidence: %s" % row.get("source_id"))
                break

        links = source_index.get("mechanism_links") or []
        economy_link = next((row for row in links if row.get("source_type") == "planned_economy"), {})
        faction_link = next((row for row in links if row.get("source_type") == "central_faction_struggle"), {})
        required_economy_formulas = {"FORM-FISCAL-001", "FORM-FISCAL-002", "FORM-FISCAL-003", "FORM-FISCAL-004", "FORM-NONLINEAR-001", "FORM-COMPLEXITY-001", "FORM-REPUBLIC-001"}
        required_faction_formulas = {"FORM-ACTOR-001", "FORM-POLITBURO-001", "FORM-DIRECTIVE-SEM-001", "FORM-CADRE-001", "FORM-REPUBLIC-001", "FORM-NONLINEAR-001", "FORM-ENDGAME-001"}
        if not required_economy_formulas.issubset(set(economy_link.get("formula_ids") or [])):
            failures.append("planned economy mechanism formula links incomplete")
        if not required_faction_formulas.issubset(set(faction_link.get("formula_ids") or [])):
            failures.append("faction struggle mechanism formula links incomplete")

        formula_link_index = source_index.get("formula_link_index") or {}
        for formula_id in sorted(required_economy_formulas.union(required_faction_formulas)):
            if not formula_link_index.get(formula_id):
                failures.append("mechanism formula link missing %s" % formula_id)
                break
        indicator_link_index = source_index.get("indicator_link_index") or {}
        required_indicators = {"财政压力", "供应稳定", "企业执行力", "全党团结", "保守派压力", "共和国离心风险", "危机热度"}
        for field in sorted(required_indicators):
            if not indicator_link_index.get(field):
                failures.append("mechanism indicator link missing %s" % field)
                break

        settlement_objects = set((economy_link.get("settlement_objects") or []) + (faction_link.get("settlement_objects") or []))
        for required in ("fiscal_supply_money_balance", "nonlinear_lag_queue", "actor_preference_matrix", "politburo_vote_snapshot", "endgame_audit"):
            if required not in settlement_objects:
                failures.append("mechanism settlement object missing %s" % required)
                break

        return check("mechanism_source_index", failures, "经济运行、政治派系、公式、指标和非线性结算来源必须物理一致")

    def audit_economic_stat_source_index(self):
        source_index = self.resources.get("economic_stat_source_index") or {}
        failures = []
        if not source_index:
            return check("economic_stat_source_index", ["economic_stat_source_index missing"], "权威经济统计 PDF 必须进入经济基线和结算闭环")

        sources = source_index.get("sources") or []
        if int(source_index.get("source_count") or 0) < 7 or len(sources) < 7:
            failures.append("economic stat source index must include seven supplied PDF files")
        if int(source_index.get("page_count") or 0) < 1000:
            failures.append("economic stat source page count below expected floor")
        if int(source_index.get("baseline_row_count") or 0) < 35:
            failures.append("economic baseline dimension rows below expected floor")
        if int(source_index.get("linkage_count") or 0) < 7:
            failures.append("economic stat linkage count below expected floor")

        required_source_types = {
            "narhoz_1985_full",
            "narhoz_1987_apk",
            "narhoz_1987_material_production",
            "narhoz_1987_intensification",
            "narhoz_1987_capital_construction",
            "narhoz_1987_general_indicators",
            "mir_socializma_1986",
        }
        source_types = {row.get("source_type") for row in sources}
        if not required_source_types.issubset(source_types):
            failures.append("economic stat source types incomplete")

        for row in sources:
            package_path = row.get("local_package_path")
            expected_hash = row.get("file_sha256")
            if not package_path or not expected_hash:
                failures.append("economic stat source %s missing local path or hash" % row.get("source_id"))
                break
            source_path = APP_ROOT / package_path
            if not source_path.exists():
                failures.append("economic stat source file missing: %s" % package_path)
                break
            actual_hash = sha256_file(source_path)
            if actual_hash != expected_hash:
                failures.append("economic stat source hash mismatch: %s" % package_path)
                break
            if int(row.get("page_count") or 0) <= 0 or int(row.get("file_size_bytes") or 0) <= 0:
                failures.append("economic stat source lacks page or byte evidence: %s" % row.get("source_id"))
                break

        required_formulas = {
            "FORM-FISCAL-001",
            "FORM-FISCAL-002",
            "FORM-FISCAL-003",
            "FORM-FISCAL-004",
            "FORM-NONLINEAR-001",
            "FORM-COMPLEXITY-001",
            "FORM-REPUBLIC-001",
        }
        formula_link_index = source_index.get("formula_link_index") or {}
        for formula_id in sorted(required_formulas):
            if not formula_link_index.get(formula_id):
                failures.append("economic stat formula link missing %s" % formula_id)
                break

        indicator_link_index = source_index.get("indicator_link_index") or {}
        required_indicators = {"财政压力", "供应稳定", "企业执行力", "群众支持", "共和国离心风险", "国际环境", "危机热度"}
        for field in sorted(required_indicators):
            if not indicator_link_index.get(field):
                failures.append("economic stat indicator link missing %s" % field)
                break

        baseline_dimension_index = source_index.get("baseline_dimension_index") or {}
        required_dimensions = {"national_income", "industrial_output", "agriculture", "capital_construction", "cmea_trade", "external_credit", "material_production"}
        for dimension in sorted(required_dimensions):
            if not baseline_dimension_index.get(dimension):
                failures.append("economic baseline dimension missing %s" % dimension)
                break

        settlement_objects = set()
        for row in source_index.get("economic_links") or []:
            settlement_objects.update(row.get("settlement_objects") or [])
        for required in ("historical_magnitude_account", "fiscal_supply_money_balance", "external_economic_constraints", "nonlinear_lag_queue", "republic_ledger"):
            if required not in settlement_objects:
                failures.append("economic settlement object missing %s" % required)
                break

        return check("economic_stat_source_index", failures, "权威经济统计 PDF、经济基线、公式、指标和非线性结算来源必须物理一致")

    def audit_monthly_event_calendar(self):
        calendar = self.resources.get("monthly_event_calendar") or {}
        failures = []
        if not calendar:
            return check("monthly_event_calendar", ["monthly_event_calendar missing"], "1000条全联盟影响事件年表必须进入月度事件日历")

        events = calendar.get("events") or []
        overlays = calendar.get("mandatory_overlays") or []
        if len(events) < 1000:
            failures.append("chronology event count is %d, expected at least 1000" % len(events))
        event_ids = [row.get("event_id") for row in events]
        if len(set(event_ids)) != len(event_ids):
            failures.append("monthly event calendar contains duplicate event_id")
        play_events = [row for row in events if row.get("timeline_scope") == "play_window"]
        if len(play_events) < 925:
            failures.append("play window event count is %d, expected at least 925" % len(play_events))
        months_with_events = {row.get("month_id") for row in play_events}
        missing_months = [item["month_id"] for item in MONTH_INDEX if item["month_id"] not in months_with_events]
        if missing_months:
            failures.append("calendar months without chronology events: %s" % ", ".join(missing_months[:8]))
        if len(overlays) != 62:
            failures.append("mandatory historical overlays count is %d, expected 62" % len(overlays))
        for row in play_events[:20]:
            for field in ("event_id", "month_id", "year_month", "title", "domain", "source_refs"):
                if row.get(field) in (None, "", [], {}):
                    failures.append("calendar row %s missing %s" % (row.get("event_id"), field))
                    break
            if failures and failures[-1].startswith("calendar row "):
                break
        return check("monthly_event_calendar", failures, "1000条全联盟影响事件年表必须进入月度事件日历")

    def audit_candidate_source_boundary(self, candidate):
        policy = self.resources.get("source_boundary_policy") or {}
        fact_policy = policy.get("external_fact_check") or {}
        allowed_scopes = set(fact_policy.get("allowed_scopes") or [])
        prohibited_targets = set(fact_policy.get("prohibited_targets") or [])
        hidden = candidate.get("hidden_backend") or {}
        external_checks = hidden.get("external_fact_checks")
        failures = []
        if not isinstance(external_checks, list) or not external_checks:
            failures.append("external fact check ledger missing")
            return check("candidate_source_boundary", failures, "每轮外部核查台账不得改变脚本规则、公式、指数影响或结算")
        for item in external_checks:
            missing = [
                key
                for key in (
                    "check_id",
                    "phase",
                    "scope",
                    "used_for",
                    "authority",
                    "source_snapshot_type",
                    "rules_basis",
                    "mechanics_basis",
                    "index_effect_basis",
                    "formula_basis",
                    "settlement_basis",
                    "can_modify_rules",
                    "can_modify_formulas",
                    "can_modify_settlement",
                    "visibility_level",
                )
                if item.get(key) in (None, "")
            ]
            if missing:
                failures.append("external fact check %s missing %s" % (item.get("check_id"), ",".join(missing)))
                break
            if item.get("phase") != "during_simulation":
                failures.append("external fact check phase is not during_simulation")
                break
            if item.get("scope") not in allowed_scopes:
                failures.append("external fact check scope is not allowed")
                break
            target = item.get("target") or item.get("used_for")
            if target in prohibited_targets:
                failures.append("external fact check targets prohibited source object")
                break
            if item.get("can_modify_rules") is not False or item.get("can_modify_formulas") is not False or item.get("can_modify_settlement") is not False:
                failures.append("external fact check can modify rules, formulas or settlement")
                break
            for basis_key in ("rules_basis", "mechanics_basis", "index_effect_basis", "formula_basis", "settlement_basis"):
                if item.get(basis_key) != "locked_docx_full_text":
                    failures.append("external fact check %s not locked to DOCX" % basis_key)
                    break
            if failures:
                break
            if item.get("visibility_level") != "backend":
                failures.append("external fact check ledger visibility is not backend")
                break
            if item.get("scope") == "person_biography":
                if item.get("authority") != "wikipedia" or not str(item.get("source_url") or "").startswith("https://en.wikipedia.org/wiki/"):
                    failures.append("person biography external fact check must use Wikipedia")
                    break
            elif item.get("source_url") and not str(item.get("source_url")).startswith("https://"):
                failures.append("external fact check URL must use https")
                break
        return check("candidate_source_boundary", failures, "每轮外部核查台账不得改变脚本规则、公式、指数影响或结算")

    def audit_layer_contracts(self):
        contracts = self.resources.get("layer_contracts") or {}
        failures = []
        text = str(contracts)
        for expected in ("frontend", "backend", "validation"):
            if expected not in text:
                failures.append("layer contract missing %s" % expected)
        return check("layer_contracts", failures, "前台、后台、校验层必须拆分")

    def audit_regression_samples(self):
        samples = self.resources.get("regression_samples") or []
        failures = []
        if len(samples) < 6:
            failures.append("regression sample count is %d, expected at least 6" % len(samples))
        sample_by_id = {sample.get("regression_sample_id"): sample for sample in samples}
        for sample_id, (month_id, year_month) in REQUIRED_REGRESSION_SAMPLE_WINDOWS.items():
            sample = sample_by_id.get(sample_id)
            if not sample:
                failures.append("missing required regression sample %s" % sample_id)
                break
            if sample.get("month_id") != month_id or sample.get("year_month") != year_month:
                failures.append(
                    "regression sample %s window mismatch: %s / %s"
                    % (sample_id, sample.get("month_id"), sample.get("year_month"))
                )
                break
        for sample in samples:
            if not sample.get("month_id") or not sample.get("required_modules"):
                failures.append("sample missing month_id or required_modules")
                break
            if not sample.get("expected_backend") or not sample.get("expected_frontend"):
                failures.append("sample missing backend/frontend expectation")
                break
            report = sample.get("recompute_report") or {}
            required_report_fields = [
                "sample_id",
                "month_id",
                "triggered_rules",
                "triggered_formulas",
                "recompute_inputs",
                "recompute_outputs",
                "expected_outputs",
                "actual_outputs",
                "pass_or_fail",
                "unrecomputable_items",
                "reason_if_unrecomputable",
            ]
            missing = [field for field in required_report_fields if field not in report]
            if missing:
                failures.append("sample %s recompute_report missing %s" % (sample.get("regression_sample_id"), ",".join(missing)))
                break
            if report.get("sample_id") != sample.get("regression_sample_id"):
                failures.append("sample %s recompute_report sample_id mismatch" % sample.get("regression_sample_id"))
                break
            if not report.get("triggered_formulas"):
                failures.append("sample %s has no triggered formulas for recompute" % sample.get("regression_sample_id"))
                break
            if report.get("pass_or_fail") == "partial_pass" and not report.get("reason_if_unrecomputable"):
                failures.append("sample %s partial_pass lacks unrecomputable reason" % sample.get("regression_sample_id"))
                break
        return check("regression_samples", failures, "脚本样本必须转成自动化测试用例")

    def audit_visibility_contract(self):
        projection_contract = self.resources.get("projection_contract") or {}
        visibility_policy = self.resources.get("visibility_policy") or self.script_index.visibility_policy or {}
        failures = []
        text = "%s %s" % (projection_contract, visibility_policy)
        for key in FORBIDDEN_FRONTEND_KEYS[:5]:
            if key not in text:
                failures.append("visibility contract does not mention %s" % key)
        return check("visibility_contract", failures, "前台不得泄漏后台公式、权重、细账和缺陷矩阵")

    def audit_candidate_hard_state(self, candidate):
        hard_state = candidate.get("hard_state_candidate") or {}
        required = [
            "union_indicators",
            "fiscal_summary",
            "fiscal_ledger",
            "republic_ledger",
            "personnel_registry",
            "cadre_tables",
            "person_cards",
            "institutions",
            "military",
            "validation_rule_state",
            "policy_effect_matrix",
            "endgame_audit",
            "review_queue",
        ]
        failures = [field for field in required if not hard_state.get(field)]
        return check("candidate_hard_state", failures, "每轮必须建立人物、机构、财政、军队和复查硬状态")

    def audit_candidate_numeric_flows(self, candidate):
        flows = numeric_flows_as_list(candidate, context="closure_audit.audit_candidate_numeric_flows")
        failures = []
        if len(flows) < 13:
            failures.append("numeric flow count is %d, expected at least 13" % len(flows))
        required = [
            "month_id",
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
            "trigger_fact",
            "responsibility_chain",
            "calculation_basis",
            "runtime_function",
            "recompute_status",
            "frontend_summary_line",
        ]
        for flow in flows:
            absent = [field for field in required if flow.get(field) in (None, "", [], {})]
            if absent:
                failures.append("flow %s missing %s" % (flow.get("flow_id"), ",".join(absent)))
                break
            try:
                if int(flow.get("post_value")) != int(flow.get("new_value")):
                    failures.append("flow %s post_value/new_value mismatch" % flow.get("flow_id"))
                    break
                if int(flow.get("delta_value")) != int(flow.get("new_value")) - int(flow.get("old_value")):
                    failures.append("flow %s delta_value mismatch" % flow.get("flow_id"))
                    break
            except (TypeError, ValueError):
                failures.append("flow %s has nonnumeric recompute fields" % flow.get("flow_id"))
                break
        return check("candidate_numeric_flows", failures, "数值变化必须有旧值、新值、触发事实、责任链和公式编号")

    def audit_candidate_historical_pressure(self, candidate):
        month_id = candidate.get("month_id")
        required_terms = required_historical_pressure_terms(month_id)
        failures = []
        if not candidate.get("historical_pressure_sources"):
            failures.append("historical_pressure_sources missing")
        if required_terms:
            text = "%s %s %s %s" % (
                candidate.get("historical_pressure_sources") or [],
                candidate.get("events") or [],
                candidate.get("documents") or [],
                candidate.get("monthly_report_candidate") or {},
            )
            missing = [term for term in required_terms if term not in text]
            if missing:
                failures.append("missing historical pressure terms: %s" % ",".join(missing))
        return check("candidate_historical_pressure", failures, "真实历史压力源必须进入对应月份的事件、文件、硬状态和前台摘要")

    def audit_candidate_policy_balance(self, candidate):
        flows = numeric_flows_as_list(candidate, context="closure_audit.audit_numeric_formula_ids")
        positive = [flow for flow in flows if int(flow.get("raw_delta") or 0) > 0]
        hard_state = candidate.get("hard_state_candidate") or {}
        ledger = hard_state.get("fiscal_ledger") or {}
        constraints = ledger.get("constraints") or []
        failures = []
        if len(positive) >= 6 and not constraints:
            failures.append("many indicators improved without fiscal-supply-money constraints")
        if len(positive) >= 6 and not ledger.get("conservation_note"):
            failures.append("many indicators improved without conservation note")
        return check(
            "candidate_policy_balance",
            failures,
            "多领域正向变化必须有财政、供应和货币约束来源，不得无来源地全面改善",
        )

    def audit_candidate_policy_effect_matrix(self, candidate):
        hard_state = candidate.get("hard_state_candidate") or {}
        state_delta = candidate.get("state_delta") or {}
        matrix = hard_state.get("policy_effect_matrix") or {}
        flows = {
            flow.get("field"): flow
            for flow in numeric_flows_as_list(candidate, context="closure_audit.audit_numeric_flow_fields")
            if flow.get("field")
        }
        failures = []
        if not matrix:
            failures.append("policy_effect_matrix missing")
        elif matrix != state_delta.get("policy_effect_matrix"):
            failures.append("policy_effect_matrix hard_state/state_delta mismatch")
        else:
            entries = matrix.get("entries") or []
            fields = {row.get("field") for row in entries}
            if len(entries) < len(flows) or not set(flows).issubset(fields):
                failures.append("policy_effect_matrix does not cover numeric flows")
            for row in entries:
                field = row.get("field")
                flow = flows.get(field) or {}
                if int(row.get("raw_delta") or 0) != int(flow.get("raw_delta") or 0):
                    failures.append("policy_effect_matrix raw_delta mismatch for %s" % field)
                    break
                if not row.get("source_ledgers") or not row.get("coupled_domains"):
                    failures.append("policy_effect_matrix source/coupled domains missing for %s" % field)
                    break
                if row.get("favorable") and not row.get("offset_sources"):
                    failures.append("policy_effect_matrix favorable row lacks offset source for %s" % field)
                    break
        return check(
            "candidate_policy_effect_matrix",
            failures,
            "每项指标变化必须有政策影响矩阵，绑定事件、文件、台账、责任链、牵连领域和代价来源",
        )

    def audit_candidate_validation_rule_state(self, candidate):
        hard_state = candidate.get("hard_state_candidate") or {}
        state_delta = candidate.get("state_delta") or {}
        state = hard_state.get("validation_rule_state") or {}
        failures = []
        if not state:
            failures.append("validation_rule_state missing")
        elif state != state_delta.get("validation_rule_state"):
            failures.append("validation_rule_state hard_state/state_delta mismatch")
        else:
            if state.get("script_hash") != self.script_index.script_hash:
                failures.append("validation_rule_state script hash mismatch")
            if state.get("month_index_count") != len(MONTH_INDEX):
                failures.append("validation_rule_state month index count mismatch")
            if state.get("quarter_index_count") != len(QUARTER_INDEX):
                failures.append("validation_rule_state quarter index count mismatch")
            if state.get("visibility_level") != "backend":
                failures.append("validation_rule_state visibility invalid")
            activation = state.get("activation_consistency") or {}
            if activation.get("required_rules_have_activation_bindings") is not True:
                failures.append("validation_rule_state activation bindings incomplete")
            amendment = state.get("amendment_priority") or {}
            expected_amendments = [
                rule.get("rule_id")
                for rule in (self.script_index.rule_catalog or [])
                if rule.get("rule_source_role") == "amendment_primary"
            ]
            if set(amendment.get("rule_ids") or []) != set(expected_amendments):
                failures.append("validation_rule_state amendment rule ids mismatch")
            if expected_amendments and amendment.get("all_amendments_in_month_bundle") is not True:
                failures.append("validation_rule_state amendments missing from bundle")
        return check(
            "candidate_validation_rule_state",
            failures,
            "每轮必须记录已启用脚本哈希、规则包、公式、参数、阈值、月度/季度索引和补入优先规则状态",
        )

    def audit_candidate_fiscal_balance(self, candidate):
        hard_state = candidate.get("hard_state_candidate") or {}
        ledger = hard_state.get("fiscal_ledger") or {}
        balance = ledger.get("fiscal_supply_money_balance") or {}
        failures = []
        required = {
            "budget_outlays_delta",
            "verified_revenue_delta",
            "supply_capacity_delta",
            "cash_wage_pressure_delta",
            "black_market_pressure_delta",
            "external_constraint_delta",
            "nonlinear_lag_pressure_delta",
        }
        if not balance:
            failures.append("fiscal_supply_money_balance missing")
        else:
            fields = set((row or {}).get("field") for row in balance.get("entries") or [])
            missing = sorted(required.difference(fields))
            if missing:
                failures.append("balance entries missing %s" % ",".join(missing))
            identity = balance.get("identity") or {}
            inputs = identity.get("inputs") or {}
            try:
                expected = (
                    int(inputs["budget_outlays_delta"])
                    - int(inputs["verified_revenue_delta"])
                    - int(inputs["supply_capacity_delta"])
                    + int(inputs["cash_wage_pressure_delta"])
                    + int(inputs["black_market_pressure_delta"])
                    + int(inputs["external_constraint_delta"])
                    + int(inputs["nonlinear_lag_pressure_delta"])
                )
                if int(identity.get("calculated_pressure")) != expected or int(identity.get("reported_pressure")) != expected:
                    failures.append("reported pressure does not match deterministic identity")
            except Exception:
                failures.append("identity cannot be recalculated")
            if balance.get("formula_id") != "FORM-FISCAL-001":
                failures.append("balance formula_id is not FORM-FISCAL-001")
            for row in balance.get("entries") or []:
                row_missing = [
                    key
                    for key in (
                        "hard_amount_index",
                        "amount_unit",
                        "review_month_id",
                        "settlement_status",
                        "public_consequence",
                    )
                    if row.get(key) in (None, "")
                ]
                if row_missing:
                    failures.append("balance row %s missing %s" % (row.get("entry_id"), ",".join(row_missing)))
                    break
                try:
                    if int(row.get("hard_amount_index")) != abs(int(row.get("raw_delta"))) * 10:
                        failures.append("balance row %s hard_amount_index mismatch" % row.get("entry_id"))
                        break
                except Exception:
                    failures.append("balance row %s hard_amount_index cannot be recalculated" % row.get("entry_id"))
                    break
            equations = balance.get("conservation_equations") or []
            if len(equations) != 1 or equations[0].get("balanced") is not True:
                failures.append("balance conservation equation missing or unbalanced")
            else:
                try:
                    if int(equations[0].get("calculated_value")) != int((balance.get("identity") or {}).get("calculated_pressure")):
                        failures.append("balance conservation equation value mismatch")
                except Exception:
                    failures.append("balance conservation equation cannot be recalculated")
            domain_links = balance.get("domain_links") or []
            linked = {row.get("linked_indicator") for row in domain_links}
            if not {"财政压力", "供应稳定", "群众支持", "危机热度"}.issubset(linked):
                failures.append("balance domain links missing fiscal/supply/public/crisis linkage")
        return check(
            "candidate_fiscal_supply_money_balance",
            failures,
            "财政、供应、现金和黑市压力必须分项入账并可由公式复算",
        )

    def audit_candidate_politburo_vote(self, candidate):
        vote = candidate.get("politburo_vote_snapshot") or {}
        failures = []
        if not vote or not vote.get("vote_requested"):
            if vote.get("candidate_members_counted") is True:
                failures.append("candidate members counted without a formal vote request")
            return check(
                "candidate_politburo_vote",
                failures,
                "政治局表决必须区分正式委员有效票和候补委员列席影响",
            )
        if vote.get("formula_id") != "FORM-POLITBURO-001":
            failures.append("vote formula_id is not FORM-POLITBURO-001")
        source_types = {row.get("source_type") for row in vote.get("mechanism_source_refs") or []}
        if not {"politburo_faction_struggle", "central_faction_struggle"}.issubset(source_types):
            failures.append("politburo vote missing faction mechanism source refs")
        if vote.get("formal_members_only") is not True or vote.get("candidate_members_counted") is not False:
            failures.append("formal vote membership boundary is invalid")
        if vote.get("candidate_influence_only") is not True:
            failures.append("candidate influence must be non-counting only")
        records = vote.get("formal_vote_records") or []
        candidate_rows = vote.get("candidate_attendance") or []
        if not records:
            failures.append("formal_vote_records missing")
        if any(row.get("membership_status") != "formal" for row in records):
            failures.append("non-formal row appears in formal_vote_records")
        if any(row.get("counted_in_formal_total") is not True for row in records):
            failures.append("formal vote row is not counted as formal")
        if any(row.get("counted_in_formal_total") is not False for row in candidate_rows):
            failures.append("candidate member counted in formal total")
        membership = vote.get("membership_snapshot") or {}
        if not membership:
            failures.append("membership_snapshot missing")
        else:
            formal_ids = [row.get("person_id") for row in records if row.get("person_id")]
            candidate_ids = [row.get("person_id") for row in candidate_rows if row.get("person_id")]
            if sorted(membership.get("formal_member_ids") or []) != sorted(formal_ids):
                failures.append("membership_snapshot formal_member_ids mismatch formal_vote_records")
            if sorted(membership.get("candidate_member_ids") or []) != sorted(candidate_ids):
                failures.append("membership_snapshot candidate_member_ids mismatch candidate_attendance")
            if int(membership.get("formal_member_count") or 0) != len(formal_ids):
                failures.append("membership_snapshot formal_member_count mismatch")
            if int(membership.get("candidate_member_count") or 0) != len(candidate_ids):
                failures.append("membership_snapshot candidate_member_count mismatch")
        totals = vote.get("formal_vote_totals") or {}
        counts = {
            "yes": sum(1 for row in records if row.get("vote") == "yes"),
            "no": sum(1 for row in records if row.get("vote") == "no"),
            "abstain": sum(1 for row in records if row.get("vote") == "abstain"),
        }
        try:
            if int(totals.get("yes")) != counts["yes"] or int(totals.get("no")) != counts["no"] or int(totals.get("abstain")) != counts["abstain"]:
                failures.append("formal vote totals do not match records")
            directive = (candidate.get("directives_review") or [{}])[0]
            expected_modifier = politburo_faction_pressure_modifier(directive)
            if int((vote.get("formula_inputs") or {}).get("faction_pressure_modifier") or 0) != expected_modifier:
                failures.append("politburo faction pressure modifier cannot be recalculated")
            expected_delta = max(-4, min(4, counts["yes"] - counts["no"] - (1 if counts["abstain"] >= 2 else 0) + expected_modifier))
            if int((vote.get("formula_output") or {}).get("general_secretary_authority_delta")) != expected_delta:
                failures.append("FORM-POLITBURO-001 authority delta cannot be recalculated")
        except Exception:
            failures.append("formal vote totals or authority delta cannot be parsed")
        return check(
            "candidate_politburo_vote",
            failures,
            "政治局表决必须区分正式委员有效票和候补委员列席影响",
        )

    def audit_candidate_binding_vote_snapshots(self, candidate):
        failures = []
        current = candidate.get("binding_vote_snapshot") or {}
        snapshots = candidate.get("binding_vote_snapshots") or []
        state_delta = candidate.get("state_delta") or {}
        hard_state = candidate.get("hard_state_candidate") or {}
        source_labels = set(current.get("snapshot_sources") or [])
        for row in snapshots:
            source_labels.update(row.get("snapshot_sources") or [])
        if current.get("vote_requested") and len(source_labels) > 1 and not snapshots:
            failures.append("multiple binding vote sources without binding_vote_snapshots registry")
        if snapshots:
            identities = set()
            for row in snapshots:
                if not row.get("vote_requested"):
                    failures.append("binding_vote_snapshots contains inactive row")
                    continue
                if not row.get("snapshot_sources"):
                    failures.append("binding vote snapshot missing source marker")
                identity = (
                    row.get("binding_vote_organ") or row.get("organ_id"),
                    row.get("binding_institution") or row.get("organ_name"),
                    str(row.get("formal_vote_totals") or row.get("vote_totals") or {}),
                )
                if identity in identities:
                    failures.append("duplicate binding vote snapshot identity")
                identities.add(identity)
            for source in (state_delta, hard_state):
                if (source.get("binding_vote_snapshots") or []) != snapshots:
                    failures.append("binding_vote_snapshots not mirrored to state containers")
                    break
        return check(
            "candidate_binding_vote_snapshots",
            failures,
            "有约束力表决快照必须按来源归档，承接机关票与宪法权威票不得静默覆盖",
        )

    def audit_candidate_successor_composition_gate(self, candidate):
        failures = []
        state_delta = candidate.get("state_delta") or {}
        hard_state = candidate.get("hard_state_candidate") or {}
        rows = []
        for source in (state_delta, hard_state):
            for key in ("successor_institution_vote_model_state", "successor_institution_vote_registry"):
                container = source.get(key) or {}
                rows.extend([row for row in container.get("rows") or [] if isinstance(row, dict)])
        execution = state_delta.get("successor_institution_execution_settlement") or hard_state.get("successor_institution_execution_settlement") or {}
        if not rows and not execution:
            return check("candidate_successor_composition_gate", failures, "承接机关表决组成闸必须可由审计复核")
        for row in rows:
            organ = row.get("organ_id") or row.get("organ_name") or "unknown"
            if row.get("vote_model_active") is True and not row.get("composition_gate"):
                failures.append("%s successor row missing composition_gate" % organ)
            gate = row.get("composition_gate") or {}
            if gate:
                if "passed" not in gate or "reason" not in gate or "member_count" not in gate or "required" not in gate:
                    failures.append("%s composition_gate missing canonical fields" % organ)
                if gate.get("passed") is False and not gate.get("reason"):
                    failures.append("%s failed composition_gate missing reason" % organ)
        if execution:
            gate = execution.get("composition_gate") or {}
            if not gate:
                failures.append("successor execution settlement missing composition_gate")
            elif execution.get("status") in {"approved_for_execution", "approved_but_resisted", "amended_partial_execution"} and gate.get("passed") is not True:
                failures.append("successor execution approved with failed composition_gate")
        return check(
            "candidate_successor_composition_gate",
            failures,
            "承接机关投票必须通过组成、法定人数和多数门槛后才可执行",
        )

    def audit_candidate_cadre_feedback_memory(self, candidate):
        failures = []
        registry = ((candidate.get("state_delta") or {}).get("personnel_registry") or (candidate.get("hard_state_candidate") or {}).get("personnel_registry") or {})
        records = registry.get("records") or []
        if not records:
            return check("candidate_cadre_feedback_memory", failures, "荣誉和重复否决反馈必须落入干部怨气结算")
        for row in records:
            honor = row.get("honor_rank_feedback") or []
            denial = row.get("politburo_repeat_denial_feedback") or []
            if honor or denial:
                feedback_delta = sum(int(item.get("grievance_delta") or 0) for item in honor + denial if isinstance(item, dict))
                base = (
                    int(row.get("retirement_pressure") or 0)
                    + int(row.get("replacement_speed") or 0)
                    - int(row.get("honorary_arrangement") or 0)
                    + int(row.get("network_grievance_delta") or 0)
                    + int(row.get("work_pressure_grievance_delta") or 0)
                    + feedback_delta
                )
                if int(row.get("cadre_grievance_delta") or 0) < feedback_delta and feedback_delta > 0:
                    failures.append("%s feedback grievance not reflected in cadre_grievance_delta" % (row.get("person_id") or row.get("name")))
                if honor and not any(item.get("reason") for item in honor if isinstance(item, dict)):
                    failures.append("%s honor feedback missing reason" % (row.get("person_id") or row.get("name")))
                if denial and not any(item.get("reason") for item in denial if isinstance(item, dict)):
                    failures.append("%s repeat denial feedback missing reason" % (row.get("person_id") or row.get("name")))
        state_delta_feedback = (candidate.get("state_delta") or {}).get("politburo_repeat_denial_feedback")
        hard_state_feedback = (candidate.get("hard_state_candidate") or {}).get("politburo_repeat_denial_feedback")
        if state_delta_feedback and not hard_state_feedback:
            failures.append("repeat denial feedback missing hard_state mirror")
        return check(
            "candidate_cadre_feedback_memory",
            failures,
            "荣誉勋衔和重复否决记忆必须写入干部状态并可复算",
        )

    def audit_candidate_membership_snapshot(self, candidate):
        failures = []
        for label, vote in (
            ("politburo", candidate.get("politburo_vote_snapshot") or {}),
            ("binding", candidate.get("binding_vote_snapshot") or {}),
        ):
            if not vote.get("vote_requested"):
                continue
            membership = vote.get("membership_snapshot") or {}
            records = vote.get("formal_vote_records") or vote.get("member_vote_records") or []
            candidate_rows = vote.get("candidate_attendance") or []
            if not membership and label == "politburo":
                failures.append("%s vote missing membership_snapshot" % label)
                continue
            if membership:
                formal_ids = [row.get("person_id") for row in records if row.get("person_id")]
                if sorted(membership.get("formal_member_ids") or []) != sorted(formal_ids):
                    failures.append("%s vote membership formal ids mismatch" % label)
                if int(membership.get("formal_member_count") or 0) != len(formal_ids):
                    failures.append("%s vote membership formal count mismatch" % label)
                candidate_ids = [row.get("person_id") for row in candidate_rows if row.get("person_id")]
                if candidate_ids and sorted(membership.get("candidate_member_ids") or []) != sorted(candidate_ids):
                    failures.append("%s vote membership candidate ids mismatch" % label)
        return check(
            "candidate_membership_snapshot",
            failures,
            "成员身份快照必须与正式计票和候补列席边界一致",
        )

    def audit_candidate_personnel_legality(self, candidate):
        hard_state = candidate.get("hard_state_candidate") or {}
        state_delta = candidate.get("state_delta") or {}
        registry = hard_state.get("personnel_registry") or state_delta.get("personnel_registry") or {}
        failures = []
        if not registry:
            failures.append("personnel_registry missing")
            return check("candidate_personnel_legality", failures, "干部数据库必须约束在世、任职窗口和政治局投票资格")
        if registry.get("formula_id") != "FORM-CADRE-001":
            failures.append("personnel registry formula_id is not FORM-CADRE-001")
        source_policy = registry.get("biography_source_policy") or {}
        if source_policy.get("authority") != "wikipedia" or source_policy.get("allowed_domain") != "en.wikipedia.org":
            failures.append("personnel biography source policy must bind to Wikipedia")
        if source_policy.get("mechanics_source") != "locked_docx_full_text":
            failures.append("personnel mechanics source must remain locked DOCX full text")
        if source_policy.get("unverified_continuation_exit_window") != "%s/%s" % (
            UNVERIFIED_EXIT_WINDOW_START,
            UNVERIFIED_EXIT_WINDOW_END,
        ):
            failures.append("personnel unverified continuation exit window missing")
        if source_policy.get("unverified_continuation_effect") != "death_equivalent_unavailable_and_role_vacancy":
            failures.append("personnel unverified continuation effect missing")
        records = registry.get("records") or []
        if len(records) < 12:
            failures.append("personnel registry row count is %d, expected at least 12" % len(records))
        by_id = {row.get("person_id"): row for row in records if row.get("person_id")}
        formal_count = sum(1 for row in records if row.get("formal_vote_eligible") is True)
        try:
            if int(registry.get("formal_politburo_vote_count")) != formal_count:
                failures.append("formal vote count does not match personnel registry")
        except Exception:
            failures.append("formal vote count cannot be parsed")
        for row in records:
            if row.get("formula_id") != "FORM-CADRE-001":
                failures.append("personnel row formula_id mismatch")
                break
            if not row.get("public_bio") or not row.get("governing_style"):
                failures.append("personnel row missing public biography or governing style")
                break
            biography_source = row.get("biography_source") or {}
            if row.get("biography_verified") is False:
                if not str(row.get("source_url") or "").startswith("local://unverified-personnel/"):
                    failures.append("unverified personnel source marker invalid")
                    break
                if biography_source.get("authority") != "unverified_local_rule" or biography_source.get("url") != row.get("source_url"):
                    failures.append("unverified personnel biography source metadata invalid")
                    break
                if not valid_unverified_exit_rule(row.get("unverified_exit_rule") or {}):
                    failures.append("unverified personnel exit rule invalid")
                    break
                if row.get("formal_vote_eligible") is not False or row.get("counted_in_formal_total") is not False:
                    failures.append("unverified personnel must not be counted in formal vote eligibility")
                    break
            else:
                if not str(row.get("source_url") or "").startswith("https://en.wikipedia.org/wiki/"):
                    failures.append("personnel row source_url must use en.wikipedia.org wiki")
                    break
                if biography_source.get("authority") != "wikipedia" or biography_source.get("url") != row.get("source_url"):
                    failures.append("personnel row biography source metadata invalid")
                    break
            if (
                biography_source.get("can_modify_rules") is not False
                or biography_source.get("can_modify_formulas") is not False
                or biography_source.get("can_modify_settlement") is not False
            ):
                failures.append("personnel row biography source metadata invalid")
                break
            if row.get("alive") is False and row.get("active_roles"):
                failures.append("deceased person still has active roles")
                break
            if row.get("candidate_vote_eligible") is not False:
                failures.append("candidate vote eligibility must be false")
                break
        vote = candidate.get("politburo_vote_snapshot") or {}
        if vote.get("vote_requested"):
            try:
                if int(vote.get("formal_member_count")) != formal_count:
                    failures.append("formal vote member count does not match personnel registry")
            except Exception:
                failures.append("formal vote member count cannot be parsed")
            for row in vote.get("formal_vote_records") or []:
                person = by_id.get(row.get("person_id"))
                if not person or person.get("formal_vote_eligible") is not True:
                    failures.append("formal vote references ineligible person")
                    break
            for row in vote.get("candidate_attendance") or []:
                person = by_id.get(row.get("person_id"))
                if not person or person.get("politburo_status") != "candidate" or row.get("counted_in_formal_total") is not False:
                    failures.append("candidate attendance boundary invalid")
                    break
        for table in hard_state.get("cadre_tables") or state_delta.get("cadre_tables") or []:
            group_id = table.get("group_id")
            for member in table.get("members") or []:
                person_id = member.get("person_id")
                if not person_id:
                    continue
                person = by_id.get(person_id)
                if not person:
                    failures.append("cadre table references unknown person")
                    break
                active_groups = set(role.get("group_id") for role in person.get("active_roles") or [])
                if group_id not in active_groups:
                    failures.append("cadre table references inactive role")
                    break
        return check("candidate_personnel_legality", failures, "干部数据库必须约束在世、任职窗口和政治局投票资格")

    def audit_candidate_republic_aggregate(self, candidate):
        hard_state = candidate.get("hard_state_candidate") or {}
        ledger = hard_state.get("republic_ledger") or (candidate.get("state_delta") or {}).get("republic_ledger") or {}
        failures = []
        if not ledger:
            failures.append("republic_ledger missing")
            return check("candidate_republic_aggregate", failures, "共和国汇总必须由十五个共和国后台权重复算")
        if ledger.get("formula_id") != "FORM-REPUBLIC-001":
            failures.append("republic formula_id is not FORM-REPUBLIC-001")
        rows = ledger.get("entries") or []
        if len(rows) != 15:
            failures.append("republic row count is %d, expected 15" % len(rows))
        for row in rows:
            missing = [
                key
                for key in ("fact_control_status", "legal_status", "responsibility_chain", "review_month_id", "public_consequence")
                if row.get(key) in (None, "")
            ]
            if missing:
                failures.append("republic row %s missing %s" % (row.get("republic_id"), ",".join(missing)))
                break
            try:
                if row.get("fact_control_status") != republic_fact_control_status(int(row.get("risk_score"))):
                    failures.append("republic row %s fact control status mismatch" % row.get("republic_id"))
                    break
            except Exception:
                failures.append("republic row %s fact control status cannot be recalculated" % row.get("republic_id"))
                break
            if row.get("changed_this_month") and row.get("public_projection_included") is not True:
                failures.append("changed republic row %s is not marked for public projection" % row.get("republic_id"))
                break
        try:
            weight_sum = sum(float(row.get("normalized_weight") or 0) for row in rows)
            contribution_sum = sum(float(row.get("weighted_contribution") or 0) for row in rows)
            if abs(weight_sum - 100.0) > 0.05:
                failures.append("republic weights do not sum to 100")
            modifiers = ledger.get("modifiers") or {}
            expected = round(
                contribution_sum
                + int(modifiers.get("central_apparatus_modifier", 0))
                + int(modifiers.get("military_security_modifier", 0))
                + int(modifiers.get("international_trade_modifier", 0))
            )
            expected = max(0, min(100, expected))
            if int(ledger.get("union_aggregate_score")) != expected:
                failures.append("republic aggregate cannot be recalculated")
            indicators = hard_state.get("union_indicators") or {}
            linked_value = int(ledger.get("linked_union_indicator_value"))
            if linked_value != int(ledger.get("union_aggregate_score")):
                failures.append("linked republic indicator value does not match bottom-up aggregate")
            actor_matrix = hard_state.get("actor_preference_matrix") or {}
            actor_feedback = int((actor_matrix.get("aggregate_feedback_delta") or {}).get("共和国离心风险") or 0)
            initiative_queue = hard_state.get("actor_initiative_queue") or {}
            initiative_feedback = int((initiative_queue.get("aggregate_feedback_delta") or {}).get("共和国离心风险") or 0)
            nonlinear = hard_state.get("nonlinear_crisis_state") or {}
            nonlinear_feedback = int((nonlinear.get("aggregate_feedback_delta") or {}).get("共和国离心风险") or 0)
            alignment = hard_state.get("republic_union_alignment") or {}
            alignment_feedback = int((alignment.get("aggregate_feedback_delta") or {}).get("共和国离心风险") or 0)
            expected_union_value = max(0, min(100, linked_value + actor_feedback))
            expected_union_value = max(0, min(100, expected_union_value + initiative_feedback))
            expected_union_value = max(0, min(100, expected_union_value + nonlinear_feedback))
            expected_union_value = max(0, min(100, expected_union_value + alignment_feedback))
            if int(indicators.get("共和国离心风险")) != expected_union_value:
                failures.append("republic aggregate plus actor/initiative/nonlinear/alignment feedback does not match union indicator")
            if alignment.get("passed") is not True or not alignment.get("risk_coupling"):
                failures.append("republic-union economy-social alignment is missing or failed")
        except Exception:
            failures.append("republic aggregate rows cannot be parsed")
        if not any(row.get("changed_this_month") for row in rows):
            failures.append("no republic row marked as changed")
        return check("candidate_republic_aggregate", failures, "共和国汇总必须由十五个共和国后台权重复算")

    def audit_candidate_military_readiness(self, candidate):
        hard_state = candidate.get("hard_state_candidate") or {}
        military = hard_state.get("military") or (candidate.get("state_delta") or {}).get("military") or {}
        failures = []
        if not military:
            failures.append("military hard state missing")
            return check("candidate_military_readiness", failures, "军队和强力系统必须按分区战备、疲劳、后勤和授权复算")
        if military.get("formula_id") != "FORM-MILITARY-001":
            failures.append("military formula_id is not FORM-MILITARY-001")
        rows = military.get("military_readiness_full_table") or []
        if len(rows) < 8:
            failures.append("military readiness row count is %d, expected at least 8" % len(rows))
        try:
            weight_sum = sum(float(row.get("normalized_weight") or 0) for row in rows)
            contribution_sum = sum(float(row.get("weighted_contribution") or 0) for row in rows)
            if abs(weight_sum - 100.0) > 0.05:
                failures.append("military weights do not sum to 100")
            modifiers = military.get("modifiers") or {}
            expected = round(
                contribution_sum
                + int(modifiers.get("command_authority_modifier", 0))
                + int(modifiers.get("legal_authorization_modifier", 0))
                + int(modifiers.get("fatigue_modifier", 0))
            )
            expected = max(0, min(100, expected))
            if int(military.get("aggregate_readiness_score")) != expected:
                failures.append("military aggregate cannot be recalculated")
            indicators = hard_state.get("union_indicators") or {}
            if int(military.get("aggregate_readiness_score")) != int(indicators.get("军队服从")):
                failures.append("military aggregate does not match union indicator")
        except Exception:
            failures.append("military readiness rows cannot be parsed")
        if not military.get("public_summary") or not military.get("summary"):
            failures.append("military public summary missing")
        return check("candidate_military_readiness", failures, "军队和强力系统必须按分区战备、疲劳、后勤和授权复算")

    def audit_candidate_endgame_fact_mapping(self, candidate):
        month_id = candidate.get("month_id")
        hard_state = candidate.get("hard_state_candidate") or {}
        audit = hard_state.get("endgame_audit") or (candidate.get("state_delta") or {}).get("endgame_audit") or {}
        failures = []
        required = is_endgame_month(month_id)
        if not audit:
            if required:
                failures.append("endgame_audit missing in M75-M79")
            return check("candidate_endgame_fact_mapping", failures, "终局段必须按十一栏制度事实映射复算")
        if audit.get("formula_id") != "FORM-ENDGAME-001":
            failures.append("endgame formula_id is not FORM-ENDGAME-001")
        if not required:
            if audit.get("endgame_active") is True:
                failures.append("endgame audit activated before M75")
            return check("candidate_endgame_fact_mapping", failures, "终局段必须按十一栏制度事实映射复算")
        rows = audit.get("endgame_fact_full_matrix") or []
        statuses = audit.get("endgame_column_status") or []
        if audit.get("endgame_active") is not True:
            failures.append("endgame audit is not active in M75-M79")
        if len(rows) != 11:
            failures.append("endgame row count is %d, expected 11" % len(rows))
        if len(statuses) != 11:
            failures.append("endgame public status row count is %d, expected 11" % len(statuses))
        try:
            total = 0
            expected_map = {}
            counts = {"A": 0, "B": 0, "C": 0, "D": 0}
            for row in rows:
                score = int(row.get("score"))
                grade = fact_grade(score)
                if row.get("formula_id") != "FORM-ENDGAME-001":
                    failures.append("endgame row has wrong formula_id")
                    break
                if row.get("grade") != grade:
                    failures.append("endgame row grade cannot be recalculated")
                    break
                if not row.get("source_tables") or not row.get("public_statement"):
                    failures.append("endgame row lacks source tables or public statement")
                    break
                total += score
                expected_map[row.get("column_id")] = grade
                counts[grade] += 1
            if rows:
                average = int(round(total / float(len(rows))))
                if int(audit.get("computed_average_score")) != average:
                    failures.append("endgame average cannot be recalculated")
                if audit.get("institutional_fact_grade") != fact_grade(average):
                    failures.append("endgame institutional grade cannot be recalculated")
                if audit.get("grade_counts") != counts:
                    failures.append("endgame grade counts do not match rows")
                if audit.get("endgame_legal_fact_map") != expected_map:
                    failures.append("endgame legal fact map does not match rows")
        except Exception:
            failures.append("endgame fact rows cannot be parsed")
        if not audit.get("public_summary") or not audit.get("frontline_consequence"):
            failures.append("endgame public summary missing")
        return check("candidate_endgame_fact_mapping", failures, "终局段必须按十一栏制度事实映射复算")

    def audit_candidate_visibility(self, projection):
        text = str(projection)
        failures = [key for key in FORBIDDEN_FRONTEND_KEYS if key in text]
        failures.extend(label for label, pattern in FORBIDDEN_FRONTEND_PATTERNS if pattern.search(text))
        return check("candidate_visibility", failures, "前台投影不得包含后台硬态字段")

    def audit_candidate_validation(self, validation_report):
        failures = []
        score_min = float(validation_report.get("overall_score_min") or 0.90)
        if not validation_report.get("hard_gate_pass"):
            failures.append("hard gate did not pass")
        if float(validation_report.get("overall_score") or 0) < score_min:
            failures.append("overall score below %.2f" % score_min)
        if validation_report.get("blockers"):
            failures.append("validation blockers present")
        if validation_report.get("leak_failure"):
            failures.append("frontend leak failure present")
        if validation_report.get("concealment_failure"):
            failures.append("key fact concealment failure present")
        if not validation_report.get("frontend_commit_allowed"):
            failures.append("frontend commit not allowed")
        return check("candidate_validation", failures, "每轮必须通过硬门槛和 90% 校验才可入前台")


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def check(check_id, failures, purpose):
    return {
        "check_id": check_id,
        "purpose": purpose,
        "passed": len(failures) == 0,
        "failures": failures,
    }


def runtime_entrypoint_is_bound(entrypoint):
    if not entrypoint:
        return False
    if entrypoint in CONTROLLED_AGGREGATE_RUNTIME_ENTRYPOINTS:
        return True
    parts = str(entrypoint).split(".")
    if len(parts) != 2:
        return False
    class_name, method_name = parts
    try:
        if __package__:
            from .model_adapter import MockRegressionAdapter
            from .projection import ProjectionBuilder
            from .regression import RegressionRunner
            from .validation import ValidationEngine
        else:
            from model_adapter import MockRegressionAdapter
            from projection import ProjectionBuilder
            from regression import RegressionRunner
            from validation import ValidationEngine
    except Exception:
        return False
    classes = {
        "MockRegressionAdapter": MockRegressionAdapter,
        "ProjectionBuilder": ProjectionBuilder,
        "RegressionRunner": RegressionRunner,
        "ValidationEngine": ValidationEngine,
    }
    cls = classes.get(class_name)
    if class_name == "ValidationEngine" and method_name.startswith("recompute_formula_"):
        return bool(cls and callable(getattr(cls, "recompute_formula_by_id", None)))
    return bool(cls and callable(getattr(cls, method_name, None)))


def next_year_month(year_month):
    year, month = [int(part) for part in year_month.split("-")]
    month += 1
    if month == 13:
        year += 1
        month = 1
    return "%04d-%02d" % (year, month)


def is_endgame_month(month_id):
    try:
        return int(str(month_id or "M00")[1:]) >= 75
    except (TypeError, ValueError):
        return False


def valid_unverified_exit_rule(rule):
    assigned = rule.get("assigned_exit_month") if isinstance(rule, dict) else None
    return (
        isinstance(rule, dict)
        and rule.get("window_start") == UNVERIFIED_EXIT_WINDOW_START
        and rule.get("window_end") == UNVERIFIED_EXIT_WINDOW_END
        and isinstance(assigned, str)
        and UNVERIFIED_EXIT_WINDOW_START <= assigned <= UNVERIFIED_EXIT_WINDOW_END
        and rule.get("reason") in UNVERIFIED_EXIT_REASONS
        and rule.get("effect") == "death_equivalent_unavailable_and_role_vacancy"
        and rule.get("role_vacancy_required") is True
    )


def fact_grade(score):
    value = int(score)
    if value >= 70:
        return "A"
    if value >= 55:
        return "B"
    if value >= 40:
        return "C"
    return "D"


def republic_fact_control_status(risk_score):
    value = int(risk_score)
    if value >= 75:
        return "事实控制高风险"
    if value >= 60:
        return "事实控制承压"
    if value >= 42:
        return "事实控制需观察"
    return "事实控制稳定"


def required_historical_pressure_terms(month_id):
    mapping = {
        "M26": ["国家企业法", "国家订货", "企业"],
        "M35": ["价格", "黑市"],
        "M36": ["合作社法", "价格", "黑市"],
        "M50": ["矿工", "工资", "供应"],
        "M68": ["货币改革", "现金", "银行"],
    }
    if is_endgame_month(month_id):
        return ["终局", "制度事实", "共和国"]
    return mapping.get(month_id, [])
