"""Where the app keeps its files (XDG base directories).

Downloaded and imported wallpapers live in the *data* directory, not in the cache: GNOME points at
the file of the current wallpaper, so it must survive a cache clean-up. Thumbnails are cache.
"""
import os

from . import PKG


def _xdg(var, default):
    value = os.environ.get(var, "")
    return value if os.path.isabs(value) else os.path.expanduser(default)


def data_dir():
    return os.path.join(_xdg("XDG_DATA_HOME", "~/.local/share"), PKG)


def cache_dir():
    return os.path.join(_xdg("XDG_CACHE_HOME", "~/.cache"), PKG)


def state_file(base=None):
    return os.path.join(base or data_dir(), "state.json")
