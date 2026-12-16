import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

spec = importlib.util.spec_from_file_location("gallery", Path(__file__).resolve().parents[1] / "photo-review.py")
gallery = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gallery)


class MediaTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        change = patch.object(gallery, "ROOT", self.root)
        change.start()
        self.addCleanup(change.stop)
        self.movie = self.root / "film.mp4"
        self.movie.write_bytes(bytes(range(256)) * 8192)

    def request(self, path="/file?path=film.mp4", method="GET", headers=None, data=b""):
        handler = gallery.Handler.__new__(gallery.Handler)
        handler.path, handler.headers = path, headers or {}
        handler.rfile, handler.wfile = io.BytesIO(data), io.BytesIO()
        handler.send_response = lambda code: setattr(handler, "status", code)
        response_headers = {}
        handler.send_header = response_headers.__setitem__
        handler.end_headers = lambda: None
        handler.send_error = handler.send_response
        getattr(handler, f"do_{method}")()
        return handler.status, response_headers, handler.wfile.getvalue()

    def test_head_and_bounded_seek(self):
        with patch.object(Path, "read_bytes", side_effect=AssertionError("whole-file read")):
            status, headers, data = self.request(method="HEAD")
            self.assertEqual((status, headers["Content-Length"], data), (200, "2097152", b""))
            status, headers, data = self.request(headers={"Range": "bytes=7-"})
            self.assertEqual((status, len(data)), (206, gallery.MAX_RANGE))
            self.assertEqual(headers["Content-Range"], "bytes 7-1048582/2097152")
            self.assertEqual(data[:3], bytes([7, 8, 9]))
            self.assertEqual(self.request(headers={"Range": "bytes=-3"})[-1], bytes([253, 254, 255]))
            self.assertEqual(self.request(headers={"Range": "bytes=0-0"})[-1], b"\0")

    def test_reject_invalid_ranges_and_escape(self):
        for item in ["bytes=42-1", "bytes=-0", "bytes=2097152-", "bytes=0-1,3-4"]:
            status, headers, data = self.request(headers={"Range": item})
            self.assertEqual((status, headers["Content-Range"], data), (416, "bytes */2097152", b""))
        self.assertEqual(self.request("/file?path=../&thumb=1")[0], 404)

    def test_gallery_preview_preserves_original(self):
        image = self.root / "image.jpg"
        exif = Image.Exif()
        exif[274] = 6
        Image.new("RGB", (1800, 900), "blue").save(image, exif=exif)
        original = image.read_bytes()
        status, headers, data = self.request("/file?path=image.jpg&thumb=1")
        self.assertEqual((status, headers["Content-Type"]), (200, "image/png"))
        with Image.open(io.BytesIO(data)) as thumb:
            self.assertEqual(thumb.size, (224, 448))
        self.assertEqual(self.request("/file?path=image.jpg")[-1], original)

    def test_simulated_recycle_partial_failure(self):
        (self.root / "locked.txt").touch()
        body = json.dumps({"paths": ["film.mp4", "locked.txt"]}).encode()
        with patch.object(gallery, "recycle", side_effect=[None, OSError("busy")]):
            status, _, response = self.request("/api/delete", "POST", {"Content-Length": str(len(body))}, body)
        self.assertEqual(status, 207)
        self.assertEqual(json.loads(response), {"removed": ["film.mp4"], "failed": [{"path": "locked.txt", "error": "busy"}]})
        self.assertTrue(self.movie.exists())
