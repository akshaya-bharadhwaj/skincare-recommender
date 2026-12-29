"""Run the 50 test questions. Saves to eval/ and needs no marks yet.

    python scripts/06_run_eval.py search    # four search versions, no LLM
    python scripts/06_run_eval.py reading   # does Gemini read the questions correctly? 50 calls
    python scripts/06_run_eval.py answers   # full answers for the held-out questions
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, "src")
from recommender import answer, llm, rules
from recommender.search import WEIGHTS, Request, Searcher
from recommender.understand import understand

EVAL = Path("eval")
QUESTIONS = json.loads((EVAL / "questions.json").read_text())
VERSIONS = {
    "top_rated": {"rating": 1},
    "keywords": {"keywords": 1},
    "vectors": {"product": 1, "reviews": 1},
    "combined": WEIGHTS,
}
PAUSE = 5  # seconds between questions, to stay inside the free tier


def save(name, data):
    (EVAL / name).write_text(json.dumps(data, indent=1, ensure_ascii=False))


def to_request(q):
    return Request(text=q["question"], **{**q["filters"], "avoid": set(q["filters"]["avoid"])})


def breaks_request(product, request):
    """Does this product contain, or possibly contain, something they asked to avoid?"""
    avoid = request.avoid | (rules.FRAGRANCE_FREE["strict"] if request.fragrance_free else set())
    return bool(avoid) and rules.check(product["ingredients"], avoid, product["list_confidence"])[0] != "ok"


def run_search():
    """All versions get the same correct filters, so only the ranking differs."""
    searcher, runs, checks = Searcher.load(), [], {"picks": 0, "unchecked_breaks": 0, "ours_breaks_with_warning": 0, "ours_breaks_silently": 0, "our_picks": 0}
    for q in QUESTIONS:
        if not q["filters"]:
            continue
        request = to_request(q)
        found = {v: searcher.search(request, 3, w) for v, w in VERSIONS.items()}
        runs.append({"id": q["id"], "split": q["split"], "kind": q["kind"],
                     "results": {v: [r.product["product_id"] for r in rs] for v, rs in found.items()},
                     "warned": sorted({r.product["product_id"] for rs in found.values() for r in rs if r.warnings})})
        if request.avoid or request.fragrance_free:
            plain = Request(request.text, request.group, request.product_types, request.max_price)
            for r in searcher.search(plain, 3, VERSIONS["top_rated"]):
                checks["picks"] += 1
                checks["unchecked_breaks"] += breaks_request(r.product, request)
            for r in found["combined"]:
                checks["our_picks"] += 1
                if breaks_request(r.product, request) or r.warnings:
                    checks["ours_breaks_with_warning" if r.warnings else "ours_breaks_silently"] += 1
    save("search_runs.json", {"runs": runs, "ingredient_checks": checks})
    print(checks)
    print("no-match questions:", {r["id"]: len(r["results"]["combined"]) for r in runs if r["kind"] == "no_match"})
    print("fewer than 3 results:", [r["id"] for r in runs if len(r["results"]["combined"]) < 3])


def run_reading():
    path = EVAL / "reading_runs.json"
    done = json.loads(path.read_text()) if path.exists() else {}
    for q in QUESTIONS:
        if q["id"] in done:
            continue
        try:
            intent, request, cannot = understand(q["question"], llm.ask_json)
        except llm.LLMUnavailable as problem:
            print("stopped:", problem)
            break
        done[q["id"]] = {"intent": intent, "group": request.group, "product_types": request.product_types,
                         "max_price": request.max_price, "fragrance_free": request.fragrance_free,
                         "avoid": sorted(request.avoid), "cannot_check": cannot, "search_text": request.text}
        save("reading_runs.json", done)
        time.sleep(PAUSE)
    print(len(done), "questions read")


def run_answers():
    path = EVAL / "answer_runs.json"
    done = json.loads(path.read_text()) if path.exists() else {}
    searcher = Searcher.load()
    for q in QUESTIONS:
        if q["split"] != "held_out" or q["id"] in done:
            continue
        a = answer.recommend(q["question"], searcher)
        if a.llm_error:
            print("stopped:", a.llm_error)
            break
        done[q["id"]] = {"message": a.message, "notes": a.notes, "blocked": a.blocked, "picks": [
            {"product_id": p.product["product_id"], "title": p.product["title"], "warnings": p.warnings, "fit": p.fit,
             "quotes": p.quotes, "drawback": p.drawback, "drawback_quote": p.drawback_quote} for p in a.picks]}
        save("answer_runs.json", done)
        time.sleep(PAUSE)
    print(len(done), "questions answered")


if __name__ == "__main__":
    {"search": run_search, "reading": run_reading, "answers": run_answers}[sys.argv[1]]()
