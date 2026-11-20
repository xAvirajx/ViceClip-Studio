import { AnimatePresence, motion } from "framer-motion";
import { Check } from "lucide-react";
import { useEffect } from "react";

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
      // Audio feedback is optional and must not affect the HUD.
    }
  }, [open, sfxEnabled]);
  return (
    <AnimatePresence>
      {open && (
        <motion.div
          className="pointer-events-none fixed inset-0 z-[70] flex items-center justify-center p-6"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          role="status"
          aria-live="polite"
        >
          <motion.button
            type="button"
            aria-label="Dismiss mission status"
            onClick={onDismiss}
            className="pointer-events-auto absolute inset-0 cursor-default bg-black/35"
          />
          <motion.div
            initial={{ opacity: 0, scale: 0.92, y: 12 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.96, y: -8 }}
            transition={{ type: "spring", stiffness: 280, damping: 22 }}
            className="pointer-events-auto relative w-full max-w-sm rounded-2xl border border-gold/60 bg-[#110d1b]/95 p-5 text-center shadow-[0_0_60px_rgba(255,184,0,.22)] backdrop-blur-xl"
          >
            <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-full border border-gold bg-gold/15 text-gold">
              <Check size={22} />
            </div>
            <p className="mt-3 font-mono text-[10px] uppercase tracking-[.3em] text-gold">Mission passed</p>
            <h2 className="mt-2 text-xl font-bold text-white">{title}</h2>
            {detail && <p className="mt-2 text-xs text-muted">{detail}</p>}
            <button type="button" onClick={onDismiss} className="mt-4 rounded-lg border border-white/15 px-3 py-2 text-xs text-muted transition hover:border-gold/60 hover:text-gold focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan">
              Continue
            </button>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
