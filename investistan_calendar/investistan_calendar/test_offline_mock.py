"""
Offline smoke test - runs the app against mocked Finnhub data so you can
verify rendering, filters, and layout without spending API calls or
needing network access. Run: python test_offline_mock.py
"""

import os
import sys
from datetime import datetime, timedelta, timezone
from unittest.mock import patch, MagicMock

os.environ["FINNHUB_API_KEY"] = "test_key_123"

sys.path.insert(0, os.path.dirname(__file__))

now = datetime.now(timezone.utc)


def fake_events(*args, **kwargs):
    return {
        "economicCalendar": [
            {
                "time": (now + timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M:%S"),
                "country": "US",
                "event": "Non-Farm Payrolls",
                "actual": None,
                "estimate": "180K",
                "prev": "175K",
                "impact": "high",
            },
            {
                "time": (now - timedelta(minutes=10)).strftime("%Y-%m-%d %H:%M:%S"),
                "country": "GB",
                "event": "BOE Rate Decision",
                "actual": "4.25%",
                "estimate": "4.25%",
                "prev": "4.50%",
                "impact": "high",
            },
            {
                "time": (now + timedelta(hours=3)).strftime("%Y-%m-%d %H:%M:%S"),
                "country": "JP",
                "event": "Tankan Manufacturing Index",
                "actual": None,
                "estimate": "5",
                "prev": "3",
                "impact": "medium",
            },
            {
                "time": (now + timedelta(hours=1)).strftime("%Y-%m-%d %H:%M:%S"),
                "country": "PK",
                "event": "SBP Policy Rate",
                "actual": None,
                "estimate": None,
                "prev": "11.00%",
                "impact": "low",
            },
        ]
    }


mock_resp = MagicMock()
mock_resp.json.return_value = fake_events()
mock_resp.raise_for_status.return_value = None

with patch("finnhub_client.requests.get", return_value=mock_resp):
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file("app.py")
    at.run(timeout=30)
    print("Initial exceptions:", list(at.exception))
    for e in at.exception:
        print("----EXC----")
        print(e)

    # Click "next day" nav button and re-run to confirm the button path works.
    nav_buttons = [b for b in at.button if b.label in ("\u25C4", "\u25BA")]
    print("Nav buttons found:", [b.label for b in nav_buttons])
    if len(nav_buttons) >= 2:
        nav_buttons[1].click().run(timeout=30)
    print("After next-day click exceptions:", list(at.exception))
