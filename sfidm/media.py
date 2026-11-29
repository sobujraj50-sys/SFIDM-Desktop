"""Video / audio downloads from YouTube, Facebook, TikTok, Instagram, Pinterest
and 1000+ other sites, using the yt-dlp engine (bundled in the .exe)."""

import html
import os
import re
import shutil
import sys
from urllib.request import Request, urlopen

from .engine import USER_AGENT, DirectDownloader, Paused, clean_filename, unique_path

QUALITIES = ["best", "1080", "720", "480", "mp3"]


def app_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def find_ffmpeg():
    local = os.path.join(app_dir(), "bin", "ffmpeg.exe" if os.name == "nt" else "ffmpeg")
    if os.path.exists(local):
        return local
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # noqa: BLE001
        return None


def setup_path():
    """Let yt-dlp find the bundled deno.exe (needed for some YouTube videos)."""
    bin_dir = os.path.join(app_dir(), "bin")
    if os.path.isdir(bin_dir) and bin_dir not in os.environ.get("PATH", ""):
        os.environ["PATH"] = bin_dir + os.pathsep + os.environ.get("PATH", "")


def ytdlp_version():
    try:
        import yt_dlp.version
        return yt_dlp.version.__version__
    except Exception:  # noqa: BLE001
        return None


def format_for(quality, has_ffmpeg):
    if quality == "mp3":
        return "ba/b"
    if not has_ffmpeg:            # cannot merge video+audio without FFmpeg
        return "b" if quality == "best" else f"b[height<={quality}]/b"
    if quality == "best":
        return "bv*+ba/b"
    return f"bv*[height<={quality}]+ba/b[height<={quality}]/bv*+ba/b"


def find_page_media(url):
    """Fallback for image pins and simple pages: read og:video / og:image."""
    req = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(req, timeout=30) as r:
        page = r.read(3_000_000).decode("utf-8", "ignore")
    for prop in ("og:video:secure_url", "og:video", "og:image:secure_url", "og:image"):
        m = (re.search(rf'<meta[^>]+property=["\']{prop}["\'][^>]+content=["\']([^"\']+)', page)
             or re.search(rf'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']{prop}["\']', page))
        if m:
            link = html.unescape(m.group(1))
            # Pinterest: ask for the original-size image
            link = re.sub(r"i\.pinimg\.com/\d+x(\d+)?/", "i.pinimg.com/originals/", link)
            return link
    return None


class MediaDownloader:
    def __init__(self, task, manager):
        self.t = task
        self.m = manager
        self.files = {}          # filename -> [downloaded, total]

    def run(self):
        t = self.t
        try:
            import yt_dlp
        except ImportError as e:
            raise RuntimeError("yt-dlp engine is missing. Install it with: pip install yt-dlp") from e
        setup_path()
        ffmpeg = find_ffmpeg()
        root = self.m.store.download_root()
        folder = os.path.join(root, "Audio" if t.quality == "mp3" else "Videos")
        os.makedirs(folder, exist_ok=True)
        limit = self.m.limiter.rate
        opts = {
            "format": format_for(t.quality, bool(ffmpeg)),
            "outtmpl": os.path.join(folder, "%(title).120B [%(id)s].%(ext)s"),
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
            "noprogress": True,
            "continuedl": True,
            "retries": 10,
            "fragment_retries": 10,
            "concurrent_fragment_downloads": 4,
            "progress_hooks": [self.hook],
            "postprocessor_hooks": [self.pp_hook],
            "windowsfilenames": True,
            "http_headers": {"User-Agent": USER_AGENT},
        }
        if limit:
            opts["ratelimit"] = limit
        if ffmpeg:
            opts["ffmpeg_location"] = ffmpeg
            if t.quality != "mp3":
                opts["merge_output_format"] = "mp4"
        if t.quality == "mp3":
            if not ffmpeg:
                raise RuntimeError("FFmpeg not found — MP3 conversion needs FFmpeg.")
            opts["postprocessors"] = [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3",
                                       "preferredquality": "192"}]
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(t.url, download=True)
                if info and not t.path:
                    t.path = ydl.prepare_filename(info)
        except Paused:
            raise
        except Exception as e:  # noqa: BLE001
            if t.stop_event.is_set():
                raise Paused() from e
            # yt-dlp could not read it (e.g. a Pinterest image pin) — try the page itself
            link = None
            try:
                link = find_page_media(t.url)
            except Exception:  # noqa: BLE001
                pass
            if not link:
                msg = str(e).replace("\x1b[0;31m", "").replace("\x1b[0m", "")
                raise RuntimeError(msg) from e
            self.direct_fallback(link)
            return
        if t.path and os.path.exists(t.path):
            t.filename = os.path.basename(t.path)
            size = os.path.getsize(t.path)
            t.total = t.downloaded = size

    def direct_fallback(self, link):
        t = self.t
        t.url_page, t.url = t.url, link
        t.kind, t.path, t.total, t.downloaded, t.segments = "direct", "", 0, 0, []
        t.filename = ""
        d = DirectDownloader(t, self.m.limiter)
        d.folder_for = self.m.folder_for
        d.run()

    def hook(self, d):
        t = self.t
        if t.stop_event.is_set():
            raise Paused()
        name = d.get("filename") or ""
        if d.get("status") == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            self.files[name] = [d.get("downloaded_bytes") or 0, total]
        elif d.get("status") == "finished":
            done = d.get("total_bytes") or d.get("downloaded_bytes") or 0
            self.files[name] = [done, done]
        if name and not t.filename:
            t.filename = clean_filename(os.path.basename(name).replace(".part", ""))
        t.downloaded = int(sum(v[0] for v in self.files.values()))
        t.total = int(sum(v[1] for v in self.files.values()))
        t.active_threads = 1

    def pp_hook(self, d):
        if d.get("status") == "finished":
            path = d.get("info_dict", {}).get("filepath")
            if path:
                self.t.path = path
                self.t.filename = os.path.basename(path)


__all__ = ["MediaDownloader", "QUALITIES", "find_ffmpeg", "ytdlp_version", "unique_path"]
