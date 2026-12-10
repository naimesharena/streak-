#!/usr/bin/env python3
"""
fetch.py -- ONE script that gets all your data. Nothing else needed.

What it does, in order (no thinking required):

  1. CHECKS your saved login (token.json).
  2. If the login is missing or expired, it OPENS A BROWSER so you log in
     with Kite yourself, then saves token.json + cookies.txt.
  3. FETCHES everything: the logged-in pages you need (dashboard, strategies,
     scanners, orders, positions, holdings, watchlists ...) plus the files
     those pages need (JavaScript, CSS, fonts, images, API/JSON data).
  4. Saves an updated token.json and a summary page (index.html).

Run it as often as you like: it RESUMES and only fetches what is new or
missing. Nothing is downloaded twice.

Usage (PyCharm: run config "1 Fetch data (login + download)"):

  python tools/fetch.py                     # normal use
  python tools/fetch.py --manual            # you click the pages yourself
  python tools/fetch.py --static            # no browser (cookies+token only)
  python tools/fetch.py --check-login       # only report the saved login
  python tools/fetch.py --report            # only report what is downloaded

Then open it: double-click   mirror-after-login\\Start here.html
"""
from __future__ import annotations

import argparse
import hashlib
import html as html_lib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://www.streak.tech"
START = SITE + "/dashboard"
OUT = "mirror-after-login"
ROOT = Path(__file__).resolve().parent.parent   # the project folder, not tools/

# Pages worth grabbing automatically (the app's own menus). Cheap and safe:
# we only NAVIGATE to them -- nothing is ever clicked, so no order is placed.
# every known page of the signed-in app. A missing one is simply skipped, so the
# list can be generous: this is what makes "your data" complete in one run.
ROUTES = [
    "/dashboard", "/my-strategies", "/discover-strategies", "/strategy",
    "/strategy?defaultType=equity", "/strategy?defaultType=options",
    "/strategy?defaultType=futures", "/strategy?defaultType=commodity",
    "/my-scanners", "/discover-scanners", "/scanner",
    "/live-alerts", "/live-trades", "/live-backtest", "/backtest",
    "/markets", "/orders", "/positions", "/holdings", "/watchlists",
    "/scalper", "/technicals", "/option-chain", "/profile", "/settings",
    "/notifications", "/funds", "/reports", "/tradebook", "/dashboard/orders",
]
# third-party tracking/config calls that are not useful offline
SKIP_HOSTS = ("plausible.", "google-analytics.", "googletagmanager.", "doubleclick.",
              "sentry.io", "hotjar.", "clarity.ms", "facebook.", "segment.io",
              "analytics-be.", "config.streak.tech")

ASSET_EXTS = {".js", ".mjs", ".css", ".png", ".jpg", ".jpeg", ".gif", ".webp",
              ".avif", ".svg", ".ico", ".cur", ".woff", ".woff2", ".ttf", ".otf",
              ".eot", ".json", ".xml", ".txt", ".map", ".wasm", ".mp4", ".webm", ".pdf"}
SKIP_SCHEMES = ("mailto:", "tel:", "javascript:", "data:", "blob:", "about:")

_ATTR = re.compile(r"""(?:href|src|action|poster|data-url|data-href|data-src)\s*=\s*["']([^"']+)["']""", re.I)
_CSSURL = re.compile(r"""url\(\s*(['"]?)([^'")]+)\1\s*\)""", re.I)
_ASSPATH = re.compile(r"""["']((?:https?://|//|/|\w[\w.-]*/)[^"'\s\\]+\.(?:%s))["']"""
                      % "|".join(e.lstrip(".") for e in ASSET_EXTS), re.I)
_CHUNK = re.compile(r"""["']((?:static|_next)/[^"'\s\\]+\.(?:js|mjs|css|svg|png|jpe?g|gif|webp|avif|ico|cur|wasm|woff2?|ttf|otf))["']""", re.I)
_CHUNK_BARE = re.compile(r"""["']((?:static/)?chunks/[\w.-]+\.js)["']""", re.I)
_ROUTE = re.compile(r"""["'](/[a-z][\w\-/]*)["']""", re.I)


# ------------------------------------------------------------------ helpers
def utf8():
    # PyCharm buffers pipes: without line buffering you only see the log at the end
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace",
                               line_buffering=True, write_through=True)
        except Exception:
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def origin(u: str) -> str:
    p = urllib.parse.urlparse(u)
    return f"{p.scheme}://{p.netloc}"


def normalise(url: str, base: str | None = None) -> str | None:
    if not url:
        return None
    url = url.strip()
    if not url or url.startswith(SKIP_SCHEMES):
        return None
    full = urllib.parse.urljoin(base or "", url)
    p = urllib.parse.urlparse(full)
    if p.scheme not in ("http", "https") or not p.hostname:
        return None
    return urllib.parse.urlunparse(p._replace(fragment=""))


def allowed(url: str, hosts: set[str]) -> bool:
    h = urllib.parse.urlparse(url).hostname or ""
    return any(h == x or h.endswith("." + x) for x in hosts)


_EXT_OF_CTYPE = {"application/json": ".json", "text/json": ".json", "text/plain": ".txt",
                 "application/xml": ".xml", "text/xml": ".xml", "text/csv": ".csv"}


def local_path(url: str, out: Path, ctype: str = "") -> Path:
    """URL -> file under out/<host>/... ; query strings get a suffix, and
    nothing can escape `out` (Windows-safe)."""
    p = urllib.parse.urlparse(url)
    host = p.hostname or "site"
    raw = urllib.parse.unquote(p.path or "/")
    ext = _EXT_OF_CTYPE.get((ctype or "").split(";")[0].strip().lower())
    if raw.endswith("/"):
        raw += "index" + (ext or ".html")
    elif "." not in PurePosixPath(raw).name:
        raw += "/index" + (ext or ".html") if not ext else ext
    parts = [s for s in raw.split("/") if s not in ("", ".")]
    parts = ["__" if s == ".." else s for s in parts] or ["index.html"]
    if p.query:
        q = re.sub(r"[^A-Za-z0-9._-]+", "_", p.query)[:80].strip("_")
        name = parts[-1]
        stem, dot, ext = name.rpartition(".")
        parts[-1] = f"{stem}__{q}.{ext}" if dot else f"{name}__{q}"
    if ext and not parts[-1].lower().endswith(ext):
        parts[-1] = re.sub(r"\.html$", ext, parts[-1])
    dest = Path(out) / host
    for seg in parts:
        dest = dest / seg
    return dest


def relative(dest: Path, out: Path) -> str:
    try:
        return str(dest.relative_to(out))
    except ValueError:
        return str(Path(dest).resolve().relative_to(Path(out).resolve()))


TRACKER_HOSTS = ("plausible.", "analytics-be.", "google-analytics.", "googletagmanager.",
                 "doubleclick.", "sentry.io", "hotjar.", "clarity.ms", "segment.io",
                 "config.streak.tech")


def strip_trackers(text: str) -> str:
    """Analytics/config calls are useless offline and would fail on every open."""
    for host in TRACKER_HOSTS:
        text = re.sub(r"<script\b[^>]*" + re.escape(host) + r"[^>]*>\s*</script>\s*",
                      "", text, flags=re.I)
        text = re.sub(r"<script\b[^>]*" + re.escape(host) + r"[^>]*/?>", "", text, flags=re.I)
    return text


def static_snapshot(html: str) -> str:
    """Turn a live app page into a picture of itself: keep everything that makes
    it LOOK right (markup, CSS, images), drop the app's JavaScript.

    Why: opened from disk, the app's scripts boot, ask core.streak.tech who you
    are, get no answer and blank the page -- that is the 'Invalid Login' screen.
    Without the scripts the page simply stays as you saw it."""
    s = html or ""
    # drop a style block from an earlier run so it never piles up
    s = re.sub(r"<style\s+id=['\"]offline-copy['\"]>.*?</style>", "", s, flags=re.I | re.S)
    # the app itself (Next.js bundles, page chunks, inline boot code)
    s = re.sub(r"<script\b[^>]*>.*?</script>", "", s, flags=re.I | re.S)
    s = re.sub(r"<script\b[^>]*/?>", "", s, flags=re.I)
    # preloads would still fetch JS/CSS and warn in the console
    s = re.sub(r"""<link\b[^>]*\brel\s*=\s*['"]?(?:preload|prefetch|modulepreload)['"]?[^>]*>""",
               "", s, flags=re.I)
    # ---- panels that need JavaScript to close ("Accept", "I agree", cookie bars)
    # would cover the page forever. Without a script they cannot be clicked, so
    # hide anything that looks like one. CSS only -- no JavaScript at all.
    hid = ("[role='dialog']", "[role=dialog]", ".modal", ".MuiModal-root",
           ".MuiDialog-root", ".MuiBackdrop-root", "[class*='fixed'][class*='inset-0']",
           ".modal-backdrop", "[aria-modal='true']", "[aria-modal=true]")
    # a dropdown that is a plain <select> stays usable; one that is a custom
    # <summary>/<details> disclosure also opens natively. Pure HTML/CSS, no JS.
    s = s.rstrip() + (
        "\n<style id='offline-copy'>\n"
        "/* offline copy: panels that only a script could close */\n"
        + ",\n".join(hid) + "{display:none !important}\n"
        "/* switches: a checkbox drawn as a switch (works with no JavaScript) */\n"
        "input[type=checkbox]{appearance:none;-webkit-appearance:none;width:34px;"
        "height:18px;border-radius:9px;background:#cfd6e4;position:relative;"
        "display:inline-block;vertical-align:middle;cursor:pointer;margin:0 6px 0 0}"
        "input[type=checkbox]:checked{background:#2f6fed}"
        "input[type=checkbox]::after{content:'';position:absolute;top:2px;left:2px;"
        "width:14px;height:14px;border-radius:50%;background:#fff}"
        "input[type=checkbox]:checked::after{left:18px}"
        "/* a closed disclosure menu opens on click, no JavaScript needed */\n"
        "</style>\n")
    return s


def native_menus(html: str) -> str:
    """Turn 'click me to open a menu' widgets into <details>, which the browser
    opens by itself -- no JavaScript. Only clear cases: an element whose text is a
    short menu word (Instruments, Indicators, Chart Settings, ...)."""
    words = ("instruments", "indicators", "chart settings", "settings", "more",
             "filter", "filters", "sort", "timeframe", "interval", "compare",
             "interval", "select indicator", "comparator", "export", "share")
    def repl(m):
        tag, attrs, inner = m.group(1), m.group(2), m.group(3)
        text = re.sub(r"<[^>]+>", " ", inner).strip().lower()
        text = re.sub(r"\s+", " ", text)
        if text not in words or len(inner) > 400:
            return m.group(0)
        return (f"<details class='offline-menu'><summary>{inner}</summary>"
                f"<div class='offline-menu-body'>{'choose from the list'}</div></details>")
    return re.sub(r"<(button|span|div)\b([^>]*)>(.*?)</\1>", repl, html, flags=re.I | re.S)


def rewrite(text: str, base_url: str, out: Path, hosts: set[str],
            relative: bool = False) -> str:
    """Point internal links at the local files so the copy works offline.

    relative=True gives paths relative to the page (css/images that are missing
    then fall back to a sane place instead of 404 at the server root)."""
    text = strip_trackers(text)
    text = re.sub(r"<base\b[^>]*>", "", text, flags=re.I)
    page = local_path(base_url, out)

    def to_rel(raw: str) -> str:
        raw = raw.strip()
        if not raw or raw.startswith("#") or raw.lower().startswith(SKIP_SCHEMES):
            return raw
        full = normalise(raw, base_url)
        if not full:
            return raw
        # Another site is NOT ours: leave it as a normal web link (help.streak.tech
        # and friends still exist online). Only our own hosts become local paths.
        if not allowed(full, hosts):
            return raw if not raw.startswith("//") else "https:" + raw
        frag = urllib.parse.urlparse(urllib.parse.urljoin(base_url, raw)).fragment
        # relative to THIS page, so the copy opens by double-click (file://) and
        # through any server too -- no "/" root, no localhost, no internet
        try:
            rel = os.path.relpath(local_path(full, out), page.parent)
        except ValueError:
            return raw
        return rel.replace(os.sep, "/") + (f"#{frag}" if frag else "")

    text = re.sub(r"""((?:srcset)\s*=\s*)(["'])(.*?)\2""",
                  lambda m: f"{m.group(1)}{m.group(2)}{', '.join(to_rel(c.strip().split()[0]) + (' ' + c.strip().split(None, 1)[1] if len(c.strip().split(None, 1)) > 1 else '') for c in m.group(3).split(',') if c.strip())}{m.group(2)}",
                  text, flags=re.I | re.S)
    text = re.sub(r"""((?:href|src|action|poster|data-url|data-href|data-src|cite)\s*=\s*)(["'])(.*?)\2""",
                  lambda m: f"{m.group(1)}{m.group(2)}{to_rel(m.group(3))}{m.group(2)}",
                  text, flags=re.I | re.S)
    text = re.sub(r"""url\(\s*(['"]?)([^'")]+)\1\s*\)""",
                  lambda m: f"url({m.group(1)}{to_rel(m.group(2))}{m.group(1)})", text, flags=re.I)
    return text


