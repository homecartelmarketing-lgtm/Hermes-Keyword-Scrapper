---
name: taobao-keyword-scrape
description: "Scrape Taobao results for a keyword; anonymous list route."
version: 3.7.0
author: Hermes Agent (Nous Research)
license: MIT
platforms: [windows, linux, macos]
metadata:
  hermes:
    tags: [Scraping, Shopping, Taobao, E-commerce]
    related_skills: [product-price-monitor, blocked-page-recovery]
---

# Taobao Keyword Scrape

Get Taobao/Tmall listings for a keyword with **no login and no data API**, judge which results
genuinely match, and write curated output. Pure HTTP — stdlib `urllib` + `html.parser`, Pillow for
image hashes. No browser automation needed.

## When to Use

- "`<keyword>` … get N unique items only, don't curate, don't dedupe" — the most common form from this
  caller; go straight to Pipeline A.
- "Scrape Taobao for <keyword>" / "give me listings and prices for X" / "<keyword> page 1".
- Market research: what a Chinese keyword sells for and which listings rank top.
- Finding cheaper listings of the same product across sellers (see Price comparison).
- Seed for a price watch — then hand off to `product-price-monitor`.

Don't use for: cart, checkout, or any authenticated purchase flow — out of scope by design.

## Standing rules (from the caller, 2026-10)

1. **Never call a third-party Taobao data API** (Onebound `item_search*`, official TOP) and never
   import the host project's modules (`src/onebound_client.py`, `src/search_history.py`). Projects
   like `taobaoProductCurator` are **reference only**: read their docs for output schema and curation
   standards, then build everything from the anonymous route + stdlib. A convenient API is still a
   violation; get depth from keyword variants instead.
2. **Never write to the app's `saved_data/`.** One output file **per keyword**, named exactly as the
   user wrote the keyword (`Modern Pendant Light.json`, not the Chinese term you searched with), in
   `C:\Users\HC Development\taobao-scrape\`. Also maintain a **consolidated output folder**
   `taobao-scrape/Lighting Fixtures/` with subfolders per category (Wall Light, Ceiling Light, etc.)
   containing all HTML galleries and the keyword bank — this is the user's primary review location.
   The per-category folders at the root (`taobao-scrape/Wall Light/`, etc.) remain the canonical source;
   `Lighting Fixtures/` is a copy for easier browsing.
3. **No access-control circumvention**: no forging signed `mtop` requests, no captcha solving, no
   session-token replay. Throttling is the honest ceiling signal.
4. **Answer the question that was asked.** Capability and method questions get the answer and stop — no
   next-step menus or offers appended. He writes "answer only" when he means it, and the same restraint
   applies when he doesn't. Limits are named plainly with the measurement behind them; inflated yields
   and silent workarounds are worse than a small number. A mid-task cutoff ("thats enough") means
   conclude immediately from what is already verified — do not finish the remaining checks.
5. **A supplied document is a hypothesis to test, not a contradiction to argue with.** When he hands
   over external notes that conflict with a tested conclusion, re-test using the exact names/values the
   document uses before defending the old conclusion — a conclusion drawn from a few param spellings is
   not evidence about the whole param space.

## Pacing ceiling and the punish wall (learned the hard way)

PDP fetches tolerate 3–5s spacing in small batches, but a run of ~87 items at **1.0s spacing** got the
IP walled: every later fetch returned a **1,195-byte x5sec punish page** with no data, and it had not
lifted after a 100s cool-off. Rules: ≥5s between PDP fetches, ≤~30 per sitting, and treat any response
under 4KB as "blocked — end this pass", never hammer through it. The list route tolerates 1–3s; the
PDP route does not.

The wall is **IP-level, not tier-level**: while PDP fetches were walled, a guest *browser* navigation
redirected to `bixi-intl.alicdn.com/punish/…` too, so a browser cannot route around an HTTP throttle.
But it is **host/path-scoped**: `/list/product/` and `world.taobao.com/product/` kept serving normally
while `/list/item/` and `world.taobao.com/item/` returned punish pages (1,181–1,195B). Test another
host before concluding the whole route is dead, and never conclude a page has no data from a response
under 4KB.

**When sampling to measure a rate, pace the sample.** A link-health or coverage audit run at 1–1.5s
spacing measures *your own throttle*, not the site: a 12-sample shop-link check at 1.2s reported 11
failures, and the same 8 samples at 4.5s reported 0. Use ≥4.5s, and classify each response — <4KB is a
punish page, 149,954B is "no such page", otherwise real content — so a throttle is never reported as a
data-quality rate. Genuine dead `/list/dianpu/` pages concentrate in auto-named micro-storefronts
(`婉雅jsh小店的小店34`, `零凯实业肆`): count how many rows those shops own before calling a bad sample a
field defect — it is usually a handful of listings, not a broken `shop_url`.

## Variants and SKU data

Standing gates: **no anonymous surface returns a seller's priced variant table** — report the ceiling
as a per-surface evidence table, never as a bare "no". Review-derived `skuInfo` strings may be shipped
only labelled `complete:false, source:"buyer_reviews"`, and an empty variant list means "not revealed",
never "no variants". Never substitute cross-listing price spread for a variant axis (measured 0/26
clusters had a differentiating axis — those gaps are seller markups). Surface matrix, extraction
hygiene, Onebound-mirroring field names and reusable scripts: `references/variants-sku.md`.

## Route

Both halves answer a plain GET with a desktop `User-Agent`, `Referer: https://www.taobao.com/`,
`Accept-Language: zh-CN`. No cookies, no session, 3–5s pacing (1–2s also survived ~1,200 requests).

