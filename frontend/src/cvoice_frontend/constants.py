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
