"""Load-engine tests against hand-computed Coggan values."""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from peakloop.load import (best_efforts, ewma_series, hr_tss, intensity_factor,
                           normalized_power, pace_tss, pmc, ramp_rate, tss)


def test_np_constant_power():
    # Constant 200W for 60s -> NP == 200
    assert normalized_power([200] * 60) == 200.0


def test_np_known_value():
    # 30s at 100W then 30s at 300W: 4th-power weighting pulls NP above the
    # rolling-average mean (~152W) and below the max (300W).
    np_v = normalized_power([100] * 30 + [300] * 30)
    assert 150 < np_v < 300


def test_if():
    assert intensity_factor(250, 250) == 1.0
    assert intensity_factor(200, 250) == 0.8


def test_tss_one_hour_at_ftp():
    # 1 hour at FTP: NP=FTP, IF=1 -> TSS = 100
    assert abs(tss(3600, 250, 250) - 100.0) < 0.01


def test_tss_half_hour_at_ftp():
    assert abs(tss(1800, 250, 250) - 50.0) < 0.01


def test_tss_known():
    # 1h, NP 200, FTP 250 -> IF 0.8, TSS = 3600*200*0.8/(250*3600)*100 = 64
    assert abs(tss(3600, 200, 250) - 64.0) < 0.01


def test_hr_tss():
    # 1h at threshold HR -> 100
    assert abs(hr_tss(3600, 160, 160) - 100.0) < 0.01
    # 1h at 80% threshold HR -> 64
    assert abs(hr_tss(3600, 128, 160) - 64.0) < 0.01


def test_pace_tss():
    assert abs(pace_tss(3600, 300, 300) - 100.0) < 0.01


def test_ewma_converges():
    series = [(f"2026-01-{i + 1:02d}", 100.0) for i in range(60)]
    out = ewma_series(series, 7.0)
    assert abs(out[-1][1] - 100.0) < 0.5  # converges to steady state


def test_ewma_zero_stays_zero():
    series = [(f"2026-01-{i + 1:02d}", 0.0) for i in range(10)]
    assert ewma_series(series, 42.0)[-1][1] == 0.0


def test_pmc_tsb_is_ctl_minus_atl():
    series = [(f"2026-01-{i + 1:02d}", 100.0 if i % 2 == 0 else 50.0) for i in range(30)]
    chart = pmc(series)
    for c in chart:
        assert abs(c["tsb"] - (c["ctl"] - c["atl"])) < 0.15


def test_pmc_rest_day_form_recovers():
    # 30 days of 100 TSS then 7 rest days: TSB should rise
    series = [(f"2026-01-{i + 1:02d}", 100.0) for i in range(30)]
    series += [(f"2026-02-{i + 1:02d}", 0.0) for i in range(7)]
    chart = pmc(series)
    assert chart[-1]["tsb"] > chart[29]["tsb"]
    assert chart[-1]["ctl"] < chart[29]["ctl"]  # fitness decays slightly


def test_ramp_rate():
    vals = [50.0 + i for i in range(10)]
    assert ramp_rate(vals, days=7) == 7.0


def test_best_efforts():
    powers = [100] * 60 + [300] * 60
    best = best_efforts(powers, durations_s=(5, 60))
    assert best[5] == 300.0
    assert best[60] == 300.0


def test_detect_intervals():
    from peakloop.load import detect_intervals
    powers = [150] * 60 + [240] * 120 + [150] * 60
    ivs = detect_intervals(powers, ftp=250, min_s=60, threshold=0.90)
    assert len(ivs) == 1
    assert ivs[0]["duration_s"] == 120
    assert ivs[0]["avg_power"] == 240.0


def test_detect_intervals_short_ignored():
    from peakloop.load import detect_intervals
    powers = [150] * 60 + [240] * 30 + [150] * 60
    assert detect_intervals(powers, ftp=250, min_s=60) == []


def test_detect_climbs():
    from peakloop.load import detect_climbs
    pts = [{"ele": 100 + i * 0.5} for i in range(100)]
    climbs = detect_climbs(pts, min_gain_m=30)
    assert len(climbs) == 1
    assert climbs[0]["gain_m"] >= 30


def test_modeled_power():
    from peakloop.load import modeled_power
    m = modeled_power({5: 900, 300: 320, 1200: 270, 3600: 250})
    assert m["mftp"] == 250
    assert m["pmax"] == 900
    assert m["frc_kj"] == 21.0  # (320-250)*300/1000
