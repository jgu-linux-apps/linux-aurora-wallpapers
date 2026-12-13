#!/usr/bin/env python3
"""Writes the app icons (variant A, "frame with aurora") into app/data/icons/.

Light: gradient tile, white glyph. Dark: navy tile, gradient rim, gradient glyph.
Small sizes (16, 32 px) use a simpler glyph (no second wave, no star, thicker lines).
Symbolic: one colour, recoloured by GNOME Shell for the panel.
Run again after changing this file: python3 tools/make_icons.py
"""
import os

APP_ID = "com.jgu.LinuxAuroraWallpapers"
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app", "data", "icons", "hicolor")
NAVY = "#151827"
GRAD = ('<linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="#22d3ee"/><stop offset=".55" stop-color="#8b5cf6"/>'
        '<stop offset="1" stop-color="#ec4899"/></linearGradient>')


def icon(dark, small):
    sw = 30 if small else 22
    ws = 24 if small else 17
    ink = "url(#g)" if dark else "#fff"
    wave1 = "#5ee6f5" if dark else "#fff"
    wave2 = "#a78bfa" if dark else "#fff"
    star = "#f9a8d4" if dark else "#fff"
    if dark:
        tile = (f'<rect x="26" y="26" width="460" height="460" rx="114" fill="{NAVY}" '
                f'stroke="url(#g)" stroke-width="{26 if small else 20}"/>')
    else:
        tile = '<rect x="16" y="16" width="480" height="480" rx="120" fill="url(#g)"/>'
    inner = (f'<clipPath id="k"><rect x="{128 + sw / 2:g}" y="{148 + sw / 2:g}" width="{256 - sw}" '
             f'height="{216 - sw}" rx="{36 - sw / 2:g}"/></clipPath>')
    body = (f'<rect x="128" y="148" width="256" height="216" rx="36" fill="none" stroke="{ink}" stroke-width="{sw}"/>'
            f'<g clip-path="url(#k)"><path d="M120 370 L208 274 L250 314 L300 248 L392 370 Z" fill="{ink}"/></g>'
            f'<path d="M164 220 C202 178 236 236 276 200 S334 172 352 190" fill="none" stroke="{wave1}" '
            f'stroke-width="{ws}" stroke-linecap="round"/>')
    if not small:
        body += (f'<path d="M170 252 C206 220 238 262 274 236 S328 218 346 230" fill="none" stroke="{wave2}" '
                 f'stroke-opacity="{0.85 if dark else 0.6}" stroke-width="9" stroke-linecap="round"/>'
                 f'<path d="M322 172 l4 -10 l4 10 l10 4 l-10 4 l-4 10 l-4 -10 l-10 -4 z" fill="{star}"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512" viewBox="0 0 512 512">'
            f'<defs>{GRAD}{inner}</defs>{tile}{body}</svg>\n')


SYMBOLIC = ('<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 512 512">'
            '<rect x="112" y="136" width="288" height="240" rx="44" fill="none" stroke="#2e3436" stroke-width="40"/>'
            '<path d="M150 356 L216 284 L258 320 L306 262 L362 356 Z" fill="#2e3436"/>'
            '<path d="M172 226 C208 188 238 240 278 206 S334 182 348 196" fill="none" stroke="#2e3436" '
            'stroke-width="30" stroke-linecap="round"/></svg>\n')


HEART = "M8 14.6 6.8 13.5C2.9 10 .4 7.7.4 4.9.4 2.6 2.2.8 4.5.8c1.3 0 2.6.6 3.5 1.6C8.9 1.4 10.2.8 11.5.8c2.3 0 4.1 1.8 4.1 4.1 0 2.8-2.5 5.1-6.4 8.6z"
HEART_IN = "M8 12.6 7.8 12.4C4.2 9.2 2 7.2 2 4.9 2 3.5 3.1 2.4 4.5 2.4c1.1 0 2.1.7 2.5 1.6h2C9.4 3.1 10.4 2.4 11.5 2.4 12.9 2.4 14 3.5 14 4.9c0 2.3-2.2 4.3-5.8 7.5z"
RING = "M8 .8a7.2 7.2 0 1 1 0 14.4A7.2 7.2 0 0 1 8 .8zm0 1.6a5.6 5.6 0 1 0 0 11.2A5.6 5.6 0 0 0 8 2.4z"
# only fills: GTK's symbolic renderer recolours fills, strokes do not come out as outlines
ACTIONS = {
    "aw-compass-symbolic": f'<path d="{RING}" fill="#2e3436" fill-rule="evenodd"/>'
                           '<path d="M11.2 4.8 9.3 9.3 4.8 11.2 6.7 6.7z" fill="#2e3436"/>',
    "aw-heart-symbolic": f'<path d="{HEART} {HEART_IN}" fill="#2e3436" fill-rule="evenodd"/>',
    "aw-heart-filled-symbolic": f'<path d="{HEART}" fill="#2e3436"/>',
}


def write(rel, text):
    path = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print(os.path.relpath(path))


def main():
    write(f"scalable/apps/{APP_ID}.svg", icon(False, False))
    write(f"scalable/apps/{APP_ID}-light.svg", icon(False, False))
    write(f"scalable/apps/{APP_ID}-dark.svg", icon(True, False))
    for size in (16, 32):
        write(f"{size}x{size}/apps/{APP_ID}.svg", icon(False, True))
    write(f"symbolic/apps/{APP_ID}-symbolic.svg", SYMBOLIC)
    for name, body in ACTIONS.items():
        write(f"../../../aurora_wallpapers/icons/{name}.svg",
              f'<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">{body}</svg>\n')


if __name__ == "__main__":
    main()
