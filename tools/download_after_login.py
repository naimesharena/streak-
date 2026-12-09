#!/usr/bin/env python3
"""
download_after_login.py -- Download the data that only exists AFTER LOGIN.

The normal downloader saves pages. This tool goes one step further for
logged-in app data (your dashboard, strategies, scanners, watchlists,
holdings, orders -- loaded by the app through API calls after login):

  MANUAL MODE (DEFAULT, needs Playwright) -- as requested:
    python3 tools/download_after_login.py            (or --manual)
    -> opens Chromium WITH your saved login (token.json). YOU manually
       click / open whatever links YOU want (dashboard, menus,
       strategies, scanners...). The tool CONTINUALLY RECORDS, in the
       background, every page and API/JSON response for the links YOU
       open -- and nothing else. It does NOT auto-click and does NOT
       fetch random links by itself. Press ENTER in the PyCharm console
       (or close the browser) when finished; it then saves manifest,
       summary and a refreshed token.json.
    AUTO MODE (optional, --auto): the program itself clicks menus and
       continually fetches discovered links. Use only if you want that.

  BROWSER MODES save, for every page you open:
         * rendered HTML            -> mirror-after-login/<host>/.../*.html
         * API/JSON responses loaded -> mirror-after-login/<api-host>/.../*.json
           (strategies, scanners, watchlists, holdings, orders, profile…)
         * localStorage/sessionStorage per page -> __after_login__/*.json
         * refreshed token.json + cookies.txt in the project root
       plus manifest.json and an index.html summary in the output folder.

  STATIC MODE (no browser/Playwright needed):
    python3 tools/download_after_login.py --static
    -> uses token.json cookies + Authorization token (if present in
       localStorage) to fetch pages and API URLs found in HTML/JS.
       Saves HTML shells + any JSON API responses the server returns.
       (Endpoints that need fresh in-browser tokens may return 401 --
       browser mode is the reliable one for app data.)

MANUAL is the default (see above): you click, the tool records
continually only what you open. The ONLY other thing you type is your
Kite password/PIN once, inside Kite's own page, during login (config 1
-- or auto-opened by this tool if token.json is missing; in manual mode
you can also just login inside the recording browser itself).

AUTO mode (--auto) safety: its auto-click NEVER clicks Buy/Sell/
Place Order/Logout/Delete/Submit-type/trade buttons (see
DANGEROUS_CLICK_WORDS). It only clicks navigation-type elements.

Run order in PyCharm:  1 Login and Save Token  ->  2b Download After-Login
Data (manual click, auto record)  ->  3 Check Offline Links  ->  4 Run
Offline Website.

🔐 Uses your saved login. Never share token.json/cookies.txt. Delete
   them after downloading. Login sessions expire -- if you get 401/login
   pages, re-run login_and_save.py (config 1) and try again.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import threading
import time
import urllib.parse
from collections import deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import download_streak as ds  # noqa: E402

try:
    import login_and_save as las  # noqa: E402
except Exception:  # pragma: no cover
    las = None

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_START = "https://www.streak.tech/dashboard"
# Buttons whose text contains any of these are NEVER auto-clicked --
# auto mode must open menus/tabs only, never trade, logout or delete.
DANGEROUS_CLICK_WORDS = (
    "buy", "sell", "place order", "order now", "confirm order",
    "logout", "log out", "sign out", "delete", "remove all",
    "submit", "pay now", "withdraw", "transfer", "square off",
    "exit position", "close position", "cancel order", "login with kite",
)
# Navigation-type elements the program clicks by itself. Plain <a href>
# links are NOT clicked (they are enqueued and visited directly).
CLICK_SELECTORS = (
    "button", "[role='button']", "[role='tab']", "[role='menuitem']",
    "[aria-haspopup='true']", "[aria-expanded]", "[data-dropdown]",
    ".dropdown-toggle", "nav button", "summary", "a[role='button']",
)


def is_safe_to_click(label: str) -> bool:
    """Auto-click guard: True only for menu/tab/dropdown-type labels."""
    text = " ".join((label or "").lower().split())
    return not any(word in text for word in DANGEROUS_CLICK_WORDS)


def auto_scroll(page, rounds: int = 6):
    """Auto-scroll to bottom (lazy-load) until the page stops growing."""
    try:
        last = page.evaluate("() => document.body ? document.body.scrollHeight : 0")
    except Exception:
        last = 0
    for _ in range(rounds):
        try:
            page.mouse.wheel(0, 5000)
            page.evaluate("() => window.scrollTo(0, document.body ? document.body.scrollHeight : 0)")
            page.wait_for_timeout(400)
            height = page.evaluate("() => document.body ? document.body.scrollHeight : 0")
        except Exception:
            break
        if height == last:
            break
        last = height


def collect_dom_links(page) -> list[str]:
    """All <a href> currently in the DOM (incl. menus opened by auto-clicks)."""
    try:
        hrefs = page.evaluate(
            "() => Array.from(document.querySelectorAll('a[href]')).map(a => a.href)")
        return [h for h in (hrefs or []) if h]
    except Exception:
        return []


def auto_explore_page(page, max_clicks: int):
    """FULLY AUTOMATIC exploration of one page: auto-scroll, then auto-click
    every safe menu/button/tab/dropdown element (up to max_clicks, repeated
    rounds for menus that appear after a click), collecting links after
    each click. Returns (links_found, clicks_done). User clicks nothing."""
    links: list[str] = []
    links.extend(collect_dom_links(page))
    auto_scroll(page)
    links.extend(collect_dom_links(page))
    clicked = 0
    for _round in range(3):
        if clicked >= max_clicks:
            break
        try:
            elements = page.query_selector_all(", ".join(CLICK_SELECTORS))
        except Exception:
            break
        round_clicked = 0
        for el in elements:
            if clicked >= max_clicks:
                break
            try:
                if not el.is_visible():
                    continue
                if (el.get_attribute("type") or "").lower() == "submit":
                    continue
                label = ""
                try:
                    label = el.inner_text(timeout=300) or ""
                except Exception:
                    label = ""
                if not label.strip():
                    label = (el.get_attribute("aria-label")
                             or el.get_attribute("title") or "")
                if not is_safe_to_click(label):
                    continue
                el.click(timeout=700)
            except Exception:
                continue
            clicked += 1
            round_clicked += 1
            try:
                page.wait_for_timeout(350)
            except Exception:
                pass
            links.extend(collect_dom_links(page))
            try:  # close popup so the next button is reachable
                page.keyboard.press("Escape")
                page.wait_for_timeout(150)
            except Exception:
                pass
        links.extend(collect_dom_links(page))
        if round_clicked == 0:
            break
    auto_scroll(page)
    links.extend(collect_dom_links(page))
    return links, clicked


def _utf8_console():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def resolve_token_path(raw) -> Path:
    """Find token.json reliably: as given (relative to the folder the
    process runs in), else in the PROJECT ROOT. PyCharm right-click runs
    and config runs can have different working folders -- the saved
    login always lives in the project root (login_and_save ROOT)."""
    if not raw:
        return ROOT / "token.json"
    p = Path(raw)
    if p.is_absolute():
        return p
    if p.exists():
        return p.resolve()
    root_p = ROOT / p
    return root_p if root_p.exists() else root_p


def token_summary(token_path) -> dict:
    """Safe diagnostic summary of token.json: counts/domains/key NAMES only,
    never cookie or token VALUES. Usable by --check-login and at startup."""
    p = Path(token_path) if token_path else ROOT / "token.json"
    if not p.exists():
        return {"found": False, "path": str(p), "usable": False}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception as e:
        return {"found": True, "path": str(p), "usable": False, "error": f"unreadable token.json ({e})"}
    cookies = data.get("cookies") or [] if isinstance(data, dict) else []
    now = time.time()
    def _exp(c):
        try:
            return float(c.get("expires") or 0)
        except Exception:
            return 0.0
    streak = [c for c in cookies if "streak.tech" in str(c.get("domain") or "")]
    usable_streak = [c for c in streak if _exp(c) <= 0 or _exp(c) > now]
    ls = data.get("local_storage") or {} if isinstance(data, dict) else {}
    return {
        "found": True, "path": str(p), "usable": bool(usable_streak or ds.find_auth_value(data)),
        "saved_at": data.get("saved_at", "") if isinstance(data, dict) else "",
        "saved_url": data.get("url", "") if isinstance(data, dict) else "",
        "cookie_count": len(cookies), "streak_cookie_count": len(streak),
        "usable_streak_cookies": len(usable_streak),
        "expired_count": sum(1 for c in cookies if 0 < _exp(c) <= now),
        "domains": sorted({str(c.get("domain")) for c in cookies if c.get("domain")}),
        "local_storage_keys": sorted(str(k) for k in ls.keys()) if isinstance(ls, dict) else [],
        "has_auth_token": bool(ds.find_auth_value(data)),
    }


def print_token_summary(token_path):
    s = token_summary(token_path)
    if not s["found"]:
        print(f"[login] token.json NOT FOUND at {s['path']}")
        print("[login] Run PyCharm config 1 (Login and Save Token) first -- it saves token.json in the project root.")
        return s
    if s.get("error"):
        print(f"[login] {s['error']} at {s['path']}")
        return s
    print(f"[login] token.json: {s['path']} (saved {s['saved_at'] or '?'}, from {s['saved_url'] or '?'})")
    print(f"[login] cookies: {s['cookie_count']} total, {s['streak_cookie_count']} for streak.tech "
          f"({s['usable_streak_cookies']} not expired, {s['expired_count']} expired); "
          f"localStorage keys: {', '.join(s['local_storage_keys']) or 'none'}; "
          f"auth token present: {'yes' if s['has_auth_token'] else 'no'}")
    if not s["usable"]:
        print("[login] WARNING: no usable streak.tech login cookie/token in this file -- "
              "the site will show the login/home page. Re-run config 1 and login again.")
    return s


def redirected_to_login(url: str) -> bool:
    """True if the browser ended on the marketing home page or a login page
    instead of an app page (saved session not accepted)."""
    if not (url or "").strip():
        return False  # transient/unknown -- never abort on an empty URL
    try:
        path = urllib.parse.urlparse(url).path.lower()
    except Exception:
        return False
    return "/login" in path or path in ("", "/")


def storage_state_from_token(token_path: Path) -> dict | None:
    """token.json (our format) -> Playwright storage_state dict."""
    try:
        data = json.loads(Path(token_path).read_text(encoding="utf-8"))
    except Exception:
        return None
    cookies = []
    now = time.time()
    for c in data.get("cookies") or []:
        if not isinstance(c, dict) or not str(c.get("name") or ""):
            continue
        try:
            exp = float(c.get("expires") or -1)
        except Exception:
            exp = -1
        if 0 < exp <= now:  # expired session cookie -- Playwright/site will reject it
            continue
        ss = c.get("sameSite") or "Lax"
        if ss not in ("Strict", "Lax", "None"):
            ss = "Lax"
        cookies.append({
            "name": str(c.get("name")), "value": str(c.get("value") or ""),
            "domain": c.get("domain") or ".streak.tech",
            "path": c.get("path") or "/",
            "expires": exp if exp > 0 else -1,
            "httpOnly": bool(c.get("httpOnly", False)),
            "secure": bool(c.get("secure", True)),
            "sameSite": ss,
        })
    origins = []
    ls = data.get("local_storage") or {}
    if ls:
        _u = urllib.parse.urlparse(data.get("url") or DEFAULT_START)
        origin = f"{_u.scheme}://{_u.netloc}"
        origins.append({"origin": origin,
                        "localStorage": [{"name": str(k), "value": str(v)} for k, v in ls.items()]})
    return {"cookies": cookies, "origins": origins} if (cookies or origins) else None


# Everything the app itself loads: JS/CSS bundles, fonts, images, JSON, wasm.
BUNDLE_EXT = {".js", ".mjs", ".css", ".woff", ".woff2", ".ttf", ".otf", ".eot",
              ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".ico", ".avif",
              ".wasm", ".json", ".map", ".mp4", ".webm"}


def is_bundle(url: str, ctype: str = "") -> bool:
    """A file the app needs to look/behave like online (JS/CSS/font/image)."""
    path = urllib.parse.urlparse(url).path.lower()
    ext = Path(path).suffix
    if ext in BUNDLE_EXT:
        return True
    ct = (ctype or "").lower()
    return any(k in ct for k in ("javascript", "text/css", "font/", "image/", "json"))


def is_api_response(url: str, ctype: str) -> bool:
    p = urllib.parse.urlparse(url)
    path = p.path.lower()
    return ("json" in (ctype or "") or path.endswith(".json")
            or "/api/" in path or "api." in (p.hostname or ""))


def save_bytes(out: Path, url: str, body: bytes, ctype: str, by_url: dict,
               discovered_from: str, depth: int, extra_hosts: list[str]) -> bool:
    if not body or not ds.is_allowed(url, extra_hosts):
        return False
    dest = ds.local_path_for(url, out)
    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(body)
        local_file = ds.relative_local_path(dest, Path(out))
    except Exception as e:  # one bad page/URL must never kill the recording
        print(f"    [save] WARNING could not save {url}: {e}")
        return False
    by_url[url] = {"url": url, "depth": depth, "discovered_from": discovered_from,
                   "status": 200, "content_type": ctype, "bytes": len(body),
                   "sha256": hashlib.sha256(body).hexdigest(), "title": "",
                   "local_file": local_file, "error": "",
                   "resumed_skip": False}
    return True


def slug_for(url: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", urllib.parse.urlparse(url).path.strip("/") or "home")[:80]


def bundle_report(by_url: dict) -> dict:
    """Count what the recording actually contains, by kind -- the answer to
    'did it download the bundles of files?'."""
    kinds = {".js": 0, ".mjs": 0, ".css": 0, ".json": 0, "font": 0, "image": 0, "other": 0}
    for e in by_url.values():
        url, ct = e.get("url", ""), (e.get("content_type") or "").lower()
        ext = Path(urllib.parse.urlparse(url).path).suffix.lower()
        if "html" in ct or ext in (".html", ".htm") or "__" in Path(e.get("local_file", "")).name:
            continue
        if ext in (".js", ".mjs"):
            kinds[ext] += 1
        elif ext == ".css" or "css" in ct:
            kinds[".css"] += 1
        elif ext == ".json" or "json" in ct or "/api/" in url:
            kinds[".json"] += 1
        elif ext in (".woff", ".woff2", ".ttf", ".otf", ".eot") or "font" in ct:
            kinds["font"] += 1
        elif ext in (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".ico", ".avif") or "image" in ct:
            kinds["image"] += 1
        elif ext:
            kinds["other"] += 1
    return kinds


def write_summary(out: Path, by_url: dict, start: str):
    pages = [e for e in by_url.values() if "html" in (e.get("content_type") or "") or e["local_file"].endswith(".html")]
    apis = [e for e in by_url.values() if is_api_response(e["url"], e.get("content_type", ""))]
    k = bundle_report(by_url)
    js_css = k[".js"] + k[".mjs"] + k[".css"]
    full = bool(js_css and (k[".json"] or apis))
    verdict = ("\u2713 Bundles look complete: JavaScript + CSS + data saved, "
               "the pages can work offline." if full else
               "\u26a0 Only pages/HTML saved so far. Open more pages in the browser "
               "(menus, dropdowns, strategy/scanner lists) so the app JS/CSS/JSON "
               "get recorded too.")
    def rows(items):
        out_rows = []
        for e in sorted(items, key=lambda x: x.get("url", "")):
            lf, url = e.get("local_file", ""), e.get("url", "")
            size = e.get("bytes")
            if size is None:  # older/hand-made manifest entries have no size
                fp = out / lf if lf else None
                size = fp.stat().st_size if fp is not None and fp.is_file() else 0
            out_rows.append(f"<li><a href='{lf}'>{url}</a> <small>({size} bytes)</small></li>")
        return "".join(out_rows)
    html_doc = f"""<!doctype html><meta charset="utf-8"><title>After-login data captured</title>
