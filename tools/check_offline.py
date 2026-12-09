#!/usr/bin/env python3
"""
check_offline.py -- Prove every link in a downloaded mirror works OFFLINE.

Walks all saved .html/.css files, extracts href/src/action/srcset/CSS url()
references, and verifies each internal one resolves to a real file in the
mirror (extension-less routes resolve to <route>/index.html).  Absolute
http(s) links to allowed hosts are reported as "not rewritten -- re-run the
downloader with --rewrite (resume will rewrite saved files in place)".
Also verifies every manifest.json local_file exists.

Usage:  python3 tools/check_offline.py mirror [--host www.streak.tech]
Exit:   0 = all links perfect offline, 1 = broken/missing found.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.parse
from pathlib import Path

ATTR_RE = re.compile(r"""(?:href|src|action|poster|data-url|data-href|data-src)\s*=\s*["']([^"']*)["']""", re.I)
SRCSET_RE = re.compile(r"""srcset\s*=\s*(?:["']([^"']*)["']|([^\s>]+))""", re.I)
CSS_RE = re.compile(r"""url\(\s*(['"]?)(.*?)\1\s*\)""", re.I)
# JS files reference lazy chunks like "/_next/static/chunks/123-abc.js"
JS_ASSET_RE = re.compile(r"""["']((?:https?://|//|/|\w[\w.-]*/)[^"'\s\\]+\.(?:js|mjs|css|png|jpe?g|gif|webp|svg|woff2?|json))["']""", re.I)
SKIP = ("mailto:", "tel:", "javascript:", "data:", "blob:", "#")
# A real asset reference from inside JS/CSS: has a directory or a known
# extension. This kills false positives from minified code, where
# e.src="save" or t.href="restore" are variable assignments, not links.
ASSET_RE = re.compile(
    r"""^(?:https?://|//|/|\.\.?/)                   # absolute, root or relative path
      | ^[A-Za-z0-9._-]+/[^\s]*$                     # "static/chunks/x.js"
      | \.(?:js|mjs|css|png|jpe?g|gif|webp|avif|svg|ico|cur|woff2?|ttf|otf|eot
           |json|xml|txt|map|wasm|mp4|webm|pdf|html?)$""", re.I | re.X)
PLACEHOLDER_RE = re.compile(r"""[\s${}`"'{}%]""")   # template code, not a path


def looks_like_asset(ref: str) -> bool:
    if not ref or PLACEHOLDER_RE.search(ref):
        return False
    if ref.lower() in ("image/png", "image/jpeg", "image/svg+xml", "text/plain",
                       "text/html", "application/json", "text/css",
                       "application/javascript"):   # MIME strings, not files
        return False
    return bool(ASSET_RE.search(ref))


def real_ext(name: str) -> str:
    """Extension of a saved file, ignoring a query suffix:
    index.html__defaultType_equity -> .html; app.css__x_1 -> .css."""
    return Path(name.split("__", 1)[0]).suffix.lower() if "__" in name else Path(name).suffix.lower()


def saved_files(root: Path) -> list[Path]:
    """Every page/code file, INCLUDING query-suffixed saves (rglob('*.html')
    silently skipped index.html__defaultType_equity -- those pages were never
    link-checked at all)."""
    exts = {".html", ".htm", ".css", ".js", ".mjs"}
    return sorted(fp for fp in root.rglob("*")
                  if fp.is_file() and (real_ext(fp.name) in exts or "__" in fp.name))


def refs_in(text: str):
    out = list(ATTR_RE.findall(text))
    for quoted, unquoted in SRCSET_RE.findall(text):
        value = quoted or unquoted or ""
        out += [c.strip().split(" ")[0] for c in value.split(",") if c.strip()]
    out += [m.group(2) for m in CSS_RE.finditer(text)]
    return out


def resolve_ok(base_file: Path, ref: str, root: Path | None = None) -> bool:
    rel = urllib.parse.unquote(urllib.parse.urlparse(ref).path)
    candidates = [(base_file.parent / rel).resolve()]
    if root is not None and not rel.startswith("/") and (
            real_ext(base_file.name) in (".js", ".mjs", ".css")):
        # JS/CSS reference paths relative to the site root ("static/chunks/x.js"
        # means /_next/static/chunks/x.js). Look there too, otherwise these are
        # reported broken even though the file was downloaded.
        try:
            host_root = root / base_file.relative_to(root).parts[0]
        except Exception:
            host_root = root
        candidates.append((host_root / rel).resolve())
        candidates.append((host_root / "_next" / rel).resolve())
    if rel.startswith("/") and root is not None:
        # Absolute paths (common in JS chunks) resolve from the host root:
        # try the mirror root and the first-level host folder.
        candidates.append((root / rel.lstrip("/")).resolve())
        try:
            host_root = root / base_file.relative_to(root).parts[0]
            candidates.append((host_root / rel.lstrip("/")).resolve())
        except Exception:
            pass
    for target in candidates:
        if target.is_file() or (target / "index.html").is_file():
            return True
        if target.suffix == "" and Path(str(target) + ".html").is_file():
            return True
    return False


def file_in_fallback(page_file: Path, ref: str, root: Path, fb: Path) -> bool:
    """Is `ref` (from page_file) present in the OTHER mirror at the matching
    place? Relative refs resolve from the same folder inside fb; absolute
    refs resolve from fb's host folder (e.g. fb/www.streak.tech/...)."""
    ref_path = urllib.parse.unquote(urllib.parse.urlparse(ref).path)
    if not ref_path:
        return False
    try:
        page_rel = Path(page_file).relative_to(root)
    except ValueError:
        page_rel = Path(page_file).name and Path()
    base = fb / page_rel.parent if not ref_path.startswith("/") else fb / (page_rel.parts[0] if len(page_rel.parts) > 1 else "")
    candidates = [Path(os.path.normpath(base / ref_path.lstrip("/") if ref_path.startswith("/") else base / ref_path))]
    for c in candidates:
        if c.is_file() or (c / "index.html").is_file():
            return True
        if c.suffix == "" and Path(str(c) + ".html").is_file():
            return True
    return False


def check(root: Path, allowed_suffixes=("streak.tech",),
          fallback_root: Path | None = None) -> list[str]:
    """fallback_root is searched when a page references a streak.tech file
    that this mirror does not contain (typical for the after-login mirror,
    which only holds the pages you opened: shared CSS/JS come from `mirror`).
    Nothing is reported missing if the other mirror has it, because offline
    you serve both folders together."""
    root = Path(root)
    problems: list[str] = []
    if not root.exists():
        return [f"mirror directory not found: {root}"]
    fb = Path(fallback_root) if fallback_root else None
    if fb and not fb.exists():
        fb = None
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
    for fp in saved_files(root):
        ext = real_ext(fp.name)
        if ext not in (".html", ".htm", ".css", ".js", ".mjs"):
            continue  # other query-suffixed files (json/png) hold no links
        text = fp.read_text(encoding="utf-8", errors="ignore")
        refs = refs_in(text)
        if ext in (".js", ".mjs", ".css"):
            # e.src="save" / t.href="restore" are code, not links
            refs = [r for r in refs if looks_like_asset(r)]
        if ext in (".js", ".mjs"):  # lazy JS chunks referenced only inside JS
            refs += JS_ASSET_RE.findall(text)
        for ref in refs:
            ref = ref.strip()
            if not ref or ref.startswith(SKIP):
                continue
            if ref.startswith(("http://", "https://", "//")):
                host = urllib.parse.urlparse("https:" + ref if ref.startswith("//") else ref).hostname or ""
                if any(host == s or host.endswith("." + s) for s in allowed_suffixes):
                    problems.append(f"{fp.relative_to(root)}: ONLINE link not rewritten: {ref}")
                continue  # genuinely external (apps.apple.com etc.) -- fine offline, just won't load
            if resolve_ok(fp, ref, root):
                continue
            if fb is not None and file_in_fallback(fp, ref, root, fb):
                continue
            problems.append(f"{fp.relative_to(root)}: BROKEN link: {ref}")
    return problems


def main(argv=None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Verify all links in an offline mirror.")
    ap.add_argument("mirror", nargs="?", default="mirror")
    ap.add_argument("--host", help="only check this host subfolder, e.g. www.streak.tech")
    ap.add_argument("--fallback", default=None,
                    help="second mirror to look in for files this one lacks (default: 'mirror' when checking another folder, e.g. mirror-after-login uses the shared JS/CSS of mirror)")
    ap.add_argument("--no-fallback", action="store_true", help="do not look in any other mirror")
    args = ap.parse_args(argv)
    root = Path(args.mirror) / args.host if args.host else Path(args.mirror)
    fallback = None
    if not args.no_fallback:
        if args.fallback:
            fallback = Path(args.fallback)
        elif Path(root).name != "mirror" and (Path(root).parent / "mirror").exists():
            fallback = Path(root).parent / "mirror"
        # mirror/ is usually the "base" folder: it borrows nothing, so the
        # shipped archive and the main mirror are checked strictly on their own.
    problems = check(root, fallback_root=fallback)
    if fallback:
        print(f"[check] also accepting files present in {fallback} (serve both folders offline)")
    if problems:
        print(f"✗ {len(problems)} problem(s):")
        for p in problems[:100]:
            print("  " + p)
        if len(problems) > 100:
            print(f"  … and {len(problems)-100} more")
        missing_assets = [p for p in problems if "BROKEN link" in p]
        online = [p for p in problems if "ONLINE link" in p]
        print(f"\n  Summary: {len(missing_assets)} missing file(s), "
              f"{len(online)} link(s) still pointing at the live site.")
        if missing_assets:
            print("  Only the 'BROKEN link' lines matter: those files were never downloaded.")
            print("  Re-run the same download command; resume fetches just the missing ones.")
        print("\nFix: re-run the downloader (resume rewrites saved files):")
        print("  python tools/download_streak.py <page1-url> --out mirror --rewrite")
        print("For the after-login folder resume the manual recording:")
        print("  python tools/download_after_login.py --out mirror-after-login --manual")
        return 1
    note = f" (with {fallback} as fallback)" if fallback else ""
    print(f"✓ OK — every internal link in {root} resolves offline{note}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
