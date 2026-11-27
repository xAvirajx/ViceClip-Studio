import { Clapperboard, Play, Scissors, Upload } from "lucide-react";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { MissionPassedOverlay } from "@/components/gta6/MissionPassedOverlay";
import { ViceRadioWheel } from "@/components/gta6/ViceRadioWheel";
import { SpotlightCard } from "@/components/reactbits/SpotlightCard";
import { Badge, Button, Card, Input, Progress, ScrollArea, Switch, Textarea } from "@/components/ui";
import { type AnyRecord, api, archetypes, CommandBanner, type EditJob, type Preset, rows, safeAction, ViewFrame } from "@/lib/studio";

const FALLBACK_PRESETS: Preset[] = [
  { id: "bold_hook", name: "Bold Hook", bgm_mood: "phonk", framing_ratio: "9:16", description: "High-impact hook banner & bold karaoke captions" },
  { id: "clean_creator", name: "Clean Creator", bgm_mood: "banter", framing_ratio: "9:16", description: "Clean modern creator framing & balanced audio" },
  { id: "podcast_clip", name: "Podcast Clip", bgm_mood: "chill", framing_ratio: "9:16", description: "Speaker-focused crop with crisp voice clarity" },
  { id: "cinematic_trailer", name: "Cinematic Trailer", bgm_mood: "cinematic", framing_ratio: "9:16", description: "Widescreen letterbox & dramatic bass risers" },
  { id: "vlog_story", name: "Vlog Story", bgm_mood: "chill", framing_ratio: "9:16", description: "Warm travel/vlog grade & smooth pacing" },
  { id: "luxury_minimal", name: "Luxury Minimal", bgm_mood: "luxury", framing_ratio: "9:16", description: "Dark high-contrast grade & minimal gold type" },
  { id: "documentary_explainer", name: "Documentary Explainer", bgm_mood: "cinematic", framing_ratio: "9:16", description: "Vox-style cutouts & structured chapter beats" },
  { id: "tech_saas", name: "Tech & Founder", bgm_mood: "founder", framing_ratio: "9:16", description: "Sharp neon accents & fast punch-in cuts" },
  { id: "data_story", name: "Data Story", bgm_mood: "founder", framing_ratio: "9:16", description: "Animated callouts & metric highlights" },
  { id: "kinetic_type", name: "Kinetic Type", bgm_mood: "phonk", framing_ratio: "9:16", description: "Dynamic word-locked kinetic typography" },
  { id: "brand_story", name: "Brand Story", bgm_mood: "luxury", framing_ratio: "9:16", description: "Signature brand palette & smooth transitions" },
  { id: "meme_comedy", name: "Meme Chaos", bgm_mood: "banter", framing_ratio: "9:16", description: "Fast zoom hits, SFX pops & banter cuts" },
  { id: "minimal_editorial", name: "Minimal Editorial", bgm_mood: "chill", framing_ratio: "9:16", description: "Clean editorial serif & airy whitespace" },
  { id: "breaking_news", name: "Breaking Alert", bgm_mood: "cinematic", framing_ratio: "9:16", description: "Urgent ticker overlay & punch-in framing" },
  { id: "split_debate", name: "Split Debate", bgm_mood: "banter", framing_ratio: "9:16", description: "Dual-zone 40/60 split with synced captions" },
  { id: "your_brand", name: "Your Brand Kit", bgm_mood: "phonk", framing_ratio: "9:16", description: "Custom workspace brand kit configuration" },
];

