"""One self-contained page: the label as printed, with the corrections written above it and the flagged names ringed."""
from html import escape

from . import rules

WORD = {"banned": "Not allowed", "unlisted": "Color not listed", "limited": "Limited use", "ask": "Ask the supplier",
        "unreadable": "Cannot be read"}

CSS = """
:root{--paper:#eef3f0;--tube:#fff;--ink:#14312b;--soft:#5b756e;--line:#c4d3cc;--pen:#c22f1d;--amber:#9a5b00;--sea:#0f7a66}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:17px/1.55 "Gill Sans","Gill Sans MT",Calibri,"Trebuchet MS",sans-serif}
main{max-width:1060px;margin:0 auto;padding:44px 22px 60px}
h1{font-size:clamp(32px,5.4vw,56px);line-height:1.04;letter-spacing:-.02em;margin:0 0 14px;max-width:17ch;font-weight:600}
h2{font-size:26px;line-height:1.2;margin:64px 0 10px;font-weight:600}
p{max-width:66ch;margin:0 0 12px}
.lead{font-size:19px;color:var(--soft)}
nav{display:flex;flex-wrap:wrap;gap:8px;margin:30px 0 16px}
nav button{font:inherit;font-size:15px;padding:8px 14px;border:1px solid var(--line);border-radius:4px;background:none;color:var(--ink);cursor:pointer}
nav button[aria-pressed=true]{background:var(--ink);border-color:var(--ink);color:#fff}
nav button:focus-visible{outline:3px solid var(--sea);outline-offset:2px}
.tube{background:var(--tube);border:1px solid var(--line);border-top:0;border-radius:0 0 26px 26px;padding:22px 26px 30px}
.crimp{height:20px;border:1px solid var(--line);background:repeating-linear-gradient(90deg,#fff 0 5px,#d9e4df 5px 7px)}
.src a{color:var(--sea)}td:not(:first-child){white-space:nowrap}
.src{font-size:14px;color:var(--soft);margin:0 0 10px;max-width:none}
.print{font:15px/1 "Arial Narrow","Helvetica Neue Condensed","Roboto Condensed",Arial,sans-serif;letter-spacing:.01em;text-transform:uppercase;
 display:flex;flex-wrap:wrap;column-gap:9px;row-gap:9px;align-items:flex-end}
.i{display:inline-flex;flex-direction:column;justify-content:flex-end;max-width:100%;overflow-wrap:anywhere}
.i b{font:italic 14px/1.1 "Segoe Print","Bradley Hand",Georgia,serif;color:var(--sea);text-transform:none;font-weight:400;padding-bottom:2px}
.i span{padding:4px 1px;line-height:1.15}
.fixed span{text-decoration:line-through;text-decoration-color:var(--sea);text-decoration-thickness:1px}
.lost span{border-bottom:2px dotted var(--soft)}
.hit span{border:2px solid var(--pen);border-radius:50px;padding:3px 11px;color:var(--pen);font-weight:700}
.hit.limited span,.hit.ask span,.hit.unreadable span{border-color:var(--amber);color:var(--amber)}
.notes{list-style:none;margin:26px 0 0;padding:0;border-top:1px solid var(--line)}
.notes li{display:grid;grid-template-columns:150px 1fr;gap:4px 20px;padding:14px 0;border-bottom:1px solid var(--line)}
.notes strong{color:var(--pen)}.notes .limited strong,.notes .ask strong,.notes .unreadable strong{color:var(--amber)}
.notes p{margin:2px 0 0}.notes a{color:var(--sea)}
.key{display:flex;flex-wrap:wrap;gap:8px 26px;font-size:14px;color:var(--soft);margin:14px 0 0;align-items:end}
.key .print{font-size:13px}
table{border-collapse:collapse;width:100%;margin:14px 0 8px;font-variant-numeric:tabular-nums}
th,td{text-align:left;padding:9px 12px 9px 0;border-bottom:1px solid var(--line);vertical-align:top}
th{font-weight:600;font-size:15px;color:var(--soft)}td:not(:first-child),th:not(:first-child){text-align:right}
.bar{display:block;height:7px;background:#d9e4df;margin-top:6px}.bar i{display:block;height:100%;background:var(--sea)}
footer{margin-top:56px;font-size:14px;color:var(--soft)}footer a{color:var(--sea)}
@media(max-width:620px){main{padding:28px 14px 40px}.tube{padding:16px 14px 22px}.notes li{grid-template-columns:1fr}th,td{padding-right:8px;font-size:15px}}
"""


def _items(report):
    out = []
    levels = {}
    for f in report.flags:
        levels.setdefault(f.raw.strip().upper(), f.level)
    last = None
    for piece, name in report.items:
        printed = name.raw if name.how == "split" else piece.raw.strip()
        if (id(piece), printed) == last:
            continue
        last = (id(piece), printed)
        level = levels.get(printed.upper()) or levels.get(name.raw.upper())
        listed = name.name or ("CI " + name.ci if name.ci else "")
        changed = name.how in ("repaired", "split") or (listed and listed != " ".join(printed.upper().split()).strip(" .*"))
        kind = ["i"]
        kind += ["hit", level] if level else []
        kind += ["fixed"] if name.how == "repaired" and not level else []
        kind += ["lost"] if name.how in ("unknown", "unclear") else []
        note = f"<b>{escape(listed.lower() if not listed.startswith(('CI ', 'FD', 'D&')) else listed)}</b>" if changed and listed else ""
        out.append(f'<span class="{" ".join(kind)}">{note}<span>{escape(printed)}</span></span>')
    return "".join(out)


