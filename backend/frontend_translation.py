"""Display-only Russian presentation translation gateway.

This module translates public frontstage strings only. It must never create or
modify simulation state, numeric flows, hard state, committed state, or ledgers.
"""

from __future__ import annotations

import hashlib
import json
import re
import threading
import time
import urllib.error
import urllib.request

try:
    from .config import LOCAL_STATE_ROOT, ensure_local_dirs
    from .llm_gateway import extract_first_json_object
    from .model_router import MODEL_CHANNEL_MAIN, MODEL_CHANNEL_MEETING
    from .secrets import load_secret_config, provider_profile, redact_secret
except ImportError:
    from config import LOCAL_STATE_ROOT, ensure_local_dirs
    from llm_gateway import extract_first_json_object
    from model_router import MODEL_CHANNEL_MAIN, MODEL_CHANNEL_MEETING
    from secrets import load_secret_config, provider_profile, redact_secret


TRANSLATION_PROMPT_VERSION = "frontend_ru_presentation_v1"
TERMINOLOGY_VERSION = "frontend_ru_terms_v1"
SUPPORTED_TARGET_LANGUAGES = {"ru", "ru-ru"}
SUPPORTED_CHANNELS = {MODEL_CHANNEL_MAIN, MODEL_CHANNEL_MEETING}
MAX_TRANSLATION_ROWS = 180
MAX_ROW_CHARS = 4200
MAX_BATCH_CHARS = 72000
TRANSLATION_CACHE_PATH = LOCAL_STATE_ROOT / "frontend_translation_cache.json"
_CACHE_LOCK = threading.Lock()
_CACHE = None

_CJK_RE = re.compile(r"[\u3400-\u9fff]")
_BACKEND_TERM_RE = re.compile(
    r"(?:numeric_flows|hard_state|committed_state|state_delta|backend|frontend|debug|"
    r"MonthlyCandidateJSON|validation_result|old_value|new_value|exact_delta)",
    re.IGNORECASE,
)
_ENGLISH_WORD_RE = re.compile(r"\b[A-Za-z][A-Za-z-]{2,}\b")


def frontend_translation_entrypoint(body):
    body = body if isinstance(body, dict) else {}
    target_language = str(body.get("target_language") or "").strip().lower()
    if target_language not in SUPPORTED_TARGET_LANGUAGES:
        return {
            "ok": True,
            "target_language": target_language or "zh",
            "model_call_count": 0,
            "translations": {},
            "fallback_required": False,
            "bypass_reason": "non_russian_language",
        }
    rows = _normalize_rows(body.get("rows"))
    if not rows:
        return {
            "ok": True,
            "target_language": "ru",
            "model_call_count": 0,
            "translations": {},
            "fallback_required": False,
            "bypass_reason": "empty_translation_batch",
        }
    channel = _normalize_channel(body.get("channel"))
    terminology_digest = body.get("terminology_digest") if isinstance(body.get("terminology_digest"), dict) else {}
    config = load_secret_config(channel)
    model_identity = _model_identity(config)
    translations, misses, unique_rows = _cached_translation_split(rows, channel, terminology_digest, model_identity)
    if not misses:
        return {
            "ok": True,
            "target_language": "ru",
            "channel": channel,
            "model_call_count": 0,
            "translations": translations,
            "fallback_required": False,
            "cache_status": "hit",
        }
    api_key = config.get("openai_api_key") or ""
    if not api_key:
        return _soft_fallback_response(
            translations,
            rows,
            channel,
            "russian_presentation_model_unavailable",
            model_call_count=0,
        )
    try:
        model_payload = _call_translation_model(config, misses, body)
        accepted = _accepted_model_translations(model_payload, misses)
        if accepted:
            _store_accepted_translations(accepted, unique_rows, channel, terminology_digest)
            for row in misses:
                for source_id in row.get("source_ids") or [row["id"]]:
                    text = accepted.get(source_id)
                    if text:
                        translations[source_id] = text
        missing_ids = [row["id"] for row in rows if row["id"] not in translations]
        return {
            "ok": True,
            "target_language": "ru",
            "channel": channel,
            "model_call_count": 1,
            "translations": translations,
            "fallback_required": bool(missing_ids),
            "failed_ids": missing_ids[:60],
            "cache_status": "mixed" if missing_ids else "filled",
            "prompt_version": TRANSLATION_PROMPT_VERSION,
        }
    except Exception as exc:
        return _soft_fallback_response(
            translations,
            rows,
            channel,
            "russian_presentation_model_failed",
            model_call_count=1,
            safe_error=_safe_error(exc, api_key),
        )


