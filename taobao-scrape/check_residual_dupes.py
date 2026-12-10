import io
import json
import re
from collections import Counter

D = r"C:\Users\HC Development\taobao-scrape"
its = json.load(io.open(D + r"\丹麦中古吊灯.json", encoding="utf-8"))[0]["items"]
print(f"items: {len(its)}")

# title-shape collisions still in the file (same leading alphanumerics)
key = lambda t: re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]", "", t["title"])[:10]
g = Counter(key(t) for t in its)
coll = [(k, v) for k, v in g.most_common(8) if v > 1]
print("title-prefix collisions still present:", coll)

lp = [t for t in its if re.search(r"[Ll]ouis|[Pp]oulsen|PH ?[0-9]|松果|Artichoke", t["title"])]
print(f"\nLouis Poulsen / PH-series items kept: {len(lp)}")
for t in sorted(lp, key=lambda x: -float(x["price"]))[:8]:
    print("   Y" + t["price"].rjust(7) + " " + t["title"][:52])

rev = [json.loads(l) for l in io.open(D + r"\丹麦中古吊灯_visual_review.jsonl", encoding="utf-8")]
print(f"\nflagged near-duplicate pairs still in file: {len(rev)}")
for b in sorted(rev, key=lambda x: x["distance"])[:8]:
    print(f"   d{b['distance']} sim{b['title_sim']} Y{b['price']} ~ Y{b['closest_price']} | {b['title'][:24]} ~ {b['closest_title'][:24]}")
