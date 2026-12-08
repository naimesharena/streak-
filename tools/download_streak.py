#!/usr/bin/env python3
"""
download_streak.py -- Mirror the ENTIRE streak.tech website, including the
login-gated dashboard/app, before it shuts down on 10 Dec 2026, 4:00 PM IST.

What it does
------------
* Breadth-first crawls every menu / submenu / dropdown link it finds
  (<a href>, <link>, <script src>, <img src>, srcset, CSS url(...),
  robots.txt and sitemap.xml), across the allowed streak.tech hosts.
* Downloads pages + assets (CSS/JS/images/fonts) to  mirror/<host>/<path>.
* Supports the LOGIN-GATED app: after you "Login with Kite" in your own
  browser, export your session cookies (see LOGIN_AND_YOUR_DATA.md) and
  pass  --cookies cookies.txt  .  The crawler then replays that session so
  /dashboard, Scalper, Strategies, Scanners, Watchlist, Holdings,
  Order Book / Positions etc. are captured too.
  NEVER share your password, Kite PIN, or cookies.txt with anyone.
* Writes manifest.json + manifest.csv (url, local file, status, title,
  bytes, sha256, discovered-from) so you can prove what was captured.
* --list-only : only discover/print URLs, download nothing.
* --rewrite   : rewrite absolute asset/page URLs in saved HTML/CSS to
  local relative paths so the mirror browses offline (best effort).

Stdlib only -- no pip install needed.  Python 3.9+.

Examples
--------
  # 1) Public pages only (no login):
  python3 tools/download_streak.py --out mirror

  # 2) Full site incl. logged-in dashboard (recommended, before 10 Dec):
  python3 tools/download_streak.py --out mirror --cookies cookies.txt

  # 3) Just list every URL in all menus/submenus/dropdowns:
  python3 tools/download_streak.py --list-only

  # 4) Resume / go deeper:
  python3 tools/download_streak.py --out mirror --cookies cookies.txt \
      --max-depth 8 --max-pages 5000 --delay 0.3
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import html
import json
import mimetypes
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import deque
from html.parser import HTMLParser
from pathlib import Path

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
# Hosts that belong to the Streak website (sub-domains included via suffix).
ALLOWED_SUFFIXES = ("streak.tech",)
# Extra seed file shipped in this repo: every help article + every FAQ URL
# discovered by crawling help.streak.tech menus (see archive/data/seeds.txt).
SEED_FILE = Path(__file__).resolve().parent.parent / "archive" / "data" / "seeds.txt"

SKIP_SCHEMES = ("mailto:", "tel:", "javascript:", "data:", "sms:")
ASSET_EXTS = {".css", ".js", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg",
              ".ico", ".woff", ".woff2", ".ttf", ".eot", ".json", ".xml",
              ".txt", ".mp4", ".webm", ".pdf"}


class LinkParser(HTMLParser):
    """Collect href/src/srcset links + page <title> from a document."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links: list[str] = []
        self.title = ""
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "title":
            self._in_title = True
        for key in ("href", "src"):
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

    def handle_data(self, data):
        if self._in_title:
            self.title += data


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
    # Drop fragment; keep query only if it looks like a real page param.
    return urllib.parse.urlunparse((p.scheme, p.netloc, p.path, "", p.query, ""))


def local_path_for(url: str, out: Path) -> Path:
    p = urllib.parse.urlparse(url)
    host = p.hostname or "streak.tech"
    path = urllib.parse.unquote(p.path or "/")
    if path.endswith("/"):
        path += "index.html"
    elif "." not in Path(path).name:
        path += "/index.html"
    if p.query:
        q = re.sub(r"[^A-Za-z0-9._-]+", "_", p.query)[:80]
        stem = Path(path)
        path = str(stem.with_name(f"{stem.name}__{q}"))
    return out / host / path.lstrip("/")


