import json
import re

import pytest

from inciflag import rules
from inciflag.check import check
from inciflag.cli import ROOT, main
from inciflag.names import Names


@pytest.fixture(scope="session")
def names():
    return Names()


def found(names, text, about="", area=None):
    return {(f.level, f.what.split(" (")[0]) for f in check(text, names, about, area).flags}


def standard(names, text):
    return [n.name or (n.ci and f"CI {n.ci}") for _, n in check(text, names).items]


# 1. Standard names
@pytest.mark.parametrize("printed, wanted", [
    ("Aqua, Parfum, Glycerin", ["WATER", "FRAGRANCE", "GLYCERIN"]),
    ("Cacamidopropyl Betaine, Sodum Chloride", ["COCAMIDOPROPYL BETAINE", "SODIUM CHLORIDE"]),
    ("Butyrospermum Parkii (Shea) Butter", ["BUTYROSPERMUM PARKII BUTTER"]),
    ("1,2-Hexanediol, Water", ["1,2-HEXANEDIOL", "WATER"]),
    ("Water Glycerin Propylene Glycol Citric Acid", ["WATER", "GLYCERIN", "PROPYLENE GLYCOL", "CITRIC ACID"]),
])
def test_names(names, printed, wanted):
    assert standard(names, printed) == wanted


def test_numbers_in_names_are_never_repaired(names):
    for printed in ("PEG-41 Hydrogenated Castor Oil", "Polyquaternium-997"):
        assert standard(names, printed) == [None]


def test_real_neighbours_stay_apart(names):
    assert standard(names, "Boric Acid, Citric Acid, Citronellal, Citronellol") == ["BORIC ACID", "CITRIC ACID", "CITRONELLAL", "CITRONELLOL"]


def test_unknown_words_are_reported_not_guessed(names):
    [(_, name)] = check("Zorbulated Quuxamine", names).items
    assert name.how == "unknown" and name.name is None


# 2. Banned substances
@pytest.mark.parametrize("printed, what", [
    ("Water, Bithionol", "bithionol"), ("Water, Chlorofrom", "chloroform"), ("Water, Methy1ene Ch1oride", "methylene chloride"),
    ("AQUA GLYCERIN BITHIONOL PARFUM CI 77891", "bithionol"), ("Vinyl Chloride, Butane", "vinyl chloride"), ("Freon 12, Water", "cfc"),
    ("Water, Thiomersal", "mercury"),
])
def test_banned(names, printed, what):
    assert ("banned", what) in found(names, printed, "aerosol spray" if what == "vinyl chloride" else "face cream")


@pytest.mark.parametrize("printed", [
    "Water, Chloroform free, mercury-free formula", "No contiene CFC, Aqua", "Chlorophene, Dichlorophene, Chlorphenesin", "Hydrofluorocarbon 152a, Talc",
    "Tallow Trimonium Chloride, Water",
])
def test_lookalikes_and_denials_are_not_flagged(names, printed):
    assert found(names, printed, "face cream") == set()


# 3. Limits that depend on the product
def test_zirconium_only_in_aerosols(names):
    text = "Aluminum Zirconium Tetrachlorohydrex GLY, Talc"
    assert found(names, text, "roll-on deodorant") == set()
    assert found(names, "Butane, " + text, "deodorant") == {("banned", "zirconium")}


def test_hexachlorophene_amount_and_place(names):
    assert found(names, "Water, Hexachlorophene 0.05%", "face cream") == {("limited", "hexachlorophene")}
    assert found(names, "Water, Hexachlorophene 0.5%", "face cream") == {("banned", "hexachlorophene")}
    assert found(names, "Water, Hexachlorophene 0.05%", "lip balm") == {("banned", "hexachlorophene")}


def test_mercury_near_the_eye(names):
    assert found(names, "Water, Thimerosal 0.005%", "mascara") == {("limited", "mercury")}


def test_color_by_body_area(names):
    assert found(names, "Water, CI 61565", area="eye") == {("limited", "D&C GREEN NO. 6")}
    assert found(names, "Water, CI 61565", area="skin") == set()


# 4. Unlisted colors
@pytest.mark.parametrize("printed", ["CI 16255", "Cl 16255", "C1 16255", "C.I.16255", "CI No. 16255", "C 16255", "CI16255.", "Ponceau 4R", "CI 77491/16255",
                                     "Beads (Agar (and) CI 16255 (and) Water (and) Glycerin)"])
def test_unlisted_color_spellings(names, printed):
    assert ("unlisted", "CI 16255") in found(names, "Water, Glycerin, " + printed, "shower gel")


@pytest.mark.parametrize("printed", ["F.I.L. C16255/1", "Migros France, F-74160 Archamps", "tel 0 850 211 08 10"])
def test_codes_and_postcodes_are_not_colors(names, printed):
    assert not [f for f in found(names, "Water, Glycerin, " + printed, "shower gel") if f[0] == "unlisted"]


def test_other_digits_and_listed_colors(names):
    assert found(names, "Water, CI ١٦٢٥٥", "soap") == {("unlisted", "CI 16255")}
    assert found(names, "Water, CI 77891, CI 19140, CI 42090", "soap") == set()


def test_number_that_is_no_color(names):
    [flag] = check("Water, CI 16265", names, "soap").flags
    assert flag.level == "unreadable" and "CI 16255" in flag.why


# 5. Every flag cites a rule
def test_every_rule_has_a_section_and_link():
    for section in [r["section"] for r in rules.SUBSTANCES] + [c["section"] for c in rules.COLORS] + [rules.LAW, *rules.ENDED.values()]:
        assert re.match(r"21 (CFR|U\.S\.C\.) \d", rules.cite(section))
        assert re.match(r"https://www\.(ecfr|govinfo)\.gov/", rules.link(section))


# 6. Command line and demo
def test_check_exit_codes_and_json(capsys):
    assert main(["check", "--text", "Water, CI 16255", "--about", "soap", "--json"]) == 1
    flag = json.loads(capsys.readouterr().out)["flags"][0]
    assert flag["rule"] == "21 U.S.C. 361(e)" and flag["url"].startswith("https://")
    assert main(["check", "--text", "Water, Glycerin", "--about", "soap"]) == 0
    assert "not a clearance" in capsys.readouterr().out
    assert main(["check", "no-such-file.txt"]) == 2
    assert main(["check", "--text", "  "]) == 2


def test_demo_page_stands_alone(capsys):
    assert main(["demo"]) == 0
    page = (ROOT / "demo" / "index.html").read_text(encoding="utf-8")
    assert not re.search(r"<link|<img|src=[\"']|@import|url\(", page)
    assert "CI 45100" in page and "Invented label" in page


def test_page_numbers_match_the_study():
    results = json.loads((ROOT / "study" / "results.json").read_text())["restricted items"]
    verdicts = [r.split("\t") for r in (ROOT / "study" / "flag_verdicts.tsv").read_text().splitlines() if not r.startswith("#")][1:]
    assert len(verdicts) == results["judged"] and sum(v[3] == "yes" for v in verdicts) == results["really on the label"]


def test_hostile_text_is_escaped_and_fast(names):
    from inciflag.page import _items
    report = check("Water, <script>alert(1)</script>, " + "x" * 5000 + ", " + "((((" * 200 + " water " * 500, names)
    assert "<script>" not in _items(report)
