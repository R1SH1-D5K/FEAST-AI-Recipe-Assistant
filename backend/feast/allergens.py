"""Deterministic allergen and diet tagging.

Allergy filtering is a safety feature, so it never depends on the LLM. Every
ingredient is broken into known phrases from lexicon.txt. If any word is left
over, the ingredient is "unclassified" and treated as unsafe for all allergies.
"""

import re
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

ALLERGENS = (
    "gluten", "dairy", "egg", "peanut", "tree_nut", "soy",
    "fish", "shellfish", "sesame", "mustard", "celery",
)
# Categories people ask to avoid that are not allergens.
AVOID_GROUPS = ("pork", "beef", "meat", "alcohol")

DIET_EXCLUDES = {
    "vegetarian": {"meat", "pork", "beef", "fish", "shellfish", "animal"},
    "vegan": {"meat", "pork", "beef", "fish", "shellfish", "animal",
              "animal_product", "dairy", "egg"},
    "pescatarian": {"meat", "pork", "beef", "animal"},
}

LEXICON_PATH = Path(__file__).with_name("lexicon.txt")


@dataclass
class Tags:
    contains: set[str] = field(default_factory=set)
    maybe: set[str] = field(default_factory=set)
    unknown: list[str] = field(default_factory=list)

    @property
    def all(self) -> set[str]:
        return self.contains | self.maybe


_IRREGULAR = {
    "chillies": "chilli", "chilies": "chili", "cookies": "cookie",
    "digestives": "digestive", "chives": "chive", "cloves": "clove",
    "olives": "olive", "endives": "endive", "fries": "fries",
}


def _stem(word: str) -> str:
    if word in _IRREGULAR:
        return _IRREGULAR[word]
    if len(word) <= 3 or word.endswith("ss"):
        return word
    if word.endswith("ies"):
        return word[:-3] + "y"
    if word.endswith("ves"):
        return word[:-3] + "f"
    if word.endswith(("oes", "ches", "shes")):
        return word[:-2]
    if word.endswith("s"):
        return word[:-1]
    return word


def tokens(text: str) -> list[str]:
    text = text.lower().replace("ı", "i").replace("ß", "ss")
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"['’]s?\b", "", text)
    return [_stem(w) for w in re.findall(r"[a-z]+|\d+", text)]


@lru_cache(maxsize=1)
def _lexicon() -> tuple[dict[tuple[str, ...], frozenset[str]], set[str], int]:
    phrases: dict[tuple[str, ...], frozenset[str]] = {}
    words: set[str] = set()
    for line in LEXICON_PATH.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        tags, _, items = line.partition(" : ")
        for item in items.split(","):
            key = tuple(tokens(item))
            if not key:
                continue
            if tags == "word":
                words.update(key if len(key) == 1 else ())
                if len(key) > 1:
                    phrases.setdefault(key, frozenset())
            else:
                phrases[key] = frozenset(() if tags == "safe" else tags.split())
    return phrases, words, max(len(k) for k in phrases)


def classify(text: str) -> Tags:
    """Tag one ingredient name (or a block of prose)."""
    phrases, words, longest = _lexicon()
    toks, result, i = tokens(text), Tags(), 0
    while i < len(toks):
        for size in range(min(longest, len(toks) - i), 0, -1):
            tags = phrases.get(tuple(toks[i:i + size]))
            if tags is not None:
                for tag in tags:
                    if tag.endswith("?"):
                        result.maybe.add(tag[:-1])
                    else:
                        result.contains.add(tag)
                i += size
                break
        else:
            if toks[i] not in words:
                result.unknown.append(toks[i])
            i += 1
    result.maybe -= result.contains
    return result


# Words that are usually verbs, shapes or tools in cooking instructions.
_PROSE_IGNORE = {
    "toast", "seed", "dough", "pastry", "chip", "heart", "vegetable", "herb",
    "seasoning", "bun", "cake", "pancake", "meat", "rib", "nut", "loaf", "port",
    "biscuit", "cookie", "chuck", "flank", "skirt", "dripping", "malt", "oat",
}


def classify_steps(steps: list[str], ingredient_names: list[str]) -> set[str]:
    """Find allergens that only appear in the method ("serve with naan").

    A phrase is skipped when its main word is already in the ingredient list,
    because the ingredient itself has been classified more precisely.
    """
    phrases, _, longest = _lexicon()
    listed = {tok for name in ingredient_names for tok in tokens(name)}
    found: set[str] = set()
    toks, i = tokens(" . ".join(steps)), 0
    while i < len(toks):
        for size in range(min(longest, len(toks) - i), 0, -1):
            key = tuple(toks[i:i + size])
            tags = phrases.get(key)
            if tags is not None:
                if key[-1] not in listed and not (size == 1 and key[0] in _PROSE_IGNORE):
                    found.update(t for t in tags if not t.endswith("?"))
                i += size
                break
        else:
            i += 1
    return found
