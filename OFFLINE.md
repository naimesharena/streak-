# How to download the full website and run it 100% offline

> 📘 Full beginner guide (install, login, cookies, troubleshooting): [`GUIDE.md`](GUIDE.md)

Simple idea: **Page 1 → Menus / Dropdowns / Popups → Sub-pages → Pages
inside those pages → …** The tool clicks through everything like a
visitor, saves every page, then rewrites every link to the saved files
so it all works offline — same as online.

## Step 0 — Login first (auto-save token.json)

```bash
python3 tools/login_and_save.py   # browser opens -> you login with Kite -> token.json + cookies.txt auto-saved
```
In PyCharm use run config **1 Login and Save Token (FIRST)** -- see GUIDE.md "Using PyCharm".

## Step 1 — Download (start from Page 1)

```bash
# Public website, start page = homepage:
python3 tools/download_streak.py https://www.streak.tech/ --out mirror --rewrite

# Full logged-in website (dashboard + all its menus), start page = dashboard:
python3 tools/download_streak.py https://www.streak.tech/dashboard \
    --out mirror --cookies cookies.txt --rewrite --max-depth 8
```

What it follows automatically:
- Every `<a>` link — including links **hidden inside dropdown menus,
  popup menus, nav bars and footers** (they are in the page, just hidden)
- Popup/menu links stored in `data-url` / `data-href` attributes
- Links inside **JS files** (app bundles define routes like `/dashboard`,
  `/scalper` there) and inline scripts
- CSS `url(...)` images/fonts, `<img src>`, `srcset`, form actions
- `robots.txt` and `sitemap.xml`
- Pages inside pages, recursively, up to `--max-depth` (default 6)

Menus that appear **only after a click** (pure JavaScript, nothing in the
HTML): add `--render` (needs `pip install playwright && playwright install chromium`).
It opens each page in a real browser, clicks dropdown/popup buttons, and
saves the opened menu. Without Playwright it just warns and continues.

## Step 2 — “Oops, I forgot a function on Page 1” → resume

No problem. Just run **the same command again** from Page 1:

```bash
python3 tools/download_streak.py https://www.streak.tech/dashboard \
    --out mirror --cookies cookies.txt --rewrite
```

- Page 1 (and any `--seed` page) is **re-checked** — new menu items appear.
- Pages you already downloaded are **not downloaded again** (only new /
  missing pages are fetched). It prints: `X downloaded, Y skipped`.
- Forgot `--rewrite` last time? Re-running with `--rewrite` fixes the
  saved files in place, still without re-downloading.
- `--force` = download everything again from zero. `--list-only` = only
  list URLs, download nothing.

## Step 3 — Test offline (same working as online)

**“Is offline working?” — yes/no answer in one command:**

```bash
# 1) Prove every link is perfect offline (exit code 0 = working, 1 = problems):
python tools/check_offline.py mirror
#    ✓ OK — every internal link in mirror resolves offline.

python tools/check_offline.py mirror-after-login
#    ✓ OK (with mirror as fallback)      <- after-login pages use shared CSS/JS
python tools/check_offline.py archive
#    ✓ OK                                 <- the ready-made archive

# 2) Run the website offline and click around:
python tools/offline_server.py --out mirror --also mirror-after-login --host www.streak.tech
#    open http://localhost:8000/            <- Page 1, like online
#    open http://localhost:8000/dashboard/  <- menus/dropdowns/popups work
#    open http://localhost:8000/strategy?defaultType=equity  <- ? links too
```

**404 “Not in offline mirror”?** That is a folder/`--host` mismatch, not a
missing download. Diagnose it in one command:

```bash
python tools/inspect_mirror.py        # prints host folders + the exact command to run
python tools/offline_server.py --out mirror      # no --host needed now (auto-detected)
```

`--host` accepts `www.streak.tech` or `streak.tech`; if it is wrong the
server lists what it did find instead of showing a dead 404.

If the check prints problems, run the download again (resume fixes saved
files; nothing is downloaded twice):

```bash
python tools/download_streak.py https://www.streak.tech/ --out mirror --rewrite
python tools/download_after_login.py --out mirror-after-login --manual
```

Client-side routes that have no file (SPA pages like
`/dashboard/strategies`) fall back to the app's `index.html` — exactly
like the online server — so in-app navigation keeps working offline.

> **Only need after-login data?** You can skip `download_streak.py`
> entirely and use `download_after_login.py` alone — it saves the pages
> **plus** the JS/CSS/fonts/images and API/JSON the app loads. Prove it:
> `python tools/download_after_login.py --report`.
>
> Note: pages whose *data* loads by API calls after login (your
> strategy lists, live prices) are recorded with
> `tools/download_after_login.py` (PyCharm config **2b**, manual mode):
> YOU click/open links yourself in the browser, and the tool continually
> records only those pages + API/JSON data to `mirror-after-login/` —
> it does not auto-fetch random links. See `LOGIN_AND_YOUR_DATA.md`.

## One-command shortcut

```bash
./tools/download_streak.sh https://www.streak.tech/dashboard cookies.txt
```

## JavaScript — yes, required, and downloaded

This site's dashboard, menus, dropdowns, popups and page-to-page
navigation are driven by JavaScript, so the tool downloads JS too:

- Every `<script src="...">` file (Next.js bundles in `/_next/static/…`)
- JS/CSS asset paths referenced **inside** JS bundles, including lazy
  chunks like `/_next/static/chunks/123-abc.js` that load only when a
  menu/page opens
- With `--render`, **every JS/CSS/JSON file the real browser loads**
  while opening menus is captured from the network and saved

Offline, the saved JS runs exactly like online: dropdowns, popups,
navigation and static pages work. The offline server serves `.js` with
the correct `text/javascript` MIME type (browsers refuse modules
otherwise), and `check_offline.py` also verifies JS chunk references.

What JS **cannot** do offline: call the live Streak/Kite servers
(prices, orders, login) — after shutdown those servers are gone, no
download can change that. Your personal strategy/scanner *data* is
recorded after login by `tools/download_after_login.py` (config **2b**,
manual mode: you click, it continually records what you open) — see
`LOGIN_AND_YOUR_DATA.md`.

**Recommendation:** for the dashboard/app, always add `--render`:
`pip install playwright && playwright install chromium` once, then
`python3 tools/download_streak.py <page1> --out mirror --cookies cookies.txt --rewrite --render`
