"""Wikimedia Commons: picture of the day, featured pictures by topic, and search.

Every file carries its own license in extmetadata (LicenseShortName, LicenseUrl, Artist); it is
read per file, never assumed. Downloads use Commons' 3840 px rendition when the original is
larger (a scaled-down copy, never scaled up), otherwise the original.
"""
from datetime import date, timedelta

from .. import net
from .base import Candidate, everything, plain

API = "https://commons.wikimedia.org/w/api.php"
NAME = "wikimedia"
LABEL = "Wikimedia Commons"
THUMB = 960
FULL_MAX = 3840
MIMES = ("image/jpeg", "image/png", "image/tiff", "image/webp")
TOPICS = {   # key → featured category on Commons
    "landscapes": "Featured pictures of landscapes",
    "mountains": "Featured pictures of mountains",
    "lakes": "Featured pictures of lakes",
    "waterfalls": "Featured pictures of waterfalls",
    "forests": "Featured pictures of forests",
    "coasts": "Featured pictures of coasts",
    "phenomena": "Featured pictures of natural phenomena",
    "astronomy": "Featured pictures of astronomy",
}
HOUR = 3600
TTL_LIST = 12 * HOUR          # featured lists and search answers
TTL_FILE = 7 * 24 * HOUR      # one file's details (license changes are rare)
TTL_PAST_DAY = 90 * 24 * HOUR  # the picture of a past day never changes
EXTMETA = "Artist|LicenseShortName|LicenseUrl|ObjectName|Credit|AttributionRequired|DateTimeOriginal"


def _base(**kw):
    p = {"action": "query", "format": "json", "formatversion": "2", "prop": "imageinfo",
         "iiprop": "url|size|mime|extmetadata", "iiurlwidth": str(THUMB), "iiextmetadatafilter": EXTMETA}
    p.update(kw)
    return p


def featured_params(category, limit=20, cont=None):
    p = _base(generator="categorymembers", gcmtitle=f"Category:{category}", gcmtype="file",
              gcmlimit=str(limit), gcmsort="timestamp", gcmdir="desc")
    if cont:
        p["gcmcontinue"] = cont
    return p


def search_params(query, limit=30):
    return _base(generator="search", gsrnamespace="6", gsrlimit=str(limit),
                 gsrsearch=f"{query} filetype:bitmap filew:>1919 fileh:>1079")


def files_params(titles):
    return _base(titles="|".join(titles))


def potd_params(day):
    return {"action": "query", "format": "json", "formatversion": "2", "prop": "revisions",
            "rvprop": "content", "rvslots": "main", "titles": f"Template:Potd/{day.isoformat()}"}


def _sized(thumb_url, width):
    # Commons thumbnail URLs carry the width as "<n>px-"; other standard widths use the same path
    return thumb_url.replace(f"/{THUMB}px-", f"/{width}px-").replace(f"-{THUMB}px-", f"-{width}px-")


def parse_pages(data):
    out = []
    pages = (data or {}).get("query", {}).get("pages", [])
    for page in sorted(pages, key=lambda p: p.get("index", 0)):
        info = (page.get("imageinfo") or [None])[0]
        if not info or info.get("mime") not in MIMES:
            continue
        meta = {k: v.get("value") for k, v in (info.get("extmetadata") or {}).items()}
        title = page.get("title", "")
        name = plain(meta.get("ObjectName"))
        if not name or "QS:" in name:        # Wikidata-rendered titles leak "title QS:P1476,…" markup
            name = title.removeprefix("File:").rsplit(".", 1)[0]
        w, h = int(info.get("width", 0)), int(info.get("height", 0))
        thumb = info.get("thumburl") or info.get("url", "")
        if w > FULL_MAX and thumb:
            full, fw, fh = _sized(thumb, FULL_MAX), FULL_MAX, round(h * FULL_MAX / w)
        else:
            full, fw, fh = info.get("url", ""), w, h
        out.append(Candidate(
            provider=NAME, ref=title, title=name, author=plain(meta.get("Artist")),
            license=plain(meta.get("LicenseShortName")), license_url=meta.get("LicenseUrl") or "",
            source_url=info.get("descriptionurl", ""), credit=plain(meta.get("Credit")),
            thumb_url=thumb, large_url=_sized(thumb, 1920) if w > 1920 else info.get("url", ""),
            full_url=full, width=fw, height=fh,
            extra={"original_width": w, "original_height": h,
                   "attribution_required": str(meta.get("AttributionRequired", "")).lower() == "true"}))
    return out


def parse_potd_filename(data):
    pages = (data or {}).get("query", {}).get("pages", [])
    if not pages or "revisions" not in pages[0]:
        return None
    text = pages[0]["revisions"][0].get("slots", {}).get("main", {}).get("content", "")
    marker = "|1="
    if marker not in text:
        return None
    name = text.split(marker, 1)[1].split("\n", 1)[0].split("|", 1)[0].split("<!--", 1)[0].strip()
    return f"File:{name}" if name else None


# ---- network calls (run in worker threads) ------------------------------------------------------
def featured(topic="landscapes", limit=20):
    return parse_pages(net.get_json(API, featured_params(TOPICS[topic], limit), ttl=TTL_LIST))


def featured_mix(topics=None, per_topic=8):
    out = []
    for t in topics or ("landscapes", "mountains", "lakes", "coasts", "waterfalls", "phenomena"):
        out.extend(featured(t, per_topic))
    return out


def search(query, limit=30):
    return parse_pages(net.get_json(API, search_params(query, limit), ttl=TTL_LIST))


def potd(day=None):
    day = day or date.today()
    past = day < date.today()
    name = parse_potd_filename(net.get_json(API, potd_params(day), ttl=TTL_PAST_DAY if past else HOUR))
    if not name:
        return None
    found = parse_pages(net.get_json(API, files_params([name]), ttl=TTL_FILE))
    if not found:
        return None
    found[0].date = day.isoformat()
    return found[0]


def daily(days=14, start=None):
    start = start or date.today()
    out = []
    for i in range(days):
        c = potd(start - timedelta(days=i))
        if c is not None:
            out.append(c)
    return out


def all_topics(limit=48):
    return everything(featured, list(TOPICS), max(4, limit // len(TOPICS)))
