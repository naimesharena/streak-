#!/usr/bin/env python3
"""
fetch_archive_images.py -- Save the help-centre screenshots/GIFs used by the
offline archive, then rebuild the archive so the images are embedded and the
archive needs NO internet at all.

Why this exists: tools/build_archive.py reproduces the help articles in text
form and references the original images on help-be.streak.tech. Those files
disappear when the site shuts down (10 Dec 2026, 4:00 PM IST). Run this once
on YOUR machine (which can open streak.tech) before then:

    python tools/fetch_archive_images.py
    python tools/build_archive.py            # embeds the saved images

Images are saved to archive/assets/img/ and embedded into the pages as
data: URIs, so you can copy archive/ anywhere and it still shows them.
Re-running is safe: files already saved are reused (use --force to refetch).

Exit codes: 0 = all images present, 1 = some could not be downloaded
(the archive still works, it just shows a placeholder box for those).
"""
from __future__ import annotations

import argparse
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "tools" / "build_archive.py"
IMGDIR = ROOT / "archive" / "assets" / "img"
HOST_RE = re.compile(r"https://help-be\.streak\.tech/uploads/[^\"'\s)]+")


def wanted_images() -> list[str]:
    """Every help-be image URL referenced by the archive builder."""
    urls = sorted(set(HOST_RE.findall(BUILD.read_text(encoding="utf-8"))))
    return urls


def local_name(url: str) -> str:
    return url.rsplit("/", 1)[-1]


def download(url: str, dest: Path, timeout: float, user_agent: str) -> tuple[bool, str]:
    req = urllib.request.Request(url, headers={"User-Agent": user_agent,
                                               "Referer": "https://help.streak.tech/"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = r.read()
            ctype = (r.headers.get("content-type") or "").lower()
    except urllib.error.HTTPError as e:
        return False, f"HTTP {e.code}"
    except Exception as e:
        return False, f"{type(e).__name__}: {e}"
    if not data:
        return False, "empty response"
    if "html" in ctype:
        return False, "server returned an HTML page (blocked / not found)"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return True, f"{len(data):,} bytes"


def main(argv=None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Save help-centre images for the offline archive.")
    ap.add_argument("--force", action="store_true", help="refetch images that are already saved")
    ap.add_argument("--timeout", type=float, default=30)
    ap.add_argument("--user-agent", default="Mozilla/5.0 (compatible; streak-archive/1.0)")
    args = ap.parse_args(argv)

    urls = wanted_images()
    if not urls:
        print("No help-be image URLs found in tools/build_archive.py -- nothing to do.")
        return 0
    print(f"{len(urls)} image(s) referenced by the archive. Saving to {IMGDIR} ...")
    ok = missing = 0
    failed: list[tuple[str, str]] = []
    for i, url in enumerate(urls, 1):
        dest = IMGDIR / local_name(url)
        if dest.exists() and dest.stat().st_size > 0 and not args.force:
            print(f"  [{i}/{len(urls)}] have   {dest.name}")
            ok += 1
            continue
        success, msg = download(url, dest, args.timeout, args.user_agent)
        if success:
            print(f"  [{i}/{len(urls)}] saved  {dest.name}  ({msg})")
            ok += 1
        else:
            print(f"  [{i}/{len(urls)}] FAILED {dest.name}  ({msg})")
            failed.append((url, msg))
            missing += 1

    print(f"\n{ok} saved, {missing} failed.")
    if ok:
        print("Now run:  python tools/build_archive.py")
        print("The archive will embed these images, so it works with no internet.")
    if missing:
        print("\nFailed URLs (the archive will show a placeholder box for these):")
        for url, msg in failed:
            print(f"  {url}  -- {msg}")
        print("\nIf everything failed with HTTP 403/404 or an SSL error, the host may be "
              "rate-limiting you: open one image URL in your browser, save it into "
              f"archive/assets/img/ with the same file name, and re-run.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
