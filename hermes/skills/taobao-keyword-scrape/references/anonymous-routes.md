# Anonymous Taobao routes: what works, what is dead, what the pages expose

## Dead ends (each cost a wasted call before being confirmed)

- `s.taobao.com/search?q=` — client shell only, body stuck on `加载中...`; the `h5api.m.taobao.com`
  mtop XHR is intercepted by an `x5sec`/baxia `_____tmd_____` punish-captcha iframe.
- `world.taobao.com/search?q=` redirects to `s.taobao.com`; `?country=US` → Tengine 404;
  `sg.world.taobao.com/search` → 9-char empty body.
- `guangtao.taobao.com` renders logged-out but exposes no static item links.
- Guessed comparison paths all return the 149,954-byte fallback page (0 cards):
  `/list/similar/<token>.htm`, `/list/dianpu/<userId>.htm`, `/list/product/<full-title>.htm`,
  `world.taobao.com/product/<full-title>.htm`.
- `/list/item/<num_iid>.htm` DOES resolve (36–58 KB) — usable as a numeric-id → token lookup.

## Robots and indexing (why this route is invited, not smuggled)

`https://www.taobao.com/robots.txt` (71 bytes):
```
Allow: /$  /list/*  /list/*?*
Disallow: /*?*
```
Every catalogue page also ships `<meta name="robots" content="index,follow">`, a `rel=canonical`,
~15 `hreflang` alternates, 2 JSON-LD blocks and a `seoCommonBanner` module — a deliberately public
SEO tier. It shows `共找到5000件` yet serves 20 cards, with the rest gated behind login. That
asymmetry is a design decision, not a hole.

## Host and parameter behaviour (measured)

| Variant | Result |
|---|---|
| `/list/product/<kw>.htm` | 200, 20 cards |
| `?page=2`, `?s=20`, `?offset=20`, `?pageNo=2`, `?begin=&page=2` | same 20 items |
| `?sort=credit-des` / `price-asc` / `price-des` | reorders; `price-des` gave 20 items with 0 overlap vs baseline |
| `?sort=sales-des` | same as default |
| `?priceRange=<min>-<max>` | **WORKS — the only honoured price filter.** 18 bands → 323 unique items on one keyword; edge-leaky (`100-200` returned up to ¥426) |
| `?start_price= &end_price=` / `minPrice` / `priceMin` / `lowPrice` / `price=a-b` / `filter=price` / `vm=3` | ignored — baseline set returned unchanged (checked against prices inside the payload) |
| `?style=list` | different markup, same items |
| `world.taobao.com/product/<kw>.htm` | same 80 tokens as www, 繁體 titles |

## Detail-page selectors (all readable with no login)

`https://www.taobao.com/list/item/<token>.htm` — token from `a.item` href (strip `?spm=`). It is an
encrypted id: cannot be built from a numeric `id=`.

- title `.item-title` (elided with `…` in the DOM — take the full title from the list card)
- price `.price-box` / `.price`; SSR `itemPrice:{originalPrice, promotionPrice, hasRangePrice, remark}`
- shop `.shop-title` / `.shop-area` → shop name + three service scores (物流服务/服务/商品描述)
- variants: **no priced SKU matrix exists for guests.** The only SKU-shaped keys in the entire SSR
  blob, across every page inspected, are `skuInfo` (inside individual **review** entries —
  `商品规格:【多角度可调】红色21cm-三色变光` = what one buyer bought, not the option list) and
  `extProperties`. No `skuProps`/`skuBase`/`valueNames`/`pidvid`/`props_list`; `hasRangePrice` reads
  `false` even on multi-size listings. Variant NAMES are therefore only inference-able from review text
  plus occasional `尺寸:…;颜色分类:…` property strings. Filter: keep <=56 chars, reject 。/， and prose,
  require `尺寸:|颜色分类:|<digits><cm|W|寸|头>|款|三色|变光|色温|直径` — otherwise SEO article fragments
  leak in (first pass kept 21 "specs", 8 of them prose; tightened to 13).
- no spec-table side door: the page's `description` field is SEO boilerplate
  (`欢迎来到淘宝Taobao/天猫Tmall <shop>，选购…让你放心淘到宝！`) and no `desc`/`itemcdn` URL is exposed to
  guests — the only external link in the payload is an Alipay help page. The classic
  `item.taobao.com/item.htm?id=` is a 5KB login-redirect shell, `world.taobao.com/item/` and
  `/item-amp/` return punish pages, and both list-page `application/ld+json` blocks are empty (0 chars).
  Surface table and output contract: `SKILL.md` → Variants and SKU data.
- reviews `.rate-list` / `.rate-container` — dated, text-bearing, usernames masked `***`
- category `.breadcrumb-list`; gallery ~26 `img`; recommendation modules exist as keys but are EMPTY
  for guests (`simplifiedResponse.simplifiedType = MOST_SIMPLIFIED`)

## What the guest tier does NOT expose (settled by probing, 2026-10-20)

- `item.taobao.com/item.htm?id=` for a guest is a **5KB login-redirect shell** (`x5sec` present, `sku`
  count 0, JS -> `login.taobao.com/member/login`; mobile UA -> `login.m.taobao.com`). By design, not a
  throttle.
