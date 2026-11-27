import {
  Boxes,
  Check,
  Clapperboard,
  Copy,
  Download,
  ExternalLink,
  FolderOpen,
  Play,
  Save,
  Send,
  Trash2,
  Volume2,
  VolumeX,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { toast } from "sonner";
import { MissionPassedOverlay } from "@/components/gta6/MissionPassedOverlay";
import { WantedHeatStars } from "@/components/gta6/WantedHeatStars";
import { CountUp } from "@/components/reactbits/CountUp";
import { SpotlightCard } from "@/components/reactbits/SpotlightCard";
import {
  Badge,
  Button,
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  Input,
  ScrollArea,
} from "@/components/ui";
import { api, type Clip, CommandBanner, Empty, rows, safeAction, ViewFrame } from "@/lib/studio";

type StemMode = "master" | "ig_clean";

export function GarageView({
  openSocial,
}: {
  openSocial: (platform: "youtube" | "instagram") => void;
}) {
  const [clips, setClips] = useState<Clip[]>([]);
  const [filter, setFilter] = useState("all");
  const [folderFilter, setFolderFilter] = useState("all");
  const [schedule, setSchedule] = useState(() => localStorage.getItem("viceclip:schedule") || "2/day");
  const [previewClip, setPreviewClip] = useState<Clip | null>(null);
  const [stemMode, setStemMode] = useState<StemMode>("master");
  const [draftEdits, setDraftEdits] = useState<Record<string, { caption: string; hashtags: string }>>({});
  const [missionOpen, setMissionOpen] = useState(false);
  const [missionTitle, setMissionTitle] = useState("Schedule locked");
  const [missionDetail, setMissionDetail] = useState("");

  const loadGarage = useCallback(async () => {
    await safeAction(async () => {
      const value = await api("/api/garage");
      const list = rows(value) as unknown as Clip[];
      setClips(list);
      const initialDrafts: Record<string, { caption: string; hashtags: string }> = {};
      for (const clip of list) {
        const key = String(clip.clip_id || clip.id || "");
        if (!key) continue;
        initialDrafts[key] = {
          caption: String(clip.caption || ""),
          hashtags: Array.isArray(clip.hashtags) ? clip.hashtags.join(" ") : String(clip.hashtags || ""),
        };
      }
      setDraftEdits(initialDrafts);
    }, "Video Garage could not load");
  }, []);

  useEffect(() => {
    void loadGarage();
  }, [loadGarage]);

  const folderOptions = useMemo(() => {
    const map = new Map<string, { folder: string; label: string; count: number }>();
    for (const clip of clips) {
      const folder = String(clip.video_folder || "").trim();
      const key = folder || "__ungrouped__";
      const label = String(clip.source_title || folder || "Ungrouped Clips");
      const existing = map.get(key);
      if (existing) {
        existing.count += 1;
      } else {
        map.set(key, { folder: key, label, count: 1 });
      }
    }
    return Array.from(map.values());
  }, [clips]);

  const visible = useMemo(() => {
    return clips.filter((clip) => {
      if (folderFilter !== "all") {
        const clipFolder = String(clip.video_folder || "").trim() || "__ungrouped__";
        if (clipFolder !== folderFilter) return false;
      }
      if (filter === "all") return true;
      const status = String(clip.status || "ready").toLowerCase();
      if (filter === "ready") return status === "ready" || status === "ready_to_post" || status === "ready_to_upload";
      if (filter === "scheduled") return status === "scheduled";
      if (filter === "published") return status === "published" || status === "posted";
      return status === filter;
    });
  }, [clips, filter, folderFilter]);

  const groupedVisible = useMemo(() => {
    const groups: {
      key: string;
      folder: string;
      title: string;
      sourceUrl: string;
      items: Clip[];
    }[] = [];
    const byKey = new Map<string, (typeof groups)[number]>();
    for (const clip of visible) {
      const folder = String(clip.video_folder || "").trim();
      const key = folder || "__ungrouped__";
      const title = String(clip.source_title || folder || "General Exports");
      const sourceUrl = String(clip.source_url || "").trim();
      let grp = byKey.get(key);
      if (!grp) {
        grp = { key, folder, title, sourceUrl, items: [] };
        byKey.set(key, grp);
        groups.push(grp);
      } else if (!grp.sourceUrl && sourceUrl) {
        grp.sourceUrl = sourceUrl;
      }
      grp.items.push(clip);
    }
    return groups;
  }, [visible]);

  const saveSchedule = (value: string) => {
    setSchedule(value);
    localStorage.setItem("viceclip:schedule", value);
    setMissionTitle("IST Cadence Locked");
    setMissionDetail(`Growth schedule saved at ${value} (11:30 AM & 7:00 PM IST).`);
    setMissionOpen(true);
    toast.success(`IST schedule saved: ${value}`);
  };

  const saveClipMeta = (clip: Clip) =>
    void safeAction(async () => {
      const clipId = String(clip.clip_id || clip.id || "");
      const edit = draftEdits[clipId];
      if (!clipId || !edit) return;
      await api("/api/garage/update", {
        method: "POST",
        body: JSON.stringify({
          clip_id: clipId,
          caption: edit.caption,
          hashtags: edit.hashtags.split(/\s+/).filter(Boolean),
        }),
      });
      toast.success("Caption & hashtags saved");
    }, "Could not save clip metadata");

  const copyCredits = (clip: Clip) =>
    void safeAction(async () => {
      const credit = String(clip.music_credit_text || "Royalty-free production master // VICECLIP Vault");
      await navigator.clipboard.writeText(credit);
      toast.success("Music credit copied");
    }, "Could not copy music credit");

  const downloadMaster = (clip: Clip, url: string | undefined, filename: string) => {
    if (clip.media_available === false || !url) {
      toast.info("Render media file is not on disk yet. Re-render in Cutting Room first.");
      return;
    }
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = filename;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
  };

  const dryRunPublish = (clip: Clip) =>
    void safeAction(async () => {
      const clipId = String(clip.clip_id || clip.id || "");
      if (!clipId) {
        toast.error("Clip ID is missing.");
        return;
      }
      await api("/api/android/publish", {
        method: "POST",
        body: JSON.stringify({
          clip_id: clipId,
          dry_run: true,
          beat_drop_offset_sec: clip.beat_drop_offset_sec ?? 2.5,
          song_query: clip.recommended_ig_song || "Bling-Bang-Bang-Born",
        }),
      });
      setMissionTitle("Android ADB Dry-Run Complete");
      setMissionDetail(`Validated IG Clean & YT Master dispatch for ${clip.title || clipId}.`);
      setMissionOpen(true);
    }, "Android publish dry-run failed");

  const queueIstSlot = (clip: Clip) =>
    void safeAction(async () => {
      const clipId = String(clip.clip_id || clip.id || "");
      if (!clipId) return;
      await api("/api/garage/publish_ist", {
        method: "POST",
        body: JSON.stringify({ clip_id: clipId }),
      });
      setMissionTitle("Queued for IST Slot");
      setMissionDetail(`${clip.title || clipId} scheduled for ${clip.scheduled_slot || "Prime IST Slot"}.`);
      setMissionOpen(true);
      await loadGarage();
    }, "Could not queue IST publish slot");

  const deleteClip = (clip: Clip) =>
    void safeAction(async () => {
      const clipId = String(clip.clip_id || clip.id || "");
      if (!clipId) return;
      await api("/api/garage/delete", {
        method: "POST",
        body: JSON.stringify({ clip_id: clipId, delete_files: true }),
      });
      if (previewClip && String(previewClip.clip_id || previewClip.id || "") === clipId) {
        setPreviewClip(null);
      }
      toast.success(`Deleted ${clip.title || clipId}`);
      await loadGarage();
    }, "Could not delete clip");

  const openPreview = (clip: Clip) => {
    setStemMode("master");
    setPreviewClip(clip);
  };

  const activePreviewUrl = useMemo(() => {
    if (!previewClip) return "";
    if (stemMode === "ig_clean") {
      return previewClip.ig_clean_url || previewClip.video_url || "";
    }
    return previewClip.yt_master_url || previewClip.video_url || "";
  }, [previewClip, stemMode]);

  return (
    <ViewFrame
      title="Dual-stem masters, schedule & auto-publish"
      action={
        <Button onClick={() => openSocial("youtube")}>
          <Send size={14} /> Connect Socials
        </Button>
      }
    >
      <CommandBanner view="garage" />

      <div className="flex shrink-0 flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-2">
          {[
            { id: "all", label: `All (${clips.length})` },
            { id: "ready", label: "Ready" },
            { id: "scheduled", label: "Scheduled" },
            { id: "published", label: "Published" },
          ].map((item) => (
            <Button
              key={item.id}
              variant={filter === item.id ? "default" : "outline"}
              onClick={() => setFilter(item.id)}
            >
              {item.label}
            </Button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-2.5 text-xs text-muted">
          {folderOptions.length > 0 && (
            <>
              <span>Video Group</span>
              <select
                aria-label="Filter by YouTube video folder"
                className="select max-w-56"
                value={folderFilter}
                onChange={(event) => setFolderFilter(event.target.value)}
              >
                <option value="all">All Videos ({clips.length})</option>
                {folderOptions.map((opt) => (
                  <option key={opt.folder} value={opt.folder}>
                    {opt.label} ({opt.count})
                  </option>
                ))}
              </select>
            </>
          )}
          <span>IST Growth Schedule</span>
          <select
            aria-label="IST Growth Schedule frequency"
            className="select w-24"
            value={schedule}
            onChange={(event) => saveSchedule(event.target.value)}
          >
            <option value="2/day">2/day</option>
            <option value="3/day">3/day</option>
          </select>
          <Badge tone="gold">11:30 AM &amp; 7:00 PM IST</Badge>
        </div>
      </div>

      <ScrollArea className="min-h-0 flex-1 pr-1">
        <div className="space-y-6 pb-6">
          {groupedVisible.map((group) => (
            <section key={group.key} className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-white/10 bg-black/35 px-3.5 py-2.5">
                <div className="flex min-w-0 items-center gap-2.5">
                  <FolderOpen size={15} className="shrink-0 text-gold" />
                  <div className="min-w-0">
                    <h3 className="truncate font-display text-xs font-bold uppercase tracking-wide text-white">
                      {group.title}
                    </h3>
                    <p className="truncate font-mono text-[10px] text-cyan">
                      ready_to_upload/{group.folder ? `${group.folder}/` : ""}
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <Badge tone="gold">{group.items.length} {group.items.length === 1 ? "clip" : "clips"}</Badge>
                  {(group.sourceUrl.startsWith("http://") || group.sourceUrl.startsWith("https://")) && (
                    <a
                      href={group.sourceUrl}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 rounded-md border border-cyan/30 bg-cyan/10 px-2 py-1 font-mono text-[10px] text-cyan hover:bg-cyan/20"
                    >
                      <ExternalLink size={11} /> Source
                    </a>
                  )}
                </div>
              </div>

              <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
                {group.items.map((clip, index) => {
                  const clipId = String(clip.clip_id || clip.id || `clip-${index}`);
                  const ytUrl = clip.yt_master_url || clip.video_url;
                  const igUrl = clip.ig_clean_url || clip.video_url;
                  const heat = Number(clip.virality_score ?? 0);
                  const hasMediaOnDisk = clip.media_available !== false;
                  const hasValidThumb =
                    hasMediaOnDisk &&
                    Boolean(
                      clip.thumbnail_url &&
                        (clip.thumbnail_url.startsWith("http://") ||
                          clip.thumbnail_url.startsWith("https://") ||
                          clip.thumbnail_url.startsWith("/"))
                    );
                  const draft = draftEdits[clipId] ?? {
                    caption: String(clip.caption || ""),
                    hashtags: Array.isArray(clip.hashtags) ? clip.hashtags.join(" ") : String(clip.hashtags || ""),
                  };

                  return (
                    <SpotlightCard
                      key={clipId}
                      spotlightColor="#ffe600"
                      className="flex flex-col overflow-hidden"
                    >
                      <div className="relative flex aspect-[16/10] items-center justify-center overflow-hidden bg-gradient-to-br from-pink/20 via-[#1b102d] to-cyan/15">
                        {hasValidThumb ? (
                          <img
                            src={clip.thumbnail_url}
                            alt={clip.title || clipId}
                            className="h-full w-full object-cover"
                          />
                        ) : (
                          <div className="flex flex-col items-center px-4 text-center">
                            <Clapperboard className="text-gold/60" size={28} />
                            <span className="mt-2 font-mono text-[10px] text-white/80">
                              {clip.creator || clip.creator_name || "VICECLIP Master"}
                            </span>
                            <span className="mt-0.5 font-mono text-[9px] text-muted">
                              {clip.duration ? `${Number(clip.duration).toFixed(1)}s` : "9:16"} //{" "}
                              {hasMediaOnDisk ? "Thumbnail Ready" : "Render Pending on Disk"}
                            </span>
                          </div>
                        )}
                        <div className="absolute left-2.5 top-2.5 flex gap-1.5">
                          <Badge tone={hasMediaOnDisk ? "green" : "gold"}>
                            {hasMediaOnDisk ? "MASTER READY" : "CATALOGED"}
                          </Badge>
                          {clip.mood && <Badge tone="pink">{clip.mood}</Badge>}
                        </div>
                        <button
                          type="button"
                          aria-label={`Delete ${clip.title || clipId}`}
                          onClick={() => deleteClip(clip)}
                          className="absolute right-2.5 top-2.5 inline-flex h-7 w-7 cursor-pointer items-center justify-center rounded-lg border border-white/15 bg-black/65 text-white/75 transition-colors hover:border-pink/60 hover:bg-pink/20 hover:text-pink"
                          title="Delete clip & files"
                        >
                          <Trash2 size={13} />
                        </button>
                        <Badge className="absolute bottom-2.5 right-2.5" tone="cyan">
                          {clip.aspect_ratio === "cinema_letterbox_16_9"
                            ? "16:9 Cinema"
                            : clip.aspect_ratio === "seamless_split_40_60"
                              ? "40/60 Split"
                              : clip.aspect_ratio === "full_bleed_9_16"
                                ? "9:16 Full"
                                : clip.aspect_ratio || "9:16"}
                        </Badge>
                      </div>

                      <div className="flex flex-1 flex-col p-4">
                        <div className="flex items-start justify-between gap-2">
                          <div className="min-w-0">
                            <h3 className="truncate font-display text-sm font-bold text-white">
                              {clip.title || "Untitled clip"}
                            </h3>
                            <p className="mt-0.5 font-mono text-[10px] text-cyan">
                              Virality Score <CountUp to={heat} duration={0.6} />/100
                            </p>
                            {clip.video_folder && (
                              <p className="mt-0.5 truncate font-mono text-[9px] text-muted">
                                {clip.video_folder}
                              </p>
                            )}
                          </div>
                          <WantedHeatStars value={heat} max={5} size="sm" heatScale="score" />
                        </div>

                        <div className="mt-3 space-y-2">
                          <Input
                            aria-label={`Caption for ${clip.title || clipId}`}
                            value={draft.caption}
                            onChange={(event) =>
                              setDraftEdits((prev) => ({
                                ...prev,
                                [clipId]: { ...draft, caption: event.target.value },
                              }))
                            }
                            placeholder="Caption"
                          />
                          <div className="flex gap-1.5">
                            <Input
                              aria-label={`Hashtags for ${clip.title || clipId}`}
                              value={draft.hashtags}
                              onChange={(event) =>
                                setDraftEdits((prev) => ({
                                  ...prev,
                                  [clipId]: { ...draft, hashtags: event.target.value },
                                }))
                              }
                              placeholder="#hashtags"
                            />
                            <Button
                              variant="outline"
                              aria-label={`Save caption for ${clip.title || clipId}`}
                              onClick={() => saveClipMeta(clip)}
                              className="shrink-0 px-2.5"
                            >
                              <Save size={13} />
                            </Button>
                          </div>
                        </div>

                        <div className="mt-3 grid grid-cols-2 gap-2">
                          <Button
                            variant="outline"
                            className="text-[11px]"
                            onClick={() => downloadMaster(clip, ytUrl, `${clipId}.mp4`)}
                          >
                            <Download size={12} /> YT Master
                          </Button>
                          <Button
                            variant="outline"
                            className="text-[11px]"
                            onClick={() => downloadMaster(clip, igUrl, `${clipId}_ig_clean.mp4`)}
                          >
                            <Download size={12} /> IG Clean
                          </Button>
                        </div>

                        <div className="mt-3 rounded-lg border border-white/10 bg-black/25 p-2.5">
                          <div className="flex items-center justify-between">
                            <span className="hud-tag">YT Royalty-Free Credit</span>
                            <button
                              type="button"
                              onClick={() => copyCredits(clip)}
                              className="inline-flex cursor-pointer items-center gap-1 font-mono text-[10px] text-cyan hover:text-white"
                            >
                              <Copy size={11} /> Copy
                            </button>
                          </div>
                          <p className="mt-1 line-clamp-2 text-[10px] leading-relaxed text-muted">
                            {String(clip.music_credit_text || "Royalty-free production master // VICECLIP Vault")}
                          </p>
                        </div>

                        <div className="mt-2.5 rounded-lg border border-cyan/20 bg-cyan/5 p-2.5">
                          <div className="flex items-center justify-between">
                            <span className="hud-tag text-cyan">IG Native Audio</span>
                            <span className="font-mono text-[10px] text-cyan">
                              Drop +{String(clip.beat_drop_offset_sec ?? "2.5")}s
                            </span>
                          </div>
                          <p className="mt-1 truncate text-[11px] font-medium text-white">
                            {String(clip.recommended_ig_song || "Recommended trending audio")}
                          </p>
                        </div>

                        <div className="mt-3.5 grid grid-cols-3 gap-1.5">
                          <Button variant="outline" className="px-2 text-[11px]" onClick={() => openPreview(clip)}>
                            <Play size={12} /> Preview
                          </Button>
                          <Button variant="outline" className="px-2 text-[11px]" onClick={() => dryRunPublish(clip)}>
                            <Check size={12} /> Dry-Run
                          </Button>
                          <Button className="px-2 text-[11px]" onClick={() => queueIstSlot(clip)}>
                            <Send size={12} /> IST Slot
                          </Button>
                        </div>
                      </div>
                    </SpotlightCard>
                  );
                })}
              </div>
            </section>
          ))}
          {visible.length === 0 && (
            <Empty
              icon={<Boxes size={28} />}
              title="Garage is empty"
              detail="Generated clips will land here for dual-stem review and IST scheduling."
            />
          )}
        </div>
      </ScrollArea>

      {previewClip && (
        <Dialog open={true} onOpenChange={(open) => !open && setPreviewClip(null)}>
          <DialogContent className="max-w-lg">
            <DialogHeader>
              <p className="hud-tag text-gold">
                Dual-Stem Garage Preview{previewClip.video_folder ? ` // ${previewClip.video_folder}` : ""}
              </p>
              <DialogTitle>{previewClip.title || "Video preview"}</DialogTitle>
              <DialogDescription>
                Switch between YouTube Master (Full BGM + SFX) and Instagram Clean (0% BGM).
              </DialogDescription>
            </DialogHeader>

            <div
              className="mt-4 grid grid-cols-2 gap-1.5 rounded-xl border border-white/12 bg-black/35 p-1"
              role="tablist"
              aria-label="Audio stem preview switch"
            >
              <button
                type="button"
                role="tab"
                aria-selected={stemMode === "master"}
                onClick={() => setStemMode("master")}
                className={`flex cursor-pointer items-center justify-center gap-1.5 rounded-lg px-3 py-2 font-mono text-[10px] font-semibold transition-colors ${
                  stemMode === "master"
                    ? "bg-pink/20 text-pink ring-1 ring-pink/50"
                    : "text-muted hover:text-white"
                }`}
              >
                <Volume2 size={13} /> YouTube Master (BGM+SFX)
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={stemMode === "ig_clean"}
                onClick={() => setStemMode("ig_clean")}
                className={`flex cursor-pointer items-center justify-center gap-1.5 rounded-lg px-3 py-2 font-mono text-[10px] font-semibold transition-colors ${
                  stemMode === "ig_clean"
                    ? "bg-cyan/20 text-cyan ring-1 ring-cyan/50"
                    : "text-muted hover:text-white"
                }`}
              >
                <VolumeX size={13} /> Instagram Clean (0% BGM)
              </button>
            </div>

            {previewClip.media_available !== false && activePreviewUrl ? (
              <video
                key={activePreviewUrl}
                controls
                autoPlay
                className="mx-auto mt-4 aspect-[9/16] max-h-[62vh] rounded-xl border border-white/15 bg-black"
                src={activePreviewUrl}
              />
            ) : (
              <div className="mt-4 flex aspect-[16/10] flex-col items-center justify-center rounded-xl border border-dashed border-white/15 bg-black/40 p-6 text-center">
                <Clapperboard size={30} className="text-gold/60" />
                <p className="mt-3 text-sm font-semibold text-white">Master MP4 not yet rendered on disk</p>
                <p className="mt-1 max-w-xs font-mono text-[11px] text-muted">
                  Expected path: {activePreviewUrl || "ready_to_upload/"}. Run a render in Cutting Room to populate playable dual-stem MP4s.
                </p>
              </div>
            )}
          </DialogContent>
        </Dialog>
      )}

      <MissionPassedOverlay
        open={missionOpen}
        title={missionTitle}
        detail={missionDetail}
        onDismiss={() => setMissionOpen(false)}
      />
    </ViewFrame>
  );
}
