"""Finding and downloading a new photo for change-now / next / scheduled-check. Blocking: run with net.run().

No database access here (SQLite stays on the main thread): the caller passes the keys it already has
and gets back staged files, which it then records in the library.
"""
import os
import random

from . import net
from . import i18n
from .providers import bing, nasa, wikimedia
from .providers.base import suitable


class NothingFound(Exception):
    """All sources answered, but none had a new photo that is sharp enough."""


def _candidates(name, rng, today=None):
    if name == wikimedia.NAME:
        first = wikimedia.potd(today)
        if first is not None:
            yield first
        rest = wikimedia.featured_mix(per_topic=10)
        rng.shuffle(rest)
        yield from rest
    elif name == nasa.NAME:
        keys = list(nasa.TOPICS)
        rng.shuffle(keys)
        for key in keys[:2]:
            items = nasa.topic(key, 40)
            rng.shuffle(items)
            yield from items
    elif name == bing.NAME:
        items = bing.archive(15, i18n.lang())
        if items:
            yield items[0]                  # today's photo first, like the Wikimedia picture of the day
            rest = items[1:]
            rng.shuffle(rest)
            yield from rest


def pick_new(order, known_keys, min_w, min_h, rng=None, screen=(16, 9), today=None, max_refine=6):
    """First sharp-enough landscape photo, not in the library yet, from the sources in order."""
    rng = rng or random.Random()
    errors = []
    for name in order:
        refined = 0
        try:
            for c in _candidates(name, rng, today):
                if c.key in known_keys or not suitable(c, min_w, min_h, "landscape", screen):
                    continue
                if not c.size_exact:
                    if refined >= max_refine:
                        break
                    refined += 1
                    nasa.refine(c)
                    if not suitable(c, min_w, min_h, "landscape", screen):
                        continue
                return c
        except net.NetError as e:
            errors.append(e)
    if errors and len(errors) == len(order):
        raise errors[0]
    raise NothingFound()


def download(c, library, tmp_dir, min_w, min_h, screen=(16, 9)):
    """Download c.full_url and stage it into the library folder. Returns library.stage()'s tuple."""
    os.makedirs(tmp_dir, exist_ok=True)
    safe = "".join(ch if ch.isalnum() else "_" for ch in c.ref)[:80]
    tmp = os.path.join(tmp_dir, f"{c.provider}-{safe}")
    net.download(c.full_url, tmp)
    try:
        staged = library.stage(tmp)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    _wid, _path, w, h, _already = staged
    c.width, c.height, c.size_exact = w, h, True          # the real size, whatever the metadata said
    if not suitable(c, min_w, min_h, "any", screen):
        raise NothingFound()
    return staged


def fetch_new(order, known_keys, library, tmp_dir, min_w, min_h, rng=None, screen=(16, 9)):
    c = pick_new(order, known_keys, min_w, min_h, rng, screen)
    return c, download(c, library, tmp_dir, min_w, min_h, screen)
