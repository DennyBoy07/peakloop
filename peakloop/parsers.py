"""PeakLoop — activity file parsers (GPX, TCX, FIT-minimal).

Open formats only; parsers are written from the public format specs.
Returns a normalised dict:
  {sport, started_at, duration_s, distance_m, points: [{t, lat, lon, ele,
   hr, power, cadence, speed}], laps: [{...}], totals: {...}}
"""
import math
import struct
import xml.etree.ElementTree as ET
from datetime import datetime, timezone


def _strip_ns(tag):
    return tag.rsplit("}", 1)[-1]


def _parse_time(text):
    if not text:
        return None
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None


def _haversine(lat1, lon1, lat2, lon2):
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _finish(points, sport, started_at, laps=None):
    points = sorted(points, key=lambda p: p["t"] or 0)
    duration = 0.0
    distance = 0.0
    if len(points) >= 2:
        t0, t1 = points[0]["t"], points[-1]["t"]
        if t0 is not None and t1 is not None:
            duration = (t1 - t0).total_seconds()
        prev = None
        for p in points:
            if prev is not None and p.get("lat") is not None and prev.get("lat") is not None:
                distance += _haversine(prev["lat"], prev["lon"], p["lat"], p["lon"])
            prev = p
    hrs = [p["hr"] for p in points if p.get("hr")]
    pwrs = [p["power"] for p in points if p.get("power")]
    return {
        "sport": sport or "cycling",
        "started_at": started_at.isoformat() if started_at else None,
        "duration_s": round(duration, 1),
        "distance_m": round(distance, 1),
        "points": points,
        "laps": laps or [],
        "totals": {
            "avg_hr": round(sum(hrs) / len(hrs), 1) if hrs else None,
            "max_hr": max(hrs) if hrs else None,
            "avg_power": round(sum(pwrs) / len(pwrs), 1) if pwrs else None,
            "max_power": max(pwrs) if pwrs else None,
            "n_points": len(points),
        },
    }


def parse_gpx(data: bytes):
    """GPX 1.1 parser: track points with time, elevation, HR/power extensions."""
    root = ET.fromstring(data)
    points = []
    started_at = None
    sport = "cycling"
    for trk in root.iter():
        if _strip_ns(trk.tag) == "trk":
            for name_el in trk.iter():
                if _strip_ns(name_el.tag) == "type" and name_el.text:
                    sport = name_el.text.strip().lower()
    for pt in root.iter():
        if _strip_ns(pt.tag) != "trkpt":
            continue
        lat = float(pt.get("lat")) if pt.get("lat") else None
        lon = float(pt.get("lon")) if pt.get("lon") else None
        p = {"t": None, "lat": lat, "lon": lon, "ele": None,
             "hr": None, "power": None, "cadence": None, "speed": None}
        for child in pt.iter():
            tag = _strip_ns(child.tag)
            if tag == "time":
                p["t"] = _parse_time(child.text)
            elif tag == "ele" and child.text:
                p["ele"] = float(child.text)
            elif tag == "hr" and child.text:
                p["hr"] = int(float(child.text))
            elif tag == "power" and child.text:
                p["power"] = float(child.text)
            elif tag == "cad" and child.text:
                p["cadence"] = int(float(child.text))
        if p["t"] and started_at is None:
            started_at = p["t"]
        points.append(p)
    return _finish(points, sport, started_at)


def parse_tcx(data: bytes):
    """TCX parser: activities, laps, trackpoints (HR, cadence, watts, speed)."""
    root = ET.fromstring(data)
    points = []
    laps = []
    started_at = None
    sport = "cycling"
    for act in root.iter():
        if _strip_ns(act.tag) == "Activity":
            sport = (act.get("Sport") or "cycling").lower()
            for lap in act:
                if _strip_ns(lap.tag) != "Lap":
                    continue
                lap_d = {"start": lap.get("StartTime")}
                for el in lap:
                    tag = _strip_ns(el.tag)
                    if tag == "TotalTimeSeconds" and el.text:
                        lap_d["duration_s"] = float(el.text)
                    elif tag == "DistanceMeters" and el.text:
                        lap_d["distance_m"] = float(el.text)
                    elif tag == "Calories" and el.text:
                        lap_d["calories"] = float(el.text)
                laps.append(lap_d)
                for tp in lap.iter():
                    if _strip_ns(tp.tag) != "Trackpoint":
                        continue
                    p = {"t": None, "lat": None, "lon": None, "ele": None,
                         "hr": None, "power": None, "cadence": None, "speed": None}
                    for el in tp.iter():
                        tag = _strip_ns(el.tag)
                        if tag == "Time":
                            p["t"] = _parse_time(el.text)
                        elif tag == "LatitudeDegrees" and el.text:
                            p["lat"] = float(el.text)
                        elif tag == "LongitudeDegrees" and el.text:
                            p["lon"] = float(el.text)
                        elif tag == "AltitudeMeters" and el.text:
                            p["ele"] = float(el.text)
                        elif tag == "HeartRateBpm":
                            for v in el.iter():
                                if _strip_ns(v.tag) == "Value" and v.text:
                                    p["hr"] = int(float(v.text))
                        elif tag == "Watts" and el.text:
                            p["power"] = float(el.text)
                        elif tag == "Cadence" and el.text:
                            p["cadence"] = int(float(el.text))
                        elif tag == "Speed" and el.text:
                            p["speed"] = float(el.text)
                    if p["t"] and started_at is None:
                        started_at = p["t"]
                    points.append(p)
    return _finish(points, sport, started_at, laps=laps)


