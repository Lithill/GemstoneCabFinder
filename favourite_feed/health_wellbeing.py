"""Descriptive associations across outcomes; no causal or composite score."""
from datetime import timedelta
from statistics import mean
from favourite_feed.health_answers import QUESTIONS

def compare_wellbeing(today, days, read_day):
    diary = {today-timedelta(days=i): read_day((today-timedelta(days=i)).isoformat())
             for i in range(days+3)}
    def entry(day, q):
        return diary.get(day, {}).get(q, {})
    def binary(e):
        return {"Yes": True, "No": False}.get(e.get("answer"))
    def social(e):
        v = e.get("answer")
        return None if v is None else v != "No"
    def outdoor(e):
        v = e.get("answer")
        return None if v is None else v >= 30
    def sleep(e):
        v = e.get("hours")
        return None if v is None else 7 <= v <= 9
    def exercise_type(e, kind):
        v = e.get("answer")
        return False if v == "No" else True if v == "Yes" and kind in e.get("detail", "").split(", ") else None
    factors = [
        ("Alcohol", "Did you drink alcohol yesterday?", 1, binary, "No alcohol", "Alcohol"),
        ("Socialising", "Did you socialise yesterday?", 1, social, "No socialising", "Socialising"),
        ("Exercise", "Did you exercise today?", 0, binary, "No exercise", "Exercise"),
        ("Work", "Did you work today?", 0, binary, "No work", "Work"),
        ("Nap", "Did you have a nap today?", 0, binary, "No nap", "Nap"),
        ("Outdoor time", "Time spent outdoors", 0, outdoor, "Under 30 min", "30+ min"),
        ("Sleep duration", "Difficulty sleeping / insomnia", 0, sleep, "Outside 7–9 hours", "7–9 hours"),
    ]
    for kind in ("Running", "Weight training", "Swimming", "Other"):
        factors.append((kind, "Did you exercise today?", 0, lambda e,k=kind: exercise_type(e,k), "No exercise", kind))
    severity = {"None": 3, "Mild": 2, "Moderate": 1, "Severe": 0}
    outcomes = {q: severity for q,k in QUESTIONS.items() if k in ("severity","sleep")}
    outcomes.update({"Did you wake up refreshed?": {"Yes": 1, "No": 0},
                     "Overall mood": dict(zip(("Very low","Low","Neutral","Good","Very good"),range(5))),
                     "Feeling socially connected": dict(zip(("Not at all","Slightly","Moderately","Very"),range(4)))})
    for q in ("Hot flushes","Night sweats","Rash / skin irritation"):
        outcomes[q] = {"Yes": 0,"No": 1}
    rows = []
    for name,q,shift,group,baseline,exposed in factors:
        for lag in (0,1,2,3):
            if shift and lag == 0:
                continue
            findings = []
            for outcome, scores in outcomes.items():
                if q == outcome or (lag == 0 and outcome == "Did you wake up refreshed?" and name != "Sleep duration"):
                    continue
                a,b = [],[]
                for i in range(days):
                    day = today-timedelta(days=i)
                    value = scores.get(entry(day,outcome).get("answer"))
                    g = group(entry(day-timedelta(days=lag)+timedelta(days=shift),q))
                    if value is not None and g is not None:
                        (b if g else a).append(value)
                if len(a)<5 or len(b)<5:
                    continue
                delta = mean(b)-mean(a)
                binary_outcome = max(scores.values()) == 1
                threshold = .15 if binary_outcome else .5
                if abs(delta) >= threshold:
                    findings.append({"outcome":outcome,"difference":round(delta*(100 if binary_outcome else 1),2),
                                     "unit":"percentage points" if binary_outcome else "rating points",
                                     "a_n":len(a),"b_n":len(b)})
            if findings:
                rows.append({"factor":name,"lag":lag,"baseline":baseline,"group":exposed,"findings":findings})
    return rows
