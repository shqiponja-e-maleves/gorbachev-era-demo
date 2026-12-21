import json
import shutil
from datetime import datetime

try:
    from .config import LOCAL_STATE_ROOT, PACKAGE_LOCAL_STATE_ROOT, ensure_local_dirs
except ImportError:
    from config import LOCAL_STATE_ROOT, PACKAGE_LOCAL_STATE_ROOT, ensure_local_dirs


TRANSIENT_DIRS = ("quarantine", "snapshots", "pycache")
TRANSIENT_FILES = ("server_port.json", "runtime_test_port.json")
AUDIT_FILE = "cleanup_audit.jsonl"
MAX_AUDIT_BYTES = 262144
MAX_AUDIT_LINES = 400
LOCAL_TRASH_RETENTION_COUNT = 24
LOCAL_TRASH_MAX_BYTES = 256 * 1024 * 1024
LOCAL_TRASH_PRUNE_BATCH_LIMIT = 12


def utc_stamp():
    return datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")


def cleanup_transient_state(reason, include_empty=False):
    ensure_local_dirs()
    run_id = "CLEAN-%s" % utc_stamp()
    deleted = []
    skipped = []

    for source in transient_directory_sources():
        name = source.name
        if not source.exists():
            skipped.append({"path": name, "reason": "missing"})
            continue
        if source.is_dir() and not include_empty and not any(source.iterdir()):
            skipped.append({"path": name, "reason": "empty"})
            continue
        result = delete_path(source)
        deleted.append(result) if result["deleted"] else skipped.append(result)

    for name in TRANSIENT_FILES:
        source = LOCAL_STATE_ROOT / name
        if not source.exists():
            skipped.append({"path": name, "reason": "missing"})
            continue
        result = delete_path(source)
        deleted.append(result) if result["deleted"] else skipped.append(result)

    ensure_local_dirs()
    local_trash_prune = prune_local_trash(reason)
    legacy_package_state = purge_legacy_package_state(reason)
    audit = {
        "cleanup_id": run_id,
        "reason": reason,
        "delete_mode": "direct_delete",
        "deleted": deleted,
        "skipped": skipped,
        "local_trash_prune": local_trash_prune,
        "legacy_package_state": legacy_package_state,
        "created_at": datetime.utcnow().isoformat(timespec="seconds") + "Z",
    }
    append_cleanup_audit(audit)
    return audit


def transient_directory_sources():
    seen = set()
    for name in TRANSIENT_DIRS:
        seen.add(name)
        yield LOCAL_STATE_ROOT / name
    for source in sorted(LOCAL_STATE_ROOT.glob("pycache*")):
        if source.name in seen or not source.is_dir():
            continue
        seen.add(source.name)
        yield source


def archive_game_payload(reason, session_id, payload, record_count=None):
    ensure_local_dirs()
    run_id = "ARCHIVE-%s" % utc_stamp()
    created_at = datetime.utcnow().isoformat(timespec="seconds") + "Z"
    if record_count is None:
        record_count = count_payload_records(payload)
    local_trash_prune = prune_local_trash(reason)
    audit = {
        "cleanup_id": run_id,
        "reason": "%s-archive" % reason,
        "delete_mode": "direct_delete",
        "deleted": [{"path": "session-payload", "deleted": True, "archive_suppressed": True, "record_count": record_count}],
        "skipped": [],
        "local_trash_prune": local_trash_prune,
        "created_at": created_at,
    }
    append_cleanup_audit(audit)
    return {
        "archive_id": run_id,
        "path": "",
        "direct_deleted": True,
        "record_count": record_count,
        "local_trash_prune": local_trash_prune,
    }


def count_payload_records(payload):
    total = 0
    for value in (payload or {}).values():
        if isinstance(value, list):
            total += len(value)
        elif isinstance(value, dict):
            total += 1
    return total


