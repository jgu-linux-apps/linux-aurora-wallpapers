"""Keeps the app icon (dock, app grid) in step with the light/dark system style, without a daemon.

The .deb installs a light and a dark icon. The app copies the matching one to the user's icon folder,
which wins over /usr/share. This runs when the app starts, when the system style changes while the
app runs, and on every action (the hourly timer from 0.0.5 on), so a style change made while the
app is closed is picked up at the latest an hour later.
"""
import filecmp
import os
import shutil

from gi.repository import GLib

from . import APP_ID

SYSTEM_ICONS = "/usr/share/icons/hicolor/scalable/apps"


def sync(dark, system_dir=SYSTEM_ICONS, user_data=None):
    src = os.path.join(system_dir, f"{APP_ID}-{'dark' if dark else 'light'}.svg")
    if not os.path.exists(src):
        return False                       # running from the source tree: nothing installed to mirror
    folder = os.path.join(user_data or GLib.get_user_data_dir(), "icons", "hicolor", "scalable", "apps")
    dest = os.path.join(folder, f"{APP_ID}.svg")
    if os.path.exists(dest) and filecmp.cmp(src, dest, shallow=False):
        return False
    os.makedirs(folder, exist_ok=True)
    shutil.copyfile(src, dest + ".tmp")
    os.replace(dest + ".tmp", dest)
    for d in (folder, os.path.dirname(folder), os.path.dirname(os.path.dirname(folder))):
        try:
            os.utime(d)                    # makes GNOME Shell re-read the icon theme
        except OSError:
            pass
    return True
