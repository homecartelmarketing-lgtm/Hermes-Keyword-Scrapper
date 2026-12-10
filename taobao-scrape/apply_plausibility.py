"""Drop implausibly-priced listings: premium material or large head-count at a deposit-tier price.

A 36-head Murano chandelier cannot cost Y28 -- that is a per-head/deposit placeholder. Plain
small fabric or wood pendants at Y21 ARE real, so they stay. Usage:
  python apply_plausibility.py <file.json> <sidecar.jsonl>
"""
import io
import json
import re
import sys
import time

path, side = sys.argv[1], sys.argv[2]
data = json.load(io.open(path, encoding="utf-8"))
items = data[0]["items"]

PREMIUM = re.compile(r"Murano|穆拉诺|云石|水晶|全铜|铜灯|玉石|手吹|进口|设计师|巴洛克|洛可可|Baccarat")
HEADS = re.compile(r"(\d{1,3})\s*头")
SCALE = re.compile(r"别墅|挑空|复式|楼梯|大厅|大吊灯|loft")
DEPOSIT_TIER = 60.0


def implausible(it):
    p = float(it["price"])
    t = it["title"]
    if p >= DEPOSIT_TIER:
        return None
    h = HEADS.search(t)
    if h and int(h.group(1)) >= 5:
        return f"{h.group(1)}-head fixture at Y{p} (per-head/deposit price)"
    if PREMIUM.search(t):
        return f"premium material ({PREMIUM.search(t).group(0)}) at Y{p}"
    if SCALE.search(t):
        return f"villa/duplex-scale fixture at Y{p}"
    return None


keep, gone = [], []
for it in items:
    why = implausible(it)
    if why:
        it2 = dict(it)
        it2["drop_reason"] = why
        gone.append(it2)
    else:
        keep.append(it)

with io.open(side, "w", encoding="utf-8") as f:
    for it in gone:
        f.write(json.dumps(it, ensure_ascii=False) + "\n")

data[0]["items"] = keep
data[0]["timestamp"] = time.time()
with io.open(path, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

print(f"items {len(items)} -> {len(keep)} | implausible-price drops {len(gone)} (saved to {side})")
for it in gone[:14]:
    print("   Y" + it["price"].rjust(6) + " [" + it["drop_reason"] + "] " + it["title"][:38])
cheap_kept = [it for it in keep if float(it["price"]) < 60]
print(f"\ncheap items KEPT (plain small pendants): {len(cheap_kept)}")
for it in cheap_kept[:8]:
    print("   Y" + it["price"].rjust(6) + " " + it["title"][:52])
pr = sorted(float(x["price"]) for x in keep)
print(f"\nprice min {pr[0]} median {pr[len(pr)//2]} max {pr[-1]}")
print(f"TOTAL REMAINING: {len(keep)}")
