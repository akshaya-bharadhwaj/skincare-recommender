"""Raw Amazon metadata + Open Beauty Facts -> data/processed/products.parquet"""
import csv
import gzip
import json
import re
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

sys.path.insert(0, "src")
from recommender import catalog, ingredients

RAW, OUT = Path("data/raw"), Path("data/processed")
RATINGS = re.compile(r'"rating_number": (\d+)')


def load_open_beauty_facts():
    csv.field_size_limit(10**9)
    texts = {}
    with gzip.open(RAW / "open_beauty_facts.csv.gz", "rt", encoding="utf-8", errors="replace") as f:
        for row in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            text = row.get("ingredients_text") or ""
            if text.count(",") >= 5:
                texts[row["code"].lstrip("0")] = text
    return texts


def amazon_products():
    with gzip.open(RAW / "meta.jsonl.gz", "rt", encoding="utf-8") as f:
        for line in f:
            # Cheap checks before the slow JSON parse: there are a million lines.
            m = RATINGS.search(line)
            if not m or int(m.group(1)) < catalog.MIN_RATINGS or ' Care", "' not in line:
                continue
            product = json.loads(line)
            if catalog.in_scope(product["categories"]):
                yield product


def to_price(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def main():
    obf = load_open_beauty_facts()
    vocabulary = ingredients.build_vocabulary(obf.values())
    funnel, rejected, rows = Counter(), Counter(), []

    for p in amazon_products():
        funnel["1 in scope, 50+ ratings"] += 1
        listing = "\n".join(p["features"] + p["description"])
        items, status = ingredients.parse(listing, vocabulary)
        source = "amazon"
        if status != "ok":
            rejected[status] += 1
            code = next((c for c in catalog.barcodes(p["details"]) if c in obf), None)
            if code:
                items, status = ingredients.parse(obf[code], vocabulary, needs_header=False)
                source = "open_beauty_facts"
                rejected[f"OBF: {status}"] += 1
        if status != "ok":
            continue
        funnel["2 complete ingredient list"] += 1
        if catalog.is_set(p["title"]):
            continue
        funnel["3 single product, not a set"] += 1
        if catalog.is_excluded(p["title"]):
            continue
        funnel["4 slimming, whitening etc. removed"] += 1
        group = p["categories"][1]
        rows.append({
            "product_id": p["parent_asin"], "title": p["title"].strip(), "brand": p["store"] or "",
            "group": group, "product_type": catalog.product_type(group, p["title"], p["categories"]),
            "price_2023": to_price(p["price"]), "avg_rating": p["average_rating"],
            "rating_count": p["rating_number"], "ingredient_source": source, "ingredients": items,
            "list_confidence": ingredients.confidence(items, vocabulary),
            "listing_text": listing,
        })

    df = pd.DataFrame(rows).sort_values("rating_count", ascending=False)
    df = df[~pd.Series([catalog.duplicate_key(b, t) for b, t in zip(df.brand, df.title)], index=df.index).duplicated()]
    funnel["5 duplicates removed"] = len(df)

    OUT.mkdir(parents=True, exist_ok=True)
    df.to_parquet(OUT / "products.parquet", index=False)
    print("vocabulary", len(vocabulary))
    for name, n in sorted(funnel.items()):
        print(f"{name}: {n:,}")
    print("rejected:", dict(rejected.most_common()))
    print(df.groupby(["group", "product_type"]).size().to_string())
    print(df.groupby(["group", "list_confidence"]).size().to_string())
    print(df.ingredient_source.value_counts().to_string(), "\npriced", df.price_2023.notna().sum())


if __name__ == "__main__":
    main()
