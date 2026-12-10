# Hermes Implementation Guide — Low-Bandwidth Taobao Scraper (Links-Only Proxy + Regular-IP Images)

> **Instructions for Hermes (`@HCurator_bot`):** Read and apply every step below to `C:\Users\HC Development\taobao-scrape\` and `C:\Users\HC Development\AppData\Local\hermes\scripts\`, then run the Verification Commands at the bottom and report the exact output.

---

## Core Design Rule (Dev Cost-Saving Contract)

1. **Links & metadata ONLY through the proxy (never images or videos):**
   - Taobao keyword scraping runs on **Pure-HTTP** (`www.taobao.com/list/product/<kw>.htm` with automatic fallback to `world.taobao.com/product/<kw>.htm`).
   - It extracts only embedded JSON card fields (`num_iid`, `title`, `price`, `pic_url` **link**, `detail_url` **link**, `shop_name`, `shop_id`, `shop_url`). Zero images, videos, fonts, CSS, or JS are ever fetched over the proxy.
2. **Regular / Direct IP for ALL image downloads and normal traffic (0 B proxy):**
   - `img.alicdn.com` is an open image CDN with no anti-bot wall.
   - All image hashing / visual dedupe downloads (`daily_processor.py`, `backfill_visual_dedupe.py`, `backfill_hashes.py`) and shop-link checks (`check_file.py`) MUST use an isolated direct opener `urllib.request.build_opener(urllib.request.ProxyHandler({}))` so they **always use the machine's regular IP** and burn **0 bytes** of paid proxy traffic — even if `HTTP_PROXY`, `HTTPS_PROXY`, or `TAOBAO_PROXY_MODE=proxy-only` is set.
   - **Never call `urllib.request.install_opener(...)` globally**, because a global proxy opener leaks ~40–60 MB/keyword of `img.alicdn.com` downloads through the paid proxy.
3. **`Accept-Encoding: gzip, deflate` on all Taobao HTML fetches:**
   - Drops each list page from **~111 KB uncompressed → ~35.7 KB wire** (**-67.2%** proxy bandwidth).
   - Total proxy cost per keyword (~20 band/sort requests): **~0.71 MB/keyword (~1,400 keywords per 1 GB)** instead of ~42–110 MB/keyword (**~98.5% savings**).
4. **Proxy-Only HTML Routing by Default (`mode = proxy-only` in `settings.ini`):**
   - Taobao HTML visits (`www` → `world`) route through the configured HTTP proxy pool by default (gzipped ~35 KB/page, links/metadata only, auto-rotating sessions on punish).
   - **ALL image/asset link downloads (`img.alicdn.com`) ALWAYS stay on the regular direct IP (`0 B` proxy)**!
   - Optional: set `mode = direct-first` or `direct-only` in `settings.ini` if you want direct IP for HTML too.
5. **If Browser Mode (Playwright / SeleniumBase CDP) is ever used over a proxy:**
   - Block all **images, videos, HLS streams, fonts, and media CDNs** at the network layer BEFORE page load so the browser only loads HTML/text and extracts links (`detail_url`, `pic_url`). Download `pic_url` images afterward using the regular IP.

---

## Step 1 — Update `C:\Users\HC Development\taobao-scrape\proxy_config.py`

Replace `proxy_config.py` so it implements:

1. **No global `install_opener()`** (keep `def install(): return` only as a no-op for backwards compatibility).
2. **Two separate openers:**
   - `_DIRECT_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))` → `get_direct_opener()`
   - Per-proxy cached opener → `get_proxy_opener(proxy_url)` using `urllib.request.ProxyHandler({"http": url, "https": url})`
3. **Gzip headers + transparent decompression:**
   - Include `"Accept-Encoding": "gzip, deflate"` in `DEFAULT_UA`.
   - Decompress `gzip` (`gzip.decompress`) and `deflate` (`zlib.decompress`) in `_read_decoded(resp)` and record `(decoded_text, wire_bytes, raw_bytes)`.
4. **Correct Taobao list URLs (no `/list` on `world.taobao.com`):**
   - `www`: `https://www.taobao.com/list/product/{urllib.parse.quote(kw, safe="")}.htm`
   - `world`: `https://world.taobao.com/product/{urllib.parse.quote(kw, safe="")}.htm`
5. **Punish detection (`is_punish_page(html, final_url)`):**
   - True if `len(html) < 4000` OR any of `"_____tmd_____"`, `"x5secdata"` in `html[:4000].lower()`, OR `"/punish"` in `final_url.lower()`.
