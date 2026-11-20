import { AnimatePresence, motion } from "framer-motion";
import { useEffect } from "react";

export interface Operative {
  id: string;
  name: string;
  status?: string;
  active?: boolean;
}

interface OperativeSwitcherProps {
  mode: "lucia" | "jason";
  onModeChange: (mode: "lucia" | "jason") => void;
  operatives: Operative[];
  selectedId?: string;
  onSelect: (id: string) => void;
}

export function OperativeSwitcher({
  mode,
  onModeChange,
  operatives,
  selectedId,
  onSelect,
}: OperativeSwitcherProps) {
  const selected = operatives.find((operative) => operative.id === selectedId) ?? operatives[0];

  useEffect(() => {
    document.documentElement.style.setProperty("--vice-accent", mode === "lucia" ? "#ff2e93" : "#00f0ff");
    document.documentElement.style.setProperty("--vice-accent-secondary", mode === "lucia" ? "#ffb800" : "#ff6b35");
  }, [mode]);

  return (
    <div className="rounded-xl border border-white/10 bg-black/20 p-3" aria-label="Dual-protagonist operative switcher">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="eyebrow">Leonida / Dual operative</p>
          <p className="mt-1 text-xs text-muted">{mode === "lucia" ? "Lucia: surveillance, viral hooks, Editing Brain" : "Jason: 24/7 employee, ADB and PhoneBox"}</p>
        </div>
        <div className="grid grid-cols-2 rounded-lg border border-line bg-black/30 p-1" role="tablist" aria-label="Operative mode">
          {([
            { id: "lucia" as const, label: "Lucia", image: "/assets/gta6/lucia-avatar.jpg" },
            { id: "jason" as const, label: "Jason", image: "/assets/gta6/jason-avatar.jpg" },
          ]).map((nextMode) => (
            <button
              key={nextMode.id}
              type="button"
              role="tab"
              aria-selected={mode === nextMode.id}
              onClick={() => onModeChange(nextMode.id)}
              className={`rounded-md px-3 py-2 font-mono text-[10px] uppercase tracking-wider transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan ${
                mode === nextMode.id ? "border border-[var(--vice-accent)]/40 bg-[var(--vice-accent)]/10 text-[var(--vice-accent)]" : "text-muted hover:text-white"
              }`}
            >
              <span className="flex items-center gap-2"><img src={nextMode.image} alt="" className="h-7 w-7 rounded-full object-cover ring-1 ring-white/20" />{nextMode.label}</span>
            </button>
          ))}
        </div>
      </div>

      <AnimatePresence mode="wait" initial={false}>
        <motion.div
          key={mode}
          initial={{ opacity: 0, y: 4 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -4 }}
          transition={{ duration: 0.18 }}
          className="mt-3"
        >
          {operatives.length ? (
            <div className="flex flex-wrap gap-2">
              {operatives.map((operative) => (
                <button
                  key={operative.id}
                  type="button"
                  onClick={() => onSelect(operative.id)}
                  aria-pressed={selected?.id === operative.id}
                  className={`flex min-w-32 flex-1 items-center gap-2 rounded-lg border px-3 py-2 text-left transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan ${
                    selected?.id === operative.id
                      ? "border-cyan/60 bg-cyan/10 text-cyan"
                      : "border-white/10 bg-white/[0.02] text-muted hover:border-pink/50 hover:text-white"
                  }`}
                >
                  <span className={`h-1.5 w-1.5 rounded-full ${operative.active ? "bg-green shadow-[0_0_8px_#36e39b]" : "bg-muted"}`} />
                  <span className="min-w-0 flex-1 truncate text-xs">{operative.name}</span>
                  <span className="font-mono text-[9px] uppercase">{operative.status ?? "idle"}</span>
                </button>
              ))}
            </div>
          ) : (
            <div className="rounded-lg border border-dashed border-white/10 px-3 py-4 text-xs text-muted">
              {mode === "jason" ? "Jason: Android relay and 24/7 employee telemetry are standing by." : "Lucia: editing and creator surveillance telemetry are standing by."}
            </div>
          )}
        </motion.div>
      </AnimatePresence>

      <div className="mt-3 flex items-center justify-between border-t border-white/10 pt-2 font-mono text-[9px] uppercase tracking-wider text-muted">
        <span>{mode === "jason" ? "Jason / Android relay" : "Lucia / Editing desk"}</span>
        <span>{selected ? `Focused: ${selected.name}` : "No operative selected"}</span>
      </div>
    </div>
  );
}
