"""The tools the LLM can call, and the code that runs them."""

import json
from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, Field, ValidationError, field_validator

from .preferences import Diet, Preferences, resolve_restriction
from .store import Recipe, Store, blocked_by

MAX_CARDS = 6


class SearchArgs(BaseModel):
    query: str = Field("", max_length=200)
    ingredients: list[str] = Field([], max_length=12)
    cuisine: str = Field("", max_length=40)
    category: Literal["", "main", "soup", "salad", "side", "snack", "breakfast", "dessert", "bread", "sauce", "drink"] = ""
    diets: list[Diet] = []
    max_minutes: int | None = Field(None, ge=1, le=1440)
    max_calories: int | None = Field(None, ge=1, le=5000)
    new_only: bool = False

    @field_validator("*", mode="before")
    @classmethod
    def _null_means_default(cls, value, info):
        return cls.model_fields[info.field_name].get_default() if value is None else value


SEARCH = {
    "type": "function", "function": {
        "name": "search_recipes",
        "description": "Search the recipe database. Recipes that break the user's saved allergies, avoid list "
                       "or diets are removed automatically. Results appear to the user as cards.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string", "description": "Dish name or description, e.g. 'pad thai' or 'creamy mushroom soup'. "
                      "Food words only. Leave empty for a surprise."},
            "ingredients": {"type": "array", "items": {"type": "string"},
                            "description": "Ingredients the user has or wants to use, one item each."},
            "cuisine": {"type": "string", "description": "e.g. 'Italian', 'Thai', 'Middle Eastern'"},
            "category": {"type": "string", "enum": ["main", "soup", "salad", "side", "snack", "breakfast",
                                                     "dessert", "bread", "sauce", "drink"]},
            "diets": {"type": "array", "items": {"type": "string", "enum": [
                "vegetarian", "vegan", "pescatarian", "gluten-free", "dairy-free"]},
                "description": "Diets for this search only."},
            "max_minutes": {"type": "integer", "description": "Only when the user states a time limit. Never guess one."},
            "max_calories": {"type": "integer", "description": "Only when the user states a calorie limit. Never guess one."},
            "new_only": {"type": "boolean", "description": "Skip recipes already shown, for 'something else'."},
        }},
    },
}
OPEN = {
    "type": "function", "function": {
        "name": "open_recipe",
        "description": "Open one recipe on the user's screen with full ingredients and steps. Use when the user picks one.",
        "parameters": {"type": "object", "required": ["recipe_id"], "properties": {
            "recipe_id": {"type": "string", "description": "An id from search results or the shown list."}}},
    },
}
REMEMBER = {
    "type": "function", "function": {
        "name": "remember_restrictions",
        "description": "Save a lasting allergy, food to avoid, or diet of the user. Not for one-off wishes. "
                       "You can only add; the user removes them in the interface.",
        "parameters": {"type": "object", "properties": {
            "avoid": {"type": "array", "items": {"type": "string"},
                      "description": "Allergies, intolerances, religious limits or strong dislikes, e.g. 'peanut', 'pork', 'mushroom'"},
            "diets": {"type": "array", "items": {"type": "string", "enum": [
                "vegetarian", "vegan", "pescatarian", "gluten-free", "dairy-free"]}},
        }},
    },
}
TOOLS = [SEARCH, OPEN, REMEMBER]


@dataclass
class Turn:
    """Everything that can change while answering one message."""
    store: Store
    preferences: Preferences
    limits: Preferences  # one-off restrictions heard in this message
    shown: list[str]
    cards: list[Recipe] = field(default_factory=list)
    opened: Recipe | None = None
    events: list[tuple[str, object]] = field(default_factory=list)

    def run(self, name: str, arguments: str) -> str:
        handler = {"search_recipes": self._search, "open_recipe": self._open,
                   "remember_restrictions": self._remember}.get(name)
        if not handler:
            return json.dumps({"error": f"unknown tool {name}"})
        try:
            args = json.loads(arguments or "{}")
            if not isinstance(args, dict):
                raise ValueError("arguments must be an object")
            return json.dumps(handler(args), ensure_ascii=False)
        except (ValidationError, ValueError, TypeError) as error:
            return json.dumps({"error": f"bad arguments: {str(error)[:300]}"})

    def _search(self, raw: dict) -> dict:
        args = SearchArgs(**raw)
        prefs = self.preferences.merged(self.limits).merged(Preferences(diets=args.diets))
        exclude = {c.id for c in self.cards} | (set(self.shown) if args.new_only else set())
        result = self.store.search(
            prefs, args.query, args.ingredients, args.cuisine, args.category,
            args.max_minutes, args.max_calories, exclude)
        fresh = result.recipes[:MAX_CARDS - len(self.cards)]
        self.cards = fresh + self.cards  # the refined search is usually the better one
        if fresh:
            self.events.append(("recipes", [c.card() for c in self.cards]))
        return {
            "total_matches": result.total, "note": result.note,
            "recipes": [{
                "id": r.id, "title": r.title, "cuisine": r.cuisine, "summary": r.summary[:200],
                "minutes": r.total_minutes, "servings": r.servings, "calories": r.calories,
                "ingredients": [i["name"] for i in r.ingredients][:20],
            } for r in fresh],
        }

    def _open(self, raw: dict) -> dict:
        recipe = self.store.get(str(raw.get("recipe_id", "")))
        if not recipe:
            return {"error": "No recipe with that id. Use search_recipes first."}
        reasons = blocked_by(recipe, self.preferences.merged(self.limits))
        if reasons:
            return {"error": "Not opened: it breaks the user's restrictions.", "reasons": reasons}
        self.opened = recipe
        self.events.append(("recipe", recipe.full()))
        return describe(recipe)

    def _remember(self, raw: dict) -> dict:
        before = self.preferences
        found = Preferences(diets=raw.get("diets") or [])
        for item in raw.get("avoid") or []:
            found = found.merged(resolve_restriction(str(item)))
        # A gluten allergy already covers "gluten-free"; two chips would only confuse.
        allergies = before.allergies + found.allergies
        found.diets = [d for d in found.diets if d.removesuffix("-free") not in allergies]
        self.preferences = before.merged(found)
        if self.preferences != before:
            self.events.append(("preferences", self.preferences.model_dump()))
        return {"saved": self.preferences.model_dump(),
                "cannot_check": self.store.uncheckable(self.preferences)}


def describe(recipe: Recipe) -> dict:
    """Full recipe text for the LLM."""
    def line(i: dict) -> str:
        unit = {"toTaste": "to taste", "piece": None}.get(i["unit"], i["unit"])
        amount = " ".join(str(x) for x in (i["quantity"], unit) if x is not None)
        return " ".join(x for x in (amount, i["name"], f"({i['note']})" if i["note"] else "") if x)
    return {
        "id": recipe.id, "title": recipe.title, "cuisine": recipe.cuisine, "servings": recipe.servings,
        "total_minutes": recipe.total_minutes, "nutrition_per_serving": recipe.nutrition,
        "contains": sorted(recipe.contains), "may_contain": sorted(recipe.may_contain),
        "ingredients": [line(i) for i in recipe.ingredients],
        "steps": [f"Step {n}: {s}" for n, s in enumerate(recipe.steps, 1)],
    }
