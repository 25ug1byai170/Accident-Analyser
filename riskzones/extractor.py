"""Turn any kind of input (sentences, paragraphs, CSV/Excel/JSON/GeoJSON, HTML) into
a uniform list of incident records.

Record fields:
  lat, lon        coordinates or None (resolved later by geocoding)
  place_candidates list of place strings to geocode
  text            description
  fatalities, injured  ints
  date            datetime or None
  hour            0-23 or None
  factors         list of factor keys
  source          where it came from
"""
import csv
import io
import json
import re
import zipfile
from datetime import datetime
from html.parser import HTMLParser
from xml.etree import ElementTree as ET

from .geo import valid_coord

# ---------------------------------------------------------------- factors
FACTORS = {
    "Over-speeding / rash driving": r"over[- ]?spe+d|speeding|high[- ]speed|at (?:a )?high speed|rash|reckless|negligent driving",
    "Drunk driving": r"drunk|drink(?:ing)? and driv|alcohol|intoxicat|under the influence|\bdui\b",
    "Fog / low visibility": r"\bfog|\bmist\b|low visibility|poor visibility|smog",
    "Rain / slippery road": r"\brain|wet road|slippery|\bskid|water[- ]?log|hydroplan|\bslush|\bice\b|black ice",
    "Night-time": r"\bnight|after dark|\bdark\b|\bmidnight|late[- ]night|wee hours|early hours",
    "Poor street lighting": r"street ?lights?|unlit|poorly lit|no lighting|poor lighting|without lights?",
    "No helmet / seatbelt": r"helmet|seat ?belt",
    "Potholes / bad road condition": r"pothole|bad road|damaged road|uneven|road ?works?|under construction|diversion|unrepaired|broken road|missing manhole",
    "Sharp curve / blind spot": r"sharp (?:turn|curve|bend)|blind (?:turn|curve|spot|bend)|\bcurve\b|hairpin|\bghat\b|\bbend\b",
    "Pedestrian involved": r"pedestrian|jaywalk|zebra|crossing the road|ran over|knocked down|walking on",
    "Heavy vehicle (truck/bus)": r"\btruck|\blorry|tanker|\bbus\b|trailer|container|tipper|dumper|heavy vehicle",
    "Two-wheeler involved": r"\bbike|motorcycle|motorbike|scooter|two[- ]wheeler|moped|\brider",
    "Distraction / fatigue": r"mobile phone|using (?:a )?phone|distract|drows|\bsleep|fatigue|dozed|dozing|microsleep",
    "Wrong-side / illegal manoeuvre": r"wrong side|wrong[- ]way|u-?turn|illegal|overtak|lane (?:change|cutting)|cut(?:ting)? lane",
    "Signal violation": r"red light|signal jump|jump(?:ed|ing)? (?:the )?(?:red )?signal|ignored (?:the )?signal|signal violat",
    "Stray animals": r"cattle|stray|\bcow\b|\bbull\b|\bdog\b|animal|buffalo|\bcamel",
    "Vehicle defect (brakes/tyre)": r"tyre burst|tire burst|brake fail|brakes? failed|mechanical failure|steering fail|lost control",
    "Junction / intersection": r"junction|intersection|crossroad|\bchowk|roundabout|\bcircle\b|\bsignal\b|\bcross\b",
    "Highway / expressway": r"\bnh[- ]?\d|\bsh[- ]?\d|highway|expressway|bypass|ring road|\bflyover|toll",
    "School / market zone": r"school|college|market|bazaar|crowded",
}
_FACTOR_RE = {k: re.compile(v, re.I) for k, v in FACTORS.items()}

ACCIDENT_RE = re.compile(
    r"accident|crash|collision|collid|mishap|pile-?up|overturn|capsiz|rammed|ran over|hit[- ]and[- ]run|"
    r"\bhit by\b|knocked down|\bkilled\b|\bdied\b|\bdead\b|\binjur|fatal|run over|skidd|plunged|tragedy", re.I)

WORDNUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
           "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15}
_NUM = r"(\d{1,3}|" + "|".join(WORDNUM) + r")"
_KILL = r"(?:killed|dead|died|dies|death|deaths|deceased|lost (?:their|his|her) lives?|fatalities|fatally)"
_HURT = r"(?:injured|hurt|hospitali[sz]ed|wounded|injuries|critical(?:ly)?)"


