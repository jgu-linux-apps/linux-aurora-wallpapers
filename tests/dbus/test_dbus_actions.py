"""D-Bus contract test (shared/protocol.md, section 1). Run it with tests/run-dbus-tests.sh, which gives
it a private session bus, a temporary keyfile GSettings backend (photo sources off, so change-now
uses the local library and no network) and temporary XDG folders, inside a
memory-limited scope. It never touches the real desktop, wallpaper or settings.

The same sequence of actions is sent twice, to two fresh libraries: once the way the extension
sends them (org.freedesktop.Application.ActivateAction via gdbus) and once the way the timer sends
them (gapplication action). Both runs must leave the same state.json.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "app"))
sys.path.insert(0, os.path.join(HERE, "..", "..", "app"))

from helpers import make_image  # noqa: E402

from aurora_wallpapers.library import Library  # noqa: E402

NAME = "com.jgu.LinuxAuroraWallpapers"
PATH = "/com/jgu/LinuxAuroraWallpapers"
DATA_HOME = os.environ.get("XDG_DATA_HOME", "")


def name_has_owner():
    out = subprocess.run(["gdbus", "call", "--session", "--dest", "org.freedesktop.DBus", "--object-path",
                          "/org/freedesktop/DBus", "--method", "org.freedesktop.DBus.NameHasOwner", NAME],
                         capture_output=True, text=True, check=True).stdout
    return "true" in out


def wait_gone(timeout=30):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if not name_has_owner():
            return True
        time.sleep(0.5)
    return False


def via_gdbus(action, param=None):
    params = "[]" if param is None else f"[<'{param}'>]"
    return subprocess.run(["gdbus", "call", "--session", "--dest", NAME, "--object-path", PATH, "--method",
                           "org.freedesktop.Application.ActivateAction", action, params, "{}"],
                          capture_output=True, text=True, timeout=30)


def via_gapplication(action, param=None):
    cmd = ["gapplication", "action", NAME, action] + ([] if param is None else [f"'{param}'"])
    return subprocess.run(cmd, capture_output=True, text=True, timeout=30)


class DBusContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not DATA_HOME.startswith(tempfile.gettempdir()) and "aurora-dbus-test" not in DATA_HOME:
            raise unittest.SkipTest("run through tests/run-dbus-tests.sh (needs a private bus and temp XDG dirs)")

    def setUp(self):
        self.assertTrue(wait_gone(), "a previous app instance did not exit")
        self.data = os.path.join(DATA_HOME, "linux-aurora-wallpapers")
        shutil.rmtree(self.data, ignore_errors=True)
        src = tempfile.mkdtemp(dir=DATA_HOME)
        lib = Library(self.data)
        self.a = lib.import_file(make_image(src, "Alpha.png", 3840, 2160, 0x2244aaff)).id
        self.b = lib.import_file(make_image(src, "Beta.png", 2560, 1440, 0xaa4422ff)).id
        lib.close()

    def state(self):
        with open(os.path.join(self.data, "state.json")) as f:
            return json.load(f)

    def run_sequence(self, send):
        """Return a normalized trace of state.json after each step."""
        trace = []
        for action, param in (("set", self.a), ("change-now", None), ("previous", None), ("next", None),
                              ("set", "0000000000000000")):
            res = send(action, param)
            self.assertEqual(res.returncode, 0, f"{action}: {res.stderr}")
            s = self.state()
            cur = s["current"] or {}
            trace.append((action, cur.get("id"), cur.get("set_by"), s["can_previous"], s["can_next"], s["busy"],
                          (s["last_error"] or {}).get("code")))
        return trace

    def expected(self):
        a, b = self.a, self.b
        return [("set", a, "manual", False, False, False, None),
                ("change-now", b, "change-now", True, False, False, None),
                ("previous", a, "previous", False, True, False, None),
                ("next", b, "next", True, False, False, None),
                ("set", b, "next", True, False, False, "unknown-id")]

    def test_extension_path(self):
        self.assertFalse(name_has_owner())
        self.assertEqual(self.run_sequence(via_gdbus), self.expected())
        self.assertTrue(wait_gone(), "the D-Bus started app must exit on its own when idle")

    def test_timer_path(self):
        self.assertEqual(self.run_sequence(via_gapplication), self.expected())
        self.assertTrue(wait_gone())

    def test_unknown_action_is_rejected(self):
        res = via_gdbus("bogus")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("InvalidArgs", res.stderr)

    def test_scheduled_check_does_nothing_when_disabled(self):
        res = via_gapplication("scheduled-check")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.data, "state.json")),
                         "an idle hourly check must not write state.json")


if __name__ == "__main__":
    unittest.main(verbosity=2)
