import json
import os
import subprocess
from collections import Counter

def main():
    if not os.path.exists("reels_enriched_metadata.json"):
        print("reels_enriched_metadata.json not found!")
        return

    with open("reels_enriched_metadata.json", "r", encoding="utf-8") as f:
        enriched_list = json.load(f)

    enriched_map = {item["index"]: item for item in enriched_list}
    print(f"Loaded {len(enriched_map)} enriched items.")

    if not os.path.exists("reels_audit_log.jsonl"):
        print("reels_audit_log.jsonl not found!")
        return

    updated_records = []
    with open("reels_audit_log.jsonl", "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
                idx = rec.get("index", 0)
                if idx >= 674 and idx in enriched_map:
                    enr = enriched_map[idx]
                    rec["creator"] = enr.get("creator", rec.get("creator", "@unknown"))
                    rec["summary"] = enr.get("summary", rec.get("summary", ""))
                    rec["status"] = enr.get("status", "KEEP")
                    rec["proposed_topic"] = enr.get("proposed_topic", "Other")
                    rec["useless_reason"] = enr.get("useless_reason", None)
                updated_records.append(rec)
            except Exception as e:
                print("Line error:", e)

    print(f"Total updated records: {len(updated_records)}")

    # Write back to reels_audit_log.jsonl
    with open("reels_audit_log.jsonl", "w", encoding="utf-8") as f:
        for rec in updated_records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    # Update reels_audit_log.json as well
    with open("reels_audit_log.json", "w", encoding="utf-8") as f:
        json.dump(updated_records, f, indent=2, ensure_ascii=False)

    print("Updated reels_audit_log.jsonl and reels_audit_log.json successfully!")

    # Calculate Breakdown
    topics = Counter()
    useless_count = 0
    for r in updated_records:
        if r.get("status") == "USELESS":
            useless_count += 1
        else:
            top = r.get("proposed_topic") or "Other"
            topics[top] += 1

    print("\n=======================================================")
    print("🎉 FULL 3,423 REELS AUDIT BREAKDOWN")
    print("=======================================================")
    print(f"Total Library Size: {len(updated_records)} Reels")
    print(f"Total Keep / Fileable: {len(updated_records) - useless_count} Reels")
    print(f"Total Useless / Deleted to Unsave: {useless_count} Reels")
    print("\n=== FOLDER DISTRIBUTION ===")
    for folder, count in topics.most_common():
        pct = (count / len(updated_records)) * 100
        print(f"  • {folder:28}: {count:5} Reels ({pct:.1f}%)")

    # Rebuild batch_sync_payload.json
    print("\n🔄 Rebuilding batch_sync_payload.json...")
    subprocess.run(["python", "prepare_batch_sync.py", "--min-index", "674"], check=True)

    # Rebuild organized_reels.html
    print("\n🔄 Rebuilding organized_reels.html...")
    subprocess.run(["python", "build_dashboard.py"], check=True)
    print("✅ Dashboard organized_reels.html rebuilt successfully!")

if __name__ == "__main__":
    main()
