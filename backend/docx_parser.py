import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List
from zipfile import ZipFile
import xml.etree.ElementTree as ET

try:
    from .calendar_index import MONTH_INDEX, QUARTER_INDEX
except ImportError:
    from calendar_index import MONTH_INDEX, QUARTER_INDEX


WORD_NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
RULE_HINTS = ("规则", "校验", "公式", "硬门槛", "不得", "必须", "须", "禁止", "台账", "复查", "显隐")


@dataclass
class ScriptIndex:
    script_version: str
    script_hash: str
    paragraphs: List[str]
    paragraph_index: List[Dict]
    heading_index: List[Dict]
    rule_catalog: List[Dict]
    formula_registry: List[Dict]
    visibility_policy: Dict
    monthly_calendar_index: List[Dict]
    quarter_index: List[Dict]
    validation_rule_index: List[Dict]
    frontend_projection_policy: Dict
    structured_resources: Dict

    def to_jsonable(self):
        return {
            "script_version": self.script_version,
            "script_hash": self.script_hash,
            "paragraph_count": len(self.paragraphs),
            "heading_count": len(self.heading_index),
            "rule_count": len(self.rule_catalog),
            "formula_count": len(self.formula_registry),
            "monthly_calendar_index": self.monthly_calendar_index,
            "quarter_index": self.quarter_index,
            "visibility_policy": self.visibility_policy,
            "frontend_projection_policy": self.frontend_projection_policy,
            "structured_version": (self.structured_resources.get("manifest") or {}).get("structured_version"),
            "regression_sample_count": len(self.structured_resources.get("regression_samples") or []),
        }


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_docx_paragraphs(path):
    path = Path(path)
    with ZipFile(path) as zf:
        xml = zf.read("word/document.xml")
    root = ET.fromstring(xml)
    paragraphs = []
    for para in root.findall(".//w:p", WORD_NS):
        parts = []
        for node in para.findall(".//w:t", WORD_NS):
            parts.append(node.text or "")
        text = "".join(parts).strip()
        if text:
            paragraphs.append(text)
    return paragraphs


def looks_like_heading(text):
    if len(text) > 80:
        return False
    patterns = [
        r"^[一二三四五六七八九十百]+、",
        r"^第[一二三四五六七八九十百]+[章节部]",
        r"^\d+[.、]\s*",
        r"^[A-Z]\.\s*",
        r"^M\d{2}",
        r"^Q\d{2}",
    ]
    return any(re.search(p, text) for p in patterns)


def build_paragraph_index(paragraphs):
    rows = []
    for idx, text in enumerate(paragraphs, 1):
        rows.append(
            {
                "paragraph_id": "P%05d" % idx,
                "ordinal": idx,
                "text": text,
                "char_count": len(text),
            }
        )
    return rows


def build_heading_index(paragraphs):
    rows = []
    current = None
    for idx, text in enumerate(paragraphs, 1):
        if looks_like_heading(text):
            current = {
                "heading_id": "H%04d" % (len(rows) + 1),
                "paragraph_id": "P%05d" % idx,
                "ordinal": idx,
                "title": text,
            }
            rows.append(current)
    return rows


def build_rule_catalog(paragraphs):
    rules = []
    for idx, text in enumerate(paragraphs, 1):
        if any(hint in text for hint in RULE_HINTS):
            priority = "P1"
            if any(word in text for word in ("不得", "必须", "硬校验", "硬门槛", "禁止")):
                priority = "P0"
            rules.append(
                {
                    "rule_id": "R%05d" % (len(rules) + 1),
                    "paragraph_id": "P%05d" % idx,
                    "priority": priority,
                    "text": text,
                    "keywords": [hint for hint in RULE_HINTS if hint in text],
                }
            )
    return rules


