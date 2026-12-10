"""Drop items from a keyword file whose title matches a regex (e.g. fake-countdown spam).
Removed rows go to a sidecar. Usage: python drop_titles.py <file.json> <regex> <sidecar.jsonl>
"""
import io
import json
import re
import sys
import time

path, pat, side = sys.argv[1], sys.argv[2], sys.argv[3]
rx = re.compile(pat)
data = json.load(io.open(path, encoding="utf-8"))
entry = data[0]
keep, gone = [], []
for it in entry["items"]:
    (gone if rx.search(it["title"]) else keep).append(it)

with io.open(side, "w", encoding="utf-8") as f:
    for it in gone:
        f.write(json.dumps(it, ensure_ascii=False) + "\n")

entry["items"] = keep
entry["timestamp"] = time.time()
with io.open(path, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

print(f"pattern {pat!r}: removed {len(gone)}, kept {len(keep)}")
for it in gone[:10]:
    print("   Y" + it["price"].rjust(6) + " " + it["title"][:52])

rep = [it for it in keep if re.search(r"1[:1]1|一比一|VC1|复刻", it["title"])]
print(f"\nreplica-flagged items still in file (1:1 / 复刻): {len(rep)}")
for it in rep[:6]:
    print("   Y" + it["price"].rjust(6) + " " + it["title"][:52])
