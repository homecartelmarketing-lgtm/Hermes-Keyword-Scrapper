"""Raw band-sweep collector: exactly CAP unique item IDs, no curation, no dedupe.

Usage: python collect_raw.py <keyword> <translation> <term1> [term2 ...]     env CAP (default 300)

Honours "raw" while keeping the schema valid: price is stringified (the payload returns numbers),
num_iid uniqueness is inherent to the payload rather than a dedupe choice, and a profile of what the
unfiltered file contains is printed so "raw" is a measured state, not an unexamined one.
"""
import json
import os
import re
import sys
import time
import uuid
from collections import Counter
import proxy_config  # noqa: F401  -- direct by default; opt-in HTTP proxy + www->world fallback

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

D = proxy_config.resolve_base_dir(__file__)
KW, TR = sys.argv[1], sys.argv[2]
TERMS = sys.argv[3:]
CAP = int(os.environ.get("CAP", "300"))
MAX_CONSEC_PUNISH = int(os.environ.get("MAX_CONSEC_PUNISH", "3"))
UA = dict(proxy_config.DEFAULT_UA)
DEC = json.JSONDecoder()
CTRL = re.compile(r"[\x00-\x1f\ufffe\ufffd]")
BANDS = [
    (10, 20), (20, 30), (30, 40), (40, 50), (50, 60), (60, 70), (70, 80), (80, 90), (90, 100),
    (100, 150), (150, 200), (200, 300), (300, 400), (400, 500), (500, 800), (800, 1200),
    (1200, 1800), (1800, 3000), (3000, 5000), (5000, 10000),
]
SORTS = ["price-asc", "price-des"]


def sval(v):
    if v is None:
        return ""
    return f"{v:g}" if isinstance(v, float) else str(v)


def safe_float(s):
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


pool = {}
reqs = 0
consec_punish = 0
aborted_punish = False
host_used = "www"

for kw in TERMS:
    if len(pool) >= CAP or aborted_punish:
        break
    for lo, hi in BANDS:
        if len(pool) >= CAP or aborted_punish:
            break
        for srt in SORTS:
            if len(pool) >= CAP or aborted_punish:
                break
            qs = f"sort={srt}&priceRange={lo}-{hi}"
            try:
                h, final_url, host_used, punished = proxy_config.fetch_list_page(
                    kw, qs=qs, headers=UA, timeout=35
                )
            except Exception as e:
                print(f"  {kw} {lo}-{hi} {srt}: ERR {type(e).__name__}: {e}", flush=True)
                time.sleep(4)
                continue
            reqs += 1
            if punished:
                consec_punish += 1
                print(
                    f"  {kw} {lo}-{hi} {srt}: PUNISH ({consec_punish}/{MAX_CONSEC_PUNISH}) -> cooling 40s",
                    flush=True,
                )
                if consec_punish >= MAX_CONSEC_PUNISH:
                    print("  ABORT: hit consecutive punish wall on all hosts — ending pass.", flush=True)
                    aborted_punish = True
                    break
                time.sleep(40)
                continue
            consec_punish = 0
            cards = []
            for m in re.finditer(r'\{"areaLimit"', h):
                try:
                    o, _ = DEC.raw_decode(h[m.start():])
                    if isinstance(o, dict) and o.get("itemId"):
                        cards.append(o)
                except Exception:
                    continue
            new = 0
            for c in cards:
                if len(pool) >= CAP:
                    break
                iid = str(c["itemId"])
                if iid in pool:
                    continue
                pool[iid] = {
                    "num_iid": iid,
                    "title": CTRL.sub("", c.get("itemName", "")),
                    "price": sval(
                        c.get("discntPriceYuan")
                        if c.get("discntPriceYuan") is not None
                        else c.get("priceYuanDouble")
                    ),
                    "pic_url": c.get("picUrlFull") or c.get("picUrl"),
                    "shop_name": CTRL.sub("", c.get("shopName") or ""),
                    "shop_id": c.get("shopId"),
                    "detail_url": f"https://item.taobao.com/item.htm?id={iid}",
                    "shop_url": f"https://www.taobao.com/list/dianpu/{c.get('shopId')}.htm"
                    if c.get("shopId")
                    else None,
                    "band": f"{lo}-{hi}",
                    "sort": srt,
                    "src_term": kw,
                }
                new += 1
            print(
                f"  {kw} {lo:>5}-{hi:<5} {srt:<9} cards={len(cards):>2} new={new:>2} total={len(pool):>3} [{host_used}]",
                flush=True,
            )
            if len(pool) < CAP:
                time.sleep(3.5)

items = list(pool.values())[:CAP]
if not items:
    print(f"\ncollected 0 in {reqs} requests | skipped file write to preserve any existing data", flush=True)
    print(proxy_config.format_bandwidth_summary(), flush=True)
    sys.exit(2 if aborted_punish else 1)

