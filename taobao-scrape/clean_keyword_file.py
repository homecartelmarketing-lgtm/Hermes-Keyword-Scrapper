"""Clean the keyword file: strip control chars from titles, collapse duplicate listings.

Duplicates are keyed on (title, pic_url) -- same photo + same title = same product posted
multiple times. Removed rows go to duplicates_removed.jsonl so nothing is silently lost.
The entry keeps its id; timestamp is bumped; translation untouched.
"""
import io
import json
import re
import sys
import time

D = r"C:\Users\HC Development\taobao-scrape"
PATH = sys.argv[1] if len(sys.argv) > 1 else D + r"\包豪斯落地灯.json"
SIDECAR = (sys.argv[2] if len(sys.argv) > 2
           else "duplicates_removed_" + re.split(r"[\\/]", PATH)[-1].replace(".json", "") + ".jsonl")
CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\ufffd]")

data = json.load(io.open(PATH, encoding="utf-8"))
entry = data[0]
items = entry["items"]

cleaned = 0
for it in items:
    fixed = CTRL.sub("", it["title"]).strip()
    if fixed != it["title"]:
        it["title"] = fixed
        cleaned += 1

seen, out, dupes = {}, [], []
for it in items:
    key = (it["title"], it["pic_url"])
    if key in seen:
        dupes.append(it)
        continue
    if it["pic_url"] in {v["pic_url"] for v in out}:
        pass  # same photo, different title -> keep, it may be a variant
    seen[key] = it
    out.append(it)

with io.open(SIDECAR, "w", encoding="utf-8") as f:
    for it in dupes:
        f.write(json.dumps(it, ensure_ascii=False) + "\n")

entry["items"] = out
entry["timestamp"] = time.time()
with io.open(PATH, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

print(f"titles cleaned of control chars: {cleaned}")
print(f"items {len(items)} -> {len(out)} (collapsed {len(dupes)} duplicate listings)")
print(f"removed rows saved to {SIDECAR}")
u_imgs = len({it['pic_url'] for it in out})
print(f"unique images now: {u_imgs} of {len(out)} | price-carrying items: {sum(1 for i in out if i['price'])}")
