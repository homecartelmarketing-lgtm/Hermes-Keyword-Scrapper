"""Corroborated visual dedupe + save. argv: <itemsfile> <keyword> <translation>"""
import io, json, re, sys, time, uuid
D = r"C:\Users\HC Development\taobao-scrape"
items_f, KW, TR = sys.argv[1], sys.argv[2], sys.argv[3]
STRONG, REVIEW, PRICE_TOL, TITLE_SIM = 4, 10, 0.20, 0.35
items = json.load(io.open(D + "\\" + items_f, encoding="utf-8"))
items.sort(key=lambda r: (-float(r["price_num"]), r["num_iid"]))
def ham(a,b): return bin(int(a,16) ^ int(b,16)).count("1")
def big(s): return {s[i:i+2] for i in range(len(s)-1)} if len(s)>1 else {s}
def sim(a,b):
    A,B = big(a), big(b); return len(A & B)/max(1, min(len(A), len(B)))
parent = list(range(len(items)))
def find(i):
    while parent[i] != i: parent[i] = parent[parent[i]]; i = parent[i]
    return i
def union(i,j):
    ri,rj = find(i), find(j)
    if ri != rj: parent[rj] = ri
by = {}
for i,it in enumerate(items): by.setdefault(it["pic_md5"], []).append(i)
for g in by.values():
    for j in g[1:]: union(g[0], j)
review = []
for i in range(len(items)):
    a = items[i]
    for j in range(i+1, len(items)):
        b = items[j]
        d = ham(a["pic_dhash"], b["pic_dhash"])
        if d > REVIEW: continue
        pa, pb = float(a["price_num"]), float(b["price_num"])
        close = abs(pa-pb)/max(pa,pb,1) <= PRICE_TOL
        ts = sim(a["title"], b["title"])
        if d <= STRONG and (close or ts >= TITLE_SIM): union(i,j)
        elif d <= REVIEW:
            review.append({"a": a["num_iid"], "b": b["num_iid"], "dist": d, "title_sim": round(ts,2),
                           "prices": [pa,pb], "note": "kept both - no corroboration"})
groups = {}
for i in range(len(items)): groups.setdefault(find(i), []).append(i)
kept, removed = [], []
for root, idxs in groups.items():
    idxs.sort(key=lambda i: -float(items[i]["price_num"]))
    k = idxs[0]; kept.append(items[k])
    for o in idxs[1:]:
        removed.append({"num_iid": items[o]["num_iid"], "merged_into": items[k]["num_iid"],
                        "title": items[o]["title"][:50], "price": items[o]["price_num"],
                        "reason": "photo-identical or corroborated visual duplicate"})
kept.sort(key=lambda r: -float(r["price_num"]))
print(f"input {len(items)} -> kept {len(kept)} | merged {len(removed)} | near-pairs kept {len(review)}")
out = [{"num_iid": str(r["num_iid"]), "title": r["title"], "pic_url": r["pic_url"],
        "price": (f"{float(r['price_num']):g}" if float(r["price_num"]) == int(float(r["price_num"])) else str(r["price_num"])),
        "detail_url": f"https://item.taobao.com/item.htm?id={r['num_iid']}",
        "shop_name": r.get("shop_name"), "shop_id": str(r.get("shop_id")) if r.get("shop_id") else None,
        "shop_url": f"https://www.taobao.com/list/dianpu/{r['shop_id']}.htm" if r.get("shop_id") else None,
        "src_term": r.get("kw")} for r in kept]
entry = {"id": uuid.uuid4().hex[:12], "query": KW, "items": out, "timestamp": time.time(), "translation": TR}
p = D + "\\" + KW + ".json"
json.dump([entry], io.open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
json.dump(removed, io.open(D + f"\\{KW}_removed.jsonl", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
json.dump(review, io.open(D + f"\\{KW}_visual_review.jsonl", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
ps = sorted(float(i["price"]) for i in out)
terms = {}
for i in out: terms[i["src_term"]] = terms.get(i["src_term"], 0) + 1
print(f"wrote {p}: {len(out)} items | {len({i['shop_name'] for i in out if i['shop_name']})} shops | {terms}")
print(f"prices ¥{ps[0]:,.0f}-{ps[-1]:,.0f} p25 ¥{ps[len(ps)//4]:,.0f} median ¥{ps[len(ps)//2]:,.0f} p75 ¥{ps[len(ps)*3//4]:,.0f}")
print(f"missing shop_name {sum(1 for i in out if not i['shop_name'])} | missing shop_url {sum(1 for i in out if not i['shop_url'])}")
