#!/usr/bin/env python3
"""Accident Risk Zone Analyzer - local web server (Python standard library only).

Run:  python3 server.py [--port 8000]   (Windows: python server.py, or double-click run.bat)
Open: http://localhost:8000
"""
import argparse
import base64
import json
import os
import sys
import threading
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from riskzones import analyzer, collector, demo, extractor
from riskzones.geocoder import Geocoder

STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
MAX_BODY = 60 * 1024 * 1024


def analyze(req):
    lat, lon = float(req["lat"]), float(req["lon"])
    radius_km = max(0.5, min(float(req.get("radius_km", 10)), 25))
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("Invalid coordinates")
    log = []
    geo = Geocoder(lat, lon, radius_km)
    area = geo.reverse_area()
    if not area and str(req.get("area_name", "")).strip():
        area = geo.area_hint = str(req["area_name"]).strip()[:120]
        log.append("reverse geocoding failed; using area name you entered")
    log.append("study area: %s" % (area or "unknown (offline?)"))
    records = []

    for t in req.get("texts", []):
        if t.strip():
            records += extractor.parse_any("pasted.txt", t.encode("utf-8"), area)
    for f in req.get("files", []):
        try:
            recs = extractor.parse_any(f.get("name", ""), base64.b64decode(f["data"]), area)
            log.append("file %s -> %d incidents" % (f.get("name"), len(recs)))
            records += recs
        except Exception as e:
            log.append("file %s skipped: %s" % (f.get("name"), e))
    if req.get("use_bundled", True):
        data_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
        for fn in sorted(os.listdir(data_dir)) if os.path.isdir(data_dir) else []:
            if fn.endswith(".csv") and not fn.startswith("geocache"):
                with open(os.path.join(data_dir, fn), "rb") as fh:
                    recs = extractor.parse_any(fn, fh.read(), area)
                log.append("bundled dataset %s -> %d records" % (fn, len(recs)))
                records += recs
    if req.get("urls"):
        records += collector.collect_urls(req["urls"], area, log)
    if req.get("use_web", True):
        if area:
            records += collector.collect_news(area, geo.city_name(), log)
        else:
            log.append("web collection skipped: could not determine area name (no internet?)")
    if req.get("use_demo"):
        records += demo.demo_records(lat, lon, radius_km)
        log.append("added SYNTHETIC demo incidents (not real data)")
    if not records:
        log.append("no data found. Paste/upload data, supply URLs, or check your internet connection.")
    return analyzer.run(records, geo, (lat, lon), radius_km, log)


class Handler(BaseHTTPRequestHandler):
    server_version = "RiskZones/1.0"

    def _send(self, code, body, ctype="application/json"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, default=str).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            path = "/index.html"
        full = os.path.normpath(os.path.join(STATIC, path.lstrip("/")))
        if not full.startswith(STATIC) or not os.path.isfile(full):
            return self._send(404, b"Not found", "text/plain")
        ctype = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css"}.get(
            os.path.splitext(full)[1], "application/octet-stream")
        with open(full, "rb") as f:
            self._send(200, f.read(), ctype)

    def do_POST(self):
        if self.path != "/api/analyze":
            return self._send(404, {"error": "not found"})
        try:
            n = int(self.headers.get("Content-Length", 0))
            if n > MAX_BODY:
                return self._send(413, {"error": "request too large"})
            req = json.loads(self.rfile.read(n) or b"{}")
            self._send(200, analyze(req))
        except (KeyError, ValueError) as e:
            self._send(400, {"error": "Bad request: %s" % e})
        except Exception:
            traceback.print_exc()
            self._send(500, {"error": "Internal error, see server console"})

    def log_message(self, fmt, *args):
        sys.stderr.write("%s\n" % (fmt % args))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--no-browser", action="store_true", help="do not open the browser automatically")
    a = ap.parse_args()
    if sys.version_info < (3, 7):
        sys.exit("Python 3.7 or newer is required (found %s)" % sys.version.split()[0])
    httpd = None
    for port in [a.port] + list(range(a.port + 1, a.port + 11)):
        try:
            httpd = ThreadingHTTPServer((a.host, port), Handler)
            break
        except OSError:
            print("Port %d is busy, trying %d" % (port, port + 1))
    if httpd is None:
        sys.exit("No free port found. Run with --port <number>.")
    url = "http://%s:%d" % ("localhost" if a.host in ("127.0.0.1", "0.0.0.0") else a.host, httpd.server_port)
    print("Accident Risk Zone Analyzer is running.")
    print("Open this address in your browser: %s" % url)
    print("Keep this window open while using the app. Press Ctrl+C to stop.")
    if not a.no_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("Stopped.")


if __name__ == "__main__":
    main()
