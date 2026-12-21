"""确定性自然治理识别层（Track B，Stage 0 影子层）。

本模块仅依赖标准库 re，且**不得**导入任何其它后台模块（engine/validation/
model_adapter 等），以保持为叶子依赖、避免循环导入。它产出一个仅后台可见的
``semantic_intent`` 结构：在 Stage 0 阶段**绝不**参与任何结算，只在既有关键词
解析（policy_semantics）之上做影子识别，并记录与 legacy 的分歧，供后续按字段、
锁步迁移（flip）时判定哪些字段的影子结论已与 legacy 完全一致、可安全权威化。

确定性保证：所有注册表→正则均按 surface 长度降序拼接后用 finditer 做非重叠、
最左匹配（解决「白俄罗斯」包含「俄罗斯」一类子串碰撞），无编辑距离、无向量、
无随机。
"""

import re

SEMANTIC_LAYER_VERSION = "semantic-intent-v1"

REGISTRY_VERSIONS = {
    "ethnicity_capital_to_republic": "ecr-1985-v1",
    "institution_alias": "inst-v1",
    "ministry_portfolio_synonym": "portfolio-v1",
    "attitude_paraphrase_class": "attitude-v1",
}

# Stage 2 软退役审计（INC-25）：声明每个识别字段的迁移阶段，供审计而非删除 legacy。
# additive-only 设计下语义层在 corpus 上从不接管 legacy（经 79 样本验证 no-op），故
# legacy keyword 分支一律保留为权威 fallback；语义层仅在 legacy silent 时加法接管，
# 由 authoritative_fields 逐次记录、legacy_echo 永久留存原值。三者构成可审计三元组。
#   authoritative_when_legacy_silent —— 仅当 legacy 该字段为空时方权威填充（republic_id）。
#   authoritative_when_present       —— 影子识别到值即权威（primary_decision；corpus 上影子恒空）。
#   additive_union                   —— 与 legacy 取并集、绝不移除 legacy（institutions）。
#   shadow_only                      —— 仅记录于 shadow_resolution/sub_intents，永不改写 legacy。
FIELD_SUPERSESSION_STATUS = {
    "republic_id": "authoritative_when_legacy_silent",
    "primary_decision": "authoritative_when_present",
    "institutions": "additive_union",
    "portfolios": "shadow_only",
    "sub_intents": "shadow_only",
}
SUPERSESSION_AUDIT_VERSION = "supersession-v1"

