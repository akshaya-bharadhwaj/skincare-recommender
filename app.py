"""The web app. Run it with: streamlit run app.py"""
import os
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).parent / "src"))
from recommender import rules
from recommender.answer import recommend
from recommender.search import Searcher

EXAMPLES = [
    "Fragrance-free moisturizer for dry, sensitive skin under $20",
    "Sulfate-free shampoo for curly, frizzy hair",
    "Sunscreen for sensitive skin with no white cast",
]
QUESTIONS_PER_VISIT = 15  # one visitor shouldn't use up the free daily quota
DATA = Path(__file__).parent / "data/processed"

st.set_page_config(page_title="Sensitive skin and scalp recommender", page_icon="🌿", layout="centered")

try:
    os.environ.setdefault("GEMINI_API_KEY", st.secrets["GEMINI_API_KEY"])
except (KeyError, FileNotFoundError):
    pass  # without a key the app still shows search results


@st.cache_resource(show_spinner="Loading products and reviews...")
def load_searcher():
    return Searcher.load(str(DATA))


@st.cache_data(ttl=24 * 3600, max_entries=500, show_spinner=False)
def explained_answer(question):
    """Saved for a day, so repeating a question costs no quota. Failures are not saved."""
    answer = recommend(question, load_searcher())
    if answer.llm_error:
        raise RuntimeError(answer)
    return answer


def get_answer(question):
    try:
        return explained_answer(question)
    except RuntimeError as failure:
        return failure.args[0]


def md(text):
    """Show review and product text as plain text, not as Markdown or HTML."""
    for mark in "\\`*_[]<>#$~|":
        text = text.replace(mark, f"\\{mark}")
    return text


def stars(rating):
    return "★" * rating + "☆" * (5 - rating)


def ingredient_lines(product, request, warnings):
    """What the code found on the label for each thing the person asked to avoid."""
    lines = []
    if request.fragrance_free and not warnings:
        lines.append("No fragrance, scent chemicals or essential oils on the ingredient list")
    for group in sorted(request.avoid):
        lines.append(f"No {rules.GROUPS[group].lower()} on the ingredient list")
    return lines


def show_pick(number, pick, request):
    p = pick.product
    with st.container(border=True):
        st.markdown(f"#### {number}. {md(p['title'][:110])}{'...' if len(p['title']) > 110 else ''}")
        price = f"\\${p['price_2023']:.2f} in 2023" if p["price_2023"] == p["price_2023"] else "Price unknown"
        st.caption(f"{price} · {p['avg_rating']} out of 5 from {p['rating_count']:,} ratings · {p['product_type']}")
        for line in ingredient_lines(p, request, pick.warnings):
            st.markdown(f":green[**✓ {line}**]")
        for warning in pick.warnings:
            st.warning(md(warning[0].upper() + warning[1:]), icon="⚠️")
        if pick.fit:
            st.markdown(md(pick.fit))
        for q in pick.quotes:
            st.markdown(f"> {stars(q['rating'])}  \n> “{md(q['text'])}”")
        if pick.drawback:
            st.markdown(f"**Watch out:** {md(pick.drawback)}")
            q = pick.drawback_quote
            st.markdown(f"> {stars(q['rating'])}  \n> “{md(q['text'])}”")
        with st.expander("Full ingredient list"):
            source = "Open Beauty Facts" if p["ingredient_source"] == "open_beauty_facts" else "the Amazon listing"
            if p["list_confidence"] == "low":
                st.markdown("**This list may be incomplete.**")
            st.markdown(md(", ".join(p["ingredients"])))
            st.caption(f"From {source}. Formulas change, so check the label before you buy.")
        st.link_button("See it on Amazon", f"https://www.amazon.com/dp/{p['product_id']}")


def show_filters(request):
    parts = [request.group, ", ".join(request.product_types)]
    parts.append(f"under \\${request.max_price:g}" if request.max_price else "")
    parts.append("fragrance-free" if request.fragrance_free else "")
    parts += [f"no {rules.GROUPS[g].lower()}" for g in sorted(request.avoid)]
    st.caption("How I read that: " + " · ".join(p for p in parts if p))


st.html("<style>[data-testid=stMarkdownContainer] blockquote {margin: 0 0 .5rem; opacity: 1} [data-testid=stMarkdownContainer] blockquote, [data-testid=stMarkdownContainer] blockquote * {color: #4A5A55 !important}</style>")
st.title("Find skincare and haircare for sensitive skin")
st.markdown("Say what you need. Each pick is checked against its ingredient list and backed by real reviews.")

if "question" not in st.session_state:
    st.session_state.question, st.session_state.asked = "", 0

with st.form("ask", border=False):
    typed = st.text_input("What are you looking for?", value=st.session_state.question, max_chars=300,
                          placeholder="Fragrance-free shampoo for a dry, itchy scalp")
    if st.form_submit_button("Find products", type="primary"):
        st.session_state.question = typed.strip()
        st.session_state.asked += 1
if not st.session_state.question:
    st.caption("Or try one of these:")
    for example in EXAMPLES:
        if st.button(example):
            st.session_state.question = example
            st.session_state.asked += 1
            st.rerun()

question = st.session_state.question
if question and st.session_state.asked > QUESTIONS_PER_VISIT:
    st.info("That's the limit for one visit, because this demo runs on a free quota. Please come back later.")
elif question:
    with st.spinner("Checking ingredients and reading reviews..."):
        answer = get_answer(question)
    if answer.message:
        st.info(answer.message)
    if answer.picks or answer.notes:
        show_filters(answer.request)
    for note in answer.notes:
        st.info(md(note))
    if answer.picks:
        for n, pick in enumerate(answer.picks, 1):
            show_pick(n, pick, answer.request)

st.divider()
st.caption("This is a portfolio project, not medical advice. It suggests everyday products and can't diagnose or treat anything. "
           "Please don't type personal health details: questions are sent to Google's Gemini, which may use them to improve its products. "
           "Prices and reviews end in September 2023.")
st.caption("Reviews: Amazon Reviews 2023, McAuley Lab. Contains data from Open Beauty Facts, available under the Open Database License.")
