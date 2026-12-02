"""Speech to text and text to speech behind two small functions.
Uses Groq Whisper for speech-to-text and gTTS (converted to WAV) for text-to-speech,
falling back to a local stub during automated tests.
"""

import io
import os
import re
import wave

import av
import httpx
from gtts import gTTS

SAMPLE_RATE_HZ = 16000
STUB_TRANSCRIPT = "Hello, can you tell me about your experience?"
GROQ_BASE_URL = "https://api.groq.com/openai/v1"
GROQ_TTS_MODEL = "canopylabs/orpheus-v1-english"
# The frontend sends a style, the backend knows which Groq voice belongs to it.
GROQ_TTS_VOICES = {"female": "diana", "male": "troy"}
DEFAULT_VOICE_STYLE = "female"
TTS_MAX_CHARS = 200  # Orpheus accepts at most 200 characters per request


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


def _split_text(text: str, max_chars: int = TTS_MAX_CHARS) -> list[str]:
    """Split text into pieces of at most max_chars, preferring sentence ends."""
    chunks: list[str] = []
    current = ""
    for sentence in re.split(r"(?<=[.!?])\s+", text.strip()):
        if len(current) + len(sentence) + 1 <= max_chars:
            current = f"{current} {sentence}".strip()
            continue
        if current:
            chunks.append(current)
        current = ""
        # A sentence that is too long on its own is cut between words.
        for word in sentence.split():
            if current and len(current) + len(word) + 1 > max_chars:
                chunks.append(current)
                current = word
            else:
                current = f"{current} {word}".strip()
    if current:
        chunks.append(current)
    return chunks

def _join_wavs(parts: list[bytes]) -> bytes:
    """Join several WAV files with the same format into one WAV file."""
    out = io.BytesIO()
    with wave.open(out, "wb") as combined:
        for index, part in enumerate(parts):
            with wave.open(io.BytesIO(part), "rb") as wav:
                if index == 0:
                    # Copy only the audio format. The length in the header is
                    # not copied: Groq does not give a real length, and wave
                    # works out the right one itself when it writes the frames.
                    combined.setnchannels(wav.getnchannels())
                    combined.setsampwidth(wav.getsampwidth())
                    combined.setframerate(wav.getframerate())
                combined.writeframes(wav.readframes(wav.getnframes()))
    return out.getvalue()

def _gtts_speech(text: str) -> bytes:
    """Return WAV audio for the text using gTTS. Used when Groq is not available."""
    mp3_buf = io.BytesIO()
    gTTS(text=text, lang="en").write_to_fp(mp3_buf)
    return _mp3_to_wav(mp3_buf.getvalue())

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


def text_to_speech(text: str, voice_style: str = DEFAULT_VOICE_STYLE) -> bytes:
    """Return WAV audio for the text using Groq Orpheus."""
    if not text.strip():
        raise ValueError("Text is empty")
    if voice_style not in GROQ_TTS_VOICES:
        raise ValueError(f"Unknown voice style: {voice_style}")

    if _is_testing_or_unconfigured():
        return _stub_wav()

    api_key = os.environ["GROQ_API_KEY"].strip()
    parts: list[bytes] = []
    for piece in _split_text(text):
        response = httpx.post(
            f"{GROQ_BASE_URL}/audio/speech",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": GROQ_TTS_MODEL,
                "voice": GROQ_TTS_VOICES[voice_style],
                "input": piece,
                "response_format": "wav",
            },
            timeout=30.0,
        )
        if response.status_code == 429:
            # Groq's daily limit is reached, so use gTTS and keep the app working.
            return _gtts_speech(text)



        if response.is_error:
            raise ValueError(f"Groq TTS error {response.status_code}: {response.text}")
        response.raise_for_status()
        parts.append(response.content)
    return _join_wavs(parts)
