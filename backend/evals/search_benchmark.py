"""Compare keyword, semantic and blended search on labelled queries.

A query scores when a relevant recipe is in the top 4 (the cards a user sees).
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from feast import store as S  # noqa: E402

QUERIES = {  # query: pattern a relevant title or ingredient list must match
    "pad thai": r"pad thai", "carbonara": r"carbonara", "beef stew": r"beef.*stew|goulash|stroganoff|carbonade|bourguignon|beef",
    "chocolate cake": r"chocolate.*(cake|gateau)|gateau|brownie|sachertorte", "chicken curry": r"chicken.*curry|curry.*chicken|tikka|korma",
    "something warming for a cold night": r"soup|stew|broth|goulash|hotpot|casserole|chowder",
    "fizzy sweet fried dough": r"doughnut|donut|churro|beignet|puff puff|mandazi|timbits|buñuelo|loukoumades",
    "light refreshing summer salad": r"salad|gazpacho|tabbouleh", "cold tomato soup": r"gazpacho|salmorejo",
    "noodle soup": r"ramen|ph[oở]|laksa|noodle soup|noodles", "raw fish with citrus": r"ceviche|kinilaw|poke",
    "grilled meat on skewers": r"kebab|kabab|satay|shashlik|souvlaki|skewer|yakitori|mishkak|suya|brochette|anticucho",
    "stuffed dumplings": r"dumpling|pierogi|pelmeni|gyoza|momo|jiaozi|manti|wonton|ravioli|varen|khinkali",
    "layered pasta with meat sauce": r"lasagn|pastitsio", "chickpea dip": r"hummus|houmous",
    "aubergine bake": r"moussaka|parmigiana|aubergine|eggplant", "flat pancakes for breakfast": r"pancake|cr[eê]pe|blini|palatschinken",
    "spicy fermented cabbage": r"kimchi", "slow cooked pork": r"pork|carnitas|cochinita|lechon", "rice with seafood": r"paella|seafood|prawn.*rice|gambas",
    "eggs poached in tomato sauce": r"shakshuka|menemen|ranchero|egg", "cheesy potatoes": r"potato|gratin|tartiflette|aligot|llapingacho",
    "custard dessert": r"flan|custard|cr[eè]me|crema catalana|br[uû]l[eé]e|leche", "coffee flavoured dessert": r"tiramis|coffee",
    "lentil soup": r"lentil|dal|harira", "meat pie": r"pie|pasty|empanada", "fish and chips": r"fish.*chips|fish",
    "spicy sichuan tofu": r"mapo", "sushi rolls": r"sushi|gimbap|kimbap|maki", "apple dessert": r"apple|apfel",
    "honey pastry with nuts": r"baklava", "bread baked with cheese": r"khachapuri|cheese|pide",
    "beetroot soup": r"bor(s|t)|beetroot|saltibar|šaltibar|kholodnik", "stir fried vegetables": r"stir|chop suey|chow mein|vegetable",
    "lamb with rice": r"lamb|biryani|kabsa|mansaf|pulao|pilaf", "steamed buns": r"bao|bun|steamed",
    "creamy mushroom": r"mushroom|stroganoff", "corn wrapped in leaves": r"tamal|humita|pamonha",
    "banana dessert": r"banana|plantain", "crunchy fried chicken": r"chicken",
}


def main() -> None:
    store, semantic = S.get_store(), S._semantic()
    rankers = {
        "keyword": store._keyword,
        "semantic": (lambda q: semantic.search(q, 100)) if semantic else (lambda q: []),
        "blended": store.rank,
    }
    print(f"{len(QUERIES)} queries, {len(store.recipes)} recipes")
    for name, ranker in rankers.items():
        hits, first, missed = 0, 0, []
        for query, pattern in QUERIES.items():
            titles = [store.get(i).title for i in ranker(query)[:4]]
            good = [bool(re.search(pattern, t, re.I)) for t in titles]
            hits += any(good)
            first += bool(good and good[0])
            if not any(good):
                missed.append((query, titles))
        print(f"{name:9} hit@4 {hits / len(QUERIES):.0%}   hit@1 {first / len(QUERIES):.0%}")
        if "-v" in sys.argv:
            for m in missed:
                print("     missed", m)


if __name__ == "__main__":
    main()
