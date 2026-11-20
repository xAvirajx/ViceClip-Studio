import json
import re

# Load both files
with open('reels_audit_log.json', 'r', encoding='utf-8') as f:
    audit_json = json.load(f)

jsonl_items = []
try:
    with open('reels_audit_log.jsonl', 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line:
                jsonl_items.append(json.loads(line))
except Exception as e:
    print('jsonl read error:', e)

print(f'audit_json count: {len(audit_json)}, jsonl count: {len(jsonl_items)}')

# Merge & deduplicate by shortcode
def extract_shortcode(url):
    m = re.search(r'/(?:p|reel)/([A-Za-z0-9_-]+)', url)
    return m.group(1) if m else url

merged = {}
for item in audit_json + jsonl_items:
    url = item.get('url', '')
    sc = extract_shortcode(url)
    if not sc:
        continue
    if sc not in merged:
        merged[sc] = item
    else:
        # keep richer entry
        if len(str(item)) > len(str(merged[sc])):
            merged[sc] = item

print(f'Total deduplicated shortcodes: {len(merged)}')

# Topic cleaning / normalization
def normalize_topic(topic):
    if not topic:
        return 'Other'
    t = topic.strip()
    tl = t.lower()
    if 'car' in tl or 'automotive' in tl or 'vehicle' in tl:
        return 'Automotive & Cars'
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

# Grouping
topic_counts = {}
for sc, item in merged.items():
    cat = (item.get('status') or item.get('category') or '').upper()
    if cat == 'KEEP':
        top = normalize_topic(item.get('target_folder') or item.get('proposed_topic', ''))
        if top != 'Other' and top != '__USELESS__':
            topic_counts[top] = topic_counts.get(top, 0) + 1

# Established folders: topics with >= 2 reels
established_folders = {top for top, cnt in topic_counts.items() if cnt >= 2}

plan = {
    'folders': {},
    'TO_UNSAVE': [],
    'UNFILED_MISC': []
}

for top in sorted(established_folders):
    plan['folders'][top] = []

for sc, item in merged.items():
    cat = (item.get('status') or item.get('category') or '').upper()
    url = item.get('url', f'https://www.instagram.com/p/{sc}/')
    summary = item.get('summary', '') or item.get('one_line_summary', '')
    creator = item.get('creator_handle', '') or item.get('creator', '')
    
    plan_entry = {
        'shortcode': sc,
        'url': url,
        'creator': creator,
        'summary': summary,
        'completed': item.get('organized', False)
    }

    if cat == 'USELESS' or item.get('target_folder') == '__USELESS__':
        plan_entry['reason'] = item.get('useless_reason') or item.get('reason', 'Promotional ad / useless')
        plan['TO_UNSAVE'].append(plan_entry)
    elif cat == 'KEEP':
        top = normalize_topic(item.get('target_folder') or item.get('proposed_topic', ''))
        if top in established_folders:
            plan['folders'][top].append(plan_entry)
        else:
            plan['UNFILED_MISC'].append(plan_entry)
    elif cat == 'NEEDS_REVIEW':
        guess = normalize_topic(item.get('best_guess_topic', ''))
        if guess in established_folders:
            plan['folders'][guess].append(plan_entry)
        else:
            plan['UNFILED_MISC'].append(plan_entry)
    else: # MISC, SKIPPED_ERROR, etc.
        plan['UNFILED_MISC'].append(plan_entry)

with open('organization_plan.json', 'w', encoding='utf-8') as f:
    json.dump(plan, f, indent=2, ensure_ascii=False)

print('=== ORGANIZATION PLAN SUMMARY ===')
total_filed = 0
for folder, items in sorted(plan['folders'].items(), key=lambda x: len(x[1]), reverse=True):
    print(f'| {folder} | {len(items)} Reels |')
    total_filed += len(items)
print(f'Total Filed in Folders: {total_filed} Reels')
print('UNFILED_MISC:', len(plan['UNFILED_MISC']), 'Reels (kept in All Posts)')
print('TO_UNSAVE:', len(plan['TO_UNSAVE']), 'Reels')
