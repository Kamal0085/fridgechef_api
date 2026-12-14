"""AI recipe suggestions with Gemini.

Flow: build prompt -> call Gemini (server side, key from env) -> parse JSON ->
check output against rules -> if anything fails, fall back to rule-based matching.
"""
import json
import time

import httpx
from pydantic import ValidationError

from . import config
from .schemas import AIResponse

# Admin can switch this on from the admin page to simulate an AI outage in the demo.
SIMULATE_OUTAGE = {"on": False}

PROMPT = """You are a cooking assistant. The user has these ingredients:
{pantry}

Suggest up to 3 simple recipes that mainly use these ingredients.
Answer ONLY with JSON in exactly this format, no other text:
{{"recipes": [{{"title": str, "minutes": int (1-240), "difficulty": "easy"|"medium"|"hard",
"ingredients": [str, ...], "steps": [str, ...]}}]}}
Use lowercase single-word or short ingredient names."""


class AIError(Exception):
    pass


def call_gemini(pantry: list[str]) -> str:
    if SIMULATE_OUTAGE["on"]:
        raise AIError("simulated outage")
    if not config.GEMINI_API_KEY:
        raise AIError("no API key configured")
    url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
           f"{config.GEMINI_MODEL}:generateContent")
    body = {
        "contents": [{"parts": [{"text": PROMPT.format(pantry=", ".join(pantry))}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.4},
    }
    try:
        r = httpx.post(url, params={"key": config.GEMINI_API_KEY}, json=body,
                       timeout=config.AI_TIMEOUT_SECONDS)
        r.raise_for_status()
        return r.json()["candidates"][0]["content"]["parts"][0]["text"]
    except httpx.HTTPStatusError as e:
        raise AIError(f"request failed: HTTP {e.response.status_code} {e.response.text[:200]}")
    except (httpx.HTTPError, KeyError, IndexError, ValueError) as e:
        raise AIError(f"request failed: {type(e).__name__}")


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
