"""Raw, unfiltered same-product pass over the ENTIRE corpus: every product, every tier, including
the misses — so the actual yield is visible instead of a curated highlight reel.

Writes:
  taobao-scrape/raw_all_products.json   all products + their cheaper alternatives
  spikes/raw_performance.html           dense render of all of them + hit-rate stats
"""
import glob
import io
import json
import re
from collections import defaultdict

D = r"C:\Users\HC Development\taobao-scrape"
CTRL = re.compile(r"[\x00-\x1f\ufffe\ufffd]")
cache = json.load(io.open(D + r"\spikes\hash_cache.json", encoding="utf-8"))

rows = {}
for f in glob.glob(D + r"\*_items.jsonl"):
    for l in io.open(f, encoding="utf-8"):
        r = json.loads(l)
        iid = str(r.get("num_iid") or "")
        if not iid or iid in rows:
            continue
        rows[iid] = r
print(f"unique products in corpus: {len(rows)}")

items, nohash, noprice = {}, [], []
for iid, r in rows.items():
    h = cache.get(iid, {})
    try:
        price = float(r.get("price") or 0)
    except (TypeError, ValueError):
        price = 0
    if not h.get("dhash"):
        nohash.append(iid)
        continue
    if price <= 0:
        noprice.append(iid)
        continue
    items[iid] = {"num_iid": iid, "title": CTRL.sub("", r.get("title", "")), "price": price,
                  "pic_url": r.get("pic_url"), "detail_url": r.get("detail_url"),
                  "kw": r.get("keyword") or r.get("kw") or "", "dhash": h["dhash"],
                  "md5": h.get("md5"), "shop": r.get("shop_name")}
print(f"scoreable: {len(items)} | skipped no-hash: {len(nohash)} | skipped no-price: {len(noprice)}")

by_kw = defaultdict(list)
for it in items.values():
    by_kw[it["kw"]].append(it)


def ham(a, b):
    return bin(int(a, 16) ^ int(b, 16)).count("1")


def bigrams(s):
    return {s[i:i + 2] for i in range(len(s) - 1)} if len(s) > 1 else {s}


def sim(a, b):
    A, B = bigrams(a), bigrams(b)
    return len(A & B) / max(1, min(len(A), len(B)))


out = []
tier_tot = defaultdict(int)
for kw, pool in sorted(by_kw.items()):
    for ref in pool:
        alts = []
        for o in pool:
            if o["num_iid"] == ref["num_iid"] or o["price"] >= ref["price"]:
                continue
            d = ham(ref["dhash"], o["dhash"])
            same = (ref["md5"] and ref["md5"] == o["md5"]) or d == 0
            if same:
                t = "identical"
            elif d <= 4:
                t = "near"
            elif d <= 10 and sim(ref["title"], o["title"]) >= 0.25:
                t = "same style"
            else:
                continue
            alts.append({"num_iid": o["num_iid"], "title": o["title"], "price": o["price"],
                         "pic_url": o["pic_url"], "detail_url": o["detail_url"], "tier": t, "dist": d,
                         "save_pct": round((1 - o["price"] / ref["price"]) * 100, 1),
                         "shop": o.get("shop")})
        rank = {"identical": 0, "near": 1, "same style": 2}
        alts.sort(key=lambda a: (rank[a["tier"]], a["price"]))
        n_id = sum(1 for a in alts if a["tier"] == "identical")
        for a in alts:
            tier_tot[a["tier"]] += 1
        out.append({**{k: ref[k] for k in ("num_iid", "title", "price", "pic_url", "detail_url", "kw", "shop")},
                    "n_alts": len(alts), "n_identical": n_id,
                    "n_near": sum(1 for a in alts if a["tier"] == "near"),
                    "n_style": sum(1 for a in alts if a["tier"] == "same style"),
                    "best_save_pct": alts[0]["save_pct"] if alts else None,
                    "cheapest_alt_price": alts[0]["price"] if alts else None,
                    "alternatives": alts})

out.sort(key=lambda p: (-p["n_identical"], -p["n_alts"], -p["price"]))
hist = defaultdict(int)
for p in out:
    b = "0" if p["n_alts"] == 0 else "1" if p["n_alts"] == 1 else "2-4" if p["n_alts"] < 5 else \
        "5-9" if p["n_alts"] < 10 else "10-24" if p["n_alts"] < 25 else "25+"
    hist[b] += 1
per_kw = {kw: {"products": len(pool),
               "with_ge1": sum(1 for p in out if p["kw"] == kw and p["n_alts"] >= 1),
               "with_identical": sum(1 for p in out if p["kw"] == kw and p["n_identical"] >= 1)}
          for kw, pool in by_kw.items()}

report = {"_meta": {
    "unique_products_in_corpus": len(rows), "scoreable": len(items),
    "skipped_no_image_hash": len(nohash), "skipped_no_price": len(noprice),
    "keywords": len(by_kw), "tier_definitions": {"identical": "same image bytes or dHash 0",
                                                 "near": "dHash <=4",
                                                 "same_style": "dHash <=10 + title bigram >=0.25"},
    "similarity_scored_within_keyword_family": True,
    "alternative_rows_total": sum(p["n_alts"] for p in out), "tiers": dict(tier_tot)},
    "distribution_of_alternatives_per_product": dict(sorted(hist.items())),
    "per_keyword": per_kw, "products": out}
json.dump(report, io.open(D + r"\raw_all_products.json", "w", encoding="utf-8"), ensure_ascii=False)
print("\n=== RAW PERFORMANCE ===")
print(f"products scored: {len(out)} | alternative rows: {report['_meta']['alternative_rows_total']}")
print("alternatives per product:", dict(sorted(hist.items())))
print("tiers:", dict(tier_tot))
print(f"products with >=1 cheaper alt: {sum(1 for p in out if p['n_alts'])} "
      f"({100*sum(1 for p in out if p['n_alts'])/len(out):.1f}%)")
print(f"products with >=1 PHOTO-IDENTICAL cheaper alt: {sum(1 for p in out if p['n_identical'])} "
      f"({100*sum(1 for p in out if p['n_identical'])/len(out):.1f}%)")
print("\nper keyword (products | with>=1 alt | with identical):")
for kw, v in sorted(per_kw.items(), key=lambda x: -x[1]["products"]):
    print(f"  {kw:<16} {v['products']:>4} | {v['with_ge1']:>4} ({100*v['with_ge1']/max(1,v['products']):>5.1f}%) "
          f"| {v['with_identical']:>4} ({100*v['with_identical']/max(1,v['products']):>5.1f}%)")
json.dump(report, io.open(D + r"\spikes\raw_stats.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
