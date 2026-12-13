"""HTTP with libsoup 3: one session per worker thread, results delivered on the GLib main loop.

All network work runs in a small thread pool with the blocking libsoup API, so the UI never waits
and the code stays simple. The User-Agent names the app and its homepage, as the Wikimedia
User-Agent policy asks; it carries no personal data.

- Busy answers (429, 502, 503, 504) and dropped connections are retried a few times, waiting as long
  as the server's Retry-After asks (capped), so a source is never hammered.
- JSON answers and photo previews are kept in the cache folder (see cache.py); when the network is
  down, an older copy is used instead of an error.
- Wallpaper downloads go to a .part file that is resumed with a Range request after a broken
  connection, and checked against Content-Length before use.
"""
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode

import gi

gi.require_version("Soup", "3.0")
from gi.repository import Gio, GLib, Soup  # noqa: E402

from . import HOMEPAGE, VERSION, cache  # noqa: E402

USER_AGENT = f"LinuxAuroraWallpapers/{VERSION} (+{HOMEPAGE}) libsoup/3"
MAX_DOWNLOAD = 120 * 1024 * 1024
RETRY_STATUS = {429, 502, 503, 504}
RETRIES = 2
RETRY_AFTER_MAX = 30          # seconds; a longer wait means "try again later", not now
_local = threading.local()
_pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="net")
# Wikimedia asks for at most a few parallel requests per client
_host_slots = {"commons.wikimedia.org": threading.BoundedSemaphore(2),
               "upload.wikimedia.org": threading.BoundedSemaphore(2),
               "thumb.wikimedia.org": threading.BoundedSemaphore(2)}
sleep = time.sleep            # replaced in tests


class NetError(Exception):
    def __init__(self, message, status=0, offline=False):
        super().__init__(message)
        self.status = status
        self.offline = offline


def _session():
    s = getattr(_local, "session", None)
    if s is None:
        s = Soup.Session(user_agent=USER_AGENT, timeout=30, max_conns_per_host=2)
        _local.session = s
    return s


def _slot(url):
    host = GLib.Uri.parse(url, GLib.UriFlags.NONE).get_host() or ""
    return _host_slots.get(host)


def url_with(url, params=None):
    return url + ("?" + urlencode(params) if params else "")


def retry_delay(attempt, retry_after=None):
    """Seconds to wait before retry number attempt (1, 2, …); None if the server asks for too long."""
    if retry_after:
        try:
            wait = int(retry_after)
        except ValueError:
            dt = GLib.DateTime.new_from_iso8601(retry_after, None)   # HTTP dates are rare here
            wait = RETRY_AFTER_MAX + 1 if dt is None else 0
        return None if wait > RETRY_AFTER_MAX else max(wait, 1)
    return 2 ** attempt


def _is_offline(err):
    return err.matches(Gio.resolver_error_quark(), err.code) or "resolv" in err.message.lower()


def _send_and_read(full):
    """One GET with retries. Returns bytes; raises NetError."""
    attempt = 0
    while True:
        msg = Soup.Message.new("GET", full)
        if msg is None:
            raise NetError(f"Bad URL: {full}")
        slot = _slot(full)
        try:
            if slot:
                slot.acquire()
            data = _session().send_and_read(msg, None)
            error = None
        except GLib.Error as e:
            data, error = None, e
        finally:
            if slot:
                slot.release()
        attempt += 1
        if error is not None:
            if _is_offline(error) or attempt > RETRIES:
                raise NetError(error.message, offline=_is_offline(error))
            sleep(retry_delay(attempt))
            continue
        status = msg.get_status()
        if status == 200:
            return data.get_data() or b""
        if status in RETRY_STATUS and attempt <= RETRIES:
            wait = retry_delay(attempt, msg.get_response_headers().get_one("Retry-After"))
            if wait is not None:
                sleep(wait)
                continue
        raise NetError(f"HTTP {status} for {full}", status=status)


def get_bytes(url, params=None):
    return _send_and_read(url_with(url, params))


