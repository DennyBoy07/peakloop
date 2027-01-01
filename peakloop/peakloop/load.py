"""PeakLoop — training-load engine.

Implements the public Coggan formulas used by TrainingPeaks:
TSS, IF, NP, CTL (42-day EWMA), ATL (7-day EWMA), TSB (CTL - ATL),
plus fitness ramp rate and Peak Performances (best efforts).
All formulas are public knowledge; no TrainingPeaks code is used.
"""
import math

CTL_TAU = 42.0
ATL_TAU = 7.0


def normalized_power(powers):
    """Normalized Power: 4th-power rolling 30s average, then 4th root.

    powers: list of per-second power values (watts).
    """
    if not powers:
        return 0.0
    # 30-second rolling average (window shrinks at the start, as in Coggan)
    window = 30
    rolling = []
    for i in range(len(powers)):
        start = max(0, i - window + 1)
        seg = powers[start:i + 1]
        rolling.append(sum(seg) / len(seg))
    mean4 = sum(x ** 4 for x in rolling) / len(rolling)
    return mean4 ** 0.25


def intensity_factor(np_value, ftp):
    if not ftp:
        return 0.0
    return np_value / ftp


def tss(duration_s, np_value, ftp):
    """TSS = (duration_s * NP * IF) / (FTP * 3600) * 100."""
    if not ftp or duration_s <= 0:
        return 0.0
    if_value = intensity_factor(np_value, ftp)
    return (duration_s * np_value * if_value) / (ftp * 3600.0) * 100.0


def tss_from_power(powers, ftp):
    """TSS from a per-second power series."""
    if not powers or not ftp:
        return 0.0
    np_value = normalized_power(powers)
    return tss(len(powers), np_value, ftp)


def hr_tss(duration_s, avg_hr, threshold_hr):
    """hrTSS (Coggan): uses average HR vs lactate-threshold HR."""
    if not threshold_hr or duration_s <= 0 or not avg_hr:
        return 0.0
    ratio = avg_hr / threshold_hr
    return (duration_s / 3600.0) * (ratio ** 2) * 100.0


def pace_tss(duration_s, avg_pace_s_per_km, threshold_pace_s_per_km):
    """rTSS: pace-based TSS using threshold pace."""
    if not threshold_pace_s_per_km or duration_s <= 0 or not avg_pace_s_per_km:
        return 0.0
    ratio = threshold_pace_s_per_km / avg_pace_s_per_km
    return (duration_s / 3600.0) * (ratio ** 2) * 100.0


def ewma_series(daily_tss, tau, seed=0.0):
    """Exponentially weighted moving average over daily TSS values.

    daily_tss: list of (date_str, tss) sorted by date, one entry per day
    (missing days must be present as 0). Returns list of (date, value).
    """
    alpha = 1.0 - math.exp(-1.0 / tau)
    out = []
    prev = seed
    for date, value in daily_tss:
        prev = prev + alpha * (value - prev)
        out.append((date, prev))
    return out


def pmc(daily_tss, start_ctl=0.0, start_atl=0.0):
    """Performance Management Chart: returns list of dicts
    {date, ctl, atl, tsb} for each day in daily_tss (must include 0-days)."""
    ctl = ewma_series(daily_tss, CTL_TAU, seed=start_ctl)
    atl = ewma_series(daily_tss, ATL_TAU, seed=start_atl)
    result = []
    for (date, c), (_, a) in zip(ctl, atl):
        result.append({"date": date, "ctl": round(c, 1), "atl": round(a, 1),
                       "tsb": round(c - a, 1)})
    return result


def ramp_rate(ctl_series, days=7):
    """CTL change per week over the last `days` days."""
    if len(ctl_series) < days + 1:
        return 0.0
    return round(ctl_series[-1] - ctl_series[-1 - days], 1)


def form_zone(tsb):
    if tsb > 25:
        return "Very fresh (transition / rest)"
    if tsb > 5:
        return "Fresh (taper / race-ready)"
    if tsb > -10:
        return "Neutral (productive training)"
    if tsb > -30:
        return "Tired (heavy load)"
    return "Very tired (overreaching risk)"


def best_efforts(powers, durations_s=(5, 10, 30, 60, 300, 600, 1200, 3600)):
    """Peak Performances: best average power for fixed durations."""
    out = {}
    n = len(powers)
    for d in durations_s:
        if n < d:
            continue
        best = 0.0
        window_sum = sum(powers[:d])
        best = window_sum / d
        for i in range(d, n):
            window_sum += powers[i] - powers[i - d]
            avg = window_sum / d
            if avg > best:
                best = avg
        out[d] = round(best, 1)
    return out


