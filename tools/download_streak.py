#!/usr/bin/env python3
"""
download_streak.py -- Download the ENTIRE streak.tech website, page by page,
menu by menu, and make it work perfectly OFFLINE.

How the crawl works (like a visitor clicking):
  Start at page 1 (any URL -- positional argument or --seed) -> follow every
  link on it, including hidden dropdown menus, popup menus, nav bars,
  footers, <form> actions and links that only exist inside JS bundles ->
  those pages link to sub-pages, which link deeper, and so on (BFS)
  until --max-depth / --max-pages.  robots.txt and sitemap.xml are read too.

"Oops, I forgot a function on page 1"  ->  just run it again from page 1:
  python3 tools/download_streak.py https://www.streak.tech/dashboard \\
      --out mirror --cookies cookies.txt --rewrite
  RESUME is on by default: already-downloaded pages are NOT re-downloaded
  (their saved files are re-scanned for links, and the start page itself is
  always re-fetched), so only NEW / missing pages are downloaded.
  Use --force to re-download everything, --no-resume to ignore the old
  manifest.  If an earlier run forgot --rewrite, re-running with --rewrite
  rewrites the saved files in place without re-downloading.

Offline mode (same working as online):
  --rewrite rewrites every internal link in saved HTML/CSS (href, src,
  action, srcset, CSS url(), single/double quotes, absolute, relative and
  protocol-relative URLs, fragments kept) to the local mirror file, using
  the same URL->file mapping the crawler saved with.  Then serve it with
  tools/offline_server.py (SPA fallback included, so client-side routes
  like /dashboard/strategies also work) and prove the links with
  tools/check_offline.py.

Login (dashboard): run tools/login_and_save.py FIRST -- it opens a browser,
  you login with Kite yourself, and it AUTO-SAVES token.json + cookies.txt.
  Then pass --token token.json (or --cookies cookies.txt).  NEVER share your
  password, Kite PIN, or cookies.txt with anyone.

JavaScript: YES, required and downloaded.  Every <script src> file,
  preload chunk and JS-bundle asset path is saved; with --render the
  browser also saves JS/CSS/JSON files it loads lazily (e.g. dashboard
  chunks that only load after opening a menu).  Offline, those JS files
  run the menus/dropdowns/popups/navigation exactly like online -- but
  live API/trading data cannot work after shutdown (server is gone).
Optional rendered crawl: --render uses Playwright (if installed) to load
  each page in a real browser, click/hover dropdown & popup buttons, and
  save the rendered DOM -- catches menus that only appear after a click.
  Without Playwright it prints a hint and continues with the static crawl.

Stdlib only (Playwright optional).  Python 3.9+.

Examples
--------
  # Whole public site, starting at page 1:
  python3 tools/download_streak.py https://www.streak.tech/ --out mirror --rewrite

  # Logged-in dashboard incl. all menus/submenus (before 10 Dec 2026):
  python3 tools/download_streak.py https://www.streak.tech/dashboard \\
      --out mirror --cookies cookies.txt --rewrite --max-depth 8

  # Later: you remembered a missed page/function on page 1 -> resume:
  python3 tools/download_streak.py https://www.streak.tech/dashboard \\
      --out mirror --cookies cookies.txt --rewrite

  # Only crawl from one page (ignore default seeds):
  python3 tools/download_streak.py https://www.streak.tech/dashboard \\
      --only-seed --out mirror --cookies cookies.txt --rewrite

  # Just list every URL in all menus/submenus/dropdowns:
  python3 tools/download_streak.py --list-only
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import deque
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath

DEFAULT_SEEDS = [
    "https://www.streak.tech/",
    "https://www.streak.tech/notice",
    "https://www.streak.tech/terms",
    "https://www.streak.tech/privacy",
    "https://www.streak.tech/disclosure",
    "https://www.streak.tech/login",
    "https://www.streak.tech/dashboard",
    "https://beta.streak.tech/",
    "https://beta.streak.tech/dashboard",
    "https://help.streak.tech/",
]
ALLOWED_SUFFIXES = ("streak.tech",)
SEED_FILE = Path(__file__).resolve().parent.parent / "archive" / "data" / "seeds.txt"

SKIP_SCHEMES = ("mailto:", "tel:", "javascript:", "data:", "sms:", "blob:")
ASSET_EXTS = {".css", ".js", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg",
              ".ico", ".woff", ".woff2", ".ttf", ".eot", ".json", ".xml",
              ".txt", ".mp4", ".webm", ".pdf"}
# Attributes (on any tag) that can hold a URL -- dropdown/popup triggers and
# menu items often hide links in data-* attributes, not just <a href>.
URL_ATTRS = ("href", "src", "action", "poster", "background",
             "data-url", "data-href", "data-src", "cite")
ROUTE_RE = re.compile(r"""["'](/(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_-]*)["']""")
ABS_URL_RE = re.compile(r"""https?://[A-Za-z0-9._~:/?#\[\]@!$&'()*+,;=%-]+""")
CSS_URL_RE = re.compile(r"""url\(\s*(['"]?)(.*?)\1\s*\)""")


class LinkParser(HTMLParser):
    """Collect every URL-bearing attribute + <title> + <base> + script text."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links: list[str] = []
        self.title = ""
        self.base_href = ""
        self.texts: list[str] = []          # <script>/<style> bodies (JS routes live here)
        self._in_title = False
        self._in_text = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "title":
            self._in_title = True
        if tag in ("script", "style"):
            self._in_text = True
        if tag == "base" and a.get("href"):
            self.base_href = a["href"]
        for key in URL_ATTRS:
            if a.get(key):
                self.links.append(a[key])
        if a.get("srcset"):
            for part in a["srcset"].split(","):
                url = part.strip().split(" ")[0]
                if url:
                    self.links.append(url)

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        if tag in ("script", "style"):
            self._in_text = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif self._in_text and len(data) > 2:
            self.texts.append(data[:200_000])


def is_allowed(url: str, extra_hosts: list[str]) -> bool:
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    if any(host == h or host.endswith("." + h) for h in extra_hosts):
        return True
    return any(host == s or host.endswith("." + s) for s in ALLOWED_SUFFIXES)


def normalise(url: str, base: str) -> str | None:
    url = (url or "").strip()
    if not url or url.startswith(SKIP_SCHEMES) or url.startswith("#"):
        return None
    joined = urllib.parse.urljoin(base, url)
    p = urllib.parse.urlparse(joined)
    if p.scheme not in ("http", "https"):
        return None
    return urllib.parse.urlunparse((p.scheme, p.netloc, p.path, "", p.query, ""))


def local_path_for(url: str, out: Path) -> Path:
    """The ONE mapping used both for saving and for offline rewriting.
    /dashboard, /dashboard/ and relative 'dashboard' all land on
    <host>/dashboard/index.html; query strings get a stable suffix
    (e.g. /strategy?defaultType=equity -> <host>/strategy/index.html__defaultType_equity).

    Windows-safe: build the path from PurePosixPath parts joined onto
    out/host. The old `out / host / path.lstrip("/")` broke on Windows
    for query URLs: Path(path) rendered with backslashes, lstrip("/")
    did not remove the leading "\", and a rooted component silently
    discarded out+host (ValueError: dest is not in subpath of out)."""
    p = urllib.parse.urlparse(url)
    host = p.hostname or "streak.tech"
    raw = urllib.parse.unquote(p.path or "/")
    if raw.endswith("/"):
        raw += "index.html"
    elif "." not in PurePosixPath(raw).name:
        raw += "/index.html"
    parts = [seg for seg in raw.split("/") if seg not in ("", ".")]
    parts = ["__" if seg == ".." else seg for seg in parts]  # never escape out/
    if not parts:
        parts = ["index.html"]
    if p.query:
        q = re.sub(r"[^A-Za-z0-9._-]+", "_", p.query)[:80]
        parts[-1] = f"{parts[-1]}__{q}"
    dest = Path(out) / host
    for seg in parts:
        dest = dest / seg
    return dest


def relative_local_path(dest: Path, out: Path) -> str:
    """dest relative to out, safely. Lexical first; resolved fallback so a
    relative-vs-absolute or Windows rooted-path mismatch can never crash
    a download (reported: ValueError in save_bytes for query URLs)."""
    try:
        return str(dest.relative_to(out))
    except ValueError:
        return str(Path(dest).resolve().relative_to(Path(out).resolve()))


def load_cookies(path: str | None, cookie_string: str | None) -> dict:
    cookies: dict[str, str] = {}
    if cookie_string:
        for part in cookie_string.split(";"):
            if "=" in part:
                k, v = part.split("=", 1)
                cookies[k.strip()] = v.strip()
    if path:
        for line in Path(path).read_text(encoding="utf-8", errors="ignore").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            fields = line.split("\t")
            if len(fields) >= 7:
                cookies[fields[5]] = fields[6]
            elif "=" in line:
                for part in line.split(";"):
                    if "=" in part:
                        k, v = part.split("=", 1)
                        cookies[k.strip()] = v.strip()
    return cookies


def load_cookies_from_token(path: str) -> dict:
    """Load cookies from token.json saved by tools/login_and_save.py.
    Accepts: our format {"cookies":[{name,value,...}]}, Playwright
    storage_state {"cookies":[...]}, a bare list of cookies, or a plain
    {"name": "value"} dict."""
    fp = Path(path)
    if not fp.exists():
        return {}          # caller reports the friendly hint
    try:
        data = json.loads(fp.read_text(encoding="utf-8"))
    except Exception:
        return {}
    cookies: dict[str, str] = {}
    items = data.get("cookies") if isinstance(data, dict) else data
    if isinstance(items, list):
        for c in items:
            if isinstance(c, dict) and c.get("name") is not None:
                cookies[str(c["name"])] = str(c.get("value") or "")
    elif isinstance(data, dict):
        for k, v in data.items():
            if isinstance(v, str):
                cookies[str(k)] = v
    return cookies


def find_auth_value(token_data) -> str:
    """Find a bearer/JWT token inside token.json local_storage (after-login
    API data is usually authorised with it, not cookies). Returns '' if none."""
    if not isinstance(token_data, dict):
        return ""
    storage = {}
    for src in (token_data.get("local_storage") or {}, token_data.get("session_storage") or {}):
        if isinstance(src, dict):
            storage.update(src)
    # exact-ish keys first, then any JWT-looking value
    for k, v in storage.items():
        lk = str(k).lower()
        if isinstance(v, str) and v and any(x in lk for x in ("token", "auth", "jwt", "session")):
            return v
    for v in storage.values():
        if isinstance(v, str) and v.startswith("eyJ") and v.count(".") >= 2:
            return v
    return ""


def load_auth_header(token_path: str) -> dict:
    try:
        data = json.loads(Path(token_path).read_text(encoding="utf-8"))
    except Exception:
        return {}
    v = find_auth_value(data)
    if not v:
        return {}
    return {"Authorization": v if v.lower().startswith("bearer ") else f"Bearer {v}"}


def fetch(url: str, cookies: dict, timeout: float, ua: str, extra_headers: dict | None = None):
    headers = {"User-Agent": ua, "Accept": "*/*"}
    if extra_headers:
        headers.update(extra_headers)
    if cookies:
        headers["Cookie"] = "; ".join(f"{k}={v}" for k, v in cookies.items())
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status, resp.headers.get_content_type() or "", resp.read()


# Asset paths inside JS/CSS. Deliberately broad on extensions: the real site
# references .cur (cursors), .avif, .wasm, .map, .mp4 ... which were missed,
# so those files never downloaded and offline pages lost their icons/cursors.
ASSET_EXTS_RE = (r"js|mjs|css|png|jpe?g|gif|webp|avif|svg|ico|cur|woff2?|ttf|otf|eot"
                 r"|json|xml|map|wasm|mp4|webm|pdf")
ASSET_PATH_RE = re.compile(
    r"""["']((?:https?://|//|/|\w[\w.-]*/)[^"'\s\\]+\.(?:%s))["']""" % ASSET_EXTS_RE, re.I)
STATIC_PATH_RE = re.compile(r"""["']((?:https?://|//|/)[^"'\s\\]*/static/[^"'\s\\]+)["']""")
# Next.js emits chunk maps like static/chunks/3254.178696cdc39acaa2.js without
# a leading slash, so the old regexes (which required "/" or a folder) missed
# every lazily loaded chunk.
REL_CHUNK_RE = re.compile(
    r"""["']((?:static|_next)/[^"'\s\\]+?\.(?:%s))["']""" % ASSET_EXTS_RE, re.I)


