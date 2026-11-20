import json

with open('reels_enriched_metadata.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

other_items = [x for x in data if x.get('proposed_topic') == 'Other' and x.get('creator') != '@unknown']
print(f"Other items with real creator/caption: {len(other_items)}")
for item in other_items[:20]:
    c = item.get('creator')
    s = item.get('summary', '').replace('\n', ' ')
    print(f"[{c}] {s[:110]}")
