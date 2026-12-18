from pathlib import Path

import streamlit as st

ASSETS = Path(__file__).parent / "assets"
st.set_page_config(page_title="Rowzy: see SQL move", page_icon=str(ASSETS / "icon.png"), layout="wide")
st.logo(str(ASSETS / "logo.svg"), size="large")

st.html("""<style>
.stMainBlockContainer { padding-top: 4rem; }
.stTextArea textarea { font-family: "Source Code Pro", Consolas, monospace; font-size: 0.9rem; line-height: 1.55; }
.stButton button { border: 0; box-shadow: inset 0 1px 0 #ffffff20, 0 3px 0 #100f1c, 0 6px 12px #0006;
  transition: transform .08s, box-shadow .08s; }
.stButton button:active { transform: translateY(3px); box-shadow: 0 1px 3px #0006; }
button[data-testid*="primary"], button[data-testid*="primary"] * { color: #1b1a2b !important; }
.stButton button[data-testid*="primary"] { box-shadow: inset 0 1px 0 #ffffff80, 0 3px 0 #7862c9, 0 6px 12px #0006; }
</style>""")

page = st.navigation([
    st.Page("learn_page.py", title="Learn SQL", icon=":material/school:", default=True),
    st.Page("analyze_page.py", title="Analyze a query", icon=":material/speed:", url_path="analyze"),
], position="top")

LANGUAGES = {"en": "English", "ta": "தமிழ்"}
with st.container(horizontal_alignment="right"):
    st.segmented_control("Language", list(LANGUAGES), format_func=LANGUAGES.get, default="en", required=True,
                         key="lang", label_visibility="collapsed")
page.run()
