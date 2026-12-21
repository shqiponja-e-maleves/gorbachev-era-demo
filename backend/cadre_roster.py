from copy import deepcopy


CANONICAL_PERSON_PROFILES = {
    "gorbachev": {
        "canonical_name": "米·谢·戈尔巴乔夫",
        "full_name": "米哈伊尔·谢尔盖耶维奇·戈尔巴乔夫",
        "display_name": "米·谢·戈尔巴乔夫",
        "aliases": [],
        "is_player": True,
        "can_receive_special_directive": False,
        "portfolio_tags": ["general_secretary", "player"],
        "assignment_priority": {},
    },
    "gromyko": {
        "canonical_name": "安·安·葛罗米柯",
        "full_name": "安德烈·安德烈耶维奇·葛罗米柯",
        "display_name": "安·安·葛罗米柯",
        "aliases": ["安·安·格罗米柯", "安·安·格罗米科", "格罗米柯"],
        "is_player": False,
        "can_receive_special_directive": True,
        "portfolio_tags": ["diplomacy", "supreme_soviet", "state_protocol", "legal"],
        "assignment_priority": {"supreme_soviet": 90, "foreign_affairs": 80},
    },
    "kuznetsov_vv": {
        "canonical_name": "瓦·瓦·库兹涅佐夫",
        "full_name": "瓦西里·瓦西里耶维奇·库兹涅佐夫",
        "display_name": "瓦·瓦·库兹涅佐夫",
        "aliases": [],
        "is_player": False,
        "can_receive_special_directive": True,
        "portfolio_tags": ["supreme_soviet", "acting_chair", "legal", "state_protocol"],
        "assignment_priority": {"supreme_soviet": 100},
    },
    "ligachev": {
        "canonical_name": "叶·库·利加乔夫",
        "full_name": "叶戈尔·库兹米奇·利加乔夫",
        "display_name": "叶·库·利加乔夫",
        "aliases": [],
        "is_player": False,
        "can_receive_special_directive": True,
        "portfolio_tags": ["party", "organization", "cadres", "discipline"],
        "assignment_priority": {"party_secretariat": 100},
    },
    "tikhonov": {
        "canonical_name": "尼·亚·吉洪诺夫",
        "full_name": "尼古拉·亚历山德罗维奇·吉洪诺夫",
        "display_name": "尼·亚·吉洪诺夫",
        "aliases": [],
        "is_player": False,
        "can_receive_special_directive": True,
        "portfolio_tags": ["government", "economy", "budget", "supply"],
        "assignment_priority": {"council_ministers": 100},
    },
    "ryzhkov": {
        "canonical_name": "尼·伊·雷日科夫",
        "full_name": "尼古拉·伊万诺维奇·雷日科夫",
        "display_name": "尼·伊·雷日科夫",
        "aliases": [],
        "is_player": False,
        "can_receive_special_directive": True,
        "portfolio_tags": ["government", "economy", "industry", "supply"],
        "assignment_priority": {"council_ministers": 90},
    },
    "romanov": {
        "canonical_name": "格·瓦·罗曼诺夫",
        "full_name": "格里戈里·瓦西里耶维奇·罗曼诺夫",
        "display_name": "格·瓦·罗曼诺夫",
        "aliases": ["格·维·罗曼诺夫"],
        "is_player": False,
        "can_receive_special_directive": True,
        "portfolio_tags": ["party", "industry", "defense_industry", "discipline"],
        "assignment_priority": {"party_secretariat": 66},
    },
    "dolgikh": {
        "canonical_name": "弗·伊·多尔吉赫",
        "full_name": "弗拉基米尔·伊万诺维奇·多尔吉赫",
        "display_name": "弗·伊·多尔吉赫",
        "aliases": [],
        "is_player": False,
        "can_receive_special_directive": True,
        "portfolio_tags": ["party", "industry", "energy", "heavy_industry"],
        "assignment_priority": {"party_secretariat": 72},
    },
    "ponomarev": {
        "canonical_name": "鲍·尼·波诺马廖夫",
        "full_name": "鲍里斯·尼古拉耶维奇·波诺马廖夫",
        "display_name": "鲍·尼·波诺马廖夫",
        "aliases": ["鲍·尼·波诺马列夫", "波诺马廖夫"],
        "is_player": False,
        "can_receive_special_directive": True,
        "portfolio_tags": ["party", "international", "ideology", "communist_movement"],
        "assignment_priority": {"party_secretariat": 70, "foreign_affairs": 70},
    },
    "rusakov": {
        "canonical_name": "康·维·鲁萨科夫",
        "full_name": "康斯坦丁·维克托罗维奇·鲁萨科夫",
        "display_name": "康·维·鲁萨科夫",
        "aliases": [],
        "is_player": False,
        "can_receive_special_directive": True,
        "portfolio_tags": ["party", "socialist_countries", "eastern_europe", "international"],
        "assignment_priority": {"party_secretariat": 68, "foreign_affairs": 62},
    },
    "zimyanin": {
        "canonical_name": "米·瓦·齐米亚宁",
        "full_name": "米哈伊尔·瓦西里耶维奇·齐米亚宁",
        "display_name": "米·瓦·齐米亚宁",
        "aliases": [],
        "is_player": False,
        "can_receive_special_directive": True,
        "portfolio_tags": ["party", "propaganda", "ideology", "culture", "media"],
        "assignment_priority": {"party_secretariat": 74},
    },
    "kapitonov": {
        "canonical_name": "伊·瓦·卡皮托诺夫",
        "full_name": "伊万·瓦西里耶维奇·卡皮托诺夫",
        "display_name": "伊·瓦·卡皮托诺夫",
        "aliases": [],
        "is_player": False,
        "can_receive_special_directive": True,
        "portfolio_tags": ["party", "organization", "cadres", "local_party"],
        "assignment_priority": {"party_secretariat": 84},
    },
    "nikonov": {
        "canonical_name": "维·彼·尼科诺夫",
        "full_name": "维克托·彼得罗维奇·尼科诺夫",
        "display_name": "维·彼·尼科诺夫",
        "aliases": [],
        "is_player": False,
        "can_receive_special_directive": True,
        "portfolio_tags": ["party", "agriculture", "food_supply", "rural_policy"],
        "assignment_priority": {"party_secretariat": 69},
    },
    "aliyev": {
        "canonical_name": "盖·阿·阿利耶夫",
        "full_name": "盖达尔·阿利耶维奇·阿利耶夫",
        "display_name": "盖·阿·阿利耶夫",
        "aliases": ["盖达尔·阿利耶维奇·阿利耶夫"],
        "is_player": False,
        "can_receive_special_directive": True,
        "portfolio_tags": ["government", "economy", "security", "republics", "supply"],
        "assignment_priority": {"council_ministers": 82},
    },
    "demichev": {
        "canonical_name": "彼·尼·杰米契夫",
        "full_name": "彼得·尼洛维奇·杰米契夫",
        "display_name": "彼·尼·杰米契夫",
        "aliases": [],
        "is_player": False,
        "can_receive_special_directive": True,
        "portfolio_tags": ["supreme_soviet", "culture", "state_protocol"],
        "assignment_priority": {"supreme_soviet": 70},
    },
    "menteshashvili": {
        "canonical_name": "滕·尼·门捷沙什维利",
        "full_name": "滕吉兹·尼古拉耶维奇·门捷沙什维利",
        "display_name": "滕·尼·门捷沙什维利",
        "aliases": ["门捷沙什维利", "Тенгиз Николаевич Ментешашвили", "Т. Н. Ментешашвили"],
        "is_player": False,
        "can_receive_special_directive": True,
        "portfolio_tags": ["legislative", "supreme_soviet", "legal", "state_protocol", "procedures"],
        "assignment_priority": {"supreme_soviet": 76},
    },
    "lukyanov": {
        "canonical_name": "阿·伊·卢基扬诺夫",
        "full_name": "阿纳托利·伊万诺维奇·卢基扬诺夫",
        "display_name": "阿·伊·卢基扬诺夫",
        "aliases": ["阿纳托利·伊万诺维奇·卢基亚诺夫", "阿纳托利·伊万诺维奇·卢基扬诺夫", "卢基亚诺夫", "卢基扬诺夫"],
        "is_player": False,
        "can_receive_special_directive": True,
        "portfolio_tags": ["legislative", "supreme_soviet", "legal", "state_protocol"],
        "assignment_priority": {"supreme_soviet": 100},
    },
    "kruchina": {
        "canonical_name": "尼·叶·克鲁奇纳",
        "full_name": "尼古拉·叶菲莫维奇·克鲁奇纳",
        "display_name": "尼·叶·克鲁奇纳",
        "aliases": ["尼古拉·叶菲莫维奇·克鲁奇纳", "克鲁奇纳"],
        "is_player": False,
        "can_receive_special_directive": True,
        "portfolio_tags": ["party", "property", "finance", "administration"],
        "assignment_priority": {"party_secretariat": 58},
    },
    "razumovsky": {
        "canonical_name": "格·彼·拉祖莫夫斯基",
        "full_name": "格奥尔基·彼得罗维奇·拉祖莫夫斯基",
        "display_name": "格·彼·拉祖莫夫斯基",
        "aliases": ["格奥尔基·彼得罗维奇·拉祖莫夫斯基", "拉祖莫夫斯基"],
        "is_player": False,
        "can_receive_special_directive": True,
        "portfolio_tags": ["party", "organization", "cadres", "local_party"],
        "assignment_priority": {"party_secretariat": 64},
    },
    "yakovlev": {
        "canonical_name": "亚·尼·雅科夫列夫",
        "full_name": "亚历山大·尼古拉耶维奇·雅科夫列夫",
        "display_name": "亚·尼·雅科夫列夫",
        "aliases": ["亚历山大·尼古拉耶维奇·雅科夫列夫", "亚历山大·尼古拉耶维奇·亚科夫列夫", "雅科夫列夫", "亚科夫列夫"],
        "is_player": False,
        "can_receive_special_directive": True,
        "portfolio_tags": ["party", "propaganda", "ideology", "culture", "media"],
        "assignment_priority": {"party_secretariat": 67},
    },
    "shauro": {
        "canonical_name": "瓦·菲·绍罗",
        "full_name": "瓦西里·菲利莫诺维奇·绍罗",
        "display_name": "瓦·菲·绍罗",
        "aliases": ["瓦西里·菲利莫诺维奇·绍罗", "绍罗"],
        "is_player": False,
        "can_receive_special_directive": True,
        "portfolio_tags": ["party", "culture", "media", "ideology"],
        "assignment_priority": {"party_secretariat": 52},
    },
}


