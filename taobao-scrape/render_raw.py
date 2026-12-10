"""Render the raw pass: every product, hits and misses, with the true hit-rate up front."""
import html
import io
import json
from collections import defaultdict

D = r"C:\Users\HC Development\taobao-scrape"
rep = json.load(io.open(D + r"\raw_all_products.json", encoding="utf-8"))
prods = rep["products"]
meta = rep["_meta"]


def t140(u):
    """alicdn serves resized copies via a suffix; without this the page asks for ~290MB of full-size
    product photos and nothing finishes loading."""
    if not u:
        return ""
    return u + ("_140x140.jpg" if "alicdn.com" in u else "")


def thumb(p, cls="t"):
    u = html.escape(t140(p.get("pic_url") or ""))
    return (f'<a class="{cls}" href="{html.escape(p.get("detail_url") or "#")}" target="_blank" rel="noopener">'
            f'<img src="{u}" loading="eager" referrerpolicy="no-referrer" '
            f'onerror="this.style.opacity=.15" loading="eager"></a>')


hits = [p for p in prods if p["n_alts"] > 0]
misses = [p for p in prods if p["n_alts"] == 0]

rows = []
for p in hits:
    alts = "".join(
        f'<div class="alt">{thumb(a, "ath")}'
        f'<div class="ap">¥{a["price"]:,.0f} <span class="sv">−{a["save_pct"]}%</span></div>'
        f'<div class="at">{html.escape(a["title"][:34])}</div>'
        f'<div class="ab {a["tier"].replace(" ","")}">{a["tier"]} · d{a["dist"]}</div></div>'
        for a in p["alternatives"][:14])
    more = f'<div class="more">+{p["n_alts"]-14} more</div>' if p["n_alts"] > 14 else ""
    rows.append(f"""<tr><td class="cimg">{thumb(p, "rth")}</td>
<td><div class="rp">¥{p['price']:,.0f}</div><div class="rt">{html.escape(p['title'][:60])}</div>
<div class="rk">{html.escape(p['kw'])} · {p['num_iid']}</div></td>
<td class="num">{p['n_alts']}<br><small>{p['n_identical']}id {p['n_near']}nr {p['n_style']}st</small></td>
<td class="num">{f"−{p['best_save_pct']}%" if p['best_save_pct'] else '—'}</td>
<td class="alts">{alts}{more}</td></tr>""")

miss_rows = []
for kw, grp in [(k, [p for p in misses if p["kw"] == k]) for k in sorted({p["kw"] for p in misses})]:
    cells = "".join(f'<div class="m">{thumb(p, "mth")}<span>¥{p["price"]:,.0f}</span></div>' for p in grp)
    miss_rows.append(f'<h3>{html.escape(kw)} <small>{len(grp)} products, 0 cheaper matches</small></h3><div class="mgrid">{cells}</div>')

kwtbl = "".join(f"<tr><td>{html.escape(k)}</td><td class='num'>{v['products']}</td>"
                f"<td class='num'>{v['with_ge1']}</td><td class='num'>{100*v['with_ge1']/max(1,v['products']):.1f}%</td>"
                f"<td class='num'>{v['with_identical']}</td><td class='num'>{100*v['with_identical']/max(1,v['products']):.1f}%</td></tr>"
                for k, v in sorted(meta.get("per_keyword", {}).items() or
                                   {k: {"products": len([p for p in prods if p['kw'] == k]),
                                        "with_ge1": len([p for p in prods if p['kw'] == k and p['n_alts']]),
                                        "with_identical": len([p for p in prods if p['kw'] == k and p['n_identical']])}
                                    for k in {p["kw"] for p in prods}}.items(),
                                   key=lambda x: -x[1]["products"]))

dist = rep["distribution_of_alternatives_per_product"]
dtbl = "".join(f"<tr><td>{k} cheaper alternatives</td><td class='num'>{v}</td>"
               f"<td class='num'>{100*v/len(prods):.1f}%</td></tr>"
               for k, v in sorted(dist.items(), key=lambda x: int(x[0].split('-')[0].rstrip('+'))))

