import urllib.request, re, html, time

urls = [
    'https://www.instagram.com/p/Dc2xgyBOjgO/',
    'https://www.instagram.com/p/Dd34jqosyx_/',
    'https://www.instagram.com/p/DdtWma0uQ6q/',
    'https://www.instagram.com/p/DdwUon7sUlt/',
    'https://www.instagram.com/p/De_9XCHixR2/'
]

for url in urls:
    t0 = time.time()
    req = urllib.request.Request(url, headers={
        'User-Agent': 'facebookexternalhit/1.1 (+http://www.facebook.com/externalhit_uatext.php)'
    })
    try:
        with urllib.request.urlopen(req, timeout=5) as res:
            html_text = res.read().decode('utf-8', errors='ignore')
            title_m = re.search(r'<title>(.*?)</title>', html_text)
            desc_m = re.search(r'<meta property="og:description" content="(.*?)"', html_text)
            title = html.unescape(title_m.group(1)) if title_m else 'None'
            desc = html.unescape(desc_m.group(1)) if desc_m else 'None'
            print(f'{url} ({time.time()-t0:.2f}s) -> Title: {title[:50]} | Desc: {desc[:60]}', flush=True)
    except Exception as e:
        print(f'{url} ({time.time()-t0:.2f}s) -> Error: {e}', flush=True)
