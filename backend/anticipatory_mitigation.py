import json
from copy import deepcopy

try:
    from .config import feature_flag_enabled
except ImportError:
    from config import feature_flag_enabled


RUST_EVENT_IDS = {"rust_red_square_1987_05", "USSR-CHRONO-0344"}
RUST_EVENT_TERMS = ("鲁斯特", "红场", "防空", "Rust", "rust", "air_defense")
AIR_DEFENSE_DIRECTIVE_TERMS = ("防空", "西北", "演习", "战备", "警戒")
AIR_DEFENSE_TARGET_UNITS = {"moscow_md", "leningrad_md", "baltic_md"}
BASELINE_AIR_DEFENSE_READINESS = 72.0
RUST_MITIGATION_FLOOR = 0.4
READINESS_EFFECT_BOUND_MAX = 3


def _safe_float(value, default=0.0):
    try:
        return float(value)
    except Exception:
        return default


def _compact_number(value):
    value = round(float(value), 3)
    if value.is_integer():
        return int(value)
    return value


def _directive_text(directive):
    if isinstance(directive, str):
        return directive
    if isinstance(directive, dict):
        return json.dumps(directive, ensure_ascii=False, sort_keys=True)
    return ""


def is_rust_red_square_event(event):
    if not isinstance(event, dict):
        return False
    event_id = str(event.get("event_id") or "")
    if event_id in RUST_EVENT_IDS:
        return True
    text = json.dumps(
        {
            "title": event.get("title"),
            "event_type": event.get("event_type"),
            "required_terms": event.get("required_terms"),
            "required_runtime_checks": event.get("required_runtime_checks"),
            "keywords": event.get("event_keywords"),
            "process_summary": event.get("process_summary"),
        },
        ensure_ascii=False,
        sort_keys=True,
    )
    return "鲁斯特" in text and ("红场" in text or "防空" in text or "air_defense" in text)


def _military_state_from_prior(prior_state):
    if not isinstance(prior_state, dict):
        return {}
    return deepcopy(prior_state.get("military") or {})


def _regional_air_defense_readiness(prior_state):
    military = _military_state_from_prior(prior_state)
    rows = military.get("military_readiness_full_table") or []
    selected = [
        row
        for row in rows
        if isinstance(row, dict) and str(row.get("unit_id") or "") in AIR_DEFENSE_TARGET_UNITS
    ]
    if not selected:
        return None
    weight_sum = sum(_safe_float(row.get("normalized_weight")) for row in selected)
    if weight_sum <= 0:
        return None
    weighted_sum = sum(
        _safe_float(row.get("readiness_score")) * _safe_float(row.get("normalized_weight"))
        for row in selected
    )
    return max(0.0, min(100.0, weighted_sum / weight_sum))


def rust_air_defense_mitigation_factor(prior_state):
    readiness = _regional_air_defense_readiness(prior_state)
    if readiness is None:
        return 1.0
    improvement = max(0.0, readiness - BASELINE_AIR_DEFENSE_READINESS)
    improvement_ratio = min(1.0, improvement / max(1.0, 100.0 - BASELINE_AIR_DEFENSE_READINESS))
    factor = 1.0 - improvement_ratio * (1.0 - RUST_MITIGATION_FLOOR)
    return round(max(RUST_MITIGATION_FLOOR, min(1.0, factor)), 3)


def apply_rust_event_mitigation(event, modifiers, prior_state):
    if not feature_flag_enabled("ANTICIPATORY_MITIGATION_ENABLED"):
        return modifiers, None
    if not is_rust_red_square_event(event):
        return modifiers, None
    if not isinstance(modifiers, dict) or not modifiers:
        return modifiers, None
    factor = rust_air_defense_mitigation_factor(prior_state)
    scaled = {}
    for field, delta in modifiers.items():
        value = _safe_float(delta)
        if value == 0:
            continue
        scaled[field] = _compact_number(value * factor)
    mitigation = {
        "pressure_source_axiom": "external_occurrence_readonly_internal_intensity_mitigated",
        "event_occurrence": "readonly_external_fact",
        "mitigation_scope": "consequence_intensity_only",
        "mitigation_factor": factor,
        "mitigation_floor": RUST_MITIGATION_FLOOR,
        "basis": "prior_committed_air_defense_readiness",
        "source": "ANTICIPATORY_MITIGATION_ENABLED",
    }
    return scaled, mitigation


