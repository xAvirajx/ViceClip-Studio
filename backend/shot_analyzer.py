"""
backend/shot_analyzer.py
================================================================================
VICECLIP v4.6 — Dynamic Subject-Tracking Pan, Scene-Aware TRACK/FIT_WIDE & Webcam Engine
================================================================================
Real computer-vision analysis for every candidate clip:
  1. Fast 5 fps (0.20s step) clip-window probing via FFmpeg local slice so dark
     runs (> 0.35s), blank grey/black transition frames (>= 0.25s), and
     static/dimmed loading slates (> 2.0s) are caught cleanly.
  2. Strict Mathematical Definition of a Real Streamer Webcam PIP:
     a) Corner/Edge Anchor: Sharp rectangular box verified via Sobel edge gradients,
        anchored in outer corner/edge (left < 28% or right > 72%, area 2.5% to 28%).
     b) Temporal Stationarity (>= 4.0s lock): Same box (delta <= 20px) persists
        continuously for >= 4.0s.
     c) Persistent Human Face Inside Fixed Box: MediaPipe BlazeFace (with OpenCV
        Haar fallback for compact webcams) detects a face in >= 60% of frames.
     d) Visual Independence: Top-40% vs bottom-60% normalized cross-correlation <= 0.40.
  3. PySceneDetect Shot Segmentation + Per-Shot 2fps Dynamic Subject Tracking:
     - Detects hard scene cuts with PySceneDetect ContentDetector so camera pans
       reset cleanly on hard cuts instead of dragging across scenes.
     - Inside each shot, samples at 2 fps with YOLOv11n/v8n person/vehicle
       detection + face detection + Farneback optical-flow/saliency centroid
       (ignoring static HUD corners and verified webcam boxes) to compute a
       smoothed horizontal focus path pan_x (0.0 left to 1.0 right) with
       dead-zone + max pan-velocity clamping.
     - Automatically switches to mode: "fit_wide" on UI/countdown screens (e.g.
       PS5 "Playable in:" countdowns), wide title art, loading montages, or
       two-subject wide shots where a 9:16 crop would slice subjects off edges.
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
MODEL_YOLO11N = BASE_DIR / "backend" / "models" / "yolo11n.pt"
MODEL_YOLOV8N = BASE_DIR / "backend" / "models" / "yolov8n.pt"
MODEL_HAAR_FRONTAL = BASE_DIR / "backend" / "models" / "haarcascade_frontalface_default.xml"

_YOLO_SINGLETON: Optional[Any] = None
_YOLO_TRIED: bool = False


def _load_yolo_model() -> Optional[Any]:
    """Loads lightweight nano YOLO model on CPU once; gracefully returns None if unavailable."""
    global _YOLO_SINGLETON, _YOLO_TRIED
    if _YOLO_TRIED:
        return _YOLO_SINGLETON
    _YOLO_TRIED = True
    try:
        from ultralytics import YOLO
        for cand in (MODEL_YOLO11N, MODEL_YOLOV8N, Path("yolo11n.pt"), Path("yolov8n.pt")):
            if cand.exists():
                _YOLO_SINGLETON = YOLO(str(cand))
                return _YOLO_SINGLETON
        _YOLO_SINGLETON = YOLO("yolo11n.pt")
        return _YOLO_SINGLETON
    except Exception as ex:
        print(f"[ShotAnalyzer] YOLO fallback to OpenCV Haar + Optical Flow: {ex}")
        _YOLO_SINGLETON = None
        return None


class ShotLayoutType(str, Enum):
    DEAD_SCREEN = "DEAD_SCREEN"
    DEAD_OR_MENU_CUT = "DEAD_OR_MENU_CUT"
    FULL_CAMERA = "FULL_CAMERA"
    GAMEPLAY_WITH_WEBCAM_PIP = "GAMEPLAY_WITH_WEBCAM_PIP"
    GAMEPLAY_ONLY_NO_WEBCAM = "GAMEPLAY_ONLY_NO_WEBCAM"
    GAMEPLAY_ONLY = "GAMEPLAY_ONLY"


@dataclass
class PanKeyframe:
    time_sec: float
    x_norm: float
    mode: str  # "track" | "fit_wide"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "time_sec": round(float(self.time_sec), 3),
            "x_norm": round(max(0.0, min(1.0, float(self.x_norm))), 4),
            "mode": "fit_wide" if self.mode == "fit_wide" else "track",
        }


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

    return (mean_boundary_edge >= 20.0) or (mean_boundary_edge > mean_inner_edge * 1.25)


def _snap_pip_box_to_edges(
    bgr_frame: np.ndarray,
    face_box: Dict[str, Any],
    frame_w: int,
    frame_h: int,
) -> Tuple[int, int, int, int]:
    """
    Expands a corner/edge face bounding box into its enclosing streamer webcam PIP box
    and refines ALL FOUR edges (top, bottom, left, right) against strong rectangular Sobel borders.
    """
    fc_x, fc_y, fc_w, fc_h = face_box["x"], face_box["y"], face_box["w"], face_box["h"]
    cx = fc_x + fc_w / 2.0
    cy = fc_y + fc_h / 2.0

    # Typical streamer webcam boxes are 16:9 / 4:3 boxes (~20%-32% width, ~24%-35% height)
    est_w = max(int(fc_w * 4.2), int(frame_w * 0.21))
    est_h = max(int(fc_h * 3.1), int(frame_h * 0.25))
    est_w = min(est_w, int(frame_w * 0.35))
    est_h = min(est_h, int(frame_h * 0.36))

    # Face sits in upper ~36% of webcam box so forehead + hair headroom stays intact
    bx = max(0, min(frame_w - est_w, int(cx - est_w * 0.50)))
    by = max(0, min(frame_h - est_h, int(cy - est_h * 0.36)))

    if cx < frame_w * 0.28 and bx < int(frame_w * 0.05):
        bx = 0
    elif cx > frame_w * 0.72 and (bx + est_w) > int(frame_w * 0.95):
        bx = max(0, frame_w - est_w)

    try:
        gray = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2GRAY)
        sobel_x = np.abs(cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3))
        sobel_y = np.abs(cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3))

        # 1. Probe top border above face (so head is never cropped off)
        ty_lo = max(0, int(cy - frame_h * 0.28))
        ty_hi = max(ty_lo + 4, int(fc_y) - 6)
        x_lo_probe = max(0, bx + 12)
        x_hi_probe = min(frame_w, bx + est_w - 12)
        if ty_hi > ty_lo + 8 and x_hi_probe > x_lo_probe + 20:
            top_scores = np.mean(sobel_y[ty_lo:ty_hi, x_lo_probe:x_hi_probe], axis=1)
            best_ty = ty_lo + int(np.argmax(top_scores))
            if float(np.max(top_scores)) >= 24.0 and (fc_y + fc_h - best_ty) >= int(frame_h * 0.14):
                by = best_ty

        # 2. Probe bottom border below face
        by_lo = max(fc_y + fc_h + 10, by + int(frame_h * 0.16))
        by_hi = min(frame_h - 2, by + int(frame_h * 0.38))
        if by_hi > by_lo + 8 and x_hi_probe > x_lo_probe + 20:
            row_scores = np.mean(sobel_y[by_lo:by_hi, x_lo_probe:x_hi_probe], axis=1)
            best_by = by_lo + int(np.argmax(row_scores))
            if float(np.max(row_scores)) >= 24.0 and (best_by - by) >= int(frame_h * 0.18):
                est_h = min(int(frame_h * 0.42), best_by - by)

        # 3. Probe right border
        rx_lo = max(fc_x + fc_w + 16, bx + int(est_w * 0.72))
        rx_hi = min(frame_w - 2, bx + int(frame_w * 0.38))
        y_lo = max(0, by + 10)
        y_hi = min(frame_h, by + est_h - 10)
        if rx_hi > rx_lo + 8 and y_hi > y_lo + 20:
            col_scores = np.mean(sobel_x[y_lo:y_hi, rx_lo:rx_hi], axis=0)
            best_rx = rx_lo + int(np.argmax(col_scores))
            if float(np.max(col_scores)) >= 24.0 and (best_rx - bx) >= int(frame_w * 0.16):
                est_w = min(int(frame_w * 0.38), best_rx - bx)

        # 4. Probe left border if not flush left
        if bx > int(frame_w * 0.015):
            lx_lo = max(0, bx - int(frame_w * 0.08))
            lx_hi = max(lx_lo + 4, int(fc_x) - 6)
            if lx_hi > lx_lo + 6 and y_hi > y_lo + 20:
                l_scores = np.mean(sobel_x[y_lo:y_hi, lx_lo:lx_hi], axis=0)
                best_lx = lx_lo + int(np.argmax(l_scores))
                if float(np.max(l_scores)) >= 24.0:
                    est_w = min(int(frame_w * 0.38), (bx + est_w) - best_lx)
                    bx = best_lx
    except Exception:
        pass

    return (bx, by, min(frame_w - bx, est_w), min(frame_h - by, est_h))


def _center_roi_gray(bgr_frame: np.ndarray) -> np.ndarray:
    """Returns center 60% ROI grayscale image (y in 20%..80%, x in 20%..80%)."""
    h, w = bgr_frame.shape[:2]
    gray = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2GRAY)
    return gray[int(h * 0.20):int(h * 0.80), int(w * 0.20):int(w * 0.80)]


class ShotAnalyzer:
    """
    Dynamic Subject-Tracking, Scene-Aware TRACK/FIT_WIDE & Webcam Engine (v4.6).
    """

    def __init__(self):
        self._mp_detector = self._init_blazeface()
        self._haar_detector = self._init_haar_face()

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
                min_detection_confidence=0.58,
            )
            return vision.FaceDetector.create_from_options(options)
        except Exception as ex:
            print(f"[ShotAnalyzer] BlazeFace init warning: {ex}")
            return None

    def _init_haar_face(self):
        for cand in (
            MODEL_HAAR_FRONTAL,
            Path(os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml")),
        ):
            if cand.exists():
                cls = cv2.CascadeClassifier(str(cand))
                if not cls.empty():
                    return cls
        return None

    def detect_faces(self, bgr_frame: np.ndarray, min_conf: float = 0.65) -> List[Dict[str, Any]]:
        """
        Detects faces using BlazeFace (full frame + zoomed left/right outer strips so
        compact corner webcams are detected cleanly), supplemented by strict Haar only
        when BlazeFace misses an edge region.
        """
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
                        if bw >= 22 and bh >= 22:
                            detected.append({
                                "x": bx,
                                "y": by,
                                "w": bw,
                                "h": bh,
                                "score": score,
                                "detector": "blazeface",
                            })

                # Zoomed left/right outer-edge BlazeFace scan for small streamer webcams
                has_left = any((d["x"] + d["w"] * 0.5) < w * 0.35 for d in detected)
                has_right = any((d["x"] + d["w"] * 0.5) > w * 0.65 for d in detected)
                strips: List[Tuple[int, int]] = []
                if not has_left:
                    strips.append((0, int(w * 0.40)))
                if not has_right:
                    strips.append((int(w * 0.60), w))
                for (sx0, sx1) in strips:
                    if sx1 - sx0 < 120:
                        continue
                    crop_rgb = np.ascontiguousarray(rgb[:, sx0:sx1])
                    crop_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=crop_rgb)
                    c_res = self._mp_detector.detect(crop_img)
                    if c_res and c_res.detections:
                        for d in c_res.detections:
                            score = float(d.categories[0].score) if d.categories else 0.0
                            if score < max(0.55, min_conf - 0.05):
                                continue
                            bb = d.bounding_box
                            bx = max(0, sx0 + int(bb.origin_x))
                            by = max(0, int(bb.origin_y))
                            bw = min(w - bx, int(bb.width))
                            bh = min(h - by, int(bb.height))
                            if bw >= 26 and bh >= 26:
                                overlaps = any(
                                    abs((ex["x"] + ex["w"] * 0.5) - (bx + bw * 0.5)) < max(ex["w"], bw) * 0.6
                                    and abs((ex["y"] + ex["h"] * 0.5) - (by + bh * 0.5)) < max(ex["h"], bh) * 0.6
                                    for ex in detected
                                )
                                if not overlaps:
                                    detected.append({
                                        "x": bx,
                                        "y": by,
                                        "w": bw,
                                        "h": bh,
                                        "score": score,
                                        "detector": "blazeface_zoom",
                                    })
            except Exception:
                pass

        if self._haar_detector is not None:
            try:
                gray = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2GRAY)
                faces = self._haar_detector.detectMultiScale(
                    gray,
                    scaleFactor=1.12,
                    minNeighbors=6,
                    minSize=(46, 46),
                )
                for (bx, by, bw, bh) in faces[:6]:
                    bx_i, by_i, bw_i, bh_i = int(bx), int(by), int(bw), int(bh)
                    roi_g = gray[by_i:by_i + bh_i, bx_i:bx_i + bw_i]
                    if roi_g.size == 0 or float(np.std(roi_g)) < 24.0:
                        continue
                    cx_n = (bx_i + bw_i * 0.5) / max(1, w)
                    is_outer_edge = (cx_n < 0.30) or (cx_n > 0.70)
                    if detected and not is_outer_edge:
                        continue
                    # Do not let noisy Haar compete in an outer edge already covered by BlazeFace
                    edge_already_has_bf = any(
                        d["detector"].startswith("blazeface")
                        and ((cx_n < 0.35 and (d["x"] + d["w"] * 0.5) < w * 0.35)
                             or (cx_n > 0.65 and (d["x"] + d["w"] * 0.5) > w * 0.65))
                        for d in detected
                    )
                    if edge_already_has_bf:
                        continue
                    overlaps = any(
                        abs((d["x"] + d["w"] * 0.5) - (bx_i + bw_i * 0.5)) < max(d["w"], bw_i) * 0.6
                        and abs((d["y"] + d["h"] * 0.5) - (by_i + bh_i * 0.5)) < max(d["h"], bh_i) * 0.6
                        for d in detected
                    )
                    if not overlaps:
                        detected.append({
                            "x": bx_i,
                            "y": by_i,
                            "w": bw_i,
                            "h": bh_i,
                            "score": 0.70,
                            "detector": "haar",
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
        Identifies verified stationary corner/edge webcam boxes persisting at the same
        coordinates (delta <= 20px) for >= 4.0 consecutive seconds with face
        confidence >= 0.60 in >= 60% of frames and top/bottom correlation <= 0.40.
        """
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
            faces = self.detect_faces(frame, min_conf=0.60)
            valid_corner_faces = []
            for fc in faces:
                cx = fc["x"] + fc["w"] / 2.0
                norm_cx = cx / frame_w

                if not ((norm_cx < 0.28) or (norm_cx > 0.72)):
                    continue

                bx, by, box_w, box_h = _snap_pip_box_to_edges(frame, fc, frame_w, frame_h)
                area_ratio = (box_w * box_h) / total_area
                if not (0.025 <= area_ratio <= 0.28):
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
                            abs(jbx - abx) <= 22
                            and abs(jby - aby) <= 22
                            and abs(jbw - abw) <= 36
                            and abs(jbh - abh) <= 36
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
            _flags = subprocess.BELOW_NORMAL_PRIORITY_CLASS if sys.platform == "win32" else 0
            res = subprocess.run(cmd, capture_output=True, text=True, creationflags=_flags)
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

    def detect_scene_cuts(
        self,
        video_path: Union[str, Path],
        start_sec: float = 0.0,
        end_sec: Optional[float] = None,
    ) -> List[Tuple[float, float]]:
        """
        Segments a clip using PySceneDetect ContentDetector so camera panning
        resets cleanly on hard cuts rather than dragging across scenes.
        Returns list of (shot_start_sec, shot_end_sec) in clip-relative seconds.
        """
        src_p = Path(video_path)
        cap = cv2.VideoCapture(str(src_p))
        if not cap.isOpened():
            return [(0.0, max(1.0, (end_sec or 30.0) - start_sec))]
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        total_dur = total_frames / fps if fps > 0 else 30.0
        cap.release()

        clip_end = min(total_dur, end_sec) if end_sec is not None else total_dur
        clip_dur = max(0.5, clip_end - start_sec)

        temp_dir = WORKSPACE_DIR / "temp"
        temp_dir.mkdir(parents=True, exist_ok=True)
        temp_slice: Optional[Path] = None
        analyze_target = src_p

        if start_sec > 0.05 or (end_sec is not None and end_sec < total_dur - 0.1):
            temp_slice = temp_dir / f"_scenedetect_{uuid.uuid4().hex[:8]}.mp4"
            cmd = [
                FFMPEG_BINARY, "-y",
                "-ss", f"{start_sec:.3f}",
                "-t", f"{clip_dur:.3f}",
                "-i", str(src_p),
                "-an",
                "-vf", "scale=640:-2,fps=15",
                "-c:v", "libx264", "-preset", "ultrafast", "-crf", "26",
                str(temp_slice),
            ]
            _flags = subprocess.BELOW_NORMAL_PRIORITY_CLASS if sys.platform == "win32" else 0
            res = subprocess.run(cmd, capture_output=True, text=True, creationflags=_flags)
            if res.returncode == 0 and temp_slice.exists():
                analyze_target = temp_slice

        try:
            from scenedetect import open_video, SceneManager
            from scenedetect.detectors import ContentDetector

            video = open_video(str(analyze_target))
            scene_manager = SceneManager()
            scene_manager.add_detector(ContentDetector(threshold=26.0, min_scene_len=8))
            scene_manager.detect_scenes(video, show_progress=False)
            scene_list = scene_manager.get_scene_list()

            if scene_list:
                shots: List[Tuple[float, float]] = []
                for sc_start, sc_end in scene_list:
                    s_t = round(float(sc_start.get_seconds()), 3)
                    e_t = round(min(clip_dur, float(sc_end.get_seconds())), 3)
                    if e_t - s_t >= 0.25:
                        shots.append((s_t, e_t))
                if shots:
                    shots[0] = (0.0, shots[0][1])
                    shots[-1] = (shots[-1][0], round(clip_dur, 3))
                    return shots
        except Exception as ex:
            print(f"[ShotAnalyzer] PySceneDetect fallback to single-shot segmentation: {ex}")
        finally:
            if temp_slice is not None:
                try:
                    temp_slice.unlink(missing_ok=True)
                except Exception:
                    pass

        return [(0.0, round(clip_dur, 3))]

    def _is_ui_countdown_or_wide_art(
        self,
        bgr_frame: np.ndarray,
        mean_flow_mag: float,
        yolo_boxes: List[Tuple[int, int, int, int, float, int]],
        webcam_box: Optional[Dict[str, Any]],
        bot_flow_mag: Optional[float] = None,
    ) -> Tuple[bool, str]:
        """
        Determines whether a frame/shot belongs in `fit_wide` mode:
          - PS5 / game UI countdown screen (e.g. "Playable in:" dark bottom strip with sharp static UI text edges)
          - Wide title art / loading montage (low motion + wide spread visual edges)
          - Two-subject wide shot (>= 2 large subjects separated by > 42% frame width)
        """
        fh, fw = bgr_frame.shape[:2]
        gray = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2GRAY)

        # 1. Two-subject wide shot check (persons/vehicles outside webcam box)
        major_centers: List[float] = []
        for (x1, y1, x2, y2, conf, _cls) in yolo_boxes:
            if conf < 0.38:
                continue
            area_frac = ((x2 - x1) * (y2 - y1)) / float(max(1, fw * fh))
            if area_frac < 0.025:
                continue
            cx_norm = ((x1 + x2) * 0.5) / fw
            cy_norm = ((y1 + y2) * 0.5) / fh
            if webcam_box:
                wx0 = webcam_box.get("x", 0) / fw
                wx1 = (webcam_box.get("x", 0) + webcam_box.get("w", 0)) / fw
                wy0 = webcam_box.get("y", 0) / fh
                wy1 = (webcam_box.get("y", 0) + webcam_box.get("h", 0)) / fh
                if (wx0 - 0.02) <= cx_norm <= (wx1 + 0.02) and (wy0 - 0.02) <= cy_norm <= (wy1 + 0.02):
                    continue
            major_centers.append(cx_norm)

        if len(major_centers) >= 2 and (max(major_centers) - min(major_centers)) > 0.42:
            return True, "two_subject_wide"

        # 2. PS5 / UI countdown bar check: bottom 26% dark (< 46 luma) with crisp UI text edges across width
        bot_ui = gray[int(fh * 0.74):fh, :]
        bot_luma = float(np.mean(bot_ui))
        bot_edges = cv2.Canny(bot_ui, 60, 160)
        bot_left_edges = float(np.mean(bot_edges[:, :int(fw * 0.45)] > 0))
        bot_right_edges = float(np.mean(bot_edges[:, int(fw * 0.55):] > 0))
        if bot_luma < 46.0 and bot_left_edges > 0.004 and bot_right_edges > 0.004:
            return True, "ui_countdown"

        # 3. Low-texture uniform splash / UI settings screen (Rockstar R★ slate, PS5 settings menu)
        # Inspect center/right active band away from corner webcam box
        active_roi = gray[int(fh * 0.10):int(fh * 0.85), int(fw * 0.32):int(fw * 0.96)]
        if active_roi.size > 0 and float(np.std(active_roi)) < 25.5 and len(major_centers) <= 1:
            return True, "ui_menu_or_splash"

        # 4. Wide title art / loading montage check (stationary graphic span across left & right)
        if mean_flow_mag < 0.85 and not major_centers:
            center_band = gray[int(fh * 0.15):int(fh * 0.75), :]
            c_edges = cv2.Canny(center_band, 50, 150)
            left_e = float(np.mean(c_edges[:, int(fw * 0.10):int(fw * 0.40)] > 0))
            right_e = float(np.mean(c_edges[:, int(fw * 0.60):int(fw * 0.90)] > 0))
            if left_e > 0.012 and right_e > 0.012:
                return True, "wide_title_art"

        return False, "track"

    def _compute_frame_focus_x(
        self,
        bgr_frame: np.ndarray,
        prev_gray: Optional[np.ndarray],
        yolo_model: Optional[Any],
        webcam_box: Optional[Dict[str, Any]],
    ) -> Tuple[float, float, float, List[Tuple[int, int, int, int, float, int]], np.ndarray]:
        """
        Computes raw horizontal focus x_norm in [0.0, 1.0], mean optical flow magnitude,
        and bottom-UI flow magnitude for a single frame, ignoring static HUD corners and
        any verified webcam box.
        """
        fh, fw = bgr_frame.shape[:2]
        gray = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2GRAY)

        # Build exclusion mask (1 = active gameplay region, 0 = static HUD corners / webcam)
        mask = np.ones((fh, fw), dtype=np.float32)
        mask[:int(fh * 0.15), :int(fw * 0.15)] = 0.0
        mask[:int(fh * 0.18), int(fw * 0.80):] = 0.0
        mask[int(fh * 0.78):, :int(fw * 0.22)] = 0.0
        mask[int(fh * 0.82):, :] = 0.0  # Exclude bottom 18% raw subtitles/UI
        if webcam_box:
            wx0 = max(0, int(webcam_box.get("x", 0)) - 14)
            wy0 = max(0, int(webcam_box.get("y", 0)) - 14)
            wx1 = min(fw, int(webcam_box.get("x", 0) + webcam_box.get("w", 0)) + 14)
            wy1 = min(fh, int(webcam_box.get("y", 0) + webcam_box.get("h", 0)) + 14)
            mask[wy0:wy1, wx0:wx1] = 0.0

        # Optical flow energy map computed at fast 320x180 resolution
        small_cur = cv2.resize(gray, (320, 180))
        flow_mag = np.zeros((fh, fw), dtype=np.float32)
        mean_flow = 0.0
        bot_flow = 0.0
        if prev_gray is not None:
            try:
                small_prev = prev_gray if prev_gray.shape == (180, 320) else cv2.resize(prev_gray, (320, 180))
                flow = cv2.calcOpticalFlowFarneback(
                    small_prev, small_cur, None, 0.5, 2, 11, 2, 5, 1.1, 0
                )
                mag_small = np.sqrt(flow[..., 0] ** 2 + flow[..., 1] ** 2)
                flow_mag = cv2.resize(mag_small, (fw, fh), interpolation=cv2.INTER_LINEAR)
                mask_sum = max(1.0, float(np.sum(mask)))
                mean_flow = float(np.sum(flow_mag * mask) / mask_sum)
                bot_flow = float(np.mean(flow_mag[int(fh * 0.74):fh, :]))
            except Exception:
                pass

        # YOLO11n detection on CPU (person=0, bicycle=1, car=2, motorcycle=3, bus=5, truck=7)
        yolo_boxes: List[Tuple[int, int, int, int, float, int]] = []
        if yolo_model is not None:
            try:
                res = yolo_model.predict(
                    bgr_frame,
                    imgsz=384,
                    conf=0.28,
                    classes=[0, 1, 2, 3, 5, 7],
                    device="cpu",
                    verbose=False,
                )
                if res and len(res) > 0 and res[0].boxes is not None:
                    for b in res[0].boxes:
                        xyxy = b.xyxy[0].cpu().numpy()
                        conf = float(b.conf[0].cpu().numpy())
                        cls_id = int(b.cls[0].cpu().numpy())
                        x1, y1, x2, y2 = int(xyxy[0]), int(xyxy[1]), int(xyxy[2]), int(xyxy[3])
                        yolo_boxes.append((x1, y1, x2, y2, conf, cls_id))
            except Exception:
                pass

        # Filter YOLO boxes outside webcam & HUD
        scored_targets: List[Tuple[float, float]] = []
        for (x1, y1, x2, y2, conf, cls_id) in yolo_boxes:
            cx = (x1 + x2) * 0.5
            cy = (y1 + y2) * 0.5
            ix, iy = min(fw - 1, max(0, int(cx))), min(fh - 1, max(0, int(cy)))
            if mask[iy, ix] < 0.5:
                continue
            area = max(1.0, float((x2 - x1) * (y2 - y1))) / float(fw * fh)
            if area < 0.008:
                continue
            box_flow = float(np.mean(flow_mag[max(0, y1):min(fh, y2), max(0, x1):min(fw, x2)])) + 0.5
            cls_weight = 1.35 if cls_id == 0 else 1.15
            center_prior = 1.0 - 0.25 * abs((cx / fw) - 0.5)
            score = conf * cls_weight * center_prior * (0.6 + min(area * 6.0, 1.5)) * (1.0 + min(box_flow * 0.3, 1.5))
            scored_targets.append((score, cx / fw))

        # Fast Haar face supplement outside webcam only when YOLO missed speakers/faces
        if not scored_targets and self._haar_detector is not None and not self._haar_detector.empty():
            try:
                haar_boxes = self._haar_detector.detectMultiScale(
                    gray,
                    scaleFactor=1.12,
                    minNeighbors=4,
                    minSize=(22, 22),
                )
                for (hx, hy, hw_box, hh_box) in haar_boxes:
                    fcx = hx + hw_box * 0.5
                    fcy = hy + hh_box * 0.5
                    ix, iy = min(fw - 1, max(0, int(fcx))), min(fh - 1, max(0, int(fcy)))
                    if mask[iy, ix] < 0.5:
                        continue
                    scored_targets.append((1.5, fcx / fw))
            except Exception:
                pass

        if scored_targets:
            scored_targets.sort(key=lambda item: item[0], reverse=True)
            best_x = scored_targets[0][1]
            if len(scored_targets) >= 2 and abs(scored_targets[1][1] - best_x) < 0.18:
                w0, w1 = scored_targets[0][0], scored_targets[1][0]
                best_x = (w0 * scored_targets[0][1] + w1 * scored_targets[1][1]) / max(1e-6, w0 + w1)
            return max(0.0, min(1.0, best_x)), mean_flow, bot_flow, yolo_boxes, small_cur

        # Fallback: optical flow + Sobel visual saliency centroid over active mask (at 320x180)
        small_mask = cv2.resize(mask, (320, 180), interpolation=cv2.INTER_NEAREST)
        sobelx = np.abs(cv2.Sobel(small_cur, cv2.CV_32F, 1, 0, ksize=3))
        sobely = np.abs(cv2.Sobel(small_cur, cv2.CV_32F, 0, 1, ksize=3))
        small_flow = cv2.resize(flow_mag, (320, 180), interpolation=cv2.INTER_LINEAR)
        saliency = (cv2.magnitude(sobelx, sobely) * 0.35 + small_flow * 28.0) * small_mask
        col_weights = np.sum(saliency, axis=0)
        total_w = float(np.sum(col_weights))
        if total_w > 1e-3:
            xs = np.arange(320, dtype=np.float32) / 320.0
            sal_x = float(np.sum(col_weights * xs) / total_w)
            return max(0.0, min(1.0, sal_x)), mean_flow, bot_flow, yolo_boxes, small_cur

        return 0.5, mean_flow, bot_flow, yolo_boxes, small_cur

    def analyze_pan_keyframes(
        self,
        video_path: Union[str, Path],
        start_sec: float = 0.0,
        end_sec: Optional[float] = None,
        webcam_box: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Generates per-shot, scene-cut-aware 2 fps horizontal pan_keyframes:
          Array<{ time_sec: number; x_norm: number; mode: "track" | "fit_wide" }>
        - Uses a fast 640x360 fps=2 sequential FFmpeg probe for 50x faster CPU tracking.
        - Resets camera pan cleanly on PySceneDetect hard cuts (emits boundary pair).
        - Applies dead-zone (0.04) + max pan-velocity clamping (0.35/s) + EMA smoothing.
        """
        src_p = Path(video_path)
        cap_meta = cv2.VideoCapture(str(src_p))
        if not cap_meta.isOpened():
            return [{"time_sec": 0.0, "x_norm": 0.5, "mode": "track"}]
        fps = cap_meta.get(cv2.CAP_PROP_FPS) or 30.0
        total_frames = int(cap_meta.get(cv2.CAP_PROP_FRAME_COUNT))
        orig_w = int(cap_meta.get(cv2.CAP_PROP_FRAME_WIDTH)) or 1920
        orig_h = int(cap_meta.get(cv2.CAP_PROP_FRAME_HEIGHT)) or 1080
        total_dur = total_frames / fps if fps > 0 else 30.0
        cap_meta.release()

        clip_end = min(total_dur, end_sec) if end_sec is not None else total_dur
        clip_dur = max(0.5, clip_end - start_sec)

        shots = self.detect_scene_cuts(src_p, start_sec=start_sec, end_sec=clip_end)
        yolo_model = _load_yolo_model()

        # Extract sequential 640x360 2fps probe to avoid slow 1080p random seeks
        temp_dir = WORKSPACE_DIR / "temp"
        temp_dir.mkdir(parents=True, exist_ok=True)
        probe_mp4 = temp_dir / f"_pan_probe_{uuid.uuid4().hex[:8]}.mp4"
        probe_frames: List[np.ndarray] = []
        probe_w, probe_h = 640, 360

        try:
            cmd = [
                FFMPEG_BINARY, "-y",
                "-ss", f"{start_sec:.3f}",
                "-t", f"{clip_dur:.3f}",
                "-i", str(src_p),
                "-an",
                "-vf", "fps=2,scale=640:360",
                "-c:v", "libx264", "-preset", "ultrafast", "-crf", "24",
                str(probe_mp4),
            ]
            _flags = subprocess.BELOW_NORMAL_PRIORITY_CLASS if sys.platform == "win32" else 0
            res = subprocess.run(cmd, capture_output=True, text=True, creationflags=_flags)
            if res.returncode == 0 and probe_mp4.exists():
                p_cap = cv2.VideoCapture(str(probe_mp4))
                if p_cap.isOpened():
                    while True:
                        ok, p_frame = p_cap.read()
                        if not ok or p_frame is None:
                            break
                        probe_frames.append(p_frame)
                    p_cap.release()
        except Exception as ex:
            print(f"[ShotAnalyzer] Pan probe extraction fallback: {ex}")
        finally:
            try:
                probe_mp4.unlink(missing_ok=True)
            except Exception:
                pass

        scaled_webcam: Optional[Dict[str, Any]] = None
        if webcam_box:
            ref_w = float(max(1, webcam_box.get("frame_width", orig_w)))
            ref_h = float(max(1, webcam_box.get("frame_height", orig_h)))
            sx = float(probe_w) / ref_w
            sy = float(probe_h) / ref_h
            scaled_webcam = {
                **webcam_box,
                "x": int(round(webcam_box.get("x", 0) * sx)),
                "y": int(round(webcam_box.get("y", 0) * sy)),
                "w": int(round(webcam_box.get("w", 0) * sx)),
                "h": int(round(webcam_box.get("h", 0) * sy)),
                "frame_width": probe_w,
                "frame_height": probe_h,
            }

        fallback_cap: Optional[cv2.VideoCapture] = None
        if not probe_frames:
            fallback_cap = cv2.VideoCapture(str(src_p))
            scaled_webcam = webcam_box

        keyframes: List[PanKeyframe] = []

        for s_idx, (shot_s, shot_e) in enumerate(shots):
            shot_samples: List[Tuple[float, float, bool, str]] = []
            prev_gray: Optional[np.ndarray] = None
            t_cur = shot_s

            while t_cur <= shot_e + 1e-3:
                frame: Optional[np.ndarray] = None
                if probe_frames:
                    p_idx = min(len(probe_frames) - 1, max(0, int(round(min(t_cur, clip_dur - 0.02) * 2.0))))
                    frame = probe_frames[p_idx]
                elif fallback_cap is not None and fallback_cap.isOpened():
                    abs_t = start_sec + min(t_cur, clip_dur - 0.02)
                    fallback_cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, int(round(abs_t * fps))))
                    ret, raw_f = fallback_cap.read()
                    if ret and raw_f is not None:
                        frame = cv2.resize(raw_f, (probe_w, probe_h))

                if frame is None:
                    break

                raw_x, mean_flow, bot_flow, yolo_boxes, cur_gray = self._compute_frame_focus_x(
                    frame, prev_gray, yolo_model, scaled_webcam if probe_frames else webcam_box
                )
                is_wide, wide_reason = self._is_ui_countdown_or_wide_art(
                    frame,
                    mean_flow,
                    yolo_boxes,
                    scaled_webcam if probe_frames else webcam_box,
                    bot_flow_mag=bot_flow,
                )
                shot_samples.append((round(t_cur, 3), raw_x, is_wide, wide_reason))
                prev_gray = cur_gray
                if t_cur >= shot_e - 0.05:
                    break
                t_cur = min(shot_e, t_cur + 0.50)

            if not shot_samples:
                keyframes.append(PanKeyframe(time_sec=shot_s, x_norm=0.5, mode="track"))
                continue

            # Shot-level mode consensus: fit_wide if >= 45% of frames in shot need wide view
            wide_votes = sum(1 for _, _, iw, _ in shot_samples if iw)
            shot_mode = "fit_wide" if (wide_votes / len(shot_samples)) >= 0.45 else "track"

            # If shot switches from previous shot, emit boundary end-of-prev-shot keyframe for hard cut snap
            if s_idx > 0 and keyframes:
                prev_kf = keyframes[-1]
                cut_prev_t = max(prev_kf.time_sec + 0.01, round(shot_s - 0.02, 3))
                if cut_prev_t < shot_s:
                    keyframes.append(
                        PanKeyframe(time_sec=cut_prev_t, x_norm=prev_kf.x_norm, mode=prev_kf.mode)
                    )

            if shot_mode == "fit_wide":
                keyframes.append(PanKeyframe(time_sec=shot_s, x_norm=0.5, mode="fit_wide"))
                keyframes.append(PanKeyframe(time_sec=shot_e, x_norm=0.5, mode="fit_wide"))
                continue

            # Smooth pan_x within this shot: dead-zone + max pan velocity + EMA
            def _clamp_pan(val: float) -> float:
                v = max(0.0, min(1.0, val))
                if webcam_box:
                    wc_ref_w = float(max(1, webcam_box.get("frame_width", orig_w)))
                    wc_l = webcam_box.get("x", 0) / wc_ref_w
                    wc_r = (webcam_box.get("x", 0) + webcam_box.get("w", 0)) / wc_ref_w
                    if wc_r < 0.42:
                        v = max(min(0.65, wc_r + 0.18), v)
                    elif wc_l > 0.58:
                        v = min(max(0.35, wc_l - 0.18), v)
                return round(v, 4)

            smoothed_x = _clamp_pan(shot_samples[0][1])
            prev_t = shot_samples[0][0]
            keyframes.append(PanKeyframe(time_sec=shot_samples[0][0], x_norm=smoothed_x, mode="track"))

            for (t_pt, raw_x, _, _) in shot_samples[1:]:
                clamped_raw = _clamp_pan(raw_x)
                dt = max(0.05, t_pt - prev_t)
                delta = clamped_raw - smoothed_x
                if abs(delta) < 0.04:
                    target_step = smoothed_x
                else:
                    ema_target = smoothed_x + 0.45 * delta
                    max_delta = 0.35 * dt
                    step_delta = max(-max_delta, min(max_delta, ema_target - smoothed_x))
                    target_step = _clamp_pan(smoothed_x + step_delta)
                smoothed_x = target_step
                prev_t = t_pt
                keyframes.append(PanKeyframe(time_sec=t_pt, x_norm=smoothed_x, mode="track"))

        if fallback_cap is not None:
            fallback_cap.release()
        if not keyframes:
            return [{"time_sec": 0.0, "x_norm": 0.5, "mode": "track"}]
        return [kf.to_dict() for kf in keyframes]

    def analyze_clip(
        self,
        video_path: Union[str, Path],
        start_sec: float,
        end_sec: float,
    ) -> List[ShotClassification]:
        """
        Analyzes video segment between start_sec and end_sec at 5 fps:
          - Detects DEAD_SCREEN runs (luma < 14 lasting > 0.35s).
          - Detects blank grey/black dead transition frames (full-frame std < 12 & edges < 0.85% for >= 0.25s).
          - Detects static/dimmed loading slates (center-ROI 60% diff < 3.5 for > 2.0s) & purple UI menus.
          - Detects stationary corner/edge webcam PIPs (>= 4.0s lock, 6px inset).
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

        n = len(samples)
        lumas: List[float] = []
        full_stds: List[float] = []
        full_edge_pcts: List[float] = []
        center_diffs: List[float] = []
        center_stds: List[float] = []
        edge_pcts: List[float] = []
        purple_ratios: List[float] = []
        prev_center: Optional[np.ndarray] = None

        for _, frame in samples:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            lumas.append(float(np.mean(gray)))
            full_stds.append(float(np.std(gray)))
            full_edges = cv2.Canny(gray, 50, 150)
            full_edge_pcts.append(float(np.mean(full_edges > 0) * 100.0))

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

        dead_mask = [False] * n
        dead_reasons = [""] * n

        # 1. Mark DEAD_SCREEN runs: luma < 14.0 lasting > 0.35s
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

        # 2. Mark blank grey/black dead transition frames (uniform low variance across entire frame)
        i = 0
        while i < n:
            if not dead_mask[i] and full_stds[i] < 12.0 and full_edge_pcts[i] < 0.85:
                j = i
                while j < n and not dead_mask[j] and full_stds[j] < 12.0 and full_edge_pcts[j] < 0.85:
                    j += 1
                run_dur = (j - i) * 0.20
                if run_dur >= 0.25:
                    for k in range(i, j):
                        dead_mask[k] = True
                        dead_reasons[k] = f"Blank grey/black dead transition (std < 12 for {run_dur:.2f}s)"
                i = j
            else:
                i += 1

        # 3. Mark flat uniform/logo slates (e.g. Rockstar stars slate) lasting >= 0.4s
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

        # 4. Mark purple UI menus (> 1.0s) and static/dimmed center-ROI slates (diff < 3.5 for > 2.0s)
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

        # 5. Stationary corner/edge webcam PIP detection
        webcam_locks = self.evaluate_webcam_temporal_stationarity(samples, frame_w, frame_h)

        # 6. FULL_CAMERA IRL centered face detection (sampled at ~2fps for speed)
        center_faces_by_idx: Dict[int, Dict[str, Any]] = {}
        for idx in range(0, n, 2):
            if dead_mask[idx]:
                continue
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
                    action_notes="Verified stationary corner/edge webcam (>= 4.0s lock, 6px inset)",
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
                        action_notes="Pure gameplay -> dynamic vertical tracking 1080x1920",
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
                or (last.webcam_box and abs(last.webcam_box.x - s.webcam_box.x) <= 20)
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


def analyze_pan_keyframes(
    video_path: Union[str, Path],
    start_sec: float = 0.0,
    end_sec: Optional[float] = None,
    webcam_box: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """Generates scene-aware dynamic horizontal pan keyframes for a clip."""
    analyzer = ShotAnalyzer()
    return analyzer.analyze_pan_keyframes(
        video_path=video_path,
        start_sec=start_sec,
        end_sec=end_sec,
        webcam_box=webcam_box,
    )


def get_clean_cut_timeline(shots: List[ShotClassification]) -> List[ShotClassification]:
    """Returns only the valid shots, excising all DEAD_SCREEN and DEAD_OR_MENU_CUT segments."""
    return [
        s for s in shots
        if s.layout_type not in (ShotLayoutType.DEAD_SCREEN, ShotLayoutType.DEAD_OR_MENU_CUT)
    ]


def get_framer_status() -> Dict[str, Any]:
    """Status probe for studio_server dashboard."""
    yolo_ready = _load_yolo_model() is not None
    return {
        "status": "ready",
        "engine": "dynamic_subject_track_v4_6",
        "yolo_available": yolo_ready,
    }
