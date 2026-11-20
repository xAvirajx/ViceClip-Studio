import os
import json
import subprocess
from pathlib import Path
from typing import List, Dict, Any, Optional

import cv2
import numpy as np

from backend.config import (
    GEMINI_API_KEY,
    REMOTION_BROLL_DIR,
    FFMPEG_BINARY,
    TARGET_FPS,
    TARGET_WIDTH,
    TARGET_HEIGHT,
    ENABLE_AI_IMAGE_BROLL,
)
from backend.models import ClipEDL, BRollInsert, FaceTrackFrame
from backend.progress_ui import create_progress
from backend.process_supervisor import get_current_monitor


def precrop_speaker_video_vertical(
    jumpcut_video_path: Path,
    output_cropped_path: Path,
    face_track: Optional[List[FaceTrackFrame]] = None,
    zoom_keyframes: Optional[List[float]] = None
) -> Path:
    """
    Pre-crops and normalizes the jump-cut speaker video to 1080x1920 vertical format at 30fps
    using FFmpeg before feeding into Remotion or FFmpeg studio renderer.
    - If gaming facecam detected: Composites 2-zone studio layout:
        * Top 35% (1080x672): Zoomed facecam webcam with gentle 1.07x push-in on keyframes
        * Bottom 65% (1080x1248): Center-cropped full gameplay with punchy 1.15x action zooms on keyframes
        * Separator: 6px bright yellow accent divider line
    - If standard podcast/solo speaker: Full-bleed 9:16 crop centered on active speaker with 1.15x zooms.
    """
    output_cropped_path.parent.mkdir(parents=True, exist_ok=True)

    has_facecam = False
    facecam_corner = "top-right"
    facecam_box = [0.70, 0.02, 0.28, 0.35]

    if face_track:
        for f in face_track:
            if getattr(f, "has_facecam", False):
                has_facecam = True
                facecam_corner = getattr(f, "facecam_corner", "top-right") or "top-right"
                if getattr(f, "facecam_box", None):
                    facecam_box = f.facecam_box
                break

    valid_zooms = [float(z) for z in (zoom_keyframes or []) if float(z) > 0.5]

    if has_facecam:
        bx, by, bw, bh = facecam_box
        print(f"[AssetFetcher] ✓ Gaming facecam detected in {facecam_corner} ({bw*100:.0f}%x{bh*100:.0f}%). Compositing 2-Zone Studio Layout (35% facecam / 65% gameplay)...")

        # Dynamic Punch-Zooms per zone before vstack (1.08x facecam push-in / 1.16x gameplay action zoom)
        if valid_zooms:
            zoom_cond = "+".join([f"between(t,{z:.2f},{z+2.2:.2f})" for z in valid_zooms])
            top_zoom_expr = f",crop=w='if({zoom_cond},iw/1.08,iw)':h='if({zoom_cond},ih/1.08,ih)':x=(iw-ow)/2:y=(ih-oh)/2,scale=1080:672"
            bottom_zoom_expr = f",crop=w='if({zoom_cond},iw/1.16,iw)':h='if({zoom_cond},ih/1.16,ih)':x=(iw-ow)/2:y=(ih-oh)/2,scale=1080:1248"
            print(f"[AssetFetcher] Applying zone-independent punch zooms across {len(valid_zooms)} keyframes (1.08x facecam / 1.16x gameplay)...")
        else:
            top_zoom_expr = ""
            bottom_zoom_expr = ""

        # 2-Zone Studio Layout filter:
        # Top 35% (1080x672): Crop webcam area and scale to 1080x672
        # Bottom 65% (1080x1248): Crop gameplay center, removing bottom 8% burned-in subtitles (h=ih*0.92:y=0), scale to 1080x1248
        # Stack vertically seamlessly (zero divider artifacts)
        filter_complex = (
            f"[0:v]crop=w=iw*{bw:.3f}:h=ih*{bh:.3f}:x=iw*{bx:.3f}:y=ih*{by:.3f},"
            f"scale=1080:672:force_original_aspect_ratio=increase,crop=1080:672{top_zoom_expr}[top];"
            f"[0:v]crop=w=iw:h=ih*0.92:x=0:y=0,"
            f"crop=w=ih*16/9:h=ih:x=(iw-ih*16/9)/2:y=0,"
            f"scale=1080:1248:force_original_aspect_ratio=increase,crop=1080:1248{bottom_zoom_expr}[bottom];"
            f"[top][bottom]vstack=inputs=2,setsar=1[v]"
        )

        cmd = [
            FFMPEG_BINARY, "-y",
            "-i", str(jumpcut_video_path),
            "-filter_complex", filter_complex,
            "-map", "[v]",
            "-map", "0:a?",
            "-r", "30",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "18",
            "-c:a", "copy",
            str(output_cropped_path)
        ]
    else:
        # Calculate average face center X from face tracking coordinates
        avg_x = 0.5
        if face_track:
            valid_xs = [f.x for f in face_track if hasattr(f, 'x') and 0.05 <= f.x <= 0.95]
            if valid_xs:
                avg_x = sum(valid_xs) / len(valid_xs)

        # Clamp center to safe horizontal boundaries (between 0.20 and 0.80)
        avg_x = max(0.20, min(0.80, avg_x))

        if valid_zooms:
            zoom_cond = "+".join([f"between(t,{z:.2f},{z+2.2:.2f})" for z in valid_zooms])
            zoom_expr = f",crop=w='if({zoom_cond},iw/1.15,iw)':h='if({zoom_cond},ih/1.15,ih)':x=(iw-ow)/2:y=(ih-oh)/2,scale=1080:1920"
        else:
            zoom_expr = ""

        print(f"[AssetFetcher] Pre-cropping full-bleed speaker video to 1080x1920 30fps (active speaker center_x={avg_x:.3f}, bottom 8% cropped)...")

        # Full-bleed 1080x1920 cropped to top 92% height (h=ih*0.92:y=0) to eliminate bottom subtitles
        crop_filter = (
            f"crop=w=iw:h=ih*0.92:x=0:y=0,"
            f"crop=w=ih*9/16:h=ih:x='min(max(0,({avg_x:.3f})*iw-ih*9/32),iw-ih*9/16)':y=0,"
            f"scale=1080:1920:flags=fast_bilinear{zoom_expr},setsar=1"
        )

        cmd = [
            FFMPEG_BINARY, "-y",
            "-i", str(jumpcut_video_path),
            "-vf", crop_filter,
            "-r", "30",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "18",
            "-c:a", "copy",
            str(output_cropped_path)
        ]

    try:
        subprocess.run(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=True,
            timeout=180
        )
        if output_cropped_path.exists() and output_cropped_path.stat().st_size > 10000:
            print(f"[AssetFetcher] ✓ Pre-cropped 9:16 vertical video ready: {output_cropped_path.name} ({output_cropped_path.stat().st_size / 1024 / 1024:.1f} MB)")
            return output_cropped_path
    except Exception as e:
        print(f"[AssetFetcher] Pre-crop FFmpeg error ({e}). Falling back to original jumpcut video.")

    return jumpcut_video_path


