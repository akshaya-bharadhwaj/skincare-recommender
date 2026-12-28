"""Run 10 sample questions through search. The filters are typed by hand; in step 4 the LLM fills them in."""
import sys

sys.path.insert(0, "src")
from recommender.search import Request, Searcher

SKIN, HAIR = "Skin Care", "Hair Care"
QUESTIONS = [
    Request("fragrance-free moisturizer for dry sensitive skin", SKIN, ["moisturizer"], 25, True),
    Request("gentle shampoo for a dry itchy scalp", HAIR, ["shampoo", "scalp treatment"], 25, True),
    Request("fragrance-free leave-in for a dry, itchy scalp", HAIR, ["leave-in"], 25, True),
    Request("sunscreen that doesn't sting or leave a white cast on sensitive skin", SKIN, ["sunscreen"], None, True),
    Request("face wash that won't dry out my skin", SKIN, ["cleanser"], 20, False, {"sulfate"}),
    Request("sulfate-free shampoo for curly frizzy hair", HAIR, ["shampoo"], None, False, {"sulfate"}),
    Request("lip balm for cracked lips without flavor", SKIN, ["lip care"], 15, True),
    Request("lotion for eczema-prone hands that crack in winter", SKIN, ["moisturizer"], None, True),
    Request("toner without alcohol for redness", SKIN, ["toner"], None, False, {"drying_alcohol"}),
    Request("body wash for sensitive skin that doesn't itch after the shower", SKIN, ["body wash or soap"], 25, True),
]

searcher = Searcher.load()
for number, request in enumerate(QUESTIONS, 1):
    print(f"\n{number}. {request.text}")
    results = searcher.search(request)
    if not results:
        print("   nothing fits")
    for r in results:
        price = f"${r.product['price_2023']:.2f}" if r.product["price_2023"] == r.product["price_2023"] else "no price"
        print(f"   - {r.product['title'][:80]} | {price} | {r.product['avg_rating']} stars ({r.product['rating_count']:,})")
        if r.warnings:
            print("     warning:", "; ".join(r.warnings))
        for review in searcher.evidence(request.text, r.product["product_id"], k=2).itertuples():
            print(f"     {review.rating}/5: {review.text[:130]}")
