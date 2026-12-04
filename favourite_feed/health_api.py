"""Opt-in private health API for isolated staging only.

Requires BOTH preview and storage staging switches. Never provisions a vault.
Do not enable on production before privacy/security review and explicit approval.
"""
import os
from pathlib import Path
from datetime import date
from calendar import monthrange
from favourite_feed.health_answers import QUESTIONS

from flask import Blueprint, abort, jsonify, request, current_app

from favourite_feed.health_auth import _valid_session, health_csrf_required
from favourite_feed.health_diary_bridge import read_diary_offline, save_diary_offline
from favourite_feed.health_entries import delete_validated

# Group all private health endpoints under one URL prefix so shared request protections apply to them.
health_api = Blueprint("health_api", __name__, url_prefix="/private-health-api")


# Read the configured vault path and reject reserved database names and direct symbolic links.
def _vault_path():
    configured = os.environ.get("HEALTH_STAGING_VAULT_PATH", "")
    if not configured:
        abort(503)
    path = Path(configured).expanduser()
    # Staging vaults must live outside the repository and use a distinct name.
    # Do not allow configuration to point at the production gemstone DB or at
    # the default health vault reserved for future approved production use.
    from favourite_feed.health_vault import DEFAULT_PATH
    if (path.name in {"favourite_feed.db", "health_vault.db"}
            or path.resolve() == DEFAULT_PATH.resolve()
            or path.is_symlink()):
        abort(503)
    return path


# Run these checks before every private API endpoint, including read-only requests.
@health_api.before_request
def require_private_session():
    if os.environ.get("HEALTH_STAGING_STORAGE_ENABLED") != "1":
        abort(404)
    if not _valid_session():
        abort(401)
    # Require CSRF protection, a bounded request size and JSON content for writes.
    if request.method != "GET":
        health_csrf_required()
        if request.content_length is None or request.content_length > 65536:
            abort(413)
        if not request.is_json:
            abort(415)