M01_OPENING_BASELINE = {
    "year_month": "1985-06",
    "groups": {
        "politburo_members": [
            "gorbachev",
            "gromyko",
            "tikhonov",
            "romanov",
            "ligachev",
            "ryzhkov",
            "shcherbitsky",
            "aliyev",
            "grishin",
            "kunayev",
            "solomentsev",
            "vorotnikov",
            "chebrikov",
        ],
        "politburo_candidates": [
            "kuznetsov_vv",
            "shevardnadze",
            "dolgikh",
            "ponomarev",
            "demichev",
            "sokolov",
        ],
        "secretariat": [
            "gorbachev",
            "romanov",
            "ligachev",
            "ryzhkov",
            "dolgikh",
            "ponomarev",
            "rusakov",
            "zimyanin",
            "kapitonov",
            "nikonov",
        ],
        "supreme_soviet_presidium": ["kuznetsov_vv", "menteshashvili"],
        "council_ministers_presidium": [
            "tikhonov",
            "gromyko",
            "arkhipov",
            "aliyev",
            "talyzin",
            "baibakov",
            "dymshits",
            "ryabov_yakov",
            "smirnov_leonid",
            "shcherbina",
        ],
        "core_all_union_state_orgs": [
            "sokolov",
            "chebrikov",
            "fedorchuk",
            "terebilov",
            "rekunkov",
            "akhromeyev",
            "gromyko",
            "laptev_ivan",
        ],
        "cpsu_direct_apparatus": [
            "lukyanov",
            "kruchina",
            "razumovsky",
            "yakovlev",
            "shauro",
            "ryzhkov",
            "ponomarev",
            "rusakov",
            "afanasyev_viktor",
            "kosolapov",
            "yeltsin",
        ],
        "republic_party_first_secretaries": [
            "shcherbitsky",
            "kunayev",
            "shevardnadze",
            "slyunkov",
            "usmankhodzhayev",
            "bagirov",
            "griskevicius",
            "grossu",
            "pugo",
            "usubaliyev",
            "nabiyev",
            "demirchyan",
            "gapurov",
            "vaino",
        ],
    },
    "required_posts": {
        "kuznetsov_vv": ["第一副主席", "代行主席职责"],
        "gromyko": ["政治局委员", "外交部长"],
        "menteshashvili": ["主席团秘书"],
        "ligachev": ["中央书记"],
        "ryzhkov": ["中央书记"],
        "tikhonov": ["部长会议主席"],
        "chebrikov": ["政治局委员", "国家安全委员会主席"],
        "arkhipov": ["部长会议第一副主席"],
        "baibakov": ["国家计划委员会主席", "第一副主席"],
        "aliyev": ["政治局委员", "部长会议第一副主席"],
        "sokolov": ["苏联国防部部长"],
        "lukyanov": ["苏共中央总务部部长"],
        "kruchina": ["苏共中央事务管理局局长"],
        "razumovsky": ["苏共中央组织党务工作部部长"],
        "yakovlev": ["苏共中央宣传鼓动部部长"],
        "shauro": ["苏共中央文化部部长"],
        "yeltsin": ["建设部部长"],
    },
    "forbidden_opening_roles": [
        {
            "person_id": "gromyko",
            "group_id": "supreme_soviet_presidium",
            "post_contains": "主席",
            "reason": "1985年6月最高苏维埃主席团主席不得提前写为葛罗米柯；本月应为库兹涅佐夫代行口径。",
        }
    ],
}


