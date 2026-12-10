"""LLM gateway. One small interface, two providers (Gemini REST, any OpenAI-compatible endpoint).

If no key is configured everything degrades to the deterministic rule engine – the system never *needs* a
live model to stay safe, because policy decisions are made from the Category Master, not by the model.
"""
from __future__ import annotations

import json
import logging
import re
import time

import requests
from django.conf import settings

log = logging.getLogger(__name__)


class LLMUnavailable(Exception):
    """No provider configured, or the call failed / returned unusable output."""


def provider() -> str:
    cfg = settings.NIVARAN
    choice = cfg["LLM_PROVIDER"]
    if choice == "none":
        return "none"
    if choice in {"auto", "gemini"} and cfg["GEMINI_API_KEY"]:
        return "gemini"
    if choice in {"auto", "openai_compatible"} and cfg["OPENAI_API_KEY"]:
        return "openai_compatible"
    return "none"


def model_name() -> str:
    cfg = settings.NIVARAN
    return {"gemini": cfg["GEMINI_MODEL"], "openai_compatible": cfg["OPENAI_MODEL"]}.get(provider(), "rules-engine")


def available() -> bool:
    return provider() != "none"


def _post(url: str, headers: dict, payload: dict, timeout: float) -> dict:
    last: Exception | None = None
    for attempt in range(2):
        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
            if resp.status_code in {429, 500, 502, 503, 504} and attempt == 0:
                time.sleep(1.0)
                continue
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as exc:  # network, timeout, HTTP error
            last = exc
    raise LLMUnavailable(f"LLM request failed: {last}")


def _extract_json(text: str) -> dict:
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.S)
        if m:
            return json.loads(m.group(0))
        raise


def generate_json(system: str, prompt: str, temperature: float = 0.1) -> tuple[dict, dict]:
    """Return (parsed_json, meta). Raises LLMUnavailable on any failure."""
    cfg = settings.NIVARAN
    prov = provider()
    if prov == "none":
        raise LLMUnavailable("no LLM provider configured")
    started = time.time()
    try:
        if prov == "gemini":
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{cfg['GEMINI_MODEL']}:generateContent"
            data = _post(
                url,
                {"x-goog-api-key": cfg["GEMINI_API_KEY"], "Content-Type": "application/json"},
                {
                    "systemInstruction": {"parts": [{"text": system}]},
                    "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                    "generationConfig": {"temperature": temperature, "responseMimeType": "application/json"},
                },
                cfg["LLM_TIMEOUT"],
            )
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            usage = data.get("usageMetadata", {})
            meta_usage = {"input": usage.get("promptTokenCount"), "output": usage.get("candidatesTokenCount")}
        else:
            data = _post(
                cfg["OPENAI_BASE_URL"].rstrip("/") + "/chat/completions",
                {"Authorization": f"Bearer {cfg['OPENAI_API_KEY']}", "Content-Type": "application/json"},
                {
                    "model": cfg["OPENAI_MODEL"],
                    "temperature": temperature,
                    "response_format": {"type": "json_object"},
                    "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                },
                cfg["LLM_TIMEOUT"],
            )
            text = data["choices"][0]["message"]["content"]
            usage = data.get("usage", {})
            meta_usage = {"input": usage.get("prompt_tokens"), "output": usage.get("completion_tokens")}
        parsed = _extract_json(text)
    except LLMUnavailable:
        raise
    except (KeyError, IndexError, ValueError, TypeError) as exc:
        raise LLMUnavailable(f"unusable LLM response: {exc}") from exc
    meta = {"provider": prov, "model": model_name(), "latency_ms": int((time.time() - started) * 1000), "usage": meta_usage}
    return parsed, meta
