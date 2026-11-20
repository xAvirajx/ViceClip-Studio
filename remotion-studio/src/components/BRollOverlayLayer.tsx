import React from "react";
import { Img, OffthreadVideo, spring, interpolate, useCurrentFrame, useVideoConfig, staticFile } from "remotion";
import { BRollInsert } from "../types";

interface BRollOverlayLayerProps {
  brollInserts: BRollInsert[];
}

export const BRollOverlayLayer: React.FC<BRollOverlayLayerProps> = ({ brollInserts }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();

  // If B-roll was skipped or is empty, cleanly render nothing so speaker layer takes full stage
  if (!brollInserts || brollInserts.length === 0) {
    return null;
  }

  return (
    <div
      style={{
        position: "absolute",
        top: 0,
        left: 0,
        width,
        height,
        pointerEvents: "none",
        zIndex: 20,
      }}
    >
      {brollInserts.map((broll, index) => {
        if (!broll.local_path) {
          return null;
        }

        const startFrame = Math.round(broll.start_sec * fps);
        const endFrame = Math.round(broll.end_sec * fps);

        if (frame < startFrame || frame > endFrame) {
          return null;
        }

        const totalInsertFrames = Math.max(1, endFrame - startFrame);
        const currentRelativeFrame = frame - startFrame;
        const insertProgress = Math.min(1.0, Math.max(0.0, currentRelativeFrame / totalInsertFrames));

        // Smooth spring transition on entry
        const entryProgress = spring({
          frame: currentRelativeFrame,
          fps,
          config: { damping: 14, mass: 0.5, stiffness: 150 },
        });

        // Smooth fade out over last 10 frames
        const framesUntilEnd = endFrame - frame;
        const exitProgress = Math.min(1.0, framesUntilEnd / 10);
        const opacity = Math.min(entryProgress, exitProgress);

        // Cinematic Ken Burns effect (Subtle slow zoom + dynamic pan)
        const kenBurnsScale = interpolate(insertProgress, [0, 1], [1.02, 1.16], {
          extrapolateRight: "clamp",
          extrapolateLeft: "clamp",
        });

        const panDirection = index % 2 === 0 ? 1 : -1;
        const kenBurnsPanX = interpolate(insertProgress, [0, 1], [0, panDirection * 28], {
          extrapolateRight: "clamp",
          extrapolateLeft: "clamp",
        });
        const kenBurnsPanY = interpolate(insertProgress, [0, 1], [0, -18], {
          extrapolateRight: "clamp",
          extrapolateLeft: "clamp",
        });

        const src = staticFile(broll.local_path);
        const isImage = /\.(png|jpe?g|webp|gif|bmp)$/i.test(broll.local_path);

        return (
          <div
            key={`broll-${index}`}
            style={{
              position: "absolute",
              top: 0,
              left: 0,
              width,
              height,
              opacity,
              overflow: "hidden",
              borderRadius: "20px",
              boxShadow: "0 25px 60px rgba(0,0,0,0.75)",
              transform: `scale(${0.96 + 0.04 * entryProgress})`,
              transformOrigin: "center center",
              transition: "opacity 0.12s ease",
            }}
          >
            {isImage ? (
              <Img
                src={src}
                style={{
                  width: "100%",
                  height: "100%",
                  objectFit: "cover",
                  transform: `scale(${kenBurnsScale}) translate3d(${kenBurnsPanX}px, ${kenBurnsPanY}px, 0)`,
                  transformOrigin: "center center",
                  willChange: "transform",
                }}
              />
            ) : (
              <OffthreadVideo
                src={src}
                style={{
                  width: "100%",
                  height: "100%",
                  objectFit: "cover",
                  transform: `scale(${kenBurnsScale})`,
                  transformOrigin: "center center",
                }}
              />
            )}

            {/* Cinematic subtle vignette and gradient overlay for readability */}
            <div
              style={{
                position: "absolute",
                top: 0,
                left: 0,
                right: 0,
                bottom: 0,
                background: "radial-gradient(circle at center, transparent 50%, rgba(0,0,0,0.55) 100%)",
                pointerEvents: "none",
              }}
            />
          </div>
        );
      })}
    </div>
  );
};
