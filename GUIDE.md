# 📘 Complete Guide — How to Use the streak.tech Downloader

**Goal:** Download the **entire streak.tech website** — Page 1, all menus,
dropdowns, popups, sub-pages and pages inside pages, including the
**logged-in dashboard** and its **JavaScript** — and then run it
**100% offline**, working like online.

> ⏰ **Do this before 10 December 2026, 4:00 PM IST.** After that Streak
> shuts down, login stops, and all user data is permanently deleted.

---

## 0. Quick start (copy-paste)

```bash
# 1) FIRST run the login helper (auto-saves token.json + cookies.txt after
#    you login with Kite in the browser it opens):
python3 tools/login_and_save.py
#    …then download with --token token.json (Step 3/4 below)
# 2) Download everything (public + logged-in dashboard + JS), offline-ready:
python3 tools/download_streak.py https://www.streak.tech/dashboard \
    --out mirror --token token.json --rewrite --max-depth 8
# (--cookies cookies.txt works too -- both files hold the same login)

# 3) Check every link works offline:
python3 tools/check_offline.py mirror

# 4) Run the website offline:
python3 tools/offline_server.py --out mirror --host www.streak.tech
#    → open http://localhost:8000/
```

Everything else in this guide explains each step, options, and fixes.

---

## 🖥️ Using PyCharm — which file runs first?

> 🚀 **First time? Read [`START_HERE.md`](START_HERE.md) — same steps, one page, less text.**

**Run order (always this order):**

| Order | Run configuration (already in this repo) | File | What it does |
|---|---|---|---|
| **1st** | `1 Login and Save Token (FIRST)` | `tools/login_and_save.py` | Opens browser → you login with Kite → **auto-saves `token.json` + `cookies.txt`** in the project root |
| **2nd** | `2 Download Streak Website` | `tools/download_streak.py` | Downloads whole site using `token.json`. **Optional if you only want after-login pages** — config 2b records their JS/CSS/JSON itself (see 6a) |
| **2b** | `2b Download After-Login Data (Manual Click)` | `tools/download_after_login.py --manual` | **After-login data, MANUAL click + continual recording**: YOU click/open any links you want in the browser; the tool records ONLY those pages + API/JSON to `mirror-after-login/`. It does **not** auto-click or fetch random links. Press **Enter** in PyCharm console (or close browser) to stop. |
| **3rd** | `3 Check Offline Links` | `tools/check_offline.py` | **Offline working check** — proves every link resolves offline |
| — | `inspect_mirror.py` (terminal) | `tools/inspect_mirror.py` | If the offline site 404s or looks empty: tells you what your download actually contains and the exact command to run |
| **3b** | `3b Fetch Help Images (before shutdown)` | `tools/fetch_archive_images.py` | Saves the help-centre screenshots/GIFs, then rebuilds `archive/` so it needs no internet. Run once, any time before **10 Dec 2026, 4:00 PM** (optional but recommended) |
| **4th** | `4 Run Offline Website` | `tools/offline_server.py` | Opens the offline site at http://localhost:8000/ (serves `mirror` **+ `mirror-after-login`** together) |

Ready-made PyCharm configurations are in `.idea/runConfigurations/` —
open the project in PyCharm, pick e.g. **“1 Login and Save Token”** in
the top-right dropdown, press **▶ Run**. (If PyCharm asks to trust the
project, click Trust.)

**“It did not auto-save token.json” — checklist:**
- You must run **`login_and_save.py` first** — `download_streak.py` alone
  does not login (by design: it never asks for your password). It only
  *reads* `token.json`/`cookies.txt`.
- Login inside the browser window that the script opens (not your normal
  browser), then wait: it auto-saves when the dashboard is detected
  (or press **Enter** in PyCharm’s Run console).
- Files are saved in the **project root** (`streak-/token.json`), not in
  `tools/`. Check there. `token.json`/`cookies.txt` are git-ignored —
  they will not show as normal files to commit, that is correct/safe.
- Playwright missing? The script prints the one-time install:
  `pip install playwright` + `playwright install chromium`
  (run them in PyCharm’s **Terminal** tab at the bottom).

