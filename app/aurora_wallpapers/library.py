"""The wallpaper library: photo files plus an SQLite database with metadata, favorites and history.

Ids are the first 16 hex digits of the SHA-256 of the file, so importing the same photo twice gives
the same entry. Only files inside the library folder are ever used as wallpapers.
"""
import hashlib
import os
import shutil
import sqlite3
from dataclasses import dataclass, asdict

from . import imageinfo, timeutil

SCHEMA = """
CREATE TABLE IF NOT EXISTS wallpapers (
    id TEXT PRIMARY KEY,
    provider TEXT NOT NULL,
    provider_ref TEXT NOT NULL DEFAULT '',
    title TEXT NOT NULL DEFAULT '',
    author TEXT NOT NULL DEFAULT '',
    license TEXT NOT NULL DEFAULT '',
    license_url TEXT NOT NULL DEFAULT '',
    source_url TEXT NOT NULL DEFAULT '',
    file TEXT NOT NULL,
    width INTEGER NOT NULL DEFAULT 0,
    height INTEGER NOT NULL DEFAULT 0,
    added_at TEXT NOT NULL,
    favorite INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS history (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    wallpaper_id TEXT NOT NULL,
    set_by TEXT NOT NULL,
    set_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""
EXTENSIONS = {"jpeg": ".jpg", "png": ".png", "webp": ".webp", "tiff": ".tif", "avif": ".avif", "heif": ".heic"}


class ImportError_(Exception):
    """A file could not be added to the library (message is shown to the user)."""


@dataclass
class Wallpaper:
    id: str
    provider: str
    title: str
    author: str
    license: str
    license_url: str
    source_url: str
    file: str
    width: int
    height: int
    added_at: str
    favorite: bool
    provider_ref: str = ""

    def to_state(self):
        d = asdict(self)
        for k in ("added_at", "favorite", "provider_ref"):
            d.pop(k)
        return d


def file_id(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def title_from_name(path):
    stem = os.path.splitext(os.path.basename(path))[0]
    return " ".join(stem.replace("_", " ").replace("-", " ").split()) or stem


class Library:
    def __init__(self, base_dir):
        self.base = base_dir
        self.files = os.path.join(base_dir, "wallpapers")
        os.makedirs(self.files, exist_ok=True)
        self.db = sqlite3.connect(os.path.join(base_dir, "library.db"))
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.db.commit()

    def close(self):
        self.db.close()

    # ---- wallpapers -------------------------------------------------------------------------
    def _row(self, row):
        return None if row is None else Wallpaper(
            id=row["id"], provider=row["provider"], title=row["title"], author=row["author"],
            license=row["license"], license_url=row["license_url"], source_url=row["source_url"],
            file=row["file"], width=row["width"], height=row["height"], added_at=row["added_at"],
            favorite=bool(row["favorite"]), provider_ref=row["provider_ref"])

    def get(self, wid):
        if not isinstance(wid, str):
            return None
        return self._row(self.db.execute("SELECT * FROM wallpapers WHERE id = ?", (wid,)).fetchone())

    def all(self, favorites_only=False):
        sql = "SELECT * FROM wallpapers" + (" WHERE favorite = 1" if favorites_only else "")
        return [self._row(r) for r in self.db.execute(sql + " ORDER BY added_at DESC, id")]

    def find(self, provider, ref):
        row = self.db.execute("SELECT * FROM wallpapers WHERE provider = ? AND provider_ref = ? AND provider_ref != ''",
                              (provider, ref)).fetchone()
        return self._row(row)

    def known_keys(self):
        """{"provider:ref"} of photos from sources that are already in the library."""
        return {f"{p}:{r}" for p, r in self.db.execute(
            "SELECT provider, provider_ref FROM wallpapers WHERE provider_ref != ''")}

    def import_candidate(self, c, staged):
        """Record a downloaded source photo (staged by stage()) with its author and license."""
        return self.import_file(staged[1], provider=c.provider, title=c.title, author=c.author, license=c.license,
                                license_url=c.license_url, source_url=c.source_url, provider_ref=c.ref,
                                staged=staged)

    def count(self):
        return self.db.execute("SELECT COUNT(*) FROM wallpapers").fetchone()[0]

    def stage(self, src):
        """File work of an import, safe to run in a worker thread (no database access).

        Returns (id, library_path, width, height, already_there)."""
        info = imageinfo.probe(src)
        if info is None:
            raise ImportError_("not-an-image")
        fmt, width, height = info
        wid = file_id(src)
        dest = os.path.join(self.files, wid + EXTENSIONS.get(fmt, os.path.splitext(src)[1].lower() or ".img"))
        already = os.path.exists(dest)
        if not already:
            tmp = dest + f".{os.getpid()}.part"
            shutil.copyfile(src, tmp)
            os.replace(tmp, dest)
        return wid, dest, width, height, already

    def import_file(self, src, provider="local", title=None, author="", license="", license_url="",
                    source_url="", provider_ref="", staged=None):
        """Copy a photo into the library and return its Wallpaper (the existing one if already there)."""
        wid, dest, width, height, _already = staged or self.stage(src)
        existing = self.get(wid)
        if existing is not None and os.path.exists(existing.file):
            return existing
        wp = Wallpaper(id=wid, provider=provider, title=title or title_from_name(src), author=author,
                       license=license, license_url=license_url, source_url=source_url, file=dest,
                       width=width, height=height, added_at=timeutil.iso(timeutil.now()), favorite=False,
                       provider_ref=provider_ref)
        with self.db:
            self.db.execute(
                "INSERT OR REPLACE INTO wallpapers (id, provider, provider_ref, title, author, license, license_url,"
                " source_url, file, width, height, added_at, favorite) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (wp.id, wp.provider, wp.provider_ref, wp.title, wp.author, wp.license, wp.license_url,
                 wp.source_url, wp.file, wp.width, wp.height, wp.added_at, 0))
        return wp

    def set_favorite(self, wid, value):
        with self.db:
            self.db.execute("UPDATE wallpapers SET favorite = ? WHERE id = ?", (1 if value else 0, wid))

    def remove(self, wid):
        """Delete a photo and its history entries. The caller must not remove the current wallpaper."""
        wp = self.get(wid)
        if wp is None:
            return False
        with self.db:
            self.db.execute("DELETE FROM wallpapers WHERE id = ?", (wid,))
            self.db.execute("DELETE FROM history WHERE wallpaper_id = ?", (wid,))
        if os.path.dirname(os.path.abspath(wp.file)) == os.path.abspath(self.files):
            try:
                os.remove(wp.file)
            except FileNotFoundError:
                pass
        return True

    # ---- disk space -------------------------------------------------------------------------
    def _bytes(self, wp):
        try:
            return os.path.getsize(wp.file)
        except OSError:
            return 0

    def usage(self):
        """(bytes of downloaded photos, bytes of your own photos)."""
        down = own = 0
        for wp in self.all():
            if wp.provider == "local":
                own += self._bytes(wp)
            else:
                down += self._bytes(wp)
        return down, own

    def trim(self, limit_bytes, protect=(), keep_recent=5):
        """Remove the least recently used downloaded photos until they fit in limit_bytes.

        Never removed: your own photos, favorites, the ids in protect (the current wallpaper) and
        the last keep_recent wallpapers of the history. Returns the removed ids."""
        if limit_bytes <= 0:
            return []
        recent = []
        for _seq, wid, _by, _at in reversed(self.history()):
            if wid not in recent:
                recent.append(wid)
            if len(recent) >= keep_recent:
                break
        keep = set(protect) | set(recent)
        downloaded = [w for w in self.all() if w.provider != "local"]
        total = sum(self._bytes(w) for w in downloaded)
        if total <= limit_bytes:
            return []
        used = self.last_used()
        candidates = sorted((w for w in downloaded if not w.favorite and w.id not in keep),
                            key=lambda w: (used.get(w.id) or w.added_at, w.id))
        removed = []
        for w in candidates:
            if total <= limit_bytes:
                break
            size = self._bytes(w)
            if self.remove(w.id):
                removed.append(w.id)
                total -= size
        return removed

    # ---- history ----------------------------------------------------------------------------
    def add_history(self, wid, set_by, set_at):
        with self.db:
            cur = self.db.execute("INSERT INTO history (wallpaper_id, set_by, set_at) VALUES (?,?,?)",
                                  (wid, set_by, set_at))
        return cur.lastrowid

    def history(self):
        """[(seq, wallpaper_id, set_by, set_at)] oldest first."""
        return [tuple(r) for r in self.db.execute("SELECT seq, wallpaper_id, set_by, set_at FROM history ORDER BY seq")]

    def last_used(self):
        """{wallpaper_id: set_at of its latest history entry}."""
        return {r[0]: r[1] for r in self.db.execute(
            "SELECT wallpaper_id, MAX(set_at) FROM history GROUP BY wallpaper_id")}

    # ---- small key/value store (internal, not part of the contract) -------------------------
    def meta(self, key, default=None):
        row = self.db.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
        return default if row is None else row[0]

    def set_meta(self, key, value):
        with self.db:
            if value is None:
                self.db.execute("DELETE FROM meta WHERE key = ?", (key,))
            else:
                self.db.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)", (key, str(value)))
