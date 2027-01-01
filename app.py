import re
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

import season_data

st.set_page_config(page_title="Minute-by-minute Fantrax points", layout="wide")

HERE = Path(__file__).parent
DATA = HERE / "data"


def replace_csv(html: str, block_id: str, csv_text: str) -> str:
    """Swap the CSV inside <script type="text/csv" id="data-...">."""
    pattern = re.compile(r'(<script type="text/csv" id="%s">\n)(.*?)(</script>)' % re.escape(block_id), re.S)
    return pattern.sub(lambda m: m.group(1) + csv_text.replace("</", "<\\/") + m.group(3), html, count=1)


@st.cache_data(show_spinner="Loading the season…")
def page(season: str, stamp: tuple) -> str:
    """The dashboard with one season's data. `stamp` (file names, sizes and times) makes
    the cache refresh when a new or updated file arrives."""
    html = (HERE / "dashboard.html").read_text(encoding="utf-8").replace("{{SEASON}}", season_data.label(season))
    for block, text in season_data.build(season).items():
        html = replace_csv(html, block, text)
    return html


seasons = season_data.seasons()
season = st.radio("Season", seasons, index=0, format_func=season_data.label, horizontal=True)
stamp = tuple(sorted((p.name, p.stat().st_size, p.stat().st_mtime) for p in [*DATA.glob("*.csv"), HERE / "dashboard.html"]))
components.html(page(season, stamp), height=3200, scrolling=True)
