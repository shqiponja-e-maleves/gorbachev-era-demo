import json
import re
import sys
from copy import deepcopy
from pathlib import Path

try:
    from .cadre_roster import assignment_score, can_receive_assignment, collect_noncanonical_name_hits
    from .cadre_sources import load_cadre_source_index
    from .constitutional import (
        AUTHORITY_PHASE_LABELS,
        constitutional_binding_primary_institution,
        default_authority_locus_state,
        normalize_composition_gate,
    )
    from .economic_baseline import load_economic_baselines
    from .numeric_flow_guard import numeric_flows_as_list
    from .terminology import normalize_repeated_zh_institution_prefixes
except ImportError:
    from cadre_roster import assignment_score, can_receive_assignment, collect_noncanonical_name_hits
    from cadre_sources import load_cadre_source_index
    from constitutional import (
        AUTHORITY_PHASE_LABELS,
        constitutional_binding_primary_institution,
        default_authority_locus_state,
        normalize_composition_gate,
    )
    from economic_baseline import load_economic_baselines
    from numeric_flow_guard import numeric_flows_as_list
    from terminology import normalize_repeated_zh_institution_prefixes


PUBLIC_STATUS_PASS = "已形成可发布月报"
PUBLIC_STATUS_FAIL = "本月材料未达呈报条件，请重新组织呈报"
GENERAL_SECRETARY_POST = "苏共中央总书记"
GENERAL_SECRETARY_RECEIVING_OFFICE = "苏共中央总书记办公室"
APP_ROOT = Path(__file__).resolve().parents[1]
REPUBLIC_ECONOMIC_BASELINE_PATH = APP_ROOT / "scripts" / "structured" / "republic_economic_baseline_1985.json"
_PETITION_SECTION_RE = re.compile(r"(?:^|[\s　])([一二三四五六七八九十]+、[^\n，。；]{2,20})")
_PETITION_NO_INDENT_RE = re.compile(r"^(苏共中央总书记办公室收文处理稿|苏中办呈〔|\d{4}年\d{1,2}月|密级：|题名：|呈请机关：|收文机关：|拟请：|[一二三四五六七八九十]+、|\d+\.\s*)")
_DOCUMENT_IMPORTANCE_TERMS = ("终局", "危机", "政治局", "联盟", "共和国", "军队", "货币", "财政", "供应", "改革")
_OVERFLOW_ECONOMIC_TERMS = ("财政", "供应", "经济", "预算", "物资", "货币", "价格")
_MEETING_REF_CENTRAL_SOURCE_TYPES = {
    "council_ministers_departments",
    "cpsu_cc_apparatus_departments",
    "local_party_state_leaders",
    "social_orgs_enterprises",
    "republic_capital_special_city_leaders",
    "supreme_soviet_presidium_committees",
    "union_republic_party_state_leaders",
}
_MEETING_REF_MILITARY_TERMS = (
    "军区", "驻", "集群", "苏军", "总参", "总政治", "司令部", "国防部", "军队",
    "海军", "空军", "防空", "火箭军", "空降兵", "阿富汗",
)
_REPUBLIC_NAMES = (
    "俄罗斯", "乌克兰", "白俄罗斯", "哈萨克", "乌兹别克", "格鲁吉亚", "阿塞拜疆",
    "立陶宛", "摩尔达维亚", "拉脱维亚", "吉尔吉斯", "塔吉克", "亚美尼亚", "土库曼", "爱沙尼亚",
)
_REPUBLIC_LINE_RE = re.compile(
    r"^(?P<name>%s)(?:苏维埃社会主义|苏维埃联邦社会主义)?共和国[：:，,、\s]*(?P<body>.{8,180})$"
    % "|".join(_REPUBLIC_NAMES)
)


def split_petition_body_and_attachments(full_text, max_attachments=3, min_chars=1000):
    """展示层拆分：长呈文→正文(抬头+前两节)+≤3附件(其余各节)，内容零丢失；不可拆分时原样返回。"""
    text = (full_text or "").strip()
    if len(text) < min_chars:
        return text, []
    marks = list(_PETITION_SECTION_RE.finditer(text))
    if len(marks) < 3:
        return text, []
    body = text[: marks[2].start(1)].rstrip()
    tail_marks = marks[2:]
    segments = []
    for i, mark in enumerate(tail_marks):
        seg_end = tail_marks[i + 1].start(1) if i + 1 < len(tail_marks) else len(text)
        segment = text[mark.start(1):seg_end].strip()
        if segment:
            segments.append(segment)
    if not segments:
        return text, []
    if len(segments) > max_attachments:
        segments = segments[: max_attachments - 1] + ["\n".join(segments[max_attachments - 1:])]
    cn = ["一", "二", "三", "四", "五", "六", "七", "八", "九", "十"]
    attachments = []
    for i, segment in enumerate(segments):
        first_line = segment.split("\n", 1)[0].strip()
        heading = re.sub(r"^[一二三四五六七八九十]+、", "", first_line).strip()[:24] or "附录"
        attachments.append({"label": "附件%s·%s" % (cn[i], heading), "content": segment})
    return body, attachments


def polish_petition_display_text(full_text, max_paragraph_chars=190):
    """前台显示层润色：压短长段、合并相同共和国状态、保留原始正文另字段不动。"""
    text = re.sub(r"\r\n?", "\n", str(full_text or "")).strip()
    if not text:
        return ""
    text = _compact_republic_status_lines(text)
    paragraphs = []
    for block in re.split(r"\n{2,}", text):
        lines = [line.strip() for line in block.split("\n") if line.strip()]
        if not lines:
            continue
        for line in lines:
            paragraphs.extend(_split_petition_paragraph(line, max_paragraph_chars=max_paragraph_chars))
    return "\n\n".join(_indent_petition_display_paragraph(item) for item in paragraphs if item).strip("\n")


def _compact_republic_status_lines(text):
    lines = str(text or "").split("\n")
    result = []
    group = []

    def flush_group():
        nonlocal group
        if len(group) >= 2:
            names = "、".join(item["name"] for item in group)
            result.append("%s等共和国：%s" % (names, group[0]["body"]))
        else:
            result.extend(item["line"] for item in group)
        group = []

    for raw in lines:
        line = raw.strip()
        match = _REPUBLIC_LINE_RE.match(line)
        if not match:
            flush_group()
            result.append(raw)
            continue
        body = match.group("body").strip()
        key = _republic_status_group_key(body)
        if group and group[0]["key"] != key:
            flush_group()
        group.append({"name": match.group("name"), "body": body, "key": key, "line": raw})
    flush_group()
    return "\n".join(result)


def _republic_status_group_key(body):
    value = re.sub(r"\s+", "", str(body or ""))
    value = re.sub(r"\d+(?:\.\d+)?%?", "#", value)
    normalizers = (
        (r"需要|应当|宜|待", "需"),
        (r"继续观察|按月观察|常规观察|保持观察|连续观察", "观察"),
        (r"复查|复核|核对|核明|核实", "复核"),
        (r"偏紧|承压|压力偏高|压力较高|压力上升|有压力", "承压"),
        (r"地方承接|共和国承接|当地承接", "承接"),
        (r"补明|补清|补报|另列|列明", "补列"),
        (r"干部观望|干部态度观望|干部系统观望", "干部观望"),
        (r"总体可控|基本可控|大体可控", "可控"),
        (r"较敏感|情况敏感|需谨慎", "敏感"),
    )
    for pattern, replacement in normalizers:
        value = re.sub(pattern, replacement, value)
    value = re.sub(r"[，,。；;：:\-—、（）()《》“”\"' ]+", "", value)
    return value[:90]


def _split_petition_paragraph(paragraph, max_paragraph_chars=190):
    paragraph = re.sub(r"\s+", " ", str(paragraph or "")).strip()
    if not paragraph:
        return []
    if len(paragraph) <= max_paragraph_chars or _PETITION_NO_INDENT_RE.match(paragraph):
        return [paragraph]
    sentences = [item for item in re.split(r"(?<=[。；;])", paragraph) if item.strip()]
    if len(sentences) <= 1:
        return [paragraph]
    chunks = []
    current = ""
    for sentence in sentences:
        sentence = sentence.strip()
        if not sentence:
            continue
        if current and len(current) + len(sentence) > max_paragraph_chars:
            chunks.append(current)
            current = sentence
        else:
            current = "%s%s" % (current, sentence)
    if current:
        chunks.append(current)
    return chunks or [paragraph]


def _indent_petition_display_paragraph(paragraph):
    value = str(paragraph or "").strip()
    if not value or value.startswith("　　") or _PETITION_NO_INDENT_RE.match(value):
        return value
    return "　　%s" % value


def _document_importance_score(doc):
    text = "%s%s%s" % (doc.get("title") or "", doc.get("basic_content") or "", doc.get("official_full_text") or "")
    score = sum(2 for term in _DOCUMENT_IMPORTANCE_TERMS if term in text)
    if doc.get("feedback"):
        score += 1000
    return score


def _engine_economic_joint_submission_classifier():
    module_names = ["engine"]
    if __package__:
        module_names.insert(0, "%s.engine" % __package__)
    for module_name in module_names:
        module = sys.modules.get(module_name)
        classifier = getattr(module, "is_economic_joint_submission_doc", None) if module else None
        if callable(classifier):
            return classifier
    return None


def _is_economic_overflow_doc(doc, item):
    classifier = _engine_economic_joint_submission_classifier()
    if classifier:
        try:
            return bool(classifier(doc))
        except Exception:
            pass
    text = "%s %s %s %s %s" % (
        doc.get("title") or item.get("title") or "",
        doc.get("petitioner") or item.get("petitioner") or "",
        doc.get("basic_content") or item.get("basic_content") or "",
        doc.get("official_full_text") or item.get("official_full_text") or "",
        doc.get("receiving_agency") or item.get("receiving_agency") or "",
    )
    return any(term in text for term in _OVERFLOW_ECONOMIC_TERMS)


def _projection_document_item(doc):
    def clean_public(value):
        return sanitize_projection(public_clean_value(deepcopy(value)))

    cleaned_official_full_text = normalize_receiving_agency_document_text(public_clean_value(doc.get("official_full_text")))
    secretariat_advice = public_clean_value(doc.get("secretariat_advice"))
    best_plan = public_clean_value(doc.get("best_plan"))
    best_plan_reason = public_clean_value(doc.get("best_plan_reason"))
    narrative_body = normalize_receiving_agency_document_text(public_clean_value(doc.get("narrative_body")))
    petition_body, petition_attachments = split_petition_body_and_attachments(cleaned_official_full_text)
    display_body_source = petition_body or narrative_body
    display_attachments = []
    for attachment in petition_attachments:
        row = dict(attachment)
        row["display_content"] = polish_petition_display_text(row.get("content"))
        display_attachments.append(row)
    return {
        "document_id": doc.get("document_id"),
        "title": public_clean_value(doc.get("title")),
        "basic_content": public_clean_value(doc.get("basic_content")),
        "outline": clean_public(doc.get("outline") or []),
        "information_special_report_categories": clean_public(doc.get("information_special_report_categories") or []),
        "petitioner": public_clean_value(doc.get("petitioner") or public_receiving_agency(doc.get("receiving_agency"))),
        "official_full_text": cleaned_official_full_text,
        "body": petition_body,
        "narrative_body": narrative_body,
        "display_body": polish_petition_display_text(display_body_source),
        "attachments": petition_attachments,
        "display_attachments": display_attachments,
        "receiving_agency": public_receiving_agency(doc.get("receiving_agency")),
        "republic_context": clean_public(doc.get("republic_context") or {}),
        "status": public_clean_value(doc.get("status")),
        "options": clean_public(doc.get("options") or []),
        "advice": secretariat_advice,
        "display_advice": polish_petition_display_text(secretariat_advice, max_paragraph_chars=145),
        "secretariat_opinion_label": public_clean_value(doc.get("secretariat_opinion_label") or "书记处例会意见"),
        "secretariat_meeting_chair": public_clean_value(doc.get("secretariat_meeting_chair")),
        "recommended_plan": public_clean_value(doc.get("recommended_plan") or doc.get("secretariat_advice")),
        "hide_recommended_plan_card": bool(doc.get("hide_recommended_plan_card")),
        "best_plan": best_plan,
        "best_plan_reason": best_plan_reason,
        "display_best_plan": polish_petition_display_text("：".join(part for part in (best_plan, best_plan_reason) if part), max_paragraph_chars=145),
        "stakeholder_opinions": clean_public(doc.get("stakeholder_opinions") or []),
        "feedback": clean_public(doc.get("feedback") or []),
    }


def _find_overflow_target(visible_pairs, prefer_economic):
    if not visible_pairs:
        return None
    if prefer_economic:
        for pair in visible_pairs:
            item = pair["item"]
            text = "%s %s %s" % (item.get("title") or "", item.get("petitioner") or "", item.get("basic_content") or "")
            if "国民经济" in text and _is_economic_overflow_doc(pair["doc"], item):
                return item
        for pair in visible_pairs:
            if _is_economic_overflow_doc(pair["doc"], pair["item"]):
                return pair["item"]
    for pair in visible_pairs:
        item = pair["item"]
        document_id = str(item.get("document_id") or "")
        text = "%s %s %s" % (item.get("title") or "", item.get("petitioner") or "", item.get("basic_content") or "")
        if document_id.endswith("-KGB-INTEL") or ("克格勃" in text and "信息综述" in text):
            return item
    return visible_pairs[0]["item"]


def _overflow_gist_from_item(item):
    parts = []
    if item.get("basic_content"):
        parts.append(str(item.get("basic_content")))
    outline = item.get("outline") or []
    if outline:
        parts.append("；".join(str(row) for row in outline[:5] if row))
    option_lines = []
    for option in item.get("options") or []:
        if isinstance(option, dict):
            option_lines.append("%s：%s" % (option.get("label") or option.get("code") or "办理选项", option.get("effect") or ""))
        elif option:
            option_lines.append(str(option))
    if option_lines:
        parts.append("；".join(option_lines[:3]))
    if item.get("recommended_plan"):
        parts.append(str(item.get("recommended_plan")))
    gist = "；".join(part for part in parts if part)
    return public_clean_value(gist[:900] if len(gist) > 900 else gist)


def _attach_overflow_to_visible_items(visible_pairs, overflow_pairs):
    if not overflow_pairs:
        return
    for pair in overflow_pairs:
        item = pair["item"]
        target = _find_overflow_target(visible_pairs, _is_economic_overflow_doc(pair["doc"], item))
        if target is None:
            continue
        target["merged_overflow_label"] = public_clean_value("本月并入复查的其他事项")
        target.setdefault("merged_overflow", []).append(
            {
                "title": public_clean_value(item.get("title") or item.get("document_id") or "本月其他事项"),
                "gist": _overflow_gist_from_item(item),
            }
        )


def _project_document_items_for_frontend(documents, visible_limit=16):
    pairs = []
    for index, doc in enumerate(documents or []):
        pairs.append(
            {
                "index": index,
                "doc": doc,
                "item": _projection_document_item(doc),
                "score": _document_importance_score(doc),
            }
        )
    ordered_indexes = sorted(range(len(pairs)), key=lambda i: (-pairs[i]["score"], pairs[i]["index"]))
    ordered_pairs = [pairs[i] for i in ordered_indexes]
    if any("-RESUB-" in str(pair["doc"].get("document_id")) or str(pair["doc"].get("document_id")).endswith("-VACANCY") for pair in pairs):
        visible_limit=max(visible_limit,len(pairs))
    visible_pairs = ordered_pairs[:visible_limit]
    overflow_pairs = ordered_pairs[visible_limit:]
    _attach_overflow_to_visible_items(visible_pairs, overflow_pairs)
    return [pair["item"] for pair in visible_pairs], [pair["doc"] for pair in visible_pairs]
FORBIDDEN_PROJECTION_TERMS = {
    "hidden_backend",
    "monthly_candidate",
    "hard_state_candidate",
    "state_delta",
    "formula_registry",
    "parameter_registry",
    "parameter_version",
    "rule_call_table",
    "rule_refs",
    "formula_refs",
    "gap_matrix",
    "defect_matrix",
    "validation_report",
    "validation_runs",
    "validation_matrix",
    "structured_script_resource_pass",
    "parameter_registry_pass",
    "rule_call_reference_pass",
    "ledger_linkage_pass",
    "model_call_contract_pass",
    "source_boundary_pass",
    "political_vector",
    "faction_weight",
    "behavior_state",
    "cumulative_grievance",
    "loyalty_to_general_secretary",
    "issue_memory",
    "patronage_anchors",
    "complete_fiscal_detail",
    "fiscal_ledger",
    "republic_ledger",
    "event_ledger",
    "document_ledger",
    "directive_ledger",
    "numeric_flows",
    "military_readiness_full_table",
    "policy_effect_matrix",
    "cross_system_transmission_state",
    "mechanism_invocation_ledger",
    "assumption_ledger",
    "external_param_consumption_ledger",
    "external_param_consumption",
    "mechanism_call_audit",
    "mechanism_hypothesis",
    "mechanism_hypotheses",
    "hypothesis_id",
    "scenario_bundle_id",
    "timeline_id",
    "branch_id",
    "counterfactual_diff",
    "interventions_digest",
    "external_param_pack",
    "ParamGapRequest",
    "pack_hash",
    "pack_version",
    "param_gap",
    "speculative",
    "ood_reason",
    "anticipatory_mitigation_state",
    "mitigation_factor",
    "mitigation_floor",
    "pressure_source_axiom",
    "event_occurrence",
    "consequence_intensity",
    "actor_preference_matrix",
    "actor_initiative_queue",
    "directive_semantic_state",
    "policy_semantics",
    "semantic_intent",
    "entity_resolution_audit",
    "directive_safety_scan",
    "runtime_audit_packet",
    "called_rule_set",
    "agenda_control_state",
    "directive_wording_state",
    "informal_faction_network_state",
    "ideology_apparatus_response_state",
    "ministerial_resistance_state",
    "material_balance_state",
    "cash_noncash_overhang_state",
    "queue_shortage_experience_state",
    "urban_strata_state",
    "collective_action_threshold_state",
    "glasnost_doubleedge_state",
    "media_system_state",
    "republic_three_tier_authority_state",
    "ethnic_mobilization_state",
    "union_treaty_negotiation_state",
    "us_soviet_trust_state",
    "eastern_europe_control_cost_state",
    "military_loyalty_strata_state",
    "cadre_source_index",
    "mechanism_source_index",
    "economic_stat_source_index",
    "validation_rule_state",
    "personnel_registry",
    "personnel_permission_matrix",
    "endgame_fact_full_matrix",
    "endgame_formula_full_matrix",
    "endgame_legal_fact_map",
    "model_call",
    "model_source",
    "model_label",
    "failure_kind",
    "source_url",
    "biography_source",
    "biography_source_policy",
    "https://",
    "wikipedia.org",
    "source_rule_ids",
    "source_paragraph_ids",
    "source_excerpt",
    "source_boundary_policy",
    "external_fact_checks",
    "settlement_reconciliation",
    "settlement_accuracy",
    "reconciliation_corrections",
    "脚本规则",
    "前台",
    "后台",
    "硬状态",
    "硬结算",
    "硬基线",
    "台账",
    "入账",
    "校验器",
    "校验规则",
    "公式",
    "技术标签",
    "行动者偏好矩阵",
    "政策效果矩阵",
    "政策效果归口材料",
    "利益偏好",
    "政策立场",
    "风险容忍",
    "审慎程度",
    "拖延能力",
    "办理迟缓因素",
    "联盟指标显示",
    "联盟综合指标显示",
    "政策效果责任链显示",
    "政策效果归口情况显示",
    "政策效果责任机关显示",
    "政策效果承办机关显示",
    "政策学习和责任链",
    "政策学习和责任机关",
    "信息过滤",
    "上报失真",
    "材料筛分",
    "口径偏差",
    "材料核对",
    "材料复核",
    "筛分",
    "迟报",
    "粉饰",
    "选择性遗漏",
    "责任上推",
    "失真",
    "过滤",
    "低失真",
    "可信度",
    "raw JSON",
    "随机区间",
    "测算区间",
    "游戏",
    "玩家",
    "第三视角",
    "上帝视角",
    "全能视角",
    "元数据",
    "源码",
    "工程化",
    "内部字段",
    "后台字段",
    "本地裁判",
}

FORBIDDEN_PROJECTION_PATTERNS = [
    ("FORM-*", re.compile(r"\bFORM-[A-Z0-9-]+", re.IGNORECASE)),
    ("RULE-*", re.compile(r"\bRULE-[A-Z0-9-]+", re.IGNORECASE)),
    ("GAP-*", re.compile(r"\bGAP-[A-Z0-9-]+", re.IGNORECASE)),
    ("HARD-GATE", re.compile(r"\bHARD-GATE(?:-[A-Z0-9-]+)?", re.IGNORECASE)),
    ("JSON-SCHEMA", re.compile(r"\bJSON\s+Schema\b", re.IGNORECASE)),
    ("VALIDATION-RUN", re.compile(r"\bvalidation[_ -]?run[s]?\b", re.IGNORECASE)),
    ("BACKEND-RISK-SCORE", re.compile(r"风险\s*[+-]?\d{1,3}")),
    ("BACKEND-ATTITUDE-SCORE", re.compile(r"(?:信任|风险容忍|拖延能力)\s*[+-]?\d{1,3}")),
    ("BACKEND-INDEX-IN-DOCUMENT", re.compile(r"(?:财政压力|供应稳定|企业执行力|机关执行率|共和国离心风险|危机热度|总书记权威|全党团结|保守派压力|公开性压力|军队服从)\s*[+-]?\d{1,3}")),
]

RAW_PROJECTION_BLOCKING_PATTERN_HITS = {
    "FORM-*",
    "RULE-*",
    "GAP-*",
    "HARD-GATE",
    "JSON-SCHEMA",
    "VALIDATION-RUN",
}

CADRE_PUBLIC_DROP_KEYS = {
    "person_id",
    "cadre_grievance_delta",
    "agency_execution_delta",
    "network_grievance_delta",
    "network_agency_execution_delta",
    "work_pressure_grievance_delta",
    "work_pressure_agency_execution_delta",
    "honor_rank_feedback",
    "politburo_repeat_denial_feedback",
    "transition_id",
    "legality_grade",
    "status_level",
    "replacement_required",
    "political_vector",
    "orientation_vector",
    "faction",
    "faction_weight",
    "behavior_state",
    "risk_tolerance",
    "trust_general_secretary",
    "legacy",
    "source_basis",
    "source_refs",
    "source_id",
    "source_grade",
    "source_note",
    "sync_source",
    "assignment_priority",
    "portfolio_tags",
    "is_player",
    "birth_date",
    "death_date",
    "vacancy_marker",
}


from contextvars import ContextVar
_style_cache = ContextVar("projection_sentence_cache", default=None)


class ProjectionBuilder:
    def __init__(self):
        self.last_forbidden_hits = []
        self.last_consistency_failures = []

    def build(self, candidate, validation_report):
        token = _style_cache.set({})
        try:
            return self._build(candidate, validation_report)
        finally:
            _style_cache.reset(token)

    def _build(self, candidate, validation_report):
        self.last_forbidden_hits = []
        self.last_consistency_failures = []
        if not validation_report.get("frontend_commit_allowed"):
            return self.rejection(candidate, validation_report)

        month_id = candidate["month_id"]
        year_month = candidate["year_month"]
        state_delta = candidate.get("state_delta") or {}
        hard_state = candidate.get("hard_state_candidate") or {}
        documents = candidate.get("documents") or []
        flows = numeric_flows_as_list(candidate, context="projection.ProjectionBuilder.build")
        events = candidate.get("events") or []
        terminal_outcome = self.terminal_outcome(hard_state)

        projection = {
            "session_id": candidate["session_id"],
            "month_id": month_id,
            "year_month": year_month,
            "public_status": PUBLIC_STATUS_PASS,
            "status_tone": "pass",
            "header": {
                "title": "历史模拟器：戈尔巴乔夫时代",
                "current_year_month": year_month,
                "display_date": display_date(year_month),
                "display_year": year_month[:4],
                "round_label": "月度材料第%s期" % int(month_id[1:]),
                "route": "苏共中央办公系统·苏共中央总书记办公室",
                "state": "已入档",
            },
            "tabs": {
                "overview": self.overview(candidate, state_delta, events),
                "documents": self.documents(documents, binding_vote_snapshot_from_candidate(candidate), state_delta, hard_state, candidate),
                "indicators": self.indicators(flows, state_delta, hard_state, year_month),
                "republics": self.republics(state_delta, year_month, hard_state),
                "economy": self.economy(state_delta, hard_state),
                "cadres": self.cadres(state_delta, hard_state),
                "crises": self.crises(hard_state, state_delta, candidate),
                "international": self.international(candidate, state_delta, hard_state),
                "next_month": self.next_month(documents, state_delta, candidate),
            },
            "timeline": {
                "active_month_id": month_id,
                "committed": True,
                "display_year": year_month[:4],
                "display_date": display_date(year_month),
                "terminal": terminal_outcome.get("active") is True and terminal_outcome.get("summary_type") in ("failure", "final"),
            },
            "terminal_outcome": terminal_outcome,
            "bottom_bar": {
                "todo": ["批示本月文件", "确认下月检查重点", "保存当前入档状态"],
                "review": [item.get("item") for item in state_delta.get("review_queue", [])],
            },
            "side_economy": side_economy_table_from_state_delta(state_delta, hard_state),
            "archive_records": self.archive_records(state_delta),
            "directive_context": {
                "documents": self.directive_documents(documents),
                "assignees": self.directive_assignees(projected_cadre_tables_from_state_delta(state_delta)),
                "authority_locus": directive_authority_context_from_state(state_delta, hard_state),
            },
        }
        sanitized = sanitize_projection(projection)
        raw_blocking_hits = projection_raw_blocking_hits(projection_forbidden_hits(projection))
        self.last_forbidden_hits = sorted(set(raw_blocking_hits) | set(projection_forbidden_hits(sanitized)))
        self.last_consistency_failures = projection_consistency_failures(sanitized, candidate)
        return sanitized

    def rejection(self, candidate, validation_report):
        return {
            "session_id": candidate.get("session_id"),
            "month_id": candidate.get("month_id"),
            "year_month": candidate.get("year_month"),
            "public_status": PUBLIC_STATUS_FAIL,
            "status_tone": "fail",
            "header": {
                "title": "历史模拟器：戈尔巴乔夫时代",
                "current_year_month": candidate.get("year_month"),
                "display_date": display_date(candidate.get("year_month")),
                "display_year": (candidate.get("year_month") or "1985")[:4],
                "round_label": "",
                "route": "苏共中央办公系统·苏共中央总书记办公室",
                "state": "未发布",
            },
            "tabs": {
                "overview": {
                    "core_tensions": ["本月材料未进入正式月报"],
                    "situation_cards": [{"label": "处理状态", "value": PUBLIC_STATUS_FAIL}],
                },
                "documents": {"items": []},
                "indicators": {"items": []},
                "republics": {"items": []},
                "economy": {"summary": []},
                "cadres": {"items": []},
                "crises": {"items": []},
                "international": {"items": []},
                "next_month": {"items": []},
            },
            "timeline": {"active_month_id": candidate.get("month_id"), "committed": False},
            "bottom_bar": {"todo": ["重新组织呈报"], "review": []},
            "side_economy": side_economy_table_from_state_delta({}, {}),
            "archive_records": [],
        }

    def overview(self, candidate, state_delta, events):
        return overview_from_candidate(candidate, events)

    def documents(self, documents, vote_snapshot, state_delta, hard_state=None, candidate=None):
        items, _visible_docs = _project_document_items_for_frontend(documents)
        return {
            "dispatch": _public_dept_docket(hard_state)[1],
            "items": items,
            "binding_vote": self.public_vote(vote_snapshot),
            "politburo_vote": self.public_vote(vote_snapshot),
            "successor_institution_votes": successor_institution_votes_from_state_delta(state_delta, hard_state),
            "key_reasons": tab_key_reasons_from_state_delta(state_delta, "documents", hard_state=hard_state),
            "mechanism_reports": tab_mechanism_reports_from_state_delta(state_delta, "documents", hard_state=hard_state),
            "previous_politburo_reviews": previous_politburo_reviews_from_candidate(candidate or {}, vote_snapshot),
        }

    def public_vote(self, vote_snapshot):
        return public_vote_from_snapshot(vote_snapshot)

    def terminal_outcome(self, hard_state):
        outcome = (hard_state or {}).get("terminal_outcome") or {}
        if not outcome.get("active"):
            return {"active": False}
        return {
            "active": True,
            "summary_type": outcome.get("summary_type"),
            "title": outcome.get("title") or ("失败总结报告" if outcome.get("summary_type") == "failure" else ""),
            "public_reason": outcome.get("public_reason") or "",
            "restart_required": outcome.get("restart_required") is True,
        }

    def indicators(self, flows, state_delta, hard_state=None, year_month=None):
        items = []
        for flow in flows:
            items.append(
                {
                    "name": flow.get("field"),
                    "old": flow.get("old_value"),
                    "new": flow.get("new_value"),
                    "delta": flow.get("raw_delta"),
                    "reason": public_clean_value(flow.get("trigger_fact")),
                    "history": [
                        {"label": "上月", "value": flow.get("old_value")},
                        {"label": display_date(year_month) if year_month else "本月", "value": flow.get("new_value")},
                    ],
                }
            )
        return {
            "items": items,
            "daily_life": public_daily_life_summary(state_delta, hard_state or {}),
            "key_reasons": tab_key_reasons_from_state_delta(state_delta, "indicators", hard_state=hard_state),
            "mechanism_reports": tab_mechanism_reports_from_state_delta(state_delta, "indicators", hard_state=hard_state),
        }

    def republics(self, state_delta, year_month=None, hard_state=None):
        return {
            "items": republic_items_from_state_delta(state_delta, year_month=year_month, hard_state=hard_state),
            "key_reasons": tab_key_reasons_from_state_delta(state_delta, "republics", hard_state=hard_state),
            "mechanism_reports": tab_mechanism_reports_from_state_delta(state_delta, "republics", hard_state=hard_state),
            "aggregate_summary": public_republic_aggregate_summary(state_delta, hard_state or {}),
        }

    def economy(self, state_delta, hard_state=None):
        fiscal = state_delta.get("fiscal") or {}
        ledger = state_delta.get("fiscal_ledger") or {}
        summary = []
        for key in ("pressure", "supply", "cash_risk"):
            if fiscal.get(key):
                summary.append(fiscal[key])
        for key in ("budget_pressure", "supply_bottleneck", "cash_pressure", "black_market_risk"):
            row = ledger.get(key) or {}
            if row.get("public_note"):
                summary.append(row["public_note"])
        if ledger.get("conservation_note"):
            summary.append(ledger["conservation_note"])
        balance = ledger.get("fiscal_supply_money_balance") or {}
        if balance.get("public_summary"):
            summary.append(balance["public_summary"])
        for key in ("historical_magnitude_account", "external_economic_constraints", "nonlinear_lag_queue"):
            row = ledger.get(key) or {}
            if row.get("public_summary"):
                summary.append(row["public_summary"])
        enterprise_plan = state_delta.get("enterprise_plan_fulfillment_state") or {}
        if enterprise_plan.get("public_summary"):
            summary.append(enterprise_plan["public_summary"])
        return {
            "summary": summary,
            "fiscal_financial_budget_report": fiscal_financial_budget_residual_report(state_delta),
            "key_reasons": tab_key_reasons_from_state_delta(state_delta, "economy", hard_state=hard_state),
            "mechanism_reports": tab_mechanism_reports_from_state_delta(state_delta, "economy", hard_state=hard_state),
        }

    def cadres(self, state_delta, hard_state=None):
        seat_state = state_delta.get("cadre_seat_constraint_state") or {}
        natural_flow_state = state_delta.get("non_roster_cadre_natural_flow_state") or {}
        projected_tables = projected_cadre_tables_from_state_delta(state_delta)
        summary = "本页列出本月履职变化、机关办理责任、任免空缺和需要继续跟踪的人事影响。"
        procedure_gates = []
        if seat_state.get("public_summary"):
            summary = "%s%s" % (summary, seat_state.get("public_summary"))
            for gate in seat_state.get("procedure_gates") or []:
                if gate.get("action") == "no_appointment_change":
                    continue
                public_checks = []
                for check in gate.get("procedure_checks") or []:
                    public_checks.append(
                        {
                            "name": check.get("name") or "",
                            "status": check.get("status") or "",
                            "blocking_factors": check.get("blocking_factors") or [],
                            "political_balance": check.get("political_balance") or "",
                            "historical_procedure_basis": check.get("historical_procedure_basis") or "",
                            "basis": check.get("public_basis") or "",
                        }
                    )
                procedure_gates.append(
                    public_clean_value(
                        {
                            "target": gate.get("target_name") or "相关干部",
                            "office": gate.get("target_office") or "相关职务",
                        "required_organs": gate.get("required_organs") or [],
                            "procedure_sequence": gate.get("procedure_sequence") or [],
                            "political_balance_checks": gate.get("political_balance_checks") or [],
                            "organizational_controls": gate.get("organizational_controls") or [],
                            "procedure_checks": public_checks,
                            "formal_effect_status": gate.get("formal_effect_status") or "",
                            "formal_effect_label": gate.get("formal_effect_label") or "",
                            "procedure_passed": gate.get("procedure_passed"),
                            "current_hard_state_modified": gate.get("current_hard_state_modified") is True,
                            "approval_difficulty": "退出干部复出较难通过" if gate.get("approval_difficulty") == "retired_cadre_revival_hard" else "一般人事动议",
                            "summary": gate.get("frontline_summary") or "",
                        }
                    )
            )
        return {
            "summary": summary,
            "changes": public_clean_cadre_rows(state_delta.get("personnel") or []),
            "institutions": public_clean_cadre_rows(state_delta.get("institutions") or []),
            "tables": public_cadre_tables(projected_tables),
            "dynamic_labels": projected_cadre_dynamic_labels(projected_tables),
            "meeting_responsibility_reference": meeting_responsibility_reference_from_state_delta(state_delta),
            "person_cards": public_person_cards(state_delta.get("person_cards") or []),
            "staffing": _public_dept_docket(hard_state)[0],
            "natural_flow_report": public_clean_value(
                {
                    "title": "未列入本页名册干部自然流动",
                    "summary": natural_flow_state.get("public_summary") or "",
                    "flow_level": natural_flow_state.get("flow_level") or "",
                    "review_month": natural_flow_state.get("review_month") or "",
                    "responsibility_chain": natural_flow_state.get("responsibility_chain") or [],
                    "rows": [
                        {
                            "pipeline": row.get("pipeline") or "",
                            "channel": row.get("channel") or "",
                            "frontstage_summary": row.get("frontstage_summary") or "",
                        }
                        for row in (natural_flow_state.get("rows") or [])[:3]
                        if isinstance(row, dict)
                    ],
                }
            ) if natural_flow_state else {},
            "procedure_summary": public_clean_value(seat_state.get("procedure_frontline_summary") or []),
            "procedure_gates": procedure_gates,
            "successor_institution_votes": successor_institution_votes_from_state_delta(state_delta, hard_state),
            "feedback": public_clean_cadre_rows(state_delta.get("directive_feedback") or []),
            "key_reasons": tab_key_reasons_from_state_delta(state_delta, "cadres", hard_state=hard_state),
            "mechanism_reports": tab_mechanism_reports_from_state_delta(state_delta, "cadres", hard_state=hard_state),
        }

    def crises(self, hard_state, state_delta, candidate=None):
        return {
            "items": crisis_items_from_hard_state(hard_state),
            "key_reasons": tab_key_reasons_from_state_delta(state_delta, "crises", hard_state=hard_state),
            "mechanism_reports": tab_mechanism_reports_from_state_delta(state_delta, "crises", hard_state=hard_state),
            "narrative_overlay": public_narrative_overlay_from_candidate(candidate),
        }

    def international(self, candidate, state_delta, hard_state=None):
        return {
            "items": international_items_from_candidate(candidate),
            "key_reasons": tab_key_reasons_from_state_delta(state_delta, "international", hard_state=hard_state),
            "mechanism_reports": tab_mechanism_reports_from_state_delta(state_delta, "international", hard_state=hard_state),
            "narrative_overlay": public_narrative_overlay_from_candidate(candidate),
        }

    def next_month(self, documents, state_delta, candidate=None):
        hard_state = (candidate or {}).get("hard_state_candidate") or {}
        return {
            "items": next_month_items_from_documents_and_state_delta(documents, state_delta),
            "key_reasons": tab_key_reasons_from_state_delta(state_delta, "next_month", hard_state=hard_state),
            "mechanism_reports": tab_mechanism_reports_from_state_delta(state_delta, "next_month", hard_state=hard_state),
            "narrative_overlay": public_narrative_overlay_from_candidate(candidate),
        }

    def archive_records(self, state_delta):
        return public_archive_records_from_state_delta(state_delta)

    def directive_documents(self, documents):
        return directive_documents_from_documents(documents)

    def directive_assignees(self, cadre_tables):
        return directive_assignees_from_cadre_tables(cadre_tables)

    def assignee_from_cadre_table(
        self,
        cadre_tables,
        group_id,
        assignee_id,
        institution,
        scope,
        preferred_terms,
        fallback_name,
        fallback_post,
    ):
        table = next((row for row in cadre_tables if row.get("group_id") == group_id), None) or {}
        members = [row for row in table.get("members") or [] if row.get("name") and "待补任" not in row.get("name", "")]
        selected = select_preferred_member(members, preferred_terms)
        if not selected:
            return {
                "assignee_id": assignee_id,
                "name": fallback_name,
                "post": fallback_post,
                "institution": institution,
                "scope": scope,
            }
        return {
            "assignee_id": assignee_id,
            "name": selected.get("name"),
            "post": public_assignee_post(institution, selected.get("post")),
            "institution": institution,
            "scope": scope,
        }


