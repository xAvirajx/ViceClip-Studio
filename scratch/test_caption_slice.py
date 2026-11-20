import sys
sys.path.insert(0, ".")
import json
import re
from pathlib import Path
from backend.transcriber import fallback_romanize_text

json_path = Path("output/BVIsBVKLdV0_source.hi.json3")
data = json.load(open(json_path, encoding="utf-8"))
start_sec = 135.46
end_sec = 171.96

events = []
last_end = 0.0

for ev in data.get("events", []):
    t_ev = ev.get("tStartMs", 0) / 1000.0
    d_ev = ev.get("dDurationMs", 0) / 1000.0
    if t_ev + d_ev < start_sec or t_ev > end_sec:
        continue
    raw_text = "".join(s.get("utf8", "") for s in ev.get("segs", [])).strip()
    if not raw_text or raw_text == "\n":
        continue
    # Clean newlines and special characters
    raw_text = raw_text.replace("\n", " ").strip()
    # Check if this text is a duplicate of the previous event (YouTube often repeats rolling lines)
    rom_text = fallback_romanize_text(raw_text).strip()
    # Filter residual Devanagari and clean
    rom_text = re.sub(r"[\u0900-\u097F]", "", rom_text).strip()
    if not rom_text:
        continue
    
    # Relative time
    s_rel = max(0.0, t_ev - start_sec)
    e_rel = min(end_sec - start_sec, (t_ev + d_ev) - start_sec)
    if s_rel < last_end:
        s_rel = last_end
    if e_rel <= s_rel:
        e_rel = s_rel + max(0.8, len(rom_text.split()) * 0.3)
    
    last_end = e_rel
    events.append((s_rel, e_rel, rom_text))

print(f"Extracted {len(events)} clean clause events:")
for s, e, txt in events:
    print(f"{s:05.2f} - {e:05.2f} | {txt}")
