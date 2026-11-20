"""
backend/edit_kit_loader.py
Recursive Loader, Unzipper, Asset Indexer & Manifest Generator
for the local Clipping tools/ root directory.

Discovers:
  - SFX audio (.wav, .mp3, .ogg, .aac, .m4a, .flac)
  - Visual Overlays & Videos (.mp4, .mov, .webm, .gif)
  - Creator Photos, Avatars & Graphics (.png, .jpg, .jpeg, .webp, .svg)
  - Fonts (.ttf, .otf, .woff, .woff2)
  - LUT Color Grades (.cube, .3dl)
  - Memory Playbooks & Editing Recipes (.md, .json)

Automatically extracts any .zip files found, links/copies assets into
remotion-studio/public/sfx/ and remotion-studio/public/assets/creators/,
and writes workspace/edit_kit_manifest.json.
"""

import os
import sys
import json
import shutil
import zipfile
from pathlib import Path
from typing import Dict, Any, List, Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CLIPPING_TOOLS_DIR = PROJECT_ROOT / "Clipping tools"
WORKSPACE_DIR = PROJECT_ROOT / "workspace"
MANIFEST_PATH = WORKSPACE_DIR / "edit_kit_manifest.json"
REMOTION_SFX_DIR = PROJECT_ROOT / "remotion-studio" / "public" / "sfx"
REMOTION_CREATORS_DIR = PROJECT_ROOT / "remotion-studio" / "public" / "assets" / "creators"
REMOTION_FONTS_DIR = PROJECT_ROOT / "remotion-studio" / "public" / "fonts"

# Supported file extensions by category
AUDIO_EXTS = {".mp3", ".wav", ".ogg", ".flac", ".aac", ".m4a"}
VIDEO_EXTS = {".mp4", ".mov", ".webm"}
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif"}
FONT_EXTS = {".ttf", ".otf", ".woff", ".woff2"}
LUT_EXTS = {".cube", ".3dl"}
DOC_EXTS = {".md", ".txt"}
DATA_EXTS = {".json"}


def ensure_directories():
    WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)
    REMOTION_SFX_DIR.mkdir(parents=True, exist_ok=True)
    REMOTION_CREATORS_DIR.mkdir(parents=True, exist_ok=True)
    REMOTION_FONTS_DIR.mkdir(parents=True, exist_ok=True)


def extract_zip_archives(tools_dir: Path) -> List[Path]:
    """Recursively unpacks any .zip archives found into workspace/extracted_tools/."""
    extracted_dirs = []
    extract_target = WORKSPACE_DIR / "extracted_tools"
    extract_target.mkdir(parents=True, exist_ok=True)

    for zip_path in tools_dir.rglob("*.zip"):
        stem_dir = extract_target / zip_path.stem
        if not stem_dir.exists():
            print(f"[EditKitLoader] Extracting archive: {zip_path.name} -> {stem_dir.name}...")
            stem_dir.mkdir(parents=True, exist_ok=True)
            try:
                with zipfile.ZipFile(zip_path, 'r') as zf:
                    zf.extractall(stem_dir)
                extracted_dirs.append(stem_dir)
            except Exception as e:
                print(f"[EditKitLoader] Warning extracting {zip_path.name}: {e}")
        else:
            extracted_dirs.append(stem_dir)
    return extracted_dirs


def classify_sfx(name: str) -> str:
    """Classifies sound effect type based on filename keywords."""
    nl = name.lower()
    if any(k in nl for k in ["whoosh", "swoosh", "whip", "swipe", "air"]):
        return "whoosh"
    if any(k in nl for k in ["pop", "bubble", "click", "tap", "snap"]):
        return "pop"
    if any(k in nl for k in ["riser", "build", "tension", "sweep", "reverse"]):
        return "riser"
    if any(k in nl for k in ["hit", "impact", "slam", "boom", "thud", "strike", "punch"]):
        return "hit"
    if any(k in nl for k in ["glitch", "static", "distort", "error"]):
        return "glitch"
    if any(k in nl for k in ["bell", "ding", "chime", "ting"]):
        return "chime"
    if any(k in nl for k in ["cash", "money", "cha-ching", "coin"]):
        return "coin"
    return "general_sfx"


