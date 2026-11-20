import sys, os
sys.path.insert(0, ".")
import subprocess
from backend.config import FFMPEG_BINARY
from faster_whisper import WhisperModel

cmd = [
    str(FFMPEG_BINARY), '-y',
    '-ss', '35.0', '-t', '25.0',
    '-i', 'workspace/raw_live_clips/gamerfleetog_20261117_200924_raw90s.mp4',
    '-af', 'highpass=f=120,lowpass=f=7500,afftdn=nf=-25',
    '-vn', '-acodec', 'pcm_s16le', '-ar', '16000', '-ac', '1',
    'workspace/speech_35_60.wav'
]
subprocess.run(cmd, check=True)

model = WhisperModel('small', device='cpu', compute_type='int8')
segments, info = model.transcribe(
    'workspace/speech_35_60.wav',
    beam_size=1,
    best_of=1,
    word_timestamps=True,
    vad_filter=True,
    vad_parameters=dict(min_silence_duration_ms=350, speech_pad_ms=150),
    condition_on_previous_text=False,
    repetition_penalty=1.25,
    no_repeat_ngram_size=3,
    temperature=0.0
)

print(f"Language: {info.language} ({info.language_probability:.2f})", flush=True)
for s in segments:
    words = [w.word.strip() for w in s.words] if s.words else []
    print(f"[{s.start:.2f}s..{s.end:.2f}s]: \"{s.text}\"", flush=True)
    if words:
        print(f"  Words: {' | '.join(words)}", flush=True)
