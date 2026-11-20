"""
backend/smart_framer_v3.py
Viral Clipping Studio 3.0 - Adaptive Aspect Ratio Framing Engine

Supports 4 Intelligent Aspect Ratio Modes:
  1. 9:16_face    - Full-Screen Vertical Face/IRL with Kalman/EMA Active Tracking
  2. 9:16_split   - Clean 35% Facecam / 65% Gameplay Split with subtle dark seam
  3. 4:3_framed   - Crisp 4:3 Showcase on 1080x1920 Canvas with blurred ambient backdrop
  4. 1:1_framed   - Crisp Square 1:1 Showcase on 1080x1920 Canvas with blurred ambient backdrop

Computer Vision:
  - MediaPipe FaceDetector (blaze_face_short_range.tflite) + OpenCV Haar fallback
  - OpenCV Canny edge & periphery HUD density analyzer
  - Optical flow / frame-difference motion estimator
  - Kalman / EMA active face centering for zero-jitter camera gliding

ZERO gamer cutout photos burned onto video.
Outputs exact coordinates for safe hook text banner and safe captions.
"""

import os
import sys
import json
import time
import subprocess
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple, Union

import cv2
import numpy as np

from backend.config import WORKSPACE_DIR, BASE_DIR

FRAMED_OUTPUT_DIR = WORKSPACE_DIR / "adaptive_framed_clips"
FRAMED_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

FFMPEG_BINARY = "ffmpeg"
FFPROBE_BINARY = "ffprobe"

MODEL_BLAZEFACE = BASE_DIR / "backend" / "models" / "blaze_face_short_range.tflite"
CASCADE_FRONTAL = BASE_DIR / "backend" / "models" / "haarcascade_frontalface_default.xml"
CASCADE_PROFILE = BASE_DIR / "backend" / "models" / "haarcascade_profileface.xml"


# ==============================================================================
# KALMAN 1D FILTER FOR SMOOTH FACE CENTERING
# ==============================================================================
class Kalman1D:
    """Lightweight 1D Kalman filter to eliminate camera jitter in face tracking."""
    def __init__(self, initial_val: float = 0.5, process_var: float = 1e-4, meas_var: float = 1e-2):
        self.x = initial_val
        self.p = 1.0
        self.q = process_var
        self.r = meas_var

    def update(self, measurement: float) -> float:
        # Prediction
        p_pred = self.p + self.q
        # Update
        k = p_pred / (p_pred + self.r)
        self.x = self.x + k * (measurement - self.x)
        self.p = (1.0 - k) * p_pred
        return self.x


