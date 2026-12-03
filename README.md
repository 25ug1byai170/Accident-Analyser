# Accident Risk Zone Analyzer

Finds high-risk road accident zones within ~10 km of your location.
Pure Python 3.8+ standard library: no installs.

## Run
    python3 server.py          # then open http://localhost:8000

1. Click **Use my location** (browser asks permission) or enter lat/lon / pick on map.
2. Optionally paste text, upload CSV / Excel (.xlsx) / JSON / GeoJSON / TXT / HTML, or add URLs.
3. Leave **Collect from news websites** on to pull Google News + Bing News results and article text for your area.
4. Click **Analyze**. Zones are ranked on the map and in the list; download them as CSV.

## Bundled data (no dataset needed)
`data/bengaluru_yelahanka_collected.csv` holds 30 sourced records for the Yelahanka / BMSIT area
(news incidents plus traffic-police black-spot statistics). It loads automatically; see `data/SOURCES.md`.
The default centre is BMSIT, Avalahalli (about 13.1344 N, 77.5686 E).
Place names are converted to coordinates on the first run (needs internet, results are cached).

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
