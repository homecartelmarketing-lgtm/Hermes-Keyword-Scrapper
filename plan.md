# Taobao Scraper Proxy & Bandwidth-Optimization Plan

**Goal:** Cut paid residential proxy bandwidth by **~98%** (target: **< 1 MB per keyword**, ~1,400 keywords per 1 GB), eliminate accidental image/video traffic over the proxy, wire a rotating Proxyon HTTP pool cleanly, and give the dev team a clear implementation blueprint covering both **Pure-HTTP** (primary pipeline) and **Browser/CDP** (optional fallback).

---

## 1. Live Diagnostic Results (Measured 2026-12-10)

### 1.1 Proxyon PH Residential Pool (`resi.proxyon.io:1111`, `country-ph`, 20 sessions)

| Test Method | Sessions Tested | Exit IPs Observed | `www.taobao.com` | `world.taobao.com` | Verdict |
|---|---|---|---|---|---|
| `urllib` + `gzip` | 20 / 20 | Real PH ISP IPs (`143.44.x`, `138.84.x`, `112.201.x`, `136.158.x`, `120.29.x`, `160.187.x`) | `PUNISH` (2,807B–5,371B, 0 cards) | `PUNISH` (3,035B, 0 cards) | Auth/tunnel works, but PH pool IPs are pre-flagged by Taobao |
| `curl.exe` (`HTTP/1.1`, `--compressed`) | 5 / 20 | Same PH pool | 1 brief 29.9 KB hit (`aozxt5cf`), then `PUNISH` on next call | `PUNISH` (0 cards) | Shared peers burn immediately |
| `curl_cffi` (`impersonate="chrome131"`) | 3 / 20 | `aozxt5cf`, `gtt8ekz7`, `bstcb6ft` | `PUNISH` (2,807B, 0 cards) | `PUNISH` (3,035B, 0 cards) | Not a TLS fingerprint issue — IP reputation issue |
| `Playwright` (Chromium + image/video/font blocking) | 1 / 20 | `w37kyntc` | — | Redirected to `fantiseos.taobao.com/.../punish` (`验证码拦截`, 0 cards, 22 reqs, **315.6 KB**) | Browser JS execution does **not** clear a flagged IP, and costs ~9x more bandwidth than pure HTTP |
| **Direct Residential ISP** (`<local-residential-IP>`, no proxy) | Control | Clean PH ISP | `PUNISH` (1,569B) | **20/20 cards OK** (`36.5 KB` gzipped / `111.3 KB` raw) | Proves the `world.taobao.com` route works cleanly on unflagged IPs |

**Key takeaway for the dev team:**
- Proxyon credentials and HTTP port `1111` work (`CONNECT` succeeds and exits on PH IPs), **but Taobao currently flags almost all `country-ph` shared residential peers on Proxyon**.
- Before paying for more bandwidth on `country-ph`, test **non-PH Asia exit countries** (`country-tw`, `country-hk`, `country-sg`, `country-my`, `country-jp`) or **static/ISP residential IPs**, and configure **Direct-first with proxy fallback** so clean local IPs spend **0 MB** of proxy quota.

### 1.2 Bandwidth Leaks Discovered in the Current Codebase

| Issue | Where | Current Cost | After Fix |
|---|---|---|---|
| **1. Global `urllib` proxy leaks ALL product images** | `taobao-scrape/proxy_config.py` (`install_opener`) imported by `backfill_visual_dedupe.py` & `backfill_hashes.py` | Every `img.alicdn.com` download (~250–500 images x ~150 KB = **38–75 MB per keyword**) routes through the paid proxy! | **0 B of proxy bandwidth** — `img.alicdn.com` has no risk control and is forced through a dedicated **direct-only opener** |
| **2. Missing `Accept-Encoding: gzip`** | `taobao-scrape/proxy_config.py` (`DEFAULT_UA` + `fetch_list_page`) | Downloads `~111.3 KB` uncompressed HTML per list page | Downloads `~35.7 KB` gzipped HTML per list page (**67.2% smaller**) |
| **3. Browser mode loads JS/CSS/images/video** | Optional Playwright / SeleniumBase runs | ~3–6 MB/page unblocked (~315 KB–1.5 MB/page even with images/video blocked) | Keep daily scraping on **Pure-HTTP** (0 images, 0 videos, 0 JS, 0 CSS); enforce strict asset blocking whenever a browser is used |
| **4. No session rotation / pre-flight check** | `proxy_config.py` / `collect_raw.py` | Retries the same punished proxy IP 3x with 40s sleeps | Probe 1 request (`~1.2 KB` if punished); rotate immediately to the next session on punish |

---

## 2. Bandwidth Budget Comparison (Per Keyword, ~20 List Requests + 250 Images)

