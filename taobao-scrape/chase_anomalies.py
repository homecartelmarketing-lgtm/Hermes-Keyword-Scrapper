import io
import json
import re
import urllib.request

D = r"C:\Users\HC Development\taobao-scrape"
raw = io.open(D + r"\包豪斯落地灯.json", encoding="utf-8").read()
print("=== where do the backslash-u sequences appear? ===")
for m in list(re.finditer(r"\\u[0-9a-fA-F]{4}", raw))[:12]:
    s = max(0, m.start() - 70)
    print("   ...", raw[s:m.end() + 30].replace("\n", " ")[-105:])

data = json.load(io.open(D + r"\包豪斯落地灯.json", encoding="utf-8"))
items = data[0]["items"]
by_img = {}
for it in items:
    by_img.setdefault(it["pic_url"], []).append(it)
dup = {u: v for u, v in by_img.items() if len(v) > 1}
print(f"\n=== shared image URLs: {len(dup)} groups ===")
for u, v in list(dup.items())[:4]:
    print("  ", u[-56:])
    for it in v:
        print(f'      {it["num_iid"]} Y{it["price"]:>7} {it["title"][:40]}')

UA = {"User-Agent": "Mozilla/5.0", "Referer": "https://www.taobao.com/"}
sizes = []
for u in list(dup)[:3]:
    b = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=20).read()
    sizes.append((len(b), u[-40:]))
print("\nshared-URL byte sizes:", sizes)
