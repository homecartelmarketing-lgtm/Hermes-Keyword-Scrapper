# Curation traps — every one cost a wrong batch before being fixed

## Title-token traps

- `台灯` matches **inside** `吧台灯` (a bar-counter *pendant*). Use `(?<!吧)台灯`. Measured: 46 of 58
  first-pass drops on 中古风小吊灯 were this false positive (curated 229 → 273 after the fix).
- `灯罩` (shade) must not disqualify a lamp that merely describes its shade. Drop shade words only
  when a parts word is present (`替换|外壳|配件|仅售`) or there is no lamp body word at all.
- Safe fixture exclusions: `吸顶|风扇|吊扇|灯带|筒灯|射灯|轨道灯`. Titles mixing 吊灯 with 壁灯/台灯
  usually sell variants — keep them.
- Multi-head filter needs an escape hatch: `三头…单头` listings do sell a single-head variant, so drop
  multi-head words only when no `单头|单个|一盏|迷你|小吊灯|长线` appears. When capping a pool, take
  explicit-title matches first, then inferred single-head (床头小吊灯/迷你吊线灯).
- **Spell out every Chinese form of a counted category.** `双头` is the ordinary spelling for two-head
  fixtures and is matched by neither `两头` nor `[2-9]\s*头`; a multi-head counter missing it reported 2
  rows where the true count was 78. Validate every counter against a hand-read sample of titles before
  reporting it — an implausibly low count is a regex gap, not a clean file.
- Broad keywords need their own rule set. `中古吊灯` carries no head-count constraint, so the
  multi-head filter must be OFF (`cluster_build2.py` types: pendant / vintagependant / floorlamp).
  A broad 吊灯 sweep also pulls big villa chandeliers — expect ~1/3 of items over ¥3,000.
- Geographic-style keywords (丹麦/法式): add the origin word as an accepted style token, or the
  generic vintage vocabulary deletes items whose title states origin instead of 中古. Keeping that
  word in every cluster term gave 100% keyword fidelity (226/226 titles contain 丹麦).

## The cheap tail exposed by priceRange bands: 3D model files

Sweeping low bands reaches a noise class sort-window collection never surfaced: **digital assets sold
as lamps** — `3D模型|SU模型|草图大师|C4D|blender|3Dmax|Maya|fbx|obj` at ¥2–8, titled exactly like the
product (`草图大师SU模型…包豪斯储物柜…落地灯装饰`). Add that pattern to the drop rules when collecting
below ~¥20, or several percent of a band sweep is model files, not physical goods.

## Parts and accessories hide in the cheap tail of a band sweep

Bands reach prices sort windows never did, and that tail is mostly **components, not lamps**. Two
passes were needed on 陶瓷单头吊灯 before it was clean — the first regex (灯头|灯座|灯口|三通|螺口) caught
31 socket listings, and a further 40 remained until the list was extended:

```
PARTS = 灯头|灯座|灯口|三通|螺口|插座|接线|插头|电源线|延长线|转换器|灯罩壳|支架
      | 灯泡|灯芯|玉米灯|维修专用|配件|光源配|直插式|吸顶盘|底座|灯杯|驱动|变压器
      | E27|E40|G4|G9|E11|E12|E14|E17|B15|B22|G5|G10|110V|220V
```

Gate on **title signal AND low price** (<¥60), never on the title alone: real pendants legitimately
say 护眼光源 or ship with an E27 base. Bulb-base codes (G9/E14/110V) are the reliable tell. Also drop
big multi-room fixtures (`主灯|大厅|多头|三头…`) when the title never says single-head — off-keyword
for a 单头 query even though they match the material word.

## Substituting an unindexed keyword changes what the file IS

When the literal keyword has no published page, the near-synonym chosen to stand in is not a neutral
swap — it shifts fidelity. Measured on a resin pendant request: `树脂吊灯` gave 300/300 titles naming
the material but only 48/300 stating single-head; `树脂小吊灯` gave 249/300 single-head markers but 40
titles with no material word at all. Profile whichever term is used (material-word rate,
single-head-marker rate) and **report the trade-off instead of silently picking one**; offer a mixed
sweep when the user needs both properties.

