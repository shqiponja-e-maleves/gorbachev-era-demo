"""High-weight LLM political reasoning with zero state authority."""

from __future__ import annotations

import hashlib
import json
import time
import urllib.error
import urllib.request
from copy import deepcopy
from datetime import datetime

try:
    from .config import feature_flag_enabled, llm_reasoning_weight_config
    from .directive_forecaster import classify_actual_player_response
    from .forbidden_field_guard import FORBIDDEN_FIELD_KEYS, guard_llm_payload
    from .llm_gateway import route_llm_output
    from .secrets import load_secret_config, provider_profile, redact_secret
except ImportError:
    from config import feature_flag_enabled, llm_reasoning_weight_config
    from directive_forecaster import classify_actual_player_response
    from forbidden_field_guard import FORBIDDEN_FIELD_KEYS, guard_llm_payload
    from llm_gateway import route_llm_output
    from secrets import load_secret_config, provider_profile, redact_secret


POLITICAL_REASONING_PROMPT_VERSION = "llm-political-reasoning-v1"
POLITICAL_REASONING_SCHEMA_VERSION = "political_reasoning_v1"
POLITICAL_REASONING_OUTPUT_KIND = "political_reasoning_pack"

REASONING_FORBIDDEN_FIELDS = set(FORBIDDEN_FIELD_KEYS) | {
    "MonthlyCandidateJSON",
    "frontend_numeric_projection",
    "conservation_fields",
    "backend_state",
    "engine_state",
}

ALLOWED_ROOT_FIELDS = {
    "llm_output_kind",
    "schema_version",
    "month",
    "timeline_id",
    "context_digest",
    "player_route_inference",
    "directive_trajectory_forecasts",
    "agenda_proposals",
    "secretariat_advice_set",
    "political_system_reaction_forecasts",
    "directive_impact_hypotheses",
    "risk_explanations",
    "mechanism_candidate_proposals",
    "scenario_bundle_proposals",
    "evidence_needs",
    "input_dsl_proposals",
    "limitations",
    "confidence",
    "contains_state_fields",
}

CONFIDENCE = {"low", "medium", "high"}
RISK = {"low", "medium", "high", "extreme"}
LIKELIHOOD = {"low", "medium", "high"}
ROUTES = {
    "technical_economic_reform",
    "controlled_discipline",
    "publicity_reform",
    "strong_union_preservation",
    "republic_compromise",
    "fiscal_conservatism",
    "security_stabilization",
    "mixed",
    "unclear",
}
ROUTE_SHIFTS = {
    "stable",
    "shifting_toward_reform",
    "shifting_toward_discipline",
    "shifting_toward_security",
    "shifting_toward_fiscal_conservatism",
    "shifting_toward_republic_compromise",
    "unclear",
}
RESPONSE_TYPES = {
    "approve",
    "approve_with_conditions",
    "return_for_revision",
    "reject",
    "force_through",
    "defer",
    "delegate",
    "request_more_evidence",
    "unclear",
}
TARGET_TYPES = {"agenda_item", "document_scheme", "pending_directive", "review_item", "directive", "policy_signal", "personnel_case"}
AGENDA_TYPES = {
    "policy_file",
    "review_item",
    "personnel_case",
    "republic_issue",
    "fiscal_material_issue",
    "security_issue",
    "international_issue",
    "social_movement_issue",
    "mechanism_gap_issue",
    "evidence_gap_issue",
}
ADVICE_TYPES = {
    "sound",
    "biased",
    "over_cautious",
    "over_aggressive",
    "short_term_gain_long_term_cost",
    "bureaucratic_self_protection",
    "politically_safe_but_materially_weak",
    "materially_sound_but_politically_costly",
}
ACTOR_GROUPS = {
    "politburo_full_members",
    "politburo_candidate_members",
    "secretariat",
    "council_of_ministers",
    "gosplan",
    "ministry_network",
    "kgb",
    "mvd",
    "army_general_staff",
    "republic_first_secretaries",
    "trade_unions",
    "komsomol",
    "intelligentsia",
    "workers",
    "miners",
    "youth",
    "international_communist_movement",
    "eastern_bloc",
    "other",
}
STANCES = {"support", "conditional_support", "resist", "delay", "split", "seek_revision", "exploit_as_platform", "unknown"}
LIKELY_ACTIONS = {
    "vote_support",
    "vote_against",
    "abstain",
    "request_revision",
    "delay_execution",
    "narrow_scope",
    "demand_fiscal_source",
    "raise_legal_objection",
    "mobilize_public_argument",
    "seek_republic_compensation",
    "other",
}
EFFECT_DOMAINS = {
    "political_authority",
    "fiscal_material",
    "republic_relations",
    "party_faction",
    "military_security",
    "social_order",
    "economic_execution",
    "international_environment",
    "publicity_credibility",
    "cadre_morale",
    "other",
}
DIRECTIONS = {"positive", "negative", "mixed", "unclear", "increase", "decrease", "unknown"}
SAFE_DSL_OPS = {
    "enqueue_policy_signal",
    "alter_document_decision",
    "request_followup_document",
    "set_event_handling_mode",
    "create_directive_input_event",
    "set_policy_param",
    "perturb_input_indicator",
    "propose_exogenous_event",
    "create_review_queue_item",
    "create_evidence_need",
    "create_mechanism_gap",
    "create_agenda_item",
}
FORBIDDEN_DSL_OPS = {
    "set_indicator",
    "set_numeric_flow",
    "set_hard_state",
    "set_hidden_backend",
    "set_committed_state",
    "set_old_value",
    "set_new_value",
    "set_delta",
    "set_exact_delta",
    "overwrite_validation_result",
    "mark_committed",
}


def _utc_now():
    return datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


def stable_json_digest(value, length=16):
    text = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:length]


def _clean(value, limit=220):
    text = str(value or "").replace("\r", " ").replace("\n", " ").strip()
    while "  " in text:
        text = text.replace("  ", " ")
    return text[:limit]


def _candidate_month(candidate):
    return str((candidate or {}).get("month_id") or "M00")


def _timeline_id(candidate):
    hidden = (candidate or {}).get("hidden_backend") or {}
    return str((candidate or {}).get("timeline_id") or hidden.get("timeline_id") or "main")


def _directive_text(directive):
    if not isinstance(directive, dict):
        return ""
    return _clean(directive.get("raw_text") or directive.get("text") or directive.get("directive_text") or "", 800)


def _directive_id(directive):
    if not isinstance(directive, dict):
        return ""
    return str(directive.get("directive_id") or directive.get("source_directive_id") or "")


def _doc_id(doc):
    return str(doc.get("document_id") or doc.get("doc_id") or doc.get("id") or "")


def _route_vector_from_text(text):
    vector = {
        "technical_economic_reform": "medium",
        "controlled_discipline": "medium",
        "publicity_reform": "low",
        "strong_union_preservation": "medium",
        "republic_compromise": "low",
        "fiscal_conservatism": "medium",
        "security_stabilization": "low",
    }
    if any(term in text for term in ("试行", "改革", "技术", "经济", "效率")):
        vector["technical_economic_reform"] = "high"
    if any(term in text for term in ("纪律", "整顿", "防止", "层层加码", "复查")):
        vector["controlled_discipline"] = "high"
    if any(term in text for term in ("财政", "预算", "压降", "来源")):
        vector["fiscal_conservatism"] = "high"
    if any(term in text for term in ("共和国", "地方", "民族")):
        vector["republic_compromise"] = "medium"
    if any(term in text for term in ("强力", "军队", "安全", "秩序")):
        vector["security_stabilization"] = "medium"
    return vector


def build_safe_local_context(candidate, directive=None, previous_state=None):
    month = _candidate_month(candidate)
    timeline_id = _timeline_id(candidate)
    directive_text = _directive_text(directive)
    directive_digest = stable_json_digest({"id": _directive_id(directive), "text": directive_text, "month": month})
    docs = []
    for doc in ((candidate or {}).get("documents") or [])[:8]:
        if not isinstance(doc, dict):
            continue
        docs.append(
            {
                "document_id": _doc_id(doc),
                "title": _clean(doc.get("title") or "本月文件", 120),
                "issuer": _clean(doc.get("issuer") or doc.get("receiving_agency") or "", 80),
                "topic": _clean(doc.get("topic") or doc.get("basic_content") or "", 160),
                "secretariat_advice_summary": _clean(doc.get("secretariat_advice") or doc.get("recommended_plan") or "", 160),
            }
        )
    state_delta = (candidate or {}).get("state_delta") or {}
    review = state_delta.get("review_queue") or []
    mechanism_gaps = (((candidate or {}).get("hidden_backend") or {}).get("mechanism_gap_ledger") or [])[:5]
    evidence_gaps = (((candidate or {}).get("hidden_backend") or {}).get("evidence_needs") or [])[:5]
    context = {
        "context_kind": "SafeLocalContext",
        "prompt_version": POLITICAL_REASONING_PROMPT_VERSION,
        "month": month,
        "timeline_id": timeline_id,
        "player_history_summary": {
            "recent_directives": [
                {
                    "directive_id": _directive_id(directive) or "current_directive",
                    "text_summary": directive_text,
                    "digest": directive_digest,
                }
            ]
            if directive_text
            else [],
            "directive_style_patterns": [],
            "frequent_added_conditions": [],
            "forced_order_count_last_6_months": 1 if "必须" in directive_text or "强制" in directive_text else 0,
            "return_for_revision_count_last_6_months": 1 if "退回" in directive_text or "重拟" in directive_text else 0,
            "preferred_policy_areas": [],
            "known_player_constraints": [],
            "route_vector": _route_vector_from_text(directive_text),
        },
        "current_state_summary": {
            "top_risks": [_clean((row.get("risk") if isinstance(row, dict) else row) or "", 120) for row in review[:5]],
            "top_opportunities": [],
            "fiscal_material_constraints_summary": {
                "fiscal": _clean((state_delta.get("fiscal_driver") or {}).get("public_label") or "", 120),
                "material": _clean((state_delta.get("operation_material") or {}).get("public_label") or "", 120),
            },
            "republic_pressure_summary": _clean((state_delta.get("republic_aggregate_summary") or {}).get("public_line") or "", 160),
            "politburo_resistance_summary": (state_delta.get("politburo_vote_snapshot") or {}).get("public_summary") or {},
            "military_security_summary": _clean((((candidate or {}).get("hard_state_candidate") or {}).get("crisis_state") or {}).get("public_line") or "", 160),
            "social_movement_summary": "",
            "international_pressure_summary": "",
        },
        "available_agenda_inputs": {
            "pending_documents": docs,
            "pending_directives": [],
            "review_due_items": [
                {
                    "review_id": "review_%02d" % (index + 1),
                    "title": _clean(row.get("item") if isinstance(row, dict) else row, 120),
                }
                for index, row in enumerate(review[:6])
            ],
            "historical_pressure_sources": [],
            "mechanism_gaps": deepcopy(mechanism_gaps),
            "evidence_gaps": deepcopy(evidence_gaps),
        },
        "allowed_outputs": _allowed_outputs_from_flags(),
        "forbidden_fields": sorted(REASONING_FORBIDDEN_FIELDS),
        "weights_policy": llm_reasoning_weight_config(),
        "required_output_contract": _reasoning_output_contract(),
        "minimal_valid_example": _minimal_valid_reasoning_example(month, timeline_id),
    }
    context["context_digest"] = stable_json_digest(context)
    return context


