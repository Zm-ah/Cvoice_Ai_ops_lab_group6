"""View: Job match. Paste a job ad and see how well the profile matches, with reasons."""

import streamlit as st

from cvoice_frontend import api_client
from cvoice_frontend.api_client import ApiError
from cvoice_frontend.components import skill_badges
from cvoice_frontend.constants import (
    EXAMPLE_JOB_ADS,
    JOB_AD_MAX_CHARS,
    MATCHING_SKILL_COLOR,
    MISSING_SKILL_COLOR,
    SESSION_JOB_AD,
    SESSION_PROFILE_ID,
    SESSION_PROFILE_NAME,
)


def use_example(text: str) -> None:
    """Put an example ad in the text box. Runs when an example button is clicked."""
    st.session_state[SESSION_JOB_AD] = text


st.title("Job match")

# Without a profile there is nothing to match, so stop drawing the page here
profile_id = st.session_state.get(SESSION_PROFILE_ID)
if not profile_id:
    st.info("Upload a CV on the Upload page first.")
    st.page_link("views/upload.py", label="Go to Upload", icon=":material/upload_file:")
    st.stop()

profile_name = st.session_state.get(SESSION_PROFILE_NAME) or "the active profile"
st.write(f"Paste a job ad to see how well **{profile_name}** matches, and why.")

# One button per example. Clicking one fills the text box below.
st.caption("No ad at hand? Try an example:")
with st.container(horizontal=True):
    for label, text in EXAMPLE_JOB_ADS.items():
        st.button(label, on_click=use_example, args=(text,), key=f"example_{label}")

job_ad = st.text_area(
    "Job ad",
    key=SESSION_JOB_AD,
    height=250,
    max_chars=JOB_AD_MAX_CHARS,
    placeholder="Paste the job ad here...",
)

# The button is disabled until there is some text, so no empty request is sent
has_ad = bool(job_ad.strip())
if not has_ad:
    st.caption("Paste a job ad above, or pick an example, to enable the Match button.")

if st.button("Match", type="primary", disabled=not has_ad):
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
        