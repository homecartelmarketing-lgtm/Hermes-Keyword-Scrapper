"""Composition report for a keyword file. Usage: python compose.py <file.json> <enriched_items.jsonl>"""
import io
import json
import re
import sys
from collections import Counter

data = json.load(io.open(sys.argv[1], encoding="utf-8"))
items = data[0]["items"]
prov = {r["num_iid"]: r for r in (json.loads(l) for l in io.open(sys.argv[2], encoding="utf-8"))}
SORTNAME = {0: "default", 1: "credit-des", 2: "price-des", 3: "price-asc"}
pool = {}
if len(sys.argv) > 3:
    pool = {r["url"]: r for r in (json.loads(l) for l in io.open(sys.argv[3], encoding="utf-8"))}


def trace(it):
    """Provenance for a saved item: enriched record first, then the pool row by URL."""
    p = prov.get(it["num_iid"], {})
    q = pool.get(p.get("list_url"), {})
    return {"src_term": p.get("src_term") or q.get("src_term"),
            "sort": p.get("sort") or SORTNAME.get(q.get("sort_prio"), None)}

by_term = Counter(trace(it)["src_term"] or "?" for it in items)


def sort_name(r):
    if r.get("sort"):
        return r["sort"]
    sp = r.get("sort_prio")
    return SORTNAME.get(sp, "?") if sp is not None else "?"


by_sort = Counter(trace(it)["sort"] or "?" for it in items)
query = data[0]["query"]
VOCAB = ["吊灯", "吊线灯", "小吊灯", "中古", "复古", "侘寂", "单头", "法式", "美式", "胡桃",
         "玻璃", "金属", "全铜", "包豪斯", "设计师", "极简", "宋", "贝壳", "纸灯", "水晶",
         "丹麦", "北欧", "松果", "中古风"]
morphs = [m for m in VOCAB if m in query] or VOCAB[:4]
print(f"{query!r}  id={data[0]['id']}  items={len(items)}  translation={data[0].get('translation')!r}")
print("\nmorpheme coverage of the keyword in saved titles:")
for m in morphs:
    n = sum(1 for it in items if m in it["title"])
    print(f"   {m:<6} {n:>3}/{len(items)} ({n / len(items) * 100:.0f}%)")
print("\ncontribution by search term (each item counted at the term that first surfaced it):")
for k, v in by_term.most_common():
    print(f"   {k:<20} {v}")
print("by sort window:", dict(by_sort.most_common()))
pr = sorted(float(it["price"]) for it in items)
print(f"prices: min {pr[0]} | p25 {pr[len(pr)//4]} | median {pr[len(pr)//2]} | p75 {pr[len(pr)*3//4]} | max {pr[-1]}")
print(f"under Y50: {sum(1 for p in pr if p < 50)} | over Y3000: {sum(1 for p in pr if p > 3000)}")
print("\nmost expensive 5 (sanity check for anchor listings):")
for it in sorted(items, key=lambda x: -float(x["price"]))[:5]:
    print("   Y" + it["price"].rjust(8) + " " + it["title"][:52])
print("\ncheapest 5 (sanity check for parts/placeholders):")
for it in sorted(items, key=lambda x: float(x["price"]))[:5]:
    print("   Y" + it["price"].rjust(8) + " " + it["title"][:52])
