# Offline Streak — how it works now

Two scripts, nothing else.

```
python tools\fetch.py      <- click around in the browser that opens
python tools\check.py      <- (optional) report on the folder
```

## 1. Download (fetch.py)

1. A browser window opens. Log in there if it asks.
2. Open every page you want — menus, sub-pages, tabs. Each one is saved the
   moment you open it, together with its files and its data:

```
[manual] PAGE SAVED  https://www.streak.tech/dashboard
          saved as: www.streak.tech/dashboard/index.html
          so far: 1 page(s), 64 file(s), 3 data answer(s)
          DATA  https://core.streak.tech/get_user
                -> core.streak.tech/get_user.json
```

3. Close the browser when you are done. It then re-opens your pages once more in
   a hidden window, so pages that load their list late (like
   /discover-strategies) are saved **with the list**, not with a spinner:

```
[settle] full page saved: https://www.streak.tech/discover-strategies
```

## 2. Use it (the part that makes buttons work)

Your copy keeps the app's **own JavaScript** — that is what makes menus,
dropdowns, switches and buttons behave like the real site. Its data calls are
answered from the folder instead of the internet.

To use it:

> open `mirror-after-login\` and **double-click `Open offline copy.bat`**

A black window opens (leave it open) and your browser opens the copy at
`http://127.0.0.1:8765`. From there it behaves like the site: same pages, same
menus, same buttons, no internet.

Closing that black window stops it. Re-open the `.bat` next time.

### Why the small window is needed

Your browser only allows a page to intercept its own data requests on a normal
http address — not when a file is opened directly. So a tiny server runs on
**127.0.0.1** (this PC only, never the internet).

## What is inside the folder

| Item | What it is |
|---|---|
| `www.streak.tech/…` | your pages, with the app's JS |
| `_api/…` | your saved data answers (get_user, chart_preferences, orders…) |
| `_live/` | the 3 small files that answer requests locally |
| `Open offline copy.bat` | **double-click this** |
| `Start here.html` | list of pages / instructions |

## If something is not right

| Symptom | Fix |
|---|---|
| Blank page / "Invalid Login" | re-run `fetch.py` (the copy must be opened through the `.bat`) |
| A page shows a spinner | it was saved before its data arrived; re-run fetch and open that page once |
| A button does nothing | re-run fetch and open that page once more (its script was probably not saved the first time) |
| "port 8765 already in use" | an old window is still open; close it, or run `python _live\local.py . 8766` |
| Want a link report | `python tools\check.py --check` |
