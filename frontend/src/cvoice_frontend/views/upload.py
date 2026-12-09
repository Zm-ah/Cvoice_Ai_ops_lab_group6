"""View: Upload."""

import streamlit as st

from cvoice_frontend import api_client
from cvoice_frontend.api_client import ApiError
from cvoice_frontend.components import next_step_links
from cvoice_frontend.constants import (
    ALLOWED_UPLOAD_TYPES,
    SESSION_LAST_UPLOAD,
    SESSION_MESSAGES,
    SESSION_PROFILE_ID,
    SESSION_PROFILE_NAME,
    SESSION_SOURCES,
)

st.title("Talk to a CV")
st.write(
    "Upload a CV, and a cover letter if you have one. You get a profile page and a bot "
    "that answers as the person. A longer, more descriptive CV gives better answers."
)

uploads = st.file_uploader(
    "Documents",
    type=ALLOWED_UPLOAD_TYPES,
    accept_multiple_files=True,
    help="PDF, TXT or Markdown. A scanned PDF without a text layer will not work.",
)

current_profile = st.session_state.get(SESSION_PROFILE_ID)
replace = False
if current_profile:
    replace = st.checkbox(
        "Replace the active profile instead of creating a new one",
        help="Keeps the same profile id and deletes the old passages first.",
    )

if st.button("Create profile", type="primary", disabled=not uploads):
    files = [(upload.name, upload.getvalue()) for upload in uploads or []]

    with st.spinner("Reading the documents and building the profile…"):
        try:
            response = api_client.upload_documents(
                files, profile_id=current_profile if replace else None
            )
        except ApiError as exc:
            st.error(str(exc))
            st.stop()

    # The profilee was built during the upload, so this is a quick read, not a model call
    try:
        name = api_client.get_profile(response["profile_id"])["name"]
    except ApiError:
        name = None  # the sidebar then shows the profile id instead

    st.session_state[SESSION_PROFILE_ID] = response["profile_id"]
    st.session_state[SESSION_SOURCES] = response["sources"]
    st.session_state[SESSION_PROFILE_NAME] = name
    st.session_state[SESSION_LAST_UPLOAD] = response
    # A new or replaced profile starts a new conversation. Without this, the old
    # chat history follows along and the bot keeps answering as the previous person.
    st.session_state[SESSION_MESSAGES] = []
    
    # Th e sidebar is drawn before this page, so run again to show the new name there
    st.rerun()

# Shown after the rerun above, and again when coming back to this page
last_upload = st.session_state.get(SESSION_LAST_UPLOAD)
if last_upload and last_upload["profile_id"] == st.session_state.get(SESSION_PROFILE_ID):
    with st.container(border=True):
        name = st.session_state.get(SESSION_PROFILE_NAME) or "The profile"
        st.markdown(f":green[:material/check_circle:] **{name} is ready**")
        st.caption(
            f"{len(last_upload['sources'])} document(s), "
            f"{last_upload['chunk_count']} searchable passages, "
            f"{last_upload['characters']:,} characters"
        )
        if last_upload.get("rejected_count"):
            st.warning(
                f"{last_upload['rejected_count']} passage(s) were refused by the "
                "embedding service and are missing from this profile."
            )
        next_step_links()
