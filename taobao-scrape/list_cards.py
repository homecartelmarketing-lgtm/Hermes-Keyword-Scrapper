"""Parse Taobao's anonymous server-rendered list page over plain HTTP.

Usage: python list_cards.py <keyword> <page> <out.jsonl>
Emits one JSON line per product card: {kw, page, title, price, rating, url}.
Prices come from the search-result card (.disc-price), i.e. as the result gave them.
"""
import json
import re
import sys
from html.parser import HTMLParser
import proxy_config  # noqa: F401  -- direct by default; opt-in HTTP proxy + www->world fallback

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

UA = dict(proxy_config.DEFAULT_UA)
DEC = json.JSONDecoder()
CTRL = re.compile(r"[\x00-\x1f\ufffe\ufffd]")


class CardParser(HTMLParser):
    """Collects text inside each <a class="item">, bucketed by descendant class."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.cards = []
        self.cur = None
        self.depth = 0
        self.bucket = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        cls = (a.get("class") or "").split()
        if self.cur is not None:
            self.depth += 1
            for want, key in (
                ("item-title", "title"),
                ("disc-price", "price"),
                ("rate-score", "rating"),
                ("local-price", "local_price"),
                ("attrs-box", "attrs"),
            ):
                if want in cls:
                    self.bucket = key
                    self.cur.setdefault(key, "")
        elif tag == "a" and "item" in cls and (
            "/list/item/" in (a.get("href") or "") or "/item/" in (a.get("href") or "")
        ):
            self.cur = {"url": a["href"].split("?")[0], "title": "", "price": "", "rating": "", "attrs": ""}
            self.depth = 0

    def handle_endtag(self, tag):
        if self.cur is None:
            return
        if self.depth == 0:
            self.cards.append(self.cur)
            self.cur = None
            self.bucket = None
        else:
            self.depth -= 1
        self.bucket = None

    def handle_data(self, data):
        if self.cur is not None and self.bucket and data.strip():
            self.cur[self.bucket] = (self.cur[self.bucket] + " " + data.strip()).strip()


def _parse_json_cards(html):
    rows = []
    for m in re.finditer(r'\{"areaLimit"', html):
        try:
            o, _ = DEC.raw_decode(html[m.start():])
            if not isinstance(o, dict) or not o.get("itemId"):
                continue
            p = o.get("discntPriceYuan")
            if p is None:
                p = o.get("priceYuanDouble")
            rows.append(
                {
                    "url": f"https://item.taobao.com/item.htm?id={o['itemId']}",
                    "title": CTRL.sub("", o.get("itemName", "")),
                    "price": "" if p is None else (f"{p:g}" if isinstance(p, float) else str(p)),
                    "rating": str(o.get("descriptionMatchScore") or ""),
                    "attrs": "",
                }
            )
        except Exception:
            continue
    return rows


def fetch_cards(kw, extra=""):
    """Return the card list for one keyword, optional query string suffix (e.g. 'sort=price-asc')."""
    html, final, host_used, punished = proxy_config.fetch_list_page(kw, qs=extra, headers=UA, timeout=40)
    if punished:
        return [], html
    p = CardParser()
    p.feed(html)
    rows = [c for c in p.cards if c.get("url") and c.get("title")]
    if not rows:
        rows = _parse_json_cards(html)
    return rows, html


def main():
    kw, page, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    rows, html = fetch_cards(kw, "" if page == 1 else f"page={page}")
    blocked = proxy_config.is_punish_page(html) or (not rows and "goods-list-grid" not in html)
    print(f"{kw} p{page}: {len(rows)} cards with title+url | blocked={blocked} | bytes={len(html)}")
    with open(out, "a", encoding="utf-8") as f:
        for c in rows:
            c.update(kw=kw, page=page)
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    for c in rows:
        print(f'  Y{c["price"]:>8} {c["rating"]:>4} | {c["title"][:58]}')


if __name__ == "__main__":
    main()
