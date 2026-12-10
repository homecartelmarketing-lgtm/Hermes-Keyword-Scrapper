# Chinese Keyword Verification Protocol

Before sweeping any Chinese keyword, validate that the term actually returns the right content.
A published page (20 cards) is NOT evidence that the keyword is valid — it may silently fall back
to a generic category or mix in wrong fixture types.

## The two-gate test

Fetch one page (`find_terms.py` or direct URL), parse the 20 card titles, and check:

### Gate 1: Fixture match
Count titles containing the target fixture word. Threshold: ≥80%.

| Fixture | Chinese | Counter-example trap |
|---|---|---|
| Wall light | 壁灯 | 吧台灯 contains 台灯 but is a pendant |
| Pendant | 吊灯 | 吸顶灯 contains 灯 but is ceiling-mounted |
| Floor lamp | 落地灯 | 台灯 is a table lamp, not floor |
| Table lamp | 台灯 | 壁灯 contains 灯 but is wall-mounted |
| Ceiling light | 吸顶灯 | 吊灯 contains 灯 but is hanging |

### Gate 2: Style/material match
Count titles containing the style/material word (NOT the fixture noun). Threshold: ≥50%.
If under 50%, the page silently serves the generic fixture category — probe variants.

## Stand-in naming patterns

When the full keyword 404s, try these transformations:

| Pattern | 404 example | Working stand-in | Why |
|---|---|---|---|
| Drop 风 suffix | 波西米亚风壁灯 | 波西米亚壁灯 | Index drops 风 from long compounds |
| Shorten style | 日式原木风单头吊灯 | 原木风单头吊灯 | 日式 is often dropped, 原木风 is the active style |
| Add room word | 波西米亚落地灯 | 波西米亚落地灯客厅 | Compound with room word publishes |
| Generic shortening | (style)落地灯 | (style)灯 / (style)地灯 | Fixture-specific page absent, generic exists |

## Cross-fixture contamination

A `壁灯` keyword may return items whose titles also mention `吊灯` or `吸顶灯`. This is normal:
sellers cross-list one product under multiple fixture types. The gate is 20/20 containing the
**target** fixture word; secondary mentions are acceptable and will be filtered by dedupe.

## Latin-script case sensitivity

Latin terms in Chinese keywords are **case-sensitive**:
- `artdeco吊灯` → published
- `ArtDeco吊灯` → 404
- `ARTDECO吊灯` → 404
Always test lowercase first.

## Verification command (reusable)

```bash
python -c "
import urllib.request, re, json, urllib.parse
UA = {'User-Agent': 'Mozilla/5.0 Chrome/124.0'}
DEC = json.JSONDecoder()
CARD = re.compile(r'\\{\"areaLimit\"')
url = 'https://www.taobao.com/list/product/' + urllib.parse.quote('<CHINESE_TERM>', safe='') + '.htm'
h = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30).read().decode()
titles = []
for m in CARD.finditer(h):
    try:
        o, _ = DEC.raw_decode(h[m.start():])
        if o.get('itemId'): titles.append(o.get('itemName',''))
    except: pass
print(f'{len(titles)} cards')
for t in titles[:5]: print(f'  → {t[:60]}')
"
```
