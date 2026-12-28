import json
from pathlib import Path

import pytest

from recommender import ingredients as ing
from recommender import rules

LABELED = json.loads((Path(__file__).parent / "data/labeled_lists.json").read_text(encoding="utf-8"))["lists"]


@pytest.mark.parametrize("case", LABELED, ids=lambda c: f"{c['set']}: {c['product'][:40]}")
def test_matches_hand_labels(case):
    assert {f.group for f in rules.flags(case["ingredients"])} == set(case["expected"])


@pytest.mark.parametrize("item", [
    "Cetyl Alcohol", "Cetearyl Alcohol", "Benzyl Alcohol", "Phenoxyethanol", "Polyvinyl Alcohol",
    "Behentrimonium Methosulfate", "Magnesium Sulfate", "Sodium C14-16 Olefin Sulfonate",
    "Lavandula Angustifolia (Lavender) Extract", "Rosa Canina Fruit Oil", "Salvia Hispanica Seed Oil",
    "Myristica Fragrans (Nutmeg) Powder", "No fragrance added", "Sulfate-free", "free of fragrance",
])
def test_look_alikes_are_not_flagged(item):
    assert rules.flags([item]) == []


@pytest.mark.parametrize("item, group", [
    ("Alcohol", "drying_alcohol"), ("SD Alcohol 40-B (Alcohol Denat.)", "drying_alcohol"),
    ("Isopropyl Alcohol", "drying_alcohol"), ("Sodium Coco-Sulfate", "sulfate"),
    ("Mentha Piperita (Peppermint) Oil", "essential_oil"), ("Masking Fragrance", "fragrance"),
    ("mentha piperita", "essential_oil"), ("Hexyl Cinnamal", "scent_ingredient"), ("Natural Flavor", "scent_ingredient"),
])
def test_common_forms_are_flagged(item, group):
    assert [f.group for f in rules.flags([item])] == [group]


def test_check_explains_itself_with_position():
    verdict, reasons = rules.check(["Water", "Glycerin", "Limonene"], rules.FRAGRANCE_FREE["strict"])
    assert verdict == "avoid"
    assert (reasons[0].ingredient, reasons[0].position) == ("Limonene", 3)


def test_label_only_ignores_hidden_scent():
    assert rules.check(["Water", "Limonene"], rules.FRAGRANCE_FREE["label_only"])[0] == "ok"


def test_never_says_ok_on_a_low_confidence_list():
    assert rules.check(["Shea Butter", "Coconut Oil"], {"fragrance"}, confidence="low")[0] == "unverified"


def test_garbled_scan_is_low_confidence():
    names = ["water", "glycerin", "cetearyl alcohol", "panthenol", "canola oil"]
    clean = names * 2
    garbled = names[:3] + ["behestrimonium methoute", "fougao the bil", "pantheo", "crusaurantum peloil",
                           "urt dociate", "frie prim", "achillea mileolium"]
    assert ing.confidence(clean, set(names)) == "high"
    assert ing.confidence(garbled, set(names)) == "low"


def test_unknown_group_is_an_error():
    with pytest.raises(ValueError):
        rules.check(["Water"], {"parabens"})


@pytest.mark.parametrize("review, expected", [
    ("This smells amazing", True), ("I love the scent", True), ("Smells like lemons", True),
    ("It has no scent, works great", False), ("Doesn't smell like anything", False), ("Works well", False),
])
def test_describes_scent(review, expected):
    assert rules.describes_scent(review) is expected