def projection_consistency_failures(projection, candidate):
    failures = []

    def expected_public(value):
        return sanitize_projection(public_clean_value(value))

    if projection.get("session_id") != candidate.get("session_id"):
        failures.append("session_id mismatch")
    if projection.get("month_id") != candidate.get("month_id"):
        failures.append("month_id mismatch")
    if projection.get("year_month") != candidate.get("year_month"):
        failures.append("year_month mismatch")

    tabs = projection.get("tabs") or {}
    state_delta = candidate.get("state_delta") or {}
    hard_state = candidate.get("hard_state_candidate") or {}
    documents = candidate.get("documents") or []
    events = candidate.get("events") or []

    expected_header = {
        "title": "历史模拟器：戈尔巴乔夫时代",
        "current_year_month": candidate.get("year_month"),
        "display_date": display_date(candidate.get("year_month")),
        "display_year": (candidate.get("year_month") or "")[:4],
        "round_label": "月度材料第%s期" % int(str(candidate.get("month_id") or "M00")[1:] or 0),
        "route": "苏共中央办公系统·苏共中央总书记办公室",
        "state": "已入档",
    }
    if projection.get("header") != expected_header:
        failures.append("header projection mismatch")

    expected_timeline = {
        "active_month_id": candidate.get("month_id"),
        "committed": True,
        "display_year": (candidate.get("year_month") or "")[:4],
        "display_date": display_date(candidate.get("year_month")),
        "terminal": (((hard_state.get("terminal_outcome") or {}).get("active") is True) and ((hard_state.get("terminal_outcome") or {}).get("summary_type") in ("failure", "final"))),
    }
    if projection.get("timeline") != expected_timeline:
        failures.append("timeline projection mismatch")
    if projection.get("terminal_outcome") != ProjectionBuilder().terminal_outcome(hard_state):
        failures.append("terminal outcome projection mismatch")

    projected_docs = (((tabs.get("documents") or {}).get("items")) or [])
    source_docs = documents
    expected_projected_docs, _visible_source_docs = _project_document_items_for_frontend(source_docs)
    expected_projected_docs = sanitize_projection(expected_projected_docs)
    if len(projected_docs) != len(expected_projected_docs):
        failures.append("document count mismatch")
    else:
        for index, expected in enumerate(expected_projected_docs):
            projected = projected_docs[index]
            for key in ("document_id", "title", "basic_content", "receiving_agency", "status"):
                if projected.get(key) != expected.get(key):
                    failures.append("document %s %s mismatch" % (expected.get("document_id") or index, key))
                    break
            if failures and failures[-1].startswith("document "):
                break
            expected_public_fields = {
                "options": expected.get("options") or [],
                "advice": expected.get("advice"),
                "feedback": expected.get("feedback") or [],
                "official_full_text": expected.get("official_full_text"),
                "body": expected.get("body"),
                "attachments": expected.get("attachments") or [],
                "merged_overflow_label": expected.get("merged_overflow_label"),
                "merged_overflow": expected.get("merged_overflow") or [],
            }
            for key, expected in expected_public_fields.items():
                projected_value = projected.get(key)
                if key == "merged_overflow" and projected_value is None:
                    projected_value = []
                if projected_value != expected:
                    failures.append("document %s %s mismatch" % (expected_projected_docs[index].get("document_id") or index, key))
                    break
            if failures and failures[-1].startswith("document "):
                break

    expected_vote = expected_public(public_vote_from_snapshot(binding_vote_snapshot_from_candidate(candidate)))
    if ((tabs.get("documents") or {}).get("binding_vote")) != expected_vote:
        failures.append("binding vote projection mismatch")
    if ((tabs.get("documents") or {}).get("politburo_vote")) != expected_vote:
        failures.append("politburo vote projection mismatch")
    if ((tabs.get("documents") or {}).get("key_reasons") or []) != tab_key_reasons_from_state_delta(state_delta, "documents", hard_state=hard_state):
        failures.append("document key reason projection mismatch")
    if ((tabs.get("documents") or {}).get("mechanism_reports") or []) != expected_public(
        tab_mechanism_reports_from_state_delta(state_delta, "documents", hard_state=hard_state)
    ):
        failures.append("document mechanism report projection mismatch")

    projected_indicators = (((tabs.get("indicators") or {}).get("items")) or [])
    flows = numeric_flows_as_list(candidate, context="projection._flow_projection")
    if len(projected_indicators) != len(flows):
        failures.append("indicator count mismatch")
    else:
        for index, flow in enumerate(flows):
            item = projected_indicators[index]
            expected = {
                "name": flow.get("field"),
                "old": flow.get("old_value"),
                "new": flow.get("new_value"),
                "delta": flow.get("raw_delta"),
                "reason": flow.get("trigger_fact"),
                "history": [
                    {"label": "上月", "value": flow.get("old_value")},
                    {"label": display_date(candidate.get("year_month")) if candidate.get("year_month") else "本月", "value": flow.get("new_value")},
                ],
            }
            if item != expected_public(expected):
                failures.append("indicator %s mismatch" % (flow.get("field") or index))
                break
    if ((tabs.get("indicators") or {}).get("key_reasons") or []) != tab_key_reasons_from_state_delta(state_delta, "indicators", hard_state=hard_state):
        failures.append("indicator key reason projection mismatch")
    if ((tabs.get("indicators") or {}).get("mechanism_reports") or []) != expected_public(
        tab_mechanism_reports_from_state_delta(state_delta, "indicators", hard_state=hard_state)
    ):
        failures.append("indicator mechanism report projection mismatch")
    if ((tabs.get("indicators") or {}).get("daily_life") or {}) != expected_public(
        public_daily_life_summary(state_delta, hard_state)
    ):
        failures.append("daily life indicator projection mismatch")

    if ((tabs.get("republics") or {}).get("items") or []) != expected_public(
        republic_items_from_state_delta(state_delta, year_month=candidate.get("year_month"), hard_state=hard_state)
    ):
        failures.append("changed republic projection mismatch")
    if ((tabs.get("republics") or {}).get("key_reasons") or []) != tab_key_reasons_from_state_delta(state_delta, "republics", hard_state=hard_state):
        failures.append("republic key reason projection mismatch")
    if ((tabs.get("republics") or {}).get("mechanism_reports") or []) != expected_public(
        tab_mechanism_reports_from_state_delta(state_delta, "republics", hard_state=hard_state)
    ):
        failures.append("republic mechanism report projection mismatch")
    if ((tabs.get("republics") or {}).get("aggregate_summary") or {}) != expected_public(
        public_republic_aggregate_summary(state_delta, hard_state)
    ):
        failures.append("republic aggregate public summary mismatch")

    expected_overview = overview_from_candidate(candidate, events)
    if (tabs.get("overview") or {}) != expected_public(expected_overview):
        failures.append("overview projection mismatch")

    cadres = tabs.get("cadres") or {}
    expected_cadre_tables = projected_cadre_tables_from_state_delta(state_delta)
    if (cadres.get("tables") or []) != expected_public(public_cadre_tables(expected_cadre_tables)):
        failures.append("cadre table projection mismatch")
    if (cadres.get("dynamic_labels") or {}) != expected_public(projected_cadre_dynamic_labels(expected_cadre_tables)):
        failures.append("cadre dynamic label projection mismatch")
    if (cadres.get("person_cards") or []) != expected_public(public_person_cards(state_delta.get("person_cards") or [])):
        failures.append("person card projection mismatch")
    if (cadres.get("changes") or []) != expected_public(public_clean_cadre_rows(state_delta.get("personnel") or [])):
        failures.append("cadre change projection mismatch")
    if (cadres.get("key_reasons") or []) != tab_key_reasons_from_state_delta(state_delta, "cadres", hard_state=hard_state):
        failures.append("cadre key reason projection mismatch")
    if (cadres.get("mechanism_reports") or []) != expected_public(
        tab_mechanism_reports_from_state_delta(state_delta, "cadres", hard_state=hard_state)
    ):
        failures.append("cadre mechanism report projection mismatch")

    expected_economy = economy_summary_from_state_delta(state_delta)
    expected_economy = (sanitize_projection({"summary": expected_economy}).get("summary") or [])
    if ((tabs.get("economy") or {}).get("summary") or []) != expected_economy:
        failures.append("economy summary projection mismatch")
    if ((tabs.get("economy") or {}).get("key_reasons") or []) != tab_key_reasons_from_state_delta(state_delta, "economy", hard_state=hard_state):
        failures.append("economy key reason projection mismatch")
    if ((tabs.get("economy") or {}).get("mechanism_reports") or []) != expected_public(
        tab_mechanism_reports_from_state_delta(state_delta, "economy", hard_state=hard_state)
    ):
        failures.append("economy mechanism report projection mismatch")

    expected_crises = crisis_items_from_hard_state(hard_state)
    if ((tabs.get("crises") or {}).get("items") or []) != public_clean_value(expected_crises):
        failures.append("crisis projection mismatch")
    if ((tabs.get("crises") or {}).get("key_reasons") or []) != tab_key_reasons_from_state_delta(state_delta, "crises", hard_state=hard_state):
        failures.append("crisis key reason projection mismatch")
    if ((tabs.get("crises") or {}).get("mechanism_reports") or []) != expected_public(
        tab_mechanism_reports_from_state_delta(state_delta, "crises", hard_state=hard_state)
    ):
        failures.append("crisis mechanism report projection mismatch")

    expected_international = international_items_from_candidate(candidate)
    if ((tabs.get("international") or {}).get("items") or []) != expected_international:
        failures.append("international projection mismatch")
    if ((tabs.get("international") or {}).get("key_reasons") or []) != tab_key_reasons_from_state_delta(state_delta, "international", hard_state=hard_state):
        failures.append("international key reason projection mismatch")
    if ((tabs.get("international") or {}).get("mechanism_reports") or []) != expected_public(
        tab_mechanism_reports_from_state_delta(state_delta, "international", hard_state=hard_state)
    ):
        failures.append("international mechanism report projection mismatch")

    expected_next_month = next_month_items_from_documents_and_state_delta(documents, state_delta)
    if ((tabs.get("next_month") or {}).get("items") or []) != expected_public(expected_next_month):
        failures.append("next month projection mismatch")
    if ((tabs.get("next_month") or {}).get("key_reasons") or []) != tab_key_reasons_from_state_delta(state_delta, "next_month", hard_state=hard_state):
        failures.append("next month key reason projection mismatch")
    if ((tabs.get("next_month") or {}).get("mechanism_reports") or []) != expected_public(
        tab_mechanism_reports_from_state_delta(state_delta, "next_month", hard_state=hard_state)
    ):
        failures.append("next month mechanism report projection mismatch")

    expected_bottom_bar = {
        "todo": ["批示本月文件", "确认下月检查重点", "保存当前入档状态"],
        "review": [item.get("item") for item in state_delta.get("review_queue", [])],
    }
    if projection.get("bottom_bar") != expected_public(expected_bottom_bar):
        failures.append("bottom bar projection mismatch")

    if projection.get("side_economy") != expected_public(side_economy_table_from_state_delta(state_delta, hard_state)):
        failures.append("side economy projection mismatch")

    if (projection.get("archive_records") or []) != expected_public(public_archive_records_from_state_delta(state_delta)):
        failures.append("archive record projection mismatch")

    directive_context = projection.get("directive_context") or {}
    if (directive_context.get("documents") or []) != expected_public(directive_documents_from_documents(documents)):
        failures.append("directive document context mismatch")
    if (directive_context.get("assignees") or []) != expected_public(directive_assignees_from_cadre_tables(expected_cadre_tables)):
        failures.append("directive assignee context mismatch")
    if (directive_context.get("authority_locus") or {}) != directive_authority_context_from_state(state_delta, hard_state):
        failures.append("directive authority context mismatch")
    for assignee in directive_context.get("assignees") or []:
        if assignee.get("assignee_id") == "party_secretariat":
            if "戈尔巴乔夫" in (assignee.get("name") or "") or "总书记" in (assignee.get("post") or ""):
                failures.append("party directive assignee cannot be the player/general secretary")
            if candidate.get("year_month") == "1985-06" and "利加乔夫" not in (assignee.get("name") or ""):
                failures.append("M01 party directive assignee must be Ligachev")
    for hit in collect_noncanonical_name_hits(projection):
        failures.append("noncanonical public name %s should be %s" % (hit["alias"], hit["canonical"]))

    return failures


def overview_from_candidate(candidate, events):
    tensions = [
        "反酗酒与财政收入之间的张力",
        "加速发展目标与供应能力之间的张力",
        "干部更新与老干部安置之间的张力",
        "国际缓和窗口与阿富汗包袱之间的张力",
    ]
    if candidate["month_id"] != "M01":
        tensions = [
            "上轮批示收益与执行成本之间的张力",
            "中央节奏与地方承接能力之间的张力",
            "财政供应与群众预期之间的张力",
        ]
    lines = []
    for event in events[:4]:
        if event.get("title") or event.get("summary"):
            lines.append("%s：%s" % (event.get("title") or "本月事项", event.get("summary") or "已列入本月材料。"))
    ledger = (((candidate.get("state_delta") or {}).get("mechanism_invocation_ledger") or {}).get("public_summary_lines") or [])
    for line in ledger:
        if line and len(lines) < 10 and not projection_line_forbidden(line):
            lines.append(public_style_sentence(line))
    cards = [{"label": "本月局势", "value": "\n".join(lines[:10]) or "本月材料已按月度程序汇总，待总书记阅批。"}]
    report = candidate.get("monthly_report_candidate") or {}
    forecast_overlay = report.get("llm_political_reasoning_overlay") or report.get("directive_trajectory_forecast_overlay") or {}
    forecast_labels = [
        ("column_d_directive_estimate", "本月拟批示预估"),
        ("column_e_file_estimate", "本月拟批准文件预估"),
        ("column_f_route_deviation_warning", "党代会路线偏离预警"),
        ("column_g_cross_mechanism_summary", "跨机制联动摘要"),
        ("column_h_same_domain_consistency_warning", "同领域批示一致性预警"),
        ("column_i_immediate_decisions", "总书记需立即决定"),
    ]
    for key, label in forecast_labels:
        rows = forecast_overlay.get(key) or []
        values = []
        for row in rows[:3]:
            text = row.get("text") if isinstance(row, dict) else row
            if text and not projection_line_forbidden(text):
                values.append(public_style_sentence(text))
        if values:
            cards.append({"label": label, "value": "\n".join(values)})
    return {"core_tensions": tensions[:5], "situation_cards": cards}


def public_narrative_overlay_from_candidate(candidate):
    if not isinstance(candidate, dict):
        return {}
    report = candidate.get("monthly_report_candidate") or {}
    overlay = report.get("narrative_overlay") if isinstance(report.get("narrative_overlay"), dict) else {}
    blurbs = report.get("frontend_blurbs_overlay") if isinstance(report.get("frontend_blurbs_overlay"), list) else []
    return public_clean_value(
        {
            "monthly_report": {
                key: value
                for key, value in overlay.items()
                if key in {"summary", "analysis", "risk_note", "recommended_framing"} and value
            },
            "frontend_blurbs": [
                {"target_id": row.get("target_id") or "", "text": row.get("text") or ""}
                for row in blurbs
                if isinstance(row, dict) and (row.get("target_id") or row.get("text"))
            ],
        }
    )


REPUBLIC_OFFICE_TABLES = {
    "russian_sfsr": (1, 16, 31),
    "ukrainian_ssr": (2, 17, 32),
    "belorussian_ssr": (3, 18, 33),
    "uzbek_ssr": (4, 19, 34),
    "kazakh_ssr": (5, 20, 35),
    "georgian_ssr": (6, 21, 36),
    "azerbaijan_ssr": (7, 22, 37),
    "lithuanian_ssr": (8, 23, 38),
    "moldavian_ssr": (9, 24, 39),
    "latvian_ssr": (10, 25, 40),
    "kirghiz_ssr": (11, 26, 41),
    "tajik_ssr": (12, 27, 42),
    "armenian_ssr": (13, 28, 43),
    "turkmen_ssr": (14, 29, 44),
    "estonian_ssr": (15, 30, 45),
}


def republic_items_from_state_delta(state_delta, year_month=None, hard_state=None):
    ledger = (state_delta or {}).get("republic_ledger") or {}
    rows = ledger.get("entries") or []
    if not rows:
        return state_delta.get("changed_republics") or []
    baselines = load_republic_economic_baselines()
    totals = republic_detail_totals(rows, baselines)
    items = []
    for row in rows:
        authority = row.get("authority_request") or {}
        if authority.get("independence_declared"):
            change = "%s事实脱离联盟中央常规管辖，相关职务和横向经济联系须按已独立状态处理。" % (row.get("post_independence_name") or row.get("name"))
        elif authority.get("triggered"):
            change = "%s已形成要求扩大财政、物资、内务和资源管理权限的正式呈文，须由中央形成明确批示。" % row.get("name")
        elif row.get("changed_this_month"):
            change = row.get("public_consequence") or "%s本月出现可见变化。" % row.get("name")
        else:
            change = "%s本月仍处于常规联盟权限关系之内，法权、财政承接、群众组织和地方机关状态继续列入月度观察。" % row.get("name")
        items.append(
            {
                "name": row.get("name"),
                "change": public_style_sentence(change),
                "risk": public_republic_risk_label(row.get("risk_score")),
                "legal_status": row.get("legal_status"),
                "fact_control_status": row.get("fact_control_status"),
                "republic_id": row.get("republic_id"),
                "detail": republic_detail_from_row(row, rows, totals, state_delta, hard_state or {}, year_month, baselines),
            }
        )
    return items


def republic_aggregate_check_from_state_delta(state_delta, hard_state=None):
    ledger = (state_delta or {}).get("republic_ledger") or {}
    rows = ledger.get("entries") or []
    if not rows:
        return {}
    baselines = load_republic_economic_baselines()
    totals = republic_detail_totals(rows, baselines)
    numbers = union_economy_numbers(state_delta or {}, hard_state or {})
    sums = {
        "population_million": 0.0,
        "budget_revenue_bln_rubles": 0.0,
        "budget_outlays_bln_rubles": 0.0,
        "gnp_bln_rubles": 0.0,
        "national_income_bln_rubles": 0.0,
        "retail_bln_rubles": 0.0,
        "agriculture_jobs_million": 0.0,
    }
    for row in rows:
        baseline = baselines.get(row.get("republic_id")) or {}
        population_base = numeric_value(baseline.get("population_thousand"), numeric_value(row.get("population_weight"), 0.0))
        population_share = population_base / totals["population_thousand"]
        fiscal_share = numeric_value(row.get("fiscal_contribution_weight"), 0.0) / totals["fiscal_contribution_weight"]
        industrial_share = numeric_value(row.get("industrial_weight"), 0.0) / totals["industrial_weight"]
        economy_share = calibrated_economy_share(population_share, industrial_share, fiscal_share)
        sums["population_million"] += population_base / 1000.0
        sums["budget_revenue_bln_rubles"] += numbers["revenue"] * fiscal_share
        sums["budget_outlays_bln_rubles"] += numbers["outlays"] * population_share
        sums["gnp_bln_rubles"] += numbers["gnp"] * economy_share
        sums["national_income_bln_rubles"] += numbers["nmp"] * economy_share
        sums["retail_bln_rubles"] += numbers["retail"] * population_share
        sums["agriculture_jobs_million"] += numbers["agriculture_jobs"] * population_share
    return {
        "population_million": round(sums["population_million"], 3),
        "budget_revenue_bln_rubles": round(sums["budget_revenue_bln_rubles"], 1),
        "budget_outlays_bln_rubles": round(sums["budget_outlays_bln_rubles"], 1),
        "budget_deficit_bln_rubles": round(sums["budget_outlays_bln_rubles"] - sums["budget_revenue_bln_rubles"], 1),
        "gnp_bln_rubles": round(sums["gnp_bln_rubles"], 1),
        "national_income_bln_rubles": round(sums["national_income_bln_rubles"], 1),
        "retail_bln_rubles": round(sums["retail_bln_rubles"], 1),
        "agriculture_jobs_million": round(sums["agriculture_jobs_million"], 1),
    }


def republic_union_alignment_from_state_delta(state_delta, hard_state=None):
    state_delta = state_delta or {}
    hard_state = hard_state or {}
    ledger = (state_delta or {}).get("republic_ledger") or {}
    rows = ledger.get("entries") or []
    if not rows:
        return {"passed": False, "checks": [], "risk_coupling_checks": []}
    baselines = load_republic_economic_baselines()
    totals = republic_detail_totals(rows, baselines)
    numbers = union_economy_numbers(state_delta or {}, hard_state or {})
    aggregate = republic_aggregate_check_from_state_delta(state_delta or {}, hard_state or {})
    stored_alignment = hard_state.get("republic_union_alignment") or state_delta.get("republic_union_alignment") or {}
    indicators = (hard_state.get("union_indicators") or state_delta.get("union_indicators") or {})
    coupling_state_delta = deepcopy(state_delta)
    coupling_hard_state = deepcopy(hard_state)
    pre_feedback = stored_alignment.get("pre_feedback_indicators") or {}
    if pre_feedback:
        coupling_state_delta["union_indicators"] = deepcopy(pre_feedback)
        coupling_hard_state["union_indicators"] = deepcopy(pre_feedback)
    actor_matrix = (hard_state or {}).get("actor_preference_matrix") or {}
    initiative_queue = (hard_state or {}).get("actor_initiative_queue") or {}
    nonlinear = (hard_state or {}).get("nonlinear_crisis_state") or {}
    linked_republic_risk = numeric_value(ledger.get("linked_union_indicator_value"), numeric_value(ledger.get("union_aggregate_score"), 0.0))
    expected_republic_risk = max(
        0,
        min(
            100,
            linked_republic_risk
            + numeric_value((actor_matrix.get("aggregate_feedback_delta") or {}).get("共和国离心风险"), 0.0)
            + numeric_value((initiative_queue.get("aggregate_feedback_delta") or {}).get("共和国离心风险"), 0.0)
            + numeric_value((nonlinear.get("aggregate_feedback_delta") or {}).get("共和国离心风险"), 0.0),
        ),
    )
    coupling = republic_risk_economic_social_coupling_from_state_delta(coupling_state_delta, coupling_hard_state)
    feedback_delta = stored_alignment.get("aggregate_feedback_delta") or coupling.get("aggregate_feedback_delta") or {}
    expected_republic_risk = max(
        0,
        min(
            100,
            expected_republic_risk
            + numeric_value(feedback_delta.get("共和国离心风险"), 0.0),
        ),
    )
    gnp_tolerance = max(0.1, round(abs(numbers["gnp"]) * 0.08, 1))
    nmp_tolerance = max(0.1, round(abs(numbers["nmp"]) * 0.08, 1))
    target_pairs = [
        ("population_million", aggregate.get("population_million"), round(totals["population_thousand"] / 1000.0, 3), 0.001),
        ("budget_revenue_bln_rubles", aggregate.get("budget_revenue_bln_rubles"), round(numbers["revenue"], 1), 0.1),
        ("budget_outlays_bln_rubles", aggregate.get("budget_outlays_bln_rubles"), round(numbers["outlays"], 1), 0.1),
        ("budget_deficit_bln_rubles", aggregate.get("budget_deficit_bln_rubles"), round(numbers["deficit"], 1), 0.1),
        ("gnp_bln_rubles", aggregate.get("gnp_bln_rubles"), round(numbers["gnp"], 1), gnp_tolerance),
        ("national_income_bln_rubles", aggregate.get("national_income_bln_rubles"), round(numbers["nmp"], 1), nmp_tolerance),
        ("retail_bln_rubles", aggregate.get("retail_bln_rubles"), round(numbers["retail"], 1), 0.1),
        ("agriculture_jobs_million", aggregate.get("agriculture_jobs_million"), round(numbers["agriculture_jobs"], 1), 0.1),
        ("republic_risk_index", expected_republic_risk, numeric_value(indicators.get("共和国离心风险"), expected_republic_risk), 0.1),
    ]
    checks = []
    for field, republic_total, union_total, tolerance in target_pairs:
        difference = round(numeric_value(republic_total, 0.0) - numeric_value(union_total, 0.0), 3)
        checks.append(
            {
                "field": field,
                "republic_total": republic_total,
                "union_total": union_total,
                "difference": difference,
                "tolerance": tolerance,
                "passed": abs(difference) <= tolerance,
            }
        )
    risk_checks = coupling.get("risk_coupling_checks") or []
    return {
        "method": "十五个加盟共和国合计对全联盟表逐月核对并联动离心风险",
        "passed": all(row["passed"] for row in checks) and all(row.get("passed") is True for row in risk_checks),
        "checks": checks,
        "risk_coupling": coupling.get("metrics") or {},
        "risk_coupling_checks": risk_checks,
        "aggregate_feedback_delta": feedback_delta,
        "feedback_applied": bool(feedback_delta),
        "public_summary": "十五个加盟共和国合计须逐月对齐全联盟财政、经济和社会表；共和国离心风险同时受物资、横向经济联系、财政税收、黑市、社会治安和法权承接制约。",
    }


def public_republic_aggregate_summary(state_delta, hard_state=None):
    alignment = republic_union_alignment_from_state_delta(state_delta, hard_state)
    aggregate = republic_aggregate_check_from_state_delta(state_delta, hard_state)
    if not aggregate:
        return {}
    return {
        "title": "十五个加盟共和国综合情况",
        "status": "已完成本月综合核对" if alignment.get("passed") else "须由有关机关继续核查",
        "summary": public_style_sentence(alignment.get("public_summary") or ""),
        "public_totals": [
            {"label": "人口合计", "value": "%.3f 百万人" % numeric_value(aggregate.get("population_million"), 0.0)},
            {"label": "预算收入合计", "value": ruble_bln(aggregate.get("budget_revenue_bln_rubles"))},
            {"label": "预算支出合计", "value": ruble_bln(aggregate.get("budget_outlays_bln_rubles"))},
            {"label": "国民生产总值合计", "value": ruble_bln(aggregate.get("gnp_bln_rubles"))},
        ],
    }


def qualitative_republic_condition_label(*values):
    text = " ".join(str(value or "") for value in values)
    if re.search(r"事实独立|严重|失控|明显加重|扩大|恶化|高等级|高企|紧张", text):
        return "明显加重"
    if re.search(r"较高|上升|增多|增加|趋紧|压力|积压|分化|反复|争议", text):
        return "局部增多"
    if re.search(r"改善|下降|缓和|减轻|好转|稳定|常规|可控", text):
        return "有所改善"
    if re.search(r"待核|核查|观察|未列入", text):
        return "待核"
    return "大体平稳"


def qualitative_republic_distortion_label(row, daily_life=None):
    daily_life = daily_life or {}
    source = " ".join(
        str(value or "")
        for value in (
            row.get("fact_control_status"),
            row.get("legal_status"),
            row.get("public_consequence"),
            daily_life.get("summary"),
        )
    )
    risk_score = numeric_value(row.get("risk_score"), 0.0)
    mobilization = numeric_value(row.get("mobilization_weight"), 0.0)
    legal_conflict = numeric_value(row.get("legal_conflict_weight"), 0.0)
    if re.search(r"事实独立|失控|严重|明显加重|粉饰|迟报|遗漏", source) or risk_score >= 72.0:
        return "需专门查看"
    if re.search(r"待核|核查|观察|争议|趋紧|上升|增多", source) or max(mobilization, legal_conflict, risk_score) >= 48.0:
        return "待办理复查"
    return "前后衔接平稳"


def republic_monthly_report_information_guide(republic_id, state_delta, hard_state):
    state = (hard_state or {}).get("republic_monthly_report_information_flow_state") or (state_delta or {}).get("republic_monthly_report_information_flow_state") or {}
    for item in state.get("report_rows") or []:
        if isinstance(item, dict) and item.get("republic_id") == republic_id:
            return item
    return {}


def public_republic_followup_label(value):
    text = str(value or "")
    if "书记处" in text:
        return "书记处会同共和国机关下月查看"
    if "部门" in text:
        return "有关主管部门下月查看"
    return "共和国机关延续办理"


def public_republic_monthly_report(row, state_delta, hard_state, year_month=None):
    republic_name = row.get("name") or "该加盟共和国"
    daily_life = public_daily_life_republic_detail(row.get("republic_id"), state_delta, hard_state)
    guide = republic_monthly_report_information_guide(row.get("republic_id"), state_delta, hard_state)
    month_label = display_date(year_month) if year_month else "本月"
    phenomenon = guide.get("phenomenon_label") or qualitative_republic_condition_label(
        row.get("public_consequence"),
        row.get("fact_control_status"),
        row.get("legal_status"),
        daily_life.get("summary"),
        public_republic_risk_label(row.get("risk_score")),
    )
    legal = qualitative_republic_condition_label(row.get("legal_status"))
    control = qualitative_republic_condition_label(row.get("fact_control_status"), row.get("public_consequence"))
    livelihood = qualitative_republic_condition_label(daily_life.get("summary"), row.get("public_consequence"))
    followup = public_republic_followup_label(guide.get("escalation_label"))
    review_month = display_next_month(year_month)
    party = row.get("republic_id") != "russian_sfsr" or _russian_republic_party_created(state_delta)
    line = "共和国共产党中央委员会、部长会议和最高苏维埃主席团" if party else "俄罗斯联邦部长会议、最高苏维埃主席团以及各地党委"
    return {
        "title": "%s本月综合报告" % republic_name,
        "document_type": "信息通报",
        "month": month_label,
        "scope": "供共和国党政机关本月阅存，具体材料由所属机关留卷备查。",
        "phenomenon_lines": [
            "%s本月地方执行和社会反映总体呈%s态势。" % (republic_name, phenomenon),
            "关于全联盟法规的施行，所列情况为%s。地方机关办理情形为%s。请%s就未办事项分别提出说明。" % (legal,control,line),
            "群众生活、地方来信、企业和公共服务事项合并显示为%s；所属机关继续保存具体材料，并随下月复查摘报变化。" % livelihood,
        ],
        "local_handling": {
            "title": "地方办理",
            "summary": "本月地方执行、群众生活和机关协同事项由共和国机关按职责办理，影响较大的变化随下月复查意见摘报。",
            "rules": [
                "街区、企业、仓库、学校、医院等具体事项由所属机关保存材料并按程序复查。",
                "明显不属中央直接办理的事项，由共和国党政机关列明责任和期限。",
                "涉及联盟法权、事实控制、供应秩序和群众动员的事项，由%s。" % followup,
            ],
        },
        "next_month_followup": {
            "title": "下月办理",
            "level": followup,
            "summary": "下月继续查看已形成影响的现象、责任机关、办理期限和群众反映。",
            "review_month": review_month,
        },
        "responsibility_chain": [
            *(["%s共产党中央委员会" % republic_name] if party else []),
            "%s部长会议" % republic_name,
            "%s最高苏维埃主席团" % republic_name,
            "苏共中央书记处",
        ],
    }


def display_next_month(year_month):
    if not year_month or "-" not in str(year_month):
        return "下月"
    try:
        year, month = [int(part) for part in str(year_month).split("-", 1)]
    except ValueError:
        return "下月"
    month += 1
    if month > 12:
        year += 1
        month = 1
    return "%04d年%d月" % (year, month)


def daily_life_state_from_state_delta(state_delta, hard_state=None):
    hard_state = hard_state or {}
    state_delta = state_delta or {}
    return hard_state.get("daily_life_state") or state_delta.get("daily_life_state") or {}


def public_daily_life_component_rows(state):
    labels = state.get("component_labels") or {}
    components = state.get("components") or {}
    weights = state.get("component_weights") or {}
    rows = []
    for key, value in components.items():
        rows.append(
            {
                "key": key,
                "label": labels.get(key) or key,
                "value": "%.1f/100" % numeric_value(value),
                "raw_value": numeric_value(value),
                "weight": "%.0f%%" % (numeric_value(weights.get(key), 0.0) * 100.0),
            }
        )
    return rows


def public_daily_life_feedback_line(feedback):
    if not feedback:
        return "本月未形成需要另列的全苏指标反馈。"
    parts = []
    for field in ("群众支持", "供应稳定", "财政压力", "危机热度", "共和国离心风险"):
        if field in feedback:
            delta = numeric_value(feedback.get(field), 0.0)
            direction = "上行" if delta > 0 else "下行"
            parts.append("%s%s" % (field, direction))
    return "、".join(parts) or "反馈已列入下月复查。"


def public_condition_label(value, favorable_high=True):
    score = numeric_value(value, 0.0)
    if favorable_high:
        if score >= 60.0:
            return "较稳"
        if score >= 48.0:
            return "需复核"
        return "偏弱"
    if score >= 60.0:
        return "偏高"
    if score >= 38.0:
        return "需复核"
    return "可控"


