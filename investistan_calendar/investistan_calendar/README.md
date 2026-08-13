# Investistan | Economic Calendar

A ForexFactory-style live economic calendar, built as a Streamlit app in the
Investistan navy/gold theme. Single-day view with prev/today/next
navigation, impact color coding, live countdown, and actual vs. forecast
vs. previous — refreshing on its own so newly posted figures show up
without you touching the page.

Data comes from **Finnhub's Economic Calendar API**, not from ForexFactory
itself (FF has no public API).

## Why Finnhub and not FMP

The first build used Financial Modeling Prep. Turned out FMP's free tier
doesn't include the economic-calendar endpoint specifically — it 402'd
requesting payment, even though FMP's general "250 free calls/day" headline
made it look covered. That was on me, I said it'd work without checking that
specific endpoint's tier requirement.

Finnhub's free key is the replacement — several independent Finnhub API
wrapper libraries list the economic-calendar endpoint as included in the
free tier (unlike a few Finnhub endpoints they explicitly mark
`[Premium]`), which is a good sign, but I still couldn't make a live test
call to confirm it myself (same sandbox network restriction as before). So
this is my best-evidence guess, not a guarantee — test it with a real key
before relying on it, and if Finnhub also turns out to gate this endpoint,
`fmp_client.py` is still in this folder, untouched, ready to go if you
decide to just pay FMP's ~$22+/mo instead.

## Get your free Finnhub key

1. https://finnhub.io/register — free, no credit card
2. Your API key appears immediately in the dashboard after signup
3. Paste it into `.streamlit/secrets.toml` (replacing the placeholder) for
   local use, and into Streamlit Cloud's Secrets box for the deployed app
   — see below for both

## Layout

Mirrors ForexFactory's calendar structure directly, kept in the Investistan
navy/gold palette rather than FF's own colors:

- Single-day view with `◄` / `►` navigation and a "Today" jump button —
  no big always-open sidebar full of filters
- Search and Filter tucked into small popovers (click to open, closed by
  default), where FF puts its "Search Events" / "Filter" controls
- Table columns: **Time | Currency | Impact | Event | Actual | Forecast |
  Previous** — Impact is a small colored square (yellow/orange/red) instead
  of a text badge, and the Time column header shows the live clock instead
  of the word "Time", both matching FF's actual behavior
- Actual value turns green/red if it beat or missed forecast
- A slim "Next: … in Xh Xm Xs" ticker sits above the table — this isn't a
  FF feature, kept because a live countdown was part of the original ask;
  say the word if you'd rather drop it for an exact FF match
- Auto-refresh of the underlying data (configurable in the Filter popover:
  30s / 60s / 2min / 5min)
- A one-time gold flash on any row where the actual value just went from
  empty to populated

Left out on purpose: FF's Alerts / Detail / Graph icon columns don't map to
anything functional here (no user accounts for alerts, no article content,
no historical chart data pulled) — say the word if you want any of those
wired up for real.

## Run it locally

Drop your free Finnhub key into `.streamlit/secrets.toml` (replace the
placeholder line), then:

```
pip install -r requirements.txt
streamlit run app.py
```

## ⚠️ About your API key

`.streamlit/secrets.toml` is listed in `.gitignore`, so **GitHub Desktop
and `git push` will not upload it** — tested this directly
(`git add -A` correctly skips it).

Two things to not do:
- Don't remove `.streamlit/secrets.toml` from `.gitignore`.
- Don't drag-and-drop that specific file into GitHub's web "Add file" uploader
  (that bypasses git entirely and would publish the key). Stick to GitHub
  Desktop / `git push` for this repo and you're fine.

If a key ever does leak, regenerate it from your Finnhub dashboard — old
key stops working, no other cleanup needed.

## Deploy: GitHub → Streamlit Community Cloud

**1. Push to GitHub** (GitHub Desktop):
   - File → Add Local Folder → select this folder
   - Publish repository (public or private, either works for Streamlit Cloud)
   - Commit and push — `secrets.toml` won't appear in the commit, that's expected

**2. Deploy on Streamlit Community Cloud:**
   - Go to https://share.streamlit.io → sign in with GitHub → "New app"
   - Pick this repo, branch `main`, main file path `app.py`
   - Click "Advanced settings" **before** deploying, and in the **Secrets**
     box, paste **only** this one line, nothing else before or after it:
     ```
     FINNHUB_API_KEY = "your_key_here"
     ```
   - Click Deploy. First build takes ~1-2 minutes.

**If the app's already deployed** and just needs the key added or fixed:
open it → **Manage app** (bottom-right) → **⋮** → **Settings** → **Secrets**
tab → paste the single line above → **Save**. Reboots automatically in
under a minute. The Secrets box only wants the `KEY = "value"` line — pasting
extra text (like a comment or note) alongside it breaks the TOML parser.

## Things to verify on your first real run

Built and tested against Streamlit's app-testing harness with mocked
Finnhub-shaped data (see `test_offline_mock.py`), including clicking the
day-navigation buttons — but again, no live call to finnhub.io from this
sandbox. First time you run it for real with a genuine key, check:

- **Does the endpoint actually return data on the free tier**, or 401/403
  like FMP did — the app will show a clear error either way, it won't fail
  silently
- **Timezone**: `DATA_TZ` in `finnhub_client.py` assumes UTC timestamps. If
  times don't match ForexFactory side by side, flip the assumption in
  `_parse_dt`
- **Field names**: `normalize_event()` reads several possible key spellings
  defensively, but if a column shows up blank that shouldn't be, print one
  raw record (`fetch_economic_calendar_raw(...)`) and send it over and I'll
  adjust the `pick(...)` calls to match exactly

## Offline test

`test_offline_mock.py` runs the whole app against fake event data (no
network, no API key needed) so you can sanity-check layout and filters:
```
python test_offline_mock.py
```

## Files

- `app.py` — the Streamlit app (theme, nav, popovers, live table)
- `finnhub_client.py` — active data client: Finnhub API, caching, normalization
- `fmp_client.py` — kept but unused; the original FMP client, ready to swap
  back in if you ever upgrade to a paid FMP plan instead
- `requirements.txt` — dependencies
- `.streamlit/config.toml` — native Streamlit theme (navy/gold)
- `.streamlit/secrets.toml` — your key goes here, local only, git-ignored
- `.streamlit/secrets.toml.example` — template for anyone else setting this up
- `test_offline_mock.py` — offline smoke test with fake data

## Notes on "real-time"

Finnhub's free tier is polling-based, not push/websocket, so "real-time"
here means: the clock and countdown tick every second in your browser, and
the app re-fetches from Finnhub on the interval you choose in the Filter
popover (30s by default option available). A release won't show its actual
value the literal instant it prints — it'll show up on the next refresh
cycle, so worst case lag is close to your refresh interval.
