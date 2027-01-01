"""API / route smoke tests (Flask test client, temp DB)."""
import io
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app as appmod


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db = str(tmp_path / "test.db")
    monkeypatch.setattr(appmod, "DB_PATH", db)
    appmod.init_db()
    from peakloop.demo_seed import seed
    # seed writes to appmod.DB_PATH
    seed()
    appmod.app.config["TESTING"] = True
    with appmod.app.test_client() as c:
        yield c


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.get_json()["status"] == "ok"


def test_pages_200(client):
    for path in ["/", "/calendar", "/builder", "/library", "/plans", "/atp",
                 "/analysis", "/import", "/health-metrics", "/coach", "/indoor",
                 "/settings", "/compare"]:
        r = client.get(path)
        assert r.status_code == 200, path


def test_pmc_api(client):
    r = client.get("/api/pmc")
    assert r.status_code == 200
    data = r.get_json()
    assert len(data) == 70
    assert all(set(d) == {"date", "ctl", "atl", "tsb"} for d in data)
    assert data[-1]["ctl"] > 20  # seeded history builds fitness


def test_add_and_complete_workout(client):
    r = client.post("/workout/new", data={"title": "Test Ride", "date": "2027-01-02",
                                          "sport": "cycling", "duration_s": "3600"},
                    follow_redirects=True)
    assert r.status_code == 200
    r = client.post("/workout/1/complete", data={"actual_tss": "80"},
                    follow_redirects=True)
    assert r.status_code == 200


def test_builder_saves(client):
    workout = {"name": "Smoke Intervals", "sport": "cycling", "steps": [
        {"type": "warmup", "duration_s": 300, "target": {"kind": "power", "low": 50, "high": 60, "unit": "%ftp"}},
        {"type": "interval", "duration_s": 300, "repeat": 3, "target": {"kind": "power", "low": 95, "high": 105, "unit": "%ftp"}}]}
    r = client.post("/builder", data={"workout_json": json.dumps(workout),
                                      "date": "2027-01-03"})
    assert r.status_code == 200
    assert b"Saved to calendar" in r.data


def test_import_gpx(client):
    demo = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "demo_data", "sample-ride.gpx")
    with open(demo, "rb") as f:
        r = client.post("/import", data={"file": (f, "sample-ride.gpx")},
                        content_type="multipart/form-data")
    assert r.status_code == 200
    assert b"Imported sample-ride.gpx" in r.data


def test_import_tcx_and_fit(client):
    demo_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "demo_data")
    for name in ("sample-run.tcx", "sample-ride.fit"):
        with open(os.path.join(demo_dir, name), "rb") as f:
            r = client.post("/import", data={"file": (f, name)},
                            content_type="multipart/form-data")
        assert r.status_code == 200, name
        assert b"Imported" in r.data, name


def test_plan_apply(client):
    r = client.post("/plans/1/apply", data={"start": "2027-01-04"},
                    follow_redirects=True)
    assert r.status_code == 200


def test_export_csv_json(client):
    assert client.get("/export?format=csv").status_code == 200
    r = client.get("/export?format=json")
    assert r.status_code == 200
    assert isinstance(r.get_json(), list)


def test_ai_workout_byok_error(client):
    r = client.post("/api/ai-workout", json={})
    assert r.status_code == 400
    assert "BYOK" in r.get_json()["error"]


def test_stackup_partial(client):
    r = client.get("/api/stackup")
    assert r.status_code == 200
    assert r.get_json()["status"] == "partial"


def test_zwo_download(client):
    # builder-created workout id: find one with workout_json via library page
    workout = {"name": "ZWO Test", "sport": "cycling", "steps": [
        {"type": "steady", "duration_s": 600, "target": {"kind": "power", "low": 70, "high": 75, "unit": "%ftp"}}]}
    client.post("/builder", data={"workout_json": json.dumps(workout), "date": "2027-01-03"})
    conn = appmod.db()
    wid = conn.execute("SELECT id FROM workouts WHERE workout_json IS NOT NULL"
                       " ORDER BY id DESC LIMIT 1").fetchone()["id"]
    conn.close()
    r = client.get(f"/workout/{wid}/zwo")
    assert r.status_code == 200
    assert b"<workout_file>" in r.data
