# DO THIS — dashboard data, offline, step by step

*Plain words. PyCharm. 15 minutes. Deadline: 10 Dec 2026, 4:00 PM.*

---

## The 4 clicks (in this order)

| # | PyCharm dropdown → ▶ Run | What it does |
|---|---|---|
| 1 | `1 Login and Save Token (FIRST)` | Opens a browser → **you** log in with Kite → saves `token.json` |
| 2 | `2b Download After-Login Data (Manual Click)` | **This is the download.** A browser opens → **you click** the dashboard pages → it records them + their data |
| 3 | `3 Check Offline Links` | Tells you ✓ or ✗ for everything you downloaded |
| 4 | `4 Run Offline Website (your download, auto)` | Starts the site at `http://localhost:8000/` → **view it** |

Do **not** run `2 Download Streak Website`. That one is for the public
website. You don't need it.

---

## Step 1 — Login

Run **`1 Login and Save Token (FIRST)`**. In the window that opens, click
**Login with Kite**, type your password/PIN/OTP there.

Wait for this in the PyCharm console:

```
✓ Saved ...\token.json
```


```bat
python tools\download_after_login.py --check-login
```

Must say **`usable saved login: YES`**. If it says NO → run config 1 again.

---

## Step 2 — Record the dashboard (this is the manual part)

Run **`2b Download After-Login Data (Manual Click)`**.

A browser opens already logged in. **Nothing happens by itself** — it only
records what you click. So click these, one at a time, and give each page
2–3 seconds:

- **Home**
- **Positions**
- **Orders**
- **Holdings**
- **Strategies** → the list, then open **one** strategy
- **Scanners** → the list, then open **one** scanner
- **Watchlists**
- **Scalper**
- **Technicals**
- the **profile/settings** menu

While you click you'll see lines like this — that's it working:

```
[manual] recording page you opened: https://www.streak.tech/my-strategies
    [manual-record] API https://www.streak.tech/api/strategies (12,391 bytes)
```

**When you have opened everything you need:** go to the PyCharm console and
press **Enter**. That stops it and saves the data.

> If it opens the marketing/login page instead of your dashboard: the
> session expired. Just log in with Kite **inside that same window** —
> recording starts after login.

---

## Step 3 — Check it worked (the "is it offline?" answer)

Run **`3 Check Offline Links`**. You want:

```
✓ mirror-after-login   OK — 12 page(s), every link works offline
```

- **✓** = that folder works offline. Done.
- **✗** = it prints which link is broken; run **2b** again (it adds what's
  missing, nothing is duplicated).
- `not found (skipped)` = you never made that folder; harmless.

Want to know *what* got saved (pages, JS, CSS, images, your data)?

```bat
python tools\download_after_login.py --report
```

You want **pages > 0** and **API / JSON data > 0**. If API/JSON is 0, you
opened pages but their data didn't load — open them again slowly in 2b.

---

## Step 4 — View it offline

Run **`4 Run Offline Website (your download, auto)`** — it needs no
arguments; it finds your folder itself.

Then open in your browser:

**http://localhost:8000/**

Click around: menus, a strategy, a scanner, the pages you recorded.

- Stop the server with the red ■ button in PyCharm.
- **Don't double-click the HTML files** — the site needs JavaScript, and
  browsers block that on `file://` pages. Always use config 4.

---

## How to know it's really offline (the honest test)

1. Run config **4**.
2. Open `http://localhost:8000/` and click 3–4 pages — they must open.
3. Now **turn off Wi-Fi**.
4. Refresh / click more pages. They still open → **it's offline**.
5. Turn Wi-Fi back on.

That is the only proof that matters. Config 3 proves the links, this proves
the real thing.

---

## What "dashboard inside" actually gets saved

| Saved | Example | Why it matters |
|---|---|---|
| Page HTML | `dashboard/index.html` | the page itself |
| JavaScript + CSS | `_next/static/…` | without these the app shows a blank box |
| Your data (JSON) | `/api/strategies`, orders, holdings | **your** strategies, conditions, scanners |
| Fonts, images | `.woff2`, `.png` | so it looks normal |

So yes — it saves **the bundle of files** each page needs, not just text.

**One limit:** you can *read* your strategies and scanner conditions
offline, but you cannot re-import them into another platform. If you may
reuse them, take screenshots of each condition builder too.

---

## Coming back another day

Kite sessions expire overnight. So:

```bat
python tools\download_after_login.py --check-login
```
- `YES` → run **2b** again, click anything new, Enter.
- `NO` → run **1** first, then **2b**.

Nothing is downloaded twice; it adds only what's new.

---

## If something looks wrong

| You see | Meaning | Do |
|---|---|---|
| `token.json not found` | config 1 didn't run/finish | run config **1**, wait for `✓ Saved` |
| Opens the login/marketing page | session expired | log in inside the 2b window |
| Console garbled (boxes/`UnicodeEncode`) | old version | update the project files |
| A folder list (`beta.streak.tech/`, `www.streak.tech/`) | old version | update, then run config 4 again |
| `404 Not in offline mirror` | wrong folder | `python tools\inspect_mirror.py` |
| Pages unstyled / blank | JS+CSS not saved | re-run 2b, open pages slowly |
| `port 8000 already in use` | another server running | `python tools\offline_server.py --port 8080` |

---

## The one-line summary

**1 → 2b (click your pages) → 3 (✓) → 4 (open localhost:8000).**
That's it. `download_streak.py` (config 2) is not part of your workflow.
