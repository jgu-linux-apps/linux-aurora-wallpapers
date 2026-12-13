import os
import unittest

from helpers import TempDirTest, make_image

from aurora_wallpapers import imageinfo
from aurora_wallpapers.library import ImportError_, Library, title_from_name


class LibraryTest(TempDirTest, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.lib = Library(os.path.join(self.tmp, "data"))

    def tearDown(self):
        self.lib.close()
        super().tearDown()

    def test_import_copies_and_reads_size(self):
        src = make_image(self.src, "Fjord_at-dawn.png", 80, 45)
        wp = self.lib.import_file(src)
        self.assertRegex(wp.id, r"^[0-9a-f]{16}$")
        self.assertEqual((wp.width, wp.height), (80, 45))
        self.assertEqual(wp.title, "Fjord at dawn")
        self.assertTrue(wp.file.startswith(self.lib.files))
        self.assertTrue(os.path.exists(wp.file))
        self.assertTrue(os.path.exists(src), "the original must stay where it was")

    def test_same_file_twice_is_one_entry(self):
        src = make_image(self.src, "a.png")
        a = self.lib.import_file(src)
        b = self.lib.import_file(src)
        self.assertEqual(a.id, b.id)
        self.assertEqual(self.lib.count(), 1)

    def test_rejects_non_image(self):
        bad = os.path.join(self.src, "notes.png")
        with open(bad, "w") as f:
            f.write("not a picture")
        with self.assertRaises(ImportError_):
            self.lib.import_file(bad)
        self.assertEqual(self.lib.count(), 0)

    def test_favorites_and_remove(self):
        a = self.lib.import_file(make_image(self.src, "a.png", color=0xff0000ff))
        b = self.lib.import_file(make_image(self.src, "b.png", color=0x00ff00ff))
        self.lib.set_favorite(a.id, True)
        self.assertEqual([w.id for w in self.lib.all(favorites_only=True)], [a.id])
        self.lib.add_history(b.id, "manual", "2026-12-13T09:00:00+01:00")
        self.assertTrue(self.lib.remove(b.id))
        self.assertFalse(os.path.exists(b.file))
        self.assertEqual(self.lib.history(), [])
        self.assertIsNone(self.lib.get(b.id))

    def test_get_rejects_non_string(self):
        self.assertIsNone(self.lib.get(None))
        self.assertIsNone(self.lib.get(42))

    def test_title_from_name(self):
        self.assertEqual(title_from_name("/x/Aurora__over-Lofoten.jpg"), "Aurora over Lofoten")


class ImageInfoTest(unittest.TestCase):
    def test_visible_size_wide_photo(self):
        self.assertEqual(imageinfo.visible_size(4401, 2182), (3879, 2182))

    def test_visible_size_tall_photo(self):
        self.assertEqual(imageinfo.visible_size(3000, 4000), (3000, 1688))

    def test_sharpness_uses_visible_part(self):
        self.assertTrue(imageinfo.is_sharp_enough(3840, 2160, 1920, 1080))
        self.assertFalse(imageinfo.is_sharp_enough(1920, 2400, 1920, 1080 + 1))   # crop keeps 1920×1080
        self.assertFalse(imageinfo.is_sharp_enough(1600, 900, 1920, 1080))


if __name__ == "__main__":
    unittest.main()
