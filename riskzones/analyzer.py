"""Locate incidents, cluster them into zones and score risk."""
import math
import re
from collections import Counter, defaultdict
from datetime import datetime

from .geo import haversine_m, valid_coord

CLUSTER_EPS_M = 300.0


def incident_weight(r, now=None):
    """Severity-weighted count (fatal-heavy, similar to EPDO indices) with recency decay."""
    n = r.get("count", 1)
    w = n + 6.0 * min(r["fatalities"], 10 * n) + 2.0 * min(r["injured"], 20 * n) ** 0.8
    d = r.get("date")
    if d:
        now = now or datetime.now()
        age_days = max((now - d.replace(tzinfo=None)).days, 0)
        w *= 0.35 + 0.65 * math.exp(-age_days / 730.0)
    return w


def _norm(s):
    return re.sub(r"\W+", " ", s.lower()).strip()


def dedupe(records):
    """Drop repeated reports of the same event (same text / near-identical wording)."""
    kept, sigs = [], []
    for r in records:
        if r["source"].startswith(("file:", "demo:")):
            kept.append(r)  # structured rows are distinct events; never merge them
            continue
        toks = set(_norm(r["text"]).split())
        dup = False
        for s, rr in sigs:
            inter = len(toks & s)
            if toks and s and inter / max(len(toks | s), 1) > 0.6:
                if r.get("lat") is None or rr.get("lat") is None or haversine_m(r["lat"], r["lon"], rr["lat"], rr["lon"]) < 400:
                    dup = True
                    break
        if not dup:
            kept.append(r)
            sigs.append((toks, r))
    return kept


def locate(records, geocoder, center, radius_m, log):
    """Fill coordinates by geocoding place strings; keep only incidents inside the radius."""
    located, unlocated, outside, approx = [], [], 0, 0
    for r in records:
        if r["lat"] is not None and valid_coord(r["lat"], r["lon"]):
            pass
        else:
            r["lat"] = r["lon"] = None
            for cand in r.get("place_candidates", []):
                q = cand if ("," in cand or not geocoder.area_hint) else "%s, %s" % (cand, geocoder.city_name() or geocoder.area_hint)
                pt = geocoder.search(q)
                if pt:
                    r["lat"], r["lon"] = pt
                    r["place"] = cand
                    break
        if r["lat"] is None and r.get("approx"):
            r["lat"], r["lon"] = r["approx"]
            r["place"] = (r.get("place_candidates") or [""])[0]
            approx += 1
        if r["lat"] is None:
            unlocated.append(r)
            continue
        if haversine_m(center[0], center[1], r["lat"], r["lon"]) > radius_m:
            outside += 1
            continue
        r.setdefault("place", (r.get("place_candidates") or [""])[0])
        located.append(r)
    if approx:
        log.append("%d incidents used approximate bundled coordinates (geocoding unavailable)" % approx)
    log.append("located %d incidents inside radius, %d outside radius, %d could not be placed"
               % (len(located), outside, len(unlocated)))
    return located, unlocated


