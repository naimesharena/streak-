#!/usr/bin/env python3
"""
check.py -- prove the offline copy works, and open it.

Two things only:

  python tools/check.py            verify every link resolves offline
  python tools/check.py --serve    verify, then serve the site and open a browser

Exit codes: 0 = working, 1 = something is missing (it tells you what to run).

What "verify" means: every href/src/action/srcset and CSS url() in every saved
page (including pages saved with a query like /strategy?defaultType=equity),
every JS/CSS chunk referenced inside JavaScript, and every file listed in
manifest.json must exist as a local file. Links to other websites are ignored
(they never worked offline).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import threading
import urllib.parse
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = "mirror-after-login"
ROOT = Path(__file__).resolve().parent.parent   # the project folder, not tools/

_ATTR = re.compile(r"""(?:href|src|action|poster|data-url|data-href|data-src)\s*=\s*["']([^"']*)["']""", re.I)
_SRCSET = re.compile(r"""srcset\s*=\s*(?:["']([^"']*)["']|([^\s>]+))""", re.I)
_CSSURL = re.compile(r"""url\(\s*(['"]?)(.*?)\1\s*\)""", re.I)
_JSASSET = re.compile(r"""["']((?:https?://|//|/|[\w][\w.-]*/)[^"'\s\\]+\.(?:js|mjs|css|png|jpe?g|gif|webp|avif|svg|ico|cur|woff2?|ttf|otf|json|wasm))["']""", re.I)
SKIP = ("mailto:", "tel:", "javascript:", "data:", "blob:", "about:", "#")
# links that can never work in a saved copy -- not worth reporting
DEAD_HOSTS = ("plausible.", "analytics-be.", "google-analytics.", "googletagmanager.",
              "doubleclick.", "sentry.io", "hotjar.", "clarity.ms", "segment.io",
              "config.streak.tech", "help.streak.tech", "kite.trade", "zerodha.com",
              "accounts.google", "youtube.com", "twitter.com", "facebook.")
TEMPLATES = ("__LANG__", "${", "%s", "{{")


def ignorable(ref: str) -> bool:
    low = ref.lower()
    if any(x in ref for x in TEMPLATES):
        return True
    if low in ("/", "//"):
        return True                      # the site root is not a file
    if low.endswith(".map"):
        return True
    return False
ASSET_LOOK = re.compile(
    r"""^(?:https?://|//|/|\.\.?/)                    # absolute / root / relative
      | ^[A-Za-z0-9._-]+/[^\s]*$                      # "static/chunks/x.js"
      | \.(?:js|mjs|css|png|jpe?g|gif|webp|avif|svg|ico|cur|woff2?|ttf|otf|eot
           |json|xml|txt|map|wasm|mp4|webm|pdf|html?)$""", re.I | re.X)
MIME_WORDS = {"image/png", "image/jpeg", "image/svg+xml", "text/plain", "text/html",
              "application/json", "text/css", "application/javascript"}


def utf8():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def is_spa_link(ref: str) -> bool:
    """A client-side route like /chart or /backtest/get -> index.html, not a file."""
    path = urllib.parse.urlparse(ref).path
    return bool(path) and "." not in Path(path).name


def real_ext(name: str) -> str:
    base = name.split("__", 1)[0]
    return Path(base).suffix.lower()


def looks_like_asset(ref: str) -> bool:
    """JavaScript and CSS are full of strings that are not links
    (e.src="save", t.href="restore"). Only accept things shaped like a path."""
    if not ref or re.search(r"""[\\s${}`"'{}%]""", ref) or ref.lower() in MIME_WORDS:
        return False
    return bool(ASSET_LOOK.search(ref))


def refs_in(text: str) -> list[str]:
    out = list(_ATTR.findall(text))
    for quoted, bare in _SRCSET.findall(text):
        out += [c.strip().split(" ")[0] for c in (quoted or bare or "").split(",") if c.strip()]
    out += [m.group(2) for m in _CSSURL.finditer(text)]
    return out


def resolve_ok(base_file: Path, ref: str, root: Path) -> bool:
    rel = urllib.parse.unquote(urllib.parse.urlparse(ref).path)
    cands = [(base_file.parent / rel).resolve()]
    if rel.startswith("/"):
        try:
            host_root = root / base_file.relative_to(root).parts[0]
        except Exception:
            host_root = root
        cands += [(root / rel.lstrip("/")).resolve(), (host_root / rel.lstrip("/")).resolve()]
    elif not rel.startswith(("http:", "https:", "//")) and real_ext(base_file.name) in (".js", ".mjs", ".css"):
        # JS/CSS refer to root-relative paths without a leading slash
        try:
            host_root = root / base_file.relative_to(root).parts[0]
        except Exception:
            host_root = root
        cands += [(host_root / rel).resolve(), (host_root / "_next" / rel).resolve()]
    for t in cands:
        if t.is_file() or (t / "index.html").is_file() or (t.suffix == "" and Path(str(t) + ".html").is_file()):
            return True
    return False


SKIP_DIRS = {"_live", "_api", "original-captures", "database", "sitemap",
             "backup-reports"}


def saved_files(root: Path) -> list[Path]:
    exts = {".html", ".htm", ".css", ".js", ".mjs"}
    return sorted(f for f in root.rglob("*")
                  if f.is_file() and (real_ext(f.name) in exts or "__" in f.name)
                  and not any(part in SKIP_DIRS for part in f.parts))


def in_companion(comp: Path, page_file: Path, ref: str, root: Path) -> bool:
    """Is this link present in the companion folder, at the same place?
    Relative refs resolve from the matching folder; absolute ones from the
    companion's host folder."""
    rel = urllib.parse.unquote(urllib.parse.urlparse(ref).path)
    if not rel:
        return False
    try:
        page_rel = Path(page_file).relative_to(root)
    except ValueError:
        return False
    base = comp / page_rel.parent if not rel.startswith("/") else comp / page_rel.parts[0]
    cands = [Path(os.path.normpath(base / (rel.lstrip("/") if rel.startswith("/") else rel)))]
    for c in cands:
        if c.is_file() or (c / "index.html").is_file():
            return True
        if c.suffix == "" and Path(str(c) + ".html").is_file():
            return True
    return False


def companion(root: Path) -> Path | None:
    """The other download folder, used for shared CSS/JS/images."""
    pairs = {"mirror": "mirror-after-login", "mirror-after-login": "mirror"}
    cand = root.parent / pairs.get(root.name, "")
    return cand if cand.is_dir() else None


def problems_in(root: Path, allowed=("streak.tech",)) -> list[str]:
    root = Path(root)
    if not root.is_dir():
        return [f"folder not found: {root}"]
    # _live/ and _api/ are the offline engine, not pages of your copy
    # (their links are the app's own URLs, answered by the worker)
    problems: list[str] = []
    pending: list[str] = []
    mp = root / "manifest.json"
    if mp.exists():
        try:
            data = json.loads(mp.read_text(encoding="utf-8"))
            for e in (data.get("pages") or data):
                lf = e.get("local_file")
                if lf and not (root / lf).exists():
                    problems.append(f"manifest: missing file {lf} for {e.get('url')}")
        except Exception as ex:
            problems.append(f"manifest.json unreadable: {ex}")
    comp = companion(root)
    for fp in saved_files(root):
        ext = real_ext(fp.name)
        if ext not in (".html", ".htm", ".css", ".js", ".mjs"):
            continue
        text = fp.read_text(encoding="utf-8", errors="ignore")
        refs = refs_in(text)
        if ext in (".js", ".mjs", ".css"):
            refs = [r for r in refs if looks_like_asset(r)]
        if ext in (".js", ".mjs"):
            refs += _JSASSET.findall(text)
        for ref in refs:
            ref = ref.strip()
            if not ref or ref.startswith(SKIP) or ignorable(ref):
                continue
            if ref.startswith(("http://", "https://", "//")):
                host = urllib.parse.urlparse("https:" + ref if ref.startswith("//") else ref).hostname or ""
                if any(host == s or host.endswith("." + s) for s in allowed) and \
                        not any(d in host for d in DEAD_HOSTS):
                    if not is_spa_link(ref):
                        problems.append(f"{fp.relative_to(root)}: still points online: {ref}")
                continue
            # archive screenshots may not be downloaded yet -> "pending", not broken
            if "assets/uploads/" in ref and (root / "assets").is_dir() and not resolve_ok(fp, ref, root):
                pending.append(ref)
                continue
            if not resolve_ok(fp, ref, root):
                # shared file supplied by the companion folder? then it is fine
                if comp and not ref.startswith(("http:", "https:", "//")):
                    if in_companion(comp, fp, ref, root):
                        continue
                problems.append(f"{fp.relative_to(root)}: BROKEN link: {ref}")
    return problems, pending


def counts(root: Path) -> dict:
    by_url = {}
    mp = root / "manifest.json"
    if mp.exists():
        try:
            data = json.loads(mp.read_text(encoding="utf-8"))
            items = data.get("pages") if isinstance(data, dict) else data
            by_url = {e["url"]: e for e in (items or []) if e.get("url")}
        except Exception:
            pass
    pages = sum(1 for f in root.rglob("*") if f.is_file() and real_ext(f.name) in (".html", ".htm"))
    return {"files": len(by_url) or sum(1 for f in root.rglob("*") if f.is_file()),
            "pages": pages}


# ------------------------------------------------------------------- serving
def serve(root: Path, port: int, open_browser: bool, also: list | None = None):
    root = Path(root).resolve()
    # A recording only holds the pages YOU opened; its CSS/JS/images usually
    # live in the other folder. Serve both as one site (no --also needed).
    pairs = {"mirror": ["mirror-after-login"], "mirror-after-login": ["mirror"]}
    extras = [Path(x) for x in (also or [])]
    for name in pairs.get(root.name, []):
        cand = root.parent / name
        if cand.is_dir() and cand not in extras:
            extras.append(cand)
            print(f"[serve] also using files from {cand}")
    hosts = [d.name for d in root.iterdir() if d.is_dir() and any(
        real_ext(f.name) in (".html", ".htm") for f in d.rglob("*") if f.is_file())] if root.is_dir() else []
    main_host = next((h for h in hosts if h.lower() in ("www.streak.tech", "streak.tech")),
                     hosts[0] if hosts else None)
    # `/` must show a real start page: the copy's own index.html if it has one,
    # otherwise the main site's home page. Sub-folders like /www.streak.tech/...
    # must still open, so never move `directory` away from the folder root.
    root_index = (root / "index.html").is_file()
    directory = root
    sib = {h: (root / h).resolve() for h in hosts if h != main_host}
    extra_dirs = [(e / main_host) for e in extras if (e / main_host).is_dir()] if main_host else list(extras)

    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=str(directory), **kw)

        # ---- a browser that reloads or closes the tab mid-download is NORMAL.
        # Windows raises ConnectionAbortedError (WinError 10053) then, and the
        # stdlib server printed a scary traceback for it. Never again.
        def write(self, data):
            try:
                return self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                self.close_connection = True
                return 0
            except OSError:                     # socket already closed
                self.close_connection = True
                return 0

        def copyfile(self, source, outputfile):
            try:
                return super().copyfile(source, outputfile)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                self.close_connection = True

        def ctype_for(self, name: str) -> str:
            import mimetypes
            ct = mimetypes.guess_type(name)[0]
            if not ct and "__" in name:
                ct = mimetypes.guess_type(name.split("__", 1)[0])[0] or "text/html"
            return ct or "application/octet-stream"

        def redirect(self, target: str):
            self.send_response(302)
            self.send_header("Location", target)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def send_file(self, fp: Path):
            data = fp.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", self.ctype_for(fp.name))
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            if self.command != "HEAD":
                self.write(data)

        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            rel = urllib.parse.unquote(parsed.path).lstrip("/")
            q = parsed.query
            if rel == "" and not root_index and main_host:
                # A real redirect (not a copy of the HTML) so that "/_next/..." on
                # that page still resolves against the site folder.
                return self.redirect("/" + main_host + "/")
            # another host's path (/beta.streak.tech/...)
            head = rel.split("/", 1)[0]
            if head in sib:
                inner = rel[len(head):].lstrip("/")
                for cand in ((sib[head] / inner), (sib[head] / inner / "index.html")):
                    if cand.is_file():
                        return self.send_file(cand)
            fs = (directory / rel).resolve()
            if fs.is_dir():
                if (fs / "index.html").is_file():
                    return self.send_file(fs / "index.html")
                return self.listing(fs)
            if fs.is_file():
                if "__" in fs.name:
                    return self.send_file(fs)
                return super().do_GET()
            if main_host:              # "/_next/..." -> "<site>/_next/..."
                site = directory / main_host
                for cand in ((site / rel), (site / rel / "index.html")):
                    if cand.is_file():
                        return self.send_file(cand)
            # saved pages use root-absolute links ("/app.css"): look in EVERY site
            # folder, so a page opened from any depth still loads its css/images
            for hd in hosts:           # wrong root used to give 404s for these
                base = directory / hd
                for cand in ((base / rel), (base / rel / "index.html")):
                    if cand.is_file():
                        return self.send_file(cand)
            for ed in extra_dirs:      # shared CSS/JS/images from the other folder
                for cand in ((ed / rel), (ed / rel / "index.html")):
                    if cand.is_file():
                        return self.send_file(cand)
            if q:  # /strategy?defaultType=equity -> index.html__defaultType_equity
                qs = re.sub(r"[^A-Za-z0-9._-]+", "_", q)[:80]
                cands = [fs.parent / f"{fs.name}__{qs}", fs / f"index.html__{qs}",
                         fs.parent / f"index.html__{qs}"]
                for ed in extra_dirs:
                    cands += [ed / rel / f"index.html__{qs}", ed / f"{rel}__{qs}",
                              (ed / rel).parent / f"index.html__{qs}"]
                for cand in cands:
                    if cand.is_file():
                        return self.send_file(cand)
            if "." not in Path(rel).name and (directory / "index.html").is_file():
                return self.send_file(directory / "index.html")   # SPA route
            self.send_error(404, "not in your offline copy -- open / to see what is there")

        def listing(self, folder: Path):
            # a friendly "open your site" page instead of a bare file list
            sites = [(h, directory / h) for h in hosts]
            links = []
            for name, base in sites:
                n = sum(1 for _ in base.rglob("*.htm*"))
                links.append(f"<li><a href='/{name}/'><b>{name}</b></a> — {n} page(s)</li>")
            if not links:
                links = [f"<li><a href='{f.name}/'>{f.name}</a></li>"
                         for f in sorted(folder.iterdir()) if f.is_dir()]
            html = ("<!doctype html><meta charset='utf-8'><title>Your offline copy</title>"
                    "<style>body{font:16px system-ui;margin:40px;max-width:760px}"
                    "li{margin:10px 0}a{color:#0b5ed7;text-decoration:none}"
                    ".hint{color:#666;font-size:14px}</style>"
                    "<h1>Your offline site</h1><ul>" + "".join(links) + "</ul>"
                    "<p class='hint'>Everything here is on your disk. The browser address is "
                    "just <code>localhost</code> — no internet is used.</p>")
            data = html.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.write(data)

        def handle_one_request(self):
            try:
                return super().handle_one_request()
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                self.close_connection = True

        def log_message(self, *a):
            pass

    class Server(ThreadingHTTPServer):
        # never let one dropped browser connection print a traceback
        def handle_error(self, request, client_address):
            exc = sys.exc_info()[1]
            if isinstance(exc, (BrokenPipeError, ConnectionResetError,
                                ConnectionAbortedError, OSError)):
                return
            super().handle_error(request, client_address)

    try:
        srv = Server(("0.0.0.0", port), Handler)
    except OSError as ex:
        busy = getattr(ex, "errno", None) in (98, 10048) or "in use" in str(ex).lower()
        if busy:
            print(f"\n[serve] port {port} is already being used -- probably the copy of")
            print("[serve] this script you started earlier. Close that one (Ctrl+C in its")
            print("[serve] PyCharm tab), or use another port:")
            print(f"[serve]     python tools\\check.py --port {port + 1}")
            return
        raise
    url = f"http://localhost:{port}/"
    print(f"\n[serve] your offline site: {url}")
    n_pages = sum(1 for _ in directory.rglob("*.htm*"))
    print(f"[serve] serving folder: {directory}  ({n_pages} page(s))")
    if (directory / "Open offline copy.bat").is_file():
        print("[serve] (for the full working copy, double-click "
              f"{directory / 'Open offline copy.bat'} instead)")
    if n_pages == 0:
        print("[serve] NOTE: this folder has no pages yet -- run fetch.py first.")
    print("[serve] press Ctrl+C in PyCharm to stop")
    if open_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n[serve] stopped")


def main(argv=None) -> int:
    """Default: just open your offline copy. No report, no waiting.
    Add --check if you ever want the link report."""
    utf8()
    ap = argparse.ArgumentParser(
        description="Open your offline copy. (python tools/check.py --check for the report)")
    ap.add_argument("folder", nargs="?", default=None,
                    help=f"folder to open (default: {DEFAULT_OUT}, or whichever exists)")
    ap.add_argument("--check", action="store_true",
                    help="only report missing links, do not open the browser")
    ap.add_argument("--serve", action="store_true", help=argparse.SUPPRESS)  # old habit, still works
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--no-browser", action="store_true", help="do not open a browser")
    ap.add_argument("--also", action="append", default=[], metavar="FOLDER",
                    help="also use files from this folder")
    args = ap.parse_args(argv)

    folder = Path(args.folder) if args.folder else None
    if folder is None:
        # look in the PROJECT folder (where fetch.py saves), never next to this
        # file -- otherwise it served tools/mirror-after-login, a folder that
        # does not exist, and every click raised a ConnectionAbortedError
        for name in (DEFAULT_OUT, "mirror", "archive"):
            here = ROOT / name
            beside = Path(name)
            for cand in (here, beside):
                if cand.is_dir() and any(cand.rglob("*.htm*")):
                    folder = cand
                    break
            if folder:
                break
        folder = folder or (ROOT / DEFAULT_OUT)
    if not folder.is_dir():
        print(f"✗ folder not found: {folder}")
        print("  Download first:   python tools/fetch.py")
        return 1

    # ---- only the report, if asked
    if args.check:
        c = counts(folder)
        print(f"Checking {folder}  ({c['pages']} page(s), {c['files']} recorded file(s)) ...")
        problems, pending = problems_in(folder)
        if pending:
            print(f"• {len(pending)} help screenshot(s) not downloaded yet "
                  f"-- optional:  python tools/fetch.py --archive")
        if not problems:
            print(f"✓ OK — every link in {folder} works offline. ({c['pages']} pages)")
            return 0
        missing = [p for p in problems if "BROKEN" in p or "missing file" in p]
        online = [p for p in problems if "points online" in p]
        def cause(line):
            return line.split("BROKEN link: ")[-1].split("points online: ")[-1]
        groups: dict[str, list[str]] = {}
        for line in problems:
            groups.setdefault(cause(line), []).append(line)
        print(f"\n✗ {len(problems)} problem(s), {len(groups)} cause(s):")
        for ref, lines in sorted(groups.items(), key=lambda kv: -len(kv[1])):
            def page_of(line):
                parts = [x for x in line.split(":")[0].replace("\\", "/").split("/") if x]
                return parts[-2] if len(parts) > 1 else (parts[-1] if parts else "?")
            where = ", ".join(sorted({page_of(ln) for ln in lines})[:4])
            print(f"  {len(lines):3d}×  {ref}")
            print(f"        in: {where}")
        print(f"\nSummary: {len(missing)} missing file(s), {len(online)} link(s) still on the live site.")
        trivial = [p for p in missing if any(p.endswith(x) for x in
                                             ("favicon.ico", ".cur", ".ico", ".map", ".woff2"))]
        if missing and len(trivial) == len(missing):
            print("Only icons/fonts are missing -- harmless, the pages work.")
        elif missing:
            print("Fix: run fetch.py and open those pages yourself.")
        if online:
            print("Fix: python tools/fetch.py --repair")
        return 1

    # ---- default: open it
    serve(folder, args.port, not args.no_browser, args.also)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
