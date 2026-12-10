"""Enrich 包豪斯落地灯.json with shop name + shop link, using the list route's embedded JSON.

The list page (/list/product/<kw>.htm?sort=...) ships a per-card JSON blob containing itemId (numeric),
shopId, shopName, descriptionMatchScore, sellPointMap, discntType, freeShipping and world prices —
so shop identity needs no PDP fetch, and the list host is not the one that got rate-walled.

Non-destructive: writes 包豪斯落地灯.with_shops.json.
"""
import glob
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
SORTS = ["", "&sort=credit-des", "&sort=price-asc", "&sort=price-des"]

# the cluster terms that produced this keyword's pool
ITEMS = D + r"\bauhaus_floor_200_items.jsonl"
terms = sorted({json.loads(l).get("kw", "") for l in io.open(ITEMS, encoding="utf-8")} - {""})
print("source items:", sum(1 for _ in io.open(ITEMS, encoding="utf-8")), "| cluster terms:", terms)


def cards(kw, sortq):
    url = f"https://www.taobao.com/list/product/{urllib.parse.quote(kw, safe='')}.htm{sortq}"
    try:
        h = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=35).read().decode("utf-8", "replace")
    except Exception as e:
        print(f"    ERR {kw} {sortq or 'default'}: {type(e).__name__}")
        return []
    if len(h) < 4000:
        print(f"    PUNISH/short {kw} {sortq or 'default'} ({len(h)}B)")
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
for kw in terms:
    for sq in SORTS:
        cs = cards(kw, sq)
        for c in cs:
            iid = str(c["itemId"])
            if iid not in shop:
                shop[iid] = {"shop_id": c.get("shopId"), "shop_name": c.get("shopName"),
                             "desc_score": c.get("descriptionMatchScore"),
                             "promo": c.get("discntType"), "free_shipping": c.get("freeShipping"),
                             "sell_point": (c.get("sellPointMap") or {}).get("sellPoint1"),
                             "cat_id": c.get("backCatId")}
        print(f"  {kw}{sq or ' [default]'}: {len(cs)} cards | map now {len(shop)}", flush=True)
        time.sleep(3.2)

d = json.load(io.open(D + r"\包豪斯落地灯.json", encoding="utf-8"))
entry = d[0] if isinstance(d, list) else d
hit = miss = 0
for it in entry["items"]:
    s = shop.get(str(it["num_iid"]))
    if s and s["shop_name"]:
        it["shop_name"] = s["shop_name"]
        it["shop_id"] = str(s["shop_id"])
        it["shop_url"] = f"https://shop{s['shop_id']}.taobao.com" if s["shop_id"] else None
        if s.get("desc_score"):
            it["shop_desc_score"] = s["desc_score"]
        if s.get("promo"):
            it["promo_type"] = s["promo"]
        if s.get("free_shipping") is not None:
            it["free_shipping"] = bool(s["free_shipping"])
        hit += 1
    else:
        miss += 1

json.dump(d, io.open(D + r"\包豪斯落地灯.with_shops.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)
print(f"\nitems {len(entry['items'])} | with shop info {hit} | without {miss}")
names = {}
for it in entry["items"]:
    if it.get("shop_name"):
        names[it["shop_name"]] = names.get(it["shop_name"], 0) + 1
print(f"distinct shops: {len(names)} | top: {sorted(names.items(), key=lambda x: -x[1])[:6]}")
json.dump(shop, io.open(D + r"\spikes\shop_map_bauhaus.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
