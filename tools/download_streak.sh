#!/usr/bin/env bash
# One-command full mirror of streak.tech (public + logged-in dashboard).
# Usage:
#   ./tools/download_streak.sh                 # public pages only
#   ./tools/download_streak.sh cookies.txt     # incl. logged-in dashboard
set -euo pipefail
cd "$(dirname "$0")/.."
if [ "${1:-}" != "" ]; then
  python3 tools/download_streak.py --out mirror --cookies "$1" --rewrite --max-depth 8 --max-pages 5000
else
  python3 tools/download_streak.py --out mirror --rewrite --max-depth 8 --max-pages 5000
fi
echo "Mirror written to: mirror/   (start: python3 -m http.server 8000 --directory mirror/www.streak.tech)"
