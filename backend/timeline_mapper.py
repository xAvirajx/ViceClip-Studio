import os
import shutil
import tempfile
import subprocess
import json
from pathlib import Path
from typing import List, Dict, Any, Tuple
from copy import deepcopy

from backend.config import FFMPEG_BINARY, OUTPUT_DIR, SILENCE_THRESHOLD_SEC
from backend.models import ClipEDL, HinglishTranscript, WordItem, BRollInsert, SilenceGap
from backend.progress_ui import run_ffmpeg_with_progress


PERCEPTUAL_SUBTITLE_OFFSET_SEC = 0.250  # -250ms so subtitles visually lead vocal onset for snappy reading


class RemappedTimelineResult:
    def __init__(
        self,
        jumpcut_video_path: Path,
        duration: float,
        remapped_edl: ClipEDL,
        remapped_words: List[WordItem],
        segments: List[Tuple[float, float]],
        tease_duration: float = 0.0,
    ):
        self.jumpcut_video_path = jumpcut_video_path
        self.duration = duration
        self.remapped_edl = remapped_edl
        self.remapped_words = remapped_words
        self.segments = segments
        self.tease_duration = tease_duration


def compute_jumpcut_segments(
    clip_start: float,
    clip_end: float,
    silence_gaps: List[SilenceGap]
) -> List[Tuple[float, float]]:
    """
    Computes retained segments between clip_start and clip_end by cutting out
    silences > SILENCE_THRESHOLD_SEC (0.35s).
    """
    # Filter silence gaps that intersect with [clip_start, clip_end]
    relevant_gaps: List[Tuple[float, float]] = []
    for g in silence_gaps:
        # Check intersection
        g_start = max(g.start, clip_start)
        g_end = min(g.end, clip_end)
        if (g_end - g_start) >= SILENCE_THRESHOLD_SEC:
            relevant_gaps.append((g_start, g_end))

    # Sort gaps
    relevant_gaps.sort(key=lambda x: x[0])

    # Build active speech segments
    retained_segments: List[Tuple[float, float]] = []
    cursor = clip_start

    for g_start, g_end in relevant_gaps:
        if g_start > cursor:
            # Retain non-silence segment
            retained_segments.append((round(cursor, 3), round(g_start, 3)))
        cursor = max(cursor, g_end)

    if cursor < clip_end:
        retained_segments.append((round(cursor, 3), round(clip_end, 3)))

    # Fallback: if silence gaps resulted in 0 segments or too short, keep original window
    if not retained_segments:
        retained_segments = [(round(clip_start, 3), round(clip_end, 3))]

    return retained_segments


def remap_timestamp(t: float, segments: List[Tuple[float, float]]) -> float:
    """
    Maps an original video timestamp `t` to the post-jump-cut timeline.
    Accumulates the lengths of all prior segments.
    """
    accumulated_time = 0.0
    for s_start, s_end in segments:
        seg_duration = s_end - s_start
        if t < s_start:
            # Timestamp falls before or during a cut silence; clamp to current start
            return round(accumulated_time, 3)
        elif s_start <= t <= s_end:
            # Timestamp is inside this retained segment
            return round(accumulated_time + (t - s_start), 3)
        else:
            accumulated_time += seg_duration

    # If t is after all segments, clamp to total duration
    return round(accumulated_time, 3)


