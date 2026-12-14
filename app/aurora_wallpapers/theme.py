"""The look of the app: three styles, chosen in Preferences (GSettings key "style").

- black (default): pure black like the approved mock-up, dark grey sidebar and cards, the Aurora
  colours only in a thin line under the title bar, the accent and the main button;
- aurora: the palette of the JGu series (violet → cyan glow), light or dark as the system is;
- system: plain Libadwaita, light or dark as the system is, no colours of our own.
Photos stay the main content in all three.
"""
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gtk  # noqa: E402

GRAD_DARK = "linear-gradient(90deg, #a855f7, #22d3ee)"
P = {
    ("aurora", False): dict(bg="#f6f3ff", fg="#1f1a3a", view="#fcfbff", head="#f1edff", side="#efeaff",
                            card="#fdfcff", pop="#fbfaff", acc="#7c5cff",
                            grad="linear-gradient(90deg, #7c5cff, #22b8e6)",
                            win="linear-gradient(135deg, #f6f2ff 0%, #eef8ff 55%, #fff4f8 100%)", line=None),
    ("aurora", True): dict(bg="#0c0e1a", fg="#ecebff", view="#13151f", head="#0e1020", side="#0f1120",
                           card="#181a25", pop="#161a2e", acc="#a855f7", grad=GRAD_DARK,
                           win="radial-gradient(ellipse at 12% -5%, alpha(#22d3ee,0.14), transparent 55%), "
                               "radial-gradient(ellipse at 100% 105%, alpha(#a855f7,0.18), transparent 55%)",
                           line=None),
    ("black", True): dict(bg="#000000", fg="#f2f2f5", view="#000000", head="#050506", side="#0d0d10",
                          card="#151518", pop="#17171b", acc="#a855f7", grad=GRAD_DARK, win="none",
                          line=GRAD_DARK),
}
SCHEMES = {"black": Adw.ColorScheme.FORCE_DARK, "aurora": Adw.ColorScheme.DEFAULT, "system": Adw.ColorScheme.DEFAULT}


COMMON = """
.aw-grid { background: transparent; }
.aw-thumb { border-radius: 14px; }
.aw-tile { padding: 6px; border-radius: 18px; transition: background 160ms ease; }
.aw-tile-title { font-weight: 600; font-size: 13px; margin-top: 6px; }
.aw-tile-sub { font-size: 12px; opacity: 0.65; }
.aw-badge { font-size: 11px; font-weight: 700; padding: 2px 8px; border-radius: 99px; margin: 8px;
            background: alpha(black, 0.55); color: white; }
.aw-badge.current { background: @accent_bg_color; }
.aw-star { margin: 8px; color: #fde047; -gtk-icon-shadow: 0 1px 3px alpha(black, 0.6); }
.aw-preview { border-radius: 18px; }
.aw-now { padding: 10px; border-radius: 16px; background: alpha(@window_fg_color, 0.05); }
.aw-now-title { font-weight: 600; font-size: 13px; }
.aw-now-sub { font-size: 12px; opacity: 0.65; }
.aw-set { padding: 10px 28px; font-weight: 700; border-radius: 99px; }
.aw-warn { color: #d97706; }
.aw-page-title { font-size: 28px; font-weight: 800; letter-spacing: -0.5px; }
.aw-side-heading { font-size: 11px; font-weight: 800; letter-spacing: 1px; opacity: 0.55;
                   margin: 10px 18px 2px 18px; }
.aw-dot { min-width: 10px; min-height: 10px; border-radius: 99px; margin: 0 3px; }
.aw-dot.wikimedia { background: #22b8e6; }
.aw-dot.nasa { background: #ec4899; }
.aw-dot.bing { background: #f59e0b; }
.aw-card { padding: 6px; border-radius: 18px; }
.aw-card-title { font-weight: 650; font-size: 14px; margin-top: 8px; }
.aw-card-sub { font-size: 12px; opacity: 0.65; }
.aw-fav { margin: 10px; color: #f472b6; -gtk-icon-shadow: 0 1px 3px alpha(black, 0.6); }
.aw-hero, .aw-hero-box { border-radius: 22px; }
.aw-scrim { border-radius: 0 0 22px 22px;
            background-image: linear-gradient(to bottom, transparent, alpha(black, 0.72)); }
.aw-hero-title { color: white; font-size: 24px; font-weight: 800; text-shadow: 0 1px 4px alpha(black, 0.5); }
.aw-hero-sub { color: alpha(white, 0.85); font-size: 13px; }
.aw-chip { color: white; font-size: 11px; font-weight: 800; padding: 3px 10px; border-radius: 99px;
           background: alpha(white, 0.18); }
.aw-statusbar { padding: 6px 12px; }
.aw-status-text { font-size: 13px; font-weight: 500; }
.aw-pill { border-radius: 99px; padding: 4px 14px 4px 6px; font-weight: 600; font-size: 13px;
           background: alpha(#22c55e, 0.16); color: #22c55e; }
.aw-pill:hover { background: alpha(#22c55e, 0.26); }
.aw-mini { border-radius: 99px; }
.aw-topic:checked { background: @accent_bg_color; color: @accent_fg_color; }
.aw-link { font-weight: 600; color: @accent_color; }
.aw-aurora-line { min-height: 0; }
.aw-statusbar { border-top: 1px solid alpha(@window_fg_color, 0.08); }
.aw-hero-box { background: alpha(@window_fg_color, 0.06); }
"""


