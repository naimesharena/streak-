# START HERE — exactly what to do, step by step

*Written for your machine (Windows) and PyCharm. Total time: ~30 minutes.
Everything runs on **your computer** — your Kite login never leaves it.*

**Deadline: 10 December 2026, 4:00 PM IST.** After that the site, the login
and your data are gone forever.

---

## What you are making

Two folders that open like the real website, with no internet:

- `mirror\` — the whole public site + the logged-in app pages (config 2)
- `mirror-after-login\` — every page **you** clicked and recorded while
  logged in, with its JS/CSS/data (config 2b)

Both are navigated with one command (config 4) at `http://localhost:8000/`.

---

> ✅ **Dashboard data only? Read [`DO_THIS.md`](DO_THIS.md)** — the same 4 steps, no options.

## ⚡ If you only want the data INSIDE the dashboard (after login)

Then **skip Step 2 entirely** and do this:

| # | Run | Why |
|---|---|---|
| 1 | `1 Login and Save Token (FIRST)` | saves `token.json` |
| 2 | `2b Download After-Login Data (Manual Click)` | **this is the download** — click every dashboard page you need |
| 3 | `3 Check Offline Links` (config 3 / `check_all.py`) | proves every link works offline |
| 4 | `4 Run Offline Website (your download, auto)` | finds your folder by itself — no `--host`, no `mirror` needed |

