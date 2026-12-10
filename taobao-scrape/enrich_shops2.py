"""Shop enrichment v2: sweep the five cluster terms that built this keyword (sort windows are no
longer varying the served set, so terms are the only source of breadth right now)."""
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
TERMS = ["包豪斯落地灯", "包豪斯钓鱼灯落地灯", "中古风包豪斯落地灯", "包豪斯客厅落地灯", "设计师包豪斯落地灯"]


def cards(kw):
    url = f"https://www.taobao.com/list/product/{urllib.parse.quote(kw, safe='')}.htm"
    try:
        h = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=35).read().decode("utf-8", "replace")
    except Exception as e:
        print(f"    ERR {kw}: {type(e).__name__}")
        return []
    if len(h) < 4000:
        print(f"    PUNISH {kw} ({len(h)}B)")
        return []
    out = []
    for m in re.finditer(r'\{"areaLimit"', h):
        try:
            o, _ = DEC.raw_decode(h[m.start():])
            if isinstance(o, dict) and o.get("itemId"):
                out.append(o)
        except Exception:
            continue
    return out


shop = {}
for kw in TERMS:
    cs = cards(kw)
    new = 0
    for c in cs:
        iid = str(c["itemId"])
        if iid not in shop:
            shop[iid] = {"shop_id": c.get("shopId"), "shop_name": c.get("shopName"),
                         "desc_score": c.get("descriptionMatchScore"), "promo": c.get("discntType"),
                         "free_shipping": c.get("freeShipping"),
                         "sell_point": (c.get("sellPointMap") or {}).get("sellPoint1")}
            new += 1
    print(f"  {kw:<18} cards={len(cs):>2} new={new:>2} map={len(shop):>3}", flush=True)
    time.sleep(4)

d = json.load(io.open(D + r"\包豪斯落地灯.json", encoding="utf-8"))
entry = d[0] if isinstance(d, list) else d
hit = 0
for it in entry["items"]:
    s = shop.get(str(it["num_iid"]))
    if s and s["shop_name"]:
        it["shop_name"] = s["shop_name"]
        it["shop_id"] = str(s["shop_id"]) if s["shop_id"] else None
        it["shop_url"] = f"https://shop{s['shop_id']}.taobao.com" if s["shop_id"] else None
        if s.get("desc_score"):
            it["shop_desc_score"] = s["desc_score"]
        if s.get("promo"):
            it["promo_type"] = s["promo"]
        if s.get("free_shipping") is not None:
            it["free_shipping"] = bool(s["free_shipping"])
        hit += 1

json.dump(d, io.open(D + r"\包豪斯落地灯.with_shops.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)
json.dump(shop, io.open(D + r"\spikes\shop_map_bauhaus.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
names = {}
for it in entry["items"]:
    if it.get("shop_name"):
        names[it["shop_name"]] = names.get(it["shop_name"], 0) + 1
print(f"\nitems {len(entry['items'])} | enriched {hit} ({100*hit/len(entry['items']):.0f}%) | "
      f"distinct shops {len(names)}")
print("map covers", len(shop), "items from those terms")
for n, c in sorted(names.items(), key=lambda x: -x[1])[:8]:
    print(f"   {c:>2}x {n}")
print("\nsample enriched item:")
ex = next(it for it in entry["items"] if it.get("shop_name"))
print(json.dumps(ex, ensure_ascii=False, indent=1)[:520])
