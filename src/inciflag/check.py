"""Hold every ingredient against the rule table and say what a person should look at.

banned     the label shows something the rule does not allow
unlisted   a color with no US listing for cosmetics
limited    allowed only in some products or amounts, and the label shows a conflict or cannot settle it
ask        the answer is with the supplier, not on the label
unreadable a color number that is not a known colorant
"""
import re
from dataclasses import asdict, dataclass, field, replace

from . import read, rules

AREAS = [
    ("hairdye", r"hair[- ]?(dye|colou?r)|colou?ration|haarkleur|haarfarbe|coloration|hair-dyes|henna"),
    ("eye", r"mascara|wimpern|augen|\bliner\b|epic ink|eye[- ]?(liner|shadow|brow|lash|pencil|makeup|cream|gel|serum)|eyes?-make|\bbrow\b|en:eyes\b|kajal|kohl"
            r"|fard [aà] paupi|contour des yeux"),
    ("lip", r"\blip|l[eè]vres|lippen|en:lip"),
    ("mouth", r"tooth ?paste|dentifrice|mouth ?wash|zahn|tandpasta|bain de bouche|toothpastes|dental|\boral|listerine|colgate"),
    ("nail", r"\bnail|vernis|nagel"),
    ("hair", r"shampoo|shampoing|conditioner|hair|cheveux|haar"),
    ("skin", r"soap|savon|seife|shower|douche|dusch|bath|lotion|cream|cr[eè]me|deo|body|corps|face|visage|suncare|sunscreen|"
             r"foundation|make-?up|perfume|parfum|eau de|cleans|hand|baby|wipes|lingettes|moistur|serum|shav|rasage|blush|powder"),
]
MAKEUP = re.compile(r"make-?up|mascara|augen|\bliner\b|palette|eye ?-?(liner|shadow)|lip ?stick|lip-|foundation|blush|rouge|nail|vernis|concealer|bronzer|powder", re.I)
AEROSOL = re.compile(r"aerosol|a[eé]rosol", re.I)
SEVERITY = ["banned", "unlisted", "limited", "ask", "unreadable"]


@dataclass
class Flag:
    level: str
    what: str
    raw: str
    section: str
    why: str
    sure: bool = True              # False when the name had to be repaired first
    optional: bool = False

    @property
    def url(self):
        return rules.link(self.section)


@dataclass
class Report:
    items: list = field(default_factory=list)
    flags: list = field(default_factory=list)
    area: str | None = None
    aerosol: bool = False

    def as_dict(self):
        return {"area": self.area, "aerosol": self.aerosol,
                "ingredients": [{"printed": p.raw, "name": n.name or (f"CI {n.ci}" if n.ci else None), "how": n.how,
                                 "options": n.options, "may_contain": p.optional} for p, n in self.items],
                "flags": [asdict(f) | {"rule": rules.cite(f.section), "url": f.url} for f in self.flags]}


def area_of(words):
    """Which part of the body the product is for, from its name and shelf. None when they do not say."""
    words = words.lower()
    return next((area for area, pattern in AREAS if re.search(pattern, words)), None)


def check(text, names, about="", area=None):
    report = Report()
    for piece in read.pieces(text):
        for name in names.standard(piece):
            report.items.append((piece, name))
    report.area = area or area_of(about)
    report.aerosol = bool(AEROSOL.search(about)) or any(
        n.name and rules.PROPELLANTS.match(n.name) for _, n in report.items)
    makeup = bool(MAKEUP.search(about))
    seen = set()
    for piece, name in report.items:
        if piece.negated:
            continue
        for flag in _judge(piece, name, names, report, makeup):
            key = (flag.level, flag.what)
            if key not in seen:
                seen.add(key)
                flag.optional = piece.optional
                report.flags.append(flag)
    report.flags.sort(key=lambda f: SEVERITY.index(f.level))
    return report


def _judge(piece, name, names, report, makeup):
    sure = name.how != "repaired"
    if name.how == "split" or len(piece.raw) > 90:
        piece = replace(piece, raw=name.raw)
    ci = name.ci
    texts = [name.raw, name.name or "", *piece.inner]
    inner_ci = [m.group(1) or m.group(2) for t in piece.inner if (m := _ci(t))]
    for rule in rules.SUBSTANCES:
        printed = any(t in rule["names"] or ("pattern" in rule and re.search(rule["pattern"], t)) for t in texts if t)
        options = [o for o in name.options if o in rule["names"]]
        if rule["id"] == "cattle" and re.search(r"TALLOW[ -]?(TRI|AMI|ATE|ETH|ALK|ALCOHOL|GLYC|ACID)", piece.text):
            continue                       # made from tallow by a chemical step, which 700.27(a)(1)(i) leaves out
        if printed or options:
            yield from _substance(rule, piece, report, sure and not options)
    if ci is None and len(inner_ci) >= 1:
        for one in dict.fromkeys(inner_ci):
            yield from _number(one, piece, names, report, makeup, bool(re.search(r"\bLAKE\b", piece.raw.upper())))
        return
    if ci:
        yield from _number(ci, piece, names, report, makeup, name.lake)
    elif name.name in rules.UNLISTED_WORDS:
        yield _unlisted(rules.UNLISTED_WORDS[name.name], piece, report, sure)
    elif name.name in rules.BY_NAME and re.search(r"NO\. \d", name.name):
        yield from _color([rules.BY_NAME[name.name]], piece, report, makeup, name.lake, sure)
    elif name.name in ("BISMUTH CITRATE", "SILVER NITRATE"):
        yield from _color([rules.BY_NAME[name.name]], piece, report, makeup, False, sure)