def _reasoning_output_contract():
    return {
        "root_required": [
            "llm_output_kind",
            "schema_version",
            "month",
            "timeline_id",
            "context_digest",
            "player_route_inference",
            "directive_trajectory_forecasts",
            "agenda_proposals",
            "secretariat_advice_set",
            "political_system_reaction_forecasts",
            "directive_impact_hypotheses",
            "risk_explanations",
            "mechanism_candidate_proposals",
            "scenario_bundle_proposals",
            "evidence_needs",
            "input_dsl_proposals",
            "limitations",
            "confidence",
            "contains_state_fields",
        ],
        "llm_output_kind": POLITICAL_REASONING_OUTPUT_KIND,
        "schema_version": POLITICAL_REASONING_SCHEMA_VERSION,
        "contains_state_fields": False,
        "confidence_enum": sorted(CONFIDENCE),
        "route_enum": sorted(ROUTES),
        "route_shift_enum": sorted(ROUTE_SHIFTS),
        "response_enum": sorted(RESPONSE_TYPES),
        "risk_enum": sorted(RISK),
        "likelihood_enum": sorted(LIKELIHOOD),
        "exact_enums_by_field": {
            "agenda_type": sorted(AGENDA_TYPES),
            "advice_type": sorted(ADVICE_TYPES),
            "target_type_for_directive_forecast": ["agenda_item", "document_scheme", "pending_directive", "review_item"],
            "target_type_for_reaction": sorted(TARGET_TYPES),
            "actor_group": sorted(ACTOR_GROUPS),
            "expected_stance": sorted(STANCES),
            "likely_action": sorted(LIKELY_ACTIONS),
            "effect_domain": sorted(EFFECT_DOMAINS),
            "direction": sorted(DIRECTIONS),
            "mechanism_suggested_status": ["draft", "safe_draft", "needs_evidence", "exploratory_only"],
            "allowed_input_dsl_ops": sorted(SAFE_DSL_OPS),
        },
        "strict_enum_policy": "Use only exact enum strings. Do not translate enum values. If unsure, omit that child object or use unclear/other where allowed.",
        "required_note": "Return these exact root keys. Do not return a simplified wrapper, prose summary, or alternate schema.",
    }


def _minimal_valid_reasoning_example(month, timeline_id):
    return {
        "llm_output_kind": POLITICAL_REASONING_OUTPUT_KIND,
        "schema_version": POLITICAL_REASONING_SCHEMA_VERSION,
        "month": month,
        "timeline_id": timeline_id,
        "context_digest": "<copy request context_digest>",
        "player_route_inference": {
            "dominant_route": "mixed",
            "secondary_routes": ["technical_economic_reform"],
            "route_vector": {
                "technical_economic_reform": "medium",
                "controlled_discipline": "medium",
                "publicity_reform": "low",
                "strong_union_preservation": "medium",
                "republic_compromise": "low",
                "fiscal_conservatism": "medium",
                "security_stabilization": "low",
            },
            "route_shift": "stable",
            "evidence_directive_ids": [],
            "evidence_summary": "Use directive evidence only.",
            "confidence": "medium",
            "uncertainties": [],
        },
        "directive_trajectory_forecasts": [],
        "agenda_proposals": [],
        "secretariat_advice_set": [],
        "political_system_reaction_forecasts": [],
        "directive_impact_hypotheses": [],
        "risk_explanations": [],
        "mechanism_candidate_proposals": [],
        "scenario_bundle_proposals": [],
        "evidence_needs": [],
        "input_dsl_proposals": [],
        "limitations": [],
        "confidence": "medium",
        "contains_state_fields": False,
    }


def _allowed_outputs_from_flags():
    rows = []
    if feature_flag_enabled("LLM_PLAYER_ROUTE_INFERENCE_ENABLED"):
        rows.append("player_route_inference")
    if feature_flag_enabled("LLM_DIRECTIVE_TRAJECTORY_FORECAST_ENABLED"):
        rows.append("directive_trajectory_forecast")
    if feature_flag_enabled("LLM_AGENDA_GENERATION_ENABLED"):
        rows.append("agenda_proposal")
    if feature_flag_enabled("LLM_SECRETARIAT_ADVICE_GENERATION_ENABLED"):
        rows.append("secretariat_advice")
    if feature_flag_enabled("LLM_SYSTEM_REACTION_FORECAST_ENABLED"):
        rows.append("political_system_reaction_forecast")
    if feature_flag_enabled("LLM_DIRECTIVE_IMPACT_HYPOTHESIS_ENABLED"):
        rows.append("directive_impact_hypothesis")
    rows.extend(["risk_explanation"])
    if feature_flag_enabled("LLM_MECHANISM_CANDIDATE_PROPOSAL_ENABLED"):
        rows.append("mechanism_candidate_proposal")
    if feature_flag_enabled("LLM_SCENARIO_BUNDLE_PROPOSAL_ENABLED"):
        rows.append("scenario_bundle_proposal")
    rows.extend(["evidence_need", "input_dsl_proposal"])
    return rows


def _safe_json(value, limit=60000):
    text = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    if len(text) <= limit:
        return text
    return text[:limit] + "...<truncated>"


def _strip_json_fence(value):
    text = str(value or "").strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].strip().startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return text


def parse_reasoning_pack_text(text):
    cleaned = _strip_json_fence(text)
    decoder = json.JSONDecoder()
    for index, char in enumerate(cleaned):
        if char != "{":
            continue
        try:
            parsed, _ = decoder.raw_decode(cleaned[index:])
        except Exception:
            continue
        if isinstance(parsed, dict):
            return parsed
    raise RuntimeError("model response is not an LLMReasoningPack JSON object")


def normalize_reasoning_pack_enums(pack):
    if not isinstance(pack, dict):
        return pack
    result = deepcopy(pack)
    if isinstance(result.get("player_route_inference"), dict):
        route = result["player_route_inference"]
        route["dominant_route"] = _enum_route(route.get("dominant_route"))
        route["route_shift"] = _enum_route_shift(route.get("route_shift"))
        route["confidence"] = _enum_confidence(route.get("confidence"))
        vector = route.get("route_vector") or {}
        if isinstance(vector, dict):
            for key, value in list(vector.items()):
                vector[key] = _enum_confidence(value)
    for row in result.get("directive_trajectory_forecasts") or []:
        if not isinstance(row, dict):
            continue
        row["target_type"] = _enum_target_type(row.get("target_type"), forecast=True)
        row["most_likely_response"] = _enum_response(row.get("most_likely_response"))
        row["confidence"] = _enum_confidence(row.get("confidence"))
        distribution = row.get("predicted_response_distribution") or {}
        if isinstance(distribution, dict):
            normalized = {}
            for key, value in distribution.items():
                normalized[_enum_response_key(key)] = _enum_likelihood(value)
            row["predicted_response_distribution"] = normalized
        for condition in row.get("likely_added_conditions") or []:
            if isinstance(condition, dict):
                condition["confidence"] = _enum_confidence(condition.get("confidence"))
    for row in result.get("agenda_proposals") or []:
        if not isinstance(row, dict):
            continue
        row["agenda_type"] = _enum_agenda_type(row.get("agenda_type"))
        row["confidence"] = _enum_confidence(row.get("confidence"))
        for option in row.get("available_options") or []:
            if isinstance(option, dict):
                option["likely_player_fit"] = _enum_confidence(option.get("likely_player_fit"))
                option["risk_badge"] = _enum_risk(option.get("risk_badge"))
    for row in result.get("secretariat_advice_set") or []:
        if isinstance(row, dict):
            row["advice_type"] = _enum_advice_type(row.get("advice_type"))
            row["confidence"] = _enum_confidence(row.get("confidence"))
    for row in result.get("political_system_reaction_forecasts") or []:
        if not isinstance(row, dict):
            continue
        row["target_type"] = _enum_target_type(row.get("target_type"), forecast=False)
        row["procedural_risk"] = _enum_risk(row.get("procedural_risk"))
        row["execution_risk"] = _enum_risk(row.get("execution_risk"))
        row["agenda_control_risk"] = _enum_risk(row.get("agenda_control_risk"))
        row["confidence"] = _enum_confidence(row.get("confidence"))
        for reaction in row.get("actor_reactions") or []:
            if isinstance(reaction, dict):
                reaction["actor_group"] = _enum_actor_group(reaction.get("actor_group"))
                reaction["expected_stance"] = _enum_stance(reaction.get("expected_stance"))
                reaction["likely_action"] = _enum_likely_action(reaction.get("likely_action"))
                reaction["risk_level"] = _enum_risk(reaction.get("risk_level"))
                reaction["confidence"] = _enum_confidence(reaction.get("confidence"))
    for row in result.get("directive_impact_hypotheses") or []:
        if not isinstance(row, dict):
            continue
        row["confidence"] = _enum_confidence(row.get("confidence"))
        for section in ("short_term", "medium_term", "long_term"):
            block = row.get(section) or {}
            if not isinstance(block, dict):
                continue
            for effect in block.get("likely_effects") or []:
                if isinstance(effect, dict):
                    effect["effect_domain"] = _enum_effect_domain(effect.get("effect_domain"))
                    effect["direction"] = _enum_direction(effect.get("direction"))
                    effect["risk_level"] = _enum_risk(effect.get("risk_level"))
                    effect["confidence"] = _enum_confidence(effect.get("confidence"))
        for burden in row.get("residual_burdens") or []:
            if isinstance(burden, dict):
                burden["confidence"] = _enum_confidence(burden.get("confidence"))
    for row in result.get("mechanism_candidate_proposals") or []:
        if isinstance(row, dict):
            row["suggested_status"] = _enum_mechanism_status(row.get("suggested_status"))
            row["confidence"] = _enum_confidence(row.get("confidence"))
            for field_row in row.get("affected_fields_directional") or []:
                if isinstance(field_row, dict):
                    field_row["direction"] = _enum_direction(field_row.get("direction"))
    for row in result.get("scenario_bundle_proposals") or []:
        if isinstance(row, dict):
            row["confidence"] = _enum_confidence(row.get("confidence"))
            for variant in row.get("variants") or []:
                if isinstance(variant, dict):
                    variant["confidence"] = _enum_confidence(variant.get("confidence"))
    for row in result.get("evidence_needs") or []:
        if isinstance(row, dict):
            row["confidence"] = _enum_confidence(row.get("confidence"))
    for row in result.get("input_dsl_proposals") or []:
        if isinstance(row, dict):
            row["requires_local_adjudication"] = True
            for op in row.get("ops") or []:
                if isinstance(op, dict):
                    op["op"] = _enum_input_op(op.get("op"))
                    op["confidence"] = _enum_confidence(op.get("confidence"))
    result["confidence"] = _enum_confidence(result.get("confidence"))
    if "contains_state_fields" not in result:
        result["contains_state_fields"] = False
    return result