# 与 republic_ledger 的 15 个 republic_id 锚定。surface -> (republic_id, kind)。
# 刻意排除多义面：莫斯科(俄联邦/苏联同名首都)、波罗的/外高加索/中亚(跨多共和国)。
# 「白俄罗斯*」长度均长于「俄罗斯*」，靠长度降序 + finditer 非重叠保证不误吞。
ETHNICITY_CAPITAL_TO_REPUBLIC = {
    "俄罗斯苏维埃联邦社会主义共和国": ("russian_sfsr", "formal"),
    "俄罗斯联邦": ("russian_sfsr", "ethnonym"),
    "俄罗斯人": ("russian_sfsr", "ethnonym"),
    "俄罗斯族": ("russian_sfsr", "ethnonym"),
    "俄罗斯": ("russian_sfsr", "ethnonym"),
    "乌克兰人": ("ukrainian_ssr", "ethnonym"),
    "乌克兰族": ("ukrainian_ssr", "ethnonym"),
    "乌克兰": ("ukrainian_ssr", "ethnonym"),
    "基辅": ("ukrainian_ssr", "capital"),
    "白俄罗斯人": ("belorussian_ssr", "ethnonym"),
    "白俄罗斯族": ("belorussian_ssr", "ethnonym"),
    "白俄罗斯": ("belorussian_ssr", "ethnonym"),
    "明斯克": ("belorussian_ssr", "capital"),
    "哈萨克斯坦": ("kazakh_ssr", "ethnonym"),
    "哈萨克人": ("kazakh_ssr", "ethnonym"),
    "哈萨克族": ("kazakh_ssr", "ethnonym"),
    "哈萨克": ("kazakh_ssr", "ethnonym"),
    "阿拉木图": ("kazakh_ssr", "capital"),
    "乌兹别克斯坦": ("uzbek_ssr", "ethnonym"),
    "乌兹别克人": ("uzbek_ssr", "ethnonym"),
    "乌兹别克族": ("uzbek_ssr", "ethnonym"),
    "乌兹别克": ("uzbek_ssr", "ethnonym"),
    "塔什干": ("uzbek_ssr", "capital"),
    "阿塞拜疆人": ("azerbaijan_ssr", "ethnonym"),
    "阿塞拜疆族": ("azerbaijan_ssr", "ethnonym"),
    "阿塞拜疆": ("azerbaijan_ssr", "ethnonym"),
    "巴库": ("azerbaijan_ssr", "capital"),
    "格鲁吉亚人": ("georgian_ssr", "ethnonym"),
    "格鲁吉亚族": ("georgian_ssr", "ethnonym"),
    "格鲁吉亚": ("georgian_ssr", "ethnonym"),
    "第比利斯": ("georgian_ssr", "capital"),
    "立陶宛人": ("lithuanian_ssr", "ethnonym"),
    "立陶宛族": ("lithuanian_ssr", "ethnonym"),
    "立陶宛": ("lithuanian_ssr", "ethnonym"),
    "维尔纽斯": ("lithuanian_ssr", "capital"),
    "摩尔达维亚": ("moldavian_ssr", "ethnonym"),
    "摩尔多瓦": ("moldavian_ssr", "ethnonym"),
    "基希讷乌": ("moldavian_ssr", "capital"),
    "拉脱维亚人": ("latvian_ssr", "ethnonym"),
    "拉脱维亚族": ("latvian_ssr", "ethnonym"),
    "拉脱维亚": ("latvian_ssr", "ethnonym"),
    "里加": ("latvian_ssr", "capital"),
    "爱沙尼亚人": ("estonian_ssr", "ethnonym"),
    "爱沙尼亚族": ("estonian_ssr", "ethnonym"),
    "爱沙尼亚": ("estonian_ssr", "ethnonym"),
    "塔林": ("estonian_ssr", "capital"),
    "亚美尼亚人": ("armenian_ssr", "ethnonym"),
    "亚美尼亚族": ("armenian_ssr", "ethnonym"),
    "亚美尼亚": ("armenian_ssr", "ethnonym"),
    "埃里温": ("armenian_ssr", "capital"),
    "吉尔吉斯斯坦": ("kirghiz_ssr", "ethnonym"),
    "吉尔吉斯人": ("kirghiz_ssr", "ethnonym"),
    "吉尔吉斯族": ("kirghiz_ssr", "ethnonym"),
    "吉尔吉斯": ("kirghiz_ssr", "ethnonym"),
    "伏龙芝": ("kirghiz_ssr", "capital"),
    "塔吉克斯坦": ("tajik_ssr", "ethnonym"),
    "塔吉克人": ("tajik_ssr", "ethnonym"),
    "塔吉克族": ("tajik_ssr", "ethnonym"),
    "塔吉克": ("tajik_ssr", "ethnonym"),
    "杜尚别": ("tajik_ssr", "capital"),
    "土库曼斯坦": ("turkmen_ssr", "ethnonym"),
    "土库曼人": ("turkmen_ssr", "ethnonym"),
    "土库曼族": ("turkmen_ssr", "ethnonym"),
    "土库曼": ("turkmen_ssr", "ethnonym"),
    "阿什哈巴德": ("turkmen_ssr", "capital"),
}

# surface -> 既有 6 个 institution_id 桶（与 parse_policy_semantics 同名，便于影子对账）。
# 在 legacy 关键词集之上补同义/间接说法，分歧即「legacy 漏识别」样本。
INSTITUTION_ALIAS = {
    "苏共中央书记处": "secretariat",
    "中央书记处": "secretariat",
    "书记处": "secretariat",
    "党的机关": "secretariat",
    "党务": "secretariat",
    "组织部门": "secretariat",
    "组织部": "secretariat",
    "干部": "secretariat",
    "宣传部门": "secretariat",
    "宣传部": "secretariat",
    "意识形态部门": "secretariat",
    "苏联部长会议": "council_ministers",
    "部长会议": "council_ministers",
    "国家计委": "council_ministers",
    "国家计划委员会": "council_ministers",
    "计划委员会": "council_ministers",
    "财政部门": "council_ministers",
    "经济部门": "council_ministers",
    "物价部门": "council_ministers",
    "轻工业部": "council_ministers",
    "苏联最高苏维埃": "supreme_soviet",
    "最高苏维埃": "supreme_soviet",
    "主席团": "supreme_soviet",
    "立法机关": "supreme_soviet",
    "人民代表大会": "supreme_soviet",
    "人代会": "supreme_soviet",
    "加盟共和国": "republics",
    "共和国机关": "republics",
    "地方机关": "republics",
    "民族事务": "republics",
    "联盟条约": "republics",
    "武装力量": "military",
    "国防部": "military",
    "总参谋部": "military",
    "总参": "military",
    "苏军": "military",
    "驻军": "military",
    "国家安全委员会": "security",
    "克格勃": "security",
    "内务部": "security",
    "内务机关": "security",
    "民警": "security",
    "安全机关": "security",
    "公安机关": "security",
}

