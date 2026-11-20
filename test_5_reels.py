import urllib.request
import re
import html

test_shortcodes = ['Dc2xgyBOjgO', 'Dd34jqosyx_', 'DdtWma0uQ6q', 'DdwUon7sUlt', 'De_9XCHixR2']
for code in test_shortcodes:
    for prefix in ['reel', 'p']:
        url = f'https://www.instagram.com/{prefix}/{code}/'
        req = urllib.request.Request(url, headers={
            'User-Agent': 'facebookexternalhit/1.1 (+http://www.facebook.com/externalhit_uatext.php)'
        })
        try:
            with urllib.request.urlopen(req, timeout=10) as res:
                text = res.read().decode('utf-8', errors='ignore')
                og_desc = re.search(r'<meta\s+property="og:description"\s+content="([^"]+)"', text)
                desc_val = html.unescape(og_desc.group(1)) if og_desc else ''
                title = re.search(r'<title>([^<]+)</title>', text)
                title_val = html.unescape(title.group(1)) if title else ''
                print(f"[{code}] ({prefix}) -> Title: {title_val[:60]} | Desc: {desc_val[:80]}")
                break
        except Exception as e:
            print(f"[{code}] ({prefix}) -> Error: {e}")