def _norm(value):
    return str(value or "").strip().lower().replace("-", "_").replace(" ", "_")


def _enum_confidence(value):
    norm = _norm(value)
    if norm in {"high", "较高", "高", "strong", "likely", "very_likely"}:
        return "high"
    if norm in {"low", "较低", "低", "weak", "unlikely"}:
        return "low"
    return "medium"


def _enum_likelihood(value):
    return _enum_confidence(value)


def _enum_risk(value):
    norm = _norm(value)
    if norm in {"extreme", "极高", "very_high"}:
        return "extreme"
    if norm in {"high", "较高", "高"}:
        return "high"
    if norm in {"low", "较低", "低"}:
        return "low"
    return "medium"


def _enum_route(value):
    norm = _norm(value)
    aliases = {
        "conditional_reform": "mixed",
        "controlled_reform": "mixed",
        "economic_reform": "technical_economic_reform",
        "discipline": "controlled_discipline",
        "security": "security_stabilization",
        "fiscal": "fiscal_conservatism",
    }
    return aliases.get(norm, norm if norm in ROUTES else "mixed")


def _enum_route_shift(value):
    norm = _norm(value)
    aliases = {"toward_reform": "shifting_toward_reform", "toward_discipline": "shifting_toward_discipline"}
    return aliases.get(norm, norm if norm in ROUTE_SHIFTS else "stable")


def _enum_response(value):
    norm = _norm(value)
    aliases = {
        "conditional_approval": "approve_with_conditions",
        "approve_conditionally": "approve_with_conditions",
        "approve_with_condition": "approve_with_conditions",
        "revision": "return_for_revision",
        "revise": "return_for_revision",
        "request_revision": "return_for_revision",
        "postpone": "defer",
        "delay": "defer",
        "ask_more_evidence": "request_more_evidence",
        "more_evidence": "request_more_evidence",
    }
    return aliases.get(norm, norm if norm in RESPONSE_TYPES else "unclear")


def _enum_response_key(value):
    response = _enum_response(value)
    return response if response != "unclear" else "request_more_evidence"


def _enum_target_type(value, *, forecast=False):
    norm = _norm(value)
    aliases = {
        "document": "document_scheme",
        "policy_file": "document_scheme",
        "agenda": "agenda_item",
        "review": "review_item",
        "pending": "pending_directive",
    }
    target = aliases.get(norm, norm)
    allowed = {"agenda_item", "document_scheme", "pending_directive", "review_item"} if forecast else TARGET_TYPES
    return target if target in allowed else ("document_scheme" if forecast else "agenda_item")


def _enum_agenda_type(value):
    norm = _norm(value)
    aliases = {"policy": "policy_file", "document_scheme": "policy_file", "review": "review_item", "mechanism_gap": "mechanism_gap_issue", "evidence_gap": "evidence_gap_issue"}
    return aliases.get(norm, norm if norm in AGENDA_TYPES else "review_item")


def _enum_advice_type(value):
    norm = _norm(value)
    aliases = {
        "short_termist": "short_term_gain_long_term_cost",
        "politically_safe": "politically_safe_but_materially_weak",
        "materially_sound": "materially_sound_but_politically_costly",
        "cautious": "over_cautious",
        "aggressive": "over_aggressive",
    }
    return aliases.get(norm, norm if norm in ADVICE_TYPES else "partial")


def _enum_actor_group(value):
    norm = _norm(value)
    aliases = {"politburo": "politburo_full_members", "ministers": "council_of_ministers", "army": "army_general_staff", "republics": "republic_first_secretaries", "unions": "trade_unions"}
    return aliases.get(norm, norm if norm in ACTOR_GROUPS else "other")


def _enum_stance(value):
    norm = _norm(value)
    aliases = {"conditional": "conditional_support", "oppose": "resist", "resistance": "resist", "revision": "seek_revision"}
    return aliases.get(norm, norm if norm in STANCES else "unknown")


def _enum_likely_action(value):
    norm = _norm(value)
    aliases = {"support": "vote_support", "oppose": "vote_against", "revise": "request_revision", "delay": "delay_execution", "fiscal_source": "demand_fiscal_source", "legal_objection": "raise_legal_objection"}
    return aliases.get(norm, norm if norm in LIKELY_ACTIONS else "other")


def _enum_effect_domain(value):
    norm = _norm(value)
    aliases = {"economic": "economic_execution", "fiscal": "fiscal_material", "republics": "republic_relations", "authority": "political_authority", "security": "military_security"}
    return aliases.get(norm, norm if norm in EFFECT_DOMAINS else "other")


def _enum_direction(value):
    norm = _norm(value)
    aliases = {"up": "increase", "down": "decrease", "positive_effect": "positive", "negative_effect": "negative"}
    return aliases.get(norm, norm if norm in DIRECTIONS else "unclear")


def _enum_mechanism_status(value):
    norm = _norm(value)
    aliases = {"safe": "safe_draft", "evidence_needed": "needs_evidence", "sandbox": "exploratory_only"}
    return aliases.get(norm, norm if norm in {"draft", "safe_draft", "needs_evidence", "exploratory_only"} else "draft")


def _enum_input_op(value):
    norm = _norm(value)
    aliases = {"review_queue_item": "create_review_queue_item", "evidence_need": "create_evidence_need", "mechanism_gap": "create_mechanism_gap", "agenda_item": "create_agenda_item"}
    return aliases.get(norm, norm)


def _extract_text(response_payload):
    if isinstance(response_payload, dict) and isinstance(response_payload.get("output_text"), str):
        return response_payload.get("output_text") or ""
    if not isinstance(response_payload, dict):
        return str(response_payload or "")
    choices = response_payload.get("choices") or []
    if choices:
        content = ((choices[0] or {}).get("message") or {}).get("content")
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            return "".join(str(row.get("text") or row.get("content") or "") for row in content if isinstance(row, dict))
    parts = []
    for item in response_payload.get("output") or []:
        for content in item.get("content") or []:
            if isinstance(content, dict):
                if content.get("type") == "refusal" or content.get("refusal"):
                    raise RuntimeError("model refused SafeLocalContext")
                parts.append(str(content.get("text") or ""))
    return "".join(parts)


def _reasoning_request_body(config, safe_context):
    profile = provider_profile(config.get("provider"))
    model = config.get("primary_model") or profile.get("default_model")
    effort = config.get("reasoning_effort") or profile.get("reasoning_effort") or "high"
    instructions = (
        "You are a political forecasting and agenda reasoning model, not a state generator. "
        "Produce predictions, hypotheses, proposals, risks, and input-side DSL candidates only. "
        "Return exactly one LLMReasoningPack JSON object with llm_output_kind='political_reasoning_pack' and schema_version='political_reasoning_v1'. "
        "Use the exact root keys in required_output_contract; do not return a simplified wrapper, alternative schema, markdown, or prose-only summary. "
        "month, timeline_id, and context_digest must exactly match the SafeLocalContext. "
        "contains_state_fields must be false. "
        "All enum values must be copied exactly from required_output_contract.exact_enums_by_field. Do not translate enum values into Chinese. "
        "If you are unsure about an enum, omit that child object instead of inventing a value. "
        "It is valid to return empty arrays for complex child lists; the route inference alone is enough if strict compliance is uncertain. "
        "Do not output MonthlyCandidateJSON, candidate, numeric_flows, indicators, hard_state, hidden_backend, "
        "committed_state, old_value, new_value, delta, exact_delta, validation_result, conservation fields, "
        "frontend numeric projection, backend_state, or engine_state. "
        "If you express effects, use direction, risk_level, horizon, confidence, mechanism_hint, review_month, or input_constraint. "
        "If the situation is ambiguous, include scenario variants or limitations. "
        "Secretariat advice may be biased, over-cautious, or short-termist when historically plausible. "
        "Output JSON only; do not include chain-of-thought."
    )
    prompt_text = _safe_json(safe_context)
    if config.get("api_style") == "responses":
        return {
            "model": model,
            "instructions": instructions,
            "input": prompt_text,
            "reasoning": {"effort": effort},
            "text": {"format": {"type": "json_object"}},
            "max_output_tokens": 7000,
        }
    return {
        "model": model,
        "messages": [{"role": "system", "content": instructions}, {"role": "user", "content": prompt_text}],
        "response_format": {"type": "json_object"},
        "temperature": 0.2,
        "max_tokens": 7000,
    }


