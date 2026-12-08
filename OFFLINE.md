# How to download the full website and run it 100% offline

Simple idea: **Page 1 → Menus / Dropdowns / Popups → Sub-pages → Pages
inside those pages → …** The tool clicks through everything like a
visitor, saves every page, then rewrites every link to the saved files
so it all works offline — same as online.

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

```bash
# 1) Prove every link is perfect offline:
python3 tools/check_offline.py mirror
#    ✓ OK — every internal link resolves offline.

# 2) Run the website offline:
python3 tools/offline_server.py --out mirror --host www.streak.tech
#    open http://localhost:8000/            <- Page 1, like online
#    open http://localhost:8000/dashboard/  <- menus/dropdowns/popups work
```

Client-side routes that have no file (SPA pages like
`/dashboard/strategies`) fall back to the app's `index.html` — exactly
like the online server — so in-app navigation keeps working offline.

> Note: pages whose *data* is loaded by API calls after login (your
> strategy lists, live prices) are saved as their app shell. For your
> personal data, also screenshot/copy your conditions while logged in —
> see `LOGIN_AND_YOUR_DATA.md`.

## One-command shortcut

```bash
./tools/download_streak.sh https://www.streak.tech/dashboard cookies.txt
```
