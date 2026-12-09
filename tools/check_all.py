#!/usr/bin/env python3
"""
check_all.py -- ONE button that tells you if your offline copy works.

Checks every folder you actually have, skipping the ones you never made:

    mirror/               (config 2, whole website)
    mirror-after-login/   (config 2b, pages you recorded while logged in)
    archive/              (the ready-made archive shipped with this project)

For each one it prints either
    ✓ OK  every link works offline
or
    ✗ N problem(s)  followed by exactly what to run to fix them.

Run it:
    python tools/check_all.py            (in PyCharm: run config "3 Check Offline Links")

Exit code 0 = at least one mirror is perfect and none is broken;
1 = something still needs downloading/fixing (details are printed).
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import check_offline  # noqa: E402

CANDIDATES = [
    ("mirror", "whole website (config 2)"),
    ("mirror-after-login", "after-login recording (config 2b)"),
    ("archive", "ready-made archive"),
]


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    any_ok = False
    any_bad = False
    checked = 0
    for name, label in CANDIDATES:
        folder = ROOT / name if not (Path.cwd() / name).exists() else Path.cwd() / name
        if not folder.is_dir():
            print(f"— {name:<20} not found (skipped) — {label}")
            continue
        checked += 1
        pages = sum(1 for f in folder.rglob("*") if f.is_file()
                    and Path(f.name.split("__", 1)[0]).suffix.lower() in (".html", ".htm"))
        if pages == 0:
            print(f"— {name:<20} empty (no pages yet) — {label}")
            continue
        # after-login recordings legitimately borrow shared files from mirror/
        fallback = (ROOT / "mirror") if name != "mirror" and (ROOT / "mirror").is_dir() else None
        problems = check_offline.check(folder, fallback_root=fallback)
        extra = f" (shared files from mirror/ are allowed)" if fallback else ""
        if problems:
            any_bad = True
            print(f"✗ {name:<20} {len(problems)} problem(s){extra}")
            for p in problems[:10]:
                print(f"    {p}")
            if len(problems) > 10:
                print(f"    … and {len(problems) - 10} more")
        else:
            any_ok = True
            print(f"✓ {name:<20} OK — {pages} page(s), every link works offline{extra}")

    print("\n" + "-" * 66)
    if checked == 0:
        print("Nothing downloaded yet. Run config 2 (or 2b for after-login only),")
        print("then run this check again.")
        return 1
    if any_bad:
        print("HOW TO FIX the ✗ folders above:")
        print("  python tools/download_streak.py https://www.streak.tech/ --out mirror --rewrite")
        print("  python tools/download_after_login.py --out mirror-after-login --manual")
        print("  (re-running is safe: it resumes and only fixes/downloads what is missing)")
        return 1
    if any_ok:
        print("Your offline copy is working. Run config 4 (it finds your folder")
        print("automatically) and open http://localhost:8000/  (Ctrl+C stops it).")
        return 0
    print("Folders exist but contain no pages yet — run config 2 or 2b.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
