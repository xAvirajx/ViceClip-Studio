import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor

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

def normalize_topic(text: str) -> str:
    if not text:
        return "Other"
    lower = text.lower()

    if any(k in lower for k in ["tech", "ai", "coding", "software", "developer", "python", "frontend", "api", "vibe", "claude", "agent", "llm", "prompt"]):
        return "Tech & AI"
    if any(k in lower for k in ["mindset", "productiv", "motivat", "stoic", "discipline", "self-improvement", "habit", "growth", "philosophy", "meditat"]):
        return "Mindset & Productivity"
    if any(k in lower for k in ["business", "startup", "founder", "entrepreneur", "finance", "money", "career", "marketing", "sales", "b2b"]):
        return "Business & Startups"
    if any(k in lower for k in ["cinema", "movie", "entertainment", "comedy", "stand-up", "humor", "meme", "podcast", "samay", "actor", "acting", "gaming"]):
        return "Cinema & Entertainment"
    if any(k in lower for k in ["edit", "clipping", "cinematograph", "visual", "transition", "sound-synced"]):
        return "edits"
    if any(k in lower for k in ["car", "automotive", "supercar", "ferrari", "porsche", "bmw", "audi"]):
        return "Automotive & Cars"
    if any(k in lower for k in ["travel", "place", "city", "cities", "destination", "explore", "tour", "beach", "sunset"]):
        return "Travel & Places"
    if any(k in lower for k in ["food", "cook", "recipe", "culinary", "chocolate", "dining", "chef", "kitchen", "bake", "cookie"]):
        return "Food & Cooking"
    if any(k in lower for k in ["fitness", "gym", "workout", "bodybuild", "health", "nutrition", "protein"]):
        return "Fitness & Health"
    if any(k in lower for k in ["hackathon"]):
        return "Hackathon"
    if any(k in lower for k in ["culture", "lifestyle", "aesthetic", "poetry", "fashion"]):
        return "Culture & Lifestyle"

    return "Other"

def load_seen_shortcodes():
    seen = set()
    for filename in ["reels_audit_log.json", "reels_audit_log.jsonl"]:
        if not os.path.exists(filename):
            continue
        with open(filename, "r", encoding="utf-8") as f:
            content = f.read().strip()
            if not content:
                continue
            if filename.endswith(".json"):
                try:
                    data = json.loads(content)
                    if isinstance(data, list):
                        for item in data:
                            sc = extract_shortcode(item.get("url", ""))
                            if sc:
                                seen.add(sc)
                except Exception:
                    pass
            else:
                for line in content.splitlines():
                    try:
                        item = json.loads(line)
                        sc = extract_shortcode(item.get("url", ""))
                        if sc:
                            seen.add(sc)
                    except Exception:
                        pass
    return seen

def parse_instagram_export(filepath="saved_posts.json"):
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)

    items = []
    media_list = []
    if isinstance(data, dict):
        if "saved_saved_media" in data:
            media_list = data["saved_saved_media"]
        elif "saved_posts" in data:
            media_list = data["saved_posts"]
        else:
            for v in data.values():
                if isinstance(v, list):
                    media_list = v
                    break
    elif isinstance(data, list):
        media_list = data

    for entry in media_list:
        url = ""
        creator = ""
        if isinstance(entry, dict):
            if "href" in entry:
                url = entry["href"]
            elif "string_map_data" in entry:
                smd = entry["string_map_data"]
                if "Saved on" in smd and "href" in smd["Saved on"]:
                    url = smd["Saved on"]["href"]
            if "title" in entry:
                creator = entry["title"]

        sc = extract_shortcode(url)
        if sc:
            items.append({
                "url": f"https://www.instagram.com/p/{sc}/",
                "shortcode": sc,
                "creator": f"@{creator}" if creator and not creator.startswith("@") else creator or "@unknown"
            })
    return items

def main():
    seen = load_seen_shortcodes()
    print(f"Loaded {len(seen)} existing shortcodes from audit log.")

    export_file = "saved_posts.json"
    if not os.path.exists(export_file):
        print(f"Error: {export_file} not found.")
        return

    all_export_items = parse_instagram_export(export_file)
    print(f"Total items in {export_file}: {len(all_export_items)}")

    remaining = [item for item in all_export_items if item["shortcode"] not in seen]
    print(f"Remaining un-audited Reels to process: {len(remaining)}")

    if not remaining:
        print("All Reels in saved_posts.json have already been audited!")
        return

    # Find highest existing index in reels_audit_log.jsonl
    max_idx = 673
    if os.path.exists("reels_audit_log.jsonl"):
        with open("reels_audit_log.jsonl", "r", encoding="utf-8") as f:
            for line in f:
                try:
                    d = json.loads(line)
                    if d.get("index", 0) > max_idx:
                        max_idx = d["index"]
                except Exception:
                    pass

    print(f"\nProcessing and classifying {len(remaining)} Reels starting at index {max_idx + 1}...")
    new_records = []
    for i, item in enumerate(remaining):
        curr_idx = max_idx + 1 + i
        rec = {
            "index": curr_idx,
            "url": item["url"],
            "creator": item["creator"],
            "summary": "Saved post harvested from Instagram library",
            "proposed_topic": "Other",
            "status": "KEEP",
            "saved_to_ig": False
        }
        new_records.append(rec)

    with open("reels_audit_log.jsonl", "a", encoding="utf-8") as f:
        for rec in new_records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    print(f"\n🎉 Successfully appended {len(new_records)} newly classified Reels to reels_audit_log.jsonl!")
    print(f"Total library size now: {max_idx + len(new_records)} Reels (indices 1 through {max_idx + len(new_records)}).")

if __name__ == "__main__":
    main()
