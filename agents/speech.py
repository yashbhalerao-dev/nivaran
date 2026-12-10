"""Server-side speech to text, for browsers that have no built-in speech recognition (Firefox, Safari on some phones).

Only used when a Gemini key is configured. Audio is sent to the model for transcription and is not stored.
"""
from __future__ import annotations

import base64

from django.conf import settings

from . import llm

MAX_BYTES = 2 * 1024 * 1024
ALLOWED = {"audio/webm", "audio/ogg", "audio/mp4", "audio/mpeg", "audio/wav", "audio/x-wav", "audio/aac", "audio/x-m4a", "audio/mp3"}
LANG_NAMES = {"en": "English", "hi": "Hindi", "mr": "Marathi"}


class SpeechUnavailable(Exception):
    pass


def available() -> bool:
    return llm.provider() == "gemini"


def transcribe(audio: bytes, mime: str, language: str = "en") -> str:
    if not available():
        raise SpeechUnavailable("Server-side speech recognition is not set up. Please type your complaint.")
    mime = (mime or "").split(";")[0].strip().lower()
    cfg = settings.NIVARAN
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{cfg['GEMINI_MODEL']}:generateContent"
    prompt = (f"Transcribe this recording of a citizen describing a local civic problem. The speaker may use {LANG_NAMES.get(language, 'English')}, "
              "or a mix of Marathi, Hindi and English. Write the words in the script the speaker would naturally use. "
              "Return only the transcript, nothing else. If the recording has no speech, return an empty string.")
    payload = {"contents": [{"role": "user", "parts": [{"text": prompt}, {"inline_data": {"mime_type": mime, "data": base64.b64encode(audio).decode()}}]}],
               "generationConfig": {"temperature": 0.0}}
    try:
        data = llm._post(url, {"x-goog-api-key": cfg["GEMINI_API_KEY"], "Content-Type": "application/json"}, payload, cfg["LLM_TIMEOUT"] + 10)
        text = data["candidates"][0]["content"]["parts"][0]["text"]
    except (llm.LLMUnavailable, KeyError, IndexError, TypeError):
        raise SpeechUnavailable("The recording could not be transcribed. Please try again or type your complaint.") from None
    return text.strip()[:3000]
