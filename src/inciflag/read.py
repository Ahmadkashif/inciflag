"""Turn the text of a label into pieces, one per ingredient, in label order."""
import html
import re
import unicodedata
from dataclasses import dataclass, field

from . import rules

KNOWN = {*rules.BY_CI, *rules.UNLISTED, *rules.TWO_USES}

HEAD = re.compile(
    r"^\W*(?:(?:full |other |active |inactive |all |key |cosmetic |non.?medicinal )*(?:ingredients?|ingr[eé]dients?|"
    r"ingredientes|ingredienti|ingrediënten|inhaltsstoffe|bestandteile|inci|composition|sastojci|sk[lł]adniki|zutaten)"
    r"(?:\s*(?:/|\(|list|inci|liste)[^:]{0,40})?)\s*[:;.\-]+\s*", re.I)
INNER_HEAD = re.compile(r"\b(?:(?:in|non.?)?(?:active|other|medicinal)\s*)?ingr[eé]di[a-zé]*\b(?:[^:;,.]{0,80}:)?", re.I)
MAY = re.compile(r"\+\s*/\s*-|±|\b(?:may contain|peut contenir|kann enthalten|puede contener|può contenere|kan bevatten)\b[^:,\[(]{0,20}[:\[(]?", re.I)
STOP = re.compile(r"\b(?:warnings?|cautions?|directions?(?: for use)?|avertissement|pr[eé]cautions?|made in|fabriqu[eé] en|"
                  r"distributed by|dist\. by|keep out of|conseils? d['e]|mode d['e]emploi|for external use|manufactured (?:by|for))\b", re.I)
NEGATED = re.compile(r"\b(?:free(?: of| from)?|without|contains no|does not contain|no added|sans|ohne|sin|senza|zonder|frei von|not? contiene|"
                     r"ne contient pas|0\s?%)\b", re.I)
PERCENT = re.compile(r"(\d+(?:[.,]\d+)?)\s*(%|ppm\b|percent\b)", re.I)
FIVE = re.compile(r"\d{5}")


@dataclass
class Piece:
    raw: str                       # as printed
    text: str                      # cleaned, upper case, without brackets
    inner: list = field(default_factory=list)   # what stood in the brackets
    optional: bool = False         # listed after "may contain"
    percent: float | None = None
    negated: bool = False


def tidy(text):
    text = html.unescape(html.unescape(text))
    text = unicodedata.normalize("NFKC", text).replace("\u00ad", "").replace("\u200b", "")
    text = text.translate(str.maketrans({"’": "'", "‘": "'", "–": "-", "—": "-", "‐": "-", "‑": "-", "，": ",", "、": ",",
                                         "•": ",", "·": ",", "●": ",", "|": ",", "{": "(", "}": ")", "_": " ", "®": "", "™": ""}))
    text = "".join(str(unicodedata.decimal(c)) if c.isdecimal() and not c.isascii() else c for c in text)
    # Factory codes such as "F.I.L. C168811/1" look like color numbers. Take them out first.
    text = re.sub(r"\bF[.,]?\s?[IL1l]{1,2}[.,]?\s?L?[.,]?\s*:?\s*[A-Z]?\s?\d{4,8}(?:\s?/\s?\d+)?|\b[A-Z]\d{5,8}\s?/\s?\d{1,2}\b", " ", text, flags=re.I)
    # OCR reads the I in "CI" as 1 or l. A 1 counts only when five more digits follow it.
    text = re.sub(r"\bC\s?[.,]?\s?(?:[Il]\s?[.,:]?\s?(?=(?:NO\.?\s?)?\d{2})|1\s?[.,:]?\s?(?=\d{5}(?!\d)))", "CI ", text, flags=re.I)
    text = re.sub(r"\bCI\s*(?:NO|N°|NR|#)?\s*[.:°]*\s*(?=\d{5})", "CI ", text, flags=re.I)
    text = re.sub(r"\b(\d{2})[. ](\d{3})\b(?=\s*(?:[,;.)/:]|$))", lambda m: m[1] + m[2] if m[1] + m[2] in KNOWN else m[0], text)
    # "C 16255" and "COLOUR 16255" count when the number is a known color.
    text = re.sub(r"\b(?:C|COLOU?R(?:ANT)?E?S?|CORANTES?)[ :.]{0,3}(?:[A-Z]{3,9} )?(\d{5})\b",
                  lambda m: f"CI {m[1]}" if m[1] in KNOWN else m[0], text, flags=re.I)
    text = re.sub(r"\b(FD|D)\s?&\s?C\b", r"\1&C", text, flags=re.I)
    text = re.sub(r"\bNO\s?[.,]?\s?(?=\d)", "NO ", text, flags=re.I)
    return text


