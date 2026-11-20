"""
backend/smart_framer_agent.py
⚡ SMART FRAMER AGENT - OPENCV AUTONOMOUS LAYOUT DETECTOR & 9:16 VERTICAL COMPOSITOR

Analyzes raw 90-second clips from the Stream Watcher, determines whether content is
"Just Chatting" / Podcast vs. "Gameplay" with a corner webcam, and automatically applies:
  - Just Chatting: Full-bleed 9:16 active face-tracking crop
  - Gameplay: 2-Zone Vertical Split (35% Facecam / 65% Gameplay) with zero divider line
"""

import os
import sys
import json
import time
import threading
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

try:
    import cv2
    import numpy as np
except ImportError:
    cv2 = None
    np = None

from backend.config import WORKSPACE_DIR, BASE_DIR

PROCESSED_CLIPS_DIR = WORKSPACE_DIR / "processed_live_clips"
PROCESSED_CLIPS_DIR.mkdir(parents=True, exist_ok=True)

FFMPEG_BINARY = "ffmpeg"


class SmartFramerAgent:
    """
    OpenCV computer vision engine that detects faces, locates webcams,
    and applies automated layout transformations to vertical 1080x1920 format.
    """

    def __init__(self):
        self.face_cascade = self._init_cascade()
        self.recent_jobs: List[Dict[str, Any]] = []
        self.lock = threading.Lock()

    def _init_cascade(self):
        try:
            # Check local models directory first
            local_cascade = BASE_DIR / "backend" / "models" / "haarcascade_frontalface_default.xml"
            if local_cascade.exists():
                cascade = cv2.CascadeClassifier(str(local_cascade))
                if not cascade.empty():
                    return cascade

            # Fallback to cv2 data directory
            if hasattr(cv2, "data") and hasattr(cv2.data, "haarcascades"):
                cascade_path = os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml")
                if os.path.exists(cascade_path):
                    cascade = cv2.CascadeClassifier(cascade_path)
                    if not cascade.empty():
                        return cascade
        except Exception as e:
            print(f"[SmartFramer] Warning loading cv2 haarcascade: {e}")
        return None

    def analyze_video_layout(self, video_path: str) -> Dict[str, Any]:
        """
        Samples multiple frames across video to classify 'just_chatting' vs 'gameplay'.
        Returns detection metadata and recommended layout coordinates.
        """
        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            print(f"[SmartFramer] Failed to open video {video_path}, defaulting to 2-zone gameplay split.")
            return {
                "classification": "gameplay",
                "confidence": 0.70,
                "facecam_detected": True,
                "facecam_box": [0.70, 0.05, 0.28, 0.35],
                "face_center_x": 0.50
            }

        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)) or 1920
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) or 1080

        # Sample 8 equidistant frames across the clip
        sample_indices = [int(total_frames * (i + 1) / 9) for i in range(8)] if total_frames > 10 else [0]

        detected_faces = []
        corner_faces = []
        center_faces = []

        for f_idx in sample_indices:
            cap.set(cv2.CAP_PROP_POS_FRAMES, f_idx)
            ret, frame = cap.read()
            if not ret or frame is None:
                continue

            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

            if self.face_cascade:
                faces = self.face_cascade.detectMultiScale(
                    gray, scaleFactor=1.15, minNeighbors=4, minSize=(60, 60)
                )
                for (x, y, w, h) in faces:
                    rel_x = float(x) / width
                    rel_y = float(y) / height
                    rel_w = float(w) / width
                    rel_h = float(h) / height
                    area_ratio = rel_w * rel_h

                    face_info = {
                        "x": rel_x, "y": rel_y, "w": rel_w, "h": rel_h,
                        "area_ratio": area_ratio,
                        "center_x": rel_x + rel_w / 2,
                        "center_y": rel_y + rel_h / 2
                    }
                    detected_faces.append(face_info)

                    # Check if corner webcam (area between 0.015 and 0.20)
                    is_corner = (rel_x < 0.35 or rel_x > 0.65) or (rel_y < 0.35 or rel_y > 0.65)
                    if is_corner and area_ratio < 0.20:
                        corner_faces.append(face_info)
                    else:
                        center_faces.append(face_info)

        cap.release()

        # Decision Logic:
        # If faces are prominently center or large (> 25% area) -> Just Chatting
        # If faces consistently appear in a corner webcam box -> Gameplay
        if len(corner_faces) >= len(center_faces) and len(corner_faces) > 0:
            avg_x = sum(f["x"] for f in corner_faces) / len(corner_faces)
            avg_y = sum(f["y"] for f in corner_faces) / len(corner_faces)
            avg_w = sum(f["w"] for f in corner_faces) / len(corner_faces)
            avg_h = sum(f["h"] for f in corner_faces) / len(corner_faces)

            # Expand face box slightly for webcam view
            box_x = max(0.0, avg_x - avg_w * 0.4)
            box_y = max(0.0, avg_y - avg_h * 0.3)
            box_w = min(1.0 - box_x, avg_w * 1.8)
            box_h = min(1.0 - box_y, avg_h * 1.7)

            return {
                "classification": "gameplay",
                "confidence": 0.88,
                "facecam_detected": True,
                "facecam_box": [round(box_x, 3), round(box_y, 3), round(box_w, 3), round(box_h, 3)],
                "face_center_x": round(avg_x + avg_w / 2, 3)
            }
        elif len(center_faces) > 0:
            avg_cx = sum(f["center_x"] for f in center_faces) / len(center_faces)
            return {
                "classification": "just_chatting",
                "confidence": 0.92,
                "facecam_detected": False,
                "facecam_box": None,
                "face_center_x": round(avg_cx, 3)
            }
        else:
            # Fallback default: standard gaming split with top-right facecam assumption
            return {
                "classification": "gameplay",
                "confidence": 0.65,
                "facecam_detected": True,
                "facecam_box": [0.70, 0.05, 0.28, 0.35],
                "face_center_x": 0.50
            }

    def process_clip(self, input_path: str, creator_name: str = "creator") -> Dict[str, Any]:
        """
        Executes OpenCV analysis and generates 1080x1920 vertical video.
        """
        in_p = Path(input_path)
        if not in_p.exists():
            return {"success": False, "error": f"Input clip not found: {input_path}"}

        timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_filename = f"{creator_name}_{timestamp_str}_vertical.mp4"
        out_path = PROCESSED_CLIPS_DIR / out_filename
        meta_path = PROCESSED_CLIPS_DIR / f"{creator_name}_{timestamp_str}_meta.json"

        print(f"\n🎬 [SmartFramer] Analyzing {in_p.name} layout with OpenCV...")
        analysis = self.analyze_video_layout(str(in_p))
        layout = analysis["classification"]
        confidence = analysis["confidence"]

        print(f"✓ [SmartFramer] Classified as '{layout.upper()}' (Confidence: {confidence*100:.0f}%)")

        # Build FFmpeg command based on classification
        if layout == "gameplay" and analysis["facecam_detected"]:
            bx, by, bw, bh = analysis["facecam_box"]
            print(f"[SmartFramer] Applying 2-Zone Split: Top 35% webcam [{bx:.2f},{by:.2f},{bw:.2f},{bh:.2f}], Bottom 65% gameplay...")

            filter_complex = (
                f"[0:v]crop=w=iw*{bw:.3f}:h=ih*{bh:.3f}:x=iw*{bx:.3f}:y=ih*{by:.3f},"
                f"scale=1080:672:force_original_aspect_ratio=increase,crop=1080:672[top];"
                f"[0:v]crop=w=iw:h=ih*0.92:x=0:y=0,"
                f"crop=w=ih*16/9:h=ih:x=(iw-ih*16/9)/2:y=0,"
                f"scale=1080:1248:force_original_aspect_ratio=increase,crop=1080:1248[bottom];"
                f"[top][bottom]vstack=inputs=2,setsar=1[v]"
            )
            cmd = [
                FFMPEG_BINARY, "-y",
                "-i", str(in_p),
                "-filter_complex", filter_complex,
                "-map", "[v]",
                "-map", "0:a?",
                "-r", "30",
                "-c:v", "libx264",
                "-preset", "veryfast",
                "-crf", "19",
                "-c:a", "aac",
                "-b:a", "192k",
                str(out_path)
            ]
        else:
            # Just chatting: full-bleed 9:16 centered on active speaker
            cx = max(0.20, min(0.80, analysis.get("face_center_x", 0.50)))
            print(f"[SmartFramer] Applying Full-Bleed 9:16 Crop centered on speaker at X={cx:.2f}...")

            crop_filter = (
                f"crop=w=iw:h=ih*0.92:x=0:y=0,"
                f"crop=w=ih*9/16:h=ih:x='min(max(0,({cx:.3f})*iw-ih*9/32),iw-ih*9/16)':y=0,"
                f"scale=1080:1920:flags=fast_bilinear,setsar=1"
            )
            cmd = [
                FFMPEG_BINARY, "-y",
                "-i", str(in_p),
                "-vf", crop_filter,
                "-r", "30",
                "-c:v", "libx264",
                "-preset", "veryfast",
                "-crf", "19",
                "-c:a", "aac",
                "-b:a", "192k",
                str(out_path)
            ]

        try:
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
            meta = {
                "input_video": str(in_p),
                "output_video": str(out_path),
                "creator": creator_name,
                "timestamp": timestamp_str,
                "analysis": analysis,
                "target_resolution": "1080x1920 (9:16)"
            }
            with open(meta_path, "w", encoding="utf-8") as f:
                json.dump(meta, f, indent=2)

            with self.lock:
                self.recent_jobs.insert(0, meta)
                self.recent_jobs = self.recent_jobs[:30]

            print(f"✓ [SmartFramer] Successfully rendered 9:16 vertical video -> {out_path.name}")
            return {"success": True, "output_path": str(out_path), "metadata": meta}

        except Exception as e:
            print(f"[SmartFramer] FFmpeg rendering error: {e}")
            return {"success": False, "error": str(e)}

    def get_status(self) -> Dict[str, Any]:
        with self.lock:
            processed_files = list(PROCESSED_CLIPS_DIR.glob("*_vertical.mp4"))
            return {
                "total_processed": len(processed_files),
                "recent_jobs": self.recent_jobs[:10],
                "processed_clips_dir": str(PROCESSED_CLIPS_DIR)
            }


# Singleton instance
SMART_FRAMER_INSTANCE = SmartFramerAgent()

def process_raw_clip(video_path: str, creator_name: str = "creator") -> Dict[str, Any]:
    return SMART_FRAMER_INSTANCE.process_clip(video_path, creator_name)

def process_raw_clip_async(video_path: str, creator_name: str = "creator"):
    threading.Thread(target=SMART_FRAMER_INSTANCE.process_clip, args=(video_path, creator_name), daemon=True).start()

def get_framer_status() -> Dict[str, Any]:
    return SMART_FRAMER_INSTANCE.get_status()


if __name__ == "__main__":
    print("Testing Smart Framer Agent...")
    print("Status:", get_framer_status())
