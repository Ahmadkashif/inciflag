"""The US rules, as a table. Every entry names its section of 21 CFR.

Read in the eCFR as it stood on 2026-12-28. `scripts/check_rules.py` compares this table with that text.
"""
import re

READ_ON = "2026-12-28"
ALL = frozenset({"eye", "lip", "mouth", "nail", "hair", "skin"})
GENERAL = ALL - {"eye"}          # "cosmetics generally" does not include the eye area, 21 CFR 70.5(a)
OUTSIDE = GENERAL - {"lip", "mouth"}   # "externally applied" leaves out lips and mucous membranes, 21 CFR 70.3(v)


LAW = "601(e)"   # section 601(e) of the Federal Food, Drug, and Cosmetic Act, which is 21 U.S.C. 361(e)


def cite(section):
    return "21 U.S.C. 361(e)" if section == LAW else f"21 CFR {section}"


def link(section):
    if section == LAW:
        return "https://www.govinfo.gov/link/uscode/21/361"
    return f"https://www.ecfr.gov/current/title-21/section-{section}"


# Substances. pattern: matched against a cleaned ingredient name. aerosol: the ban is on aerosols only.
SUBSTANCES = [
    dict(id="bithionol", section="700.11", names=["BITHIONOL"], level="banned",
         why="Any cosmetic that contains bithionol counts as adulterated."),
    dict(id="mercury", section="700.13", level="banned", but_eye=True,
         names=["MERCURY", "THIMEROSAL", "THIOMERSAL", "CALOMEL", "PHENYLMERCURIC ACETATE", "PHENYLMERCURIC NITRATE",
                "PHENYLMERCURIC BORATE", "PHENYLMERCURIC BENZOATE", "PHENYL MERCURIC ACETATE", "MERCUROUS CHLORIDE",
                "MERCURIC CHLORIDE", "MERCURIC IODIDE", "MERCURIC OXIDE", "MERCURY OXIDE", "AMMONIATED MERCURY",
                "MERCURIC SULFIDE", "MERCURY CHLORIDE", "MERCURY IODIDE", "MERCURY SULFIDE"],
         pattern=r"\b(PHENYL ?|ETHYL ?|METHYL ?)?MERCUR(Y|IC|OUS|IAL)\b",
         why="Mercury is not allowed as an ingredient. Only an eye-area product may use it as a preservative, "
             "up to 65 parts per million, when nothing else works."),
    dict(id="vinyl-chloride", section="700.14", level="banned", aerosol=True,
         names=["VINYL CHLORIDE", "CHLOROETHYLENE", "CHLOROETHENE"],
         why="An aerosol cosmetic that contains vinyl chloride counts as adulterated."),
    dict(id="salicylanilides", section="700.15", level="banned",
         names=["TRIBROMSALAN", "DIBROMSALAN", "METABROMSALAN", "TETRACHLOROSALICYLANILIDE",
                "TRIBROMOSALICYLANILIDE", "DIBROMOSALICYLANILIDE"],
         pattern=r"\b(TRI|DI|META)BROMSALAN\b|TETRACHLOROSALICYLANILIDE|(TRI|DI)BROMOSALICYLANILIDE",
         why="These four halogenated salicylanilides are banned at any level."),
    dict(id="zirconium", section="700.16", level="banned", aerosol=True,
         names=["ZIRCONIUM", "ALUMINUM ZIRCONIUM TETRACHLOROHYDREX GLY", "ALUMINUM ZIRCONIUM TRICHLOROHYDREX GLY"],
         pattern=r"\bZIRCON(IUM|YL)\b",
         why="An aerosol cosmetic that contains zirconium counts as adulterated. Sticks and roll-ons are not covered."),
    dict(id="chloroform", section="700.18", names=["CHLOROFORM", "TRICHLOROMETHANE"], level="banned",
         why="Chloroform is not allowed as an ingredient. Traces left from processing are not counted."),
    dict(id="methylene-chloride", section="700.19", level="banned",
         names=["METHYLENE CHLORIDE", "DICHLOROMETHANE"],
         why="Any cosmetic that contains methylene chloride counts as adulterated."),
    dict(id="cfc", section="700.23", level="banned",
         names=["CHLOROFLUOROCARBON", "TRICHLOROFLUOROMETHANE", "DICHLORODIFLUOROMETHANE",
                "DICHLOROTETRAFLUOROETHANE", "TRICHLOROTRIFLUOROETHANE", "CHLOROPENTAFLUOROETHANE"],
         pattern=r"\b(CHLOROFLUOROCARBONS?|CFC|FREON|PROPELLANT)[ -]?(11|12|113|114|115)\b|\bCHLOROFLUOROCARBONS?\b",
         why="Chlorofluorocarbon propellants are not allowed (see also 21 CFR 2.125)."),
    dict(id="hexachlorophene", section="250.250", names=["HEXACHLOROPHENE", "HEXACHLOROPHANE"], level="limited",
         not_for=("lip", "mouth"), max_percent=0.1,
         why="Only as a preservative, never above 0.1 percent, and not in products for lips or mucous membranes."),
    dict(id="cattle", section="700.27", level="ask",
         names=["TALLOW", "BEEF TALLOW", "ADEPS BOVIS", "BOVINE TALLOW"],
         pattern=r"^(BEEF |BOVINE |CATTLE |GRASS ?FED |ORGANIC |PURIFIED |RENDERED )*TALLOW$|^ADEPS BOVIS( \(?TALLOW\)?)?$"
                 r"|\b(BOVINE|CATTLE|BEEF) (BRAIN|SPINAL|EYE|INTESTIN)",
         why="Some cattle materials are banned. Tallow is fine only when made from allowed tissue or with at most "
             "0.15 percent insoluble impurities. A label cannot show this, so ask the supplier for the record."),
]


