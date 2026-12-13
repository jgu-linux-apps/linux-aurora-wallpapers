"""HTTP with libsoup 3: one session per worker thread, results delivered on the GLib main loop.

All network work runs in a small thread pool with the blocking libsoup API, so the UI never waits
and the code stays simple. The User-Agent names the app and its homepage, as the Wikimedia
User-Agent policy asks; it carries no personal data.
"""
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode

import gi

gi.require_version("Soup", "3.0")
from gi.repository import Gio, GLib, Soup  # noqa: E402

from . import HOMEPAGE, VERSION  # noqa: E402

USER_AGENT = f"LinuxAuroraWallpapers/{VERSION} (+{HOMEPAGE}) libsoup/3"
MAX_DOWNLOAD = 120 * 1024 * 1024
_local = threading.local()
_pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="net")
# Wikimedia asks for at most a few parallel requests per client
_host_slots = {"commons.wikimedia.org": threading.BoundedSemaphore(2),
               "upload.wikimedia.org": threading.BoundedSemaphore(2),
               "thumb.wikimedia.org": threading.BoundedSemaphore(2)}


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


def get_bytes(url, params=None):
    full = url_with(url, params)
    msg = Soup.Message.new("GET", full)
    if msg is None:
        raise NetError(f"Bad URL: {full}")
    slot = _slot(full)
    try:
        if slot:
            slot.acquire()
        data = _session().send_and_read(msg, None)
    except GLib.Error as e:
        raise NetError(e.message, offline=e.matches(Gio.resolver_error_quark(), e.code)
                       or "resolve" in e.message.lower()) from None
    finally:
        if slot:
            slot.release()
    status = msg.get_status()
    if status != 200:
        raise NetError(f"HTTP {status} for {full}", status=status)
    return data.get_data() or b""


def get_json(url, params=None):
    import json
    try:
        return json.loads(get_bytes(url, params).decode("utf-8"))
    except ValueError as e:
        raise NetError(f"Bad JSON from {url}: {e}") from None


def download(url, dest):
    """Stream url into dest (atomic: dest.part then rename). Returns dest."""
    msg = Soup.Message.new("GET", url)
    if msg is None:
        raise NetError(f"Bad URL: {url}")
    slot = _slot(url)
    tmp = dest + ".part"
    try:
        if slot:
            slot.acquire()
        stream = _session().send(msg, None)
        if msg.get_status() != 200:
            raise NetError(f"HTTP {msg.get_status()} for {url}", status=msg.get_status())
        total = 0
        with open(tmp, "wb") as f:
            while True:
                chunk = stream.read_bytes(1 << 16, None).get_data()
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_DOWNLOAD:
                    raise NetError("The file is too large")
                f.write(chunk)
        stream.close(None)
    except GLib.Error as e:
        raise NetError(e.message) from None
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise
    finally:
        if slot:
            slot.release()
    os.replace(tmp, dest)
    return dest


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
