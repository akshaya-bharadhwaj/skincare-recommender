"""Turn messy label text into an ordered list of ingredients, or a reason it was rejected.

A list is only useful for "is this fragrance-free?" if it is complete, so the parser
rejects anything that looks cut off, partial, or like marketing copy.
"""
import re
from collections import Counter

MIN_ITEMS = 6
MIN_KNOWN_SHARE = 0.6
MIN_EXACT_SHARE = 0.5

# Word pieces that show up in cosmetic (INCI) ingredient names.
_PIECES = re.compile(
    r"aqua|water|glycer|methicone|siloxane|phenoxyethanol|cetearyl|cetyl|stear|tocopher"
    r"|sodium|potassium|xanthan|carbomer|citric|extract|\boil\b|butter|parfum|fragrance|limonene"
    r"|linalool|citronell|geraniol|panthenol|glycol|propanediol|capryl|polysorbate|\bpeg-|\bppg-"
    r"|polyquaternium|cocamid|sulfate|sulphate|benzoate|sorbate|edta|hyaluron|niacinamide|allantoin"
    r"|paraben|alcohol|trimonium|hydroxide|chloride|hydrolyzed|\bwax\b|cera alba|lecithin|squal"
    r"|ethanolamine|petrolatum|paraffin|titanium dioxide|zinc oxide|glucoside|betaine|acrylate"
    r"|polymer|juice|ferment|isothiazolinone|retin|ascorb|\bacid\b|\bci \d{5}|\bmica\b|isopropyl"
    r"|palmit|myrist|laur|silica|\burea\b|menthol|sucrose|kaolin|bentonite|iron oxide|\bgum\b",
    re.I,
)
_HEADER = re.compile(r"(?:(?:full|inactive|other|all)\s+)?ingr[eé]dients?(?:\s+list)?\s*(?:\(inci\))?\s*[:\-–]\s*", re.I)
_CUT_OFF = re.compile(r"see more|…|\.\.\.\s*$", re.I)
_CLAIM = re.compile(r"^(?:free (?:from|of)|formulated without|without|no|never|zero)\b", re.I)
_LEAD_IN = re.compile(r"^(?:[-–]\s*|(?:active |inactive )?(?:ingr[eé]dients?|contains)\b[^:]{0,25}:\s*)+", re.I)
# Commas split items, except inside brackets or in chemical names such as 1,2-hexanediol.
_SPLIT = re.compile(r"(?<!\d),(?![^()\[\]]*[)\]])|,(?!\d)(?![^()\[\]]*[)\]])|[;•·|]")
# What usually follows the last ingredient.
_AFTER_LIST = re.compile(r"\n|\.\s+(?=[A-Z][a-z]|\w+ \w+ \w+ )|\s(?=(?:directions|warnings?|how to use|made in|caution)\b)", re.I)


def normalize(item):
    """Lower-case, drop bracketed notes and symbols: 'Water (Aqua)*' -> 'water'."""
    item = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", item.lower())
    item = re.sub(r"[*†‡®™_]+", " ", item)
    return re.sub(r"\s+", " ", item).strip(" .:;-–/()[]")


def split_items(text):
    return [i for i in (p.strip(" .\n\t*") for p in _SPLIT.split(text)) if i]


def build_vocabulary(texts, min_products=10):
    """Names that appear in at least `min_products` Open Beauty Facts lists."""
    counts = Counter()
    for text in texts:
        counts.update({normalize(i) for i in split_items(text)})
    return {n for n, c in counts.items() if c >= min_products and 2 < len(n) < 60 and len(n.split()) <= 6}


def is_known(item, vocabulary=frozenset()):
    name = normalize(item)
    if not name or len(name) > 80 or len(name.split()) > 8:
        return False
    return name in vocabulary or bool(_PIECES.search(name))


def check(items, vocabulary=frozenset()):
    """Return 'ok' or the reason this is not a complete ingredient list."""
    if len(items) < MIN_ITEMS:
        return "too short"
    if _CLAIM.match(items[0]):
        return "claims, not ingredients"
    if not is_known(items[0], vocabulary):
        return "does not start with an ingredient"
    if sum(is_known(i, vocabulary) for i in items) / len(items) < MIN_KNOWN_SHARE:
        return "mostly not ingredients"
    names = [normalize(i) for i in items]
    in_order = sum(a <= b for a, b in zip(names, names[1:])) / (len(names) - 1)
    if in_order > 0.85:
        # Real labels go by amount. A-to-Z order means a store's keyword tags, which are partial.
        return "alphabetical tags"
    return "ok"


def _read_list(text, vocabulary):
    """Read items from the start of `text`, stopping where the list turns into prose."""
    if _CUT_OFF.search(text):
        first_cut = _CUT_OFF.search(text).start()
        ended = _AFTER_LIST.search(text)
        if not ended or ended.start() > first_cut:
            return [], "cut off"
    end = _AFTER_LIST.search(text)
    items = split_items(text[: end.start()] if end else text)
    if items:
        items[0] = _LEAD_IN.sub("", items[0])
    while items and not is_known(items[-1], vocabulary):
        items.pop()
    return items, check(items, vocabulary)


def confidence(items, vocabulary=None):
    """'high' if the list looks like a full label, 'low' if it may only name the highlights.

    Short lists such as "shea butter, coconut oil, argan oil" can be a complete balm or
    just the marketing highlights of a cream. We can't tell, so we never use a low-confidence
    list to say that something is absent (for example, "fragrance-free").
    """
    if vocabulary:
        # Badly scanned photos give names like "behestrimonium methoute". If most names are not
        # exact matches, something worth avoiding could be hidden in the garbled part.
        exact = sum(normalize(i) in vocabulary for i in items) / len(items)
        if exact < MIN_EXACT_SHARE:
            return "low"
    first_is_name = len(normalize(items[0]).split()) <= 5
    return "high" if len(items) >= 10 and first_is_name else "low"


def parse(text, vocabulary=frozenset(), needs_header=True):
    """Return (items, status). `needs_header=False` for fields that only hold ingredients."""
    if not text or not text.strip():
        return [], "no text"
    starts = [m.end() for m in _HEADER.finditer(text)]
    if not needs_header:
        starts.insert(0, 0)
    if not starts:
        return [], "no ingredient section"
    results = [_read_list(text[s : s + 6000].lstrip(), vocabulary) for s in starts]
    good = [r for r in results if r[1] == "ok"]
    if good:
        return max(good, key=lambda r: len(r[0]))
    order = ["cut off", "alphabetical tags"]
    results.sort(key=lambda r: order.index(r[1]) if r[1] in order else len(order))
    return [], results[0][1]
