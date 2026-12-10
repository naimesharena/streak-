# Offline Streak — how it works now

Two scripts, nothing else.

```
python tools\fetch.py        <- log in, then CLICK the pages you want
python tools\check.py        <- (optional) report on the saved folder
```

`fetch.py` needs Playwright once: `pip install playwright` then
`playwright install chromium`.

## 1. Save the site (fetch.py)

1. A browser window opens. **Log in yourself** — the script never types your
   password and never clicks around on its own.
2. Open every page you want: menus, dropdowns, submenus, tabs, strategy pages,
   pagination. **Each page is saved the moment you open it** — its HTML, its
   files (JS/CSS/images/PDFs) and its data answers:

```
[manual] PAGE SAVED  https://www.streak.tech/dashboard
          saved as: www.streak.tech/dashboard/index.html
          so far: 5 page(s), 64 file(s), 12 data answer(s)
          DATA  https://core.streak.tech/get_user
                -> _api/core.streak.tech/get_user.json
```

3. Close the browser when you are done. It then re-opens your pages once in a
   hidden window, so pages that load their list late (like
   `/discover-strategies`) are saved **with the list**, not with a spinner:

```
[settle] full page saved: https://www.streak.tech/discover-strategies
```

Nothing is guessed and nothing extra is crawled — **only what you clicked**.

## 2. Use it

> open the folder `mirror-after-login\` and **double-click `Open offline copy.bat`**

A black window opens (leave it open) and your browser opens the copy at
`http://127.0.0.1:8765`.

That one address gives you three things:

| Address | What it is |
|---|---|
| `http://127.0.0.1:8765/` | **Start here** — every saved page, clickable |
| `http://127.0.0.1:8765/dashboard` | **live backup dashboard** — pages, menus, files, failures |
| `http://127.0.0.1:8765/search.html` | search inside everything you saved |

Your copy keeps the app's **own JavaScript**, so menus, dropdowns, switches and
buttons behave like the real site. The data calls (`get_user`, positions,
watchlist, candles…) are answered from the folder, never from the internet.
Internal links always stay inside your copy; a page you did not capture shows:

> **This page has not been archived yet**

Closing the black window stops it. Double-click the `.bat` again next time.

### Why the small black window is needed

A browser only lets a page answer its own data requests when it is served over
http — not when a file is opened directly. So a tiny server runs on
**127.0.0.1** (this PC only, no internet).

## 3. What is inside the folder

```
mirror-after-login\
├─ Open offline copy.bat            double-click this
├─ Start here.html                  every page, clickable
├─ search.html                      search your pages
├─ www.streak.tech\<page>\...       the pages, with the app's JS
├─ _api\<host>\<path>.json          the saved data answers
├─ _live\                           the 3 small files that serve it locally
├─ original-captures\
│   ├─ html\                        a clean copy of every captured page
│   ├─ screenshots\                 a screenshot of every captured page
│   └─ resources\documents\         saved PDFs / documents
├─ database\archive.sqlite          pages, assets, menus, links, log
├─ sitemap\
│   ├─ sitemap.json  sitemap.csv
│   ├─ navigation-tree.json         menu / submenu hierarchy
│   └─ search-index.json
├─ backup-reports\
│   ├─ dashboard.html               the dashboard (also at /dashboard)
│   └─ streak-archive.zip           only when you run with --zip
└─ manifest.json
```

### Handy extras

```
python tools\fetch.py --zip        also write backup-reports\streak-archive.zip
python tools\fetch.py --resume     re-run and keep everything already saved
python tools\check.py              report every link in the folder
```

Re-running `fetch.py` is always safe: a page you already saved is **not
duplicated**, it is updated.

## 4. If something is not right

| Symptom | Fix |
|---|---|
| Blank page / "Invalid Login" | open the copy through the `.bat`, not by double-clicking the HTML |
| A page shows a spinner | it was saved before its data arrived; re-run fetch and open that page once |
| A button does nothing | open that page once more in fetch.py so its script is saved |
| "port 8765 already in use" | an old black window is still open — close it, or run `python _live\local.py . 8766` |
| Dashboard looks empty | it refreshes every 5 seconds; press F5 |

## 5. What this does NOT do

- It does **not** crawl the site by itself. Only pages **you** open are saved.
- It does **not** type your password or click buttons for you.
- Pages that download their content only when money moves (live orders, brokers)
  will look exactly like they looked when you saved them — that is a snapshot,
  not a trading system.
