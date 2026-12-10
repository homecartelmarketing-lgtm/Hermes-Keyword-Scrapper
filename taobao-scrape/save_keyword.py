"""Save curated Taobao items to a per-keyword JSON file (never saved_data/).

Usage: python save_keyword.py <keyword> <items.jsonl> [translation]

Output: C:\\Users\\HC Development\\taobao-scrape\\<keyword>.json
Shape is the project's own entry structure -- a JSON array holding one entry:
  [{id, query, items:[{num_iid,title,pic_url,price,detail_url}], timestamp, translation}]
New file on first run; later runs for the same keyword accumulate into that file,
deduped by num_iid (append, never silently wipe). UTF-8, literal Chinese, indent 2.
"""
import io
import json
import os
import re
import sys
import time
import uuid

OUT_DIR = r"C:\Users\HC Development\taobao-scrape"
KEYS = ("num_iid", "title", "pic_url", "price", "detail_url")

query = sys.argv[1]
src = sys.argv[2]
translation = sys.argv[3] if len(sys.argv) > 3 else None

path = os.path.join(OUT_DIR, f"{query}.json")

items, unusable = [], []
for line in io.open(src, encoding="utf-8"):
    r = json.loads(line)
    rec = {k: str(r[k]).strip() for k in KEYS if r.get(k)}
    if all(k in rec and rec[k] for k in KEYS) and re.fullmatch(r"\d{6,}", rec["num_iid"]):
        items.append(rec)
    else:
        unusable.append(r.get("num_iid") or r.get("list_url"))

entries = []
if os.path.isfile(path):
    try:
        entries = json.load(io.open(path, encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        entries = []
    if not isinstance(entries, list):
        entries = []

match = None
for e in entries:
    if (e.get("query") or "").strip().lower() == query.strip().lower():
        match = e
        break

if match is None:
    match = {"id": uuid.uuid4().hex[:12], "query": query, "items": [],
             "timestamp": time.time(), "translation": translation}
    entries.insert(0, match)
else:
    if translation and not match.get("translation"):
        match["translation"] = translation

seen = {it["num_iid"] for it in match["items"]}
added = 0
for it in items:
    if it["num_iid"] in seen:
        continue
    seen.add(it["num_iid"])
    match["items"].append(it)
    added += 1
match["timestamp"] = time.time()

with io.open(path, "w", encoding="utf-8") as f:
    json.dump(entries, f, ensure_ascii=False, indent=2)

print(f"wrote: {path}")
print(f"candidates {len(items) + len(unusable)} | valid {len(items)} | unusable {len(unusable)} {unusable[:3]}")
print(f"added {added} | skipped dup {len(items) - added} | entry {match['id']} now {len(match['items'])} items")
print(f"translation: {match.get('translation')!r} | file entries: {len(entries)}")