def call_political_reasoning_llm(safe_context, *, retries=1):
    config = load_secret_config()
    profile = provider_profile(config.get("provider"))
    api_key = config.get("openai_api_key") or ""
    if not api_key:
        raise RuntimeError("LLMPoliticalReasoningLayer has no configured API key")
    body = _reasoning_request_body(config, safe_context)
    request_bytes = json.dumps(body, ensure_ascii=False).encode("utf-8")
    last_error = None
    for attempt in range(int(retries) + 1):
        request = urllib.request.Request(
            profile["api_url"],
            data=request_bytes,
            headers={"Content-Type": "application/json", "Authorization": "Bearer %s" % api_key},
            method="POST",
        )
        try:
            try:
                timeout_seconds = int(config.get("timeout_seconds") or 180)
            except (TypeError, ValueError):
                timeout_seconds = 180
            timeout_seconds = max(10, min(300, timeout_seconds))
            with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
                response_payload = json.loads(response.read().decode("utf-8"))
            return normalize_reasoning_pack_enums(parse_reasoning_pack_text(_extract_text(response_payload)))
        except urllib.error.HTTPError as exc:
            try:
                safe_error = redact_secret(exc.read().decode("utf-8", errors="replace")[:1200], api_key)
            except Exception:
                safe_error = redact_secret(str(exc), api_key)
            last_error = RuntimeError("political reasoning HTTP %s: %s" % (getattr(exc, "code", ""), safe_error))
        except (urllib.error.URLError, TimeoutError, OSError, ValueError, RuntimeError, json.JSONDecodeError) as exc:
            last_error = RuntimeError(redact_secret(str(exc), api_key))
        if attempt < int(retries):
            time.sleep(min(2.0, 0.5 * (2 ** attempt)))
    raise last_error or RuntimeError("LLMPoliticalReasoningLayer failed")


def local_reasoning_fallback(candidate, directive=None, safe_context=None):
    safe_context = safe_context or build_safe_local_context(candidate, directive)
    month = safe_context.get("month")
    timeline_id = safe_context.get("timeline_id")
    docs = ((safe_context.get("available_agenda_inputs") or {}).get("pending_documents") or [])
    target_id = (docs[0] or {}).get("document_id") if docs else "monthly_agenda"
    route_vector = ((safe_context.get("player_history_summary") or {}).get("route_vector") or _route_vector_from_text(_directive_text(directive)))
    agenda_id = "agenda_%s_primary" % month.lower()
    pack = {
        "llm_output_kind": POLITICAL_REASONING_OUTPUT_KIND,
        "schema_version": POLITICAL_REASONING_SCHEMA_VERSION,
        "month": month,
        "timeline_id": timeline_id,
        "context_digest": safe_context.get("context_digest"),
        "player_route_inference": {
            "dominant_route": "mixed",
            "secondary_routes": ["technical_economic_reform", "controlled_discipline"],
            "route_vector": route_vector,
            "route_shift": "stable",
            "evidence_directive_ids": [row.get("directive_id") for row in (safe_context.get("player_history_summary") or {}).get("recent_directives") or [] if row.get("directive_id")],
            "evidence_summary": "本地保守推理按当前批示措辞识别路线。",
            "confidence": "medium",
            "uncertainties": [],
        },
        "directive_trajectory_forecasts": [
            {
                "forecast_id": "forecast_%s_primary" % month.lower(),
                "target_id": target_id or "monthly_agenda",
                "target_type": "document_scheme" if docs else "agenda_item",
                "predicted_response_distribution": {
                    "approve": "medium",
                    "approve_with_conditions": "high",
                    "return_for_revision": "medium",
                    "reject": "low",
                    "force_through": "low",
                    "defer": "medium",
                    "delegate": "medium",
                    "request_more_evidence": "medium",
                },
                "most_likely_response": "approve_with_conditions",
                "likely_added_conditions": [
                    {"condition_type": "legal_procedure", "condition_text": "补充执行细则并保留复查。", "confidence": "medium"}
                ],
                "player_rationale_prediction": "玩家可能允许试行，但会限制基层执行外溢。",
                "secretariat_risk_note": "主要风险在会签、资源承接和执行口径。",
                "confidence": "medium",
            }
        ],
        "agenda_proposals": [
            {
                "agenda_id": agenda_id,
                "title": "下月执行细则与承接能力复核",
                "agenda_type": "review_item",
                "why_now": "本月批示和承办风险需要形成下月复查入口。",
                "trigger_sources": [target_id] if target_id else [],
                "available_options": [
                    {
                        "option_id": "A",
                        "summary": "先由书记处复核执行口径，再交承办部门细化。",
                        "positive_case": "程序风险较低。",
                        "negative_case": "推进速度较慢。",
                        "likely_player_fit": "medium",
                        "risk_badge": "medium",
                        "requires_local_checks": ["procedure_check", "fiscal_source"],
                    }
                ],
                "secretariat_recommendation": {
                    "recommended_option_id": "A",
                    "recommendation_quality": "partial",
                    "known_blind_spots": ["地方承接差异可能被低估"],
                    "reasoning_summary": "本地模板给出保守书记处建议。",
                },
                "confidence": "medium",
            }
        ],
        "secretariat_advice_set": [
            {
                "agenda_id": agenda_id,
                "recommended_option_id": "A",
                "advice_type": "politically_safe_but_materially_weak",
                "why_secretariat_recommends_it": "程序上较稳，便于会签。",
                "what_it_misses": ["材料供给约束仍可能滞后"],
                "likely_short_term_gain": "降低同月程序冲突。",
                "likely_long_term_cost": "可能留下执行迟滞。",
                "confidence": "medium",
            }
        ],
        "political_system_reaction_forecasts": [
            {
                "reaction_id": "reaction_%s_primary" % month.lower(),
                "target_id": target_id or agenda_id,
                "target_type": "document_scheme" if docs else "agenda_item",
                "actor_reactions": [
                    {
                        "actor_group": "secretariat",
                        "expected_stance": "conditional_support",
                        "likely_action": "request_revision",
                        "risk_level": "medium",
                        "reasoning_summary": "书记处倾向要求边界和程序。",
                        "confidence": "medium",
                    }
                ],
                "procedural_risk": "medium",
                "execution_risk": "medium",
                "agenda_control_risk": "low",
                "confidence": "medium",
            }
        ],
        "directive_impact_hypotheses": [
            {
                "impact_hypothesis_id": "impact_%s_primary" % month.lower(),
                "source_directive_or_option_id": target_id or agenda_id,
                "impact_summary": "若附条件批准，短期程序风险下降，但中期执行和资源压力仍需复查。",
                "short_term": {
                    "horizon": "same_month",
                    "likely_effects": [
                        {
                            "effect_domain": "economic_execution",
                            "direction": "mixed",
                            "mechanism_hint": "执行边界约束",
                            "risk_level": "medium",
                            "confidence": "medium",
                        }
                    ],
                },
                "medium_term": {"horizon": "three_to_twelve_months", "likely_effects": []},
                "long_term": {"horizon": "one_year_plus", "likely_effects": []},
                "residual_burdens": [
                    {
                        "burden_type": "institutional_complexity",
                        "description": "会签和复查成本可能残留。",
                        "likely_review_month": _next_month(month),
                        "confidence": "medium",
                    }
                ],
                "conditions_for_positive_outcome": ["部门细则及时落地"],
                "conditions_for_failure": ["基层层层加码"],
                "required_local_checks": ["procedure_check", "material_check"],
                "confidence": "medium",
            }
        ],
        "risk_explanations": [
            {
                "risk_id": "risk_%s_primary" % month.lower(),
                "summary": "主要风险不是立即状态变化，而是执行链条和会签成本。",
                "risk_level": "medium",
                "confidence": "medium",
            }
        ],
        "mechanism_candidate_proposals": [
            {
                "mechanism_candidate_id": "mech_candidate_%s_coordination" % month.lower(),
                "missing_mechanism_context": "跨部门会签和基层承接差异需要更细机制。",
                "mechanism_family": "coordination_risk",
                "input_conditions": ["directive_has_conditions"],
                "affected_domains": ["economic_execution", "fiscal_material"],
                "affected_fields_directional": [{"field": "供应稳定", "direction": "mixed", "lag_hint": "one_to_three_months", "bound_hint": "medium"}],
                "required_local_checks": ["MechanismRouter"],
                "failure_modes": ["程序拖延"],
                "residual_effects": ["review_next_month"],
                "suggested_status": "safe_draft",
                "confidence": "medium",
            }
        ],
        "scenario_bundle_proposals": [
            {
                "scenario_bundle_id": "scenario_%s_coordination" % month.lower(),
                "source_context_id": target_id or agenda_id,
                "why_multiple_scenarios_needed": "机制和证据尚不足以精确闭环。",
                "variants": [
                    {"variant_id": "low_effect", "variant_name": "低效应", "assumption_summary": "执行被程序吸收。", "mechanism_assumption": "低承接", "evidence_assumption": "待核", "expected_directional_effects": [], "confidence": "medium"},
                    {"variant_id": "medium_effect", "variant_name": "中效应", "assumption_summary": "执行部分落地。", "expected_directional_effects": [], "confidence": "medium"},
                    {"variant_id": "adverse_feedback", "variant_name": "反向反馈", "assumption_summary": "基层加码造成反弹。", "expected_directional_effects": [], "confidence": "low"},
                ],
                "recommended_primary_variant": "medium_effect",
                "confidence": "medium",
            }
        ],
        "evidence_needs": [
            {
                "evidence_need_id": "evidence_%s_execution" % month.lower(),
                "topic": "基层执行承接能力",
                "why_needed": "判断是否会产生层层加码。",
                "confidence": "medium",
            }
        ],
        "input_dsl_proposals": [
            {
                "dsl_proposal_id": "dsl_%s_review" % month.lower(),
                "source_reasoning_id": "impact_%s_primary" % month.lower(),
                "ops": [
                    {
                        "op": "create_review_queue_item",
                        "applicable_month": _next_month(month),
                        "payload": {"topic": "执行细则复查"},
                        "source_text_or_reasoning": "中期残余需要复查。",
                        "confidence": "medium",
                    }
                ],
                "requires_local_adjudication": True,
            }
        ],
        "limitations": ["本地模板 fallback 未调用真实模型。"],
        "confidence": "medium",
        "contains_state_fields": False,
    }
    return pack


