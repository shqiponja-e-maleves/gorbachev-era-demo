import re
from copy import deepcopy

try:
    from .numeric_flow_guard import numeric_flows_as_list
except ImportError:
    from numeric_flow_guard import numeric_flows_as_list


AUTHORITY_PHASE_ORDER = ["P0", "P1", "P2", "P3", "P4", "P5"]
AUTHORITY_PHASE_LABELS = {
    "P0": "党领导国家体制维持",
    "P1": "党政分开启动",
    "P2": "第六条垄断取消",
    "P3": "苏联总统制建立",
    "P4": "总统委员会或国务委员会承接",
    "P5": "苏共停止活动或被封禁",
}

CONSTITUTIONAL_KEYWORDS = (
    "第六条",
    "党政分开",
    "党政分离",
    "削弱苏共",
    "苏共领导",
    "取消一党",
    "多党制",
    "总统制",
    "苏联总统",
    "总统委员会",
    "国务委员会",
    "封禁苏共",
    "取缔苏共",
    "停止苏共活动",
    "党产",
    "政治局改为咨询",
    "取代政治局",
)

CONSTITUTIONAL_CONTEXT_TERMS = (
    "修宪",
    "宪法改革",
    "宪制",
    "权力转移",
    "国家权力",
    "党转移到国家",
    "党的权力转移",
    "削弱党的领导",
    "削弱苏共",
)

KNOWN_AUTHORITY_ROUTE_ORGANS = (
    "苏共中央政治局",
    "苏共中央书记处",
    "苏共中央委员会",
    "苏联人民代表大会",
    "苏联最高苏维埃主席团",
    "苏联最高苏维埃",
    "苏联总统办公厅",
    "总统办公厅",
    "苏联总统委员会",
    "总统委员会",
    "苏联国务委员会",
    "国务委员会",
    "共和国领导人联席机制",
    "苏联总统",
    "苏联部长会议主席团",
    "苏联部长会议",
    "苏联宪法监督委员会",
    "宪法监督委员会",
    "苏联中央选举委员会",
    "中央选举委员会",
)

ROUTE_ORGAN_NORMALIZATION = {
    "总统办公厅": "苏联总统办公厅",
    "总统委员会": "苏联总统委员会",
    "国务委员会": "苏联国务委员会",
    "宪法监督委员会": "苏联宪法监督委员会",
    "中央选举委员会": "苏联中央选举委员会",
}

COMPOSITION_DIRECTIVE_TERMS = (
    "组成人员",
    "成员名单",
    "委员名单",
    "主席团名单",
    "席位",
    "由",
    "组成",
    "主席",
    "副主席",
    "委员",
    "秘书长",
    "主任",
)

TRANSITION_SEQUENCE = {
    "T1_PARTY_STATE_SEPARATION": {
        "target_phase": "P1",
        "source_phase": "P0",
        "title": "启动党政分开和扩大苏维埃国家机关职权",
        "binding_vote_organ": "politburo",
        "keywords": ("党政分开", "党政分离", "扩大最高苏维埃", "人民代表大会", "最高苏维埃职权", "国家机关职权"),
    },
    "T2_REPEAL_ARTICLE_SIX": {
        "target_phase": "P2",
        "source_phase": "P1",
        "title": "取消苏共宪法第六条领导垄断",
        "binding_vote_organ": "congress",
        "keywords": ("第六条", "取消一党", "取消苏共领导", "废除苏共领导", "多党制", "削弱苏共领导"),
    },
    "T3_ESTABLISH_PRESIDENCY": {
        "target_phase": "P3",
        "source_phase": "P2",
        "title": "设立苏联总统制并转移国家签署权",
        "binding_vote_organ": "supreme_soviet",
        "keywords": ("总统制", "苏联总统", "设立总统", "总统职位", "总统权力"),
    },
    "T4_STATE_COUNCIL": {
        "target_phase": "P4",
        "source_phase": "P3",
        "title": "以总统委员会或国务委员会承接政治局国家决策功能",
        "binding_vote_organ": "presidential_state_council",
        "keywords": ("总统委员会", "国务委员会", "取代政治局", "政治局改为咨询", "凌驾政治局"),
    },
    "T5_BAN_CPSU": {
        "target_phase": "P5",
        "source_phase": "P3",
        "title": "停止苏共活动或封禁苏共",
        "binding_vote_organ": "presidential_decree_supreme_soviet",
        "keywords": ("封禁苏共", "取缔苏共", "停止苏共活动", "苏共停止活动", "没收党产", "党产"),
    },
}


def clamp(value, low=0, high=100):
    try:
        number = int(round(float(value)))
    except Exception:
        number = 0
    return max(low, min(high, number))


def indicator(indicators, name, default=50):
    try:
        return int(indicators.get(name, default))
    except Exception:
        return default


def directive_text(directive):
    if not isinstance(directive, dict):
        return str(directive or "")
    parts = []
    for key in (
        "raw_text",
        "directive_text",
        "special_directive_text",
        "document_title",
        "receiving_agency",
        "assignee_institution",
        "assignee_scope",
        "primary_execution_institution",
    ):
        value = directive.get(key)
        if isinstance(value, str) and value.strip():
            parts.append(value.strip())
    return " ".join(parts)


def is_constitutional_directive(value):
    text = directive_text(value) if isinstance(value, dict) else str(value or "")
    if any(term in text for term in CONSTITUTIONAL_KEYWORDS):
        return True
    institutional = any(term in text for term in ("最高苏维埃", "人民代表大会", "人民代表"))
    contextual = any(term in text for term in CONSTITUTIONAL_CONTEXT_TERMS)
    return institutional and contextual


def default_authority_locus_state():
    return {
        "formula_id": "FORM-AUTHORITY-LOCUS-001",
        "phase": "P0",
        "phase_label": AUTHORITY_PHASE_LABELS["P0"],
        "binding_vote_organ": "politburo",
        "party_monopoly_active": True,
        "presidency_established": False,
        "politburo_status": "active",
        "party_state": "normal",
        "available_transitions": [],
        "transition_history": [],
        "last_execution_status": "",
        "legitimacy_ledger": {
            "party_authority_source": "总书记兼苏共中央政治局和书记处职权",
            "state_authority_source": "未建立苏联总统制",
            "party_authority": 0,
            "state_authority": 0,
            "gap": 0,
            "source_note": "只在玩家制度改革批示获相应机关通过后改变。",
        },
        "institutional_transmission": {
            "party_transmission_coeff": 1.0,
            "state_transmission_coeff": 0.0,
            "execution_vacuum_risk": 0,
        },
        "frontend_visibility": "summary_only",
        "public_summary": "党和国家机关权威结构维持既有口径；如需改革，须由总书记另行提出制度批示并通过相应机关程序。",
    }


def authority_locus_from_state(previous_state, candidate=None):
    candidate = candidate or {}
    for container in (
        (candidate.get("hard_state_candidate") or {}),
        (candidate.get("state_delta") or {}),
        previous_state or {},
    ):
        state = container.get("authority_locus_state") if isinstance(container, dict) else None
        if isinstance(state, dict) and state.get("phase") in AUTHORITY_PHASE_LABELS:
            merged = default_authority_locus_state()
            merged.update(deepcopy(state))
            return merged
    return default_authority_locus_state()


def _existing_phase_rank(phase):
    try:
        return AUTHORITY_PHASE_ORDER.index(phase)
    except ValueError:
        return 0


def _crisis_severity(previous_state, candidate):
    for container in (
        (candidate or {}).get("hard_state_candidate") or {},
        (candidate or {}).get("state_delta") or {},
        previous_state or {},
    ):
        crisis = container.get("nonlinear_crisis_state") if isinstance(container, dict) else {}
        if not isinstance(crisis, dict):
            continue
        active = crisis.get("active_domain_ids") or []
        irreversible = crisis.get("irreversible_domain_ids") or []
        domains = crisis.get("domains") or []
        if irreversible:
            return "irreversible"
        if active:
            return "active"
        for row in domains:
            if row.get("feedback_required") is True:
                return "active"
    return ""


def _transition_gate_passes(transition_id, state, indicators, previous_state=None, candidate=None):
    phase = state.get("phase") or "P0"
    if transition_id == "T1_PARTY_STATE_SEPARATION":
        return phase == "P0" and indicator(indicators, "总书记权威", 55) >= 50 and indicator(indicators, "机关执行率", 50) >= 35
    prior_landed = any(
        row.get("vote_passed") is True and row.get("execution_status") == "executed_and_landed"
        for row in state.get("transition_history") or []
    )
    if transition_id == "T2_REPEAL_ARTICLE_SIX":
        return phase == "P1" and prior_landed and indicator(indicators, "公开性压力", 45) >= 35 and indicator(indicators, "总书记权威", 55) >= 45
    if transition_id == "T3_ESTABLISH_PRESIDENCY":
        return phase == "P2" and prior_landed and indicator(indicators, "总书记权威", 55) >= 40
    if transition_id == "T4_STATE_COUNCIL":
        return phase == "P3" and prior_landed and indicator(indicators, "共和国离心风险", 45) >= 40
    if transition_id == "T5_BAN_CPSU":
        severe = _crisis_severity(previous_state or {}, candidate or {}) in {"active", "irreversible"}
        political_trigger = indicator(indicators, "危机热度", 50) >= 70 or indicator(indicators, "保守派压力", 50) >= 70
        return phase in {"P3", "P4"} and prior_landed and (severe or political_trigger)
    return False


def constitutional_available_transitions(state, indicators, previous_state=None, candidate=None):
    available = []
    for transition_id, spec in TRANSITION_SEQUENCE.items():
        if _transition_gate_passes(transition_id, state, indicators, previous_state, candidate):
            available.append(
                {
                    "transition_id": transition_id,
                    "target_phase": spec["target_phase"],
                    "title": spec["title"],
                    "binding_vote_organ": spec["binding_vote_organ"],
                    "availability_basis": "状态条件满足；仍须玩家批示、表决和承办机关执行，不由月份自动推进。",
                }
            )
    return available


def constitutional_transition_for_directive(directive, state, indicators=None, previous_state=None, candidate=None):
    text = directive_text(directive)
    if not text:
        return None
    current_rank = _existing_phase_rank(state.get("phase") or "P0")
    keyword_hits = []
    for transition_id, spec in TRANSITION_SEQUENCE.items():
        if any(term in text for term in spec["keywords"]):
            keyword_hits.append((transition_id, spec))
    if not keyword_hits and is_constitutional_directive(text):
        next_rank = min(current_rank + 1, len(AUTHORITY_PHASE_ORDER) - 1)
        for transition_id, spec in TRANSITION_SEQUENCE.items():
            if spec["target_phase"] == AUTHORITY_PHASE_ORDER[next_rank]:
                keyword_hits.append((transition_id, spec))
                break
    if not keyword_hits:
        return None
    for transition_id, spec in keyword_hits:
        target_rank = _existing_phase_rank(spec["target_phase"])
        if target_rank >= current_rank:
            return {"transition_id": transition_id, **deepcopy(spec)}
    transition_id, spec = keyword_hits[0]
    return {"transition_id": transition_id, **deepcopy(spec)}


