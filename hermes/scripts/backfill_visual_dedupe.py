"""Backfill visual dedupe: re-process existing JSON files with image hash dedupe.
Downloads images, computes md5 + dHash, then applies corroboration-tier dedupe.

Usage: python backfill_visual_dedupe.py [--all | --file <keyword>.json] [--target 100]
"""
import argparse
import glob
import hashlib
import io
import json
import os
import re
import shutil
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from html import escape

try:
    from PIL import Image
    import urllib.request
    HAS_PILLOW = True
except ImportError:
    print("ERROR: Pillow not installed. pip install Pillow")
    sys.exit(1)

try:
    import proxy_config  # noqa: F401
except ImportError:
    proxy_config = None

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def resolve_base_dir() -> str:
    if proxy_config is not None:
        return proxy_config.resolve_base_dir(__file__)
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
    candidates.extend([os.getcwd(), r"C:\Users\HC Development\taobao-scrape"])
    for cand in candidates:
        if os.path.isdir(cand) and (
            os.path.isdir(os.path.join(cand, "Lighting Fixtures"))
            or os.path.isfile(os.path.join(cand, "collect_raw.py"))
        ):
            return cand
    return r"C:\Users\HC Development\taobao-scrape"


D = resolve_base_dir()
IMG_UA = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Referer": "https://www.taobao.com/",
}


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


_DIRECT_IMG_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def compute_hashes(items, workers=6):
    """Download images strictly via regular direct IP (NEVER via proxy) and compute md5 + dHash."""
    def process_one(it):
        url = it.get("pic_url", "")
        if not url:
            return it
        try:
            if proxy_config is not None and hasattr(proxy_config, "fetch_image_direct"):
                data = proxy_config.fetch_image_direct(url, headers=IMG_UA, timeout=15)
            else:
                req = urllib.request.Request(url, headers=IMG_UA)
                data = _DIRECT_IMG_OPENER.open(req, timeout=15).read()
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


def safe_price_float(val) -> float:
    try:
        return float(val)
    except (TypeError, ValueError):
        return 0.0


def visual_dedupe(items, target=200):
    """Full visual dedupe with corroboration tiers (skill-compliant)."""
    CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\ufffd]")
    for it in items:
        it["title"] = CTRL.sub("", str(it.get("title", ""))).strip()

    # Tier 1: num_iid dedupe
    seen_iid, deduped = set(), []
    for it in items:
        iid = str(it.get("num_iid", ""))
        if iid and iid not in seen_iid:
            seen_iid.add(iid)
            deduped.append(it)

    # Tier 2: exact title dedupe
    seen_title, deduped2 = set(), []
    for it in deduped:
        t = it["title"]
        if t not in seen_title:
            seen_title.add(t)
            deduped2.append(it)

    # Tier 3: Compute image hashes
    deduped2 = compute_hashes(deduped2)

    # Tier 4: Visual dedupe with corroboration
    kept, removed, md5_seen = [], [], {}
    for it in deduped2:
        md5 = it.get("pic_md5", "")
        dh = it.get("pic_dhash", "")
        title = it["title"]
        price = str(it.get("price", ""))

        if md5 and md5 in md5_seen:
            removed.append((it, f"identical image bytes to {md5_seen[md5]}"))
            continue

        best_d, best_it = 64, None
        for k in kept:
            d = hamming(dh, k.get("pic_dhash", ""))
            if d < best_d:
                best_d, best_it = d, k

        if best_it is not None and best_d <= 12:
            sim = tsim(title, best_it["title"])
            strong = best_d == 0 or (best_d <= 4 and (sim >= 0.35 or pclose(price, best_it.get("price", ""))))
            mid = best_d <= 12 and sim >= 0.55
            if strong or mid:
                removed.append((it, f"visual d{best_d} + title sim {sim:.2f} vs {best_it['num_iid']}"))
                continue

        kept.append(it)
        if md5:
            md5_seen[md5] = it["num_iid"]

    return kept[:target], removed


def _guess_category(json_path):
    """Guess category from keyword name."""
    name = os.path.basename(json_path).lower()
    if "wall light" in name or "壁灯" in name:
        return "Wall Light"
    if "ceiling light" in name or "吸顶灯" in name:
        return "Ceiling Light"
    if "floor lamp" in name or "落地灯" in name:
        return "Floor Lamp"
    if "table lamp" in name or "台灯" in name:
        return "Table Lamp"
    if "pendant light" in name or "单头吊灯" in name:
        return "Pendant Light"
    if "cluster" in name or "挑空" in name:
        return "Cluster Chandelier"
    if "chandelier" in name or "吊灯" in name:
        return "Chandelier"
    return "Other"


