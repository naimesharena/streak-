# Login & saving YOUR Streak data before shutdown

**Deadline: 10 December 2026, 4:00 PM IST.** After that, login stops and
all user data (strategies, scanners, charts, preferences, settings) is
permanently deleted. Full guide also in `archive/your-data.html`.

## How Streak login works
- No Streak password. Click **Login with Kite** on streak.tech →
  redirected to **Kite/Zerodha** → enter Kite credentials + PIN/2FA *there*
  → redirected back to `streak.tech/dashboard`, logged in.
- Never enter your Kite password/PIN anywhere except Kite's own page.
  Never share your password, PIN, or session cookies with anyone.

## Option A — Mirror the whole logged-in website (recommended)
1. Log in with Kite in Chrome/Edge/Firefox.
2. Export cookies for `streak.tech` → `cookies.txt`
   ("Get cookies.txt LOCALLY" extension, or DevTools → Network → copy
   `Cookie:` header). Keep it private; delete it after mirroring.
3. Run (on your own machine, before the deadline):
   ```bash
   python3 tools/download_streak.py --out mirror --cookies cookies.txt --rewrite --max-depth 8 --max-pages 5000
   # or: ./tools/download_streak.sh cookies.txt
   ```
4. Browse: `python3 -m http.server 8000 --directory mirror/www.streak.tech`
   → http://localhost:8000/dashboard/
5. Check `mirror/manifest.json` for everything captured.

## Option B — Manually back up your creations (do this too)
- Each saved strategy: screenshot + copy all entry/exit conditions,
  indicators/comparators/values, timeframes, instruments, position
  sizing, SL/TP/TSL, execution settings. Browser: *Save page as →
  Webpage, Complete*.
- Each scanner: universe, timeframe, all conditions, alert/live settings.
- Watchlists, holdings, orders/positions: export or screenshot.
- Spreadsheet: Name | Entry | Exit | Timeframe | Instruments | SL/TP.

The public site + help centre (all menus/submenus, 94 FAQs) are already
archived in `archive/` — no login needed for those.
