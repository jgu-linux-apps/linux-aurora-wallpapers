"""Main window: sidebar (sections + the wallpaper on the desktop) and a photo grid with a preview page."""
import os
from concurrent.futures import ThreadPoolExecutor

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Adw, Gdk, GdkPixbuf, Gio, GLib, GObject, Gtk  # noqa: E402

from . import APP_ID, HOMEPAGE, VERSION, background, imageinfo, paths, thumbs  # noqa: E402
from .i18n import _  # noqa: E402
from .library import ImportError_  # noqa: E402

SECTIONS = (("library", "folder-pictures-symbolic", "Library"),
            ("favorites", "starred-symbolic", "Favorites"),
            ("history", "document-open-recent-symbolic", "History"))
EMPTY = {"library": ("Start your library",
                     "Add your own photos. Photo sources such as Wikimedia Commons and NASA come in the next version."),
         "favorites": ("No favorites yet", "Mark a photo with the star to keep it here."),
         "history": ("No history yet", "Wallpapers you set will be listed here.")}
ERRORS = {"library-empty": "No other photo in the library", "file-missing": "The photo file is missing"}
PREVIEW_WIDTH = 1800
TILE_W, TILE_H = 236, 140
_worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="import")


def local_date(text):
    dt = GLib.DateTime.new_from_iso8601(text, None) if text else None
    return dt.to_local().format("%-d %B %Y, %H:%M") if dt else ""


class WallpaperObj(GObject.Object):
    def __init__(self, wp, subtitle=""):
        super().__init__()
        self.wp = wp
        self.subtitle = subtitle


