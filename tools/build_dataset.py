"""Builds data/bengaluru_yelahanka_collected.csv from reports gathered on 2026-12-03.
Each row is a paraphrase of a published news / traffic-police statistic with its source link.
Dates are the article publication dates (epoch ms from the search index) unless stated.
The app geocodes `location` with OpenStreetMap; approx_lat/approx_lon are a fallback.
"""
import csv
from datetime import datetime, timezone

def d(ms): return datetime.fromtimestamp(ms / 1000, timezone.utc).strftime("%Y-%m-%d")

TOI = "Times of India"; HINDU = "The Hindu"; BM = "Bangalore Mirror"; MSN = "MSN"
B = ", Bengaluru, Karnataka"
# (date, location, killed, injured, count, description, publisher, url)
rows = [
 (d(1775409060000), "Vidyashilpa Cross, Yelahanka" + B, 2, 0, 1,
  "Two labourers were killed in an early morning accident while crossing National Highway 44 near Vidyashilpa Cross. A biker was booked. A private bus had dropped them on the main road as there is no designated bus stop on the highway.",
  TOI, "https://timesofindia.indiatimes.com/city/bengaluru/2-killed-while-crossing-highway-in-bengaluru-biker-booked/articleshow/130043518.cms"),
 ("", "Yelahanka Dairy Circle" + B, 1, 0, 1,
  "An 80-year-old man died after an ambulance hit him while he was crossing the road near Yelahanka Dairy Circle around 10 pm.",
  MSN, "https://www.msn.com/en-in/news/India/five-separate-mishaps-claim-five-lives-in-bengaluru/ar-AA22goF3"),
 (d(1370123400000), "Kogilu Junction, Bellary Road, Yelahanka" + B, 1, 1, 1,
  "A motorcycle rider was killed and his pillion rider injured when an unidentified vehicle hit them on Bellary Road near Kogilu Junction around 2 pm.",
  TOI, "https://timesofindia.indiatimes.com/city/bengaluru/Three-bikers-killed-in-two-accidents/articleshow/20388647.cms"),
 (d(1592802540000), "Jakkur Aerodrome, Bellary Road" + B, 3, 0, 1,
  "Three young men were killed when their two-wheelers collided during bike stunts near Jakkur airfield in the early morning on Bellary Road.",
  BM, "https://bangaloremirror.indiatimes.com/bangalore/crime/3-killed-after-bike-stunts-lead-to-crash/articleshow/76500675.cms"),
 (d(1794803080000), "Yelahanka" + B, 1, 2, 1,
  "A woman was killed after a speeding car rammed the motorcycle she was riding with her husband and 4-year-old daughter; both were injured. Exact spot not stated.",
  "Asianet News", "https://newsable.asianetnews.com/karnataka-news/bengaluru-accident-woman-killed-as-speeding-car-rams-bike-in-yelahanka-husband-4-year-old-daughter-injured-articleshow-111uluh"),
 (d(1772039040000), "Major Sandeep Unnikrishnan Road, Yelahanka" + B, 2, 1, 1,
  "Two youths on a new motorcycle were killed and a third rider injured when the bike crashed into a tree late on a Tuesday night.",
  TOI, "https://timesofindia.indiatimes.com/city/bengaluru/two-die-as-bike-with-three-pals-crashes-into-tree-in-bengaluru/articleshow/128789752.cms"),
 (d(1480674204000), "Doddaballapur Road, Yelahanka" + B, 1, 0, 1,
  "A 22-year-old engineering student was killed after his bike rammed a divider on Doddaballapur Road within Yelahanka traffic police limits.",
  HINDU, "https://www.thehindu.com/news/cities/bangalore/Two-die-in-accidents/article16643940.ece"),
 (d(1667185961000), "Yelahanka New Town" + B, 1, 1, 1,
  "A 22-year-old student was killed and another youth seriously injured on Saturday night in an accident suspected to be caused by a bad patch of road (pothole).",
  HINDU, "https://www.thehindu.com/news/cities/bangalore/student-killed-in-accident-caused-by-bad-a-patch-of-road/article66073869.ece"),
 (d(1789864200000), "Rajanukunte Road, Yelahanka" + B, 2, 0, 1,
  "Two engineering students were killed when their motorcycle crashed into the wall of a roadside shop in the early hours of Friday.",
  BM, "https://bangaloremirror.indiatimes.com/bangalore/crime/crime-briefs/articleshow/134362289.cms"),
 (d(1748139450000), "Kodigehalli, Hebbal flyover" + B, 1, 2, 1,
  "A garbage lorry driver was killed and two others injured in an accident on the Hebbal flyover near Kodigehalli in the wee hours of Saturday.",
  HINDU, "https://www.thehindu.com/news/national/karnataka/lorry-driver-died-two-others-injured-in-accident-on-hebbal-flyover/article69614603.ece"),
 (d(1457696898000), "Yelahanka Air Force Station" + B, 2, 1, 1,
  "Two people, including a pedestrian, were killed and another injured when a speeding cab knocked them down near Yelahanka Air Force Station on a Friday morning. Hit-and-run.",
  HINDU, "https://www.thehindu.com/news/cities/bangalore/two-fatally-knocked-down-by-speeding-cab/article8342103.ece"),
 (d(1731428558000), "Yelahanka flyover" + B, 2, 0, 1,
  "A truck driver and an SUV driver were killed when a BMTC Volvo bus heading to the airport rammed a truck that was parked on Yelahanka flyover after a minor accident, on a November night.",
  HINDU, "https://www.thehindu.com/news/cities/bangalore/two-killed-after-bmtc-bus-hits-truck-parked-on-yelahanka-flyover-in-bengaluru/article68858190.ece"),
 (d(1567639560000), "Jakkur, Bellary Road" + B, 1, 0, 1,
  "A 55-year-old traffic assistant sub-inspector died after a milk truck rammed his motorbike near Jakkur on a Tuesday night.",
  TOI, "https://timesofindia.indiatimes.com/city/bengaluru/asi-killed-as-milk-truck-rams-bike/articleshow/70983982.cms"),
 (d(1698632460000), "Yelahanka" + B, 2, 0, 1,
  "A BSF soldier and a YouTuber were killed when their two-wheelers collided in Yelahanka on a Saturday night. Exact spot not stated.",
  TOI, "https://timesofindia.indiatimes.com/city/bengaluru/youtuber-bsf-soldier-die-as-two-wheelers-collide-in-bengalurus-yelahanka/articleshow/104809931.cms"),
 (d(1744793400000), "Kogilu Cross, Bellary Road" + B, 1, 0, 1,
  "An autorickshaw driver was killed around midnight when a metro girder fell from a trailer on the service road at Kogilu Cross on Bellary Road.",
  TOI, "https://timesofindia.indiatimes.com/city/bengaluru/metro-girder-collapse-in-bengaluru-claims-life-of-autorickshaw-driver-/articleshow/120329580.cms"),
 (d(1755808500000), "Kogilu Cross, Yelahanka" + B, 1, 0, 1,
  "A schoolgirl walking to school with her mother and sister was crushed to death by a BMTC bus near Kogilu Cross on a Thursday morning.",
  TOI, "https://timesofindia.indiatimes.com/city/bengaluru/schoolgirl-crushed-to-death-by-bus-on-eve-of-her-11th-birthday-in-bengaluru/articleshow/123439411.cms"),
 (d(1751051400000), "Bagalur Road, Bengaluru, Karnataka", 1, 0, 1,
  "A 25-year-old woman was knocked down and killed by a speeding SUV on Bagalur Road on a Thursday evening.",
  TOI, "https://timesofindia.indiatimes.com/city/bengaluru/speeding-suv-kills-woman-working-in-aerospace-firm-in-bengaluru/articleshow/122119582.cms"),
 (d(1739903340000), "Chikkajala, Yelahanka" + B, 1, 0, 1,
  "A 23-year-old rider was killed when a goods truck rammed his two-wheeler early on a Tuesday in Chikkajala near Yelahanka.",
  TOI, "https://timesofindia.indiatimes.com/city/bengaluru/youth-on-way-to-pick-up-brother-killed-in-hit-and-run-in-bengaluru/articleshow/118366010.cms"),
 (d(1789582080000), "Manchappanahalli, Chikkajala" + B, 1, 0, 1,
  "A 71-year-old bike rider was crushed to death by a truck near Manchappanahalli after midnight in a hit-and-run.",
  TOI, "https://timesofindia.indiatimes.com/city/bengaluru/newlywed-couple-dies-in-hit-and-run-crash/articleshow/134294609.cms"),
 (d(1764311400000), "Judicial Layout, Yelahanka" + B, 1, 0, 1,
  "A 33-year-old software engineer was injured when his motorbike skidded off the road at about 10:20 pm near Judicial Layout, and died after the ambulance got stuck under a low underpass.",
  TOI, "https://timesofindia.indiatimes.com/city/bengaluru/ambulance-gets-stuck-under-magic-box-injured-techie-dies-in-bengaluru/articleshow/125621570.cms"),
 (d(1784236080000), "Yelahanka New Town" + B, 1, 0, 1,
  "A grandfather was killed in a crash with a water tanker whose driver fled the scene; police registered a rash and negligent driving case.",
  MSN, "https://www.msn.com/en-in/news/insight/bengaluru-grandfather-killed-in-tanker-crash-driver-absconding/gm-GMFFD8DDC8"),
 # Traffic-police black-spot statistics (aggregated, many accidents at one place)
 ("2022-12-31", "Jakkur Flyover, Bellary Road" + B, 18, 0, 27,
  "Bengaluru traffic police black spot on the airport road: 27 accidents and 18 fatalities during 2020-22. Speeding and lack of pedestrian facilities cited.",
  HINDU, "https://www.thehindu.com/news/national/karnataka/accident-black-spots-speeding-and-lack-of-pedestrian-facilities-make-expressway-to-kia-a-deadly-stretch/article67333409.ece"),
 ("2018-07-18", "Jakkur Aerodrome Road" + B, 17, 0, 30,
  "Police black-spot list: Jakkur aerodrome road had about 30 accidents, 17 of them fatal.",
  BM, "https://bangaloremirror.indiatimes.com/bangalore/cover-story/so-much-red-that-these-spots-have-turned-black/articleshow/65030174.cms"),
 ("2023-12-31", "Kodigehalli Junction" + B, 6, 0, 1,
  "Recurring black spot in north Bengaluru: 6 fatalities between 2019 and 2023 per the traffic police road safety report. Pedestrians were about 30% of deaths across it and Byatarayanapura.",
  TOI, "https://timesofindia.indiatimes.com/city/bengaluru/bengalurus-airport-road-junctions-get-makeover-with-road-safety-measures/articleshow/135509659.cms"),
 ("2023-12-31", "Byatarayanapura Junction" + B, 11, 0, 1,
  "Recurring black spot in north Bengaluru: 11 fatalities between 2019 and 2023 per the traffic police road safety report. Pedestrians were about 30% of deaths across it and Kodigehalli.",
  TOI, "https://timesofindia.indiatimes.com/city/bengaluru/bengalurus-airport-road-junctions-get-makeover-with-road-safety-measures/articleshow/135509659.cms"),
]
for place in ["Yelahanka IAF", "Yelahanka Cafe Day", "Palanahalli Gate", "Betta Halasuru Gate", "Hunasamaranahalli Gate"]:
    rows.append((d(1721781000000), place + ", Bellary Road" + B, 0, 0, 1,
                 "Listed by authorities as one of 11 high-risk black spots on International Airport Road. No casualty figures published in the source; speed limit set at 80 km/h.",
                 BM, "https://bangaloremirror.indiatimes.com/bangalore/others/on-a-dangerous-road/articleshow/111969110.cms"))

