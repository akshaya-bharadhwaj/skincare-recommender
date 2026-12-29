"""The web app. Run it with: streamlit run app.py"""
import os
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).parent / "src"))
from recommender import rules
from recommender.answer import MEDICAL_REPLY, OFF_TOPIC_REPLY, recommend
from recommender.search import Searcher

EXAMPLES = [
    "Fragrance-free moisturizer for dry, sensitive skin under $20",
    "Sulfate-free shampoo for curly, frizzy hair",
    "Sunscreen for sensitive skin with no white cast",
]
QUESTIONS_PER_VISIT = 15  # one visitor shouldn't use up the free daily quota
DATA = Path(__file__).parent / "data/processed"

STYLE = """<style>
.stMainBlockContainer {max-width: 46rem; padding-top: 0}
header[data-testid=stHeader] {background: transparent}
/* The peach band runs the full width of the window */
.st-key-top {background: #F8CDB4; box-shadow: 0 0 0 100vmax #F8CDB4; clip-path: inset(0 -100vmax); padding: 4.5rem 0 2rem; margin-bottom: 1rem}
.st-key-top h1 {font-size: 2.3rem; font-weight: 700; letter-spacing: -.02em; line-height: 1.12; padding: 0 0 .7rem; text-wrap: balance}
.st-key-examples button {border: 0; background: none; padding: 0; min-height: 1.6rem; text-align: left; text-decoration: underline; text-underline-offset: .2em}
[class*=st-key-pick] {background: #FFFFFF; padding: 1.5rem}
[class*=st-key-pick] h3 {font-size: 1.25rem; font-weight: 650; line-height: 1.3; padding: 0 0 .3rem}
[data-testid=stMarkdownContainer] blockquote {border: 0; background: #FDEEE4; border-radius: 6px; padding: .8rem 1rem; margin: 0 0 1rem; opacity: 1}
[data-testid=stMarkdownContainer] blockquote p {margin: 0}
[data-testid=stMarkdownContainer] blockquote * {color: #4A322C}
[data-testid=stCaptionContainer], [data-testid=stCaptionContainer] * {color: #74564C; opacity: 1}
[data-testid=stExpander] details {border: 0; background: none}
[data-testid=stExpander] summary {padding-left: 0}
[data-testid=stAlertContainer] {background: #FDEEE4; color: #33211D}
@media (max-width: 640px) {.st-key-top {padding-top: 3.5rem} .st-key-top h1 {font-size: 1.8rem} [class*=st-key-pick] {padding: 1rem}}
</style>"""

st.set_page_config(page_title="Sensitive skin and scalp recommender", layout="centered")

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


def short_title(title, limit=90):
    """Amazon titles run long. Cut at a word, not in the middle of one."""
    return title if len(title) <= limit else title[:limit].rsplit(" ", 1)[0].rstrip(" ,-–|&") + "..."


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
    with st.container(border=True, key=f"pick{number}"):
        st.markdown(f"### {md(short_title(p['title']))}")
        price = f"\\${p['price_2023']:.2f} in 2023" if p["price_2023"] == p["price_2023"] else "Price unknown"
        st.caption(f"{price} · {p['avg_rating']} out of 5 from {p['rating_count']:,} ratings · {p['product_type']}")
        for line in ingredient_lines(p, request, pick.warnings):
            st.markdown(f"**{line}**")
        for warning in pick.warnings:
            st.warning(md(warning[0].upper() + warning[1:]))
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


st.html(STYLE)
if "question" not in st.session_state:
    st.session_state.question, st.session_state.asked = "", 0

with st.container(key="top"):
    st.title("Skincare and haircare for sensitive skin and scalps", anchor=False)
    st.markdown("Say what you need. The app reads the ingredient lists and shows you what reviewers said, good and bad.")
    with st.form("ask", border=False):
        typed = st.text_input("What are you looking for?", value=st.session_state.question, max_chars=300,
                              placeholder="Fragrance-free shampoo for a dry, itchy scalp")
        if st.form_submit_button("Find products", type="primary"):
            st.session_state.question = typed.strip()
            st.session_state.asked += 1
if not st.session_state.question:
    with st.container(key="examples"):
        st.markdown("Not sure where to start? Try one of these.")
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
    if answer.message not in (MEDICAL_REPLY, OFF_TOPIC_REPLY):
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
