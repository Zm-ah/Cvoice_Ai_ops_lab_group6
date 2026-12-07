"""Voice view: record audio, transcribe it, and play back the spoken answer."""

import streamlit as st

from cvoice_frontend.api_client import ApiError, chat, synthesize_speech, transcribe_audio
from cvoice_frontend.constants import SESSION_PROFILE_ID, VOICE_ANSWER_HINT, VOICE_STYLES

st.title("Voice")
st.write("Choose a voice, then record a question. The bot answers out loud.")

# The profile is set by the upload view. Without it the bot has no CV to talk about.
profile_id = st.session_state.get(SESSION_PROFILE_ID)

# One card holds both controls, so it is clear that the voice belongs to the recording.
audio_value = None
with st.container(border=True):
    # Changing the voice after recording runs the question again.
    voice_style = st.radio(
        "Bot voice",
        VOICE_STYLES,
        horizontal=True,
        format_func=str.capitalize,
        help="The voice the bot answers with. Choose it before you record.",
    )
    if profile_id:
        audio_value = st.audio_input("Record a message")
        if audio_value is None:
            st.caption('Try asking: "What are your strongest skills?"')
    else:
        st.info("Upload a CV first to talk with the bot.")
        st.page_link("views/upload.py", label="Go to Upload", icon=":material/upload_file:")

if audio_value is not None:
    audio_bytes = audio_value.getvalue()
    try:
        with st.spinner("Transcribing your voice..."):
            transcript = transcribe_audio(audio_bytes, filename=audio_value.name)

        with st.chat_message("user"):
            st.write(transcript)

        # Earlier chat messages give the bot context. Voice only reads them.
        history = list(st.session_state.get("messages", []))

        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                bot_reply = chat(profile_id, f"{transcript} {VOICE_ANSWER_HINT}", history)
            with st.spinner("Generating voice response..."):
                reply_audio = synthesize_speech(bot_reply, voice_style)
            st.write(bot_reply)
            st.audio(reply_audio, format="audio/wav", autoplay=True)

    except ApiError as exc:
        st.error(str(exc))