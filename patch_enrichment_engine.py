import json
import os

with open("to_enrich.json", "r", encoding="utf-8") as f:
    to_enrich = json.load(f)

js_template = r"""/**
 * INSTAGRAM METADATA ENRICHMENT & AUTO-CLASSIFICATION ENGINE (v2.0)
 * -----------------------------------------------------------------
 * Autonomously fetches real captions, authors, and visual tags for 2,750 Reels,
 * classifies them into 20+ thematic categories (<10% Other), and prepares
 * the batch sync payload for Instagram collections.
 */

(async () => {
  const ITEMS = __ITEMS__;
  console.log(`%c🚀 LOADED ${ITEMS.length} REELS TO ENRICH & CLASSIFY`, "color: #38bdf8; font-size: 15px; font-weight: bold;");

  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  function classifyContent(text, creator) {
    const lower = (text + " " + (creator || "")).toLowerCase();

    // 1. Tech & AI
    if (lower.match(/\b(ai|llm|claude|chatgpt|gpt|gpt-4|cursor|copilot|coding|code|developer|software|python|javascript|typescript|react|nextjs|github|prompt engineering|machine learning|deep learning|neural|frontend|backend|fullstack|api|database|sql|devops|linux|docker|kubernetes|vibe coding)\b/)) return "Tech & AI";

    // 2. Hackathon
    if (lower.match(/\b(hackathon|hackathons|buildathon|devpost|hackclub)\b/)) return "Hackathon";

    // 3. edits & Video Creation
    if (lower.match(/\b(edit|edits|clipping|transition|after effects|premiere pro|davinci resolve|capcut|motion graphics|keyframe|color grading|vfx|sfx|b-roll|sound design|video editing|video editor|remotion)\b/)) return "edits";

    // 4. Cars & Automotive
    if (lower.match(/\b(car|cars|automotive|supercar|hypercar|ferrari|porsche|bmw|mercedes|amg|lamborghini|audi|mclaren|exhaust|v8|v10|v12|turbo|horsepower|drift|racing|f1|formula 1|motorcycle|ducati|superbike)\b/)) return "Cars";

    // 5. Mindset & Productivity
    if (lower.match(/\b(mindset|productivity|habit|habits|discipline|stoic|stoicism|meditation|focus|motivation|motivational|routine|self improvement|mental health|dopamine|procrastination|deep work|growth mindset|journaling|mindfulness|wisdom)\b/)) return "Mindset & Productivity";

    // 6. Business & Startups
    if (lower.match(/\b(startup|startups|founder|founders|entrepreneur|entrepreneurship|b2b|saas|revenue|scale|venture capital|vc|pitch|sales|cold email|marketing|growth hacking|acquisition|monetization|creator economy|business model|ecommerce|dropshipping)\b/)) return "Business & Startups";

    // 7. Finance & Investing
    if (lower.match(/\b(finance|investing|investor|stock|stocks|stock market|crypto|bitcoin|ethereum|mutual fund|index fund|trading|wealth|net worth|portfolio|real estate|dividend|compound interest|financial freedom|fire movement|personal finance|budgeting)\b/)) return "Finance & Investing";

    // 8. Design & UI
    if (lower.match(/\b(ui|ux|ui\/ux|figma|web design|typography|graphic design|landing page|frontend design|palette|color palette|css animation|user experience|interface design|design system|wireframe|prototype|logo design|branding)\b/)) return "Design & UI";

    // 9. Career & Jobs
    if (lower.match(/\b(interview|interviews|resume|resumes|job|jobs|internship|internships|hiring|placement|placements|salary|salaries|career|careers|hr|linkedin|cover letter|negotiation|faang|swe|tech lead)\b/)) return "Career & Jobs";

    // 10. History & Science
    if (lower.match(/\b(science|physics|chemistry|biology|astronomy|astrophysics|space|cosmos|quantum|history|historical|ancient|civilization|evolution|archaeology|universe|galaxy|black hole|nasa|isro|genetics|dna|philosophy)\b/)) return "History & Science";

    // 11. Gaming
    if (lower.match(/\b(gaming|gamer|gameplay|playstation|ps5|xbox|nintendo|switch|fortnite|gta|gta 6|minecraft|valorant|csgo|esports|streamer|twitch|steam|rpg|unreal engine|unity|speedrun)\b/)) return "Gaming";

    // 12. Anime & Manga
    if (lower.match(/\b(anime|manga|otaku|naruto|one piece|jujutsu kaisen|jjk|demon slayer|kimetsu|bleach|attack on titan|aot|dragon ball|dbz|death note|solo leveling|crunchyroll|cosplay|weeb)\b/)) return "Anime & Manga";

    // 13. Music & Audio
    if (lower.match(/\b(music|song|songs|track|tracks|album|singer|vocals|guitar|piano|drums|beat|beats|beatmaker|producer|spotify|fl studio|ableton|lyrics|playlist|hip hop|rap|rock|classical|soundtrack|melody)\b/)) return "Music & Audio";

    // 14. Cinema & Entertainment
    if (lower.match(/\b(movie|movies|cinema|film|films|actor|actress|hollywood|bollywood|netflix|director|cinematography|trailer|comedy|stand-up|standup|comedian|meme|memes|funny|roast|podcast|samay)\b/)) return "Cinema & Entertainment";

    // 15. Books & Writing
    if (lower.match(/\b(book|books|reading|bookstagram|author|authors|novel|novels|literature|writer|writers|writing|poetry|poem|poems|book review|fiction|nonfiction|library)\b/)) return "Books & Writing";

    // 16. Photography
    if (lower.match(/\b(photography|photographer|photo|photos|camera|lens|lenses|sony alpha|canon|nikon|fujifilm|iso|shutter speed|aperture|portrait|landscape photo|lightroom|photoshop|cinematic shot|golden hour)\b/)) return "Photography";

    // 17. Fitness & Health
    if (lower.match(/\b(fitness|gym|workout|bodybuilding|muscle|muscles|protein|calisthenics|physique|exercise|crossfit|running|marathon|nutrition|diet|weight loss|hypertrophy|push pull legs|abs)\b/)) return "Fitness & Health";

    // 18. Food & Cooking
    if (lower.match(/\b(recipe|recipes|cooking|cook|food|culinary|chef|baking|bake|chocolate|cake|kitchen|delicious|meal|dinner|breakfast|lunch|street food|cuisine|dessert)\b/)) return "Food & Cooking";

    // 19. Travel & Places
    if (lower.match(/\b(travel|traveling|traveler|explore|destination|destinations|city|hotel|hotels|resort|mountains|mountain|hiking|beach|beaches|vacation|flight|wanderlust|backpacking|nature|nature lovers)\b/)) return "Travel & Places";

    // 20. Sports
    if (lower.match(/\b(cricket|football|soccer|premier league|champions league|nba|basketball|tennis|badminton|olympics|athlete|athletes|messi|ronaldo|virat kohli|rohit sharma|sports)\b/)) return "Sports";

    // 21. Psychology & Relationships
    if (lower.match(/\b(psychology|relationship|relationships|dating|love|attachment style|trauma|therapy|therapist|couples|emotional intelligence|narcissist|boundaries|communication|friendship|empathy)\b/)) return "Psychology & Relationships";

    // 22. Culture & Lifestyle
    if (lower.match(/\b(culture|lifestyle|aesthetic|fashion|outfit|style|clothing|streetwear|ootd|architecture|home decor|interior design|minimalism|vibe|vibes)\b/)) return "Culture & Lifestyle";

    // 23. Art & Creativity
    if (lower.match(/\b(art|artist|drawing|sketch|painting|illustration|calligraphy|digital art|pottery|craft|sculpture|creative)\b/)) return "Art & Creativity";

    return "Other";
  }

  window.__ENRICHED_RESULTS__ = [];
  const categorized = {};
  const topicCounts = {};

  const concurrency = 4;
  let itemIndex = 0;
  let completed = 0;
  let isRateLimited = false;

  async function fetchWorker(workerId) {
    while (itemIndex < ITEMS.length) {
      if (isRateLimited) {
        await sleep(5000);
        continue;
      }

      const idx = itemIndex++;
      const item = ITEMS[idx];
      const mediaId = item.media_id;
      const shortcode = item.shortcode;
      const itemUrl = item.url || `https://www.instagram.com/p/${shortcode}/`;

      let enriched = null;

      // ATTEMPT 1: Same-origin /api/v1/media/{mediaId}/info/
      for (let attempt = 1; attempt <= 2; attempt++) {
        try {
          const res = await fetch(`/api/v1/media/${mediaId}/info/`, {
            headers: {
              'x-ig-app-id': '936619743392459',
              'x-requested-with': 'XMLHttpRequest'
            },
            credentials: 'include'
          });

          if (res.status === 429) {
            console.warn(`%c⚠️ Worker ${workerId} received 429 Rate Limit. Pausing all workers for 60s...`, "color: #f97316; font-weight: bold;");
            isRateLimited = true;
            await sleep(60000);
            isRateLimited = false;
            continue;
          }

          if (res.ok) {
            const data = await res.json();
            const media = data.items && data.items[0];
            if (media) {
              const caption = (media.caption && media.caption.text) || "";
              const username = (media.user && media.user.username) ? `@${media.user.username}` : "";
              const alt = media.accessibility_caption || "";
              const combinedText = `${caption} ${alt}`;
              const topic = classifyContent(combinedText, username);

              enriched = {
                index: item.index,
                media_id: mediaId,
                shortcode: shortcode,
                url: itemUrl,
                creator: username || "@unknown",
                caption: caption.slice(0, 300),
                topic: topic,
                status: "KEEP"
              };
              break;
            }
          }
        } catch (e) {
          await sleep(500 * attempt);
        }
      }

      // ATTEMPT 2: HTML Fallback via fetch(itemUrl)
      if (!enriched) {
        try {
          const htmlRes = await fetch(itemUrl, { credentials: 'include' });
          if (htmlRes.status === 404) {
            enriched = {
              index: item.index,
              media_id: mediaId,
              shortcode: shortcode,
              url: itemUrl,
              creator: "@unknown",
              caption: "Post not found (404)",
              topic: "USELESS",
              status: "DELETED",
              useless_reason: "Post deleted or URL 404"
            };
          } else if (htmlRes.ok) {
            const htmlText = await htmlRes.text();
            if (htmlText.includes("Sorry, this page isn't available") || htmlText.includes("Page Not Found")) {
              enriched = {
                index: item.index,
                media_id: mediaId,
                shortcode: shortcode,
                url: itemUrl,
                creator: "@unknown",
                caption: "Page isn't available",
                topic: "USELESS",
                status: "DELETED",
                useless_reason: "Post unavailable / removed"
              };
            } else {
              const ogDescMatch = htmlText.match(/<meta\s+(?:property|name)=["']og:description["']\s+content=["']([^"']+)["']/i);
              const ogTitleMatch = htmlText.match(/<meta\s+(?:property|name)=["']og:title["']\s+content=["']([^"']+)["']/i);
              const descMatch = htmlText.match(/<meta\s+name=["']description["']\s+content=["']([^"']+)["']/i);
              const titleMatch = htmlText.match(/<title>([^<]+)<\/title>/i);

              const rawDesc = (ogDescMatch ? ogDescMatch[1] : "") || (descMatch ? descMatch[1] : "");
              const rawTitle = (ogTitleMatch ? ogTitleMatch[1] : "") || (titleMatch ? titleMatch[1] : "");

              // Decode entities
              const doc = new DOMParser().parseFromString(`${rawDesc} ${rawTitle}`, "text/html");
              const fullText = (doc.body.textContent || "").trim();

              let author = "@unknown";
              const userMatch = rawTitle.match(/@([a-zA-Z0-9._]+)/) || rawTitle.match(/([a-zA-Z0-9._]+)\s+on\s+Instagram/i) || rawDesc.match(/-\s*([a-zA-Z0-9._]+)\s*on/i);
              if (userMatch) {
                author = `@${userMatch[1]}`;
              }

              const topic = classifyContent(fullText, author);
              enriched = {
                index: item.index,
                media_id: mediaId,
                shortcode: shortcode,
                url: itemUrl,
                creator: author,
                caption: fullText.slice(0, 300),
                topic: topic,
                status: "KEEP"
              };
            }
          }
        } catch (err) {
          // Network error on fallback
        }
      }

      // Safe default: KEEP as Other rather than falsely deleting
      if (!enriched) {
        enriched = {
          index: item.index,
          media_id: mediaId,
          shortcode: shortcode,
          url: itemUrl,
          creator: "@unknown",
          caption: "Saved reel",
          topic: "Other",
          status: "KEEP"
        };
      }

      window.__ENRICHED_RESULTS__.push(enriched);
      const cat = enriched.topic;
      categorized[cat] = categorized[cat] || [];
      categorized[cat].push(mediaId);
      topicCounts[cat] = (topicCounts[cat] || 0) + 1;

      completed++;
      if (completed % 100 === 0 || completed === ITEMS.length) {
        const pct = ((completed / ITEMS.length) * 100).toFixed(1);
        const topTopics = Object.entries(topicCounts)
          .sort((a, b) => b[1] - a[1])
          .slice(0, 5)
          .map(([t, c]) => `${t}: ${c}`)
          .join(", ");
        console.log(`%c[Enrichment] ${completed}/${ITEMS.length} processed (${pct}%) | Top: ${topTopics}`, "color: #10b981; font-weight: bold;");
      }

      // Throttle 250ms - 350ms
      await sleep(250 + Math.floor(Math.random() * 100));
    }
  }

  console.log("%c⚡ Starting 4 high-speed parallel workers...", "color: #10b981; font-weight: bold;");
  const startTime = Date.now();
  await Promise.all([fetchWorker(1), fetchWorker(2), fetchWorker(3), fetchWorker(4)]);
  const elapsedSec = ((Date.now() - startTime) / 1000).toFixed(1);

  console.log("%c=======================================================", "color: #38bdf8; font-weight: bold;");
  console.log(`%c🎉 ENRICHMENT COMPLETE IN ${elapsedSec}s!`, "color: #38bdf8; font-size: 16px; font-weight: bold;");
  console.log("%c=======================================================", "color: #38bdf8; font-weight: bold;");
  console.log("%c=== COMPLETE CLASSIFICATION BREAKDOWN ===", "color: #facc15; font-weight: bold;");
  
  const sortedTopics = Object.entries(categorized).sort((a, b) => b[1].length - a[1].length);
  for (const [folder, ids] of sortedTopics) {
    const pct = ((ids.length / completed) * 100).toFixed(1);
    console.log(`  • ${folder.padEnd(28)}: ${ids.length.toString().padStart(5)} Reels (${pct}%)`);
  }

  // Expose JSON export trigger
  window.downloadEnrichedData = function() {
    const blob = new Blob([JSON.stringify(window.__ENRICHED_RESULTS__, null, 2)], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "reels_enriched_metadata.json";
    a.click();
    console.log("%c📥 Downloaded reels_enriched_metadata.json!", "color: #4ade80; font-weight: bold;");
  };

  // Re-map into batch payload format
  window.__BATCH_PAYLOAD_NEW__ = {
    folders: { ...categorized },
    unsave_media_ids: (categorized["USELESS"] || [])
  };
  delete window.__BATCH_PAYLOAD_NEW__.folders["USELESS"];

  console.log("%c👉 To download JSON, run: downloadEnrichedData()", "color: #38bdf8; font-weight: bold;");
  console.log("%c👉 Ready for batch sync replay!", "color: #4ade80; font-weight: bold;");
})();
"""

final_code = js_template.replace("__ITEMS__", json.dumps(to_enrich))

with open("ig_enrich_and_sync.js", "w", encoding="utf-8") as f:
    f.write(final_code)

with open("build_enrich_script.py", "w", encoding="utf-8") as f:
    f.write(f"""import json

with open("to_enrich.json", "r", encoding="utf-8") as f:
    to_enrich = json.load(f)

js_template = r'''{js_template}'''

final_code = js_template.replace("__ITEMS__", json.dumps(to_enrich))

with open("ig_enrich_and_sync.js", "w", encoding="utf-8") as f:
    f.write(final_code)

print(f"ig_enrich_and_sync.js generated successfully! Size: {{len(final_code)}} bytes.")
""")

print(f"Engine patched and ig_enrich_and_sync.js generated! Size: {len(final_code)} bytes.")
