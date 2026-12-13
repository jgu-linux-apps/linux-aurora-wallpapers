import os
import time
import unittest
from datetime import datetime, timedelta

import helpers  # noqa: F401  (sets sys.path)

from aurora_wallpapers import schedule


def local(*args):
    return datetime(*args).astimezone()


class ScheduleTest(unittest.TestCase):
    def decide(self, now, **kw):
        args = dict(enabled=True, change_time="08:00", satisfies_manual=True, current=None,
                    last_scheduled_success=None, last_scheduled_attempt=None, failures=0)
        args.update(kw)
        return schedule.decide(now, **args)

    def test_last_moment_today_or_yesterday(self):
        self.assertEqual(schedule.last_scheduled_moment(local(2026, 12, 13, 11, 30), "08:00"), local(2026, 12, 13, 8, 0))
        self.assertEqual(schedule.last_scheduled_moment(local(2026, 12, 13, 7, 0), "08:00"), local(2026, 12, 12, 8, 0))
        self.assertEqual(schedule.last_scheduled_moment(local(2026, 12, 13, 8, 0), "08:00"), local(2026, 12, 13, 8, 0))

    def test_bad_time_falls_back_to_8(self):
        self.assertEqual(schedule.parse_hhmm("25:99"), (8, 0))
        self.assertEqual(schedule.parse_hhmm(None), (8, 0))
        self.assertEqual(schedule.parse_hhmm("06:45"), (6, 45))

    def test_late_start_catches_up(self):
        # computer switched on at 11:30, change time 08:00, last change yesterday
        self.assertEqual(self.decide(local(2026, 12, 13, 11, 30), last_scheduled_success=local(2026, 12, 12, 8, 5)),
                         (True, "due"))

    def test_before_the_time_with_yesterday_done(self):
        self.assertEqual(self.decide(local(2026, 12, 13, 7, 0), last_scheduled_success=local(2026, 12, 12, 8, 5)),
                         (False, "done-today"))

    def test_before_the_time_with_yesterday_missed(self):
        self.assertEqual(self.decide(local(2026, 12, 13, 7, 0), last_scheduled_success=local(2026, 12, 11, 8, 5)),
                         (True, "due"))

    def test_manual_before_the_moment_does_not_block(self):
        cur = {"set_by": "manual", "set_at": local(2026, 12, 13, 7, 30).isoformat()}
        self.assertEqual(self.decide(local(2026, 12, 13, 8, 10), current=cur), (True, "due"))

    def test_manual_after_the_moment_counts(self):
        cur = {"set_by": "next", "set_at": local(2026, 12, 13, 9, 0).isoformat()}
        self.assertEqual(self.decide(local(2026, 12, 13, 9, 5), current=cur), (False, "manual-counts"))

    def test_backoff_grows_and_caps(self):
        self.assertEqual(schedule.backoff(0), timedelta(0))
        self.assertEqual(schedule.backoff(1), timedelta(minutes=50))
        self.assertEqual(schedule.backoff(2), timedelta(minutes=100))
        self.assertEqual(schedule.backoff(10), timedelta(hours=6))

    @unittest.skipUnless(hasattr(time, "tzset"), "needs tzset")
    def test_daylight_saving_keeps_wall_clock_time(self):
        old = os.environ.get("TZ")
        os.environ["TZ"] = "Europe/Warsaw"
        time.tzset()
        try:
            # 2027-03-28: clocks jump from 02:00 to 03:00 in Warsaw
            now = datetime(2027, 3, 28, 7, 0).astimezone()
            moment = schedule.last_scheduled_moment(now, "08:00")
            self.assertEqual((moment.day, moment.hour, moment.minute), (27, 8, 0))
            self.assertEqual(moment.utcoffset(), timedelta(hours=1))
            self.assertEqual(now.utcoffset(), timedelta(hours=2))
        finally:
            if old is None:
                os.environ.pop("TZ", None)
            else:
                os.environ["TZ"] = old
            time.tzset()



class NextMomentTest(unittest.TestCase):
    def test_today_or_tomorrow(self):
        from datetime import datetime
        now = datetime(2026, 12, 13, 7, 0).astimezone()
        self.assertEqual(schedule.next_scheduled_moment(now, "08:00").hour, 8)
        self.assertEqual(schedule.next_scheduled_moment(now, "08:00").day, 13)
        self.assertEqual(schedule.next_scheduled_moment(now, "06:00").day, 14)

if __name__ == "__main__":
    unittest.main()
