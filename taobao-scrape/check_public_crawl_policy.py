"""Is /list/ deliberately public? Check robots.txt, meta robots, and the page's own guest limits."""
import re
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36",
      "Accept-Language": "zh-CN,zh;q=0.9"}


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30).read().decode("utf-8", "replace")


for host in ["https://www.taobao.com", "https://world.taobao.com"]:
    try:
        rb = get(host + "/robots.txt")
        allowed = re.findall(r"^Allow:\s*(.+)$", rb, re.M)
        disallowed = re.findall(r"^Disallow:\s*(.+)$", rb, re.M)
        print(f"{host}/robots.txt  ({len(rb)}B)")
        print("  ALLOW :", [a.strip() for a in allowed][:14])
        print("  DISALLOW:", [d.strip() for d in disallowed][:14])
        print("  sitemaps:", re.findall(r"(?i)^sitemap:\s*(.+)$", rb, re.M)[:4])
    except Exception as e:
        print(f"{host}/robots.txt -> {type(e).__name__}: {str(e)[:90]}")

html = get("https://www.taobao.com/list/product/%E5%8C%85%E8%B1%AA%E6%96%AF%E8%90%BD%E5%9C%B0%E7%81%AF.htm")
print("\n--- the list page's own crawler-facing signals ---")
for pat, label in [(r'<meta[^>]+name=["\']robots["\'][^>]*>', "meta robots"),
                   (r'<link[^>]+rel=["\']canonical["\'][^>]*>', "canonical"),
                   (r'<link[^>]+hreflang=["\'][^"\']+["\'][^>]*>', "hreflang alternates"),
                   (r'application/ld\+json', "JSON-LD structured data"),
                   (r'seoCommonBanner|seo[_-]?[a-z]+', "SEO module markers")]:
    m = re.findall(pat, html, re.I)
    print(f"  {label:26}: {len(m)} -> {str(m[:2])[:150]}")
print("  guest-gated strings present:",
      {s: html.count(s) for s in ["请登录", "s.taobao.com", "更多"]})
print("  total-count copy:", re.findall(r"共找到[0-9万]+件", html)[:2],
      "| cards served:", len(set(re.findall(r"/list/item/([A-Za-z0-9=+/]{20,})\.htm", html))))
