# 🍳 FEAST — AI Recipe Assistant

FEAST is a conversational, AI-powered recipe assistant. Instead of a plain search box, you chat naturally about what you're craving, what's in your fridge, or any dietary constraints you have — and an LLM-driven backend decides when to ask clarifying questions and when to pull real recipes from the Spoonacular API.

The project is a full-stack app: a **FastAPI** backend that owns the conversation logic and recipe retrieval, and a **Next.js / React** frontend that provides the chat interface.

---

## ✨ Features

- **Conversation-first UX** — the LLM drives the dialogue (asking about ingredients, allergies, cuisine, time available, skill level, etc.) before deciding whether/what to search for, rather than doing a rigid keyword search.
- **Real recipe data** via the [Spoonacular API](https://spoonacular.com/food-api), including ingredients, instructions, nutrition, and images.
- **Ingredient-aware matching** — scores and ranks recipes against what you already have, and shows matched vs. missing ingredients.
- **Recipe previews → full recipe expansion** — lightweight recipe cards are shown first; full details (steps, nutrition, source link) are only fetched when you select one, to conserve API quota.
- **Context persistence across turns** — dietary restrictions, allergies, cuisine preference, servings, and more are tracked and reused throughout the conversation.
- **Quota tracking endpoint** so the app can gracefully degrade if the Spoonacular quota runs low.

---

## 🏗️ Tech Stack

| Layer      | Technology |
|------------|------------|
| Backend    | Python, FastAPI, httpx, Pydantic |
| LLM        | Google Gemma (via [OpenRouter](https://openrouter.ai/)) |
| Recipe data| [Spoonacular API](https://spoonacular.com/food-api) |
| Frontend   | Next.js 16, React 19, TypeScript, Tailwind CSS |
| UI kit     | Radix UI primitives, custom shadcn-style components |
| Deployment | Render (backend), Vercel (frontend) |

---

## 📁 Project Structure

```
FEAST-AI-Recipe-Assistant/
├── backend/
│   ├── main.py                 # FastAPI app & API routes
│   ├── config.py                # Env vars, constants, CORS, supported cuisines/allergens
│   ├── requirements.txt
│   ├── core/
│   │   ├── conversation.py      # Conversation state machine / LLM-driven dialogue flow
│   │   ├── llm.py                # OpenRouter LLM client (sync + async)
│   │   ├── models.py             # Recipe / Ingredient / Nutrition data models
│   │   ├── parser.py             # Parses structured info out of user messages
│   │   ├── search.py             # Recipe filtering & scoring logic
│   │   └── spoonacular.py        # Spoonacular API integration
│   └── test_*.py                 # Backend tests
├── frontend/
│   ├── app/                      # Next.js app router (layout, home page, global styles)
│   ├── components/               # Chat UI: chat input, chat message, recipe cards, header
│   │   └── ui/                   # Reusable UI primitives (button, card, badge, toast)
│   ├── lib/
│   │   ├── api.ts                # Client for the FastAPI backend
│   │   ├── types.ts               # Shared TypeScript types
│   │   └── utils.ts
│   └── package.json
├── render.yaml                   # Render deployment config (backend)
└── vercel.json                   # Vercel deployment config (frontend)
```

---

## 🚀 Getting Started

### Prerequisites

- Python 3.11+
- Node.js 18+ and npm/pnpm
- An [OpenRouter](https://openrouter.ai/) API key (for the LLM)
- A [Spoonacular](https://spoonacular.com/food-api) API key (for recipe data)

### 1. Backend setup

```bash
cd backend
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

Create a `.env` file in `backend/`:

```env
OPENROUTER_API_KEY=your_openrouter_api_key
SPOONACULAR_API_KEY=your_spoonacular_api_key
FRONTEND_URL=http://localhost:3000
```

Run the server:

```bash
python main.py
# or
uvicorn main:app --reload --port 8000
```

The API will be available at `http://localhost:8000` (interactive docs at `/docs`).

### 2. Frontend setup

```bash
cd frontend
npm install
```

Create a `.env.local` file in `frontend/`:

```env
NEXT_PUBLIC_API_URL=http://localhost:8000
```

Run the dev server:

```bash
npm run dev
```

The app will be available at `http://localhost:3000`.

---

## 🔌 API Overview

| Endpoint | Method | Description |
|---|---|---|
| `/` | GET | API status & quota info |
| `/health` | GET | Health check |
| `/chat` | POST | Main conversational endpoint — send a message + history/context, get back a reply, recipe suggestions, and updated context |
| `/recipe/{recipe_id}` | GET | Fetch a specific recipe by ID |
| `/recipe/{recipe_id}/expand` | GET | Fetch full recipe details (ingredients, steps, nutrition) |
| `/recipes/random` | GET | Get random recipes, optionally filtered by tags |
| `/recipes/search` | GET | Direct recipe search (query, cuisine, diet, intolerances, ingredients, max time) |
| `/quota` | GET | Remaining Spoonacular API quota |

### Example: `/chat` request

```json
{
  "message": "I have chicken, rice, and broccoli. What can I make?",
  "conversation_history": [],
  "context": {}
}
```

### Example: `/chat` response

```json
{
  "message": "Here are a few options using what you have...",
  "recipes": [ { "id": "12345", "title": "Chicken Broccoli Rice Bowl", "...": "..." } ],
  "context": { "ingredients": ["chicken", "rice", "broccoli"], "...": "..." },
  "quota_remaining": 148
}
```

---

## 🧪 Testing

Backend tests can be run from the `backend/` directory:

```bash
pytest test_chat.py
pytest test_search.py
pytest test_spoonacular.py
pytest test_full_integration.py
```

---

## ☁️ Deployment

- **Backend** deploys to [Render](https://render.com/) using `render.yaml`. Set `OPENROUTER_API_KEY`, `SPOONACULAR_API_KEY`, and `CORS_ORIGINS` (your Vercel URL) as environment variables in the Render dashboard.
- **Frontend** deploys to [Vercel](https://vercel.com/) using `vercel.json`. Set `NEXT_PUBLIC_API_URL` to your deployed backend URL.

---

## 📝 Notes

- The app is currently configured to use `google/gemma-3-27b-it:free` via OpenRouter as the underlying LLM (see `backend/config.py`) — swap `LLM_MODEL` to use a different model.
- `core/spoonacular.py` includes lightweight `RecipePreview` objects to minimize Spoonacular API calls; full recipe details are only fetched on demand via `/recipe/{id}/expand`.

---

## 📄 License

No license file is currently included in this repository. Add one (e.g. MIT) if you intend for others to reuse this code.
