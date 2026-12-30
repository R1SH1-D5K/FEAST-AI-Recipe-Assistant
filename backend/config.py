"""Settings. Secrets come only from the environment (or backend/.env)."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).with_name(".env"))


@dataclass(frozen=True)
class Provider:
    name: str
    url: str
    key: str
    model: str


def providers() -> list[Provider]:
    """LLM providers in the order they are tried."""
    found = []
    if key := os.getenv("GEMINI_API_KEY"):
        found.append(Provider(
            "gemini", "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
            key, os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")))
    if key := os.getenv("OPENROUTER_API_KEY"):
        models = os.getenv("OPENROUTER_MODELS", (
            "nvidia/nemotron-3-ultra-550b-a55b:free,nvidia/nemotron-3.5-super-vl:free,google/gemma-4-31b-it:free"))
        found += [Provider("openrouter", "https://openrouter.ai/api/v1/chat/completions", key, m.strip())
                  for m in models.split(",") if m.strip()]
    return found


ALLOWED_ORIGINS = ["http://localhost:3000", "http://127.0.0.1:3000"] + [
    o.strip().rstrip("/") for o in os.getenv("FRONTEND_URL", "").split(",") if o.strip()]
REQUESTS_PER_MINUTE = int(os.getenv("REQUESTS_PER_MINUTE", "12"))
