from datetime import datetime

try:
    from .numeric_flow_guard import numeric_flows_as_list
except ImportError:
    from numeric_flow_guard import numeric_flows_as_list


class RegressionRunner:
    def __init__(self, script_index):
        self.script_index = script_index
        resources = script_index.structured_resources or {}
        self.samples = resources.get("regression_samples") or []
        self.formula_ids = set(formula.get("formula_id") for formula in script_index.formula_registry)
        self.modules = set(rule.get("module") for rule in script_index.rule_catalog)

    def run_static_suite(self):
        results = []
        for sample in self.samples:
            results.append(self.check_sample(sample))
        passed = sum(1 for item in results if item["passed"])
        return {
            "run_id": "REG-RUN-%s" % datetime.utcnow().strftime("%Y%m%d%H%M%S"),
            "run_type": "structured_static_suite",
            "sample_count": len(results),
            "passed_count": passed,
            "failed_count": len(results) - passed,
            "passed": passed == len(results),
            "results": results,
        }

    def check_sample(self, sample):
        failures = []
        for required in sample.get("required_modules", []):
            if required.startswith("FORM-"):
                if required not in self.formula_ids:
                    failures.append("missing formula %s" % required)
            elif required not in self.modules:
                failures.append("missing module %s" % required)
        if not sample.get("expected_backend"):
            failures.append("expected_backend is empty")
        if not sample.get("expected_frontend"):
            failures.append("expected_frontend is empty")
        if not sample.get("forbidden_frontend"):
            failures.append("forbidden_frontend is empty")
        if not sample.get("required_candidate_terms"):
            failures.append("required_candidate_terms is empty")
        if not sample.get("required_projection_terms"):
            failures.append("required_projection_terms is empty")
        recompute_report = sample.get("recompute_report") or {}
        if not recompute_report:
            failures.append("recompute_report is empty")
        else:
            required_report_fields = [
                "sample_id",
                "month_id",
                "triggered_rules",
                "triggered_formulas",
                "recompute_inputs",
                "recompute_outputs",
                "expected_outputs",
                "actual_outputs",
                "drift_value",
                "pass_or_fail",
                "unrecomputable_items",
                "reason_if_unrecomputable",
            ]
            missing = [field for field in required_report_fields if field not in recompute_report]
            if missing:
                failures.append("recompute_report missing %s" % ",".join(missing))
            if recompute_report.get("sample_id") != sample.get("regression_sample_id"):
                failures.append("recompute_report sample_id mismatch")
            unknown_formulas = [
                formula_id
                for formula_id in recompute_report.get("triggered_formulas") or []
                if formula_id not in self.formula_ids
            ]
            if unknown_formulas:
                failures.append("recompute_report unknown formulas: %s" % ",".join(unknown_formulas[:5]))
            if not recompute_report.get("triggered_formulas"):
                failures.append("recompute_report triggered_formulas is empty")
            if recompute_report.get("pass_or_fail") == "partial_pass" and not recompute_report.get("reason_if_unrecomputable"):
                failures.append("partial_pass lacks reason_if_unrecomputable")
        return {
            "regression_sample_id": sample.get("regression_sample_id"),
            "scenario_name": sample.get("scenario_name"),
            "month_id": sample.get("month_id"),
            "recompute_report": recompute_report,
            "passed": len(failures) == 0,
            "failures": failures,
        }


def build_runtime_recompute_report(sample, candidate, validation_report, projection, failures):
    triggered_formulas = [
        item for item in sample.get("required_modules") or [] if str(item).startswith("FORM-")
    ]
    triggered_rules = [
        item for item in sample.get("required_modules") or [] if not str(item).startswith("FORM-")
    ]
    numeric_outputs = {}
    for flow in numeric_flows_as_list(candidate, context="regression.recompute_numeric_outputs"):
        field = flow.get("field")
        if field:
            numeric_outputs[field] = {
                "pre_value": flow.get("pre_value", flow.get("old_value")),
                "delta_value": flow.get("delta_value", flow.get("raw_delta")),
                "post_value": flow.get("post_value", flow.get("new_value")),
                "formula_ids": flow.get("formula_ids") or [flow.get("formula_id")],
                "recompute_status": flow.get("recompute_status"),
            }
    drift = 0
    drift_items = []
    for field, row in numeric_outputs.items():
        try:
            pre_value = int(row.get("pre_value"))
            post_value = int(row.get("post_value"))
            delta_value = int(row.get("delta_value"))
        except (TypeError, ValueError):
            drift_items.append(field)
            continue
        expected_delta = post_value - pre_value
        drift += abs(delta_value - expected_delta)
        if delta_value != expected_delta:
            drift_items.append(field)
    unrecomputable = []
    if not triggered_formulas:
        unrecomputable.append("sample has no explicit FORM-* required module")
    if drift_items:
        unrecomputable.append("numeric flow drift in %s" % ",".join(drift_items[:6]))
    dispatch_summary = validation_report.get("formula_runtime_dispatch_summary") or {}
    dispatch_failed = int(dispatch_summary.get("failed_count") or 0)
    if validation_report.get("formula_runtime_dispatch_pass") is not True:
        unrecomputable.append("formula runtime dispatch failed")
    elif dispatch_failed:
        unrecomputable.append("formula runtime dispatch failures: %s" % dispatch_failed)
    pass_or_fail = "pass"
    if failures:
        pass_or_fail = "fail"
    elif unrecomputable:
        pass_or_fail = "partial_pass"
    return {
        "sample_id": sample.get("regression_sample_id"),
        "month_id": candidate.get("month_id") or sample.get("month_id"),
        "triggered_rules": triggered_rules,
        "triggered_formulas": triggered_formulas,
        "recompute_inputs": {
            "directive_text": sample.get("input_directive") or "",
            "required_modules": sample.get("required_modules") or [],
            "expected_backend": sample.get("expected_backend") or [],
        },
        "recompute_outputs": {
            "numeric_flows": numeric_outputs,
            "validation": {
                "hard_gate_pass": validation_report.get("hard_gate_pass"),
                "overall_score": validation_report.get("overall_score"),
                "frontend_commit_allowed": validation_report.get("frontend_commit_allowed"),
                "formula_runtime_dispatch_pass": validation_report.get("formula_runtime_dispatch_pass"),
            },
            "formula_runtime_dispatch": {
                "referenced_count": dispatch_summary.get("referenced_count"),
                "checked_count": dispatch_summary.get("checked_count"),
                "failed_count": dispatch_summary.get("failed_count"),
                "unique_runtime_dispatch_methods": dispatch_summary.get("unique_runtime_dispatch_methods"),
            },
        },
        "expected_outputs": {
            "backend": sample.get("expected_backend") or [],
            "frontend": sample.get("expected_frontend") or [],
            "forbidden_frontend": sample.get("forbidden_frontend") or [],
        },
        "actual_outputs": {
            "backend_terms_checked": sample.get("expected_backend") or [],
            "projection_status": projection.get("public_status"),
            "blockers": [item.get("code") for item in validation_report.get("blockers") or []],
            "formula_runtime_dispatch": {
                "pass": validation_report.get("formula_runtime_dispatch_pass"),
                "failed_count": dispatch_summary.get("failed_count"),
                "unique_runtime_dispatch_methods": dispatch_summary.get("unique_runtime_dispatch_methods"),
            },
        },
        "drift_value": drift,
        "pass_or_fail": pass_or_fail,
        "unrecomputable_items": unrecomputable,
        "reason_if_unrecomputable": "; ".join(unrecomputable),
    }
