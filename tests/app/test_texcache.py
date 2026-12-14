"""The in-memory picture cache stays under its size limit."""
import unittest

import helpers  # noqa: F401  (sets sys.path)

from aurora_wallpapers.texcache import TextureCache


class Tex:
    def __init__(self, w, h):
        self.w, self.h = w, h

    def get_width(self):
        return self.w

    def get_height(self):
        return self.h


class TextureCacheTest(unittest.TestCase):
    def test_limited_by_bytes_not_count(self):
        c = TextureCache(limit=10 * 1000 * 4)        # room for ten 1000-pixel pictures
        for i in range(30):
            c.put(i, Tex(100, 10))
        self.assertEqual(len(c), 10)
        self.assertLessEqual(c.bytes, c.limit)
        self.assertNotIn(0, c)                        # the oldest went first
        self.assertIn(29, c)

    def test_recently_used_stays(self):
        c = TextureCache(limit=3 * 4)
        for k in "abc":
            c.put(k, Tex(1, 1))
        c.get("a")                                    # used: now the newest
        c.put("d", Tex(1, 1))
        self.assertIn("a", c)
        self.assertNotIn("b", c)

    def test_one_large_picture_is_kept(self):
        c = TextureCache(limit=4)
        c.put("big", Tex(100, 100))
        self.assertIn("big", c)
        c.put("next", Tex(1, 1))
        self.assertNotIn("big", c)

    def test_replace_and_pop_keep_the_count_right(self):
        c = TextureCache(limit=1000)
        c.put("a", Tex(10, 10))
        c.put("a", Tex(5, 5))
        self.assertEqual(c.bytes, 100)
        c.pop("a")
        c.pop("missing")
        self.assertEqual(c.bytes, 0)
        self.assertEqual(len(c), 0)


if __name__ == "__main__":
    unittest.main()
