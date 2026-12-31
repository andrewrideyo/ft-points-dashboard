import re
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

import expected_data
import minute_data

st.set_page_config(page_title="Minute-by-minute Fantrax points", layout="wide")

HERE = Path(__file__).parent
DATA = HERE / "data"   # minute_breakdown_GWxx_5min.csv files, one per gameweek


def replace_csv(html: str, block_id: str, csv_text: str) -> str:
    """Swap the CSV inside <script type="text/csv" id="data-...">."""
    pattern = re.compile(r'(<script type="text/csv" id="%s">\n)(.*?)(</script>)' % re.escape(block_id), re.S)
    return pattern.sub(lambda m: m.group(1) + csv_text + m.group(3), html, count=1)


@st.cache_data(show_spinner=False)
def page(stamp: tuple) -> str:
    """The dashboard with every gameweek in data/. `stamp` (file names, sizes and
    times) makes the cache refresh when a new or updated file arrives."""
    html = (HERE / "dashboard.html").read_text(encoding="utf-8")
    files = minute_data.breakdown_files(str(DATA))
    if not files:
        return html   # no data folder yet: show the data already in the page
    apps, evs = minute_data.build(files)
    html = replace_csv(html, "data-appearances", minute_data.to_csv(apps, minute_data.APPEARANCE_FIELDS))
    html = replace_csv(html, "data-events", minute_data.to_csv(evs, minute_data.EVENT_FIELDS))
    states = sorted(DATA.glob("game_states_*.csv"))   # MarkStats game states, whole season
    if states:
        html = replace_csv(html, "data-states", states[-1].read_text(encoding="utf-8"))
    latest = lambda pattern: (sorted(DATA.glob(pattern)) or [None])[-1]
    shots, xa = expected_data.build(apps, latest("shots_20*.csv"), latest("fantrax_gw_*.csv"))
    html = replace_csv(html, "data-shots", minute_data.to_csv(shots, expected_data.SHOT_FIELDS))
    html = replace_csv(html, "data-teamshots", minute_data.to_csv(expected_data.team_shots(latest("shots_20*.csv")), expected_data.TEAM_SHOT_FIELDS))
    html = replace_csv(html, "data-xa", minute_data.to_csv(xa, expected_data.XA_FIELDS))
    return html


stamp = tuple(sorted((p.name, p.stat().st_size, p.stat().st_mtime) for p in DATA.glob("*.csv"))) if DATA.exists() else ()
components.html(page(stamp), height=3200, scrolling=True)