def decoupling(first_half_hr, second_half_hr, first_half_power, second_half_power):
    """Pace/power decoupling (aerobic decoupling %): drift of HR vs power.

    Returns % drift of (HR/power) ratio between halves; >5% = decoupling.
    """
    if not first_half_power or not second_half_power:
        return None
    r1 = first_half_hr / first_half_power
    r2 = second_half_hr / second_half_power
    if r1 == 0:
        return None
    return round((r2 - r1) / r1 * 100.0, 1)


def zones_from_threshold(threshold, zone_defs):
    """zone_defs: list of (name, low_pct, high_pct_or_None). Returns zones."""
    out = []
    for name, low, high in zone_defs:
        lo = round(threshold * low) if low is not None else 0
        hi = round(threshold * high) if high is not None else None
        out.append({"name": name, "low": lo, "high": hi})
    return out


POWER_ZONES = [("Z1 Active Recovery", 0.00, 0.55), ("Z2 Endurance", 0.55, 0.75),
               ("Z3 Tempo", 0.75, 0.90), ("Z4 Threshold", 0.90, 1.05),
               ("Z5 VO2max", 1.05, 1.20), ("Z6 Anaerobic", 1.20, 1.50),
               ("Z7 Neuromuscular", 1.50, None)]
HR_ZONES = [("Z1 Recovery", 0.00, 0.68), ("Z2 Aerobic", 0.68, 0.83),
            ("Z3 Tempo", 0.83, 0.94), ("Z4 Sub-threshold", 0.94, 1.00),
            ("Z5a Super-threshold", 1.00, 1.02), ("Z5b Aerobic Capacity", 1.02, 1.06),
            ("Z5c Anaerobic Capacity", 1.06, None)]
PACE_ZONES = [("Z1 Recovery", 1.30, None), ("Z2 Endurance", 1.15, 1.30),
              ("Z3 Tempo", 1.05, 1.15), ("Z4 Threshold", 1.00, 1.05),
              ("Z5 VO2max", 0.90, 1.00)]

def detect_intervals(powers, ftp, min_s=60, threshold=0.90):
    """Interval Detection: sustained segments above threshold*FTP.

    Returns list of {start_s, end_s, duration_s, avg_power, pct_ftp}.
    """
    if not powers or not ftp:
        return []
    limit = threshold * ftp
    out, start = [], None
    for i, p in enumerate(powers):
        if p >= limit and start is None:
            start = i
        elif p < limit and start is not None:
            if i - start >= min_s:
                seg = powers[start:i]
                out.append({"start_s": start, "end_s": i, "duration_s": i - start,
                            "avg_power": round(sum(seg) / len(seg), 1),
                            "pct_ftp": round(sum(seg) / len(seg) / ftp * 100, 1)})
            start = None
    if start is not None and len(powers) - start >= min_s:
        seg = powers[start:]
        out.append({"start_s": start, "end_s": len(powers),
                    "duration_s": len(powers) - start,
                    "avg_power": round(sum(seg) / len(seg), 1),
                    "pct_ftp": round(sum(seg) / len(seg) / ftp * 100, 1)})
    return out


def detect_climbs(points, min_gain_m=30):
    """Climb Detection: segments where elevation rises >= min_gain_m without
    a sustained drop. points: list of dicts with 'ele' (m)."""
    out, start_idx, start_ele, peak_ele = None, None, None, None
    for i, p in enumerate(points):
        ele = p.get("ele")
        if ele is None:
            continue
        if start_idx is None:
            start_idx, start_ele, peak_ele = i, ele, ele
            continue
        peak_ele = max(peak_ele, ele)
        if peak_ele - start_ele >= min_gain_m:
            out = out or []
            out.append({"start_idx": start_idx, "end_idx": i,
                        "gain_m": round(peak_ele - start_ele, 1)})
            start_idx, start_ele, peak_ele = None, None, None
        elif ele < start_ele - 5:
            start_idx, start_ele, peak_ele = i, ele, ele
    return out or []


def modeled_power(best):
    """Modeled Power / Power Duration Curve from best efforts.

    best: {duration_s: best_avg_power}. mFTP ~= best 1-hour power;
    FRC (functional reserve capacity) estimated from 5-min vs 60-min
    power via the 2-parameter critical-power model.
    """
    out = {"mftp": None, "pmax": None, "frc_kj": None}
    if not best:
        return out
    out["pmax"] = best.get(5)
    if 3600 in best:
        out["mftp"] = best[3600]
    elif 1200 in best and 300 in best:
        # critical-power fit: P = CP + W'/t  (two points)
        p1, t1 = best[300], 300.0
        p2, t2 = best[1200], 1200.0
        cp = (p1 * t1 - p2 * t2) / (t1 - t2)
        out["mftp"] = round(cp, 1)
    if 300 in best and out["mftp"]:
        out["frc_kj"] = round((best[300] - out["mftp"]) * 300 / 1000.0, 1)
    return out
