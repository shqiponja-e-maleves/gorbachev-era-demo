import hashlib
import json
from copy import deepcopy
from pathlib import Path

try:
    from .config import SCRIPTS_ROOT
except ImportError:
    from config import SCRIPTS_ROOT


STRUCTURED_ROOT = SCRIPTS_ROOT / "structured"


def load_structured_json(filename, default=None):
    target = STRUCTURED_ROOT / filename
    if not target.exists():
        return deepcopy(default) if default is not None else {}
    return json.loads(target.read_text(encoding="utf-8"))


def stable_hash(value):
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def resource_status(filename, collection_key=None, minimum_count=1):
    data = load_structured_json(filename, {})
    rows = data.get(collection_key) if collection_key else None
    count = len(rows or []) if collection_key else (1 if data else 0)
    return {
        "filename": filename,
        "exists": bool(data),
        "collection_key": collection_key or "",
        "count": count,
        "minimum_count": minimum_count,
        "hash": stable_hash(data) if data else "",
        "ok": bool(data) and count >= minimum_count,
    }


def row_index(rows, key):
    return {row.get(key): row for row in rows or [] if row.get(key)}
