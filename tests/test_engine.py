"""Engine tests with a local HTTP server (no internet needed).

Run:  python -m unittest discover -s tests -v
"""

import hashlib
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sfidm import engine  # noqa: E402
from sfidm.store import Store  # noqa: E402

DATA = os.urandom(12 * 1024 * 1024 + 777)    # 12 MB of random bytes
SLOW = {"delay": 0.0}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path.startswith("/page"):
            body = b"<html><head><title>x</title></head><body>hi</body></html>"
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        ranges = not self.path.startswith("/norange")
        rng = self.headers.get("Range")
        start, end = 0, len(DATA) - 1
        if ranges and rng:
            m = re.match(r"bytes=(\d+)-(\d*)", rng)
            start = int(m.group(1))
            end = int(m.group(2)) if m.group(2) else end
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {start}-{end}/{len(DATA)}")
        else:
            self.send_response(200)
        if ranges:
            self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Disposition", 'attachment; filename="test file.zip"')
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        try:
            pos = start
            while pos <= end:
                chunk = DATA[pos:min(pos + 65536, end + 1)]
                self.wfile.write(chunk)
                pos += len(chunk)
                if SLOW["delay"]:
                    time.sleep(SLOW["delay"])
        except (BrokenPipeError, ConnectionResetError):
            pass


class EngineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def setUp(self):
        SLOW["delay"] = 0.0
        self.tmp = tempfile.mkdtemp()
        self.store = Store(Path(self.tmp) / "state.json")
        self.store.settings["download_root"] = os.path.join(self.tmp, "dl")
        self.m = engine.DownloadManager(self.store)

    def tearDown(self):
        self.m.shutdown()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def wait(self, t, states, timeout=60):
        end = time.time() + timeout
        while time.time() < end:
            if t.status in states:
                return
            time.sleep(0.1)
        self.fail(f"timeout, status={t.status} error={t.error}")

    def assert_file_ok(self, t):
        self.assertEqual(t.status, engine.COMPLETED, t.error)
        with open(t.path, "rb") as f:
            self.assertEqual(hashlib.md5(f.read()).hexdigest(), hashlib.md5(DATA).hexdigest())
        self.assertFalse(os.path.exists(t.path + ".sfidm"))

    def test_multithread(self):
        t = self.m.add(self.base + "/file")
        self.wait(t, (engine.COMPLETED, engine.FAILED))
        self.assert_file_ok(t)
        self.assertEqual(t.filename, "test file.zip")
        self.assertIn(os.sep + "Archives" + os.sep, t.path)
        self.assertGreaterEqual(len(t.segments), 8)

    def test_pause_resume_and_restart(self):
        SLOW["delay"] = 0.2
        t = self.m.add(self.base + "/file")
        self.wait(t, (engine.DOWNLOADING,))
        time.sleep(1.5)
        self.m.pause(t.id)
        self.wait(t, (engine.PAUSED,))
        part = t.downloaded
        self.assertTrue(0 < part < len(DATA))
        # simulate closing and reopening the app
        self.m.shutdown()
        self.m = engine.DownloadManager(Store(self.store.path))
        t2 = self.m.get(t.id)
        self.assertEqual(t2.status, engine.PAUSED)
        SLOW["delay"] = 0.0
        self.m.resume(t2.id)
        self.wait(t2, (engine.COMPLETED, engine.FAILED))
        self.assert_file_ok(t2)

    def test_no_range_server(self):
        t = self.m.add(self.base + "/norange/x.bin")
        self.wait(t, (engine.COMPLETED, engine.FAILED))
        self.assert_file_ok(t)
        self.assertFalse(t.resumable)

    def test_unique_names(self):
        a = self.m.add(self.base + "/file")
        self.wait(a, (engine.COMPLETED,))
        b = self.m.add(self.base + "/file")
        self.wait(b, (engine.COMPLETED,))
        self.assertNotEqual(a.path, b.path)
        self.assertTrue(b.filename.startswith("test file (1)"))

    def test_speed_limit(self):
        self.m.set_speed_limit(2048)          # 2 MB/s
        t = self.m.add(self.base + "/norange/limited.bin")
        start = time.time()
        self.wait(t, (engine.COMPLETED, engine.FAILED))
        self.assert_file_ok(t)
        self.assertGreater(time.time() - start, 4.0)   # 12 MB at 2 MB/s ≈ 6 s

    def test_scheduled(self):
        t = self.m.add(self.base + "/file", start_at=time.time() + 1.5)
        time.sleep(0.8)
        self.assertEqual(t.status, engine.SCHEDULED)
        self.wait(t, (engine.COMPLETED, engine.FAILED))
        self.assert_file_ok(t)

    def test_media_detection(self):
        for u in ("https://youtu.be/abc", "https://www.facebook.com/watch?v=1", "https://pin.it/xyz",
                  "https://vm.tiktok.com/ZM/", "https://www.instagram.com/reel/x/", "https://in.pinterest.com/pin/1/"):
            self.assertTrue(engine.is_media_url(u), u)
        for u in ("https://example.com/a.zip", "https://notyoutube.com.evil.io/x"):
            self.assertFalse(engine.is_media_url(u), u)

    def test_web_page_goes_to_media_engine(self):
        t = self.m.add(self.base + "/page")
        self.wait(t, (engine.COMPLETED, engine.FAILED))
        self.assertEqual(t.kind, "media")      # did not save a tiny HTML file as "the video"


if __name__ == "__main__":
    unittest.main()
