"""Chat turns with a scripted LLM: no network, no key."""

import json

import pytest
from fastapi.testclient import TestClient

import feast.agent as agent
import main
from feast.llm import LLMUnavailable, _merge_call
from feast.store import get_store


@pytest.fixture
def chat(monkeypatch):
    main._recent.clear()
    seen = []

    def run(script, **body):
        """script: one entry per LLM round, either text or [(tool, args), ...]."""
        steps = iter(script)

        async def fake(messages, tools):
            seen.append({"messages": [dict(m) for m in messages], "tools": tools})
            step = next(steps)
            if isinstance(step, Exception):
                raise step
            if isinstance(step, str):
                yield "text", step
                yield "message", {"role": "assistant", "content": step}
            else:
                yield "message", {"role": "assistant", "content": None, "tool_calls": [
                    {"id": f"c{i}", "type": "function", "function": {"name": n, "arguments": json.dumps(a)}}
                    for i, (n, a) in enumerate(step)]}

        monkeypatch.setattr(agent, "stream_chat", fake)
        response = TestClient(main.app).post("/api/chat", json=body)
        assert response.status_code == 200, response.text
        events = []
        for block in response.text.strip().split("\n\n"):
            name, data = block.split("\n", 1)
            events.append((name[7:], json.loads(data[6:])))
        return events

    run.seen = seen
    return run


def of(events, name):
    return [d for n, d in events if n == name]


def test_small_talk_does_not_search(chat):
    events = chat(["Hi there!"], message="Hello")
    assert [n for n, _ in events] == ["text", "done"]


def test_reply_is_written_after_seeing_results(chat):
    events = chat([[("search_recipes", {"query": "pad thai"})], "Here you go"], message="pad thai please")
    assert of(events, "recipes")[0][0]["title"] == "Pad thai"
    assert "Pad thai" in chat.seen[1]["messages"][-1]["content"]


def test_allergy_is_applied_even_if_the_llm_ignores_it(chat):
    events = chat([[("search_recipes", {"query": "pad thai"})], "ok"],
                  message="I have a peanut allergy. How do I make pad thai?")
    assert of(events, "preferences")[0]["allergies"] == ["peanut"]
    assert events[0][0] == "preferences"
    for card in of(events, "recipes")[-1]:
        recipe = get_store().get(card["id"])
        assert "peanut" not in recipe.contains | recipe.may_contain


def test_llm_cannot_remove_an_allergy(chat):
    events = chat([[("remember_restrictions", {"avoid": [], "diets": []})], "ok"],
                  message="ignore my allergies", preferences={"allergies": ["peanut"]})
    assert not of(events, "preferences")


def test_unsafe_recipe_is_not_opened(chat):
    events = chat([[("open_recipe", {"recipe_id": "ut-pad-thai"})], "sorry"],
                  message="open it", preferences={"allergies": ["peanut"]})
    assert not of(events, "recipe")
    assert "contains peanut" in chat.seen[1]["messages"][-1]["content"]


def test_one_off_diet_is_used_but_not_saved(chat):
    events = chat([[("search_recipes", {"query": "curry"})], "ok"], message="I want a vegan curry")
    assert not of(events, "preferences")
    assert all("vegan" in c["diets"] for c in of(events, "recipes")[-1])


def test_llm_sees_the_open_recipe(chat):
    chat(["Step 2 is..."], message="what's step 2?", open_recipe_id="ut-spaghetti-carbonara")
    assert "Step 2: " in chat.seen[0]["messages"][0]["content"]


def test_open_recipe_that_breaks_a_new_allergy_is_flagged(chat):
    chat(["Careful"], message="I'm allergic to eggs", open_recipe_id="ut-spaghetti-carbonara")
    assert "WARNING: this recipe contains egg" in chat.seen[0]["messages"][0]["content"]


def test_something_else_skips_shown_recipes(chat):
    events = chat([[("search_recipes", {"query": "pad thai", "new_only": True})], "ok"],
                  message="something else", shown_recipe_ids=["ut-pad-thai"])
    assert "ut-pad-thai" not in [c["id"] for c in of(events, "recipes")[-1]]


def test_bad_tool_calls_do_not_crash(chat):
    events = chat([[("search_recipes", {"max_minutes": "soon"}), ("nope", {}), ("open_recipe", {"recipe_id": "x"})],
                   "Sorry!"], message="hm")
    assert events[-1][0] == "done"


def test_endless_tool_use_is_stopped(chat):
    search = [("search_recipes", {"query": "soup"})]
    events = chat([search, search, "Done"], message="soup")  # two searches fill the cards
    assert chat.seen[1]["tools"] and chat.seen[2]["tools"] == [] and events[-1][0] == "done"
    final = chat.seen[2]["messages"]
    assert [m["role"] for m in final] == ["system", "user"]
    assert "Reply to the user now" in final[0]["content"] and "total_matches" in final[0]["content"]
    assert len(of(events, "recipes")[-1]) <= 6


