"""Workout builder / plans / ATP tests."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from peakloop.workouts import (FREE_PLANS, build_atp, planned_tss, to_zwo,
                               validate_workout, workout_duration)

W = {"name": "2x20 Threshold", "sport": "cycling", "steps": [
    {"type": "warmup", "duration_s": 600, "target": {"kind": "power", "low": 50, "high": 60, "unit": "%ftp"}},
    {"type": "interval", "duration_s": 1200, "repeat": 2, "target": {"kind": "power", "low": 95, "high": 100, "unit": "%ftp"}},
    {"type": "rest", "duration_s": 300, "target": {"kind": "power", "low": 50, "high": 55, "unit": "%ftp"}},
    {"type": "cooldown", "duration_s": 600, "target": {"kind": "power", "low": 45, "high": 55, "unit": "%ftp"}},
]}


def test_duration_counts_repeats():
    assert workout_duration(W) == 600 + 2400 + 300 + 600


def test_validate_ok():
    assert validate_workout(W) == []


def test_validate_errors():
    assert validate_workout({"name": "", "steps": []})
    assert validate_workout({"name": "x", "steps": [{"type": "bogus", "duration_s": 0}]})


def test_planned_tss_threshold_workout():
    # ~65 min, mostly near FTP: TSS should land in a realistic 70-110 band
    v = planned_tss(W, ftp=250)
    assert 70 <= v <= 115, v


def test_planned_tss_easy_hour():
    easy = {"name": "Easy", "sport": "cycling", "steps": [
        {"type": "steady", "duration_s": 3600, "target": {"kind": "power", "low": 60, "high": 65, "unit": "%ftp"}}]}
    v = planned_tss(easy, ftp=250)
    assert 35 <= v <= 45, v  # ~62.5% FTP for 1h -> ~39 TSS


def test_zwo_export():
    zwo = to_zwo(W)
    assert "<workout_file>" in zwo
    assert 'IntervalsT Repeat="2"' in zwo
    assert "2x20 Threshold" in zwo


def test_atp_ends_on_race_date():
    phases = build_atp("2027-06-15", weeks_available=23)
    assert phases[-1]["end"] == "2027-06-15"
    assert phases[-1]["phase"] == "Transition" or phases[-2]["phase"] == "Race"
    names = [p["phase"] for p in phases]
    assert "Base 1" in names and "Peak" in names


def test_free_plans_have_weekly_tss():
    assert len(FREE_PLANS) == 6
    for p in FREE_PLANS:
        assert len(p["weekly_tss"]) == p["weeks"]
        assert all(t > 0 for t in p["weekly_tss"])