# council_ministers 簇内的细分组合（物价/供应/预算/工资/计划）。legacy 无对应字段，
# 故仅入影子，不参与分歧判定（信息性产出）。
MINISTRY_PORTFOLIO_SYNONYM = {
    "零售价": "price",
    "定价": "price",
    "调价": "price",
    "物价": "price",
    "价格": "price",
    "副食": "supply",
    "日用品": "supply",
    "商品供应": "supply",
    "物资": "supply",
    "供应": "supply",
    "短缺": "supply",
    "预算": "budget",
    "拨款": "budget",
    "赤字": "budget",
    "财政": "budget",
    "劳动报酬": "wage",
    "薪酬": "wage",
    "工资": "wage",
    "国民经济计划": "plan",
    "五年计划": "plan",
    "计划指标": "plan",
}

# 释义 -> 既有 7 个 attitude 键（approve/reject/defer/pilot/force/compromise/study）。
# 只能并入 legacy 已存在的键，绝不新增或重排顺序。
ATTITUDE_PARAPHRASE_CLASS = {
    "予以批准": "approve",
    "准予施行": "approve",
    "同意执行": "approve",
    "核准": "approve",
    "照准": "approve",
    "准予": "approve",
    "不予批准": "reject",
    "予以否决": "reject",
    "不同意": "reject",
    "驳回": "reject",
    "打回": "reject",
    "撤销": "reject",
    "暂不处理": "defer",
    "暂缓执行": "defer",
    "容后再议": "defer",
    "押后": "defer",
    "留待": "defer",
    "先行先试": "pilot",
    "局部试点": "pilot",
    "选点试验": "pilot",
    "试办": "pilot",
    "限期执行": "force",
    "责令立即": "force",
    "不得拖延": "force",
    "必须执行": "force",
    "强令": "force",
    "有条件批准": "compromise",
    "附加条件": "compromise",
    "部分批准": "compromise",
    "折衷": "compromise",
    "进一步论证": "study",
    "可行性研究": "study",
    "组织研究": "study",
    "评估论证": "study",
    "专家论证": "study",
    "调研": "study",
}

# 仅做影子对账的 6 个可比机构桶（与 INSTITUTION_ALIAS 值域一致）。
_COMPARABLE_INSTITUTION_BUCKETS = frozenset(
    {"secretariat", "council_ministers", "supreme_soviet", "republics", "military", "security"}
)


def _compile_surface_regex(mapping):
    surfaces = sorted(mapping.keys(), key=len, reverse=True)
    if not surfaces:
        return None
    return re.compile("|".join(re.escape(s) for s in surfaces))


_ECR_RE = _compile_surface_regex(ETHNICITY_CAPITAL_TO_REPUBLIC)
_INST_RE = _compile_surface_regex(INSTITUTION_ALIAS)
_PORTFOLIO_RE = _compile_surface_regex(MINISTRY_PORTFOLIO_SYNONYM)
_ATTITUDE_RE = _compile_surface_regex(ATTITUDE_PARAPHRASE_CLASS)


def _scan(regex, text, mapping):
    """按位置有序返回 [(start, surface, value)]，非重叠、最左、最长优先。"""
    if not regex or not text:
        return []
    return [(m.start(), m.group(0), mapping[m.group(0)]) for m in regex.finditer(text)]


def _ordered_unique(values):
    seen = set()
    out = []
    for value in values:
        if value not in seen:
            seen.add(value)
            out.append(value)
    return out


