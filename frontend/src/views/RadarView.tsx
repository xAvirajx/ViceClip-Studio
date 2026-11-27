import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { Loader2, Play, Plus, Radio, Scissors, Search, Trash2, Users } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Area, AreaChart, ResponsiveContainer } from "recharts";
import { toast } from "sonner";
import { LeonidaRadarMinimap, type RadarContact } from "@/components/gta6/LeonidaRadarMinimap";
import { WantedHeatStars } from "@/components/gta6/WantedHeatStars";
import { CountUp } from "@/components/reactbits/CountUp";
import { SpotlightCard } from "@/components/reactbits/SpotlightCard";
import { Badge, Button, Card, Input, ViceAvatar } from "@/components/ui";
import {
  api,
  CommandBanner,
  type Creator,
  type CreatorResult,
  Empty,
  rows,
  safeAction,
  spark,
  ViewFrame,
} from "@/lib/studio";

export function RadarView({
  onSendToCuttingRoom,
}: {
  onSendToCuttingRoom?: (sourceUrl: string, label?: string) => void;
}) {
  const reduceMotion = useReducedMotion();
  const [creators, setCreators] = useState<Creator[]>([]);
  const [query, setQuery] = useState("");
  const [platform, setPlatform] = useState("all");
  const [searchResults, setSearchResults] = useState<CreatorResult[]>([]);
  const [searchOpen, setSearchOpen] = useState(false);
  const [searching, setSearching] = useState(false);
  const [scanningLive, setScanningLive] = useState(false);
  const [directUrl, setDirectUrl] = useState("");
  const [selectedCreatorId, setSelectedCreatorId] = useState("");

  const load = useCallback(async () => {
    const list = await api("/api/creators");
    setCreators(rows(list) as unknown as Creator[]);
  }, []);

  useEffect(() => {
    void safeAction(load);
  }, [load]);

  const sortedCreators = useMemo(() => {
    return [...creators].sort((a, b) => {
      const aLive = a.is_live === true ? 1 : 0;
      const bLive = b.is_live === true ? 1 : 0;
      if (aLive !== bLive) return bLive - aLive;
      const aViewers = Number(a.viewers ?? 0);
      const bViewers = Number(b.viewers ?? 0);
      if (aLive && bLive && aViewers !== bViewers) return bViewers - aViewers;
      return Number(b.heat_score ?? 0) - Number(a.heat_score ?? 0);
    });
  }, [creators]);

  const search = useCallback(async () => {
    if (!query.trim()) return;
    setSearching(true);
    await safeAction(async () => {
      const value = await api(
        `/api/creators/search?q=${encodeURIComponent(query.trim())}&platform=${encodeURIComponent(platform)}`
      );
      const raw = rows(value);
      const normalized: CreatorResult[] = raw.map((item) => ({
        name: String(item.name || item.display_name || item.title || "Unknown Creator"),
        handle: String(
          item.handle ||
            item.username ||
            item.channel_handle ||
            (item.name ? `@${String(item.name).replace(/\s+/g, "")}` : "@unknown")
        ),
        platform: String(item.platform || "youtube").toLowerCase(),
        channel_url: String(item.channel_url || item.url || ""),
        avatar_url: typeof item.avatar_url === "string" ? item.avatar_url : undefined,
        subscribers:
          typeof item.subscribers === "number" || typeof item.subscribers === "string"
            ? (item.subscribers as number | string)
            : typeof item.subscriber_count === "number"
              ? item.subscriber_count
              : undefined,
        live: item.live === true || item.is_live === true,
      }));
      setSearchResults(normalized);
      setSearchOpen(true);
    }, "Creator search failed");
    setSearching(false);
  }, [query, platform]);

  useEffect(() => {
    if (!query.trim()) {
      setSearchOpen(false);
      setSearchResults([]);
      return;
    }
    const timer = window.setTimeout(() => void search(), 450);
    return () => window.clearTimeout(timer);
  }, [query, platform, search]);

  const addCreator = async (creator: CreatorResult) => {
    await safeAction(async () => {
      const platformPayload: Record<string, unknown> = {
        name: creator.name,
        platform: creator.platform,
        display: creator.name,
        handle: creator.handle,
        channel_url: creator.channel_url,
        avatar_url: creator.avatar_url,
        subscribers: creator.subscribers,
      };
      if (creator.channel_url) {
        if (creator.platform === "youtube") platformPayload.youtube = creator.channel_url;
        if (creator.platform === "twitch") platformPayload.twitch = creator.channel_url;
        if (creator.platform === "kick") platformPayload.kick = creator.channel_url;
      }
      const result = await api("/api/creators/add", {
        method: "POST",
        body: JSON.stringify(platformPayload),
      });
      setCreators(rows(result) as unknown as Creator[]);
      setSearchOpen(false);
      setSearchResults([]);
      setQuery("");
      toast.success(`${creator.name} confirmed and added`);
    }, "Creator could not be added");
  };

  const addDirectUrl = () =>
    void safeAction(async () => {
      if (!directUrl.trim()) {
        toast.error("Paste an exact creator URL.");
        return;
      }
      const selectedPlatform = platform === "all" ? "youtube" : platform;
      const result = await api("/api/creators/add", {
        method: "POST",
        body: JSON.stringify({
          name: directUrl.trim(),
          platform: selectedPlatform,
          [selectedPlatform]: directUrl.trim(),
        }),
      });
      setCreators(rows(result) as unknown as Creator[]);
      setDirectUrl("");
      setSearchOpen(false);
      toast.success("Exact creator URL added");
    }, "Exact URL could not be added");

  const scan = async () => {
    if (scanningLive) return;
    setScanningLive(true);
    await safeAction(async () => {
      const res = (await api("/api/radar/scan", {
        method: "POST",
        body: JSON.stringify({ sync: true, force: true }),
      })) as Record<string, unknown>;
      const fresh = rows(res, ["creators", "items"]) as unknown as Creator[];
      if (fresh.length > 0) {
        setCreators(fresh);
      } else {
        await load();
      }
      const liveCount = Number(res?.live_count ?? fresh.filter((c) => c.is_live).length);
      toast.success(`Live scan complete — ${liveCount} live now`);
    }, "Radar scan failed");
    setScanningLive(false);
  };

  const focusContact = (id: string) => {
    setSelectedCreatorId(id);
    const el = document.getElementById(`creator-card-${id}`);
    el?.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "nearest" });
  };

  const radarContacts: RadarContact[] = sortedCreators.map((creator, idx) => ({
    id: String(creator.id ?? idx),
    name: creator.name,
    heat: creator.heat_score,
    isLive: creator.is_live,
  }));

  return (
    <ViewFrame
      title="Live creator surveillance"
      className="flex h-full min-h-0 flex-col gap-3.5"
      action={
        <Button disabled={scanningLive} onClick={() => void scan()}>
          {scanningLive ? <Loader2 size={14} className="animate-spin" /> : <Radio size={14} />}
          {scanningLive ? "Scanning..." : "Scan Live"}
        </Button>
      }
    >
      <div
        data-testid="radar-scroll-container"
        className="min-h-0 flex-1 space-y-3.5 overflow-y-auto pr-1 pb-10"
      >
        <CommandBanner view="radar" />

        <div className="relative z-20 grid grid-cols-1 gap-3 lg:grid-cols-[1.45fr_0.85fr]">
          <Card className="flex flex-col justify-between p-3.5">
            <div>
              <p className="hud-tag text-cyan">Target Search / Live Platforms</p>
              <div className="mt-2 flex gap-2">
                <div className="relative flex-1">
                  <Input
                    value={query}
                    onChange={(event) => setQuery(event.target.value)}
                    onKeyDown={(event) => {
                      if (event.key === "Enter") void search();
                      if (event.key === "Escape") setSearchOpen(false);
                    }}
                    aria-label="Search live creators, handles, or channels"
                    placeholder="Search live creators, handles, or channels..."
                  />
                  <AnimatePresence>
                    {searchOpen && (
                      <motion.div
                        initial={{ opacity: 0, y: -4 }}
                        animate={{ opacity: 1, y: 0 }}
                        exit={{ opacity: 0, y: -4 }}
                        className="absolute left-0 right-0 top-[44px] z-30 max-h-[340px] overflow-y-auto rounded-xl border border-[var(--vice-accent)]/50 bg-[#110c1d]/98 p-2 shadow-[0_20px_60px_rgba(0,0,0,0.75)] backdrop-blur-xl"
                      >
                        {searching ? (
                          <div className="p-5 text-center text-xs text-muted">Searching live platforms...</div>
                        ) : searchResults.length ? (
                          searchResults.map((creator, index) => (
                            <div
                              key={`${creator.channel_url}-${index}`}
                              className="flex items-center gap-3 rounded-lg border border-transparent p-2.5 transition-colors hover:border-white/10 hover:bg-white/[0.03]"
                            >
                              <ViceAvatar src={creator.avatar_url} name={creator.name} className="h-10 w-10" />
                              <div className="min-w-0 flex-1">
                                <div className="truncate text-sm font-bold text-white">{creator.name}</div>
                                <div className="mt-1 flex flex-wrap items-center gap-2 font-mono text-[10px] text-muted">
                                  <Badge
                                    tone={
                                      creator.platform === "youtube"
                                        ? "pink"
                                        : creator.platform === "twitch"
                                          ? "cyan"
                                          : "gold"
                                    }
                                  >
                                    {creator.platform}
                                  </Badge>
                                  <span className="truncate">{creator.handle}</span>
                                  {creator.subscribers !== undefined && creator.subscribers !== "" && (
                                    <span>
                                      {typeof creator.subscribers === "number"
                                        ? `${creator.subscribers.toLocaleString()} subs`
                                        : String(creator.subscribers)}
                                    </span>
                                  )}
                                  {creator.live && <Badge tone="green">LIVE</Badge>}
                                </div>
                              </div>
                              <Button onClick={() => void addCreator(creator)}>
                                <Plus size={13} /> Confirm Add
                              </Button>
                            </div>
                          ))
                        ) : (
                          <div className="p-5 text-center text-xs text-muted">No matching creators found.</div>
                        )}
                        <div className="mt-2 border-t border-white/10 px-2 pt-3">
                          <p className="mb-2 text-[10px] text-muted">Can't find channel? Add exact URL directly</p>
                          <div className="flex gap-2">
                            <Input
                              value={directUrl}
                              onChange={(event) => setDirectUrl(event.target.value)}
                              aria-label="Exact creator channel URL"
                              placeholder="https://youtube.com/@channel"
                            />
                            <Button variant="outline" onClick={addDirectUrl}>
                              Add URL
                            </Button>
                          </div>
                        </div>
                      </motion.div>
                    )}
                  </AnimatePresence>
                </div>
                <select
                  value={platform}
                  onChange={(event) => setPlatform(event.target.value)}
                  className="select w-28"
                  aria-label="Platform filter"
                >
                  <option value="all">All</option>
                  <option value="youtube">YouTube</option>
                  <option value="twitch">Twitch</option>
                  <option value="kick">Kick</option>
                </select>
                <Button onClick={() => void search()}>
                  <Search size={14} /> Search
                </Button>
              </div>
            </div>

            <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-white/10 pt-2.5 text-xs text-muted">
              <span>
                Monitoring <strong className="font-mono text-white">{sortedCreators.length}</strong> creators
              </span>
              <div className="flex items-center gap-2 font-mono text-[10px]">
                <Badge tone="green">{sortedCreators.filter((c) => c.is_live).length} Live Now</Badge>
                <Badge tone="gold">
                  {sortedCreators.filter((c) => (c.heat_score ?? 0) >= 85).length} High Heat
                </Badge>
              </div>
            </div>
          </Card>

          <LeonidaRadarMinimap
            contacts={radarContacts}
            selectedId={selectedCreatorId}
            onSelect={focusContact}
          />
        </div>

        <div data-testid="creator-grid" className="grid grid-cols-1 gap-3.5 md:grid-cols-2 xl:grid-cols-3">
          {sortedCreators.map((creator, index) => {
            const cardKey = `${creator.id || creator.name || "creator"}-${index}`;
            const cardDomId = String(creator.id ?? index);
            return (
              <CreatorCard
                key={cardKey}
                domId={cardDomId}
                creator={creator}
                selected={cardDomId === selectedCreatorId}
                onSendToCuttingRoom={onSendToCuttingRoom}
                onRemove={() =>
                  void safeAction(async () => {
                    await api(`/api/creators/${encodeURIComponent(String(creator.id))}`, {
                      method: "DELETE",
                    });
                    await load();
                    toast.success("Creator removed");
                  }, "Creator could not be removed")
                }
              />
            );
          })}
          {sortedCreators.length === 0 && (
            <Empty
              icon={<Users size={28} />}
              title="No creators monitored"
              detail="Search and confirm a creator to begin scanning live platforms."
            />
          )}
        </div>
      </div>
    </ViewFrame>
  );
}

