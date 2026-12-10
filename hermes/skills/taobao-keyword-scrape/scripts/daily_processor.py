"""Daily Taobao keyword processor.
Reads the keyword bank, processes N keywords per run, tracks progress.
Outputs JSON + HTML gallery per category folder (and copies into Lighting Fixtures/).

Usage: python daily_processor.py
Env:
  KEYWORDS_PER_DAY (default 5)
  CAP              (default 500)
  TARGET           (default 100)
  PAUSE_SECONDS    (default 300)
  STYLE_ONLY       (default 0; set 1 to process only ### Style sections)
  TAOBAO_SCRAPE_DIR (optional override for data/scripts root)
"""
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from html import escape
from concurrent.futures import ThreadPoolExecutor, as_completed

try:
    from PIL import Image
    import urllib.request
    HAS_PILLOW = True
except ImportError:
    HAS_PILLOW = False

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def resolve_base_dir() -> str:
    env_dir = os.environ.get("TAOBAO_SCRAPE_DIR", "").strip()
    if env_dir and os.path.isdir(env_dir):
        return env_dir

    here = os.path.dirname(os.path.abspath(__file__))
    candidates = [here]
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
    return r"C:\Users\HC Development\taobao-scrape"


def resolve_keyword_bank(base_dir: str) -> str:
    primary = os.path.join(base_dir, "Lighting Fixtures", "keyword bank", "Lighting Keywords.md")
    if os.path.exists(primary):
        return primary
    legacy = os.path.join(base_dir, "keyword bank", "Lighting Keywords.md")
    if os.path.exists(legacy):
        return legacy
    return primary


D = resolve_base_dir()
KB = resolve_keyword_bank(D)
STATE = os.path.join(D, "daily_state.json")
PYTHON = sys.executable
IMG_UA = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Referer": "https://www.taobao.com/",
}

try:
    if D not in sys.path:
        sys.path.insert(0, D)
    import proxy_config as _pc
    _INI_DEFAULTS = _pc.get_scraper_defaults()
except Exception:
    _INI_DEFAULTS = {}

KEYWORDS_PER_DAY = int(os.environ.get("KEYWORDS_PER_DAY", str(_INI_DEFAULTS.get("keywords_per_day", 5))))
CAP = int(os.environ.get("CAP", str(_INI_DEFAULTS.get("cap", 500))))
TARGET = int(os.environ.get("TARGET", str(_INI_DEFAULTS.get("target", 100))))
PAUSE_SECONDS = int(os.environ.get("PAUSE_SECONDS", str(_INI_DEFAULTS.get("pause_seconds", 300))))
STYLE_ONLY = (
    os.environ.get("STYLE_ONLY", "1" if _INI_DEFAULTS.get("style_only", False) else "0") == "1"
)

# Category folder mapping (English name)
CATEGORY_MAP = {
    "Wall Light": "Wall Light",
    "Ceiling Light": "Ceiling Light",
    "Floor Lamp": "Floor Lamp",
    "Table Lamp": "Table Lamp",
    "Pendant Light": "Pendant Light",
    "Chandelier": "Chandelier",
    "Cluster Chandelier": "Cluster Chandelier",
}

# Category order (user-specified)
CATEGORY_ORDER = [
    "Wall Light", "Ceiling Light", "Floor Lamp", "Table Lamp",
    "Pendant Light", "Chandelier", "Cluster Chandelier",
]


def safe_price_float(val) -> float:
    try:
        return float(val)
    except (TypeError, ValueError):
        return 0.0