def prune_local_trash(reason=None, max_entries=LOCAL_TRASH_RETENTION_COUNT, max_bytes=LOCAL_TRASH_MAX_BYTES, batch_limit=LOCAL_TRASH_PRUNE_BATCH_LIMIT):
    local_trash = LOCAL_STATE_ROOT / "local_trash"
    result = {
        "reason": reason or "",
        "retention_count": max_entries,
        "max_bytes": max_bytes,
        "delete_mode": "direct_delete",
        "deleted": [],
        "skipped": [],
        "total_entries_before": 0,
        "total_bytes_before": 0,
    }
    if not local_trash.exists():
        return result
    entries = local_trash_entries(local_trash)
    total_bytes = sum(item["size"] for item in entries)
    result["total_entries_before"] = len(entries)
    result["total_bytes_before"] = total_bytes
    if len(entries) <= max_entries and total_bytes <= max_bytes:
        return result

    entries_to_delete = []
    remaining_count = len(entries)
    remaining_bytes = total_bytes
    for item in entries:
        if len(entries_to_delete) >= batch_limit:
            break
        if remaining_count <= max_entries and remaining_bytes <= max_bytes:
            break
        entries_to_delete.append(item)
        remaining_count -= 1
        remaining_bytes -= item["size"]

    for item in entries_to_delete:
        source = item["path"]
        delete_result = delete_path(source)
        if delete_result["deleted"]:
            delete_result["size"] = item["size"]
            result["deleted"].append(delete_result)
        else:
            result["skipped"].append({"path": source.name, "deleted": False, "reason": delete_result.get("reason"), "size": item["size"]})
    return result


def local_trash_entries(local_trash):
    entries = []
    for source in sorted(local_trash.iterdir(), key=lambda path: safe_mtime(path)):
        if not source.is_dir() and not source.is_file():
            continue
        entries.append({"path": source, "mtime": safe_mtime(source), "size": path_size(source)})
    return entries


def safe_mtime(path):
    try:
        return path.stat().st_mtime
    except Exception:
        return 0


def path_size(path):
    if path.is_file():
        try:
            return path.stat().st_size
        except Exception:
            return 0
    total = 0
    try:
        for child in path.rglob("*"):
            if child.is_file():
                try:
                    total += child.stat().st_size
                except Exception:
                    continue
    except Exception:
        return 0
    return total


def purge_legacy_package_state(reason=None):
    if PACKAGE_LOCAL_STATE_ROOT == LOCAL_STATE_ROOT:
        return {"reason": reason or "", "deleted": False, "skipped_reason": "portable_state"}
    if not PACKAGE_LOCAL_STATE_ROOT.exists():
        return {"reason": reason or "", "deleted": False, "skipped_reason": "missing"}
    return delete_path(PACKAGE_LOCAL_STATE_ROOT)


def delete_path(source):
    try:
        size = path_size(source)
        if source.is_dir():
            shutil.rmtree(source)
        else:
            source.unlink()
        return {"path": source.name, "deleted": True, "size": size}
    except Exception as exc:
        return {"path": source.name, "deleted": False, "reason": exc.__class__.__name__}


def append_cleanup_audit(audit):
    targets = [LOCAL_STATE_ROOT / AUDIT_FILE]
    for target in targets:
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            rotate_cleanup_audit(target)
            with target.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(audit, ensure_ascii=False) + "\n")
            return
        except Exception:
            continue


def rotate_cleanup_audit(target):
    if not target.exists() or target.stat().st_size <= MAX_AUDIT_BYTES:
        return
    lines = target.read_text(encoding="utf-8", errors="ignore").splitlines()
    retained = lines[-MAX_AUDIT_LINES:]
    rotated = target.with_name("cleanup_audit.previous.jsonl")
    try:
        if rotated.exists():
            rotated.unlink()
        target.rename(rotated)
        target.write_text("\n".join(retained) + ("\n" if retained else ""), encoding="utf-8")
    except Exception:
        # Cleanup auditing must never block game reset or shutdown.
        return
