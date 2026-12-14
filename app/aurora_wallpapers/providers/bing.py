"""Bing photo of the day (www.bing.com/HPImageArchive.aspx, no key needed). Optional, off by default.

The photos belong to their authors and agencies (mostly Getty Images); Microsoft allows them only as
a personal wallpaper. So the source is off until the user turns it on in Preferences, and the
licence line says so. The archive answer covers at most the last 8 days per call (idx 0..7), so
two calls give about two weeks. Items Bing marks with "wp": false are not offered as wallpapers.
"""
import re

from .. import net
from .base import Candidate

API = "https://www.bing.com/HPImageArchive.aspx"
BASE = "https://www.bing.com"
NAME = "bing"
LABEL = "Bing"
LICENSE = "Personal wallpaper use only"
LICENSE_URL = "https://www.microsoft.com/en-us/legal/intellectualproperty/copyright"
TTL_ARCHIVE = 3 * 3600          # a new photo every day; the list changes once a day
TOPICS = {}                     # no topics: the archive of the last days
_CREDIT = re.compile(r"\s*\((?:©|©)\s*([^)]*)\)\s*$")


def archive_params(idx, n=8, market="en-US"):
    return {"format": "js", "idx": str(idx), "n": str(n), "mkt": market,
            "uhd": "1", "uhdwidth": "3840", "uhdheight": "2160"}


def split_copyright(text):
    """"Icelandic horses at sunset (© Jude Limage/Getty Images)" → ("Icelandic horses at sunset", "Jude Limage/Getty Images")."""
    text = (text or "").strip()
    m = _CREDIT.search(text)
    if not m:
        return text, ""
    return text[:m.start()].strip(), m.group(1).strip()


def parse_archive(data):
    out = []
    for item in (data or {}).get("images", []):
        base = item.get("urlbase") or ""
        if not base or item.get("wp") is False:
            continue
        title, credit = split_copyright(item.get("copyright"))
        ref = base.split("id=", 1)[-1]                 # OHR.FourGait_ROW7180202384
        day = item.get("startdate") or ""
        iso = f"{day[:4]}-{day[4:6]}-{day[6:8]}" if len(day) == 8 else ""
        out.append(Candidate(
            provider=NAME, ref=ref, title=title or ref, author=credit or "Bing", license=LICENSE,
            license_url=LICENSE_URL, source_url=item.get("copyrightlink") or BASE, credit=credit,
            thumb_url=f"{BASE}{base}_800x480.jpg", large_url=f"{BASE}{base}_1920x1080.jpg",
            # UHD is 3840×2160; the real size is checked after the download anyway
            full_url=f"{BASE}{base}_UHD.jpg", width=3840, height=2160, date=iso))
    return out


def market(lang=None):
    """Bing market for the user's language; English otherwise (the photo is the same)."""
    return "pl-PL" if (lang or "").startswith("pl") else "en-US"


# ---- network calls (run in worker threads) ------------------------------------------------------
def archive(days=15, lang=None):
    """Photos of the last days, newest first (at most about 15)."""
    out, seen = [], set()
    for idx in (0, 7):
        try:
            items = parse_archive(net.get_json(API, archive_params(idx, 8, market(lang)), ttl=TTL_ARCHIVE))
        except net.NetError:
            if idx == 0:
                raise
            break
        for c in items:
            if c.key not in seen:
                seen.add(c.key)
                out.append(c)
    return out[:days]


def today():
    items = archive(1)
    return items[0] if items else None


def all_topics(limit=48):
    return archive(min(limit, 15))

