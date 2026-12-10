"""Build the candidate pool for one concept from a near-synonym cluster x 4 sort windows,
then apply rule-based curation (floor-lamp only, no ceiling/fan/accessory/placeholder listings).

Writes pool_all.jsonl (every unique candidate, flagged) and pool_keep.jsonl (curated).
"""
import io
import json
import re
import sys
import time

sys.path.insert(0, r"C:\Users\HC Development\taobao-scrape")
from list_cards import fetch_cards  # noqa: E402

MAIN = "包豪斯落地灯"
TERMS = ["包豪斯落地灯", "包豪斯钓鱼灯落地灯", "中古风包豪斯落地灯",
         "包豪斯客厅落地灯", "设计师包豪斯落地灯"]
SORTS = ["", "credit-des", "price-asc", "price-des"]

FLOOR = re.compile(r"落地|钓鱼灯|立灯|机械臂|摇臂")
BAD = re.compile(r"吸顶|风扇|吊扇|灯罩|灯泡|光源|替换|配件|灯头|底座|桌灯|台夹|夹灯")
CLIP = re.compile(r"夹|挂钩|壁挂")

pool = {}
stats = []
for kw in TERMS:
    for s in SORTS:
        try:
            rows, _ = fetch_cards(kw, f"sort={s}" if s else "")
        except Exception as e:
            stats.append(f"{kw}/{s or 'default'}: ERR {type(e).__name__}")
            print(stats[-1], flush=True)
            time.sleep(6)
            continue
        for c in rows:
            c["src_term"] = kw
            c["sort"] = s or "default"
            pool.setdefault(c["url"], c)
        stats.append(f"{kw:<12} {s or 'default':<11} -> {len(rows)} cards | pool={len(pool)}")
        print(stats[-1], flush=True)
        time.sleep(2.2)

rows = list(pool.values())
keep, drop = [], []
for r in rows:
    t = r["title"]
    try:
        price = float(r.get("price") or 0)
    except ValueError:
        price = 0.0
    why = None
    if not FLOOR.search(t):
        why = "not a floor lamp"
    elif BAD.search(t):
        why = "ceiling/fan/accessory term: " + BAD.search(t).group(0)
    elif price < 15:
        why = f"placeholder price Y{r.get('price')}"
    elif price > 30000:
        why = f"anchor price Y{r.get('price')}"
    (drop if why else keep).append((r, why) if why else r)

with io.open("pool_all.jsonl", "w", encoding="utf-8") as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
with io.open("pool_keep.jsonl", "w", encoding="utf-8") as f:
    for r in keep:
        r["kw"] = MAIN
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

lit = sum(1 for r in keep if "包豪斯" in r["title"])
print(f"\nCANDIDATES {len(rows)} | KEEP {len(keep)} | DROP {len(drop)}")
print(f"kept titles literally containing 包豪斯: {lit}/{len(keep)}")
print(f"price range kept: {min(float(r['price']) for r in keep)} - {max(float(r['price']) for r in keep)}")
print("\nDROPPED (for review):")
for r, why in drop:
    print(f'   [{why}] Y{r.get("price")} {r["title"][:46]}')
