import io
import json
from collections import Counter

data = json.load(io.open(r"C:\Users\HC Development\taobao-scrape\中古吊灯.json", encoding="utf-8"))
items = data[0]["items"]
cheap = [it for it in items if float(it["price"]) < 30]
print(f"items under Y30: {len(cheap)}")
pc = Counter(it["price"] for it in items)
print("most common exact prices:", pc.most_common(6))
print()
for it in cheap[:12]:
    print("   Y" + it["price"].rjust(6) + " " + it["num_iid"] + "  " + it["title"][:44])
print("\ndistinct images among the cheap set:", len({it["pic_url"] for it in cheap}), "of", len(cheap))
seller = Counter()
for it in cheap:
    seg = it["pic_url"].split("/")
    seller[seg[4] if len(seg) > 4 else "?"] += 1
print("seller-id buckets among cheap items (from image path):", seller.most_common(5))
mid = [it for it in items if float(it["price"]) > 3000]
print(f"\nover Y3000: {len(mid)} ({len(mid)/len(items)*100:.0f}% of file)")
big = [it for it in items if "别墅" in it["title"] or "挑空" in it["title"] or "复式" in it["title"]]
print(f"titles mentioning villa/duplex-scale fixtures: {len(big)}")
