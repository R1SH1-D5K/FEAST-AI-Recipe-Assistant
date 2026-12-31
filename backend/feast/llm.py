"""Streaming client for any OpenAI-compatible chat API, with fallback."""

import json
import logging
from collections.abc import AsyncIterator

import httpx

from config import Provider, providers

log = logging.getLogger("feast.llm")
TIMEOUT = httpx.Timeout(45, connect=10)


class LLMUnavailable(Exception):
    def __init__(self, message: str, rate_limited: bool = False, details: str = ""):
        super().__init__(message)
        self.rate_limited = rate_limited
        # Google and OpenRouter both name the quota in the error text.
        self.daily = rate_limited and any(s in (message + details).lower() for s in ("per-day", "perday", "per day"))


async def stream_chat(messages: list[dict], tools: list[dict]) -> AsyncIterator[tuple[str, object]]:
    """Yield ("text", str) pieces, then one ("message", dict) with any tool calls.

    A provider that fails before saying anything is skipped for the next one.
    """
    available = providers()
    if not available:
        raise LLMUnavailable("No LLM key configured. Set GEMINI_API_KEY or OPENROUTER_API_KEY.")
    limited, used_up = 0, set()
    for provider in available:
        if provider.name in used_up:  # the daily quota covers all of a provider's models
            limited += 1
            continue
        started = False
        try:
            async for kind, value in _stream_one(provider, messages, tools):
                started = started or (kind == "text")
                yield kind, value
            return
        except (httpx.HTTPError, LLMUnavailable) as error:
            log.warning("%s (%s) failed: %s", provider.name, provider.model, error)
            limited += getattr(error, "rate_limited", False)
            if getattr(error, "daily", False):
                used_up.add(provider.name)
            if started:
                raise LLMUnavailable("The reply was cut off.") from error
    reason = "Quota per day used up." if used_up else "Every LLM provider failed."
    raise LLMUnavailable(reason, rate_limited=limited == len(available))


async def _stream_one(provider: Provider, messages: list[dict], tools: list[dict]):
    body = {"model": provider.model, "messages": messages, "stream": True, "temperature": 0.4,
            "max_tokens": 4000}  # includes hidden reasoning on some models
    if tools:
        body["tools"] = tools
    headers = {"Authorization": f"Bearer {provider.key}"}
    text, calls, finish = "", {}, None
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        async with client.stream("POST", provider.url, json=body, headers=headers) as response:
            if response.status_code != 200:
                detail = (await response.aread()).decode(errors="replace")
                raise LLMUnavailable(f"HTTP {response.status_code}: {detail[:300]}",
                                     response.status_code == 429, detail)
            async for line in response.aiter_lines():
                if not line.startswith("data:") or line.strip() == "data: [DONE]":
                    continue
                chunk = json.loads(line[5:])
                if chunk.get("error"):
                    raise LLMUnavailable(str(chunk["error"])[:300], chunk["error"].get("code") == 429)
                if not chunk.get("choices"):
                    continue
                finish = chunk["choices"][0].get("finish_reason") or finish
                delta = chunk["choices"][0].get("delta") or {}
                if delta.get("content"):
                    # Leading blank space is held back: a blank reply must count as empty.
                    piece = delta["content"] if text.strip() else text + delta["content"]
                    text += delta["content"]
                    if text.strip():
                        yield "text", piece
                for part in delta.get("tool_calls") or []:
                    _merge_call(calls, part)
    if not text.strip() and not calls:
        raise LLMUnavailable(f"empty reply (finish_reason={finish})")
    message = {"role": "assistant", "content": text or None}
    if calls:
        message["tool_calls"] = [calls[k] for k in sorted(calls)]
    yield "message", message


def _merge_call(calls: dict[int, dict], part: dict) -> None:
    """Tool calls arrive in fragments. Unknown fields (such as Gemini's thought
    signatures) are kept because the provider wants them back."""
    index = part.get("index", len(calls))
    # Some providers send several complete calls that all use index 0.
    if index in calls and part.get("id") and part["id"] != calls[index]["id"]:
        index = max(calls) + 1
    call = calls.setdefault(index, {"id": part.get("id") or f"call_{index}", "type": "function",
                                    "function": {"name": "", "arguments": ""}})
    function = part.get("function") or {}
    call["function"]["name"] += function.get("name") or ""
    call["function"]["arguments"] += function.get("arguments") or ""
    for key, value in part.items():
        if key not in ("index", "id", "type", "function"):
            call[key] = value