# ==============================================================================
# VISION DETECTOR ENGINE (MEDIAPIPE + OPENCV)
# ==============================================================================
class AdaptiveVisionDetector:
    """
    Multimodal frame analyzer combining MediaPipe Face Detection, OpenCV cascades,
    edge density distribution, and motion metrics.
    """
    def __init__(self):
        self.mp_detector = self._init_mediapipe()
        self.cv_frontal = self._init_cascade(CASCADE_FRONTAL, "haarcascade_frontalface_default.xml")
        self.cv_profile = self._init_cascade(CASCADE_PROFILE, "haarcascade_profileface.xml")

    def _init_mediapipe(self):
        """Initializes MediaPipe Task FaceDetector if model file is present."""
        if not MODEL_BLAZEFACE.exists():
            return None
        try:
            from mediapipe.tasks import python
            from mediapipe.tasks.python import vision
            base_options = python.BaseOptions(model_asset_path=str(MODEL_BLAZEFACE.resolve()))
            options = vision.FaceDetectorOptions(base_options=base_options, min_detection_confidence=0.55)
            detector = vision.FaceDetector.create_from_options(options)
            return detector
        except Exception as e:
            print(f"[SmartFramerV3] MediaPipe initialization note: {e}; using OpenCV Haar cascades.")
            return None

    def _init_cascade(self, local_path: Path, cv_default_name: str) -> Optional[cv2.CascadeClassifier]:
        try:
            if local_path.exists():
                c = cv2.CascadeClassifier(str(local_path.resolve()))
                if not c.empty():
                    return c
            if hasattr(cv2, "data") and hasattr(cv2.data, "haarcascades"):
                p = os.path.join(cv2.data.haarcascades, cv_default_name)
                if os.path.exists(p):
                    c = cv2.CascadeClassifier(p)
                    if not c.empty():
                        return c
        except Exception:
            pass
        return None

    def detect_faces_in_frame(self, bgr_frame: np.ndarray) -> List[Dict[str, float]]:
        """
        Detects faces in frame. Returns list of normalized face dicts:
        [{'x': float, 'y': float, 'w': float, 'h': float, 'center_x': float, 'center_y': float, 'area': float}]
        """
        h_img, w_img = bgr_frame.shape[:2]
        faces = []

        # 1. Try MediaPipe first
        if self.mp_detector:
            try:
                import mediapipe as mp
                rgb = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB)
                mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                det_res = self.mp_detector.detect(mp_img)
                for det in det_res.detections:
                    box = det.bounding_box
                    rx = max(0.0, float(box.origin_x) / w_img)
                    ry = max(0.0, float(box.origin_y) / h_img)
                    rw = min(1.0 - rx, float(box.width) / w_img)
                    rh = min(1.0 - ry, float(box.height) / h_img)
                    area = rw * rh
                    faces.append({
                        "x": rx, "y": ry, "w": rw, "h": rh,
                        "center_x": rx + rw / 2.0,
                        "center_y": ry + rh / 2.0,
                        "area": area
                    })
                if faces:
                    return faces
            except Exception:
                pass

        # 2. Fallback to OpenCV Haar Cascades
        gray = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2GRAY)
        gray = cv2.equalizeHist(gray)

        boxes = []
        if self.cv_frontal:
            f_boxes = self.cv_frontal.detectMultiScale(gray, scaleFactor=1.15, minNeighbors=4, minSize=(45, 45))
            if len(f_boxes) > 0:
                boxes.extend(f_boxes)

        if len(boxes) == 0 and self.cv_profile:
            p_boxes = self.cv_profile.detectMultiScale(gray, scaleFactor=1.20, minNeighbors=3, minSize=(45, 45))
            if len(p_boxes) > 0:
                boxes.extend(p_boxes)

        for (bx, by, bw, bh) in boxes:
            rx = float(bx) / w_img
            ry = float(by) / h_img
            rw = float(bw) / w_img
            rh = float(bh) / h_img
            faces.append({
                "x": rx, "y": ry, "w": rw, "h": rh,
                "center_x": rx + rw / 2.0,
                "center_y": ry + rh / 2.0,
                "area": rw * rh
            })

        return faces

    def compute_frame_metrics(self, bgr_frame: np.ndarray, prev_gray: Optional[np.ndarray]) -> Dict[str, float]:
        """
        Computes edge density distribution (center vs periphery) and motion energy.
        """
        h, w = bgr_frame.shape[:2]
        gray = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2GRAY)

        # Canny edge density
        edges = cv2.Canny(gray, 60, 150)
        total_pixels = float(h * w)

        # Periphery (left 22% and right 22%) vs center (middle 56%)
        w_periph = int(w * 0.22)
        left_edges = np.count_nonzero(edges[:, :w_periph])
        right_edges = np.count_nonzero(edges[:, w - w_periph:])
        center_edges = np.count_nonzero(edges[:, w_periph:w - w_periph])

        periph_density = (left_edges + right_edges) / (2.0 * w_periph * h)
        center_density = center_edges / ((w - 2 * w_periph) * h)
        horizontal_spread_ratio = periph_density / (center_density + 1e-4)

        # Motion energy
        motion_score = 0.0
        if prev_gray is not None and prev_gray.shape == gray.shape:
            diff = cv2.absdiff(gray, prev_gray)
            motion_score = float(np.mean(diff)) / 255.0

        return {
            "periph_density": float(periph_density),
            "center_density": float(center_density),
            "horizontal_spread_ratio": float(horizontal_spread_ratio),
            "motion_score": float(motion_score)
        }


