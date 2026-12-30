"""Build data/feast.db from the two open recipe sources.

    python scripts/build_db.py            # uses data/raw if already downloaded
    python scripts/build_db.py --refresh  # downloads everything again

Sources (see DATA_LICENSES.md):
  * UniTools recipes  CC BY-SA 4.0
  * TheMealDB         official API, content reusable with a link back
"""

import argparse
import difflib
import json
import re
import sqlite3
import string
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from feast.allergens import ALLERGENS, DIET_EXCLUDES, classify, classify_steps, tokens  # noqa: E402

RAW = ROOT / "data" / "raw"
DB = ROOT / "data" / "feast.db"
UNITOOLS = "https://theunitools.com/data/unitools-recipes-v1.json"
MEALDB = "https://www.themealdb.com/api/json/v1/1/search.php?f="

MEALDB_CATEGORY = {"dessert": "dessert", "side": "side", "starter": "snack", "breakfast": "breakfast"}

SCHEMA = """
CREATE TABLE recipes (
    id TEXT PRIMARY KEY, title TEXT NOT NULL, summary TEXT, cuisine TEXT,
    category TEXT, difficulty TEXT, servings INTEGER, prep_minutes INTEGER,
    cook_minutes INTEGER, total_minutes INTEGER, calories REAL, nutrition TEXT,
    ingredients TEXT NOT NULL, steps TEXT NOT NULL, image_url TEXT,
    image_credit TEXT, source TEXT NOT NULL, source_url TEXT, video_url TEXT,
    contains TEXT NOT NULL, may_contain TEXT NOT NULL, diets TEXT NOT NULL,
    fully_classified INTEGER NOT NULL
);
CREATE VIRTUAL TABLE recipes_fts USING fts5(
    id UNINDEXED, title, ingredients, cuisine, category, summary,
    tokenize = 'porter unicode61 remove_diacritics 2'
);
"""


def download(refresh: bool) -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    jobs = [("unitools.json", UNITOOLS)]
    jobs += [(f"mealdb_{c}.json", MEALDB + c) for c in string.ascii_lowercase]

    def fetch(job):
        name, url = job
        path = RAW / name
        if path.exists() and not refresh:
            return
        response = httpx.get(url, timeout=60, follow_redirects=True)
        response.raise_for_status()
        response.json()  # fail now rather than cache an error page
        path.write_bytes(response.content)

    with ThreadPoolExecutor(6) as pool:
        list(pool.map(fetch, jobs))


def clean(text) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def split_steps(text: str) -> list[str]:
    lines = [clean(x) for x in re.split(r"[\r\n]+", text or "")]
    steps = []
    for line in lines:
        line = re.sub(r"^(step\s*\d+\s*[:.\-]?|\d+\s*[.):]|[▢•*\-–])\s*", "", line, flags=re.I)
        if len(line) > 2 and not re.fullmatch(r"[\d\W]+", line):
            steps.append(line)
    if len(steps) == 1 and len(steps[0]) > 350:  # one wall of text
        sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z])", steps[0])
        steps = [" ".join(sentences[i:i + 2]) for i in range(0, len(sentences), 2)]
    return steps


def from_unitools(data: dict) -> list[dict]:
    countries = {c["code"]: c for c in data["countries"]}
    out = []
    for r in data["recipes"]:
        country = countries[r["country"]]
        n, photo = r["nutritionPerServing"], r.get("photo") or {}
        out.append({
            "id": f"ut-{r['slug']}", "title": clean(r["name"]["en"]),
            "summary": clean(r["summary"]["en"]),
            "cuisine": country["cuisine"]["en"].removesuffix(" cuisine"), "category": r["category"],
            "difficulty": r["difficulty"], "servings": r["baseServings"],
            "prep_minutes": r["prepMinutes"], "cook_minutes": r["cookMinutes"],
            "nutrition": n, "calories": n["calories"],
            "ingredients": [{
                "name": i["name"]["en"], "quantity": i["quantity"], "unit": i["unit"],
                "note": (i.get("note") or {}).get("en"), "scaling": i["scaling"],
            } for i in r["ingredients"]],
            "steps": [clean(s["text"]["en"] if "text" in s else s["en"]) for s in r["steps"]],
            "image_url": photo.get("url"),
            "image_credit": f"{photo['author']}, {photo['license']}" if photo else None,
            "source": "UniTools", "source_url": "https://theunitools.com",
            "video_url": None, "stated_diets": set(r["diets"]),
        })
    return out