def parse_keyword_bank(style_only: bool = STYLE_ONLY):
    """Parse Lighting Keywords.md into structured list."""
    with open(KB, encoding="utf-8") as f:
        content = f.read()

    entries = []
    current_category = None
    current_section = None

    for line in content.split("\n"):
        cat_match = re.match(r"^## (.+?)\s*\(", line)
        if cat_match:
            current_category = cat_match.group(1).strip()
            current_section = None
            continue

        sec_match = re.match(r"^### (.+?)(?:\s*\(|$)", line)
        if sec_match:
            current_section = sec_match.group(1).strip()
            continue

        kw_match = re.match(r"^- (.+?)\s*—\s*(.+)$", line)
        if kw_match and current_category:
            if style_only and current_section != "Style":
                continue
            en = kw_match.group(1).strip()
            cn = kw_match.group(2).strip()
            entries.append({
                "category": current_category,
                "section": current_section or "",
                "en": en,
                "cn": cn,
            })

    def cat_key(e):
        try:
            return CATEGORY_ORDER.index(e["category"])
        except ValueError:
            return 999

    entries.sort(key=cat_key)
    return entries


def load_state():
    if os.path.exists(STATE):
        with open(STATE, encoding="utf-8") as f:
            return json.load(f)
    return {"processed": [], "last_run": None, "runs": []}


def save_state(state):
    state["last_run"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def check_published(cn_term):
    """Check if a Chinese term is published on Taobao.

    Returns (status, output) where status is 'published', 'not_published', 'punish', or 'error'.
    """
    r = subprocess.run(
        [PYTHON, os.path.join(D, "find_terms.py"), cn_term],
        capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=D, timeout=60,
    )
    out = (r.stdout or "") + ("\n" + r.stderr if r.stderr else "")
    if "PUBLISHED" in out:
        return "published", out
    if "PUNISH" in out or r.returncode == 2:
        return "punish", out
    if "fallback/404" in out or "no-cards" in out or "cards= 0" in out:
        return "not_published", out
    if "ERR " in out or r.returncode != 0:
        return "error", out
    return "not_published", out


def build_variant_candidates(cn_term: str) -> list[str]:
    """Generate style/material-preserving fallback variants without stripping the modifier."""
    fixtures = ["挑空吊灯", "单头吊灯", "吸顶灯", "落地灯", "壁灯", "台灯", "吊灯"]
    fixture = next((f for f in fixtures if cn_term.endswith(f)), "")
    if not fixture:
        fixture = next((f for f in fixtures if f in cn_term), "")
    if not fixture:
        return []

    prefix = cn_term.replace(fixture, "").strip()
    if not prefix:
        return []

    candidates = []
    # 1. Drop trailing 风 suffix (e.g. 波西米亚风壁灯 -> 波西米亚壁灯)
    if prefix.endswith("风") and len(prefix) > 1:
        candidates.append(prefix[:-1] + fixture)
    # 2. Lowercase/compact Latin prefixes (e.g. Art Deco落地灯 -> artdeco落地灯)
    if re.search(r"[A-Za-z]", prefix):
        compact = re.sub(r"\s+", "", prefix).lower()
        candidates.append(compact + fixture)
    # 3. Known material stand-ins
    for old_m, new_m in (("石材", "大理石"), ("纸艺", "纸")):
        if old_m in prefix:
            candidates.append(prefix.replace(old_m, new_m) + fixture)
    # 4. Fixture synonyms while preserving style/material prefix
    if fixture == "单头吊灯":
        candidates.append(prefix + "小吊灯")
        if prefix.endswith("风") and len(prefix) > 1:
            candidates.append(prefix[:-1] + "小吊灯")
            candidates.append(prefix[:-1] + "单头吊灯")
        candidates.append(prefix + "吊灯")
    elif fixture == "挑空吊灯":
        candidates.append(prefix + "楼梯吊灯")
        candidates.append(prefix + "复式吊灯")
    # 5. Room qualifier / shortened form
    candidates.append(prefix + fixture + "客厅")
    if prefix.endswith("风") and len(prefix) > 1:
        candidates.append(prefix[:-1] + "灯")

    deduped = []
    for v in candidates:
        if v and v != cn_term and v not in deduped:
            deduped.append(v)
    return deduped


def probe_variants(cn_term):
    """Probe alternative phrasings for a 404 term.

    Returns (best_term_or_None, status, stdout) where status is 'ok', 'punish', or 'none'.
    """
    variants = build_variant_candidates(cn_term)
    if not variants:
        return None, "none", ""

    r = subprocess.run(
        [PYTHON, os.path.join(D, "probe_rates.py")] + variants,
        capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=D, timeout=180,
    )
    out = (r.stdout or "") + ("\n" + r.stderr if r.stderr else "")
    if "PUNISH" in out and "PUBLISHED" not in out:
        return None, "punish", out

    for line in out.strip().split("\n"):
        if "PUBLISHED" in line:
            parts = line.split()
            if parts:
                return parts[0], "ok", out
    return None, "none", out


def collect_raw(en_name, cn_term, cap=500):
    """Collect raw items from Taobao. Returns (returncode, stdout, stderr)."""
    r = subprocess.run(
        [PYTHON, os.path.join(D, "collect_raw.py"), en_name, cn_term, cn_term],
        capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=D,
        env={**os.environ, "CAP": str(cap)}, timeout=600,
    )
    return r.returncode, r.stdout or "", r.stderr or ""


def compute_dhash(img, size=(9, 8)) -> str:
    """Compute exact 64-bit horizontal gradient dHash (16 hex chars)."""
    gray = img.convert("L").resize(size, Image.LANCZOS)
    pixels = list(gray.get_flattened_data() if hasattr(gray, "get_flattened_data") else gray.getdata())
    hash_bits = 0
    bit_idx = 0
    for row in range(size[1]):
        row_offset = row * size[0]
        for col in range(size[0] - 1):
            if pixels[row_offset + col] > pixels[row_offset + col + 1]:
                hash_bits |= (1 << bit_idx)
            bit_idx += 1
    return format(hash_bits, "016x")


_DIRECT_IMG_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({})) if HAS_PILLOW else None


