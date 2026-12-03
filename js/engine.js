/* Accident Risk Zone Analyzer - browser engine.
 * JavaScript port of riskzones/ (extractor, geocoder, analyzer). Runs fully in the browser.
 * Also loadable in Node for testing (module.exports).
 */
(function (root) {
  'use strict';

  // ------------------------------------------------------------------ geometry
  const R = 6371000;
  const rad = d => d * Math.PI / 180;
  function haversine(lat1, lon1, lat2, lon2) {
    const dp = rad(lat2 - lat1), dl = rad(lon2 - lon1);
    const a = Math.sin(dp / 2) ** 2 + Math.cos(rad(lat1)) * Math.cos(rad(lat2)) * Math.sin(dl / 2) ** 2;
    return 2 * R * Math.asin(Math.sqrt(a));
  }
  function bbox(lat, lon, km) {
    const dlat = km / 111.32, dlon = km / (111.32 * Math.max(Math.cos(rad(lat)), 0.01));
    return [lat - dlat, lon - dlon, lat + dlat, lon + dlon];
  }
  function validCoord(lat, lon) {
    lat = parseFloat(lat); lon = parseFloat(lon);
    return isFinite(lat) && isFinite(lon) && lat >= -90 && lat <= 90 && lon >= -180 && lon <= 180 && !(lat === 0 && lon === 0);
  }

  // ------------------------------------------------------------------ factors
  const FACTORS = {
    'Over-speeding / rash driving': /over[- ]?spe+d|speeding|high[- ]speed|at (?:a )?high speed|rash|reckless|negligent driving/i,
    'Drunk driving': /drunk|drink(?:ing)? and driv|alcohol|intoxicat|under the influence|\bdui\b/i,
    'Fog / low visibility': /\bfog|\bmist\b|low visibility|poor visibility|smog/i,
    'Rain / slippery road': /\brain|wet road|slippery|\bskid|water[- ]?log|hydroplan|\bslush|\bice\b|black ice/i,
    'Night-time': /\bnight|after dark|\bdark\b|\bmidnight|late[- ]night|wee hours|early hours/i,
    'Poor street lighting': /street ?lights?|unlit|poorly lit|no lighting|poor lighting|without lights?/i,
    'No helmet / seatbelt': /helmet|seat ?belt/i,
    'Potholes / bad road condition': /pothole|bad road|damaged road|uneven|road ?works?|under construction|diversion|unrepaired|broken road|missing manhole|bad patch/i,
    'Sharp curve / blind spot': /sharp (?:turn|curve|bend)|blind (?:turn|curve|spot|bend)|\bcurve\b|hairpin|\bghat\b|\bbend\b/i,
    'Pedestrian involved': /pedestrian|jaywalk|zebra|crossing the road|crossing (?:the )?highway|ran over|knocked down|walking on/i,
    'Heavy vehicle (truck/bus)': /\btruck|\blorry|tanker|\bbus\b|trailer|container|tipper|dumper|heavy vehicle|canter/i,
    'Two-wheeler involved': /\bbike|motorcycle|motorbike|scooter|two[- ]wheeler|moped|\brider/i,
    'Distraction / fatigue': /mobile phone|using (?:a )?phone|distract|drows|\bsleep|fatigue|dozed|dozing|microsleep/i,
    'Wrong-side / illegal manoeuvre': /wrong side|wrong[- ]way|u-?turn|illegal|overtak|lane (?:change|cutting)|cut(?:ting)? lane|stunt/i,
    'Signal violation': /red light|signal jump|jump(?:ed|ing)? (?:the )?(?:red )?signal|ignored (?:the )?signal|signal violat/i,
    'Stray animals': /cattle|stray|\bcow\b|\bbull\b|\bdog\b|animal|buffalo|\bcamel/i,
    'Vehicle defect (brakes/tyre)': /tyre burst|tire burst|brake fail|brakes? failed|mechanical failure|steering fail|lost control/i,
    'Junction / intersection': /junction|intersection|crossroad|\bchowk|roundabout|\bcircle\b|\bsignal\b|\bcross\b/i,
    'Highway / expressway': /\bnh[- ]?\d|\bsh[- ]?\d|highway|expressway|bypass|ring road|\bflyover|toll/i,
    'School / market zone': /school|college|market|bazaar|crowded/i,
  };
  const ACCIDENT_RE = /accident|crash|collision|collid|mishap|pile-?up|overturn|capsiz|rammed|ran over|hit[- ]and[- ]run|\bhit by\b|knocked down|\bkilled\b|\bdied\b|\bdead\b|\binjur|fatal|run over|skidd|plunged|tragedy|crushed/i;

  const WORDNUM = {one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10,
    eleven: 11, twelve: 12, thirteen: 13, fourteen: 14, fifteen: 15};
  const NUM = '(\\d{1,3}|' + Object.keys(WORDNUM).join('|') + ')';
  const KILL = '(?:killed|dead|died|dies|death|deaths|deceased|lost (?:their|his|her) lives?|fatalities|fatally|crushed to death)';
  const HURT = '(?:injured|hurt|hospitali[sz]ed|wounded|injuries|critical(?:ly)?)';
  const n = t => /^\d+$/.test(t) ? parseInt(t, 10) : (WORDNUM[t.toLowerCase()] || 0);

  function parseCasualties(text) {
    function count(word) {
      let best = 0, m;
      const r1 = new RegExp('\\b' + NUM + '\\b(?:\\s+[\\w-]+){0,3}?\\s+(?:were\\s+|was\\s+|got\\s+|have\\s+|has\\s+)?' + word, 'gi');
      while ((m = r1.exec(text))) best = Math.max(best, n(m[1]));
      const r2 = new RegExp(word + '(?:\\s+(?:of|is|at|rises to|rose to|to))?\\s+' + NUM + '\\b', 'gi');
      while ((m = r2.exec(text))) best = Math.max(best, n(m[1]));
      if (best === 0 && new RegExp(word, 'i').test(text)) best = 1;
      return Math.min(best, 60);
    }
    return [count(KILL), count(HURT)];
  }
  const detectFactors = text => Object.keys(FACTORS).filter(k => FACTORS[k].test(text));

  function parseHour(text) {
    let m = /\b(\d{1,2})(?:[:.](\d{2}))?\s*(a\.?m\.?|p\.?m\.?)/i.exec(text);
    if (m) { let h = parseInt(m[1], 10) % 12; if (/^p/i.test(m[3])) h += 12; return h; }
    m = /\b([01]?\d|2[0-3]):([0-5]\d)\s*(?:hrs|hours|h)?\b/.exec(text);
    if (m) return parseInt(m[1], 10);
    if (/midnight|late night|wee hours/i.test(text)) return 0;
    if (/\bnight\b/i.test(text)) return 22;
    if (/early morning|dawn|early hours/i.test(text)) return 5;
    if (/\bmorning\b/i.test(text)) return 8;
    if (/afternoon/i.test(text)) return 14;
    if (/evening|dusk/i.test(text)) return 18;
    return null;
  }

  // ------------------------------------------------------------------ places
  const ROAD_WORDS = 'Road|Rd|Highway|Expressway|Bypass|Flyover|Bridge|Junction|Circle|Chowk|Cross|Signal|Square|Street|' +
    'Marg|Nagar|Underpass|Overpass|Crossing|Toll Plaza|Toll|Ghat|Stand|Market|Station|Gate|Lane|Avenue|' +
    'Colony|Layout|Park|Mall|Hospital|Airport|Roundabout|Tunnel|Naka|Phata|Mod|Pul';
  const CAP = "[A-Z][\\w'\\-]*";
  const COORD_RE = /(-?\d{1,2}\.\d{3,})\s*[,;/ ]\s*(-?\d{1,3}\.\d{3,})/;
  const AT_RE = /@(-?\d{1,2}\.\d+),(-?\d{1,3}\.\d+)/;
  const HWY_RE = new RegExp('\\b(?:NH|SH|N\\.H\\.|S\\.H\\.|AH|MDR)[- ]?\\d{1,3}[A-Z]?\\b(?:\\s+(?:near|at)\\s+(' + CAP + '(?:\\s+' + CAP + '){0,2}))?', 'g');
  const ROAD_RE = new RegExp('\\b((?:' + CAP + '\\s+){0,4}(?:' + ROAD_WORDS + '))\\b', 'g');
  const PREP_RE = new RegExp('\\b(?:at|near|on|in|opposite|outside|around|along|between|from|towards|to)\\s+(?:the\\s+)?(' + CAP + '(?:\\s+' + CAP + '){0,3})', 'g');
  const STOP = new Set(['The', 'A', 'An', 'On', 'In', 'At', 'He', 'She', 'It', 'They', 'Police', 'According', 'Monday', 'Tuesday',
    'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday', 'January', 'February', 'March', 'April', 'May', 'June', 'July',
    'August', 'September', 'October', 'November', 'December', 'Two', 'Three', 'Four', 'Five', 'One', 'Several', 'Many', 'Some',
    'Morning', 'Night', 'Evening', 'Afternoon', 'India', 'Officials', 'Traffic', 'Bengaluru', 'Bangalore', 'Karnataka']);

  function extractPlaces(text) {
    let coords = null;
    const m = AT_RE.exec(text) || COORD_RE.exec(text);
    if (m && validCoord(m[1], m[2])) coords = [parseFloat(m[1]), parseFloat(m[2])];
    const cands = [];
    const add = s => {
      s = s.replace(/^[\s.,'-]+|[\s.,'-]+$/g, '');
      const w = s.split(/\s+/);
      if (s.length < 3 || STOP.has(s) || (STOP.has(w[0]) && w.length === 1)) return;
      if (!cands.some(c => c.toLowerCase() === s.toLowerCase())) cands.push(s);
    };
    let x;
    ROAD_RE.lastIndex = 0; while ((x = ROAD_RE.exec(text))) add(x[1]);
    HWY_RE.lastIndex = 0; while ((x = HWY_RE.exec(text))) { add(x[0].split(' near ')[0].split(' at ')[0]); if (x[1]) add(x[1]); }
    PREP_RE.lastIndex = 0; while ((x = PREP_RE.exec(text))) add(x[1]);
    return [coords, cands.slice(0, 5)];
  }

  // ------------------------------------------------------------------ records
  function makeRecord(text, source, o) {
    o = o || {};
    text = String(text || '').replace(/\s+/g, ' ').trim();
    const [f2, i2] = parseCasualties(text);
    const [coords, cands] = extractPlaces(text);
    let lat = o.lat ?? null, lon = o.lon ?? null;
    if (lat === null && coords) [lat, lon] = coords;
    const factors = detectFactors(text);
    const h = o.hour ?? parseHour(text);
    if (h !== null && (h >= 22 || h <= 5) && !factors.includes('Night-time')) factors.push('Night-time');
    const places = o.places || [];
    return {
      lat, lon, place_candidates: places.concat(cands.filter(c => !places.includes(c))),
      text: text.slice(0, 500), fatalities: o.fatalities ?? f2, injured: o.injured ?? i2,
      date: o.date || null, hour: h, factors, source, count: Math.max(parseInt(o.count, 10) || 1, 1),
      link: o.link || '', approx: o.approx || null,
    };
  }

  function parseDate(s) {
    if (!s) return null;
    if (s instanceof Date) return isNaN(s) ? null : s;
    s = String(s).trim();
    let m = /^(\d{1,2})[\/-](\d{1,2})[\/-](\d{2,4})$/.exec(s);
    if (m) {
      const y = m[3].length === 2 ? 2000 + +m[3] : +m[3];
      const d = new Date(y, +m[2] - 1, +m[1]);
      return isNaN(d) ? null : d;
    }
    const d = new Date(s);
    return isNaN(d) ? null : d;
  }

  function recordsFromText(text, source) {
    source = source || 'text';
    const out = [];
    let paras = text.split(/\n\s*\n/).filter(p => p.trim());
    if (paras.length === 1 && text.includes('\n') && text.length < 20000) paras = text.split('\n').filter(p => p.trim());
    for (const para of paras) {
      const sents = para.trim().split(/(?<=[.!?])\s+(?=[A-Z0-9"'])/);
      const [paraCoords, paraPlaces] = extractPlaces(para);
      let i = 0;
      while (i < sents.length) {
        if (ACCIDENT_RE.test(sents[i])) {
          const chunk = [sents[i]];
          let j = i + 1;
          while (j < sents.length && j <= i + 2 && !ACCIDENT_RE.test(sents[j])) chunk.push(sents[j++]);
          const rec = makeRecord(chunk.join(' '), source);
          if (rec.lat === null && paraCoords) [rec.lat, rec.lon] = paraCoords;
          if (!rec.place_candidates.length) rec.place_candidates = paraPlaces;
          out.push(rec);
          i = j;
        } else i++;
      }
    }
    return out;
  }

  // ------------------------------------------------------------------ tables
  const COLS = [
    ['approx_lat', /^approx_?lat$/], ['approx_lon', /^approx_?lon$/],
    ['lat', /^(lat|latitude|y|lat_deg)$/], ['lon', /^(lon|lng|long|longitude|x|lon_deg)$/],
    ['killed', /kill|fatal|death|dead|died|deceased/], ['injured', /injur|grievous|hurt|hospital|wound/],
    ['date', /date|time_?stamp|datetime|accident_?date|reported/], ['time', /^(time|hour|accident_?time)$/],
    ['count', /^(incident_?count|accidents|no_?of_?accidents|accident_?count|cases|num_?accidents)$/],
    ['place', /location|place|address|spot|area|locality|junction|road|street|landmark|ps_?name|police_?station|site|name/],
    ['text', /desc|cause|remark|narrat|detail|summary|brief|comment|factor|weather|note|title|headline|vehicle|type/],
    ['severity', /severity|class/], ['url', /^(url|link|source_?url)$/],
  ];
  function matchCols(headers) {
    const m = {}; COLS.forEach(([k]) => m[k] = []);
    for (const h of headers) {
      const hl = String(h || '').trim().toLowerCase();
      for (const [k, rx] of COLS) if (rx.test(hl)) { m[k].push(h); break; }
    }
    return m;
  }
  const num = v => { const x = parseFloat(String(v ?? '').trim()); return isFinite(x) ? Math.trunc(x) : null; };
  const filled = v => v !== null && v !== undefined && String(v).trim() !== '';

  function recordsFromRows(rows, source) {
    if (!rows.length) return [];
    const c = matchCols(Object.keys(rows[0]));
    return rows.map(r => {
      let lat = c.lat.length ? parseFloat(r[c.lat[0]]) : null, lon = c.lon.length ? parseFloat(r[c.lon[0]]) : null;
      if (!validCoord(lat, lon)) lat = lon = null;
      let kill = c.killed.length ? c.killed.reduce((s, h) => s + (num(r[h]) || 0), 0) : null;
      let inj = c.injured.length ? c.injured.reduce((s, h) => s + (num(r[h]) || 0), 0) : null;
      const placeVals = c.place.filter(h => filled(r[h])).map(h => String(r[h]).trim());
      const textVals = c.text.filter(h => filled(r[h])).map(h => String(r[h]));
      const sev = c.severity.map(h => r[h]).filter(Boolean).join(' ');
      let date = null;
      for (const h of c.date) { date = parseDate(r[h]); if (date) break; }
      let hour = null;
      for (const h of c.time) { const m = /^(\d{1,2})/.exec(String(r[h] || '')); if (m && +m[1] <= 23) hour = +m[1]; }
      let blob = textVals.length ? textVals.join('. ') : placeVals.join('. ');
      if (sev) blob += '. ' + sev;
      if (/fatal|killed/i.test(sev) && !kill) kill = 1;
      if (/grievous|serious|injur/i.test(sev) && !inj) inj = 1;
      if (!blob.trim() && lat === null) blob = Object.values(r).filter(Boolean).join(' ');
      let approx = null;
      if (c.approx_lat.length && c.approx_lon.length && validCoord(r[c.approx_lat[0]], r[c.approx_lon[0]]))
        approx = [parseFloat(r[c.approx_lat[0]]), parseFloat(r[c.approx_lon[0]])];
      return makeRecord(blob + '.', source, {lat, lon, fatalities: kill, injured: inj, date, hour, places: placeVals,
        count: c.count.length ? num(r[c.count[0]]) : 1, link: c.url.length ? String(r[c.url[0]] || '') : '', approx});
    });
  }

  function parseCSV(text, delim) {
    const rows = []; let row = [], f = '', q = false;
    for (let i = 0; i < text.length; i++) {
      const ch = text[i];
      if (q) {
        if (ch === '"') { if (text[i + 1] === '"') { f += '"'; i++; } else q = false; } else f += ch;
      } else if (ch === '"' && f === '') q = true;
      else if (ch === delim) { row.push(f); f = ''; }
      else if (ch === '\n' || ch === '\r') {
        if (ch === '\r' && text[i + 1] === '\n') i++;
        row.push(f); f = ''; if (row.some(x => x !== '')) rows.push(row); row = [];
      } else f += ch;
    }
    row.push(f); if (row.some(x => x !== '')) rows.push(row);
    return rows;
  }
  function tableToObjects(grid) {
    const header = grid[0].map((h, i) => String(h ?? '').trim() || 'col' + (i + 1));
    return grid.slice(1).map(r => Object.fromEntries(header.map((h, i) => [h, r[i] ?? ''])));
  }

  function looksTabular(text) {
    const lines = text.split(/\r?\n/).filter(l => l.trim()).slice(0, 10);
    if (lines.length < 2) return null;
    for (const d of [',', '\t', ';', '|']) {
      const parsed = parseCSV(lines.join('\n'), d), widths = parsed.map(r => r.length), head = parsed[0];
      const same = widths.filter(w => w === widths[0]).length;
      if (widths[0] >= 2 && same >= Math.max(2, Math.floor(0.8 * widths.length)) &&
          head.every(h => h.trim() && h.length <= 40 && !/[.!?]$/.test(h.trim()))) return d;
    }
    return null;
  }

  function recordsFromGeoJSON(obj, source) {
    return (obj.features || []).map(f => {
      const p = f.properties || {}, g = f.geometry || {};
      let lat = null, lon = null;
      if (g.type === 'Point') [lon, lat] = g.coordinates;
      const pick = rx => { const k = Object.keys(p).find(k => rx.test(k)); return k ? num(p[k]) : null; };
      const blob = Object.values(p).filter(v => ['string', 'number'].includes(typeof v)).join('. ');
      return makeRecord(blob, source, {lat, lon, fatalities: pick(/kill|fatal|dead/i), injured: pick(/injur/i)});
    });
  }

  function htmlToText(html) {
    if (typeof DOMParser !== 'undefined') {
      const doc = new DOMParser().parseFromString(html, 'text/html');
      doc.querySelectorAll('script,style,nav,footer,header,noscript,svg').forEach(e => e.remove());
      doc.querySelectorAll('p,br,div,li,h1,h2,h3,tr').forEach(e => e.append('\n\n'));
      return (doc.body ? doc.body.textContent : '').replace(/\n\s*\n+/g, '\n\n');
    }
    return html.replace(/<script[\s\S]*?<\/script>|<style[\s\S]*?<\/style>/gi, ' ').replace(/<(p|br|div|li|h\d|tr)\b[^>]*>/gi, '\n\n').replace(/<[^>]+>/g, ' ');
  }

  /** Parse any text-based input (CSV/TSV, JSON, GeoJSON, HTML, plain text). */
  function parseText(name, text) {
    const source = 'file:' + (name || 'input');
    const s = text.replace(/^\uFEFF/, '').trimStart();
    if (/\.(geo)?json$/i.test(name || '') || /^[\[{]/.test(s)) {
      try {
        let obj = JSON.parse(s);
        if (obj && obj.features) return recordsFromGeoJSON(obj, source);
        if (obj && !Array.isArray(obj)) { const v = Object.values(obj).find(v => Array.isArray(v) && v.length && typeof v[0] === 'object'); if (v) obj = v; }
        if (Array.isArray(obj) && obj.length && typeof obj[0] === 'object')
          return recordsFromRows(obj.map(r => Object.fromEntries(Object.entries(r).map(([k, v]) => [k, v && typeof v === 'object' ? JSON.stringify(v) : v]))), source);
        if (Array.isArray(obj)) return recordsFromText(obj.join('\n'), source);
      } catch (e) { /* not JSON */ }
    }
    if (/^<!doctype|^<html/i.test(s) || /<body/i.test(s.slice(0, 2000))) return recordsFromText(htmlToText(s), source);
    const d = looksTabular(s);
    if (d) return recordsFromRows(tableToObjects(parseCSV(s, d)), source);
    return recordsFromText(s, source === 'file:pasted' ? 'text' : source);
  }

  // ------------------------------------------------------------------ geocoder (OpenStreetMap Nominatim)
  class Geocoder {
    constructor(lat, lon, km, opts) {
      opts = opts || {};
      this.lat = lat; this.lon = lon; this.km = km;
      this.box = bbox(lat, lon, km * 1.3);
      this.callsLeft = opts.maxCalls || 150; this.fails = 0; this.offline = false; this.areaHint = '';
      this.fetch = opts.fetch || (typeof fetch !== 'undefined' ? fetch.bind(root) : null);
      this.store = opts.store || null; this.last = 0;
    }
    cacheGet(k) { try { const v = this.store && this.store.getItem('geo:' + k); return v === null || v === undefined ? undefined : JSON.parse(v); } catch (e) { return undefined; } }
    cacheSet(k, v) { try { this.store && this.store.setItem('geo:' + k, JSON.stringify(v)); } catch (e) { /* full */ } }
    async get(url) {
      const wait = 1100 - (Date.now() - this.last);
      if (wait > 0) await new Promise(r => setTimeout(r, wait));
      this.last = Date.now();
      const r = await this.fetch(url, {headers: {'Accept-Language': 'en'}});
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.json();
    }
    async reverseArea() {
      const k = 'rev:' + this.lat.toFixed(3) + ',' + this.lon.toFixed(3);
      const c = this.cacheGet(k);
      if (c) return (this.areaHint = c);
      try {
        const d = await this.get('https://nominatim.openstreetmap.org/reverse?format=jsonv2&zoom=14&lat=' + this.lat + '&lon=' + this.lon);
        const a = d.address || {};
        const parts = [];
        [a.suburb || a.city_district || a.neighbourhood || a.town || a.village, a.city || a.town || a.county || a.state_district, a.state]
          .forEach(p => { if (p && !parts.includes(p)) parts.push(p); });
        this.areaHint = parts.join(', ');
        if (this.areaHint) this.cacheSet(k, this.areaHint);
      } catch (e) { /* keep going; searches still attempted */ }
      return this.areaHint;
    }
    cityName() { const p = this.areaHint.split(',').map(s => s.trim()).filter(Boolean); return p.length >= 2 ? p[1] : (p[0] || ''); }
    async search(place) {
      if (this.offline || !place) return null;
      const k = 'q:' + place.toLowerCase().trim() + '|' + this.lat.toFixed(2) + ',' + this.lon.toFixed(2) + ',' + this.km;
      const c = this.cacheGet(k);
      if (c !== undefined) return c;
      if (this.callsLeft-- <= 0) return null;
      const [s, w, nn, e] = this.box;
      let d;
      try {
        d = await this.get('https://nominatim.openstreetmap.org/search?format=jsonv2&limit=1&bounded=1&viewbox=' +
          [w, nn, e, s].join(',') + '&q=' + encodeURIComponent(place));
      } catch (err) { if (++this.fails >= 3) this.offline = true; return null; }
      this.fails = 0;
      const res = d && d.length ? [parseFloat(d[0].lat), parseFloat(d[0].lon)] : null;
      this.cacheSet(k, res);
      return res;
    }
  }

  // ------------------------------------------------------------------ news (GDELT, CORS-enabled public API)
  async function collectNews(area, city, log, fetchFn) {
    fetchFn = fetchFn || fetch;
    const out = [];
    const q = '(accident OR crash OR killed) "' + (city || area).split(',')[0].trim() + '"' + (area && area.split(',')[0] !== city ? ' OR "' + area.split(',')[0].trim() + ' accident"' : '');
    const url = 'https://api.gdeltproject.org/api/v2/doc/doc?mode=artlist&format=json&maxrecords=150&timespan=12months&sort=datedesc&query=' + encodeURIComponent(q + ' sourcecountry:IN');
    try {
      const r = await fetchFn(url);
      const j = await r.json();
      const arts = j.articles || [];
      const seen = new Set();
      for (const a of arts) {
        const t = (a.title || '').trim(), key = t.toLowerCase().replace(/\W+/g, ' ').slice(0, 70);
        if (!t || seen.has(key) || !ACCIDENT_RE.test(t)) continue;
        seen.add(key);
        const date = a.seendate ? parseDate(a.seendate.replace(/^(\d{4})(\d{2})(\d{2})T.*/, '$1-$2-$3')) : null;
        const rec = makeRecord(t, 'news:gdelt', {date, link: a.url});
        out.push(rec);
      }
      log.push('news (GDELT): ' + arts.length + ' articles, ' + out.length + ' accident headlines');
    } catch (e) {
      log.push('news (GDELT) unavailable: ' + (e.message || e));
    }
    return out;
  }

  // ------------------------------------------------------------------ analysis
  function weight(r, now) {
    const c = r.count || 1;
    let w = c + 6 * Math.min(r.fatalities, 10 * c) + 2 * Math.pow(Math.min(r.injured, 20 * c), 0.8);
    if (r.date) {
      const age = Math.max(((now || new Date()) - r.date) / 86400000, 0);
      w *= 0.35 + 0.65 * Math.exp(-age / 730);
    }
    return w;
  }
  const norm = s => s.toLowerCase().replace(/\W+/g, ' ').trim();

  function dedupe(records) {
    const kept = [], sigs = [];
    for (const r of records) {
      if (/^(file:|demo:|bundled:)/.test(r.source)) { kept.push(r); continue; }
      const toks = new Set(norm(r.text).split(' '));
      let dup = false;
      for (const [s, rr] of sigs) {
        let inter = 0; toks.forEach(t => { if (s.has(t)) inter++; });
        const uni = new Set([...toks, ...s]).size;
        if (toks.size && s.size && inter / Math.max(uni, 1) > 0.6 &&
            (r.lat === null || rr.lat === null || haversine(r.lat, r.lon, rr.lat, rr.lon) < 400)) { dup = true; break; }
      }
      if (!dup) { kept.push(r); sigs.push([toks, r]); }
    }
    return kept;
  }

  async function locate(records, geo, center, radiusM, log, progress) {
    const located = [], unlocated = []; let outside = 0, approx = 0, k = 0;
    for (const r of records) {
      k++;
      if (!(r.lat !== null && validCoord(r.lat, r.lon))) {
        r.lat = r.lon = null;
        for (const cand of r.place_candidates || []) {
          const q = cand.includes(',') || !geo.areaHint ? cand : cand + ', ' + (geo.cityName() || geo.areaHint);
          if (progress) progress('Finding locations ' + k + '/' + records.length + ': ' + cand.split(',')[0]);
          const pt = await geo.search(q);
          if (pt) { [r.lat, r.lon] = pt; r.place = cand; break; }
        }
      }
      if (r.lat === null && r.approx) { [r.lat, r.lon] = r.approx; r.place = (r.place_candidates || [''])[0]; approx++; }
      if (r.lat === null) { unlocated.push(r); continue; }
      if (haversine(center[0], center[1], r.lat, r.lon) > radiusM) { outside++; continue; }
      if (!r.place) r.place = (r.place_candidates || [''])[0] || '';
      located.push(r);
    }
    if (approx) log.push(approx + ' incidents used approximate bundled coordinates (live geocoding unavailable or no match)');
    log.push('located ' + located.length + ' incidents inside radius, ' + outside + ' outside radius, ' + unlocated.length + ' could not be placed');
    return [located, unlocated];
  }

  function cluster(points, eps) {
    eps = eps || 300;
    const N = points.length; if (!N) return [];
    const parent = points.map((_, i) => i);
    const find = i => { while (parent[i] !== i) { parent[i] = parent[parent[i]]; i = parent[i]; } return i; };
    const lat0 = points.reduce((s, p) => s + p.lat, 0) / N, kx = 111320 * Math.cos(rad(lat0)), ky = 110574;
    const cell = new Map();
    points.forEach((p, i) => {
      p._x = p.lon * kx; p._y = p.lat * ky;
      const key = Math.floor(p._x / eps) + ',' + Math.floor(p._y / eps);
      if (!cell.has(key)) cell.set(key, []); cell.get(key).push(i);
    });
    for (const [key, idxs] of cell) {
      const [cx, cy] = key.split(',').map(Number);
      for (let dx = -1; dx <= 1; dx++) for (let dy = -1; dy <= 1; dy++) {
        for (const j of cell.get((cx + dx) + ',' + (cy + dy)) || []) for (const i of idxs) {
          if (i < j && Math.hypot(points[i]._x - points[j]._x, points[i]._y - points[j]._y) <= eps) {
            const a = find(i), b = find(j); if (a !== b) parent[a] = b;
          }
        }
      }
    }
    const groups = new Map();
    points.forEach((p, i) => { const r = find(i); if (!groups.has(r)) groups.set(r, []); groups.get(r).push(p); });
    return [...groups.values()];
  }

  const counter = arr => { const m = new Map(); arr.forEach(x => m.set(x, (m.get(x) || 0) + 1)); return [...m].sort((a, b) => b[1] - a[1]); };
  function peak(hours) {
    if (!hours.length) return '';
    const b = {'Night (22:00-05:00)': 0, 'Morning peak (05:00-10:00)': 0, 'Midday (10:00-16:00)': 0, 'Evening peak (16:00-22:00)': 0};
    hours.forEach(h => { if (h >= 22 || h < 5) b['Night (22:00-05:00)']++; else if (h < 10) b['Morning peak (05:00-10:00)']++; else if (h < 16) b['Midday (10:00-16:00)']++; else b['Evening peak (16:00-22:00)']++; });
    return Object.keys(b).reduce((a, c) => b[c] > b[a] ? c : a);
  }

  function buildZones(located) {
    located.forEach(r => r.weight = weight(r));
    const zones = cluster(located).map(g => {
      const ws = g.reduce((s, r) => s + r.weight, 0);
      const lat = g.reduce((s, r) => s + r.lat * r.weight, 0) / ws, lon = g.reduce((s, r) => s + r.lon * r.weight, 0) / ws;
      return {
        lat, lon, score: ws,
        radius_m: Math.max(80, ...g.map(r => haversine(lat, lon, r.lat, r.lon))) + 40,
        incidents: g.reduce((s, r) => s + (r.count || 1), 0),
        fatalities: g.reduce((s, r) => s + r.fatalities, 0), injured: g.reduce((s, r) => s + r.injured, 0),
        top_factors: counter(g.flatMap(r => r.factors)).slice(0, 5),
        peak_hours: peak(g.map(r => r.hour).filter(h => h !== null)),
        places: counter(g.map(r => r.place).filter(Boolean)).slice(0, 3).map(x => x[0]),
        sources: [...new Set(g.map(r => r.source.split(':')[0]))].sort(),
        evidence: g.slice().sort((a, b) => b.weight - a.weight).slice(0, 4).map(r => ({
          text: r.text.slice(0, 240), source: r.source, link: r.link || '', date: r.date ? r.date.toISOString().slice(0, 10) : ''})),
      };
    }).sort((a, b) => b.score - a.score);
    const top = zones.length ? zones[0].score : 1;
    zones.forEach((z, i) => {
      z.rank = i + 1;
      const ratio = z.score / top;
      z.level = (z.fatalities >= 3 || z.incidents >= 5 || ratio >= 0.66) && z.score >= 8 ? 'High'
        : (z.incidents >= 2 || ratio >= 0.33 || z.fatalities >= 1) ? 'Medium' : 'Low';
      z.confidence = Math.round(Math.min(1, 0.25 * Math.sqrt(z.incidents) + 0.15 * z.sources.length) * 100) / 100;
    });
    return zones;
  }

  async function run(records, geo, center, radiusKm, log, progress) {
    const total = records.length;
    records = dedupe(records);
    log.push(total + ' reports collected, ' + records.length + ' after removing duplicates');
    const [located, unlocated] = await locate(records, geo, center, radiusKm * 1000, log, progress);
    const zones = buildZones(located);
    return {
      center: {lat: center[0], lon: center[1]}, radius_km: radiusKm, zones,
      incidents: located.map(r => ({lat: r.lat, lon: r.lon, fatalities: r.fatalities, injured: r.injured, place: r.place || '', text: r.text.slice(0, 200), source: r.source})),
      factor_stats: counter(located.concat(unlocated).flatMap(r => r.factors)).slice(0, 12),
      counts: {reports: records.length, located: located.length, unlocated: unlocated.length,
        fatalities: located.reduce((s, r) => s + r.fatalities, 0), injured: located.reduce((s, r) => s + r.injured, 0)},
      log,
    };
  }

  function demoRecords(lat, lon, km) {
    let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    const gauss = () => Math.sqrt(-2 * Math.log(rnd() || 1e-9)) * Math.cos(2 * Math.PI * rnd());
    const spots = [[40, .35, 'Demo Junction A', 'overspeeding at a busy junction at night', 9],
      [150, .6, 'Demo Highway Bypass B', 'truck collided with a bike in dense fog on the highway', 7],
      [265, .45, 'Demo Market Road C', 'pedestrian knocked down near the market, no street lights', 5],
      [330, .8, 'Demo Curve D', 'car skidded on a sharp curve in the rain', 4],
      [95, .2, 'Demo Crossing E', 'bike rider without helmet hit near the school crossing', 3]];
    const out = [], kx = 111320 * Math.cos(rad(lat));
    for (const [b, f, name, desc, cnt] of spots) {
      const d = f * km * 1000, clat = lat + d * Math.cos(rad(b)) / 111320, clon = lon + d * Math.sin(rad(b)) / kx;
      for (let i = 0; i < cnt; i++) {
        const killed = rnd() < .3 ? 1 : 0, hurt = Math.floor(rnd() * 4);
        out.push(makeRecord('Accident at ' + name + ': ' + desc + '.', 'demo:synthetic', {
          lat: clat + gauss() * 60 / 111320, lon: clon + gauss() * 60 / kx, fatalities: killed, injured: hurt,
          date: new Date(Date.now() - (5 + Math.floor(rnd() * 700)) * 86400000), places: [name]}));
      }
    }
    return out;
  }

  const api = {haversine, parseText, recordsFromText, recordsFromRows, tableToObjects, makeRecord, Geocoder, collectNews,
    run, demoRecords, detectFactors, parseCasualties, extractPlaces};
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.RiskEngine = api;
})(typeof window !== 'undefined' ? window : globalThis);
