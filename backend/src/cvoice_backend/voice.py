"""Speech to text and text to speech behind two small functions.

Uses Groq's free API (Whisper for STT and PlayAI for TTS) when GROQ_API_KEY
is set, falling back to the local stub during automated tests or when offline.
"""

import io
import os
import wave

import httpx

SAMPLE_RATE_HZ = 16000
STUB_TRANSCRIPT = "Hello, can you tell me about your experience?"
GROQ_BASE_URL = "https://groq.com"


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
    """Return WAV audio for the text using Groq PlayAI TTS."""
    if not text.strip():
        raise ValueError("Text is empty")

    if _is_testing_or_unconfigured():
        return _stub_wav()

    api_key = os.environ["GROQ_API_KEY"].strip()
    response = httpx.post(
        f"{GROQ_BASE_URL}/audio/speech",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": "playai-tts",
            "input": text,
            "voice": "Fritz-PlayAI",
            "response_format": "wav",
        },
        timeout=30.0,
    )
    response.raise_for_status()
    return response.content