def _n(tok):
    tok = tok.lower()
    return int(tok) if tok.isdigit() else WORDNUM.get(tok, 0)


def parse_casualties(text):
    def count(word):
        best = 0
        for m in re.finditer(r"\b" + _NUM + r"\b(?:\s+[\w-]+){0,3}?\s+(?:were\s+|was\s+|got\s+|have\s+|has\s+)?" + word, text, re.I):
            best = max(best, _n(m.group(1)))
        for m in re.finditer(word + r"(?:\s+(?:of|is|at|rises to|rose to|to))?\s+" + _NUM + r"\b", text, re.I):
            best = max(best, _n(m.group(1)))
        if best == 0 and re.search(word, text, re.I):
            best = 1
        return min(best, 60)
    return count(_KILL), count(_HURT)


def detect_factors(text):
    return [k for k, rx in _FACTOR_RE.items() if rx.search(text)]


def parse_hour(text):
    m = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(a\.?m\.?|p\.?m\.?)", text, re.I)
    if m:
        h = int(m.group(1)) % 12
        if m.group(3).lower().startswith("p"):
            h += 12
        return h
    m = re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\s*(?:hrs|hours|h)?\b", text)
    if m:
        return int(m.group(1))
    if re.search(r"midnight|late night|wee hours", text, re.I):
        return 0
    if re.search(r"\bnight\b", text, re.I):
        return 22
    if re.search(r"early morning|dawn", text, re.I):
        return 5
    if re.search(r"\bmorning\b", text, re.I):
        return 8
    if re.search(r"afternoon", text, re.I):
        return 14
    if re.search(r"evening|dusk", text, re.I):
        return 18
    return None


# ---------------------------------------------------------------- places
_ROAD_WORDS = (r"Road|Rd|Highway|Expressway|Bypass|Flyover|Bridge|Junction|Circle|Chowk|Cross|Signal|Square|Street|"
               r"Marg|Nagar|Underpass|Overpass|Crossing|Toll Plaza|Toll|Ghat|Stand|Market|Station|Gate|Lane|Avenue|"
               r"Colony|Layout|Park|Mall|Hospital|Airport|Roundabout|Tunnel|Circle|Naka|Phata|Mod|Pul")
_CAP = r"[A-Z][\w'\-]*"
_COORD_RE = re.compile(r"(-?\d{1,2}\.\d{3,})\s*[,;/ ]\s*(-?\d{1,3}\.\d{3,})")
_AT_RE = re.compile(r"@(-?\d{1,2}\.\d+),(-?\d{1,3}\.\d+)")
_HWY_RE = re.compile(r"\b(?:NH|SH|N\.H\.|S\.H\.|AH|MDR|I|US|A|M)[- ]?\d{1,3}[A-Z]?\b(?:\s+(?:near|at)\s+(" + _CAP + r"(?:\s+" + _CAP + r"){0,2}))?")
_ROAD_RE = re.compile(r"\b((?:" + _CAP + r"\s+){0,4}(?:" + _ROAD_WORDS + r"))\b")
_PREP_RE = re.compile(r"\b(?:at|near|on|in|opposite|outside|around|along|between|from|towards|to)\s+(?:the\s+)?(" + _CAP + r"(?:\s+" + _CAP + r"){0,3})")
_STOP = {"The", "A", "An", "On", "In", "At", "He", "She", "It", "They", "Police", "According", "Monday", "Tuesday", "Wednesday",
         "Thursday", "Friday", "Saturday", "Sunday", "January", "February", "March", "April", "May", "June", "July",
         "August", "September", "October", "November", "December", "Two", "Three", "Four", "Five", "One", "Several",
         "Many", "Some", "Morning", "Night", "Evening", "Afternoon", "India", "Hospital Officials", "Officials", "Traffic"}


