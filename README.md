# Skincare and haircare recommender

Recommends skincare and haircare for any skin or hair type, checks ingredient lists in code,
and backs each pick with real reviews. It suggests products only; it does not diagnose or treat.

**Status:** the app works locally and is not online yet. A side-by-side test of match quality is still to come.

## Run it

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python scripts/00_download.py         # about 3.7 GB
python scripts/01_build_products.py   # data/processed/products.parquet
python scripts/02_build_reviews.py    # data/processed/reviews.parquet
python scripts/03_build_index.py      # embeddings, 10+ minutes on a CPU; can be stopped and restarted
python scripts/04_try_search.py       # 10 sample questions
export GEMINI_API_KEY=your-key        # free key from Google AI Studio
python scripts/05_ask.py 'fragrance-free lotion under $20'
streamlit run app.py                  # the web app
pytest
```

## Data

- [Amazon Reviews 2023](https://amazon-reviews-2023.github.io), McAuley Lab. Prices and reviews end in September 2023.
  The page states no licence, so this repo has the build scripts and not the data.
- Contains data from [Open Beauty Facts](https://world.openbeautyfacts.org), available under the Open Database License.

## Ingredient rules

`src/recommender/rules.py` flags added fragrance, scent chemicals and flavors, essential oils, drying alcohols and sulfate
cleansers, and returns `avoid`, `ok` or `unverified`. The LLM never makes this decision. `tests/data/labeled_lists.json`
holds 57 hand-labeled lists: 28 used while writing the rules and 29 drawn afterwards to check them.

## Search

`src/recommender/search.py` filters by price, type and ingredients, then combines four rankings (product meaning, review
meaning, BM25 keywords, and average rating) with reciprocal rank fusion.

A "fragrance-free" request shows strict matches first. If there are fewer than three, it fills the gap with products that
only pass by their label, each with a warning. A product also gets a warning when 15% or more of its reviews describe a
scent, because the ingredient list may be out of date.

## LLM answers

Gemini turns the question into filters and explains the products that search picked. It never chooses which products
qualify. Before anything is shown, `src/recommender/answer.py` checks that:

- every product and quote is real, and each quote is word for word in a review of that product;
- no quote says a product cured or improved a medical condition;
- the text makes no medical, price or ingredient claims, and doesn't say "many" based on one review.

Gemini gets one retry with the list of problems. Whatever still fails is removed. Medical questions get no products. If the
free quota runs out, the app shows plain search results.

## App

`app.py` is a Streamlit page. It works without a Gemini key, but then shows plain search results. Repeated questions are
answered from a one-day cache, and each visit is limited to 15 questions, so one visitor can't use up the free quota.
With five visitors at once it peaked at about 545 MB of memory.

`python scripts/09_make_app_folder.py <folder>` gathers what the live version needs. That folder includes review text, so it
belongs in a private repository. The font is Schibsted Grotesk (SIL Open Font License, in `static/`).

## Testing

`eval/questions.json` has 50 questions: 20 skincare, 20 haircare and 10 that should get no products. 15 were set aside at
random before any results were seen.

```bash
python scripts/06_run_eval.py search    # top-rated, keywords, vectors and combined, with the same filters
python scripts/06_run_eval.py reading   # Gemini's filters compared with the correct ones
python scripts/06_run_eval.py answers   # full answers for the set-aside questions
python scripts/07_make_sheet.py         # blind marking sheet
python scripts/08_score.py              # results, once the sheet is marked
```

### Results so far

- **Gemini's reading:** the right kind of question in 50 of 50, and every filter right in 41 of 42. The questions and the
  prompt had the same author, so real users will word things in ways this doesn't cover.
- **Ingredient checks:** a top-rated list filtered only by type and price broke the ingredient request in 36 of 54 picks,
  ours in 0 of 54. Both were judged by this project's own rules.
- **Match quality:** not known yet. One person marked 158 products from 20 questions and marked every one a good match, for
  all four search versions, so the marks can't show which version is better. `scripts/10_compare.py` makes a blind
  side-by-side test instead.

## Known limits

- Most Amazon listings have no ingredient list, so the catalog covers a small share of products.
- `list_confidence = low` marks short lists that may only name highlights. They are never used to say an ingredient is absent.
- The checks prove a quote is real, not that the sentence above it is a fair summary.
- Open Beauty Facts text is read from photos and has some spelling errors. Formulas change, so users should check the label.
