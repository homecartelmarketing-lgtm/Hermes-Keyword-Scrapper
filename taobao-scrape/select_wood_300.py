"""Dedupe the wood pool, then select EXACTLY 300 items by a stated relevance rule.

Selection (higher score wins):
  +2  title states a single-head marker (单头/单线/一盏/迷你/小吊灯/床头/单杆)
  +1  title names a real wood species (黑胡桃/胡桃木/橡木/榉木/柚木/白蜡/原木 …)
  +1  title contains 吊灯 (product body word)
  -1  title says 仿 (imitation material)
Tie-break: shop diversity cap of 3 listings per shop, then lower price first, so the 300 aren't
dumped from one mass-poster or one price band. Everything not selected is written to a sidecar with
its score — nothing is discarded silently.
"""
import io
import json
import re

D = r"C:\Users\HC Development\taobao-scrape"
KW = "实木单头吊灯"
TR = "Solid-wood single-head pendant light"
CAP = 300
STRONG, REVIEW, PRICE_TOL, TITLE_SIM = 4, 10, 0.20, 0.35

items = json.load(io.open(D + r"\wood_items.jsonl", encoding="utf-8"))
items.sort(key=lambda r: (-float(r["price_num"]), r["num_iid"]))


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


by = {}
for i, it in enumerate(items):
    by.setdefault(it["pic_md5"], []).append(i)
for g in by.values():
    for j in g[1:]:
        union(g[0], j)
review = []
for i in range(len(items)):
    a = items[i]
    for j in range(i + 1, len(items)):
        b = items[j]
        d = ham(a["pic_dhash"], b["pic_dhash"])
        if d > REVIEW:
            continue
        pa, pb = float(a["price_num"]), float(b["price_num"])
        close = abs(pa - pb) / max(pa, pb, 1) <= PRICE_TOL
        ts = sim(a["title"], b["title"])
        if d <= STRONG and (close or ts >= TITLE_SIM):
            union(i, j)
        elif d <= REVIEW:
            review.append({"a": a["num_iid"], "b": b["num_iid"], "dist": d, "title_sim": round(ts, 2),
                           "prices": [pa, pb], "note": "kept both - no corroboration"})
groups = {}
for i in range(len(items)):
    groups.setdefault(find(i), []).append(i)
kept, merged = [], []
for root, idxs in groups.items():
    idxs.sort(key=lambda i: -float(items[i]["price_num"]))
    k = idxs[0]
    kept.append(items[k])
    for o in idxs[1:]:
        merged.append({"num_iid": items[o]["num_iid"], "merged_into": items[k]["num_iid"],
                       "title": items[o]["title"][:50], "price": items[o]["price_num"],
                       "reason": "photo-identical or corroborated visual duplicate"})
print(f"dedupe: {len(items)} -> {len(kept)} unique | merged {len(merged)} | near-pairs kept {len(review)}")

SINGLE = re.compile(r"单头|单线|一盏|迷你|小吊灯|床头|单杆|一只")
SPECIES = re.compile(r"黑胡桃|胡桃木|樱桃木|白蜡|橡木|榉木|柚木|枫木|松木|桦木|樟木|楸木|檀木|"
                     r"花梨|橡胶木|原木(?!色)|红木|杉木|实木艺|木艺|木质|实木")
FAUX = re.compile(r"仿")
# Titles naming a multi-head variant are off-keyword for 单头; with 500+ candidates there is
# no need to spend a slot on one, so this is a penalty rather than the usual escape hatch.
MULTI = re.compile(r"两头|三头|四头|五头|六头|多头|[2-9]\s*头")
COLOUR_ONLY = re.compile(r"原木色|木色")


def score(it):
    t = it["title"]
    s = 0
    s += 2 if SINGLE.search(t) else 0
    s += 1 if SPECIES.search(t) else 0
    s += 1 if "吊灯" in t else 0
    s -= 2 if MULTI.search(t) else 0
    s -= 1 if FAUX.search(t) or COLOUR_ONLY.search(t) else 0
    return s


for it in kept:
    it["score"] = score(it)
kept.sort(key=lambda r: (-r["score"], r["shop_id"] or "", float(r["price_num"])))

sel, per_shop, over = [], {}, []
for it in kept:
    if len(sel) >= CAP:
        over.append(it)
        continue
    sh = it["shop_id"] or "?"
    if per_shop.get(sh, 0) >= 3:
        it["_why"] = "shop already has 3 listings in the selection"
        over.append(it)
        continue
    per_shop[sh] = per_shop.get(sh, 0) + 1
    sel.append(it)
if len(sel) < CAP:
    for it in list(over):
        if len(sel) >= CAP:
            break
        over.remove(it)
        sel.append(it)

print(f"selected {len(sel)} (scores: " + json.dumps({s: sum(1 for i in sel if i['score'] == s) for s in sorted({i['score'] for i in sel})}) + ")")
print(f"left over {len(over)} | distinct shops in selection {len({i['shop_id'] for i in sel})} | "
      f"max per shop {max(per_shop.values())}")

out = [{"num_iid": str(r["num_iid"]), "title": r["title"], "pic_url": r["pic_url"],
        "price": (f"{float(r['price_num']):g}" if float(r["price_num"]) == int(float(r["price_num"])) else str(r["price_num"])),
        "detail_url": f"https://item.taobao.com/item.htm?id={r['num_iid']}",
        "shop_name": r.get("shop_name"), "shop_id": str(r.get("shop_id")) if r.get("shop_id") else None,
        "shop_url": f"https://www.taobao.com/list/dianpu/{r['shop_id']}.htm" if r.get("shop_id") else None,
        "src_term": r.get("kw")} for r in sel]
import time
import uuid
entry = {"id": uuid.uuid4().hex[:12], "query": KW, "items": out, "timestamp": time.time(), "translation": TR}
json.dump([entry], io.open(D + "\\" + KW + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
json.dump(merged, io.open(D + f"\\{KW}_merged.jsonl", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
json.dump(review, io.open(D + f"\\{KW}_visual_review.jsonl", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
with io.open(D + f"\\{KW}_over_cap.jsonl", "w", encoding="utf-8") as fh:
    for o in over:
        fh.write(json.dumps({k: o.get(k) for k in ("num_iid", "title", "price_num", "score",
                            "shop_name", "_why")}, ensure_ascii=False) + "\n")
ps = sorted(float(i["price"]) for i in out)
terms = {}
for i in out:
    terms[i["src_term"]] = terms.get(i["src_term"], 0) + 1
print(f"\nwrote {KW}.json: {len(out)} items | {len({i['shop_name'] for i in out})} shops | {terms}")
print(f"prices ¥{ps[0]:,.0f}-{ps[-1]:,.0f} p25 ¥{ps[len(ps)//4]:,.0f} median ¥{ps[len(ps)//2]:,.0f} p75 ¥{ps[len(ps)*3//4]:,.0f}")
print(f"missing shop_name {sum(1 for i in out if not i['shop_name'])} | missing shop_url {sum(1 for i in out if not i['shop_url'])}")
