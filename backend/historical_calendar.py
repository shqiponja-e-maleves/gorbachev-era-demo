from copy import deepcopy

try:
    from .structured_runtime import load_structured_json, resource_status, stable_hash
except ImportError:
    from structured_runtime import load_structured_json, resource_status, stable_hash


MONTHLY_EVENT_CALENDAR_FILE = "monthly_event_calendar.json"

RUNTIME_CHECK_PUBLIC_LABELS = {
    "alcohol_revenue_loss": "酒类收入减少后的财政承接",
    "fiscal_revenue": "预算收入",
    "consumer_goods_supply": "消费品供应",
    "cadre_opening_baseline": "开场干部基线",
    "cadre_current_state_continuation": "干部当前硬状态延续与分支校验",
    "nuclear_safety": "核安全和事故处置",
    "media_openness": "公开性口径",
    "western_media_effect": "外部舆论放大",
    "republic_trust": "共和国信任",
    "emergency_budget": "应急财政",
    "air_defense_legality": "防空系统责任",
    "military_command_trust": "军队指挥信任",
    "politburo_personnel_review": "政治局人事复查",
    "enterprise_autonomy": "企业自主权",
    "soft_budget_constraint": "企业预算纪律",
    "wage_fund": "工资基金",
    "supply_contracts": "供应合同",
    "ethnic_mobilization": "民族动员",
    "republic_legal_status": "共和国法权状态",
    "internal_security": "内务和安全机关承接",
    "cooperative_price": "合作社价格压力",
    "cash_non_cash": "现金与非现金约束",
    "black_market": "黑市风险",
    "labor_mobilization": "劳动动员",
    "coal_supply": "煤炭和能源供应",
    "union_republic_spillover": "共和国间外溢",
    "warsaw_pact": "华约和东欧承接",
    "international_pressure": "国际压力",
    "ideological_split": "意识形态分歧",
    "lithuania_legal_conflict": "立陶宛法权冲突",
    "union_treaty": "新联盟条约",
    "legal_force_options": "强力方案合法性",
    "currency_confiscation": "货币改革冲击",
    "banking_trust": "银行信任",
    "latvia_lithuania_force": "波罗的海强力处置",
    "state_bank_continuity": "国家银行连续性",
    "august_coup_risk": "八月危机风险",
    "politburo_legality": "政治局程序合法性",
    "security_chain_of_command": "强力系统指挥链",
    "party_control": "党组织控制",
    "russian_sfsr_authority": "俄罗斯联邦法权",
    "communication_control": "通信与广播控制",
    "endgame_fact_matrix": "终局制度事实",
    "endgame_fact_full_matrix": "终局制度事实",
    "republic_fact_control": "共和国事实控制",
    "military_obedience": "军队服从",
    "international_recognition": "国际承认预期",
}


def public_check_labels(checks):
    labels = []
    for item in checks or []:
        labels.append(RUNTIME_CHECK_PUBLIC_LABELS.get(item, str(item).replace("_", " ")))
    return labels


def load_monthly_event_calendar():
    return load_structured_json(MONTHLY_EVENT_CALENDAR_FILE, {"events": []})


def monthly_event_calendar_status():
    return resource_status(MONTHLY_EVENT_CALENDAR_FILE, "events", minimum_count=1000)


def calendar_rows_for_month(data, month_id):
    rows = []
    for row in data.get("events") or []:
        if row.get("month_id") == month_id:
            rows.append(row)
    for row in data.get("mandatory_overlays") or []:
        if row.get("month_id") == month_id:
            rows.append(row)
    return rows


def events_for_month(month_id):
    data = load_monthly_event_calendar()
    return [deepcopy(row) for row in calendar_rows_for_month(data, month_id)]


def required_terms_for_month(month_id):
    terms = []
    for row in events_for_month(month_id):
        for term in row.get("required_terms") or []:
            if term not in terms:
                terms.append(term)
    return terms


def month_profile(month_id):
    data = load_monthly_event_calendar()
    events = [deepcopy(row) for row in calendar_rows_for_month(data, month_id)]
    documents = []
    sources = []
    required_terms = []
    for row in events:
        for term in row.get("required_terms") or []:
            if term not in required_terms:
                required_terms.append(term)
        if not row.get("minimum_frontend_notice") and not row.get("required_terms"):
            continue
        labels = public_check_labels(row.get("required_runtime_checks") or [])
        public_terms = "、".join(row.get("required_terms") or []) or row.get("title", "历史压力事项")
        check_clause = "、".join(labels) if labels else "有关机关办理条件"
        documents.append(
            (
                "%s办理条件核查" % row.get("title", "历史压力事项"),
                "请就%s所涉及的%s形成机关意见，列明承办机关、财政和物资来源、干部责任以及下月应提交的检查结论。" % (public_terms, check_clause),
            )
        )
        sources.append(
            {
                "event_id": row.get("event_id"),
                "name": row.get("title"),
                "handling": "作为%s事项进入本月机关办理程序，不得在月度材料中省略或以无关事项替换。" % public_terms,
                "policy_relevance": "影响%s。" % "、".join(labels),
                "source_refs": row.get("source_refs") or [],
                "formula_ids": row.get("linked_formula_ids") or [],
            }
        )
    return {
        "calendar_id": data.get("calendar_id", "monthly-event-calendar"),
        "resource_hash": stable_hash(data),
        "month_id": month_id,
        "events": events,
        "required_terms": required_terms,
        "documents": documents,
        "sources": sources,
        "runtime_function": "historical_calendar.month_profile",
    }


def validate_calendar_coverage(candidate):
    month_id = candidate.get("month_id")
    profile = month_profile(month_id)
    notes = []
    status = monthly_event_calendar_status()
    if not status.get("ok"):
        notes.append("monthly event calendar resource missing or too small")
    if not profile.get("events"):
        return notes
    pressure_text = " ".join(
        [
            str(candidate.get("historical_pressure_sources") or []),
            str(candidate.get("events") or []),
            str(candidate.get("documents") or []),
            str(candidate.get("monthly_report_candidate") or {}),
        ]
    )
    for term in profile.get("required_terms") or []:
        if term not in pressure_text:
            notes.append("month %s missing calendar term %s" % (month_id, term))
    if month_id != "M01":
        for row in profile.get("events") or []:
            if "cadre_opening_baseline" in (row.get("required_runtime_checks") or []):
                notes.append("month %s must use current cadre hard-state continuation, not M01 opening cadre baseline" % month_id)
                break
    return notes
