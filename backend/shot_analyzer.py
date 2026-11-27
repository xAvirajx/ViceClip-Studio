"""
backend/shot_analyzer.py
================================================================================
VICECLIP v4 MASTER REBUILD — Temporal-Lock Shot & Stationary Webcam Engine
================================================================================
Real computer-vision analysis for every candidate clip:
  1. Fast 5 fps (0.20s step) clip-window probing via FFmpeg local slice so dark
     runs (> 0.35s) and static/dimmed loading slates (> 2.0s) are caught cleanly.
  2. Strict Mathematical Definition of a Real Streamer Webcam PIP:
     a) Corner/Edge Anchor: Sharp rectangular box verified via Sobel edge gradients,
        anchored in outer corner/edge (left < 18% or right > 82%, area 3% to 25%).
     b) Temporal Stationarity (>= 4.0s lock): Same box (delta <= 16px) persists
        continuously for >= 4.0s.
     c) Persistent Human Face Inside Fixed Box: MediaPipe BlazeFace (conf >= 0.65)
        detects face inside that locked rectangle in >= 60% of sampled frames.
     d) Visual Independence: Top-40% vs bottom-60% normalized cross-correlation <= 0.40.
  3. Clean 4-Mode Layout Classifier:
     - DEAD_SCREEN: Solid dark screens (luma < 14) lasting > 0.35s.
     - DEAD_OR_MENU_CUT: Static UI/settings menus or dimmed static loading slates
       (center-ROI 60% frame-diff < 3.5 across > 2.0s, or purple UI menu).
     - FULL_CAMERA: Real-life camera shot with centered human face (w >= 9%,
       conf >= 0.68, 0.20 <= cx <= 0.80) continuously for >= 2.0s.
     - GAMEPLAY_WITH_WEBCAM_PIP: Verified stationary corner webcam (6px inward inset).
     - GAMEPLAY_ONLY: Default for webcam-free gameplay (full-bleed 9:16 + 13% bottom crop).
================================================================================
"""

import os
import sys
import subprocess
import uuid
from pathlib import Path
from dataclasses import dataclass
from enum import Enum
from typing import Dict, Any, List, Optional, Tuple, Union

import cv2
import numpy as np

_ROOT_DIR = Path(__file__).resolve().parent.parent
if str(_ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(_ROOT_DIR))

from backend.config import BASE_DIR, FFMPEG_BINARY, FFPROBE_BINARY, WORKSPACE_DIR

MODEL_BLAZEFACE = BASE_DIR / "backend" / "models" / "blaze_face_short_range.tflite"


class ShotLayoutType(str, Enum):
    DEAD_SCREEN = "DEAD_SCREEN"
    DEAD_OR_MENU_CUT = "DEAD_OR_MENU_CUT"
    FULL_CAMERA = "FULL_CAMERA"
    GAMEPLAY_WITH_WEBCAM_PIP = "GAMEPLAY_WITH_WEBCAM_PIP"
    GAMEPLAY_ONLY_NO_WEBCAM = "GAMEPLAY_ONLY_NO_WEBCAM"
    GAMEPLAY_ONLY = "GAMEPLAY_ONLY"


