"""Measure on the held-out half. Needs data/ (see scripts/fetch.py).

  python3 scripts/evaluate.py pool    write what has to be judged by eye to data/judge/
  python3 scripts/evaluate.py seeded  damaged names of restricted substances put into real labels (synthetic)
  python3 scripts/evaluate.py score   read study/flag_verdicts.tsv and study/name_answers.tsv, write study/results.json
"""
import difflib
import json
import random
import re
import sys
from collections import Counter
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
from split_labels import load  # noqa: E402

from inciflag import read, rules  # noqa: E402
from inciflag.check import check  # noqa: E402
from inciflag.names import Names  # noqa: E402

NAMES = Names()
STUDY, JUDGE = ROOT / "study", ROOT / "data" / "judge"
WORDS = {n: r["id"].replace("-", " ") for r in rules.SUBSTANCES if r["level"] != "ask" and not r.get("aerosol") for n in r["names"]}
WORDS |= {n: f"CI {c}" for n, c in rules.UNLISTED_WORDS.items()}
PLAIN = re.compile("|".join([rf"\bCI (?:{'|'.join(rules.UNLISTED)})\b", *(rf"\b{re.escape(w)}\b" for w in WORDS)]))
WIDE = re.compile(r"(?<!\d)(" + "|".join(r"[ .]?".join(n) for n in rules.UNLISTED) + r")(?!\d)")
WIDE_WORDS = re.compile(
    r"bithion|chlorofor|methylene chlor|vinyl ?chlor|salicylanil|romsalan|hexachlor|mercur|thimero|thiomers|calomel|fluorometh|"
    r"chlorofluoro|\bcfc|freon|ponceau|patent ?bl|carmoisin|erythros|phthalocy|brill\w* black|e ?1(?:22|23|24|27|31|32|42|51)\b", re.I)


def key(what):
    return what.split(" (")[0]


def tool(text, about):
    return {key(f.what): f.raw for f in check(text, NAMES, about).flags if f.level in ("banned", "unlisted")
            or f.what in ("hexachlorophene", "mercury") or (f.level == "limited" and key(f.what)[3:] in rules.UNLISTED)}


def plain(text):
    """The simple baseline: look for the exact strings in the rule table, in any letter case."""
    return {WORDS.get(m, m): m for m in PLAIN.findall(re.sub(r"\s+", " ", text.upper()))}


def bare(text):
    """A blunter baseline: any five digits that happen to be one of the unlisted color numbers, plus the same names."""
    return {"CI " + n for n in re.findall(r"(?<!\d)\d{5}(?!\d)", text) if n in rules.UNLISTED} | set(plain(text))


def one(row):
    about = " ".join([row["name"], *row["cat"]])
    wide = {}
    for m in WIDE.finditer(row["text"]):
        wide.setdefault("CI " + re.sub(r"\D", "", m[1]), row["text"][max(0, m.start() - 60):m.end() + 30])
    for m in WIDE_WORDS.finditer(row["text"]):
        wide.setdefault("word " + m[0].lower(), row["text"][max(0, m.start() - 60):m.end() + 30])
    pieces = []
    for raw in re.split(r"[,;]", re.sub(r"^.{0,40}?ingr[a-z]*\s*:", "", row["text"], flags=re.I | re.S)):
        flat = re.sub(r"\s+", " ", raw).strip(" .*").upper()
        if flat:
            pieces.append((flat, NAMES.counts.get(flat) is not None))
    report = check(row["text"], NAMES, about)
    return {"code": row["code"], "us": row["us"], "tool": tool(row["text"], about), "plain": plain(row["text"]), "bare": bare(row["text"]), "wide": wide,
            "pieces": pieces, "how": Counter(n.how for _, n in report.items), "levels": Counter(f.level for f in report.flags),
            "whats": sorted({(f.level, f.what) for f in report.flags})}


def run():
    rows = load("test")
    with Pool(4) as pool:
        return rows, pool.map(one, rows, chunksize=100)


