import pytest

from cvoice_backend.voice import speech_to_text, text_to_speech


def test_speech_to_text_returns_text() -> None:
    assert speech_to_text(b"fake audio")


def test_speech_to_text_rejects_empty_audio() -> None:
    with pytest.raises(ValueError):
        speech_to_text(b"")


def test_text_to_speech_returns_wav() -> None:
    assert text_to_speech("Hello").startswith(b"RIFF")


def test_text_to_speech_rejects_empty_text() -> None:
    with pytest.raises(ValueError):
        text_to_speech("  ") 