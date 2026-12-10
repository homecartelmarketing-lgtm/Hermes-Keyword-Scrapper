"""Measure how many unique products a near-synonym CLUSTER of one concept yields (keyless).

Each term is swept across the 4 real sort windows; dedupe is by item token (host-neutral, script-proof).
"""
import re
import time
import urllib.parse
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36",
      "Referer": "https://www.taobao.com/", "Accept-Language": "zh-CN,zh;q=0.9"}
TOK = re.compile(r"/list/item/([A-Za-z0-9=+/]{20,})\.htm")
TITLE = re.compile(r'class="[^"]*item-title[^"]*"[^>]*>\s*([^<]{6,120})')
SORTS = ["", "credit-des", "price-asc", "price-des"]

terms = ["包豪斯落地灯", "包豪斯钓鱼灯落地灯", "中古风包豪斯落地灯", "包豪斯客厅落地灯",
         "包豪斯阅读落地灯", "设计师包豪斯落地灯"]

pool, cards = {}, {}
for kw in terms:
    seen = set()
    for s in SORTS:
        url = (f"https://www.taobao.com/list/product/{urllib.parse.quote(kw)}.htm"
               + (f"?sort={s}" if s else ""))
        try:
            h = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=35).read().decode("utf-8", "replace")
        except Exception as e:
            print(f"{kw:<12} {s or 'default':<11} ERR {type(e).__name__}")
            time.sleep(4)
            continue
        t = set(TOK.findall(h))
        new = len(t - seen)
        seen |= t
        pool.setdefault(kw, set()).update(t)
        cards.setdefault(kw, {}).update(dict(zip(TOK.findall(h), TITLE.findall(h))))
        print(f"{kw:<12} {s or 'default':<11} {len(t):>2} items, {new:>2} new-for-this-term", flush=True)
        time.sleep(2.2)
    print(f"  >> {kw}: {len(pool[kw])} unique", flush=True)

union = set().union(*pool.values())
print(f"\ncluster terms: {len(pool)} | unique products across all: {len(union)}")
for kw in pool:
    others = set().union(*[v for k, v in pool.items() if k != kw])
    print(f"   {kw:<14} own={len(pool[kw]):>3} | unique-to-this-term={len(pool[kw] - others):>3}")
print(f"\nfirst-{len(union)} reachable; per-term average = {len(union)/max(1,len(pool)):.0f}")
