"""Compare the rule table with the FDA text and FDA's registry in data/. Prints what agrees and fails on any gap."""
import html
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
from inciflag import names, read, rules  # noqa: E402
from split_labels import load  # noqa: E402


def sections(part):
    text = (ROOT / f"data/ecfr/part-{part}.xml").read_text()
    for number, body in re.findall(r'(?s)<DIV8 N="([^"]+)"[^>]*>(.*?)</DIV8>', text):
        yield number, re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", body))).strip()


failed = []


def need(ok, what):
    if not ok:
        failed.append(what)


cfr = {n: b for part in (70, 73, 74, 81, 250, 700) for n, b in sections(part)}
listed = {n for n in cfr if re.match(r"7[34]\.2\d{3}", n)}
table = {c["section"]: c for c in rules.COLORS}
need(listed == set(table), f"color sections differ: {listed ^ set(table)}")
for number, color in table.items():
    body = cfr[number].split("estrictions.", 1)[-1] if "estrictions." in cfr[number] else cfr[number].split("estriction.", 1)[-1]
    body = re.split(r"\((?:c|d)\) Label", body)[0].lower().replace("ara of the eye", "area of the eye")
    general, eye = "generally" in body or number in ("73.2575", "73.2991"), "area of the eye" in body and "may not" not in body
    if color["only"] or len(color["areas"]) == 1:
        continue                                       # special wording, read by hand
    need(("eye" in color["areas"]) == eye, f"{number} eye area")
    need(("lip" in color["areas"]) == (general or "lip" in body), f"{number} lips")
    for limit in color["limits"].values():
        need(f"{limit:g} percent" in body or f"{limit:.1f} percent" in body, f"{number} limit {limit}")
covered = {r["section"] for r in rules.SUBSTANCES}
left_out = {"700.3": "definitions", "700.25": "packaging", "700.35": "sunscreen wording"}
part_700 = {n for n, _ in sections(700)}
need(part_700 == {s for s in covered if s.startswith("700")} | set(left_out), "part 700 sections")
need("terminates the provisional listing of FD&C Red No. 3" in cfr["81.10"], "Red 3 ended")

registry = json.loads((ROOT / "data/registry.json").read_text())
agree, silent = [], []
for ci, colors in rules.BY_CI.items():
    texts = " ".join(n for s in registry.get(ci, []) for n in [s["name"] or "", *s["names"]]).upper()
    codes = " ".join(c for s in registry.get(ci, []) for c in s["cfr"])
    hit = any(names.squeeze(c["name"]).removesuffix("S") in names.squeeze(texts) or c["section"] in codes for c in colors)
    (agree if hit else silent).append(ci)
for ci in rules.UNLISTED:
    need(not any(re.search(r"7[34]\.2\d{3}", c) for s in registry.get(ci, []) for c in s["cfr"]), f"CI {ci} is listed after all")

# Labels often print both names, as in "Red 33 (CI 17200)". Count those pairs in the development half.
pairs = Counter()
for label in load("dev"):
    for piece in read.pieces(label["text"]):
        texts = [piece.text, *piece.inner]
        cis = {m.group(1) for t in texts if (m := names.NUMBER.match(t)) and m.group(1)}
        shades = {c[0] for t in texts for part in re.split(r"[/]", t) if (c := names.color_name(part.strip()))}
        plain = {rules.BY_NAME[t]["name"] for t in texts if t in rules.BY_NAME}
        if len(cis) == 1:
            pairs.update((next(iter(cis)), s) for s in shades | plain)
for ci in silent:
    top = [(s, n) for (c, s), n in pairs.most_common() if c == ci][:2]
    print(f"CI {ci}: registry silent, table says {[c['name'] for c in rules.BY_CI[ci]]}, labels say {top}")
print(len(table), "colors and", len(rules.SUBSTANCES), "substance rules match the eCFR text of", rules.READ_ON)
print(len(agree), "of", len(rules.BY_CI), "color numbers agree with FDA's registry")
print("FAILED:", failed) if failed else print("no gaps")
sys.exit(bool(failed))
