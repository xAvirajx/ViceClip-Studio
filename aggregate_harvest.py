import json
from pathlib import Path

outputs_dir = Path(r"C:\Users\hp\.gemini\antigravity\brain\82a0dab8-17d4-481d-aa33-fa759020da7f\browser_sandbox\outputs")

ordered_shortcodes = []
seen = set()

# Read all step_*.json files in sorted order
step_files = sorted(outputs_dir.glob("step_*.json"), key=lambda p: int(p.stem.split('_')[1]) if p.stem.split('_')[1].isdigit() else 0)

for fpath in step_files:
    try:
        with open(fpath, "r", encoding="utf-8") as f:
            data = json.load(f)
        val = data.get("value", {})
        codes = []
        if isinstance(val, dict):
            if "shortcodes" in val:
                codes = val["shortcodes"]
            elif "next25Posts" in val:
                codes = val["next25Posts"]
        elif isinstance(val, list):
            for item in val:
                if isinstance(item, dict) and "url" in item:
                    u = item["url"]
                    if "/p/" in u or "/reel/" in u:
                        parts = [p for p in u.split('/') if p]
                        if len(parts) >= 2:
                            codes.append(parts[-1])
        
        for code in codes:
            if isinstance(code, str) and code and code not in seen:
                seen.add(code)
                ordered_shortcodes.append(code)
    except Exception:
        pass

print(f"Total Unique Harvested Shortcodes: {len(ordered_shortcodes)}")

# Format into Instagram's standard export structure
export_structure = {
    "saved_saved_media": [
        {
            "title": "instagram_saved",
            "string_map_data": {
                "Saved on": {
                    "href": f"https://www.instagram.com/reel/{code}/"
                }
            }
        }
        for code in ordered_shortcodes
    ]
}

out_file = Path(r"c:\Users\hp\Desktop\Clipping\saved_posts.json")
with open(out_file, "w", encoding="utf-8") as f:
    json.dump(export_structure, f, indent=2)

print(f"Successfully generated {out_file} ({len(export_structure['saved_saved_media'])} saved posts).")