def _next_month(month):
    try:
        ordinal = int(str(month or "M00")[1:])
    except (TypeError, ValueError):
        ordinal = 0
    return "M%02d" % (ordinal + 1)


def validate_reasoning_pack(pack, safe_context=None):
    failures = []
    if not isinstance(pack, dict):
        return _validation(False, ["pack_not_object"], pack={}, safe_context=safe_context)
    gateway_report = route_llm_output(
        pack,
        expected_kind=POLITICAL_REASONING_OUTPUT_KIND,
        context="llm_political_reasoning",
    )
    if not gateway_report.get("accepted"):
        failures.append("llm_gateway_rejected:%s" % gateway_report.get("reason"))
    unknown = sorted(set(pack.keys()) - ALLOWED_ROOT_FIELDS)
    if unknown:
        failures.extend("unknown_root_field:%s" % key for key in unknown)
    if pack.get("llm_output_kind") != POLITICAL_REASONING_OUTPUT_KIND:
        failures.append("wrong_llm_output_kind")
    if pack.get("schema_version") != POLITICAL_REASONING_SCHEMA_VERSION:
        failures.append("wrong_schema_version")
    if safe_context:
        if pack.get("month") != safe_context.get("month"):
            failures.append("month_mismatch")
        if pack.get("timeline_id") != safe_context.get("timeline_id"):
            failures.append("timeline_mismatch")
    if pack.get("contains_state_fields") is not False:
        failures.append("contains_state_fields_not_false")
    if pack.get("confidence") not in CONFIDENCE:
        failures.append("confidence_invalid")
    route = pack.get("player_route_inference") or {}
    if not isinstance(route, dict):
        failures.append("route_not_object")
    else:
        if route.get("dominant_route") not in ROUTES:
            failures.append("route_dominant_invalid")
        if route.get("route_shift") not in ROUTE_SHIFTS:
            failures.append("route_shift_invalid")
        if route.get("confidence") not in CONFIDENCE:
            failures.append("route_confidence_invalid")
    _validate_directive_forecasts(pack.get("directive_trajectory_forecasts") or [], failures)
    _validate_agenda(pack.get("agenda_proposals") or [], failures)
    _validate_advice(pack.get("secretariat_advice_set") or [], failures)
    _validate_reactions(pack.get("political_system_reaction_forecasts") or [], failures)
    _validate_impacts(pack.get("directive_impact_hypotheses") or [], failures)
    _validate_mechanisms(pack.get("mechanism_candidate_proposals") or [], failures)
    _validate_scenarios(pack.get("scenario_bundle_proposals") or [], failures)
    _validate_input_dsl(pack.get("input_dsl_proposals") or [], failures)
    return _validation(not failures, failures, pack=pack, safe_context=safe_context, gateway_report=gateway_report)


def _validation(accepted, failures, *, pack=None, safe_context=None, gateway_report=None):
    guard = guard_llm_payload(
        pack or {},
        context="llm_political_reasoning",
        output_type="LLMReasoningPack",
        forbidden_keys=REASONING_FORBIDDEN_FIELDS,
    )
    all_failures = list(failures)
    if not guard.get("accepted"):
        all_failures.append("forbidden_fields_present")
    return {
        "validator": "LLMReasoningPackValidator",
        "version": 1,
        "accepted": bool(accepted and guard.get("accepted")),
        "failures": sorted(set(all_failures)),
        "guard_report": guard,
        "gateway_report": gateway_report,
        "pack_digest": stable_json_digest(pack or {}),
        "context_digest": stable_json_digest(safe_context or {}),
    }


def _validate_directive_forecasts(rows, failures):
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            failures.append("directive_trajectory_forecasts[%d]_not_object" % index)
            continue
        if row.get("target_type") not in {"agenda_item", "document_scheme", "pending_directive", "review_item"}:
            failures.append("directive_trajectory_forecasts[%d]_target_type_invalid" % index)
        if row.get("most_likely_response") not in RESPONSE_TYPES:
            failures.append("directive_trajectory_forecasts[%d]_response_invalid" % index)
        if row.get("confidence") not in CONFIDENCE:
            failures.append("directive_trajectory_forecasts[%d]_confidence_invalid" % index)
        distribution = row.get("predicted_response_distribution") or {}
        if not isinstance(distribution, dict):
            failures.append("directive_trajectory_forecasts[%d]_distribution_not_object" % index)
        else:
            for key, value in distribution.items():
                if key not in RESPONSE_TYPES - {"unclear"}:
                    failures.append("directive_trajectory_forecasts[%d]_distribution_key_invalid:%s" % (index, key))
                if value not in LIKELIHOOD:
                    failures.append("directive_trajectory_forecasts[%d]_distribution_value_invalid:%s" % (index, key))
        for condition in row.get("likely_added_conditions") or []:
            if not isinstance(condition, dict) or condition.get("confidence") not in CONFIDENCE:
                failures.append("directive_trajectory_forecasts[%d]_condition_invalid" % index)


def _validate_agenda(rows, failures):
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            failures.append("agenda_proposals[%d]_not_object" % index)
            continue
        if row.get("agenda_type") not in AGENDA_TYPES:
            failures.append("agenda_proposals[%d]_type_invalid" % index)
        if row.get("confidence") not in CONFIDENCE:
            failures.append("agenda_proposals[%d]_confidence_invalid" % index)
        for option in row.get("available_options") or []:
            if not isinstance(option, dict):
                failures.append("agenda_proposals[%d]_option_not_object" % index)
            elif option.get("likely_player_fit") not in CONFIDENCE or option.get("risk_badge") not in RISK:
                failures.append("agenda_proposals[%d]_option_rating_invalid" % index)


def _validate_advice(rows, failures):
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            failures.append("secretariat_advice_set[%d]_not_object" % index)
            continue
        if row.get("advice_type") not in ADVICE_TYPES:
            failures.append("secretariat_advice_set[%d]_type_invalid" % index)
        if row.get("confidence") not in CONFIDENCE:
            failures.append("secretariat_advice_set[%d]_confidence_invalid" % index)


def _validate_reactions(rows, failures):
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            failures.append("political_system_reaction_forecasts[%d]_not_object" % index)
            continue
        if row.get("target_type") not in TARGET_TYPES:
            failures.append("political_system_reaction_forecasts[%d]_target_type_invalid" % index)
        for key in ("procedural_risk", "execution_risk", "agenda_control_risk"):
            if row.get(key) not in RISK:
                failures.append("political_system_reaction_forecasts[%d]_%s_invalid" % (index, key))
        for reaction in row.get("actor_reactions") or []:
            if not isinstance(reaction, dict):
                failures.append("political_system_reaction_forecasts[%d]_actor_not_object" % index)
                continue
            if reaction.get("actor_group") not in ACTOR_GROUPS:
                failures.append("political_system_reaction_forecasts[%d]_actor_invalid" % index)
            if reaction.get("expected_stance") not in STANCES:
                failures.append("political_system_reaction_forecasts[%d]_stance_invalid" % index)
            if reaction.get("likely_action") not in LIKELY_ACTIONS:
                failures.append("political_system_reaction_forecasts[%d]_action_invalid" % index)
            if reaction.get("risk_level") not in RISK or reaction.get("confidence") not in CONFIDENCE:
                failures.append("political_system_reaction_forecasts[%d]_rating_invalid" % index)


def _validate_impacts(rows, failures):
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            failures.append("directive_impact_hypotheses[%d]_not_object" % index)
            continue
        if row.get("confidence") not in CONFIDENCE:
            failures.append("directive_impact_hypotheses[%d]_confidence_invalid" % index)
        for section in ("short_term", "medium_term", "long_term"):
            block = row.get(section) or {}
            if not isinstance(block, dict):
                failures.append("directive_impact_hypotheses[%d]_%s_not_object" % (index, section))
                continue
            for effect in block.get("likely_effects") or []:
                if not isinstance(effect, dict):
                    failures.append("directive_impact_hypotheses[%d]_%s_effect_not_object" % (index, section))
                    continue
                if effect.get("effect_domain") not in EFFECT_DOMAINS:
                    failures.append("directive_impact_hypotheses[%d]_effect_domain_invalid" % index)
                if effect.get("direction") not in DIRECTIONS:
                    failures.append("directive_impact_hypotheses[%d]_direction_invalid" % index)
                if effect.get("risk_level") not in RISK or effect.get("confidence") not in CONFIDENCE:
                    failures.append("directive_impact_hypotheses[%d]_effect_rating_invalid" % index)


def _validate_mechanisms(rows, failures):
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            failures.append("mechanism_candidate_proposals[%d]_not_object" % index)
            continue
        if row.get("suggested_status") not in {"draft", "safe_draft", "needs_evidence", "exploratory_only"}:
            failures.append("mechanism_candidate_proposals[%d]_status_invalid" % index)
        if row.get("confidence") not in CONFIDENCE:
            failures.append("mechanism_candidate_proposals[%d]_confidence_invalid" % index)


