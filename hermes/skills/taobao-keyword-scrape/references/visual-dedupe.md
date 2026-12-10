# Visually-identical dedupe: tiers, gates, and the false merges that cost real items

## Hash tiers

| Tier | Evidence | Action |
|---|---|---|
| same-file | `md5(image bytes)` equal | drop the later one |
| same listing | `num_iid` repeated | drop |
| same product (title) | identical cleaned title | drop |
| identical-photo | dHash distance 0 (or ≤3 **with** title bigram sim ≥0.30, or price within 20%) | drop |
| borderline | dHash ≤10–12 without corroboration | **KEEP**, write to `*_visual_review.jsonl` |
| style-only | dHash >12 | keep |

```python
same = (md5_a == md5_b) or (d == 0) or (d <= 3 and title_bigram_sim >= 0.30) \
       or (d <= 4 and price_within_20pct)
```

## Why corroboration is mandatory

- A bare dHash ≤4 merge deleted real products: a ¥9,999 listing and a ¥1,018 奥朵 pendant sat at
  distance 4. Result 252 → 199, under target and wrong.
- With corroboration: 252 → 216 (23 visual+corroborated, 11 byte-identical, 2 num_iid dupes) and 52
  borderline pairs preserved for review.
- White-background product shots collide at small distances across *different* lamps. On a 790-item
  corpus, a hash-only ≤6 gate produced a 67-item cluster spanning a ¥21,976 Louis Poulsen PH 3/3 and
  a ¥65 travertine pendant. Tightening to ≤3 + title agreement dropped it to 68 sane groups.
- `d == 0` with different titles is still a real finding: sellers copy each other's photos, so the
  cheaper listing is usually the same physical item (or a replica sold under the stolen photo).

## Never collapse by model/design name

Grouping 丹麦中古吊灯 items by "PH5" would have deleted 48 listings — those are 35 different factories
selling replicas of one iconic lamp at ¥118–¥11,500. Supplier options are the point of a sourcing
catalog. Compare photos and exact titles, not model tokens.

## Practical notes

- Compute `pic_md5` / `pic_dhash` / `pic_dims` **during enrichment**, inside the image validator that
  already downloaded the bytes — one pass, no second crawl. dHash = 9×8 grayscale gradient signature
  (Pillow; present in the Hermes python runtime, 12.3.0).
- Clean control characters out of titles *before* title comparison, or NUL injection makes identical
  titles look different.
- Tiers: strip control chars → dedupe `num_iid` → exact title → byte hash → corroborated photo hash.
- Topping up after dedupe: merge the supplement pool/items into the main files (most relevant term
  first) and re-run the whole dedupe over the union, so survivors come from the better query.
- Write every removed row to `*_removed.jsonl` with its reason; every borderline pair to
  `*_visual_review.jsonl`. Nothing disappears silently.
