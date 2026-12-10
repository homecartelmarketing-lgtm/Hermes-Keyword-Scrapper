"""Inspect world.taobao.com product markup, then compare real item ids against www."""
import re
import time
import urllib.parse
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36",
      "Referer": "https://www.taobao.com/"}
KW = urllib.parse.quote("包豪斯落地灯")


def get(url, ref="https://www.taobao.com/"):
    r = urllib.request.urlopen(urllib.request.Request(url, headers=dict(UA, Referer=ref)), timeout=35)
    return r.read().decode("utf-8", "replace")


wh = get(f"https://world.taobao.com/product/{KW}.htm", ref="https://world.taobao.com/")
hrefs = re.findall(r'href="([^"]+)"', wh)
prod = [h for h in hrefs if re.search(r'/(item|product|list/item)/', h)]
print("total hrefs:", len(hrefs), "| product-ish:", len(prod))
print("distinct shapes:")
for s in sorted({re.sub(r'[^A-Za-z/]', '', re.sub(r'https?://[a-z.]+', '', h))[:24] for h in prod})[:10]:
    print("   ", s)
print("samples:", prod[:4])
print("titles sample:", re.findall(r'class="[^"]*item-title[^"]*"[^>]*>\s*([^<]{6,60})', wh)[:3])

IDRE = re.compile(r'"itemId":"?(\d{6,})|item\.htm\?id=(\d{6,})')


def resolve(u, ref):
    try:
        return (IDRE.search(get(u, ref)) or [None, None])
    except Exception as e:
        return None


# resolve up to 10 world item links -> numeric ids
world_ids = []
for h in prod[:24]:
    u = h if h.startswith("http") else "https:" + h
    m = IDRE.search(get(u)) if True else None
    if m:
        world_ids.append(m.group(1) or m.group(2))
    time.sleep(1.4)
    if len(world_ids) >= 10:
        break
print("\nworld numeric ids resolved:", len(world_ids), world_ids[:10])

www_ids = []
for s in ["", "credit-des"]:
    hh = get(f"https://www.taobao.com/list/product/{KW}.htm" + (f"?sort={s}" if s else ""))
    for t in list(dict.fromkeys(re.findall(r"/list/item/([A-Za-z0-9=+/]{20,})\.htm", hh)))[:10]:
        m = IDRE.search(get(f"https://www.taobao.com/list/item/{t}.htm"))
        if m:
            www_ids.append(m.group(1) or m.group(2))
        time.sleep(1.4)
    if len(www_ids) >= 20:
        break
print("www numeric ids resolved:", len(www_ids), www_ids[:10])
inter = set(world_ids) & set(www_ids)
print(f"\nOVERLAP: {len(inter)} of {len(world_ids)} world ids also appear on www "
      f"-> {'world = DUPLICATES (different script, same products)' if len(inter) >= len(world_ids)/2 else 'world adds REAL new products'}")