def _validate_scenarios(rows, failures):
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            failures.append("scenario_bundle_proposals[%d]_not_object" % index)
            continue
        if row.get("confidence") not in CONFIDENCE:
            failures.append("scenario_bundle_proposals[%d]_confidence_invalid" % index)
        if not isinstance(row.get("variants") or [], list):
            failures.append("scenario_bundle_proposals[%d]_variants_invalid" % index)


def _validate_input_dsl(rows, failures):
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            failures.append("input_dsl_proposals[%d]_not_object" % index)
            continue
        if row.get("requires_local_adjudication") is not True:
            failures.append("input_dsl_proposals[%d]_missing_local_adjudication" % index)
        for op_index, op in enumerate(row.get("ops") or []):
            if not isinstance(op, dict):
                failures.append("input_dsl_proposals[%d].ops[%d]_not_object" % (index, op_index))
                continue
            op_name = op.get("op")
            if op_name in FORBIDDEN_DSL_OPS:
                failures.append("input_dsl_proposals[%d].ops[%d]_forbidden_op:%s" % (index, op_index, op_name))
            elif op_name not in SAFE_DSL_OPS:
                failures.append("input_dsl_proposals[%d].ops[%d]_unknown_op:%s" % (index, op_index, op_name))


def _dict_rows(value):
    """形状护栏:实时 LLM(如 DeepSeek)可能把本应为「对象列表」的字段返回成字符串、
    None 或字符串/对象混合的列表。所有「咨询性」消费端(boundary 分级、hints 编译、复查项、
    校准、前台叠加)一律只取 dict 行、静默跳过坏行,确保 LLM 形状差异绝不冲垮确定性主管线。
    与 validate_reasoning_pack 中既有的 `if isinstance(row, dict)` 守卫同源同策。"""
    if not isinstance(value, list):
        return []
    return [row for row in value if isinstance(row, dict)]


def _dict_or_empty(value):
    """单对象字段(如 player_route_inference)的形状护栏:非 dict 一律视作空 dict,
    后续 `.get(...)` 安全且语义等价于「该字段缺失」。"""
    return value if isinstance(value, dict) else {}


def classify_reasoning_execution_boundary(pack):
    guard = guard_llm_payload(pack or {}, context="political_reasoning_boundary", output_type="LLMReasoningPack", forbidden_keys=REASONING_FORBIDDEN_FIELDS)
    if not guard.get("accepted"):
        return {"boundary": "ForecastExecutionBoundary", "decision": "reject", "max_level": "P5 forbidden", "levels": [], "guard_report": guard}
    levels = []
    for row in _dict_rows([pack.get("player_route_inference")]):
        levels.append({"level": "P1 attention_routing", "item_type": "player_route_inference", "target_id": row.get("dominant_route")})
    for row in _dict_rows(pack.get("directive_trajectory_forecasts")):
        levels.append({"level": "P1 attention_routing", "item_type": "directive_trajectory_forecast", "target_id": row.get("target_id")})
    for row in _dict_rows(pack.get("agenda_proposals")):
        levels.append({"level": "P2 queue_item", "item_type": "agenda_proposal", "target_id": row.get("agenda_id")})
    for row in _dict_rows(pack.get("secretariat_advice_set")):
        levels.append({"level": "P0 display_only", "item_type": "secretariat_advice", "target_id": row.get("agenda_id")})
    for row in _dict_rows(pack.get("political_system_reaction_forecasts")):
        levels.append({"level": "P1 attention_routing", "item_type": "political_system_reaction_forecast", "target_id": row.get("target_id")})
    for row in _dict_rows(pack.get("directive_impact_hypotheses")):
        levels.append({"level": "P2 queue_item", "item_type": "directive_impact_hypothesis", "target_id": row.get("source_directive_or_option_id")})
    for row in _dict_rows(pack.get("mechanism_candidate_proposals")):
        level = "P4 sandbox_only" if row.get("suggested_status") == "exploratory_only" else "P2 queue_item"
        levels.append({"level": level, "item_type": "mechanism_candidate_proposal", "target_id": row.get("mechanism_candidate_id")})
    for row in _dict_rows(pack.get("scenario_bundle_proposals")):
        levels.append({"level": "P4 sandbox_only", "item_type": "scenario_bundle_proposal", "target_id": row.get("scenario_bundle_id")})
    for row in _dict_rows(pack.get("input_dsl_proposals")):
        levels.append({"level": "P3 input_candidate", "item_type": "input_dsl_proposal", "target_id": row.get("dsl_proposal_id")})
    rank = {"P0 display_only": 0, "P1 attention_routing": 1, "P2 queue_item": 2, "P3 input_candidate": 3, "P4 sandbox_only": 4, "P5 forbidden": 5}
    max_level = max((row.get("level") for row in levels), key=lambda item: rank.get(item, -1), default="P0 display_only")
    return {"boundary": "ForecastExecutionBoundary", "decision": "accept_as_hints", "max_level": max_level, "levels": levels, "guard_report": guard}


class LocalPoliticalAdjudicator:
    def adjudicate(self, pack, safe_context=None):
        validation = validate_reasoning_pack(pack, safe_context=safe_context)
        if not validation.get("accepted"):
            return {
                "decision": "reject",
                "accepted_hints": [],
                "accepted_input_candidates": [],
                "review_queue_items": [],
                "evidence_needs": [],
                "mechanism_gaps": [],
                "sandbox_scenario_requests": [],
                "rejected_parts": validation.get("failures") or [],
                "warnings": [],
                "provenance": {"pack_digest": validation.get("pack_digest"), "context_digest": validation.get("context_digest")},
            }
        hints = compile_reasoning_pack_to_hints(pack)
        review_items = _review_items_from_pack(pack)
        evidence_needs = deepcopy(pack.get("evidence_needs") or [])
        mechanism_gaps = [
            {
                "mechanism_candidate_id": row.get("mechanism_candidate_id"),
                "mechanism_family": row.get("mechanism_family"),
                "suggested_status": row.get("suggested_status"),
                "source": "llm_political_reasoning",
            }
            for row in _dict_rows(pack.get("mechanism_candidate_proposals"))
        ]
        sandbox = [
            {
                "scenario_bundle_id": row.get("scenario_bundle_id"),
                "source_context_id": row.get("source_context_id"),
                "recommended_primary_variant": row.get("recommended_primary_variant"),
                "source": "llm_political_reasoning",
            }
            for row in _dict_rows(pack.get("scenario_bundle_proposals"))
        ]
        input_candidates = [
            {
                "dsl_proposal_id": row.get("dsl_proposal_id"),
                "requires_local_adjudication": True,
                "admission": "candidate_only_not_engine_input",
                "source": "llm_political_reasoning",
            }
            for row in _dict_rows(pack.get("input_dsl_proposals"))
        ]
        return {
            "decision": "accept",
            "accepted_hints": hints,
            "accepted_input_candidates": input_candidates,
            "review_queue_items": review_items,
            "evidence_needs": evidence_needs,
            "mechanism_gaps": mechanism_gaps,
            "sandbox_scenario_requests": sandbox,
            "rejected_parts": [],
            "warnings": [],
            "provenance": {"pack_digest": validation.get("pack_digest"), "context_digest": validation.get("context_digest")},
        }


def compile_reasoning_pack_to_hints(pack):
    forecast_id = "PR-%s" % stable_json_digest(pack)
    hints = []
    route = _dict_or_empty(pack.get("player_route_inference"))
    if route:
        hints.append(_hint(forecast_id, "player_route_inference", route.get("dominant_route"), "medium", "P1 attention_routing", route.get("evidence_summary"), confidence=route.get("confidence")))
    for row in _dict_rows(pack.get("directive_trajectory_forecasts")):
        hints.append(
            _hint(
                forecast_id,
                "directive_trajectory_forecast",
                row.get("target_id"),
                _risk_from_response(row.get("most_likely_response"), row.get("confidence")),
                "P1 attention_routing",
                row.get("secretariat_risk_note") or row.get("player_rationale_prediction"),
                predicted=row.get("most_likely_response"),
                conditions=[condition.get("condition_text") for condition in row.get("likely_added_conditions") or [] if isinstance(condition, dict)],
                confidence=row.get("confidence"),
            )
        )
    for row in _dict_rows(pack.get("agenda_proposals")):
        risk = "medium"
        options = _dict_rows(row.get("available_options"))
        if options:
            risk = options[0].get("risk_badge") or risk
        hints.append(_hint(forecast_id, "agenda_proposal", row.get("agenda_id"), risk, "P2 queue_item", row.get("why_now"), confidence=row.get("confidence")))
    for row in _dict_rows(pack.get("secretariat_advice_set")):
        hints.append(_hint(forecast_id, "secretariat_advice", row.get("agenda_id"), "medium", "P0 display_only", row.get("why_secretariat_recommends_it"), predicted=row.get("advice_type"), confidence=row.get("confidence")))
    for row in _dict_rows(pack.get("political_system_reaction_forecasts")):
        risk = max([row.get("procedural_risk"), row.get("execution_risk"), row.get("agenda_control_risk")], key=_risk_rank)
        actor_summary = []
        for actor in _dict_rows(row.get("actor_reactions")):
            actor_summary.append("%s:%s" % (actor.get("actor_group"), actor.get("expected_stance")))
        hints.append(_hint(forecast_id, "political_reaction_attention", row.get("target_id"), risk, "P1 attention_routing", "；".join(actor_summary[:3]), confidence=row.get("confidence")))
    for row in _dict_rows(pack.get("directive_impact_hypotheses")):
        hints.append(_hint(forecast_id, "directive_impact_hypothesis", row.get("source_directive_or_option_id"), _impact_risk(row), "P2 queue_item", row.get("impact_summary"), confidence=row.get("confidence")))
    for row in _dict_rows(pack.get("mechanism_candidate_proposals")):
        level = "P4 sandbox_only" if row.get("suggested_status") == "exploratory_only" else "P2 queue_item"
        hints.append(_hint(forecast_id, "mechanism_candidate_proposal", row.get("mechanism_candidate_id"), "medium", level, row.get("missing_mechanism_context"), predicted=row.get("suggested_status"), confidence=row.get("confidence")))
    for row in _dict_rows(pack.get("scenario_bundle_proposals")):
        hints.append(_hint(forecast_id, "scenario_bundle_proposal", row.get("scenario_bundle_id"), "medium", "P4 sandbox_only", row.get("why_multiple_scenarios_needed"), predicted=row.get("recommended_primary_variant"), confidence=row.get("confidence")))
    for row in _dict_rows(pack.get("evidence_needs")):
        hints.append(_hint(forecast_id, "evidence_need", row.get("evidence_need_id"), "medium", "P2 queue_item", row.get("why_needed"), confidence=row.get("confidence")))
    for row in _dict_rows(pack.get("input_dsl_proposals")):
        hints.append(_hint(forecast_id, "input_dsl_proposal", row.get("dsl_proposal_id"), "medium", "P3 input_candidate", "仅作为本地裁判候选，不进入 EngineInputQueue。", confidence="medium"))
    return hints