def apply_anticipatory_air_defense_preparedness(candidate, directive, month=None):
    if not feature_flag_enabled("ANTICIPATORY_MITIGATION_ENABLED"):
        return candidate
    if not isinstance(candidate, dict):
        return candidate
    text = _directive_text(directive)
    if not text or not any(term in text for term in AIR_DEFENSE_DIRECTIVE_TERMS):
        return candidate
    state_delta = candidate.setdefault("state_delta", {})
    hard_state = candidate.setdefault("hard_state_candidate", {})
    military = deepcopy(hard_state.get("military") or state_delta.get("military") or {})
    rows = deepcopy(military.get("military_readiness_full_table") or [])
    if not rows:
        return candidate
    touched = []
    for row in rows:
        if not isinstance(row, dict) or str(row.get("unit_id") or "") not in AIR_DEFENSE_TARGET_UNITS:
            continue
        old_score = int(round(_safe_float(row.get("readiness_score"))))
        new_score = max(0, min(100, old_score + READINESS_EFFECT_BOUND_MAX))
        if new_score == old_score:
            continue
        row["readiness_score"] = new_score
        row["weighted_contribution"] = _compact_number(new_score * _safe_float(row.get("normalized_weight")) / 100.0)
        row["public_summary"] = "%s按防空与战备口径完成前置演练登记。" % (row.get("name") or row.get("unit_id") or "相关军区")
        touched.append({"unit_id": row.get("unit_id"), "old": old_score, "new": new_score})
    if not touched:
        return candidate
    military["military_readiness_full_table"] = rows
    military["district_rows"] = deepcopy(rows)
    contribution_sum = sum(_safe_float(row.get("weighted_contribution")) for row in rows if isinstance(row, dict))
    modifiers = military.get("modifiers") or {}
    aggregate = round(
        contribution_sum
        + int(modifiers.get("command_authority_modifier", 0))
        + int(modifiers.get("legal_authorization_modifier", 0))
        + int(modifiers.get("fatigue_modifier", 0))
    )
    aggregate = max(0, min(100, aggregate))
    military["aggregate_readiness_score"] = aggregate
    military["linked_union_indicator_value"] = aggregate
    military["summary"] = "军队战备和服从度按防空前置演练、军区、授权和疲劳口径完成基准核查。"
    military["public_summary"] = "军队系统本月完成防空与战备演练登记，后续仅影响外生冲击的后果烈度。"
    for target in (state_delta, hard_state):
        target["military"] = deepcopy(military)
        indicators = deepcopy(target.get("union_indicators") or {})
        if indicators:
            indicators["军队服从"] = aggregate
            target["union_indicators"] = indicators
    hidden = candidate.setdefault("hidden_backend", {})
    hidden["anticipatory_mitigation_state"] = {
        "month_id": candidate.get("month_id") or (month or {}).get("month_id"),
        "policy": "consequence_intensity_mitigation_only",
        "readiness_effect_bound_max": READINESS_EFFECT_BOUND_MAX,
        "touched_units": touched,
    }
    hidden.setdefault("advisory_notes", []).append(
        {
            "code": "ANTICIPATORY-MITIGATION-PREPAREDNESS",
            "severity": "advisory",
            "message": "前置防空/战备行动已记录为外生冲击后果烈度缓解条件；不改变历史事件发生。",
        }
    )
    return candidate