### Pick the stand-in by measuring the CONSTRAINT word, not the style word

When a keyword like `<style>单头吊灯` is unindexed, the published stand-ins differ in which half of the
query they preserve. Before committing, fetch one page per candidate and count how many card titles
carry the constraint marker (单头/单线/小吊灯/床头…). Measured on a Bohemian request:
`波西米亚风吊灯` 0/20, `波西米亚吊灯` 2/20, `波西米亚餐厅吊灯` 1/20, **`波西米亚床头吊灯` 20/20** — a bedside
pendant is inherently single-head, so the room word served the structural constraint better than the
style-exact term. Optimising for the style word produced 300/300 style but only 21/300 single-head.
This costs one request per candidate and is worth it whenever the keyword has a head-count, size, or
mounting constraint.

### Cap each stand-in when a generic keyword stands for a whole category

An umbrella keyword (`石材吊灯`, `金属吊灯`) asks for breadth across the category, but `collect_raw.py`
stops the instant CAP is reached — so the first stand-in term absorbs the entire quota and the file
collapses onto one page. Measured: a stone sweep with seven stone pages queued returned 300/300 云石
and **0** 大理石 / 洞石 / 天然石 / 石材, i.e. a calcite file delivered as a stone file. When substituting
multiple terms, give each a share (`CAP / n_terms`) or run one sweep per term and interleave, then
report the per-term counts so the composition is visible rather than implied.

## Raw mode (no curation, no dedupe) still needs the schema respected

A caller may ask for the collection unfiltered. Honour it, but: stringify `price` (the payload returns
numbers, and the schema wants strings), keep `num_iid` uniqueness (inherent to the payload, not a
dedupe choice), and still print a profile of what the raw file contains — deposit language count,
identical title+photo rows kept, multi-head titles, max listings from one shop and top-5 shop share,
distinct products vs listings — so "raw" is a measured state, not an unexamined one.

**Read the kept-noise counts as market character, not just dirt**, because each has a different
implication for how the prices should be used:

- `定制` / `工程` / `非标` wording means the displayed price is often a **starting quote**, not a buyable
  unit — a file at 26–35% such wording has a median that is indicative only. Say that explicitly.
- A room/use word dominating the titles (`民宿`, `长条`, `洗墙`, `镜前`) identifies the buyer type and the
  product kind: `长条|洗墙` at ~40% means architectural linear lighting sold under a decorative keyword,
  which behaves differently from a decorative-sconce file of the same size.
- Many duplicate groups each spanning *different* shops is dropshipping of one item, not sellers
  competing on it — the price spread inside such a group is meaningless as a comparison.
- A ceiling far below the category's real range (nothing over ¥450 where sibling keywords run to
  ¥14k) is the fixed-count cap truncating the sweep, not evidence about the market.
- **When the keyword's constraint is the fixture type itself** (`壁灯`, `落地灯` — no head-count or
  material to check), report the fixture rate two ways: titles mentioning the target fixture, and
  titles that *also* name a different fixture (`吊灯|壁灯|台灯|吸顶|镜前`). Both can be 300/300 and
  78/300 respectively — cross-listed listings that mention the right fixture among wrong ones. A
  single "fixture 300/300" line hides that.
- **Long-tail style + uncommon fixture keywords are parts-heavy**, because component sellers bid on
  them: a Bohemian floor-lamp sweep returned 57/300 (19%) hardware and replacement-shade listings
  (`…全铜配件黄铜装饰杆喇叭件`, `手工编织纸绳灯罩…通用替换…灯罩`) while the same style's pendant and
  wall-lamp files had 0–2. Report the parts count for any keyword that needed a compound stand-in to
  resolve at all — the rarer the phrase, the more of its page is components.

## A page can publish and still ignore the query (silent fallback)

