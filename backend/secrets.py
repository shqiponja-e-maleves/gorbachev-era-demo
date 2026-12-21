import hashlib
import json
import os
import re
import sys
from datetime import datetime
import urllib.error
import urllib.request

try:
    from .config import SECRETS_PATH, ensure_local_dirs
except ImportError:
    from config import SECRETS_PATH, ensure_local_dirs


SUPPORTED_MODEL_PROFILES = {
    "openai": {
        "provider": "openai",
        "label": "ChatGPT 5.5 Thinking",
        "default_model": "gpt-5.5-thinking-high",
        "api_url": "https://api.openai.com/v1/responses",
        "api_style": "responses",
        "reasoning_effort": "high",
    },
    "qwen_3_5_plus": {
        "provider": "qwen_3_5_plus",
        "label": "Qwen-3.5-plus",
        "default_model": "qwen3.5-plus",
        "api_url": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1/chat/completions",
        "api_style": "chat_completions",
        "reasoning_effort": "high",
    },
    "deepseek_v4_pro": {
        "provider": "deepseek_v4_pro",
        "label": "Deepseek V4 Pro",
        "default_model": "deepseek-v4-pro",
        "api_url": "https://api.deepseek.com/chat/completions",
        "api_style": "chat_completions",
        "reasoning_effort": "high",
    },
    "qwen_3_6_plus": {
        "provider": "qwen_3_6_plus",
        "label": "Qwen 3.6 Plus",
        "default_model": "qwen3.6-plus",
        "api_url": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1/chat/completions",
        "api_style": "chat_completions",
        "reasoning_effort": "high",
    },
    "deepseek_v4_flash": {
        "provider": "deepseek_v4_flash",
        "label": "Deepseek V4 Flash",
        "default_model": "deepseek-v4-flash",
        "api_url": "https://api.deepseek.com/chat/completions",
        "api_style": "chat_completions",
        "reasoning_effort": "high",
    },
}

DEFAULT_PROVIDER = "openai"
LOCKED_PROVIDER = DEFAULT_PROVIDER
LOCKED_MODEL_LABEL = SUPPORTED_MODEL_PROFILES[DEFAULT_PROVIDER]["label"]
LOCKED_MODEL = SUPPORTED_MODEL_PROFILES[DEFAULT_PROVIDER]["default_model"]
LOCKED_REASONING_EFFORT = "high"


DEFAULT_MODEL_CONFIG = {
    "provider": DEFAULT_PROVIDER,
    "primary_model_label": "ChatGPT 5.5 Thinking",
    "primary_model": SUPPORTED_MODEL_PROFILES[DEFAULT_PROVIDER]["default_model"],
    "reasoning_effort": LOCKED_REASONING_EFFORT,
    "fallback": "none_without_explicit_legacy",
    "timeout_seconds": 180,
    "connection_test_ok": False,
    "connection_tested_at": "",
    "tested_provider": "",
    "tested_model": "",
    "tested_key_hash": "",
    "user_configured": False,
}

PROVIDER_MODEL_ALIASES = {
    ("deepseek_v4_pro", "deepseek v4 pro"): "deepseek-v4-pro",
    ("deepseek_v4_pro", "deepseekv4pro"): "deepseek-v4-pro",
    ("deepseek_v4_flash", "deepseek v4 flash"): "deepseek-v4-flash",
    ("deepseek_v4_flash", "deepseekv4flash"): "deepseek-v4-flash",
}


def normalize_provider_model(provider, model):
    provider = normalize_provider(provider)
    normalized = str(model or "").strip()
    if not normalized:
        return provider_profile(provider)["default_model"]
    alias_key = (provider, normalized.lower())
    return PROVIDER_MODEL_ALIASES.get(alias_key, normalized)


def api_key_hash(value):
    if not value:
        return ""
    return hashlib.sha256(str(value).encode("utf-8")).hexdigest()