def _notes(report):
    out = []
    for f in report.flags:
        more = "" if f.sure else " The name was misspelled, so check the pack first."
        out.append(f'<li class="{f.level}"><strong>{WORD[f.level]}</strong><div><b>{escape(f.what)}</b><p>{escape(f.why)}{more}<br>'
                   f'<a href="{f.url}">{escape(rules.cite(f.section))}</a></p></div></li>')
    return f'<ul class="notes">{"".join(out)}</ul>' if out else ""


def _share(part, whole):
    return f"{100 * part / whole:.1f}%"


def _row(name, good, whole, last):
    return (f'<tr><td>{name}<span class="bar"><i style="width:{100 * good / whole:.1f}%"></i></span></td>'
            f"<td>{good} of {whole}</td><td>{last}</td></tr>")


def page(done, results, seeded):
    tabs, panels = [], []
    for i, (label, report) in enumerate(done):
        tabs.append(f'<button aria-pressed="{str(i == 0).lower()}" data-i="{i}">{escape(label["title"])}</button>')
        source = (f'Real label from Open Beauty Facts, <a href="{label["source"]}">barcode {label["barcode"]}</a>'
                  if label["source"] else "Invented label. It shows the substance rules, which almost never come up on real labels.")
        panels.append(f'<section data-p="{i}"{"" if i == 0 else " hidden"}><div class="crimp"></div><div class="tube">'
                      f'<p class="src">{source}</p><div class="print">{_items(report)}</div>{_notes(report)}</div></section>')
    r, us = results["restricted items"], results["labels with a flag"]["US"]
    real = r["really on the label"]
    names = results["hard names"]
    count = sum(names["tool"].values())
    named = results["hard pieces that name an ingredient"]
    s = seeded["banned or limited substances"]["all"]
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>inciflag: ingredient lists against US cosmetic rules</title><style>{CSS}</style></head><body><main>
<h1>What does this label really say, and does a US rule object?</h1>
<p class="lead">inciflag reads a messy cosmetic ingredient list, writes the standard name above each misprint, and rings what US rules
prohibit or restrict. Every ring comes with the rule.</p>
<nav aria-label="Example labels">{"".join(tabs)}</nav>
{"".join(panels)}
<div class="key"><span class="print"><span class="i fixed"><b>linalool</b><span>lanalool</span></span></span><span>standard name written above</span>
<span class="print"><span class="i hit banned"><span>CI 16255</span></span></span><span>a rule objects</span>
<span class="print"><span class="i lost"><span>pmv/ma</span></span></span><span>not recognised, read it yourself</span></div>
<p style="margin-top:18px">The real products here may be sold only outside the US, where these colors can be allowed. A ring is a question about the US
market. It does not say a product breaks the law.</p>

<h2>A plain number search finds the colors just as well</h2>
<p>We ran {results["labels"]:,} labels that were kept aside while the tool was built. {real} times, a label printed an ingredient that US rules
do not allow or limit. Almost all were color numbers, and a search for those bare numbers found slightly more of them than the tool did.</p>
<table><tr><th>Method</th><th>Found</th><th>Flags that were right</th></tr>
{_row("inciflag", r["tool"]["correct"], real, _share(r["tool"]["correct"], r["tool"]["flagged"]))}
{_row("Search for the bare five-digit number", r["bare"]["correct"], real, _share(r["bare"]["correct"], r["bare"]["flagged"]))}
{_row("Search for the exact text, such as CI 16255", r["plain"]["correct"], real, _share(r["plain"]["correct"], r["plain"]["flagged"]))}
</table>

<h2>The gain is in misspelled names</h2>
<p>From the same labels we drew {count} pieces that an exact lookup did not know. {named} of them named an ingredient. The second test is synthetic:
we put a restricted substance into a real label and damaged its name the way a scan or a typist does.</p>
<table><tr><th>Test</th><th>inciflag</th><th>Simple method</th></tr>
<tr><td>Hard names read fully right, against the closest spelling</td><td>{names["tool"]["right"]} of {named}</td><td>{names["closest spelling"]["right"]} of {named}</td></tr>
<tr><td>Damaged restricted names caught, against an exact text search</td><td>{s["tool"]} of {s["tried"]}</td><td>{s["plain search"]} of {s["tried"]}</td></tr>
</table>
<p>Only {us["any flag"]} of the {results["labels sold in the US"]:,} labels marked as sold in the US got any flag. No label in either half named chloroform,
bithionol, methylene chloride, vinyl chloride or hexachlorophene.</p>

<footer><p>Rules from the eCFR text of {rules.READ_ON} and the US Code. Not legal, tax or medical advice. No flag is not a clearance: inciflag knows
ten substance rules and the color listings, nothing else.</p>
<p>Contains information from <a href="https://world.openbeautyfacts.org">Open Beauty Facts</a>, made available under the
<a href="https://opendatacommons.org/licenses/odbl/1-0/">Open Database License (ODbL)</a>.</p></footer>
</main><script>
document.querySelectorAll('nav button').forEach(function(b){{b.onclick=function(){{
document.querySelectorAll('nav button').forEach(function(o){{o.setAttribute('aria-pressed',o===b)}});
document.querySelectorAll('[data-p]').forEach(function(p){{p.hidden=p.dataset.p!==b.dataset.i}})}}}});
</script></body></html>
"""
