"""Uses tiny made-up products and vectors, so it runs without the data or the model."""
import numpy as np
import pandas as pd
import pytest

from recommender.bm25 import BM25, tokenize
from recommender.search import Request, Searcher, ingredient_tier

BASE = ["Water", "Glycerin"]


def product(pid, extra=(), price=10.0, kind="moisturizer", confidence="high", scent_reviews=0):
    return {"product_id": pid, "title": f"{pid} cream", "group": "Skin Care", "product_type": kind,
            "price_2023": price, "avg_rating": 4.5, "rating_count": 100, "ingredients": BASE + list(extra),
            "list_confidence": confidence,
            "scent_reviews": scent_reviews, "review_count": 100, "search_text": f"{pid} cream for dry skin"}


@pytest.fixture
def searcher():
    products = pd.DataFrame([
        product("plain"), product("limonene", ["Limonene"]), product("perfumed", ["Fragrance"]),
        product("garbled", confidence="low"), product("pricey", price=60.0), product("unpriced", price=None),
        product("sulfate", ["Sodium Lauryl Sulfate"], kind="cleanser"),
    ])
    reviews = pd.DataFrame({
        "review_id": list("abcd"), "product_id": ["plain"] * 4, "rating": [5, 5, 4, 1],
        "title": "", "text": ["one", "two", "three", "bad"]})
    review_vectors = np.array([[1, 0], [1, 0], [1, 0], [0, 1]], dtype=np.float32)
    return Searcher(products, reviews, np.ones((7, 2), dtype=np.float32), review_vectors,
                    lambda text: np.array([1, 0], dtype=np.float32))


def ids(results):
    return [r.product["product_id"] for r in results]


def test_budget_excludes_expensive_and_unpriced(searcher):
    found = ids(searcher.search(Request("cream", max_price=25), k=10))
    assert "pricey" not in found and "unpriced" not in found and "plain" in found


def test_strict_matches_come_first_and_warned_ones_fill_the_gap(searcher):
    results = searcher.search(Request("cream", fragrance_free=True, max_price=25, product_types=["moisturizer"]), k=3)
    assert ids(results) == ["plain", "limonene"]
    assert results[0].warnings == []
    assert results[1].warnings == ["contains Limonene"]


def test_fragranced_and_unverified_never_appear_as_fragrance_free(searcher):
    found = ids(searcher.search(Request("cream", fragrance_free=True), k=10))
    assert "perfumed" not in found and "garbled" not in found


def test_reviews_can_overrule_a_clean_label():
    assert ingredient_tier(product("x", scent_reviews=40), Request("", fragrance_free=True))[0] == 1
    unscented = product("Unscented", scent_reviews=40)
    assert ingredient_tier(unscented, Request("", fragrance_free=True))[0] == 0


def test_other_groups_are_always_strict(searcher):
    assert "sulfate" not in ids(searcher.search(Request("cream", avoid={"sulfate"}), k=10))


def test_nothing_fits_returns_empty(searcher):
    assert searcher.search(Request("cream", max_price=1)) == []


def test_evidence_includes_a_critical_review(searcher):
    assert 1 in list(searcher.evidence("cream", "plain", k=3).rating)


def test_bm25_prefers_the_rare_word():
    scores = BM25(["dry skin cream", "dry skin oat cream", "dry skin gel"]).scores("oat cream")
    assert scores.argmax() == 1 and scores[2] == 0


def test_plurals_match():
    assert tokenize("Shampoos") == tokenize("shampoo")
