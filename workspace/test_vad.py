import wave, numpy as np
from faster_whisper import WhisperModel
from faster_whisper.vad import get_speech_timestamps, VadOptions

print("Starting VAD test...", flush=True)

with wave.open('workspace/test_speech.wav', 'rb') as wf:
    data = wf.readframes(wf.getnframes())
audio = np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0

print(f"Audio loaded: length={len(audio)/16000:.2f}s, RMS={np.sqrt(np.mean(audio**2)):.4f}", flush=True)

opts = VadOptions(min_silence_duration_ms=350, speech_pad_ms=150)
st = get_speech_timestamps(audio, vad_options=opts)
print(f"VAD speech segments: {len(st)}", flush=True)
for s in st:
    print(f"  [{s['start']/16000:.2f}s .. {s['end']/16000:.2f}s]", flush=True)

model = WhisperModel('small', device='cpu', compute_type='int8')
print("Model loaded, transcribing...", flush=True)
segs, info = model.transcribe('workspace/test_speech.wav', beam_size=1, vad_filter=False)
print("Language detected:", info.language, flush=True)
for s in segs:
    print(f"  [{s.start:.2f}s..{s.end:.2f}s]: \"{s.text}\"", flush=True)