def pool():
    JUDGE.mkdir(exist_ok=True)
    rows, done = run()
    flags, both = [], Counter()
    for row, d in zip(rows, done):
        for what in sorted({*d["tool"], *d["plain"], *(w for w in d["wide"] if w.startswith("CI"))}):
            if what in d["tool"] and what in d["plain"]:
                both[what] += 1
            who = "".join(c for c, s in (("T", d["tool"]), ("P", d["plain"])) if what in s) or "-"
            flags.append((d["code"], what, who, re.sub(r"\s+", " ", d["wide"].get(what) or d["tool"].get(what) or d["plain"].get(what))[:130]))
        seen = " ".join(d["tool"]) + " ".join(d["tool"].values())
        for what, near in d["wide"].items():
            if what.startswith("word") and what[5:].upper() not in seen.upper():
                flags.append((d["code"], what, "-", re.sub(r"\s+", " ", near)[:130]))
    (JUDGE / "flags.tsv").write_text("\n".join("\t".join(f) for f in flags) + "\n")
    print(Counter(f[2] for f in flags), "pairs to judge; both found", sum(both.values()))
    hard = [(p, d["code"]) for d in done for p, ok in d["pieces"] if not ok]
    total = sum(len(d["pieces"]) for d in done)
    print(total, "pieces, exact lookup knows", total - len(hard))
    picked = random.Random(26).sample(hard, 160)
    (JUDGE / "names.tsv").write_text("\n".join(f"{i}\t{p[:400]}" for i, (p, _) in enumerate(picked)) + "\n")


def _damage(name, rng):
    kind = rng.choice(["letter", "swap", "drop", "digit", "space", "comma"])
    letters = [i for i, c in enumerate(name) if c.isalpha() and 0 < i < len(name) - 1]
    i = rng.choice(letters or [1])
    if name.startswith("CI "):
        n = name[3:]
        return rng.choice([("letter", "Cl " + n), ("space", "CI" + n), ("space", "C.I. " + n), ("letter", "C1 " + n), ("space", "ci: " + n),
                           ("comma", "Parfum CI " + n + " Limonene")])
    look = {"O": "0", "I": "l", "L": "1", "E": "F", "R": "P", "M": "RN", "H": "N", "C": "G", "S": "5"}
    if kind == "letter":
        spots = [j for j in letters if name[j] in "EMHCR"]
        if spots:
            i = rng.choice(spots)
            return kind, name[:i] + look[name[i]] + name[i + 1:]
        kind = "drop"
    if kind == "digit":
        spots = [j for j in letters if name[j] in "OIL"]
        if spots:
            i = rng.choice(spots)
            return kind, name[:i] + look[name[i]] + name[i + 1:]
        kind = "drop"
    if kind == "swap" and name[i + 1].isalpha():
        return kind, name[:i] + name[i + 1] + name[i] + name[i + 2:]
    if kind == "space":
        return kind, name[:i] + " " + name[i:]
    if kind == "comma":
        return kind, "Parfum " + name + " Glycerin"
    return "drop", name[:i] + name[i + 1:]


def seeded():
    """Synthetic: real held-out labels, with one restricted name put in and damaged the way a scan or a typist damages it."""
    rng = random.Random(7)
    rows = [r for r in load("test") if r["text"].count(",") >= 8 and "ingred" not in r["text"][60:].lower()]
    subst = [(n, r["id"].replace("-", " ")) for r in rules.SUBSTANCES if r["level"] != "ask" and not r.get("aerosol") for n in r["names"]]
    colors = [(f"CI {c}", f"CI {c}") for c in rules.UNLISTED]
    out = {}
    for group, pool_ in (("banned or limited substances", subst), ("unlisted colors", colors)):
        tally = {}
        for _ in range(600):
            row, (name, what) = rng.choice(rows), rng.choice(pool_)
            kind, shown = _damage(name, rng)
            parts = row["text"].split(",")
            at = rng.randrange(1, min(len(parts), 12))
            text = ",".join([*parts[:at], " " + shown, *parts[at:]])
            t = tally.setdefault(kind, [0, 0, 0])
            t[0] += 1
            t[1] += any(what == w for w in tool(text, "face cream"))
            t[2] += what in plain(text)
        out[group] = {k: dict(zip(("tried", "tool", "plain search"), v)) for k, v in sorted(tally.items())}
        out[group]["all"] = {f: sum(v[f] for v in out[group].values()) for f in ("tried", "tool", "plain search")}
    print(json.dumps(out, indent=1))
    (STUDY / "seeded.json").write_text(json.dumps(out, indent=1) + "\n")


