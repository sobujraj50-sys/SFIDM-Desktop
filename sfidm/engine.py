"""SFIDM download engine.

* Direct files: split into several parts with HTTP Range and downloaded in
  parallel (like IDM). When one part finishes early it takes over half of the
  biggest part that is still running, so all threads stay busy.
* Pause / resume: progress of every part is saved, so a paused or interrupted
  download continues where it stopped — even after the app is closed.
* Media links (YouTube, Facebook, TikTok, ...) go to the yt-dlp engine in
  media.py.
"""

import os
import re
import threading
import time
import uuid
from email.message import Message
from urllib.error import HTTPError, URLError
from urllib.parse import unquote, urlparse
from urllib.request import Request, urlopen

from .store import category_for

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)
CHUNK = 64 * 1024
MIN_SPLIT = 1024 * 1024          # do not split parts smaller than 1 MB
TIMEOUT = 30

QUEUED, SCHEDULED, DOWNLOADING, PAUSED, COMPLETED, FAILED = (
    "queued", "scheduled", "downloading", "paused", "completed", "failed")

MEDIA_HOSTS = (
    "youtube.com", "youtu.be", "facebook.com", "fb.watch", "fb.com", "instagram.com",
    "tiktok.com", "pinterest.", "pin.it", "twitter.com", "x.com", "vimeo.com",
    "dailymotion.com", "dai.ly", "reddit.com", "redd.it", "soundcloud.com", "twitch.tv",
    "threads.net", "threads.com", "bilibili.com", "likee.video",
)


