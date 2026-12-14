"""Preferences: automatic change, photo sources, picture quality, desktop and look."""
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, Gtk  # noqa: E402

from . import EXTENSION_UUID, background, cache, net, paths, schedule, timeutil, timer  # noqa: E402
from .i18n import _  # noqa: E402
from .providers import PROVIDERS  # noqa: E402

RESOLUTIONS = ((1920, 1080, "1920 × 1080 (Full HD)"), (2560, 1440, "2560 × 1440 (QHD)"),
               (3840, 2160, "3840 × 2160 (4K)"))
PICTURE = (("zoom", "Fill the screen (crop)"), ("scaled", "Fit inside (no crop)"), ("centered", "Centered"),
           ("spanned", "Span all screens"))
LIMITS = ((300, "300 MB"), (500, "500 MB"), (1024, "1 GB"), (2048, "2 GB"), (5120, "5 GB"), (10240, "10 GB"),
          (CUSTOM := -1, "Your own…"), (0, "No limit"))
CUSTOM_MIN, CUSTOM_MAX = 100, 1024 * 1024        # MB: 100 MB to 1 TB
STYLES = (("black", "Black"), ("aurora", "Aurora"), ("system", "System"))
BLURS = (("none", "Sharp"), ("light", "Slightly blurred"), ("medium", "Blurred"), ("strong", "Strongly blurred"))


def combo(title, subtitle, items, current):
    row = Adw.ComboRow(title=title, subtitle=subtitle or "",
                       model=Gtk.StringList.new([_(label) for *_k, label in items]))
    keys = [i[:-1] if len(i) > 2 else i[0] for i in items]
    if current in keys:
        row.set_selected(keys.index(current))
    return row, keys


def mb(n):
    return _("{n} MB", n=max(0, round(n / 1024 / 1024)))