def get_json(url, params=None, ttl=None):
    """JSON from url. With ttl (seconds) the answer is cached; offline, an older copy is used."""
    full = url_with(url, params)
    if ttl:
        hit = cache.read("http", full, ttl)
        if hit is not None:
            try:
                return json.loads(hit)
            except ValueError:
                pass
    try:
        raw = _send_and_read(full)
        data = json.loads(raw.decode("utf-8"))
    except ValueError as e:
        raise NetError(f"Bad JSON from {url}: {e}") from None
    except NetError:
        stale = cache.read("http", full, None) if ttl else None
        if stale is not None:
            return json.loads(stale)
        raise
    if ttl:
        cache.write("http", full, raw)
    return data


def get_image(url):
    """Photo preview bytes, from the cache when possible."""
    hit = cache.read("images", url, None)
    if hit is not None:
        return hit
    data = _send_and_read(url)
    cache.write("images", url, data)
    return data


def download(url, dest):
    """Download url into dest, resuming dest + ".part" if a previous try was cut. Returns dest."""
    tmp = dest + ".part"
    attempt = 0
    while True:
        attempt += 1
        try:
            _download_once(url, tmp)
            break
        except _Retry as r:
            if attempt > RETRIES:
                raise NetError(str(r), offline=r.offline) from None
            sleep(retry_delay(attempt, r.retry_after) or RETRY_AFTER_MAX)
    os.replace(tmp, dest)
    return dest


class _Retry(Exception):
    def __init__(self, message, retry_after=None, offline=False):
        super().__init__(message)
        self.retry_after = retry_after
        self.offline = offline


def _download_once(url, tmp):
    have = os.path.getsize(tmp) if os.path.exists(tmp) else 0
    msg = Soup.Message.new("GET", url)
    if msg is None:
        raise NetError(f"Bad URL: {url}")
    if have:
        msg.get_request_headers().append("Range", f"bytes={have}-")   # a 200 answer restarts from zero
    slot = _slot(url)
    try:
        if slot:
            slot.acquire()
        try:
            stream = _session().send(msg, None)
        except GLib.Error as e:
            if _is_offline(e):
                raise NetError(e.message, offline=True) from None
            raise _Retry(e.message) from None
        status = msg.get_status()
        if status in RETRY_STATUS:
            raise _Retry(f"HTTP {status}", msg.get_response_headers().get_one("Retry-After"))
        if status == 416 and have:          # the part is already complete (or the file changed)
            os.remove(tmp)
            raise _Retry("HTTP 416")
        if status not in (200, 206):
            raise NetError(f"HTTP {status} for {url}", status=status)
        resume = status == 206
        expected = msg.get_response_headers().get_content_length()
        total = have if resume else 0
        with open(tmp, "ab" if resume else "wb") as f:
            try:
                while True:
                    chunk = stream.read_bytes(1 << 16, None).get_data()
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > MAX_DOWNLOAD:
                        f.close()
                        os.remove(tmp)
                        raise NetError("The file is too large")
                    f.write(chunk)
            except GLib.Error as e:          # connection cut: keep the part, resume on the next try
                raise _Retry(e.message) from None
            finally:
                stream.close(None)
        if expected and total - (have if resume else 0) != expected:
            raise _Retry(f"Incomplete download ({total} bytes)")
    finally:
        if slot:
            slot.release()


def online():
    try:
        return Gio.NetworkMonitor.get_default().get_network_available()
    except Exception:
        return True


def run(func, *args, on_done=None, on_error=None):
    """Run func(*args) in the pool; call on_done(result) or on_error(exc) on the main loop."""
    def finished(fut):
        try:
            result = fut.result()
        except Exception as e:       # delivered to the caller, never raised in the worker
            if on_error:
                GLib.idle_add(lambda: (on_error(e), False)[1])
            return
        if on_done:
            GLib.idle_add(lambda: (on_done(result), False)[1])
    _pool.submit(func, *args).add_done_callback(finished)
