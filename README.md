# inciflag

Cosmetic ingredient lists arrive misspelled, scanned badly, in mixed languages and without commas, so a search for a restricted name can miss it. inciflag turns the list into standard names and flags what US cosmetic rules prohibit or restrict, with the rule cited.

![Demo page: a shower gel label with corrections written above the misprints and one color ringed](demo/screenshot.png)

## Quick start

```
uv sync
uv run inciflag demo
uv run inciflag check --text "Aqua, Sodum Chloride, Chlorofrom, Cl 16255" --about "face cream"
uv run inciflag names label.txt
uv run pytest
```

`check` reads a file, `--text` or standard input. Add `--json` for data, and `--area eye` (or lip, mouth, nail, hair, hairdye, skin) when the product name does not say where it is used. It exits with 0 for no flag, 1 for a flag and 2 for unreadable input. The demo works offline and writes `demo/index.html`.

## How it works

1. **Read.** Cut the list into pieces. Handle brackets, "may contain", lost commas, factory codes and scan errors such as "Cl" for "CI".
2. **Name.** Look each piece up in about 5,700 known names, then try the closest spelling. Digits must agree, because PEG-7 is not PEG-8. If two names are equally close, it says so and does not pick one.
3. **Check.** Hold each name against ten substance rules and 65 listed colors, with the product type taken into account.
4. **Report.** Each flag has a level: `banned`, `unlisted` (a color with no US cosmetics listing), `limited`, `ask` (the supplier has the answer) or `unreadable`.

It is plain Python with no other packages. No AI model runs in it.

## Measured results

The rules were built on one half of the Open Beauty Facts labels and then frozen (`study/frozen.sha256`). The numbers below are from the other half: 13,026 labels, 2,015 of them marked as sold in the US.

**Finding restricted ingredients on real labels: a bare number search is just as good.** We judged 645 candidates from the tool, both searches and a wider net. 638 were really on the label, nearly all of them color numbers.

| Method | Found, of 638 | Flags that were right |
|---|---|---|
| inciflag | 628 (98.4%) | 628 of 629 |
| Search for the bare five-digit number | 633 (99.2%) | 633 of 640 |
| Search for the exact text, such as "CI 16255" | 555 (87.0%) | 555 of 556 |

The tool does not beat the bare number search here. It found five fewer, with six fewer false hits.

**Reading hard names: better than the closest spelling.** We drew 160 random pieces that an exact lookup did not know. 123 of them named an ingredient.

| Method | Fully right | Partly right | No answer | Wrong |
|---|---|---|---|---|
| inciflag | 81 | 13 | 26 | 3 |
| Closest spelling (Python difflib, 0.85) | 43 | 0 | 76 | 4 |

Of the 37 pieces that named nothing clear, inciflag gave a name to two and difflib to none.

**Damaged names of restricted substances (synthetic).** We put one restricted name into a real label and damaged it with a letter swap, a scan error, a gap or a lost comma, 600 times. inciflag caught 592, and an exact text search caught 139. We wrote both the damage and the tool, so expect less on real errors.

**What the labels show.** 634 of the 13,026 labels got a flag, but only 22 of the 2,015 US ones. No label in either half named chloroform, bithionol, methylene chloride, vinyl chloride or hexachlorophene.

To repeat this, run `python3 scripts/fetch.py`, then `python3 scripts/evaluate.py score` and `seeded`. The data changes daily, so a new download gives other numbers.

## Limits

- Before the freeze we also counted, over both halves, how often each banned substance occurs. No other held-out text was used.
- An AI assistant judged the candidates and wrote the 160 answers. No chemist or regulatory expert checked them.
- For 552 of the 645 candidates, the tool and the exact search agreed. We read only a random 45 of those.
- "Found of 638" counts what at least one method pointed at. A number that the scan garbled beyond the wider net is missed by all of them and not counted.
- The known names come from labels, not from the official INCI dictionary, which we did not use. Some are common words such as "organic", some foreign names stay foreign, and rare ingredients are missing.
- A repair can be wrong. "Methylhydroxyethylcellulose" became cetyl hydroxyethylcellulose. Repaired names are marked so you can check the pack.
- A label rarely shows amounts, purity or why an ingredient is there. Rules that depend on those come out as `limited` or `ask`.
- It leaves out warning statements, drug rules such as sunscreen filters, state law and safety assessment.
- The color law leaves out coal-tar hair dyes, so on hair dye those colors are shown as `limited`.
- Most labels in the data are from outside the US, where the flagged colors can be allowed. A flag does not say a product breaks the law.
- No flag is not a clearance. This is not legal, tax or medical advice.

## Rules

eCFR text of 2026-12-28, read on 2026-12-31. `scripts/check_rules.py` compares the table with the eCFR text.

| Rule | Source | Link |
|---|---|---|
| bithionol | 21 CFR 700.11 | https://www.ecfr.gov/current/title-21/section-700.11 |
| mercury | 21 CFR 700.13 | https://www.ecfr.gov/current/title-21/section-700.13 |
| vinyl chloride | 21 CFR 700.14 | https://www.ecfr.gov/current/title-21/section-700.14 |
| salicylanilides | 21 CFR 700.15 | https://www.ecfr.gov/current/title-21/section-700.15 |
| zirconium | 21 CFR 700.16 | https://www.ecfr.gov/current/title-21/section-700.16 |
| chloroform | 21 CFR 700.18 | https://www.ecfr.gov/current/title-21/section-700.18 |
| methylene chloride | 21 CFR 700.19 | https://www.ecfr.gov/current/title-21/section-700.19 |
| cfc | 21 CFR 700.23 | https://www.ecfr.gov/current/title-21/section-700.23 |
| hexachlorophene | 21 CFR 250.250 | https://www.ecfr.gov/current/title-21/section-250.250 |
| cattle | 21 CFR 700.27 | https://www.ecfr.gov/current/title-21/section-700.27 |
| colors that are not listed | 21 U.S.C. 361(e) | https://www.govinfo.gov/link/uscode/21/361 |
| colors whose listing FDA ended | 21 CFR 81.10 | https://www.ecfr.gov/current/title-21/section-81.10 |
| listed colors | 21 CFR part 73 subpart C and part 74 subpart C | https://www.ecfr.gov/current/title-21/chapter-I/subchapter-A |

## Data and licence

The code is MIT. `src/inciflag/names.tsv.gz`, `examples/labels.json` and the two `.tsv` files in `study/` contain information from Open Beauty Facts, made available under the Open Database License (ODbL). See `DATA_LICENSES.md`.
