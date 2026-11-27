#!/usr/bin/env python3
"""
Sync Agent Skills to Workspace, Global Antigravity, and OpenMausBot directories.
Ensures permanent persistence across sessions, restarts, and new projects.
"""

import os
import sys
import shutil
import hashlib
from typing import List, Dict, Any


SKILLS_TO_SYNC = ["gravitas", "collectui-redesign"]

TARGET_DIRECTORIES = [
    r"C:\Users\hp\Desktop\Clipping\.agent\skills",
    r"C:\Users\hp\.gemini\config\skills",
    r"C:\Users\hp\.gemini\skills",
    r"C:\Users\hp\.openmausbot\skills"
]

SOURCE_ROOT = r"C:\Users\hp\Desktop\Clipping\.agents\skills"


def compute_file_sha256(filepath: str) -> str:
    hasher = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()


def sync_skills() -> Dict[str, Any]:
    summary = {
        "ok": True,
        "synced": [],
        "errors": []
    }

    for skill in SKILLS_TO_SYNC:
        source_dir = os.path.join(SOURCE_ROOT, skill)
        if not os.path.exists(source_dir):
            summary["ok"] = False
            summary["errors"].append(f"Source skill does not exist: {source_dir}")
            continue

        skill_md = os.path.join(source_dir, "SKILL.md")
        if not os.path.exists(skill_md):
            summary["ok"] = False
            summary["errors"].append(f"Missing SKILL.md in source: {source_dir}")
            continue

        skill_sha = compute_file_sha256(skill_md)

        for target_base in TARGET_DIRECTORIES:
            if os.path.abspath(target_base) == os.path.abspath(SOURCE_ROOT):
                continue

            os.makedirs(target_base, exist_ok=True)
            target_skill_dir = os.path.join(target_base, skill)

            # Perform recursive directory copy/sync
            try:
                if os.path.exists(target_skill_dir):
                    shutil.rmtree(target_skill_dir)
                shutil.copytree(source_dir, target_skill_dir)

                target_md = os.path.join(target_skill_dir, "SKILL.md")
                target_sha = compute_file_sha256(target_md)
                assert skill_sha == target_sha, f"SHA256 mismatch for {target_md}"

                file_count = sum(len(files) for _, _, files in os.walk(target_skill_dir))

                summary["synced"].append({
                    "skill": skill,
                    "target_path": target_skill_dir,
                    "file_count": file_count,
                    "skill_sha256": target_sha[:16] + "..."
                })
            except Exception as e:
                summary["ok"] = False
                summary["errors"].append(f"Failed copying {skill} to {target_skill_dir}: {str(e)}")

    return summary


def main():
    print("\n=======================================================")
    print(" Agent Skills Permanent Sync & Verification Engine")
    print("=======================================================")

    results = sync_skills()

    for item in results["synced"]:
        print(f"[SYNCED] {item['skill']} -> {item['target_path']} ({item['file_count']} files, SHA: {item['skill_sha256']})")

    if results["errors"]:
        print("\n[ERRORS]:")
        for err in results["errors"]:
            print(f"  [!] {err}")

    print("\n=======================================================")
    if results["ok"]:
        print(" VERDICT: PASS — All skills permanently synchronized across all scopes.")
    else:
        print(" VERDICT: FAIL — Errors detected during synchronization.")
    print("=======================================================\n")

    sys.exit(0 if results["ok"] else 1)


if __name__ == "__main__":
    main()
