---
name: herk-edit-kit
description: Complete asset loader and video edit kit wired directly to the user's local Clipping tools/ root folder. Manages 514+ SFX files, 919+ creator graphics, video overlays, and custom fonts.
---

# Herk Edit Kit

Direct bridge to the user's local `Clipping tools` folder at `C:\Users\hp\Desktop\Clipping\Clipping tools`.
Automatically synchronizes SFX, creator stickers, fonts, and editing recipes into the NLE Web Studio and Remotion engine.

## Capabilities & Resources
- **514 SFX Assets:** Whoosh, pops, risers, impacts, glitches, chimes, and coin drops automatically copied into `remotion-studio/public/sfx/`.
- **919 Creator Graphics:** High-resolution avatars and reaction graphics for GamerFleet, Techno Gamerz, CarryMinati, and Gareebooo in `remotion-studio/public/assets/creators/`.
- **208 Font Families:** Modern kinetic typography fonts in `remotion-studio/public/fonts/`.
- **Edit Kit Manifest:** Live manifest exposed at `GET /api/edit_kit` in the Studio API server.

## Python Execution Hook
```python
from backend.edit_kit_loader import get_edit_kit_manifest, scan_and_index_edit_kit

# Inspect loaded assets
manifest = get_edit_kit_manifest()
print(f"Total Assets: {manifest['total_assets']}")
print(f"SFX files ready: {len(manifest['sfx'])}")
```\n