@dataclass
class CornerWebcamBox:
    x: int
    y: int
    w: int
    h: int
    confidence: float
    frame_width: int
    frame_height: int
    inward_inset_px: int = 6
    temporal_lock_sec: float = 4.0

    @property
    def area_ratio(self) -> float:
        total_area = float(self.frame_width * self.frame_height)
        if total_area <= 0:
            return 0.0
        return float(self.w * self.h) / total_area

    @property
    def safe_x(self) -> int:
        return max(0, self.x + self.inward_inset_px)

    @property
    def safe_y(self) -> int:
        return max(0, self.y + self.inward_inset_px)

    @property
    def safe_w(self) -> int:
        max_w = self.frame_width - self.safe_x
        return max(16, min(self.w - 2 * self.inward_inset_px, max_w))

    @property
    def safe_h(self) -> int:
        max_h = self.frame_height - self.safe_y
        return max(16, min(self.h - 2 * self.inward_inset_px, max_h))

    @property
    def crop_filter(self) -> str:
        return f"crop={self.safe_w}:{self.safe_h}:{self.safe_x}:{self.safe_y}"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "x": self.x,
            "y": self.y,
            "w": self.w,
            "h": self.h,
            "safe_x": self.safe_x,
            "safe_y": self.safe_y,
            "safe_w": self.safe_w,
            "safe_h": self.safe_h,
            "inward_inset_px": self.inward_inset_px,
            "frame_width": self.frame_width,
            "frame_height": self.frame_height,
            "confidence": round(self.confidence, 3),
            "area_ratio": round(self.area_ratio, 4),
            "temporal_lock_sec": round(self.temporal_lock_sec, 2),
        }


@dataclass
class ShotClassification:
    start_sec: float
    end_sec: float
    duration_sec: float
    layout_type: ShotLayoutType
    mean_brightness: float
    motion_variance: float
    has_face: bool
    face_count: int
    webcam_box: Optional[CornerWebcamBox] = None
    center_face_box: Optional[Dict[str, Any]] = None
    similarity_score: float = 0.0
    action_notes: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "start_sec": round(self.start_sec, 3),
            "end_sec": round(self.end_sec, 3),
            "duration_sec": round(self.duration_sec, 3),
            "layout_type": self.layout_type.value,
            "mean_brightness": round(self.mean_brightness, 2),
            "motion_variance": round(self.motion_variance, 4),
            "has_face": self.has_face,
            "face_count": self.face_count,
            "webcam_box": self.webcam_box.to_dict() if self.webcam_box else None,
            "center_face_box": self.center_face_box,
            "similarity_score": round(self.similarity_score, 4),
            "action_notes": self.action_notes,
        }


class DuplicateFrameError(Exception):
    """Raised when duplicate or stacked gameplay frames exceed the 0.40 similarity threshold."""
    pass


def compute_split_similarity(
    frame_or_top: np.ndarray,
    bottom_crop: Optional[np.ndarray] = None
) -> float:
    """
    Computes normalized cross-correlation between top 40% and bottom 60% crops.
    If similarity > 0.40, the two crops are considered near-duplicate stacked gameplay.
    """
    if bottom_crop is None:
        h, w = frame_or_top.shape[:2]
        top_crop = frame_or_top[0:int(h * 0.40), 0:w]
        bottom_crop = frame_or_top[int(h * 0.40):h, 0:w]
    else:
        top_crop = frame_or_top

    if top_crop is None or bottom_crop is None or top_crop.size == 0 or bottom_crop.size == 0:
        return 0.0

    target_dim = (128, 128)
    try:
        top_resized = cv2.resize(top_crop, target_dim, interpolation=cv2.INTER_AREA)
        bot_resized = cv2.resize(bottom_crop, target_dim, interpolation=cv2.INTER_AREA)

        top_gray = cv2.cvtColor(top_resized, cv2.COLOR_BGR2GRAY) if len(top_resized.shape) == 3 else top_resized
        bot_gray = cv2.cvtColor(bot_resized, cv2.COLOR_BGR2GRAY) if len(bot_resized.shape) == 3 else bot_resized

        top_f = top_gray.astype(np.float32)
        bot_f = bot_gray.astype(np.float32)

        top_f -= np.mean(top_f)
        bot_f -= np.mean(bot_f)

        std_top = float(np.std(top_f))
        std_bot = float(np.std(bot_f))

        if std_top < 1e-4 or std_bot < 1e-4:
            return 0.0

        corr = float(np.mean((top_f / std_top) * (bot_f / std_bot)))
        return max(-1.0, min(1.0, corr))
    except Exception as e:
        print(f"[compute_split_similarity] Error: {e}")
        return 0.0


