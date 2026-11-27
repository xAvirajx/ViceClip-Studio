import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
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
  compact?: boolean;
}

export function applyOperativeTheme(mode: "lucia" | "jason") {
  const root = document.documentElement;
  root.setAttribute("data-operative", mode);
  if (mode === "lucia") {
    root.style.setProperty("--vice-accent", "#ff2e93");
    root.style.setProperty("--vice-accent-rgb", "255, 46, 147");
    root.style.setProperty("--vice-accent-border", "#ff2e93");
    root.style.setProperty("--vice-accent-secondary", "#ffe600");
    root.style.setProperty("--vice-accent-glow", "rgba(255, 46, 147, 0.28)");
  } else {
    root.style.setProperty("--vice-accent", "#129EB3");
    root.style.setProperty("--vice-accent-rgb", "14, 143, 163");
    root.style.setProperty("--vice-accent-border", "#22B8CF");
    root.style.setProperty("--vice-accent-secondary", "#ff6b35");
    root.style.setProperty("--vice-accent-glow", "rgba(14, 143, 163, 0.22)");
  }
}

export function OperativeSwitcher({
  mode,
  onModeChange,
  operatives,
  selectedId,
  onSelect,
  compact = false,
}: OperativeSwitcherProps) {
  const reduceMotion = useReducedMotion();
  const selected = operatives.find((operative) => operative.id === selectedId) ?? operatives[0];

  useEffect(() => {
    applyOperativeTheme(mode);
  }, [mode]);

  if (compact) {
    return (
      <div
        className="inline-grid grid-cols-2 rounded-lg border border-white/12 bg-black/40 p-0.5"
        role="tablist"
        aria-label="Quick operative theme switcher"
      >
        {([
          { id: "lucia" as const, label: "Lucia", image: "/assets/gta6/lucia-avatar.jpg" },
          { id: "jason" as const, label: "Jason", image: "/assets/gta6/jason-avatar.jpg" },
        ]).map((nextMode) => {
          const active = mode === nextMode.id;
          return (
            <button
              key={nextMode.id}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => onModeChange(nextMode.id)}
              className={`flex cursor-pointer items-center gap-1.5 rounded-md px-2.5 py-1 font-mono text-[10px] font-semibold tracking-wider transition-colors ${
                active
                  ? "bg-[var(--vice-accent)]/20 text-[var(--vice-accent)] ring-1 ring-[var(--vice-accent)]/50"
                  : "text-muted hover:text-white"
              }`}
            >
              <img src={nextMode.image} alt="" className="h-4 w-4 rounded-full object-cover ring-1 ring-white/25" />
              <span>{nextMode.label}</span>
            </button>
          );
        })}
      </div>
    );
  }

  return (
    <div
      className="rounded-xl border border-white/10 bg-black/25 p-3.5"
      aria-label="Dual-protagonist operative switcher"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="hud-tag text-[var(--vice-accent)]">Leonida / Dual Operative</p>
          <p className="mt-1 text-xs text-muted">
            {mode === "lucia"
              ? "Lucia: surveillance, viral hooks, Editing Brain"
              : "Jason: 24/7 employee, ADB relay & PhoneBox"}
          </p>
        </div>
        <div
          className="grid grid-cols-2 gap-1 rounded-lg border border-white/12 bg-black/40 p-1"
          role="tablist"
          aria-label="Operative mode"
        >
          {([
            { id: "lucia" as const, label: "Lucia", image: "/assets/gta6/lucia-avatar.jpg" },
            { id: "jason" as const, label: "Jason", image: "/assets/gta6/jason-avatar.jpg" },
          ]).map((nextMode) => {
            const active = mode === nextMode.id;
            return (
              <button
                key={nextMode.id}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => onModeChange(nextMode.id)}
                className={`cursor-pointer rounded-md px-3 py-1.5 font-mono text-[10px] font-semibold uppercase tracking-wider transition-colors ${
                  active
                    ? "border border-[var(--vice-accent)]/50 bg-[var(--vice-accent)]/15 text-[var(--vice-accent)] shadow-[0_0_14px_rgba(var(--vice-accent-rgb),0.2)]"
                    : "border border-transparent text-muted hover:text-white"
                }`}
              >
                <span className="flex items-center gap-2">
                  <img
                    src={nextMode.image}
                    alt=""
                    className="h-6 w-6 rounded-full object-cover ring-1 ring-white/25"
                  />
                  {nextMode.label}
                </span>
              </button>
            );
          })}
        </div>
      </div>

      <AnimatePresence mode="wait" initial={false}>
        <motion.div
          key={mode}
          initial={reduceMotion ? false : { opacity: 0, y: 4 }}
          animate={{ opacity: 1, y: 0 }}
          exit={reduceMotion ? undefined : { opacity: 0, y: -4 }}
          transition={{ duration: reduceMotion ? 0 : 0.16 }}
          className="mt-3"
        >
          {operatives.length ? (
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
              {operatives.map((operative) => {
                const isSelected = selected?.id === operative.id;
                return (
                  <button
                    key={operative.id}
                    type="button"
                    onClick={() => onSelect(operative.id)}
                    aria-pressed={isSelected}
                    className={`flex cursor-pointer items-center gap-2 rounded-lg border px-2.5 py-2 text-left transition-colors ${
                      isSelected
                        ? "border-[var(--vice-accent)]/60 bg-[var(--vice-accent)]/12 text-white"
                        : "border-white/10 bg-white/[0.02] text-muted hover:border-white/25 hover:text-white"
                    }`}
                  >
                    <span
                      className={`h-2 w-2 shrink-0 rounded-full ${
                        operative.active ? "bg-green shadow-[0_0_8px_#36e39b]" : "bg-muted/60"
                      }`}
                    />
                    <span className="min-w-0 flex-1 truncate text-xs font-medium">{operative.name}</span>
                    <span className="font-mono text-[9px] uppercase opacity-75">
                      {operative.status ?? "idle"}
                    </span>
                  </button>
                );
              })}
            </div>
          ) : (
            <div className="rounded-lg border border-dashed border-white/10 px-3 py-4 text-xs text-muted">
              {mode === "jason"
                ? "Jason: Android relay and 24/7 employee telemetry standing by."
                : "Lucia: editing and creator surveillance telemetry standing by."}
            </div>
          )}
        </motion.div>
      </AnimatePresence>

      <div className="mt-3 flex items-center justify-between border-t border-white/10 pt-2 font-mono text-[10px] text-muted">
        <span>{mode === "jason" ? "Jason // Android Relay" : "Lucia // Editing Desk"}</span>
        <span className="text-white/80">
          {selected ? `Focused: ${selected.name}` : "Select operative"}
        </span>
      </div>
    </div>
  );
}
