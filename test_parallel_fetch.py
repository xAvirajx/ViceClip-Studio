import urllib.request
import re
import html
import time
import json
from concurrent.futures import ThreadPoolExecutor, as_completed

with open("to_enrich.json", "r", encoding="utf-8") as f:
    to_enrich = json.load(f)

sample = to_enrich[:20]
print(f"Testing parallel fetch on {len(sample)} reels...")

def fetch_meta(item):
    sc = item["shortcode"]
    url = f"https://www.instagram.com/reel/{sc}/"
    req = urllib.request.Request(url, headers={
        "User-Agent": "facebookexternalhit/1.1 (+http://www.facebook.com/externalhit_uatext.php)",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
    })
    try:
        with urllib.request.urlopen(req, timeout=8) as res:
            text = res.read().decode("utf-8", errors="ignore")
            og_desc = re.search(r'<meta\s+property="og:description"\s+content="([^"]+)"', text)
            og_title = re.search(r'<meta\s+property="og:title"\s+content="([^"]+)"', text)
            desc_val = html.unescape(og_desc.group(1)) if og_desc else ""
            title_val = html.unescape(og_title.group(1)) if og_title else ""
            
            author = ""
            u_match = re.search(r'-\s*([a-zA-Z0-9._]+)\s+on\s+', desc_val) or re.search(r'@([a-zA-Z0-9._]+)', title_val) or re.search(r'([a-zA-Z0-9._]+)\s+on\s+Instagram', title_val)
            if u_match:
                author = "@" + u_match.group(1)
            
            return {
                "shortcode": sc,
                "author": author,
                "title": title_val[:60],
                "desc": desc_val[:80],
                "status": "OK"
            }
    except Exception as e:
        return {
            "shortcode": sc,
            "author": "",
            "title": "",
            "desc": str(e),
            "status": "ERROR"
        }

t0 = time.time()
with ThreadPoolExecutor(max_workers=8) as executor:
    futures = [executor.submit(fetch_meta, item) for item in sample]
    results = [f.result() for f in as_completed(futures)]

elapsed = time.time() - t0
print(f"Fetched {len(results)} items in {elapsed:.2f} seconds! ({elapsed/len(results):.2f}s per item)")
for r in results[:5]:
    print(f"  • [{r['shortcode']}] {r['author']:18} -> {r['title']}")