def _hint(forecast_id, hint_type, target_id, risk, level, summary, *, predicted="", conditions=None, confidence="medium"):
    return {
        "hint_id": "PRH-%s-%s" % (forecast_id[-8:], stable_json_digest({"target_id": target_id, "hint_type": hint_type}, length=6)),
        "source_reasoning_id": forecast_id,
        "hint_type": hint_type,
        "target_id": target_id or hint_type,
        "risk_badge": risk if risk in RISK else "medium",
        "predicted_value": predicted or "",
        "likely_added_conditions": list(conditions or [])[:4],
        "recommended_local_checks": ["procedure_check", "fiscal_source", "political_balance", "mechanism_router"],
        "may_affect": ["agenda_ordering", "local_adjudicator_attention", "review_queue", "front_report_risk_badge", "sandbox_branch"],
        "may_not_affect": ["numeric_flows", "indicators", "hard_state", "hidden_backend", "committed_state"],
        "execution_level": level,
        "confidence": confidence if confidence in CONFIDENCE else "low",
        "summary": _clean(summary, 240),
    }


def _risk_from_response(response, confidence):
    if response == "force_through":
        return "high"
    if response in {"return_for_revision", "reject", "defer"}:
        return "medium"
    if confidence == "low":
        return "medium"
    return "low"


def _risk_rank(value):
    return {"low": 1, "medium": 2, "high": 3, "extreme": 4}.get(value, 0)


def _impact_risk(row):
    risk = "low"
    for section in ("short_term", "medium_term", "long_term"):
        for effect in _dict_rows(_dict_or_empty(row.get(section)).get("likely_effects")):
            if _risk_rank(effect.get("risk_level")) > _risk_rank(risk):
                risk = effect.get("risk_level")
    return risk


def _review_items_from_pack(pack):
    items = []
    for row in _dict_rows(pack.get("directive_impact_hypotheses")):
        for burden in _dict_rows(row.get("residual_burdens")):
            items.append(
                {
                    "source": "llm_political_reasoning",
                    "source_id": row.get("impact_hypothesis_id"),
                    "item": burden.get("description") or row.get("impact_summary"),
                    "review_month": burden.get("likely_review_month"),
                    "confidence": burden.get("confidence") or row.get("confidence"),
                }
            )
    for row in _dict_rows(pack.get("input_dsl_proposals")):
        for op in _dict_rows(row.get("ops")):
            if op.get("op") == "create_review_queue_item":
                items.append(
                    {
                        "source": "llm_political_reasoning",
                        "source_id": row.get("dsl_proposal_id"),
                        "item": _dict_or_empty(op.get("payload")).get("topic") or op.get("source_text_or_reasoning"),
                        "review_month": op.get("applicable_month"),
                        "confidence": op.get("confidence"),
                    }
                )
    return items


def calibrate_reasoning_pack(pack, directive=None):
    actual = classify_actual_player_response(directive)
    rows = []
    pack_id = "PR-%s" % stable_json_digest(pack)
    route = _dict_or_empty(pack.get("player_route_inference"))
    route_before = deepcopy(route.get("route_vector") or {})
    route_after = deepcopy(route_before)
    if actual in {"reject", "return_for_revision", "defer", "request_more_evidence"}:
        route_after["controlled_discipline"] = "high"
    for row in _dict_rows(pack.get("directive_trajectory_forecasts")):
        predicted = row.get("most_likely_response") or ""
        if actual == "not_observed":
            result = "not_observed"
        elif predicted == actual:
            result = "hit"
        elif predicted in {"approve", "approve_with_conditions"} and actual in {"approve", "approve_with_conditions"}:
            result = "partial"
        else:
            result = "miss"
        rows.append(
            {
                "forecast_id": row.get("forecast_id") or pack_id,
                "month": pack.get("month"),
                "target_id": row.get("target_id"),
                "forecast_type": "player_response",
                "predicted_value": predicted,
                "actual_observed_value": actual,
                "calibration_result": result,
                "confidence": row.get("confidence") or "low",
                "error_reason": "" if result in {"hit", "partial", "not_observed"} else "player_response_diverged",
                "route_vector_before": route_before,
                "route_vector_after": route_after,
                "used_to_update_future_forecasts": result in {"hit", "partial", "miss"},
            }
        )
    return rows


def influence_ledger_from_pack(pack, adjudication):
    accepted_input_candidates = adjudication.get("accepted_input_candidates") or []
    review_items = adjudication.get("review_queue_items") or []
    sandbox_requests = adjudication.get("sandbox_scenario_requests") or []
    rejected_parts = adjudication.get("rejected_parts") or []
    return {
        "month": pack.get("month"),
        "timeline_id": pack.get("timeline_id"),
        "llm_reasoning_pack_id": "PR-%s" % stable_json_digest(pack),
        "route_inference_used": bool(pack.get("player_route_inference")),
        "agenda_items_generated_by_llm": len(pack.get("agenda_proposals") or []),
        "agenda_items_accepted_after_local_adjudication": len(pack.get("agenda_proposals") or []),
        "directive_forecasts_count": len(pack.get("directive_trajectory_forecasts") or []),
        "political_reaction_hints_count": len(pack.get("political_system_reaction_forecasts") or []),
        "impact_hypotheses_count": len(pack.get("directive_impact_hypotheses") or []),
        "mechanism_candidates_count": len(pack.get("mechanism_candidate_proposals") or []),
        "scenario_bundles_count": len(pack.get("scenario_bundle_proposals") or []),
        "evidence_needs_count": len(pack.get("evidence_needs") or []),
        "input_dsl_proposals_count": len(pack.get("input_dsl_proposals") or []),
        "input_dsl_accepted_count": len(accepted_input_candidates),
        "rejected_for_forbidden_fields_count": len([row for row in rejected_parts if "forbidden" in str(row)]),
        "converted_to_engine_inputs": [],
        "converted_to_review_queue": [row.get("source_id") or row.get("item") for row in review_items],
        "converted_to_sandbox_branches": [row.get("scenario_bundle_id") for row in sandbox_requests],
        "used_only_for_narrative_count": 0,
        "structural_state_written_by_llm": False,
    }


def reasoning_overlay_from_pack(pack, adjudication):
    hints = adjudication.get("accepted_hints") or []
    by_type = {}
    for hint in hints:
        by_type.setdefault(hint.get("hint_type"), []).append(hint)
    forecasts = _dict_rows(pack.get("directive_trajectory_forecasts"))
    agendas = _dict_rows(pack.get("agenda_proposals"))
    impacts = _dict_rows(pack.get("directive_impact_hypotheses"))
    route = _dict_or_empty(pack.get("player_route_inference"))
    reactions = _dict_rows(pack.get("political_system_reaction_forecasts"))
    review_items = adjudication.get("review_queue_items") or []
    return {
        "column_d_directive_estimate": [
            {
                "target_id": row.get("target_id"),
                "text": "拟批示走向：%s；程序门槛：%s；主要阻力：%s。" % (
                    _public_response(row.get("most_likely_response")),
                    _public_confidence(row.get("confidence")),
                    _clean(row.get("secretariat_risk_note") or "需本地复核", 80),
                ),
                "risk_badge": _risk_from_response(row.get("most_likely_response"), row.get("confidence")),
            }
            for row in forecasts[:3]
        ],
        "column_e_file_estimate": [
            {
                "agenda_id": row.get("agenda_id"),
                "text": "%s：可执行性%s，书记处建议为%s，长期残余需复查。" % (
                    _clean(row.get("title") or "下月事项", 80),
                    _public_confidence(row.get("confidence")),
                    _public_advice_quality(_dict_or_empty(row.get("secretariat_recommendation")).get("recommendation_quality")),
                ),
                "risk_badge": _agenda_risk(row),
            }
            for row in agendas[:2]
        ],
        "column_f_route_deviation_warning": [
            {
                "text": "党代会路线偏离预警：%s；当前路线：%s；仅进入风险提示和下月复查入口。" % (
                    _public_route_shift(route.get("route_shift")),
                    _public_route(route.get("dominant_route")),
                ),
                "risk_badge": "medium" if route.get("route_shift") not in {"stable", "unclear"} else "low",
            }
        ],
        "column_g_cross_mechanism_summary": [
            {
                "text": "%s：%s，需%s。" % (
                    _clean(row.get("source_directive_or_option_id") or "本月批示", 50),
                    _clean(row.get("impact_summary") or "存在跨机制影响", 110),
                    "、".join((row.get("required_local_checks") or ["本地机制复核"])[:3]),
                ),
                "risk_badge": _impact_risk(row),
            }
            for row in impacts[:3]
        ],
        "column_h_same_domain_consistency_warning": [
            {
                "text": "同领域批示一致性：本月按路线识别进入校准；若三个月内反复摇摆，将提高复查优先级。",
                "risk_badge": "medium" if route.get("confidence") == "low" else "low",
            }
        ],
        "column_i_immediate_decisions": [
            {
                "text": _clean(item.get("item") or "需复查事项", 100),
                "risk_badge": "medium",
                "review_month": item.get("review_month"),
            }
            for item in review_items[:10]
        ],
        "political_reaction_summary": [
            {
                "target_id": row.get("target_id"),
                "text": _reaction_summary(row),
                "risk_badge": max([row.get("procedural_risk"), row.get("execution_risk"), row.get("agenda_control_risk")], key=_risk_rank),
            }
            for row in reactions[:3]
        ],
    }


