"""Paths, file categories, settings and saving/loading the download list."""

import json
import os
import sys
import threading
from pathlib import Path

CATEGORIES = {
    "Videos": {".mp4", ".mkv", ".webm", ".avi", ".mov", ".flv", ".m4v", ".3gp", ".ts", ".wmv"},
    "Audio": {".mp3", ".m4a", ".aac", ".wav", ".flac", ".ogg", ".opus", ".wma"},
    "Images": {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".svg", ".heic", ".ico"},
    "Documents": {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".txt", ".epub", ".csv", ".rtf"},
    "Archives": {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz", ".iso"},
    "Programs": {".exe", ".msi", ".apk", ".dmg", ".deb", ".appimage", ".bat"},
}
CATEGORY_ORDER = ["Videos", "Audio", "Images", "Documents", "Archives", "Programs", "Others"]


def category_for(filename: str) -> str:
    ext = os.path.splitext(filename.lower())[1]
    for cat, exts in CATEGORIES.items():
        if ext in exts:
            return cat
    return "Others"


def default_download_root() -> str:
    return str(Path.home() / "Downloads" / "SFIDM")


def data_dir() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home()))
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    d = base / "SFIDM"
    d.mkdir(parents=True, exist_ok=True)
    return d


DEFAULT_SETTINGS = {
    "language": "bn",            # "bn" or "en"
    "theme": "Midnight Cyber",
    "download_root": "",         # empty = default_download_root()
    "threads": 8,                # 4 / 8 / 16
    "max_parallel": 3,           # downloads running at the same time
    "speed_limit_kbps": 0,       # 0 = unlimited
    "clipboard_watch": True,
    "default_quality": "best",
}


class Store:
    """Keeps settings and the task list in one JSON file in AppData."""

    def __init__(self, path: Path | None = None):
        self.path = path or (data_dir() / "state.json")
        self.lock = threading.Lock()
        self.settings = dict(DEFAULT_SETTINGS)
        self.tasks: list[dict] = []
        self.load()

    def load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.settings.update(data.get("settings", {}))
            self.tasks = data.get("tasks", [])
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            pass

    def save(self, task_dicts: list[dict]):
        with self.lock:
            tmp = self.path.with_suffix(".tmp")
            try:
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump({"settings": self.settings, "tasks": task_dicts}, f, ensure_ascii=False, indent=1)
                os.replace(tmp, self.path)
            except OSError:
                pass

    def download_root(self) -> str:
        return self.settings.get("download_root") or default_download_root()
