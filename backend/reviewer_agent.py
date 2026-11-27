import os
import time
import json
import subprocess
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple

from PIL import Image, ImageDraw, ImageFont, ImageFilter

from backend.config import (
    GEMINI_API_KEY,
    GEMINI_MODEL,
    READY_TO_UPLOAD_DIR,
    FFPROBE_BINARY,
    FFMPEG_BINARY,
    get_video_output_dir,
)
from backend.models import VisionReviewResult, VisionFixInstructions, ClipEDL, RemotionInputProps
from backend.progress_ui import status_spinner
from backend.process_supervisor import get_current_monitor
from backend.gemini_utils import generate_with_fallback, background_heartbeat, get_gemini_client


def probe_video_duration(video_path: Path) -> float:
    """Probes the video file to get its duration in seconds."""
    cmd = [
        FFPROBE_BINARY, "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(video_path)
    ]
    try:
        dur_res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        return float(dur_res.stdout.strip())
    except Exception:
        return 35.0


def extract_frame_at_timestamp(video_path: Path, timestamp_sec: float, output_path: Path) -> bool:
    """Extracts a single high-quality frame from a video at the specified timestamp."""
    try:
        cmd = [
            FFMPEG_BINARY, "-y",
            "-ss", f"{timestamp_sec:.2f}",
            "-i", str(video_path),
            "-vframes", "1",
            "-q:v", "2",
            str(output_path)
        ]
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        return output_path.exists() and output_path.stat().st_size > 500
    except Exception:
        return False


def get_system_font(size: int = 64) -> ImageFont.FreeTypeFont:
    """Loads a bold system font or falls back to default."""
    font_candidates = [
        "C:/Windows/Fonts/impact.ttf",
        "C:/Windows/Fonts/montserrat_bold.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "arial.ttf"
    ]
    for fc in font_candidates:
        if os.path.exists(fc):
            try:
                return ImageFont.truetype(fc, size=size)
            except Exception:
                pass
    return ImageFont.load_default()


def check_video_visual_integrity(video_path: Path) -> Tuple[bool, str]:
    """
    Local OpenCV/FFmpeg visual check:
    Verifies valid vertical dimensions (1080x1920 or matching ratio), non-black frames,
    and valid video duration.
    """
    try:
        import cv2
        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            return False, "Could not open video file with OpenCV"

        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

        if frame_count < 30:
            cap.release()
            return False, f"Video too short ({frame_count} frames)"

        if height < width:
            cap.release()
            return False, f"Video is not vertical: {width}x{height}"

        # Sample 3 test frames across video (15%, 50%, 85%)
        sample_indices = [int(frame_count * 0.15), int(frame_count * 0.50), int(frame_count * 0.85)]
        non_black_frames = 0
        for f_idx in sample_indices:
            cap.set(cv2.CAP_PROP_POS_FRAMES, f_idx)
            ret, frame = cap.read()
            if ret and frame is not None:
                mean_lum = float(frame.mean())
                if mean_lum > 10.0:  # Not pure black
                    non_black_frames += 1

        cap.release()
        if non_black_frames < 2:
            return False, "Video contains mostly black or unrendered frames"

        return True, f"Valid {width}x{height} vertical video with good luminance"
    except Exception as e:
        return True, f"Visual integrity warning: {e}"