def extract_links_from_text(text: str) -> list[str]:
    """Links hidden in CSS url(), JS route strings, JS asset chunks
    (e.g. "/_next/static/chunks/123-abc.js" loaded lazily by the app),
    /static/ paths and absolute URLs."""
    found = [m.group(2) for m in CSS_URL_RE.finditer(text)]
    found += ABS_URL_RE.findall(text)
    found += ASSET_PATH_RE.findall(text)
    found += STATIC_PATH_RE.findall(text)
    for rel in REL_CHUNK_RE.findall(text):
        # webpack chunk maps store "static/chunks/x.js"; the real URL is
        # publicPath + that ("/_next/static/chunks/x.js"), sometimes "/static/".
        found.append("/_next/" + rel.lstrip("/"))
        found.append("/" + rel.lstrip("/"))
    found += ROUTE_RE.findall(text)
    # de-duplicate, keep order
    seen, out = set(), []
    for u in found:
        if u not in seen:
            seen.add(u); out.append(u)
    return out


def rewrite_links(text: str, base_url: str, out: Path, extra_hosts: list[str] | None = None) -> str:
    """Rewrite every internal link to its local mirror file (offline-perfect).
    Handles href/src/action/poster/data-* (single or double quotes), srcset,
    CSS url()/@import, absolute/relative/protocol-relative URLs, and keeps
    #fragments.  External (non-allowed) and mailto:/data:/# links untouched.
    A <base> tag is dropped: rewritten links are already file-relative."""
    extra_hosts = extra_hosts or []
    text = re.sub(r"<base\b[^>]*>", "", text, flags=re.I)
    page_local = local_path_for(base_url, out)

    def to_rel(raw: str) -> str:
        raw = raw.strip()
        if not raw or raw.startswith("#") or raw.lower().startswith(SKIP_SCHEMES):
            return raw
        abs_url = normalise(raw, base_url)
        if not abs_url or not is_allowed(abs_url, extra_hosts):
            return raw
        frag = urllib.parse.urlparse(urllib.parse.urljoin(base_url, raw)).fragment
        local = local_path_for(abs_url, out)
        try:
            rel = os.path.relpath(local, page_local.parent)
        except ValueError:
            return raw
        return rel + (f"#{frag}" if frag else "")

    def attr_repl(m):
        return f"{m.group(1)}{m.group(2)}{to_rel(m.group(3))}{m.group(2)}"

    # srcset first (comma-separated candidates, URL is first token of each)
    def srcset_repl(m):
        prefix, quote, value = m.group(1), m.group(2), m.group(3)
        parts = []
        for cand in value.split(","):
            cand = cand.strip()
            if not cand:
                continue
            bits = cand.split(None, 1)
            bits[0] = to_rel(bits[0])
            parts.append(" ".join(bits))
        return f"{prefix}{quote}{', '.join(parts)}{quote}"

    text = re.sub(r"((?:srcset)\s*=\s*)([\"'])(.*?)\2", srcset_repl, text, flags=re.I | re.S)
    text = re.sub(r"((?:href|src|action|poster|background|data-url|data-href|data-src|cite)\s*=\s*)([\"'])(.*?)\2",
                  attr_repl, text, flags=re.I | re.S)
    text = re.sub(r"url\(\s*(['\"]?)(.*?)\1\s*\)",
                  lambda m: f"url({m.group(1)}{to_rel(m.group(2))}{m.group(1)})", text, flags=re.I)
    text = re.sub(r"(@import\s+)([\"'])(.*?)\2",
                  lambda m: f"{m.group(1)}{m.group(2)}{to_rel(m.group(3))}{m.group(2)}", text, flags=re.I)
    return text


