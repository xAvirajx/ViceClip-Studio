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
import { PanKeyframe, RemotionInputProps, WordItem } from "./types";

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
  "GARMI", "W", "WS", "KILL", "POLICE", "NIKLO", "SWITCH", "GHATIYA",
  "PALTADI", "KHATARA", "CARRYMINATI"
]);

const sanitizeAscii = (raw: string): string =>
  (raw || "").replace(/[^A-Za-z0-9 ?!.,'-]/g, "").replace(/\s+/g, " ").trim();

interface PhraseChunk {
  words: WordItem[];
  start: number;
  end: number;
}

function resolvePanState(
  keyframes: PanKeyframe[],
  timeSec: number
): { xNorm: number; mode: "track" | "fit_wide" } {
  if (!keyframes || keyframes.length === 0) {
    return { xNorm: 0.5, mode: "track" };
  }
  if (timeSec <= keyframes[0].time_sec) {
    return {
      xNorm: Math.max(0, Math.min(1, keyframes[0].x_norm)),
      mode: keyframes[0].mode === "fit_wide" ? "fit_wide" : "track",
    };
  }
  const last = keyframes[keyframes.length - 1];
  if (timeSec >= last.time_sec) {
    return {
      xNorm: Math.max(0, Math.min(1, last.x_norm)),
      mode: last.mode === "fit_wide" ? "fit_wide" : "track",
    };
  }

  for (let i = 0; i < keyframes.length - 1; i++) {
    const a = keyframes[i];
    const b = keyframes[i + 1];
    if (timeSec >= a.time_sec && timeSec <= b.time_sec) {
      const dt = b.time_sec - a.time_sec;
      const aMode = a.mode === "fit_wide" ? "fit_wide" : "track";
      const bMode = b.mode === "fit_wide" ? "fit_wide" : "track";
      // Snap cleanly across hard scene cuts (dt <= 0.08s) or mode switches
      if (dt <= 0.08 || aMode !== bMode) {
        const useB = timeSec >= b.time_sec - 0.005;
        const target = useB ? b : a;
        return {
          xNorm: Math.max(0, Math.min(1, target.x_norm)),
          mode: target.mode === "fit_wide" ? "fit_wide" : "track",
        };
      }
      if (aMode === "fit_wide") {
        return { xNorm: 0.5, mode: "fit_wide" };
      }
      const x = interpolate(timeSec, [a.time_sec, b.time_sec], [a.x_norm, b.x_norm], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
        easing: Easing.inOut(Easing.sin),
      });
      return { xNorm: Math.max(0, Math.min(1, x)), mode: "track" };
    }
  }
  return { xNorm: 0.5, mode: "track" };
}

export const ViceClipMasterReel: React.FC<RemotionInputProps> = ({
  video_src,
  audio_src,
  hook_banner,
  captions = [],
  zoom_keyframes = [],
  pan_keyframes = [],
  source_width = 1920,
  source_height = 1080,
  crop_bottom_pct = 0.17,
  bg_music_src = "assets/bg_music.mp3",
  whoosh_sfx_src = "assets/whoosh.wav",
  pop_sfx_src = "assets/pop.wav",
  bg_music_volume = 0.045,
  transition_frames = [],
  has_webcam = false,
  webcam_box = null,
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

  // Dynamic pan + scene-aware TRACK vs FIT_WIDE state
  const { xNorm, mode: panMode } = useMemo(
    () => resolvePanState(pan_keyframes || [], currentTimeSec),
    [pan_keyframes, currentTimeSec]
  );

  // Check if a deliberate facecam_full punch-in window is active (only for large native webcams >= 400px tall)
  const isFacecamFullActive = useMemo(() => {
    if (
      !has_webcam ||
      !webcam_box ||
      webcam_box.safe_h < 400 ||
      !facecam_full_windows ||
      facecam_full_windows.length === 0
    ) {
      return false;
    }
    return facecam_full_windows.some(
      (win) => currentTimeSec >= win.start_sec && currentTimeSec <= win.end_sec
    );
  }, [has_webcam, webcam_box, facecam_full_windows, currentTimeSec]);

  // 1. Dynamic Camera Motion: Spring-interpolated punch-in zooms + webcam punch-ins
  const { zoomScale, transformOrigin } = useMemo(() => {
    if (panMode === "fit_wide") {
      return { zoomScale: 1.0, transformOrigin: "center center" };
    }
    if (isFacecamFullActive && (!pan_keyframes || pan_keyframes.length === 0)) {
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
  }, [zoom_keyframes, pan_keyframes, panMode, frame, fps, has_webcam, isFacecamFullActive, currentTimeSec]);

  // 2. Damped micro camera shake on impacts + 4-frame whip transition impulse
  const { shakeOffset, whipScaleBoost } = useMemo(() => {
    let sx = 0;
    let sy = 0;
    let wBoost = 0;

    if (panMode !== "fit_wide") {
      for (const zk of zoom_keyframes) {
        const startF = Math.round(zk * fps);
        if (frame >= startF && frame <= startF + 10) {
          const decay = 1.0 - (frame - startF) / 10;
          const amp = has_webcam ? 3.5 : 6.0;
          sx += Math.sin((frame - startF) * 2.8) * amp * decay;
          sy += Math.cos((frame - startF) * 3.4) * amp * decay;
          break;
        }
      }
    }

    const cuts = (transition_frames as number[]) || [];
    for (const cutF of cuts) {
      if (frame >= cutF && frame <= cutF + 4) {
        sx += interpolate(frame, [cutF, cutF + 4], [20, 0], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
          easing: Easing.out(Easing.cubic),
        });
        wBoost = interpolate(frame, [cutF, cutF + 4], [0.035, 0], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
        });
        break;
      }
    }

    return { shakeOffset: { x: sx, y: sy }, whipScaleBoost: wBoost };
  }, [zoom_keyframes, transition_frames, panMode, frame, fps, has_webcam]);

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
    if (activeChunkLineLen > 26) return 44;
    if (activeChunkLineLen > 22) return 50;
    if (activeChunkLineLen > 18) return 56;
    return 64;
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

  const effectiveBgMusicVol = isSpeechActive ? 0.015 : (bg_music_volume || 0.045);

  // Layer 1 Geometry: Dynamic Track / Fit Wide / 40-60 Split
  const hasFullSourcePan = Boolean(
    pan_keyframes && pan_keyframes.length > 0 && source_width > source_height
  );
  const srcAspect = source_height > 0 ? source_width / source_height : 16 / 9;
  const visibleFrac = Math.max(0.75, 1.0 - (crop_bottom_pct || 0.17) - 0.02);

  const renderVideoLayer = () => {
    if (!resolvedVideoSrc) return null;

    if (!hasFullSourcePan) {
      return (
        <OffthreadVideo
          src={resolvedVideoSrc}
          muted
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
          }}
        />
      );
    }

    // FIT_WIDE: Crisp 16:9 fit-width over darkened Gaussian-blurred backdrop
    if (panMode === "fit_wide") {
      const wideH = Math.round(1080 / srcAspect);
      const wideTop = Math.round((1920 - wideH) / 2);
      return (
        <div style={{ position: "relative", width: 1080, height: 1920, overflow: "hidden" }}>
            <OffthreadVideo
            src={resolvedVideoSrc}
            muted
            style={{
              position: "absolute",
              inset: 0,
              width: "100%",
              height: "100%",
              objectFit: "cover",
              filter: "blur(14px) brightness(0.55)",
              transform: "scale(1.08)",
            }}
          />
          <div
            style={{
              position: "absolute",
              top: wideTop,
              left: 0,
              width: 1080,
              height: wideH,
              overflow: "hidden",
              boxShadow: "0 24px 68px rgba(0, 0, 0, 0.9)",
              borderTop: "1px solid rgba(255,255,255,0.12)",
              borderBottom: "1px solid rgba(255,255,255,0.12)",
            }}
          >
            <OffthreadVideo
              src={resolvedVideoSrc}
              muted
              style={{
                width: "100%",
                height: "100%",
                objectFit: "contain",
              }}
            />
          </div>
        </div>
      );
    }

    // TRACK + WEBCAM PIP: 40/60 Split (768px top webcam + 1152px tracked gameplay) OR facecam full punch-in
    if (has_webcam && webcam_box) {
      const wb = webcam_box;
      const wbFw = wb.frame_width || source_width;
      const wbFh = wb.frame_height || source_height;

      if (isFacecamFullActive) {
        const sFull = Math.max(1080 / Math.max(1, wb.safe_w), 1920 / Math.max(1, wb.safe_h));
        const vidW = wbFw * sFull;
        const vidH = wbFh * sFull;
        const leftPx = 540 - (wb.safe_x + wb.safe_w * 0.5) * sFull;
        const topPx = 960 - (wb.safe_y + wb.safe_h * 0.5) * sFull;
        return (
          <div style={{ position: "relative", width: 1080, height: 1920, overflow: "hidden" }}>
            <OffthreadVideo
              src={resolvedVideoSrc}
              muted
              style={{
                position: "absolute",
                left: leftPx,
                top: topPx,
                width: vidW,
                height: vidH,
                maxWidth: "none",
                maxHeight: "none",
              }}
            />
          </div>
        );
      }

      // Top 40% Webcam (1080 x 768) — slightly upward vertical bias (0.44) preserves head/hair
      const sTop = Math.max(1080 / Math.max(1, wb.safe_w), 768 / Math.max(1, wb.safe_h));
      const topVidW = wbFw * sTop;
      const topVidH = wbFh * sTop;
      const topLeftPx = 540 - (wb.safe_x + wb.safe_w * 0.5) * sTop;
      const topTopPx = Math.min(0, 384 - (wb.safe_y + wb.safe_h * 0.44) * sTop);

      // Bottom 60% Dynamically Tracked Gameplay (1080 x 1152, bottom 17% cropped)
      const botH = 1152 / visibleFrac;
      const botW = botH * srcAspect;
      const botTopPx = -0.02 * botH;
      const botShiftX = Math.max(0, botW - 1080);
      // Keep bottom gameplay viewport horizontal span clear of corner webcam PIP
      const wcLeftNorm = wb.x / Math.max(1, wbFw);
      const wcRightNorm = (wb.x + wb.w) / Math.max(1, wbFw);
      let safeXNorm = xNorm;
      if (botShiftX > 1) {
        if (wcRightNorm < 0.42) {
          const minShiftNorm = Math.min(0.62, (wcRightNorm * botW) / botShiftX);
          safeXNorm = Math.max(minShiftNorm, safeXNorm);
        } else if (wcLeftNorm > 0.58) {
          const maxShiftNorm = Math.max(0.38, ((wcLeftNorm * botW) - 1080) / botShiftX);
          safeXNorm = Math.min(maxShiftNorm, safeXNorm);
        }
      }
      const botLeftPx = -safeXNorm * botShiftX;

      return (
        <div style={{ position: "relative", width: 1080, height: 1920, overflow: "hidden" }}>
          <div
            style={{
              position: "absolute",
              top: 0,
              left: 0,
              width: 1080,
              height: 768,
              overflow: "hidden",
            }}
          >
            <OffthreadVideo
              src={resolvedVideoSrc}
              muted
              style={{
                position: "absolute",
                left: topLeftPx,
                top: topTopPx,
                width: topVidW,
                height: topVidH,
                maxWidth: "none",
                maxHeight: "none",
              }}
            />
          </div>
          <div
            style={{
              position: "absolute",
              top: 768,
              left: 0,
              width: 1080,
              height: 1152,
              overflow: "hidden",
            }}
          >
            <OffthreadVideo
              src={resolvedVideoSrc}
              muted
              style={{
                position: "absolute",
                left: botLeftPx,
                top: botTopPx,
                width: botW,
                height: botH,
                maxWidth: "none",
                maxHeight: "none",
              }}
            />
          </div>
        </div>
      );
    }

    // TRACK (Full-bleed 9:16 with bottom 17% cropped + dynamic horizontal panning)
    const fullH = 1920 / visibleFrac;
    const fullW = fullH * srcAspect;
    const fullTopPx = -0.02 * fullH;
    const maxShiftX = Math.max(0, fullW - 1080);
    const fullLeftPx = -xNorm * maxShiftX;

    return (
      <div style={{ position: "relative", width: 1080, height: 1920, overflow: "hidden" }}>
        <OffthreadVideo
          src={resolvedVideoSrc}
          muted
          style={{
            position: "absolute",
            left: fullLeftPx,
            top: fullTopPx,
            width: fullW,
            height: fullH,
            maxWidth: "none",
            maxHeight: "none",
          }}
        />
      </div>
    );
  };

  return (
    <AbsoluteFill
      style={{
        backgroundColor: "#000000",
        overflow: "hidden",
      }}
    >
      <style>{fontStyles}</style>

      {/* Layer 1: Dynamic Camera-Tracked / Fit-Wide Video with Spring Zoom & Damped Shake */}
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
        {renderVideoLayer()}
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
            columnGap: "20px",
            rowGap: "10px",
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

      {/* Layer 5: Boxless Kinetic Hinglish Word-Pop Captions (paused during hero slam, explicit token gap) */}
      {!activeHeroWord && activeChunk && (
        <div
          style={{
            position: "absolute",
            bottom: 340,
            left: 60,
            width: 960,
            maxWidth: 960,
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
              columnGap: "24px",
              rowGap: "12px",
              width: "100%",
              maxWidth: 940,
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
                  ? interpolate(wordElapsed, [0, 3], [0.90, 1.10], {
                      extrapolateLeft: "clamp",
                      extrapolateRight: "clamp",
                      easing: Easing.out(Easing.cubic),
                    })
                  : interpolate(wordElapsed, [3, 9], [1.10, 1.0], {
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

              const displayWord = sanitizeAscii(wordItem.word).toUpperCase();

              return (
                <span
                  key={`caption-word-${wordItem.start}-${idx}`}
                  style={{
                    fontFamily: "'Gendy', sans-serif",
                    fontWeight: 900,
                    fontSize: `${captionFontSize}px`,
                    lineHeight: 1.12,
                    letterSpacing: "1.5px",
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
                    padding: "0 4px",
                    margin: isSpoken || wordItem.is_emphasis ? "0 12px" : "0 6px",
                  }}
                >
                  {displayWord}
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
