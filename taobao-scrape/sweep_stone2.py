"""Resumable band sweep over the stone-pendant synonym cluster.

Usage: python sweep_stone2.py "云石单头吊灯" "大理石单头吊灯" ...
Appends to pool_stone_raw.jsonl, deduping by num_iid across runs, and stops early once the pool
reaches TARGET raw items (curation + dedupe will trim ~20-25%).
"""
import io
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

D = r"C:\Users\HC Development\taobao-scrape"
POOL = D + r"\pool_stone_raw.jsonl"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36",
      "Referer": "https://www.taobao.com/", "Accept-Language": "zh-CN,zh;q=0.9"}
DEC = json.JSONDecoder()
BANDS = [(10, 20), (20, 30), (30, 40), (40, 50), (50, 60), (60, 70), (70, 80), (80, 90), (90, 100),
         (100, 150), (150, 200), (200, 300), (300, 400), (400, 500), (500, 800), (800, 1200),
         (1200, 1800), (1800, 3000), (3000, 5000), (5000, 10000)]
SORTS = ["price-asc", "price-des"]
CTRL = re.compile(r"[\x00-\x1f\ufffe\ufffd]")
TARGET = int(os.environ.get("TARGET", "430"))

pool = {}
if os.path.exists(POOL):
    for l in io.open(POOL, encoding="utf-8"):
        r = json.loads(l)
        pool[str(r["num_iid"])] = r
print(f"resuming with {len(pool)} items | target raw {TARGET}")

terms = sys.argv[1:]
for kw in terms:
    if len(pool) >= TARGET:
        print("target reached, skipping remaining terms")
        break
    Q = urllib.parse.quote(kw, safe="")
    before = len(pool)
    for lo, hi in BANDS:
        for srt in SORTS:
            url = f"https://www.taobao.com/list/product/{Q}.htm?sort={srt}&priceRange={lo}-{hi}"
            try:
                h = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=35).read().decode("utf-8", "replace")
            except Exception as e:
                print(f"  {kw} {lo}-{hi} {srt}: ERR {type(e).__name__}", flush=True)
                time.sleep(4)
                continue
            if len(h) < 4000:
                print(f"  {kw} {lo}-{hi} {srt}: PUNISH -> cooling 40s", flush=True)
                time.sleep(40)
                continue
            cards = []
            for m in re.finditer(r'\{"areaLimit"', h):
                try:
                    o, _ = DEC.raw_decode(h[m.start():])
                    if isinstance(o, dict) and o.get("itemId"):
                        cards.append(o)
                except Exception:
                    continue
            new = 0
            for c in cards:
                iid = str(c["itemId"])
                if iid in pool:
                    continue
                pool[iid] = {"num_iid": iid, "token": c.get("itemIdStr"),
                             "title": CTRL.sub("", c.get("itemName", "")),
                             "price": c.get("discntPriceYuan") or c.get("priceYuanDouble"),
                             "orig_price": c.get("priceYuanDouble"),
                             "shop_id": c.get("shopId"), "shop_name": CTRL.sub("", c.get("shopName") or ""),
                             "pic_url": c.get("picUrlFull") or c.get("picUrl"),
                             "desc_score": c.get("descriptionMatchScore"), "promo": c.get("discntType"),
                             "free_shipping": c.get("freeShipping"), "cat_id": c.get("backCatId"),
                             "band": f"{lo}-{hi}", "sort": srt, "kw": kw,
                             "list_url": f"https://www.taobao.com/list/item/{c.get('itemIdStr')}.htm"}
                new += 1
            print(f"  {kw} {lo:>5}-{hi:<5} {srt:<9} cards={len(cards):>2} new={new:>2} total={len(pool):>3}", flush=True)
            time.sleep(2.4)
            if len(pool) >= TARGET:
                break
        if len(pool) >= TARGET:
            break
    print(f"== {kw}: +{len(pool) - before} (pool {len(pool)})", flush=True)
    with io.open(POOL, "w", encoding="utf-8") as fh:
        for v in pool.values():
            fh.write(json.dumps(v, ensure_ascii=False) + "\n")

with io.open(POOL, "w", encoding="utf-8") as fh:
    for v in pool.values():
        fh.write(json.dumps(v, ensure_ascii=False) + "\n")
print(f"\nPOOL NOW: {len(pool)} unique items")
print("by term:", json.dumps({k: sum(1 for v in pool.values() if v["kw"] == k)
                              for k in sorted({v["kw"] for v in pool.values()})}, ensure_ascii=False))