`artdeco落地灯` returns HTTP 200 with 20 populated cards — passing every health check — yet **0 of 300
swept titles contain `artdeco` or `装饰艺术`**. It serves the generic `落地灯` category instead. The same
style token produced genuine matches on other fixtures (`artdeco吊灯` 138/300, `artdeco壁灯` 300/300), so
this is per-category, not per-style: the fallback page is also not the 149,954-byte no-page, so size
fingerprinting will not catch it.

**Validation rule:** after choosing a term, fetch one page and measure the *distinctive-token rate* —
share of returned titles containing the keyword's identifying tokens (style/material word, not the
fixture noun). Under ~50%, treat the term as unanswered and either find a phrasing that scores high or
report the keyword as unavailable. Do not ship a file whose `query` the content contradicts.

## Price traps

- **Price-plausibility beats a flat floor.** A minimum price drops real ¥21 fabric pendants and keeps
  ¥28 deposits. Deposit signals: a named premium material/brand (`Murano|穆拉诺|云石|玉石|全铜|进口`),
  a declared head-count ≥5 at a tiny price (`36头` at ¥28), or villa-scale words
  (`别墅|挑空|复式|楼梯|大厅`) under ~¥60.
- `设计师` is marketing filler, **not** a premium claim — treating it as one over-dropped 8 legit
  cheap pendants on the 中古吊灯 run and had to be undone (15 dropped → 3 restored).
- ¥999 / ¥9999 / ¥99999+ anchor and project-quote listings (工程款定制) are common: exclude from any
  median and flag the count.
- Fake-countdown spam titles (`剩3小时！`) cluster at the minimum price — pattern-drop them.
- Replica goods: `VC1:1|一比一|复刻` in a designer category means 1:1 copy. Flag to the user rather
  than deleting or silently shipping.

## Cluster / index traps

- Some phrasings simply have no published page (0 cards / fallback page): `复古单头小吊灯`,
  `中古玻璃单头吊灯`, `松果落地灯`, `Hastings吊灯`. Validating a term costs 1 request — fail fast.
- **A 404 on a phrase says nothing about its longer or shorter compounds — probe those before
  declaring a keyword dead.** Pages exist for compounds that do not exist for their own prefixes:
  `波西米亚落地灯`, `复古波西米亚落地灯` and 9 other reorderings/qualifiers all 404, while
  **`波西米亚落地灯客厅`** (the same phrase plus a room word) publishes and served a full sweep, as did the
  generic shortenings `波西米亚灯` and `波西米亚地灯`. When a keyword looks absent, probe three families:
  base+room-word extensions, base+style qualifiers, and the generic short form (`<style>灯`,
  `<style>地灯`). A style can look unindexed for one fixture type while living in a compound nobody
  thought to try — and the fixture word inside the compound is what makes it usable, so verify the
  fixture rate afterwards rather than assuming it.
- **Never predict a phrase's inventory from its wording.** Pages are per-phrase caches: `中古风吊灯` and
  `中古吊灯` share 1 of 216 items, and `包豪斯吊灯` shares 0 of 259 with `包豪斯落地灯`. The older observation
  that "room words add little" was an artifact of the weaker sort-window lever and does not hold under
  band sweeps — measure overlap by diffing `num_iid` sets instead of reasoning from the phrases.
- `world.taobao.com` contributes nothing new: identical token sets, only 繁體 titles. Never dedupe
  across hosts by title — compare by token or `num_iid`.
- Titles from the DOM are truncated (`.item-title` shows `…`); the full title is on the list card.

## Duplicate-listing traps

- The same product is re-posted as many listings — verified 10 different `num_iid`s sharing one
  title, price and photo. Dedupe on `(title, pic_url)` as well as `num_iid`, and keep collapsed rows
  in a sidecar instead of dropping them silently.
- 24 of 252 (中古风小吊灯) and 90 of 316 (丹麦中古吊灯) rows were duplicates once title-identity was
  checked — dedupe rate 9–28%, which is why clusters are sized ~15% above target.