CADRE_BOUNDARY_MONTHS = {
    "1985-06",
    "1985-07",
    "1985-09",
    "1985-10",
    "1986-02",
    "1987-01",
    "1988-09",
    "1990-03",
    "1991-08",
}


ASSIGNEE_REQUIRED_TAGS = {
    "party_secretariat": {"organization", "cadres", "discipline"},
    "council_ministers": {"government", "economy", "budget", "supply"},
    "supreme_soviet": {"legislative", "supreme_soviet", "legal", "state_protocol"},
    "all_union_consultative": {"all_union", "consultative", "republics", "mass_organizations"},
}


CADRE_PATRONAGE_LINKS = {
    "gorbachev": {
        "clients": {"yakovlev_an", "shevardnadze", "ryzhkov", "medvedev_vadim"},
        "network": "general_secretary_reform_network",
    },
    "ligachev": {
        "clients": {"kapitonov", "zimyanin", "solomentsev", "razumovsky"},
        "network": "secretariat_organization_network",
    },
    "gromyko": {
        "clients": {"shevardnadze"},
        "network": "foreign_policy_state_protocol_network",
    },
    "tikhonov": {
        "clients": {"ryzhkov", "dolgykh"},
        "network": "council_ministers_industrial_network",
    },
    "romanov": {
        "clients": {"dolgikh", "sokolov"},
        "network": "old_guard_industrial_defense_network",
    },
    "chebrikov": {
        "clients": {"kryuchkov", "bakatin"},
        "network": "security_services_network",
    },
}


