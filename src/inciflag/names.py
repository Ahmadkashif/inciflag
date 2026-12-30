"""Give each piece its standard name, and say how sure that is.

exact      the name is in the list of known names
repaired   one known name is clearly the closest, and every digit agrees
split      the label lost its commas, and the words were cut into known names
unclear    several known names are about as close
unknown    nothing is close
"""
import gzip
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from functools import lru_cache
from importlib import resources

from . import rules

SAME = {
    "WATER": ["AQUA", "EAU", "PURIFIED WATER", "AQUA/WATER", "WATER/AQUA", "WATER/EAU", "AQUA/WATER/EAU", "WATER/AQUA/EAU",
              "AQUA/EAU", "DEIONIZED WATER", "DISTILLED WATER", "WASSER", "AGUA", "ACQUA", "AQUA / WATER", "AQUA / WATER / EAU",
              "WATER / AQUA / EAU", "WATER / EAU", "WATER / AQUA"],
    "FRAGRANCE": ["PARFUM", "PERFUME", "PARFUM/FRAGRANCE", "FRAGRANCE/PARFUM", "PARFUM / FRAGRANCE", "FRAGRANCE / PARFUM", "PROFUMO", "AROMA/FRAGRANCE"],
    "FLAVOR": ["AROMA", "FLAVOUR", "AROMA/FLAVOR", "FLAVOR/AROMA", "AROMA / FLAVOR", "FLAVOR / AROMA"],
    "ALCOHOL DENAT": ["ALCOHOL DENAT.", "DENATURED ALCOHOL", "SD ALCOHOL"],
    "GLYCERIN": ["GLYCERINE", "GLYCEROL"],
    "HYDROFLUOROCARBON 152A": ["HFC-152A", "HFC 152A", "1,1-DIFLUOROETHANE"],
    "BEESWAX": ["CERA ALBA", "BEESWAX/CERA ALBA", "CIRE D'ABEILLE"],
    "PETROLATUM": ["PETROLEUM JELLY"],
    "MINERAL OIL": ["PARAFFINUM LIQUIDUM"],
    "SODIUM BICARBONATE": ["BAKING SODA"],
}
SAME_AS = {other: name for name, others in SAME.items() for other in others}
COLOR = re.compile(r"^(?:(EXT)\.? )?(?:(FD&C|D&C|FDC|DC|FD & C|D & C) )?(RED|YELLOW|BLUE|GREEN|ORANGE|VIOLET|BLACK|BROWN)(?: NO)?[ .#-]*(\d{1,2})"
                   r"(?: ((?:ALUMINUM |ALUMINIUM |CALCIUM |BARIUM |AL |CA )?LAKE))?$")
NUMBER = re.compile(r"^(?:.*\b)?CI ?(\d{5})(?::\d)?\b|^(\d{5})(?::\d)?$")
_BY_SHADE = defaultdict(list)
for _color in rules.COLORS:
    _m = re.match(r"(?:EXT\. )?(?:FD&C|D&C) (\w+) NO\. (\d+)$", _color["name"])
    if _m:
        _BY_SHADE[_m.groups()].append(_color["name"])


@dataclass
class Name:
    raw: str
    name: str | None
    how: str
    options: list = field(default_factory=list)
    ci: str | None = None
    lake: bool = False


def color_name(text):
    """'YELLOW 5 LAKE' and 'FD&C YELLOW NO. 5' are one color under US rules."""
    m = COLOR.match(text.replace("NO.", "NO"))
    if not m:
        return None
    ext, _, shade, number, lake = m.groups()
    if (shade, number) in (("RED", "3"), ("RED", "2"), ("BLUE", "2")):
        return f"FD&C {shade} NO. {number}", bool(lake)
    known = _BY_SHADE.get((shade, number), [])
    if len(known) > 1:
        known = [k for k in known if k.startswith("EXT") == bool(ext)]
    return (known[0], bool(lake)) if known else None


