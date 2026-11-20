import json
import os
import re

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

def main():
    if not os.path.exists("reels_audit_log.jsonl"):
        print("reels_audit_log.jsonl not found.")
        return

    to_enrich = []
    with open("reels_audit_log.jsonl", "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
                idx = rec.get("index", 0)
                topic = rec.get("proposed_topic", "")
                summary = rec.get("summary", "")

                if idx >= 674 and (topic == "Other" or "Saved post harvested" in summary):
                    url = rec.get("url", "")
                    sc = extract_shortcode(url)
                    mid = shortcode_to_media_id(sc)
                    if sc and mid:
                        to_enrich.append({
                            "index": idx,
                            "url": url,
                            "shortcode": sc,
                            "media_id": mid
                        })
            except Exception:
                pass

    with open("to_enrich.json", "w", encoding="utf-8") as f:
        json.dump(to_enrich, f, indent=2)

    print(f"Extracted {len(to_enrich)} Reels to to_enrich.json (indices 674+).")

if __name__ == "__main__":
    main()