You do **not** need `download_streak.py`, you do **not** need `mirror\`.
Config 2b saves the dashboard pages **and** the JavaScript/CSS/fonts/API JSON
they need, so the copy works offline on its own. Check what it captured:

```bat
python tools\download_after_login.py --report
```

Inside 2b, click all of these at least once so their data is recorded:
**Home, Positions, Orders, Holdings, Strategies (list + open one), Scanners
(list + open one), Watchlists, Scalper, Technicals, profile/settings menu.**

---

## Step 0 — One-time setup (do this once, now)

1. Open the project folder in PyCharm:
   `C:\Users\PC\Downloads\software\streak-new\streak-9-12-26`
2. If PyCharm asks to **trust the project**, click **Trust**.
3. Open the **Terminal** tab at the bottom and paste:

   ```bat
   pip install playwright
   playwright install chromium
   ```

   Wait until both finish (a few minutes, downloads ~150 MB browser).

> If `pip` is not recognised, use `python -m pip install playwright` and
> `python -m playwright install chromium`.

---

## Step 1 — Login and save `token.json`  (PyCharm config **1**)

1. Top-right dropdown in PyCharm → **`1 Login and Save Token (FIRST)`** → **▶ Run**.
2. A Chromium window opens at Streak. Click **Login with Kite** and log in
   **yourself** (password / PIN / OTP). *Nothing is typed into this project.*
3. Wait — you should see in the PyCharm console:

   ```
   ✓ Saved ...\token.json
   ✓ Saved ...\cookies.txt
   ```

4. Check it worked (Terminal tab):

   ```bat
   python tools\download_after_login.py --check-login
   ```

   You want: **`usable saved login: YES`**.
   - `NO` / `NOT FOUND` → run config 1 again and wait for that `✓ Saved` line.
   - Kite sessions expire — if you come back tomorrow, run config 1 again.

> Keep `token.json` private. It is your login key. It is already
> git-ignored, and you should delete it when you are finished.

---

## Step 2 — Download the whole website  (config **2**)

Top-right dropdown → **`2 Download Streak Website`** → **▶ Run**.

It crawls from the dashboard through every menu, dropdown, popup and
sub-page, saves the HTML **and** the JavaScript/CSS/images, and rewrites the
links so the copy works offline. Expect several minutes.

When it ends you'll see:

```
Done. This run: 400 downloaded, 0 skipped ...
```

> Re-running later is **safe and cheap**: it resumes and only fetches what is
> new or missing. That is how you catch a page you forgot.

**Only care about logged-in pages?** You can skip this step — config 2b
records the JS/CSS/data of the pages you open by itself. Config 2 is what
gets the *whole* public site automatically.

---

## Step 3 — Record what is behind the login  (config **2b**, manual)

This is the important one — your strategies, scanners, watchlists, holdings
and orders only exist after login.

1. Dropdown → **`2b Download After-Login Data (Manual Click)`** → **▶ Run**.
2. A browser opens already logged in, at your dashboard.
3. **Now click things yourself, like a normal user**, and give each page a
   second to load:
   - Home, Positions, Orders, Holdings
   - Strategies → Discover / My strategies / open a strategy
   - Scanners → the list / open a scanner
   - Watchlists, Scalper, Technicals, any settings, the profile menu
4. Watch the console — every page and every data file you touch is being
   recorded:

   ```
   [manual] recording page you opened: https://www.streak.tech/strategies
       [manual-record] API https://www.streak.tech/api/strategies (12,391 bytes)
       [manual-record] JS https://www.streak.tech/_next/static/chunks/main.js (...)
   ```

5. When you have opened everything you care about: press **Enter in the
   PyCharm console** (or close the browser). A fresh `token.json` is saved.

> **If it opens the marketing/login page instead of your dashboard:** your
> session expired. Either run config 1 again, or simply log in with Kite
> **inside that browser window** — recording starts after login.

---

## Step 4 — Check it actually works  (config **3**)

Dropdown → **`3 Check Offline Links`** → **▶ Run**. This is your proof.

```
✓ mirror               OK — 412 page(s), every link works offline
✓ mirror-after-login   OK — 18 page(s), every link works offline (shared files from mirror/ are allowed)
✓ archive              OK — 49 page(s), every link works offline
```

- Every `✓` = that folder works offline.
- `— not found (skipped)` = you didn't make that folder; harmless.
- `✗ N problem(s)` = it prints exactly which link is broken and what to run.
  Just **re-run config 2 or 2b** — it resumes and fixes what is missing.

Also want a file census? `python tools\download_after_login.py --report`

---

## Step 5 — Browse your offline copy  (config **4**)

Dropdown → **`4 Run Offline Website`** → **▶ Run**, then open
**http://localhost:8000/** in your browser.

- The server keeps running until you press the red ■ **Stop** button.
- Click menus, dropdowns, sub-pages, `?defaultType=equity` style links, and
  the pages you recorded in step 3.
- If your browser shows a file list instead of the site, the folder you
  downloaded doesn't have a page 1 — run `python tools\inspect_mirror.py`
  and it will tell you the exact `--host` to use.

**Sanity test (30 seconds):** page 1 looks styled → open a dropdown → click
2–3 links → press Back → open one after-login page.

---

## Optional — before the shutdown (5 minutes, recommended)

- **Help screenshots:** run config **`3b Fetch Help Images`**. It saves the
  ~30 screenshots/GIFs used by `archive\` and rebuilds it, so the archive has
  pictures even after the site dies.
- **Your Kite/Streak exports:** Streak has no bulk export, so for anything
  you must *reuse* later (not just read), take screenshots of each strategy's
  condition builder and each scanner's conditions. Recorded in 2b they are
  readable, but not re-importable.

---

## The daily loop (if you come back tomorrow)

```bat
python tools\download_streak.py https://www.streak.tech/dashboard --out mirror --token token.json --rewrite --max-depth 8
python tools\download_after_login.py https://www.streak.tech/dashboard --out mirror-after-login --token token.json --manual
python tools\check_all.py
```

Five minutes, picks up anything new or missed, re-downloads nothing twice.
Kite sessions expire overnight — if `--check-login` says NO, run config 1 first.

---

## What each file is for (so the folder stops feeling mysterious)

| File | What it does | You run it? |
|---|---|---|
| `tools\login_and_save.py` | Opens a browser, you log in, saves `token.json` + `cookies.txt` | config **1** |
| `tools\download_streak.py` | Crawls the whole site (menus → sub-pages), saves HTML+JS+CSS, rewrites links | config **2** |
| `tools\download_after_login.py` | Records the logged-in pages **you** click + their data; `--report` shows what it captured | config **2b** |
| `tools\check_offline.py` / `check_all.py` | Proves every link resolves offline | config **3** |
| `tools\offline_server.py` | Serves the copy so it behaves like a website (JS modules need this) | config **4** |
| `tools\inspect_mirror.py` | Diagnoses "404 / empty / wrong folder" questions | when confused |
| `tools\fetch_archive_images.py` | Saves the help-page screenshots into `archive\` | config **3b** |
| `tools\build_archive.py` | Rebuilds `archive\` from the source text | automatic |
| `archive\` | Ready-made offline site (49 pages) — open `archive\index.html` | no |

---

## Rules that keep you safe

- **Never** share Kite password, PIN, `token.json` or `cookies.txt` — not with
  any person, website, or "download service".
- Delete `token.json` / `cookies.txt` after the deadline.
- Use the offline server for browsing, not double-clicking HTML files —
  browsers block JavaScript on `file://` pages, and this site needs JS.

---

## If something goes wrong

| Symptom | Do this |
|---|---|
| `Playwright is not installed` | Step 0 terminal commands |
| console garbled / `UnicodeEncodeError` | update the project (fixed); use `python` not `py` |
| `--check-login` says NO | run config 1 again; wait for `✓ Saved` |
| 2b shows the marketing page | session expired → log in inside that window |
| downloader crashes on a link | update the project; it now prints a warning and keeps going |
| Browser shows a folder list (`beta.streak.tech/`, `www.streak.tech/`) | Update the project — `/` now serves www.streak.tech directly and other hosts stay at `/<host>/`. Old code stopped at the folder list |
| `404 Not in offline mirror` | `python tools\inspect_mirror.py` |
| offline site looks unstyled | run config 2 (CSS/JS) or rerun 2b slowly; then config 3 |
| port 8000 busy | `python tools\offline_server.py --out mirror --also mirror-after-login --host www.streak.tech --port 8080` |
| a page you need is missing | open it in 2b, or re-run config 2 (resume) |

More detail: `GUIDE.md` (full manual), `OFFLINE.md` (offline mechanics),
`LOGIN_AND_YOUR_DATA.md` (your data + login).
