import os
import sys
import json
import threading
import subprocess
from pathlib import Path
from typing import List, Optional, Dict, Any
from concurrent.futures import ThreadPoolExecutor, as_completed

from PIL import Image, ImageDraw, ImageFont

from backend.config import REMOTION_STUDIO_DIR, OUTPUT_DIR
from backend.progress_ui import create_progress
from backend.process_supervisor import get_current_monitor


def render_single_still_remotion(
    props_json_path: Path,
    frame_idx: int,
    output_png_path: Path,
    scale: float = 0.5,
    gl_flag: str = "swangle"
) -> bool:
    """
    Renders a single frame from the Remotion composition as an image using `remotion still`.
    Passes --bundle-cache and --gl=swangle for stable, deadlock-free rendering on Windows.
    """
    remotion_bin = REMOTION_STUDIO_DIR / "node_modules" / ".bin" / ("remotion.cmd" if os.name == "nt" else "remotion")
    if remotion_bin.exists():
        cmd = [
            str(remotion_bin),
            "still",
            "src/index.ts",
            "ViralReel",
            str(output_png_path),
            f"--props={str(props_json_path)}",
            f"--frame={frame_idx}",
            f"--scale={scale}",
            f"--gl={gl_flag}",
            "--bundle-cache",
            "--overwrite",
            "--quiet",
        ]
    else:
        npx_cmd = "npx.cmd" if os.name == "nt" else "npx"
        cmd = [
            npx_cmd,
            "--yes",
            "remotion",
            "still",
            "src/index.ts",
            "ViralReel",
            str(output_png_path),
            f"--props={str(props_json_path)}",
            f"--frame={frame_idx}",
            f"--scale={scale}",
            f"--gl={gl_flag}",
            "--bundle-cache",
            "--overwrite",
            "--quiet",
        ]
    try:
        res = subprocess.run(
            cmd,
            cwd=str(REMOTION_STUDIO_DIR),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
            timeout=90
        )
        return output_png_path.exists() and output_png_path.stat().st_size > 500
    except Exception as e:
        print(f"[Storyboard] Error rendering Remotion frame {frame_idx}: {e}")
        return False


