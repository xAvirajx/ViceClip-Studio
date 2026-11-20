import sys
sys.path.insert(0, ".")
from backend.editing_styles_v3 import PRESET_CONFIGS

print(f"{'PRESET':22} | {'FRAMING':18} | {'CUT PACE':10} | {'COLOR GRADE':16} | {'FX STACK'}")
print("-" * 95)
for pid, cfg in PRESET_CONFIGS.items():
    print(f"{pid:22} | {cfg.framing_mode:18} | {cfg.cut_pace:10} | {cfg.color_grade_name:16} | {cfg.fx_stack}")
