"""Providers parse recorded API answers (tests/app/fixtures, trimmed real responses). No network."""
import json
import os
import random
import unittest
from unittest import mock

import helpers  # noqa: F401  (sets sys.path)

from aurora_wallpapers import fetcher, net
from aurora_wallpapers.providers import active_order, bing, nasa, wikimedia
from aurora_wallpapers.providers.base import Candidate, plain, suitable

FX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")


def fixture(name):
    with open(os.path.join(FX, name)) as f:
        return json.load(f)


class WikimediaTest(unittest.TestCase):
    def test_featured_parse(self):
        items = wikimedia.parse_pages(fixture("wikimedia_featured.json"))
        self.assertGreaterEqual(len(items), 3)
        for c in items:
            self.assertEqual(c.provider, "wikimedia")
            self.assertTrue(c.ref.startswith("File:"))
            self.assertTrue(c.license, "every Commons file carries its own license")
            self.assertNotIn("<", c.author, "author is plain text")
            self.assertNotIn("QS:", c.title)
            self.assertLessEqual(c.width, wikimedia.FULL_MAX)
            self.assertIn("/960px-", c.thumb_url)
            if c.extra["original_width"] > wikimedia.FULL_MAX:
                self.assertIn("/3840px-", c.full_url)
                self.assertEqual(c.width, 3840)

    def test_potd(self):
        name = wikimedia.parse_potd_filename(fixture("wikimedia_potd_template.json"))
        self.assertTrue(name.startswith("File:") and name.endswith(".jpg"))
        self.assertNotIn("<!--", name)
        files = wikimedia.parse_pages(fixture("wikimedia_potd_file.json"))
        self.assertEqual(files[0].ref, name)

    def test_potd_missing(self):
        self.assertIsNone(wikimedia.parse_potd_filename({"query": {"pages": [{"missing": True}]}}))

    def test_search_asks_server_for_big_files(self):
        q = wikimedia.search_params("aurora")["gsrsearch"]
        self.assertIn("filew:>1919", q)
        self.assertIn("fileh:>1079", q)


class NasaTest(unittest.TestCase):
    def test_search_parse_skips_small_items(self):
        data = fixture("nasa_search.json")
        items = nasa.parse_search(data)
        self.assertTrue(items)
        for c in items:
            self.assertIn("~orig.", c.full_url)
            self.assertFalse(c.size_exact)
            self.assertEqual(c.license_url, nasa.LICENSE_URL)
        raw = len(data["collection"]["items"])
        self.assertLessEqual(len(items), raw)

    def test_metadata_gives_exact_size(self):
        c = nasa.parse_search(fixture("nasa_search.json"))[0]
        nasa.apply_metadata(c, {"File:ImageWidth": 9725, "File:ImageHeight": 4862, "XMP:Credit": "NASA/JPL-Caltech"})
        self.assertEqual((c.width, c.height, c.size_exact), (9725, 4862, True))
        self.assertEqual(c.credit, "NASA/JPL-Caltech")


class BingTest(unittest.TestCase):
    def setUp(self):
        self.items = bing.parse_archive(fixture("bing_archive.json"))

    def test_parse_archive(self):
        c = self.items[0]
        self.assertEqual(c.provider, "bing")
        self.assertEqual(c.ref, "OHR.FourGait_ROW7180202384")
        self.assertEqual(c.title, "Icelandic horses at sunset")
        self.assertEqual(c.author, "Jude Limage/Getty Images")
        self.assertEqual(c.date, "2026-12-13")
        self.assertTrue(c.full_url.endswith("OHR.FourGait_ROW7180202384_UHD.jpg"))
        self.assertTrue(suitable(c, 3840, 2160))
        self.assertEqual(c.license, bing.LICENSE)

    def test_not_a_wallpaper_is_skipped(self):
        data = {"images": [dict(fixture("bing_archive.json")["images"][0], wp=False)]}
        self.assertEqual(bing.parse_archive(data), [])

    def test_copyright_without_credit(self):
        self.assertEqual(bing.split_copyright("Just a title"), ("Just a title", ""))

    def test_two_calls_give_two_weeks_without_repeats(self):
        page = fixture("bing_archive.json")
        with mock.patch.object(net, "get_json", return_value=page):
            items = bing.archive(15)
        self.assertEqual(len(items), len({c.key for c in items}))

    def test_off_by_default_and_last_in_order(self):
        class S:
            def __init__(self, on):
                self.on = on

            def get_strv(self, key):
                return ["nasa", "wikimedia", "openverse"]       # an old, removed source is ignored

            def get_boolean(self, key):
                return self.on
        self.assertEqual(active_order(S(False)), ["nasa", "wikimedia"])
        self.assertEqual(active_order(S(True)), ["nasa", "wikimedia", "bing"])


