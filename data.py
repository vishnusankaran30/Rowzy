import streamlit as st

import flow
import sandbox


@st.cache_resource(show_spinner="Preparing the sample database")
def sample_database() -> bytes:
    """60,000 orders, to measure speed."""
    return sandbox.build()


@st.cache_resource(show_spinner=False)
def tiny_database() -> bytes:
    """10 orders, small enough to watch each row."""
    return flow.build()
