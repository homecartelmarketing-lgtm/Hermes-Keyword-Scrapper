"""Collapse visually identical products, then write the keyword file.

Evidence tiers (nothing is deleted on a guess):
  DROP  identical bytes (pic_md5)                -> the same asset re-posted
  DROP  dHash Hamming distance <= STRONG (4)      -> same photo, re-encoded/resized/watermarked
  KEEP + flag  distance STRONG+1..REVIEW (5..10)  -> borderline pairs written to a review file
File order already encodes relevance priority (term, then sort window) from the pool build.

Usage: python visual_dedupe2.py <items.jsonl> <out.json> <keyword> <translation> [strong] [review]
"""
import io
import json
import re
import sys
import time
import uuid
from collections import Counter

ITEMS, OUT, QUERY, TRANS = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
STRONG = int(sys.argv[5]) if len(sys.argv) > 5 else 4
REVIEW = int(sys.argv[6]) if len(sys.argv) > 6 else 10

rows = [json.loads(l) for l in io.open(ITEMS, encoding="utf-8")]
CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\ufffd]")


def hamming(a, b):
    if not a or not b or len(a) != len(b):
        return 64
    return bin(int(a, 16) ^ int(b, 16)).count("1")


kept, dropped, borderline = [], [], []
md5_seen, id_seen = {}, {}
for r in rows:
    title = CTRL.sub("", str(r.get("title") or "")).strip()
    price = str(r.get("price") or "")
    iid = str(r.get("num_iid") or "")
    if not (iid and r.get("pic_url") and title and price and r.get("detail_url")):
        dropped.append((r, "missing required field"))
        continue
    if not re.fullmatch(r"\d{6,}", iid):
        dropped.append((r, "non-numeric num_iid"))
        continue
    if iid in id_seen:
        dropped.append((r, "duplicate num_iid"))
        continue
    md5 = r.get("pic_md5")
    if md5 and md5 in md5_seen:
        dropped.append((r, f"identical bytes to kept {md5_seen[md5]}"))
        continue
    best = (64, None)
    for k in kept:
        d = hamming(k["_dhash"], r.get("pic_dhash"))
        if d < best[0]:
            best = (d, k)
    if best[0] <= STRONG:
        dropped.append((r, f"visually identical to {best[1]['num_iid']} (dHash {best[0]})"))
        continue
    if best[0] <= REVIEW:
        borderline.append({"num_iid": iid, "title": title[:70], "price": price,
                           "closest_kept": best[1]["num_iid"], "closest_title": best[1]["title"][:70],
                           "distance": best[0]})
    rec = {"num_iid": iid, "title": title, "pic_url": r["pic_url"], "price": price,
           "detail_url": r["detail_url"], "_dhash": r.get("pic_dhash"), "_md5": md5,
           "_dims": r.get("pic_dims"), "_src": r.get("src_term"), "_closest": best[0]}
    kept.append(rec)
    id_seen[iid] = iid
    if md5:
        md5_seen[md5] = iid

side = OUT.replace(".json", "_removed.jsonl")
with io.open(side, "w", encoding="utf-8") as f:
    for r, why in dropped:
        f.write(json.dumps({"num_iid": r.get("num_iid"), "title": str(r.get("title"))[:80],
                            "price": r.get("price"), "src_term": r.get("src_term"),
                            "reason": why}, ensure_ascii=False) + "\n")
rev = OUT.replace(".json", "_visual_review.jsonl")
with io.open(rev, "w", encoding="utf-8") as f:
    for b in borderline:
        f.write(json.dumps(b, ensure_ascii=False) + "\n")

data = [{"id": uuid.uuid4().hex[:12], "query": QUERY,
         "items": [{k: v for k, v in it.items() if not k.startswith("_")} for it in kept],
         "timestamp": time.time(), "translation": TRANS}]
with io.open(OUT, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

print(f"candidates {len(rows)} | KEPT {len(kept)} | removed {len(dropped)} | flagged near-dupes {len(borderline)}")
print("removal reasons:", dict(Counter([w.split(" to ")[0].split(" (")[0] for _, w in dropped])))
print("\nremoved examples:")
for r, w in dropped[:10]:
    print("   " + w[:62] + " | Y" + str(r.get("price")) + " " + str(r.get("title"))[:30])
print("\nflagged-but-kept examples (borderline pairs):")
for b in borderline[:8]:
    print("   d" + str(b["distance"]) + " Y" + str(b["price"]) + " " + b["title"][:28] + " ~ " + b["closest_title"][:28])
print("\nkept min-distance histogram:", sorted(Counter(k["_closest"] for k in kept).items())[:10])
print(f"hashed items: {sum(1 for k in kept if k['_dhash'])}/{len(kept)} | dims: {Counter(k['_dims'] for k in kept).most_common(4)}")
print(f"written: {OUT}\nsidecars: {side} , {rev}")
