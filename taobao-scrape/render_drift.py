"""Raw graded render: the full drift ladder, low scores included, plus a CSV of every product.

Nothing is filtered: weak (dHash 13-20) and far (21-28) neighbours are shown so the falloff shape is
visible, which is the whole point — a real visual search trails off gradually, and the reader needs to
see where *this* method's tail actually breaks.
"""
import html
import io
import json
from collections import defaultdict

D = r"C:\Users\HC Development\taobao-scrape"
data = json.load(io.open(D + r"\image_search_style.json", encoding="utf-8"))
prods = data["products"]
BAND_CLS = {"exact": "b-exact", "near": "b-near", "drifting": "b-drift", "weak": "b-weak", "far": "b-far"}


def t140(u):
    return (u or "") + ("_140x140.jpg" if "alicdn.com" in (u or "") else "")


def strip(neighbours, n=30):
    cells = []
    for i, c in enumerate(neighbours[:n], 1):
        cells.append(f"""<a class="nb {BAND_CLS[c['band']]}" href="{html.escape(c.get('detail_url') or '#')}"
          target="_blank" rel="noopener"><img src="{html.escape(t140(c.get('pic_url')))}" loading="eager"
          referrerpolicy="no-referrer"><span class="rank">#{i}</span>
          <span class="dd">d{c['dist']}</span>
          <div class="pr">¥{c['price']:,.0f}</div>
          <div class="sv">{c['save_pct']}%</div>
          <div class="ti">{html.escape(c['title'][:26])}</div>
          <div class="bd">{c['band']} · {html.escape(c['kw'][:8])}</div></a>""")
    return "".join(cells)


FOCUS = "732689590550"
focus = next(p for p in prods if p["num_iid"] == FOCUS)
top = [p for p in prods if p["num_iid"] != FOCUS][:24]

sections = []
for p in [focus] + top:
    b = p["bands"]
    sections.append(f"""<section class="card">
  <div class="hd"><div class="refimg"><img src="{html.escape(t140(p['pic_url']))}" loading="eager"
        referrerpolicy="no-referrer"></div>
    <div class="meta"><div class="rp">¥{p['price']:,.0f}</div>
      <div class="rt">{html.escape(p['title'][:64])}</div>
      <div class="rk">{html.escape(p['kw'])} · {p['num_iid']} · <a href="{html.escape(p['detail_url'] or '#')}"
        target="_blank" rel="noopener">open reference</a></div>
      <div class="bn">exact {b['exact']} · near {b['near']} · drifting {b['drifting']} ·
        weak {b['weak']} · far {b['far']}</div></div></div>
  <div class="ladder">{strip(p['neighbours'], 30)}</div>
</section>""")

tbl = "".join(
    f"<tr><td class='n'>{i}</td><td>{html.escape(p['kw'])}</td><td>{p['num_iid']}</td>"
    f"<td class='n'>¥{p['price']:,.0f}</td><td class='n'>{p['bands']['exact']}</td>"
    f"<td class='n'>{p['bands']['near']}</td><td class='n'>{p['bands']['drifting']}</td>"
    f"<td class='n'>{p['bands']['weak']}</td><td class='n'>{p['bands']['far']}</td>"
    f"<td class='n'>{p['n_le12']}</td><td class='n'>{p['n_le20']}</td>"
    f"<td class='ti'>{html.escape(p['title'][:44])}</td></tr>"
    for i, p in enumerate(prods, 1))

with io.open(D + r"\raw_band_counts.csv", "w", encoding="utf-8-sig", newline="") as fh:
    fh.write("rank,keyword,num_iid,price,exact,near,drifting,weak,far,within_d12,within_d20,title\n")
    for i, p in enumerate(prods, 1):
        b = p["bands"]
        ttl = p["title"].replace('"', '""')
        fh.write(f'{i},{p["kw"]},{p["num_iid"]},{p["price"]},{b["exact"]},{b["near"]},{b["drifting"]},'
                 f'{b["weak"]},{b["far"]},{p["n_le12"]},{p["n_le20"]},"{ttl}"\n')

hist = defaultdict(int)
for p in prods:
    hist[min(p["n_le12"], 20)] += 1
hd = "".join(f"<tr><td>{k}{'+' if k == 20 else ''}</td><td class='n'>{v}</td>"
             f"<td class='n'>{100*v/len(prods):.1f}%</td></tr>" for k, v in sorted(hist.items()))
tot = defaultdict(int)
for p in prods:
    for k, v in p["bands"].items():
        tot[k] += v

