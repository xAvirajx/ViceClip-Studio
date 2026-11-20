import React, { useMemo } from "react";
import { spring, useCurrentFrame, useVideoConfig } from "remotion";
import { WordItem, StudioPresetConfig } from "../types";
import { MarkerSwipeHighlight } from "../primitives/KineticTypographyPrimitives";

interface ViralHinglishCaptionsLayerProps {
  captions: WordItem[];
  preset?: StudioPresetConfig;
}

interface PhraseGroup {
  words: WordItem[];
  start: number;
  end: number;
}

export const ViralHinglishCaptionsLayer: React.FC<ViralHinglishCaptionsLayerProps> = ({
  captions,
  preset,
}) => {
  const frame = useCurrentFrame();
  const { fps, width } = useVideoConfig();
  const currentTimeSec = frame / fps;

  // Preset styles fallback
  const captionFont = preset?.font_pairing?.caption_font || "Montserrat";
  const defaultTextColor = preset?.color_palette?.text || "#FFFFFF";
  const highlightColor = preset?.active_word_style?.color || preset?.color_palette?.highlight || "#FFE600";
  const strokeColor = preset?.active_word_style?.stroke_color || "#000000";
  const strokeWidth = preset?.active_word_style?.stroke_width ?? 5;
  const highlightMode = preset?.active_word_style?.highlight_mode || "scale_pop";
  const isParchment = preset?.canvas_mode === "parchment_paper";

  // Group words into chunks of at most 3 words per screen
  const phraseGroups: PhraseGroup[] = useMemo(() => {
    if (!captions || captions.length === 0) return [];

    const groups: PhraseGroup[] = [];
    let currentChunk: WordItem[] = [];

    for (let i = 0; i < captions.length; i++) {
      currentChunk.push(captions[i]);

      // Break chunk at 3 words or if there is a natural pause (> 0.4s) before next word
      const hasPause = i < captions.length - 1 && captions[i + 1].start - captions[i].end > 0.4;
      if (currentChunk.length >= 3 || hasPause || i === captions.length - 1) {
        const start = currentChunk[0].start;
        const end = currentChunk[currentChunk.length - 1].end + 0.15;
        groups.push({
          words: currentChunk,
          start,
          end,
        });
        currentChunk = [];
      }
    }

    return groups;
  }, [captions]);

  // Find the active phrase group for current timestamp
  const activeGroup = useMemo(() => {
    for (const group of phraseGroups) {
      if (currentTimeSec >= group.start && currentTimeSec <= group.end) {
        return group;
      }
    }
    return null;
  }, [phraseGroups, currentTimeSec]);

  if (!activeGroup) {
    return null;
  }

  return (
    <div
      style={{
        position: "absolute",
        bottom: 380, // Platform lower-third safe zone
        left: 0,
        width,
        paddingLeft: 60,
        paddingRight: 160, // Platform right-side icon rail safe zone
        boxSizing: "border-box",
        display: "flex",
        justifyContent: "center",
        alignItems: "center",
        pointerEvents: "none",
        zIndex: 40,
      }}
    >
      <div
        style={{
          display: "flex",
          flexDirection: "row",
          flexWrap: "wrap",
          justifyContent: "center",
          alignItems: "center",
          gap: "18px",
          maxWidth: "92%",
          padding: "10px 20px",
        }}
      >
        {activeGroup.words.map((wordItem, idx) => {
          const isSpoken = currentTimeSec >= wordItem.start && currentTimeSec <= wordItem.end + 0.05;
          const isPast = currentTimeSec > wordItem.end + 0.05;

          const wordStartFrame = Math.round(wordItem.start * fps);
          const activeSpring = spring({
            frame: Math.max(0, frame - wordStartFrame),
            fps,
            config: { damping: 12, mass: 0.4, stiffness: 220 },
          });

          const scale = isSpoken ? 1.05 + 0.12 * activeSpring : 1.0;
          const tiltDeg = wordItem.is_emphasis ? (idx % 2 === 0 ? -4 : 4) : 0;

          // Color calculation
          let textColor = defaultTextColor;
          if (isSpoken) {
            textColor = wordItem.is_emphasis ? (preset?.color_palette?.accent || "#00FF66") : highlightColor;
          } else if (isPast) {
            textColor = preset?.color_palette?.text_secondary || "#E2E8F0";
          }

          // If documentary_explainer / marker swipe mode:
          if (isSpoken && highlightMode === "marker_swipe") {
            return (
              <MarkerSwipeHighlight
                key={`caption-${wordItem.start}-${idx}`}
                color={highlightColor}
                startFrame={wordStartFrame}
                durationInFrames={10}
              >
                <span
                  style={{
                    fontFamily: `${captionFont}, system-ui, sans-serif`,
                    fontWeight: 900,
                    fontSize: "66px",
                    lineHeight: 1.1,
                    letterSpacing: "1px",
                    textTransform: "uppercase",
                    color: isParchment ? "#1A1A1A" : "#FFFFFF",
                    display: "inline-block",
                    margin: "0 12px",
                    transform: `scale(${scale}) rotate(${tiltDeg}deg)`,
                  }}
                >
                  {wordItem.word}
                </span>
              </MarkerSwipeHighlight>
            );
          }

          return (
            <span
              key={`caption-${wordItem.start}-${idx}`}
              style={{
                fontFamily: `${captionFont}, system-ui, sans-serif`,
                fontWeight: 900,
                fontSize: "66px",
                lineHeight: 1.1,
                letterSpacing: "1px",
                textTransform: "uppercase",
                color: textColor,
                WebkitTextStroke: strokeWidth > 0 ? `${strokeWidth}px ${strokeColor}` : "none",
                paintOrder: "stroke fill",
                textShadow: isParchment
                  ? "none"
                  : "0 6px 20px rgba(0, 0, 0, 0.95), 0 2px 4px rgba(0,0,0,0.8)",
                transform: `scale(${scale}) rotate(${tiltDeg}deg)`,
                transformOrigin: "center bottom",
                display: "inline-block",
                margin: "0 12px",
                transition: "color 0.08s ease",
              }}
            >
              {wordItem.word}
            </span>
          );
        })}
      </div>
    </div>
  );
};