def write_secret_config(config):
    ensure_local_dirs()
    payload = json.dumps(config_for_storage(config), ensure_ascii=False, indent=2)
    tmp_path = SECRETS_PATH.with_name("%s.tmp-%s" % (SECRETS_PATH.name, os.getpid()))
    tmp_path.write_text(payload, encoding="utf-8")
    try:
        os.chmod(tmp_path, 0o600)
    except OSError as exc:
        log_secret_warning("chmod_secret_config_failed", exc)
    os.replace(tmp_path, SECRETS_PATH)


def extract_connection_test_text(payload):
    if isinstance(payload, dict) and isinstance(payload.get("output_text"), str):
        return payload.get("output_text") or ""
    if not isinstance(payload, dict):
        raise RuntimeError("connection test response was not a JSON object")
    choices = payload.get("choices") or []
    if choices:
        message = (choices[0] or {}).get("message") or {}
        content = message.get("content")
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            parts = []
            for item in content:
                if isinstance(item, dict):
                    parts.append(str(item.get("text") or item.get("content") or ""))
            return "".join(parts)
    output = payload.get("output") or []
    if output:
        parts = []
        for item in output:
            for content in item.get("content") or []:
                if isinstance(content, dict):
                    parts.append(str(content.get("text") or ""))
        return "".join(parts)
    return ""


def mask_secret(value):
    if not value:
        return ""
    if len(value) <= 12:
        return "已配置"
    return "%s...%s" % (value[:7], value[-4:])


def redact_secret(text, secret):
    if secret:
        text = text.replace(secret, "[redacted]")
    text = re.sub(r"sk-[A-Za-z0-9_-]{8,}", "[redacted]", text)
    return text[:500]


def safe_http_error_text(exc, secret):
    body = ""
    try:
        body = exc.read().decode("utf-8", errors="replace")
    except (OSError, UnicodeError) as read_exc:
        log_secret_warning("read_http_error_body_failed", read_exc)
    detail = body or str(exc)
    return redact_secret("HTTP %s: %s" % (exc.code, detail), secret)


def log_secret_warning(event, exc):
    sys.stderr.write(
        json.dumps(
            {
                "event": event,
                "exception_type": exc.__class__.__name__,
                "message": str(exc)[:240],
            },
            ensure_ascii=False,
        )
        + "\n"
    )


def public_status_for_http_error(status_code):
    if status_code in (401, 403):
        return "接口测试未通过，当前密钥或项目权限无法调用该模型。"
    if status_code == 404:
        return "接口测试未通过，当前模型 ID 未被此接口识别。"
    if status_code == 429:
        return "接口测试已到达模型服务，但当前密钥或项目受到配额、余额或速率限制。"
    if 500 <= int(status_code) <= 599:
        return "接口测试已到达模型服务，但服务端暂时未能完成响应。"
    return "接口测试未通过，请检查模型名称、密钥权限或网络连接。"


def config_for_storage(config):
    payload = json.loads(json.dumps(config, ensure_ascii=False, default=str))
    channels = payload.get("model_channels") if isinstance(payload.get("model_channels"), dict) else {}
    for row in channels.values():
        if isinstance(row, dict) and row.get("use_default_key") and not row.get("user_configured"):
            row.pop("openai_api_key", None)
            row.pop("api_key", None)
    if isinstance(channels.get(MODEL_CHANNEL_MAIN), dict) and channels[MODEL_CHANNEL_MAIN].get("use_default_key"):
        payload.pop("openai_api_key", None)
        payload.pop("api_key", None)
    return payload


# Dual channel model configuration. Keep legacy top-level fields readable while
# storing user-facing settings under model_channels.
MODEL_CHANNEL_MAIN = "main_simulation"
MODEL_CHANNEL_MEETING = "meeting_simulation"
MODEL_CHANNELS = (MODEL_CHANNEL_MAIN, MODEL_CHANNEL_MEETING)
CHANNEL_LABELS = {
    MODEL_CHANNEL_MAIN: "主推演模型",
    MODEL_CHANNEL_MEETING: "会议推演模型",
}
CUSTOM_PROVIDER = "custom"
CUSTOM_PROVIDER_PROFILE = {
    "provider": CUSTOM_PROVIDER,
    "label": "自定义通道",
    "default_model": "",
    "api_url": "",
    "api_style": "chat_completions",
    "reasoning_effort": "",
}

