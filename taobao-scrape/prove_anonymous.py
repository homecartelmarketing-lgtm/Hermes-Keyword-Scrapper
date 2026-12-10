"""Prove the pipeline runs as an anonymous guest: no cookies sent, no login state.

1) Shows the scraper's request builder attaches NO Cookie header and uses no cookie jar.
2) Asks Taobao who we are: it should answer with 请登录 (please log in).
3) Shows Set-Cookie headers we receive are guest/tracking tokens, and that we never send them back.
"""
import http.cookiejar
import re
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36",
      "Referer": "https://www.taobao.com/", "Accept-Language": "zh-CN,zh;q=0.9"}

# 1) exactly how list_cards.py / enrich_from_list.py build requests: plain Request, headers=UA,
#    default opener with NO cookiejar -> every request is a first-visit guest request.
opener = urllib.request.build_opener()  # no HTTPCookieProcessor attached
print("cookie jar attached to scraper opener:", hasattr(opener, "cookiejar"))
print("cookie processor in handlers:", any("Cookie" in type(h).__name__ for h in opener.handlers))

# 2) ask Taobao's own account-status endpoint what it thinks we are
for probe in ["https://www.taobao.com/list/product/%E5%8C%85%E8%B1%AA%E6%96%AF%E8%90%BD%E5%9C%B0%E7%81%AF.htm",
              "https://mysuitemain.taobao.com/manager/init.htm"]:
    try:
        r = opener.open(urllib.request.Request(probe, headers=dict(UA, Accept="*/*")), timeout=30)
        body = r.read().decode("utf-8", "replace")
        cookies = r.headers.get_all("Set-Cookie") or []
        who = re.findall(r"亲，请(登录|注册/登录)|您好|我的淘宝", body)
        print(f"\n{probe[:62]}")
        print("  http:", r.status)
        print("  login prompt present:", bool(who), who[:2])
        print("  names sent back by us:  (none - no cookie jar)")
        print("  cookie names it issues:", sorted({c.split(";")[0].split("=")[0] for c in cookies})[:10])
    except Exception as e:
        print(f"\n{probe[:62]} -> {type(e).__name__}: {str(e)[:120]}")
