import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { Check } from "lucide-react";
import { useEffect } from "react";
import { ShinyText } from "@/components/reactbits/ShinyText";

interface MissionPassedOverlayProps {
  open: boolean;
  title: string;
  detail?: string;
  onDismiss: () => void;
  sfxEnabled?: boolean;
}

export function MissionPassedOverlay({
  open,
  title,
  detail,
  onDismiss,
  sfxEnabled = localStorage.getItem("viceclip:hud-sfx") !== "off",
}: MissionPassedOverlayProps) {
  const reduceMotion = useReducedMotion();

  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onDismiss();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onDismiss]);

  useEffect(() => {
    if (!open || !sfxEnabled) return;
    try {
      const context = new AudioContext();
      const oscillator = context.createOscillator();
      const gain = context.createGain();
      oscillator.type = "triangle";
      oscillator.frequency.setValueAtTime(392, context.currentTime);
      oscillator.frequency.setValueAtTime(523.25, context.currentTime + 0.08);
      oscillator.frequency.setValueAtTime(659.25, context.currentTime + 0.16);
      gain.gain.setValueAtTime(0.0001, context.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.08, context.currentTime + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, context.currentTime + 0.38);
      oscillator.connect(gain);
      gain.connect(context.destination);
      oscillator.start();
      oscillator.stop(context.currentTime + 0.4);
      window.setTimeout(() => void context.close(), 450);
    } catch {
      // Optional Web Audio feedback must never break UI state.
    }
  }, [open, sfxEnabled]);

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          className="fixed inset-0 z-[95] flex items-center justify-center p-6"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          role="dialog"
          aria-modal="true"
          aria-labelledby="mission-passed-title"
        >
          <button
            type="button"
            aria-label="Dismiss mission status"
            onClick={onDismiss}
            className="absolute inset-0 cursor-default bg-black/55 backdrop-blur-sm"
          />
          <motion.div
            initial={reduceMotion ? false : { opacity: 0, scale: 0.92, y: 12 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={reduceMotion ? undefined : { opacity: 0, scale: 0.96, y: -8 }}
            transition={{ type: "spring", stiffness: 280, damping: 24 }}
            className="relative w-full max-w-sm overflow-hidden rounded-2xl border border-gold/60 bg-[#110d1b]/95 p-6 text-center shadow-[0_0_70px_rgba(255,230,0,0.22)] backdrop-blur-xl"
          >
            <div className="pointer-events-none absolute inset-x-0 top-0 h-1 bg-gradient-to-r from-pink via-gold to-cyan" />
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full border border-gold/70 bg-gold/15 text-gold shadow-[0_0_24px_rgba(255,230,0,0.28)]">
              <Check size={22} />
            </div>
            <p className="mt-3 font-display text-xs font-bold uppercase tracking-[0.28em] text-gold">
              <ShinyText text="MISSION PASSED" color="#ffe600" shineColor="#ffffff" speed={1.8} delay={0.8} />
            </p>
            <h2 id="mission-passed-title" className="mt-2 text-xl font-bold text-white">
              {title}
            </h2>
            {detail && <p className="mt-2 text-xs leading-relaxed text-muted">{detail}</p>}
            <button
              type="button"
              autoFocus
              onClick={onDismiss}
              className="mt-5 inline-flex cursor-pointer items-center justify-center rounded-lg border border-gold/45 bg-gold/12 px-4 py-2 text-xs font-semibold text-gold transition-colors hover:bg-gold/25"
            >
              Continue Ops
            </button>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