def _ci(text):
    from .names import NUMBER
    return NUMBER.match(text)


def _substance(rule, piece, report, sure):
    level, why = rule["level"], rule["why"]
    if rule.get("aerosol") and not report.aerosol:
        return
    if rule.get("but_eye") and report.area == "eye":
        level = "limited"
    if level == "limited" and (report.area in rule.get("not_for", ()) or
                               (piece.percent or 0) > rule.get("max_percent", 100)):
        level = "banned"
    yield Flag(level, rule["id"].replace("-", " "), piece.raw, rule["section"], why, sure)


def _unlisted(ci, piece, report, sure=True):
    label = f"CI {ci}" + (f" ({rules.UNLISTED[ci]})" if rules.UNLISTED[ci] else "")
    if report.area == "hairdye":
        return Flag("limited", label, piece.raw, rules.LAW, "No US listing for cosmetics. The color law leaves out "
                    "hair dyes, but coal-tar dyes need the caution statement and patch test directions on the label.", sure)
    if ci in rules.ENDED:
        return Flag("unlisted", label, piece.raw, rules.ENDED[ci], "FDA ended the listing of this color for cosmetics.", sure)
    return Flag("unlisted", label, piece.raw, rules.LAW,
                "A color may be used in a US cosmetic only if it is listed for that use. This one is not in 21 CFR part 73 "
                "subpart C or part 74 subpart C.", sure)


def _number(ci, piece, names, report, makeup, lake):
    if ci in rules.BY_CI:
        yield from _color(rules.BY_CI[ci], piece, report, makeup, lake, True)
    elif ci in rules.UNLISTED:
        yield _unlisted(ci, piece, report)
    elif ci in rules.TWO_USES:
        yield Flag("limited", f"CI {ci} ({rules.TWO_USES[ci]})", piece.raw, rules.LAW,
                   "Not listed as a cosmetic color, but it also has uses other than color, such as filler or polish. "
                   "Find out why it is in the formula.")
    else:
        near = [k for k in [*rules.BY_CI, *rules.UNLISTED, *rules.TWO_USES] if _one_off(k, ci)]
        hint = f" It is one digit away from {', '.join('CI ' + n for n in sorted(near)[:4])}." if near else ""
        yield Flag("unreadable", f"CI {ci}", piece.raw, rules.LAW, "Not a color number we know. Check the pack." + hint)


def _one_off(a, b):
    apart = [i for i in range(5) if a[i] != b[i]]
    return len(apart) == 1 or (len(apart) == 2 and apart[1] == apart[0] + 1 and a[apart[0]] == b[apart[1]] and a[apart[1]] == b[apart[0]])


def _color(options, piece, report, makeup, lake, sure):
    """A number can stand for two listed colors, such as Red 6 and Red 7. It is fine if one of them is fine."""
    area = "hair" if report.area == "hairdye" else report.area
    if area is None:
        narrow = [c for c in options if len(c["areas"]) == 1 or c["only"]]
        if len(narrow) == len(options) and not (options[0]["only"] and makeup):
            c = options[0]
            yield Flag("limited", c["name"], piece.raw, c["section"], c["note"], sure)
        return
    problems = []
    for c in options:
        if area not in c["areas"]:
            problems.append((c, c["note"] or _area_words(c, area)))
        elif c["only"] and not makeup and area != "eye":
            problems.append((c, c["note"]))
        elif area == "eye" and lake and re.search(r" NO\. ", c["name"]) and not c["lake_eye"]:
            problems.append((c, "The listing for the eye area does not cover the lake form."))
        elif area in c["limits"] and piece.percent and piece.percent > c["limits"][area]:
            problems.append((c, f"Above the limit of {c['limits'][area]:g} percent."))
        else:
            return
    c, why = problems[0]
    yield Flag("limited", " or ".join(dict.fromkeys(o["name"] for o, _ in problems)), piece.raw, c["section"], why, sure)


def _area_words(c, area):
    where = {"eye": "in the area of the eye", "lip": "on the lips", "mouth": "in the mouth", "nail": "on nails",
             "hair": "in the hair", "skin": "on the skin"}[area]
    return f"The listing does not cover use {where}."
