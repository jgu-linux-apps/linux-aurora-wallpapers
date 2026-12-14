"""Decoded pictures kept in memory, limited by their size, not their number.

A decoded texture takes width × height × 4 bytes: a 560 px grid thumbnail about 0.8 MB, a large
Wikimedia preview several MB. Counting entries let the app grow past half a gigabyte while browsing;
counting bytes keeps it flat. A widget on screen still holds its own reference, so dropping an entry
here never blanks a picture that is shown, it only means it is decoded again when it comes back.
"""
from collections import OrderedDict

LIMIT = 96 * 1024 * 1024


def texture_bytes(tex):
    return max(1, tex.get_width() * tex.get_height() * 4)


class TextureCache:
    def __init__(self, limit=LIMIT, size=texture_bytes):
        self.limit = limit
        self._size = size
        self._items = OrderedDict()
        self.bytes = 0

    def __contains__(self, key):
        return key in self._items

    def __len__(self):
        return len(self._items)

    def get(self, key):
        tex = self._items.get(key)
        if tex is not None:
            self._items.move_to_end(key)
        return tex

    def put(self, key, tex):
        self.pop(key)
        self._items[key] = tex
        self.bytes += self._size(tex)
        # the newest entry stays even when it alone is over the limit
        while self.bytes > self.limit and len(self._items) > 1:
            _k, old = self._items.popitem(last=False)
            self.bytes -= self._size(old)

    def pop(self, key):
        tex = self._items.pop(key, None)
        if tex is not None:
            self.bytes -= self._size(tex)
        return tex

    def clear(self):
        self._items.clear()
        self.bytes = 0