def extract_places(text):
    """Return (coords, candidates). Candidates are ordered most-specific first."""
    coords = None
    m = _AT_RE.search(text) or _COORD_RE.search(text)
    if m and valid_coord(m.group(1), m.group(2)):
        coords = (float(m.group(1)), float(m.group(2)))
    cands = []

    def add(s):
        s = s.strip(" .,'-")
        if len(s) < 3 or s in _STOP or s.split()[0] in _STOP and len(s.split()) == 1:
            return
        if s.lower() not in [c.lower() for c in cands]:
            cands.append(s)
    for m in _ROAD_RE.finditer(text):
        add(m.group(1))
    for m in _HWY_RE.finditer(text):
        add(m.group(0).split(" near ")[0].split(" at ")[0])
        if m.group(1):
            add(m.group(1))
    for m in _PREP_RE.finditer(text):
        add(m.group(1))
    return coords, cands[:5]


# ---------------------------------------------------------------- records
def make_record(text, source, lat=None, lon=None, fatalities=None, injured=None, date=None, hour=None,
                places=None, extra_factors=None, count=1):
    text = re.sub(r"\s+", " ", text or "").strip()
    f2, i2 = parse_casualties(text)
    coords, cands = extract_places(text)
    if lat is None and coords:
        lat, lon = coords
    factors = detect_factors(text)
    for x in extra_factors or []:
        if x not in factors:
            factors.append(x)
    h = hour if hour is not None else parse_hour(text)
    if h is not None and (h >= 22 or h <= 5) and "Night-time" not in factors:
        factors.append("Night-time")
    return {
        "lat": lat, "lon": lon,
        "place_candidates": (places or []) + [c for c in cands if c not in (places or [])],
        "text": text[:500],
        "fatalities": fatalities if fatalities is not None else f2,
        "injured": injured if injured is not None else i2,
        "date": date, "hour": h, "factors": factors, "source": source,
        "count": max(int(count or 1), 1),
    }


def parse_date(s):
    if not s:
        return None
    if isinstance(s, datetime):
        return s
    s = str(s).strip()
    for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%d-%m-%Y", "%d/%m/%Y", "%m/%d/%Y",
                "%d %b %Y", "%d %B %Y", "%b %d, %Y", "%B %d, %Y", "%a, %d %b %Y %H:%M:%S %Z", "%a, %d %b %Y %H:%M:%S GMT",
                "%Y-%m-%dT%H:%M:%SZ", "%d-%m-%y", "%d/%m/%y"):
        try:
            return datetime.strptime(s[:len(s)], fmt)
        except ValueError:
            continue
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        try:
            return datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            pass
    return None


# ---------------------------------------------------------------- free text
def records_from_text(text, source="text"):
    out = []
    paras = [p for p in re.split(r"\n\s*\n|\r\n\s*\r\n", text) if p.strip()]
    if len(paras) == 1 and "\n" in text and len(text) < 20000:
        paras = [p for p in text.split("\n") if p.strip()]  # one incident per line
    for para in paras:
        sents = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'])", para.strip())
        _, para_places = extract_places(para)
        para_coords, _ = extract_places(para)
        i = 0
        while i < len(sents):
            s = sents[i]
            if ACCIDENT_RE.search(s):
                chunk = [s]
                j = i + 1
                while j < len(sents) and j <= i + 2 and not ACCIDENT_RE.search(sents[j]):
                    chunk.append(sents[j])
                    j += 1
                rec = make_record(" ".join(chunk), source)
                if rec["lat"] is None and para_coords:
                    rec["lat"], rec["lon"] = para_coords
                if not rec["place_candidates"]:
                    rec["place_candidates"] = para_places
                out.append(rec)
                i = j
            else:
                i += 1
    return out


# ---------------------------------------------------------------- tabular
_COLS = {
    "approx_lat": r"^approx_?lat$", "approx_lon": r"^approx_?lon$",
    "lat": r"^(lat|latitude|y|lat_deg)$", "lon": r"^(lon|lng|long|longitude|x|lon_deg)$",
    "killed": r"kill|fatal|death|dead|died|deceased",
    "injured": r"injur|grievous|hurt|hospital|wound",
    "date": r"date|time_?stamp|datetime|accident_?date|reported",
    "time": r"^(time|hour|accident_?time)$",
    "count": r"^(incident_?count|accidents|no_?of_?accidents|accident_?count|cases|num_?accidents)$",
    "place": r"location|place|address|spot|area|locality|junction|road|street|landmark|ps_?name|police_?station|site|name",
    "text": r"desc|cause|remark|narrat|detail|summary|brief|comment|factor|weather|note|title|headline|vehicle|type",
    "severity": r"severity|class",
    "url": r"^(url|link|source_?url)$",
}


