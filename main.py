#!/usr/bin/env python3
"""
Autonomous Studio-Grade Viral Reels & Shorts Generator
Unified VICECLIP v4 Pipeline:
  - Full-VOD Discovery & Honest Hook Extraction (backend/viral_clip_hunter.py)
  - Remotion Motion Engine + Shot Analyzer + Audio-Last Whisper + LLM Proofreader (backend/v4_motion_renderer.py)
  - Adversarial 10-Gate Verification (backend/render_qa_gate.py)
  - NLE Web Studio Server on Port 8770 (backend/studio_server.py)
"""

import sys
import os
import re
import json
import math
import argparse
from pathlib import Path
from typing import Optional, List, Dict, Any

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.config import (
    OUTPUT_DIR,
    READY_TO_UPLOAD_DIR,
    WORKSPACE_DIR,
    ensure_directories,
    get_video_output_dir,
    resolve_video_source_info,
)
from backend.asset_bootstrapper import ensure_bootstrap_assets
from backend.ingestor import ingest_media, MediaIngestResult
from backend.presets import get_preset, list_all_presets, StudioPresetConfig
from backend.viral_clip_hunter import discover_top_3_full_timeline_clips, CandidateBit
from backend.v4_motion_renderer import render_candidate_clip_v4
from backend.render_qa_gate import RenderQAGate, RenderQAGateError
from backend.self_healer import run_stage_with_healing
from backend.upload_scheduler import generate_ist_upload_calendar


def sanitize_target_input(raw_target: str) -> str:
    """Extracts clean URL or local video path from raw CLI target input."""
    if not raw_target:
        return ""
    clean = raw_target.strip().strip("'\"")
    if Path(clean).exists():
        return clean
    url_match = re.search(r"https?://[^\s\"']+", clean)
    if url_match:
        return url_match.group(0).rstrip(")\"'>")

    path_match = re.search(
        r"([a-zA-Z]:[\\/][^\s\"']+\.(?:mp4|mkv|mov|webm)|/[^\s\"']+\.(?:mp4|mkv|mov|webm))",
        clean,
    )
    if path_match:
        return path_match.group(0).rstrip(")\"'>")

    return clean


def is_clip_already_rendered(
    slug: str,
    style_preset: Optional[str] = None,
    render_quality: str = "1080p",
    output_dir: Optional[Path] = None,
) -> bool:
    """
    Checks if a verified master + IG clean pair and matching QA metadata exist in the
    target per-video subfolder under ready_to_upload/ (or legacy flat ready_to_upload/).
    Requires valid _meta.json with shot_analyzer_applied, proofreader_applied, bottom crop >= 0.17,
    matching style_preset, and matching render_quality so switching options always re-renders cleanly.
    """
    target_dir = Path(output_dir) if output_dir is not None else READY_TO_UPLOAD_DIR
    master = target_dir / f"{slug}.mp4"
    ig_clean = target_dir / f"{slug}_ig_clean.mp4"
    meta_json = target_dir / f"{slug}_meta.json"
    if output_dir is None and not meta_json.exists():
        matches = [
            p for p in READY_TO_UPLOAD_DIR.rglob(f"{slug}_meta.json")
            if "capcut_drafts" not in p.parts
        ]
        if matches:
            target_dir = matches[0].parent
            master = target_dir / f"{slug}.mp4"
            ig_clean = target_dir / f"{slug}_ig_clean.mp4"
            meta_json = matches[0]
    try:
        if not (
            master.exists()
            and master.stat().st_size > 10000
            and ig_clean.exists()
            and ig_clean.stat().st_size > 10000
            and meta_json.exists()
        ):
            return False
        meta = json.loads(meta_json.read_text(encoding="utf-8"))
        recorded_quality = str(meta.get("render_quality") or "1080p").strip().lower()
        requested_quality = str(render_quality or "1080p").strip().lower()
        return bool(
            meta.get("shot_analyzer_applied") is True
            and meta.get("proofreader_applied") is True
            and meta.get("crop_bottom_pct", 0.0) >= 0.17
            and meta.get("style_preset") == style_preset
            and recorded_quality == requested_quality
        )
    except FileNotFoundError:
        return False
    except Exception:
        return False


