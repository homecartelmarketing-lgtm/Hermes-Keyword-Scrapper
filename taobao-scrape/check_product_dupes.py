import io
import json
import re
from collections import Counter, defaultdict

D = r"C:\Users\HC Development\taobao-scrape"
its = json.load(io.open(D + r"\丹麦中古吊灯.json", encoding="utf-8"))[0]["items"]

exact = defaultdict(list)
for t in its:
    exact[t["title"]].append(t)
dup_titles = {k: v for k, v in exact.items() if len(v) > 1}
print(f"items {len(its)} | identical-title groups {len(dup_titles)} | extra items they add {sum(len(v)-1 for v in dup_titles.values())}")
for k, v in list(dup_titles.items())[:8]:
    print(f"   x{len(v)} Y{v[0]['price']} {k[:56]}")

norm = lambda s: re.sub(r"[^0-9a-z\u4e00-\u9fff]", "", s.lower())
model = defaultdict(list)
MOD = re.compile(r"(ph ?3/3|ph ?3½-3|ph ?5-5|ph ?5|ph ?artichoke|松果|vl ?45|model ?2042|1972|gio ?ln ?14|mercero|margaret|p376|superwire|cloverhouse)")
for t in its:
    m = MOD.search(norm(t["title"]))
    if m:
        model[m.group(1)].append(t)
multi = {k: v for k, v in model.items() if len(v) > 1}
print(f"\nnamed-model groups with >1 listing: {len(multi)} | items involved {sum(len(v) for v in multi.values())} | removable-if-collapsed {sum(len(v)-1 for v in multi.values())}")
for k, v in sorted(multi.items(), key=lambda x: -len(x[1]))[:8]:
    prices = sorted({it["price"] for it in v})
    print(f"   {k:<14} {len(v)} listings | prices {prices[:4]}")
