# Logged-in Taobao browser route (user-directed only)

Depth for searches run through the persistent `sb_cdp` SeleniumBase controller window — used only when
the user explicitly directs a logged-in search. Bulk collection stays on the anonymous route.

## Gate and risk
- A single human-paced search on explicit instruction is acceptable: state the account-risk tradeoff in
  one line, then act. Never type or accept credentials/2FA; the user logs in themselves.
- Controller boots are persistent: `user_data_dir` profile + cookie restore at
  `sb-profiles\taobao-cdp` keep the login across close→relaunch (verified end-to-end). Refresh the
  export before planned closes via the `save_cookies` op; if the controller is already hung, export
  directly with CDP `Storage.getCookies` on the live debug port. Still check `state` for account/member
  pages before killing any controller whose window holds a live session.

## Form mechanics (www.taobao.com PC homepage)
- The search box on `i.taobao.com/my_itaobao` is DECORATIVE — its form action points at the homepage.
  The real form lives on `www.taobao.com` (action `s.taobao.com/search`, GET, hidden fields
  `commend/search_type/sourceId/ssid/ie/initiative_id`).
- Synthetic Enter keydown, 搜索-button `.click()`, and `requestSubmit()` are all isTrusted-gated and get
  preventDefault'd. Working submit path: set the input value (native setter + `input` event), then
  serialize the form's own action + `new URLSearchParams(new FormData(form))` into `location.href`.
- NEVER `form.submit()` — it opens a NEW tab the controller stays blind to. Keep all work in the
  controlled tab; to recover an already-spawned search, `goto` the same results URL
  (`https://s.taobao.com/search?q=<urlencoded>`) in the controlled tab — same query, fresh page view.
- The SAME native-setter + FormData-serialization path works from the SERP's own header bar
  (`#q` on `s.taobao.com/search`), not just the homepage — this is the way to honor "use the search
  bar, no address bar, no URL typing": read `f.action` + `new URLSearchParams(new FormData(f))` and
  set `location.href`. The resulting URL carries the form's hidden fields (`initiative_id=tbindexz…`,
  `commend=all`) — cite those params as the proof the navigation was form-driven when the user asks
  for page-only mechanics.

## SERP DOM extraction (`s.taobao.com/search`)
- NO embedded card JSON here (unlike the anonymous `/list/product/` route) — extract from the DOM.
- ~47 product cards are already present at load; no scrolling needed for first-N pulls.
- Product anchors: `a[href]` containing `item.htm?id=` + digits; collapse only CONSECUTIVE same-id anchors (one card = several anchors) — do NOT dedupe by product id: "all items" means every card in page order, repeated listings kept.
- Card container: the anchor walked up ≤6 parents until innerText length ≥25 chars.
- Title: longest innerText line that contains no ¥/￥ and is <120 chars.
- Price: digit-run scan starting after the first ¥/￥ index in the card text (displayed figure,
  integer-truncated — same truncation the schema example shows).
- Image: `img.src`; when it starts with `data:` fall back to `data-src`. These are 580×580 search-card
  renders, not the original uploads — label them as such.
- Controller eval-expr hygiene: write ¥/￥/newline as `String.fromCharCode(165)`/`(65509)`/`(10)` and
  avoid regex backslash escapes entirely (digit-run scan instead of `\d`) — backslashes are mangled in
  transit to the PTY controller and fail as protocol-layer 'bad json' errors.

## Pagination (in-tab, no address bar)
- Page-number buttons accept synthetic DOM clicks — unlike the search box, there is NO isTrusted gate:
  find `button` with trimmed `innerText` equal to the target number and className containing `next-btn`,
  call `.click()`. The URL updates to `page=N` by the site's own JS, scroll resets to top, and the item
  set swaps (verify: first `num_iid` differs from the previous page). The arrow-style next buttons have
  empty text (class `... next`) — click by page number, it's unambiguous.
- Page sizes VARY: measured 47 (p1), 39 (p2), 40 (p3). If the item count doesn't grow after two
  to-bottom `hscroll` passes, that IS the full page — not a lazy-load failure.
- The same `num_iid` can appear on multiple pages (measured 1 dup across p1/p2) — dedupe by id ONLY when merging pages into ONE file (record `pages: [1,2,3]`); per-page files keep every card as served.
- NAVIGATION RACE: right after a form-submit or pager click, `document.title` can be empty and the URL stale — asserting immediately fails a SUCCESSFUL navigation. Poll `location.href` every ~1.5s until it contains the expected marker (percent-encoded query, or `page=N`), then proceed; only assert after the poll succeeds.
- **Hard-cap rule:** when the user names a total ("stop when you got a total of 100, don't get any
  more"), append exactly up to the cap, DISCARD the remainder of the page that overshoots, and do not
  touch further pages once the cap is hit. Report appended-vs-discarded counts so the cutoff is auditable.
- **First-N then all:** when a saved file holds the first N items and the user then asks for "all the
  items in that page", re-extract the full plateaued page, dedupe-append onto the existing list (the
  first N stay in order — they ARE the page prefix), and update `total_on_page`. Do not rewrite the
  file from scratch; the already-verified rows are the deliverable's head.

## Badge flagging (standing user rule)
- The user supplies keyword + English translation ("X and the english is Y"). Search the Chinese as given; flag each item whose title does NOT express the TRANSLATION's concept (product noun excluded). Substring checks only — NEVER regex. Per item: `"badge": "⚠无<concept>"` when missing, `""` when present.
- Verified surface forms (Chinese title "expresses" the concept if it contains any): minimalist → 极简 / 简约 / 极简主义 / minimalist · scandinavian → 北欧 / 斯堪的纳维亚 / scandinavian · middle century → 中世纪 / 中古 / 世纪中叶 · bohemian → 波西米亚. A literal-only check on the query's spelling FALSE-FLAGS (极简 query, sellers write 简约) — always match surfaces, and surface lists grow with user corrections.
- Disclose ambiguous surfaces: bare 中古 also means "secondhand", not only mid-century — state acceptance to the user so they can veto.

## Controller-less driving (controller died, Chrome alive)
- The controller process gets reaped between turns but its Chrome often SURVIVES with its debug port. Full read-WRITE driving works without relaunch: find the port via wmic chrome commandline filtered by `sb-profiles` (port changes every launch, never reuse), GET `/json/list`, pick the `s.taobao.com` page target, connect its `webSocketDebuggerUrl`, and run `Runtime.evaluate` (returnByValue) for search-submit, scroll steps, and extraction — the whole capture pipeline runs this way.
- execute_code kernel state (WS url, extractor JS strings) does NOT survive across turns — re-discover port + target + rebuild the extractor in the SAME cell before use; a NameError on stale vars means the kernel was recycled, not the browser.

## Labeling
- The logged-in feed exposes 付款人数 counts and 优惠后 discounted prices — fields the guest tier hides.
  Label any such output as a logged-in snapshot; never mix it into anonymous-route files.