**Manual PyCharm configuration (if the ready-made ones don’t appear):**
1. *Run → Edit Configurations → + → Python*
2. **Script path:** `$PROJECT_DIR$/tools/download_streak.py`
3. **Working directory:** `$PROJECT_DIR$`  ← important, so `token.json`
   and `mirror/` are found/created in the project root
4. **Parameters** (for the downloader):
   `https://www.streak.tech/dashboard --out mirror --token token.json --rewrite --max-depth 8`
5. Interpreter: *Settings → Project → Python Interpreter* → Python 3.9+

> Running `download_streak.py` with **no parameters** in PyCharm also
> works (it uses default start pages incl. `/dashboard`), but without
> `--token`/`--cookies` you only get public pages — always use the
> parameters above for the logged-in site.

---

## 1. What you need

| Requirement | Details |
|---|---|
| Computer | Windows, Mac or Linux |
| Internet | Required **only while downloading** (Step 4). Offline use needs none |
| Python 3.9+ | Check: `python3 --version` (Windows: `py --version`) |
| Browser | Chrome / Edge / Firefox — for Kite login + cookie export |
| Disk space | A few hundred MB is plenty for the website files |
| Optional | Playwright — only for `--render` (Step 5), auto-downloads a browser |

**Check Python:**
```bash
python3 --version        # Mac/Linux  → Python 3.11.x (example)
py --version             # Windows    → Python 3.11.x (example)
```
If “not found”: install from <https://www.python.org/downloads/> →
on Windows tick **“Add python.exe to PATH”** during setup, then reopen
the terminal.

**Get the code** (this repo):
```bash
git clone https://github.com/naimesharena/streak-.git
cd streak-
```
(no `git`? Download the repo ZIP from GitHub and unzip it instead.)

Open a terminal in the repo folder:
- **Windows:** open the folder → address bar type `cmd` → Enter
- **Mac:** right-click folder → *New Terminal Here* (or Terminal app + `cd`)
- **Linux:** right-click → *Open in Terminal*

All commands below run from that folder (`streak-`).

---

## 2. Step 1 — Log in to Streak (your own account)

1. Open <https://www.streak.tech/> in your browser.
2. Click **Login / Login with Kite**.
3. You go to the **Kite (Zerodha)** login page — enter your Kite ID,
   password, PIN/2FA **there only**. Streak has no separate password.
4. You return logged-in to `https://www.streak.tech/dashboard`.
   Confirm you can see your dashboard/profile before continuing.

> 🔐 **Safety (very important)**
> - Never type your Kite password/PIN anywhere except Kite’s own page.
> - Never share your password, PIN, or `cookies.txt` with anyone —
>   cookies act like a logged-in key. This repo’s `.gitignore` already
>   blocks `cookies.txt` and `mirror/` from Git; still, never upload them.
> - Kite sessions expire (often daily) — do Steps 3+4 **the same day**,
>   ideally right after logging in. If download shows the login wall,
>   re-login and re-export cookies (Step 3).

---

## 3. Step 2 — Save your login → `token.json` + `cookies.txt` (auto)

**Easiest (recommended):** run `python3 tools/login_and_save.py` first
(PyCharm: config **1**). A browser opens, you login with Kite yourself,
and it **auto-saves `token.json` + `cookies.txt`** in the project root —
then use `--token token.json` in Step 4. The manual methods below are
the fallback if you don’t want the browser helper.

The tool replays your browser session from `cookies.txt`, so it can
download `/dashboard` and everything inside. Two methods — use Method A
if you can (easiest):

### Method A — Browser extension (recommended)
1. Install a **“Get cookies.txt LOCALLY”**-type extension from your
   browser’s extension store (Chrome/Edge/Firefox all have one).
2. While logged in to streak.tech, click the extension → **Export**
   (Netscape `cookies.txt` format).
3. Save the file as **`cookies.txt`** inside the `streak-` folder.

