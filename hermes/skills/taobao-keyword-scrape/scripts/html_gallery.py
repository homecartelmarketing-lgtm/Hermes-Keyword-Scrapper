"""HTML gallery generator: takes a deduped keyword JSON and writes a responsive card-grid HTML.

Usage: python scripts/html_gallery.py <deduped.json> <output_dir>/<keyword>.html
  or:  python scripts/html_gallery.py <deduped.json> <output_dir>/   (keyword from filename)
"""
import json
import os
import sys
from html import escape

INPUT = sys.argv[1]
OUT_ARG = sys.argv[2]

with open(INPUT, encoding="utf-8") as f:
    data = json.load(f)

items = data[0]["items"]
query = data[0]["query"]
translation = data[0].get("translation", "")

# Determine output path
if OUT_ARG.endswith(".html"):
    out_path = OUT_ARG
    out_dir = os.path.dirname(out_path)
else:
    out_dir = OUT_ARG
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, f"{query}.html")
os.makedirs(out_dir, exist_ok=True)

def _safe_price(item):
    try:
        return float(item.get("price", 0))
    except (TypeError, ValueError):
        return 0.0

# Sort by price
items_sorted = sorted(items, key=_safe_price)

html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{escape(query)} — {len(items_sorted)} items</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; background: #f5f5f5; padding: 20px; }}
  h1 {{ text-align: center; margin-bottom: 8px; font-size: 1.4rem; color: #333; }}
  .subtitle {{ text-align: center; color: #888; font-size: 0.85rem; margin-bottom: 20px; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 16px; max-width: 1400px; margin: 0 auto; }}
  .card {{ background: #fff; border-radius: 8px; overflow: hidden; box-shadow: 0 1px 3px rgba(0,0,0,0.1); transition: transform 0.15s; }}
  .card:hover {{ transform: translateY(-2px); box-shadow: 0 4px 12px rgba(0,0,0,0.15); }}
  .card img {{ width: 100%; aspect-ratio: 1; object-fit: cover; display: block; }}
  .card-body {{ padding: 10px 12px; }}
  .card-title {{ font-size: 0.78rem; color: #333; line-height: 1.3; height: 2.6em; overflow: hidden; margin-bottom: 6px; }}
  .card-price {{ font-size: 0.9rem; font-weight: 700; color: #e4393c; }}
  .card-shop {{ font-size: 0.7rem; color: #999; margin-top: 4px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  .card-link {{ display: block; text-decoration: none; color: inherit; }}
  .card-link:hover .card-title {{ color: #e4393c; }}
  footer {{ text-align: center; margin-top: 30px; color: #aaa; font-size: 0.75rem; }}
</style>
</head>
<body>
<h1>{escape(query)}</h1>
<p class="subtitle">{escape(translation)} · {len(items_sorted)} unique items · Sorted by price</p>
<div class="grid">
"""

for it in items_sorted:
    title = escape(it.get("title", ""))
    price = escape(str(it.get("price", "")))
    shop = escape(it.get("shop_name", ""))
    pic = it.get("pic_url", "")
    detail = it.get("detail_url", "")
    # Use higher-res image URL
    img_url = pic.replace("_60x60.jpg", ".jpg").replace("_80x80.jpg", ".jpg").replace("_120x120.jpg", ".jpg") if pic else ""

    html += f"""<a class="card-link" href="{escape(detail)}" target="_blank">
  <div class="card">
    <img src="{escape(img_url)}" alt="" loading="lazy">
    <div class="card-body">
      <div class="card-title">{title}</div>
      <div class="card-price">¥{price}</div>
      <div class="card-shop">{shop}</div>
    </div>
  </div>
</a>
"""

html += f"""</div>
<footer>Generated from Taobao anonymous view · {escape(query)} · {len(items_sorted)} items</footer>
</body>
</html>"""

with open(out_path, "w", encoding="utf-8") as f:
    f.write(html)

print(f"Gallery: {out_path} ({len(items_sorted)} items)")