def split(text):
    """Cut at separators, but not inside brackets or inside a name such as 1,2-Hexanediol."""
    text = re.sub(r"\(\s*and\s*\)", ",", text, flags=re.I)
    text = re.sub(r"(\w)-\s*\n\s*(?=\w)", r"\1", text)
    commas = len(re.findall(r"[,;]", text))
    lines = len(re.findall(r"\n\s*\S", text))
    text = re.sub(r"\s*\n\s*", " " if commas > lines or lines == 0 else ", ", text)
    if commas < 2 and len(re.findall(r"\s[-*/]\s", text)) >= 3:
        text = re.sub(r"\s[-*/]\s", ", ", text)
    out, start, depth = [], 0, 0
    for i, ch in enumerate(text):
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth = max(0, depth - 1)
        elif depth and ch in ",;" and _never_closes(text, i):
            depth = 0
        if depth:
            continue
        cut = ch == ";"
        if ch == ",":
            before, after = text[max(0, i - 5):i], text[i + 1:i + 6]
            digits = before[-1:].isdigit() and after[:1].isdigit()
            cut = not digits or bool(FIVE.fullmatch(before) and FIVE.match(after))
        elif ch == ".":
            word = re.search(r"([A-Za-z&]+)$", text[max(0, i - 12):i])
            short = word and word.group(1).upper() in {"NO", "EXT", "D&C", "VAR", "SPP", "SP", "SSP", "ST", "L", "A", "B", "C", "INC", "EXTR"}
            cut = not short and (i + 1 == len(text) or text[i + 1].isspace())
        if cut:
            out.append(text[start:i])
            start = i + 1
    out.append(text[start:])
    return [p.strip() for p in out if p.strip(" .,*-")]


def _never_closes(text, i):
    """A bracket that was opened and has no end within 120 characters was a misprint."""
    ahead = text[i:i + 120]
    close, open_ = re.search(r"[)\]]", ahead), re.search(r"[(\[]", ahead)
    return not close or bool(open_ and open_.start() < close.start())


def clean(text):
    text = PERCENT.sub(" ", text)
    text = re.sub(r"[*†‡°¹²³^+\"“”<>=~•¤§]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip(" .,:;-/'()[]")
    return text.upper()


def pieces(text):
    text = tidy(text)
    text = HEAD.sub("", text)
    text = _drop_prose(text)
    found, optional = [], False
    marks = [m for m in MAY.finditer(text)]
    spans, at = [], 0
    for mark in marks:
        spans.append((text[at:mark.start()], optional))
        optional, at = True, mark.end()
    spans.append((text[at:], optional))
    for part, is_optional in spans:
        for raw in split(part):
            found.extend(_piece(raw, is_optional))
    return found


def _drop_prose(text):
    """Skip from a word such as "Directions" to the next "Ingredients:" heading, or to the end."""
    kept = []
    for i, part in enumerate(INNER_HEAD.split(text)):
        stop = STOP.search(part, 0 if i else 60)
        kept.append(part[:stop.start()] if stop else part)
    return ", ".join(kept)


def brackets(raw):
    """The text outside brackets, and each run of text inside them, however deep."""
    outer, inner, depth = [], [""], 0
    for ch in raw:
        if ch in "([":
            depth += 1
            inner.append("")
            outer.append(" ")
        elif ch in ")]":
            depth = max(0, depth - 1)
            inner.append("")
        elif depth:
            inner[-1] += ch
        else:
            outer.append(ch)
    return "".join(outer), [x for x in inner if x.strip()]


def _piece(raw, optional):
    negated = bool(NEGATED.search(raw))
    amount = PERCENT.search(raw)
    percent = None
    if amount:
        percent = float(amount.group(1).replace(",", "."))
        if amount.group(2).lower() == "ppm":
            percent /= 10000
    outer, groups = brackets(raw)
    outer = clean(outer)
    inner = [clean(x) for group in groups for x in split(group.replace("/", ", "))]
    numbers = re.findall(r"(?<!\d)\d{5}(?!\d)", outer)
    if len(numbers) > 1 and re.search(r"\bCI\b", outer):      # "CI 77491 CI 77492" and "CI 77491/77492"
        lead = clean(re.sub(r"\bCI\b|\b\d{5}\b(?::\d)?|[/&]", " ", outer))
        return [Piece(raw, f"CI {n}", inner + ([lead] if lead else []), optional, percent, negated) for n in numbers]
    if not outer and not inner:
        return []
    return [Piece(raw, outer or inner[0], [x for x in inner if x], optional, percent, negated)]
