"""Shared proxy pool, gzipped Taobao anonymous list-route helper, direct-only image fetcher,
and browser/CDP asset-blocking rules for taobao-scrape scripts.

Bandwidth-saving guarantees:
1. NEVER mutates global urllib opener (`install_opener` is intentionally NOT used).
   - Product images (`img.alicdn.com`) ALWAYS go through `get_direct_opener()` (regular IP,
     0 bytes of proxy traffic), even when proxy env vars or OS proxies are set.
   - Only Taobao HTML list requests (`www.taobao.com` / `world.taobao.com`) can use the proxy.
2. Sends `Accept-Encoding: gzip, deflate` and transparently decompresses responses
   (~35.7 KB wire vs ~111 KB raw = ~67% proxy bandwidth reduction).
3. Routing modes via `TAOBAO_PROXY_MODE` or `settings.ini` (`[proxy] mode`):
   - `proxy-only` (default): routes Taobao HTML pages strictly through the proxy pool
     (gzipped ~35 KB/page, links/metadata only); ALL `img.alicdn.com` image downloads
     and shop checks ALWAYS use your regular direct IP (0 B proxy).
   - `direct-first`: tries regular/direct IP (`www` -> `world`) first, failing over to
     the proxy pool only if direct is punished on all hosts.
   - `direct-only` (or `TAOBAO_SCRAPE_NO_PROXY=1`): never uses any proxy.
4. Proxy pool sources (checked in order; never hardcode credentials in .py files):
   - `TAOBAO_PROXY_FILE` (or `<base_dir>/proxies.txt` if present) — one `user:pass@host:port`
     or `http://user:pass@host:port` per line.
   - `TAOBAO_SCRAPE_PROXY` — single HTTP proxy URL.
   - `PROXYON_USER` + `PROXYON_PASS` (+ optional `PROXYON_HOST`, `PROXYON_PORT`, default 1111).
"""
import configparser
import gzip
import os
import threading
import urllib.parse
import urllib.request
import zlib

PROXY_HOST = os.environ.get("PROXYON_HOST", "resi.proxyon.io")
PROXY_PORT = int(os.environ.get("PROXYON_PORT", "1111"))
PROXY_USER = os.environ.get("PROXYON_USER", "")
PROXY_PASS = os.environ.get("PROXYON_PASS", "")

_NO_PROXY = os.environ.get("TAOBAO_SCRAPE_NO_PROXY") == "1"
_USE_PROXY = os.environ.get("TAOBAO_SCRAPE_USE_PROXY") == "1"
_EXPLICIT_PROXY = os.environ.get("TAOBAO_SCRAPE_PROXY", "").strip()
_MAX_PROXY_ROTATIONS = int(os.environ.get("TAOBAO_MAX_PROXY_ROTATIONS", "4"))

DEFAULT_UA = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Referer": "https://www.taobao.com/",
    "Accept-Language": "zh-CN,zh;q=0.9",
    "Accept-Encoding": "gzip, deflate",
}

IMG_UA = {
    "User-Agent": DEFAULT_UA["User-Agent"],
    "Referer": "https://www.taobao.com/",
}

# Browser / CDP asset-blocking rules (so browser mode only loads text/links, never images/videos)
BLOCKED_RESOURCE_TYPES = frozenset({"image", "media", "font"})
BLOCKED_MEDIA_EXTENSIONS = (
    ".jpg", ".jpeg", ".png", ".webp", ".gif", ".svg", ".ico", ".avif", ".bmp",
    ".mp4", ".webm", ".m3u8", ".ts", ".flv", ".mov", ".m4v", ".mp3", ".aac",
    ".woff", ".woff2", ".ttf", ".eot", ".otf",
)
BLOCKED_MEDIA_HOSTS = (
    "img.alicdn.com",
    "gw.alicdn.com",
    "cloud.video.taobao.com",
    "video.taobao.com",
    "tbm-auth.alicdn.com",
    "log.mmstat.com",
    "gm.mmstat.com",
    "fourier.taobao.com",
)

