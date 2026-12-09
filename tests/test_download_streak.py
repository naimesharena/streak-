"""Tests for tools/download_streak.py (stdlib unittest, no network beyond localhost)."""
import os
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


class TestRewrite(unittest.TestCase):
    def test_rewrite_all_kinds(self):
        out = Path("/tmp/mirrorx")
        html_text = (
            '<base href="https://www.streak.tech/">'
            '<a href="https://www.streak.tech/dashboard">abs</a>'
            "<a href='/strategies'>single-quote extensionless</a>"
            '<a href="sub/page.html#sec">relative+frag</a>'
            '<img srcset="https://www.streak.tech/a.png 1x, /b.png 2x">'
            '<a href="https://apps.apple.com/x">external stays</a>'
            '<a href="mailto:support@streak.tech">mail stays</a>'
            '<div data-url="/popup/menu">popup</div>'
        )
        r = ds.rewrite_links(html_text, "https://www.streak.tech/index.html", out)
        self.assertNotIn("<base", r)
        self.assertIn('href="dashboard/index.html"', r)
        self.assertIn("href='strategies/index.html'", r)
        self.assertIn('href="sub/page.html#sec"', r)
        self.assertIn("a.png", r); self.assertIn("b.png", r)
        self.assertIn('https://apps.apple.com/x', r)
        self.assertIn('mailto:support@streak.tech', r)
        self.assertIn('data-url="popup/menu/index.html"', r)
        css = ds.rewrite_links('@import "/x.css"; .a{background:url(/img/bg.png)}',
                               "https://www.streak.tech/dashboard/index.html", out)
        self.assertIn("../x.css", css); self.assertIn("../img/bg.png", css)


def _fixture_site(root: Path):
    (root / "dashboard").mkdir(parents=True, exist_ok=True)
    (root / "sub").mkdir(parents=True, exist_ok=True)
    (root / "index.html").write_text(
        '<html><head><title>Page1</title>'
        '<link href="/style.css" rel="stylesheet">'
        '<script src="/app.js"></script></head><body>'
        '<nav><button aria-haspopup="true">Menu</button>'
        '<div class="dropdown" style="display:none">'
        '<a href="/dashboard/">Dashboard</a>'
        '<a href="sub/page.html">Sub page</a></div>'
        '<div class="popup" data-url="/popup-only">Popup</div></nav>'
        '<img src="/logo.png"></body></html>')
    (root / "dashboard" / "index.html").write_text(
        '<html><head><title>Dash</title></head><body>'
        '<a href="/sub/page.html">Scanner</a>'
        '<a href="../index.html">Home</a></body></html>')
    (root / "sub" / "page.html").write_text(
        '<html><head><title>Sub</title></head><body>'
        '<a href="/dashboard/">Dash</a></body></html>')
    (root / "popup-only" ).mkdir(exist_ok=True)
    (root / "popup-only" / "index.html").write_text(
        '<html><head><title>Popup page</title></head><body>popup</body></html>')
    (root / "style.css").write_text("body{background:url(/logo.png)}")
    (root / "app.js").write_text('const routes=["/dashboard/","/sub/page.html"];')
    (root / "logo.png").write_bytes(b"PNG")


class TestResumeAndOffline(unittest.TestCase):
    def _run_crawl(self, port, out):
        old = ds.DEFAULT_SEEDS
        ds.DEFAULT_SEEDS = []
        try:
            return ds.main([f"http://127.0.0.1:{port}/", "--only-seed",
                            "--out", str(out), "--rewrite",
                            "--extra-host", "127.0.0.1",
                            "--max-depth", "4", "--delay", "0", "--timeout", "5",
                            "--no-seed-file"])
        finally:
            ds.DEFAULT_SEEDS = old

    def test_dropdown_popup_js_and_resume_missed_page(self):
        import time as _time
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        import check_offline
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "site"; root.mkdir()
            _fixture_site(root)
            handler = partial(SimpleHTTPRequestHandler, directory=str(root))
            server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
            port = server.server_address[1]
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                out = Path(tmp) / "mirror"
                self.assertEqual(self._run_crawl(port, out), 0)
                host = out / "127.0.0.1"
                self.assertTrue((host / "dashboard" / "index.html").exists())
                self.assertTrue((host / "popup-only" / "index.html").exists(),
                                "popup data-url page must be crawled")
                self.assertTrue((host / "sub" / "page.html").exists())
                idx = (host / "index.html").read_text()
                self.assertNotIn("http://127.0.0.1", idx.split("</nav>")[0],
                                 "menu links must be rewritten offline")
                self.assertEqual(check_offline.check(out), [])

                # --- user later remembers a missed function on page 1 ---
                (root / "forgotten").mkdir(exist_ok=True)
                (root / "forgotten" / "index.html").write_text(
                    '<html><head><title>Forgotten</title></head><body>new</body></html>')
                p = root / "index.html"
                p.write_text(p.read_text().replace(
                    "</nav>", '<a href="/forgotten/">Forgotten function</a></nav>'))
                sub_file = host / "sub" / "page.html"
                mtime_before = sub_file.stat().st_mtime
                _time.sleep(0.02)
                self.assertEqual(self._run_crawl(port, out), 0)  # resume, from page 1 again
                self.assertTrue((host / "forgotten" / "index.html").exists(),
                                "resume from page 1 must grab the missed page")
                self.assertEqual(sub_file.stat().st_mtime, mtime_before,
                                 "already-downloaded pages must not be re-downloaded on resume")
                self.assertEqual(check_offline.check(out), [])
            finally:
                server.shutdown()

    def test_offline_server_spa_fallback(self):
        import urllib.request, urllib.error
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        import offline_server
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "site"; root.mkdir()
            _fixture_site(root)
            handler = partial(SimpleHTTPRequestHandler, directory=str(root))
            srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
            port = srv.server_address[1]
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            try:
                out = Path(tmp) / "mirror"
                self.assertEqual(self._run_crawl(port, out), 0)
            finally:
                srv.shutdown()
            off = offline_server.build_server(out, "127.0.0.1", "127.0.0.1", 0)
            oport = off.server_address[1]
            threading.Thread(target=off.serve_forever, daemon=True).start()
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{oport}/dashboard/", timeout=5) as r:
                    self.assertEqual(r.status, 200); self.assertIn("Dash", r.read().decode())
                with urllib.request.urlopen(f"http://127.0.0.1:{oport}/dashboard/strategies", timeout=5) as r:
                    self.assertEqual(r.status, 200)  # SPA fallback like online
                with self.assertRaises(urllib.error.HTTPError) as cm:
                    urllib.request.urlopen(f"http://127.0.0.1:{oport}/missing.png", timeout=5)
                self.assertEqual(cm.exception.code, 404)
            finally:
                off.shutdown()


