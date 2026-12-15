"""AI features with Gemini: recipe suggestions and reading ingredients from a photo.

Flow: build prompt -> call Gemini (server side, key from env) -> parse JSON ->
check output against rules -> if anything fails, fall back safely
(recipe book for suggestions, manual entry for photos).
"""
import json
import time

import httpx
from pydantic import ValidationError

from . import config
from .schemas import AIResponse, ScanResponse

# Admin can switch this on from the admin page to simulate an AI outage in the demo.
SIMULATE_OUTAGE = {"on": False}

PROMPT = """You are a cooking assistant. The user has these ingredients:
{pantry}

Suggest up to 3 simple recipes that mainly use these ingredients.
Answer ONLY with JSON in exactly this format, no other text:
{{"recipes": [{{"title": str, "minutes": int (1-240), "difficulty": "easy"|"medium"|"hard",
"ingredients": [str, ...], "steps": [str, ...]}}]}}
Use lowercase single-word or short ingredient names."""


SCAN_PROMPT = """You are a kitchen assistant. Look at this photo and list the food ingredients you can
clearly see (fridge, pantry or table). Ignore non-food items and anything you are not sure about.
Answer ONLY with JSON in exactly this format, no other text:
{"ingredients": [{"name": str, "quantity": number}]}
- name: short common English name, e.g. "Eggs", "Tomatoes", "Milk"
- quantity: how many you can count (pieces); if you cannot count, use 1
- at most 20 ingredients; if you see no food, return {"ingredients": []}"""


class AIError(Exception):
    pass


def _gemini(parts: list[dict], temperature: float, timeout: float) -> str:
    """Send one request to Gemini and return the text of its answer."""
    if SIMULATE_OUTAGE["on"]:
        raise AIError("simulated outage")
    if not config.GEMINI_API_KEY:
        raise AIError("no API key configured")
    url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
           f"{config.GEMINI_MODEL}:generateContent")
    body = {
        "contents": [{"parts": parts}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": temperature},
    }
    try:
        r = httpx.post(url, params={"key": config.GEMINI_API_KEY}, json=body, timeout=timeout)
        r.raise_for_status()
        return r.json()["candidates"][0]["content"]["parts"][0]["text"]
    except httpx.HTTPStatusError as e:
        raise AIError(f"request failed: HTTP {e.response.status_code} {e.response.text[:200]}")
    except (httpx.HTTPError, KeyError, IndexError, ValueError) as e:
        raise AIError(f"request failed: {type(e).__name__}")


def call_gemini(pantry: list[str]) -> str:
    return _gemini([{"text": PROMPT.format(pantry=", ".join(pantry))}], 0.4, config.AI_TIMEOUT_SECONDS)


def call_gemini_vision(image_b64: str, mime_type: str) -> str:
    parts = [{"inline_data": {"mime_type": mime_type, "data": image_b64}}, {"text": SCAN_PROMPT}]
    return _gemini(parts, 0.1, config.AI_SCAN_TIMEOUT_SECONDS)


def check_output(raw: str, pantry: list[str]) -> AIResponse:
    """Output rules: valid JSON, matches schema, every recipe uses >=1 pantry item."""
    try:
        parsed = AIResponse.model_validate(json.loads(raw))
    except (json.JSONDecodeError, ValidationError) as e:
        raise AIError(f"bad format: {type(e).__name__}")
    have = {p.lower() for p in pantry}
    for r in parsed.recipes:
        r.ingredients = [i.strip().lower() for i in r.ingredients if i.strip()]
        if not any(_matches(i, have) for i in r.ingredients):
            raise AIError("recipe does not use pantry ingredients")
    return parsed


def _matches(ingredient: str, have: set[str]) -> bool:
    return any(ingredient == h or ingredient in h or h in ingredient for h in have)


def suggest(pantry: list[str], llm=None):
    """Returns (AIResponse | None, latency_seconds, error_reason | None)."""
    llm = llm or call_gemini
    start = time.perf_counter()
    try:
        result = check_output(llm(pantry), pantry)
        return result, time.perf_counter() - start, None
    except AIError as e:
        return None, time.perf_counter() - start, str(e)


def check_scan(raw: str) -> ScanResponse:
    """Output rules for photos: valid JSON, matches schema, no duplicate names."""
    try:
        parsed = ScanResponse.model_validate(json.loads(raw))
    except (json.JSONDecodeError, ValidationError) as e:
        raise AIError(f"bad format: {type(e).__name__}")
    seen, unique = set(), []
    for item in parsed.ingredients:
        item.name = item.name.strip()[:80].capitalize()
        if len(item.name) >= 2 and item.name.lower() not in seen:
            seen.add(item.name.lower())
            unique.append(item)
    parsed.ingredients = unique[:20]
    return parsed


def scan(image_b64: str, mime_type: str, llm=None):
    """Returns (ScanResponse | None, latency_seconds, error_reason | None)."""
    llm = llm or call_gemini_vision
    start = time.perf_counter()
    try:
        result = check_scan(llm(image_b64, mime_type))
        return result, time.perf_counter() - start, None
    except AIError as e:
        return None, time.perf_counter() - start, str(e)
