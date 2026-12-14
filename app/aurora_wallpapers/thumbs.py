"""Thumbnails for the grid: decoded once in a worker thread, kept as JPEG files in the cache.

Large photos (4K and more) are never loaded whole into the grid; the grid only shows these small
files. EXIF orientation is applied, so phone photos are not shown sideways.
"""
import os
from concurrent.futures import ThreadPoolExecutor

import gi

gi.require_version("Gdk", "4.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, GLib  # noqa: E402

from .texcache import TextureCache  # noqa: E402

WIDTH = 560
_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="thumbs")
_textures = TextureCache(48 * 1024 * 1024)   # library thumbnails, about 60 of them


def path_for(cache_dir, wid):
    return os.path.join(cache_dir, "thumbnails", f"{wid}-{WIDTH}.jpg")


def _texture(src, dest):
    """In the worker: make the thumbnail file if needed and decode it (thread-safe in GTK 4)."""
    return Gdk.Texture.new_from_filename(_make(src, dest))


def _make(src, dest):
    if not os.path.exists(dest):
        pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(src, WIDTH, WIDTH, True)
        pb = pb.apply_embedded_orientation() or pb
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        pb.savev(dest + ".tmp", "jpeg", ["quality"], ["88"])
        os.replace(dest + ".tmp", dest)
    return dest


def for_state(cache_dir, current):
    """Make (once) and return the thumbnail of the current wallpaper, for the panel menu."""
    if not current.get("file") or not os.path.exists(current["file"]):
        return None
    return _make(current["file"], path_for(cache_dir, current["id"]))


def request(cache_dir, wp, callback):
    """Call callback(texture) on the main loop when the thumbnail of wp is ready."""
    tex = _textures.get(wp.id)
    if tex is not None:
        callback(tex)
        return
    dest = path_for(cache_dir, wp.id)

    def done(fut):
        try:
            tex = fut.result()
        except Exception:
            return
        GLib.idle_add(_deliver, wp.id, tex, callback)

    _pool.submit(_texture, wp.file, dest).add_done_callback(done)


def _deliver(wid, tex, callback):
    _textures.put(wid, tex)
    callback(tex)
    return False


def forget(cache_dir, wid):
    _textures.pop(wid)
    try:
        os.remove(path_for(cache_dir, wid))
    except FileNotFoundError:
        pass
