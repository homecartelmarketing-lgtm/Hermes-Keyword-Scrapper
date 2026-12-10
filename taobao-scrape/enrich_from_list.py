"""Enrich list-page cards into schema-ready items over plain HTTP.

Usage: python enrich_from_list.py <cards.jsonl> <out.jsonl>
Per card: GET its /list/item/ page, pull num_iid + item.images[] from the SSR blob,
validate image candidates by downloading (reject 2x2 spacers and 1x1 anti-hotlink GIFs).
Carries title/price from the search-result card, detail_url from the page's own
item.taobao.com/item.htm?id= link.
"""
import hashlib
import io
import json
import random
import re
import sys
import time
import urllib.request

try:
    from PIL import Image as _PILImage

    def perceptual_hash(data):
        """dHash: 8x8 gradient signature over a 9x8 grayscale resize. Returns (hex, 'WxH')."""
        try:
            with _PILImage.open(io.BytesIO(data)) as im:
                g = im.convert("L").resize((9, 8))
                px = list(g.getdata())
                bits = 0
                for row in range(8):
                    for col in range(8):
                        left = px[row * 9 + col]
                        right = px[row * 9 + col + 1]
                        bits = (bits << 1) | (1 if left > right else 0)
                return f"{bits:016x}", f"{im.width}x{im.height}"
        except Exception:
            return None, None
except ImportError:  # Pillow absent -> byte-hash only
    def perceptual_hash(data):
        return None, None

SRC, DST = sys.argv[1], sys.argv[2]
LIMIT = int(sys.argv[3]) if len(sys.argv) > 3 else 10_000
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36",
      "Referer": "https://www.taobao.com/", "Accept-Language": "zh-CN,zh;q=0.9"}

ID_RE = re.compile(r'(https?://item\.taobao\.com/item\.htm\?id=(\d{6,}))')
IMG_RE = re.compile(r'(?:https?:)?//img\.alicdn\.com/imgextra/[^"\'\s\\]+?\.(?:jpg|jpeg|png|webp)')
ICE_RE = re.compile(r'"images":\s*\[([^\]]{0,3000})\]')


def get(url, binary=False, timeout=25):
    req = urllib.request.Request(url, headers=dict(UA, Accept="*/*"))
    with urllib.request.urlopen(req, timeout=timeout) as r:
        b = r.read()
    return b if binary else b.decode("utf-8", "replace")


def img_ok(u):
    """Real image, not a lazy-load spacer or hotlink-reject stub.
    Returns (ok, note, meta) where meta carries byte-hash and perceptual hash."""
    try:
        b = get(u, binary=True, timeout=15)
    except Exception as e:
        return False, type(e).__name__, {}
    if len(b) < 1500:
        return False, f"{len(b)}B", {}
    if b[:8] == b"\x89PNG\r\n\x1a\n" and b[16:24] == (2).to_bytes(4, "big") * 2:
        return False, "2x2", {}
    dhash, dims = perceptual_hash(b)
    return True, f"{len(b)}B", {
        "pic_md5": hashlib.md5(b).hexdigest(),
        "pic_dhash": dhash,
        "pic_dims": dims,
        "pic_bytes": len(b),
    }


rows = [json.loads(l) for l in io.open(SRC, encoding="utf-8")]
try:
    done = {json.loads(l).get("list_url") or json.loads(l).get("url")
            for l in io.open(DST, encoding="utf-8")}
except FileNotFoundError:
    done = set()

proc = 0
for i, c in enumerate(rows, 1):
    if c["url"] in done:
        continue
    if proc >= LIMIT:
        print(f"limit {LIMIT} reached; remaining items continue on next run")
        break
    proc += 1
    rec = {"kw": c.get("kw"), "title": c["title"], "price": str(c["price"]),
           "rating": c.get("rating"), "list_url": c["url"],
           "src_term": c.get("src_term"), "sort": c.get("sort")}
    rec.update(num_iid=None, detail_url=None, pic_url=None, img_note="")
    try:
        html = get(c["url"])
        m = ID_RE.search(html)
        if m:
            rec["detail_url"], rec["num_iid"] = m.group(1), m.group(2)
        cands = []
        blob = ICE_RE.search(html)
        ordered = (blob.group(1) if blob else "") + html
        for u in IMG_RE.findall(ordered):
            u = u if u.startswith("http") else "https:" + u
            if u not in cands:
                cands.append(u)
        for u in cands[:4]:
            ok, note, meta = img_ok(u)
            if ok:
                rec["pic_url"], rec["img_note"] = u, note
                rec.update(meta)
                break
            rec["img_note"] = (rec["img_note"] + f" | {note}").strip(" |")
    except Exception as e:
        rec["img_note"] = f"page:{type(e).__name__}"
    with io.open(DST, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f'{i:>2}/{len(rows)} id={rec["num_iid"]} pic={"OK " + rec["img_note"] if rec["pic_url"] else "NO " + rec["img_note"][:28]} | {rec["title"][:26]}', flush=True)
    time.sleep(3 + random.random() * 2)
print("enrichment complete")
