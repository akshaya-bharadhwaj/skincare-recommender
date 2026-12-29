import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("score", Path(__file__).parent.parent / "scripts/08_score.py")
score = importlib.util.module_from_spec(spec)
spec.loader.exec_module(score)

RUN = {"id": "q1", "split": "held_out", "kind": "recommend", "results": {"combined": ["a", "b", "c"], "keywords": ["c", "d"]}}


def test_precision_counts_missing_results_as_misses():
    marks = {("q1", "a"): True, ("q1", "b"): True, ("q1", "c"): False, ("q1", "d"): True}
    assert score.precision([RUN], marks) == {"combined": [2 / 3], "keywords": [1 / 3]}


def test_half_marked_questions_are_skipped():
    assert score.precision([RUN], {("q1", "a"): True}) == {}


def test_reading_compares_every_filter():
    filters = {"group": "Skin Care", "product_types": ["toner"], "max_price": None, "fragrance_free": True, "avoid": []}
    question = {"id": "q1", "question": "?", "kind": "recommend", "filters": filters}
    out = score.reading_scores([question], {"q1": {"intent": "recommend", **filters, "fragrance_free": False}})
    assert out["intent_right"] == 1 and out["fragrance_free"] == 0 and out["group"] == 1 and out["mistakes"]
