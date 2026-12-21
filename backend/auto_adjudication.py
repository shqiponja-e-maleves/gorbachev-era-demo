"""No-block auto adjudication policy for freeworld-auto playable mode."""

from __future__ import annotations

import hashlib
import json
from copy import deepcopy

try:
    from .config import AUTO_PROGRESS_STRATEGY, SIMULATION_DEFAULT_MODE, current_feature_flags, feature_flag_enabled
except ImportError:
    from config import AUTO_PROGRESS_STRATEGY, SIMULATION_DEFAULT_MODE, current_feature_flags, feature_flag_enabled


EFFECT_ADMISSIONS = {"exact", "bounded", "coarse", "pending", "exploratory_only", "rejected"}
EVIDENCE_GRADES = {"A_verified", "B_corroborated", "C_plausible", "D_speculative", "unknown"}
MECHANISM_STATUSES = {"missing", "draft", "safe_draft", "auto_validated", "approved", "rejected"}
FRONTEND_VISIBLE_FLAGS = {name: False for name in current_feature_flags().keys()}


def stable_digest(value, length=16):
    data = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode("utf-8")).hexdigest()[:length]


def normalize_evidence_grade(value):
    value = str(value or "unknown")
    if value in EVIDENCE_GRADES:
        return value
    mapping = {
        "high": "A_verified",
        "medium": "B_corroborated",
        "low": "C_plausible",
        "speculative": "D_speculative",
    }
    return mapping.get(value, "unknown")


def normalize_mechanism_status(value):
    value = str(value or "missing")
    if value in MECHANISM_STATUSES:
        return value
    if value == "validated":
        return "auto_validated"
    return "missing"


def evidence_grade_from_dossier(dossier):
    if not isinstance(dossier, dict):
        return "unknown"
    if dossier.get("status") == "unavailable":
        return "unknown"
    if dossier.get("conflicts"):
        return "C_plausible"
    if dossier.get("unresolved_gaps"):
        return "unknown"
    confidence = str(dossier.get("overall_confidence") or "")
    if confidence == "high":
        return "A_verified"
    if confidence == "medium":
        return "B_corroborated"
    if confidence == "low" and dossier.get("claims"):
        return "C_plausible"
    return "unknown"


def mechanism_status_from_hypothesis(hypothesis):
    if not isinstance(hypothesis, dict):
        return "missing"
    status = normalize_mechanism_status(hypothesis.get("status"))
    if status == "draft":
        fields = hypothesis.get("affected_fields") or []
        if fields and not hypothesis.get("rejection_reason"):
            return "safe_draft"
    return status


def decide_effect_admission(evidence_grade="unknown", mechanism_status="missing", feasibility_grade="plausible", source_type=""):
    evidence = normalize_evidence_grade(evidence_grade)
    mechanism = normalize_mechanism_status(mechanism_status)
    if mechanism == "rejected":
        return "rejected"
    if evidence == "A_verified" and mechanism == "approved":
        return "exact"
    if evidence == "B_corroborated" and mechanism == "approved":
        return "bounded" if feasibility_grade in {"partial", "gap"} else "exact"
    if evidence == "B_corroborated" and mechanism == "auto_validated":
        return "bounded"
    if evidence == "C_plausible" and mechanism == "approved":
        return "coarse" if source_type in {"high_risk", "speculative"} else "bounded"
    if evidence == "C_plausible" and mechanism in {"draft", "safe_draft"}:
        return "exploratory_only"
    if evidence == "D_speculative" and mechanism != "approved":
        return "exploratory_only"
    if evidence == "unknown" and mechanism == "approved":
        return "pending"
    if mechanism == "missing":
        return "pending"
    if mechanism in {"draft", "safe_draft"}:
        return "pending"
    if mechanism == "auto_validated":
        return "coarse"
    return "pending"


def admission_allows_canonical(admission):
    return admission in {"exact", "bounded", "coarse"}


def admission_allows_precise_numeric_flow(admission):
    return admission == "exact"


def _row_id(prefix, value):
    return "%s-%s" % (prefix, stable_digest(value, 12).upper())


