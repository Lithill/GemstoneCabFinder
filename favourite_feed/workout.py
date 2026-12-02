"""Personal arm workout log, stored separately from gemstone data."""
import math
import json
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
    ("Pull-ups", "Back and biceps", "Grip a secure bar overhand, hands about shoulder-width apart. Pull your chin toward the bar without swinging, then lower under control."),
    ("Scapular pull-ups", "Shoulder blade control", "Hang from a secure bar with straight elbows. Draw your shoulder blades down to lift your body slightly, then return slowly without bending your elbows."),
    ("Dip support hold", "Triceps and shoulder stability", "Support yourself on secure parallel bars with straight arms and shoulders away from your ears. Keep your body steady, breathe normally and step down safely before losing control."),
    ("Dumbbell skull crushers", "Triceps", "Lie on a stable bench with dumbbells above your shoulders. Bend your elbows to lower the weights beside your head, then extend with control."),
    ("Suspension row (straps)", "Back and biceps", "Use securely anchored suspension straps. Lean back with feet planted and body straight, pull your chest toward your hands, then lower slowly. Move your feet to adjust difficulty."),
]

IMAGES = ["https://i0.wp.com/post.healthline.com/wp-content/uploads/2020/06/400x400_Forearm-Exercises_to_Do_at_the_Gym_or_at_Home_Palms_Up_Wrist_Curl.gif?h=840&w=1155","https://i0.wp.com/post.healthline.com/wp-content/uploads/2020/06/400x400_Forearm-Exercises_to_Do_at_the_Gym_or_at_Home_Palms_Down_Wrist_Curl.gif?h=840&w=1155","https://i0.wp.com/post.healthline.com/wp-content/uploads/2020/06/400x400_Cardio_and_Weights_to_Tone_Underarms_Bicep_Curl-2.gif?h=840&w=1155","https://media.post.rvohealth.io/wp-content/uploads/2025/05/400x400_Arm_Workouts_with_Dumbbells_Concentration_Curl-.gif","https://i0.wp.com/post.healthline.com/wp-content/uploads/2020/06/400x400_8_Pushups_and_Other_Moves_to_Work_Your_Triceps_Dumbbell_Triceps_Kickback.gif?h=840&w=1155","https://i0.wp.com/post.healthline.com/wp-content/uploads/2020/06/400x400_Cardio_and_Weights_to_Tone_Underarms_Triceps_Press.gif?h=840&w=1155","https://i0.wp.com/post.healthline.com/wp-content/uploads/2020/06/400x400_How_to_do_Zac_Efrons_Baywatch_Workout_Dumbbell_Lateral_Raise.gif?h=840&w=1155","https://i0.wp.com/post.healthline.com/wp-content/uploads/2020/06/400x400_Great_Upper_Body_Exercises_for_Women_Dumbbell_Front_Raise.gif?h=840&w=1155","https://i0.wp.com/post.healthline.com/wp-content/uploads/2020/05/400x400_Try_This_5_Free_Weight_Exercises_to_Consider_and_Why_You_Should_Overhead_Shoulder_Press.gif?h=840&w=1155","https://i0.wp.com/post.healthline.com/wp-content/uploads/2020/06/400x400_How_to_do_Zac_Efrons_Baywatch_Workout_Floor_Dumbbell_Chest_Press.gif?h=840&w=1155"]

IMAGES += [
    "https://upload.wikimedia.org/wikipedia/commons/4/40/Pullup.gif",
    "https://firebasestorage.googleapis.com/v0/b/personalfinanceai-cursor.appspot.com/o/trainai%2Fcreator-media%2F2026-10-07%2Ftrainai-scapular-pull-up-d8b34a701dfb497f.png?alt=media&token=9edaa8f7-cea4-491b-bc38-e0d8385c7c42",
    "https://app.kysero.io/storage/exercises/thumbnails/dip-support-hold.webp",
]
IMAGES += ["https://media.self.com/photos/5c5b0a666d4df23c08928479/master/w_1024%2Cc_limit/skull-crusher-Rachel_042.gif", "https://recreation.truman.edu/files/2019/03/pull-to-chest.gif"]
HOLD_EXERCISE = 12
EXERCISE_ORDER = [*range(10), 13, 10, 11, 14, 12]

def workout():
    with connect_database() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS arm_workout_log (
            day TEXT NOT NULL, exercise INTEGER NOT NULL, weight REAL NOT NULL,
            sets INTEGER NOT NULL, reps INTEGER NOT NULL,
            done INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(day, exercise))""")
        if "completed_sets" not in {r[1] for r in conn.execute("PRAGMA table_info(arm_workout_log)")}:
            conn.execute("ALTER TABLE arm_workout_log ADD COLUMN completed_sets TEXT NOT NULL DEFAULT '[]'")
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
            try:
                checked = sorted(set(int(v) for v in request.form.getlist("completed_set")))
                if any(v < 1 or v > sets for v in checked):
                    raise ValueError()
            except ValueError:
                abort(400)
            if done:
                checked = list(range(1, sets + 1))
            done = int(len(checked) == sets)
            conn.execute("""INSERT OR REPLACE INTO arm_workout_log
                (day, exercise, weight, sets, reps, done, completed_sets) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (today, exercise, weight, sets, reps, done, json.dumps(checked)))
            return redirect(url_for("workout"), code=303)
        rows = conn.execute("SELECT * FROM arm_workout_log ORDER BY day DESC, exercise").fetchall()
        current = {r["exercise"]: r for r in rows if r["day"] == today}
        previous = {}
        for r in rows:
            if r["day"] < today and (r["done"] or (r["exercise"] == HOLD_EXERCISE and json.loads(r["completed_sets"]))):
                previous.setdefault(r["exercise"], r)
        history = [r for r in rows if r["day"] < today and (r["done"] or (r["exercise"] == HOLD_EXERCISE and json.loads(r["completed_sets"])))][:300]
    active = next((i for i in EXERCISE_ORDER if not (i in current and current[i]["done"])), None)
    return render_template("workout.html", exercises=EXERCISES, current=current,
                           previous=previous, history=history, active=active, today=today,
                           images=IMAGES, exercise_order=EXERCISE_ORDER, hold_exercise=HOLD_EXERCISE, checked={i: list(range(1,r["sets"]+1)) if r["done"] else json.loads(r["completed_sets"]) for i,r in current.items()})
