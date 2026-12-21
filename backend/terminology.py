# -*- coding: utf-8 -*-
"""Runtime access to digested Russian-Chinese terminology handbooks."""

from __future__ import annotations

import json
import hashlib
import re
from functools import lru_cache
from pathlib import Path


APP_ROOT = Path(__file__).resolve().parents[1]
TERMINOLOGY_PATH = APP_ROOT / "scripts" / "structured" / "terminology" / "ru_zh_terminology.json"
TERMINOLOGY_DIGEST_PATH = APP_ROOT / "scripts" / "structured" / "terminology" / "ru_zh_terminology_digest.json"
TERMINOLOGY_RUNTIME_LINKS_PATH = APP_ROOT / "scripts" / "structured" / "terminology" / "terminology_runtime_links.json"

CANONICAL_ZH_REPLACEMENTS = {
    "格罗米柯": "葛罗米柯",
    "安·安·格罗米柯": "安·安·葛罗米柯",
    "吉尔吉斯斯坦苏维埃社会主义共和国": "吉尔吉斯苏维埃社会主义共和国",
    "摩尔多瓦苏维埃社会主义共和国": "摩尔达维亚苏维埃社会主义共和国",
    "摩尔多瓦": "摩尔达维亚",
    "苏联国家安全委员会": "苏联克格勃",
    "国家安全委员会": "克格勃",
    "苏共中央党的检查机构": "苏共中央监察委员会",
    "苏共中央党纪检查机构": "苏共中央监察委员会",
    "苏共中央党务监察委员会/党内控制委员会": "苏共中央监察委员会",
    "苏共中央党务监察委员会": "苏共中央监察委员会",
    "苏共中央党内控制委员会": "苏共中央监察委员会",
    "哈萨克共和国线负责人": "哈萨克共产党中央第一书记",
    "哈萨克线负责人": "哈萨克共产党中央第一书记",
    "哈萨克共和国线": "哈萨克共产党中央第一书记",
    "俄罗斯联邦政府线负责人之一": "俄罗斯苏维埃联邦社会主义共和国部长会议主席",
    "俄罗斯联邦政府线": "俄罗斯苏维埃联邦社会主义共和国部长会议主席",
    "共和国线仍在可治理范围内，按常规复查。": "共和国党政系统仍在可治理范围内，按常规核查。",
    "部长会议国家计划委员会": "苏联国家计划委员会",
    "国家计划委员会": "苏联国家计划委员会",
    "苏联国家物资供应委员会": "苏联国家物资技术供应委员会",
}

CANONICAL_ZH_REGEX_REPLACEMENTS = [
    (re.compile(r"(?<!苏联)部长会议国家计划委员会"), "苏联国家计划委员会"),
    (re.compile(r"(?<!苏联)国家计划委员会"), "苏联国家计划委员会"),
    (re.compile(r"(?<!苏联)国家物资技术供应委员会"), "苏联国家物资技术供应委员会"),
    (re.compile(r"(?<!苏联)国家银行"), "苏联国家银行"),
    (re.compile(r"(?<!苏联)财政部"), "苏联财政部"),
    (re.compile(r"(?<!苏联)外交部"), "苏联外交部"),
    (re.compile(r"(?<!苏联)国防部"), "苏联国防部"),
    (re.compile(r"(?<!苏联)内务部"), "苏联内务部"),
    (re.compile(r"(?<!苏共中央)组织部"), "苏共中央组织部"),
    (re.compile(r"(?<!苏共中央)宣传部"), "苏共中央宣传部"),
    (re.compile(r"(?<!苏共中央)国际部"), "苏共中央国际部"),
]
CANONICAL_ZH_REPLACEMENT_ITEMS = tuple(
    sorted(CANONICAL_ZH_REPLACEMENTS.items(), key=lambda item: len(item[0]), reverse=True)
)

REPEATED_ZH_PREFIX_PATTERNS = [
    (re.compile(r"(?:苏联){2,}"), "苏联", "苏联"),
    (re.compile(r"(?:苏共中央){2,}"), "苏共中央", "苏共中央"),
    (re.compile(r"(?:全苏){2,}"), "全苏", "全苏"),
    (re.compile(r"苏联苏共中央"), "苏共中央", "苏联苏共中央"),
]

