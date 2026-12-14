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
    def apply(self, path, picture_options="zoom"):
        uri = Gio.File.new_for_path(path).get_uri()
        bg = Gio.Settings.new("org.gnome.desktop.background")
        bg.set_string("picture-uri", uri)
        if _schema_has_key("org.gnome.desktop.background", "picture-uri-dark"):
            bg.set_string("picture-uri-dark", uri)
        bg.set_string("picture-options", picture_options)
        # GNOME 51 shows the desktop wallpaper (blurred) when locked; the screensaver key is still set
        # for tools and older versions that read it
        if _schema_has_key("org.gnome.desktop.screensaver", "picture-uri"):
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


ACTIVE = 1          # GNOME Shell's ExtensionState.ACTIVE (named ENABLED before GNOME 46)


def _running_extensions():
    """UUIDs of the extensions GNOME Shell is running, or None when the Shell cannot be asked.

    "enabled-extensions" also keeps uuids of extensions that were removed or that failed to load,
    so it alone gives false warnings."""
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        res = bus.call_sync("org.gnome.Shell", "/org/gnome/Shell",
                            "org.gnome.Shell.Extensions", "ListExtensions", None,
                            GLib.VariantType.new("(a{sa{sv}})"), Gio.DBusCallFlags.NO_AUTO_START, 2000, None)
    except GLib.Error:
        return None
    return {uuid for uuid, info in res.unpack()[0].items() if int(info.get("state", 0)) == ACTIVE}


def disable_extension(uuid):
    """Ask GNOME Shell to turn an extension off (the user confirmed it). True on success."""
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        res = bus.call_sync("org.gnome.Shell", "/org/gnome/Shell", "org.gnome.Shell.Extensions",
                            "DisableExtension", GLib.Variant("(s)", (uuid,)), GLib.VariantType.new("(b)"),
                            Gio.DBusCallFlags.NO_AUTO_START, 5000, None)
    except GLib.Error:
        return False
    return bool(res.unpack()[0])


def changed_outside(current_file, uri):
    """True when the desktop shows another picture than the one the app set last."""
    if not current_file or not uri:
        return False
    return Gio.File.new_for_uri(uri).get_path() != current_file


def conflicting_extensions(running=None):
    """[(uuid, name)] of ACTIVE GNOME Shell extensions that also change the wallpaper."""
    if not _schema_has_key("org.gnome.shell", "enabled-extensions"):
        return []
    shell = Gio.Settings.new("org.gnome.shell")
    if shell.get_boolean("disable-user-extensions"):
        return []
    if running is None:
        running = _running_extensions()
    if running is None:
        return []           # the Shell cannot be asked: no guessing, a false warning is worse than none
    found = []
    for uuid in shell.get_strv("enabled-extensions"):
        if uuid == EXTENSION_UUID:
            continue
        if not (uuid in KNOWN_WALLPAPER_EXTENSIONS or "wallpaper" in uuid.lower()):
            continue
        # only extensions the Shell reports ACTIVE count: enabled-extensions also keeps removed,
        # disabled-by-error and failed ones, which change nothing
        if uuid not in running:
            continue
        found.append((uuid, _extension_name(uuid)))
    return found
