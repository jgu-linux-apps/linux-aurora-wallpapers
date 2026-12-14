import json
import os
import random
import unittest

from helpers import Clock, FakeBackground, FakeSettings, TempDirTest, make_image

from aurora_wallpapers import schedule
from aurora_wallpapers.library import Library
from aurora_wallpapers.service import Service
from aurora_wallpapers.state import StateStore


class Base(TempDirTest):
    def setUp(self):
        super().setUp()
        data = os.path.join(self.tmp, "data")
        self.lib = Library(data)
        self.store = StateStore(os.path.join(data, "state.json"))
        self.bg = FakeBackground()
        self.clock = Clock()
        self.svc = Service(self.lib, self.store, self.bg, FakeSettings(), clock=self.clock, rng=random.Random(1))
        self.ids = [self.lib.import_file(make_image(self.src, f"p{i}.png", color=(0x101010ff * (i + 1)) & 0xffffffff)).id
                    for i in range(3)]

    def tearDown(self):
        self.lib.close()
        super().tearDown()

    def state(self):
        with open(self.store.path) as f:
            return json.load(f)


class ServiceTest(Base, unittest.TestCase):
    def test_set_writes_background_and_state(self):
        self.assertTrue(self.svc.set(self.ids[0]))
        self.assertEqual(self.bg.applied[-1][0], self.lib.get(self.ids[0]).file)
        s = self.state()
        self.assertEqual(s["version"], 1)
        self.assertEqual(s["current"]["id"], self.ids[0])
        self.assertEqual(s["current"]["set_by"], "manual")
        self.assertEqual(s["last_success"], s["current"]["set_at"])
        self.assertIsNone(s["last_scheduled_success"])
        self.assertIsNone(s["last_error"])
        self.assertFalse(s["can_previous"])
        self.assertFalse(s["can_next"])

    def test_set_unknown_id_is_rejected(self):
        self.assertFalse(self.svc.set("../../etc/passwd"))
        self.assertEqual(self.bg.applied, [])
        self.assertEqual(self.state()["last_error"]["code"], "unknown-id")

    def test_previous_and_next_walk_the_history(self):
        for wid in self.ids:
            self.clock.advance(minutes=1)
            self.svc.set(wid)
        self.assertTrue(self.svc.previous())
        s = self.state()
        self.assertEqual(s["current"]["id"], self.ids[1])
        self.assertEqual(s["current"]["set_by"], "previous")
        self.assertTrue(s["can_next"])
        self.assertTrue(self.svc.previous())
        self.assertFalse(self.svc.previous(), "nothing before the first entry")
        self.assertEqual(self.state()["current"]["id"], self.ids[0])
        self.assertTrue(self.svc.next())
        self.assertEqual(self.state()["current"]["id"], self.ids[1])
        self.assertEqual(len(self.lib.history()), 3, "moving in the history adds no entries")

    def test_next_at_the_end_picks_a_new_photo(self):
        self.svc.set(self.ids[0])
        self.assertTrue(self.svc.next())
        s = self.state()
        self.assertNotEqual(s["current"]["id"], self.ids[0])
        self.assertEqual(s["current"]["set_by"], "next")
        self.assertEqual(len(self.lib.history()), 2)

    def test_change_now_prefers_unused_photos(self):
        seen = set()
        for _ in range(3):
            self.assertTrue(self.svc.change_now())
            seen.add(self.state()["current"]["id"])
        self.assertEqual(seen, set(self.ids))

    def test_change_now_with_empty_library(self):
        for wid in self.ids:
            self.lib.remove(wid)
        self.assertFalse(self.svc.change_now())
        self.assertEqual(self.state()["last_error"]["code"], "library-empty")

    def test_missing_file_is_reported(self):
        os.remove(self.lib.get(self.ids[0]).file)
        self.assertFalse(self.svc.set(self.ids[0]))
        self.assertEqual(self.state()["last_error"]["code"], "file-missing")

    def test_apply_failure_is_reported_and_cleared(self):
        self.bg.fail = True
        self.assertFalse(self.svc.set(self.ids[0]))
        self.assertEqual(self.state()["last_error"]["code"], "apply-failed")
        self.bg.fail = False
        self.assertTrue(self.svc.set(self.ids[0]))
        self.assertIsNone(self.state()["last_error"])

    def test_current_cannot_be_removed(self):
        self.svc.set(self.ids[0])
        self.assertFalse(self.svc.remove(self.ids[0]))
        self.assertIsNotNone(self.lib.get(self.ids[0]))

    def test_state_matches_schema_keys(self):
        here = os.path.dirname(os.path.abspath(__file__))
        with open(os.path.join(here, "..", "..", "shared", "state.schema.json")) as f:
            schema = json.load(f)
        self.svc.set(self.ids[0])
        s = self.state()
        self.assertEqual(set(schema["required"]), set(s))
        cur_schema = schema["properties"]["current"]["oneOf"][1]
        self.assertEqual(set(cur_schema["required"]), set(s["current"]))
        self.assertIn(s["current"]["set_by"], cur_schema["properties"]["set_by"]["enum"])


