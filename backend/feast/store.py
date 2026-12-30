"""Recipe storage, safety filtering and search."""

import json
import random
import re
import sqlite3
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from .allergens import AVOID_GROUPS, tokens
from .preferences import Preferences

DATA = Path(__file__).resolve().parent.parent / "data"

REGIONS = {
    "asian": "Chinese Japanese Korean Thai Vietnamese Indian Indonesian Malaysian Filipino Singaporean Taiwanese Khmer Lao Burmese Pakistani Bengali Nepali Sri_Lankan Mongolian Bhutanese",
    "east asian": "Chinese Japanese Korean Taiwanese Mongolian",
    "southeast asian": "Thai Vietnamese Indonesian Malaysian Filipino Singaporean Khmer Lao Burmese",
    "south asian": "Indian Pakistani Bengali Nepali Sri_Lankan Bhutanese Maldivian Afghan",
    "mediterranean": "Italian Greek Spanish Turkish Lebanese Moroccan Tunisian Algerian Egyptian Cypriot Maltese Israeli Syrian Croatian Portuguese Albanian French",
    "middle eastern": "Lebanese Syrian Persian Iraqi Jordanian Israeli Turkish Saudi Yemeni Emirati Kuwaiti Omani Egyptian",
    "african": "Moroccan Tunisian Algerian Egyptian Ethiopian Nigerian Ghanaian Senegalese Kenyan South_African Tanzanian Cameroonian Ivorian Mozambican Malagasy Ugandan Zimbabwean Congolese Malian Sudanese Botswana Angola",
    "latin american": "Mexican Peruvian Brazilian Argentinian Colombian Chilean Venezuelan Bolivian Ecuadorian Cuban Uruguayan Paraguayan Guatemalan Honduran Nicaraguan Panamanian Costa_Rican Dominican",
    "caribbean": "Jamaican Cuban Dominican Trinidadian Barbados Aruba Bahamas Dominica Cayman_Islands Antigua_and_Barbuda",
    "scandinavian": "Swedish Norwegian Danish Finnish Icelandic",
    "eastern european": "Polish Russian Ukrainian Romanian Hungarian Czech Slovak Bulgarian Belarusian Moldovan Lithuanian Latvian Estonian",
}
CUISINE_ALIASES = {"cambodian": "khmer", "iranian": "persian", "usa": "american", "us": "american",
                   "english": "british", "scottish": "british", "argentine": "argentinian",
                   "bangladeshi": "bengali", "laotian": "lao", "nordic": "scandinavian"}


@dataclass(frozen=True)
class Recipe:
    id: str
    title: str
    summary: str
    cuisine: str
    category: str
    difficulty: str | None
    servings: int | None
    prep_minutes: int | None
    cook_minutes: int | None
    total_minutes: int | None
    calories: float | None
    nutrition: dict | None
    ingredients: list[dict]
    steps: list[str]
    image_url: str | None
    image_credit: str | None
    source: str
    source_url: str | None
    video_url: str | None
    contains: frozenset[str]
    may_contain: frozenset[str]
    diets: frozenset[str]
    fully_classified: bool
    ingredient_tokens: tuple[tuple[str, ...], ...]

    def card(self) -> dict:
        return {k: getattr(self, k) for k in (
            "id", "title", "summary", "cuisine", "category", "difficulty", "servings",
            "total_minutes", "calories", "image_url", "source")} | {"diets": sorted(self.diets)}

    def full(self) -> dict:
        return self.card() | {k: getattr(self, k) for k in (
            "prep_minutes", "cook_minutes", "nutrition", "ingredients", "steps",
            "image_credit", "source_url", "video_url")} | {
            "contains": sorted(self.contains), "may_contain": sorted(self.may_contain)}


@dataclass
class SearchResult:
    recipes: list[Recipe]
    total: int
    note: str = ""


def _has_phrase(haystack: tuple[str, ...], needle: tuple[str, ...]) -> bool:
    n = len(needle)
    return any(haystack[i:i + n] == needle for i in range(len(haystack) - n + 1))


def blocked_by(recipe: Recipe, prefs: Preferences) -> list[str]:
    """Every reason this recipe breaks the user's restrictions. Empty = allowed."""
    reasons = []
    tags = recipe.contains | recipe.may_contain
    if prefs.allergies and not recipe.fully_classified:
        reasons.append("has an ingredient we can't check")
    for allergen in prefs.allergies:
        if allergen in recipe.contains:
            reasons.append(f"contains {allergen.replace('_', ' ')}")
        elif allergen in recipe.may_contain:
            reasons.append(f"may contain {allergen.replace('_', ' ')}")
    for diet in prefs.diets:
        if diet not in recipe.diets:
            reasons.append(f"not {diet}")
    title = tuple(tokens(recipe.title))
    for term in prefs.avoid:
        needle = tuple(tokens(term))
        if term in AVOID_GROUPS and term in tags:
            reasons.append(f"contains {term}")
        elif needle and (_has_phrase(title, needle)
                         or any(_has_phrase(i, needle) for i in recipe.ingredient_tokens)):
            reasons.append(f"contains {term}")
    return reasons


