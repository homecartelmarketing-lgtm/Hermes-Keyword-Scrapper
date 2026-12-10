"""Rule-based curation. argv: <poolfile> <keepfile> <material-regex>  (single-head pendant type)"""
import io, json, re, sys
from collections import Counter
D = r"C:\Users\HC Development\taobao-scrape"
pool_f, keep_f, mat_re = sys.argv[1], sys.argv[2], sys.argv[3]
PENDANT = re.compile(r"吊灯|吊线灯|小吊灯|长线灯|床头吊|餐吊|单头|单线|吊杆")
MATERIAL = re.compile(mat_re)
SINGLE = re.compile(r"单头|单线|一盏|单个|迷你|小吊灯|床头|单杆|一只")
MULTI = re.compile(r"[两三四五六七八九十2-9]\s*头|多头|三头|两头|四头|五头|六头")
BADFIX = re.compile(r"吸顶|风扇|吊扇|灯带|筒灯|射灯|轨道灯|磁吸灯|面板灯|平板灯|天花灯|壁灯|落地|立灯|(?<!吧)台灯|吊灯风扇")
DIGITAL = re.compile(r"3D模型|SU模型|C4D|blender|3dmax|3Dmax|Maya|fbx|obj模型|草图大师|模型文件|渲染")
DEPOSIT = re.compile(r"定金|订金|预付|差价|补差|仅售|配件|替换|外壳|工程|工程款|定制|开模")
SPAM = re.compile(r"剩\d+小时|倒计时|清仓|秒杀专场")
# Parts/accessories: sockets, holders, cord. Real ceramic pendants never carry a bulb-base
# spec at a socket-level price, so gate on the pair (title signal + low price).
PARTS = re.compile(r"灯头|灯座|灯口|三通|螺口|插座|接线|插头|电源线|延长线|转换器|E27|E40|G5|G10|B22|灯罩壳|支架"
                    r"|灯泡|灯芯|玉米灯|维修专用|配件|光源配|直插式|吸顶盘|底座|灯杯|驱动|变压器"
                    r"|G4|G9|E11|E12|E14|E17|B15|110V|220V")
PARTS_PRICE_CEIL = 60
# A title naming a big multi-room fixture while never saying single-head is off-keyword.
BIGFIX = re.compile(r"主灯|大厅|多头|三头|四头|五头|六头")
CTRL = re.compile(r"[\x00-\x1f\ufffe\ufffd]")
pool = [json.loads(l) for l in io.open(D + "\\" + pool_f, encoding="utf-8")]
print(f"pool: {len(pool)}")
keep, drops, seen = [], Counter(), set()
for r in pool:
    t = CTRL.sub("", r.get("title",""))
    try: p = float(r.get("price") or 0)
    except Exception: p = 0
    if not t: drops["no title"] += 1; continue
    if p <= 0: drops["no price"] += 1; continue
    if p < 10: drops["under ¥10 (deposit/digital)"] += 1; continue
    if DIGITAL.search(t): drops["digital asset"] += 1; continue
    if SPAM.search(t): drops["spam title"] += 1; continue
    if BADFIX.search(t) and not re.search(r"吊线|小吊灯|单头", t): drops["other fixture class"] += 1; continue
    if not PENDANT.search(t): drops["not a pendant"] += 1; continue
    if not MATERIAL.search(t): drops[f"no material word"] += 1; continue
    if MULTI.search(t) and not SINGLE.search(t): drops["multi-head only"] += 1; continue
    if DEPOSIT.search(t) and p < 60: drops["deposit/quote at low price"] += 1; continue
    if PARTS.search(t) and p < PARTS_PRICE_CEIL: drops["parts/accessory at low price"] += 1; continue
    if BIGFIX.search(t) and not SINGLE.search(t): drops["big multi-room fixture, not single-head"] += 1; continue
    key = (t, r.get("pic_url"))
    if key in seen: drops["duplicate title+photo"] += 1; continue
    seen.add(key)
    r["title"] = t; r["price_num"] = p
    r["has_single_word"] = bool(SINGLE.search(t))
    r["material_words"] = sorted(set(MATERIAL.findall(t)))
    r["faux"] = bool(re.search(r"仿陶|仿瓷|仿石|树脂|塑料|abs|ABS", t))
    keep.append(r)
print(f"keep {len(keep)} | dropped {sum(drops.values())}")
for k,v in drops.most_common(): print(f"   {v:>4}  {k}")
cnt = Counter(w for r in keep for w in r["material_words"])
print("material mentions:", dict(cnt.most_common(10)))
print(f"single-head explicit: {sum(1 for r in keep if r['has_single_word'])}/{len(keep)} | faux flagged: {sum(1 for r in keep if r['faux'])}")
ps = sorted(r["price_num"] for r in keep)
print(f"prices ¥{ps[0]:,.0f}-{ps[-1]:,.0f} median ¥{ps[len(ps)//2]:,.0f} | shops {len({r['shop_id'] for r in keep if r['shop_id']})}")
json.dump(keep, io.open(D + "\\" + keep_f, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("wrote", keep_f)
