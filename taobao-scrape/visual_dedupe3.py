"""Visually-identical dedupe v3: a hash match must be corroborated before anything is deleted.

Rules, in order:
  DROP  same bytes (pic_md5)                                     -> the identical asset
  DROP  same num_iid                                             -> same listing twice
  DROP  dHash distance <= STRONG(4) AND (price within PRICE_TOL
        OR title bigram similarity >= TITLE_SIM)                  -> re-post of the same product
  KEEP + flag  dHash <= REVIEW(10) without corroboration          -> review file, never deleted
Different products can collide at tiny 8x8 hashes (a brass globe vs a glass globe shot on the
same white background), so an uncorroborated hash match is not evidence.

Usage: python visual_dedupe3.py <items.jsonl> <out.json> <keyword> <translation>
"""
import io
import json
import re
import sys
import time
import uuid
from collections import Counter

ITEMS, OUT, QUERY, TRANS = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
STRONG, REVIEW = 4, 10
PRICE_TOL = 0.20          # within 20% of the survivor's price
TITLE_SIM = 0.35          # bigram jaccard
CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\ufffd]")

rows = [json.loads(l) for l in io.open(ITEMS, encoding="utf-8")]


def hamming(a, b):
    if not a or not b or len(a) != len(b):
        return 64
    return bin(int(a, 16) ^ int(b, 16)).count("1")


def bigrams(t):
    t = re.sub(r"\s+", "", t)
    return {t[i:i + 2] for i in range(len(t) - 1)} if len(t) > 1 else {t}


def title_sim(a, b):
    A, B = bigrams(a), bigrams(b)
    if not A or not B:
        return 0.0
    return len(A & B) / len(A | B)


def price_close(x, y):
    try:
        a, b = float(x), float(y)
    except (TypeError, ValueError):
        return False
    if a <= 0 or b <= 0:
        return False
    return abs(a - b) / max(a, b) <= PRICE_TOL


kept, removed, flagged = [], [], []
md5_seen, id_seen = {}, {}
for r in rows:
    title = CTRL.sub("", str(r.get("title") or "")).strip()
    price, iid = str(r.get("price") or ""), str(r.get("num_iid") or "")
    if not (iid and r.get("pic_url") and title and price and r.get("detail_url")):
        removed.append((r, "missing required field")); continue
    if not re.fullmatch(r"\d{6,}", iid):
        removed.append((r, "non-numeric num_iid")); continue
    if iid in id_seen:
        removed.append((r, "duplicate num_iid")); continue
    md5 = r.get("pic_md5")
    if md5 and md5 in md5_seen:
        removed.append((r, f"identical image bytes to {md5_seen[md5]}")); continue
    best = (64, None)
    for k in kept:
        d = hamming(k["_dhash"], r.get("pic_dhash"))
        if d < best[0]:
            best = (d, k)
    if best[1] is not None and best[0] <= STRONG:
        corrob = []
        if price_close(price, best[1]["price"]):
            corrob.append("price")
        sim = title_sim(title, best[1]["title"])
        if sim >= TITLE_SIM:
            corrob.append(f"title {sim:.2f}")
        if corrob:
            removed.append((r, f"visual match d{best[0]} + {','.join(corrob)} vs {best[1]['num_iid']}"))
            continue
        flagged.append({"num_iid": iid, "title": title[:70], "price": price,
                        "closest_kept": best[1]["num_iid"], "closest_title": best[1]["title"][:70],
                        "closest_price": best[1]["price"], "distance": best[0],
                        "title_sim": round(sim, 2), "note": "hash match without corroboration - KEPT"})
    elif best[1] is not None and best[0] <= REVIEW:
        flagged.append({"num_iid": iid, "title": title[:70], "price": price,
                        "closest_kept": best[1]["num_iid"], "closest_title": best[1]["title"][:70],
                        "closest_price": best[1]["price"], "distance": best[0],
                        "title_sim": round(title_sim(title, best[1]["title"]), 2), "note": "near-duplicate"})
    rec = {"num_iid": iid, "title": title, "pic_url": r["pic_url"], "price": price,
           "detail_url": r["detail_url"], "_dhash": r.get("pic_dhash"), "_md5": md5,
           "_dims": r.get("pic_dims"), "_closest": best[0]}
    kept.append(rec)
    id_seen[iid] = iid
    if md5:
        md5_seen[md5] = iid

with io.open(OUT.replace(".json", "_removed.jsonl"), "w", encoding="utf-8") as f:
    for r, why in removed:
        f.write(json.dumps({"num_iid": r.get("num_iid"), "title": str(r.get("title"))[:80],
                            "price": r.get("price"), "src_term": r.get("src_term"),
                            "reason": why}, ensure_ascii=False) + "\n")
with io.open(OUT.replace(".json", "_visual_review.jsonl"), "w", encoding="utf-8") as f:
    for b in flagged:
        f.write(json.dumps(b, ensure_ascii=False) + "\n")

data = [{"id": uuid.uuid4().hex[:12], "query": QUERY,
         "items": [{k: v for k, v in it.items() if not k.startswith("_")} for it in kept],
         "timestamp": time.time(), "translation": TRANS}]
with io.open(OUT, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

kinds = Counter()
for _, w in removed:
    kinds["bytes-identical" if "bytes" in w else ("num_iid dup" if "num_iid" in w else
          ("field" if "field" in w or "non-numeric" in w else "visual+corroborated"))] += 1
print(f"candidates {len(rows)} | KEPT {len(kept)} | removed {len(removed)} | flagged(kept) {len(flagged)}")
print("removal kinds:", dict(kinds))
print("\ncorroborated visual collapses:")
for r, w in removed:
    if w.startswith("visual"):
        print("   " + w[:74] + " | Y" + str(r.get("price")) + " " + str(r.get("title"))[:30])
print("\nflagged-but-kept (hash matched, no corroboration):", len(flagged))
for b in flagged[:6]:
    print(f"   d{b['distance']} sim{b['title_sim']} Y{b['price']} ~Y{b['closest_price']} | {b['title'][:26]} | {b['closest_title'][:26]}")
print(f"\nwritten: {OUT}  ({len(kept)} items)")
