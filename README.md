# Sensitive skin and scalp recommender

Recommends skincare and haircare for sensitive skin and scalps, checks ingredient lists in code,
and backs each pick with real reviews. It suggests products only; it does not diagnose or treat.

**Status:** step 1 of 6 (clean data tables) is done.

## Run it

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python scripts/00_download.py         # about 3.7 GB
python scripts/01_build_products.py   # data/processed/products.parquet
python scripts/02_build_reviews.py    # data/processed/reviews.parquet
pytest
```

## Data

- [Amazon Reviews 2023](https://amazon-reviews-2023.github.io), McAuley Lab. Prices and reviews end in September 2023.
  The page states no licence, so this repo has the build scripts and not the data.
- Contains data from [Open Beauty Facts](https://world.openbeautyfacts.org), available under the Open Database License.

## Known limits

- Most Amazon listings have no ingredient list, so the catalog covers a small share of products.
- `list_confidence = low` marks short lists that may only name highlights. They are never used to say an ingredient is absent.
- Open Beauty Facts text is read from photos and has some spelling errors. Formulas change, so users should check the label.