- The list page's two `application/ld+json` blocks are **empty (0 chars)** — no schema.org
  `Product`/`offers` price data for crawlers.
- `world.taobao.com/item/<token>.htm` and `/item-amp/` return the punish page for guests.
- Walls are host-scoped, not global: during a PDP wall, `www.taobao.com/list/product/*` (90KB) and
  `world.taobao.com/product/*` (84KB) still served fine, and `img.alicdn.com` was fully open.

## The list page embeds a JSON payload per card (parse this, not the DOM)

Inside `/list/product/<kw>.htm` each card is also a JSON object starting `{"areaLimit"` — decode with
`json.JSONDecoder().raw_decode()` at each match. Fields: `itemId` (**numeric num_iid — no PDP fetch
needed**), `itemIdStr` (the token, joins 1:1 to the DOM card hrefs), `itemName`, `picUrl`/`picUrlFull`/
`picUrlList`, `shopId`, **`shopName`**, `descriptionMatchScore` (商品描述 service score), `discntType`
(promo label), `discntPriceYuan`, `freeShipping`, `sellPointMap`, `backCatId`/`backCatIdL1`, and world
prices (`priceZKDoubleHKD/TWD`, `priceZKYuanDoubleWorld`). This is how to get shop identity and
service scores without touching the PDP route.

## Shop pages: which URL form a guest can actually open

- `https://shop<shopId>.taobao.com` — returns HTTP 200 to plain HTTP but it is the x5sec JS shell
  (identical 4,764 bytes for every shop, `localStorage.x5referer` -> `login.taobao.com`), and a real
  logged-out browser lands on the login page. **Do not ship this as a user-facing link.**
- `https://www.taobao.com/list/dianpu/<shopId>.htm` — **guest-visible**: ~111KB, ~38 product links,
  shop name in `<title>`, and 描述/服务/物流 scores in the page. Use this as `shop_url`.
  Note: the same path with a `userId` (not `shopId`) returns the 149,954-byte fallback — the earlier
  "dianpu is dead" conclusion was a wrong id type, not a wall.

## Throttle symptom: sort windows collapse

Under demotion, `?sort=credit-des|price-asc|price-des` return the **identical 20 items** as default
(same first card token). Verify by joining blob `itemIdStr` sets across windows before trusting a
depth claim. This is NOT a reason to abandon collection: `priceRange` bands kept returning 100% new
items while sort windows were collapsed, so bands are the more throttle-resistant lever.

## Image URL truth (counter-intuitive, verified by download)

- `img.alicdn.com/imgextra/O1CN..._!!600000000xxxx-2-yinhe.png` = the REAL main photo (800×800,
  100–400KB). Do not treat `yinhe` as a placeholder.
- `...-tps-2-2.png` = 2×2 lazy-load spacer (the `<img>` src until scrolled).
- Seller-path `.jpg` URLs (`imgextra/i1/<userId>/...`) fetched **without** a `Referer` return a
  49-byte 1×1 GIF anti-hotlink stub. Also beware `item_pic.jpg` variants.
- Always validate: fetch bytes, require >1.5KB and reject the 2×2 PNG signature check.
- List-page card images arrive as inline base64 (`data:image/jpg;base64,UklGR...`) — real photos, but
  not URLs; never inline them into output JSON.

## Browser fallback (only if interaction is required)

- Poll `document.querySelectorAll('a.item').length` every 3s up to ~70s — cards land at 15–35s; a
  fixed 5–13s sleep repeatedly returned 0 rows from a page that actually had 20.
- Extraction must be a **bare** expression: `js("(() => Array.from(...).map(a => ({...}))())")`
  returns `{}` even when the count is 20, while the same expression without the wrapper works.
- A browser session does **not** escape an HTTP-layer throttle: the same IP serves
  `bixi-intl.alicdn.com/punish/…` to both. Read `location.href` and
  `document.documentElement.outerHTML.length` after navigation before trusting an empty extraction —
  ~7.7KB of markup plus a punish URL means blocked, not blank page.
- Relative-path writes from `browser_exec` land in `$HOME`, not the advertised `workspace` dir.
- Daemon deaths: `no close frame received or sent`, then auto-restart fails on Windows with
  `PermissionError` on `~/.config/browser-harness/runtime/bu-default.port`; a fresh named session
  (e.g. `session="tb"`) recovers. Total death (`os error 10061`) is fine too — the HTTP route needs
  no browser at all.
- Pace 12–25s in the browser; 1–3s over plain HTTP applies to the **list** route only — PDP fetches
  need ≥5s and ≤~30 per sitting (see SKILL.md → Pacing ceiling). Bursts demote the session: 0 cards or a 302 to
  `world.taobao.com/?spm=a21wu.taglist-404-301...`. Fix is a 30–60s cool-off, not a retry loop.

## Titles contain injected control characters

Guest-served titles include NUL bytes (`中古风落地灯客\u0000\u0000厅…`) — invisible in a browser,
inserted to poison scrapers. Strip `[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\ufffd]` on write, otherwise the
JSON carries `\u0000` escapes and looks like an encoding bug.
