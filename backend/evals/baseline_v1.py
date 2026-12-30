"""Score version 1 of FEAST (keyword rules, commit ceb7f80) on the same cases.

Version 1 decided when to search, and with which filters, in plain code. So its
decisions can be replayed exactly, with the LLM and Spoonacular replaced by
stand-ins. The stand-in LLM always asks for a search, the most generous case.
Only decisions are compared, not the wording of replies.
"""

import asyncio
import io
import json
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from cases import CASES  # noqa: E402

DIETS = {"vegetarian", "vegan", "pescatarian"}
SAVED_AS = {"dairy": {"dairy", "lactose", "milk"}, "gluten": {"gluten", "wheat"}, "egg": {"egg", "eggs"},
            "peanut": {"peanut", "peanuts"}, "tree_nut": {"nuts", "tree nut"}}


def words(tag: str) -> set[str]:
    return SAVED_AS.get(tag, {tag})


async def main() -> None:
    results = HERE / "results.json"
    finished = set(json.loads(results.read_text("utf-8"))["cases"]) if results.exists() else set()
    archive = subprocess.check_output(["git", "archive", "ceb7f80", "backend"], cwd=HERE.parent.parent)
    with tempfile.TemporaryDirectory() as folder:
        tarfile.open(fileobj=io.BytesIO(archive)).extractall(folder, filter="data")
        sys.path.insert(0, str(Path(folder) / "backend"))
        import core.conversation as v1
        import core.spoonacular as spoonacular

        calls = []

        async def fake_llm(messages, **_):
            return "[RESPONSE]: ok [SEARCH_RECIPES]"

        async def fake_request(method, endpoint, params=None, **_):
            calls.append(params or {})
            item = {"id": 1, "title": "Dish", "extendedIngredients": [{"name": "x", "original": "x"}]}
            return {"results": [item]} if "complexSearch" in endpoint else [item]

        async def no_wait(*_):
            return None

        v1.call_llm_async = fake_llm
        spoonacular.spoonacular_api._make_request = fake_request
        real_sleep, asyncio.sleep = asyncio.sleep, no_wait

        totals = {"search decision": [], "restriction saved": [], "restriction sent to search": []}
        same = {k: [] for k in totals}
        for number, case in enumerate(CASES):
            before = {k: len(v) for k, v in totals.items()}
            calls.clear()
            prefs = case.get("prefs", {})
            context = v1.ConversationContext(
                allergies=[next(iter(words(a) & {"eggs", "nuts", "peanuts", "dairy", "gluten"}), a)
                           for a in prefs.get("allergies", [])],
                dietary_restrictions=list(prefs.get("diets", [])))
            history = [{"role": r, "content": c} for r, c in case.get("history", [])]
            _, _, after = await v1.process_conversation(case["message"], history, context)
            if case["search"] is not None:
                totals["search decision"].append(bool(calls) == case["search"])
            saved = {s.lower() for s in after.allergies + after.dietary_restrictions}
            if "heard" in case:
                totals["restriction saved"].append(all(words(h) & saved for h in case["heard"]))
            if "limits" in case and case["search"]:
                sent = " ".join(f"{c.get('diet', '')},{c.get('intolerances', '')}" for c in calls)
                sent = {s.strip() for s in sent.replace(",", " , ").split(",")} | set(sent.replace(",", " ").split())
                totals["restriction sent to search"].append(bool(calls) and all(
                    words(limit) & sent or (limit == "fish" and "seafood" in sent) for limit in case["limits"]))
            if str(number) in finished:
                for k, v in totals.items():
                    same[k] += v[before[k]:]
        asyncio.sleep = real_sleep
        print("version 1 on the same cases")
        for name, values in totals.items():
            print(f"  {name:28} {sum(values)}/{len(values)}   (on the {len(finished)} cases run live: "
                  f"{sum(same[name])}/{len(same[name])})")


if __name__ == "__main__":
    asyncio.run(main())
