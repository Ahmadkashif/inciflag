"""inciflag check, inciflag names, inciflag demo."""
import argparse
import json
import sys
from pathlib import Path

from . import rules
from .check import check
from .names import Names

ROOT = Path(__file__).resolve().parents[2]
AREAS = ["eye", "lip", "mouth", "nail", "hair", "hairdye", "skin"]


def _text(args):
    if args.text:
        return args.text
    if args.file in (None, "-"):
        return sys.stdin.read()
    return Path(args.file).read_text(encoding="utf-8")


def show(report):
    out = []
    for f in report.flags:
        out.append(f"{f.level.upper():<11}{f.what}   (printed: {f.raw[:60].strip()})")
        out.append(f"{'':<11}{rules.cite(f.section)}: {f.why}")
        extra = [] if f.sure else ["The name was misspelled, so check the pack first."]
        extra += ["Listed under 'may contain'."] if f.optional else []
        out += [f"{'':<11}{' '.join(extra)}"] if extra else []
    unread = [p.raw.strip()[:50] for p, n in report.items if n.how in ("unknown", "unclear")]
    if not report.flags:
        out.append("No rule in the table was hit. That is not a clearance.")
    if unread:
        out.append(f"\nNot recognised, read these yourself: {'; '.join(unread)}")
    if report.area is None:
        out.append("\nProduct type unknown, so limits by body area were not all checked. Add --area.")
    return "\n".join(out)


def table(report):
    rows = [("PRINTED", "STANDARD NAME", "HOW")]
    for p, n in report.items:
        name = n.name or (f"CI {n.ci}" if n.ci else "") or " or ".join(n.options) or "?"
        rows.append((n.raw[:44] if n.how == "split" else p.raw.strip()[:44].replace("\n", " "), name[:52], n.how))
    return "\n".join(f"{a:<46}{b:<54}{c}".rstrip() for a, b, c in rows)


def demo():
    from .page import page
    labels = json.loads((ROOT / "examples" / "labels.json").read_text(encoding="utf-8"))["labels"]
    results = json.loads((ROOT / "study" / "results.json").read_text())
    seeded = json.loads((ROOT / "study" / "seeded.json").read_text())
    names = Names()
    done = [(label, check(label["text"], names, label["about"])) for label in labels]
    for label, report in done:
        print(f"== {label['title']} ({label['barcode'] or 'invented for the demo'})")
        print(show(report), "\n")
    out = ROOT / "demo" / "index.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(page(done, results, seeded), encoding="utf-8")
    print("wrote demo/index.html")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="inciflag", description="Standard names and US cosmetic rules for an ingredient list.")
    sub = parser.add_subparsers(dest="command", required=True)
    for name, text in (("check", "flag ingredients that US rules prohibit or restrict"), ("names", "print the standard name of every ingredient")):
        one = sub.add_parser(name, help=text)
        one.add_argument("file", nargs="?", help="text file with the ingredient list, or - for standard input")
        one.add_argument("--text", help="the ingredient list itself")
        one.add_argument("--about", default="", help='product name or type, such as "eye cream"')
        one.add_argument("--area", choices=AREAS, help="where it is used, if the name does not say")
        one.add_argument("--json", action="store_true")
    sub.add_parser("demo", help="run the example labels and write demo/index.html")
    args = parser.parse_args(argv)
    if args.command == "demo":
        demo()
        return 0
    try:
        text = _text(args)
    except (OSError, UnicodeDecodeError) as error:
        print(f"inciflag: cannot read {args.file}: {error}", file=sys.stderr)
        return 2
    if not text.strip():
        print("inciflag: the ingredient list is empty", file=sys.stderr)
        return 2
    report = check(text, Names(), args.about, args.area)
    if args.json:
        print(json.dumps(report.as_dict(), indent=1, ensure_ascii=False))
    else:
        print(table(report) if args.command == "names" else show(report))
    return int(args.command == "check" and bool(report.flags))


if __name__ == "__main__":
    sys.exit(main())