_LOCK = threading.Lock()
_DIRECT_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
_PROXY_OPENERS: dict[str, urllib.request.OpenerDirector] = {}
_ACTIVE_HOST: str | None = None  # Sticky per-process host ("www" or "world")
_DIRECT_WALLED = False           # Flips True if direct IP gets punished on all tried hosts
_POOL_CACHE: list[str] | None = None
_SETTINGS_CACHE: configparser.ConfigParser | None = None
_SETTINGS_PATH_CACHE: str | None = None
_POOL_IDX = 0
_BURNED_PROXIES: set[str] = set()

_STATS = {
    "direct_html_reqs": 0,
    "direct_html_wire_bytes": 0,
    "direct_html_raw_bytes": 0,
    "proxy_html_reqs": 0,
    "proxy_html_wire_bytes": 0,
    "proxy_html_raw_bytes": 0,
    "image_direct_reqs": 0,
    "image_direct_bytes": 0,
    "last_via": "direct",
}


def resolve_base_dir(script_file: str | None = None) -> str:
    """Resolve the taobao-scrape working directory portably."""
    env_dir = os.environ.get("TAOBAO_SCRAPE_DIR", "").strip()
    if env_dir and os.path.isdir(env_dir):
        return env_dir

    candidates = []
    if script_file:
        here = os.path.dirname(os.path.abspath(script_file))
        candidates.append(here)
        cur = here
        for _ in range(4):
            parent = os.path.dirname(cur)
            if not parent or parent == cur:
                break
            candidates.append(os.path.join(parent, "taobao-scrape"))
            cur = parent
    candidates.append(os.getcwd())
    candidates.append(r"C:\Users\HC Development\taobao-scrape")

    for cand in candidates:
        if os.path.isdir(cand) and (
            os.path.isdir(os.path.join(cand, "Lighting Fixtures"))
            or os.path.isfile(os.path.join(cand, "collect_raw.py"))
            or os.path.isfile(os.path.join(cand, "daily_state.json"))
        ):
            return cand

    if script_file:
        return os.path.dirname(os.path.abspath(script_file))
    return r"C:\Users\HC Development\taobao-scrape"


def _normalize_http_proxy(raw_line: str) -> str | None:
    line = raw_line.strip()
    if not line or line.startswith("#"):
        return None
    low = line.lower()
    if low.startswith("socks"):
        print(
            f"[proxy_config] WARNING: skipping SOCKS proxy ({line.split('@')[-1]}); "
            "urllib requires an HTTP proxy port (e.g. 1111).",
            flush=True,
        )
        return None
    if not low.startswith(("http://", "https://")):
        # Support host:port:user:pass as well as user:pass@host:port
        if "@" not in line and line.count(":") == 3:
            host, port, user, pwd = line.split(":", 3)
            line = f"http://{user}:{pwd}@{host}:{port}"
        else:
            line = f"http://{line}"
    if "proxyon.io:2222" in line:
        print(
            "[proxy_config] WARNING: resi.proxyon.io:2222 is SOCKS5, not HTTP; "
            "switching to HTTP port 1111.",
            flush=True,
        )
        line = line.replace("proxyon.io:2222", "proxyon.io:1111")
    return line


def _mask_proxy(url: str) -> str:
    """Return safe display label for logs (never prints credentials)."""
    if not url:
        return "direct"
    tail = url.split("@")[-1]
    if "session-" in url:
        sess = url.split("session-", 1)[1].split("@", 1)[0].split("_", 1)[0]
        return f"proxy:{sess}@{tail}"
    return f"proxy:{tail}"


def resolve_settings_path() -> str:
    """Locate settings.ini (TAOBAO_SETTINGS_FILE, <base_dir>/settings.ini, or repo root)."""
    env_path = os.environ.get("TAOBAO_SETTINGS_FILE", "").strip()
    if env_path:
        return env_path
    base_ini = os.path.join(resolve_base_dir(__file__), "settings.ini")
    if os.path.isfile(base_ini):
        return base_ini
    parent_ini = os.path.join(os.path.dirname(resolve_base_dir(__file__)), "settings.ini")
    if os.path.isfile(parent_ini):
        return parent_ini
    return base_ini


