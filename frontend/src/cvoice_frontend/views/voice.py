"""Voice view: record audio, transcribe it, and play back the spoken answer."""

import streamlit as st

from cvoice_frontend.api_client import ApiError, synthesize_speech, transcribe_audio

st.title("Voice")
st.write("Speak into your microphone to talk with the bot, or test text-to-speech below.")

audio_value = st.audio_input("Record a message")

if audio_value is not None:
    audio_bytes = audio_value.getvalue()
    try:
        with st.spinner("Transcribing your voice..."):
            transcript = transcribe_audio(audio_bytes, filename=audio_value.name)

        st.subheader("You said")
        st.info(transcript)

        # TODO (#5): Replace this placeholder with the persona bot response once #5 is merged.
        bot_reply = f"I heard you say: {transcript}"

        with st.spinner("Generating voice response..."):
            reply_audio = synthesize_speech(bot_reply)

        st.subheader("Bot answer")
        st.write(bot_reply)
        st.audio(reply_audio, format="audio/wav", autoplay=True)

    except ApiError as exc:
        st.error(str(exc))

st.divider()

with st.expander("Test Text-to-Speech manually"):
    sample_text = st.text_input(
        "Text to speak",
        value="Hello! Ask me anything about my experience and background.",
    )
    if st.button("Speak"):
        try:
            with st.spinner("Generating audio..."):
                wav_bytes = synthesize_speech(sample_text)
            st.audio(wav_bytes, format="audio/wav", autoplay=True)
        except ApiError as exc:
            st.error(str(exc))
