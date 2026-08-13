"""
Investistan | Economic Calendar
ForexFactory-style layout: single-day table, date grouped, prev/today/next
navigation, compact filter popovers instead of a sidebar, live ticking
clock, per-row live/imminent highlighting, and a flash on newly posted
actuals.

Data source: Finnhub Economic Calendar API (free tier).
Run:   streamlit run app.py
Key:   set FINNHUB_API_KEY as an environment variable, or in
       .streamlit/secrets.toml as FINNHUB_API_KEY = "..."
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone

import streamlit as st
from streamlit_autorefresh import st_autorefresh

from finnhub_client import (
    MAJOR_CURRENCIES,
    fetch_and_normalize,
    get_api_key,
)

# --------------------------------------------------------------------------
# Page config + theme
# --------------------------------------------------------------------------
st.set_page_config(
    page_title="Investistan | Economic Calendar",
    page_icon="\U0001F4CA",
    layout="wide",
)

NAVY = "#0B1226"
NAVY_LIGHT = "#141F3D"
GOLD = "#C9A24B"
IVORY = "#F4EFE3"
RED = "#E6484B"
ORANGE = "#F2994A"
YELLOW = "#F2C94C"
MUTED = "#8C8A7E"
GREEN = "#4CAF7D"

CUSTOM_CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@500;600;700&family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap');

html, body, [class*="css"] {{ font-family: 'IBM Plex Sans', sans-serif; }}
.stApp {{
    background: radial-gradient(circle at top left, {NAVY_LIGHT} 0%, {NAVY} 55%);
    color: {IVORY};
}}
h1, h2, h3 {{ font-family: 'Cormorant Garamond', serif !important; color: {IVORY} !important; }}
.iv-wordmark {{
    font-family: 'IBM Plex Mono', monospace; font-size: 0.72rem; letter-spacing: 0.18em;
    text-transform: uppercase; color: {GOLD};
}}
.iv-title {{
    font-family: 'Cormorant Garamond', serif; font-weight: 700; font-size: 2rem;
    color: {IVORY}; margin-top: -6px;
}}
.iv-divider {{ border: none; border-top: 1px solid rgba(201,162,75,0.3); margin: 0.5rem 0 0.9rem 0; }}
.iv-datebar {{
    font-family: 'Cormorant Garamond', serif; font-size: 1.3rem; font-weight: 600;
    color: {IVORY}; text-align: center; padding-top: 4px;
}}
.iv-nextline {{
    font-family: 'IBM Plex Mono', monospace; font-size: 0.8rem; color: {GOLD};
    text-align: right; padding: 4px 4px 10px 4px;
}}
div[data-testid="stButton"] button {{
    background: rgba(201,162,75,0.08); border: 1px solid rgba(201,162,75,0.35); color: {IVORY};
}}
div[data-testid="stButton"] button:hover {{ border-color: {GOLD}; color: {GOLD}; }}
div[data-testid="stPopover"] button {{
    background: rgba(201,162,75,0.08); border: 1px solid rgba(201,162,75,0.35); color: {IVORY};
}}
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

# --------------------------------------------------------------------------
# Session state defaults
# --------------------------------------------------------------------------
st.session_state.setdefault("cal_date", date.today())
st.session_state.setdefault("impact_choice", ["High", "Medium", "Low"])
st.session_state.setdefault("currency_choice", list(MAJOR_CURRENCIES))
st.session_state.setdefault("search_text", "")
st.session_state.setdefault("tz_choice", "Pakistan (PKT, UTC+5)")
st.session_state.setdefault("refresh_label", "60 seconds")

REFRESH_MAP = {"30 seconds": 30, "60 seconds": 60, "2 minutes": 120, "5 minutes": 300}

# --------------------------------------------------------------------------
# API key check
# --------------------------------------------------------------------------
api_key = get_api_key()
if not api_key:
    st.markdown(
        "<div class='iv-wordmark'>INVESTISTAN</div><div class='iv-title'>Economic Calendar</div>",
        unsafe_allow_html=True,
    )
    st.warning(
        "No Finnhub API key found. Get a free key at "
        "[finnhub.io/register](https://finnhub.io/register) (no card needed), "
        "then either:\n\n"
        "- set an environment variable `FINNHUB_API_KEY=your_key`, or\n"
        "- create `.streamlit/secrets.toml` with `FINNHUB_API_KEY = \"your_key\"` "
        "(local), or add it under your app's **Settings \u2192 Secrets** if this "
        "is running on Streamlit Community Cloud\n\n"
        "and restart / reboot the app."
    )
    st.stop()

# --------------------------------------------------------------------------
# Header
# --------------------------------------------------------------------------
st.markdown(
    "<div class='iv-wordmark'>INVESTISTAN</div><div class='iv-title'>Economic Calendar</div>"
    "<hr class='iv-divider'/>",
    unsafe_allow_html=True,
)

# --------------------------------------------------------------------------
# Date navigation + filter/search popovers  (replaces the old sidebar)
# --------------------------------------------------------------------------
nav_cols = st.columns([0.5, 0.5, 2.2, 0.9, 4.4, 1.1, 1.1])

with nav_cols[0]:
    if st.button("\u25C4", use_container_width=True, key="prev_day"):
        st.session_state.cal_date -= timedelta(days=1)

with nav_cols[1]:
    if st.button("\u25BA", use_container_width=True, key="next_day"):
        st.session_state.cal_date += timedelta(days=1)

with nav_cols[2]:
    is_today = st.session_state.cal_date == date.today()
    d = st.session_state.cal_date
    label = f"Today: {d.strftime('%b')} {d.day}" if is_today \
        else f"{d.strftime('%a')}, {d.strftime('%b')} {d.day}, {d.year}"
    st.markdown(f"<div class='iv-datebar'>{label}</div>", unsafe_allow_html=True)

with nav_cols[3]:
    if not is_today:
        if st.button("Today", use_container_width=True, key="jump_today"):
            st.session_state.cal_date = date.today()

with nav_cols[5]:
    with st.popover("\U0001F50D Search", use_container_width=True):
        st.session_state.search_text = st.text_input(
            "Event name contains", value=st.session_state.search_text
        )

with nav_cols[6]:
    with st.popover("\u2691 Filter", use_container_width=True):
        st.session_state.impact_choice = st.multiselect(
            "Impact", ["High", "Medium", "Low"], default=st.session_state.impact_choice
        )
        st.session_state.currency_choice = st.multiselect(
            "Currency", MAJOR_CURRENCIES, default=st.session_state.currency_choice
        )
        st.session_state.tz_choice = st.radio(
            "Display time in",
            ["Pakistan (PKT, UTC+5)", "GMT (UTC)"],
            index=0 if st.session_state.tz_choice.startswith("Pakistan") else 1,
        )
        st.session_state.refresh_label = st.selectbox(
            "Auto-refresh data every",
            list(REFRESH_MAP.keys()),
            index=list(REFRESH_MAP.keys()).index(st.session_state.refresh_label),
        )
        if st.button("Refresh now", use_container_width=True):
            st.cache_data.clear()
            st.rerun()

tz_offset_hours = 5 if st.session_state.tz_choice.startswith("Pakistan") else 0

# Drives periodic Python-side re-fetch (catches newly posted actuals). The
# on-screen countdown/clock keep ticking every second independently via JS,
# so the page feels live between these refresh cycles too.
st_autorefresh(interval=REFRESH_MAP[st.session_state.refresh_label] * 1000, key="calendar_data_refresh")

# --------------------------------------------------------------------------
# Fetch + normalize (single selected day)
# --------------------------------------------------------------------------
sel_date = st.session_state.cal_date
try:
    events = fetch_and_normalize(sel_date.isoformat(), sel_date.isoformat(), api_key)
except Exception as exc:  # noqa: BLE001 - surfaced to the user directly
    st.error(
        "Couldn't load the calendar from Finnhub. If this is a 401/403, the "
        "key is either wrong or this endpoint isn't included on your plan "
        f"after all. Raw error: {exc}"
    )
    st.stop()

# Track newly-posted actuals across refresh cycles (session-local "flash").
if "prev_actuals" not in st.session_state:
    st.session_state.prev_actuals = {}
for e in events:
    prev = st.session_state.prev_actuals.get(e["id"])
    e["just_released"] = bool(e["actual"] is not None and prev is None)
    st.session_state.prev_actuals[e["id"]] = e["actual"]

filtered = [
    e for e in events
    if e["impact"] in st.session_state.impact_choice
    and e["currency"] in st.session_state.currency_choice
    and (st.session_state.search_text.lower() in e["event"].lower() if st.session_state.search_text else True)
]

# --------------------------------------------------------------------------
# Inline "next release" ticker (keeps the live-timer requirement, FF itself
# doesn't have this widget, it's layered in unobtrusively above the table)
# --------------------------------------------------------------------------
upcoming = [e for e in filtered if e["datetime"] and e["actual"] is None]
next_event = upcoming[0] if upcoming else None


def _events_payload(evts: list[dict]) -> str:
    payload = [
        {
            "id": e["id"],
            "iso": e["datetime"].isoformat(),
            "currency": e["currency"],
            "event": e["event"],
            "impact": e["impact"],
            "actual": "" if e["actual"] in (None, "") else str(e["actual"]),
            "forecast": "" if e["forecast"] in (None, "") else str(e["forecast"]),
            "previous": "" if e["previous"] in (None, "") else str(e["previous"]),
            "just_released": e["just_released"],
        }
        for e in evts
    ]
    return json.dumps(payload)


if next_event:
    NEXT_HTML = f"""
    <div style="font-family:'IBM Plex Mono',monospace; font-size:0.8rem; color:{GOLD};
         text-align:right; padding:2px 4px 8px 4px;">
      <span id="iv-next-label"></span>
    </div>
    <script>
    const nd = {_events_payload([next_event])}[0];
    const target = new Date(nd.iso);
    function tick() {{
        const now = new Date();
        let diff = Math.floor((target - now) / 1000);
        const el = document.getElementById('iv-next-label');
        let cd;
        if (diff <= 0 && diff > -120) {{ cd = '\u25CF LIVE NOW'; }}
        else {{
            const h = Math.floor(diff / 3600);
            const m = Math.floor((diff % 3600) / 60);
            const s = diff % 60;
            cd = (h > 0 ? h + 'h ' : '') + String(m).padStart(2,'0') + 'm ' + String(s).padStart(2,'0') + 's';
        }}
        el.innerHTML = 'Next: ' + nd.currency + ' \u2014 ' + nd.event + '&nbsp;&nbsp;in&nbsp;' + cd;
    }}
    setInterval(tick, 1000);
    tick();
    </script>
    """
    st.iframe(NEXT_HTML, height=34)

# --------------------------------------------------------------------------
# Calendar table (FF-style: colored impact square, live clock as the time
# column header, actual colored green/red vs. forecast)
# --------------------------------------------------------------------------
payload = _events_payload(filtered)
TABLE_HTML = f"""
<style>
  .iv-table-wrap {{ font-family:'IBM Plex Sans',sans-serif; color:{IVORY}; }}
  table.iv-cal {{ width:100%; border-collapse:collapse; font-size:0.86rem; }}
  table.iv-cal thead th {{
      text-align:left; font-family:'IBM Plex Mono',monospace; font-size:0.68rem;
      letter-spacing:0.08em; text-transform:uppercase; color:{GOLD};
      border-bottom:1px solid rgba(201,162,75,0.35); padding:8px 10px;
  }}
  table.iv-cal tbody td {{
      padding:8px 10px; border-bottom:1px solid rgba(244,239,227,0.07); vertical-align:middle;
  }}
  table.iv-cal tbody tr:hover {{ background:rgba(201,162,75,0.06); }}
  .iv-impact-sq {{ display:inline-block; width:10px; height:10px; border-radius:2px; }}
  .iv-time {{ font-family:'IBM Plex Mono',monospace; color:{IVORY}; white-space:nowrap; }}
  .iv-flash {{ animation: ivflash 2.5s ease-out 1; }}
  @keyframes ivflash {{
      0% {{ background-color: rgba(201,162,75,0.55); }}
      100% {{ background-color: transparent; }}
  }}
  .iv-imminent td:first-child {{ box-shadow: inset 3px 0 0 {ORANGE}; }}
  .iv-live td:first-child {{ box-shadow: inset 3px 0 0 {RED}; }}
