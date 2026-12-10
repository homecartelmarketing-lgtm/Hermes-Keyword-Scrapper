"""Re-evaluate dropped rows with a tightened plausibility rule and restore legit ones.

设计师 is marketing filler on Taobao, not a material claim, so it no longer justifies a drop.
Real deposit signals: named premium material/brand, high declared head-count, villa-scale form.
Usage: python restore_plausible.py <file.json> <sidecar.jsonl>
"""
import io
import json
import re
import sys
import time

path, side = sys.argv[1], sys.argv[2]
data = json.load(io.open(path, encoding="utf-8"))
entry = data[0]
items = entry["items"]
gone = [json.loads(l) for l in io.open(side, encoding="utf-8")]

TRUE_PREMIUM = re.compile(r"Murano|穆拉诺|云石|玉石|全铜|Baccarat|巴卡拉|手吹|进口")
HEADS = re.compile(r"(\d{1,3})\s*头")
SCALE = re.compile(r"别墅|挑空|复式|楼梯|大厅|大吊灯")
TIER = 60.0


def still_implausible(it):
    p = float(it["price"])
    t = it["title"]
    if p >= TIER:
        return None
    h = HEADS.search(t)
    if h and int(h.group(1)) >= 5:
        return "high head-count"
    if TRUE_PREMIUM.search(t):
        return "premium material/brand"
    if SCALE.search(t):
        return "villa-scale"
    return None


have = {(it["title"], it["pic_url"]) for it in items}
have_ids = {it["num_iid"] for it in items}
have_titles = {it["title"] for it in items}
restored, stayed_out = [], []
for it in gone:
    clean = {k: v for k, v in it.items() if k != "drop_reason"}
    r = still_implausible(clean)
    if r:
        stayed_out.append((clean, r))
    elif (clean["title"], clean["pic_url"]) in have or clean["num_iid"] in have_ids:
        stayed_out.append((clean, "already present"))
    elif clean["title"] in have_titles:
        stayed_out.append((clean, "same title already restored"))
    else:
        restored.append(clean)
        have_titles.add(clean["title"])

entry["items"] = items + restored
entry["timestamp"] = time.time()
json.dump(data, io.open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

print(f"restored {len(restored)} | still excluded {len(stayed_out)} | file now {len(entry['items'])} items")
for it in restored:
    print("   back Y" + it["price"].rjust(6) + " " + it["title"][:48])
print("\nkept out:")
for it, r in stayed_out:
    print(f"   [{r}] Y{it['price']} {it['title'][:44]}")