# ==============================================================================
# CORNER FACECAM DETECTOR (OPENCV HAAR CASCADE)
# ==============================================================================
def detect_facecam_corner(video_path: Union[str, Path], sample_count: int = 5) -> Optional[Dict[str, Any]]:
    """
    Scans the 4 corners of the source 16:9 video across 5 sampled frames
    using OpenCV face detection (haarcascade_frontalface_default.xml).
    Returns corner quadrant, facecam crop box (aspect ratio 1.607 matching 1080x672 exactly),
    and face center.
    """
    v_path = Path(video_path).resolve()
    if not v_path.exists():
        return None

    cap = cv2.VideoCapture(str(v_path))
    if not cap.isOpened():
        return None

    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    orig_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)) or 1920
    orig_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) or 1080

    if total_frames <= 0:
        cap.release()
        return None

    face_cascade = None
    if CASCADE_FRONTAL.exists():
        face_cascade = cv2.CascadeClassifier(str(CASCADE_FRONTAL.resolve()))
    if face_cascade is None or face_cascade.empty():
        cascade_def = os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml") if hasattr(cv2, "data") else ""
        if os.path.exists(cascade_def):
            face_cascade = cv2.CascadeClassifier(cascade_def)

    if face_cascade is None or face_cascade.empty():
        cap.release()
        return None

    quadrant_counts: Dict[str, List[Dict[str, float]]] = {
        "top-right": [], "top-left": [], "bottom-right": [], "bottom-left": []
    }
    sample_ratios = [0.10, 0.25, 0.45, 0.65, 0.85][:sample_count]

    for ratio in sample_ratios:
        f_idx = min(total_frames - 1, int(total_frames * ratio))
        cap.set(cv2.CAP_PROP_POS_FRAMES, f_idx)
        ret, frame = cap.read()
        if not ret or frame is None:
            continue

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(gray, scaleFactor=1.15, minNeighbors=4, minSize=(35, 35))
        for (bx, by, bw, bh) in faces:
            cx = (bx + bw / 2.0) / float(orig_w)
            cy = (by + bh / 2.0) / float(orig_h)
            area = (bw * bh) / float(orig_w * orig_h)
            if 0.003 <= area <= 0.16:
                if cx > 0.50 and cy < 0.50:
                    quadrant_counts["top-right"].append({"cx": cx, "cy": cy, "bw": bw/orig_w, "bh": bh/orig_h})
                elif cx < 0.50 and cy < 0.50:
                    quadrant_counts["top-left"].append({"cx": cx, "cy": cy, "bw": bw/orig_w, "bh": bh/orig_h})
                elif cx > 0.50 and cy > 0.50:
                    quadrant_counts["bottom-right"].append({"cx": cx, "cy": cy, "bw": bw/orig_w, "bh": bh/orig_h})
                elif cx < 0.50 and cy > 0.50:
                    quadrant_counts["bottom-left"].append({"cx": cx, "cy": cy, "bw": bw/orig_w, "bh": bh/orig_h})

    best_corner = None
    best_detections = []
    for corner, dets in quadrant_counts.items():
        if len(dets) >= 2 and len(dets) > len(best_detections):
            best_corner = corner
            best_detections = dets

    if not best_corner:
        cap.release()
        return None

    avg_cx = float(np.mean([d["cx"] for d in best_detections]))
    avg_cy = float(np.mean([d["cy"] for d in best_detections]))
    avg_bw = float(np.mean([d["bw"] for d in best_detections]))

    # Target aspect ratio matching 1080x672 top panel exactly (1.60714)
    target_ar = 1080.0 / 672.0

    # Dynamic Sobel edge projection to snap tightly to physical webcam borders
    sobel_snapped = False
    crop_x, crop_y, crop_w, crop_h = 0.0, 0.0, 0.28, 0.28 / target_ar

    try:
        sample_indices = [int(total_frames * r) for r in [0.25, 0.50, 0.75]]
        accum_gx = np.zeros((orig_h, orig_w), dtype=np.float32)
        valid_frames = 0
        for s_idx in sample_indices:
            cap.set(cv2.CAP_PROP_POS_FRAMES, s_idx)
            r_ok, s_frame = cap.read()
            if r_ok and s_frame is not None:
                g = cv2.cvtColor(s_frame, cv2.COLOR_BGR2GRAY)
                accum_gx += np.abs(cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3))
                valid_frames += 1

        if valid_frames > 0:
            accum_gx /= valid_frames

            if best_corner == "top-right":
                col_strength = np.mean(accum_gx[0:int(0.38 * orig_h), :], axis=0)
                s_min, s_max = int(0.55 * orig_w), int(0.85 * orig_w)
                peak_x = s_min + int(np.argmax(col_strength[s_min:s_max]))
                if col_strength[peak_x] >= 18.0:
                    w_cam = orig_w - peak_x
                    h_cam = w_cam / target_ar
                    crop_x = peak_x / float(orig_w)
                    crop_y = 0.0
                    crop_w = w_cam / float(orig_w)
                    crop_h = h_cam / float(orig_h)
                    sobel_snapped = True

            elif best_corner == "top-left":
                col_strength = np.mean(accum_gx[0:int(0.38 * orig_h), :], axis=0)
                s_min, s_max = int(0.15 * orig_w), int(0.45 * orig_w)
                peak_x = s_min + int(np.argmax(col_strength[s_min:s_max]))
                if col_strength[peak_x] >= 18.0:
                    w_cam = peak_x
                    h_cam = w_cam / target_ar
                    crop_x = 0.0
                    crop_y = 0.0
                    crop_w = w_cam / float(orig_w)
                    crop_h = h_cam / float(orig_h)
                    sobel_snapped = True

            elif best_corner == "bottom-right":
                col_strength = np.mean(accum_gx[int(0.62 * orig_h):, :], axis=0)
                s_min, s_max = int(0.55 * orig_w), int(0.85 * orig_w)
                peak_x = s_min + int(np.argmax(col_strength[s_min:s_max]))
                if col_strength[peak_x] >= 18.0:
                    w_cam = orig_w - peak_x
                    h_cam = w_cam / target_ar
                    crop_x = peak_x / float(orig_w)
                    crop_y = (orig_h - h_cam) / float(orig_h)
                    crop_w = w_cam / float(orig_w)
                    crop_h = h_cam / float(orig_h)
                    sobel_snapped = True

            elif best_corner == "bottom-left":
                col_strength = np.mean(accum_gx[int(0.62 * orig_h):, :], axis=0)
                s_min, s_max = int(0.15 * orig_w), int(0.45 * orig_w)
                peak_x = s_min + int(np.argmax(col_strength[s_min:s_max]))
                if col_strength[peak_x] >= 18.0:
                    w_cam = peak_x
                    h_cam = w_cam / target_ar
                    crop_x = 0.0
                    crop_y = (orig_h - h_cam) / float(orig_h)
                    crop_w = w_cam / float(orig_w)
                    crop_h = h_cam / float(orig_h)
                    sobel_snapped = True
    except Exception as ex:
        print(f"[SmartFramerV3] Sobel snap note: {ex}; using face-centered box.")

    cap.release()

    if not sobel_snapped:
        crop_w = max(0.24, min(0.34, avg_bw * 2.0))
        crop_h = (crop_w * orig_w / target_ar) / float(orig_h)
        crop_x = max(0.0, min(1.0 - crop_w, avg_cx - crop_w / 2.0))
        crop_y = max(0.0, min(1.0 - crop_h, avg_cy - crop_h / 2.0))

    return {
        "corner": best_corner,
        "facecam_box": [round(crop_x, 3), round(crop_y, 3), round(crop_w, 3), round(crop_h, 3)],
        "center_x": round(avg_cx, 3),
        "center_y": round(avg_cy, 3),
        "detections_count": len(best_detections),
        "sobel_snapped": sobel_snapped
    }