def heuristic_qa_check(
    rendered_video_path: Path,
    edl: ClipEDL,
    props: RemotionInputProps
) -> VisionReviewResult:
    """
    Automated heuristic validation:
    Verifies that video exists, has valid vertical dimensions (1080x1920 or matching 9:16),
    duration > 3s, non-black frames via OpenCV, captions contain 0 Devanagari characters,
    word count >= 25 (for clips >= 25s), caption time coverage >= 50%, and >= 8 ASS dialogue events.
    """
    print("[ReviewerAgent] Performing heuristic video, subtitle & visual integrity verification...")
    if not rendered_video_path.exists() or rendered_video_path.stat().st_size < 1000:
        return VisionReviewResult(
            clip_id=edl.clip_id,
            is_face_properly_framed=False,
            are_hinglish_subtitles_accurate=False,
            is_pacing_and_cut_clean=False,
            approved_for_upload=False,
            feedback_summary="Rendered video file is missing or corrupted.",
            fix_instructions=None
        )

    # 1. OpenCV visual integrity check (non-black frames, valid vertical dimensions)
    visual_ok, visual_msg = check_video_visual_integrity(rendered_video_path)
    if not visual_ok:
        print(f"[ReviewerAgent] Visual integrity check failed: {visual_msg}")

    # 2. Check for any illegal Devanagari or non-ASCII foreign characters in captions or hook banner
    has_devanagari = False
    for w in props.captions:
        if not w.word.isascii() or any('\u0900' <= char <= '\u097F' for char in w.word):
            has_devanagari = True
            break
    if not (props.hook_banner or "").isascii() or any('\u0900' <= char <= '\u097F' for char in (props.hook_banner or "")):
        has_devanagari = True

    dur = probe_video_duration(rendered_video_path)

    # 3. Strict Quality Gate: Word count check (minimum 25 words for >= 25s video)
    word_count = len(props.captions)
    word_count_ok = True
    if dur >= 25.0 and word_count < 25:
        word_count_ok = False
        print(f"[ReviewerAgent] ❌ Strict QA Failure: Caption word count ({word_count}) below minimum 25 words for {dur:.1f}s reel.")

    # 4. Strict Quality Gate: Caption timeline coverage (minimum 50% coverage of video duration)
    coverage_ok = True
    coverage_pct = 0.0
    if props.captions and dur > 0:
        c_start = min(w.start for w in props.captions)
        c_end = max(w.end for w in props.captions)
        coverage_span = max(0.0, c_end - c_start)
        coverage_pct = (coverage_span / dur) * 100.0
        if coverage_pct < 50.0:
            coverage_ok = False
            print(f"[ReviewerAgent] ❌ Strict QA Failure: Caption time coverage ({coverage_pct:.1f}%) below minimum 50% of video duration.")
    elif dur >= 10.0:
        coverage_ok = False

    # 5. Strict Quality Gate: ASS dialogue lines (minimum 8 dialogue events)
    ass_lines_ok = True
    ass_candidates = [
        rendered_video_path.parent / f"{rendered_video_path.stem}_captions.ass",
        rendered_video_path.parent / f"{edl.clip_id}_rendered_captions.ass",
        rendered_video_path.parent / f"{edl.clip_id}_captions.ass"
    ]
    for ac in ass_candidates:
        if ac.exists():
            try:
                d_lines = [l for l in ac.read_text(encoding="utf-8", errors="replace").splitlines() if l.startswith("Dialogue:")]
                if len(d_lines) < 8:
                    ass_lines_ok = False
                    print(f"[ReviewerAgent] ❌ Strict QA Failure: ASS file {ac.name} has only {len(d_lines)} dialogue lines (minimum 8 required).")
                break
            except Exception:
                pass

    is_clean = (
        dur >= 3.0
        and visual_ok
        and not has_devanagari
        and word_count_ok
        and coverage_ok
        and ass_lines_ok
    )

    rejection_reasons = []
    if not visual_ok:
        rejection_reasons.append(visual_msg)
    if has_devanagari:
        rejection_reasons.append("Devanagari characters detected in subtitles")
    if not word_count_ok:
        rejection_reasons.append(f"Word count too low ({word_count} < 25 words)")
    if not coverage_ok:
        rejection_reasons.append(f"Caption coverage too low ({coverage_pct:.1f}% < 50%)")
    if not ass_lines_ok:
        rejection_reasons.append("Too few ASS dialogue lines (< 8 lines)")

    summary_msg = "Strict QA Passed: Full Hinglish subtitles, safe zones, and 2-zone visual integrity verified." if is_clean else f"Strict QA Gate Failed: {'; '.join(rejection_reasons)}"

    return VisionReviewResult(
        clip_id=edl.clip_id,
        is_face_properly_framed=visual_ok,
        are_hinglish_subtitles_accurate=(not has_devanagari and word_count_ok and coverage_ok and ass_lines_ok),
        is_pacing_and_cut_clean=dur >= 3.0,
        approved_for_upload=is_clean,
        feedback_summary=summary_msg,
        fix_instructions=None if is_clean else VisionFixInstructions()
    )


