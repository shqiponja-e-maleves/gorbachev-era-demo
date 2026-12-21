"""Shared guard for LLM/proposal outputs that must not write engine state."""

from __future__ import annotations

import hashlib
import json
import re
from copy import deepcopy


FORBIDDEN_FIELD_KEYS = {
    "MonthlyCandidateJSON",
    "monthly_candidate",
    "candidate",
    "committed_state",
    "hard_state",
    "hard_state_candidate",
    "hidden_backend",
    "indicators",
    "union_indicators",
    "numeric_flows",
    "index_delta_record",
    "index_delta_records",
    "runtime_deltas",
    "old_value",
    "new_value",
    "delta",
    "modifier",
    "exact_delta",
    "flow_id",
    "validation_result",
    "conservation",
    "frontend_projection_candidate",
    "backend_state",
    "engine_state",
    "state_delta",
}

SLOT_PATTERN = re.compile(r"\{\{([A-Z]+):([^}]+)\}\}")
NAKED_NUMBER_PATTERN = re.compile(r"(?<![A-Za-z])\d+(?:\.\d+)?(?![A-Za-z])")


class ForbiddenFieldError(ValueError):
    def __init__(self, report):
        self.report = report
        paths = ", ".join(report.get("forbidden_paths") or [])
        super().__init__("forbidden LLM/proposal fields present: %s" % paths)


def stable_digest(value, length=16):
    data = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode("utf-8")).hexdigest()[:length]


def scan_forbidden_field_paths(value, *, path="", forbidden_keys=None):
    forbidden = set(FORBIDDEN_FIELD_KEYS if forbidden_keys is None else forbidden_keys)
    hits = []
    if isinstance(value, dict):
        for key, child in value.items():
            child_path = "%s.%s" % (path, key) if path else str(key)
            if str(key) in forbidden:
                hits.append(child_path)
            hits.extend(scan_forbidden_field_paths(child, path=child_path, forbidden_keys=forbidden))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            child_path = "%s[%d]" % (path, index) if path else "[%d]" % index
            hits.extend(scan_forbidden_field_paths(child, path=child_path, forbidden_keys=forbidden))
    return hits


def guard_llm_payload(payload, *, context="", output_type="", reject=False, forbidden_keys=None):
    paths = sorted(set(scan_forbidden_field_paths(payload, forbidden_keys=forbidden_keys)))
    report = {
        "guard": "ForbiddenFieldGuard",
        "version": 1,
        "context": context or "llm_output",
        "output_type": output_type or "",
        "accepted": not paths,
        "forbidden_paths": paths,
        "forbidden_count": len(paths),
        "payload_digest": stable_digest(payload),
        "policy": "LLM may propose, retrieve, hypothesize, and narrate; only local engine/replay may write recognized state.",
    }
    if paths:
        report["code"] = "FORBIDDEN-FIELD-PRESENT"
        report["severity"] = "error"
    if paths and reject:
        raise ForbiddenFieldError(report)
    return report


def strip_forbidden_fields(value, *, forbidden_keys=None):
    forbidden = set(FORBIDDEN_FIELD_KEYS if forbidden_keys is None else forbidden_keys)
    if isinstance(value, dict):
        return {
            key: strip_forbidden_fields(child, forbidden_keys=forbidden)
            for key, child in value.items()
            if str(key) not in forbidden
        }
    if isinstance(value, list):
        return [strip_forbidden_fields(child, forbidden_keys=forbidden) for child in value]
    return deepcopy(value)


def structured_rejection(reason, *, context="", output_type="", payload=None, extra=None):
    report = guard_llm_payload(payload or {}, context=context, output_type=output_type, reject=False)
    result = {
        "accepted": False,
        "decision": "reject",
        "reason": reason,
        "guard_report": report,
        "main_timeline_unchanged": True,
    }
    if isinstance(extra, dict):
        result.update(extra)
    return result


def validate_slot_text(text, slot_registry, *, allow_calendar_years=True):
    if not isinstance(text, str):
        return ["text is not a string"]
    failures = []
    for namespace, body in SLOT_PATTERN.findall(text):
        key = "%s:%s" % (namespace, body)
        if key not in slot_registry:
            failures.append("unknown slot %s" % key)
    stripped = SLOT_PATTERN.sub("", text)
    for number in NAKED_NUMBER_PATTERN.findall(stripped):
        if allow_calendar_years and len(number) == 4 and number.startswith(("19", "20")):
            continue
        failures.append("unauthorized naked number %s" % number)
    return failures