def constitutional_binding_primary_institution(binding_vote_organ):
    return {
        "politburo": "苏共中央政治局",
        "congress": "苏联人民代表大会",
        "supreme_soviet": "苏联最高苏维埃",
        "presidential_state_council": "苏联总统和共和国领导人联席机制",
        "presidential_decree_supreme_soviet": "苏联总统并报苏联最高苏维埃",
    }.get(binding_vote_organ or "", "苏共中央政治局")


def constitutional_primary_execution_institution_for_text(text):
    value = text or ""
    if any(term in value for term in ("封禁苏共", "取缔苏共", "停止苏共活动", "党产", "总统令")):
        return "苏联总统并报苏联最高苏维埃"
    if any(term in value for term in ("总统委员会", "国务委员会", "取代政治局", "政治局改为咨询")):
        return "苏联总统和共和国领导人联席机制"
    if any(term in value for term in ("总统制", "苏联总统", "设立总统", "总统职位")):
        return "苏联最高苏维埃"
    if any(term in value for term in ("第六条", "取消一党", "多党制", "取消苏共领导", "削弱苏共领导")):
        return "苏联人民代表大会"
    return "苏共中央政治局"


def _normalize_route_organ(value):
    text = str(value or "").strip()
    if not text:
        return ""
    return ROUTE_ORGAN_NORMALIZATION.get(text, text)


def _append_route_organ(rows, value):
    value = _normalize_route_organ(value)
    if not value:
        return
    if value in {"苏共中央总书记", "总书记", "有关机关"}:
        return
    if value not in rows:
        rows.append(value)


def _directive_route_organs(directive, transition=None, execution_gate=None):
    text = directive_text(directive)
    organs = []
    for key in ("receiving_agency", "assignee_institution", "primary_execution_institution"):
        if isinstance(directive, dict):
            _append_route_organ(organs, directive.get(key))
    if isinstance(execution_gate, dict):
        _append_route_organ(organs, execution_gate.get("binding_institution"))
        _append_route_organ(organs, execution_gate.get("primary_execution_institution"))
    if isinstance(transition, dict):
        _append_route_organ(organs, constitutional_binding_primary_institution(transition.get("binding_vote_organ")))
    for organ in KNOWN_AUTHORITY_ROUTE_ORGANS:
        if organ in text:
            _append_route_organ(organs, organ)
    return organs


def _first_matching_organ(organs, terms):
    for organ in organs:
        if any(term in organ for term in terms):
            return organ
    return ""


def _route_submission_channel(binding_vote_organ, final_body):
    if binding_vote_organ == "congress" or "人民代表大会" in (final_body or ""):
        return "congress_vote"
    if binding_vote_organ == "supreme_soviet" or ("最高苏维埃" in (final_body or "") and "总统" not in (final_body or "")):
        return "supreme_soviet_vote"
    if binding_vote_organ == "presidential_state_council" or any(term in (final_body or "") for term in ("国务委员会", "总统委员会", "共和国领导人联席机制")):
        return "state_council_coordination"
    if binding_vote_organ == "presidential_decree_supreme_soviet" or "总统并报" in (final_body or ""):
        return "presidential_decree_supreme_soviet"
    return "politburo_vote"


def binding_vote_organ_from_submission_channel(channel):
    return {
        "politburo_vote": "politburo",
        "congress_vote": "congress",
        "supreme_soviet_vote": "supreme_soviet",
        "state_council_coordination": "presidential_state_council",
        "presidential_decree_supreme_soviet": "presidential_decree_supreme_soviet",
    }.get(channel or "", "")


def constitutional_directive_route_from_landed_directive(directive, transition, execution_gate):
    binding_vote_organ = (transition or {}).get("binding_vote_organ") or "politburo"
    binding_institution = (execution_gate or {}).get("binding_institution") or constitutional_binding_primary_institution(binding_vote_organ)
    primary = (
        (directive or {}).get("primary_execution_institution")
        or (execution_gate or {}).get("primary_execution_institution")
        or constitutional_primary_execution_institution_for_text(directive_text(directive))
    )
    receiving = (directive or {}).get("receiving_agency") or ""
    organs = _directive_route_organs(directive, transition, execution_gate)
    state_body = _first_matching_organ(
        organs,
        (
            "人民代表大会",
            "最高苏维埃",
            "总统办公厅",
            "总统委员会",
            "国务委员会",
            "共和国领导人联席机制",
            "宪法监督委员会",
            "中央选举委员会",
            "苏联总统",
        ),
    )
    if binding_vote_organ == "politburo":
        final_body = state_body or receiving or binding_institution
    elif binding_vote_organ == "presidential_state_council":
        final_body = _first_matching_organ(organs, ("国务委员会", "总统委员会", "共和国领导人联席机制")) or state_body or binding_institution
    elif binding_vote_organ == "presidential_decree_supreme_soviet":
        final_body = _first_matching_organ(organs, ("最高苏维埃", "苏联总统")) or binding_institution
    else:
        final_body = state_body or receiving or binding_institution
    if receiving and not any(term in receiving for term in ("书记处", "政治局", "总书记")):
        final_body = receiving
    final_body = _normalize_route_organ(final_body or binding_institution)

    preclearance_organs = []
    if any("书记处" in organ for organ in organs) or binding_vote_organ == "politburo":
        _append_route_organ(preclearance_organs, "苏共中央书记处")
    for organ in (state_body, primary, final_body):
        if organ and "政治局" not in organ and "总书记" not in organ:
            _append_route_organ(preclearance_organs, organ)
    if not preclearance_organs:
        _append_route_organ(preclearance_organs, binding_institution)

    special_body = final_body
    if "政治局" in special_body:
        special_body = "苏共中央书记处"
    operation_mode = "decree" if binding_vote_organ == "presidential_decree_supreme_soviet" else ("coordination" if binding_vote_organ == "presidential_state_council" else "vote")
    submission_channel = _route_submission_channel(binding_vote_organ, final_body)
    return {
        "source": "landed_player_directive",
        "transition_id": (transition or {}).get("transition_id"),
        "target_phase": (transition or {}).get("target_phase"),
        "binding_vote_organ": binding_vote_organ,
        "binding_institution": binding_institution,
        "final_submission_body": final_body,
        "preclearance_organs": preclearance_organs,
        "special_registry_body": special_body,
        "primary_execution_institution": _normalize_route_organ(primary),
        "submission_channel": submission_channel,
        "special_submission_channel": "special_%s" % submission_channel,
        "operation_mode": operation_mode,
        "directive_receiving_agency": receiving,
        "explicit_institutions": organs,
    }


def _latest_landed_document_route(state):
    route = state.get("current_document_route")
    if isinstance(route, dict) and route:
        return deepcopy(route)
    for row in reversed(state.get("transition_history") or []):
        if not isinstance(row, dict):
            continue
        if row.get("vote_passed") is True and row.get("execution_status") == "executed_and_landed":
            route = row.get("effective_document_route")
            if isinstance(route, dict) and route:
                return deepcopy(route)
    return {}






def _record_display_name(record):
    return record.get("name") or record.get("canonical_name") or record.get("display_name") or record.get("person_id") or "未定人员"


def _record_primary_post(record):
    for role in record.get("active_roles") or []:
        post = role.get("post")
        if post:
            return post
    return record.get("post") or record.get("group_label") or record.get("institution") or ""


def _directive_explicit_member_names(directive, records):
    text = directive_text(directive)
    names = []
    for record in records or []:
        name = _record_display_name(record)
        if name and name in text and name not in names:
            names.append(name)
    return names


def _authority_vote_record_from_person(record, base_score, politburo_modifier):
    posture = _posture_for_record(record)
    grievance, execution = _pressure_for_record(record)
    driver_breakdown = {
        "institutional_base_score": round(base_score - 50, 2),
        "personal_policy_posture": round(posture.get("policy_support", 0) * 2.2, 2),
        "agency_execution_status": round(execution * 0.9, 2),
        "grievance_status": round(-grievance * 0.8, 2),
        "politburo_consultative_institution": round(politburo_modifier, 2),
    }
    score = base_score + sum(driver_breakdown[key] for key in (
        "personal_policy_posture",
        "agency_execution_status",
        "grievance_status",
        "politburo_consultative_institution",
    ))
    if score >= 58:
        vote = "yes"
    elif score <= 43:
        vote = "no"
    else:
        vote = "abstain"
    return {
        "person_id": record.get("person_id") or "",
        "name": _record_display_name(record),
        "post": _record_primary_post(record),
        "membership_status": "formal",
        "vote": vote,
        "vote_score": round(score, 1),
        "counted_in_formal_total": True,
        "faction": posture.get("faction"),
        "posture": posture.get("faction"),
        "politburo_consultative_modifier": round(politburo_modifier, 2),
        "hard_vote_driver_breakdown": driver_breakdown,
        "hard_vote_inputs": {
            "base_binding_score": base_score,
            "policy_support": posture.get("policy_support", 0),
            "faction": posture.get("faction"),
            "grievance_delta": grievance,
            "agency_execution_delta": execution,
            "politburo_consultative_modifier": round(politburo_modifier, 2),
        },
        "calculation_basis": {
            "derived_from": "politburo_member_balance_pattern",
            "membership_rule": "玩家批示中明确的本机关正式组成人员逐人计票",
            "hard_vote_driver_breakdown": driver_breakdown,
        },
    }


def _politburo_consultative_modifier(candidate):
    vote = (candidate or {}).get("politburo_vote_snapshot") or {}
    totals = vote.get("formal_vote_totals") or {}
    total = int(totals.get("total") or vote.get("formal_member_count") or 0)
    if total <= 0:
        return 0.0, "政治局未形成可计量咨询意见。"
    margin = int(totals.get("yes") or 0) - int(totals.get("no") or 0) - int(totals.get("abstain") or 0) * 0.35
    modifier = max(-8.0, min(8.0, margin / max(1.0, total) * 8.0))
    if abs(modifier) < 2:
        level = "轻微"
    elif abs(modifier) < 5:
        level = "中等"
    else:
        level = "较强"
    direction = "正向" if modifier >= 0 else "负向"
    return modifier, "政治局作为机构形成%s%s咨询影响，进入新机关成员投票分。" % (level, direction)


