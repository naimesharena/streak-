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


def real_suffix(name: str) -> str:
    """Extension ignoring a saved query suffix: index.html__x_1 -> .html."""
    base = name.split("__", 1)[0]
    return Path(base).suffix.lower() if "." in base else ""


def host_folders(out: Path) -> list[str]:
    """Top-level folders in the mirror that look like saved hosts, e.g.
    www.streak.tech / help.streak.tech / beta.streak.tech."""
    out = Path(out)
    if not out.is_dir():
        return []
    found = []
    for d in sorted(out.iterdir()):
        if not d.is_dir() or d.name.startswith((".", "__")):
            continue
        # Pages can be saved with a query suffix (index.html__defaultType_equity),
        # which rglob("*.html") does NOT match -- that made a real recording look
        # empty and the server pick the wrong folder.
        if any(real_suffix(f.name) in (".html", ".htm")
               for f in d.rglob("*") if f.is_file()):
            found.append(d.name)
    return found


def mirror_stats(root: Path) -> dict:
    """What is actually inside a mirror -- used to explain 404s instead of
    leaving the user guessing."""
    root = Path(root)
    stats = {"hosts": host_folders(root), "pages": 0, "assets": 0,
             "errors": 0, "entries": 0, "root_files": []}
    if not root.is_dir():
        return stats
    for fp in root.rglob("*"):
        if not fp.is_file():
            continue
        name = fp.name.split("__", 1)[0]
        if Path(name).suffix.lower() in (".html", ".htm"):
            stats["pages"] += 1
        elif Path(name).suffix and Path(name).suffix.lower() not in ("", ".txt"):
            stats["assets"] += 1
    mp = root / "manifest.json"
    if mp.exists():
        import json
        try:
            data = json.loads(mp.read_text(encoding="utf-8"))
            items = data.get("pages") if isinstance(data, dict) else data
            items = items or []
            stats["entries"] = len(items)
            stats["errors"] = sum(1 for e in items
                                  if (e.get("status") not in (200, None)) or e.get("error"))
        except Exception:
            pass
    stats["root_files"] = [f.name for f in sorted(root.iterdir()) if f.is_file()][:8]
    return stats


def print_diagnosis(out: Path, host: str | None, directory: Path | None) -> None:
    """Print what is in the mirror so a 404 is never a mystery."""
    st = mirror_stats(out)
    print(f"[offline] mirror folder: {Path(out).resolve()}")
    if not Path(out).is_dir():
        print(f"[offline] ERROR: that folder does not exist. Did the download run in this "
              f"folder? Use --out with the folder name you downloaded into.")
        return
    if st["hosts"]:
        print(f"[offline] host folders found: {', '.join(st['hosts'])}")
    else:
        print("[offline] no host folders (www.streak.tech/...) found in this mirror.")
    print(f"[offline] {st['pages']} HTML page(s), {st['assets']} asset file(s)"
          + (f", manifest: {st['entries']} URL(s), {st['errors']} with errors"
             if st["entries"] else ", no manifest.json"))
    if directory is not None:
        print(f"[offline] serving: {directory}")
    if st["pages"] == 0:
        print("[offline] THIS MIRROR IS EMPTY -- nothing was downloaded. Run "
              "config 2 (Download Streak Website) first, e.g.:")
        print("   python tools/download_streak.py https://www.streak.tech/ "
              "--out mirror --rewrite")
        if st["errors"]:
            print(f"[offline] the manifest shows {st['errors']} failed URL(s) from the last run.")
    elif directory is not None and not Path(directory).exists():
        print(f"[offline] WARNING: {directory} does not exist, so every page 404s. "
              f"Use --host with one of: {', '.join(st['hosts']) or '(none)'}")


