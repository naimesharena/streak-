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
Stdlib only.  Bind 0.0.0.0 by default so a LAN/preview can reach it.
"""
from __future__ import annotations

import argparse
import mimetypes
import urllib.parse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

# Browsers refuse to execute JS modules with the wrong MIME type.
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/javascript", ".mjs")
mimetypes.add_type("application/wasm", ".wasm")
mimetypes.add_type("text/css", ".css")


def make_handler(directory: Path, fallback_index: Path | None = None):
    directory = Path(directory).resolve()
    fallback = fallback_index.resolve() if fallback_index else directory / "index.html"

    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=str(directory), **kw)

        def do_GET(self):
            path = urllib.parse.unquote(urllib.parse.urlparse(self.path).path)
            rel = path.lstrip("/")
            fs = (directory / rel).resolve()
            # keep inside the mirror directory
            if directory not in fs.parents and fs != directory:
                self.send_error(404, "Outside mirror"); return
            if fs.is_dir():
                idx = fs / "index.html"
                if idx.exists():
                    self.path = "/" + str(idx.relative_to(directory)).replace(os_sep(), "/")
                    return super().do_GET()
                return super().do_GET()  # directory listing
            if fs.is_file():
                return super().do_GET()
            # SPA fallback: extension-less route -> app index (like online)
            if "." not in Path(rel).name and fallback.exists():
                self.path = "/" + str(fallback.relative_to(directory)).replace(os_sep(), "/")
                self.send_response(200)
                self.send_header("X-Offline-Fallback", "spa-index")
                # SimpleHTTPRequestHandler.send_head re-sends status; instead serve directly:
                return self._serve_file(fallback)
            self.send_error(404, "Not in offline mirror (download it first)")

        def _serve_file(self, fp: Path):
            ctype = mimetypes.guess_type(fp.name)[0] or "application/octet-stream"
            data = fp.read_bytes()
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)

        def log_message(self, fmt, *args):  # keep console readable
            pass

    return Handler


def os_sep():
    import os
    return os.sep


def build_server(out: Path, host: str | None, bind: str, port: int) -> ThreadingHTTPServer:
    out = Path(out)
    if host:
        directory = out / host
        if not directory.exists():
            raise SystemExit(f"Host folder not found: {directory} (download it first)")
        handler = make_handler(directory, directory / "index.html")
    else:
        handler = make_handler(out, None)
    return ThreadingHTTPServer((bind, port), handler)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Serve a streak mirror offline (SPA fallback included).")
    ap.add_argument("--out", default="mirror", help="mirror directory from download_streak.py")
    ap.add_argument("--host", help="serve this host at / (e.g. www.streak.tech); omit to serve all hosts under /<host>/")
    ap.add_argument("--bind", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args(argv)
    server = build_server(Path(args.out), args.host, args.bind, args.port)
    print(f"Offline mirror at http://{args.bind}:{args.port}/  (Ctrl+C to stop)"
          + (f" -- host {args.host} at root" if args.host else ""))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
