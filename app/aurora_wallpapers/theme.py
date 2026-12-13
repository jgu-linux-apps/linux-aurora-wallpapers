"""The Aurora look of the JGu series: light and dark, following the system, with a themed title bar.

The palette is the one of the other JGu apps (violet → cyan). Photos stay the main content, so
the colour is kept to the window background glow, the accent and the "Set as wallpaper" button.
"""
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gtk  # noqa: E402

P = {
    False: dict(bg="#f6f3ff", fg="#1f1a3a", view="#fcfbff", head="#f1edff", side="#efeaff", card="#fdfcff",
                pop="#fbfaff", acc="#7c5cff", grad="linear-gradient(90deg, #7c5cff, #22b8e6)",
                win="linear-gradient(135deg, #f6f2ff 0%, #eef8ff 55%, #fff4f8 100%)"),
    True: dict(bg="#0c0e1a", fg="#ecebff", view="#13151f", head="#0e1020", side="#0f1120", card="#181a25",
               pop="#161a2e", acc="#a855f7", grad="linear-gradient(90deg, #a855f7, #22d3ee)",
               win="radial-gradient(ellipse at 12% -5%, alpha(#22d3ee,0.14), transparent 55%), "
                   "radial-gradient(ellipse at 100% 105%, alpha(#a855f7,0.18), transparent 55%)"),
}

COMMON = """
.aw-grid { background: transparent; }
.aw-thumb { border-radius: 14px; }
.aw-tile { padding: 6px; border-radius: 18px; transition: background 160ms ease; }
.aw-tile-title { font-weight: 600; font-size: 13px; margin-top: 6px; }
.aw-tile-sub { font-size: 12px; opacity: 0.65; }
.aw-badge { font-size: 11px; font-weight: 700; padding: 2px 8px; border-radius: 99px; margin: 8px;
            background: alpha(black, 0.55); color: white; }
.aw-badge.current { background-image: linear-gradient(90deg, #7c5cff, #22b8e6); }
.aw-star { margin: 8px; color: #fde047; -gtk-icon-shadow: 0 1px 3px alpha(black, 0.6); }
.aw-preview { border-radius: 18px; }
.aw-now { padding: 10px; border-radius: 16px; background: alpha(@window_fg_color, 0.05); }
.aw-now-title { font-weight: 600; font-size: 13px; }
.aw-now-sub { font-size: 12px; opacity: 0.65; }
.aw-set { padding: 10px 28px; font-weight: 700; border-radius: 99px; }
.aw-warn { color: #d97706; }
"""


def _css(dark):
    c = P[dark]
    v = dict(window_bg=c["bg"], window_fg=c["fg"], view_bg=c["view"], view_fg=c["fg"], headerbar_bg=c["head"],
             headerbar_fg=c["fg"], sidebar_bg=c["side"], sidebar_fg=c["fg"], card_bg=c["card"], card_fg=c["fg"],
             popover_bg=c["pop"], popover_fg=c["fg"], dialog_bg=c["pop"], dialog_fg=c["fg"],
             accent_bg=c["acc"], accent_fg="#ffffff", accent=c["acc"])
    css = ":root {\n" + "".join(f"  --{k.replace('_', '-')}-color: {val};\n" for k, val in v.items()) + "}\n"
    css += "".join(f"@define-color {k}_color {val};\n" for k, val in v.items())
    return css + f"""
window.background {{ background-image: {c['win']}; }}
headerbar {{ background: {c['head']}; box-shadow: inset 0 -1px alpha({c['fg']}, 0.08); }}
button.suggested-action {{ background-image: {c['grad']}; color: white; }}
.aw-tile:hover {{ background: alpha({c['acc']}, 0.10); }}
"""


class Theme:
    def __init__(self):
        display = Gdk.Display.get_default()
        self.provider = None
        if display is None:
            return
        common = Gtk.CssProvider()
        common.load_from_string(COMMON)
        Gtk.StyleContext.add_provider_for_display(display, common, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        Adw.StyleManager.get_default().connect("notify::dark", lambda *_: self.reload())
        self.reload()

    def reload(self):
        display = Gdk.Display.get_default()
        if self.provider is not None:
            Gtk.StyleContext.remove_provider_for_display(display, self.provider)
        self.provider = Gtk.CssProvider()
        self.provider.load_from_string(_css(Adw.StyleManager.get_default().get_dark()))
        Gtk.StyleContext.add_provider_for_display(display, self.provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