_PATHISH = re.compile(r"""^(?:https?://|//|/|\.\.?/|[\w.-]+/)""")
_EXT_OK = re.compile(r"""\.(?:js|mjs|css|map|json|xml|txt|html?|png|jpe?g|gif|webp|avif|svg|ico|cur|
                           woff2?|ttf|otf|eot|wasm|mp4|webm|pdf)$""", re.I | re.X)


def asset_ref(ref: str) -> bool:
    if re.search(r"__[A-Z_]+__|\$\{|%[sd]|\{[a-z_]+\}", ref or ""):
        return False          # __LANG__.9762.js and friends are templates
    """Minified JS is full of non-links (e.src="save", t.href="restore").
    Only keep things that look like a file or a path."""
    ref = (ref or "").strip()
    if not ref or len(ref) < 2 or any(c in ref for c in ' ${}`"\''):
        return False
    if ref.startswith("/api/") or "/api/" in ref:
        return True
    return bool(_EXT_OK.search(ref) or _PATHISH.match(ref))


def links_in(text: str, strict: bool = False) -> list[str]:
    found = _ATTR.findall(text) + [m.group(2) for m in _CSSURL.finditer(text)]
    found += _ASSPATH.findall(text) + _ROUTE.findall(text)
    for rel in _CHUNK.findall(text) + _CHUNK_BARE.findall(text):
        rel = rel.lstrip("/")
        found += ["/_next/" + rel, "/" + rel]
    seen, out = set(), []
    for u in found:
        if strict and not asset_ref(u):
            continue
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out


# -------------------------------------------------------------------- token
def resolve_token(name: str) -> Path:
    p = Path(name)
    if p.exists():
        return p
    return ROOT / name


def token_summary(path: Path) -> dict:
    """Counts only -- never prints a cookie or token value."""
    info = {"path": path, "exists": path.exists(), "cookies": 0, "expired": 0,
            "site_cookies": 0, "keys": [], "auth": False, "usable": False}
    if not path.exists():
        return info
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return info
    now = time.time()
    items = data.get("cookies") if isinstance(data, dict) else data
    for c in items if isinstance(items, list) else []:
        if not isinstance(c, dict) or not c.get("name"):
            continue
        info["cookies"] += 1
        if "streak" in (c.get("domain") or ""):
            info["site_cookies"] += 1
        exp = c.get("expires") or c.get("expiry") or 0
        if isinstance(exp, (int, float)) and 0 < exp < now:
            info["expired"] += 1
    if isinstance(data, dict):
        ls = data.get("local_storage") or data.get("origins") or {}
        info["keys"] = sorted(ls.keys())[:8] if isinstance(ls, dict) else []
        blob = json.dumps(data).lower()
        info["auth"] = "bearer " in blob or '"authorization"' in blob or '"access_token"' in blob
        # useless/expired tokens from earlier runs must not count as "logged in"
        if len(ls) <= 4 and all(isinstance(v, (int, float, bool)) or
                                (isinstance(v, str) and v in ("light", "dark", "false", "true"))
                                for v in (ls.values() if isinstance(ls, dict) else [])):
            info["auth"] = False
    # Anonymous cookies (tabex_..., __storejs_..., _ga) are set for EVERY visitor,
    # so their presence proves nothing. Only a real auth marker counts, or the
    # "verified" stamp we write once a dashboard really loaded.
    info["verified"] = bool(isinstance(data, dict) and data.get("verified_signed_in"))
    has_real_auth = False
    for c in (items if isinstance(items, list) else []):
        n = (c.get("name") or "").lower() if isinstance(c, dict) else ""
        if not n or any(n.startswith(p) for p in
                        ("tabex_", "__storejs", "_ga", "_gid", "_fbp", "__cf", "theme",
                         "chart_updated")):
            continue
        if any(k in n for k in ("sess", "auth", "token", "jwt", "kf-session", "user",
                                "kite", "access", "refresh", "uid", "account")):
            has_real_auth = True
            break
    # a 'verified' stamp older than a day is not proof: Streak sessions expire
    fresh = False
    if info["verified"] and isinstance(data, dict):
        try:
            when = time.mktime(time.strptime(data.get("verified_at", ""), "%Y-%m-%d %H:%M:%S"))
            fresh = (time.time() - when) < 20 * 3600
        except Exception:
            fresh = False
    info["verified"] = fresh
    info["usable"] = bool(has_real_auth or info["auth"] or fresh)
    return info


def print_login(info: dict):
    if not info["exists"]:
        print(f"[login] token.json NOT found (looked in {info['path']})")
        return
    print(f"[login] token.json: {info['path']}")
    print(f"[login] cookies: {info['cookies']} total, {info['site_cookies']} for streak.tech, "
          f"{info['expired']} expired; storage keys: {', '.join(info['keys']) or 'none'}; "
          f"auth token: {'yes' if info['auth'] else 'no'}")


def storage_state(path: Path) -> dict | None:
    """Playwright storage_state from token.json (expired cookies dropped)."""
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    now = time.time()
    cookies, ls = [], {}
    raw = data.get("cookies") if isinstance(data, dict) else data
    for c in raw if isinstance(raw, list) else []:
        if not isinstance(c, dict) or not c.get("name") or not c.get("value"):
            continue
        exp = c.get("expires") or c.get("expiry") or -1
        if isinstance(exp, (int, float)) and 0 < exp < now:
            continue
        ck = {"name": c["name"], "value": c["value"],
              "domain": c.get("domain") or ".streak.tech",
              "path": c.get("path") or "/"}
        ss = (c.get("sameSite") or "Lax").capitalize()
        ck["sameSite"] = ss if ss in ("Strict", "Lax", "None") else "Lax"
        if c.get("httpOnly"):
            ck["httpOnly"] = True
        if c.get("secure"):
            ck["secure"] = True
        cookies.append(ck)
    if isinstance(data, dict):
        ls = data.get("local_storage") or {}
    if not cookies and not ls:
        return None
    state = {"cookies": cookies, "origins": []}
    if isinstance(ls, dict) and ls:
        state["origins"].append({"origin": origin(START),
                                 "localStorage": [{"name": k, "value": str(v)} for k, v in ls.items()]})
    return state


def cookies_of(path: Path) -> dict:
    st = storage_state(path)
    return {c["name"]: c["value"] for c in (st or {}).get("cookies", [])
            if isinstance(c, dict) and c.get("name")}


def auth_header(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        blob = path.read_text(encoding="utf-8")
    except Exception:
        return {}
    m = re.search(r'"(?:access_?token|jwt|id_token|Bearer)"\s*:\s*"([^"]{10,})"', blob, re.I)
    if not m:
        m = re.search(r"Bearer\s+([A-Za-z0-9._\-]{20,})", blob)
    if not m:
        return {}
    v = m.group(1)
    return {"Authorization": v if v.lower().startswith("bearer ") else f"Bearer {v}"}


# ======================= the archive: layout, database, sitemap =======================
# Folder layout (as specified):
#   <root>/original-captures/html/...      the page EXACTLY as captured
#   <root>/original-captures/screenshots/  a picture of each page
#   <root>/<host>/...                      the working offline copy
#   <root>/_live/...                       the little engine that answers requests
#   <root>/database/archive.sqlite         every page, link, menu and status
#   <root>/sitemap/sitemap.json            the sitemap
#   <root>/sitemap/navigation-tree.json    the menu / submenu hierarchy
#   <root>/backup-reports/dashboard.html   live progress dashboard
#   <root>/Start here.html                 double-click to open
#   <root>/Open offline copy.bat           double-click to run

ARCHIVE = {"root": None}          # the archive root, set once in main()
ARGS = [None]                     # the parsed options, for helpers that need them


def archive_dirs(root: Path) -> dict:
    """Create (once) every folder the archive uses."""
    root = Path(root)
    d = {
        "root": root,
        "raw": root / "original-captures" / "html",
        "shots": root / "original-captures" / "screenshots",
        "docs": root / "original-captures" / "resources" / "documents",
        "site": root,          # the working copy lives at the root
        "live": root / "_live",
        "api": root / "_api",
        "db": root / "database",
        "sitemap": root / "sitemap",
        "reports": root / "backup-reports",
    }
    for k in ("raw", "shots", "docs", "live", "api", "db", "sitemap", "reports"):
        try:
            d[k].mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
    return d


# ------------------------------------------------------------------ database
SCHEMA = """
CREATE TABLE IF NOT EXISTS pages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    url TEXT UNIQUE, title TEXT, local_file TEXT, parent TEXT,
    status TEXT DEFAULT 'Downloaded', bytes INTEGER DEFAULT 0,
    view INTEGER DEFAULT 1, captured_at TEXT
);
CREATE TABLE IF NOT EXISTS assets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    url TEXT UNIQUE, local_file TEXT, kind TEXT, bytes INTEGER DEFAULT 0,
    captured_at TEXT
);
CREATE TABLE IF NOT EXISTS menus (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    parent_url TEXT, level INTEGER, label TEXT, href TEXT,
    seen_at TEXT, UNIQUE(parent_url, href, label)
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT, kind TEXT, message TEXT
);
CREATE TABLE IF NOT EXISTS links (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    from_url TEXT, to_url TEXT, label TEXT, archived INTEGER DEFAULT 0
);
"""


def db(root: Path):
    """The archive database (stdlib sqlite3 -- no extra module to install)."""
    import sqlite3
    root = Path(root)
    (root / "database").mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(root / "database" / "archive.sqlite"))
    con.executescript(SCHEMA)
    return con


def now() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def db_event(root: Path, kind: str, message: str) -> None:
    try:
        con = db(root)
        con.execute("INSERT INTO events (at, kind, message) VALUES (?,?,?)",
                    (now(), kind, message))
        con.commit()
        con.close()
    except Exception:
        pass
    print(f"[{time.strftime('%H:%M')}] {message}", flush=True)


def db_page(root: Path, url: str, title: str, local_file: str, parent: str,
            status: str, size: int, view: int = 1) -> None:
    try:
        con = db(root)
        con.execute(
            """INSERT INTO pages (url, title, local_file, parent, status, bytes,
                                  view, captured_at)
               VALUES (?,?,?,?,?,?,?,?)
               ON CONFLICT(url) DO UPDATE SET
                 title=excluded.title, local_file=excluded.local_file,
                 status=excluded.status, bytes=excluded.bytes,
                 view=excluded.view, captured_at=excluded.captured_at""",
            (url, title, local_file, parent, status, size, view, now()))
        for col in ("parent",):                     # keep the first real parent
            pass
        con.commit()
        con.close()
    except Exception:
        pass


def db_asset(root: Path, url: str, local_file: str, kind: str, size: int) -> None:
    try:
        con = db(root)
        con.execute(
            """INSERT INTO assets (url, local_file, kind, bytes, captured_at)
               VALUES (?,?,?,?,?) ON CONFLICT(url) DO UPDATE SET
                 local_file=excluded.local_file, bytes=excluded.bytes""",
            (url, local_file, kind, size, now()))
        con.commit()
        con.close()
    except Exception:
        pass


def db_menu(root: Path, parent_url: str, level: int, label: str, href: str) -> None:
    try:
        con = db(root)
        con.execute(
            """INSERT OR IGNORE INTO menus (parent_url, level, label, href, seen_at)
               VALUES (?,?,?,?,?)""",
            (parent_url, level, label, href, now()))
        con.commit()
        con.close()
    except Exception:
        pass


def db_link(root: Path, from_url: str, to_url: str, label: str) -> None:
    try:
        con = db(root)
        con.execute("INSERT INTO links (from_url, to_url, label) VALUES (?,?,?)",
                    (from_url, to_url, label))
        con.commit()
        con.close()
    except Exception:
        pass


def db_summary(root: Path) -> dict:
    """Everything the dashboard shows."""
    out = {"pages": 0, "assets": 0, "menus": 0, "links": 0, "bytes": 0,
           "pending": 0, "failed": 0, "last": "", "by_status": {}, "rows": [],
           "events": []}
    try:
        con = db(root)
        cur = con.cursor()
        out["pages"] = cur.execute("SELECT COUNT(*) FROM pages").fetchone()[0]
        out["assets"] = cur.execute("SELECT COUNT(*) FROM assets").fetchone()[0]
        out["menus"] = cur.execute("SELECT COUNT(*) FROM menus").fetchone()[0]
        out["links"] = cur.execute("SELECT COUNT(*) FROM links").fetchone()[0]
        out["bytes"] = (cur.execute("SELECT COALESCE(SUM(bytes),0) FROM pages").fetchone()[0]
                        + cur.execute("SELECT COALESCE(SUM(bytes),0) FROM assets").fetchone()[0])
        for status, n in cur.execute("SELECT status, COUNT(*) FROM pages GROUP BY status"):
            out["by_status"][status] = n
        out["rows"] = cur.execute(
            "SELECT url, title, status, bytes, captured_at FROM pages "
            "ORDER BY id DESC LIMIT 300").fetchall()
        out["events"] = cur.execute(
            "SELECT at, message FROM events ORDER BY id DESC LIMIT 40").fetchall()
        row = cur.execute("SELECT url, captured_at FROM pages ORDER BY id DESC LIMIT 1").fetchone()
        out["last"] = f"{row[0]}  ({row[1]})" if row else ""
        con.close()
    except Exception:
        pass
    out["pending"] = out["by_status"].get("Pending", 0)
    out["failed"] = out["by_status"].get("Failed", 0)
    return out