6. **Proxy pool loading & rotation (`load_proxy_pool()`):**
   - Load from `TAOBAO_SCRAPE_PROXY`, or `TAOBAO_PROXY_FILE` (default `<base_dir>/proxies.txt` if present), or `PROXYON_USER`/`PROXYON_PASS` (+ `PROXYON_HOST=resi.proxyon.io`, `PROXYON_PORT=1111`).
   - Accept `user:pass@host:port`, `http://user:pass@host:port`, or `host:port:user:pass`.
   - Reject `socks*` entries and auto-rewrite `resi.proxyon.io:2222` (SOCKS5) → `resi.proxyon.io:1111` (HTTP).
   - Keep credentials out of `.py` files and out of logs (mask as `proxy:<session_tail>@host:port`).
   - On punish/error from a proxy session, mark it burned in `_BURNED_PROXIES` and rotate immediately to the next session (up to `TAOBAO_MAX_PROXY_ROTATIONS`, default `4`).
7. **Direct-only helpers:**
   - `fetch_image_direct(url, headers=None, timeout=15) -> bytes`: uses `get_direct_opener()` (regular IP only, 0 B proxy).
   - `fetch_url_direct(url, headers=None, timeout=30) -> tuple[str, str]`: uses `get_direct_opener()` with `gzip` (regular IP only, 0 B proxy).
8. **Bandwidth telemetry (`get_bandwidth_stats()` / `format_bandwidth_summary()`):**
   - Track `proxy_html_reqs`, `proxy_html_wire_bytes`, `direct_html_reqs`, `direct_html_wire_bytes`, `image_direct_reqs`, `image_direct_bytes`, `last_via`.
9. **Browser / CDP asset-blocking helpers:**
   - `BLOCKED_RESOURCE_TYPES = frozenset({"image", "media", "font"})`
   - `BLOCKED_MEDIA_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".svg", ".ico", ".avif", ".bmp", ".mp4", ".webm", ".m3u8", ".ts", ".flv", ".mov", ".m4v", ".mp3", ".aac", ".woff", ".woff2", ".ttf", ".eot", ".otf")`
   - `BLOCKED_MEDIA_HOSTS = ("img.alicdn.com", "gw.alicdn.com", "cloud.video.taobao.com", "video.taobao.com", "tbm-auth.alicdn.com", "log.mmstat.com", "gm.mmstat.com", "fourier.taobao.com")`
   - `get_cdp_blocked_url_patterns(block_stylesheets=False)` → returns wildcard list for CDP `Network.setBlockedURLs`.
   - `attach_playwright_asset_blocker(page, block_stylesheets=False)` → installs `page.route("**/*", ...)` that calls `route.abort()` on all blocked resource types, media extensions, and media hosts BEFORE proxy transfer.

---

## Step 2 — Wire Gzip & Bandwidth Reporting into All Collector/Probe Scripts

In `C:\Users\HC Development\taobao-scrape\`:

1. **`collect_raw.py`:**
   - Set `UA = dict(proxy_config.DEFAULT_UA)` (so `Accept-Encoding: gzip, deflate` is sent).
   - Keep `proxy_config.fetch_list_page(kw, qs=qs, headers=UA, timeout=35)`.
   - Print `proxy_config.format_bandwidth_summary()` at exit (both on success and when `0` items collected).
2. **`find_terms.py`:**
   - Set `UA = dict(proxy_config.DEFAULT_UA)`.
   - Print `proxy_config.format_bandwidth_summary()` after `published (...)`.
3. **`probe_rates.py` & `list_cards.py`:**
   - Set `UA = dict(proxy_config.DEFAULT_UA)` and call `proxy_config.fetch_list_page(...)`.

---

## Step 3 — Force Regular Direct IP for ALL Image Hashing & Shop Checks (0 B Proxy)

1. **`taobao-scrape\daily_processor.py` AND `AppData\Local\hermes\scripts\daily_processor.py`:**
   - Create module-level `_DIRECT_IMG_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({})) if HAS_PILLOW else None`.
   - In `compute_image_hashes()`, replace `urllib.request.urlopen(req, timeout=15)` with `_DIRECT_IMG_OPENER.open(req, timeout=15)`.
   - Ensure `resolve_keyword_bank()` checks `Lighting Fixtures\keyword bank\Lighting Keywords.md` first (fallback to `keyword bank\Lighting Keywords.md`).
2. **`taobao-scrape\backfill_visual_dedupe.py` AND `AppData\Local\hermes\scripts\backfill_visual_dedupe.py`:**
   - In `compute_hashes()`, download images via `proxy_config.fetch_image_direct(url, headers=IMG_UA, timeout=15)` (fallback `_DIRECT_IMG_OPENER.open(...)`).
3. **`taobao-scrape\backfill_hashes.py`:**
   - In `work()`, download images via `proxy_config.fetch_image_direct(url, headers=UA, timeout=25)` (fallback `_DIRECT_IMG_OPENER.open(...)`).
4. **`taobao-scrape\check_file.py`:**
   - Fetch shop-link sample pages via `proxy_config.fetch_url_direct(it["shop_url"], headers=UA, timeout=30)` (regular IP, gzipped).

---

## Step 4 — Browser / CDP Image & Video Blocking Recipe (When Browser Mode Is Used)

Whenever a workflow opens Playwright or SeleniumBase Chrome through a proxy:

### Playwright (Python)
```python
import proxy_config

