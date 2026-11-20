import json

phase_5_items = [
  {
    "index": 626,
    "url": "https://www.instagram.com/p/Db6MnNUMtVj/",
    "creator": "@welkin_ae",
    "summary": "Marty Supreme (Timothée Chalamet) cinema film profile and cinematography breakdown.",
    "proposed_topic": "Cinema & Entertainment",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 627,
    "url": "https://www.instagram.com/p/DeDTAclspxT/",
    "creator": "@lllaurenthompson",
    "summary": "Step-by-step chocolate chip cookie baking tutorial and recipe measurements.",
    "proposed_topic": "Food & Cooking",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 628,
    "url": "https://www.instagram.com/p/DbN_Brdzu_8/",
    "creator": "@webseries.now",
    "summary": "Climax breakdown of Scam 1992: The Harshad Mehta Story web series and character downfall.",
    "proposed_topic": "Cinema & Entertainment",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 629,
    "url": "https://www.instagram.com/p/Dd1kgImKQDa/",
    "creator": "@byfounders_",
    "summary": "Mukesh Ambani on leadership principles, enterprise scale, and long-term vision.",
    "proposed_topic": "Business & Startups",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 630,
    "url": "https://www.instagram.com/p/Dd9GYObMjOI/",
    "creator": "@coders.world",
    "summary": "'LEARN AI FOR FREE' curriculum covering Python, Kaggle, Hugging Face, LangChain, and RAG.",
    "proposed_topic": "Tech & AI",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 631,
    "url": "https://www.instagram.com/p/DdUG5qptDus/",
    "creator": "@1.8.2.3.6.4",
    "summary": "High-tempo Anime edit combining One Piece visual PVs with NBA basketball footage.",
    "proposed_topic": "edits",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 632,
    "url": "https://www.instagram.com/p/DcaI_Z4gBw1/",
    "creator": "@loheths",
    "summary": "'The best time' atmospheric video edit set to Brent Faiyaz soundtrack.",
    "proposed_topic": "edits",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 633,
    "url": "https://www.instagram.com/p/DeDIdzazAEj/",
    "creator": "@pop.culturehub",
    "summary": "Madhur Virli stand-up comedy special clip ('Casual Tea') on modern dating dynamics.",
    "proposed_topic": "Cinema & Entertainment",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 634,
    "url": "https://www.instagram.com/p/DdJDtlYqn-M/",
    "creator": "@jurayev.ios",
    "summary": "Practical car driving and parallel parking geometry tutorial using Flag.ai animations.",
    "proposed_topic": "Automotive & Cars",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 635,
    "url": "https://www.instagram.com/p/DeCaj-Qt368/",
    "creator": "@devaleverywhere",
    "summary": "'Life is beautiful' perspective reflection and tranquil cinematography across Udaipur.",
    "proposed_topic": "Mindset & Productivity",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 636,
    "url": "https://www.instagram.com/p/DdWnJFXjFmM/",
    "creator": "@codewithtoushif",
    "summary": "5 GitHub URL productivity tricks and developer shortcuts for web repositories.",
    "proposed_topic": "Tech & AI",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 637,
    "url": "https://www.instagram.com/p/DeCoRSxqUGW/",
    "creator": "@byfounders_",
    "summary": "Aadit Palicha (Zepto founder) on relentless execution, competitive moats, and startup speed.",
    "proposed_topic": "Business & Startups",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 638,
    "url": "https://www.instagram.com/p/DdaonEBSwH6/",
    "creator": "@v.i.s.h.ai",
    "summary": "'brag' open-source developer AI tool for automated work logs and commit tracking.",
    "proposed_topic": "Tech & AI",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 639,
    "url": "https://www.instagram.com/p/DdjvZ35Bjai/",
    "creator": "@granzz1_",
    "summary": "Batman Arkham Knight gaming mechanics, easter eggs, and cinematic combat sequences.",
    "proposed_topic": "Cinema & Entertainment",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 640,
    "url": "https://www.instagram.com/p/DdjKu5hRE0f/",
    "creator": "@ayyitsharshu",
    "summary": "Cold emailing and direct founder outreach strategy for software engineering internships.",
    "proposed_topic": "Business & Startups",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 641,
    "url": "https://www.instagram.com/p/Dd_PbaazXR5/",
    "creator": "@capbirla",
    "summary": "Dialogue breakdown from Zindagi Na Milegi Dobara on living fully in the present moment.",
    "proposed_topic": "Cinema & Entertainment",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 642,
    "url": "https://www.instagram.com/p/DeBE-F5hpqC/",
    "creator": "@travelcanvasco",
    "summary": "'The goal is to build a life you don't need to escape from' intentional living and mindset essay.",
    "proposed_topic": "Mindset & Productivity",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 643,
    "url": "https://www.instagram.com/p/DeBdW0Kx2yP/",
    "creator": "@riayan_yaps",
    "summary": "Relatable lifestyle humor, observational comedy commentary, and daily conversation clips.",
    "proposed_topic": "Cinema & Entertainment",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 644,
    "url": "https://www.instagram.com/p/Dd_DKfho7Vp/",
    "creator": "@dhruv_wan",
    "summary": "'Test your Business IQ (Levels 1-3)' interactive startup strategy and brand marketing quiz.",
    "proposed_topic": "Business & Startups",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 645,
    "url": "https://www.instagram.com/p/Dd-q5R4ofSJ/",
    "creator": "@berk.devs",
    "summary": "'How I landed a $45/hr Big Tech Software Engineering Internship' preparation timeline and resume guide.",
    "proposed_topic": "Tech & AI",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 646,
    "url": "https://www.instagram.com/p/Dd_7XFVu-Zy/",
    "creator": "@madhavsinhaaa",
    "summary": "Behavioral economics and casino design psychology: why casinos use gaudy carpet patterns.",
    "proposed_topic": "Business & Startups",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 647,
    "url": "https://www.instagram.com/p/DdwTpgmhxgy/",
    "creator": "@indiabusinesscom",
    "summary": "Balaji Wafers retail empire journey, supply chain frugality, and distribution economics.",
    "proposed_topic": "Business & Startups",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 648,
    "url": "https://www.instagram.com/p/Dd9V7zqBalh/",
    "creator": "@dumpedlingss",
    "summary": "Food science breakdown of chewy brown butter chocolate chip cookies and gluten development.",
    "proposed_topic": "Food & Cooking",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 649,
    "url": "https://www.instagram.com/p/Dd8lPLANYzY/",
    "creator": "@cineplus.sns",
    "summary": "George Clooney and Brad Pitt dynamic dialogue sequence from Ocean's Eleven.",
    "proposed_topic": "Cinema & Entertainment",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 650,
    "url": "https://www.instagram.com/p/Da8JgW-x9V6/",
    "creator": "@buildwithsofii",
    "summary": "'How to win a hackathon' without paid tools: open-source stacks, winning pitch formats, and MVP scoping.",
    "proposed_topic": "Hackathon",
    "status": "KEEP",
    "saved_to_ig": True
  }
]

with open('reels_audit_log.jsonl', 'a', encoding='utf-8') as f:
    for item in phase_5_items:
        f.write(json.dumps(item, ensure_ascii=False) + '\n')

with open('reels_audit_log.jsonl', 'r', encoding='utf-8') as f:
    total_lines = len(f.readlines())

print(f'Successfully appended Phase 5 (25 items). Total lines in reels_audit_log.jsonl: {total_lines}')
