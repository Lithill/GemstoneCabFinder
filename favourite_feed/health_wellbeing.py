"""Descriptive associations across outcomes; no causal or composite score."""
from datetime import date, timedelta
from statistics import mean
from favourite_feed.health_answers import QUESTIONS

def compare_wellbeing(today, days, read_day, ongoing=(), experiment=None):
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
        ("Sleep quality", "Difficulty sleeping / insomnia", 0, lambda e: None if e.get("answer") is None else e["answer"] in ("None","Mild"), "Moderate / severe insomnia", "None / mild insomnia"),
        ("Alcohol", "Did you drink alcohol yesterday?", 1, binary, "No alcohol", "Alcohol"),
        ("Socialising", "Did you socialise yesterday?", 1, social, "No socialising", "Socialising"),
        ("Exercise", "Did you exercise today?", 0, binary, "No exercise", "Exercise"),
        ("Work", "Did you work today?", 0, binary, "No work", "Work"),
        ("Nap", "Did you have a nap today?", 0, binary, "No nap", "Nap"),
        ("Outdoor time", "Time spent outdoors", 0, outdoor, "Under 30 min", "30+ min"),
        ("Sleep duration", "Difficulty sleeping / insomnia", 0, sleep, "Outside 7–9 hours", "7–9 hours"),
    ]
    factors.append(("Menstrual bleeding", "Period / bleeding today", 0,
                    lambda e: None if e.get("answer") is None else e["answer"] != "None",
                    "No bleeding", "Recorded bleeding"))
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
                if q == outcome or (lag == 0 and outcome == "Did you wake up refreshed?" and name not in ("Sleep duration","Sleep quality")):
                    continue
                a,b = [],[]
                halves = [[[], []], [[], []]]
                for i in range(days):
                    day = today-timedelta(days=i)
                    value = scores.get(entry(day,outcome).get("answer"))
                    g = group(entry(day-timedelta(days=lag)+timedelta(days=shift),q))
                    if value is not None and g is not None:
                        (b if g else a).append(value)
                        halves[int(i >= days//2)][int(g)].append(value)
                if not a or not b:
                    continue
                delta = mean(b)-mean(a)
                binary_outcome = max(scores.values()) == 1
                threshold = .15 if binary_outcome else .5
                if True:
                    differences = [mean(h[1])-mean(h[0]) if min(map(len,h))>=5 else None for h in halves]
                    consistency = "Insufficient split-period data" if None in differences else "Repeated direction" if all(d*delta>0 and abs(d)>=threshold for d in differences) else "Conflicting direction" if differences[0]*differences[1]<0 else "Not repeated at threshold"
                    findings.append({"consistency":consistency,"limited":min(len(a),len(b))<5,"notable":min(len(a),len(b))>=5 and abs(delta)>=threshold,"a_value":round(mean(a)*(100 if binary_outcome else 1),2),"b_value":round(mean(b)*(100 if binary_outcome else 1),2),"outcome":outcome,"difference":round(delta*(100 if binary_outcome else 1),2),
                                     "unit":"percentage points" if binary_outcome else "rating points",
                                     "a_n":len(a),"b_n":len(b)})
            if findings:
                rows.append({"factor":name,"lag":lag,"baseline":baseline,"group":exposed,"findings":findings})
    def compare_windows(name, baseline, group, before, after):
        findings = []
        for outcome,scores in outcomes.items():
            a = [scores[v] for d in before if (v:=entry(d,outcome).get("answer")) in scores]
            b = [scores[v] for d in after if (v:=entry(d,outcome).get("answer")) in scores]
            if not a or not b:
                continue
            delta = mean(b)-mean(a)
            binary = max(scores.values())==1
            findings.append({"limited":min(len(a),len(b))<5,"notable":min(len(a),len(b))>=5 and abs(delta)>=(.15 if binary else .5),"a_value":round(mean(a)*(100 if binary else 1),2),"b_value":round(mean(b)*(100 if binary else 1),2),"outcome":outcome,"difference":round(delta*(100 if binary else 1),2),
                             "unit":"percentage points" if binary else "rating points",
                             "a_n":len(a),"b_n":len(b),"consistency":"Single before/after comparison"})
        if True:
            rows.append({"factor":name,"lag":None,"baseline":baseline,"group":group,"findings":findings})
    for item in ongoing:
        if item["category"] not in ("Medication","Supplement"):
            continue
        events = sorted(item["history"],key=lambda e:e["day"])
        for i,event in enumerate(events):
            day = date.fromisoformat(event["day"])
            if not today-timedelta(days=days-1)<=day<=today:
                continue
            before = [day-timedelta(days=j) for j in range(1,15)
                      if i==0 or day-timedelta(days=j)>date.fromisoformat(events[i-1]["day"])]
            after = [day+timedelta(days=j) for j in range(1,15)
                     if i+1==len(events) or day+timedelta(days=j)<date.fromisoformat(events[i+1]["day"])]
            compare_windows(item["category"]+": "+item["name"]+" · "+event["day"],
                            "Before recorded change", "After "+event["status"], before, after)
    if experiment:
        start,length = experiment
        compare_windows("Personal experiment", "Before experiment", "During experiment",
                        [start-timedelta(days=j) for j in range(1,length+1)],
                        [start+timedelta(days=j) for j in range(length) if start+timedelta(days=j)<=today])
    return rows
