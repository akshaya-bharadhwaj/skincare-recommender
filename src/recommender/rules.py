"""Flag ingredients that people with sensitive skin or scalps often want to avoid.

These rules describe what is on a label. They do not say a product is safe for someone.
"""
import re
from dataclasses import dataclass

from .ingredients import normalize

GROUPS = {
    "fragrance": "Added fragrance",
    "scent_ingredient": "Scent chemical or flavor",
    "essential_oil": "Essential oil",
    "drying_alcohol": "Drying alcohol",
    "sulfate": "Sulfate cleanser",
}

# Strict "fragrance-free" also rules out scent that is listed under another name.
FRAGRANCE_FREE = {
    "strict": {"fragrance", "scent_ingredient", "essential_oil"},
    "label_only": {"fragrance"},
}

# Plants whose OIL is an essential oil. Their extracts and waters are not flagged, and carrier
# oils (coconut, jojoba, sunflower, rosehip) are deliberately missing.
_AROMATIC_PLANTS = (
    r"lav[ae]n?dula|lavender|melaleuca|tea tree|cajeput|mentha|\w*mint\b|eucalyptus|rosmarinus|rosemary"
    r"|citrus|orange|lemon|lime|grapefruit|bergamot|mandarin|tangerine|neroli|petitgrain|lemongrass"
    r"|cymbopogon|citronella|palmarosa|litsea|backhousia|pelargonium|geranium|cananga|ylang"
    r"|rosa damascena|rosa centifolia|\brose oil|jasmin\w*|salvia (?!hispanica)|\bsage|anthemis|chamomil\w*|matricaria"
    r"|pogostemon|patchouli|santalum|sandalwood|amyris|cedrus|cedar\w*|juniper\w*|cupressus|cypress"
    r"|boswellia|frankincense|commiphora|myrrh|eugenia|syzygium|clove|cinnamomum|cinnamon|cassia"
    r"|thymus|thyme|ocimum|basil|origanum|oregano|marjoram|vetiver\w*|zingiber|ginger|gaultheria"
    r"|wintergreen|foeniculum|fennel|pimpinella|illicium|anise|helichrysum|leptospermum|manuka|pinus|\bpine|abies|\bfir\b|camphor"
)

# Some soaps list the oil by plant name alone, such as "mentha piperita".
_BARE_PLANT = r"^(?:organic )?(?:mentha|lavandula|melaleuca|eucalyptus|pelargonium|rosmarinus|citrus|cymbopogon)(?: \w+){1,2}$(?<!extract)(?<!water)(?<!juice)(?<!powder)(?<!leaf)(?<!fruit)"

_RULES = {
    "fragrance": r"fragr[aáâ]n(?!s\b)|parf?um|perfum",
    "scent_ingredient": (
        r"linalo+l|linalyl|limonene|citronell?[oa]l|\bcitronel\b|geraniol|geranyl|eugen[oy]l|\bcitral\b|coumarin"
        r"|cinnamal(?:dehyde)?|cinnamyl alcohol|cinnamic aldehyde|farnesol|benzyl (?:salicylate|benzoate)"
        r"|isomethyl ?ionone|butylphenyl methylpropional|hydroxyisohexyl|hydroxycitronel|anise alcohol"
        r"|anisaldehyde|vanillin|heliotropin|\bflavou?rs?\b|\baroma\b"
    ),
    "essential_oil": rf"essential oil|{_BARE_PLANT}|\b(?:{_AROMATIC_PLANTS})\b.*\boils?\b",
    # Fatty alcohols (cetyl, cetearyl, stearyl) soften skin and must not match. Benzyl alcohol
    # and phenoxyethanol are mostly preservatives, so they are left out too.
    "drying_alcohol": r"^(?:organic |grain |ethyl |sugarcane |denatured )?alcohol$|alcohol denat|\bsd alcoh|isopropyl alcohol|(?<!oxy)\bethanol\b",
    # Not flagged: olefin sulfonates, sulfosuccinates, isethionates, behentrimonium methosulfate,
    # magnesium sulfate and cetearyl sulfate. They are different ingredients.
    "sulfate": r"(?:laur(?:yl|eth)|aureth|coco|cocoyl|pareth|myreth|trideceth|dodecanol|alkyl)[ -]sul(?:f|ph)ate",
}
_RULES = {group: re.compile(pattern) for group, pattern in _RULES.items()}
_NEGATED = re.compile(r"\b(?:no|without|zero|not|free of|free from)\b.*\b(?:added|fragrance|perfume|sulfate|alcohol|oil)|\b(?:fragrance|perfume|sulfate|alcohol|scent)[- ]free")


@dataclass(frozen=True)
class Flag:
    group: str
    ingredient: str
    position: int  # 1 = first on the label. Labels run from most to least, so later means less.


def flags(items):
    found = []
    for position, item in enumerate(items, start=1):
        # Look at bracketed text too: "Fragrance (Linalool, Citral)" names three things.
        text = re.sub(r"\s+", " ", item.lower())
        if _NEGATED.search(text):
            continue
        name = normalize(item)
        for group, rule in _RULES.items():
            if rule.search(text) or rule.search(name):
                found.append(Flag(group, item, position))
    return found


def check(items, avoid, confidence="high"):
    """Return (verdict, reasons) for the ingredient groups someone wants to avoid.

    'avoid'       a listed ingredient is in one of the groups
    'unverified'  nothing was found, but the list may be incomplete
    'ok'          a full label was read and nothing was found
    """
    unknown = set(avoid) - set(GROUPS)
    if unknown:
        raise ValueError(f"unknown ingredient groups: {sorted(unknown)}")
    reasons = [f for f in flags(items) if f.group in avoid]
    if reasons:
        return "avoid", reasons
    return ("ok" if confidence == "high" else "unverified"), []


# Labels can be out of date, so reviewers are a second check on "fragrance-free".
_PRAISE = r"good|great|nice|amazing|wonderful|heavenly|lovely|delicious|fantastic|incredible|divine|fresh|clean|strong|overpowering|overwhelming"
_MENTIONS_SCENT = re.compile(
    rf"(?:smells?|scent|fragrance|aroma)\s+(?:is |was |are )?(?:so |really |very |absolutely |just |pretty |super )*(?:{_PRAISE})"
    r"|(?:love|like|nice|great|good|pleasant|wonderful|amazing|strong|lovely|light|subtle|fresh)[ -](?:the |its |this )?(?:\w+ )?(?:smell|scent|fragrance|aroma)"
    r"|smells? like", re.I)
_DENIES_SCENT = re.compile(r"\b(?:no|not|without|zero|free)\b[^.]{0,25}(?:smell|scent|fragran)|n't[^.]{0,25}(?:smell|scent|fragran)", re.I)
_CLAIMS_UNSCENTED = re.compile(r"unscented|frag(?:rance)?[ -]free|no added scent", re.I)


def describes_scent(review):
    return bool(_MENTIONS_SCENT.search(review)) and not _DENIES_SCENT.search(review)


def reviewers_smell_it(title, scent_reviews, review_count):
    """True if enough reviewers describe a scent to doubt a clean ingredient list.

    Amazon pools reviews across versions, so an item sold as "unscented" can carry reviews of
    its scented version. Those titles are trusted when the ingredient list is also clean.
    """
    if _CLAIMS_UNSCENTED.search(title):
        return False
    return scent_reviews >= 3 and scent_reviews / review_count >= 0.15
