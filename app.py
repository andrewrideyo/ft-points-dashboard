import streamlit as st
import streamlit.components.v1 as components
st.set_page_config(page_title='FT Points', layout='wide')
from pathlib import Path
html = (Path(__file__).parent / "dashboard.html").read_text(encoding="utf-8")
components.html(html, height=2400, scrolling=True)
