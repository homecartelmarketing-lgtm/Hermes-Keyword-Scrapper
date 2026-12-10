# Style Keywords by Fixture Category

The keyword bank organises keywords by fixture type (Wall Light, Ceiling Light, Floor Lamp, Table Lamp,
Pendant Light, Chandelier, Cluster Chandelier), then by material, colour, and style. When processing
**style keywords only**, extract just the `### Style (16)` section per category.

## 16 Style Keywords per Fixture

| Style | English → Chinese Pattern |
|---|---|
| boho | boho {fixture} → 波西米亚风{fixture} (note: if 404, drop 风 → 波西米亚{fixture}) |
| modern | modern {fixture} → 现代{fixture} |
| farmhouse | farmhouse {fixture} → 美式乡村{fixture} |
| retro | retro {fixture} → 美式复古{fixture} |
| Scandinavian | Scandinavian {fixture} → 北欧{fixture} |
| Japandi | Japandi {fixture} → 日式原木风{fixture} |
| midcentury | midcentury {fixture} → 中古风{fixture} |
| Bauhaus | Bauhaus {fixture} → 包豪斯{fixture} |
| minimalism | minimalism {fixture} → 极简{fixture} |
| traditional | traditional {fixture} → 欧式古典{fixture} |
| Art Deco | Art Deco {fixture} → Art Deco{fixture} |
| contemporary | contemporary {fixture} → 轻奢现代{fixture} |
| Victorian | Victorian {fixture} → 维多利亚风{fixture} |
| coastal | coastal {fixture} → 美式海岸风{fixture} |
| wabi sabi | wabi sabi {fixture} → 侘寂风{fixture} |
| glam | glam {fixture} → 轻奢{fixture} |

## Fixture Chinese Terms

| Fixture | Chinese |
|---|---|
| wall light | 壁灯 |
| ceiling light | 吸顶灯 |
| floor lamp | 落地灯 |
| table lamp | 台灯 |
| pendant light | 单头吊灯 |
| chandelier | 吊灯 |
| cluster chandelier | 挑空吊灯 |

## Known 404s and Stand-ins

| Term | Status | Stand-in |
|---|---|---|
| 波西米亚风壁灯 | 404 | 波西米亚壁灯 (drop 风) |
| 波西米亚风落地灯 | 404 | Probe 波西米亚落地灯客厅 or 波西米亚灯 |
| 纸艺壁灯 | 404 | 纸壁灯 |
| 石材壁灯 | 404 | 大理石壁灯 |
| 波西米亚风吊灯 | 404 | Probe 波西米亚吊灯 |
| 波西米亚风台灯 | 404 | Probe 波西米亚台灯 |
| 波西米亚风吸顶灯 | 404 | Probe 波西米亚吸顶灯 |
| 波西米亚风挑空吊灯 | 404 | Probe 波西米亚挑空吊灯 |

## Known Silent Fallbacks (publishes but 0% style match)

| Term | Style Match | Note |
|---|---|---|
| 欧式仿古落地灯 | 0/414 | Page serves generic 落地灯 category, not the specific style |
| 欧式仿古壁灯 | likely 0% | Same compound pattern — probe before sweeping |

## Additional Known 404s and Stand-ins

| Term | Status | Stand-in |
|---|---|---|
| Art Deco壁灯 | 404 | 装饰艺术壁灯 (use "decorative art" compound, not transliteration) |
| 英式复古壁灯 | 404 | 维多利亚壁灯, 英伦壁灯, 英式壁灯 all 404 — structural ceiling for Victorian wall light |
| 维多利亚风吸顶灯 | — | Use 维多利亚风吸顶灯 as-is if published, otherwise probe 维多利亚吸顶灯 |

## Ceiling Light Style Keyword Changes (verified 2026-12)

The keyword bank was updated with revised Chinese terms for Ceiling Light styles:
- retro: 复古吸顶灯 → 美式复古吸顶灯
- contemporary: 现代简约吸顶灯 → 轻奢现代吸顶灯
- Victorian: 英式复古吸顶灯 → 维多利亚风吸顶灯
- coastal: 地中海风吸顶灯 → 美式海岸风吸顶灯

These reflect the actual market terms used on Taobao, not direct translations.

## Total: 112 Style Keywords

7 fixtures × 16 styles = 112 style keywords total (excluding material and colour keywords).
Processing order: by category (Wall Light → Ceiling Light → Floor Lamp → Table Lamp → Pendant Light → Chandelier → Cluster Chandelier), then alphabetically within each category.

## Keyword Verification Pattern

Before sweeping any style keyword:
1. `python find_terms.py "<chinese>"` — check if published
2. If 404, probe variants: `python probe_rates.py <v1> <v2> …`
3. **Validate fixture fidelity**: fetch one page, count how many titles contain the target fixture word.
   Under 80% means mixed fixtures — acceptable for raw (dedupe filters), but flag it.
4. **Validate style fidelity**: count titles containing the style word (not fixture noun).
   Under 50% means the page silently falls back to a generic category — do NOT sweep.

This pattern applies to ALL style keywords, not just the ones tested.

**Important:** the keyword bank file is at `taobao-scrape/Lighting Fixtures/keyword bank/Lighting Keywords.md`
(not `taobao-scrape/keyword bank/`). The folder was reorganised into a consolidated `Lighting Fixtures/`
structure with category subfolders. Always read from the `Lighting Fixtures/` path first.
