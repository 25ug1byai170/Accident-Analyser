"""Geocoding via OpenStreetMap Nominatim, with an on-disk cache and rate limiting.

Nominatim's usage policy: max 1 request/second, identify the app, cache results.
"""
import json
import os
import threading
import time
import urllib.parse
import urllib.request

from .geo import bbox

UA = "AccidentRiskZones/1.0 (local research tool)"
CACHE_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "geocache.json")

_lock = threading.Lock()
_last_call = [0.0]
_cache = None


def _load():
    global _cache
    if _cache is None:
        try:
            with open(CACHE_PATH, encoding="utf-8") as f:
                _cache = json.load(f)
        except (OSError, ValueError):
            _cache = {}
    return _cache


def _save():
    try:
        os.makedirs(os.path.dirname(CACHE_PATH), exist_ok=True)
        with open(CACHE_PATH, "w", encoding="utf-8") as f:
            json.dump(_cache, f)
    except OSError:
        pass


def _get(url, timeout=10):
    with _lock:
        wait = 1.1 - (time.time() - _last_call[0])
        if wait > 0:
            time.sleep(wait)
        _last_call[0] = time.time()
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


class Geocoder:
    def __init__(self, center_lat, center_lon, radius_km, max_calls=150):
        self.lat, self.lon, self.radius_km = center_lat, center_lon, radius_km
        self.box = bbox(center_lat, center_lon, radius_km * 1.3)
        self.calls_left = max_calls
        self.offline = False
        self.area_hint = ""

    def reverse_area(self):
        """Return a human readable area name for the user's coordinates."""
        cache = _load()
        key = "rev:%.3f,%.3f" % (self.lat, self.lon)
        if key in cache:
            self.area_hint = cache[key]
            return self.area_hint
        try:
            url = "https://nominatim.openstreetmap.org/reverse?" + urllib.parse.urlencode(
                {"format": "jsonv2", "lat": self.lat, "lon": self.lon, "zoom": 14})
            data = _get(url)
            a = data.get("address", {})
            local = a.get("suburb") or a.get("city_district") or a.get("neighbourhood") or a.get("town") or a.get("village") or ""
            city = a.get("city") or a.get("town") or a.get("county") or a.get("state_district") or ""
            state = a.get("state", "")
            parts = []
            for p in (local, city, state):
                if p and p not in parts:
                    parts.append(p)
            self.area_hint = ", ".join(parts)
            cache[key] = self.area_hint
            _save()
        except Exception:
            pass  # area name unavailable; place searches are still attempted
        return self.area_hint

    def city_name(self):
        parts = [p.strip() for p in self.area_hint.split(",") if p.strip()]
        return parts[1] if len(parts) >= 2 else (parts[0] if parts else "")

    def search(self, place):
        """Geocode `place` inside the study area. Returns (lat, lon) or None."""
        if self.offline or not place:
            return None
        cache = _load()
        key = "q:%s|%.2f,%.2f,%d" % (place.lower().strip(), self.lat, self.lon, self.radius_km)
        if key in cache:
            v = cache[key]
            return tuple(v) if v else None
        if self.calls_left <= 0:
            return None
        self.calls_left -= 1
        s, w, n, e = self.box
        try:
            url = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode({
                "format": "jsonv2", "limit": 1, "q": place,
                "viewbox": "%f,%f,%f,%f" % (w, n, e, s), "bounded": 1})
            data = _get(url)
        except Exception:
            self.fails = getattr(self, "fails", 0) + 1
            if self.fails >= 3:  # give up after repeated failures (no internet)
                self.offline = True
            return None
        self.fails = 0
        res = (float(data[0]["lat"]), float(data[0]["lon"])) if data else None
        cache[key] = list(res) if res else None
        _save()
        return res
