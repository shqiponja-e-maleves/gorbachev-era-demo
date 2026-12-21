import json
from pathlib import Path

try:
    from .config import SCRIPTS_ROOT
except ImportError:
    from config import SCRIPTS_ROOT


def load_parameter_registry(path=None):
    target = Path(path) if path else SCRIPTS_ROOT / "structured" / "parameter_registry.json"
    if not target.exists():
        return {}
    return json.loads(target.read_text(encoding="utf-8"))


class ParameterRegistry:
    def __init__(self, data=None):
        self.data = data or load_parameter_registry()

    @property
    def version(self):
        return self.data.get("version", "parameter-code-default")

    def get(self, path, default=None):
        current = self.data
        for key in normalize_path(path):
            if not isinstance(current, dict) or key not in current:
                return default
            current = current[key]
        return current

    def number(self, path, default):
        row = self.get(path)
        if row is None:
            return default
        if isinstance(row, dict):
            value = row.get("default", default)
            low = row.get("min", value)
            high = row.get("max", value)
            try:
                value = float(value)
                low = float(low)
                high = float(high)
                return max(low, min(high, value))
            except (TypeError, ValueError):
                return default
        try:
            return float(row)
        except (TypeError, ValueError):
            return default

    def integer(self, path, default):
        return int(round(self.number(path, default)))

    def mapping(self, path, defaults):
        result = dict(defaults)
        for key, value in defaults.items():
            result[key] = self.integer(tuple(normalize_path(path)) + (key,), value)
        return result


def normalize_path(path):
    if isinstance(path, str):
        return tuple(part for part in path.split(".") if part)
    return tuple(path)
