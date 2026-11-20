import json

phase_2_items = [
  {
    "index": 551,
    "url": "https://www.instagram.com/p/DdAIpK2AXmQ/",
    "creator": "@sonypicsathome",
    "summary": "Will Smith in The Pursuit of Happyness official movie clip ('Don't ever let somebody tell you you can't do something').",
    "proposed_topic": "Cinema & Entertainment",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 552,
    "url": "https://www.instagram.com/p/DdJNatFDNkg/",
    "creator": "@whoismandachi",
    "summary": "Why Ferrari never had a sale in 78 years: business pricing power, artificial scarcity, and luxury brand equity.",
    "proposed_topic": "Business & Startups",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 553,
    "url": "https://www.instagram.com/p/DeO7jYpScgi/",
    "creator": "@ravisharmaiit",
    "summary": "Biggest learning of my life: career mindset, self-belief, and personal development philosophy.",
    "proposed_topic": "Mindset & Productivity",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 554,
    "url": "https://www.instagram.com/p/DeCcMC9gW-3/",
    "creator": "@sb_dailyinspiration",
    "summary": "Rodrigo sitting down with Prakhar Gupta discussing intellectual curiosity, mental models, and discipline.",
    "proposed_topic": "Mindset & Productivity",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 555,
    "url": "https://www.instagram.com/p/Dd9Q_hHPELu/",
    "creator": "@elevatestoic.co",
    "summary": "Comedian Druski career reflection, relentless persistence, and stoic mindset on handling rejection.",
    "proposed_topic": "Mindset & Productivity",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 556,
    "url": "https://www.instagram.com/p/DeRebPOt0bQ/",
    "creator": "@taetoplays",
    "summary": "Memorable video game dialogue and philosophical quotes (God of War, Red Dead Redemption 2).",
    "proposed_topic": "Cinema & Entertainment",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 557,
    "url": "https://www.instagram.com/p/Dd9hA-MSEIO/",
    "creator": "@perspectivecore",
    "summary": "Brian Tracy speech on daily habits, self-discipline, time management, and goal clarity.",
    "proposed_topic": "Mindset & Productivity",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 558,
    "url": "https://www.instagram.com/p/DeIPY_lhmhd/",
    "creator": "@versionzeromedia",
    "summary": "Business history breakdown of Yahoo rejecting two opportunities to acquire Google and its strategic consequences.",
    "proposed_topic": "Business & Startups",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 559,
    "url": "https://www.instagram.com/p/DeQ5SNWC992/",
    "creator": "@shotsavant",
    "summary": "George Clooney on human empathy, gratitude, and caring about people you don't know.",
    "proposed_topic": "Mindset & Productivity",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 560,
    "url": "https://www.instagram.com/p/DdyX7QqyuNb/",
    "creator": "@tjrmindx",
    "summary": "TJR supercar acquisition conversation, financial discipline, and wealth-building mindset.",
    "proposed_topic": "Mindset & Productivity",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 561,
    "url": "https://www.instagram.com/p/DeRWa3toz1p/",
    "creator": "@prestngonzalez",
    "summary": "Solitary conviction, mental fortitude, and staying dedicated when nobody is watching.",
    "proposed_topic": "Mindset & Productivity",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 562,
    "url": "https://www.instagram.com/p/DeRv9P7Km8i/",
    "creator": "@byfounders_",
    "summary": "Anupam Mittal (Shaadi.com / Shark Tank India) on obsessiveness and what it truly takes to build enduring companies.",
    "proposed_topic": "Business & Startups",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 563,
    "url": "https://www.instagram.com/p/Dd3bnjaoV3A/",
    "creator": "@samstanley__",
    "summary": "Biographical profile of legendary lyricist Javed Akhtar and the evolution of Bollywood cinematic writing.",
    "proposed_topic": "Cinema & Entertainment",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 564,
    "url": "https://www.instagram.com/p/DeHi-7eMIdk/",
    "creator": "@boost.maxx9",
    "summary": "Aadit Palicha on building Zepto, logistics density, and conquering quick-commerce in India.",
    "proposed_topic": "Business & Startups",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 565,
    "url": "https://www.instagram.com/p/DeOc4eelPaY/",
    "creator": "@youtubeindia",
    "summary": "Samay Raina streaming comedy special petition and audience interaction clip.",
    "proposed_topic": "Cinema & Entertainment",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 566,
    "url": "https://www.instagram.com/p/DbC6cIfyUz6/",
    "creator": "@himalayan_gyps.y",
    "summary": "Osho philosophical discourse on inner calm, detachment, and emotional freedom.",
    "proposed_topic": "Mindset & Productivity",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 567,
    "url": "https://www.instagram.com/p/DeSykmdxo0U/",
    "creator": "@wealth",
    "summary": "The value of time: 86,400 seconds granted each day and treating each second as non-refundable capital.",
    "proposed_topic": "Mindset & Productivity",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 568,
    "url": "https://www.instagram.com/p/DbU1oZhIIIv/",
    "creator": "@the.edittsss",
    "summary": "Sushant Singh Rajput Bollywood career retrospective, passion for astrophysics, and tribute edit.",
    "proposed_topic": "Cinema & Entertainment",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 569,
    "url": "https://www.instagram.com/p/DcX1kuIoNju/",
    "creator": "@akriveon",
    "summary": "BTS V (Kim Taehyung) high-fashion appearance at Vogue World Hollywood cinematic edit.",
    "proposed_topic": "edits",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 570,
    "url": "https://www.instagram.com/p/DbDrf4tCmcY/",
    "creator": "@prisonerop.decoded",
    "summary": "Rohan Joshi heartfelt Spoken Fest storytelling on comedy, coping mechanisms, and grief.",
    "proposed_topic": "Cinema & Entertainment",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 571,
    "url": "https://www.instagram.com/p/DeFsjEIIrVF/",
    "creator": "@aashstheticc",
    "summary": "Coastal sunset beach aesthetic cinematography and visual relaxation sequence.",
    "proposed_topic": "Travel & Places",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 572,
    "url": "https://www.instagram.com/p/Db8fLnHIKoM/",
    "creator": "@akriveon",
    "summary": "Anime/aesthetic visual transition edit with atmospheric sound design.",
    "proposed_topic": "edits",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 573,
    "url": "https://www.instagram.com/p/DcIXRhmKmpw/",
    "creator": "@_darshan_films",
    "summary": "Ahmedabad Navratri Garba festival cultural cinematography, traditional attire, and folk energy.",
    "proposed_topic": "Travel & Places",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 574,
    "url": "https://www.instagram.com/p/Db18jkzoNni/",
    "creator": "@wrldjournal",
    "summary": "Los Angeles twilight blue hour, palm tree silhouette cinematography and urban aesthetic.",
    "proposed_topic": "Travel & Places",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 575,
    "url": "https://www.instagram.com/p/Db_Phxnx3oA/",
    "creator": "@akriveon",
    "summary": "Aesthetic cinematic motion graphics and sound-synced video editing showcase.",
    "proposed_topic": "edits",
    "status": "KEEP",
    "saved_to_ig": True
  }
]

with open('reels_audit_log.jsonl', 'a', encoding='utf-8') as f:
    for item in phase_2_items:
        f.write(json.dumps(item, ensure_ascii=False) + '\n')

with open('reels_audit_log.jsonl', 'r', encoding='utf-8') as f:
    total_lines = len(f.readlines())

print(f'Successfully appended 25 items. Total lines in reels_audit_log.jsonl: {total_lines}')