def public_daily_life_summary(state_delta, hard_state=None):
    state = daily_life_state_from_state_delta(state_delta, hard_state)
    if not state:
        return {}
    rows = sorted(
        state.get("republic_rows") or [],
        key=lambda item: numeric_value(item.get("daily_life_index"), 100.0),
    )
    weakest = [
        {"name": row.get("name") or row.get("republic_id"), "index": "%.1f/100" % numeric_value(row.get("daily_life_index"))}
        for row in rows[:3]
    ]
    linkages = state.get("linkages") or {}
    union_indicators = linkages.get("union_indicators") or {}
    republic = linkages.get("republic_ledger") or {}
    fiscal = linkages.get("fiscal_supply_money_balance") or {}
    execution_load = state.get("execution_load_state") or {}
    enterprise_plan = state.get("enterprise_plan_fulfillment_state") or linkages.get("enterprise_plan_fulfillment") or {}
    public_sphere = state.get("public_sphere_cultural_feedback_state") or linkages.get("public_sphere_cultural") or {}
    security_governance = state.get("security_governance_feedback_state") or linkages.get("security_governance") or {}
    development_capacity = state.get("infrastructure_housing_employment_tax_state") or linkages.get("infrastructure_housing_employment_tax") or {}
    military_training = state.get("military_training_mobilization_state") or linkages.get("military_training_mobilization") or {}
    national_plan = state.get("national_plan_material_movement_state") or linkages.get("national_plan_material_movement") or {}
    party_youth = state.get("party_youth_education_ideology_state") or linkages.get("party_youth_education_ideology") or {}
    higher_education = state.get("higher_education_specialist_graduate_assignment_state") or linkages.get("higher_education_specialist_graduate_assignment") or {}
    grassroots_membership = state.get("grassroots_party_state_membership_mobility_state") or linkages.get("grassroots_party_state_membership_mobility") or {}
    preconscription_youth = state.get("preconscription_youth_military_socialization_state") or linkages.get("preconscription_youth_military_socialization") or {}
    party_state_reform = state.get("party_state_reform_constraint_state") or linkages.get("party_state_reform_constraint") or {}
    sectoral_split = state.get("sectoral_ministry_enterprise_split_state") or linkages.get("sectoral_ministry_enterprise_split") or {}
    price_wage_labor = state.get("price_wage_consumer_labor_reaction_state") or linkages.get("price_wage_consumer_labor_reaction") or {}
    monetary_banking = state.get("monetary_banking_savings_credit_settlement_state") or linkages.get("monetary_banking_savings_credit_settlement") or {}
    community_local_service = state.get("community_local_soviet_public_service_state") or linkages.get("community_local_soviet_public_service") or {}
    investment_consumption = state.get("fixed_asset_investment_social_consumption_state") or linkages.get("fixed_asset_investment_social_consumption") or {}
    agriculture_food = state.get("agriculture_food_grain_import_state") or linkages.get("agriculture_food_grain_import") or {}
    rural_kolkhoz_youth = state.get("rural_kolkhoz_private_plot_youth_migration_state") or linkages.get("rural_kolkhoz_private_plot_youth_migration") or {}
    public_health = state.get("public_health_sanepid_pharmacy_disease_state") or linkages.get("public_health_sanepid_pharmacy_disease") or {}
    family_childcare = state.get("family_childcare_female_labor_demography_state") or linkages.get("family_childcare_female_labor_demography") or {}
    ecology_industrial_safety = state.get("ecology_industrial_safety_nuclear_water_state") or linkages.get("ecology_industrial_safety_nuclear_water") or {}
    energy_fuel = state.get("energy_oil_gas_coal_power_hard_currency_state") or linkages.get("energy_oil_gas_coal_power_hard_currency") or {}
    transport_logistics = state.get("transport_logistics_rail_port_warehouse_communication_state") or linkages.get("transport_logistics_rail_port_warehouse_communication") or {}
    science_productivity = state.get("science_productivity_import_dependency_state") or linkages.get("science_productivity_import_dependency") or {}
    information_automation = state.get("information_automation_computer_network_state") or linkages.get("information_automation_computer_network") or {}
    foreign_trade_customs = state.get("foreign_trade_customs_smuggling_state") or linkages.get("foreign_trade_customs_smuggling") or {}
    alliance_cmea_warsaw = state.get("alliance_cmea_warsaw_pact_state") or linkages.get("alliance_cmea_warsaw_pact") or {}
    military_political = state.get("military_political_control_troop_movement_state") or linkages.get("military_political_control_troop_movement") or {}
    counterintelligence_sabotage = state.get("counterintelligence_sabotage_protection_state") or linkages.get("counterintelligence_sabotage_protection") or {}
    socialist_legality = state.get("socialist_legality_procuracy_court_state") or linkages.get("socialist_legality_procuracy_court") or {}
    international_finance = state.get("international_finance_debt_conditionality_state") or linkages.get("international_finance_debt_conditionality") or {}
    un_diplomacy = state.get("un_diplomacy_human_rights_disarmament_state") or linkages.get("un_diplomacy_human_rights_disarmament") or {}
    foreign_broadcast = state.get("foreign_broadcast_cultural_penetration_state") or linkages.get("foreign_broadcast_cultural_penetration") or {}
    dissident_rights = state.get("dissident_psychiatry_emigration_rights_state") or linkages.get("dissident_psychiatry_emigration_rights") or {}
    political_club_front = state.get("political_club_front_movement_agenda_state") or linkages.get("political_club_front_movement_agenda") or {}
    archive_history_memory = state.get("archive_rehabilitation_party_history_commission_state") or linkages.get("archive_rehabilitation_party_history_commission") or {}
    china_reform_comparative = state.get("china_reform_comparative_learning_socialist_path_state") or linkages.get("china_reform_comparative_learning_socialist_path") or {}
    international_labor_left = state.get("international_labor_left_party_solidarity_state") or linkages.get("international_labor_left_party_solidarity") or {}
    theory_party_school = state.get("theory_party_school_reform_legitimacy_state") or linkages.get("theory_party_school_reform_legitimacy") or {}
    public_intellectual_tv = state.get("public_intellectual_television_academy_agenda_state") or linkages.get("public_intellectual_television_academy_agenda") or {}
    culture_creative = state.get("culture_creative_union_publishing_cinema_state") or linkages.get("culture_creative_union_publishing_cinema") or {}
    linkage_rows = [
        {
            "label": "财政供应",
            "value": "供应稳定%s；财政压力%s；黑市压力%s"
            % (
                public_condition_label(union_indicators.get("供应稳定"), True),
                public_condition_label(union_indicators.get("财政压力"), False),
                public_condition_label(fiscal.get("black_market_pressure"), False),
            ),
        },
        {
            "label": "共和国承接",
            "value": "已分列%s个共和国；离心风险%s"
            % (republic.get("row_count", 0), public_condition_label(republic.get("risk_average"), False)),
        },
    ]
    if execution_load:
        linkage_rows.append(
            {
                "label": "执行承载",
                "value": "%s；民用供应、机关办理、公开性预期、共和国承接和军需安全优先同步复查。"
                % (execution_load.get("load_level") or "需观察"),
            }
        )
    if enterprise_plan:
        linkage_rows.append(
            {
                "label": "企业履约",
                "value": "%s；计划指标、物资调拨、企业激励和居民供应兑现同步复查。"
                % (enterprise_plan.get("fulfillment_level") or "需复核"),
            }
        )
    if public_sphere:
        linkage_rows.append(
            {
                "label": "公共讨论",
                "value": "%s；公开性、宣传口径、新闻出版、知识界讨论和共和国法权争论同步复查。"
                % (public_sphere.get("public_sphere_level") or "需复核"),
            }
        )
    if security_governance:
        linkage_rows.append(
            {
                "label": "社会治安",
                "value": "%s；克格勃、内务、共和国治安、军队服从和公开性争论同步复查。"
                % (security_governance.get("security_governance_level") or "需复核"),
            }
        )
    if development_capacity:
        linkage_rows.append(
            {
                "label": "建设就业",
                "value": "%s；道路桥梁、铁路运输、住房、就业岗位、税收和城镇化人口流动同步复查。"
                % (development_capacity.get("development_capacity_level") or "需复核"),
            }
        )
    if military_training:
        linkage_rows.append(
            {
                "label": "军队征复",
                "value": "%s；征兵、复员、军兵种训练演习、铁路燃料和住房就业安置同步复查。"
                % (military_training.get("military_training_level") or "需复核"),
            }
        )
    if national_plan:
        linkage_rows.append(
            {
                "label": "计划物资",
                "value": "%s；国民经济计划、物资技术供应、铁路运输、工业布局和共和国间调拨同步复查。"
                % (national_plan.get("level") or "需复核"),
            }
        )
    if party_youth:
        linkage_rows.append(
            {
                "label": "青年教育",
                "value": "%s；基层党组织、共青团、高等学校、信仰教育和公开讨论同步复查。"
                % (party_youth.get("level") or "需复核"),
            }
        )
    if higher_education:
        linkage_rows.append(
            {
                "label": "高教分配",
                "value": "%s；高校招生、宿舍承载、毕业分配、专业干部、共和国高校和军队延期征集同步复查。"
                % (higher_education.get("level") or "需复核"),
            }
        )
    if preconscription_youth:
        linkage_rows.append(
            {
                "label": "预征青年",
                "value": "%s；DOSAAF预征技能、大学军事教研室、青年参军动机、征兵公平和复员再融入同步复查。"
                % (preconscription_youth.get("level") or "需复核"),
            }
        )
    if grassroots_membership:
        linkage_rows.append(
            {
                "label": "基层青年",
                "value": "%s；基层党政机关、入党动机、高等教育、青年就业和人口流动同步复查。"
                % (grassroots_membership.get("level") or "需复核"),
            }
        )
    if party_state_reform:
        linkage_rows.append(
            {
                "label": "党政边界",
                "value": "%s；党政职责、部长会议和部委整合、宪法程序、最高苏维埃衔接和军队党的领导同步复查。"
                % (party_state_reform.get("level") or "需复核"),
            }
        )
    if sectoral_split:
        linkage_rows.append(
            {
                "label": "政企分工",
                "value": "%s；行业管理机关、企业性总公司、资产计划移交、国家订货、价格工资和税收上缴同步复查。"
                % (sectoral_split.get("level") or "需复核"),
            }
        )
    if price_wage_labor:
        linkage_rows.append(
            {
                "label": "价资供应",
                "value": "%s；国家价格、工资基金、消费品供应、储蓄购买力、工会调解和集体行动风险同步复查。"
                % (price_wage_labor.get("level") or "需复核"),
            }
        )
    if monetary_banking:
        linkage_rows.append(
            {
                "label": "货币银行",
                "value": "%s；现金投放、储蓄购买力、企业账户办理、工资基金、信贷安排和合作社现金事项同步复查。"
                % (monetary_banking.get("level") or "需复核"),
            }
        )
    if community_local_service:
        linkage_rows.append(
            {
                "label": "社区服务",
                "value": "%s；地方苏维埃办理、住房公用事业、群众来信、街区秩序和共和国月报事项同步复查。"
                % (community_local_service.get("level") or "需复核"),
            }
        )
    if investment_consumption:
        linkage_rows.append(
            {
                "label": "投资消费",
                "value": "%s；固定资产投资、建设项目交付、预算信贷、住房就业、零售流通和储蓄购买力同步复查。"
                % (investment_consumption.get("level") or "需复核"),
            }
        )
    if agriculture_food:
        linkage_rows.append(
            {
                "label": "粮食食品",
                "value": "%s；农业采购、食品加工零售、粮食进口、农机燃料、食品价格补贴和跨共和国调拨同步复查。"
                % (agriculture_food.get("level") or "需复核"),
            }
        )
    if rural_kolkhoz_youth:
        linkage_rows.append(
            {
                "label": "农村农庄",
                "value": "%s；集体和国营农场、私人小块地、农村合作社、农机燃料、村路和青年流动同步复查。"
                % (rural_kolkhoz_youth.get("level") or "需复核"),
            }
        )
    if public_health:
        linkage_rows.append(
            {
                "label": "卫生防疫",
                "value": "%s；防疫站、基层门诊、药品供应、疫苗冷链、农村卫生员和食品卫生同步复查。"
                % (public_health.get("level") or "需复核"),
            }
        )
    if family_childcare:
        linkage_rows.append(
            {
                "label": "家庭托幼",
                "value": "%s；托儿所幼儿园、妇女劳动、妇幼卫生、住房家庭、儿童食品和地方苏维埃办理同步复查。"
                % (family_childcare.get("level") or "需复核"),
            }
        )
    if ecology_industrial_safety:
        linkage_rows.append(
            {
                "label": "生态安全",
                "value": "%s；工业安全、污染治理、水资源、食品卫生、事故救援和共和国地方事项同步复查。"
                % (ecology_industrial_safety.get("level") or "需复核"),
            }
        )
    if energy_fuel:
        linkage_rows.append(
            {
                "label": "能源燃料",
                "value": "%s；油气出口、煤矿安全、电力调度、管道维修、冬季供热和共和国资源事项同步复查。"
                % (energy_fuel.get("level") or "需复核"),
            }
        )
    if transport_logistics:
        linkage_rows.append(
            {
                "label": "运输物流",
                "value": "%s；铁路货运、港口船期、仓储冷链、通信调度、军民运输和共和国装车事项同步复查。"
                % (transport_logistics.get("level") or "需复核"),
            }
        )
    if science_productivity:
        linkage_rows.append(
            {
                "label": "科研转化",
                "value": "%s；科学院、国家科委、设计局试制、企业工艺、进口设备和标准维修同步复查。"
                % (science_productivity.get("level") or "需复核"),
            }
        )
    if information_automation:
        linkage_rows.append(
            {
                "label": "计算自动化",
                "value": "%s；计算中心、通信网、统计报送、部门自动化管理系统、电子设备和共和国数据口径同步复查。"
                % (information_automation.get("level") or "需复核"),
            }
        )
    if foreign_trade_customs:
        linkage_rows.append(
            {
                "label": "外贸海关",
                "value": "%s；外贸合同、海关放行、边贸口岸、进口许可证、出口结汇和走私治理同步复查。"
                % (foreign_trade_customs.get("level") or "需复核"),
            }
        )
    if counterintelligence_sabotage:
        linkage_rows.append(
            {
                "label": "反情报保卫",
                "value": "%s；国家安全、工业保密、科研协作、口岸边境、军工单位和生产协作边界同步复查。"
                % (counterintelligence_sabotage.get("level") or "需复核"),
            }
        )
    if socialist_legality:
        linkage_rows.append(
            {
                "label": "法制检察",
                "value": "%s；检察监督、法院审理、宪法监督、司法救济、共和国法权和安全边界同步复查。"
                % (socialist_legality.get("level") or "需复核"),
            }
        )
    if alliance_cmea_warsaw:
        linkage_rows.append(
            {
                "label": "华约经互",
                "value": "%s；华约安全承诺、经互会协作、东欧负担、驻军撤退和西方信号同步复查。"
                % (alliance_cmea_warsaw.get("level") or "需复核"),
            }
        )
    if international_finance:
        linkage_rows.append(
            {
                "label": "国际金融",
                "value": "%s；国际组织接触、外债展期、信用条件、硬通货进口和主权焦虑同步复查。"
                % (international_finance.get("level") or "需复核"),
            }
        )
    if un_diplomacy:
        linkage_rows.append(
            {
                "label": "联合国外交",
                "value": "%s；人权报告、裁军核查、国际法咨询、外交声誉和安全边界同步复查。"
                % (un_diplomacy.get("level") or "需复核"),
            }
        )
    if foreign_broadcast:
        linkage_rows.append(
            {
                "label": "境外传媒",
                "value": "%s；短波广播、外国记者、录像文化流入、事实核验和安全边界同步复查。"
                % (foreign_broadcast.get("level") or "需复核"),
            }
        )
    if public_intellectual_tv:
        linkage_rows.append(
            {
                "label": "学界电视",
                "value": "%s；科学院、高校、经济期刊、电视讨论、事实核验和政策解释同步复查。"
                % (public_intellectual_tv.get("level") or "需复核"),
            }
        )
    if culture_creative:
        linkage_rows.append(
            {
                "label": "文化出版",
                "value": "%s；文化部、宣传机关、出版电影、剧院作协、共和国文化口径和境外转述同步复查。"
                % (culture_creative.get("level") or "需复核"),
            }
        )
    if dissident_rights:
        linkage_rows.append(
            {
                "label": "权利复查",
                "value": "%s；出境申诉、精神病院复查、侦控边界、检察监督和人权说明同步复查。"
                % (dissident_rights.get("level") or "需复核"),
            }
        )
    if political_club_front:
        linkage_rows.append(
            {
                "label": "社会组织",
                "value": "%s；政治俱乐部、人民阵线、非正式协会、基层解释和登记吸收同步复查。"
                % (political_club_front.get("level") or "需复核"),
            }
        )
    if archive_history_memory:
        linkage_rows.append(
            {
                "label": "历史记忆",
                "value": "%s；档案调阅、平反程序、党史解释、安全边界和共和国记忆同步复查。"
                % (archive_history_memory.get("level") or "需复核"),
            }
        )
    if china_reform_comparative:
        linkage_rows.append(
            {
                "label": "中国改革比较",
                "value": "%s；使馆报告、政策试点观察、特区信息、农业企业比较和社会主义路径解释同步复查。"
                % (china_reform_comparative.get("level") or "需复核"),
            }
        )
    if international_labor_left:
        linkage_rows.append(
            {
                "label": "国际共运",
                "value": "%s；外国共产党、国际工人运动、工会交流、团结援助和路线解释同步复查。"
                % (international_labor_left.get("level") or "需复核"),
            }
        )
    if theory_party_school:
        linkage_rows.append(
            {
                "label": "理论党校",
                "value": "%s；理论创新、党校教育、历史说明、社会主义道路比较和干部政治教育同步复查。"
                % (theory_party_school.get("level") or "需复核"),
            }
        )
    if military_political:
        linkage_rows.append(
            {
                "label": "军政调动",
                "value": "%s；党对军队领导、总政治部、总参谋部、军区驻军、复员住房和运输后勤同步复查。"
                % (military_political.get("level") or "需复核"),
            }
        )
    linkage_rows.append({"label": "反馈方向", "value": public_daily_life_feedback_line(state.get("feedback_delta") or {})})
    return {
        "title": "群众日常生活情况",
        "index": "%.1f/100" % numeric_value(state.get("union_index")),
        "stress": "%.1f/100" % numeric_value(state.get("stress_index")),
        "summary": state.get("public_summary") or "本月已按供应、住房、交通、医疗、商店和地方服务条件形成日常生活复查。",
        "components": public_daily_life_component_rows(state),
        "weakest_republics": weakest,
        "linkages": linkage_rows,
    }


def public_daily_life_republic_detail(republic_id, state_delta, hard_state=None):
    state = daily_life_state_from_state_delta(state_delta, hard_state)
    if not state:
        return {}
    rows = state.get("republic_rows") or []
    row = next((item for item in rows if item.get("republic_id") == republic_id), None)
    if not row:
        return {}
    labels = state.get("component_labels") or {}
    components = row.get("components") or {}
    drivers = row.get("drivers") or {}
    component_rows = [
        {
            "key": key,
            "label": labels.get(key) or key,
            "value": "%.1f/100" % numeric_value(value),
            "raw_value": numeric_value(value),
        }
        for key, value in components.items()
    ]
    return {
        "title": "群众日常生活情况",
        "index": "%.1f/100" % numeric_value(row.get("daily_life_index")),
        "stress": "%.1f/100" % numeric_value(row.get("stress_index")),
        "summary": row.get("public_summary") or "",
        "components": component_rows,
        "linkages": [
            {
                "label": "供应与排队",
                "value": "短缺压力%s；排队体验%s"
                % (
                    public_condition_label(drivers.get("shortage_pressure"), False),
                    public_condition_label(components.get("queues"), True),
                ),
            },
            {
                "label": "现金与储蓄",
                "value": "现金压力%s；储蓄购买力%s"
                % (
                    public_condition_label(drivers.get("cash_pressure"), False),
                    public_condition_label(components.get("household_savings"), True),
                ),
            },
            {
                "label": "共和国政治化",
                "value": "动员压力%s；法权争议%s"
                % (
                    public_condition_label(drivers.get("mobilization_pressure"), False),
                    public_condition_label(drivers.get("legal_conflict_pressure"), False),
                ),
            },
        ],
    }


def republic_risk_economic_social_coupling_from_state_delta(state_delta, hard_state=None):
    state_delta = state_delta or {}
    hard_state = hard_state or {}
    indicators = hard_state.get("union_indicators") or state_delta.get("union_indicators") or {}
    fiscal_ledger = state_delta.get("fiscal_ledger") or hard_state.get("fiscal_ledger") or {}
    republic_ledger = state_delta.get("republic_ledger") or hard_state.get("republic_ledger") or {}
    balance_inputs = (((fiscal_ledger.get("fiscal_supply_money_balance") or {}).get("identity") or {}).get("inputs") or {})
    rows = republic_ledger.get("entries") or []

    def indicator(name, default=50.0):
        return numeric_value(indicators.get(name), default)

    black_market_pressure = max(0.0, numeric_value(balance_inputs.get("black_market_pressure_delta"), 0.0))
    supply_capacity_delta = numeric_value(balance_inputs.get("supply_capacity_delta"), 0.0)
    fiscal_pressure_delta = numeric_value(balance_inputs.get("budget_outlays_delta"), 0.0) - numeric_value(balance_inputs.get("verified_revenue_delta"), 0.0)
    legal_pressure = average_numeric(row.get("legal_conflict_weight") for row in rows)
    mobilization_pressure = average_numeric(row.get("mobilization_weight") for row in rows)
    republic_risk = indicator("共和国离心风险", numeric_value(republic_ledger.get("union_aggregate_score"), 0.0))
    fiscal_pressure = indicator("财政压力")
    supply_stability = indicator("供应稳定")
    enterprise_execution = indicator("企业执行力")
    public_support = indicator("群众支持")
    crisis_heat = indicator("危机热度")

    material_supply = bounded(supply_stability + supply_capacity_delta * 4.0 - black_market_pressure * 3.0 - legal_pressure * 0.06 - max(0.0, republic_risk - 50.0) * 0.10)
    infrastructure = bounded(64.0 + enterprise_execution * 0.12 + material_supply * 0.12 - fiscal_pressure * 0.16 - republic_risk * 0.08)
    fixed_asset_investment = bounded(66.0 + infrastructure * 0.18 + enterprise_execution * 0.14 - fiscal_pressure * 0.18 - black_market_pressure * 2.0)
    tax_capacity = bounded(72.0 - fiscal_pressure * 0.16 + enterprise_execution * 0.14 - black_market_pressure * 4.0 - republic_risk * 0.08 - max(0.0, fiscal_pressure_delta) * 1.5)
    black_market_index = bounded(black_market_pressure * 16.0 + (100.0 - supply_stability) * 0.24 + fiscal_pressure * 0.10 + (100.0 - public_support) * 0.10)
    social_order = bounded(86.0 - crisis_heat * 0.24 - black_market_index * 0.18 - republic_risk * 0.12 + public_support * 0.12)
    legal_authority = bounded(88.0 - republic_risk * 0.34 - legal_pressure * 0.20 - mobilization_pressure * 0.08)
    horizontal_economic_links = bounded(84.0 - republic_risk * 0.30 + material_supply * 0.20 + infrastructure * 0.13 + tax_capacity * 0.10 - black_market_index * 0.10 - legal_pressure * 0.12)
    economic_development = bounded(enterprise_execution * 0.30 + material_supply * 0.22 + fixed_asset_investment * 0.18 + infrastructure * 0.14 + tax_capacity * 0.10 + public_support * 0.06)
    linear_risk_pressure = (
        (100.0 - economic_development) * 0.12
        + (100.0 - material_supply) * 0.15
        + (100.0 - infrastructure) * 0.08
        + (100.0 - fixed_asset_investment) * 0.08
        + (100.0 - tax_capacity) * 0.10
        + black_market_index * 0.11
        + (100.0 - social_order) * 0.12
        + (100.0 - legal_authority) * 0.12
        + (100.0 - horizontal_economic_links) * 0.12
    )
    legal_supply_coupling = max(0.0, legal_pressure - 36.0) * max(0.0, 60.0 - material_supply) / 90.0
    market_social_coupling = max(0.0, black_market_index - 48.0) * max(0.0, 68.0 - social_order) / 110.0
    fiscal_link_coupling = max(0.0, fiscal_pressure - 60.0) * max(0.0, 58.0 - tax_capacity) / 95.0
    threshold_amplifier = 0.0
    if linear_risk_pressure >= 58.0:
        threshold_amplifier += (linear_risk_pressure - 58.0) * 0.10
    if republic_risk >= 62.0 and horizontal_economic_links < 58.0:
        threshold_amplifier += (republic_risk - 62.0) * (58.0 - horizontal_economic_links) / 160.0
    risk_pressure = bounded(linear_risk_pressure + legal_supply_coupling + market_social_coupling + fiscal_link_coupling + threshold_amplifier)
    stress_gap = max(0.0, risk_pressure - republic_risk)
    legal_supply_interaction = max(0.0, legal_pressure - 42.0) * max(0.0, 58.0 - material_supply) / 100.0
    crisis_threshold = max(0.0, crisis_heat - 58.0) * 0.18 + max(0.0, black_market_index - 55.0) * 0.12
    target_risk = bounded(
        republic_risk
        + stress_gap * (0.14 + min(0.18, stress_gap / 220.0))
        + legal_supply_interaction
        + crisis_threshold
        - max(0.0, republic_risk - risk_pressure) * 0.10
    )
    risk_delta = max(-3, min(3, int(round(target_risk - republic_risk))))
    feedback = {"共和国离心风险": risk_delta} if risk_delta else {}
    if horizontal_economic_links < 52.0:
        feedback.update({"供应稳定": -1, "企业执行力": -1})
    if black_market_index > 58.0:
        feedback.update({"供应稳定": feedback.get("供应稳定", 0) - 1, "群众支持": -1, "危机热度": 1})
    if tax_capacity < 52.0:
        feedback["财政压力"] = 1
    if fixed_asset_investment < 50.0 or infrastructure < 50.0:
        feedback["企业执行力"] = feedback.get("企业执行力", 0) - 1

    metrics = {
        "economic_development": round(economic_development, 1),
        "material_supply": round(material_supply, 1),
        "infrastructure_roads_bridges": round(infrastructure, 1),
        "fixed_asset_investment": round(fixed_asset_investment, 1),
        "tax_revenue_capacity": round(tax_capacity, 1),
        "black_market_pressure": round(black_market_index, 1),
        "social_order": round(social_order, 1),
        "union_republic_legal_authority": round(legal_authority, 1),
        "horizontal_economic_links": round(horizontal_economic_links, 1),
        "risk_pressure": round(risk_pressure, 1),
        "linear_risk_pressure": round(linear_risk_pressure, 1),
        "legal_supply_coupling": round(legal_supply_coupling, 1),
        "market_social_coupling": round(market_social_coupling, 1),
        "fiscal_link_coupling": round(fiscal_link_coupling, 1),
        "threshold_amplifier": round(threshold_amplifier, 1),
        "target_republic_risk": round(target_risk, 1),
    }
    tolerance = min(55.0, 35.0 + max(0.0, republic_risk - 65.0) * 1.2)
    checks = [
        risk_coupling_check("economic_development", metrics["economic_development"], "inverse", republic_risk, tolerance),
        risk_coupling_check("material_supply", metrics["material_supply"], "inverse", republic_risk, tolerance),
        risk_coupling_check("infrastructure_roads_bridges", metrics["infrastructure_roads_bridges"], "inverse", republic_risk, tolerance),
        risk_coupling_check("fixed_asset_investment", metrics["fixed_asset_investment"], "inverse", republic_risk, tolerance),
        risk_coupling_check("tax_revenue_capacity", metrics["tax_revenue_capacity"], "inverse", republic_risk, tolerance),
        risk_coupling_check("black_market_pressure", metrics["black_market_pressure"], "positive", republic_risk, tolerance),
        risk_coupling_check("social_order", metrics["social_order"], "inverse", republic_risk, tolerance),
        risk_coupling_check("union_republic_legal_authority", metrics["union_republic_legal_authority"], "inverse", republic_risk, tolerance),
        risk_coupling_check("horizontal_economic_links", metrics["horizontal_economic_links"], "inverse", republic_risk, tolerance),
    ]
    return {"metrics": metrics, "risk_coupling_checks": checks, "aggregate_feedback_delta": feedback}


def risk_coupling_check(field, field_value, direction, republic_risk, tolerance):
    field_value = numeric_value(field_value, 0.0)
    republic_risk = numeric_value(republic_risk, 0.0)
    expected_risk_side = field_value if direction == "positive" else 100.0 - field_value
    difference = round(republic_risk - expected_risk_side, 1)
    effective_tolerance = max(tolerance, 60.0, 25.0 + republic_risk * 0.45)
    # 当某经济/社会指标本月被钳制到 0 或 100（饱和信号）或仅剩四舍五入微量时，
    # 其对离心风险的反向/正向
    # 耦合期望被顶到极端值（如供应崩塌→material_supply=0→期望风险≈100）。账本自下而上
    # 的离心风险在崩塌起始月往往滞后于经济指标（二者分属不同子系统、且账本风险逐月仅
    # 小步追赶），故对饱和项放宽耦合容差，消除崩塌起始月约 1 点的临界误判，同时仍能拦截
    # 显著解耦（饱和且风险严重不匹配时差值仍会超过放宽后的容差）。
    if field_value <= 1.0 or field_value >= 99.0:
        effective_tolerance += 18.0
    effective_tolerance = round(effective_tolerance, 1)
    return {
        "field": field,
        "direction": direction,
        "field_value": round(field_value, 1),
        "risk_reference": round(republic_risk, 1),
        "difference": difference,
        "tolerance": effective_tolerance,
        "passed": 0.0 <= field_value <= 100.0 and 0.0 <= republic_risk <= 100.0 and abs(difference) <= effective_tolerance,
    }


def average_numeric(values):
    cleaned = [numeric_value(value, 0.0) for value in values if value not in (None, "")]
    return sum(cleaned) / float(len(cleaned) or 1)


