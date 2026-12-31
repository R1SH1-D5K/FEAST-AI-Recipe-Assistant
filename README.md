# FEAST: AI recipe assistant

Tell FEAST what's in your fridge or what you're craving, and it finds real recipes that respect your allergies.
You can then ask about the recipe you have open: a step, a swap, a timing.

| Chat | Recipe |
|---|---|
| ![Chat with a peanut allergy saved](docs/chat.webp) | ![Recipe scaled to six servings](docs/recipe.webp) |

- **1,248 recipes in one file.** No recipe API, no quota on searching or opening recipes.
- **Allergies are enforced by code, not by the AI.** The model never receives a recipe that breaks a saved restriction from a search.
- **Finds by meaning as well as words.** "Something cozy for a rainy evening" works.
- **Runs on free AI models**, with automatic fallback when one is busy.
- **Serving scaler** that doesn't blindly triple the salt.

## How it works

```mermaid
flowchart LR
    UI["Next.js chat"] -- "message + preferences" --> API["FastAPI"]
    API --> P["Hear allergies and diets<br/>(plain code)"]
    P --> A["LLM with 3 tools"]
    A -- "search_recipes" --> S["Allergen and diet filter,<br/>then keyword + meaning search"]
    A -- "open_recipe" --> D[("SQLite<br/>1,248 recipes")]
    A -- "remember_restrictions" --> P
    S --> D
    S -- "allowed recipes only" --> A
    A -- "streamed reply + cards" --> UI
```

1. **Restrictions first.** Before the LLM runs, code looks for allergies and diets in the message and saves them. They show as chips the user can edit.
2. **The LLM decides what to do** by calling tools, and it sees the results before it replies.
3. **Search** removes every conflicting recipe, then blends SQLite full-text ranking with small static embeddings (reciprocal rank fusion). No vector database or GPU.
4. **Allergen tags** come from a lexicon applied to every ingredient and step when the database is built. "May contain" counts as a conflict, and a recipe with an ingredient the lexicon can't classify is hidden from anyone with a restriction.

## Results

**Conversations.** `backend/evals/cases.py` holds 50 test conversations, scored by code rather than by another AI.
Running on Gemini 3.5 Flash-Lite (free tier), FEAST passes **49 of 50**, with a median reply time of 4.5 seconds.
Version 1 used keyword rules to decide when to search. Its search logic, replayed on the same conversations:

| Check | Version 1 | Now |
|---|---|---|
| Searched when it should, and only then | 26/47 | 47/47 |
| Saved a restriction the user mentioned | 4/8 | 8/8 |
| Applied the restriction to recipes¹ | 4/17 | 19/19 |

¹ Version 1: the restriction was sent to the recipe API (counted only where a search was expected). Now: every recipe shown was checked.

**Search.** On 40 hand-labelled queries, a right answer is in the top four for 85% with blended search, against 80% for keywords alone and 75% for meaning alone.

**How far to trust this.** These are small sets written for this project, partly from version 1's known failures, so they favour the new version.
Problems that earlier runs exposed were fixed, so this is not a blind test. Replies vary a little between runs.
The miss is a dairy-free Italian dessert: FEAST correctly says it has none, but the test expects a recipe.

```bash
cd backend
python -m pytest                    # safety, search and chat tests; no key needed
python evals/search_benchmark.py    # no key needed
python evals/baseline_v1.py         # replays version 1; no key needed
python evals/run_chat.py --rpm 13   # live, needs a key; continues where it stopped
```

## Run it

Needs Python 3.12+ and Node.js 20.9+.

```bash
cd backend
python -m venv .venv
source .venv/bin/activate           # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env                # add a Gemini or OpenRouter key
uvicorn main:app --reload --port 8000
```

```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev                         # http://localhost:3000
```

The database is included. To rebuild it, run `python scripts/build_db.py`, then `python scripts/build_semantic.py`.

## Deploy

Create two Vercel projects from this repository:

| Project | Root directory | Environment variables |
|---|---|---|
| API | `backend` | `GEMINI_API_KEY` and/or `OPENROUTER_API_KEY`, `FRONTEND_URL` |
| Website | `frontend` | `NEXT_PUBLIC_API_URL` (the API's address) |

## Limits

- **FEAST is not medical advice.** It filters by ingredient lists and can't know about a brand's recipe or cross-contamination. Always check labels.
- It detects 11 allergen groups: gluten, dairy, egg, peanut, tree nut, soy, fish, shellfish, sesame, mustard and celery. For others, such as sulphites, it is told to say that it can't filter.
- Free AI quotas are small: Gemini allows 15 requests a minute and OpenRouter 50 a day, and a chat turn uses about two. Free providers may also keep chats, which the app says on screen.
- TheMealDB recipes have no times, servings or nutrition, so they can't be scaled or found by a time limit.

## Credits and licence

Code: [MIT](LICENSE). Recipes: [UniTools](https://theunitools.com) (CC BY-SA 4.0) and [TheMealDB](https://www.themealdb.com).
See [DATA_LICENSES.md](DATA_LICENSES.md). Search embeddings: [potion-base-8M](https://huggingface.co/minishlab/potion-base-8M) (MIT).