def build_formula_registry(paragraphs):
    formulas = [
        {
            "formula_id": "F-UNION-INDEX-DELTA",
            "name": "全联盟指标旧值-增减-新值守恒",
            "input_fields": ["old_value", "raw_delta", "modifier", "cap_floor"],
            "output_fields": ["new_value"],
            "validator": "old_value + raw_delta + modifier, then clamp 0..100",
        },
        {
            "formula_id": "F-MONTH-CONTINUITY",
            "name": "M01-M79 月份连续性",
            "input_fields": ["previous_month_id", "candidate_month_id"],
            "output_fields": ["continuity_pass"],
            "validator": "candidate ordinal equals previous ordinal + 1",
        },
        {
            "formula_id": "F-VISIBILITY",
            "name": "显隐边界双向审计",
            "input_fields": ["candidate", "projection"],
            "output_fields": ["leak_failure", "concealment_failure"],
            "validator": "block hidden fields and require policy-relevant facts",
        },
        {
            "formula_id": "F-DIRECTIVE-FEASIBILITY",
            "name": "总书记批示现实可行性 A/B/C/D",
            "input_fields": ["directive_text", "month_context", "hard_state"],
            "output_fields": ["feasibility_grade"],
            "validator": "D grade cannot create declared physical success",
        },
    ]
    for idx, text in enumerate(paragraphs, 1):
        if "公式" in text or "加权" in text or "守恒" in text:
            formulas.append(
                {
                    "formula_id": "F-SCRIPT-%04d" % len(formulas),
                    "name": text[:48],
                    "input_fields": [],
                    "output_fields": [],
                    "validator": "script-indexed formula paragraph P%05d" % idx,
                    "paragraph_id": "P%05d" % idx,
                }
            )
    return formulas


def build_visibility_policy():
    return {
        "frontend_allowed_tabs": [
            "overview",
            "documents",
            "indicators",
            "republics",
            "economy",
            "cadres",
            "crises",
            "international",
            "next_month",
        ],
        "frontend_allowed_fields": [
            "current_year_month",
            "month_id",
            "core_tensions",
            "situation_cards",
            "documents",
            "indicator_changes",
            "changed_republics",
            "economy_summary",
            "cadre_changes",
            "crisis_thresholds",
            "international_changes",
            "next_directives",
            "public_status",
        ],
        "backend_forbidden_fields": [
            "hidden_backend",
            "formula_registry",
            "rule_call_table",
            "gap_matrix",
            "defect_matrix",
            "political_vector",
            "faction_weight",
            "complete_fiscal_detail",
            "military_readiness_full_table",
            "personnel_permission_matrix",
        ],
        "must_surface_if_policy_relevant": [
            "document_success_or_failure",
            "cadre_appointment_or_removal",
            "republic_legal_status_change",
            "mass_action",
            "fiscal_supply_constraint",
            "military_action",
            "international_recognition",
            "endgame_pressure",
        ],
    }


def build_validation_rule_index():
    return [
        {"code": "FULL-SCRIPT-READ-MISSING", "severity": "blocker"},
        {"code": "MONTH-CONTINUITY-FAILED", "severity": "blocker"},
        {"code": "INVALID-JSON", "severity": "blocker"},
        {"code": "HARD-STATE-MISSING", "severity": "blocker"},
        {"code": "NUMERIC-FLOW-EVENT-MISSING", "severity": "blocker"},
        {"code": "FORMULA-RECALCULATION-FAILED", "severity": "blocker"},
        {"code": "FISCAL-SUPPLY-CONFLICT", "severity": "blocker"},
        {"code": "PERSONNEL-ELIGIBILITY-CONFLICT", "severity": "blocker"},
        {"code": "FRONTEND-LEAK-FAILED", "severity": "blocker"},
        {"code": "KEY-FACT-CONCEALED", "severity": "blocker"},
        {"code": "D-GRADE-WRITTEN-AS-SUCCESS", "severity": "blocker"},
        {"code": "RULE-CALL-COVERAGE-LOW", "severity": "warning"},
        {"code": "EVIDENCE-CHAIN-INCOMPLETE", "severity": "warning"},
    ]


def build_frontend_projection_policy():
    return {
        "source": "validated_hard_state_plus_candidate",
        "never_render_model_raw_text": True,
        "commit_condition": {
            "hard_gate_pass": True,
            "overall_score_min": 0.90,
            "blocker_count": 0,
            "leak_failure": False,
            "concealment_failure": False,
        },
        "tabs": build_visibility_policy()["frontend_allowed_tabs"],
    }


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_structured_resources(script_path):
    structured_root = Path(script_path).parent / "structured"
    manifest_path = structured_root / "script_manifest.json"
    if not manifest_path.exists():
        return {}
    manifest = load_json(manifest_path)
    resources = {"manifest": manifest, "root": str(structured_root)}
    for key, filename in manifest.get("resources", {}).items():
        target = structured_root / filename
        if target.exists():
            resources[key] = load_json(target)
    return resources


