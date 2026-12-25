"""Speech to text. Any provider with transcribe() can replace the HTTP one."""
from typing import Protocol

import requests

from app.core import config


class SpeechError(RuntimeError):
    """Transcription failed; the message is safe to show."""


class SpeechToText(Protocol):
    def transcribe(self, file_name: str, audio: bytes) -> str: ...


class OpenAICompatibleSpeech:
    def transcribe(self, file_name, audio):
        try:
            response = requests.post(
                f"{config.STT_BASE_URL}/audio/transcriptions",
                headers={"Authorization": f"Bearer {config.STT_API_KEY}"},
                data={"model": config.STT_MODEL}, files={"file": (file_name, audio)}, timeout=300)
            response.raise_for_status()
            text = str(response.json().get("text") or "").strip()
        except (requests.RequestException, ValueError) as error:
            raise SpeechError(f"Transcription failed ({type(error).__name__}).") from error
        if not text:
            raise SpeechError("No speech was recognised.")
        return text


def provider() -> SpeechToText | None:
    """None when no speech service is configured."""
    if config.STT_BASE_URL and config.STT_MODEL:
        return OpenAICompatibleSpeech()
    return None