| Setup | HTML Traffic (Proxy) | Image/Video Traffic (Proxy) | Total Proxy Usage / Keyword | Keywords per 1 GB |
|---|---:|---:|---:|---:|
| Full Browser (no asset blocking) | ~6–12 MB (HTML/JS/CSS) | ~50–100 MB | **~60–110 MB** | ~9–16 |
| Browser + Image/Video/Font Blocking | ~6–12 MB (HTML/JS/CSS) | 0 MB | **~6–12 MB** | ~85–160 |
| Current `urllib` + `TAOBAO_SCRAPE_USE_PROXY=1` (with image leak) | ~2.2 MB (uncompressed) | ~40–60 MB (`img.alicdn.com` leak) | **~42–62 MB** | ~16–24 |
| **Planned Pure-HTTP + `gzip` + Direct-Only Images** | **~0.71 MB** (`20 x 35.7 KB`) | **0 MB** | **~0.71 MB** | **~1,400 keywords** |

**Result:** **~98.5% proxy bandwidth reduction** compared to current proxy usage (and **~99.3% reduction** vs a normal browser).

---

## 3. Architecture & Implementation Plan

### Step 1 — Split Proxy Opener vs Direct Opener (`taobao-scrape/proxy_config.py`)
1. **Remove `urllib.request.install_opener(...)` global mutation.**
   - Installing a global proxy opener is what caused `backfill_visual_dedupe.py` and `backfill_hashes.py` to silently send `img.alicdn.com` image downloads through the paid proxy.
2. **Expose two explicit openers:**
   - `get_direct_opener()` → `urllib.request.build_opener(urllib.request.ProxyHandler({}))` (ignores OS/env proxies completely; used for **all** `img.alicdn.com` image fetches and direct-first checks).
   - `get_proxy_opener(proxy_url)` → `urllib.request.build_opener(urllib.request.ProxyHandler({"http": proxy_url, "https": proxy_url}))` (used **strictly** for `www.taobao.com` and `world.taobao.com` HTML endpoints).
3. **Add `gzip` / `deflate` compression in `fetch_list_page()`:**
   - Add `"Accept-Encoding": "gzip, deflate"` to `DEFAULT_UA`.
   - Decompress responses when `Content-Encoding` contains `gzip` or `deflate` before decoding UTF-8.
   - Cuts wire transfer per list page from **~111 KB → ~35.7 KB** (**-67%**).
