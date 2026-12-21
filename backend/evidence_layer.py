"""Evidence dossier layer for external inputs.

This module is intentionally offline by default. Runtime web access belongs
behind WEB_EVIDENCE_ENABLED and never inside the monthly engine/replay loop.
"""

from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from datetime import datetime

try:
    from .auto_adjudication import (
        decide_effect_admission,
        evidence_grade_from_dossier,
        pending_fact_ledger_entry,
        review_queue_entry,
    )
    from .config import feature_flag_enabled
    from .forbidden_field_guard import guard_llm_payload, structured_rejection
except ImportError:
    from auto_adjudication import (
        decide_effect_admission,
        evidence_grade_from_dossier,
        pending_fact_ledger_entry,
        review_queue_entry,
    )
    from config import feature_flag_enabled
    from forbidden_field_guard import guard_llm_payload, structured_rejection


VALID_CLAIM_TYPES = {
    "policy_event",
    "external_shock",
    "institutional_change",
    "public_opinion_signal",
    "other",
}
VALID_CONFIDENCE = {"low", "medium", "high"}
VALID_DIRECTIONS = {"increase", "decrease", "neutral", "mixed"}
VALID_INPUT_TYPES = {"policy_event", "external_shock", "institutional_change", "public_opinion_signal"}
PROHIBITED_EFFECT_SURFACE = ["numeric_flows", "hard_state", "hidden_backend", "committed_state"]


def canonical_json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def stable_digest(value, length=16):
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()[:length]


def utc_now_iso():
    return datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


def normalize_query_plan(plan):
    plan = deepcopy(plan or {})
    return {
        "topic": str(plan.get("topic") or ""),
        "questions": [str(item) for item in plan.get("questions") or [] if item],
        "required_source_types": [str(item) for item in plan.get("required_source_types") or [] if item],
        "jurisdiction": str(plan.get("jurisdiction") or ""),
        "time_window": deepcopy(plan.get("time_window") or {}),
        "language_preferences": [str(item) for item in plan.get("language_preferences") or [] if item],
        "disallowed_sources": [str(item) for item in plan.get("disallowed_sources") or [] if item],
    }


def raw_source_document(payload):
    payload = deepcopy(payload or {})
    source_id = str(payload.get("source_id") or "SRC-%s" % stable_digest(payload, 10).upper())
    raw_text = str(payload.get("raw_text") or "")
    doc = {
        "source_id": source_id,
        "url": str(payload.get("url") or ""),
        "title": str(payload.get("title") or ""),
        "publisher": str(payload.get("publisher") or ""),
        "published_at": str(payload.get("published_at") or ""),
        "retrieved_at": str(payload.get("retrieved_at") or utc_now_iso()),
        "language": str(payload.get("language") or ""),
        "raw_text": raw_text,
        "content_digest": stable_digest({"source_id": source_id, "raw_text": raw_text}, 24),
    }
    if isinstance(payload.get("claims"), list):
        doc["claims"] = deepcopy(payload.get("claims") or [])
    return doc


class MockWebResearchProvider:
    """Deterministic provider used by tests and offline exploratory work."""

    provider_id = "mock-web-research-provider"

    def __init__(self, documents=None):
        self.documents = [raw_source_document(row) for row in (documents or self._default_documents())]

    def _default_documents(self):
        return [
            {
                "source_id": "MOCK-SRC-001",
                "title": "Mock official chronology",
                "publisher": "offline-fixture",
                "published_at": "1985-01-01",
                "language": "en",
                "raw_text": "External pressure increased around the target month.",
                "claims": [
                    {
                        "claim_text": "External pressure increased around the target month.",
                        "claim_type": "external_shock",
                        "direction": "increase",
                        "confidence": "medium",
                        "entities": ["external_pressure"],
                    }
                ],
            }
        ]

    def search(self, query_plan):
        return deepcopy(self.documents)


class RuntimeWebResearchProvider:
    provider_id = "runtime-web-research-provider"

    def search(self, query_plan):
        if not feature_flag_enabled("WEB_EVIDENCE_ENABLED"):
            raise RuntimeError("WEB_EVIDENCE_ENABLED is false; runtime web provider disabled")
        raise RuntimeError("runtime web provider is not implemented in the offline app bundle")


class UnavailableEvidenceProvider:
    provider_id = "unavailable-evidence-provider"

    def __init__(self, reason="provider unavailable"):
        self.reason = reason

    def search(self, query_plan):
        raise RuntimeError(self.reason)