def _build_gallery(en_name, translation, items):
    en_esc = escape(str(en_name))
    tr_esc = escape(str(translation or ""))
    html = f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{en_esc} — {len(items)} items</title>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;background:#f5f5f5;padding:20px}}h1{{text-align:center;margin-bottom:8px;font-size:1.4rem;color:#333}}.subtitle{{text-align:center;color:#888;font-size:0.85rem;margin-bottom:20px}}.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:16px;max-width:1400px;margin:0 auto}}.card{{background:#fff;border-radius:8px;overflow:hidden;box-shadow:0 1px 3px rgba(0,0,0,0.1);transition:transform 0.15s}}.card:hover{{transform:translateY(-2px);box-shadow:0 4px 12px rgba(0,0,0,0.15)}}.card img{{width:100%;aspect-ratio:1;object-fit:cover;display:block}}.card-body{{padding:10px 12px}}.card-title{{font-size:0.78rem;color:#333;line-height:1.3;height:2.6em;overflow:hidden;margin-bottom:6px}}.card-price{{font-size:0.9rem;font-weight:700;color:#e4393c}}.card-shop{{font-size:0.7rem;color:#999;margin-top:4px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}.card-link{{display:block;text-decoration:none;color:inherit}}.card-link:hover .card-title{{color:#e4393c}}footer{{text-align:center;margin-top:30px;color:#aaa;font-size:0.75rem}}
</style></head><body>
<h1>{en_esc}</h1><p class="subtitle">{tr_esc} · {len(items)} unique items · Sorted by price</p>
<div class="grid">"""
    for it in sorted(items, key=lambda x: safe_price_float(x.get("price", 0))):
        pic = it.get("pic_url") or ""
        img = (
            pic.replace("_60x60.jpg", ".jpg")
            .replace("_80x80.jpg", ".jpg")
            .replace("_120x120.jpg", ".jpg")
            if pic
            else ""
        )
        html += (
            f'<a class="card-link" href="{escape(str(it.get("detail_url", "")))}" target="_blank">'
            f'<div class="card"><img src="{escape(img)}" alt="" loading="lazy">'
            f'<div class="card-body"><div class="card-title">{escape(str(it.get("title", "")))}</div>'
            f'<div class="card-price">¥{escape(str(it.get("price", "")))}</div>'
            f'<div class="card-shop">{escape(str(it.get("shop_name", "")))}</div></div></div></a>\n'
        )
    html += f"</div><footer>Generated from Taobao anonymous view · {en_esc} · {len(items)} items</footer></body></html>"
    return html


def process_file(json_path, target=200):
    """Process one JSON file with full visual dedupe."""
    ename = os.path.basename(json_path).replace(".json", "").replace("_deduped", "")
    print(f"\n{'='*60}")
    print(f"Backfilling: {ename}")
    print(f"{'='*60}")

    with open(json_path, encoding="utf-8") as f:
        data = json.load(f)

    items = data[0]["items"]
    raw_count = len(items)

    kept, removed = visual_dedupe(items, target)

    data[0]["items"] = kept
    out_path = json_path.replace(".json", "_visual.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    category = _guess_category(json_path)
    out_dir = os.path.join(D, category)
    os.makedirs(out_dir, exist_ok=True)

    html = _build_gallery(ename, data[0].get("translation", ""), kept)
    html_path = os.path.join(out_dir, f"{ename}.html")
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html)

    lf_dir = os.path.join(D, "Lighting Fixtures", category)
    os.makedirs(lf_dir, exist_ok=True)
    shutil.copy2(html_path, os.path.join(lf_dir, f"{ename}.html"))

    removal_kinds = Counter()
    for _, w in removed:
        if "bytes" in w:
            removal_kinds["bytes"] += 1
        else:
            removal_kinds["visual+corroborated"] += 1

    print(f"  Raw in file: {raw_count} -> After visual dedupe: {len(kept)} (removed {len(removed)})")
    print(f"  Removal kinds: {dict(removal_kinds)}")
    print(f"  Gallery: {html_path}")
    return ename, raw_count, len(kept), len(removed)


def main():
    parser = argparse.ArgumentParser(description="Visual dedupe backfill for scraped Taobao keyword JSONs.")
    parser.add_argument("--file", help="Single JSON file to process")
    parser.add_argument("--all", action="store_true", help="Process all *_deduped.json files (default)")
    parser.add_argument("--target", type=int, default=int(os.environ.get("TARGET", "200")), help="Max items to keep")
    args = parser.parse_args()

    print("Visual Dedupe Backfill")
    print(f"Started: {time.strftime('%Y-%m-%d %H:%M:%S')}")

    if args.file:
        fp = args.file if os.path.isabs(args.file) else os.path.join(D, args.file)
        files = [fp]
    else:
        files = [
            f for f in sorted(glob.glob(os.path.join(D, "*_deduped.json")))
            if "_visual" not in f.lower()
        ]

    if not files:
        print("No deduped files found.")
        return

    print(f"Files to backfill: {len(files)}")
    results = []
    for idx, f in enumerate(files):
        r = process_file(f, target=args.target)
        results.append(r)
        if idx < len(files) - 1:
            time.sleep(2)

    print(f"\n{'='*60}")
    print("BACKFILL SUMMARY")
    print(f"{'='*60}")
    for ename, raw, kept, removed in results:
        print(f"  {ename}: {raw} -> {kept} (removed {removed})")

    total_before = sum(r[1] for r in results)
    total_after = sum(r[2] for r in results)
    total_removed = sum(r[3] for r in results)
    print(f"\nTotal: {total_before} -> {total_after} (removed {total_removed})")


if __name__ == "__main__":
    main()
