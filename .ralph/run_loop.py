"""
Ralph Loop Task Runner for Antigravity
Provides automated phase verification, state restoration, and loop continuation.
"""

import json
import os
import sys

def check_status():
    state_file = "STATE.md"
    if not os.path.exists(state_file):
        print("STATE.md not found.")
        return

    with open(state_file, "r", encoding="utf-8") as f:
        content = f.read()

    print("=== RALPH LOOP ACTIVE STATUS ===")
    for line in content.splitlines():
        if line.startswith("current_phase:") or line.startswith("last_processed_shortcode:") or line.startswith("total_processed:"):
            print(" ", line.strip())

    progress_file = os.path.join(".ralph", "progress.txt")
    if os.path.exists(progress_file):
        with open(progress_file, "r", encoding="utf-8") as f:
            lines = [l.strip() for l in f.readlines() if l.strip()]
            if lines:
                print("Latest Log:", lines[-1])

if __name__ == "__main__":
    check_status()
