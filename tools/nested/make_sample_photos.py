#!/usr/bin/env python3
"""Generates aurora-like sample photos for UI tests (development tool only, uses Pillow).
Usage: make_sample_photos.py OUTDIR"""
import math
import os
import random
import sys

from PIL import Image, ImageDraw, ImageFilter

SKIES = [((8, 12, 40), (34, 211, 238), (139, 92, 246)), ((10, 8, 30), (74, 222, 128), (34, 211, 238)),
         ((20, 10, 40), (236, 72, 153), (139, 92, 246)), ((5, 20, 45), (125, 211, 252), (167, 139, 250)),
         ((25, 15, 35), (251, 146, 60), (236, 72, 153)), ((6, 10, 28), (52, 211, 153), (250, 204, 21))]
NAMES = ["Aurora over the fjord", "Green curtain", "Pink night", "Blue hour", "Arctic sunrise", "Polar lights",
         "Lofoten sky", "Low resolution test"]


def photo(path, w, h, sky, seed):
    rnd = random.Random(seed)
    img = Image.new("RGB", (w, h), sky[0])
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / h
        d.line([(0, y), (w, y)], fill=tuple(int(sky[0][i] * (1 - t) + 12 * t) for i in range(3)))
    glow = Image.new("RGB", (w, h), (0, 0, 0))
    g = ImageDraw.Draw(glow)
    for band in range(3):
        col = sky[1 + band % 2]
        base = h * (0.28 + 0.12 * band)
        amp, freq, ph = h * rnd.uniform(0.05, 0.12), rnd.uniform(1.2, 2.4), rnd.uniform(0, 6)
        for x in range(0, w, 3):
            y = base + amp * math.sin(freq * x / w * 2 * math.pi + ph)
            g.line([(x, y - h * 0.18), (x, y)], fill=tuple(int(c * 0.55) for c in col), width=3)
    glow = glow.filter(ImageFilter.GaussianBlur(h / 40))
    img = Image.composite(glow, img, glow.convert("L").point(lambda v: min(255, v * 2)))
    d = ImageDraw.Draw(img)
    for _ in range(int(w * h / 9000)):
        x, y = rnd.randrange(w), rnd.randrange(int(h * 0.6))
        d.point((x, y), fill=(255, 255, 255))
    pts = [(0, h)]
    for x in range(0, w + 40, 40):
        pts.append((x, h * 0.78 - abs(math.sin(x / w * rnd.uniform(4, 7) + seed)) * h * rnd.uniform(0.08, 0.16)))
    pts.append((w, h))
    d.polygon(pts, fill=(6, 8, 18))
    img.save(path, quality=90)


def main():
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    for i, name in enumerate(NAMES):
        w, h = (1280, 720) if "Low" in name else ((3840, 2160) if i % 3 == 0 else (2560, 1440))
        photo(os.path.join(out, name.replace(" ", "_") + ".jpg"), w, h, SKIES[i % len(SKIES)], i)
        print(name)


if __name__ == "__main__":
    main()
