"""Final report for the 包豪斯落地灯 build: composition, provenance by search term, integrity."""
import io
import json
import re

D = r"C:\Users\HC Development\taobao-scrape"
pool = {r["url"]: r for r in (json.loads(l) for l in io.open(D + r"\pool_final.jsonl", encoding="utf-8"))}
items = [json.loads(l) for l in io.open(D + r"\bauhaus_floor_200_items.jsonl", encoding="utf-8")]
hist = json.load(io.open(D + r"\包豪斯落地灯.json", encoding="utf-8"))

print(f"enriched items: {len(items)}")
by_term, by_sort = {}, {}
for it in items:
    p = pool.get(it["list_url"], {})
    by_term[p.get("src_term", "?")] = by_term.get(p.get("src_term", "?"), 0) + 1
    by_sort[p.get("sort", "?")] = by_sort.get(p.get("sort", "?"), 0) + 1
print("\nitems reachable per search term (deduped, so each counts once at its first term):")
for k, v in sorted(by_term.items(), key=lambda x: -x[1]):
    print(f"   {k:<20} {v}")
print("by sort window:", dict(sorted(by_sort.items())))

saved = hist[0]["items"]
ids = [it["num_iid"] for it in saved]
print(f"\nsaved file entries: {len(hist)} | id {hist[0]['id']} | query {hist[0]['query']!r} "
      f"| translation {hist[0].get('translation')!r}")
print(f"saved items: {len(saved)} | unique ids: {len(set(ids))} | ts {round(hist[0]['timestamp'])}")
need = ("num_iid", "title", "pic_url", "price", "detail_url")
bad = [(it.get("num_iid"), k) for it in saved for k in need if not isinstance(it.get(k), str) or not it[k].strip()]
print("field errors:", bad[:3] or "NONE")
print("all ids numeric:", all(re.fullmatch(r"\d{6,}", i) for i in ids),
      "| titles with 包豪斯:", sum(1 for it in saved if "包豪斯" in it["title"]), "/", len(saved))
pr = sorted(float(x["price"]) for x in saved)
print(f"prices: min {pr[0]} | median {pr[len(pr)//2]} | p90 {pr[int(len(pr)*0.9)]} | max {pr[-1]}")
print(f"over 3000 (import-designer tier): {sum(1 for p in pr if p > 3000)}")
raw = io.open(D + r"\包豪斯落地灯.json", encoding="utf-8").read()
print("uXXXX escapes:", len(re.findall(r"\\u[0-9a-fA-F]{4}", raw)), "| bytes:", len(raw.encode()))
imgs = [it["pic_url"] for it in saved]
print("unique image URLs:", len(set(imgs)), "| alicdn:", sum(1 for u in imgs if "alicdn.com" in u))
