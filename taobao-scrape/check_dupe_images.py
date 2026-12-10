import json, io, urllib.request
from PIL import Image
import imagehash

data = json.load(open(r"C:\Users\HC Development\taobao-scrape\json\轻奢水晶台灯_100.json", encoding="utf-8"))
items = data["items"]

hashes = {}
failed = []
for i, r in enumerate(items):
    url = r["pic_url"]
    if not url:
        continue
    if url.startswith("//"):
        url = "https:" + url
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        raw = urllib.request.urlopen(req, timeout=10).read()
        img = Image.open(io.BytesIO(raw)).convert("RGB")
        h = imagehash.phash(img)
        hashes[r["num_iid"]] = (h, r["title"])
    except Exception as e:
        failed.append((r["num_iid"], str(e)[:60]))
    if (i+1) % 20 == 0:
        print(f"...processed {i+1}/{len(items)}")

print(f"\nHashed: {len(hashes)} / {len(items)}  Failed: {len(failed)}")
for f in failed[:10]:
    print("  FAIL:", f)

# Compare all pairs for near-identical (hamming distance <= 5 is visually near-identical for phash)
ids = list(hashes.keys())
near_dupes = []
for i in range(len(ids)):
    for j in range(i+1, len(ids)):
        h1, t1 = hashes[ids[i]]
        h2, t2 = hashes[ids[j]]
        dist = h1 - h2
        if dist <= 6:
            near_dupes.append((ids[i], ids[j], dist, t1[:35], t2[:35]))

print(f"\n--- Near-identical photo pairs (phash distance <= 6) ---")
print(f"Found: {len(near_dupes)} pairs")
for a, b, d, t1, t2 in sorted(near_dupes, key=lambda x: x[2]):
    print(f"  dist={d}  {a} ({t1}...)  <->  {b} ({t2}...)")

json.dump({"near_dupes": near_dupes, "hashed": len(hashes), "failed": len(failed)},
          open(r"C:\Users\HC Development\taobao-scrape\dupe_check_result.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)
