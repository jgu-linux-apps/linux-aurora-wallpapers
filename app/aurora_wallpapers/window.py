"""Main window, laid out after the approved mock-up.

Sidebar: LIBRARY (Discover, Daily, Favorites, Downloads, History) and SOURCES (Wikimedia, NASA).
Content: one page per section, a photo preview pushed on top. Status bar at the bottom: automatic
change, previous / change now / next, and the active wallpaper.
"""
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Adw, Gdk, GdkPixbuf, Gio, GLib, Gtk  # noqa: E402

from . import APP_ID, HOMEPAGE, VERSION, background, imageinfo, net, paths, widgets  # noqa: E402
from . import i18n  # noqa: E402
from .i18n import _  # noqa: E402
from .library import ImportError_  # noqa: E402
from .providers import bing, label as provider_label, nasa, wikimedia  # noqa: E402
from .providers.base import suitable  # noqa: E402

LIBRARY = (("discover", "aw-compass-symbolic", "Discover"), ("daily", "x-office-calendar-symbolic", "Daily"),
           ("favorites", "aw-heart-symbolic", "Favorites"), ("downloads", "folder-download-symbolic", "Downloads"),
           ("history", "document-open-recent-symbolic", "History"))
SOURCES = (("src:wikimedia", "Wikimedia"), ("src:nasa", "NASA"), ("src:bing", "Bing"))   # Bing: only when on
ORIENTATIONS = (("landscape", "Landscape"), ("panorama", "Panoramas"), ("any", "Any shape"))
RESOLUTIONS = (((1920, 1080), "Full HD and more"), ((2560, 1440), "QHD and more"), ((3840, 2160), "4K"))
SOURCE_FILTER = (("all", "All sources"), ("wikimedia", "Wikimedia"), ("nasa", "NASA"), ("bing", "Bing"))
WM_TOPICS = (("landscapes", "Landscapes"), ("mountains", "Mountains"), ("lakes", "Lakes"),
             ("waterfalls", "Waterfalls"), ("forests", "Forests"), ("coasts", "Coasts"),
             ("phenomena", "Natural phenomena"), ("astronomy", "Astronomy"))
NASA_TOPICS = (("earth", "Earth"), ("nebula", "Nebulae"), ("galaxy", "Galaxies"), ("aurora", "Auroras"),
               ("mars", "Mars"), ("webb", "James Webb"))
ERRORS = {"library-empty": "No other photo in the library", "file-missing": "The photo file is missing",
          "offline": "No internet connection", "providers-failed": "The photo sources gave no new photo"}
PREVIEW_WIDTH = 1800
FEATURED_COUNT = 6


def local_date(text, with_time=True):
    if not text:
        return ""
    if len(text) == 10:
        text += "T12:00:00Z"
    dt = GLib.DateTime.new_from_iso8601(text, GLib.TimeZone.new_local())
    return dt.to_local().format("%-d %B %Y, %H:%M" if with_time else "%-d %B %Y") if dt else ""


def page_shell(title, subtitle=None):
    """Scrolled, clamped column with the big page title of the mock-up. Returns (scroller, column)."""
    col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16, margin_top=20, margin_bottom=28,
                  margin_start=24, margin_end=24)
    col.append(Gtk.Label(label=title, xalign=0, css_classes=["aw-page-title"]))
    if subtitle:
        col.append(Gtk.Label(label=subtitle, xalign=0, wrap=True, css_classes=["dim-label"]))
    clamp = Adw.Clamp(maximum_size=1240, tightening_threshold=1000, child=col)
    return Gtk.ScrolledWindow(child=clamp, hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True), col


def aurora_line():
    """A 2 px Aurora gradient under a title bar; only the black style gives it a height."""
    return Gtk.Box(css_classes=["aw-aurora-line"], can_target=False)


def dropdown(items, selected=0):
    dd = Gtk.DropDown.new_from_strings([_(label) for _k, label in items])
    dd.set_selected(selected)
    return dd


