import importlib.util

spec = importlib.util.spec_from_file_location("compare", "scripts/10_compare.py")
compare = importlib.util.module_from_spec(spec)
spec.loader.exec_module(compare)


def test_tally_maps_sides_back_and_ignores_ties_in_the_p_value():
    key = {q: {"A": "combined", "B": "top_rated"} for q in "abcdef"} | {"g": {"A": "top_rated", "B": "combined"}}
    out = compare.tally({**{q: "A" for q in "abcde"}, "f": "Same", "g": "B"}, key)
    assert (out["combined"], out["top_rated"], out["same"]) == (6, 0, 1)
    assert out["p_value"] == 0.031