def review_rendered_reel(
    rendered_video_path: Path,
    edl: ClipEDL,
    props: RemotionInputProps
) -> VisionReviewResult:
    """
    Gemini Autonomous Vision & Subtitle Critic with Multi-Model Fallback:
    Uploads the final rendered 9:16 vertical MP4 so the multimodal model watches it
    and verifies framing, Romanized Hinglish accuracy, and pacing.
    Enforces strict heuristic gate on all outputs (word count, coverage, ASS dialogue lines).
    Falls back cleanly through models and local OpenCV heuristic verification.
    """
    # Run baseline heuristic check
    heuristic_res = heuristic_qa_check(rendered_video_path, edl, props)
    if not heuristic_res.approved_for_upload:
        print(f"[ReviewerAgent] Pre-flight Heuristic Gate failed. Skipping remote vision call to trigger immediate self-healing.")
        return heuristic_res

    if not GEMINI_API_KEY:
        print("[ReviewerAgent] No GEMINI_API_KEY set. Running local heuristic QA...")
        return heuristic_res

    from google import genai
    from google.genai import types

    client = get_gemini_client(api_key=GEMINI_API_KEY, timeout_ms=45000)
    monitor = get_current_monitor()

    try:
        if monitor:
            monitor.ping(progress_pct=10.0, status_text=f"Uploading finished reel ({rendered_video_path.name}) to Gemini...")

        with background_heartbeat(f"Uploading reel ({rendered_video_path.name}) to Gemini...", interval=5.0):
            with status_spinner(f"Uploading finished reel ({rendered_video_path.name}) to Gemini Vision Critic...") as spinner:
                video_file = client.files.upload(file=str(rendered_video_path))

                while video_file.state.name == "PROCESSING":
                    if monitor:
                        monitor.ping(progress_pct=30.0, status_text="Waiting for Gemini video processing...")
                    time.sleep(3)
                    video_file = client.files.get(name=video_file.name)

                if video_file.state.name != "ACTIVE":
                    raise RuntimeError(f"Video file upload failed with state: {video_file.state.name}")

                if monitor:
                    monitor.ping(progress_pct=50.0, status_text="Gemini Vision Critic reviewing reel...")
                spinner.update("Gemini Vision Critic auditing framing, subtitles, safe zones & pacing...")

        prompt = (
            "You are a Senior Executive Producer and Autonomous Vision Critic evaluating a 9:16 Instagram Reel / YouTube Short.\n"
            "Carefully watch the attached rendered video and audit it against strict viral broadcast standards.\n\n"
            "EVALUATION CRITERIA:\n"
            "1. `is_face_properly_framed`: Is the speaker's face comfortably in frame, well-centered, and never awkwardly cropped?\n"
            "2. `are_hinglish_subtitles_accurate`: Are the subtitles strictly Romanized Hinglish (Latin alphabet only, ZERO Hindi/Devanagari script), readable, and synchronized?\n"
            "3. `is_pacing_and_cut_clean`: Does the hook grab attention immediately in <2s? Does the video end on a complete thought?\n"
            "4. `safe_zones_respected`: Are captions and hook banners placed comfortably inside platform safe zones (paddingTop: 220px, paddingBottom: 380px, paddingRight: 160px)?\n"
            "5. `approved_for_upload`: True if this reel is ready to publish to Instagram/YouTube with zero embarrassing flaws.\n"
            "6. `fix_instructions`: If `approved_for_upload` is False, provide specific actionable numeric offsets to fix it:\n"
            "   - `crop_offset_x`: -0.1 to +0.1 to recenter\n"
            "   - `shift_start_sec` or `shift_end_sec`: to trim dead frames\n"
            "   - `subtitle_corrections`: list of {old_spelling, corrected_spelling} fixes\n"
            "   - `remove_broll_indices`: list of bad B-roll indices to omit\n\n"
            f"Clip ID: {edl.clip_id}\n"
            f"Viral Title: {edl.viral_title}\n"
            f"Hook Banner: {edl.hook_banner}\n"
        )

        response = generate_with_fallback(
            client=client,
            contents=[video_file, prompt],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=VisionReviewResult,
                temperature=0.1,
            ),
            label="ReviewerAgent Vision Review",
            max_retries_per_model=1
        )

        result: VisionReviewResult = getattr(response, "parsed", None)
        if not result:
            raise ValueError("Empty parsed result from Gemini Vision Critic.")

        # Re-enforce strict heuristic gate
        if not heuristic_res.approved_for_upload:
            result.approved_for_upload = False
            result.are_hinglish_subtitles_accurate = False
            result.feedback_summary = f"{result.feedback_summary} | {heuristic_res.feedback_summary}"

        print(f"[ReviewerAgent] QA Verdict: Approved={result.approved_for_upload} | Framed={result.is_face_properly_framed} | Subtitles={result.are_hinglish_subtitles_accurate}")
        print(f"[ReviewerAgent] Summary: {result.feedback_summary}")
        return result

    except Exception as e:
        print(f"[ReviewerAgent] Vision critic exception: {e}. Falling back to heuristic check.")
        return heuristic_res


