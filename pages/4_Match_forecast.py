"""Match forecast: expected game states for the next five gameweeks, and player projections.

Data comes from build_forecast.py: data/forecast_matches.csv and data/forecast_players.csv.
"""
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="Match forecast", layout="wide")

ROOT = Path(__file__).resolve().parent.parent
HTML = ROOT / "forecast.html"
FILES = {"MATCHES_CSV": ROOT / "data" / "forecast_matches.csv", "PLAYERS_CSV": ROOT / "data" / "forecast_players.csv"}


@st.cache_data(show_spinner=False)
def page(stamp: tuple) -> str:
    """The page with its data inlined. `stamp` refreshes the cache when a file changes."""
    html = HTML.read_text(encoding="utf-8")
    for slot, path in FILES.items():
        html = html.replace("\n" + slot + "\n", "\n" + path.read_text(encoding="utf-8-sig").strip().replace("</", "<\\/") + "\n", 1)
    return html


missing = [str(p.relative_to(ROOT)) for p in FILES.values() if not p.exists()]
if missing:
    st.error("Missing " + ", ".join(missing) + ": run build_forecast.py to show this page.")
else:
    stamp = tuple((p.name, p.stat().st_size, p.stat().st_mtime) for p in (HTML, *FILES.values()))
    components.html(page(stamp), height=3300, scrolling=True)
