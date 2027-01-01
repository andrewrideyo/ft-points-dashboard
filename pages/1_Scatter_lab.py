"""Fantrax scatter lab: a build-your-own scatter and eight ready-made charts of per-start and per-90 Fantrax
numbers, built from data/fantrax_gw_2026-27.csv (one row per player per
gameweek, exported from The Draft Society scouting app's By Gameweek page).

To add a gameweek, append its rows to that CSV (same columns) and push.
"""
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="Fantrax scatter lab", layout="wide")

ROOT = Path(__file__).resolve().parent.parent
CSV = ROOT / "data" / "fantrax_gw_2026-27.csv"
HTML = ROOT / "scatter_lab.html"
PLACEHOLDER = "PLACEHOLDER"


@st.cache_data(show_spinner=False)
def page(stamp: tuple) -> str:
    """The scatter lab with the CSV inlined. `stamp` refreshes the cache when
    the CSV or the page changes."""
    html = HTML.read_text(encoding="utf-8")
    csv_text = CSV.read_text(encoding="utf-8-sig").strip().replace("</", "<\\/")
    return html.replace(PLACEHOLDER, csv_text, 1)


if not CSV.exists():
    st.error(f"Missing {CSV.relative_to(ROOT)}: add the per-gameweek Fantrax CSV to show the scatter lab.")
else:
    stamp = tuple((p.name, p.stat().st_size, p.stat().st_mtime) for p in (CSV, HTML))
    components.html(page(stamp), height=5000, scrolling=True)