class ThumbnailTest(Base, unittest.TestCase):
    def test_state_names_the_thumbnail(self):
        self.svc.thumbnailer = lambda cur: f"/thumbs/{cur['id']}.jpg"
        self.svc.set(self.ids[0])
        self.assertEqual(self.state()["current"]["thumbnail"], f"/thumbs/{self.ids[0]}.jpg")

    def test_a_failing_thumbnail_does_not_stop_the_change(self):
        def boom(cur):
            raise OSError("broken")
        self.svc.thumbnailer = boom
        self.svc.set(self.ids[0])
        cur = self.state()["current"]
        self.assertEqual(cur["id"], self.ids[0])
        self.assertNotIn("thumbnail", cur)


class ScheduledCheckTest(Base, unittest.TestCase):
    """scheduled-check on top of the service; schedule.decide itself is tested in test_schedule."""

    def test_disabled_does_nothing(self):
        self.svc.settings = FakeSettings(auto_change_enabled=False)
        self.assertEqual(self.svc.scheduled_check(), "disabled")
        self.assertEqual(self.bg.applied, [])

    def test_changes_once_a_day(self):
        self.assertEqual(self.svc.scheduled_check(), "changed")      # 09:00, change time 08:00
        s = self.state()
        self.assertEqual(s["current"]["set_by"], "scheduled")
        self.assertIsNotNone(s["last_scheduled_success"])
        self.assertIsNotNone(s["last_scheduled_attempt"])
        self.clock.advance(hours=1)
        self.assertEqual(self.svc.scheduled_check(), "done-today")
        self.clock.advance(days=1)
        self.assertEqual(self.svc.scheduled_check(), "changed")

    def test_last_check_is_recorded(self):
        self.assertIsNone(self.svc.last_check())
        self.svc.scheduled_check()
        at, result, retry = self.svc.last_check()
        self.assertEqual((result, retry), ("changed", None))
        self.assertEqual(at, self.clock())
        self.clock.advance(hours=1)
        self.svc.scheduled_check()
        self.assertEqual(self.svc.last_check()[1], "done-today")

    def test_failed_check_tells_when_it_retries(self):
        for wid in self.ids:
            self.lib.remove(wid)                                     # nothing to change to
        self.assertEqual(self.svc.scheduled_check(), "failed")
        _at, result, retry = self.svc.last_check()
        self.assertEqual(result, "failed")
        self.assertEqual(retry, self.clock() + schedule.backoff(1))

    def test_manual_change_after_the_moment_counts(self):
        self.svc.set(self.ids[0])                                    # manual at 09:00, after 08:00
        self.clock.advance(minutes=10)
        self.assertEqual(self.svc.scheduled_check(), "manual-counts")

    def test_manual_change_can_be_ignored(self):
        self.svc.settings = FakeSettings(manual_change_satisfies_schedule=False)
        self.svc.set(self.ids[0])
        self.clock.advance(minutes=10)
        self.assertEqual(self.svc.scheduled_check(), "changed")

    def test_failure_backs_off_then_retries(self):
        self.bg.fail = True
        self.assertEqual(self.svc.scheduled_check(), "failed")
        self.assertEqual(self.state()["last_error"]["code"], "apply-failed")
        self.clock.advance(minutes=30)
        self.assertEqual(self.svc.scheduled_check(), "backoff")
        self.bg.fail = False
        self.clock.advance(minutes=30)
        self.assertEqual(self.svc.scheduled_check(), "changed")
        self.assertIsNone(self.state()["last_error"])


if __name__ == "__main__":
    unittest.main()
