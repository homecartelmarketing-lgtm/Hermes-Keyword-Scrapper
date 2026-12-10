"""Build variants_10_same_lamp.json: the 10 same-lamp seeds, each with its variants wired.

Schema mirrors taobaoProductCurator's Onebound contract (item.skus.sku[] with sku_id, price,
orginal_price, quantity, properties, properties_name) so downstream code can read the same shape.

Field availability from the anonymous tier, stated in _meta and per product in "tier":
  properties_name  AVAILABLE  (recovered from review skuInfo + 尺寸/颜色分类 property strings)
  sku_id / price / quantity / properties   NOT EXPOSED to guests -> null
Reads only the locally cached PDP HTML (spikes/cache/) — no network, since the IP is rate-walled.
"""
import io
import json
import os
import re
import time

D = r"C:\Users\HC Development\taobao-scrape"
CA = D + r"\spikes\cache"
CTRL = re.compile(r"[\x00-\x1f\ufffe\ufffd]")
SKU_RE = re.compile(r'"skuInfo":"([^"]{2,140})"')
ATTR_RE = re.compile(r'title="([^"]{2,140}?)"[^>]*class="view-basic sku-info"')
PROP_RE = re.compile(r'((?:尺寸|颜色分类|规格|商品规格|材质|色温|电压)[:：][^"<>]{2,120})')
SPEC = re.compile(r"(尺寸[:：]|颜色分类[:：]|\d+\s*(cm|mm|CM|寸|W|头|瓦)|[0-9A-Za-z]*款|三色|变光|色温|直径)")
JUNK = re.compile(r"[？！✨]|怎么选|讲清楚|避坑|指南|Taobao-Tmall|适用于|质保|风格|\\n")

seeds = [json.loads(l) for l in io.open(D + r"\spikes\seeds.jsonl", encoding="utf-8")]


def clean(s):
    s = CTRL.sub("", s).strip()
    s = re.sub(r"^(商品规格|规格)[:：]\s*", "", s)
    return s


def looks_spec(s):
    return 3 <= len(s) <= 70 and not JUNK.search(s) and "。" not in s and SPEC.search(s)


def price_of(html):
    promo = re.search(r'"promotionPrice":"([0-9.]+)"', html)
    orig = re.search(r'"originalPrice":"([0-9.]+)"', html)
    rng = re.search(r'"hasRangePrice":(true|false)', html)
    return ((promo.group(1) if promo else None), (orig.group(1) if orig else None),
            (rng.group(1) == "true") if rng else None)


products = []
for s in seeds:
    iid = str(s["num_iid"])
    p = os.path.join(CA, iid + ".html")
    variants, sources = [], set()
    promo = orig = rng = None
    shop = None
    if os.path.exists(p):
        h = io.open(p, encoding="utf-8").read()
        promo, orig, rng = price_of(h)
        m = re.search(r'"shopName":"([^"]{1,60})"', h)
        shop = CTRL.sub("", m.group(1)) if m else None
        for txt, src in [(x, "review_skuInfo") for x in SKU_RE.findall(h)] + \
                        [(x, "dom_sku_attribute") for x in ATTR_RE.findall(h)] + \
                        [(x, "property_text") for x in PROP_RE.findall(h)]:
            c = clean(txt)
            if c and looks_spec(c) and c not in variants:
                variants.append(c)
                sources.add(src)
    review_specs = {clean(x) for x in SKU_RE.findall(h)} if os.path.exists(p) else set()
    skus = [{
        "sku_id": None,                    # not exposed to guests
        "price": None,                     # per-variant price is login-gated
        "orginal_price": None,             # project's (sic) field name, kept for compatibility
        "quantity": None,                  # stock, login-gated
        "properties": None,                # id form (e.g. "1627207:28321"), login-gated
        "properties_name": v,
        "source": "buyer_review_spec" if v in review_specs else "page_property",
    } for v in variants]
    products.append({
        "num_iid": iid,
        "title": CTRL.sub("", s["title"]),
        "src_keyword": s["src_keyword"],
        "detail_url": s["detail_url"],
        "pic_url": s["pic_url"],
        "shop_name": shop,
        "item_price": {"promotion_price": promo, "original_price": orig,
                       "has_range_price": rng, "headline_price_from_card": s["price"]},
        "tier": "partial" if skus else "none",
        "variant_count": len(skus),
        "skus": {"sku": skus},
        "evidence": "cached guest PDP HTML; variant NAMES recovered from buyer-review specs and "
                    "page property text. sku_id/per-variant price/stock are not sent to signed-out "
                    "clients at all (no skuProps/skuBase in the SSR blob).",
    })

out = {
    "_meta": {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "products": len(products),
        "with_variants": sum(1 for p in products if p["variant_count"]),
        "total_variant_strings": sum(p["variant_count"] for p in products),
        "method": "anonymous Taobao pages (/list/item/<token>.htm), read from the locally cached HTML",
        "schema_note": "mirrors taobaoProductCurator item.skus.sku[] (Onebound item_get) field names; "
                       "sku_id/price/quantity/properties are null because the guest tier never ships them",
        "to_get_full_variants": "logged-in product page (variant selector with per-variant price/stock) "
                                "or the paid data API — both excluded by the current rules",
        "network_requests_made": 0,
    },
    "products": products,
}
path = D + r"\variants_10_same_lamp.json"
json.dump(out, io.open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("wrote", path)
print(f"products {len(products)} | with >=1 variant {out['_meta']['with_variants']} "
      f"| total variant strings {out['_meta']['total_variant_strings']}\n")
for p in products:
    print(f"{p['num_iid']} {p['tier']:<8} n={p['variant_count']} shop={str(p['shop_name'])[:14]:<14} "
          f"Y{str(p['item_price']['promotion_price'] or p['item_price']['headline_price_from_card']):>8} | "
          + (p["skus"]["sku"][0]["properties_name"][:40] if p["variant_count"] else "—"))
    for sk in p["skus"]["sku"][1:4]:
        print(" " * 46 + "· " + sk["properties_name"][:46])
