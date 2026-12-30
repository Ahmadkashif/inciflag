"""Build the list of known names from the labels in the development half only.

A name is kept when at least four different labels print it, or when one label prints it and FDA's registry of
substance names knows it. A rare spelling that the registry does not know is dropped when it is one or two letters
from a name that is 25 times more common, because it is then a misprint. The registry matters here: "boric acid" is
two letters from "citric acid", and it is not a misprint. The registry itself is not copied into this repo.
"""
import gzip
import re
import sys
from collections import Counter
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from inciflag import names as N, read  # noqa: E402
from split_labels import DATA, load  # noqa: E402

LEAST = 4


def registered():
    known = set()
    with open(next((DATA / "unii").glob("UNII_Names*")), encoding="utf-8", errors="replace") as rows:
        for row in rows:
            known.add(re.sub(r" \[[^\]]*\]$", "", row.split("\t")[0].upper()))
    return known


def count(labels):
    seen = Counter()
    for label in labels:
        here = set()
        for piece in read.pieces(label["text"]):
            if piece.negated or not 3 <= len(piece.text) <= 80 or len(piece.text.split()) > 9:
                continue
            if N.NUMBER.match(piece.text) or N.color_name(piece.text) or not any(c.isalpha() for c in piece.text):
                continue
            here.add(piece.text)
        seen.update(here)
    return seen


if __name__ == "__main__":
    dev = load("dev")
    with Pool(4) as pool:
        seen = sum(pool.map(count, [dev[i::8] for i in range(8)]), Counter())
    known = registered()
    kept = {n: c for n, c in seen.items() if c >= LEAST or n in known}
    grams = {}
    for name in kept:
        for gram in N.Names._grams(N.squeeze(name)):
            grams.setdefault(gram, set()).add(name)
    dropped = set()
    for name, c in kept.items():
        flat = N.squeeze(name)
        if name in known or c * 25 > max(kept.values()) or len(flat) < 8:
            continue
        near = Counter(o for g in N.Names._grams(flat) for o in grams.get(g, ()) if kept[o] >= 25 * c)
        for other, shared in near.items():
            if shared >= len(flat) - 8 and N.digits(other) == N.digits(name) and N.squeeze(other) != flat \
                    and N.distance(flat, N.squeeze(other), 2) <= 2:
                dropped.add(name)
                break
    rows = ["# Contains information from Open Beauty Facts, made available under the Open Database License (ODbL) 1.0.",
            "# Ingredient names and the number of labels, of those studied, that print each."]
    rows += [f"{n}\t{c}" for n, c in sorted(kept.items(), key=lambda x: (-x[1], x[0])) if n not in dropped]
    out = Path(__file__).resolve().parent.parent / "src/inciflag/names.tsv.gz"
    out.write_bytes(gzip.compress(("\n".join(rows) + "\n").encode(), mtime=0))
    print(len(dev), "labels,", len(seen), "spellings,", len(kept), "kept,", len(dropped), "misprints dropped,", out.stat().st_size, "bytes")
    print(sorted(dropped)[:40])