def make_handler(directory: Path, fallback_index: Path | None = None,
                 search_dirs: list[Path] | None = None,
                 host_relative: bool = False):
    """host_relative=True when the served folder is inside the mirror
    (mirror/www.streak.tech); False when serving the mirror root itself
    (no --host) -- then host folders get an automatic redirect."""
    directory = Path(directory).resolve()
    fallback = fallback_index.resolve() if fallback_index else directory / "index.html"
    # Additional mirror folders searched (in order) when a file is missing
    # from the primary one, e.g. mirror-after-login -> mirror.
    extra_dirs = [d.resolve() for d in (search_dirs or []) if d and Path(d).exists()]
    extra_fallbacks = [d / "index.html" for d in extra_dirs if (d / "index.html").is_file()]
    # When serving a host folder (mirror/www.streak.tech) the mirror root is
    # its parent; when serving the mirror root itself it IS the root. Getting
    # this wrong made /dashboard 404 instead of redirecting to the host folder.
    root_dir = directory.parent if host_relative else directory
    # Other host folders (e.g. beta.streak.tech while www.streak.tech is at /)
    # so ONE offline site covers every host you downloaded.
    sibling_hosts = [d for d in (host_folders(root_dir) if root_dir.is_dir() else [])
                     if (root_dir / d).resolve() != directory]

    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=str(directory), **kw)

        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            path = urllib.parse.unquote(parsed.path)
            query = parsed.query
            rel = path.lstrip("/")
            # 0) URL starts with another host folder (/beta.streak.tech/...):
            #    serve it from there so it does not 404 or hit the SPA fallback.
            if rel and sibling_hosts:
                head = rel.split("/", 1)[0].rstrip("/")
                for sib in sibling_hosts:
                    if head == sib:
                        inner = rel[len(sib):].lstrip("/")
                        cand = (root_dir / sib / inner).resolve()
                        if cand.is_dir():
                            idx = cand / "index.html"
                            if inner and idx.is_file():
                                return self._serve_path(idx)
                            return self._serve_listing(cand)
                        if cand.is_file():
                            return self._serve_path(cand)
            if rel and not path.startswith("/__") and not host_relative:
                head = rel.split("/", 1)[0]
                if not (directory / head).exists():
                    for cand in host_folders(root_dir):
                        base = root_dir / cand
                        if (base / rel).exists() or (base / rel / "index.html").exists() \
                                or any((base / rel).parent.glob(f"{Path(rel).name}__*")):
                            self.send_response(302)
                            self.send_header("Location", f"/{cand}/{rel}" + (f"?{query}" if query else ""))
                            self.send_header("Content-Length", "0")
                            self.end_headers()
                            print(f"[offline] fixed URL: /{rel} -> /{cand}/{rel} "
                                  f"(use --host {cand} to avoid this)")
                            return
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
                return self._serve_listing(fs)
            if not fs.is_file() and sibling_hosts:
                for sib in sibling_hosts:
                    cand = (root_dir / sib / rel).resolve()
                    if cand.is_file():
                        return self._serve_path(cand)
                    if cand.is_dir() and (cand / "index.html").is_file():
                        return self._serve_path(cand / "index.html")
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
            self.send_error(404, f"Not in offline mirror: {path} -- this page was not "
                                 f"downloaded. Open / for the folder listing.")

        def _serve_listing(self, folder: Path):
            """Readable folder listing (instead of a 404) -- shows what the
            download actually contains, so you can click through it."""
            try:
                names = sorted(folder.iterdir(), key=lambda p: (p.is_file(), p.name.lower()))
            except Exception:
                return self.send_error(404, "Not in offline mirror")
            rows = []
            try:
                base = str(folder.relative_to(directory)).replace(os_sep(), "/") if folder != directory else ""
            except ValueError:
                # listing a sibling host folder (e.g. /beta.streak.tech/ while
                # / serves www.streak.tech)
                base = folder.name
            if base:
                rows.append('<li><a href="../">../</a> (parent folder)</li>')
            for f in names:
                label = f.name + ("/" if f.is_dir() else "")
                href = (base + "/" + f.name).lstrip("/") if base else f.name
                if f.is_dir():
                    href += "/"
                rows.append(f'<li><a href="/{urllib.parse.quote(href)}">{label}</a></li>')
            body = ("<!doctype html><meta charset='utf-8'><title>Offline mirror</title>"
                    "<style>body{font:15px system-ui;margin:32px;max-width:900px}"
                    "li{margin:4px 0}code{background:#f2f4f7;padding:1px 5px;border-radius:4px}</style>"
                    f"<h2>Offline mirror folder</h2><p><code>{base or '/'}</code></p>"
                    "<p>No <code>index.html</code> here. Click a file below:</p><ul>"
                    + "".join(rows) + "</ul>")
            data = body.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)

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


MIRROR_CANDIDATES = ("mirror", "mirror-after-login", "archive")


def auto_pick(out: Path) -> tuple[Path, str | None]:
    """--out was not given (or that folder is missing/empty): use whichever
    folder you actually downloaded. 'Only after-login data' users never create
    mirror/, so assuming it would mean a 404 for them."""
    out = Path(out)
    if host_folders(out):      # requested folder has pages -> use it, no guessing
        return out, None
    for name in MIRROR_CANDIDATES:
        cand = out.parent / name if out.name == name else Path(name)
        if cand.is_dir() and host_folders(cand):
            print(f"[offline] --out {out} not found/empty; using {cand} instead")
            return cand, None
    return out, None


