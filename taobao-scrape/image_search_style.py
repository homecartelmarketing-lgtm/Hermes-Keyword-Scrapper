"""Image-search-style graded neighbours: no cutoff, global pool, ranked by photo distance.

Two things the previous pass got wrong:
  1. hard distance cutoff (<=10) -> deleted the drifting 6th/7th/8th results entirely
  2. scored only inside one keyword family -> a look-alike found under a different keyword never
     appeared as a neighbour at all
Here every product gets its full ranked neighbour list across the whole corpus, banded the way a
visual search trails off: exact -> near -> drifting -> weak.
"""
import glob
import io
import json
import re

D = r"C:\Users\HC Development\taobao-scrape"
CTRL = re.compile(r"[\x00-\x1f\ufffe\ufffd]")
cache = json.load(io.open(D + r"\spikes\hash_cache.json", encoding="utf-8"))

rows = {}
for f in glob.glob(D + r"\*_items.jsonl"):
    for l in io.open(f, encoding="utf-8"):
        r = json.loads(l)
        iid = str(r.get("num_iid") or "")
        if iid and iid not in rows:
            rows[iid] = r

items = {}
for iid, r in rows.items():
    h = cache.get(iid, {})
    try:
        price = float(r.get("price") or 0)
    except (TypeError, ValueError):
        continue
    if not h.get("dhash") or price <= 0:
        continue
    items[iid] = {"num_iid": iid, "title": CTRL.sub("", r.get("title", "")), "price": price,
                  "pic_url": r.get("pic_url"), "detail_url": r.get("detail_url"),
                  "kw": r.get("keyword") or r.get("kw") or "", "dhash": h["dhash"],
                  "md5": h.get("md5"), "shop": r.get("shop_name")}
ids = list(items)
print(f"global pool: {len(items)} products (cross-keyword, no cutoff)")


def band(d, same_bytes):
    if same_bytes or d == 0:
        return "exact"
    if d <= 4:
        return "near"
    if d <= 12:
        return "drifting"
    if d <= 20:
        return "weak"
    return "far"


pre = {i: int(items[i]["dhash"], 16) for i in ids}
adj = {i: [] for i in ids}
for i, a in enumerate(ids):
    ra = pre[a]
    for b in ids[i + 1:]:
        d = bin(ra ^ pre[b]).count("1")
        if d <= 28:
            adj[a].append((d, b))
            adj[b].append((d, a))
print(f"pairwise pass done: {sum(len(v) for v in adj.values()) // 2} candidate pairs within dHash<=28")

out = []
for a in ids:
    ref = items[a]
    rp, rm = ref["price"], ref["md5"]
    nb = []
    for d, b in adj[a]:
        o = items[b]
        nb.append({"num_iid": b, "price": o["price"], "dist": d,
                   "band": band(d, bool(rm and rm == o["md5"])),
                   "save_pct": round((1 - o["price"] / rp) * 100, 1),
                   "title": o["title"], "pic_url": o["pic_url"], "detail_url": o["detail_url"],
                   "kw": o["kw"], "shop": o.get("shop")})
    nb.sort(key=lambda c: (c["dist"], c["price"]))
    counts = {b: sum(1 for c in nb if c["band"] == b) for b in ("exact", "near", "drifting", "weak", "far")}
    out.append({**{k: ref[k] for k in ("num_iid", "title", "price", "pic_url", "detail_url", "kw", "shop")},
                "bands": counts, "n_le12": sum(1 for c in nb if c["dist"] <= 12),
                "n_le20": sum(1 for c in nb if c["dist"] <= 20),
                "neighbours": nb[:60]})

out.sort(key=lambda p: (-p["bands"]["exact"] - p["bands"]["near"], -p["n_le20"], -p["price"]))
json.dump({"_meta": {"pool": len(items), "scope": "global across all keywords", "cutoff": "none (banded)",
                     "bands": {"exact": "same image bytes or dHash 0", "near": "dHash 1-4",
                               "drifting": "5-12", "weak": "13-20", "far": "21-28"},
                     "products": len(out)},
          "products": out},
          io.open(D + r"\image_search_style.json", "w", encoding="utf-8"), ensure_ascii=False)

tot = {b: sum(p["bands"][b] for p in out) for b in ("exact", "near", "drifting", "weak", "far")}
print("neighbour rows by band:", tot)
print(f"products with >=2 exact: {sum(1 for p in out if p['bands']['exact'] >= 2)}")
print(f"products with >=5 within dHash<=12 (exact+near+drifting): {sum(1 for p in out if p['n_le12'] >= 5)}")
print(f"products with >=10 within dHash<=20: {sum(1 for p in out if p['n_le20'] >= 10)}")
print(f"median neighbours within dHash<=20: {sorted(p['n_le20'] for p in out)[len(out)//2]}")

FOCUS = "732689590550"
f = next((p for p in out if p["num_iid"] == FOCUS), None)
if f:
    print(f"\n=== drift ladder for {FOCUS} (¥{f['price']:,.0f}, {f['kw']}) ===")
    print(f"bands: {f['bands']}")
    for n, c in enumerate(f["neighbours"][:16], 1):
        print(f"  #{n:>2} d={c['dist']:>2} {c['band']:<8} ¥{c['price']:>8,.0f} ({c['save_pct']:>6}%) "
              f"[{c['kw'][:10]}] {c['title'][:30]}")