def _normalize_channel(channel):
    channel = str(channel or MODEL_CHANNEL_MAIN).strip()
    return channel if channel in SUPPORTED_CHANNELS else MODEL_CHANNEL_MAIN


def _normalize_rows(rows):
    normalized = []
    total = 0
    seen_ids = set()
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict):
            continue
        row_id = str(row.get("id") or "").strip()
        text = str(row.get("text") or "")
        if not row_id or row_id in seen_ids or not text.strip():
            continue
        text = text[:MAX_ROW_CHARS]
        if total + len(text) > MAX_BATCH_CHARS:
            break
        normalized.append({
            "id": row_id[:220],
            "text": text,
            "kind": str(row.get("kind") or "public_text")[:80],
        })
        seen_ids.add(row_id)
        total += len(text)
        if len(normalized) >= MAX_TRANSLATION_ROWS:
            break
    return normalized


def _cached_translation_split(rows, channel, terminology_digest, model_identity):
    cache = _load_cache()
    translations = {}
    misses_by_hash = {}
    unique_rows = {}
    for row in rows:
        cache_key = _cache_key(row["text"], channel, terminology_digest, model_identity)
        unique_rows[row["id"]] = {**row, "cache_key": cache_key}
        cached = cache.get(cache_key)
        if isinstance(cached, str) and cached.strip():
            translations[row["id"]] = cached
            continue
        if cache_key not in misses_by_hash:
            misses_by_hash[cache_key] = {**row, "id": "row_%03d" % (len(misses_by_hash) + 1), "source_ids": [row["id"]]}
        else:
            misses_by_hash[cache_key]["source_ids"].append(row["id"])
    return translations, list(misses_by_hash.values()), unique_rows


def _cache_key(text, channel, terminology_digest, model_identity):
    payload = {
        "target_language": "ru",
        "channel": channel,
        "model_identity": model_identity or {},
        "prompt_version": TRANSLATION_PROMPT_VERSION,
        "terminology_version": TERMINOLOGY_VERSION,
        "terminology_digest": terminology_digest or {},
        "source_hash": hashlib.sha256(str(text or "").encode("utf-8")).hexdigest(),
    }
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def _model_identity(config):
    return {
        "provider": str((config or {}).get("provider") or ""),
        "model": str((config or {}).get("primary_model") or (config or {}).get("model") or ""),
        "api_style": str((config or {}).get("api_style") or ""),
    }


def _load_cache():
    global _CACHE
    with _CACHE_LOCK:
        if _CACHE is not None:
            return _CACHE
        ensure_local_dirs()
        try:
            loaded = json.loads(TRANSLATION_CACHE_PATH.read_text(encoding="utf-8"))
            _CACHE = loaded if isinstance(loaded, dict) else {}
        except Exception:
            _CACHE = {}
        return _CACHE


def _save_cache(cache):
    ensure_local_dirs()
    with _CACHE_LOCK:
        trimmed_items = list(cache.items())[-5000:]
        TRANSLATION_CACHE_PATH.write_text(json.dumps(dict(trimmed_items), ensure_ascii=False, indent=2), encoding="utf-8")


def _store_accepted_translations(accepted, unique_rows, channel, terminology_digest):
    cache = _load_cache()
    for source_id, row in unique_rows.items():
        text = accepted.get(source_id)
        if not text:
            continue
        cache[row["cache_key"]] = text
    if accepted:
        _save_cache(cache)


