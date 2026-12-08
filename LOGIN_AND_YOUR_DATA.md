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

## Option B — Automatic after-login capture (recommended, no manual clicking)
Run PyCharm config **2b** (`tools/download_after_login.py`), or:
```bash
python3 tools/download_after_login.py https://www.streak.tech/dashboard \
    --out mirror-after-login --token token.json
```
Fully automatic: the program itself clicks every menu/dropdown/tab/popup,
auto-scrolls, follows pages-inside-pages, and saves every API/JSON
response (your strategies with all entry/exit conditions, scanners,
watchlists, holdings, orders) to `mirror-after-login/`, with an
`index.html` summary and `manifest.json`. You click nothing manually;
the only thing you type is your Kite password/PIN once at login.
Dangerous buttons (Buy/Sell/Place Order/Logout/Delete) are never
auto-clicked. Manual screenshot/copy is only an optional extra if some
item is missing from the auto-capture — check `mirror-after-login/index.html`.

The public site + help centre (all menus/submenus, 94 FAQs) are already
archived in `archive/` — no login needed for those.
