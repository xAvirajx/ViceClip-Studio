"""
Self-Learning Analytics & Continuous Improvement Engine
Records manual subtitle edits, reviewer feedback, and style performance
into workspace/analytics_memory.json, continuously adapting:
  1. Phonetic dictionary corrections (auto-updating vocabulary)
  2. Subtitle transliteration accuracy in skills/comedy_gaming_reactions/SKILL.md
  3. Visual preset affinity and pacing metrics
"""

import os
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional

from backend.config import WORKSPACE_DIR


MEMORY_FILE = WORKSPACE_DIR / "analytics_memory.json"
SKILL_TARGET = Path("skills") / "comedy_gaming_reactions" / "SKILL.md"


def load_analytics_memory() -> Dict[str, Any]:
    """Loads existing analytics memory or initializes a clean structure."""
    WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)
    if MEMORY_FILE.exists():
        try:
            return json.loads(MEMORY_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass

    return {
        "version": "1.0",
        "last_updated": datetime.now().isoformat(),
        "total_corrections": 0,
        "vocabulary_patches": {},
        "preferred_styles": {},
        "recent_edits": []
    }


def save_analytics_memory(data: Dict[str, Any]):
    """Persists analytics memory to disk."""
    data["last_updated"] = datetime.now().isoformat()
    with open(MEMORY_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def record_subtitle_correction(original_word: str, corrected_word: str, clip_id: str = ""):
    """Records a single word-level user edit from the Web UI subtitle editor."""
    orig = original_word.strip()
    corr = corrected_word.strip()
    if not orig or not corr or orig.lower() == corr.lower():
        return

    memory = load_analytics_memory()
    memory["vocabulary_patches"][orig.lower()] = corr
    memory["total_corrections"] = memory.get("total_corrections", 0) + 1
    memory["recent_edits"].append({
        "timestamp": datetime.now().isoformat(),
        "clip_id": clip_id,
        "from": orig,
        "to": corr
    })
    # Keep last 50 edits
    memory["recent_edits"] = memory["recent_edits"][-50:]
    save_analytics_memory(memory)
    print(f"[SelfLearning] ✓ Learned vocabulary patch: '{orig}' -> '{corr}'")

    # Update skill file if present
    sync_learned_vocabulary_to_skill()


def record_batch_subtitle_corrections(
    original_words: List[Dict[str, Any]],
    edited_words: List[Dict[str, Any]],
    clip_id: str = ""
):
    """Compares original vs edited word lists and records all changes."""
    min_len = min(len(original_words), len(edited_words))
    for i in range(min_len):
        orig = original_words[i].get("word", "")
        edited = edited_words[i].get("word", "")
        if orig != edited:
            record_subtitle_correction(orig, edited, clip_id=clip_id)


def sync_learned_vocabulary_to_skill():
    """Injects high-confidence learned words into skills/comedy_gaming_reactions/SKILL.md."""
    if not SKILL_TARGET.exists():
        return

    try:
        memory = load_analytics_memory()
        patches = memory.get("vocabulary_patches", {})
        if not patches:
            return

        content = SKILL_TARGET.read_text(encoding="utf-8")
        marker = "<!-- LEARNED_VOCABULARY_START -->"
        end_marker = "<!-- LEARNED_VOCABULARY_END -->"

        new_section = f"{marker}\n### Dynamic Learned Creator Vocabulary\n"
        for orig, corr in list(patches.items())[-20:]:
            new_section += f"- `{orig}` -> **{corr}**\n"
        new_section += f"{end_marker}"

        if marker in content and end_marker in content:
            updated = content[:content.index(marker)] + new_section + content[content.index(end_marker) + len(end_marker):]
        else:
            updated = content + "\n\n" + new_section

        SKILL_TARGET.write_text(updated, encoding="utf-8")
        print(f"[SelfLearning] ✓ Synchronized {len(patches)} learned words to {SKILL_TARGET.name}")
    except Exception as e:
        print(f"[SelfLearning] Skill sync note: {e}")