DEFAULT_CHANNEL_CONFIGS = {
    MODEL_CHANNEL_MAIN: {
        "enabled": True,
        "provider": DEFAULT_PROVIDER,
        "primary_model_label": "ChatGPT 5.5 Thinking",
        "primary_model": SUPPORTED_MODEL_PROFILES[DEFAULT_PROVIDER]["default_model"],
        "base_url": "",
        "use_default_key": False,
        "context_limit": None,
        "max_output_tokens": 5000,
        "temperature": 0.35,
        "top_p": 1.0,
        "timeout_seconds": 180,
        "retry_count": 1,
        "reasoning_mode": LOCKED_REASONING_EFFORT,
        "json_mode": True,
        "tool_calling_enabled": False,
        "connection_test_ok": False,
        "connection_tested_at": "",
        "tested_provider": "",
        "tested_model": "",
        "tested_base_url": "",
        "tested_key_hash": "",
        "user_configured": False,
    },
    MODEL_CHANNEL_MEETING: {
        "enabled": True,
        "provider": DEFAULT_PROVIDER,
        "primary_model_label": "ChatGPT 5.5 Thinking",
        "primary_model": SUPPORTED_MODEL_PROFILES[DEFAULT_PROVIDER]["default_model"],
        "base_url": "",
        "use_default_key": False,
        "context_limit": None,
        "max_output_tokens": 5000,
        "temperature": 0.55,
        "top_p": 1.0,
        "timeout_seconds": 210,
        "retry_count": 1,
        "reasoning_mode": LOCKED_REASONING_EFFORT,
        "json_mode": True,
        "tool_calling_enabled": False,
        "connection_test_ok": False,
        "connection_tested_at": "",
        "tested_provider": "",
        "tested_model": "",
        "tested_base_url": "",
        "tested_key_hash": "",
        "user_configured": False,
    },
}


def provider_profile(provider):
    provider = str(provider or DEFAULT_PROVIDER).strip()
    if provider == CUSTOM_PROVIDER:
        return dict(CUSTOM_PROVIDER_PROFILE)
    return SUPPORTED_MODEL_PROFILES.get(normalize_provider(provider), SUPPORTED_MODEL_PROFILES[DEFAULT_PROVIDER])


def normalize_provider(value):
    provider = str(value or DEFAULT_PROVIDER).strip()
    if provider == CUSTOM_PROVIDER:
        return provider
    return provider if provider in SUPPORTED_MODEL_PROFILES else DEFAULT_PROVIDER


def normalize_timeout(value):
    try:
        timeout = int(value)
    except (TypeError, ValueError):
        timeout = int(DEFAULT_MODEL_CONFIG["timeout_seconds"])
    return max(180, min(300, timeout))


def normalize_channel_timeout(value, fallback):
    try:
        timeout = int(value)
    except (TypeError, ValueError):
        timeout = int(fallback)
    try:
        floor = int(fallback)
    except (TypeError, ValueError):
        floor = int(DEFAULT_MODEL_CONFIG["timeout_seconds"])
    return max(floor, min(300, timeout))


def normalize_positive_int(value, fallback, *, minimum=1, maximum=200000):
    try:
        number = int(value)
    except (TypeError, ValueError):
        return fallback
    return max(minimum, min(maximum, number))


def normalize_float_range(value, fallback, *, minimum=0.0, maximum=2.0):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return fallback
    return max(minimum, min(maximum, number))


def default_api_key_for_provider(provider):
    provider = normalize_provider(provider)
    env_names = {
        "openai": ("OPENAI_API_KEY",),
        "qwen_3_5_plus": ("DASHSCOPE_API_KEY", "QWEN_API_KEY"),
        "qwen_3_6_plus": ("DASHSCOPE_API_KEY", "QWEN_API_KEY"),
        "deepseek_v4_pro": ("DEEPSEEK_API_KEY",),
        "deepseek_v4_flash": ("DEEPSEEK_API_KEY",),
        CUSTOM_PROVIDER: ("OPENAI_API_KEY",),
    }
    for name in env_names.get(provider, ("OPENAI_API_KEY",)):
        value = os.environ.get(name)
        if value:
            return value
    return ""


