"""Rules for which products are in scope, what type they are, and which are duplicates."""
import re

MIN_RATINGS = 50
SCOPE = {
    "Skin Care": {"Face", "Body", "Lip Care", "Eyes", "Sunscreens & Tanning Products", "Maternity"},
    "Hair Care": {"Shampoo & Conditioner", "Styling Products", "Hair Treatment Oils", "Hair Masks",
                  "Hair Loss Products", "Scalp Treatments"},
}
# One listing, several products: we can't tell whose ingredient list it is.
_SET = re.compile(r"\b(?:kit|(?:gift|travel|value) set|set of|bundle|combo|duo|trio|[2-9][- ]piece|[2-9]\s?pc)\b", re.I)
_PAIR = re.compile(r"\b(?:shampoo|cleanser)\s*(?:and|&|\+)\s*(?:conditioner|toner)\b", re.I)
_TWO_IN_ONE = re.compile(r"\b[2-5]\s?-?\s?in\s?-?\s?(?:1|one)\b", re.I)
_SIZE = re.compile(r"\(?\bpacks? of \d+\)?|\b\d+[- ](?:pack|count|ct)\b|\b\d+(?:\.\d+)?\s*(?:fl\.?\s*)?(?:oz|ounces?|ml|g|grams?|l|liters?)\b\.?", re.I)

# Not a sensible recommendation for an everyday skincare app, whatever the ingredients say.
_EXCLUDED = re.compile(r"slimming|diarrhea|fat[- ]burn|cellulite|breast (?:enlarg|enhanc|size|lift|firm)|lift the breast|pheromone|(?:skin )?(?:bleach|whiten|lighten)ing", re.I)

# First match wins, so specific types come before general ones.
TYPE_RULES = {
    "Hair Care": [
        ("dry shampoo", r"dry shampoo"),
        ("leave-in", r"leave[- ]?in|detangl"),
        ("scalp treatment", r"scalp (?:treatment|oil|serum|scrub|care|tonic|relief|spray)|hair loss|regrowth|minoxidil"),
        ("shampoo", r"shampoo|co-?wash|cleansing condition"),
        ("hair mask", r"mask|masque|deep condition|hair treatment"),
        ("conditioner", r"conditioner|cream rinse"),
        ("styling", r"\bgel\b|edge control|pomade|mousse|styling"),
        ("hair oil or serum", r"\boil\b|serum"),
        ("styling", r"gel|mousse|spray|pomade|wax|cream|paste|clay|edge|styl|foam|curl|putty|lotion"),
    ],
    "Skin Care": [
        ("lip care", r"\blips?\b|chapstick"),
        ("sunscreen", r"\bspf\b|sunscreen|sunblock|sun ?screen"),
        ("self tanner", r"self[- ]?tan|tanning|bronz"),
        ("eye care", r"\beyes?\b"),
        ("body wash or soap", r"body wash|shower|bath|hand (?:soap|wash)|\bsoap\b|\bbar\b|bubble"),
        ("mask", r"\bmasks?\b|masque|peel[- ]?off"),
        ("exfoliant", r"scrub|exfoliat|\bpeel|polish"),
        ("cleanser", r"cleans|face wash|facial wash|micellar|makeup remover|\bwash\b"),
        ("toner", r"toner|astringent|witch hazel|essence|mist"),
        ("acne treatment", r"acne|blemish|benzoyl|salicylic|pimple"),
        ("moisturizer", r"moisturi[sz]er|lotion"),
        ("serum or face oil", r"serum|ampoule|\boil\b|retinol"),
        ("moisturizer", r"moistur|lotion|cream|creme|crème|balm|butter|hydrat|gel|ointment|emulsion"),
    ],
}
TYPE_RULES = {g: [(n, re.compile(p, re.I)) for n, p in rules] for g, rules in TYPE_RULES.items()}


def in_scope(categories):
    return len(categories) > 2 and categories[2] in SCOPE.get(categories[1], ())


def is_set(title):
    if _TWO_IN_ONE.search(title):  # "2-in-1 shampoo & conditioner" is one product
        return bool(re.search(r"\bkit\b|\bset\b", title, re.I))
    return bool(_SET.search(title) or _PAIR.search(title))


def is_excluded(title):
    return bool(_EXCLUDED.search(title))


def product_type(group, title, categories=()):
    """Use the title first, then Amazon's most specific category."""
    for text in (title, " ".join(reversed(categories[2:]))):
        for name, pattern in TYPE_RULES[group]:
            if pattern.search(text):
                return name
    return "other"


def duplicate_key(brand, title):
    """Same brand and title once pack counts and sizes are removed."""
    title = _SIZE.sub(" ", title.lower())
    words = re.findall(r"[a-z0-9]+", f"{(brand or '').lower()} {title}")
    return " ".join(words)


def barcodes(details):
    """UPC/EAN codes without leading zeros, so 12- and 13-digit forms match."""
    found = []
    for key in ("UPC", "EAN", "GTIN"):
        found += [c.lstrip("0") for c in re.findall(r"\d{8,14}", str(details.get(key, "")))]
    return found
