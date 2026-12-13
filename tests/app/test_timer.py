"""The systemd timer follows the automatic-change setting; systemctl is replaced by a fake."""
import unittest

import helpers  # noqa: F401  (sets sys.path)

from aurora_wallpapers import timer

SHOW_ON = "LoadState=loaded\nActiveState=active\nUnitFileState=enabled\nNextElapseUSecRealtime=@1765652400\n"
SHOW_OFF = "LoadState=loaded\nActiveState=inactive\nUnitFileState=disabled\nNextElapseUSecRealtime=\n"
SHOW_MISSING = "LoadState=not-found\nActiveState=inactive\nUnitFileState=\nNextElapseUSecRealtime=\n"


class FakeSystemctl:
    def __init__(self, show):
        self.show = show
        self.calls = []

    def __call__(self, args, callback=None):
        self.calls.append(args[0])
        if args[0] == "enable":
            self.show = SHOW_ON
        elif args[0] == "disable":
            self.show = SHOW_OFF
        elif args[0] == "daemon-reload" and self.show == SHOW_MISSING and getattr(self, "installed_now", False):
            self.show = SHOW_OFF
        if callback:
            callback(True, self.show if args[0] == "show" else "")


class TimerTest(unittest.TestCase):
    def use(self, show):
        self.fake = FakeSystemctl(show)
        self._run, timer.run = timer.run, self.fake
        self.addCleanup(setattr, timer, "run", self._run)
        self.result = []
        return self.fake

    def test_parse(self):
        st = timer.parse_show(SHOW_ON)
        self.assertTrue(st.installed and st.enabled and st.active)
        self.assertEqual(st.next_run.to_unix(), 1765652400)
        self.assertEqual(timer.parse_show(SHOW_ON.replace("1765652400", "1765652400000000")).next_run.to_unix(),
                         1765652400)
        st = timer.parse_show(SHOW_MISSING)
        self.assertFalse(st.installed)
        self.assertIsNone(st.next_run)

    def test_turning_on_enables(self):
        self.use(SHOW_OFF)
        timer.sync(True, self.result.append)
        self.assertEqual(self.fake.calls, ["show", "enable", "show"])
        self.assertTrue(self.result[0].enabled)

    def test_turning_off_disables(self):
        self.use(SHOW_ON)
        timer.sync(False, self.result.append)
        self.assertEqual(self.fake.calls, ["show", "disable", "show"])
        self.assertFalse(self.result[0].active)

    def test_no_change_when_in_line(self):
        self.use(SHOW_OFF)
        timer.sync(False, self.result.append)
        self.assertEqual(self.fake.calls, ["show"])

    def test_unit_just_installed_needs_reload(self):
        fake = self.use(SHOW_MISSING)
        fake.installed_now = True
        timer.sync(True, self.result.append)
        self.assertEqual(fake.calls, ["show", "daemon-reload", "show", "enable", "show"])
        self.assertTrue(self.result[0].enabled)

    def test_not_installed_is_reported_once(self):
        self.use(SHOW_MISSING)
        timer.sync(True, self.result.append)
        self.assertEqual(self.fake.calls, ["show", "daemon-reload", "show"])
        self.assertFalse(self.result[0].installed)


if __name__ == "__main__":
    unittest.main()
