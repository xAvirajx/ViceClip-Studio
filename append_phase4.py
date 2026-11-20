import json

phase_4_items = [
  {
    "index": 601,
    "url": "https://www.instagram.com/p/Dcp3cRAtTby/",
    "creator": "@suryanshhchourasia",
    "summary": "Claude Code website styling and vibe-coding premium design guide.",
    "proposed_topic": "Tech & AI",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 602,
    "url": "https://www.instagram.com/p/DdsrRJpywBe/",
    "creator": "@by.flowww",
    "summary": "Web development resources, frontend UI libraries, and design assets pack.",
    "proposed_topic": "Tech & AI",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 603,
    "url": "https://www.instagram.com/p/DeHdKKATAWC/",
    "creator": "@natashabuilds",
    "summary": "Manus AI website building agent demo: generating a full interactive website from a single prompt and photo.",
    "proposed_topic": "Tech & AI",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 604,
    "url": "https://www.instagram.com/p/DY6bxoWOO5y/",
    "creator": "@ankitgupta.ai",
    "summary": "3D interactive AI website builder and spatial UI web design workflow.",
    "proposed_topic": "Tech & AI",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 605,
    "url": "https://www.instagram.com/p/DeFN43-hyPF/",
    "creator": "@sjbuildsss",
    "summary": "'How to win a hackathon' top 5 developer tools and rapid prototyping tech stack.",
    "proposed_topic": "Tech & AI",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 606,
    "url": "https://www.instagram.com/p/DcOz8jzNJ8j/",
    "creator": "@techwithsophia",
    "summary": "'Good, Better, Best' AI website builders and productivity software comparison.",
    "proposed_topic": "Tech & AI",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 607,
    "url": "https://www.instagram.com/p/DeHW2I9KZ01/",
    "creator": "@mixitupwithmendi",
    "summary": "'Do these 3 and never be hungover again' mixology science, hydration, and drinks preparation.",
    "proposed_topic": "Food & Cooking",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 608,
    "url": "https://www.instagram.com/p/Ddtv8-4jDCu/",
    "creator": "@volkan.js",
    "summary": "5 coding projects you can build this weekend to stand out in technical hiring and developer portfolios.",
    "proposed_topic": "Tech & AI",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 609,
    "url": "https://www.instagram.com/p/DeFBIlOIZMj/",
    "creator": "@auradive",
    "summary": "'I'm going all in' cinematic visual storytelling and personal reflection in Toronto.",
    "proposed_topic": "Culture & Lifestyle",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 610,
    "url": "https://www.instagram.com/p/DeB-oxvkgr9/",
    "creator": "@suprava.ss",
    "summary": "B2B cold email marketing masterclass, lead generation, and client acquisition funnel.",
    "proposed_topic": "Business & Startups",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 611,
    "url": "https://www.instagram.com/p/DbCXqZ4Cgz3/",
    "creator": "@softwarewithnick",
    "summary": "apivault.dev directory offering free developer API access across categories.",
    "proposed_topic": "Tech & AI",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 612,
    "url": "https://www.instagram.com/p/DblDTzKCNT1/",
    "creator": "@two.broke.chefs",
    "summary": "Gourmet Brown Butter Hot Chocolate step-by-step culinary recipe.",
    "proposed_topic": "Food & Cooking",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 613,
    "url": "https://www.instagram.com/p/Dc8i7OoopNz/",
    "creator": "@sandeshyaar",
    "summary": "Vibe coding in 60 seconds using modern AI developer assistants and code generators.",
    "proposed_topic": "Tech & AI",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 614,
    "url": "https://www.instagram.com/p/DbLQuWyFXaS/",
    "creator": "@testkitchen",
    "summary": "America's Test Kitchen cookie baking science, butter emulsification, and culinary technique.",
    "proposed_topic": "Food & Cooking",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 615,
    "url": "https://www.instagram.com/p/DdZJcDzzcCb/",
    "creator": "@businessunflitered",
    "summary": "Eric Ries (The Lean Startup) entrepreneurship interview on MVP testing and pivot cycles.",
    "proposed_topic": "Business & Startups",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 616,
    "url": "https://www.instagram.com/p/Ddn_ok0v5wJ/",
    "creator": "@theprakharworld",
    "summary": "Ranjit Bajaj on grassroots sports entrepreneurship, athlete talent spotting, and Minerva Academy.",
    "proposed_topic": "Business & Startups",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 617,
    "url": "https://www.instagram.com/p/DeEza1YEwaw/",
    "creator": "@dylp.rompts",
    "summary": "3 years of prompt engineering and vibe coding knowledge compressed into 30 seconds.",
    "proposed_topic": "Tech & AI",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 618,
    "url": "https://www.instagram.com/p/Ddi_YEKjX3n/",
    "creator": "@ytustartuphouse",
    "summary": "Meta AI Builders Student Hackathon application roadmap, track themes, and developer guidance.",
    "proposed_topic": "Hackathon",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 619,
    "url": "https://www.instagram.com/p/DdzP-csuPyD/",
    "creator": "@lisa.hedwig22",
    "summary": "Brand PR pitching blueprints, cold outreach email templates, and collaboration strategies.",
    "proposed_topic": "Business & Startups",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 620,
    "url": "https://www.instagram.com/p/Dc6reOSIRj8/",
    "creator": "@the.christina.edit",
    "summary": "Aesthetic twilight dusk over New York City skyline cinematography and urban lifestyle mood.",
    "proposed_topic": "Culture & Lifestyle",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 621,
    "url": "https://www.instagram.com/p/DeB6Y11MSfX/",
    "creator": "@enigma_vssut",
    "summary": "Directory of upcoming college and developer hackathons with registration deadlines and prizes.",
    "proposed_topic": "Hackathon",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 622,
    "url": "https://www.instagram.com/p/Dca6Juep_t5/",
    "creator": "@ai.byprince",
    "summary": "Generative AI tools and software utilities for automated video editing and visual creators.",
    "proposed_topic": "Tech & AI",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 623,
    "url": "https://www.instagram.com/p/Dd34ebMklbi/",
    "creator": "@kritikasscorner",
    "summary": "3-month comprehensive software engineering placement roadmap, DSA study plan, and interview prep.",
    "proposed_topic": "Tech & AI",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 624,
    "url": "https://www.instagram.com/p/Dc4KoC5T_cr/",
    "creator": "@heyitssrakshit",
    "summary": "Paid open-source developer fellowships and GSoC alternatives offering $7,000 builder stipends.",
    "proposed_topic": "Tech & AI",
    "status": "KEEP",
    "saved_to_ig": True
  },
  {
    "index": 625,
    "url": "https://www.instagram.com/p/DdwiZxIzETT/",
    "creator": "@itniiii_khushi",
    "summary": "Google Cloud AI Builder Cup 2026 hackathon participation experience, cloud tools, and project demo.",
    "proposed_topic": "Hackathon",
    "status": "KEEP",
    "saved_to_ig": True
  }
]

with open('reels_audit_log.jsonl', 'a', encoding='utf-8') as f:
    for item in phase_4_items:
        f.write(json.dumps(item, ensure_ascii=False) + '\n')

with open('reels_audit_log.jsonl', 'r', encoding='utf-8') as f:
    total_lines = len(f.readlines())

print(f'Successfully appended Phase 4 (25 items). Total lines in reels_audit_log.jsonl: {total_lines}')
