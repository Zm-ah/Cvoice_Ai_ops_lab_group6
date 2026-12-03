"""View: Profile. Shows key numbers, a job menu and a summary."""

import streamlit as st

from cvoice_frontend import api_client
from cvoice_frontend.api_client import ApiError
from cvoice_frontend.components import job_card, kpi_cards, skill_badges
from cvoice_frontend.constants import SESSION_PROFILE_ID

profile_id = st.session_state.get(SESSION_PROFILE_ID)
if not profile_id:
    st.title("Profile")
    st.info("Upload a CV on the Upload page first.")
    st.page_link("views/upload.py", label="Go to Upload", icon=":material/upload_file:")
    st.stop()

try:
    profile = api_client.get_profile(profile_id)
except ApiError as exc:
    st.error(str(exc))
    st.stop()

st.title(profile["name"])
st.markdown(f":primary[{profile['headline']}]")

kpi_cards(profile)

st.subheader("Summary")
st.write(profile["summary"])

st.subheader("Jobs")
if profile["jobs"]:
    job = st.selectbox(
        "Choose a job",
        profile["jobs"],
        format_func=lambda job: f"{job['title']}, {job['company']}",
    )
    job_card(job)
else:
    st.write("No jobs in the documents.")

st.subheader("Skills")
skill_badges(profile["skills"])
