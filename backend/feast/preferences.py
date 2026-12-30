"""What the user told us to respect, and rules for hearing it reliably.

The LLM can add restrictions through a tool, but a missed allergy is dangerous,
so the user's own words are also scanned here with plain rules. Restrictions
can only be removed by the user, in the interface, never by the LLM.
"""

import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from .allergens import ALLERGENS, AVOID_GROUPS, classify, tokens

Allergen = Literal[
    "gluten", "dairy", "egg", "peanut", "tree_nut", "soy",
    "fish", "shellfish", "sesame", "mustard", "celery",
]
Diet = Literal["vegetarian", "vegan", "pescatarian", "gluten-free", "dairy-free"]


class Preferences(BaseModel):
    allergies: list[Allergen] = []
    avoid: list[str] = Field(default=[], max_length=30)
    diets: list[Diet] = []

    @field_validator("allergies", "diets", mode="after")
    @classmethod
    def _unique(cls, value):
        return list(dict.fromkeys(value))

    @field_validator("avoid", mode="after")
    @classmethod
    def _tidy(cls, value):
        cleaned = (re.sub(r"[^\w\s'-]", "", v).strip().lower()[:40] for v in value)
        return [v for v in dict.fromkeys(cleaned) if v]

    def merged(self, other: "Preferences") -> "Preferences":
        return Preferences(
            allergies=self.allergies + other.allergies,
            avoid=self.avoid + other.avoid,
            diets=self.diets + other.diets,
        )

    def is_empty(self) -> bool:
        return not (self.allergies or self.avoid or self.diets)


_ALIASES = {
    "lactose": ["dairy"], "milk protein": ["dairy"], "casein": ["dairy"],
    "nut": ["tree_nut", "peanut"], "tree nut": ["tree_nut"],
    "coeliac": ["gluten"], "celiac": ["gluten"], "crustacean": ["shellfish"],
    "mollusc": ["shellfish"], "lupin": ["peanut"], "groundnut": ["peanut"],
}
_FILLER = {
    "a", "an", "the", "all", "any", "most", "to", "my", "some", "kind", "of",
    "type", "is", "am", "are", "have", "has", "had", "got", "with", "severe",
    "severely", "bad", "mild", "serious", "very", "really", "highly", "food",
    "product", "thing", "anything", "everything", "i", "he", "she", "they",
    "we", "both", "also", "and", "or", "strong", "known", "deadly", "her", "his",
    "containing", "it", "other", "raw", "cooked", "due", "because", "for",
}
_STOP = (r"(?=[.;:!?\n]|$|\b(?:but|so|what|how|can|could|please|suggest|show|give|"
         r"because|though|although|that|which|who|when|if|then|need|want|"
         r"looking|i['’]?m|i|we|he|she|they|is|are|do|does|tonight|today|unless|while)\b)")


def resolve_restriction(phrase: str) -> Preferences:
    """Map 'peanuts' to an allergen, or keep 'strawberries' as an avoid term."""
    words = [w for w in tokens(phrase) if w not in _FILLER]
    if not words or len(words) > 4:
        return Preferences()
    term = " ".join(words)
    if term in _ALIASES:
        return Preferences(allergies=_ALIASES[term])
    if term.replace(" ", "_") in ALLERGENS:
        return Preferences(allergies=[term.replace(" ", "_")])
    if term in AVOID_GROUPS:
        return Preferences(avoid=[term])
    tags = classify(term).contains
    allergens = [a for a in ALLERGENS if a in tags]
    if allergens:
        return Preferences(allergies=allergens)
    return Preferences(avoid=[term])


def _split(text: str) -> list[str]:
    return re.split(r",|/|&|\band\b|\bor\b|\bas well as\b|\bplus\b", text)


def _collect(chunks: list[str], known_only: bool = False) -> Preferences:
    found = Preferences()
    for chunk in chunks:
        for part in _split(chunk):
            item = resolve_restriction(part)
            if known_only:
                item = Preferences(
                    allergies=item.allergies,
                    avoid=[a for a in item.avoid if a in AVOID_GROUPS],
                )
            found = found.merged(item)
    return found