def generate_gemini_illustrative_broll(
    query: str,
    output_path: Path
) -> bool:
    """
    Uses GEMINI_API_KEY via google-genai to generate high-resolution vertical (9:16)
    illustrative B-roll graphics matching broll_inserts.search_query.
    Supports Imagen 3 (imagen-3.0-generate-002) and Gemini Flash Image models.
    Skipped immediately when ENABLE_AI_IMAGE_BROLL is False.
    """
    if not ENABLE_AI_IMAGE_BROLL:
        return False

    if not GEMINI_API_KEY:
        print(f"[AssetFetcher] No GEMINI_API_KEY configured for B-roll image generation.")
        return False

    from google import genai
    from google.genai import types

    client = genai.Client(api_key=GEMINI_API_KEY)

    # Enhance query into an eye-catching, studio-grade vertical 9:16 illustrative concept prompt
    enhanced_prompt = (
        f"Vertical 9:16 mobile wallpaper composition. High-resolution illustrative visual graphic, "
        f"cinematic concept art depicting: '{query}'. "
        f"Rich vibrant color palette, dynamic lighting, ultra-detailed, high visual retention, "
        f"clean modern digital illustration style, no text, no subtitles, no watermarks, 8k resolution."
    )

    # Strategy 1: Imagen 3 (imagen-3.0-generate-002) dedicated vertical image generation
    try:
        print(f"[AssetFetcher] Generating 9:16 illustrative graphic with Imagen 3 for '{query}'...")
        result = client.models.generate_images(
            model="imagen-3.0-generate-002",
            prompt=enhanced_prompt,
            config=types.GenerateImagesConfig(
                number_of_images=1,
                aspect_ratio="9:16",
                output_mime_type="image/png",
            )
        )
        if result.generated_images and len(result.generated_images) > 0:
            img_bytes = result.generated_images[0].image.image_bytes
            output_path.write_bytes(img_bytes)
            print(f"[AssetFetcher] ✓ Successfully generated Imagen 3 vertical graphic: {output_path.name}")
            return True
    except Exception as e:
        print(f"[AssetFetcher] Imagen 3 attempt note: {e}")

    # Strategy 2: Gemini Flash Image Generation fallback (gemini-3.1-flash-image)
    for model_name in ["gemini-3.1-flash-image"]:
        try:
            print(f"[AssetFetcher] Trying multimodal image generation with {model_name}...")
            response = client.models.generate_content(
                model=model_name,
                contents=enhanced_prompt,
                config=types.GenerateContentConfig(
                    response_modalities=["IMAGE", "TEXT"]
                )
            )
            if response.candidates and response.candidates[0].content and response.candidates[0].content.parts:
                for part in response.candidates[0].content.parts:
                    if part.inline_data and part.inline_data.data:
                        output_path.write_bytes(part.inline_data.data)
                        print(f"[AssetFetcher] ✓ Successfully generated {model_name} vertical graphic: {output_path.name}")
                        return True
        except Exception as e:
            print(f"[AssetFetcher] {model_name} attempt note: {e}")

    return False