### Method B — DevTools (no extension)
1. While logged in, press **F12** → **Network** tab → reload the page.
2. Click any request to `www.streak.tech` (e.g. the document request).
3. In **Request Headers** find the line starting `Cookie:` and copy
   everything after `Cookie: `.
4. Create a file named `cookies.txt` in the `streak-` folder containing
   **one line** like:
   ```
   name1=value1; name2=value2; session=xxxx
   ```
   (The tool accepts both this raw format and Netscape format.)

**Test your cookies file (optional):**
```bash
python3 tools/download_streak.py https://www.streak.tech/dashboard \
    --only-seed --list-only --cookies cookies.txt --out mirror
```
If the dashboard content is discovered (not just the marketing page),
your session works. (You can also just proceed to Step 4.)

---

## 4. Step 3 — Download the entire website

### 4.1 Full download (recommended — public + dashboard + JS + offline links)

```bash
python3 tools/download_streak.py https://www.streak.tech/dashboard \
    --out mirror --cookies cookies.txt --rewrite --max-depth 8
```

Windows alternative if `python3` fails: replace `python3` with `py`.

**What happens:** starting at Page 1 (`/dashboard`), it follows every
link like a visitor — nav bars, **dropdown menus, popup menus**, footers,
hidden `data-url` popup links, links inside **JS files**, CSS images —
into sub-pages and pages inside those pages, saving everything to:

```
mirror/
  www.streak.tech/…        ← homepage, dashboard, all pages (+ index.html per route)
  beta.streak.tech/…       ← beta app, if linked
  help.streak.tech/…       ← help centre articles
  manifest.json / .csv     ← every URL, file, status, size, hash
```

It prints progress `[1] depth=0 <url>`, `[2] depth=1 <url>` …
(depth = how many clicks from Page 1).

### 4.2 Public-only download (no login)

```bash
python3 tools/download_streak.py https://www.streak.tech/ --out mirror --rewrite
```
You’ll get the homepage/legal/help pages, but `/dashboard` will be the
login wall. Use 4.1 for the full site.

### 4.3 Only one section (start from a specific page)

```bash
# Only crawl from this page (ignore all default start pages):
python3 tools/download_streak.py https://www.streak.tech/dashboard \
    --only-seed --out mirror --cookies cookies.txt --rewrite
```

### 4.4 Shortcut (Mac/Linux)
```bash
python tools/download_streak.py https://www.streak.tech/dashboard \
  --out mirror --cookies cookies.txt --rewrite
```

### Options explained

| Option | Meaning | Default |
|---|---|---|
| `START_URL` (positional) | Page 1 to start from | — |
| `--seed URL` | Extra start page (repeatable) | — |
| `--only-seed` | Crawl *only* from your start page(s) | off |
| `--out mirror` | Folder to save into | `mirror` |
| `--cookies cookies.txt` | Your logged-in session (Step 3) | none |
| `--cookie-string "a=b;…"` | Cookies inline instead of a file | — |
| `--rewrite` | Rewrite links to local files → **offline mode** | off* |
| `--max-depth 8` | How many clicks deep from Page 1 (pages inside pages…) | 6 |
| `--max-pages 5000` | Safety cap on number of URLs | 3000 |
| `--delay 0.2` | Seconds between requests (be polite/slow down) | 0.2 |
| `--resume` / `--no-resume` | Resume from previous download (see Step 6) | **on** |
| `--force` | Ignore resume, download everything again | off |
| `--list-only` | Only discover/list URLs, download nothing | off |
| `--render` | Browser mode: click dropdowns/popups, capture JS (Step 5) | off |
| `--no-seed-file` | Don’t preload `archive/data/seeds.txt` (142 known URLs) | off |

\* Always use `--rewrite` if you want offline use. If you forgot it,
just re-run with `--rewrite` — resume rewrites saved files in place.

---

## 5. Step 4 (optional but recommended for JS apps) — `--render` mode

Some menus/popups and JS chunks appear **only after a click or login
rendering**. Normal mode already downloads all `<script>` files and
JS-bundle asset paths (including lazy chunks). `--render` goes further:
it opens each page in a real browser, clicks dropdown/popup buttons,
and saves **every JS/CSS/JSON file the browser loads**.