def _claim_from_payload(row, source, index):
    row = deepcopy(row or {})
    claim_type = str(row.get("claim_type") or "other")
    if claim_type not in VALID_CLAIM_TYPES:
        claim_type = "other"
    confidence = str(row.get("confidence") or "low")
    if confidence not in VALID_CONFIDENCE:
        confidence = "low"
    direction = str(row.get("direction") or "neutral")
    if direction not in VALID_DIRECTIONS:
        direction = "neutral"
    claim = {
        "claim_id": str(row.get("claim_id") or "CLAIM-%s-%02d" % (source.get("source_id"), index)),
        "claim_text": str(row.get("claim_text") or row.get("text") or source.get("raw_text") or ""),
        "claim_type": claim_type,
        "source_id": source.get("source_id"),
        "quoted_excerpt": str(row.get("quoted_excerpt") or row.get("claim_text") or "")[:500],
        "time_scope": deepcopy(row.get("time_scope") or {"valid_from": source.get("published_at") or "", "valid_to": None}),
        "entities": [str(item) for item in row.get("entities") or [] if item],
        "confidence": confidence,
        "direction": direction,
        "extraction_method": str(row.get("extraction_method") or "mock_or_rule_extraction"),
    }
    claim["digest"] = stable_digest(claim, 24)
    return claim


def extract_source_claims(source_documents):
    claims = []
    for source in source_documents or []:
        source = raw_source_document(source)
        declared = source.get("claims") if isinstance(source.get("claims"), list) else []
        if declared:
            for index, row in enumerate(declared, 1):
                guard = guard_llm_payload(row, context="evidence_claim_extraction", output_type="SourceClaim")
                if guard.get("forbidden_paths"):
                    continue
                claims.append(_claim_from_payload(row, source, index))
        elif source.get("raw_text"):
            row = {
                "claim_text": source.get("raw_text")[:500],
                "claim_type": "other",
                "confidence": "low",
                "direction": "neutral",
            }
            claims.append(_claim_from_payload(row, source, 1))
    return claims


def _confidence_rank(value):
    return {"low": 0, "medium": 1, "high": 2}.get(str(value or "low"), 0)


def _overall_confidence(claims, conflicts, gaps):
    if not claims or gaps:
        return "low"
    if conflicts:
        return "low"
    rank = min(_confidence_rank(row.get("confidence")) for row in claims)
    return ["low", "medium", "high"][rank]


def _detect_conflicts(claims):
    conflicts = []
    by_type_entity = {}
    for claim in claims:
        key = (
            claim.get("claim_type"),
            tuple(sorted(claim.get("entities") or [])),
        )
        by_type_entity.setdefault(key, []).append(claim)
    for key, rows in by_type_entity.items():
        directions = {row.get("direction") for row in rows if row.get("direction") in {"increase", "decrease"}}
        if {"increase", "decrease"} <= directions:
            conflicts.append(
                {
                    "conflict_id": "CONF-%s" % stable_digest({"key": key, "rows": rows}, 10).upper(),
                    "claim_ids": [row.get("claim_id") for row in rows],
                    "reason": "opposing_directions_for_same_claim_type_and_entities",
                }
            )
    return conflicts


def build_evidence_dossier(query_plan, provider=None):
    plan = normalize_query_plan(query_plan)
    guard = guard_llm_payload(plan, context="query_plan", output_type="QueryPlan")
    if guard.get("forbidden_paths"):
        return structured_rejection("query_plan_contains_forbidden_fields", context="query_plan", output_type="QueryPlan", payload=plan)
    provider = provider or MockWebResearchProvider()
    source_documents = [raw_source_document(row) for row in provider.search(plan)]
    claims = extract_source_claims(source_documents)
    conflicts = _detect_conflicts(claims)
    unresolved_gaps = []
    if not source_documents:
        unresolved_gaps.append({"gap_id": "GAP-NO-SOURCES", "question": "no source documents returned"})
    for question in plan.get("questions") or []:
        if not claims:
            unresolved_gaps.append({"gap_id": "GAP-%s" % stable_digest(question, 8).upper(), "question": question})
    confidence = _overall_confidence(claims, conflicts, unresolved_gaps)
    if conflicts:
        recommended = "narrative_context_only"
    elif confidence == "high":
        recommended = "verified_input"
    elif confidence == "medium":
        recommended = "external_input_only"
    else:
        recommended = "narrative_context_only"
    dossier = {
        "status": "available",
        "dossier_id": "DOS-%s" % stable_digest({"plan": plan, "claims": claims}, 12).upper(),
        "topic": plan.get("topic"),
        "query_plan": plan,
        "sources": source_documents,
        "claims": claims,
        "corroborations": [],
        "conflicts": conflicts,
        "unresolved_gaps": unresolved_gaps,
        "overall_confidence": confidence,
        "recommended_use": recommended,
    }
    dossier["evidence_grade"] = evidence_grade_from_dossier(dossier)
    dossier["effect_admission"] = decide_effect_admission(dossier["evidence_grade"], "approved")
    dossier["pending_fact_ledger"] = []
    dossier["review_queue"] = []
    if dossier["effect_admission"] in {"pending", "coarse", "exploratory_only"} or unresolved_gaps or conflicts:
        source = {"dossier_id": dossier["dossier_id"], "topic": dossier.get("topic")}
        dossier["pending_fact_ledger"].append(
            pending_fact_ledger_entry(source, month_id=str((plan.get("time_window") or {}).get("month") or ""), evidence_grade=dossier["evidence_grade"])
        )
        dossier["review_queue"].append(review_queue_entry(source, month_id=str((plan.get("time_window") or {}).get("month") or ""), reason="evidence_gap"))
    dossier["digest"] = stable_digest(dossier, 24)
    return dossier


