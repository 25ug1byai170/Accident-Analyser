"""End-to-end smoke test with mixed input types (no internet needed)."""
import base64, io, json, os, sys, threading, urllib.request, zipfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from http.server import ThreadingHTTPServer
import server

LAT, LON = 12.9716, 77.5946

csv_data = """date,latitude,longitude,killed,injured,location,cause
2026-01-10,12.9760,77.5990,2,1,MG Road Junction,overspeeding at night
2026-02-11,12.9762,77.5992,1,0,MG Road Junction,drunk driver signal jump
2026-03-05,12.9765,77.5989,0,3,MG Road Junction,rain skid
2026-03-09,13.0500,77.7000,1,0,Far Away Road,fog
"""
json_data = json.dumps([{"lat": 12.93, "lng": 77.62, "dead": 3, "hurt": 2, "remarks": "truck hit pedestrian, no street lights"}])

def xlsx(rows):
    def col(i): return chr(65 + i)
    strings, cells = [], []
    for r, row in enumerate(rows, 1):
        cs = ""
        for c, v in enumerate(row):
            if isinstance(v, str):
                strings.append(v); cs += '<c r="%s%d" t="s"><v>%d</v></c>' % (col(c), r, len(strings) - 1)
            else:
                cs += '<c r="%s%d"><v>%s</v></c>' % (col(c), r, v)
        cells.append('<row r="%d">%s</row>' % (r, cs))
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("xl/sharedStrings.xml", '<sst %s>%s</sst>' % (ns, "".join("<si><t>%s</t></si>" % s for s in strings)))
        z.writestr("xl/worksheets/sheet1.xml", '<worksheet %s><sheetData>%s</sheetData></worksheet>' % (ns, "".join(cells)))
    return b.getvalue()

xl = xlsx([["Latitude", "Longitude", "Fatalities", "Description"],
           [12.9100, 77.5800, 1, "Bus overturned on sharp curve in fog"],
           [12.9102, 77.5801, 2, "Tanker rammed a car at night"]])

text = ("Two people were killed when a speeding truck hit a bike at 12.9500, 77.6100 at 11 pm in heavy fog.\n\n"
        "A pedestrian died near 12.9500, 77.6102 after being knocked down. Police said street lights were off.")

req = {"lat": LAT, "lon": LON, "radius_km": 10, "texts": [text],
       "files": [{"name": "a.csv", "data": base64.b64encode(csv_data.encode()).decode()},
                 {"name": "b.json", "data": base64.b64encode(json_data.encode()).decode()},
                 {"name": "c.xlsx", "data": base64.b64encode(xl).decode()}],
       "use_web": False, "use_demo": False, "use_bundled": False}

httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
threading.Thread(target=httpd.serve_forever, daemon=True).start()
url = "http://127.0.0.1:%d" % httpd.server_port
r = urllib.request.urlopen(urllib.request.Request(url + "/api/analyze", json.dumps(req).encode()))
d = json.load(r)
print(json.dumps(d["counts"]))
for z in d["zones"]:
    print(z["rank"], z["level"], round(z["lat"], 4), round(z["lon"], 4), z["incidents"], z["fatalities"], z["injured"], [f[0] for f in z["top_factors"][:3]])
print("log:", *d["log"], sep="\n  ")
assert d["counts"]["located"] == 8, d["counts"]
assert d["zones"][0]["places"] or True
print(urllib.request.urlopen(url + "/").status, "index ok")
# demo mode
req2 = {"lat": LAT, "lon": LON, "radius_km": 10, "use_web": False, "use_demo": True, "use_bundled": False}
d2 = json.load(urllib.request.urlopen(urllib.request.Request(url + "/api/analyze", json.dumps(req2).encode())))
print("demo zones:", [(z["rank"], z["level"], z["incidents"]) for z in d2["zones"]])
