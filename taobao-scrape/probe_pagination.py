"""Probe Taobao's anonymous list route for a working pagination parameter.

Compares the item-token set of each variant against the page-1 baseline.
Usage: python probe_pagination.py <keyword>
"""
import io
import re
import sys
import time
import urllib.parse
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
      "Referer": "https://www.taobao.com/", "Accept-Language": "zh-CN,zh;q=0.9"}
TOKEN_RE = re.compile(r'/list/item/([A-Za-z0-9=+/]{20,})\.htm')

kw = sys.argv[1]
base = f"https://www.taobao.com/list/product/{urllib.parse.quote(kw)}.htm"

variants = ["", "?page=2", "?page=3", "?s=20", "?s=40", "?page=2&s=20",
            "?sort=sales-des", "?style=list", "?page=2&sort=sales-des",
            "?begin=&page=2", "?pageNo=2", "?offset=20"]

baseline = None
for v in variants:
    url = base + v
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40)
        html = r.read().decode("utf-8", "replace")
        final = r.geturl()
    except Exception as e:
        print(f"{v or '(p1)':<26} FETCH FAIL {type(e).__name__}")
        time.sleep(3)
        continue
    toks = list(dict.fromkeys(TOKEN_RE.findall(html)))
    redirected = "world.taobao.com" in final or "taglist-404" in final
    if baseline is None:
        baseline = set(toks)
        note = f"BASELINE {len(toks)} items" + (f" | 共找到 {re.search('共找到([0-9万]+)件', html).group(1)}" if re.search('共找到([0-9万]+)件', html) else "")
    else:
        new = len(set(toks) - baseline)
        note = f"{len(toks)} items, {new} NEW vs p1" + (" | REDIRECTED" if redirected else "")
    print(f"{v or '(p1)':<26} http={r.status} {note}")
    baseline = baseline | set(toks) if v else baseline
    time.sleep(4)