def unavailable_evidence_dossier(query_plan, error):
    plan = normalize_query_plan(query_plan)
    dossier = {
        "status": "unavailable",
        "dossier_id": "DOS-UNAVAILABLE-%s" % stable_digest({"plan": plan, "error": str(error)}, 10).upper(),
        "topic": plan.get("topic"),
        "query_plan": plan,
        "sources": [],
        "claims": [],
        "corroborations": [],
        "conflicts": [],
        "unresolved_gaps": [{"gap_id": "GAP-EVIDENCE-PROVIDER-UNAVAILABLE", "question": str(error)[:300]}],
        "overall_confidence": "unknown",
        "recommended_use": "pending_or_exploratory_only",
        "evidence_grade": "unknown",
        "effect_admission": decide_effect_admission("unknown", "missing"),
        "pending_fact_ledger": [],
        "review_queue": [],
        "provider_error": str(error)[:500],
    }
    source = {"dossier_id": dossier["dossier_id"], "topic": dossier.get("topic"), "status": "unavailable"}
    month_id = str((plan.get("time_window") or {}).get("month") or "")
    dossier["pending_fact_ledger"].append(
        pending_fact_ledger_entry(source, month_id=month_id, reason="evidence_provider_unavailable", evidence_grade="unknown")
    )
    dossier["review_queue"].append(review_queue_entry(source, month_id=month_id, reason="evidence_provider_unavailable"))
    dossier["digest"] = stable_digest(dossier, 24)
    return dossier


class EvidenceRouter:
    def __init__(self, provider=None):
        self.provider = provider

    def route(self, query_plan):
        if not feature_flag_enabled("AUTO_EVIDENCE_ROUTING_ENABLED"):
            return unavailable_evidence_dossier(query_plan, "AUTO_EVIDENCE_ROUTING_ENABLED is false")
        provider = self.provider
        if provider is None:
            provider = MockWebResearchProvider()
        try:
            return build_evidence_dossier(query_plan, provider=provider)
        except Exception as exc:
            return unavailable_evidence_dossier(query_plan, exc)


def external_input_spec_from_dossier(dossier, *, applicable_month, allowed_effect_surface=None):
    if not isinstance(dossier, dict) or not dossier.get("dossier_id"):
        return structured_rejection("invalid_evidence_dossier", context="external_input_spec", output_type="ExternalInputSpec", payload=dossier or {})
    if dossier.get("conflicts") or dossier.get("unresolved_gaps"):
        return structured_rejection(
            "evidence_dossier_has_conflicts_or_gaps",
            context="external_input_spec",
            output_type="ExternalInputSpec",
            payload=dossier,
        )
    if dossier.get("recommended_use") not in {"external_input_only", "verified_input"}:
        return structured_rejection(
            "evidence_confidence_too_low_for_external_input",
            context="external_input_spec",
            output_type="ExternalInputSpec",
            payload=dossier,
        )
    claims = dossier.get("claims") or []
    first = claims[0] if claims else {}
    input_type = first.get("claim_type") if first.get("claim_type") in VALID_INPUT_TYPES else "external_shock"
    directions = {row.get("direction") for row in claims if row.get("direction") in VALID_DIRECTIONS}
    direction = directions.pop() if len(directions) == 1 else "mixed"
    spec = {
        "input_id": "EXTIN-%s" % stable_digest({"dossier_id": dossier.get("dossier_id"), "month": applicable_month}, 12).upper(),
        "input_type": input_type,
        "applicable_month": applicable_month,
        "source_claim_ids": [row.get("claim_id") for row in claims],
        "direction": direction,
        "intensity": "medium" if dossier.get("overall_confidence") == "medium" else "low",
        "confidence": dossier.get("overall_confidence") or "low",
        "allowed_effect_surface": list(allowed_effect_surface or []),
        "prohibited_effect_surface": list(PROHIBITED_EFFECT_SURFACE),
        "evidence_dossier_digest": dossier.get("digest"),
    }
    guard = guard_llm_payload(spec, context="external_input_spec", output_type="ExternalInputSpec")
    if guard.get("forbidden_paths"):
        return structured_rejection("external_input_spec_contains_forbidden_fields", context="external_input_spec", output_type="ExternalInputSpec", payload=spec)
    return spec
