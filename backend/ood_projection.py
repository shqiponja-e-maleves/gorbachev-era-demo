"""Out-of-domain action projection through draft mechanism hypotheses."""

from __future__ import annotations

import hashlib
from copy import deepcopy

try:
    from .mechanism_hypothesis import mechanism_hypothesis_guard, assumption_ledger_payload
except ImportError:
    from mechanism_hypothesis import mechanism_hypothesis_guard, assumption_ledger_payload


def build_ood_hypothesis(action_text, *, month_id="M00"):
    text = str(action_text or "").strip()
    hypothesis, advisories = mechanism_hypothesis_guard(
        {
            "name": "越界行动探索性投影",
            "description": "该行动超出现有显式机制匹配范围，仅在探索分支中作为有界机制假设。",
            "input_conditions": ["动作非空", "现有机制无关键词匹配", "不得改写外生史实"],
            "affected_fields": [
                {"field": "危机热度", "direction": "increase", "lag_months": 0, "effect_bound": {"min": 1, "max": 2}},
                {"field": "国际环境", "direction": "decrease", "lag_months": 0, "effect_bound": {"min": 1, "max": 2}},
            ],
            "confidence": "low",
            "status": "draft",
            "evidence_claim_ids": [],
        }
    )
    hypothesis["ood_action_digest"] = "OOD-%s" % hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]
    hypothesis["used_in"] = ["exploratory_branch_only"]
    hypothesis["month_id"] = month_id
    return hypothesis, advisories


def attach_ood_projection(candidate, action_text, *, month_id="M00"):
    if not isinstance(candidate, dict):
        return candidate
    hypothesis, advisories = build_ood_hypothesis(action_text, month_id=month_id)
    hidden = candidate.setdefault("hidden_backend", {})
    hidden.setdefault("advisory_notes", []).append(
        {
            "code": "OOD-ACTION-UNMATCHED",
            "message": "action did not match approved mechanisms; draft hypothesis recorded for exploratory branch",
            "details": [hypothesis.get("hypothesis_id")],
            "severity": "soft",
        }
    )
    hidden["ood_action_projection"] = {
        "active": True,
        "speculative": True,
        "frontier": "exploratory_branch_only",
        "hypothesis": deepcopy(hypothesis),
        "advisories": advisories,
    }
    ledger = assumption_ledger_payload("exploratory", month_id, [hypothesis])
    hidden["assumption_ledger_preview"] = ledger
    return candidate
