"""Writing the GNOME wallpaper, and finding other extensions that also change it.

The app is a normal .deb program running as the user, so it writes org.gnome.desktop.background
directly; the wallpaper portal is only needed inside a Flatpak sandbox and asks the user every time.
GNOME shows one picture on all monitors ("zoom" crops it per monitor), so there is no per-monitor
setting to write.
"""
import json
import os

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

from . import EXTENSION_UUID  # noqa: E402

# Extensions known to rewrite the wallpaper on their own; anything else with "wallpaper" in its
# uuid is treated as a possible conflict too.
KNOWN_WALLPAPER_EXTENSIONS = {
    "dailybingwallpaper@trowell.net",
    "randomwallpaper@iflow.space",
    "BingWallpaper@ineffable-gmail.com",
    "bingwallpaper@ineffable-gmail.com",
    "nasa_apod@elinvention.ovh",
    "gnome-wallpaper-engine@gjs.com",
    "wallhub@sakithb.github.io",
}


def _schema_has_key(schema_id, key):
    source = Gio.SettingsSchemaSource.get_default()
    schema = source.lookup(schema_id, True) if source else None
    return schema is not None and schema.has_key(key)


class GnomeBackground:
    def apply(self, path, picture_options="zoom", lockscreen=True):
        uri = Gio.File.new_for_path(path).get_uri()
        bg = Gio.Settings.new("org.gnome.desktop.background")
        bg.set_string("picture-uri", uri)
        if _schema_has_key("org.gnome.desktop.background", "picture-uri-dark"):
            bg.set_string("picture-uri-dark", uri)
        bg.set_string("picture-options", picture_options)
        if lockscreen and _schema_has_key("org.gnome.desktop.screensaver", "picture-uri"):
            ss = Gio.Settings.new("org.gnome.desktop.screensaver")
            ss.set_string("picture-uri", uri)
            ss.set_string("picture-options", picture_options)
        Gio.Settings.sync()

    def current_uri(self):
        return Gio.Settings.new("org.gnome.desktop.background").get_string("picture-uri")


def _extension_name(uuid):
    for base in (os.path.join(GLib.get_user_data_dir(), "gnome-shell", "extensions"),
                 "/usr/share/gnome-shell/extensions"):
        try:
            with open(os.path.join(base, uuid, "metadata.json"), encoding="utf-8") as f:
                name = json.load(f).get("name")
            if isinstance(name, str) and name.strip():
                return name.strip()
        except (OSError, ValueError):
            continue
    return uuid


def conflicting_extensions():
    """[(uuid, name)] of enabled GNOME Shell extensions that also change the wallpaper."""
    if not _schema_has_key("org.gnome.shell", "enabled-extensions"):
        return []
    shell = Gio.Settings.new("org.gnome.shell")
    if shell.get_boolean("disable-user-extensions"):
        return []
    found = []
    for uuid in shell.get_strv("enabled-extensions"):
        if uuid == EXTENSION_UUID:
            continue
        if uuid in KNOWN_WALLPAPER_EXTENSIONS or "wallpaper" in uuid.lower():
            found.append((uuid, _extension_name(uuid)))
    return found
