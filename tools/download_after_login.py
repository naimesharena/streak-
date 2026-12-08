#!/usr/bin/env python3
"""
download_after_login.py -- Download the data that only exists AFTER LOGIN.

The normal downloader saves pages. This tool goes one step further for
logged-in app data (your dashboard, strategies, scanners, watchlists,
holdings, orders -- loaded by the app through API calls after login):

  BROWSER MODE (recommended, needs Playwright):
    python3 tools/download_after_login.py
    -> opens Chromium WITH your saved login (token.json from
       login_and_save.py), visits the dashboard and every menu/submenu
       page it discovers, clicks dropdowns/popups, scrolls (lazy load),
       and saves for every page:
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

FULLY AUTOMATIC (as requested from the start): you do NOT click menus,
dropdowns or pages yourself, and you do NOT capture anything manually.
The program itself clicks every safe menu/button/tab/popup element,
scrolls, follows pages-inside-pages, and saves the API data. The ONLY
thing you ever type is your Kite password/PIN once, inside Kite's own
page, during login (config 1 -- or auto-opened by this tool if
token.json is missing). After that: press Run, wait, done.

SAFETY: auto-click NEVER clicks Buy/Sell/Place Order/Logout/Delete/
Submit-type/trade buttons (see DANGEROUS_CLICK_WORDS). It only clicks
navigation-type elements (menus, tabs, dropdowns, expanders).

Run order in PyCharm:  1 Login and Save Token  ->  2b Download After-Login
Data (auto)  ->  3 Check Offline Links  ->  4 Run Offline Website.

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


def storage_state_from_token(token_path: Path) -> dict | None:
    """token.json (our format) -> Playwright storage_state dict."""
    try:
        data = json.loads(Path(token_path).read_text(encoding="utf-8"))
    except Exception:
        return None
    cookies = []
    for c in data.get("cookies") or []:
        cookies.append({
            "name": c.get("name", ""), "value": c.get("value", ""),
            "domain": c.get("domain") or ".streak.tech",
            "path": c.get("path") or "/",
            "expires": float(c.get("expires") or -1) or -1,
            "httpOnly": bool(c.get("httpOnly", False)),
            "secure": bool(c.get("secure", True)),
            "sameSite": c.get("sameSite") or "Lax",
        })
    origins = []
    ls = data.get("local_storage") or {}
    if ls:
        _u = urllib.parse.urlparse(data.get("url") or DEFAULT_START)
        origin = f"{_u.scheme}://{_u.netloc}"
        origins.append({"origin": origin,
                        "localStorage": [{"name": str(k), "value": str(v)} for k, v in ls.items()]})
    return {"cookies": cookies, "origins": origins} if cookies else None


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
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(body)
    by_url[url] = {"url": url, "depth": depth, "discovered_from": discovered_from,
                   "status": 200, "content_type": ctype, "bytes": len(body),
                   "sha256": hashlib.sha256(body).hexdigest(), "title": "",
                   "local_file": str(dest.relative_to(out)), "error": "",
                   "resumed_skip": False}
    return True


def slug_for(url: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", urllib.parse.urlparse(url).path.strip("/") or "home")[:80]


def write_summary(out: Path, by_url: dict, start: str):
    pages = [e for e in by_url.values() if "html" in (e.get("content_type") or "") or e["local_file"].endswith(".html")]
    apis = [e for e in by_url.values() if is_api_response(e["url"], e.get("content_type", ""))]
    def rows(items):
        return "".join(f"<li><a href='{e['local_file']}'>{e['url']}</a> "
                       f"<small>({e['bytes']} bytes)</small></li>" for e in sorted(items, key=lambda x: x["url"]))
    html_doc = f"""<!doctype html><meta charset="utf-8"><title>After-login data captured</title>
<h1>After-login data captured</h1><p>Start: {start}<br>
Pages: {len(pages)} · API/JSON responses: {len(apis)} · Total files: {len(by_url)}</p>
<h2>Pages (rendered HTML)</h2><ul>{rows(pages)}</ul>
<h2>API / JSON data (strategies, scanners, watchlists, holdings, orders…)</h2><ul>{rows(apis) or '<li>none captured</li>'}</ul>
<p>Full details: manifest.json in this folder.</p>"""
    (out / "index.html").write_text(html_doc, encoding="utf-8")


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
        if not save_bytes(out, url, body, ctype, by_url, src, depth, args.extra_host):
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
    state = storage_state_from_token(token_path) if token_path and token_path.exists() else None
    if not state and getattr(args, "auto_login", True) and las is not None:
        print("[auto-login] No usable token.json found -- opening the login ONCE, automatically.")
        print("[auto-login] Type your Kite password/PIN in that browser window; "
              "after that everything (menus, pages, data) runs AUTO, no clicking by you.")
        try:
            las.run_browser(args.start, 300, ROOT)
        except Exception as e:
            print(f"[auto-login] failed: {e}")
        state = storage_state_from_token(token_path) if token_path and token_path.exists() else None
    if not state:
        print("[login] No usable token.json. Run PyCharm config 1 (Login and Save Token) "
              "first, then config 2b again.")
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
            # 2) FULLY AUTOMATIC: the program clicks menus/dropdowns/tabs/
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
    ap = argparse.ArgumentParser(description="Download AFTER-LOGIN data: dashboard pages + API/JSON (strategies, scanners, holdings…) + browser storage")
    ap.add_argument("start_url", nargs="?", help="first logged-in page (default: dashboard); same as --start")
    ap.add_argument("--start", default=DEFAULT_START, help="first logged-in page (default: dashboard)")
    ap.add_argument("--out", default="mirror-after-login")
    ap.add_argument("--token", default="token.json", help="token.json from login_and_save.py (project root)")
    ap.add_argument("--cookies", help="cookies.txt alternative to --token")
    ap.add_argument("--static", action="store_true", help="no browser: fetch pages/APIs with cookies+token directly")
    ap.add_argument("--headless", action="store_true", help="browser mode without a visible window (login must already be in token.json)")
    ap.add_argument("--max-depth", type=int, default=4)
    ap.add_argument("--max-pages", type=int, default=300)
    ap.add_argument("--clicks", type=int, default=25, help="AUTO: max safe menu/button/tab elements the program clicks itself per page (default 25; Buy/Sell/Order/Logout-type buttons are never clicked)")
    ap.add_argument("--auto-login", action=argparse.BooleanOptionalAction, default=True, help="if token.json is missing/expired, automatically open the one-time Kite login, save token.json, then continue AUTO (use --no-auto-login to require config 1 first)")
    ap.add_argument("--delay", type=float, default=0.3)
    ap.add_argument("--timeout", type=float, default=30)
    ap.add_argument("--user-agent", default="Mozilla/5.0 (compatible; streak-after-login/1.0)")
    ap.add_argument("--resume", action=argparse.BooleanOptionalAction, default=True)
    ap.add_argument("--extra-host", action="append", default=[])
    args = ap.parse_args(argv)
    if args.start_url:
        args.start = args.start_url

    token_path = Path(args.token) if args.token else None
    cookies = ds.load_cookies(args.cookies, None)
    auth_headers = {}
    if token_path and token_path.exists():
        cookies.update(ds.load_cookies_from_token(str(token_path)))
        auth_headers = ds.load_auth_header(str(token_path))
    if args.static:
        if not cookies and not auth_headers:
            print("[login] no token.json/cookies found -- static mode will only get public pages. "
                  "Run login_and_save.py first (PyCharm config 1).")
        return run_static(args, cookies, auth_headers)
    return run_browser(args, token_path)


if __name__ == "__main__":
    raise SystemExit(main())
