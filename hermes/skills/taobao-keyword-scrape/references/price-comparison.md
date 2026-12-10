# Same-lamp price comparison on Taobao, anonymously

Measured 2026-10 on 10 exact-model seed lamps (`taobao-scrape\spikes\README.md` holds the full
write-up and scripts).

## What guest pages do NOT expose

- No same-product / other-sellers surface: `同款`, `找相似`, `一品多商`, `比价` appear on **zero** PDPs.
- `recommendItemList` is `[]` for guests, and `relatedWordRecommendModuleResponse` carries only
  flags. Reason, stated by the page itself:
  `"simplifiedResponse":{"simplified":true,"simplifiedType":"MOST_SIMPLIFIED"}` — guest SSR is
  deliberately stripped; the modules fill in for a signed-in session.
- Guessed public paths all return the same 149,954-byte fallback page with 0 cards:
  `/list/similar/<token>.htm`, `/list/dianpu/<userId>.htm`, `/list/product/<full-title>.htm`,
  `world.taobao.com/product/<full-title>.htm`. Treat that byte size as the fingerprint of "no page".

## Why keyword search cannot find "the same lamp"

`/list/product/<q>.htm` only answers for phrases Taobao has **indexed** as catalogue pages:

| indexed (20 cards) | not indexed (0 cards) |
|---|---|
| 魔豆吊灯, 飞碟吊灯, 松果吊灯, 摇臂落地灯, 玻璃圆球吊灯, 丹麦设计师吊灯, 美作吊灯, 雷士吊灯, 蜡烛吊灯, 线条吊灯 | Hastings吊灯, PH3吊灯, Astep Model 2042吊灯, Superwire落地灯, Margaret落地灯, MOFAS吊灯, 三层玻璃吊灯, 少女粉玻璃吊灯, 全铜复古单头吊灯, 松果落地灯 |

So a specific designer lamp is unreachable by query, and falling back to generic descriptors returns
*style* neighbours, not the same product: across 40 checked candidates the dHash distance to the seed
was **21–40** (>10 = different lamp). Result: 0 same-lamp matches from search.

## What actually works: cluster what you already collected

The catalog runs already store `pic_md5` + `pic_dhash` per item, so same-photo/different-seller pairs
come out of local data with **zero requests**. On a 790-item corpus: 68 photo-identical groups, 26
with a ≥15% price spread.

Merge gate that survives scrutiny:

```python
same = (md5_a == md5_b) or (d == 0) or (d <= 3 and title_bigram_sim(a, b) >= 0.30)
```

- Hash-only `d <= 6` produces false merges: white-background product shots collide, which merged a
  ¥21,976 Louis Poulsen PH 3/3 into a 67-item cluster containing a ¥65 travertine pendant.
- `d == 0` with *different* titles is still a real finding: sellers copy each other's images, so the
  cheaper listing is usually the same physical item, or a replica sold under the stolen photo.
- Always read `itemPrice` from the PDP (`originalPrice`, `promotionPrice`, `hasRangePrice`) rather
  than trusting the card `.disc-price`; `hasRangePrice:true` means the headline price is a floor.

## Tooling

`spikes\same_lamp_clusters.py` (corpus cluster → `same_lamp_clusters.json`),
`spikes\make_html.py` / `make_html2.py` / `make_html3.py` (renders `same_lamp_cheaper.html`; v3 is the
reference+alternatives layout and the current one), `cluster_wide.py` (tiered per-keyword family
clustering → `spikes\same_lamp_wide.json`), `backfill_hashes.py` (CDN hash backfill, resumable →
`spikes\hash_cache.json`), `spikes\sample_build.py` / `spike004b.py` (the failed search attempts —
keep as regression evidence).

## Scaling it up (measured 2026-10-20)

- **Backfill hashes via the image CDN, not the site.** `img.alicdn.com` has no risk control: 1,441
  images at 6 concurrent workers, 0 errors, ~2 min — while PDP fetches were x5sec-walled. A corpus
  missing `pic_dhash` can thus be repaired without touching Taobao's front doors.
- **Score similarity WITHIN a keyword family, never globally.** A global dHash threshold is useless
  (white-background shots collide). Per-family tiers: identical = md5/dHash 0 · near = dHash ≤4 ·
  same style = dHash ≤10 + title bigram ≥0.25. On 1,441 items: 103 products with ≥2 cheaper
  alternatives, 365 alternatives (166 identical / 87 near / 112 style).
- **Family size is capped by earlier dedupe.** Saved keyword JSONs already collapsed photo-identical
  listings, so same-product families run 2-8 members by construction. To get 10-50 alternatives per
  product, collect MORE keywords — don't loosen the gate. The list route stays reachable while PDPs
  are walled, and its cards embed real photos as inline base64, so the photo corpus can grow with zero
  PDP requests.
- **Every rendered card needs its own `pic_url`.** Members built from a summary object carried only
  `priciest`/`cheapest` images, so alternative cards rendered `src=""` and looked like broken lazy
  loading. Join members back to `*_items.jsonl` by `num_iid`, use `loading="eager"` +
  `referrerpolicy="no-referrer"`, and verify by counting `naturalWidth > 10` in a real browser.

## If exact same-lamp coverage across all sellers really matters

The only routes are the logged-in image search (the user's own account, with the account-risk
tradeoff) or a paid data API. Both were explicitly excluded for this project — do not reach for
signed mtop requests or captcha solving to get around it.