def rows_of(name):
    lines = [r for r in (STUDY / name).read_text().splitlines() if not r.startswith("# ")]
    return [r.split("\t") for r in lines[1:]]


def standard(name):
    color = rules.BY_NAME.get(name)
    return color["ci"][0] if color and color["ci"] else name


def grade(got, answer, also, partly):
    want = set() if answer in "-?" else set(answer.split("|"))
    got = {standard(g) for g in got}
    if not want:
        return "wrong" if got else "rightly silent"
    if got == want or (also and got == {also}):
        return "right"
    if not got:
        return "silent"
    return "partly" if got & (want | {partly}) else "wrong"


def score():
    rows, done = run()
    found = {d["code"]: d for d in done}
    result = {"labels": len(rows), "labels sold in the US": sum(r["us"] for r in rows)}
    verdicts = [(code, item, truth == "yes") for code, item, _, truth in rows_of("flag_verdicts.tsv")]
    result["restricted items"] = {"judged": len(verdicts), "really on the label": sum(v[2] for v in verdicts)}
    for method in ("tool", "plain", "bare"):
        hits = [v for v in verdicts if v[1] in found[v[0]][method]]
        everything = sum(len(d[method]) for d in done)
        assert everything == len(hits), (method, everything, len(hits))
        good = sum(v[2] for v in hits)
        result["restricted items"][method] = {"flagged": len(hits), "correct": good, "precision": round(good / len(hits), 4),
                                              "found of all": round(good / sum(v[2] for v in verdicts), 4)}
    total = sum(len(d["pieces"]) for d in done)
    known = sum(ok for d in done for _, ok in d["pieces"])
    how = sum((d["how"] for d in done), Counter())
    result["pieces"] = {"comma pieces": total, "exact lookup knows": known, "tool pieces": sum(how.values()), "tool": dict(how)}
    vocabulary = sorted(NAMES.counts)
    grades = {"tool": Counter(), "closest spelling": Counter()}
    for printed, answer, also, partly in rows_of("name_answers.tsv"):
        ours = [n.ci or n.name for p in read.pieces(printed) for n in NAMES.standard(p) if n.ci or n.name]
        grades["tool"][grade(ours, answer, also, partly)] += 1
        grades["closest spelling"][grade(difflib.get_close_matches(printed, vocabulary, 1, 0.85), answer, also, partly)] += 1
    result["hard pieces that name an ingredient"] = sum(a not in "-?" for _, a, *_ in rows_of("name_answers.tsv"))
    result["hard names"] = {k: dict(sorted(v.items())) for k, v in grades.items()}
    levels = {"all": Counter(), "US": Counter()}
    items = {"all": Counter(), "US": Counter()}
    for d in done:
        for group in ("all", "US") if d["us"] else ("all",):
            levels[group].update(d["levels"].keys())
            levels[group]["any flag"] += bool(d["levels"])
            items[group].update(what for _, what in d["whats"])
    result["labels with a flag"] = {k: dict(v.most_common()) for k, v in levels.items()}
    result["most common"] = {k: dict(v.most_common(12)) for k, v in items.items()}
    (STUDY / "results.json").write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    {"pool": pool, "seeded": seeded, "score": score}[sys.argv[1]]()
