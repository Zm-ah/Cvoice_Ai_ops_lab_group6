"""Entry point. Sets up navigation between the views."""

import streamlit as st

from cvoice_frontend.components import active_profile_sidebar
from cvoice_frontend.constants import APP_NAME, LOGO_PATH

# Centered, so lines of text do not get too long to read on a wide screen
st.set_page_config(page_title=APP_NAME, page_icon=":material/forum:", layout="centered")
st.logo(LOGO_PATH, size="large")

pages = [
    st.Page("views/upload.py", title="Upload", icon=":material/upload_file:"),
    st.Page("views/profile.py", title="Profile", icon=":material/person:"),
    st.Page("views/chat.py", title="Chat", icon=":material/chat:"),
    st.Page("views/voice.py", title="Voice", icon=":material/mic:"),
    st.Page("views/job_match.py", title="Job match", icon=":material/work:"),
]

page = st.navigation(pages)
# Drawn here, before the page runs, so it shows on every page
active_profile_sidebar()
page.run()
