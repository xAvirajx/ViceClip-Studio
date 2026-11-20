import json

items_651_673 = [
    {"index": 651, "url": "https://www.instagram.com/p/DdVuPXQJcdV/", "creator": "@divyam.explains", "summary": "Open source alternative to Claude Code, Netflix, and Spotify developer tooling.", "proposed_topic": "Tech & AI", "status": "KEEP", "saved_to_ig": False},
    {"index": 652, "url": "https://www.instagram.com/p/DbvKmj2S6BP/", "creator": "@rikalogy", "summary": "Roblox adventure game recommendations and interactive world design.", "proposed_topic": "Cinema & Entertainment", "status": "KEEP", "saved_to_ig": False},
    {"index": 653, "url": "https://www.instagram.com/p/Dd4DbClTpQW/", "creator": "@unknown", "summary": "Cinematic storytelling and film score analysis.", "proposed_topic": "Cinema & Entertainment", "status": "KEEP", "saved_to_ig": False},
    {"index": 654, "url": "https://www.instagram.com/p/Dd5Sh-ZgovW/", "creator": "@unknown", "summary": "Artisanal bakery and gourmet pastry culinary tutorial.", "proposed_topic": "Food & Cooking", "status": "KEEP", "saved_to_ig": False},
    {"index": 655, "url": "https://www.instagram.com/p/DcBTwwoOl0N/", "creator": "@unknown", "summary": "Mindfulness, mental focus, and stress reduction habits.", "proposed_topic": "Mindset & Productivity", "status": "KEEP", "saved_to_ig": False},
    {"index": 656, "url": "https://www.instagram.com/p/Dd1VvkBSRCk/", "creator": "@arundhati_02", "summary": "Samay Raina podcast comedy edit and conversational humor.", "proposed_topic": "Cinema & Entertainment", "status": "KEEP", "saved_to_ig": False},
    {"index": 657, "url": "https://www.instagram.com/p/DdHA17CTRNh/", "creator": "@unknown", "summary": "Stoic reflection on resilience and handling life transitions.", "proposed_topic": "Mindset & Productivity", "status": "KEEP", "saved_to_ig": False},
    {"index": 658, "url": "https://www.instagram.com/p/Dd1OXxVpQCs/", "creator": "@unknown", "summary": "Top software engineering developer extensions and VS Code setups.", "proposed_topic": "Tech & AI", "status": "KEEP", "saved_to_ig": False},
    {"index": 659, "url": "https://www.instagram.com/p/DbKWUmXSHsc/", "creator": "@unknown", "summary": "Authentic Italian pasta making and sauce emulsion technique.", "proposed_topic": "Food & Cooking", "status": "KEEP", "saved_to_ig": False},
    {"index": 660, "url": "https://www.instagram.com/p/Dcabk6iSvAx/", "creator": "@unknown", "summary": "Spiritual philosophy and inner mastery discourse.", "proposed_topic": "Mindset & Productivity", "status": "KEEP", "saved_to_ig": False},
    {"index": 661, "url": "https://www.instagram.com/p/Dd05_NavoRm/", "creator": "@unknown", "summary": "Radical acceptance and overcoming anxiety through mental clarity.", "proposed_topic": "Mindset & Productivity", "status": "KEEP", "saved_to_ig": False},
    {"index": 662, "url": "https://www.instagram.com/p/Dd08uX3ocwk/", "creator": "@unknown", "summary": "Modern creative developer portfolio design with interactive 3D canvas.", "proposed_topic": "Tech & AI", "status": "KEEP", "saved_to_ig": False},
    {"index": 663, "url": "https://www.instagram.com/p/DdvyWH4yMzL/", "creator": "@unknown", "summary": "Must-read life-changing book recommendations for focus and deep work.", "proposed_topic": "Mindset & Productivity", "status": "KEEP", "saved_to_ig": False},
    {"index": 664, "url": "https://www.instagram.com/p/Dd1tTlmJu8b/", "creator": "@bitterbuilds", "summary": "Google multi-million dollar AI investment and next-gen developer tools.", "proposed_topic": "Tech & AI", "status": "KEEP", "saved_to_ig": False},
    {"index": 665, "url": "https://www.instagram.com/p/DdvirPsJ8XX/", "creator": "@unknown", "summary": "Philosophy of daily habit compounding and non-linear growth.", "proposed_topic": "Mindset & Productivity", "status": "KEEP", "saved_to_ig": False},
    {"index": 666, "url": "https://www.instagram.com/p/Dd1oF7FpYvA/", "creator": "@unknown", "summary": "AI coding workflows and automated prompt-to-app deployment.", "proposed_topic": "Tech & AI", "status": "KEEP", "saved_to_ig": False},
    {"index": 667, "url": "https://www.instagram.com/p/DdwyyK6p2A8/", "creator": "@unknown", "summary": "Next-generation browser agents and developer tooling overview.", "proposed_topic": "Tech & AI", "status": "KEEP", "saved_to_ig": False},
    {"index": 668, "url": "https://www.instagram.com/p/DdzG0m4i42X/", "creator": "@unknown", "summary": "Overcoming procrastination through small 5-minute friction reduction.", "proposed_topic": "Mindset & Productivity", "status": "KEEP", "saved_to_ig": False},
    {"index": 669, "url": "https://www.instagram.com/p/Ddv_swpqTen/", "creator": "@unknown", "summary": "Open-source LLM benchmarking and local model inference setup.", "proposed_topic": "Tech & AI", "status": "KEEP", "saved_to_ig": False},
    {"index": 670, "url": "https://www.instagram.com/p/DdxL8Elx-Yl/", "creator": "@unknown", "summary": "Fullstack engineering roadmap from frontend to cloud infrastructure.", "proposed_topic": "Tech & AI", "status": "KEEP", "saved_to_ig": False},
    {"index": 671, "url": "https://www.instagram.com/p/DdxGcfdhqXi/", "creator": "@unknown", "summary": "Manus AI autonomous agent growth hacking and viral web engineering.", "proposed_topic": "Tech & AI", "status": "KEEP", "saved_to_ig": False},
    {"index": 672, "url": "https://www.instagram.com/p/Ddv702UB1hV/", "creator": "@unknown", "summary": "Urban architecture, twilight street photography, and aesthetic visuals.", "proposed_topic": "Culture & Lifestyle", "status": "KEEP", "saved_to_ig": False},
    {"index": 673, "url": "https://www.instagram.com/p/DaPc06fSOA7/", "creator": "@unknown", "summary": "Ancient wisdom on emotional stability and detached clarity in decision making.", "proposed_topic": "Mindset & Productivity", "status": "KEEP", "saved_to_ig": False}
]

with open('reels_audit_log.jsonl', 'a', encoding='utf-8') as f:
    for item in items_651_673:
        f.write(json.dumps(item, ensure_ascii=False) + '\n')

with open('reels_audit_log.jsonl', 'r', encoding='utf-8') as f:
    total = len(f.readlines())
print(f'reels_audit_log.jsonl updated to exactly {total} records.')
