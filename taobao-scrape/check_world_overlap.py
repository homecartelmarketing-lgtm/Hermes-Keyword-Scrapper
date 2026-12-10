"""Decide whether world.taobao.com adds real products or just Traditional-Chinese duplicates.

Compares numeric item ids (from each item page's SSR payload) across hosts.
"""
import re
import time
import urllib.parse
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36",
      "Accept-Language": "zh-CN,zh;q=0.9", "Referer": "https://www.taobao.com/"}
KW = urllib.parse.quote("包豪斯落地灯")
TOKEN = re.compile(r"/list/item/([A-Za-z0-9=+/]{20,})\.htm")
IDRE = re.compile(r'"itemId":"?(\d{6,})|item\.htm\?id=(\d{6,})')


def get(url):
    r = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=35)
    return r.read().decode("utf-8", "replace")


def tokens(url):
    return list(dict.fromkeys(TOKEN.findall(get(url))))


def numids(toks, limit):
    out = {}
    for t in toks[:limit]:
        for host in ("www.taobao.com",):
            try:
                h = get(f"https://{host}/list/item/{t}.htm")
                m = IDRE.search(h)
                if m:
                    out[t] = (m.group(1) or m.group(2))
                    break
            except Exception:
                pass
        time.sleep(1.6)
    return out


www_all = set()
for s in ["", "sales-des", "credit-des", "price-asc", "price-des"]:
    www_all |= set(tokens(f"https://www.taobao.com/list/product/{KW}.htm" + (f"?sort={s}" if s else "")))
    time.sleep(2)
print("www unique tokens across 5 sorts:", len(www_all))

world_all = set()
for s in ["", "sales-des", "credit-des", "price-asc", "price-des"]:
    world_all |= set(tokens(f"https://world.taobao.com/product/{KW}.htm" + (f"?sort={s}" if s else "")))
    time.sleep(2)
print("world unique tokens across 5 sorts:", len(world_all))
print("raw token overlap www vs world:", len(www_all & world_all))

w_sample = numids(sorted(www_all), 14)
d_sample = numids(sorted(world_all - www_all), 14)
print(f"\nresolved www ids: {len(w_sample)} | world ids: {len(d_sample)}")
wset, dset = set(w_sample.values()), set(d_sample.values())
print("world ids already in www sample:", len(wset & dset), "of", len(dset))
print("=> world adds genuinely new products:" if len(wset & dset) < len(dset) / 2 else "=> world is mostly DUPLICATES")
for t, i in list(d_sample.items())[:6]:
    print("   world token ->", i, "| in www:", i in wset)
