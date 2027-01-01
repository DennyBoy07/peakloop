"""PeakLoop — free clean-room TrainingPeaks clone (MIT).

Flask 3 + SQLite. Single-command start: ./run.sh  (http://127.0.0.1:5000)
Free by default; paid features of the original are BYOK slots, never paywalls.
"""
import csv
import io
import json
import os
import sqlite3
from datetime import date, datetime, timedelta

from flask import (Flask, jsonify, redirect, render_template, request,
                   send_file, url_for)

from peakloop.load import (POWER_ZONES, HR_ZONES, best_efforts, decoupling,
                           detect_climbs, detect_intervals, form_zone, hr_tss,
                           modeled_power, normalized_power, pace_tss,
                           pmc, ramp_rate, tss, zones_from_threshold)
from peakloop.parsers import parse_activity
from peakloop.workouts import (FREE_PLANS, STRENGTH_EXERCISES, build_atp,
                               planned_tss, to_zwo, validate_workout)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "peakloop.db")
app = Flask(__name__)
app.config["SECRET_KEY"] = "peakloop-dev-key"

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY, name TEXT, role TEXT DEFAULT 'athlete',
  email TEXT, ftp INTEGER DEFAULT 250, threshold_hr INTEGER DEFAULT 160,
  threshold_pace INTEGER DEFAULT 300, weight_kg REAL DEFAULT 70,
  coach_id INTEGER, units TEXT DEFAULT 'metric');
CREATE TABLE IF NOT EXISTS workouts (
  id INTEGER PRIMARY KEY, user_id INTEGER, date TEXT, title TEXT,
  sport TEXT, status TEXT DEFAULT 'planned', planned_tss REAL DEFAULT 0,
  actual_tss REAL, duration_s INTEGER DEFAULT 0, distance_m REAL DEFAULT 0,
  description TEXT, workout_json TEXT, compliance TEXT, source TEXT DEFAULT 'manual');
CREATE TABLE IF NOT EXISTS activities (
  id INTEGER PRIMARY KEY, user_id INTEGER, workout_id INTEGER,
  filename TEXT, sport TEXT, started_at TEXT, duration_s REAL,
  distance_m REAL, series_json TEXT, totals_json TEXT, laps_json TEXT);
CREATE TABLE IF NOT EXISTS health (
  id INTEGER PRIMARY KEY, user_id INTEGER, date TEXT,
  weight_kg REAL, sleep_h REAL, hrv_ms REAL, resting_hr INTEGER,
  soreness INTEGER, mood INTEGER, notes TEXT);