def _c(name, section, cis, areas, limits=None, note="", lake_eye=False, only=None, also=()):
    return dict(name=name, section=section, ci=cis, areas=frozenset(areas), limits=limits or {}, note=note,
                lake_eye=lake_eye, only=only, also=list(also))


# Colors listed for cosmetics. `areas` is where the listing allows the color. `limits` is percent by area.
COLORS = [
    # 21 CFR part 73, subpart C: no batch certification needed
    _c("ANNATTO", "73.2030", ["75120"], ALL, also=["BIXIN", "NORBIXIN"]),
    _c("CARAMEL", "73.2085", [], ALL),
    _c("CARMINE", "73.2087", ["75470"], ALL, also=["COCHINEAL"]),
    _c("BETA-CAROTENE", "73.2095", ["40800", "75130"], ALL),
    _c("BISMUTH CITRATE", "73.2110", [], {"hair"}, {"hair": 2.0}, "Only for hair on the scalp."),
    _c("DISODIUM EDTA-COPPER", "73.2120", [], {"hair"}, note="Only for shampoos."),
    _c("CHLOROPHYLLIN-COPPER COMPLEX", "73.2125", ["75810"], {"mouth"}, {"mouth": 0.1}, "Only for toothpaste.",
       also=["POTASSIUM SODIUM COPPER CHLOROPHYLLIN"]),
    _c("DIHYDROXYACETONE", "73.2150", [], OUTSIDE),
    _c("BISMUTH OXYCHLORIDE", "73.2162", ["77163"], ALL),
    _c("GUAIAZULENE", "73.2180", [], OUTSIDE),
    _c("HENNA", "73.2190", [], {"hair"}, note="Only for coloring hair, not eyelashes or eyebrows."),
    _c("IRON OXIDES", "73.2250", ["77489", "77491", "77492", "77499"], ALL, also=["IRON OXIDE"]),
    _c("FERRIC AMMONIUM FERROCYANIDE", "73.2298", ["77510"], OUTSIDE | {"eye"}),
    _c("FERRIC FERROCYANIDE", "73.2299", ["77510"], OUTSIDE | {"eye"}),
    _c("CHROMIUM HYDROXIDE GREEN", "73.2326", ["77289"], OUTSIDE | {"eye"}),
    _c("CHROMIUM OXIDE GREENS", "73.2327", ["77288"], OUTSIDE | {"eye"}),
    _c("GUANINE", "73.2329", ["75170"], ALL),
    _c("PYROPHYLLITE", "73.2400", [], OUTSIDE),
    _c("MICA", "73.2496", ["77019"], ALL),
    _c("SILVER", "73.2500", ["77820"], {"nail"}, {"nail": 1.0}, "Only for nail polish."),
    _c("SILVER NITRATE", "73.2550", [], {"eye"}, {"eye": 4.0}, "Only for eyebrows and eyelashes, professional use."),
    _c("TITANIUM DIOXIDE", "73.2575", ["77891"], ALL),
    _c("ALUMINUM POWDER", "73.2645", ["77000"], OUTSIDE | {"eye"}),
    _c("BRONZE POWDER", "73.2646", [], ALL),
    _c("COPPER POWDER", "73.2647", ["77400"], ALL),
    _c("ULTRAMARINES", "73.2725", ["77007"], OUTSIDE | {"eye"}),
    _c("MANGANESE VIOLET", "73.2775", ["77742"], ALL),
    _c("ZINC OXIDE", "73.2991", ["77947"], ALL),
    _c("LUMINESCENT ZINC SULFIDE", "73.2995", [], {"skin", "nail"}, {"skin": 10.0}, "Only facial makeup and nail polish."),
    # 21 CFR part 74, subpart C: each batch must be certified by FDA
    _c("D&C BLACK NO. 2", "74.2052", ["77266"], {"eye", "lip", "nail", "skin"}, only="makeup",
       note="Only for named makeup and nail enamel. Must be a certified batch, not plain carbon black."),
    _c("D&C BLACK NO. 3", "74.2053", ["77267"], {"eye", "skin"}, only="makeup",
       note="Only for eyeliner, eye shadow, mascara and face powder."),
    _c("FD&C BLUE NO. 1", "74.2101", ["42090"], ALL, lake_eye=True),
    _c("D&C BLUE NO. 4", "74.2104", [], OUTSIDE),
    _c("D&C BROWN NO. 1", "74.2151", ["20170"], OUTSIDE),
    _c("FD&C GREEN NO. 3", "74.2203", ["42053"], GENERAL),
    _c("D&C GREEN NO. 5", "74.2205", ["61570"], ALL),
    _c("D&C GREEN NO. 6", "74.2206", ["61565"], OUTSIDE),
    _c("D&C GREEN NO. 8", "74.2208", ["59040"], OUTSIDE, {"skin": 0.01, "hair": 0.01, "nail": 0.01}),
    _c("D&C ORANGE NO. 4", "74.2254", ["15510"], OUTSIDE),
    _c("D&C ORANGE NO. 5", "74.2255", ["45370"], GENERAL, {"lip": 5.0}),
    _c("D&C ORANGE NO. 10", "74.2260", ["45425"], OUTSIDE),
    _c("D&C ORANGE NO. 11", "74.2261", [], OUTSIDE),
    _c("FD&C RED NO. 4", "74.2304", ["14700"], OUTSIDE),
    _c("D&C RED NO. 6", "74.2306", ["15850"], GENERAL),
    _c("D&C RED NO. 7", "74.2307", ["15850"], GENERAL),
    _c("D&C RED NO. 17", "74.2317", ["26100"], OUTSIDE),
    _c("D&C RED NO. 21", "74.2321", ["45380"], GENERAL),
    _c("D&C RED NO. 22", "74.2322", ["45380"], GENERAL),
    _c("D&C RED NO. 27", "74.2327", ["45410"], GENERAL),
    _c("D&C RED NO. 28", "74.2328", ["45410"], GENERAL),
    _c("D&C RED NO. 30", "74.2330", ["73360"], GENERAL),
    _c("D&C RED NO. 31", "74.2331", ["15800"], OUTSIDE),
    _c("D&C RED NO. 33", "74.2333", ["17200"], GENERAL, {"lip": 3.0}),
    _c("D&C RED NO. 34", "74.2334", ["15880"], OUTSIDE),
    _c("D&C RED NO. 36", "74.2336", ["12085"], GENERAL - {"mouth"}, {"lip": 3.0}),
    _c("FD&C RED NO. 40", "74.2340", ["16035"], ALL, lake_eye=True),
    _c("D&C VIOLET NO. 2", "74.2602", ["60725"], OUTSIDE),
    _c("EXT. D&C VIOLET NO. 2", "74.2602a", ["60730"], OUTSIDE),
    _c("FD&C YELLOW NO. 5", "74.2705", ["19140"], ALL, lake_eye=True),
    _c("FD&C YELLOW NO. 6", "74.2706", ["15985"], GENERAL),
    _c("D&C YELLOW NO. 7", "74.2707", [], OUTSIDE),
    _c("EXT. D&C YELLOW NO. 7", "74.2707a", ["10316"], OUTSIDE),
    _c("D&C YELLOW NO. 8", "74.2708", ["45350"], OUTSIDE),
    _c("D&C YELLOW NO. 10", "74.2710", ["47005"], GENERAL),
    _c("D&C YELLOW NO. 11", "74.2711", ["47000"], OUTSIDE),
]