# Approximate coordinates (manual estimates, accuracy roughly 0.3-1 km). Used only when the
# app cannot geocode `location` with OpenStreetMap at run time.
APPROX = {
    "Vidyashilpa Cross": (13.1160, 77.6050), "Yelahanka Dairy Circle": (13.0990, 77.5880),
    "Kogilu Junction": (13.1030, 77.6060), "Kogilu Cross": (13.1030, 77.6060),
    "Jakkur Aerodrome": (13.0730, 77.5990), "Jakkur Aerodrome Road": (13.0730, 77.5990),
    "Jakkur Flyover": (13.0780, 77.6040), "Jakkur": (13.0760, 77.6030),
    "Yelahanka": (13.1007, 77.5963), "Major Sandeep Unnikrishnan Road": (13.0930, 77.5740),
    "Doddaballapur Road": (13.1180, 77.5800), "Yelahanka New Town": (13.0990, 77.5780),
    "Rajanukunte Road": (13.1500, 77.5620), "Kodigehalli": (13.0570, 77.5950),
    "Kodigehalli Junction": (13.0570, 77.5950), "Byatarayanapura Junction": (13.0640, 77.5960),
    "Yelahanka Air Force Station": (13.1200, 77.6070), "Yelahanka IAF": (13.1200, 77.6070),
    "Yelahanka flyover": (13.0950, 77.6000), "Bagalur Road": (13.1100, 77.6400),
    "Chikkajala": (13.1640, 77.6220), "Manchappanahalli": (13.1720, 77.6250),
    "Judicial Layout": (13.0840, 77.5850), "Yelahanka Cafe Day": (13.1270, 77.6100),
    "Palanahalli Gate": (13.1850, 77.6400), "Betta Halasuru Gate": (13.2050, 77.6450),
    "Hunasamaranahalli Gate": (13.1550, 77.6200),
}

with open("data/bengaluru_yelahanka_collected.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["date", "location", "killed", "injured", "incident_count", "description", "publisher", "url",
                "approx_lat", "approx_lon"])
    for row in rows:
        lat, lon = APPROX[row[1].split(",")[0].strip()]
        w.writerow(list(row) + [lat, lon])
print(len(rows), "rows written")
