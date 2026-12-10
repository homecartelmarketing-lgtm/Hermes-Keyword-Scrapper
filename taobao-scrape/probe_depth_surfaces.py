"""Probe public Taobao surfaces beyond /list/product: price windows, category, shop, brand pages.

Read-only. For each surface, asks page 1 and page 2 and reports whether the item-token set
actually differs (that is the only thing that matters for depth).
"""
import re
import time
import urllib.parse
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36",
      "Referer": "https://www.taobao.com/", "Accept-Language": "zh-CN,zh;q=0.9"}
KW = "包豪斯落地灯"
TOKEN = re.compile(r"/list/item/([A-Za-z0-9=+/]{20,})\.htm")


def get(url):
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=35)
        return r.read().decode("utf-8", "replace"), r.geturl()
    except Exception as e:
        return f"__ERR__{type(e).__name__}:{e}", url


def toks(html):
    return set(TOKEN.findall(html)) if not html.startswith("__ERR__") else set()


base = f"https://www.taobao.com/list/product/{urllib.parse.quote(KW)}.htm"
html, _ = get(base)
print("== discover filter/pagination affordances on the list page ==")
hrefs = sorted(set(re.findall(r'href="([^"]*(?:price|category|dianpu|pinpai|page|sort)[^"]*)"', html)))
for h in hrefs[:14]:
    print("  ", h[:130])
print("  input names:", sorted(set(re.findall(r'name="([A-Za-z_]*(?:price|Price|cat|page)[A-Za-z_]*)"', html)))[:10])
print("  breadcrumb cats:", sorted(set(re.findall(r'/list/category/([0-9A-Za-z_\-\.]+)\.htm', html)))[:6],
      "| raw category links:", sorted(set(re.findall(r'https?://[a-z.]*taobao\.com/(?:list/)?category/[^\"]{0,40}', html)))[:4])
b1 = toks(html)
print(f"  baseline page1 tokens: {len(b1)}")

tests = {
    "price 0-300": base + "?start_price=0&end_price=300",
    "price 300-800": base + "?start_price=300&end_price=800",
    "price 800-99999": base + "?start_price=800&end_price=99999",
    "minPrice variant": base + "?minPrice=300&maxPrice=800",
    "price dash": base + "?price=300-800",
    "page2+price300-800": base + "?page=2&start_price=300&end_price=800",
    "sales sort": base + "?sort=sales-des",
    "credit sort": base + "?sort=credit-des",
    "price asc": base + "?sort=price-asc",
    "amp mirror": "https://www.taobao.com/list/product-amp/" + urllib.parse.quote(KW) + ".htm",
}
print("\n== does each window return a DIFFERENT item set? ==")
union = set(b1)
for label, url in tests.items():
    h2, final = get(url)
    t = toks(h2)
    if h2.startswith("__ERR__"):
        print(f"  {label:20} ERR {h2[:70]}")
    elif not t:
        print(f"  {label:20} 0 items (bytes={len(h2)}) final={final[:60]}")
    else:
        new = len(t - b1)
        union |= t
        print(f"  {label:20} {len(t)} items, {new} NOT in page1")
    time.sleep(3)
print(f"\nunion of everything tried: {len(union)} unique items (page1 alone = {len(b1)})")
