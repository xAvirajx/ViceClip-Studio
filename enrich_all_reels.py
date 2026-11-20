import json
import re
import html
import time
import os
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

def classify_content(text, creator):
    lower = (text + " " + (creator or "")).lower()

    # 1. Tech & AI
    if re.search(r'\b(ai|llm|claude|chatgpt|gpt|gpt-4|cursor|copilot|coding|code|developer|software|python|javascript|typescript|react|nextjs|github|prompt engineering|machine learning|deep learning|neural|frontend|backend|fullstack|api|database|sql|devops|linux|docker|kubernetes|vibe coding|anthropic|openai)\b', lower):
        return "Tech & AI"

    # 2. Hackathon
    if re.search(r'\b(hackathon|hackathons|buildathon|devpost|hackclub)\b', lower):
        return "Hackathon"

    # 3. edits & Video Creation
    if re.search(r'\b(edit|edits|clipping|transition|after effects|premiere pro|davinci resolve|capcut|motion graphics|keyframe|color grading|vfx|sfx|b-roll|sound design|video editing|video editor|remotion|typography animation|velocity edit)\b', lower):
        return "edits"

    # 4. Cars & Automotive
    if re.search(r'\b(car|cars|automotive|supercar|hypercar|ferrari|porsche|bmw|mercedes|amg|lamborghini|audi|mclaren|exhaust|v8|v10|v12|turbo|horsepower|drift|racing|f1|formula 1|motorcycle|ducati|superbike|gtr|nissan)\b', lower):
        return "Cars"

    # 5. Mindset & Productivity
    if re.search(r'\b(mindset|productivity|habit|habits|discipline|stoic|stoicism|meditation|focus|motivation|motivational|routine|self improvement|mental health|dopamine|procrastination|deep work|growth mindset|journaling|mindfulness|wisdom|reflection|lesson)\b', lower):
        return "Mindset & Productivity"

    # 6. Business & Startups
    if re.search(r'\b(startup|startups|founder|founders|entrepreneur|entrepreneurship|b2b|saas|revenue|scale|venture capital|vc|pitch|sales|cold email|marketing|growth hacking|acquisition|monetization|creator economy|business model|ecommerce|dropshipping|agency|agency owner)\b', lower):
        return "Business & Startups"

    # 7. Finance & Investing
    if re.search(r'\b(finance|investing|investor|stock|stocks|stock market|crypto|bitcoin|ethereum|mutual fund|index fund|trading|wealth|net worth|portfolio|real estate|dividend|compound interest|financial freedom|fire movement|personal finance|budgeting|solana|altcoin)\b', lower):
        return "Finance & Investing"

    # 8. Design & UI
    if re.search(r'\b(ui|ux|ui\/ux|figma|web design|typography|graphic design|landing page|frontend design|palette|color palette|css animation|user experience|interface design|design system|wireframe|prototype|logo design|branding)\b', lower):
        return "Design & UI"

    # 9. Career & Jobs
    if re.search(r'\b(interview|interviews|resume|resumes|job|jobs|internship|internships|hiring|placement|placements|salary|salaries|career|careers|hr|linkedin|cover letter|negotiation|faang|swe|tech lead|job offer)\b', lower):
        return "Career & Jobs"

    # 10. History & Science
    if re.search(r'\b(science|physics|chemistry|biology|astronomy|astrophysics|space|cosmos|quantum|history|historical|ancient|civilization|evolution|archaeology|universe|galaxy|black hole|nasa|isro|genetics|dna|philosophy|historical fact)\b', lower):
        return "History & Science"

    # 11. Gaming
    if re.search(r'\b(gaming|gamer|gameplay|playstation|ps5|xbox|nintendo|switch|fortnite|gta|gta 6|minecraft|valorant|csgo|esports|streamer|twitch|steam|rpg|unreal engine|unity|speedrun|elden ring)\b', lower):
        return "Gaming"

    # 12. Anime & Manga
    if re.search(r'\b(anime|manga|otaku|naruto|one piece|jujutsu kaisen|jjk|demon slayer|kimetsu|bleach|attack on titan|aot|dragon ball|dbz|death note|solo leveling|crunchyroll|cosplay|weeb)\b', lower):
        return "Anime & Manga"

    # 13. Music & Audio
    if re.search(r'\b(music|song|songs|track|tracks|album|singer|vocals|guitar|piano|drums|beat|beats|beatmaker|producer|spotify|fl studio|ableton|lyrics|playlist|hip hop|rap|rock|classical|soundtrack|melody|band)\b', lower):
        return "Music & Audio"

    # 14. Cinema & Entertainment
    if re.search(r'\b(movie|movies|cinema|film|films|actor|actress|hollywood|bollywood|netflix|director|cinematography|trailer|comedy|stand-up|standup|comedian|meme|memes|funny|roast|podcast|samay|scene|dialogue)\b', lower):
        return "Cinema & Entertainment"

    # 15. Books & Writing
    if re.search(r'\b(book|books|reading|bookstagram|author|authors|novel|novels|literature|writer|writers|writing|poetry|poem|poems|book review|fiction|nonfiction|library)\b', lower):
        return "Books & Writing"

    # 16. Photography
    if re.search(r'\b(photography|photographer|photo|photos|camera|lens|lenses|sony alpha|canon|nikon|fujifilm|iso|shutter speed|aperture|portrait|landscape photo|lightroom|photoshop|cinematic shot|golden hour)\b', lower):
        return "Photography"

    # 17. Fitness & Health
    if re.search(r'\b(fitness|gym|workout|bodybuilding|muscle|muscles|protein|calisthenics|physique|exercise|crossfit|running|marathon|nutrition|diet|weight loss|hypertrophy|push pull legs|abs|creatine)\b', lower):
        return "Fitness & Health"

    # 18. Food & Cooking
    if re.search(r'\b(recipe|recipes|cooking|cook|food|culinary|chef|baking|bake|chocolate|cake|kitchen|delicious|meal|dinner|breakfast|lunch|street food|cuisine|dessert|snack|restaurant)\b', lower):
        return "Food & Cooking"

    # 19. Travel & Places
    if re.search(r'\b(travel|traveling|traveler|explore|destination|destinations|city|hotel|hotels|resort|mountains|mountain|hiking|beach|beaches|vacation|flight|wanderlust|backpacking|nature|nature lovers)\b', lower):
        return "Travel & Places"

    # 20. Sports
    if re.search(r'\b(cricket|football|soccer|premier league|champions league|nba|basketball|tennis|badminton|olympics|athlete|athletes|messi|ronaldo|virat kohli|rohit sharma|sports|fifa)\b', lower):
        return "Sports"

    # 21. Psychology & Relationships
    if re.search(r'\b(psychology|relationship|relationships|dating|love|attachment style|trauma|therapy|therapist|couples|emotional intelligence|narcissist|boundaries|communication|friendship|empathy|breakup)\b', lower):
        return "Psychology & Relationships"

    # 22. Culture & Lifestyle
    if re.search(r'\b(culture|lifestyle|aesthetic|fashion|outfit|style|clothing|streetwear|ootd|architecture|home decor|interior design|minimalism|vibe|vibes|vintage)\b', lower):
        return "Culture & Lifestyle"

    # 23. Art & Creativity
    if re.search(r'\b(art|artist|drawing|sketch|painting|illustration|calligraphy|digital art|pottery|craft|sculpture|creative|watercolor)\b', lower):
        return "Art & Creativity"

    return "Other"