def execute_ffmpeg_jumpcut(
    source_video_path: Path,
    output_path: Path,
    segments: List[Tuple[float, float]]
) -> Path:
    """
    Renders the jump-cut video using fast input-seeking slices and concat demuxer.
    Uses -ss BEFORE -i so FFmpeg never decodes unneeded footage from long videos.
    Produces a seamless, fast-paced speaker video with silences excised,
    streaming real-time progress to the terminal via rich and pinging the supervisor watchdog.
    """
    total_duration = max(sum(s[1] - s[0] for s in segments), 1.0)
    label = f"Excising silences & jump-cutting: {output_path.name}"

    if len(segments) == 1:
        s_start, s_end = segments[0]
        cmd = [
            FFMPEG_BINARY, "-y",
            "-ss", f"{s_start:.3f}",
            "-to", f"{s_end:.3f}",
            "-i", str(source_video_path),
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-crf", "18",
            "-c:a", "aac",
            "-b:a", "192k",
            str(output_path)
        ]
        run_ffmpeg_with_progress(cmd, total_duration, label)
        return output_path

    # Multi-segment extraction with fast input seeking
    temp_dir = Path(tempfile.mkdtemp(prefix="jumpcut_slices_"))
    slice_files: List[Path] = []
    try:
        for idx, (s_start, s_end) in enumerate(segments):
            dur = max(s_end - s_start, 0.05)
            slice_path = temp_dir / f"slice_{idx:03d}.mp4"
            slice_files.append(slice_path)
            slice_cmd = [
                FFMPEG_BINARY, "-y",
                "-ss", f"{s_start:.3f}",
                "-t", f"{dur:.3f}",
                "-i", str(source_video_path),
                "-c:v", "libx264",
                "-preset", "ultrafast",
                "-crf", "18",
                "-c:a", "aac",
                "-b:a", "192k",
                str(slice_path)
            ]
            run_ffmpeg_with_progress(
                slice_cmd,
                dur,
                f"Slicing segment {idx+1}/{len(segments)} ({dur:.1f}s)"
            )

        # Build concat list file
        concat_list_file = temp_dir / "concat_list.txt"
        with open(concat_list_file, "w", encoding="utf-8") as f:
            for sf in slice_files:
                f.write(f"file '{sf.as_posix()}'\n")

        # Fast concat demuxer
        concat_cmd = [
            FFMPEG_BINARY, "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", str(concat_list_file),
            "-c", "copy",
            "-movflags", "+faststart",
            str(output_path)
        ]
        res = subprocess.run(concat_cmd, capture_output=True, text=True)
        if res.returncode != 0 or not output_path.exists() or output_path.stat().st_size == 0:
            # Fallback to re-encode concat if stream copy fails
            reencode_cmd = [
                FFMPEG_BINARY, "-y",
                "-f", "concat",
                "-safe", "0",
                "-i", str(concat_list_file),
                "-c:v", "libx264",
                "-preset", "ultrafast",
                "-crf", "18",
                "-c:a", "aac",
                "-b:a", "192k",
                "-movflags", "+faststart",
                str(output_path)
            ]
            run_ffmpeg_with_progress(reencode_cmd, total_duration, f"Merging slices into {output_path.name}")

    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)

    return output_path