class Window(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title=_("Aurora Wallpapers"))
        self.app = app
        self.svc = app.service
        self.lib = app.library
        self.settings = app.settings
        self.cache = paths.cache_dir()
        self.section = "library"
        self.current_id = None
        self.preview = None
        self.set_size_request(360, 480)
        self.set_default_size(self.settings.get_int("window-width"), self.settings.get_int("window-height"))
        if self.settings.get_boolean("window-maximized"):
            self.maximize()
        self._win_actions()
        self._build()
        self.svc.listeners.append(self.refresh)
        self.connect("close-request", self._on_close)
        self.refresh()

    # ---- building ---------------------------------------------------------------------------
    def _win_actions(self):
        for name, func in (("import", self.import_dialog), ("previous", lambda: self._do("previous")),
                           ("next", lambda: self._do("next")), ("change-now", lambda: self._do("change-now"))):
            act = Gio.SimpleAction.new(name, None)
            act.connect("activate", lambda _a, _p, f=func: f())
            self.add_action(act)

    def _build(self):
        self.toasts = Adw.ToastOverlay()
        self.split = Adw.NavigationSplitView(min_sidebar_width=240, max_sidebar_width=300)
        self.split.set_sidebar(Adw.NavigationPage(child=self._sidebar(), title=_("Aurora Wallpapers"), tag="sidebar"))
        self.nav = Adw.NavigationView()
        self.grid_page = Adw.NavigationPage(child=self._grid(), title=_("Library"), tag="grid")
        self.nav.add(self.grid_page)
        self.nav.connect("popped", lambda *_: setattr(self, "preview", None))
        self.split.set_content(Adw.NavigationPage(child=self.nav, title=_("Photos"), tag="content"))
        self.toasts.set_child(self.split)
        self.set_content(self.toasts)
        bp = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 720sp"))
        bp.add_setter(self.split, "collapsed", True)
        self.add_breakpoint(bp)

    def _sidebar(self):
        tv = Adw.ToolbarView()
        hb = Adw.HeaderBar()
        hb.set_title_widget(Adw.WindowTitle(title=_("Aurora Wallpapers")))
        tv.add_top_bar(hb)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.nav_list = Gtk.ListBox(css_classes=["navigation-sidebar"])
        for key, icon, label in SECTIONS:
            row = Gtk.ListBoxRow()
            row.key = key
            inner = Gtk.Box(spacing=12, margin_top=4, margin_bottom=4, margin_start=4)
            inner.append(Gtk.Image(icon_name=icon))
            inner.append(Gtk.Label(label=_(label), xalign=0, hexpand=True))
            row.set_child(inner)
            self.nav_list.append(row)
        self.nav_list.select_row(self.nav_list.get_row_at_index(0))
        self.nav_list.connect("row-activated", self._on_section)
        box.append(self.nav_list)
        box.append(Gtk.Box(vexpand=True))
        box.append(self._now_card())
        tv.set_content(box)
        return tv

    def _now_card(self):
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, css_classes=["aw-now"],
                       margin_start=10, margin_end=10, margin_bottom=10)
        card.append(Gtk.Label(label=_("On your desktop"), xalign=0, css_classes=["caption-heading", "dim-label"]))
        self.now_pic = Gtk.Picture(content_fit=Gtk.ContentFit.COVER, css_classes=["aw-thumb"])
        self.now_pic.set_overflow(Gtk.Overflow.HIDDEN)
        frame = Gtk.AspectFrame(ratio=16 / 9, obey_child=False, child=self.now_pic)
        card.append(frame)
        self.now_title = Gtk.Label(xalign=0, ellipsize=3, css_classes=["aw-now-title"])
        self.now_sub = Gtk.Label(xalign=0, ellipsize=3, css_classes=["aw-now-sub"])
        card.append(self.now_title)
        card.append(self.now_sub)
        row = Gtk.Box(spacing=6, halign=Gtk.Align.CENTER)
        self.prev_btn = Gtk.Button(icon_name="go-previous-symbolic", tooltip_text=_("Previous wallpaper"),
                                   action_name="win.previous", css_classes=["circular", "flat"])
        shuffle = Gtk.Button(icon_name="media-playlist-shuffle-symbolic", tooltip_text=_("Change now"),
                             action_name="win.change-now", css_classes=["circular", "flat"])
        nxt = Gtk.Button(icon_name="go-next-symbolic", tooltip_text=_("Next wallpaper"),
                         action_name="win.next", css_classes=["circular", "flat"])
        for b in (self.prev_btn, shuffle, nxt):
            row.append(b)
        card.append(row)
        return card

    def _grid(self):
        tv = Adw.ToolbarView()
        hb = Adw.HeaderBar()
        hb.pack_start(Gtk.Button(icon_name="list-add-symbolic", tooltip_text=_("Add photos"), action_name="win.import"))
        menu = Gio.Menu()
        menu.append(_("About Aurora Wallpapers"), "app.about")
        hb.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu, primary=True,
                                   tooltip_text=_("Main menu")))
        tv.add_top_bar(hb)
        self.banner = Adw.Banner()
        self._extensions_app = Gio.DesktopAppInfo.new("org.gnome.Extensions.desktop")
        if self._extensions_app is not None:
            self.banner.set_button_label(_("Open Extensions"))
            self.banner.connect("button-clicked", lambda *_: self._extensions_app.launch([], None))
        tv.add_top_bar(self.banner)

        self.store = Gio.ListStore.new(WallpaperObj)
        factory = Gtk.SignalListItemFactory()
        factory.connect("setup", self._tile_setup)
        factory.connect("bind", self._tile_bind)
        self.gridview = Gtk.GridView(model=Gtk.NoSelection.new(self.store), factory=factory, max_columns=6,
                                     min_columns=1, css_classes=["aw-grid"], single_click_activate=True, margin_start=12, margin_end=12,
                                     margin_top=12, margin_bottom=12)
        self.gridview.connect("activate", lambda gv, pos: self.open_preview(self.store.get_item(pos).wp))
        scroller = Gtk.ScrolledWindow(child=self.gridview, hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)

        self.empty = Adw.StatusPage(icon_name="image-x-generic-symbolic")
        add = Gtk.Button(label=_("Add photos…"), action_name="win.import", halign=Gtk.Align.CENTER,
                         css_classes=["suggested-action", "pill"])
        self.empty.set_child(add)
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        self.stack.add_named(scroller, "grid")
        self.stack.add_named(self.empty, "empty")
        tv.set_content(self.stack)
        return tv

    # ---- grid tiles -------------------------------------------------------------------------
    def _tile_setup(self, _f, li):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["aw-tile"], width_request=TILE_W)
        overlay = Gtk.Overlay()
        # a fixed height with COVER keeps every tile the same size whatever the photo's shape
        pic = Gtk.Picture(content_fit=Gtk.ContentFit.COVER, css_classes=["aw-thumb"], height_request=TILE_H)
        pic.set_overflow(Gtk.Overflow.HIDDEN)
        overlay.set_child(pic)
        badge = Gtk.Label(label=_("On your desktop"), css_classes=["aw-badge", "current"],
                          halign=Gtk.Align.START, valign=Gtk.Align.START)
        star = Gtk.Image(icon_name="starred-symbolic", css_classes=["aw-star"],
                         halign=Gtk.Align.END, valign=Gtk.Align.START)
        warn = Gtk.Image(icon_name="dialog-warning-symbolic", css_classes=["aw-badge"],
                         halign=Gtk.Align.END, valign=Gtk.Align.END)
        for w in (badge, star, warn):
            overlay.add_overlay(w)
        title = Gtk.Label(xalign=0, ellipsize=3, css_classes=["aw-tile-title"])
        sub = Gtk.Label(xalign=0, ellipsize=3, css_classes=["aw-tile-sub"])
        box.append(overlay)
        box.append(title)
        box.append(sub)
        box.parts = (pic, badge, star, warn, title, sub)
        li.set_child(box)

    def _tile_bind(self, _f, li):
        obj = li.get_item()
        wp = obj.wp
        pic, badge, star, warn, title, sub = li.get_child().parts
        title.set_label(wp.title)
        sub.set_label(obj.subtitle or f"{wp.width} × {wp.height}")
        badge.set_visible(wp.id == self.current_id)
        star.set_visible(wp.favorite)
        sharp = self._sharp(wp)
        warn.set_visible(not sharp)
        warn.set_tooltip_text(None if sharp else self._soft_text())
        pic.set_paintable(None)
        thumbs.request(self.cache, wp, lambda tex: li.get_item() is obj and pic.set_paintable(tex))

    def _sharp(self, wp):
        return imageinfo.is_sharp_enough(wp.width, wp.height, self.settings.get_uint("min-width"),
                                         self.settings.get_uint("min-height"))

    def _soft_text(self):
        return _("Lower than {w}×{h} – may look soft on your screen",
                 w=self.settings.get_uint("min-width"), h=self.settings.get_uint("min-height"))

    # ---- refresh ----------------------------------------------------------------------------
    def refresh(self):
        state = self.svc.build_state()
        self.current_id = state["current"]["id"] if state["current"] else None
        items = self._items()
        self.store.splice(0, self.store.get_n_items(), items)
        label = dict((k, l) for k, _i, l in SECTIONS)[self.section]
        self.grid_page.set_title(_(label))
        if items:
            self.stack.set_visible_child_name("grid")
        else:
            t, d = EMPTY[self.section]
            self.empty.set_title(_(t))
            self.empty.set_description(_(d))
            self.empty.get_child().set_visible(self.section == "library")
            self.stack.set_visible_child_name("empty")
        self._refresh_now(state)
        self._refresh_banner()
        if self.preview is not None:
            self._refresh_preview()

    def _items(self):
        if self.section == "history":
            seen, out = set(), []
            for _seq, wid, _by, at in reversed(self.lib.history()):
                wp = self.lib.get(wid)
                if wp is not None and wid not in seen:
                    seen.add(wid)
                    out.append(WallpaperObj(wp, _("Set {date}", date=local_date(at))))
            return out
        return [WallpaperObj(wp) for wp in self.lib.all(favorites_only=self.section == "favorites")]

    def _refresh_now(self, state):
        cur = state["current"]
        self.prev_btn.set_sensitive(state["can_previous"])
        if not cur:
            self.now_title.set_label(_("Nothing set yet"))
            self.now_sub.set_label("")
            self.now_pic.set_paintable(None)
            return
        wp = self.lib.get(cur["id"])
        self.now_title.set_label(cur["title"])
        self.now_sub.set_label(cur["author"] or (_("Your own photo") if cur["provider"] == "local" else ""))
        if wp is not None:
            wid = wp.id
            thumbs.request(self.cache, wp, lambda tex: self.current_id == wid and self.now_pic.set_paintable(tex))

    def _refresh_banner(self):
        found = background.conflicting_extensions()
        if found:
            self.banner.set_title(_("{names} also changes the wallpaper. The two will overwrite each other.",
                                    names=", ".join(name for _u, name in found)))
        self.banner.set_revealed(bool(found))

    # ---- preview ----------------------------------------------------------------------------
    def open_preview(self, wp):
        tv = Adw.ToolbarView()
        hb = Adw.HeaderBar()
        fav = Gtk.ToggleButton()
        fav.connect("toggled", lambda b: self._toggle_favorite(wp.id, b.get_active()))
        rm = Gtk.Button(icon_name="user-trash-symbolic", tooltip_text=_("Remove from library"))
        rm.connect("clicked", lambda *_: self._confirm_remove(wp))
        hb.pack_end(rm)
        hb.pack_end(fav)
        tv.add_top_bar(hb)

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, margin_top=18, margin_bottom=24,
                       margin_start=18, margin_end=18)
        pic = Gtk.Picture(content_fit=Gtk.ContentFit.COVER, css_classes=["aw-preview"])
        pic.set_overflow(Gtk.Overflow.HIDDEN)
        ratio = max(0.5, min(3.0, wp.width / wp.height)) if wp.height else 16 / 9
        body.append(Gtk.AspectFrame(ratio=ratio, obey_child=False, child=pic))
        thumbs.request(self.cache, wp, lambda tex: pic.get_paintable() is None and pic.set_paintable(tex))
        self._load_full(wp, pic)

        set_btn = Gtk.Button(halign=Gtk.Align.CENTER, css_classes=["suggested-action", "aw-set"])
        set_btn.connect("clicked", lambda *_: self._do("set", wp.id))
        body.append(set_btn)

        group = Adw.PreferencesGroup()
        local = wp.provider == "local"
        group.add(self._info_row(_("Author"), wp.author or (_("Your own photo") if local else _("Unknown"))))
        group.add(self._info_row(_("License"), wp.license or (_("Your own file") if local else _("Unknown")),
                                 wp.license_url))
        if wp.source_url:
            group.add(self._info_row(_("Source"), wp.source_url, wp.source_url))
        res = self._info_row(_("Resolution"), f"{wp.width} × {wp.height}")
        if not self._sharp(wp):
            res.set_subtitle(f"{wp.width} × {wp.height} · {self._soft_text()}")
            res.add_suffix(Gtk.Image(icon_name="dialog-warning-symbolic", css_classes=["aw-warn"]))
        group.add(res)
        group.add(self._info_row(_("Added"), local_date(wp.added_at)))
        body.append(group)

        clamp = Adw.Clamp(maximum_size=1100, tightening_threshold=900, child=body)
        tv.set_content(Gtk.ScrolledWindow(child=clamp, hscrollbar_policy=Gtk.PolicyType.NEVER))
        page = Adw.NavigationPage(child=tv, title=wp.title, tag="preview")
        self.preview = (wp.id, set_btn, fav)
        self._refresh_preview()
        self.nav.push(page)
        self.split.set_show_content(True)

    def _info_row(self, title, value, url=None):
        row = Adw.ActionRow(title=title, subtitle=value, subtitle_selectable=True, css_classes=["property"])
        if url:
            btn = Gtk.Button(icon_name="adw-external-link-symbolic", valign=Gtk.Align.CENTER,
                             css_classes=["flat"], tooltip_text=url)
            btn.connect("clicked", lambda *_: Gtk.UriLauncher.new(url).launch(self, None, None, None))
            row.add_suffix(btn)
        return row

    def _load_full(self, wp, pic):
        def work():
            pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(wp.file, PREVIEW_WIDTH, PREVIEW_WIDTH, True)
            return pb.apply_embedded_orientation() or pb

        def done(fut):
            try:
                pb = fut.result()
            except Exception:
                return
            GLib.idle_add(lambda: (pic.set_paintable(Gdk.Texture.new_for_pixbuf(pb)), False)[1])

        _worker.submit(work).add_done_callback(done)

    def _refresh_preview(self):
        wid, set_btn, fav = self.preview
        wp = self.lib.get(wid)
        if wp is None:
            return
        set_btn.set_label(_("Set as wallpaper again") if wid == self.current_id else _("Set as wallpaper"))
        if fav.get_active() != wp.favorite:
            fav.set_active(wp.favorite)
        fav.set_icon_name("starred-symbolic" if wp.favorite else "non-starred-symbolic")
        fav.set_tooltip_text(_("Remove from favorites") if wp.favorite else _("Add to favorites"))

    def _toggle_favorite(self, wid, value):
        wp = self.lib.get(wid)
        if wp is not None and wp.favorite != value:
            self.svc.set_favorite(wid, value)

    def _confirm_remove(self, wp):
        if wp.id == self.current_id:
            self.toast(_("The photo on your desktop can't be removed"))
            return
        dlg = Adw.AlertDialog(heading=_("Remove this photo?"),
                              body=_("The photo is deleted from the library folder. "
                                     "The original file you imported is not touched."))
        dlg.add_response("cancel", _("Cancel"))
        dlg.add_response("remove", _("Remove"))
        dlg.set_response_appearance("remove", Adw.ResponseAppearance.DESTRUCTIVE)
        dlg.set_default_response("cancel")
        dlg.set_close_response("cancel")

        def on_response(_d, response):
            if response == "remove" and self.svc.remove(wp.id):
                thumbs.forget(self.cache, wp.id)
                self.nav.pop_to_tag("grid")
        dlg.connect("response", on_response)
        dlg.present(self)

    # ---- actions ----------------------------------------------------------------------------
    def _do(self, action, wid=None):
        param = GLib.Variant("s", wid) if wid is not None else None
        before = self.svc.store.load().get("last_success")
        self.app.activate_action(action, param)
        state = self.svc.store.load()
        err = state.get("last_error")
        if err:
            self.toast(_(ERRORS.get(err["code"], "Couldn't change the wallpaper")))
        elif state.get("last_success") != before:
            self.toast(_("Wallpaper set"))

    def toast(self, text):
        self.toasts.add_toast(Adw.Toast(title=text, timeout=3))

    def _on_section(self, _lb, row):
        self.section = row.key
        self.nav.pop_to_tag("grid")
        self.refresh()
        self.split.set_show_content(True)

    def import_dialog(self):
        flt = Gtk.FileFilter(name=_("Images"))
        flt.add_mime_type("image/*")
        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(flt)
        dlg = Gtk.FileDialog(title=_("Add photos"), filters=filters, default_filter=flt)

        def chosen(d, res):
            try:
                files = d.open_multiple_finish(res)
            except GLib.Error:
                return
            paths_ = [f.get_path() for f in files if f.get_path()]
            if paths_:
                self._import(paths_)
        dlg.open_multiple(self, None, chosen)

    def _import(self, sources):
        self.app.hold()

        def work():
            out = []
            for src in sources:
                try:
                    out.append((src, self.lib.stage(src)))
                except (ImportError_, OSError):
                    out.append((src, None))
            return out

        def done(fut):
            GLib.idle_add(finish, fut)

        def finish(fut):
            try:
                staged = fut.result()
                added = dup = bad = 0
                for src, st in staged:
                    if st is None:
                        bad += 1
                        continue
                    known = self.lib.get(st[0]) is not None
                    self.lib.import_file(src, staged=st)
                    dup += known
                    added += not known
                self.refresh()
                if added:
                    self.toast(_("Added {n} photos", n=added))
                elif dup:
                    self.toast(_("Already in the library"))
                if bad:
                    self.toast(_("Skipped {n} files that are not images", n=bad))
            except Exception:
                self.toast(_("Couldn't add the photos"))
            finally:
                self.app.release()
            return False

        _worker.submit(work).add_done_callback(done)

    def show_about(self):
        about = Adw.AboutDialog(application_name=_("Aurora Wallpapers"), application_icon=APP_ID,
                                developer_name="JGu", version=VERSION, website=HOMEPAGE,
                                comments=_("Photos for your desktop, with author and license"),
                                license_type=Gtk.License.CUSTOM,
                                license="Freeware License (No Modifications), version 1.0. "
                                        "Photos keep the license of their authors.",
                                copyright="© 2026 JGu")
        about.present(self)

    def _on_close(self, *_):
        if self.refresh in self.svc.listeners:
            self.svc.listeners.remove(self.refresh)
        if not self.is_maximized():
            w, h = self.get_default_size()
            self.settings.set_int("window-width", w)
            self.settings.set_int("window-height", h)
        self.settings.set_boolean("window-maximized", self.is_maximized())
        self.app.window = None
        return False
