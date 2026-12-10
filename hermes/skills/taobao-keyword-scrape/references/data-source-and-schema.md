# Output schema, accumulate semantics, verification — and why we don't use data APIs

## Data source decision

| Source | Verdict | Why |
|---|---|---|
| Caller's paid API (Onebound `item_search*`) | **excluded by the caller's rule** | also expired: `Key[…]已过期`; its 30× transient retry loop makes one page take 2m38s and look like a hang |
| Official Taobao TOP API | not used | requires registered app + merchant/ISV agreement |
| Anonymous `/list/*` + `/list/item/*` HTML | **in use** | robots.txt allows `/list/*`; page ships `index,follow` + canonical + JSON-LD |
| Signed-in session (QR) | only on explicit user request | account-level risk-control exposure; automating it can freeze the account |

Reading a project's docs for its expected output shape is fine; importing its modules to fetch or
save is not (that includes `src/search_history.py`, whose `upsert_matching` writes the app's own
`saved_data/search_history.json`).

## Output contract (one file per keyword)

`C:\Users\HC Development\taobao-scrape\<keyword as the user wrote it>.json` — a JSON array holding
one entry:

```json
[{ "id": "43a16a3670fa", "query": "Modern Pendant Light",
   "items": [{ "num_iid": "796149607328",
               "title": "客厅卧室餐厅灯吊灯现代简约大气轻奢高级感家用护眼高端中山灯具",
               "pic_url": "https://img.alicdn.com/imgextra/O1CN01QgDp9L…-2-yinhe.png",
               "price": "180",
               "detail_url": "https://item.taobao.com/item.htm?id=796149607328" }],
   "timestamp": 1792398377.4, "translation": null }]
```

- All five item fields are **non-empty strings**; `num_iid` is the numeric id from the PDP SSR blob
  (never invented, never re-encoded from a token).
- `price` is carried as the search result gave it (`.disc-price`), as a string. Prefer PDP
  `itemPrice.promotionPrice` when comparing prices, and note `hasRangePrice:true` means the headline
  figure is a floor.
- `detail_url` is the canonical `item.taobao.com/item.htm?id=<num_iid>` string taken from the page's
  own link (its review block), not synthesised.
- `translation` = English gloss when the query is Chinese, `null` when it is already English.
- Accumulate: re-running a keyword appends into the same entry/file, deduped by `num_iid`; keep the
  entry `id`, bump `timestamp`. Never silently replace unless told to redo that keyword.
- UTF-8, literal Chinese (`ensure_ascii=False`), indent 2.

## Verification checklist

- [ ] Printed counts equal counts read back from the file (`verify_keyword_files.py`).
- [ ] Two pages' token sets diffed before any multi-page claim.
- [ ] Every `pic_url` byte-validated (>1.5KB, not 2×2/1×1 stubs).
- [ ] Placeholder/deposit prices excluded or flagged; medians computed without them.
- [ ] Dropped cards listed with reasons; dedupe sidecars written, not discarded.
- [ ] `\uXXXX` escape count is 0 and CJK characters are literal.
- [ ] Overlap with the caller's pre-existing data reported, not hidden.
- [ ] Report names the fields NOT captured (月销, coupon price) and the method's ceiling (~20/window).

## Known counts from real runs

| keyword | pool | curated | saved (post-dedupe) |
|---|---|---|---|
| 包豪斯落地灯 | 281 | 266 (+5 restored) | 259 |
| 法式中古风吊灯 | 318 | 252 | 229 |
| 丹麦中古吊灯 | 371 | 252 | 226 |
| 中古风小吊灯 | 312 | 252 | 216 |
| 中古吊灯 | 318 | 252 | 216 |
| 中古风单头吊灯 | 287 | 252 | 210 |
| Modern Pendant Light | 59 | — | 35 |
| 金属枝形吊灯 / 玻璃吊灯 (page 1 only) | 20/20 | 20/18 | 20/18 |
