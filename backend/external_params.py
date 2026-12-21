import hashlib
import json
from copy import deepcopy
from pathlib import Path

try:
    from .config import feature_flag_enabled, structured_manifest_script_hash
except ImportError:
    from config import feature_flag_enabled, structured_manifest_script_hash


class ExternalParamError(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def canonical_json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def stable_pack_hash(pack):
    return hashlib.sha256(canonical_json(pack).encode("utf-8")).hexdigest()


def load_external_param_pack(path):
    pack_path = Path(path)
    if not pack_path.exists():
        raise ExternalParamError("EXTERNAL-PARAM-PACK-MISSING", "external parameter pack does not exist: %s" % pack_path)
    try:
        payload = json.loads(pack_path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise ExternalParamError("EXTERNAL-PARAM-PACK-JSON-INVALID", "external parameter pack is not valid JSON: %s" % exc)
    if not isinstance(payload, dict):
        raise ExternalParamError("EXTERNAL-PARAM-PACK-NOT-DICT", "external parameter pack must be a JSON object")
    payload.setdefault("pack_version", "unversioned")
    payload = deepcopy(payload)
    payload.setdefault("attestation", {})
    payload["attestation"].setdefault("script_hash", structured_manifest_script_hash())
    payload["pack_hash"] = stable_pack_hash({key: value for key, value in payload.items() if key != "pack_hash"})
    return payload


def audit_external_param_pack(pack):
    failures = []
    if not isinstance(pack, dict):
        return {
            "check_id": "audit_external_param_pack",
            "passed": False,
            "failures": ["pack is not a dict"],
        }
    if not pack.get("pack_version"):
        failures.append("pack_version missing")
    if not isinstance(pack.get("parameters"), dict):
        failures.append("parameters must be a dict")
    attestation = pack.get("attestation")
    if not isinstance(attestation, dict):
        failures.append("attestation must be a dict")
    if pack.get("pack_hash"):
        expected = stable_pack_hash({key: value for key, value in pack.items() if key != "pack_hash"})
        if pack.get("pack_hash") != expected:
            failures.append("pack_hash mismatch")
    return {
        "check_id": "audit_external_param_pack",
        "passed": not failures,
        "failures": failures,
        "pack_version": pack.get("pack_version"),
        "pack_hash": pack.get("pack_hash"),
    }


def param_gap_request(key, month_id=None, reason="missing frozen external parameter"):
    return {
        "type": "ParamGapRequest",
        "key": str(key or ""),
        "month_id": month_id,
        "reason": reason,
        "allowed_resolution": ["provide_external_param_pack", "provide_mechanism_hypothesis"],
        "policy": "do_not_impute_or_backfill_numbers",
    }


def attach_param_gap(candidate, key, month_id=None, reason="missing frozen external parameter"):
    if not isinstance(candidate, dict):
        return candidate
    gap = param_gap_request(key, month_id=month_id or candidate.get("month_id"), reason=reason)
    hidden = candidate.setdefault("hidden_backend", {})
    hidden.setdefault("param_gap", []).append(gap)
    hidden.setdefault("advisory_notes", []).append(
        {
            "code": "PARAM-GAP",
            "severity": "advisory",
            "message": "冻结外部参数缺失；不自动补数。",
        }
    )
    return candidate


def external_param_consumption_record(session_id, month_id, pack, requested_keys=None):
    keys = sorted([str(key) for key in (requested_keys or [])])
    pack_hash = str((pack or {}).get("pack_hash") or stable_pack_hash(pack or {}))
    basis = {
        "session_id": session_id,
        "month_id": month_id,
        "pack_hash": pack_hash,
        "requested_keys": keys,
    }
    invocation_id = "EXT-PARAM-%s" % hashlib.sha256(canonical_json(basis).encode("utf-8")).hexdigest()[:16]
    return {
        "invocation_id": invocation_id,
        "session_id": session_id,
        "month_id": month_id,
        "source": str((pack or {}).get("source") or "EXT-SRC-FROZEN-PACK"),
        "pack_version": (pack or {}).get("pack_version"),
        "pack_hash": pack_hash,
        "requested_keys": keys,
        "attestation": deepcopy((pack or {}).get("attestation") or {}),
        "policy": "frozen_pack_only_no_runtime_web",
    }


def attach_external_param_consumption(candidate, pack, requested_keys=None, session_id=None, month_id=None):
    if not feature_flag_enabled("EXTERNAL_PARAM_INGEST_ENABLED"):
        return candidate
    if not isinstance(candidate, dict):
        return candidate
    audit = audit_external_param_pack(pack)
    hidden = candidate.setdefault("hidden_backend", {})
    if not audit["passed"]:
        hidden.setdefault("param_gap", []).append(
            param_gap_request("external_param_pack", month_id=month_id or candidate.get("month_id"), reason="; ".join(audit["failures"]))
        )
        hidden.setdefault("advisory_notes", []).append(
            {
                "code": "EXTERNAL-PARAM-PACK-INVALID",
                "severity": "advisory",
                "message": "冻结外部参数包无效；不消费、不补数。",
            }
        )
        return candidate
    record = external_param_consumption_record(
        session_id or candidate.get("session_id") or "unknown-session",
        month_id or candidate.get("month_id") or "M00",
        pack,
        requested_keys=requested_keys,
    )
    hidden.setdefault("external_param_consumption_ledger", []).append(record)
    return candidate
