import React, { useMemo } from "react";
import { OffthreadVideo, spring, useCurrentFrame, useVideoConfig, staticFile } from "remotion";
import { FaceTrackFrame, StudioPresetConfig } from "../types";
import { MaskingTapeCornerStrip } from "../primitives/DynamicBackdropPrimitives";

interface TrackedSpeakerLayerProps {
  videoSrc: string;
  faceTrack: FaceTrackFrame[];
  zoomKeyframes: number[];
  preset?: StudioPresetConfig;
  layoutModeOverride?: string;
}

export const TrackedSpeakerLayer: React.FC<TrackedSpeakerLayerProps> = ({
  videoSrc,
  faceTrack,
  zoomKeyframes,
  preset,
  layoutModeOverride,
}) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();

  // 1. Get current frame track data
  const currentFrameData = useMemo(() => {
    if (!faceTrack || faceTrack.length === 0) return null;
    const clampedFrame = Math.min(frame, faceTrack.length - 1);
    return faceTrack[clampedFrame];
  }, [faceTrack, frame]);

  // Check if face track actually contains any multi-speaker split frames
  const hasSplitFrames = useMemo(() => {
    if (!faceTrack || faceTrack.length === 0) return false;
    return faceTrack.some((f) => f.layout === "split");
  }, [faceTrack]);

  const currentFaceX = currentFrameData?.x ?? 0.5;
  const rawLayout = currentFrameData?.layout ?? "single";
  const layout = layoutModeOverride === "split_screen" ? "split" : (layoutModeOverride === "full_bleed_closeup" ? "single" : rawLayout);

  const splitTopX = currentFrameData?.split_top_x ?? 0.35;
  const splitBottomX = currentFrameData?.split_bottom_x ?? 0.65;

  // 2. Calculate Punch-In Zoom factor from keyframes
  const zoomMultiplier = useMemo(() => {
    let zoomVal = 1.0;
    for (const zk of zoomKeyframes) {
      const zoomStartFrame = Math.round(zk * fps);
      const zoomEndFrame = zoomStartFrame + Math.round(2.4 * fps);

      if (frame >= zoomStartFrame && frame <= zoomEndFrame) {
        const progress = spring({
          frame: frame - zoomStartFrame,
          fps,
          config: { damping: 14, mass: 0.5, stiffness: 120 },
        });
        zoomVal = 1.0 + 0.15 * progress;
        break;
      }
    }
    return zoomVal;
  }, [zoomKeyframes, frame, fps]);

  const resolvedSrc = videoSrc.startsWith("http") || videoSrc.startsWith("/") || videoSrc.startsWith("blob:")
    ? videoSrc
    : staticFile(videoSrc);

  const effectiveCanvasMode = layoutModeOverride === "full_bleed_closeup"
    ? "full_bleed"
    : (preset?.canvas_mode || "full_bleed");

  // Only permit framed card when explicitly configured in preset AND not in full_bleed mode
  const isFramedCard = (preset?.canvas_mode === "framed_card" || preset?.canvas_mode === "parchment_paper") && layoutModeOverride !== "full_bleed_closeup";

  // ---------------------------------------------------------------------------
  // Two-Speaker Stacked Split-Screen Mode
  // Strictly disabled if face track has 0 split frames (never duplicate single speaker)
  // ---------------------------------------------------------------------------
  const shouldRenderSplit = hasSplitFrames && (layout === "split" || preset?.canvas_mode === "split_screen");
  if (shouldRenderSplit) {
    const halfHeight = height / 2; // 960px

    return (
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          width,
          height,
          overflow: "hidden",
          backgroundColor: "#000",
          zIndex: 10,
        }}
      >
        {/* Top Speaker Section (1080x960) */}
        <div style={{ position: "absolute", top: 0, left: 0, width, height: halfHeight, overflow: "hidden" }}>
          <div style={{ position: "absolute", top: 0, left: 0, width: "100%", height: "100%" }}>
            <OffthreadVideo src={resolvedSrc} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
          </div>
        </div>

        {/* Center Split Divider Accent */}
        <div
          style={{
            position: "absolute",
            top: halfHeight - 2,
            left: 0,
            width,
            height: 4,
            backgroundColor: preset?.color_palette?.highlight || "#FFE600",
            boxShadow: `0 0 16px ${preset?.color_palette?.highlight || "#FFE600"}80`,
            zIndex: 15,
          }}
        />

        {/* Bottom Speaker Section (1080x960) */}
        <div style={{ position: "absolute", top: halfHeight, left: 0, width, height: halfHeight, overflow: "hidden" }}>
          <div style={{ position: "absolute", top: 0, left: 0, width: "100%", height: "100%" }}>
            <OffthreadVideo src={resolvedSrc} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
          </div>
        </div>
      </div>
    );
  }

  // ---------------------------------------------------------------------------
  // Framed Card Mode (Documentary Explainer, Podcast Clip, Clean Creator, Tech SaaS)
  // ---------------------------------------------------------------------------
  if (isFramedCard) {
    const cardStyle = preset?.card_style;
    const is16x9 = cardStyle?.aspect_ratio === "16:9" || effectiveCanvasMode === "parchment_paper";
    const cardWidth = Math.round(width * ((cardStyle?.width_pct || 90) / 100));
    const cardHeight = is16x9 ? Math.round(cardWidth * (9 / 16)) : Math.round(cardWidth * (16 / 9) * 0.75);

    const cardTop = Math.round((height - cardHeight) / 2) - 80;
    const cardLeft = Math.round((width - cardWidth) / 2);

    return (
      <>
        {/* Blurred backdrop duplicate if blurred_backdrop mode */}
        {effectiveCanvasMode === "blurred_backdrop" && (
          <div
            style={{
              position: "absolute",
              top: 0,
              left: 0,
              width,
              height,
              overflow: "hidden",
              zIndex: 5,
            }}
          >
            <OffthreadVideo
              src={resolvedSrc}
              style={{
                width: "100%",
                height: "100%",
                objectFit: "cover",
                filter: "blur(40px) brightness(0.35)",
                transform: "scale(1.2)",
              }}
            />
          </div>
        )}

        {/* Centered Framed Card Container */}
        <div
          style={{
            position: "absolute",
            top: cardTop,
            left: cardLeft,
            width: cardWidth,
            height: cardHeight,
            zIndex: 15,
          }}
        >
          {/* Masking Tape Corners for Documentary Explainer */}
          {cardStyle?.has_tape_corners && (
            <>
              <MaskingTapeCornerStrip position="top-left" />
              <MaskingTapeCornerStrip position="top-right" />
              <MaskingTapeCornerStrip position="bottom-left" />
              <MaskingTapeCornerStrip position="bottom-right" />
            </>
          )}

          {/* Video Container Card */}
          <div
            style={{
              width: "100%",
              height: "100%",
              borderRadius: cardStyle?.border_radius || 16,
              overflow: "hidden",
              border: cardStyle?.border || "none",
              boxShadow: cardStyle?.box_shadow || "0 25px 60px rgba(0,0,0,0.6)",
              backgroundColor: "#000",
              position: "relative",
            }}
          >
            <OffthreadVideo
              src={resolvedSrc}
              style={{
                width: "100%",
                height: "100%",
                objectFit: "cover",
                transform: `scale(${zoomMultiplier})`,
                transformOrigin: "center center",
              }}
            />
          </div>
        </div>
      </>
    );
  }

  // ---------------------------------------------------------------------------
  // Single Speaker Standard 9:16 Pre-Cropped Vertical Video
  // Pre-cropped to 1080x1920 30fps by FFmpeg for zero software-cropping bottlenecks
  // ---------------------------------------------------------------------------
  return (
    <div
      style={{
        position: "absolute",
        top: 0,
        left: 0,
        width,
        height,
        overflow: "hidden",
        backgroundColor: "#000",
        zIndex: 10,
      }}
    >
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          width,
          height,
          transform: `scale(${zoomMultiplier})`,
          transformOrigin: "center center",
          willChange: "transform",
        }}
      >
        <OffthreadVideo
          src={resolvedSrc}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
          }}
        />
      </div>
    </div>
  );
};