def normalize_structured_rules(rule_table):
    rules = []
    for rule in rule_table:
        text = "%s｜%s｜%s" % (
            rule.get("rule_name", ""),
            rule.get("trigger_condition", ""),
            rule.get("source_excerpt", ""),
        )
        row = dict(rule)
        row.setdefault("paragraph_id", rule.get("source_paragraph_id") or rule.get("rule_id"))
        row["paragraph_id"] = rule.get("source_paragraph_id") or row["paragraph_id"]
        row.setdefault("text", text)
        row["text"] = text
        row.setdefault("keywords", [rule.get("module", ""), rule.get("failure_code", "")])
        return_priority = row.get("priority") or "P1"
        row["priority"] = return_priority
        rules.append(row)
    return rules


def normalize_structured_formulas(formula_registry):
    formulas = []
    for formula in formula_registry:
        row = dict(formula)
        row.setdefault("name", row.get("formula_name") or row.get("formula_id"))
        row.setdefault("validator", row.get("validation_method", "registered_formula"))
        formulas.append(row)
    return formulas


def visibility_policy_from_structured(resources):
    policy = build_visibility_policy()
    projection_contract = resources.get("projection_contract") or {}
    if projection_contract:
        if projection_contract.get("tabs"):
            policy["frontend_allowed_tabs"] = projection_contract["tabs"]
        if projection_contract.get("allowlist_fields"):
            policy["frontend_allowed_fields"] = projection_contract["allowlist_fields"]
        if projection_contract.get("blocklist_fields"):
            policy["backend_forbidden_fields"] = projection_contract["blocklist_fields"]
        policy["concealment_rule"] = projection_contract.get("concealment_rule")
    return policy


def validation_rules_from_structured(resources):
    matrix = resources.get("validation_matrix") or []
    if not matrix:
        return build_validation_rule_index()
    return [
        {
            "code": item.get("failure_code"),
            "severity": item.get("severity", "blocker"),
            "layer": item.get("layer", "validation"),
            "frontend_message": item.get("frontend_message", "本轮结果未达发布条件"),
        }
        for item in matrix
    ]


def projection_policy_from_structured(resources):
    contract = resources.get("projection_contract") or {}
    policy = build_frontend_projection_policy()
    if contract:
        policy["tabs"] = contract.get("tabs", policy["tabs"])
        policy["allowlist_fields"] = contract.get("allowlist_fields", [])
        policy["blocklist_fields"] = contract.get("blocklist_fields", [])
        policy["concealment_rule"] = contract.get("concealment_rule")
        policy["ui_projection_only"] = contract.get("ui_projection_only", True)
    return policy


def parse_script(path):
    path = Path(path)
    script_hash = sha256_file(path)
    paragraphs = extract_docx_paragraphs(path)
    structured_resources = load_structured_resources(path)
    if structured_resources.get("rule_table"):
        rule_catalog = normalize_structured_rules(structured_resources["rule_table"])
    else:
        rule_catalog = build_rule_catalog(paragraphs)
    if structured_resources.get("formula_registry"):
        formula_registry = normalize_structured_formulas(structured_resources["formula_registry"])
    else:
        formula_registry = build_formula_registry(paragraphs)
    version = "script-%s" % script_hash[:12]
    return ScriptIndex(
        script_version=version,
        script_hash=script_hash,
        paragraphs=paragraphs,
        paragraph_index=build_paragraph_index(paragraphs),
        heading_index=build_heading_index(paragraphs),
        rule_catalog=rule_catalog,
        formula_registry=formula_registry,
        visibility_policy=visibility_policy_from_structured(structured_resources),
        monthly_calendar_index=MONTH_INDEX,
        quarter_index=QUARTER_INDEX,
        validation_rule_index=validation_rules_from_structured(structured_resources),
        frontend_projection_policy=projection_policy_from_structured(structured_resources),
        structured_resources=structured_resources,
    )


