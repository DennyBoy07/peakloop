"""PeakLoop demo seed: 10 weeks of training history for the demo athlete
so the PMC chart (CTL/ATL/TSB) is meaningful, plus health metrics and
a coach link. Idempotent — safe to run more than once."""
import json
import os
import random
import sqlite3
from datetime import date, timedelta

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def seed():
    import app as appmod
    appmod.init_db()
    conn = sqlite3.connect(appmod.DB_PATH)
    if conn.execute("SELECT COUNT(*) FROM workouts").fetchone()[0] > 0:
        conn.close()
        return
    random.seed(42)
    today = date.today()
    start = today - timedelta(weeks=10)
    titles = [("Endurance Ride", "cycling", 3600, 90), ("Threshold Intervals", "cycling", 3600, 110),
              ("Tempo Run", "running", 2700, 85), ("Long Ride", "cycling", 7200, 180),
              ("Recovery Spin", "cycling", 1800, 40), ("VO2 Intervals", "cycling", 3000, 95),
              ("Easy Run", "running", 2400, 60), ("Strength Session", "strength", 2700, 50)]
    wid = 0
    for week in range(10):
        load = 1.0 + 0.12 * week if week % 4 != 3 else 0.6  # 3 up, 1 recovery
        for dow in (0, 1, 3, 5, 6):
            t, sport, dur, base_tss = titles[(week + dow) % len(titles)]
            d = start + timedelta(weeks=week, days=dow)
            if d >= today:
                continue
            conn.execute(
                "INSERT INTO workouts (user_id, date, title, sport, status, duration_s,"
                " distance_m, actual_tss, source) VALUES (1,?,?,?,?,?,?,?, 'demo')",
                (d.isoformat(), t, sport, "completed", dur,
                 dur * 8 if sport == "cycling" else dur * 3,
                 round(base_tss * load + random.randint(-8, 8), 1)))
            wid += 1
    # planned week ahead
    for dow, (t, sport, dur, base_tss) in enumerate(
            [("Endurance Ride", "cycling", 3600, 90), ("Threshold Intervals", "cycling", 3600, 110),
             ("Long Ride", "cycling", 7200, 180), ("Easy Run", "running", 2400, 60)]):
        d = today + timedelta(days=dow + 1)
        conn.execute(
            "INSERT INTO workouts (user_id, date, title, sport, status, duration_s,"
            " planned_tss, source) VALUES (1,?,?,?,?,?,?, 'demo')",
            (d.isoformat(), t, sport, "planned", dur, base_tss))
    # health metrics, last 14 days
    for i in range(14):
        d = today - timedelta(days=i)
        conn.execute(
            "INSERT INTO health (user_id, date, weight_kg, sleep_h, hrv_ms, resting_hr,"
            " soreness, mood) VALUES (1,?,?,?,?,?,?,?)",
            (d.isoformat(), round(70.2 - i * 0.02 + random.uniform(-0.3, 0.3), 1),
             round(7.2 + random.uniform(-0.8, 0.8), 1), random.randint(55, 85),
             random.randint(48, 55), random.randint(2, 6), random.randint(6, 9)))
    # coach link + a coach comment
    conn.execute("UPDATE users SET coach_id=2 WHERE id=1")
    first = conn.execute("SELECT id FROM workouts ORDER BY date DESC LIMIT 1").fetchone()
    if first:
        conn.execute("INSERT INTO comments (workout_id, user_id, body, created_at)"
                     " VALUES (?,?,?,?)",
                     (first[0], 2, "Nice consistency this week — hold the long ride at Z2.",
                      "2026-12-31T09:00:00"))
    conn.commit()
    conn.close()


if __name__ == "__main__":
    seed()
    print("seeded")
