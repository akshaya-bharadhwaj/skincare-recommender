"""Products + reviews -> vectors for search. The slowest step, but it only runs once.

Finished batches are saved, so you can stop it and start again without losing work.
"""
import hashlib
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, "src")
from recommender import rules
from recommender.embed import embed_passages

DATA = Path("data/processed")
BATCHES = DATA / "embedding_batches"
POSITIVE, CRITICAL = 12, 6  # reviews kept per product
CONCERNS = re.compile(
    r"sensitive|scalp|itch|irritat|burn|sting|rash|redness|break ?out|broke out|dry|flak|dandruff"
    r"|eczema|rosacea|psoriasis|scent|smell|fragran|perfum|greasy|oily|acne|allerg|frizz|curl", re.I)


def choose_reviews(reviews):
    """Most useful reviews first: on topic, found helpful, and long enough to say something."""
    usefulness = (2 * reviews.text.str.contains(CONCERNS).astype(int)
                  + np.log1p(reviews.helpful_votes.clip(lower=0))
                  + (reviews.text.str.len() >= 80).astype(int))
    r = reviews.assign(usefulness=usefulness, critical=reviews.rating <= 3)
    r = r.sort_values(["usefulness", "review_id"], ascending=[False, True])
    place = r.groupby(["product_id", "critical"]).cumcount()
    return r[place < np.where(r.critical, CRITICAL, POSITIVE)].drop(columns=["usefulness", "critical"])


def embed_batch(texts):
    path = BATCHES / (hashlib.sha1("\n".join(texts).encode()).hexdigest() + ".npy")
    if not path.exists():
        part = path.with_suffix(".part.npy")
        np.save(part, embed_passages(texts, batch_size=8, threads=1))
        part.rename(path)
    return np.load(path)


def embed_all(texts):
    """One process per CPU core. Similar lengths go together, so short texts aren't padded."""
    BATCHES.mkdir(exist_ok=True)
    order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
    batches = [[texts[i] for i in order[j : j + 256]] for j in range(0, len(order), 256)]
    with ProcessPoolExecutor() as pool:
        done = np.concatenate(list(pool.map(embed_batch, batches)))
    vectors = np.empty_like(done)
    vectors[order] = done
    return vectors


def main():
    products = pd.read_parquet(DATA / "products.parquet")
    reviews = pd.read_parquet(DATA / "reviews.parquet")
    chosen = choose_reviews(reviews)
    print(f"embedding {len(products):,} products and {len(chosen):,} reviews")

    about = products.listing_text.str.replace(r"\s+", " ", regex=True).str[:600]
    products["search_text"] = products.title + ". " + products.product_type + ". " + about
    # Uses every review, not just the ones chosen for search.
    scent = reviews.text.map(rules.describes_scent).groupby(reviews.product_id).agg(["sum", "count"])
    products["scent_reviews"] = products.product_id.map(scent["sum"]).fillna(0).astype(int)
    products["review_count"] = products.product_id.map(scent["count"]).fillna(0).astype(int)
    vectors = {
        "products": embed_all(products.search_text.tolist()),
        "reviews": embed_all((chosen.title + ". " + chosen.text.str[:400]).tolist()),
    }
    np.savez(DATA / "vectors.npz", **{k: v.astype(np.float16) for k, v in vectors.items()})
    products.drop(columns="listing_text").to_parquet(DATA / "products_index.parquet", index=False)
    chosen.to_parquet(DATA / "reviews_index.parquet", index=False)


if __name__ == "__main__":
    main()