function CreatorCard({
  creator,
  domId,
  onRemove,
  onSendToCuttingRoom,
  selected = false,
}: {
  creator: Creator;
  domId: string;
  onRemove: () => void;
  onSendToCuttingRoom?: (sourceUrl: string, label?: string) => void;
  selected?: boolean;
}) {
  const values = creator.chat_velocity || [];
  const capture = () =>
    void safeAction(async () => {
      if (!creator.is_live) {
        toast.info("This creator is offline. Capture is available when the stream is live.");
        return;
      }
      await api("/api/clipper/capture", {
        method: "POST",
        body: JSON.stringify({ creator_id: creator.id, duration: 45 }),
      });
      toast.success(`45s capture queued for ${creator.name}`);
    }, "Capture request failed");

  const sendLiveToCutting = () => {
    const liveTarget = String(
      (creator as Record<string, unknown>).url ||
        creator.channel_url ||
        (creator.handle ? `https://www.youtube.com/${creator.handle}/live` : "")
    ).trim();
    if (!liveTarget) {
      toast.error("No stream URL available for this creator.");
      return;
    }
    onSendToCuttingRoom?.(liveTarget, creator.name);
  };

  const gradId = `spark-${String(creator.id || creator.name).replace(/[^a-zA-Z0-9_-]/g, "")}-${domId}`;

  return (
    <SpotlightCard
      id={`creator-card-${domId}`}
      data-live={creator.is_live ? "true" : "false"}
      spotlightColor={creator.is_live ? "#ff2e93" : "#129EB3"}
      className={`p-4 ${
        creator.is_live
          ? "border-green/45 shadow-[0_0_20px_rgba(54,227,155,0.12)]"
          : selected
            ? "border-cyan/75 shadow-[0_0_24px_rgba(14,143,163,0.16)]"
            : ""
      }`}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="flex min-w-0 items-center gap-3">
          <ViceAvatar src={creator.avatar_url} name={creator.name} className="h-10 w-10" />
          <div className="min-w-0">
            <div className="truncate font-display text-sm font-bold text-white">{creator.name}</div>
            <div className="mt-0.5 truncate font-mono text-[10px] text-muted">
              {creator.platform || "youtube"} // {creator.game_name || creator.game || "Standby"}
            </div>
          </div>
        </div>
        <Badge tone={creator.is_live ? "green" : "muted"} className="shrink-0">
          {creator.is_live ? (
            <>
              <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-green" />
              LIVE
            </>
          ) : (
            "OFFLINE"
          )}
        </Badge>
      </div>

      <div className="mt-4 h-14">
        {values.some((v) => v > 0) ? (
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={spark(values)}>
              <defs>
                <linearGradient id={gradId} x1="0" x2="0" y1="0" y2="1">
                  <stop offset="0" stopColor="var(--vice-accent)" stopOpacity="0.45" />
                  <stop offset="1" stopColor="var(--vice-accent)" stopOpacity="0" />
                </linearGradient>
              </defs>
              <Area
                type="monotone"
                dataKey="value"
                stroke="var(--vice-accent)"
                fill={`url(#${gradId})`}
                strokeWidth={2}
              />
            </AreaChart>
          </ResponsiveContainer>
        ) : (
          <div className="flex h-full items-center rounded-lg border border-dashed border-white/10 px-3 font-mono text-[10px] text-muted">
            {creator.is_live ? "Sampling chat velocity..." : "Awaiting live stream signal"}
          </div>
        )}
      </div>

      <div className="mt-3 flex items-center justify-between gap-2 font-mono text-[11px] text-muted">
        <span className="text-white/90">
          <CountUp to={Number(creator.viewers ?? 0)} duration={0.7} /> viewers
        </span>
        <WantedHeatStars
          value={creator.heat_score ?? 0}
          max={5}
          size="sm"
          live={creator.is_live}
          heatScale="score"
        />
      </div>

      <div className="mt-3.5 flex gap-2">
        {creator.is_live && onSendToCuttingRoom ? (
          <Button className="flex-1" onClick={sendLiveToCutting}>
            <Scissors size={13} /> Send to Cutting Room
          </Button>
        ) : (
          <Button
            className="flex-1"
            variant={creator.is_live ? "default" : "outline"}
            onClick={capture}
          >
            <Play size={13} /> Capture Live
          </Button>
        )}
        <Button
          variant="ghost"
          onClick={onRemove}
          aria-label={`Remove ${creator.name}`}
          className="px-2.5"
        >
          <Trash2 size={14} />
        </Button>
      </div>
    </SpotlightCard>
  );
}
