"""Round 2 depth measurement: sort x page x style on www, plus the world.taobao.com host.

Dedupes by product TITLE (stable across hosts/sorts) instead of the encrypted /list/item/ token,
so a re-encoded token for the same product cannot inflate the count.
"""
import re
import time
import urllib.parse
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36",
      "Accept-Language": "zh-CN,zh;q=0.9"}
KW = "包豪斯落地灯"
TITLE = re.compile(r'class="[^"]*item-title[^"]*"[^>]*>\s*([^<]{6,120})')
CARD = re.compile(r'class="item"')


def get(url, tries=2):
    for a in range(tries):
        try:
            r = urllib.request.urlopen(urllib.request.Request(
                url, headers=dict(UA, Referer="https://www.taobao.com/")), timeout=35)
            return r.read().decode("utf-8", "replace"), r.geturl()
        except Exception as e:
            if a == tries - 1:
                return f"__ERR__{type(e).__name__}", url
            time.sleep(5)


def titles(html):
    return {t.strip() for t in TITLE.findall(html)} if not html.startswith("__ERR__") else set()


sorts = ["", "sales-des", "credit-des", "price-asc", "price-des"]
seen, rows = set(), []

# --- www.taobao.com: sort x page x style ---
for s in sorts:
    for page in (1, 2, 3):
        for style in ("grid", "list"):
            q = []
            if s:
                q.append("sort=" + s)
            if page > 1:
                q.append(f"page={page}")
            q.append("style=" + style)
            url = (f"https://www.taobao.com/list/product/{urllib.parse.quote(KW)}.htm?" + "&".join(q))
            h, final = get(url)
            t = titles(h)
            ncards = len(CARD.findall(h)) if not h.startswith("__ERR__") else 0
            new = len(t - seen)
            seen |= t
            tag = f"www {s or 'default':>11} p{page} {style:<4}"
            rows.append((tag, len(t), new))
            print(f"{tag} titles={len(t):>2} cards={ncards:>2} new={new:>2} cum={len(seen):>3}"
                  + ("  [REDIRECT]" if "taglist-404" in final or "world.taobao" in final else ""), flush=True)
            time.sleep(2.2)

# --- world.taobao.com host ---
for s in sorts[:5]:
    url = (f"https://world.taobao.com/product/{urllib.parse.quote(KW)}.htm"
           + (f"?sort={s}" if s else ""))
    h, final = get(url)
    t = titles(h)
    new = len(t - seen)
    seen |= t
    print(f"world {s or 'default':>11}      titles={len(t):>2} new={new:>2} cum={len(seen):>3}"
          + ("  [REDIRECT]" if "taglist-404" in final else ""), flush=True)
    time.sleep(2.2)

print(f"\nTOTAL unique products reachable for {KW!r}: {len(seen)}")
