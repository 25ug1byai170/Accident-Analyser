# Collected data: Yelahanka / BMSIT area, Bengaluru

Collected on 2026-12-03 from public news reports and traffic-police statistics quoted in them.
File: `bengaluru_yelahanka_collected.csv` (30 rows, loaded automatically by the app).

## How the rows were made
- Each row paraphrases one published report. The `url` column links to the original article.
- `date` is the article's publication date, not necessarily the crash date. Blank when unknown.
- `incident_count > 1` marks a traffic-police black-spot statistic (many accidents at one place),
  such as Jakkur Flyover: 27 accidents, 18 fatalities, 2020-22.
- Rows with `incident_count = 1` and killed > 0 for junctions (Kodigehalli 6, Byatarayanapura 11)
  are multi-year death totals where the accident count was not published.
- Five rows (Yelahanka IAF, Yelahanka Cafe Day, Palanahalli Gate, Betta Halasuru Gate,
  Hunasamaranahalli Gate) are authority-listed black spots with no published casualty figures.
- No coordinates are stored. The app converts `location` to coordinates with OpenStreetMap on first run.
  Two rows say "Exact spot not stated" and will land on the Yelahanka town centre.

## Limits
- Search snippets were used because the sandbox could not open the full articles. Details such as
  victim counts come from those snippets and may be incomplete.
- News covers only reported crashes. Counts here are not a full police record.
- Some reports are old (2013-2018). The scoring reduces their weight with age.

## Area-level statistics found (context only, not placed on the map)
- 2025: Bengaluru recorded 807 fatal road accidents; more than 35% were in North Bengaluru (Bangalore Mirror, Feb 2026).
- North division accidents by police station: Yelahanka 54, Chikkajala 48, Devanahalli airport 42 (same article, period not stated in the snippet).
- North division hotspots: Hebbal 146 cases, Yelahanka Main Road 198, International Airport Road 198 (Bangalore Mirror, Mar 2025).
- International Airport Road: 94 deaths in 87 fatal accidents in 2023, up from 69 deaths in 2022 (Bangalore Mirror, Jul 2024).
- Police named speeding and riding without a helmet as the main causes on the airport road (Times of India, May 2024).
- Yelahanka police-station junction on Doddaballapur Road: flyover under construction since 2022, with road-widening and drainage excavation ongoing (Times of India, 2026). This is a likely hazard, not a counted accident.
- Karnataka has 940 identified black spots, 460 of them on highways (Times of India, Mar 2026).

## Source articles
- Bangalore Mirror, "On a dangerous road": https://bangaloremirror.indiatimes.com/bangalore/others/on-a-dangerous-road/articleshow/111969110.cms
- Bangalore Mirror, "Deadly crashes are going north": https://bangaloremirror.indiatimes.com/bangalore/cover-story/deadly-crashes-are-going-north/articleshow/128475011.cms
- Bangalore Mirror, "Big crash theory": https://bangaloremirror.indiatimes.com/bangalore/cover-story/big-crash-theory/articleshow/118808638.cms
- Bangalore Mirror, "In slow motion": https://bangaloremirror.indiatimes.com/bangalore/cover-story/in-slow-motion/articleshow/111385901.cms
- The Hindu, KIA road black spots: https://www.thehindu.com/news/national/karnataka/accident-black-spots-speeding-and-lack-of-pedestrian-facilities-make-expressway-to-kia-a-deadly-stretch/article67333409.ece
- Times of India, airport road junctions: https://timesofindia.indiatimes.com/city/bengaluru/bengalurus-airport-road-junctions-get-makeover-with-road-safety-measures/articleshow/135509659.cms
- Times of India, Doddaballapur Road: https://timesofindia.indiatimes.com/city/bengaluru/dug-up-left-behind-residents-seek-answers-for-state-of-bengalurus-doddaballapur-road/articleshow/131753025.cms
- Times of India, 940 black spots: https://timesofindia.indiatimes.com/city/bengaluru/940-accident-blackspots-in-karnataka-460-on-highways/articleshow/129831417.cms
- Individual incident links are in the `url` column of the CSV.

Rebuild the CSV with `python3 tools/build_dataset.py`.