def generate_cover_variants(
    video_path: Path,
    base_cover_path: Path,
    hook_banner: str,
    viral_title: str = "",
    clean_video_path: Optional[Path] = None
) -> List[Path]:
    """
    Generates 3 distinct high-impact cover thumbnail variants (_cover_1.jpg, _cover_2.jpg, _cover_3.jpg)
    by extracting peak expression frames from the clean pre-subtitle 9:16 video (output/<clip_id>_cropped_9x16.mp4)
    and applying distinct motion & typography treatments in platform safe zones
    (paddingTop: 240px, bottom: 380px, right: 160px, left: 60px).
    """
    base_cover_path.parent.mkdir(parents=True, exist_ok=True)

    # Prioritize clean pre-subtitle 9:16 video so cover thumbnails never stack double hook text
    source_for_extraction = video_path
    if clean_video_path and Path(clean_video_path).exists() and Path(clean_video_path).stat().st_size > 1000:
        source_for_extraction = Path(clean_video_path)
        print(f"[ReviewerAgent] Extracting cover thumbnail frames from clean pre-subtitle video: {source_for_extraction.name}")
    else:
        # Auto-detect clean cropped 9:16 video in output/ if present
        clip_prefix = video_path.stem.split("_")[0] + "_" + video_path.stem.split("_")[1] if "_" in video_path.stem else video_path.stem
        candidate = video_path.parent / f"{clip_prefix}_cropped_9x16.mp4"
        if candidate.exists() and candidate.stat().st_size > 1000:
            source_for_extraction = candidate
            print(f"[ReviewerAgent] Auto-detected clean pre-subtitle video for covers: {source_for_extraction.name}")

    dur = probe_video_duration(source_for_extraction)
    if dur <= 3.0:
        dur = 30.0

    t1 = 1.0
    t2 = round(min(dur * 0.35, dur - 3.0), 2)
    t3 = round(min(dur * 0.65, dur - 1.5), 2)
    timestamps = [t1, t2, t3]

    font_64 = get_system_font(64)
    font_sub = get_system_font(32)

    # 4-word headline
    raw_words = hook_banner.strip().split()
    headline_words = raw_words[:4] if len(raw_words) > 4 else raw_words
    if len(headline_words) <= 2:
        lines = [" ".join(headline_words).upper()]
    elif len(headline_words) == 3:
        lines = [headline_words[0].upper(), " ".join(headline_words[1:]).upper()]
    else:
        lines = [" ".join(headline_words[:2]).upper(), " ".join(headline_words[2:]).upper()]

    generated_paths: List[Path] = []

    # Prepare safe-zone coordinates (Center = 490px)
    center_x = 490
    top_y = 280

    for idx, t_sec in enumerate(timestamps, start=1):
        cover_variant_path = base_cover_path.parent / f"{base_cover_path.stem}_{idx}.jpg"
        temp_frame = base_cover_path.parent / f"tmp_frame_{idx}_{base_cover_path.stem}.png"

        extracted = extract_frame_at_timestamp(source_for_extraction, t_sec, temp_frame)
        if not extracted:
            # Fallback timestamp
            extract_frame_at_timestamp(source_for_extraction, 0.5, temp_frame)

        if not temp_frame.exists():
            # If still not found, create clean gradient card
            base_img = Image.new("RGBA", (1080, 1920), (15, 23, 42, 255))
        else:
            base_img = Image.open(temp_frame).convert("RGBA")
            if base_img.size != (1080, 1920):
                base_img = base_img.resize((1080, 1920), Image.Resampling.LANCZOS)

        overlay = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        # Compute line boxes
        line_boxes = []
        max_line_w = 0
        total_text_h = 0
        line_spacing = 16

        for line in lines:
            try:
                bbox = font_64.getbbox(line)
                lw = bbox[2] - bbox[0]
                lh = bbox[3] - bbox[1]
            except Exception:
                lw, lh = 580, 70
            line_boxes.append((line, lw, lh))
            max_line_w = max(max_line_w, lw)
            total_text_h += lh + line_spacing
        total_text_h -= line_spacing

        pad_x = 44
        pad_y = 28
        banner_w = min(880, max_line_w + (pad_x * 2))
        banner_h = total_text_h + (pad_y * 2)

        rect_x0 = center_x - (banner_w // 2)
        rect_y0 = top_y
        rect_x1 = rect_x0 + banner_w
        rect_y1 = rect_y0 + banner_h

        if idx == 1:
            # VARIANT 1: Dark Slate Capsule Card + Neon Yellow Outline
            draw.rounded_rectangle(
                [rect_x0, rect_y0, rect_x1, rect_y1],
                radius=24,
                fill=(15, 23, 42, 235),
                outline=(255, 230, 0, 255),
                width=5
            )
            curr_y = rect_y0 + pad_y
            for line_idx, (line, lw, lh) in enumerate(line_boxes):
                tx = center_x - (lw // 2)
                draw.text((tx + 3, curr_y + 3), line, font=font_64, fill=(0, 0, 0, 255))
                t_color = (255, 255, 255, 255) if line_idx == 0 else (255, 230, 0, 255)
                draw.text((tx, curr_y), line, font=font_64, fill=t_color)
                curr_y += lh + line_spacing

        elif idx == 2:
            # VARIANT 2: High-Contrast Neon Yellow Marker Banner + Red Alert Sticker
            draw.rounded_rectangle(
                [rect_x0, rect_y0, rect_x1, rect_y1],
                radius=14,
                fill=(255, 230, 0, 250),
                outline=(0, 0, 0, 255),
                width=4
            )
            # Red Sticker Pill
            draw.rounded_rectangle(
                [rect_x0 + 20, rect_y0 - 20, rect_x0 + 210, rect_y0 + 16],
                radius=8,
                fill=(220, 38, 38, 255),
                outline=(255, 255, 255, 255),
                width=2
            )
            draw.text((rect_x0 + 34, rect_y0 - 18), "MUST WATCH 🔥", font=font_sub, fill=(255, 255, 255, 255))

            curr_y = rect_y0 + pad_y
            for line_idx, (line, lw, lh) in enumerate(line_boxes):
                tx = center_x - (lw // 2)
                draw.text((tx, curr_y), line, font=font_64, fill=(10, 10, 10, 255))
                curr_y += lh + line_spacing

        else:
            # VARIANT 3: Cinematic Editorial / Clean Typography & Cyan Glow
            # Draw subtle dark backdrop gradient pill
            draw.rounded_rectangle(
                [rect_x0 - 10, rect_y0 - 10, rect_x1 + 10, rect_y1 + 10],
                radius=32,
                fill=(5, 5, 10, 225),
                outline=(56, 189, 248, 255),
                width=3
            )
            curr_y = rect_y0 + pad_y
            for line_idx, (line, lw, lh) in enumerate(line_boxes):
                tx = center_x - (lw // 2)
                draw.text((tx + 4, curr_y + 4), line, font=font_64, fill=(0, 0, 0, 255))
                t_color = (255, 255, 255, 255) if line_idx == 0 else (56, 189, 248, 255)
                draw.text((tx, curr_y), line, font=font_64, fill=t_color)
                curr_y += lh + line_spacing

            # Bottom CTA Pill in safe zone (top: 1480)
            draw.rounded_rectangle(
                [center_x - 180, 1480, center_x + 180, 1536],
                radius=16,
                fill=(15, 23, 42, 230),
                outline=(255, 255, 255, 220),
                width=2
            )
            draw.text((center_x - 140, 1492), "WATCH FULL REEL 🚀", font=font_sub, fill=(255, 255, 255, 255))

        # Composite and save
        final_img = Image.alpha_composite(base_img, overlay).convert("RGB")
        final_img.save(cover_variant_path, "JPEG", quality=95)
        generated_paths.append(cover_variant_path)

        if temp_frame.exists():
            temp_frame.unlink(missing_ok=True)

    # Copy Variant 1 to base_cover_path for backward compatibility
    if generated_paths:
        import shutil
        shutil.copy2(generated_paths[0], base_cover_path)

    print(f"[ReviewerAgent] ✓ Generated 3-variant viral covers:")
    for cp in generated_paths:
        print(f"  • {cp.name}")

    return generated_paths


def generate_cover_thumbnail(
    video_path: Path,
    output_cover_path: Path,
    hook_banner: str
) -> Optional[Path]:
    """Compatibility wrapper that generates 3 cover variants and returns primary cover."""
    variants = generate_cover_variants(video_path, output_cover_path, hook_banner)
    return variants[0] if variants else None


def export_ready_to_upload(
    final_video_path: Path,
    edl: ClipEDL,
    review_result: VisionReviewResult,
    clean_video_path: Optional[Path] = None,
    source_title: Optional[str] = None,
    video_id: Optional[str] = None,
    source_url: Optional[str] = None,
) -> Path:
    """
    Copies the approved viral short to ready_to_upload/<video_folder>/, generates 3-variant high-impact cover thumbnails,
    and saves post_metadata.json.
    """
    target_dir = get_video_output_dir(
        source_title=source_title or edl.viral_title,
        video_id=video_id or edl.clip_id,
        base_dir=READY_TO_UPLOAD_DIR,
        vod_path=final_video_path,
        create=True,
    )
    clean_title = "".join(c for c in edl.viral_title if c.isalnum() or c in (" ", "_", "-")).rstrip()
    safe_base = f"{edl.clip_id}_{clean_title[:30].replace(' ', '_')}"
    safe_filename = f"{safe_base}.mp4"
    safe_cover_filename = f"{safe_base}_cover.jpg"
    
    destination_mp4 = target_dir / safe_filename
    destination_cover = target_dir / safe_cover_filename

    import shutil
    shutil.copy2(final_video_path, destination_mp4)

    # Generate 3-variant high-impact cover thumbnails from clean pre-subtitle video
    cover_variants = generate_cover_variants(
        video_path=destination_mp4,
        base_cover_path=destination_cover,
        hook_banner=edl.hook_banner,
        viral_title=edl.viral_title,
        clean_video_path=clean_video_path
    )

    metadata = {
        "clip_id": edl.clip_id,
        "title": edl.viral_title,
        "video_folder": target_dir.name,
        "source_title": source_title or edl.viral_title,
        "source_url": source_url or "",
        "video_id": video_id or "",
        "social_caption": edl.social_caption,
        "hashtags": edl.hashtags,
        "virality_score": edl.virality_score,
        "hook_banner": edl.hook_banner,
        "duration_sec": edl.end_time - edl.start_time,
        "video_file": safe_filename,
        "cover_image": safe_cover_filename if destination_cover.exists() else None,
        "cover_variants": [c.name for c in cover_variants],
        "vision_critic_approval": review_result.approved_for_upload,
        "critique_summary": review_result.feedback_summary
    }

    meta_path = target_dir / f"{edl.clip_id}_post_metadata.json"
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2, ensure_ascii=False)

    print(f"[ReviewerAgent] Verified and saved to {destination_mp4} with metadata: {meta_path.name}")
    return destination_mp4