def canonical_profile_for_person(person_id, fallback_name=""):
    profile = deepcopy(CANONICAL_PERSON_PROFILES.get(person_id) or {})
    canonical = profile.get("canonical_name") or fallback_name
    profile.setdefault("canonical_name", canonical)
    profile.setdefault("display_name", canonical)
    profile.setdefault("full_name", canonical)
    profile.setdefault("aliases", [])
    profile.setdefault("is_player", False)
    profile.setdefault("can_receive_special_directive", True)
    profile.setdefault("portfolio_tags", [])
    profile.setdefault("assignment_priority", {})
    return profile


def canonicalize_person_name(person_id, fallback_name=""):
    return canonical_profile_for_person(person_id, fallback_name).get("display_name") or fallback_name


def noncanonical_name_hits(value):
    text = value if isinstance(value, str) else ""
    hits = []
    if not text:
        return hits
    for profile in CANONICAL_PERSON_PROFILES.values():
        canonical = profile.get("display_name") or profile.get("canonical_name")
        for alias in profile.get("aliases") or []:
            if alias and alias != canonical and alias in text and canonical not in text:
                hits.append({"alias": alias, "canonical": canonical})
    return hits


def collect_noncanonical_name_hits(obj):
    hits = []

    def walk(value):
        if isinstance(value, str):
            hits.extend(noncanonical_name_hits(value))
        elif isinstance(value, list):
            for item in value:
                walk(item)
        elif isinstance(value, dict):
            for key, item in value.items():
                if key in {"aliases", "alias", "known_aliases"}:
                    continue
                # Legacy meeting identifiers use hyphens between the same initials.
                if key in {"actor_id","speaker_id"} and isinstance(item,str):
                    walk(item.replace("-", "·"))
                elif key in {"text","utterance"} and value.get("speaker_role") and value.get("utterance_kind") and isinstance(item,str):
                    # A spoken address may use the canonical surname alone. Keep the actual utterance.
                    for hit in noncanonical_name_hits(item):
                        alias=hit["alias"]
                        if alias==hit["canonical"].split("·")[-1] and alias+"同志" in item and alias not in item.replace(alias+"同志",""):
                            continue
                        hits.append(hit)
                else:
                    walk(item)

    walk(obj)
    unique = []
    seen = set()
    for hit in hits:
        key = (hit["alias"], hit["canonical"])
        if key not in seen:
            seen.add(key)
            unique.append(hit)
    return unique