class Store:
    def __init__(self, path: Path = DATA / "feast.db"):
        # Read-only and shared: serverless hosts only allow writes to /tmp.
        self.con = sqlite3.connect(f"{path.as_uri()}?mode=ro&immutable=1", uri=True, check_same_thread=False)
        self.con.row_factory = sqlite3.Row
        self.recipes = {r["id"]: self._load(r) for r in self.con.execute("SELECT * FROM recipes")}
        self.vocabulary = {t for r in self.recipes.values() for i in r.ingredient_tokens for t in i}
        self.cuisines = sorted({r.cuisine for r in self.recipes.values() if r.cuisine})

    @staticmethod
    def _load(row: sqlite3.Row) -> Recipe:
        d = dict(row)
        for key in ("ingredients", "steps", "nutrition", "contains", "may_contain", "diets"):
            d[key] = json.loads(d[key]) if d[key] else None
        for key in ("contains", "may_contain", "diets"):
            d[key] = frozenset(d[key])
        d["fully_classified"] = bool(d["fully_classified"])
        d["ingredient_tokens"] = tuple(tuple(tokens(i["name"])) for i in d["ingredients"])
        return Recipe(**d)

    def get(self, recipe_id: str) -> Recipe | None:
        return self.recipes.get(recipe_id)

    def uncheckable(self, prefs: Preferences) -> list[str]:
        """Avoid terms that match nothing we know, so filtering proves nothing."""
        return [a for a in prefs.avoid if a not in AVOID_GROUPS
                and not any(t in self.vocabulary for t in tokens(a))]

    def _keyword(self, query: str) -> list[str]:
        words = [w for w in re.findall(r"\w+", query.lower()) if len(w) > 1]
        if not words:
            return []
        match = " OR ".join(f'"{w}"' for w in dict.fromkeys(words))
        rows = self.con.execute(
            "SELECT id FROM recipes_fts WHERE recipes_fts MATCH ? "
            "ORDER BY bm25(recipes_fts, 0, 10, 3, 2, 1, 2) LIMIT 400", (match,))
        return [r["id"] for r in rows]

    def rank(self, query: str) -> list[str]:
        """Keyword search, blended with semantic search when it is available."""
        scores: dict[str, float] = {}
        lists = [self._keyword(query)]
        semantic = _semantic()
        if semantic:
            lists.append(semantic.search(query, 100))
        for ids in lists:
            for position, rid in enumerate(ids):
                scores[rid] = scores.get(rid, 0) + 1 / (20 + position)
        return sorted(scores, key=scores.get, reverse=True)

    def _cuisine_set(self, cuisine: str) -> set[str]:
        name = cuisine.lower().replace(" cuisine", "").strip()
        name = CUISINE_ALIASES.get(name, name)
        if name in REGIONS:
            return {c.replace("_", " ").lower() for c in REGIONS[name].split()}
        return {name}

    def search(
        self, prefs: Preferences, query: str = "", ingredients: list[str] | None = None,
        cuisine: str = "", category: str = "", max_minutes: int | None = None,
        max_calories: int | None = None, exclude_ids: set[str] = frozenset(), limit: int = 4,
    ) -> SearchResult:
        pool = [r for r in self.recipes.values() if r.id not in exclude_ids]
        allowed = [r for r in pool if not blocked_by(r, prefs)]

        # Ordinary filters. Unlike safety rules, the assistant may offer to relax these.
        filters = {}
        if cuisine:
            wanted = self._cuisine_set(cuisine)
            filters[f"cuisine={cuisine}"] = lambda r: r.cuisine.lower() in wanted
        if category:
            filters[f"category={category}"] = lambda r: r.category == category
        if max_minutes:
            filters[f"max_minutes={max_minutes}"] = \
                lambda r: r.total_minutes is not None and r.total_minutes <= max_minutes
        if max_calories:
            filters[f"max_calories={max_calories}"] = \
                lambda r: r.calories is not None and r.calories <= max_calories
        matches = [r for r in allowed if all(f(r) for f in filters.values())]

        pantry = [tuple(tokens(i)) for i in ingredients or [] if tokens(i)]
        ranked = self.rank(" ".join([query, *(ingredients or [])]).strip())
        position = {rid: i for i, rid in enumerate(ranked)}

        def used(r: Recipe) -> int:
            return sum(any(_has_phrase(i, p) for i in r.ingredient_tokens) for p in pantry)

        if query or pantry:
            matches = [r for r in matches if r.id in position or (pantry and used(r))]
            matches.sort(key=lambda r: (-used(r), position.get(r.id, 9999)))
        else:  # browsing: prefer complete recipes with a photo, vary the cuisines
            random.shuffle(matches)
            matches.sort(key=lambda r: (not r.image_url, r.total_minutes is None))
            seen: dict[str, int] = {}
            order = {}
            for r in matches:
                seen[r.cuisine] = seen.get(r.cuisine, 0) + 1
                order[r.id] = seen[r.cuisine]
            matches.sort(key=lambda r: order[r.id])

        note = ""
        if not matches:
            loosen = [name for name in filters
                      if any(all(f(r) for n, f in filters.items() if n != name) for r in allowed)]
            note = ("Nothing matched. Safety restrictions cannot be relaxed. "
                    + (f"Removing one of these would give results: {', '.join(loosen)}." if loosen
                       else "Try a broader query."))
        elif max_minutes or max_calories:
            note = "Recipes without a known time or calorie count were left out."
        return SearchResult(matches[:limit], len(matches), note)


@lru_cache(maxsize=1)
def _semantic():
    try:
        from .semantic import SemanticIndex
        return SemanticIndex(DATA)
    except (ImportError, FileNotFoundError):
        return None


@lru_cache(maxsize=1)
def get_store() -> Store:
    return Store()
