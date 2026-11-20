import json
import re
import os
import html

# 1. Read files and deduplicate
def load_and_deduplicate():
    audit_json = []
    if os.path.exists('reels_audit_log.json'):
        with open('reels_audit_log.json', 'r', encoding='utf-8') as f:
            audit_json = json.load(f)

    jsonl_items = []
    if os.path.exists('reels_audit_log.jsonl'):
        with open('reels_audit_log.jsonl', 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        jsonl_items.append(json.loads(line))
                    except Exception:
                        pass

    def extract_shortcode(url):
        m = re.search(r'/(?:p|reel)/([A-Za-z0-9_-]+)', url or '')
        return m.group(1) if m else url

    merged = {}
    for item in audit_json + jsonl_items:
        url = item.get('url', '')
        sc = extract_shortcode(url)
        if not sc:
            continue
        if sc not in merged or len(str(item)) > len(str(merged[sc])):
            merged[sc] = item

    return list(merged.values())

def normalize_topic(topic):
    if not topic:
        return 'Other'
    t = topic.strip()
    tl = t.lower()
    if 'car' in tl or 'automotive' in tl or 'vehicle' in tl:
        return 'Cars'
    if 'cinema' in tl or 'movie' in tl or 'entertainment' in tl or 'acting' in tl or 'actor' in tl:
        return 'Cinema & Entertainment'
    if 'video editing' in tl or 'video production' in tl or 'motion design' in tl or 'content creation' in tl:
        return 'Video Editing & Content'
    if 'mindset' in tl or 'productivity' in tl or 'discipline' in tl or 'philosophy' in tl or 'habits' in tl:
        return 'Mindset & Productivity'
    if 'business' in tl or 'startup' in tl or 'finance' in tl or 'invest' in tl or 'marketing' in tl or 'money' in tl or 'sales' in tl:
        return 'Business & Startups'
    if 'fitness' in tl or 'health' in tl or 'workout' in tl or 'gym' in tl or 'diet' in tl or 'nutrition' in tl:
        return 'Fitness & Health'
    if 'travel' in tl or 'places' in tl or 'nature' in tl or 'city' in tl or 'explore' in tl or 'vacation' in tl:
        return 'Travel & Places'
    if 'food' in tl or 'cooking' in tl or 'recipe' in tl or 'baking' in tl or 'culinary' in tl:
        return 'Food & Cooking'
    if 'culture' in tl or 'lifestyle' in tl or 'fashion' in tl or 'style' in tl or 'art' in tl:
        return 'Culture & Lifestyle'
    if 'tech' in tl or re.search(r'\bai\b', tl) or 'coding' in tl or 'software' in tl or 'hardware' in tl or 'prompt' in tl:
        return 'Tech & AI'
    return t

items = load_and_deduplicate()

# Count topic frequencies for KEEP items
topic_counts = {}
for item in items:
    cat = (item.get('status') or item.get('category') or '').upper()
    if cat == 'KEEP':
        raw_topic = item.get('target_folder') or item.get('proposed_topic', '')
        if raw_topic != '__USELESS__' and raw_topic != 'Other':
            norm = normalize_topic(raw_topic)
            topic_counts[norm] = topic_counts.get(norm, 0) + 1

# Established folders: >= 2 reels
established_folders = {top for top, cnt in topic_counts.items() if cnt >= 2}

# Structure organization plan
plan = {
    'folders': {},
    'Other': [],
    'Useless': []
}

for top in sorted(established_folders):
    plan['folders'][top] = []

# Preserve existing ig_synced state if available
existing_synced = set()
if os.path.exists('organization_plan.json'):
    try:
        with open('organization_plan.json', 'r', encoding='utf-8') as f:
            old_plan = json.load(f)
            # check folders
            for f_name, f_items in old_plan.get('folders', {}).items():
                for it in f_items:
                    if it.get('ig_synced') or it.get('completed'):
                        existing_synced.add(it.get('shortcode'))
    except Exception:
        pass

for item in items:
    cat = (item.get('status') or item.get('category') or '').upper()
    url = item.get('url', '')
    m = re.search(r'/(?:p|reel)/([A-Za-z0-9_-]+)', url)
    sc = m.group(1) if m else url
    creator = item.get('creator_handle') or item.get('creator') or 'unknown'
    summary = item.get('summary') or item.get('one_line_summary') or ''
    reason = item.get('useless_reason') or item.get('reason') or ''
    
    synced = sc in existing_synced or item.get('organized', False)

    record = {
        'shortcode': sc,
        'url': url,
        'creator': creator,
        'summary': summary,
        'ig_synced': synced
    }

    if cat == 'USELESS' or item.get('target_folder') == '__USELESS__':
        record['reason'] = reason
        record['ig_synced'] = True # Already unsaved
        plan['Useless'].append(record)
    elif cat == 'KEEP':
        raw_topic = item.get('target_folder') or item.get('proposed_topic', '')
        norm = normalize_topic(raw_topic)
        if norm in established_folders:
            plan['folders'][norm].append(record)
        else:
            plan['Other'].append(record)
    else: # MISC, NEEDS_REVIEW, etc.
        plan['Other'].append(record)

# Save organization_plan.json
with open('organization_plan.json', 'w', encoding='utf-8') as f:
    json.dump(plan, f, indent=2, ensure_ascii=False)

# Build Dark Mode HTML Dashboard
folder_summaries = []
for f_name, f_items in sorted(plan['folders'].items(), key=lambda x: len(x[1]), reverse=True):
    folder_summaries.append((f_name, len(f_items), f_items))
folder_summaries.append(('Other', len(plan['Other']), plan['Other']))
folder_summaries.append(('Useless', len(plan['Useless']), plan['Useless']))

all_cards_json = []
for f_name, count, f_items in folder_summaries:
    for item in f_items:
        all_cards_json.append({
            'category': f_name,
            'creator': item['creator'],
            'summary': item['summary'],
            'url': item['url'],
            'shortcode': item['shortcode'],
            'reason': item.get('reason', '')
        })

html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Instagram Saved Reels Organizer</title>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
  :root {{
    --bg-primary: #0d1117;
    --bg-secondary: #161b22;
    --bg-card: #21262d;
    --border: #30363d;
    --accent: #58a6ff;
    --accent-hover: #1f6feb;
    --accent-gradient: linear-gradient(135deg, #e1306c, #fd1d1d, #f56040);
    --text-primary: #f0f6fc;
    --text-secondary: #8b949e;
    --text-muted: #6e7681;
    --badge-bg: #30363d;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    background: var(--bg-primary);
    color: var(--text-primary);
    min-height: 100vh;
    padding: 24px;
  }}
  .container {{ max-width: 1400px; margin: 0 auto; }}
  header {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 16px;
    padding-bottom: 24px;
    border-bottom: 1px solid var(--border);
    margin-bottom: 24px;
  }}
  .header-left h1 {{
    font-size: 26px;
    font-weight: 700;
    display: flex;
    align-items: center;
    gap: 12px;
  }}
  .ig-gradient-text {{
    background: var(--accent-gradient);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
  }}
  .header-left p {{ color: var(--text-secondary); font-size: 14px; margin-top: 4px; }}
  .search-box {{
    position: relative;
    width: 320px;
  }}
  .search-box input {{
    width: 100%;
    padding: 10px 16px 10px 38px;
    background: var(--bg-secondary);
    border: 1px solid var(--border);
    border-radius: 8px;
    color: var(--text-primary);
    font-size: 14px;
    outline: none;
    transition: border-color 0.2s;
  }}
  .search-box input:focus {{ border-color: var(--accent); }}
  .search-box svg {{
    position: absolute;
    left: 12px;
    top: 50%;
    transform: translateY(-50%);
    color: var(--text-muted);
  }}
  .tabs-container {{
    display: flex;
    gap: 8px;
    overflow-x: auto;
    padding-bottom: 12px;
    margin-bottom: 24px;
    scrollbar-width: thin;
  }}
  .tab-btn {{
    background: var(--bg-secondary);
    border: 1px solid var(--border);
    color: var(--text-secondary);
    padding: 8px 14px;
    border-radius: 20px;
    font-size: 13px;
    font-weight: 500;
    cursor: pointer;
    display: flex;
    align-items: center;
    gap: 8px;
    white-space: nowrap;
    transition: all 0.2s;
  }}
  .tab-btn:hover {{
    background: var(--bg-card);
    color: var(--text-primary);
  }}
  .tab-btn.active {{
    background: var(--accent);
    color: #fff;
    border-color: var(--accent);
  }}
  .tab-btn .badge {{
    background: rgba(255, 255, 255, 0.15);
    padding: 2px 7px;
    border-radius: 12px;
    font-size: 11px;
    font-weight: 600;
  }}
  .tab-btn.active .badge {{
    background: rgba(255, 255, 255, 0.3);
  }}
  .stats-bar {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 16px;
    font-size: 14px;
    color: var(--text-secondary);
  }}
  .grid {{
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
    gap: 16px;
  }}
  .card {{
    background: var(--bg-secondary);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 16px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    transition: transform 0.15s, border-color 0.15s;
  }}
  .card:hover {{
    transform: translateY(-2px);
    border-color: var(--accent);
  }}
  .card-top {{
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    margin-bottom: 12px;
  }}
  .creator-tag {{
    font-weight: 600;
    font-size: 14px;
    color: var(--accent);
    display: flex;
    align-items: center;
    gap: 6px;
  }}
  .category-pill {{
    font-size: 11px;
    font-weight: 600;
    background: var(--badge-bg);
    color: var(--text-secondary);
    padding: 3px 8px;
    border-radius: 6px;
  }}
  .summary {{
    font-size: 13.5px;
    line-height: 1.5;
    color: var(--text-primary);
    margin-bottom: 16px;
    flex-grow: 1;
  }}
  .card-bottom {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding-top: 12px;
    border-top: 1px solid var(--border);
  }}
  .shortcode-tag {{
    font-size: 12px;
    color: var(--text-muted);
    font-family: monospace;
  }}
  .open-btn {{
    background: var(--bg-card);
    color: var(--text-primary);
    text-decoration: none;
    font-size: 12.5px;
    font-weight: 600;
    padding: 6px 14px;
    border-radius: 6px;
    border: 1px solid var(--border);
    display: inline-flex;
    align-items: center;
    gap: 6px;
    transition: all 0.2s;
  }}
  .open-btn:hover {{
    background: var(--accent);
    color: #fff;
    border-color: var(--accent);
  }}
