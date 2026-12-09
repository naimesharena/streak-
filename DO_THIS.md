# Do this — 2 clicks

**Deadline: 10 Dec 2026, 4:00 PM.** Two files, nothing else.

## Click 1 — `1 Fetch data (login + download)` ▶

1. If needed, a browser window opens: **you** log in with Kite (password → PIN/OTP)
   until **your own dashboard** appears.
2. That window stays open for you. **You** open the pages you want — the left menu,
   My Strategies, a strategy, scanners, orders, positions, holdings, charts…
   Everything you open is saved as you go, in any tab.
3. When you're done, **close the browser window**. That finishes it.

```
[manual] PAGE SAVED  https://www.streak.tech/dashboard
          saved as: www.streak.tech/dashboard/index.html
          so far: 1 page(s), 1 file(s), 0 data answer(s)
          DATA  https://core.streak.tech/get_user
                -> core.streak.tech/get_user.json
          file  https://www.streak.tech/_next/static/chunks/main.js
                -> www.streak.tech/_next/static/chunks/main.js
[manual] watching… 1 page(s), 12 file(s) saved so far
```

### Which clicks are saved?

Every click that **changes the address** is saved, at any depth:

| You click | Saved as |
|---|---|
| a menu item | `www.streak.tech/my-strategies/index.html` |
| a sub-page | `www.streak.tech/strategy/4501/settings/index.html` |
| a tab that stays on the same page | **not saved** — it is the same page; its data **is** saved |

**Every page you open is saved the moment you open it** — and its data and files
download right then, with the folder path printed, so you can watch it working.
Only pages **you** open are saved. A slow or broken file can never block your
clicking: each one is limited to 6 seconds.

## Click 2 — `2 View offline site` ▶

It **just opens your offline site** in the browser. No checking, no report.

```
[serve] your offline site: http://localhost:8000/
[serve] press Ctrl+C in PyCharm to stop
```

If you get a page showing a link to your copy, click it — that's your saved site.
Ctrl+C (red square) stops it.

That's it. Browse it. Turn off Wi-Fi and it still works.

---

## Typing it yourself

```bat
python tools\fetch.py
python tools\check.py
```

## Only if the pages look broken

| Symptom | Do |
|---|---|
| Page is **blank** | `python tools\fetch.py --repair` (fixes pages saved by older versions) |
| Page is **unstyled** | Open the page again in `fetch.py` so its CSS is saved |
| A page **404s** | You never opened that page — run `fetch.py`, open it, close the window |
| Want the list of missing files | `python tools\check.py --check` (optional; you don't need it) |

## If Click 1 stops

| Message | Do |
|---|---|
| `Playwright is not installed` | `pip install playwright` then `playwright install chromium` |
| `you are NOT signed in` | Run again, finish the Kite login |
| `0 page(s)` recorded | You closed the window too soon. Run again, click some pages first |

### If you see a red traceback in PyCharm

Only one thing to check: the `[serve] serving folder:` line must point at
`...\streak-9-12-26\mirror-after-login`, **not** `...\tools\mirror-after-login`.
Both scripts now always use your project folder, whatever folder PyCharm starts
them from. A browser that reloads while a page is loading no longer prints
anything.

### The summary page (`what was saved`)

Clicking a page name there needs the site to be running first:

```
python tools\check.py        <- start this, it opens the site
```

Then those `localhost:8000/...` links work. If the server is not running you get
"can't reach this page" — that is normal, the files are still on disk. It is
simpler to just use `python tools\check.py` and click around the real site.

### "Only 1 page saved"

Your pages are saved from the browser window that `fetch.py` opens — **including
when you log in in that window**. Logging in never closes it any more, so keep
clicking in the same window; every page shows `PAGE SAVED` as you go.

### "Invalid Login" (or a blank page) when opening a saved page

That came from saved pages still running Streak's JavaScript: offline it asks
`core.streak.tech` who you are, gets nothing, and blanks the page.

**Pages are now saved as static snapshots** — what you saw, with the app's
scripts removed. A saved page can no longer ask for a login, so it cannot blank.

Already have a folder from before? Fix it in place, no downloading:

```
python tools\fetch.py --repair
```

Then `python tools\check.py`. It prints how many pages it fixed.

### A notice ("Accept") covers the page and won't close

That panel is closed by JavaScript, which the offline copy doesn't run. Snapshots
now hide such panels with CSS only: dialogs, modals, backdrops — anything marked
`role="dialog"` / `aria-modal` / `MuiModal`. The page underneath shows normally.

Already have the folder? Re-run it once, it is safe to repeat:

```
python tools\fetch.py --repair
```

### Truly offline: double-click, no server

The copy is designed to be used **without starting anything**:

* open the download folder → double-click **`Start here.html`**
* click any page there — it opens straight from the file
* no `localhost`, no PyCharm, no internet

Already have an old folder? One command makes it double-clickable:

```
python tools\fetch.py --repair
```

### Pages that were saved before their data arrived (a spinner)

When you finish clicking, fetch.py re-opens every page you saved in a hidden
window, waits for its data, and saves that version:

```
[settle] re-opening 5 page(s) to capture them fully loaded…
[settle] full page saved: https://www.streak.tech/discover-strategies
[settle] 5/5 page(s) captured with their data
```

So /discover-strategies shows the strategy list instead of a spinner.

### Switches and dropdowns

The app draws its switches and menus with JavaScript. In the offline copy:

* switches are redrawn as real switches and **toggle when clicked** (CSS only)
* a native `<select>` dropdown **opens and can be changed**
* menus that are `<details>` open on click

Buttons that opened a pop-up panel or filtered a list stay non-functional: those
need the app's JavaScript, which an offline copy does not run.