def person_profile_from_member(member):
    return canonical_profile_for_person(member.get("person_id"), member.get("name") or "")


def can_receive_assignment(member, assignee_id):
    profile = person_profile_from_member(member)
    if profile.get("is_player"):
        return False
    if profile.get("can_receive_special_directive") is False:
        return False
    status_blob = "%s %s" % (member.get("post") or "", member.get("status") or "")
    if any(token in status_blob for token in ("卸任", "退休", "退出", "退居", "不再任", "免任", "停止履职")):
        return False
    if "总书记" in (member.get("post") or ""):
        return False
    required = ASSIGNEE_REQUIRED_TAGS.get(assignee_id)
    if not required:
        return True
    tags = set(profile.get("portfolio_tags") or [])
    return bool(required.intersection(tags))


def _safe_int(value, default=0):
    try:
        return int(float(value))
    except Exception:
        return default


def _member_active_group_ids(member):
    groups = set()
    for role in member.get("active_roles") or []:
        if isinstance(role, dict) and role.get("group_id"):
            groups.add(role.get("group_id"))
    return groups


def _cadre_patronage_state(person_id):
    patron = ""
    clients = set()
    network = ""
    direct = CADRE_PATRONAGE_LINKS.get(person_id) or {}
    if direct:
        clients.update(direct.get("clients") or set())
        network = direct.get("network") or ""
    for patron_id, row in CADRE_PATRONAGE_LINKS.items():
        if person_id in set(row.get("clients") or set()):
            patron = patron_id
            network = network or row.get("network") or ""
            break
    return {
        "patron_person_id": patron,
        "client_person_ids": sorted(clients),
        "patronage_network": network,
    }