# Apply privacy-related response headers to discourage caching and referrer leakage.
@health_api.after_request
def private_headers(response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


# Attempt an encrypted backup after saving when enabled; report backup failure separately from the saved data.
def _backup_after_write(path):
    if os.environ.get("HEALTH_AUTO_BACKUP_ENABLED") != "1":
        return None
    try:
        from scripts.health_daily_backup import rotate
        rotate(path, path.parent / (path.name + ".backups"), refresh=True)
        return True
    except Exception:
        current_app.logger.error("Health diary saved but encrypted backup failed")
        return False


@health_api.route("/factors/<day>", methods=["GET", "POST"])
# Read or replace a day's lifestyle factors, validating each item; an empty list removes the record.
def factors(day):
    from favourite_feed.health_vault import get, put, delete
    try:
        if date.fromisoformat(day).isoformat() != day:
            raise ValueError
    except ValueError:
        abort(400)
    path = _vault_path()
    question = "lifestyle-factors-v1"
    if request.method == "GET":
        return jsonify(items=(get(day, question, path=path) or {}).get("items", []))
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or set(payload) != {"items"}:
        abort(400)
    items = payload["items"]
    if not isinstance(items, list) or len(items) > 20:
        abort(400)
    for item in items:
        if not isinstance(item, dict) or set(item) != {"category", "name", "value"}:
            abort(400)
        if item["category"] not in ("Exercise", "Medication", "Supplement", "Stress", "Caffeine", "Alcohol", "Diet", "Other"):
            abort(400)
        if any(not isinstance(item[k], str) or not item[k].strip() or len(item[k]) > 100 for k in ("name", "value")):
            abort(400)
    try:
        if items:
            put(day, question, {"items": items}, path=path)
        else:
            delete(day, question, path=path)
    except ValueError:
        abort(400)
    return jsonify(saved=len(items), backup_ok=_backup_after_write(path))


@health_api.route("/ongoing", methods=["GET", "POST"])
# Read or replace the encrypted collection of ongoing lifestyle and medication histories.
def ongoing():
    from favourite_feed.health_ongoing import validate, KEY_DAY, KEY_QUESTION
    from favourite_feed.health_vault import get, put, delete
    path = _vault_path()
    if request.method == "GET":
        return jsonify(items=(get(KEY_DAY, KEY_QUESTION, path=path) or {}).get("items", []))
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or set(payload) != {"items"}:
        abort(400)
    try:
        items = validate(payload["items"])
        if items:
            put(KEY_DAY, KEY_QUESTION, {"items": items}, path=path)
        else:
            delete(KEY_DAY, KEY_QUESTION, path=path)
    except (ValueError, TypeError):
        abort(400)
    return jsonify(saved=len(items), backup_ok=_backup_after_write(path))


@health_api.get("/impact/<day>/<int:window>")
# Compare symptom scores around a selected change date and include nearby recorded changes.
def impact(day, window):
    from datetime import timedelta
    from favourite_feed.health_impact import compare
    from favourite_feed.health_ongoing import KEY_DAY, KEY_QUESTION
    from favourite_feed.health_vault import get
    try:
        change = date.fromisoformat(day)
        if change.isoformat() != day or window not in (7, 14, 30):
            raise ValueError
        start, end = change - timedelta(days=window), change + timedelta(days=window)
    except (ValueError, OverflowError):
        abort(400)
    path = _vault_path()
    items = (get(KEY_DAY, KEY_QUESTION, path=path) or {}).get("items", [])
    events = [{"name": item["name"], **event} for item in items for event in item["history"]
              if start.isoformat() <= event["day"] <= end.isoformat()]
    rows = compare(change, window, date.today(), lambda d: read_diary_offline(d, path=path))
    return jsonify(rows=rows, events=events)


@health_api.route("/exercise/<day>", methods=["GET", "POST"])
# Read or save exercise sessions or an explicit rest day; an empty log removes the record.
def exercise(day):
    from favourite_feed.health_exercise import KEY, validate
    from favourite_feed.health_vault import get, put, delete
    try:
        if date.fromisoformat(day).isoformat() != day:
            raise ValueError
    except ValueError:
        abort(400)
    path = _vault_path()
    if request.method == "GET":
        return jsonify(get(day, KEY, path=path) or {"rest": False, "sessions": []})
    try:
        log = validate(request.get_json(silent=True))
        if log["rest"] or log["sessions"]:
            put(day, KEY, log, path=path)
        else:
            delete(day, KEY, path=path)
    except (ValueError, TypeError):
        abort(400)
    return jsonify(backup_ok=_backup_after_write(path))


def _combined_exercise(day, path):
    from favourite_feed.health_exercise import KEY
    from favourite_feed.health_entries import get_many_validated
    from favourite_feed.health_vault import get
    log = get(day, KEY, path=path)
    if log and (log["rest"] or log["sessions"]):
        return log
    entry = get_many_validated(day, ["Did you exercise today?"], path=path).get("Did you exercise today?", {})
    if entry.get("answer") == "Yes":
        return {"rest": False, "sessions": [{"activity": "Other"}]}
    if entry.get("answer") == "No":
        return {"rest": True, "sessions": []}
    return None


@health_api.get("/exercise-impact/<int:days>/<int:lag>")
# Compare recorded exercise and rest days with symptom outcomes at the selected delay.
def exercise_impact(days, lag):
    from favourite_feed.health_exercise import KEY, compare_exercise
    from favourite_feed.health_vault import get
    if days not in (30, 60, 90) or lag not in (0, 1, 2, 3):
        abort(400)
    path = _vault_path()
    return jsonify(compare_exercise(date.today(), days, lag,
        lambda d: _combined_exercise(d, path),
        lambda d: read_diary_offline(d, path=path)))


@health_api.get("/exercise-recovery/<int:days>/<int:lag>/<mode>")
# Compare symptom outcomes across the selected exercise or recovery grouping.
def exercise_recovery(days, lag, mode):
    from favourite_feed.health_recovery import GROUPS, compare_recovery
    from favourite_feed.health_exercise import KEY
    from favourite_feed.health_vault import get
    symptom = request.args.get("symptom", "Fibromyalgia pain")
    if days not in (30, 60, 90) or lag not in (0, 1, 2, 3) or mode not in GROUPS or QUESTIONS.get(symptom) not in ("severity", "sleep"):
        abort(400)
    path = _vault_path()
    return jsonify(rows=compare_recovery(date.today(), days, lag, mode, symptom,
        lambda d: get(d, KEY, path=path),
        lambda d: read_diary_offline(d, path=path)),
        symptoms=[q for q, kind in QUESTIONS.items() if kind in ("severity", "sleep")])


@health_api.get("/cycle-impact/<int:days>")
# Compare symptom scores across recorded bleeding and cycle-related groups.
def cycle_impact(days):
    from favourite_feed.health_cycle import compare_cycle
    symptom = request.args.get("symptom", "Fibromyalgia pain")
    if days not in (30, 60, 90) or QUESTIONS.get(symptom) not in ("severity", "sleep"):
        abort(400)
    path = _vault_path()
    result = compare_cycle(date.today(), days, symptom, lambda d: read_diary_offline(d, path=path))
    return jsonify(**result, symptoms=[q for q, kind in QUESTIONS.items() if kind in ("severity", "sleep")])


@health_api.get("/report/<int:days>")
# Build a printable report from diary, exercise and ongoing-factor records.
def health_report(days):
    from flask import render_template, make_response
    from favourite_feed.health_report import build_report
    from favourite_feed.health_ongoing import KEY_DAY, KEY_QUESTION
    from favourite_feed.health_exercise import KEY
    from favourite_feed.health_vault import get
    if days not in (30, 90, 180):
        abort(400)
    path = _vault_path()
    items = (get(KEY_DAY, KEY_QUESTION, path=path) or {}).get("items", [])
    report = build_report(date.today(), days, items,
        lambda d: read_diary_offline(d, path=path),
        lambda d: get(d, KEY, path=path))
    response = make_response(render_template("health_report.html", report=report))
    response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    return response


@health_api.get("/review/<int:days>")
# Compare two recent periods of equal length using the review helper.
def period_review(days):
    from favourite_feed.health_review import review
    from favourite_feed.health_ongoing import KEY_DAY, KEY_QUESTION
    from favourite_feed.health_exercise import KEY
    from favourite_feed.health_vault import get
    if days not in (7, 30):
        abort(400)
    path = _vault_path()
    items = (get(KEY_DAY, KEY_QUESTION, path=path) or {}).get("items", [])
    return jsonify(review(date.today(), days, items,
        lambda d: read_diary_offline(d, path=path),
        lambda d: get(d, KEY, path=path)))


@health_api.get("/combined/<int:days>/<int:lag>")
# Compare symptom outcomes across combinations of recorded influencing factors.
def combined_impact(days, lag):
    from favourite_feed.health_combined import compare_combined
    from favourite_feed.health_ongoing import KEY_DAY, KEY_QUESTION
    from favourite_feed.health_exercise import KEY
    from favourite_feed.health_vault import get
    symptom = request.args.get("symptom", "Fibromyalgia pain")
    if days not in (30, 60, 90) or lag not in (0, 1, 2, 3) or QUESTIONS.get(symptom) not in ("severity", "sleep"):
        abort(400)
    path = _vault_path()
    items = (get(KEY_DAY, KEY_QUESTION, path=path) or {}).get("items", [])
    return jsonify(**compare_combined(date.today(), days, lag, symptom, items,
        lambda d: read_diary_offline(d, path=path),
        lambda d: get(d, KEY, path=path)),
        symptoms=[q for q, kind in QUESTIONS.items() if kind in ("severity", "sleep")])


@health_api.get("/personal-insights")
# Generate descriptive personal patterns from saved diary and lifestyle records.
def personal_insights():
    from favourite_feed.health_personal_insights import summarize
    from favourite_feed.health_ongoing import KEY_DAY, KEY_QUESTION
    from favourite_feed.health_exercise import KEY
    from favourite_feed.health_vault import get
    path = _vault_path()
    items = (get(KEY_DAY, KEY_QUESTION, path=path) or {}).get("items", [])
    return jsonify(summarize(date.today(), items,
        lambda d: read_diary_offline(d, path=path),
        lambda d: get(d, KEY, path=path)))


@health_api.get("/session")
# Return the CSRF token for subsequent authorised browser write requests.
def session():
    current = _valid_session()
    return jsonify(csrf=current["csrf"])


@health_api.get("/long-trends/<int:months>")
# Return monthly symptom summaries for the selected time span.
def long_trends(months):
    from favourite_feed.health_long_trends import monthly_trends
    from favourite_feed.health_entries import get_validated
    symptom = request.args.get("symptom", "Fibromyalgia pain")
    if months not in (3, 6, 12) or QUESTIONS.get(symptom) not in ("severity", "sleep"):
        abort(400)
    path = _vault_path()
    return jsonify(rows=monthly_trends(date.today(), months,
        lambda day: get_validated(day, symptom, path=path)),
        symptoms=[q for q, kind in QUESTIONS.items() if kind in ("severity", "sleep")])


@health_api.get("/month/<month>")
# Build calendar summaries and a combined timeline for every date in the requested month.
def read_month(month):
    from favourite_feed.health_vault import get
    from favourite_feed.health_exercise import KEY
    from favourite_feed.health_ongoing import KEY_DAY, KEY_QUESTION, effective
    try:
        first = date.fromisoformat(month + "-01")
        if first.strftime("%Y-%m") != month:
            raise ValueError
    except ValueError:
        abort(400)
    path = _vault_path()
    days, timeline = {}, {}
    items = (get(KEY_DAY, KEY_QUESTION, path=path) or {}).get("items", [])
    for n in range(1, monthrange(first.year, first.month)[1] + 1):
        day = first.replace(day=n).isoformat()
        entries = read_diary_offline(day, path=path)
        if entries:
            days[day] = {"count": len(entries), "severity": {
                e["name"]: e["answer"] for e in entries
                if QUESTIONS[e["name"]] in {"severity", "sleep"}
            }}
        log = get(day, KEY, path=path)
        period = next((e["answer"] for e in entries if e["name"] == "Period / bleeding today"), None)
        changes = [{"name": item["name"], **event} for item in items for event in item["history"] if event["day"] == day]
        daily_exercise = next((e for e in entries if e["name"] == "Did you exercise today?"), None)
        timeline[day] = {"daily_exercise": daily_exercise, "exercise": log, "period": period, "changes": changes}
    # Include the latest effective ongoing-factor event at the beginning of the month.
    baseline = [{"name": item["name"], **event} for item in items
                for event in [effective(item, first.isoformat())] if event is not None]
    return jsonify(days=days, timeline=timeline, baseline=baseline,
                   symptoms=[q for q, kind in QUESTIONS.items() if kind in {"severity", "sleep"}])


@health_api.get("/checkin/<day>")
# Load validated answers for one date and return them in the browser's diary format.
def read_checkin(day):
    try:
        entries = read_diary_offline(day, path=_vault_path())
    except ValueError:
        abort(400)
    return jsonify(day=day, entries=entries)


@health_api.post("/checkin/<day>")
# Validate the JSON submission and save its entries together before attempting a backup.
def save_checkin(day):
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or set(payload) != {"entries"}:
        abort(400)
    try:
        count = save_diary_offline(day, payload["entries"], path=_vault_path())
    except (ValueError, TypeError):
        abort(400)
    return jsonify(saved=count, backup_ok=_backup_after_write(_vault_path()))


@health_api.post("/delete/<day>")
# Delete one explicitly named symptom answer for the requested date, then attempt a backup.
def delete_checkin_entry(day):
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or set(payload) != {"question"}:
        abort(400)
    try:
        deleted = delete_validated(day, payload["question"], path=_vault_path())
    except ValueError:
        abort(400)
    return jsonify(deleted=deleted, backup_ok=_backup_after_write(_vault_path()))


def register_staging_api(app):
    """Registration requires an explicit second switch; never called by default."""
    if os.environ.get("HEALTH_STAGING_STORAGE_ENABLED") != "1":
        return
    app.register_blueprint(health_api)


@health_api.get("/social-patterns/<int:days>/<int:lag>/<factor>")
def social_patterns(days, lag, factor):
    from favourite_feed.health_social_patterns import FACTORS, compare
    symptom = request.args.get("symptom", "Light sensitivity")
    if days not in (30, 60, 90) or lag not in (0, 1, 2, 3) or factor not in FACTORS or QUESTIONS.get(symptom) not in ("severity", "sleep"):
        abort(400)
    path = _vault_path()
    return jsonify(compare(date.today(), days, lag, factor, symptom,
                           lambda d: read_diary_offline(d, path=path)))


@health_api.get("/chart-questions")
def chart_questions():
    return jsonify(questions=QUESTIONS)


@health_api.get("/chart-data")
def chart_series():
    from datetime import timedelta
    from favourite_feed.health_chart_data import chart_data
    from favourite_feed.health_entries import get_many_validated
    names = request.args.getlist("question")
    if not 1 <= len(names) <= 2 or len(set(names)) != len(names) or any(q not in QUESTIONS for q in names):
        abort(400)
    try:
        end = date.fromisoformat(request.args.get("end", date.today().isoformat()))
        start = date.fromisoformat(request.args.get("start", (end - timedelta(days=29)).isoformat()))
    except (ValueError, OverflowError):
        abort(400)
    if not 0 <= (end-start).days < 366 or end > date.today():
        abort(400)
    path = _vault_path()
    rows = chart_data(start, end, names,
        lambda day: get_many_validated(day, names, path=path))
    if request.args.get("overlays") == "1":
        from favourite_feed.health_choice_patterns import DAILY
        from favourite_feed.health_exercise import KEY
        from favourite_feed.health_ongoing import KEY_DAY, KEY_QUESTION
        from favourite_feed.health_vault import get
        items = (get(KEY_DAY, KEY_QUESTION, path=path) or {}).get("items", [])
        # Read each diary date once for the activity lanes, including yesterday's retrospective answers.
        from functools import lru_cache
        @lru_cache(maxsize=2)
        def activity(day):
            return get_many_validated(day, [q for q, shift in DAILY.values()], path=path)
        for row in rows:
            day = date.fromisoformat(row["day"])
            marks = {}
            for label, (question, shift) in DAILY.items():
                recorded = day + timedelta(days=shift)
                if recorded <= date.today():
                    entry = activity(recorded.isoformat()).get(question, {})
                    marks[label] = entry.get("detail") if label == "Daily exercise" and entry.get("answer") == "Yes" else entry.get("answer")
            log = get(row["day"], KEY, path=path)
            marks["Exercise"] = "Rest" if log and log["rest"] else str(sum(s["minutes"] for s in log["sessions"]))+" min" if log and log["sessions"] else None
            marks["Medication / supplement changes"] = "; ".join(item["name"]+" — "+event["status"] for item in items if item["category"] in ("Medication", "Supplement") for event in item["history"] if event["day"] == row["day"]) or None
            row["overlays"] = marks
    return jsonify(rows=rows)


@health_api.get("/choice-patterns/<int:days>/<int:lag>")
def choice_patterns(days, lag):
    from favourite_feed.health_choice_patterns import compare_choices
    from favourite_feed.health_entries import get_many_validated
    from favourite_feed.health_exercise import KEY
    from favourite_feed.health_vault import get
    symptom = request.args.get("symptom", "Fatigue / lacking in energy")
    if days not in (30, 60, 90) or lag not in (0, 1, 2, 3) or QUESTIONS.get(symptom) not in ("severity", "sleep"):
        abort(400)
    path = _vault_path()
    return jsonify(rows=compare_choices(date.today(), days, lag, symptom,
        lambda d: get_many_validated(d, QUESTIONS, path=path),
        lambda d: get(d, KEY, path=path)))


@health_api.get("/refreshed/<int:days>")
def refreshed_mornings(days):
    from datetime import timedelta
    from favourite_feed.health_entries import get_many_validated
    if days not in (30, 90, 180):
        abort(400)
    path = _vault_path()
    today = date.today()
    rows = []
    previous = {}
    for offset in range(days, -1, -1):
        day = today - timedelta(days=offset)
        current = get_many_validated(day.isoformat(), QUESTIONS, path=path)
        if offset != days:
            def answer(source, name):
                return source.get(name, {}).get("answer")
            sleep = current.get("Difficulty sleeping / insomnia", {})
            factors = {
                "Alcohol yesterday": answer(current, "Did you drink alcohol yesterday?"),
                "Socialising yesterday": answer(current, "Did you socialise yesterday?"),
                "Exercise yesterday": answer(previous, "Did you exercise today?"),
                "Exercise type yesterday": previous.get("Did you exercise today?", {}).get("detail"),
                "Work yesterday": answer(previous, "Did you work today?"),
                "Nap yesterday": answer(previous, "Did you have a nap today?"),
                "Stress yesterday": answer(previous, "Stress levels"),
                "Outdoor time yesterday": answer(previous, "Time spent outdoors"),
                "Insomnia (morning diary)": sleep.get("answer"),
                "Sleep hours (morning diary)": sleep.get("hours"),
                "Bleeding yesterday": answer(previous, "Period / bleeding today"),
            }
            rows.append({"day": day.isoformat(), "refreshed": answer(current, "Did you wake up refreshed?"), "factors": factors})
        previous = current
    return jsonify(rows=rows)


@health_api.get("/wellbeing/<int:days>")
def wellbeing_patterns(days):
    from favourite_feed.health_wellbeing import compare_wellbeing
    from favourite_feed.health_entries import get_many_validated
    if days not in (30, 90, 180):
        abort(400)
    path = _vault_path()
    from favourite_feed.health_ongoing import KEY_DAY, KEY_QUESTION
    from favourite_feed.health_vault import get
    from datetime import timedelta
    today = date.today()
    experiment = None
    if request.args.get("experiment_start"):
        try:
            start = date.fromisoformat(request.args["experiment_start"])
            length = int(request.args.get("experiment_length", "14"))
            if length not in (7, 14, 30) or not today-timedelta(days=days-length)<=start<=today:
                abort(400)
            experiment = (start, length)
        except ValueError:
            abort(400)
    ongoing = (get(KEY_DAY, KEY_QUESTION, path=path) or {}).get("items", [])
    def read_wellbeing_day(d):
        from favourite_feed.health_exercise import KEY
        answers = get_many_validated(d, QUESTIONS, path=path)
        log = get(d, KEY, path=path)
        if log and (log["rest"] or log["sessions"]):
            old = answers.get("Did you exercise today?", {})
            if log["rest"]:
                answers["Did you exercise today?"] = {"answer": "No"}
            else:
                answers["Did you exercise today?"] = {"answer": "Yes",
                    "detail": old.get("detail", "") if old.get("answer") == "Yes" else ""}
        return answers
    from functools import lru_cache
    from statistics import mean
    read_wellbeing_day = lru_cache(maxsize=None)(read_wellbeing_day)
    metrics = []
    scales = {"severity": {"None":0,"Mild":1,"Moderate":2,"Severe":3},
              "sleep": {"None":0,"Mild":1,"Moderate":2,"Severe":3},
              "mood": {"Very low":0,"Low":1,"Neutral":2,"Good":3,"Very good":4},
              "connection": {"Not at all":0,"Slightly":1,"Moderately":2,"Very":3}}
    for q, kind in QUESTIONS.items():
        scale = scales.get(kind)
        if q == "Did you wake up refreshed?":
            scale = {"Yes":100,"No":0}
        if scale is None:
            continue
        buckets = {}
        for i in range(days-1,-1,-1):
            d = today-timedelta(days=i)
            value = scale.get(read_wellbeing_day(d.isoformat()).get(q,{}).get("answer"))
            if value is not None:
                buckets.setdefault(d.strftime("%Y-%m"),[]).append(value)
        values = [v for b in buckets.values() for v in b]
        metrics.append({"question":q,"n":len(values),"mean":round(mean(values),2) if values else None,
                        "max":max(scale.values()),"lower_better":kind in ("severity","sleep"),
                        "months":[{"month":m,"value":round(mean(v),2),"n":len(v)} for m,v in buckets.items()]})
    return jsonify(rows=compare_wellbeing(today, days,
        read_wellbeing_day, ongoing, experiment), metrics=metrics)