def scan_and_index_edit_kit() -> Dict[str, Any]:
    """
    Recursively scans Clipping tools/ (and extracted tools), indexes all files,
    syncs audio/creator assets into remotion-studio/public/, and exports manifest.
    """
    ensure_directories()

    # Search for Clipping tools root with fallback folder names
    candidate_roots = [
        CLIPPING_TOOLS_DIR,
        PROJECT_ROOT / "Clipping_tools",
        PROJECT_ROOT / "clipping tools",
        PROJECT_ROOT / "Edit-Kit",
    ]
    tools_dir = next((r for r in candidate_roots if r.exists() and r.is_dir()), None)

    if not tools_dir:
        print("[EditKitLoader] Notice: No local 'Clipping tools' directory found in workspace root.")
        return _empty_manifest()

    print(f"[EditKitLoader] Scanning assets in: {tools_dir}...")
    extract_zip_archives(tools_dir)

    manifest: Dict[str, Any] = {
        "source_directory": str(tools_dir),
        "total_assets": 0,
        "counts": {
            "sfx": 0,
            "overlays": 0,
            "creator_graphics": 0,
            "fonts": 0,
            "luts": 0,
            "playbooks": 0,
            "recipes": 0,
        },
        "sfx": [],
        "overlays": [],
        "creator_graphics": [],
        "fonts": [],
        "luts": [],
        "playbooks": [],
        "recipes": [],
        "skills_found": [],
    }

    # Index folders to scan
    scan_paths = [tools_dir]
    extracted_target = WORKSPACE_DIR / "extracted_tools"
    if extracted_target.exists():
        scan_paths.append(extracted_target)

    # Collect and process assets
    for sp in scan_paths:
        for file_path in sp.rglob("*"):
            if not file_path.is_file():
                continue

            # Skip git / system files
            if any(p.startswith(".") for p in file_path.parts):
                if ".claude" not in file_path.parts:
                    continue

            ext = file_path.suffix.lower()
            rel_name = file_path.name

            # 1. Audio SFX
            if ext in AUDIO_EXTS:
                sfx_cat = classify_sfx(rel_name)
                # Copy or link to remotion-studio/public/sfx
                dest_sfx = REMOTION_SFX_DIR / rel_name
                if not dest_sfx.exists():
                    try:
                        shutil.copy2(file_path, dest_sfx)
                    except Exception:
                        pass

                manifest["sfx"].append({
                    "name": rel_name,
                    "stem": file_path.stem,
                    "type": sfx_cat,
                    "size_bytes": file_path.stat().st_size,
                    "path": str(file_path),
                    "public_url": f"/sfx/{rel_name}"
                })
                manifest["counts"]["sfx"] += 1

            # 2. Overlays & Videos
            elif ext in VIDEO_EXTS:
                manifest["overlays"].append({
                    "name": rel_name,
                    "stem": file_path.stem,
                    "ext": ext,
                    "size_bytes": file_path.stat().st_size,
                    "path": str(file_path),
                    "public_url": f"/media/workspace/{file_path.name}"
                })
                manifest["counts"]["overlays"] += 1

            # 3. Creator Images & Stickers
            elif ext in IMAGE_EXTS:
                nl = rel_name.lower()
                is_creator = any(k in nl for k in ["gamerfleet", "techno", "carry", "gareeb", "avatar", "creator", "face", "portrait", "host"])
                if is_creator:
                    dest_cr = REMOTION_CREATORS_DIR / rel_name
                    if not dest_cr.exists():
                        try:
                            shutil.copy2(file_path, dest_cr)
                        except Exception:
                            pass

                manifest["creator_graphics"].append({
                    "name": rel_name,
                    "is_creator": is_creator,
                    "size_bytes": file_path.stat().st_size,
                    "path": str(file_path)
                })
                manifest["counts"]["creator_graphics"] += 1

            # 4. Fonts
            elif ext in FONT_EXTS:
                dest_font = REMOTION_FONTS_DIR / rel_name
                if not dest_font.exists():
                    try:
                        shutil.copy2(file_path, dest_font)
                    except Exception:
                        pass
                manifest["fonts"].append({
                    "name": rel_name,
                    "ext": ext,
                    "path": str(file_path)
                })
                manifest["counts"]["fonts"] += 1

            # 5. LUT Color Profiles
            elif ext in LUT_EXTS:
                manifest["luts"].append({
                    "name": rel_name,
                    "path": str(file_path)
                })
                manifest["counts"]["luts"] += 1

            # 6. Playbooks & Guides
            elif ext in DOC_EXTS:
                if any(k in rel_name.lower() for k in ["memory", "playbook", "rule", "workflow", "guide", "readme"]):
                    manifest["playbooks"].append({
                        "name": rel_name,
                        "path": str(file_path),
                        "parent": file_path.parent.name
                    })
                    manifest["counts"]["playbooks"] += 1

            # 7. Recipes & Presets
            elif ext in DATA_EXTS:
                if any(k in file_path.parts for k in ["recipes", "config", "presets", "brands"]):
                    manifest["recipes"].append({
                        "name": rel_name,
                        "path": str(file_path),
                        "section": file_path.parent.name
                    })
                    manifest["counts"]["recipes"] += 1

    # Check for skills subdirectories
    skills_dir = tools_dir / "skills"
    if skills_dir.exists():
        manifest["skills_found"] = [s.name for s in skills_dir.iterdir() if s.is_dir()]

    manifest["total_assets"] = sum(manifest["counts"].values())

    # Write manifest JSON
    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    print(f"[EditKitLoader] ✓ Indexed {manifest['total_assets']} total assets from {tools_dir.name}:")
    print(f"  • SFX: {manifest['counts']['sfx']} files (copied to remotion-studio/public/sfx/)")
    print(f"  • Creator Graphics: {manifest['counts']['creator_graphics']}")
    print(f"  • Overlays/Videos: {manifest['counts']['overlays']}")
    print(f"  • Fonts: {manifest['counts']['fonts']}")
    print(f"  • Recipes/Configs: {manifest['counts']['recipes']}")
    print(f"  • Saved manifest: {MANIFEST_PATH}")

    return manifest


def _empty_manifest() -> Dict[str, Any]:
    return {
        "source_directory": None,
        "total_assets": 0,
        "counts": {
            "sfx": 0, "overlays": 0, "creator_graphics": 0,
            "fonts": 0, "luts": 0, "playbooks": 0, "recipes": 0
        },
        "sfx": [], "overlays": [], "creator_graphics": [],
        "fonts": [], "luts": [], "playbooks": [], "recipes": [],
        "skills_found": []
    }


def get_edit_kit_manifest(force_refresh: bool = False) -> Dict[str, Any]:
    """Returns the cached edit kit manifest or scans if missing/forced."""
    if not force_refresh and MANIFEST_PATH.exists():
        try:
            with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return scan_and_index_edit_kit()


if __name__ == "__main__":
    res = scan_and_index_edit_kit()
    print(f"Finished edit kit index: {res['total_assets']} assets found.")
