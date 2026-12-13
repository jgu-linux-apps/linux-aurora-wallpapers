"""The cache folder: source answers (http/), photo previews (images/), thumbnails and partial downloads.

Everything here can be deleted at any time; the app downloads it again when needed. Wallpapers
themselves are not cache (they live in the data folder, see paths.py).
Files are named by a hash of their URL and written atomically. Reading a file refreshes its time,
so prune() removes the least recently used files first.
"""
import hashlib
import os
import time

from . import paths

LIMIT = 300 * 1024 * 1024          # images/ + thumbnails/ together
PART_MAX_AGE = 7 * 24 * 3600       # unfinished downloads older than this are dropped
HTTP_MAX_AGE = 30 * 24 * 3600


def _path(kind, key):
    return os.path.join(paths.cache_dir(), kind, hashlib.sha1(key.encode()).hexdigest())


def read(kind, key, ttl):
    """Cached bytes for key, or None. ttl=None accepts any age."""
    p = _path(kind, key)
    try:
        st = os.stat(p)
        if ttl is not None and time.time() - st.st_mtime > ttl:
            return None
        with open(p, "rb") as f:
            data = f.read()
        if kind != "http":                 # for http/ the time is the age of the answer
            os.utime(p)
        return data
    except OSError:
        return None


def write(kind, key, data):
    p = _path(kind, key)
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        tmp = f"{p}.{os.getpid()}.tmp"
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, p)
    except OSError:
        pass                               # a full disk must not break browsing


def _files(folder):
    out = []
    for root, _dirs, names in os.walk(folder):
        for n in names:
            p = os.path.join(root, n)
            try:
                st = os.stat(p)
            except OSError:
                continue
            out.append((st.st_mtime, st.st_size, p))
    return out


def size(folder=None):
    return sum(s for _t, s, _p in _files(folder or paths.cache_dir()))


def prune(limit=LIMIT, now=None):
    """Keep the cache small: old partial downloads and answers go, previews down to limit (LRU)."""
    now = now or time.time()
    base = paths.cache_dir()
    removed = 0
    for t, s, p in _files(os.path.join(base, "downloads")):
        if now - t > PART_MAX_AGE:
            removed += _rm(p, s)
    for t, s, p in _files(os.path.join(base, "http")):
        if now - t > HTTP_MAX_AGE:
            removed += _rm(p, s)
    pics = sorted(_files(os.path.join(base, "images")) + _files(os.path.join(base, "thumbnails")))
    total = sum(s for _t, s, _p in pics)
    for _t, s, p in pics:
        if total <= limit:
            break
        removed += _rm(p, s)
        total -= s
    return removed


def clear():
    """Delete the whole cache folder's content (never the wallpapers). Returns bytes freed."""
    freed = 0
    for _t, s, p in _files(paths.cache_dir()):
        freed += _rm(p, s)
    return freed


def _rm(p, s):
    try:
        os.remove(p)
        return s
    except OSError:
        return 0