</style>
<div class="iv-table-wrap">
<table class="iv-cal">
  <thead>
    <tr>
      <th style="width:9%"><span id="iv-clock-header">--:--</span></th>
      <th style="width:8%">Currency</th>
      <th style="width:6%">Impact</th>
      <th>Event</th>
      <th style="width:10%">Actual</th>
      <th style="width:10%">Forecast</th>
      <th style="width:10%">Previous</th>
    </tr>
  </thead>
  <tbody id="iv-cal-body"></tbody>
</table>
<div id="iv-empty" style="padding:20px; color:{MUTED}; font-style:italic;"></div>
</div>
<script>
const ivEvents = {payload};
const tzOffsetHours = {tz_offset_hours};
const impactColor = {{'High': '{RED}', 'Medium': '{ORANGE}', 'Low': '{YELLOW}'}};

function ivPad(n) {{ return n.toString().padStart(2, '0'); }}

function shiftedNow() {{
    const now = new Date();
    return new Date(now.getTime() + (tzOffsetHours*3600 - now.getTimezoneOffset()*60) * 1000);
}}

function fmt12h(dateObj) {{
    const shifted = new Date(dateObj.getTime() + (tzOffsetHours*3600 - dateObj.getTimezoneOffset()*60) * 1000);
    let h = shifted.getHours();
    const ampm = h >= 12 ? 'pm' : 'am';
    h = h % 12; if (h === 0) h = 12;
    return h + ':' + ivPad(shifted.getMinutes()) + ampm;
}}

