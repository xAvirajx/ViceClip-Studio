import { motion, useReducedMotion } from "framer-motion";

interface WantedHeatStarsProps {
  value?: number;
  max?: number;
  label?: string;
  size?: "sm" | "md";
  onChange?: (value: number) => void;
  live?: boolean;
  heatScale?: "score" | "stars";
}

export function WantedHeatStars({
  value = 0,
  max = 5,
  label = "Wanted heat",
  size = "md",
  onChange,
  live = false,
  heatScale,
}: WantedHeatStarsProps) {
  const reduceMotion = useReducedMotion();
  const safeMax = Math.max(1, Math.min(7, Math.floor(max)));
  const detectedHeatScale = heatScale ?? (value > safeMax ? "score" : "stars");
  const rawValue =
    detectedHeatScale === "score"
      ? Math.round(Math.max(0, Math.min(100, value)) / 20)
      : Math.round(value);
  const safeValue = Math.max(0, Math.min(safeMax, rawValue));
  const starClass = size === "sm" ? "text-base" : "text-2xl";
  const wantedPulse = live && detectedHeatScale === "score" && value >= 85;

  return (
    <div
      className={`inline-flex items-center gap-2 px-1.5 py-0.5 ${wantedPulse ? "wanted-pulse" : ""}`}
      aria-label={`${label}: ${safeValue} of ${safeMax}`}
    >
      <span className="sr-only">{label}</span>
      <div
        className="flex items-center gap-0.5"
        role={onChange ? "radiogroup" : "img"}
        aria-label={`${safeValue} of ${safeMax} stars`}
      >
        {Array.from({ length: safeMax }, (_, index) => {
          const star = index + 1;
          const active = star <= safeValue;
          const starContent = (
            <motion.span
              key={star}
              initial={false}
              animate={active && !reduceMotion ? { scale: [1, 1.15, 1] } : { scale: 1 }}
              transition={{ duration: 0.25, delay: index * 0.03 }}
              className={`${starClass} leading-none ${active ? "star on" : "star"}`}
              aria-hidden="true"
            >
              ★
            </motion.span>
          );

          if (!onChange) return starContent;

          return (
            <button
              key={star}
              type="button"
              role="radio"
              aria-checked={star === safeValue}
              aria-label={`${label} ${star} of ${safeMax}`}
              onClick={() => onChange(star)}
              className="cursor-pointer rounded-sm outline-none"
            >
              {starContent}
            </button>
          );
        })}
      </div>
      <span className="font-mono text-[10px] font-medium text-muted">
        {safeValue}/{safeMax}
      </span>
    </div>
  );
}