def channel_default_config(channel):
    channel = normalize_model_channel(channel)
    return dict(DEFAULT_CHANNEL_CONFIGS[channel])


def normalize_model_channel(channel):
    return channel if channel in MODEL_CHANNELS else MODEL_CHANNEL_MAIN


def load_secret_config(channel=None):
    raw = load_raw_secret_config()
    normalized = normalize_model_config(raw)
    persist_channel_migration_if_needed(raw, normalized)
    if channel is not None:
        return normalized["model_channels"][normalize_model_channel(channel)]
    return legacy_flattened_main_config(normalized)


def load_raw_secret_config():
    ensure_local_dirs()
    if not SECRETS_PATH.exists():
        return dict(DEFAULT_MODEL_CONFIG)
    try:
        loaded = json.loads(SECRETS_PATH.read_text(encoding="utf-8"))
        return loaded if isinstance(loaded, dict) else dict(DEFAULT_MODEL_CONFIG)
    except (OSError, json.JSONDecodeError) as exc:
        log_secret_warning("load_secret_config_failed", exc)
        return dict(DEFAULT_MODEL_CONFIG)


def normalize_model_config(config):
    raw = config if isinstance(config, dict) else {}
    channels = raw.get("model_channels") if isinstance(raw.get("model_channels"), dict) else None
    if not channels:
        channels = migrate_legacy_channels(raw)
    normalized_channels = {
        MODEL_CHANNEL_MAIN: normalize_channel_config(MODEL_CHANNEL_MAIN, channels.get(MODEL_CHANNEL_MAIN) if isinstance(channels, dict) else {}),
        MODEL_CHANNEL_MEETING: normalize_channel_config(MODEL_CHANNEL_MEETING, channels.get(MODEL_CHANNEL_MEETING) if isinstance(channels, dict) else {}),
    }
    main = normalized_channels[MODEL_CHANNEL_MAIN]
    return {
        **legacy_flattened_main_config({"model_channels": normalized_channels}),
        "model_channels": normalized_channels,
        "old_model_config": {k: v for k, v in raw.items() if k != "model_channels"},
        "model_channel_schema_version": "model_channels_v1",
        "channel_migration_status": "migrated_from_single_model" if not raw.get("model_channels") else "configured",
        "provider": main.get("provider"),
        "primary_model": main.get("primary_model"),
        "primary_model_label": main.get("primary_model_label"),
        "timeout_seconds": main.get("timeout_seconds"),
        "openai_api_key": main.get("openai_api_key", ""),
    }


def migrate_legacy_channels(raw):
    raw = raw if isinstance(raw, dict) else {}
    main = legacy_config_to_channel(raw, MODEL_CHANNEL_MAIN)
    meeting = legacy_config_to_channel(raw, MODEL_CHANNEL_MEETING)
    meeting["temperature"] = DEFAULT_CHANNEL_CONFIGS[MODEL_CHANNEL_MEETING]["temperature"]
    meeting["timeout_seconds"] = DEFAULT_CHANNEL_CONFIGS[MODEL_CHANNEL_MEETING]["timeout_seconds"]
    return {MODEL_CHANNEL_MAIN: main, MODEL_CHANNEL_MEETING: meeting}


def legacy_config_to_channel(raw, channel):
    migrated = channel_default_config(channel)
    provider = raw.get("provider")
    if provider not in (None, ""):
        migrated["provider"] = provider
    model = raw.get("primary_model") or raw.get("model")
    if model not in (None, ""):
        migrated["primary_model"] = model
        migrated["primary_model_label"] = model
    if raw.get("primary_model_label") not in (None, ""):
        migrated["primary_model_label"] = raw.get("primary_model_label")
    if raw.get("timeout_seconds") not in (None, ""):
        migrated["timeout_seconds"] = raw.get("timeout_seconds")
    if raw.get("openai_api_key") or raw.get("api_key"):
        migrated["openai_api_key"] = raw.get("openai_api_key") or raw.get("api_key")
        migrated["user_configured"] = True
    for field in ("connection_test_ok", "connection_tested_at", "tested_provider", "tested_model", "tested_key_hash"):
        if raw.get(field) not in (None, ""):
            migrated[field] = raw.get(field)
    return migrated