def _first_existing_vod_path(
    record: Dict[str, Any],
    expected_id: Optional[str] = None,
) -> Optional[Path]:
    """Checks source_vod_path and vod_path in order and returns the first existing matching local file."""
    for key in ("source_vod_path", "vod_path"):
        val = record.get(key)
        if isinstance(val, str) and val.strip():
            p = Path(val.strip())
            if p.is_file():
                if expected_id is None or _path_matches_source_id(p, expected_id):
                    return p
    return None


def _extract_source_id(record: Dict[str, Any]) -> Optional[str]:
    """Extracts a canonical source identifier from a candidate/cache record if explicitly present."""
    for key in ("source_id", "vod_id", "video_id"):
        val = record.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    for key in ("source_vod_path", "vod_path"):
        val = record.get(key)
        if isinstance(val, str) and val.strip():
            stem = Path(val.strip()).stem
            if stem:
                return stem[:-7] if stem.endswith("_source") else stem
    return None


def _path_matches_source_id(vod_path: Path, expected_id: str) -> bool:
    """Validates that a local VOD path canonically or via sidecar metadata matches expected_id."""
    stem = vod_path.stem[:-7] if vod_path.stem.endswith("_source") else vod_path.stem
    if stem == expected_id:
        return True
    sidecar_cands = [
        OUTPUT_DIR / f"{expected_id}_source.info.json",
        vod_path.with_suffix(".info.json"),
    ]
    for info_cand in sidecar_cands:
        if not info_cand.is_file():
            continue
        try:
            info_d = json.loads(info_cand.read_text(encoding="utf-8"))
            if str(info_d.get("id") or "").strip() != expected_id:
                continue
            fn_raw = info_d.get("_filename")
            if isinstance(fn_raw, str) and fn_raw.strip():
                fn_p = Path(fn_raw.strip())
                if not fn_p.is_absolute():
                    for base in (OUTPUT_DIR, info_cand.parent, ROOT_DIR):
                        cand_p = (base / fn_p).resolve()
                        if cand_p.exists():
                            fn_p = cand_p
                            break
                    else:
                        fn_p = (info_cand.parent / fn_p).resolve()
                else:
                    fn_p = fn_p.resolve()
                if fn_p == vod_path.resolve():
                    return True
        except Exception:
            pass
    return False


