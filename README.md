# Skincare and haircare recommender

Type what you need, such as *"fragrance-free moisturizer for dry skin under $20"*, and get up to three products. Each one
comes with an ingredient check and quotes from real reviews, including a complaint when there is one.

**[Try the live app](https://skincare-app-3qxftiltxjxk5erfhydymx.streamlit.app/)** (free hosting, so it may take a minute to wake up)

![The app answering a question about a fragrance-free moisturizer](docs/demo.gif)

**The main idea:** the language model never decides what is safe to recommend. Plain Python code checks prices and
ingredient lists, and search picks the products. The model only reads the question and explains the results, and code
checks every quote it uses against the original review.

## How it works

```mermaid
flowchart TD
    Q["Your question"] --> R["Gemini turns it into filters:<br/>type, price, things to avoid"]
    R -->|medical or off-topic| M["Polite message, no products"]
    R -->|product request| F["Code removes products that break a filter"]
    F --> S["Search ranks what is left"]
    S --> E["Gemini explains the top products<br/>using their reviews"]
    E --> C["Code checks every quote and claim"]
    C -->|problem found| T["Gemini gets one retry"]
    T --> C2["Checked again; whatever still fails is removed"]
    C -->|all good| A["Up to three picks"]
    C2 --> A
```

1. **Read the question.** Gemini returns filters in a fixed JSON format. If it's unavailable, simple patterns take over.
2. **Check ingredients.** Rules flag added fragrance, scent chemicals, essential oils, drying alcohols and sulfate cleansers.
   They know that cetyl alcohol isn't a drying alcohol. A list that looks incomplete never counts as proof that something is
   absent.
3. **Search.** Four rankings are combined with reciprocal rank fusion: meaning of the product text, meaning of the reviews,
   BM25 keywords, and average rating.
4. **Explain.** Gemini sees only the products that search found, plus a few reviews of each.
5. **Verify.** Quotes must appear word for word in a review of that product. Medical claims, and claims like "many people"
   based on one review, are blocked.

One extra check came from the data: some "fragrance-free" products had many reviews describing a scent. If at least 15% of a
product's reviews do, the app warns that the ingredient list may be out of date.

## Results

| Test | Result | Keep in mind |
| --- | --- | --- |
| Ingredient rules against 57 labeled lists | 57 of 57 right | 28 were used to write the rules; 29 were drawn afterwards. A later spot check still found a few misses, since fixed |
| Picks that broke an ingredient request | 0 of 54, compared with 36 of 54 for a top-rated list filtered only by type and price | Judged by this project's own ingredient rules |
| Kind of question (product, medical, off-topic) | 50 of 50 right | The questions and the prompt had the same author |
| All filters read correctly | 41 of 42 | Same |
| Match quality against a top-rated list | **Not shown yet** | See below |

**What isn't proven:** one person marked 158 results and called every one a good match, for all four search versions. A test
that everything passes can't show which version is better, so there is no claim here that this search beats a simple
top-rated list. `scripts/10_compare.py` builds a stricter blind test, where you choose between two lists side by side.

There are also 148 automated tests, which run without a model, a key or the data.

## Data

| Source | Used for |
| --- | --- |
| [Amazon Reviews 2023](https://amazon-reviews-2023.github.io) (McAuley Lab) | Products, prices, ratings and reviews, up to September 2023 |
| [Open Beauty Facts](https://world.openbeautyfacts.org) | Ingredient lists, matched by barcode |

Only about 1% of Amazon's popular beauty listings seemed to include a full ingredient list, so the second source nearly
doubled the catalog. The result is **1,641 products** (1,129 skincare, 512 haircare) with 192,040 reviews, of which 20,156
are searchable by meaning.

The Amazon dataset page states no licence, so the data isn't in this repository. The scripts below rebuild it.

## Tech stack

Everything runs on free tools.

| Part | Tool |
| --- | --- |
| Data | pandas, Parquet |
| Embeddings | `bge-small-en-v1.5` with fastembed, on an ordinary CPU |
| Search | NumPy and a small BM25 written for this project |
| Language model | Gemini 3.1 Flash-Lite, free tier |
| App | Streamlit |
| Tests | pytest |

## Run it yourself

You need Python 3.12 or newer, a free [Gemini API key](https://aistudio.google.com/apikey) and about 4 GB of disk space.

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest                                # works straight away

python scripts/00_download.py         # about 3.7 GB
python scripts/01_build_products.py
python scripts/02_build_reviews.py
python scripts/03_build_index.py      # 10 minutes or more on a CPU; you can stop and restart it

export GEMINI_API_KEY=your-key        # Windows PowerShell: $env:GEMINI_API_KEY="your-key"
streamlit run app.py
```

Without a key, the app still works but shows plain search results.

## Project structure

```text
app.py                    the web page
src/recommender/
  ingredients.py          splits an ingredient list and judges whether it looks complete
  rules.py                flags fragrance, essential oils, drying alcohols and sulfates
  catalog.py              decides which products belong and what type each one is
  embed.py, bm25.py       search by meaning and by keyword
  search.py               filters products, then combines the rankings
  understand.py           question to filters
  answer.py               explanations, and the checks on them
  llm.py                  the only file that calls Gemini
scripts/                  numbered in the order you run them: build data, try it, evaluate it
eval/                     50 test questions and the saved results
tests/                    automated tests and the 57 labeled ingredient lists
```

## Limits

- Prices, stock and formulas may have changed since 2023, and some Amazon links no longer work. Check the label before buying.
- The catalog is small, because most listings have no usable ingredient list. Narrow requests can return one product or none.
- The checks prove that a quote is real, not that the sentence above it is a fair summary.
- The same question can give slightly different picks, because the model's answers vary.
- Free Gemini sometimes stalls. Most answers took 3 to 7 seconds in testing, and a few took 15 to 25.
- This isn't medical advice. Questions about symptoms or treatment get a message to see a professional, not products.

## Credits

Contains data from Open Beauty Facts, available under the
[Open Database License](https://opendatacommons.org/licenses/odbl/1-0/). Reviews come from Amazon Reviews 2023 (Hou et al.,
*Bridging Language and Items for Retrieval and Recommendation*, 2024). The font is Schibsted Grotesk, under the SIL Open Font
License.
