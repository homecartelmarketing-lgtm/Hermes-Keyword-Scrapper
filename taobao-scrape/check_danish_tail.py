import io
import json
import re
from collections import Counter

d = json.load(io.open(r"C:\Users\HC Development\taobao-scrape\丹麦中古吊灯.json", encoding="utf-8"))
its = d[0]["items"]
cheap = [it for it in its if float(it["price"]) < 60]
print(f"items under Y60: {len(cheap)} of {len(its)}")
DEPOSIT = re.compile(r"定制|订做|酒店|工程|样品|定金|来图|加工")
dep = [it for it in cheap if DEPOSIT.search(it["title"])]
print(f"  of which deposit/custom-order language: {len(dep)}")
for it in dep[:8]:
    print("     Y" + it["price"].rjust(5) + " " + it["title"][:46])
print("  remaining cheap (plausible small pendants):", len(cheap) - len(dep))
for it in [x for x in cheap if not DEPOSIT.search(x["title"])][:8]:
    print("     Y" + it["price"].rjust(5) + " " + it["title"][:46])
print("\nPH/replica signal (PH5/PH6/Astep/Louis Poulsen style names):")
ph = re.compile(r"PH\s?[0-9]|ph5|ph6|Astep|Poul|Louise|路易斯|飞碟|斗笠|魔豆")
n = sum(1 for it in its if ph.search(it["title"]))
print(f"   {n}/{len(its)} titles invoke a named Danish design or design shape")
big = [it for it in its if float(it["price"]) > 12000]
print(f"\nover Y12000: {len(big)}")
for it in big:
    print("   Y" + it["price"].rjust(7) + " " + it["title"][:44])