def _resolve_rerender_context(clip_identifier: str) -> Dict[str, Any]:
    """Resolves verified source VOD path and any recorded interval/metadata for targetless --re-render-clip."""
    ctx: Dict[str, Any] = {
        "vod_path": None,
        "start_sec": None,
        "end_sec": None,
        "clip_id": None,
        "title": None,
        "hook": None,
        "category": None,
    }
    meta_json = READY_TO_UPLOAD_DIR / f"{clip_identifier}_meta.json"
    if not meta_json.exists():
        nested_meta = [
            p for p in READY_TO_UPLOAD_DIR.rglob(f"{clip_identifier}_meta.json")
            if "capcut_drafts" not in p.parts
        ]
        if nested_meta:
            nested_meta.sort(key=lambda p: p.stat().st_mtime, reverse=True)
            meta_json = nested_meta[0]
    meta_source_id: Optional[str] = None
    rec_asset_id: str = ""
    pending_meta: Dict[str, Any] = {}

    def _vod_asset_matches(vod_p: Optional[Path]) -> bool:
        if vod_p is None:
            return False
        if not rec_asset_id:
            return True
        try:
            st_vod = vod_p.stat()
            cur_asset = f"file:{os.path.normcase(str(vod_p.resolve()))}:{st_vod.st_size}:{st_vod.st_mtime_ns}"
            return cur_asset == rec_asset_id
        except Exception:
            return False

    def _apply_pending_meta() -> None:
        for mk in ("start_sec", "end_sec", "clip_id", "title", "hook", "category"):
            if mk in pending_meta and pending_meta[mk] is not None:
                ctx[mk] = pending_meta[mk]

    if meta_json.exists():
        try:
            meta = json.loads(meta_json.read_text(encoding="utf-8"))
            explicit_meta_id = next(
                (str(meta[k]).strip() for k in ("source_id", "vod_id", "video_id") if isinstance(meta.get(k), str) and meta[k].strip()),
                None,
            )
            meta_source_id = explicit_meta_id or _extract_source_id(meta)
            rec_asset_id = str(meta.get("source_asset_id") or "").strip()
            raw_s = meta.get("edl_start_sec") if meta.get("edl_start_sec") is not None else meta.get("start_sec")
            raw_e = meta.get("edl_end_sec") if meta.get("edl_end_sec") is not None else meta.get("end_sec")
            if raw_s is not None and raw_e is not None:
                try:
                    sf, ef = float(raw_s), float(raw_e)
                    if math.isfinite(sf) and math.isfinite(ef) and 0.0 <= sf < ef:
                        pending_meta["start_sec"] = sf
                        pending_meta["end_sec"] = ef
                except (TypeError, ValueError, OverflowError):
                    pass
            if isinstance(meta.get("clip_id"), str) and meta["clip_id"].strip():
                pending_meta["clip_id"] = meta["clip_id"].strip()
            if isinstance(meta.get("title"), str) and meta["title"].strip():
                pending_meta["title"] = meta["title"].strip()
            if isinstance(meta.get("honest_hook"), str) and meta["honest_hook"].strip():
                pending_meta["hook"] = meta["honest_hook"].strip()
            if isinstance(meta.get("story_category"), str) and meta["story_category"].strip():
                pending_meta["category"] = meta["story_category"].strip()
            existing_meta_vod = _first_existing_vod_path(meta, expected_id=explicit_meta_id)
            if existing_meta_vod is not None and _vod_asset_matches(existing_meta_vod):
                _apply_pending_meta()
                ctx["vod_path"] = existing_meta_vod
                return ctx
        except Exception:
            pass

    selected_file = WORKSPACE_DIR / "candidates" / "selected_clips.json"
    selected_source_id: Optional[str] = None
    if selected_file.exists():
        try:
            raw_sel = json.loads(selected_file.read_text(encoding="utf-8-sig"))
            if isinstance(raw_sel, list):
                selected_list = raw_sel
            elif isinstance(raw_sel, dict):
                selected_list = raw_sel.get("clips", []) if isinstance(raw_sel.get("clips"), list) else []
            else:
                selected_list = []
            for c in selected_list:
                if isinstance(c, dict) and (c.get("slug") == clip_identifier or c.get("bit_id") == clip_identifier):
                    rec_source_id = _extract_source_id(c)
                    if meta_source_id and rec_source_id != meta_source_id:
                        continue
                    selected_source_id = rec_source_id or meta_source_id
                    existing_sel_vod = _first_existing_vod_path(c, expected_id=selected_source_id)
                    if existing_sel_vod is not None and _vod_asset_matches(existing_sel_vod):
                        _apply_pending_meta()
                        if ctx["start_sec"] is None and c.get("start_sec") is not None and c.get("end_sec") is not None:
                            try:
                                sf, ef = float(c["start_sec"]), float(c["end_sec"])
                                if math.isfinite(sf) and math.isfinite(ef) and 0.0 <= sf < ef:
                                    ctx["start_sec"] = sf
                                    ctx["end_sec"] = ef
                            except (TypeError, ValueError, OverflowError):
                                pass
                        ctx["vod_path"] = existing_sel_vod
                        return ctx
                    if not rec_asset_id and ctx["start_sec"] is None and c.get("start_sec") is not None and c.get("end_sec") is not None:
                        try:
                            sf, ef = float(c["start_sec"]), float(c["end_sec"])
                            if math.isfinite(sf) and math.isfinite(ef) and 0.0 <= sf < ef:
                                ctx["start_sec"] = sf
                                ctx["end_sec"] = ef
                        except (TypeError, ValueError, OverflowError):
                            pass
                    break
        except Exception:
            pass

    trusted_id = meta_source_id or selected_source_id
    if trusted_id:
        transcript_cache = WORKSPACE_DIR / "cache" / f"transcript_{trusted_id}.json"
        if transcript_cache.exists():
            try:
                t_data = json.loads(transcript_cache.read_text(encoding="utf-8-sig"))
                vod_str = t_data.get("vod_path")
                cache_source_id = _extract_source_id(t_data)
                if vod_str and cache_source_id == trusted_id and str(t_data.get("video_id") or cache_source_id) == trusted_id:
                    cached_p = Path(vod_str)
                    if cached_p.is_file() and _path_matches_source_id(cached_p, trusted_id) and _vod_asset_matches(cached_p):
                        _apply_pending_meta()
                        ctx["vod_path"] = cached_p
                        return ctx
            except Exception:
                pass

    if trusted_id:
        out_vod = OUTPUT_DIR / f"{trusted_id}_source.mp4"
        if out_vod.is_file() and _path_matches_source_id(out_vod, trusted_id) and _vod_asset_matches(out_vod):
            _apply_pending_meta()
            ctx["vod_path"] = out_vod
            return ctx

    default_vod = WORKSPACE_DIR / "raw_vods" / "rvY2pK7ZI0w.mp4"
    if default_vod.is_file() and trusted_id == default_vod.stem and _vod_asset_matches(default_vod):
        _apply_pending_meta()
        ctx["vod_path"] = default_vod
        return ctx
    return ctx


