"""Parser tests against the bundled demo files."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from peakloop.parsers import parse_activity, parse_fit, parse_gpx, parse_tcx

DEMO = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "demo_data")


def test_gpx_sample():
    data = open(os.path.join(DEMO, "sample-ride.gpx"), "rb").read()
    out = parse_gpx(data)
    assert out["sport"] == "cycling"
    assert out["totals"]["n_points"] == 600
    assert abs(out["duration_s"] - 599) < 1.5
    assert out["distance_m"] > 1000
    assert out["totals"]["avg_power"] > 150
    assert out["totals"]["max_hr"] is not None


def test_tcx_sample():
    data = open(os.path.join(DEMO, "sample-run.tcx"), "rb").read()
    out = parse_tcx(data)
    assert out["sport"] == "running"
    assert out["totals"]["n_points"] == 60
    assert abs(out["duration_s"] - 295) < 1.5
    assert out["laps"], "laps should be parsed"
    assert out["laps"][0]["distance_m"] == 1500


def test_fit_sample():
    data = open(os.path.join(DEMO, "sample-ride.fit"), "rb").read()
    out = parse_fit(data)
    assert out["totals"]["n_points"] == 120
    assert out["totals"]["avg_power"] > 150
    assert out["totals"]["avg_hr"] is not None
    assert abs(out["duration_s"] - 119) < 1.5


def test_fit_bad_header():
    with pytest.raises(ValueError):
        parse_fit(b"not a fit file at all")


def test_parse_activity_dispatch():
    for name in ("sample-ride.gpx", "sample-run.tcx", "sample-ride.fit"):
        out = parse_activity(name, open(os.path.join(DEMO, name), "rb").read())
        assert out["totals"]["n_points"] > 0
    with pytest.raises(ValueError):
        parse_activity("x.zwo", b"data")


def test_gpx_empty_track():
    out = parse_gpx(b'<?xml version="1.0"?><gpx version="1.1"></gpx>')
    assert out["totals"]["n_points"] == 0
    assert out["duration_s"] == 0
