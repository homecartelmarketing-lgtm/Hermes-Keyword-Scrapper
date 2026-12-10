# Hermes Taobao Keyword Scraper

Low-bandwidth Taobao anonymous keyword scraper + visual dedupe + HTML gallery pipeline, designed to minimize paid residential proxy usage (**~0.71 MB per keyword**, **0 B proxy for product images**).

## Key Bandwidth-Saving Architecture

- **Links & metadata ONLY through the proxy:** Uses pure HTTP (`urllib` + `Accept-Encoding: gzip, deflate`) against `www.taobao.com/list/product/<kw>.htm` with automatic fallback to `world.taobao.com/product/<kw>.htm` (**~35.7 KB/page** compressed vs ~111 KB raw). No images, videos, CSS, JS, or fonts are loaded over the proxy.
- **Regular direct IP for ALL images (`0 B` proxy):** `img.alicdn.com` has no anti-bot wall. All image downloads for visual dedupe (`daily_processor.py`, `backfill_visual_dedupe.py`, `backfill_hashes.py`) use an isolated `ProxyHandler({})` direct opener so **0 bytes of proxy quota** are ever consumed by images, even when proxy mode or `HTTP_PROXY` is set.
- **Direct-first routing (default):** Tries your regular IP first (`0 B` proxy when clean) and only rotates into the HTTP proxy pool if direct gets punished on both `www` and `world`.
- **Browser / CDP image + video blocker included:** `proxy_config.attach_playwright_asset_blocker(page)` and `proxy_config.get_cdp_blocked_url_patterns()` abort images, videos (`.mp4`/`.m3u8`/`.webm`), fonts, and media CDNs before proxy transfer whenever browser mode is used.

---

## Quick Start

```powershell
git clone https://github.com/homecartelmarketing-lgtm/Hermes-Keyword-Scrapper.git
cd Hermes-Keyword-Scrapper
pip install -r requirements.txt
```

---

## Where to Set Your Proxy (3 Easy Ways)

> **Important:** Use **HTTP IPv4** residential proxies (e.g., `resi.proxyon.io:1111`). Do **not** use SOCKS5 port `2222` or IPv6-only hosts (`*.ipv6.proxyon.io` — `world.taobao.com` is IPv4-only).

### Option 1 — Interactive Launcher (Input Proxy & Run Immediately)
```powershell
python taobao-scrape/run_scraper.py
```
Prompts you to paste your proxy (or press **Enter** to run on your regular direct IP), optionally saves it to git-ignored `taobao-scrape/proxies.txt`, lets you pick the routing mode (`direct-first` / `proxy-only` / `direct-only`), and runs a test, single keyword, or daily batch.

### Option 2 — Proxy Pool File (`taobao-scrape/proxies.txt`)
1. Copy `taobao-scrape/proxies.example.txt` to `taobao-scrape/proxies.txt` (git-ignored).
2. Paste one HTTP proxy per line:
   ```text
   YOUR_USER:YOUR_PASS@resi.proxyon.io:1111
   ```
3. Run normally — `proxy_config.py` auto-loads `proxies.txt` and rotates sessions automatically if one gets punished.

### Option 3 — Direct CLI / Environment Variable
```powershell
# Quick route test (regular IP direct-first = 0 B proxy)
python taobao-scrape/run_scraper.py --test "轻奢壁灯"

# Quick test forcing a specific HTTP proxy (images still go direct!)
python taobao-scrape/run_scraper.py --proxy "USER:PASS@resi.proxyon.io:1111" --mode proxy-only --test "轻奢壁灯"

# Run 1 single keyword end-to-end (collect + regular-IP visual dedupe + HTML gallery)
python taobao-scrape/run_scraper.py --keyword "glam wall light" --cn "轻奢壁灯" --category "Wall Light" --cap 300 --target 100

# Run daily keyword-bank batch (Style keywords only)
python taobao-scrape/run_scraper.py --daily --keywords-per-day 3 --cap 300 --target 100 --style-only
```

Environment variables supported by all scripts:
- `TAOBAO_PROXY_MODE`: `direct-first` (default) | `proxy-only` | `direct-only`
- `TAOBAO_SCRAPE_PROXY`: single HTTP proxy URL (`http://user:pass@host:port`)
- `TAOBAO_PROXY_FILE`: custom path to a proxy pool text file (defaults to `taobao-scrape/proxies.txt`)
- `TAOBAO_SCRAPE_NO_PROXY=1`: force regular direct IP only
- `TAOBAO_LIST_HOST`: `auto` (default, `www` → `world`) | `www` | `world`

---

## Project Structure

- `taobao-scrape/run_scraper.py` — Interactive & CLI launcher (proxy setup + test + single keyword + daily batch)
- `taobao-scrape/proxy_config.py` — Split direct vs proxy openers, `gzip` decompression, proxy pool rotation, bandwidth telemetry, Playwright/CDP asset blockers
- `taobao-scrape/proxies.example.txt` — Template for local git-ignored `proxies.txt`
- `taobao-scrape/find_terms.py` / `probe_rates.py` / `collect_raw.py` / `list_cards.py` — Anonymous list-route probers & raw collector
- `taobao-scrape/daily_processor.py` — Daily keyword bank processor (raw collect → direct-IP visual dedupe → HTML gallery)
- `taobao-scrape/backfill_visual_dedupe.py` / `backfill_hashes.py` — Direct-IP image hashing & visual dedupe
- `taobao-scrape/verify_keyword_files.py` / `check_file.py` — Schema & quality audit tools
- `taobao-scrape/Lighting Fixtures/keyword bank/` — Lighting keyword bank (`Lighting Keywords.md`, `Generated Keywords.md`)
- `hermes/scripts/` — Synced Hermes cron scripts (`daily_processor.py`, `keyword_generator.py`, `backfill_visual_dedupe.py`)
- `hermes/skills/taobao-keyword-scrape/` — Hermes skill & reference docs
- `HERMES_IMPLEMENTATION_GUIDE.md` — Step-by-step instructions you can feed directly to Hermes (`@HCurator_bot`)
- `plan.md` — Diagnostic measurements & bandwidth-optimization design plan