def _resolve_rerender_source(clip_identifier: str) -> Optional[Path]:
    """Resolves the source VOD path tied to a targetless --re-render-clip invocation."""
    return _resolve_rerender_context(clip_identifier).get("vod_path")


def select_candidates(
    candidates: List[CandidateBit],
    auto_all: bool = False,
    clip_indices: Optional[str] = None,
    max_clips: Optional[int] = None,
) -> List[CandidateBit]:
    """Selects candidate clips via CLI flags, rejecting negative limits consistently across all paths."""
    if max_clips is not None and max_clips < 0:
        raise ValueError(f"Invalid --max-clips ({max_clips}): must be >= 0 (0 for uncapped).")
    if not candidates:
        return []
    if auto_all:
        return candidates[:max_clips] if max_clips is not None and max_clips > 0 else candidates
    if clip_indices:
        chosen: List[CandidateBit] = []
        for part in clip_indices.split(","):
            part = part.strip()
            try:
                idx = int(part)
            except (TypeError, ValueError, OverflowError):
                continue
            if 1 <= idx <= len(candidates):
                chosen.append(candidates[idx - 1])
        if chosen:
            return chosen[:max_clips] if max_clips is not None and max_clips > 0 else chosen
    effective_cap = 3 if max_clips is None else max_clips
    return candidates[:effective_cap] if effective_cap else candidates


