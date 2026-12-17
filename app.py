import streamlit as st
import streamlit.components.v1 as components
st.set_page_config(page_title='FT Points', layout='wide')
html = open('dashboard.html', encoding='utf-8').read()
components.html(html, height=2400, scrolling=True)