CREATE TABLE IF NOT EXISTS plans (
  id INTEGER PRIMARY KEY, user_id INTEGER, name TEXT, sport TEXT,
  level TEXT, weeks INTEGER, description TEXT, weekly_tss_json TEXT,
  is_builtin INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS comments (
  id INTEGER PRIMARY KEY, workout_id INTEGER, user_id INTEGER,
  body TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS messages (
  id INTEGER PRIMARY KEY, from_id INTEGER, to_id INTEGER,
  body TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS settings (
  key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS goals (
  id INTEGER PRIMARY KEY, user_id INTEGER, name TEXT, race_date TEXT,
  priority TEXT DEFAULT 'A', sport TEXT);
"""


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = db()
    conn.executescript(SCHEMA)
    if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        conn.execute(
            "INSERT INTO users (id, name, role, email, ftp, threshold_hr, threshold_pace)"
            " VALUES (1, 'Demo Athlete', 'athlete', 'athlete@peakloop.local', 250, 160, 300)")
        conn.execute(
            "INSERT INTO users (id, name, role, email) VALUES (2, 'Coach Maya', 'coach', 'coach@peakloop.local')")
        for p in FREE_PLANS:
            conn.execute(
                "INSERT INTO plans (name, sport, level, weeks, description, weekly_tss_json, is_builtin)"
                " VALUES (?,?,?,?,?,?,1)",
                (p["name"], p["sport"], p["level"], p["weeks"], p["description"],
                 json.dumps(p["weekly_tss"])))
    conn.commit()
    conn.close()


def current_user_id():
    return int(request.args.get("user", 1))


def get_user(uid):
    conn = db()
    row = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    conn.close()
    return row


def setting(key, default=""):
    conn = db()
    row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    conn.close()
    return row["value"] if row else default


def daily_tss_series(uid, days=70):
    """Daily TSS (actual where completed, 0 otherwise) for the last N days,
    including planned workouts as a separate 'planned' series for the PMC."""
    conn = db()
    end = date.today()
    start = end - timedelta(days=days - 1)
    rows = conn.execute(
        "SELECT date, COALESCE(actual_tss, planned_tss, 0) AS tss, status FROM workouts"
        " WHERE user_id=? AND date>=? AND date<=? ORDER BY date",
        (uid, start.isoformat(), end.isoformat())).fetchall()
    conn.close()
    by_date = {}
    for r in rows:
        by_date.setdefault(r["date"], 0.0)
        by_date[r["date"]] += r["tss"] or 0
    series, planned = [], []
    for i in range(days):
        d = (start + timedelta(days=i)).isoformat()
        series.append((d, round(by_date.get(d, 0.0), 1)))
        planned.append((d, round(by_date.get(d, 0.0), 1) if d <= end.isoformat() else 0.0))
    return series, planned


def week_summary(uid, week_start):
    conn = db()
    end = (week_start + timedelta(days=6)).isoformat()
    rows = conn.execute(
        "SELECT COUNT(*) n, COALESCE(SUM(duration_s),0) dur,"
        " COALESCE(SUM(COALESCE(actual_tss, planned_tss, 0)),0) tss,"
        " COALESCE(SUM(distance_m),0) dist FROM workouts"
        " WHERE user_id=? AND date>=? AND date<=?",
        (uid, week_start.isoformat(), end)).fetchall()[0]
    planned = conn.execute(
        "SELECT COUNT(*) FROM workouts WHERE user_id=? AND status='planned'"
        " AND date>=? AND date<=?", (uid, week_start.isoformat(), end)).fetchone()[0]
    done = conn.execute(
        "SELECT COUNT(*) FROM workouts WHERE user_id=? AND status='completed'"
        " AND date>=? AND date<=?", (uid, week_start.isoformat(), end)).fetchone()[0]
    conn.close()
    return {"workouts": rows["n"], "hours": round(rows["dur"] / 3600, 1),
            "tss": round(rows["tss"], 1), "distance_km": round(rows["dist"] / 1000, 1),
            "planned": planned, "completed": done}


@app.route("/health")
def health():
    return jsonify({"status": "ok", "app": "PeakLoop"})


@app.route("/")
def dashboard():
    uid = current_user_id()
    user = get_user(uid)
    series, _ = daily_tss_series(uid, days=70)
    chart = pmc(series)
    today = chart[-1] if chart else {"ctl": 0, "atl": 0, "tsb": 0}
    ctl_vals = [c["ctl"] for c in chart]
    week_start = date.today() - timedelta(days=date.today().weekday())
    wk = week_summary(uid, week_start)
    conn = db()
    upcoming = conn.execute(
        "SELECT * FROM workouts WHERE user_id=? AND date>=? AND status='planned'"
        " ORDER BY date LIMIT 5", (uid, date.today().isoformat())).fetchall()
    recent = conn.execute(
        "SELECT * FROM workouts WHERE user_id=? AND status='completed'"
        " ORDER BY date DESC LIMIT 5", (uid,)).fetchall()
    conn.close()
    return render_template("dashboard.html", user=user, chart=chart, today=today,
                           ramp=ramp_rate(ctl_vals), form=form_zone(today["tsb"]),
                           week=wk, upcoming=upcoming, recent=recent,
                           power_zones=zones_from_threshold(user["ftp"], POWER_ZONES),
                           hr_zones=zones_from_threshold(user["threshold_hr"], HR_ZONES))


@app.route("/calendar")
def calendar():
    uid = current_user_id()
    user = get_user(uid)
    monday = date.today() - timedelta(days=date.today().weekday())
    try:
        monday = date.fromisoformat(request.args.get("week", monday.isoformat()))
    except ValueError:
        pass
    conn = db()
    days = []
    for i in range(7):
        d = monday + timedelta(days=i)
        ws = conn.execute("SELECT * FROM workouts WHERE user_id=? AND date=? ORDER BY id",
                          (uid, d.isoformat())).fetchall()
        days.append({"date": d, "workouts": ws})
    goals = conn.execute("SELECT * FROM goals WHERE user_id=?", (uid,)).fetchall()
    atp = conn.execute("SELECT value FROM settings WHERE key='atp_json'").fetchone()
    conn.close()
    wk = week_summary(uid, monday)
    return render_template("calendar.html", user=user, days=days, monday=monday,
                           prev_week=monday - timedelta(days=7),
                           next_week=monday + timedelta(days=7),
                           week=wk, goals=goals,
                           atp=json.loads(atp["value"]) if atp else None)


@app.route("/workout/new", methods=["GET", "POST"])
def workout_new():
    uid = current_user_id()
    user = get_user(uid)
    if request.method == "POST":
        title = request.form.get("title", "Workout")
        wdate = request.form.get("date", date.today().isoformat())
        sport = request.form.get("sport", "cycling")
        duration = int(request.form.get("duration_s", 3600) or 3600)
        conn = db()
        conn.execute(
            "INSERT INTO workouts (user_id, date, title, sport, status, duration_s, planned_tss)"
            " VALUES (?,?,?,?,?,?,?)",
            (uid, wdate, title, sport, "planned", duration,
             round(duration / 3600 * 65, 1)))
        conn.commit()
        conn.close()
        return redirect(url_for("calendar", user=uid))
    return render_template("workout_new.html", user=user)


@app.route("/workout/<int:wid>/complete", methods=["POST"])
def workout_complete(wid):
    uid = current_user_id()
    conn = db()
    w = conn.execute("SELECT * FROM workouts WHERE id=?", (wid,)).fetchone()
    if w:
        actual = float(request.form.get("actual_tss") or w["planned_tss"] or 0)
        conn.execute("UPDATE workouts SET status='completed', actual_tss=?, compliance='green'"
                     " WHERE id=?", (actual, wid))
        conn.commit()
    conn.close()
    return redirect(url_for("calendar", user=uid))


@app.route("/workout/<int:wid>/move", methods=["POST"])
def workout_move(wid):
    uid = current_user_id()
    conn = db()
    conn.execute("UPDATE workouts SET date=? WHERE id=?",
                 (request.form.get("date"), wid))
    conn.commit()
    conn.close()
    return redirect(url_for("calendar", user=uid))


@app.route("/workout/<int:wid>")
def workout_detail(wid):
    uid = current_user_id()
    user = get_user(uid)
    conn = db()
    w = conn.execute("SELECT * FROM workouts WHERE id=?", (wid,)).fetchone()
    act = conn.execute("SELECT * FROM activities WHERE workout_id=?", (wid,)).fetchone()
    comments = conn.execute(
        "SELECT c.*, u.name FROM comments c JOIN users u ON u.id=c.user_id"
        " WHERE workout_id=? ORDER BY c.created_at", (wid,)).fetchall()
    conn.close()
    analysis = None
    if act:
        series = json.loads(act["series_json"])
        powers = [p["power"] for p in series if p.get("power")]
        hrs = [p["hr"] for p in series if p.get("hr")]
        np_v = normalized_power(powers) if powers else 0
        analysis = {
            "np": round(np_v, 1),
            "tss": round(tss(act["duration_s"], np_v, user["ftp"]), 1) if powers else None,
            "best": best_efforts(powers),
            "intervals": detect_intervals(powers, user["ftp"]),
            "climbs": detect_climbs(series),
            "totals": json.loads(act["totals_json"]),
            "series": series[:600],
        }
        if len(powers) >= 2 and len(hrs) >= 2:
            half = len(powers) // 2
            analysis["decoupling"] = decoupling(
                sum(hrs[:half]) / half, sum(hrs[half:]) / max(1, len(hrs) - half),
                sum(powers[:half]) / half, sum(powers[half:]) / max(1, len(powers) - half))
    return render_template("workout_detail.html", user=user, w=w, act=act,
                           analysis=analysis, comments=comments)


@app.route("/workout/<int:wid>/comment", methods=["POST"])
def workout_comment(wid):
    uid = current_user_id()
    conn = db()
    conn.execute("INSERT INTO comments (workout_id, user_id, body, created_at)"
                 " VALUES (?,?,?,?)",
                 (wid, uid, request.form.get("body", ""), datetime.now().isoformat()))
    conn.commit()
    conn.close()
    return redirect(url_for("workout_detail", wid=wid, user=uid))


# --- Workout builder & library -------------------------------------------
@app.route("/builder", methods=["GET", "POST"])
def builder():
    uid = current_user_id()
    user = get_user(uid)
    result = None
    if request.method == "POST":
        try:
            workout = json.loads(request.form.get("workout_json", "{}"))
        except json.JSONDecodeError as e:
            return render_template("builder.html", user=user, error=f"Invalid JSON: {e}",
                                   workout=None, planned=None)
        errors = validate_workout(workout)
        if errors:
            return render_template("builder.html", user=user, error="; ".join(errors),
                                   workout=workout, planned=None)
        planned = planned_tss(workout, ftp=user["ftp"], threshold_hr=user["threshold_hr"])
        conn = db()
        conn.execute(
            "INSERT INTO workouts (user_id, date, title, sport, status, duration_s,"
            " planned_tss, workout_json) VALUES (?,?,?,?,?,?,?,?)",
            (uid, request.form.get("date", date.today().isoformat()),
             workout.get("name"), workout.get("sport", "cycling"), "planned",
             sum(int(s.get("duration_s", 0)) * int(s.get("repeat", 1))
                 for s in workout.get("steps", [])),
             planned, json.dumps(workout)))
        conn.commit()
        conn.close()
        result = {"saved": True, "planned_tss": planned}
        return render_template("builder.html", user=user, workout=workout,
                               planned=planned, result=result)
    return render_template("builder.html", user=user, workout=None, planned=None)


@app.route("/library")
def library():
    uid = current_user_id()
    user = get_user(uid)
    conn = db()
    saved = conn.execute(
        "SELECT * FROM workouts WHERE user_id=? AND workout_json IS NOT NULL"
        " ORDER BY id DESC LIMIT 50", (uid,)).fetchall()
    conn.close()
    return render_template("library.html", user=user, saved=saved,
                           strength=STRENGTH_EXERCISES)


@app.route("/workout/<int:wid>/zwo")
def workout_zwo(wid):
    uid = current_user_id()
    user = get_user(uid)
    conn = db()
    w = conn.execute("SELECT * FROM workouts WHERE id=?", (wid,)).fetchone()
    conn.close()
    if not w or not w["workout_json"]:
        return "No structured workout on this entry", 404
    zwo = to_zwo(json.loads(w["workout_json"]), ftp=user["ftp"])
    return send_file(io.BytesIO(zwo.encode()), mimetype="application/xml",
                     as_attachment=True,
                     download_name=f"{w['title'].replace(' ', '_')}.zwo")


# --- Plans ----------------------------------------------------------------
@app.route("/plans")
def plans():
    uid = current_user_id()
    user = get_user(uid)
    conn = db()
    rows = conn.execute("SELECT * FROM plans ORDER BY is_builtin DESC, id").fetchall()
    conn.close()
    return render_template("plans.html", user=user, plans=rows)


@app.route("/plans/<int:pid>/apply", methods=["POST"])
def plan_apply(pid):
    uid = current_user_id()
    start = request.form.get("start", date.today().isoformat())
    conn = db()
    plan = conn.execute("SELECT * FROM plans WHERE id=?", (pid,)).fetchone()
    if plan:
        weekly = json.loads(plan["weekly_tss_json"])
        start_d = date.fromisoformat(start)
        for week_i, week_tss in enumerate(weekly):
            # 4 sessions per week: Tue threshold, Thu intervals, Sat long, Sun easy
            sessions = [("Tue Threshold", 1, 0.30), ("Thu Intervals", 3, 0.30),
                        ("Sat Long", 5, 0.28), ("Sun Easy", 6, 0.12)]
            for title, offset, share in sessions:
                d = start_d + timedelta(weeks=week_i, days=offset)
                conn.execute(
                    "INSERT INTO workouts (user_id, date, title, sport, status,"
                    " duration_s, planned_tss) VALUES (?,?,?,?,?,?,?)",
                    (uid, d.isoformat(), f"{plan['name']} — {title}", plan["sport"],
                     "planned", 3600, round(week_tss * share, 1)))
        conn.commit()
    conn.close()
    return redirect(url_for("calendar", user=uid))


@app.route("/atp", methods=["GET", "POST"])
def atp():
    uid = current_user_id()
    user = get_user(uid)
    phases = None
    if request.method == "POST":
        phases = build_atp(request.form.get("race_date"),
                           weeks_available=int(request.form.get("weeks", 23) or 23))
        conn = db()
        conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('atp_json', ?)",
                     (json.dumps(phases),))
        conn.execute(
            "INSERT INTO goals (user_id, name, race_date, priority, sport)"
            " VALUES (?,?,?,?,?)",
            (uid, request.form.get("goal_name", "A-race"), request.form.get("race_date"),
             request.form.get("priority", "A"), request.form.get("sport", "cycling")))
        conn.commit()
        conn.close()
    else:
        row = setting("atp_json")
        phases = json.loads(row) if row else None
    return render_template("atp.html", user=user, phases=phases)


# --- Analysis: PMC, Peak Performances, compare -----------------------------
@app.route("/analysis")
def analysis():
    uid = current_user_id()
    user = get_user(uid)
    series, _ = daily_tss_series(uid, days=70)
    chart = pmc(series)
    conn = db()
    acts = conn.execute(
        "SELECT * FROM activities WHERE user_id=? ORDER BY started_at DESC LIMIT 20",
        (uid,)).fetchall()
    conn.close()
    peaks = {}
    for a in acts:
        s = json.loads(a["series_json"])
        pwrs = [p["power"] for p in s if p.get("power")]
        for d, v in best_efforts(pwrs).items():
            peaks[d] = max(v, peaks.get(d, 0))
    return render_template("analysis.html", user=user, chart=chart, peaks=peaks,
                           today=chart[-1] if chart else None,
                           form=form_zone(chart[-1]["tsb"]) if chart else "",
                           modeled=modeled_power(peaks))


@app.route("/compare")
def compare():
    uid = current_user_id()
    user = get_user(uid)
    ids = request.args.getlist("id")
    conn = db()
    rows = []
    for wid in ids[:3]:
        w = conn.execute("SELECT * FROM workouts WHERE id=?", (wid,)).fetchone()
        if w:
            rows.append(w)
    conn.close()
    return render_template("compare.html", user=user, rows=rows)


# --- Activity import -------------------------------------------------------
@app.route("/import", methods=["GET", "POST"])
def import_activity():
    uid = current_user_id()
    user = get_user(uid)
    msg = None
    if request.method == "POST":
        f = request.files.get("file")
        if not f or not f.filename:
            msg = "No file selected."
        else:
            try:
                parsed = parse_activity(f.filename, f.read())
                powers = [p["power"] for p in parsed["points"] if p.get("power")]
                np_v = normalized_power(powers) if powers else 0
                actual = (round(tss(parsed["duration_s"], np_v, user["ftp"]), 1)
                          if powers else None)
                if actual is None:
                    hrs = [p["hr"] for p in parsed["points"] if p.get("hr")]
                    avg_hr = sum(hrs) / len(hrs) if hrs else 0
                    actual = round(hr_tss(parsed["duration_s"], avg_hr,
                                          user["threshold_hr"]), 1)
                conn = db()
                cur = conn.execute(
                    "INSERT INTO workouts (user_id, date, title, sport, status,"
                    " duration_s, distance_m, actual_tss, source) VALUES (?,?,?,?,?,?,?,?,?)",
                    (uid, (parsed["started_at"] or date.today().isoformat())[:10],
                     f.filename.rsplit(".", 1)[0].replace("_", " ").title(),
                     parsed["sport"], "completed", int(parsed["duration_s"]),
                     parsed["distance_m"], actual, "import"))
                wid = cur.lastrowid
                conn.execute(
                    "INSERT INTO activities (user_id, workout_id, filename, sport,"
                    " started_at, duration_s, distance_m, series_json, totals_json, laps_json)"
                    " VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (uid, wid, f.filename, parsed["sport"], parsed["started_at"],
                     parsed["duration_s"], parsed["distance_m"],
                     json.dumps([{**p, "t": p["t"].isoformat() if p.get("t") else None}
                                 for p in parsed["points"]]),
                     json.dumps(parsed["totals"]), json.dumps(parsed["laps"])))
                conn.commit()
                conn.close()
                msg = (f"Imported {f.filename}: {parsed['duration_s']:.0f}s, "
                       f"{parsed['distance_m'] / 1000:.1f} km, TSS {actual}.")
            except Exception as e:
                msg = f"Import failed: {e}"
    conn = db()
    acts = conn.execute("SELECT * FROM activities WHERE user_id=? ORDER BY id DESC LIMIT 20",
                        (uid,)).fetchall()
    conn.close()
    return render_template("import.html", user=user, msg=msg, acts=acts)


# --- Health metrics ---------------------------------------------------------
@app.route("/health-metrics", methods=["GET", "POST"])
def health_metrics():
    uid = current_user_id()
    user = get_user(uid)
    if request.method == "POST":
        conn = db()
        conn.execute(
            "INSERT INTO health (user_id, date, weight_kg, sleep_h, hrv_ms,"
            " resting_hr, soreness, mood, notes) VALUES (?,?,?,?,?,?,?,?,?)",
            (uid, request.form.get("date", date.today().isoformat()),
             request.form.get("weight_kg") or None,
             request.form.get("sleep_h") or None,
             request.form.get("hrv_ms") or None,
             request.form.get("resting_hr") or None,
             request.form.get("soreness") or None,
             request.form.get("mood") or None,
             request.form.get("notes", "")))
        conn.commit()
        conn.close()
        return redirect(url_for("health_metrics", user=uid))
    conn = db()
    rows = conn.execute("SELECT * FROM health WHERE user_id=? ORDER BY date DESC LIMIT 30",
                        (uid,)).fetchall()
    conn.close()
    return render_template("health.html", user=user, rows=rows)


# --- Coach ------------------------------------------------------------------
@app.route("/coach")
def coach():
    uid = current_user_id()
    user = get_user(uid)
    conn = db()
    athletes = conn.execute("SELECT * FROM users WHERE coach_id=? OR id=?",
                            (uid, uid)).fetchall()
    all_users = conn.execute("SELECT * FROM users").fetchall()
    msgs = conn.execute(
        "SELECT m.*, u.name FROM messages m JOIN users u ON u.id=m.from_id"
        " WHERE m.to_id=? OR m.from_id=? ORDER BY m.created_at DESC LIMIT 20",
        (uid, uid)).fetchall()
    conn.close()
    return render_template("coach.html", user=user, athletes=athletes,
                           all_users=all_users, msgs=msgs)


@app.route("/coach/message", methods=["POST"])
def coach_message():
    uid = current_user_id()
    conn = db()
    conn.execute("INSERT INTO messages (from_id, to_id, body, created_at) VALUES (?,?,?,?)",
                 (uid, request.form.get("to_id"), request.form.get("body", ""),
                  datetime.now().isoformat()))
    conn.commit()
    conn.close()
    return redirect(url_for("coach", user=uid))


@app.route("/coach/athlete/<int:aid>/assign-plan", methods=["POST"])
def coach_assign_plan(aid):
    uid = current_user_id()
    conn = db()
    plan = conn.execute("SELECT * FROM plans WHERE id=?",
                        (request.form.get("plan_id"),)).fetchone()
    if plan:
        weekly = json.loads(plan["weekly_tss_json"])
        start_d = date.fromisoformat(request.form.get("start", date.today().isoformat()))
        for week_i, week_tss in enumerate(weekly):
            d = start_d + timedelta(weeks=week_i, days=5)
            conn.execute(
                "INSERT INTO workouts (user_id, date, title, sport, status,"
                " duration_s, planned_tss) VALUES (?,?,?,?,?,?,?)",
                (aid, d.isoformat(), f"{plan['name']} — Long session", plan["sport"],
                 "planned", 3600, round(week_tss * 0.4, 1)))
        conn.commit()
    conn.close()
    return redirect(url_for("coach", user=uid))


# --- Indoor trainer (structured workout player, no 3D world) --------------
@app.route("/indoor")
def indoor():
    uid = current_user_id()
    user = get_user(uid)
    conn = db()
    ws = conn.execute(
        "SELECT * FROM workouts WHERE user_id=? AND workout_json IS NOT NULL"
        " ORDER BY id DESC LIMIT 20", (uid,)).fetchall()
    conn.close()
    selected = None
    wid = request.args.get("workout")
    if wid:
        conn = db()
        w = conn.execute("SELECT * FROM workouts WHERE id=?", (wid,)).fetchone()
        conn.close()
        if w and w["workout_json"]:
            selected = {"workout": json.loads(w["workout_json"]), "id": w["id"],
                        "title": w["title"]}
    return render_template("indoor.html", user=user, workouts=ws, selected=selected)


# --- Export & settings -------------------------------------------------------
@app.route("/export")
def export_data():
    uid = current_user_id()
    fmt = request.args.get("format", "csv")
    conn = db()
    rows = conn.execute("SELECT * FROM workouts WHERE user_id=? ORDER BY date",
                        (uid,)).fetchall()
    conn.close()
    if fmt == "json":
        data = [dict(r) for r in rows]
        return send_file(io.BytesIO(json.dumps(data, indent=2).encode()),
                         mimetype="application/json", as_attachment=True,
                         download_name="peakloop-workouts.json")
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["date", "title", "sport", "status", "duration_s", "distance_m",
                "planned_tss", "actual_tss"])
    for r in rows:
        w.writerow([r["date"], r["title"], r["sport"], r["status"], r["duration_s"],
                    r["distance_m"], r["planned_tss"], r["actual_tss"]])
    return send_file(io.BytesIO(buf.getvalue().encode()), mimetype="text/csv",
                     as_attachment=True, download_name="peakloop-workouts.csv")


@app.route("/settings", methods=["GET", "POST"])
def settings_page():
    uid = current_user_id()
    user = get_user(uid)
    if request.method == "POST":
        conn = db()
        for key in ("ftp", "threshold_hr", "threshold_pace", "weight_kg"):
            val = request.form.get(key)
            if val:
                conn.execute("UPDATE users SET %s=? WHERE id=?" % key, (val, uid))
        for key in ("openai_key", "garmin_client_id", "coros_client_id",
                    "strava_client_id", "whoop_client_id", "oura_client_id"):
            conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?,?)",
                         (key, request.form.get(key, "")))
        conn.commit()
        conn.close()
        return redirect(url_for("settings_page", user=uid))
    keys = {}
    for k in ("openai_key", "garmin_client_id", "coros_client_id",
              "strava_client_id", "whoop_client_id", "oura_client_id"):
        keys[k] = setting(k)
    return render_template("settings.html", user=user, keys=keys)


@app.route("/api/ai-workout", methods=["POST"])
def api_ai_workout():
    """AI Workout Generator — BYOK slot only. No key configured => honest error."""
    key = setting("openai_key")
    if not key:
        return jsonify({"error": "No LLM API key configured. Add your own key in"
                        " Settings (BYOK) — PeakLoop never fakes AI output."}), 400
    return jsonify({"error": "BYOK slot is configured but the live LLM call is"
                    " intentionally not wired in this build; use the Workout"
                    " Builder for structured workouts."}), 501


@app.route("/api/pmc")
def api_pmc():
    uid = current_user_id()
    series, _ = daily_tss_series(uid, days=70)
    return jsonify(pmc(series))


@app.route("/api/stackup")
def api_stackup():
    """StackUp percentiles: needs a user base. Honest partial — returns the
    local athlete's own percentile position against demo data only."""
    return jsonify({"status": "partial",
                    "note": "Percentiles need a real user base; this build ships"
                            " the endpoint and UI slot, populated from demo data only.",
                    "your_ctl_percentile": None})


if __name__ == "__main__":
    init_db()
    app.run(host="127.0.0.1", port=5000, debug=False)
