"""Cross-network intrusion detection dashboard.

    streamlit run dashboard/app.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st

from dashboard.ui import CSS

st.set_page_config(page_title="Cross-Network Intrusion Detection", page_icon=":material/shield:", layout="wide")
st.markdown(CSS, unsafe_allow_html=True)

V = Path(__file__).parent / "views"
pages = [st.Page(V / f"{f}.py", title=t, icon=f":material/{i}:", url_path=f, default=f == "overview") for f, t, i in [
    ("overview", "Overview", "home"), ("data", "Load data", "database"), ("train", "Train and test", "model_training"),
    ("detect", "Detect and explain", "policy"), ("live", "Live monitor", "monitoring"), ("results", "Results", "insights")]]
nav = st.navigation(pages)
with st.sidebar:
    st.caption("Cross-Network Intrusion Analysis  \nCS434 Data Science, MedTech")
nav.run()
