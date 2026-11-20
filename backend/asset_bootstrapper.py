"""
Autonomous Asset Bootstrapper & Audio Synthesizer
Ensures all required audio, SFX, and ambient assets exist for Remotion compositions.
Synthesizes clean 16-bit PCM WAV & MP3 waveforms (whoosh, pop, riser, sub_drop, bg_music)
using Python's wave + math modules with zero external network dependencies.
"""

import os
import wave
import struct
import math
import random
import subprocess
from pathlib import Path
from typing import Dict, Optional

from backend.config import (
    REMOTION_ASSETS_DIR,
    REMOTION_PUBLIC_DIR,
    FFMPEG_BINARY,
    ensure_directories
)


def generate_sine_pcm(
    freq_start: float,
    freq_end: float,
    duration: float,
    volume: float = 0.5,
    sample_rate: int = 44100
) -> bytes:
    """Generate raw 16-bit mono PCM bytes with linear frequency ramp and exponential envelope."""
    total_samples = int(duration * sample_rate)
    pcm_data = bytearray()
    for i in range(total_samples):
        t = i / sample_rate
        norm_t = i / total_samples
        envelope = math.exp(-4.0 * norm_t)
        freq = freq_start + (freq_end - freq_start) * norm_t
        sample = volume * envelope * math.sin(2.0 * math.pi * freq * t)
        sample_int = int(max(min(sample, 1.0), -1.0) * 32767)
        pcm_data.extend(struct.pack("<h", sample_int))
    return bytes(pcm_data)