def compact_rule_bundle(script_index, month_id, directive_text=None, limit=48):
    selected = []
    selected_ids = set()
    directive_text = directive_text or ""
    month_words = [month_id, "每一轮", "月报", "批示", "现实可行性", "显隐", "硬状态", "财政", "共和国"]
    if directive_text:
        month_words.extend(["批示", "执行", "复查"])

    def add_rule(rule):
        rule_id = rule.get("rule_id")
        if rule_id and rule_id not in selected_ids:
            selected.append(rule)
            selected_ids.add(rule_id)

    for rule in script_index.rule_catalog:
        if rule.get("rule_source_role") == "amendment_primary":
            add_rule(rule)

    for rule in script_index.rule_catalog:
        text = rule["text"]
        if rule["priority"] == "P0" or any(word in text for word in month_words):
            add_rule(rule)
        if len(selected) >= limit:
            break
    activation_by_rule_id = {
        row.get("rule_id"): row
        for row in (script_index.structured_resources.get("rule_activation_matrix") or [])
        if row.get("rule_id")
    }
    manifest = script_index.structured_resources.get("manifest") or {}
    amendment_priority_rule_ids = [
        rule.get("rule_id")
        for rule in script_index.rule_catalog
        if rule.get("rule_source_role") == "amendment_primary" and rule.get("rule_id")
    ]
    selected_rule_ids = {rule.get("rule_id") for rule in selected if rule.get("rule_id")}
    activation_bindings = [
        activation_by_rule_id[rule_id]
        for rule_id in selected_rule_ids
        if rule_id in activation_by_rule_id
    ]
    bundle = {
        "rule_bundle_id": "%s-%s-%04d" % (script_index.script_version, month_id, len(selected)),
        "script_hash": script_index.script_hash,
        "month_id": month_id,
        "required_rules": selected,
        "activation_bindings": activation_bindings,
        "formula_registry": script_index.formula_registry[:24],
        "formula_activation_matrix": script_index.structured_resources.get("formula_activation_matrix") or [],
        "parameter_registry": script_index.structured_resources.get("parameter_registry") or {},
        "parameter_activation_matrix": script_index.structured_resources.get("parameter_activation_matrix") or [],
        "threshold_registry": script_index.structured_resources.get("threshold_registry") or [],
        "structured_resource_counts": {
            "paragraph_count": len(script_index.paragraphs),
            "rule_count": len(script_index.rule_catalog),
            "enabled_rule_count": int(manifest.get("enabled_rule_count") or 0),
            "activation_rule_count": len(script_index.structured_resources.get("rule_activation_matrix") or []),
            "formula_count": len(script_index.formula_registry),
            "enabled_formula_count": int(manifest.get("enabled_formula_count") or 0),
            "formula_activation_count": len(script_index.structured_resources.get("formula_activation_matrix") or []),
            "parameter_activation_count": len(script_index.structured_resources.get("parameter_activation_matrix") or []),
            "threshold_count": len(script_index.structured_resources.get("threshold_registry") or []),
            "enabled_threshold_count": int(manifest.get("enabled_threshold_count") or 0),
            "month_index_count": len(script_index.monthly_calendar_index),
            "quarter_index_count": len(script_index.quarter_index),
            "regression_sample_count": int(manifest.get("regression_sample_count") or 0),
            "cadre_source_count": int(manifest.get("cadre_source_count") or 0),
            "cadre_person_row_count": int(manifest.get("cadre_person_row_count") or 0),
            "cadre_institution_row_count": int(manifest.get("cadre_institution_row_count") or 0),
            "mechanism_source_count": int(manifest.get("mechanism_source_count") or 0),
            "mechanism_topic_row_count": int(manifest.get("mechanism_topic_row_count") or 0),
            "mechanism_linkage_count": int(manifest.get("mechanism_linkage_count") or 0),
            "economic_stat_source_count": int(manifest.get("economic_stat_source_count") or 0),
            "economic_stat_page_count": int(manifest.get("economic_stat_page_count") or 0),
            "economic_baseline_row_count": int(manifest.get("economic_baseline_row_count") or 0),
            "economic_stat_linkage_count": int(manifest.get("economic_stat_linkage_count") or 0),
        },
        "amendment_priority_rule_ids": amendment_priority_rule_ids,
        "conflict_resolution_policy": "amendments_override_legacy_conflicts",
        "visibility_policy": script_index.visibility_policy,
    }
    return bundle


def dumps_json(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True)
