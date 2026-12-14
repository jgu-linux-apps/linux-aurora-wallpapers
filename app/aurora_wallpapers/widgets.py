"""Building blocks of the window: image loading (local and remote) and photo cards."""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

from . import net, thumbs  # noqa: E402
from .texcache import TextureCache  # noqa: E402
from .i18n import _  # noqa: E402
from .library import Wallpaper  # noqa: E402
from .providers import label as provider_label  # noqa: E402
from .providers.base import Candidate  # noqa: E402

_cache = TextureCache(48 * 1024 * 1024)   # network previews, about 20 of them
_waiting = {}


class SizedPicture(Gtk.Picture):
    """A picture that asks for a small natural size instead of its image's full size.

    Gtk.Picture's natural size is the size of its image (960 px for a thumbnail), and FlowBox
    lays out rows at the children's natural width. This keeps grids flowing and lets the
    picture grow to whatever space it is given (COVER crops it)."""

    def __init__(self, nat_w, height, min_w=0, ratio=None, max_h=None, **kw):
        super().__init__(content_fit=Gtk.ContentFit.COVER, **kw)
        self._size = (min_w, nat_w, height)
        self._ratio, self._max_h = ratio, max_h     # with ratio: height follows the given width
        self.set_overflow(Gtk.Overflow.HIDDEN)

    def do_get_request_mode(self):
        return Gtk.SizeRequestMode.HEIGHT_FOR_WIDTH if self._ratio else Gtk.SizeRequestMode.CONSTANT_SIZE

    def do_measure(self, orientation, for_size):
        min_w, nat_w, height = self._size
        if orientation == Gtk.Orientation.HORIZONTAL:
            return min_w, nat_w, -1, -1
        if self._ratio and for_size > 0:
            height = round(for_size / self._ratio)
            if self._max_h:
                height = min(height, self._max_h)
        return height, height, -1, -1


def from_wallpaper(wp: Wallpaper):
    """A library photo seen as a Candidate, so cards and the preview handle both the same way."""
    return Candidate(provider=wp.provider, ref=wp.provider_ref or wp.id, title=wp.title, author=wp.author,
                     license=wp.license, license_url=wp.license_url, source_url=wp.source_url,
                     width=wp.width, height=wp.height, extra={"wp": wp})


def remote_texture(url, callback):
    """callback(texture) on the main loop; decoded textures are kept in a size-limited LRU cache."""
    if not url:
        return
    tex = _cache.get(url)
    if tex is not None:
        callback(tex)
        return
    if url in _waiting:
        _waiting[url].append(callback)
        return
    _waiting[url] = [callback]

    def fetch_and_decode():
        # decoding a JPEG takes tens of milliseconds: in the worker, not while the grid scrolls
        # (Gdk.Texture.new_from_bytes is thread-safe)
        return Gdk.Texture.new_from_bytes(GLib.Bytes.new(net.get_image(url)))

    def done(tex):
        _cache.put(url, tex)
        for cb in _waiting.pop(url, []):
            cb(tex)

    net.run(fetch_and_decode, on_done=done, on_error=lambda _e: _waiting.pop(url, None))


def load_image(c, cache_dir, callback, large=False):
    """Thumbnail (or large picture) of a Candidate, from the library file or from the network."""
    wp = c.extra.get("wp")
    if wp is not None:
        thumbs.request(cache_dir, wp, callback)
    else:
        remote_texture(c.large_url if large else c.thumb_url, callback)


def subtitle(c):
    parts = [c.author] if c.author else []
    parts.append(provider_label(c.provider) if c.provider != "local" else _("Your own photo"))
    return " · ".join(parts)


def card(c, cache_dir, on_open, height=190, current_id=None, sharp=True, caption=None):
    """A large photo card: picture, title, author · source. Click opens the preview."""
    btn = Gtk.Button(css_classes=["aw-card", "flat"], hexpand=True)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    overlay = Gtk.Overlay()
    pic = SizedPicture(300, height, min_w=200, css_classes=["aw-thumb"], hexpand=True)
    overlay.set_child(pic)
    wp = c.extra.get("wp")
    if wp is not None and wp.id == current_id:
        overlay.add_overlay(Gtk.Label(label=_("On your desktop"), css_classes=["aw-badge", "current"],
                                      halign=Gtk.Align.START, valign=Gtk.Align.START))
    if wp is not None and wp.favorite:
        overlay.add_overlay(Gtk.Image(icon_name="aw-heart-filled-symbolic", css_classes=["aw-fav"],
                                      halign=Gtk.Align.END, valign=Gtk.Align.START))
    if caption:
        overlay.add_overlay(Gtk.Label(label=caption, css_classes=["aw-badge"],
                                      halign=Gtk.Align.START, valign=Gtk.Align.END))
    if not sharp:
        warn = Gtk.Image(icon_name="dialog-warning-symbolic", css_classes=["aw-badge"],
                         halign=Gtk.Align.END, valign=Gtk.Align.END)
        overlay.add_overlay(warn)
    box.append(overlay)
    # max_width_chars keeps the labels' natural width small (FlowBox flows at natural width)
    box.append(Gtk.Label(label=c.title, xalign=0, ellipsize=3, max_width_chars=20, css_classes=["aw-card-title"]))
    box.append(Gtk.Label(label=subtitle(c), xalign=0, ellipsize=3, max_width_chars=20, css_classes=["aw-card-sub"]))
    btn.set_child(box)
    btn.set_tooltip_text(c.title)
    btn.connect("clicked", lambda *_: on_open(c))
    load_image(c, cache_dir, pic.set_paintable)
    return btn


def flow(min_per_line=1, max_per_line=3):
    return Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True, min_children_per_line=min_per_line,
                       max_children_per_line=max_per_line, column_spacing=14, row_spacing=14, valign=Gtk.Align.START)


def fill_flow(box, widgets):
    while (child := box.get_first_child()) is not None:
        box.remove(child)
    for w in widgets:
        box.append(w)
