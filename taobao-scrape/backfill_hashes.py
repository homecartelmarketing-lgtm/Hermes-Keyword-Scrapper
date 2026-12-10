"""Backfill image hashes for corpus items that predate the hashing step.

img.alicdn.com is a plain image CDN with no risk control (verified reachable), so this is normal
asset traffic, not catalogue crawling. Resumable: results accumulate in spikes/hash_cache.json keyed
by num_iid, so a killed run keeps its work.
"""
import glob
import hashlib
import io
import json
import os
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from PIL import Image

try:
    import proxy_config  # noqa: F401
    D = proxy_config.resolve_base_dir(__file__)
except ImportError:
    D = os.environ.get("TAOBAO_SCRAPE_DIR") or os.path.dirname(os.path.abspath(__file__))

CACHE = os.path.join(D, "spikes", "hash_cache.json")
UA = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Referer": "https://www.taobao.com/",
}

os.makedirs(os.path.dirname(CACHE), exist_ok=True)
cache = json.load(open(CACHE, encoding="utf-8")) if os.path.exists(CACHE) else {}
need = {}
for f in glob.glob(os.path.join(D, "*_items.jsonl")):
    with open(f, encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            iid = str(r.get("num_iid") or "")
            if iid and r.get("pic_url") and iid not in cache:
                need[iid] = r["pic_url"]
print(f"cached {len(cache)} | to fetch {len(need)}")


def dhash(img, bits=8):
    g = img.convert("L").resize((bits + 1, bits), Image.LANCZOS)
    px = list(g.get_flattened_data() if hasattr(g, "get_flattened_data") else g.getdata())
    rows = [px[i * (bits + 1):(i + 1) * (bits + 1)] for i in range(bits)]
    return "".join(f"{sum((r[c] > r[c + 1]) << (7 - c) for c in range(bits)):04x}" for r in rows)


_DIRECT_IMG_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def work(item):
    iid, url = item
    try:
        if "proxy_config" in globals() and hasattr(proxy_config, "fetch_image_direct"):
            b = proxy_config.fetch_image_direct(url, headers=UA, timeout=25)
        else:
            b = _DIRECT_IMG_OPENER.open(urllib.request.Request(url, headers=UA), timeout=25).read()
        if len(b) < 1500:
            return iid, {"error": "stub"}
        im = Image.open(io.BytesIO(b))
        return iid, {
            "md5": hashlib.md5(b).hexdigest(),
            "dhash": dhash(im),
            "w": im.width,
            "h": im.height,
            "bytes": len(b),
        }
    except Exception as e:
        return iid, {"error": type(e).__name__}


done = err = 0
with ThreadPoolExecutor(max_workers=6) as ex:
    for iid, v in ex.map(work, list(need.items())):
        cache[iid] = v
        done += 1
        err += bool(v.get("error"))
        if done % 100 == 0:
            with open(CACHE, "w", encoding="utf-8") as cf:
                json.dump(cache, cf)
            print(f"  {done}/{len(need)} (errors {err})", flush=True)

with open(CACHE, "w", encoding="utf-8") as cf:
    json.dump(cache, cf)
usable = sum(1 for v in cache.values() if v.get("dhash"))
print(f"fetched {done} this run | cache now {len(cache)} entries, {usable} usable hashes, {err} errors")
