from fastapi.testclient import TestClient

from cvoice_backend.api import app

client = TestClient(app)


def test_transcribe_returns_text() -> None:
    response = client.post("/voice/transcribe", files={"audio": ("a.wav", b"fake audio")})
    assert response.status_code == 200
    assert response.json()["text"]


def test_transcribe_rejects_empty_audio() -> None:
    response = client.post("/voice/transcribe", files={"audio": ("a.wav", b"")})
    assert response.status_code == 422


def test_speak_returns_wav() -> None:
    response = client.post("/voice/speak", data={"text": "Hello"})
    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/wav"
    assert response.content.startswith(b"RIFF")


def test_speak_rejects_empty_text() -> None:
    response = client.post("/voice/speak", data={"text": " "})
    assert response.status_code == 422