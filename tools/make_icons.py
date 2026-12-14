#!/usr/bin/env python3
"""Writes the app icons (variant C, "aurora scene") into app/data/icons/.

Light: violet night sky. Dark: navy night sky. No frame, no rim.
Small sizes (16, 32 px) drop the glow and the stars and use a thicker band.
Symbolic: one colour, recoloured by GNOME Shell for the panel.
Run again after changing this file: python3 tools/make_icons.py
"""
import os

APP_ID = "com.jgu.LinuxAuroraWallpapers"
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app", "data", "icons", "hicolor")


def icon(dark, small):
    """Variant C (chosen 2026-12-13): an aurora scene in a rounded tile, no frame and no rim.
    Light: violet night sky. Dark: navy night sky. Small sizes: no glow and no stars, thicker band."""
    sky = ("#141d4d", "#2e1a6b") if dark else ("#3b2a8f", "#7c3aed")
    band = "M40 250 C140 150 230 300 330 210 S450 140 480 170"
    defs = (f'<linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{sky[0]}"/>'
            f'<stop offset="1" stop-color="{sky[1]}"/></linearGradient>'
            '<linearGradient id="band" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#22d3ee"/>'
            '<stop offset=".5" stop-color="#4ade80"/><stop offset="1" stop-color="#8b5cf6"/></linearGradient>'
            '<clipPath id="tile"><rect x="16" y="16" width="480" height="480" rx="120"/></clipPath>')
    body = '<rect x="16" y="16" width="480" height="480" rx="120" fill="url(#sky)"/><g clip-path="url(#tile)">'
    if small:
        body += f'<path d="{band}" fill="none" stroke="url(#band)" stroke-width="40" stroke-linecap="round"/>'
    else:
        defs += ('<filter id="blur" x="-20%" y="-50%" width="140%" height="200%">'
                 '<feGaussianBlur stdDeviation="14"/></filter>')
        body += (f'<path d="{band}" fill="none" stroke="url(#band)" stroke-width="60" filter="url(#blur)" '
                 f'opacity=".9"/><path d="{band}" fill="none" stroke="url(#band)" stroke-width="16" '
                 'stroke-linecap="round"/><circle cx="380" cy="110" r="6" fill="#fff"/>'
                 '<circle cx="130" cy="120" r="4" fill="#fff" opacity=".8"/>'
                 '<circle cx="260" cy="90" r="3" fill="#fff" opacity=".7"/>')
    body += '<path d="M16 420 L150 300 L220 360 L320 250 L496 410 V496 H16 Z" fill="#05060c"/></g>'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512" viewBox="0 0 512 512">'
            f'<defs>{defs}</defs>{body}</svg>\n')


# panel / symbolic: the same scene as fills only (GNOME recolours fills; strokes would turn into blocks)
SYMBOLIC = ('<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">'
            '<path fill="#2e3436" d="M1 8.2C3.6 4.6 6.6 9.6 9.8 6.4 11.6 4.7 13.4 3.6 15 4.6v2'
            'C13.6 5.8 12.3 6.6 11 8 7.6 11.4 4.6 6.6 2.4 9.6 1.8 10.4.6 9.3 1 8.2Z"/>'
            '<path fill="#2e3436" d="M.5 15 5 10.2l2.6 2.4 3.6-4.2 4.3 5V15Z"/>'
            '<circle fill="#2e3436" cx="12.6" cy="1.9" r="1"/></svg>\n')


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
