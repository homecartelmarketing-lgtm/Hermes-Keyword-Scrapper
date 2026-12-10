"""Post-collection quality check: parts rows, price tail, and shop-link resolution.

Usage: python check_file.py "<keyword>.json" [n_links]
Written as a file on purpose — the same logic passed through `python -c` loses its nested quotes.
"""
import json
import os
import random
import re
import sys
import time
import urllib.request
import proxy_config  # noqa: F401  -- direct by default; opt-in HTTP proxy

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

D = proxy_config.resolve_base_dir(__file__)
path_arg = sys.argv[1]
full_path = path_arg if os.path.isabs(path_arg) else os.path.join(D, path_arg)
n_links = int(sys.argv[2]) if len(sys.argv) > 2 else 8

with open(full_path, encoding="utf-8") as f:
    items = json.load(f)[0]["items"]

PARTS = re.compile(
    r"灯头|燈頭|灯座|燈座|灯口|燈口|三通|螺口|灯泡|燈泡|灯芯|燈芯|玉米灯|玉米燈|"
    r"维修专用|維修專用|配件|吸顶盘|吸頂盤|底座|灯杯|燈杯|"
    r"E27|E40|G9|G4|G5|G10|B15|B22|110V|220V"
)
DEP = re.compile(r"定金|订金|訂金|差价|差價|补差|補差|仅售|僅售|定制|定製|工程款|开模|開模|询价|詢價|工程")
SPAM = re.compile(r"[剩餘]\d+[小时小時]|倒计时|倒計時|清仓|清倉|秒杀|秒殺")
DIG = re.compile(r"3D模型|SU模型|C4D|blender|3dmax|Maya|草图大师|草圖大師")


def safe_float(s):
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


parts = [i for i in items if PARTS.search(i.get("title", ""))]
print(f"{path_arg}: {len(items)} items")
if not items:
    sys.exit(0)
print(f"  parts/bulb rows: {len(parts)}")
for i in parts[:4]:
    print(f"    ¥{i.get('price', ''):<8} {i.get('title', '')[:52]}")
print(
    f"  deposit-worded: {sum(1 for i in items if DEP.search(i.get('title', '')))} | spam: "
    f"{sum(1 for i in items if SPAM.search(i.get('title', '')))} | 3D models: "
    f"{sum(1 for i in items if DIG.search(i.get('title', '')))}"
)
ps = sorted(p for p in (safe_float(i.get("price")) for i in items) if p is not None)
if ps:
    print(
        f"  prices ¥{ps[0]:,.2f}-{ps[-1]:,.0f} | under ¥20: {sum(1 for p in ps if p < 20)} | "
        f"over ¥1000: {sum(1 for p in ps if p > 1000)}"
    )
else:
    print("  prices: n/a")

UA = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Referer": "https://www.taobao.com/",
}
random.seed(181)
good = punish = dead = 0
dead_rows = []
with_shop = [it for it in items if it.get("shop_url")]
sample_size = min(n_links, len(with_shop))
for idx, it in enumerate(random.sample(with_shop, sample_size)):
    if idx > 0:
        time.sleep(4.5)
    try:
        h, final_url = proxy_config.fetch_url_direct(it["shop_url"], headers=UA, timeout=30)
        if proxy_config.is_punish_page(h, final_url):
            punish += 1
        elif 149000 < len(h) < 151000:
            dead += 1
            dead_rows.append(it.get("shop_name", ""))
        else:
            good += 1
    except Exception as e:
        dead += 1
        dead_rows.append(f"{it.get('shop_name', '')} ({type(e).__name__}: {e})")
print(f"  shop links: good={good} punish={punish} no-shop-page={dead} of {sample_size}")
if dead_rows:
    print("    dead:", dead_rows)
