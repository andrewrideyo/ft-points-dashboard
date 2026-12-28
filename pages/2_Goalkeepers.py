"""Goalkeepers: who to stream next, and the shot volume vs shot quality chart.

Built from three files in data/:
  fantrax_gw_2026-27.csv   keeper points, one row per player per gameweek
  shots_faced_2026-27.csv  shots each team faced, one row per team per match (MarkStats)
  fixtures_2026-27.csv     the season's fixtures (openfootball)

After a gameweek, append its rows to the first two files and push.
"""
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="Goalkeepers", layout="wide")

ROOT = Path(__file__).resolve().parent.parent
HTML = ROOT / "goalkeepers.html"
FILES = {
    "KEEPERS_CSV": ROOT / "data" / "fantrax_gw_2026-27.csv",
    "SHOTS_CSV": ROOT / "data" / "shots_faced_2026-27.csv",
    "FIXTURES_CSV": ROOT / "data" / "fixtures_2026-27.csv",
}


@st.cache_data(show_spinner=False)
def page(stamp: tuple) -> str:
    """The page with its data inlined. `stamp` refreshes the cache when a file changes."""
    html = HTML.read_text(encoding="utf-8")
    for slot, path in FILES.items():
        text = path.read_text(encoding="utf-8-sig").strip()
        if slot == "KEEPERS_CSV":   # keepers only, so the page stays small
            head, *rows = text.splitlines()
            col = head.split(",").index("Pos")
            text = "\n".join([head] + [r for r in rows if r.split(",")[col] == "G"])
        html = html.replace(slot, text.replace("</", "<\\/"), 1)
    return html


missing = [str(p.relative_to(ROOT)) for p in FILES.values() if not p.exists()]
if missing:
    st.error("Missing " + ", ".join(missing) + ": add it to show the goalkeepers page.")
else:
    stamp = tuple((p.name, p.stat().st_size, p.stat().st_mtime) for p in (HTML, *FILES.values()))
    components.html(page(stamp), height=2500, scrolling=True)
