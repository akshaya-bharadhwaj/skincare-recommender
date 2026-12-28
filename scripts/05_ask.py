"""Ask a question: python scripts/05_ask.py "fragrance-free lotion under $20" """
import sys

sys.path.insert(0, "src")
from recommender.answer import recommend
from recommender.search import Searcher


def show(answer):
    if answer.message:
        print(answer.message)
    for n, p in enumerate(answer.picks, 1):
        price = p.product["price_2023"]
        print(f"\n{n}. {p.product['title'][:90]}")
        print(f"   {f'${price:.2f} (2023 price)' if price == price else 'price unknown'}, {p.product['avg_rating']} stars")
        for w in p.warnings:
            print("   WARNING:", w)
        if p.fit:
            print("  ", p.fit)
        for q in p.quotes:
            print(f"   + {q['rating']}/5: \"{q['text']}\"")
        if p.drawback:
            print(f"   - {p.drawback}\n     {p.drawback_quote['rating']}/5: \"{p.drawback_quote['text']}\"")
    for note in answer.notes:
        print("\nNote:", note)
    if answer.llm_error:
        print("  [llm]", answer.llm_error[:200])
    for b in answer.blocked:
        print("  [blocked]", b)


if __name__ == "__main__":
    searcher = Searcher.load()
    for question in sys.argv[1:]:
        print(f"\n=== {question}")
        show(recommend(question, searcher))
