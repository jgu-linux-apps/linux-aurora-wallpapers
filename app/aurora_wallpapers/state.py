"""state.json: the snapshot the GNOME Shell extension reads (see shared/protocol.md, section 3).

Written atomically: a temporary file in the same folder, flushed to disk, then renamed over the old
one, so a reader never sees half a file.
"""
import json
import os

VERSION = 1
FIELDS = ("last_success", "last_scheduled_success", "last_scheduled_attempt")


def empty():
    return {"version": VERSION, "busy": False, "current": None, "can_previous": False, "can_next": False,
            "last_success": None, "last_scheduled_success": None, "last_scheduled_attempt": None,
            "last_error": None}


class StateStore:
    def __init__(self, path):
        self.path = path

    def load(self):
        data = empty()
        try:
            with open(self.path, encoding="utf-8") as f:
                stored = json.load(f)
        except (OSError, ValueError):
            return data
        if isinstance(stored, dict) and stored.get("version") == VERSION:
            data.update({k: stored[k] for k in data if k in stored})
        return data

    def save(self, data):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.path)
