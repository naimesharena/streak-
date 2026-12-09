# streak.tech — Complete Website Archive (before shutdown)

> **⚠️ Deadline: Streak shuts down 10 December 2026, 4:00 PM IST.**
> From that moment: no login, no strategies/scanners/charts, and **all user
> data (saved strategies, scanner configs, charts, preferences) is permanently
> deleted**. Support (`support@streak.tech`) also ends. See
> [`archive/notice.html`](archive/notice.html) (original:
> <https://www.streak.tech/notice>, notice dated 19 Nov 2026).

> ✅ **Shortest version — dashboard data only: [`DO_THIS.md`](DO_THIS.md)** (4 clicks)
>
> 🚀 **Full walkthrough: [`START_HERE.md`](START_HERE.md)**
> (setup → login → download 2 → record 2b → check 3 → browse 4, in plain steps)
>
> 📘 **Complete reference manual: [`GUIDE.md`](GUIDE.md)**
> (install → Kite login → cookie export → download → resume missed pages →
> JavaScript/`--render` → offline test → troubleshooting).

This repo contains **(1)** a browsable offline archive of the entire public
streak.tech website — every page in every menu / submenu / dropdown — and
**(2)** a one-command downloader that captures the **login-gated dashboard**
too, using *your own* Kite session, on *your own* machine.

## 📁 What's inside

| Path | What it is |
|---|---|
| `archive/index.html` | Homepage replica + archive home (all menus as dropdowns) |
| `archive/notice.html` | Discontinuation notice (full text) |
| `archive/terms.html`, `privacy.html`, `disclosure.html` | Legal pages (all sections) |
| `archive/login.html` | “Login with Kite” — how login works (collects **no** credentials) |
| `archive/dashboard.html` | The dashboard behind login: full menu structure reconstructed from the official help centre + capture instructions |
| `archive/your-data.html` | **Export your own strategies/scanners before deletion** — step-by-step |
| `archive/help/` | Help centre: **38 articles** — Home Page (6), Scalper Mode (7), Strategies (17), Scanners (6), Advance Create (2) — each with original images |
| `archive/help/faq.html` | **All 94 FAQ questions** in menu order (searchable), each linked to its original answer |
| `archive/sitemap.html` + `archive/manifest.json` | Every captured URL → archived file (142 entries) |
| `archive/data/seeds.txt` | Every discovered URL (main site + all help articles + all 94 FAQs) — the downloader's seed list |
| `archive/data/faq-index.json` | Machine-readable FAQ index |
| `tools/login_and_save.py` | PyCharm config **1**: opens a browser, you log in with Kite, saves `token.json` + `cookies.txt` |
| `tools/download_streak.py` | PyCharm config **2**: BFS-crawls all menus/submenus/dropdowns/downloads HTML+CSS+JS/images, rewrites links for offline (`--rewrite`), resumes on re-run |
| `tools/download_after_login.py` | PyCharm config **2b**: records the logged-in pages **you** click plus their JS/CSS/fonts/API JSON; `--report` shows what was captured; `--check-login` diagnoses `token.json` |
| `tools/check_offline.py`, `tools/check_all.py` | PyCharm config **3**: proves every link resolves offline (`check_all` checks every folder you made) |
| `tools/offline_server.py` | PyCharm config **4**: serves the copy so JS/menus/links behave like the live site |
| `tools/inspect_mirror.py` | Diagnoses "404 / empty / wrong folder" without changing anything |
| `tools/fetch_archive_images.py` | PyCharm config **3b**: saves the help-page screenshots and rebuilds `archive/` with them embedded |
| `tools/build_archive.py` | Regenerates `archive/` from the captured text |
| `.idea/runConfigurations/` | The six PyCharm run configurations (1, 2, 2b, 3, 3b, 4) |

Browse it: `python3 -m http.server 8000 --directory archive` → http://localhost:8000

## 🔐 The login / dashboard part — read this

The real trading website is **behind login**: `streak.tech/dashboard`
(also `beta.streak.tech`, `streak.zerodha.com`, Kite widgets). Login is
**“Login with Kite”** (Zerodha OAuth) — there is no Streak password, and
Streak does not store broker passwords.

Verified 2026-12-08: opening `/dashboard` **without** a session returns
only the marketing homepage/login wall. Your private dashboard — your
strategies, scanners, watchlists, holdings, orders — exists only under
your login, so **nobody can download it for you without your session,
and you must never share your Kite password, PIN, or session cookies
with anyone** (including anyone offering to “download it for you”).

### Capture the logged-in site yourself (before 10 Dec, 4 PM)

```bash
# 1. Log in with Kite in your browser at streak.tech
# 2. Export streak.tech cookies to cookies.txt
#    (browser extension "Get cookies.txt LOCALLY", or DevTools F12 →
#     Network → copy the Cookie: header of a streak.tech request)
# 3. Run the mirror on your machine:
python3 tools/download_streak.py --out mirror --cookies cookies.txt --rewrite --max-depth 8 --max-pages 5000
#    (same command, just add: --cookies cookies.txt)
# 4. Browse offline:
python3 -m http.server 8000 --directory mirror/www.streak.tech
#    → http://localhost:8000/dashboard/
# 5. Delete cookies.txt afterwards. It is a login key!
```

The crawler follows every link in every menu/submenu/dropdown, plus
links in JS bundles (SPA routes like Scalper/Strategies/Scanners),
`robots.txt` and `sitemap.xml`, across `*.streak.tech` hosts, and saves
pages + assets to `mirror/<host>/…` with `mirror/manifest.json`
(url, file, status, title, size, sha256, discovered-from).
`--list-only` just discovers URLs without downloading.

**After-login data: MANUAL click, continual recording** with
`tools/download_after_login.py` (PyCharm config **2b**, `--manual`
default): YOU click/open any links you want in the logged-in browser,
and the tool continually records only those pages + API/JSON data
(your strategies, scanners, watchlists, holdings…) to
`mirror-after-login/`. It does not auto-click or fetch random links
(`--auto` exists only as an optional mode). Press Enter in the console
or close the browser to stop.

## 📥 Download it yourself + run 100% offline (menus, popups, resume)

Full simple guide: [`OFFLINE.md`](OFFLINE.md). In short:

```bash
# Start from Page 1, crawl menus/dropdowns/popups/sub-pages recursively:
python3 tools/download_streak.py https://www.streak.tech/dashboard \
    --out mirror --cookies cookies.txt --rewrite --max-depth 8
# Forgot something on Page 1 later? Re-run the SAME command:
# resume is on by default — only new/missing pages are downloaded.
# Optional (menus that appear only on click): add --render (Playwright).

# Prove every link works offline, then run offline like online:
python3 tools/check_offline.py mirror
python3 tools/offline_server.py --out mirror --host www.streak.tech  # http://localhost:8000/
```

**JavaScript:** yes — required (dashboard/menus/popups/navigation run on
JS) and downloaded: every `<script src>`, JS-bundle asset path and lazy
chunk is saved, and `--render` additionally captures every JS/CSS/JSON
file a real browser loads. Offline, saved JS runs like online (menus,
popups, navigation); live API/trading data cannot, once the servers are
gone. See [`OFFLINE.md`](OFFLINE.md) → “JavaScript”.

New/changed in the downloader: positional start page (`START_URL`) +
`--only-seed`, resume/incremental by default (`--force` to redo all),
JS-bundle & `data-*` popup-link discovery, `--render` browser mode for
click-only dropdowns, complete offline rewriting (HTML/CSS/srcset/
fragments), plus `tools/offline_server.py` (SPA fallback) and
`tools/check_offline.py` (link proof). Tests: 8 passing.

## 🌐 What was captured, and how

Crawled 2026-12-08 from `www.streak.tech` and `help.streak.tech`
(all dropdown menus recursively):

- **Main site:** `/`, `/notice`, `/terms`, `/privacy`, `/disclosure`, `/login`
  (feature cards: Scalper, Strategies, Scanners, Backtest; app-store links;
  footer legal links).
- **Help centre menus → submenus:**
  - *Home Page:* Homepage, Holdings and Live Strategies Summary, Charts and
    quick insights, Watchlist, Live Scanners, Live backtest
  - *Scalper Mode:* Scalper, Key Features, Chart & Instrument Management,
    Place Trades Directly from Charts, Positions/Open Orders/Order Book,
    Option Chain and Watchlist, Configuring Indicators
  - *Strategies:* Strategies, Create Strategy, Equity Strategy, Execution
    Tab, Options Strategy, Underlying Based, Time Based, Strike Selection,
    Payoff Graph, Payoff Metrics, What is Backtest?, Key Performance
    Metrics, Daily/Monthly Returns, Transaction Details, Backtest
    Assumptions, Backtest Errors, Trading Charges
  - *Scanners:* What are Scanners?, Why Use Scanners?, Create Scanner,
    My Scanners, Scanner Alerts, Advance Create: Scanners (MTF logic)
  - *Advance Create:* Math Operators & Functions, Advanced Create
  - *FAQ:* all **94 questions** (index + seeds; full answers captured by
    the downloader)
- **Dashboard (login-gated):** structure documented in
  `archive/dashboard.html` from the help centre (Home dashboard, indices,
  Technicals, Option Chain, Watchlist, Scalper terminal, Equity/Options
  Traders, Execution tab, Discover, scanners/alerts, order book,
  positions, notifications, profile). Byte-exact capture requires your
  session via the tool above.

One help article (“Underlying Based Options Strategy”) returned no body
text when fetched (script-loaded); its menu entry is archived with a
note, and it is seeded for the downloader.

### Honest limitations

- This sandbox cannot reach streak.tech directly (egress-blocked), so
  archive pages were captured via page fetches on 2026-12-08 and rebuilt
  as clean offline webpages; images still reference the original hosts
  while they're up. The downloader (run on your machine, before shutdown)
  saves byte-exact HTML **and** all image/CSS/JS files locally.
- Legal pages are archived section-by-section in faithful condensed form;
  run the downloader for byte-exact originals.
- Old public `/strategy/<slug>` and `/scanner/<slug>` URLs now return the
  homepage/login wall without a session; with your session the crawler
  will capture whatever they resolve to.

## ✅ Verify

```bash
python3 -m unittest discover -s tests -v     # downloader tests (localhost)
python3 tools/build_archive.py               # rebuild archive/
python3 tools/download_streak.py --help
```

*Preservation copy made because the service is shutting down and user
data will be deleted. © 2026 Streak (Streak AI Technologies Pvt. Ltd.).
Original site: <https://www.streak.tech/> · Help: <https://help.streak.tech/>*
