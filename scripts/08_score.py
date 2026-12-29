"""Turn the marks into numbers. Prints them and saves eval/results.json.

    python scripts/08_score.py eval/marking_sheet.xlsx
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

EVAL = Path("eval")
FIELDS = ["group", "product_types", "max_price", "fragrance_free", "avoid"]


def interval(values, rounds=5000):
    """95% range from resampling questions. Wide means we don't have enough questions to be sure."""
    values = np.array(values, dtype=float)
    picks = np.random.default_rng(0).integers(0, len(values), (rounds, len(values)))
    low, high = np.percentile(values[picks].mean(axis=1), [2.5, 97.5])
    return [round(float(values.mean()), 3), round(float(low), 3), round(float(high), 3)]


def reading_scores(questions, reading):
    done = [q for q in questions if q["id"] in reading]
    out = {"questions": len(done), "intent_right": sum(
        reading[q["id"]]["intent"] == ("recommend" if q["filters"] else q["kind"]) for q in done)}
    products = [q for q in done if q["filters"]]
    out["with_filters"] = len(products)
    for field in FIELDS:
        same = lambda q: (sorted(q["filters"][field]) == sorted(reading[q["id"]][field])
                          if isinstance(q["filters"][field], list) else q["filters"][field] == reading[q["id"]][field])
        out[field] = sum(same(q) for q in products)
    out["mistakes"] = [f"{q['id']}: {q['question']}" for q in products
                       if any(q["filters"][f] != reading[q["id"]][f] for f in FIELDS)]
    return out


def precision(runs, marks, split=None):
    """Share of the top three that were marked a good match, per version. Skips unfinished questions."""
    scores = {}
    for run in runs:
        ids = {p for found in run["results"].values() for p in found}
        if run["kind"] == "no_match" or (split and run["split"] != split) or any((run["id"], p) not in marks for p in ids):
            continue
        for version, found in run["results"].items():
            scores.setdefault(version, []).append(sum(marks[run["id"], p] for p in found) / 3)
    return scores


def read_marks(path, tab, column):
    df = pd.read_excel(path, sheet_name=tab).dropna(subset=[column])
    return {tuple(row.split("|")): mark.strip().lower() == "yes" for row, mark in zip(df["Row"], df[column])}


def main(sheet):
    questions = json.loads((EVAL / "questions.json").read_text())
    search = json.loads((EVAL / "search_runs.json").read_text())
    results = {"reading": reading_scores(questions, json.loads((EVAL / "reading_runs.json").read_text())),
               "ingredient_checks": search["ingredient_checks"]}
    marks = read_marks(sheet, "1 Products", "Good match?")
    for name, split in (("held_out", "held_out"), ("practice", "practice"), ("all", None)):
        scores = precision(search["runs"], marks, split)
        if scores:
            results[f"precision_at_3_{name}"] = {"questions": len(scores["combined"]), **{v: interval(s) for v, s in scores.items()}}
            results[f"combined_minus_{name}"] = {v: interval(np.array(scores["combined"]) - np.array(s))
                                                 for v, s in scores.items() if v != "combined"}
    claims = read_marks(sheet, "2 Explanations", "Do the quotes back it up?")
    if claims:
        results["explanations"] = {"marked": len(claims), "backed_up": sum(claims.values())}
    (EVAL / "results.json").write_text(json.dumps(results, indent=1))
    print(json.dumps(results, indent=1))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else EVAL / "marking_sheet.xlsx")
