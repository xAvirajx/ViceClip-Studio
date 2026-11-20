import React from "react";
import { useCurrentFrame } from "remotion";

export interface AudioSineWaveRibbonsProps {
  color?: string;
  secondaryColor?: string;
}

export const AudioSineWaveRibbons: React.FC<AudioSineWaveRibbonsProps> = ({
  color = "#00F0FF",
  secondaryColor = "#7000FF",
}) => {
  const frame = useCurrentFrame();

  // Generate 3 sinusoidal wavy SVG paths
  const width = 1080;
  const height = 1920;
  const points1: string[] = [];
  const points2: string[] = [];

  for (let x = 0; x <= width; x += 40) {
    const y1 = height * 0.5 + Math.sin((x * 0.008) + (frame * 0.08)) * 90 + Math.cos((x * 0.003) - (frame * 0.04)) * 50;
    const y2 = height * 0.52 + Math.cos((x * 0.006) + (frame * 0.06)) * 80 + Math.sin((x * 0.004) + (frame * 0.03)) * 40;
    points1.push(`${x},${y1}`);
    points2.push(`${x},${y2}`);
  }

  const d1 = `M ${points1.join(" L ")}`;
  const d2 = `M ${points2.join(" L ")}`;

  return (
    <svg
      style={{
        position: "absolute",
        top: 0,
        left: 0,
        width,
        height,
        pointerEvents: "none",
        zIndex: 2,
        opacity: 0.6,
      }}
    >
      <defs>
        <linearGradient id="sineGrad1" x1="0%" y1="0%" x2="100%" y2="0%">
          <stop offset="0%" stopColor={color} stopOpacity="0.8" />
          <stop offset="100%" stopColor={secondaryColor} stopOpacity="0.8" />
        </linearGradient>
      </defs>
      <path d={d1} fill="none" stroke="url(#sineGrad1)" strokeWidth="4" strokeLinecap="round" filter="drop-shadow(0 0 16px #00F0FF)" />
      <path d={d2} fill="none" stroke={secondaryColor} strokeWidth="2.5" strokeOpacity="0.7" strokeDasharray="8 6" />
    </svg>
  );
};

export const AuroraMeshGradient: React.FC = () => {
  const frame = useCurrentFrame();
  const angle = (frame * 0.5) % 360;

  return (
    <div
      style={{
        position: "absolute",
        top: 0,
        left: 0,
        width: 1080,
        height: 1920,
        zIndex: 1,
        pointerEvents: "none",
        overflow: "hidden",
        opacity: 0.45,
      }}
    >
      <div
        style={{
          position: "absolute",
          top: "-20%",
          left: "-20%",
          width: "140%",
          height: "140%",
          background: `radial-gradient(circle at ${50 + Math.sin(frame * 0.02) * 20}% ${50 + Math.cos(frame * 0.02) * 20}%, #7000FF 0%, transparent 45%), radial-gradient(circle at ${30 + Math.cos(frame * 0.03) * 20}% ${70 + Math.sin(frame * 0.03) * 20}%, #00F0FF 0%, transparent 40%), radial-gradient(circle at 80% 20%, #FF0055 0%, transparent 35%)`,
          filter: "blur(90px)",
          transform: `rotate(${angle * 0.2}deg)`,
        }}
      />
    </div>
  );
};

export const DarkUIDotGrid: React.FC = () => {
  return (
    <div
      style={{
        position: "absolute",
        top: 0,
        left: 0,
        width: 1080,
        height: 1920,
        zIndex: 1,
        pointerEvents: "none",
        backgroundImage: "radial-gradient(rgba(255, 255, 255, 0.12) 1.5px, transparent 1.5px)",
        backgroundSize: "36px 36px",
      }}
    />
  );
};

export interface ParchmentPaperBackdropProps {
  hasTapeCorners?: boolean;
}

export const ParchmentPaperBackdrop: React.FC<ParchmentPaperBackdropProps> = () => {
  return (
    <div
      style={{
        position: "absolute",
        top: 0,
        left: 0,
        width: 1080,
        height: 1920,
        backgroundColor: "#F5EFE6",
        zIndex: 1,
      }}
    >
      {/* Subtle organic texture grid */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          opacity: 0.035,
          backgroundImage: "radial-gradient(#2A2218 1px, transparent 1px)",
          backgroundSize: "20px 20px",
        }}
      />
    </div>
  );
};

export const MaskingTapeCornerStrip: React.FC<{
  position: "top-left" | "top-right" | "bottom-left" | "bottom-right";
}> = ({ position }) => {
  const isLeft = position.includes("left");
  const isTop = position.includes("top");
  const rotation = isLeft ? (isTop ? -25 : 25) : (isTop ? 25 : -25);

  const style: React.CSSProperties = {
    position: "absolute",
    width: 120,
    height: 38,
    backgroundColor: "rgba(240, 230, 205, 0.88)",
    boxShadow: "0 2px 6px rgba(0, 0, 0, 0.18)",
    borderLeft: "2px dashed rgba(200, 185, 150, 0.5)",
    borderRight: "2px dashed rgba(200, 185, 150, 0.5)",
    transform: `rotate(${rotation}deg)`,
    zIndex: 35,
    top: isTop ? -14 : "auto",
    bottom: !isTop ? -14 : "auto",
    left: isLeft ? -25 : "auto",
    right: !isLeft ? -25 : "auto",
    pointerEvents: "none",
  };

  return <div style={style} />;
};

export const FilmGrainOverlay: React.FC = () => {
  const frame = useCurrentFrame();
  const shift = (frame * 17) % 100;

  return (
    <div
      style={{
        position: "absolute",
        top: 0,
        left: 0,
        width: 1080,
        height: 1920,
        zIndex: 90,
        pointerEvents: "none",
        opacity: 0.06,
        backgroundImage: `radial-gradient(circle at ${shift}% ${shift}%, #fff 10%, transparent 11%), radial-gradient(circle at ${100 - shift}% ${100 - shift}%, #000 10%, transparent 11%)`,
        backgroundSize: "16px 16px",
        mixBlendMode: "overlay",
      }}
    />
  );
};