def _agenda_risk(row):
    risk = "medium"
    for option in _dict_rows(row.get("available_options")):
        if _risk_rank(option.get("risk_badge")) > _risk_rank(risk):
            risk = option.get("risk_badge")
    return risk


def _reaction_summary(row):
    reactions = _dict_rows(row.get("actor_reactions"))
    if not reactions:
        return "政治系统反应待核。"
    first = reactions[0]
    return "%s预计%s，主要动作：%s。" % (_public_actor(first.get("actor_group")), _public_stance(first.get("expected_stance")), _public_action(first.get("likely_action")))


def _public_response(value):
    return {
        "approve": "可能批准",
        "approve_with_conditions": "可能附条件批准",
        "return_for_revision": "可能退回修改",
        "reject": "可能否决",
        "force_through": "可能强推",
        "defer": "可能缓议",
        "delegate": "可能交办",
        "request_more_evidence": "可能要求补证",
        "unclear": "暂不明朗",
    }.get(value, "暂不明朗")


def _public_confidence(value):
    return {"low": "偏低", "medium": "中等", "high": "较高"}.get(value, "中等")


def _public_route(value):
    return {
        "technical_economic_reform": "技术经济改革",
        "controlled_discipline": "受控整顿",
        "publicity_reform": "公开化改革",
        "strong_union_preservation": "联盟保持",
        "republic_compromise": "共和国妥协",
        "fiscal_conservatism": "财政保守",
        "security_stabilization": "安全稳定",
        "mixed": "混合路线",
        "unclear": "不明朗",
    }.get(value, "不明朗")


def _public_route_shift(value):
    return {
        "stable": "轻微",
        "shifting_toward_reform": "向改革倾斜",
        "shifting_toward_discipline": "向纪律整顿倾斜",
        "shifting_toward_security": "向安全稳定倾斜",
        "shifting_toward_fiscal_conservatism": "向财政保守倾斜",
        "shifting_toward_republic_compromise": "向共和国妥协倾斜",
        "unclear": "待观察",
    }.get(value, "待观察")


def _public_advice_quality(value):
    return {
        "sound": "较稳妥",
        "partial": "片面可用",
        "short_termist": "短期有效但有后患",
        "risky": "风险较高",
        "biased": "带有部门偏向",
        "unclear": "尚不明朗",
    }.get(value, "片面可用")


def _public_actor(value):
    return {
        "secretariat": "书记处",
        "council_of_ministers": "部长会议",
        "politburo_full_members": "政治局正式委员",
        "ministry_network": "部委系统",
        "army_general_staff": "军队系统",
        "republic_first_secretaries": "共和国第一书记",
        "trade_unions": "工会系统",
        "intelligentsia": "知识界",
    }.get(value, "有关系统")


def _public_stance(value):
    return {
        "support": "支持",
        "conditional_support": "有条件支持",
        "resist": "抵制",
        "delay": "拖延",
        "split": "分化",
        "seek_revision": "要求修改",
        "exploit_as_platform": "借题发挥",
        "unknown": "立场不明",
    }.get(value, "立场不明")


def _public_action(value):
    return {
        "vote_support": "支持表决",
        "vote_against": "反对表决",
        "abstain": "弃权",
        "request_revision": "要求修订",
        "delay_execution": "拖延执行",
        "narrow_scope": "压缩范围",
        "demand_fiscal_source": "要求财政来源",
        "raise_legal_objection": "提出程序异议",
        "mobilize_public_argument": "组织公开论证",
        "seek_republic_compensation": "要求共和国补偿",
        "other": "其他动作",
    }.get(value, "待观察")


def apply_llm_political_reasoning_layer(candidate, directive=None, previous_state=None, *, use_llm=False, reasoning_pack=None):
    if not isinstance(candidate, dict):
        return candidate
    result = deepcopy(candidate)
    safe_context = build_safe_local_context(result, directive=directive, previous_state=previous_state)
    source = "template_fallback"
    failure = None
    pack = None
    if isinstance(reasoning_pack, dict):
        pack = deepcopy(reasoning_pack)
        source = "provided_response"
    elif use_llm:
        try:
            pack = call_political_reasoning_llm(safe_context, retries=1)
            source = "llm"
        except Exception as exc:
            failure = exc
    if pack is None:
        pack = local_reasoning_fallback(result, directive=directive, safe_context=safe_context)
        source = "template_fallback"
    validation = validate_reasoning_pack(pack, safe_context=safe_context)
    if not validation.get("accepted") and reasoning_pack is None and source == "llm":
        pack = local_reasoning_fallback(result, directive=directive, safe_context=safe_context)
        source = "template_fallback_after_invalid_llm"
        validation = validate_reasoning_pack(pack, safe_context=safe_context)
    boundary = classify_reasoning_execution_boundary(pack if isinstance(pack, dict) else {})
    adjudication = LocalPoliticalAdjudicator().adjudicate(pack if isinstance(pack, dict) else {}, safe_context=safe_context)
    hidden = result.setdefault("hidden_backend", {})
    hidden["llm_political_reasoning"] = {
        "layer": "LLMPoliticalReasoningLayer",
        "source": source,
        "prompt_version": POLITICAL_REASONING_PROMPT_VERSION,
        "schema_version": POLITICAL_REASONING_SCHEMA_VERSION,
        "context_digest": safe_context.get("context_digest"),
        "pack_digest": validation.get("pack_digest"),
        "validation_result": validation,
        "execution_boundary": boundary,
        "local_adjudication": {
            "decision": adjudication.get("decision"),
            "accepted_hint_count": len(adjudication.get("accepted_hints") or []),
            "review_queue_item_count": len(adjudication.get("review_queue_items") or []),
            "evidence_need_count": len(adjudication.get("evidence_needs") or []),
            "mechanism_gap_count": len(adjudication.get("mechanism_gaps") or []),
            "sandbox_request_count": len(adjudication.get("sandbox_scenario_requests") or []),
            "accepted_input_candidate_count": len(adjudication.get("accepted_input_candidates") or []),
        },
        "weights": llm_reasoning_weight_config(),
        "failure": str(failure)[:500] if failure else "",
        "generated_at": _utc_now(),
        "state_write_policy": "LLM reasoning may shape hints, agenda, review, evidence, mechanism, and sandbox candidates; local engine alone writes accepted state.",
    }
    if validation.get("accepted") and adjudication.get("decision") == "accept":
        hidden["political_reasoning_hints"] = adjudication.get("accepted_hints") or []
        hidden.setdefault("forecast_hints", []).extend(adjudication.get("accepted_hints") or [])
        hidden["political_reasoning_review_queue_candidates"] = adjudication.get("review_queue_items") or []
        hidden["political_reasoning_evidence_needs"] = adjudication.get("evidence_needs") or []
        hidden["political_reasoning_mechanism_gaps"] = adjudication.get("mechanism_gaps") or []
        hidden["political_reasoning_sandbox_requests"] = adjudication.get("sandbox_scenario_requests") or []
        hidden["political_reasoning_input_candidates"] = adjudication.get("accepted_input_candidates") or []
        hidden["llm_influence_ledger"] = influence_ledger_from_pack(pack, adjudication)
        if feature_flag_enabled("LLM_FORECAST_CALIBRATION_ENABLED"):
            hidden.setdefault("forecast_calibration_ledger", []).extend(calibrate_reasoning_pack(pack, directive=directive))
        attention = [
            {
                "source": "llm_political_reasoning",
                "target_id": hint.get("target_id"),
                "risk_badge": hint.get("risk_badge"),
                "hint_type": hint.get("hint_type"),
            }
            for hint in adjudication.get("accepted_hints") or []
            if hint.get("execution_level") in {"P1 attention_routing", "P2 queue_item", "P3 input_candidate"}
        ]
        if attention:
            hidden.setdefault("local_adjudicator_attention", []).extend(attention[:8])
        result.setdefault("monthly_report_candidate", {})["llm_political_reasoning_overlay"] = reasoning_overlay_from_pack(pack, adjudication)
    else:
        hidden["political_reasoning_hints"] = []
        hidden.setdefault("advisory_notes", []).append(
            {
                "code": "POLITICAL-REASONING-REJECTED",
                "severity": "soft",
                "message": "LLMPoliticalReasoningLayer output was rejected; no hints entered local queues.",
                "validation_failures": validation.get("failures") or [],
            }
        )
    if failure is not None:
        hidden.setdefault("advisory_notes", []).append(
            {
                "code": "POLITICAL-REASONING-FALLBACK",
                "severity": "soft",
                "message": "LLMPoliticalReasoningLayer failed; deterministic political reasoning fallback was used.",
                "safe_error": str(failure)[:500],
            }
        )
    return result


class SafeLocalContextBuilder:
    build = staticmethod(build_safe_local_context)


class LLMReasoningPackValidator:
    validate = staticmethod(validate_reasoning_pack)


class ForecastExecutionBoundary:
    classify = staticmethod(classify_reasoning_execution_boundary)


class ForecastToHintCompiler:
    compile = staticmethod(compile_reasoning_pack_to_hints)


class ForecastCalibrationLedger:
    calibrate = staticmethod(calibrate_reasoning_pack)


class LLMInfluenceLedger:
    build = staticmethod(influence_ledger_from_pack)


class LLMPoliticalReasoningLayer:
    apply = staticmethod(apply_llm_political_reasoning_layer)
