"""Probe which 'find it cheaper' channels are reachable keyless.

1) Taobao item page's own recommendation modules -> do they carry price + id for similar items?
2) 1688 (Alibaba wholesale) search page -> factory versions of the same lamps.
3) Taobao overseas hosts' image-search endpoints.
"""
import json
import re
import urllib.parse
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36",
      "Referer": "https://www.taobao.com/", "Accept-Language": "zh-CN,zh;q=0.9"}


def get(url, ref=None, timeout=30):
    h = dict(UA)
    if ref:
        h["Referer"] = ref
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout)
        return r.status, r.read().decode("utf-8", "replace"), r.geturl()
    except Exception as e:
        return type(e).__name__, str(e)[:120], url


print("=== 1) Taobao item page recommendation modules ===")
item_url = "https://www.taobao.com/list/item/d2pKZkY3ckl5THZGNkp4bU9TbmJxZz09.htm"
code, html, _ = get(item_url)
m = re.search(r"recommendItemList", html)
print("http:", code, "| has recommendItemList:", bool(m), "| bytes:", len(html) if isinstance(html, str) else 0)
if isinstance(html, str) and m:
    seg = html[m.start():m.start() + 3000]
    print("  ids found:", re.findall(r'"itemId":"?(\d{6,})', seg)[:6])
    print("  titles found:", re.findall(r'"title":"([^"]{6,50})', seg)[:4])
    print("  prices found:", re.findall(r'"(?:price|reservePrice|finalPrice)":"?([0-9.]+)', seg)[:8])
    print("  pics found:", re.findall(r'(?:https?:)?//img\.alicdn\.com/imgextra/[^"\']{10,80}', seg)[:3])

print("\n=== 2) 1688 wholesale search ===")
for name, url in [
    ("s.1688 offer_search", "https://s.1688.com/selloffer/offer_search.htm?keywords=" + urllib.parse.quote("丹麦ph5吊灯")),
    ("www.1688 search", "https://www.1688.com/search/?keywords=" + urllib.parse.quote("ph5吊灯")),
]:
    code, body, final = get(url)
    ok = isinstance(body, str) and len(body) > 2000
    print(f"{name}: {code} | bytes {len(body) if ok else 0} | redirected {'1688.com' not in final[:40]}")
    if ok:
        ids = re.findall(r'offerId["\':=\s]+(\d{8,})', body)
        prices = re.findall(r'(?:price|priceUnit)["\':=\s]+([0-9]{1,6}\.?[0-9]{0,2})', body)
        print("   offerIds:", ids[:5], "| prices:", prices[:8])
        print("   punish/verify markers:", bool(re.search(r"punish|_____tmd_|x5sec|滑动|安全验证|login", body, re.I)))

print("\n=== 3) image-search endpoints (keyless?) ===")
for name, url in [
    ("pailitao upload page", "https://s.taobao.com/search?q=%E5%90%8A%E7%81%AF&tab=all&spm=a21n57.1.0.0#pailitao"),
    ("world.taobao image search", "https://world.taobao.com/wow/tgc/1862/photosearch"),
    ("taobao photosearch", "https://photosearch.taobao.com/"),
]:
    code, body, final = get(url)
    ok = isinstance(body, str)
    print(f"{name}: {code} | bytes {len(body) if ok else body} | final {final[:70]}")
    if ok and code == 200:
        print("   usable markup:", bool(re.search(r"item|product|card", body, re.I)), "| login wall:", bool(re.search(r"请登录|login.jhtml", body)))
