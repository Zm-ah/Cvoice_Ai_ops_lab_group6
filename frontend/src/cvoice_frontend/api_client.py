"""All HTTP calls to the backend live here."""

# No view builds a URL or reads a status code, 
# an endpoint change touches this file only.

from typing import Any

import httpx

from cvoice_frontend.constants import API_URL, DEFAULT_VOICE_STYLE, REQUEST_TIMEOUT, UPLOAD_TIMEOUT


class ApiError(RuntimeError):
    """A backend call failed in a way the user should see."""


def _request(method: str, path: str, timeout: float = REQUEST_TIMEOUT, **kwargs: Any) -> Any:
    """One place for error handling, so every view fails the same way."""
    try:
        response = httpx.request(method, f"{API_URL}{path}", timeout=timeout, **kwargs)
    except httpx.RequestError as exc:
        raise ApiError(f"Could not reach the backend at {API_URL}. Is it running?") from exc

    if response.status_code >= 400:
        try:
            detail = response.json().get("detail", response.text)
        except ValueError:
            detail = response.text
        raise ApiError(f"{response.status_code}: {detail}")

    if response.headers.get("content-type", "").startswith("application/json"):
        return response.json()
    return response.content


def upload_documents(
    files: list[tuple[str, bytes]], profile_id: str | None = None
) -> dict[str, Any]:
    """Send CV and cover letter. Pass a profile_id to replace an earlier upload."""
    payload = [("files", (name, data)) for name, data in files]
    data = {"profile_id": profile_id} if profile_id else None
    return _request("POST", "/profiles", timeout=UPLOAD_TIMEOUT, files=payload, data=data)


def get_profile(profile_id: str) -> dict[str, Any]:
    """The profile the backend built when the documents were uploaded."""
    return _request("GET", f"/profiles/{profile_id}")


def delete_profile(profile_id: str) -> None:
    _request("DELETE", f"/profiles/{profile_id}")


def transcribe_audio(audio_bytes: bytes, filename: str = "recording.wav") -> str:
    """Send recorded audio to the backend and return the transcribed text."""
    result = _request(
        "POST",
        "/voice/transcribe",
        files={"audio": (filename, audio_bytes, "audio/wav")},
    )
    return result["text"]


def synthesize_speech(text: str, voice_style: str = DEFAULT_VOICE_STYLE) -> bytes:
    """Send text and a voice style to the backend and return WAV audio bytes."""
    return _request("POST", "/voice/speak", data={"text": text, "voice_style": voice_style})


def chat(profile_id: str, question: str, history: list[dict]) -> str:
    """Send a question and the chat history, return the persona's answer.

    history is the list kept in st.session_state, for example:
    [{"role": "user", "content": "..."}, {"role": "assistant", "content": "..."}]
    It has the same shape as ChatMessage in the backend, so it is sent as it is.
    """

    # _request adds the URL, uses REQUEST_TIMEOUT (60 s, enough for the model)
    # and turns every error into ApiError, so the chat view fails like the others.
    # The body must match ChatRequest in the backend's data_models.py.
    response = _request(
        "POST",
        "/chat",
        json={"profile_id": profile_id, "question": question, "history": history},
    )

    # The body matches ChatResponse: {"answer": "..."}
    return response["answer"]

def match_job(profile_id: str, job_ad: str) -> dict[str, Any]:
    """Send a job ad to the backend and return the match: score, skills and motivation."""
    return _request("POST", "/match", json={"profile_id": profile_id, "job_ad": job_ad})