def pending_fact_ledger_entry(source, *, month_id, reason="missing_evidence", evidence_grade="unknown"):
    row = {
        "pending_fact_id": _row_id("PF", {"source": source, "month": month_id, "reason": reason}),
        "month_id": month_id,
        "source": deepcopy(source or {}),
        "reason": reason,
        "evidence_grade": normalize_evidence_grade(evidence_grade),
        "allowed_for": ["risk_note", "coarse_pressure", "exploratory_branch"],
        "forbidden_for": ["exact_numeric_flow", "completion_claim"],
        "review_month": "next_month",
    }
    row["digest"] = stable_digest(row, 24)
    return row


def mechanism_gap_ledger_entry(source, *, month_id, fallback="pending"):
    row = {
        "mechanism_gap_id": _row_id("MGAP", {"source": source, "month": month_id, "fallback": fallback}),
        "month_id": month_id,
        "trigger_source": deepcopy(source or {}),
        "fallback": fallback,
        "draft_mechanism_id": "",
        "allowed_mode": "pending_or_coarse",
        "required_test": "schema_guard_and_bounded_replay_before_exact_admission",
    }
    row["digest"] = stable_digest(row, 24)
    return row


def provisional_effect_ledger_entry(source, *, month_id, admission="pending", confidence="low"):
    row = {
        "provisional_effect_id": _row_id("PEFF", {"source": source, "month": month_id, "admission": admission}),
        "month_id": month_id,
        "source": deepcopy(source or {}),
        "effect_admission": admission if admission in EFFECT_ADMISSIONS else "pending",
        "effect_range": {"min": 0, "max": 0},
        "confidence": confidence if confidence in {"low", "medium", "high"} else "low",
        "may_enter_precise_numeric_flows": False,
        "review_month": "next_month",
    }
    row["digest"] = stable_digest(row, 24)
    return row


def review_queue_entry(source, *, month_id, reason="auto_review"):
    row = {
        "review_id": _row_id("REV", {"source": source, "month": month_id, "reason": reason}),
        "month_id": month_id,
        "reason": reason,
        "source": deepcopy(source or {}),
        "cadence": "next_month",
        "blocking": False,
        "frontstage_label": "本项进入下月复查",
    }
    row["digest"] = stable_digest(row, 24)
    return row


def scenario_bundle_for_gap(source, *, month_id):
    variants = [
        {"name": "low_effect", "epistemic_status": "assumed", "canonical_admission": "exploratory_only"},
        {"name": "medium_effect", "epistemic_status": "assumed", "canonical_admission": "exploratory_only"},
        {"name": "high_effect", "epistemic_status": "assumed", "canonical_admission": "exploratory_only"},
        {"name": "conservative_fallback", "epistemic_status": "assumed", "canonical_admission": "pending"},
    ]
    bundle = {
        "scenario_bundle_id": _row_id("SCEN", {"source": source, "month": month_id, "variants": variants}),
        "month_id": month_id,
        "source": deepcopy(source or {}),
        "variants": variants,
        "main_timeline_unchanged": True,
    }
    bundle["digest"] = stable_digest(bundle, 24)
    return bundle


def no_block_envelope(*, evidence_grade="unknown", mechanism_status="missing", source=None, month_id=""):
    admission = decide_effect_admission(evidence_grade, mechanism_status)
    source = deepcopy(source or {})
    envelope = {
        "simulation_default_mode": SIMULATION_DEFAULT_MODE,
        "auto_progress_strategy": AUTO_PROGRESS_STRATEGY,
        "effect_admission": admission,
        "evidence_grade": normalize_evidence_grade(evidence_grade),
        "mechanism_status": normalize_mechanism_status(mechanism_status),
        "main_progression_blocked": False,
        "canonical_allowed": admission_allows_canonical(admission),
        "precise_numeric_flow_allowed": admission_allows_precise_numeric_flow(admission),
        "source": source,
        "ledgers": {
            "pending_fact_ledger": [],
            "mechanism_gap_ledger": [],
            "provisional_effect_ledger": [],
            "review_queue": [],
            "assumption_ledger": [],
            "scenario_bundles": [],
        },
    }
    if admission in {"pending", "coarse", "exploratory_only"}:
        envelope["ledgers"]["pending_fact_ledger"].append(
            pending_fact_ledger_entry(source, month_id=month_id, evidence_grade=evidence_grade)
        )
        envelope["ledgers"]["review_queue"].append(review_queue_entry(source, month_id=month_id, reason="gap_or_uncertainty"))
    if normalize_mechanism_status(mechanism_status) in {"missing", "draft", "safe_draft"}:
        envelope["ledgers"]["mechanism_gap_ledger"].append(mechanism_gap_ledger_entry(source, month_id=month_id))
    if admission in {"bounded", "coarse", "pending"}:
        envelope["ledgers"]["provisional_effect_ledger"].append(
            provisional_effect_ledger_entry(source, month_id=month_id, admission=admission)
        )
    if admission == "exploratory_only" or feature_flag_enabled("AUTO_SCENARIO_BUNDLE_ENABLED"):
        envelope["ledgers"]["scenario_bundles"].append(scenario_bundle_for_gap(source, month_id=month_id))
    envelope["digest"] = stable_digest(envelope, 24)
    return envelope


