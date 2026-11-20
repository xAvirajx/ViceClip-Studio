import json
import re
from collections import Counter

with open("reels_enriched_metadata.json", "r", encoding="utf-8") as f:
    items = json.load(f)

def classify_content(text, creator):
    lower = (text + " " + (creator or "")).lower()

    # 1. Tech & AI
    if re.search(r'\b(ai|llm|claude|chatgpt|gpt|gpt-4|cursor|copilot|coding|code|developer|software|python|javascript|typescript|react|nextjs|github|prompt engineering|machine learning|deep learning|neural|frontend|backend|fullstack|api|database|sql|devops|linux|docker|kubernetes|vibe coding|anthropic|openai|gemini|automation|n8n|agent|agents|builds|web dev|app dev)\b', lower) or any(k in (creator or "").lower() for k in ["builds", ".ai", "tech", "coder", "dev"]):
        return "Tech & AI"

    # 2. Hackathon
    if re.search(r'\b(hackathon|hackathons|buildathon|devpost|hackclub)\b', lower):
        return "Hackathon"

    # 3. edits & Video Creation
    if re.search(r'\b(edit|edits|clipping|transition|after effects|premiere pro|davinci resolve|capcut|motion graphics|keyframe|color grading|vfx|sfx|b-roll|sound design|video editing|video editor|remotion|typography animation|velocity edit|alight motion|amv)\b', lower):
        return "edits"

    # 4. Cars & Automotive
    if re.search(r'\b(car|cars|automotive|supercar|hypercar|ferrari|porsche|bmw|mercedes|amg|lamborghini|audi|mclaren|exhaust|v8|v10|v12|turbo|horsepower|drift|racing|f1|formula 1|motorcycle|ducati|superbike|gtr|nissan|toyota|supra)\b', lower):
        return "Cars"

    # 5. Career & Jobs
    if re.search(r'\b(interview|interviews|resume|resumes|job|jobs|internship|internships|hiring|placement|placements|salary|salaries|career|careers|hr|linkedin|cover letter|negotiation|faang|swe|tech lead|job offer|jobhunting|jobsearch|resumebuilder)\b', lower):
        return "Career & Jobs"

    # 6. Design & UI
    if re.search(r'\b(ui|ux|ui\/ux|figma|web design|typography|graphic design|landing page|frontend design|palette|color palette|css animation|user experience|interface design|design system|wireframe|prototype|logo design|branding)\b', lower) or "anshmehra" in (creator or "").lower():
        return "Design & UI"

    # 7. Finance & Investing
    if re.search(r'\b(finance|investing|investor|stock|stocks|stock market|crypto|bitcoin|ethereum|mutual fund|index fund|trading|wealth|net worth|portfolio|real estate|dividend|compound interest|financial freedom|fire movement|personal finance|budgeting|solana|altcoin|tax|taxes|crore|lakh|rupees)\b', lower):
        return "Finance & Investing"

    # 8. Business & Startups
    if re.search(r'\b(startup|startups|founder|founders|entrepreneur|entrepreneurship|b2b|saas|revenue|scale|venture capital|vc|pitch|sales|cold email|marketing|growth hacking|acquisition|monetization|creator economy|business model|ecommerce|dropshipping|agency|agency owner|client|clients|agency)\b', lower):
        return "Business & Startups"

    # 9. Food & Cooking
    if re.search(r'\b(recipe|recipes|cooking|cook|food|culinary|chef|baking|bake|chocolate|cake|kitchen|delicious|meal|dinner|breakfast|lunch|street food|cuisine|dessert|snack|restaurant|chicken|garlic|cookie|cookies|coffee|cupcake|ice cream|biryani|paneer|curry|rangoons|parmesan|burger|pizza|pasta|taste|foodie)\b', lower) or any(k in (creator or "").lower() for k in ["food", "bake", "cook", "kitchen", "chef", "cupcake", "delish"]):
        return "Food & Cooking"

    # 10. Fitness & Health
    if re.search(r'\b(fitness|gym|workout|bodybuilding|muscle|muscles|protein|calisthenics|physique|exercise|crossfit|running|marathon|nutrition|diet|weight loss|hypertrophy|push pull legs|abs|creatine|core|strength|biceps|squat|bench|deadlift|health|healthy)\b', lower) or any(k in (creator or "").lower() for k in ["fit", "gym", "workout"]):
        return "Fitness & Health"

    # 11. Travel & Places
    if re.search(r'\b(travel|traveling|traveler|explore|destination|destinations|city|hotel|hotels|resort|mountains|mountain|hiking|beach|beaches|vacation|flight|wanderlust|backpacking|nature|nature lovers|sunset|sunrise|waterfall|lake|scenic|roadtrip|italy|japan|kashmir|bali|switzerland|paris)\b', lower):
        return "Travel & Places"

    # 12. History & Science
    if re.search(r'\b(science|physics|chemistry|biology|astronomy|astrophysics|space|cosmos|quantum|history|historical|ancient|civilization|evolution|archaeology|universe|galaxy|black hole|nasa|isro|genetics|dna|philosophy|historical fact|mythology|stoic|roman|greek|egypt)\b', lower):
        return "History & Science"

    # 13. Gaming
    if re.search(r'\b(gaming|gamer|gameplay|playstation|ps5|xbox|nintendo|switch|fortnite|gta|gta 6|minecraft|valorant|csgo|esports|streamer|twitch|steam|rpg|unreal engine|unity|speedrun|elden ring|roblox)\b', lower):
        return "Gaming"

    # 14. Anime & Manga
    if re.search(r'\b(anime|manga|otaku|naruto|one piece|jujutsu kaisen|jjk|demon slayer|kimetsu|bleach|attack on titan|aot|dragon ball|dbz|death note|solo leveling|crunchyroll|cosplay|weeb|luffy|zoro|gojo)\b', lower):
        return "Anime & Manga"

    # 15. Music & Audio
    if re.search(r'\b(music|song|songs|track|tracks|album|singer|vocals|guitar|piano|drums|beat|beats|beatmaker|producer|spotify|fl studio|ableton|lyrics|playlist|hip hop|rap|rock|classical|soundtrack|melody|band|concert|singing|acoustic)\b', lower):
        return "Music & Audio"

    # 16. Cinema & Entertainment
    if re.search(r'\b(movie|movies|cinema|film|films|actor|actress|hollywood|bollywood|netflix|director|cinematography|trailer|comedy|stand-up|standup|comedian|meme|memes|funny|roast|podcast|samay|scene|dialogue|series|show|episode|binge|funny video|skit)\b', lower):
        return "Cinema & Entertainment"

    # 17. Books & Writing
    if re.search(r'\b(book|books|reading|bookstagram|author|authors|novel|novels|literature|writer|writers|writing|poetry|poem|poems|book review|fiction|nonfiction|library|read|quote of the day|shayari)\b', lower):
        return "Books & Writing"

    # 18. Photography
    if re.search(r'\b(photography|photographer|photo|photos|camera|lens|lenses|sony alpha|canon|nikon|fujifilm|iso|shutter speed|aperture|portrait|landscape photo|lightroom|photoshop|cinematic shot|golden hour|street photo|photoshoot)\b', lower):
        return "Photography"

    # 19. Sports
    if re.search(r'\b(cricket|football|soccer|premier league|champions league|nba|basketball|tennis|badminton|olympics|athlete|athletes|messi|ronaldo|virat kohli|rohit sharma|sports|fifa|mls|baller|match|wicket|goal)\b', lower):
        return "Sports"

    # 20. Art & Creativity
    if re.search(r'\b(art|artist|drawing|sketch|painting|illustration|calligraphy|digital art|pottery|craft|sculpture|creative|watercolor|claymation|stopmotion|animation|handcrafted|diy)\b', lower):
        return "Art & Creativity"

    # 21. Culture & Lifestyle / Fashion
    if re.search(r'\b(culture|lifestyle|aesthetic|fashion|outfit|style|clothing|streetwear|ootd|architecture|home decor|interior design|minimalism|vibe|vibes|vintage|sneakers|nike|jordans|shoes|wardrobe|sale|discount|shopping|decor)\b', lower):
        return "Culture & Lifestyle"

    # 22. Psychology & Relationships
    if re.search(r'\b(psychology|relationship|relationships|dating|love|attachment style|trauma|therapy|therapist|couples|emotional intelligence|narcissist|boundaries|communication|friendship|empathy|breakup|heartbreak|crush|marriage)\b', lower):
        return "Psychology & Relationships"

    # 23. Mindset & Productivity
    if re.search(r'\b(mindset|productivity|habit|habits|discipline|stoic|stoicism|meditation|focus|motivation|motivational|routine|self improvement|mental health|dopamine|procrastination|deep work|growth mindset|journaling|mindfulness|wisdom|reflection|lesson|qoutes|quotes|life|success|inspire|inspiration|win|winning|god|amen|faith|peace|zen|monk|mind|positive)\b', lower):
        return "Mindset & Productivity"

    return "Other"

for item in items:
    if item.get("status") == "KEEP":
        text = f"{item.get('summary', '')} {item.get('caption', '')}"
        creator = item.get("creator", "")
        new_topic = classify_content(text, creator)
        item["proposed_topic"] = new_topic

with open("reels_enriched_metadata.json", "w", encoding="utf-8") as f:
    json.dump(items, f, indent=2)

counts = Counter([x.get("proposed_topic") for x in items])
print("=== REFINED ENRICHMENT CLASSIFICATION BREAKDOWN ===")
for top, count in counts.most_common():
    print(f"  • {top:28}: {count:5} ({count/len(items)*100:.1f}%)")