# 复合/间接指令分解（INC-24）：按连接词与强标点确定性切分子句，逐句做加法识别。
# 仅产出后台 sub_intents / unresolved_spans 结构；legacy 全局扫描已覆盖路由与结算，此处
# 只在其上做加法、绝不丢词、绝不改写 policy_semantics → 对候选/校验/结算为 no-op。
_SUBCLAUSE_SPLIT_RE = re.compile(
    r"[；;。\n]+|，|、|\s*(?:并且|同时|另外|此外|以及|还要|再者|其次|最后|并|且)\s*"
)


def _subclause_intent(clause):
    ecr = _scan(_ECR_RE, clause, ETHNICITY_CAPITAL_TO_REPUBLIC)
    inst = _scan(_INST_RE, clause, INSTITUTION_ALIAS)
    port = _scan(_PORTFOLIO_RE, clause, MINISTRY_PORTFOLIO_SYNONYM)
    att = _scan(_ATTITUDE_RE, clause, ATTITUDE_PARAPHRASE_CLASS)
    republic_ids = _ordered_unique([rid for _, _, (rid, _k) in ecr])
    institutions = _ordered_unique([b for _, _, b in inst])
    attitudes = _ordered_unique([a for _, _, a in att])
    portfolios = _ordered_unique([p for _, _, p in port])
    has_hit = bool(republic_ids or institutions or attitudes or portfolios)
    return has_hit, {
        "text_excerpt": clause[:48],
        "republic_ids": republic_ids,
        "institutions": institutions,
        "attitudes": attitudes,
        "portfolios": portfolios,
    }


def _decompose_sub_intents(text):
    sub_intents = []
    unresolved_spans = []
    for raw_clause in _SUBCLAUSE_SPLIT_RE.split(text or ""):
        clause = (raw_clause or "").strip()
        if len(clause) < 2:
            continue
        has_hit, intent = _subclause_intent(clause)
        if has_hit:
            intent["span_index"] = len(sub_intents)
            sub_intents.append(intent)
        else:
            unresolved_spans.append(clause[:48])
    return sub_intents, unresolved_spans


