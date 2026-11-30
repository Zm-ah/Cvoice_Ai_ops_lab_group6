"""View: Profile. Shows key numbers, a job menu and a summary."""

import streamlit as st

from cvoice_frontend import api_client
from cvoice_frontend.api_client import ApiError
from cvoice_frontend.components import kpi_cards
from cvoice_frontend.constants import SESSION_PROFILE_ID

profile_id = st.session_state.get(SESSION_PROFILE_ID)
if not profile_id:
    st.title("Profile")
    st.info("Upload a CV on the Upload page first.")
    st.stop()

try:
    profile = api_client.get_profile(profile_id)
except ApiError as exc:
    st.error(str(exc))
    st.stop()

st.title(profile["name"])
st.caption(profile["headline"])

kpi_cards(profile)

st.subheader("Summary")
st.write(profile["summary"])

st.subheader("Jobs")
job = st.selectbox(
    "Choose a job",
    profile["jobs"],
    format_func=lambda job: f"{job['title']}, {job['company']}",
)
end_year = job["end_year"] or "present"
st.write(f"**{job['start_year']} – {end_year}**")
st.write(job["description"])

st.subheader("Skills")
st.write(", ".join(profile["skills"]))
