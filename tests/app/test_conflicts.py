import unittest
from unittest import mock

import helpers  # noqa: F401  (sets sys.path)

from aurora_wallpapers import background


class FakeShellSettings:
    def __init__(self, enabled, disabled_all=False):
        self.enabled, self.disabled_all = enabled, disabled_all

    def get_strv(self, key):
        return list(self.enabled)

    def get_boolean(self, key):
        return self.disabled_all


class ConflictTest(unittest.TestCase):
    def conflicts(self, enabled, running):
        with mock.patch.object(background, "_schema_has_key", return_value=True), \
             mock.patch.object(background.Gio.Settings, "new", return_value=FakeShellSettings(enabled)), \
             mock.patch.object(background, "_running_extensions", return_value=running):
            return [uuid for uuid, _name in background.conflicting_extensions()]

    def test_running_wallpaper_extension_is_reported(self):
        self.assertEqual(self.conflicts(["randomwallpaper@iflow.space"], {"randomwallpaper@iflow.space"}),
                         ["randomwallpaper@iflow.space"])

    def test_enabled_but_removed_extension_is_not_reported(self):
        # left in enabled-extensions after it was uninstalled: the Shell does not run it
        self.assertEqual(self.conflicts(["randomwallpaper@iflow.space"], set()), [])

    def test_own_extension_is_never_a_conflict(self):
        self.assertEqual(self.conflicts(["aurora-wallpapers@jgu"], {"aurora-wallpapers@jgu"}), [])

    def test_without_an_answer_from_the_shell_nothing_is_reported(self):
        self.assertEqual(self.conflicts(["randomwallpaper@iflow.space"], None), [])

    def test_enabled_but_not_active_is_not_reported(self):
        # e.g. turned off by an error or by a Shell version mismatch: ListExtensions says state != ACTIVE
        self.assertEqual(self.conflicts(["a-wallpaper@x", "b-wallpaper@x"], {"b-wallpaper@x"}), ["b-wallpaper@x"])


class OutsideChangeTest(unittest.TestCase):
    def test_same_file_with_spaces(self):
        self.assertFalse(background.changed_outside("/home/u/a b/x.jpg", "file:///home/u/a%20b/x.jpg"))

    def test_other_picture(self):
        self.assertTrue(background.changed_outside("/home/u/x.jpg", "file:///usr/share/backgrounds/y.jpg"))

    def test_nothing_set_yet(self):
        self.assertFalse(background.changed_outside(None, "file:///usr/share/backgrounds/y.jpg"))


if __name__ == "__main__":
    unittest.main()