def assert_split_not_duplicate(frame: np.ndarray, threshold: float = 0.40) -> float:
    """Raises DuplicateFrameError if top 40% vs bottom 60% correlation > threshold."""
    sim = compute_split_similarity(frame)
    if sim > threshold:
        raise DuplicateFrameError(
            f"Mathematical Duplicate-Frame Guard Violation: top 40% and bottom 60% correlation {sim:.4f} > {threshold:.2f}!"
        )
    return sim


def verify_rectangular_pip_edges(bgr_frame: np.ndarray, box: Tuple[int, int, int, int]) -> bool:
    """Verifies sharp rectangular PIP border edges using Sobel gradient magnitude."""
    x, y, w, h = box
    fh, fw = bgr_frame.shape[:2]
    if x < 0 or y < 0 or x + w > fw or y + h > fh or w < 30 or h < 30:
        return False

    gray = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2GRAY)
    sobelx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    sobely = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    mag = cv2.magnitude(sobelx, sobely)

    boundary_mask = np.zeros((fh, fw), dtype=np.uint8)
    cv2.rectangle(boundary_mask, (x, y), (x + w, y + h), 255, 3)

    inner_mask = np.zeros((fh, fw), dtype=np.uint8)
    if w > 20 and h > 20:
        cv2.rectangle(inner_mask, (x + 8, y + 8), (x + w - 8, y + h - 8), 255, -1)

    mean_boundary_edge = float(np.mean(mag[boundary_mask > 0])) if np.sum(boundary_mask) > 0 else 0.0
    mean_inner_edge = float(np.mean(mag[inner_mask > 0])) if np.sum(inner_mask) > 0 else 0.0

    return (mean_boundary_edge >= 24.0) or (mean_boundary_edge > mean_inner_edge * 1.35)


def _center_roi_gray(bgr_frame: np.ndarray) -> np.ndarray:
    """Returns center 60% ROI grayscale image (y in 20%..80%, x in 20%..80%)."""
    h, w = bgr_frame.shape[:2]
    gray = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2GRAY)
    return gray[int(h * 0.20):int(h * 0.80), int(w * 0.20):int(w * 0.80)]