def normalize_channel_config(channel, config):
    channel = normalize_model_channel(channel)
    current = channel_default_config(channel)
    if isinstance(config, dict):
        current.update({key: value for key, value in config.items() if value is not None})
    provider = normalize_provider(current.get("provider"))
    profile = provider_profile(provider)
    current["channel"] = channel
    current["channel_label"] = CHANNEL_LABELS[channel]
    current["enabled"] = bool(current.get("enabled", True))
    current["provider"] = provider
    model = str(current.get("primary_model") or current.get("model") or "").strip()
    if not model and provider != CUSTOM_PROVIDER:
        model = profile["default_model"]
    current["primary_model"] = normalize_provider_model(provider, model)
    current["model"] = current["primary_model"]
    current["primary_model_label"] = str(current.get("primary_model_label") or current["primary_model"] or profile["label"]).strip()
    current["base_url"] = str(current.get("base_url") or current.get("api_url_override") or "").strip()
    current["api_url"] = current["base_url"] or profile["api_url"]
    current["api_style"] = str(current.get("api_style") or profile["api_style"] or "chat_completions")
    current["reasoning_effort"] = str(current.get("reasoning_effort") or current.get("reasoning_mode") or profile.get("reasoning_effort") or "high")
    current["reasoning_mode"] = current["reasoning_effort"]
    current["json_mode"] = bool(current.get("json_mode", True))
    current["tool_calling_enabled"] = bool(current.get("tool_calling_enabled", False))
    current["context_limit"] = normalize_positive_int(current.get("context_limit"), None, minimum=1, maximum=2000000) if current.get("context_limit") not in (None, "") else None
    current["max_output_tokens"] = normalize_positive_int(current.get("max_output_tokens"), DEFAULT_CHANNEL_CONFIGS[channel]["max_output_tokens"], minimum=16)
    current["temperature"] = normalize_float_range(current.get("temperature"), DEFAULT_CHANNEL_CONFIGS[channel]["temperature"], minimum=0.0, maximum=2.0)
    current["top_p"] = normalize_float_range(current.get("top_p"), DEFAULT_CHANNEL_CONFIGS[channel]["top_p"], minimum=0.0, maximum=1.0)
    current["timeout_seconds"] = normalize_channel_timeout(current.get("timeout_seconds"), DEFAULT_CHANNEL_CONFIGS[channel]["timeout_seconds"])
    current["retry_count"] = normalize_positive_int(current.get("retry_count"), DEFAULT_CHANNEL_CONFIGS[channel]["retry_count"], minimum=0, maximum=5)
    current["use_default_key"] = bool(current.get("use_default_key", False))
    explicit_key = str(current.get("openai_api_key") or current.get("api_key") or "").strip()
    if explicit_key:
        current["openai_api_key"] = explicit_key
        current["user_configured"] = True
    elif current["use_default_key"]:
        current["openai_api_key"] = default_api_key_for_provider(provider)
        current["user_configured"] = False
    else:
        current.pop("openai_api_key", None)
        current["user_configured"] = False
    current["connection_test_ok"] = bool(current.get("connection_test_ok"))
    if current["connection_test_ok"] and not tested_config_matches(current):
        current["connection_test_ok"] = False
    current["fallback"] = "none_without_explicit_legacy"
    return current


def legacy_flattened_main_config(normalized):
    channels = normalized.get("model_channels") if isinstance(normalized, dict) else {}
    main = channels.get(MODEL_CHANNEL_MAIN, {}) if isinstance(channels, dict) else {}
    result = dict(main)
    result["model_channels"] = channels
    return result


