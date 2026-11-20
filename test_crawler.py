import urllib.request
import re

url = 'https://www.instagram.com/reel/DeFN43-hyPF/'
req = urllib.request.Request(url, headers={
    'User-Agent': 'facebookexternalhit/1.1 (+http://www.facebook.com/externalhit_uatext.php)'
})
try:
    with urllib.request.urlopen(req, timeout=8) as res:
        html = res.read().decode('utf-8', errors='ignore')
        og_desc = re.search(r'<meta\s+property="og:description"\s+content="([^"]+)"', html)
        og_title = re.search(r'<meta\s+property="og:title"\s+content="([^"]+)"', html)
        print('og:title:', og_title.group(1) if og_title else 'None')
        print('og:desc:', og_desc.group(1)[:200] if og_desc else 'None')
except Exception as e:
    print('Error:', e)