def from_mealdb(meals: list[dict]) -> list[dict]:
    countries = json.loads((RAW / "unitools.json").read_text("utf-8"))["countries"]
    names = {c["name"]["en"]: c["cuisine"]["en"].removesuffix(" cuisine") for c in countries}
    out = []
    for m in meals:
        ingredients = []
        for i in range(1, 21):
            name = clean(m.get(f"strIngredient{i}"))
            if name:
                ingredients.append({
                    "name": name, "quantity": None, "unit": None, "scaling": None,
                    "note": clean(m.get(f"strMeasure{i}")) or None,
                })
        steps = split_steps(m.get("strInstructions"))
        if not ingredients or not steps:
            continue
        image = m.get("strMealThumb")
        place = clean(m.get("strCountry") or m.get("strArea"))
        out.append({
            "id": f"md-{m['idMeal']}", "title": clean(m["strMeal"]), "summary": "",
            "cuisine": names.get(place, place),
            "category": MEALDB_CATEGORY.get(clean(m.get("strCategory")).lower(), "main"), "difficulty": None,
            "servings": None, "prep_minutes": None, "cook_minutes": None,
            "nutrition": None, "calories": None, "ingredients": ingredients,
            "steps": steps, "image_url": f"{image}/medium" if image else None,
            "image_credit": "TheMealDB" if image else None, "source": "TheMealDB",
            "source_url": f"https://www.themealdb.com/meal/{m['idMeal']}",
            "video_url": m.get("strYoutube") or None, "stated_diets": None,
        })
    return out


def tag(recipe: dict) -> None:
    contains, maybe, unknown = set(), set(), []
    names = [i["name"] for i in recipe["ingredients"]]
    for name in names:
        t = classify(name)
        contains |= t.contains
        maybe |= t.maybe
        unknown += t.unknown
    # Things only mentioned in the title or method count as "may contain".
    maybe |= classify_steps([recipe["title"], *recipe["steps"]], names)
    maybe -= contains

    found, diets = contains | maybe, set()
    if not unknown:
        diets = {d for d, banned in DIET_EXCLUDES.items() if not found & banned}
        if "gluten" not in found:
            diets.add("gluten-free")
        if "dairy" not in found:
            diets.add("dairy-free")
        stated = recipe["stated_diets"]
        if stated is not None:  # never claim more than the source does
            if "vegan" in stated:
                stated |= {"vegetarian", "dairy-free"}
            if "vegetarian" in stated:
                stated |= {"pescatarian"}
            diets = {d for d in diets if d in stated or d == "dairy-free"}
    recipe.update(contains=contains, may_contain=maybe, diets=diets, unknown=unknown)


def dedupe(recipes: list[dict]) -> list[dict]:
    """Earlier entries win, so UniTools (richer data) goes first."""
    kept, seen = [], []
    for r in recipes:
        key = " ".join(sorted(tokens(re.sub(r"\(.*?\)", "", r["title"]))))
        if any(difflib.SequenceMatcher(None, key, k).ratio() > 0.94
               for k in seen if abs(len(k) - len(key)) < 4):
            continue
        seen.append(key)
        kept.append(r)
    return kept


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh", action="store_true")
    download(parser.parse_args().refresh)

    unitools = from_unitools(json.loads((RAW / "unitools.json").read_text("utf-8")))
    meals = {}
    for path in sorted(RAW.glob("mealdb_*.json")):
        for meal in json.loads(path.read_text("utf-8"))["meals"] or []:
            meals[meal["idMeal"]] = meal
    mealdb = from_mealdb(list(meals.values()))
    recipes = dedupe(unitools + mealdb)
    for r in recipes:
        tag(r)

    DB.unlink(missing_ok=True)
    con = sqlite3.connect(DB)
    con.executescript(SCHEMA)
    for r in recipes:
        times = [t for t in (r["prep_minutes"], r["cook_minutes"]) if t is not None]
        row = {
            **{k: r[k] for k in (
                "id", "title", "summary", "cuisine", "category", "difficulty", "servings",
                "prep_minutes", "cook_minutes", "calories", "image_url", "image_credit",
                "source", "source_url", "video_url")},
            "total_minutes": sum(times) if times else None,
            "nutrition": json.dumps(r["nutrition"]) if r["nutrition"] else None,
            "ingredients": json.dumps(r["ingredients"], ensure_ascii=False),
            "steps": json.dumps(r["steps"], ensure_ascii=False),
            "contains": json.dumps(sorted(r["contains"])),
            "may_contain": json.dumps(sorted(r["may_contain"])),
            "diets": json.dumps(sorted(r["diets"])),
            "fully_classified": int(not r["unknown"]),
        }
        con.execute(f"INSERT INTO recipes ({','.join(row)}) VALUES ({','.join('?' * len(row))})",
                    list(row.values()))
        con.execute("INSERT INTO recipes_fts VALUES (?,?,?,?,?,?)", (
            r["id"], r["title"], ", ".join(i["name"] for i in r["ingredients"]),
            r["cuisine"], r["category"], r["summary"]))
    con.commit()
    con.execute("VACUUM")
    con.close()

    print(f"{len(unitools)} UniTools + {len(mealdb)} TheMealDB -> {len(recipes)} unique recipes")
    print(f"not fully classified: {sum(bool(r['unknown']) for r in recipes)}")
    for a in ALLERGENS:
        ok = sum(not r["unknown"] and a not in r["contains"] | r["may_contain"] for r in recipes)
        print(f"  safe without {a:<10} {ok}")
    for d in (*DIET_EXCLUDES, "gluten-free", "dairy-free"):
        print(f"  {d:<13} {sum(d in r['diets'] for r in recipes)}")


if __name__ == "__main__":
    main()