def _legislative_consultative_modifier(candidate, directive):
    rows, _registry = _registry_records(candidate)
    legislative_rows = [
        row
        for row in rows
        if any(term in _record_terms_text(row) for term in ("最高苏维埃", "主席团", "人民代表", "法制"))
    ]
    if not legislative_rows:
        legislative_rows = _known_organ_composition_rows(candidate, "苏联最高苏维埃", "T5_BAN_CPSU", directive)
    legislative_rows = legislative_rows[:18]
    if not legislative_rows:
        return {
            "modifier": 0.0,
            "note": "立法机关未形成可计量咨询建议。",
            "member_count": 0,
            "advice": "neutral",
            "members": [],
        }
    average_posture = _average(_posture_for_record(row).get("policy_support", 0) for row in legislative_rows)
    average_grievance = _average(_pressure_for_record(row)[0] for row in legislative_rows)
    average_execution = _average(_pressure_for_record(row)[1] for row in legislative_rows)
    modifier = max(-7.0, min(7.0, average_posture * 1.45 + average_execution * 0.72 - average_grievance * 0.62))
    if abs(modifier) < 1.5:
        level = "轻微"
        advice = "neutral"
    elif abs(modifier) < 4.0:
        level = "中等"
        advice = "positive" if modifier > 0 else "negative"
    else:
        level = "较强"
        advice = "positive" if modifier > 0 else "negative"
    direction = "正向" if modifier >= 0 else "负向"
    return {
        "modifier": round(modifier, 2),
        "note": "最高苏维埃等立法机关形成%s%s咨询建议，影响总统令签署后的落地分。" % (level, direction),
        "member_count": len(legislative_rows),
        "advice": advice,
        "average_policy_support": round(average_posture, 2),
        "average_grievance": round(average_grievance, 2),
        "average_execution_delta": round(average_execution, 2),
        "members": [
            {
                "person_id": row.get("person_id") or "",
                "name": _record_display_name(row),
                "post": _record_primary_post(row),
            }
            for row in legislative_rows[:8]
        ],
    }


def _known_organ_composition_rows(candidate, final_body, transition_id, directive):
    rows, _registry = _registry_records(candidate)
    if not rows:
        return []
    body = final_body or ""
    matched = []
    for row in rows:
        text = _record_terms_text(row)
        if body and any(term in body for term in ("最高苏维埃", "主席团")) and "最高苏维埃" in text:
            matched.append(row)
            continue
        if body and "人民代表大会" in body and any(term in text for term in ("最高苏维埃", "人民代表", "法制")):
            matched.append(row)
            continue
        if body and any(term in text for term in body.split("和") if len(term) >= 4):
            matched.append(row)
            continue
        if _record_matches_responsibility(row, transition_id, directive):
            matched.append(row)
    deduped = []
    seen = set()
    for row in matched:
        key = row.get("person_id") or _record_display_name(row)
        if key in seen:
            continue
        seen.add(key)
        deduped.append(row)
    return deduped[:24]


def _declares_known_soviet_standing_body(text):
    compact = str(text or "").replace(" ", "")
    return (
        "最高苏维埃主席团" in compact
        or ("人民代表大会" in compact and "常设机关" in compact and "最高苏维埃" in compact)
        or ("作为人民代表大会" in compact and "最高苏维埃" in compact)
    )


def authority_voting_composition_from_directive(candidate, directive, transition, final_body):
    binding = (transition or {}).get("binding_vote_organ") or "politburo"
    if binding == "politburo":
        return {"complete": True, "required": False, "members": [], "source": "politburo_existing_membership"}
    if binding == "presidential_decree_supreme_soviet":
        return {
            "complete": True,
            "required": False,
            "members": [],
            "source": "presidential_decree_after_established_presidency",
            "reason": "总统制已落地后的总统令按签署和报备程序结算，不要求新机关逐人表决。",
        }
    text = directive_text(directive)
    rows, _registry = _registry_records(candidate)
    explicit_names = _directive_explicit_member_names(directive, rows)
    has_composition_terms = any(term in text for term in COMPOSITION_DIRECTIVE_TERMS)
    known_body_declared = _declares_known_soviet_standing_body(text)
    source = ""
    member_rows = []
    if explicit_names and has_composition_terms:
        by_name = {_record_display_name(row): row for row in rows}
        member_rows = [by_name[name] for name in explicit_names if name in by_name]
        source = "directive_named_members"
    elif known_body_declared:
        member_rows = _known_organ_composition_rows(candidate, final_body, (transition or {}).get("transition_id"), directive)
        source = "declared_existing_soviet_standing_body"
    complete = len(member_rows) >= 2
    reason = ""
    if not complete:
        reason = "制度批示未明确本次提交机关的组成人员、最高苏维埃主席团，或作为人民代表大会常设机关的最高苏维埃；程序不全，须退回补充后再进入表决。"
    return {
        "complete": complete,
        "required": True,
        "source": source,
        "organ": final_body,
        "member_count": len(member_rows),
        "members": [
            {
                "person_id": row.get("person_id") or "",
                "name": _record_display_name(row),
                "post": _record_primary_post(row),
            }
            for row in member_rows
        ],
        "member_rows": member_rows,
        "reason": reason,
    }


def _composition_public_gate(composition):
    return normalize_composition_gate({key: value for key, value in (composition or {}).items() if key != "member_rows"})


def normalize_composition_gate(gate):
    row = deepcopy(gate or {})
    if not isinstance(row, dict):
        return {}
    if "passed" not in row:
        row["passed"] = row.get("complete") is True
    if "complete" not in row:
        row["complete"] = row.get("passed") is True
    if row.get("members") is None:
        row["members"] = []
    if "member_count" not in row:
        row["member_count"] = len(row.get("members") or [])
    if "required" not in row:
        row["required"] = True
    if row.get("passed") is False and not row.get("reason"):
        row["reason"] = "组成人员或表决门槛未满足，不能形成有效程序。"
    return row


def normalize_binding_vote_snapshot(vote, source_key=""):
    row = deepcopy(vote or {})
    if not isinstance(row, dict):
        return {}
    if row.get("composition_gate"):
        row["composition_gate"] = normalize_composition_gate(row.get("composition_gate"))
    settlement = deepcopy(row.get("execution_settlement") or {})
    if settlement.get("composition_gate"):
        settlement["composition_gate"] = normalize_composition_gate(settlement.get("composition_gate"))
        row["execution_settlement"] = settlement
    if source_key:
        sources = list(row.get("snapshot_sources") or [])
        if source_key not in sources:
            sources.append(source_key)
        row["snapshot_sources"] = sources
    return row


def _binding_vote_identity(vote):
    return (
        vote.get("binding_vote_organ") or vote.get("organ_id") or "politburo",
        vote.get("binding_institution") or vote.get("organ_name") or "",
        vote.get("target_phase") or "",
        json_key(vote.get("formal_vote_totals") or vote.get("vote_totals") or {}),
    )


def json_key(value):
    try:
        import json

        return json.dumps(value or {}, ensure_ascii=False, sort_keys=True)
    except Exception:
        return str(value)


def merge_binding_vote_snapshot(candidate, vote, source_key=""):
    if not isinstance(candidate, dict):
        return candidate
    normalized = normalize_binding_vote_snapshot(vote, source_key)
    if not normalized or not normalized.get("vote_requested"):
        return candidate
    existing = []
    for row in candidate.get("binding_vote_snapshots") or []:
        normalized_row = normalize_binding_vote_snapshot(row)
        if normalized_row.get("vote_requested"):
            existing.append(normalized_row)
    current = normalize_binding_vote_snapshot(candidate.get("binding_vote_snapshot") or {})
    if current.get("vote_requested"):
        existing.append(current)
    by_key = {_binding_vote_identity(row): row for row in existing}
    key = _binding_vote_identity(normalized)
    merged = deepcopy(by_key.get(key) or {})
    merged.update(normalized)
    by_key[key] = merged
    snapshots = list(by_key.values())
    candidate["binding_vote_snapshot"] = deepcopy(normalized)
    candidate["binding_vote_snapshots"] = deepcopy(snapshots)
    for target in (candidate.setdefault("state_delta", {}), candidate.setdefault("hard_state_candidate", {})):
        target["binding_vote_snapshot"] = deepcopy(normalized)
        target["binding_vote_snapshots"] = deepcopy(snapshots)
    return candidate


def _binding_vote_from_member_records(candidate, binding, final_body, composition, base_score, threshold):
    politburo_modifier, politburo_note = _politburo_consultative_modifier(candidate)
    records = [
        _authority_vote_record_from_person(row, base_score, politburo_modifier)
        for row in composition.get("member_rows") or []
    ]
    totals = {
        "yes": sum(1 for row in records if row.get("vote") == "yes"),
        "no": sum(1 for row in records if row.get("vote") == "no"),
        "abstain": sum(1 for row in records if row.get("vote") == "abstain"),
        "total": len(records),
    }
    effective_score = base_score + politburo_modifier + (totals["yes"] - totals["no"]) * 1.4 - totals["abstain"] * 0.35
    passed = totals["yes"] > totals["no"] and effective_score >= threshold
    if binding == "presidential_decree_supreme_soviet":
        outcome = "已签署并报备" if passed else "暂缓签署"
    elif binding == "presidential_state_council":
        outcome = "协调确认" if passed else "协调未成"
    else:
        outcome = "通过" if passed else "未通过"
    return {
        "derived_vote_model": "politburo_member_balance_pattern_v1",
        "dynamic_balance_version": "codex-authority-binding-balance-v1",
        "formal_members_only": True,
        "candidate_members_counted": False,
        "candidate_influence_only": True,
        "passed": passed,
        "outcome": outcome,
        "vote_score": round(effective_score, 1),
        "vote_totals": totals,
        "formal_vote_totals": totals,
        "member_vote_records": records,
        "formal_vote_records": records,
        "formal_vote_groups": {
            "yes": [row.get("name") for row in records if row.get("vote") == "yes"],
            "no": [row.get("name") for row in records if row.get("vote") == "no"],
            "abstain": [row.get("name") for row in records if row.get("vote") == "abstain"],
        },
        "politburo_consultative_modifier": round(politburo_modifier, 2),
        "politburo_consultative_note": politburo_note,
        "procedural_note": "本机关正式组成人员逐人按分管系统、派系倾向、怨气、状态、工作压力和政治局咨询影响评分；未列明组成人员则不得进入表决。",
        "public_summary": "%s由已明确的组成人员投票形成%s；政治局意见只产生轻到中等的机构性影响。" % (final_body, outcome),
    }


def _presidential_decree_binding_vote(candidate, binding, final_body, base_score, threshold, directive=None):
    politburo_modifier, politburo_note = _politburo_consultative_modifier(candidate)
    legislative_advice = _legislative_consultative_modifier(candidate, directive or {})
    legislative_modifier = float(legislative_advice.get("modifier") or 0.0)
    effective_score = round(base_score + politburo_modifier * 0.55 + legislative_modifier * 0.75, 1)
    passed = effective_score >= threshold
    outcome = "已签署并报备" if passed else "暂缓签署"
    totals = {"yes": 1 if passed else 0, "no": 0 if passed else 1, "abstain": 0, "total": 1}
    score_margin = round(effective_score - threshold, 1)
    return {
        "derived_vote_model": "presidential_decree_after_established_presidency_v1",
        "presidential_decree_exception": True,
        "passed": passed,
        "outcome": outcome,
        "vote_score": effective_score,
        "score_margin": score_margin,
        "vote_totals": totals,
        "formal_vote_groups": {
            "yes": ["苏联总统"] if passed else [],
            "no": [] if passed else ["苏联总统"],
            "abstain": [],
        },
        "politburo_consultative_modifier": round(politburo_modifier, 2),
        "politburo_consultative_note": politburo_note,
        "legislative_consultative_modifier": legislative_advice.get("modifier"),
        "legislative_consultative_note": legislative_advice.get("note"),
        "legislative_consultative_advice": legislative_advice,
        "procedural_note": "总统制已落地后的总统令按总统签署和最高苏维埃报备程序结算；政治局意见和立法机关建议只形成咨询性影响，仍须经承办机关执行闸门。",
        "public_summary": "%s按总统令程序形成%s；是否顺利落地仍受国家权威、政治局咨询、立法机关建议、机关执行和共和国反馈共同约束。" % (final_body, outcome),
    }


