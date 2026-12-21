def build_month_index(end_year=1991, end_month=12):
    months = []
    year = 1985
    month = 6
    idx = 1
    while year < end_year or (year == end_year and month <= end_month):
        months.append(
            {
                "month_id": "M%02d" % idx,
                "year_month": "%04d-%02d" % (year, month),
                "year": year,
                "month": month,
                "ordinal": idx,
                "quarter_audit": month in (3, 6, 9, 12) and not (year == 1985 and month == 6),
            }
        )
        month += 1
        if month == 13:
            month = 1
            year += 1
        idx += 1
    return months


def build_quarter_index(months):
    quarters = []
    q = 1
    for item in months:
        if item["quarter_audit"]:
            quarters.append(
                {
                    "quarter_id": "Q%02d" % q,
                    "month_id": item["month_id"],
                    "year_month": item["year_month"],
                }
            )
            q += 1
    return quarters


MONTH_INDEX = build_month_index()
QUARTER_INDEX = build_quarter_index(MONTH_INDEX)
PLAY_MONTH_INDEX = build_month_index(2026, 4)
LONG_RUN_END_ORDINAL = len(PLAY_MONTH_INDEX)


def get_month_by_ordinal(ordinal):
    if ordinal < 1 or ordinal > len(MONTH_INDEX):
        raise ValueError("month ordinal out of range")
    return MONTH_INDEX[ordinal - 1]


def get_play_month_by_ordinal(ordinal):
    if ordinal < 1 or ordinal > len(PLAY_MONTH_INDEX):
        raise ValueError("play month ordinal out of range")
    return PLAY_MONTH_INDEX[ordinal - 1]


def get_month_by_id(month_id):
    for item in MONTH_INDEX:
        if item["month_id"] == month_id:
            return item
    raise ValueError("unknown month_id: %s" % month_id)