# --------------------------------------------------------------- sitemap + tree
def write_sitemap(root: Path, by_url: dict) -> None:
    """sitemap/sitemap.json -- one entry per page, with its parent."""
    root = Path(root)
    pages = []
    try:
        con = db(root)
        for url, title, local_file, parent, status, view in con.execute(
                "SELECT url, title, local_file, parent, status, view FROM pages "
                "ORDER BY id"):
            pages.append({"url": url, "title": title, "file": local_file,
                          "parent": parent, "status": status, "view": view})
        con.close()
    except Exception:
        pass
    if not pages:                       # no database: fall back to the manifest
        pages = [{"url": u, "title": "", "file": e.get("local_file"),
                  "parent": None, "status": "Downloaded", "view": 1}
                 for u, e in by_url.items()
                 if is_page(u, e.get("content_type", ""))]
    doc = {"generated": now(), "total": len(pages), "pages": pages}
    try:
        (root / "sitemap").mkdir(parents=True, exist_ok=True)
        (root / "sitemap" / "sitemap.json").write_text(
            json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
        # CSV too, for spreadsheets
        lines = ["url,title,file,parent,status"]
        for p in pages:
            cells = [str(p.get(k) or "").replace('"', '""') for k in
                     ("url", "title", "file", "parent", "status")]
            lines.append(",".join('"%s"' % c for c in cells))
        (root / "sitemap" / "sitemap.csv").write_text("\n".join(lines) + "\n",
                                                     encoding="utf-8")
    except Exception:
        pass


def menu_items_from(html: str, page_url: str, hosts: set[str]) -> list[tuple]:
    """Read the menu / submenu structure out of a captured page.

    Returns [(level, label, href)] -- level 0 = sidebar/menu item, 1 = submenu.
    Only links on our own hosts are kept, and only ones with real labels.
    """
    items = []
    seen = set()
    for m in re.finditer(r"""<a\b([^>]*)>(.*?)</a>""", html or "", flags=re.I | re.S):
        attrs, inner = m.group(1), m.group(2)
        href_m = re.search(r"""href\s*=\s*["']([^"']+)["']""", attrs, flags=re.I)
        if not href_m:
            continue
        href = normalise(href_m.group(1), page_url)
        if not href or not allowed(href, hosts):
            continue
        label = re.sub(r"<[^>]+>", " ", inner)
        label = re.sub(r"\s+", " ", html_lib.unescape(label)).strip()
        if not label or len(label) > 40:
            continue
        path = urllib.parse.urlparse(href).path.strip("/")
        level = path.count("/")                     # /orders = 0, /strategy/x = 1
        key = (label, href)
        if key in seen:
            continue
        seen.add(key)
        items.append((min(level, 2), label, href))
    return items


def write_navigation_tree(root: Path) -> None:
    """sitemap/navigation-tree.json -- the menu hierarchy, built from what was seen."""
    root = Path(root)
    tree: dict = {}
    try:
        con = db(root)
        rows = con.execute(
            "SELECT parent_url, level, label, href FROM menus ORDER BY id").fetchall()
        con.close()
    except Exception:
        rows = []
    for parent, level, label, href in rows:
        node = tree.setdefault(parent or "(start)", {})
        kids = node.setdefault("items", {})
        item = kids.setdefault(label, {"href": href, "children": {}})
        if level >= 1:
            item["children"][label] = {"href": href}
    doc = {"generated": now(),
           "menus": sum(len(v.get("items", {})) for v in tree.values()),
           "submenus": sum(len(i.get("children", {}))
                           for v in tree.values() for i in v.get("items", {}).values()),
           "tree": tree}
    try:
        (root / "sitemap").mkdir(parents=True, exist_ok=True)
        (root / "sitemap" / "navigation-tree.json").write_text(
            json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


# --------------------------------------------------------------- live dashboard
def write_dashboard(root: Path) -> Path:
    """backup-reports/dashboard.html -- progress, status per page, live log."""
    root = Path(root)
    s = db_summary(root)
    mb = s["bytes"] / (1024 * 1024)
    chips = "".join(
        f"<span class='chip'>{html_lib.escape(k)}: <b>{v}</b></span>"
        for k, v in sorted(s["by_status"].items())) or "<span class='chip'>nothing yet</span>"
    rows = "".join(
        f"<tr><td>{html_lib.escape(str(u))}</td>"
        f"<td>{html_lib.escape(str(t or ''))[:70]}</td>"
        f"<td class='st {html_lib.escape(str(st).lower())}'>{html_lib.escape(str(st))}</td>"
        f"<td>{b or 0:,}</td><td>{html_lib.escape(str(at or ''))}</td></tr>"
        for u, t, st, b, at in s["rows"])
    log = "".join(f"<li><b>{html_lib.escape(str(at))}</b> {html_lib.escape(str(m))}</li>"
                  for at, m in s["events"])
    doc = f"""<!doctype html><meta charset="utf-8">
<meta http-equiv="refresh" content="5">
<title>Backup dashboard</title>
<style>
body{{font:15px system-ui;margin:28px;background:#f7f9fc;color:#111}}
h1{{margin:0 0 6px}} .grid{{display:flex;flex-wrap:wrap;gap:10px;margin:16px 0}}
.card{{background:#fff;border:1px solid #e3e8f0;border-radius:10px;padding:12px 16px;min-width:150px}}
.card b{{display:block;font-size:24px}} .chip{{background:#eef2f9;border-radius:20px;padding:4px 10px;font-size:13px}}
table{{border-collapse:collapse;width:100%;background:#fff;border-radius:10px;overflow:hidden}}
th,td{{text-align:left;padding:8px 10px;border-bottom:1px solid #eef1f6;font-size:13px}}
th{{background:#eef2f9}} .st.downloaded{{color:#137d3b}} .st.failed{{color:#b3141c}}
.st.pending{{color:#8a5a00}} .st.partially{{color:#8a5a00}}
ul.log{{background:#fff;border-radius:10px;padding:12px 30px;max-height:260px;overflow:auto}}
</style>
<h1>Streak offline backup</h1>
<div>Updated {now()} &nbsp;·&nbsp; refreshes every 5 seconds</div>
<div class="grid">
  <div class="card"><b>{s['pages']}</b>pages archived</div>
  <div class="card"><b>{s['assets']}</b>files (js/css/img)</div>
  <div class="card"><b>{s['menus']}</b>menu / submenu links</div>
  <div class="card"><b>{s['links']}</b>internal links</div>
  <div class="card"><b>{s['failed']}</b>failed</div>
  <div class="card"><b>{mb:.1f} MB</b>total size</div>
</div>
<div class="grid">{chips}</div>
<p><b>Last archived:</b> {html_lib.escape(s['last'] or 'nothing yet')}</p>
<h2>Pages</h2>
<table><tr><th>URL</th><th>Title</th><th>Status</th><th>Bytes</th><th>Captured</th></tr>
{rows or '<tr><td colspan=5>nothing archived yet</td></tr>'}</table>
<h2>Log</h2><ul class="log">{log or '<li>no events yet</li>'}</ul>
"""
    p = root / "backup-reports" / "dashboard.html"
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(doc, encoding="utf-8")
    except Exception:
        pass
    return p


# ================== the offline engine: behave like the live site ==================
# The offline copy keeps the app's own JavaScript (that is what makes menus,
# dropdowns and buttons work). Three small files in _live/ make it offline:
#   sw.js      answers the app's requests: pages, files, and its data calls
#   boot.js    turns the worker on, once per page
#   local.py   serves the folder on 127.0.0.1 (a worker needs http, not file://)

ENGINE_SW = r"""/* Offline copy engine: answer the app's requests from this folder. */
const SCOPE = new URL("./", self.location).pathname;     // this page's folder
self.addEventListener("install", e => self.skipWaiting());
self.addEventListener("activate", e => e.waitUntil(self.clients.claim()));

self.addEventListener("fetch", event => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.protocol !== "http:" && url.protocol !== "https:") return;
  event.respondWith(handle(url));
});

async function handle(url) {
  const data = await apiAnswer(url);
  if (data) return data;

  const path = url.pathname.replace(/^\/+/, "");
  const root = SCOPE.replace(/[^/]+\/$/, "");          // page folder -> site root
  for (const rel of [root + path, SCOPE + path, path]) {
    const hit = await file(rel);
    if (hit) return hit;
  }
  // an internal page that was never archived: say so, clearly
  if (looksLikePage(url, path)) {
    const page = await file("_live/not-archived.html");
    if (page) {
      return new Response(page.body, {status: 200,
        headers: {"Content-Type": "text/html; charset=utf-8"}});
    }
  }
  if (/json|api|graphql/.test(url.pathname + url.hostname)) return json({});
  return new Response("", {status: 404});
}

function looksLikePage(url, path) {
  if (/\.[a-z0-9]{1,5}$/i.test(path)) return false;     // has a file extension
  if (/json|api|graphql/.test(url.pathname)) return false;
  return true;
}

async function file(path) {
  try {
    const r = await fetch("/" + path.replace(/^\/+/, ""), {cache: "no-store"});
    if (r.ok) return r;
  } catch (e) {}
  return null;
}

async function apiAnswer(url) {
  // core.streak.tech/get_user -> _api/core.streak.tech/get_user.json (or no host)
  const path = url.pathname.split("?")[0].replace(/^\/+/, "").replace(/\/+$/, "");
  if (!path) return null;
  for (const host of [url.hostname, "www.streak.tech", "core.streak.tech", ""]) {
    for (const name of [path + ".json", path + "/index.json"]) {
      const hit = await file("_api/" + (host ? host + "/" : "") + name);
      if (hit) {
        return new Response(hit.body, {status: 200, headers: {
          "Content-Type": "application/json",
          "Access-Control-Allow-Origin": "*"}});
      }
    }
  }
  return null;
}

self.addEventListener("message", async e => {
  if (e.data && e.data.what === "index") {
    const r = await file("_live/index.json");
    if (r) e.source.postMessage(await r.json());
  }
});

function json(o) {
  return new Response(JSON.stringify(o), {status: 200, headers: {
    "Content-Type": "application/json", "Access-Control-Allow-Origin": "*"}});
}
"""

ENGINE_BOOT = r"""/* offline copy: turn on the local engine, then reload once */
(function () {
  if (location.protocol === "file:") {
    location.replace("http://127.0.0.1:8765/" +
                     location.pathname.replace(/^\/+/, ""));
    return;
  }
  if (!("serviceWorker" in navigator)) return;
  var scope = location.pathname.replace(/[^/]*$/, "");
  if (navigator.serviceWorker.controller) return;
  navigator.serviceWorker.register(scope + "_live/sw.js", {scope: scope})
    .then(function () { if (!navigator.serviceWorker.controller) location.reload(); })
    .catch(function () {});
})();
"""

ENGINE_LOCAL = '''"""Run your offline copy like the real site (this PC only, no internet)."""
import http.server, json, socketserver, sys, threading, webbrowser, urllib.parse
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 8765


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(ROOT), **kw)

    def log_message(self, *a):
        pass

    def end_headers(self):
        if not getattr(self, "_sent_nostore", False):
            self._sent_nostore = True
            self.send_header("Cache-Control", "no-store")
        super().end_headers()

    # /dashboard -> the live progress dashboard
    def do_GET(self):
        p = urllib.parse.urlparse(self.path).path
        if p.rstrip("/") == "/dashboard":
            self.path = "/backup-reports/dashboard.html"
        elif p in ("", "/"):
            self.path = "/Start%20here.html"     # the page list, never a file dump
        return super().do_GET()


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def main():
    try:
        httpd = Server(("127.0.0.1", PORT), Handler)
    except OSError:
        print("Port %d is busy -- an old window is probably still open." % PORT)
        print("Close it, or run:  python _live/local.py . %d" % (PORT + 1))
        return
    url = "http://127.0.0.1:%d/" % PORT
    print("Your offline copy is running at " + url)
    print("Progress dashboard:            " + url + "dashboard")
    print("Keep this window open. Ctrl+C stops it.")
    threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\\nstopped")


if __name__ == "__main__":
    main()
'''

ENGINE_BAT = ("@echo off\r\n"
              "rem Double-click this to open your offline copy\r\n"
              'cd /d "%~dp0"\r\n'
              'python "%~dp0_live\\local.py" "%~dp0"\r\n'
              "pause\r\n")

NOT_ARCHIVED = """<!doctype html><meta charset="utf-8"><title>Not archived yet</title>
<style>body{font:16px system-ui;margin:60px;max-width:720px;color:#222}
h1{margin:0 0 8px}code{background:#f2f4f7;padding:2px 6px;border-radius:4px}
.box{border:1px solid #e3e8f0;border-radius:12px;padding:22px;background:#fbfcfe}
a{color:#0b5ed7}</style>
<div class="box">
<h1>This page has not been archived yet</h1>
<p>You did not open this page while the downloader was running.</p>
<p>To add it: run <code>python tools\\fetch.py</code>, log in, and click this menu
item once. It will be saved and will open here afterwards.</p>
<p><a href="/">Back to the list of archived pages</a></p>
</div>
"""


def write_engine(root: Path) -> dict:
    """Write _live/ (the engine) and the two files you double-click."""
    root = Path(root)
    live = root / "_live"
    live.mkdir(parents=True, exist_ok=True)
    (live / "sw.js").write_text(ENGINE_SW, encoding="utf-8")
    (live / "boot.js").write_text(ENGINE_BOOT, encoding="utf-8")
    (live / "local.py").write_text(ENGINE_LOCAL, encoding="utf-8")
    (live / "not-archived.html").write_text(NOT_ARCHIVED, encoding="utf-8")
    try:
        (root / "Open offline copy.bat").write_text(ENGINE_BAT, encoding="utf-8",
                                                    newline="")
    except Exception:
        pass
    return {"live": live}


def copy_tree(src: Path, dst: Path) -> int:
    """Copy the captured files into the working offline copy."""
    n = 0
    src, dst = Path(src), Path(dst)
    if not src.is_dir():
        return 0
    for f in src.rglob("*"):
        if not f.is_file():
            continue
        rel = f.relative_to(src)
        out = dst / rel
        try:
            out.parent.mkdir(parents=True, exist_ok=True)
            if not out.exists() or out.stat().st_mtime < f.stat().st_mtime:
                out.write_bytes(f.read_bytes())
                n += 1
        except Exception:
            continue
    return n


def patch_pages(site: Path, hosts: set[str]) -> int:
    """Every page in the working copy gets the boot script + its own _live/."""
    site = Path(site)
    n = 0
    for page in site.rglob("*.htm*"):
        if "_live" in page.parts or "_api" in page.parts:
            continue
        try:
            html = page.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        html = re.sub(r"<script[^>]*_live/boot\.js[^>]*>\s*</script>", "", html,
                      flags=re.I)
        tag = '<script src="_live/boot.js"></script>'
        if re.search(r"<head\b", html, flags=re.I):
            html = re.sub(r"(<head\b[^>]*>)", r"\1" + tag, html, count=1, flags=re.I)
        else:
            html = tag + html
        try:
            page.write_text(html, encoding="utf-8")
            d = page.parent / "_live"
            d.mkdir(exist_ok=True)
            (d / "boot.js").write_text(ENGINE_BOOT, encoding="utf-8")
            (d / "sw.js").write_text(ENGINE_SW, encoding="utf-8")
            n += 1
        except Exception:
            continue
    return n


def write_offline_index(root: Path, by_url: dict) -> int:
    """Start here.html: every archived page, grouped by menu, clickable."""
    root = Path(root)
    pages = []
    try:
        con = db(root)
        pages = con.execute(
            "SELECT url, title, local_file, status FROM pages ORDER BY parent, url"
        ).fetchall()
        con.close()
    except Exception:
        pass
    if not pages:
        pages = [(u, "", e.get("local_file", ""), "Downloaded")
                 for u, e in by_url.items() if is_page(u, e.get("content_type", ""))]
    rows = "".join(
        f"<li><a href='{html_lib.escape(str(f))}'>"
        f"{html_lib.escape(str(t or u))}</a><br>"
        f"<small>{html_lib.escape(str(u))} · {html_lib.escape(str(st))}</small></li>"
        for u, t, f, st in pages)
    doc = f"""<!doctype html><meta charset="utf-8"><title>Your offline Streak</title>
<style>body{{font:16px system-ui;margin:40px;max-width:940px}}
li{{margin:12px 0}}a{{color:#0b5ed7}}small{{color:#667}}
code{{background:#f2f4f7;padding:2px 6px;border-radius:4px}}
.big{{font-size:19px}}</style>
<h1>Your offline Streak</h1>
<p class="big"><b>To use it like the real site:</b> double-click
<code>Open offline copy.bat</code> in this folder. A black window opens and your
browser opens the copy — menus, dropdowns and buttons work there.</p>
<p>Progress dashboard: <code>http://127.0.0.1:8765/dashboard</code> &nbsp;·&nbsp;
<a href="search.html">Search your archive</a></p>
<h2>{len(pages)} archived page(s)</h2>
<ul>{rows or '<li>nothing archived yet</li>'}</ul>
"""
    (root / "Start here.html").write_text(doc, encoding="utf-8")
    return len(pages)


def api_export(root, url: str, src: Path) -> None:
    """Make a saved data answer available as _api/<host>/<path>.json so the
    offline copy can answer the app's own requests with it."""
    if not root:
        return
    try:
        src = Path(src)
        if not src.is_file():
            return
        u = urllib.parse.urlparse(url)
        rel = u.path.strip("/")
        if not rel:
            return
        dest = Path(root) / "_api" / (u.hostname or "") / (rel + ".json")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(src.read_bytes())
    except Exception:
        pass




SEARCH_PAGE = """<!doctype html><meta charset="utf-8"><title>Search your archive</title>
<style>body{font:16px system-ui;margin:40px;max-width:860px}
input{font-size:16px;padding:8px 12px;width:60%}
li{margin:10px 0}a{color:#0b5ed7}small{color:#666}</style>
<h1>Search your archive</h1>
<input id="q" placeholder="type a word, e.g. strategy" autofocus>
<div id="hits"><p><small>Type to search the pages you saved.</small></p></div>
<script>
fetch("sitemap/search-index.json").then(r=>r.json()).then(d=>{
  const box=document.getElementById("hits"), q=document.getElementById("q");
  function show(){
    const w=q.value.toLowerCase().trim();
    if(!w){box.innerHTML="<p><small>Type to search the pages you saved.</small></p>";return;}
    const hits=d.pages.filter(p=>(p.title+" "+p.text).toLowerCase().includes(w)).slice(0,50);
    box.innerHTML = hits.length ? "<ul>"+hits.map(p=>{
      const i=p.text.toLowerCase().indexOf(w), s=i<0?"":("..."+p.text.slice(Math.max(0,i-60),i+90)+"...");
      return "<li><a href='"+p.file+"'>"+p.title+"</a><br><small>"+p.file+"</small><br>"+s+"</li>";
    }).join("")+"</ul>" : "<p>No saved page contains that word.</p>";
  }
  q.addEventListener("input",show);
});
</script>"""


def write_search_index(root: Path) -> int:
    """sitemap/search-index.json -- every page's text, so search works offline."""
    root = Path(root)
    items = []
    for page in sorted(root.rglob("*.htm*")):
        if any(x in page.parts for x in ("_live", "_api", "original-captures",
                                         "backup-reports", "sitemap")):
            continue
        try:
            html = page.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        title = ""
        m = re.search(r"<title[^>]*>(.*?)</title>", html, flags=re.I | re.S)
        if m:
            title = re.sub(r"\s+", " ", html_lib.unescape(m.group(1))).strip()
        text = re.sub(r"<script\b.*?</script>", " ", html, flags=re.I | re.S)
        text = re.sub(r"<style\b.*?</style>", " ", text, flags=re.I | re.S)
        text = re.sub(r"<[^>]+>", " ", text)
        text = re.sub(r"\s+", " ", html_lib.unescape(text)).strip()[:4000]
        items.append({"file": page.relative_to(root).as_posix(),
                      "title": title or page.parent.name, "text": text})
    try:
        (root / "sitemap").mkdir(parents=True, exist_ok=True)
        (root / "sitemap" / "search-index.json").write_text(
            json.dumps({"pages": items}, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass
    return len(items)


def write_export(root: Path) -> Path | None:
    """backup-reports/streak-archive.zip -- the whole archive, ready to copy."""
    root = Path(root)
    try:
        import zipfile
        dest = root / "backup-reports" / "streak-archive.zip"
        with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
            for f in root.rglob("*"):
                if not f.is_file() or f == dest:
                    continue
                z.write(f, f.relative_to(root).as_posix())
        return dest
    except Exception as ex:
        print(f"[export] zip failed ({type(ex).__name__})")
        return None

def build_offline(root: Path, by_url: dict, hosts: set[str]) -> None:
    """(Re)build the working offline copy from the captured files.

    The copy lives at the ROOT of the archive (pages at <root>/<host>/...), so the
    relative links inside the pages resolve exactly as they did when captured."""
    root = Path(root)
    d = archive_dirs(root)
    write_engine(root)
    copied = copy_tree(d["raw"], root)
    for u, e in by_url.items():
        if is_data(u, e.get("content_type", "")):
            api_export(root, u, root / e.get("local_file", ""))
    patched = patch_pages(root, hosts)
    n = write_offline_index(root, by_url)
    write_sitemap(root, by_url)
    write_search_index(root)
    try:
        (root / "search.html").write_text(SEARCH_PAGE, encoding="utf-8")
    except Exception:
        pass
    write_navigation_tree(root)
    dashboard = write_dashboard(root)
    s = db_summary(root)
    print(f"[offline] copy ready: {n} page(s), {s['assets']} file(s), "
          f"{s['menus']} menu link(s)", flush=True)
    print(f"[offline] dashboard: {dashboard}", flush=True)
    print(f"[offline] open it:   double-click  {root / 'Open offline copy.bat'}",
          flush=True)
    if getattr(ARGS[0], "zip", False) if ARGS else False:
        z = write_export(root)
        if z:
            print(f"[export] zip: {z}", flush=True)



def archive_page(url: str, html: str, by_url: dict, hosts: set[str], page=None,
                 parent: str = "", status: str = "Downloaded") -> None:
    """Everything that happens when you open one page:

    * saved again as the exact capture in original-captures/html/
    * a screenshot in original-captures/screenshots/
    * a row in database/archive.sqlite (title, parent, size, status)
    * its menu / submenu links in the database (navigation tree)
    * sitemap + dashboard refreshed, so the dashboard is always current
    """
    root = ARCHIVE.get("root")
    if root is None:
        return
    d = archive_dirs(root)
    entry = by_url.get(url) or {}
    local_file = entry.get("local_file", "")
    # the exact capture, exactly as received (never rewritten)
    if html:
        try:
            rel = local_file or (urllib.parse.urlparse(url).path.strip("/") + "/index.html")
            dest = d["raw"] / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(html, encoding="utf-8")
        except Exception:
            pass
    # screenshot (the spec asks for visual references). A browser screenshot is
    # best; if that is not available we still record an HTML snapshot picture.
    name = re.sub(r"[^A-Za-z0-9]+", "_", urllib.parse.urlparse(url).path).strip("_")
    name = (name or "home")[:80]
    shot_ok = False
    if page is not None:
        try:
            page.screenshot(path=str(d["shots"] / (name + ".png")), full_page=False,
                            timeout=8000)
            shot_ok = True
        except Exception:
            pass
    if not shot_ok and html:
        try:
            (d["shots"] / (name + ".html")).write_text(html, encoding="utf-8")
        except Exception:
            pass
    # title
    title = ""
    m = re.search(r"<title[^>]*>(.*?)</title>", html or "", flags=re.I | re.S)
    if m:
        title = re.sub(r"\s+", " ", html_lib.unescape(m.group(1))).strip()[:120]
    db_page(root, url, title, local_file, parent, status, len(html or ""))
    # menus / submenus
    n_menu = 0
    for level, label, href in menu_items_from(html or "", url, hosts):
        db_menu(root, url, level, label, href)
        db_link(root, url, href, label)
        n_menu += 1
    write_sitemap(root, by_url)
    write_navigation_tree(root)
    write_dashboard(root)
    db_event(root, "page", f"Page archived: {title or url} ({n_menu} menu link(s))")


def write_start_page(out: Path) -> None:
    """A single file to double-click: every saved page, no server needed."""
    pages = sorted(p for p in Path(out).rglob("*.htm*")
                   if p.name not in ("index.html", "what-was-downloaded.html")
                   or p.parent != Path(out))
    rows = "".join(
        f"<li><a href='{p.relative_to(out).as_posix()}'>{p.relative_to(out).as_posix()}</a></li>"
        for p in pages)
    doc = ("<!doctype html><meta charset='utf-8'><title>Your offline copy</title>"
           "<style>body{font:16px system-ui;margin:40px;max-width:900px}"
           "li{margin:8px 0}a{color:#0b5ed7}</style>"
           "<h1>Your offline copy</h1>"
           "<p><b>Double-click a page.</b> No server, no internet.</p>"
           f"<ul>{rows or '<li>no pages yet</li>'}</ul>")
    (Path(out) / "Start here.html").write_text(doc, encoding="utf-8")


def repair(out: Path, hosts: set[str]) -> int:
    """Fix an existing folder, no downloading:

    * every saved PAGE becomes a static snapshot (app JavaScript removed) so it
      opens offline instead of showing 'Invalid Login'
    * links are re-written to the local files
    * an index.html is added if the folder has none
    """
    out = Path(out)
    by_url = load_manifest(out)
    # a folder made by an older version may have no manifest: work from the files
    if not by_url and out.is_dir():
        print(f"[repair] no manifest in {out} -- fixing the pages on disk anyway")
        fixed = skipped = 0
        for fp in sorted(out.rglob("*.htm*")):
            try:
                old = fp.read_text(encoding="utf-8", errors="ignore")
                snap = static_snapshot(old)
                was_live = snap != old
                if "/" + "www." in old or "/_next/" in old or "https://" in old:
                    host_guess = next((d.name for d in out.iterdir() if d.is_dir()), "")
                    url_guess = f"https://{host_guess}/" if host_guess else "https://www.streak.tech/"
                    snap = rewrite(snap, url_guess, out, hosts, relative=True)
                if snap != old:
                    fp.write_bytes(snap.encode("utf-8"))
                    fixed += 1
                else:
                    skipped += 1
            except Exception:
                skipped += 1
        write_start_page(out)
        print(f"[repair] made {fixed} page(s) open offline "
              f"({skipped} needed nothing) in {out}/")
        print(f"[repair] open it:  double-click  {out / 'Start here.html'}")
        return 0
    if not by_url:
        print(f"[repair] nothing found in {out}")
        return 1
    fixed = 0
    for url, e in by_url.items():
        fp = out / e.get("local_file", "")
        if not fp.is_file():
            continue
        ctype = e.get("content_type", "")
        is_html = "html" in ctype or fp.suffix.lower() in (".html", ".htm")
        if not (is_html or fp.suffix.lower() == ".css"):
            continue
        try:
            old = fp.read_text(encoding="utf-8", errors="ignore")
            new = static_snapshot(old) if is_html else old
            new = rewrite(new, url, out, hosts, relative=True)
            if new != old:
                fp.write_bytes(new.encode("utf-8"))
                by_url[url]["bytes"] = len(new.encode("utf-8"))
                by_url[url]["sha256"] = hashlib.sha256(new.encode("utf-8")).hexdigest()
                fixed += 1
        except Exception:
            continue
    save_manifest(out, by_url)
    write_start_page(out)
    print(f"[repair] fixed {fixed} saved file(s) in {out}/  "
          f"(pages open offline, no app scripts)")
    print(f"[repair] open it:  double-click  {out / 'Start here.html'}")
    return 0


def mark_verified(path: Path):
    """Remember that a real signed-in page loaded, so the next run knows."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data["verified_signed_in"] = True
            data["verified_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
            path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


def save_login(cookies, final_url, local: dict, session: dict) -> tuple[Path, Path]:
    now = int(time.time())
    payload = {"saved_at": time.strftime("%Y-%m-%d %H:%M:%S"),
               "url": final_url, "cookies": cookies,
               "local_storage": local, "session_storage": session}
    tp = ROOT / "token.json"
    cp = ROOT / "cookies.txt"
    tp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    lines = ["# Netscape HTTP Cookie File"]
    for c in cookies:
        dom = c.get("domain") or ""
        exp = int(c.get("expires") or 0) if isinstance(c.get("expires"), (int, float)) else 0
        lines.append("\t".join([dom, "TRUE" if dom.startswith(".") else "FALSE",
                                c.get("path") or "/", "TRUE" if c.get("secure") else "FALSE",
                                str(max(exp, 0)), c.get("name", ""), c.get("value", "")]))
    cp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return tp, cp


# ------------------------------------------------------------------- saving
def load_manifest(out: Path) -> dict:
    fp = out / "manifest.json"
    if not fp.exists():
        return {}
    try:
        data = json.loads(fp.read_text(encoding="utf-8"))
        items = data.get("pages") if isinstance(data, dict) else data
        return {e["url"]: e for e in items if e.get("url")}
    except Exception:
        return {}


def save_manifest(out: Path, by_url: dict):
    out.mkdir(parents=True, exist_ok=True)
    (out / "manifest.json").write_text(json.dumps(
        {"site": SITE, "saved": time.strftime("%Y-%m-%d %H:%M"), "pages": list(by_url.values())},
        indent=1, ensure_ascii=False), encoding="utf-8")


LOGIN_WALL = ("login with kite", "sign in to streak", "session expired")

# markers of the PUBLIC landing page. If the dashboard shows these instead of
# your account, you are not signed in -- whatever the cookies look like.
LANDING_MARKERS = ("google-play-logo", "app-store-logo", "card-bg-line",
                   "scalper-card-bg", "strategies-card-bg", "backtest-card-bg",
                   "pages/index-")


API_PATHS = [
    "api/strategies", "api/scanners", "api/positions", "api/orders", "api/holdings",
    "api/watchlists", "api/alerts", "api/profile", "api/user", "api/me",
    "api/strategy", "api/scanner", "api/trades", "api/tradebook", "api/funds",
    "api/instruments", "api/dashboard", "api/notifications", "api/live",
]

ACCOUNT_MARKERS = ("my-strategies", "logout", "log out", "holdings", "order book",
                   "positions", "watchlist", "my-scanners", "live alerts", "profile")
# pages a logged-out visitor is sent to / the front door
OUT_PATHS = ("", "/", "/login", "/signin", "/sign-in", "/auth", "/auth/login",
             "/kite", "/kite/login", "/connect", "/get-started")
DOMAIN_HINTS = ("zerodha.com", "kite.trade", "accounts.google", "oauth", "/api/auth")


def looks_signed_out(url: str, html: str) -> bool:
    low = (html or "")[:400_000].lower()
    hits = sum(1 for m in LANDING_MARKERS if m in low)
    return hits >= 2 and "/dashboard" in (url or "")


def visible_text(html: str) -> str:
    """Only what a person can READ: no <script>/<style> (the app bundle has the
    words 'sign in to streak' on every page), and no tags."""
    s = re.sub(r"<script\b.*?</script>", " ", html or "", flags=re.I | re.S)
    s = re.sub(r"<style\b.*?</style>", " ", s, flags=re.I | re.S)
    s = re.sub(r"<!--.*?-->", " ", s, flags=re.S)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html_lib.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


def is_login_wall(url: str, body: bytes, ctype: str) -> bool:
    """Is this really a login card (and not an app page)?

    Judged ONLY on visible text, and only when the page is small. Earlier versions
    guessed from the address ('/strategy', '/dashboard', '/my-'), which threw away
    real pages the user was looking at -- that is why 'discover-strategies' and
    strategy sub-pages were not saved.
    """
    if "html" not in (ctype or "") and Path(urllib.parse.urlparse(url).path).suffix.lower() not in ("", ".html", ".htm"):
        return False
    raw = body.decode("utf-8", "ignore")
    if len(raw) > 60_000:
        return False          # a real app page; a login card is a few KB
    said = visible_text(raw).lower()
    if not said or len(said) > 1200:
        return False
    return any(w in said for w in LOGIN_WALL)


MAX_MEDIA_BYTES = 8 * 1024 * 1024     # never load a huge video into memory


def store(out: Path, url: str, body: bytes, ctype: str, by_url: dict,
          hosts: set[str], rewrite_links: bool = True, guard: bool = True) -> bool:
    if not body or not allowed(url, hosts):
        return False
    if is_data(url, ctype):
        bare = body.strip().strip(b"\xef\xbb\xbf")
        if bare in (b"", b'""', b"''", b"null", b"{}", b"[]", b"null\n"):
            return False            # an empty answer: nothing to show, saves a spinner
    if guard and is_page(url, ctype) and is_login_wall(url, body, ctype):
        print(f"    [login] {url} is the LOGIN page, not your data -- not saved.")
        raise PermissionError("login wall")
    # PAGES KEEP THEIR JAVASCRIPT: the app's own code is what makes menus,
    # dropdowns, switches and buttons work. Its data calls are answered from the
    # local folder instead (see make_live.py / service worker).
    return _store_file(out, url, body, ctype, by_url, hosts, rewrite_links,
                       snapshot=False)


def _store_file(out: Path, url: str, body: bytes, ctype: str, by_url: dict,
                hosts: set[str] | None = None, rewrite_links: bool = True,
                snapshot: bool = False) -> bool:
    hosts = hosts or set()
    dest = local_path(url, out, ctype)
    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
        ext = Path(urllib.parse.urlparse(url).path).suffix.lower()
        data = body
        is_html = "html" in ctype or ext in (".html", ".htm")
        if snapshot and is_html:
            try:
                body = static_snapshot(body.decode("utf-8", "ignore")).encode("utf-8")
            except Exception:
                pass
        if rewrite_links and ("html" in ctype or ext in (".html", ".htm", ".css")):
            try:
                text = body.decode("utf-8", "ignore")
                text = rewrite(text, url, out, hosts, relative=True)   # file:// copy
                if is_html:
                    # the copy is served from the local server ONLY: a leftover
                    # https://www.streak.tech/... would go online and break
                    for h in hosts:
                        text = re.sub(r"https?://" + re.escape(h), "", text, flags=re.I)
                data = text.encode("utf-8")
            except Exception as ex:
                print(f"    [warn] could not re-link {url} ({type(ex).__name__}: {ex})")
                data = body
            if not data:
                data = body
        dest.write_bytes(data)
    except Exception as e:
        print(f"    [warn] could not save {url}: {e}")
        return False
    by_url[url] = {"url": url, "local_file": relative(dest, out),
                   "content_type": (ctype or "").split(";")[0], "bytes": len(data),
                   "sha256": hashlib.sha256(data).hexdigest()}
    root = ARCHIVE.get("root")
    if root and not is_page(url, ctype):
        db_asset(root, url, by_url[url]["local_file"],
                 (ctype or "").split(";")[0] or Path(url).suffix.lstrip("."),
                 len(data))
    return True


PAGE_EXTS = {"", ".html", ".htm", ".php", ".aspx"}


def is_page(url: str, ctype: str) -> bool:
    """Only real pages. An .svg/.js/.json/.ico that arrives as text/html
    (which is what made fetch.py open StreakLogo.svg as a page) is NOT one."""
    ext = Path(urllib.parse.urlparse(url).path).suffix.lower()
    if ext not in PAGE_EXTS:
        return False
    if is_data(url, ctype or ""):
        return False
    return "html" in (ctype or "") or ext in (".html", ".htm")


def is_data(url: str, ctype: str) -> bool:
    path = urllib.parse.urlparse(url).path.lower()
    return ("json" in (ctype or "") or path.endswith(".json")
            or "/api/" in path or "api." in (urllib.parse.urlparse(url).hostname or ""))


# ---------------------------------------------------------------- 1) browser
def do_login(args, on_signed_in=None) -> bool:
    """Open a window, let the user sign in, save token.json. Returns True if
    a login was captured."""
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        print("[login] Playwright not installed. Run once in PyCharm's Terminal:")
        print("        pip install playwright")
        print("        playwright install chromium")
        print("[login] (or pass --cookies cookies.txt / --cookie-string 'a=b; c=d')")
        return False
    print("=" * 68)
    print("LOGIN: a browser window opens. Click 'Login with Kite' and sign in")
    print("YOURSELF (password / PIN / OTP). Nothing is typed into this script.")
    print("It saves token.json as soon as you are signed in.")
    print("=" * 68)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=False)
        ctx = browser.new_context()
        page = ctx.new_page()
        try:
            page.goto(START, wait_until="domcontentloaded", timeout=60000)
        except Exception:
            pass
        deadline = time.time() + args.login_timeout
        last = ""
        while time.time() < deadline:
            try:
                url = page.url
            except Exception:
                break
            path = urllib.parse.urlparse(url).path.rstrip("/") or "/"
            host = (urllib.parse.urlparse(url).hostname or "").lower()
            body = ""
            try:
                body = page.inner_text("body")[:2000].lower()
            except Exception:
                pass
            on_our_site = host.endswith("streak.tech")
            looks_like_form = any(w in body for w in ("login with kite", "sign in", "password",
                                                      "pin", "otp", "verify", "continue with"))
            signed = (on_our_site and path not in OUT_PATHS and not looks_like_form
                      and any(m in body for m in ACCOUNT_MARKERS))
            if signed:
                if url == last:
                    time.sleep(4)  # let the session settle before saving
                    try:
                        local = page.evaluate("() => Object.fromEntries(Object.entries(localStorage))") or {}
                        session = page.evaluate("() => Object.fromEntries(Object.entries(sessionStorage))") or {}
                    except Exception:
                        local, session = {}, {}
                    tp, cp = save_login(ctx.cookies(), page.url, local, session)
                    if token_summary(tp)["usable"]:
                        print(f"[login] ✓ Saved {tp}")
                        print(f"[login] ✓ Saved {cp}")
                        print("[login] keep these private; delete them after the deadline.")
                        if on_signed_in:
                            on_signed_in(pw, browser, ctx)   # keep this window
                            return True
                        browser.close()
                        return True
                last = url
            try:
                page.wait_for_timeout(1000)
            except Exception:
                break
        print("[login] no signed-in session detected -- nothing saved.")
        print(f"[login] (stopped on {page.url if 'page' in dir() else '?'} -- "
              f"that was not your Streak dashboard)")
        try:
            browser.close()
        except Exception:
            pass
    return False


# ------------------------------------------------------------- 2) no browser
def run_static(args, token: Path, hosts: set[str]) -> int:
    out = Path(args.out)
    by_url = load_manifest(out) if args.resume else {}
    done = {u for u, e in by_url.items() if e.get("local_file") and (out / e["local_file"]).exists()}
    cookies = dict(cookies_of(token))
    if args.cookie_string:
        for part in args.cookie_string.split(";"):
            k, _, v = part.strip().partition("=")
            if k:
                cookies[k.strip()] = v.strip()
    if args.cookies:
        try:
            for line in Path(args.cookies).read_text(encoding="utf-8", errors="ignore").splitlines():
                f = line.strip().split("\t")
                if len(f) >= 7 and not line.startswith("#"):
                    cookies[f[5]] = f[6]
        except Exception:
            pass
    headers = auth_header(token)
    queue, seen, saved, failed = [(u, 0) for u in args.pages], set(), 0, 0
    base = "{0.scheme}://{0.netloc}".format(urllib.parse.urlparse(args.start))
    verified = False
    refused = 0
    while queue:
        url, depth = queue.pop(0)
        url = normalise(url)
        if not url or url in seen or not allowed(url, hosts):
            continue
        seen.add(url)
        if url in done:
            continue
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (fetch.py)",
                                                       "Cookie": "; ".join(f"{k}={v}" for k, v in cookies.items()),
                                                       **headers})
            with urllib.request.urlopen(req, timeout=args.timeout) as r:
                body, ctype, final = r.read(), r.headers.get("content-type", ""), r.geturl()
            if is_page(url, ctype) and is_login_wall(url, body, ctype):
                # just skip this page; the FIRST real page decides whether we are in
                refused += 1
                if not verified and refused == 1:
                    print(f"[login] {url} -> login/public page (skipped)")
                if not verified and refused >= 3:
                    print("[login] you are NOT signed in (3 pages in a row asked for a login).")
                    print("[login] Nothing saved as your data. Run:  python tools/fetch.py  and log in.")
                    break
                continue
            if is_page(url, ctype):
                if not verified:
                    verified = True
                    print(f"[login] ✓ signed in -- {url} is your real page")
                    mark_verified(token)
            if store(out, url, body, ctype, by_url, hosts, args.rewrite,
                     guard=not (verified and "html" in (ctype or ""))):
                saved += 1
                if is_data(url, ctype):
                    print(f"  [data] {url} ({len(body):,} bytes)")
                crawl = is_page(url, ctype) or Path(url).suffix.lower() in (".js", ".mjs", ".css")
                if crawl and depth < args.max_depth + 1:
                    for link in links_in(body.decode("utf-8", "ignore"),
                                         strict=Path(url).suffix.lower() in (".js", ".mjs", ".css", ".json")):
                        n = normalise(link, final)
                        if n and allowed(n, hosts) and n not in seen:
                            queue.append((n, depth + 1))
        except PermissionError:
            print("[login] your saved login has expired -- stopping the page crawl.")
            print("[login] Run:  python tools/fetch.py    (a window opens so you can log in)")
            break
        except Exception as e:
            failed += 1
            print(f"  [skip] {url} ({type(e).__name__})")
        time.sleep(args.delay)
    if verified:
        saved += sweep_api(out, base, cookies, headers, by_url, hosts, args)
    elif not by_url:
        print("[login] could not confirm a signed-in page -- nothing saved.")
        print("[login] Run:  python tools/fetch.py   and finish the Kite login.")
        return 2
    finish(out, by_url, saved, failed)
    return 0


def sweep_api(out: Path, base: str, cookies: dict, headers: dict, by_url: dict,
              hosts: set[str], args) -> int:
    """The app's pages are JavaScript; the account data lives in /api/ answers.
    Once we know we are signed in, ask the known endpoints directly."""
    print(f"[data] you are signed in -- asking {len(API_PATHS)} data endpoints")
    got = 0
    for path in API_PATHS:
        url = base + "/" + path
        if url in by_url:
            continue
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": "Mozilla/5.0 (fetch.py)",
                "Accept": "application/json",
                "Cookie": "; ".join(f"{k}={v}" for k, v in cookies.items()), **headers})
            with urllib.request.urlopen(req, timeout=args.timeout) as r:
                body, ctype = r.read(), r.headers.get("content-type", "")
                if r.status != 200 or not body:
                    continue
                # a 200 HTML answer means "not an API / not signed in": skip it
                if "html" in ctype.lower():
                    continue
                if store(out, url, body, ctype or "application/json", by_url, hosts, args.rewrite):
                    got += 1
                    print(f"  [data] {url} ({len(body):,} bytes)")
        except Exception:
            continue
        time.sleep(args.delay)
    print(f"[data] {got} endpoint(s) had data")
    return got


verified_state = {"ok": False}


# ------------------------------------------------------------- 3) manual (default)
def run_manual(args, token: Path, hosts: set[str]) -> int:
    """YOU drive the browser. Every page you open -- in any tab, INCLUDING the
    window you log in with -- is saved the moment you open it, with the files and
    data that page loads. Nothing is clicked for you."""
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        print("[manual] Playwright is not installed. In PyCharm's Terminal run:")
        print("         pip install playwright")
        print("         playwright install chromium")
        return 2
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    by_url = load_manifest(out) if args.resume else {}
    state = storage_state(token)
    print("=" * 70, flush=True)
    print("MANUAL FETCH -- you click, it saves. Watch the lines below.", flush=True)
    print("  1. A browser window opens. If it asks, log in there.", flush=True)
    print("  2. Open any page you want IN THAT SAME WINDOW", flush=True)
    print("     (new tabs are fine). Each page is saved as you open it.", flush=True)
    print("  3. When you are done, CLOSE the browser window.", flush=True)
    print("=" * 70, flush=True)

    seen: list = []
    pages_seen: list = []     # every page url you opened (for the settle pass)
    saved = {"n": 0}
    tries: dict = {}
    announced: set = set()
    wanted: list = []
    done_urls: set = set()
    visited: set = set()
    stop = {"why": ""}
    live = {"hdrs": {"User-Agent": "Mozilla/5.0 (fetch.py)"}}
    files = {"n": 0}
    last_report = [time.time()]
    BUDGET = 1.5

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=False)
        ctx = browser.new_context(storage_state=state) if state else browser.new_context()

        def headers_now() -> dict:
            try:
                ck = {c["name"]: c["value"] for c in ctx.cookies()}
                if ck:
                    live["hdrs"]["Cookie"] = "; ".join(f"{k}={v}" for k, v in ck.items())
            except Exception:
                pass
            return live["hdrs"]

        def save_data(url: str) -> None:
            if url in by_url:
                return
            get_url(out, url, headers_now(), by_url, hosts, args, deadline=6)
            entry = by_url.get(url)
            if entry:
                saved["n"] += 1
                print(f"          DATA  {url}", flush=True)
                print(f"                -> {entry['local_file']}", flush=True)
                api_export(ARCHIVE.get("root"), url, out / entry["local_file"])

        def note(url: str, ctype: str) -> None:
            if url in by_url or url in wanted or url in done_urls:
                return
            if any(x in url for x in ("/stream", "/socket", "?live")):
                return
            suffix = Path(urllib.parse.urlparse(url).path).suffix.lower()
            if suffix in (".mp4", ".webm", ".m3u8", ".ts", ".mp3"):
                return
            host = urllib.parse.urlparse(url).hostname or ""
            if any(s in host for s in SKIP_HOSTS):
                return
            if is_page(url, ctype):
                return                       # pages come from the tab you are on
            if is_data(url, ctype):
                save_data(url)               # your account data: never delayed
            elif suffix in ASSET_EXTS or "css" in (ctype or "") or "javascript" in (ctype or ""):
                wanted.append(url)

        def record_files():
            while seen:
                r = seen.pop(0)
                try:
                    note(r.url, (r.headers or {}).get("content-type", ""))
                except Exception:
                    continue

        def pump_files(drain: bool = False) -> None:
            started = time.time()
            while wanted:
                if not drain and time.time() - started > BUDGET:
                    break
                u = wanted.pop(0)
                if u in by_url or u in done_urls:
                    continue
                get_url(out, u, headers_now(), by_url, hosts, args, deadline=6)
                done_urls.add(u)
                entry = by_url.get(u)
                if entry:
                    saved["n"] += 1
                    files["n"] += 1
                    if ARCHIVE.get("root"):
                        db_asset(ARCHIVE["root"], u, entry["local_file"],
                                 Path(u).suffix.lower().lstrip(".") or "file",
                                 entry.get("bytes", 0))
                    if files["n"] % 25 == 0:
                        print(f"          … {files['n']} file(s) saved "
                              f"(latest: {Path(entry['local_file']).name})", flush=True)
            if drain and wanted:
                print(f"          ({len(wanted)} file(s) were slow/unavailable -- skipped)",
                      flush=True)
                wanted.clear()

        def record_page(pg):
            try:
                cur = pg.url
            except Exception:
                return
            if not cur or cur in visited or not is_page(cur, "text/html"):
                return
            if cur.startswith(("about:", "chrome:", "devtools:", "edge:")):
                return
            if cur not in announced:
                announced.add(cur)
                print(f"[manual] click -> {cur}", flush=True)
            try:
                html = pg.content()
            except Exception as ex:
                print(f"[manual] could not read {cur} ({type(ex).__name__}) -- will retry",
                      flush=True)
                return
            if is_login_wall(cur, html.encode("utf-8", "ignore"), "text/html"):
                tries["n"] = tries.get(cur, 0) + 1
                if tries["n"] < 3:
                    return
                print(f"[manual] {cur} -> looks like a login page, not saved", flush=True)
                visited.add(cur)
                return
            # every file the page's own HTML points at: scripts (these are the
            # buttons/menus!), stylesheets, images. A script the browser never
            # asked for again would otherwise be missing -> dead buttons.
            asset_refs = (
                r"""<script\b[^>]*\bsrc\s*=\s*["']([^"']+)["']""",
                r"""<link\b[^>]*\brel\s*=\s*["']?stylesheet["']?[^>]*\bhref\s*=\s*["']([^"']+)["']""",
                r"""<img\b[^>]*\bsrc\s*=\s*["']([^"']+)["']""",
            )
            for ref in asset_refs:
                for found in re.findall(ref, html, flags=re.I):
                    full = normalise(found, cur)
                    if full and allowed(full, hosts) and full not in by_url:
                        note(full, "text/css" if "stylesheet" in ref else "text/javascript")
            if store(out, cur, html.encode("utf-8"), "text/html", by_url,
                     hosts, args.rewrite):
                visited.add(cur)
                if cur not in pages_seen:
                    pages_seen.append(cur)
                archive_page(cur, html, by_url, hosts, pg)
                saved["n"] += 1
                rel = by_url.get(cur, {}).get("local_file", "")
                n_data = sum(1 for e in by_url.values()
                             if is_data(e["url"], e.get("content_type", "")))
                print(f"[manual] PAGE SAVED  {cur}", flush=True)
                print(f"          saved as: {rel}", flush=True)
                print(f"          so far: {len(visited)} page(s), {len(by_url)} file(s), "
                      f"{n_data} data answer(s)", flush=True)
                mark_verified(token)

        def hook(pg):
            try:
                pg.on("response", lambda r: seen.append(r) if r.status == 200 else None)
            except Exception:
                pass

        def on_page(pg):
            print("[manual] new tab opened", flush=True)
            hook(pg)

        page = ctx.new_page()
        hook(page)
        ctx.on("page", on_page)
        try:
            page.goto(args.start, wait_until="domcontentloaded", timeout=60000)
        except Exception:
            pass

        # ---- log in HERE, in this same window, if we have no usable login.
        # Recording keeps running, so pages opened during login are saved too.
        if not token_summary(token)["usable"] and not args.no_login:
            print("\n[login] not signed in yet -- log in in this window.",
                  flush=True)
            print("[login] when you reach your dashboard, this script saves the login",
                  flush=True)
            print("[login] and keeps recording every page you open.", flush=True)
            deadline = time.time() + args.login_timeout
            start_url = args.start
            while time.time() < deadline and not token_summary(token)["usable"]:
                try:
                    if not browser.is_connected():
                        break
                    for pg in [p for p in ctx.pages if not p.is_closed()]:
                        record_page(pg)
                    record_files()
                    pages_x = [p for p in ctx.pages if not p.is_closed()]
                    if not pages_x:
                        break
                    cur = pages_x[0].url
                    body = ""
                    try:
                        body = pages_x[0].inner_text("body")[:2000].lower()
                    except Exception:
                        pass
                    on_site = "streak.tech" in (urllib.parse.urlparse(cur).hostname or "")
                    form = any(w in body for w in ("login with kite", "sign in", "password",
                                                   "pin", "otp", "verify", "continue with"))
                    if on_site and not form and any(m in body for m in ACCOUNT_MARKERS):
                        time.sleep(2)
                        tp, cp = save_login(ctx.cookies(), cur,
                                            pages_x[0].evaluate("() => Object.fromEntries(Object.entries(localStorage))") or {},
                                            pages_x[0].evaluate("() => Object.fromEntries(Object.entries(sessionStorage))") or {})
                        if token_summary(tp)["usable"]:
                            print(f"[login] ✓ saved {tp}", flush=True)
                            print("[login] keep clicking -- every page is recorded.", flush=True)
                            break
                    pages_x[0].wait_for_timeout(1000)
                except Exception:
                    try:
                        pages_x[0].wait_for_timeout(1000)
                    except Exception:
                        break
            if not token_summary(token)["usable"]:
                print("[login] still not signed in -- recording anyway.", flush=True)

        # ------------------------------- main recording loop
        while True:
            try:
                if not browser.is_connected():
                    stop["why"] = "browser window closed"
                    break
                pages = [p for p in ctx.pages if not p.is_closed()]
                if not pages:
                    stop["why"] = "browser window closed"
                    break
                for pg in pages:
                    record_page(pg)
                record_files()
                pump_files()
                pages[0].wait_for_timeout(300)
            except Exception as ex:
                msg = str(ex).lower()
                if "closed" in msg or "disconnected" in msg:
                    stop["why"] = "browser window closed"
                    break
                print(f"[manual] (skipped a hiccup: {type(ex).__name__})", flush=True)
                try:
                    pages[0].wait_for_timeout(600)
                except Exception:
                    stop["why"] = "browser window closed"
                    break
            if time.time() - last_report[0] > 8:
                last_report[0] = time.time()
                print(f"[manual] watching… {len(visited)} page(s), {len(by_url)} file(s) "
                      f"saved so far", flush=True)

        record_files()
        try:
            jars = ctx.cookies()
            if any("streak" in (c.get("domain") or "") for c in jars):
                pg = (ctx.pages or [None])[0]
                local = pg.evaluate("() => Object.fromEntries(Object.entries(localStorage))") if pg else {}
                session = pg.evaluate("() => Object.fromEntries(Object.entries(sessionStorage))") if pg else {}
                save_login(jars, pg.url if pg else args.start, local or {}, session or {})
                print("[login] token.json updated", flush=True)
        except Exception:
            pass
        try:
            browser.close()
        except Exception:
            pass
        pump_files(drain=True)

    if not visited:
        print("\nNothing was recorded. Keep the window open while you click, and",
              flush=True)
        print("close it only when you are finished.", flush=True)
    print(f"\n[manual] done -- {len(visited)} page(s) saved, {len(by_url)} file(s) total",
          flush=True)
    settle_pages(args, token, hosts, pages_seen, out, by_url)
    finish(out, by_url, saved["n"], 0, verified=True)
    return 0


def settle_pages(args, token: Path, hosts: set[str], pages: list[str], out: Path,
                 by_url: dict) -> None:
    """Open every page you saved ONE more time in a hidden window, wait for its
    data, and re-save it. A page clicked a second before its data arrived used to
    be stored with a spinner instead of content -- this fixes that."""
    pages = [u for u in dict.fromkeys(pages)
             if is_page(u, "text/html") and allowed(u, hosts)]
    if not pages or getattr(args, "no_settle", False):
        return
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        return
    state = storage_state(token)
    print(f"\n[settle] re-opening {len(pages)} page(s) to capture them fully loaded…",
          flush=True)
    done = 0
    with sync_playwright() as pw:
        try:
            browser = pw.chromium.launch(headless=True)
        except Exception:
            return
        ctx = browser.new_context(storage_state=state) if state else browser.new_context()
        page = ctx.new_page()
        for url in pages:
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=25000)
                # give the app time to ask for and draw its data
                try:
                    page.wait_for_load_state("networkidle", timeout=6000)
                except Exception:
                    pass
                page.wait_for_timeout(1200)
                html = page.content()
                if not html or not html.strip():
                    continue                      # nothing came back, skip it
                if store(out, url, html.encode("utf-8"), "text/html", by_url,
                         hosts, args.rewrite):
                    done += 1
                    print(f"[settle] full page saved: {url}", flush=True)
                else:
                    print(f"[settle] could not save {url} (not one of our hosts?)",
                          flush=True)
            except Exception as ex:
                print(f"[settle] {url} -> {type(ex).__name__}", flush=True)
                continue
        try:
            browser.close()
        except Exception:
            pass
    print(f"[settle] {done}/{len(pages)} page(s) captured with their data", flush=True)


def get_url(out: Path, url: str, headers: dict, by_url: dict, hosts: set[str],
            args, deadline: float = 8.0) -> bool:
    """One file over plain HTTP with a REAL 8-second budget for the whole file.

    socket timeouts only limit each read, so a server that dribbles one byte at a
    time could stall for minutes (exactly what core.streak.tech/chart_preferences
    does). Here we stop at the deadline and move on."""
    if url in by_url:
        return False
    try:
        req = urllib.request.Request(url, headers=headers)
        started = time.time()
        with urllib.request.urlopen(req, timeout=deadline) as r:
            if r.status != 200:
                return False
            ctype = r.headers.get("content-type", "")
            chunks, total = [], 0
            while True:
                if time.time() - started > deadline:
                    return False                     # gave up: not worth a hang
                piece = r.read(64 * 1024)
                if not piece:
                    break
                total += len(piece)
                if total > MAX_MEDIA_BYTES:
                    return False
                chunks.append(piece)
            body = b"".join(chunks)
        if not body:
            return False
        return store(out, url, body, ctype, by_url, hosts, args.rewrite, guard=False)
    except Exception:
        return False


def fetch_one(out: Path, url: str, ctx, by_url: dict, hosts: set[str], args) -> bool:
    """Get one file the page never requested itself (webpack chunk names)."""
    if url in by_url:
        return False
    try:
        r = ctx.request.get(url, timeout=int(args.timeout * 1000))
        if not r.ok:
            return False
        ctype = r.headers.get("content-type", "")
        body = r.body()
        if store(out, url, body, ctype, by_url, hosts, args.rewrite, guard=False):
            print(f"          file {url}")
            return True
    except Exception:
        return False
    return False


# ------------------------------------------------------------------- 4) auto
def run_auto(args, token: Path, hosts: set[str]) -> int:
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        if token_summary(token)["usable"]:
            print("[auto] Playwright is not installed, but your login works --")
            print("       fetching without a browser instead (plain HTTP, same files).")
            return run_static(args, token, hosts)
        print("[auto] Playwright not installed. Run once in PyCharm's Terminal:")
        print("       pip install playwright")
        print("       playwright install chromium")
        return 2
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    by_url = load_manifest(out) if args.resume else {}
    done = {u for u, e in by_url.items() if e.get("local_file") and (out / e["local_file"]).exists()}
    state = storage_state(token)
    queue = [(normalise(u, SITE), 0) for u in args.pages]
    seen, saved = set(), 0
    if args.all_pages:
        print(f"[auto] automatic: {len(queue)} known pages (dashboard, orders, positions, "
              f"strategies, scanners, alerts, ...)")
    else:
        print(f"[auto] automatic: 1 page ({args.start}) + every file it loads")
        print("[auto] it also follows the links that page shows (menu, cards, tabs)")
    print(f"[auto] saving into {out}/   (signing-in is already done)")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=args.headless)
        ctx = browser.new_context(storage_state=state) if state else browser.new_context()
        page = ctx.new_page()
        resp: list = []
        page.on("response", lambda r: resp.append(r))
        while queue:
            url, depth = queue.pop(0)
            if not url or url in seen:
                continue
            seen.add(url)
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=int(args.timeout * 1000))
                page.wait_for_timeout(1200)   # let the app fire its API calls
            except Exception:
                continue
            landed = page.url
            try:
                html_now = page.content()
            except Exception:
                html_now = ""
            if is_login_wall(landed, html_now.encode("utf-8", "ignore"), "text/html"):
                print(f"[login] you are NOT signed in -- {url} sent the public home page")
                print("[login] (no account data was saved). Opening the login window...")
                page.close()
                if do_login(args):
                    state = storage_state(token)
                    if state:
                        ctx.close()
                        ctx = browser.new_context(storage_state=state)
                        page = ctx.new_page()
                        resp.clear()
                        page.on("response", lambda r: resp.append(r))
                    # really signed in now -> retry the same page, then carry on
                    seen = set()
                    queue.insert(0, (url, depth))
                    page.on("response", lambda r: resp.append(r))
                    continue
                print("[login] stopping: nothing saved. Log in, then run  python tools/fetch.py")
                return 2
            # Only the page we actually asked for counts; a favicon/sub-asset that
            # bounces to "/" is not a login problem.
            if url.rstrip("/") in (START.rstrip("/"), SITE.rstrip("/")) and (
                    "/login" in landed or landed.rstrip("/") in ("", "/", SITE.rstrip("/"))):
                print(f"[login] NOT signed in: {url} -> {landed}")
                print("[login] your saved login has expired. Run:  python tools/fetch.py")
                print("        (leave it running -- a window opens so you can log in)")
                break
            try:
                html = page.content()
                if store(out, url, html.encode("utf-8"), "text/html", by_url, hosts, args.rewrite):
                    saved += 1
                    print(f"[auto] page: {url}")
                    mark_verified(token)
                if depth < args.max_depth:
                    for link in links_in(html):
                        n = normalise(link, landed)
                        if n and allowed(n, hosts) and n not in seen:
                            queue.append((n, depth + 1))
            except Exception:
                pass
            while resp:
                r = resp.pop(0)
                try:
                    if r.status != 200:
                        continue
                    ctype = (r.headers or {}).get("content-type", "")
                    suffix = Path(urllib.parse.urlparse(r.url).path).suffix.lower()
                    if any(s in (urllib.parse.urlparse(r.url).hostname or "") for s in SKIP_HOSTS):
                        continue
                    if is_data(r.url, ctype) or suffix in ASSET_EXTS:
                        body = r.body()
                        if store(out, r.url, body, ctype, by_url, hosts, args.rewrite):
                            saved += 1
                            print(f"    [data] {r.url}")
                        if suffix in (".js", ".mjs", ".css", ".json") or "json" in ctype:
                            for link in links_in(body.decode("utf-8", "ignore")):
                                n = normalise(link, r.url)
                                if n and allowed(n, hosts) and n not in seen:
                                    seen.add(n)
                                    queue.append((n, depth + 1))
                except Exception:
                    continue
        # ask the data endpoints directly too (the browser only fires what a page uses)
        try:
            ck = {c["name"]: c["value"] for c in ctx.cookies()}
            base_a = "{0.scheme}://{0.netloc}".format(urllib.parse.urlparse(args.start))
            saved += sweep_api(out, base_a, ck, auth_header(token), by_url, hosts, args)
        except Exception:
            pass
        # refresh token.json only if we still have a real session; never wipe a good one
        try:
            cookies = ctx.cookies()
            if any("streak" in (c.get("domain") or "") for c in cookies):
                local = page.evaluate("() => Object.fromEntries(Object.entries(localStorage))") or {}
                session = page.evaluate("() => Object.fromEntries(Object.entries(sessionStorage))") or {}
                save_login(cookies, page.url, local, session)
                print(f"[login] refreshed {ROOT / 'token.json'} (still signed in)")
            else:
                print("[login] left token.json alone (no session cookies in this run)")
        except Exception as ex:
            print(f"[login] left token.json alone ({type(ex).__name__})")
        try:
            browser.close()
        except Exception:
            pass
    finish(out, by_url, saved, 0)
    return 0


# ------------------------------------------------------------------ reporting
# ------------------------------------------------- archive screenshots (no login)
_ARCH_SRC = re.compile(r'<img[^>]+class="shot"[^>]*>', re.I)
_ARCH_ATTR = re.compile(r'(src|data-original)\s*=\s*["\']([^"\']+)["\']', re.I)


def fetch_archive_images(folder: Path, timeout: float = 30) -> int:
    """Every help-page screenshot the archive is missing -> assets/uploads/.
    Public files, so no login is needed. Safe to run again (skips existing)."""
    got = failed = skipped = streak = 0
    for fp in sorted(folder.rglob("*.html")):
        text = fp.read_text(encoding="utf-8", errors="ignore")
        for tag in _ARCH_SRC.findall(text):
            attrs = {k.lower(): v for k, v in _ARCH_ATTR.findall(tag)}
            local, remote = attrs.get("src"), attrs.get("data-original")
            if not local or not remote or remote.startswith(("data:", "#")):
                continue
            dest = (fp.parent / local).resolve()
            if dest.is_file() and dest.stat().st_size > 0:
                skipped += 1
                continue
            try:
                req = urllib.request.Request(remote, headers={"User-Agent": "Mozilla/5.0", "Referer": "https://help.streak.tech/"})
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    body = r.read()
                if not body:
                    raise ValueError("empty response")
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(body)
                got += 1
                streak = 0
                print(f"  [img] {remote.rsplit('/', 1)[-1]}  ({len(body):,} bytes)")
            except Exception as ex:
                failed += 1
                streak += 1
                print(f"  [img] FAILED {remote.rsplit('/', 1)[-1]}")
                if streak >= 5:
                    print("[archive] the image host is not responding -- skipping the rest.")
                    print("          Your data download is NOT affected. Try again later:")
                    print("          python tools/fetch.py --archive")
                    return 1
    print(f"[archive] screenshots: {got} downloaded, {skipped} already there"
          + (f", {failed} failed" if failed else "") + f" -> {folder}/assets/uploads/")
    return 0 if not failed else 1


def write_plan(out: Path, by_url: dict):
    """A plain-language list of what was downloaded, for the user to read."""
    def pick(patterns):
        return sorted({u for u in by_url if any(p in u for p in patterns)} - {""})
    api = pick(["/api/"]) + sorted(u for u in by_url if "json" in by_url[u].get("content_type", ""))
    js = [u for u in by_url if urllib.parse.urlparse(u).path.lower().endswith((".js", ".mjs"))]
    css = [u for u in by_url if urllib.parse.urlparse(u).path.lower().endswith(".css")]
    media = [u for u in by_url if urllib.parse.urlparse(u).path.lower().endswith(
        (".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif", ".svg", ".ico", ".cur",
         ".woff", ".woff2", ".ttf", ".otf"))]
    pages = [u for u in by_url if by_url[u].get("local_file", "").endswith((".html", ".htm"))]
    rows = "".join(f"<tr><td>{k}</td><td>{len(v)}</td></tr>" for k, v in
                   (("Pages (what you see)", pages), ("Your data / API answers", sorted(set(api))),
                    ("JavaScript (makes the pages work)", js), ("CSS (makes them look right)", css),
                    ("Images / fonts / icons", media)))
    doc = f"""<!doctype html><meta charset="utf-8"><title>What was downloaded</title>
<style>body{{font:16px system-ui;margin:32px;max-width:900px}}td{{padding:6px 14px;border-bottom:1px solid #e5e7eb}}
b{{font-size:1.1em}}</style>
<h1>What fetch.py downloaded</h1><p>Everything in this list is already on your disk, in <code>{out}</code>.</p>
<table>{rows}<tr><td><b>Total</b></td><td><b>{len(by_url)}</b></td></tr></table>
<p><b>{"✓ It includes your account data (the 'Your data' row is not 0)." if len(set(api)) else
     "⚠ NO account data was downloaded. You were not signed in. Run fetch.py again and log in."}</b></p>
<p>Open it: <code>python tools/check.py</code></p>"""
    (out / "what-was-downloaded.html").write_text(doc, encoding="utf-8")
    return len(set(api))


def finish(out: Path, by_url: dict, saved: int, failed: int, verified: bool = True):
    save_manifest(out, by_url)
    report(out, by_url)
    pages = sum(1 for e in by_url.values()
                if is_page(e["url"], e.get("content_type", "")) or "__" in Path(e["local_file"]).name)
    data = sum(1 for e in by_url.values() if is_data(e["url"], e.get("content_type", "")))
    js = sum(1 for e in by_url.values() if Path(e["url"]).suffix.lower() in (".js", ".mjs", ".css"))
    total_now = sum(1 for e in by_url.values()
                    if e.get("local_file") and (out / e["local_file"]).exists())
    print(f"\nDone. {total_now} file(s) on disk" + (f" ({failed} skipped)" if failed else "")
          + f": {pages} pages, {data} data/API, {js} JS/CSS.")
    n_data = write_plan(out, by_url)
    # ---- rebuild the offline copy + dashboard + sitemap from everything captured
    try:
        build_offline(out, by_url, hosts_of(out))
    except Exception as ex:
        print(f"[offline] could not finish the copy ({type(ex).__name__}: {ex})")
    if not verified:
        print("\n⚠ No signed-in page was recorded -- nothing here is your account data.")
        print("  Run again and log in; then open a few pages yourself.")
    elif n_data == 0 and len(by_url) > 5:
        print("\n⚠ NO account data (API answers) was saved -- you were probably not signed in.")


def hosts_of(out: Path) -> set[str]:
    """The site folders that exist in the archive (www.streak.tech, ...)."""
    out = Path(out)
    hosts = {"streak.tech", "streak.zerodha.com"}
    # the working copy IS the archive root: www.streak.tech/, 127.0.0.1/, ...
    if out.is_dir():
        for f in out.iterdir():
            name = f.name.lower()
            if not f.is_dir() or name.startswith(("_", ".")):
                continue
            if name in ("original-captures", "database", "sitemap",
                        "backup-reports", "offline-website"):
                continue
            if "." in name or name == "localhost":
                hosts.add(name)
    return hosts


def report(out: Path, by_url: dict):
    """Write what-was-downloaded.html + Start here.html.

    Everything here is meant for a folder you double-click -- no server, no
    localhost, no internet. Links are plain files in this folder."""
    pages = [e for e in by_url.values() if "__" in Path(e["local_file"]).name
             or is_page(e["url"], e.get("content_type", ""))]
    data = [e for e in by_url.values() if is_data(e["url"], e.get("content_type", ""))]
    code = [e for e in by_url.values() if Path(e["url"]).suffix.lower() in (".js", ".mjs", ".css")]
    media = [e for e in by_url.values() if Path(e["url"]).suffix.lower() in
             (".woff", ".woff2", ".ttf", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif",
              ".svg", ".ico", ".cur")]

    def hidden(s: str) -> bool:          # app internals, not your data
        low = s.lower()
        return any(x in low for x in ("__next", "/_next/", "charting_library", "/wasm/",
                                      "_buildmanifest", "_ssgmanifest"))
    keep = [e for e in data if not hidden(e["url"])]

    def page_rows() -> str:
        if not pages:
            return "<li>none yet -- open a page in the fetch window</li>"
        return "".join(
            f"<li><a href='{e['local_file']}'><b>{e['url']}</b></a><br>"
            f"<small>file in this folder: {e['local_file']}</small></li>"
            for e in sorted(pages, key=lambda x: x["url"]))

    def data_rows() -> str:
        if not keep:
            return ("<li>none yet -- your account data is saved when the page asks "
                    "for it (click around: dashboard, strategies, orders)</li>")
        return "".join(f"<li>{e['url']} <small>({e.get('bytes', 0):,} bytes -- "
                       f"{e['local_file']})</small></li>"
                       for e in sorted(keep, key=lambda x: x["url"])[:40])

    style = ("body{font:16px system-ui;margin:40px;max-width:1000px}li{margin:10px 0}"
             "a{color:#0b5ed7}small{color:#555}h2{margin-top:34px}")
    start_page = f"""<!doctype html><meta charset="utf-8"><title>Your offline copy</title>
<style>{style}</style>
<h1>Your offline Streak copy</h1>
<p><b>Double-click a page below.</b> It opens straight from this folder — you do
not need to start anything first, and it works without internet.</p>
<p><small>{len(by_url)} file(s) saved · {len(pages)} page(s) · {len(keep)} data answer(s)</small></p>
<ul>{page_rows()}</ul>
<p><small>Details: <a href="what-was-downloaded.html">what-was-downloaded.html</a></small></p>"""
    (out / "Start here.html").write_text(start_page, encoding="utf-8")

    detail = f"""<!doctype html><meta charset="utf-8"><title>What was saved</title>
<style>{style}code{{background:#f2f4f7;padding:1px 5px;border-radius:4px}}</style>
<h1>What was saved</h1>
<p>Your pages: <b>{len(pages)}</b> · Your data: <b>{len(keep)}</b> ·
Code files (JS/CSS): <b>{len(code)}</b> · Fonts/images: <b>{len(media)}</b> ·
Total files: <b>{len(by_url)}</b></p>
<p><b>{"✓ Saved as static pages: they open offline." if code or pages else
     "⚠ No pages yet — open some pages in the fetch window."}</b></p>
<p>Everything in this folder works without internet. Double-click
<code>Start here.html</code>.</p>
<h2>Your pages</h2><ul>{page_rows()}</ul>
<h2>Your data (from Streak)</h2><ul>{data_rows()}</ul>"""
    (out / "what-was-downloaded.html").write_text(detail, encoding="utf-8")
    return {"pages": len(pages), "data": len(keep), "code": len(code),
            "media": len(media), "total": len(by_url)}


# ----------------------------------------------------------------------- main
def main(argv=None) -> int:
    utf8()
    ap = argparse.ArgumentParser(description="Fetch your streak.tech data (login handled automatically).")
    ap.add_argument("--out", default=OUT,
                    help=f"folder to save into (default <project>/{OUT})")
    ap.add_argument("--token", default="token.json", help="saved login file (default token.json)")
    ap.add_argument("--start", default=START, help=f"first page (default {START})")
    ap.add_argument("--page", action="append", default=[], dest="extra_pages",
                    help="extra page to fetch (repeatable), e.g. --page /orders")
    ap.add_argument("--only-start", action="store_true",
                    help="only the dashboard + what it loads (do not visit the other known pages)")
    ap.add_argument("--all-pages", action="store_true",
                    help="(with --auto) visit every known dashboard page; default: the main ones)")
    ap.add_argument("--auto", action="store_true",
                    help="let the script visit the pages itself (not the default)")
    ap.add_argument("--manual", action="store_true",
                    help="(default) you open the pages, it records them")
    ap.add_argument("--static", action="store_true", help="no browser: cookies+token only")
    ap.add_argument("--headless", action="store_true", help="auto mode without a visible window")
    ap.add_argument("--repair", nargs="?", const="", default=None, metavar="FOLDER",
                    help="fix the folder you already have (no download): pages become "
                         "openable snapshots. Optional folder, default your download folder")
    ap.add_argument("--check-login", action="store_true", help="only report the saved login")
    ap.add_argument("--report", action="store_true", help="only report what is already saved")
    ap.add_argument("--cookies", help="cookies.txt alternative to token.json")
    ap.add_argument("--cookie-string", help='raw cookies: "a=b; c=d"')
    ap.add_argument("--no-login", action="store_true", help="never open the login window")
    ap.add_argument("--login-timeout", type=float, default=300, help="seconds to wait for you to log in")
    ap.add_argument("--max-depth", type=int, default=2)
    ap.add_argument("--max-pages", type=int, default=60)
    ap.add_argument("--delay", type=float, default=0.2)
    ap.add_argument("--timeout", type=float, default=30)
    ap.add_argument("--rewrite", action=argparse.BooleanOptionalAction, default=True,
                    help="rewrite links so the copy works offline (default on)")
    ap.add_argument("--resume", action=argparse.BooleanOptionalAction, default=True,
                    help="skip what is already downloaded (default on)")
    ap.add_argument("--archive", nargs="?", const="archive", default=None, metavar="FOLDER",
                    help="also download the screenshots the offline archive (archive/) is missing")
    ap.add_argument("--zip", action="store_true",
                    help="also write backup-reports/streak-archive.zip")
    ap.add_argument("--no-settle", action="store_true",
                    help="do not re-open pages at the end to capture data that loads late")
    ap.add_argument("--extra-host", action="append", default=[],
                    help="also fetch this host, e.g. beta.streak.tech (repeatable)")
    args = ap.parse_args(argv)
    ARGS[0] = args

    # "mirror-after-login" must mean <project>/mirror-after-login, whatever
    # folder PyCharm runs us from (it uses tools/).
    if not Path(args.out).is_absolute():
        args.out = str(ROOT / args.out)
    ARCHIVE["root"] = Path(args.out)
    archive_dirs(ARCHIVE["root"])
    out = Path(args.out)
    token = resolve_token(args.token)

    # --- screenshots for the offline archive: public files, no login needed.
    # Alone with --archive.
    if args.archive:
        args.archive_after = True
        print(f"[archive] filling in missing screenshots in {args.archive} ...")
        fetch_archive_images(Path(args.archive), min(args.timeout, 15))
        print(f"Check it:  python tools/check.py {args.archive}")
        return 0

    # --- fix what is already on disk (no downloading at all)
    if args.repair is not None:
        hosts = {"streak.tech", "streak.zerodha.com"} | {h.strip().lower() for h in args.extra_host if h.strip()}
        target = Path(args.repair) if args.repair else Path(args.out)
        if not target.is_absolute() and args.repair:
            target = ROOT / target
        return repair(target, hosts)

    # --- report only
    if args.report:
        by_url = load_manifest(out)
        if not by_url:
            print(f"[report] nothing downloaded in {out} yet.")
            return 1
        report(out, by_url)
        pages = sum(1 for e in by_url.values() if "__" in Path(e["local_file"]).name
                    or is_page(e["url"], e.get("content_type", "")))
        data = sum(1 for e in by_url.values() if is_data(e["url"], e.get("content_type", "")))
        code = sum(1 for e in by_url.values() if Path(e["url"]).suffix.lower() in (".js", ".mjs", ".css"))
        print(f"[report] {out}: {len(by_url)} files ({pages} pages, {data} data, {code} JS/CSS)")
        print(f"[report] wrote {out}/index.html")
        return 0

    # --- 1) login check
    info = token_summary(token)
    print_login(info)
    if args.check_login:
        print("[check-login] usable saved login:", "YES" if info["usable"] else "NO")
        return 0 if info["usable"] else 2

    manual_mode = not (args.static or args.auto or args.repair is not None or args.report)
    if manual_mode and not info["usable"] and not args.no_login and not (
            args.cookies or args.cookie_string):
        # the manual window handles login itself -- never open a second window
        print("[login] no usable login yet: the fetch window will ask you to log in.")
    have_cookies = bool(args.cookies or args.cookie_string) or info["usable"] or manual_mode
    if not have_cookies:
        print("[login] no usable login yet.")
        if args.static:
            print("[login] --static needs cookies: run  python tools/fetch.py  once without --static.")
            return 2
        if args.no_login:
            print("[login] --no-login given, so stopping. Remove it to log in.")
            return 2
        if not do_login(args):
            return 2
        info = token_summary(token)
        if not info["usable"]:
            print("[login] still no usable login -- stopping.")
            return 2

    hosts = {"streak.tech", "streak.zerodha.com"} | {h.strip().lower() for h in args.extra_host if h.strip()}
    args.pages = [args.start] + [normalise(u, SITE) for u in args.extra_pages]
    if (args.auto or args.static) and not args.only_start:
        # add the known app pages on the SAME site you asked for (so a test/other
        # host is never mixed with streak.tech)
        base = "{0.scheme}://{0.netloc}".format(urllib.parse.urlparse(args.start)) if args.start else SITE
        args.pages += [base + r for r in ROUTES]
    args.pages = [p for p in dict.fromkeys(args.pages) if p]

    if args.static:
        print(f"[fetch] static mode (no browser) -> {out}/")
        rc = run_static(args, token, hosts)
    elif args.auto:
        rc = run_auto(args, token, hosts)
    else:                       # DEFAULT: you click, it records
        rc = run_manual(args, token, hosts)
    archive_images_last(args)
    return rc


def archive_images_last(args):
    """Help-page screenshots. Only with --archive: it used to add ~50 seconds to
    every normal run, and has nothing to do with your own data."""
    if not getattr(args, "archive_after", False):
        return
    folder = Path("archive")
    if not (folder / "index.html").is_file():
        return
    print(f"\n[archive] optional: filling in help screenshots in {folder}/ (Ctrl+C skips)")
    fetch_archive_images(folder, min(args.timeout, 12))


if __name__ == "__main__":
    raise SystemExit(main())
