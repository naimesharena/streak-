#!/usr/bin/env python3
"""
inspect_mirror.py -- "Why does my offline copy 404 / look empty?"

Run this in the same folder where your download lives (the PyCharm project
root). It changes NOTHING and prints what your download actually contains:

  python tools/inspect_mirror.py                 # looks at mirror/ + archive/
  python tools/inspect_mirror.py mirror          # a specific folder
  python tools/inspect_mirror.py --all           # every folder that looks like a mirror

It tells you:
  * which host folders exist (www.streak.tech / help.streak.tech / ...)
  * how many HTML pages and asset files were really saved
  * what manifest.json says (URLs, failures, errors)
  * the exact `offline_server.py` command to run for this download
  * whether links inside the pages are rewritten for offline (or still online)
  * why a page 404s: missing file vs wrong --host vs empty download

Exit code: 0 = ready to browse, 1 = something still needs downloading.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOST_HINT = ("streak",)


def is_mirror(p: Path) -> bool:
    if not p.is_dir():
        return False
    if (p / "manifest.json").exists() or (p / "manifest.csv").exists():
        return True
    return any(c.is_dir() and len(c.name.split(".")) >= 2 for c in p.iterdir())


def scan(p: Path) -> dict:
    d = {"path": p, "hosts": [], "pages": 0, "assets": 0, "pages_by_host": {},
         "manifest": None, "entries": 0, "failed": 0, "online_links": 0,
         "files_sample": []}
    for c in sorted(p.iterdir()) if p.is_dir() else []:
        if not c.is_dir() or c.name.startswith((".", "__")):
            continue
        htmls = [f for f in c.rglob("*") if f.is_file()
                 and Path(f.name.split("__", 1)[0]).suffix.lower() in (".html", ".htm")]
        if htmls:
            d["hosts"].append(c.name)
            d["pages_by_host"][c.name] = len(htmls)
    for f in p.rglob("*") if p.is_dir() else []:
        if not f.is_file():
            continue
        ext = Path(f.name.split("__", 1)[0]).suffix.lower()
        if ext in (".html", ".htm"):
            d["pages"] += 1
            if len(d["files_sample"]) < 6:
                d["files_sample"].append(str(f.relative_to(p)))
        elif ext and ext not in (".txt", ".csv"):
            d["assets"] += 1
    mp = p / "manifest.json"
    if mp.exists():
        d["manifest"] = mp
        try:
            data = json.loads(mp.read_text(encoding="utf-8"))
            items = data.get("pages") if isinstance(data, dict) else data
            items = items or []
            d["entries"] = len(items)
            d["failed"] = sum(1 for e in items
                              if e.get("status") not in (200, None) or e.get("error"))
            # count pages whose saved HTML still points at the live site
            for host in d["hosts"]:
                for f in (p / host).rglob("*.htm*"):
                    try:
                        txt = f.read_text(encoding="utf-8", errors="ignore")
                    except Exception:
                        continue
                    if '="https://www.streak.tech/' in txt or '="https://beta.streak.tech/' in txt:
                        d["online_links"] += 1
                        break
        except Exception as e:
            d["manifest_error"] = str(e)
    return d


def report(d: dict) -> bool:
    """Print the report. Returns True when the mirror is ready to browse."""
    p = d["path"]
    print("=" * 72)
    print(f"MIRROR: {p.resolve()}")
    if not p.is_dir():
        print("  ✗ this folder does not exist.")
        return False
    st = p.stat()
    print(f"  {d['pages']} HTML page(s), {d['assets']} asset file(s)"
          if d["pages"] else "  ✗ ZERO HTML pages -- nothing was downloaded here.")
    if d["hosts"]:
        print("  host folders: " + ", ".join(
            f"{h} ({n} pages)" for h, n in d["pages_by_host"].items()))
    else:
        print("  host folders: none (expected e.g. www.streak.tech/)")
    if d["entries"]:
        print(f"  manifest.json: {d['entries']} URL(s), {d['failed']} failed/error")
    elif d["manifest"]:
        print("  manifest.json: present but unreadable/empty")
    else:
        print("  manifest.json: missing")
    if d["files_sample"]:
        print("  e.g.: " + ", ".join(d["files_sample"][:4]))

    ready = d["pages"] > 0
    if not ready:
        print("\n  NEXT STEP: download first (this is not an offline-server problem):")
        print("    python tools/download_streak.py https://www.streak.tech/ "
              "--out %s --rewrite" % (p.name or "mirror"))
        if d["failed"]:
            print(f"  (the old manifest shows {d['failed']} failed URL(s) -- "
                  f"re-run the same command; it resumes and retries them)")
        return False

    host = d["hosts"][0] if len(d["hosts"]) == 1 else None
    target = p.name or "mirror"
    print("\n  RUN THIS:")
    if host:
        print(f"    python tools/offline_server.py --out {target} --host {host}")
        print(f"  then open http://localhost:8000/")
    else:
        print(f"    python tools/offline_server.py --out {target}")
        print("  then open http://localhost:8000/<host>/ for each host above")
    if "after-login" in target and host:
        print(f"  (add --also mirror to borrow shared CSS/JS from the main mirror)")

    if d["online_links"]:
        print("\n  ⚠ some pages still link to the live site (not rewritten). Fix with:")
        print(f"    python tools/download_streak.py https://www.streak.tech/ "
              f"--out {target} --rewrite")
        print("    (resume rewrites the saved files in place; nothing is re-downloaded)")
    print("\n  IS IT WORKING?")
    print(f"    python tools/check_offline.py {target}")
    print("    ✓ OK = every link resolves offline. Then browse with the command above.")
    return True


def main(argv=None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Diagnose a downloaded offline mirror.")
    ap.add_argument("paths", nargs="*", help="folders to inspect (default: mirror, mirror-after-login, archive)")
    ap.add_argument("--all", action="store_true", help="inspect every mirror-like folder in the project")
    args = ap.parse_args(argv)

    old_cwd = Path.cwd()
    if args.all:
        paths = sorted({p for p in ROOT.iterdir() if is_mirror(p)} |
                       {p for p in old_cwd.iterdir() if is_mirror(p)})
    elif args.paths:
        paths = [Path(x) for x in args.paths]
    else:
        paths = [Path(n) for n in ("mirror", "mirror-after-login", "archive")
                 if Path(n).exists() or Path(ROOT / n).exists()]
        paths = [p if p.exists() else ROOT / p for p in paths]

    if not paths:
        print("No mirror folders found here. Run the download first:")
        print("  python tools/download_streak.py https://www.streak.tech/ --out mirror --rewrite")
        return 1

    any_ready = False
    for p in paths:
        d = scan(p)
        if d["pages"] == 0 and d["path"].exists():
            print("=" * 72)
            print(f"MIRROR: {d['path'].resolve()}")
            print("  (empty -- skipped)")
            continue
        any_ready = report(d) or any_ready
    print("\n" + "=" * 72)
    print("Reminder: check_offline.py proves links; offline_server.py serves them. "
          "Both work from any folder as long as --out points at the download.")
    return 0 if any_ready else 1


if __name__ == "__main__":
    raise SystemExit(main())