def _effective_binding_institution_from_directive(directive, binding):
    default_body = constitutional_binding_primary_institution(binding)
    raw_body = (directive or {}).get("receiving_agency") or ""
    if not raw_body:
        return default_body
    if binding != "politburo" and any(term in raw_body for term in ("书记处", "政治局", "总书记")):
        return default_body
    return raw_body


def build_authority_binding_vote_snapshot(candidate, directive=None, previous_state=None):
    directive = directive or {}
    if not isinstance(directive, dict):
        return {}
    if not directive.get("political_vote_requested"):
        return {}
    state = authority_locus_from_state(previous_state or {}, candidate or {})
    route = _latest_landed_document_route(state)
    channel = directive.get("submission_channel") or route.get("submission_channel") or "politburo_vote"
    if channel in {"politburo_vote", "special_secretariat"}:
        return {}
    existing = (candidate or {}).get("constitutional_vote_snapshot") or {}
    if existing.get("vote_requested") and existing.get("binding_vote_organ") != "politburo":
        vote = deepcopy(existing)
        vote.setdefault("display_kind", "binding_vote")
        vote.setdefault("public_summary", vote.get("decision_basis") or "")
        return vote
    binding = route.get("binding_vote_organ") or binding_vote_organ_from_submission_channel(channel)
    if not binding or binding == "politburo":
        return {}
    final_body = route.get("final_submission_body") or constitutional_binding_primary_institution(binding)
    indicators = deepcopy(
        ((candidate or {}).get("hard_state_candidate") or {}).get("union_indicators")
        or ((candidate or {}).get("state_delta") or {}).get("union_indicators")
        or {}
    )
    score, threshold = _constitutional_vote_score(binding, state.get("phase"), indicators, state)
    transition_for_composition = {
        "binding_vote_organ": binding,
        "transition_id": route.get("transition_id") or "",
        "target_phase": route.get("target_phase") or state.get("phase"),
    }
    composition = authority_voting_composition_from_directive(candidate, directive, transition_for_composition, final_body)
    if not composition.get("complete"):
        return {
            "formula_id": "FORM-AUTHORITY-LOCUS-001",
            "vote_requested": True,
            "display_kind": "binding_vote",
            "binding_vote_organ": binding,
            "binding_institution": final_body,
            "target_phase": state.get("phase"),
            "passed": False,
            "procedure_incomplete": True,
            "composition_gate": _composition_public_gate(composition),
            "vote_score": 0,
            "passing_threshold": threshold,
            "vote_totals": {"yes": 0, "no": 0, "abstain": 0, "total": 0},
            "consultative_politburo_snapshot": deepcopy((candidate or {}).get("politburo_vote_snapshot") or {}),
            "politburo_consultative_only": True,
            "decision_basis": composition.get("reason"),
            "public_summary": composition.get("reason"),
        }
    if binding == "presidential_decree_supreme_soviet":
        member_vote = _presidential_decree_binding_vote(candidate, binding, final_body, score, threshold, directive)
    else:
        member_vote = _binding_vote_from_member_records(candidate, binding, final_body, composition, score, threshold)
    return {
        "formula_id": "FORM-AUTHORITY-LOCUS-001",
        "vote_requested": True,
        "display_kind": "binding_vote",
        "binding_vote_organ": binding,
        "binding_institution": final_body,
        "target_phase": state.get("phase"),
        "passed": member_vote["passed"],
        "outcome": member_vote["outcome"],
        "vote_score": member_vote["vote_score"],
        "score_margin": member_vote.get("score_margin"),
        "passing_threshold": threshold,
        "vote_totals": member_vote["vote_totals"],
        "formal_vote_totals": member_vote.get("formal_vote_totals") or member_vote["vote_totals"],
        "member_vote_records": member_vote.get("member_vote_records") or [],
        "formal_vote_records": member_vote.get("formal_vote_records") or member_vote.get("member_vote_records") or [],
        "formal_vote_groups": member_vote.get("formal_vote_groups") or {},
        "composition_gate": _composition_public_gate(composition),
        "derived_vote_model": member_vote.get("derived_vote_model"),
        "dynamic_balance_version": member_vote.get("dynamic_balance_version"),
        "formal_members_only": member_vote.get("formal_members_only"),
        "candidate_members_counted": member_vote.get("candidate_members_counted"),
        "candidate_influence_only": member_vote.get("candidate_influence_only"),
        "presidential_decree_exception": member_vote.get("presidential_decree_exception") is True,
        "politburo_consultative_modifier": member_vote.get("politburo_consultative_modifier"),
        "politburo_consultative_note": member_vote.get("politburo_consultative_note"),
        "legislative_consultative_modifier": member_vote.get("legislative_consultative_modifier"),
        "legislative_consultative_note": member_vote.get("legislative_consultative_note"),
        "legislative_consultative_advice": deepcopy(member_vote.get("legislative_consultative_advice") or {}),
        "consultative_politburo_snapshot": deepcopy((candidate or {}).get("politburo_vote_snapshot") or {}),
        "politburo_consultative_only": True,
        "procedural_note": member_vote.get("procedural_note"),
        "decision_basis": "本月以%s作为有约束力的表决或签署门；政治局意见只作为咨询性记录，并通过机构模型对本机关程序形成有限影响。" % final_body,
        "public_summary": member_vote.get("public_summary"),
    }


def apply_authority_binding_vote_snapshot(candidate, directive=None, previous_state=None):
    if not isinstance(candidate, dict):
        return candidate
    vote = build_authority_binding_vote_snapshot(candidate, directive, previous_state)
    if not vote:
        return candidate
    return merge_binding_vote_snapshot(candidate, vote, "constitutional_authority_locus")


def _politburo_vote_approved(candidate):
    vote = (candidate or {}).get("politburo_vote_snapshot") or {}
    totals = vote.get("formal_vote_totals") or {}
    try:
        yes = int(totals.get("yes") or 0)
        no = int(totals.get("no") or 0)
        abstain = int(totals.get("abstain") or 0)
    except Exception:
        yes = no = abstain = 0
    return yes > no + (1 if abstain >= 2 else 0)


def _constitutional_vote_score(binding, target_phase, indicators, state):
    authority = indicator(indicators, "总书记权威", 55)
    glasnost = indicator(indicators, "公开性压力", 45)
    unity = indicator(indicators, "全党团结", 55)
    conservative = indicator(indicators, "保守派压力", 45)
    republic = indicator(indicators, "共和国离心风险", 45)
    crisis = indicator(indicators, "危机热度", 45)
    execution = indicator(indicators, "机关执行率", 50)
    if binding == "congress":
        score = authority * 0.33 + glasnost * 0.25 + republic * 0.12 + execution * 0.12 + (100 - conservative) * 0.18
        threshold = 53
    elif binding == "supreme_soviet":
        score = authority * 0.36 + glasnost * 0.18 + execution * 0.18 + (100 - conservative) * 0.15 + republic * 0.13
        threshold = 52
    elif binding == "presidential_state_council":
        score = authority * 0.28 + republic * 0.30 + execution * 0.17 + (100 - crisis) * 0.10 + glasnost * 0.15
        threshold = 55
    elif binding == "presidential_decree_supreme_soviet":
        state_authority = (state.get("legitimacy_ledger") or {}).get("state_authority") or 0
        score = state_authority * 0.35 + crisis * 0.25 + glasnost * 0.15 + (100 - conservative) * 0.15 + execution * 0.10
        threshold = 58
    else:
        score = authority * 0.45 + unity * 0.25 + (100 - conservative) * 0.20 + execution * 0.10
        threshold = 51
    if target_phase in {"P4", "P5"}:
        threshold += 2
    return round(score, 1), threshold


def build_constitutional_vote_snapshot(candidate, directive, state, transition, indicators):
    binding = transition.get("binding_vote_organ") or "politburo"
    if binding == "politburo":
        passed = _politburo_vote_approved(candidate)
        vote = (candidate or {}).get("politburo_vote_snapshot") or {}
        totals = deepcopy(vote.get("formal_vote_totals") or {})
        return {
            "formula_id": "FORM-AUTHORITY-LOCUS-001",
            "vote_requested": True,
            "binding_vote_organ": "politburo",
            "binding_institution": constitutional_binding_primary_institution("politburo"),
            "target_phase": transition.get("target_phase"),
            "transition_id": transition.get("transition_id"),
            "passed": passed,
            "consultative_politburo_snapshot": deepcopy(vote),
            "vote_totals": totals,
            "decision_basis": "政治局仍是本阶段制度批示生效门；正式委员票面决定是否启动。",
        }
    score, threshold = _constitutional_vote_score(binding, transition.get("target_phase"), indicators, state)
    final_body = _effective_binding_institution_from_directive(directive, binding)
    composition = authority_voting_composition_from_directive(candidate, directive, transition, final_body)
    if not composition.get("complete"):
        return {
            "formula_id": "FORM-AUTHORITY-LOCUS-001",
            "vote_requested": True,
            "binding_vote_organ": binding,
            "binding_institution": final_body,
            "target_phase": transition.get("target_phase"),
            "transition_id": transition.get("transition_id"),
            "passed": False,
            "procedure_incomplete": True,
            "composition_gate": _composition_public_gate(composition),
            "vote_score": 0,
            "passing_threshold": threshold,
            "vote_totals": {"yes": 0, "no": 0, "abstain": 0, "total": 0},
            "decision_basis": composition.get("reason"),
            "public_summary": composition.get("reason"),
        }
    if binding == "presidential_decree_supreme_soviet":
        member_vote = _presidential_decree_binding_vote(candidate, binding, final_body, score, threshold, directive)
    else:
        member_vote = _binding_vote_from_member_records(candidate, binding, final_body, composition, score, threshold)
    return {
        "formula_id": "FORM-AUTHORITY-LOCUS-001",
        "vote_requested": True,
        "binding_vote_organ": binding,
        "binding_institution": final_body,
        "target_phase": transition.get("target_phase"),
        "transition_id": transition.get("transition_id"),
        "passed": member_vote["passed"],
        "vote_score": member_vote["vote_score"],
        "score_margin": member_vote.get("score_margin"),
        "passing_threshold": threshold,
        "vote_totals": member_vote["vote_totals"],
        "formal_vote_totals": member_vote.get("formal_vote_totals") or member_vote["vote_totals"],
        "outcome": member_vote["outcome"],
        "member_vote_records": member_vote.get("member_vote_records") or [],
        "formal_vote_records": member_vote.get("formal_vote_records") or member_vote.get("member_vote_records") or [],
        "formal_vote_groups": member_vote.get("formal_vote_groups") or {},
        "composition_gate": _composition_public_gate(composition),
        "derived_vote_model": member_vote.get("derived_vote_model"),
        "dynamic_balance_version": member_vote.get("dynamic_balance_version"),
        "formal_members_only": member_vote.get("formal_members_only"),
        "candidate_members_counted": member_vote.get("candidate_members_counted"),
        "candidate_influence_only": member_vote.get("candidate_influence_only"),
        "presidential_decree_exception": member_vote.get("presidential_decree_exception") is True,
        "politburo_consultative_modifier": member_vote["politburo_consultative_modifier"],
        "politburo_consultative_note": member_vote["politburo_consultative_note"],
        "legislative_consultative_modifier": member_vote.get("legislative_consultative_modifier"),
        "legislative_consultative_note": member_vote.get("legislative_consultative_note"),
        "legislative_consultative_advice": deepcopy(member_vote.get("legislative_consultative_advice") or {}),
        "procedural_note": member_vote.get("procedural_note"),
        "formula_inputs": {
            "general_secretary_authority": indicator(indicators, "总书记权威", 55),
            "glasnost_pressure": indicator(indicators, "公开性压力", 45),
            "party_unity": indicator(indicators, "全党团结", 55),
            "conservative_pressure": indicator(indicators, "保守派压力", 45),
            "republic_centrifugal_risk": indicator(indicators, "共和国离心风险", 45),
            "crisis_heat": indicator(indicators, "危机热度", 45),
            "agency_execution": indicator(indicators, "机关执行率", 50),
        },
        "decision_basis": "本阶段以%s作为生效门；政治局意见仅作咨询性记录并以机构模型修正本机关程序。" % final_body,
        "public_summary": member_vote["public_summary"],
    }


