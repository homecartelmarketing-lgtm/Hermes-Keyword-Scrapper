import io
import json
import re
import urllib.parse
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
      "Referer": "https://www.taobao.com/",
      "Accept-Language": "zh-CN,zh;q=0.9"}

kw = "金属枝形吊灯"
url = "https://www.taobao.com/list/product/" + urllib.parse.quote(kw) + ".htm"
print("GET", url)
try:
    r = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30)
    html = r.read().decode("utf-8", "replace")
    print("HTTP", r.status, "final", r.geturl()[:90], "| bytes", len(html))
except Exception as e:
    print("FAILED", type(e).__name__, e)
    raise SystemExit

print("punish/captcha:", bool(re.search(r"punish|x5sec|_____tmd_|安全验证", html)))
print("has goods-list-grid:", "goods-list-grid" in html)
print("a.item count:", len(re.findall(r'class="item"', html)))
print("list/item tokens:", len(set(re.findall(r'/list/item/([A-Za-z0-9=+/]+)\.htm', html))))
print("ICE blob:", "__ICE_APP_CONTEXT__" in html)
t = re.search(r"<title>(.*?)</title>", html)
print("title:", t.group(1)[:80] if t else None)