def load_cookies(path: str | None, cookie_string: str | None) -> dict:
    """Return {name: value}. Supports Netscape cookies.txt and raw strings."""
    cookies: dict[str, str] = {}
    if cookie_string:
        for part in cookie_string.split(";"):
            if "=" in part:
                k, v = part.split("=", 1)
                cookies[k.strip()] = v.strip()
    if path:
        for line in Path(path).read_text(errors="ignore").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            fields = line.split("\t")
            if len(fields) >= 7:
                cookies[fields[5]] = fields[6]
            elif "=" in line:  # tolerate "a=b; c=d" files
                for part in line.split(";"):
                    if "=" in part:
                        k, v = part.split("=", 1)
                        cookies[k.strip()] = v.strip()
    return cookies


def fetch(url: str, cookies: dict, timeout: float, ua: str):
    headers = {"User-Agent": ua, "Accept": "*/*"}
    if cookies:
        headers["Cookie"] = "; ".join(f"{k}={v}" for k, v in cookies.items())
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status, resp.headers.get_content_type() or "", resp.read()


def rewrite_links(text: str, base_url: str, out: Path) -> str:
    """Best-effort: point absolute streak.tech URLs at local mirror files."""
    def repl(m):
        raw = m.group(2)
        abs_url = normalise(raw, base_url)
        if not abs_url or not is_allowed(abs_url, []):
            return m.group(0)
        local = local_path_for(abs_url, out)
        page_dir = local_path_for(base_url, out).parent
        try:
            rel = os.path.relpath(local, page_dir)
        except ValueError:
            return m.group(0)
        return f'{m.group(1)}"{rel}"' if '"' in m.group(0) else m.group(0)

    return re.sub(r'((?:href|src)\s*=\s*")([^"]+)', repl, text, flags=re.I)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Mirror streak.tech incl. logged-in dashboard.")
    ap.add_argument("--out", default="mirror", help="output directory (default: mirror/)")
    ap.add_argument("--cookies", help="Netscape cookies.txt exported AFTER Login with Kite")
    ap.add_argument("--cookie-string", help="raw 'a=b; c=d' cookie string (alternative)")
    ap.add_argument("--seed", action="append", default=[], help="extra seed URL (repeatable)")
    ap.add_argument("--extra-host", action="append", default=[], help="extra allowed host (repeatable)")
    ap.add_argument("--max-depth", type=int, default=6)
    ap.add_argument("--max-pages", type=int, default=3000)
    ap.add_argument("--delay", type=float, default=0.2, help="seconds between requests")
    ap.add_argument("--timeout", type=float, default=30)
    ap.add_argument("--user-agent", default="Mozilla/5.0 (compatible; streak-archive/1.0)")
    ap.add_argument("--list-only", action="store_true", help="discover URLs, download nothing")
    ap.add_argument("--rewrite", action="store_true", help="rewrite saved HTML/CSS links to local files")
    ap.add_argument("--no-seed-file", action="store_true", help="ignore archive/data/seeds.txt")
    args = ap.parse_args(argv)

    out = Path(args.out)
    cookies = load_cookies(args.cookies, args.cookie_string)
    if cookies:
        print(f"[login] replaying {len(cookies)} cookies (values never printed)")
    else:
        print("[login] no cookies supplied -- public pages only; dashboard will return the login wall")

    seeds = list(DEFAULT_SEEDS) + list(args.seed)
    if not args.no_seed_file and SEED_FILE.exists():
        seeds += [ln.strip() for ln in SEED_FILE.read_text().splitlines()
                  if ln.strip() and not ln.strip().startswith("#")]

    queue: deque[tuple[str, int, str]] = deque()
    seen: dict[str, dict] = {}

    def enqueue(url, depth, src, base=None):
        u = normalise(url, base or url)
        if u and u not in seen and is_allowed(u, args.extra_host):
            seen[u] = {"url": u, "depth": depth, "discovered_from": src}
            queue.append((u, depth, src))

    for s in seeds:
        enqueue(s, 0, "seed")

    # robots.txt + sitemap.xml for each seed host (extra menu/page discovery)
    if not args.list_only:
        out.mkdir(parents=True, exist_ok=True)
    for host in sorted({urllib.parse.urlparse(s).netloc for s in seeds}):
        for suffix in ("robots.txt", "sitemap.xml"):
            u = f"https://{host}/{suffix}"
            if u in seen:
                continue
            try:
                status, ctype, body = fetch(u, cookies, args.timeout, args.user_agent)
                if status == 200:
                    enqueue(u, 0, f"{host}/{suffix}")
                    text = body.decode("utf-8", "ignore")
                    for loc in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", text):
                        enqueue(html.unescape(loc), 1, u)
                    if suffix == "robots.txt":
                        for loc in re.findall(r"(?im)^\s*Sitemap:\s*(\S+)", text):
                            enqueue(loc, 0, u)
            except Exception:
                pass

    manifest = []
    count = 0
    while queue and count < args.max_pages:
        url, depth, src = queue.popleft()
        count += 1
        print(f"[{count}] depth={depth} {url}")
        entry = {"url": url, "depth": depth, "discovered_from": src,
                 "status": None, "content_type": "", "bytes": 0,
                 "sha256": "", "title": "", "local_file": "", "error": ""}
        try:
            status, ctype, body = fetch(url, cookies, args.timeout, args.user_agent)
        except urllib.error.HTTPError as e:
            entry.update(status=e.code, error=str(e))
            manifest.append(entry)
            continue
        except Exception as e:  # URLError, timeout, SSL...
            entry.update(error=f"{type(e).__name__}: {e}")
            manifest.append(entry)
            continue

        entry.update(status=status, content_type=ctype, bytes=len(body),
                     sha256=hashlib.sha256(body).hexdigest())

        ext = Path(urllib.parse.urlparse(url).path).suffix.lower()
        is_html = "html" in ctype or ext in ("", ".html", ".htm")
        text = body.decode("utf-8", "ignore") if (is_html or ext in ASSET_EXTS | {".css", ".js"}) else ""

        if text and (is_html or ext == ".css"):
            parser = LinkParser()
            if is_html:
                try:
                    parser.feed(text)
                except Exception:
                    pass
                entry["title"] = " ".join(parser.title.split())
            found = list(parser.links)
            found += re.findall(r"url\(\s*['\"]?([^)'\"]+)['\"]?\s*\)", text)
            # SPA bundles: route strings like "/dashboard", "/scalper" in JS
            found += re.findall(r'["\'](/(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_-]*)["\']', text)
            if depth < args.max_depth:
                for link in found:
                    enqueue(link, depth + 1, url, base=url)

        if not args.list_only:
            dest = local_path_for(url, out)
            dest.parent.mkdir(parents=True, exist_ok=True)
            data = body
            if args.rewrite and text and (is_html or ext == ".css"):
                data = rewrite_links(text, url, out).encode("utf-8")
            dest.write_bytes(data)
            entry["local_file"] = str(dest.relative_to(out))
        manifest.append(entry)
        if args.delay:
            time.sleep(args.delay)

    if not args.list_only:
        (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
        with open(out / "manifest.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(manifest[0].keys()) if manifest else
                               ["url", "status", "local_file", "error"])
            w.writeheader()
            w.writerows(manifest)
    print(f"\nDone. {len(manifest)} URLs processed, "
          f"{sum(1 for m in manifest if m['status'] == 200)} OK, "
          f"{sum(1 for m in manifest if m['error'])} errors.")
    print(f"Manifest: {out}/manifest.json  (open {out}/<host>/... in a browser)")
    if not cookies:
        print("TIP: re-run with --cookies cookies.txt (after Login with Kite) "
              "to capture /dashboard and the whole logged-in app.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