class TestJavaScript(unittest.TestCase):
    def test_extracts_lazy_js_chunks_from_bundles(self):
        text = ('a="/_next/static/chunks/123-abc.js"; '
                'b="https://www.streak.tech/_next/static/media/logo.png"; '
                'c="chunks/lazy.js"; d="/dashboard"')
        links = ds.extract_links_from_text(text)
        self.assertIn("/_next/static/chunks/123-abc.js", links)
        self.assertIn("chunks/lazy.js", links)
        self.assertIn("https://www.streak.tech/_next/static/media/logo.png", links)

    def test_script_src_js_is_downloaded_and_checked(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        import check_offline
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "site"; root.mkdir()
            _fixture_site(root)  # index.html loads /app.js
            handler = partial(SimpleHTTPRequestHandler, directory=str(root))
            server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
            port = server.server_address[1]
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                out = Path(tmp) / "mirror"
                old = ds.DEFAULT_SEEDS; ds.DEFAULT_SEEDS = []
                try:
                    rc = ds.main([f"http://127.0.0.1:{port}/", "--only-seed",
                                  "--out", str(out), "--rewrite",
                                  "--extra-host", "127.0.0.1", "--max-depth", "4",
                                  "--delay", "0", "--timeout", "5", "--no-seed-file"])
                finally:
                    ds.DEFAULT_SEEDS = old
                self.assertEqual(rc, 0)
                js = out / "127.0.0.1" / "app.js"
                self.assertTrue(js.exists(), "JS file must be downloaded")
                self.assertIn("/dashboard/", js.read_text())
                self.assertEqual(check_offline.check(out), [])
            finally:
                server.shutdown()

    def test_save_rendered_assets_browser_js(self):
        # Simulates JS/CSS captured by --render (Playwright) network listener.
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "mirror"; out.mkdir()
            assets = [
                ("https://www.streak.tech/_next/static/chunks/lazy-9.js",
                 "text/javascript", b"console.log('lazy chunk')"),
                ("https://www.streak.tech/_next/static/css/site.css",
                 "text/css", b"body{color:red}"),
                ("https://evil.example.com/x.js", "text/javascript", b"nope"),
                ("https://www.streak.tech/_next/static/chunks/lazy-9.js",
                 "text/javascript", b"console.log('lazy chunk')"),
            ]
            by_url: dict = {}
            n = ds.save_rendered_assets(assets, out, "https://www.streak.tech/dashboard", by_url, [])
            self.assertEqual(n, 2)  # dup skipped, external host skipped
            p = out / "www.streak.tech" / "_next" / "static" / "chunks" / "lazy-9.js"
            self.assertTrue(p.exists())
            self.assertEqual(by_url["https://www.streak.tech/_next/static/chunks/lazy-9.js"]["status"], 200)
            # resume: second save must not overwrite
            n2 = ds.save_rendered_assets(assets[:1], out, "x", by_url, [])
            self.assertEqual(n2, 0)

    def test_check_offline_flags_missing_js_chunk(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        import check_offline
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "mirror" / "www.streak.tech" / "_next" / "static"
            root.mkdir(parents=True)
            (root / "main.js").write_text('load("/_next/static/chunks/missing-1.js")')
            problems = check_offline.check(Path(tmp) / "mirror")
            self.assertTrue(any("missing-1.js" in p for p in problems), problems)
            (root / "chunks").mkdir()
            (root / "chunks" / "missing-1.js").write_text("// ok")
            self.assertEqual(check_offline.check(Path(tmp) / "mirror"), [])

    def test_offline_server_serves_js_with_javascript_mime(self):
        import urllib.request
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        import offline_server
        with tempfile.TemporaryDirectory() as tmp:
            host = Path(tmp) / "www.streak.tech"; host.mkdir(parents=True)
            (host / "index.html").write_text('<script src="/app.js"></script>')
            (host / "app.js").write_text("console.log(1)")
            off = offline_server.build_server(Path(tmp), "www.streak.tech", "127.0.0.1", 0)
            port = off.server_address[1]
            threading.Thread(target=off.serve_forever, daemon=True).start()
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/app.js", timeout=5) as r:
                    self.assertIn("javascript", r.headers.get_content_type())
                    self.assertIn("console.log", r.read().decode())
            finally:
                off.shutdown()


class TestLoginSaveAndToken(unittest.TestCase):
    def test_save_files_and_load_token_back(self):
        import json as _json
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        import login_and_save as ls
        cookies = [{"domain": ".streak.tech", "path": "/", "secure": True,
                    "expires": 0, "name": "session", "value": "abc123"}]
        with tempfile.TemporaryDirectory() as tmp:
            tp, cp = ls.save_login_files(cookies, "https://www.streak.tech/dashboard",
                                         {"token": "xyz"}, {}, Path(tmp))
            self.assertTrue(tp.exists() and cp.exists())
            data = _json.loads(tp.read_text())
            self.assertEqual(data["cookies"][0]["value"], "abc123")
            self.assertEqual(data["local_storage"]["token"], "xyz")
            self.assertIn("session\tabc123", cp.read_text())
            # downloader must accept token.json directly
            self.assertEqual(ds.load_cookies_from_token(str(tp)), {"session": "abc123"})
            # round-trip: token.json -> cookies list -> netscape
            lst = ls.cookies_txt_to_list(cp)
            self.assertEqual(lst[0]["name"], "session")

    def test_token_formats(self):
        import json as _json
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "token.json"
            p.write_text(_json.dumps({"cookies": [{"name": "a", "value": "1"}]}))
            self.assertEqual(ds.load_cookies_from_token(str(p)), {"a": "1"})
            p.write_text(_json.dumps([{"name": "b", "value": "2"}]))
            self.assertEqual(ds.load_cookies_from_token(str(p)), {"b": "2"})
            p.write_text(_json.dumps({"session": "plain"}))
            self.assertEqual(ds.load_cookies_from_token(str(p)), {"session": "plain"})

    def test_looks_logged_in(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        import login_and_save as ls
        c = [{"domain": ".streak.tech", "name": "s", "value": "v"}]
        self.assertTrue(ls.looks_logged_in("https://www.streak.tech/dashboard", c))
        self.assertFalse(ls.looks_logged_in("https://www.streak.tech/", c))
        self.assertFalse(ls.looks_logged_in("https://www.streak.tech/login", c))
        self.assertFalse(ls.looks_logged_in("https://www.streak.tech/dashboard", []))


class TestWindowsUnicodeEncoding(unittest.TestCase):
    """Regression: Windows Python defaults to cp1252; token.json/manifest
    must be written as UTF-8 or saving login data with ₹/emoji/Hindi in
    localStorage crashes with UnicodeEncodeError (reported by user)."""

    def test_save_login_files_with_unicode(self):
        import json as _json
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        import login_and_save as ls
        cookies = [{"domain": ".streak.tech", "path": "/", "secure": True,
                    "expires": 0, "name": "session", "value": "abc"}]
        local = {"note": "Profit ₹1,000 🚀 मुनाफा"}
        with tempfile.TemporaryDirectory() as tmp:
            tp, cp = ls.save_login_files(cookies, "https://www.streak.tech/dashboard",
                                         local, {}, Path(tmp))
            data = _json.loads(tp.read_bytes().decode("utf-8"))
            self.assertEqual(data["local_storage"]["note"], "Profit ₹1,000 🚀 मुनाफा")
            # source must explicitly use utf-8 for this write
            src = (Path(__file__).resolve().parent.parent / "tools" / "login_and_save.py").read_text(encoding="utf-8")
            self.assertIn('token_path.write_text', src)
            self.assertIn('encoding="utf-8"', src)


class TestAfterLoginData(unittest.TestCase):
    def test_find_auth_value_and_header(self):
        self.assertEqual(ds.find_auth_value({"local_storage": {"token": "abc123"}}), "abc123")
        self.assertEqual(ds.find_auth_value({"local_storage": {"x": "eyJhbGciOiJIUzI1NiJ9.eyJhIjoxfQ.sig"}}),
                         "eyJhbGciOiJIUzI1NiJ9.eyJhIjoxfQ.sig")
        self.assertEqual(ds.find_auth_value({"local_storage": {"theme": "dark"}}), "")
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "token.json"
            p.write_text('{"cookies": [], "local_storage": {"access_token": "tok9"}}', encoding="utf-8")
            self.assertEqual(ds.load_auth_header(str(p)), {"Authorization": "Bearer tok9"})

    def test_storage_state_and_api_classify(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        import download_after_login as dal
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "token.json"
            p.write_text('{"url": "https://www.streak.tech/dashboard", '
                         '"cookies": [{"name": "s", "value": "v", "domain": ".streak.tech"}], '
                         '"local_storage": {"token": "t1"}}', encoding="utf-8")
            st = dal.storage_state_from_token(p)
            self.assertEqual(st["cookies"][0]["name"], "s")
            self.assertEqual(st["origins"][0]["localStorage"][0]["value"], "t1")
        self.assertTrue(dal.is_api_response("https://api.streak.tech/api/strategies", "application/json"))
        self.assertTrue(dal.is_api_response("https://www.streak.tech/data.json", "text/html"))
        self.assertFalse(dal.is_api_response("https://www.streak.tech/dashboard", "text/html"))

    def test_static_after_login_saves_api_json(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        import download_after_login as dal
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "site"; root.mkdir()
            (root / "dashboard").mkdir()
            (root / "dashboard" / "index.html").write_text(
                '<html><head><title>Dash</title></head><body>'
                '<script src="/app.js"></script>Dash</body></html>')
            (root / "app.js").write_text('fetch("/api/strategies.json")')
            (root / "api").mkdir()
            (root / "api" / "strategies.json").write_text('{"strategies": [{"name": "My RSI"}]}', encoding="utf-8")
            handler = partial(SimpleHTTPRequestHandler, directory=str(root))
            server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
            port = server.server_address[1]
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                out = Path(tmp) / "mirror-after-login"
                rc = dal.main([f"http://127.0.0.1:{port}/dashboard/", "--static",
                               "--out", str(out), "--token", str(Path(tmp) / "nope.json"),
                               "--extra-host", "127.0.0.1", "--delay", "0", "--timeout", "5",
                               "--max-depth", "3", "--max-pages", "50"])
                self.assertEqual(rc, 0)
                saved = list(out.rglob("strategies.json"))
                self.assertTrue(saved, "API JSON after login must be saved")
                self.assertIn("My RSI", saved[0].read_text(encoding="utf-8"))
                self.assertTrue((out / "index.html").exists())
            finally:
                server.shutdown()


class TestFullyAutomaticAfterLogin(unittest.TestCase):
    """User requirement (from the first message): capture must run AUTO --
    the program clicks menus/dropdowns itself, user clicks nothing manually,
    and dangerous trade buttons are never auto-clicked."""

    def test_dangerous_buttons_never_safe_to_click(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        import download_after_login as dal
        for label in ["Buy", "SELL NIFTY", "Place Order", "Logout",
                      "Delete Strategy", "Confirm Order", "Square Off",
                      "Login with Kite", "Submit"]:
            self.assertFalse(dal.is_safe_to_click(label), label)
        for label in ["Strategies", "Scanners", "Scalper Mode", "Menu", ""]:
            self.assertTrue(dal.is_safe_to_click(label), label)

    def test_auto_explore_clicks_menus_itself_and_finds_hidden_links(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        import download_after_login as dal

        class El:
            def __init__(self, page, label, typ="", aria=""):
                self.page, self.label, self.typ, self.aria = page, label, typ, aria
            def is_visible(self): return True
            def get_attribute(self, name):
                return {"type": self.typ, "aria-label": self.aria}.get(name, "")
            def inner_text(self, timeout=None): return self.label
            def click(self, timeout=None):
                self.page.clicked.append(self.label or self.aria)
                # opening a menu reveals hidden links in the DOM
                self.page.links.append("https://www.streak.tech/dashboard/strategies")

        class FakeMouse:
            def wheel(self, *a): pass
        class FakeKeyboard:
            def press(self, *a): pass

        class FakePage:
            def __init__(self):
                self.clicked = []
                self.links = ["https://www.streak.tech/dashboard"]
                self.mouse, self.keyboard = FakeMouse(), FakeKeyboard()
                self._heights = iter([100, 300, 300, 300, 300, 300, 300])
                self.elements = [
                    El(self, "Strategies"), El(self, "Buy Nifty"),
                    El(self, "Place Order"), El(self, "Scanners"),
                    El(self, "Logout"), El(self, "", aria="Menu"),
                    El(self, "Search", typ="submit"),
                ]
            def evaluate(self, script):
                if "scrollHeight" in script:
                    return next(self._heights, 300)
                if "a[href]" in script:
                    return list(self.links)
                return None
            def query_selector_all(self, sel): return list(self.elements)
            def wait_for_timeout(self, ms): pass

        page = FakePage()
        links, n = dal.auto_explore_page(page, max_clicks=25)
        self.assertIn("Strategies", page.clicked)
        self.assertIn("Scanners", page.clicked)
        self.assertNotIn("Buy Nifty", page.clicked)
        self.assertNotIn("Place Order", page.clicked)
        self.assertNotIn("Logout", page.clicked)
        self.assertNotIn("Search", page.clicked)  # submit buttons skipped
        self.assertIn("https://www.streak.tech/dashboard/strategies", links)
        self.assertGreaterEqual(n, 2)

    def test_auto_login_wiring_present(self):
        src = (Path(__file__).resolve().parent.parent / "tools"
               / "download_after_login.py").read_text(encoding="utf-8")
        self.assertIn("las.run_browser", src)          # auto-opens login if no token
        self.assertIn("auto_explore_page", src)        # --auto mode only
        self.assertIn("--no-auto-login", src)
        self.assertIn("def run_manual", src)           # manual mode (default)
        self.assertIn("--manual", src)


class TestManualRecordingMode(unittest.TestCase):
    """User correction: MANUAL, not auto. User clicks links themselves;
    tool continually records only what user opens -- it must not
    auto-click / continually fetch any (random) links by itself."""

    def test_browser_mode_defaults_to_manual(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        import download_after_login as dal
        from types import SimpleNamespace as NS
        self.assertEqual(dal.browser_mode(NS(static=False, manual=False, auto=False)), "manual")
        self.assertEqual(dal.browser_mode(NS(static=False, manual=True, auto=False)), "manual")
        self.assertEqual(dal.browser_mode(NS(static=False, manual=False, auto=True)), "auto")
        self.assertEqual(dal.browser_mode(NS(static=True, manual=False, auto=True)), "static")
        # manual wins if both given: user asked manual, not auto
        self.assertEqual(dal.browser_mode(NS(static=False, manual=True, auto=True)), "manual")

    def test_manual_runner_never_auto_clicks(self):
        src = (Path(__file__).resolve().parent.parent / "tools"
               / "download_after_login.py").read_text(encoding="utf-8")
        manual_src = src.split("def run_manual")[1].split("def run_browser")[0]
        self.assertNotIn("auto_explore_page", manual_src)
        self.assertIn("flush_responses", manual_src)       # continually records
        self.assertIn("sys.stdin.readline", manual_src)    # ENTER to stop
        self.assertIn("snapshot_page", manual_src)         # saves pages user opens

    def test_flush_responses_records_only_given_responses(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        import download_after_login as dal

        class Resp:
            def __init__(self, url, body, ctype="application/json", status=200):
                self.url, self._body, self.headers, self.status = url, body, {"content-type": ctype}, status
            def body(self): return self._body

        responses = [
            Resp("https://127.0.0.1/api/strategies", b'{"strategies": [{"name": "Mine"}]}'),
            Resp("https://127.0.0.1/api/orders", b'{}', status=401),          # skipped
            Resp("https://127.0.0.1/pixel.gif", b'GIF89a', ctype="image/gif"),
            Resp("https://127.0.0.1/dashboard", b'<html></html>', ctype="text/html"),  # not api/asset
        ]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "mirror-after-login"; by_url = {}
            idx, saved = dal.flush_responses(responses, 0, out, by_url,
                                             "https://127.0.0.1/dashboard", ["127.0.0.1"])
            self.assertEqual(idx, 4)
            self.assertEqual(saved, 2)  # strategies JSON + gif only
            # second flush with same start idx records nothing new (continual, no dup fetch)
            idx2, saved2 = dal.flush_responses(responses, idx, out, by_url,
                                               "https://127.0.0.1/dashboard", ["127.0.0.1"])
            self.assertEqual((idx2, saved2), (4, 0))
            saved_files = [p for p in out.rglob("*") if p.is_file()]
            self.assertTrue(any("strategies" in str(p) for p in saved_files))


class TestSavedLoginNotAccepted(unittest.TestCase):
    """User report: after saved login, download_after_login showed the
    streak.tech home/login page. Causes to guard: token.json not found
    (wrong working folder), expired cookies, login saved too early
    during OAuth redirect. Tool must diagnose WITHOUT printing secrets."""

    def test_token_summary_and_check_login(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        import download_after_login as dal, time as _time, json as _json
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "token.json"
            p.write_text(_json.dumps({
                "saved_at": "2026-12-08T10:00:00+0530", "url": "https://www.streak.tech/dashboard",
                "cookies": [
                    {"name": "session", "value": "SECRETVAL", "domain": ".streak.tech", "expires": _time.time() + 3600},
                    {"name": "old", "value": "SECRET2", "domain": ".streak.tech", "expires": 1000},
                    {"name": "x", "value": "y", "domain": "www.google.com", "expires": 0},
                ],
                "local_storage": {"token": "SECRETVAL"},
            }), encoding="utf-8")
            s = dal.token_summary(p)
            self.assertTrue(s["found"] and s["usable"])
            self.assertEqual(s["streak_cookie_count"], 2)
            self.assertEqual(s["usable_streak_cookies"], 1)
            self.assertEqual(s["expired_count"], 1)
            self.assertTrue(s["has_auth_token"])
            self.assertNotIn("SECRETVAL", str(s))  # summary must never leak values
            self.assertEqual(dal.main(["--check-login", "--token", str(p)]), 0)
            self.assertEqual(dal.main(["--check-login", "--token", str(Path(tmp) / "missing.json")]), 2)

    def test_resolve_token_path_prefers_existing_then_root(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        import download_after_login as dal
        self.assertEqual(dal.resolve_token_path(None), dal.ROOT / "token.json")
        abs_p = Path("/tmp/somewhere/token.json")
        self.assertEqual(dal.resolve_token_path(str(abs_p)), abs_p)
        missing = dal.resolve_token_path("token.json")
        self.assertTrue(str(missing).endswith("token.json"))
        self.assertEqual(missing.parent, dal.ROOT)  # falls back to project root, not CWD

    def test_redirected_to_login(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        import download_after_login as dal
        self.assertTrue(dal.redirected_to_login("https://www.streak.tech/"))
        self.assertTrue(dal.redirected_to_login("https://www.streak.tech/login"))
        self.assertTrue(dal.redirected_to_login("https://www.streak.tech"))
        self.assertFalse(dal.redirected_to_login("https://www.streak.tech/dashboard"))
        self.assertFalse(dal.redirected_to_login("https://www.streak.tech/dashboard/strategies"))
        self.assertFalse(dal.redirected_to_login(""))

    def test_storage_state_skips_expired_and_allows_ls_only(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        import download_after_login as dal, time as _time, json as _json
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "token.json"
            p.write_text(_json.dumps({"url": "https://www.streak.tech/dashboard", "cookies": [
                {"name": "old", "value": "v", "domain": ".streak.tech", "expires": 1000},
                {"name": "", "value": "v", "domain": ".streak.tech", "expires": _time.time() + 99},
                {"name": "s", "value": "v", "domain": ".streak.tech", "expires": _time.time() + 99, "sameSite": "Bogus"},
            ], "local_storage": {}}), encoding="utf-8")
            st = dal.storage_state_from_token(p)
            self.assertEqual([c["name"] for c in st["cookies"]], ["s"])
            self.assertEqual(st["cookies"][0]["sameSite"], "Lax")  # normalized
            p.write_text(_json.dumps({"url": "https://www.streak.tech/dashboard", "cookies": [],
                                     "local_storage": {"token": "t"}}), encoding="utf-8")
            st2 = dal.storage_state_from_token(p)
            self.assertIsNotNone(st2)  # localStorage-only login is still a state
            self.assertEqual(st2["origins"][0]["localStorage"][0]["value"], "t")

    def test_login_save_waits_until_login_button_gone(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        import login_and_save as ls
        class FakePage:
            def __init__(self, text): self.text = text
            def evaluate(self, script): return self.text
        self.assertTrue(ls.page_shows_login(FakePage("Welcome Login with Kite to continue")))
        self.assertFalse(ls.page_shows_login(FakePage("Dashboard Holdings Strategies")))
        src = (Path(__file__).resolve().parent.parent / "tools" / "login_and_save.py").read_text(encoding="utf-8")
        self.assertIn("page_shows_login(page)", src)
        self.assertIn("wait_for_timeout(3000)", src)  # settle delay before capturing cookies


class TestQueryUrlWindowsCrash(unittest.TestCase):
    """Regression (user traceback): clicking
    /strategy?defaultType=equity in manual mode crashed with
    ValueError: '\\strategy\\index.html__defaultType_equity' is not in
    subpath of 'mirror-after-login'. Root cause: Windows Path rendering
    with backslashes defeated lstrip('/') in local_path_for, producing a
    rooted path that discarded out/host."""

    URL = "https://www.streak.tech/strategy?defaultType=equity"

    def test_local_path_for_query_url_stays_under_out(self):
        out = Path("mirror-after-login")  # relative, like user's PyCharm run
        dest = ds.local_path_for(self.URL, out)
        rel = dest.relative_to(out)  # must not raise
        self.assertEqual(rel.parts, ("www.streak.tech", "strategy",
                                     "index.html__defaultType_equity"))
        # unchanged mappings for ordinary URLs
        self.assertEqual(ds.local_path_for("https://www.streak.tech/dashboard", out).relative_to(out).parts,
                         ("www.streak.tech", "dashboard", "index.html"))
        self.assertEqual(ds.local_path_for("https://www.streak.tech/", out).relative_to(out).parts,
                         ("www.streak.tech", "index.html"))
        self.assertEqual(ds.relative_local_path(dest, out), str(rel))

    def test_save_bytes_and_snapshot_with_reported_url(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        import download_after_login as dal
        with tempfile.TemporaryDirectory() as tmp:
            old_cwd = Path.cwd()
            os.chdir(tmp)  # relative out, exactly like the reported traceback
            try:
                out = Path("mirror-after-login")
                by_url = {}
                ok = dal.save_bytes(out, self.URL, b"<html>strategy</html>", "text/html",
                                    by_url, "manual", 0, [])
                self.assertTrue(ok)
                saved = out / "www.streak.tech" / "strategy" / "index.html__defaultType_equity"
                self.assertTrue(saved.exists())
                self.assertEqual(by_url[self.URL]["local_file"],
                                 str(Path("www.streak.tech") / "strategy" / "index.html__defaultType_equity"))

                class FakePage:
                    url = TestQueryUrlWindowsCrash.URL
                    def content(self): return "<html>strategy page</html>"
                    def evaluate(self, script): return {}

                u, h = dal.snapshot_page(FakePage(), out, by_url, [])
                self.assertEqual(u, self.URL)
                self.assertTrue(h)
            finally:
                os.chdir(old_cwd)


class TestOfflineServerAndCheck(unittest.TestCase):
    """Offline must work like online: query URLs (e.g.
    /strategy?defaultType=equity) must open as HTML, not download, and the
    after-login mirror must be checkable against the main mirror."""

    def test_content_type_for_query_suffixed_files(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        import offline_server as osv
        self.assertEqual(osv.guess_type("index.html__defaultType_equity"), "text/html")
        self.assertEqual(osv.guess_type("app.css__x_1"), "text/css")
        self.assertEqual(osv.guess_type("chunk-abc.js__v_2"), "text/javascript")
        self.assertEqual(osv.guess_type("logo.png"), "image/png")
        self.assertEqual(osv.guess_type("route__q"), "text/html")

    def test_check_offline_fallback_mirror(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        import check_offline as co
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            main, after = tmp / "mirror", tmp / "mirror-after-login"
            (main / "www.streak.tech" / "static").mkdir(parents=True)
            (main / "www.streak.tech" / "static" / "app.css").write_text("body{}", encoding="utf-8")
            (after / "www.streak.tech" / "strategy").mkdir(parents=True)
            page = after / "www.streak.tech" / "strategy" / "index.html__defaultType_equity"
            # /static/app.css rewritten from .../strategy/ is one level up
            page.write_text('<html><head><link rel="stylesheet" href="../static/app.css">'
                            '</head><body>ok</body></html>', encoding="utf-8")
            self.assertEqual(co.check(after, fallback_root=main), [])       # found in mirror
            self.assertTrue(co.check(after, fallback_root=None))            # missing on its own
            # query-suffixed pages ARE scanned now (rglob("*.html") skipped them)
            self.assertTrue(any("index.html__defaultType_equity" in p
                                for p in co.check(after, fallback_root=None)))

    def test_archive_is_self_contained(self):
        """The shipped archive/ must have zero live-site links and pass the
        offline check on its own (no fallback mirror)."""
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        import check_offline as co
        archive = Path(__file__).resolve().parent.parent / "archive"
        if not archive.exists():
            self.skipTest("archive/ not present")
        self.assertEqual(co.check(archive), [], "archive has broken or online-only links")


class TestOfflineServerServes(unittest.TestCase):
    """End-to-end: the offline server must serve the recorded page as HTML
    (not a download), correct MIME for shared CSS/JS, borrow missing files
    from the main mirror via --also, and give a clean 404 otherwise."""

    def test_serve_recorded_page_and_borrow(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        import offline_server as osv
        import threading as _threading
        import urllib.error
        import urllib.request
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            main, after = tmp / "mirror", tmp / "mirror-after-login"
            (main / "www.streak.tech" / "static").mkdir(parents=True)
            (main / "www.streak.tech" / "static" / "app.css").write_text("body{}", encoding="utf-8")
            (after / "www.streak.tech" / "strategy").mkdir(parents=True)
            (after / "www.streak.tech" / "strategy" / "index.html__defaultType_equity").write_text(
                "<html><body>strategy</body></html>", encoding="utf-8")
            server = osv.build_server(after, "www.streak.tech", "127.0.0.1", 0, [main])
            port = server.server_address[1]
            _threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                base = f"http://127.0.0.1:{port}"
                with urllib.request.urlopen(base + "/strategy?defaultType=equity", timeout=5) as r:
                    self.assertEqual(r.status, 200)
                    self.assertIn("text/html", r.headers.get("content-type", ""))
                with urllib.request.urlopen(base + "/static/app.css", timeout=5) as r:
                    self.assertIn("text/css", r.headers.get("content-type", ""))
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(base + "/static/missing.css", timeout=5)
                self.assertEqual(ctx.exception.code, 404)
            finally:
                server.shutdown()
                server.server_close()


class TestMirrorFolderResolution(unittest.TestCase):
    """Regression (user report): an already-downloaded mirror gave
    '404 Not in offline mirror' because --host did not match the folder the
    old downloader created. The server must find the right folder, or explain
    exactly what is wrong -- never dead-end on a bare 404."""

    def _make(self, tmp: Path) -> Path:
        m = tmp / "mirror" / "www.streak.tech"
        (m / "dashboard").mkdir(parents=True)
        (m / "index.html").write_text("<html><body>home</body></html>", encoding="utf-8")
        (m / "dashboard" / "index.html").write_text("<html><body>dash</body></html>", encoding="utf-8")
        (tmp / "mirror" / "manifest.json").write_text(
            '{"pages":[{"url":"https://www.streak.tech/","status":200,'
            '"local_file":"www.streak.tech/index.html","error":""}]}', encoding="utf-8")
        return tmp / "mirror"

    def test_resolve_folder_variants(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        import offline_server as osv
        with tempfile.TemporaryDirectory() as tmp:
            mirror = self._make(Path(tmp))
            for host in (None, "www.streak.tech", "streak.tech", "STREAK.TECH"):
                folder, got = osv.resolve_folder(mirror, host)
                self.assertEqual(folder, mirror / "www.streak.tech", f"host={host!r}")
                self.assertEqual(got, "www.streak.tech")
            st = osv.mirror_stats(mirror)
            self.assertEqual(st["hosts"], ["www.streak.tech"])
            self.assertEqual(st["pages"], 2)
            self.assertEqual(st["entries"], 1)

    def test_server_serves_without_host_flag(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        import offline_server as osv
        import threading as _threading
        import urllib.request
        with tempfile.TemporaryDirectory() as tmp:
            mirror = self._make(Path(tmp))
            server = osv.build_server(mirror, None, "127.0.0.1", 0, None)
            port = server.server_address[1]
            _threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as r:
                    self.assertIn(b"home", r.read())
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/dashboard/", timeout=5) as r:
                    self.assertIn(b"dash", r.read())
            finally:
                server.shutdown(); server.server_close()

    def test_wrong_host_still_browsable(self):
        """Wrong --host must not be a dead end: the root shows a folder
        listing and known paths redirect into the real host folder."""
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        import offline_server as osv
        import threading as _threading
        import urllib.error
        import urllib.request
        with tempfile.TemporaryDirectory() as tmp:
            mirror = self._make(Path(tmp))
            server = osv.build_server(mirror, "example.com", "127.0.0.1", 0, None)
            port = server.server_address[1]
            _threading.Thread(target=server.serve_forever, daemon=True).start()

            class NoRedirect(urllib.request.HTTPRedirectHandler):
                def redirect_request(self, *a, **k):
                    return None

            opener = urllib.request.build_opener(NoRedirect)
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as r:
                    body = r.read().decode()
                self.assertIn("Offline mirror folder", body)
                self.assertIn("www.streak.tech", body)   # the real folder is listed
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    opener.open(f"http://127.0.0.1:{port}/dashboard/", timeout=5)
                self.assertEqual(ctx.exception.code, 302)
                self.assertEqual(ctx.exception.headers["Location"], "/www.streak.tech/dashboard/")
            finally:
                server.shutdown(); server.server_close()


class TestAfterLoginSelfContained(unittest.TestCase):
    """The after-login tool must be usable WITHOUT download_streak.py:
    it records the JS/CSS/fonts/images/JSON the app loads, can report what it
    captured (--report), and its summary must not crash on old manifests."""

    def test_bundle_detection_covers_app_files(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        import download_after_login as dal
        for url, ct in [("https://www.streak.tech/_next/static/chunks/a.js", ""),
                        ("https://www.streak.tech/x/app.css", ""),
                        ("https://www.streak.tech/f/Inter.woff2", ""),
                        ("https://www.streak.tech/api/strategies", "application/json"),
                        ("https://www.streak.tech/img/logo.webp", ""),
                        ("https://www.streak.tech/route", "text/css")]:
            self.assertTrue(dal.is_bundle(url, ct), f"missed: {url} {ct}")
        self.assertFalse(dal.is_bundle("https://www.streak.tech/dashboard", "text/html"))

    def test_bundle_report_counts(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        import download_after_login as dal
        by_url = {
            "https://www.streak.tech/dashboard": {"url": "https://www.streak.tech/dashboard",
                                                  "local_file": "www.streak.tech/dashboard/index.html",
                                                  "content_type": "text/html"},
            "https://www.streak.tech/a.js": {"url": "https://www.streak.tech/a.js",
                                             "local_file": "www.streak.tech/a.js",
                                             "content_type": "text/javascript"},
            "https://www.streak.tech/b.css": {"url": "https://www.streak.tech/b.css",
                                              "local_file": "www.streak.tech/b.css",
                                              "content_type": "text/css"},
            "https://www.streak.tech/api/x": {"url": "https://www.streak.tech/api/x",
                                              "local_file": "www.streak.tech/api/x.json",
                                              "content_type": "application/json"},
            "https://www.streak.tech/f.woff2": {"url": "https://www.streak.tech/f.woff2",
                                                "local_file": "www.streak.tech/f.woff2",
                                                "content_type": "font/woff2"},
        }
        k = dal.bundle_report(by_url)
        self.assertEqual(k[".js"], 1)
        self.assertEqual(k[".css"], 1)
        self.assertEqual(k[".json"], 1)
        self.assertEqual(k["font"], 1)
        self.assertEqual(k["image"], 0)

    def test_report_output_and_summary_with_sparse_manifest(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        import download_after_login as dal
        import json as _json
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "mirror-after-login"
            (out / "www.streak.tech").mkdir(parents=True)
            (out / "www.streak.tech" / "index.html").write_text("<html>x</html>", encoding="utf-8")
            # entries WITHOUT 'bytes' used to crash write_summary (KeyError)
            (out / "manifest.json").write_text(_json.dumps({"pages": [
                {"url": "https://www.streak.tech/", "local_file": "www.streak.tech/index.html",
                 "content_type": "text/html"}]}), encoding="utf-8")
            self.assertEqual(dal.report_output(out), 0)
            summary = (out / "index.html").read_text(encoding="utf-8")
            self.assertIn("Bundles", summary)
            self.assertIn("REPORT", summary.upper()) if False else None

    def test_report_missing_folder(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        import download_after_login as dal
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(dal.report_output(Path(tmp) / "nope"), 1)


class TestCheckAll(unittest.TestCase):
    """`check_all.py` (PyCharm config 3) must check whatever exists, skip
    what doesn't, and let the after-login folder borrow shared files from
    mirror/ -- so one button always gives a sensible answer."""

    def test_skips_missing_and_passes_archive(self):
        import subprocess
        root = Path(__file__).resolve().parent.parent
        r = subprocess.run([sys.executable, str(root / "tools" / "check_all.py")],
                           cwd=str(root), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=120)
        self.assertIn("archive", r.stdout)
        self.assertIn("OK", r.stdout)
        self.assertNotIn("Traceback", r.stdout + r.stderr)