def distance(a, b, most):
    """Edits between two strings, swaps counted as one. Gives up above `most`."""
    if abs(len(a) - len(b)) > most:
        return most + 1
    before, last = None, list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        row = [i] + [0] * len(b)
        for j, cb in enumerate(b, 1):
            cost = min(last[j] + 1, row[j - 1] + 1, last[j - 1] + (ca != cb))
            if before and j > 1 and ca == b[j - 2] and a[i - 2] == cb:
                cost = min(cost, before[j - 2] + 1)
            row[j] = cost
        if min(row) > most:
            return most + 1
        before, last = last, row
    return last[-1]


def digits(text):
    return re.findall(r"\d+", text)


def squeeze(text):
    """Letters and digits only, accents removed."""
    if not text.isascii():
        text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    return re.sub(r"[^A-Z0-9]", "", text)


class Names:
    def __init__(self, counts=None):
        if counts is None:
            with resources.files("inciflag").joinpath("names.tsv.gz").open("rb") as f:
                rows = gzip.decompress(f.read()).decode().splitlines()
            counts = {n: int(c) for n, c in (r.split("\t") for r in rows if not r.startswith("#"))}
        self.counts = dict(counts)
        self.banned = set()
        for rule in rules.SUBSTANCES:
            for name in rule["names"]:
                self.counts.setdefault(name, 1)
                self.banned.add(name)
        for name in [*rules.BY_NAME, *rules.UNLISTED_WORDS, *rules.LOOKALIKES, *SAME, *SAME_AS]:
            self.counts.setdefault(name, 1)
        self.squeezed, self.grams = {}, defaultdict(set)
        for name in sorted(self.counts, key=lambda n: (-self.counts[n], n)):
            self.squeezed.setdefault(squeeze(name), name)
            for gram in self._grams(squeeze(name)):
                self.grams[gram].add(name)
        self.longest = max(len(n.split()) for n in self.counts)
        self.close = lru_cache(maxsize=200_000)(self._close)

    @staticmethod
    def _grams(text):
        return {text[i:i + 3] for i in range(len(text) - 2)}

    def exact(self, text):
        if text in self.counts:
            return SAME_AS.get(text, text)
        hit = self.squeezed.get(squeeze(text))
        if hit and len(squeeze(text)) > 3:
            return SAME_AS.get(hit, hit)
        return None

    def _close(self, text):
        """The nearest known names: (edits, names). Digits must agree, because PEG-7 is not PEG-8."""
        flat = squeeze(text)
        most = 0 if len(flat) < 6 else 1 if len(flat) < 10 else 2 if len(flat) < 18 else 3 if len(flat) < 28 else 4
        if not most:
            return 0, []
        shared = defaultdict(int)
        grams = self._grams(flat)
        for gram in grams:
            for name in self.grams.get(gram, ()):
                shared[name] += 1
        need = max(1, len(grams) - 3 * most)
        best, names = most + 1, []
        for name, n in shared.items():
            if n < need or digits(name) != digits(text):
                continue
            d = distance(flat, squeeze(name), min(best, most))
            if d < best:
                best, names = d, [name]
            elif d == best and d <= most:
                names.append(name)
        return best, sorted({SAME_AS.get(n, n) for n in names})

    def look(self, text):
        color = color_name(text)
        if color:
            return Name(text, color[0], "exact", lake=color[1])
        m = NUMBER.match(text)
        number = m and (m.group(1) or m.group(2))
        # Five bare digits can be a postcode or a lot. They count as a color only when the number is a known one.
        if number and (m.group(1) or number in rules.BY_CI or number in rules.UNLISTED or number in rules.TWO_USES):
            return Name(text, None, "exact", ci=number, lake=bool(re.search(r"\bLAKE\b|:\d", text)))
        name = self.exact(text) or (len(text) > 6 and self.exact(re.sub(r"(?<=[A-Z]{4})\d$", "", text)))   # "JUICE1" has a footnote
        if name:
            return Name(text, name, "exact")
        if "/" in text:
            sides = [self.exact(s.strip()) for s in text.split("/")]
            if all(sides) and len(set(sides)) == 1:
                return Name(text, sides[0], "exact")
        _, names = self.close(text)
        if not names and re.search(r"[A-Z][01]|[01][A-Z]", text):       # "METHY1ENE" and "CH1OROFORM"
            plain = re.sub(r"(?<=[A-Z])0|0(?=[A-Z])", "O", text)
            for letter in "LI":
                names = names or self.close(re.sub(r"(?<=[A-Z])1|1(?=[A-Z])", letter, plain))[1]
        if len(names) == 1:
            return Name(text, names[0], "repaired")
        if len(names) > 1:
            common = sorted(names, key=lambda n: -self.counts.get(n, 0))
            # A name seen far more often wins the tie, unless a banned name is among the options.
            if not self.banned & set(names) and self.counts[common[0]] >= 20 * self.counts[common[1]]:
                return Name(text, common[0], "repaired")
            return Name(text, None, "unclear", options=common[:5])
        return Name(text, None, "unknown")

    def cut(self, text):
        """Find known names in a run of words with no separators. Returns None if most words do not fit."""
        words = text.split()
        if len(words) < 2 or len(words) > 400:
            return None
        best = [(0, None)] + [(10 ** 9, None)] * len(words)
        for end in range(1, len(words) + 1):
            best[end] = (best[end - 1][0] + 3 * len(words[end - 1]) + 1, (end - 1, None))
            for start in range(max(0, end - self.longest), end):
                run = " ".join(words[start:end])
                color = color_name(run) or (NUMBER.fullmatch(run) and (run,))
                name = color[0] if color else self.exact(run)
                if name and best[start][0] + 1 < best[end][0]:
                    best[end] = (best[start][0] + 1, (start, run))
        runs, loose, end = [], [], len(words)
        while end:
            start, run = best[end][1]
            if run:
                runs.append((start, run))
            else:
                loose.append((start, words[start]))
            end = start
        if len(runs) < 2 or sum(len(w) for _, w in loose) > 0.4 * len(text):
            return None
        merged = []
        for start, word in sorted(loose):
            if merged and merged[-1][0] + len(merged[-1][1].split()) == start:
                merged[-1] = (merged[-1][0], merged[-1][1] + " " + word)
            else:
                merged.append((start, word))
        return [run for _, run in sorted(runs + merged)]

    def _around(self, text):
        """Names printed in the same run as a color number, as in 'BITHIONOL PARFUM CI 77891'."""
        out = []
        for side in re.split(r"\bCI ?\d{5}(?::\d)?", text):
            side = side.strip(" /.:-")
            if len(side) < 3:
                continue
            one = self.look(side)
            if one.how == "unknown" and (parts := self.cut(side)):
                out.extend(self.look(p) for p in parts)
            else:
                out.append(one)
        for one in out:
            one.how = "split" if one.how == "exact" else one.how
        return out

    def standard(self, piece):
        """One piece can hold several ingredients when the commas were lost."""
        found = self.look(piece.text)
        if found.ci:
            return [found, *self._around(piece.text)]
        if found.how == "exact":
            return [found]
        whole = clean_middle(piece)
        if whole:
            again = self.look(whole)
            if again.how == "exact" and not again.ci:
                return [again]
        parts = self.cut(piece.text)
        if parts:
            out = []
            for part in parts:
                one = self.look(part)
                if one.how == "exact":
                    one.how = "split"
                out.append(one)
            if found.how != "repaired" or all(p.how == "split" for p in out):
                return out
        if found.how in ("unknown", "unclear"):
            inside = [self.look(text) for text in piece.inner]
            if sum(i.how == "exact" for i in inside) >= 3:      # "Blue Beads (Agar, Water, CI 74160)"
                return inside
            for text in piece.inner:                 # "Vitamin E (Tocopherol)"
                inside = self.look(text)
                if inside.how == "exact":
                    inside.raw = piece.text
                    return [inside]
        return [found]


def clean_middle(piece):
    """'BUTYROSPERMUM PARKII (SHEA) BUTTER' is also known with the common name left in."""
    if not piece.inner or not piece.raw:
        return None
    return re.sub(r"\s+", " ", re.sub(r"[()\[\]]", " ", piece.raw)).strip(" .,*").upper()