- **List** `https://www.taobao.com/list/product/<urlencoded 中文关键词>.htm` → 200, ~85–130KB.
  **Parse the embedded per-card JSON, not the DOM** (see `references/anonymous-routes.md`): each card
  object carries `itemId` (the **numeric `num_iid`**), `itemIdStr` (the token), `itemName`,
  `picUrlFull`, **`shopId`, `shopName`**, `descriptionMatchScore`, `discntType`, `freeShipping` and
  world prices. So the five schema fields plus shop identity need **no detail fetch at all** — reserve
  `/list/item/` for reviews and variant text. DOM fallback fields: `.item-title`, `.disc-price`,
  `.rate-score`, href → `/list/item/<token>.htm`. `world.taobao.com/product/<kw>.htm` = same page in
  繁體 (same items, Traditional titles — never dedupe across hosts by title). Word order in the keyword
  is ignored server-side: `单头复古吊灯` and `复古单头吊灯` return byte-identical pages.
- **Detail** `https://www.taobao.com/list/item/<token>.htm` → SSR blob
  `window.__ICE_APP_CONTEXT__.loaderData['pdp-pc'].data.httpData.normalItemResponse` carries
  `item.itemId`, `item.images[]`, `seller.shopName/shopId/shopUrl`, and `itemPrice{originalPrice,
  promotionPrice, hasRangePrice}`. The canonical `item.taobao.com/item.htm?id=<num_iid>` link also
  appears in the page's own review block.
- Any non-indexed query or guessed path returns the same **149,954-byte fallback page with 0 cards** —
  treat that byte size as the fingerprint of "no such page".
- **The index matches the literal string, not the concept.** `金属吊灯` returned 300/300 titles containing
  金属 but only ~5% naming an actual metal (铁艺 52, 全铜 3, 不锈钢 1, 黄铜 0, 合金 0) — a brass pendant
  never appears unless its title happens to carry the word. Generic/material-adjective keywords are
  therefore weak: the real inventory lives on the specific pages (`铁艺吊灯`, `全铜吊灯`, `黄铜吊灯`,
  `不锈钢吊灯`, all separately published). Check per-word counts before trusting a style/material match
  rate, and offer a merged sweep of the specific terms when the generic one is thin.

Full dead ends, detail-page selector map and image-URL truth: `references/anonymous-routes.md`.

## Pipeline — two modes

