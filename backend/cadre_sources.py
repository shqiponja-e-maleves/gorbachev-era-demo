import json
from pathlib import Path


APP_ROOT = Path(__file__).resolve().parents[1]
STRUCTURED_ROOT = APP_ROOT / "scripts" / "structured"
CADRE_SOURCE_INDEX_PATH = STRUCTURED_ROOT / "cadre_source_index.json"
MECHANISM_SOURCE_INDEX_PATH = STRUCTURED_ROOT / "mechanism_source_index.json"


def load_cadre_source_index():
    if not CADRE_SOURCE_INDEX_PATH.exists():
        return {
            "index_id": "CADRE-SOURCE-INDEX-MISSING",
            "source_index_hash": "",
            "source_count": 0,
            "table_count": 0,
            "person_row_count": 0,
            "institution_row_count": 0,
            "sources": [],
            "person_rows": [],
            "institution_rows": [],
            "actor_source_map": {},
            "mechanism_links": [],
        }
    return json.loads(CADRE_SOURCE_INDEX_PATH.read_text(encoding="utf-8"))


def cadre_source_index_hash(index=None):
    source_index = index or load_cadre_source_index()
    return source_index.get("source_index_hash") or ""


def actor_source_refs(actor_type, index=None):
    source_index = index or load_cadre_source_index()
    source_map = source_index.get("actor_source_map") or {}
    refs = source_map.get(actor_type) or source_map.get("default") or []
    return list(refs)


def load_mechanism_source_index():
    if not MECHANISM_SOURCE_INDEX_PATH.exists():
        return {
            "index_id": "MECHANISM-SOURCE-INDEX-MISSING",
            "source_index_hash": "",
            "source_count": 0,
            "paragraph_count": 0,
            "table_count": 0,
            "sources": [],
            "mechanism_links": [],
            "formula_link_index": {},
            "indicator_link_index": {},
        }
    return json.loads(MECHANISM_SOURCE_INDEX_PATH.read_text(encoding="utf-8"))


def mechanism_source_index_hash(index=None):
    source_index = index or load_mechanism_source_index()
    return source_index.get("source_index_hash") or ""


def mechanism_source_refs(source_types=None, index=None):
    source_index = index or load_mechanism_source_index()
    wanted = set(source_types or [])
    refs = []
    for source in source_index.get("sources") or []:
        if wanted and source.get("source_type") not in wanted:
            continue
        refs.append(
            {
                "source_id": source.get("source_id"),
                "source_type": source.get("source_type"),
                "source_name": source.get("source_name"),
            }
        )
    return refs
