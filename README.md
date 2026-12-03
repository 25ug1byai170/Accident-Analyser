# Accident Risk Zone Analyzer

Finds high-risk road accident zones within ~10 km of your location.
Pure Python 3.8+ standard library: no installs.

## Run
Needs Python 3.7+ (no packages to install) and internet for the map and live data.

- **Windows:** double-click `run.bat`, or run `python server.py` in this folder.
- **macOS / Linux:** `./run.sh` or `python3 server.py`.

The browser opens automatically at http://localhost:8000. If port 8000 is busy, the next free port is
used and printed in the terminal. Keep the terminal window open while using the app.
Do not open `static/index.html` directly; it only works through the server.

### If it does not open
- `python3` not found on Windows: use `python server.py` or `py server.py`, or install Python from python.org
  and tick "Add python.exe to PATH".
- Browser did not open: copy the address printed in the terminal into your browser.
- Map area is blank: the map library loads from unpkg.com and needs internet.
- No zones shown: open "Processing log" under the results to see what failed.

1. Click **Use my location** (browser asks permission) or enter lat/lon / pick on map.
2. Optionally paste text, upload CSV / Excel (.xlsx) / JSON / GeoJSON / TXT / HTML, or add URLs.
3. Leave **Collect from news websites** on to pull Google News + Bing News results and article text for your area.
4. Click **Analyze**. Zones are ranked on the map and in the list; download them as CSV.

## Use it online (no install)
**https://25ug1byai170.github.io/Accident-Analyser/**

Open the link and the map loads with the Yelahanka / BMSIT analysis. The website version (`docs/`) runs entirely
in the browser: bundled dataset, pasted text, uploaded CSV / Excel / JSON / GeoJSON / TXT / HTML, location lookup
via OpenStreetMap, and recent headlines from the GDELT news index. The Python version below adds Google / Bing News
and full-article reading, which browsers cannot do directly.

## Bundled data (no dataset needed)
`data/bengaluru_yelahanka_collected.csv` holds 30 sourced records for the Yelahanka / BMSIT area
(news incidents plus traffic-police black-spot statistics). It loads automatically; see `data/SOURCES.md`.
The default centre is BMSIT, Avalahalli (about 13.1344 N, 77.5686 E).
Place names are converted to coordinates with OpenStreetMap (cached). If that fails, built-in approximate
coordinates (about 0.3-1 km accuracy) are used so the map still shows the zones.

## How it works
- `extractor.py`: reads any input. Tables use column-name detection; free text is split into incidents, then
  casualties, time of day, contributing factors (20 categories) and place names are extracted by rules.
- `geocoder.py`: resolves place names to coordinates with OpenStreetMap Nominatim (cached, 1 req/s), limited to your radius.
- `collector.py`: news RSS searches + article pages + user URLs.
- `analyzer.py`: removes duplicate reports, clusters incidents within 300 m, scores each cluster
  (1 + 6 per death + ~2 per injury, decayed by age) and labels High / Medium / Low with a confidence value.

## Limits
- Rule-based text extraction can misread or miss places; check the evidence in each zone popup.
- News covers only reported accidents. For best results add official data (traffic police / state open-data CSVs).
- PDFs are not read; paste their text instead.
- The DEMO toggle adds synthetic data for trying the app. Turn it off for real analysis.

Test: `python3 tests/smoke_test.py`