# Attach BEFORE page.goto() so images/videos/fonts are aborted before proxy transfer
counters = proxy_config.attach_playwright_asset_blocker(page, block_stylesheets=False)
page.goto(url, wait_until="domcontentloaded", timeout=30000)
# Extract links/text only (detail_url, pic_url, title, price) from DOM
# Download pic_url images later using regular direct IP:
img_bytes = proxy_config.fetch_image_direct(pic_url)
```

### SeleniumBase / Pure CDP (`Network.setBlockedURLs`)
Before `Page.navigate`, send these two CDP commands on the page target WebSocket:
```python
import proxy_config

await cdp_send("Network.enable", {})
await cdp_send("Network.setBlockedURLs", {
    "urls": proxy_config.get_cdp_blocked_url_patterns(block_stylesheets=False)
})
```
Chrome drops all `.jpg/.png/.webp/.gif/.mp4/.m3u8/.webm/.woff2` and `img.alicdn.com` / `video.taobao.com` requests locally before opening proxy tunnels, saving **85–95%** of browser proxy traffic while keeping all `pic_url` and `detail_url` links intact in the DOM.

---

## Step 5 — Proxy & Scraper Config (`settings.ini`)

- Copy `C:\Users\HC Development\taobao-scrape\settings.example.ini` to `C:\Users\HC Development\taobao-scrape\settings.ini` (git-ignored) and set `[proxy]` (`mode`, `proxy`, or multiline `proxies`) and `[scraper]` defaults (`cap`, `target`, `keywords_per_day`, `style_only`).
- `proxies.txt` is also still supported as a fallback if present.
- **Protocol:** Must be **HTTP IPv4** (e.g. `resi.proxyon.io:1111`).
  - Do **NOT** use SOCKS5 port `2222` with `urllib`.
  - Do **NOT** use IPv6-only proxies (`*.ipv6.proxyon.io`) — `world.taobao.com` has no IPv6 (`AAAA`) record.
- **Routing precedence:** Environment variables (`TAOBAO_PROXY_MODE`, `TAOBAO_SCRAPE_PROXY`, `TAOBAO_SCRAPE_NO_PROXY`) override `settings.ini` when set.
  - Default (`mode = proxy-only`): routes Taobao HTML visits through the proxy pool; **all image downloads (`img.alicdn.com`) still use regular direct IP (`0 B` proxy)**.
  - Optional (`mode = direct-first`): uses regular IP first for HTML too, failing over to proxy only if direct is punished.
  - Optional (`mode = direct-only`): regular IP only.
- **Tested warning on Proxyon PH peers:** Live probing on 2026-12-10 showed 0/20 `country-ph` Proxyon residential sessions passed `world.taobao.com` (pre-flagged). Before buying/loading more proxy traffic, test 1 session each of non-PH Asia countries (`country-tw`, `country-hk`, `country-sg`, `country-my`, `country-jp`) or static ISP residential IPs.

---

## Step 6 — Verification Commands (Run After Applying)

Run from `C:\Users\HC Development\taobao-scrape\`:

```powershell
# 1. Syntax check all patched scripts
python -m py_compile proxy_config.py collect_raw.py find_terms.py probe_rates.py list_cards.py daily_processor.py backfill_visual_dedupe.py backfill_hashes.py check_file.py

# 2. Verify gzip + www->world fallback + 0 KB proxy on direct-first
python find_terms.py "轻奢壁灯"
# Expected:
#   轻奢壁灯 ... cards=20 PUBLISHED [world]
#   bandwidth: proxy=0.0 KB (0 html reqs, 0 image reqs) | direct_html=~36 KB ...

# 3. Prove image downloads bypass ALL proxies (even when proxy env vars point to a dead port)
$env:TAOBAO_PROXY_MODE="proxy-only"
$env:TAOBAO_SCRAPE_PROXY="http://127.0.0.1:9"
$env:HTTP_PROXY="http://127.0.0.1:9"
$env:HTTPS_PROXY="http://127.0.0.1:9"
python -c "import proxy_config; b = proxy_config.fetch_image_direct('https://img.alicdn.com/imgextra/i2/397280756/O1CN0120Tz0o1HSIFAd4Eu3_!!0-item_pic.jpg'); print('IMAGE_DIRECT_OK bytes=', len(b)); print(proxy_config.format_bandwidth_summary())"
# Expected:
#   IMAGE_DIRECT_OK bytes= 43410
#   bandwidth: proxy=0.0 KB (0 html reqs, 0 image reqs) | ... | direct_images=0.04 MB (1 imgs)
```