def public_model_config():
    raw = load_raw_secret_config()
    config = normalize_model_config(raw)
    persist_channel_migration_if_needed(raw, config)
    start_allowed, start_message = model_config_ready_for_start(config)
    channels = config.get("model_channels") or {}
    public_channels = {channel: public_channel_config(channel, channels[channel]) for channel in MODEL_CHANNELS}
    main = public_channels[MODEL_CHANNEL_MAIN]
    return {
        "provider": main.get("provider", DEFAULT_PROVIDER),
        "provider_label": main.get("provider_label", ""),
        "primary_model_label": main.get("primary_model_label", ""),
        "primary_model": main.get("primary_model", ""),
        "fallback": "none_without_explicit_legacy",
        "timeout_seconds": main.get("timeout_seconds"),
        "api_key_configured": main.get("api_key_configured"),
        "connection_test_ok": main.get("connection_test_ok"),
        "connection_tested_at": main.get("connection_tested_at"),
        "start_allowed": start_allowed,
        "start_block_reason": "" if start_allowed else start_message,
        "start_status": start_message,
        "model_locked": False,
        "providers": public_provider_options(),
        "model_channels": public_channels,
        "channel_schema_version": "model_channels_v1",
        "public_model_note": "主推演模型负责政治判断和影子推演；会议推演模型负责会前沟通和政治局会议对话。两个通道都不能写入正式状态，正式数值和硬状态仍由本地规则结算。",
    }


def persist_channel_migration_if_needed(raw, normalized):
    if not isinstance(raw, dict) or raw.get("model_channels") or not SECRETS_PATH.exists():
        return
    try:
        write_secret_config(normalized)
        sys.stderr.write(json.dumps({"event": "model_channels_migrated", "source": "legacy_single_model"}, ensure_ascii=False) + "\n")
    except OSError as exc:
        log_secret_warning("model_channel_migration_persist_failed", exc)


def public_channel_config(channel, config):
    profile = provider_profile(config.get("provider"))
    return {
        "channel": channel,
        "channel_label": CHANNEL_LABELS[channel],
        "enabled": bool(config.get("enabled", True)),
        "provider": config.get("provider", DEFAULT_PROVIDER),
        "provider_label": profile["label"] if config.get("provider") != CUSTOM_PROVIDER else "自定义通道",
        "primary_model_label": config.get("primary_model_label") or config.get("primary_model") or "",
        "primary_model": config.get("primary_model") or "",
        "base_url": config.get("base_url") or "",
        "use_default_key": bool(config.get("use_default_key")),
        "context_limit": config.get("context_limit"),
        "max_output_tokens": config.get("max_output_tokens"),
        "temperature": config.get("temperature"),
        "top_p": config.get("top_p"),
        "timeout_seconds": config.get("timeout_seconds"),
        "retry_count": config.get("retry_count"),
        "reasoning_mode": config.get("reasoning_mode") or config.get("reasoning_effort") or "",
        "json_mode": bool(config.get("json_mode", True)),
        "tool_calling_enabled": bool(config.get("tool_calling_enabled", False)),
        "api_key_configured": bool(config.get("openai_api_key")),
        "connection_test_ok": bool(config.get("connection_test_ok")),
        "connection_tested_at": config.get("connection_tested_at") or "",
    }


def public_provider_options():
    rows = [
        {"provider": key, "label": profile["label"], "default_model": profile["default_model"], "api_url": profile["api_url"]}
        for key, profile in SUPPORTED_MODEL_PROFILES.items()
    ]
    rows.append({"provider": CUSTOM_PROVIDER, "label": CUSTOM_PROVIDER_PROFILE["label"], "default_model": "", "api_url": ""})
    return rows


def channel_config_fingerprint(config):
    return {
        "enabled": bool(config.get("enabled", True)),
        "provider": normalize_provider(config.get("provider")),
        "primary_model": str(config.get("primary_model") or "").strip(),
        "base_url": str(config.get("base_url") or "").strip(),
        "key_hash": api_key_hash(config.get("openai_api_key") or config.get("api_key") or ""),
    }


def config_fingerprint(config):
    return channel_config_fingerprint(normalize_channel_config(MODEL_CHANNEL_MAIN, config or {}))