class SuitableTest(unittest.TestCase):
    def cand(self, w, h):
        return Candidate(provider="x", ref="r", title="t", width=w, height=h)

    def test_rules(self):
        self.assertTrue(suitable(self.cand(3840, 2160), 1920, 1080))
        self.assertFalse(suitable(self.cand(2000, 3000), 1920, 1080), "portrait is not offered for landscape screens")
        self.assertTrue(suitable(self.cand(2000, 3000), 1920, 1080, "any"), "2000×1125 stays visible after cropping")
        self.assertFalse(suitable(self.cand(1600, 900), 1920, 1080))
        self.assertTrue(suitable(self.cand(5580, 1535), 1920, 1080), "panorama: 2729×1535 stays visible")
        self.assertFalse(suitable(self.cand(3840, 2160), 1920, 1080, "panorama"))

    def test_lower_bound_sizes(self):
        c = self.cand(1920, 509)
        c.size_exact = False
        self.assertTrue(suitable(c, 1920, 1080), "a capped rendition is judged after the exact size is known")
        c.size_exact = True
        self.assertFalse(suitable(c, 1920, 1080))

    def test_screen_not_exactly_16_9(self):
        from aurora_wallpapers.imageinfo import screen_shape
        self.assertEqual(screen_shape(1366, 768), (16, 9))
        self.assertEqual(screen_shape(1920, 1200), (16, 10))
        self.assertEqual(screen_shape(1000, 333), (1000, 333))
        self.assertTrue(suitable(self.cand(1920, 1277), 1920, 1080, "landscape", screen_shape(1366, 768)))

    def test_plain(self):
        self.assertEqual(plain('<a href="x">Jane&nbsp;Doe</a>\n (talk)'), "Jane Doe (talk)")


class EverythingTest(unittest.TestCase):
    def test_interleave_and_skip_failed_topic(self):
        from aurora_wallpapers.providers.base import everything

        def fetch(t, n):
            if t == "bad":
                raise net.NetError("HTTP 503", status=503)
            return [Candidate(provider="x", ref=f"{t}{i}", title="") for i in range(n)] + \
                [Candidate(provider="x", ref="shared", title="")]
        got = [c.ref for c in everything(fetch, ["a", "bad", "b"], 2)]
        self.assertEqual(got, ["a0", "b0", "a1", "b1", "shared"])

    def test_all_failing_raises(self):
        from aurora_wallpapers.providers.base import everything
        with self.assertRaises(net.NetError):
            everything(lambda t, n: (_ for _ in ()).throw(net.NetError("x")), ["a"], 2)


class FetcherTest(unittest.TestCase):
    def setUp(self):
        self.wm = wikimedia.parse_pages(fixture("wikimedia_featured.json"))

    def test_skips_known_and_unsuitable(self):
        known = {self.wm[0].key}
        with mock.patch.object(wikimedia, "potd", return_value=self.wm[0]), \
             mock.patch.object(wikimedia, "featured_mix", return_value=list(self.wm)):
            c = fetcher.pick_new(["wikimedia"], known, 1920, 1080, random.Random(3))
        self.assertNotIn(c.key, known)
        self.assertTrue(suitable(c, 1920, 1080))

    def test_falls_through_to_next_source(self):
        n = nasa.parse_search(fixture("nasa_search.json"))
        with mock.patch.object(wikimedia, "potd", side_effect=net.NetError("HTTP 503", status=503)), \
             mock.patch.object(nasa, "topic", return_value=list(n)), \
             mock.patch.object(nasa, "refine", side_effect=lambda c: c):
            c = fetcher.pick_new(["wikimedia", "nasa"], set(), 1920, 1080, random.Random(1))
        self.assertEqual(c.provider, "nasa")

    def test_all_sources_down_raises_network_error(self):
        with mock.patch.object(wikimedia, "potd", side_effect=net.NetError("offline", offline=True)):
            with self.assertRaises(net.NetError):
                fetcher.pick_new(["wikimedia"], set(), 1920, 1080)

    def test_bing_today_first(self):
        items = bing.parse_archive(fixture("bing_archive.json"))
        with mock.patch.object(bing, "archive", return_value=list(items)):
            c = fetcher.pick_new(["bing"], set(), 1920, 1080, random.Random(5))
        self.assertEqual(c.key, items[0].key)

    def test_nothing_new(self):
        known = {c.key for c in self.wm}
        with mock.patch.object(wikimedia, "potd", return_value=None), \
             mock.patch.object(wikimedia, "featured_mix", return_value=list(self.wm)):
            with self.assertRaises(fetcher.NothingFound):
                fetcher.pick_new(["wikimedia"], known, 1920, 1080)


if __name__ == "__main__":
    unittest.main()