class Window(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title=_("Aurora Wallpapers"))
        self.app = app
        self.svc = app.service
        self.lib = app.library
        self.settings = app.settings
        self._handlers = []    # on the app's settings, which outlive this window
        self.cache = paths.cache_dir()
        self.section = "discover"
        self.current_id = None
        self.pending = None
        self.discover = {}          # loaded data of the Discover page
        self.preview = None
        self.set_size_request(360, 520)
        self.set_default_size(self.settings.get_int("window-width"), self.settings.get_int("window-height"))
        if self.settings.get_boolean("window-maximized"):
            self.maximize()
        self._win_actions()
        self._build()
        self.svc.listeners.append(self.refresh)
        for key in ("auto-change-enabled", "change-time"):
            self._handlers.append(self.settings.connect(f"changed::{key}", lambda *_: self._refresh_status()))
        self.connect("close-request", self._on_close)
        self.show_section("discover")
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
        self.split = Adw.NavigationSplitView(min_sidebar_width=230, max_sidebar_width=280, sidebar_width_fraction=0.22)
        self.split.set_sidebar(Adw.NavigationPage(child=self._sidebar(), title=_("Aurora Wallpapers"), tag="sidebar"))
        self.nav = Adw.NavigationView()
        self.nav.connect("popped", lambda *_: setattr(self, "preview", None))
        self.split.set_content(Adw.NavigationPage(child=self.nav, title=_("Photos"), tag="content"))
        outer = Adw.ToolbarView(content=self.split)
        # another program may change the wallpaper while this window is open: show it in the status bar
        self._desktop_bg = Gio.Settings.new("org.gnome.desktop.background")
        self._desktop_bg.connect("changed::picture-uri", lambda *_: self.refresh())
        self.banner = Adw.Banner(button_label=_("Turn off…"))
        self.banner.connect("button-clicked", lambda *_: self._disable_conflicts())
        outer.add_top_bar(self.banner)
        outer.add_bottom_bar(self._status_bar())
        self.toasts.set_child(outer)
        self.set_content(self.toasts)
        bp = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 760sp"))
        bp.add_setter(self.split, "collapsed", True)
        bp.add_setter(self.active_lbl, "visible", False)
        self.add_breakpoint(bp)

    def _sidebar(self):
        tv = Adw.ToolbarView()
        hb = Adw.HeaderBar(show_end_title_buttons=False)
        # left-aligned like the list below (a title widget would be centred): icon over the row icons
        title = Gtk.Box(spacing=12, margin_start=6)
        title.append(Gtk.Image(icon_name=APP_ID, pixel_size=20))
        title.append(Gtk.Label(label=_("Aurora Wallpapers"), css_classes=["heading"]))
        hb.pack_start(title)
        hb.set_title_widget(Gtk.Box())
        tv.add_top_bar(hb)
        tv.add_top_bar(aurora_line())
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, margin_top=6)
        self.lists = []
        for n, (heading, rows) in enumerate(((_("LIBRARY"), [(k, i, _(t)) for k, i, t in LIBRARY]),
                                             (_("SOURCES"), [(k, None, t) for k, t in SOURCES]))):
            box.append(Gtk.Label(label=heading, xalign=0, css_classes=["aw-side-heading"]))
            lb = Gtk.ListBox(css_classes=["navigation-sidebar"])
            for key, icon, text in rows:
                row = Gtk.ListBoxRow()
                row.key = key
                inner = Gtk.Box(spacing=12, margin_start=2)
                if icon:
                    inner.append(Gtk.Image(icon_name=icon))
                else:
                    inner.append(Gtk.Box(css_classes=["aw-dot", key[4:]], valign=Gtk.Align.CENTER))
                inner.append(Gtk.Label(label=text, xalign=0, hexpand=True))
                row.set_child(inner)
                lb.append(row)
                if key == "src:bing":
                    self.bing_row = row
                    self._sync_bing_row()
                    self._handlers.append(self.settings.connect("changed::provider-bing-enabled",
                                                                lambda *_: self._sync_bing_row()))
            lb.connect("row-activated", self._on_row)
            self.lists.append(lb)
            box.append(lb)
            if n == 0:
                box.append(Gtk.Separator(margin_top=8, margin_bottom=4, margin_start=12, margin_end=12))
        self.lists[0].select_row(self.lists[0].get_row_at_index(0))
        tv.set_content(Gtk.ScrolledWindow(child=box, hscrollbar_policy=Gtk.PolicyType.NEVER))
        return tv

    def _sync_bing_row(self):
        self.bing_row.set_visible(self.app.settings.get_boolean("provider-bing-enabled"))

    def _header(self, title=""):
        hb = Adw.HeaderBar()
        hb.set_title_widget(Adw.WindowTitle(title=title))
        hb.pack_start(Gtk.Button(icon_name="list-add-symbolic", tooltip_text=_("Add your own photos"),
                                 action_name="win.import"))
        menu = Gio.Menu()
        menu.append(_("Preferences"), "app.preferences")
        menu.append(_("About Aurora Wallpapers"), "app.about")
        end = Gio.Menu()      # a separate section: drawn below a separator
        end.append(_("Quit"), "app.quit")
        menu.append_section(None, end)
        hb.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu, primary=True,
                                   tooltip_text=_("Main menu")))
        return hb

    def _status_bar(self):
        bar = Gtk.Box(spacing=6, css_classes=["aw-statusbar"])
        self.auto_lbl = Gtk.Label(ellipsize=3, xalign=0)
        self.auto_btn = Gtk.Button(css_classes=["flat", "aw-status-text"], action_name="app.preferences",
                                   tooltip_text=_("Preferences"), child=self.auto_lbl)
        bar.append(self.auto_btn)
        bar.append(Gtk.Box(hexpand=True))
        self.busy = Adw.Spinner(visible=False)
        bar.append(self.busy)
        self.prev_btn = Gtk.Button(icon_name="go-previous-symbolic", tooltip_text=_("Previous wallpaper"),
                                   action_name="win.previous", css_classes=["flat", "circular"])
        self.shuffle_btn = Gtk.Button(icon_name="media-playlist-shuffle-symbolic", tooltip_text=_("Change now"),
                                      action_name="win.change-now", css_classes=["flat", "circular"])
        nxt = Gtk.Button(icon_name="go-next-symbolic", tooltip_text=_("Next wallpaper"),
                         action_name="win.next", css_classes=["flat", "circular"])
        for b in (self.prev_btn, self.shuffle_btn, nxt):
            bar.append(b)
        self.active_btn = Gtk.Button(css_classes=["aw-pill"], tooltip_text=_("On your desktop"))
        inner = Gtk.Box(spacing=8)
        self.active_pic = widgets.SizedPicture(34, 22, min_w=34, css_classes=["aw-mini"], valign=Gtk.Align.CENTER)
        inner.append(self.active_pic)
        self.active_lbl = Gtk.Label(label=_("Active wallpaper"), ellipsize=3, max_width_chars=28)
        inner.append(self.active_lbl)
        self.active_btn.set_child(inner)
        self.active_btn.connect("clicked", lambda *_: self._open_current())
        bar.append(self.active_btn)
        return bar

    # ---- sections ---------------------------------------------------------------------------
    def _on_row(self, lb, row):
        for other in self.lists:
            if other is not lb:
                other.unselect_all()
        self.show_section(row.key)
        self.split.set_show_content(True)

    def select_section(self, key):
        """Show a section and mark its row in the sidebar (falls back to Discover)."""
        for lb in self.lists:
            lb.unselect_all()
        for lb in self.lists:
            i = 0
            while (row := lb.get_row_at_index(i)) is not None:
                if getattr(row, "key", None) == key and row.get_visible():
                    lb.select_row(row)
                    self.show_section(key)
                    return
                i += 1
        self.lists[0].select_row(self.lists[0].get_row_at_index(0))
        self.show_section("discover")

    def show_section(self, key):
        self.section = key
        builders = {"discover": self._discover_page, "daily": self._daily_page}
        if key.startswith("src:"):
            page = self._source_page(key[4:])
        elif key in builders:
            page = builders[key]()
        else:
            page = self._library_page(key)
        self.nav.replace([page])

    def _page(self, content, title, tag):
        tv = Adw.ToolbarView()
        tv.add_top_bar(self._header(""))
        tv.add_top_bar(aurora_line())
        tv.set_content(content)
        return Adw.NavigationPage(child=tv, title=title, tag=tag)

    def _filters(self):
        o = ORIENTATIONS[self.f_orient.get_selected()][0]
        w, h = RESOLUTIONS[self.f_res.get_selected()][0]
        s = SOURCE_FILTER[self.f_source.get_selected()][0]
        return o, w, h, s

    def _keep(self, items, orientation=None, res=None, source="all"):
        if orientation is None:
            orientation, res = "landscape", (self.settings.get_uint("min-width"), self.settings.get_uint("min-height"))
        seen, out = set(), []
        for c in items:
            if c.key in seen or (source != "all" and c.provider != source):
                continue
            if suitable(c, res[0], res[1], orientation, self.app.screen_shape()):
                seen.add(c.key)
                out.append(c)
        return out

    def _cards(self, items, height=190, captions=None):
        return [widgets.card(c, self.cache, self.open_preview, height, self.current_id,
                             caption=(captions or {}).get(c.key)) for c in items]

    def _loading(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=60, halign=Gtk.Align.CENTER)
        box.append(Adw.Spinner(width_request=32, height_request=32))
        box.append(Gtk.Label(label=_("Loading photos…"), css_classes=["dim-label"]))
        return box

    def _error_page(self, retry):
        sp = Adw.StatusPage(icon_name="network-offline-symbolic", title=_("Couldn't load the photos"),
                            description=_("Check your internet connection and try again."))
        btn = Gtk.Button(label=_("Try again"), halign=Gtk.Align.CENTER, css_classes=["pill"])
        btn.connect("clicked", lambda *_: retry())
        sp.set_child(btn)
        return sp

    # Discover -----------------------------------------------------------------------------
    def _discover_page(self):
        scroller, col = page_shell(_("Discover"), _("Find a photo for your desktop."))
        search_row = Adw.WrapBox(child_spacing=8, line_spacing=8)
        self.search = Gtk.SearchEntry(placeholder_text=_("Search photos, e.g. aurora, mountains, nebula"),
                                      hexpand=True, width_request=280, search_delay=600)
        self.f_orient = dropdown(ORIENTATIONS)
        self.f_res = dropdown(RESOLUTIONS)
        self.f_source = dropdown(SOURCE_FILTER)
        search_row.append(self.search)
        for dd in (self.f_orient, self.f_res, self.f_source):
            search_row.append(dd)
            dd.connect("notify::selected", lambda *_: self._discover_render())
        self.search.connect("search-changed", lambda *_: self._discover_search())
        col.append(search_row)

        self.d_stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, vhomogeneous=False)
        home = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        home.append(self._hero())
        head = Gtk.Box()
        head.append(Gtk.Label(label=_("Featured photos"), xalign=0, hexpand=True, css_classes=["title-3"]))
        all_btn = Gtk.Button(label=_("See all →"), css_classes=["flat", "aw-link"])
        all_btn.connect("clicked", lambda *_: self._open_all())
        head.append(all_btn)
        home.append(head)
        self.d_featured = widgets.flow(1, 3)
        home.append(self.d_featured)
        self.d_results = widgets.flow(1, 3)
        results = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.d_count = Gtk.Label(xalign=0, css_classes=["dim-label"])
        results.append(self.d_count)
        results.append(self.d_results)
        self.d_stack.add_named(home, "home")
        self.d_stack.add_named(results, "results")
        self.d_stack.add_named(self._loading(), "loading")
        self.d_stack.add_named(self._error_page(self._discover_load), "error")
        col.append(self.d_stack)
        page = self._page(scroller, _("Discover"), "discover")
        if self.discover.get("featured") is not None:
            self._discover_render()
        else:
            self._discover_load()
        return page

    def _hero(self):
        overlay = Gtk.Overlay(css_classes=["aw-hero-box"])
        self.hero_pic = widgets.SizedPicture(600, 340, css_classes=["aw-hero"])
        overlay.set_child(self.hero_pic)
        overlay.add_overlay(Gtk.Box(css_classes=["aw-scrim"], valign=Gtk.Align.END, height_request=150,
                                    can_target=False))
        info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, halign=Gtk.Align.START,
                       valign=Gtk.Align.END, margin_start=20, margin_bottom=18, margin_end=20, can_target=False)
        self.hero_chip = Gtk.Label(label=_("Picture of the day"), xalign=0, halign=Gtk.Align.START,
                                   css_classes=["aw-chip"])
        self.hero_title = Gtk.Label(xalign=0, ellipsize=3, css_classes=["aw-hero-title"])
        self.hero_sub = Gtk.Label(xalign=0, ellipsize=3, css_classes=["aw-hero-sub"])
        for w in (self.hero_chip, self.hero_title, self.hero_sub):
            info.append(w)
        overlay.add_overlay(info)
        self.hero_set = Gtk.Button(label=_("Set as wallpaper"), halign=Gtk.Align.END, valign=Gtk.Align.START,
                                   margin_end=16, margin_top=16, css_classes=["suggested-action", "pill"],
                                   visible=False)
        self.hero_set.connect("clicked",
                              lambda *_: self.discover.get("hero") and self.set_candidate(self.discover["hero"]))
        overlay.add_overlay(self.hero_set)
        click = Gtk.GestureClick()
        click.connect("released", lambda *_: self.discover.get("hero") and self.open_preview(self.discover["hero"]))
        self.hero_pic.add_controller(click)
        self.hero_pic.set_cursor(Gdk.Cursor.new_from_name("pointer"))
        return overlay

    def _discover_load(self):
        self.d_stack.set_visible_child_name("loading")

        bing_on = self.app.settings.get_boolean("provider-bing-enabled")

        def work():
            hero = None
            try:
                hero = wikimedia.potd()
            except net.NetError:
                pass
            featured = wikimedia.featured_mix(per_topic=5)
            try:
                featured += nasa.topic("earth", 20)[:8] + nasa.topic("nebula", 20)[:6]
            except net.NetError:
                pass
            if bing_on:
                try:
                    featured += bing.archive(6, i18n.lang())
                except net.NetError:
                    pass
            return hero, featured

        def done(result):
            self.discover["hero"], self.discover["featured"] = result
            self._discover_render()

        def failed(_e):
            if self.section == "discover":
                self.d_stack.set_visible_child_name("error")
        net.run(work, on_done=done, on_error=failed)

    def _discover_render(self):
        if self.section != "discover" or self.discover.get("featured") is None:
            return
        if self.search.get_text().strip():
            self._discover_search()
            return
        o, w, h, s = self._filters()
        featured = self._keep(self.discover["featured"], o, (w, h), s)
        hero = self.discover.get("potd", self.discover.get("hero"))
        self.discover.setdefault("potd", hero)
        if hero is None or not suitable(hero, w, h, "landscape", self.app.screen_shape()) \
                or (s != "all" and hero.provider != s):
            hero = featured[0] if featured else None
            self.hero_chip.set_label(_("Featured photo"))
        else:
            self.hero_chip.set_label(_("Picture of the day") + " · " + provider_label(hero.provider))
        self.discover["hero"] = hero
        self.discover["filtered"] = featured
        self.hero_set.set_visible(hero is not None)
        if hero is not None:
            self.hero_title.set_label(hero.title)
            self.hero_sub.set_label(widgets.subtitle(hero))
            widgets.remote_texture(hero.large_url or hero.thumb_url,
                                   lambda tex, k=hero.key: self.discover.get("hero") is not None
                                   and self.discover["hero"].key == k and self.hero_pic.set_paintable(tex))
        widgets.fill_flow(self.d_featured, self._cards([c for c in featured if c is not hero][:FEATURED_COUNT], 200))
        self.d_stack.set_visible_child_name("home")

    def _discover_search(self):
        query = self.search.get_text().strip()
        if not query:
            self._discover_render()
            return
        self.d_stack.set_visible_child_name("loading")
        o, w, h, s = self._filters()

        def work():
            out = []
            if s in ("all", "wikimedia"):
                out += wikimedia.search(query, 40)
            if s in ("all", "nasa"):
                try:
                    out += nasa.search(query, 40)
                except net.NetError:
                    if s == "nasa":
                        raise
            return out

        def done(items):
            if self.section != "discover" or self.search.get_text().strip() != query:
                return
            kept = self._keep(items, o, (w, h), s)
            self.d_count.set_label(_("{n} photos", n=len(kept)) if kept
                                   else _("Nothing found. Try other words or filters."))
            widgets.fill_flow(self.d_results, self._cards(kept))
            self.d_stack.set_visible_child_name("results")

        net.run(work, on_done=done, on_error=lambda _e: self.d_stack.set_visible_child_name("error"))

    def _open_all(self):
        note = (_("Selected photos from Wikimedia Commons, NASA and Bing.")
                if self.settings.get_boolean("provider-bing-enabled")
                else _("Selected photos from Wikimedia Commons and NASA."))
        scroller, col = page_shell(_("Featured photos"), note)
        fl = widgets.flow(1, 4)
        widgets.fill_flow(fl, self._cards(self.discover.get("filtered") or []))
        col.append(fl)
        self.nav.push(self._page(scroller, _("Featured photos"), "all"))

    # Daily --------------------------------------------------------------------------------
    def _daily_page(self):
        scroller, col = page_shell(_("Daily"), _("Wikimedia Commons picture of the day, from the last two weeks."))
        stack = Gtk.Stack(vhomogeneous=False)
        fl = widgets.flow(1, 3)
        stack.add_named(fl, "grid")
        stack.add_named(self._loading(), "loading")
        stack.add_named(self._error_page(lambda: self.show_section("daily")), "error")
        stack.set_visible_child_name("loading")
        col.append(stack)

        def done(items):
            self.discover["daily"] = items
            if self.section != "daily":
                return
            caps = {c.key: local_date(c.date, with_time=False) for c in items}
            widgets.fill_flow(fl, self._cards(items, captions=caps))
            stack.set_visible_child_name("grid")

        if self.discover.get("daily") is not None:
            done(self.discover["daily"])
        else:
            net.run(wikimedia.daily, 14, on_done=done, on_error=lambda _e: stack.set_visible_child_name("error"))
        return self._page(scroller, _("Daily"), "daily")

    # Sources -------------------------------------------------------------------------------
    def _source_page(self, name):
        if name == "bing":
            return self._bing_page()
        mod = wikimedia if name == "wikimedia" else nasa
        topics = (("all", "All"),) + (WM_TOPICS if name == "wikimedia" else NASA_TOPICS)
        note = (_("Featured pictures chosen by the Commons community. Each photo keeps its own license.")
                if name == "wikimedia" else
                _("Photos from the NASA Image and Video Library. NASA is credited; no endorsement is implied."))
        scroller, col = page_shell(mod.LABEL, note)
        chips = Adw.WrapBox(child_spacing=6, line_spacing=6)
        search = Gtk.SearchEntry(placeholder_text=_("Search in {source}", source=mod.LABEL), search_delay=600,
                                 width_request=260, halign=Gtk.Align.START)
        stack = Gtk.Stack(vhomogeneous=False)
        fl = widgets.flow(1, 3)
        current = [topics[0][0]]
        stack.add_named(fl, "grid")
        stack.add_named(self._loading(), "loading")
        stack.add_named(self._error_page(lambda: load(current[0])), "error")
        group = None

        def load(topic=None, query=None):
            stack.set_visible_child_name("loading")
            if query:
                func, arg = mod.search, query
            else:
                current[0] = topic
                if topic == "all":
                    func, arg = mod.all_topics, None
                else:
                    func, arg = (mod.featured if name == "wikimedia" else mod.topic), topic

            def done(items):
                if self.section != f"src:{name}":
                    return
                widgets.fill_flow(fl, self._cards(self._keep(items)))
                stack.set_visible_child_name("grid")
            args = (48,) if arg is None else (arg, 40)
            net.run(func, *args, on_done=done, on_error=lambda _e: stack.set_visible_child_name("error"))

        for key, label in topics:
            b = Gtk.ToggleButton(label=_(label), css_classes=["pill", "aw-topic"], group=group, active=group is None)
            group = group or b
            b.connect("toggled", lambda btn, k=key: btn.get_active() and load(k))
            chips.append(b)
        search.connect("search-changed", lambda e: load(query=e.get_text().strip()) if e.get_text().strip()
                       else load(current[0]))
        col.append(chips)
        col.append(search)
        col.append(stack)
        load(current[0])
        return self._page(scroller, mod.LABEL, name)

    def _bing_page(self):
        scroller, col = page_shell("Bing", _("Bing photo of the day, from the last two weeks. The photos belong to "
                                             "their authors and may only be used as your own wallpaper."))
        stack = Gtk.Stack(vhomogeneous=False)
        fl = widgets.flow(1, 3)
        stack.add_named(fl, "grid")
        stack.add_named(self._loading(), "loading")
        stack.add_named(self._error_page(lambda: self.show_section("src:bing")), "error")
        stack.set_visible_child_name("loading")
        col.append(stack)

        def done(items):
            if self.section != "src:bing":
                return
            caps = {c.key: local_date(c.date, with_time=False) for c in items}
            widgets.fill_flow(fl, self._cards(self._keep(items), captions=caps))
            stack.set_visible_child_name("grid")
        net.run(bing.archive, 15, i18n.lang(), on_done=done, on_error=lambda _e: stack.set_visible_child_name("error"))
        return self._page(scroller, "Bing", "bing")

    # Library sections ----------------------------------------------------------------------
    def _library_page(self, key):
        titles = {"favorites": ("Favorites", "Photos you marked with the heart."),
                  "downloads": ("Downloads", "Photos saved in your library, downloaded or added from your computer."),
                  "history": ("History", "Wallpapers you set, newest first.")}
        t, sub = titles[key]
        scroller, col = page_shell(_(t), _(sub))
        self.lib_flow = widgets.flow(1, 4)
        self.lib_empty = Adw.StatusPage(icon_name="image-x-generic-symbolic", vexpand=True)
        col.append(self.lib_flow)
        col.append(self.lib_empty)
        self._fill_library()
        return self._page(scroller, _(t), key)

    def _library_items(self):
        if self.section == "history":
            seen, out, caps = set(), [], {}
            for _seq, wid, _by, at in reversed(self.lib.history()):
                wp = self.lib.get(wid)
                if wp is not None and wid not in seen:
                    seen.add(wid)
                    c = widgets.from_wallpaper(wp)
                    caps[c.key] = _("Set {date}", date=local_date(at))
                    out.append(c)
            return out, caps
        wps = self.lib.all(favorites_only=self.section == "favorites")
        return [widgets.from_wallpaper(w) for w in wps], {}

    def _fill_library(self):
        items, caps = self._library_items()
        widgets.fill_flow(self.lib_flow, self._cards(items, 170, caps))
        empty = {"favorites": ("No favorites yet", "Mark a photo with the heart to keep it here."),
                 "downloads": ("No photos yet", "Set or download a photo from Discover, or add your own with +."),
                 "history": ("No history yet", "Wallpapers you set will be listed here.")}[self.section]
        self.lib_empty.set_title(_(empty[0]))
        self.lib_empty.set_description(_(empty[1]))
        self.lib_empty.set_visible(not items)
        self.lib_flow.set_visible(bool(items))

    # ---- refresh ----------------------------------------------------------------------------
    def refresh(self):
        state = self.svc.build_state()
        stored = self.svc.store.load()
        self.current_id = state["current"]["id"] if state["current"] else None
        busy = stored.get("busy", False)
        self.busy.set_visible(busy)
        self.shuffle_btn.set_sensitive(not busy)
        self.prev_btn.set_sensitive(state["can_previous"])
        self._refresh_active(state)
        self._refresh_status()
        if self.section in ("favorites", "downloads", "history"):
            self._fill_library()
        if self.preview is not None:
            self._refresh_preview()
        if self.pending is not None and not busy:
            before, self.pending = self.pending, None
            err = stored.get("last_error")
            if err and stored.get("last_success") == before:
                self.toast(_(ERRORS.get(err["code"], "Couldn't change the wallpaper")))
            elif stored.get("last_success") != before:
                self.toast(_("Wallpaper set"))
        self._check_conflicts()

    def _refresh_active(self, state):
        cur = state["current"]
        if not cur:
            self.active_lbl.set_label(_("Active wallpaper"))
            self.active_pic.set_paintable(None)
            return
        outside = background.changed_outside(cur.get("file"), self._desktop_bg.get_string("picture-uri"))
        self.active_lbl.set_label(_("The wallpaper was changed outside Aurora Wallpapers") if outside else cur["title"])
        wp = self.lib.get(cur["id"])
        if wp is not None:
            wid = wp.id
            widgets.thumbs.request(self.cache, wp,
                                   lambda tex: self.current_id == wid and self.active_pic.set_paintable(tex))

    def _refresh_status(self):
        if self.settings.get_boolean("auto-change-enabled"):
            self.auto_lbl.set_label(_("Automatic change: {time}", time=self.settings.get_string("change-time")))
        else:
            self.auto_lbl.set_label(_("Automatic change: off"))

    def _disable_conflicts(self):
        found = getattr(self, "conflicts", [])
        if not found:
            return
        names = ", ".join(n for _u, n in found)
        dlg = Adw.AlertDialog(heading=_("Turn off {names}?", names=names),
                              body=_("It stops changing the wallpaper, so it no longer overwrites the photos set "
                                     "here. You can turn it on again in Extensions."))
        dlg.add_response("cancel", _("Cancel"))
        dlg.add_response("extensions", _("Open Extensions"))
        dlg.add_response("off", _("Turn off"))
        dlg.set_response_appearance("off", Adw.ResponseAppearance.DESTRUCTIVE)
        dlg.set_default_response("cancel")
        dlg.set_close_response("cancel")

        def on_response(_d, response):
            if response == "extensions":
                self._open_extensions()
            elif response == "off":
                failed = [n for uuid, n in found if not background.disable_extension(uuid)]
                if failed:
                    self.toast(_("Could not turn off {names}", names=", ".join(failed)))
                GLib.timeout_add(800, lambda: self._check_conflicts() and False)
        dlg.connect("response", on_response)
        dlg.present(self)

    def _check_conflicts(self):
        found = self.conflicts = background.conflicting_extensions()
        self.banner.set_title(_("{names} also changes the wallpaper. The two will overwrite each other.",
                                names=", ".join(n for _u, n in found)) if found else "")
        self.banner.set_revealed(bool(found))

    def _open_extensions(self):
        app = Gio.DesktopAppInfo.new("org.gnome.Extensions.desktop")
        if app is not None:
            app.launch([], None)

    # ---- preview ----------------------------------------------------------------------------
    def _open_current(self):
        wp = self.lib.get(self.current_id) if self.current_id else None
        if wp is not None:
            self.open_preview(widgets.from_wallpaper(wp))

    def _wp_of(self, c):
        wp = c.extra.get("wp")
        if wp is not None:
            return self.lib.get(wp.id)
        return self.lib.find(c.provider, c.ref)

    def open_preview(self, c):
        tv = Adw.ToolbarView()
        hb = Adw.HeaderBar()
        hb.set_title_widget(Adw.WindowTitle(title=c.title, subtitle=provider_label(c.provider)
                                            if c.provider != "local" else _("Your own photo")))
        rm = Gtk.Button(icon_name="user-trash-symbolic", tooltip_text=_("Remove from library"))
        rm.connect("clicked", lambda *_: self._confirm_remove(c))
        hb.pack_end(rm)
        tv.add_top_bar(hb)
        tv.add_top_bar(aurora_line())

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, margin_top=18, margin_bottom=24,
                       margin_start=24, margin_end=24)
        ratio = max(1.0, min(3.0, c.width / c.height)) if c.height else 16 / 9
        pic = widgets.SizedPicture(800, 300, ratio=ratio, max_h=470, css_classes=["aw-preview"])
        body.append(pic)
        widgets.load_image(c, self.cache, lambda tex: pic.get_paintable() is None and pic.set_paintable(tex))
        self._load_full(c, pic)

        buttons = Adw.WrapBox(child_spacing=10, line_spacing=10, halign=Gtk.Align.CENTER)
        set_btn = Gtk.Button(css_classes=["suggested-action", "pill", "aw-set"])
        set_btn.connect("clicked", lambda *_: self.set_candidate(c))
        dl_btn = Gtk.Button(label=_("Download"), css_classes=["pill"])
        dl_btn.connect("clicked", lambda *_: self._download(c))
        open_btn = Gtk.Button(label=_("Show file"), css_classes=["pill"])
        open_btn.connect("clicked", lambda *_: self._show_file(c))
        fav = Gtk.ToggleButton(css_classes=["pill"])
        fav_box = Gtk.Box(spacing=8)
        fav_icon = Gtk.Image(icon_name="aw-heart-symbolic")
        fav_lbl = Gtk.Label(label=_("Favorite"))
        fav_box.append(fav_icon)
        fav_box.append(fav_lbl)
        fav.set_child(fav_box)
        fav.connect("toggled", lambda b: self._toggle_favorite(c, b.get_active()))
        for b in (set_btn, dl_btn, open_btn, fav):
            buttons.append(b)
        body.append(buttons)

        group = Adw.PreferencesGroup()
        local = c.provider == "local"
        group.add(self._info_row(_("Author"), c.author or (_("Your own photo") if local else _("Unknown"))))
        if c.credit and c.credit != c.author:
            group.add(self._info_row(_("Credit"), c.credit))
        group.add(self._info_row(_("License"), c.license or (_("Your own file") if local else _("Unknown")),
                                 c.license_url))
        if c.source_url:
            group.add(self._info_row(_("Source"), provider_label(c.provider), c.source_url))
        res_row = self._info_row(_("Resolution"), "")
        group.add(res_row)
        if c.date:
            group.add(self._info_row(_("Date"), local_date(c.date, with_time=False)))
        if c.extra.get("description"):
            group.add(self._info_row(_("Description"), c.extra["description"]))
        body.append(group)
        if c.provider == "nasa":
            body.append(Gtk.Label(label=_("NASA does not endorse this app. The NASA logo is not used."),
                                  wrap=True, xalign=0, css_classes=["caption", "dim-label"]))
        if c.provider == "bing":
            body.append(Gtk.Label(label=_("Bing photos may only be used as your own wallpaper. Not affiliated "
                                          "with Microsoft."), wrap=True, xalign=0, css_classes=["caption", "dim-label"]))

        clamp = Adw.Clamp(maximum_size=1100, tightening_threshold=900, child=body)
        tv.set_content(Gtk.ScrolledWindow(child=clamp, hscrollbar_policy=Gtk.PolicyType.NEVER))
        page = Adw.NavigationPage(child=tv, title=c.title, tag="preview")
        self.preview = dict(c=c, set_btn=set_btn, dl_btn=dl_btn, open_btn=open_btn, fav=fav, fav_icon=fav_icon,
                            fav_lbl=fav_lbl, rm=rm, res=res_row)
        self._refresh_preview()
        self.nav.push(page)
        self.split.set_show_content(True)
        if not c.size_exact:
            net.run(nasa.refine, c, on_done=lambda _c: self.preview is not None and self.preview["c"] is c
                    and self._refresh_preview(), on_error=lambda _e: None)

    def _info_row(self, title, value, url=None):
        row = Adw.ActionRow(title=title, subtitle=value, subtitle_selectable=True, css_classes=["property"])
        if url:
            btn = Gtk.Button(icon_name="adw-external-link-symbolic", valign=Gtk.Align.CENTER,
                             css_classes=["flat"], tooltip_text=url)
            btn.connect("clicked", lambda *_: Gtk.UriLauncher.new(url).launch(self, None, None, None))
            row.add_suffix(btn)
        return row

    def _load_full(self, c, pic):
        wp = c.extra.get("wp")
        if wp is None:
            widgets.remote_texture(c.large_url or c.thumb_url, pic.set_paintable)
            return

        def work():
            pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(wp.file, PREVIEW_WIDTH, PREVIEW_WIDTH, True)
            return pb.apply_embedded_orientation() or pb
        net.run(work, on_done=lambda pb: pic.set_paintable(Gdk.Texture.new_for_pixbuf(pb)), on_error=lambda _e: None)

    def _refresh_preview(self):
        p = self.preview
        c = p["c"]
        wp = self._wp_of(c)
        in_lib = wp is not None
        is_current = in_lib and wp.id == self.current_id
        p["set_btn"].set_label(_("Set as wallpaper again") if is_current else _("Set as wallpaper"))
        p["dl_btn"].set_visible(not in_lib)
        p["open_btn"].set_visible(in_lib)
        p["rm"].set_visible(in_lib and not is_current)
        favorite = bool(wp and wp.favorite)
        if p["fav"].get_active() != favorite:
            p["fav"].set_active(favorite)
        p["fav_icon"].set_from_icon_name("aw-heart-filled-symbolic" if favorite else "aw-heart-symbolic")
        p["fav_lbl"].set_label(_("In favorites") if favorite else _("Favorite"))
        w, h = (wp.width, wp.height) if in_lib else (c.width, c.height)
        text = f"{w} × {h}" + ("" if (in_lib or c.size_exact) else " " + _("or more"))
        mw, mh = self.settings.get_uint("min-width"), self.settings.get_uint("min-height")
        sharp = imageinfo.is_sharp_enough(w, h, mw, mh)
        p["res"].set_subtitle(text if sharp else f"{text} · " + _("Lower than {w}×{h} – may look soft on your screen",
                                                                   w=mw, h=mh))

    # ---- actions on photos ------------------------------------------------------------------
    def set_candidate(self, c):
        wp = self._wp_of(c)
        if wp is not None:
            self._do("set", wp.id)
            return
        self.toast(_("Downloading the photo…"))
        self.busy.set_visible(True)

        def done(wp):
            self.busy.set_visible(False)
            self._do("set", wp.id)
        self.app.fetch_candidate(c, done, self._download_failed)

    def _download(self, c):
        self.busy.set_visible(True)

        def done(_wp):
            self.busy.set_visible(False)
            self.toast(_("Saved in your library"))
            self.refresh()
        self.app.fetch_candidate(c, done, self._download_failed)

    def _download_failed(self, _exc):
        self.busy.set_visible(False)
        self.toast(_("Couldn't download the photo"))
        if self.preview is not None:
            self._refresh_preview()

    def _show_file(self, c):
        wp = self._wp_of(c)
        if wp is not None:
            Gtk.FileLauncher.new(Gio.File.new_for_path(wp.file)).open_containing_folder(self, None, None, None)

    def _toggle_favorite(self, c, value):
        wp = self._wp_of(c)
        if wp is not None:
            if wp.favorite != value:
                self.svc.set_favorite(wp.id, value)
            return
        if value:
            self.busy.set_visible(True)

            def done(w):
                self.busy.set_visible(False)
                self.svc.set_favorite(w.id, True)
            self.app.fetch_candidate(c, done, self._download_failed)

    def _confirm_remove(self, c):
        wp = self._wp_of(c)
        if wp is None:
            return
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
                widgets.thumbs.forget(self.cache, wp.id)
                self.nav.pop()
        dlg.connect("response", on_response)
        dlg.present(self)

    def _do(self, action, wid=None):
        self.pending = self.svc.store.load().get("last_success") or ""
        self.app.activate_action(action, GLib.Variant("s", wid) if wid is not None else None)
        self.refresh()

    def toast(self, text):
        self.toasts.add_toast(Adw.Toast(title=text, timeout=3))

    # ---- import ------------------------------------------------------------------------------
    def import_dialog(self):
        flt = Gtk.FileFilter(name=_("Images"))
        flt.add_mime_type("image/*")
        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(flt)
        dlg = Gtk.FileDialog(title=_("Add your own photos"), filters=filters, default_filter=flt)

        def chosen(d, res):
            try:
                files = d.open_multiple_finish(res)
            except GLib.Error:
                return
            sources = [f.get_path() for f in files if f.get_path()]
            if sources:
                self._import(sources)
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

        def finish(staged):
            try:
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
            finally:
                self.app.release()

        def failed(_e):
            self.toast(_("Couldn't add the photos"))
            self.app.release()
        net.run(work, on_done=finish, on_error=failed)

    # ---- dialogs ----------------------------------------------------------------------------
    def show_about(self):
        about = Adw.AboutDialog(application_name=_("Aurora Wallpapers"), application_icon=APP_ID,
                                developer_name="JGu", version=VERSION, website=HOMEPAGE,
                                comments=_("Photos for your desktop, with author and license"),
                                license_type=Gtk.License.CUSTOM,
                                license="Freeware License (No Modifications), version 1.0. "
                                        "Photos keep the license of their authors.",
                                copyright="© 2026 JGu")
        about.add_credit_section(_("Photo sources"), ["Wikimedia Commons https://commons.wikimedia.org",
                                                      "NASA Image and Video Library https://images.nasa.gov",
                                                      "Bing (optional) https://www.bing.com"])
        about.present(self)

    def show_preferences(self, focus=None):
        from .prefs import Preferences
        Preferences(self.settings, self.app, focus=focus).present(self)

    def _on_close(self, *_):
        if self.refresh in self.svc.listeners:
            self.svc.listeners.remove(self.refresh)
        if not self.is_maximized():
            w, h = self.get_default_size()
            self.settings.set_int("window-width", w)
            self.settings.set_int("window-height", h)
        self.settings.set_boolean("window-maximized", self.is_maximized())
        # the app's settings outlive this window (a language change rebuilds it)
        for h in self._handlers:
            self.settings.disconnect(h)
        self._handlers.clear()
        if self.app.window is self:
            self.app.window = None
        return False