def load_settings(force_reload: bool = False) -> configparser.ConfigParser:
    """Load settings.ini using stdlib configparser (interpolation disabled for % in passwords)."""
    global _SETTINGS_CACHE, _SETTINGS_PATH_CACHE
    path = resolve_settings_path()
    if _SETTINGS_CACHE is not None and _SETTINGS_PATH_CACHE == path and not force_reload:
        return _SETTINGS_CACHE
    cfg = configparser.ConfigParser(interpolation=None)
    if os.path.isfile(path):
        try:
            cfg.read(path, encoding="utf-8")
        except Exception as exc:
            print(f"[proxy_config] WARNING: failed to parse {path}: {exc}", flush=True)
    _SETTINGS_CACHE = cfg
    _SETTINGS_PATH_CACHE = path
    return cfg


def get_setting(section: str, key: str, default: str = "") -> str:
    cfg = load_settings()
    if cfg.has_option(section, key):
        val = cfg.get(section, key).strip()
        if val != "":
            return val
    return default


def get_scraper_defaults() -> dict:
    """Read [scraper] defaults from settings.ini (env vars still override in callers)."""
    def _int(key: str, default: int) -> int:
        try:
            return int(get_setting("scraper", key, str(default)))
        except ValueError:
            return default

    return {
        "list_host": get_setting("scraper", "list_host", "auto").lower(),
        "keywords_per_day": _int("keywords_per_day", 5),
        "cap": _int("cap", 300),
        "target": _int("target", 100),
        "pause_seconds": _int("pause_seconds", 300),
        "style_only": get_setting("scraper", "style_only", "1").lower() in ("1", "true", "yes"),
    }


def get_proxy_mode() -> str:
    if os.environ.get("TAOBAO_SCRAPE_NO_PROXY") == "1" or _NO_PROXY:
        return "direct-only"
    env_mode = os.environ.get("TAOBAO_PROXY_MODE", "").strip().lower()
    if env_mode in ("direct-only", "direct-first", "proxy-only"):
        return env_mode
    if os.environ.get("TAOBAO_SCRAPE_USE_PROXY") == "1" or os.environ.get("TAOBAO_SCRAPE_PROXY", "").strip():
        return "proxy-only"
    ini_mode = get_setting("proxy", "mode", "").lower()
    if ini_mode in ("direct-only", "direct-first", "proxy-only"):
        return ini_mode
    return "proxy-only"


def load_proxy_pool(force_reload: bool = False) -> list[str]:
    """Load deduplicated HTTP proxy URLs from env, settings.ini, or proxies.txt."""
    global _POOL_CACHE
    if _POOL_CACHE is not None and not force_reload:
        return _POOL_CACHE

    if force_reload:
        load_settings(force_reload=True)

    raw_entries: list[str] = []
    env_proxy = os.environ.get("TAOBAO_SCRAPE_PROXY", "").strip() or _EXPLICIT_PROXY
    if env_proxy:
        raw_entries.append(env_proxy)

    # 1. Read from settings.ini ([proxy] proxy, proxies, or host/port/username/password)
    ini_single = get_setting("proxy", "proxy", "")
    if ini_single:
        raw_entries.append(ini_single)
    ini_multi = get_setting("proxy", "proxies", "")
    if ini_multi:
        raw_entries.extend(ini_multi.splitlines())
    ini_user = get_setting("proxy", "username", "")
    ini_pass = get_setting("proxy", "password", "")
    if ini_user and ini_pass:
        ini_host = get_setting("proxy", "host", PROXY_HOST)
        ini_port = get_setting("proxy", "port", str(PROXY_PORT))
        raw_entries.append(f"http://{ini_user}:{ini_pass}@{ini_host}:{ini_port}")

    # 2. Read from proxies.txt (if present)
    proxy_file = os.environ.get("TAOBAO_PROXY_FILE", "").strip()
    if not proxy_file:
        default_file = os.path.join(resolve_base_dir(__file__), "proxies.txt")
        if os.path.isfile(default_file):
            proxy_file = default_file
    if proxy_file and os.path.isfile(proxy_file):
        try:
            with open(proxy_file, encoding="utf-8") as fh:
                raw_entries.extend(fh.readlines())
        except OSError:
            pass

    # 3. Fallback to PROXYON_* env vars
    if not raw_entries and PROXY_USER and PROXY_PASS:
        raw_entries.append(f"http://{PROXY_USER}:{PROXY_PASS}@{PROXY_HOST}:{PROXY_PORT}")

    pool: list[str] = []
    seen: set[str] = set()
    for item in raw_entries:
        norm = _normalize_http_proxy(item)
        if norm and norm not in seen:
            seen.add(norm)
            pool.append(norm)

    _POOL_CACHE = pool
    return pool


