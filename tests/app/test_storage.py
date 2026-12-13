"""Download robustness (local HTTP server, real libsoup), the cache folder and the library size limit."""
import http.server
import json
import os
import threading
import time
import unittest

from helpers import TempDirTest, make_image

from aurora_wallpapers import cache, net
from aurora_wallpapers.library import Library

PHOTO = bytes(range(256)) * 4096          # 1 MiB of test data


class Handler(http.server.BaseHTTPRequestHandler):
    calls = []
    script = {}           # path -> list of actions consumed one by one

    def log_message(self, *_a):
        pass

    def do_GET(self):
        Handler.calls.append((self.path, self.headers.get("Range"), self.headers.get("User-Agent")))
        steps = Handler.script.get(self.path.split("?")[0], ["ok"])
        step = steps.pop(0) if len(steps) > 1 else steps[0]
        if step == "busy":
            self.send_response(503)
            self.send_header("Retry-After", "1")
            self.send_header("Content-Length", "0")
            self.end_headers()
        elif step == "json":
            body = json.dumps({"n": len(Handler.calls)}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif step == "cut":                 # promises the whole photo, sends a third
            self.send_response(200)
            self.send_header("Content-Length", str(len(PHOTO)))
            self.end_headers()
            self.wfile.write(PHOTO[: len(PHOTO) // 3])
            self.wfile.flush()
            self.connection.close()
        elif step == "ok":
            rng = self.headers.get("Range")
            start = int(rng.split("=")[1].rstrip("-")) if rng else 0
            body = PHOTO[start:]
            self.send_response(206 if rng else 200)
            if rng:
                self.send_header("Content-Range", f"bytes {start}-{len(PHOTO) - 1}/{len(PHOTO)}")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)


class NetTest(TempDirTest, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def setUp(self):
        super().setUp()
        os.environ["XDG_CACHE_HOME"] = self.tmp
        Handler.calls, Handler.script = [], {}
        self.slept = []
        self._sleep, net.sleep = net.sleep, self.slept.append

    def tearDown(self):
        net.sleep = self._sleep
        super().tearDown()

    def test_busy_server_is_retried_after_retry_after(self):
        Handler.script["/api"] = ["busy", "json"]
        self.assertEqual(net.get_json(self.base + "/api"), {"n": 2})
        self.assertEqual(self.slept, [1])
        self.assertTrue(Handler.calls[0][2].startswith("LinuxAuroraWallpapers/"))

    def test_gives_up_after_retries(self):
        Handler.script["/api"] = ["busy"]
        with self.assertRaises(net.NetError) as cm:
            net.get_json(self.base + "/api")
        self.assertEqual(cm.exception.status, 503)
        self.assertEqual(len(Handler.calls), net.RETRIES + 1)

    def test_long_retry_after_is_not_waited(self):
        self.assertIsNone(net.retry_delay(1, "3600"))
        self.assertEqual(net.retry_delay(1, "2"), 2)
        self.assertEqual(net.retry_delay(2), 4)

    def test_cut_download_is_resumed(self):
        Handler.script["/photo.jpg"] = ["cut", "ok"]
        dest = os.path.join(self.tmp, "photo.jpg")
        net.download(self.base + "/photo.jpg", dest)
        with open(dest, "rb") as f:
            self.assertEqual(f.read(), PHOTO)
        self.assertIsNone(Handler.calls[0][1])
        self.assertEqual(Handler.calls[1][1], f"bytes={len(PHOTO) // 3}-", "second try asks for the rest")
        self.assertFalse(os.path.exists(dest + ".part"))

    def test_cached_answer_and_offline_fallback(self):
        Handler.script["/api"] = ["json"]
        url = self.base + "/api"
        first = net.get_json(url, ttl=60)
        self.assertEqual(net.get_json(url, ttl=60), first, "fresh copy from the cache")
        self.assertEqual(len(Handler.calls), 1)
        p = cache._path("http", url)
        old = time.time() - 120
        os.utime(p, (old, old))
        Handler.script["/api"] = ["busy"]          # expired and the server fails: the old copy is used
        self.assertEqual(net.get_json(url, ttl=60), first)

    def test_image_cache(self):
        url = self.base + "/thumb.jpg"
        self.assertEqual(net.get_image(url), PHOTO)
        self.assertEqual(net.get_image(url), PHOTO)
        self.assertEqual(len(Handler.calls), 1)


class CacheTest(TempDirTest, unittest.TestCase):
    def setUp(self):
        super().setUp()
        os.environ["XDG_CACHE_HOME"] = self.tmp

    def test_prune_keeps_recent_previews(self):
        for i in range(5):
            cache.write("images", f"u{i}", b"x" * 1000)
            p = cache._path("images", f"u{i}")
            os.utime(p, (1000 + i, 1000 + i))
        cache.read("images", "u0", None)           # reading refreshes: u0 is now the newest
        cache.prune(limit=2500)
        left = {k for k in ("u0", "u1", "u2", "u3", "u4") if cache.read("images", k, None) is not None}
        self.assertEqual(left, {"u0", "u4"})

    def test_old_partial_downloads_go(self):
        d = os.path.join(self.tmp, "linux-aurora-wallpapers", "downloads")
        os.makedirs(d)
        old, new = os.path.join(d, "a.part"), os.path.join(d, "b.part")
        for p in (old, new):
            open(p, "wb").close()
        os.utime(old, (1, 1))
        cache.prune()
        self.assertFalse(os.path.exists(old))
        self.assertTrue(os.path.exists(new))

    def test_clear(self):
        cache.write("http", "k", b"12345")
        self.assertEqual(cache.clear(), 5)
        self.assertEqual(cache.size(), 0)


class TrimTest(TempDirTest, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.lib = Library(os.path.join(self.tmp, "lib"))
        self.ids = []
        for i in range(8):
            src = make_image(self.tmp, f"p{i}.png", 64 + i, 40)
            provider = "local" if i == 7 else "wikimedia"
            self.ids.append(self.lib.import_file(src, provider=provider, provider_ref=f"r{i}").id)
        self.size = os.path.getsize(self.lib.get(self.ids[0]).file)

    def tearDown(self):
        self.lib.close()
        super().tearDown()

    def test_limit_removes_least_recently_used_downloads(self):
        lib, ids = self.lib, self.ids
        lib.set_favorite(ids[0], True)
        for n, wid in enumerate([ids[1], ids[2], ids[3], ids[4], ids[5], ids[6]]):
            lib.add_history(wid, "manual", f"2026-12-0{n + 1}T08:00:00+01:00")
        removed = lib.trim(1, protect={ids[6]}, keep_recent=5)       # 1 byte: remove all it may
        self.assertEqual(removed, [ids[1]], "only the photo outside the last five, not favorite")
        self.assertIsNotNone(lib.get(ids[0]), "favorite kept")
        self.assertIsNotNone(lib.get(ids[7]), "own photo kept")

    def test_no_limit_and_under_limit(self):
        self.assertEqual(self.lib.trim(0), [])
        self.assertEqual(self.lib.trim(10 ** 9), [])

    def test_usage(self):
        down, own = self.lib.usage()
        self.assertGreater(down, own)
        self.assertGreater(own, 0)


if __name__ == "__main__":
    unittest.main()
