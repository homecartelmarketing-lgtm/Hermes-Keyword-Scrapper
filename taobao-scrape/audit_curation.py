"""Audit the rule-based curation: re-check drops for false positives, sample the kept set."""
import io
import json
import random
import re

allrows = [json.loads(l) for l in io.open("pool_all.jsonl", encoding="utf-8")]
keep = [json.loads(l) for l in io.open("pool_keep.jsonl", encoding="utf-8")]
keep_urls = {r["url"] for r in keep}
drop = [r for r in allrows if r["url"] not in keep_urls]

REINCLUDE = re.compile(r"进口.*(落地灯)|弹簧灯泡状")
back = [r for r in drop if REINCLUDE.search(r["title"]) and float(r["price"]) > 1000]
print(f"re-including {len(back)} wrongly-dropped items (real imported designer floor lamps):")
for r in back:
    print(f'   Y{r["price"]:>7} {r["title"][:52]}')

print(f"\nfinal kept: {len(keep) + len(back)}")
random.seed(7)
samp = random.sample(keep, 22)
print("\nrandom sample of KEPT titles (spot-check for false positives):")
for r in samp:
    flag = "  <-- CHECK" if re.search(r"吸顶|台灯$|壁灯|风扇|灯罩$", r["title"]) else ""
    print(f'   Y{r["price"]:>7} [{r["sort"]:<10}] {r["title"][:46]}{flag}')

susp = [r for r in keep if re.search(r"吸顶|壁灯|风扇", r["title"])]
print(f"\nkept-but-suspicious (ceiling/wall/fan words present): {len(susp)}")
for r in susp[:10]:
    print(f'   Y{r["price"]:>7} {r["title"][:52]}')
table = [r for r in keep if "台灯" in r["title"]]
print(f"kept titles also mentioning 台灯 (table lamp): {len(table)}")
for r in table[:6]:
    print(f'   Y{r["price"]:>7} {r["title"][:52]}')

with io.open("pool_final.jsonl", "w", encoding="utf-8") as f:
    for r in keep + back:
        r["kw"] = "包豪斯落地灯"
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
print("\nwrote pool_final.jsonl")