def proxy_url() -> str:
    """Return the first configured HTTP proxy URL (for backwards compatibility)."""
    pool = load_proxy_pool()
    if pool:
        return pool[0]
    if PROXY_USER and PROXY_PASS:
        return f"http://{PROXY_USER}:{PROXY_PASS}@{PROXY_HOST}:{PROXY_PORT}"
    return f"http://{PROXY_HOST}:{PROXY_PORT}"


def get_direct_opener() -> urllib.request.OpenerDirector:
    """Opener that ALWAYS uses the regular direct IP (ignores all proxies & env vars)."""
    return _DIRECT_OPENER


def get_proxy_opener(url: str) -> urllib.request.OpenerDirector:
    """Return a cached urllib OpenerDirector bound to one specific HTTP proxy URL."""
    with _LOCK:
        op = _PROXY_OPENERS.get(url)
        if op is None:
            op = urllib.request.build_opener(
                urllib.request.ProxyHandler({"http": url, "https": url})
            )
            _PROXY_OPENERS[url] = op
        return op


def install():
    """No-op kept for backwards compatibility.

    Intentionally does NOT call urllib.request.install_opener(), so image downloads and
    unrelated urllib calls NEVER leak through a paid proxy.
    """
    return


def _next_available_proxy() -> str | None:
    global _POOL_IDX
    pool = load_proxy_pool()
    if not pool:
        return None
    n = len(pool)
    for offset in range(n):
        idx = (_POOL_IDX + offset) % n
        cand = pool[idx]
        if cand not in _BURNED_PROXIES:
            _POOL_IDX = idx
            return cand
    return None


def _burn_proxy(url: str):
    global _POOL_IDX
    _BURNED_PROXIES.add(url)
    pool = load_proxy_pool()
    if pool:
        _POOL_IDX = (_POOL_IDX + 1) % len(pool)


def _merge_headers(headers: dict | None, include_gzip: bool = True) -> dict:
    merged = dict(DEFAULT_UA if include_gzip else IMG_UA)
    if headers:
        merged.update(headers)
    if include_gzip and not any(k.lower() == "accept-encoding" for k in merged):
        merged["Accept-Encoding"] = "gzip, deflate"
    return merged


def _read_decoded(resp) -> tuple[str, int, int]:
    """Read HTTP response, transparently decompressing gzip/deflate.

    Returns (decoded_text, wire_bytes, raw_bytes).
    """
    wire = resp.read()
    wire_len = len(wire)
    ce = (resp.headers.get("Content-Encoding") or "").lower()
    raw = wire
    if "gzip" in ce:
        try:
            raw = gzip.decompress(wire)
        except Exception:
            raw = wire
    elif "deflate" in ce:
        try:
            raw = zlib.decompress(wire)
        except Exception:
            try:
                raw = zlib.decompress(wire, -zlib.MAX_WBITS)
            except Exception:
                raw = wire
    return raw.decode("utf-8", "replace"), wire_len, len(raw)


def is_punish_page(html: str, final_url: str = "") -> bool:
    """Detect Taobao x5sec / TMD punish pages."""
    if len(html) < 4000:
        return True
    lower = html[:4000].lower()
    if "_____tmd_____" in lower or "x5secdata" in lower or "/punish" in final_url.lower():
        return True
    return False


def build_list_url(kw: str, qs: str = "", host: str = "www") -> str:
    q = urllib.parse.quote(kw, safe="")
    if host == "world":
        url = f"https://world.taobao.com/product/{q}.htm"
    else:
        url = f"https://www.taobao.com/list/product/{q}.htm"
    if qs:
        qs_clean = qs.lstrip("?&")
        url += ("&" if "?" in url else "?") + qs_clean
    return url


