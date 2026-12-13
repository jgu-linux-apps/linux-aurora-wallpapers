"""What every photo source returns: a Candidate (a photo that may or may not be in the library yet)."""
import html
import re
from dataclasses import dataclass, field

_TAG = re.compile(r"<[^>]+>")
RENDITION_CAP = 1900          # NASA ~large renditions are at most 1920 px on the long side


def plain(text):
    """HTML from source metadata → one line of plain text."""
    if not text:
        return ""
    text = _TAG.sub(" ", str(text))
    return " ".join(html.unescape(text).split())


@dataclass
class Candidate:
    provider: str
    ref: str                     # id inside the provider (file title, nasa_id)
    title: str
    author: str = ""
    license: str = ""
    license_url: str = ""
    source_url: str = ""
    credit: str = ""
    thumb_url: str = ""          # ~960 px, grid and cards
    large_url: str = ""          # ~1920 px, hero and preview
    full_url: str = ""           # what is downloaded for the wallpaper (≤ 3840 px wide when possible)
    width: int = 0               # size of full_url's picture (or a lower bound, see size_exact)
    height: int = 0
    size_exact: bool = True
    date: str = ""               # e.g. the day of a picture of the day
    extra: dict = field(default_factory=dict)

    @property
    def key(self):
        return f"{self.provider}:{self.ref}"

    @property
    def landscape(self):
        return self.width >= self.height


def suitable(c, min_w, min_h, orientation="landscape", screen=(16, 9)):
    """True if the photo is sharp enough after cropping to the screen shape, never scaled up."""
    from ..imageinfo import is_sharp_enough
    if c.width <= 0 or c.height <= 0:
        return False
    if orientation == "landscape" and c.width < c.height:
        return False
    if orientation == "panorama" and c.width < 2 * c.height:
        return False
    if not c.size_exact and c.width >= RENDITION_CAP:
        return True          # a capped preview size: the original is at least this big, checked before use
    return is_sharp_enough(c.width, c.height, min_w, min_h, *screen)


def interleave(lists):
    """[[a1, a2], [b1, b2]] → [a1, b1, a2, b2], without repeats: a mix of topics side by side."""
    out, seen = [], set()
    for i in range(max((len(x) for x in lists), default=0)):
        for x in lists:
            if i < len(x) and x[i].key not in seen:
                seen.add(x[i].key)
                out.append(x[i])
    return out


def everything(fetch_topic, topics, per_topic):
    """All topics of a source mixed; a topic that fails is skipped, all failing raises the first error."""
    lists, errors = [], []
    for t in topics:
        try:
            lists.append(fetch_topic(t, per_topic))
        except Exception as e:          # noqa: BLE001 – network errors of one topic only
            errors.append(e)
    if not lists and errors:
        raise errors[0]
    return interleave(lists)
