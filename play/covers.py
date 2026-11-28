"""Cover images.

A game's own cover on this computer comes first. Otherwise, a copy downloaded earlier
from one of its cover addresses; and only when the user allows downloads, a new download
into ~/.cache/mesale-play/covers. An address that has no picture is not asked again for
a week. With downloads off, nothing goes to the network.
"""
import hashlib
import os
import shutil
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

MISSING_FOR_S = 7 * 86400
MAX_BYTES = 8 * 1024 * 1024
pool = ThreadPoolExecutor(max_workers=4)


def cache_folder():
    cache = os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache")
    return os.path.join(cache, "mesale-play", "covers")


def cached(url):
    extension = os.path.splitext(url.split("?")[0])[1][:5] or ".img"
    return os.path.join(cache_folder(), hashlib.sha1(url.encode()).hexdigest() + extension)


def missing(url, now=None):
    """An address found to have no picture within the last week."""
    try:
        return (now or time.time()) - os.path.getmtime(cached(url) + ".missing") < MISSING_FOR_S
    except OSError:
        return False


def plan(cover, urls, allow_download):
    """What to do for a card: ("file", path) to show, ("download", [urls]) to try in
    order, or None for no picture."""
    if cover and os.path.exists(cover):
        return ("file", cover)
    for url in urls:
        if os.path.exists(cached(url)):
            return ("file", cached(url))
    if not allow_download:
        return None
    todo = [url for url in urls if url.startswith("https://") and not missing(url)]
    return ("download", todo) if todo else None


def download(url):
    """The picture's path once saved; None when the address has none."""
    path = cached(url)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    request = urllib.request.Request(url, headers={"User-Agent": "Mesale Play"})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            if not response.headers.get_content_type().startswith("image/"):
                raise urllib.error.HTTPError(url, 415, "not a picture", response.headers, None)
            data = response.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as error:
        if error.code in (404, 410, 415):
            with open(path + ".missing", "w"):
                pass   # remembered for a week
        return None
    if len(data) > MAX_BYTES:
        return None
    temporary = path + ".part"
    with open(temporary, "wb") as f:
        f.write(data)
    os.replace(temporary, path)
    return path


def get(cover, urls, allow_download, on_ready):
    """Call on_ready(path) in the main loop when there is a picture; never without one."""
    step = plan(cover, urls, allow_download)
    if step is None:
        return
    if step[0] == "file":
        on_ready(step[1])
        return
    from gi.repository import GLib

    def work():
        for url in step[1]:
            try:
                path = download(url)
            except OSError as error:   # offline, timeout: try again another time
                print(f"Mesale Play: cover {url}: {error}")
                return
            if path:
                GLib.idle_add(lambda: on_ready(path) and False)
                return
    pool.submit(work)


def clear():
    shutil.rmtree(cache_folder(), ignore_errors=True)