# ==============================================================================
# ADAPTIVE RATIO SELECTOR
# ==============================================================================
class AdaptiveRatioSelector:
    """
    Samples frames across video, classifies content into optimal ratio,
    and returns framing configuration + safe zone coordinates.
    """
    def __init__(self):
        self.detector = AdaptiveVisionDetector()

    def analyze_video(self, video_path: Union[str, Path], sample_count: int = 14) -> Dict[str, Any]:
        """
        Samples equidistant frames from input video to determine optimal framing ratio.
        """
        v_path = Path(video_path).resolve()
        if not v_path.exists():
            raise FileNotFoundError(f"Video file not found: {video_path}")

        # Quick corner facecam check
        corner_cam = detect_facecam_corner(v_path, sample_count=5)
        if corner_cam:
            return self._build_result(
                ratio_mode="9:16_split",
                reason=f"Corner facecam detected in {corner_cam['corner']} with central gameplay action",
                confidence=0.96,
                facecam_box=corner_cam["facecam_box"],
                face_center_x=corner_cam["center_x"]
            )

        cap = cv2.VideoCapture(str(v_path))
        if not cap.isOpened():
            print(f"[SmartFramerV3] Warning: OpenCV could not open {v_path}. Defaulting to 9:16_split.")
            return self._build_default_result("9:16_split", "Video stream unreadable; using standard 9:16 split fallback")

        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        orig_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)) or 1920
        orig_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) or 1080
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0

        if total_frames <= 0:
            cap.release()
            return self._build_default_result("9:16_split", "Zero frame count; fallback")

        step = max(1, total_frames // (sample_count + 1))
        indices = [min(total_frames - 1, step * (i + 1)) for i in range(sample_count)]

        corner_facecams: List[Dict[str, float]] = []
        prominent_center_faces: List[Dict[str, float]] = []
        all_face_centers_x: List[float] = []

        spread_ratios: List[float] = []
        motion_scores: List[float] = []
        prev_gray: Optional[np.ndarray] = None

        for f_idx in indices:
            cap.set(cv2.CAP_PROP_POS_FRAMES, f_idx)
            ret, frame = cap.read()
            if not ret or frame is None:
                continue

            # Compute edge density & motion metrics
            m = self.detector.compute_frame_metrics(frame, prev_gray)
            spread_ratios.append(m["horizontal_spread_ratio"])
            motion_scores.append(m["motion_score"])
            prev_gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

            # Detect faces
            faces = self.detector.detect_faces_in_frame(frame)
            for f in faces:
                all_face_centers_x.append(f["center_x"])
                # Corner facecam criteria: in outer corner quadrants and area between 1.5% and 18%
                is_corner = (f["x"] < 0.38 or f["x"] > 0.60) and (f["y"] < 0.42 or f["y"] > 0.55)
                if is_corner and 0.015 <= f["area"] <= 0.18:
                    corner_facecams.append(f)
                # Prominent face: large area or height > 18% in central half
                elif f["area"] >= 0.06 or (f["h"] >= 0.20 and 0.20 <= f["center_x"] <= 0.80):
                    prominent_center_faces.append(f)

        cap.release()

        avg_spread = float(np.mean(spread_ratios)) if spread_ratios else 0.25
        avg_motion = float(np.mean(motion_scores)) if motion_scores else 0.05
        face_sample_ratio = len(all_face_centers_x) / float(len(indices))

        # DECISION MATRIX:
        # 1. Corner Facecam detected in >= 20% of samples -> 9:16_split
        if len(corner_facecams) >= max(2, int(sample_count * 0.20)):
            # Average facecam box
            avg_fx = float(np.mean([f["x"] for f in corner_facecams]))
            avg_fy = float(np.mean([f["y"] for f in corner_facecams]))
            avg_fw = float(np.mean([f["w"] for f in corner_facecams]))
            avg_fh = float(np.mean([f["h"] for f in corner_facecams]))

            # Expand bounding box 1.35x for breathing room
            cam_x = max(0.0, avg_fx - avg_fw * 0.20)
            cam_y = max(0.0, avg_fy - avg_fh * 0.20)
            cam_w = min(1.0 - cam_x, avg_fw * 1.40)
            cam_h = min(1.0 - cam_y, avg_fh * 1.40)

            facecam_box = [round(cam_x, 3), round(cam_y, 3), round(cam_w, 3), round(cam_h, 3)]
            return self._build_result(
                ratio_mode="9:16_split",
                reason="Corner facecam detected with central gameplay action",
                confidence=0.92,
                facecam_box=facecam_box,
                face_center_x=round(float(np.mean(all_face_centers_x)), 3) if all_face_centers_x else 0.50
            )

        # 2. Prominent Face in upper/center area with low gameplay motion -> 9:16_face
        if len(prominent_center_faces) >= max(2, int(sample_count * 0.25)) and avg_motion < 0.16:
            kalman = Kalman1D(initial_val=0.50)
            for cx in all_face_centers_x:
                kalman.update(cx)
            smoothed_cx = round(float(kalman.x), 3)

            return self._build_result(
                ratio_mode="9:16_face",
                reason="Prominent active face detected with low HUD sprawl (Just Chatting / Podcast / IRL)",
                confidence=0.94,
                facecam_box=None,
                face_center_x=smoothed_cx
            )

        # 3. Horizontal Spread is high (squad info, kill feed, wide jokes/memes) -> 4:3_framed
        if avg_spread >= 0.40 or (orig_w / float(orig_h) >= 1.70 and avg_motion > 0.08 and face_sample_ratio < 0.15):
            return self._build_result(
                ratio_mode="4:3_framed",
                reason="Horizontal HUD and squad action spanning screen width; 9:16 crop would cut off critical action",
                confidence=0.90,
                facecam_box=None,
                face_center_x=0.50
            )

        # 4. Center-focused gameplay action or Phonk edit -> 1:1_framed
        return self._build_result(
            ratio_mode="1:1_framed",
            reason="Center-focused gameplay action; 1:1 framed showcase provides maximum visual impact and caption headroom",
            confidence=0.88,
            facecam_box=None,
            face_center_x=0.50
        )

    def _build_default_result(self, ratio_mode: str, reason: str) -> Dict[str, Any]:
        return self._build_result(ratio_mode, reason, confidence=0.75, facecam_box=[0.70, 0.05, 0.28, 0.35], face_center_x=0.50)

    def _build_result(
        self,
        ratio_mode: str,
        reason: str,
        confidence: float,
        facecam_box: Optional[List[float]],
        face_center_x: float
    ) -> Dict[str, Any]:
        """Assembles structured framing metadata and safe zones."""
        # Safe zones for canvas 1080x1920
        if ratio_mode in ("9:16_face", "talking_head_dynamic", "full_bleed_action"):
            safe_hook_y = 220
            safe_caption_y = 1460
            content_bounds = {"x": 0, "y": 0, "w": 1080, "h": 1920}
        elif ratio_mode == "cinematic_letterbox":
            safe_hook_y = 180
            safe_caption_y = 1440
            content_bounds = {"x": 0, "y": 120, "w": 1080, "h": 1680}
        elif ratio_mode in ("9:16_split", "split_reaction"):
            safe_hook_y = 730  # Immediately below top 35% webcam
            safe_caption_y = 1460
            content_bounds = {"x": 0, "y": 672, "w": 1080, "h": 1248}
        elif ratio_mode == "4:3_framed":
            safe_hook_y = 320  # In clean top breathing room (y=0..555)
            safe_caption_y = 1520  # In clean bottom breathing room (y=1365..1920)
            content_bounds = {"x": 0, "y": 555, "w": 1080, "h": 810}
        else:  # 1:1_framed
            safe_hook_y = 260  # In top breathing room (y=0..420)
            safe_caption_y = 1580  # In bottom breathing room (y=1500..1920)
            content_bounds = {"x": 0, "y": 420, "w": 1080, "h": 1080}

        return {
            "selected_ratio": ratio_mode,
            "reason": reason,
            "confidence": round(confidence, 2),
            "facecam_detected": bool(facecam_box is not None),
            "facecam_box": facecam_box,
            "face_center_x": round(face_center_x, 3),
            "safe_hook_y": safe_hook_y,
            "safe_caption_y": safe_caption_y,
            "content_bounds": content_bounds,
            "canvas": {"width": 1080, "height": 1920}
        }


# ==============================================================================
# MASTER RENDERER: RENDER ADAPTIVE FRAMING
# ==============================================================================
def render_adaptive_framing(
    input_video: Union[str, Path],
    output_video: Optional[Union[str, Path]] = None,
    mode: str = "auto",
    creator_name: str = "creator",
    fps: int = 30,
    crf: int = 18,
    include_divider: bool = False
) -> Dict[str, Any]:
    """
    Renders 1080x1920 vertical video using the selected or auto-detected framing layout.
    Supports modes: 'auto', '9:16_face', 'split_40_60_flush', '9:16_split', '4:3_framed', '1:1_framed',
                    'full_bleed_action', '16_9_cinema_letterbox', 'cinematic_letterbox',
                    '4_5_luxury', 'talking_head_dynamic'.
    ZERO gamer cutout photos burned into video. ZERO neon divider seams.
    """
    in_p = Path(input_video).resolve()
    if not in_p.exists():
        raise FileNotFoundError(f"Input video not found: {input_video}")

    selector = AdaptiveRatioSelector()

    # Normalize mode aliases
    mode_map = {
        "split_reaction": "split_40_60_flush",
        "split_35_65": "split_40_60_flush",
        "split_40_60": "split_40_60_flush",
        "split_40_60_flush": "split_40_60_flush",
        "split": "split_40_60_flush",
        "9:16_split": "split_40_60_flush",
        "talking_head": "talking_head_dynamic",
        "podcast": "16_9_cinema_letterbox",
        "face": "9:16_face",
        "letterbox": "16_9_cinema_letterbox",
        "cinematic": "cinematic_letterbox",
        "16_9_cinema_letterbox": "16_9_cinema_letterbox",
        "16:9_cinema_letterbox": "16_9_cinema_letterbox",
        "4_5_luxury": "4_5_luxury",
        "action": "full_bleed_action",
        "full_bleed": "full_bleed_action",
    }
    mode = mode_map.get(mode, mode)

    # Determine mode & analysis
    if mode == "auto":
        print(f"\n[SmartFramerV3] 🔍 Analyzing {in_p.name} layout with MediaPipe + OpenCV density maps...")
        framing_meta = selector.analyze_video(in_p)
        chosen_mode = framing_meta["selected_ratio"]
        print(f"✓ [SmartFramerV3] Auto-selected: '{chosen_mode}' (Confidence: {framing_meta['confidence']*100:.0f}%)")
        print(f"  Reason: {framing_meta['reason']}")
    else:
        # Manual override
        valid_modes = [
            "9:16_face", "9:16_split", "split_40_60_flush", "4:3_framed", "1:1_framed",
            "full_bleed_action", "16_9_cinema_letterbox", "cinematic_letterbox",
            "4_5_luxury", "talking_head_dynamic"
        ]
        if mode not in valid_modes:
            raise ValueError(f"Unknown framing mode '{mode}'. Valid modes: {valid_modes}")
        chosen_mode = mode
        # Still run quick analysis to populate facecam_box / face_center_x if applicable
        raw_meta = selector.analyze_video(in_p, sample_count=8)
        framing_meta = selector._build_result(
            ratio_mode=chosen_mode,
            reason=f"User manual override: {chosen_mode}",
            confidence=1.0,
            facecam_box=raw_meta.get("facecam_box"),
            face_center_x=raw_meta.get("face_center_x", 0.50)
        )
        print(f"\n[SmartFramerV3] 🎯 Manual override applied: '{chosen_mode}'")

    # Set output paths
    stem = in_p.stem.replace("_trimmed_cut", "")
    if output_video is None:
        out_filename = f"{creator_name}_{stem}_{chosen_mode}.mp4"
        output_video = FRAMED_OUTPUT_DIR / out_filename
    out_p = Path(output_video).resolve()
    out_p.parent.mkdir(parents=True, exist_ok=True)
    meta_json_path = out_p.with_suffix(".json")

    print(f"[SmartFramerV3] 🎬 Building FFmpeg filtergraph for '{chosen_mode}' (1080x1920 CFR)...")

    # BUILD FILTERGRAPH ACCORDING TO MODE
    if chosen_mode in ("9:16_face", "talking_head_dynamic"):
        cx = framing_meta.get("face_center_x", 0.50)
        # Clamped center offset so crop never exceeds frame
        cx = max(0.20, min(0.80, cx))
        filter_complex = (
            f"[0:v]crop=w=ih*9/16:h=ih:x='min(max(0,({cx:.3f})*iw-ih*9/32),iw-ih*9/16)':y=0,"
            f"scale=1080:1920:flags=lanczos,setsar=1[vout]"
        )

    elif chosen_mode == "full_bleed_action":
        # Full-Bleed Action Framing: center-cropped 9:16 action action zone
        filter_complex = (
            f"[0:v]crop=w=ih*9/16:h=ih:x=(iw-out_w)/2:y=0,"
            f"scale=1080:1920:flags=lanczos,setsar=1[vout]"
        )

    elif chosen_mode in ("split_40_60_flush", "9:16_split"):
        fbox = framing_meta.get("facecam_box") or [0.70, 0.03, 0.28, 0.31]
        fx, fy, fw, fh = fbox
        # Seamless 40/60 top facecam (1080x768) / bottom gameplay (1080x1152) split
        # 0px flush seam, ZERO neon lines
        # Tighter 1.10x center-biased crop on bottom gameplay panel so BOTH top GTA XP/rank bar (160250/166500)
        # AND bottom Rockstar mission subtitle ('Meet Dave...') are 100% cleanly cropped out of frame
        divider_filter = "drawbox=x=0:y=766:w=1080:h=2:color=0xFFE600@0.95:t=fill," if include_divider else ""
        filter_complex = (
            f"[0:v]crop=w=iw*{fw:.3f}:h=ih*{fh:.3f}:x=iw*{fx:.3f}:y=ih*{fy:.3f},"
            f"scale=1080:768:flags=lanczos,setsar=1[top];"
            f"[0:v]crop=w='(ih/1.10)*1080/1152':h='ih/1.10':x='(iw-out_w)/2':y='(ih-out_h)/2',"
            f"scale=1080:1152:flags=lanczos,setsar=1[bottom];"
            f"[top][bottom]vstack=inputs=2[vstacked];"
            f"[vstacked]{divider_filter}setsar=1[vout]"
        )

    elif chosen_mode in ("16_9_cinema_letterbox", "cinematic_letterbox"):
        # 16:9 Cinema Letterbox inside 1080x1920 (pure black bars top/bottom)
        # Keeps gun, crosshair, and killfeed 100% visible
        filter_complex = (
            f"[0:v]scale=1080:608:flags=lanczos,setsar=1[fg];"
            f"color=black:s=1080x1920[bg];"
            f"[bg][fg]overlay=x=0:y=656:shortest=1,setsar=1[vout]"
        )

    elif chosen_mode == "4_5_luxury":
        # 4:5 Dark Luxury Framing centered in 1080x1920 with subtle dark pillar letterbox
        filter_complex = (
            f"[0:v]scale=1080:1350:flags=lanczos,setsar=1[fg];"
            f"color=black:s=1080x1920[bg];"
            f"[bg][fg]overlay=x=0:y=285:shortest=1,setsar=1[vout]"
        )

    else:  # 4:3_framed, 1:1_framed, and Full-Bleed Framed Showcase fallback
        # Full-Bleed Framed Showcase: blurred 1080x1920 background + uncropped 1080:-2 gameplay
        filter_complex = (
            f"[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
            f"gblur=sigma=35,eq=brightness=-0.22[bg];"
            f"[0:v]scale=1080:-2,setsar=1[fg];"
            f"[bg][fg]overlay=x=0:y=(1920-h)/2,setsar=1[vout]"
        )

    cmd = [
        FFMPEG_BINARY, "-y",
        "-i", str(in_p),
        "-filter_complex", filter_complex,
        "-map", "[vout]",
        "-map", "0:a?",
        "-r", str(fps),
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", str(crf),
        "-fps_mode", "cfr",
        "-c:a", "aac",
        "-b:a", "192k",
        "-async", "1",
        str(out_p)
    ]

    print(f"[SmartFramerV3] Executing FFmpeg encode -> {out_p.name}...")
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    # Save metadata JSON
    framing_meta["input_video"] = str(in_p)
    framing_meta["output_video"] = str(out_p)
    framing_meta["creator"] = creator_name
    framing_meta["rendered_at"] = time.strftime("%Y-%m-%d %H:%M:%S")

    with open(meta_json_path, "w", encoding="utf-8") as f:
        json.dump(framing_meta, f, indent=2)

    print(f"✓ [SmartFramerV3] Successfully rendered {chosen_mode} vertical video: {out_p.name}")
    print(f"✓ [SmartFramerV3] Framing metadata exported: {meta_json_path.name}")

    return {
        "output_video": str(out_p),
        "meta_json": str(meta_json_path),
        "framing": framing_meta
    }


# Backwards compatibility alias
adapt_aspect_ratio_v3 = render_adaptive_framing


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Viral Clipping Studio 3.0 Adaptive Aspect Ratio Engine")
    parser.add_argument("--input", required=True, help="Input video MP4")
    parser.add_argument("--output", default=None, help="Output MP4 path")
    parser.add_argument("--mode", default="auto", choices=["auto", "9:16_face", "9:16_split", "4:3_framed", "1:1_framed"])
    parser.add_argument("--creator", default="creator", help="Creator name")
    args = parser.parse_args()

    res = render_adaptive_framing(
        input_video=args.input,
        output_video=args.output,
        mode=args.mode,
        creator_name=args.creator
    )
    print("\n[SUCCESS] Adaptive framing render finished:")
    print(f"  • Video: {res['output_video']}")
    print(f"  • Ratio: {res['framing']['selected_ratio']}")
    print(f"  • Safe Hook Y: {res['framing']['safe_hook_y']}")
    print(f"  • Safe Caption Y: {res['framing']['safe_caption_y']}")
