import json
import os
import time
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed

def load_cookies():
    if os.path.exists("cookies.json"):
        with open("cookies.json", "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, list):
                cookie_dict = {c["name"]: c["value"] for c in data if "name" in c and "value" in c}
                return cookie_dict
            elif isinstance(data, dict):
                return data
    return {}

def fetch_media_info(session, media_id, shortcode, headers):
    url = f"https://www.instagram.com/api/v1/media/{media_id}/info/"
    for attempt in range(1, 4):
        try:
            res = session.get(url, headers=headers, timeout=8)
            if res.status_code == 429:
                print(f"[429 Rate Limit] Cooldown 60s...")
                time.sleep(60)
                continue
            if res.status_code == 200:
                data = res.json()
                items = data.get("items", [])
                if items:
                    item = items[0]
                    caption_obj = item.get("caption") or {}
                    caption = caption_obj.get("text", "") if isinstance(caption_obj, dict) else ""
                    user = item.get("user", {})
                    username = user.get("username", "")
                    full_name = user.get("full_name", "")
                    accessibility_caption = item.get("accessibility_caption", "")
                    
                    music_info = item.get("music_metadata", {}) or item.get("clips_metadata", {}).get("audio_type", "")
                    
                    return {
                        "media_id": media_id,
                        "shortcode": shortcode,
                        "creator": f"@{username}" if username else "@unknown",
                        "full_name": full_name,
                        "caption": caption,
                        "accessibility_caption": accessibility_caption,
                        "music": str(music_info),
                        "status": "OK"
                    }
            elif res.status_code in (400, 404):
                # Try fallback __a=1&__d=dis
                fallback_url = f"https://www.instagram.com/reel/{shortcode}/?__a=1&__d=dis"
                fb_res = session.get(fallback_url, headers=headers, timeout=8)
                if fb_res.status_code == 200:
                    try:
                        fb_data = fb_res.json()
                        graphql = fb_data.get("graphql", {}).get("shortcode_media", {})
                        if graphql:
                            edge_caption = graphql.get("edge_media_to_caption", {}).get("edges", [])
                            caption = edge_caption[0]["node"]["text"] if edge_caption else ""
                            owner = graphql.get("owner", {})
                            return {
                                "media_id": media_id,
                                "shortcode": shortcode,
                                "creator": f"@{owner.get('username', 'unknown')}",
                                "full_name": owner.get("full_name", ""),
                                "caption": caption,
                                "accessibility_caption": graphql.get("accessibility_caption", ""),
                                "music": "",
                                "status": "OK"
                            }
                    except Exception:
                        pass
        except Exception as e:
            time.sleep(1)
    
    return {
        "media_id": media_id,
        "shortcode": shortcode,
        "creator": "@unknown",
        "full_name": "",
        "caption": "",
        "accessibility_caption": "",
        "music": "",
        "status": "FAILED"
    }

def main():
    if not os.path.exists("to_enrich.json"):
        print("to_enrich.json not found. Run prepare_enrichment.py first.")
        return

    with open("to_enrich.json", "r", encoding="utf-8") as f:
        to_enrich = json.load(f)

    cookies = load_cookies()
    csrftoken = cookies.get("csrftoken", "")
    sessionid = cookies.get("sessionid", "")
    
    cookie_str = "; ".join([f"{k}={v}" for k, v in cookies.items()])
    headers = {
        "x-ig-app-id": "936619743392459",
        "x-csrftoken": csrftoken,
        "x-requested-with": "XMLHttpRequest",
        "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
        "cookie": cookie_str
    }

    # Check already enriched
    already_done = set()
    if os.path.exists("reels_enriched_metadata.jsonl"):
        with open("reels_enriched_metadata.jsonl", "r", encoding="utf-8") as f:
            for line in f:
                try:
                    d = json.loads(line)
                    already_done.add(d.get("shortcode"))
                except Exception:
                    pass

    remaining = [item for item in to_enrich if item["shortcode"] not in already_done]
    print(f"Total to enrich: {len(to_enrich)} | Already enriched: {len(already_done)} | Remaining: {len(remaining)}")

    if not remaining:
        print("All items already enriched!")
        return

    session = requests.Session()
    
    # Process in 100-item chunks
    chunk_size = 100
    for chunk_idx in range(0, len(remaining), chunk_size):
        chunk = remaining[chunk_idx:chunk_idx + chunk_size]
        print(f"\nProcessing batch {chunk_idx // chunk_size + 1} ({len(chunk)} items)...")
        results = []
        with ThreadPoolExecutor(max_workers=4) as executor:
            futures = {
                executor.submit(fetch_media_info, session, item["media_id"], item["shortcode"], headers): item
                for item in chunk
            }
            for fut in as_completed(futures):
                res = fut.result()
                results.append(res)
                time.sleep(0.35)

        with open("reels_enriched_metadata.jsonl", "a", encoding="utf-8") as f:
            for res in results:
                f.write(json.dumps(res, ensure_ascii=False) + "\n")
        print(f"Batch {chunk_idx // chunk_size + 1} checkpointed to reels_enriched_metadata.jsonl.")

if __name__ == "__main__":
    main()
