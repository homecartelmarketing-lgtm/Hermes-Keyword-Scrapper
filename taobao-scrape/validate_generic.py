"""Byte-validate photos + compute md5/dHash. argv: <keepfile> <itemsfile>"""
import hashlib, io, json, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
D = r"C:\Users\HC Development\taobao-scrape"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36",
      "Referer": "https://www.taobao.com/"}
items = json.load(io.open(D + "\\" + sys.argv[1], encoding="utf-8"))
print(f"candidates: {len(items)}")
def dhash(img, bits=8):
    g = img.convert("L").resize((bits+1, bits), Image.LANCZOS); px = list(g.getdata())
    rows = [px[i*(bits+1):(i+1)*(bits+1)] for i in range(bits)]
    return "".join(f"{sum((r[c] > r[c+1]) << (7-c) for c in range(bits)):04x}" for r in rows)
def work(it):
    for attempt in (1,2):
        try:
            b = urllib.request.urlopen(urllib.request.Request(it.get("pic_url"), headers=UA), timeout=25).read()
            if len(b) < 1500:
                if attempt == 1: time.sleep(0.4); continue
                return it, "stub"
            im = Image.open(io.BytesIO(b))
            if im.width <= 4 or im.height <= 4: return it, "tiny"
            it["pic_md5"] = hashlib.md5(b).hexdigest(); it["pic_dhash"] = dhash(im)
            it["pic_dims"] = f"{im.width}x{im.height}"; it["pic_bytes"] = len(b)
            return it, "ok"
        except Exception as e:
            if attempt == 2: return it, type(e).__name__
            time.sleep(0.6)
    return it, "unknown"
ok = bad = 0; kept = []; failed = []
with ThreadPoolExecutor(max_workers=6) as ex:
    for it, st in ex.map(work, items):
        if st == "ok": ok += 1; kept.append(it)
        else: bad += 1; failed.append((it["num_iid"], st))
print(f"validated {ok} | failed {bad}")
for f in failed[:6]: print("   FAIL", f)
json.dump(kept, io.open(D + "\\" + sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("wrote", sys.argv[2])
