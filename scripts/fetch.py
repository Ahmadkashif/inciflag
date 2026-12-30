"""Download the public inputs once into data/ (git-ignored). Each file is skipped if it is already there.

    python scripts/fetch.py labels      Open Beauty Facts export, 114 MB
    python scripts/fetch.py rules       the FDA rules, from the eCFR
    python scripts/fetch.py colorants   EU colorant annex, then FDA's substance registry, one query a second
    python scripts/fetch.py registry    FDA's list of substance names, 20 MB
"""
import gzip
import html
import io
import json
import re
import sys
import time
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
AGENT = "inciflag/0.1"
RULE_DATE = "2026-12-28"
LABELS = "https://static.openbeautyfacts.org/data/openbeautyfacts-products.jsonl.gz"
ECFR = "https://www.ecfr.gov/api/versioner/v1/full/{}/title-21.xml?part={}"
EU = "https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32009R1223"
UNII = "https://precision.fda.gov/uniisearch/archive/latest/UNIIs.zip"
GSRS = "https://gsrs.ncats.nih.gov/api/v1/substances/search?"


def get(url):
    request = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(request, timeout=90) as reply:
        body = reply.read()
        return gzip.decompress(body) if reply.headers.get("Content-Encoding") == "gzip" else body


def labels():
    raw, slim = DATA / "obf.jsonl.gz", DATA / "slim.jsonl.gz"
    if not raw.exists():
        request = urllib.request.Request(LABELS, headers={"User-Agent": AGENT})
        with urllib.request.urlopen(request, timeout=90) as reply, open(raw, "wb") as out:
            while chunk := reply.read(1 << 20):
                out.write(chunk)
    if slim.exists():
        return
    # Only product fields are kept. The export also names the people who edited each entry.
    with gzip.open(raw, "rt") as rows, gzip.open(slim, "wt", compresslevel=3) as out:
        for line in rows:
            row = json.loads(line)
            text = {k[17:] or "main": v for k, v in row.items()
                    if re.fullmatch(r"ingredients_text(_[a-z]{2})?", k) and isinstance(v, str) and v.strip()}
            if text:
                out.write(json.dumps({
                    "code": row.get("code"), "lang": row.get("lang"), "t": text,
                    "us": "en:united-states" in (row.get("countries_tags") or []),
                    "cat": row.get("categories_tags"), "name": row.get("product_name"),
                    "brand": row.get("brands")}) + "\n")


def rules():
    (DATA / "ecfr").mkdir(parents=True, exist_ok=True)
    for part in (2, 70, 73, 74, 81, 82, 250, 700):
        path = DATA / "ecfr" / f"part-{part}.xml"
        if not path.exists():
            path.write_bytes(get(ECFR.format(RULE_DATE, part)))
            time.sleep(1)


def colorants():
    page = DATA / "eu-1223-2009.html"
    if not page.exists():
        page.write_bytes(get(EU))
    text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", page.read_text())))
    text = text[text.index("LIST OF COLORANTS ALLOWED"):]
    text = text[:text.index("LIST OF PRESERVATIVES ALLOWED")]
    numbers = set(re.findall(r"(?<![\d-])([1-7]\d{4})(?![\d-])", text))
    out = DATA / "registry.json"
    found = json.loads(out.read_text()) if out.exists() else {}
    # Two US colors that the EU annex does not list by number are added by hand.
    for number in sorted(numbers | {"77820", "15800", "26100", "77019", "61520", "60730", "20170", "59040", "77400"}):
        if number in found:
            continue
        query = urllib.parse.urlencode({"q": f'root_names_name:"CI {number}"', "top": 10, "view": "full"})
        reply = json.loads(get(GSRS + query))
        found[number] = [{
            "unii": s.get("approvalID"), "name": s.get("_name"),
            "names": [n["name"] for n in s.get("names", []) if isinstance(n, dict)],
            "cfr": [c["code"] for c in s.get("codes", []) if c.get("codeSystem") == "CFR"],
        } for s in reply.get("content", [])]
        out.write_text(json.dumps(found, indent=1))
        time.sleep(1)
    print(len(numbers), "numbers in the EU annex,", len(found), "looked up")


def registry():
    if not (DATA / "unii").exists():
        with zipfile.ZipFile(io.BytesIO(get(UNII))) as archive:
            for name in archive.namelist():
                if re.fullmatch(r"UNII_Names_\w+\.txt", name):
                    archive.extract(name, DATA / "unii")


if __name__ == "__main__":
    DATA.mkdir(exist_ok=True)
    for step in sys.argv[1:] or ["labels", "rules", "colorants", "registry"]:
        {"labels": labels, "rules": rules, "colorants": colorants, "registry": registry}[step]()
