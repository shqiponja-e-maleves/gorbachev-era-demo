"""Validation severity helpers for accept-and-record extension paths."""

from __future__ import annotations

from copy import deepcopy


HARD_GATE_CODES = {
    "FRONTEND-LEAK-FAILED",
    "FRONTEND-PROJECTION-MISMATCH",
    "SETTLEMENT-ACCURACY-FAILED",
    "FISCAL-SUPPLY-MONEY-FAILED",
    "LEDGER-LINKAGE-MISSING",
    "SOURCE-BOUNDARY-INVALID",
    "NUMERIC-FLOW-CONTRACT-INVALID",
    "DETERMINISTIC-LEDGER-INVENTED",
    "EXOGENOUS-HISTORY-MUTATION",
}

SOFT_GATE_CODES = {
    "MECHANISM-HYPOTHESIS-ADVISORY",
    "MECHANISM-HYPOTHESIS-LOW-CONFIDENCE",
    "MECHANISM-HYPOTHESIS-STRIPPED-FIELD",
    "OOD-ACTION-UNMATCHED",
    "PARAM-GAP-REQUESTED",
}


def _blocker_code(item):
    if isinstance(item, dict):
        return str(item.get("code") or "")
    return ""


def is_soft_advisory(item):
    code = _blocker_code(item)
    severity = str((item or {}).get("severity") or "").lower() if isinstance(item, dict) else ""
    return severity == "soft" or code in SOFT_GATE_CODES


def split_validation_items(items):
    hard = []
    soft = []
    for item in items or []:
        row = deepcopy(item)
        code = _blocker_code(row)
        if is_soft_advisory(row) and code not in HARD_GATE_CODES:
            if isinstance(row, dict):
                row["severity"] = "soft"
            soft.append(row)
        else:
            if isinstance(row, dict):
                row["severity"] = row.get("severity") or "hard"
            hard.append(row)
    return hard, soft


def apply_soft_gate(report, advisory_notes=None):
    if not isinstance(report, dict):
        return report
    hard, soft = split_validation_items(report.get("blockers") or [])
    for note in advisory_notes or []:
        if isinstance(note, dict):
            row = deepcopy(note)
            row.setdefault("severity", "soft")
            soft.append(row)
        elif note:
            soft.append({"code": "ADVISORY", "message": str(note), "severity": "soft"})
    patched = deepcopy(report)
    patched["blockers"] = hard
    patched["hard_blockers"] = hard
    patched["advisory_notes"] = soft
    patched["soft_gate_policy"] = {
        "hard_gate_codes": sorted(HARD_GATE_CODES),
        "soft_gate_codes": sorted(SOFT_GATE_CODES),
        "policy": "hard blockers deny commit; soft advisories are accepted and recorded",
    }
    passed = not hard
    patched["frontend_commit_allowed"] = passed
    patched["hard_gate_pass"] = passed
    patched["hard_gate_passed"] = passed
    patched["notes"] = hard if hard else soft
    return patched
