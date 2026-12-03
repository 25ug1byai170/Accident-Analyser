/* UI for the browser version. Depends on Leaflet (L) and engine.js (RiskEngine). */
(function () {
  'use strict';
  const $ = id => document.getElementById(id);
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const COLORS = {High: '#d93025', Medium: '#f29900', Low: '#1e8e3e'};
  const DEFAULT_CENTER = [13.1344, 77.5686]; // BMSIT, Avalahalli, Yelahanka (approximate)
  const status = t => { $('status').textContent = t; };

  if (typeof L === 'undefined') {
    $('map').innerHTML = '<div class="warn" style="margin:20px">The map library could not load (no internet, or unpkg.com is blocked). Reload when online.</div>';
    status('Map library failed to load');
    return;
  }
  const map = L.map('map').setView(DEFAULT_CENTER, 12);
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {maxZoom: 19, attribution: '&copy; OpenStreetMap contributors'}).addTo(map);
  const layer = L.layerGroup().addTo(map);
  let centerMarker, radiusCircle, pickMode = false, last = null;

  function setCenter(lat, lon, fit) {
    $('lat').value = (+lat).toFixed(6); $('lon').value = (+lon).toFixed(6);
    if (centerMarker) map.removeLayer(centerMarker);
    if (radiusCircle) map.removeLayer(radiusCircle);
    centerMarker = L.marker([lat, lon]).addTo(map).bindTooltip('Centre');
    radiusCircle = L.circle([lat, lon], {radius: (+$('rad').value || 10) * 1000, color: '#0b5fff', weight: 1, fillOpacity: 0.03}).addTo(map);
    if (fit !== false) map.fitBounds(radiusCircle.getBounds());
  }
  setCenter(...DEFAULT_CENTER);
  $('btnPreset').onclick = () => { setCenter(...DEFAULT_CENTER); $('area').value = 'Yelahanka, Bengaluru, Karnataka'; };
  $('btnLoc').onclick = () => {
    if (!navigator.geolocation) return alert('Geolocation is not supported. Enter coordinates or pick on the map.');
    status('Requesting location...');
    navigator.geolocation.getCurrentPosition(
      p => { setCenter(p.coords.latitude, p.coords.longitude); $('area').value = ''; status('Location set (±' + Math.round(p.coords.accuracy) + ' m)'); },
      e => status('Location unavailable: ' + e.message + '. Enter coordinates or pick on the map.'),
      {enableHighAccuracy: true, timeout: 15000});
  };
  $('btnMap').onclick = () => { pickMode = true; status('Click on the map to set the centre'); };
  map.on('click', e => { if (pickMode) { pickMode = false; setCenter(e.latlng.lat, e.latlng.lng); status(''); } });
  $('rad').onchange = () => setCenter(+$('lat').value, +$('lon').value);

  let sheetJsPromise = null;
  function loadSheetJS() {
    if (window.XLSX) return Promise.resolve();
    return sheetJsPromise || (sheetJsPromise = new Promise((ok, fail) => {
      const s = document.createElement('script');
      s.src = 'https://cdn.sheetjs.com/xlsx-0.20.3/package/dist/xlsx.full.min.js';
      s.onload = ok; s.onerror = () => fail(new Error('could not load Excel reader'));
      document.head.appendChild(s);
    }));
  }
  async function readFile(f, log) {
    if (/\.xlsx?$/i.test(f.name)) {
      await loadSheetJS();
      const wb = XLSX.read(await f.arrayBuffer(), {type: 'array', cellDates: true});
      let recs = [];
      wb.SheetNames.slice(0, 3).forEach(n => {
        const grid = XLSX.utils.sheet_to_json(wb.Sheets[n], {header: 1, raw: false, defval: ''});
        if (grid.length >= 2) recs = recs.concat(RiskEngine.recordsFromRows(RiskEngine.tableToObjects(grid), 'file:' + f.name));
      });
      return recs;
    }
    return RiskEngine.parseText(f.name, await f.text());
  }

  $('go').onclick = async () => {
    const lat = parseFloat($('lat').value), lon = parseFloat($('lon').value), km = Math.min(Math.max(+$('rad').value || 10, 0.5), 25);
    if (!isFinite(lat) || !isFinite(lon)) return alert('Set the centre first.');
    $('go').disabled = true;
    const log = [];
    try {
      const geo = new RiskEngine.Geocoder(lat, lon, km, {store: window.localStorage});
      if (!$('geocode').checked) geo.offline = true;
      status('Detecting area...');
      let area = $('geocode').checked ? await geo.reverseArea() : '';
      if (!area && $('area').value.trim()) { area = geo.areaHint = $('area').value.trim(); log.push('using area name you entered'); }
      log.push('study area: ' + (area || 'unknown'));
      let records = [];
      if ($('bundled').checked) {
        status('Loading bundled dataset...');
        try {
          const r = await fetch('data/bengaluru_yelahanka_collected.csv', {cache: 'no-cache'});
          const recs = RiskEngine.parseText('bundled.csv', await r.text());
          recs.forEach(x => x.source = 'bundled:news/police');
          log.push('bundled dataset -> ' + recs.length + ' records');
          records = records.concat(recs);
        } catch (e) { log.push('bundled dataset failed to load: ' + e.message); }
      }
      if ($('txt').value.trim()) {
        const recs = RiskEngine.parseText('pasted', $('txt').value);
        log.push('pasted text -> ' + recs.length + ' incidents'); records = records.concat(recs);
      }
      for (const f of $('files').files) {
        status('Reading ' + f.name + '...');
        try { const recs = await readFile(f, log); log.push('file ' + f.name + ' -> ' + recs.length + ' incidents'); records = records.concat(recs); }
        catch (e) { log.push('file ' + f.name + ' skipped: ' + e.message); }
      }
      if ($('web').checked && area) {
        status('Searching news...');
        records = records.concat(await RiskEngine.collectNews(area, geo.cityName(), log));
      }
      if ($('demo').checked) { records = records.concat(RiskEngine.demoRecords(lat, lon, km)); log.push('added SYNTHETIC demo incidents (not real data)'); }
      if (!records.length) log.push('no data. Tick the bundled dataset, paste text or upload a file.');
      const res = await RiskEngine.run(records, geo, [lat, lon], km, log, status);
      last = res; render(res); status('Done');
    } catch (e) {
      console.error(e); status('Error: ' + e.message);
    }
    $('go').disabled = false;
  };

  function popup(z) {
    return '<b>#' + z.rank + ' ' + esc((z.places[0] || 'Zone').split(',')[0]) + ' - ' + z.level + '</b><br>' +
      z.incidents + ' incidents, ' + z.fatalities + ' deaths, ' + z.injured + ' injured<br>' +
      z.top_factors.map(f => esc(f[0]) + ' (' + f[1] + ')').join('<br>') + '<hr>' +
      z.evidence.map(e => '• ' + esc(e.text) + ' <i>[' + (e.link ? '<a target="_blank" rel="noopener" href="' + esc(e.link) + '">source</a>' : esc(e.source)) +
        (e.date ? ' ' + esc(e.date) : '') + ']</i>').join('<br>') +
      '<hr><a target="_blank" rel="noopener" href="https://www.google.com/maps?q=' + z.lat + ',' + z.lon + '">Open in Google Maps</a>';
  }

  function render(d) {
    layer.clearLayers();
    d.incidents.forEach(i => L.circleMarker([i.lat, i.lon], {radius: 3, color: '#444', weight: 1, fillOpacity: .7})
      .bindTooltip(esc((i.place || 'incident').split(',')[0]) + (i.fatalities ? ' (fatal)' : '')).addTo(layer));
    const shapes = d.zones.map(z => (z._layer = L.circle([z.lat, z.lon], {radius: Math.max(z.radius_m, 150), color: COLORS[z.level],
      fillColor: COLORS[z.level], fillOpacity: .3, weight: 2}).bindPopup(popup(z), {maxWidth: 360}).addTo(layer)));
    const c = d.counts, maxF = Math.max(1, ...d.factor_stats.map(f => f[1]));
    let h = '<h2>Summary</h2><div>' + c.reports + ' reports · ' + c.located + ' located in radius · ' + c.fatalities + ' deaths · ' +
      c.injured + ' injured · ' + d.zones.length + ' zones</div>';
    if (!d.zones.length) h += '<div class="warn">No incidents could be placed inside the radius. Check the processing log below.</div>';
    h += '<p><button class="secondary" id="csv">Download zones (CSV)</button></p><h2>High-risk zones (ranked)</h2>';
    d.zones.slice(0, 30).forEach((z, k) => {
      h += '<div class="zone ' + z.level + '" data-k="' + k + '"><b>#' + z.rank + ' ' + esc((z.places[0] || 'Zone').split(',')[0]) + '</b> ' +
        '<span class="tag ' + z.level + '">' + z.level + '</span> <span class="small">confidence ' + Math.round(z.confidence * 100) + '%</span><br>' +
        '<span class="small">' + z.lat.toFixed(5) + ', ' + z.lon.toFixed(5) + ' · ' + z.incidents + ' incidents · ' + z.fatalities + ' deaths · ' + z.injured + ' injured</span><br>' +
        '<span class="small">' + (z.top_factors.map(f => esc(f[0])).join(', ') || 'factors not stated') + '</span>' +
        (z.peak_hours ? '<br><span class="small">Peak: ' + esc(z.peak_hours) + '</span>' : '') + '</div>';
    });
    h += '<h2>Contributing factors</h2>';
    d.factor_stats.forEach(f => h += '<div class="small">' + esc(f[0]) + ' (' + f[1] + ')</div><div class="bar"><i style="width:' + (100 * f[1] / maxF) + '%"></i></div>');
    h += '<details><summary>Processing log</summary><pre>' + esc(d.log.join('\n')) + '</pre></details>';
    $('results').innerHTML = h;
    $('results').querySelectorAll('.zone').forEach(el => el.onclick = () => {
      const z = d.zones[+el.dataset.k]; map.setView([z.lat, z.lon], 16); z._layer.openPopup();
    });
    $('csv').onclick = exportCsv;
    if (shapes.length) map.fitBounds(L.featureGroup(shapes).getBounds().pad(0.2));
  }

  function exportCsv() {
    const q = v => '"' + String(v).replace(/"/g, '""') + '"';
    const rows = [['rank', 'level', 'latitude', 'longitude', 'radius_m', 'incidents', 'fatalities', 'injured', 'confidence', 'peak_hours', 'places', 'top_factors']];
    last.zones.forEach(z => rows.push([z.rank, z.level, z.lat, z.lon, Math.round(z.radius_m), z.incidents, z.fatalities, z.injured, z.confidence,
      z.peak_hours, z.places.join('; '), z.top_factors.map(f => f[0]).join('; ')]));
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([rows.map(r => r.map(q).join(',')).join('\n')], {type: 'text/csv'}));
    a.download = 'high_risk_zones.csv'; a.click();
  }

  // Run once on load so the map shows results immediately
  $('go').click();
})();
