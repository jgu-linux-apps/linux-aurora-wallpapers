"""NASA Image and Video Library (images-api.nasa.gov, no key needed).

NASA media are generally not under copyright in the USA, but NASA asks to be credited, forbids use
of its insignia and implied endorsement, and some items belong to third parties (their credit is
shown). Search results only list renditions; an item without a ~large (1920 px) rendition is too
small for a wallpaper and is skipped. The exact size comes from metadata.json.
"""
from .. import net
from .base import Candidate, everything, plain

API = "https://images-api.nasa.gov"
NAME = "nasa"
LABEL = "NASA"
LICENSE = "NASA media (public domain in the USA)"
LICENSE_URL = "https://www.nasa.gov/nasa-brand-center/images-and-media/"
TTL_SEARCH = 24 * 3600
TTL_META = 30 * 24 * 3600
TOPICS = {
    "earth": "earth from space",
    "nebula": "nebula hubble",
    "galaxy": "galaxy",
    "aurora": "aurora from space station",
    "mars": "mars surface panorama",
    "webb": "james webb space telescope image",
}


def search_params(query, page_size=30, page=1):
    return {"q": query, "media_type": "image", "page_size": str(page_size), "page": str(page)}


def parse_search(data):
    out = []
    for item in (data or {}).get("collection", {}).get("items", []):
        d = (item.get("data") or [{}])[0]
        links = {}
        for link in item.get("links", []):
            href = link.get("href", "")
            for kind in ("thumb", "small", "medium", "large", "orig"):
                if f"~{kind}." in href:
                    links[kind] = link
        if "large" not in links or "orig" not in links:
            continue
        large = links["large"]
        w, h = int(large.get("width") or 0), int(large.get("height") or 0)
        nasa_id = d.get("nasa_id", "")
        author = plain(d.get("photographer") or d.get("secondary_creator") or "")
        center = d.get("center") or ""
        out.append(Candidate(
            provider=NAME, ref=nasa_id, title=plain(d.get("title")) or nasa_id,
            author=author or (f"NASA/{center}" if center else "NASA"), license=LICENSE, license_url=LICENSE_URL,
            source_url=f"https://images.nasa.gov/details/{nasa_id}", credit=author,
            thumb_url=links.get("medium", links.get("small", large))["href"], large_url=large["href"],
            full_url=links["orig"]["href"], width=w, height=h, size_exact=False,
            date=(d.get("date_created") or "")[:10], extra={"description": plain(d.get("description"))[:600]}))
    return out


def apply_metadata(c, meta):
    """Fill the exact original size and credit from metadata.json."""
    w, h = meta.get("File:ImageWidth") or meta.get("EXIF:ImageWidth"), meta.get("File:ImageHeight") or meta.get("EXIF:ImageHeight")
    if isinstance(w, int) and isinstance(h, int) and w > 0 and h > 0:
        c.width, c.height, c.size_exact = w, h, True
    credit = plain(meta.get("XMP:Credit") or meta.get("AVAIL:SecondaryCreator") or meta.get("AVAIL:Photographer") or "")
    if credit:
        c.credit = credit
        if c.author.startswith("NASA/") or c.author == "NASA":
            c.author = credit
    return c


# ---- network calls (run in worker threads) ------------------------------------------------------
def search(query, limit=30):
    return parse_search(net.get_json(f"{API}/search", search_params(query, limit), ttl=TTL_SEARCH))


def topic(key, limit=30):
    return search(TOPICS[key], limit)


def refine(c):
    location = net.get_json(f"{API}/metadata/{c.ref}", ttl=TTL_META).get("location")
    if location:
        apply_metadata(c, net.get_json(location, ttl=TTL_META))
    return c


def all_topics(limit=48):
    return everything(topic, list(TOPICS), max(4, limit // len(TOPICS)))