RESPONSIBLE_TAGS_BY_TRANSITION = {
    "T1_PARTY_STATE_SEPARATION": {"party", "organization", "cadres", "discipline", "supreme_soviet", "legal"},
    "T2_REPEAL_ARTICLE_SIX": {"supreme_soviet", "legislative", "legal", "party", "organization"},
    "T3_ESTABLISH_PRESIDENCY": {"supreme_soviet", "legislative", "legal", "state_protocol"},
    "T4_STATE_COUNCIL": {"supreme_soviet", "legislative", "legal", "state_protocol", "republics", "government"},
    "T5_BAN_CPSU": {"supreme_soviet", "legislative", "legal", "security", "discipline", "state_protocol"},
}

RESPONSIBLE_TERMS_BY_TRANSITION = {
    "T1_PARTY_STATE_SEPARATION": ("书记处", "苏共中央", "组织", "干部", "意识形态", "最高苏维埃", "法制"),
    "T2_REPEAL_ARTICLE_SIX": ("人民代表大会", "最高苏维埃", "法制", "书记处", "苏共中央"),
    "T3_ESTABLISH_PRESIDENCY": ("最高苏维埃", "主席团", "法制", "国家礼仪", "总统"),
    "T4_STATE_COUNCIL": ("总统", "总统委员会", "国务委员会", "共和国", "最高苏维埃"),
    "T5_BAN_CPSU": ("总统", "最高苏维埃", "国家安全", "克格勃", "内务", "法制", "党产"),
}


def _registry_records(candidate):
    for container in ((candidate or {}).get("hard_state_candidate") or {}, (candidate or {}).get("state_delta") or {}):
        registry = container.get("personnel_registry") or {}
        rows = registry.get("records") or []
        if rows:
            return rows, registry
    return [], {}


def _record_terms_text(record):
    values = [
        record.get("person_id"),
        record.get("name"),
        record.get("canonical_name"),
        record.get("display_name"),
        record.get("group_id"),
        record.get("group_label"),
        record.get("institution"),
        record.get("public_bio"),
        record.get("governing_style"),
    ]
    values.extend(record.get("portfolio_tags") or [])
    for role in record.get("active_roles") or []:
        values.extend([role.get("group_id"), role.get("post"), role.get("status")])
    return " ".join(str(value) for value in values if value)


def _record_matches_responsibility(record, transition_id, directive):
    text = _record_terms_text(record)
    directive_value = directive_text(directive)
    terms = list(RESPONSIBLE_TERMS_BY_TRANSITION.get(transition_id) or ())
    if directive_value:
        for term in ("书记处", "政治局", "最高苏维埃", "人民代表大会", "总统", "国务委员会", "克格勃", "内务", "共和国"):
            if term in directive_value:
                terms.append(term)
    tags = set(RESPONSIBLE_TAGS_BY_TRANSITION.get(transition_id) or set())
    record_tags = set(record.get("portfolio_tags") or [])
    if record_tags & tags:
        return True
    return any(term and term in text for term in terms)


def _is_chief_record(record, transition_id):
    text = _record_terms_text(record)
    if record.get("is_player") is True:
        return True
    if any(term in text for term in ("总书记", "部长会议主席", "最高苏维埃主席", "主席团主席", "部长", "主席")):
        return True
    if transition_id in {"T2_REPEAL_ARTICLE_SIX", "T3_ESTABLISH_PRESIDENCY"} and any(term in text for term in ("最高苏维埃", "法制程序")):
        return True
    return False


def _is_deputy_record(record):
    text = _record_terms_text(record)
    return any(term in text for term in ("副主席", "第一副", "副部长", "书记", "副书记", "主席团", "总务部"))