def fetch_all_broll_assets(
    clip_edl: ClipEDL,
    skip_broll: bool = False
) -> List[BRollInsert]:
    """
    Prepares B-roll overlays or dynamic speaker zooms.
    When ENABLE_AI_IMAGE_BROLL is False or skip_broll is True, immediately skips
    expensive AI image calls and relies on native Remotion DataViz/Kinetic primitives
    and rhythmic speaker punch-in zooms.
    """
    REMOTION_BROLL_DIR.mkdir(parents=True, exist_ok=True)
    active_brolls: List[BRollInsert] = []

    if not ENABLE_AI_IMAGE_BROLL:
        skip_broll = True
        print("[AssetFetcher] AI Image B-roll disabled (ENABLE_AI_IMAGE_BROLL=false). Utilizing native Remotion primitives & speaker punch-in zooms.")

    for idx, insert in enumerate(clip_edl.broll_inserts):
        if skip_broll:
            # Cleanly skip B-roll and fallback to punch-in zoom on speaker
            if insert.start_sec not in clip_edl.zoom_keyframes:
                clip_edl.zoom_keyframes.append(round(insert.start_sec, 1))
            continue

        filename = f"{clip_edl.clip_id}_broll_{idx + 1}.png"
        dest_path = REMOTION_BROLL_DIR / filename

        success = generate_gemini_illustrative_broll(insert.search_query, dest_path)

        if success and dest_path.exists() and dest_path.stat().st_size > 0:
            insert.local_path = f"broll/{filename}"
            active_brolls.append(insert)
        else:
            # Fallback cleanly: omit B-roll overlay and trigger dynamic punch-in zoom on the speaker
            print(f"[AssetFetcher] Clean fallback: B-roll graphic omitted for '{insert.search_query}'. Engaging speaker punch-in zoom at {insert.start_sec}s.")
            if insert.start_sec not in clip_edl.zoom_keyframes:
                clip_edl.zoom_keyframes.append(round(insert.start_sec, 1))

    # Keep zoom keyframes sorted and unique
    clip_edl.zoom_keyframes = sorted(list(set(clip_edl.zoom_keyframes)))

    # If all B-roll was skipped or omitted, ensure rhythmic dynamic punch-in zooms across speaker clip
    if not active_brolls:
        clip_duration = clip_edl.end_time - clip_edl.start_time
        t = 2.5
        while t < clip_duration - 2.0:
            if not any(abs(t - zk) < 3.0 for zk in clip_edl.zoom_keyframes):
                clip_edl.zoom_keyframes.append(round(t, 1))
            t += 6.0
        clip_edl.zoom_keyframes = sorted(list(set(clip_edl.zoom_keyframes)))

    return active_brolls


