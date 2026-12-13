"""The systemd --user timer that wakes the app for the daily change (shared/protocol.md, section 4).

The package installs linux-aurora-wallpapers.timer and .service in /usr/lib/systemd/user. The app
enables the timer when automatic change is turned on and disables it when it is turned off, so
nothing wakes up while the feature is off. If the setting is turned off while the app is not
running, the next hourly check sees it and disables the timer itself.

systemctl runs asynchronously (Gio.Subprocess); the UI never waits for it.
"""
import os

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

UNIT = "linux-aurora-wallpapers.timer"


class Status:
    def __init__(self, installed=False, enabled=False, active=False, next_run=None):
        self.installed = installed      # the unit file exists (package installed)
        self.enabled = enabled
        self.active = active
        self.next_run = next_run        # GLib.DateTime (local) or None

    def __repr__(self):
        return f"Status(installed={self.installed}, enabled={self.enabled}, active={self.active})"


def parse_show(text):
    """Status from `systemctl --user show --timestamp=unix -p LoadState,UnitFileState,ActiveState,
    NextElapseUSecRealtime`."""
    props = dict(line.split("=", 1) for line in text.splitlines() if "=" in line)
    nxt = None
    stamp = props.get("NextElapseUSecRealtime", "")
    if stamp.startswith("@"):
        try:
            secs = int(stamp[1:].split(".")[0])
            if secs > 10 ** 11:                  # some versions print microseconds
                secs //= 1_000_000
            nxt = GLib.DateTime.new_from_unix_local(secs)
        except (ValueError, TypeError):
            nxt = None
    return Status(installed=props.get("LoadState") == "loaded",
                  enabled=props.get("UnitFileState") in ("enabled", "enabled-runtime", "linked"),
                  active=props.get("ActiveState") == "active", next_run=nxt)


def _systemctl(args, callback=None):
    """Run systemctl --user args...; callback(ok, stdout) on the main loop."""
    if os.environ.get("AURORA_WALLPAPERS_NO_SYSTEMD"):   # tests: never touch the real user manager
        if callback:
            GLib.idle_add(lambda: (callback(False, ""), False)[1])
        return
    try:
        proc = Gio.Subprocess.new(["systemctl", "--user", *args],
                                  Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE)
    except GLib.Error:
        if callback:
            callback(False, "")
        return

    def done(p, res):
        try:
            _ok, out, _err = p.communicate_utf8_finish(res)
        except GLib.Error:
            out = ""
        if callback:
            callback(p.get_successful(), out or "")
    proc.communicate_utf8_async(None, None, done)


run = _systemctl          # replaced in tests


def status(callback):
    run(["show", "--timestamp=unix", "-p", "LoadState", "-p", "UnitFileState", "-p", "ActiveState",
         "-p", "NextElapseUSecRealtime", UNIT], lambda _ok, out: callback(parse_show(out)))


def apply(enabled, callback=None):
    """Enable and start, or stop and disable, the timer. callback(ok)."""
    run(["enable" if enabled else "disable", "--now", UNIT], lambda ok, _out: callback and callback(ok))


def sync(enabled, callback=None, _reloaded=False):
    """Bring the timer in line with the setting, touching systemd only when they differ."""
    def got(st):
        if not st.installed:
            if enabled and not _reloaded:
                # a unit just installed by the package is not known to a running user manager yet
                run(["daemon-reload"], lambda _ok, _out: sync(enabled, callback, _reloaded=True))
            elif callback:
                callback(st)
            return
        if st.enabled == enabled and st.active == enabled:
            if callback:
                callback(st)
            return
        apply(enabled, lambda _ok: status(callback) if callback else None)
    status(got)