function parseNum(v) {{
    if (!v) return null;
    const n = parseFloat(String(v).replace(/[^0-9.\\-]/g, ''));
    return isNaN(n) ? null : n;
}}

function actualColor(actual, forecast) {{
    const a = parseNum(actual), f = parseNum(forecast);
    if (a === null || f === null) return '{IVORY}';
    if (a > f) return '{GREEN}';
    if (a < f) return '{RED}';
    return '{IVORY}';
}}

function renderClockHeader() {{
    const el = document.getElementById('iv-clock-header');
    if (el) el.innerHTML = fmt12h(new Date());
}}

function renderTable() {{
    const body = document.getElementById('iv-cal-body');
    const emptyEl = document.getElementById('iv-empty');
    if (ivEvents.length === 0) {{
        body.innerHTML = '';
        emptyEl.innerHTML = 'No events match the current filters.';
        return;
    }}
    emptyEl.innerHTML = '';
    const now = new Date();
    body.innerHTML = ivEvents.map(function(e) {{
        const dt = new Date(e.iso);
        const diffSec = Math.floor((dt - now) / 1000);
        let rowClass = '';
        if (diffSec <= 0 && diffSec > -300) rowClass = 'iv-live';
        else if (diffSec > 0 && diffSec <= 900) rowClass = 'iv-imminent';
        const flashClass = e.just_released ? 'iv-flash' : '';
        const aColor = actualColor(e.actual, e.forecast);
        return '<tr class="' + rowClass + ' ' + flashClass + '">' +
            '<td class="iv-time">' + fmt12h(dt) + '</td>' +
            '<td>' + e.currency + '</td>' +
            '<td><span class="iv-impact-sq" style="background:' + impactColor[e.impact] + ';" title="' + e.impact + ' impact"></span></td>' +
            '<td>' + e.event + '</td>' +
            '<td style="color:' + aColor + '">' + (e.actual || '\u2014') + '</td>' +
            '<td>' + (e.forecast || '\u2014') + '</td>' +
            '<td>' + (e.previous || '\u2014') + '</td>' +
        '</tr>';
    }}).join('');
}}

renderClockHeader();
renderTable();
setInterval(function() {{ renderClockHeader(); renderTable(); }}, 1000);
</script>
"""

table_height = min(760, 90 + 38 * max(len(filtered), 1))
st.iframe(TABLE_HTML, height=table_height)

st.markdown(
    f"<div style='margin-top:14px; font-family:\"IBM Plex Mono\",monospace; font-size:0.72rem; "
    f"color:{MUTED};'>"
    f"<span style='color:{RED};'>&#9632;</span> High&nbsp;&nbsp;"
    f"<span style='color:{ORANGE};'>&#9632;</span> Medium&nbsp;&nbsp;"
    f"<span style='color:{YELLOW};'>&#9632;</span> Low&nbsp;&nbsp;|&nbsp;&nbsp;"
    f"orange left-edge = releasing within 15 min, red = releasing now.</div>",
    unsafe_allow_html=True,
)
