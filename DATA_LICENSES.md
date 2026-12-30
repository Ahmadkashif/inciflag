# Data and licences

All pages were read, and all files fetched, on 2026-12-31 with the client name `inciflag/0.1`. `scripts/fetch.py` repeats the downloads into `data/`, which git ignores.

## In this repo

**Open Beauty Facts.** Full export, fetched 2026-12-31 from the link on https://world.openbeautyfacts.org/data.

> The Open Beauty Facts database is available under the Open Database License (ODbL). The individual contents of the database are available under the Database Contents License (DbCL).

The export is not in the repo. These files come from it and are offered under the ODbL 1.0 (https://opendatacommons.org/licenses/odbl/1-0/), not MIT:

- `src/inciflag/names.tsv.gz`: names and how often they occur, from one half of the labels
- `examples/labels.json`: five labels with barcodes. The sixth is invented.
- `study/name_answers.tsv` and `study/flag_verdicts.tsv`: 160 printed pieces, and barcodes with the items judged
- `demo/index.html` and `demo/screenshot.png`: the label text shown there, from `examples/labels.json`

Contains information from Open Beauty Facts, made available under the Open Database License (ODbL). No pictures and no contributor names are used.

## Read, not in the repo

**Electronic Code of Federal Regulations, title 21**, version of 2026-12-28, from the official API https://www.ecfr.gov/api/versioner/v1/. The rule table is our own short summary with section numbers. We did not find a licence statement: the eCFR help page sent our client to an access request page, and we stopped there.

**21 U.S.C. 361**, 2024 edition, from https://www.govinfo.gov/link/uscode/21/361. Same use.

**FDA pages** on prohibited ingredients and color additives, https://www.fda.gov/cosmetics. From https://www.fda.gov/about-fda/about-website/website-policies:

> Unless otherwise noted, the contents of the FDA website (www.fda.gov) - both text and graphics - are not copyrighted. They are in the public domain and may be republished, reprinted and otherwise used freely by anyone without the need to obtain permission from FDA.

**FDA substance registry (UNII list and GSRS).** The list is offered for download at https://precision.fda.gov/uniisearch, and that page states no licence. We used it to tell real names from misprints, and for the names of some colorants. The files are not in the repo.

**Regulation (EC) No 1223/2009, Annex IV**, original 2009 text, from https://eur-lex.europa.eu. We used it for the list of colorant numbers that exist. From the EUR-Lex legal notice:

> The Commission's document reuse policy is based on Decision 2011/833/EU.

The same notice puts the editorial content, summaries and consolidated texts under CC BY 4.0. The text is not in the repo, only the numbers.
