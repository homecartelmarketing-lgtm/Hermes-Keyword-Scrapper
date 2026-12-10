"""Cross-listing variant families: the no-login substitute for a seller's SKU table.

Insight: Taobao sellers routinely split one product's variants across SEPARATE listings (per size,
per wattage, per colour) and reuse the same product photo. The catalog already holds photo hashes and
titles for 1,400+ listings, so for any product we can:
  1. cluster listings that share its photo  -> the variant family
  2. parse the spec axis out of each title  -> 尺寸 / 头数 / 功率 / 色 / 款式
  3. keep each listing's own real price     -> per-variant pricing (which guest SKU data lacks)

Zero network requests: reads *_items.jsonl only. Output states clearly that these are INFERRED
families, not the seller's declared SKU list.
"""
import glob
import io
import json
import re
from collections import defaultdict

D = r"C:\Users\HC Development\taobao-scrape"
CTRL = re.compile(r"[\x00-\x1f\ufffe\ufffd]")

SIZE = re.compile(r"(\d+(?:\.\d+)?)\s*(cm|CM|mm|MM|寸|米)")
HEADS = re.compile(r"(\d+)\s*头")
WATT = re.compile(r"(\d+(?:\.\d+)?)\s*W")
DIM  = re.compile(r"(\d+(?:\.\d+)?\s*[x×*]\s*\d+(?:\.\d+)?(?:\s*[x×*]\s*\d+(?:\.\d+)?)?)")
COLOR = re.compile(r"(白色|黑色|金色|银色|铜色|红棕色|红色|绿色|蓝色|粉色|奶白色|奶油色|透明|原木色|木色|紫色|灰色|米色|茶色|古铜)")
STYLE = re.compile(r"([A-Z]\d*款|\d+款|大号|小号|中号|迷你)")
DIMMER = re.compile(r"(三色变光|调光|调色|暖光|白光|中性光|智能控光|无极调光)")


def bits(t):
    t = CTRL.sub("", t or "")
    out = {}
    sizes = [f"{v}{u.lower()}" for v, u in SIZE.findall(t)]
    if sizes:
        out["size"] = sizes[0]
    if DIM.search(t):
        out["dims"] = DIM.search(t).group(1).strip()
    if HEADS.search(t):
        out["heads"] = HEADS.search(t).group(1) + "头"
    if WATT.search(t):
        out["watt"] = WATT.search(t).group(1) + "W"
    if COLOR.search(t):
        out["color"] = COLOR.search(t).group(1)
    if STYLE.search(t):
        out["style"] = STYLE.search(t).group(1)
    if DIMMER.search(t):
        out["light"] = DIMMER.search(t).group(1)
    return out


def ham(a, b):
    if not a or not b or len(a) != len(b):
        return 99
    x = int(a, 16) ^ int(b, 16)
    return bin(x).count("1")


def bigrams(s):
    s = CTRL.sub("", s or "")
    return {s[i:i + 2] for i in range(len(s) - 1)} if len(s) > 1 else {s}


def sim(a, b):
    A, B = bigrams(a), bigrams(b)
    return len(A & B) / max(1, min(len(A), len(B)))


items = {}
for f in glob.glob(D + r"\*_items.jsonl"):
    for l in io.open(f, encoding="utf-8"):
        r = json.loads(l)
        iid = str(r.get("num_iid") or "")
        if iid and r.get("pic_dhash") and iid not in items:
            items[iid] = {"num_iid": iid, "title": CTRL.sub("", r.get("title", "")),
                          "price": float(r.get("price") or 0), "url": r.get("detail_url"),
                          "pic_dhash": r["pic_dhash"], "pic_md5": r.get("pic_md5"),
                          "kw": r.get("keyword") or r.get("src_keyword") or ""}
print(f"corpus with hashes: {len(items)}")

seeds = [json.loads(l) for l in io.open(D + r"\spikes\seeds.jsonl", encoding="utf-8")]
rows = []
for s in seeds:
    sid = str(s["num_iid"])
    seed = items.get(sid)
    if not seed:
        rows.append({"num_iid": sid, "title": CTRL.sub("", s["title"]), "family_size": 0,
                     "note": "seed not in hashed corpus"})
        continue
    fam = [o for o in items.values()
           if (o["pic_md5"] == seed["pic_md5"] and o["pic_md5"])
           or ham(o["pic_dhash"], seed["pic_dhash"]) <= 3 and sim(o["title"], seed["title"]) >= 0.30]
    variants, seen = [], set()
    for o in sorted(fam, key=lambda x: x["price"]):
        b = bits(o["title"])
        key = (b.get("size"), b.get("color"), b.get("style"), b.get("watt"), b.get("heads"))
        if key in seen and o["num_iid"] != sid:
            continue
        seen.add(key)
        variants.append({"spec": b or None, "price": o["price"], "num_iid": o["num_iid"],
                         "title": o["title"][:80], "detail_url": o["url"],
                         "is_seed": o["num_iid"] == sid, "src_keyword": o["kw"]})
    axes = {k: sorted({str(v["spec"][k]) for v in variants if v["spec"] and k in v["spec"]})
            for k in ("size", "color", "watt", "heads", "style", "light", "dims")}
    prices = [v["price"] for v in variants if v["price"]]
    rows.append({"num_iid": sid, "title": seed["title"], "family_size": len(variants),
                 "variant_axes": {k: v for k, v in axes.items() if v},
                 "price_min": min(prices) if prices else None, "price_max": max(prices) if prices else None,
                 "variants": variants})

out = {"_meta": {
    "method": "cross-listing photo clustering + title spec parsing over the existing catalog "
              "(no login, no API, 0 network requests)",
    "what_this_is": "INFERRED variant families: same product photo across listings, each listing's own "
                    "price. Sellers split variants into separate listings, so the family approximates a SKU table.",
    "what_this_is_not": "the seller's declared SKU list (no sku_id, no per-variant stock, families may miss "
                        "variants nobody lists separately, and may merge lookalike products).",
    "corpus_items_with_hashes": len(items), "products": len(rows),
    "with_family_ge_2": sum(1 for r in rows if r.get("family_size", 0) >= 2),
}, "products": rows}
p = D + r"\variants_10_same_lamp_families.json"
json.dump(out, io.open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("wrote", p)
for r in rows:
    print(f"{r['num_iid']:<14} family={r.get('family_size', 0):>2} "
          f"¥{r.get('price_min') or 0:,.0f}-¥{r.get('price_max') or 0:,.0f} "
          f"axes={ {k: v for k, v in list(r.get('variant_axes', {}).items())[:3]} }")
    for v in r.get("variants", [])[:3]:
        print("      ", v["price"], v["spec"], "|", v["title"][:38])
