"""Probe published keyword pages for their marker rate. argv: terms...

File-based on purpose: the same logic in a shell `python -c` one-liner breaks on the brace escaping
in the payload regex, and reports a false 0 cards.
"""
import json
import os
import re
import sys
import time
import proxy_config  # noqa: F401  -- direct by default; opt-in HTTP proxy + www->world fallback

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

UA = dict(proxy_config.DEFAULT_UA)
DEC = json.JSONDecoder()
# MARKER env lets the probe measure whatever the keyword actually constrains
# (head-count for 单头 keywords, material for e.g. 金属吊灯). Default: single-head (Simplified + Traditional).
SINGLE = re.compile(
    os.environ.get(
        "MARKER",
        r"单头|單頭|单线|單線|一盏|一盞|迷你|小吊灯|小吊燈|床头|牀頭|床頭|单杆|單桿",
    )
)
CARD = re.compile(r'\{"areaLimit"')
pool = []
punished_count = 0

for idx, kw in enumerate(sys.argv[1:]):
    if idx > 0:
        time.sleep(3)
    try:
        h, final, host_used, punished = proxy_config.fetch_list_page(kw, headers=UA, timeout=30)
    except Exception as e:
        print(f"  {kw:<18} ERR {type(e).__name__}: {e}", flush=True)
        continue
    if punished:
        punished_count += 1
        print(f"  {kw:<18} PUNISH     cards= 0 [{host_used}]", flush=True)
        continue
    cards = []
    for m in CARD.finditer(h):
        try:
            o, _ = DEC.raw_decode(h[m.start():])
            if isinstance(o, dict) and o.get("itemId"):
                cards.append(o)
        except Exception:
            continue
    t = [re.sub(r"[\x00-\x1f]", "", c.get("itemName", "")) for c in cards]
    fb = "taglist-404" in final or 149000 < len(h) < 151000
    state = "PUBLISHED" if cards else ("404" if fb else "no-cards")
    hits = sum(1 for x in t if SINGLE.search(x))
    print(f"  {kw:<18} {state:<10} cards={len(cards):>2} single-head={hits:>2}/{len(t)} [{host_used}]", flush=True)
    if cards:
        pool.append((kw, len(cards), hits))

if pool:
    best = max(pool, key=lambda x: x[2] / max(1, x[1]))
    print(f"\nbest stand-in by marker rate: {best[0]} ({best[2]}/{best[1]})")
elif punished_count:
    sys.exit(2)
