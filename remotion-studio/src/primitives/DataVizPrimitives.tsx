import React from "react";
import { spring, interpolate, useCurrentFrame, useVideoConfig } from "remotion";

export interface DotMatrixPercentageGridProps {
  percentage: number; // e.g. 5 for 5%
  label?: string;     // e.g. "RETENTION RATE"
  primaryColor?: string; // Color for active illuminated dots
  inactiveColor?: string;
  startFrame?: number;
}

export const DotMatrixPercentageGrid: React.FC<DotMatrixPercentageGridProps> = ({
  percentage = 5,
  label = "AUDIENCE RETENTION",
  primaryColor = "#00F0FF",
  inactiveColor = "rgba(255, 255, 255, 0.12)",
  startFrame = 0,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const localFrame = Math.max(0, frame - startFrame);

  const targetDots = Math.min(100, Math.max(1, Math.round(percentage)));

  // Animate the dot count filling up
  const fillProgress = spring({
    frame: localFrame,
    fps,
    config: { damping: 14, stiffness: 90 },
  });

  const activeDotCount = Math.round(interpolate(fillProgress, [0, 1], [0, targetDots]));

  return (
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        backgroundColor: "rgba(11, 15, 25, 0.92)",
        border: `1.5px solid ${primaryColor}50`,
        borderRadius: 24,
        padding: "36px 48px",
        boxShadow: `0 20px 60px rgba(0, 0, 0, 0.8), 0 0 40px ${primaryColor}25`,
        backdropFilter: "blur(20px)",
        maxWidth: 580,
        margin: "0 auto",
      }}
    >
      {/* 10x10 Dot Grid Container */}
      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(10, 1fr)",
          gap: 12,
          margin: "10px 0 24px",
        }}
      >
        {Array.from({ length: 100 }).map((_, i) => {
          const isActive = i < activeDotCount;
          return (
            <div
              key={i}
              style={{
                width: 18,
                height: 18,
                borderRadius: "50%",
                backgroundColor: isActive ? primaryColor : inactiveColor,
                boxShadow: isActive ? `0 0 12px ${primaryColor}` : "none",
                transform: isActive ? "scale(1.15)" : "scale(1)",
                transition: "background-color 0.1s, transform 0.1s",
              }}
            />
          );
        })}
      </div>

      {/* Numerical Callout */}
      <div
        style={{
          fontFamily: "Montserrat",
          fontSize: 64,
          fontWeight: 900,
          color: primaryColor,
          letterSpacing: "-0.02em",
          textShadow: `0 0 20px ${primaryColor}80`,
        }}
      >
        ≈{percentage}%
      </div>

      {/* Label */}
      <div
        style={{
          fontFamily: "Inter",
          fontSize: 22,
          fontWeight: 700,
          color: "#94A3B8",
          textTransform: "uppercase",
          letterSpacing: "0.15em",
          marginTop: 6,
        }}
      >
        {label}
      </div>
    </div>
  );
};

export interface RollingCounterProps {
  targetValue: number;
  prefix?: string;
  suffix?: string;
  label?: string;
  color?: string;
  durationFrames?: number;
}

export const RollingCounter: React.FC<RollingCounterProps> = ({
  targetValue,
  prefix = "",
  suffix = "",
  label,
  color = "#FFE600",
  durationFrames = 25,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const progress = spring({
    frame,
    fps,
    config: { damping: 16, stiffness: 120 },
  });

  const currentValue = Math.round(interpolate(progress, [0, 1], [0, targetValue]));

  return (
    <div
      style={{
        display: "inline-flex",
        flexDirection: "column",
        alignItems: "center",
        padding: "16px 32px",
        backgroundColor: "rgba(0, 0, 0, 0.75)",
        borderRadius: 20,
        border: `1px solid ${color}40`,
        boxShadow: `0 10px 30px rgba(0, 0, 0, 0.5)`,
      }}
    >
      <div
        style={{
          fontFamily: "Montserrat",
          fontWeight: 900,
          fontSize: 72,
          color,
          textShadow: `0 0 25px ${color}60`,
        }}
      >
        {prefix}{currentValue.toLocaleString()}{suffix}
      </div>
      {label && (
        <div
          style={{
            fontFamily: "Inter",
            fontWeight: 600,
            fontSize: 20,
            color: "#CBD5E1",
            textTransform: "uppercase",
            letterSpacing: "0.1em",
            marginTop: 4,
          }}
        >
          {label}
        </div>
      )}
    </div>
  );
};

export interface BarChartItem {
  label: string;
  value: number; // 0 to 100
  color?: string;
}

export interface AnimatedBarChartProps {
  items: BarChartItem[];
  title?: string;
}

export const AnimatedBarChart: React.FC<AnimatedBarChartProps> = ({
  items,
  title,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  return (
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        gap: 16,
        backgroundColor: "rgba(15, 23, 42, 0.9)",
        border: "1px solid rgba(255, 255, 255, 0.15)",
        borderRadius: 20,
        padding: "28px 36px",
        width: 600,
        boxShadow: "0 20px 50px rgba(0, 0, 0, 0.7)",
      }}
    >
      {title && (
        <div
          style={{
            fontFamily: "Montserrat",
            fontWeight: 800,
            fontSize: 28,
            color: "#FFFFFF",
            marginBottom: 8,
          }}
        >
          {title}
        </div>
      )}
      {items.map((it, idx) => {
        const itemSpring = spring({
          frame: Math.max(0, frame - idx * 4),
          fps,
          config: { damping: 14, stiffness: 100 },
        });
        const widthPct = interpolate(itemSpring, [0, 1], [0, it.value]);
        const barColor = it.color || (idx === 0 ? "#00F0FF" : "#FF3366");

        return (
          <div key={idx} style={{ display: "flex", flexDirection: "column", gap: 6 }}>
            <div style={{ display: "flex", justifyContent: "space-between", fontFamily: "Inter", fontSize: 20, color: "#E2E8F0" }}>
              <span>{it.label}</span>
              <span style={{ fontWeight: 700, color: barColor }}>{Math.round(widthPct)}%</span>
            </div>
            <div style={{ width: "100%", height: 16, backgroundColor: "rgba(255,255,255,0.08)", borderRadius: 8, overflow: "hidden" }}>
              <div
                style={{
                  width: `${widthPct}%`,
                  height: "100%",
                  backgroundColor: barColor,
                  borderRadius: 8,
                  boxShadow: `0 0 10px ${barColor}80`,
                }}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
};