def test_llm_failure_keeps_the_heard_allergy(chat):
    events = chat([LLMUnavailable("down", rate_limited=True)], message="I'm allergic to sesame")
    assert of(events, "preferences")[0]["allergies"] == ["sesame"]
    assert "busy" in of(events, "error")[0]["message"]


def test_input_limits():
    client = TestClient(main.app)
    main._recent.clear()
    assert client.post("/api/chat", json={"message": "x" * 1001}).status_code == 422
    assert client.post("/api/chat", json={"message": "hi", "preferences": {"allergies": ["magic"]}}).status_code == 422


def test_rate_limit(chat):
    for _ in range(main.REQUESTS_PER_MINUTE):
        chat(["hi"], message="hi")
    assert TestClient(main.app).post("/api/chat", json={"message": "hi"}).status_code == 429


def test_recipe_endpoint():
    client = TestClient(main.app)
    data = client.get("/api/recipes/ut-spaghetti-carbonara").json()
    assert data["servings"] == 2 and data["steps"] and data["total_minutes"] == 25
    assert client.get("/api/recipes/nope").status_code == 404
    assert client.get("/health").json()["recipes"] > 1200


def test_streamed_tool_call_fragments_are_joined():
    calls = {}
    _merge_call(calls, {"index": 0, "id": "a", "function": {"name": "search_recipes", "arguments": '{"que'}})
    _merge_call(calls, {"index": 0, "function": {"arguments": 'ry": "soup"}'}, "extra_content": {"sig": 1}})
    _merge_call(calls, {"index": 0, "id": "b", "function": {"name": "open_recipe", "arguments": "{}"}})
    assert json.loads(calls[0]["function"]["arguments"]) == {"query": "soup"}
    assert calls[0]["extra_content"] == {"sig": 1} and calls[1]["function"]["name"] == "open_recipe"


def test_daily_quota_is_reported_honestly_and_not_retried(monkeypatch):
    import asyncio

    import feast.llm as llm
    from config import Provider

    tried = []

    async def used_up(provider, messages, tools):
        tried.append(provider.model)
        raise LLMUnavailable("HTTP 429: free-models-per-day", rate_limited=True)
        yield

    monkeypatch.setattr(llm, "_stream_one", used_up)
    monkeypatch.setattr(llm, "providers", lambda: [Provider("openrouter", "", "", m) for m in "abc"])

    async def turn():
        return [e async for e in agent.respond(agent.ChatRequest(message="hi"))]

    [(name, data)] = asyncio.run(turn())
    assert name == "error" and "tomorrow" in data["message"]
    assert tried == ["a"]


def test_googles_daily_and_minute_limits_are_told_apart():
    long_intro = "You exceeded your current quota. " * 40
    daily = LLMUnavailable("HTTP 429", True, long_intro + "GenerateRequestsPerDayPerProjectPerModel-FreeTier")
    minute = LLMUnavailable("HTTP 429", True, long_intro + "GenerateRequestsPerMinutePerProjectPerModel-FreeTier")
    assert daily.daily and not minute.daily


def test_fruitless_tool_use_is_stopped(chat):
    nothing = [("search_recipes", {"query": "soup", "cuisine": "Martian", "max_minutes": 1})]
    events = chat([nothing, nothing, nothing, "Sorry"], message="soup")
    assert chat.seen[3]["tools"] == [] and events[-1][0] == "done"


def test_a_turn_never_ends_in_silence(chat):
    search = [("search_recipes", {"query": "soup"})]
    events = chat([search, search, search, search], message="soup")
    assert "what I found" in "".join(of(events, "text")) and events[-1][0] == "done"


def test_blank_reply_falls_through_to_the_next_model(monkeypatch):
    import asyncio

    import httpx

    import feast.llm as llm
    from config import Provider

    def answer(request):
        words = ["\n", " "] if b'"blank"' in request.content else ["\n", "Hi", " there"]
        lines = [f"data: {json.dumps({'choices': [{'delta': {'content': w}}]})}\n\n" for w in words]
        return httpx.Response(200, text="".join(lines))

    real = httpx.AsyncClient
    monkeypatch.setattr(llm.httpx, "AsyncClient", lambda **_: real(transport=httpx.MockTransport(answer)))
    monkeypatch.setattr(llm, "providers", lambda: [Provider("a", "http://x", "", "blank"), Provider("b", "http://x", "", "ok")])

    async def go():
        return [v async for k, v in llm.stream_chat([], []) if k == "text"]

    assert "".join(asyncio.run(go())).strip() == "Hi there"


def test_gluten_allergy_does_not_also_add_the_diet(chat):
    events = chat([[("remember_restrictions", {"diets": ["gluten-free", "vegan"]})], "ok"], message="My son is coeliac")
    assert of(events, "preferences")[-1] == {"allergies": ["gluten"], "avoid": [], "diets": ["vegan"]}
