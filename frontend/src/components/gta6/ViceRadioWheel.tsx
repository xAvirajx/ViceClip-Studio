import { motion } from "framer-motion";
import { useEffect, useRef, useState } from "react";

export interface RadioChannel {
  id: string;
  label: string;
  accent: "pink" | "cyan" | "gold";
}

const defaultChannels: RadioChannel[] = [
  { id: "off", label: "IG NATIVE AUDIO [NO BGM]", accent: "gold" },
  { id: "phonk", label: "VICE PHONK FM", accent: "pink" },
  { id: "banter", label: "BANTER 98.4", accent: "cyan" },
  { id: "chill", label: "OCEAN BEACH CHILL", accent: "cyan" },
  { id: "luxury", label: "DARK LUXURY FM", accent: "gold" },
  { id: "founder", label: "FOUNDER BEATS", accent: "pink" },
  { id: "cinematic", label: "CINEMA SYNTH", accent: "gold" },
];

interface ViceRadioWheelProps {
  value: string;
  onChange: (id: string) => void;
  channels?: RadioChannel[];
}

export function ViceRadioWheel({ value, onChange, channels = defaultChannels }: ViceRadioWheelProps) {
  const activeChannel = channels.find((channel) => channel.id === value) ?? channels[0];
  const [library, setLibrary] = useState<Record<string, unknown>[]>([]);
  const [nowPlaying, setNowPlaying] = useState("");
  const audioRef = useRef<HTMLAudioElement | null>(null);

  useEffect(() => {
    void fetch("/api/music/library")
      .then((response) => response.ok ? response.json() : null)
      .then((payload) => {
        if (!payload) return;
        const stations = Array.isArray(payload.stations) ? payload.stations as Record<string, unknown>[] : [];
        setLibrary(stations);
      })
      .catch(() => setLibrary([]));
  }, []);

  const preview = (channel: RadioChannel) => {
    if (channel.id === "off") {
      audioRef.current?.pause();
      setNowPlaying("");
      onChange(channel.id);
      return;
    }
    const moodMap: Record<string, string> = {
      phonk: "phonk_clutch",
      banter: "comedy_banter",
      chill: "travel_upbeat",
      luxury: "dark_luxury",
      founder: "founder_dark_hiphop",
      cinematic: "cinematic_story",
    };
    const station = library.find((item) => String(item.mood) === moodMap[channel.id])
      ?? library.find((item) => String(item.display_name).toLowerCase().includes(channel.label.toLowerCase().split(" ")[0]));
    const tracks = station && Array.isArray(station.tracks) ? station.tracks as Record<string, unknown>[] : [];
    const track = tracks[0];
    const previewUrl = track?.preview_url;
    onChange(channel.id);
    if (typeof previewUrl === "string" && previewUrl) {
      if (!audioRef.current) audioRef.current = new Audio();
      audioRef.current.src = previewUrl;
      void audioRef.current.play().then(() => setNowPlaying(String(track.title || channel.label))).catch(() => setNowPlaying(""));
    } else {
      setNowPlaying("");
    }
  };

  useEffect(() => () => audioRef.current?.pause(), []);

  return (
    <div className="rounded-xl border border-white/10 bg-black/20 p-3">
      <div className="flex items-center justify-between">
        <div>
          <p className="eyebrow text-gold">Vice Radio</p>
          <p className="mt-1 text-xs text-muted">Select the edit bed</p>
        </div>
        <span className="font-mono text-[10px] uppercase text-gold">{activeChannel?.label ?? "Standby"}</span>
      </div>
      <div className="relative mx-auto mt-3 flex h-32 w-32 items-center justify-center rounded-full border border-gold/30 bg-[#171016] shadow-[0_0_28px_rgba(255,184,0,.08)]" role="radiogroup" aria-label="Vice Radio channels">
        <div className="absolute inset-3 rounded-full border border-dashed border-white/10" />
        <div className="absolute h-10 w-10 rounded-full border border-gold/50 bg-gold/10 text-center font-mono text-[8px] uppercase text-gold">
          <span className="flex h-full items-center justify-center">radio</span>
        </div>
        {channels.map((channel, index) => {
          const angle = (index / Math.max(1, channels.length)) * Math.PI * 2 - Math.PI / 2;
          const radius = 48;
          const left = 50 + Math.cos(angle) * radius;
          const top = 50 + Math.sin(angle) * radius;
          const selected = channel.id === value;
          const color = channel.accent === "pink" ? "border-pink text-pink" : channel.accent === "cyan" ? "border-cyan text-cyan" : "border-gold text-gold";
          return (
            <motion.button
              key={channel.id}
              type="button"
              role="radio"
              aria-checked={selected}
              aria-label={`Radio ${channel.label}`}
              onClick={() => preview(channel)}
              whileHover={{ scale: 1.1 }}
              whileTap={{ scale: 0.95 }}
              className={`absolute h-9 w-9 -translate-x-1/2 -translate-y-1/2 rounded-full border bg-[#110d1b] font-mono text-[8px] uppercase outline-none transition focus-visible:ring-2 focus-visible:ring-white ${color} ${selected ? "shadow-[0_0_15px_currentColor]" : "opacity-60"}`}
              style={{ left: `${left}%`, top: `${top}%` }}
            >
              {channel.label}
            </motion.button>
          );
        })}
      </div>
      <p className="mt-3 min-h-4 text-center font-mono text-[9px] uppercase text-cyan">{nowPlaying ? `Now playing // ${nowPlaying}` : activeChannel.id === "off" ? "Native IG audio // No baked BGM" : library.length ? "Live library // Select station" : "Music library unavailable"}</p>
    </div>
  );
}