def _fetch_hosts_with_opener(
    kw: str,
    qs: str,
    hdrs: dict,
    timeout: int,
    opener: urllib.request.OpenerDirector,
    via_label: str,
    is_proxy: bool,
):
    global _ACTIVE_HOST
    mode = (
        os.environ.get("TAOBAO_LIST_HOST", "").strip().lower()
        or get_setting("scraper", "list_host", "auto").lower()
    )
    if mode == "www":
        order = ["www"]
    elif mode == "world":
        order = ["world"]
    else:
        order = [_ACTIVE_HOST] if _ACTIVE_HOST else ["www", "world"]

    last_html, last_final, last_host = "", "", order[0]
    for idx, host in enumerate(order):
        url = build_list_url(kw, qs=qs, host=host)
        req = urllib.request.Request(url, headers=hdrs)
        resp = opener.open(req, timeout=timeout)
        html, wire_len, raw_len = _read_decoded(resp)
        final = resp.geturl()
        with _LOCK:
            if is_proxy:
                _STATS["proxy_html_reqs"] += 1
                _STATS["proxy_html_wire_bytes"] += wire_len
                _STATS["proxy_html_raw_bytes"] += raw_len
            else:
                _STATS["direct_html_reqs"] += 1
                _STATS["direct_html_wire_bytes"] += wire_len
                _STATS["direct_html_raw_bytes"] += raw_len
            _STATS["last_via"] = via_label

        if not is_punish_page(html, final):
            if mode == "auto" and _ACTIVE_HOST != host:
                _ACTIVE_HOST = host
            return html, final, host, False

        last_html, last_final, last_host = html, final, host
        if mode == "auto" and idx == 0 and len(order) > 1:
            print(
                f"[taobao_route] {host}.taobao.com returned punish ({wire_len}B wire / {raw_len}B raw, {via_label}); "
                f"falling back to {order[1]}.taobao.com",
                flush=True,
            )

    return last_html, last_final, last_host, True


def fetch_list_page(kw: str, qs: str = "", headers: dict | None = None, timeout: int = 35):
    """Fetch a Taobao anonymous product list page with gzip, www->world fallback,
    and direct-first -> rotating HTTP proxy pool failover.

    Returns (html, final_url, host_used, punished).
    """
    global _DIRECT_WALLED, _ACTIVE_HOST
    hdrs = _merge_headers(headers, include_gzip=True)
    proxy_mode = get_proxy_mode()

    # 1. Try regular/direct IP first (0 bytes of proxy bandwidth!)
    if proxy_mode == "direct-only" or (proxy_mode == "direct-first" and not _DIRECT_WALLED):
        html, final, host_used, punished = _fetch_hosts_with_opener(
            kw, qs, hdrs, timeout, get_direct_opener(), "direct", is_proxy=False
        )
        if not punished or proxy_mode == "direct-only":
            return html, final, host_used, punished
        # Direct got punished on all hosts — switch to proxy pool if available
        if load_proxy_pool():
            _DIRECT_WALLED = True
            _ACTIVE_HOST = None  # Re-probe www & world cleanly on proxy IP
            print(
                "[taobao_route] Direct IP punished on all hosts; failing over to HTTP proxy pool.",
                flush=True,
            )
        else:
            return html, final, host_used, True

    # 2. Rotating HTTP proxy pool (for Taobao HTML ONLY — never images/videos)
    if not load_proxy_pool():
        print(
            "[taobao_route] WARNING: mode=proxy-only but no proxies configured in settings.ini/proxies.txt; "
            "falling back to direct IP.",
            flush=True,
        )
        return _fetch_hosts_with_opener(
            kw, qs, hdrs, timeout, get_direct_opener(), "direct", is_proxy=False
        )

    last_html, last_final, last_host = "", "", "www"
    last_err: Exception | None = None
    attempts = 0
    max_rot = int(
        os.environ.get("TAOBAO_MAX_PROXY_ROTATIONS", "").strip()
        or get_setting("proxy", "max_rotations", str(_MAX_PROXY_ROTATIONS))
    )
    while attempts < max(1, max_rot):
        px = _next_available_proxy()
        if not px:
            break
        attempts += 1
        label = _mask_proxy(px)
        try:
            html, final, host_used, punished = _fetch_hosts_with_opener(
                kw, qs, hdrs, timeout, get_proxy_opener(px), label, is_proxy=True
            )
        except Exception as exc:
            last_err = exc
            print(f"[taobao_route] {label} failed ({type(exc).__name__}); rotating session.", flush=True)
            _burn_proxy(px)
            continue

        if not punished:
            return html, final, host_used, False

        last_html, last_final, last_host = html, final, host_used
        print(f"[taobao_route] {label} punished on all hosts; rotating session.", flush=True)
        _burn_proxy(px)
        _ACTIVE_HOST = None

    if last_err is not None and not last_html:
        raise last_err
    return last_html, last_final, last_host, True


