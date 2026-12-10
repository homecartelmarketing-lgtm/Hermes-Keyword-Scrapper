"""Band sweep for 石材单头吊灯 using the priceRange lever (the only honoured price filter).

Each band is fetched twice, price-asc and price-des: within a band the server's top-20 differs by
direction, so this roughly doubles distinct yield per band at the cost of one extra request.
Collects the full per-card JSON payload (itemId, itemIdStr, itemName, shopId, shopName, picUrlFull,
descriptionMatchScore, discntType, freeShipping) so no PDP fetch is needed for id/photo/shop.
"""
import io
import json
import re
import time
import urllib.parse
import urllib.request

D = r"C:\Users\HC Development\taobao-scrape"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36",
      "Referer": "https://www.taobao.com/", "Accept-Language": "zh-CN,zh;q=0.9"}
DEC = json.JSONDecoder()
KW = "石材单头吊灯"
Q = urllib.parse.quote(KW, safe="")
BANDS = [(0, 10), (10, 20), (20, 30), (30, 40), (40, 50), (50, 60), (60, 70), (70, 80), (80, 90),
         (90, 100), (100, 150), (150, 200), (200, 300), (300, 400), (400, 500), (500, 800),
         (800, 1200), (1200, 1800), (1800, 3000), (3000, 5000), (5000, 10000), (10000, 100000)]
SORTS = ["price-asc", "price-des"]
CTRL = re.compile(r"[\x00-\x1f\ufffe\ufffd]")

pool = {}
stats = []
for lo, hi in BANDS:
    for srt in SORTS:
        url = f"https://www.taobao.com/list/product/{Q}.htm?sort={srt}&priceRange={lo}-{hi}"
        try:
            h = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=35).read().decode("utf-8", "replace")
        except Exception as e:
            print(f"  {lo}-{hi} {srt}: ERR {type(e).__name__}", flush=True)
            time.sleep(4)
            continue
        if len(h) < 4000:
            print(f"  {lo}-{hi} {srt}: PUNISH ({len(h)}B) -> cooling 30s", flush=True)
            time.sleep(30)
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
            pool[iid] = {
                "num_iid": iid, "token": c.get("itemIdStr"),
                "title": CTRL.sub("", c.get("itemName", "")),
                "price": c.get("discntPriceYuan") or c.get("priceYuanDouble"),
                "orig_price": c.get("priceYuanDouble"),
                "shop_id": c.get("shopId"), "shop_name": CTRL.sub("", c.get("shopName") or ""),
                "pic_url": c.get("picUrlFull") or c.get("picUrl"),
                "desc_score": c.get("descriptionMatchScore"), "promo": c.get("discntType"),
                "free_shipping": c.get("freeShipping"), "cat_id": c.get("backCatId"),
                "band": f"{lo}-{hi}", "sort": srt, "kw": KW,
                "list_url": f"https://www.taobao.com/list/item/{c.get('itemIdStr')}.htm",
            }
            new += 1
        stats.append((lo, hi, srt, len(cards), new, len(pool)))
        print(f"  {lo:>6}-{hi:<6} {srt:<9} cards={len(cards):>2} new={new:>2} total={len(pool):>3}", flush=True)
        time.sleep(2.6)

with io.open(D + r"\pool_stone_raw.jsonl", "w", encoding="utf-8") as fh:
    for v in pool.values():
        fh.write(json.dumps(v, ensure_ascii=False) + "\n")
json.dump(stats, io.open(D + r"\spikes\pool_stone_stats.json", "w", encoding="utf-8"))
print(f"\nRAW unique items collected: {len(pool)} (requests: {len(stats)})")
print(f"with shop_name: {sum(1 for v in pool.values() if v['shop_name'])} | distinct shops: "
      f"{len({v['shop_id'] for v in pool.values() if v['shop_id']})}")
prices = [float(v["price"]) for v in pool.values() if v["price"]]
print(f"price range: ¥{min(prices):,.2f} - ¥{max(prices):,.0f} | median ¥{sorted(prices)[len(prices)//2]:,.0f}")