Scripts live in `C:\Users\HC Development\taobao-scrape\` and are keyword-generic. Chunk long jobs:
`terminal` foreground returns near ~420s whatever timeout you pass.

### A. Raw fixed-count run — the default request shape

("`<keyword>` … get N unique items only, don't get more than N, don't curate, don't dedupe")

1. `python find_terms.py "<kw>" <variant> …` — one request per phrasing; a 149,954-byte fallback means
   that phrase has no page. If the literal keyword is published, use it and skip to 3.
2. If it isn't published, pick the stand-in by the keyword's **constraint**, not its style word:
   `python probe_rates.py "<kw>" <variant> …` fetches one page per candidate and counts titles matching
   the marker regex — default `单头|单线|小吊灯|床头|单杆`, or set `MARKER='金属|铁艺|全铜'` (material
   keywords), `MARKER='中古'`, `MARKER='日式|原木'` etc. to measure whatever the keyword actually
   constrains; the printed label stays "single-head" either way. Rates on one Bohemian keyword: 20/20
   for `波西米亚床头吊灯` vs 0/20 for the style-exact `波西米亚风吊灯`. Cost is one request per candidate;
   always worth it.
   - **Run probes from a `.py` file, never a `python -c` one-liner.** The card-payload regex contains
     `{` and escaped quotes that the shell mangles, and the failure mode is silent: it reports **0 cards
     on a page that actually serves 20**, so a published term looks dead and a whole keyword gets written
     off. Twice this session; the file-based probe returned 300 items both times.
   - **Latin-script keywords are case-sensitive in this index.** `artdeco吊灯` publishes while
     `ArtDeco吊灯` and `ARTDECO吊灯` both 404 — test lowercase before treating a Latin term as absent.
     Word order, by contrast, is ignored (see Route).
   - **Before treating a keyword as unindexed, probe compounds, not just reorderings.** A phrase can
     404 while its longer form publishes: `波西米亚落地灯` and ten variants 404'd, but
     `波西米亚落地灯客厅` (base + room word) and the generic shortenings `波西米亚灯` / `波西米亚地灯` each
     published. Test base+room, base+qualifier, and the shortened `<style>灯` family before reporting a
     structural ceiling.
   - **A published page can still ignore the query.** `cards=20` does not mean the phrase was answered:
     Latin loan terms can silently fall back to the generic fixture category — `artdeco落地灯` served 20
     real cards yet **0 of 300** swept titles contained the style token. Gate every term on its own
     page's distinctive-token rate before sweeping it (fetch one page, print titles) and treat under
     ~50% as unanswered. Beware tokenised compound matching: `装饰艺术台灯` "publishes" but matches 装饰
     and 艺术 *separately*, so its titles are unrelated modern-art lamps — require the contiguous phrase
     in the marker regex. (Full rule: `references/curation-traps.md`.)
   - **When a Western loan style has no indexed page for a fixture, substitute the market's own name for
     the idiom, never a fallback page.** The 1920s–30s Art Deco look is sold as `民国风` / `老上海` — those
     pages answer their own query at 20/20 while every artdeco phrasing 404s or falls back. State the
     strict-English-marker rate plainly (0/300), keep per-item `src_term` provenance so the substitution
     is auditable, and flag it as a naming decision the caller can veto or rename.
   - Some styles have only one or two published pages at all, and no phrasing that carries the
     constraint. That is a structural ceiling of the keyword, not a filtering choice — say so rather
     than quietly substituting a looser term.
3. `CAP=600 python collect_raw.py "<keyword as written>" "<English gloss>" <term> [term2 …]` — sweeps
   price bands low→high × `price-asc`/`price-des`, stops the instant CAP is reached, prints the raw
   profile. No curation, no dedupe; `num_iid` uniqueness is inherent to the payload, not a dedupe step.
   `price` must be **stringified** (the payload returns numbers) or the schema verifier fails.
4. `python verify_keyword_files.py "<file>.json"`, then `python check_file.py "<file>.json" 8` — the
   standing post-collection audit (parts/deposit/spam counts, price tail, shop-link sample at 4.5s
   pacing with punish/no-page/content classification). Run the script; do not re-implement it as a
   `python -c` one-liner, which loses nested quotes and dies mid-check.
5. **Report what raw mode hides**, unprompted:
   - *Fidelity* — give the **joint rate** (titles carrying the style word **and** the constraint marker),
     not just each separately: 26/300 and 298/300 describe very different files that both read as
     "~300 items". Break the style word down **per component word** — a regex built by stripping the
     fixture words from the search term matches only the contiguous form, and once under-reported
     300/300 as 179/300 because sellers write `现代 … 简约` split across the title. The same strip-list
     can also eat characters *inside* a multi-character word (`地中海` reduced to `地`, reporting the
     marker as matching 300/300 for a nonsense token), so **write the marker regex out per keyword**
     rather than deriving it from the search term.
   - *Price truncation* — the cap stops the sweep wherever it stops, so the file's ceiling is that band
     (measured ¥485 and ¥854 ceilings on keywords whose real range runs to ¥16k). It is the cheap-to-mid
     end of the keyword, not its full range. Offer a higher cap or a top-down sweep.
   - *What curation would have removed* — counts of deposit-worded (with their own price median — quote
     bands sit ~¥20 against a ¥100+ file median and inflate "cheap" listings), parts/bulb, spam,
     multi-head, and identical title+photo rows kept, plus distinct-shop count, max listings from one
     shop **and the top-5 shop share** (concentration is the axis that separates a market-wide file from
     a few factories' catalogs: 2 rows max per shop on one keyword vs 22 rows from a single shop on
     another).
   - *Real product count* — group by `(title, pic_url)` and report **distinct products vs listings**:
     300 listings can be 229 products, and one keyword had **96/300 rows from a single product family
     resold by 94 different shops** at near-identical prices. That is a supply finding, not a dedupe
     request — report it and offer a distinct-product cut as a separate file, leaving the raw one intact.
   - *New-inventory check* — diff `num_iid` against **every** existing keyword file, not just the
     nearest neighbour, and report NET NEW x/300: a file can look fine pairwise while the catalog
     already holds most of it (one keyword shared 170/300 with a single neighbour and 205/300 catalog-
     wide). The cross-file overlap is the "did this add anything" number the caller reads first; when
     net-new is under ~50%, offer a delta file of only the new ids.
6. If a curated file already exists for that keyword, write `OUT="<kw>_raw.json"` and say so — never
   overwrite a prior deliverable silently.

### B. Curated run

1. `python sweep_bands.py <pool.jsonl> <term> [term …]` (env `TARGET`) — or `list_cards.py "<kw>" 1
   cards.jsonl` for a single page.
2. **Judge every card** audibly: `curate_generic.py <pool> <keep> '<material-regex>'`. Never go straight
   from cards to saved; traps and their measured false-positive counts are in
   `references/curation-traps.md`.
3. `validate_generic.py <keep> <items>` — byte-validates each photo and stores `pic_md5`/`pic_dhash`/
   `pic_dims` in the same pass (image CDN, 6 workers; 1,441 images, 0 errors). No detail fetch needed.
4. `save_generic.py <items> "<keyword>" "<translation>"` — corroborated visual dedupe + schema write.
   For an exact-N target, score candidates and cap listings per shop instead of taking the first N
   (`select_wood_300.py` is the worked pattern); bench the rest in `_over_cap.jsonl`.
5. `verify_keyword_files.py`, and `backfill_hashes.py` to add hashes to older files (resumable sidecar).

Schema contract, accumulate semantics, verification checklist: `references/data-source-and-schema.md`.

## Depth: what "pages 1..N" means signed-out

`?page=N` is a no-op — it re-serves page 1 (12 param variants tested: `page`, `s`, `offset`, `pageNo`,
`begin`, `price`, `style`, `sort`). Diff two pages before ever promising depth.

- **`priceRange=<min>-<max>` is the real depth lever** (e.g. `?sort=price-asc&priceRange=70-80`).
  Measured: 18 bands on one keyword -> **323 unique items**, 100% new-item yield from the ¥70+ bands,
  every card carrying `shopName`/`shopId`. Bands are leaky at the edges (a `100-200` request returned
  items up to ¥426 — promo price vs the price used for banding), so treat the band as a *selector*,
  not a guarantee. Width-10 through the dense cheap territory, then widen (100-200, 200-300, 300-500,
  500-800, 800-1500, 1500-5000, 5000-20000). No narrower than width-10 — integer boundaries are not
  distinct server-side.
- **Other price param names do nothing**: `start_price`/`end_price`, `minPrice`/`maxPrice`,
  `priceMin`, `lowPrice`, `price=a-b`, `filter=price`, `vm=3` all returned the baseline set unchanged
  (verified by comparing the prices inside the returned payload). `priceRange` is the only one honoured
  — and note how close that came to a wrong ceiling: seven dead spellings were measured before an
  external doc named the live one. Before declaring any param, endpoint or route dead, exhaust the
  *names the site's own markup or documentation uses*, and verify by reading values out of the response
  rather than comparing page sizes.
- Sort axes (`default`/`credit-des`/`price-asc`/`price-des`) still reorder and partially re-select
  (`price-des` gave 20 items with 0 overlap vs baseline), but they are NOT the main breadth source;
  bands are. Under throttling sort windows collapse to the identical 20 — re-check before trusting.
- **Each phrase is its own cache, not a slice of a semantic category.** Measured `num_iid` overlap
  between near-identical keywords: `中古风吊灯` vs `中古吊灯` (one character apart) share **1 of 216**;
  `包豪斯吊灯` vs `包豪斯落地灯` share **0 of 259**; `包豪斯吊灯` vs `包豪斯单头吊灯` share 47/300. So phrase fan-out
  multiplies inventory with almost no diminishing return, and a new keyword's file never approximates
  its neighbour's — collect each published phrase on its own merits. After every collection, diff
  `num_iid` against the existing keyword files (local, zero requests) and report the shared count as
  the "did this add anything" number.
  - **The exception proves the rule, and it is the one that bites:** two *differently worded* phrases
    naming one real product community do overlap heavily — `轻奢吊灯` vs `水晶吊灯` share **79/300 (26%)**,
    versus 0–16% for every other pair. So a pair of keywords can describe the same market under two
    labels, and those files need cross-keyword dedupe that no other pair does. Expect it where a style
    word and a material word are sold interchangeably, **or where one phrase is the other minus a filler
    modifier** — `现代X` vs `现代简约X` pulled the same recall on 壁灯 (209/300) *and* 落地灯 (170/300), so
    warn before collecting that the second file will be mostly duplicates, and hand the caller the
    net-new delta count against the whole catalog.
  - **Check stand-in identity before collecting.** If a new keyword's published stand-ins are the same
    pages an existing file was built from, the new file is mostly a duplicate no matter how different
    the phrases look: two Art Deco keywords resolving to the same two pages shared **240/300**. Measure
    the overlap first and offer a supplement of only the new ids rather than shipping a redundant file.
  - **The fixture partition is strong but not absolute, and shared vocabulary is never the signal.**
    Distinct styles across fixtures share ~0, but generic modern-style words let the same seller
    cross-list one product as table *and* floor lamp: `现代台灯` vs `现代落地灯` share 25/300. The mirror
    case: `复古台灯` and `日式原木风台灯` both carry 复古 in ~150 titles and share **1** of 300 ids. Only
    `num_iid` overlaps are evidence; title-word overlap predicts nothing.
- For very large targets, combine: bands x a few near-synonym terms, dedupe by `num_iid`.
- Beyond that, depth requires a login (QR scan) or a data API — both excluded by the rules above.

## Curation essentials

Drop, with a printed reason: other fixture classes (吸顶/风扇/台灯/壁灯), parts (`替换|外壳|配件`),
commercial listings, fake-countdown spam (`剩3小时！`), placeholder/deposit prices, unparseable ad cards.
Apply a style filter **only when the keyword names a style**.

Traps that cost wrong batches before they were fixed (full list in `references/curation-traps.md`):
`台灯` matches inside `吧台灯`; `灯罩` disqualifies lamps that merely describe their shade; `设计师` is
filler, not a premium claim; multi-head titles often still sell a single-head variant; titles contain
NUL bytes; the same product is re-posted under many `num_iid`s.

## Dedupe and same-lamp price comparison

Merge gate that survives scrutiny — identical image bytes, or dHash 0, or (dHash ≤3 **and** title
bigram similarity ≥0.30). Uncorroborated hash matches go to `*_visual_review.jsonl` and **stay**.
Never collapse by model/design name: 35 "PH5" listings at ¥118–¥11,500 are supplier options, not
duplicates. Rules with measurements: `references/visual-dedupe.md`.

Same-lamp-cheaper across sellers cannot be found by search (guest pages expose no `同款/找相似/一品多商`
surface and `/list/product/<q>` only answers indexed phrases). It works **offline** by clustering the
corpus's own hashes: 790 items → 68 photo-identical groups → 26 with ≥15% price spread.
Measurements and tooling: `references/price-comparison.md`.

## Login-gated, always report as gaps

月销 (monthly sales), coupon pricing (`登录查看更多优惠`), cart/checkout, and the full variant/SKU table
with per-variant price and stock (see `references/variants-sku.md` for what the guest tier does leak).
If the user wants true pagination or image search, they scan the QR themselves
(`login.taobao.com/member/login.jhtml`) — never type or accept credentials or 2FA codes, and warn that
automating a logged-in session puts their account at risk.

**Partial-fill schema requests.** When the caller supplies the full entry schema but names only a few
fields to populate ("image, link, name, and price — the other data leave it blank"), fill exactly those
plus `num_iid` (it is the id inside the product link), set every other schema field to an empty string,
keep `query`/`timestamp`/`id`/`translation` per the schema, write to the standard per-keyword output
path, and verify by reading the file back with a per-item non-empty check on the filled fields. Report
the fidelity caveats unprompted (displayed-price truncation, card-render image size, which tab/route
the data came from).

**Logged-in browser route (user-directed only).** A single human-paced search on explicit instruction is acceptable (state the account-risk tradeoff in one line, then act); bulk collection stays on the anonymous route. Controller restarts PRESERVE the login — persistent profile + cookie restore at `sb-profiles\taobao-cdp` (verified close→relaunch), but refresh the cookie export (`save_cookies`) before any planned close. **Search-entry rule:** when the user says to use the search input and forbids URL/address-bar modification, the only compliant path is: native value setter + input event on `#q`, then navigate via the form's OWN `action` + `new URLSearchParams(new FormData(form))` (form-derived request, hidden fields included) — a hand-typed `s.taobao.com/search?q=` goto is forbidden under that instruction. Form mechanics (decorative box vs real form), isTrusted submit gates, the new-tab trap, pagination button clicks, per-page counts, hard-cap append rule, SERP DOM-extraction recipe, and field-labeling rules: `references/logged-in-route.md`.

## Legal / courtesy

Automated access violates Taobao ToS and sits behind Alibaba risk control. Keep volume low, never
check out, and label output as an anonymous-viewer snapshot. The keyless route carries no identity,
so worst case is a temporary IP throttle — keep it that way.

### C. Raw + deduped run — keyword-bank daily mode

("200 items per keyword, deduped, HTML gallery per category folder")

#### The 风 suffix pattern

When a style keyword ends in `风` + fixture (e.g. 波西米亚风壁灯), the index often 404s on the
full compound. **Drop the 风 suffix**: `波西米亚风壁灯` → `波西米亚壁灯`. This pattern holds across
all fixtures — probe the non-风 form first when the full compound returns 149,954 bytes.

**Updated Chinese terms in keyword bank (Dec 2026):** retro is now 美式复古 (was 复古),
contemporary is 后现代 (was 现代简约), Victorian is 维多利亚风 (was 英式复古),
coastal is 美式海岸风 (was 地中海风). These changes propagate to all fixture categories.

The daily Mon–Fri pipeline: read keywords from `taobao-scrape/Lighting Fixtures/keyword bank/Lighting Keywords.md`,
collect raw per term, **visual dedupe** (image hash + corroboration), write JSON + HTML gallery in a
category-named folder. Category processing order (user-specified): wall light → ceiling light →
floor lamp → table lamp → pendant light → chandelier → cluster chandelier.

Output is written to both the per-category root folder (`taobao-scrape/Wall Light/`, etc.) and the
consolidated `taobao-scrape/Lighting Fixtures/<Category>/` subfolder — the latter is the user's
primary review location.

**Focus on style keywords first.** The keyword bank has 371 keywords total (material + colour + style
per fixture). The user prefers to process **style keywords only** (112 total = 16 styles × 7 fixtures)
before material and colour keywords. See `references/style-keywords.md` for the full style keyword list,
Chinese mappings, known 404s, and stand-ins.

**Focus on style keywords first.** The keyword bank has 371 keywords total (material + colour + style
per fixture). The user prefers to process **style keywords only** (112 total = 16 styles × 7 fixtures)
before material and colour keywords. See `references/style-keywords.md` for the full style keyword list,
Chinese mappings, known 404s, and stand-ins.

1. **Read the keyword bank.** Parse `taobao-scrape/Lighting Fixtures/keyword bank/Lighting Keywords.md`
   to extract `(english_name, chinese_term, category)` tuples. Category maps to output folder name
   (e.g. "Wall Light" → `taobao-scrape/Wall Light/`).
2. **Find published term.** `python find_terms.py "<chinese>"` — if 149,954 bytes, probe variants:
   `python probe_rates.py <variant1> <variant2> …` and pick the highest marker rate.
   Run probes from a `.py` file, never a `python -c` one-liner (shell mangling returns 0 cards).
3. **Collect raw.** `CAP=600 python collect_raw.py "<English name>" "<chinese>" <term> [term2 …]`
   — sweeps price bands low→high × `price-asc`/`price-des`. CAP=600 is the **minimum baseline**
   (visual dedupe typically removes 5–14% of title-unique items, so 600 raw → 280–430 after dedupe).
   If the keyword has a known ceiling (from prior runs), use CAP=800+.
4. **Visual dedupe (full pipeline).** `python backfill_visual_dedupe.py --file "<keyword>.json"`
   — downloads images, computes md5 + dHash, applies corroboration-tier dedupe:
   - Same md5 → drop
   - dHash ≤4 + (title sim ≥0.35 OR price within 20%) → drop
   - dHash ≤12 + title sim ≥0.55 → drop
   - dHash ≤16 without corroboration → **keep**, flag for review
   - No image hash → fall back to exact-title dedupe only
   Outputs `<keyword>_deduped.json` and regenerates the HTML gallery.
   **Never use title-only dedupe for the daily pipeline** — white-background product shots collide
   across different lamps, and same-product-different-title listings survive title-only dedupe.
If deduped < N: top up. Re-collect with `CAP=600` using the same term (the band sweep
   continues from where it left off, pulling wider price ranges). Re-run visual dedupe on the union.
   Repeat until N reached or keyword ceiling is confirmed. Report the exact ceiling number — never
   ship a file below target without stating it's a ceiling, not a choice. **Default target is 100
   final items per keyword** (updated from 200 on 2026-12-03).
6. **Cap at 200 and generate HTML gallery.** Already done by the dedupe script.
7. **Report.** Print raw → unique → final count, removal kinds, and gallery path.

**Generated keywords require manual verification before use.** The `keyword_generator.py` output
(`Generated Keywords.md`) is a hypothesis pool — many style × material × fixture combinations 404
on Taobao (~60% miss rate measured). The user verifies keywords manually and moves confirmed ones
to `Lighting Keywords.md`. **Never auto-add generated keywords to the processing pool.**

**Chinese keyword verification: validate fixture + style fidelity before sweeping.** A Chinese term
can be published (20 cards) yet return wrong fixtures or miss the style word entirely. Before any
sweep, fetch one page and check:
- **Fixture match:** count how many titles contain the target fixture word (壁灯/吊灯/落地灯/台灯/吸顶灯).
  Under ~80% means the page mixes fixture types — acceptable for raw (dedupe filters) but flag it.
- **Style match:** count how many titles contain the style/material word (not the fixture noun).
  Under ~50% means the page silently falls back to a generic category — do NOT sweep that term;
  probe variants until you find one scoring ≥50%.
- **Stand-in naming rule:** when `X风壁灯` 404s (style word + 风 + fixture), try `X壁灯` (drop 风).
  Measured: `波西米亚风壁灯` 404 → `波西米亚壁灯` published at 20/20 style match. Same pattern for
  other long style compounds with 风 — the index often drops the 风 suffix. See
  `references/style-keywords.md` for the full known-404 table.
- **Cross-fixture contamination is normal:** a `壁灯` keyword may return items that also mention
  `吊灯` or `吸顶灯` in the title (sellers list one product under multiple fixture types). 20/20
  containing the target fixture word is the gate; secondary mentions are acceptable.

**Dedupe yield measurement.** Exact-title dedupe yield varies by keyword density:
- Broad style keywords: 77–89% unique (385–447 from 500 raw)
- Narrow/niche style keywords: ~33% unique (159 from 480 raw)
- CAP=500 covers most keywords; narrow ones need CAP=600+ or related-term merge to reach 200.

**Timing per keyword (measured):** find_terms (~5s) + collect_raw CAP=600 (~4 min at 3.5s spacing) +
visual dedupe (~30–60s for image download + hash) + gallery (~5s) = ~5 min. With 1-min inter-keyword
pause: ~6 min/keyword. Realistic daily throughput: 5–8 keywords; safe with room for other tasks:
5 keywords/day.

**Automation scripts** (used by daily cronjob):
- `scripts/daily_processor.py` — reads keyword bank, processes 5 keywords/day, tracks state in
  `daily_state.json`, outputs JSON + HTML per category folder. Env: `KEYWORDS_PER_DAY`, `CAP`.
- `scripts/keyword_generator.py` — generates style × material × fixture combinations not yet in
  the bank. Output: `keyword bank/Generated Keywords.md`. Runs weekly to expand the keyword pool.

**collect_raw.py pacing:** `time.sleep(3.5)` between requests (updated from 2.4s). 1–3s survived
~1,200 requests but 3.5s is the daily-automation baseline. Any response under 4KB = punish page;
cool off 40s and end the pass.

**Inter-keyword pause:** 300s (5 minutes) between keywords in the daily pipeline. The 60s pause
was insufficient — ~2,500 requests across a full day's run still triggers the punish wall even at
3.5s per-request spacing. At 5 min gaps, ~3–5 keywords/day is safe.

## Files

- See `browser-exec-operations` (web category) for wiring a proxy into these
  urllib-based scripts and for `browser_exec`/CDP tool mechanics generally —
  not duplicated here.
- `references/anonymous-routes.md` — dead ends, host/param probes, browser fallback, detail-page selectors, image-URL truth, why no spec-table side door exists
- `references/curation-traps.md` — every judging trap, with the measured false-positive counts
- `references/data-source-and-schema.md` — entry/item schema contract, accumulate rules, verification checklist
- `references/visual-dedupe.md` — hash tiers, corroboration gates, topping up after dedupe
- `references/price-comparison.md` — same-lamp search results (failed) and the offline clustering that works
- `references/variants-sku.md` — guest-surface matrix for variant/SKU data, extraction hygiene, Onebound-mirroring field names, reusable scripts
- `references/logged-in-route.md` — user-directed logged-in CDP route: form mechanics, isTrusted gates, new-tab trap, SERP DOM extraction, labeling rules
- `scripts/daily_processor.py` — daily automation: reads bank, processes 5 keywords/day, tracks state
- `scripts/keyword_generator.py` — weekly keyword expansion: style × material × fixture combinations
- `scripts/backfill_visual_dedupe.py` — full visual dedupe (image hash + corroboration) for any raw or title-deduped JSON; also regenerates gallery
- `scripts/html_gallery.py` — responsive card-grid HTML gallery generator for any deduped keyword JSON
