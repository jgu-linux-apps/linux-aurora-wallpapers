"""The GApplication: one instance on the session bus, actions exported over D-Bus (shared/protocol.md).

Started from the app grid it opens the window. Started by D-Bus activation (--gapplication-service)
it opens no window, runs the requested action and exits after a short idle time. Actions that use
the network hold the application until they are done, so a D-Bus-started service never exits
in the middle of a download.
"""
import os
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

from . import APP_ID, VERSION, cache, fetcher, i18n, iconsync, imageinfo, net, paths, thumbs, timer  # noqa: E402
from .background import GnomeBackground  # noqa: E402
from .library import Library  # noqa: E402
from .providers import active_order  # noqa: E402
from .service import Service  # noqa: E402
from .state import StateStore  # noqa: E402

INACTIVITY_MS = 5000
ACTION_ICONS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons")   # flat folder, any theme


class App(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        self.set_inactivity_timeout(INACTIVITY_MS)
        self.settings = None
        self.library = None
        self.service = None
        self.window = None
        self._changing = False

    # ---- life cycle -------------------------------------------------------------------------
    def do_startup(self):
        Adw.Application.do_startup(self)
        GLib.set_application_name("Aurora Wallpapers")
        self.settings = Gio.Settings.new(APP_ID)
        i18n.set_language(self.settings.get_string("language"))
        self.settings.connect("changed::language", lambda *_: GLib.idle_add(self._language_changed))
        data = paths.data_dir()
        self.library = Library(data)
        self.service = Service(self.library, StateStore(paths.state_file(data)), GnomeBackground(), self.settings)
        from . import thumbs
        self.service.thumbnailer = lambda cur: thumbs.for_state(paths.cache_dir(), cur)
        self._add_actions()
        self._apply_scheme()
        self.settings.connect("changed::style", lambda *_: self._apply_scheme())
        self.settings.connect("changed::auto-change-enabled", lambda *_: self.sync_timer())
        # the dock icon follows the *system* style, not the app's own dark/light choice
        self._iface = Gio.Settings.new("org.gnome.desktop.interface")
        self._iface.connect("changed::color-scheme", lambda *_: self._sync_icon())
        self._sync_icon()
        self.trim()
        net.run(cache.prune)                         # small, in the background, at most once a start
        display = Gdk.Display.get_default()
        if display is not None:
            Gtk.IconTheme.get_for_display(display).add_search_path(ACTION_ICONS)

    def _language_changed(self):
        """Rebuild the window in the new language and reopen Preferences, where the choice was made."""
        i18n.set_language(self.settings.get_string("language"))
        old = self.window
        if old is None:
            return False
        self.hold()
        section = getattr(old, "section", "discover")
        self.window = None
        self.do_activate()
        old.close()
        old.destroy()
        self.window.select_section(section)
        self.window.show_preferences(focus="language")
        self.release()
        return False

    def do_activate(self):
        # Quit in the panel menu hid the menu; opening the app brings it back
        if not self.settings.get_boolean("panel-menu-visible"):
            self.settings.set_boolean("panel-menu-visible", True)
        if self.window is None:
            from .theme import Theme
            from .window import Window
            if getattr(self, "theme", None) is None:
                self.theme = Theme(self.settings)
            self.window = Window(self)
            self.sync_timer()
        self.window.present()

    def do_shutdown(self):
        # quit in the middle of a download: the menu in the panel must not keep showing "changing…"
        if self.service is not None and self.service.store.load().get("busy"):
            self.service.set_busy(False)
        if self.library is not None:
            self.library.close()
        Adw.Application.do_shutdown(self)

    def _apply_scheme(self):
        from .theme import SCHEMES
        Adw.StyleManager.get_default().set_color_scheme(SCHEMES.get(self.settings.get_string("style"),
                                                                     Adw.ColorScheme.FORCE_DARK))

    # ---- actions ----------------------------------------------------------------------------
    def _add_actions(self):
        def add(name, func, ptype=None):
            act = Gio.SimpleAction.new(name, GLib.VariantType.new(ptype) if ptype else None)
            act.connect("activate", lambda _a, p: func(p))
            self.add_action(act)
        add("set", lambda p: self._run(self.service.set, p.get_string()), "s")
        add("previous", lambda _p: self._run(self.service.previous))
        add("next", lambda _p: self._next())
        add("change-now", lambda _p: self.change_now_async("change-now"))
        add("scheduled-check", lambda _p: self._scheduled_check())
        add("auto-change", lambda p: self._set_auto_change(p.get_boolean()), "b")
        add("quit", lambda _p: self.quit())
        add("about", lambda _p: self.window and self.window.show_about())
        add("preferences", lambda _p: self.window and self.window.show_preferences())
        self.set_accels_for_action("win.import", ["<Control>o"])
        self.set_accels_for_action("app.change-now", ["<Control>r"])
        self.set_accels_for_action("app.preferences", ["<Control>comma"])
        self.set_accels_for_action("app.quit", ["<Control>q"])

    def _run(self, func, *args):
        self.hold()
        try:
            self.service.set_busy(True)
            return func(*args)
        finally:
            if self.service.store.load()["busy"]:
                self.service.set_busy(False)
            self._sync_icon()
            self.release()

    def _next(self):
        if self.service.build_state()["can_next"]:
            self._run(self.service.next)
        else:
            self.change_now_async("next")

    def _scheduled_check(self):
        # the hourly check usually decides "nothing to do" and must not touch state.json then
        reason = self.service.scheduled_begin()
        if reason == "due":
            self.change_now_async("scheduled", on_finish=self.service.scheduled_end)
        elif reason == "disabled":
            self.sync_timer()           # turned off while the app was not running: stop waking up

    def _set_auto_change(self, enabled):
        # the extension's switch: one call sets the key *and* the timer, even if the app was not running
        if self.settings.get_boolean("auto-change-enabled") == enabled:
            self.sync_timer()           # unchanged: still make sure the timer matches
        else:
            self.settings.set_boolean("auto-change-enabled", enabled)   # changed:: → sync_timer()

    def sync_timer(self, callback=None):
        """Timer on exactly when automatic change is on; the app stays alive until systemctl answers."""
        self.hold()

        def done(st):
            self.release()
            if callback:
                callback(st)
        timer.sync(self.settings.get_boolean("auto-change-enabled"), done)

    def screen_shape(self):
        display = Gdk.Display.get_default()
        best = (16, 9)
        if display is not None:
            area = 0
            for mon in display.get_monitors():
                g = mon.get_geometry()
                if g.width * g.height > area:
                    area, best = g.width * g.height, imageinfo.screen_shape(g.width, g.height)
        return best

    def change_now_async(self, set_by, on_finish=None):
        """A new photo from the sources in order; the local library if they fail."""
        if self._changing:
            return
        self._changing = True
        self.hold()
        self.service.set_busy(True)
        order = active_order(self.settings)
        min_w, min_h = self.settings.get_uint("min-width"), self.settings.get_uint("min-height")

        def finish(ok):
            self._changing = False
            if self.service.store.load()["busy"]:
                self.service.set_busy(False)
            if on_finish:
                on_finish(ok)
            self._sync_icon()
            self.release()

        def done(result):
            c, staged = result
            wp = self.library.import_candidate(c, staged)
            ok = self.service.set(wp.id, set_by)
            self.trim()
            finish(ok)

        def failed(exc):
            if self.service.change_now(set_by):          # local library fallback
                finish(True)
                return
            if isinstance(exc, net.NetError) and (exc.offline or not net.online()):
                self.service.fail("offline", "No internet connection and no other photo in the library")
            else:
                self.service.fail("providers-failed", f"The photo sources gave no new photo: {exc}")
            finish(False)

        if not order or not net.online():
            failed(net.NetError("offline", offline=not net.online()))
            return
        net.run(fetcher.fetch_new, order, self.library.known_keys(), self.library, self.tmp_dir(), min_w, min_h,
                None, self.screen_shape(), on_done=done, on_error=failed)

    def fetch_candidate(self, c, on_done, on_error):
        """Download a photo the user picked (no sharpness rule: it is the user's choice) into the library."""
        existing = self.library.find(c.provider, c.ref)
        if existing is not None and os.path.exists(existing.file):
            on_done(existing)
            return
        self.hold()

        def done(staged):
            try:
                wp = self.library.import_candidate(c, staged)
                self.trim(protect=wp.id)
                on_done(wp)
            finally:
                self.release()

        def failed(exc):
            try:
                on_error(exc)
            finally:
                self.release()
        net.run(fetcher.download, c, self.library, self.tmp_dir(), 0, 0, on_done=done, on_error=failed)

    def trim(self, protect=None):
        """Keep downloaded photos within the size limit; protect = a photo just downloaded."""
        if protect:
            self.library.set_meta("trim_protect", protect)
        keep = self.library.meta("trim_protect")
        removed = self.library.trim(self.settings.get_uint("library-limit-mb") * 1024 * 1024,
                                    protect={self.service.current_id(), keep} - {None})
        for wid in removed:
            thumbs.forget(paths.cache_dir(), wid)
        if removed:
            self.service.refresh_state()
        return removed

    def tmp_dir(self):
        return os.path.join(paths.cache_dir(), "downloads")

    def _sync_icon(self):
        try:
            dark = "dark" in Gio.Settings.new("org.gnome.desktop.interface").get_string("color-scheme")
            iconsync.sync(dark)
        except (OSError, GLib.Error):
            pass


def main(argv=None):
    if "--version" in (argv or sys.argv):
        print(f"linux-aurora-wallpapers {VERSION}")
        return 0
    return App().run(argv or sys.argv)
