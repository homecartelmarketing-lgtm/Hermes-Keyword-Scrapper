"""Raw dedupe: remove duplicate num_iid and identical titles from a collect_raw.py output.

This is the lightweight dedupe for Pipeline C (raw + deduped daily mode). It does NOT download
images or compute hashes — it works purely on the JSON fields collect_raw.py already provides.
For full visual dedupe (image hash + title similarity), use Pipeline B's validate_generic.py.

Usage: python raw_dedupe.py <input.json> <output.json>

Yield note: exact-title dedupe on raw Taobao data keeps 33–89% of raw items
(385–447 from 500 raw on broad style keywords; 159 from 480 on niche keywords).
Many shops reuse the same template title, especially on narrow style terms.
"""
import json
import sys
import uuid

INPUT, OUTPUT = sys.argv[1], sys.argv[2]

with open(INPUT, encoding="utf-8") as f:
    data = json.load(f)

items = data[0]["items"]
seen_iid = set()
seen_title = set()
kept = []
removed = 0

for it in items:
    iid = str(it.get("num_iid", ""))
    title = str(it.get("title", "")).strip()
    if iid in seen_iid or title in seen_title:
        removed += 1
        continue
    seen_iid.add(iid)
    seen_title.add(title)
    kept.append(it)

data[0]["items"] = kept

with open(OUTPUT, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

print(f"Input: {len(items)} items | Kept: {len(kept)} | Removed: {removed}")
print(f"Written: {OUTPUT}")
