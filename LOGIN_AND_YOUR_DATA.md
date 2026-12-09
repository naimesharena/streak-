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
   # (equivalent: python tools/download_streak.py https://www.streak.tech/dashboard \
   #   --out mirror --cookies cookies.txt --rewrite)
   ```
4. Browse: `python3 -m http.server 8000 --directory mirror/www.streak.tech`
   → http://localhost:8000/dashboard/
5. Check `mirror/manifest.json` for everything captured.

## Option B — Manual-click recording (recommended): you click, tool records
Run PyCharm config **2b** (`tools/download_after_login.py --manual`), or:
```bash
python3 tools/download_after_login.py https://www.streak.tech/dashboard \
    --out mirror-after-login --token token.json --manual
```
Manual mode (default): a logged-in browser opens. **You** manually
click/open any links you want (dashboard, menus, your strategies,
scanners, watchlists...). The tool **continually records** every page
you open and every API/JSON response it loads (your strategy
conditions, scanner setups, holdings, orders) into
`mirror-after-login/`, with an `index.html` summary and
`manifest.json`. It does **not** auto-click and does **not** fetch any
links you did not open. Press **Enter** in the PyCharm console (or close
the browser) when finished — it saves everything and refreshes
`token.json`. The only other thing you type is your Kite password/PIN
once at login (inside Kite's own page, or manually in this browser if
the saved login expired). Optional `--auto` mode exists where the
program clicks/fetches itself; dangerous buttons (Buy/Sell/Place
Order/Logout/Delete) are never auto-clicked in that mode.

The public site + help centre (all menus/submenus, 94 FAQs) are already
archived in `archive/` — no login needed for those.