def _match_cols(headers):
    m = {k: [] for k in _COLS}
    for h in headers:
        hl = (h or "").strip().lower()
        for k, rx in _COLS.items():
            if re.search(rx, hl):
                m[k].append(h)
                break
    return m


def _num(v):
    try:
        return int(float(str(v).strip()))
    except (ValueError, TypeError):
        return None


def records_from_rows(rows, source="table", area_hint=""):
    if not rows:
        return []
    cols = _match_cols(list(rows[0].keys()))
    out = []
    for r in rows:
        lat = lon = None
        for h in cols["lat"][:1]:
            try:
                lat = float(r.get(h))
            except (TypeError, ValueError):
                pass
        for h in cols["lon"][:1]:
            try:
                lon = float(r.get(h))
            except (TypeError, ValueError):
                pass
        if not valid_coord(lat, lon):
            lat = lon = None
        kill = sum(_num(r.get(h)) or 0 for h in cols["killed"]) if cols["killed"] else None
        inj = sum(_num(r.get(h)) or 0 for h in cols["injured"]) if cols["injured"] else None
        place_vals = [str(r.get(h)).strip() for h in cols["place"] if r.get(h) not in (None, "")]
        text_vals = [str(r.get(h)) for h in cols["text"] if r.get(h) not in (None, "")]
        sev = " ".join(str(r.get(h)) for h in cols["severity"] if r.get(h))
        date = next((parse_date(r.get(h)) for h in cols["date"] if parse_date(r.get(h))), None)
        hour = None
        for h in cols["time"]:
            v = str(r.get(h) or "")
            m = re.match(r"(\d{1,2})", v)
            if m and 0 <= int(m.group(1)) <= 23:
                hour = int(m.group(1))
        # factors come from descriptive text only, not from place names ("... Junction")
        blob = ". ".join(text_vals) if text_vals else ". ".join(place_vals)
        if sev:
            blob += ". " + sev
        if re.search(r"fatal|killed", sev, re.I) and not kill:
            kill = 1
        if re.search(r"grievous|serious|injur", sev, re.I) and not inj:
            inj = 1
        if not blob.strip() and lat is None:
            blob = " ".join(str(v) for v in r.values() if v)
        cnt = 1
        for h in cols["count"][:1]:
            cnt = _num(r.get(h)) or 1
        rec = make_record(blob + ".", source, lat, lon, kill, inj, date, hour, places=place_vals, count=cnt)
        try:
            alat, alon = float(r.get(cols["approx_lat"][0])), float(r.get(cols["approx_lon"][0]))
            if valid_coord(alat, alon):
                rec["approx"] = (alat, alon)
        except (IndexError, TypeError, ValueError):
            pass
        for h in cols["url"][:1]:
            rec["link"] = str(r.get(h) or "")
        out.append(rec)
    return out


def _xlsx_rows(data):
    z = zipfile.ZipFile(io.BytesIO(data))
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    shared = []
    if "xl/sharedStrings.xml" in z.namelist():
        root = ET.fromstring(z.read("xl/sharedStrings.xml"))
        for si in root.findall("m:si", ns):
            shared.append("".join(t.text or "" for t in si.iter("{%s}t" % ns["m"])))
    sheets = sorted(n for n in z.namelist() if n.startswith("xl/worksheets/sheet"))
    allrows = []
    for sh in sheets[:3]:
        root = ET.fromstring(z.read(sh))
        grid = []
        for row in root.iter("{%s}row" % ns["m"]):
            cells = {}
            for c in row.findall("m:c", ns):
                ref = c.get("r", "")
                letters = re.match(r"[A-Z]+", ref).group(0)
                idx = 0
                for ch in letters:
                    idx = idx * 26 + ord(ch) - 64
                v = c.find("m:v", ns)
                t = c.get("t")
                if t == "s" and v is not None:
                    val = shared[int(v.text)]
                elif t == "inlineStr":
                    val = "".join(x.text or "" for x in c.iter("{%s}t" % ns["m"]))
                else:
                    val = v.text if v is not None else ""
                cells[idx] = val
            if cells:
                grid.append(cells)
        if len(grid) < 2:
            continue
        width = max(max(r) for r in grid)
        header = [grid[0].get(i, "col%d" % i) for i in range(1, width + 1)]
        for r in grid[1:]:
            allrows.append({header[i - 1]: r.get(i, "") for i in range(1, width + 1)})
    return allrows