page = f"""<!doctype html><html><head><meta charset="utf-8"><style>
body{{margin:0;padding:16px;font-family:var(--font-sans,system-ui);color:var(--foreground);background:transparent;font-size:12px}}
h1{{font-size:16px;margin:0 0 6px}} h2{{font-size:13px;margin:18px 0 6px}} h3{{font-size:12px;margin:14px 0 4px}}
h3 small{{color:var(--muted-foreground);font-weight:400}}
.sub{{color:var(--muted-foreground);line-height:1.55;margin-bottom:12px}}
.stats{{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:14px}}
.stat{{border:1px solid var(--border);border-radius:9px;padding:8px 12px;min-width:120px}}
.stat b{{display:block;font-size:19px}} .stat span{{color:var(--muted-foreground);font-size:11px}}
table{{border-collapse:collapse;width:100%}} th,td{{border-bottom:1px solid var(--border);padding:6px;text-align:left;vertical-align:top}}
th{{font-size:11px;color:var(--muted-foreground);font-weight:600;position:sticky;top:0;background:var(--card,#fff)}}
.num{{text-align:right;white-space:nowrap}} .num small{{color:var(--muted-foreground);font-size:10px}}
img{{width:100%;aspect-ratio:1;object-fit:cover;border-radius:6px;border:1px solid var(--border);display:block;background:var(--card)}}
.cimg{{width:74px}} .rth{{display:block;width:74px}}
.rp{{font-weight:700;font-size:13px}} .rt{{color:var(--muted-foreground);font-size:11px;line-height:1.35}}
.rk{{font-size:10px;color:var(--muted-foreground);margin-top:2px}}
.alts{{width:46%}} .alts .alt{{display:inline-block;width:88px;margin:0 6px 8px 0;vertical-align:top;text-decoration:none;color:inherit}}
.ath{{display:block;width:88px}} .ap{{font-size:11px;font-weight:600}} .sv{{color:var(--accent);font-weight:600}}
.at{{font-size:9.5px;color:var(--muted-foreground);line-height:1.3}}
.ab{{font-size:9px;color:var(--muted-foreground)}} .ab.identical{{color:var(--accent);font-weight:600}}
.more{{font-size:10px;color:var(--muted-foreground)}}
.mgrid{{display:flex;flex-wrap:wrap;gap:6px}} .m{{width:58px;text-decoration:none;color:inherit;font-size:9.5px;
 color:var(--muted-foreground)}} .mth{{display:block;width:58px}}
</style></head><body>
<h1>Raw same-product yield — all {len(prods):,} products, nothing filtered out</h1>
<div class="sub">Every product in the corpus is listed below, including the {len(misses):,} with no cheaper match.
Similarity is scored within each keyword family (identical = same image bytes or dHash 0 · near = dHash ≤4 ·
same style = dHash ≤10 + title overlap). Prices are listing headline prices; per-variant prices are not
exposed to guests. <b>Read the hit-rate honestly:</b> this is what {len(prods):,} listings across
{len({p['kw'] for p in prods})} keywords actually contains.</div>

<div class="stats">
<div class="stat"><b>{len(prods):,}</b><span>products scored</span></div>
<div class="stat"><b>{len(hits)}</b><span>with ≥1 cheaper alt ({100*len(hits)/len(prods):.1f}%)</span></div>
<div class="stat"><b>{sum(1 for p in prods if p['n_identical'])}</b><span>with a photo-IDENTICAL cheaper alt ({100*sum(1 for p in prods if p['n_identical'])/len(prods):.1f}%)</span></div>
<div class="stat"><b>{len(misses):,}</b><span>with NO cheaper match ({100*len(misses)/len(prods):.1f}%)</span></div>
<div class="stat"><b>{meta['alternative_rows_total']}</b><span>total alternative rows</span></div>
</div>

<h2>Distribution</h2>
<table><tr><th>cheaper alternatives found</th><th class="num">products</th><th class="num">share</th></tr>{dtbl}</table>

<h2>Per keyword</h2>
<table><tr><th>keyword</th><th class="num">products</th><th class="num">≥1 alt</th><th class="num">rate</th>
<th class="num">identical</th><th class="num">rate</th></tr>{kwtbl}</table>

<h2>{len(hits)} products WITH cheaper alternatives (most matches first)</h2>
<table><tr><th></th><th>reference (priciest listing of that product)</th><th class="num">alts</th>
<th class="num">best save</th><th>cheaper alternatives</th></tr>{''.join(rows)}</table>

<h2>{len(misses):,} products with NO cheaper alternative</h2>
<div class="sub">Grouped by keyword. These are the honest denominator — a product appearing here means no
other listing in the corpus shares its photo closely enough at a lower price.</div>
{''.join(miss_rows)}
</body></html>"""
io.open(D + r"\spikes\raw_performance.html", "w", encoding="utf-8").write(page)
print(f"wrote spikes/raw_performance.html ({len(page):,} bytes)")
print(f"hit rows {len(hits)} | miss rows {len(misses)} | alt thumbs rendered "
      f"{sum(min(p['n_alts'],14) for p in hits)}")
