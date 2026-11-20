import React from "react";
import { spring, interpolate, useCurrentFrame, useVideoConfig } from "remotion";

export interface HandDrawnArrowProps {
  color?: string;
  rotationDeg?: number;
  scale?: number;
}

export const HandDrawnArrow: React.FC<HandDrawnArrowProps> = ({
  color = "#FFE600",
  rotationDeg = -15,
  scale = 1,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const drawProgress = spring({
    frame,
    fps,
    config: { damping: 12, stiffness: 140 },
  });

  const strokeDashoffset = interpolate(drawProgress, [0, 1], [300, 0]);

  return (
    <svg
      width={140 * scale}
      height={140 * scale}
      viewBox="0 0 100 100"
      style={{
        transform: `rotate(${rotationDeg}deg)`,
        filter: `drop-shadow(0 2px 10px rgba(0,0,0,0.6))`,
      }}
    >
      <path
        d="M 15 25 Q 60 20 75 60 Q 78 70 80 85 M 65 72 L 80 85 L 85 68"
        fill="none"
        stroke={color}
        strokeWidth="6"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeDasharray="300"
        strokeDashoffset={strokeDashoffset}
      />
    </svg>
  );
};

export interface CirclingUnderlineProps {
  color?: string;
  width?: number;
}

export const CirclingUnderline: React.FC<CirclingUnderlineProps> = ({
  color = "#FF3366",
  width = 240,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const progress = spring({
    frame,
    fps,
    config: { damping: 14, stiffness: 110 },
  });

  const offset = interpolate(progress, [0, 1], [400, 0]);

  return (
    <svg width={width} height={36} viewBox="0 0 200 30" style={{ overflow: "visible" }}>
      <path
        d="M 5 20 Q 90 28 195 16 Q 100 8 10 24"
        fill="none"
        stroke={color}
        strokeWidth="5"
        strokeLinecap="round"
        strokeDasharray="400"
        strokeDashoffset={offset}
      />
    </svg>
  );
};

export interface MicroCTABadgeProps {
  ctaText?: string;
  icon?: string;
  backgroundColor?: string;
  textColor?: string;
}

export const MicroCTABadge: React.FC<MicroCTABadgeProps> = ({
  ctaText = "SAVE THIS 🔥",
  icon = "📌",
  backgroundColor = "#FFE600",
  textColor = "#121212",
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const bounce = spring({
    frame,
    fps,
    config: { damping: 8, mass: 0.5, stiffness: 220 },
  });

  const pulse = Math.sin(frame * 0.15) * 0.05 + 1;

  return (
    <div
      style={{
        display: "inline-flex",
        alignItems: "center",
        gap: 12,
        padding: "14px 28px",
        backgroundColor,
        borderRadius: 50,
        boxShadow: "0 10px 30px rgba(0, 0, 0, 0.6), 0 0 20px rgba(255, 230, 0, 0.4)",
        transform: `scale(${bounce * pulse})`,
      }}
    >
      <span style={{ fontSize: 26 }}>{icon}</span>
      <span
        style={{
          fontFamily: "Montserrat",
          fontSize: 24,
          fontWeight: 900,
          color: textColor,
          textTransform: "uppercase",
          letterSpacing: "0.08em",
        }}
      >
        {ctaText}
      </span>
    </div>
  );
};
