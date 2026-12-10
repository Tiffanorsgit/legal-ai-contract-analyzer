"""Small provider-agnostic LLM client.

Supports Google Gemini (default), OpenAI and Groq through plain HTTPS calls,
so there is no SDK lock-in. Pick the provider with LLM_PROVIDER in .env.
"""
from __future__ import annotations

import json
import os

import requests

PROVIDER = os.getenv("LLM_PROVIDER", "gemini").lower()
TIMEOUT = 60

DEFAULT_MODELS = {
    "gemini": "gemini-2.5-flash",
    "openai": "gpt-4o-mini",
    "groq": "llama-3.3-70b-versatile",
}


class LLMError(RuntimeError):
    pass


def is_configured() -> bool:
    key_name = {"gemini": "GEMINI_API_KEY", "openai": "OPENAI_API_KEY", "groq": "GROQ_API_KEY"}.get(PROVIDER)
    return bool(key_name and os.getenv(key_name))


def _model() -> str:
    return os.getenv("LLM_MODEL") or DEFAULT_MODELS.get(PROVIDER, "")


def _gemini(prompt: str, system: str | None, json_mode: bool) -> str:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{_model()}:generateContent"
    body: dict = {"contents": [{"role": "user", "parts": [{"text": prompt}]}]}
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}
    if json_mode:
        body["generationConfig"] = {"responseMimeType": "application/json"}
    r = requests.post(url, json=body, timeout=TIMEOUT,
                      headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]})
    if r.status_code != 200:
        raise LLMError(f"Gemini error {r.status_code}: {r.text[:300]}")
    data = r.json()
    try:
        return "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])
    except (KeyError, IndexError) as exc:
        raise LLMError(f"Unexpected Gemini response: {data}") from exc


def _openai_compatible(base_url: str, key: str, prompt: str, system: str | None, json_mode: bool) -> str:
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    body: dict = {"model": _model(), "messages": messages, "temperature": 0.3}
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    r = requests.post(f"{base_url}/chat/completions", json=body, timeout=TIMEOUT,
                      headers={"Authorization": f"Bearer {key}"})
    if r.status_code != 200:
        raise LLMError(f"{PROVIDER} error {r.status_code}: {r.text[:300]}")
    return r.json()["choices"][0]["message"]["content"]


def complete(prompt: str, system: str | None = None, json_mode: bool = False) -> str:
    """Return the model's text reply."""
    if PROVIDER == "gemini":
        return _gemini(prompt, system, json_mode)
    if PROVIDER == "openai":
        return _openai_compatible("https://api.openai.com/v1", os.environ["OPENAI_API_KEY"], prompt, system, json_mode)
    if PROVIDER == "groq":
        return _openai_compatible("https://api.groq.com/openai/v1", os.environ["GROQ_API_KEY"], prompt, system, json_mode)
    raise LLMError(f"Unknown LLM_PROVIDER: {PROVIDER}")


def complete_json(prompt: str, system: str | None = None) -> dict:
    """Ask for JSON and parse it, tolerating ```json fences."""
    text = complete(prompt, system, json_mode=True).strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text[text.find("{"):]
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise LLMError(f"No JSON object in reply: {text[:200]}")
    return json.loads(text[start:end + 1])
