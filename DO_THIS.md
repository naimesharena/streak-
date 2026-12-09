# Do this — 2 clicks

**Deadline: 10 Dec 2026, 4:00 PM.** Two files, nothing else.

## Click 1 — `1 Fetch data (login + download)` ▶

- Login good? → it fetches straight away.
- No login / expired? → a window opens, **you** sign in with Kite, it saves your login, then fetches.
- **Sign in completely.** The window is only "done" when you land back on your own
  dashboard showing your name/menu. It will not move on while you are on a Kite,
  PIN, OTP or "Login with Kite" screen.
- If it still says `you are NOT signed in`: it has now stopped and saved **nothing**
  (instead of the public home page). Run it again and finish the Kite login.
- It fetches the dashboard **and every known page** (orders, positions, holdings,
  strategies, scanners, alerts…), plus all the JavaScript/CSS/images they need.
- It updates what is already there. Run it as often as you like.

At the end it prints:

```
[login] ✓ signed in -- https://www.streak.tech/dashboard is your real page
[data] you are signed in -- asking 19 data endpoints
✓ Your account data is in there: 19 API answer(s).
What was downloaded: mirror-after-login/what-was-downloaded.html
```

**`N` must not be 0.** If it says `⚠ NO account data`, you were not signed in — run it again and log in.
Open `what-was-downloaded.html` to see the exact list (pages / your data / JS / CSS / images).

## Click 2 — `2 Check offline + open site` ▶

- It checks every link, then opens your offline site in the browser.
- `✓ OK — every link … works offline` = done.
- Ctrl+C / red square stops the site.

---

## Typing it yourself

```bat
python tools\fetch.py
python tools\check.py --serve
```

Other names you might see in old notes, and what they are now:

| Old thing | Now |
|---|---|
| `download_streak.py` | `tools/fetch.py` |
| `download_after_login.py` | `tools/fetch.py --manual` (you click the pages) |
| `login_and_save.py` | built into `tools/fetch.py` |
| `check_offline.py` | `tools/check.py` |
| `offline_server.py` | `tools/check.py --serve` |
| `fetch_archive_images.py` | `tools/fetch.py --archive` |

## If it stops

| Message | Do |
|---|---|
| `Playwright not installed` | `pip install playwright` then `playwright install chromium` |
| `NOT signed in` after `[auto]` | your login expired mid-run → run `python tools\fetch.py` again, log in when the window opens |
| `[archive] the image host is not responding` | optional help screenshots only — your data is already saved; retry later with `python tools\fetch.py --archive` |
| `your saved login has expired` | `python tools\fetch.py` and log in again |
| `✗ N problem(s)` | `python tools\fetch.py` again (only gets what is missing) |
| `folder not found: mirror-after-login` | you have not fetched yet → click 1 |

More detail: [README.md](README.md)
