"""Curate the stone single-head pendant pool for keyword 石材单头吊灯.

The literal phrase is not indexed, so the pool comes from the published stone-material synonyms
(云石/大理石/洞石/天然石). Rules mirror the pendant type: must be a pendant, must be single-head
(with the variant escape hatch), stone material present, no fixture-class noise, no digital assets,
no deposit/anchor prices.
"""
import io
import json
import re
from collections import Counter

D = r"C:\Users\HC Development\taobao-scrape"
PENDANT = re.compile(r"吊灯|吊线灯|小吊灯|长线灯|床头灯|餐吊|单头|单线")
STONE = re.compile(r"云石|大理石|洞石|天然石|石材|石纹|玉石|岩石|水磨石|石灰石|石质|奢晶石|透光石")
SINGLE = re.compile(r"单头|单线|一盏|单个|迷你|小吊灯|床头|单杆|一只")
MULTI = re.compile(r"[两三四五六七八九十2-9]\s*头|多头|三头|两头|四头|五头|六头")
BADFIX = re.compile(r"吸顶|风扇|吊扇|灯带|筒灯|射灯|轨道灯|磁吸灯|面板灯|平板灯|天花灯|壁灯|落地|立灯|(?<!吧)台灯|台灯|吊灯风扇")
DIGITAL = re.compile(r"3D模型|SU模型|C4D|blender|3dmax|3Dmax|Maya|fbx|obj模型|草图大师|模型文件|渲染")
DEPOSIT = re.compile(r"定金|订金|预付|差价|补差|仅售|配件|配件售|替换|外壳|灯罩壳|工程|工程款|定制|开模")
SHADE_ONLY = re.compile(r"灯罩|罩子")
LAMBODY = re.compile(r"灯|吊灯|灯具")
SPAM = re.compile(r"剩\d+小时|倒计时|清仓|秒杀专场")
CTRL = re.compile(r"[\x00-\x1f\ufffe\ufffd]")

pool = [json.loads(l) for l in io.open(D + r"\pool_stone_raw.jsonl", encoding="utf-8")]
print(f"pool: {len(pool)}")

keep, drops = [], Counter()
seen_title_pic = set()
for r in pool:
    t = CTRL.sub("", r.get("title", ""))
    try:
        p = float(r.get("price") or 0)
    except (TypeError, ValueError):
        p = 0
    if not t:
        drops["no title"] += 1
        continue
    if p <= 0:
        drops["no price"] += 1
        continue
    if p < 10:
        drops["under ¥10 (deposits/assets)"] += 1
        continue
    if DIGITAL.search(t):
        drops["3D model / digital asset"] += 1
        continue
    if SPAM.search(t):
        drops["spam title"] += 1
        continue
    if BADFIX.search(t) and not re.search(r"吊线|小吊灯|单头", t):
        drops["other fixture class"] += 1
        continue
    if not PENDANT.search(t):
        drops["not a pendant"] += 1
        continue
    if not STONE.search(t):
        drops["no stone material word"] += 1
        continue
    if MULTI.search(t) and not SINGLE.search(t):
        drops["multi-head only"] += 1
        continue
    if DEPOSIT.search(t) and p < 60:
        drops["deposit/quote at low price"] += 1
        continue
    if SHADE_ONLY.search(t) and not LAMBODY.search(t):
        drops["shade part"] += 1
        continue
    key = (t, r.get("pic_url"))
    if key in seen_title_pic:
        drops["duplicate title+photo"] += 1
        continue
    seen_title_pic.add(key)
    r["title"] = t
    r["price_num"] = p
    r["has_single_word"] = bool(SINGLE.search(t))
    r["stone_words"] = sorted(set(STONE.findall(t)))
    r["faux_stone"] = bool(re.search(r"仿云石|仿石|树脂云石|塑料", t))
    keep.append(r)

print(f"keep {len(keep)} | dropped {sum(drops.values())}")
for k, v in drops.most_common():
    print(f"   {v:>3}  {k}")
print(f"\nsingle-head explicit: {sum(1 for r in keep if r['has_single_word'])}/{len(keep)}")
print(f"faux/imitation stone flagged: {sum(1 for r in keep if r['faux_stone'])}")
cnt = Counter(w for r in keep for w in r["stone_words"])
print("stone material mentions:", dict(cnt.most_common(8)))
ps = sorted(r["price_num"] for r in keep)
print(f"prices ¥{ps[0]:,.0f}-{ps[-1]:,.0f} p25 ¥{ps[len(ps)//4]:,.0f} median ¥{ps[len(ps)//2]:,.0f} "
      f"p75 ¥{ps[len(ps)*3//4]:,.0f}")
print(f"shops: {len({r['shop_id'] for r in keep if r['shop_id']})} distinct")
json.dump(keep, io.open(D + r"\stone_keep.jsonl", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("wrote stone_keep.jsonl")
print("\n--- sample drops (verify no false positives) ---")
for r in pool[:400]:
    t = CTRL.sub("", r.get("title", ""))
    if not STONE.search(t) and PENDANT.search(t):
        print("   NO-STONE:", t[:64], "¥", r.get("price"))
