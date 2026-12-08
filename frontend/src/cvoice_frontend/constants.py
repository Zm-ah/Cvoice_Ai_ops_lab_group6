"""Shared constants. Define a value here once and reuse it everywhere."""

import os
from pathlib import Path

APP_NAME = "cvoice"
LOGO_PATH = Path(__file__).parent / "assets" / "logo.svg"
API_URL = os.getenv("API_URL", "http://localhost:8000")

# Reading several docs, embedding them takes longer than a normal call.
REQUEST_TIMEOUT = float(os.getenv("REQUEST_TIMEOUT", "60"))
UPLOAD_TIMEOUT = float(os.getenv("UPLOAD_TIMEOUT", "180"))

ALLOWED_UPLOAD_TYPES = ["pdf", "txt", "md"]

# st.session_state keys, in one place so that a typo cannot create a second key.
SESSION_PROFILE_ID = "profile_id"
SESSION_SOURCES = "profile_sources"
SESSION_PROFILE_NAME = "profile_name"
SESSION_LAST_UPLOAD = "last_upload"


# Added to every spoken question so the bot answers briefly enough to listen to.
VOICE_ANSWER_HINT = (
    "Answer in at most three short sentences, as if speaking out loud. "
    "Do not use lists or headings."
)

# The voice styles the user can pick. The backend maps each style to a real voice.
VOICE_STYLES = ("female", "male")
DEFAULT_VOICE_STYLE = VOICE_STYLES[0]


# Badge colors for the job match result. Streamlit has fixed color names.
MATCHING_SKILL_COLOR = "green"
MISSING_SKILL_COLOR = "orange"

# Longest job ad the text box accepts. Keep it equal to MAX_JOB_AD_CHARS in the backend.
JOB_AD_MAX_CHARS = 10_000



# Session key for the text in the job ad box. The example buttons write to it.
SESSION_JOB_AD = "job_ad"

# Example job ads for the Job match page: button label -> text of the ad.
EXAMPLE_JOB_ADS = {
    "Analytics engineer": (
        "Analytics Engineer at a Stockholm fintech. We are looking for someone with strong "
        "SQL and Python, experience with dbt and BigQuery, and dashboards in Looker or "
        "Power BI. You will build data models, define KPIs and work closely with finance. "
        "Experience with Airflow and Kubernetes is a plus."
    ),
    "Data platform engineer": (
        "Data Platform Engineer at a logistics company. You will build and run our data "
        "platform. We need strong Python and SQL, hands-on experience with Airflow and "
        "Spark, infrastructure as code with Terraform, and CI/CD pipelines. Experience "
        "with Kubernetes and streaming data is a big plus."
    ),
    "Frontend developer": (
        "Frontend Developer at a design agency. You will build user interfaces in React "
        "and TypeScript, write clean CSS and work with accessibility. We expect a good "
        "eye for design, experience with Figma and unit tests with Jest."
    ),
}

# Session keys for the chat history. The chat and voice views read it, and the
# upload view clears it, so a new profile never inherits the old conversation.
SESSION_MESSAGES = "messages"
SESSION_CHAT_PROFILE_ID = "chat_profile_id"