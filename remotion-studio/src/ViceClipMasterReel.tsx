import React, { useMemo } from "react";
import {
  AbsoluteFill,
  Audio,
  Easing,
  OffthreadVideo,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { RemotionInputProps, WordItem } from "./types";

const fontStyles = `
@font-face {
  font-family: 'Gendy';
  src: url('${staticFile("fonts/Gendy.otf")}') format('opentype');
  font-weight: normal;
  font-style: normal;
  font-display: swap;
}
@font-face {
  font-family: 'FiftiesMovies';
  src: url('${staticFile("fonts/Fifties Movies.ttf")}') format('truetype');
  font-weight: normal;
  font-style: normal;
  font-display: swap;
}
@font-face {
  font-family: 'Fickle';
  src: url('${staticFile("fonts/Fickle.ttf")}') format('truetype');
  font-weight: normal;
  font-style: normal;
  font-display: swap;
}
`;

const HERO_WORDS = new Set([
  "SWAHA", "SURRENDER", "HELICOPTER", "ARTHUR", "MORGAN", "YES",
  "GARMI", "W", "WS", "KILL", "POLICE", "NIKLO", "SWITCH", "GHATIYA", "CARRYMINATI"
]);

const sanitizeAscii = (raw: string): string =>
  (raw || "").replace(/[^A-Za-z0-9 ?!.,'-]/g, "").replace(/\s+/g, " ").trim();

interface PhraseChunk {
  words: WordItem[];
  start: number;
  end: number;
}

export const ViceClipMasterReel: React.FC<RemotionInputProps> = ({
  video_src,
  audio_src,
  hook_banner,
  captions = [],
  zoom_keyframes = [],
  bg_music_src = "assets/bg_music.mp3",
  whoosh_sfx_src = "assets/whoosh.wav",
  pop_sfx_src = "assets/pop.wav",
  bg_music_volume = 0.08,
  transition_frames = [],
  has_webcam = false,
  facecam_full_windows = [],
}) => {
  const frame = useCurrentFrame();
  const { fps, width, height, durationInFrames } = useVideoConfig();
  const currentTimeSec = frame / fps;

  const resolvedVideoSrc = useMemo(() => {
    if (!video_src) return "";
    if (
      video_src.startsWith("http://") ||
      video_src.startsWith("https://") ||
      video_src.startsWith("blob:") ||
      video_src.startsWith("/")
    ) {
      return video_src;
    }
    return staticFile(video_src);
  }, [video_src]);

  // Check if a deliberate facecam_full punch-in window is active (only when has_webcam=true)
  const isFacecamFullActive = useMemo(() => {
    if (!has_webcam || !facecam_full_windows || facecam_full_windows.length === 0) {
      return false;
    }
    return facecam_full_windows.some(
      (win) => currentTimeSec >= win.start_sec && currentTimeSec <= win.end_sec
    );
  }, [has_webcam, facecam_full_windows, currentTimeSec]);

  // 1. Dynamic Camera Motion: Spring-interpolated punch-in zooms (1.0x -> 1.13x with gentle ease-out) + webcam punch-ins
  const { zoomScale, transformOrigin } = useMemo(() => {
    if (isFacecamFullActive) {
      return { zoomScale: 2.35, transformOrigin: "center 20%" };
    }
    let scale = 1.0 + 0.012 * (0.5 + 0.5 * Math.sin(currentTimeSec * 1.1));
    for (const zk of zoom_keyframes) {
      const zoomStartFrame = Math.round(zk * fps);
      const zoomEndFrame = zoomStartFrame + Math.round(2.0 * fps);
      if (frame >= zoomStartFrame && frame <= zoomEndFrame) {
        const springVal = spring({
          frame: frame - zoomStartFrame,
          fps,
          config: { damping: 14, mass: 0.5, stiffness: 150 },
        });
        const releaseStart = zoomStartFrame + Math.round(0.55 * fps);
        const easeOutTail = interpolate(frame, [releaseStart, zoomEndFrame], [1.0, 0.0], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
          easing: Easing.bezier(0.22, 1, 0.36, 1),
        });
        const maxBoost = has_webcam ? 0.09 : 0.13;
        scale = Math.max(scale, 1.0 + maxBoost * springVal * easeOutTail);
        break;
      }
    }
    return {
      zoomScale: scale,
      transformOrigin: has_webcam ? "center 65%" : "center 45%",
    };
  }, [zoom_keyframes, frame, fps, has_webcam, isFacecamFullActive, currentTimeSec]);

  // 2. Damped micro camera shake on impacts + 4-frame whip transition impulse
  const { shakeOffset, whipScaleBoost } = useMemo(() => {
    let sx = 0;
    let sy = 0;
    let wBoost = 0;

    for (const zk of zoom_keyframes) {
      const startF = Math.round(zk * fps);
      if (frame >= startF && frame <= startF + 10) {
        const decay = 1.0 - (frame - startF) / 10;
        const amp = has_webcam ? 4 : 6.5;
        sx += Math.sin((frame - startF) * 2.8) * amp * decay;
        sy += Math.cos((frame - startF) * 3.4) * amp * decay;
        break;
      }
    }

    const cuts = (transition_frames as number[]) || [];
    for (const cutF of cuts) {
      if (frame >= cutF && frame <= cutF + 4) {
        sx += interpolate(frame, [cutF, cutF + 4], [22, 0], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
          easing: Easing.out(Easing.cubic),
        });
        wBoost = interpolate(frame, [cutF, cutF + 4], [0.04, 0], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
        });
        break;
      }
    }

    return { shakeOffset: { x: sx, y: sy }, whipScaleBoost: wBoost };
  }, [zoom_keyframes, transition_frames, frame, fps, has_webcam]);

  // 3. Jump-cut Flash Transitions ONLY on real excised splice frames
  const flashOpacity = useMemo(() => {
    const cuts = (transition_frames as number[]) || [];
    for (const cutF of cuts) {
      if (frame >= cutF && frame <= cutF + 4) {
        return interpolate(frame, [cutF, cutF + 4], [0.75, 0], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
        });
      }
    }
    return 0;
  }, [transition_frames, frame]);

  // 4. Strictly Non-Overlapping Subtitle Chunks (2 to 3 words per card, <= 1.8s)
  const phraseChunks: PhraseChunk[] = useMemo(() => {
    if (!captions || captions.length === 0) return [];
    const chunks: PhraseChunk[] = [];
    let curWords: WordItem[] = [];

    const flushChunk = (list: WordItem[], nextStart?: number) => {
      if (list.length === 0) return;
      const startT = list[0].start;
      let endT = Math.min(startT + 1.8, Math.max(list[list.length - 1].end, startT + 0.25));
      if (nextStart !== undefined) {
        endT = Math.min(endT, Math.max(startT + 0.12, nextStart - 0.01));
      }
      chunks.push({
        words: list,
        start: startT,
        end: endT,
      });
    };

    for (let i = 0; i < captions.length; i++) {
      const w = captions[i];
      curWords.push(w);
      const nextWord = captions[i + 1];
      const hasPause = nextWord ? nextWord.start - w.end > 0.35 : false;
      const chunkDur = w.end - curWords[0].start;
      if (curWords.length >= 3 || hasPause || chunkDur > 1.75 || i === captions.length - 1) {
        flushChunk(curWords, nextWord?.start);
        curWords = [];
      }
    }
    return chunks;
  }, [captions]);

  const activeChunk = useMemo(() => {
    for (const c of phraseChunks) {
      if (currentTimeSec >= c.start && currentTimeSec <= c.end) {
        return c;
      }
    }
    return null;
  }, [phraseChunks, currentTimeSec]);

  // 5. Boxless Hero Impact Word Trigger (pauses bottom captions while active)
  // Enforces strict >= 4.5s (135 frames at 30fps) cooldown and forbids back-to-back identical hero slams.
  const heroTriggerMap = useMemo(() => {
    const triggers = new Map<number, { word: string; start: number; end: number }>();
    const cooldownFrames = Math.round(4.5 * fps);
    let lastHeroStartFrame = -cooldownFrames - 1;
    let lastHeroWord = "";

    for (let i = 0; i < captions.length; i++) {
      const w = captions[i];
      const cleanW = sanitizeAscii(w.word).replace(/[^A-Za-z0-9']/g, "").toUpperCase();
      if (!cleanW) continue;
      if (HERO_WORDS.has(cleanW) || w.is_emphasis) {
        const startF = Math.round(w.start * fps);
        if (startF - lastHeroStartFrame >= cooldownFrames && cleanW !== lastHeroWord) {
          triggers.set(i, {
            word: cleanW,
            start: w.start,
            end: w.end,
          });
          lastHeroStartFrame = startF;
          lastHeroWord = cleanW;
        }
      }
    }
    return triggers;
  }, [captions, fps]);

  const activeHeroWord = useMemo(() => {
    for (const trigger of heroTriggerMap.values()) {
      if (currentTimeSec >= trigger.start && currentTimeSec <= trigger.end) {
        return trigger;
      }
    }
    return null;
  }, [heroTriggerMap, currentTimeSec]);

  const activeChunkLineLen = useMemo(() => {
    if (!activeChunk) return 0;
    return activeChunk.words
      .map((w) => sanitizeAscii(w.word).toUpperCase())
      .filter(Boolean)
      .join(" ").length;
  }, [activeChunk]);

  const captionFontSize = useMemo(() => {
    if (activeChunkLineLen > 26) return 46;
    if (activeChunkLineLen > 22) return 52;
    if (activeChunkLineLen > 18) return 58;
    return 68;
  }, [activeChunkLineLen]);

  const heroFontSize = useMemo(() => {
    if (!activeHeroWord) return 88;
    const len = activeHeroWord.word.length;
    if (len > 14) return 62;
    if (len > 10) return 72;
    return 88;
  }, [activeHeroWord]);

  const heroSpring = useMemo(() => {
    if (!activeHeroWord) return 1.0;
    const startF = Math.round(activeHeroWord.start * fps);
    return spring({
      frame: Math.max(0, frame - startF),
      fps,
      config: { damping: 10, mass: 0.45, stiffness: 220 },
    });
  }, [activeHeroWord, frame, fps]);

  // 6. Boxless Hook Typography Animation (0.0s - 2.4s)
  const cleanHook = useMemo(() => sanitizeAscii(hook_banner || "").toUpperCase(), [hook_banner]);
  const hookTokens = useMemo(() => (cleanHook ? cleanHook.split(" ") : []), [cleanHook]);
  const hookEndFrame = Math.round(2.4 * fps);
  const showHook = frame <= hookEndFrame && hookTokens.length > 0;
  const hookSpring = spring({
    frame,
    fps,
    config: { damping: 13, mass: 0.6, stiffness: 150 },
  });
  const hookOpacity =
    frame > hookEndFrame - 10
      ? interpolate(frame, [hookEndFrame - 10, hookEndFrame], [1.0, 0.0], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
        })
      : Math.min(1.0, hookSpring);

  const hookFontSize = useMemo(() => {
    const len = cleanHook.length;
    if (len <= 18) return 68;
    if (len <= 26) return 58;
    if (len <= 34) return 50;
    return 44;
  }, [cleanHook]);

  // 7. Retention Progress Bar
  const progressPct = Math.min(100, Math.max(0, (frame / durationInFrames) * 100));

  const isSpeechActive = useMemo(() => {
    for (const w of captions) {
      if (currentTimeSec >= w.start - 0.08 && currentTimeSec <= w.end + 0.12) {
        return true;
      }
    }
    return false;
  }, [captions, currentTimeSec]);

  const effectiveBgMusicVol = isSpeechActive ? 0.02 : (bg_music_volume || 0.08);

  return (
    <AbsoluteFill
      style={{
        backgroundColor: "#000000",
        overflow: "hidden",
      }}
    >
      <style>{fontStyles}</style>

      {/* Layer 1: Pre-framed 1080x1920 Video with Spring Zoom & Damped Shake */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          width: "100%",
          height: "100%",
          overflow: "hidden",
          transform: `translate(${shakeOffset.x}px, ${shakeOffset.y}px) scale(${zoomScale + whipScaleBoost})`,
          transformOrigin,
          willChange: "transform",
        }}
      >
        {resolvedVideoSrc ? (
          <OffthreadVideo
            src={resolvedVideoSrc}
            style={{
              width: "100%",
              height: "100%",
              objectFit: "cover",
            }}
          />
        ) : null}
      </div>

      {/* Layer 2: Real Jump-Cut White Flash Transitions */}
      {flashOpacity > 0 && (
        <div
          style={{
            position: "absolute",
            top: 0,
            left: 0,
            width,
            height,
            backgroundColor: "#FFFFFF",
            opacity: flashOpacity,
            pointerEvents: "none",
            zIndex: 35,
          }}
        />
      )}

      {/* Layer 3: 100% BOXLESS Kinetic Hook Typography (0.0s - 2.4s, y=220px, maxWidth=920px) */}
      {showHook && (
        <div
          style={{
            position: "absolute",
            top: 220,
            left: 80,
            width: 920,
            maxWidth: 920,
            display: "flex",
            flexWrap: "wrap",
            justifyContent: "center",
            alignItems: "center",
            columnGap: "18px",
            rowGap: "8px",
            textAlign: "center",
            overflowWrap: "break-word",
            wordBreak: "break-word",
            pointerEvents: "none",
            zIndex: 50,
            opacity: hookOpacity,
            transform: `translateY(${(1.0 - hookSpring) * -55}px) scale(${0.86 + 0.14 * hookSpring})`,
            transformOrigin: "center top",
          }}
        >
          {hookTokens.map((tok, idx) => {
            const isAccent = idx >= Math.max(1, hookTokens.length - 2);
            return (
              <span
                key={`hook-tok-${idx}`}
                style={{
                  fontFamily: "'FiftiesMovies', 'Fickle', sans-serif",
                  fontWeight: 900,
                  fontSize: `${hookFontSize}px`,
                  lineHeight: 1.08,
                  letterSpacing: "1.5px",
                  color: isAccent ? "#FFE600" : "#FFFFFF",
                  textTransform: "uppercase",
                  WebkitTextStroke: "8px #000000",
                  paintOrder: "stroke fill",
                  textShadow:
                    "0 8px 24px rgba(0, 0, 0, 0.98), 0 4px 10px rgba(0, 0, 0, 0.95)",
                  display: "inline-block",
                  maxWidth: "100%",
                  overflowWrap: "break-word",
                  wordBreak: "break-word",
                }}
              >
                {tok}
              </span>
            );
          })}
        </div>
      )}

      {/* Layer 4: 100% BOXLESS Kinetic Hero Slam Typography (pauses bottom captions) */}
      {activeHeroWord && (
        <div
          style={{
            position: "absolute",
            top: 520,
            left: 80,
            width: 920,
            maxWidth: 920,
            display: "flex",
            justifyContent: "center",
            alignItems: "center",
            textAlign: "center",
            overflowWrap: "break-word",
            wordBreak: "break-word",
            pointerEvents: "none",
            zIndex: 48,
          }}
        >
          <span
            style={{
              fontFamily: "'Gendy', 'FiftiesMovies', sans-serif",
              fontWeight: 900,
              fontSize: `${heroFontSize}px`,
              lineHeight: 1.05,
              color: "#FFE600",
              textTransform: "uppercase",
              letterSpacing: "2px",
              WebkitTextStroke: "10px #000000",
              paintOrder: "stroke fill",
              textShadow:
                "0 0 36px rgba(255, 46, 147, 0.78), 0 10px 28px rgba(0, 0, 0, 0.98)",
              transform: `rotate(-2deg) scale(${0.7 + 0.48 * heroSpring})`,
              transformOrigin: "center center",
              display: "inline-block",
              maxWidth: "100%",
              textAlign: "center",
              overflowWrap: "break-word",
              wordBreak: "break-word",
            }}
          >
            {activeHeroWord.word}
          </span>
        </div>
      )}

      {/* Layer 5: Boxless Kinetic Hinglish Word-Pop Captions (paused during hero slam) */}
      {!activeHeroWord && activeChunk && (
        <div
          style={{
            position: "absolute",
            bottom: 340,
            left: 80,
            width: 920,
            maxWidth: 920,
            boxSizing: "border-box",
            display: "flex",
            justifyContent: "center",
            alignItems: "center",
            pointerEvents: "none",
            zIndex: 45,
          }}
        >
          <div
            style={{
              display: "flex",
              flexDirection: "row",
              flexWrap: "wrap",
              justifyContent: "center",
              alignItems: "center",
              columnGap: "16px",
              rowGap: "8px",
              width: "100%",
              maxWidth: 900,
              textAlign: "center",
              overflowWrap: "break-word",
              wordBreak: "break-word",
            }}
          >
            {activeChunk.words.map((wordItem, idx) => {
              const isSpoken =
                currentTimeSec >= wordItem.start &&
                currentTimeSec <= wordItem.end + 0.02;
              const isPast = currentTimeSec > wordItem.end + 0.02;

              const wordStartFrame = Math.round(wordItem.start * fps);
              const wordElapsed = Math.max(0, frame - wordStartFrame);
              const scale = isSpoken
                ? wordElapsed <= 3
                  ? interpolate(wordElapsed, [0, 3], [0.88, 1.14], {
                      extrapolateLeft: "clamp",
                      extrapolateRight: "clamp",
                      easing: Easing.out(Easing.cubic),
                    })
                  : interpolate(wordElapsed, [3, 9], [1.14, 1.0], {
                      extrapolateLeft: "clamp",
                      extrapolateRight: "clamp",
                      easing: Easing.out(Easing.cubic),
                    })
                : isPast
                  ? 1.0
                  : 0.96;
              const tilt = wordItem.is_emphasis ? (idx % 2 === 0 ? -3 : 3) : 0;

              let wordColor = "#FFFFFF";
              if (isSpoken) {
                wordColor = "#FFE600";
              } else if (isPast) {
                wordColor = "#E2E8F0";
              }

              return (
                <span
                  key={`caption-word-${wordItem.start}-${idx}`}
                  style={{
                    fontFamily: "'Gendy', sans-serif",
                    fontWeight: 900,
                    fontSize: `${captionFontSize}px`,
                    lineHeight: 1.1,
                    letterSpacing: "1px",
                    textTransform: "uppercase",
                    color: wordColor,
                    WebkitTextStroke: "8px #000000",
                    paintOrder: "stroke fill",
                    textShadow:
                      "0 8px 24px rgba(0, 0, 0, 0.98), 0 3px 8px rgba(0, 0, 0, 0.92)",
                    transform: `scale(${scale}) rotate(${tilt}deg)`,
                    transformOrigin: "center bottom",
                    display: "inline-block",
                    maxWidth: "100%",
                    textAlign: "center",
                    overflowWrap: "break-word",
                    wordBreak: "break-word",
                    margin: "0 4px",
                  }}
                >
                  {sanitizeAscii(wordItem.word).toUpperCase()}
                </span>
              );
            })}
          </div>
        </div>
      )}

      {/* Layer 6: Subtle 4px Retention Progress Bar */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          width: "100%",
          height: "4px",
          backgroundColor: "rgba(255, 255, 255, 0.15)",
          zIndex: 60,
        }}
      >
        <div
          style={{
            height: "100%",
            width: `${progressPct}%`,
            background: "linear-gradient(90deg, #FFE600 0%, #FF2E93 100%)",
            boxShadow: "0 0 10px rgba(255, 230, 0, 0.8)",
          }}
        />
      </div>

      {/* Layer 7: Remotion Audio Reference (master_dual_audio performs final FFmpeg broadcast mix) */}
      {audio_src && (
        <Audio
          src={audio_src.startsWith("http") ? audio_src : staticFile(audio_src)}
          volume={1.0}
        />
      )}

      {bg_music_src && (
        <Audio
          src={staticFile(bg_music_src)}
          volume={effectiveBgMusicVol}
          loop
        />
      )}

      {whoosh_sfx_src && (
        <Sequence from={0} durationInFrames={Math.round(fps * 0.7)}>
          <Audio src={staticFile(whoosh_sfx_src)} volume={0.14} />
        </Sequence>
      )}

      {pop_sfx_src &&
        zoom_keyframes.map((zk, idx) => (
          <Sequence
            key={`pop-sfx-${idx}`}
            from={Math.round(zk * fps)}
            durationInFrames={Math.round(fps * 0.6)}
          >
            <Audio src={staticFile(pop_sfx_src)} volume={0.12} />
          </Sequence>
        ))}
    </AbsoluteFill>
  );
};
