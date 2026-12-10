# streak.tech — 2 files, nothing else

**Deadline: 10 December 2026, 4:00 PM.** After that the site, the login and your
data are gone.

| File | What it does |
|---|---|
| `tools/fetch.py` | **Gets your data.** Checks your login → if it is missing/expired it opens a browser so you log in → **then the browser is yours: you open the pages you want, and every page + its JavaScript/CSS/data is recorded.** Press ENTER here when you are done. `--auto` lets the script click instead. |
| `tools/check.py` | **Shows it.** Opens your offline site in the browser. That's all it does. `--check` gives the optional link report. |
| `archive/` | Ready-made copy of the public site (49 pages). Open `archive/index.html`. Needs nothing else. |

Everything else is deleted.

---

## Use it — PyCharm

Two run configurations exist; use them in this order.

### 1. `1 Fetch data (login + download)`

Press ▶ Run. **A browser window opens — you drive it.** Log in if asked, then open
every page you want. Come back to PyCharm and press **ENTER** when finished.
Nothing is clicked for you.

It prints your login state first:

```
[login] token.json NOT found (looked in ...\token.json)
LOGIN: a browser window opens. Click 'Login with Kite' and sign in YOURSELF
[login] ✓ Saved ...\token.json
[auto] page: https://www.streak.tech/dashboard
    [data] https://www.streak.tech/api/strategies
Done. This run added 118 file(s). Total: 402 files (14 pages, 96 data/API, 74 JS/CSS).
```

If your login is still good it **skips** the login step and just fetches.

### 2. `2 View offline site`

Press ▶ Run. It opens the site:

```
Checking mirror-after-login  (14 page(s), 402 recorded file(s)) ...
✓ OK — every link in mirror-after-login works offline. (14 pages)

[serve] your offline site: http://localhost:8000/
```

Your browser opens. Click around. **Ctrl+C** (or the red ■) stops the server.

That is the whole workflow. Two clicks.

---

## Terminal, if you prefer typing

```bat
python tools\fetch.py                :: login + you click the pages (default)
python tools\check.py --serve        :: check, then open the site
```

Useful extras:

| Command | When |
|---|---|
| `python tools\fetch.py --manual` | You want to click the pages yourself instead of automatic |
| `python tools\fetch.py --auto` | Let the script visit all the known pages itself instead of you clicking |
| `python tools\fetch.py --only-start` | With `--auto`: only the dashboard + what it loads |
| `python tools\fetch.py --page /orders --page /positions` | Specific pages only |
| `python tools\fetch.py --check-login` | Just tell me if the login still works |
| `python tools\fetch.py --report` | Just tell me what is already downloaded |
| `python tools\fetch.py --static` | No browser (uses cookies + token only) |
| `python tools\fetch.py --repair` | Fix the folder you already have (no download) |
| `python tools\check.py --check` | Optional: report missing files instead of opening |
| `python tools\check.py --port 8080` | Port 8000 is busy |

---

## How the login logic works (what you asked for)

```
fetch.py starts
   │
   ├─ token.json has a real session?  ── yes ──► go straight to fetching
   │        (anonymous cookies like tabex_… / theme count as NOT signed in)
   │
   └─ no / expired ──► open browser ► you log in with Kite
                       │
                       ├─ still on a Kite / PIN / OTP / "Login with Kite" page?
                       │        keep waiting -- it does not save early any more
                       │
                       └─ back on your own dashboard ► save token.json ► fetch
                                └─ never signs in after 5 min ► stop, save nothing
```

If the site quietly shows the public home page instead of your account, that counts
as **not signed in**: it saves nothing and tells you, instead of pretending the
public page is your data.

It never asks you for your password; you type it into Kite's own page.
`token.json` stays on your computer. Delete it after the deadline.

If you get signed out later, just run `fetch.py` again — it notices and
re-opens the login.

---

## How to know the offline copy really works

1. `python tools\check.py --serve`
2. Look for `✓ OK — every link … works offline`.
3. In the browser: click a menu, open a strategy, press Back.
4. Now **turn off Wi-Fi** and click more pages. Still fine = truly offline.

**Don't double-click the HTML files** — the site needs JavaScript, and
browsers block that on `file://`. Always use `check.py --serve`.

---

## What you get

| Saved | Why it matters |
|---|---|
| Your dashboard **and every known page** (orders, positions, holdings, strategies, scanners, alerts) | what you see after login |
| JavaScript + CSS | without these pages are blank/unstyled |
| **Your data as JSON/API** | strategies, conditions, scanners, orders, holdings |
| Fonts / images / icons | so it looks normal |

Limit: you can **read** your strategies offline, but you cannot re-import
them into another platform. For anything you may reuse, screenshot the
condition builder too.

---

## If something goes wrong

| Message | Fix |
|---|---|
| `Playwright not installed` | In PyCharm Terminal: `pip install playwright` then `playwright install chromium` |
| `NOT signed in` | It saved nothing. Run `fetch.py` again and **finish** the Kite login (password + PIN/OTP) until you are back on your dashboard |
| `[archive] the image host is not responding` | Optional help screenshots only. Your data is saved. Retry later: `python tools\fetch.py --archive` |
| `no signed-in session detected` | Log in fully in the window that opened (Kite PIN/OTP), then wait |
| `[login] NOT signed in: … -> https://www.streak.tech/` | Session expired mid-run. Run `fetch.py` again and log in |
| `✗ N problem(s)` from check.py | Run `fetch.py` again — it fetches only what is missing |
| Site unstyled | Run `fetch.py` again and open the pages more slowly so the CSS loads |
| `folder not found: mirror-after-login` | You have not fetched yet: run `fetch.py` |
| Port busy | `python tools\check.py --serve --port 8080` |
| `beta.streak.tech` missing | `python tools\fetch.py --extra-host beta.streak.tech` |