def compute_image_hashes(items, workers=6):
    """Download images strictly via regular direct IP (NEVER via proxy) and compute md5 + dHash."""
    if not HAS_PILLOW:
        return items

    def process_one(it):
        url = it.get("pic_url", "")
        if not url:
            return it
        try:
            req = urllib.request.Request(url, headers=IMG_UA)
            resp = _DIRECT_IMG_OPENER.open(req, timeout=15)
            data = resp.read()
            md5 = hashlib.md5(data).hexdigest()
            img = Image.open(io.BytesIO(data))
            dims = img.size
            dh = compute_dhash(img)
            it["pic_md5"] = md5
            it["pic_dhash"] = dh
            it["pic_dims"] = f"{dims[0]}x{dims[1]}"
        except Exception:
            pass
        return it

    with ThreadPoolExecutor(max_workers=workers) as ex:
        futures = [ex.submit(process_one, it) for it in items]
        for f in as_completed(futures):
            f.result()
    return items


def visual_dedupe(items, target=TARGET):
    """Full visual dedupe with corroboration tiers."""
    CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\ufffd]")
    for it in items:
        it["title"] = CTRL.sub("", str(it.get("title", ""))).strip()
    # Tier 1: num_iid
    seen_iid, deduped = set(), []
    for it in items:
        iid = str(it.get("num_iid", ""))
        if iid and iid not in seen_iid:
            seen_iid.add(iid)
            deduped.append(it)
    # Tier 2: exact title
    seen_title, deduped2 = set(), []
    for it in deduped:
        t = it["title"]
        if t not in seen_title:
            seen_title.add(t)
            deduped2.append(it)
    # Tier 3: image hashes
    print(f"  Computing image hashes ({len(deduped2)} images)...", flush=True)
    deduped2 = compute_image_hashes(deduped2)

    # Tier 4: visual dedupe
    def hamming(a, b):
        if not a or not b or len(a) != len(b):
            return 64
        return bin(int(a, 16) ^ int(b, 16)).count("1")

    def bigrams(t):
        t = re.sub(r"\s+", "", t)
        return {t[i:i + 2] for i in range(len(t) - 1)} if len(t) > 1 else {t}

    def tsim(a, b):
        A, B = bigrams(a), bigrams(b)
        return len(A & B) / len(A | B) if A and B else 0.0

    def pclose(x, y, tol=0.20):
        try:
            a, b = float(x), float(y)
        except (TypeError, ValueError):
            return False
        return a > 0 and b > 0 and abs(a - b) / max(a, b) <= tol

    kept, removed, md5_seen = [], [], {}
    for it in deduped2:
        md5, dh = it.get("pic_md5", ""), it.get("pic_dhash", "")
        if md5 and md5 in md5_seen:
            removed.append(("bytes", md5_seen[md5]))
            continue
        best_d, best_it = 64, None
        for k in kept:
            d = hamming(dh, k.get("pic_dhash", ""))
            if d < best_d:
                best_d, best_it = d, k
        if best_it and best_d <= 12:
            sim = tsim(it["title"], best_it["title"])
            if (
                best_d == 0
                or (best_d <= 4 and (sim >= 0.35 or pclose(str(it.get("price", "")), str(best_it.get("price", "")))))
                or (best_d <= 12 and sim >= 0.55)
            ):
                removed.append(("visual", f"d{best_d} sim{sim:.2f}"))
                continue
        kept.append(it)
        if md5:
            md5_seen[md5] = it["num_iid"]
    return kept[:target], len(deduped2), len(removed)