4. **Add Proxy Pool & Session Rotation (without hardcoding credentials in `.py` files):**
   - Load proxy list from `TAOBAO_PROXY_FILE` (e.g. `taobao-scrape/proxies.txt`, ignored by git) or `TAOBAO_SCRAPE_PROXY`.
   - Supported line format: `user:pass@host:port` or `http://user:pass@host:port` (auto-normalize; reject SOCKS5 port `2222` or switch to HTTP `1111`).
   - **Routing strategy (`TAOBAO_PROXY_MODE`):**
     - `direct-first` (recommended default): Try direct IP (`www` → `world`) first. **0 proxy bytes spent** whenever local IP is clean. Automatically switch to proxy pool only if direct hits punish on both hosts.
     - `proxy-only`: Always route `taobao.com` HTML through the proxy pool (for servers whose local IP is permanently walled).
   - **Sticky session rotation:**
     - Keep using the current working proxy session for the duration of a keyword sweep (within Proxyon's 30-minute `lifetime-30` window).
     - On `is_punish_page()` or network error: mark that session `cooled_down` in memory and immediately advance to the next session in the pool instead of sleeping 40s on a dead IP.
     - Add a fast `probe_proxy_pool.py` utility (or `--test-proxies` flag) that checks which sessions/countries actually return `cards > 0` on `www` or `world` before running a full batch.
5. **Force `img.alicdn.com` direct-only everywhere:**
   - Add a helper `fetch_image_direct(url, headers=None, timeout=15)` in `proxy_config.py` backed by `get_direct_opener()`.
   - Update `daily_processor.py`, `backfill_visual_dedupe.py`, and `backfill_hashes.py` to call `fetch_image_direct()` so **zero image bytes ever touch the proxy**, even if `HTTP_PROXY`/`HTTPS_PROXY` is set in the shell environment.

### Step 2 — Update Scraper Scripts to Use Compression + Rotating Pool
- **`taobao-scrape/find_terms.py`**, **`probe_rates.py`**, **`collect_raw.py`**, **`list_cards.py`**:
  - Already call `proxy_config.fetch_list_page()` — verify they handle proxy-pool rotation cleanly and print `[host | direct/proxy:<session_tail>]` plus wire KB consumed per run so the dev can audit bandwidth per keyword.
- **`taobao-scrape/collect_raw.py`**:
  - Print a final `proxy wire bytes` summary at the end of each keyword run (e.g. `proxy traffic: 0.72 MB across 20 reqs`) so cost per keyword is observable.
- **`taobao-scrape/daily_processor.py`** (and **`hermes/scripts/daily_processor.py`**):
  - Route image hashing through `proxy_config.fetch_image_direct()`.
  - Keep the fixed keyword bank lookup (`Lighting Fixtures/keyword bank/Lighting Keywords.md` first).

### Step 3 — Browser-Mode Image & Video Blocking (For Any Playwright / SeleniumBase Runs)
Whenever a task **does** require a real browser (e.g., interactive/logged-in workflows, `seleniumbase-control`, or Playwright) while routed through a paid proxy, block all heavy non-essential resources **at the network layer before download**:

1. **Playwright (`page.route` — blocks before bytes leave the proxy):**
   - Abort resource types: `{"image", "media", "font", "stylesheet"}` (keep `stylesheet` only if visual layout/bounding-box clicking is needed).
   - Abort media/tracker URL patterns:
     - Images: `*.jpg`, `*.jpeg`, `*.png`, `*.webp`, `*.gif`, `*.svg`, `*.ico`, `*.avif`
     - Videos/streams: `*.mp4`, `*.webm`, `*.m3u8`, `*.ts`, `*.flv`, `*.mov`, `*video.taobao.com*`, `*cloud.video.taobao.com*`
     - Heavy CDNs & telemetry: `*img.alicdn.com*`, `*gw.alicdn.com*`, `*log.mmstat.com*`, `*gm.mmstat.com*`, `*fourier.taobao.com*`
   - **Important:** Do **not** block `script` / `xhr` / `fetch` on Taobao search pages if you need dynamic DOM rendering — only block `image`, `media`, `font`, video URLs, and analytics.
2. **SeleniumBase / Pure CDP (`Network.setBlockedURLs`):**
   - Immediately after opening the page target (before `Page.navigate`), send:
     - `Network.enable`
     - `Network.setBlockedURLs` with patterns:
       `["*.jpg*", "*.jpeg*", "*.png*", "*.webp*", "*.gif*", "*.avif*", "*.svg*", "*.mp4*", "*.m3u8*", "*.webm*", "*.ts*", "*.woff*", "*.woff2*", "*img.alicdn.com*", "*cloud.video.taobao.com*", "*video.taobao.com*", "*mmstat.com*"]`
   - Chrome drops those requests locally **before** issuing proxy `CONNECT` tunnels, saving **85–95%** of browser proxy bandwidth while keeping all DOM product data (`title`, `price`, `detail_url`, `pic_url` string in HTML/JSON) intact.
   - Note: `pic_url` strings are still present in the HTML/DOM even when images are blocked — download those `pic_url`s later **direct (no proxy)** for visual dedupe and HTML galleries.

### Step 4 — Security & Credential Hygiene
- Store Proxyon credentials in a local git-ignored file (`taobao-scrape/proxies.txt`) or environment variables (`TAOBAO_PROXY_FILE` / `TAOBAO_SCRAPE_PROXY`) — never hardcode passwords inside `proxy_config.py`.
- Since the 20 PH Proxyon credentials were shared in chat, recommend rotating/regenerating the Proxyon sub-user password once testing is complete.

### Step 5 — Sync to `HC Development` (`@HCurator_bot`) & Verify
1. Sync the updated `.py` scripts from `taobao-scrape/` and `hermes/scripts/` to `C:\Users\HC Development\taobao-scrape\` and `C:\Users\HC Development\AppData\Local\hermes\scripts\`.
2. Place the working proxy pool file at `C:\Users\HC Development\taobao-scrape\proxies.txt` (after verifying a clean non-flagged country/pool from Proxyon).
3. Run verification checks:
   - `python probe_proxy_pool.py` → confirm working sessions & `cards=20`, wire bytes ~35 KB/req.
   - `python find_terms.py "轻奢壁灯"` → confirm `PUBLISHED` + wire KB printout.
   - `python daily_processor.py` (`KEYWORDS_PER_DAY=1`, `CAP=300`, `TARGET=100`) → confirm:
     - HTML list requests use `gzip` (~0.7 MB total).
     - `img.alicdn.com` hashing goes **DIRECT** (`0 B` proxy traffic).
     - Output passes `verify_keyword_files.py`.

---

## 4. Open Decision Needed Before Execution

Because **0/20** of the current `country-ph` Proxyon sessions passed `world.taobao.com` (Taobao is pre-flagging Proxyon's shared PH residential peers), please confirm before implementation:
1. **Should we implement Steps 1–3 now** (split direct-vs-proxy openers, `gzip` compression, `proxies.txt` rotation, zero-proxy image hashing, + Playwright/CDP image+video blocking helper)?
2. **Proxy country test:** Can you generate **1 sample Proxyon HTTP line each** for **TW / HK / SG / MY / JP** (or static ISP residential) so we can verify which Proxyon country passes `www`/`world.taobao.com` cleanly before loading a full pool?
