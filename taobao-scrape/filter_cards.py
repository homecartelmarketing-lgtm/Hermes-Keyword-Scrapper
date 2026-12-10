"""Drop rows from a cards JSONL by title substring and/or exact price.

Usage: python filter_cards.py <in.jsonl> <out.jsonl> --drop-title=<sub> [...] --drop-price=<val> [...]
Prints what was dropped so the curation decision is auditable.
"""
import io
import json
import sys

src, dst = sys.argv[1], sys.argv[2]
drop_title = [a.split("=", 1)[1] for a in sys.argv[3:] if a.startswith("--drop-title=")]
drop_price = [a.split("=", 1)[1] for a in sys.argv[3:] if a.startswith("--drop-price=")]

rows = [json.loads(l) for l in io.open(src, encoding="utf-8")]
keep, dropped = [], []
for r in rows:
    t = r.get("title", "")
    p = str(r.get("price", ""))
    why = [f"title:{s}" for s in drop_title if s in t] + [f"price:{s}" for s in drop_price if p == s]
    if why:
        dropped.append((r, why))
    else:
        keep.append(r)

with io.open(dst, "w", encoding="utf-8") as f:
    for r in keep:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

print(f"rows {len(rows)} -> kept {len(keep)} | dropped {len(dropped)}")
for r, why in dropped:
    print(f'   DROP Y{r.get("price")} {",".join(why)} | {r.get("title","")[:44]}')