entry = {
    "id": uuid.uuid4().hex[:12],
    "query": KW,
    "items": [
        {
            k: i[k]
            for k in (
                "num_iid",
                "title",
                "pic_url",
                "price",
                "detail_url",
                "shop_name",
                "shop_id",
                "shop_url",
                "src_term",
            )
        }
        for i in items
    ],
    "timestamp": time.time(),
    "translation": TR,
}
# OUT lets a raw run avoid clobbering an existing curated file for the same keyword.
OUT = os.environ.get("OUT", KW + ".json")
out_json = OUT if os.path.isabs(OUT) else os.path.join(D, OUT)
with open(out_json, "w", encoding="utf-8") as f:
    json.dump([entry], f, ensure_ascii=False, indent=2)
stem = re.sub(r"[^A-Za-z0-9]+", "_", KW).strip("_").lower() or "raw"
out_raw = os.path.join(D, f"{stem}_raw.jsonl")
with open(out_raw, "w", encoding="utf-8") as f:
    json.dump(items, f, ensure_ascii=False, indent=1)

print(
    f"\ncollected {len(items)} in {reqs} requests [{host_used}] | "
    f"{len({i['shop_id'] for i in items if i['shop_id']})} distinct shops"
)
print(proxy_config.format_bandwidth_summary())
print(
    "by term:",
    json.dumps(
        {t: sum(1 for i in items if i["src_term"] == t) for t in sorted({i["src_term"] for i in items})},
        ensure_ascii=False,
    ),
)
ps = sorted(p for p in (safe_float(i["price"]) for i in items) if p is not None)
if ps:
    print(
        f"prices ¥{ps[0]:,.2f}-{ps[-1]:,.0f} median ¥{ps[len(ps)//2]:,.0f} | "
        f"missing price {sum(1 for i in items if not i['price'])}"
    )
else:
    print(f"prices n/a | missing price {sum(1 for i in items if not i['price'])}")
print(
    f"missing shop_name {sum(1 for i in items if not i['shop_name'])} | "
    f"missing pic_url {sum(1 for i in items if not i['pic_url'])}"
)

# profile of the unfiltered file
mat = re.compile(os.environ.get("MAT") or re.sub(r"单头|單頭|吊灯|吊燈|壁灯|壁燈|小吊灯|小吊燈|床头灯|床頭燈|灯$|燈$", "", TERMS[0]) or TERMS[0])
SINGLE = re.compile(r"单头|單頭|单线|單線|一盏|一盞|迷你|小吊灯|小吊燈|床头|牀頭|床頭|单杆|單桿")
MULTI = re.compile(r"双头|雙頭|两头|兩頭|三头|三頭|四头|四頭|五头|五頭|六头|六頭|多头|多頭|[2-9]\s*[头頭]")
PARTS = re.compile(
    r"灯头|燈頭|灯座|燈座|灯口|燈口|三通|螺口|灯泡|燈泡|灯芯|燈芯|玉米灯|玉米燈|"
    r"维修专用|維修專用|配件|吸顶盘|吸頂盤|底座|灯杯|燈杯|E27|E40|G9|G4|110V|220V"
)
DEP = re.compile(r"定金|订金|訂金|差价|差價|补差|補差|仅售|僅售|定制|定製|工程款|开模|開模|询价|詢價")
SPAM = re.compile(r"[剩餘]\d+[小时小時]|倒计时|倒計時|清仓|清倉|秒杀|秒殺")
DIG = re.compile(r"3D模型|SU模型|C4D|blender|3dmax|Maya|草图大师|草圖大師")
dup = sum(v - 1 for v in Counter((i["title"], i["pic_url"]) for i in items).values() if v > 1)
per_shop = Counter(i["shop_id"] for i in items if i["shop_id"])
print("\n--- RAW PROFILE (nothing removed) ---")
print(f"  titles with material word ({mat.pattern}): {sum(1 for i in items if mat.search(i['title']))}/{len(items)}")
print(f"  single-head marker: {sum(1 for i in items if SINGLE.search(i['title']))}/{len(items)}")
print(
    f"  multi-head titles: {sum(1 for i in items if MULTI.search(i['title']))} | parts/bulbs: "
    f"{sum(1 for i in items if PARTS.search(i['title']))} | deposit language: "
    f"{sum(1 for i in items if DEP.search(i['title']))} | spam: {sum(1 for i in items if SPAM.search(i['title']))} | "
    f"3D models: {sum(1 for i in items if DIG.search(i['title']))}"
)
print(
    f"  identical title+photo rows kept: {dup} | max listings from one shop: "
    f"{max(per_shop.values()) if per_shop else 0}"
)
print(
    f"  under ¥20: {sum(1 for p in ps if p < 20)} | over ¥1000: "
    f"{sum(1 for p in ps if p > 1000)}"
)