def _pressure_for_record(record):
    behavior = record.get("behavior_state") or {}
    grievance = (
        int(record.get("cadre_grievance_delta") or 0)
        + int(record.get("network_grievance_delta") or 0)
        + int(record.get("work_pressure_grievance_delta") or 0)
    )
    execution = (
        int(record.get("agency_execution_delta") or 0)
        + int(record.get("network_agency_execution_delta") or 0)
        + int(record.get("work_pressure_agency_execution_delta") or 0)
    )
    cumulative = int(behavior.get("cumulative_grievance") or 0)
    loyalty = int(behavior.get("loyalty_to_general_secretary") or 55)
    if cumulative:
        grievance += max(-3, min(8, cumulative // 4))
    if loyalty <= int(behavior.get("loyalty_threshold") or 54):
        execution -= 1
    elif loyalty >= 68:
        execution += 1
    return grievance, execution


def _posture_for_record(record):
    text = _record_terms_text(record)
    behavior = record.get("behavior_state") or {}
    reform_terms = ("改革", "公开性", "苏维埃制度化", "法令", "法制", "民主化", "国家机关程序")
    conservative_terms = ("纪律", "组织", "意识形态", "保守", "集中", "安全", "强力", "既有政府程序")
    state_legal_terms = ("最高苏维埃", "主席团", "法制", "国家礼仪", "总统", "人民代表")
    reform = sum(1 for term in reform_terms if term in text)
    conservative = sum(1 for term in conservative_terms if term in text)
    state_legal = sum(1 for term in state_legal_terms if term in text)
    if state_legal >= 2:
        faction = "state_legalist"
        constitutional_support = 3
    elif reform > conservative:
        faction = "reformist"
        constitutional_support = 2
    elif conservative > reform:
        faction = "party_conservative"
        constitutional_support = -2
    else:
        faction = "bureaucratic_pragmatist"
        constitutional_support = 0
    policy_support = constitutional_support
    if "总统" in text or "最高苏维埃" in text:
        policy_support += 1
    if "书记处" in text and any(term in text for term in ("组织", "纪律", "意识形态")):
        policy_support -= 1
    loyalty = int(behavior.get("loyalty_to_general_secretary") or 55)
    grievance = int(behavior.get("cumulative_grievance") or 0)
    if loyalty <= int(behavior.get("loyalty_threshold") or 54) and grievance >= 10:
        policy_support -= 1
        if faction == "bureaucratic_pragmatist":
            faction = "bureaucratic_pragmatist_opportunist"
    if behavior.get("career_stage") == "late_exit_sensitive":
        policy_support -= 1
    patron = ((behavior.get("patronage") or {}).get("patron_person_id") or "")
    if patron == "gorbachev" and loyalty >= 58:
        policy_support += 1
    return {
        "faction": faction,
        "constitutional_support": constitutional_support,
        "policy_support": policy_support,
        "posture_basis": "由人物职务、公开履历、治理风格、机关组合和跨月行为状态在后台折算，不向前台暴露。",
    }


def _secretariat_preclearance(candidate, transition_id, directive):
    rows, _registry = _registry_records(candidate)
    secretariat_rows = [row for row in rows if "secretariat" in _record_terms_text(row) or "书记处" in _record_terms_text(row)]
    if not secretariat_rows:
        secretariat_rows = [row for row in rows if any(tag in set(row.get("portfolio_tags") or []) for tag in ("party", "organization", "cadres"))]
    lead = None
    for row in secretariat_rows:
        if row.get("person_id") == "ligachev":
            lead = row
            break
    for row in secretariat_rows:
        if lead is not None:
            break
        text = _record_terms_text(row)
        if "中央书记" in text and any(term in text for term in ("组织", "干部", "党务", "意识形态")):
            lead = row
            break
    if lead is None and secretariat_rows:
        lead = secretariat_rows[0]
    lead_pressure = _pressure_for_record(lead or {})
    lead_posture = _posture_for_record(lead or {})
    collective_grievance = _average(_pressure_for_record(row)[0] for row in secretariat_rows)
    collective_execution = _average(_pressure_for_record(row)[1] for row in secretariat_rows)
    collective_posture = _average(_posture_for_record(row)["policy_support"] for row in secretariat_rows)
    lead_weight = 1.18
    transition_shock = {
        "T1_PARTY_STATE_SEPARATION": -0.5,
        "T2_REPEAL_ARTICLE_SIX": -1.4,
        "T3_ESTABLISH_PRESIDENCY": -0.7,
        "T4_STATE_COUNCIL": -1.0,
        "T5_BAN_CPSU": -2.2,
    }.get(transition_id, 0.0)
    score = (
        lead_posture["policy_support"] * 1.6 * lead_weight
        + collective_posture * 1.15
        + lead_pressure[1] * 1.2
        + collective_execution * 0.8
        - lead_pressure[0] * 0.9
        - collective_grievance * 0.65
        + transition_shock
    )
    return {
        "formula_id": "FORM-AUTHORITY-LOCUS-001",
        "lead_secretary": {
            "person_id": (lead or {}).get("person_id"),
            "name": (lead or {}).get("name"),
            "grievance": lead_pressure[0],
            "execution_delta": lead_pressure[1],
            "posture": lead_posture,
        },
        "collective": {
            "row_count": len(secretariat_rows),
            "average_grievance": round(collective_grievance, 2),
            "average_execution_delta": round(collective_execution, 2),
            "average_policy_support": round(collective_posture, 2),
        },
        "preclearance_score": round(score, 2),
        "influence_weight": {
            "lead_secretary": 1.18,
            "secretariat_collective": 1.0,
        },
        "frontstage_hidden": True,
    }


def _average(values):
    values = list(values or [])
    return sum(values) / float(len(values)) if values else 0.0


def _vote_margin_for_execution(vote_snapshot):
    if vote_snapshot.get("presidential_decree_exception") is True:
        if vote_snapshot.get("score_margin") is not None:
            return max(-12.0, min(12.0, float(vote_snapshot.get("score_margin") or 0)))
        if vote_snapshot.get("vote_score") is not None:
            return max(
                -12.0,
                min(
                    12.0,
                    float(vote_snapshot.get("vote_score") or 0)
                    - float(vote_snapshot.get("passing_threshold") or 50),
                ),
            )
    totals = vote_snapshot.get("vote_totals") or vote_snapshot.get("formal_vote_totals") or {}
    if totals:
        return int(totals.get("yes") or 0) - int(totals.get("no") or 0) - int(totals.get("abstain") or 0) * 0.25
    if vote_snapshot.get("vote_score") is not None:
        return float(vote_snapshot.get("vote_score") or 0) - float(vote_snapshot.get("passing_threshold") or 50)
    return 0.0


def build_constitutional_execution_gate(candidate, directive, transition, vote_snapshot, indicators):
    rows, registry = _registry_records(candidate)
    transition_id = transition.get("transition_id")
    institution_rows = [row for row in rows if _record_matches_responsibility(row, transition_id, directive)]
    if not institution_rows:
        institution_rows = rows[:8]
    chief_rows = [row for row in institution_rows if _is_chief_record(row, transition_id)]
    deputy_rows = [row for row in institution_rows if row not in chief_rows and _is_deputy_record(row)]
    if not chief_rows and institution_rows:
        chief_rows = institution_rows[:1]
    if not deputy_rows and len(institution_rows) > len(chief_rows):
        deputy_rows = [row for row in institution_rows if row not in chief_rows][:3]

    chief_grievance = _average(_pressure_for_record(row)[0] for row in chief_rows)
    deputy_grievance = _average(_pressure_for_record(row)[0] for row in deputy_rows)
    system_grievance = _average(_pressure_for_record(row)[0] for row in institution_rows)
    chief_execution = _average(_pressure_for_record(row)[1] for row in chief_rows)
    deputy_execution = _average(_pressure_for_record(row)[1] for row in deputy_rows)
    system_execution = _average(_pressure_for_record(row)[1] for row in institution_rows)
    chief_posture = _average(_posture_for_record(row)["policy_support"] for row in chief_rows)
    deputy_posture = _average(_posture_for_record(row)["policy_support"] for row in deputy_rows)
    system_posture = _average(_posture_for_record(row)["policy_support"] for row in institution_rows)
    secretariat = _secretariat_preclearance(candidate, transition_id, directive)
    if not rows:
        chief_grievance = deputy_grievance = system_grievance = float(registry.get("cadre_grievance_total") or 0) / 12.0
        chief_execution = deputy_execution = system_execution = float(registry.get("agency_execution_delta") or 0) / 12.0
        chief_posture = deputy_posture = system_posture = 0.0

    vote_margin = _vote_margin_for_execution(vote_snapshot)
    base_execution = indicator(indicators, "机关执行率", 50)
    authority = indicator(indicators, "总书记权威", 55)
    conservative = indicator(indicators, "保守派压力", 45)
    system_state_score = (
        base_execution * 0.42
        + authority * 0.24
        + min(14.0, max(-10.0, vote_margin * 0.8))
        + chief_execution * 2.2
        + deputy_execution * 1.4
        + system_execution * 1.1
        + chief_posture * 1.5
        + deputy_posture * 1.0
        + system_posture * 0.85
        + float(secretariat.get("preclearance_score") or 0) * 0.9
        - chief_grievance * 1.7
        - deputy_grievance * 1.1
        - system_grievance * 0.9
        - max(0, conservative - 55) * 0.18
    )
    threshold = 42.0
    if transition_id in {"T3_ESTABLISH_PRESIDENCY", "T4_STATE_COUNCIL"}:
        threshold = 45.0
    if transition_id == "T5_BAN_CPSU":
        threshold = 52.0
    passed = bool(vote_snapshot.get("passed")) and system_state_score >= threshold
    return {
        "formula_id": "FORM-AUTHORITY-LOCUS-001",
        "vote_passed": bool(vote_snapshot.get("passed")),
        "execution_gate_passed": passed,
        "execution_status": "executed_and_landed" if passed else ("approved_pending_execution" if vote_snapshot.get("passed") else "blocked_before_execution"),
        "execution_score": round(system_state_score, 1),
        "passing_threshold": threshold,
        "binding_institution": constitutional_binding_primary_institution(transition.get("binding_vote_organ")),
        "primary_execution_institution": constitutional_primary_execution_institution_for_text(directive_text(directive)),
        "chief_rows": [
            {
                "person_id": row.get("person_id"),
                "name": row.get("name"),
                "grievance": _pressure_for_record(row)[0],
                "execution_delta": _pressure_for_record(row)[1],
                "posture": _posture_for_record(row),
            }
            for row in chief_rows[:4]
        ],
        "deputy_rows": [
            {
                "person_id": row.get("person_id"),
                "name": row.get("name"),
                "grievance": _pressure_for_record(row)[0],
                "execution_delta": _pressure_for_record(row)[1],
                "posture": _posture_for_record(row),
            }
            for row in deputy_rows[:6]
        ],
        "secretariat_preclearance": secretariat,
        "institution_row_count": len(institution_rows),
        "pressure_inputs": {
            "chief_grievance": round(chief_grievance, 2),
            "deputy_grievance": round(deputy_grievance, 2),
            "system_grievance": round(system_grievance, 2),
            "chief_execution_delta": round(chief_execution, 2),
            "deputy_execution_delta": round(deputy_execution, 2),
            "system_execution_delta": round(system_execution, 2),
            "chief_policy_support": round(chief_posture, 2),
            "deputy_policy_support": round(deputy_posture, 2),
            "system_policy_support": round(system_posture, 2),
            "secretariat_preclearance_score": secretariat.get("preclearance_score"),
            "union_agency_execution": base_execution,
            "general_secretary_authority": authority,
            "conservative_pressure": conservative,
            "vote_margin": round(vote_margin, 2),
        },
        "public_summary": "制度改革批示须经表决、成文、承办机关正副职会签和机关系统执行状态共同决定是否落地。",
    }


def _legitimacy_ledger(state, indicators):
    phase = state.get("phase") or "P0"
    party_authority = indicator(indicators, "总书记权威", 55)
    if not state.get("party_monopoly_active"):
        party_authority = clamp(party_authority - 12)
    if state.get("party_state") == "banned":
        party_authority = 0
    state_authority = 0
    if state.get("presidency_established"):
        base = indicator(indicators, "总书记权威", 55)
        legitimacy_discount = 9
        state_authority = clamp(base + indicator(indicators, "公开性压力", 45) * 0.12 - legitimacy_discount)
        if phase in {"P4", "P5"}:
            state_authority = clamp(state_authority + 6)
    return {
        "party_authority_source": "苏共中央总书记、政治局、书记处和党组织传导" if party_authority else "苏共组织权威停止作为联盟层级指令来源",
        "state_authority_source": "苏联总统和最高苏维埃授权" if state_authority else "未建立苏联总统制",
        "party_authority": party_authority,
        "state_authority": state_authority,
        "gap": clamp(party_authority - state_authority, -100, 100),
        "legitimacy_discount": 9 if state.get("presidency_established") else 0,
        "source_note": "国家权威来自相应机关表决和文件签署，默认不由史实月份自动产生。",
    }


def _transmission_state(state, indicators):
    phase = state.get("phase") or "P0"
    party_coeff = 1.0
    state_coeff = 0.0
    if phase == "P1":
        party_coeff, state_coeff = 0.88, 0.18
    elif phase == "P2":
        party_coeff, state_coeff = 0.72, 0.34
    elif phase == "P3":
        party_coeff, state_coeff = 0.55, 0.50
    elif phase == "P4":
        party_coeff, state_coeff = 0.32, 0.64
    elif phase == "P5":
        party_coeff, state_coeff = 0.05, 0.58
    execution = indicator(indicators, "机关执行率", 50)
    vacuum = clamp((1.0 - party_coeff) * 42 + max(0, 55 - execution) * 0.6 - state_coeff * 16)
    return {
        "party_transmission_coeff": round(party_coeff, 2),
        "state_transmission_coeff": round(state_coeff, 2),
        "execution_vacuum_risk": vacuum,
    }


def _apply_indicator_modifiers(candidate, modifiers):
    if not modifiers:
        return
    flows = deepcopy(numeric_flows_as_list(candidate, context="constitutional._apply_indicator_modifiers"))
    by_field = {row.get("field"): row for row in flows if row.get("field")}
    for target in (candidate.setdefault("state_delta", {}), candidate.setdefault("hard_state_candidate", {})):
        indicators = deepcopy(target.get("union_indicators") or {})
        for field, delta in modifiers.items():
            if field in indicators:
                indicators[field] = clamp(indicator(indicators, field) + int(delta))
        target["union_indicators"] = indicators
    for field, delta in modifiers.items():
        flow = by_field.get(field)
        if not flow:
            continue
        old_value = indicator({"v": flow.get("old_value", flow.get("pre_value", 50))}, "v", 50)
        raw_delta = int(flow.get("raw_delta") or 0)
        modifier = int(flow.get("modifier") or 0) + int(delta)
        new_value = clamp(old_value + raw_delta + modifier)
        flow["raw_delta"] = raw_delta
        flow["modifier"] = modifier
        flow["delta_value"] = raw_delta + modifier
        flow["new_value"] = new_value
        flow["post_value"] = new_value
        formula_ids = list(flow.get("formula_ids") or [])
        if "FORM-AUTHORITY-LOCUS-001" not in formula_ids:
            formula_ids.append("FORM-AUTHORITY-LOCUS-001")
        flow["formula_ids"] = formula_ids
        flow.setdefault("input_snapshot", {})["authority_locus_settlement"] = {"field_delta": int(delta)}
        flow["trigger_fact"] = "%s；制度权威转移程序改变承办链条。" % (flow.get("trigger_fact") or "")
        flow["frontend_summary_line"] = "%s 因制度权威转移后的承办链条调整为%s。" % (field, new_value)
    candidate["numeric_flows"] = flows


def _institution_registry_targets(candidate_or_target):
    if not isinstance(candidate_or_target, dict):
        return []
    if "state_delta" in candidate_or_target or "hard_state_candidate" in candidate_or_target:
        return [
            candidate_or_target.setdefault("state_delta", {}),
            candidate_or_target.setdefault("hard_state_candidate", {}),
        ]
    return [candidate_or_target]


def _institution_org_class(row):
    name = row.get("name") or ""
    if row.get("org_class"):
        return row.get("org_class")
    if "总统委员会" in name:
        return "consultative"
    if "协商" in name:
        return "all_union_consultative"
    return "state_all_union"


def _institution_seat_template(row):
    name = row.get("name") or "新设机关"
    if row.get("seat_template"):
        return deepcopy(row.get("seat_template") or [])
    if "总统" in name and "委员会" not in name:
        labels = ["总统", "副总统或办公厅负责人", "秘书处负责人"]
    elif "委员会" in name:
        labels = ["主任", "副主任", "秘书长"]
    else:
        labels = ["负责人", "副职负责人", "办公厅负责人"]
    return [{"label": label, "post": "%s%s" % (name, label), "is_vacant": True} for label in labels]


def _institution_group_id(row):
    raw = str(row.get("organ_id") or row.get("name") or "new_organ")
    slug = re.sub(r"[^A-Za-z0-9_\-]+", "_", raw).strip("_").lower()
    return "org_%s" % (slug or "new_organ")


PROJECTABLE_INSTITUTION_STATUSES = {"effective", "running", "生效", "运行"}


def _institution_seats_for_cadre_table(row):
    seats = deepcopy(row.get("seats") or row.get("seat_template") or [])
    if not seats:
        seats = _institution_seat_template(row)
    normalized = []
    for item in seats:
        if isinstance(item, str):
            item = {"label": item, "post": item, "is_vacant": True}
        if not isinstance(item, dict):
            continue
        label = item.get("label") or item.get("post") or "席位"
        name = item.get("name") or item.get("holder") or ""
        normalized.append(
            {
                "label": label,
                "name": name or "空缺",
                "post": item.get("post") or "%s%s" % (row.get("name") or "新设机关", label),
                "status": item.get("status") or ("席位空缺，待按程序补任。" if not name else "本月按新设机关程序履职。"),
                "tenure": item.get("tenure") or item.get("term") or "",
                "is_vacant": bool(item.get("is_vacant")) or not bool(name),
                "status_level": item.get("status_level") or ("vacant" if not name else "new"),
            }
        )
    return normalized


def _institution_record_to_cadre_table(row):
    if not isinstance(row, dict):
        return {}
    org_class = _institution_org_class(row)
    if org_class not in {"state_all_union", "state_union", "all_union_special", "consultative", "all_union_consultative"}:
        return {}
    if (row.get("status") or "筹设") not in PROJECTABLE_INSTITUTION_STATUSES:
        return {}
    group_id = _institution_group_id(row)
    name = row.get("name") or "新设机关"
    seats = _institution_seats_for_cadre_table(row)
    filled = [seat for seat in seats if not seat.get("is_vacant")]
    return {
        "group_id": group_id,
        "group_name": name,
        "members": seats,
        "office_cards": [
            {
                "office_id": group_id,
                "office_name": name,
                "duty_scope": row.get("public_summary") or "按总书记批示和相应机关程序进入本月承办体系。",
                "responsible_summary": row.get("responsible_summary") or "新设机关席位随组织程序补任；已核定人选直接进入承接链。",
                "efficiency_note": row.get("efficiency_note") or "办理效率随机关执行率、全党团结和共和国反馈滚动结算。",
                "seats": seats,
            }
        ],
        "stats": {
            "current_count": len(filled),
            "current_average_age": None,
            "opening_count": 0,
            "opening_average_age": None,
            "average_age_delta_from_opening": None,
            "sync_source": "institution_registry",
        },
    }


def _sync_dynamic_institution_cadre_tables(target):
    if not isinstance(target, dict):
        return
    records = []
    seen = set()
    for registry_key in ("institution_registry", "all_union_new_org_registry"):
        registry = target.get(registry_key) or {}
        for row in registry.get("records") or registry.get("rows") or []:
            if not isinstance(row, dict):
                continue
            key = row.get("organ_id") or row.get("name")
            if not key or key in seen:
                continue
            seen.add(key)
            records.append(row)
    if not records:
        return
    dynamic_group_ids = {
        _institution_group_id(row)
        for row in records
        if isinstance(row, dict)
    }
    tables = [
        deepcopy(table)
        for table in target.get("cadre_tables") or []
        if isinstance(table, dict)
        and table.get("group_id") not in dynamic_group_ids
        and table.get("group_id") != "new_all_union_orgs"
        and ((table.get("stats") or {}).get("sync_source") not in {"institution_registry", "institution_registry_legacy_bridge"})
    ]
    by_id = {table.get("group_id"): index for index, table in enumerate(tables) if isinstance(table, dict)}
    dynamic_tables = []
    for row in records:
        table = _institution_record_to_cadre_table(row)
        if not table:
            continue
        dynamic_tables.append(table)
        group_id = table.get("group_id")
        if group_id in by_id:
            tables[by_id[group_id]] = table
        else:
            by_id[group_id] = len(tables)
            tables.append(table)
    if dynamic_tables:
        legacy_members = []
        for table in dynamic_tables:
            lead = next((seat for seat in table.get("members") or [] if not seat.get("is_vacant")), None)
            if not lead:
                lead = (table.get("members") or [{}])[0]
            legacy_members.append(
                {
                    "name": lead.get("name") or "%s待补任负责人" % table.get("group_name"),
                    "post": lead.get("post") or "%s负责人" % table.get("group_name"),
                    "source_group_id": table.get("group_id"),
                    "status": lead.get("status") or "随新设全苏机关席位程序办理。",
                    "is_vacant": lead.get("is_vacant") is not False,
                }
            )
        legacy_table = {
            "group_id": "new_all_union_orgs",
            "group_name": "新设全苏性质机关",
            "members": legacy_members,
            "office_cards": [
                {
                    "office_id": "new_all_union_orgs",
                    "office_name": "新设全苏性质机关",
                    "duty_scope": "总统制、国务委员会、总统委员会或其他新设全苏机关的承办汇总。",
                    "responsible_summary": "此表由新机关注册表同步生成，用于承办人和干部卡闭环。",
                    "seats": legacy_members,
                }
            ],
            "stats": {
                "current_count": len([row for row in legacy_members if not row.get("is_vacant")]),
                "current_average_age": None,
                "opening_count": 0,
                "opening_average_age": None,
                "average_age_delta_from_opening": None,
                "sync_source": "institution_registry_legacy_bridge",
            },
        }
        if "new_all_union_orgs" in by_id:
            tables[by_id["new_all_union_orgs"]] = legacy_table
        else:
            tables.append(legacy_table)
    target["cadre_tables"] = tables


def register_institution_from_directive(candidate_or_target, directive, month_id):
    row = deepcopy(directive or {})
    if not row.get("organ_id"):
        row["organ_id"] = row.get("institution_id") or row.get("name")
    if not row.get("organ_id") or not row.get("name"):
        return
    row["org_class"] = _institution_org_class(row)
    row.setdefault("parent_organs", [])
    row.setdefault("created_by_phase", "")
    row.setdefault("month_id", month_id)
    row.setdefault("status", "筹设")
    row.setdefault("public_summary", "%s经相应程序进入本月承办体系。" % row.get("name"))
    row.setdefault("seat_template", _institution_seat_template(row))
    is_new_institution = False
    for target in _institution_registry_targets(candidate_or_target):
        registry = deepcopy(target.get("institution_registry") or {})
        rows = list(registry.get("records") or registry.get("rows") or [])
        existing = {item.get("organ_id") or item.get("name") for item in rows}
        key = row.get("organ_id") or row.get("name")
        if key not in existing:
            rows.append(deepcopy(row))
            is_new_institution = True
        registry.update(
            {
                "registry_id": registry.get("registry_id") or "INSTITUTION-REGISTRY-%s" % month_id,
                "month_id": month_id,
                "records": rows,
                "rows": rows,
                "source": "player_constitutional_and_republic_directives",
                "public_summary": "新设或改组机关仅在玩家批示通过后实例化，并由干部席位和承办链继续结算。",
            }
        )
        target["institution_registry"] = registry
        _sync_dynamic_institution_cadre_tables(target)
    # D2:新机构成立/职责重划写入"本月变动"统一展示列表 state_delta["personnel"](同 {name,change,public_effect}
    # 形状,前端"本月变动"子标签已渲染该列表),使机构变更可见。机构仅在批示通过后才实例化(见上 public_summary),
    # 故此处即已生效;仅在 candidate 级调用且确为本月新增时写一行,不重复、不臆造、不显示未通过动议。
    if is_new_institution and isinstance(candidate_or_target, dict) and "state_delta" in candidate_or_target:
        parents = "、".join([p for p in (row.get("parent_organs") or []) if p])
        change = "新设机关：%s" % (row.get("name") or "")
        if parents:
            change = "%s（由%s划分/承接）" % (change, parents)
        candidate_or_target.setdefault("state_delta", {}).setdefault("personnel", []).append(
            {
                "name": row.get("name") or row.get("organ_id") or "新机关",
                "change": change,
                "public_effect": str(row.get("public_summary") or "经政治局表决通过后实例化，并由干部席位和承办链继续结算。"),
            }
        )


def _install_new_orgs(candidate, state, month_id):
    if state.get("phase") not in {"P3", "P4", "P5"}:
        return
    for target in (candidate.setdefault("state_delta", {}), candidate.setdefault("hard_state_candidate", {})):
        def add(row):
            row = deepcopy(row)
            row.setdefault("org_class", _institution_org_class(row))
            row.setdefault("seat_template", _institution_seat_template(row))
            register_institution_from_directive(target, row, month_id)

        if state.get("presidency_established"):
            add(
                {
                    "organ_id": "ussr_president",
                    "name": "苏联总统",
                    "parent_organs": ["苏联人民代表大会", "苏联最高苏维埃"],
                    "created_by_phase": state.get("phase"),
                    "month_id": month_id,
                    "status": "生效",
                    "public_summary": "苏联总统职务经相应国家机关程序建立，承担国家签署和协调职能。",
                }
            )
        if state.get("phase") in {"P4", "P5"}:
            add(
                {
                    "organ_id": "ussr_state_council",
                    "name": "苏联国务委员会",
                    "parent_organs": ["苏联总统", "共和国领导人联席机制"],
                    "created_by_phase": state.get("phase"),
                    "month_id": month_id,
                    "status": "生效",
                    "public_summary": "国务委员会作为总统制下的联盟协调机关进入办理体系。",
                }
            )
            add(
                {
                    "organ_id": "ussr_presidential_council",
                    "name": "苏联总统委员会",
                    "parent_organs": ["苏联总统"],
                    "created_by_phase": state.get("phase"),
                    "month_id": month_id,
                    "status": "生效",
                    "public_summary": "总统委员会作为咨询和草案协调机关进入办理体系。",
                }
            )
        _sync_dynamic_institution_cadre_tables(target)


def _append_directive_feedback(candidate, summary, effect):
    for target in (candidate.setdefault("state_delta", {}), candidate.setdefault("hard_state_candidate", {})):
        feedback = list(target.get("directive_feedback") or [])
        feedback.append({"title": "制度权威调整", "summary": summary, "effect": effect})
        target["directive_feedback"] = feedback


def _append_review_queue(candidate, transition, month_id):
    for target in (candidate.setdefault("state_delta", {}), candidate.setdefault("hard_state_candidate", {})):
        queue = list(target.get("review_queue") or [])
        queue.append(
            {
                "item": "%s执行复查" % transition.get("title"),
                "month_id": month_id,
                "review_lag_months": 1,
                "responsible_organs": [constitutional_binding_primary_institution(transition.get("binding_vote_organ"))],
            }
        )
        target["review_queue"] = queue


def _sync_politburo_committee_state(candidate, state):
    for target in (candidate.setdefault("state_delta", {}), candidate.setdefault("hard_state_candidate", {})):
        existing = deepcopy(target.get("politburo_standing_committee_state") or {})
        existing.update(
            {
                "formula_id": "FORM-AUTHORITY-LOCUS-001",
                "higher_organ_forbidden": bool(state.get("party_monopoly_active")),
                "politburo_status": state.get("politburo_status"),
                "unlock_basis": "仅在第六条垄断取消并经玩家批示推进后，国家机关上位协调机制才可承接。",
                "public_summary": "政治局仍按既有权限运行。" if state.get("politburo_status") == "active" else "政治局职能转为咨询或停止作为国家决策生效门。",
            }
        )
        target["politburo_standing_committee_state"] = existing


def _coup_emergence_state(state, indicators, previous_state, candidate):
    phase_rank = _existing_phase_rank(state.get("phase") or "P0")
    if phase_rank < 2:
        return {
            "formula_id": "FORM-AUTHORITY-LOCUS-001",
            "active": False,
            "risk_score": 0,
            "basis": "制度权威尚未进入足以拆分党国传导的阶段。",
        }
    ledger = state.get("legitimacy_ledger") or {}
    score = (
        indicator(indicators, "保守派压力", 45) * 0.35
        + indicator(indicators, "危机热度", 45) * 0.25
        + max(0, indicator(indicators, "共和国离心风险", 45) - 45) * 0.18
        + max(0, int(ledger.get("gap") or 0)) * 0.12
        + max(0, 55 - indicator(indicators, "军队服从", 55)) * 0.25
    )
    severe = _crisis_severity(previous_state, candidate)
    if severe == "irreversible":
        score += 8
    elif severe == "active":
        score += 4
    score = clamp(score)
    return {
        "formula_id": "FORM-AUTHORITY-LOCUS-001",
        "active": score >= 66,
        "risk_score": score,
        "risk_band": "反噬区" if score >= 78 else ("失控区" if score >= 66 else "警戒区"),
        "basis": "仅由制度权威转移后的保守派压力、危机热度、共和国风险、军队服从和双权威差额涌现。",
        "scripted_calendar_trigger": False,
    }


def _install_state(candidate, state, vote_snapshot=None, transition_result=None, coup_state=None):
    for target in (candidate.setdefault("state_delta", {}), candidate.setdefault("hard_state_candidate", {})):
        target["authority_locus_state"] = deepcopy(state)
        if vote_snapshot:
            target["constitutional_vote_snapshot"] = deepcopy(vote_snapshot)
        execution_gate = (transition_result or {}).get("execution_gate") if isinstance(transition_result, dict) else None
        if execution_gate:
            target["constitutional_execution_gate"] = deepcopy(execution_gate)
        if coup_state:
            nonlinear = deepcopy(target.get("nonlinear_crisis_state") or {})
            nonlinear["authority_locus_feedback"] = deepcopy(coup_state)
            target["nonlinear_crisis_state"] = nonlinear
    hidden = candidate.setdefault("hidden_backend", {})
    hidden["authority_locus_state"] = deepcopy(state)
    hidden["authority_locus_contract"] = {
        "default_phase": "P0",
        "calendar_auto_progression_forbidden": True,
        "progression_requires_player_directive": True,
        "workstream": "constitutional",
    }
    if vote_snapshot:
        hidden["constitutional_vote_snapshot"] = deepcopy(vote_snapshot)
    if transition_result:
        hidden["constitutional_transition_result"] = deepcopy(transition_result)


def apply_constitutional_mechanism(candidate, directive=None, previous_state=None, month=None):
    if not isinstance(candidate, dict):
        return candidate
    previous_state = previous_state or {}
    month_id = (month or {}).get("month_id") or candidate.get("month_id") or "M01"
    state_delta = candidate.setdefault("state_delta", {})
    hard_state = candidate.setdefault("hard_state_candidate", {})
    indicators = deepcopy(hard_state.get("union_indicators") or state_delta.get("union_indicators") or {})
    state = authority_locus_from_state(previous_state, candidate)
    state["available_transitions"] = constitutional_available_transitions(state, indicators, previous_state, candidate)
    state["legitimacy_ledger"] = _legitimacy_ledger(state, indicators)
    state["institutional_transmission"] = _transmission_state(state, indicators)

    if not is_constitutional_directive(directive or {}):
        _install_state(candidate, state)
        return candidate

    transition = constitutional_transition_for_directive(directive, state, indicators, previous_state, candidate)
    if not transition:
        _install_state(candidate, state)
        return candidate

    available_ids = {row.get("transition_id") for row in state.get("available_transitions") or []}
    eligible = transition.get("transition_id") in available_ids
    vote_snapshot = build_constitutional_vote_snapshot(candidate, directive or {}, state, transition, indicators)
    execution_gate = build_constitutional_execution_gate(candidate, directive or {}, transition, vote_snapshot, indicators)
    effective_route = constitutional_directive_route_from_landed_directive(directive or {}, transition, execution_gate)
    if not eligible:
        execution_gate = deepcopy(execution_gate)
        execution_gate["execution_gate_passed"] = False
        execution_gate["execution_status"] = "blocked_by_prerequisite"
        execution_gate["prerequisite_blocked"] = True
    passed = bool(eligible and vote_snapshot.get("passed") and execution_gate.get("execution_gate_passed"))
    result = {
        "formula_id": "FORM-AUTHORITY-LOCUS-001",
        "month_id": month_id,
        "trigger_source": "player_directive",
        "workstream": "constitutional",
        "transition_id": transition.get("transition_id"),
        "target_phase": transition.get("target_phase"),
        "binding_vote_organ": transition.get("binding_vote_organ"),
        "eligible": eligible,
        "vote_passed": bool(vote_snapshot.get("passed")),
        "execution_gate_passed": bool(execution_gate.get("execution_gate_passed")),
        "passed": passed,
        "execution_gate": execution_gate,
        "effective_document_route": deepcopy(effective_route),
        "denial_reason": "" if eligible else "前置状态条件未满足，制度批示进入记录但不生效。",
    }
    if eligible and vote_snapshot.get("passed") and not execution_gate.get("execution_gate_passed"):
        result["denial_reason"] = "表决通过但承办机关正副职、书记处预研究或机关系统状态未支持当月成文落地。"

    modifiers = {}
    if passed:
        state["phase"] = transition.get("target_phase")
        state["phase_label"] = AUTHORITY_PHASE_LABELS.get(state["phase"], state["phase"])
        state["binding_vote_organ"] = transition.get("binding_vote_organ") or "politburo"
        if state["phase"] == "P1":
            state["party_monopoly_active"] = True
            state["politburo_status"] = "active"
            state["party_state"] = "normal"
            modifiers = {"机关执行率": -1, "保守派压力": 1, "公开性压力": 1}
        elif state["phase"] == "P2":
            state["party_monopoly_active"] = False
            state["politburo_status"] = "active"
            state["party_state"] = "weakened"
            modifiers = {"机关执行率": -2, "保守派压力": 2, "全党团结": -2, "共和国离心风险": 1, "公开性压力": 2}
        elif state["phase"] == "P3":
            state["party_monopoly_active"] = False
            state["presidency_established"] = True
            state["politburo_status"] = "advisory"
            state["party_state"] = "weakened"
            modifiers = {"机关执行率": -2, "保守派压力": 2, "全党团结": -2, "危机热度": 1, "国际环境": 1}
        elif state["phase"] == "P4":
            state["party_monopoly_active"] = False
            state["presidency_established"] = True
            state["politburo_status"] = "defunct"
            state["party_state"] = "weakened"
            modifiers = {"机关执行率": -1, "共和国离心风险": -1, "危机热度": 1, "保守派压力": 1}
        elif state["phase"] == "P5":
            state["party_monopoly_active"] = False
            state["presidency_established"] = True
            state["politburo_status"] = "defunct"
            state["party_state"] = "banned"
            modifiers = {"机关执行率": -4, "危机热度": 3, "全党团结": -5, "保守派压力": 3, "共和国离心风险": 2}
        history = list(state.get("transition_history") or [])
        history.append(
            {
                "month_id": month_id,
                "transition_id": transition.get("transition_id"),
                "title": transition.get("title"),
                "target_phase": state["phase"],
                "trigger_source": "player_directive",
                "workstream": "constitutional",
                "binding_vote_organ": transition.get("binding_vote_organ"),
                "vote_passed": True,
                "execution_status": "executed_and_landed",
                "binding_switch_unlocked_after_landing": state["phase"] != "P1",
                "effective_document_route": deepcopy(effective_route),
            }
        )
        state["transition_history"] = history
        state["current_document_route"] = deepcopy(effective_route)
        state["last_execution_status"] = "executed_and_landed"
        _apply_indicator_modifiers(candidate, modifiers)
        indicators = deepcopy(candidate.get("hard_state_candidate", {}).get("union_indicators") or indicators)
        state["legitimacy_ledger"] = _legitimacy_ledger(state, indicators)
        state["institutional_transmission"] = _transmission_state(state, indicators)
        state["available_transitions"] = constitutional_available_transitions(state, indicators, previous_state, candidate)
        summary = "%s已按相应机关程序通过，进入承办机关执行和下月复查。" % transition.get("title")
        _append_directive_feedback(candidate, summary, "承办链条、党政传导和共和国反馈已按制度权威调整结算。")
        _append_review_queue(candidate, transition, month_id)
        _install_new_orgs(candidate, state, month_id)
        _sync_politburo_committee_state(candidate, state)
    else:
        modifiers = {"保守派压力": 1, "总书记权威": -1} if eligible else {}
        if eligible and vote_snapshot.get("passed") and not execution_gate.get("execution_gate_passed"):
            modifiers = {"机关执行率": -1, "保守派压力": 1}
        _apply_indicator_modifiers(candidate, modifiers)
        indicators = deepcopy(candidate.get("hard_state_candidate", {}).get("union_indicators") or indicators)
        state["legitimacy_ledger"] = _legitimacy_ledger(state, indicators)
        state["institutional_transmission"] = _transmission_state(state, indicators)
        state["available_transitions"] = constitutional_available_transitions(state, indicators, previous_state, candidate)
        history = list(state.get("transition_history") or [])
        history.append(
            {
                "month_id": month_id,
                "transition_id": transition.get("transition_id"),
                "title": transition.get("title"),
                "target_phase": transition.get("target_phase"),
                "trigger_source": "player_directive",
                "workstream": "constitutional",
                "binding_vote_organ": transition.get("binding_vote_organ"),
                "vote_passed": bool(vote_snapshot.get("passed")),
                "execution_status": execution_gate.get("execution_status"),
                "execution_gate_passed": bool(execution_gate.get("execution_gate_passed")),
                "eligible": eligible,
            }
        )
        state["transition_history"] = history
        summary = "%s未生效；须补足前置条件、票面或承办机关条件后再议。" % transition.get("title")
        _append_directive_feedback(candidate, summary, "本月不改变党和国家权威结构。")

    coup_state = _coup_emergence_state(state, indicators, previous_state, candidate)
    _install_state(candidate, state, vote_snapshot, result, coup_state)
    return candidate
