import json
import os
import re
import argparse
from collections import defaultdict

ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"

def extract_shortcode(url: str) -> str:
    if not url:
        return ""
    match = re.search(r"instagram\.com/(?:reel|reels|p|tv)/([A-Za-z0-9_-]+)", url)
    return match.group(1) if match else ""

def shortcode_to_media_id(shortcode: str) -> str:
    media_id = 0
    for char in shortcode:
        if char not in ALPHABET:
            return ""
        media_id = media_id * 64 + ALPHABET.index(char)
    return str(media_id)

VALID_TOPICS = [
    "Tech & AI",
    "Mindset & Productivity",
    "Business & Startups",
    "Finance & Investing",
    "Design & UI",
    "Career & Jobs",
    "History & Science",
    "Gaming",
    "Anime & Manga",
    "Music & Audio",
    "Cinema & Entertainment",
    "Books & Writing",
    "Photography",
    "Fitness & Health",
    "Food & Cooking",
    "Travel & Places",
    "Sports",
    "Psychology & Relationships",
    "Culture & Lifestyle",
    "Art & Creativity",
    "Cars",
    "Hackathon",
    "edits"
]

def normalize_topic(topic: str) -> str:
    if not topic:
        return "Other"
    t = topic.strip()
    
    # Direct match against supported specific categories
    for vt in VALID_TOPICS:
        if t.lower() == vt.lower():
            return vt

    lower = t.lower()
    if any(k in lower for k in ["tech", "ai", "coding", "software", "developer", "python", "frontend", "api", "vibe"]):
        return "Tech & AI"
    if any(k in lower for k in ["hackathon"]):
        return "Hackathon"
    if any(k in lower for k in ["edit", "clipping", "cinematograph", "visual", "transition", "sound-synced"]):
        return "edits"
    if any(k in lower for k in ["car", "automotive", "supercar", "ferrari", "porsche"]):
        return "Cars"
    if any(k in lower for k in ["finance", "invest", "stock", "crypto", "bitcoin", "mutual fund", "trading", "wealth"]):
        return "Finance & Investing"
    if any(k in lower for k in ["ui", "ux", "figma", "graphic design", "web design", "design system"]):
        return "Design & UI"
    if any(k in lower for k in ["interview", "resume", "job", "internship", "hiring", "salary", "career"]):
        return "Career & Jobs"
    if any(k in lower for k in ["science", "physics", "space", "quantum", "history", "ancient", "civilization"]):
        return "History & Science"
    if any(k in lower for k in ["gaming", "playstation", "xbox", "gta", "minecraft", "streamer"]):
        return "Gaming"
    if any(k in lower for k in ["anime", "manga", "naruto", "jujutsu", "demon slayer", "bleach", "otaku"]):
        return "Anime & Manga"
    if any(k in lower for k in ["music", "song", "vocals", "guitar", "piano", "beats", "producer", "soundtrack"]):
        return "Music & Audio"
    if any(k in lower for k in ["cinema", "movie", "film", "comedy", "stand-up", "standup", "humor", "meme", "podcast"]):
        return "Cinema & Entertainment"
    if any(k in lower for k in ["book", "reading", "author", "novel", "literature", "poetry"]):
        return "Books & Writing"
    if any(k in lower for k in ["photo", "photography", "camera", "lens", "lightroom", "portrait"]):
        return "Photography"
    if any(k in lower for k in ["fitness", "gym", "workout", "bodybuild", "health", "nutrition"]):
        return "Fitness & Health"
    if any(k in lower for k in ["food", "cook", "recipe", "culinary", "chocolate", "dining", "chef", "kitchen"]):
        return "Food & Cooking"
    if any(k in lower for k in ["travel", "place", "city", "cities", "destination", "explore", "tour", "beach"]):
        return "Travel & Places"
    if any(k in lower for k in ["cricket", "football", "soccer", "nba", "basketball", "sports", "athlete"]):
        return "Sports"
    if any(k in lower for k in ["psychology", "relationship", "dating", "love", "trauma", "therapy"]):
        return "Psychology & Relationships"
    if any(k in lower for k in ["business", "startup", "founder", "entrepreneur", "b2b", "saas", "sales", "marketing"]):
        return "Business & Startups"
    if any(k in lower for k in ["mindset", "productiv", "motivat", "stoic", "discipline", "self-improvement", "habit", "growth"]):
        return "Mindset & Productivity"
    if any(k in lower for k in ["culture", "lifestyle", "aesthetic", "fashion", "ootd", "architecture"]):
        return "Culture & Lifestyle"
    if any(k in lower for k in ["art", "artist", "drawing", "painting", "illustration"]):
        return "Art & Creativity"

    return t if t else "Other"