def run_pipeline(
    target: str,
    cookie_file: Optional[str] = None,
    max_clips: Optional[int] = None,
    auto_all: bool = False,
    clip_indices: Optional[str] = None,
    force_rediscover: bool = False,
    style: Optional[str] = None,
    whisper_model: Optional[str] = None,
    re_render_clip: Optional[str] = None,
    subtitles: Optional[str] = None,
    renderer: str = "remotion",
    quality: str = "1080p",
    start_sec: Optional[float] = None,
    end_sec: Optional[float] = None,
    output_slug: Optional[str] = None,
    clip_title: Optional[str] = None,
    hook_banner: Optional[str] = None,
    story_category: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Runs the unified VICECLIP v4 end-to-end discovery, render, and QA pipeline."""
    if max_clips is not None and max_clips < 0:
        raise ValueError(f"Invalid --max-clips ({max_clips}): must be >= 0 (0 for uncapped).")
    renderer_clean = (renderer or "remotion").strip().lower()
    if renderer_clean not in ("remotion", "ffmpeg"):
        raise ValueError(f"Unsupported renderer '{renderer}'; choose 'remotion' or 'ffmpeg'.")

    subtitles_path: Optional[Path] = None
    if subtitles:
        subtitles_path = Path(subtitles).expanduser().resolve()
        if not subtitles_path.is_file():
            raise FileNotFoundError(f"Manual subtitles file not found: {subtitles_path}")

    if (start_sec is None) != (end_sec is None):
        raise ValueError("Incomplete re-render interval: pass both --start-sec and --end-sec, or neither.")
    if re_render_clip and start_sec is not None and end_sec is not None:
        exp_s, exp_e = float(start_sec), float(end_sec)
        if not (math.isfinite(exp_s) and math.isfinite(exp_e) and 0.0 <= exp_s < exp_e):
            raise ValueError(f"Invalid explicit re-render interval: {start_sec}..{end_sec}")

    target = sanitize_target_input(target)
    print("=" * 80)
    print("VICECLIP v4 UNIFIED PRODUCTION PIPELINE (Remotion Motion + Audio-Last ASR)")
    print("=" * 80)

    ensure_directories()
    run_stage_with_healing("asset_bootstrapper", ensure_bootstrap_assets)

    # Resolve local video path directly or ingest via yt-dlp
    target_path = Path(target)
    ingest_result: Optional[MediaIngestResult] = None
    if target_path.exists() and target_path.is_file():
        vod_path = target_path.resolve()
        print(f"[Pipeline] Using local VOD: {vod_path}")
    else:
        ingest_result = run_stage_with_healing(
            "ingestor",
            ingest_media,
            target,
            cookie_file=cookie_file,
        )
        vod_path = ingest_result.high_res_video_path

    source_info = resolve_video_source_info(
        vod_path=vod_path,
        source_title=ingest_result.title if ingest_result is not None else None,
        video_id=ingest_result.video_id if ingest_result is not None else None,
        source_url=ingest_result.source if ingest_result is not None else target,
    )
    video_output_dir = get_video_output_dir(
        source_title=source_info["source_title"],
        video_id=source_info["video_id"],
        base_dir=READY_TO_UPLOAD_DIR,
        vod_path=vod_path,
        create=True,
    )
    print(f"[Pipeline] Per-video output directory: {video_output_dir}")

    active_preset: Optional[StudioPresetConfig] = None
    if style:
        active_preset = get_preset(style)
        print(f"[Pipeline] Active Style Preset: {active_preset.name} ({active_preset.id})")

    wm = whisper_model or os.getenv("WHISPER_MODEL", "medium")
    if (start_sec is None) != (end_sec is None):
        raise ValueError("Incomplete re-render interval: pass both --start-sec and --end-sec, or neither.")
    if re_render_clip and start_sec is not None and end_sec is not None:
        exp_s, exp_e = float(start_sec), float(end_sec)
        if not (math.isfinite(exp_s) and math.isfinite(exp_e) and 0.0 <= exp_s < exp_e):
            raise ValueError(f"Invalid explicit re-render interval: {start_sec}..{end_sec}")
        from types import SimpleNamespace
        exp_slug = (output_slug or re_render_clip).strip()
        exp_title = (clip_title or f"Reel ({re_render_clip})").strip()
        exp_hook = (hook_banner or "GTA 6 HIGHLIGHT").strip()
        exp_cat = (story_category or "gameplay_chaos").strip()
        selected = [
            SimpleNamespace(
                slug=exp_slug,
                bit_id=re_render_clip,
                start_sec=exp_s,
                end_sec=exp_e,
                title=exp_title,
                honest_hook=exp_hook,
                score=90.0,
                to_dict=lambda: {
                    "slug": exp_slug,
                    "clip_id": re_render_clip,
                    "title": exp_title,
                    "honest_hook": exp_hook,
                    "start_sec": exp_s,
                    "end_sec": exp_e,
                    "story_category": exp_cat,
                },
            )
        ]
    else:
        candidates = discover_top_3_full_timeline_clips(vod_path, whisper_model_name=wm)

        if re_render_clip:
            selected = [c for c in candidates if c.slug == re_render_clip or c.bit_id == re_render_clip]
            if not selected:
                raise ValueError(f"Clip '{re_render_clip}' not found in discovered candidates.")
            if output_slug and output_slug.strip():
                override_slug = output_slug.strip()
                for cand_b in selected:
                    cand_b.slug = override_slug
        else:
            selected = select_candidates(
                candidates,
                auto_all=auto_all,
                clip_indices=clip_indices,
                max_clips=max_clips,
            )

    qa_gate = RenderQAGate(ready_dir=video_output_dir)
    generated_reels: List[Dict[str, Any]] = []
    requested_preset_id = active_preset.id if active_preset is not None else None

    for idx, bit in enumerate(selected, start=1):
        print(f"\n[{idx}/{len(selected)}] Rendering '{bit.slug}' ({bit.start_sec:.1f}s -> {bit.end_sec:.1f}s)...")
        skip_render = False
        can_reuse = (
            not re_render_clip
            and not force_rediscover
            and subtitles_path is None
            and renderer_clean == "remotion"
            and is_clip_already_rendered(
                bit.slug,
                style_preset=requested_preset_id,
                render_quality=quality,
                output_dir=video_output_dir,
            )
        )
        if can_reuse:
            try:
                qa_results = qa_gate.verify_clip_pair(bit.slug, extract_proof_frames=False, source_vod_path=vod_path)
                print(f"  [Resume] Already rendered & QA-verified ({len(qa_results)} gates): {bit.slug}")
                skip_render = True
                generated_reels.append({
                    "clip_id": bit.slug,
                    "title": bit.title,
                    "virality_score": bit.score,
                    "video_folder": video_output_dir.name,
                    "source_title": source_info["source_title"],
                    "source_url": source_info["source_url"],
                    "file": str(video_output_dir / f"{bit.slug}.mp4"),
                    "ig_clean": str(video_output_dir / f"{bit.slug}_ig_clean.mp4"),
                    "caption": bit.honest_hook,
                })
            except RenderQAGateError as qa_err:
                print(f"  [Resume] Existing pair failed QA ({qa_err}); re-rendering {bit.slug}...")
        if not skip_render:
            cand_dict = bit.to_dict()
            if requested_preset_id is not None:
                cand_dict["style_preset"] = requested_preset_id
            if subtitles_path is not None:
                cand_dict["manual_subtitles_path"] = str(subtitles_path)
            cand_dict["renderer"] = renderer_clean
            cand_dict["quality"] = quality
            cand_dict["source_title"] = source_info["source_title"]
            cand_dict["source_url"] = source_info["source_url"]
            if source_info["video_id"]:
                cand_dict["source_id"] = source_info["video_id"]
            meta = render_candidate_clip_v4(candidate=cand_dict, vod_path=vod_path)
            qa_results = qa_gate.verify_clip_pair(bit.slug, extract_proof_frames=True, source_vod_path=vod_path)
            print(f"  [QA] Passed all {len(qa_results)} gates for {bit.slug}")
            generated_reels.append({
                "clip_id": bit.slug,
                "title": bit.title,
                "virality_score": bit.score,
                "video_folder": meta.get("video_folder", video_output_dir.name),
                "source_title": meta.get("source_title", source_info["source_title"]),
                "source_url": meta.get("source_url", source_info["source_url"]),
                "file": meta["files"]["master_mp4"],
                "ig_clean": meta["files"]["ig_clean_mp4"],
                "caption": bit.honest_hook,
            })

    if generated_reels:
        try:
            generate_ist_upload_calendar(
                generated_reels,
                output_path=video_output_dir / "upload_schedule_ist.json",
            )
        except Exception as sched_err:
            print(f"[Pipeline] IST schedule note: {sched_err}")

    print("\n" + "=" * 80)
    print(f"PIPELINE COMPLETE: {len(generated_reels)} verified reel pair(s) in {video_output_dir}")
    print("=" * 80)
    return generated_reels


def main():
    parser = argparse.ArgumentParser(
        description="VICECLIP v4 Unified Viral Reels & Shorts Generator"
    )
    parser.add_argument("target", nargs="?", default="", help="YouTube URL or local video file path")
    parser.add_argument("--ui", action="store_true", help="Launch Web Studio dashboard on http://127.0.0.1:8770")
    parser.add_argument("--qa-heal", action="store_true", help="Run autonomous headless browser QA self-healer")
    parser.add_argument("--cookie-file", default=None, help="Path to YouTube cookies.txt file")
    parser.add_argument("--max-clips", type=int, default=None, help="Maximum clips to produce (default: 3, or all with --auto-all)")
    parser.add_argument("--auto-all", action="store_true", help="Produce all discovered clips non-interactively")
    parser.add_argument("--clip-indices", default=None, help="Comma-separated 1-based clip indices")
    parser.add_argument("--force-rediscover", action="store_true", help="Re-render even if outputs exist")
    parser.add_argument("--whisper-model", default=None, help="Whisper model override")
    parser.add_argument("--style", default=None, help="Studio preset ID (see backend/presets.py)")
    parser.add_argument("--quality", default="1080p", help="Render target quality label (render-only; default: 1080p)")
    parser.add_argument("--re-render-clip", default=None, help="Re-render a specific clip slug")
    parser.add_argument("--subtitles", default=None, help="Optional manual subtitles file override")
    parser.add_argument("--renderer", default="remotion", help="Renderer mode ('remotion' or 'ffmpeg')")
    parser.add_argument("--start-sec", type=float, default=None, help="Explicit EDL start timestamp for re-render")
    parser.add_argument("--end-sec", type=float, default=None, help="Explicit EDL end timestamp for re-render")
    parser.add_argument("--output-slug", default=None, help="Explicit output artifact slug for re-render")
    parser.add_argument("--clip-title", default=None, help="Explicit title for direct interval re-render")
    parser.add_argument("--hook-banner", default=None, help="Explicit hook banner for direct interval re-render")
    parser.add_argument("--story-category", default=None, help="Explicit story category for direct interval re-render")

    args = parser.parse_args()

    if args.ui:
        from backend.studio_server import start_server
        start_server(auto_open=True)
        return

    if args.qa_heal:
        from backend.ui_self_healer_agent import run_self_healing_loop
        run_self_healing_loop()
        return

    if not args.target:
        if args.re_render_clip:
            recovered_ctx = _resolve_rerender_context(args.re_render_clip)
            recovered = recovered_ctx.get("vod_path")
            if recovered is not None:
                args.target = str(recovered)
                if (
                    args.start_sec is None
                    and args.end_sec is None
                    and recovered_ctx.get("start_sec") is not None
                    and recovered_ctx.get("end_sec") is not None
                ):
                    args.start_sec = recovered_ctx["start_sec"]
                    args.end_sec = recovered_ctx["end_sec"]
                    args.output_slug = args.output_slug or args.re_render_clip
                    args.re_render_clip = recovered_ctx.get("clip_id") or args.re_render_clip
                    args.clip_title = args.clip_title or recovered_ctx.get("title")
                    args.hook_banner = args.hook_banner or recovered_ctx.get("hook")
                    args.story_category = args.story_category or recovered_ctx.get("category")
            else:
                parser.error(f"Could not recover source VOD for --re-render-clip '{args.re_render_clip}'; pass target explicitly.")
        else:
            parser.error("target argument is required (or pass --ui to open Web Studio)")

    if args.whisper_model:
        os.environ["WHISPER_MODEL"] = args.whisper_model

    run_pipeline(
        target=args.target,
        cookie_file=args.cookie_file,
        max_clips=args.max_clips,
        auto_all=args.auto_all,
        clip_indices=args.clip_indices,
        force_rediscover=args.force_rediscover,
        style=args.style,
        whisper_model=args.whisper_model,
        re_render_clip=args.re_render_clip,
        subtitles=args.subtitles,
        renderer=args.renderer,
        quality=args.quality,
        start_sec=args.start_sec,
        end_sec=args.end_sec,
        output_slug=args.output_slug,
        clip_title=args.clip_title,
        hook_banner=args.hook_banner,
        story_category=args.story_category,
    )


if __name__ == "__main__":
    main()
