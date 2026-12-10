"""Cluster builder: sweep near-synonym terms x sort windows, curate, stop at target.

Usage: python cluster_build.py <main-keyword> <target-count> <type> <term1,term2,...>
Types: pendant (单头吊灯 family) | floorlamp
Writes pool_all.jsonl / pool_keep.jsonl (suffixed by a slug of the main keyword).
"""
import io
import json
import re
import sys
import time
import unicodedata

sys.path.insert(0, r"C:\Users\HC Development\taobao-scrape")
from list_cards import fetch_cards  # noqa: E402

MAIN, TARGET, TYPE = sys.argv[1], int(sys.argv[2]), sys.argv[3]
TERMS = sys.argv[4].split(",")
SORTS = ["", "credit-des", "price-asc", "price-des"]
slug = re.sub(r"[^\w\u4e00-\u9fff-]", "_", MAIN)[:40]
ALLF, KEEP = f"pool_all_{slug}.jsonl", f"pool_keep_{slug}.jsonl"

RULES = {
    "pendant": {
        "must": re.compile(r"吊灯|吊线灯|小吊灯|吊灯具|单头灯"),
        "bad": re.compile(r"吸顶|风扇|吊扇|台灯|壁灯|落地|灯罩|灯泡|替换|配件|灯头线|线材|底座|遥控支架"),
        "multi": re.compile(r"多头|三头|四头|五头|六头|八头|组合|排灯|长条|一串|吊灯组合"),
        "single_ok": re.compile(r"单头|单个|一颗|一盏|床头小吊|迷你|单线|一根"),
        "min_price": 15.0,
        "max_price": 30000.0,
    },
    "floorlamp": {
        "must": re.compile(r"落地|钓鱼灯|立灯|机械臂|摇臂"),
        "bad": re.compile(r"吸顶|风扇|吊扇|灯罩|灯泡|光源|替换|配件|灯头|底座"),
        "multi": None,
        "single_ok": None,
        "min_price": 15.0,
        "max_price": 30000.0,
    },
}
R = RULES[TYPE]


def price_of(c):
    try:
        return float(str(c.get("price") or "0").replace(",", ""))
    except ValueError:
        return 0.0


def judge(c):
    t = c["title"]
    if not R["must"].search(t):
        return "not a pendant light"
    b = R["bad"].search(t)
    if b:
        return f"other fixture/part term: {b.group(0)}"
    p = price_of(c)
    if p < R["min_price"]:
        return f"placeholder price Y{c.get('price')}"
    if p > R["max_price"]:
        return f"anchor price Y{c.get('price')}"
    if R["multi"] and R["multi"].search(t) and not (R["single_ok"] and R["single_ok"].search(t)):
        m = R["multi"].search(t).group(0)
        return f"multi-head ({m}), keyword asks for single-head"
    return None


pool, dropped = {}, []
for kw in TERMS:
    added = 0
    for s in SORTS:
        try:
            rows, _ = fetch_cards(kw, f"sort={s}" if s else "")
        except Exception as e:
            print(f"{kw}/{s or 'default'}: ERR {type(e).__name__}", flush=True)
            time.sleep(6)
            continue
        for c in rows:
            c["src_term"] = kw
            c["sort"] = s or "default"
            if c["url"] not in pool:
                pool[c["url"]] = c
                added += 1
        print(f"{kw:<16} {s or 'default':<11} cards={len(rows):>2} new={added:>2} pool={len(pool)}", flush=True)
        added = 0
        time.sleep(2.2)
    keep_now = sum(1 for c in pool.values() if not judge(c))
    print(f"  >> pool={len(pool)} curated-so-far={keep_now} (target {TARGET})", flush=True)
    if keep_now >= TARGET * 1.15:
        print("  target headroom reached, stopping cluster expansion", flush=True)
        break

keep = [c for c in pool.values() if not judge(c)]
dropped = [(c, judge(c)) for c in pool.values() if judge(c)]

with io.open(ALLF, "w", encoding="utf-8") as f:
    for c in pool.values():
        f.write(json.dumps(c, ensure_ascii=False) + "\n")
with io.open(KEEP, "w", encoding="utf-8") as f:
    for c in keep:
        c["kw"] = MAIN
        f.write(json.dumps(c, ensure_ascii=False) + "\n")

lit = sum(1 for c in keep if MAIN in c["title"] or TYPE == "floorlamp")
print(f"\nPOOL {len(pool)} | KEEP {len(keep)} | DROP {len(dropped)} | target {TARGET}")
print("drop reasons:")
from collections import Counter
print("   ", dict(Counter(w.split(":")[0].split(",")[0] for _, w in dropped)))
print("\nDROPPED sample (up to 25):")
for c, why in dropped[:25]:
    print(f'   [{why}] Y{c.get("price")} {c["title"][:44]}')
print(f"literal-keyword-in-title: {lit}/{len(keep)}")