def build_gallery_html(en_name, translation, items):
    """Build HTML gallery page."""
    en_esc = escape(str(en_name))
    tr_esc = escape(str(translation or ""))
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{en_esc} — {len(items)} items</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; background: #f5f5f5; padding: 20px; }}
  h1 {{ text-align: center; margin-bottom: 8px; font-size: 1.4rem; color: #333; }}
  .subtitle {{ text-align: center; color: #888; font-size: 0.85rem; margin-bottom: 20px; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 16px; max-width: 1400px; margin: 0 auto; }}
  .card {{ background: #fff; border-radius: 8px; overflow: hidden; box-shadow: 0 1px 3px rgba(0,0,0,0.1); transition: transform 0.15s; }}
  .card:hover {{ transform: translateY(-2px); box-shadow: 0 4px 12px rgba(0,0,0,0.15); }}
  .card img {{ width: 100%; aspect-ratio: 1; object-fit: cover; display: block; }}
  .card-body {{ padding: 10px 12px; }}
  .card-title {{ font-size: 0.78rem; color: #333; line-height: 1.3; height: 2.6em; overflow: hidden; margin-bottom: 6px; }}
  .card-price {{ font-size: 0.9rem; font-weight: 700; color: #e4393c; }}
  .card-shop {{ font-size: 0.7rem; color: #999; margin-top: 4px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  .card-link {{ display: block; text-decoration: none; color: inherit; }}
  .card-link:hover .card-title {{ color: #e4393c; }}
  footer {{ text-align: center; margin-top: 30px; color: #aaa; font-size: 0.75rem; }}
</style>
</head>
<body>
<h1>{en_esc}</h1>
<p class="subtitle">{tr_esc} · {len(items)} unique items · Sorted by price</p>
<div class="grid">
"""
    items_sorted = sorted(items, key=lambda x: safe_price_float(x.get("price", 0)))
    for it in items_sorted:
        pic = it.get("pic_url") or ""
        img_url = (
            pic.replace("_60x60.jpg", ".jpg")
            .replace("_80x80.jpg", ".jpg")
            .replace("_120x120.jpg", ".jpg")
            if pic
            else ""
        )
        html += f"""<a class="card-link" href="{escape(str(it.get('detail_url', '')))}" target="_blank">
  <div class="card">
    <img src="{escape(img_url)}" alt="" loading="lazy">
    <div class="card-body">
      <div class="card-title">{escape(str(it.get('title', '')))}</div>
      <div class="card-price">¥{escape(str(it.get('price', '')))}</div>
      <div class="card-shop">{escape(str(it.get('shop_name', '')))}</div>
    </div>
  </div>
</a>
"""
    html += f"""</div>
<footer>Generated from Taobao anonymous view · {en_esc} · {len(items)} items · {datetime.now().strftime("%Y-%m-%d")}</footer>
</body>
</html>"""
    return html


def process_keyword(kw_entry):
    """Process a single keyword: check, collect, dedupe, gallery."""
    en = kw_entry["en"]
    cn = kw_entry["cn"]
    category = kw_entry["category"]

    print(f"\n{'='*60}")
    print(f"Processing: {en} ({cn})")
    print(f"Category: {category}")
    print(f"{'='*60}", flush=True)

    # Step 1: Check if published
    pub_status, check_out = check_published(cn)
    if pub_status == "punish":
        print("  PUNISH wall detected during probe — stopping.", flush=True)
        return {"keyword": en, "cn": cn, "status": "punish", "reason": "punish wall during find_terms"}
    if pub_status == "error":
        print(f"  Probe error: {check_out.strip()[:200]}", flush=True)
        return {"keyword": en, "cn": cn, "status": "error", "reason": "find_terms network/script error"}
    if pub_status != "published":
        print("  404 — probing style-preserving variants...", flush=True)
        cn_best, probe_status, probe_out = probe_variants(cn)
        if probe_status == "punish":
            print("  PUNISH wall detected during variant probe — stopping.", flush=True)
            return {"keyword": en, "cn": cn, "status": "punish", "reason": "punish wall during probe_variants"}
        if cn_best:
            cn = cn_best
            print(f"  Using stand-in: {cn_best}", flush=True)
        else:
            print("  No published variant found — SKIPPED", flush=True)
            return {"keyword": en, "cn": kw_entry["cn"], "status": "skipped", "reason": "no published variant"}

    # Step 2: Collect raw (ensure comfortable buffer above TARGET for visual dedupe)
    collect_cap = max(CAP, TARGET * 3)
    print(f"  Collecting raw (CAP={collect_cap})...", flush=True)
    rc, collect_out, collect_err = collect_raw(en, cn, collect_cap)
    if rc == 2 or "ABORT: hit consecutive punish wall" in collect_out:
        print("  PUNISH wall hit during collect_raw — stopping.", flush=True)
        return {"keyword": en, "cn": cn, "status": "punish", "reason": "punish wall during collect_raw"}
    if rc != 0:
        msg = (collect_err or collect_out).strip()[-240:]
        print(f"  collect_raw failed (rc={rc}): {msg}", flush=True)
        return {"keyword": en, "cn": cn, "status": "error", "reason": f"collect_raw exit {rc}"}

    # Step 3: Visual dedupe + gallery
    json_path = os.path.join(D, f"{en}.json")
    if not os.path.exists(json_path):
        return {"keyword": en, "cn": cn, "status": "error", "reason": "No output file"}
    with open(json_path, encoding="utf-8") as f:
        data = json.load(f)
    items = data[0]["items"]
    if not items:
        return {"keyword": en, "cn": cn, "status": "error", "reason": "0 items collected"}
    kept, unique_count, removed_count = visual_dedupe(items, target=TARGET)

    # Top up only if we hit collect_cap (so higher bands remain) and still < TARGET
    if len(kept) < TARGET and len(items) >= collect_cap:
        extra_cap = max(collect_cap + 400, 1000)
        print(f"  Below {TARGET} ({len(kept)}), topping up with CAP={extra_cap}...", flush=True)
        rc2, _, _ = collect_raw(en, cn, extra_cap)
        if rc2 == 0 and os.path.exists(json_path):
            with open(json_path, encoding="utf-8") as f:
                data = json.load(f)
            items = data[0]["items"]
            kept, unique_count, removed_count = visual_dedupe(items, target=TARGET)
            print(f"  After top-up: {len(kept)} items", flush=True)

    data[0]["items"] = kept
    # Save deduped
    deduped_path = os.path.join(D, f"{en}_deduped.json")
    with open(deduped_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    # Generate gallery in canonical root category folder AND Lighting Fixtures/<Category>/
    cat_folder = CATEGORY_MAP.get(category, category)
    out_dir = os.path.join(D, cat_folder)
    os.makedirs(out_dir, exist_ok=True)
    html = build_gallery_html(en, data[0].get("translation", cn), kept)
    html_path = os.path.join(out_dir, f"{en}.html")
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html)

    lf_dir = os.path.join(D, "Lighting Fixtures", cat_folder)
    os.makedirs(lf_dir, exist_ok=True)
    lf_html_path = os.path.join(lf_dir, f"{en}.html")
    shutil.copy2(html_path, lf_html_path)

    result = {
        "raw": len(items),
        "unique": unique_count,
        "final": len(kept),
        "removed": removed_count,
        "gallery": html_path,
        "lf_gallery": lf_html_path,
        "deduped_json": deduped_path,
    }

    print(f"  Raw: {result['raw']} | Unique: {result['unique']} | Final: {result['final']} (removed {removed_count})")
    print(f"  Gallery: {result['gallery']}")
    print(f"  Lighting Fixtures copy: {result['lf_gallery']}", flush=True)

    return {
        "keyword": en,
        "cn": cn,
        "category": category,
        "status": "done",
        "raw": result["raw"],
        "unique": result["unique"],
        "final": result["final"],
        "removed": result["removed"],
        "gallery": result["gallery"],
        "lf_gallery": result["lf_gallery"],
        "deduped_json": result["deduped_json"],
    }


def main():
    print("Daily Taobao Keyword Processor")
    print(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Base dir: {D}")
    print(f"Keyword bank: {KB}")
    print(f"Keywords per day: {KEYWORDS_PER_DAY}")
    print(f"CAP: {CAP} | TARGET: {TARGET} | STYLE_ONLY: {STYLE_ONLY}")

    keywords = parse_keyword_bank()
    print(f"\nTotal keywords in bank: {len(keywords)}")

    state = load_state()
    processed_set = set(state.get("processed", []))

    remaining = [kw for kw in keywords if kw["en"] not in processed_set]
    print(f"Processed so far: {len(processed_set)}")
    print(f"Remaining: {len(remaining)}")

    if not remaining:
        print("\nAll keywords processed! Reset state to restart.")
        return

    batch = remaining[:KEYWORDS_PER_DAY]
    print(f"\nProcessing {len(batch)} keywords this run:")
    for kw in batch:
        print(f"  - {kw['en']} ({kw['cn']}) [{kw['category']}]")

    results = []
    for idx, kw in enumerate(batch):
        start = time.time()
        result = process_keyword(kw)
        result["duration_s"] = round(time.time() - start, 1)
        results.append(result)

        # Only record as processed on success or genuine 404 skip — never on transient error/punish
        if result["status"] in ("done", "skipped"):
            if kw["en"] not in state["processed"]:
                state["processed"].append(kw["en"])
            save_state(state)

        if result["status"] == "punish":
            print("\nStopping batch early due to punish wall.", flush=True)
            break

        # Pause between keywords (skip sleep after final keyword in batch)
        if idx < len(batch) - 1 and PAUSE_SECONDS > 0:
            print(f"\nPausing {PAUSE_SECONDS}s before next keyword...", flush=True)
            time.sleep(PAUSE_SECONDS)

    state["runs"].append({
        "date": datetime.now().strftime("%Y-%m-%d"),
        "time": datetime.now().strftime("%H:%M:%S"),
        "count": len(results),
        "results": results,
    })
    save_state(state)

    print(f"\n{'='*60}")
    print("RUN SUMMARY")
    print(f"{'='*60}")
    for r in results:
        if r["status"] == "done":
            print(f"  ✓ {r['keyword']}: {r['raw']} raw -> {r['final']} final ({r['duration_s']}s)")
        elif r["status"] == "skipped":
            print(f"  ✗ {r['keyword']}: SKIPPED ({r['reason']})")
        else:
            print(f"  ✗ {r['keyword']}: {r['status'].upper()} ({r['reason']})")

    total_time = sum(r.get("duration_s", 0) for r in results)
    print(f"\nTotal time: {total_time:.0f}s ({total_time/60:.1f} min)")
    print(f"State saved: {STATE}")


if __name__ == "__main__":
    main()
