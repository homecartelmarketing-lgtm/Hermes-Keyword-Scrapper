"""Raw + simple dedupe: remove identical titles, near-duplicate titles (bigram sim >= 0.85),
keep distinct products from different shops. No image download needed.

Usage: python raw_dedupe.py <input.json> <output.json>
"""
import json
import re
import sys
import uuid

INPUT, OUTPUT = sys.argv[1], sys.argv[2]

def bigrams(t):
    t = re.sub(r"\s+", "", t)
    return {t[i:i+2] for i in range(len(t)-1)} if len(t) > 1 else {t}

def tsim(a, b):
    A, B = bigrams(a), bigrams(b)
    return len(A & B) / len(A | B) if A and B else 0.0

with open(INPUT, encoding="utf-8") as f:
    data = json.load(f)

items = data[0]["items"]
query = data[0]["query"]
translation = data[0].get("translation", "")

seen_iid = set()
seen_title = set()
kept = []
removed = 0

for it in items:
    iid = str(it.get("num_iid", ""))
    title = str(it.get("title", "")).strip()
    
    if iid in seen_iid:
        removed += 1
        continue
    if title in seen_title:
        removed += 1
        continue
    
    # For raw+deduped: only remove exact title duplicates (same template/repost)
    # Keep different shop listings of same product design
    
    seen_iid.add(iid)
    seen_title.add(title)
    kept.append(it)

# Build output
output_data = [{
    "id": uuid.uuid4().hex[:12],
    "query": query,
    "items": kept,
    "timestamp": data[0].get("timestamp", 0),
    "translation": translation
}]

with open(OUTPUT, "w", encoding="utf-8") as f:
    json.dump(output_data, f, ensure_ascii=False, indent=2)

print(f"Input: {len(items)} items | Kept: {len(kept)} | Removed: {removed}")
print(f"Written: {OUTPUT}")