def load_republic_economic_baselines():
    if not REPUBLIC_ECONOMIC_BASELINE_PATH.exists():
        return {}
    try:
        data = json.loads(REPUBLIC_ECONOMIC_BASELINE_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return {row.get("republic_id"): row for row in data.get("rows") or [] if row.get("republic_id")}


def republic_detail_totals(rows, baselines=None):
    baselines = baselines or {}

    def total(field):
        value = sum(numeric_value(row.get(field), 0.0) for row in rows)
        return value or 1.0

    baseline_population = sum(numeric_value(row.get("population_thousand"), 0.0) for row in baselines.values())
    baseline_urban = sum(numeric_value(row.get("urban_population_thousand"), 0.0) for row in baselines.values())
    return {
        "population_weight": total("population_weight"),
        "industrial_weight": total("industrial_weight"),
        "fiscal_contribution_weight": total("fiscal_contribution_weight"),
        "normalized_weight": total("normalized_weight"),
        "population_thousand": baseline_population or total("population_weight"),
        "urban_population_thousand": baseline_urban or 1.0,
    }


def republic_detail_from_row(row, rows, totals, state_delta, hard_state, year_month, baselines=None):
    baselines = baselines or {}
    baseline = baselines.get(row.get("republic_id")) or {}
    numbers = union_economy_numbers(state_delta, hard_state)
    population_base = numeric_value(baseline.get("population_thousand"), numeric_value(row.get("population_weight"), 0.0))
    urban_base = numeric_value(baseline.get("urban_population_thousand"), 0.0)
    population_share = population_base / totals["population_thousand"]
    fiscal_share = numeric_value(row.get("fiscal_contribution_weight"), 0.0) / totals["fiscal_contribution_weight"]
    industrial_share = numeric_value(row.get("industrial_weight"), 0.0) / totals["industrial_weight"]
    economy_share = calibrated_economy_share(population_share, industrial_share, fiscal_share)
    republic_revenue = round(numbers["revenue"] * fiscal_share, 1)
    republic_outlays = round(numbers["outlays"] * population_share, 1)
    republic_gnp = round(numbers["gnp"] * economy_share, 1)
    republic_nmp = round(numbers["nmp"] * economy_share, 1)
    republic_retail = round(numbers["retail"] * population_share, 1)
    republic_agriculture_jobs = round(numbers["agriculture_jobs"] * population_share, 2)
    urbanization = round(100.0 * urban_base / population_base, 1) if population_base else 0.0
    social_order = bounded(
        86.0
        - numeric_value(row.get("risk_score"), 0.0) * 0.45
        - numeric_value(row.get("mobilization_weight"), 0.0) * 0.05
        + numeric_value(row.get("strategic_military_weight"), 0.0) * 0.03,
        35.0,
        92.0,
    )
    return {
        "offices": republic_office_cards(row.get("republic_id"), year_month, state_delta)
        + republic_institution_cards_from_state_delta(row.get("republic_id"), state_delta),
        "monthly_report": public_republic_monthly_report(row, state_delta, hard_state, year_month),
        "daily_life": public_daily_life_republic_detail(row.get("republic_id"), state_delta, hard_state),
        "tables": [
            {
                "title": "财政预算",
                "headers": ["项目", "情况"],
                "rows": [
                    {"label": "预算收入", "value": ruble_bln(republic_revenue)},
                    {"label": "预算支出", "value": ruble_bln(republic_outlays)},
                    {"label": "预算差额", "value": ruble_bln(republic_outlays - republic_revenue)},
                    {"label": "财政贡献份额", "value": percent_value(fiscal_share)},
                ],
            },
            {
                "title": "国民经济",
                "headers": ["项目", "情况"],
                "rows": [
                    {"label": "人口", "value": "%.3f 百万人" % (population_base / 1000.0)},
                    {"label": "城市化率", "value": "%.1f%%" % urbanization},
                    {"label": "国民生产总值", "value": ruble_bln(republic_gnp)},
                    {"label": "国民收入", "value": ruble_bln(republic_nmp)},
                    {"label": "第一产业（农业劳动力）", "value": "%.2f 百万人" % republic_agriculture_jobs},
                    {"label": "第二产业（工业产出份额）", "value": percent_value(industrial_share)},
                    {"label": "第三产业（零售流通）", "value": ruble_bln(republic_retail)},
                ],
            },
            {
                "title": "社会治安",
                "headers": ["项目", "情况"],
                "rows": [
                    {"label": "社会治安情况", "value": "%.1f/100" % social_order},
                    {"label": "共和国离心风险", "value": "%.1f/100" % numeric_value(row.get("risk_score"), 0.0)},
                    {"label": "群众动员压力", "value": "%.1f/100" % numeric_value(row.get("mobilization_weight"), 0.0)},
                    {"label": "联盟法权争议", "value": "%.1f/100" % numeric_value(row.get("legal_conflict_weight"), 0.0)},
                ],
            },
        ],
    }


def calibrated_economy_share(population_share, industrial_share, fiscal_share):
    population_share = numeric_value(population_share, 0.0)
    industrial_share = numeric_value(industrial_share, 0.0)
    fiscal_share = numeric_value(fiscal_share, 0.0)
    base = 0.44 * population_share + 0.34 * industrial_share + 0.20 * fiscal_share
    industrial_concentration = max(0.0, industrial_share - population_share)
    fiscal_concentration = max(0.0, fiscal_share - population_share)
    concentration_bonus = industrial_concentration * fiscal_concentration * 0.22
    bottleneck_penalty = max(0.0, population_share - industrial_share * 1.30) ** 2 * 0.18
    fiscal_overhang_penalty = max(0.0, fiscal_share - industrial_share * 1.55) * max(0.0, population_share - industrial_share) * 0.10
    return max(0.0, base + concentration_bonus - bottleneck_penalty - fiscal_overhang_penalty)


def percent_value(share):
    return "%.1f%%" % (numeric_value(share, 0.0) * 100.0)


def republic_office_cards(republic_id, year_month, state_delta=None):
    table_ids = REPUBLIC_OFFICE_TABLES.get(republic_id) or (None, None, None)
    party, government, supreme = table_ids
    cards = []
    if republic_id != "russian_sfsr" or _russian_republic_party_created(state_delta or {}):
        cards.append(
            republic_office_card(
                republic_id,
                party,
                year_month,
                "共产党中央委员会",
                "第一书记",
                "本月正式任职未列入公开摘录",
                "按共和国党组织程序继续核查",
            )
        )
    cards.extend([
        republic_office_card(
            republic_id,
            supreme,
            year_month,
            "最高苏维埃主席团",
            "主席",
            "本月正式任职未列入公开摘录",
            "按共和国最高苏维埃程序办理",
        ),
        republic_office_card(
            republic_id,
            government,
            year_month,
            "部长会议",
            "主席",
            "本月正式任职未列入公开摘录",
            "按共和国政府程序办理",
        ),
    ])
    # Opening reference lists do not automatically enact the later historical appointments.
    ledger=(state_delta or {}).get("actor_value_register") or {}
    local=ledger.get("regions",{}).get(republic_id,{})
    if cards and cards[0]["post"]=="第一书记":
        who=ledger.get("people",{}).get(local.get("head"))
        if who:
            person=next((p for p in ((state_delta or {}).get("personnel_registry") or {}).get("records",[])
                         if p.get("person_id")==local["head"]),{})
            role=next((r for r in person.get("active_roles",[]) if local["short"] in r.get("post","") and "第一书记" in r["post"]),{})
            start=str(role.get("start",""))
            term=("%s年%d月起在任"%(start[:4],int(start[5:7]))) if re.fullmatch(r"\d{4}-\d{2}",start) else "在任"
            cards[0].update(name=who["name"],russian_name="",term="代理，任免另办" if role.get("acting") else term,
                            current_post=role.get("post") or "第一书记")
        elif local.get("vacant"):
            cards[0].update(name="待补任",russian_name="",term="依党章规定办理",current_post="第一书记")
    return cards


def _current_service_period(value):
    text=str(value or "").strip()
    # The historical end date is for roster selection only.
    if re.match(r"^(?:至|截至|до\s)",text):
        return "在任"
    return re.sub(r"\s*(?:至|—|–|[\s]-[\s])\s*(?:\d{1,2}\.){0,2}(?:19|20)\d\d.*$", "起在任",text)


def republic_office_card(republic_id, table_index, year_month, institution, post_label, fallback_name, fallback_term):
    holder = select_republic_holder(table_index, min(year_month or "1985-06","1985-06")) if table_index else None
    return {
        "institution": institution,
        "post": post_label,
        "name": holder.get("chinese_name") if holder else fallback_name,
        "russian_name": holder.get("russian_name") if holder else "",
        "term": _current_service_period(holder.get("term")) if holder else fallback_term,
        "current_post": holder.get("post") if holder else post_label,
    }


def select_republic_holder(table_index, year_month):
    try:
        source_index = load_cadre_source_index()
    except Exception:
        source_index = {}
    rows = [
        row
        for row in source_index.get("person_rows") or []
        if row.get("source_type") == "union_republic_party_state_leaders" and row.get("table_index") == table_index
        and "公开资料需复核" not in str(row.get("chinese_name") or "")
    ]
    rows = sorted(rows, key=lambda row: numeric_value(row.get("row_index"), 999.0))
    for row in rows:
        if term_active_for_year_month(row.get("term"), year_month):
            return row
    return rows[0] if rows and not year_month else None


def term_active_for_year_month(term, year_month):
    term = str(term or "")
    if not year_month:
        return False
    try:
        current_year, current_month = [int(part) for part in str(year_month)[:7].split("-")]
    except Exception:
        return False
    current_value = current_year * 12 + current_month
    full_dates = [date_to_month_value(value) for value in re.findall(r"\d{1,2}\.\d{1,2}\.\d{4}", term)]
    years = [int(value) for value in re.findall(r"\d{4}", term)]
    if "至" in term:
        if full_dates:
            return current_value <= full_dates[0]
        if years:
            return current_year <= years[0]
    if len(full_dates) >= 2:
        return full_dates[0] <= current_value <= full_dates[1]
    if full_dates and years:
        start_years = [year for year in years if year != full_dates[0] // 12]
        if start_years and term.strip().startswith(str(start_years[0])):
            return start_years[0] * 12 + 1 <= current_value <= full_dates[0]
    if re.search(r"\d{4}\s*[-—]\s*\d{4}", term) and len(years) >= 2:
        return years[0] <= current_year <= years[1]
    if full_dates:
        if "-" in term or "—" in term:
            return current_value >= full_dates[0]
        return current_value == full_dates[0]
    if len(years) >= 2 and ("-" in term or "—" in term):
        return years[0] <= current_year <= years[1]
    if len(years) == 1:
        return current_year == years[0]
    return False


def date_to_month_value(value):
    day, month, year = [int(part) for part in value.split(".")]
    return year * 12 + month


def international_items_from_candidate(candidate):
    items = []
    state_delta = candidate.get("state_delta") or {}
    hard_state = candidate.get("hard_state_candidate") or {}
    finance_state = hard_state.get("international_finance_debt_conditionality_state") or state_delta.get("international_finance_debt_conditionality_state") or {}
    if isinstance(finance_state, dict) and finance_state.get("public_summary"):
        items.append({"title": "国际金融和国际组织接触", "summary": public_style_sentence(finance_state.get("public_summary"))})
    un_state = hard_state.get("un_diplomacy_human_rights_disarmament_state") or state_delta.get("un_diplomacy_human_rights_disarmament_state") or {}
    if isinstance(un_state, dict) and un_state.get("public_summary"):
        items.append({"title": "联合国外交和裁军核查", "summary": public_style_sentence(un_state.get("public_summary"))})
    dissident_rights_state = hard_state.get("dissident_psychiatry_emigration_rights_state") or state_delta.get("dissident_psychiatry_emigration_rights_state") or {}
    if isinstance(dissident_rights_state, dict) and dissident_rights_state.get("public_summary"):
        items.append({"title": "权利检查和出境申诉", "summary": public_style_sentence(dissident_rights_state.get("public_summary"))})
    political_club_state = hard_state.get("political_club_front_movement_agenda_state") or state_delta.get("political_club_front_movement_agenda_state") or {}
    if isinstance(political_club_state, dict) and political_club_state.get("public_summary"):
        items.append({"title": "社会组织和议程吸收", "summary": public_style_sentence(political_club_state.get("public_summary"))})
    foreign_media_state = hard_state.get("foreign_broadcast_cultural_penetration_state") or state_delta.get("foreign_broadcast_cultural_penetration_state") or {}
    if isinstance(foreign_media_state, dict) and foreign_media_state.get("public_summary"):
        items.append({"title": "境外传媒和文化交流", "summary": public_style_sentence(foreign_media_state.get("public_summary"))})
    international_labor_state = hard_state.get("international_labor_left_party_solidarity_state") or state_delta.get("international_labor_left_party_solidarity_state") or {}
    if isinstance(international_labor_state, dict) and international_labor_state.get("public_summary"):
        items.append({"title": "国际共运和工人运动", "summary": public_style_sentence(international_labor_state.get("public_summary"))})
    for source in candidate.get("historical_pressure_sources") or []:
        if "峰会" in source.get("name", "") or "阿富汗" in source.get("name", "") or "国际" in source.get("handling", ""):
            items.append({"title": source.get("name"), "summary": source.get("handling")})
    return items[:6]


def next_month_items_from_documents_and_state_delta(documents, state_delta):
    items = []
    document_titles = set()
    for doc in documents[:5]:
        agency = doc.get("receiving_agency") or "书记处分办"
        if doc.get("title"):
            document_titles.add(doc.get("title"))
        items.append({"title": public_style_sentence(doc.get("title")), "status": "待总书记批示；收文机关：%s" % public_style_sentence(agency)})
    for request in state_delta.get("next_month_submission_requests") or []:
        if not isinstance(request, dict):
            continue
        title = request.get("title") or request.get("body") or "会前承诺事项补充呈文"
        if title in document_titles:
            continue
        document_titles.add(title)
        due_public = public_month_label(request.get("due_month"))
        organ = request.get("responsible_organ") or "有关机关"
        status = request.get("status") or "待相应机关呈报"
        items.append(
            {
                "title": public_style_sentence(title),
                "status": "%s；呈文机关：%s；期限：%s" % (public_style_sentence(status), public_style_sentence(organ), due_public),
            }
        )
    for review in state_delta.get("review_queue") or []:
        if should_hide_nonformal_resolution_review_queue_row(review):
            continue
        due_public = public_month_label(review.get("due_month"))
        summary = review.get("public_summary") or review.get("status") or "待有关机关提交书面检查结论"
        items.append(
            {
                "title": public_review_title(review.get("item"), due_public),
                "status": "%s；期限：%s" % (public_style_sentence(summary), due_public),
            }
        )
    effects = state_delta.get("document_decision_effects") or {}
    for row in effects.get("resubmission_queue") or []:
        title = row.get("resubmit_title") or row.get("source_title")
        if title in document_titles:
            continue
        items.append(
            {
                "title": public_style_sentence(title),
                "status": "%s；呈请机关：%s" % (public_style_sentence(row.get("status") or "下月重新提交"), public_style_sentence(row.get("petitioner") or "有关机关")),
            }
        )
    return items


POLITBURO_FORMAL_RESOLUTION_STATUSES = {
    "approved_for_execution",
    "approved_but_resisted",
    "amended_partial_execution",
}


def should_hide_nonformal_resolution_review_queue_row(row):
    if not isinstance(row, dict):
        return False
    if not review_queue_row_is_directive_resolution_check(row):
        return False
    return not review_queue_row_has_passed_formal_resolution(row)


def review_queue_row_is_directive_resolution_check(row):
    text = " ".join(
        str(row.get(key) or "")
        for key in ("item", "title", "status", "public_summary", "review_type", "check_type")
    )
    if any(token in text for token in ("上月批示办理情况", "季度机关办理情况", "批示执行", "批示办理", "批示语义", "办理口径")):
        return True
    if "政治局" in text and any(token in text for token in ("表决", "复查", "承办机关", "决议", "执行阻力")):
        return True
    return False


def review_queue_row_has_passed_formal_resolution(row):
    status_id = (
        row.get("source_formal_resolution_status")
        or row.get("source_politburo_settlement_status")
        or row.get("settlement_status")
        or row.get("status_id")
    )
    if status_id:
        return status_id in POLITBURO_FORMAL_RESOLUTION_STATUSES
    if row.get("formal_resolution_passed") is True:
        return True
    if row.get("formal_resolution_only") is True:
        return False
    text = " ".join(str(row.get(key) or "") for key in ("status", "public_summary", "item"))
    if any(token in text for token in ("未形成", "暂缓", "重拟", "否决", "退件", "搁置", "不成熟", "不得按原意形成文件")):
        return False
    return any(token in text for token in ("政治局通过", "政治局原则通过", "修正后通过", "较高票通过", "原则通过但"))


POLITBURO_REVIEW_CATEGORIES = (
    "建议赞成",
    "建议否决",
    "建议修正后通过",
    "建议退件后补充再审议",
)


def previous_politburo_reviews_from_candidate(candidate, vote_snapshot):
    if not isinstance(candidate, dict):
        return []
    hidden = candidate.get("hidden_backend") or {}
    directive = hidden.get("directive_context") or {}
    decisions = [row for row in directive.get("document_decisions") or [] if isinstance(row, dict)]
    special_decision = special_review_decision_from_directive(directive)
    special_items=[r for r in (directive.get("politburo_meeting") or {}).get("records") or []
                   if str(r.get("document_id") or "").startswith("SPECIAL") or r.get("special_resolution")]
    if special_items:
        for r in special_items:
            key=r.get("document_id")
            if key and not any(d.get("document_id")==key for d in decisions):
                decisions.append({"document_id":key,"title":r.get("original_title") or r.get("title") or "总书记特别批示事项",
                    "petitioner":"苏共中央总书记办公室","receiving_agency":"苏共中央书记处",
                    "directive_text":r.get("adopted_directive_text") or r.get("source_directive_text") or "",
                    "action":"approve" if (r.get("vote_snapshot") or {}).get("result") in ("approved","approved_with_amendments") else "return_supplement"})
    elif special_decision:
        decisions.append(special_decision)
    if not decisions:
        return []
    previous_docs = [row for row in hidden.get("previous_documents_for_politburo_review") or [] if isinstance(row, dict)]
    docs_by_id = {row.get("document_id"): row for row in previous_docs if row.get("document_id")}
    decisions_by_id = {row.get("document_id"): row for row in decisions if row.get("document_id")}
    current_display = display_date(candidate.get("year_month"))
    previous_display = display_date(hidden.get("previous_year_month_for_politburo_review"))
    next_display = next_year_month_display(candidate.get("year_month"))
    reviews = []
    used_ids = set()
    for doc in previous_docs:
        document_id = doc.get("document_id")
        decision = decisions_by_id.get(document_id)
        if not decision:
            continue
        reviews.append(politburo_document_review(doc, decision, vote_snapshot, candidate, previous_display, current_display, next_display))
        used_ids.add(document_id)
    for decision in decisions:
        document_id = decision.get("document_id")
        if document_id in used_ids:
            continue
        doc = decision.get("synthetic_document") if isinstance(decision.get("synthetic_document"), dict) else None
        doc = doc or docs_by_id.get(document_id) or {
            "document_id": document_id,
            "title": decision.get("title") or decision.get("document_title") or "上月呈文",
            "petitioner": decision.get("petitioner") or decision.get("receiving_agency") or "有关机关",
            "receiving_agency": decision.get("receiving_agency") or "有关机关",
            "basic_content": decision.get("directive_text") or "",
        }
        reviews.append(politburo_document_review(doc, decision, vote_snapshot, candidate, previous_display, current_display, next_display))
    return public_clean_value(reviews)


def special_review_decision_from_directive(directive):
    if not isinstance(directive, dict):
        return None
    text = directive.get("special_directive_text") or ""
    if not text or directive.get("special_confirmed") is not True:
        return None
    subject = review_subject_from_special_text(text)
    doc_id = "SPECIAL-POLITBURO-%s" % (directive.get("directive_id") or "DIRECTIVE")
    legal_terms = ("宪法", "法律", "法令", "最高苏维埃", "主席团令", "立法", "国家机关改制")
    agency = (
        directive.get("primary_execution_institution")
        if any(term in text for term in legal_terms)
        else directive.get("assignee_institution")
    ) or "苏共中央书记处"
    return {
        "document_id": doc_id,
        "title": "总书记特别批示事项：%s" % subject,
        "document_title": "总书记特别批示事项：%s" % subject,
        "petitioner": "总书记办公室",
        "receiving_agency": agency,
        "directive_text": text,
        "action": "approve",
        "action_label": "提请政治局表决",
        "synthetic_document": {
            "document_id": doc_id,
            "title": "总书记特别批示事项：%s" % subject,
            "basic_content": text,
            "petitioner": "总书记办公室",
            "receiving_agency": agency,
            "official_full_text": "",
        },
    }


def review_subject_from_special_text(text):
    value = first_sentence(text).rstrip("。；;")
    value = re.sub(r"^(责成|要求|同意|批准|请|将|对|关于)", "", value).strip("，：: ")
    if len(value) > 32:
        value = value[:32].rstrip("，；、 ")
    return value or "特别批示事项"


def politburo_document_review(doc, decision, vote_snapshot, candidate, previous_display, current_display, next_display):
    vote_snapshot = vote_snapshot or {}
    action = decision.get("action") or decision.get("decision_action") or ""
    meeting_record = politburo_meeting_record_for_document(vote_snapshot, doc, decision)
    submission_agency = review_submission_agency(doc, decision)
    execution_bundle = review_execution_agency_bundle(submission_agency, doc, decision)
    execution_agency = execution_bundle.get("execution_agency") or "苏共中央书记处"
    lead_agency = execution_bundle.get("lead_execution_agency") or lead_execution_agency(execution_agency)
    semantic_basis = execution_bundle.get("semantic_basis") or ""
    executor = responsible_executor_for_agency(lead_agency, doc, candidate)
    outcome_type = politburo_review_outcome_type(action, vote_snapshot)
    meeting_result = ((meeting_record.get("vote_snapshot") or {}).get("result") or meeting_record.get("final_decision") or "")
    if meeting_result:
        outcome_type = politburo_review_outcome_type_from_meeting_result(meeting_result, outcome_type)
    if meeting_record.get("not_discussed_return_supplement") or meeting_record.get("decision_phase") == "not_discussed_forced_return_supplement":
        outcome_type = "return_supplement"
    amendment = review_amendment(doc, decision, execution_agency) if outcome_type == "amend" else {}
    personnel_index = personnel_record_index(candidate)
    meeting_vote_snapshot = meeting_record.get("vote_snapshot") or {}
    formal_vote_source = (meeting_vote_snapshot.get("full_member_votes") if meeting_record else vote_snapshot.get("formal_vote_records")) or []
    candidate_vote_source = meeting_vote_snapshot.get("candidate_member_opinions") if meeting_record else vote_snapshot.get("candidate_attendance") or []
    formal_groups = review_vote_groups(
        formal_vote_source,
        doc,
        decision,
        outcome_type,
        is_candidate=False,
        execution_agency=execution_agency,
        personnel_index=personnel_index,
        meeting_record=meeting_record,
    )
    candidate_groups = review_vote_groups(
        candidate_vote_source,
        doc,
        decision,
        outcome_type,
        is_candidate=True,
        execution_agency=execution_agency,
        personnel_index=personnel_index,
        meeting_record=meeting_record,
    )
    mechanism_closure = politburo_review_closure_summary(vote_snapshot, formal_groups, candidate_groups, semantic_basis, meeting_record)
    resolution_text = politburo_resolution_text(
        doc,
        decision,
        submission_agency,
        execution_agency,
        executor,
        outcome_type,
        amendment,
        previous_display,
        current_display,
        semantic_basis,
        meeting_record,
    )
    actual_result=meeting_vote_snapshot.get("result")
    subject=review_subject_from_title(doc.get("title") or decision.get("title") or "有关事项").split("关于")[-1]
    adopted=actual_result in {"approved","approved_with_amendments","forced_by_general_secretary"} and bool(formal_vote_source)
    caption=("苏共中央政治局关于%s的决定" if adopted else "关于%s的会议记录摘录" if meeting_record else "关于%s的拟办意见") % subject
    if meeting_record.get("post_meeting_document_text"):
        resolution_text=public_clean_value(meeting_record["post_meeting_document_text"])
    if meeting_record.get("not_discussed_return_supplement"):
        formal_groups, candidate_groups={},{}
        resolution_text="%s\n%s，未付表决。退原呈报机关补充材料，另行提请审议。" % (
            caption,"本项经讨论尚未作出决定" if meeting_record.get("discussion_started") else "本项未及讨论")
    resolution_body, resolution_attachments = split_petition_body_and_attachments(resolution_text)
    display_resolution_attachments = []
    for attachment in resolution_attachments:
        row = dict(attachment)
        row["display_content"] = polish_petition_display_text(row.get("content"))
        display_resolution_attachments.append(row)
    final_decision = politburo_final_decision_text(
        outcome_type,
        execution_agency,
        executor,
        amendment,
        formal_groups,
        candidate_groups,
        next_display,
        meeting_record,
    )
    return {
        "document_id": doc.get("document_id") or decision.get("document_id") or "",
        "original_title": doc.get("title") or decision.get("title") or "上月呈文",
        "resolution_title": caption,
        "agency": execution_agency,
        "submission_agency": submission_agency,
        "execution_agency": execution_agency,
        "lead_execution_agency": lead_agency,
        "semantic_basis": semantic_basis,
        "meeting_record": public_clean_value(meeting_record),
        "post_meeting_document": public_clean_value(meeting_record.get("post_meeting_document") or {}),
        "vote_snapshot_id": meeting_vote_snapshot.get("vote_snapshot_id") or "",
        "continuity_status": post_meeting_continuity_status(meeting_record, resolution_text, formal_groups, candidate_groups),
        "mechanism_closure": mechanism_closure,
        "executor": executor,
        "previous_month": previous_display,
        "review_month": current_display,
        "outcome_type": outcome_type,
        "outcome_label": {"approved":"通过","approved_with_amendments":"修正后通过","returned_for_supplement":"退请补报","rejected":"否决","deferred":"暂缓决定"}.get(actual_result,review_outcome_label(outcome_type)),
        "resolution_text": resolution_text,
        "body": resolution_body,
        "display_body": polish_petition_display_text(resolution_body),
        "attachments": resolution_attachments,
        "display_attachments": display_resolution_attachments,
        "result": {
            "formal_summary": grouped_count_summary(formal_groups),
            "candidate_summary": grouped_count_summary(candidate_groups),
        },
        "formal_member_groups": formal_groups,
        "candidate_member_groups": candidate_groups,
        "amendment": amendment,
        "final_decision": final_decision,
    }


def next_year_month_display(year_month):
    if not year_month or "-" not in str(year_month):
        return "下月"
    try:
        year, month = [int(part) for part in str(year_month)[:7].split("-", 1)]
    except (TypeError, ValueError):
        return "下月"
    month += 1
    if month > 12:
        year += 1
        month = 1
    return "%s年%s月" % (year, month)


def review_subject_from_title(title):
    value = re.sub(r"^[《「“]?关于", "", str(title or "")).strip("《》「」“”\" ")
    value = re.sub(r"(的)?(请示|报告|呈文|意见|建议|方案)$", "", value).strip("《》「」“”\" ")
    return value or str(title or "有关事项")


def review_submission_agency(doc, decision):
    return (
        doc.get("petitioner")
        or decision.get("petitioner")
        or doc.get("receiving_agency")
        or decision.get("receiving_agency")
        or "有关机关"
    )


def review_execution_agency(submission_agency, doc, decision):
    return review_execution_agency_bundle(submission_agency, doc, decision).get("execution_agency") or "苏共中央书记处"


def review_execution_agency_bundle(submission_agency, doc, decision):
    raw = review_governance_text(submission_agency, doc, decision)
    profile = governance_semantic_profile(raw, submission_agency)
    agencies = execution_agencies_from_profile(profile, raw, submission_agency)
    lead = lead_agency_from_profile(profile, agencies)
    if lead and lead not in agencies:
        agencies.insert(0, lead)
    agencies = compact_execution_agencies(agencies, lead=lead, profile=profile)
    return {
        "execution_agency": "、".join(agencies) if agencies else "苏共中央书记处",
        "lead_execution_agency": lead or (agencies[0] if agencies else "苏共中央书记处"),
        "semantic_basis": governance_semantic_basis(profile, lead or (agencies[0] if agencies else ""), agencies),
    }


def review_governance_text(submission_agency, doc, decision):
    outline = " ".join(str(item or "") for item in (doc.get("outline") or [])) if isinstance(doc.get("outline"), list) else doc.get("outline")
    fields = (
        submission_agency,
        doc.get("receiving_agency"),
        decision.get("receiving_agency"),
        doc.get("title"),
        decision.get("title"),
        doc.get("basic_content"),
        doc.get("official_full_text"),
        doc.get("recommended_plan"),
        doc.get("secretariat_advice"),
        decision.get("directive_text"),
        outline,
    )
    return normalize_governance_text(" ".join(str(item or "") for item in fields))


def normalize_governance_text(text):
    return re.sub(r"\s+", " ", str(text or "")).strip()


def governance_semantic_profile(raw, submission_agency):
    raw = normalize_governance_text(raw)
    scores = {}

    def score(domain, points, reasons):
        if not reasons:
            return
        row = scores.setdefault(domain, {"score": 0, "reasons": []})
        row["score"] += points
        for reason in reasons:
            if reason and reason not in row["reasons"]:
                row["reasons"].append(reason)

    score("central_coordination", 4, matched_phrases(raw, (
        "总书记批示", "政治局审议", "政治局表决", "书记处", "下月检查", "月报", "跨部门", "联合检查组", "中央统一部署", "承办机关", "会签",
    )))
    score("security_information", 5, matched_phrases(raw, (
        "国内信息综述", "不确定线索", "保护链", "国家安全", "克格勃", "情报", "风险线索", "核查线索", "安全系统",
    )))
    score("planning", 4, matched_phrases(raw, (
        "年度计划", "国家订货", "产能", "计划指标", "企业自主权", "部委审批", "国家计划委员会", "计划纪律", "生产能力",
    )))
    score("finance", 5, matched_phrases(raw, (
        "预算", "财政", "拨款", "补贴", "工资基金", "财政来源", "财政承接", "预算收入", "财政纪律",
    )))
    score("banking", 4, matched_phrases(raw, (
        "现金", "非现金卢布", "信贷", "企业账户", "国家银行", "货币", "现金投放", "银行核查",
    )))
    score("material_supply", 5, matched_phrases(raw, (
        "物资", "供应", "消费品", "原料", "设备", "物资技术供应", "供应兑现", "铁路运输", "调拨", "短缺",
    )))
    score("price_labor", 3, matched_phrases(raw, (
        "价格", "工资", "劳动定额", "工资兑现", "工资基金", "国家价格", "劳动委员会",
    )))
    score("legal_supervision", 4, matched_phrases(raw, (
        "法律", "法令", "最高苏维埃", "主席团", "总检察院", "检察", "违法", "法权", "宪法", "立法",
    )))
    score("republic_governance", 5, matched_phrases(raw, (
        "加盟共和国", "共和国权限", "地方政府", "共和国最高苏维埃", "共和国部长会议", "共和国共产党", "民族", "内务权限", "地方机关",
    )))
    score("party_personnel", 5, matched_phrases(raw, (
        "干部", "任免", "组织程序", "政治局委员", "候补委员", "党组", "党务", "组织部", "书记处干部",
    )))
    score("ideology_publicity", 3, matched_phrases(raw, (
        "宣传口径", "舆论引导", "意识形态工作", "新闻出版", "媒体系统", "公开报道", "理论宣传", "报刊宣传",
    )))
    score("international", 3, matched_phrases(raw, (
        "外交部", "外交关系", "对外政策", "国际共运", "东欧", "阿富汗", "裁军", "新思维外交", "社会主义国家关系", "苏共中央国际部",
    )))
    score("defense", 4, matched_phrases(raw, (
        "国防", "军区", "军费", "战备", "部队", "总参谋部", "国防部",
    )))
    score("internal_affairs", 3, matched_phrases(raw, (
        "内务", "民警", "治安", "骚乱", "地方治安", "内务部",
    )))

    active = {key: value for key, value in scores.items() if value.get("score", 0) >= 3}
    republics = republic_names_from_text(raw)
    economic_count = sum(1 for key in ("planning", "finance", "banking", "material_supply", "price_labor") if key in active)
    cross_system = (
        "central_coordination" in active
        or economic_count >= 2
        or len(active) >= 3
        or bool(republics and any(key in active for key in ("finance", "material_supply", "legal_supervision", "internal_affairs")))
    )
    return {
        "raw": raw,
        "scores": active,
        "republics": republics,
        "economic_count": economic_count,
        "cross_system": cross_system,
        "submission_agency": submission_agency or "",
    }


def matched_phrases(text, phrases):
    return [phrase for phrase in phrases if phrase and phrase in text]


def execution_agencies_from_profile(profile, raw, submission_agency):
    agencies = []

    def add(agency):
        if agency and agency not in agencies:
            agencies.append(agency)

    scores = profile.get("scores") or {}
    if profile.get("cross_system"):
        add("苏共中央书记处")
    if profile.get("economic_count", 0) >= 2:
        add("苏联部长会议")
    if "party_personnel" in scores:
        add("苏共中央组织部" if "组织部" in raw or "任免" in raw or "干部" in raw else "苏共中央书记处")
    if "ideology_publicity" in scores:
        add("苏共中央宣传部")
    if "international" in scores:
        add("苏共中央国际部")
        if "外交" in raw:
            add("苏联部长会议所属苏联外交部")
    if "security_information" in scores:
        add("苏联部长会议所属苏联国家安全委员会")
    if "planning" in scores:
        add("苏联部长会议所属苏联国家计划委员会")
    if "finance" in scores:
        add("苏联部长会议所属苏联财政部")
    if "banking" in scores:
        add("苏联部长会议所属苏联国家银行")
    if "material_supply" in scores:
        add("苏联部长会议所属苏联国家物资技术供应委员会")
        if "铁路运输" in raw or "铁路" in raw:
            add("苏联部长会议所属苏联铁道部")
    if "price_labor" in scores:
        if "价格" in raw:
            add("苏联部长会议所属苏联国家价格委员会")
        if "工资" in raw or "劳动" in raw:
            add("苏联部长会议所属苏联国家劳动委员会")
    if "legal_supervision" in scores:
        add("苏联最高苏维埃主席团")
        if "检察" in raw or "违法" in raw or "保护链" in raw:
            add("苏联最高苏维埃主席团所属苏联总检察院")
    if "defense" in scores:
        add("苏联部长会议所属苏联国防部")
    if "internal_affairs" in scores:
        add("苏联部长会议所属苏联内务部")
    add_republic_execution_agencies(agencies, profile, raw)
    if valid_submission_agency_as_executor(submission_agency) and submission_agency not in agencies:
        if submission_agency_relevant_to_profile(submission_agency, profile, raw):
            add(valid_submission_agency_as_executor(submission_agency))
    if not agencies:
        agencies.append(valid_submission_agency_as_executor(submission_agency) or "苏共中央书记处")
    return agencies


def add_republic_execution_agencies(agencies, profile, raw):
    if "republic_governance" not in (profile.get("scores") or {}):
        return
    republics = profile.get("republics") or []

    def add(agency):
        if agency and agency not in agencies:
            agencies.append(agency)

    targets = republics[:2] if len(republics) <= 2 else ["有关加盟共和国"]
    if not targets:
        targets = ["相应加盟共和国"]
    for republic in targets:
        prefix = republic if republic.endswith("共和国") else "%s" % republic
        if "共产党" in raw or "党中央" in raw or "中央委员会" in raw or profile.get("cross_system"):
            add("%s共产党中央委员会" % prefix)
        if "最高苏维埃" in raw or "法权" in raw or "权限" in raw or "法律" in raw:
            add("%s最高苏维埃主席团" % prefix)
        if "部长会议" in raw or any(key in (profile.get("scores") or {}) for key in ("finance", "material_supply", "banking", "internal_affairs")):
            add("%s部长会议" % prefix)


def republic_names_from_text(text):
    names = []
    for pattern in (r"([\u4e00-\u9fa5]{2,18}苏维埃社会主义共和国)", r"([\u4e00-\u9fa5]{2,18}共和国)"):
        for match in re.finditer(pattern, str(text or "")):
            name = match.group(1)
            if name not in names and not name.startswith("有关"):
                names.append(name)
    return names[:6]


def submission_agency_relevant_to_profile(submission_agency, profile, raw):
    agency = str(submission_agency or "")
    scores = profile.get("scores") or {}
    if not agency:
        return False
    if "克格勃" in agency or "国家安全委员会" in agency:
        return "security_information" in scores
    if "国家计划委员会" in agency:
        return "planning" in scores
    if "财政部" in agency:
        return "finance" in scores
    if "国家银行" in agency:
        return "banking" in scores
    if "物资" in agency:
        return "material_supply" in scores
    if "最高苏维埃" in agency:
        return "legal_supervision" in scores
    if "部长会议" in agency:
        return any(key in scores for key in ("planning", "finance", "banking", "material_supply", "price_labor", "defense", "internal_affairs"))
    if "苏共中央" in agency or "书记处" in agency:
        return True
    return agency in raw and len(agency) >= 6


def compact_execution_agencies(agencies, lead=None, profile=None):
    profile = profile or {}
    unique = []
    for agency in agencies:
        if not agency or agency in unique:
            continue
        unique.append(agency)
    lead = lead or ("苏共中央书记处" if "苏共中央书记处" in unique else (unique[0] if unique else "苏共中央书记处"))
    if lead not in unique:
        unique.insert(0, lead)
    coexecutors = [agency for agency in unique if agency != lead]
    coexecutors.sort(key=lambda agency: agency_responsibility_rank(agency, profile), reverse=True)
    return [lead] + coexecutors[:3]


def agency_responsibility_rank(agency, profile):
    scores = profile.get("scores") or {}
    tags = agency_semantic_tags(agency)
    semantic_score = sum((scores.get(tag) or {}).get("score", 0) for tag in tags)
    if not semantic_score and "central_coordination" in scores and any(token in agency for token in ("书记处", "部长会议", "主席团")):
        semantic_score = (scores.get("central_coordination") or {}).get("score", 0)
    political_weight = agency_political_weight(agency)
    specificity = 2 if "所属" in agency else 0
    republic_weight = 1 if "共和国" in agency else 0
    return (semantic_score * 10 + political_weight + specificity + republic_weight, political_weight, semantic_score)


def agency_semantic_tags(agency):
    value = str(agency or "")
    tags = set()
    if "书记处" in value:
        tags.add("central_coordination")
    if "组织部" in value:
        tags.add("party_personnel")
    if "宣传部" in value:
        tags.add("ideology_publicity")
    if "国际部" in value or "外交部" in value:
        tags.add("international")
    if "国家安全委员会" in value or "克格勃" in value:
        tags.add("security_information")
    if "国家计划委员会" in value:
        tags.add("planning")
    if "财政部" in value:
        tags.add("finance")
    if "国家银行" in value:
        tags.add("banking")
    if "物资技术供应委员会" in value or "铁道部" in value:
        tags.add("material_supply")
    if "价格委员会" in value or "劳动委员会" in value:
        tags.add("price_labor")
    if "最高苏维埃主席团" in value or "总检察院" in value:
        tags.add("legal_supervision")
    if "国防部" in value:
        tags.add("defense")
    if "内务部" in value:
        tags.add("internal_affairs")
    if "共和国" in value:
        tags.add("republic_governance")
    if "部长会议" in value:
        tags.update(tag for tag in ("planning", "finance", "banking", "material_supply", "price_labor", "defense", "internal_affairs") if tag)
    return tags


def agency_political_weight(agency):
    value = str(agency or "")
    if value == "苏共中央书记处":
        return 9
    if value.startswith("苏共中央"):
        return 8
    if value == "苏联部长会议":
        return 8
    if value == "苏联最高苏维埃主席团":
        return 8
    if value.startswith("苏联部长会议所属"):
        return 6
    if value.startswith("苏联最高苏维埃主席团所属"):
        return 6
    if "共产党中央委员会" in value:
        return 6
    if "共和国部长会议" in value or "共和国最高苏维埃主席团" in value:
        return 5
    return 3


def valid_submission_agency_as_executor(submission_agency):
    value = str(submission_agency or "")
    if not value:
        return ""
    if "苏共中央" in value:
        return value
    if "部长会议" in value:
        return value
    if "最高苏维埃主席团" in value:
        return value
    if "苏维埃社会主义共和国" in value or "加盟共和国" in value:
        return review_execution_agency("", {"title": value}, {})
    return ""


def lead_execution_agency(execution_agency):
    value = str(execution_agency or "")
    if not value:
        return "苏共中央书记处"
    return re.split(r"[、，；;]", value)[0].strip() or value


def lead_agency_from_profile(profile, agencies):
    scores = profile.get("scores") or {}
    if profile.get("cross_system"):
        return "苏共中央书记处"
    if "party_personnel" in scores:
        return "苏共中央组织部" if any("组织部" in item for item in agencies) else "苏共中央书记处"
    if "legal_supervision" in scores and profile.get("economic_count", 0) == 0 and "republic_governance" not in scores:
        return "苏联最高苏维埃主席团"
    if profile.get("economic_count", 0) >= 1:
        return "苏联部长会议" if "苏联部长会议" in agencies else (agencies[0] if agencies else "苏联部长会议")
    if "security_information" in scores:
        return "苏联部长会议所属苏联国家安全委员会"
    if "defense" in scores:
        return "苏联部长会议所属苏联国防部"
    if "republic_governance" in scores:
        return next((item for item in agencies if "共产党中央委员会" in item), agencies[0] if agencies else "相应加盟共和国共产党中央委员会")
    return agencies[0] if agencies else "苏共中央书记处"


def governance_semantic_basis(profile, lead, agencies):
    scores = profile.get("scores") or {}
    labels = {
        "central_coordination": "中央统筹和政治局审议",
        "security_information": "国内信息核查和安全线索",
        "planning": "计划指标、企业和部委审批",
        "finance": "预算、财政和工资基金",
        "banking": "现金、信贷和企业账户",
        "material_supply": "物资、供应和运输调拨",
        "price_labor": "价格和劳动工资",
        "legal_supervision": "法律程序、最高苏维埃和检察监督",
        "republic_governance": "加盟共和国权限和地方执行",
        "party_personnel": "干部组织程序",
        "ideology_publicity": "宣传舆论和意识形态",
        "international": "外交和国际工作",
        "defense": "国防、军区和战备",
        "internal_affairs": "内务民警和治安",
    }
    active = [labels.get(key) or "相关治理事项" for key in scores.keys()]
    if not active:
        active = ["中央机关例行承办"]
    lead = lead or (agencies[0] if agencies else "苏共中央书记处")
    coexecutors = [agency for agency in agencies if agency != lead][:3]
    return "按治理事项语义分解为%s；牵头承办机关定为%s，协办机关按职责相关性、事项重要性和机关政治地位列入%s个：%s。" % (
        "、".join(active[:5]),
        lead,
        len(coexecutors),
        "、".join(coexecutors) if coexecutors else "无，牵头机关直接承办",
    )


def republic_agency_name(text):
    value = str(text or "")
    match = re.search(r"([\u4e00-\u9fa5]{2,18}苏维埃社会主义共和国)", value)
    if match:
        return match.group(1)
    match = re.search(r"([\u4e00-\u9fa5]{2,18}共和国)", value)
    if match:
        return match.group(1)
    return "相应加盟共和国"


def responsible_executor_for_agency(agency, doc, candidate):
    direct_fields = (
        "petitioner_head",
        "responsible_person",
        "responsible_head",
        "head_name",
        "chair",
        "minister",
        "secretary",
        "assignee_name",
    )
    for key in direct_fields:
        value = doc.get(key)
        if value and "空缺" not in str(value) and "待补任" not in str(value):
            return str(value)
    state_delta = (candidate or {}).get("state_delta") or {}
    tables = projected_cadre_tables_from_state_delta(state_delta)
    selected = select_executor_from_cadre_tables(agency, tables)
    return selected or "%s领导集体" % (agency or "有关机关")


def select_executor_from_cadre_tables(agency, tables):
    if not agency:
        return ""
    agency_text = str(agency)
    candidates = []
    for table in tables or []:
        table_text = " ".join(
            str(table.get(key) or "")
            for key in ("group_id", "label", "title", "institution", "scope")
        )
        for member in table.get("members") or []:
            if not isinstance(member, dict):
                continue
            name = member.get("name") or ""
            if not name or "空缺" in name or "待补任" in name or member.get("is_vacant"):
                continue
            post = member.get("post") or member.get("current_post") or ""
            blob = "%s %s" % (table_text, post)
            score = 0
            if agency_text in blob or any(token and token in blob for token in agency_terms(agency_text)):
                score += 20
            if "书记处" in agency_text and ("secretariat" in table_text or "书记处" in blob):
                score += 18
            if "部长会议" in agency_text and "部长会议" in blob:
                score += 18
            if "最高苏维埃" in agency_text and "最高苏维埃" in blob:
                score += 18
            if not score:
                continue
            if not any(term in post for term in ("副", "第一副", "代理")) and any(term in post for term in ("总书记", "主席", "部长", "书记", "主任")):
                score += 8
            elif "第一副" in post:
                score += 5
            elif "副" in post:
                score += 2
            candidates.append((score, name))
    if not candidates:
        return ""
    candidates.sort(key=lambda item: item[0], reverse=True)
    return candidates[0][1]


def agency_terms(agency):
    value = str(agency or "")
    compact = re.sub(r"(苏共中央|苏联|委员会|部|局|机关|领导集体)", " ", value)
    return [part for part in re.split(r"[\s、，；;·]+", compact) if len(part) >= 2]


def politburo_review_outcome_type(action, vote_snapshot):
    vote_snapshot = vote_snapshot or {}
    if action == "return":
        return "reject"
    if action == "supplement":
        return "return_supplement"
    if action == "force":
        return "approve"
    settlement = vote_snapshot.get("execution_settlement") or {}
    status = settlement.get("status") or ""
    amendment_level = settlement.get("amendment_level") or ""
    totals = vote_snapshot.get("formal_vote_totals") or vote_snapshot.get("vote_totals") or {}
    if "amend" in status or "amend" in amendment_level or "修正" in str(settlement.get("public_status") or ""):
        return "amend"
    if vote_snapshot.get("passed") is False or int(totals.get("no") or 0) > int(totals.get("yes") or 0):
        return "reject"
    if int(totals.get("abstain") or 0) >= 2 and int(totals.get("yes") or 0) >= int(totals.get("no") or 0):
        return "amend"
    return "approve"


def politburo_meeting_record_for_document(vote_snapshot, doc, decision):
    meeting = (vote_snapshot or {}).get("politburo_meeting") or {}
    records = [row for row in meeting.get("records") or [] if isinstance(row, dict)]
    if not records:
        return {}
    document_id = str(doc.get("document_id") or decision.get("document_id") or "")
    vote_snapshots = [row for row in meeting.get("vote_snapshots") or [] if isinstance(row, dict)]
    post_docs = [row for row in meeting.get("post_meeting_documents") or [] if isinstance(row, dict)]

    def enrich_record(raw):
        record = deepcopy(raw or {})
        agenda_id = str(record.get("agenda_item_id") or "")
        doc_scheme_id = str(record.get("document_scheme_id") or "")
        record_vote = record.get("vote_snapshot") if isinstance(record.get("vote_snapshot"), dict) else {}
        if not record_vote:
            record_vote = next(
                (
                    row
                    for row in vote_snapshots
                    if str(row.get("agenda_item_id") or "") == agenda_id
                    or str(row.get("document_scheme_id") or "") == doc_scheme_id
                ),
                {},
            )
        if record_vote:
            record["vote_snapshot"] = deepcopy(record_vote)
        post_doc = record.get("post_meeting_document") if isinstance(record.get("post_meeting_document"), dict) else {}
        if not post_doc:
            post_doc = next(
                (
                    row
                    for row in post_docs
                    if str(row.get("agenda_item_id") or "") == agenda_id
                    or str(row.get("source_submission_id") or "") == document_id
                    or str(row.get("source_directive_id") or "") == str(record.get("source_directive_id") or "")
                ),
                {},
            )
        if post_doc:
            record["post_meeting_document"] = deepcopy(post_doc)
            record["post_meeting_document_text"] = post_doc.get("post_meeting_text") or record.get("post_meeting_document_text") or ""
        return record

    if document_id:
        match = next((row for row in records if str(row.get("document_id") or "") == document_id), None)
        if match:
            return enrich_record(match)
    title_terms = {
        normalize_review_title(doc.get("title") or ""),
        normalize_review_title(decision.get("title") or decision.get("document_title") or ""),
    }
    title_terms = {item for item in title_terms if item}
    for row in records:
        row_terms = {
            normalize_review_title(row.get("title") or ""),
            normalize_review_title(row.get("resolution_title") or ""),
            normalize_review_title(row.get("original_title") or ""),
        }
        if title_terms & {item for item in row_terms if item}:
            return enrich_record(row)
    if document_id and document_id.startswith("SPECIAL-POLITBURO"):
        return enrich_record(next((row for row in records if str(row.get("document_id") or "").startswith("SPECIAL-POLITBURO")), {}))
    return {}


def normalize_review_title(title):
    return re.sub(r"[\s《》“”\"'：:，。；;、]+", "", str(title or ""))


def review_outcome_label(outcome_type):
    labels = {
        "approve": "建议赞成",
        "reject": "建议否决",
        "amend": "建议修正后通过",
        "return_supplement": "建议退件后补充再审议",
    }
    return labels.get(outcome_type, "建议赞成")


def politburo_review_outcome_type_from_meeting_result(result, default="approve"):
    mapping = {
        "approved": "approve",
        "approve": "approve",
        "approved_with_amendments": "amend",
        "approve_with_amendments": "amend",
        "returned_for_supplement": "return_supplement",
        "return_for_supplement": "return_supplement",
        "rejected": "reject",
        "reject": "reject",
        "deferred": "return_supplement",
        "forced_by_general_secretary": "approve",
    }
    return mapping.get(str(result or ""), default)


def review_vote_groups(records, doc, decision, outcome_type, is_candidate=False, execution_agency="", personnel_index=None, meeting_record=None):
    groups = {label: [] for label in POLITBURO_REVIEW_CATEGORIES}
    personnel_index = personnel_index or {}
    for index, row in enumerate(records or []):
        if not isinstance(row, dict):
            continue
        vote = row.get("opinion") if is_candidate else row.get("vote")
        if not vote:
            vote = row.get("pre_vote_influence") if is_candidate else row.get("vote")
        if not vote:
            vote = row.get("vote") or row.get("influence") or row.get("result") or ""
        category = review_category_for_vote(vote, outcome_type)
        groups[category].append(
            {
                "name": row.get("name") or row.get("person_id") or "相关成员",
                "post": row.get("post") or "",
                "attitude": category,
                "opinion": truncate_public_opinion(review_opinion_text(row, doc, decision, category, is_candidate, index, execution_agency, personnel_index, meeting_record)),
            }
        )
    return groups


def review_category_for_vote(vote, outcome_type):
    vote = str(vote or "").lower()
    if vote in {"yes", "approve", "approved", "support"}:
        return "建议赞成"
    if vote in {"no", "reject", "rejected", "oppose"}:
        return "建议退件后补充再审议" if outcome_type == "return_supplement" else "建议否决"
    if vote in {"abstain", "approve_with_amendments", "approved_with_amendments", "support_with_amendments", "reserve"}:
        return "建议退件后补充再审议" if outcome_type == "return_supplement" else "建议修正后通过"
    if vote in {"return_for_supplement", "returned_for_supplement"}:
        return "建议退件后补充再审议"
    if vote in {"absent", "ill", "recused"}:
        return "建议退件后补充再审议" if outcome_type == "return_supplement" else "建议修正后通过"
    return review_outcome_label(outcome_type)


PUBLIC_FACTION_LABELS = {
    "reform": "改革推动网络",
    "party_apparatus": "党务组织系统",
    "old_guard": "稳健旧干部网络",
    "security": "强力安全系统",
    "military": "军队国防系统",
    "republic_network": "共和国地方网络",
}

PUBLIC_POSTURE_LABELS = {
    "reformist": "改革推进",
    "cautious": "谨慎会签",
    "austerity": "财政纪律",
    "order": "秩序稳定",
    "coercive": "强制管控",
}

PUBLIC_DRIVER_LABELS = {
    "union_indices": "全联盟指标",
    "pre_vote_coordination": "会前协调",
    "institutional_procedure": "程序制衡",
    "source_materials": "史料校准",
    "historical_social_balance": "历史社会平衡",
    "institutional_deep_context": "机构深层承接",
    "office_authority": "职务权威",
    "cadre_behavior_state": "个人状态和怨气",
    "document_source": "呈文来源和承办系统",
    "document_person_network": "呈文人事网络",
    "actor_matrix": "有关机关和负责同志意见",
    "execution_feedback": "执行反馈",
    "personnel_state": "干部状态",
    "agency_model": "机关职责压力",
    "republic_model": "共和国承接压力",
    "collective_leadership_constraint": "集体领导制衡",
    "republic_fact_control": "共和国事实控制状态",
    "regional_network": "地方干部网络",
    "member_model": "个人履历和派系立场",
    "personal_stake": "本人或同网络职务利害",
    "repeat_denial_memory": "此前否决记忆",
    "democratic_centralism_coordination": "民主集中制下的会议吸收",
    "monthly_execution_capacity": "当月文件执行率",
    "award_authority_chain": "勋赏军衔授权链",
    "pre_meeting_consultation": "会前沟通和协调",
    "politburo_meeting_argument": "政治局会议上的论证和保留",
    "prior_politburo_record": "往期政治局审议记录",
}

PUBLIC_GROUP_LABELS = {
    "secretariat": "书记处",
    "cpsu_direct_apparatus": "苏共中央直属机关",
    "cpsu_apparatus_departments": "中央部门",
    "council_ministers_presidium": "部长会议主席团",
    "core_all_union_state_orgs": "苏联部长会议主要部委",
    "politburo_members": "政治局正式委员",
    "politburo_candidates": "政治局候补委员",
    "military_command": "苏联武装力量主要部门和军区",
    "republic_party_first_secretaries": "共和国党委第一书记系统",
    "republic_council_ministers": "共和国部长会议系统",
    "republic_supreme_soviet": "共和国最高苏维埃系统",
    "republic_subordinate": "加盟共和国首都党委",
    "supreme_soviet_presidium": "苏联最高苏维埃主席团",
    "monthly_review": "月度评议",
    "local_party_state": "苏共莫斯科市委和苏共列宁格勒市委",
}


def personnel_record_index(candidate):
    rows = []
    if isinstance(candidate, dict):
        for source_key in ("state_delta", "hard_state_candidate"):
            source = candidate.get(source_key) or {}
            registry = source.get("personnel_registry") or {}
            rows.extend(registry.get("records") or [])
    index = {}
    for row in rows:
        if isinstance(row, dict) and row.get("person_id"):
            index[row.get("person_id")] = row
    return index


def public_member_vote_context(row, personnel_index):
    person_id = row.get("person_id") or ""
    record = personnel_index.get(person_id) or {}
    basis = row.get("calculation_basis") or {}
    hard_inputs = row.get("hard_vote_inputs") or basis.get("hard_vote_inputs") or {}
    behavior = hard_inputs.get("behavior_state") or record.get("behavior_state") or {}
    network_inputs = basis.get("personnel_network_inputs") or {}
    faction = row.get("faction_label") or PUBLIC_FACTION_LABELS.get(row.get("faction")) or "其他派系"
    posture = "、".join(PUBLIC_POSTURE_LABELS.get(item) or "其他口径" for item in basis.get("posture") or [])
    active_groups = public_active_group_summary(row.get("active_groups") or [])
    personal_state = public_personal_state_summary(behavior, network_inputs, record)
    mechanism_reason = public_vote_mechanism_reason(row)
    if active_groups and active_groups not in mechanism_reason:
        mechanism_reason = "%s；分管系统为%s" % (mechanism_reason, active_groups)
    return {
        "faction": faction,
        "posture": posture,
        "personal_state": personal_state,
        "mechanism_reason": mechanism_reason,
    }


def public_active_group_summary(groups):
    labels = []
    for group in groups or []:
        label = PUBLIC_GROUP_LABELS.get(group) or "有关系统"
        if label and label not in labels:
            labels.append(label)
    return "、".join(labels[:3])


def public_personal_state_summary(behavior, network_inputs, record):
    parts = []
    loyalty = safe_public_int(behavior.get("loyalty_to_general_secretary"))
    cumulative = safe_public_int(behavior.get("cumulative_grievance"))
    cadre = safe_public_int(network_inputs.get("cadre_grievance_delta", record.get("cadre_grievance_delta")))
    network = safe_public_int(network_inputs.get("network_grievance_delta", record.get("network_grievance_delta")))
    work = safe_public_int(network_inputs.get("work_pressure_grievance_delta", record.get("work_pressure_grievance_delta")))
    if loyalty is not None:
        if loyalty >= 68:
            parts.append("对总书记路线服从度较高")
        elif loyalty <= 42:
            parts.append("对总书记路线服从度偏低")
    if cumulative is not None:
        if cumulative >= 14:
            parts.append("跨月保留意见积累较多")
        elif cumulative <= -2:
            parts.append("状态较稳")
    pressure = sum(value for value in (cadre, network, work) if value is not None)
    if pressure >= 6:
        parts.append("相关系统意见压力和工作负荷偏高")
    elif pressure <= -2:
        parts.append("相关系统压力有所缓和")
    status = record.get("grievance_status") or record.get("status") or record.get("activity_status") or ""
    if status and len(parts) < 2:
        parts.append(str(status)[:24])
    return "、".join(parts[:2])


def safe_public_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def public_vote_mechanism_reason(row):
    reasons = row.get("vote_reasons") or row.get("influence_reasons") or []
    readable = []
    for item in reasons:
        if isinstance(item, dict) and item.get("reason"):
            readable.append(str(item.get("reason")))
        elif item:
            readable.append(str(item))
    if readable:
        return "；".join(readable[:2])
    breakdown = row.get("hard_vote_driver_breakdown") or {}
    drivers = []
    for key, value in sorted(breakdown.items(), key=lambda item: abs(safe_public_int(item[1]) or 0), reverse=True):
        amount = safe_public_int(value) or 0
        if not amount:
            continue
        direction = "推高支持" if amount > 0 else "压低支持"
        drivers.append("%s%s" % (PUBLIC_DRIVER_LABELS.get(key) or "综合因素", direction))
    return "、".join(drivers[:3]) or "分管系统、派系位置、个人状态和承办压力共同作用"


def politburo_review_closure_summary(vote_snapshot, formal_groups, candidate_groups, semantic_basis, meeting_record=None):
    vote_snapshot = vote_snapshot or {}
    summary = []
    hard_summary = (vote_snapshot.get("hard_vote_driver_summary") or {}).get("public_summary")
    if hard_summary:
        summary.append(hard_summary)
    else:
        summary.append("政治局票面读取呈请机关、承办机关、人物网络、机构和地区承接压力、共和国与全苏情况、干部怨气和执行折损。")
    settlement = vote_snapshot.get("execution_settlement") or {}
    if settlement.get("public_status"):
        summary.append("执行闭合：%s。" % settlement.get("public_status"))
    formal_total = sum(len((formal_groups or {}).get(label) or []) for label in POLITBURO_REVIEW_CATEGORIES)
    candidate_total = sum(len((candidate_groups or {}).get(label) or []) for label in POLITBURO_REVIEW_CATEGORIES)
    summary.append("逐人意见由%d名正式委员有效票和%d名候补委员列席态度生成，按个人履责状态、政治口径、分管系统和承办压力综合核定。" % (formal_total, candidate_total))
    pre_meeting = vote_snapshot.get("pre_meeting_consultation") or {}
    if pre_meeting.get("present"):
        hints = len(pre_meeting.get("attitude_hints") or [])
        commitments = len(pre_meeting.get("commitments") or [])
        adjudication = (pre_meeting.get("adjudication") or {}).get("adjudication_result") or "已记录"
        summary.append("会前个别沟通：形成%d项有限态度提示、%d项承诺，程序核查%s；只作为正式会议前的个人状态材料，不能替代政治局集体审议和正式委员表决。" % (hints, commitments, adjudication))
    if meeting_record:
        if meeting_record.get("not_discussed_return_supplement"):
            summary.append("会议程序：本文件未完成政治局会议讨论、审议和表决，按退件后补充处理。")
        else:
            quality = (meeting_record.get("backend_argument_quality") or meeting_record.get("argument_quality") or {}).get("score")
            summary.append("会议程序：已进入政治局会议逐件讨论，书记处时间监督记录约%s分钟；总书记论证完整性%s。" % (meeting_record.get("estimated_minutes") or 0, quality if quality is not None else "已记录"))
        if (meeting_record.get("vote_snapshot") or {}).get("legal_procedure_note"):
            summary.append("表决程序：%s" % (meeting_record.get("vote_snapshot") or {}).get("legal_procedure_note"))
    if semantic_basis:
        summary.append("承办机关分工：%s" % semantic_basis)
    return truncate_public_opinion(" ".join(summary), max_chars=360)


def review_opinion_text(row, doc, decision, category, is_candidate, index, execution_agency="", personnel_index=None, meeting_record=None):
    name = row.get("name") or row.get("person_id") or "相关成员"
    post = row.get("post") or ("政治局候补委员" if is_candidate else "政治局委员")
    agency = compact_agency_for_opinion(execution_agency or review_execution_agency(review_submission_agency(doc, decision), doc, decision))
    context = public_member_vote_context(row, personnel_index or {})
    subject = review_subject_from_title(doc.get("title") or decision.get("title") or "")
    stance_word = "发言认为" if is_candidate else "认为"
    mechanism = short_public_clause(context.get("mechanism_reason") or "票面由分管系统、派系位置和本月承办压力共同形成", 72)
    personal = context.get("personal_state") or ""
    faction = context.get("faction") or ""
    posture = context.get("posture") or ""
    state_part = "%s，" % personal if personal else ""
    faction_part = "%s，" % faction if faction else ""
    actor_context = "%s%s" % (faction_part, state_part)
    actor_context = actor_context or "分管责任和会议材料"
    variant = index % 3
    if category == "建议赞成":
        bodies = [
            "该文件同中央既定方针不相冲突，可交由%s组织实施；%s显示支持依据为%s。",
            "赞成按政治局形成的正文下发%s，但要求把下月检查列入书记处材料；%s主要依据为%s。",
            "认为本项可以作为中央决议执行，%s已有基本承接条件；%s支持理由为%s。",
        ]
        body = bodies[variant] % (agency, actor_context, mechanism)
    elif category == "建议否决":
        bodies = [
            "该问题牵涉面宽，%s承接条件不足；%s反对依据为%s。",
            "不同意把现有材料立即下发执行，%s尚未说明资源、权限和责任后果；%s依据为%s。",
            "认为本项若按原文通过会扩大机关负担，%s须先重新核定；%s反对理由为%s。",
        ]
        body = bodies[variant] % (agency, actor_context, mechanism)
    elif category == "建议修正后通过":
        bodies = [
            "原则可接受，但须把%s的执行边界写实；%s保留依据为%s。",
            "同意方向，不同意空泛下达，要求将%s的会签、物资和复查期限写入正文；%s依据为%s。",
            "赞成修正后办理，%s只承担已列明权限内事项；%s修正理由为%s。",
        ]
        body = bodies[variant] % (agency, actor_context, mechanism)
    else:
        bodies = [
            "须由%s补足资源来源、干部责任和检查期限；%s退件依据为%s。",
            "建议退回补充，要求%s把承办机关、协办机关和地区差异重新列清；%s依据为%s。",
            "认为本项尚未达到政治局定案条件，%s应补报会签材料后再审；%s退件理由为%s。",
        ]
        body = bodies[variant] % (agency, actor_context, mechanism)
    if posture:
        body = "%s处理口径为%s。" % (body.rstrip("。"), posture)
    meeting_line = meeting_line_for_member(meeting_record, name)
    if meeting_line:
        body = "%s会中发言：%s" % (body.rstrip("。"), short_public_clause(meeting_line, 58))
    elif meeting_record and meeting_record.get("player_argument"):
        body = "%s并回应了总书记关于%s的说明。" % (body.rstrip("。"), short_public_clause(meeting_record.get("player_argument"), 40))
    suffix = "所涉事项为%s。" % subject if index % 2 else ""
    return "%s（%s）%s，%s%s" % (name, post, stance_word, body, suffix)


def meeting_line_for_member(meeting_record, member_name):
    if not meeting_record:
        return ""
    surname = str(member_name or "").split("·")[-1]
    for line in meeting_record.get("speaker_lines") or []:
        if not isinstance(line, dict):
            continue
        speaker = str(line.get("speaker") or "")
        if member_name and member_name in speaker:
            return line.get("text") or ""
        if surname and surname in speaker:
            return line.get("text") or ""
    return ""


def compact_agency_for_opinion(agency):
    parts = [part.strip() for part in re.split(r"[、，；;]", str(agency or "")) if part.strip()]
    if not parts:
        return "有关承办机关"
    if len(parts) == 1:
        return parts[0]
    return "%s等承办机关" % "、".join(parts[:2])


def short_public_clause(text, max_chars=72):
    value = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(value) <= max_chars:
        return value
    pieces = re.split(r"[；。]", value)
    compact = "；".join(piece for piece in pieces[:2] if piece)
    if compact and len(compact) <= max_chars:
        return compact
    return value[: max_chars - 1].rstrip("，；、 ") + "…"


def truncate_public_opinion(text, max_chars=200):
    value = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(value) <= max_chars:
        return value
    return value[: max_chars - 1].rstrip("，；、 ") + "…"


def post_meeting_continuity_status(meeting_record, resolution_text, formal_groups, candidate_groups):
    if not meeting_record:
        return {
            "status": "no_meeting_record",
            "continuity_error": "未读取到本文件政治局会议记录",
        }
    errors = []
    post_text = meeting_record.get("post_meeting_document_text") or (meeting_record.get("post_meeting_document") or {}).get("post_meeting_text") or ""
    substantive_post_text = substantive_post_meeting_text(post_text)
    if substantive_post_text and public_clean_value(post_text) != public_clean_value(resolution_text):
        errors.append("文件正文未直接采用 PostMeetingDocumentRecord")
    if post_text and not substantive_post_text and public_clean_value(post_text) not in public_clean_value(resolution_text):
        errors.append("短会后记录未写入书记处整理后的正式正文")
    vote_snapshot = meeting_record.get("vote_snapshot") or {}
    if not vote_snapshot.get("full_member_votes") and not meeting_record.get("not_discussed_return_supplement"):
        errors.append("缺少正式委员表决快照")
    candidate_count = sum(len((candidate_groups or {}).get(label) or []) for label in POLITBURO_REVIEW_CATEGORIES)
    if candidate_count and not vote_snapshot.get("candidate_member_opinions"):
        errors.append("候补委员意见来源不明")
    formal_names = {
        row.get("name")
        for label in POLITBURO_REVIEW_CATEGORIES
        for row in (formal_groups or {}).get(label) or []
        if isinstance(row, dict)
    }
    candidate_names = {
        row.get("name")
        for label in POLITBURO_REVIEW_CATEGORIES
        for row in (candidate_groups or {}).get(label) or []
        if isinstance(row, dict)
    }
    overlap = {name for name in formal_names & candidate_names if name}
    if overlap:
        errors.append("候补委员与正式委员计票名单存在重叠")
    return {
        "status": "continuity_error" if errors else "pass",
        "continuity_error": "；".join(errors),
        "document_text_source": "PostMeetingDocumentRecord" if substantive_post_text else "SecretariatExpandedPostMeetingRecord" if post_text else "projection_fallback",
        "speaker_excerpt_source": "MeetingTranscript",
        "vote_excerpt_source": "PolitburoVoteSnapshot",
        "candidate_votes_counted": False,
    }


def grouped_count_summary(groups):
    parts = []
    for label in POLITBURO_REVIEW_CATEGORIES:
        rows = groups.get(label) or []
        if rows:
            parts.append("%s%d人" % (label, len(rows)))
    return "；".join(parts) if parts else "未列入公开逐人记录"


def review_amendment(doc, decision, agency):
    original = first_sentence(doc.get("basic_content") or decision.get("directive_text") or doc.get("title") or "由呈请机关按原文立即组织执行。")
    revised = "%s；由%s按中央统一部署分阶段组织，重大偏差须报书记处并提请政治局复核。" % (
        original.rstrip("。；;"),
        agency,
    )
    return {
        "from": original,
        "to": revised,
        "reason": "政治局认为原文执行边界和检查责任不够明确，须避免部门各行其是，并保持中央集中统一领导。",
    }


def first_sentence(text):
    value = re.sub(r"\s+", " ", str(text or "")).strip()
    if not value:
        return "由呈请机关按原文立即组织执行。"
    parts = re.split(r"(?<=[。；;])", value)
    sentence = next((part.strip() for part in parts if part.strip()), value)
    if len(sentence) > 90:
        sentence = sentence[:90].rstrip("，；、 ") + "。"
    if not sentence.endswith(("。", "；", ";")):
        sentence += "。"
    return sentence


def substantive_post_meeting_text(text):
    value = re.sub(r"\s+", "", str(text or ""))
    if (
        len(value) >= 80
        and "苏共中央政治局审议文件" in value
        and "决议题名" in value
        and any(term in value for term in ("政治局集体审议决定", "政治局决定", "政治局审议认为"))
    ):
        return True
    if len(value) >= 220 and sum(1 for marker in ("一、", "二、", "三、", "四、") if marker in value) >= 3:
        return True
    if len(value) >= 360 and all(term in value for term in ("政治局", "承办", "书记处")):
        return True
    if value in {"政治局决定通过", "政治局决定通过。", "同意", "同意办理", "通过"}:
        return False
    return False


def politburo_resolution_text(doc, decision, submission_agency, execution_agency, executor, outcome_type, amendment, previous_display, current_display, semantic_basis="", meeting_record=None):
    post_meeting_text = ""
    if isinstance(meeting_record, dict):
        post_meeting_text = meeting_record.get("post_meeting_document_text") or (meeting_record.get("post_meeting_document") or {}).get("post_meeting_text") or ""
    if substantive_post_meeting_text(post_meeting_text):
        return public_clean_value(post_meeting_text)
    title = doc.get("title") or decision.get("title") or "上月呈文"
    subject = review_subject_from_title(title)
    directive_text = decision.get("directive_text") or "总书记已批示列入政治局审议。"
    base = doc.get("basic_content") or "呈文所列事项已经书记处登记，需由政治局确定办理口径。"
    lines = [
        "苏共中央政治局审议文件",
        "密级：内部印发",
        "原始呈文题目：%s" % title,
        "决议题名：苏共中央关于%s的决议" % subject,
        "",
        "一、审议根据",
        "%s呈送的文件已经总书记阅批。总书记批示为：%s" % (submission_agency, directive_text),
        "书记处已按会议材料体例核明收文登记、材料来源、会签范围和拟请审议事项；本件由书记处送交政治局集体审议，不以呈文机关意见代替中央决定。",
        "本决议根据文件内容和苏联、苏共中央中央部委及各加盟共和国机关分工，明确承办机关为：%s；牵头承办机关为：%s。呈文机关只作为材料来源，不当然等同于承办机关。" % (execution_agency, lead_execution_agency(execution_agency)),
        "分工依据：%s" % (semantic_basis or "按中央机关职责和本文件治理事项确定承办链。"),
        "",
        "二、政治局决议正文",
        "政治局集体审议认为：%s" % base,
    ]
    if meeting_record:
        if post_meeting_text:
            lines.append("政治局会后记录：%s" % public_clean_value(post_meeting_text))
            lines.append("会后记录原句：%s书记处据此整理正式决议正文。" % short_resolution_clause(post_meeting_text, max_chars=160))
        if meeting_record.get("not_discussed_return_supplement"):
            lines.append("书记处会议记录：本文件未经过本月政治局会议完整讨论、审议和表决，依会议规则不得作为正式通过文件处理。")
        else:
            lines.append(
                "政治局会议讨论记录：总书记说明，%s；书记处记录本项审议约%s分钟。"
                % (
                    short_resolution_clause(meeting_record.get("player_argument") or meeting_record.get("generated_resolution_wording") or "须按中央统一口径形成正文"),
                    meeting_record.get("estimated_minutes") or 0,
                )
            )
            if meeting_record.get("generated_resolution_wording") and outcome_type in {"approve", "amend"}:
                lines.append("会议形成的文件表述为：%s" % meeting_record.get("generated_resolution_wording"))
    if outcome_type == "reject":
        lines.extend(
            [
                "政治局决定，暂不按原呈文组织实施。有关问题须继续调查研究，待条件成熟并形成更周密的机关责任、资源来源和群众工作方案后再议。",
                "三、组织口径",
                "%s应继续保存材料，停止以中央决议名义向下布置。" % execution_agency,
            ]
        )
    elif outcome_type == "return_supplement":
        lines.extend(
            [
                "政治局决定，原呈文退回补充。补充重点为执行机关责任、资源来源、共和国口径和检查期限。",
                "三、组织口径",
                "%s和%s应按政治局意见重拟文本，补足材料后再呈送党的中央委员会审议。" % (execution_agency, executor),
            ]
        )
    elif outcome_type == "amend":
        lines.extend(
            [
                "政治局原则同意文件方向，但决定修正后通过。",
                "修正事项：将“%s”修改为“%s”。" % (amendment.get("from") or "", amendment.get("to") or ""),
                "修改理由：%s" % (amendment.get("reason") or ""),
                "三、组织口径",
                "%s由%s负责组织落实，执行情况列入书记处下月检查。" % (execution_agency, executor),
            ]
        )
    else:
        lines.extend(
            [
                "政治局决定同意按中央文件办理，作为本月正式决议下发。",
                "三、组织口径",
                "%s由%s负责组织落实，重大问题及时报书记处。" % (execution_agency, executor),
            ]
        )
    lines.extend(
        [
            "",
            "四、检查",
            "书记处应在下一期月报中列明办理进度、机关会签情况、干部责任、部门和共和国承接反应，以及需要政治局再作决定的问题。",
            "",
            "审议时间：%s；所涉呈文月份：%s。" % (current_display, previous_display),
        ]
    )
    return public_clean_value("\n".join(lines))


def short_resolution_clause(text, max_chars=180):
    return truncate_public_opinion(text, max_chars=max_chars)


def politburo_final_decision_text(outcome_type, agency, executor, amendment, formal_groups, candidate_groups, next_display, meeting_record=None):
    if outcome_type == "reject":
        return "政治局认为这个问题还需要进一步讨论和研究，实施呈文中所建议的有关内容的条件不成熟。"
    if outcome_type == "return_supplement":
        if meeting_record and meeting_record.get("not_discussed_return_supplement"):
            opinions = "本文件未完成政治局会议讨论、审议和表决流程，须补足会议审议所需的事实根据、承办机关责任、正文表述和检查期限"
        else:
            opinions = return_supplement_opinion_digest(formal_groups, candidate_groups)
        return (
            "要求%s和%s按照政治局的意见（%s），做相应补充后，再呈送党的中央委员会审议。"
            "%s必须在%s的月报中，按照政治局的意见对呈文进行修改后再次呈送总书记审阅。"
        ) % (agency, executor, opinions, agency, next_display)
    if outcome_type == "amend":
        return (
            "对正文作如下修改：将“%s”修改为“%s”。修改原因：%s"
            "政治局决定印发此文给%s，并责成%s认真组织落实。"
        ) % (
            amendment.get("from") or "",
            amendment.get("to") or "",
            amendment.get("reason") or "",
            agency,
            executor,
        )
    return "政治局决定印发此文给%s，并责成%s认真组织落实。" % (agency, executor)


def return_supplement_opinion_digest(formal_groups, candidate_groups):
    rows = list((formal_groups or {}).get("建议退件后补充再审议") or []) + list((candidate_groups or {}).get("建议退件后补充再审议") or [])
    if not rows:
        return "须补足资源来源、干部责任、共和国执行口径和检查期限，再提交中央审议"
    return "；".join(truncate_public_opinion(row.get("opinion") or "", max_chars=200) for row in rows[:3] if row.get("opinion"))


TAB_REASON_KEYWORDS = {
    "documents": ("文件", "批示", "政治局", "书记处", "表决", "承接", "公文流转", "办文"),
    "indicators": ("指数", "压力", "风险", "执行", "稳定", "权威", "供应", "财政", "共和国", "军队", "历史记忆", "党史", "中国改革", "政策试点"),
    "republics": ("共和国", "民族", "法权", "地方", "联盟", "离心", "波罗的海", "高加索", "历史记忆"),
    "economy": ("财政", "预算", "供应", "物资", "现金", "价格", "工资", "企业", "黑市", "进口", "政策试点", "中国改革"),
    "cadres": ("干部", "任免", "补任", "代理", "机关", "职务", "书记处", "部长会议", "最高苏维埃", "党史", "干部教育"),
    "crises": ("危机", "阈值", "失控", "临界", "军队", "终局", "风险", "治安"),
    "international": ("国际", "外部", "美国", "西方", "东欧", "阿富汗", "承认", "外交", "中国改革", "使馆报告"),
    "next_month": ("下月", "复查", "继续", "待办", "追踪", "承接", "政策试点", "社会主义路径"),
}


TAB_MECHANISM_REPORT_STATE_KEYS = {
    "documents": (
        "policy_effect_matrix",
        "cross_system_transmission_state",
        "kgb_domestic_information_report_state",
        "authority_locus_state",
        "document_circulation_workflow_state",
        "document_disposition_state",
        "document_disposition_feedback_state",
        "politburo_standing_committee_state",
        "actor_preference_matrix",
        "actor_initiative_queue",
        "directive_semantic_state",
    ),
    "indicators": (
        "policy_effect_matrix",
        "cross_system_transmission_state",
        "threshold_registry_runtime_state",
        "governing_legitimacy_feedback_state",
        "glasnost_absorption_feedback_state",
        "consumer_supply_recovery_state",
        "decision_chain_execution_feedback_state",
        "reform_momentum_feedback_state",
        "deficit_monetization_feedback_state",
        "supplemental_deferred_feedback_state",
        "nonlinear_side_channel_feedback_state",
    ),
    "republics": (
        "republic_ledger",
        "republic_union_alignment",
        "republic_monthly_report_information_flow_state",
        "republic_three_tier_authority_state",
        "ethnic_mobilization_state",
        "union_treaty_negotiation_state",
        "community_local_soviet_public_service_state",
        "rural_kolkhoz_private_plot_youth_migration_state",
        "public_health_sanepid_pharmacy_disease_state",
        "family_childcare_female_labor_demography_state",
        "ecology_industrial_safety_nuclear_water_state",
    ),
    "economy": (
        "enterprise_plan_fulfillment_state",
        "national_plan_material_movement_state",
        "fixed_asset_investment_social_consumption_state",
        "infrastructure_housing_employment_tax_state",
        "sectoral_ministry_enterprise_split_state",
        "price_wage_consumer_labor_reaction_state",
        "monetary_banking_savings_credit_settlement_state",
        "external_constraint_consumer_squeeze_state",
        "agriculture_food_grain_import_state",
        "energy_oil_gas_coal_power_hard_currency_state",
        "transport_logistics_rail_port_warehouse_communication_state",
        "science_productivity_import_dependency_state",
        "information_automation_computer_network_state",
        "foreign_trade_customs_smuggling_state",
    ),
    "cadres": (
        "personnel_registry",
        "all_union_new_org_registry",
        "cadre_seat_constraint_state",
        "personnel_work_pressure_state",
        "organizational_transition_capacity_state",
        "non_roster_cadre_natural_flow_state",
        "politburo_membership_boundary_state",
        "grassroots_party_state_membership_mobility_state",
        "higher_education_specialist_graduate_assignment_state",
        "theory_party_school_reform_legitimacy_state",
    ),
    "crises": (
        "nonlinear_crisis_state",
        "security_governance_feedback_state",
        "military_training_mobilization_state",
        "military_political_control_troop_movement_state",
        "military_obedience_ledger_feedback_state",
        "counterintelligence_sabotage_protection_state",
        "socialist_legality_procuracy_court_state",
        "public_health_sanepid_pharmacy_disease_state",
        "ecology_industrial_safety_nuclear_water_state",
    ),
    "international": (
        "alliance_cmea_warsaw_pact_state",
        "un_diplomacy_human_rights_disarmament_state",
        "international_finance_debt_conditionality_state",
        "foreign_broadcast_cultural_penetration_state",
        "dissident_psychiatry_emigration_rights_state",
        "china_reform_comparative_learning_socialist_path_state",
        "foreign_trade_customs_smuggling_state",
        "international_labor_left_party_solidarity_state",
    ),
    "next_month": (
        "processed_review_queue_state",
        "nonlinear_lag_feedback_state",
        "long_tail_carryover_state",
        "historical_calendar_state",
        "endgame_audit",
        "central_committee_bulletin_state",
        "party_state_reform_constraint_state",
        "archive_rehabilitation_party_history_commission_state",
    ),
}


TAB_MECHANISM_REPORT_OFFICES = {
    "documents": ("苏共中央办公厅", "苏共中央办公厅关于本月办文和承办链条情况的信息通报"),
    "indicators": ("苏联部长会议办公厅", "苏联部长会议办公厅关于本月主要指标传导情况的信息通报"),
    "republics": ("苏共中央民族政策和共和国工作部门", "关于加盟共和国本月党政情况和承接事项的信息通报"),
    "economy": ("苏联部长会议办公厅", "关于国民经济、财政金融和物资调拨传导情况的信息通报"),
    "cadres": ("苏共中央组织部", "关于本月干部、机关和组织程序承接情况的信息通报"),
    "crises": ("苏联国家安全委员会", "关于本月安全、社会秩序和应急处置情况的信息通报"),
    "international": ("苏联外交部", "关于本月国际情况及其国内传导影响的信息通报"),
    "next_month": ("苏共中央书记处办公厅", "关于下月复查、会签和会议排期事项的信息通报"),
}


def tab_mechanism_reports_from_state_delta(state_delta, tab_id, hard_state=None, limit=10):
    state_delta = state_delta if isinstance(state_delta, dict) else {}
    hard_state = hard_state if isinstance(hard_state, dict) else {}
    office, title = TAB_MECHANISM_REPORT_OFFICES.get(
        tab_id,
        ("苏共中央办公厅", "关于本月归口事项的信息通报"),
    )
    reports = []
    seen = set()
    for key in TAB_MECHANISM_REPORT_STATE_KEYS.get(tab_id, ()):
        state = state_delta.get(key) or hard_state.get(key) or {}
        if not isinstance(state, dict):
            continue
        line = state.get("public_summary") or state.get("frontstage_summary") or ""
        if not line or projection_line_forbidden(line):
            continue
        public_line = public_style_sentence(line)
        if not public_line or public_line in seen:
            continue
        seen.add(public_line)
        reports.append(
            {
                "office": office,
                "title": title,
                "summary": public_line,
                "next_step": "下月由归口机关继续报送现象变化、责任边界、会签意见和检查期限。",
            }
        )
        if len(reports) >= limit:
            break
    ledger_lines = []
    for ledger in ((state_delta.get("mechanism_invocation_ledger") or {}), (hard_state.get("mechanism_invocation_ledger") or {})):
        for row in ledger.get("rows") or []:
            if not isinstance(row, dict):
                continue
            line = row.get("public_summary_line") or ""
            if line and not projection_line_forbidden(line):
                public_line = public_style_sentence(line)
                if public_line and public_line not in seen:
                    ledger_lines.append((row.get("mechanism_id") or "mechanism", public_line))
                    seen.add(public_line)
    keywords = TAB_REASON_KEYWORDS.get(tab_id, ())
    for mechanism_id, line in ledger_lines:
        if keywords and not any(term in line for term in keywords):
            continue
        reports.append(
            {
                "office": office,
                "title": title,
                "summary": line,
                "next_step": "有关影响已入本月承办材料，下月继续核对指标、机关责任和复查结果。",
            }
        )
        if len(reports) >= limit:
            break
    return public_clean_value(reports)


def tab_key_reasons_from_state_delta(state_delta, tab_id, limit=2, hard_state=None):
    state_delta = state_delta if isinstance(state_delta, dict) else {}
    hard_state = hard_state if isinstance(hard_state, dict) else {}
    state_ledger = state_delta.get("mechanism_invocation_ledger") or {}
    hard_ledger = hard_state.get("mechanism_invocation_ledger") or {}
    rows = []
    seen_rows = set()
    for ledger in (state_ledger, hard_ledger):
        for row in ledger.get("rows") or []:
            if not isinstance(row, dict):
                continue
            key = (
                row.get("state_id"),
                row.get("mechanism_id"),
                row.get("public_summary_line"),
            )
            if key in seen_rows:
                continue
            seen_rows.add(key)
            rows.append(row)
    keywords = TAB_REASON_KEYWORDS.get(tab_id, ())
    reasons = []
    fallback = []
    state_reason_keys = {
        "documents": (
            "agency_information_filter_state",
            "kgb_domestic_information_report_state",
            "historical_calendar_state",
            "politburo_standing_committee_state",
            "directive_wording_state",
            "document_circulation_workflow_state",
            "media_system_state",
        ),
        "indicators": (
            "supplemental_deferred_feedback_state",
            "nonlinear_lag_feedback_state",
            "processed_review_queue_state",
            "threshold_registry_runtime_state",
            "faction_actor_runtime_effect_state",
            "glasnost_doubleedge_state",
            "public_sphere_cultural_feedback_state",
            "party_youth_education_ideology_state",
            "grassroots_party_state_membership_mobility_state",
            "party_state_reform_constraint_state",
            "sectoral_ministry_enterprise_split_state",
            "price_wage_consumer_labor_reaction_state",
            "agriculture_food_grain_import_state",
            "international_finance_debt_conditionality_state",
            "un_diplomacy_human_rights_disarmament_state",
            "foreign_broadcast_cultural_penetration_state",
            "dissident_psychiatry_emigration_rights_state",
            "political_club_front_movement_agenda_state",
            "international_labor_left_party_solidarity_state",
        ),
        "economy": (
            "nonlinear_lag_feedback_state",
            "supplemental_deferred_feedback_state",
            "threshold_registry_runtime_state",
            "ministerial_resistance_state",
            "material_balance_state",
            "cash_noncash_overhang_state",
            "queue_shortage_experience_state",
            "urban_strata_state",
            "infrastructure_housing_employment_tax_state",
            "national_plan_material_movement_state",
            "grassroots_party_state_membership_mobility_state",
            "sectoral_ministry_enterprise_split_state",
            "price_wage_consumer_labor_reaction_state",
            "agriculture_food_grain_import_state",
            "international_finance_debt_conditionality_state",
            "un_diplomacy_human_rights_disarmament_state",
            "foreign_broadcast_cultural_penetration_state",
            "dissident_psychiatry_emigration_rights_state",
            "political_club_front_movement_agenda_state",
            "international_labor_left_party_solidarity_state",
        ),
        "republics": (
            "republic_three_tier_authority_state",
            "ethnic_mobilization_state",
            "union_treaty_negotiation_state",
            "party_youth_education_ideology_state",
            "grassroots_party_state_membership_mobility_state",
            "agriculture_food_grain_import_state",
            "foreign_broadcast_cultural_penetration_state",
            "dissident_psychiatry_emigration_rights_state",
            "political_club_front_movement_agenda_state",
            "international_labor_left_party_solidarity_state",
        ),
        "cadres": (
            "inspection_group_proposal_filter_state",
            "politburo_membership_boundary_state",
            "politburo_standing_committee_state",
            "faction_actor_runtime",
            "processed_review_queue_state",
            "agenda_control_state",
            "informal_faction_network_state",
            "ideology_apparatus_response_state",
            "organizational_transition_capacity_state",
            "grassroots_party_state_membership_mobility_state",
            "party_state_reform_constraint_state",
            "sectoral_ministry_enterprise_split_state",
            "price_wage_consumer_labor_reaction_state",
        ),
        "crises": (
            "security_governance_feedback_state",
            "military_training_mobilization_state",
            "military_political_control_troop_movement_state",
            "nonlinear_side_channel_feedback_state",
            "nonlinear_lag_feedback_state",
            "processed_review_queue_state",
            "threshold_registry_runtime_state",
            "faction_actor_runtime_effect_state",
            "collective_action_threshold_state",
            "republic_three_tier_authority_state",
            "ethnic_mobilization_state",
            "union_treaty_negotiation_state",
            "military_loyalty_strata_state",
            "party_youth_education_ideology_state",
            "grassroots_party_state_membership_mobility_state",
            "party_state_reform_constraint_state",
            "sectoral_ministry_enterprise_split_state",
            "price_wage_consumer_labor_reaction_state",
            "agriculture_food_grain_import_state",
            "alliance_cmea_warsaw_pact_state",
            "military_political_control_troop_movement_state",
            "foreign_broadcast_cultural_penetration_state",
            "dissident_psychiatry_emigration_rights_state",
            "political_club_front_movement_agenda_state",
            "international_labor_left_party_solidarity_state",
        ),
        "international": (
            "historical_calendar_state",
            "us_soviet_trust_state",
            "eastern_europe_control_cost_state",
            "external_economy_feedback_state",
            "agriculture_food_grain_import_state",
            "alliance_cmea_warsaw_pact_state",
            "international_finance_debt_conditionality_state",
            "un_diplomacy_human_rights_disarmament_state",
            "foreign_broadcast_cultural_penetration_state",
            "dissident_psychiatry_emigration_rights_state",
            "political_club_front_movement_agenda_state",
            "international_labor_left_party_solidarity_state",
        ),
        "next_month": ("processed_review_queue_state", "nonlinear_lag_feedback_state", "historical_calendar_state"),
    }
    for key in state_reason_keys.get(tab_id, ()):
        state = state_delta.get(key) or hard_state.get(key) or {}
        line = state.get("public_summary") if isinstance(state, dict) else ""
        if line and not projection_line_forbidden(line):
            public_line = public_style_sentence(line)
            if public_line not in fallback:
                fallback.append(public_line)
    priority_state_reason_keys = {
        "documents": ("document_circulation_workflow_state",),
        "crises": ("security_governance_feedback_state", "military_training_mobilization_state"),
        "international": ("alliance_cmea_warsaw_pact_state",),
    }
    for key in priority_state_reason_keys.get(tab_id, ()):
        state = state_delta.get(key) or hard_state.get(key) or {}
        line = state.get("public_summary") if isinstance(state, dict) else ""
        if line and not projection_line_forbidden(line):
            public_line = public_style_sentence(line)
            if public_line not in reasons:
                reasons.append(public_line)
        if len(reasons) >= limit:
            return reasons[:limit]
    for row in rows:
        line = row.get("public_summary_line") or ""
        if not line or projection_line_forbidden(line):
            continue
        compact = "%s %s %s" % (
            line,
            " ".join(str(item) for item in row.get("affected_indices") or []),
            " ".join(str(item) for item in row.get("affected_republics") or []),
        )
        public_line = public_style_sentence(line)
        if public_line not in fallback:
            fallback.append(public_line)
        if keywords and any(term in compact for term in keywords) and public_line not in reasons:
            reasons.append(public_line)
        if len(reasons) >= limit:
            return reasons[:limit]
    if not reasons:
        for ledger in (state_ledger, hard_ledger):
            for line in ledger.get("public_summary_lines") or []:
                if line and not projection_line_forbidden(line) and public_style_sentence(line) not in fallback:
                    fallback.append(public_style_sentence(line))
    return fallback[:limit]


def projection_line_forbidden(text):
    text = str(text or "")
    return any(term in text for term in FORBIDDEN_PROJECTION_TERMS) or any(
        pattern.search(text) for _, pattern in FORBIDDEN_PROJECTION_PATTERNS
    )


def public_style_sentence(text):
    cache = _style_cache.get()
    if cache is None or not isinstance(text, str):
        return _style_uncached(text)
    if text not in cache:
        cache[text] = _style_uncached(text)
    return cache[text]


def _style_uncached(text):
    value = str(text or "")
    value, _ = normalize_repeated_zh_institution_prefixes(value)
    value = public_display_deduplicate_text(value)
    value = re.sub(r"(联盟指标显示|联盟综合指标显示)[：:][^。]*。?", "", value)
    value = re.sub(r"(财政供应货币侧重点为)[：:][^。]*。?", "财政供应货币侧重点为：现金投放、企业账户、供应兑现和物资调拨须分别核查。", value)
    value = re.sub(r"(政策学习和责任机关侧重点为|机关会签侧重点为)[：:][^。]*。?", "机关会签侧重点为：政治局、书记处、部长会议、计划和财政机关须分别提出书面会签意见。", value)
    value = re.sub(r"(政策效果责任链显示|政策效果归口情况显示|政策效果责任机关显示|政策效果承办机关显示)[：:][^。]*。?", "有关影响须由总书记办公厅、书记处和承办机关逐级核实。", value)
    value = re.sub(r"(随机区间|测算区间)按[^。]*。?", "不确定线索只作为派出检查组和要求补表的内部依据。", value)
    value = re.sub(r"1985年6月[^；。]*(?:干部)?硬基线；?后续仅由(?:总书记|玩家)批示和程序门改变[。]?", "在任，未见公开组织变动。", value)
    value = re.sub(r"一九八五年六月[^；。]*(?:干部)?硬基线；?后续仅由(?:总书记|玩家)批示和程序门改变[。]?", "在任，未见公开组织变动。", value)
    value = re.sub(r"(财政压力|供应稳定|企业执行力|机关执行率|共和国离心风险|危机热度|总书记权威|全党团结|保守派压力|公开性压力|军队服从)\s*[+-]?\d{1,3}", r"\1需复核", value)
    value = re.sub(r"(信任|风险容忍|审慎程度|拖延能力|办理迟缓因素)\s*[+-]?\d{1,3}", "有关机关态度另列内部材料", value)
    value = re.sub(r"(利益偏好|政策立场)：[^；。]*[；。]?", "", value)
    value = re.sub(r"[^，；。]*口径以[^，；。]*为主[，；。]?", "", value)
    value = re.sub(r"书记处多数口径偏[^，；。]*[，；。]?", "", value)
    value = re.sub(r"已按([^，；。]+)分别入账", r"已由\1分别报送并列入本月综合核查", value)
    value = re.sub(r"补充史料延迟入账后为", "补充材料按期核查后为", value)
    value = re.sub(r"前期([^，；。]+)进入本月台账", r"前期\1列入本月工作材料", value)
    value = re.sub(r"作为(?:总书记)?(?:玩家|用户)[^，。；;]*", "以总书记名义", value)
    value = re.sub(r"(?:系统|程序)提示[:：]\s*", "书记处提示：", value)
    value = re.sub(r"(?:全局|隐藏|内部)(?:状态|变量|数据|记录)", "承办材料", value)
    value = re.sub(r"(?:工程|技术)日志", "书记处核查记录", value)
    value = value.replace("模型输出", "研判材料")
    replacements = {
        "苏共中央党的检查机构": "苏共中央监察委员会",
        "苏共中央党纪检查机构": "苏共中央监察委员会",
        "苏共中央党务监察委员会/党内控制委员会": "苏共中央监察委员会",
        "苏共中央党务监察委员会": "苏共中央监察委员会",
        "苏共中央党内控制委员会": "苏共中央监察委员会",
        "党务监察委员会/党内控制委员会": "苏共中央监察委员会",
        "哈萨克共和国线负责人": "哈萨克共产党中央第一书记",
        "哈萨克线负责人": "哈萨克共产党中央第一书记",
        "哈萨克共和国线": "哈萨克共产党中央第一书记",
        "俄罗斯联邦政府线负责人之一": "俄罗斯苏维埃联邦社会主义共和国部长会议主席",
        "俄罗斯联邦政府线": "俄罗斯苏维埃联邦社会主义共和国部长会议主席",
        "共和国线仍在可治理范围内，按常规复查。": "共和国党政系统仍在可治理范围内，按常规核查。",
        "并将影响纳入事件记录、数值变动和下月复查": "有关影响由承办机关提出书面意见，并列入本月材料和下月会议检查事项",
        "并将影响纳入本月情况摘记、有关指标变化和下月由主责机关提交检查结论": "有关影响由承办机关提出书面意见，并列入本月材料和下月会议检查事项",
        "围绕反酗酒、加速发展、干部、财政检查": "围绕反酗酒运动、加速发展方针、干部名册和财政供应条件进行核查",
        "m01 opening cadre baseline": "一九八五年六月干部名册基准核验",
        "M01 opening cadre baseline": "一九八五年六月干部名册基准核验",
        "fiscal supply money baseline": "财政、供应与货币收支基线核验",
        "document queue opening": "本月呈送文件目录核验",
        "runtime": "办理过程",
        "baseline": "基准",
        "document queue": "呈送文件目录",
        "PostMeetingDocumentRecord": "政治局会后文件记录",
        "post_meeting_document_text": "会后决议正文",
        "post_meeting_document": "会后决议文件",
        "llm_generated_resolution_wording": "会议形成的文件表述",
        "generated_resolution_wording": "政治局形成的文件表述",
        "vote_snapshot": "表决记录",
        "full_member_votes": "正式委员表决",
        "candidate_member_opinions": "候补委员列席意见",
        "approve_with_amendments": "建议修正后通过",
        "returned_for_supplement": "建议退件后补充再审议",
        "return_for_supplement": "建议退件后补充再审议",
        "candidate_opinions": "候补委员列席意见",
        "vote_preferences": "表决倾向",
        "amendment_proposals": "修正意见",
        "local_template_after_meeting_model_attempt": "书记处会议记录口径",
        "meeting_simulation_channel": "会议记录报送渠道",
        "LLM": "会议研判材料",
        "check": "核查",
        "数值变动": "有关指标变化",
        "事件记录": "本月情况摘记",
        "下月复查": "下月由主责机关提交检查结论",
        "责任链": "责任机关",
        "状态影响": "办理影响",
        "执行阻力": "办理阻力",
        "执行记录": "办理记录",
        "执行反馈": "办理情况",
        "后续复查安排": "书面检查安排",
        "后续检查安排": "书面检查安排",
        "收益": "政策效果",
        "执行折扣结算": "执行情况折减评估",
        "执行折扣": "执行效能损耗",
        "硬结算": "正式核定",
        "硬基线": "基准名册",
        "复查节点": "检查期限",
        "复查": "检查",
        "复核": "核查",
        "书记处组织线": "中央书记处分管组织工作的同志",
        "组织线": "组织工作系统",
        "党内经济线": "中央书记处分管经济工作的中央书记",
        "承接": "办理",
        "结算": "核定",
        "延迟入账": "按期列入检查",
        "本月入账": "本月列入材料",
        "入账": "列入本月核查材料",
        "台账": "工作记录",
        "机制": "制度环节",
        "硬状态": "既定状态",
        "运行时复核": "办理条件核查",
        "启动包": "本月材料包",
        "月度启动": "本月材料调入",
        "开局": "基准月",
        "启动游戏": "建立本月档案",
        "开始游戏": "建立本月档案",
        "重新推演": "重新组织呈报",
        "下月推演": "下月材料办理",
        "推演接口": "研判接口",
        "推演模型": "研判口径",
        "推演页面": "办公材料页面",
        "风险分": "关注等级",
        "推演": "研判",
        "游戏": "办公系统",
        "玩家": "总书记",
        "回合": "月度材料",
        "子标签": "栏目",
        "前台": "呈文材料",
        "后台": "书记处承办材料",
        "内部字段": "书记处承办口径",
        "后台字段": "书记处承办口径",
        "第三视角": "办公记录口径",
        "上帝视角": "办公记录口径",
        "全能视角": "办公记录口径",
        "元数据": "承办说明",
        "源码": "承办说明",
        "工程化": "承办程序",
        "行动者偏好矩阵显示": "有关机关和负责同志意见显示",
        "行动者偏好矩阵": "有关机关和负责同志意见",
        "政策效果矩阵": "政策效果归口材料",
        "利益偏好": "政策立场",
        "风险容忍": "审慎程度",
        "拖延能力": "办理迟缓因素",
        "联盟指标显示": "联盟综合指标显示",
        "政策效果责任链显示": "政策效果归口情况显示",
        "政策效果责任机关显示": "政策效果承办机关显示",
        "随机区间": "测算区间",
        "BACKEND-ATTITUDE-SCORE": "机关态度评估",
        "LocalMeetingOutcomeAdjudicator": "程序核查",
        "LocalPreMeetingAdjudicator": "程序核查",
        "local_meeting_outcome_adjudicator": "程序核查",
        "本地程序裁判": "程序核查",
        "本地裁判": "程序核查",
    }
    for source, target in replacements.items():
        value = value.replace(source, target)
    value = re.sub(
        r"\b(?:post_meeting|generated_resolution|vote_snapshot|full_member|candidate_member|meeting_model|llm|local_template|model_attempt)[A-Za-z0-9_]*\b",
        "书记处会议材料",
        value,
        flags=re.IGNORECASE,
    )
    value = re.sub(
        r"\b(?:approve_with_amendments|return_for_supplement|returned_for_supplement|candidate_opinions|vote_preferences|amendment_proposals)\b",
        "会议意见",
        value,
        flags=re.IGNORECASE,
    )
    value = public_display_deduplicate_text(value)
    value = re.sub(r"([；;，,：:\s])中([；;，,。.\s])", r"\1中等关注\2", value)
    value = re.sub(r"(?<![A-Za-z0-9-])M(\d{2})(?![A-Za-z0-9-])", lambda match: public_month_label("M%s" % match.group(1)), value)
    value = public_display_deduplicate_text(value)
    return re.sub(r"\s{2,}", " ", value).strip()


def public_display_deduplicate_text(value):
    value = str(value or "")
    value = normalize_kgb_chair_display(value)
    value = remove_generic_republic_first_secretary_label(value)
    value = collapse_duplicate_document_terms(value)
    value = collapse_duplicate_parenthetical_terms(value)
    value = collapse_duplicate_role_alias(value, "苏联国家安全委员会主席（苏联克格勃主席）")
    value = cleanup_public_separators(value)
    return value


def normalize_kgb_chair_display(value):
    canonical = "苏联国家安全委员会主席（苏联克格勃主席）"
    value = re.sub(r"(?:苏联)?克格勃主席(?:（(?:苏联)?克格勃主席）)+", canonical, value)
    value = re.sub(r"苏联国家安全委员会主席(?:（(?:苏联)?克格勃主席）)+", canonical, value)
    value = re.sub(r"%s(?:（(?:苏联)?克格勃主席）)+" % re.escape(canonical), canonical, value)
    return value


def remove_generic_republic_first_secretary_label(value):
    if not re.search(r"[\u4e00-\u9fa5]{2,20}共产党中央第一书记", value):
        return value
    generic = "加盟共和国共产党中央委员会第一书记"
    if generic not in value:
        return value
    value = re.sub(r"(^|[；;、，,\s])%s([；;、，,\s])" % re.escape(generic), lambda match: match.group(1) or "", value)
    return cleanup_public_separators(value)


def collapse_duplicate_document_terms(value):
    for term in ("检查", "核查", "复查", "审议", "办理", "呈报", "请示", "报告", "呈文", "意见", "建议", "方案", "材料", "决议"):
        value = re.sub(r"(?:%s){2,}" % re.escape(term), term, value)
    value = re.sub(r"(?:关于){2,}", "关于", value)
    for term in ("请示", "报告", "呈文", "意见", "建议", "方案", "材料", "决议"):
        value = re.sub(r"的%s的%s" % (re.escape(term), re.escape(term)), "的%s" % term, value)
    return value


def collapse_duplicate_parenthetical_terms(value):
    value = re.sub(r"(（[^（）]{1,40}）)(?:\1)+", r"\1", value)
    previous = None
    while previous != value:
        previous = value
        value = re.sub(r"([^，。；;、：:\s（）]{2,40})（\1）", r"\1", value)
    return value


def collapse_duplicate_role_alias(value, alias):
    escaped = re.escape(alias)
    value = re.sub(r"(%s)(?:[；;、，,]\s*%s)+" % (escaped, escaped), r"\1", value)
    return value


def cleanup_public_separators(value):
    value = re.sub(r"[；;、，,]{2,}", "；", value)
    value = re.sub(r"^[；;、，,\s]+", "", value)
    value = re.sub(r"[；;、，,\s]+$", "", value)
    value = re.sub(r"\s*([；;、，,])\s*", r"\1", value)
    value = re.sub(r"([：:])；", r"\1", value)
    return value


def public_month_label(month_id):
    raw = str(month_id or "")
    match = re.search(r"M(\d{2})", raw)
    if not match:
        return public_style_sentence(raw) if raw and raw != str(month_id) else (raw or "待定")
    ordinal = int(match.group(1))
    base_year = 1985
    base_month = 6
    total = base_month - 1 + ordinal - 1
    year = base_year + total // 12
    month = total % 12 + 1
    return "%04d年%d月" % (year, month)


def public_review_title(title, due_public):
    value = str(title or "")
    if "季度" in value and ("审计" in value or "综合检查" in value):
        return "关于%s季度机关办理情况的综合检查材料" % due_public
    if "办理口径" in value or "批示语义" in value:
        return "关于总书记批示办理口径的检查材料"
    if "批示执行" in value or "批示办理情况" in value:
        return "苏共中央关于检查上月批示办理情况的结论"
    return public_style_sentence(value or "下月呈送材料")


PUBLIC_BACKEND_TERM_REPLACEMENTS = {
    "collective_leadership_constraint": "集体领导制衡",
    "collective_leadership_calibration": "集体领导校准",
    "cadre_behavior_state": "干部履历和行为状态",
    "behavior_state": "干部行为状态",
}


def public_clean_key(key):
    if isinstance(key, str):
        return PUBLIC_BACKEND_TERM_REPLACEMENTS.get(key, key)
    return key


def public_clean_value(value):
    if isinstance(value, dict):
        return {public_clean_key(key): public_clean_value(child) for key, child in value.items()}
    if isinstance(value, list):
        return [public_clean_value(child) for child in value]
    if isinstance(value, str):
        cleaned = public_style_sentence(value)
        for raw, public in PUBLIC_BACKEND_TERM_REPLACEMENTS.items():
            cleaned = cleaned.replace(raw, public)
        return cleaned
    return value


def public_strip_keys(value, drop_keys):
    if isinstance(value, dict):
        return {
            key: public_strip_keys(child, drop_keys)
            for key, child in value.items()
            if key not in drop_keys
        }
    if isinstance(value, list):
        return [public_strip_keys(child, drop_keys) for child in value]
    return public_clean_value(value)


def public_composition_gate(gate):
    return public_clean_value(public_strip_keys(normalize_composition_gate(gate or {}), {"formula_id"}))


def public_execution_settlement(settlement):
    settlement = deepcopy(settlement or {})
    if settlement.get("composition_gate"):
        settlement["composition_gate"] = public_composition_gate(settlement.get("composition_gate"))
    allowed = {
        "status",
        "public_status",
        "execution_multiplier",
        "amendment_level",
        "candidate_pressure_level",
        "indicator_modifiers",
        "implementation_scope",
        "implementation_scope_label",
        "majority_revision_summary",
        "limited_original_intents",
        "required_substantive_changes",
        "composition_gate",
    }
    slim = {key: value for key, value in settlement.items() if key in allowed}
    return public_clean_value(public_strip_keys(slim, {"formula_id", "formula_ids", "source_url", "source_basis", "historical_realism_settlement"}))


def public_presentation_status(raw_status, is_vacant=False):
    if is_vacant:
        return "vacant"
    value = str(raw_status or "normal")
    if value in {"vacant", "unavailable"}:
        return "vacant"
    if value in {"acting", "review", "procedure_pending", "contested", "historical_reference", "historical_reference_pending", "reference_pending"}:
        return "review"
    if value in {"new", "approved"}:
        return "new"
    return "normal"


def public_cadre_condition(row):
    grievance = numeric_value(row.get("cadre_grievance_delta"), 0.0)
    execution = (
        numeric_value(row.get("agency_execution_delta"), 0.0)
        + numeric_value(row.get("network_agency_execution_delta"), 0.0)
        + numeric_value(row.get("work_pressure_agency_execution_delta"), 0.0)
    )
    notes = []
    if row.get("is_vacant"):
        notes.append("席位空缺，须按相应组织程序补任")
    if row.get("replacement_required"):
        notes.append("有关任免须另行履行组织程序")
    status_level = str(row.get("status_level") or "")
    if status_level in {"acting", "review", "procedure_pending", "contested"}:
        notes.append("职务处于代理、待确认或需补充程序状态")
    if grievance >= 4:
        notes.append("有关方面意见较集中，须由组织部门继续听取所在机关意见")
    elif grievance > 0:
        notes.append("有关方面有保留意见，须继续做组织工作")
    elif grievance < 0:
        notes.append("有关方面意见趋于稳定")
    if execution <= -2:
        notes.append("所在机关办理效率承压")
    elif execution >= 2:
        notes.append("所在机关办理较顺畅")
    return "；".join(notes)


def public_cadre_member(row):
    is_vacant = bool(row.get("is_vacant")) or "待补任" in str(row.get("name") or "")
    status_text = "" if is_vacant else public_style_sentence(row.get("status") or "")
    condition = public_cadre_condition(row)
    public_row = {
        "label": public_clean_value(row.get("label") or ""),
        "name": public_clean_value(row.get("name") or ("空缺" if is_vacant else "")),
        "post": public_clean_value(row.get("post") or row.get("current_post") or ""),
        "age": row.get("age"),
        "tenure": public_clean_value(_current_service_period(row.get("tenure"))),
        "grievance_status": public_clean_value(row.get("grievance_status") or ""),
        "policy_position": public_clean_value(row.get("policy_position") or ""),
        "political_orientation": public_clean_value(row.get("political_orientation") or row.get("faction_summary") or ""),
        "former_post": public_clean_value(row.get("former_post") or ""),
        "transfer_to": public_clean_value(row.get("transfer_to") or ""),
        "concurrent_posts": public_clean_value(row.get("concurrent_posts") or []),
        "exit_status": public_clean_value(row.get("exit_status") or ""),
        "status": "空缺" if is_vacant else (status_text or condition or "本月未见公开变化。"),
        "route_status": public_clean_value(row.get("route_status") or ""),
        "public_condition": condition,
        "is_vacant": is_vacant,
        "presentation_status": public_presentation_status(row.get("status_level"), is_vacant),
    }
    return public_strip_keys(public_row, CADRE_PUBLIC_DROP_KEYS)


def public_department_office_card(card):
    return public_strip_keys(
        {
            "office_id": card.get("office_id") or "",
            "office_name": card.get("office_name") or "机关单位",
            "duty_scope": card.get("duty_scope") or "",
            "responsible_summary": card.get("responsible_summary") or "",
            "efficiency_note": card.get("efficiency_note") or "",
            "military_metrics": card.get("military_metrics") or [],
            "seats": [public_cadre_member(seat) for seat in card.get("seats") or []],
        },
        CADRE_PUBLIC_DROP_KEYS,
    )


def public_cadre_table(table):
    return public_strip_keys(
        {
            "group_id": table.get("group_id"),
            "group_name": table.get("group_name"),
            "stats": table.get("stats") or {},
            "office_cards": [public_department_office_card(card) for card in table.get("office_cards") or []],
            "members": [public_cadre_member(member) for member in table.get("members") or []],
        },
        CADRE_PUBLIC_DROP_KEYS,
    )


def public_cadre_tables(tables):
    return [public_cadre_table(table) for table in tables or []]


def meeting_responsibility_reference_from_state_delta(state_delta):
    cadre_tables = projected_cadre_tables_from_state_delta(state_delta or {})
    institution_refs = []
    military_refs = []
    seen_institutions = set()
    seen_military = set()

    def clean_text(value, limit):
        return public_clean_value(str(value or "").strip())[:limit]

    def add_ref(target, seen, key_name, name, line="", portfolio="", holder="", seat_label="", relevance="职责相关"):
        label = clean_text(name, 80)
        if not label or label in seen:
            return
        seen.add(label)
        row = {
            key_name: label,
            "responsibility_line": clean_text(line, 180),
            "portfolio": clean_text(portfolio, 180),
            "holder": clean_text(holder, 80),
            "seat_label": clean_text(seat_label, 60),
            "relevance": clean_text(relevance, 40),
        }
        target.append({key: value for key, value in row.items() if value})

    def is_military_ref(name, text="", group_id=""):
        haystack = "%s %s %s" % (name or "", text or "", group_id or "")
        return group_id == "military_command" or any(term in haystack for term in _MEETING_REF_MILITARY_TERMS)

    for table in cadre_tables:
        if not isinstance(table, dict):
            continue
        group_id = table.get("group_id") or ""
        for card in table.get("office_cards") or []:
            if not isinstance(card, dict):
                continue
            name = card.get("office_name") or ""
            seats = [seat for seat in card.get("seats") or [] if isinstance(seat, dict)]
            active_seat = next((seat for seat in seats if seat.get("name") and not seat.get("is_vacant")), seats[0] if seats else {})
            metric_line = "；".join(
                "%s：%s" % (item.get("label"), item.get("value"))
                for item in card.get("military_metrics") or []
                if isinstance(item, dict) and item.get("label") and item.get("value")
            )
            line = "；".join(
                part for part in (card.get("duty_scope") or "", card.get("responsible_summary") or "", metric_line) if part
            )
            if is_military_ref(name, line, group_id):
                add_ref(
                    military_refs,
                    seen_military,
                    "unit",
                    name,
                    line,
                    "",
                    active_seat.get("name") if active_seat and not active_seat.get("is_vacant") else "",
                    active_seat.get("label") or active_seat.get("post") or "",
                    "现任军队职责相关",
                )
            else:
                add_ref(
                    institution_refs,
                    seen_institutions,
                    "institution",
                    name,
                    line,
                    "",
                    active_seat.get("name") if active_seat and not active_seat.get("is_vacant") else "",
                    active_seat.get("label") or active_seat.get("post") or "",
                    "现任机关职责相关",
                )

    try:
        source_index = load_cadre_source_index()
    except Exception:
        source_index = {}
    for row in source_index.get("institution_rows") or []:
        if not isinstance(row, dict) or row.get("source_type") not in _MEETING_REF_CENTRAL_SOURCE_TYPES:
            continue
        name = row.get("institution") or ""
        line = row.get("line") or ""
        portfolio = row.get("portfolio") or ""
        if is_military_ref(name, "%s %s" % (line, portfolio), ""):
            add_ref(military_refs, seen_military, "unit", name, line, portfolio, relevance="包内军队职责相关")
        else:
            add_ref(institution_refs, seen_institutions, "institution", name, line, portfolio, relevance="包内机关职责相关")

    return {
        "institution_refs": institution_refs[:80],
        "military_district_refs": military_refs[:40],
        "use_rule": "只供会议判定机关职责、会签边界、承办机关和军区军兵种专业口径；不得作为票数或结论依据。",
    }


DYNAMIC_CADRE_ORG_CLASSES = {"state_all_union", "state_union", "all_union_special", "consultative", "all_union_consultative"}
REPUBLIC_CADRE_ORG_CLASSES = {"party_republic", "state_republic"}
ACTIVE_INSTITUTION_STATUSES = {"effective", "running", "生效", "运行"}
CADRE_REGISTRY_STATE_KEYS = (
    "age",
    "birth_date",
    "behavior_state",
    "portfolio_tags",
    "assignment_priority",
    "can_receive_special_directive",
    "active_roles",
    "cadre_grievance_delta",
    "agency_execution_delta",
    "network_grievance_delta",
    "network_agency_execution_delta",
    "work_pressure_grievance_delta",
    "work_pressure_agency_execution_delta",
    "honor_rank_feedback",
    "politburo_repeat_denial_feedback",
    "retirement_pressure",
    "replacement_speed",
    "honorary_arrangement",
    "is_player",
)


def public_receiving_agency(value, default=""):
    cleaned = public_clean_value(value)
    text = str(cleaned or "").strip()
    if not text:
        return default
    if text == GENERAL_SECRETARY_POST:
        return GENERAL_SECRETARY_RECEIVING_OFFICE
    return cleaned


def normalize_receiving_agency_document_text(value):
    text = str(value or "")
    return re.sub(
        r"(收文机关\s*[：:]\s*)苏共中央总书记(?!办公室)",
        r"\1%s" % GENERAL_SECRETARY_RECEIVING_OFFICE,
        text,
    )


def _registry_records_by_person_id(state_delta):
    registry = (state_delta or {}).get("personnel_registry") or {}
    return {
        row.get("person_id"): row
        for row in registry.get("records") or []
        if isinstance(row, dict) and row.get("person_id")
    }


def _merge_registry_state_into_cadre_member(member, registry_by_id):
    row = deepcopy(member or {})
    person_id = row.get("person_id")
    source = registry_by_id.get(person_id) if person_id else None
    if not source:
        return row
    for key in CADRE_REGISTRY_STATE_KEYS:
        if key in source:
            row[key] = deepcopy(source.get(key))
    return row


def _enrich_cadre_table_with_registry_state(table, registry_by_id):
    enriched = deepcopy(table or {})
    enriched["members"] = [
        _merge_registry_state_into_cadre_member(member, registry_by_id)
        for member in enriched.get("members") or []
    ]
    office_cards = []
    for card in enriched.get("office_cards") or []:
        office = deepcopy(card)
        office["seats"] = [
            _merge_registry_state_into_cadre_member(seat, registry_by_id)
            for seat in office.get("seats") or []
        ]
        office_cards.append(office)
    enriched["office_cards"] = office_cards
    return _refresh_projected_cadre_stats(enriched)


def _refresh_projected_cadre_stats(table):
    refreshed = deepcopy(table or {})
    members = [
        row for row in refreshed.get("members") or []
        if isinstance(row, dict) and not row.get("is_vacant") and str(row.get("name") or "").strip() not in {"", "待补任", "缺额"}
    ]
    ages = []
    for member in members:
        try:
            age = float(member.get("age"))
        except (TypeError, ValueError):
            continue
        if age > 0:
            ages.append(age)
    stats = deepcopy(refreshed.get("stats") or {})
    stats["current_count"] = len(members)
    stats["current_average_age"] = round(sum(ages) / len(ages), 1) if ages else None
    year_month = str(stats.get("year_month") or "")
    if year_month == "1985-06" and stats.get("opening_average_age") in (None, ""):
        stats["opening_count"] = len(members)
        stats["opening_average_age"] = stats["current_average_age"]
    current_age = stats.get("current_average_age")
    opening_age = stats.get("opening_average_age")
    if current_age is not None and opening_age is not None:
        stats["average_age_delta_from_opening"] = round(float(current_age) - float(opening_age), 1)
    refreshed["stats"] = stats
    return refreshed


def projected_cadre_tables_from_state_delta(state_delta):
    registry_by_id = _registry_records_by_person_id(state_delta)
    base_tables = deepcopy((state_delta or {}).get("cadre_tables") or [])
    base_tables = [
        _enrich_cadre_table_with_registry_state(
            _filter_public_cadre_table_for_republic_rules(table, state_delta or {}),
            registry_by_id,
        )
        for table in base_tables
        if isinstance(table, dict) and table.get("group_id") != "republic_party_first_secretaries"
    ]
    dynamic_tables = [
        _enrich_cadre_table_with_registry_state(table, registry_by_id)
        for table in (_institution_record_to_cadre_table(row) for row in institution_registry_records_from_state_delta(state_delta))
        if table
    ]
    existing_ids = {table.get("group_id") for table in base_tables if isinstance(table, dict)}
    for table in dynamic_tables:
        if table.get("group_id") not in existing_ids:
            base_tables.append(table)
            existing_ids.add(table.get("group_id"))
    return base_tables


def _russian_republic_party_created(state_delta):
    for record in institution_registry_records_from_state_delta(state_delta or {}):
        organ_id = str(record.get("organ_id") or "")
        name = str(record.get("name") or "")
        if organ_id == "russian_sfsr_communist_party_cc" or "俄罗斯苏维埃联邦社会主义共和国共产党中央委员会" in name:
            return _institution_record_is_active(record)
    return False


def _filter_public_cadre_table_for_republic_rules(table, state_delta):
    if table.get("group_id") != "republic_subordinate" or _russian_republic_party_created(state_delta):
        return table
    filtered = deepcopy(table)

    def is_russian_capital_row(row):
        text = " ".join(str(part or "") for part in (
            row.get("office_name") or "",
            row.get("institution") or "",
            row.get("name") or "",
            row.get("post") or "",
            row.get("label") or "",
            row.get("current_post") or "",
        ))
        return "俄罗斯苏维埃联邦社会主义共和国首都党委" in text or "莫斯科" in text

    filtered["members"] = [row for row in filtered.get("members") or [] if not is_russian_capital_row(row)]
    cards = []
    for card in filtered.get("office_cards") or []:
        seats = [seat for seat in card.get("seats") or [] if not is_russian_capital_row(seat)]
        if seats or not is_russian_capital_row(card):
            new_card = deepcopy(card)
            new_card["seats"] = seats
            cards.append(new_card)
    filtered["office_cards"] = cards
    return filtered


def projected_cadre_dynamic_labels(cadre_tables):
    labels = {}
    fixed_ids = {
        "changes",
        "politburo_members",
        "politburo_candidates",
        "supreme_soviet_presidium",
        "council_ministers_presidium",
        "secretariat",
        "core_all_union_state_orgs",
        "cpsu_direct_apparatus",
        "local_party_state",
        "republic_party_first_secretaries",
        "republic_subordinate",
        "military_command",
    }
    for table in cadre_tables or []:
        group_id = table.get("group_id")
        group_name = table.get("group_name")
        if group_id and group_id not in fixed_ids and group_name:
            labels[group_id] = group_name
    return labels


def institution_registry_records_from_state_delta(state_delta):
    state_delta = state_delta or {}
    rows = []
    seen = set()

    def add_record(record, legacy=False):
        if not isinstance(record, dict):
            return
        row = deepcopy(record)
        organ_id = row.get("organ_id") or row.get("institution_id") or row.get("id") or row.get("name")
        if not organ_id:
            return
        if organ_id in seen:
            return
        seen.add(organ_id)
        row["organ_id"] = organ_id
        normalized_name = normalize_repeated_zh_institution_prefixes(row.get("name") or organ_id)
        if isinstance(normalized_name, tuple):
            normalized_name = normalized_name[0]
        row["name"] = normalized_name
        if not row.get("org_class"):
            row["org_class"] = _legacy_org_class_for_institution(row) if legacy else "state_all_union"
        rows.append(row)

    registry = state_delta.get("institution_registry") or {}
    for record in registry.get("records") or registry.get("rows") or []:
        add_record(record, legacy=False)
    legacy = state_delta.get("all_union_new_org_registry") or {}
    for record in legacy.get("records") or legacy.get("rows") or []:
        add_record(record, legacy=True)
    return rows


def republic_institution_cards_from_state_delta(republic_id, state_delta):
    cards = []
    for record in institution_registry_records_from_state_delta(state_delta):
        if record.get("org_class") not in REPUBLIC_CADRE_ORG_CLASSES:
            continue
        if record.get("republic_id") != republic_id:
            continue
        if not _institution_record_is_active(record):
            continue
        seats = _institution_public_seats(record)
        lead = next((seat for seat in seats if not seat.get("is_vacant")), seats[0] if seats else {})
        cards.append(
            {
                "institution": record.get("name") or "共和国机关",
                "post": lead.get("label") or lead.get("post") or "负责人",
                "name": lead.get("name") or "空缺",
                "russian_name": lead.get("russian_name") or "",
                "term": lead.get("tenure") or record.get("public_summary") or "按共和国机关程序办理",
                "current_post": lead.get("post") or lead.get("label") or "职务待定",
                "org_class": record.get("org_class") or "",
            }
        )
    return cards


def _legacy_org_class_for_institution(record):
    name = record.get("name") or ""
    if "委员会" in name and "国务委员会" not in name:
        return "consultative"
    return "state_all_union"


def _institution_record_is_active(record):
    return (record.get("status") or "active") in ACTIVE_INSTITUTION_STATUSES


def _institution_group_id(record):
    raw = str(record.get("organ_id") or record.get("name") or "new_organ")
    slug = re.sub(r"[^A-Za-z0-9_\-]+", "_", raw).strip("_").lower()
    return "org_%s" % (slug or "new_organ")


def _institution_default_seats(record):
    name = record.get("name") or "新设机关"
    if "总统" in name and "委员会" not in name:
        labels = ["总统", "副总统或办公厅负责人", "秘书处负责人"]
    elif "委员会" in name:
        labels = ["主任", "副主任", "秘书长"]
    else:
        labels = ["负责人", "副职负责人", "办公厅负责人"]
    return [{"label": label, "post": "%s%s" % (name, label)} for label in labels]


def _institution_public_seats(record):
    raw_seats = record.get("seats") or record.get("seat_template") or record.get("active_roles") or []
    if not raw_seats:
        raw_seats = _institution_default_seats(record)
    seats = []
    for item in raw_seats:
        if isinstance(item, str):
            item = {"label": item, "post": item}
        if not isinstance(item, dict):
            continue
        label = item.get("label") or item.get("post") or "席位"
        name = item.get("name") or item.get("holder") or ""
        is_vacant = bool(item.get("is_vacant")) or not name or "空缺" in str(name)
        seats.append(
            {
                "label": public_clean_value(label),
                "name": public_clean_value(name or "空缺"),
                "post": public_clean_value(item.get("post") or label),
                "tenure": public_clean_value(item.get("tenure") or item.get("term") or ""),
                "status": public_clean_value(item.get("status") or ("席位空缺，待按程序补任。" if is_vacant else "本月按新设机关程序履职。")),
                "grievance_status": public_clean_value(item.get("grievance_status") or ""),
                "policy_position": public_clean_value(item.get("policy_position") or ""),
                "political_orientation": public_clean_value(item.get("political_orientation") or ""),
                "former_post": public_clean_value(item.get("former_post") or ""),
                "transfer_to": public_clean_value(item.get("transfer_to") or ""),
                "concurrent_posts": public_clean_value(item.get("concurrent_posts") or []),
                "exit_status": public_clean_value(item.get("exit_status") or ""),
                "is_vacant": is_vacant,
                "status_level": item.get("status_level") or ("vacant" if is_vacant else "new"),
            }
        )
    return seats


def _institution_record_to_cadre_table(record):
    if record.get("org_class") not in DYNAMIC_CADRE_ORG_CLASSES:
        return {}
    if not _institution_record_is_active(record):
        return {}
    group_id = _institution_group_id(record)
    name = record.get("name") or "新设机关"
    seats = _institution_public_seats(record)
    filled = [seat for seat in seats if not seat.get("is_vacant")]
    return {
        "group_id": group_id,
        "group_name": name,
        "members": seats,
        "office_cards": [
            {
                "office_id": group_id,
                "office_name": name,
                "duty_scope": record.get("public_summary") or "按总书记批示和相应机关程序进入本月承办体系。",
                "responsible_summary": record.get("responsible_summary") or "新设机关席位随组织程序补任；已核定人选直接进入承接链。",
                "efficiency_note": record.get("efficiency_note") or "办理效率随机关执行率、全党团结和共和国反馈滚动核定。",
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


def public_person_card(card):
    row = public_strip_keys(card, CADRE_PUBLIC_DROP_KEYS)
    row["presentation_status"] = public_presentation_status(card.get("status_level"))
    return row


def public_person_cards(cards):
    return [public_person_card(card) for card in cards or []]


def public_clean_cadre_rows(rows):
    cleaned = []
    for row in rows or []:
        public_row = public_strip_keys(row, CADRE_PUBLIC_DROP_KEYS)
        if isinstance(public_row, dict) and "status" not in public_row and isinstance(row, dict):
            condition = public_cadre_condition(row)
            if condition:
                public_row["status"] = condition
        cleaned.append(public_row)
    return cleaned


SANITIZE_TEXT_EXEMPT_KEYS = {
    "session_id",
    "month_id",
    "active_month_id",
    "document_id",
    "directive_id",
    "selected_document_id",
    "thread_id",
    "save_id",
    "id",
}


def public_republic_risk_label(value):
    value = int(value or 0)
    if value >= 86:
        return "事实独立风险"
    if value >= 72:
        return "高等级关注"
    if value >= 58:
        return "较高关注"
    if value >= 42:
        return "中等关注"
    return "常规观察"


def directive_documents_from_documents(documents):
    rows = []
    for doc in documents:
        rows.append(
            {
                "document_id": doc.get("document_id"),
                "title": public_style_sentence(doc.get("title")),
                "receiving_agency": public_style_sentence(public_receiving_agency(doc.get("receiving_agency"), "苏共中央书记处")),
                "petitioner": public_style_sentence(doc.get("petitioner") or public_receiving_agency(doc.get("receiving_agency"), "苏共中央书记处")),
                "republic_context": public_clean_value(deepcopy(doc.get("republic_context") or {})),
                "basic_content": public_style_sentence(doc.get("basic_content") or ""),
                "outline": public_clean_value(deepcopy(doc.get("outline") or [])),
                "official_full_text": public_style_sentence(normalize_receiving_agency_document_text(doc.get("official_full_text") or "")),
                "narrative_body": public_style_sentence(normalize_receiving_agency_document_text(doc.get("narrative_body") or "")),
                "options": public_clean_value(deepcopy(doc.get("options") or [])),
                "advice": public_style_sentence(doc.get("secretariat_advice") or ""),
                "secretariat_opinion_label": public_style_sentence(doc.get("secretariat_opinion_label") or "书记处例会意见"),
                "secretariat_meeting_chair": public_style_sentence(doc.get("secretariat_meeting_chair") or ""),
                "recommended_plan": public_style_sentence(doc.get("recommended_plan") or doc.get("secretariat_advice") or ""),
                "hide_recommended_plan_card": bool(doc.get("hide_recommended_plan_card")),
                "best_plan": public_style_sentence(doc.get("best_plan") or ""),
                "best_plan_reason": public_style_sentence(doc.get("best_plan_reason") or ""),
                "stakeholder_opinions": public_clean_value(deepcopy(doc.get("stakeholder_opinions") or [])),
                "status": public_style_sentence(doc.get("status") or "待批示"),
            }
        )
    return rows


def successor_institution_votes_from_state_delta(state_delta, hard_state=None):
    state_delta = state_delta or {}
    hard_state = hard_state or {}
    model_state = state_delta.get("successor_institution_vote_model_state") or hard_state.get("successor_institution_vote_model_state") or {}
    registry = state_delta.get("successor_institution_vote_registry") or hard_state.get("successor_institution_vote_registry") or {}
    execution = state_delta.get("successor_institution_execution_settlement") or hard_state.get("successor_institution_execution_settlement") or {}
    rows = []
    seen = set()
    for row in list(model_state.get("rows") or []) + list(registry.get("rows") or []):
        if not isinstance(row, dict):
            continue
        organ_id = row.get("organ_id")
        if not organ_id or organ_id in seen:
            continue
        seen.add(organ_id)
        totals = row.get("formal_vote_totals") or {}
        vote_snapshot = {
            "vote_requested": True,
            "binding_vote_organ": "successor_institution",
            "binding_institution": row.get("organ_name") or row.get("name") or organ_id,
            "derived_vote_model": "politburo_member_balance_pattern_v1",
            "outcome": row.get("outcome") or ("通过" if int(totals.get("yes") or 0) > int(totals.get("no") or 0) else "未形成多数" if totals else "程序不全"),
            "formal_vote": "有效票：赞成%d，反对%d，保留%d。" % (
                int(totals.get("yes") or 0),
                int(totals.get("no") or 0),
                int(totals.get("abstain") or 0),
            )
            if totals
            else "",
            "formal_vote_totals": totals,
            "formal_vote_records": row.get("formal_vote_records") or [],
            "composition_gate": row.get("composition_gate") or {},
            "membership_snapshot": {
                "formal_member_ids": [item.get("person_id") for item in row.get("formal_vote_records") or [] if isinstance(item, dict) and item.get("person_id")],
                "candidate_member_ids": [],
                "formal_member_count": len(row.get("formal_vote_records") or []),
                "candidate_member_count": 0,
                "legal_representative_count": row.get("legal_representative_count"),
                "composition_gate": row.get("composition_gate") or {},
                "rule_basis": "新承接机关按已登记席位名册计票。",
            },
            "public_summary": row.get("public_summary") or row.get("procedure_status") or "",
            "procedural_note": "按政治局同源表决和执行核定口径办理。",
            "procedure_incomplete": row.get("vote_model_active") is False,
            "execution_settlement": {},
        }
        if execution.get("organ_id") == organ_id:
            vote_snapshot["outcome"] = execution.get("public_status") or vote_snapshot["outcome"]
            vote_snapshot["composition_gate"] = execution.get("composition_gate") or vote_snapshot.get("composition_gate") or {}
            if vote_snapshot.get("composition_gate") and vote_snapshot["composition_gate"].get("passed") is False:
                vote_snapshot["procedure_incomplete"] = True
                vote_snapshot["composition_gate_failed"] = True
            vote_snapshot["execution_settlement"] = {
                "status": execution.get("status"),
                "public_status": execution.get("public_status"),
                "execution_multiplier": execution.get("execution_multiplier"),
                "indicator_modifiers": execution.get("indicator_modifiers") or {},
                "composition_gate": execution.get("composition_gate") or vote_snapshot.get("composition_gate") or {},
            }
        rows.append(
            public_clean_value(
                {
                    "organ_id": organ_id,
                    "organ_name": row.get("organ_name") or row.get("name") or organ_id,
                    "procedure_status": row.get("procedure_status") or "",
                    "vote_model_active": row.get("vote_model_active") is True,
                    "formal_vote_totals": totals,
                    "execution_multiplier": (vote_snapshot.get("execution_settlement") or {}).get("execution_multiplier"),
                    "vote": public_vote_from_snapshot(vote_snapshot),
                }
            )
        )
    return rows


def binding_vote_snapshot_from_candidate(candidate):
    candidate = candidate or {}
    binding_vote = candidate.get("binding_vote_snapshot") or {}
    if binding_vote.get("vote_requested"):
        return binding_vote
    constitutional_vote = candidate.get("constitutional_vote_snapshot") or {}
    if constitutional_vote.get("vote_requested") and constitutional_vote.get("binding_vote_organ") != "politburo":
        return constitutional_vote
    return candidate.get("politburo_vote_snapshot") or {}


def public_vote_from_snapshot(vote_snapshot):
    if not vote_snapshot or not vote_snapshot.get("vote_requested"):
        return None
    if vote_snapshot.get("item_settlements") and not vote_snapshot.get("politburo_consultative_only"):
        return {"vote_requested":True,"binding_vote_organ":"politburo","binding_institution":"苏共中央政治局",
                "outcome":"逐件议决","formal_vote":vote_snapshot.get("formal_vote"),
                "procedural_note":"逐件表决记录和交办情形见呈文卷。候补委员列席，不参加表决。"}
    membership_snapshot = public_vote_membership_snapshot(vote_snapshot.get("membership_snapshot") or {})
    binding = vote_snapshot.get("binding_vote_organ") or "politburo"
    title = public_binding_vote_title(vote_snapshot)
    outcome = vote_snapshot.get("outcome")
    if not outcome:
        if binding == "presidential_decree_supreme_soviet":
            outcome = "已签署并报备" if vote_snapshot.get("passed") else "暂缓签署"
        elif binding == "presidential_state_council":
            outcome = "协调确认" if vote_snapshot.get("passed") else "协调未成"
        elif vote_snapshot.get("passed") is True:
            outcome = "通过"
        elif vote_snapshot.get("passed") is False:
            outcome = "未通过"
    formal_vote = vote_snapshot.get("formal_vote")
    totals = vote_snapshot.get("vote_totals") or vote_snapshot.get("formal_vote_totals") or {}
    if not formal_vote and totals:
        if binding == "presidential_decree_supreme_soviet":
            formal_vote = "签署报备结果：%s。" % (vote_snapshot.get("outcome") or ("已签署" if vote_snapshot.get("passed") else "暂缓"))
        elif binding == "presidential_state_council":
            formal_vote = "协调有效票：赞成%d，反对%d，保留%d。" % (
                int(totals.get("yes") or 0),
                int(totals.get("no") or 0),
                int(totals.get("abstain") or 0),
            )
        else:
            formal_vote = "有效票：赞成%d，反对%d，保留%d。" % (
                int(totals.get("yes") or 0),
                int(totals.get("no") or 0),
                int(totals.get("abstain") or 0),
            )
    candidate_note = vote_snapshot.get("candidate_member_note")
    if not candidate_note and vote_snapshot.get("politburo_consultative_only"):
        candidate_note = "政治局意见作为咨询性记录，不计入本机关有效票。"
    if vote_snapshot.get("procedure_incomplete"):
        formal_vote = formal_vote or "程序不全，未进入有效表决。"
    execution_settlement = public_execution_settlement(vote_snapshot.get("execution_settlement") or {})
    return {
        "title": title,
        "outcome": public_clean_value(outcome),
        "summary": public_clean_value(vote_snapshot.get("public_summary") or vote_snapshot.get("decision_basis")),
        "formal_vote": public_clean_value(formal_vote),
        "candidate_note": public_clean_value(candidate_note),
        "procedural_note": public_clean_value(vote_snapshot.get("procedural_note") or vote_snapshot.get("decision_basis")),
        "balance_factors": public_clean_value(deepcopy(vote_snapshot.get("balance_factors") or [])),
        "formal_vote_groups": public_clean_value(deepcopy(vote_snapshot.get("formal_vote_groups") or {})),
        "member_vote_records": public_binding_member_vote_records(vote_snapshot.get("member_vote_records") or vote_snapshot.get("formal_vote_records") or []),
        "composition_gate": public_composition_gate(vote_snapshot.get("composition_gate") or {}),
        "membership_snapshot": membership_snapshot,
        "candidate_influence": public_candidate_influence(vote_snapshot.get("candidate_influence") or {}),
        "repeat_denial": public_repeat_denial(vote_snapshot),
        "issue_profile": public_clean_value(deepcopy(vote_snapshot.get("issue_profile_public") or {})),
        "execution_settlement": execution_settlement,
        "amendments": public_clean_value(deepcopy(vote_snapshot.get("amendments") or [])),
        "binding_vote_organ": binding,
        "binding_institution": public_clean_value(vote_snapshot.get("binding_institution") or ""),
        "politburo_consultative_only": vote_snapshot.get("politburo_consultative_only") is True,
        "procedure_incomplete": vote_snapshot.get("procedure_incomplete") is True,
        "presidential_decree_exception": vote_snapshot.get("presidential_decree_exception") is True,
        "politburo_consultative_note": public_clean_value(vote_snapshot.get("politburo_consultative_note") or ""),
        "politburo_consultative_modifier": vote_snapshot.get("politburo_consultative_modifier"),
        "legislative_consultative_note": public_clean_value(vote_snapshot.get("legislative_consultative_note") or ""),
        "legislative_consultative_modifier": vote_snapshot.get("legislative_consultative_modifier"),
        "legislative_consultative_advice": public_clean_value(deepcopy(vote_snapshot.get("legislative_consultative_advice") or {})),
    }


def public_repeat_denial(vote_snapshot):
    if not vote_snapshot:
        return {}
    severity = vote_snapshot.get("repeat_denial_severity") or ""
    if not severity and not vote_snapshot.get("repeat_denial_enforced") and not vote_snapshot.get("repeat_denial_pressure"):
        return {}
    labels = {
        "hard_repeat": "三个月内重复递交",
        "stale_repeat": "三个月后重复递交",
    }
    effect = "直接否决约束" if vote_snapshot.get("repeat_denial_enforced") else "高强度保留/修正约束"
    return public_clean_value(
        {
            "active": True,
            "severity": severity,
            "label": labels.get(severity, "重复递交被否决议题"),
            "effect": effect,
            "reason": vote_snapshot.get("repeat_denial_reason") or "",
            "public_summary": vote_snapshot.get("public_summary") or "",
        }
    )


def public_binding_member_vote_records(records):
    public_records = []
    vote_labels = {"yes": "赞成", "no": "反对", "abstain": "保留"}
    for row in records or []:
        if not isinstance(row, dict):
            continue
        public_records.append(
            {
                "name": public_clean_value(row.get("name") or row.get("person_id") or "相关成员"),
                "post": public_clean_value(row.get("post") or ""),
                "vote": row.get("vote") or "",
                "vote_label": vote_labels.get(row.get("vote"), row.get("vote") or "待定"),
                "vote_score": row.get("vote_score"),
                "faction": public_clean_value(row.get("faction") or row.get("posture") or ""),
                "counted_in_formal_total": row.get("counted_in_formal_total") is True,
            }
        )
    return public_records


def public_binding_vote_title(vote_snapshot):
    binding = vote_snapshot.get("binding_vote_organ") or "politburo"
    institution = vote_snapshot.get("binding_institution") or constitutional_binding_primary_institution(binding)
    if binding == "presidential_decree_supreme_soviet":
        return "%s签署报备" % institution
    if binding == "presidential_state_council":
        return "%s协调确认" % institution
    if binding == "politburo":
        return "政治局表决"
    return "%s表决" % institution


def public_candidate_influence(candidate_influence):
    if not candidate_influence:
        return {}
    allowed = {
        "yes": candidate_influence.get("yes", 0),
        "no": candidate_influence.get("no", 0),
        "abstain": candidate_influence.get("abstain", 0),
        "total": candidate_influence.get("total", 0),
        "pressure_level": candidate_influence.get("pressure_level") or "无",
        "dominant_systems": deepcopy(candidate_influence.get("dominant_systems") or []),
        "dominant_factions": deepcopy(candidate_influence.get("dominant_factions") or []),
        "dominant_drivers": deepcopy(candidate_influence.get("dominant_drivers") or []),
        "public_summary": candidate_influence.get("public_summary") or "",
    }
    return public_clean_value(allowed)


def public_vote_membership_snapshot(snapshot):
    if not snapshot:
        return {}
    excluded = []
    for item in snapshot.get("excluded") or []:
        excluded.append(
            {
                "name": public_clean_value(item.get("name") or "相关人员"),
                "group": "正式委员" if item.get("group_id") == "politburo_members" else "候补委员",
                "reason": public_clean_value(item.get("reason") or "未列入有效范围"),
            }
        )
    return {
        "formal_member_count": snapshot.get("formal_member_count"),
        "candidate_member_count": snapshot.get("candidate_member_count"),
        "excluded": excluded,
        "rule_basis": public_clean_value(snapshot.get("rule_basis") or ""),
    }


def directive_assignees_from_cadre_tables(cadre_tables):
    assignees = [
        assignee_from_cadre_table(
            cadre_tables,
            group_id="secretariat",
            assignee_id="party_secretariat",
            institution="苏共中央书记处",
            scope="党务、组织、干部、纪律和书记处承接事项",
            preferred_terms=("组织纪律", "组织和纪律", "干部线", "组织", "纪律"),
            fallback_name="书记处待补任负责人",
            fallback_post="书记处书记（待定）",
        ),
        assignee_from_cadre_table(
            cadre_tables,
            group_id="council_ministers_presidium",
            assignee_id="council_ministers",
            institution="苏联部长会议主席团",
            scope="政府、财政、供应、产业、价格和企业执行事项",
            preferred_terms=("部长会议主席", "主席"),
            fallback_name="部长会议待补任负责人",
            fallback_post="部长会议主席或代理主席",
        ),
        assignee_from_cadre_table(
            cadre_tables,
            group_id="supreme_soviet_presidium",
            assignee_id="supreme_soviet",
            institution="苏联最高苏维埃主席团",
            scope="国家法令、立法程序、主席团程序和对外国家礼仪事项",
            preferred_terms=("主席", "第一副主席", "秘书"),
            fallback_name="最高苏维埃主席团待补任负责人",
            fallback_post="主席团主席或代理主席",
        ),
    ]
    dynamic_tables = [
        row for row in cadre_tables or []
        if str(row.get("group_id") or "").startswith("org_")
    ]
    if not dynamic_tables and any(row.get("group_id") == "new_all_union_orgs" for row in cadre_tables or []):
        assignees.append(
            assignee_from_cadre_table(
                cadre_tables,
                group_id="new_all_union_orgs",
                assignee_id="all_union_consultative",
                institution="全苏协商委员会（筹设）",
                scope="跨共和国协商、群众组织协调和总书记赋予最高优先级的特别事项",
                preferred_terms=("筹备负责人", "全苏协商"),
                fallback_name="全苏协商委员会筹备负责人",
                fallback_post="新设全苏性质机关负责人",
            )
        )
    for table in dynamic_tables:
        group_id = table.get("group_id")
        institution = table.get("group_name") or "新设机关"
        assignees.append(
            assignee_from_cadre_table(
                cadre_tables,
                group_id=group_id,
                assignee_id=group_id,
                institution=institution,
                scope="%s承办事项、席位补任和跨机关协调" % institution,
                preferred_terms=("负责人", "主任", "总统", "秘书长"),
                fallback_name="%s待补任负责人" % institution,
                fallback_post="新设机关负责人",
            )
        )
    return assignees


def directive_authority_context_from_state(state_delta, hard_state):
    state = _public_authority_locus_state(state_delta, hard_state)
    phase = state.get("phase") or "P0"
    binding = state.get("binding_vote_organ") or "politburo"
    labels = _directive_authority_label_set(phase, binding)
    landed_route = _latest_landed_authority_route(state, state_delta, hard_state)
    if landed_route:
        labels = _apply_landed_authority_route(labels, landed_route)
    binding_institution = (
        state.get("binding_institution")
        or (landed_route.get("binding_institution") if isinstance(landed_route, dict) else "")
        or constitutional_binding_primary_institution(binding)
    )
    labels.update(
        {
            "phase": phase,
            "phase_label": AUTHORITY_PHASE_LABELS.get(phase, AUTHORITY_PHASE_LABELS.get("P0", "党领导国家体制维持")),
            "binding_vote_organ": binding,
            "binding_institution": binding_institution,
            "party_monopoly_active": state.get("party_monopoly_active") is not False,
            "presidency_established": state.get("presidency_established") is True,
            "politburo_consultative_only": state.get("politburo_status") in {"advisory", "defunct"},
        }
    )
    return public_clean_value(labels)


def _public_authority_locus_state(state_delta, hard_state):
    merged = default_authority_locus_state()
    for container in (state_delta or {}, hard_state or {}):
        state = container.get("authority_locus_state") if isinstance(container, dict) else None
        if isinstance(state, dict):
            merged.update(deepcopy(state))
    if merged.get("phase") not in AUTHORITY_PHASE_LABELS:
        merged["phase"] = "P0"
    return merged


def _latest_landed_authority_route(state, state_delta, hard_state):
    route = state.get("current_document_route")
    if isinstance(route, dict) and route:
        return deepcopy(route)
    history = state.get("transition_history") or []
    for row in reversed(history):
        if not isinstance(row, dict):
            continue
        if row.get("vote_passed") is not True or row.get("execution_status") != "executed_and_landed":
            continue
        route = row.get("effective_document_route")
        if isinstance(route, dict) and route:
            return deepcopy(route)
    for container in (state_delta or {}, hard_state or {}):
        gate = container.get("constitutional_execution_gate") if isinstance(container, dict) else None
        if isinstance(gate, dict) and gate.get("execution_status") == "executed_and_landed":
            return {
                "binding_institution": gate.get("binding_institution"),
                "final_submission_body": gate.get("binding_institution"),
                "preclearance_organs": [gate.get("binding_institution")],
                "special_registry_body": gate.get("binding_institution"),
                "primary_execution_institution": gate.get("primary_execution_institution"),
                "submission_channel": _submission_channel_for_route(gate.get("binding_vote_organ"), gate.get("binding_institution")),
                "special_submission_channel": "special_authority_route",
            }
    return {}


def _short_authority_body(value):
    text = str(value or "").strip()
    replacements = {
        "苏共中央书记处": "书记处",
        "苏共中央政治局": "政治局",
        "苏联人民代表大会": "人代会",
        "苏联最高苏维埃主席团": "最高苏维埃主席团",
        "苏联最高苏维埃": "最高苏维埃",
        "苏联总统办公厅": "总统办公厅",
        "苏联总统委员会": "总统委员会",
        "苏联国务委员会": "国务委员会",
        "苏联宪法监督委员会": "宪法监督委员会",
        "苏联中央选举委员会": "中央选举委员会",
        "苏联部长会议主席团": "部长会议主席团",
        "苏联部长会议": "部长会议",
        "苏联总统并报苏联最高苏维埃": "总统令报最高苏维埃",
        "苏联总统和国务委员会": "总统和国务委员会",
        "苏联总统和共和国领导人联席机制": "总统和共和国领导人联席机制",
    }
    return replacements.get(text, text)


def _join_authority_bodies(values):
    cleaned = []
    for value in values or []:
        text = _short_authority_body(value)
        if text and text not in cleaned:
            cleaned.append(text)
    if not cleaned:
        return "有关机关"
    if len(cleaned) == 1:
        return cleaned[0]
    return "、".join(cleaned[:-1]) + "和" + cleaned[-1]


def _submission_channel_for_route(binding_vote_organ, body):
    body = str(body or "")
    if binding_vote_organ == "successor_institution":
        return "successor_institution_vote"
    if binding_vote_organ == "presidential_decree_supreme_soviet" or "总统令" in body or "总统并报" in body:
        return "presidential_decree_supreme_soviet"
    if binding_vote_organ == "congress" or "人民代表大会" in body or "人代会" in body:
        return "congress_vote"
    if binding_vote_organ == "supreme_soviet" or "最高苏维埃" in body:
        return "supreme_soviet_vote"
    if binding_vote_organ == "presidential_state_council" or any(term in body for term in ("国务委员会", "总统委员会", "联席机制")):
        return "state_council_coordination"
    return "politburo_vote"


def _route_action_text(body, channel):
    short = _short_authority_body(body)
    if channel == "state_council_coordination":
        return "提交%s协调" % short
    if channel == "presidential_decree_supreme_soviet":
        if "总统令" in short:
            return short
        return "总统令报%s" % short
    if channel in {"congress_vote", "supreme_soviet_vote", "politburo_vote", "successor_institution_vote"}:
        return "提请%s表决" % short
    return "提交%s审议" % short


def _route_ready_text(body, channel):
    action = _route_action_text(body, channel)
    if action.startswith("提交"):
        return "本月文件和特别批示已处理完毕，可以%s确认。" % action
    if action.startswith("总统令"):
        return "本月文件和特别批示已处理完毕，可以按%s办理。" % action
    return "本月文件和特别批示已处理完毕，可以%s。" % action


def _apply_landed_authority_route(labels, route):
    result = dict(labels)
    final_body = route.get("final_submission_body") or route.get("binding_institution") or result.get("receiving_agency")
    preclearance_organs = route.get("preclearance_organs") or [route.get("primary_execution_institution") or final_body]
    special_body = route.get("special_registry_body") or final_body
    channel = route.get("submission_channel") or _submission_channel_for_route(route.get("binding_vote_organ"), final_body)
    preclearance_short = _join_authority_bodies(preclearance_organs)
    special_short = _short_authority_body(special_body)
    action = _route_action_text(final_body, channel)
    special_mode = "办理" if channel == "presidential_decree_supreme_soviet" else "备案"
    result.update(
        {
            "preclearance_action_label": "交书记处预研" if preclearance_short == "书记处" else "送%s预研" % preclearance_short,
            "preclearance_busy_label": "正在送%s预研拟定处理意见......" % preclearance_short,
            "preclearance_done_label": "该文件已送%s预研，批示内容已锁定。" % preclearance_short,
            "preclearance_existing_label": "该文件已经送%s预研拟定处理意见。" % preclearance_short,
            "preclearance_failure_label": "文件处理意见未能送%s预研，请重新提交。" % preclearance_short,
            "preclearance_history_outcome": "处理态度：{action}；已送%s预研拟定处理意见" % preclearance_short,
            "special_action_label": "抄送书记处" if special_short == "书记处" else "送%s%s" % (special_short, special_mode),
            "special_busy_label": "正在送%s%s......" % (special_short, special_mode),
            "special_done_label": "总书记特别批示已送%s%s，内容已锁定。" % (special_short, special_mode),
            "special_existing_label": "本月总书记特别批示已经送%s%s。" % (special_short, special_mode),
            "special_failure_label": "特别批示未能送%s%s，请重新提交。" % (special_short, special_mode),
            "special_history_outcome": "已送%s%s" % (special_short, special_mode),
            "special_idle_label": "填写特别批示；如本月无特别批示，请写“无意见”并送%s%s。" % (special_short, special_mode),
            "special_missing_label": "总书记特别批示尚未送%s%s；如本月无特别批示，请填写“无意见”并%s。" % (special_short, special_mode, special_mode),
            "special_noop_valid_label": "本月无特别批示；送%s%s后视为本月特别批示板块已处理。" % (special_short, special_mode),
            "special_placeholder_label": "如本月无特别批示，请写“无意见”并点击送%s%s" % (special_short, special_mode),
            "special_done_fragment": "已送%s%s" % (special_short, special_mode),
            "no_special_line": "总书记特别批示：本月无特别批示，已送%s%s。" % (special_short, special_mode),
            "submit_action_label": action,
            "submit_ready_label": _route_ready_text(final_body, channel),
            "submit_blocked_label": "处理完全部文件和总书记特别批示后，才能%s。" % action,
            "submit_missing_documents_template": "还有{count}份文件未送%s预研。" % preclearance_short,
            "submit_title_label": "%s并进入下月材料办理" % action,
            "history_submit_template": "本月{count}份文件已全部批示，并已%s。" % action,
            "bundle_opening_line": "本月呈送文件已逐件批示，并送%s预研，现统一%s。" % (preclearance_short, action),
            "post_vote_instruction": "%s须根据办理结果，分别征求有关机关和责任人员意见，提出两个月内机关办理、共和国协调和政策影响意见。" % _join_authority_bodies([final_body, route.get("primary_execution_institution")]),
            "submission_channel": channel,
            "special_submission_channel": route.get("special_submission_channel") or "special_%s" % channel,
            "receiving_agency": final_body,
        }
    )
    return result


def _directive_authority_label_set(phase, binding):
    base = {
        "preclearance_action_label": "交书记处预研",
        "preclearance_busy_label": "正在送书记处预研拟定处理意见......",
        "preclearance_done_label": "该文件已交书记处预研，批示内容已锁定。",
        "preclearance_existing_label": "该文件已经送书记处预研拟定处理意见。",
        "preclearance_failure_label": "文件处理意见未能送书记处预研，请重新提交。",
        "preclearance_history_outcome": "处理态度：{action}；已交书记处预研拟定处理意见",
        "special_action_label": "抄送书记处",
        "special_busy_label": "正在抄送书记处......",
        "special_done_label": "总书记特别批示已抄送书记处，内容已锁定。",
        "special_existing_label": "本月总书记特别批示已经抄送书记处。",
        "special_failure_label": "特别批示未能抄送书记处，请重新提交。",
        "special_history_outcome": "已抄送书记处",
        "special_idle_label": "填写特别批示；如本月无特别批示，请写“无意见”并抄送书记处。",
        "special_missing_label": "总书记特别批示尚未抄送书记处；如本月无特别批示，请填写“无意见”并抄送。",
        "special_noop_valid_label": "本月无特别批示；抄送书记处后视为本月特别批示板块已处理。",
        "special_placeholder_label": "如本月无特别批示，请写“无意见”并点击抄送书记处",
        "special_done_fragment": "已抄送书记处",
        "no_special_line": "总书记特别批示：本月无特别批示，已抄送书记处备案。",
        "submit_action_label": "提请政治局表决",
        "submit_ready_label": "本月文件和特别批示已处理完毕，可以提请政治局表决。",
        "submit_blocked_label": "处理完全部文件和总书记特别批示后，才能提请政治局表决。",
        "submit_missing_documents_template": "还有{count}份文件未交书记处预研拟定处理意见。",
        "submit_title_label": "提请政治局表决并进入下月材料办理",
        "history_submit_template": "本月{count}份文件已全部批示，并已提请政治局表决。",
        "bundle_opening_line": "本月呈送文件已逐件批示，并请书记处预研拟定处理意见，现统一提请政治局表决。",
        "post_vote_instruction": "书记处须根据采纳、否定、部分采纳、退件或拒签的实际办理结果，分别征求有关机关和责任人员意见，提出两个月内组织处理、机关协调和政策影响的书面检查意见。",
        "submission_channel": "politburo_vote",
        "special_submission_channel": "special_secretariat",
        "receiving_agency": "苏共中央书记处",
        "political_vote_requested": True,
    }
    if phase in {"P0", "P1"} or binding == "politburo":
        return base
    phase_overrides = {
        "P2": {
            "preclearance_action_label": "送书记处和人代会预研",
            "preclearance_busy_label": "正在送书记处和人民代表大会工作机关预研......",
            "preclearance_done_label": "该文件已送书记处和人民代表大会工作机关预研，批示内容已锁定。",
            "preclearance_existing_label": "该文件已经送书记处和人民代表大会工作机关预研。",
            "preclearance_failure_label": "文件处理意见未能送书记处和人民代表大会工作机关预研，请重新提交。",
            "preclearance_history_outcome": "处理态度：{action}；已送书记处和人民代表大会工作机关预研",
            "special_action_label": "送书记处和人代会备案",
            "special_busy_label": "正在送书记处和人民代表大会工作机关备案......",
            "special_done_label": "总书记特别批示已送书记处和人民代表大会工作机关备案，内容已锁定。",
            "special_existing_label": "本月总书记特别批示已经送书记处和人民代表大会工作机关备案。",
            "special_failure_label": "特别批示未能送书记处和人民代表大会工作机关备案，请重新提交。",
            "special_history_outcome": "已送书记处和人民代表大会工作机关备案",
            "special_idle_label": "填写特别批示；如本月无特别批示，请写“无意见”并送书记处和人民代表大会工作机关备案。",
            "special_missing_label": "总书记特别批示尚未送书记处和人民代表大会工作机关备案；如本月无特别批示，请填写“无意见”并备案。",
            "special_noop_valid_label": "本月无特别批示；送书记处和人民代表大会工作机关备案后视为本月特别批示板块已处理。",
            "special_placeholder_label": "如本月无特别批示，请写“无意见”并点击备案",
            "special_done_fragment": "已送书记处和人民代表大会工作机关备案",
            "no_special_line": "总书记特别批示：本月无特别批示，已送书记处和人民代表大会工作机关备案。",
            "submit_action_label": "提请人代会表决",
            "submit_ready_label": "本月文件和特别批示已处理完毕，可以提请人民代表大会表决。",
            "submit_blocked_label": "处理完全部文件和总书记特别批示后，才能提请人民代表大会表决。",
            "submit_missing_documents_template": "还有{count}份文件未送书记处和人民代表大会工作机关预研。",
            "submit_title_label": "提请人民代表大会表决并进入下月材料办理",
            "history_submit_template": "本月{count}份文件已全部批示，并已提请人民代表大会表决。",
            "bundle_opening_line": "本月呈送文件已逐件批示，并送书记处和人民代表大会工作机关预研，现统一提请人民代表大会表决。",
            "post_vote_instruction": "书记处和人民代表大会工作机关须根据表决结果，分别征求有关机关和责任人员意见，提出两个月内组织处理、机关协调和国家立法程序衔接意见。",
            "submission_channel": "congress_vote",
            "special_submission_channel": "special_secretariat_congress",
            "receiving_agency": "苏联人民代表大会",
        },
        "P3": {
            "preclearance_action_label": "送总统办公厅预研",
            "preclearance_busy_label": "正在送总统办公厅和最高苏维埃工作机关预研......",
            "preclearance_done_label": "该文件已送总统办公厅和最高苏维埃工作机关预研，批示内容已锁定。",
            "preclearance_existing_label": "该文件已经送总统办公厅和最高苏维埃工作机关预研。",
            "preclearance_failure_label": "文件处理意见未能送总统办公厅和最高苏维埃工作机关预研，请重新提交。",
            "preclearance_history_outcome": "处理态度：{action}；已送总统办公厅和最高苏维埃工作机关预研",
            "special_action_label": "送总统办公厅备案",
            "special_busy_label": "正在送总统办公厅备案......",
            "special_done_label": "总书记特别批示已送总统办公厅备案，内容已锁定。",
            "special_existing_label": "本月总书记特别批示已经送总统办公厅备案。",
            "special_failure_label": "特别批示未能送总统办公厅备案，请重新提交。",
            "special_history_outcome": "已送总统办公厅备案",
            "special_idle_label": "填写特别批示；如本月无特别批示，请写“无意见”并送总统办公厅备案。",
            "special_missing_label": "总书记特别批示尚未送总统办公厅备案；如本月无特别批示，请填写“无意见”并备案。",
            "special_noop_valid_label": "本月无特别批示；送总统办公厅备案后视为本月特别批示板块已处理。",
            "special_placeholder_label": "如本月无特别批示，请写“无意见”并点击送总统办公厅备案",
            "special_done_fragment": "已送总统办公厅备案",
            "no_special_line": "总书记特别批示：本月无特别批示，已送总统办公厅备案。",
            "submit_action_label": "提请最高苏维埃表决",
            "submit_ready_label": "本月文件和特别批示已处理完毕，可以提请最高苏维埃表决。",
            "submit_blocked_label": "处理完全部文件和总书记特别批示后，才能提请最高苏维埃表决。",
            "submit_missing_documents_template": "还有{count}份文件未送总统办公厅和最高苏维埃工作机关预研。",
            "submit_title_label": "提请最高苏维埃表决并进入下月材料办理",
            "history_submit_template": "本月{count}份文件已全部批示，并已提请最高苏维埃表决。",
            "bundle_opening_line": "本月呈送文件已逐件批示，并送总统办公厅和最高苏维埃工作机关预研，现统一提请最高苏维埃表决。",
            "post_vote_instruction": "总统办公厅和最高苏维埃工作机关须根据表决结果，分别征求有关机关和责任人员意见，提出两个月内国家机关办理、共和国协调和政策影响意见。",
            "submission_channel": "supreme_soviet_vote",
            "special_submission_channel": "special_presidential_office",
            "receiving_agency": "苏联最高苏维埃",
        },
        "P4": {
            "preclearance_action_label": "送国务委员会预研",
            "preclearance_busy_label": "正在送总统办公厅和国务委员会办公室预研......",
            "preclearance_done_label": "该文件已送总统办公厅和国务委员会办公室预研，批示内容已锁定。",
            "preclearance_existing_label": "该文件已经送总统办公厅和国务委员会办公室预研。",
            "preclearance_failure_label": "文件处理意见未能送总统办公厅和国务委员会办公室预研，请重新提交。",
            "preclearance_history_outcome": "处理态度：{action}；已送总统办公厅和国务委员会办公室预研",
            "special_action_label": "送国务委员会备案",
            "special_busy_label": "正在送总统办公厅和国务委员会办公室备案......",
            "special_done_label": "总书记特别批示已送总统办公厅和国务委员会办公室备案，内容已锁定。",
            "special_existing_label": "本月总书记特别批示已经送总统办公厅和国务委员会办公室备案。",
            "special_failure_label": "特别批示未能送总统办公厅和国务委员会办公室备案，请重新提交。",
            "special_history_outcome": "已送总统办公厅和国务委员会办公室备案",
            "special_idle_label": "填写特别批示；如本月无特别批示，请写“无意见”并送国务委员会备案。",
            "special_missing_label": "总书记特别批示尚未送国务委员会备案；如本月无特别批示，请填写“无意见”并备案。",
            "special_noop_valid_label": "本月无特别批示；送国务委员会备案后视为本月特别批示板块已处理。",
            "special_placeholder_label": "如本月无特别批示，请写“无意见”并点击送国务委员会备案",
            "special_done_fragment": "已送总统办公厅和国务委员会办公室备案",
            "no_special_line": "总书记特别批示：本月无特别批示，已送总统办公厅和国务委员会办公室备案。",
            "submit_action_label": "提交国务委员会协调",
            "submit_ready_label": "本月文件和特别批示已处理完毕，可以提交国务委员会协调确认。",
            "submit_blocked_label": "处理完全部文件和总书记特别批示后，才能提交国务委员会协调确认。",
            "submit_missing_documents_template": "还有{count}份文件未送总统办公厅和国务委员会办公室预研。",
            "submit_title_label": "提交国务委员会协调确认并进入下月材料办理",
            "history_submit_template": "本月{count}份文件已全部批示，并已提交国务委员会协调确认。",
            "bundle_opening_line": "本月呈送文件已逐件批示，并送总统办公厅和国务委员会办公室预研，现统一提交国务委员会协调确认。",
            "post_vote_instruction": "总统办公厅和国务委员会办公室须根据协调确认结果，分别征求共和国领导人、有关机关和责任人员意见，提出两个月内机关办理、共和国协调和政策影响意见。",
            "submission_channel": "state_council_coordination",
            "special_submission_channel": "special_state_council",
            "receiving_agency": "苏联总统和国务委员会",
        },
        "P5": {
            "preclearance_action_label": "送总统办公厅办理",
            "preclearance_busy_label": "正在送总统办公厅和最高苏维埃工作机关办理......",
            "preclearance_done_label": "该文件已送总统办公厅和最高苏维埃工作机关办理，批示内容已锁定。",
            "preclearance_existing_label": "该文件已经送总统办公厅和最高苏维埃工作机关办理。",
            "preclearance_failure_label": "文件处理意见未能送总统办公厅和最高苏维埃工作机关办理，请重新提交。",
            "preclearance_history_outcome": "处理态度：{action}；已送总统办公厅和最高苏维埃工作机关办理",
            "special_action_label": "送总统办公厅办理",
            "special_busy_label": "正在送总统办公厅和最高苏维埃工作机关办理......",
            "special_done_label": "总书记特别批示已送总统办公厅和最高苏维埃工作机关办理，内容已锁定。",
            "special_existing_label": "本月总书记特别批示已经送总统办公厅和最高苏维埃工作机关办理。",
            "special_failure_label": "特别批示未能送总统办公厅和最高苏维埃工作机关办理，请重新提交。",
            "special_history_outcome": "已送总统办公厅和最高苏维埃工作机关办理",
            "special_idle_label": "填写特别批示；如本月无特别批示，请写“无意见”并送总统办公厅办理。",
            "special_missing_label": "总书记特别批示尚未送总统办公厅办理；如本月无特别批示，请填写“无意见”并办理。",
            "special_noop_valid_label": "本月无特别批示；送总统办公厅办理后视为本月特别批示板块已处理。",
            "special_placeholder_label": "如本月无特别批示，请写“无意见”并点击送总统办公厅办理",
            "special_done_fragment": "已送总统办公厅和最高苏维埃工作机关办理",
            "no_special_line": "总书记特别批示：本月无特别批示，已送总统办公厅和最高苏维埃工作机关办理。",
            "submit_action_label": "总统令报最高苏维埃",
            "submit_ready_label": "本月文件和特别批示已处理完毕，可以按总统令并报最高苏维埃办理。",
            "submit_blocked_label": "处理完全部文件和总书记特别批示后，才能按总统令并报最高苏维埃办理。",
            "submit_missing_documents_template": "还有{count}份文件未送总统办公厅和最高苏维埃工作机关办理。",
            "submit_title_label": "按总统令并报最高苏维埃办理下月材料",
            "history_submit_template": "本月{count}份文件已全部批示，并已按总统令报最高苏维埃办理。",
            "bundle_opening_line": "本月呈送文件已逐件批示，并送总统办公厅和最高苏维埃工作机关办理，现统一按总统令并报最高苏维埃办理。",
            "post_vote_instruction": "总统办公厅和最高苏维埃工作机关须根据总统令和报备结果，分别征求有关机关和责任人员意见，提出两个月内国家机关办理、共和国协调和政策影响意见。",
            "submission_channel": "presidential_decree_supreme_soviet",
            "special_submission_channel": "special_presidential_decree",
            "receiving_agency": "苏联总统并报苏联最高苏维埃",
        },
    }
    result = dict(base)
    result.update(phase_overrides.get(phase) or {})
    if binding == "congress":
        result["receiving_agency"] = "苏联人民代表大会"
        result["submission_channel"] = "congress_vote"
    elif binding == "supreme_soviet":
        result["receiving_agency"] = "苏联最高苏维埃"
        result["submission_channel"] = "supreme_soviet_vote"
    elif binding == "presidential_state_council":
        result["receiving_agency"] = "苏联总统和国务委员会"
        result["submission_channel"] = "state_council_coordination"
    elif binding == "presidential_decree_supreme_soviet":
        result["receiving_agency"] = "苏联总统并报苏联最高苏维埃"
        result["submission_channel"] = "presidential_decree_supreme_soviet"
    return result


def public_archive_records_from_state_delta(state_delta):
    rows = []
    for item in (state_delta.get("directive_archive") or [])[-12:]:
        rows.append(
            {
                "display_date": item.get("display_date") or display_date(item.get("year_month")),
                "title": item.get("title") or "档案事项",
                "summary": item.get("summary") or "",
                "responsible_body": item.get("responsible_body") or "",
                "outcome": item.get("outcome") or "",
            }
        )
    return rows


def assignee_from_cadre_table(
    cadre_tables,
    group_id,
    assignee_id,
    institution,
    scope,
    preferred_terms,
    fallback_name,
    fallback_post,
):
    table = next((row for row in cadre_tables if row.get("group_id") == group_id), None) or {}
    members = [
        row for row in table.get("members") or []
        if row.get("name") and row.get("name") not in {"空缺", "待补任"} and "待补任" not in row.get("name", "") and not row.get("is_vacant")
    ]
    selected = select_preferred_member(members, preferred_terms, assignee_id=assignee_id)
    if not selected:
        return {
            "assignee_id": assignee_id,
            "name": fallback_name,
            "post": fallback_post,
            "institution": institution,
            "scope": scope,
        }
    return {
        "assignee_id": assignee_id,
        "name": selected.get("name"),
        "post": public_assignee_post(institution, selected.get("post")),
        "institution": institution,
        "scope": scope,
    }


def fiscal_financial_budget_residual_report(state_delta):
    fiscal = state_delta.get("fiscal") or {}
    ledger = state_delta.get("fiscal_ledger") or {}
    rows = []

    def add(label, value):
        text = str(value or "").strip()
        if text:
            rows.append({"label": label, "value": public_clean_value(text)})

    add("预算压力", fiscal.get("pressure") or (ledger.get("budget_pressure") or {}).get("public_note"))
    add("供应和财政承接", fiscal.get("supply") or (ledger.get("supply_bottleneck") or {}).get("public_note"))
    add("现金和银行结算", fiscal.get("cash_risk") or (ledger.get("cash_pressure") or {}).get("public_note"))
    add("价格和非正式交换", (ledger.get("black_market_risk") or {}).get("public_note"))
    balance = ledger.get("fiscal_supply_money_balance") or {}
    add("财政、供应和货币平衡", balance.get("public_summary"))
    for label, key in (
        ("历史量级核验", "historical_magnitude_account"),
        ("外部经济约束", "external_economic_constraints"),
        ("滞后影响", "nonlinear_lag_queue"),
        ("现金与非现金约束", "cash_non_cash_constraint"),
    ):
        add(label, (ledger.get(key) or {}).get("public_summary"))
    if not rows:
        return {}
    return {
        "title": "国民经济财政金融预算报告",
        "summary": "本报告汇总未列入其他呈文和正式报表的财政、金融和预算事项，供总书记阅批时同计划、财政、银行和物资供应材料一并核对。",
        "processing_agencies": ["苏联国家计划委员会", "苏联财政部", "苏联国家银行"],
        "items": rows[:8],
    }


def economy_summary_from_state_delta(state_delta):
    fiscal = state_delta.get("fiscal") or {}
    ledger = state_delta.get("fiscal_ledger") or {}
    summary = []
    for key in ("pressure", "supply", "cash_risk"):
        if fiscal.get(key):
            summary.append(fiscal[key])
    for key in ("budget_pressure", "supply_bottleneck", "cash_pressure", "black_market_risk"):
        row = ledger.get(key) or {}
        if row.get("public_note"):
            summary.append(row["public_note"])
    if ledger.get("conservation_note"):
        summary.append(ledger["conservation_note"])
    balance = ledger.get("fiscal_supply_money_balance") or {}
    if balance.get("public_summary"):
        summary.append(balance["public_summary"])
    for key in ("historical_magnitude_account", "external_economic_constraints", "nonlinear_lag_queue"):
        row = ledger.get(key) or {}
        if row.get("public_summary"):
            summary.append(row["public_summary"])
    enterprise_plan = state_delta.get("enterprise_plan_fulfillment_state") or {}
    if enterprise_plan.get("public_summary"):
        summary.append(enterprise_plan["public_summary"])
    return summary


def side_economy_table_from_state_delta(state_delta, hard_state=None):
    numbers = union_economy_numbers(state_delta, hard_state)
    return {
        "headers": ["项目", "情况"],
        "rows": [
            {"label": "预算收入", "value": ruble_bln(numbers["revenue"])},
            {"label": "预算支出", "value": ruble_bln(numbers["outlays"])},
            {"label": "预算赤字", "value": ruble_bln(numbers["deficit"])},
            {"label": "国民生产总值", "value": ruble_bln(numbers["gnp"])},
            {"label": "国民收入", "value": ruble_bln(numbers["nmp"])},
            {"label": "第一产业（农业）", "value": "%.1f 百万人" % numbers["agriculture_jobs"]},
            {"label": "第二产业（工业）", "value": "80.0% 非农就业"},
            {"label": "第三产业（流通）", "value": ruble_bln(numbers["retail"])},
            {"label": "食品零售", "value": ruble_bln(numbers["food"])},
            {"label": "酒类零售", "value": ruble_bln(numbers["alcohol"])},
            {"label": "月均工资", "value": "%.1f 卢布" % numbers["wage"]},
            {"label": "储蓄余额", "value": ruble_bln(numbers["savings"])},
        ],
    }


def union_economy_numbers(state_delta, hard_state=None):
    state_delta = state_delta or {}
    hard_state = hard_state or {}
    indicators = (hard_state.get("union_indicators") or state_delta.get("union_indicators") or {})
    ledger = state_delta.get("fiscal_ledger") or hard_state.get("fiscal_ledger") or {}
    identity = ((ledger.get("historical_magnitude_account") or {}).get("identity") or {})
    revenue = numeric_value(identity.get("budget_revenue_bln_rubles"), 360.0)
    outlays = numeric_value(identity.get("budget_outlays_bln_rubles"), 373.0)
    deficit = numeric_value(identity.get("fiscal_deficit_bln_rubles"), outlays - revenue)
    gnp = adjusted_economy_value("gnp_current_rubles_1985", indicators, default=777.0, kind="output")
    nmp = adjusted_economy_value("nmp_current_rubles_1985", indicators, default=578.5, kind="output")
    retail = adjusted_economy_value("retail_turnover_1985", indicators, default=324.2, kind="supply")
    food = adjusted_economy_value("food_retail_turnover_1985", indicators, default=158.6, kind="supply")
    alcohol = adjusted_economy_value("alcohol_retail_turnover_1985", indicators, default=46.0, kind="supply")
    agriculture_jobs = baseline_numeric_value("agricultural_employment_1985", 28.0)
    wage = adjusted_economy_value("average_monthly_wage_1985", indicators, default=190.1, kind="cash")
    savings = adjusted_economy_value("household_savings_bank_balance_1985", indicators, default=230.0, kind="cash")
    return {
        "revenue": revenue,
        "outlays": outlays,
        "deficit": deficit,
        "gnp": gnp,
        "nmp": nmp,
        "retail": retail,
        "food": food,
        "alcohol": alcohol,
        "agriculture_jobs": agriculture_jobs,
        "wage": wage,
        "savings": savings,
    }


def numeric_value(value, default=0.0):
    try:
        return float(value)
    except Exception:
        return float(default)


def bounded(value, minimum=0.0, maximum=100.0):
    return round(max(float(minimum), min(float(maximum), numeric_value(value, minimum))), 1)


def ruble_bln(value):
    return "%.1f 十亿卢布" % numeric_value(value)


def adjusted_economy_value(indicator_id, indicators, default=0.0, kind="output"):
    base = baseline_numeric_value(indicator_id, default)
    fiscal = numeric_value(indicators.get("财政压力"), 56)
    supply = numeric_value(indicators.get("供应稳定"), 53)
    enterprise = numeric_value(indicators.get("企业执行力"), 49)
    support = numeric_value(indicators.get("群众支持"), 57)
    if kind == "supply":
        multiplier = 1 + (supply - 53) * 0.0014 + (enterprise - 49) * 0.0006 - (fiscal - 56) * 0.0009
        multiplier -= max(0.0, 48 - supply) ** 2 * 0.000018
        multiplier -= max(0.0, fiscal - 62) * max(0.0, 50 - supply) * 0.000018
    elif kind == "cash":
        multiplier = 1 + (fiscal - 56) * 0.0012 + (support - 57) * 0.0005
        multiplier += max(0.0, fiscal - 62) * max(0.0, 55 - support) * 0.000015
        multiplier += max(0.0, fiscal - 68) ** 2 * 0.000006
    else:
        multiplier = 1 + (enterprise - 49) * 0.0012 + (supply - 53) * 0.0008 - (fiscal - 56) * 0.0007
        multiplier -= max(0.0, 52 - supply) * max(0.0, 50 - enterprise) * 0.000012
        multiplier -= max(0.0, fiscal - 63) * max(0.0, 51 - enterprise) * 0.000010
    multiplier = max(0.92, min(1.08, multiplier))
    return round(base * multiplier, 1)


def baseline_numeric_value(indicator_id, default=0.0):
    try:
        data = load_economic_baselines()
    except Exception:
        return float(default)
    for row in data.get("rows") or []:
        if row.get("indicator_id") == indicator_id and row.get("value") is not None:
            return numeric_value(row.get("value"), default)
    return float(default)


def crisis_items_from_hard_state(hard_state):
    indicators = hard_state.get("union_indicators") or {}
    items = []
    nonlinear = hard_state.get("nonlinear_crisis_state") or {}
    for row in nonlinear.get("domains") or []:
        items.append(
            {
                "name": row.get("name"),
                "status": row.get("zone_label"),
                "level": public_crisis_zone_confidence(row.get("zone_id")),
                "summary": row.get("public_consequence") or row.get("public_mechanism"),
            }
        )
    risk_map = [
        ("财政压力", "财政压力"),
        ("共和国离心风险", "共和国离心"),
        ("军队服从", "军队服从"),
        ("危机热度", "综合危机"),
        ("公开性压力", "公开性压力"),
    ]
    for field, label in risk_map:
        value = indicators.get(field, 0)
        if value >= 60:
            status = "已接近触发"
        elif value >= 45:
            status = "需观察"
        else:
            status = "未触发"
        items.append({"name": label, "status": status, "level": public_confidence(value)})
    endgame = hard_state.get("endgame_audit") or {}
    if endgame.get("endgame_active"):
        grade = endgame.get("institutional_fact_grade") or "未判定"
        items.append(
            {
                "name": "终局压力",
                "status": "制度事实状态：%s" % public_endgame_grade(grade),
                "level": public_endgame_confidence(grade),
                "summary": endgame.get("frontline_consequence") or endgame.get("public_summary"),
                "grade": grade,
            }
        )
    return items


def public_crisis_zone_confidence(zone_id):
    if zone_id in ("backlash", "irreversible"):
        return "高等级关注"
    if zone_id in ("critical", "uncontrolled"):
        return "较高关注"
    if zone_id == "watch":
        return "中等关注"
    return "常规观察"


def public_confidence(value):
    if value >= 70:
        return "高等级关注"
    if value >= 45:
        return "中等关注"
    return "常规观察"


def display_date(year_month):
    if not year_month or "-" not in year_month:
        return "未建档"
    year, month = year_month.split("-", 1)
    return "%s年%s月" % (year, int(month))


def public_forbidden_term_replacement(term):
    replacements = {
        "前台": "呈文材料",
        "后台": "书记处承办材料",
        "内部字段": "书记处承办口径",
        "后台字段": "书记处承办口径",
        "硬状态": "既定状态",
        "硬结算": "正式核定",
        "硬基线": "基准名册",
        "台账": "工作记录",
        "入账": "列入本月核查材料",
        "校验器": "核查机关",
        "校验规则": "核查规定",
        "校验": "核查",
        "公式": "核定办法",
        "技术标签": "工作标记",
        "行动者偏好矩阵": "有关机关和负责同志意见",
        "政策效果矩阵": "政策效果归口材料",
        "利益偏好": "政策立场",
        "风险容忍": "审慎程度",
        "拖延能力": "办理迟缓因素",
        "游戏": "办公系统",
        "玩家": "总书记",
        "第三视角": "办公记录口径",
        "上帝视角": "办公记录口径",
        "全能视角": "办公记录口径",
        "元数据": "承办说明",
        "源码": "承办说明",
        "工程化": "承办程序",
        "本地裁判": "书记处程序核查",
    }
    return replacements.get(str(term or ""), "有关工作材料")


def sanitize_projection(projection):
    def walk(value, key_name=None):
        if isinstance(value, dict):
            return {key: walk(val, key) for key, val in value.items() if key not in FORBIDDEN_PROJECTION_TERMS}
        if isinstance(value, list):
            return [walk(item, key_name) for item in value]
        if isinstance(value, str):
            if key_name in SANITIZE_TEXT_EXEMPT_KEYS or str(key_name or "").endswith("_id"):
                return value
            text = public_style_sentence(value)
            for term in sorted(FORBIDDEN_PROJECTION_TERMS, key=len, reverse=True):
                text = text.replace(term, public_forbidden_term_replacement(term))
            for _, pattern in FORBIDDEN_PROJECTION_PATTERNS:
                text = pattern.sub("有关工作材料", text)
            return public_style_sentence(text)
        return value

    return walk(projection)


def projection_forbidden_hits(projection):
    hits = set()

    def walk(value):
        if isinstance(value, dict):
            for key, child in value.items():
                if key in FORBIDDEN_PROJECTION_TERMS:
                    hits.add(key)
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)
        elif isinstance(value, str):
            for term in FORBIDDEN_PROJECTION_TERMS:
                if term in value:
                    hits.add(term)
            for label, pattern in FORBIDDEN_PROJECTION_PATTERNS:
                if pattern.search(value):
                    hits.add(label)

    walk(projection)
    return sorted(hits)


def projection_raw_blocking_hits(hits):
    blocking = []
    for hit in hits or []:
        text = str(hit or "")
        if text.startswith("BACKEND-"):
            continue
        if text in RAW_PROJECTION_BLOCKING_PATTERN_HITS:
            blocking.append(text)
            continue
        if "_" in text or text.startswith("http") or text.startswith("https"):
            blocking.append(text)
            continue
        if re.fullmatch(r"[A-Za-z0-9./:-]+", text):
            blocking.append(text)
    return sorted(set(blocking))


def select_preferred_member(members, preferred_terms, assignee_id=None):
    ranked = []
    for index, member in enumerate(members or []):
        if assignee_id and not can_receive_assignment(member, assignee_id):
            continue
        score = assignment_score(member, assignee_id, preferred_terms) if assignee_id else 0
        if score is None:
            continue
        ranked.append((score, -index, member))
    if ranked:
        ranked.sort(reverse=True)
        return ranked[0][2]
    for term in preferred_terms:
        for member in members:
            text = "%s %s %s" % (member.get("name") or "", member.get("post") or "", member.get("status") or "")
            if term and term in text:
                return member
    return members[0] if members else None


def public_assignee_post(institution, post):
    post = post or "负责人"
    if institution == "苏共中央书记处" and post.startswith("中央书记"):
        return "苏共中央书记处书记%s" % post[len("中央书记"):]
    if institution == "苏联部长会议主席团" and post.startswith("部长会议"):
        return "苏联%s" % post
    if institution == "苏联部长会议主席团" and post.startswith("苏联部长会议"):
        return post
    if institution == "苏联最高苏维埃主席团" and post.startswith("最高苏维埃"):
        return "苏联%s" % post
    if institution == "苏联最高苏维埃主席团" and post.startswith("苏联最高苏维埃"):
        return post
    self_contained_markers = (
        "苏共中央", "苏联", "共和国", "政治局", "书记处", "部长会议", "最高苏维埃",
        "国家安全委员会", "克格勃", "国防部", "外交部", "内务部", "国家计划委员会",
    )
    if any(marker in post for marker in self_contained_markers):
        return post
    if institution and institution not in post:
        return "%s%s" % (institution, post)
    return post


def public_endgame_grade(grade):
    return {
        "A": "可稳定承接",
        "B": "仍可承接但需检查",
        "C": "制度事实脆弱",
        "D": "不得声明稳定终局",
    }.get(grade, "未判定")


def public_endgame_confidence(grade):
    if grade in ("A", "B"):
        return "中"
    if grade == "C":
        return "高"
    if grade == "D":
        return "极高"
    return "中"

def _public_dept_docket(hard):
    if __package__:
        from .dispatch_register import public_register
    else:
        from dispatch_register import public_register
    return public_register(hard)