def cluster(points, eps=CLUSTER_EPS_M):
    """Single-linkage clustering with a grid index; points are dicts with lat/lon."""
    n = len(points)
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    if not n:
        return []
    lat0 = sum(p["lat"] for p in points) / n
    kx = 111320.0 * math.cos(math.radians(lat0))
    ky = 110574.0
    cell = defaultdict(list)
    for i, p in enumerate(points):
        p["_x"], p["_y"] = p["lon"] * kx, p["lat"] * ky
        cell[(int(p["_x"] // eps), int(p["_y"] // eps))].append(i)
    for (cx, cy), idxs in cell.items():
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for j in cell.get((cx + dx, cy + dy), ()):
                    for i in idxs:
                        if i < j and math.hypot(points[i]["_x"] - points[j]["_x"], points[i]["_y"] - points[j]["_y"]) <= eps:
                            a, b = find(i), find(j)
                            if a != b:
                                parent[a] = b
    groups = defaultdict(list)
    for i in range(n):
        groups[find(i)].append(points[i])
    return list(groups.values())


def build_zones(located):
    for r in located:
        r["weight"] = incident_weight(r)
    zones = []
    for g in cluster(located):
        wsum = sum(r["weight"] for r in g)
        lat = sum(r["lat"] * r["weight"] for r in g) / wsum
        lon = sum(r["lon"] * r["weight"] for r in g) / wsum
        radius = max([haversine_m(lat, lon, r["lat"], r["lon"]) for r in g] + [80.0]) + 40
        factors = Counter(f for r in g for f in r["factors"])
        hours = [r["hour"] for r in g if r["hour"] is not None]
        places = Counter(r.get("place") for r in g if r.get("place"))
        sources = sorted({r["source"].split(":")[0] for r in g})
        zones.append({
            "lat": lat, "lon": lon, "radius_m": radius, "score": wsum,
            "incidents": sum(r.get("count", 1) for r in g),
            "fatalities": sum(r["fatalities"] for r in g),
            "injured": sum(r["injured"] for r in g),
            "top_factors": factors.most_common(5),
            "peak_hours": _peak(hours),
            "places": [p for p, _ in places.most_common(3)],
            "sources": sources,
            "evidence": [{"text": r["text"][:220], "source": r["source"], "link": r.get("link", ""),
                          "date": r["date"].strftime("%Y-%m-%d") if r.get("date") else ""} for r in
                         sorted(g, key=lambda r: -r["weight"])[:4]],
        })
    zones.sort(key=lambda z: -z["score"])
    top = zones[0]["score"] if zones else 1
    for i, z in enumerate(zones, 1):
        z["rank"] = i
        ratio = z["score"] / top
        if (z["fatalities"] >= 3 or z["incidents"] >= 5 or ratio >= 0.66) and z["score"] >= 8:
            lvl = "High"
        elif z["incidents"] >= 2 or ratio >= 0.33 or z["fatalities"] >= 1:
            lvl = "Medium"
        else:
            lvl = "Low"
        z["level"] = lvl
        # confidence grows with the number of incidents and independent source types
        z["confidence"] = round(min(1.0, 0.25 * z["incidents"] ** 0.5 + 0.15 * len(z["sources"])), 2)
    return zones


def _peak(hours):
    if not hours:
        return ""
    buckets = {"Night (22:00-05:00)": 0, "Morning peak (06:00-10:00)": 0, "Midday (10:00-16:00)": 0,
               "Evening peak (16:00-22:00)": 0}
    for h in hours:
        if h >= 22 or h < 5:
            buckets["Night (22:00-05:00)"] += 1
        elif h < 10:
            buckets["Morning peak (06:00-10:00)"] += 1
        elif h < 16:
            buckets["Midday (10:00-16:00)"] += 1
        else:
            buckets["Evening peak (16:00-22:00)"] += 1
    return max(buckets, key=buckets.get)


def run(records, geocoder, center, radius_km, log):
    radius_m = radius_km * 1000.0
    total_in = len(records)
    records = dedupe(records)
    log.append("%d reports collected, %d after removing duplicates" % (total_in, len(records)))
    located, unlocated = locate(records, geocoder, center, radius_m, log)
    zones = build_zones(located)
    factor_stats = Counter(f for r in located + unlocated for f in r["factors"])
    out_inc = [{"lat": r["lat"], "lon": r["lon"], "weight": round(r["weight"], 1), "fatalities": r["fatalities"],
                "injured": r["injured"], "place": r.get("place", ""), "text": r["text"][:200],
                "source": r["source"]} for r in located]
    return {
        "center": {"lat": center[0], "lon": center[1]}, "radius_km": radius_km,
        "zones": zones, "incidents": out_inc,
        "factor_stats": factor_stats.most_common(12),
        "counts": {"reports": len(records), "located": len(located), "unlocated": len(unlocated),
                   "fatalities": sum(r["fatalities"] for r in located),
                   "injured": sum(r["injured"] for r in located)},
        "unlocated_samples": [r["text"][:160] for r in unlocated[:5]],
        "log": log,
    }
