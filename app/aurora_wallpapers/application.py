"""The GApplication: one instance on the session bus, actions exported over D-Bus (shared/protocol.md).

Started from the app grid it opens the window. Started by D-Bus activation (--gapplication-service)
it opens no window, runs the requested action and exits after a short idle time.
"""
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib  # noqa: E402

from . import APP_ID, VERSION, iconsync, paths  # noqa: E402
from .background import GnomeBackground  # noqa: E402
from .library import Library  # noqa: E402
from .service import Service  # noqa: E402
from .state import StateStore  # noqa: E402

ACTIONS = ("next", "previous", "change-now", "set", "scheduled-check")
INACTIVITY_MS = 5000


class App(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        self.set_inactivity_timeout(INACTIVITY_MS)
        self.settings = None
        self.library = None
        self.service = None
        self.theme = None
        self.window = None

    # ---- life cycle -------------------------------------------------------------------------
    def do_startup(self):
        Adw.Application.do_startup(self)
        GLib.set_application_name("Aurora Wallpapers")
        self.settings = Gio.Settings.new(APP_ID)
        data = paths.data_dir()
        self.library = Library(data)
        self.service = Service(self.library, StateStore(paths.state_file(data)), GnomeBackground(), self.settings)
        self._add_actions()
        style = Adw.StyleManager.get_default()
        style.connect("notify::dark", lambda *_: self._sync_icon())
        self._sync_icon()

    def do_activate(self):
        if self.window is None:
            from .theme import Theme
            from .window import Window
            self.theme = Theme()
            self.window = Window(self)
        self.window.present()

    def do_shutdown(self):
        if self.library is not None:
            self.library.close()
        Adw.Application.do_shutdown(self)

    # ---- actions ----------------------------------------------------------------------------
    def _add_actions(self):
        simple = {"next": self.service.next, "previous": self.service.previous,
                  "change-now": self.service.change_now, "scheduled-check": self.service.scheduled_check}
        for name, func in simple.items():
            act = Gio.SimpleAction.new(name, None)
            # the hourly check usually decides "nothing to do"; it must not rewrite state.json then
            act.connect("activate", lambda _a, _p, f=func, b=(name != "scheduled-check"): self._run(f, busy=b))
            self.add_action(act)
        act = Gio.SimpleAction.new("set", GLib.VariantType.new("s"))
        act.connect("activate", lambda _a, p: self._run(self.service.set, p.get_string()))
        self.add_action(act)
        about = Gio.SimpleAction.new("about", None)
        about.connect("activate", lambda *_: self.window and self.window.show_about())
        self.add_action(about)
        self.set_accels_for_action("win.import", ["<Control>o"])
        self.set_accels_for_action("app.change-now", ["<Control>r"])

    def _run(self, func, *args, busy=True):
        # hold() keeps a D-Bus-started service alive until the action is done; in 0.0.2 every action
        # is quick and local, from 0.0.3 on the same pattern covers downloads.
        self.hold()
        try:
            if busy:
                self.service.set_busy(True)
            return func(*args)
        finally:
            if busy and self.service.store.load()["busy"]:
                self.service.set_busy(False)
            self._sync_icon()
            self.release()

    def _sync_icon(self):
        try:
            iconsync.sync(Adw.StyleManager.get_default().get_dark())
        except OSError:
            pass


def main(argv=None):
    if "--version" in (argv or sys.argv):
        print(f"linux-aurora-wallpapers {VERSION}")
        return 0
    return App().run(argv or sys.argv)
