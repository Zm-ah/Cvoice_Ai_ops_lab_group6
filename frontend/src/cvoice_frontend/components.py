"""Reusable UI parts, for example KPI cards and the chat window."""

import streamlit as st

from cvoice_frontend.constants import SESSION_PROFILE_ID, SESSION_PROFILE_NAME


def active_profile_sidebar() -> None:
    """Show in the sidebar, on every page, which person the app is about."""
    profile_id = st.session_state.get(SESSION_PROFILE_ID)
    with st.sidebar.container(border=True):
        if not profile_id:
            st.caption("No profile yet. Upload a CV to start.")
            return
        # The name is saved at upload, so no backend call is needed here
        name = st.session_state.get(SESSION_PROFILE_NAME) or profile_id
        st.caption("Active profile")
        st.markdown(f"**{name}**")


def kpi_cards(profile: dict) -> None:
    """Show the key numbers of a profile as cards in one row."""
    years, jobs, skills = st.columns(3)
    years.metric("Years of experience", profile["years_of_experience"], border=True)
    jobs.metric("Jobs", len(profile["jobs"]), border=True)
    skills.metric("Skills", len(profile["skills"]), border=True)


def job_card(job: dict) -> None:
    """Show one job: title, company, years and what the person did."""
    start_year = job["start_year"] or "unknown"
    end_year = job["end_year"] or "present"
    with st.container(border=True):
        st.markdown(f"**{job['title']}**")
        st.caption(f"{job['company']}, {start_year} – {end_year}")
        st.write(job["description"])

def skill_badges(skills: list[str], color: str = "primary") -> None:
    """Show the skills as small labels that wrap over several lines."""
    if not skills:
        st.caption("None")
        return
    with st.container(horizontal=True):
        for skill in skills:
            st.badge(skill, color=color) 
            

def next_step_links() -> None:
    """Links to the pages that are useful once a profile exists."""
    with st.container(horizontal=True, gap="medium"):
        st.page_link("views/profile.py", label="See the profile", icon=":material/person:")
        st.page_link("views/chat.py", label="Start chatting", icon=":material/chat:")
        st.page_link("views/voice.py", label="Talk to the bot", icon=":material/mic:")
