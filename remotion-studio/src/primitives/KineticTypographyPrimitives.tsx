import React from "react";
import { spring, interpolate, useCurrentFrame, useVideoConfig } from "remotion";

export interface HeroKeywordSlamProps {
  text: string;
  primaryColor?: string;
  accentColor?: string;
  fontFamily?: string;
  startFrame?: number;
}

export const HeroKeywordSlam: React.FC<HeroKeywordSlamProps> = ({
  text,
  primaryColor = "#FFE600",
  accentColor = "#FF0055",
  fontFamily = "Montserrat",
  startFrame = 0,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const localFrame = Math.max(0, frame - startFrame);

  const scale = spring({
    frame: localFrame,
    fps,
    config: { damping: 9, mass: 0.6, stiffness: 220 },
  });

  const opacity = interpolate(localFrame, [0, 4], [0, 1], {
    extrapolateRight: "clamp",
  });

  return (
    <div
      style={{
        display: "inline-block",
        transform: `scale(${scale})`,
        opacity,
        fontFamily,
        fontWeight: 900,
        fontSize: 78,
        textTransform: "uppercase",
        letterSpacing: "0.04em",
        background: `linear-gradient(135deg, ${primaryColor} 0%, #FFFFFF 50%, ${accentColor} 100%)`,
        WebkitBackgroundClip: "text",
        WebkitTextFillColor: "transparent",
        filter: `drop-shadow(0px 8px 24px rgba(0, 0, 0, 0.85)) drop-shadow(0px 0px 30px ${primaryColor}80)`,
        padding: "8px 20px",
        margin: "10px 0",
      }}
    >
      {text}
    </div>
  );
};

export interface MarkerSwipeHighlightProps {
  children: React.ReactNode;
  color?: string;
  startFrame?: number;
  durationInFrames?: number;
}

export const MarkerSwipeHighlight: React.FC<MarkerSwipeHighlightProps> = ({
  children,
  color = "#FFE600",
  startFrame = 0,
  durationInFrames = 12,
}) => {
  const frame = useCurrentFrame();
  const localFrame = Math.max(0, frame - startFrame);

  const swipeProgress = interpolate(localFrame, [0, durationInFrames], [0, 100], {
    extrapolateRight: "clamp",
  });

  return (
    <span
      style={{
        position: "relative",
        display: "inline-block",
        padding: "2px 8px",
        margin: "0 4px",
      }}
    >
      {/* Animated Marker Swipe Rectangle */}
      <span
        style={{
          position: "absolute",
          left: 0,
          bottom: "12%",
          width: `${swipeProgress}%`,
          height: "72%",
          backgroundColor: color,
          borderRadius: 4,
          transform: "rotate(-1.2deg)",
          zIndex: 0,
          opacity: 0.9,
          boxShadow: `0 2px 10px ${color}60`,
        }}
      />
      <span style={{ position: "relative", zIndex: 1, color: "#1A1A1A", fontWeight: 800 }}>
        {children}
      </span>
    </span>
  );
};

export interface KineticTakeoverCardProps {
  headlineText: string;
  subText?: string;
  backgroundColor?: string;
  textColor?: string;
  highlightColor?: string;
  fontFamily?: string;
  hasParchmentTexture?: boolean;
}

export const KineticTakeoverCard: React.FC<KineticTakeoverCardProps> = ({
  headlineText,
  subText,
  backgroundColor = "#F5EFE6",
  textColor = "#1F1B16",
  highlightColor = "#FFE600",
  fontFamily = "Montserrat",
  hasParchmentTexture = true,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const scale = spring({
    frame,
    fps,
    config: { damping: 12, mass: 0.7, stiffness: 180 },
  });

  const words = headlineText.split(" ");

  return (
    <div
      style={{
        position: "absolute",
        top: 0,
        left: 0,
        width: 1080,
        height: 1920,
        backgroundColor,
        display: "flex",
        flexDirection: "column",
        justifyContent: "center",
        alignItems: "center",
        padding: "0 80px",
        zIndex: 50,
        boxSizing: "border-box",
      }}
    >
      {/* Optional Parchment Texture Lines */}
      {hasParchmentTexture && (
        <div
          style={{
            position: "absolute",
            inset: 0,
            opacity: 0.04,
            backgroundImage: "radial-gradient(#2c2218 1px, transparent 1px)",
            backgroundSize: "24px 24px",
            pointerEvents: "none",
          }}
        />
      )}

      {/* Main Kinetic Typography Word Stack */}
      <div
        style={{
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          gap: 20,
          transform: `scale(${scale})`,
        }}
      >
        {words.map((w, idx) => {
          const isHighlighted = idx % 2 === 1;
          return (
            <div
              key={idx}
              style={{
                fontFamily,
                fontWeight: 900,
                fontSize: 84,
                lineHeight: 1.1,
                textTransform: "uppercase",
                color: isHighlighted ? "#1F1B16" : textColor,
                backgroundColor: isHighlighted ? highlightColor : "transparent",
                padding: isHighlighted ? "6px 24px" : "0",
                borderRadius: 8,
                transform: isHighlighted ? "rotate(-1.5deg)" : "none",
                boxShadow: isHighlighted ? "0 8px 20px rgba(0,0,0,0.12)" : "none",
                textAlign: "center",
              }}
            >
              {w}
            </div>
          );
        })}

        {subText && (
          <div
            style={{
              fontFamily: "Inter",
              fontWeight: 600,
              fontSize: 36,
              color: textColor,
              opacity: 0.75,
              marginTop: 30,
              textAlign: "center",
              maxWidth: 720,
            }}
          >
            {subText}
          </div>
        )}
      </div>
    </div>
  );
};

export interface TypewriterRevealProps {
  text: string;
  fontFamily?: string;
  fontSize?: number;
  color?: string;
  speedFrames?: number;
}

export const TypewriterReveal: React.FC<TypewriterRevealProps> = ({
  text,
  fontFamily = "Inter",
  fontSize = 48,
  color = "#FFFFFF",
  speedFrames = 2,
}) => {
  const frame = useCurrentFrame();
  const charsToShow = Math.min(text.length, Math.floor(frame / speedFrames));
  const displayText = text.slice(0, charsToShow);

  return (
    <div
      style={{
        fontFamily,
        fontSize,
        fontWeight: 700,
        color,
        display: "inline-block",
        borderRight: frame % 15 < 8 ? `3px solid ${color}` : "3px solid transparent",
        paddingRight: 4,
      }}
    >
      {displayText}
    </div>
  );
};

export interface SplitMaskRevealProps {
  children: React.ReactNode;
  startFrame?: number;
  duration?: number;
}

export const SplitMaskReveal: React.FC<SplitMaskRevealProps> = ({
  children,
  startFrame = 0,
  duration = 18,
}) => {
  const frame = useCurrentFrame();
  const local = Math.max(0, frame - startFrame);

  const clipProgress = interpolate(local, [0, duration], [0, 100], {
    extrapolateRight: "clamp",
  });

  return (
    <div
      style={{
        clipPath: `inset(0 ${100 - clipProgress}% 0 0)`,
        transition: "clip-path 0.1s ease-out",
      }}
    >
      {children}
    </div>
  );
};
