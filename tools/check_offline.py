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
import re
import sys
import urllib.parse
from pathlib import Path

ATTR_RE = re.compile(r"""(?:href|src|action|poster|data-url|data-href|data-src)\s*=\s*["']([^"']*)["']""", re.I)
SRCSET_RE = re.compile(r"""srcset\s*=\s*["']([^"']*)["']""", re.I)
CSS_RE = re.compile(r"""url\(\s*(['"]?)(.*?)\1\s*\)""", re.I)
# JS files reference lazy chunks like "/_next/static/chunks/123-abc.js"
JS_ASSET_RE = re.compile(r"""["']((?:https?://|//|/|\w[\w.-]*/)[^"'\s\\]+\.(?:js|mjs|css|png|jpe?g|gif|webp|svg|woff2?|json))["']""", re.I)
SKIP = ("mailto:", "tel:", "javascript:", "data:", "blob:", "#")


def refs_in(text: str):
    out = list(ATTR_RE.findall(text))
    for m in SRCSET_RE.findall(text):
        out += [c.strip().split(" ")[0] for c in m.split(",") if c.strip()]
    out += [m.group(2) for m in CSS_RE.finditer(text)]
    return out


def resolve_ok(base_file: Path, ref: str, root: Path | None = None) -> bool:
    rel = urllib.parse.unquote(urllib.parse.urlparse(ref).path)
    candidates = [(base_file.parent / rel).resolve()]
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


def check(root: Path, allowed_suffixes=("streak.tech",)) -> list[str]:
    root = Path(root)
    problems: list[str] = []
    if not root.exists():
        return [f"mirror directory not found: {root}"]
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
    for fp in sorted(list(root.rglob("*.html")) + list(root.rglob("*.htm")) + list(root.rglob("*.css")) + list(root.rglob("*.js")) + list(root.rglob("*.mjs"))):
        text = fp.read_text(encoding="utf-8", errors="ignore")
        refs = refs_in(text)
        if fp.suffix in (".js", ".mjs"):  # lazy JS chunks referenced only inside JS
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
            if not resolve_ok(fp, ref, root):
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
    args = ap.parse_args(argv)
    root = Path(args.mirror) / args.host if args.host else Path(args.mirror)
    problems = check(root)
    if problems:
        print(f"✗ {len(problems)} problem(s):")
        for p in problems[:100]:
            print("  " + p)
        if len(problems) > 100:
            print(f"  … and {len(problems)-100} more")
        print("\nFix: re-run the downloader (resume rewrites saved files):")
        print("  python3 tools/download_streak.py <page1-url> --out mirror --rewrite")
        return 1
    print(f"✓ OK — every internal link in {root} resolves offline.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