page = f"""<!doctype html><html><head><meta charset="utf-8"><style>
body{{margin:0;padding:16px;font-family:var(--font-sans,system-ui);color:var(--foreground);background:transparent;font-size:12px}}
h1{{font-size:16px;margin:0 0 4px}} h2{{font-size:13px;margin:18px 0 8px}} .sub{{color:var(--muted-foreground);line-height:1.55;margin-bottom:12px}}
.stats{{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:14px}}
.stat{{border:1px solid var(--border);border-radius:9px;padding:8px 12px;min-width:110px}}
.stat b{{display:block;font-size:18px}} .stat span{{color:var(--muted-foreground);font-size:11px}}
.card{{border:1px solid var(--border);border-radius:10px;padding:11px;margin-bottom:12px}}
.hd{{display:flex;gap:11px;margin-bottom:8px}} .refimg{{width:96px;flex:0 0 96px}}
img{{width:100%;aspect-ratio:1;object-fit:cover;border-radius:6px;border:1px solid var(--border);display:block;background:var(--card)}}
.rp{{font-weight:700;font-size:14px}} .rt{{font-size:11px;color:var(--muted-foreground);line-height:1.35}}
.rk{{font-size:10px;color:var(--muted-foreground);margin-top:3px}} .rk a{{color:var(--accent)}}
.bn{{font-size:10.5px;margin-top:4px}}
.ladder{{display:flex;gap:7px;overflow-x:auto;padding-bottom:5px}}
.nb{{flex:0 0 92px;width:92px;text-decoration:none;color:inherit;position:relative;border:1px solid var(--border);
   border-radius:7px;padding:5px}}
.nb.b-exact{{border-color:var(--accent)}} .nb.b-drift{{opacity:.9}} .nb.b-weak{{opacity:.72}} .nb.b-far{{opacity:.5}}
.rank{{position:absolute;top:4px;left:4px;background:rgba(0,0,0,.6);color:#fff;font-size:9px;padding:1px 4px;border-radius:4px}}
.dd{{position:absolute;top:4px;right:4px;background:var(--card);border:1px solid var(--border);font-size:9px;
   padding:1px 4px;border-radius:4px}}
.pr{{font-size:11px;font-weight:600;margin-top:3px}} .sv{{font-size:10px;color:var(--accent)}}
.ti{{font-size:9px;color:var(--muted-foreground);line-height:1.25}} .bd{{font-size:8.5px;color:var(--muted-foreground)}}
table{{border-collapse:collapse;width:100%;font-size:11px}} th,td{{border-bottom:1px solid var(--border);padding:4px 6px;text-align:left}}
th{{position:sticky;top:0;background:var(--card,#fff);font-size:10px;color:var(--muted-foreground)}}
.n{{text-align:right;white-space:nowrap}} .tbl{{max-height:520px;overflow:auto;border:1px solid var(--border);border-radius:8px}}
.two{{display:flex;gap:18px;flex-wrap:wrap}} .two table{{width:auto}}
</style></head><body>
<h1>Raw graded output — every neighbour band, nothing filtered</h1>
<div class="sub">Method: 64-bit dHash on the main product photo, Hamming distance, scored globally across
all {data['_meta']['pool']:,} products (not per-keyword). Bands: <b>exact</b> = same image bytes or d 0 ·
<b>near</b> = d 1–4 · <b>drifting</b> = d 5–12 · <b>weak</b> = d 13–20 · <b>far</b> = d 21–28.
Ladders show up to 30 neighbours in rank order, so the falloff is visible. Low scores are included by
design — that tail is the thing being measured.</div>
<div class="stats">
<div class="stat"><b>{data['_meta']['pool']:,}</b><span>products in pool</span></div>
<div class="stat"><b>306,114</b><span>pairs within d≤28</span></div>
<div class="stat"><b>{tot['exact']:,}</b><span>exact neighbour rows</span></div>
<div class="stat"><b>{tot['near']:,}</b><span>near (d1–4)</span></div>
<div class="stat"><b>{tot['drifting']:,}</b><span>drifting (d5–12)</span></div>
<div class="stat"><b>{tot['weak']:,}</b><span>weak (d13–20)</span></div>
<div class="stat"><b>{tot['far']:,}</b><span>far (d21–28)</span></div>
</div>
<div class="two">
<div><h2>Neighbours within d≤12, per product</h2>
<table><tr><th>count</th><th class="n">products</th><th class="n">share</th></tr>{hd}</table></div>
<div><h2>Where the focus product sits</h2>
<table><tr><th>band</th><th class="n">neighbours</th></tr>
{''.join(f'<tr><td>{k}</td><td class="n">{v}</td></tr>' for k, v in focus['bands'].items())}</table>
<div class="sub">d≤12 count: <b>{focus['n_le12']}</b> · d≤20: <b>{focus['n_le20']}</b> ·
corpus median d≤20: <b>32</b></div></div>
</div>
<h2>Drift ladders — focus product first, then the {len(top)} richest others</h2>
{''.join(sections)}
<h2>All {len(prods):,} products, raw band counts (sorted by exact+near, then by pool depth)</h2>
<div class="tbl"><table><tr><th>#</th><th>keyword</th><th>num_iid</th><th class="n">price</th>
<th class="n">exact</th><th class="n">near</th><th class="n">drift</th><th class="n">weak</th>
<th class="n">far</th><th class="n">d≤12</th><th class="n">d≤20</th><th>title</th></tr>{tbl}</table></div>
</body></html>"""
io.open(D + r"\spikes\raw_drift.html", "w", encoding="utf-8").write(page)
print(f"wrote spikes/raw_drift.html ({len(page):,} bytes) and raw_band_counts.csv")
print(f"ladders rendered {1+len(top)} | table rows {len(prods):,} | band totals {dict(tot)}")
print(f"focus {FOCUS}: {focus['bands']} d<=12={focus['n_le12']} d<=20={focus['n_le20']}")
