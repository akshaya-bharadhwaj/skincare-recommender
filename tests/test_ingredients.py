import pytest

from recommender import ingredients as ing

LABEL = "Ingredients: Water (Aqua), Glycerin, Cetyl Alcohol, 1,2-Hexanediol, Dimethicone, Phenoxyethanol, Fragrance (Parfum)"


def test_reads_a_normal_label_in_order():
    items, status = ing.parse(LABEL)
    assert status == "ok"
    assert items[0] == "Water (Aqua)" and items[-1] == "Fragrance (Parfum)"


def test_comma_inside_a_chemical_name_does_not_split():
    assert "1,2-Hexanediol" in ing.parse(LABEL)[0]


def test_stops_before_directions():
    items, _ = ing.parse(LABEL + ". Directions: Apply twice daily, avoid eyes.")
    assert items[-1] == "Fragrance (Parfum)"


@pytest.mark.parametrize("text, reason", [
    ("Ingredients: Water, Glycerin, Cetyl Alcohol, Dimethicone, Carbomer, Panthenol, Cety… See more", "cut off"),
    ("Ingredients: allantoin, carbomer, cetyl alcohol, dimethicone, glycerin, panthenol, water", "alphabetical tags"),
    ("Ingredients: free from parabens, sulfates, mineral oil, alcohol, silicones, fragrance", "claims, not ingredients"),
    ("Ingredients: shea butter, coconut oil", "too short"),
    ("Made with the finest natural ingredients for soft skin", "no ingredient section"),
    ("", "no text"),
])
def test_rejects_unusable_text(text, reason):
    assert ing.parse(text) == ([], reason)


def test_short_highlight_list_is_low_confidence():
    items, status = ing.parse("Ingredients: Shea Butter, Coconut Oil, Argan Oil, Castor Oil, Avocado Oil, Aloe Juice")
    assert status == "ok" and ing.confidence(items) == "low"