def generate_storyboard_sheet(
    props_json_path: Path,
    output_png_path: Path,
    num_frames: int = 8,
    scale: float = 0.5,
    gl_flag: str = "swangle",
    auto_open: bool = True
) -> Path:
    """
    Generates a fast 8-frame 4x2 visual storyboard contact sheet (~25s total) directly
    from the active Remotion ViralReel composition using the currently selected style preset.
    Renders 8 key beat-spaced frames (opening hook, 25%, 50%, 75%, kinetic/data-viz beat, climax, and outro).
    Pings ProcessSupervisor heartbeat on every completed frame with a live Rich progress bar.
    Stitches into a studio 4x2 contact sheet with timestamps and scene-beat markers.
    """
    print(f"\n[Storyboard] Generating {num_frames}-frame Visual Storyboard Contact Sheet directly from Remotion...")
    output_png_path.parent.mkdir(parents=True, exist_ok=True)

    # 1. Parse props to inspect duration and scene beats
    with open(props_json_path, "r", encoding="utf-8") as f:
        props_data: Dict[str, Any] = json.load(f)

    fps = int(props_data.get("fps", 30))
    duration_frames = int(props_data.get("duration_in_frames", 300))
    clip_id = props_data.get("clip_id", "clip_1")
    hook_banner = props_data.get("hook_banner", "VIRAL HOOK")
    preset_dict = props_data.get("preset", {}) or {}
    preset_name = preset_dict.get("name", "Default Preset")
    scene_beats = props_data.get("scene_beats", [])

    if duration_frames <= 1:
        duration_frames = 300

    total_sec = duration_frames / fps
    max_f = max(1, duration_frames - 1)

    # 2. Compute 8 key beat-spaced frames across the reel
    if num_frames == 8:
        # Check scene_beats for kinetic / data-viz / motion beat timestamps
        special_beat_sec = None
        for b in scene_beats:
            pt = b.get("primitive_type") if isinstance(b, dict) else getattr(b, "primitive_type", None)
            lm = b.get("layout_mode") if isinstance(b, dict) else getattr(b, "layout_mode", None)
            if pt in ("dot_matrix", "rolling_counter", "hero_keyword_slam", "kinetic_takeover", "marker_swipe") or lm in ("kinetic_text_takeover", "data_viz_card", "framed_broll_card"):
                st = b.get("start_sec", 0.0) if isinstance(b, dict) else getattr(b, "start_sec", 0.0)
                et = b.get("end_sec", st + 2.0) if isinstance(b, dict) else getattr(b, "end_sec", st + 2.0)
                special_beat_sec = (st + et) / 2.0
                break

        f_hook = min(int(0.5 * fps), max_f // 10)                                                                   # 1. Opening hook
        f_25 = int(round(0.25 * max_f))                                                                              # 2. 25% hook transition
        f_beat = int(round(special_beat_sec * fps)) if (special_beat_sec and 0 < special_beat_sec * fps < max_f) else int(round(0.40 * max_f)) # 3. Kinetic/data-viz beat
        f_50 = int(round(0.50 * max_f))                                                                              # 4. 50% midpoint
        f_65 = int(round(0.65 * max_f))                                                                              # 5. 65% buildup
        f_75 = int(round(0.75 * max_f))                                                                              # 6. 75% story progression
        f_climax = int(round(0.88 * max_f))                                                                          # 7. Climax
        f_outro = max(0, max_f - int(0.5 * fps))                                                                     # 8. Outro / CTA

        raw_indices = sorted([f_hook, f_25, f_beat, f_50, f_65, f_75, f_climax, f_outro])
        frame_indices = []
        for val in raw_indices:
            clamped = max(0, min(max_f, val))
            if not frame_indices or clamped > frame_indices[-1]:
                frame_indices.append(clamped)
            else:
                frame_indices.append(min(max_f, frame_indices[-1] + 1))
        while len(frame_indices) < 8:
            frame_indices.append(min(max_f, frame_indices[-1] + 1))
        frame_indices = frame_indices[:8]
    elif num_frames == 1:
        frame_indices = [duration_frames // 2]
    else:
        step = (duration_frames - 1) / (num_frames - 1)
        frame_indices = [int(round(i * step)) for i in range(num_frames)]

    tmp_dir = OUTPUT_DIR / f"storyboard_tmp_{clip_id}"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    frame_files: List[Optional[Path]] = [None] * num_frames
    print(f"[Storyboard] Rendering {num_frames} frames via Remotion still engine (--gl={gl_flag}, --scale={scale:.2f})...")

    monitor = get_current_monitor()
    progress = create_progress()
    completed_count = 0
    lock = threading.Lock()

    with progress:
        task_id = progress.add_task(f"Generating Storyboard ({num_frames} frames)", total=num_frames)

        # Render frame 0 first so the webpack bundle cache is built once
        first_frame_path = tmp_dir / f"still_00_f{frame_indices[0]}.png"
        render_single_still_remotion(props_json_path, frame_indices[0], first_frame_path, scale=scale, gl_flag=gl_flag)
        frame_files[0] = first_frame_path if (first_frame_path.exists() and first_frame_path.stat().st_size > 500) else None

        with lock:
            completed_count += 1
            progress.update(task_id, completed=completed_count)
            if monitor:
                monitor.ping(progress_pct=(completed_count / num_frames) * 100.0, status_text=f"Rendered storyboard frame {completed_count}/{num_frames}")

        # Render remaining frames with 2 parallel workers using the primed bundle cache
        def worker(idx: int, frame_no: int):
            nonlocal completed_count
            target_path = tmp_dir / f"still_{idx:02d}_f{frame_no}.png"
            ok = render_single_still_remotion(props_json_path, frame_no, target_path, scale=scale, gl_flag=gl_flag)
            with lock:
                completed_count += 1
                progress.update(task_id, completed=completed_count)
                if monitor:
                    monitor.ping(
                        progress_pct=(completed_count / num_frames) * 100.0,
                        status_text=f"Rendered storyboard frame {completed_count}/{num_frames}"
                    )
            return idx, target_path if ok else None

        if num_frames > 1:
            with ThreadPoolExecutor(max_workers=2) as executor:
                futures = [executor.submit(worker, i, f_num) for i, f_num in enumerate(frame_indices[1:], start=1)]
                for fut in as_completed(futures):
                    idx, pth = fut.result()
                    frame_files[idx] = pth

    # 3. Composite into a 4x2 Contact Sheet Grid (or 4 x R for arbitrary frame count)
    cols = 4
    rows = (num_frames + cols - 1) // cols

    sample_img = None
    for p in frame_files:
        if p and p.exists():
            try:
                sample_img = Image.open(p)
                break
            except Exception:
                pass

    if sample_img:
        orig_w, orig_h = sample_img.size
        cell_w = min(orig_w, 378)
        cell_h = int(cell_w * (16 / 9))
    else:
        cell_w, cell_h = 378, 672

    gap = 20
    margin_x = 36
    margin_top = 140
    margin_bottom = 60

    sheet_w = (margin_x * 2) + (cols * cell_w) + ((cols - 1) * gap)
    sheet_h = margin_top + (rows * cell_h) + ((rows - 1) * gap) + margin_bottom

    sheet = Image.new("RGBA", (sheet_w, sheet_h), (11, 15, 25, 255))
    draw = ImageDraw.Draw(sheet)

    # Load system fonts
    font_bold = None
    font_sub = None
    font_badge = None
    font_candidates = [
        "C:/Windows/Fonts/montserrat_bold.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "arial.ttf"
    ]
    for fc in font_candidates:
        if os.path.exists(fc):
            try:
                font_bold = ImageFont.truetype(fc, size=32)
                font_sub = ImageFont.truetype(fc, size=18)
                font_badge = ImageFont.truetype(fc, size=15)
                break
            except Exception:
                pass
    if font_bold is None:
        font_bold = ImageFont.load_default()
        font_sub = ImageFont.load_default()
        font_badge = ImageFont.load_default()

    # Draw Top Header Banner
    draw.text((margin_x, 32), "VIRAL REEL STORYBOARD STUDIO", font=font_bold, fill=(255, 230, 0, 255))
    sub_title = (
        f"Clip: {clip_id} | Preset: {preset_name} | Duration: {total_sec:.1f}s ({duration_frames} frames @ {fps}fps) | "
        f"Hook: \"{hook_banner}\""
    )
    draw.text((margin_x, 82), sub_title, font=font_sub, fill=(203, 213, 225, 255))

    # Divider line
    draw.line(
        [(margin_x, 116), (sheet_w - margin_x, 116)],
        fill=(51, 65, 85, 255),
        width=2
    )

    # Stitch the cells
    for i, frame_no in enumerate(frame_indices):
        r = i // cols
        c = i % cols
        cell_x = margin_x + c * (cell_w + gap)
        cell_y = margin_top + r * (cell_h + gap)

        frame_path = frame_files[i]
        if frame_path and frame_path.exists():
            try:
                cell_img = Image.open(frame_path).convert("RGBA")
                if cell_img.size != (cell_w, cell_h):
                    cell_img = cell_img.resize((cell_w, cell_h), Image.Resampling.LANCZOS)
                sheet.paste(cell_img, (cell_x, cell_y))
            except Exception as e:
                print(f"[Storyboard] Warning: reading cell {i}: {e}")
                draw.rectangle([cell_x, cell_y, cell_x + cell_w, cell_y + cell_h], fill=(30, 41, 59, 255))
        else:
            # Fallback cell
            draw.rectangle([cell_x, cell_y, cell_x + cell_w, cell_y + cell_h], fill=(30, 41, 59, 255))

        # Thin border around cell
        draw.rectangle(
            [cell_x, cell_y, cell_x + cell_w, cell_y + cell_h],
            outline=(71, 85, 105, 255),
            width=2
        )

        # Time badge at top-left
        time_sec = frame_no / fps
        badge_text = f"#{i+1:02d} | {time_sec:04.1f}s"
        badge_pad_x = 10
        badge_w = 120
        badge_h = 26

        draw.rounded_rectangle(
            [cell_x + 10, cell_y + 10, cell_x + 10 + badge_w, cell_y + 10 + badge_h],
            radius=6,
            fill=(15, 23, 42, 220),
            outline=(255, 230, 0, 255),
            width=1
        )
        draw.text((cell_x + 10 + badge_pad_x, cell_y + 10 + 4), badge_text, font=font_badge, fill=(255, 255, 255, 255))

        # Active scene beat indicator badge at bottom of cell
        matched_beat = None
        for b in scene_beats:
            b_start = b.get("start_sec", 0.0) if isinstance(b, dict) else b.start_sec
            b_end = b.get("end_sec", 999.0) if isinstance(b, dict) else b.end_sec
            if b_start <= time_sec <= b_end:
                matched_beat = b
                break

        if matched_beat:
            layout_mode = matched_beat.get("layout_mode", "") if isinstance(matched_beat, dict) else matched_beat.layout_mode
            prim_type = matched_beat.get("primitive_type", "") if isinstance(matched_beat, dict) else matched_beat.primitive_type
            beat_label = f"BEAT: {prim_type or layout_mode}"[:22].upper()
            draw.rounded_rectangle(
                [cell_x + 10, cell_y + cell_h - 32, cell_x + cell_w - 10, cell_y + cell_h - 10],
                radius=4,
                fill=(15, 23, 42, 210),
                outline=(56, 189, 248, 200),
                width=1
            )
            draw.text((cell_x + 16, cell_y + cell_h - 28), beat_label, font=font_badge, fill=(56, 189, 248, 255))

    # Save final contact sheet
    final_sheet = sheet.convert("RGB")
    final_sheet.save(output_png_path, "PNG", quality=95)

    # Clean up temp files
    try:
        import shutil
        shutil.rmtree(tmp_dir, ignore_errors=True)
    except Exception:
        pass

    print(f"[Storyboard] ✓ Visual Storyboard Contact Sheet saved: {output_png_path} ({sheet_w}x{sheet_h})")

    # Automatically open contact sheet in viewer
    if auto_open:
        try:
            if os.name == "nt":
                os.startfile(str(output_png_path))
            else:
                import webbrowser
                webbrowser.open(output_png_path.as_uri())
        except Exception as open_err:
            print(f"[Storyboard] Note: Could not auto-open image viewer ({open_err}). File is at: {output_png_path}")

    return output_png_path
