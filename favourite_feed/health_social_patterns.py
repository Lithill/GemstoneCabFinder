"""Descriptive comparisons of recorded activity and symptoms, not burnout diagnosis."""
from datetime import timedelta
from functools import lru_cache
from statistics import mean
from favourite_feed.health_answers import QUESTIONS
from favourite_feed.health_impact import SCORES

FACTORS = {
    "social": ("Did you socialise yesterday?", 1, ("No", "Online", "In person", "Both", "Yes")),
    "work": ("Did you work today?", 0, ("No", "Yes")),
}


def compare(today, days, lag, factor, symptom, read_day):
    question, shift, choices = FACTORS[factor]
    groups = {choice: [] for choice in choices}
    counts = dict.fromkeys(choices, 0)

    @lru_cache(maxsize=100)
    def answers(day):
        return {entry["name"]: entry["answer"] for entry in read_day(day.isoformat())}

    # Socialising is recorded on the following diary day; align with the actual activity date.
    # Exclude incomplete future exposure records and never treat missing answers as No.
    unknown = 0
    for offset in range(days):
        outcome = today - timedelta(days=offset)
        recorded = outcome - timedelta(days=lag) + timedelta(days=shift)
        if recorded > today:
            unknown += 1
            continue
        choice = answers(recorded).get(question)
        if choice not in groups:
            unknown += 1
            continue
        counts[choice] += 1
        rating = answers(outcome).get(symptom)
        if rating in SCORES:
            groups[choice].append(SCORES[rating])
    return {"rows": [{"label": ("Yes — type unspecified" if factor == "social" and c == "Yes" else c),
                      "mean": mean(groups[c]) if groups[c] else None,
                      "n": len(groups[c]), "days": counts[c]} for c in choices],
            "unknown": unknown,
            "symptoms": [name for name, kind in QUESTIONS.items() if kind in ("severity", "sleep")]}
