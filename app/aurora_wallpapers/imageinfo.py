"""Image size checks without decoding the whole picture, and the crop rule for "zoom".

GNOME's "zoom" fills the screen and crops what does not fit. What matters for sharpness is the size
of the part that stays visible, so a photo is judged by its crop to the screen shape. Photos are
never scaled up.
"""
import gi

gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf  # noqa: E402

FORMATS = ("jpeg", "png", "webp", "tiff", "avif", "heif")


def probe(path):
    """(format_name, width, height) read from the file header, or None if it is not a readable image."""
    try:
        fmt, width, height = GdkPixbuf.Pixbuf.get_file_info(path)
    except Exception:
        return None
    if fmt is None or width <= 0 or height <= 0:
        return None
    return fmt.get_name(), width, height


def visible_size(width, height, screen_w=16, screen_h=9):
    """Size of the part of a width×height photo that stays visible when zoomed to a screen_w:screen_h screen."""
    if width * screen_h > height * screen_w:          # wider than the screen: sides are cut
        return round(height * screen_w / screen_h), height
    return width, round(width * screen_h / screen_w)  # taller (or equal): top and bottom are cut


def is_sharp_enough(width, height, min_w, min_h, screen_w=16, screen_h=9):
    vw, vh = visible_size(width, height, screen_w, screen_h)
    return vw >= min_w and vh >= min_h


STANDARD_SHAPES = ((16, 9), (16, 10), (21, 9), (32, 9), (4, 3), (3, 2), (5, 4))


def screen_shape(width, height):
    """The standard shape closest to a screen size (1366×768 is 16:9), or the exact size if none is close."""
    if width <= 0 or height <= 0:
        return 16, 9
    ratio = width / height
    best = min(STANDARD_SHAPES, key=lambda s: abs(s[0] / s[1] - ratio))
    return best if abs(best[0] / best[1] - ratio) / ratio < 0.01 else (width, height)
