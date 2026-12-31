"""Local entry point: the live demo first, the read-only training dashboard second.

    streamlit run streamlit_app.py

`streamlit run dashboard/app.py` still works as before. The published web page is the
static browser version in web/ (GitHub Pages), not this app.
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

DASHBOARD = Path(__file__).resolve().parent / "dashboard"

st.navigation([
    st.Page(DASHBOARD / "pages" / "1_🎬_Demo.py", title="Live demo", icon="🎬", default=True),
    st.Page(DASHBOARD / "app.py", title="Training dashboard", icon="🧭"),
]).run()
