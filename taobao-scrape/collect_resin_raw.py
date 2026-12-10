"""树脂单头吊灯 — raw collection, exactly 300 unique item IDs.

Per instruction: NO curation (deposits, parts, spam titles and off-material listings all stay) and
NO dedupe (same product listed by several sellers remains several rows). The only uniqueness applied
is num_iid, which is inherent to the payload — the same listing id cannot appear twice.
Photos are recorded exactly as the list page's JSON supplies them; they are not byte-validated.
"""
import io
import json
import re
import time
import urllib.parse
import urllib.request
import uuid

D = r"C:\Users\HC Development\taobao-scrape"
KW = "树脂单头吊灯"
TR = "Resin single-head pendant light"
CAP = 300
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36",
      "Referer": "https://www.taobao.com/", "Accept-Language": "zh-CN,zh;q=0.9"}
DEC = json.JSONDecoder()
CTRL = re.compile(r"[\x00-\x1f\ufffe\ufffd]")
BANDS = [(10, 20), (20, 30), (30, 40), (40, 50), (50, 60), (60, 70), (70, 80), (80, 90), (90, 100),
         (100, 150), (150, 200), (200, 300), (300, 400), (400, 500), (500, 800), (800, 1200),
         (1200, 1800), (1800, 3000), (3000, 5000), (5000, 10000)]
SORTS = ["price-asc", "price-des"]
# The literal keyword 树脂单头吊灯 has no published page (fallback/404), and neither does
# 单头树脂吊灯 or 树脂吊线灯. These two are the resin phrasings Taobao actually publishes.
TERMS = ["树脂吊灯", "树脂小吊灯"]

pool = {}
requests_made = 0
for kw in TERMS:
    if len(pool) >= CAP:
        break
    Q = urllib.parse.quote(kw, safe="")
    for lo, hi in BANDS:
        if len(pool) >= CAP:
            break
        for srt in SORTS:
            if len(pool) >= CAP:
                break
            url = f"https://www.taobao.com/list/product/{Q}.htm?sort={srt}&priceRange={lo}-{hi}"
            try:
                h = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=35).read().decode("utf-8", "replace")
            except Exception as e:
                print(f"  {kw} {lo}-{hi} {srt}: ERR {type(e).__name__}", flush=True)
                time.sleep(4)
                continue
            requests_made += 1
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
                if len(pool) >= CAP:
                    break
                iid = str(c["itemId"])
                if iid in pool:
                    continue
                pool[iid] = {"num_iid": iid, "title": CTRL.sub("", c.get("itemName", "")),
                             "price": (lambda v: "" if v is None else (f"{v:g}" if isinstance(v, float) else str(v)))(
                                 c.get("discntPriceYuan") if c.get("discntPriceYuan") is not None else c.get("priceYuanDouble")),
                             "pic_url": c.get("picUrlFull") or c.get("picUrl"),
                             "shop_name": CTRL.sub("", c.get("shopName") or ""),
                             "shop_id": c.get("shopId"),
                             "detail_url": f"https://item.taobao.com/item.htm?id={iid}",
                             "shop_url": f"https://www.taobao.com/list/dianpu/{c.get('shopId')}.htm" if c.get("shopId") else None,
                             "band": f"{lo}-{hi}", "sort": srt, "src_term": kw}
                new += 1
            print(f"  {kw} {lo:>5}-{hi:<5} {srt:<9} cards={len(cards):>2} new={new:>2} total={len(pool):>3}", flush=True)
            time.sleep(2.4)

items = list(pool.values())[:CAP]
print(f"\ncollected {len(items)} after {requests_made} requests")
entry = {"id": uuid.uuid4().hex[:12], "query": KW,
         "items": [{"num_iid": i["num_iid"], "title": i["title"], "pic_url": i["pic_url"],
                    "price": i["price"], "detail_url": i["detail_url"], "shop_name": i["shop_name"],
                    "shop_id": str(i["shop_id"]) if i["shop_id"] else None, "shop_url": i["shop_url"],
                    "src_term": i["src_term"]} for i in items],
         "timestamp": time.time(), "translation": TR}
json.dump([entry], io.open(D + "\\" + KW + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
json.dump(items, io.open(D + "\\resin_raw.jsonl", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

ps = sorted(float(i["price"]) for i in items if str(i["price"]).replace(".", "").isdigit())
print(f"wrote {KW}.json: {len(items)} items | {len({i['shop_id'] for i in items if i['shop_id']})} distinct shops")
print(f"prices ¥{ps[0]:,.2f}-{ps[-1]:,.0f} median ¥{ps[len(ps)//2]:,.0f}")
print(f"missing shop_name {sum(1 for i in items if not i['shop_name'])} | missing pic_url {sum(1 for i in items if not i['pic_url'])}")
print("by band:", json.dumps({b: sum(1 for i in items if i['band'] == b) for b in sorted({i['band'] for i in items})}, ensure_ascii=False))
