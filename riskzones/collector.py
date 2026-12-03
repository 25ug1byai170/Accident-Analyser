"""Collect public accident reports from the web for the study area.

Sources (all public, no API key):
  * Google News RSS and Bing News RSS searches built from the user's area name
  * Optional article pages (title + body text) for the top hits
  * Any URLs the user supplies (traffic-police pages, reports, news articles)
"""
import re
import urllib.parse
import urllib.request
from datetime import datetime
from xml.etree import ElementTree as ET

from . import extractor

UA = "Mozilla/5.0 (compatible; AccidentRiskZones/1.0; +local research tool)"


def fetch(url, timeout=10, max_bytes=3_000_000):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(max_bytes), r.headers.get("Content-Type", "")


def _parse_rss(xml_bytes):
    items = []
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError:
        return items
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        desc = re.sub(r"<[^>]+>", " ", it.findtext("description") or "")
        desc = re.sub(r"\s+", " ", desc.replace("&nbsp;", " ")).strip()
        link = (it.findtext("link") or "").strip()
        date = extractor.parse_date(it.findtext("pubDate"))
        items.append({"title": title, "desc": desc, "link": link, "date": date})
    return items


def _queries(area, city):
    base = [city or area]
    qs = []
    if area and area != city:
        qs.append("road accident %s" % area)
    for b in base:
        qs += ["road accident %s" % b, "%s accident killed injured" % b, "%s accident black spot traffic police" % b,
               "%s road crash highway junction" % b]
    seen, out = set(), []
    for q in qs:
        if q.lower() not in seen:
            seen.add(q.lower())
            out.append(q)
    return out[:5]


def collect_news(area, city, log, max_articles=12):
    """Return list of records built from news search results."""
    records, seen_titles = [], set()
    article_urls = []
    for q in _queries(area, city):
        feeds = [
            ("google-news", "https://news.google.com/rss/search?" + urllib.parse.urlencode(
                {"q": q + " when:365d", "hl": "en-IN", "gl": "IN", "ceid": "IN:en"})),
            ("bing-news", "https://www.bing.com/news/search?" + urllib.parse.urlencode({"q": q, "format": "rss"})),
        ]
        for name, url in feeds:
            try:
                data, _ = fetch(url, timeout=10)
            except Exception as e:
                log.append("%s unreachable for '%s' (%s)" % (name, q, type(e).__name__))
                continue
            items = _parse_rss(data)
            log.append("%s: %d results for '%s'" % (name, len(items), q))
            for it in items:
                key = re.sub(r"\W+", " ", it["title"].lower())[:70]
                if not key or key in seen_titles:
                    continue
                seen_titles.add(key)
                text = it["title"] + ". " + it["desc"]
                if not extractor.ACCIDENT_RE.search(text):
                    continue
                recs = extractor.records_from_text(text, "news:" + name)
                if not recs:
                    recs = [extractor.make_record(text, "news:" + name)]
                for r in recs:
                    r["date"] = it["date"]
                    r["link"] = it["link"]
                    r["title"] = it["title"]
                    records.append(r)
                if name == "bing-news" and it["link"] and len(article_urls) < max_articles:
                    m = re.search(r"[?&]url=([^&]+)", it["link"])
                    article_urls.append((urllib.parse.unquote(m.group(1)) if m else it["link"], it))
    # Fetch article bodies for richer detail (location, causes, casualties)
    got = 0
    for url, it in article_urls:
        try:
            data, ctype = fetch(url, timeout=8, max_bytes=1_500_000)
            if "html" not in ctype.lower():
                continue
            body = extractor.html_to_text(extractor._decode(data))
            body = body[:6000]
            recs = extractor.records_from_text(it["title"] + ". " + body, "news-article")
            for r in recs[:3]:
                r["date"] = it["date"]
                r["link"] = url
                r["title"] = it["title"]
                records.append(r)
            got += 1
        except Exception:
            continue
    if article_urls:
        log.append("read %d/%d full articles" % (got, len(article_urls)))
    return records


def collect_urls(urls, area_hint, log):
    out = []
    for url in urls:
        url = url.strip()
        if not re.match(r"https?://", url):
            continue
        try:
            data, ctype = fetch(url, timeout=15, max_bytes=8_000_000)
            name = urllib.parse.urlparse(url).path.rsplit("/", 1)[-1] or url
            recs = extractor.parse_any(name, data, area_hint)
            for r in recs:
                r["source"] = "url:" + urllib.parse.urlparse(url).netloc
                r["link"] = url
            out += recs
            log.append("url %s -> %d incidents" % (url[:60], len(recs)))
        except Exception as e:
            log.append("could not fetch %s (%s)" % (url[:60], type(e).__name__))
    return out