def lasting_restrictions(text: str) -> Preferences:
    """Allergies, intolerances and diets stated as facts about a person."""
    t = text.lower().replace("’", "'")
    t = re.sub(r"-(?=allerg|intoleran)", " ", t)
    t = re.sub(r"\b(?:not|isn't|aren't|no longer|never been)\s+(?:\w+\s+)?allergic\b[^.;!?\n,]*", " ", t)
    t = re.sub(r"\bno\s+(?:known\s+)?(?:food\s+)?(?:allerg\w+|intoleran\w+)", " ", t)

    chunks = re.findall(r"\ballergic\s+to\s+(.+?)" + _STOP, t)
    chunks += re.findall(r"\bintoleran\w+\s+to\s+(.+?)" + _STOP, t)
    chunks += re.findall(r"\ballerg(?:y|ies)\s*(?:to|:|are|is)\s+(.+?)" + _STOP, t)
    chunks += re.findall(
        r"\b(?:can't|cannot|can not|cant|unable to|not allowed to|don't|do not|doesn't|never)\s+"
        r"(?:eat|have|tolerate|digest)\s+(.+?)" + _STOP, t)
    # "a peanut and egg allergy", "nut-allergic", "lactose intolerant"
    for before in re.findall(
            r"((?:[\w'-]+(?:\s*,\s*|\s+)){1,7}?)(?:allerg(?:y|ies|ic)(?!\s+to)|intoleran(?:t|ce|ces)(?!\s+to))\b", t):
        before = re.split(
            r"\b(?:have|has|had|having|got|with|i'm|im|am|is|are|of|severe|bad|serious|"
            r"my|his|her|their|our|a|an|the|for|what about|about)\b", before)[-1]
        chunks.append(before)
    found = _collect(chunks)

    if re.search(r"\bc(?:o)?eliac\b", t):
        found = found.merged(Preferences(allergies=["gluten"]))
    diets = []
    for diet in ("vegetarian", "vegan", "pescatarian"):
        if re.search(rf"\b(?:i'm|im|i am|we're|we are|he's|she's|is|are|as|being|been|gone|went|go)\s+"
                     rf"(?:a\s+|an\s+|all\s+|both\s+|strictly\s+|strict\s+)*{diet}s?\b"
                     rf"(?!\s+(?:recipe|dish|meal|option|version|food|friendly))", t) \
                and not re.search(rf"\bnot\s+(?:a\s+)?{diet}|\b(?:is|are)\s+(?:this|that|it|these|there)\b[^.!]*{diet}"
                                  rf"|\b(?:this|that|it|recipe|dish)\s+(?:is\s+)?{diet}", t):
            diets.append(diet)
    return found.merged(Preferences(diets=diets))


def turn_restrictions(text: str) -> Preferences:
    """Limits that apply to this request only ("a vegan curry, no peanuts")."""
    t = text.lower().replace("’", "'")
    chunks = re.findall(r"\b([a-z]+(?:\s+nut)?)[\s-]free\b", t)
    chunks += re.findall(r"\b(?:no|without|avoid|avoiding|hold the|minus|free of)\s+(.+?)" + _STOP, t)
    found = _collect([c for c in chunks if c not in ("sugar", "fat", "guilt", "hassle", "stress", "gluten or dairy")],
                     known_only=True)
    if "gluten or dairy free" in t or "gluten and dairy free" in t:
        found = found.merged(Preferences(allergies=["gluten", "dairy"]))
    diets = [d for d in ("vegetarian", "vegan", "pescatarian")
             if re.search(rf"(?<!non-)(?<!non )(?<!not )\b{d}\b", t)]
    if re.search(r"\bplant[- ]based\b", t):
        diets.append("vegan")
    if re.search(r"\b(?:veggie|meatless|meat-free)\b(?!\s+burger)", t):
        diets.append("vegetarian")
    return found.merged(Preferences(diets=diets))