One-time install:
```bash
pip install playwright
playwright install chromium
```
(Windows: `py -m pip install playwright` then `py -m playwright install chromium`.)

Then add `--render` to your download command:
```bash
python3 tools/download_streak.py https://www.streak.tech/dashboard \
    --out mirror --cookies cookies.txt --rewrite --render --max-depth 8
```
Without Playwright the tool prints a hint and continues normally — no
harm. `--render-clicks N` limits buttons clicked per page (default 10).

---

## 6. Step 5 — “I forgot a page/function!” → resume (download only the missed part)

Example: you downloaded yesterday, but today you remember a function
that’s on Page 1 / in a menu you didn’t capture. **Just run the same
command again from Page 1:**

```bash
python3 tools/download_streak.py https://www.streak.tech/dashboard \
    --out mirror --cookies cookies.txt --rewrite --max-depth 8
```

- Page 1 (and any `--seed` page) is **re-fetched** → new menu items found
- Everything already downloaded is **skipped** (files untouched)
- Only **new / missing** pages are downloaded
- Summary line tells you: `X downloaded, Y skipped (already had them), Z failed`
- Manifest merges old + new, so nothing is lost

Useful variants:
```bash
# Start again from a specific page you forgot:
python3 tools/download_streak.py https://www.streak.tech/dashboard/scalper \
    --out mirror --cookies cookies.txt --rewrite

# Redo everything from zero:
python3 tools/download_streak.py https://www.streak.tech/dashboard \
    --out mirror --cookies cookies.txt --rewrite --force
```

> Cookies expired since last time? Re-login (Step 2) and re-export
> `cookies.txt` (Step 3) before resuming.

---

## 6a. “Do I need `download_streak.py` if I only care about after-login data?”

Short answer: **no, not mandatory** — `download_after_login.py` (config 2b)
is self-contained. It records, for every page you open:

| What | Example | Needed for offline? |
|---|---|---|
| The page itself | `dashboard/index.html` | yes |
| JavaScript bundles | `_next/static/chunks/*.js` | **yes — the app won’t run without them** |
| CSS + fonts | `*.css`, `*.woff2` | yes — otherwise plain unstyled pages |
| Images/icons | `*.png`, `*.webp`, `*.svg` | nice to have |
| Your data (API/JSON) | `/api/strategies`, `/api/orders` | **yes — this is the point** |

So 2b is not “just HTML”: it records **the bundle of files the app loads**,
which is why that folder can work offline on its own.

When `download_streak.py` (config 2) is still worth it:
- it crawls the **whole public site** (all menus/help/legal) automatically
  instead of you clicking every page;
- it downloads the **shared JS/CSS once** for all pages, so the after-login
  folder stays small and reuses them (`--also mirror`);
- it can capture the app shell of routes you don’t manually open.

**Check what your recording really contains** (no browser, no network):

```bash
python tools/download_after_login.py --report
```

Output tells you page count, JS/CSS/font/image counts, API/JSON count, and
whether it looks complete, e.g.
`✓ Bundles saved (JS + CSS). These pages can work offline.`
Add `--out <folder>` if you recorded somewhere else. It also rewrites
`mirror-after-login/index.html` as a report page you can open.

Only want the files/data and not the HTML snapshots? add `--no-dom`.

---

## 6b. Download AFTER-LOGIN data (dashboard API data, not just pages)

> **Only want dashboard data?** This section is your whole workflow:
> config **1 → 2b → 3 → 4**. Config 2 (`download_streak.py`) and the
> `mirror/` folder are optional. Config 4 detects your folder automatically.

Pages alone are shells — your real data (strategies, scanners,
watchlists, holdings, orders) is loaded by API calls after login.
Capture it with the dedicated tool (PyCharm config **2b**, or):