def track_speaker_faces_mediapipe(
    video_path: Path,
    output_json_path: Path,
    alpha: float = 0.08,
    deadband: float = 0.02
) -> List[FaceTrackFrame]:
    """
    Intelligent Face Tracking for Solo & Multi-Guest Podcasting / Gaming:
    1. Active Speaker Detection: Locks onto active speaker horizontal position.
    2. Hard Scene-Cut Reset: Detects camera angle cuts via OpenCV frame histogram delta.
    3. Automatic 2-Speaker Split-Screen: Detects two speakers on opposite sides of 16:9 frame.
    """
    print(f"[AssetFetcher] Running intelligent active-speaker face tracking on {video_path.name}...")
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        print(f"[AssetFetcher] Warning: Could not open {video_path}. Using center crop trajectory.")
        return [FaceTrackFrame(frame=0, time_sec=0.0, x=0.5, layout="single")]

    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS) or TARGET_FPS

    trajectory: List[FaceTrackFrame] = []
    smoothed_x = 0.5  # Start centered
    prev_hist = None

    # Initialize MediaPipe Face Detection
    use_mediapipe = False
    mp_corner_detection = None
    mp_full_detection = None
    try:
        import mediapipe as mp
        if hasattr(mp, 'solutions') and hasattr(mp.solutions, 'face_detection'):
            # Model 0: Short-range (< 2 meters) optimized for webcam face crops
            mp_corner_detection = mp.solutions.face_detection.FaceDetection(
                model_selection=0,
                min_detection_confidence=0.35
            )
            # Model 1: Full-range for wider whole-frame shots
            mp_full_detection = mp.solutions.face_detection.FaceDetection(
                model_selection=1,
                min_detection_confidence=0.40
            )
            use_mediapipe = True
    except Exception:
        use_mediapipe = False

    haar_frontal = None
    haar_profile = None
    try:
        models_dir = Path(__file__).resolve().parent / "models"
        models_dir.mkdir(parents=True, exist_ok=True)
        frontal_file = models_dir / "haarcascade_frontalface_default.xml"
        profile_file = models_dir / "haarcascade_profileface.xml"

        # Download models if missing
        if not frontal_file.exists():
            import urllib.request
            try:
                urllib.request.urlretrieve(
                    "https://raw.githubusercontent.com/opencv/opencv/4.x/data/haarcascades/haarcascade_frontalface_default.xml",
                    str(frontal_file)
                )
            except Exception:
                pass
        if not profile_file.exists():
            import urllib.request
            try:
                urllib.request.urlretrieve(
                    "https://raw.githubusercontent.com/opencv/opencv/4.x/data/haarcascades/haarcascade_profileface.xml",
                    str(profile_file)
                )
            except Exception:
                pass

        if frontal_file.exists():
            haar_frontal = cv2.CascadeClassifier(str(frontal_file))
        elif hasattr(cv2, 'data') and hasattr(cv2.data, 'haarcascades'):
            f_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
            if os.path.exists(f_path):
                haar_frontal = cv2.CascadeClassifier(f_path)

        if profile_file.exists():
            haar_profile = cv2.CascadeClassifier(str(profile_file))
        elif hasattr(cv2, 'data') and hasattr(cv2.data, 'haarcascades'):
            p_path = cv2.data.haarcascades + 'haarcascade_profileface.xml'
            if os.path.exists(p_path):
                haar_profile = cv2.CascadeClassifier(p_path)
    except Exception:
        pass

    frame_idx = 0
    corner_counts = {"top-left": 0, "top-right": 0, "bottom-left": 0, "bottom-right": 0}
    corner_boxes: Dict[str, List[Tuple[float, float, float, float]]] = {
        "top-left": [], "top-right": [], "bottom-left": [], "bottom-right": []
    }

    monitor = get_current_monitor()
    progress = create_progress()
    with progress:
        task_id = progress.add_task(f"Tracking speaker faces & scene cuts ({video_path.name})", total=max(total_frames, 1))
        while True:
            ret, frame = cap.read()
            if not ret:
                break

            if monitor and frame_idx % 30 == 0:
                pct = (frame_idx / max(total_frames, 1)) * 100.0
                monitor.ping(progress_pct=pct, status_text=f"Face tracking frame {frame_idx}/{total_frames}")

            h_frame, w_frame = frame.shape[:2]
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

            # 1. Hard Scene-Cut Detection via Histogram Correlation
            hist = cv2.calcHist([gray], [0], None, [32], [0, 256])
            cv2.normalize(hist, hist)
            is_hard_cut = False
            if prev_hist is not None:
                sim = cv2.compareHist(prev_hist, hist, cv2.HISTCMP_CORREL)
                if sim < 0.65:
                    is_hard_cut = True
            prev_hist = hist

            detected_faces = []

            # 2. Native-Resolution 4-Corner Sub-Crop Face Detection (every 5th frame)
            if frame_idx % 5 == 0:
                corner_defs = [
                    ("top-right", int(w_frame * 0.62), 0, w_frame, int(h_frame * 0.42)),
                    ("top-left", 0, 0, int(w_frame * 0.38), int(h_frame * 0.42)),
                    ("bottom-right", int(w_frame * 0.62), int(h_frame * 0.58), w_frame, h_frame),
                    ("bottom-left", 0, int(h_frame * 0.58), int(w_frame * 0.38), h_frame),
                ]
                for c_name, cx1, cy1, cx2, cy2 in corner_defs:
                    crop = frame[cy1:cy2, cx1:cx2]
                    ch, cw = crop.shape[:2]
                    if cw < 30 or ch < 30:
                        continue

                    found_corner_face = False
                    if use_mediapipe and mp_corner_detection is not None:
                        try:
                            rgb_crop = cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)
                            c_res = mp_corner_detection.process(rgb_crop)
                            if c_res and c_res.detections:
                                for det in c_res.detections:
                                    r_box = det.location_data.relative_bounding_box
                                    bx = int(max(0, cx1 + r_box.xmin * cw))
                                    by = int(max(0, cy1 + r_box.ymin * ch))
                                    bw = int(min(w_frame - bx, r_box.width * cw))
                                    bh = int(min(h_frame - by, r_box.height * ch))
                                    if bw > 15 and bh > 15:
                                        norm_box = (bx / w_frame, by / h_frame, bw / w_frame, bh / h_frame)
                                        corner_counts[c_name] += 1
                                        corner_boxes[c_name].append(norm_box)
                                        found_corner_face = True
                                        detected_faces.append({
                                            "x_center": (bx + bw / 2.0) / w_frame,
                                            "y_center": (by + bh / 2.0) / h_frame,
                                            "bbox": (bx, by, bw, bh),
                                            "norm_box": norm_box
                                        })
                        except Exception:
                            pass

                    if not found_corner_face:
                        crop_gray = gray[cy1:cy2, cx1:cx2]
                        # Downscale 2x for fast Haar cascade evaluation
                        ch_small, cw_small = max(1, ch // 2), max(1, cw // 2)
                        crop_small = cv2.resize(crop_gray, (cw_small, ch_small))
                        h_faces = []
                        if haar_frontal is not None:
                            try:
                                h_faces = haar_frontal.detectMultiScale(crop_small, scaleFactor=1.12, minNeighbors=3, minSize=(15, 15))
                            except Exception:
                                h_faces = []
                        if len(h_faces) == 0 and haar_profile is not None:
                            try:
                                h_faces = haar_profile.detectMultiScale(crop_small, scaleFactor=1.12, minNeighbors=3, minSize=(15, 15))
                            except Exception:
                                h_faces = []

                        for (hx, hy, hw, hh) in h_faces:
                            bx = cx1 + int(hx * 2)
                            by = cy1 + int(hy * 2)
                            bw = int(hw * 2)
                            bh = int(hh * 2)
                            norm_box = (bx / w_frame, by / h_frame, bw / w_frame, bh / h_frame)
                            corner_counts[c_name] += 1
                            corner_boxes[c_name].append(norm_box)
                            found_corner_face = True
                            detected_faces.append({
                                "x_center": (bx + bw / 2.0) / w_frame,
                                "y_center": (by + bh / 2.0) / h_frame,
                                "bbox": (bx, by, bw, bh),
                                "norm_box": norm_box
                            })
                            break

                    if found_corner_face:
                        break

            # 3. Full-Frame Detection for standard / podcast speakers
            if not detected_faces and use_mediapipe and mp_full_detection is not None:
                try:
                    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    results = mp_full_detection.process(rgb_frame)
                    if results and results.detections:
                        for det in results.detections:
                            bbox = det.location_data.relative_bounding_box
                            bx = int(max(0, bbox.xmin * w_frame))
                            by = int(max(0, bbox.ymin * h_frame))
                            bw = int(min(w_frame - bx, bbox.width * w_frame))
                            bh = int(min(h_frame - by, bbox.height * h_frame))
                            x_center = bbox.xmin + (bbox.width / 2.0)
                            y_center = bbox.ymin + (bbox.height / 2.0)
                            if bw > 20 and bh > 20:
                                detected_faces.append({
                                    "x_center": x_center,
                                    "y_center": y_center,
                                    "bbox": (bx, by, bw, bh),
                                    "norm_box": (bbox.xmin, bbox.ymin, bbox.width, bbox.height)
                                })
                except Exception:
                    pass

            if not detected_faces and frame_idx % 5 == 0 and haar_frontal is not None:
                try:
                    small_gray = cv2.resize(gray, (640, 360))
                    faces = haar_frontal.detectMultiScale(small_gray, scaleFactor=1.2, minNeighbors=4, minSize=(30, 30))
                    for (x, y, w, h) in faces:
                        x_center = (x + w / 2.0) / 640.0
                        y_center = (y + h / 2.0) / 360.0
                        detected_faces.append({
                            "x_center": x_center,
                            "y_center": y_center,
                            "bbox": (int(x * (w_frame / 640.0)), int(y * (h_frame / 360.0)), int(w * (w_frame / 640.0)), int(h * (h_frame / 360.0))),
                            "norm_box": (x / 640.0, y / 360.0, w / 640.0, h / 360.0)
                        })
                except Exception:
                    pass

            # 4. Active Speaker Selection & Split-Screen Decision
            layout = "single"
            split_top_x = None
            split_bottom_x = None
            chosen_x = None

            if len(detected_faces) >= 2:
                detected_faces.sort(key=lambda f: f["x_center"])
                left_face = detected_faces[0]
                right_face = detected_faces[-1]

                if left_face["x_center"] < 0.45 and right_face["x_center"] > 0.55:
                    layout = "split"
                    split_top_x = round(max(0.15, min(left_face["x_center"], 0.85)), 4)
                    split_bottom_x = round(max(0.15, min(right_face["x_center"], 0.85)), 4)
                    chosen_x = (split_top_x + split_bottom_x) / 2.0
                else:
                    chosen_x = max(detected_faces, key=lambda f: f["bbox"][2] * f["bbox"][3])["x_center"]
            elif len(detected_faces) == 1:
                chosen_x = detected_faces[0]["x_center"]

            # 5. Smoothing Filter with Scene-Cut Instant Snap
            if chosen_x is not None:
                clamped_x = max(0.15, min(chosen_x, 0.85))
                if is_hard_cut:
                    smoothed_x = clamped_x
                else:
                    if abs(clamped_x - smoothed_x) > deadband:
                        smoothed_x = (alpha * clamped_x) + ((1.0 - alpha) * smoothed_x)

            trajectory.append(
                FaceTrackFrame(
                    frame=frame_idx,
                    time_sec=round(frame_idx / fps, 3),
                    x=round(float(smoothed_x), 4),
                    layout=layout,
                    split_top_x=split_top_x,
                    split_bottom_x=split_bottom_x
                )
            )
            frame_idx += 1
            if frame_idx % 4 == 0 or frame_idx == total_frames:
                progress.update(task_id, completed=frame_idx)

        progress.update(task_id, completed=max(total_frames, frame_idx))

    cap.release()
    if mp_corner_detection:
        try:
            mp_corner_detection.close()
        except Exception:
            pass
    if mp_full_detection:
        try:
            mp_full_detection.close()
        except Exception:
            pass

    # 6. Evaluate Gaming Facecam Presence across sampled frames
    total_sampled = max(len([f for f in trajectory if f.frame % 5 == 0]), 1)
    dominant_corner = max(corner_counts, key=corner_counts.get)
    corner_hit_count = corner_counts[dominant_corner]
    corner_hit_ratio = corner_hit_count / total_sampled

    has_facecam = False
    facecam_corner = None
    facecam_box = None

    if corner_hit_ratio >= 0.12 or corner_hit_count >= 4:
        has_facecam = True
        facecam_corner = dominant_corner
        boxes = corner_boxes[dominant_corner]
        avg_bx = sum(b[0] for b in boxes) / len(boxes)
        avg_by = sum(b[1] for b in boxes) / len(boxes)
        avg_bw = sum(b[2] for b in boxes) / len(boxes)
        avg_bh = sum(b[3] for b in boxes) / len(boxes)

        # Centered target box target_w = 0.28, target_h = 0.32 centered on detected face
        target_w = 0.28
        target_h = 0.32
        face_center_x = avg_bx + (avg_bw / 2.0)
        face_center_y = avg_by + (avg_bh / 2.0)
        box_x = max(0.0, min(1.0 - target_w, face_center_x - (target_w / 2.0)))
        box_y = max(0.0, min(1.0 - target_h, face_center_y - (target_h / 2.0)))
        facecam_box = [round(box_x, 4), round(box_y, 4), target_w, target_h]
        print(f"[AssetFetcher] ✓ Gaming facecam detected in {facecam_corner} ({corner_hit_count}/{total_sampled} sampled frames, {corner_hit_ratio*100:.1f}%). Box: {facecam_box}")
    else:
        print(f"[AssetFetcher] No consistent corner facecam detected (max hit: {dominant_corner} at {corner_hit_count}/{total_sampled} frames = {corner_hit_ratio*100:.1f}%). Using full-bleed framing.")

    for f in trajectory:
        f.has_facecam = has_facecam
        f.facecam_corner = facecam_corner
        f.facecam_box = facecam_box

    # Save face tracking trajectory to JSON
    with open(output_json_path, "w", encoding="utf-8") as f:
        json.dump([item.model_dump() for item in trajectory], f, indent=2)

    split_count = sum(1 for f in trajectory if f.layout == "split")
    print(f"[AssetFetcher] Tracked {len(trajectory)} frames ({split_count} split-screen frames). Output saved to {output_json_path.name}")
    return trajectory
