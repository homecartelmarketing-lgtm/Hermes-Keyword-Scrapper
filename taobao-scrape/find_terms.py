"""Which keyword phrasings does the list route publish? argv: terms..."""
import json
import os
import re
import sys
import time
import proxy_config  # noqa: F401  -- direct by default; opt-in HTTP proxy + www->world fallback

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

D = proxy_config.resolve_base_dir(__file__)
UA = dict(proxy_config.DEFAULT_UA)
DEC = json.JSONDecoder()
ok = []
punished_count = 0

for idx, kw in enumerate(sys.argv[1:]):
    if idx > 0:
        time.sleep(2.4)
    try:
        h, final, host_used, punished = proxy_config.fetch_list_page(kw, headers=UA, timeout=35)
    except Exception as e:
        print(f"  {kw:<18} ERR {type(e).__name__}: {e}", flush=True)
        continue
    if punished:
        punished_count += 1
        print(f"  {kw:<18} bytes={len(h):>7} cards= 0 PUNISH [{host_used}]", flush=True)
        continue
    cards = 0
    for m in re.finditer(r'\{"areaLimit"', h):
        try:
            o, _ = DEC.raw_decode(h[m.start():])
            if isinstance(o, dict) and o.get("itemId"):
                cards += 1
        except Exception:
            pass
    fb = "taglist-404" in final or 149000 < len(h) < 151000
    status = "PUBLISHED" if cards else ("fallback/404" if fb else "no-cards")
    print(f"  {kw:<18} bytes={len(h):>7} cards={cards:>2} {status} [{host_used}]", flush=True)
    if cards:
        ok.append(kw)

print(f"\npublished ({len(ok)}): {ok}")
print(proxy_config.format_bandwidth_summary())
spikes_dir = os.path.join(D, "spikes")
os.makedirs(spikes_dir, exist_ok=True)
with open(os.path.join(spikes_dir, "published_terms.json"), "w", encoding="utf-8") as f:
    json.dump(ok, f, ensure_ascii=False)
if punished_count and not ok:
    sys.exit(2)
