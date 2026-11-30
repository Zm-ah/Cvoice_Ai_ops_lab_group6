"""Reusable UI parts, for example KPI cards and the chat window."""

import streamlit as st


def kpi_cards(profile: dict) -> None:
    """Show the key numbers of a profile as cards in one row."""
    years, jobs, skills = st.columns(3)
    years.metric("Years of experience", profile["years_of_experience"])
    jobs.metric("Jobs", len(profile["jobs"]))
    skills.metric("Skills", len(profile["skills"]))