# ---------------------------------------------------------------- html
class _Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "nav", "footer", "header", "noscript", "svg"):
            self.skip += 1
        if tag in ("p", "br", "div", "li", "h1", "h2", "h3", "tr"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "nav", "footer", "header", "noscript", "svg") and self.skip:
            self.skip -= 1

    def handle_data(self, d):
        if not self.skip and d.strip():
            self.parts.append(d.strip() + " ")


def html_to_text(html):
    p = _Text()
    try:
        p.feed(html)
    except Exception:
        pass
    return re.sub(r"\n\s*\n+", "\n\n", "".join(p.parts))


# ---------------------------------------------------------------- dispatcher
def _decode(data):
    for enc in ("utf-8-sig", "utf-16", "cp1252", "latin-1"):
        try:
            return data.decode(enc)
        except (UnicodeDecodeError, UnicodeError):
            continue
    return data.decode("utf-8", "replace")


def records_from_geojson(obj, source):
    out = []
    for f in obj.get("features", []):
        props = f.get("properties") or {}
        g = f.get("geometry") or {}
        lat = lon = None
        if g.get("type") == "Point":
            lon, lat = g["coordinates"][:2]
        blob = ". ".join(str(v) for v in props.values() if isinstance(v, (str, int, float)))
        out.append(make_record(blob, source, lat, lon,
                               _num(next((v for k, v in props.items() if re.search("kill|fatal|dead", k, re.I)), None)),
                               _num(next((v for k, v in props.items() if re.search("injur", k, re.I)), None))))
    return out


def parse_any(name, data, area_hint=""):
    """Parse an uploaded file or blob of bytes by sniffing its content."""
    lower = (name or "").lower()
    source = "file:" + (name or "upload")
    if lower.endswith((".xlsx", ".xlsm")) or data[:2] == b"PK":
        try:
            return records_from_rows(_xlsx_rows(data), source, area_hint)
        except Exception as e:
            raise ValueError("Could not read Excel file: %s" % e)
    text = _decode(data)
    stripped = text.lstrip()
    if lower.endswith((".json", ".geojson")) or stripped[:1] in "[{":
        try:
            obj = json.loads(text)
            if isinstance(obj, dict) and "features" in obj:
                return records_from_geojson(obj, source)
            if isinstance(obj, dict):
                for v in obj.values():
                    if isinstance(v, list) and v and isinstance(v[0], dict):
                        obj = v
                        break
            if isinstance(obj, list) and obj and isinstance(obj[0], dict):
                flat = [{k: (json.dumps(v) if isinstance(v, (dict, list)) else v) for k, v in r.items()} for r in obj]
                return records_from_rows(flat, source, area_hint)
            if isinstance(obj, list):
                return records_from_text("\n".join(str(x) for x in obj), source)
        except ValueError:
            pass
    if stripped[:15].lower().startswith(("<!doctype", "<html")) or "<body" in stripped[:2000].lower():
        return records_from_text(html_to_text(text), source)
    # CSV / TSV sniffing: needs a consistent delimiter across the first lines
    lines = [l for l in text.splitlines() if l.strip()][:20]
    if len(lines) >= 2:
        for delim in (",", "\t", ";", "|"):
            try:
                parsed = list(csv.reader(io.StringIO("\n".join(lines[:10])), delimiter=delim))
            except csv.Error:
                continue
            widths = [len(r) for r in parsed]
            header = parsed[0]
            looks_tabular = (
                widths[0] >= 2 and widths.count(widths[0]) >= max(2, int(0.8 * len(widths)))
                and all(len(h) <= 40 and not re.search(r"[.!?]$", h.strip()) for h in header)
                and all(h.strip() for h in header))
            if looks_tabular:
                rows = list(csv.DictReader(io.StringIO(text), delimiter=delim))
                if rows and None not in rows[0]:
                    return records_from_rows(rows, source, area_hint)
    return records_from_text(text, source)
