"""Make eval/marking_sheet.xlsx from the saved runs. The person marking can't see which version found what."""
import json
import random
import sys
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.datavalidation import DataValidation

sys.path.insert(0, "src")
from recommender.search import Searcher

EVAL = Path("eval")
SHEET = EVAL / "marking_sheet.xlsx"
YELLOW, GREY = PatternFill("solid", fgColor="FFF2CC"), PatternFill("solid", fgColor="F2F2F2")
HEAD = PatternFill("solid", fgColor="1F3A4D")
LINE = Border(bottom=Side(style="thin", color="D9D9D9"))
NEW = Border(top=Side(style="medium", color="7F7F7F"), bottom=Side(style="thin", color="D9D9D9"))


def cut(text, n):
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[:n].rsplit(" ", 1)[0] + " ..."


def fill(ws, columns, rows, group, mark_column, choices):
    """columns: [(header, width)]. A thicker line marks where a new question starts."""
    ws.append([c[0] for c in columns])
    for i, (_, width) in enumerate(columns, 1):
        cell = ws.cell(1, i)
        cell.font, cell.fill = Font(name="Arial", bold=True, color="FFFFFF", size=10), HEAD
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[cell.column_letter].width = width
    previous = None
    for row in rows:
        ws.append([ILLEGAL_CHARACTERS_RE.sub("", v) if isinstance(v, str) else v for v in row])
        n = ws.max_row
        for i, cell in enumerate(ws[n], 1):
            if cell.data_type == "f":  # review text that starts with "=" is not a formula
                cell.data_type = "s"
            cell.font = Font(name="Arial", size=10)
            cell.alignment = Alignment(wrap_text=True, vertical="top")
            cell.border = NEW if row[group] != previous else LINE
            if columns[i - 1][0] in (mark_column, "Notes (optional)"):
                cell.fill = YELLOW
        longest = max(len(str(v or "")) / columns[i][1] for i, v in enumerate(row))
        ws.row_dimensions[n].height = min(400, 15 * (int(longest * 1.15) + 1))
        previous = row[group]
    letter = next(c.column_letter for c in ws[1] if c.value == mark_column)
    menu = DataValidation(type="list", formula1=f'"{",".join(choices)}"', allow_blank=True)
    ws.add_data_validation(menu)
    menu.add(f"{letter}2:{letter}{ws.max_row}")
    ws.conditional_formatting.add(f"{letter}2:{letter}{ws.max_row}", FormulaRule(formula=[f'{letter}2<>""'], fill=PatternFill("solid", bgColor="E2EFDA")))
    ws.freeze_panes = "C2"
    ws.auto_filter.ref = ws.dimensions
    return letter


def product_rows(questions, runs, searcher):
    products = searcher.products.set_index("product_id")
    rng, rows = random.Random(11), []
    for run in sorted(runs, key=lambda r: (r["split"] != "held_out", r["id"])):
        found = sorted({p for ids in run["results"].values() for p in ids})
        rng.shuffle(found)  # so the order gives nothing away
        question = questions[run["id"]]["question"]
        for pid in found:
            p, seen = products.loc[pid], searcher.evidence(question, pid, 3)
            price = f"${p.price_2023:.2f}" if p.price_2023 == p.price_2023 else "unknown"
            reviews = "\n".join(f"{r.rating}/5: {cut(r.text, 170)}" for r in seen.itertuples())
            about = cut(p.search_text.split(". " + p.product_type + ". ", 1)[-1], 170)
            rows.append([f"{run['id']}|{pid}", question, cut(p.title, 130), price, about, reviews, None, None])
    return rows


def claim_rows(questions, answers):
    rows = []
    for qid, a in sorted(answers.items()):
        for p in a["picks"]:
            for part, text, quotes in (("fit", p["fit"], p["quotes"]), ("drawback", p["drawback"], [p["drawback_quote"]])):
                if text:
                    shown = "\n".join(f"{q['rating']}/5: \"{q['text']}\"" for q in quotes)
                    rows.append([f"{qid}|{p['product_id']}|{part}", questions[qid]["question"], cut(p["title"], 90), text, shown, None, None])
    return rows


def main():
    questions = {q["id"]: q for q in json.loads((EVAL / "questions.json").read_text())}
    runs = json.loads((EVAL / "search_runs.json").read_text())["runs"]
    answers = json.loads((EVAL / "answer_runs.json").read_text())
    products, claims = product_rows(questions, runs, Searcher.load()), claim_rows(questions, answers)
    first = sum(questions[r[0].split("|")[0]]["split"] == "held_out" for r in products)

    book = Workbook()
    start = book.active
    start.title = "Start here"
    s1, s2 = book.create_sheet("1 Products"), book.create_sheet("2 Explanations")
    m1 = fill(s1, [("Row", 20), ("Question", 30), ("Product", 34), ("Price (2023)", 11), ("What the listing says", 38),
                   ("Closest reviews", 62), ("Good match?", 12), ("Notes (optional)", 22)], products, 1, "Good match?", ["Yes", "No"])
    m2 = fill(s2, [("Row", 26), ("Question", 30), ("Product", 28), ("What the app wrote", 46), ("Quotes it used", 60),
                   ("Do the quotes back it up?", 14), ("Notes (optional)", 22)], claims, 1, "Do the quotes back it up?", ["Yes", "No"])
    for ws in (s1, s2):
        ws.column_dimensions["A"].hidden = True

    lines = [
        ("Marking sheet", None), ("Fill in the yellow cells only. Every answer is Yes or No.", None), ("", None),
        ("Tab 1: Products", None),
        ("Would you be happy to be shown this product for this question?", None),
        ("Yes = the right kind of product, and it suits the need (dry scalp, no white cast, and so on).", None),
        ("No = wrong kind of product, or nothing suggests it suits the need, or reviews say it fails at that need.", None),
        ("Don't judge fragrance, sulfates or price. The code checks those.", None),
        (f"The first {first} rows matter most. The rest make the numbers more reliable.", None), ("", None),
        ("Tab 2: Explanations", None),
        ("Yes = the quotes say what the sentence says. No = the sentence adds or changes something.", None), ("", None),
        ("Example", None),
        ("Question: \"Lip balm for very chapped lips\"   Product: a lip plumper whose reviews don't mention dryness   Good match? No", None), ("", None),
        ("Progress", None),
        ("Tab 1, most important rows marked", (f"=COUNTA('1 Products'!{m1}2:{m1}{first + 1})", first)),
        ("Tab 1, all rows marked", (f"=COUNTA('1 Products'!{m1}2:{m1}{len(products) + 1})", len(products))),
        ("Tab 2, rows marked", (f"=COUNTA('2 Explanations'!{m2}2:{m2}{len(claims) + 1})", len(claims))),
    ]
    bold = {"Marking sheet", "Tab 1: Products", "Tab 2: Explanations", "Example", "Progress"}
    for text, progress in lines:
        start.append([text] + ([progress[0], "of", progress[1]] if progress else []))
        for cell in start[start.max_row]:
            cell.font = Font(name="Arial", size=14 if text == "Marking sheet" else 10, bold=text in bold)
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    start.column_dimensions["A"].width = 100
    start.sheet_view.showGridLines = False
    book.save(SHEET)
    print(f"{len(products)} products ({first} from held-out questions), {len(claims)} explanations")


if __name__ == "__main__":
    main()
