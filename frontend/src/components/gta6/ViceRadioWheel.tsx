import { motion, useReducedMotion } from "framer-motion";
import { Pause, Play, Volume2, VolumeX } from "lucide-react";
import { useEffect, useRef, useState } from "react";

export interface RadioChannel {
  id: string;
  short: string;
  label: string;
  accent: "pink" | "cyan" | "gold";
}

const defaultChannels: RadioChannel[] = [
  { id: "off", short: "NATIVE", label: "IG Native Audio (No BGM)", accent: "gold" },
  { id: "phonk", short: "PHONK", label: "Vice Phonk FM", accent: "pink" },
  { id: "banter", short: "BANTR", label: "Banter 98.4", accent: "cyan" },
  { id: "chill", short: "CHILL", label: "Ocean Beach Chill", accent: "cyan" },
  { id: "luxury", short: "LUXRY", label: "Dark Luxury FM", accent: "gold" },
  { id: "founder", short: "FNDR", label: "Founder Beats", accent: "pink" },
  { id: "cinematic", short: "CINE", label: "Cinema Synth", accent: "gold" },
];

interface ViceRadioWheelProps {
  value: string;
  onChange: (id: string) => void;
  channels?: RadioChannel[];
}

interface MusicStation {
  mood?: string;
  display_name?: string;
  tracks?: Array<{
    id?: string;
    title?: string;
    artist?: string;
    preview_url?: string;
    duration?: number;
  }>;
}

const moodMap: Record<string, string> = {
  phonk: "phonk_clutch",
  banter: "comedy_banter",
  chill: "travel_upbeat",
  luxury: "dark_luxury",
  founder: "founder_dark_hiphop",
  cinematic: "cinematic_story",
};

