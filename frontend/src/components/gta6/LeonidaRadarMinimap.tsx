import { motion } from "framer-motion";

export interface RadarContact {
  id: string;
  name: string;
  heat?: number;
  isLive?: boolean;
}

interface LeonidaRadarMinimapProps {
  contacts: RadarContact[];
  onSelect?: (id: string) => void;
}

export function LeonidaRadarMinimap({ contacts, onSelect }: LeonidaRadarMinimapProps) {
  return (
    <div className="relative min-h-40 overflow-hidden rounded-xl border border-cyan/20 bg-[#08151b] p-3" aria-label="Leonida radar minimap">
      <div className="pointer-events-none absolute inset-0 opacity-70 [background-image:linear-gradient(rgba(0,240,255,.08)_1px,transparent_1px),linear-gradient(90deg,rgba(0,240,255,.08)_1px,transparent_1px)] [background-size:22px_22px]" />
      <div className="pointer-events-none absolute left-1/2 top-1/2 h-36 w-36 -translate-x-1/2 -translate-y-1/2 rounded-full border border-cyan/25 shadow-[0_0_30px_rgba(0,240,255,.08)]" />
      <div className="pointer-events-none absolute left-1/2 top-1/2 h-24 w-24 -translate-x-1/2 -translate-y-1/2 rounded-full border border-cyan/20" />
      <motion.div
        className="pointer-events-none absolute left-1/2 top-1/2 h-1/2 w-px origin-bottom bg-gradient-to-t from-transparent via-cyan/60 to-transparent"
        animate={{ rotate: 360 }}
        transition={{ duration: 5, repeat: Infinity, ease: "linear" }}
      />
      <div className="relative z-10 flex items-center justify-between">
        <div>
          <p className="eyebrow text-cyan">Leonida / radar</p>
          <p className="mt-1 text-xs text-white">Live contact grid</p>
        </div>
        <span className="font-mono text-[10px] text-muted">{contacts.length ? `${contacts.length} contacts` : "no signal"}</span>
      </div>

      {contacts.length ? (
        contacts.slice(0, 12).map((contact, index) => {
          const angle = (index / Math.max(1, Math.min(contacts.length, 12))) * Math.PI * 2;
          const radius = 30 + (index % 3) * 11;
          const left = 50 + Math.cos(angle) * radius;
          const top = 58 + Math.sin(angle) * radius * 0.55;
          const hot = (contact.heat ?? 0) >= 3;
          return (
            <motion.button
              key={contact.id}
              type="button"
              onClick={() => onSelect?.(contact.id)}
              aria-label={`Focus ${contact.name}`}
              className="absolute z-20 -translate-x-1/2 -translate-y-1/2 rounded-full p-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-pink"
              style={{ left: `${left}%`, top: `${top}%` }}
              whileHover={{ scale: 1.18 }}
              whileTap={{ scale: 0.92 }}
            >
              <span className={`block h-2.5 w-2.5 rounded-full ${hot ? "bg-pink shadow-[0_0_12px_#ff2e93]" : "bg-cyan shadow-[0_0_10px_#00f0ff]"}`} />
            </motion.button>
          );
        })
      ) : (
        <div className="relative z-10 flex h-24 items-center justify-center text-center font-mono text-[10px] uppercase tracking-wider text-muted">
          Search and confirm a creator to seed the radar
        </div>
      )}
      <div className="absolute bottom-2 left-3 right-3 z-10 flex justify-between font-mono text-[9px] uppercase text-muted">
        <span>North / Vice City</span>
        <span className="text-cyan">Sweep active</span>
      </div>
    </div>
  );
}
