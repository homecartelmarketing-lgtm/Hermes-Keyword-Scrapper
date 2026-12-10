"""Compare www vs world token sets correctly, and test whether world.taobao.com paginates.

Tokens are host-neutral here: www links /list/item/<t>.htm, world links /item/<t>.htm, same alphabet.
"""
import re
import time
import urllib.parse
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36",
      "Accept-Language": "zh-TW,zh;q=0.9"}
KW = "包豪斯落地灯"
ENC = urllib.parse.quote(KW)
WWW = re.compile(r"/list/item/([A-Za-z0-9=+/]{20,})\.htm")
WRLD = re.compile(r"/item/([A-Za-z0-9=+/]{20,})\.htm")


def toks(url, rx):
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, headers=dict(UA, Referer="https://world.taobao.com/")), timeout=35)
        h = r.read().decode("utf-8", "replace")
        final = r.geturl()
    except Exception as e:
        return set(), f"ERR {type(e).__name__}"
    return set(rx.findall(h)), ("REDIR:" + final[:48] if "taglist-404" in final else "")


www1, _ = toks(f"https://www.taobao.com/list/product/{ENC}.htm", WWW)
print(f"www page1                       : {len(www1)} tokens")

sets = {}
for page in (1, 2, 3, 4):
    t, note = toks(f"https://world.taobao.com/product/{ENC}.htm?page={page}", WRLD)
    sets[f"w-p{page}"] = t
    print(f"world page{page} + {note:<12}: {len(t)} tokens | new vs www1={len(t - www1)} | new vs earlier world={len(t - set().union(*[v for k, v in sets.items() if k != f'w-p{page}']))}")
    time.sleep(3)

for s in ("sales-des", "credit-des", "price-asc", "price-des"):
    t, note = toks(f"https://world.taobao.com/product/{ENC}.htm?sort={s}", WRLD)
    allw = set().union(*sets.values())
    print(f"world sort={s:<11}      : {len(t)} tokens | new vs www1={len(t - www1)} | new vs all world pages={len(t - allw)}")
    sets[f"w-{s}"] = t
    time.sleep(3)

union_www = set(www1)
for s in ("credit-des", "price-asc", "price-des"):
    t, _ = toks(f"https://www.taobao.com/list/product/{ENC}.htm?sort={s}", WWW)
    union_www |= t
    time.sleep(3)
allw = set().union(*sets.values())
print(f"\nwww (4 sorts) unique tokens : {len(union_www)}")
print(f"world (4 pages + 5 sorts)   : {len(allw)}")
print(f"overlap www ∩ world         : {len(union_www & allw)}")
print(f"UNION (both hosts)          : {len(union_www | allw)}")