def fetch_url_direct(url: str, headers: dict | None = None, timeout: int = 30) -> tuple[str, str]:
    """Fetch any text/HTML URL strictly via regular direct IP with gzip (0 proxy bytes)."""
    hdrs = _merge_headers(headers, include_gzip=True)
    req = urllib.request.Request(url, headers=hdrs)
    resp = get_direct_opener().open(req, timeout=timeout)
    html, wire_len, raw_len = _read_decoded(resp)
    with _LOCK:
        _STATS["direct_html_reqs"] += 1
        _STATS["direct_html_wire_bytes"] += wire_len
        _STATS["direct_html_raw_bytes"] += raw_len
    return html, resp.geturl()


def fetch_image_direct(url: str, headers: dict | None = None, timeout: int = 15) -> bytes:
    """Download an image binary strictly via regular direct IP (NEVER via proxy).

    img.alicdn.com has no anti-bot wall, so routing images direct saves ~98% of proxy bandwidth.
    """
    hdrs = _merge_headers(headers, include_gzip=False)
    req = urllib.request.Request(url, headers=hdrs)
    resp = get_direct_opener().open(req, timeout=timeout)
    data = resp.read()
    with _LOCK:
        _STATS["image_direct_reqs"] += 1
        _STATS["image_direct_bytes"] += len(data)
    return data


def get_bandwidth_stats() -> dict:
    with _LOCK:
        return dict(_STATS)


def format_bandwidth_summary() -> str:
    s = get_bandwidth_stats()
    px_kb = s["proxy_html_wire_bytes"] / 1024.0
    dir_kb = s["direct_html_wire_bytes"] / 1024.0
    img_mb = s["image_direct_bytes"] / (1024.0 * 1024.0)
    return (
        f"bandwidth: proxy={px_kb:.1f} KB ({s['proxy_html_reqs']} html reqs, 0 image reqs) | "
        f"direct_html={dir_kb:.1f} KB ({s['direct_html_reqs']} reqs) | "
        f"direct_images={img_mb:.2f} MB ({s['image_direct_reqs']} imgs) | last_via={s['last_via']}"
    )


def get_cdp_blocked_url_patterns(block_stylesheets: bool = False) -> list[str]:
    """URL patterns for Chrome DevTools Protocol `Network.setBlockedURLs`."""
    patterns = [f"*{ext}*" for ext in BLOCKED_MEDIA_EXTENSIONS]
    patterns.extend(f"*{host}*" for host in BLOCKED_MEDIA_HOSTS)
    if block_stylesheets:
        patterns.append("*.css*")
    return patterns


def attach_playwright_asset_blocker(page, block_stylesheets: bool = False) -> dict:
    """Block images, videos, fonts, and heavy media CDNs in Playwright BEFORE proxy transfer.

    Only HTML/JSON/text (including product & image URL strings) passes through the proxy.
    Download `pic_url` images later via `fetch_image_direct()` on the regular IP.
    """
    blocked_types = set(BLOCKED_RESOURCE_TYPES)
    if block_stylesheets:
        blocked_types.add("stylesheet")
    counters = {"blocked": 0, "allowed": 0}

    def _route_handler(route):
        req = route.request
        url_low = req.url.lower()
        path_low = url_low.split("?", 1)[0]
        if (
            req.resource_type in blocked_types
            or any(path_low.endswith(ext) for ext in BLOCKED_MEDIA_EXTENSIONS)
            or any(host in url_low for host in BLOCKED_MEDIA_HOSTS)
        ):
            counters["blocked"] += 1
            route.abort()
        else:
            counters["allowed"] += 1
            route.continue_()

    page.route("**/*", _route_handler)
    return counters