def pick_main_host(hosts: list[str]) -> str:
    """Which host should be at '/': www.streak.tech first, then a host with
    pages, then alphabetical. The real site's page 1 is www.streak.tech."""
    for h in hosts:
        if h.lower() in ("www.streak.tech", "streak.tech"):
            return h
    streak = [h for h in hosts if "streak" in h.lower()]
    return (streak or hosts)[0]


def resolve_folder(out: Path, host: str | None) -> tuple[Path, str | None]:
    """Find the folder to serve. Accepts --host as www.streak.tech, streak.tech,
    or a missing --host (picks the only/best host folder). This is what turned
    a working mirror into '404 Not in offline mirror' before."""
    out = Path(out)
    hosts = host_folders(out)
    if host:
        for cand in (host, f"www.{host}" if not host.startswith("www.") else host):
            if (out / cand).is_dir():
                return out / cand, cand
        # case-insensitive / partial match
        for h in hosts:
            if h.lower() == host.lower() or host.lower() in h.lower():
                return out / h, h
        return out / host, host  # let print_diagnosis explain
    # no --host: always serve ONE site at / (the main one). Users should not
    # have to read a folder list just because beta.streak.tech was crawled too.
    if hosts:
        chosen = pick_main_host(hosts)
        if len(hosts) > 1:
            others = ", ".join(h for h in hosts if h != chosen)
            print(f"[offline] no --host given; serving '{chosen}' at / "
                  f"(also in the mirror: {others} -- open /{others.split(', ')[0]}/ for those)")
        else:
            print(f"[offline] no --host given; serving host folder '{chosen}' at /")
        return out / chosen, chosen
    return out, None


def build_server(out: Path, host: str | None, bind: str, port: int,
                 also: list[str] | None = None) -> ThreadingHTTPServer:
    out = Path(out)
    out, _picked = auto_pick(out)
    directory, host = resolve_folder(out, host)   # FIRST: need the real host name
    # Other mirrors are searched at the same host-relative place. When you did
    # not pass --also, borrow automatically from the companion folder:
    # mirror-after-login <- mirror (shared JS/CSS/images) and vice versa (pages).
    pairs = {"mirror": ["mirror-after-login"], "mirror-after-login": ["mirror"]}
    auto_also = []
    for name in pairs.get(out.name, []):
        cand = out.parent / name
        if cand.is_dir() and str(cand) not in [str(Path(x)) for x in (also or [])]:
            auto_also.append(cand)
            print(f"[offline] also serving missing files from {cand} (automatic)")
    search = []
    for extra in list(also or []) + auto_also:
        search.append(Path(extra) / host if host else Path(extra))
    if host:
        if not directory.exists():
            # Not fatal: print what IS in the mirror and serve the root so the
            # user sees a listing instead of a dead 404.
            print_diagnosis(out, host, directory)
            if not out.is_dir():
                raise SystemExit(1)
            return ThreadingHTTPServer((bind, port),
                                       make_handler(out, None, [], False))
        handler = make_handler(directory, directory / "index.html", search, True)
    else:
        handler = make_handler(out, None, search, False)
    return ThreadingHTTPServer((bind, port), handler)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Serve a streak mirror offline (SPA fallback included).")
    ap.add_argument("--out", default="mirror",
                    help="mirror directory. Default mirror; if that folder is missing/empty the "
                         "server uses whichever you have (mirror-after-login / archive)")
    ap.add_argument("--host", help="serve this host at / (e.g. www.streak.tech); omit to serve all hosts under /<host>/")
    ap.add_argument("--also", "--extra", dest="also", action="append", default=[], metavar="MIRROR",
                    help="second mirror to look in when a file is missing here, e.g. --out mirror-after-login --also mirror (repeatable)")
    ap.add_argument("--bind", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args(argv)
    print_diagnosis(Path(args.out), args.host, None)
    try:
        server = build_server(Path(args.out), args.host, args.bind, args.port, args.also)
    except SystemExit:
        raise
    except OSError as e:
        print(f"[offline] could not start on port {args.port}: {e}\n"
              f"   port busy? use --port 8080")
        return 1
    print(f"[offline] open http://localhost:{args.port}/  (Ctrl+C to stop)")
    for extra in args.also:
        print(f"  also serving missing files from: {extra}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
