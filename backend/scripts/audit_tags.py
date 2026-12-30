"""Compare our allergen/diet tags with the labels the sources ship with."""

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from build_db import RAW, from_mealdb, from_unitools, tag  # noqa: E402
from feast.allergens import DIET_EXCLUDES, classify, classify_steps  # noqa: E402

RULES = {**DIET_EXCLUDES, "gluten-free": {"gluten"}}


def main() -> None:
    recipes = from_unitools(json.loads((RAW / "unitools.json").read_text("utf-8")))
    print("UniTools: source label vs our tags")
    for diet, banned in RULES.items():
        rows = Counter()
        for r in recipes:
            names = [i["name"] for i in r["ingredients"]]
            tags = [classify(n) for n in names]
            hard = set().union(*(t.contains for t in tags)) & banned
            soft = (set().union(*(t.maybe for t in tags)) | classify_steps(r["steps"], names)) & banned
            stated = r["stated_diets"]
            says = diet in stated or (diet == "vegetarian" and "vegan" in stated) \
                or (diet == "pescatarian" and stated & {"vegan", "vegetarian"})
            rows["stated" if says else "not stated", "hard" if hard else "soft" if soft else "clear"] += 1
            if says and hard:
                print(f"  CONFLICT {diet}: {r['title']}", [n for n, t in zip(names, tags) if t.contains & banned])
            if not says and not hard and not soft:
                print(f"  we'd allow, source doesn't say {diet}: {r['title']}: {', '.join(names)[:150]}")
        print(f"  {diet}: {dict(rows)}")
    meals = [m for p in RAW.glob("mealdb_*.json") for m in json.loads(p.read_text("utf-8"))["meals"] or []]
    print("TheMealDB: dishes in the Vegetarian/Vegan categories that we do not tag that way")
    category = {f"md-{m['idMeal']}": m["strCategory"].lower() for m in meals}
    for r in from_mealdb(meals):
        diet = category[r["id"]]
        if diet in ("vegetarian", "vegan"):
            tag(r)
            if diet not in r["diets"]:
                bad = (r["contains"] | r["may_contain"]) & DIET_EXCLUDES[diet]
                print(f"  {r['title']}: {sorted(bad)}")


if __name__ == "__main__":
    main()