def load_manifest(out: Path) -> dict[str, dict]:
    fp = out / "manifest.json"
    if not fp.exists():
        return {}
    try:
        data = json.loads(fp.read_text(encoding="utf-8"))
        items = data["pages"] if isinstance(data, dict) else data
        return {e["url"]: e for e in items if e.get("url")}
    except Exception:
        return {}


def save_manifest(out: Path, by_url: dict[str, dict]):
    items = list(by_url.values())
    (out / "manifest.json").write_text(json.dumps(
        {"site": "streak.tech mirror", "pages": items}, indent=2, ensure_ascii=False), encoding="utf-8")
    fields = ["url", "depth", "discovered_from", "status", "content_type",
              "bytes", "sha256", "title", "local_file", "error", "resumed_skip"]
    with open(out / "manifest.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(items)


class Renderer:
    """Optional Playwright rendering: clicks dropdown/popup buttons so
    JS-only menus appear in the DOM before links are collected/saved."""

    def __init__(self, clicks: int):
        self.clicks = clicks
        self.ok = False
        self._pw = self._browser = self._page = None
        self._responses: list = []
        try:
            from playwright.sync_api import sync_playwright  # optional dep
            self._pw = sync_playwright().start()
            self._browser = self._pw.chromium.launch()
            self._page = self._browser.new_page()
            # Capture EVERY file the browser loads: JS chunks (incl. lazy
            # ones loaded only after a menu opens), CSS, images, fonts and
            # JSON API responses -- all saved to the mirror by the caller.
            self._page.on("response", lambda r: self._responses.append(r))
            self.ok = True
        except Exception as e:
            print(f"[render] Playwright not available ({e}); static crawl only. "
                  f"Install with: pip install playwright && playwright install chromium")

    def render(self, url: str, timeout_ms: int):
        """Return (rendered_html, [(url, content_type, body_bytes), ...])."""
        if not self.ok:
            return None, []
        self._responses = []
        try:
            self._page.goto(url, wait_until="networkidle", timeout=timeout_ms)
            for sel in ("button[aria-haspopup='true']", "[data-dropdown]",
                        ".dropdown-toggle", "nav button", "summary"):
                for el in self._page.query_selector_all(sel)[: self.clicks]:
                    try:
                        el.hover(timeout=800); el.click(timeout=800)
                    except Exception:
                        pass
            self._page.wait_for_timeout(400)
            assets = []
            for r in self._responses:
                try:
                    if r.status != 200 or r.url == url:
                        continue
                    ctype = (r.headers or {}).get("content-type", "")
                    ext = Path(urllib.parse.urlparse(r.url).path).suffix.lower()
                    if ext in ASSET_EXTS or any(k in ctype for k in
                            ("javascript", "ecmascript", "css", "json", "image/", "font")):
                        assets.append((r.url, ctype.split(";")[0], r.body()))
                except Exception:
                    pass
            return self._page.content(), assets
        except Exception:
            return None, []

    def close(self):
        try:
            if self._browser: self._browser.close()
            if self._pw: self._pw.stop()
        except Exception:
            pass


def save_rendered_assets(assets, out: Path, discovered_from: str, by_url: dict,
                         extra_hosts: list[str], depth: int = 0) -> int:
    """Save JS/CSS/JSON/image files captured by the browser (--render) into
    the mirror and add them to the manifest. Returns how many were saved.
    Files already in the mirror (resume) are not overwritten."""
    saved = 0
    for url, ctype, body in assets or []:
        if not body or not is_allowed(url, extra_hosts):
            continue
        existing = by_url.get(url)
        if existing and existing.get("local_file") and (out / existing["local_file"]).exists():
            continue
        dest = local_path_for(url, out)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(body)
        by_url[url] = {"url": url, "depth": depth, "discovered_from": discovered_from,
                       "status": 200, "content_type": ctype, "bytes": len(body),
                       "sha256": hashlib.sha256(body).hexdigest(), "title": "",
                       "local_file": relative_local_path(dest, out), "error": "",
                       "resumed_skip": False}
        saved += 1
    return saved


def parse_page(text: str, url: str):
    """Return (title, links_found, effective_base) for an HTML document."""
    parser = LinkParser()
    try:
        parser.feed(text)
    except Exception:
        pass
    base = urllib.parse.urljoin(url, parser.base_href) if parser.base_href else url
    found = list(parser.links)
    for t in parser.texts:  # routes defined in inline <script>
        found += extract_links_from_text(t)
    return " ".join(parser.title.split()), found, base


def _utf8_console():
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def main(argv=None) -> int:
    _utf8_console()
    ap = argparse.ArgumentParser(description="Download streak.tech entirely (menus/dropdowns/popups/sub-pages), resume-friendly, offline-ready.")
    ap.add_argument("start_url", nargs="?", help="Page 1 to start from, e.g. https://www.streak.tech/dashboard (you can re-run from here later to grab missed pages)")
    ap.add_argument("--out", default="mirror", help="output directory (default: mirror/)")
    ap.add_argument("--cookies", help="Netscape cookies.txt exported AFTER Login with Kite")
    ap.add_argument("--token", help="token.json auto-saved by tools/login_and_save.py (alternative to --cookies)")
    ap.add_argument("--cookie-string", help="raw 'a=b; c=d' cookie string (alternative)")
    ap.add_argument("--seed", action="append", default=[], help="extra start page (repeatable)")
    ap.add_argument("--only-seed", action="store_true", help="crawl ONLY from start_url/--seed (ignore default seeds + seeds.txt)")
    ap.add_argument("--extra-host", action="append", default=[], help="extra allowed host, e.g. 127.0.0.1 for tests (repeatable)")
    ap.add_argument("--max-depth", type=int, default=6)
    ap.add_argument("--max-pages", type=int, default=3000)
    ap.add_argument("--delay", type=float, default=0.2, help="seconds between requests")
    ap.add_argument("--timeout", type=float, default=30)
    ap.add_argument("--user-agent", default="Mozilla/5.0 (compatible; streak-archive/1.0)")
    ap.add_argument("--list-only", action="store_true", help="discover URLs, download nothing")
    ap.add_argument("--rewrite", action="store_true", help="rewrite saved HTML/CSS links to local files (offline mode)")
    ap.add_argument("--resume", action=argparse.BooleanOptionalAction, default=True,
                    help="resume from existing mirror/manifest.json: skip downloaded pages, download only new/missing (default: on)")
    ap.add_argument("--update", action="store_true", help="alias for --resume")
    ap.add_argument("--force", action="store_true", help="re-download everything (ignore resume)")
    ap.add_argument("--render", action="store_true", help="use Playwright (if installed) to click dropdowns/popups and save rendered DOM")
    ap.add_argument("--render-clicks", type=int, default=10, help="max dropdown buttons clicked per page with --render")
    ap.add_argument("--no-seed-file", action="store_true", help="ignore archive/data/seeds.txt")
    args = ap.parse_args(argv)
    if args.update:
        args.resume = True
    if args.force:
        args.resume = False

    out = Path(args.out)
    cookies = load_cookies(args.cookies, args.cookie_string)
    auth_headers: dict = {}
    if getattr(args, "token", None):
        tp = Path(args.token)
        if not tp.exists() and not (Path(__file__).resolve().parent.parent / args.token).exists():
            print(f"[login] token.json not found at {tp} -- did you run PyCharm config 1 "
                  f"(Login and Save Token) first?")
            print("[login] continuing WITHOUT login: public pages will download, but "
                  "/dashboard and the logged-in app will only save the login page.")
            print("[login] dashboard-only data? stop this and use config 2b "
                  "(download_after_login.py) instead -- it records the pages you click.")
        else:
            if not tp.exists():
                tp = Path(__file__).resolve().parent.parent / args.token
            cookies.update(load_cookies_from_token(str(tp)))
            auth_headers = load_auth_header(str(tp))
            if auth_headers:
                print("[login] using Authorization token from token.json for API data")
    print(f"[login] replaying {len(cookies)} cookies (values never printed)" if cookies else
          "[login] no cookies supplied -- public pages only; dashboard will return the login wall")
    start_is_app = bool(args.start_url) and "/dashboard" in args.start_url.lower()
    if start_is_app and not cookies:
        print("\n[stop] You asked to start at the dashboard but no login is available.")
        print("[stop] Without it the site returns the marketing/login page and that is what")
        print("[stop] would be saved. Fix it in one of these ways:")
        print("   1) run PyCharm config 1 (Login and Save Token), wait for 'Saved token.json',")
        print("      then run this again; or")
        print("   2) use config 2b (download_after_login.py) -- it opens a browser so you can")
        print("      log in by hand and it records the dashboard pages you click.")
        return 2

    seeds: list[str] = ([args.start_url] if args.start_url else []) + list(args.seed)
    if not args.only_seed:
        seeds += list(DEFAULT_SEEDS)
        if not args.no_seed_file and SEED_FILE.exists():
            seeds += [ln.strip() for ln in SEED_FILE.read_text(encoding="utf-8").splitlines()
                      if ln.strip() and not ln.strip().startswith("#")]
    if not seeds:
        ap.error("no start URL: pass a positional START_URL or --seed")

    # ---- resume state ----
    previous = load_manifest(out) if (args.resume and not args.list_only) else {}
    done_urls = {u for u, e in previous.items()
                 if e.get("status") == 200 and e.get("local_file") and (out / e["local_file"]).exists()}
    if previous:
        print(f"[resume] previous manifest: {len(previous)} URLs, {len(done_urls)} files present "
              f"(start pages are re-fetched, everything else is skipped unless missing)")

    queue: deque[tuple[str, int, str]] = deque()
    seen: dict[str, dict] = {}
    seed_set: set[str] = set()

    def enqueue(url, depth, src, base=None):
        u = normalise(url, base or url)
        if u and u not in seen and is_allowed(u, args.extra_host):
            seen[u] = {"url": u, "depth": depth, "discovered_from": src}
            queue.append((u, depth, src))
            return u
        return None

    for s in seeds:
        u = enqueue(s, 0, "seed")
        if u:
            seed_set.add(u)

    if not args.list_only:
        out.mkdir(parents=True, exist_ok=True)

    # robots.txt + sitemap.xml per seed host (same scheme as the seed)
    host_scheme = {}
    for s in seeds:
        p = urllib.parse.urlparse(s)
        if p.netloc:
            host_scheme[p.netloc] = p.scheme or "https"
    for netloc, scheme in sorted(host_scheme.items()):
        for suffix in ("robots.txt", "sitemap.xml"):
            u = f"{scheme}://{netloc}/{suffix}"
            if u in seen or u in done_urls:
                continue
            try:
                status, _ct, body = fetch(u, cookies, args.timeout, args.user_agent, auth_headers)
                if status == 200:
                    enqueue(u, 0, f"{netloc}/{suffix}")
                    text = body.decode("utf-8", "ignore")
                    for loc in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", text):
                        enqueue(html.unescape(loc), 1, u)
                    if suffix == "robots.txt":
                        for loc in re.findall(r"(?im)^\s*Sitemap:\s*(\S+)", text):
                            enqueue(loc, 0, u)
            except Exception:
                pass

    renderer = Renderer(args.render_clicks) if args.render else None
    by_url: dict[str, dict] = dict(previous) if args.resume else {}
    stats = {"downloaded": 0, "resumed_skip": 0, "failed": 0, "listed": 0}
    count = 0
    try:
        while queue and count < args.max_pages:
            url, depth, src = queue.popleft()
            count += 1
            print(f"[{count}] depth={depth} {url}")
            entry = {"url": url, "depth": depth, "discovered_from": src,
                     "status": None, "content_type": "", "bytes": 0,
                     "sha256": "", "title": "", "local_file": "", "error": "",
                     "resumed_skip": False}
            is_seed = url in seed_set
            ext = Path(urllib.parse.urlparse(url).path).suffix.lower()

            # ---- resume: reuse local file, re-scan it for (new) links ----
            if args.resume and not args.list_only and not is_seed and url in done_urls:
                prev = previous[url]
                local = out / prev["local_file"]
                entry.update(prev)
                entry["resumed_skip"] = True
                stats["resumed_skip"] += 1
                text = local.read_text(encoding="utf-8", errors="ignore") if ext in ("", ".html", ".htm", ".css", ".js", ".xml", ".txt") or "html" in (prev.get("content_type") or "") else ""
                if text:
                    _t, found, base = parse_page(text, url) if ("html" in (prev.get("content_type") or "") or ext in ("", ".html")) else ("", extract_links_from_text(text), url)
                    if depth < args.max_depth:
                        for link in found:
                            enqueue(link, depth + 1, url, base=base)
                    if args.rewrite and (ext == ".css" or "html" in (prev.get("content_type") or "") or ext in ("", ".html")):
                        rewritten = rewrite_links(text, url, out, args.extra_host)
                        if rewritten != text:
                            local.write_text(rewritten, encoding="utf-8")
                by_url[url] = entry
                continue

            # ---- fetch (start pages always re-fetched, so new menu items appear) ----
            try:
                status, ctype, body = fetch(url, cookies, args.timeout, args.user_agent, auth_headers)
            except urllib.error.HTTPError as e:
                entry.update(status=e.code, error=str(e))
                stats["failed"] += 1
                by_url[url] = entry
                continue
            except Exception as e:
                # offline / server down on a re-run: fall back to the saved copy
                if args.resume and url in done_urls:
                    prev = previous[url]
                    entry.update(prev); entry["resumed_skip"] = True
                    stats["resumed_skip"] += 1
                    by_url[url] = entry
                    continue
                entry.update(error=f"{type(e).__name__}: {e}")
                stats["failed"] += 1
                by_url[url] = entry
                continue

            entry.update(status=status, content_type=ctype, bytes=len(body),
                         sha256=hashlib.sha256(body).hexdigest())
            is_html = "html" in ctype or ext in ("", ".html", ".htm")
            text = body.decode("utf-8", "ignore") if (is_html or ext in ASSET_EXTS) else ""

            rendered_assets: list = []
            if renderer and is_html:
                rendered, rendered_assets = renderer.render(url, int(args.timeout * 1000))
                if rendered:
                    text = rendered
                    body = rendered.encode("utf-8")
                    entry["bytes"] = len(body)
                    entry["sha256"] = hashlib.sha256(body).hexdigest()

            # ---- discover links: menus, dropdowns, popups, CSS, JS bundles ----
            if text:
                if is_html:
                    title, found, base = parse_page(text, url)
                    entry["title"] = title
                elif ext == ".css":
                    found, base = extract_links_from_text(text), url
                elif ext == ".js":
                    found, base = extract_links_from_text(text), url
                elif ext in (".xml", ".txt"):
                    found = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", text) + ABS_URL_RE.findall(text)
                    base = url
                else:
                    found, base = [], url
                if depth < args.max_depth:
                    for link in found:
                        enqueue(link, depth + 1, url, base=base)

            if args.list_only:
                stats["listed"] += 1
                by_url[url] = entry
            else:
                dest = local_path_for(url, out)
                dest.parent.mkdir(parents=True, exist_ok=True)
                data = body
                if args.rewrite and text and (is_html or ext == ".css"):
                    data = rewrite_links(text, url, out, args.extra_host).encode("utf-8")
                dest.write_bytes(data)
                entry["local_file"] = relative_local_path(dest, out)
                stats["downloaded"] += 1
                by_url[url] = entry
                if rendered_assets:  # JS/CSS/JSON the browser loaded for this page
                    n = save_rendered_assets(rendered_assets, out, url, by_url,
                                             args.extra_host, depth)
                    if n:
                        print(f"    [render] saved {n} JS/CSS/asset files loaded by the browser")
                        stats["downloaded"] += n
                        for a_url, _ct, a_body in rendered_assets:
                            if is_allowed(a_url, args.extra_host) and a_url in by_url:
                                for link in extract_links_from_text(a_body.decode("utf-8", "ignore")):
                                    enqueue(link, depth + 1, url, base=a_url)
            if args.delay:
                time.sleep(args.delay)
    finally:
        if renderer:
            renderer.close()

    if not args.list_only:
        save_manifest(out, by_url)
    print(f"\nDone. This run: {stats['downloaded']} downloaded, {stats['resumed_skip']} skipped (already had them), "
          f"{stats['failed']} failed{', '+str(stats['listed'])+' listed' if args.list_only else ''}. "
          f"Mirror now holds {len(by_url)} URLs.")
    print(f"Manifest: {out}/manifest.json")
    print(f"Offline:  python3 tools/offline_server.py --out {out} --host www.streak.tech   then open http://localhost:8000/")
    print(f"Check:    python3 tools/check_offline.py {out}")
    if not cookies:
        print("TIP: re-run with --cookies cookies.txt (after Login with Kite) to capture /dashboard and the logged-in app.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
