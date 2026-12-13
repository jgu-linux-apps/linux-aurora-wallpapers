import os
import sys
import tempfile
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "app"))

import gi  # noqa: E402

gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf  # noqa: E402


def make_image(folder, name, width=64, height=36, color=0x3366ccff, fmt="png"):
    pb = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, True, 8, width, height)
    pb.fill(color)
    path = os.path.join(folder, name)
    pb.savev(path, fmt, [], [])
    return path


class FakeBackground:
    def __init__(self):
        self.applied = []
        self.fail = False

    def apply(self, path, picture_options="zoom", lockscreen=True):
        if self.fail:
            raise RuntimeError("boom")
        self.applied.append((path, picture_options, lockscreen))


class FakeSettings:
    def __init__(self, **values):
        self.values = {"picture-options": "zoom", "apply-to-lockscreen": True, "auto-change-enabled": True,
                       "change-time": "08:00", "manual-change-satisfies-schedule": True}
        self.values.update({k.replace("_", "-"): v for k, v in values.items()})

    def get_boolean(self, key):
        return bool(self.values[key])

    def get_string(self, key):
        return str(self.values[key])

    def get_uint(self, key):
        return int(self.values[key])


class Clock:
    def __init__(self, start=None):
        self.t = start or datetime(2026, 12, 13, 9, 0).astimezone()

    def __call__(self):
        return self.t

    def advance(self, **kw):
        self.t = self.t + timedelta(**kw)


class TempDirTest:
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = self._tmp.name
        self.src = os.path.join(self.tmp, "src")
        os.makedirs(self.src)

    def tearDown(self):
        self._tmp.cleanup()
