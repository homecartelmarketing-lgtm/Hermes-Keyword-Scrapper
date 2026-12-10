import io
import json
import re
import urllib.request

SRC = r"C:\Users\HC Development\taobao-scrape\mpendant_items.jsonl"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36",
      "Referer": "https://www.taobao.com/", "Accept-Language": "zh-CN,zh;q=0.9"}

for line in io.open(SRC, encoding="utf-8"):
    r = json.loads(line)
    if str(r.get("price")) != "8508":
        continue
    print("checking", r["num_iid"], r["title"][:44], "list price:", r["price"], "dom price:", r.get("dom_price"))
    html = urllib.request.urlopen(urllib.request.Request(r["url"], headers=UA), timeout=25).read().decode("utf-8", "replace")
    m = re.search(r'(\d+(?:\.\d{1,2})?)\s*登录查看更多优惠', html)
    print("detail-page price token:", m.group(1) if m else None)
    for pat in (r'"price":"?([0-9.]+)', r'(\uffe5|\u00a5)\s*([0-9]+(?:\.[0-9]{1,2})?)'):
        print(" scan", pat, "->", sorted(set(re.findall(pat, html)))[:6])
    print("8508 in detail page:", "8508" in html, "| 商品不存在/已下架:", bool(re.search(r"不存在|已下架| sold out", html)))
