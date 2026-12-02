"""Voice view: record audio, transcribe it, and play back the spoken answer."""

import streamlit as st

from cvoice_frontend.api_client import ApiError, chat, synthesize_speech, transcribe_audio
from cvoice_frontend.constants import SESSION_PROFILE_ID, VOICE_ANSWER_HINT, VOICE_STYLES

st.title("Voice")
st.write("Speak into your microphone to talk with the bot, or test text-to-speech below.")

# The profile is set by the upload view. Without it the bot has no CV to talk about.
profile_id = st.session_state.get(SESSION_PROFILE_ID)

# The user picks the voice before recording. Changing it later runs the question again.
voice_style = st.radio(
    "Bot voice",
    VOICE_STYLES,
    horizontal=True,
    format_func=str.capitalize,
)

audio_value = None
if profile_id:
    audio_value = st.audio_input("Record a message")
else:
    st.info("Upload a CV first to talk with the bot.")

if audio_value is not None:
    audio_bytes = audio_value.getvalue()
    try:
        with st.spinner("Transcribing your voice..."):
            transcript = transcribe_audio(audio_bytes, filename=audio_value.name)

        st.subheader("You said")
        st.info(transcript)

        # Earlier chat messages give the bot context. Voice only reads them.
        history = list(st.session_state.get("messages", []))

        with st.spinner("Thinking..."):
            bot_reply = chat(profile_id, f"{transcript} {VOICE_ANSWER_HINT}", history)
        with st.spinner("Generating voice response..."):
            reply_audio = synthesize_speech(bot_reply, voice_style)

        st.subheader("Bot answer")
        st.write(bot_reply)
        st.audio(reply_audio, format="audio/wav", autoplay=True)

    except ApiError as exc:
        st.error(str(exc))

