#!/usr/bin/env python3
"""
offline_server.py -- Serve a downloaded streak.tech mirror OFFLINE, exactly
like the online site: page 1 at /, menus/dropdowns/popups work (they are
plain links), and client-side routes that don't exist as files (SPA paths
like /dashboard/strategies) fall back to that host's index.html -- the same
fallback the real SPA server does.

Usage:
  python3 tools/offline_server.py --out mirror --host www.streak.tech
  # then open http://localhost:8000/          (page 1 of that host)
  #      or http://localhost:8000/dashboard/  (sub-pages, SPA routes)

Without --host, every host folder is served under /<host>/... and / lists them.

--also MIRROR2 (or --extra DIR): your after-login recording (mirror-after-login)
only holds the pages YOU opened. With --also mirror a missing file is looked up
in the main mirror, so those pages get their real CSS/JS/images and links to
pages from config 2 work too -- one offline site, no internet.

Stdlib only.  Bind 0.0.0.0 by default so a LAN/preview can reach it.
"""
from __future__ import annotations

import argparse
import mimetypes
import re
import urllib.parse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

# Browsers refuse to execute JS modules with the wrong MIME type.
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/javascript", ".mjs")
mimetypes.add_type("application/wasm", ".wasm")
mimetypes.add_type("text/css", ".css")


def make_handler(directory: Path, fallback_index: Path | None = None,
                 search_dirs: list[Path] | None = None):
    directory = Path(directory).resolve()
    fallback = fallback_index.resolve() if fallback_index else directory / "index.html"
    # Additional mirror folders searched (in order) when a file is missing
    # from the primary one, e.g. mirror-after-login -> mirror.
    extra_dirs = [d.resolve() for d in (search_dirs or []) if d and Path(d).exists()]
    extra_fallbacks = [d / "index.html" for d in extra_dirs if (d / "index.html").is_file()]

    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=str(directory), **kw)

        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            path = urllib.parse.unquote(parsed.path)
            query = parsed.query
            rel = path.lstrip("/")
            fs = (directory / rel).resolve()
            # Query-string variants are saved as "<name>__<query>", e.g.
            # /strategy?defaultType=equity -> strategy/index.html__defaultType_equity
            if query and not fs.is_file():
                q = re.sub(r"[^A-Za-z0-9._-]+", "_", query)[:80]
                variants = []
                if fs.is_dir():
                    variants.append(fs / f"index.html__{q}")
                variants.append(fs.parent / f"{fs.name}__{q}")
                if fs.suffix in ("", ".html"):
                    variants.append(fs.parent / f"{fs.name}.html__{q}")
                for v in variants:
                    if v.is_file():
                        return self._serve_path(v)
                # directory-style URL with query: /strategy?x=1 may exist as
                # strategy/index.html__x_1 only
                if fs.is_dir():
                    for v in (fs / f"index.html__{q}",):
                        if v.is_file():
                            return self._serve_path(v)
            # keep inside the mirror directory
            if directory not in fs.parents and fs != directory:
                self.send_error(404, "Outside mirror"); return
            if fs.is_dir():
                idx = fs / "index.html"
                if idx.exists():
                    return self._serve_path(idx)
                return super().do_GET()  # directory listing
            if not fs.is_file() and extra_dirs:
                # page you recorded lives in the other mirror, or shared asset
                for d in extra_dirs:
                    cand = (d / rel).resolve()
                    if cand.is_file():
                        return self._serve_path(cand)
                    if cand.is_dir() and (cand / "index.html").is_file():
                        return self._serve_path(cand / "index.html")
                    if query:  # borrowed page saved with a query suffix
                        q2 = re.sub(r"[^A-Za-z0-9._-]+", "_", query)[:80]
                        qcands = [cand / f"index.html__{q2}", cand.parent / f"{cand.name}__{q2}"]
                        for qc in qcands:
                            if qc.is_file():
                                return self._serve_path(qc)
                        parent = cand.parent
                        if parent.is_dir():
                            for qc in sorted(parent.glob(f"index.html__{q2}*")):
                                return self._serve_path(qc)
                        deep = cand / "index.html"
                        if deep.is_file():
                            return self._serve_path(deep)
            if fs.is_file():
                if "__" in fs.name:          # query-suffixed file: correct MIME
                    return self._serve_path(fs)
                return super().do_GET()
            # SPA fallback: extension-less route -> app index (like online)
            if "." not in Path(rel).name:
                target = fallback if fallback.exists() else (extra_fallbacks[0] if extra_fallbacks else None)
                if target is not None:
                    self.send_response(200)
                    self.send_header("X-Offline-Fallback", "spa-index")
                    return self._serve_file(target)
            # never send_error after headers went out: one clean 404 with body
            self.send_error(404, "Not in offline mirror (download it first)")

        def _serve_path(self, fp: Path):
            """Serve a file directly (no 301 to add-trailing-slash redirects)."""
            self.send_response(200)
            self._serve_file(fp)

        def _serve_file(self, fp: Path):
            ctype = guess_type(fp.name)
            data = fp.read_bytes()
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)

        def log_message(self, fmt, *args):  # keep console readable
            pass

    return Handler


def guess_type(name: str) -> str:
    """Content-Type for a saved file. Files with a query suffix keep their
    real extension before it: index.html__defaultType_equity -> text/html.
    SimpleHTTPRequestHandler's guess_type sees no extension and would send
    application/octet-stream, making the browser download the page."""
    ctype = mimetypes.guess_type(name)[0]
    if not ctype and "__" in name:
        real = name.split("__", 1)[0]          # index.html
        ctype = mimetypes.guess_type(real)[0]
        if not ctype and "." not in Path(real).name:
            ctype = "text/html"                 # extension-less route saved as __suffix
    if not ctype and Path(name.split("__", 1)[0]).suffix in (".js", ".mjs"):
        ctype = "text/javascript"
    if not ctype:
        ctype = "application/octet-stream"
    if ctype.startswith("text/css") or ctype == "text/javascript":
        pass
    return ctype


def os_sep():
    import os
    return os.sep


def build_server(out: Path, host: str | None, bind: str, port: int,
                 also: list[str] | None = None) -> ThreadingHTTPServer:
    out = Path(out)
    # extra mirrors are searched at the same host-relative place
    search = []
    for extra in (also or []):
        search.append(Path(extra) / host if host else Path(extra))
    if host:
        directory = out / host
        if not directory.exists():
            raise SystemExit(f"Host folder not found: {directory} (download it first)")
        handler = make_handler(directory, directory / "index.html", search)
    else:
        handler = make_handler(out, None, search)
    return ThreadingHTTPServer((bind, port), handler)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Serve a streak mirror offline (SPA fallback included).")
    ap.add_argument("--out", default="mirror", help="mirror directory from download_streak.py")
    ap.add_argument("--host", help="serve this host at / (e.g. www.streak.tech); omit to serve all hosts under /<host>/")
    ap.add_argument("--also", "--extra", dest="also", action="append", default=[], metavar="MIRROR",
                    help="second mirror to look in when a file is missing here, e.g. --out mirror-after-login --also mirror (repeatable)")
    ap.add_argument("--bind", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args(argv)
    server = build_server(Path(args.out), args.host, args.bind, args.port, args.also)
    print(f"Offline mirror at http://localhost:{args.port}/  (Ctrl+C to stop)"
          + (f" -- host {args.host} at root" if args.host else ""))
    for extra in args.also:
        print(f"  also serving missing files from: {extra}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
