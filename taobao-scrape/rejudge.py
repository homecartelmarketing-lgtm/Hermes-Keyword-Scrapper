"""Re-curate the saved pool with corrected pendant rules (no re-fetching).

Fixes over the first pass:
- 台灯 no longer matches inside 吧台灯 (bar-counter pendant) -> negative lookbehind
- 灯罩 only disqualifies shade-only parts (with 替换/外壳/配件), not lamps describing their shade
- fixture exclusions limited to things that cannot be a pendant at all
Prioritises the user's exact term and the better-relevance sort windows, caps the pool to enrich.
"""
import io
import json
import re
from collections import Counter

MAIN = "中古风单头吊灯"
CAP = 230
rows = [json.loads(l) for l in io.open(f"pool_all_{MAIN}.jsonl", encoding="utf-8")]

PENDANT = re.compile(r"吊灯|吊线灯|小吊灯|吊灯具")
HARD_BAD = re.compile(r"吸顶|风扇|吊扇|灯带|筒灯|射灯|轨道灯|落地灯架|台灯座|替换|外壳|配件|改装|仅售|灯泡$")
SOFT_BAD = re.compile(r"(?<!吧)台灯")
PART = re.compile(r"灯罩|灯壳")
PARTISH = re.compile(r"替换|外壳|配件|仅|只卖|定制")
MULTI = re.compile(r"多头|三头|四头|五头|六头|八头|组合|长条|排灯|一字|三盏")
SINGLE = re.compile(r"单头|单个|一颗|一盏|迷你|床头小吊|长线|单线|单盏")
VINTAGE = re.compile(r"中古|复古|侘寂|怀旧|老物件|包豪斯|法式|日式|美式|原木|胡桃|设计师")


def price_of(c):
    try:
        return float(str(c.get("price") or "0").replace(",", ""))
    except ValueError:
        return 0.0


def judge(c):
    t = c["title"]
    if not PENDANT.search(t):
        return "no pendant term"
    h = HARD_BAD.search(t)
    if h:
        return f"part/non-pendant term: {h.group(0)}"
    if PART.search(t) and (PARTISH.search(t) or not re.search(r"吊灯|小吊灯", t)):
        return "shade-only part"
    if SOFT_BAD.search(t) and not re.search(r"小吊灯|吊灯", t):
        return "table lamp"
    if MULTI.search(t) and not SINGLE.search(t):
        return f"multi-head only ({MULTI.search(t).group(0)})"
    if not VINTAGE.search(t):
        return "not vintage/mid-century styled"
    p = price_of(c)
    if p < 15:
        return f"placeholder price Y{c.get('price')}"
    if p > 30000:
        return f"anchor price Y{c.get('price')}"
    return None


scored = []
prio_term = {MAIN: 0}
for i, t in enumerate(["中古风单头吊灯", "中古单头吊线灯", "复古单头小吊灯", "侘寂单头吊灯",
                       "中古风床头吊灯", "设计师单头吊灯", "中古玻璃单头吊灯"]):
    prio_term.setdefault(t, i)
prio_sort = {"default": 0, "credit-des": 1, "price-des": 2, "price-asc": 3}
EXPLICIT = re.compile(r"单头|单个|一颗|单盏|单线|一根线")
for c in rows:
    c["reason"] = judge(c)
    c["explicit_single"] = 0 if EXPLICIT.search(c["title"]) else 1
    scored.append((c["explicit_single"], prio_term.get(c.get("src_term"), 9),
                   prio_sort.get(c.get("sort"), 9), c))

ordered = sorted(scored, key=lambda x: x[:3])
keep = [x[3] for x in ordered if x[3]["reason"] is None]
drop = [x[3] for x in ordered if x[3]["reason"]]
kept = keep[:CAP]
deferred = keep[CAP:]

with io.open(f"pool_keep2_{MAIN}.jsonl", "w", encoding="utf-8") as f:
    for c in kept:
        c["kw"] = MAIN
        f.write(json.dumps(c, ensure_ascii=False) + "\n")

print(f"pool {len(rows)} | curated {len(keep)} | kept now {len(kept)} | deferred {len(deferred)} | dropped {len(drop)}")
print("drop reasons:", dict(Counter([d["reason"].split(":")[0] for d in drop])))
print("\nnewly-kept spot check (would have been false-dropped before):")
for c in keep[:8]:
    line = "   Y" + str(c["price"]).rjust(6) + " [" + str(c["src_term"]) + " - " + str(c["sort"]) + "] " + c["title"][:46]
    print(line)
print("\nstill-dropped sample:")
for c in drop[:8]:
    print("   [" + str(c["reason"]) + "] Y" + str(c.get("price")) + " " + c["title"][:44])
morph = sum(1 for c in kept if re.search(r"单头", c["title"]) and re.search(r"吊灯|吊线灯", c["title"])
            and VINTAGE.search(c["title"]))
print(f"\nkept titles containing 单头 + 吊灯 + vintage style: {morph}/{len(kept)}")
