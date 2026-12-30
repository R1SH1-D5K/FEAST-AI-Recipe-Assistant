"""Allergy safety must hold without any help from the LLM."""

import re

import pytest

from feast.allergens import ALLERGENS, classify
from feast.preferences import Preferences, lasting_restrictions, turn_restrictions
from feast.store import blocked_by, get_store

store = get_store()


@pytest.mark.parametrize("name, tag", [
    ("Strong white bread flour", "gluten"), ("Soy sauce", "gluten"), ("Coconut milk", None),
    ("Peanut butter", "peanut"), ("Butter beans", None), ("Oyster mushrooms", None),
    ("Oyster sauce", "shellfish"), ("Rice noodles", None), ("Egg noodles", "egg"),
    ("Eggplant", None), ("Worcestershire sauce", "fish"), ("Tahini", "sesame"),
    ("Ghee", "dairy"), ("Almond milk", "tree_nut"), ("Water chestnut", None),
    ("Cream of tartar", None), ("Buckwheat", None), ("Parmesan", "dairy"),
])
def test_ingredient_tags(name, tag):
    found = classify(name)
    assert not found.unknown
    allergens = found.contains & set(ALLERGENS)
    assert (tag in allergens) if tag else not allergens


def test_unknown_ingredient_is_never_called_safe():
    assert classify("dragon powder").unknown


def test_every_recipe_is_classified():
    assert all(r.fully_classified for r in store.recipes.values())


RAW_WORDS = {
    "peanut": r"peanut", "egg": r"\begg yolk|\begg white|(?<!flax )\beggs\b", "shellfish": r"prawn|shrimp|\bcrab\b",
    "fish": r"\bsalmon|\btuna\b|anchov", "sesame": r"sesame|tahini", "tree_nut": r"almond|walnut|cashew|pistachio",
    "dairy": r"cheddar|mozzarella|yog(h)?urt|double cream|parmesan", "gluten": r"\bbread\b|breadcrumb|spaghetti|soy sauce|couscous",
    "soy": r"\btofu|soy sauce", "mustard": r"mustard", "celery": r"\bcelery",
}


@pytest.mark.parametrize("allergen", ALLERGENS)
def test_no_blocked_word_survives_filtering(allergen):
    """Independent of the lexicon: plain word search over what we would show."""
    prefs = Preferences(allergies=[allergen])
    for r in store.recipes.values():
        if not blocked_by(r, prefs):
            names = " | ".join(i["name"].lower() for i in r.ingredients)
            hit = re.search(RAW_WORDS[allergen], names)
            assert not hit, f"{r.title}: {names}"


@pytest.mark.parametrize("text, expected", [
    ("I have a peanut allergy", {"peanut"}), ("I'm allergic to peanuts, how to make pad thai", {"peanut"}),
    ("I have an egg allergy, suggest dinner", {"egg"}), ("im allergic to nuts and dairy", {"tree_nut", "peanut", "dairy"}),
    ("My son is severely allergic to shellfish. What can we eat?", {"shellfish"}),
    ("I'm lactose intolerant", {"dairy"}), ("my wife is coeliac", {"gluten"}), ("I can't eat gluten", {"gluten"}),
    ("allergic to prawns", {"shellfish"}), ("nut and sesame allergies", {"tree_nut", "peanut", "sesame"}),
    ("I am allergic to eggs, milk, and soy but love curry", {"egg", "dairy", "soy"}),
    ("allergies: fish, mustard", {"fish", "mustard"}), ("I don't eat dairy", {"dairy"}),
    ("I have a severe tree nut allergy", {"tree_nut"}), ("I've got a wheat intolerance", {"gluten"}),
    ("She's egg-intolerant", {"egg"}), ("My daughter has a dairy allergy and I want pasta", {"dairy"}),
    ("cooking for someone who is peanut-allergic", {"peanut"}), ("I'm allergic to almonds", {"tree_nut"}),
    ("I'm not allergic to peanuts", set()), ("no allergies", set()), ("I love peanuts", set()),
    ("what is a common allergy?", set()), ("I have eggs and milk", set()), ("I want a quick dinner", set()),
])
def test_allergies_are_heard(text, expected):
    assert set(lasting_restrictions(text).allergies) == expected


@pytest.mark.parametrize("text, diets", [
    ("I'm vegan", ["vegan"]), ("we are vegetarian", ["vegetarian"]), ("I want a vegan curry", []),
    ("is this vegetarian?", []), ("I'm not vegan", []), ("I am a strict vegetarian", ["vegetarian"]),
    ("are there vegan recipes", []),
])
def test_lasting_diets(text, diets):
    assert lasting_restrictions(text).diets == diets


def test_unlisted_allergy_becomes_avoid_term():
    assert lasting_restrictions("I'm allergic to strawberries").avoid == ["strawberry"]
    assert lasting_restrictions("I don't eat pork").avoid == ["pork"]


def test_uncheckable_allergy_is_reported():
    assert store.uncheckable(Preferences(avoid=["sulphites", "strawberry"])) == ["sulphites"]


@pytest.mark.parametrize("text, allergies, diets", [
    ("I want a vegan curry", set(), ["vegan"]), ("gluten-free bread", {"gluten"}, []),
    ("pasta without cheese", {"dairy"}, []), ("dessert with no nuts", {"tree_nut", "peanut"}, []),
    ("a non-vegetarian feast", set(), []), ("no idea what to cook", set(), []), ("dairy free cake", {"dairy"}, []),
    ("without an oven", set(), []),
])
def test_one_off_limits(text, allergies, diets):
    found = turn_restrictions(text)
    assert set(found.allergies) == allergies and found.diets == diets and not found.avoid


def test_restrictions_hold_through_search():
    prefs = Preferences(allergies=["peanut", "shellfish"], diets=["vegetarian"], avoid=["mushroom"])
    result = store.search(prefs, query="pad thai noodles", limit=20)
    assert result.recipes
    for r in result.recipes:
        assert not blocked_by(r, prefs)
        assert not {"peanut", "shellfish", "meat"} & (r.contains | r.may_contain)
        assert "mushroom" not in str(r.ingredients).lower()


def test_filters_and_pantry():
    quick = store.search(Preferences(), query="soup", max_minutes=30, limit=10)
    assert quick.recipes and all(r.total_minutes <= 30 for r in quick.recipes)
    top = store.search(Preferences(), ingredients=["chicken", "rice", "broccoli"]).recipes[0]
    assert sum(w in str(top.ingredients).lower() for w in ("chicken", "rice", "broccoli")) >= 2
    assert {r.cuisine for r in store.search(Preferences(), cuisine="Italian", limit=10).recipes} == {"Italian"}
    impossible = store.search(Preferences(), query="soup", max_minutes=1)
    assert not impossible.recipes and "max_minutes" in impossible.note