def tested_config_matches(config):
    return (
        bool(config.get("connection_test_ok"))
        and config.get("tested_provider") == normalize_provider(config.get("provider"))
        and config.get("tested_model") == str(config.get("primary_model") or "").strip()
        and str(config.get("tested_base_url") or "") == str(config.get("base_url") or "")
        and config.get("tested_key_hash") == api_key_hash(config.get("openai_api_key") or "")
    )


def model_channel_ready(config):
    if not config.get("enabled", True):
        return False, "%s尚未启用。" % CHANNEL_LABELS.get(config.get("channel"), "模型通道")
    if not str(config.get("provider") or "").strip():
        return False, "%s尚未选择服务提供方。" % config.get("channel_label", "模型通道")
    if not str(config.get("primary_model") or "").strip():
        return False, "%s尚未填写模型名称。" % config.get("channel_label", "模型通道")
    if normalize_provider(config.get("provider")) == CUSTOM_PROVIDER and not str(config.get("api_url") or "").strip():
        return False, "%s尚未填写 API 地址。" % config.get("channel_label", "模型通道")
    if not config.get("openai_api_key"):
        return False, "%s尚未配置 API 密钥或系统默认密钥。" % config.get("channel_label", "模型通道")
    if not tested_config_matches(config):
        return False, "%s尚未完成连接测试。" % config.get("channel_label", "模型通道")
    return True, "%s连接正常。" % config.get("channel_label", "模型通道")


def model_config_ready_for_start(config=None):
    current = normalize_model_config(config or load_raw_secret_config())
    failures = []
    for channel in MODEL_CHANNELS:
        ready, message = model_channel_ready(current["model_channels"][channel])
        if not ready:
            failures.append(message)
    if failures:
        return False, "请先在“通道设置”中完成主推演模型和会议推演模型配置与连接测试。%s" % " ".join(failures)
    return True, "主推演模型和会议推演模型均已连通，可以进入推演。"


def save_secret_config(update):
    ensure_local_dirs()
    current = normalize_model_config(load_raw_secret_config())
    channels = current.get("model_channels") or {}
    updates = update.get("model_channels") if isinstance(update, dict) and isinstance(update.get("model_channels"), dict) else None
    if updates:
        for channel in MODEL_CHANNELS:
            if channel in updates and isinstance(updates[channel], dict):
                channels[channel] = merge_channel_update(channel, channels.get(channel, {}), updates[channel])
    elif isinstance(update, dict):
        channels[MODEL_CHANNEL_MAIN] = merge_channel_update(MODEL_CHANNEL_MAIN, channels.get(MODEL_CHANNEL_MAIN, {}), update)
    normalized = normalize_model_config({"model_channels": channels, "old_model_config": current.get("old_model_config") or {}})
    write_secret_config(normalized)
    return public_model_config()


def merge_channel_update(channel, current, update):
    before = channel_config_fingerprint(normalize_channel_config(channel, current or {}))
    merged = dict(current or {})
    for key in (
        "enabled",
        "provider",
        "primary_model",
        "primary_model_label",
        "model",
        "base_url",
        "use_default_key",
        "context_limit",
        "max_output_tokens",
        "temperature",
        "top_p",
        "timeout_seconds",
        "retry_count",
        "reasoning_mode",
        "reasoning_effort",
        "json_mode",
        "tool_calling_enabled",
    ):
        if key in update:
            merged[key] = update.get(key)
    if update.get("openai_api_key") or update.get("api_key"):
        merged["openai_api_key"] = str(update.get("openai_api_key") or update.get("api_key")).strip()
        merged["user_configured"] = True
    normalized = normalize_channel_config(channel, merged)
    after = channel_config_fingerprint(normalized)
    if before != after:
        for key in ("connection_test_ok", "connection_tested_at", "tested_provider", "tested_model", "tested_base_url", "tested_key_hash"):
            normalized[key] = False if key == "connection_test_ok" else ""
    return normalized


