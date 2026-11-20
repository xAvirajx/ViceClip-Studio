import React from "react";
import { spring, useCurrentFrame, useVideoConfig } from "remotion";
import { StudioPresetConfig } from "../types";

interface HookTitleCardProps {
  title: string;
  preset?: StudioPresetConfig;
}

export const HookTitleCard: React.FC<HookTitleCardProps> = ({ title, preset }) => {
  const frame = useCurrentFrame();
  const { fps, width } = useVideoConfig();

  // Active during seconds 0.0 to 2.5
  const startFrame = 0;
  const endFrame = Math.round(2.5 * fps);

  if (frame > endFrame) {
    return null;
  }

  // Spring entry animation
  const entryProgress = spring({
    frame,
    fps,
    config: { damping: 14, mass: 0.7, stiffness: 160 },
  });

  // Exit fade out over last 12 frames
  const framesRemaining = endFrame - frame;
  const exitProgress = Math.min(1.0, framesRemaining / 12);
  const opacity = Math.min(entryProgress, exitProgress);

  const translateY = (1.0 - entryProgress) * -120;
  const scale = 0.85 + 0.15 * entryProgress;

  const isParchment = preset?.canvas_mode === "parchment_paper";
  const headlineFont = preset?.font_pairing?.headline_font || "Montserrat";
  const accentFont = preset?.font_pairing?.accent_font || "Caveat";
  const primaryColor = preset?.color_palette?.primary || "#FFE600";

  // Documentary Explainer: Handwritten Terracotta/Red intro header
  if (isParchment) {
    return (
      <div
        style={{
          position: "absolute",
          top: 210,
          left: 0,
          width,
          paddingLeft: 60,
          paddingRight: 160,
          boxSizing: "border-box",
          display: "flex",
          justifyContent: "center",
          alignItems: "center",
          pointerEvents: "none",
          zIndex: 50,
          opacity,
          transform: `translateY(${translateY}px) scale(${scale})`,
        }}
      >
        <div
          style={{
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            gap: 4,
          }}
        >
          <span
            style={{
              fontFamily: `${accentFont}, cursive, sans-serif`,
              fontSize: "44px",
              fontWeight: 700,
              color: "#C84B31", // Terracotta red
              transform: "rotate(-2deg)",
            }}
          >
            ✦ Key Insight ✦
          </span>
          <span
            style={{
              fontFamily: `${headlineFont}, sans-serif`,
              fontWeight: 900,
              fontSize: "42px",
              color: "#2A2218",
              textTransform: "uppercase",
              letterSpacing: "0.04em",
              textAlign: "center",
              backgroundColor: "rgba(255, 230, 0, 0.4)",
              padding: "4px 18px",
              borderRadius: 6,
            }}
          >
            {title}
          </span>
        </div>
      </div>
    );
  }

  // Standard Studio Hook Banner
  return (
    <div
      style={{
        position: "absolute",
        top: 220, // Platform UI top safe-zone guardrail
        left: 0,
        width,
        paddingLeft: 60,
        paddingRight: 160, // Avoids right-side UI icon column on Reels/Shorts
        boxSizing: "border-box",
        display: "flex",
        justifyContent: "center",
        alignItems: "center",
        pointerEvents: "none",
        zIndex: 50,
        opacity,
        transform: `translateY(${translateY}px) scale(${scale})`,
        transformOrigin: "center top",
      }}
    >
      <div
        style={{
          maxWidth: "85%",
          background: "linear-gradient(135deg, rgba(15, 23, 42, 0.94) 0%, rgba(30, 41, 59, 0.94) 100%)",
          border: `3px solid ${primaryColor}`,
          borderRadius: "20px",
          padding: "18px 36px",
          boxShadow: `0 12px 40px rgba(0, 0, 0, 0.7), 0 0 25px ${primaryColor}50`,
          textAlign: "center",
          backdropFilter: "blur(14px)",
        }}
      >
        <span
          style={{
            fontFamily: `${headlineFont}, system-ui, sans-serif`,
            fontWeight: 900,
            fontSize: "44px",
            lineHeight: 1.15,
            letterSpacing: "0.5px",
            color: "#FFFFFF",
            textTransform: "uppercase",
            textShadow: "0 4px 14px rgba(0,0,0,0.8)",
          }}
        >
          {title}
        </span>
      </div>
    </div>
  );
};
