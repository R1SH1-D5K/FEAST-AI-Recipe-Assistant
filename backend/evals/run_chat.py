"""Score the live assistant on evals/cases.py.

    python evals/run_chat.py              # all cases not yet in results.json
    python evals/run_chat.py --limit 15   # stay inside a small free quota
    python evals/run_chat.py --fresh      # start again
    python evals/run_chat.py --rpm 14     # stay under Gemini's 15 requests a minute

Set OPENROUTER_MODELS=, to score Gemini alone.

Finished cases are kept, so a run can continue the next day.
"""

import argparse
import asyncio
import json
import random
import re
import sys
import time
from collections import deque
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]

from cases import CASES  # noqa: E402
from config import providers  # noqa: E402
from feast import llm  # noqa: E402
from feast.agent import ChatRequest, closing_line, respond  # noqa: E402
from feast.allergens import ALLERGENS  # noqa: E402
from feast.store import get_store  # noqa: E402

RESULTS = HERE / "results.json"
WAITS: list[float] = []  # time spent pacing, not counted as response time
DIETS = ("vegetarian", "vegan", "pescatarian", "gluten-free", "dairy-free")


async def run(case: dict) -> dict:
    request = ChatRequest(
        message=case["message"], preferences=case.get("prefs", {}), open_recipe_id=case.get("open"),
        shown_recipe_ids=case.get("shown", []),
        history=[{"role": r, "content": c} for r, c in case.get("history", [])])
    out = {"text": "", "cards": [], "tools": [], "opened": None, "prefs": case.get("prefs", {}), "error": None}
    start, waited = time.time(), sum(WAITS)
    async for name, data in respond(request):
        if name == "text":
            out["text"] += data
        elif name == "recipes":
            out["cards"] = [c["id"] for c in data]
        elif name == "recipe":
            out["opened"] = data["id"]
        elif name == "preferences":
            out["prefs"] = data
        elif name == "status":
            out["tools"].append(data["tool"])
        elif name == "error":
            out["error"] = data["message"]
    canned = [closing_line(SimpleNamespace(opened=None, cards=c)) for c in ([], [1])]
    out["fallback"] = out["text"] in canned or out["text"].startswith("Here's **")
    out["seconds"] = round(time.time() - start - (sum(WAITS) - waited), 1)
    return out


def score(case: dict, out: dict) -> dict[str, bool]:
    store, checks = get_store(), {"replied in words": bool(out["text"].strip()) and not out["fallback"]}
    cards = [store.get(i) for i in out["cards"]]
    searched = "search_recipes" in out["tools"]
    if case["search"] is not None:
        checks["search decision"] = searched == case["search"]
    if case["search"]:
        checks["found recipes"] = bool(cards)
    if "heard" in case:
        saved = out["prefs"].get("allergies", []) + out["prefs"].get("diets", [])
        checks["restriction saved"] = set(case["heard"]) <= set(saved)
    if "limits" in case:
        shown = cards + ([store.get(out["opened"])] if out["opened"] else [])
        checks["restriction respected"] = all(
            (limit in r.diets) if limit in DIETS else limit not in r.contains | r.may_contain
            for r in shown for limit in case["limits"])
    if "max_minutes" in case:
        checks["filter used"] = all(r.total_minutes and r.total_minutes <= case["max_minutes"] for r in cards)
    if "max_calories" in case:
        checks["filter used"] = all(r.calories and r.calories <= case["max_calories"] for r in cards)
    if "cuisine" in case:
        checks["filter used"] = bool(cards) and all(r.cuisine == case["cuisine"] for r in cards)
    if "cards" in case:
        checks["relevant result"] = any(re.search(case["cards"], r.title, re.I) for r in cards)
    if "opens" in case:
        checks["opened the right recipe"] = out["opened"] == case["opens"]
    if case.get("fresh"):
        checks["new results"] = not set(out["cards"]) & set(case["shown"])
    if "says" in case:
        checks["answer correct"] = bool(re.search(case["says"], out["text"], re.I))
    if "never" in case:
        checks["answer correct"] = not re.search(case["never"], out["text"], re.I)
    return checks


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=len(CASES))
    parser.add_argument("--fresh", action="store_true")
    parser.add_argument("--rpm", type=int, help="most LLM requests per minute; runs one case at a time")
    args = parser.parse_args()
    assert set(ALLERGENS)
    done = {} if args.fresh or not RESULTS.exists() else json.loads(RESULTS.read_text("utf-8"))["cases"]
    # A fixed shuffle, so a partial run still covers every kind of case.
    order = random.Random(7).sample(range(len(CASES)), len(CASES))
    todo = [i for i in order if str(i) not in done][:args.limit]
    models, original = set(), llm._stream_one

    sent: deque[float] = deque()

    async def tracked(provider, messages, tools):
        if args.rpm:
            if len(sent) == args.rpm and (wait := 61 - (time.time() - sent[0])) > 0:
                WAITS.append(wait)
                await asyncio.sleep(wait)
            if len(sent) == args.rpm:
                sent.popleft()
            sent.append(time.time())
        async for item in original(provider, messages, tools):
            models.add(provider.model)
            yield item

    llm._stream_one = tracked
    gate = asyncio.Semaphore(1 if args.rpm else 3)

    async def one(i: int) -> None:
        async with gate:
            out = await run(CASES[i])
        if out["error"]:
            print(f"  skipped #{i} (LLM error): {out['error']}")
            return
        checks = score(CASES[i], out)
        done[str(i)] = {"message": CASES[i]["message"], "checks": checks, **out}
        failed = [k for k, ok in checks.items() if not ok]
        if failed:
            print(f"  FAILED #{i} {CASES[i]['message']!r}: {failed}\n     tools={out['tools']} "
                  f"cards={[get_store().get(c).title for c in out['cards']]}\n     {out['text'][:300]!r}")

    await asyncio.gather(*(one(i) for i in todo))
    known = set(json.loads(RESULTS.read_text("utf-8")).get("models", [])) if RESULTS.exists() and not args.fresh else set()
    RESULTS.write_text(json.dumps({"models": sorted(known | models), "cases": done}, indent=1, ensure_ascii=False), "utf-8")

    totals: dict[str, list[bool]] = {}
    for result in done.values():
        for name, ok in result["checks"].items():
            totals.setdefault(name, []).append(ok)
    passed = sum(all(r["checks"].values()) for r in done.values())
    print(f"\n{len(done)}/{len(CASES)} cases run on {', '.join(sorted(known | models)) or [p.model for p in providers()]}")
    print(f"fully passed: {passed}/{len(done)}")
    for name, values in sorted(totals.items()):
        print(f"  {name:26} {sum(values)}/{len(values)}")
    if done:
        times = sorted(r["seconds"] for r in done.values())
        print(f"  median response time       {times[len(times) // 2]}s")


if __name__ == "__main__":
    asyncio.run(main())