</style>
</head>
<body>
<div class="container">
  <header>
    <div class="header-left">
      <h1><span class="ig-gradient-text">Instagram</span> Saved Reels Organizer</h1>
      <p>525 Saved Reels audited, deduplicated, and categorized into topic collections</p>
    </div>
    <div class="search-box">
      <svg width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><circle cx="11" cy="11" r="8"></circle><line x1="21" y1="21" x2="16.65" y2="16.65"></line></svg>
      <input type="text" id="searchInput" placeholder="Search creator, topic, or keyword...">
    </div>
  </header>

  <div class="tabs-container" id="tabsContainer">
    <button class="tab-btn active" data-category="ALL">All <span class="badge" id="allBadge">{len(all_cards_json)}</span></button>
  </div>

  <div class="stats-bar">
    <span id="showingText">Showing {len(all_cards_json)} Reels</span>
  </div>

  <div class="grid" id="reelsGrid"></div>
</div>

<script>
  const reelsData = {json.dumps(all_cards_json, ensure_ascii=False)};
  let currentCategory = 'ALL';
  let searchQuery = '';

  const categories = [
    {json.dumps([{'name': name, 'count': count} for name, count, _ in folder_summaries], ensure_ascii=False)}
  ][0];

  const tabsContainer = document.getElementById('tabsContainer');
  categories.forEach(cat => {{
    const btn = document.createElement('button');
    btn.className = 'tab-btn';
    btn.dataset.category = cat.name;
    btn.innerHTML = `${{cat.name}} <span class="badge">${{cat.count}}</span>`;
    btn.onclick = () => {{
      document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      currentCategory = cat.name;
      render();
    }};
    tabsContainer.appendChild(btn);
  }});

  document.querySelector('.tab-btn[data-category="ALL"]').onclick = function() {{
    document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
    this.classList.add('active');
    currentCategory = 'ALL';
    render();
  }};

  const searchInput = document.getElementById('searchInput');
  searchInput.oninput = (e) => {{
    searchQuery = e.target.value.toLowerCase().trim();
    render();
  }};

  function render() {{
    const grid = document.getElementById('reelsGrid');
    const filtered = reelsData.filter(item => {{
      const matchCat = currentCategory === 'ALL' || item.category === currentCategory;
      const matchSearch = !searchQuery || 
        item.creator.toLowerCase().includes(searchQuery) ||
        item.summary.toLowerCase().includes(searchQuery) ||
        item.category.toLowerCase().includes(searchQuery);
      return matchCat && matchSearch;
    }});

    document.getElementById('showingText').textContent = `Showing ${{filtered.length}} Reels${{currentCategory !== 'ALL' ? ' in ' + currentCategory : ''}}`;

    grid.innerHTML = filtered.map(item => `
      <div class="card">
        <div class="card-top">
          <span class="creator-tag">@${{item.creator}}</span>
          <span class="category-pill">${{item.category}}</span>
        </div>
        <div class="summary">${{item.summary || (item.reason ? 'Reason: ' + item.reason : 'Saved video')}}</div>
        <div class="card-bottom">
          <span class="shortcode-tag">${{item.shortcode}}</span>
          <a class="open-btn" href="${{item.url}}" target="_blank">
            Open Reel
            <svg width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path d="M18 13v6a2 2 0 01-2 2H5a2 2 0 01-2-2V8a2 2 0 012-2h6M15 3h6v6M10 14L21 3"/></svg>
          </a>
        </div>
      </div>
    `).join('');
  }}

  render();
</script>
</body>
</html>
"""

with open('organized_reels.html', 'w', encoding='utf-8') as f:
    f.write(html_content)

print('=== STEP 1 SUMMARY TABLE ===')
total_filed = 0
for f_name, count, _ in folder_summaries:
    print(f'| {f_name:24} | {count:3} Reels |')
    if f_name not in ['Other', 'Useless']:
        total_filed += count

other_len = len(plan['Other'])
useless_len = len(plan['Useless'])
total_all = len(all_cards_json)
abs_path = os.path.abspath('organized_reels.html')

print(f'\nTotal in Named Folders: {total_filed}')
print(f'Total in Other: {other_len}')
print(f'Total in Useless: {useless_len}')
print(f'Total Grand Sum: {total_all}')
print(f'\nDashboard generated at: {abs_path}')
