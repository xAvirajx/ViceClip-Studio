import { AlertTriangle, Camera, Link2, Loader2, Scissors, Sparkles, Trash2, Upload, Video } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { CountUp } from "@/components/reactbits/CountUp";
import { SpotlightCard } from "@/components/reactbits/SpotlightCard";
import { Badge, Button, Card, Input, ScrollArea, Switch, Textarea } from "@/components/ui";
import { type AnyRecord, api, archetypes, CommandBanner, Empty, rows, safeAction, ViewFrame } from "@/lib/studio";

export function TrendyView({
  openSocial,
}: {
  openSocial?: (platform: "youtube" | "instagram") => void;
}) {
  const [url, setUrl] = useState("");
  const [styles, setStyles] = useState<AnyRecord[]>([]);
  const [bulkUrls, setBulkUrls] = useState("");
  const [tags, setTags] = useState<string[]>([]);
  const [direction, setDirection] = useState("");
  const [selectedArchetype, setSelectedArchetype] = useState("");
  const [brain, setBrain] = useState<AnyRecord>({});
  const [fedItems, setFedItems] = useState<AnyRecord[]>([]);
  const [autoBrain, setAutoBrain] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [analysisError, setAnalysisError] = useState("");
  const [requiresIgLogin, setRequiresIgLogin] = useState(false);

  const styleTags = ["Phonk", "Meme Chaos", "GTA 6", "Fast Cuts", "Hype Hooks", "Zoom Hits", "Clean Subtitles"];

  const loadStyles = useCallback(async () => {
    try {
      const res = await fetch("/api/style_ref/list");
      if (!res.ok) return;
      const value = (await res.json()) as AnyRecord;
      setStyles(rows(value));
    } catch {
      // Keep current styles state if style_ref/list is unavailable.
    }
  }, []);

  const loadBrain = useCallback(async () => {
    await safeAction(async () => {
      const value = (await api("/api/brain/summary")) as AnyRecord;
      setBrain(value || {});
      setFedItems(rows(value, ["items", "reels", "references"]));
      setAutoBrain(value?.auto_apply === true || value?.enabled === true);
    }, "Editing Brain telemetry unavailable");
  }, []);

  useEffect(() => {
    void safeAction(loadStyles);
    void loadBrain();
  }, [loadStyles, loadBrain]);

  const analyze = async () => {
    if (!url.trim()) {
      toast.error("Paste a Reel, Shorts, or TikTok URL.");
      return;
    }
    if (analyzing) return;
    setAnalyzing(true);
    setAnalysisError("");
    setRequiresIgLogin(false);

    try {
      const result = (await api("/api/style_ref/analyze_link", {
        method: "POST",
        body: JSON.stringify({ url: url.trim() }),
      })) as AnyRecord;

      if (result?.ok === false || result?.success === false) {
        const errText = String(result?.error || "Style analysis failed.");
        setAnalysisError(errText);
        setRequiresIgLogin(Boolean(result?.requires_login));
        toast.error(errText);
        return;
      }

      await Promise.all([loadStyles(), loadBrain()]);
      setUrl("");
      toast.success(`Analyzed reel: ${String(result?.name || "Style DNA extracted")}`);
    } catch (err) {
      const errText = err instanceof Error ? err.message : "Style analysis failed";
      setAnalysisError(errText);
      toast.error(errText);
    } finally {
      setAnalyzing(false);
    }
  };

  const uploadReference = async (file: File) => {
    await safeAction(async () => {
      const form = new FormData();
      form.append("file", file);
      const result = (await api("/api/brain/upload", { method: "POST", body: form })) as AnyRecord;
      const ingested = typeof result.ingested === "number" ? result.ingested : 1;
      toast.success(`${ingested} reference reel ingested`);
      await loadBrain();
    }, "Reference reel upload failed");
  };

  const feedBulk = () =>
    void safeAction(async () => {
      const urls = bulkUrls
        .split(/\r?\n/)
        .map((item) => item.trim())
        .filter(Boolean);
      if (!urls.length) {
        toast.error("Paste at least one Reel or Shorts URL.");
        return;
      }
      const archetype = archetypes.find((item) => item.id === selectedArchetype);
      const result = (await api("/api/brain/feed_bulk", {
        method: "POST",
        body: JSON.stringify({
          urls,
          style_tags: tags,
          direction: [archetype?.label, direction.trim()].filter(Boolean).join(" — "),
        }),
      })) as AnyRecord;
      const ingested = typeof result.ingested === "number" ? result.ingested : urls.length;
      toast.success(`Editing Brain fed ${ingested} reference reel${ingested === 1 ? "" : "s"}`);
      setBulkUrls("");
      await loadBrain();
    }, "Bulk brain feed failed");

  const toggleBrain = (value: boolean) =>
    void safeAction(async () => {
      setAutoBrain(value);
      await api("/api/brain/toggle", {
        method: "POST",
        body: JSON.stringify({ enabled: value, auto_apply: value }),
      });
      toast.success(value ? "Brain DNA auto-apply enabled" : "Brain DNA auto-apply disabled");
      await loadBrain();
    }, "Brain toggle failed");

  const removeBrainItem = (id: string | number) =>
    void safeAction(async () => {
      await api(`/api/brain/item/${encodeURIComponent(String(id))}`, { method: "DELETE" });
      await loadBrain();
      toast.success("Reference reel removed");
    }, "Could not remove reference reel");

  const learnedRules = rows(brain, ["active_rules", "learned_rules", "rules"]);
  const reelsFed = Number(brain.reels_fed ?? brain.total_reels ?? fedItems.length ?? 0);
  const cutPaceRaw = Number(brain.cut_pace_sec ?? brain.learned_cut_pace ?? 0);

  return (
    <ViewFrame
      title="Editing Brain + ReelMimic"
      action={
        <Button disabled={analyzing} onClick={() => void analyze()}>
          {analyzing ? <Loader2 size={14} className="animate-spin" /> : <Sparkles size={14} />}
          {analyzing ? "Analyzing Reel..." : "Analyze 1 Reel"}
        </Button>
      }
    >
      <CommandBanner view="trendy" />

      <ScrollArea className="min-h-0 flex-1 pr-1">
        <div className="space-y-4 pb-6">
          <Card className="p-4.5">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <p className="hud-tag text-cyan">Master Brain DNA Telemetry</p>
                <h3 className="mt-0.5 text-sm font-bold text-white">Learned editing cadence & hook profile</h3>
              </div>
              <label className="flex items-center gap-3 text-xs text-white">
                <span className="text-muted">Auto-Apply Brain DNA to All Edits</span>
                <Switch checked={autoBrain} ariaLabel="Auto-apply Brain DNA" onCheckedChange={toggleBrain} />
              </label>
            </div>

            <div className="mt-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
              <div className="rounded-xl border border-white/10 bg-black/25 p-3">
                <p className="hud-tag">Reels Fed</p>
                <p className="mt-1.5 font-display text-2xl font-bold text-white">
                  <CountUp to={reelsFed} duration={0.7} />
                </p>
              </div>
              <div className="rounded-xl border border-white/10 bg-black/25 p-3">
                <p className="hud-tag">Learned Cut Pace</p>
                <p className="mt-1.5 font-display text-2xl font-bold text-cyan">
                  {cutPaceRaw > 0 ? <CountUp to={cutPaceRaw} decimals={2} suffix="s" duration={0.7} /> : "—"}
                </p>
              </div>
              <div className="rounded-xl border border-white/10 bg-black/25 p-3">
                <p className="hud-tag">Preferred Hook</p>
                <p className="mt-1.5 font-display text-lg font-bold text-gold">
                  {String(brain.preferred_hook_window ?? brain.hook_window ?? "—")}
                </p>
              </div>
              <div className="rounded-xl border border-white/10 bg-black/25 p-3">
                <p className="hud-tag">Active Learned Rules</p>
                <div className="mt-2 flex max-h-14 flex-wrap gap-1 overflow-y-auto">
                  {learnedRules.length ? (
                    learnedRules.map((rule, index) => (
                      <Badge key={index} tone="cyan">
                        {String(rule.name || rule.rule || rule)}
                      </Badge>
                    ))
                  ) : (
                    <span className="text-xs text-muted">No rules learned yet</span>
                  )}
                </div>
              </div>
            </div>

            {fedItems.length > 0 && (
              <div className="mt-4">
                <p className="hud-tag mb-2">Fed Reference Reels ({fedItems.length})</p>
                <ScrollArea className="h-32 rounded-xl border border-white/10 bg-black/20 p-2">
                  <div className="space-y-1.5">
                    {fedItems.map((item, index) => (
                      <div
                        key={String(item.id || index)}
                        className="flex items-center gap-3 rounded-lg bg-white/[0.02] px-3 py-2"
                      >
                        <Video size={14} className="shrink-0 text-pink" />
                        <span className="flex-1 truncate text-xs text-white">
                          {String(item.title || item.name || item.url || `Reference ${index + 1}`)}
                        </span>
                        <span className="font-mono text-[10px] text-muted">
                          {item.cut_pace_sec ? `${Number(item.cut_pace_sec).toFixed(2)}s/cut` : String(item.status || "ready")}
                        </span>
                        <Button
                          variant="ghost"
                          aria-label="Remove reference reel"
                          onClick={() => removeBrainItem(String(item.id || index))}
                          className="px-2 py-1"
                        >
                          <Trash2 size={13} />
                        </Button>
                      </div>
                    ))}
                  </div>
                </ScrollArea>
              </div>
            )}
          </Card>

          <Card className="p-4.5">
            <div className="flex flex-wrap items-end justify-between gap-3">
              <div>
                <p className="hud-tag text-pink">Training Vault / Bulk Ingest</p>
                <h3 className="mt-0.5 text-base font-bold text-white">Bulk Reel Dump & MP4 Dropzone</h3>
              </div>
              <Badge tone="pink">
                {bulkUrls.split(/\r?\n/).filter((item) => item.trim()).length} URLs queued
              </Badge>
            </div>

            <div className="mt-3.5 grid grid-cols-1 gap-3.5 md:grid-cols-2">
              <div>
                <p className="hud-tag mb-1.5">Paste URL Batch</p>
                <Textarea
                  value={bulkUrls}
                  onChange={(event) => setBulkUrls(event.target.value)}
                  aria-label="Bulk reference reel URLs"
                  className="min-h-36"
                  placeholder="Paste 5, 10, or 20+ trendy Instagram Reel / YouTube Shorts / TikTok URLs — one per line..."
                />
              </div>
              <label
                onDragOver={(event) => {
                  event.preventDefault();
                  setDragging(true);
                }}
                onDragLeave={() => setDragging(false)}
                onDrop={(event) => {
                  event.preventDefault();
                  setDragging(false);
                  const file = event.dataTransfer.files[0];
                  if (file) void uploadReference(file);
                }}
                className={`flex min-h-36 cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed p-5 text-center transition-colors ${
                  dragging
                    ? "border-cyan bg-cyan/10"
                    : "border-pink/40 bg-black/25 hover:border-pink/75"
                }`}
              >
                <Upload size={22} className="text-pink" />
                <span className="mt-2.5 text-sm font-bold text-white">Drag & drop .mp4 reference reels</span>
                <span className="mt-1 text-xs text-muted">or click to browse local MP4 file</span>
                <input
                  type="file"
                  accept=".mp4,video/mp4"
                  className="hidden"
                  onChange={(event) => {
                    const file = event.target.files?.[0];
                    if (file) void uploadReference(file);
                  }}
                />
              </label>
            </div>

            <div className="mt-3.5">
              <p className="hud-tag mb-1.5">Style DNA Tags</p>
              <div className="flex flex-wrap gap-2">
                {styleTags.map((tag) => (
                  <button
                    type="button"
                    key={tag}
                    onClick={() =>
                      setTags((current) =>
                        current.includes(tag) ? current.filter((item) => item !== tag) : [...current, tag]
                      )
                    }
                    className={`cursor-pointer rounded-full border px-3 py-1.5 text-[11px] font-medium transition-colors ${
                      tags.includes(tag)
                        ? "border-pink/60 bg-pink/15 text-pink"
                        : "border-white/12 bg-black/25 text-muted hover:border-cyan/50 hover:text-white"
                    }`}
                  >
                    {tag}
                  </button>
                ))}
              </div>
            </div>

            <div className="mt-3.5">
              <div className="mb-1.5 flex items-center justify-between">
                <p className="hud-tag">Hook Archetype Target</p>
                <span className="font-mono text-[10px] text-muted">
                  {selectedArchetype ? "locked" : "optional"}
                </span>
              </div>
              <div className="grid grid-cols-2 gap-1.5 sm:grid-cols-4 lg:grid-cols-6">
                {archetypes.map((archetype) => (
                  <button
                    key={archetype.id}
                    type="button"
                    onClick={() =>
                      setSelectedArchetype((current) => (current === archetype.id ? "" : archetype.id))
                    }
                    aria-pressed={selectedArchetype === archetype.id}
                    className={`cursor-pointer rounded-lg border px-2 py-1.5 text-left transition-colors ${
                      selectedArchetype === archetype.id
                        ? "border-cyan/70 bg-cyan/12 text-cyan"
                        : "border-white/10 bg-black/25 text-muted hover:border-pink/50 hover:text-white"
                    }`}
                  >
                    <span className="block truncate font-mono text-[10px] font-bold">{archetype.label}</span>
                    <span className="mt-0.5 block truncate text-[9px] opacity-80">{archetype.hint}</span>
                  </button>
                ))}
              </div>
            </div>

            <div className="mt-3.5 grid grid-cols-1 gap-2.5 sm:grid-cols-[1fr_auto]">
              <Input
                value={direction}
                onChange={(event) => setDirection(event.target.value)}
                aria-label="Direction note for Editing Brain"
                placeholder="Optional direction: tighter hooks, louder drops, GTA chaos..."
              />
              <Button onClick={feedBulk}>
                <Sparkles size={14} /> Feed Editing Brain
              </Button>
            </div>
          </Card>

          <Card className="p-4.5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <p className="hud-tag text-cyan">Instant 1-Reel Cloner</p>
                <h3 className="mt-0.5 text-base font-bold text-white">ReelMimic Style Extractor</h3>
              </div>
            </div>

            <div className="mt-3 flex items-center gap-2">
              <Link2 className="shrink-0 text-cyan" size={16} />
              <Input
                value={url}
                onChange={(event) => setUrl(event.target.value)}
                onKeyDown={(event) => event.key === "Enter" && void analyze()}
                aria-label="Instagram Reel, YouTube Shorts, or TikTok URL"
                placeholder="Instagram Reel /share/..., YouTube Shorts, or TikTok URL"
              />
              <Button disabled={analyzing} onClick={() => void analyze()}>
                {analyzing ? <Loader2 size={14} className="animate-spin" /> : <Sparkles size={14} />}
                {analyzing ? "Analyzing..." : "Analyze"}
              </Button>
            </div>

            {analysisError && (
              <div
                data-testid="trendy-error-banner"
                className="mt-3 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber/45 bg-amber/10 px-3.5 py-2.5 text-xs text-amber"
              >
                <div className="flex min-w-0 flex-1 items-center gap-2">
                  <AlertTriangle size={15} className="shrink-0" />
                  <span className="min-w-0 break-words">{analysisError}</span>
                </div>
                {requiresIgLogin && openSocial && (
                  <Button
                    variant="outline"
                    onClick={() => openSocial("instagram")}
                    className="shrink-0 px-3 py-1.5 text-[11px]"
                  >
                    <Camera size={13} /> Connect Instagram Reels
                  </Button>
                )}
              </div>
            )}

            <div className="mt-4 grid grid-cols-1 gap-3.5 md:grid-cols-2 xl:grid-cols-3">
              {styles.map((style, index) => (
                <SpotlightCard
                  key={String(style.id || index)}
                  spotlightColor="#ff2e93"
                  className="flex flex-col justify-between p-4"
                >
                  <div>
                    <Badge tone="pink">CLONED STYLE</Badge>
                    <h3 className="mt-3 text-sm font-bold text-white">
                      {String(style.name || style.title || `Reference ${index + 1}`)}
                    </h3>
                    <div className="mt-3 space-y-1.5 text-xs text-muted">
                      <p>
                        Cut pacing: <strong className="text-white">{String(style.pacing || style.cut_pacing || "fast")}</strong>
                      </p>
                      <p>
                        Color vibe: <strong className="text-white">{String(style.color_grading || style.color_vibe || "high contrast")}</strong>
                      </p>
                      <p>
                        Caption style: <strong className="text-white">{String(style.caption_style || "bold karaoke")}</strong>
                      </p>
                    </div>
                  </div>
                  <Button
                    className="mt-4 w-full"
                    onClick={() => {
                      const recommended = String(style.recommended_preset || style.id || "");
                      if (recommended) localStorage.setItem("viceclip:selected-preset", recommended);
                      window.dispatchEvent(new CustomEvent("viceclip:apply-style", { detail: style }));
                      toast.success("Style preset applied to Cutting Room");
                    }}
                  >
                    <Scissors size={13} /> Apply to Cutting Room
                  </Button>
                </SpotlightCard>
              ))}
              {styles.length === 0 && (
                <Empty
                  icon={<Sparkles size={24} />}
                  title="No cloned styles yet"
                  detail="Analyze a viral reference link to build your style DNA library."
                />
              )}
            </div>
          </Card>
        </div>
      </ScrollArea>
    </ViewFrame>
  );
}
