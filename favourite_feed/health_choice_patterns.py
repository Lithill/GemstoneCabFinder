"""Descriptive personal associations, never causal recommendations."""
from datetime import timedelta
from functools import lru_cache
from statistics import mean
from favourite_feed.health_answers import QUESTIONS
from favourite_feed.health_impact import SCORES

DAILY = {
    "Daily exercise": ("Did you exercise today?", 0),
    "Work": ("Did you work today?", 0),
    "Nap": ("Did you have a nap today?", 0),
    "Alcohol": ("Did you drink alcohol yesterday?", 1),
    "Socialising": ("Did you socialise yesterday?", 1),
    "Bleeding": ("Period / bleeding today", 0),
}


def compare_choices(today, days, lag, symptom, read_day, read_exercise):
    @lru_cache(maxsize=100)
    def answers(day):
        return read_day(day.isoformat())

    # Each factor has an explicit reference group; unknown days are never controls.
    factors = [(label, question, shift) for label, (question, shift) in DAILY.items()]
    factors += [("Exercise", None, 0)]
    factors += [(q, q, 0) for q, kind in QUESTIONS.items()
                if kind in ("severity", "sleep") and q != symptom]
    rows = []
    # Compare each selected activity against explicit non-exercise days; mixed days can contribute to multiple groups.
    exercise_groups = {}
    for offset in range(days):
        outcome = today - timedelta(days=offset)
        rating = answers(outcome).get(symptom, {}).get("answer")
        entry = answers(outcome - timedelta(days=lag)).get("Did you exercise today?", {})
        if rating not in SCORES:
            continue
        labels = ["No exercise"] if entry.get("answer") == "No" else entry.get("detail", "").split(", ") if entry.get("answer") == "Yes" else []
        for label in labels:
            if label:
                exercise_groups.setdefault(label, []).append(SCORES[rating])
    for label in ("Running", "Weight training", "Swimming", "Other"):
        a, b = exercise_groups.get("No exercise", []), exercise_groups.get(label, [])
        if b:
            rows.append({"factor": "Daily exercise type", "baseline": "No exercise", "group": label,
                         "a": mean(a) if a else None, "b": mean(b), "a_n": len(a), "b_n": len(b)})
    for label, question, shift in factors:
        groups = {}
        for offset in range(days):
            outcome = today - timedelta(days=offset)
            exposure = outcome - timedelta(days=lag)
            recorded = exposure + timedelta(days=shift)
            if recorded > today:
                continue
            rating = answers(outcome).get(symptom, {}).get("answer")
            if rating not in SCORES:
                continue
            if question is None:
                log = read_exercise(exposure.isoformat())
                value = "Rest" if log and log["rest"] else "Active" if log and log["sessions"] else None
            else:
                value = answers(recorded).get(question, {}).get("answer")
            if value is None:
                continue
            if QUESTIONS.get(question) in ("severity", "sleep"):
                value = "None / Mild" if value in ("None", "Mild") else "Moderate / Severe"
            groups.setdefault(value, []).append(SCORES[rating])
        baseline = "Rest" if question is None else "None / Mild" if QUESTIONS.get(question) in ("severity", "sleep") else "None" if label == "Bleeding" else "No"
        options = sorted(set(groups) - {baseline})
        for option in options:
            a, b = groups.get(baseline, []), groups[option]
            rows.append({"factor": label, "baseline": baseline, "group": option,
                         "a": mean(a) if a else None, "b": mean(b),
                         "a_n": len(a), "b_n": len(b)})
    return rows
