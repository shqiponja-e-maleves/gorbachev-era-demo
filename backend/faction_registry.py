try:
    from .structured_runtime import load_structured_json, resource_status, stable_hash
except ImportError:
    from structured_runtime import load_structured_json, resource_status, stable_hash


FACTION_ACTOR_MATRIX_FILE = "faction_actor_matrix.json"


def load_faction_actor_matrix():
    return load_structured_json(FACTION_ACTOR_MATRIX_FILE, {"actors": [], "institutional_actors": []})


def faction_actor_matrix_status():
    return resource_status(FACTION_ACTOR_MATRIX_FILE, "actors", minimum_count=5)


def active_actor_rows(year_month):
    data = load_faction_actor_matrix()
    rows = []
    for row in data.get("actors") or []:
        month_start = row.get("month_start") or "1985-06"
        if month_start > "1985-06" and year_month < month_start:
            continue
        rows.append(row)
    return rows


def runtime_actor_matrix(year_month):
    data = load_faction_actor_matrix()
    rows = active_actor_rows(year_month)
    return {
        "matrix_id": data.get("matrix_id", "faction-actor-matrix"),
        "year_month": year_month,
        "active_actor_count": len(rows),
        "full_vote_actor_ids": [row.get("person_id") for row in rows if (row.get("voting_rights") or {}).get("politburo_full_vote") is True],
        "factions": sorted({row.get("faction") for row in rows if row.get("faction")}),
        "assignment_eligible_ids": [row.get("person_id") for row in rows if row.get("can_receive_special_directive") is True],
        "resource_hash": stable_hash(data),
        "source_policy": data.get("source_policy", ""),
    }


def validate_faction_actor_matrix(year_month, personnel_registry=None):
    notes = []
    status = faction_actor_matrix_status()
    if not status.get("ok"):
        notes.append("faction actor matrix missing or too small")
    matrix = runtime_actor_matrix(year_month)
    if year_month == "1985-06" and matrix.get("active_actor_count", 0) < 4:
        notes.append("faction actor matrix has too few active actors for %s" % year_month)
    if year_month != "1985-06":
        return notes
    records = {
        row.get("person_id"): row
        for row in ((personnel_registry or {}).get("records") or [])
        if row.get("person_id")
    }
    for person_id in matrix.get("full_vote_actor_ids") or []:
        if records:
            row = records.get(person_id)
            if not row:
                notes.append("faction matrix full vote actor %s missing from personnel registry" % person_id)
                break
            if row.get("formal_vote_eligible") is not True:
                notes.append("faction matrix full vote actor %s lacks formal vote eligibility" % person_id)
                break
    return notes