# --- Minimal FIT parser -------------------------------------------------
# FIT is a binary format (Garmin). This implements the public file-header,
# definition/record message framing and the common record fields
# (timestamp, position, distance, speed, heart_rate, power, cadence,
# altitude) plus session/lap totals. Unknown fields are skipped safely.
FIT_EPOCH = datetime(1989, 12, 31, tzinfo=timezone.utc)
_BASE_TYPES = {0: ("B", 1), 1: ("b", 1), 2: ("B", 1), 3: ("h", 2), 4: ("H", 2),
               5: ("i", 4), 6: ("I", 4), 7: ("s", 1), 8: ("f", 4), 9: ("d", 8),
               10: ("B", 1), 11: ("H", 2), 12: ("I", 4), 13: ("B", 1)}
_RECORD_FIELDS = {253: "timestamp", 0: "position_lat", 1: "position_long",
                  5: "distance", 6: "speed", 3: "heart_rate", 7: "power",
                  4: "cadence", 2: "altitude"}
_SESSION_FIELDS = {253: "timestamp", 7: "total_distance", 8: "total_elapsed_time",
                   9: "total_timer_time", 11: "avg_speed", 14: "avg_heart_rate",
                   15: "max_heart_rate", 16: "avg_power", 17: "max_power",
                   18: "total_ascent", 20: "avg_cadence"}


def _semicircle_to_deg(v):
    return v * (180.0 / 2 ** 31)


def parse_fit(data: bytes):
    """Minimal FIT parser. Raises ValueError on a bad header."""
    if len(data) < 14 or data[8:12] != b".FIT":
        raise ValueError("not a FIT file (bad header)")
    header_len = data[0]
    offset = header_len
    defs = {}
    points = []
    session = {}
    started_at = None
    while offset < len(data):
        header = data[offset]
        offset += 1
        is_def = bool(header & 0x40)
        local_num = header & 0x0F
        if is_def:
            if offset + 5 > len(data):
                break
            offset += 1  # reserved
            arch = data[offset]
            offset += 1
            global_num = struct.unpack("<H" if arch == 0 else ">H",
                                       data[offset:offset + 2])[0]
            offset += 2
            n_fields = data[offset]
            offset += 1
            fields = []
            for _ in range(n_fields):
                if offset + 3 > len(data):
                    break
                fid, size, base = data[offset], data[offset + 1], data[offset + 2]
                offset += 3
                fields.append((fid, size, base & 0x1F))
            defs[local_num] = (global_num, fields, arch)
        else:
            if local_num not in defs:
                break
            global_num, fields, arch = defs[local_num]
            endian = "<" if arch == 0 else ">"
            values = {}
            for fid, size, base in fields:
                if offset + size > len(data):
                    offset = len(data)
                    break
                raw = data[offset:offset + size]
                offset += size
                fmt, _sz = _BASE_TYPES.get(base, ("B", 1))
                try:
                    values[fid] = struct.unpack(endian + fmt, raw[:struct.calcsize(fmt)])[0]
                except struct.error:
                    values[fid] = None
            if global_num == 20:  # record message
                p = {"t": None, "lat": None, "lon": None, "ele": None,
                     "hr": None, "power": None, "cadence": None, "speed": None}
                for fid, name in _RECORD_FIELDS.items():
                    if fid not in values or values[fid] is None:
                        continue
                    v = values[fid]
                    if name == "timestamp":
                        p["t"] = FIT_EPOCH.fromtimestamp(v) if False else None
                        # FIT timestamp is seconds since 1989-12-31 UTC
                        import datetime as _dt
                        p["t"] = _dt.datetime(1989, 12, 31, tzinfo=_dt.timezone.utc) + _dt.timedelta(seconds=v)
                    elif name == "position_lat":
                        p["lat"] = _semicircle_to_deg(v)
                    elif name == "position_long":
                        p["lon"] = _semicircle_to_deg(v)
                    elif name == "distance":
                        pass
                    elif name == "speed":
                        p["speed"] = v / 1000.0
                    elif name == "heart_rate":
                        p["hr"] = v
                    elif name == "power":
                        p["power"] = v
                    elif name == "cadence":
                        p["cadence"] = v
                    elif name == "altitude":
                        p["ele"] = v / 5.0 - 500.0
                if p["t"] and started_at is None:
                    started_at = p["t"]
                points.append(p)
            elif global_num == 18:  # session message
                for fid, name in _SESSION_FIELDS.items():
                    if fid in values:
                        session[name] = values[fid]
    return _finish(points, "cycling", started_at, laps=[session] if session else [])


def parse_activity(filename, data: bytes):
    name = filename.lower()
    if name.endswith(".gpx"):
        return parse_gpx(data)
    if name.endswith(".tcx"):
        return parse_tcx(data)
    if name.endswith(".fit"):
        return parse_fit(data)
    raise ValueError("unsupported file type (use .gpx, .tcx or .fit)")
