# Accessing Taobao product listings without an account

Verified 2026-10-19 with a clean browser session (no cookies, no login). Keyword `手机壳` returned
20 listings, and its product detail page opened anonymously with shop name, SKU options and reviews.

---

## A. Manual route (do it in any browser)

### 1. Skip the normal search page

```
https://s.taobao.com/search?q=<keyword>     ← login + bot walled, do not use
```

The page loads only a client-side shell and the results area stays stuck on `加载中...`, because the
results XHR (`h5api.m.taobao.com` mtop) is intercepted by an `x5sec` / baxia `_____tmd_____`
punish-captcha iframe. Nothing you wait for will appear.

### 2. Use the overseas server-rendered catalogue instead

```
https://www.taobao.com/list/product/<中文关键词>.htm
```

- Paste the Chinese characters straight into the address bar; the browser URL-encodes them
  (`手机壳` → `%E6%89%8B%E6%9C%BA%E5%A3%B3`).
- `https://world.taobao.com/product/<中文关键词>.htm` is the same page in Traditional Chinese, and it
  adds a local-currency estimate column.
- Page title confirms it worked, e.g.
  `手机壳 - Top 1万件手机壳 - 2026年10月更新 - 淘宝Taobao｜天猫Tmall`.

### 3. Wait — do not refresh

Rendering is server-side but slow on a cold keyword: roughly **15–35 seconds**.

If instead you end up on `https://world.taobao.com/?spm=a21wu.taglist-404-301…` with no products,
Alibaba risk control demoted your IP/session for pacing too fast. **Cool off 30–60 seconds**, then
retry. Repeated refreshes extend the demotion.

### 4. What the grid gives you

Exactly **20 cards per keyword**, each with:

| Field | Example |
|---|---|
| Title | 【新款18勃艮第红色】图拉斯雪雾适用iPhone18 |
| Price (CNY) | ¥116 |
| Local-currency hint | 约PHP ₱1145 |
| Rating | 4.8 |
| Promo line | 特价秒杀 / 国家补贴 / 政府补贴 / 超级立减活动价 |

Beware **anchor listings**: Apple/华为 items listed at ¥999 or ¥9999 sit in the same grid and will
skew any price range you compute (5 of 20 in the `耳机` sample).

### 5. Open a product — this part is not login-gated

Clicking a card takes you to:

```
https://www.taobao.com/list/item/<base64-token>.htm
```

The token is an encrypted item id, so you cannot construct it from a numeric `id=` you found
elsewhere — collect it from a catalogue page.

Detail pages anonymously expose **more than the list page**:

- Shop name and three service scores: `图拉斯数码旗舰店`, 物流服务 4.8 / 服务 4.8 / 商品描述 4.7
- Full SKU/variant options: `适用手机型号:iPhone 18 Pro Max;颜色分类:【雪雾 | 焕新紫 | 磁吸款】…`
- User reviews with dates and text (usernames masked as `***`)
- ~26 gallery images
- Category breadcrumb: `首页 > 阿里B2C商城 > 手机及配件 > 手机配件 > 保护套/硅胶套`

### 6. What stays login-only

- Monthly sales counts (月销)
- Coupon/discount pricing — the page shows `登录查看更多优惠`
- Cart and checkout entirely

### 7. Params not worth trying signed out

- `?page=2` returns **the same 20 items** as page 1 — there is no deep pagination for anonymous
  visitors (proved by URL-set equality: 40 fetched rows deduped to 20).
- `?sort=sales-des`, `minPrice` / `maxPrice` exist in the filter bar but frequently 404 unsigned.

---

## B. Automated route (scripted)

Two bugs that cost real debugging time:

1. **Poll for cards; never trust a fixed sleep.** A 5–13s `sleep` repeatedly returned 0 rows on pages
   that actually held 20 cards.
2. **Keep the extraction expression bare.** Wrapping it in `(() => { … })()` returns an empty object
   here even when the cards exist; the same expression without the wrapper returns the rows.

```python
import time

goto_url("https://www.taobao.com/list/product/%E8%80%B3%E6%9C%BA.htm")   # 耳机
for _ in range(22):                                   # poll up to ~66s
    if js("document.querySelectorAll('a.item').length"):
        break
    time.sleep(3)

rows = js(
    "Array.from(document.querySelectorAll('a.item')).map(a => {"
    "const g=s=>{const e=a.querySelector(s);return e?e.innerText.trim():null};"
    "return {title:g('.item-title'),price_cny:g('.disc-price'),"
    "local_price:g('.local-price'),rating:g('.rate-score'),"
    "attrs:g('.attrs-box'),url:a.href.split('?')[0]};})")
```

Selectors: cards `a.item` (inside `.goods-list-grid`), then `.item-title`, `.disc-price`,
`.local-price`, `.rate-score`, `.attrs-box`.

Detail-page selectors: `.item-title`, `.price-box` / `.price`, `.shop-title` / `.shop-area`,
`.sku-info`, `.rate-list` / `.rate-container`, `.breadcrumb-list`.

**Pacing:** 12–25s between catalogue pages, 10–20s between detail pages. Write rows to a file per
page and read it back to dedupe and count — don't aggregate from memory.

---

## Dead ends already tested

| Route | Result |
|---|---|
| `s.taobao.com/search?q=` | empty shell, `x5sec` punish-captcha iframe |
| `world.taobao.com/search?q=` | redirects to `s.taobao.com` (same wall) |
| `world.taobao.com/search?q=&country=US` | Tengine `404 Not Found` |
| `sg.world.taobao.com/search?q=` | 9-character empty body |
| `guangtao.taobao.com` | renders logged-out but exposes no static item links |

---

## Legal note

Automated access is against Taobao's Terms of Service and sits behind Alibaba risk control. Keep
volume low — a few keywords, one page each — never purchase or check out, and label any output as an
anonymous-viewer snapshot: 20 items per keyword, no monthly sales.
