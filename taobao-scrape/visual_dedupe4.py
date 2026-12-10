"""Visual dedupe v4: test corroboration across the whole near-duplicate band, not only d<=4.

v3 only looked for corroboration when the hash was already almost identical, so the same product
re-photographed/cropped differently (e.g. three Louis Poulsen PH 3/3 listings at Y22,600 with
different crops) survived. Tiers now:
  DROP  same bytes (md5) or same num_iid
  DROP  d <= STRONG(4)  AND (price within 20% OR title bigram sim >= 0.35)
  DROP  d <= MID(12)    AND title bigram sim >= 0.55            <- re-shot photo of one product
  FLAG  d <= REVIEW(16) without the above                        -> kept, written to review file

Usage: python visual_dedupe4.py <items.jsonl> <out.json> <keyword> <translation>
"""
import io
import json
import re
import sys
import time
import uuid
from collections import Counter

ITEMS, OUT, QUERY, TRANS = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
STRONG, MID, REVIEW = 4, 12, 16
PRICE_TOL, TITLE_SIM, TITLE_STRONG = 0.20, 0.35, 0.55
CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\ufffd]")

rows = [json.loads(l) for l in io.open(ITEMS, encoding="utf-8")]


def hamming(a, b):
    if not a or not b or len(a) != len(b):
        return 64
    return bin(int(a, 16) ^ int(b, 16)).count("1")


def bigrams(t):
    t = re.sub(r"\s+", "", t)
    return {t[i:i + 2] for i in range(len(t) - 1)} if len(t) > 1 else {t}


def tsim(a, b):
    A, B = bigrams(a), bigrams(b)
    return len(A & B) / len(A | B) if A and B else 0.0


def pclose(x, y):
    try:
        a, b = float(x), float(y)
    except (TypeError, ValueError):
        return False
    return a > 0 and b > 0 and abs(a - b) / max(a, b) <= PRICE_TOL


kept, removed, flagged = [], [], []
md5_seen, id_seen, title_seen = {}, {}, {}
for r in rows:
    title = CTRL.sub("", str(r.get("title") or "")).strip()
    price, iid = str(r.get("price") or ""), str(r.get("num_iid") or "")
    if not (iid and r.get("pic_url") and title and price and r.get("detail_url")):
        removed.append((r, "missing required field")); continue
    if not re.fullmatch(r"\d{6,}", iid):
        removed.append((r, "non-numeric num_iid")); continue
    if iid in id_seen:
        removed.append((r, "duplicate num_iid")); continue
    if title in title_seen:
        removed.append((r, f"identical title to kept {title_seen[title]}")); continue
    md5 = r.get("pic_md5")
    if md5 and md5 in md5_seen:
        removed.append((r, f"identical image bytes to {md5_seen[md5]}")); continue
    best = (64, None)
    for k in kept:
        d = hamming(k["_dhash"], r.get("pic_dhash"))
        if d < best[0]:
            best = (d, k)
    if best[1] is not None and best[0] <= MID:
        sim = tsim(title, best[1]["title"])
        strong = sim >= TITLE_STRONG
        mild = best[0] <= STRONG and (sim >= TITLE_SIM or pclose(price, best[1]["price"]))
        if strong or mild:
            why = (f"visual d{best[0]} + title sim {sim:.2f}" if strong
                   else f"visual d{best[0]} + {'price' if pclose(price, best[1]['price']) else f'title {sim:.2f}'}")
            removed.append((r, why + f" vs {best[1]['num_iid']}"))
            continue
        if best[0] <= REVIEW:
            flagged.append({"num_iid": iid, "title": title[:70], "price": price,
                            "closest_kept": best[1]["num_iid"], "closest_title": best[1]["title"][:70],
                            "closest_price": best[1]["price"], "distance": best[0],
                            "title_sim": round(sim, 2), "note": "near-duplicate, kept"})
    rec = {"num_iid": iid, "title": title, "pic_url": r["pic_url"], "price": price,
           "detail_url": r["detail_url"], "_dhash": r.get("pic_dhash"), "_md5": md5,
           "_dims": r.get("pic_dims"), "_closest": best[0]}
    kept.append(rec)
    id_seen[iid] = iid
    title_seen[title] = iid
    if md5:
        md5_seen[md5] = iid

with io.open(OUT.replace(".json", "_removed.jsonl"), "w", encoding="utf-8") as f:
    for r, w in removed:
        f.write(json.dumps({"num_iid": r.get("num_iid"), "title": str(r.get("title"))[:80],
                            "price": r.get("price"), "src_term": r.get("src_term"),
                            "reason": w}, ensure_ascii=False) + "\n")
with io.open(OUT.replace(".json", "_visual_review.jsonl"), "w", encoding="utf-8") as f:
    for b in flagged:
        f.write(json.dumps(b, ensure_ascii=False) + "\n")

data = [{"id": uuid.uuid4().hex[:12], "query": QUERY,
         "items": [{k: v for k, v in it.items() if not k.startswith("_")} for it in kept],
         "timestamp": time.time(), "translation": TRANS}]
with io.open(OUT, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

kinds = Counter(["bytes" if "bytes" in w else ("num_iid" if "num_iid" in w else
              ("field" if "field" in w or "non-numeric" in w else
               ("title-reshot" if "title sim" in w else "visual+price/title"))) for _, w in removed])
print(f"candidates {len(rows)} | KEPT {len(kept)} | removed {len(removed)} | flagged(kept) {len(flagged)}")
print("removal kinds:", dict(kinds))
print("\nnewly caught by the mid-band title rule (would have survived v3):")
for r, w in removed:
    if "title sim" in w:
        print("   " + w[:64] + " | Y" + str(r.get("price")) + " " + str(r.get("title"))[:34])
print(f"\nwritten: {OUT}")
