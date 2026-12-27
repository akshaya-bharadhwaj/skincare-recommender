import pytest

from recommender import catalog


@pytest.mark.parametrize("group, title, expected", [
    ("Hair Care", "Curl Defining Leave-In Conditioner", "leave-in"),
    ("Hair Care", "2 in 1 Shampoo and Conditioner", "shampoo"),
    ("Hair Care", "Black Castor Oil Styling Gel", "styling"),
    ("Skin Care", "Daily Moisturizer SPF 30", "sunscreen"),
    ("Skin Care", "Creamy Oil Body Moisturizer", "moisturizer"),
    ("Skin Care", "Cucumber Peel-Off Facial", "mask"),
])
def test_product_type(group, title, expected):
    assert catalog.product_type(group, title) == expected


def test_sets_are_excluded_but_two_in_one_is_not():
    assert catalog.is_set("Shampoo & Conditioner Gift Set")
    assert not catalog.is_set("Men's 2-in-1 Shampoo & Conditioner, 12 oz")


def test_pack_sizes_count_as_duplicates():
    a = catalog.duplicate_key("Dove", "Dove Body Wash, 24 oz (Pack of 3)")
    assert a == catalog.duplicate_key("Dove", "Dove Body Wash, 12 Fl Oz")


def test_barcode_forms_match():
    assert catalog.barcodes({"UPC": "071249246030"}) == catalog.barcodes({"EAN": "0071249246030"})


def test_excluded_claims():
    assert catalog.is_excluded("Hot Cream, Powerful Slimming, Fat Burner")
    assert not catalog.is_excluded("Nipple Balm for Breastfeeding Moms")
