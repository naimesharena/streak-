"""Tests for tools/download_streak.py (stdlib unittest, no network beyond localhost)."""
import sys
import threading
import unittest
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import download_streak as ds  # noqa: E402


class TestHelpers(unittest.TestCase):
    def test_normalise_relative(self):
        self.assertEqual(ds.normalise("/dashboard/", "https://www.streak.tech/"),
                         "https://www.streak.tech/dashboard/")
        self.assertIsNone(ds.normalise("mailto:x@y.z", "https://www.streak.tech/"))
        self.assertIsNone(ds.normalise("#frag", "https://www.streak.tech/"))

    def test_local_path(self):
        p = ds.local_path_for("https://www.streak.tech/dashboard", Path("/tmp/m"))
        self.assertEqual(str(p), "/tmp/m/www.streak.tech/dashboard/index.html")
        p = ds.local_path_for("https://www.streak.tech/_next/static/a.css", Path("/tmp/m"))
        self.assertTrue(str(p).endswith("a.css"))

    def test_cookies_netscape_and_string(self):
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
            f.write("# Netscape\n.streak.tech\tTRUE\t/\tTRUE\t0\tsession\tabc123\n")
            path = f.name
        self.assertEqual(ds.load_cookies(path, None), {"session": "abc123"})
        self.assertEqual(ds.load_cookies(None, "a=1; b=2"), {"a": "1", "b": "2"})

    def test_link_parser(self):
        lp = ds.LinkParser()
        lp.feed('<title>T</title><a href="/x">x</a><img src="i.png">'
                '<script src="/app.js"></script>')
        self.assertEqual(lp.title, "T")
        self.assertEqual(lp.links, ["/x", "i.png", "/app.js"])


class TestCrawlLocalhost(unittest.TestCase):
    def test_crawls_menus_submenus_and_assets(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "site"
            (root / "dashboard").mkdir(parents=True)
            (root / "sub").mkdir(parents=True)
            (root / "index.html").write_text(
                '<html><head><title>Home</title>'
                '<link href="/style.css" rel="stylesheet"></head>'
                '<body><a href="/dashboard/">Dashboard</a>'
                '<a href="/sub/page.html">Sub</a>'
                '<img src="/logo.png"></body></html>')
            (root / "dashboard" / "index.html").write_text(
                '<html><head><title>Dash</title></head><body>'
                '<a href="/sub/page.html">Scanner</a></body></html>')
            (root / "sub" / "page.html").write_text("<html><head><title>S</title></head></html>")
            (root / "style.css").write_text("body{}")
            (root / "logo.png").write_bytes(b"PNG")

            handler = partial(SimpleHTTPRequestHandler, directory=str(root))
            server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
            port = server.server_address[1]
            t = threading.Thread(target=server.serve_forever, daemon=True)
            t.start()
            try:
                out = Path(tmp) / "mirror"
                old = ds.DEFAULT_SEEDS
                ds.DEFAULT_SEEDS = []
                try:
                    rc = ds.main(["--out", str(out), "--no-seed-file",
                                  "--seed", f"http://127.0.0.1:{port}/",
                                  "--extra-host", "127.0.0.1",
                                  "--max-depth", "3", "--delay", "0", "--timeout", "5"])
                finally:
                    ds.DEFAULT_SEEDS = old
                self.assertEqual(rc, 0)
                self.assertTrue((out / "127.0.0.1" / "dashboard" / "index.html").exists())
                self.assertTrue((out / "127.0.0.1" / "sub" / "page.html").exists())
                self.assertTrue((out / "127.0.0.1" / "style.css").exists())
                self.assertTrue((out / "manifest.json").exists())
            finally:
                server.shutdown()


if __name__ == "__main__":
    unittest.main()
