#!/usr/bin/env bash
# Download the entire streak.tech website (menus/dropdowns/popups/sub-pages)
# and rewrite it for perfect offline use. Resuming is on by default: re-run
# any time from page 1 to grab only the pages you missed earlier.
#
# Usage:
#   ./tools/download_streak.sh https://www.streak.tech/
#   ./tools/download_streak.sh https://www.streak.tech/dashboard cookies.txt
#   ./tools/download_streak.sh https://www.streak.tech/dashboard cookies.txt --render
set -euo pipefail
cd "$(dirname "$0")/.."
START="${1:-https://www.streak.tech/}"; shift || true
COOKIES="${1:-}"; if [ -n "$COOKIES" ]; then shift; fi
ARGS=(--out mirror --rewrite --max-depth 8 --max-pages 5000)
[ -n "$COOKIES" ] && ARGS+=(--cookies "$COOKIES")
python3 tools/download_streak.py "$START" "${ARGS[@]}" "$@"
echo "Check offline links:  python3 tools/check_offline.py mirror"
echo "Serve offline:        python3 tools/offline_server.py --out mirror --host www.streak.tech"
