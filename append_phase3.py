import json

phase_3_items = [
  {
    "index": 576,
    "url": "https://www.instagram.com/p/DeJeYsTPJmB/",
    "creator": "@yournishaant",
    "summary": "Impact of AI coding on software engineering roles, automated tooling, and technical interview standards.",
    "proposed_topic": "Tech & AI",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 577,
    "url": "https://www.instagram.com/p/DeNlfzyIqxl/",
    "creator": "@otherside_clips",
    "summary": "Abhishek Upmanyu stand-up comedy interview and perspective on modern relationships.",
    "proposed_topic": "Cinema & Entertainment",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 578,
    "url": "https://www.instagram.com/p/Dcbvu1YS4ct/",
    "creator": "@movieache_",
    "summary": "In-depth cinematic breakdown of Batman: Mask of the Phantasm animation and emotional tragedy.",
    "proposed_topic": "Cinema & Entertainment",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 579,
    "url": "https://www.instagram.com/p/Db2-617A5jD/",
    "creator": "@iwa.insta_",
    "summary": "Climax dialogue from Scam 1992: The Harshad Mehta Story on the reality of wealth and ambition.",
    "proposed_topic": "Cinema & Entertainment",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 580,
    "url": "https://www.instagram.com/p/DeOPWaxt9-y/",
    "creator": "@wealth",
    "summary": "'Sometimes, the people who love you most are the ones willing to lose you' relationship and personal growth reflection.",
    "proposed_topic": "Mindset & Productivity",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 581,
    "url": "https://www.instagram.com/p/DeNl-yFxcdo/",
    "creator": "@wealth",
    "summary": "Marianne Williamson / Coach Carter 'Our Deepest Fear' speech on playing small vs. shining fully.",
    "proposed_topic": "Mindset & Productivity",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 582,
    "url": "https://www.instagram.com/p/DeMXDgZJ1aN/",
    "creator": "@thecinetree",
    "summary": "Retrospective film analysis on Spider-Man's character arc and emotional isolation in Brand New Day.",
    "proposed_topic": "Cinema & Entertainment",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 583,
    "url": "https://www.instagram.com/p/DeJK37Xpgxl/",
    "creator": "@foundersindia",
    "summary": "Kapil Sharma's personal journey from losing his father to overcoming adversity and achieving national stardom.",
    "proposed_topic": "Cinema & Entertainment",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 584,
    "url": "https://www.instagram.com/p/DeMRzP2K1Pg/",
    "creator": "@aksscameraroll",
    "summary": "Cultural and lifestyle reflection on quiet personal moments, journaling, and mindful living.",
    "proposed_topic": "Culture & Lifestyle",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 585,
    "url": "https://www.instagram.com/p/Dd28yYuRtPG/",
    "creator": "@sandeshyaar",
    "summary": "Guide to building interactive Roblox games using generative AI code prompts in 60 seconds.",
    "proposed_topic": "Tech & AI",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 586,
    "url": "https://www.instagram.com/p/DduGctgoq69/",
    "creator": "@auradive",
    "summary": "'Summer is over' cinematic visual essay on nostalgia, shifting seasons, and personal growth.",
    "proposed_topic": "Culture & Lifestyle",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 587,
    "url": "https://www.instagram.com/p/DeLIXHLCJ8E/",
    "creator": "@mr.techprince",
    "summary": "Curation of 3 powerful web utilities and hidden software productivity tools you should know about.",
    "proposed_topic": "Tech & AI",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 588,
    "url": "https://www.instagram.com/p/Da3yen1RYBu/",
    "creator": "@therogerdang",
    "summary": "'You can start again, like the sun does every morning' emotional resilience and morning routine mindset.",
    "proposed_topic": "Mindset & Productivity",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 589,
    "url": "https://www.instagram.com/p/DeJy9B_PJdv/",
    "creator": "@novxy.hq",
    "summary": "GrowthSchool founder Vaibhav Sisinty profile on performance marketing, distribution, and edtech scaling.",
    "proposed_topic": "Business & Startups",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 590,
    "url": "https://www.instagram.com/p/DeKmhgjsCWG/",
    "creator": "@wealth",
    "summary": "Japanese philosophical concept of Wabi-sabi (finding beauty in impermanence and imperfection).",
    "proposed_topic": "Mindset & Productivity",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 591,
    "url": "https://www.instagram.com/p/Dd_wxEFRcN6/",
    "creator": "@therogerdang",
    "summary": "'Life gets easier when you stop seeing discipline as punishment and start seeing it as self respect.'",
    "proposed_topic": "Mindset & Productivity",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 592,
    "url": "https://www.instagram.com/p/DeHwMehq0Tz/",
    "creator": "@byfounders_",
    "summary": "Perplexity AI CEO Aravind Srinivas on search engines, AI answer engines, and disruption vs. incumbents.",
    "proposed_topic": "Business & Startups",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 593,
    "url": "https://www.instagram.com/p/DdWYlTwH72C/",
    "creator": "@bitbyybit",
    "summary": "Step-by-step tutorial on building your first autonomous AI agent using Claude and n8n workflow automation.",
    "proposed_topic": "Tech & AI",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 594,
    "url": "https://www.instagram.com/p/DeB_xCxDT_F/",
    "creator": "@fullstackparody",
    "summary": "Directory of 452+ free LLM APIs and open developer endpoints for AI application builders.",
    "proposed_topic": "Tech & AI",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 595,
    "url": "https://www.instagram.com/p/Dc5YDjKI9ta/",
    "creator": "@adrien.ninet",
    "summary": "AI avatar repository and system prompt framework for lifelike video generation.",
    "proposed_topic": "Tech & AI",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 596,
    "url": "https://www.instagram.com/p/DdeCHemDSS9/",
    "creator": "@pirknn",
    "summary": "5 Python software engineering projects that teach more than expensive courses (FastAPI, web scraping, ML pipelines).",
    "proposed_topic": "Tech & AI",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 597,
    "url": "https://www.instagram.com/p/DcySDAsztD3/",
    "creator": "@trakin.ai",
    "summary": "Review of Google's new generative AI graphic design application designed to rival Canva.",
    "proposed_topic": "Tech & AI",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 598,
    "url": "https://www.instagram.com/p/Db-u8x_oynO/",
    "creator": "@design4me__",
    "summary": "Curated showcase of creative frontend developer and designer web portfolios with interactive 3D UI.",
    "proposed_topic": "Tech & AI",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 599,
    "url": "https://www.instagram.com/p/DbnnpsqT_sT/",
    "creator": "@ozacle",
    "summary": "'Best Sundays for Founders in Bangalore' exploring Indiranagar startup community, co-working, and founder network.",
    "proposed_topic": "Business & Startups",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 600,
    "url": "https://www.instagram.com/p/DeHPGb2SQLS/",
    "creator": "@munjal.ai",
    "summary": "Open source GitHub repository aggregating free developer API keys and credits for AI hackathons and projects.",
    "proposed_topic": "Tech & AI",
    "status": "KEEP",
    "saved_to_ig": True
  }
]

with open('reels_audit_log.jsonl', 'a', encoding='utf-8') as f:
    for item in phase_3_items:
        f.write(json.dumps(item, ensure_ascii=False) + '\n')

with open('reels_audit_log.jsonl', 'r', encoding='utf-8') as f:
    total_lines = len(f.readlines())

print(f'Successfully appended Phase 3 (25 items). Total lines in reels_audit_log.jsonl: {total_lines}')