DEFAULT_RUNTIME_LINKS = {
    "link_id": "RU-ZH-TERMINOLOGY-STANDARDIZATION-RUNTIME-V1",
    "status": "active",
    "source": "scripts/structured/terminology/ru_zh_terminology.json",
    "runtime_uses": [
        "external_fact_check_translation_standardization",
        "monthly_candidate_entity_name_normalization",
        "frontend_russian_language_switch",
        "backend_hidden_material_translation_audit",
        "military_and_republic_place_name_disambiguation",
    ],
    "model_targets": [
        "hidden_backend.external_fact_checks",
        "hidden_backend.standard_terminology_database",
        "documents[].body",
        "events[].description",
        "state_delta.republic_ledger",
        "state_delta.military",
        "personnel_registry",
        "international_context",
    ],
    "mechanism_boundary": {
        "can_standardize_entity_names": True,
        "can_correct_auto_translation_terms": True,
        "can_modify_rules": False,
        "can_modify_formulas": False,
        "can_modify_settlement": False,
        "settlement_basis": "locked_docx_full_text",
    },
}


@lru_cache(maxsize=1)
def load_ru_zh_terminology() -> dict:
    if not TERMINOLOGY_PATH.exists():
        return {
            "metadata": {},
            "sources": [],
            "ru_zh_entries": [],
            "ru_latin_entries": [],
            "frontend_glossary": {},
        }
    try:
        data = json.loads(TERMINOLOGY_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {
            "metadata": {},
            "sources": [],
            "ru_zh_entries": [],
            "ru_latin_entries": [],
            "frontend_glossary": {},
        }
    except Exception:
        return {
            "metadata": {},
            "sources": [],
            "ru_zh_entries": [],
            "ru_latin_entries": [],
            "frontend_glossary": {},
        }


@lru_cache(maxsize=1)
def load_ru_zh_terminology_digest() -> dict:
    if TERMINOLOGY_DIGEST_PATH.exists():
        try:
            data = json.loads(TERMINOLOGY_DIGEST_PATH.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception:
            pass
    data = load_ru_zh_terminology()
    return {
        "metadata": data.get("metadata") or {},
        "sources": data.get("sources") or [],
        "critical_terms": {},
    }


@lru_cache(maxsize=1)
def load_terminology_runtime_links() -> dict:
    if not TERMINOLOGY_RUNTIME_LINKS_PATH.exists():
        return DEFAULT_RUNTIME_LINKS
    try:
        data = json.loads(TERMINOLOGY_RUNTIME_LINKS_PATH.read_text(encoding="utf-8"))
    except Exception:
        return DEFAULT_RUNTIME_LINKS
    return data if isinstance(data, dict) else DEFAULT_RUNTIME_LINKS


def terminology_database_digest() -> str:
    data = load_ru_zh_terminology_digest()
    metadata = data.get("metadata") or {}
    payload = {
        "generated_at": metadata.get("generated_at"),
        "source_count": metadata.get("source_count"),
        "total_pages": metadata.get("total_pages"),
        "ru_zh_entries": metadata.get("ru_zh_entries"),
        "ru_latin_entries": metadata.get("ru_latin_entries"),
        "frontend_glossary_terms": metadata.get("frontend_glossary_terms"),
    }
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:16]


def standard_terminology_database_context(limit: int = 40) -> dict:
    data = load_ru_zh_terminology_digest()
    metadata = data.get("metadata") or {}
    sources = []
    for source in data.get("sources") or []:
        sources.append(
            {
                "source_id": source.get("source_id"),
                "title": source.get("title"),
                "category": source.get("category"),
                "pages": source.get("pages"),
                "text_chars": source.get("text_chars"),
                "ru_zh_entry_candidates": source.get("ru_zh_entry_candidates"),
                "ru_latin_entry_candidates": source.get("ru_latin_entry_candidates"),
                "full_text_file": source.get("full_text_file"),
                "pages_file": source.get("pages_file"),
            }
        )
    glossary = data.get("critical_terms") or {}
    sample = {}
    critical = [
        "苏共中央",
        "苏联部长会议",
        "苏联最高苏维埃",
        "苏联克格勃主席团",
        "苏联国家计划委员会",
        "苏联国家物资技术供应委员会",
        "总参谋部",
        "阿富汗",
        "格鲁吉亚",
        "摩尔达维亚",
    ]
    for key in critical:
        if key in glossary:
            sample[key] = glossary[key]
    for key, value in sorted(glossary.items(), key=lambda item: (-len(item[0]), item[0])):
        if len(sample) >= limit:
            break
        sample.setdefault(key, value)
    return {
        "database_id": "RU-ZH-STANDARD-TERMINOLOGY-HANDBOOKS-V1",
        "digest": terminology_database_digest(),
        "metadata": metadata,
        "sources": sources,
        "runtime_links": load_terminology_runtime_links(),
        "canonical_zh_replacements": CANONICAL_ZH_REPLACEMENTS,
        "sample_zh_to_ru": sample,
        "source_boundary": {
            "allowed_use": "standardize names, places, institutions, ranks, weapon and military terms in external fact checks and generated backend materials",
            "not_allowed": "do not alter rules, formulas, settlement thresholds, or index deltas",
        },
    }


def lookup_standard_terms(query: str, limit: int = 20) -> list[dict]:
    needle = str(query or "").strip().lower()
    if not needle:
        return []
    data = load_ru_zh_terminology()
    results = []
    for entry in data.get("ru_zh_entries") or []:
        zh = str(entry.get("zh") or "")
        ru = str(entry.get("ru") or "")
        haystack = f"{zh} {ru}".lower()
        if needle in haystack:
            results.append(
                {
                    "zh": zh,
                    "ru": ru,
                    "category": entry.get("category"),
                    "source_id": entry.get("source_id"),
                    "page": entry.get("page"),
                    "confidence": entry.get("confidence"),
                }
            )
            if len(results) >= limit:
                return results
    for entry in data.get("ru_latin_entries") or []:
        ru = str(entry.get("ru") or "")
        latin = str(entry.get("latin") or "")
        haystack = f"{ru} {latin}".lower()
        if needle in haystack:
            results.append(
                {
                    "ru": ru,
                    "latin": latin,
                    "category": entry.get("category"),
                    "source_id": entry.get("source_id"),
                    "page": entry.get("page"),
                    "confidence": entry.get("confidence"),
                }
            )
            if len(results) >= limit:
                return results
    return results


def terminology_hint_for_frontend(language: str | None = None) -> str:
    if language != "ru":
        return ""
    data = load_ru_zh_terminology()
    metadata = data.get("metadata") or {}
    source_count = metadata.get("source_count") or len(data.get("sources") or [])
    total_pages = metadata.get("total_pages") or 0
    ru_zh_entries = metadata.get("ru_zh_entries") or len(data.get("ru_zh_entries") or [])
    ru_latin_entries = metadata.get("ru_latin_entries") or len(data.get("ru_latin_entries") or [])
    prompt_hint = metadata.get("prompt_hint") or "俄语界面输出应优先采用应用包内已消化的俄汉译名手册术语库。"
    return (
        f"{prompt_hint} 当前术语库统计：来源 {source_count} 种，全文页数 {total_pages} 页，"
        f"俄汉条目 {ru_zh_entries} 条，俄文转写条目 {ru_latin_entries} 条。"
    )


def terminology_context_for_frontend(language: str | None = None, limit: int = 80) -> dict:
    if language != "ru":
        return {}
    data = load_ru_zh_terminology()
    metadata = data.get("metadata") or {}
    glossary = data.get("frontend_glossary") or {}
    source_summary = [
        {
            "source_id": source.get("source_id"),
            "title": source.get("title"),
            "pages": source.get("pages"),
            "text_chars": source.get("text_chars"),
            "ru_zh_entry_candidates": source.get("ru_zh_entry_candidates"),
            "ru_latin_entry_candidates": source.get("ru_latin_entry_candidates"),
        }
        for source in (data.get("sources") or [])
    ]
    critical_keys = [
        "苏共中央",
        "苏联部长会议",
        "苏联最高苏维埃",
        "克格勃",
        "苏联克格勃主席团",
        "苏联国家计划委员会",
        "苏联国家银行",
        "格鲁吉亚",
        "阿富汗",
        "总参谋部",
    ]
    selected = {key: glossary[key] for key in critical_keys if key in glossary}
    for key, value in sorted(glossary.items(), key=lambda item: (-len(item[0]), item[0])):
        if len(selected) >= limit:
            break
        selected.setdefault(key, value)
    return {
        "terminology_metadata": metadata,
        "terminology_sources": source_summary,
        "frontend_glossary_sample": selected,
    }


def terminology_context_for_model(limit: int = 60) -> dict:
    context = standard_terminology_database_context(limit=limit)
    metadata = context.get("metadata") or {}
    return {
        "database_id": context.get("database_id"),
        "digest": context.get("digest"),
        "source_count": metadata.get("source_count") or len(context.get("sources") or []),
        "total_pages": metadata.get("total_pages"),
        "ru_zh_entries": metadata.get("ru_zh_entries"),
        "ru_latin_entries": metadata.get("ru_latin_entries"),
        "runtime_uses": (context.get("runtime_links") or {}).get("runtime_uses") or [],
        "model_targets": (context.get("runtime_links") or {}).get("model_targets") or [],
        "mechanism_boundary": (context.get("runtime_links") or {}).get("mechanism_boundary") or {},
        "canonical_zh_replacements": context.get("canonical_zh_replacements") or {},
        "sample_zh_to_ru": context.get("sample_zh_to_ru") or {},
    }


def normalize_repeated_zh_institution_prefixes(text: str) -> tuple[str, list[dict]]:
    result = str(text or "")
    hits = []
    for pattern, replacement, label in REPEATED_ZH_PREFIX_PATTERNS:
        result, count = pattern.subn(replacement, result)
        if count:
            hits.append({"source": label, "target": replacement, "count": count})
    return result, hits


@lru_cache(maxsize=8192)
def standardize_chinese_terms(text: str) -> tuple[str, tuple[dict, ...]]:
    result = str(text or "")
    hits = []
    for source, target in CANONICAL_ZH_REPLACEMENT_ITEMS:
        if source in {"国家计划委员会"}:
            continue
        count = result.count(source)
        if count:
            result = result.replace(source, target)
            hits.append({"source": source, "target": target, "count": count})
    for pattern, target in CANONICAL_ZH_REGEX_REPLACEMENTS:
        result, count = pattern.subn(target, result)
        if count:
            hits.append({"source": pattern.pattern, "target": target, "count": count})
    result, prefix_hits = normalize_repeated_zh_institution_prefixes(result)
    hits.extend(prefix_hits)
    return result, tuple(hits)


def standardize_candidate_terminology(candidate: dict | None) -> dict:
    if not isinstance(candidate, dict):
        return candidate or {}
    correction_rows = []

    def visit(value, path):
        if isinstance(value, str):
            new_value, hits = standardize_chinese_terms(value)
            if hits:
                correction_rows.append({"path": ".".join(path), "hits": hits[:8]})
            return new_value
        if isinstance(value, list):
            return [visit(item, path + [str(index)]) for index, item in enumerate(value)]
        if isinstance(value, dict):
            return {key: visit(item, path + [str(key)]) for key, item in value.items()}
        return value

    standardized = visit(candidate, [])
    hidden = standardized.setdefault("hidden_backend", {})
    hidden["standard_terminology_database"] = standard_terminology_database_context(limit=80)
    hidden["standard_terminology_corrections"] = {
        "version": "standard-terminology-corrections-v1",
        "correction_count": sum(sum(int(hit.get("count") or 0) for hit in row.get("hits") or []) for row in correction_rows),
        "corrected_paths": correction_rows[:80],
        "policy": "Chinese aliases and automatic translation variants are normalized against the digested handbook terminology database; numeric settlement is unchanged.",
    }
    checks = hidden.setdefault("external_fact_checks", [])
    if isinstance(checks, list):
        exists = any(row.get("target") == "translation_standardization" for row in checks if isinstance(row, dict))
        if not exists:
            checks.append(
                {
                    "check_id": "EXT-TERMINOLOGY-STANDARDIZATION",
                    "phase": "during_simulation",
                    "target": "translation_standardization",
                    "scope": "translation_standardization",
                    "used_for": "terminology_standardization",
                    "authority": "local_digest_of_authoritative_ru_zh_handbooks",
                    "source_database": "RU-ZH-STANDARD-TERMINOLOGY-HANDBOOKS-V1",
                    "source_digest": terminology_database_digest(),
                    "source_snapshot_type": "local_standard_terminology_digest",
                    "rules_basis": "locked_docx_full_text",
                    "mechanics_basis": "locked_docx_full_text",
                    "index_effect_basis": "locked_docx_full_text",
                    "formula_basis": "locked_docx_full_text",
                    "settlement_basis": "locked_docx_full_text",
                    "can_modify_rules": False,
                    "can_modify_formulas": False,
                    "can_modify_settlement": False,
                    "visibility_level": "backend",
                }
            )
    return standardized


def apply_terminology_glossary(text: str, target_language: str | None = None) -> str:
    if target_language != "ru":
        return str(text or "")
    data = load_ru_zh_terminology()
    glossary = data.get("frontend_glossary") or {}
    result = str(text or "")
    for source, target in sorted(glossary.items(), key=lambda item: len(item[0]), reverse=True):
        result = result.replace(source, target)
    return result