def cadre_behavior_state_from_record(member, year_month, model=None, faction=None, active_group_ids=None):
    """Build the persistent actor state used by appointments and votes."""
    member = member or {}
    model = model or {}
    previous = deepcopy(member.get("behavior_state") or {})
    person_id = member.get("person_id") or ""
    # Pressure and network deltas are breakdowns of the totals, not additional penalties.
    current_grievance = (
        _safe_int(member.get("cadre_grievance_delta"))
    )
    previous_total = _safe_int(previous.get("cumulative_grievance"))
    previous_last = _safe_int(previous.get("last_grievance_delta"))
    cumulative_grievance = max(-12, min(36, previous_total - previous_last + current_grievance))
    agency_execution = (
        _safe_int(member.get("agency_execution_delta"))
    )
    trust = _safe_int(model.get("trust_general_secretary"), 55)
    loyalty = max(0, min(100, trust - cumulative_grievance * 2 + agency_execution))
    age = _safe_int(member.get("age"))
    if age >= 70:
        career_stage = "late_exit_sensitive"
    elif age >= 63:
        career_stage = "senior_bargaining"
    elif member.get("active_roles"):
        career_stage = "incumbent"
    else:
        career_stage = "out_of_office"
    active_groups = set(active_group_ids or _member_active_group_ids(member))
    anchors = sorted(set(model.get("anchors") or []) | active_groups)
    patronage = _cadre_patronage_state(person_id)
    risk_tolerance = _safe_int(model.get("risk_tolerance"), 50)
    opportunism_threshold = max(35, min(78, 58 - risk_tolerance // 6 + cumulative_grievance))
    loyalty_threshold = max(38, min(72, 54 + cumulative_grievance // 2 - agency_execution // 3))
    return {
        "state_id": previous.get("state_id") or "CADRE-BEHAVIOR-%s" % (person_id or "unknown"),
        "person_id": person_id,
        "month_id": member.get("month_id") or previous.get("month_id") or "",
        "year_month": year_month,
        "faction": faction or previous.get("faction") or "",
        "cumulative_grievance": cumulative_grievance,
        "last_grievance_delta": current_grievance,
        "loyalty_to_general_secretary": loyalty,
        "loyalty_threshold": loyalty_threshold,
        "career_stage": career_stage,
        "patronage_anchors": anchors,
        "patronage": patronage,
        "risk_tolerance": risk_tolerance,
        "opportunism_threshold": opportunism_threshold,
        "issue_memory": deepcopy(previous.get("issue_memory") or {}),
        "behavior_policy": "cross_month_actor_state_with_grievance_loyalty_patronage_career_stage",
        "visibility_level": "backend",
    }


def _assignment_behavior_adjustment(member, assignee_id):
    behavior = member.get("behavior_state") or {}
    adjustment = 0
    grievance = _safe_int(behavior.get("cumulative_grievance"))
    loyalty = _safe_int(behavior.get("loyalty_to_general_secretary"), 55)
    threshold = _safe_int(behavior.get("loyalty_threshold"), 54)
    anchors = set(behavior.get("patronage_anchors") or [])
    required = ASSIGNEE_REQUIRED_TAGS.get(assignee_id) or set()
    if grievance >= 18:
        adjustment -= 8
    elif grievance >= 10:
        adjustment -= 4
    if loyalty < threshold:
        adjustment -= min(10, max(2, (threshold - loyalty) // 3))
    elif loyalty >= threshold + 12:
        adjustment += 3
    if anchors & required:
        adjustment += 4
    if (behavior.get("patronage") or {}).get("patron_person_id") == "gorbachev":
        adjustment += 2
    if behavior.get("career_stage") == "late_exit_sensitive":
        adjustment -= 5
    elif behavior.get("career_stage") == "senior_bargaining":
        adjustment += 1
    return adjustment


def assignment_score(member, assignee_id, preferred_terms=()):
    if not can_receive_assignment(member, assignee_id):
        return None
    profile = person_profile_from_member(member)
    score = int((profile.get("assignment_priority") or {}).get(assignee_id) or 0)
    text = "%s %s %s" % (member.get("name") or "", member.get("post") or "", member.get("status") or "")
    for index, term in enumerate(preferred_terms or ()):
        if term and term in text:
            score += max(1, len(preferred_terms) - index)
    score += _assignment_behavior_adjustment(member, assignee_id)
    return score


def active_in_role_window(year_month, start, end):
    if not year_month:
        return False
    if start and year_month < start:
        return False
    if end and year_month > end:
        return False
    return True


def cadre_tables_by_group(cadre_tables):
    return {table.get("group_id"): table for table in cadre_tables or []}


def table_person_ids(cadre_tables, group_id):
    table = cadre_tables_by_group(cadre_tables).get(group_id) or {}
    return [
        member.get("person_id")
        for member in table.get("members") or []
        if member.get("person_id")
    ]


def member_for(cadre_tables, group_id, person_id):
    table = cadre_tables_by_group(cadre_tables).get(group_id) or {}
    for member in table.get("members") or []:
        if member.get("person_id") == person_id:
            return member
    return None


def validate_m01_opening_baseline(cadre_tables, personnel_registry, year_month):
    if year_month != M01_OPENING_BASELINE["year_month"]:
        return []
    notes = []
    for group_id, expected_ids in M01_OPENING_BASELINE["groups"].items():
        actual_ids = table_person_ids(cadre_tables, group_id)
        missing = [person_id for person_id in expected_ids if person_id not in actual_ids]
        unexpected = [person_id for person_id in actual_ids if person_id not in expected_ids]
        if missing:
            notes.append("M01 %s missing %s" % (group_id, ",".join(missing)))
        if unexpected:
            notes.append("M01 %s unexpected %s" % (group_id, ",".join(unexpected)))
    for rule in M01_OPENING_BASELINE["forbidden_opening_roles"]:
        member = member_for(cadre_tables, rule["group_id"], rule["person_id"])
        if member and rule["post_contains"] in (member.get("post") or ""):
            notes.append(rule["reason"])
    for person_id, required_terms in M01_OPENING_BASELINE["required_posts"].items():
        blob = " ".join(
            "%s %s" % (member.get("post") or "", member.get("status") or "")
            for table in cadre_tables or []
            for member in table.get("members") or []
            if member.get("person_id") == person_id
        )
        for term in required_terms:
            if term not in blob:
                notes.append("M01 %s missing required post/status term %s" % (person_id, term))
    records = {row.get("person_id"): row for row in (personnel_registry or {}).get("records") or []}
    gromyko = records.get("gromyko") or {}
    if gromyko and gromyko.get("name") != "安·安·葛罗米柯":
        notes.append("M01 gromyko canonical name mismatch")
    return notes


def validate_role_date_windows(personnel_registry):
    notes = []
    year_month = (personnel_registry or {}).get("year_month")
    if year_month != M01_OPENING_BASELINE["year_month"]:
        return notes
    for row in (personnel_registry or {}).get("records") or []:
        for role in row.get("active_roles") or []:
            if not active_in_role_window(year_month, role.get("start"), role.get("end")):
                notes.append(
                    "active role outside date window for %s/%s" % (row.get("person_id"), role.get("group_id"))
                )
    return notes


def validate_assignee_candidates(cadre_tables, year_month):
    notes = []
    party = [
        member
        for member in (cadre_tables_by_group(cadre_tables).get("secretariat") or {}).get("members") or []
        if member.get("person_id")
    ]
    party_eligible = [member for member in party if can_receive_assignment(member, "party_secretariat")]
    if any((member.get("person_id") == "gorbachev" or "总书记" in (member.get("post") or "")) for member in party_eligible):
        notes.append("party assignee candidates must exclude the player/general secretary")
    if year_month != M01_OPENING_BASELINE["year_month"]:
        return notes
    if not party_eligible:
        notes.append("M01 party secretariat has no eligible organization/cadre/discipline assignee")
    if "ligachev" not in [member.get("person_id") for member in party_eligible]:
        notes.append("M01 party assignee must include Ligachev as organization/cadre line")
    for assignee_id, group_id in (
        ("council_ministers", "council_ministers_presidium"),
        ("supreme_soviet", "supreme_soviet_presidium"),
    ):
        members = [
            member
            for member in (cadre_tables_by_group(cadre_tables).get(group_id) or {}).get("members") or []
            if member.get("person_id")
        ]
        if not any(can_receive_assignment(member, assignee_id) for member in members):
            notes.append("%s has no legal special directive assignee" % assignee_id)
    return notes
