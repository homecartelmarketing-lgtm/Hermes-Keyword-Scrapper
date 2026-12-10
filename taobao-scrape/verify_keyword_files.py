import json
import os
import re
import sys

try:
    import proxy_config
    D = proxy_config.resolve_base_dir(__file__)
except ImportError:
    D = os.environ.get("TAOBAO_SCRAPE_DIR") or os.path.dirname(os.path.abspath(__file__))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

NEED = ("num_iid", "title", "pic_url", "price", "detail_url")
ESC = re.compile(r"\\u[0-9a-fA-F]{4}")


def safe_float(s):
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


targets = sys.argv[1:] or ["Modern Pendant Light.json", "金属枝形吊灯.json"]
for fn in targets:
    path = fn if os.path.isabs(fn) else os.path.join(D, fn)
    with open(path, encoding="utf-8") as fh:
        raw = fh.read()
    d = json.loads(raw)
    e = d[0]
    items = e.get("items", [])
    bad = [
        (it.get("num_iid"), k)
        for it in items
        for k in NEED
        if not isinstance(it.get(k), str) or not it.get(k).strip()
    ]
    ids = [str(it.get("num_iid", "")) for it in items]
    pr = sorted(p for p in (safe_float(x.get("price")) for x in items) if p is not None)
    all_num = bool(ids) and all(re.fullmatch(r"[0-9]{6,}", i) for i in ids)
    print(f"{fn}")
    print(
        f"   entries={len(d)} id={e['id']} query={e['query']!r} items={len(items)} "
        f"translation={e.get('translation')!r}"
    )
    print(
        f"   field errors={bad[:3] or 'NONE'} | ids unique={len(ids)==len(set(ids))} | "
        f"all numeric={all_num}"
    )
    cjk = re.search(r"[\u4e00-\u9fff]", raw)
    price_str = f"{pr[0]}-{pr[-1]} median {pr[len(pr)//2]}" if pr else "n/a"
    print(
        f"   escapes={len(ESC.findall(raw))} | literal CJK={'yes' if cjk else 'NO'} "
        f"(first: {cjk.group(0) if cjk else '-'}) | bytes={os.path.getsize(path)} | "
        f"price {price_str}"
    )
    if items:
        print(f"   sample: {json.dumps(items[0], ensure_ascii=False)[:160]}")
