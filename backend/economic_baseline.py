try:
    from .structured_runtime import load_structured_json, resource_status, stable_hash
except ImportError:
    from structured_runtime import load_structured_json, resource_status, stable_hash


ECONOMIC_BASELINE_FILE = "economic_baseline_values.json"


def load_economic_baselines():
    return load_structured_json(ECONOMIC_BASELINE_FILE, {"rows": []})


def economic_baseline_status():
    return resource_status(ECONOMIC_BASELINE_FILE, "rows", minimum_count=8)


def runtime_baseline_packet(year_month):
    data = load_economic_baselines()
    year = int((year_month or "1985-06")[:4])
    rows = [
        row
        for row in data.get("rows") or []
        if int(row.get("year") or 0) <= year
    ]
    calibrated = [row for row in rows if row.get("confidence") == "verified" and row.get("value") is not None]
    missing = [row for row in rows if row.get("confidence") == "calibration_missing" or row.get("value") is None]
    return {
        "baseline_id": data.get("baseline_id", "economic-baseline-values"),
        "source_policy": data.get("source_policy", ""),
        "year_month": year_month,
        "row_count": len(rows),
        "verified_value_count": len(calibrated),
        "calibration_missing_count": len(missing),
        "missing_policy": data.get("missing_policy", "calibration_missing_blocks_precise_economic_number"),
        "source_ids": sorted({row.get("source_id") for row in rows if row.get("source_id")}),
        "runtime_fields": sorted({field for row in rows for field in row.get("runtime_fields") or []}),
        "formula_ids": sorted({formula for row in rows for formula in row.get("formula_ids") or []}),
        "resource_hash": stable_hash(data),
        "precision_allowed": len(missing) == 0 and len(calibrated) > 0,
        "public_summary_line": "经济统计资料已作为财政、供应、现金和外部约束的运行时校准来源；缺页表值的项目只允许粗算。",
    }


def validate_economic_baseline_packet(packet):
    notes = []
    status = economic_baseline_status()
    if not status.get("ok"):
        notes.append("economic baseline resource missing or too small")
    if not packet or packet.get("row_count", 0) < 8:
        notes.append("runtime economic baseline packet missing")
    if "calibration_missing_blocks_precise_economic_number" not in (packet.get("missing_policy") or ""):
        notes.append("economic baseline missing calibration policy")
    if not packet.get("formula_ids"):
        notes.append("economic baseline formula links missing")
    if not packet.get("runtime_fields"):
        notes.append("economic baseline runtime fields missing")
    return notes
