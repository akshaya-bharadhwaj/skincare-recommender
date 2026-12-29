"""The page itself, run without a browser, model or network."""
import pytest

pytest.importorskip("streamlit")
import streamlit as st
from streamlit.testing.v1 import AppTest

from recommender import answer as answers
from recommender.answer import Answer, Pick
from recommender.search import Request, Searcher

PRODUCT = {
    "product_id": "B000TEST00", "title": "Plain Cream <b>16 oz</b>", "price_2023": 12.5, "avg_rating": 4.6, "rating_count": 1200,
    "product_type": "moisturizer", "ingredients": ["water", "glycerin"], "ingredient_source": "open_beauty_facts", "list_confidence": "high",
}


@pytest.fixture
def ask(monkeypatch):
    st.cache_data.clear()
    st.cache_resource.clear()
    calls = []

    def run(reply, question="lotion", times=1):
        def fake(q, searcher):
            calls.append(q)
            return reply
        monkeypatch.setattr(Searcher, "load", lambda *a, **k: None)
        monkeypatch.setattr(answers, "recommend", fake)
        for _ in range(times):
            page = AppTest.from_file("../app.py", default_timeout=30).run()
            page.text_input[0].set_value(question)
            page.button[0].click().run()
            assert not page.exception
        return page
    run.calls = calls
    return run


def text(page):
    return "\n".join(m.value for m in page.markdown) + "\n".join(w.value for w in [*page.warning, *page.info, *page.caption])


def test_ingredient_claim_shows_only_without_a_warning(ask):
    request = Request("lotion", fragrance_free=True)
    clean = text(ask(Answer(picks=[Pick(PRODUCT, [])], request=request)))
    assert "✓ No fragrance" in clean and "Open Beauty Facts" in clean
    st.cache_data.clear()
    warned = text(ask(Answer(picks=[Pick(PRODUCT, ["contains Parfum"])], request=request)))
    assert "✓ No fragrance" not in warned and "Contains Parfum" in warned


def test_product_text_is_not_treated_as_markup(ask):
    assert "\\<b\\>" in text(ask(Answer(picks=[Pick(PRODUCT, [])], request=Request("lotion"))))


def test_message_and_notes_both_show(ask):
    shown = text(ask(Answer("Nothing fits.", notes=["Can't check: vegan"], request=Request("lotion"))))
    assert "Nothing fits." in shown and "vegan" in shown


def test_good_answers_are_saved_and_failures_are_not(ask):
    ask(Answer(picks=[Pick(PRODUCT, [])], request=Request("lotion")), times=2)
    assert len(ask.calls) == 1
    st.cache_data.clear()
    ask.calls.clear()
    ask(Answer(picks=[Pick(PRODUCT, [])], request=Request("lotion"), llm_error="busy"), times=2)
    assert len(ask.calls) == 2
