"""Read-only chart preparation for every diary question."""
from datetime import timedelta
from statistics import mean
from favourite_feed.health_answers import QUESTIONS, CHOICES

SCORES = {"None": 0, "Mild": 1, "Moderate": 2, "Severe": 3}


def chart_data(start, end, questions, read_day):
    # Keep missing observations as null; normalise weight to kg for comparisons.
    rows = []
    day = start
    while day <= end:
        answers = read_day(day.isoformat())
        values = {}
        for q in questions:
            entry = answers.get(q)
            if entry is None:
                continue
            kind = QUESTIONS[q]
            value = entry["answer"]
            if kind == "weight":
                value = round(value * {"kg": 1, "lb": .45359237, "st": 6.35029318}[entry["unit"]], 3)
            values[q] = {"value": value, "detail": entry.get("detail"), "hours": entry.get("hours")}
        rows.append({"day": day.isoformat(), "values": values})
        day += timedelta(days=1)
    return rows
