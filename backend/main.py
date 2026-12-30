"""FEAST API."""

import json
import logging
import time
from collections import defaultdict, deque

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from config import ALLOWED_ORIGINS, REQUESTS_PER_MINUTE, providers
from feast.agent import ChatRequest, respond
from feast.store import get_store

log = logging.getLogger("feast")
app = FastAPI(title="FEAST API", version="4.0.0")
app.add_middleware(CORSMiddleware, allow_origins=ALLOWED_ORIGINS, allow_methods=["GET", "POST"],
                   allow_headers=["Content-Type"])

_recent: dict[str, deque] = defaultdict(deque)


def check_rate(request: Request) -> None:
    """Best-effort limit per visitor. It protects the free LLM quota."""
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    visitor = forwarded or (request.client.host if request.client else "unknown")
    now, calls = time.monotonic(), _recent[visitor]
    while calls and now - calls[0] > 60:
        calls.popleft()
    if len(calls) >= REQUESTS_PER_MINUTE:
        raise HTTPException(429, "Too many messages. Please wait a minute.")
    calls.append(now)
    if len(_recent) > 5000:
        _recent.clear()


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "recipes": len(get_store().recipes), "llm_configured": bool(providers())}


@app.get("/api/recipes/{recipe_id}")
def recipe(recipe_id: str) -> dict:
    found = get_store().get(recipe_id)
    if not found:
        raise HTTPException(404, "Recipe not found")
    return found.full()


@app.post("/api/chat")
async def chat(body: ChatRequest, request: Request) -> StreamingResponse:
    """Server-sent events: preferences, status, recipes, recipe, text, error, done."""
    check_rate(request)

    async def events():
        try:
            async for name, data in respond(body):
                yield f"event: {name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
        except Exception:
            log.exception("chat turn failed")
            yield 'event: error\ndata: {"message": "Something went wrong. Please try again."}\n\n'

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