def test_model_connection(update=None):
    if update:
        save_secret_config(update)
    channel = normalize_model_channel((update or {}).get("channel") if isinstance(update, dict) else None)
    config = load_secret_config(channel)
    api_key = config.get("openai_api_key") or ""
    provider = config.get("provider") or DEFAULT_PROVIDER
    profile = provider_profile(provider)
    if not api_key:
        return {
            "ok": False,
            "channel": channel,
            "provider": provider,
            "model_label": config.get("primary_model_label") or profile["label"],
            "public_status": "%s尚未配置 API 密钥。" % CHANNEL_LABELS[channel],
            "config": public_model_config(),
        }
    model = config.get("primary_model") or profile["default_model"]
    effort = config.get("reasoning_mode") or config.get("reasoning_effort") or "high"
    timeout = int(config.get("timeout_seconds") or 90)
    body = build_connection_test_body(config, model, effort, channel=channel)
    request = urllib.request.Request(
        config.get("api_url") or profile["api_url"],
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer %s" % api_key},
        method="POST",
    )
    started = datetime.utcnow()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
        reply_text = extract_connection_test_text(payload)
        if not reply_text.strip():
            raise RuntimeError("empty connection-test response")
        full_config = normalize_model_config(load_raw_secret_config())
        channel_config = full_config["model_channels"][channel]
        channel_config["connection_test_ok"] = True
        channel_config["connection_tested_at"] = started.strftime("%Y-%m-%dT%H:%M:%SZ")
        channel_config["tested_provider"] = provider
        channel_config["tested_model"] = model
        channel_config["tested_base_url"] = channel_config.get("base_url") or ""
        channel_config["tested_key_hash"] = api_key_hash(api_key)
        channel_config["user_configured"] = True
        full_config["model_channels"][channel] = channel_config
        write_secret_config(full_config)
        return {
            "ok": True,
            "channel": channel,
            "provider": provider,
            "model_label": channel_config.get("primary_model_label") or profile["label"],
            "model": model,
            "response_id": payload.get("id"),
            "public_status": "%s连接正常。" % CHANNEL_LABELS[channel],
            "config": public_model_config(),
        }
    except urllib.error.HTTPError as exc:
        return {
            "ok": False,
            "channel": channel,
            "provider": provider,
            "model_label": config.get("primary_model_label") or profile["label"],
            "model": model,
            "http_status": exc.code,
            "public_status": public_status_for_http_error(exc.code),
            "safe_error": safe_http_error_text(exc, api_key),
            "config": public_model_config(),
        }
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return {
            "ok": False,
            "channel": channel,
            "provider": provider,
            "model_label": config.get("primary_model_label") or profile["label"],
            "model": model,
            "public_status": "连接失败，请检查 API 地址、模型名称、密钥和网络。",
            "safe_error": redact_secret(str(exc), api_key),
            "config": public_model_config(),
        }
    except (ValueError, RuntimeError) as exc:
        return {
            "ok": False,
            "channel": channel,
            "provider": provider,
            "model_label": config.get("primary_model_label") or profile["label"],
            "model": model,
            "public_status": "接口已响应，但返回内容不符合连接测试格式。",
            "safe_error": redact_secret(str(exc), api_key),
            "config": public_model_config(),
        }


def build_connection_test_body(config, model, effort, channel=MODEL_CHANNEL_MAIN):
    prompt = '请只返回 JSON：{"ok":true,"channel":"%s"}。' % channel
    max_tokens = min(128, int(config.get("max_output_tokens") or 128))
    if config.get("api_style") == "responses":
        body = {
            "model": model,
            "instructions": "只返回指定 JSON，用于本地应用通道连通性测试。",
            "input": prompt,
            "max_output_tokens": max_tokens,
        }
        if effort:
            body["reasoning"] = {"effort": effort}
        return body
    return {
        "model": model,
        "messages": [
            {"role": "system", "content": "只返回指定 JSON，用于本地应用通道连通性测试。"},
            {"role": "user", "content": prompt},
        ],
        "max_tokens": max_tokens,
        "temperature": min(1.0, float(config.get("temperature") or 0.2)),
        "top_p": float(config.get("top_p") or 1.0),
    }