BY_CI = {}
for _color in COLORS:
    for _ci in _color["ci"]:
        BY_CI.setdefault(_ci, []).append(_color)
BY_NAME = {n: c for c in COLORS for n in [c["name"], *c["also"]]}

# Real colorants with no US cosmetics listing. The numbers come from the EU list of cosmetic colorants (Regulation
# 1223/2009, Annex IV), the names from FDA's substance registry. A blank name means the registry did not have one.
UNLISTED = {
    "10006": "Pigment Green 8", "10020": "Acid Green 1", "11680": "Pigment Yellow 1", "11710": "Pigment Yellow 3",
    "11725": "", "11920": "Solvent Orange 1", "12010": "Solvent Red 3", "12120": "Pigment Red 3",
    "12370": "Pigment Red 112", "12420": "Pigment Red 7", "12480": "", "12490": "Pigment Red 5",
    "12700": "Solvent Yellow 16", "13015": "Acid Yellow 9", "14270": "Acid Orange 6", "14720": "Carmoisine",
    "14815": "Food Red 2", "15525": "Pigment Red 68", "15580": "Pigment Red 51", "15620": "Acid Red 88",
    "15630": "Pigment Red 49", "15865": "Pigment Red 48", "15980": "Food Orange 2", "16185": "Amaranth",
    "16230": "Orange G", "16255": "Ponceau 4R", "16290": "", "18050": "Acid Red 1",
    "18130": "", "18690": "", "18736": "", "18820": "Acid Yellow 11",
    "18965": "Acid Yellow 17", "20040": "Pigment Yellow 16", "20470": "Acid Black 1", "21100": "",
    "21108": "Pigment Yellow 83", "21230": "Solvent Yellow 29", "24790": "Acid Red 163", "27755": "Food Black 2",
    "28440": "Brilliant Black 1", "40215": "", "40820": "Beta-apo-8'-carotenal",
    "40825": "", "40850": "Canthaxanthin", "42045": "Acid Blue 1",
    "42051": "Patent Blue V", "42080": "Acid Blue 7", "42100": "", "42170": "Acid Green 22",
    "42510": "Basic Violet 14", "42520": "Basic Violet 2", "42735": "", "44045": "Basic Blue 26",
    "44090": "Green S", "45100": "Acid Red 52", "45190": "Acid Violet 9", "45220": "",
    "45396": "", "45405": "Acid Red 98", "45430": "FD&C Red No. 3 (erythrosine)",
    "50325": "", "50420": "Acid Black 2", "51319": "Pigment Violet 23", "58000": "Pigment Red 83",
    "60724": "Disperse Violet 27", "61520": "", "61585": "", "62045": "Acid Blue 62", "69800": "Pigment Blue 60",
    "69825": "Pigment Blue 64", "71105": "", "73000": "Indigo", "73015": "FD&C Blue No. 2 (indigo carmine)",
    "73385": "Vat Violet 2", "73900": "Pigment Violet 19", "73915": "Pigment Red 122", "74100": "Pigment Blue 16",
    "74160": "Phthalocyanine blue", "74180": "", "74260": "Polychloro copper phthalocyanine",
    "75100": "Crocetin", "75125": "Lycopene", "75135": "", "75300": "Curcumin", "77002": "Aluminum hydroxide",
    "77268": "Coke black", "77346": "", "77480": "Gold", "77745": "",
}
# These also have uses other than color, such as filler or polish. Whether the rule applies depends on why they are there.
TWO_USES = {
    "77004": "Clay", "77120": "Barium sulfate", "77220": "Calcium carbonate", "77231": "Calcium sulfate",
    "77713": "Magnesium carbonate", "77861": "Tin oxide", "77002": "Aluminum hydroxide", "77015": "Colored clay",
}
UNLISTED = {k: v for k, v in UNLISTED.items() if k not in TWO_USES}

