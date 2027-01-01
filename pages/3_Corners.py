"""Corners: who turns corners into key passes.

Built by build_corners.py from Sofascore's pass and shot maps, in data/:
  corners_2026-27.csv        one row per corner
  corner_shots_2026-27.csv   shots and goals from corners, per club and match
  corner_second_2026-27.csv  assists from second balls
  fantrax_gw_2026-27.csv     season key passes, for the share that came from corners
"""
import csv
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="Corners", layout="wide")

ROOT = Path(__file__).resolve().parent.parent
HTML = ROOT / "corners.html"
GW = ROOT / "data" / "fantrax_gw_2026-27.csv"
FILES = {
    "CORNERS_CSV": ROOT / "data" / "corners_2026-27.csv",
    "CORNER_SHOTS_CSV": ROOT / "data" / "corner_shots_2026-27.csv",
    "CORNER_SECOND_CSV": ROOT / "data" / "corner_second_2026-27.csv",
}


@st.cache_data(show_spinner=False)
def page(stamp: tuple) -> str:
    """The page with its data inlined. `stamp` refreshes the cache when a file changes."""
    html = HTML.read_text(encoding="utf-8")
    texts = {slot: path.read_text(encoding="utf-8-sig").strip() for slot, path in FILES.items()}
    takers = {r["player"] for r in csv.DictReader(texts["CORNERS_CSV"].splitlines())}
    with open(GW, newline="", encoding="utf-8-sig") as fh:
        rows = [f"{r['Player']},{r['GW']},{r['KP']}" for r in csv.DictReader(fh) if r["Player"] in takers and float(r["KP"] or 0)]
    texts["KEYPASS_CSV"] = "\n".join(["player,gw,kp"] + rows)
    for slot, text in texts.items():
        html = html.replace("\n" + slot + "\n", "\n" + text.replace("</", "<\\/") + "\n", 1)
    return html


missing = [str(p.relative_to(ROOT)) for p in (*FILES.values(), GW) if not p.exists()]
if missing:
    st.error("Missing " + ", ".join(missing) + ": add it to show the corners page.")
else:
    stamp = tuple((p.name, p.stat().st_size, p.stat().st_mtime) for p in (HTML, GW, *FILES.values()))
    components.html(page(stamp), height=2600, scrolling=True)