<h1>After-login data captured</h1><p>Start: {start}<br>
Pages: {len(pages)} · API/JSON responses: {len(apis)} · Total files: {len(by_url)}</p>
<h2>Pages (rendered HTML)</h2><ul>{rows(pages)}</ul>
<h2>API / JSON data (strategies, scanners, watchlists, holdings, orders…)</h2><ul>{rows(apis) or '<li>none captured</li>'}</ul>
<h2>Bundles (files the pages need to work offline)</h2>
<table><tr><th>JavaScript</th><td>{k['.js']}</td><th>JS modules</th><td>{k['.mjs']}</td></tr>
<tr><th>CSS</th><td>{k['.css']}</td><th>Fonts</th><td>{k['font']}</td></tr>
<tr><th>Images</th><td>{k['image']}</td><th>JSON/API</th><td>{k['.json']}</td></tr>
<tr><th>Other</th><td>{k['other']}</td><th>Pages</th><td>{len(pages)}</td></tr></table>
<p><strong>{verdict}</strong></p>
<p>Full details: manifest.json. Verify links: <code>python tools/check_offline.py {out.name} --also mirror</code></p>"""
    (out / "index.html").write_text(html_doc, encoding="utf-8")


# ------------------------------------------------------------------ report
def report_output(out: Path) -> int:
    """Print (and write REPORT.html) exactly what the recording contains.
    Answers 'do I need download_streak.py, or did this get the bundles?'
    without opening the browser or touching the network."""
    out = Path(out)
    if not out.is_dir():
        print(f"[report] folder not found: {out}")
        print("[report] nothing recorded yet. Run config 2b (manual mode) first, "
              "or point --out at your existing recording.")
        return 1
    by_url = ds.load_manifest(out)
    if not by_url:  # no manifest: fall back to what is on disk
        for fp in out.rglob("*"):
            if fp.is_file():
                by_url[str(fp.relative_to(out))] = {"url": fp.name, "local_file": str(fp.relative_to(out)),
                                                    "content_type": "", "bytes": fp.stat().st_size}
    pages = [e for e in by_url.values()
             if "html" in (e.get("content_type") or "") or e["local_file"].endswith((".html", ".htm"))]
    apis = [e for e in by_url.values() if is_api_response(e["url"], e.get("content_type", ""))]
    k = bundle_report(by_url)
    total = len(by_url)
    print("=" * 68)
    print(f"AFTER-LOGIN RECORDING: {out.resolve()}")
    print(f"  pages (rendered HTML) : {len(pages)}")
    print(f"  API / JSON data       : {len(apis)}")
    print(f"  JavaScript / modules  : {k['.js']} / {k['.mjs']}")
    print(f"  CSS                   : {k['.css']}")
    print(f"  fonts                 : {k['font']}")
    print(f"  images                : {k['image']}")
    print(f"  other files           : {k['other']}")
    print(f"  total files           : {total}")
    js_css = k[".js"] + k[".mjs"] + k[".css"]
    print("-" * 68)
    if total == 0:
        print("  This folder is EMPTY. Run config 2b and click some pages.")
    elif not pages and not apis:
        print("  Only bundles were saved (no pages). Open actual pages in the browser.")
    elif not js_css:
        print("  ⚠ No JavaScript/CSS recorded. Pages will look plain offline.")
        print("    Re-run 2b and open pages slowly; the app's JS/CSS loads with them.")
    else:
        print("  ✓ Bundles saved (JS + CSS). These pages can work offline.")
    if js_css and (k[".json"] or apis):
        print("  ✓ Your data (API/JSON) is saved too.")
    elif pages:
        print("  ⚠ No API/JSON yet: your strategies/scanners data loads when you")
        print("    open the strategies/scanners pages -- open them in 2b.")
    write_summary(out, by_url, "(report)")
    note = out / "REPORT.html"
    note.write_text((out / "index.html").read_text(encoding="utf-8")
                    .replace("After-login data captured", "Recording report"), encoding="utf-8")
    print("-" * 68)
    print(f"  Is it offline-perfect?  python tools/check_offline.py {out.name} --also mirror")
    print(f"  Browse it              python tools/offline_server.py --out {out.name} "
          f"--also mirror --host www.streak.tech")
    print(f"  Written: {out / 'index.html'}")
    return 0


# ------------------------------------------------------------------ static
def run_static(args, cookies, auth_headers) -> int:
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    by_url = ds.load_manifest(out) if args.resume else {}
    queue: deque[tuple[str, int, str]] = deque()
    seen: set[str] = set()
    def enqueue(u, depth, src, base=None):
        n = ds.normalise(u, base or u)
        if n and n not in seen and ds.is_allowed(n, args.extra_host):
            seen.add(n); queue.append((n, depth, src))
    enqueue(args.start, 0, "start")
    count = 0
    while queue and count < args.max_pages:
        url, depth, src = queue.popleft(); count += 1
        print(f"[{count}] depth={depth} {url}")
        if args.resume and url in by_url and by_url[url].get("local_file") and (out / by_url[url]["local_file"]).exists():
            continue
        try:
            status, ctype, body = ds.fetch(url, cookies, args.timeout, args.user_agent, auth_headers)
        except Exception as e:
            print(f"    failed: {e}"); continue
        ext0 = Path(urllib.parse.urlparse(url).path).suffix.lower()
        is_page = "html" in ctype or ext0 in ("", ".html", ".htm")
        if getattr(args, "no_dom", False) and is_page:
            pass  # --no-dom: keep only bundles/data files
        elif not save_bytes(out, url, body, ctype, by_url, src, depth, args.extra_host):
            continue
        if is_api_response(url, ctype):
            print(f"    [api] saved {len(body)} bytes JSON")
        text = body.decode("utf-8", "ignore")
        ext = Path(urllib.parse.urlparse(url).path).suffix.lower()
        found, base = [], url
        if "html" in ctype or ext in ("", ".html"):
            _t, found, base = ds.parse_page(text, url)
        elif ext in (".js", ".json", ".txt", ".xml") or "json" in ctype or "javascript" in ctype:
            found = ds.extract_links_from_text(text)
        if depth < args.max_depth:
            for link in found:
                enqueue(link, depth + 1, url, base=base)
        if args.delay:
            time.sleep(args.delay)
    ds.save_manifest(out, by_url)
    write_summary(out, by_url, args.start)
    print(f"\nDone. {len(by_url)} files in {out} (see {out}/index.html)")
    return 0


# ------------------------------------------------------------------ browser
def browser_mode(args) -> str:
    """static > manual > auto; default is MANUAL (user clicks, tool records)."""
    if getattr(args, "static", False):
        return "static"
    if getattr(args, "manual", False):
        return "manual"
    if getattr(args, "auto", False):
        return "auto"
    return "manual"


def prepare_state(args, token_path):
    """Saved Playwright login from token.json; auto-opens the one-time
    Kite login (login_and_save) only if there is no usable token."""
    token_path = resolve_token_path(str(token_path)) if token_path else resolve_token_path(None)
    state = storage_state_from_token(token_path) if token_path.exists() else None
    if not state and getattr(args, "auto_login", True) and las is not None:
        print("[auto-login] No usable token.json found -- opening the login ONCE.")
        print("[auto-login] Type your Kite password/PIN in that browser window. "
              "After that, capture starts -- in manual mode YOU click the pages.")
        try:
            las.run_browser(args.start, 300, ROOT)
        except Exception as e:
            print(f"[auto-login] failed: {e}")
        state = storage_state_from_token(token_path) if token_path and token_path.exists() else None
    return state


def flush_responses(responses, start_idx, out, by_url, source_url, extra_hosts):
    """Save every not-yet-saved API/asset response (manual recording)."""
    idx, saved = start_idx, 0
    while idx < len(responses):
        r = responses[idx]; idx += 1
        try:
            if r.status != 200:
                continue
            ctype = (r.headers or {}).get("content-type", "")
            ext = Path(urllib.parse.urlparse(r.url).path).suffix.lower()
            if is_api_response(r.url, ctype) or is_bundle(r.url, ctype) or ext in ds.ASSET_EXTS:
                body = r.body()
                if ext == ".css":
                    try:
                        body = ds.rewrite_links(body.decode("utf-8", "ignore"),
                                                r.url, out, extra_hosts).encode("utf-8")
                    except Exception:
                        pass
                if save_bytes(out, r.url, body, ctype.split(";")[0], by_url,
                              source_url, 0, extra_hosts):
                    saved += 1
                    if is_api_response(r.url, ctype):
                        print(f"    [manual-record] API {r.url} ({len(body)} bytes)")
                    else:
                        kind = urllib.parse.urlparse(r.url).path.rsplit(".", 1)[-1].upper()
                        print(f"    [manual-record] {kind or 'FILE'} {r.url} ({len(body)} bytes)")
        except Exception:
            continue
    return idx, saved


def snapshot_page(page, out, by_url, extra_hosts, rewrite: bool = True):
    """Save current rendered DOM + browser storage for page.url.
    With rewrite=True (default) internal links are pointed at the local
    mirror files, so the recorded page also works offline.
    Returns (url, sha256) or (None, '')."""
    try:
        url = page.url
        content = page.content()
    except Exception:
        return None, ""
    if not url:
        return None, ""
    if rewrite:
        try:
            content = ds.rewrite_links(content, url, out, extra_hosts)
        except Exception as e:  # rewriting must never lose the page
            print(f"[manual] WARNING could not rewrite links for {url}: {e}")
    data = content.encode("utf-8")
    try:
        save_bytes(out, url, data, "text/html", by_url, "manual", 0, extra_hosts)
    except Exception as e:  # never let one page kill manual recording
        print(f"[manual] WARNING could not save page {url}: {e}")
        return None, ""
    try:
        storage = {"url": url,
                   "local_storage": page.evaluate("() => Object.fromEntries(Object.entries(localStorage))"),
                   "session_storage": page.evaluate("() => Object.fromEntries(Object.entries(sessionStorage))")}
        sp = out / (urllib.parse.urlparse(url).hostname or "streak.tech") / "__after_login__" / f"{slug_for(url)}-storage.json"
        sp.parent.mkdir(parents=True, exist_ok=True)
        sp.write_text(json.dumps(storage, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass
    return url, hashlib.sha256(data).hexdigest()


def run_manual(args, token_path: Path | None) -> int:
    """MANUAL mode (default): YOU click/open links in the browser yourself;
    the tool continually records every page + API response for the links
    YOU open. It never auto-clicks and never fetches links on its own.
    Stop by pressing ENTER in this console or closing the browser."""
    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:
        print(f"Playwright is not installed ({e}).")
        print("Install once:  pip install playwright  &&  playwright install chromium")
        print("Or run with --static (no browser):  python3 tools/download_after_login.py --static")
        return 2
    if args.headless:
        print("[manual] --headless does not work in manual mode (you need to click in a visible browser); forcing visible window.")
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    by_url = ds.load_manifest(out) if args.resume else {}
    state = prepare_state(args, token_path)
    if not state:
        print("[manual] No saved login found -- browser will open logged-out. "
              "Login with Kite manually in it, then click around; everything you open will be recorded.")
    print("=" * 70)
    print("MANUAL MODE: click / open any links YOU want in the browser window.")
    print("This tool continually records ONLY those pages + their API/JSON data.")
    print("It will NOT auto-click or fetch any other links by itself.")
    print("When finished: press ENTER here in the PyCharm console (or close the browser).")
    print("=" * 70)
    stop = threading.Event()
    def _wait_enter():
        try:
            sys.stdin.readline()
        except Exception:
            pass
        stop.set()
    threading.Thread(target=_wait_enter, daemon=True).start()
    responses: list = []
    flushed, total_api = 0, 0
    visited: list[str] = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=False)  # manual needs a visible window
        ctx = browser.new_context(storage_state=state) if state else browser.new_context()
        page = ctx.new_page()
        page.on("response", lambda r: responses.append(r))
        try:
            page.goto(args.start, wait_until="domcontentloaded", timeout=int(args.timeout * 1000))
        except Exception:
            try:
                page.wait_for_timeout(1500)
            except Exception:
                pass
        # Did the site accept the saved login? Bounce to home/login = NO.
        warned_login = False
        try:
            page.wait_for_timeout(2500)
            if redirected_to_login(page.url):
                warned_login = True
                print("!" * 70)
                print("[login] WARNING: saved login was NOT accepted -- the site sent this")
                print(f"[login] browser to the home/login page ({page.url}) instead of the dashboard.")
                print("[login] Usual reasons: Kite/Streak session in token.json expired")
                print("[login] (sessions expire regularly), or token.json was saved before")
                print("[login] login fully finished, or the wrong token.json was found")
                print("[login] (see [login] token.json: ... line above).")
                print("[login] WHAT TO DO NOW: login with Kite manually IN THIS BROWSER")
                print("[login] WINDOW, then click your pages -- recording continues and a")
                print("[login] fresh token.json is saved when you finish. Or press ENTER,")
                print("[login] re-run PyCharm config 1 (Login and Save Token), then 2b again.")
                print("!" * 70)
        except Exception:
            pass
        last_url, last_hash, last_snap = "", "", 0.0
        while not stop.is_set():
            flushed, n = flush_responses(responses, flushed, out, by_url,
                                         last_url or args.start, args.extra_host)
            total_api += n
            try:
                if page.is_closed():
                    print("[manual] browser closed -- finishing.")
                    break
                cur = page.url
            except Exception:
                break
            now = time.time()
            if cur and redirected_to_login(cur):
                if not warned_login:
                    warned_login = True
                    print(f"[manual] At home/login page ({cur}) -- login manually in this browser, "
                          "then click your pages; recording starts after login. Login page itself is not saved.")
                try:
                    page.wait_for_timeout(700)
                except Exception:
                    break
                continue
            if cur and cur != last_url:
                u, h = snapshot_page(page, out, by_url, args.extra_host, rewrite=args.rewrite)
                if u:
                    visited.append(u); last_url, last_hash, last_snap = u, h, now
                    print(f"[manual] recording page you opened: {u}")
            elif cur and now - last_snap >= 5:
                try:
                    h_now = hashlib.sha256(page.content().encode("utf-8")).hexdigest()
                except Exception:
                    h_now = ""
                if h_now and h_now != last_hash:
                    u, h = snapshot_page(page, out, by_url, args.extra_host, rewrite=args.rewrite)
                    if u:
                        last_url, last_hash, last_snap = u, h, now
                        print(f"[manual] recording updated page (your click/tab): {u}")
            try:
                page.wait_for_timeout(700)
            except Exception:
                break
        # final flush + snapshot + refreshed login, while browser still open
        try:
            flushed, n = flush_responses(responses, flushed, out, by_url,
                                         last_url or args.start, args.extra_host)
            total_api += n
            snapshot_page(page, out, by_url, args.extra_host, rewrite=args.rewrite)
        except Exception:
            pass
        if las is not None:
            try:
                local, session = {}, {}
                try:
                    local = page.evaluate("() => Object.fromEntries(Object.entries(localStorage))") or {}
                    session = page.evaluate("() => Object.fromEntries(Object.entries(sessionStorage))") or {}
                except Exception:
                    pass
                tp, cp = las.save_login_files(ctx.cookies(), page.url, local, session, ROOT)
                print(f"[login] refreshed {tp} + {cp}")
            except Exception as e:
                print(f"[login] could not refresh token.json: {e}")
        try:
            browser.close()
        except Exception:
            pass
    ds.save_manifest(out, by_url)
    write_summary(out, by_url, args.start)
    print(f"\nDone (manual). You opened {len(set(visited))} page(s); "
          f"{total_api} API/asset response(s) recorded; {len(by_url)} files in {out}.")
    print("Only links YOU opened were recorded -- no auto-fetching was done. "
          f"Open {out}/index.html for the summary.")
    return 0


def run_browser(args, token_path: Path | None) -> int:
    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:
        print(f"Playwright is not installed ({e}).")
        print("Install once:  pip install playwright  &&  playwright install chromium")
        print("Or run with --static (no browser):  python3 tools/download_after_login.py --static")
        return 2
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    by_url = ds.load_manifest(out) if args.resume else {}
    state = prepare_state(args, token_path)
    if not state:
        print("[login] No usable token.json. Run PyCharm config 1 (Login and Save Token) "
              "first, then config 2b with --auto again. (Default manual mode does not need this.)")
        return 2
    queue: deque[tuple[str, int, str]] = deque()
    seen: set[str] = set()
    def enqueue(u, depth, src, base=None):
        n = ds.normalise(u, base or u)
        if n and n not in seen and ds.is_allowed(n, args.extra_host):
            seen.add(n); queue.append((n, depth, src)); return n
        return None
    enqueue(args.start, 0, "start")
    responses: list = []
    count = 0
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=args.headless)
        ctx = browser.new_context(storage_state=state) if state else browser.new_context()
        page = ctx.new_page()
        page.on("response", lambda r: responses.append(r))
        while queue and count < args.max_pages:
            url, depth, src = queue.popleft(); count += 1
            print(f"[{count}] depth={depth} {url}")
            responses.clear()
            try:
                page.goto(url, wait_until="networkidle", timeout=int(args.timeout * 1000))
            except Exception:
                try:
                    page.wait_for_timeout(1500)
                except Exception:
                    continue
            if redirected_to_login(page.url):
                print(f"[login] Saved login NOT accepted: {url} redirected to {page.url} (home/login page).")
                print("[login] Session expired or token.json saved too early. Re-run PyCharm config 1 "
                      "(Login and Save Token), login fully, then run --auto again. "
                      "Tip: `python3 tools/download_after_login.py --check-login` shows what is in token.json.")
                break
            # 1) snapshot BEFORE auto-clicks, saved under the requested URL
            found: list[str] = []
            base = url
            try:
                initial = page.content()
                save_bytes(out, url, initial.encode("utf-8"), "text/html", by_url, src, depth, args.extra_host)
                _t, _found0, base = ds.parse_page(initial, url)
                found.extend(_found0)
            except Exception:
                pass
            # 2) also refresh shared JS/CSS/fonts so this mirror works offline
            try:
                flush_responses(responses, 0, out, by_url, url, args.extra_host)
            except Exception:
                pass
            # 3) FULLY AUTOMATIC: the program clicks menus/dropdowns/tabs/
            #    popups and scrolls BY ITSELF. You click nothing.
            #    Dangerous buttons (Buy/Sell/Order/Logout...) are never clicked.
            try:
                auto_links, n_clicked = auto_explore_page(page, args.clicks)
                found.extend(auto_links)
                print(f"    [auto] clicked {n_clicked} menu/button/tab elements itself; "
                      f"{len(set(found))} links discovered on this page")
            except Exception as e:
                print(f"    [auto] explore skipped: {e}")
            # 3) rendered HTML after auto-clicks (expanded menus/tabs included).
            #    If an auto-click navigated (SPA route), save under final URL too.
            try:
                content = page.content()
                final_url = page.url or url
                if final_url != url:
                    save_bytes(out, final_url, content.encode("utf-8"), "text/html",
                               by_url, src, depth, args.extra_host)
                else:
                    save_bytes(out, url, content.encode("utf-8"), "text/html",
                               by_url, src, depth, args.extra_host)
                _t, _found1, base = ds.parse_page(content, final_url)
                found.extend(_found1)
            except Exception:
                continue
            # every network response this page loaded = after-login API data + JS/CSS
            for r in responses:
                try:
                    if r.status != 200:
                        continue
                    ctype = (r.headers or {}).get("content-type", "")
                    if is_api_response(r.url, ctype) or Path(urllib.parse.urlparse(r.url).path).suffix.lower() in ds.ASSET_EXTS:
                        body = r.body()
                        if save_bytes(out, r.url, body, ctype.split(";")[0], by_url, url, depth, args.extra_host):
                            if is_api_response(r.url, ctype):
                                print(f"    [api] {r.url} ({len(body)} bytes)")
                except Exception:
                    pass
            # browser storage for this page
            try:
                storage = {"url": page.url,
                           "local_storage": page.evaluate("() => Object.fromEntries(Object.entries(localStorage))"),
                           "session_storage": page.evaluate("() => Object.fromEntries(Object.entries(sessionStorage))")}
                sp = out / (urllib.parse.urlparse(url).hostname or "streak.tech") / "__after_login__" / f"{slug_for(url)}-storage.json"
                sp.parent.mkdir(parents=True, exist_ok=True)
                sp.write_text(json.dumps(storage, indent=2, ensure_ascii=False), encoding="utf-8")
            except Exception:
                pass
            if depth < args.max_depth:
                for link in found:
                    enqueue(link, depth + 1, url, base=base)
            if args.delay:
                page.wait_for_timeout(int(args.delay * 1000))
        # refresh saved login from this session
        if las is not None:
            try:
                tp, cp = las.save_login_files(ctx.cookies(), page.url, {}, {}, ROOT)
                print(f"[login] refreshed {tp} + {cp}")
            except Exception as e:
                print(f"[login] could not refresh token.json: {e}")
        browser.close()
    ds.save_manifest(out, by_url)
    write_summary(out, by_url, args.start)
    print(f"\nDone. {len(by_url)} files in {out} (open {out}/index.html)")
    return 0


def main(argv=None) -> int:
    _utf8_console()
    ap = argparse.ArgumentParser(description="Download AFTER-LOGIN data MANUAL (default): you click in the browser, tool continually records any links you open + API/JSON. --auto = program clicks/fetches itself.")
    ap.add_argument("start_url", nargs="?", help="first logged-in page (default: dashboard); same as --start")
    ap.add_argument("--start", default=DEFAULT_START, help="first logged-in page (default: dashboard)")
    ap.add_argument("--out", default="mirror-after-login")
    ap.add_argument("--token", default="token.json", help="token.json from login_and_save.py (project root)")
    ap.add_argument("--cookies", help="cookies.txt alternative to --token")
    ap.add_argument("--static", action="store_true", help="no browser: fetch pages/APIs with cookies+token directly")
    ap.add_argument("--manual", action="store_true", help="MANUAL mode (DEFAULT): YOU click/open links in the visible browser; tool continually records only what you open, until ENTER/browser close. No auto-clicking, no fetching random links")
    ap.add_argument("--auto", action="store_true", help="AUTO mode (optional): program itself clicks menus/tabs and continually fetches discovered links (previous behaviour)")
    ap.add_argument("--headless", action="store_true", help="browser mode without a visible window (login must already be in token.json)")
    ap.add_argument("--max-depth", type=int, default=4)
    ap.add_argument("--max-pages", type=int, default=300)
    ap.add_argument("--clicks", type=int, default=25, help="AUTO mode only: max safe menu/button/tab elements the program clicks itself per page (default 25; Buy/Sell/Order/Logout-type buttons are never clicked)")
    ap.add_argument("--auto-login", action=argparse.BooleanOptionalAction, default=True, help="if token.json is missing/expired, automatically open the one-time Kite login, save token.json, then continue AUTO (use --no-auto-login to require config 1 first)")
    ap.add_argument("--delay", type=float, default=0.3)
    ap.add_argument("--timeout", type=float, default=30)
    ap.add_argument("--user-agent", default="Mozilla/5.0 (compatible; streak-after-login/1.0)")
    ap.add_argument("--rewrite", action=argparse.BooleanOptionalAction, default=True,
                    help="point internal links in recorded pages at the local files so the after-login mirror also works offline (default: on; --no-rewrite keeps raw snapshots)")
    ap.add_argument("--resume", action=argparse.BooleanOptionalAction, default=True)
    ap.add_argument("--extra-host", action="append", default=[])
    ap.add_argument("--report", action="store_true",
                    help="no browser: show what your existing recording contains (pages, JS/CSS bundles, API/JSON, fonts, images) + whether it looks complete; also writes REPORT.html")
    ap.add_argument("--no-dom", action="store_true",
                    help="record only the files the browser loads (JS/CSS/fonts/images/API JSON), not the rendered HTML of pages you open")
    ap.add_argument("--check-login", action="store_true", help="only check token.json (file found? how many streak cookies? expired? auth token?) and exit -- prints NO secret values")
    args = ap.parse_args(argv)
    if args.start_url:
        args.start = args.start_url

    token_path = resolve_token_path(args.token)
    if args.report:
        return report_output(Path(args.out))
    cookies = ds.load_cookies(args.cookies, None)
    auth_headers = {}
    if token_path and token_path.exists():
        cookies.update(ds.load_cookies_from_token(str(token_path)))
        auth_headers = ds.load_auth_header(str(token_path))
    if args.check_login:
        s = print_token_summary(token_path)
        print("[check-login] usable saved login: YES" if s.get("usable") else
              "[check-login] usable saved login: NO -- re-run config 1 (Login and Save Token), "
              "wait until it prints 'Saved ...token.json', then run this check again.")
        return 0 if s.get("usable") else 2
    mode = browser_mode(args)
    if mode == "static":
        if not cookies and not auth_headers:
            print("[login] no token.json/cookies found -- static mode will only get public pages. "
                  "Run login_and_save.py first (PyCharm config 1).")
        return run_static(args, cookies, auth_headers)
    print_token_summary(token_path)
    if mode == "auto":
        return run_browser(args, token_path)
    return run_manual(args, token_path)


if __name__ == "__main__":
    raise SystemExit(main())
