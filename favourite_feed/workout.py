"""Personal arm workout log, stored separately from gemstone data."""
import math
from datetime import datetime
from zoneinfo import ZoneInfo
from flask import render_template, request, redirect, url_for, abort
from favourite_feed.database import connect_database

EXERCISES = [
    ("Palms-up wrist curl", "Forearms", "Rest forearms on thighs, palms upward. Bend wrists slowly and lower with control."),
    ("Palms-down wrist curl", "Forearms", "Support forearms on thighs, palms downward. Lift and lower through the wrists."),
    ("Bicep curls", "Biceps", "Keep elbows near your sides and curl toward shoulders without swinging."),
    ("Concentration curls", "Biceps", "Seated, brace one elbow against the inner thigh. Curl slowly; repeat on the other side."),
    ("Triceps kickback", "Triceps", "Hinge forward, upper arms close to torso. Straighten elbows behind you, then return."),
    ("Overhead extension", "Triceps", "Hold one dumbbell with both hands overhead. Bend elbows to lower behind the head, then extend."),
    ("Lateral raise", "Shoulders", "With softly bent elbows, lift arms out to shoulder height, then lower slowly."),
    ("Dumbbell front raise", "Shoulders", "Lift weights in front to shoulder height without swinging, then lower."),
    ("Military press", "Shoulders", "Begin with weights near shoulders. Press overhead without locking elbows, then lower."),
    ("Chest press", "Chest and triceps", "Lie on a stable bench or floor. Press weights above chest, then lower with control."),
]

def workout():
    with connect_database() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS arm_workout_log (
            day TEXT NOT NULL, exercise INTEGER NOT NULL, weight REAL NOT NULL,
            sets INTEGER NOT NULL, reps INTEGER NOT NULL,
            done INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(day, exercise))""")
        today = datetime.now(ZoneInfo("Europe/London")).date().isoformat()
        if request.method == "POST":
            try:
                exercise = int(request.form["exercise"])
                weight = float(request.form["weight"])
                sets = int(request.form["sets"])
                reps = int(request.form["reps"])
                done = int(request.form.get("done", "0"))
                if not (0 <= exercise < len(EXERCISES) and math.isfinite(weight)
                        and 0 <= weight <= 500 and 1 <= sets <= 100
                        and 1 <= reps <= 1000 and done in (0, 1)):
                    raise ValueError()
            except (ValueError, KeyError):
                abort(400)
            conn.execute("""INSERT OR REPLACE INTO arm_workout_log
                (day, exercise, weight, sets, reps, done) VALUES (?, ?, ?, ?, ?, ?)""",
                (today, exercise, weight, sets, reps, done))
            return redirect(url_for("workout"), code=303)
        rows = conn.execute("SELECT * FROM arm_workout_log ORDER BY day DESC, exercise").fetchall()
        current = {r["exercise"]: r for r in rows if r["day"] == today}
        previous = {}
        for r in rows:
            if r["day"] < today and r["done"]:
                previous.setdefault(r["exercise"], r)
        history = [r for r in rows if r["done"] and r["day"] < today][:300]
    active = next((i for i in range(len(EXERCISES)) if not (i in current and current[i]["done"])), None)
    return render_template("workout.html", exercises=EXERCISES, current=current,
                           previous=previous, history=history, active=active, today=today)
