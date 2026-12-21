import importlib.machinery
import importlib.util
import json
import os
import sys
from pathlib import Path


BACKEND_ROOT = Path(__file__).resolve().parent
APP_ROOT = BACKEND_ROOT.parent
sys.path.insert(0, str(APP_ROOT))
sys.path.insert(0, str(BACKEND_ROOT))


def load_model_adapter_cache():
    if os.environ.get("USSR_ALLOW_LEGACY_PYC") != "1":
        raise RuntimeError("legacy sourceless model adapter disabled; set USSR_ALLOW_LEGACY_PYC=1 for compatibility audits")
    pyc_path = BACKEND_ROOT / "__pycache__" / "model_adapter.cpython-39.pyc"
    if not pyc_path.exists():
        raise RuntimeError("missing model_adapter.cpython-39.pyc")
    loader = importlib.machinery.SourcelessFileLoader("_model_adapter_cache39", str(pyc_path))
    spec = importlib.util.spec_from_loader("_model_adapter_cache39", loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def main():
    request = json.load(sys.stdin)
    module = load_model_adapter_cache()
    kind = request.get("kind")
    name = request.get("name")
    args = request.get("args") or []
    kwargs = request.get("kwargs") or {}
    adapter_parameter_registry = request.get("adapter_parameter_registry") or {}
    if kind == "adapter_method":
        adapter = module.MockRegressionAdapter(adapter_parameter_registry)
        result = getattr(adapter, name)(*args, **kwargs)
    elif kind == "top_function":
        result = getattr(module, name)(*args, **kwargs)
    elif kind == "constant":
        result = getattr(module, name)
    else:
        raise RuntimeError("unknown proxy call kind: %s" % kind)
    json.dump(result, sys.stdout, ensure_ascii=False)


if __name__ == "__main__":
    main()
