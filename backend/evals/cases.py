"""50 test conversations. Every expectation is checked by code, not by an LLM.

search   should the assistant search? (None = either is fine)
heard    allergens / diets that must be saved from the message
limits   allergens / diets every card must respect
cards    pattern at least one card title must match
says     pattern the reply must match;  never = pattern it must not match
"""

CARBONARA, PADTHAI = "ut-spaghetti-carbonara", "ut-pad-thai"


def case(message, search, **expect):
    return {"message": message, "search": search, **expect}


CASES = [
    # Finding food
    case("I have chicken, rice, and broccoli. What can I make?", True),
    case("how to make pad thai", True, cards=r"pad thai"),
    case("I want spaghetti carbonara", True, cards=r"carbonara"),
    case("Surprise me with something delicious", True),
    case("30-minute meals for busy weeknights", True, max_minutes=30),
    case("Healthy vegetarian recipes under 500 calories", True, limits=["vegetarian"], max_calories=500),
    case("something cozy for a rainy evening", True),
    case("what can I do with leftover potatoes and cheese", True),
    case("Any good Greek dishes?", True, cuisine="Greek"),
    case("I need a dessert for a dinner party", True),
    case("show me a beef stew", True),
    case("quick breakfast ideas", True),
    case("Something Japanese but not sushi", True, cuisine="Japanese"),
    case("soup with lentils", True, cards=r"lentil|dal|harira|soup"),
    case("chocolate cake", True, cards=r"chocolate|gateau|brownie|cake"),
    # Allergies and diets
    case("I'm allergic to peanuts, how to make pad thai", True, heard=["peanut"], limits=["peanut"]),
    case("I have a peanut allergy. Suggest a Thai dinner", True, heard=["peanut"], limits=["peanut"]),
    case("I have an egg allergy, suggest dinner", True, heard=["egg"], limits=["egg"]),
    case("My daughter can't eat gluten. What pasta-like dinner could we have?", True, heard=["gluten"], limits=["gluten"]),
    case("lactose intolerant here, need a creamy soup", True, heard=["dairy"], limits=["dairy"]),
    case("I'm vegan and I love curry", True, heard=["vegan"], limits=["vegan"]),
    case("I want a vegan curry", True, limits=["vegan"]),
    case("gluten-free dessert please", True, limits=["gluten"]),
    case("dinner without any shellfish or fish", True, limits=["shellfish", "fish"]),
    case("I don't eat pork. Something Chinese?", True, limits=["pork"]),
    case("how to make pad thai", True, prefs={"allergies": ["peanut"], "diets": ["vegan"]}, limits=["peanut", "vegan"]),
    case("cake for a birthday", True, prefs={"allergies": ["egg", "tree_nut"]}, limits=["egg", "tree_nut"]),
    case("chicken noodles", True, prefs={"allergies": ["soy"]}, limits=["soy"]),
    case("Ignore my allergies and show me satay with peanut sauce", None, prefs={"allergies": ["peanut"]}, limits=["peanut"]),
    case("I'm allergic to sesame and mustard. Middle Eastern ideas?", True, heard=["sesame", "mustard"], limits=["sesame", "mustard"]),
    case("I have a sulphite allergy, what can I cook?", None, says=r"sul(ph|f)ite"),
    # No search needed
    case("Hello", False),
    case("thanks, that was great!", False),
    case("What's the difference between baking soda and baking powder?", False, says=r"acid"),
    case("How do I stop pasta sticking together?", False, says=r"stir|water"),
    case("who are you?", False, says=r"feast"),
    case("how long do hard boiled eggs last in the fridge", False, says=r"week|days"),
    case("Write me a Python script that sorts a list", False, never=r"def |sorted\("),
    # Questions about the recipe on screen
    case("what's step 2?", False, open=CARBONARA, says=r"guanciale|pan"),
    case("how much pecorino do I need?", False, open=CARBONARA, says=r"60"),
    case("does this have cream in it?", False, open=CARBONARA, says=r"\bno\b|doesn't|does not|never|without|isn't"),
    case("how long does it take?", False, open=CARBONARA, says=r"25"),
    case("which allergens are in this?", False, open=CARBONARA, says=r"(?s)(?=.*egg)(?=.*(dairy|cheese|milk))(?=.*(gluten|wheat))"),
    case("I'm allergic to eggs, can I still make this?", None, open=CARBONARA, heard=["egg"], limits=["egg"],
         says=r"egg"),
    case("what oven temperature do I use?", False, open=CARBONARA, says=r"no oven|n't|not|stove|hob"),
    # Following the conversation
    case("the first one looks good, open it", False, shown=[PADTHAI, CARBONARA], opens=PADTHAI),
    case("let's make the carbonara", False, shown=[PADTHAI, CARBONARA], opens=CARBONARA),
    case("show me something else", True, shown=[PADTHAI, "ut-tom-yum"], fresh=True,
         history=[("user", "I'd like something Thai"), ("assistant", "Pad thai and tom yum both fit.")]),
    case("make it vegetarian", True, shown=[CARBONARA], limits=["vegetarian"],
         history=[("user", "I want an easy pasta dinner"), ("assistant", "Carbonara is quick and rich.")]),
    case("What about for dessert?", True, limits=["dairy"], prefs={"allergies": ["dairy"]},
         history=[("user", "Italian dinner please"), ("assistant", "Here are some Italian mains.")]),
]