```bash
# MANUAL mode (DEFAULT, recommended): reuses token.json login.
# YOU manually click/open any links you want in the browser window.
# The tool CONTINUALLY RECORDS every page + API/JSON response for the
# links YOU open -- and nothing else. No auto-clicking, no fetching
# random links by itself. Press ENTER in the PyCharm console (or close
# the browser) when you are finished:
python3 tools/download_after_login.py https://www.streak.tech/dashboard \
    --out mirror-after-login --token token.json --manual
# (just the URL + --out + --token also defaults to manual)

# AUTO mode (optional, only if you want it): the PROGRAM clicks menus
# itself and continually fetches discovered links:
python3 tools/download_after_login.py https://www.streak.tech/dashboard \
    --out mirror-after-login --token token.json --auto

# No-browser mode (uses cookies + Authorization token from token.json):
python3 tools/download_after_login.py https://www.streak.tech/dashboard \
    --static --out mirror-after-login --token token.json
```

Output: `mirror-after-login/index.html` (summary: pages vs API files),
`mirror-after-login/manifest.json`, API JSON under the API host folder,
per-page storage under `__after_login__/*-storage.json`, and a refreshed
`token.json`. If you get login/401 pages, your session expired — re-run
config **1** (login_and_save) and try again.

**Manual mode — how it works:** the browser opens logged-in. You click
and open links yourself, exactly like using the real website (menus,
strategies, scanners, tabs...). In the background the tool continually
records each page you open (rendered HTML, saved again when your click
changes the page/tab) and every API/JSON response those pages load.
It does **not** click anything itself and does **not** fetch any links
you did not open. Press **Enter** in the PyCharm Run console (or close
the browser window) to stop — it then saves `manifest.json`, the
`index.html` summary and a refreshed `token.json`.

If `token.json` is missing/expired, manual mode still works: login with
Kite manually inside the recording browser itself, then click around —
your login page is not saved as data, everything after login is.
(Only your password typing is yours — that cannot be automated, and
must never be given to any tool.)

**Auto mode (`--auto`, optional):** the program itself auto-scrolls and
auto-clicks every safe menu/button/tab/dropdown (up to `--clicks 25`
per page) and continually fetches discovered links. Safety: it **never**
clicks Buy / Sell / Place Order / Logout / Delete / Submit-type
buttons — menus only.

---
## 7. Step 6 — Test offline (same working as online)

### 7.1 Check every link — “is offline working?”
Run this **after** the download(s), every time you download more:

```bash
python tools/check_all.py                             # config 3: checks everything you made
python tools/check_offline.py mirror                  # config 2 download
python tools/check_offline.py mirror-after-login      # config 2b recording
python tools/check_offline.py archive                 # the ready-made archive
```

- `✓ OK — every internal link in mirror resolves offline.` → **working.**
  Open it with 7.2 and click around to see it.
- `✓ OK … (with mirror as fallback)` when checking `mirror-after-login` —
  also perfect: the recorded pages use CSS/JS/images from `mirror`, and
  config 4 serves both folders together.
- `✗ N problem(s)` → it lists what is wrong:
  - `BROKEN link: …` → that file was never downloaded (re-run config 2
    with a higher `--max-depth`, or open that page in config 2b).
  - `ONLINE link not rewritten: …` → a link still points at the live
    site; re-run config 2 with `--rewrite` (resume fixes saved files in
    place, nothing is downloaded twice).
- Exit code is `0` when everything is fine, `1` when problems remain.

**What is actually verified:** every `href`/`src`/`action`/`srcset` and
CSS `url()` in every saved page (including pages saved with a query like
`/strategy?defaultType=equity`), every JS/CSS chunk referenced inside
JavaScript files, and every file listed in `manifest.json`. External
sites (YouTube, App Store…) are ignored — they never worked offline.

### 7.1b “My offline site 404s / looks empty” (already-downloaded mirror)
Run this first — it changes nothing and prints the truth about your download:

```bash
python tools/inspect_mirror.py
```

It shows: host folders found (e.g. `www.streak.tech`), how many HTML
pages/assets exist, what `manifest.json` says, and the exact
`offline_server.py` command for **your** folder. Then:

| What you see | Meaning / fix |
|---|---|
| `ZERO HTML pages` | Nothing was downloaded there — run config 2 (`--out mirror`) |
| host folders found, page count > 0 | Just start the server with the printed `--host`; then open http://localhost:8000/ |
| a file list in the browser | You are one level above the host folder — use `--host www.streak.tech` |
| `some pages still link to the live site` | Re-run config 2 with `--rewrite` (resume rewrites files in place) |

`offline_server.py` also self-diagnoses now: it prints the mirror folder,
the host folders it found and how many pages/assets the download has, and
if `--host` is missing or wrong it serves the correct folder anyway (or
shows a clickable folder list) instead of the bare 404.

### 7.2 Run the website offline
```bash
python tools/offline_server.py --out mirror --also mirror-after-login --host www.streak.tech
```
Open **http://localhost:8000/** — that’s Page 1, like online.
Try: menus/dropdowns/popups, `/dashboard/`, sub-pages, JS navigation,
links with `?` in them (e.g. `/strategy?defaultType=equity` — they open as
pages, not as downloads), and the pages you recorded in config 2b (their
CSS/JS/images come from `mirror` through `--also`). SPA routes without
files (e.g. `/dashboard/strategies`) fall back to the app’s `index.html`,
like the real server. Stop with **Ctrl+C**.

Quick manual sanity test in the browser (30 seconds):
1. Page 1 opens and looks styled (CSS loaded).
2. Open a dropdown menu and click 2–3 links — each page opens.
3. Press the browser Back button — you return to the previous page.
4. If you recorded after-login pages, open one — it shows and is styled.

Tips:
- Always test via this server, **not** by double-clicking HTML files —
  browsers block JS modules from `file://` pages.
