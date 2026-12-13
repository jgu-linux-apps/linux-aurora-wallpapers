"""Preferences: automatic change, photo sources, picture quality, desktop and look."""
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, Gtk  # noqa: E402

from . import schedule  # noqa: E402
from .i18n import _  # noqa: E402
from .providers import PROVIDERS  # noqa: E402

RESOLUTIONS = ((1920, 1080, "1920 × 1080 (Full HD)"), (2560, 1440, "2560 × 1440 (QHD)"),
               (3840, 2160, "3840 × 2160 (4K)"))
PICTURE = (("zoom", "Fill the screen (crop)"), ("scaled", "Fit inside (no crop)"), ("centered", "Centered"),
           ("spanned", "Span all screens"))
SCHEMES = (("dark", "Dark"), ("light", "Light"), ("system", "Follow the system"))


def combo(title, subtitle, items, current):
    row = Adw.ComboRow(title=title, subtitle=subtitle or "",
                       model=Gtk.StringList.new([_(label) for *_k, label in items]))
    keys = [i[:-1] if len(i) > 2 else i[0] for i in items]
    if current in keys:
        row.set_selected(keys.index(current))
    return row, keys


class Preferences(Adw.PreferencesDialog):
    def __init__(self, settings: Gio.Settings):
        super().__init__(title=_("Preferences"), search_enabled=False)
        self.s = settings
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
        page.add(auto)

        src = Adw.PreferencesGroup(title=_("Photo sources"),
                                   description=_("New photos come from the sources that are on, in this order."))
        for name, mod in PROVIDERS.items():
            row = Adw.SwitchRow(title=mod.LABEL, active=name in settings.get_strv("providers"))
            row.connect("notify::active", lambda r, _p, n=name: self._toggle_provider(n, r.get_active()))
            src.add(row)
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
        lock = Adw.SwitchRow(title=_("Also on the lock screen"))
        settings.bind("apply-to-lockscreen", lock, "active", Gio.SettingsBindFlags.DEFAULT)
        quality.add(lock)
        page.add(quality)

        look = Adw.PreferencesGroup(title=_("Appearance"))
        sch, sch_keys = combo(_("Style"), None, SCHEMES, settings.get_string("color-scheme"))
        sch.connect("notify::selected", lambda r, _p: settings.set_string("color-scheme", sch_keys[r.get_selected()]))
        look.add(sch)
        page.add(look)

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