def fetch_single_reel(item):
    sc = item["shortcode"]
    url = f"https://www.instagram.com/reel/{sc}/"
    req = urllib.request.Request(url, headers={
        "User-Agent": "facebookexternalhit/1.1 (+http://www.facebook.com/externalhit_uatext.php)",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
    })
    
    for attempt in range(2):
        try:
            with urllib.request.urlopen(req, timeout=7) as res:
                text = res.read().decode("utf-8", errors="ignore")
                
                # Check for genuine deleted / unavailable
                if "Sorry, this page isn't available" in text or "Page Not Found" in text:
                    return {
                        "index": item["index"],
                        "media_id": item["media_id"],
                        "shortcode": sc,
                        "url": item["url"],
                        "creator": "@unknown",
                        "summary": "Post unavailable / deleted on Instagram",
                        "status": "USELESS",
                        "proposed_topic": None,
                        "useless_reason": "Post deleted or URL 404"
                    }
                
                og_desc = re.search(r'<meta\s+property="og:description"\s+content="([^"]+)"', text)
                og_title = re.search(r'<meta\s+property="og:title"\s+content="([^"]+)"', text)
                desc_val = html.unescape(og_desc.group(1)) if og_desc else ""
                title_val = html.unescape(og_title.group(1)) if og_title else ""
                
                author = ""
                u_match = re.search(r'-\s*([a-zA-Z0-9._]+)\s+on\s+', desc_val) or re.search(r'@([a-zA-Z0-9._]+)', title_val) or re.search(r'([a-zA-Z0-9._]+)\s+on\s+Instagram', title_val)
                if u_match:
                    author = "@" + u_match.group(1)
                
                clean_text = f"{title_val} {desc_val}".strip()
                topic = classify_content(clean_text, author)
                
                # Build rich summary
                # Extract caption portion from title if format is 'Author on Instagram: "Caption"'
                caption_part = clean_text
                cap_match = re.search(r'on Instagram:\s*"(.*?)"', title_val, re.DOTALL)
                if cap_match:
                    caption_part = cap_match.group(1).replace('\n', ' ').strip()
                elif desc_val:
                    # e.g. '1,163 likes, 71 comments - author on October 4: "caption"'
                    c2 = re.search(r':\s*"(.*?)"', desc_val, re.DOTALL)
                    if c2:
                        caption_part = c2.group(1).replace('\n', ' ').strip()
                
                summary = caption_part[:250] if caption_part else "Instagram saved reel"
                
                return {
                    "index": item["index"],
                    "media_id": item["media_id"],
                    "shortcode": sc,
                    "url": item["url"],
                    "creator": author or "@unknown",
                    "summary": summary,
                    "status": "KEEP",
                    "proposed_topic": topic,
                    "useless_reason": None
                }
        except urllib.error.HTTPError as he:
            if he.code == 404:
                return {
                    "index": item["index"],
                    "media_id": item["media_id"],
                    "shortcode": sc,
                    "url": item["url"],
                    "creator": "@unknown",
                    "summary": "Post returned HTTP 404 Not Found",
                    "status": "USELESS",
                    "proposed_topic": None,
                    "useless_reason": "HTTP 404"
                }
            time.sleep(1)
        except Exception:
            time.sleep(0.5)

    # Fallback if network timed out twice: KEEP as Other rather than falsely deleting
    return {
        "index": item["index"],
        "media_id": item["media_id"],
        "shortcode": sc,
        "url": item["url"],
        "creator": "@unknown",
        "summary": "Saved post harvested from Instagram library",
        "status": "KEEP",
        "proposed_topic": "Other",
        "useless_reason": None
    }