def is_media_url(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return any(host == h or host.endswith("." + h) or (h.endswith(".") and h in host)
               for h in MEDIA_HOSTS)


def clean_filename(name: str) -> str:
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .")
    return name[:180] or "download"


def unique_path(folder: str, filename: str) -> str:
    base, ext = os.path.splitext(filename)
    path = os.path.join(folder, filename)
    n = 1
    while os.path.exists(path) or os.path.exists(path + ".sfidm"):
        path = os.path.join(folder, f"{base} ({n}){ext}")
        n += 1
    return path


class RateLimiter:
    """Shared speed limit for all downloads (bytes per second, 0 = off)."""

    def __init__(self):
        self.rate = 0
        self.lock = threading.Lock()
        self.allowance = 0.0
        self.last = time.monotonic()

    def set_kbps(self, kbps: int):
        with self.lock:
            self.rate = max(0, int(kbps)) * 1024
            self.allowance = 0.0

    def consume(self, n: int):
        while True:
            with self.lock:
                if self.rate <= 0:
                    return
                now = time.monotonic()
                self.allowance = min(self.rate, self.allowance + (now - self.last) * self.rate)
                self.last = now
                if self.allowance >= n:
                    self.allowance -= n
                    return
                wait = (n - self.allowance) / self.rate
            time.sleep(min(wait, 0.25))


class Task:
    FIELDS = ("id", "url", "filename", "path", "kind", "quality", "status", "total",
              "downloaded", "segments", "resumable", "error", "created", "start_at",
              "finished_at", "threads")

    def __init__(self, url, filename="", kind="direct", quality="best", start_at=None, threads=8):
        self.id = uuid.uuid4().hex[:12]
        self.url = url.strip()
        self.filename = filename
        self.path = ""               # final file path (known after probing)
        self.kind = kind             # "direct" or "media"
        self.quality = quality
        self.status = SCHEDULED if start_at else QUEUED
        self.total = 0
        self.downloaded = 0
        self.segments = []           # [[start, end, pos], ...] — pos = next byte to fetch
        self.resumable = False
        self.error = ""
        self.created = time.time()
        self.start_at = start_at
        self.finished_at = None
        self.threads = threads
        # runtime only
        self.speed = 0.0
        self.active_threads = 0
        self.stop_event = threading.Event()
        self.lock = threading.Lock()
        self._last_bytes = 0

    def to_dict(self):
        with self.lock:
            return {k: getattr(self, k) for k in self.FIELDS}

    @classmethod
    def from_dict(cls, d):
        t = cls(d.get("url", ""))
        for k in cls.FIELDS:
            if k in d:
                setattr(t, k, d[k])
        if t.status in (DOWNLOADING, QUEUED):
            t.status = PAUSED        # app was closed while it was running
        return t

    @property
    def progress(self):
        return min(1.0, self.downloaded / self.total) if self.total else 0.0

    @property
    def eta(self):
        if self.speed > 1 and self.total:
            return max(0, (self.total - self.downloaded) / self.speed)
        return None

    @property
    def category(self):
        return category_for(self.filename or self.path or self.url)


class Paused(Exception):
    pass


def probe(url: str):
    """Find size, range support, final URL, filename and content type."""
    req = Request(url, headers={"User-Agent": USER_AGENT, "Range": "bytes=0-0"})
    with urlopen(req, timeout=TIMEOUT) as r:
        status = r.status
        headers = r.headers
        final_url = r.geturl()
    size, ranges = 0, False
    if status == 206:
        m = re.search(r"/(\d+)", headers.get("Content-Range", ""))
        if m:
            size, ranges = int(m.group(1)), True
    else:
        size = int(headers.get("Content-Length") or 0)
        ranges = headers.get("Accept-Ranges", "").lower() == "bytes"
    name = ""
    cd = headers.get("Content-Disposition")
    if cd:
        msg = Message()
        msg["content-disposition"] = cd
        name = msg.get_filename() or ""
    if not name:
        name = unquote(os.path.basename(urlparse(final_url).path))
    ctype = headers.get("Content-Type", "").split(";")[0].strip().lower()
    if not os.path.splitext(name)[1]:
        guess = {"video/mp4": ".mp4", "audio/mpeg": ".mp3", "image/jpeg": ".jpg", "image/png": ".png",
                 "application/pdf": ".pdf", "application/zip": ".zip", "image/webp": ".webp"}.get(ctype, "")
        name = (name or "download") + guess
    return {"size": size, "ranges": ranges, "url": final_url, "name": clean_filename(name), "type": ctype}


class DirectDownloader:
    def __init__(self, task: Task, limiter: RateLimiter):
        self.t = task
        self.limiter = limiter
        self.part = ""
        self.errors = []

    def run(self):
        t = self.t
        if not t.path or not (t.segments or t.total):
            info = probe(t.url)
            t.total, t.resumable = info["size"], info["ranges"] and info["size"] > 0
            if not t.filename:
                t.filename = info["name"]
            t.url_final = info["url"]
            t.content_type = info["type"]
            if info["type"] == "text/html" and not os.path.splitext(t.filename)[1] in (".html", ".htm"):
                raise WebPage()
            folder = os.path.dirname(t.path) if t.path else self.folder_for(t.filename)
            os.makedirs(folder, exist_ok=True)
            t.path = unique_path(folder, clean_filename(t.filename))
            t.filename = os.path.basename(t.path)
        self.part = t.path + ".sfidm"
        if t.resumable:
            self.run_parallel()
        else:
            self.run_single()
        if t.stop_event.is_set():
            raise Paused()
        os.replace(self.part, t.path)

    folder_for = None  # set by the manager

    # ---- many parts at once -------------------------------------------------
    def run_parallel(self):
        t = self.t
        if not t.segments or not os.path.exists(self.part):
            n = max(1, min(int(t.threads), 32))
            if t.total < MIN_SPLIT * 2:
                n = 1
            step = t.total // n
            t.segments = [[i * step, (t.total - 1 if i == n - 1 else (i + 1) * step - 1), i * step]
                          for i in range(n)]
            t.downloaded = 0
            with open(self.part, "wb") as f:
                f.truncate(t.total)
        else:
            t.downloaded = sum(s[2] - s[0] for s in t.segments)
        workers = []
        for seg in t.segments:
            if seg[2] <= seg[1]:
                th = threading.Thread(target=self.worker, args=(seg,), daemon=True)
                workers.append(th)
                th.start()
        for th in workers:
            th.join()
        if t.stop_event.is_set():
            return
        if any(s[2] <= s[1] for s in t.segments):
            raise IOError(self.errors[-1] if self.errors else "Download incomplete")

    def worker(self, seg):
        t = self.t
        with t.lock:
            t.active_threads += 1
        try:
            while not t.stop_event.is_set():
                self.fetch_segment(seg)
                if t.stop_event.is_set() or seg[2] <= seg[1]:
                    return            # paused, or failed after retries
                new = self.steal_work()
                if not new:
                    return
                seg = new
        finally:
            with t.lock:
                t.active_threads -= 1

    def steal_work(self):
        """Take the second half of the biggest unfinished part."""
        t = self.t
        with t.lock:
            best = max(t.segments, key=lambda s: s[1] - s[2], default=None)
            if not best or best[1] - best[2] < MIN_SPLIT * 2:
                return None
            mid = best[2] + (best[1] - best[2]) // 2
            new = [mid + 1, best[1], mid + 1]
            best[1] = mid
            t.segments.append(new)
            return new

    def fetch_segment(self, seg):
        t = self.t
        tries = 0
        while seg[2] <= seg[1] and not t.stop_event.is_set():
            try:
                req = Request(t.url, headers={"User-Agent": USER_AGENT, "Range": f"bytes={seg[2]}-{seg[1]}"})
                with urlopen(req, timeout=TIMEOUT) as r, open(self.part, "r+b") as f:
                    if r.status != 206:
                        raise IOError("Server stopped supporting resume")
                    f.seek(seg[2])
                    while not t.stop_event.is_set():
                        data = r.read(CHUNK)
                        if not data:
                            break
                        with t.lock:
                            room = seg[1] - seg[2] + 1
                        if room <= 0:
                            break
                        data = data[:room]
                        self.limiter.consume(len(data))
                        f.write(data)
                        with t.lock:
                            seg[2] += len(data)
                            t.downloaded += len(data)
                        tries = 0
                        if seg[2] > seg[1]:
                            break
            except (HTTPError, URLError, OSError, TimeoutError) as e:
                tries += 1
                self.errors.append(str(e))
                if tries > 5:
                    return
                t.stop_event.wait(min(2 ** tries, 20))

    # ---- one stream (server without resume support) -----------------------
    def run_single(self):
        t = self.t
        t.downloaded = 0
        t.segments = []
        req = Request(t.url, headers={"User-Agent": USER_AGENT})
        with t.lock:
            t.active_threads = 1
        try:
            with urlopen(req, timeout=TIMEOUT) as r, open(self.part, "wb") as f:
                if not t.total:
                    t.total = int(r.headers.get("Content-Length") or 0)
                while not t.stop_event.is_set():
                    data = r.read(CHUNK)
                    if not data:
                        break
                    self.limiter.consume(len(data))
                    f.write(data)
                    with t.lock:
                        t.downloaded += len(data)
            if not t.stop_event.is_set():
                t.total = t.downloaded
        finally:
            with t.lock:
                t.active_threads = 0


class WebPage(Exception):
    """The link opened a web page, not a file — try the media engine."""


class DownloadManager:
    def __init__(self, store):
        self.store = store
        self.limiter = RateLimiter()
        self.limiter.set_kbps(store.settings.get("speed_limit_kbps", 0))
        self.tasks: list[Task] = [Task.from_dict(d) for d in store.tasks]
        self.lock = threading.Lock()
        self.running = True
        self.dirty = False
        self.version = 0             # bumps when tasks are added/removed
        self._loop = threading.Thread(target=self.loop, daemon=True)
        self._loop.start()

    # ---- public API ---------------------------------------------------------
    def add(self, url, filename="", quality=None, start_at=None, kind=None):
        s = self.store.settings
        kind = kind or ("media" if is_media_url(url) else "direct")
        t = Task(url, filename=clean_filename(filename) if filename else "", kind=kind,
                 quality=quality or s.get("default_quality", "best"), start_at=start_at,
                 threads=s.get("threads", 8))
        with self.lock:
            self.tasks.insert(0, t)
            self.version += 1
        self.dirty = True
        return t

    def get(self, tid):
        return next((t for t in self.tasks if t.id == tid), None)

    def pause(self, tid):
        t = self.get(tid)
        if t and t.status in (DOWNLOADING, QUEUED, SCHEDULED):
            t.stop_event.set()
            if t.status != DOWNLOADING:
                t.status = PAUSED
            self.dirty = True

    def resume(self, tid):
        t = self.get(tid)
        if t and t.status in (PAUSED, FAILED):
            t.error = ""
            t.status = QUEUED
            t.start_at = None
            self.dirty = True

    def remove(self, tid, delete_file=False):
        t = self.get(tid)
        if not t:
            return
        t.stop_event.set()
        with self.lock:
            self.tasks.remove(t)
            self.version += 1
        if delete_file:
            for p in (t.path, t.path + ".sfidm" if t.path else ""):
                try:
                    if p and os.path.exists(p):
                        os.remove(p)
                except OSError:
                    pass
        self.dirty = True

    def pause_all(self):
        for t in list(self.tasks):
            self.pause(t.id)

    def resume_all(self):
        for t in list(self.tasks):
            if t.status == PAUSED:
                self.resume(t.id)

    def clear_completed(self):
        with self.lock:
            self.tasks = [t for t in self.tasks if t.status != COMPLETED]
            self.version += 1
        self.dirty = True

    def set_speed_limit(self, kbps):
        self.store.settings["speed_limit_kbps"] = int(kbps)
        self.limiter.set_kbps(kbps)
        self.dirty = True

    def total_speed(self):
        return sum(t.speed for t in self.tasks if t.status == DOWNLOADING)

    def shutdown(self):
        self.running = False
        for t in self.tasks:
            if t.status == DOWNLOADING:
                t.stop_event.set()
        time.sleep(0.3)
        self.save()

    def save(self):
        self.store.save([t.to_dict() for t in self.tasks])
        self.dirty = False

    def folder_for(self, filename):
        return os.path.join(self.store.download_root(), category_for(filename))

    # ---- background loop ----------------------------------------------------
    def loop(self):
        last_save = time.monotonic()
        last_tick = time.monotonic()
        while self.running:
            time.sleep(0.5)
            now = time.monotonic()
            dt = now - last_tick
            last_tick = now
            for t in list(self.tasks):
                if t.status == DOWNLOADING:
                    delta = t.downloaded - t._last_bytes
                    inst = max(0.0, delta / dt) if dt > 0 else 0.0
                    t.speed = inst if t.speed == 0 else t.speed * 0.6 + inst * 0.4
                    self.dirty = True
                else:
                    t.speed = 0.0
                t._last_bytes = t.downloaded
                if t.status == SCHEDULED and t.start_at and time.time() >= t.start_at:
                    t.status = QUEUED
                    self.dirty = True
            active = sum(1 for t in self.tasks if t.status == DOWNLOADING)
            limit = int(self.store.settings.get("max_parallel", 3))
            for t in reversed(list(self.tasks)):      # oldest first
                if active >= limit:
                    break
                if t.status == QUEUED:
                    self.start(t)
                    active += 1
            if self.dirty and now - last_save > 2:
                self.save()
                last_save = now

    def start(self, t: Task):
        t.stop_event = threading.Event()
        t.status = DOWNLOADING
        t._last_bytes = t.downloaded
        threading.Thread(target=self.run_task, args=(t,), daemon=True).start()

    def run_task(self, t: Task):
        try:
            if t.kind == "media":
                from .media import MediaDownloader
                MediaDownloader(t, self).run()
            else:
                d = DirectDownloader(t, self.limiter)
                d.folder_for = self.folder_for
                try:
                    d.run()
                except WebPage:
                    t.kind = "media"            # e.g. a share link that opens a page
                    t.path, t.total, t.downloaded, t.segments = "", 0, 0, []
                    from .media import MediaDownloader
                    MediaDownloader(t, self).run()
            t.status = COMPLETED
            t.finished_at = time.time()
            if t.total == 0 or t.kind == "media":
                t.total = max(t.total, t.downloaded)
                t.downloaded = t.total
        except Paused:
            t.status = PAUSED
        except Exception as e:  # noqa: BLE001 — show any error on the card
            if t.stop_event.is_set():
                t.status = PAUSED
            else:
                t.status = FAILED
                t.error = str(e).strip()[:600] or e.__class__.__name__
        finally:
            t.speed = 0.0
            self.dirty = True