class Preferences(Adw.PreferencesDialog):
    def __init__(self, settings: Gio.Settings, app=None, focus=None):
        super().__init__(title=_("Preferences"), search_enabled=False)
        self.s = settings
        self.app = app
        self._handlers = []
        self.connect("closed", self._disconnect)
        page = Adw.PreferencesPage(title=_("General"), icon_name="preferences-system-symbolic")
        self.add(page)

        auto = Adw.PreferencesGroup(title=_("Automatic change"),
                                    description=_("Once a day, at the time you choose. If the computer is off, "
                                                  "the change happens soon after it starts."))
        on = Adw.SwitchRow(title=_("Change the wallpaper every day"))
        settings.bind("auto-change-enabled", on, "active", Gio.SettingsBindFlags.DEFAULT)
        auto.add(on)
        h, m = schedule.parse_hhmm(settings.get_string("change-time")) or (8, 0)
        time_row = Adw.ActionRow(title=_("Time"))
        hours = Gtk.SpinButton.new_with_range(0, 23, 1)
        mins = Gtk.SpinButton.new_with_range(0, 59, 5)
        for spin, val in ((hours, h), (mins, m)):
            spin.set_value(val)
            spin.set_valign(Gtk.Align.CENTER)
            spin.set_orientation(Gtk.Orientation.VERTICAL)
            spin.connect("output", self._two_digits)
            spin.connect("value-changed", lambda *_: settings.set_string(
                "change-time", f"{hours.get_value_as_int():02d}:{mins.get_value_as_int():02d}"))
        box = Gtk.Box(spacing=4)
        box.append(hours)
        box.append(Gtk.Label(label=":", css_classes=["title-2"]))
        box.append(mins)
        time_row.add_suffix(box)
        on.bind_property("active", time_row, "sensitive", 2)  # SYNC_CREATE
        auto.add(time_row)
        manual = Adw.SwitchRow(title=_("A wallpaper I set myself counts as today's change"),
                               subtitle=_("Only when it is set after the chosen time"))
        settings.bind("manual-change-satisfies-schedule", manual, "active", Gio.SettingsBindFlags.DEFAULT)
        on.bind_property("active", manual, "sensitive", 2)
        auto.add(manual)
        self.timer_row = Adw.ActionRow(title=_("System timer"), subtitle="…", css_classes=["property"])
        auto.add(self.timer_row)
        self.check_row = Adw.ActionRow(title=_("Last check"), subtitle="…", css_classes=["property"])
        auto.add(self.check_row)
        for key in ("auto-change-enabled", "change-time", "manual-change-satisfies-schedule"):
            self._handlers.append(settings.connect(f"changed::{key}", lambda *_: self._check_status()))
        self._check_status()
        self._handlers.append(settings.connect("changed::auto-change-enabled",
                                               lambda *_: GLib.timeout_add(1500, self._timer_status)))
        self._timer_status()
        page.add(auto)
        lock = Adw.PreferencesGroup(title=_("Lock screen"),
                                    description=_("The lock screen shows your wallpaper, blurred. Choose how much."))
        # GNOME 51 always shows the desktop wallpaper on the lock screen, blurred; only the blur can change,
        # and only the panel extension can change it (it runs inside GNOME Shell, also when locked)
        blur, blur_keys = combo(_("Blur"), _("GNOME uses strongly blurred"), BLURS,
                                settings.get_string("lockscreen-blur"))
        blur.connect("notify::selected", lambda r, _p: settings.set_string("lockscreen-blur",
                                                                         blur_keys[r.get_selected()]))
        lock.add(blur)
        self.blur_note = Adw.ActionRow(title=_("Turn on the Aurora Wallpapers panel menu in Extensions to change "
                                               "the blur."), css_classes=["property"])
        self.blur_note.add_prefix(Gtk.Image(icon_name="dialog-information-symbolic"))
        lock.add(self.blur_note)
        self._blur_note()
        page.add(lock)

        src = Adw.PreferencesGroup(title=_("Photo sources"),
                                   description=_("New photos come from the sources that are on, in this order."))
        for name, mod in PROVIDERS.items():
            row = Adw.SwitchRow(title=mod.LABEL, active=name in settings.get_strv("providers"))
            row.connect("notify::active", lambda r, _p, n=name: self._toggle_provider(n, r.get_active()))
            src.add(row)
        bing = Adw.SwitchRow(title="Bing", subtitle=_("Bing photo of the day, in 4K. The photos belong to their "
                                                      "authors: only for your own wallpaper."))
        settings.bind("provider-bing-enabled", bing, "active", Gio.SettingsBindFlags.DEFAULT)
        src.add(bing)
        page.add(src)

        quality = Adw.PreferencesGroup(title=_("Picture"))
        cur = (settings.get_uint("min-width"), settings.get_uint("min-height"))
        res, res_keys = combo(_("Minimum resolution"), _("Smaller photos are not offered"), RESOLUTIONS, cur)
        res.connect("notify::selected", lambda r, _p: (settings.set_uint("min-width", res_keys[r.get_selected()][0]),
                                                      settings.set_uint("min-height", res_keys[r.get_selected()][1])))
        quality.add(res)
        pic, pic_keys = combo(_("Position"), None, PICTURE, settings.get_string("picture-options"))
        pic.connect("notify::selected", lambda r, _p: settings.set_string("picture-options", pic_keys[r.get_selected()]))
        quality.add(pic)
        page.add(quality)

        disk = Adw.PreferencesGroup(title=_("Disk space"),
                                    description=_("When downloaded photos take more space than this, the least "
                                                  "recently used are removed. Favorites, your own photos, the "
                                                  "current wallpaper and the last five of the history are kept."))
        current = settings.get_uint("library-limit-mb")
        lim, lim_keys = combo(_("Downloaded photos"), None, LIMITS, current if current in
                              [k for k, _l in LIMITS] else CUSTOM)
        # your own limit, in MB: shown when "Your own…" is chosen (or a value outside the list is set)
        own = Adw.SpinRow.new_with_range(CUSTOM_MIN, CUSTOM_MAX, 50)
        own.set_title(_("Your own limit"))
        own.set_subtitle(_("In megabytes; 1 GB = 1024 MB"))
        own.set_value(current if lim_keys[lim.get_selected()] == CUSTOM else 1500)
        own.set_visible(lim_keys[lim.get_selected()] == CUSTOM)

        def chosen(row, _p):
            key = lim_keys[row.get_selected()]
            own.set_visible(key == CUSTOM)
            self._set_limit(int(own.get_value()) if key == CUSTOM else key)

        lim.connect("notify::selected", chosen)
        # typed values are applied when they settle, not on every key press (a trim may remove photos)
        self._own_pending = 0
        own.connect("notify::value", lambda r, _p: self._own_changed(int(r.get_value())))
        disk.add(lim)
        disk.add(own)
        self.lib_row = Adw.ActionRow(title=_("Library"), subtitle="…")
        folder = Gtk.Button(icon_name="folder-open-symbolic", valign=Gtk.Align.CENTER, css_classes=["flat"],
                            tooltip_text=_("Open the folder"))
        folder.connect("clicked", lambda *_: Gtk.FileLauncher.new(
            Gio.File.new_for_path(paths.data_dir() + "/wallpapers")).launch(self.get_root(), None, None, None))
        self.lib_row.add_suffix(folder)
        disk.add(self.lib_row)
        self.cache_row = Adw.ActionRow(title=_("Cache"), subtitle="…")
        clear = Gtk.Button(label=_("Clear"), valign=Gtk.Align.CENTER)
        clear.connect("clicked", lambda *_: self._clear_cache())
        self.cache_row.add_suffix(clear)
        disk.add(self.cache_row)
        page.add(disk)
        self._measure()

        look = Adw.PreferencesGroup(title=_("Appearance"))
        sch, sch_keys = combo(_("Style"), _("Aurora and System follow the light or dark mode of the system"),
                              STYLES, settings.get_string("style"))
        sch.connect("notify::selected", lambda r, _p: settings.set_string("style", sch_keys[r.get_selected()]))
        look.add(sch)
        # each language under its own name, so it can be found whatever language is shown now
        langs = (("system", _("System language")), ("pl", "Polski"), ("en", "English"))
        lng = Adw.ComboRow(title=_("Language"), subtitle=_("The app and the panel menu"),
                           model=Gtk.StringList.new([label for _k, label in langs]))
        keys = [k for k, _l in langs]
        cur = settings.get_string("language")
        lng.set_selected(keys.index(cur) if cur in keys else 0)
        lng.connect("notify::selected", lambda r, _p: settings.set_string("language", keys[r.get_selected()]))
        look.add(lng)
        tray = Adw.SwitchRow(title=_("Menu in the top bar"),
                             subtitle=_("Quit in that menu hides it until you open the app again"))
        settings.bind("panel-menu-visible", tray, "active", Gio.SettingsBindFlags.DEFAULT)
        look.add(tray)
        page.add(look)
        if focus == "language":
            # reopened after a language change: back at the row where it was made
            self.connect("map", lambda *_: GLib.idle_add(lng.grab_focus))

    def _blur_note(self):
        # the note only when the extension is not ACTIVE in GNOME Shell (and the Shell could be asked)
        running = background._running_extensions()
        self.blur_note.set_visible(running is not None and EXTENSION_UUID not in running)

    def _check_status(self):
        svc = self.app.service if self.app else None
        last = svc.last_check() if svc else None
        self.check_row.set_visible(last is not None)
        if last is None:
            return
        at, result, retry = last

        def hm(dt):
            return dt.astimezone().strftime("%H:%M")

        def day(dt):
            local, today = dt.astimezone(), timeutil.now().astimezone().date()
            if local.date() == today:
                return _("today at {time}", time=hm(dt))
            return _("tomorrow at {time}", time=hm(dt)) if (local.date() - today).days == 1 else \
                local.strftime("%d.%m %H:%M")
        nxt = schedule.next_scheduled_moment(timeutil.now(), self.s.get_string("change-time"))
        texts = {
            "disabled": _("automatic change was off"),
            "done-today": _("today's change is done; next {when}", when=day(nxt)),
            "manual-counts": _("you set a wallpaper yourself, it counts as today's change; next {when}",
                               when=day(nxt)),
            "changed": _("the wallpaper was changed; next {when}", when=day(nxt)),
            "due": _("changing the wallpaper…"),
            "failed": _("no new photo (no internet or the sources failed); trying again {when}",
                        when=day(retry) if retry else "—"),
            "backoff": _("waiting after a failed try; trying again {when}", when=day(retry) if retry else "—"),
        }
        self.check_row.set_subtitle(f"{hm(at)} – {texts.get(result, result)}")

    def _disconnect(self, *_):
        # the settings object outlives this dialog; a typed limit still waiting is applied now
        if self._own_pending:
            GLib.source_remove(self._own_pending)
            self._own_pending = 0
            self._set_limit(self._own_last)
        for h in self._handlers:
            self.s.disconnect(h)
        self._handlers.clear()

    def _timer_status(self):
        def show(st):
            if not st.installed:
                text = _("Not installed – install the app package to use the daily change")
            elif st.enabled and st.active:
                when = st.next_run.format("%H:%M") if st.next_run else "—"
                text = _("On · next check at {time}", time=when)
            else:
                text = _("Off – nothing wakes up")
            self.timer_row.set_subtitle(text)
        timer.status(show)
        return False

    def _measure(self):
        lib = self.app.library if self.app else None

        def work():
            return cache.size()
        if lib is not None:
            down, own = lib.usage()
            self.lib_row.set_subtitle(_("Downloaded: {down} · your own: {own}", down=mb(down), own=mb(own)))
        net.run(work, on_done=lambda n: self.cache_row.set_subtitle(
            _("{size} – previews and source answers, downloaded again when needed", size=mb(n))))

    def _own_changed(self, value):
        self._own_last = value
        if self._own_pending:
            GLib.source_remove(self._own_pending)

        def apply():
            self._own_pending = 0
            self._set_limit(value)
            return False

        self._own_pending = GLib.timeout_add(800, apply)

    def _set_limit(self, value):
        self.s.set_uint("library-limit-mb", value)
        if self.app is not None:
            removed = self.app.trim()
            if removed:
                self.add_toast(Adw.Toast(title=_("Removed {n} old downloaded photos", n=len(removed))))
            self._measure()

    def _clear_cache(self):
        net.run(cache.clear, on_done=lambda freed: (
            self.add_toast(Adw.Toast(title=_("Freed {size}", size=mb(freed)))), self._measure()))

    @staticmethod
    def _two_digits(spin):
        spin.set_text(f"{spin.get_value_as_int():02d}")
        return True

    def _toggle_provider(self, name, on):
        cur = [p for p in self.s.get_strv("providers") if p != name]
        if on:
            order = list(PROVIDERS)
            cur.append(name)
            cur.sort(key=lambda p: order.index(p) if p in order else len(order))
        self.s.set_strv("providers", cur)
