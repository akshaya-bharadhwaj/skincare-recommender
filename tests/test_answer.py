"""The LLM is replaced by a stand-in here, so these test our checks and not Gemini."""
import pandas as pd
import pytest

from recommender import answer, llm
from recommender.search import Request, Result
from recommender.understand import understand, understand_without_llm

REVIEW = "I have eczema and this lotion didn’t sting at all. It is a bit greasy on my hands."
FILTERS = {"intent": "recommend", "search_text": "lotion", "group": "Skin Care", "product_types": ["moisturizer"],
           "max_price": 20, "fragrance_free": True, "avoid": [], "cannot_check": []}
GOOD = {"product": "P1", "fit": "One reviewer with eczema says it didn't sting.",
        "quotes": [{"review": "R1", "text": "this lotion didn't sting at all"}],
        "drawback": "It can feel greasy.", "drawback_quote": {"review": "R1", "text": "a bit greasy on my hands"}}


class FakeSearcher:
    def search(self, request, k):
        return [Result({"product_id": "A", "title": "Lotion", "product_type": "moisturizer"}, 1.0, [])]

    def evidence(self, text, product_id, k):
        return pd.DataFrame([{"review_id": "abc", "rating": 4, "text": REVIEW}])


def fake_llm(*replies):
    replies = list(replies)
    return lambda *args: replies.pop(0)


def reply(**changes):
    return {"picks": [{**GOOD, **changes}], "skipped": []}


def run(*replies):
    return answer.recommend("lotion?", FakeSearcher(), ask=fake_llm(FILTERS, *replies))


def test_good_answer_passes_and_carries_the_review_id():
    result = run(reply())
    assert result.blocked == []
    assert result.picks[0].quotes == [{"text": "this lotion didn't sting at all", "rating": 4, "review_id": "abc"}]


@pytest.mark.parametrize("bad", [
    reply(quotes=[{"review": "R1", "text": "this lotion cured my eczema overnight"}]),  # made-up quote
    reply(quotes=[{"review": "R9", "text": "this lotion didn't sting at all"}]),         # made-up review
    reply(fit="This treats eczema."),                                                     # medical claim
    reply(fit="It is fragrance-free and only $5."),                                       # facts the code owns
    reply(fit="Many people with eczema like it."),                                        # one review isn't many
    reply(quotes=[]),
])
def test_bad_explanations_never_reach_the_user(bad):
    result = run(bad, bad)
    assert result.picks[0].fit is None and result.picks[0].quotes == []
    assert result.blocked


def test_made_up_product_is_removed():
    bad = reply(product="P7")
    result = run(bad, bad)
    assert [p.fit for p in result.picks] == [None] and "P7 is not one of the products" in result.blocked


def test_llm_gets_one_chance_to_fix_a_mistake():
    result = run(reply(quotes=[{"review": "R1", "text": "totally invented quote here"}]), reply())
    assert result.picks[0].fit == GOOD["fit"]


def test_skipped_products_are_left_out():
    assert run({"picks": [], "skipped": [{"product": "P1", "reason": "wrong kind"}]}).picks == []


def test_medical_question_gets_no_products():
    result = answer.recommend("what is this rash?", FakeSearcher(), ask=fake_llm({**FILTERS, "intent": "medical"}))
    assert result.message == answer.MEDICAL_REPLY and result.picks == []


def test_falls_back_to_search_when_the_llm_is_down():
    def down(*args):
        raise llm.LLMUnavailable("quota")
    result = answer.recommend("lotion under $20", FakeSearcher(), ask=down)
    assert len(result.picks) == 1 and result.picks[0].fit is None and result.notes


def test_impossible_filter_values_are_dropped():
    _, request, _ = understand("x", fake_llm({**FILTERS, "product_types": ["shampoo", "moisturizer"], "max_price": -1}))
    assert request.product_types == ["moisturizer"] and request.max_price is None


def test_backup_reader():
    intent, request, _ = understand_without_llm("fragrance-free leave-in for dry scalp under $25, no sulfates")
    assert intent == "recommend"
    assert request == Request(request.text, "Hair Care", ["leave-in"], 25.0, True, {"sulfate"})
    assert understand_without_llm("how do I treat my infected cut")[0] == "medical"
    assert understand_without_llm("write a poem about cats")[0] == "off_topic"


def test_cure_stories_are_not_quoted():
    reviews = {"R1": {"text": "It cleared up my rosacea in a week."}}
    assert "curing" in answer.quote_problem({"review": "R1", "text": "It cleared up my rosacea"}, reviews)


def test_long_reviews_end_on_a_sentence():
    assert answer.shorten("One two three. " * 50, 100).endswith("three.")


def test_mentioning_a_condition_adds_a_note():
    result = answer.recommend("lotion for my eczema", FakeSearcher(), ask=fake_llm(FILTERS, reply()))
    assert answer.CONDITION_NOTE in result.notes


def test_blocks_quotes_that_say_a_condition_improved():
    from recommender.answer import quote_problem
    check = lambda text: quote_problem({"review": "R1", "text": text}, {"R1": {"rating": 5, "text": text}})
    assert check("Keeps my son's eczema under control.")
    assert check("cradle cap type patches and this has helped a lot")
    assert check("I have eczema and this feels light on my skin") is None
    assert check("It did not help my dandruff at all") is None


def test_a_failed_retry_keeps_what_already_passed():
    replies = [FILTERS, reply(drawback="Many people find it greasy.")]

    def ask(*args):
        if not replies:
            raise llm.LLMUnavailable("timed out")
        return replies.pop(0)
    result = answer.recommend("lotion?", FakeSearcher(), ask=ask)
    assert result.picks[0].fit == GOOD["fit"] and result.picks[0].drawback is None
    assert result.llm_error is None
