"""Raw reviews (24 million) -> data/processed/reviews.parquet, only for our products.

Reviewer IDs are dropped: we don't need them, and review text is later sent to an LLM.
"""
import gzip
import hashlib
import html
import json
import re
from pathlib import Path

import pandas as pd

RAW, OUT = Path("data/raw"), Path("data/processed")
PRODUCT = re.compile(rb'"parent_asin": "([^"]+)"')
MIN_CHARS = 20


def clean(text):
    text = html.unescape(re.sub(r"<br\s*/?>", " ", text or ""))
    text = re.sub(r"\[\[VIDEOID:[^\]]*\]\]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def main():
    wanted = {p.encode() for p in pd.read_parquet(OUT / "products.parquet", columns=["product_id"]).product_id}
    rows, seen, found = [], set(), 0
    with gzip.open(RAW / "reviews.jsonl.gz", "rb") as f:
        for line in f:
            m = PRODUCT.search(line)
            if not m or m.group(1) not in wanted:
                continue
            found += 1
            r = json.loads(line)
            text = clean(r["text"])
            key = (r["parent_asin"], r["user_id"], text)
            if len(text) < MIN_CHARS or key in seen:
                continue
            seen.add(key)
            raw_id = f"{r['parent_asin']}{r['user_id']}{r['timestamp']}{text}"
            rows.append({
                "review_id": hashlib.sha1(raw_id.encode()).hexdigest()[:12],
                "product_id": r["parent_asin"], "rating": int(r["rating"]),
                "title": clean(r["title"]), "text": text,
                "date": pd.Timestamp(r["timestamp"], unit="ms").date(),
                "helpful_votes": r["helpful_vote"], "verified_purchase": r["verified_purchase"],
            })
    df = pd.DataFrame(rows)
    assert df.review_id.is_unique
    df.to_parquet(OUT / "reviews.parquet", index=False)
    print(f"reviews found {found:,}, kept {len(df):,} for {df.product_id.nunique():,} products")


if __name__ == "__main__":
    main()