# Words that mean an unlisted color even without its number.
UNLISTED_WORDS = {
    "PONCEAU 4R": "16255", "PATENT BLUE V": "42051", "BLU PATENT V": "42051", "BLEU PATENTE V": "42051", "CARMOISINE": "14720", "AMARANTH DYE": "16185",
    "FD&C RED NO. 3": "45430", "FD&C RED NO. 3 LAKE": "45430", "ERYTHROSINE": "45430",
    "FD&C BLUE NO. 2": "73015", "INDIGO CARMINE": "73015", "FD&C RED NO. 2": "16185",
    "PHTHALOCYANINE BLUE": "74160", "COPPER PHTHALOCYANINE": "74160", "PHTHALOCYANINE GREEN": "74260",
    "BRILLIANT BLACK 1": "28440", "GREEN S": "44090", "ACID RED 52": "45100", "SULFORHODAMINE B": "45100",
}
# Real substances that sit a few letters from a banned one. Knowing them keeps "chlorophene" from being "repaired".
LOOKALIKES = ["CHLOROPHENE", "DICHLOROPHENE", "HEXACHLOROPHENOL", "HEXACHLOROETHANE", "CHLORMETHINE", "TRICHLORMETHINE",
              "CHLOROMETHANE", "CHLOROETHANE", "CHLOROTHENE", "ETHYLENE CHLORIDE", "DICHLOROETHANE", "TRICHLOROETHANE",
              "TRICHLOROETHENE", "CHLORODIFLUOROMETHANE", "CHLORODIFLUOROETHANE", "DICHLOROFLUOROMETHANE",
              "DICHLOROFLUOROETHANE", "DICHLOROTRIFLUOROETHANE", "CHLOROTETRAFLUOROETHANE", "MALLOW", "PIXYL CHLORIDE"]
ENDED = {"45430": "81.10", "16185": "81.10"}   # listings that FDA ended by name

PROPELLANTS = re.compile(r"^(BUTANE|ISOBUTANE|PROPANE|DIMETHYL ETHER|HYDROFLUOROCARBON.*|HFC.*|ISOPENTANE BUTANE.*)$")
