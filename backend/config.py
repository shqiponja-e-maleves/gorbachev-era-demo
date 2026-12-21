import hashlib
import json
from pathlib import Path
import os


APP_ROOT = Path(__file__).resolve().parents[1]
BACKEND_ROOT = APP_ROOT / "backend"
FRONTEND_ROOT = APP_ROOT / "frontend"
SCRIPTS_ROOT = APP_ROOT / "scripts"
DEFAULT_SCRIPT_NAME = "长期剧情推演游戏_历史关系分级闭环八十三轮修订版.docx"
APP_NAME = "历史模拟器：戈尔巴乔夫时代"
APP_VERSION = "0.1.0"
PACKAGE_LOCAL_STATE_ROOT = APP_ROOT / "local_state"
SIMULATION_DEFAULT_MODE = "freeworld_auto_playable"
FRONTSTAGE_EXPOSE_FEATURE_FLAGS = False
ALLOW_USER_TOGGLE_AUTOMATION = False
AUTO_PROGRESS_STRATEGY = "degrade_not_block"
FEATURE_FLAG_DEFAULTS = {
    "FREEWORLD_AUTO_PLAYABLE_ENABLED": True,
    "AUTO_ADVANCE_ON_GAPS_ENABLED": True,
    "AUTO_DEGRADATION_ENABLED": True,
    "AUTO_ADJUDICATION_ENABLED": True,
    "AUTO_EVIDENCE_ROUTING_ENABLED": True,
    "AUTO_MECHANISM_ROUTING_ENABLED": True,
    "AUTO_PROVISIONAL_EFFECTS_ENABLED": True,
    "AUTO_REVIEW_QUEUE_ENABLED": True,
    "AUTO_GAP_LEDGER_ENABLED": True,
    "AUTO_ASSUMPTION_LEDGER_ENABLED": True,
    "AUTO_SCENARIO_BUNDLE_ENABLED": True,
    "DIRECTIVE_COMPILER_ENABLED": True,
    "NARRATIVE_LLM_ENABLED": True,
    "COUNTERFACTUAL_ENABLED": True,
    "FREEWORLD_ENABLED": True,
    "WEB_EVIDENCE_ENABLED": True,
    "MECHANISM_HYPOTHESIS_ENABLED": True,
    "TEMPLATE_FALLBACK_ENABLED": True,
    "DETERMINISTIC_FALLBACK_ENABLED": True,
    "FORBIDDEN_FIELD_GUARD_ENABLED": True,
    "SLOT_VALIDATION_ENABLED": True,
    "NAKED_NUMBER_VALIDATION_ENABLED": True,
    "SNAPSHOT_REPLAY_ENABLED": True,
    "SANDBOX_BRANCH_ENABLED": True,
    "LEGACY_REMOTE_CANDIDATE_ENABLED": False,
    "ALLOW_LLM_EVENT_PROPOSAL": False,
    "ANTICIPATORY_MITIGATION_ENABLED": True,
    "EXTERNAL_PARAM_INGEST_ENABLED": True,
    "OOD_ACTION_PROJECTION_ENABLED": True,
    "EXTERNAL_CORPUS_RAG_ENABLED": True,
    "RUNTIME_WEB_FALLBACK_ENABLED": False,
    "DIRECTIVE_TRAJECTORY_FORECAST_ENABLED": False,
    "LLM_POLITICAL_REASONING_ENABLED": True,
    "LLM_PLAYER_ROUTE_INFERENCE_ENABLED": True,
    "LLM_DIRECTIVE_TRAJECTORY_FORECAST_ENABLED": True,
    "LLM_AGENDA_GENERATION_ENABLED": True,
    "LLM_SECRETARIAT_ADVICE_GENERATION_ENABLED": True,
    "LLM_SYSTEM_REACTION_FORECAST_ENABLED": True,
    "LLM_DIRECTIVE_IMPACT_HYPOTHESIS_ENABLED": True,
    "LLM_MECHANISM_CANDIDATE_PROPOSAL_ENABLED": True,
    "LLM_SCENARIO_BUNDLE_PROPOSAL_ENABLED": True,
    "LLM_FORECAST_CALIBRATION_ENABLED": True,
}

LLM_FORECAST_WEIGHT_DEFAULTS = {
    "player_route_inference": 0.70,
    "agenda_generation": 0.65,
    "player_response_forecast": 0.70,
    "secretariat_advice_generation": 0.75,
    "political_system_response": 0.65,
    "feasibility_reasoning": 0.45,
    "mechanism_proposal": 0.60,
    "outcome_direction_hint": 0.40,
    "numeric_delta": 0.0,
    "numeric_flows": 0.0,
    "committed_state": 0.0,
}

LLM_REASONING_WEIGHT_DEFAULTS = {
    "political_judgment": 0.85,
    "player_route_inference": 0.85,
    "directive_trajectory_forecast": 0.90,
    "agenda_generation": 0.85,
    "secretariat_advice_generation": 0.85,
    "political_system_reaction_forecast": 0.80,
    "short_term_impact_hypothesis": 0.75,
    "medium_term_impact_hypothesis": 0.70,
    "long_term_impact_hypothesis": 0.70,
    "residual_burden_hypothesis": 0.70,
    "risk_explanation": 0.85,
    "mechanism_candidate_proposal": 0.75,
    "scenario_bundle_proposal": 0.80,
    "evidence_need_identification": 0.75,
    "input_dsl_proposal": 0.65,
    "outcome_direction_hint": 0.55,
    "numeric_delta": 0.0,
    "numeric_flows": 0.0,
    "indicators": 0.0,
    "hard_state": 0.0,
    "hidden_backend": 0.0,
    "committed_state": 0.0,
}


