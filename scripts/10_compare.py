"""A quicker blind test: for each question, which of two lists of three is better?

    python scripts/10_compare.py make                  # eval/compare_sheet.xlsx and compare_key.json
    python scripts/10_compare.py score <marked sheet>  # adds "comparison" to eval/results.json

One list is our search, the other is the top-rated products that pass the same filters. Sides are shuffled.
"""
import json
import random
import sys
from math import comb
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.datavalidation import DataValidation

sys.path.insert(0, "src")
EVAL = Path("eval")
SHEET, KEY = EVAL / "compare_sheet.xlsx", EVAL / "compare_key.json"
QUESTION, MARK = "Question", "Which list is better?"


def cut(text, n):
    text = " ".join(ILLEGAL_CHARACTERS_RE.sub("", str(text)).split())
    return text if len(text) <= n else text[:n].rsplit(" ", 1)[0] + "..."


def make():
    from recommender.search import Searcher
    searcher = Searcher.load()
    products = searcher.products.set_index("product_id")
    questions = {q["id"]: q["question"] for q in json.loads((EVAL / "questions.json").read_text())}
    runs = [r for r in json.loads((EVAL / "search_runs.json").read_text())["runs"] if r["kind"] != "no_match"
            and set(r["results"]["combined"]) != set(r["results"]["top_rated"])]
    rng, key = random.Random(23), {}
    runs.sort(key=lambda r: (r["split"] != "held_out", r["id"]))

    def describe(ids, question):
        lines = []
        for n, pid in enumerate(ids, 1):
            seen = searcher.evidence(question, pid, 2)  # the closest positive review and the closest critical one
            quotes = "".join(f"\n    {r.rating}/5: {cut(r.text, 110)}" for r in seen.itertuples())
            lines.append(f"{n}. {cut(products.loc[pid].title, 85)}{quotes}")
        return "\n\n".join(lines)

    book = Workbook()
    ws = book.active
    ws.title = "Compare"
    ws.append(["Pick the list you'd rather be shown for each question. Choose Same only if you truly can't decide. "
               "Look for products that are the wrong type or don't suit the need. The first 12 matter most."])
    ws.merge_cells("A1:E1")
    ws.append(["Row", QUESTION, "List A", "List B", MARK])
    for r in runs:
        sides = ["combined", "top_rated"]
        rng.shuffle(sides)
        key[r["id"]] = {"A": sides[0], "B": sides[1], "split": r["split"]}
        question = questions[r["id"]]
        ws.append([r["id"], question, *(describe(r["results"][s], question) for s in sides), None])
    line = Border(bottom=Side(style="thin", color="BFBFBF"))
    for row in ws.iter_rows(min_row=1):
        for cell in row:
            cell.font = Font(name="Arial", size=10)
            cell.alignment = Alignment(wrap_text=True, vertical="top")
            if cell.row > 2:
                cell.border = line
    for cell in ws[2]:
        cell.font, cell.fill = Font(name="Arial", size=10, bold=True, color="FFFFFF"), PatternFill("solid", fgColor="5A2F26")
    for row in ws.iter_rows(min_row=3):
        row[1].font = Font(name="Arial", size=11, bold=True)
        row[4].fill = PatternFill("solid", fgColor="FFF2CC")
        ws.row_dimensions[row[0].row].height = 260
    ws.row_dimensions[1].height = 34
    for letter, width in zip("BCDE", (28, 58, 58, 16)):
        ws.column_dimensions[letter].width = width
    ws.column_dimensions["A"].hidden = True
    menu = DataValidation(type="list", formula1='"A,B,Same"', allow_blank=True)
    ws.add_data_validation(menu)
    menu.add(f"E3:E{ws.max_row}")
    ws.freeze_panes = "A3"
    book.save(SHEET)
    KEY.write_text(json.dumps(key, indent=1))
    print(len(runs), "questions;", sum(k["split"] == "held_out" for k in key.values()), "set aside")


def tally(marks, key):
    """marks: {question id: 'A' | 'B' | 'Same'}. The p-value is a two-sided sign test that leaves out ties."""
    out = {"combined": 0, "top_rated": 0, "same": 0}
    for qid, mark in marks.items():
        out["same" if mark.lower() == "same" else key[qid][mark.upper()]] += 1
    n, best = out["combined"] + out["top_rated"], max(out["combined"], out["top_rated"])
    out["p_value"] = round(min(1, 2 * sum(comb(n, k) for k in range(best, n + 1)) / 2**n), 3) if n else None
    return out


def score(sheet):
    df = pd.read_excel(sheet, header=1).dropna(subset=[MARK])
    marks, key = dict(zip(df["Row"], df[MARK].str.strip())), json.loads(KEY.read_text())
    result = {"set_aside": tally({q: m for q, m in marks.items() if key[q]["split"] == "held_out"}, key), "all": tally(marks, key)}
    path = EVAL / "results.json"
    results = json.loads(path.read_text()) if path.exists() else {}
    path.write_text(json.dumps({**results, "comparison": result}, indent=1))
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    make() if sys.argv[1] == "make" else score(sys.argv[2])
