"""Quantify reachable depth on ONE keyword from public surfaces.

Sweep sort orders x price bands on /list/product, count cumulative unique items, and
harvest the page's own related-keyword links as the second expansion axis.
"""
import re
import time
import urllib.parse
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36",
      "Referer": "https://www.taobao.com/", "Accept-Language": "zh-CN,zh;q=0.9"}
KW = "包豪斯落地灯"
TOKEN = re.compile(r"/list/item/([A-Za-z0-9=+/]{20,})\.htm")
BASE = f"https://www.taobao.com/list/product/{urllib.parse.quote(KW)}.htm"


def get(url, tries=2):
    for a in range(tries):
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=35)
            return r.read().decode("utf-8", "replace"), r.geturl()
        except Exception as e:
            if a == tries - 1:
                return f"__ERR__{type(e).__name__}", url
            time.sleep(6)


sorts = ["", "sales-des", "credit-des", "price-asc", "price-des", "startingprice", "new"]
bands = [("", ""), ("0", "200"), ("200", "400"), ("400", "700"), ("700", "1200"),
         ("1200", "3000"), ("3000", "")]

union, per = set(), []
for s in sorts:
    for lo, hi in bands:
        q = []
        if s:
            q.append("sort=" + s)
        if lo:
            q.append("start_price=" + lo)
        if hi:
            q.append("end_price=" + hi)
        url = BASE + ("?" + "&".join(q) if q else "")
        html, final = get(url)
        if html.startswith("__ERR__"):
            per.append((s or "default", f"{lo or '-'}..{hi or '-'}", "ERR"))
            continue
        t = set(TOKEN.findall(html))
        redirected = "taglist-404" in final or "world.taobao.com" in final
        new = len(t - union)
        union |= t
        label = f"{(s or 'default'):>12} {lo or '-':>5}-{hi or '-':<5}"
        per.append((s or "default", f"{lo or '-'}..{hi or '-'}", len(t)))
        print(f"{label}  items={len(t):>2}  new={new:>2}  cum={len(union):>3}"
              + ("  [REDIRECT]" if redirected else ""), flush=True)
        time.sleep(2.5)

print(f"\nreachable unique items on this one keyword: {len(union)}")

html, _ = get(BASE)
cloud = sorted(set(re.findall(r'/list/product/([^"\.]+)\.htm', urllib.parse.unquote(html))))
print(f"related-keyword links on the page: {len(cloud)}")
print("   ", cloud[:20])
