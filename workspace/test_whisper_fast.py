import time
from faster_whisper import WhisperModel

t0 = time.time()
model = WhisperModel('small', device='cpu', compute_type='int8')
t1 = time.time()
print(f"Model loaded in {t1-t0:.2f}s", flush=True)

segments, info = model.transcribe(
    'workspace/test_speech.wav',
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

print(f"Language detected: {info.language} ({info.language_probability:.2f})", flush=True)
count = 0
for s in segments:
    count += 1
    words = [w.word.strip() for w in s.words] if s.words else []
    print(f"Seg {count} [{s.start:.2f}s..{s.end:.2f}s]: \"{s.text}\" (words: {len(words)})", flush=True)
    if words:
        print(f"   Words: {' | '.join(words)}")

print(f"Done in {time.time()-t1:.2f}s. Total segments: {count}", flush=True)