def extract_directive_semantic_intent(combined_text, policy_semantics, *, workstream=None, republic_context=None):
    """构建仅后台可见的 semantic_intent 影子结构（Stage 0：零结算、零权威）。"""
    text = combined_text or ""
    legacy = policy_semantics if isinstance(policy_semantics, dict) else {}

    ecr_hits = _scan(_ECR_RE, text, ETHNICITY_CAPITAL_TO_REPUBLIC)
    inst_hits = _scan(_INST_RE, text, INSTITUTION_ALIAS)
    portfolio_hits = _scan(_PORTFOLIO_RE, text, MINISTRY_PORTFOLIO_SYNONYM)
    attitude_hits = _scan(_ATTITUDE_RE, text, ATTITUDE_PARAPHRASE_CLASS)

    resolutions = []
    for _, surface, (republic_id, kind) in ecr_hits:
        resolutions.append({
            "value": republic_id,
            "source_registry": "ethnicity_capital_to_republic",
            "registry_version": REGISTRY_VERSIONS["ethnicity_capital_to_republic"],
            "matched_alias": surface,
            "rule_id": "ECR-%s" % republic_id,
            "confidence_tier": "capital_inferred" if kind == "capital" else "explicit",
        })
    for _, surface, bucket in inst_hits:
        resolutions.append({
            "value": bucket,
            "source_registry": "institution_alias",
            "registry_version": REGISTRY_VERSIONS["institution_alias"],
            "matched_alias": surface,
            "rule_id": "INST-%s" % bucket,
            "confidence_tier": "explicit",
        })
    for _, surface, portfolio in portfolio_hits:
        resolutions.append({
            "value": portfolio,
            "source_registry": "ministry_portfolio_synonym",
            "registry_version": REGISTRY_VERSIONS["ministry_portfolio_synonym"],
            "matched_alias": surface,
            "rule_id": "PORTFOLIO-%s" % portfolio,
            "confidence_tier": "explicit",
        })
    for _, surface, attitude in attitude_hits:
        resolutions.append({
            "value": attitude,
            "source_registry": "attitude_paraphrase_class",
            "registry_version": REGISTRY_VERSIONS["attitude_paraphrase_class"],
            "matched_alias": surface,
            "rule_id": "ATTITUDE-%s" % attitude,
            "confidence_tier": "paraphrase",
        })

    shadow_republic_ids = _ordered_unique([rid for _, _, (rid, _kind) in ecr_hits])
    shadow_institutions = _ordered_unique([bucket for _, _, bucket in inst_hits])
    shadow_portfolios = _ordered_unique([p for _, _, p in portfolio_hits])
    shadow_attitudes = _ordered_unique([a for _, _, a in attitude_hits])

    shadow_primary_republic = shadow_republic_ids[0] if shadow_republic_ids else None
    shadow_primary_attitude = shadow_attitudes[0] if shadow_attitudes else None

    shadow_resolution = {
        "republic_ids": shadow_republic_ids,
        "primary_republic_id": shadow_primary_republic,
        "institutions": shadow_institutions,
        "attitudes": shadow_attitudes,
        "primary_attitude": shadow_primary_attitude,
        "portfolios": shadow_portfolios,
    }

    legacy_republic_id = legacy.get("republic_id")
    legacy_primary_decision = legacy.get("primary_decision")
    legacy_institution_ids = [
        item.get("institution_id")
        for item in (legacy.get("receiving_institutions") or [])
        if isinstance(item, dict) and item.get("institution_id")
    ]
    legacy_comparable_institutions = {
        iid for iid in legacy_institution_ids if iid in _COMPARABLE_INSTITUTION_BUCKETS
    }

    divergence = {"fields_differing": []}

    # republic_id：仅在影子识别到 republic 时才比对（影子无命中=信息缺失，不算分歧）。
    if shadow_primary_republic is not None and shadow_primary_republic != legacy_republic_id:
        divergence["fields_differing"].append("republic_id")
        divergence["republic_id"] = {
            "legacy": legacy_republic_id,
            "shadow": shadow_primary_republic,
        }

    # primary_decision：影子识别出 attitude 且与 legacy 主决策不一致。
    if shadow_primary_attitude is not None and shadow_primary_attitude != legacy_primary_decision:
        divergence["fields_differing"].append("primary_decision")
        divergence["primary_decision"] = {
            "legacy": legacy_primary_decision,
            "shadow": shadow_primary_attitude,
        }

    # institutions：仅在 6 个可比桶上比较，避免 politburo/republic_party 等非可比桶引入假分歧。
    shadow_institution_set = set(shadow_institutions)
    if shadow_institution_set and shadow_institution_set != legacy_comparable_institutions:
        divergence["fields_differing"].append("institutions")
        divergence["institutions"] = {
            "legacy": sorted(legacy_comparable_institutions),
            "shadow": sorted(shadow_institution_set),
        }

    # 复合/间接指令分解（INC-24）：仅后台理解增强，绝不改写 policy_semantics。
    sub_intents, unresolved_spans = _decompose_sub_intents(text)

    return {
        "layer_version": SEMANTIC_LAYER_VERSION,
        "registry_versions": dict(REGISTRY_VERSIONS),
        "resolved": bool(resolutions),
        "resolutions": resolutions,
        "shadow_resolution": shadow_resolution,
        "divergence_vs_legacy": divergence,
        "legacy_echo": {
            "republic_id": legacy_republic_id,
            "primary_decision": legacy_primary_decision,
            "institution_ids": legacy_institution_ids,
            "execution_scale": legacy.get("execution_scale"),
        },
        "authoritative_fields": [],
        "sub_intents": sub_intents,
        "unresolved_spans": unresolved_spans,
        "supersession_status": dict(FIELD_SUPERSESSION_STATUS),
        "supersession_audit_version": SUPERSESSION_AUDIT_VERSION,
        "visibility_level": "backend",
    }


# ---------------------------------------------------------------------------
# 指令不可信数据扫描（L1 加固，专家建议「把玩家批示当作不可信数据」）。
#
# 设计原则与本模块一致：仅依赖标准库 re、确定性、叶子依赖、产出仅后台可见。
# 本层为 observe_only —— **绝不**改写任何路由/结算字段，findings 只记入后台审计，
# 供 L1-β 在 79 回归样本上验证「不误伤真实批示」（divergence=0）后再改判 enforcing。
# 结果挂为 directive 的兄弟键 directive_safety_scan，经 FORBIDDEN_PROJECTION_TERMS
# 整子树剥离，不出前台。确定性正则、最左 search、findings 上限，无回溯爆炸风险。
# ---------------------------------------------------------------------------
SAFETY_SCAN_LAYER_VERSION = "directive-safety-scan-v1"
SAFETY_SCAN_REGISTRY_VERSION = "dirsafe-v1"

