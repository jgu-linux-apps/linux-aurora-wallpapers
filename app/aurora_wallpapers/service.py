"""What the actions do: set, next, previous, change-now, scheduled-check. No GTK here.

The history is an append-only list; a cursor (kept in the library's meta table) marks the entry that
is on the desktop. previous/next move the cursor without adding entries; any other change appends a
new entry and moves the cursor to it. The result of every action is written to state.json.
"""
import os
import random

from . import schedule, timeutil
from .state import StateStore

RECENT_AVOID = 5     # change-now avoids the last few wallpapers when the library is big enough


class Service:
    def __init__(self, library, store: StateStore, background, settings, clock=timeutil.now, rng=None):
        self.lib = library
        self.store = store
        self.bg = background
        self.settings = settings
        self.clock = clock
        self.rng = rng or random.Random()
        self.listeners = []
        # optional: wallpaper state dict -> path of a small JPEG of it (for the panel menu), or None
        self.thumbnailer = None

    # ---- public actions ---------------------------------------------------------------------
    def set(self, wid, set_by="manual"):
        wp = self.lib.get(wid)
        if wp is None:
            return self._fail("unknown-id", f"No wallpaper with id {wid!r} in the library")
        return self._apply(wp, set_by, record=True)

    def next(self):
        hist = self.lib.history()
        pos = self._cursor_index(hist)
        if pos is not None and pos + 1 < len(hist):
            seq, wid, *_ = hist[pos + 1]
            return self._apply_from_history(seq, wid, "next")
        return self.change_now(set_by="next")

    def previous(self):
        hist = self.lib.history()
        pos = self._cursor_index(hist)
        if pos is None or pos == 0:
            self._publish()
            return False
        seq, wid, *_ = hist[pos - 1]
        return self._apply_from_history(seq, wid, "previous")

    def change_now(self, set_by="change-now"):
        # 0.0.2: no photo sources yet, so a new photo comes from the local library (the same fallback
        # the protocol prescribes when the sources fail).
        current = self.current_id()
        pool = [w for w in self.lib.all() if w.id != current and os.path.exists(w.file)]
        if not pool:
            return self._fail("library-empty", "There is no other photo in the library")
        last_used = self.lib.last_used()
        never = [w for w in pool if w.id not in last_used]
        if never:
            choice = self.rng.choice(never)
        else:
            pool.sort(key=lambda w: last_used[w.id])          # least recently used first
            keep = max(1, len(pool) - RECENT_AVOID) if len(pool) > RECENT_AVOID else max(1, len(pool) // 2)
            choice = self.rng.choice(pool[:keep])
        return self._apply(choice, set_by, record=True)

    def scheduled_begin(self):
        """First half of scheduled-check: decide; when due, record the attempt and return "due"."""
        state = self.store.load()
        now = self.clock()
        failures = int(self.lib.meta("scheduled_failures", "0") or 0)
        change, reason = schedule.decide(
            now,
            enabled=self.settings.get_boolean("auto-change-enabled"),
            change_time=self.settings.get_string("change-time"),
            satisfies_manual=self.settings.get_boolean("manual-change-satisfies-schedule"),
            current=state["current"],
            last_scheduled_success=timeutil.parse(self.lib.meta("last_scheduled_success")),
            last_scheduled_attempt=timeutil.parse(self.lib.meta("last_scheduled_attempt")),
            failures=failures)
        if change:
            self.lib.set_meta("last_scheduled_attempt", timeutil.iso(now))
        self._record_check(now, reason)
        return reason

    def _record_check(self, at, result):
        # kept in the library database, not in state.json: an idle check must not rewrite state.json
        self.lib.set_meta("last_check_at", timeutil.iso(at))
        self.lib.set_meta("last_check_result", result)

    def last_check(self):
        """(when, result, retry_at) of the last scheduled-check, or None if it never ran.

        result: disabled, done-today, manual-counts, backoff, due (still running), changed, failed.
        retry_at: when a failed change is tried again (backoff), else None."""
        at = timeutil.parse(self.lib.meta("last_check_at"))
        if at is None:
            return None
        result = self.lib.meta("last_check_result", "")
        retry = None
        if result in ("failed", "backoff"):
            failures = int(self.lib.meta("scheduled_failures", "0") or 0)
            attempt = timeutil.parse(self.lib.meta("last_scheduled_attempt"))
            if attempt is not None and failures:
                retry = attempt + schedule.backoff(failures)
        return at, result, retry

    def scheduled_end(self, ok):
        """Second half: record the result of the change made for a "due" check."""
        failures = int(self.lib.meta("scheduled_failures", "0") or 0)
        self.lib.set_meta("scheduled_failures", 0 if ok else failures + 1)
        if ok:
            self.lib.set_meta("last_scheduled_success", timeutil.iso(self.clock()))
        self._publish(keep_error=not ok)
        result = "changed" if ok else "failed"
        self._record_check(timeutil.parse(self.lib.meta("last_check_at")) or self.clock(), result)
        return result

    def scheduled_check(self):
        """Blocking variant that uses the local library only (tests, and the offline fallback)."""
        reason = self.scheduled_begin()
        if reason != "due":
            return reason
        return self.scheduled_end(self.change_now(set_by="scheduled"))

    def refresh_state(self):
        """Rewrite state.json after the library changed outside an action (e.g. photos trimmed)."""
        self._publish(keep_error=True)

    def fail(self, code, message):
        return self._fail(code, message)

    def remove(self, wid):
        if wid == self.current_id():
            return False
        ok = self.lib.remove(wid)
        self._publish()
        return ok

    def set_favorite(self, wid, value):
        self.lib.set_favorite(wid, value)
        self._publish()

    # ---- state ------------------------------------------------------------------------------
    def current_id(self):
        hist = self.lib.history()
        pos = self._cursor_index(hist)
        return None if pos is None else hist[pos][1]

    def build_state(self):
        data = self.store.load()
        hist = self.lib.history()
        pos = self._cursor_index(hist)
        current = None
        if pos is not None:
            seq, wid, set_by, set_at = hist[pos]
            wp = self.lib.get(wid)
            if wp is not None:
                current = dict(wp.to_state(), set_at=self.lib.meta("cursor_set_at", set_at),
                               set_by=self.lib.meta("cursor_set_by", set_by))
        data.update(current=current, busy=False,
                    can_previous=pos is not None and pos > 0,
                    can_next=pos is not None and pos + 1 < len(hist),
                    last_success=self.lib.meta("last_success"),
                    last_scheduled_success=self.lib.meta("last_scheduled_success"),
                    last_scheduled_attempt=self.lib.meta("last_scheduled_attempt"))
        return data

    def set_busy(self, busy):
        data = self.store.load()
        data["busy"] = bool(busy)
        self.store.save(data)

    # ---- internals --------------------------------------------------------------------------
    def _cursor_index(self, hist):
        if not hist:
            return None
        try:
            cursor = int(self.lib.meta("cursor", "0"))
        except ValueError:
            cursor = 0
        for i, row in enumerate(hist):
            if row[0] == cursor:
                return i
        return len(hist) - 1        # cursor entry was removed: fall back to the newest

    def _apply_from_history(self, seq, wid, set_by):
        wp = self.lib.get(wid)
        if wp is None:
            return self._fail("unknown-id", f"No wallpaper with id {wid!r} in the library")
        return self._apply(wp, set_by, record=False, seq=seq)

    def _apply(self, wp, set_by, record, seq=None):
        if not os.path.exists(wp.file):
            return self._fail("file-missing", f"The photo file is missing: {wp.file}")
        try:
            self.bg.apply(wp.file, self.settings.get_string("picture-options"),
                          self.settings.get_boolean("apply-to-lockscreen"))
        except Exception as e:      # GSettings errors are rare but must not crash the service
            return self._fail("apply-failed", str(e))
        at = timeutil.iso(self.clock())
        if record:
            seq = self.lib.add_history(wp.id, set_by, at)
        self.lib.set_meta("cursor", seq)
        self.lib.set_meta("cursor_set_at", at)
        self.lib.set_meta("cursor_set_by", set_by)
        self.lib.set_meta("last_success", at)
        self._publish()
        return True

    def _fail(self, code, message):
        data = self.build_state()
        data["last_error"] = {"code": code, "message": message, "at": timeutil.iso(self.clock())}
        self.store.save(data)
        self._notify()
        return False

    def _publish(self, keep_error=False):
        data = self.build_state()
        if not keep_error:
            data["last_error"] = None
        if data["current"] and self.thumbnailer:
            try:
                thumb = self.thumbnailer(data["current"])
            except Exception:           # a broken file must not stop the change itself
                thumb = None
            if thumb:
                data["current"]["thumbnail"] = thumb
        self.store.save(data)
        self._notify()

    def _notify(self):
        for cb in list(self.listeners):
            cb()
