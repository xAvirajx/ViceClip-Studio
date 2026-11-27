import sys
sys.path.insert(0, ".")
from backend.presets import PRESETS_CATALOG

print(f"{'PRESET':22} | {'CANVAS':18} | {'TRANSITION':12} | {'PRIMARY':10} | {'NAME'}")
print("-" * 95)
for pid, cfg in PRESETS_CATALOG.items():
    print(f"{pid:22} | {cfg.canvas_mode:18} | {cfg.transition_style:12} | {cfg.color_palette.primary:10} | {cfg.name}")