def main():
    if not os.path.exists("to_enrich.json"):
        print("to_enrich.json not found!")
        return

    with open("to_enrich.json", "r", encoding="utf-8") as f:
        items = json.load(f)

    print(f"🚀 Starting high-speed parallel enrichment of {len(items)} Reels...")
    
    # Check if we already have partial enriched results to resume from
    enriched_by_index = {}
    if os.path.exists("reels_enriched_metadata.json"):
        try:
            with open("reels_enriched_metadata.json", "r", encoding="utf-8") as f:
                prev_data = json.load(f)
                for rec in prev_data:
                    if rec.get("creator") != "@unknown" or rec.get("status") == "USELESS":
                        enriched_by_index[rec["index"]] = rec
            print(f"Loaded {len(enriched_by_index)} already-enriched records from cache.")
        except Exception:
            pass

    to_process = [it for it in items if it["index"] not in enriched_by_index]
    print(f"Reels remaining to fetch: {len(to_process)}")

    completed = len(enriched_by_index)
    total = len(items)
    t0 = time.time()
    
    # 12 concurrent workers
    with ThreadPoolExecutor(max_workers=12) as executor:
        future_map = {executor.submit(fetch_single_reel, item): item for item in to_process}
        
        for future in as_completed(future_map):
            res = future.result()
            enriched_by_index[res["index"]] = res
            completed += 1
            
            if completed % 100 == 0 or completed == total:
                elapsed = time.time() - t0
                rate = completed / max(elapsed, 1)
                pct = (completed / total) * 100
                print(f"[Progress] {completed}/{total} Reels enriched ({pct:.1f}%) | {rate:.1f} items/sec | Elapsed: {elapsed:.0f}s", flush=True)
                
                # Checkpoint save
                with open("reels_enriched_metadata.json", "w", encoding="utf-8") as f:
                    json.dump(list(enriched_by_index.values()), f, indent=2)

    # Final save of reels_enriched_metadata.json
    all_enriched = [enriched_by_index[it["index"]] for it in items if it["index"] in enriched_by_index]
    with open("reels_enriched_metadata.json", "w", encoding="utf-8") as f:
        json.dump(all_enriched, f, indent=2)

    print(f"\n🎉 Finished enriching all {len(all_enriched)} Reels in {time.time()-t0:.1f}s!")

if __name__ == "__main__":
    main()
