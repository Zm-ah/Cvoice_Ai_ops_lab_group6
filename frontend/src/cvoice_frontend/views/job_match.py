"""View: Job match. Paste a job ad and see how well the profile matches, with reasons."""

import streamlit as st

from cvoice_frontend import api_client
from cvoice_frontend.api_client import ApiError
from cvoice_frontend.components import skill_badges
from cvoice_frontend.constants import (
    JOB_AD_MAX_CHARS,
    MATCHING_SKILL_COLOR,
    MISSING_SKILL_COLOR,
    SESSION_PROFILE_ID,
)

st.title("Job match")

# Without a profile there is nothing to match, so stop drawing the page here
profile_id = st.session_state.get(SESSION_PROFILE_ID)
if not profile_id:
    st.info("Upload a CV on the Upload page first.")
    st.page_link("views/upload.py", label="Go to Upload", icon=":material/upload_file:")
    st.stop()

st.write("Paste a job ad to see how well the profile matches, and why.")

job_ad = st.text_area(
    "Job ad",
    height=250,
    max_chars=JOB_AD_MAX_CHARS,
    placeholder="Paste the job ad here...",
)

# The button is disabled until there is some text, so no empty request is sent
if st.button("Match", type="primary", disabled=not job_ad.strip()):
    try:
        with st.spinner("Comparing the profile with the job ad..."):
            result = api_client.match_job(profile_id, job_ad)
    except ApiError as exc:
        st.error(str(exc))
        st.stop()

    st.metric("Match score", f"{result['score']} / 100", border=True)
    st.progress(result["score"])

    st.subheader("Why")
    st.write(result["motivation"])

    matching, missing = st.columns(2)
    with matching:
        st.subheader("Matching skills")
        skill_badges(result["matching_skills"], color=MATCHING_SKILL_COLOR)
    with missing:
        st.subheader("Missing skills")
        skill_badges(result["missing_skills"], color=MISSING_SKILL_COLOR)
