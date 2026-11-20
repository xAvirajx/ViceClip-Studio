import urllib.request
import re

url = 'https://www.instagram.com/reel/DeFN43-hyPF/'
req = urllib.request.Request(url, headers={
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept-Language': 'en-US,en;q=0.9'
})
try:
    with urllib.request.urlopen(req, timeout=5) as res:
        html = res.read().decode('utf-8', errors='ignore')
        og_desc = re.search(r'<meta\s+property="og:description"\s+content="([^"]+)"', html)
        og_title = re.search(r'<meta\s+property="og:title"\s+content="([^"]+)"', html)
        desc = re.search(r'<meta\s+name="description"\s+content="([^"]+)"', html)
        print('og:title:', og_title.group(1) if og_title else 'None')
        print('og:desc:', og_desc.group(1)[:150] if og_desc else 'None')
        print('name=desc:', desc.group(1)[:150] if desc else 'None')
except Exception as e:
    print('Error:', e)