def load_records(min_index=0):
    records_by_url = {}
    for filename in ["reels_audit_log.json", "reels_audit_log.jsonl"]:
        if not os.path.exists(filename):
            continue
        with open(filename, "r", encoding="utf-8") as f:
            content = f.read().strip()
            if not content:
                continue
            if filename.endswith(".json") and min_index == 0:
                try:
                    data = json.loads(content)
                    if isinstance(data, list):
                        for item in data:
                            idx = item.get("index", 0)
                            if idx >= min_index and isinstance(item, dict) and item.get("url"):
                                records_by_url[item["url"].split("?")[0].rstrip("/") + "/"] = item
                except json.JSONDecodeError:
                    pass
            else:
                for line in content.splitlines():
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        item = json.loads(line)
                        idx = item.get("index", 0)
                        if idx >= min_index and isinstance(item, dict) and item.get("url"):
                            records_by_url[item["url"].split("?")[0].rstrip("/") + "/"] = item
                    except json.JSONDecodeError:
                        continue
    return list(records_by_url.values())

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--min-index", type=int, default=0, help="Filter to only entries with index >= min_index")
    args = parser.parse_args()

    records = load_records(min_index=args.min_index)
    print(f"Loaded {len(records)} audited Reels (min_index={args.min_index}).")

    raw_clusters = defaultdict(list)
    useless_items = []
    misc_items = []

    for rec in records:
        url = rec.get("url", "")
        shortcode = extract_shortcode(url)
        media_id = shortcode_to_media_id(shortcode)
        if not media_id:
            continue
        rec["shortcode"] = shortcode
        rec["media_id"] = media_id

        status = str(rec.get("status", "KEEP")).upper()
        if status == "USELESS":
            useless_items.append(rec)
        elif status == "KEEP":
            clean_topic = normalize_topic(rec.get("proposed_topic", "Other"))
            if clean_topic == "Other":
                misc_items.append(rec)
            else:
                raw_clusters[clean_topic].append(rec)
        elif status == "NEEDS_REVIEW":
            guess = normalize_topic(rec.get("best_guess_topic", "Other"))
            if guess != "Other":
                raw_clusters[guess].append(rec)
            else:
                misc_items.append(rec)
        else:
            misc_items.append(rec)

    final_folders = {}
    for topic, items in raw_clusters.items():
        if len(items) >= 2 or args.min_index > 0:
            final_folders[topic] = items
        else:
            misc_items.extend(items)

    if misc_items:
        final_folders["Other"] = misc_items

    sync_payload = {
        "folders": {
            folder: [item["media_id"] for item in items]
            for folder, items in sorted(final_folders.items(), key=lambda x: -len(x[1]))
        },
        "unsave_media_ids": [item["media_id"] for item in useless_items],
    }

    with open("batch_sync_payload.json", "w", encoding="utf-8") as f:
        json.dump(sync_payload, f, indent=2)

    print("\n=== BATCH SYNC PAYLOAD GENERATED ===")
    print(f"Total Folders: {len(sync_payload['folders'])}")
    total_reels = sum(len(ids) for ids in sync_payload["folders"].values())
    print(f"Total Reels Assigned to Folders: {total_reels}")
    print(f"Total Useless Reels to Unsave: {len(sync_payload['unsave_media_ids'])}")
    for f_name, ids in sync_payload["folders"].items():
        print(f"  • {f_name:28}: {len(ids)} Reels")

if __name__ == "__main__":
    main()
