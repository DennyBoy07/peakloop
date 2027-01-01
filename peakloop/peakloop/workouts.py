"""PeakLoop — structured workout builder, plans, ATP periodisation.

Workout model (JSON):
  {"name": str, "sport": str, "steps": [step, ...]}
  step: {"type": "warmup"|"interval"|"steady"|"cooldown"|"rest"|"ramp"|"freeride",
         "duration_s": int, "target": {"kind": "power"|"hr"|"pace"|"rpe",
                                       "low": float, "high": float,
                                       "unit": "%ftp"|"bpm"|"min/km"|...},
         "repeat": int, "note": str}
"""
import json
import math
from .load import tss as _tss


def step_duration(step):
    return int(step.get("duration_s", 0)) * int(step.get("repeat", 1))


def workout_duration(workout):
    return sum(step_duration(s) for s in workout.get("steps", []))


def _step_np(step, ftp):
    """Estimated NP for a step: use target mid-point as a proxy for power."""
    target = step.get("target") or {}
    if target.get("kind") != "power" or not ftp:
        return None
    mid = ((target.get("low") or 0) + (target.get("high") or 0)) / 2.0
    if target.get("unit") == "%ftp":
        return mid / 100.0 * ftp
    return mid


def planned_tss(workout, ftp=250, threshold_hr=160):
    """Planned TSS before the session: power steps use Coggan TSS,
    HR/pace steps use hrTSS/rTSS-style estimates, RPE steps use a
    fixed IF estimate (RPE 5~0.7, 7~0.85, 9~0.95)."""
    total = 0.0
    for step in workout.get("steps", []):
        dur = step_duration(step)
        if dur <= 0:
            continue
        target = step.get("target") or {}
        kind = target.get("kind")
        if kind == "power" and ftp:
            np_v = _step_np(step, ftp)
            if np_v:
                total += _tss(dur, np_v, ftp)
        elif kind == "hr" and threshold_hr:
            mid = ((target.get("low") or 0) + (target.get("high") or 0)) / 2.0
            ratio = mid / threshold_hr
            total += (dur / 3600.0) * (ratio ** 2) * 100.0
        elif kind == "pace":
            # pace target in s/km; threshold pace assumed 300 s/km (5:00/km)
            mid = ((target.get("low") or 0) + (target.get("high") or 0)) / 2.0
            if mid:
                ratio = 300.0 / mid
                total += (dur / 3600.0) * (ratio ** 2) * 100.0
        elif kind == "rpe":
            mid = ((target.get("low") or 0) + (target.get("high") or 0)) / 2.0
            if_value = {1: 0.4, 2: 0.5, 3: 0.6, 4: 0.65, 5: 0.7, 6: 0.78,
                        7: 0.85, 8: 0.9, 9: 0.95, 10: 1.0}.get(round(mid), 0.7)
            total += (dur / 3600.0) * (if_value ** 2) * 100.0
        else:
            total += (dur / 3600.0) * 0.65 * 100.0
    return round(total, 1)


def validate_workout(workout):
    errors = []
    if not workout.get("name"):
        errors.append("workout needs a name")
    steps = workout.get("steps") or []
    if not steps:
        errors.append("workout needs at least one step")
    for i, s in enumerate(steps):
        if s.get("duration_s", 0) <= 0:
            errors.append(f"step {i + 1}: duration must be > 0")
        if s.get("type") not in ("warmup", "interval", "steady", "cooldown",
                                  "rest", "ramp", "freeride", "strength"):
            errors.append(f"step {i + 1}: unknown type {s.get('type')!r}")
    return errors


def to_zwo(workout, ftp=250):
    """Export a structured workout to Zwift .ZWO (open XML format)."""
    lines = ['<workout_file>', f'  <author>PeakLoop</author>',
             f'  <name>{workout.get("name", "Workout")}</name>',
             f'  <description>{workout.get("description", "")}</description>',
             f'  <sportType>{workout.get("sport", "bike")}</sportType>',
             '  <tags></tags>', '  <workout>']
    for s in workout.get("steps", []):
        dur = int(s.get("duration_s", 0))
        target = s.get("target") or {}
        kind = target.get("kind")
        if kind == "power" and target.get("unit") == "%ftp":
            lo = (target.get("low") or 0) / 100.0
            hi = (target.get("high") or 0) / 100.0
        else:
            lo = hi = 0.65
        tag = {"warmup": "Warmup", "cooldown": "Cooldown",
               "steady": "SteadyState", "interval": "IntervalsT",
               "rest": "SteadyState", "ramp": "Ramp",
               "freeride": "FreeRide"}.get(s.get("type"), "SteadyState")
        if tag == "IntervalsT":
            rep = int(s.get("repeat", 1))
            lines.append(f'    <IntervalsT Repeat="{rep}" OnDuration="{dur}" '
                         f'OffDuration="60" PowerOnHigh="{hi:.2f}" '
                         f'PowerOnLow="{lo:.2f}" PowerOffHigh="0.5" PowerOffLow="0.5"/>')
        elif tag == "Ramp":
            lines.append(f'    <Ramp Duration="{dur}" PowerLow="{lo:.2f}" PowerHigh="{hi:.2f}"/>')
        else:
            lines.append(f'    <{tag} Duration="{dur}" PowerLow="{lo:.2f}" PowerHigh="{hi:.2f}"/>')
    lines += ['  </workout>', '</workout_file>']
    return "\n".join(lines)