def remap_clip_timeline(
    source_video_path: Path,
    clip_edl: ClipEDL,
    full_transcript: HinglishTranscript,
    silence_gaps: List[SilenceGap],
    enable_cold_teaser: bool = False
) -> RemappedTimelineResult:
    """
    1. Computes optional cold-open teaser segment (0.0 to 2.5s) from high-shock moment (disabled by default).
    2. Cuts out silence gaps > 0.35s within the main clip window.
    3. Renders the jumpcut video via FFmpeg filter_complex concatenation.
    4. Remaps all word timestamps with -250ms perceptual sync offset so subtitles visually lead speech.
    5. Remaps zoom keyframes and B-roll inserts to post-jump-cut time.
    """
    clip_id = clip_edl.clip_id
    output_video_path = OUTPUT_DIR / f"{clip_id}_jumpcut.mp4"

    # Step 1: Check for micro-hook cold-open teaser (climax sentence teaser, 0.5s to 2.5s)
    # Disabled by default unless --enable-cold-teaser or ENABLE_COLD_TEASER=true
    teaser_allowed = enable_cold_teaser or os.getenv("ENABLE_COLD_TEASER", "false").lower() in ("true", "1")
    tease_seg: Optional[Tuple[float, float]] = None
    tease_dur: float = 0.0
    if teaser_allowed and clip_edl.cold_open_tease_start is not None and clip_edl.cold_open_tease_end is not None:
        t_start = float(clip_edl.cold_open_tease_start)
        t_end = float(clip_edl.cold_open_tease_end)
        raw_dur = t_end - t_start
        if raw_dur >= 0.5:
            tease_dur = round(min(2.5, raw_dur), 3)
            tease_seg = (round(t_start, 3), round(t_start + tease_dur, 3))
            print(f"[TimelineMapper] [{clip_id}] Splicing {tease_dur:.2f}s cold-open teaser ({tease_seg[0]}s -> {tease_seg[1]}s) at 0:00.")
    else:
        print(f"[TimelineMapper] [{clip_id}] Cold-open teaser disabled by default (seamless uninterrupted dialogue).")

    # Step 2: Compute retained jump-cut segments for the main clip
    main_segments = compute_jumpcut_segments(clip_edl.start_time, clip_edl.end_time, silence_gaps)
    main_duration = sum(s[1] - s[0] for s in main_segments)

    # Combined segments for FFmpeg concat
    all_segments: List[Tuple[float, float]] = []
    if tease_seg is not None:
        all_segments.append(tease_seg)
    all_segments.extend(main_segments)

    total_post_cut_duration = round(tease_dur + main_duration, 3)
    print(f"[TimelineMapper] [{clip_id}] Original: {clip_edl.start_time:.1f}s -> {clip_edl.end_time:.1f}s ({(clip_edl.end_time - clip_edl.start_time):.1f}s). Total post-jump-cut (incl. teaser): {total_post_cut_duration:.2f}s ({len(all_segments)} segments).")

    # Step 3: Render jumpcut video
    execute_ffmpeg_jumpcut(source_video_path, output_video_path, all_segments)

    # Step 4: Remap words with -250ms perceptual sync offset (leads vocal onset for snappy lip-sync)
    remapped_words: List[WordItem] = []

    # 4a. If teaser exists, map teaser words into [0.0, tease_dur]
    if tease_seg is not None:
        for w in full_transcript.words:
            if w.end >= tease_seg[0] and w.start <= tease_seg[1]:
                raw_s = w.start - tease_seg[0]
                raw_e = w.end - tease_seg[0]
                new_start = max(0.0, raw_s - PERCEPTUAL_SUBTITLE_OFFSET_SEC)
                new_end = max(new_start + 0.12, raw_e - PERCEPTUAL_SUBTITLE_OFFSET_SEC)
                if new_start < tease_dur:
                    remapped_words.append(
                        WordItem(
                            word=w.word,
                            start=round(new_start, 3),
                            end=round(min(new_end, tease_dur), 3),
                            is_emphasis=True,
                            speaker=getattr(w, "speaker", None)
                        )
                    )

    # 4b. Map main clip words onto [tease_dur, total_post_cut_duration]
    for w in full_transcript.words:
        if w.end >= clip_edl.start_time and w.start <= clip_edl.end_time:
            mapped_start = remap_timestamp(w.start, main_segments) + tease_dur
            mapped_end = remap_timestamp(w.end, main_segments) + tease_dur

            new_start = max(0.0, mapped_start - PERCEPTUAL_SUBTITLE_OFFSET_SEC)
            new_end = max(new_start + 0.12, mapped_end - PERCEPTUAL_SUBTITLE_OFFSET_SEC)

            if new_start < total_post_cut_duration:
                remapped_words.append(
                    WordItem(
                        word=w.word,
                        start=round(new_start, 3),
                        end=round(min(new_end, total_post_cut_duration), 3),
                        is_emphasis=w.is_emphasis or (w.word.lower() in [ew.lower() for ew in clip_edl.emphasis_words]),
                        speaker=getattr(w, "speaker", None)
                    )
                )

    # Sort all remapped words chronologically
    remapped_words.sort(key=lambda x: x.start)

    # Step 5: Remap zoom keyframes (with rhythmic punch-in at tease start if teaser exists)
    remapped_zooms: List[float] = []
    if tease_dur > 0.0:
        remapped_zooms.append(0.1)  # Punch-in immediately on the cold-open tease

    for z in clip_edl.zoom_keyframes:
        abs_z = clip_edl.start_time + z
        if clip_edl.start_time <= abs_z <= clip_edl.end_time:
            new_z = remap_timestamp(abs_z, main_segments) + tease_dur
            if new_z < total_post_cut_duration - 1.0:
                remapped_zooms.append(round(new_z, 3))

    # Step 6: Remap B-roll inserts (shifted past the teaser)
    remapped_brolls: List[BRollInsert] = []
    for br in clip_edl.broll_inserts:
        abs_br_start = clip_edl.start_time + br.start_sec
        abs_br_end = clip_edl.start_time + br.end_sec
        new_br_start = remap_timestamp(abs_br_start, main_segments) + tease_dur
        new_br_end = remap_timestamp(abs_br_end, main_segments) + tease_dur

        # Ensure minimum B-roll duration of 2.0s
        if new_br_end <= new_br_start + 1.0:
            new_br_end = min(new_br_start + 2.5, total_post_cut_duration)

        if new_br_start < total_post_cut_duration:
            remapped_brolls.append(
                BRollInsert(
                    start_sec=round(new_br_start, 3),
                    end_sec=round(min(new_br_end, total_post_cut_duration), 3),
                    search_query=br.search_query,
                    transition_sfx=br.transition_sfx,
                    local_path=br.local_path
                )
            )

    # Update EDL with remapped keyframes
    updated_edl = deepcopy(clip_edl)
    updated_edl.zoom_keyframes = sorted(list(set(remapped_zooms)))
    updated_edl.broll_inserts = remapped_brolls

    return RemappedTimelineResult(
        jumpcut_video_path=output_video_path,
        duration=total_post_cut_duration,
        remapped_edl=updated_edl,
        remapped_words=remapped_words,
        segments=all_segments,
        tease_duration=tease_dur
    )
