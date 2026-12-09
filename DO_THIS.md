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
[manual] PAGE  https://www.streak.tech/dashboard
          DATA  https://core.streak.tech/get_user
          (+64 files for the previous page)
[manual] watching… 12 page(s), 180 file(s) recorded so far
```

Only pages **you** open are saved — plus the files and data each one loads.
It never downloads a page you didn't open, and it **never waits on a slow file
while you click** — those are fetched after you close the window:

```
[manual] finished (browser window closed) -- 3 page(s), 3 file(s)
[manual] downloading 7 file(s) your pages asked for…
[manual] files: 7/7 saved (the rest were slow or unavailable)
```

So clicking stays responsive, always.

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
