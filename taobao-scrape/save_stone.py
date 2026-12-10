"""Corroborated visual dedupe + save for 石材单头吊灯.

Merge gate (learned from the over-deletion incident where a ¥9,999 and a ¥1,018 lamp sat at dHash 4):
  drop  : identical image bytes, or dHash <=4 WITH price within 20% or title bigram >= 0.35
  keep  : dHash <=10 without corroboration -> stays in the file, written to *_visual_review.jsonl
Nothing disappears without a reason recorded in a sidecar.
"""
import io
import json
import re
import time
import uuid

D = r"C:\Users\HC Development\taobao-scrape"
KW = "石材单头吊灯"
TRANSLATION = "Stone single-head pendant light"
STRONG, REVIEW, PRICE_TOL, TITLE_SIM = 4, 10, 0.20, 0.35

items = json.load(io.open(D + r"\stone_items.jsonl", encoding="utf-8"))
items.sort(key=lambda r: (-float(r["price_num"]), r["num_iid"]))
print(f"input: {len(items)}")


def ham(a, b):
    return bin(int(a, 16) ^ int(b, 16)).count("1")


def big(s):
    return {s[i:i + 2] for i in range(len(s) - 1)} if len(s) > 1 else {s}


def sim(a, b):
    A, B = big(a), big(b)
    return len(A & B) / max(1, min(len(A), len(B)))


parent = list(range(len(items)))


def find(i):
    while parent[i] != i:
        parent[i] = parent[parent[i]]
        i = parent[i]
    return i


def union(i, j):
    ri, rj = find(i), find(j)
    if ri != rj:
        parent[rj] = ri


by_md5 = {}
for i, it in enumerate(items):
    by_md5.setdefault(it["pic_md5"], []).append(i)
for grp in by_md5.values():
    for j in grp[1:]:
        union(grp[0], j)

review = []
for i in range(len(items)):
    a = items[i]
    for j in range(i + 1, len(items)):
        b = items[j]
        d = ham(a["pic_dhash"], b["pic_dhash"])
        if d > REVIEW:
            continue
        pa, pb = float(a["price_num"]), float(b["price_num"])
        close_price = abs(pa - pb) / max(pa, pb, 1) <= PRICE_TOL
        ts = sim(a["title"], b["title"])
        if d <= STRONG and (close_price or ts >= TITLE_SIM):
            union(i, j)
        elif d <= REVIEW:
            review.append({"a": a["num_iid"], "b": b["num_iid"], "dist": d,
                           "title_sim": round(ts, 2), "prices": [pa, pb],
                           "note": "kept both — no corroboration"})

groups = {}
for i in range(len(items)):
    groups.setdefault(find(i), []).append(i)

kept, removed = [], []
for root, idxs in groups.items():
    idxs.sort(key=lambda i: -float(items[i]["price_num"]))
    keep_i = idxs[0]
    kept.append(items[keep_i])
    for o in idxs[1:]:
        removed.append({"num_iid": items[o]["num_iid"], "merged_into": items[keep_i]["num_iid"],
                        "title": items[o]["title"][:50], "price": items[o]["price_num"],
                        "reason": "photo-identical or corroborated visual duplicate"})

kept.sort(key=lambda r: -float(r["price_num"]))
print(f"kept {len(kept)} | merged away {len(removed)} | uncorroborated near-pairs kept: {len(review)}")

out_items = []
for r in kept:
    out_items.append({
        "num_iid": str(r["num_iid"]),
        "title": r["title"],
        "pic_url": r["pic_url"],
        "price": f"{float(r['price_num']):g}" if float(r["price_num"]) == int(float(r["price_num"])) else str(r["price_num"]),
        "detail_url": f"https://item.taobao.com/item.htm?id={r['num_iid']}",
        "shop_name": r.get("shop_name"),
        "shop_id": str(r.get("shop_id")) if r.get("shop_id") else None,
        "shop_url": f"https://www.taobao.com/list/dianpu/{r['shop_id']}.htm" if r.get("shop_id") else None,
        "src_term": r.get("kw"),
    })

entry = {"id": uuid.uuid4().hex[:12], "query": KW, "items": out_items,
         "timestamp": time.time(), "translation": TRANSLATION}
path = D + "\\" + KW + ".json"
json.dump([entry], io.open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
json.dump(removed, io.open(D + f"\\{KW}_removed.jsonl", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
json.dump(review, io.open(D + f"\\{KW}_visual_review.jsonl", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

shops = {i["shop_name"] for i in out_items if i["shop_name"]}
terms = {}
for i in out_items:
    terms[i["src_term"]] = terms.get(i["src_term"], 0) + 1
ps = sorted(float(i["price"]) for i in out_items)
print(f"\nwrote {path}: {len(out_items)} items | {len(shops)} distinct shops | by term {terms}")
print(f"prices ¥{ps[0]:,.0f}-{ps[-1]:,.0f} p25 ¥{ps[len(ps)//4]:,.0f} median ¥{ps[len(ps)//2]:,.0f} "
      f"p75 ¥{ps[len(ps)*3//4]:,.0f}")
print(f"missing shop_name: {sum(1 for i in out_items if not i['shop_name'])} | missing shop_url: "
      f"{sum(1 for i in out_items if not i['shop_url'])}")