def write_wav(path: Path, pcm_bytes: bytes, sample_rate: int = 44100):
    """Write raw 16-bit mono PCM bytes to a WAV file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_bytes)


def convert_wav_to_mp3(wav_path: Path, mp3_path: Path):
    """Convert a WAV file to MP3 using ffmpeg while preserving the original WAV."""
    mp3_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        cmd = [
            FFMPEG_BINARY, "-y",
            "-i", str(wav_path),
            "-codec:a", "libmp3lame",
            "-b:a", "192k",
            str(mp3_path)
        ]
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    except Exception as e:
        print(f"[AssetBootstrapper] Warning: Could not convert {wav_path.name} to MP3 ({e}).")


def generate_whoosh_sfx(output_wav: Path, output_mp3: Optional[Path] = None):
    """Synthesize a dynamic transition whoosh sound effect."""
    sample_rate = 44100
    duration = 0.55
    total_samples = int(duration * sample_rate)
    pcm_data = bytearray()

    for i in range(total_samples):
        norm_t = i / total_samples
        envelope = math.sin(math.pi * norm_t) ** 2
        center_freq = 280.0 + 720.0 * math.sin(math.pi * norm_t)
        sine_wave = math.sin(2.0 * math.pi * center_freq * (i / sample_rate))
        noise = (random.random() * 2.0 - 1.0) * 0.4
        sample = (sine_wave * 0.6 + noise * 0.4) * envelope * 0.75
        sample_int = int(max(min(sample, 1.0), -1.0) * 32767)
        pcm_data.extend(struct.pack("<h", sample_int))

    write_wav(output_wav, bytes(pcm_data), sample_rate)
    if output_mp3:
        convert_wav_to_mp3(output_wav, output_mp3)


def generate_pop_sfx(output_wav: Path, output_mp3: Optional[Path] = None):
    """Synthesize a punchy, crisp pop sound effect."""
    sample_rate = 44100
    duration = 0.22
    pcm = generate_sine_pcm(
        freq_start=1150.0,
        freq_end=240.0,
        duration=duration,
        volume=0.85,
        sample_rate=sample_rate
    )
    write_wav(output_wav, pcm, sample_rate)
    if output_mp3:
        convert_wav_to_mp3(output_wav, output_mp3)


def generate_riser_sfx(output_wav: Path, output_mp3: Optional[Path] = None):
    """Synthesize a rising tension sound effect (1.5s crescendo pitch sweep)."""
    sample_rate = 44100
    duration = 1.50
    total_samples = int(duration * sample_rate)
    pcm_data = bytearray()

    for i in range(total_samples):
        norm_t = i / total_samples
        # Exponential crescendo volume ramp
        envelope = (norm_t ** 1.8) * 0.85
        # Exponential frequency rise from 160Hz to 1400Hz
        freq = 160.0 * ((1400.0 / 160.0) ** norm_t)
        # Pulse modulation
        lfo = 0.75 + 0.25 * math.sin(2.0 * math.pi * (6.0 + 12.0 * norm_t) * (i / sample_rate))
        sine = math.sin(2.0 * math.pi * freq * (i / sample_rate))
        sample = sine * envelope * lfo
        sample_int = int(max(min(sample, 1.0), -1.0) * 32767)
        pcm_data.extend(struct.pack("<h", sample_int))

    write_wav(output_wav, bytes(pcm_data), sample_rate)
    if output_mp3:
        convert_wav_to_mp3(output_wav, output_mp3)


def generate_sub_drop_sfx(output_wav: Path, output_mp3: Optional[Path] = None):
    """Synthesize a heavy cinematic sub-bass impact drop (1.2s decay)."""
    sample_rate = 44100
    duration = 1.25
    total_samples = int(duration * sample_rate)
    pcm_data = bytearray()

    for i in range(total_samples):
        norm_t = i / total_samples
        # Fast attack, smooth low decay
        envelope = math.exp(-3.5 * norm_t)
        # Frequency drop from 180Hz down to 42Hz
        freq = 42.0 + (138.0 * math.exp(-6.0 * norm_t))
        sine = math.sin(2.0 * math.pi * freq * (i / sample_rate))
        # Subtle harmonic
        sine += 0.25 * math.sin(4.0 * math.pi * freq * (i / sample_rate)) * envelope
        sample = sine * envelope * 0.90
        sample_int = int(max(min(sample, 1.0), -1.0) * 32767)
        pcm_data.extend(struct.pack("<h", sample_int))

    write_wav(output_wav, bytes(pcm_data), sample_rate)
    if output_mp3:
        convert_wav_to_mp3(output_wav, output_mp3)


def generate_ambient_bg_music(output_mp3: Path, duration: float = 75.0):
    """
    Synthesize a smooth lo-fi ambient pulse track (-24 dB target)
    so Remotion compositions always have background audio ready.
    """
    wav_temp = output_mp3.with_suffix(".temp.wav")
    try:
        sample_rate = 44100
        total_samples = int(duration * sample_rate)
        pcm_data = bytearray()

        chord_1 = [130.81, 164.81, 196.00, 246.94]  # Cmaj7
        chord_2 = [110.00, 130.81, 164.81, 196.00]  # Am7
        bar_duration = 3.0

        for i in range(total_samples):
            t = i / sample_rate
            chord_idx = int((t / bar_duration)) % 2
            current_chord = chord_1 if chord_idx == 0 else chord_2
            pulse = 0.7 + 0.3 * math.sin(2.0 * math.pi * 1.41 * t)

            sample = 0.0
            for note_f in current_chord:
                sample += math.sin(2.0 * math.pi * note_f * t) * 0.15
                sample += math.sin(4.0 * math.pi * note_f * t) * 0.05

            bass_f = current_chord[0] / 2.0
            sample += math.sin(2.0 * math.pi * bass_f * t) * 0.25 * pulse

            mastered_sample = sample * 0.18
            sample_int = int(max(min(mastered_sample, 1.0), -1.0) * 32767)
            pcm_data.extend(struct.pack("<h", sample_int))

        write_wav(wav_temp, bytes(pcm_data), sample_rate)
        convert_wav_to_mp3(wav_temp, output_mp3)
    except Exception:
        cmd = [
            FFMPEG_BINARY, "-y",
            "-f", "lavfi",
            "-i", f"sine=f=220:d={duration},volume=0.1",
            "-b:a", "192k",
            str(output_mp3)
        ]
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    finally:
        if wav_temp.exists():
            wav_temp.unlink()


def ensure_bootstrap_assets() -> Dict[str, str]:
    """
    Audits and synthesizes all required SFX and ambient audio assets in:
      - /remotion-studio/public/assets/
      - /remotion-studio/public/sfx/
    Verifies that every PCM WAV file has size > 4096 bytes and is non-empty.
    """
    ensure_directories()
    sfx_dir = REMOTION_PUBLIC_DIR / "sfx"
    sfx_dir.mkdir(parents=True, exist_ok=True)

    target_locations = [REMOTION_ASSETS_DIR, sfx_dir]

    min_valid_size = 4096

    for target_dir in target_locations:
        whoosh_wav = target_dir / "whoosh.wav"
        whoosh_mp3 = target_dir / "whoosh.mp3"
        pop_wav = target_dir / "pop.wav"
        pop_mp3 = target_dir / "pop.mp3"
        riser_wav = target_dir / "riser.wav"
        sub_drop_wav = target_dir / "sub_drop.wav"

        # 1. Whoosh SFX
        if not whoosh_wav.exists() or whoosh_wav.stat().st_size < min_valid_size:
            print(f"[AssetBootstrapper] Synthesizing clean PCM WAV -> {whoosh_wav}")
            generate_whoosh_sfx(whoosh_wav, whoosh_mp3)
        elif not whoosh_mp3.exists() or whoosh_mp3.stat().st_size < 1000:
            convert_wav_to_mp3(whoosh_wav, whoosh_mp3)

        # 2. Pop SFX
        if not pop_wav.exists() or pop_wav.stat().st_size < min_valid_size:
            print(f"[AssetBootstrapper] Synthesizing clean PCM WAV -> {pop_wav}")
            generate_pop_sfx(pop_wav, pop_mp3)
        elif not pop_mp3.exists() or pop_mp3.stat().st_size < 1000:
            convert_wav_to_mp3(pop_wav, pop_mp3)

        # 3. Riser SFX
        if not riser_wav.exists() or riser_wav.stat().st_size < min_valid_size:
            print(f"[AssetBootstrapper] Synthesizing clean PCM WAV -> {riser_wav}")
            generate_riser_sfx(riser_wav, target_dir / "riser.mp3")

        # 4. Sub-Drop SFX
        if not sub_drop_wav.exists() or sub_drop_wav.stat().st_size < min_valid_size:
            print(f"[AssetBootstrapper] Synthesizing clean PCM WAV -> {sub_drop_wav}")
            generate_sub_drop_sfx(sub_drop_wav, target_dir / "sub_drop.mp3")

    # 5. Background Lo-Fi Ambient Loop
    bg_music_path = REMOTION_ASSETS_DIR / "bg_music.mp3"
    if not bg_music_path.exists() or bg_music_path.stat().st_size < min_valid_size:
        print(f"[AssetBootstrapper] Synthesizing ambient music loop -> {bg_music_path.name}")
        generate_ambient_bg_music(bg_music_path, duration=75.0)

    # Validate output dictionary
    assets = {
        "whoosh_mp3": str(REMOTION_ASSETS_DIR / "whoosh.mp3"),
        "whoosh_wav": str(REMOTION_ASSETS_DIR / "whoosh.wav"),
        "pop_mp3": str(REMOTION_ASSETS_DIR / "pop.mp3"),
        "pop_wav": str(REMOTION_ASSETS_DIR / "pop.wav"),
        "riser_wav": str(REMOTION_ASSETS_DIR / "riser.wav"),
        "sub_drop_wav": str(REMOTION_ASSETS_DIR / "sub_drop.wav"),
        "bg_music": str(bg_music_path),
    }

    for name, p in assets.items():
        assert os.path.exists(p) and os.path.getsize(p) >= min_valid_size, (
            f"Asset validation failed for {name}: {p} (size={os.path.getsize(p) if os.path.exists(p) else 0})"
        )

    print("[AssetBootstrapper] ✓ All essential PCM WAV & MP3 audio assets verified and ready (>4096 bytes).")
    return assets


if __name__ == "__main__":
    ensure_bootstrap_assets()
