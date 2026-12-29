"""Find products: filter first, then rank by meaning, keywords and rating. No LLM here."""
from dataclasses import dataclass, field
import threading

import numpy as np
import pandas as pd

from . import rules
from .bm25 import BM25

RRF_K = 60  # standard constant for combining rankings
WEIGHTS = {"product": 1.0, "reviews": 1.0, "keywords": 1.0, "rating": 0.5}


@dataclass
class Request:
    text: str
    group: str | None = None               # "Skin Care" or "Hair Care"
    product_types: list[str] = field(default_factory=list)
    max_price: float | None = None
    fragrance_free: bool = False
    avoid: set[str] = field(default_factory=set)  # other groups, such as {"sulfate"}


@dataclass
class Result:
    product: dict
    score: float
    warnings: list[str]  # why a product isn't a strict fragrance-free match


def _points(values):
    """Turn scores into rank points (reciprocal rank fusion), so different scales can be added."""
    ranks = np.empty(len(values))
    ranks[np.argsort(-values, kind="stable")] = np.arange(1, len(values) + 1)
    return 1 / (RRF_K + ranks)


def ingredient_tier(product, request):
    """Return (tier, warnings): 0 = fits, 1 = fits by its label but has other scent, None = no."""
    items, confidence = product["ingredients"], product["list_confidence"]
    if request.avoid and rules.check(items, request.avoid, confidence)[0] != "ok":
        return None, []
    if not request.fragrance_free:
        return 0, []
    verdict, scents = rules.check(items, rules.FRAGRANCE_FREE["strict"], confidence)
    smelled, reviews = product["scent_reviews"], product["review_count"]
    doubt = []
    if rules.reviewers_smell_it(product["title"], smelled, reviews):
        doubt = [f"{smelled:,} of {reviews:,} reviews describe a scent, so the ingredient list may be out of date"]
    if verdict == "ok":
        return (1, doubt) if doubt else (0, [])
    if rules.check(items, rules.FRAGRANCE_FREE["label_only"], confidence)[0] == "ok":
        return 1, [f"contains {', '.join(dict.fromkeys(f.ingredient for f in scents))}"] + doubt
    return None, []


_ONE_AT_A_TIME = threading.Lock()


class Searcher:
    def __init__(self, products, reviews, product_vectors, review_vectors, embed_query):
        self.products = products.reset_index(drop=True)
        self.reviews = reviews.reset_index(drop=True)
        self.product_vectors, self.review_vectors = product_vectors, review_vectors
        self.embed_query = embed_query
        self.keywords = BM25(self.products["search_text"])
        # A few 5-star ratings shouldn't beat thousands of 4.6s, so pull small counts to the mean.
        mean, prior = self.products.avg_rating.mean(), 200
        n = self.products.rating_count
        self.rating = ((self.products.avg_rating * n + mean * prior) / (n + prior)).to_numpy()
        self.review_rows = self.reviews.groupby("product_id").indices

    @classmethod
    def load(cls, folder="data/processed"):
        from .embed import embed_query
        vectors = np.load(f"{folder}/vectors.npz")
        return cls(pd.read_parquet(f"{folder}/products_index.parquet"),
                   pd.read_parquet(f"{folder}/reviews_index.parquet"),
                   vectors["products"], vectors["reviews"], embed_query)

    def _review_scores(self, similarity):
        """Average of each product's three closest reviews. One lucky match isn't enough."""
        scores = np.zeros(len(self.products))
        for i, pid in enumerate(self.products.product_id):
            rows = self.review_rows.get(pid)
            if rows is not None:
                scores[i] = np.sort(similarity[rows])[-3:].sum() / 3
        return scores

    def search(self, request, k=3, weights=WEIGHTS):
        with _ONE_AT_A_TIME:  # visitors take turns (well under a second each), so memory stays low
            return self._search(request, k, weights)

    def _search(self, request, k, weights):
        p = self.products
        keep = np.ones(len(p), dtype=bool)
        if request.group:
            keep &= (p.group == request.group).to_numpy()
        if request.product_types:
            keep &= p.product_type.isin(request.product_types).to_numpy()
        if request.max_price is not None:  # a product with no known price can't meet a budget
            keep &= (p.price_2023 <= request.max_price).to_numpy()
        candidates = []
        for i in np.flatnonzero(keep):
            tier, warnings = ingredient_tier(p.iloc[i], request)
            if tier is not None:
                candidates.append((i, tier, warnings))
        if not candidates:
            return []

        rows = np.array([c[0] for c in candidates])
        query = self.embed_query(request.text)
        signals = {
            "product": self.product_vectors[rows] @ query,
            "reviews": self._review_scores(self.review_vectors @ query)[rows],
            "keywords": self.keywords.scores(request.text)[rows],
            "rating": self.rating[rows],
        }
        score = sum(weights.get(name, 0) * _points(values) for name, values in signals.items())
        # Strict matches always come first. Warned products only fill the gaps that are left.
        order = sorted(range(len(rows)), key=lambda j: (candidates[j][1], -score[j]))
        return [Result(p.iloc[rows[j]].to_dict(), float(score[j]), candidates[j][2]) for j in order[:k]]

    def evidence(self, text, product_id, k=3):
        """The closest positive reviews plus the closest critical one, so both sides are shown."""
        rows = self.review_rows.get(product_id)
        if rows is None:
            return self.reviews.iloc[[]]
        similarity = self.review_vectors[rows] @ self.embed_query(text)
        ranked = rows[np.argsort(-similarity)]
        critical = [r for r in ranked if self.reviews.rating[r] <= 3][:1]
        positive = [r for r in ranked if self.reviews.rating[r] > 3]
        other = [r for r in ranked if r not in critical and self.reviews.rating[r] <= 3]
        rest = (positive + other)[: k - len(critical)]
        return self.reviews.iloc[rest + critical]
