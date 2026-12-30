# Recipe data licences

The MIT licence in [LICENSE](LICENSE) covers FEAST's code. It does not cover the recipes in `backend/data/feast.db`.

| Source | Recipes from | Terms |
|---|---|---|
| UniTools | [theunitools.com](https://theunitools.com) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/): credit "UniTools — theunitools.com" and share adaptations under the same licence |
| TheMealDB | [themealdb.com](https://www.themealdb.com) | [TheMealDB terms](https://www.themealdb.com/terms_of_use.php): name and link the source; an app-store release needs a paid key |

**What FEAST changed:** `backend/scripts/build_db.py` merges the two sources, removes duplicates, normalises
cuisine and category names, and adds allergen and diet tags worked out from the ingredients and steps.
The UniTools-derived part of the database is shared under CC BY-SA 4.0.

**Photos** are loaded from their original addresses and keep their own licences. Each recipe page shows the
photo credit supplied by its source.