export function CuttingView({
  initialSourceUrl = "",
}: {
  initialSourceUrl?: string;
}) {
  const [url, setUrl] = useState(initialSourceUrl);
  const [presets, setPresets] = useState<Preset[]>(FALLBACK_PRESETS);
  const [preset, setPreset] = useState(() => localStorage.getItem("viceclip:selected-preset") || "bold_hook");
  const [progress, setProgress] = useState(0);
  const [subtitle, setSubtitle] = useState("");
  const [ratio, setRatio] = useState("Auto");
  const [bgm, setBgm] = useState(true);
  const [sfx, setSfx] = useState(true);
  const [musicChannel, setMusicChannel] = useState(() => localStorage.getItem("viceclip:radio") || "phonk");
  const [jobId, setJobId] = useState("");
  const [clipId, setClipId] = useState("");
  const [previewUrl, setPreviewUrl] = useState("");
  const [selectedArchetype, setSelectedArchetype] = useState("auto-director");
  const [missionOpen, setMissionOpen] = useState(false);

  useEffect(() => {
    if (initialSourceUrl) setUrl(initialSourceUrl);
  }, [initialSourceUrl]);

  useEffect(() => {
    const handler = (event: Event) => {
      const style = (event as CustomEvent<AnyRecord>).detail;
      if (style?.recommended_preset) {
        const next = String(style.recommended_preset);
        setPreset(next);
        localStorage.setItem("viceclip:selected-preset", next);
      }
    };
    window.addEventListener("viceclip:apply-style", handler);
    void fetch("/api/presets")
      .then((res) => (res.ok ? res.json() : null))
      .then((value) => {
        if (!value) return;
        const list = rows(value) as Preset[];
        if (list.length > 0) {
          setPresets(list);
          if (!localStorage.getItem("viceclip:selected-preset") && list[0]?.id) {
            setPreset(String(list[0].id));
          }
        }
      })
      .catch(() => {
        // Keep canonical 16-preset catalog if backend presets endpoint is unavailable.
      });
    return () => window.removeEventListener("viceclip:apply-style", handler);
  }, []);

  useEffect(() => {
    if (!jobId) return;
    const timer = window.setInterval(
      () =>
        void safeAction(async () => {
          const value = await api("/api/jobs");
          const jobs = rows(value, ["jobs"]);
          const job = jobs.find((item) => String(item.id || item.job_id || "") === jobId) as
            | EditJob
            | undefined;
          if (!job) return;
          if (typeof job.progress === "number") setProgress(job.progress);
          const output = job.output_video_url || job.rendered_video_url || job.video_url;
          if (output) setPreviewUrl(output);
          if (job.subtitle || job.subtitles) setSubtitle(job.subtitle || job.subtitles || "");
          if (job.status === "completed" || job.progress === 100) {
            window.clearInterval(timer);
            setMissionOpen(true);
          }
        }),
      4000
    );
    return () => window.clearInterval(timer);
  }, [jobId]);

  const start = () =>
    void safeAction(async () => {
      if (!url.trim()) {
        toast.error("Paste a YouTube URL or choose a local video.");
        return;
      }
      if (!preset) {
        toast.error("Select an editing preset.");
        return;
      }
      setProgress(10);
      setPreviewUrl("");
      const result = await api("/api/cutting_room/start", {
        method: "POST",
        body: JSON.stringify({
          url: url.trim(),
          preset,
          aspect_ratio: ratio,
          bgm,
          sfx,
          archetype: selectedArchetype,
        }),
      });
      const payload = (result as AnyRecord) || {};
      setJobId(String(payload.job_id || ""));
      setClipId(String(payload.clip_id || ""));
      setProgress(Number(payload.progress || 25));
      toast.success("Cutting room job started");
    }, "Cutting room could not start");

  const render = () =>
    void safeAction(async () => {
      if (!subtitle.trim()) {
        toast.error("Enter subtitle text before re-rendering.");
        return;
      }
      await api("/api/cutting_room/render", {
        method: "POST",
        body: JSON.stringify({ clip_id: clipId || undefined, subtitle: subtitle.trim() }),
      });
      toast.success("Re-render queued");
    }, "Re-render failed");

  const selectMusic = (channel: string) => {
    setMusicChannel(channel);
    localStorage.setItem("viceclip:radio", channel);
    setBgm(channel !== "off");
  };

  const visiblePresets = presets.slice(0, 16);
  const stages = [
    "Hook Teaser",
    "Dead-Air Cut",
    "Smart Ratio",
    "Aligned Captions",
    "FX & Audio Mix",
    "Thumbnail",
  ];

  return (
    <ViewFrame
      title="Live viral editor & Remotion bay"
      action={
        <Button onClick={start}>
          <Clapperboard size={14} /> Start Edit
        </Button>
      }
    >
      <CommandBanner view="cutting" />

      <ScrollArea className="min-h-0 flex-1 pr-1">
        <div className="grid grid-cols-1 gap-4 pb-6 lg:grid-cols-[1.08fr_1fr]">
          <Card className="space-y-4 p-4.5">
            <div>
              <p className="hud-tag mb-1.5 text-cyan">Source / YouTube URL or Local MP4</p>
              <div className="flex gap-2">
                <Input
                  value={url}
                  onChange={(event) => setUrl(event.target.value)}
                  aria-label="Source YouTube URL or local MP4 path"
                  placeholder="Paste a YouTube URL or captured clip path..."
                />
                <label className="cursor-pointer">
                  <input
                    type="file"
                    accept=".mp4,video/mp4"
                    className="hidden"
                    onChange={(event) => {
                      const file = event.target.files?.[0];
                      if (file) {
                        setUrl(file.name);
                        toast.success(`Local source selected: ${file.name}`);
                      }
                    }}
                  />
                  <span
                    className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-white/15 bg-black/30 text-muted transition-colors hover:border-cyan hover:text-cyan"
                    aria-label="Upload local video"
                  >
                    <Upload size={14} />
                  </span>
                </label>
              </div>
            </div>

            <div>
              <div className="mb-1.5 flex items-center justify-between">
                <p className="hud-tag text-amber">Auto Director / Viral Archetypes</p>
                <Badge tone="gold">{selectedArchetype}</Badge>
              </div>
              <div className="grid grid-cols-2 gap-1.5 sm:grid-cols-3">
                {archetypes.map((archetype) => {
                  const active = selectedArchetype === archetype.id;
                  return (
                    <button
                      key={archetype.id}
                      type="button"
                      title={archetype.hint}
                      onClick={() => setSelectedArchetype(archetype.id)}
                      aria-pressed={active}
                      className={`cursor-pointer rounded-lg border px-2.5 py-2 text-left transition-colors ${
                        active
                          ? "border-gold/70 bg-gold/12 text-gold"
                          : "border-white/10 bg-black/25 text-muted hover:border-cyan/50 hover:text-white"
                      }`}
                    >
                      <span className="block truncate font-mono text-[10px] font-bold">{archetype.label}</span>
                      <span className="mt-0.5 block truncate text-[10px] opacity-80">{archetype.hint}</span>
                    </button>
                  );
                })}
              </div>
            </div>

            <div>
              <div className="mb-1.5 flex items-center justify-between">
                <p className="hud-tag text-[var(--vice-accent)]">16 Editing Style Presets</p>
                <span className="font-mono text-[10px] text-muted">
                  {presets.length ? `${visiblePresets.length}/16 live` : "Loading presets"}
                </span>
              </div>
              <div className="grid grid-cols-2 gap-1.5">
                {Array.from({ length: 16 }, (_, index) => {
                  const item = visiblePresets[index];
                  const id = item ? String(item.id || item.name || index) : "";
                  const label = item
                    ? String(item.name || item.title || `Preset ${index + 1}`)
                    : `Preset ${String(index + 1).padStart(2, "0")}`;
                  const active = Boolean(item && preset === id);
                  return (
                    <button
                      key={id || index}
                      type="button"
                      title={item ? String(item.description || item.caption_style || label) : "Waiting for preset API"}
                      disabled={!item}
                      aria-pressed={active}
                      onClick={() => {
                        if (!item) return;
                        setPreset(id);
                        localStorage.setItem("viceclip:selected-preset", id);
                      }}
                      className={`min-w-0 cursor-pointer rounded-lg border px-2.5 py-2 text-left transition-colors ${
                        active
                          ? "border-[var(--vice-accent)] bg-[var(--vice-accent)]/15 text-white shadow-[0_0_14px_rgba(var(--vice-accent-rgb),0.2)]"
                          : item
                            ? "border-white/10 bg-black/25 text-muted hover:border-cyan/50 hover:text-white"
                            : "cursor-not-allowed border-white/5 text-muted/45"
                      }`}
                    >
                      <span className="block truncate text-[11px] font-semibold">{label}</span>
                      {item?.bgm_mood && (
                        <span className="mt-0.5 block truncate font-mono text-[9px] text-cyan/80">
                          {String(item.bgm_mood)} {item.framing_ratio ? `// ${String(item.framing_ratio)}` : ""}
                        </span>
                      )}
                    </button>
                  );
                })}
              </div>
            </div>

            <div>
              <p className="hud-tag mb-1.5">Aspect Ratio</p>
              <div className="flex flex-wrap gap-1.5">
                {["Auto", "9:16 Face", "9:16 Split", "4:3 Framed", "1:1 Framed"].map((item) => (
                  <Button
                    key={item}
                    variant={ratio === item ? "default" : "outline"}
                    className="px-2.5 py-1.5 text-[11px]"
                    onClick={() => setRatio(item)}
                  >
                    {item}
                  </Button>
                ))}
              </div>
            </div>

            <div className="flex items-center gap-6 rounded-lg border border-white/10 bg-black/20 px-3.5 py-2.5">
              <label className="flex items-center gap-2.5 text-xs text-white">
                <Switch checked={bgm} ariaLabel="Enable background music" onCheckedChange={setBgm} /> BGM Bed
              </label>
              <label className="flex items-center gap-2.5 text-xs text-white">
                <Switch checked={sfx} ariaLabel="Enable sound effects" onCheckedChange={setSfx} /> Semantic SFX
              </label>
            </div>
          </Card>

          <div className="space-y-4">
            <SpotlightCard spotlightColor="#00f0ff" className="p-4.5">
              <div className="mb-2 flex items-center justify-between">
                <p className="hud-tag text-cyan">6-Stage Render Pipeline</p>
                <span className="font-mono text-xs font-bold text-cyan">{progress}%</span>
              </div>
              <Progress value={progress} />
              <div className="mt-3 grid grid-cols-3 gap-2">
                {stages.map((stage, index) => {
                  const done = progress >= (index + 1) * 16;
                  return (
                    <div
                      key={stage}
                      className={`rounded-lg border px-2.5 py-2 font-mono text-[10px] ${
                        done
                          ? "border-cyan/60 bg-cyan/10 text-cyan"
                          : "border-white/10 bg-black/25 text-muted"
                      }`}
                    >
                      {String(index + 1).padStart(2, "0")} // {stage}
                    </div>
                  );
                })}
              </div>
            </SpotlightCard>

            <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
              <ViceRadioWheel value={musicChannel} onChange={selectMusic} />

              <Card className="flex flex-col justify-between p-4">
                <div className="mb-2 flex items-center justify-between">
                  <p className="hud-tag text-[var(--vice-accent)]">9:16 Master Preview</p>
                  {clipId && <Badge tone="pink">{clipId}</Badge>}
                </div>
                <div className="mx-auto flex aspect-[9/16] max-h-[248px] w-full max-w-[144px] flex-col items-center justify-center overflow-hidden rounded-xl border border-white/15 bg-black/60 shadow-[0_14px_40px_rgba(0,0,0,0.5)]">
                  {previewUrl ? (
                    <video controls className="h-full w-full object-contain" src={previewUrl} />
                  ) : (
                    <div className="flex flex-col items-center px-3 text-center">
                      <Play size={22} className="text-muted/45" />
                      <span className="mt-2 text-[11px] font-medium text-muted">9:16 Stage</span>
                      <span className="mt-0.5 font-mono text-[9px] text-muted/70">Render pending</span>
                    </div>
                  )}
                </div>
              </Card>
            </div>

            <Card className="p-4">
              <p className="hud-tag mb-1.5">Word-Locked Hinglish Subtitles</p>
              <div className="flex flex-col gap-2.5 sm:flex-row">
                <Textarea
                  value={subtitle}
                  onChange={(event) => setSubtitle(event.target.value)}
                  aria-label="Edit word-locked subtitle text"
                  placeholder="Edit word-locked subtitle text..."
                  className="min-h-16 flex-1"
                />
                <Button variant="outline" className="shrink-0 self-end" onClick={render}>
                  <Scissors size={14} /> Save &amp; Re-Render
                </Button>
              </div>
            </Card>
          </div>
        </div>
      </ScrollArea>

      <MissionPassedOverlay
        open={missionOpen}
        title="Cutting Room Render Complete"
        detail="Your vertical cut is ready for review in the Preview bay and Video Garage."
        onDismiss={() => setMissionOpen(false)}
      />
    </ViewFrame>
  );
}