export function ViceRadioWheel({ value, onChange, channels = defaultChannels }: ViceRadioWheelProps) {
  const reduceMotion = useReducedMotion();
  const activeChannel = channels.find((channel) => channel.id === value) ?? channels[0];
  const [stations, setStations] = useState<MusicStation[]>([]);
  const [nowPlaying, setNowPlaying] = useState("");
  const [playing, setPlaying] = useState(false);
  const [audioProgress, setAudioProgress] = useState(0);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  useEffect(() => {
    void fetch("/api/music/library")
      .then((response) => (response.ok ? response.json() : null))
      .then((payload) => {
        if (!payload) return;
        const list = Array.isArray(payload.stations) ? (payload.stations as MusicStation[]) : [];
        setStations(list);
      })
      .catch(() => setStations([]));
  }, []);

  useEffect(() => {
    const audio = new Audio();
    audioRef.current = audio;

    const onTime = () => {
      if (audio.duration && Number.isFinite(audio.duration)) {
        setAudioProgress(Math.min(100, (audio.currentTime / audio.duration) * 100));
      }
    };
    const onPlay = () => setPlaying(true);
    const onPause = () => setPlaying(false);
    const onEnd = () => {
      setPlaying(false);
      setAudioProgress(0);
    };

    audio.addEventListener("timeupdate", onTime);
    audio.addEventListener("play", onPlay);
    audio.addEventListener("pause", onPause);
    audio.addEventListener("ended", onEnd);

    return () => {
      audio.pause();
      audio.removeEventListener("timeupdate", onTime);
      audio.removeEventListener("play", onPlay);
      audio.removeEventListener("pause", onPause);
      audio.removeEventListener("ended", onEnd);
    };
  }, []);

  const resolveTrack = (channel: RadioChannel) => {
    const targetMood = moodMap[channel.id];
    const station =
      stations.find((item) => String(item.mood) === targetMood) ??
      stations.find((item) =>
        String(item.display_name || "")
          .toLowerCase()
          .includes(channel.label.toLowerCase().split(" ")[0])
      );
    const tracks = station?.tracks ?? [];
    return tracks[0];
  };

  const selectChannel = (channel: RadioChannel) => {
    onChange(channel.id);
    const audio = audioRef.current;
    if (!audio) return;

    if (channel.id === "off") {
      audio.pause();
      setNowPlaying("");
      setAudioProgress(0);
      return;
    }

    const track = resolveTrack(channel);
    const previewUrl = track?.preview_url;
    if (typeof previewUrl === "string" && previewUrl) {
      audio.src = previewUrl;
      setAudioProgress(0);
      void audio
        .play()
        .then(() => {
          setNowPlaying(String(track.title || channel.label));
        })
        .catch(() => {
          setNowPlaying(String(track.title || channel.label));
          setPlaying(false);
        });
    } else {
      audio.pause();
      setNowPlaying("");
      setAudioProgress(0);
    }
  };

  const togglePlay = () => {
    const audio = audioRef.current;
    if (!audio || activeChannel.id === "off") return;
    if (playing) {
      audio.pause();
      return;
    }
    if (!audio.src) {
      selectChannel(activeChannel);
      return;
    }
    void audio.play().catch(() => setPlaying(false));
  };

  return (
    <div className="rounded-xl border border-white/12 bg-black/30 p-3.5">
      <div className="flex items-center justify-between gap-2">
        <div>
          <p className="hud-tag text-amber">Vice Radio Dial</p>
          <p className="mt-0.5 text-xs font-medium text-white">{activeChannel.label}</p>
        </div>
        <button
          type="button"
          onClick={togglePlay}
          disabled={activeChannel.id === "off"}
          aria-label={playing ? "Pause station preview" : "Play station preview"}
          className="inline-flex h-8 cursor-pointer items-center gap-1.5 rounded-lg border border-amber/40 bg-amber/10 px-2.5 font-mono text-[10px] font-semibold text-amber transition-colors hover:bg-amber/20 disabled:cursor-not-allowed disabled:opacity-40"
        >
          {activeChannel.id === "off" ? (
            <>
              <VolumeX size={12} /> Muted
            </>
          ) : playing ? (
            <>
              <Pause size={12} /> Pause
            </>
          ) : (
            <>
              <Play size={12} /> Preview
            </>
          )}
        </button>
      </div>

      <div
        className="relative mx-auto mt-4 flex h-44 w-44 items-center justify-center rounded-full border border-amber/30 bg-[#140e1a] shadow-[inset_0_0_32px_rgba(255,184,0,0.08)]"
        role="radiogroup"
        aria-label="Vice Radio channels"
      >
        <div className="absolute inset-4 rounded-full border border-dashed border-white/10" />
        <div className="flex h-16 w-16 flex-col items-center justify-center rounded-full border border-amber/50 bg-amber/10 text-center">
          <Volume2 size={14} className="text-amber" />
          <span className="mt-0.5 font-mono text-[9px] font-bold tracking-wider text-amber">
            {activeChannel.short}
          </span>
        </div>

        {channels.map((channel, index) => {
          const angle = (index / Math.max(1, channels.length)) * Math.PI * 2 - Math.PI / 2;
          const radius = 43;
          const left = 50 + Math.cos(angle) * radius;
          const top = 50 + Math.sin(angle) * radius;
          const selected = channel.id === value;
          const color =
            channel.accent === "pink"
              ? "border-pink/70 text-pink"
              : channel.accent === "cyan"
                ? "border-cyan/70 text-cyan"
                : "border-gold/70 text-gold";

          return (
            <motion.button
              key={channel.id}
              type="button"
              role="radio"
              aria-checked={selected}
              aria-label={`Radio ${channel.label}`}
              title={channel.label}
              onClick={() => selectChannel(channel)}
              whileHover={reduceMotion ? undefined : { scale: 1.1 }}
              whileTap={reduceMotion ? undefined : { scale: 0.94 }}
              className={`absolute h-10 w-10 -translate-x-1/2 -translate-y-1/2 cursor-pointer rounded-full border bg-[#0e0a17] font-mono text-[8px] font-bold tracking-tight transition-opacity ${color} ${
                selected
                  ? "opacity-100 shadow-[0_0_16px_currentColor] ring-1 ring-white/30"
                  : "opacity-65 hover:opacity-100"
              }`}
              style={{ left: `${left}%`, top: `${top}%` }}
            >
              {channel.short}
            </motion.button>
          );
        })}
      </div>

      <div className="mt-3 space-y-1.5">
        <div className="flex items-center justify-between font-mono text-[10px]">
          <span className="truncate text-cyan">
            {activeChannel.id === "off"
              ? "Native IG audio (0% baked BGM)"
              : nowPlaying
                ? `Now playing: ${nowPlaying}`
                : stations.length
                  ? `${stations.length} stations loaded — click dial to audition`
                  : "Select station for edit audio bed"}
          </span>
          {playing && (
            <span className="ml-2 flex items-end gap-0.5" aria-hidden="true">
              {[0.5, 1, 0.7, 0.9].map((h, i) => (
                <span
                  key={i}
                  className="inline-block w-0.5 rounded-full bg-cyan"
                  style={{ height: `${Math.round(h * 11)}px` }}
                />
              ))}
            </span>
          )}
        </div>
        <div className="h-1 w-full overflow-hidden rounded-full bg-white/10">
          <div
            className="h-full origin-left bg-gradient-to-r from-amber via-pink to-cyan transition-transform duration-150"
            style={{ transform: `scaleX(${audioProgress / 100})` }}
          />
        </div>
      </div>
    </div>
  );
}
