import io
import json
import glob
import time
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36",
      "Referer": "https://www.taobao.com/"}
rows, missing_pic = [], 0
for f in glob.glob(r"C:\Users\HC Development\taobao-scrape\*_items.jsonl"):
    for l in io.open(f, encoding="utf-8"):
        r = json.loads(l)
        rows.append(r)
        if not r.get("pic_dhash") and not r.get("pic_url"):
            missing_pic += 1
nohash = [r for r in rows if not r.get("pic_dhash")]
print(f"rows {len(rows)} | no hash {len(nohash)} | no hash AND no pic_url {missing_pic}")
print("sample fields:", sorted([k for k in (nohash[0].keys() if nohash else [])]))

ok = fail = 0
for r in nohash[:5]:
    try:
        b = urllib.request.urlopen(urllib.request.Request(r["pic_url"], headers=UA), timeout=20).read()
        ok += 1
        print(f"  {r['num_iid']} bytes={len(b)} {'OK' if len(b) > 1500 else 'STUB'}")
    except Exception as e:
        fail += 1
        print(f"  {r['num_iid']} ERR {type(e).__name__}")
    time.sleep(0.4)
print(f"img.alicdn.com reachable: {ok} ok / {fail} fail -> backfill {'GO' if ok >= 4 else 'NO'}")
