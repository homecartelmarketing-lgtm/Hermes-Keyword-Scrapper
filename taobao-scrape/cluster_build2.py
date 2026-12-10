"""Cluster builder v2: rule-set per product type, corrects the traps measured earlier.

Usage: python cluster_build2.py <main-keyword> <target-count> <type> <term1,term2,...>
Types: pendant (single-head required) | vintagependant (any head count, vintage styled)
      | floorlamp
Writes pool_all_<slug>.jsonl / pool_keep_<slug>.jsonl, capped at target*1.15, prioritised by
term relevance then sort window, and (for single-head keywords) explicit 单头 titles first.
Traps encoded: 台灯 also matches inside 吧台灯 (use (?<!吧)); 灯罩 describes real lamps (only
parts count); multi-head titles often still sell a single-head variant.
"""
import io
import json
import re
import sys
import time
from collections import Counter

sys.path.insert(0, r"C:\Users\HC Development\taobao-scrape")
from list_cards import fetch_cards  # noqa: E402

MAIN, TARGET, TYPE = sys.argv[1], int(sys.argv[2]), sys.argv[3]
TERMS = sys.argv[4].split(",")
# optional 5th arg: extra style tokens that count as "in keyword style" even when they aren't in the
# generic vintage vocabulary (e.g. 丹麦 for 丹麦中古吊灯 -- origin IS the style claim there)
EXTRA_STYLE = re.compile(sys.argv[5]) if len(sys.argv) > 5 and sys.argv[5] != "-" else None
SORTS = ["", "credit-des", "price-des", "price-asc"]
slug = re.sub(r"[^\w\u4e00-\u9fff-]", "_", MAIN)[:40]
CAP = int(TARGET * 1.15)

PENDANT = re.compile(r"吊灯|吊线灯|小吊灯|吊灯具")
FLOOR = re.compile(r"落地|钓鱼灯|立灯|机械臂|摇臂")
NOT_PENDANT = re.compile(r"吸顶|风扇|吊扇|灯带|筒灯|射灯|轨道灯")
PARTS = re.compile(r"替换|外壳|配件|改装|仅售|只卖|灯罩壳")
VINTAGE = re.compile(r"中古|复古|侘寂|怀旧|老钱|南洋|胡桃|黑胡桃|法式|美式|宋氏|包豪斯|in vintage|Vintage|老上海")
MULTI = re.compile(r"多头|三头|四头|五头|六头|八头|组合|长条|排灯|一串")
SINGLE = re.compile(r"单头|单个|一颗|单盏|一盏|迷你|小吊灯|床头小吊|长线|单线")
SPAM = re.compile(r"剩\s*\d+\s*小时|清仓|尾货|瑕疵")
MINP, MAXP = 15.0, 30000.0
PRIO_SORT = {"default": 0, "credit-des": 1, "price-des": 2, "price-asc": 3}
EXPL = re.compile(r"单头|单个|一颗|单盏|单线|小吊灯|迷你")


def price_of(c):
    try:
        return float(str(c.get("price") or "0").replace(",", ""))
    except ValueError:
        return 0.0


def judge(c):
    t = c["title"]
    body = FLOOR if TYPE == "floorlamp" else PENDANT
    if not body.search(t):
        return "no pendant/floor-lamp term"
    if TYPE in ("pendant", "vintagependant") and not (VINTAGE.search(t) or (EXTRA_STYLE and EXTRA_STYLE.search(t))):
        return "not mid-century/vintage styled"
    h = NOT_PENDANT.search(t)
    if h:
        return f"non-pendant fixture: {h.group(0)}"
    if PARTS.search(t):
        return "part/accessory listing"
    if TYPE == "pendant" and MULTI.search(t) and not SINGLE.search(t):
        return f"multi-head only ({MULTI.search(t).group(0)})"
    if SPAM.search(t):
        return f"spam title ({SPAM.search(t).group(0)})"
    p = price_of(c)
    if p < MINP:
        return f"placeholder price Y{c.get('price')}"
    if p > MAXP:
        return f"anchor price Y{c.get('price')}"
    return None


pool = {}
curated_count = 0
for i, kw in enumerate(TERMS):
    stop = False
    for s in SORTS:
        try:
            rows, _ = fetch_cards(kw, f"sort={s}" if s else "")
        except Exception as e:
            print(f"{kw}/{s or 'default'}: ERR {type(e).__name__}", flush=True)
            time.sleep(6)
            continue
        if not rows:
            print(f"{kw:<16} {s or 'default':<11} NO PAGE (term not published)", flush=True)
        for c in rows:
            if c["url"] not in pool:
                c["src_term"] = kw
                c["term_prio"] = i
                c["sort_prio"] = PRIO_SORT.get(s or "default", 9)
                pool[c["url"]] = c
        curated_count = sum(1 for c in pool.values() if not judge(c))
        print(f"{kw:<16} {s or 'default':<11} cards={len(rows):>2} pool={len(pool):>3} curated={curated_count:>3}", flush=True)
        if curated_count >= CAP:
            stop = True
            break
        time.sleep(2.2)
    if stop:
        print(f"headroom {CAP} reached; stopping cluster expansion", flush=True)
        break

keep = sorted((c for c in pool.values() if not judge(c)),
              key=lambda c: (c["term_prio"], c["sort_prio"],
                             0 if (TYPE == "pendant" and EXPL.search(c["title"])) else 1))
drop = [c for c in pool.values() if judge(c)]

with io.open(f"pool_all_{slug}.jsonl", "w", encoding="utf-8") as f:
    for c in pool.values():
        f.write(json.dumps(c, ensure_ascii=False) + "\n")
with io.open(f"pool_keep_{slug}.jsonl", "w", encoding="utf-8") as f:
    for c in keep[:CAP]:
        c["kw"] = MAIN
        f.write(json.dumps(c, ensure_ascii=False) + "\n")

print(f"\nPOOL {len(pool)} | CURATED {len(keep)} | SELECTED {min(len(keep), CAP)} | DROPPED {len(drop)} | target {TARGET}")
print("drop reasons:", dict(Counter([judge(c).split(":")[0].split("(")[0] for c in drop])))
print("\nkept head:")
for c in keep[:6]:
    print("   Y" + str(c["price"]).rjust(7) + " [" + str(c["src_term"]) + "] " + c["title"][:48])
print("\ndropped head:")
for c in drop[:14]:
    print("   [" + judge(c) + "] Y" + str(c.get("price")) + " " + c["title"][:44])
terms_used = sorted({c["src_term"] for c in keep[:CAP]})
print(f"\nterms contributing: {len(terms_used)} -> {terms_used}")
