import { motion, useReducedMotion } from "framer-motion";
import { useState } from "react";

export interface RadarContact {
  id: string;
  name: string;
  heat?: number;
  isLive?: boolean;
}

interface LeonidaRadarMinimapProps {
  contacts: RadarContact[];
  selectedId?: string;
  onSelect?: (id: string) => void;
}

export function LeonidaRadarMinimap({ contacts, selectedId, onSelect }: LeonidaRadarMinimapProps) {
  const reduceMotion = useReducedMotion();
  const [hovered, setHovered] = useState<RadarContact | null>(null);
  const liveCount = contacts.filter((c) => c.isLive).length;

  return (
    <div
      className="relative flex min-h-[156px] flex-col justify-between overflow-hidden rounded-xl border border-cyan/25 bg-[#061318] p-3.5 shadow-[inset_0_0_28px_rgba(0,240,255,0.08)]"
      aria-label="Leonida radar minimap"
    >
      <div className="pointer-events-none absolute inset-0 opacity-65 [background-image:linear-gradient(rgba(0,240,255,.08)_1px,transparent_1px),linear-gradient(90deg,rgba(0,240,255,.08)_1px,transparent_1px)] [background-size:20px_20px]" />
      <div className="pointer-events-none absolute left-1/2 top-1/2 h-36 w-36 -translate-x-1/2 -translate-y-1/2 rounded-full border border-cyan/25 shadow-[0_0_28px_rgba(0,240,255,0.08)]" />
      <div className="pointer-events-none absolute left-1/2 top-1/2 h-24 w-24 -translate-x-1/2 -translate-y-1/2 rounded-full border border-cyan/20" />
      <div className="pointer-events-none absolute left-1/2 top-1/2 h-10 w-10 -translate-x-1/2 -translate-y-1/2 rounded-full border border-cyan/15" />
      {!reduceMotion && (
        <motion.div
          className="pointer-events-none absolute left-1/2 top-1/2 h-1/2 w-px origin-bottom bg-gradient-to-t from-transparent via-cyan/70 to-transparent"
          animate={{ rotate: 360 }}
          transition={{ duration: 4.5, repeat: Infinity, ease: "linear" }}
        />
      )}

      <div className="relative z-10 flex items-center justify-between gap-2">
        <div>
          <p className="hud-tag text-cyan">Leonida Radar</p>
          <p className="mt-0.5 text-xs font-semibold text-white">
            {hovered ? hovered.name : "Vice-Dale Sector Grid"}
          </p>
        </div>
        <span className="rounded-full border border-cyan/30 bg-cyan/10 px-2 py-0.5 font-mono text-[10px] text-cyan">
          {liveCount > 0 ? `${liveCount} ON AIR` : `${contacts.length} tracked`}
        </span>
      </div>

      {contacts.length > 0 ? (
        contacts.slice(0, 14).map((contact, index) => {
          const total = Math.max(1, Math.min(contacts.length, 14));
          const angle = (index / total) * Math.PI * 2 - Math.PI / 4;
          const radius = 24 + (index % 3) * 11;
          const left = 50 + Math.cos(angle) * radius;
          const top = 54 + Math.sin(angle) * radius * 0.56;
          const isHot = (contact.heat ?? 0) >= 50 || contact.isLive;
          const isSelected = selectedId === contact.id;

          return (
            <motion.button
              key={contact.id}
              type="button"
              onClick={() => onSelect?.(contact.id)}
              onMouseEnter={() => setHovered(contact)}
              onMouseLeave={() => setHovered(null)}
              onFocus={() => setHovered(contact)}
              onBlur={() => setHovered(null)}
              aria-label={`Focus ${contact.name}`}
              title={`${contact.name}${contact.isLive ? " (LIVE)" : ""}`}
              className="absolute z-20 -translate-x-1/2 -translate-y-1/2 cursor-pointer rounded-full p-2"
              style={{ left: `${left}%`, top: `${top}%` }}
              whileHover={reduceMotion ? undefined : { scale: 1.25 }}
              whileTap={reduceMotion ? undefined : { scale: 0.9 }}
            >
              <span
                className={`block h-2.5 w-2.5 rounded-full transition-transform ${
                  isSelected
                    ? "scale-125 bg-gold shadow-[0_0_14px_#ffe600] ring-2 ring-white"
                    : isHot
                      ? "bg-pink shadow-[0_0_12px_#ff2e93]"
                      : "bg-cyan/80 shadow-[0_0_8px_#00f0ff]"
                }`}
              />
            </motion.button>
          );
        })
      ) : (
        <div className="relative z-10 flex h-20 items-center justify-center text-center font-mono text-[10px] text-muted">
          Confirm a creator to populate the Leonida grid
        </div>
      )}

      <div className="relative z-10 flex items-center justify-between font-mono text-[10px] text-muted">
        <span>North / Vice Harbor</span>
        <span className="text-cyan">Click blip to lock</span>
      </div>
    </div>
  );
}
