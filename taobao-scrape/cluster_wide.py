"""Wide same-product net over the whole hashed corpus.

Gate design: a global dHash threshold is useless here (white-background lamp shots collide, which is
how a hash-only <=6 pass once merged a ¥21,976 PH 3/3 with a ¥65 pendant). So similarity is scored
WITHIN a keyword family — the keyword already constrains the product type — and every hit keeps its
tier label so identical and merely-similar never blur together.

Tiers:  identical  md5 match or dHash 0
        near       dHash <=4
        same style dHash <=10
"""
import io
import json
import re
from collections import defaultdict

D = r"C:\Users\HC Development\taobao-scrape"
CTRL = re.compile(r"[\x00-\x1f\ufffe\ufffd]")
cache = json.load(io.open(D + r"\spikes\hash_cache.json", encoding="utf-8"))

items = {}
import glob
for f in glob.glob(D + r"\*_items.jsonl"):
    for l in io.open(f, encoding="utf-8"):
        r = json.loads(l)
        iid = str(r.get("num_iid") or "")
        if not iid or iid in items:
            continue
        h = cache.get(iid, {})
        if not h.get("dhash"):
            continue
        try:
            price = float(r.get("price") or 0)
        except (TypeError, ValueError):
            continue
        if price <= 0:
            continue
        items[iid] = {"num_iid": iid, "title": CTRL.sub("", r.get("title", "")), "price": price,
                      "pic_url": r.get("pic_url"), "detail_url": r.get("detail_url"),
                      "kw": r.get("keyword") or r.get("kw") or "", "dhash": h["dhash"],
                      "md5": h.get("md5"), "shop": r.get("shop_name")}
print(f"items with hash + price: {len(items)}")

by_kw = defaultdict(list)
for it in items.values():
    by_kw[it["kw"]].append(it)


def ham(a, b):
    x = int(a, 16) ^ int(b, 16)
    return bin(x).count("1")


def bigrams(s):
    return {s[i:i + 2] for i in range(len(s) - 1)} if len(s) > 1 else {s}


def sim(a, b):
    A, B = bigrams(a), bigrams(b)
    return len(A & B) / max(1, min(len(A), len(B)))


groups = []
for kw, pool in by_kw.items():
    if len(pool) < 3:
        continue
    for ref in pool:
        alts = []
        for o in pool:
            if o["num_iid"] == ref["num_iid"] or o["price"] >= ref["price"]:
                continue
            d = ham(ref["dhash"], o["dhash"])
            same_pic = (ref["md5"] and ref["md5"] == o["md5"]) or d == 0
            if same_pic:
                tier = "identical"
            elif d <= 4:
                tier = "near"
            elif d <= 10 and sim(ref["title"], o["title"]) >= 0.25:
                tier = "same style"
            else:
                continue
            alts.append({"num_iid": o["num_iid"], "title": o["title"], "price": o["price"],
                         "pic_url": o["pic_url"], "detail_url": o["detail_url"], "tier": tier,
                         "save_pct": round((1 - o["price"] / ref["price"]) * 100, 1),
                         "dist": d, "kw": kw})
        if len(alts) >= 2:
            alts.sort(key=lambda a: ({"identical": 0, "near": 1, "same style": 2}[a["tier"]], a["price"]))
            groups.append({"ref": ref, "alts": alts[:50], "n_alts": len(alts),
                           "n_identical": sum(1 for a in alts if a["tier"] == "identical"),
                           "kw": kw})

groups.sort(key=lambda g: (-g["n_identical"], -g["n_alts"]))
json.dump({"_meta": {"items": len(items), "keywords": len(by_kw), "products_with_2plus_alternatives": len(groups),
                     "tiers": {"identical": "same image bytes or dHash 0", "near": "dHash <=4",
                               "same style": "dHash <=10 + title overlap",
                               "note": "cheaper alternatives only, scored within the same keyword family"}},
          "groups": groups},
          io.open(D + r"\spikes\same_lamp_wide.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

print(f"products with >=5 cheaper alternatives: {len(groups)}")
dist = defaultdict(int)
for g in groups:
    b = min(5, g["n_alts"]) if g["n_alts"] < 10 else (10 if g["n_alts"] < 20 else (20 if g["n_alts"] < 50 else 50))
    dist[b] += 1
print("alternatives-per-product histogram:", dict(sorted(dist.items())))
print("total alternative rows:", sum(len(g["alts"]) for g in groups))
for g in groups[:5]:
    print(f"  {g['ref']['num_iid']} ¥{g['ref']['price']:,.0f} [{g['kw'][:12]}] alts={g['n_alts']} "
          f"identical={g['n_identical']} -> cheapest ¥{g['alts'][0]['price']:,.0f} ({g['alts'][0]['tier']})")
