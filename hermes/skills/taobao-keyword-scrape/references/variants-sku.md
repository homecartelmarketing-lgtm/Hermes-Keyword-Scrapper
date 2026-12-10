# Variants and SKU data on the anonymous tier

Ceiling, established by probing every guest-reachable surface: **no anonymous surface returns a
seller's variant table.** Report a ceiling as a per-surface table with byte/field evidence — this user
pushes back on any limit that has not been measured surface by surface.

| Surface | Guest result |
|---|---|
| `/list/item/<token>.htm` SSR | no `skuProps`/`skuBase`/`valueNames`/`pidvid`/`props_list`; only `skuInfo` (per-review) + `extProperties` |
| `itemPrice.hasRangePrice` | `false` even on listings that ship multiple sizes — useless as a "has variants" flag |
| hydrated guest DOM (browser) | no picker vocabulary: `请选择`/`颜色分类`/`尺码`/`规格` count 0; buy box renders 数量/支付方式 only. A `.sku-info` node here is the **review** block, not the selector |
| `item.taobao.com/item.htm?id=` | 5KB login-redirect shell (`x5sec`, JS → `login.taobao.com`) |
| `world.taobao.com/item/`, `/item-amp/` | punish page |
| list-page `application/ld+json` | both blocks empty (0 chars) — no crawler-facing `Product`/`offers` |
| page `description` field | SEO boilerplate; no `desc`/`itemcdn` URL handed to guests, so no CDN side door to the spec table |

What **is** recoverable, and it is partial by nature: variant *names* from (a) `skuInfo` inside
individual reviews — what one buyer ordered, not the option list — and (b) occasional
`尺寸:…;颜色分类:…` property strings. Coverage tracks review volume, so cheap mass-market listings yield
strings and ¥10k+ imported one-offs yield none (measured: 16/87 pages gave any string, 12 distilled to
real specs; 1/10 imported seeds gave one). Label such output `complete:false`,
`source:"buyer_reviews"` — an empty variant list means "not revealed", never "this product has no
variants".

Do **not** substitute cross-listing price spread for variants. Sellers re-post the same product with
copied titles, so clustering photo-identical listings and parsing spec axes out of titles produced 26
clusters with price spread and **0 with a differentiating spec axis** — the ¥98→¥260 gaps inside a
cluster are seller markups, not size tiers. Verify an inferred axis actually varies before shipping a
file that looks like a variant table.

Extraction hygiene: the spec regex must require spec markers (`尺寸:`, `颜色分类:`, cm/W/head/color tokens)
and reject sentence fragments — an early pass captured SEO-article prose like `怎么选？一篇讲清楚✨` as
"variants". See `spikes/finalize_variants.py` for the tightened filter.

Field names for variant output mirror the project's paid-API contract (Onebound `item_get` →
`item.skus.sku[]` with `sku_id`, `price`, `orginal_price` [sic], `quantity`, `properties`,
`properties_name`, plus `item.props_list` as the id→label map), so downstream readers handle either
source: emit those keys, `null` for anything the guest tier never sends, and a `_meta` stating which
fields are login-gated. Per-variant price/stock therefore require a logged-in page or that API — both
excluded by the skill's standing rules, so a QR login scan stays the user's call, offered once, not
assumed.

## Reusable pieces

In `C:\Users\HC Development\taobao-scrape\`:
- `build_variants_10.py` — schema-shaped variant file from cached PDP HTML, zero requests
- `build_variant_families.py` — the failed family-inference experiment, kept as a regression check
- `spikes/probe_public_surfaces.py` — surface matrix probe
- `spikes/fetch_variants.py` + `spikes/variants2.py` — live fetch; v2 has the abort-on-punish loop and
  5–6s pacing
- `spikes/finalize_variants.py` — spec-string cleaner (marker-required, prose-rejecting)

Cache every PDP HTML fetched — re-reading cache costs 0 requests and lets extraction rules be revised
offline, which is how the spec filter got fixed twice without re-crawling.
