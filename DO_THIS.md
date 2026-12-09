# Do this — 2 clicks

**Deadline: 10 Dec 2026, 4:00 PM.** Two files, nothing else.

## Click 1 — `1 Fetch data (login + download)` ▶

1. If you are not signed in, a browser window opens: **you** log in with Kite
   (password → PIN/OTP) until **your own dashboard** appears.
2. Then that **same window stays open for you to use**. It does not click anything.
   **You** open every page you want: dashboard, My Strategies, a strategy, scanners,
   orders, positions, holdings, charts… whatever matters to you. New tabs are fine.
   Everything you open is recorded **as you go**, plus the files and data each page loads.
3. When you are done, **close the browser window**. That's how it knows to finish.
   (Ctrl+C in PyCharm also works. ENTER works too, if your window accepts typing.)

Every ~8 seconds it prints how much it has so far, so you can see it working:

```
[manual] watching… 3 page(s), 47 file(s) recorded so far
```

```
======================================================================
MANUAL FETCH -- you click, it records.
  1. A browser window opens on your dashboard.
  2. Click/open EVERY page you want (menus, strategies, scanners...).
  3. Come back to this PyCharm window and press ENTER to finish.
It never clicks anything for you. Ctrl+C also finishes.
======================================================================
[manual] PAGE  https://www.streak.tech/dashboard
          DATA https://core.streak.tech/get_user
          file https://www.streak.tech/_next/static/chunks/main-….js
```

Do it a second time if you want more pages — it adds to what you already have.

## Click 2 — `2 Check offline + open site` ▶

- It checks what you recorded, then opens it in your browser.
- `✗ 1 problem(s)` about a missing image is normal — the page still works.
- Ctrl+C / red square stops it.

---

## Typing it yourself

```bat
python tools\fetch.py
python tools\check.py --serve
```

If you would rather have the script open the pages on its own (you asked for
manual, so this is **not** the default):

```bat
python tools\fetch.py --auto
```

## If it stops

| Message | Do |
|---|---|
| `Playwright is not installed` | `pip install playwright` then `playwright install chromium` |
| `you are NOT signed in` | Run it again and finish the Kite login |
| `0 file(s) on disk` | You pressed ENTER before opening any page. Run it again and click some pages first |
| `✗ 1 problem(s)` | A missing image/icon. Harmless. `python tools\fetch.py` again if you want it |
| `npm`/`port busy` | `python tools\check.py --serve --port 8080` |

More detail: [README.md](README.md)