def merge_ledger(hidden_backend, ledger_name, rows):
    if not rows:
        return
    target = hidden_backend.setdefault(ledger_name, [])
    existing = {row.get("digest") or row.get("%s_id" % ledger_name) for row in target if isinstance(row, dict)}
    for row in rows:
        if not isinstance(row, dict):
            continue
        marker = row.get("digest")
        if marker and marker in existing:
            continue
        target.append(deepcopy(row))
        if marker:
            existing.add(marker)


def apply_auto_playable_ledgers(candidate, *, directive=None, previous_state=None, month=None, source=None, evidence_grade="unknown", mechanism_status="missing"):
    if not feature_flag_enabled("FREEWORLD_AUTO_PLAYABLE_ENABLED"):
        return candidate
    if not isinstance(candidate, dict):
        return candidate
    month_id = (month or {}).get("month_id") if isinstance(month, dict) else str(month or "")
    hidden = candidate.setdefault("hidden_backend", {})
    hidden["freeworld_auto_playable"] = {
        "enabled": True,
        "mode": SIMULATION_DEFAULT_MODE,
        "auto_progress_strategy": AUTO_PROGRESS_STRATEGY,
        "frontstage_expose_feature_flags": False,
        "allow_user_toggle_automation": False,
        "legacy_remote_candidate_enabled": feature_flag_enabled("LEGACY_REMOTE_CANDIDATE_ENABLED"),
    }
    source_payload = deepcopy(source or {})
    if directive:
        source_payload.setdefault("directive_id", (directive or {}).get("directive_id"))
        source_payload.setdefault("source_type", (directive or {}).get("source_type"))
        compilation = (directive or {}).get("directive_compilation") or {}
        adjudication = compilation.get("adjudication") if isinstance(compilation, dict) else {}
        if isinstance(adjudication, dict):
            source_payload.setdefault("directive_adjudication_decision", adjudication.get("decision"))
            if adjudication.get("decision") == "accept":
                mechanism_status = "approved"
                evidence_grade = "B_corroborated"
            elif adjudication.get("decision") == "needs_mechanism":
                mechanism_status = "missing"
            elif adjudication.get("decision") == "needs_human_review":
                evidence_grade = "unknown"
                mechanism_status = "safe_draft"
            elif adjudication.get("decision") == "reject":
                mechanism_status = "rejected"
    envelope = no_block_envelope(
        evidence_grade=evidence_grade,
        mechanism_status=mechanism_status,
        source=source_payload,
        month_id=month_id,
    )
    hidden["freeworld_auto_playable"]["last_effect_admission"] = envelope["effect_admission"]
    hidden["freeworld_auto_playable"]["last_envelope_digest"] = envelope["digest"]
    for ledger_name, rows in envelope.get("ledgers", {}).items():
        merge_ledger(hidden, ledger_name, rows)
    hidden.setdefault("advisory_notes", []).append(
        {
            "code": "AUTO-PLAYABLE-NO-BLOCK",
            "severity": "soft",
            "message": "Missing evidence or mechanism gaps are routed to ledgers/review queues and do not block monthly progression.",
            "effect_admission": envelope["effect_admission"],
            "evidence_grade": envelope["evidence_grade"],
            "mechanism_status": envelope["mechanism_status"],
        }
    )
    return candidate


def assert_frontend_flags_hidden():
    return {
        "frontstage_expose_feature_flags": False,
        "allow_user_toggle_automation": False,
        "frontend_visible": deepcopy(FRONTEND_VISIBLE_FLAGS),
    }