def _translation_request_body(config, rows, body):
    profile = provider_profile(config.get("provider"))
    model = config.get("primary_model") or profile.get("default_model")
    effort = config.get("reasoning_effort") or profile.get("reasoning_effort") or "high"
    max_output_tokens = min(max(int(config.get("max_output_tokens") or 4500), 1200), 6500)
    temperature = min(max(float(config.get("temperature") if config.get("temperature") is not None else 0.15), 0.0), 0.4)
    user_payload = {
        "target_language": "ru",
        "scope": str(body.get("scope") or "frontstage"),
        "prompt_version": TRANSLATION_PROMPT_VERSION,
        "terminology_version": TERMINOLOGY_VERSION,
        "terminology_hint": str(body.get("terminology_hint") or "")[:5000],
        "rows": [{"id": row["id"], "kind": row.get("kind"), "text": row.get("text")} for row in rows],
    }
    instructions = (
        "Return exactly one JSON object: {\"translations\":[{\"id\":\"...\",\"text\":\"...\"}]}. "
        "Translate each public frontstage text into polished Russian for a 1980s CPSU General Secretary office interface. "
        "Use formal Soviet political and administrative language, but keep meeting dialogue oral when the source is dialogue. "
        "Remove machine-translation residue: no Chinese fragments, no raw English phrases, no mixed language unless a proper acronym is unavoidable. "
        "Preserve dates, numbers, document section order, paragraph breaks, official names, and the meaning of political procedure. "
        "Do not add facts, explanations, markdown, comments, backend terms, field names, scores, formulas, or debug wording. "
        "Use standard Russian names for CPSU and Soviet institutions, e.g. ЦК КПСС, Политбюро ЦК КПСС, Секретариат ЦК КПСС. "
        "If a source line is already good Russian, lightly normalize it instead of expanding it."
    )
    if config.get("api_style") == "responses":
        return {
            "model": model,
            "instructions": instructions,
            "input": json.dumps(user_payload, ensure_ascii=False),
            "reasoning": {"effort": effort},
            "text": {"format": {"type": "json_object"}},
            "max_output_tokens": max_output_tokens,
        }
    return {
        "model": model,
        "messages": [
            {"role": "system", "content": instructions},
            {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
        ],
        "response_format": {"type": "json_object"},
        "temperature": temperature,
        "top_p": float(config.get("top_p") if config.get("top_p") is not None else 1.0),
        "max_tokens": max_output_tokens,
    }


def _call_translation_model(config, rows, body):
    profile = provider_profile(config.get("provider"))
    api_key = config.get("openai_api_key") or ""
    request = urllib.request.Request(
        config.get("api_url") or profile["api_url"],
        data=json.dumps(_translation_request_body(config, rows, body), ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer %s" % api_key},
        method="POST",
    )
    timeout_seconds = min(max(int(config.get("timeout_seconds") or 90), 30), 120)
    with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
        response_payload = json.loads(response.read().decode("utf-8"))
    return extract_first_json_object(_extract_text(response_payload))


def _extract_text(response_payload):
    if isinstance(response_payload, dict) and isinstance(response_payload.get("output_text"), str):
        return response_payload.get("output_text") or ""
    if not isinstance(response_payload, dict):
        return str(response_payload or "")
    choices = response_payload.get("choices") or []
    if choices:
        content = ((choices[0] or {}).get("message") or {}).get("content")
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            return "".join(str(row.get("text") or row.get("content") or "") for row in content if isinstance(row, dict))
    parts = []
    for item in response_payload.get("output") or []:
        for content in item.get("content") or []:
            if isinstance(content, dict):
                if content.get("type") == "refusal" or content.get("refusal"):
                    raise RuntimeError("model refused Russian presentation translation")
                parts.append(str(content.get("text") or ""))
    return "".join(parts)


def _accepted_model_translations(payload, rows):
    if not isinstance(payload, dict):
        return {}
    allowed_ids = {row["id"]: row for row in rows}
    accepted = {}
    for item in payload.get("translations") if isinstance(payload.get("translations"), list) else []:
        if not isinstance(item, dict):
            continue
        row_id = str(item.get("id") or "").strip()
        text = str(item.get("text") or "").strip()
        source = allowed_ids.get(row_id)
        if not source:
            continue
        if _valid_translation(source.get("text") or "", text):
            for source_id in source.get("source_ids") or [row_id]:
                accepted[source_id] = text
    return accepted


def _valid_translation(source, text):
    value = str(text or "").strip()
    if not value:
        return False
    if _BACKEND_TERM_RE.search(value):
        return False
    if _CJK_RE.search(value):
        return False
    english_words = [word for word in _ENGLISH_WORD_RE.findall(value) if not word.isupper()]
    if len(english_words) >= 6:
        return False
    if len(value) < 2 and len(str(source or "").strip()) > 4:
        return False
    return True


def _soft_fallback_response(translations, rows, channel, reason, *, model_call_count=0, safe_error=""):
    missing_ids = [row["id"] for row in rows if row["id"] not in translations]
    response = {
        "ok": False,
        "target_language": "ru",
        "channel": channel,
        "model_call_count": model_call_count,
        "translations": translations,
        "fallback_required": True,
        "fallback_reason": reason,
        "failed_ids": missing_ids[:60],
        "prompt_version": TRANSLATION_PROMPT_VERSION,
    }
    if safe_error:
        response["safe_error"] = safe_error[:240]
    return response


def _safe_error(exc, api_key):
    if isinstance(exc, urllib.error.HTTPError):
        try:
            return redact_secret(exc.read().decode("utf-8", errors="replace")[:1200], api_key)
        except Exception:
            return redact_secret(str(exc), api_key)
    return redact_secret(str(exc), api_key)
