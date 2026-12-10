"""Collapse visually identical products by perceptual hash, then write the keyword file.

Two layers:
  1. exact byte hash (pic_md5)     -> same asset re-posted
  2. dHash Hamming distance <= THR  -> same photo re-encoded/resized/watermarked
Keeps the first (highest-priority) member of each cluster; losers go to a sidecar with the
distance and the survivor they matched, so the decision is auditable.

Usage: python visual_dedupe.py <items.jsonl> <out-keyword.json> <keyword> <translation> [thr]
"""
import io
import json
import re
import sys
import time
import uuid

ITEMS, OUT, QUERY, TRANS = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
THR = int(sys.argv[5]) if len(sys.argv) > 5 else 6

rows = [json.loads(l) for l in io.open(ITEMS, encoding="utf-8")]


def hamming(a, b):
    if a is None or b is None or len(a) != len(b):
        return 64
    return bin(int(a, 16) ^ int(b, 16)).count("1")


CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\ufffd]")
rows.sort(key=lambda r: (r.get("term_prio") if r.get("term_prio") is not None else 9,
                         r.get("sort_prio") if r.get("sort_prio") is not None else 9))

kept, dropped = [], []
md5_seen, id_seen, title_seen = {}, {}, {}
clusters = []  # (survivor_index, [dup indices])
for r in rows:
    title = CTRL.sub("", r.get("title") or "").strip()
    price = str(r.get("price") or "")
    if not (r.get("num_iid") and r.get("pic_url") and title and price):
        dropped.append((r, "missing required field"))
        continue
    iid = str(r["num_iid"])
    if iid in id_seen:
        dropped.append((r, f"duplicate num_iid of {id_seen[iid]}"))
        continue
    md5 = r.get("pic_md5")
    if md5 and md5 in md5_seen:
        dropped.append((r, f"identical bytes to {md5_seen[md5]}"))
        continue
    hit = None
    for i, k in enumerate(kept):
        d = hamming(k.get("pic_dhash"), r.get("pic_dhash"))
        if d <= THR:
            hit = (i, k, d)
            break
    if hit:
        i, k, d = hit
        dropped.append((r, f"visually identical to {k['num_iid']} (dHash distance {d})"))
        continue
    rec = {"num_iid": iid, "title": title, "pic_url": r["pic_url"], "price": price,
           "detail_url": r["detail_url"], "_dhash": r.get("pic_dhash"),
           "_md5": md5, "_dims": r.get("pic_dims"), "_src": r.get("src_term")}
    kept.append(rec)
    id_seen[iid] = iid
    if md5:
        md5_seen[md5] = iid

side = OUT.replace(".json", "_visual_dupes.jsonl")
with io.open(side, "w", encoding="utf-8") as f:
    for r, why in dropped:
        f.write(json.dumps({k: r.get(k) for k in ("num_iid", "title", "price", "pic_url", "src_term")},
                           ensure_ascii=False) + ' {"reason": ' if False else json.dumps(
            {"num_iid": r.get("num_iid"), "title": (r.get("title") or "")[:80],
             "price": r.get("price"), "src_term": r.get("src_term"), "reason": why},
            ensure_ascii=False) + "\n")

data = [{
    "id": uuid.uuid4().hex[:12],
    "query": QUERY,
    "items": [{k: v for k, v in it.items() if not k.startswith("_")} for it in kept],
    "timestamp": time.time(),
    "translation": TRANS,
}]
with io.open(OUT, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

print(f"candidates {len(rows)} | UNIQUE KEPT {len(kept)} | collapsed/dropped {len(dropped)} (thr={THR})")
from collections import Counter
print("reasons:", dict(Counter([w.split(" to ")[0].split(" of ")[0] for _, w in dropped])))
print("\nexamples of visual collapses:")
for r, w in dropped[:10]:
    print("   " + w[:64] + " | Y" + str(r.get("price")) + " " + (r.get("title") or "")[:34])
hashed = sum(1 for it in kept if it.get("_dhash"))
print(f"\nkept with perceptual hash: {hashed}/{len(kept)} | dims sample: {[it.get('_dims') for it in kept[:4]]}")
print(f"written: {OUT}\nsidecar: {side}")