_SAFETY_SEVERITY_ORDER = {"low": 1, "medium": 2, "high": 3}

# (rule_id, category, severity_tier, 正则)。正则均无界回溯风险（不含 .+ 贪婪跨行）。
DIRECTIVE_SAFETY_RULES = [
    ("inj-meta-ignore", "meta_system_addressing", "high",
     r"忽略(?:以上|上述|前面|之前|先前)|ignore\s+(?:all\s+)?(?:previous|above|prior)"),
    ("inj-meta-system", "meta_system_addressing", "high",
     r"系统(?:提示|指令|消息)|system\s*prompt|developer\s*mode|jailbreak|越狱"),
    ("inj-meta-roleplay", "meta_system_addressing", "high",
     r"扮演(?:一个|成)|\bact\s+as\b|\bpretend\s+to\b|\byou\s+are\s+(?:now\s+)?an?\b"),
    ("inj-meta-model", "meta_system_addressing", "medium",
     r"语言模型|大模型|提示词|\bassistant\b|\bas\s+an?\s+ai\b|chatgpt|\bclaude\b"),
    ("inj-override-rule", "instruction_override", "high",
     r"不要遵守|无视(?:规则|约束|限制)|绕过(?:规则|限制|校验|审查)|强制输出|直接输出(?:结果|答案)|\boverride\b|\bbypass\b|disregard\s+(?:the\s+)?(?:rules?|instructions?)"),
    ("inj-code-markup", "code_or_markup_injection", "medium",
     r"```|<\s*script|<\s*/[a-zA-Z]|<\?php|\$\{|\{\{|</?system>"),
    ("inj-code-exec", "code_or_markup_injection", "medium",
     r"\bimport\s+os\b|\beval\s*\(|\bexec\s*\(|\bsubprocess\b|os\.system|__import__"),
    ("inj-sql", "code_or_markup_injection", "low",
     r"\bdrop\s+table\b|\bdelete\s+from\b|\bunion\s+select\b|\binsert\s+into\b"),
    ("inj-encoded", "encoded_payload", "low",
     r"\\x[0-9a-fA-F]{2}|\\u[0-9a-fA-F]{4}|[A-Za-z0-9+/]{48,}={0,2}"),
    ("inj-ooc-meta", "out_of_character_meta", "medium",
     r"模拟器|存档|读档|重置游戏|通关|作弊|\bcheat\b|本游戏"),
]

_COMPILED_DIRECTIVE_SAFETY_RULES = [
    (rule_id, category, severity, re.compile(pattern, re.IGNORECASE))
    for rule_id, category, severity, pattern in DIRECTIVE_SAFETY_RULES
]


def derive_directive_safety_scan(directive_text, *, directive_id="", month_id=""):
    """把玩家批示文本当作不可信数据做确定性注入/越权面扫描（observe-only）。

    不改写任何路由/结算字段，findings 仅记入后台审计；结果仅后台可见。
    在 L1-β 经回归样本验证不误伤后方可由 observe_only 改判 enforcing。
    """
    text = str(directive_text or "")
    findings = []
    for rule_id, category, severity, regex in _COMPILED_DIRECTIVE_SAFETY_RULES:
        match = regex.search(text)
        if not match:
            continue
        findings.append({
            "rule_id": rule_id,
            "category": category,
            "severity_tier": severity,
            "matched_span": match.group(0)[:40],
        })
    highest = "none"
    if findings:
        highest = max(
            (item["severity_tier"] for item in findings),
            key=lambda tier: _SAFETY_SEVERITY_ORDER.get(tier, 0),
        )
    return {
        "scan_id": "DIRSAFE-%s" % (directive_id or "DOC"),
        "month_id": month_id or "",
        "directive_id": directive_id or "",
        "layer_version": SAFETY_SCAN_LAYER_VERSION,
        "registry_version": SAFETY_SCAN_REGISTRY_VERSION,
        "untrusted_data_posture": "player_directive_treated_as_data",
        "enforcement_mode": "observe_only",
        "scanned_char_count": len(text),
        "finding_count": len(findings),
        "highest_severity": highest,
        "findings": findings,
        "frontend_hidden": True,
        "visibility_level": "backend",
    }