class ShotAnalyzer:
    """
    Temporal-Lock Shot & Webcam Engine (v4 Master Rebuild).
    """

    def __init__(self):
        self._mp_detector = self._init_blazeface()

    def _init_blazeface(self):
        if not MODEL_BLAZEFACE.exists():
            print(f"[ShotAnalyzer] BlazeFace model not found at {MODEL_BLAZEFACE}")
            return None
        try:
            from mediapipe.tasks import python
            from mediapipe.tasks.python import vision
            base_options = python.BaseOptions(model_asset_path=str(MODEL_BLAZEFACE.resolve()))
            options = vision.FaceDetectorOptions(
                base_options=base_options,
                min_detection_confidence=0.65,
            )
            return vision.FaceDetector.create_from_options(options)
        except Exception as ex:
            print(f"[ShotAnalyzer] BlazeFace init warning: {ex}")
            return None

    def detect_faces(self, bgr_frame: np.ndarray, min_conf: float = 0.65) -> List[Dict[str, Any]]:
        """Detects faces in BGR frame using MediaPipe BlazeFace with strict confidence >= min_conf."""
        h, w = bgr_frame.shape[:2]
        detected: List[Dict[str, Any]] = []

        if self._mp_detector is not None:
            try:
                import mediapipe as mp
                rgb = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB)
                mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                res = self._mp_detector.detect(mp_image)
                if res.detections:
                    for d in res.detections:
                        score = float(d.categories[0].score) if d.categories else 0.0
                        if score < min_conf:
                            continue
                        bb = d.bounding_box
                        bx = max(0, int(bb.origin_x))
                        by = max(0, int(bb.origin_y))
                        bw = min(w - bx, int(bb.width))
                        bh = min(h - by, int(bb.height))
                        if bw >= 24 and bh >= 24:
                            detected.append({
                                "x": bx,
                                "y": by,
                                "w": bw,
                                "h": bh,
                                "score": score,
                                "detector": "blazeface",
                            })
            except Exception:
                pass

        return detected

    def evaluate_webcam_temporal_stationarity(
        self,
        sampled_frames_with_times: List[Tuple[float, np.ndarray]],
        frame_w: int,
        frame_h: int
    ) -> List[Tuple[float, float, CornerWebcamBox]]:
        """
        Identifies verified stationary corner webcam boxes persisting at the same
        coordinates (delta <= 16px) for >= 4.0 consecutive seconds with BlazeFace
        confidence >= 0.65 in >= 60% of frames and top/bottom correlation <= 0.40.
        """
        # Subsample to ~2 fps (every 0.5s) for webcam stationarity lock
        sub_2fps: List[Tuple[float, np.ndarray]] = []
        last_t = -10.0
        for t, frame in sampled_frames_with_times:
            if t - last_t >= 0.45:
                sub_2fps.append((t, frame))
                last_t = t

        if len(sub_2fps) < 8:
            return []

        verified_windows: List[Tuple[float, float, CornerWebcamBox]] = []
        total_area = float(frame_w * frame_h)

        frame_detections: List[Tuple[float, np.ndarray, List[Dict[str, Any]]]] = []
        for t, frame in sub_2fps:
            faces = self.detect_faces(frame, min_conf=0.65)
            valid_corner_faces = []
            for fc in faces:
                cx = fc["x"] + fc["w"] / 2.0
                cy = fc["y"] + fc["h"] / 2.0
                norm_cx = cx / frame_w

                if not ((norm_cx < 0.18) or (norm_cx > 0.82)):
                    continue

                box_w = int(fc["w"] * 1.6)
                box_h = int(fc["h"] * 1.6)
                bx = max(0, int(cx - box_w / 2.0))
                by = max(0, int(cy - box_h / 2.0))
                box_w = min(frame_w - bx, box_w)
                box_h = min(frame_h - by, box_h)

                area_ratio = (box_w * box_h) / total_area
                if not (0.03 <= area_ratio <= 0.25):
                    continue

                if not verify_rectangular_pip_edges(frame, (bx, by, box_w, box_h)):
                    continue

                valid_corner_faces.append({
                    "box": (bx, by, box_w, box_h),
                    "conf": fc["score"],
                    "face": fc,
                })

            frame_detections.append((t, frame, valid_corner_faces))

        n = len(frame_detections)
        i = 0
        while i <= n - 8:
            anchor_candidates = frame_detections[i][2]
            found_lock = False

            for cand in anchor_candidates:
                abx, aby, abw, abh = cand["box"]
                match_count = 1
                locked_end_idx = i

                for j in range(i + 1, min(n, i + 40)):
                    _, _, j_cands = frame_detections[j]
                    has_match = False
                    for jc in j_cands:
                        jbx, jby, jbw, jbh = jc["box"]
                        if (
                            abs(jbx - abx) <= 16
                            and abs(jby - aby) <= 16
                            and abs(jbw - abw) <= 24
                            and abs(jbh - abh) <= 24
                        ):
                            has_match = True
                            match_count += 1
                            break
                    if has_match:
                        locked_end_idx = j
                    else:
                        if j - locked_end_idx > 2:
                            break

                duration = frame_detections[locked_end_idx][0] - frame_detections[i][0]
                total_frames_in_span = locked_end_idx - i + 1

                if duration >= 4.0 and (match_count / max(1, total_frames_in_span)) >= 0.60:
                    start_t = frame_detections[i][0]
                    end_t = frame_detections[locked_end_idx][0]
                    mid_frame = frame_detections[i + total_frames_in_span // 2][1]
                    corr = compute_split_similarity(mid_frame)
                    if corr <= 0.40:
                        webcam_box = CornerWebcamBox(
                            x=abx, y=aby, w=abw, h=abh,
                            confidence=cand["conf"],
                            frame_width=frame_w,
                            frame_height=frame_h,
                            inward_inset_px=6,
                            temporal_lock_sec=duration,
                        )
                        verified_windows.append((start_t, end_t, webcam_box))
                        found_lock = True
                        i = locked_end_idx + 1
                        break

            if not found_lock:
                i += 1

        return verified_windows

    def _sample_clip_frames_5fps(
        self,
        video_path: Path,
        start_sec: float,
        end_sec: float,
    ) -> Tuple[List[Tuple[float, np.ndarray]], int, int]:
        """
        Extracts a fast 5 fps (0.20s step) probe slice using FFmpeg so seeking
        far into large 60fps VODs never hangs OpenCV.
        """
        dur = max(0.5, end_sec - start_sec)
        temp_dir = WORKSPACE_DIR / "temp"
        temp_dir.mkdir(parents=True, exist_ok=True)
        probe_mp4 = temp_dir / f"_shot_probe_{uuid.uuid4().hex[:8]}.mp4"

        samples: List[Tuple[float, np.ndarray]] = []
        frame_w, frame_h = 1920, 1080
        try:
            cmd = [
                FFMPEG_BINARY, "-y",
                "-ss", f"{start_sec:.3f}",
                "-t", f"{dur:.3f}",
                "-i", str(video_path),
                "-an",
                "-vf", "fps=5",
                "-c:v", "libx264", "-preset", "ultrafast", "-crf", "24",
                str(probe_mp4),
            ]
            res = subprocess.run(cmd, capture_output=True, text=True)
            target_open = probe_mp4 if (res.returncode == 0 and probe_mp4.exists()) else video_path

            cap = cv2.VideoCapture(str(target_open))
            if not cap.isOpened():
                raise FileNotFoundError(f"Cannot open video for shot analysis: {video_path}")

            frame_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)) or 1920
            frame_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) or 1080

            if target_open == probe_mp4:
                idx = 0
                while True:
                    ret, frame = cap.read()
                    if not ret or frame is None:
                        break
                    t_global = start_sec + idx * 0.20
                    if t_global > end_sec + 0.05:
                        break
                    samples.append((t_global, frame))
                    idx += 1
            else:
                fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
                current_t = start_sec
                while current_t <= end_sec:
                    cap.set(cv2.CAP_PROP_POS_FRAMES, int(current_t * fps))
                    ret, frame = cap.read()
                    if not ret or frame is None:
                        break
                    samples.append((current_t, frame))
                    current_t += 0.20
            cap.release()
        finally:
            try:
                probe_mp4.unlink(missing_ok=True)
            except Exception:
                pass

        return samples, frame_w, frame_h

    def analyze_clip(
        self,
        video_path: Union[str, Path],
        start_sec: float,
        end_sec: float,
    ) -> List[ShotClassification]:
        """
        Analyzes video segment between start_sec and end_sec at 5 fps:
          - Detects DEAD_SCREEN runs (luma < 14 lasting > 0.35s).
          - Detects static/dimmed loading slates (center-ROI 60% diff < 3.5 for > 2.0s) & purple UI menus.
          - Detects stationary corner webcam PIPs (>= 4.0s lock, 6px inset).
          - Detects FULL_CAMERA centered IRL faces (>= 2.0s, conf >= 0.68).
          - Classifies remaining gameplay as GAMEPLAY_ONLY.
        """
        src_p = Path(video_path)
        samples, frame_w, frame_h = self._sample_clip_frames_5fps(src_p, start_sec, end_sec)

        if not samples:
            return [
                ShotClassification(
                    start_sec=start_sec,
                    end_sec=end_sec,
                    duration_sec=max(0.1, end_sec - start_sec),
                    layout_type=ShotLayoutType.GAMEPLAY_ONLY,
                    mean_brightness=50.0,
                    motion_variance=5.0,
                    has_face=False,
                    face_count=0,
                    action_notes="No frames sampled -> Default GAMEPLAY_ONLY",
                )
            ]

        # Precompute per-frame metrics at 0.20s resolution
        n = len(samples)
        lumas: List[float] = []
        center_diffs: List[float] = []
        center_stds: List[float] = []
        edge_pcts: List[float] = []
        purple_ratios: List[float] = []
        prev_center: Optional[np.ndarray] = None

        for _, frame in samples:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            lumas.append(float(np.mean(gray)))

            c_roi = _center_roi_gray(frame)
            center_stds.append(float(np.std(c_roi)))
            edges = cv2.Canny(c_roi, 50, 150)
            edge_pcts.append(float(np.mean(edges > 0) * 100.0))

            if prev_center is not None:
                c_diff = float(np.mean(cv2.absdiff(c_roi, prev_center)))
            else:
                c_diff = 10.0
            center_diffs.append(c_diff)
            prev_center = c_roi

            hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
            purple_mask = cv2.inRange(hsv, (120, 30, 30), (170, 255, 255))
            purple_ratios.append(np.count_nonzero(purple_mask) / float(frame.shape[0] * frame.shape[1]))

        # Mark DEAD_SCREEN runs: luma < 14.0 lasting > 0.35s (>= 2 consecutive 0.20s frames)
        dead_mask = [False] * n
        dead_reasons = [""] * n

        i = 0
        while i < n:
            if lumas[i] < 14.0:
                j = i
                while j < n and lumas[j] < 14.0:
                    j += 1
                run_dur = (j - i) * 0.20
                if run_dur > 0.35:
                    for k in range(i, j):
                        dead_mask[k] = True
                        dead_reasons[k] = f"DEAD_SCREEN (luma < 14 for {run_dur:.2f}s)"
                i = j
            else:
                i += 1

        # Mark flat uniform/logo slates (e.g. Rockstar stars slate: low std < 19.0 & low edges < 1.35% & luma < 65) lasting >= 0.4s
        i = 0
        while i < n:
            if not dead_mask[i] and center_stds[i] < 19.0 and edge_pcts[i] < 1.35 and lumas[i] < 65.0:
                j = i
                while j < n and not dead_mask[j] and center_stds[j] < 19.0 and edge_pcts[j] < 1.35 and lumas[j] < 65.0:
                    j += 1
                run_dur = (j - i) * 0.20
                if run_dur >= 0.40:
                    for k in range(i, j):
                        dead_mask[k] = True
                        dead_reasons[k] = f"Flat uniform/logo slate (std < 19, edges < 1.35% for {run_dur:.2f}s)"
                i = j
            else:
                i += 1

        # Mark purple UI menus (> 1.0s) and static/dimmed center-ROI slates (diff < 3.5 for > 2.0s)
        i = 0
        while i < n:
            if purple_ratios[i] > 0.50:
                j = i
                while j < n and purple_ratios[j] > 0.50:
                    j += 1
                if (j - i) * 0.20 >= 1.0:
                    for k in range(i, j):
                        dead_mask[k] = True
                        dead_reasons[k] = "Static UI settings menu (purple screen)"
                i = j
            else:
                i += 1

        i = 0
        while i < n:
            if not dead_mask[i] and center_diffs[i] < 3.5:
                j = i
                while j < n and not dead_mask[j] and center_diffs[j] < 3.5:
                    j += 1
                run_dur = (j - i) * 0.20
                if run_dur > 2.0:
                    for k in range(i, j):
                        dead_mask[k] = True
                        dead_reasons[k] = f"Static/dimmed loading slate (center-ROI diff < 3.5 for {run_dur:.2f}s)"
                i = j
            else:
                i += 1

        # 1. Stationary corner webcam PIP detection
        webcam_locks = self.evaluate_webcam_temporal_stationarity(samples, frame_w, frame_h)

        # 2. FULL_CAMERA IRL centered face detection (sampled at ~2fps for speed)
        center_faces_by_idx: Dict[int, Dict[str, Any]] = {}
        for idx in range(0, n, 2):
            if dead_mask[idx]:
                continue
            # Skip if inside a verified corner webcam window
            t_cur = samples[idx][0]
            in_pip = any(ws <= t_cur <= we for ws, we, _ in webcam_locks)
            if in_pip:
                continue
            faces = self.detect_faces(samples[idx][1], min_conf=0.68)
            for fc in faces:
                cx_norm = (fc["x"] + fc["w"] / 2.0) / frame_w
                w_norm = fc["w"] / frame_w
                if 0.20 <= cx_norm <= 0.80 and w_norm >= 0.09:
                    center_faces_by_idx[idx] = {
                        "x": fc["x"],
                        "y": fc["y"],
                        "w": fc["w"],
                        "h": fc["h"],
                        "cx_norm": round(cx_norm, 4),
                        "score": round(fc["score"], 3),
                    }
                    break

        # Build 0.20s frame-level shot classifications, then consolidate
        raw_shots: List[ShotClassification] = []
        for idx, (t_cur, _) in enumerate(samples):
            w_start = t_cur
            w_end = min(end_sec, t_cur + 0.20)
            dur = max(0.05, w_end - w_start)

            if dead_mask[idx]:
                lt = ShotLayoutType.DEAD_SCREEN if lumas[idx] < 14.0 else ShotLayoutType.DEAD_OR_MENU_CUT
                raw_shots.append(ShotClassification(
                    start_sec=w_start,
                    end_sec=w_end,
                    duration_sec=dur,
                    layout_type=lt,
                    mean_brightness=lumas[idx],
                    motion_variance=center_diffs[idx],
                    has_face=False,
                    face_count=0,
                    action_notes=dead_reasons[idx],
                ))
                continue

            matching_webcam = None
            for ws, we, w_box in webcam_locks:
                if ws - 0.25 <= t_cur <= we + 0.25:
                    matching_webcam = w_box
                    break

            if matching_webcam is not None:
                raw_shots.append(ShotClassification(
                    start_sec=w_start,
                    end_sec=w_end,
                    duration_sec=dur,
                    layout_type=ShotLayoutType.GAMEPLAY_WITH_WEBCAM_PIP,
                    mean_brightness=lumas[idx],
                    motion_variance=center_diffs[idx],
                    has_face=True,
                    face_count=1,
                    webcam_box=matching_webcam,
                    action_notes="Verified stationary corner webcam (>= 4.0s lock, 6px inset)",
                ))
            else:
                nearest_cf = center_faces_by_idx.get(idx) or center_faces_by_idx.get(idx - 1)
                if nearest_cf is not None:
                    raw_shots.append(ShotClassification(
                        start_sec=w_start,
                        end_sec=w_end,
                        duration_sec=dur,
                        layout_type=ShotLayoutType.FULL_CAMERA,
                        mean_brightness=lumas[idx],
                        motion_variance=center_diffs[idx],
                        has_face=True,
                        face_count=1,
                        center_face_box=nearest_cf,
                        action_notes="Centered IRL/cutscene face -> FULL_CAMERA",
                    ))
                else:
                    raw_shots.append(ShotClassification(
                        start_sec=w_start,
                        end_sec=w_end,
                        duration_sec=dur,
                        layout_type=ShotLayoutType.GAMEPLAY_ONLY,
                        mean_brightness=lumas[idx],
                        motion_variance=center_diffs[idx],
                        has_face=False,
                        face_count=0,
                        action_notes="Pure gameplay -> 100% full-bleed vertical 1080x1920",
                    ))

        return self._apply_temporal_hysteresis(raw_shots, min_hold_sec=2.0)

    def _apply_temporal_hysteresis(
        self,
        shots: List[ShotClassification],
        min_hold_sec: float = 2.0,
    ) -> List[ShotClassification]:
        """
        Consolidates identical consecutive layouts and absorbs stray non-dead
        segments < min_hold_sec into adjacent stable shots (never absorbing DEAD cuts).
        """
        if not shots:
            return []

        consolidated: List[ShotClassification] = []
        for s in shots:
            if not consolidated:
                consolidated.append(s)
                continue
            last = consolidated[-1]
            same_type = last.layout_type == s.layout_type
            same_pip = (
                s.webcam_box is None
                or (last.webcam_box and abs(last.webcam_box.x - s.webcam_box.x) <= 16)
            )
            if same_type and same_pip:
                last.end_sec = s.end_sec
                last.duration_sec = last.end_sec - last.start_sec
                last.mean_brightness = (last.mean_brightness + s.mean_brightness) / 2.0
                last.motion_variance = (last.motion_variance + s.motion_variance) / 2.0
            else:
                consolidated.append(s)

        if len(consolidated) <= 1:
            return consolidated

        stabilized: List[ShotClassification] = []
        for i, s in enumerate(consolidated):
            is_dead = s.layout_type in (ShotLayoutType.DEAD_SCREEN, ShotLayoutType.DEAD_OR_MENU_CUT)
            if not is_dead and s.duration_sec < min_hold_sec:
                if stabilized and stabilized[-1].layout_type not in (ShotLayoutType.DEAD_SCREEN, ShotLayoutType.DEAD_OR_MENU_CUT):
                    prev = stabilized[-1]
                    prev.end_sec = s.end_sec
                    prev.duration_sec = prev.end_sec - prev.start_sec
                elif i + 1 < len(consolidated) and consolidated[i + 1].layout_type not in (ShotLayoutType.DEAD_SCREEN, ShotLayoutType.DEAD_OR_MENU_CUT):
                    nxt = consolidated[i + 1]
                    nxt.start_sec = s.start_sec
                    nxt.duration_sec = nxt.end_sec - nxt.start_sec
                else:
                    stabilized.append(s)
            else:
                stabilized.append(s)

        final_shots: List[ShotClassification] = []
        for s in stabilized:
            if not final_shots:
                final_shots.append(s)
            else:
                last = final_shots[-1]
                if last.layout_type == s.layout_type:
                    last.end_sec = s.end_sec
                    last.duration_sec = last.end_sec - last.start_sec
                else:
                    final_shots.append(s)

        return final_shots


def analyze_clip_shots(
    video_path: Union[str, Path],
    start_sec: float,
    end_sec: float
) -> List[ShotClassification]:
    """Analyzes shot layouts across [start_sec, end_sec] in video_path."""
    analyzer = ShotAnalyzer()
    return analyzer.analyze_clip(video_path, start_sec, end_sec)


def get_clean_cut_timeline(shots: List[ShotClassification]) -> List[ShotClassification]:
    """Returns only the valid shots, excising all DEAD_SCREEN and DEAD_OR_MENU_CUT segments."""
    return [
        s for s in shots
        if s.layout_type not in (ShotLayoutType.DEAD_SCREEN, ShotLayoutType.DEAD_OR_MENU_CUT)
    ]


def get_framer_status() -> Dict[str, Any]:
    """Status probe for studio_server dashboard."""
    return {
        "status": "ready",
        "engine": "temporal_lock_v4",
        "detector": "mediapipe_blazeface",
        "min_confidence": 0.65,
        "temporal_stationarity_lock_sec": 4.0,
        "anti_strobe_hysteresis_sec": 2.0,
        "duplicate_frame_threshold": 0.40,
    }
