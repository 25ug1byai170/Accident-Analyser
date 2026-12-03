"""Synthetic demo incidents so the app can be tried with no data. Clearly labelled as synthetic."""
import math
import random
from datetime import datetime, timedelta

from . import extractor


def demo_records(lat, lon, radius_km, seed=7):
    rnd = random.Random(seed)
    spots = [  # (bearing deg, distance fraction, name, typical factors text, count)
        (40, 0.35, "Demo Junction A", "overspeeding at a busy junction at night", 9),
        (150, 0.60, "Demo Highway Bypass B", "truck collided with a bike in dense fog on the highway", 7),
        (265, 0.45, "Demo Market Road C", "pedestrian knocked down near the market, no street lights", 5),
        (330, 0.80, "Demo Curve D", "car skidded on a sharp curve in the rain", 4),
        (95, 0.20, "Demo Crossing E", "bike rider without helmet hit near the school crossing", 3),
    ]
    out = []
    for bearing, frac, name, desc, n in spots:
        d = frac * radius_km * 1000
        clat = lat + (d * math.cos(math.radians(bearing))) / 111320.0
        clon = lon + (d * math.sin(math.radians(bearing))) / (111320.0 * math.cos(math.radians(lat)))
        for _ in range(n):
            jlat = clat + rnd.gauss(0, 60) / 111320.0
            jlon = clon + rnd.gauss(0, 60) / (111320.0 * math.cos(math.radians(lat)))
            killed = 1 if rnd.random() < 0.3 else 0
            hurt = rnd.randint(0, 3)
            text = "Accident at %s: %s. %s" % (name, desc, "One person died." if killed else "%d injured." % hurt)
            rec = extractor.make_record(text, "demo:synthetic", jlat, jlon, killed, hurt,
                                        datetime.now() - timedelta(days=rnd.randint(5, 700)))
            out.append(rec)
    return out