def _css(style, dark):
    c = P.get((style, dark if style == "aurora" else True))
    if style == "system" or c is None:
        return ""
    v = dict(window_bg=c["bg"], window_fg=c["fg"], view_bg=c["view"], view_fg=c["fg"], headerbar_bg=c["head"],
             headerbar_fg=c["fg"], sidebar_bg=c["side"], sidebar_fg=c["fg"], card_bg=c["card"], card_fg=c["fg"],
             popover_bg=c["pop"], popover_fg=c["fg"], dialog_bg=c["pop"], dialog_fg=c["fg"],
             accent_bg=c["acc"], accent_fg="#ffffff", accent=c["acc"])
    css = ":root {\n" + "".join(f"  --{k.replace('_', '-')}-color: {val};\n" for k, val in v.items()) + "}\n"
    css += "".join(f"@define-color {k}_color {val};\n" for k, val in v.items())
    css += f"""
window.background {{ background-image: {c['win']}; }}
headerbar {{ background: {c['head']}; box-shadow: inset 0 -1px alpha({c['fg']}, 0.08); }}
button.suggested-action {{ background-image: {c['grad']}; color: white; }}
.aw-tile:hover, .aw-card:hover {{ background: alpha({c['acc']}, 0.10); }}
.aw-statusbar {{ border-top: 1px solid alpha({c['fg']}, 0.08); background: {c['head']}; }}
.aw-link {{ color: {c['acc']}; }}
.aw-hero-box {{ background: alpha({c['fg']}, 0.06); }}
.navigation-sidebar > row:selected {{ background: alpha({c['fg']}, 0.09); }}
.aw-topic:checked {{ background-image: {c['grad']}; color: white; }}
.aw-badge.current {{ background-image: {c['grad']}; }}
"""
    if c["line"]:      # black: the Aurora colours as a thin line under the title bars
        css += f"""
.aw-aurora-line {{ min-height: 2px; background-image: {c['line']}; opacity: 0.85; }}
.aw-topic {{ background: {c['card']}; }}
"""
    return css


class Theme:
    def __init__(self, settings):
        self.settings = settings
        display = Gdk.Display.get_default()
        self.provider = None
        if display is None:
            return
        common = Gtk.CssProvider()
        common.load_from_string(COMMON)
        Gtk.StyleContext.add_provider_for_display(display, common, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        Adw.StyleManager.get_default().connect("notify::dark", lambda *_: self.reload())
        settings.connect("changed::style", lambda *_: self.reload())
        self.reload()

    @property
    def style(self):
        value = self.settings.get_string("style")
        return value if value in SCHEMES else "black"

    def reload(self):
        display = Gdk.Display.get_default()
        if display is None:
            return
        if self.provider is not None:
            Gtk.StyleContext.remove_provider_for_display(display, self.provider)
        self.provider = Gtk.CssProvider()
        self.provider.load_from_string(_css(self.style, Adw.StyleManager.get_default().get_dark()))
        Gtk.StyleContext.add_provider_for_display(display, self.provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