# --- Annual Training Plan (Friel periodisation) --------------------------
ATP_PHASES = [
    ("Base 1", 4, "Aerobic endurance, technique, low intensity"),
    ("Base 2", 4, "Aerobic endurance + strength, muscular endurance begins"),
    ("Base 3", 4, "Muscular endurance, race-specific skills"),
    ("Build 1", 3, "Anaerobic endurance, lactate threshold work"),
    ("Build 2", 3, "Race-specific intensity, peak power"),
    ("Peak", 2, "Taper, race preparation, freshness"),
    ("Race", 1, "A-race week"),
    ("Transition", 2, "Recovery, rest, cross-training"),
]


def build_atp(race_date, weeks_available=None):
    """Generate an ATP phase list ending on race_date (ISO date string)."""
    from datetime import date, timedelta
    race = date.fromisoformat(race_date)
    total_weeks = weeks_available or sum(w for _, w, _ in ATP_PHASES)
    phases = []
    end = race
    # walk backwards through phases, scaling to fit weeks_available
    scale = total_weeks / sum(w for _, w, _ in ATP_PHASES)
    for name, weeks, focus in reversed(ATP_PHASES):
        w = max(1, round(weeks * scale))
        start = end - timedelta(weeks=w) + timedelta(days=1)
        phases.append({"phase": name, "start": start.isoformat(),
                       "end": end.isoformat(), "weeks": w, "focus": focus})
        end = start - timedelta(days=1)
    phases.reverse()
    return phases


# --- Free plan library (own content, not copied coach plans) -------------
FREE_PLANS = [
    {"id": "base-8wk", "name": "8-Week Aerobic Base Builder", "sport": "cycling",
     "level": "Beginner", "weeks": 8, "hours_per_week": 6,
     "description": "Build aerobic endurance with progressive zone-2 volume and one threshold session per week.",
     "weekly_tss": [180, 200, 220, 180, 240, 260, 280, 200]},
    {"id": "ftp-6wk", "name": "6-Week FTP Builder", "sport": "cycling",
     "level": "Intermediate", "weeks": 6, "hours_per_week": 7,
     "description": "Two threshold/VO2 sessions per week plus endurance rides to raise FTP.",
     "weekly_tss": [280, 310, 340, 300, 370, 260]},
    {"id": "10k-8wk", "name": "8-Week 10K Run Plan", "sport": "running",
     "level": "Beginner", "weeks": 8, "hours_per_week": 4,
     "description": "From 5K to 10K: easy runs, one tempo and one interval session per week, long run on Sunday.",
     "weekly_tss": [150, 170, 190, 160, 210, 230, 250, 170]},
    {"id": "tri-sprint-12wk", "name": "12-Week Sprint Triathlon", "sport": "triathlon",
     "level": "Intermediate", "weeks": 12, "hours_per_week": 7,
     "description": "Swim, bike and run balanced across the week with brick sessions from week 6.",
     "weekly_tss": [220, 240, 260, 220, 280, 300, 320, 280, 340, 360, 320, 200]},
    {"id": "marathon-16wk", "name": "16-Week Marathon Base", "sport": "running",
     "level": "Intermediate", "weeks": 16, "hours_per_week": 6,
     "description": "Progressive long runs to 32 km with midweek tempo and marathon-pace work.",
     "weekly_tss": [200, 220, 240, 200, 260, 280, 300, 260, 320, 340, 360, 300, 380, 340, 260, 140]},
    {"id": "strength-4wk", "name": "4-Week Strength Foundation", "sport": "strength",
     "level": "Beginner", "weeks": 4, "hours_per_week": 3,
     "description": "Two full-body sessions per week: squat, hinge, push, pull, core. RPE-based.",
     "weekly_tss": [90, 110, 130, 80]},
]

# Strength exercise library (own descriptions, no copied video content)
STRENGTH_EXERCISES = [
    {"name": "Back Squat", "muscle": "Legs", "rpe": 7, "sets": 4, "reps": "6"},
    {"name": "Romanian Deadlift", "muscle": "Posterior chain", "rpe": 7, "sets": 4, "reps": "8"},
    {"name": "Bench Press", "muscle": "Chest", "rpe": 7, "sets": 4, "reps": "8"},
    {"name": "Pull-Up", "muscle": "Back", "rpe": 7, "sets": 3, "reps": "6-8"},
    {"name": "Overhead Press", "muscle": "Shoulders", "rpe": 7, "sets": 3, "reps": "8"},
    {"name": "Bulgarian Split Squat", "muscle": "Legs", "rpe": 7, "sets": 3, "reps": "10/side"},
    {"name": "Barbell Row", "muscle": "Back", "rpe": 7, "sets": 4, "reps": "8"},
    {"name": "Plank", "muscle": "Core", "rpe": 6, "sets": 3, "reps": "60s"},
    {"name": "Hip Thrust", "muscle": "Glutes", "rpe": 7, "sets": 3, "reps": "10"},
    {"name": "Farmer's Carry", "muscle": "Grip/Core", "rpe": 6, "sets": 3, "reps": "40m"},
]