- Port busy? Use `--port 8080` (then open http://localhost:8080/).
- Other hosts: omit `--host` to browse all hosts under `/<host>/…`.
- Only browsing the after-login recording? `--out mirror-after-login
  --also mirror --host www.streak.tech`.

### 7.3 Pre-shutdown checklist
- [ ] `check_offline.py mirror` → ✓ OK and `check_offline.py mirror-after-login` → ✓ OK
- [ ] `3b Fetch Help Images` run (archive screenshots embedded)
- [ ] Offline: Page 1 loads, every dropdown/popup opens its pages
- [ ] Offline: dashboard pages + JS navigation work
- [ ] `mirror/manifest.json` reviewed (search for `error` / non-200)
- [ ] After-login MANUAL capture checked: `mirror-after-login/index.html` shows pages + API files for the links you opened (Step 6b)
- [ ] `cookies.txt` deleted from the folder

---

## 8. Step 7 — Check your captured personal data

Your private data (strategy conditions, scanner setups, watchlists,
holdings, orders) is recorded by config **2b** (Step 6b) while **you**
click through the logged-in browser yourself: every page you open and
its API/JSON responses are saved continually. Just verify:

1. Open `mirror-after-login/index.html` — check the **Pages** and
   **API / JSON data** counts are not zero.
2. Open a few saved API `.json` files (e.g. your strategies list) and
   confirm your names/conditions are inside.
3. Check `mirror-after-login/manifest.json` for `error` / non-200 entries.

Optional extra safety only (not required): if some specific item is
missing from the auto-capture, then — and only then — open that one
screen and copy its conditions into a spreadsheet
(`Name | Entry | Exit | Timeframe | Instruments | SL/TP`).

After 10 Dec 2026, 4 PM this data is permanently deleted by Streak.

---

## 9. Troubleshooting

| Problem | Fix |
|---|---|
| `python3: command not found` | Install Python (Step 1); Windows try `py` instead of `python3` |
| Download shows only login page / marketing homepage | Cookies missing/expired → re-login + re-export (Steps 2–3), same day; check you used `--cookies cookies.txt` |
| After saved login, `download_after_login.py` opens streak.tech **home/login page** instead of dashboard | The saved session in `token.json` was **not accepted** (Kite sessions expire regularly; or token was saved before login fully finished; or wrong `token.json` folder). Fix: run `python3 tools/download_after_login.py --check-login` (safe: prints counts/dates only, no secret values). If it says NOT FOUND → you ran from the wrong folder / config 1 did not finish — run config **1** again and wait for `✓ Saved ...token.json`. If cookies show expired → login again in config 1. Then run 2b again. In manual mode you can also just login with Kite **inside the 2b browser window** itself — recording starts after login and a fresh token is saved at the end |
| Many `failed` / timeout errors | Check internet; increase `--timeout 60`; slow down with `--delay 0.5`; re-run (resume retries missing) |
| A page/menu is missing | Increase depth: `--max-depth 10`; add `--render`; start from that page with `--seed <url>`; check `manifest.json` → `discovered_from` |
| `--render` says Playwright not available | `pip install playwright && playwright install chromium` (optional — static mode still works) |
| Offline JS/menus don’t run | Serve via `offline_server.py` (not `file://`); ensure you used `--rewrite`; run `check_offline.py` |
| `404 Not in offline mirror (download it first)` when the site is downloaded | **Not a missing download — a wrong folder/`--host`.** The server now auto-detects the host folder; if it still 404s run `python tools/inspect_mirror.py` — it prints the host folders found and the exact `--host` to use. `--host` must match `mirror/<host>/` (e.g. `--host www.streak.tech`; `--host streak.tech` also works now) |
| Browser shows a file list instead of the site | That folder has no `index.html` (Page 1 was never downloaded, or `--host` points at `mirror/` instead of `mirror/www.streak.tech/`). Click into the host folder, or re-run config 2 |
| `ONLINE link not rewritten` in checker | Re-run Step 4 command with `--rewrite` (resume rewrites in place) |
| Port 8000 already in use | `python3 tools/offline_server.py --out mirror --host www.streak.tech --port 8080` |
| Cookies expired mid-download | Re-login, re-export, re-run same command (resume continues) |
| Want to start completely fresh | Delete `mirror/` folder, or add `--force` |

**Reading the manifest** (`mirror/manifest.json`): each entry has
`url`, `local_file`, `status` (200 = OK), `title`, `bytes`, `sha256`,
`discovered_from` (which page linked to it), `resumed_skip` (true =
reused from earlier run). Filter for `"error"` non-empty or
`status` ≠ 200 to find problems.

---

## 10. Safety & housekeeping

- 🔐 `cookies.txt` = login key. Keep it private, delete after downloading.
  Never commit/push `cookies.txt` or `mirror/` (already in `.gitignore` —
  still check `git status` before any push).
- Never share Kite password/PIN/cookies with any person or website,
  including anyone offering to “download it for you”.
- Download politely: keep `--delay` ≥ 0.2.
- Deadline is hard: **10 Dec 2026, 4:00 PM IST**. Finish Steps 2–8 before then.

---

## 11. Command cheat sheet

```bash
# Is offline working?  (exit 0 = yes; lists every broken/online link if not)
python tools/check_offline.py mirror
python tools/check_offline.py mirror-after-login
python tools/check_offline.py archive

# Only after-login data? 2b alone is enough; check what it captured:
python tools/download_after_login.py --report
python tools/download_after_login.py --report --out mirror-after-login

# Full download (login + JS + offline), start at dashboard:
python3 tools/download_streak.py https://www.streak.tech/dashboard \
  --out mirror --cookies cookies.txt --rewrite --max-depth 8 [--render]

# Public only:
python3 tools/download_streak.py https://www.streak.tech/ --out mirror --rewrite

# Forgot a page? Resume from Page 1 (same command again — only new pages):
python3 tools/download_streak.py https://www.streak.tech/dashboard \
  --out mirror --cookies cookies.txt --rewrite

# List all menu/submenu URLs without downloading:
python3 tools/download_streak.py https://www.streak.tech/dashboard \
  --only-seed --list-only --cookies cookies.txt

# Verify offline links, then run offline:
python3 tools/check_offline.py mirror
python3 tools/offline_server.py --out mirror --host www.streak.tech   # http://localhost:8000/
```

Related docs: [`OFFLINE.md`](OFFLINE.md) ·
[`LOGIN_AND_YOUR_DATA.md`](LOGIN_AND_YOUR_DATA.md) · [`README.md`](README.md)
