import json

with open("batch_sync_payload.json", "r", encoding="utf-8") as f:
    payload = json.load(f)

payload_folders = payload.get("folders", {})

# 18 existing collections on Instagram:
ig_collections = [
    "All posts",
    "Audio",
    "Tech & AI",
    "Travel & Places",
    "Cinema & Entertainment",
    "Food & Cooking",
    "Hackathon",
    "Business & Startups",
    "Mindset & Productivity",
    "Automotive & Cars", # corresponds to Cars
    "edits",
    "..",
    "RTO",
    "Other",
    "Video Editing & Content",
    "Culture & Lifestyle",
    "Fitness & Health",
    "Avi na manav"
]

# Map aliases
ig_normalized = {
    c.lower().replace("automotive & cars", "cars"): c for c in ig_collections
}

missing_folders = {}
existing_folders = {}

for folder, ids in payload_folders.items():
    norm = folder.lower()
    if norm in ig_normalized or (norm == "cars" and "automotive & cars".lower() in [c.lower() for c in ig_collections]):
        existing_folders[folder] = len(ids)
    else:
        missing_folders[folder] = len(ids)

print("=== EXACT COMPARISON: PAYLOAD VS INSTAGRAM ===")
print(f"Total Folders in batch_sync_payload.json: {len(payload_folders)}")
print(f"Folders Active on Instagram: {len(existing_folders)}")
print(f"Folders Missing on Instagram: {len(missing_folders)}")

print("\n--- EXISTING FOLDERS (Already present on IG) ---")
for f, count in existing_folders.items():
    print(f"  ✅ {f:28}: {count:4} Reels")

print("\n--- MISSING FOLDERS (Need to be created & synced) ---")
total_missing_reels = sum(missing_folders.values())
for f, count in missing_folders.items():
    print(f"  ❌ {f:28}: {count:4} Reels")
print(f"Total Reels in Missing Folders: {total_missing_reels}")

# Create dedicated payload for missing folders only
missing_payload = {
    "folders": {f: payload_folders[f] for f in missing_folders},
    "unsave_media_ids": payload.get("unsave_media_ids", [])
}

with open("missing_sync_payload.json", "w", encoding="utf-8") as f:
    json.dump(missing_payload, f, indent=2)

print("\nSaved missing_sync_payload.json for targeted sync!")
