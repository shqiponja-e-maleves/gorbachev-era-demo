try:
    from .structured_runtime import load_structured_json, resource_status, stable_hash
except ImportError:
    from structured_runtime import load_structured_json, resource_status, stable_hash


MECHANISM_RUNTIME_FILE = "mechanism_runtime_matrix.json"


def load_mechanism_runtime_matrix():
    return load_structured_json(MECHANISM_RUNTIME_FILE, {"mechanisms": []})


def mechanism_runtime_status():
    return resource_status(MECHANISM_RUNTIME_FILE, "mechanisms", minimum_count=5)


def runtime_mechanisms():
    data = load_mechanism_runtime_matrix()
    return data.get("mechanisms") or []


def runtime_binding_packet():
    rows = runtime_mechanisms()
    return {
        "matrix_id": load_mechanism_runtime_matrix().get("matrix_id", "mechanism-runtime-matrix"),
        "runtime_count": len(rows),
        "mechanism_ids": [row.get("mechanism_id") for row in rows if row.get("mechanism_id")],
        "formula_ids": sorted({formula for row in rows for formula in row.get("formula_ids") or []}),
        "runtime_functions": sorted({row.get("runtime_function") for row in rows if row.get("runtime_function")}),
        "failure_codes": sorted({row.get("failure_code") for row in rows if row.get("failure_code")}),
        "resource_hash": stable_hash(load_mechanism_runtime_matrix()),
    }


def validate_mechanism_runtime_binding():
    notes = []
    status = mechanism_runtime_status()
    if not status.get("ok"):
        notes.append("mechanism runtime matrix missing or too small")
    for row in runtime_mechanisms():
        mechanism_id = row.get("mechanism_id") or "unknown"
        for field in ("trigger_condition", "input_fields", "output_fields", "formula_ids", "runtime_function", "failure_code", "regression_tests"):
            if row.get(field) in (None, "", []):
                notes.append("mechanism %s missing %s" % (mechanism_id, field))
                break
    return notes
