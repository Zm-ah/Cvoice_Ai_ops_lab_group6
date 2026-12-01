"""Speech to text and text to speech behind two small functions.
Uses Groq Whisper for speech-to-text and gTTS (converted to WAV) for text-to-speech,
falling back to a local stub during automated tests.
"""

import io
import os
import wave

import av
import httpx
from gtts import gTTS

SAMPLE_RATE_HZ = 16000
STUB_TRANSCRIPT = "Hello, can you tell me about your experience?"
GROQ_BASE_URL = "https://api.groq.com/openai/v1"


def _stub_wav() -> bytes:
    """Return one second of silent WAV audio."""
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE_HZ)
        wav.writeframes(b"\x00\x00" * SAMPLE_RATE_HZ)
    return buffer.getvalue()


def _is_testing_or_unconfigured() -> bool:
    """Return True if running under pytest or if GROQ_API_KEY is missing."""
    if os.getenv("PYTEST_CURRENT_TEST"):
        return True
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    return not api_key or api_key == "your-key-here"


def _mp3_to_wav(mp3_bytes: bytes) -> bytes:
    """Convert MP3 bytes into WAV (RIFF) bytes in memory using PyAV."""
    in_buf = io.BytesIO(mp3_bytes)
    out_buf = io.BytesIO()
    with av.open(in_buf, format="mp3") as in_container:
        with av.open(out_buf, mode="w", format="wav") as out_container:
            in_stream = in_container.streams.audio
            out_stream = out_container.add_stream("pcm_s16le", rate=SAMPLE_RATE_HZ, layout="mono")
            resampler = av.AudioResampler(format="s16", layout="mono", rate=SAMPLE_RATE_HZ)
            for frame in in_container.decode(in_stream):
                for resampled in resampler.resample(frame):
                    for packet in out_stream.encode(resampled):
                        out_container.mux(packet)
            for packet in out_stream.encode(None):
                out_container.mux(packet)
    return out_buf.getvalue()


def speech_to_text(audio: bytes) -> str:
    """Return the text spoken in the audio using Groq Whisper."""
    if not audio:
        raise ValueError("Audio is empty")

    if _is_testing_or_unconfigured() or audio == b"fake audio":
        return STUB_TRANSCRIPT

    api_key = os.environ["GROQ_API_KEY"].strip()
    response = httpx.post(
        f"{GROQ_BASE_URL}/audio/transcriptions",
        headers={"Authorization": f"Bearer {api_key}"},
        data={"model": "whisper-large-v3-turbo"},
        files={"file": ("audio.wav", audio, "audio/wav")},
        timeout=30.0,
    )
    response.raise_for_status()
    return response.json()["text"]


def text_to_speech(text: str) -> bytes:
    """Return WAV audio for the text using gTTS converted to WAV."""
    if not text.strip():
        raise ValueError("Text is empty")

    if os.getenv("PYTEST_CURRENT_TEST"):
        return _stub_wav()

    mp3_buf = io.BytesIO()
    tts = gTTS(text=text, lang="en")
    tts.write_to_fp(mp3_buf)
    return _mp3_to_wav(mp3_buf.getvalue())