def resolve_local_state_root():
    override = os.environ.get("USSR_STATE_ROOT")
    if override:
        return Path(override).expanduser()
    if os.environ.get("USSR_PORTABLE_STATE") == "1" and not app_root_inside_bundle():
        return PACKAGE_LOCAL_STATE_ROOT
    return Path.home() / "Library" / "Application Support" / (APP_NAME+"（发行版）")


def app_root_inside_bundle():
    return any(part.endswith(".app") for part in APP_ROOT.parts)


def feature_flag_enabled(name, overrides=None):
    defaults = dict(FEATURE_FLAG_DEFAULTS)
    if isinstance(overrides, dict):
        defaults.update({key: bool(value) for key, value in overrides.items() if key in defaults})
    if name not in defaults:
        return False
    env_name = "USSR_%s" % name
    value = os.environ.get(env_name)
    if value is None:
        return bool(defaults[name])
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def current_feature_flags(overrides=None):
    return {name: feature_flag_enabled(name, overrides=overrides) for name in FEATURE_FLAG_DEFAULTS}


def truthy_env(name):
    return str(os.environ.get(name) or "").strip().lower() in {"1", "true", "yes", "on"}


def replay_audit_mode_enabled():
    return truthy_env("USSR_REPLAY_AUDIT_MODE")


def live_llm_calls_enabled():
    if truthy_env("USSR_DISABLE_LIVE_LLM"):
        return False
    if replay_audit_mode_enabled():
        return False
    return True


def public_runtime_config():
    return {
        "simulation_default_mode": SIMULATION_DEFAULT_MODE,
        "frontstage_expose_feature_flags": FRONTSTAGE_EXPOSE_FEATURE_FLAGS,
        "allow_user_toggle_automation": ALLOW_USER_TOGGLE_AUTOMATION,
        "auto_progress_strategy": AUTO_PROGRESS_STRATEGY,
        "structure_source": "local_deterministic_engine",
        "deprecated_remote_candidate_mode": "diagnostic_only" if feature_flag_enabled("LEGACY_REMOTE_CANDIDATE_ENABLED") else "disabled",
    }


def llm_forecast_weight_config(overrides=None):
    weights = dict(LLM_FORECAST_WEIGHT_DEFAULTS)
    if isinstance(overrides, dict):
        for key, value in overrides.items():
            if key in weights:
                try:
                    weights[key] = float(value)
                except (TypeError, ValueError):
                    continue
    weights["numeric_delta"] = 0.0
    weights["numeric_flows"] = 0.0
    weights["committed_state"] = 0.0
    return weights


def llm_reasoning_weight_config(overrides=None):
    weights = dict(LLM_REASONING_WEIGHT_DEFAULTS)
    if isinstance(overrides, dict):
        for key, value in overrides.items():
            if key in weights:
                try:
                    weights[key] = float(value)
                except (TypeError, ValueError):
                    continue
    for key in ("numeric_delta", "numeric_flows", "indicators", "hard_state", "hidden_backend", "committed_state"):
        weights[key] = 0.0
    return weights


LOCAL_STATE_ROOT = resolve_local_state_root()
DB_PATH = LOCAL_STATE_ROOT / "simulation.sqlite3"
AUDIT_LOG_PATH = LOCAL_STATE_ROOT / "audit.log"
SECRETS_PATH = LOCAL_STATE_ROOT / "secrets.json"


def resolve_script_path():
    override = os.environ.get("USSR_SCRIPT_PATH")
    if override:
        override_path = Path(override).expanduser()
        if override_path.exists():
            return override_path
    default_path = SCRIPTS_ROOT / DEFAULT_SCRIPT_NAME
    if default_path.exists():
        return default_path
    manifest_hash = structured_manifest_script_hash()
    candidates = [path for path in SCRIPTS_ROOT.glob("*.docx") if path.is_file()]
    if manifest_hash:
        for path in candidates:
            if file_sha256(path) == manifest_hash:
                return path
    if len(candidates) == 1:
        return candidates[0]
    named = [path for path in candidates if "长期" in path.name or "剧情" in path.name or "推演" in path.name]
    if named:
        return sorted(named, key=lambda path: path.stat().st_size, reverse=True)[0]
    if candidates:
        return sorted(candidates, key=lambda path: path.stat().st_size, reverse=True)[0]
    raise FileNotFoundError("应用包 scripts 目录中没有可用的 DOCX 脚本文档")


def structured_manifest_script_hash():
    manifest_path = SCRIPTS_ROOT / "structured" / "script_manifest.json"
    if not manifest_path.exists():
        return ""
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception:
        return ""
    return str(manifest.get("source_script_hash") or "")


def file_sha256(path):
    digest = hashlib.sha256()
    try:
        with Path(path).open("rb") as fh:
            for chunk in iter(lambda: fh.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()
    except Exception:
        return ""


SCRIPT_PATH = resolve_script_path()


def ensure_local_dirs():
    LOCAL_STATE_ROOT.mkdir(parents=True, exist_ok=True)
    (LOCAL_STATE_ROOT / "quarantine").mkdir(parents=True, exist_ok=True)
    (LOCAL_STATE_ROOT / "snapshots").mkdir(parents=True, exist_ok=True)
    (LOCAL_STATE_ROOT / "local_trash").mkdir(parents=True, exist_ok=True)
