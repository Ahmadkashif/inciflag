"""Deal the labels into two halves. Labels with the same text always land in the same half, and count once."""
import gzip
import hashlib
import json
import re
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"


def load(half=None):
    seen, out = set(), []
    with gzip.open(DATA / "slim.jsonl.gz", "rt") as rows:
        for line in rows:
            row = json.loads(line)
            text = row["t"].get("en") or row["t"].get("main") or max(row["t"].values(), key=len)
            key = hashlib.sha256(re.sub(r"[^a-z0-9]", "", text.lower()).encode()).hexdigest()
            if len(text) < 15 or key in seen:
                continue
            seen.add(key)
            side = "dev" if int(key[:8], 16) % 2 else "test"
            if half in (None, side):
                out.append({"code": row["code"], "us": row["us"], "cat": row["cat"] or [], "name": row["name"] or "",
                            "brand": row["brand"] or "", "text": text, "half": side})
    return out


if __name__ == "__main__":
    for half in ("dev", "test"):
        rows = load(half)
        print(half, len(rows), "labels,", sum(r["us"] for r in rows), "marked as sold in the US")
