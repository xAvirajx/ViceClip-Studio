import React from "react";
import { spring, interpolate, useCurrentFrame, useVideoConfig } from "remotion";

export interface GlassCalloutPillProps {
  icon?: string;
  headline: string;
  subheadline?: string;
  borderColor?: string;
  glowColor?: string;
}

export const GlassCalloutPill: React.FC<GlassCalloutPillProps> = ({
  icon = "💡",
  headline,
  subheadline,
  borderColor = "rgba(255, 255, 255, 0.25)",
  glowColor = "rgba(0, 240, 255, 0.3)",
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const translateY = spring({
    frame,
    fps,
    config: { damping: 14, stiffness: 120 },
  });

  const animY = interpolate(translateY, [0, 1], [-40, 0]);
  const opacity = interpolate(translateY, [0, 1], [0, 1]);

  return (
    <div
      style={{
        display: "inline-flex",
        alignItems: "center",
        gap: 16,
        padding: "16px 28px",
        backgroundColor: "rgba(22, 27, 34, 0.75)",
        backdropFilter: "blur(20px)",
        border: `1.5px solid ${borderColor}`,
        borderRadius: 50,
        boxShadow: `0 15px 40px rgba(0, 0, 0, 0.6), 0 0 25px ${glowColor}`,
        transform: `translateY(${animY}px)`,
        opacity,
      }}
    >
      <span style={{ fontSize: 36 }}>{icon}</span>
      <div style={{ display: "flex", flexDirection: "column" }}>
        <span style={{ fontFamily: "Montserrat", fontWeight: 800, fontSize: 26, color: "#FFFFFF" }}>
          {headline}
        </span>
        {subheadline && (
          <span style={{ fontFamily: "Inter", fontWeight: 500, fontSize: 18, color: "#94A3B8" }}>
            {subheadline}
          </span>
        )}
      </div>
    </div>
  );
};

export interface NotificationToastProps {
  appName?: string;
  title: string;
  body: string;
  timeAgo?: string;
}

export const NotificationToast: React.FC<NotificationToastProps> = ({
  appName = "INVESTMENT ALERT",
  title,
  body,
  timeAgo = "now",
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const slideIn = spring({
    frame,
    fps,
    config: { damping: 15, stiffness: 140 },
  });

  const y = interpolate(slideIn, [0, 1], [-120, 0]);

  return (
    <div
      style={{
        width: 680,
        backgroundColor: "rgba(30, 41, 59, 0.85)",
        backdropFilter: "blur(24px)",
        borderRadius: 24,
        border: "1px solid rgba(255, 255, 255, 0.2)",
        padding: "20px 28px",
        boxShadow: "0 25px 60px rgba(0, 0, 0, 0.7)",
        transform: `translateY(${y}px)`,
        boxSizing: "border-box",
      }}
    >
      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 8 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <div style={{ width: 14, height: 14, borderRadius: "50%", backgroundColor: "#38BDF8" }} />
          <span style={{ fontFamily: "Inter", fontSize: 16, fontWeight: 700, color: "#94A3B8", letterSpacing: "0.08em" }}>
            {appName}
          </span>
        </div>
        <span style={{ fontFamily: "Inter", fontSize: 16, color: "#64748B" }}>{timeAgo}</span>
      </div>
      <div style={{ fontFamily: "Montserrat", fontSize: 24, fontWeight: 800, color: "#FFFFFF", marginBottom: 4 }}>
        {title}
      </div>
      <div style={{ fontFamily: "Inter", fontSize: 20, color: "#E2E8F0", lineHeight: 1.3 }}>
        {body}
      </div>
    </div>
  );
};

export interface BrowserChromeWindowProps {
  children: React.ReactNode;
  urlBarText?: string;
  width?: number;
  height?: number;
  borderRadius?: number;
}

export const BrowserChromeWindow: React.FC<BrowserChromeWindowProps> = ({
  children,
  urlBarText = "https://viral-creator.studio",
  width = 820,
  height = 540,
  borderRadius = 22,
}) => {
  return (
    <div
      style={{
        width,
        height,
        backgroundColor: "#1E293B",
        borderRadius,
        overflow: "hidden",
        border: "1.5px solid rgba(255, 255, 255, 0.18)",
        boxShadow: "0 30px 80px rgba(0, 0, 0, 0.85)",
        display: "flex",
        flexDirection: "column",
      }}
    >
      {/* Chrome Top Bar */}
      <div
        style={{
          height: 48,
          backgroundColor: "#0F172A",
          display: "flex",
          alignItems: "center",
          padding: "0 18px",
          gap: 16,
          borderBottom: "1px solid rgba(255, 255, 255, 0.08)",
        }}
      >
        {/* Window Dots */}
        <div style={{ display: "flex", gap: 8 }}>
          <div style={{ width: 14, height: 14, borderRadius: "50%", backgroundColor: "#EF4444" }} />
          <div style={{ width: 14, height: 14, borderRadius: "50%", backgroundColor: "#F59E0B" }} />
          <div style={{ width: 14, height: 14, borderRadius: "50%", backgroundColor: "#10B981" }} />
        </div>
        {/* Fake URL Bar */}
        <div
          style={{
            flex: 1,
            height: 28,
            backgroundColor: "rgba(255, 255, 255, 0.08)",
            borderRadius: 8,
            display: "flex",
            alignItems: "center",
            padding: "0 12px",
            fontFamily: "Inter",
            fontSize: 14,
            color: "#94A3B8",
          }}
        >
          🔒 {urlBarText}
        </div>
      </div>

      {/* Main Body */}
      <div style={{ flex: 1, position: "relative", overflow: "hidden" }}>
        {children}
      </div>
    </div>
  );
};
