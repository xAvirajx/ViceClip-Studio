import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { Activity, Bot, Boxes, Camera, Check, ChevronRight, CircleDot, Clapperboard, Gauge, Link2, MessageCircle, Play, Plus, Radio, RefreshCw, Scissors, Send, Sparkles, Trash2, Upload, Users, Video, Zap } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Area, AreaChart, ResponsiveContainer, Tooltip, XAxis } from "recharts";
import { toast } from "sonner";
import { Badge, Button, Card, Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, Input, Progress, ScrollArea, Switch, Tabs, TabsList, TabsTrigger, Textarea } from "@/components/ui";
import { LeonidaRadarMinimap, type RadarContact } from "@/components/gta6/LeonidaRadarMinimap";
import { MissionPassedOverlay } from "@/components/gta6/MissionPassedOverlay";
import { OperativeSwitcher, type Operative } from "@/components/gta6/OperativeSwitcher";
import { ViceRadioWheel } from "@/components/gta6/ViceRadioWheel";
import { WantedHeatStars } from "@/components/gta6/WantedHeatStars";
import { cn } from "@/lib/utils";

type View = "radar" | "air" | "cutting" | "trendy" | "agents" | "garage";
type AnyRecord = Record<string, unknown>;
type Creator = { id: string | number; name: string; handle?: string; platform?: string; is_live?: boolean; viewers?: number; game?: string; game_name?: string; heat_score?: number; chat_velocity?: number[]; avatar_url?: string; subscribers?: number; channel_url?: string };
type Clip = { id?: string | number; clip_id?: string; title?: string; caption?: string; hashtags?: string; thumbnail_url?: string; video_url?: string; yt_master_url?: string; ig_clean_url?: string; music_credit_text?: string; recommended_ig_song?: string; beat_drop_offset_sec?: number; virality_score?: number; aspect_ratio?: string; status?: string };
type EditJob = { id?: string; job_id?: string; clip_id?: string; progress?: number; status?: string; output_video_url?: string; rendered_video_url?: string; video_url?: string; subtitle?: string; subtitles?: string };
type CreatorResult = { name: string; handle: string; platform: string; channel_url: string; avatar_url?: string; subscribers?: number; live?: boolean };
type Preset = AnyRecord & { id?: string; name?: string; title?: string; description?: string; accent_color?: string; framing_ratio?: string; bgm_mood?: string };

const bannerAssets: Record<View, string> = {
  radar: "/assets/gta6/jason-lucia-rooftop.jpg",
  air: "/assets/gta6/vice-city-skyline.jpg",
  cutting: "/assets/gta6/jason-lucia-lock-load.jpg",
  trendy: "/assets/gta6/leonida-keys-postcard.jpg",
  agents: "/assets/gta6/leonida-map-tactical.jpg",
  garage: "/assets/gta6/jason-lucia-beach.jpg",
};

const archetypes = [
  { id: "auto-director", label: "AUTO DIRECTOR", hint: "AI Picks Style" },
  { id: "text-behind-person", label: "@byfounders_", hint: "Text-Behind-Person" },
  { id: "16-9-beat-clutch", label: "@SOUL_REGALTOS", hint: "16:9 Beat Clutch" },
  { id: "seamless-banter", label: "@GAMERFLEETOG", hint: "Seamless Banter" },
  { id: "bw-color-hype", label: "@CARRYMINATI", hint: "B&W to Color Hype" },
  { id: "sniper-montage", label: "@SCOUTOP", hint: "Sniper Montage" },
  { id: "dark-luxury", label: "@ALEXERWN", hint: "Dark Luxury" },
  { id: "hero-words", label: "@PRVKHVR", hint: "Hero Words" },
  { id: "ambient-travel", label: "@ADRIANA_MARIA_", hint: "Ambient Travel" },
  { id: "foley-asmr", label: "@SAHAJ_7", hint: "Foley ASMR" },
  { id: "lyric-drop", label: "@EUNNNND", hint: "Lyric Drop" },
] as const;

const api = async (path: string, init?: RequestInit): Promise<AnyRecord | AnyRecord[] | null> => {
  const response = await fetch(path, {
    ...init,
    headers: init?.body instanceof FormData ? undefined : { "Content-Type": "application/json", ...(init?.headers || {}) },
  });
  let payload: AnyRecord | AnyRecord[] | null = null;
  try { payload = await response.json(); } catch { payload = null; }
  if (!response.ok) throw new Error(`${response.status} ${response.statusText}`);
  return payload;
};

const rows = (value: AnyRecord | AnyRecord[] | null, keys = ["items", "creators", "presets", "styles", "agents", "skills", "clips", "results", "reels"]): AnyRecord[] => {
  if (Array.isArray(value)) return value;
  for (const key of keys) {
    const candidate = (value as AnyRecord | null)?.[key];
    if (Array.isArray(candidate)) return candidate as AnyRecord[];
  }
  return [];
};
const spark = (values: number[] = []) => values.map((value, index) => ({ index, value }));
const safeAction = async (action: () => Promise<void>, fallback = "Request failed") => {
  try { await action(); } catch (error) { toast.error(error instanceof Error ? error.message : fallback); }
};

const nav: { id: View; label: string; icon: typeof Radio; note: string }[] = [
  { id: "radar", label: "Most Wanted", icon: Radio, note: "Stream Radar" },
  { id: "air", label: "On Air", icon: Activity, note: "24/7 Engine" },
  { id: "cutting", label: "Cutting Room", icon: Scissors, note: "Viral Editor" },
  { id: "trendy", label: "Trendy Cloner", icon: Sparkles, note: "ReelMimic" },
  { id: "agents", label: "Agents & Skills", icon: Bot, note: "Automation" },
  { id: "garage", label: "Video Garage", icon: Boxes, note: "Publish Queue" },
];

function Header({ view, hudSfx, setHudSfx, employeeOnline }: { view: View; hudSfx: boolean; setHudSfx: (value: boolean) => void; employeeOnline: boolean }) {
  const current = nav.find((item) => item.id === view)!;
  return <header className="relative z-20 flex h-[72px] shrink-0 items-center justify-between border-b border-white/10 px-7">
    <div><p className="eyebrow">{current.note} / VICECLIP NETWORK</p><h1>{current.label}</h1></div>
    <div className="flex items-center gap-3">
      <Badge tone={employeeOnline ? "green" : "muted"}><CircleDot size={11} /> 24/7 AUTOPILOT: {employeeOnline ? "ONLINE" : "STANDBY"}</Badge>
      <Badge tone="muted"><CircleDot size={11} /> WORKSPACE</Badge>
      <button type="button" onClick={() => setHudSfx(!hudSfx)} className="rounded-lg border border-white/10 px-3 py-2 font-mono text-[9px] text-muted transition hover:border-gold/50 hover:text-gold">HUD SFX: {hudSfx ? "ON" : "OFF"}</button>
      <span className="font-mono text-[11px] text-muted">IST {new Date().toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" })}</span>
      <Button variant="outline" onClick={() => window.location.reload()}><RefreshCw size={14} /> Sync</Button>
    </div>
  </header>;
}

function CommandBanner({ view }: { view: View }) {
  const bannerCopy: Record<View, { eyebrow: string; title: string; detail: string; stamp: string }> = {
    radar: { eyebrow: "MOST WANTED // LEONIDA OPS", title: "LIVE CREATOR SURVEILLANCE", detail: "Track live creators, detect spikes, and capture the moment.", stamp: "OCEAN BEACH // VICE-DALE COUNTY" },
    air: { eyebrow: "ON AIR // 24/7 ENGINE", title: "AUTONOMOUS CLIP ENGINE", detail: "Only capture verified viral spikes from the live telemetry feed.", stamp: "LEONIDA KEYS // LIVE OPS" },
    cutting: { eyebrow: "CUTTING ROOM // EDITORIAL BAY", title: "BUILD THE VIRAL CUT", detail: "Lock the archetype, radio bed, and production preset before launch.", stamp: "PORT GELLHORN // EDIT LAB" },
    trendy: { eyebrow: "TRENDY CLONER // TRAINING VAULT", title: "TRAIN THE EDITING BRAIN", detail: "Feed real references. Learn cuts. Clone the style.", stamp: "MOUNT KALAGA // BRAIN VAULT" },
    agents: { eyebrow: "AGENTS // OPERATIVE NETWORK", title: "RUN THE PRODUCTION STACK", detail: "Keep live employee telemetry and automation routing in one HUD.", stamp: "AMBROSIA // AI OPS" },
    garage: { eyebrow: "VIDEO GARAGE // PUBLISH BAY", title: "VICE CITY PUBLISH BAY", detail: "Review, schedule, and publish from one cinematic workspace.", stamp: "VICE HARBOR // VIDEO GARAGE" },
  };
  const copy = bannerCopy[view];
  return <motion.section initial={{ opacity: 0, y: -6 }} animate={{ opacity: 1, y: 0 }} className="relative h-[156px] shrink-0 overflow-hidden rounded-2xl border border-white/10 bg-[#08060E] shadow-[inset_0_0_40px_rgba(255,46,147,.07)]">
    <img src={bannerAssets[view]} alt="Official GTA 6 Jason and Lucia artwork" className="absolute inset-y-0 right-0 h-full w-[58%] object-cover object-top" />
    <div className="absolute inset-0 bg-gradient-to-r from-[#08060E] via-[#08060E]/88 to-transparent" />
    <div className="absolute inset-y-0 left-0 w-[70%] bg-gradient-to-r from-pink/10 via-cyan/5 to-transparent" />
    <motion.div className="absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-pink to-transparent" animate={{ opacity: [0.25, 0.85, 0.25] }} transition={{ duration: 2.8, repeat: Infinity }} />
    <div className="vice-scanline pointer-events-none absolute inset-0 z-[5]" />
    <div className="absolute bottom-3 right-5 z-10 flex items-center gap-2 rounded-full border border-white/15 bg-[#08060E]/75 px-3 py-1.5 font-mono text-[9px] uppercase tracking-[.16em] text-cyan backdrop-blur-md"><span className="h-1.5 w-1.5 rounded-full bg-cyan shadow-[0_0_8px_#00f0ff]" />{copy.stamp}</div>
    <div className="relative z-10 flex h-full flex-col justify-center px-7">
      <p className="font-mono text-[10px] uppercase tracking-[.32em] text-cyan">{copy.eyebrow}</p>
      <h2 className="mt-2 text-3xl font-bold tracking-tight">{copy.title}</h2>
      <p className="mt-2 max-w-md text-xs text-[#D8D2E7]/75">{copy.detail}</p>
    </div>
  </motion.section>;
}

function Sidebar({ view, setView, openSocial }: { view: View; setView: (view: View) => void; openSocial: (platform: "youtube" | "instagram") => void }) {
  const [social, setSocial] = useState<AnyRecord>({});
  const [router, setRouter] = useState<AnyRecord>({});
  const loadStatus = useCallback(async () => {
    await safeAction(async () => {
      const [socialStatus, routerStatus] = await Promise.all([api("/api/social/status"), api("/api/ai/router_status")]);
      setSocial((socialStatus as AnyRecord) || {});
      setRouter((routerStatus as AnyRecord) || {});
    });
  }, []);
  useEffect(() => { void loadStatus(); }, [loadStatus]);
  useEffect(() => { const handler = () => void loadStatus(); window.addEventListener("viceclip:social-refresh", handler); return () => window.removeEventListener("viceclip:social-refresh", handler); }, [loadStatus]);
  const connected = (key: string) => social[key] === true || (social[key] as AnyRecord | undefined)?.connected === true;
  const routerAvailable = router.available === true;
  const routerLabel = routerAvailable ? "Available" : "Offline / Check Key";
  return <aside className="flex w-[230px] shrink-0 flex-col border-r border-white/10 bg-rail/95 p-4">
    <div className="mb-9 flex items-center gap-3 border-b border-white/10 pb-5"><div className="brand-mark">V</div><div><div className="brand">VICECLIP</div><div className="mt-1 h-px w-full bg-gradient-to-r from-pink via-cyan to-transparent" /><div className="mt-1 font-mono text-[9px] tracking-[.25em] text-cyan">COMMAND CENTER</div></div></div>
    <div className="eyebrow mb-3">Navigation</div>
    <nav className="space-y-1">{nav.map((item) => { const Icon = item.icon; return <button key={item.id} type="button" onClick={() => setView(item.id)} className={`nav-item ${view === item.id ? "active" : ""}`}><Icon size={17} /><span>{item.label}</span><ChevronRight size={13} className="ml-auto opacity-40" /></button>; })}</nav>
    <div className="mt-8 eyebrow mb-3">Connections</div>
    <div className="space-y-2">
      <button type="button" onClick={() => openSocial("youtube")} className="flex w-full cursor-pointer items-center gap-2 rounded-lg border border-white/10 bg-black/10 px-3 py-2 text-[11px] text-muted transition hover:border-pink/50 hover:text-white hover:shadow-[0_0_18px_rgba(255,46,147,.12)]"><Video size={14} /><span>YouTube Shorts</span><span className={`ml-auto h-1.5 w-1.5 rounded-full ${connected("youtube") ? "bg-green shadow-[0_0_7px_#36e39b]" : "bg-amber-400 shadow-[0_0_7px_#fbbf24]"}`} /></button>
      <button type="button" onClick={() => openSocial("instagram")} className="flex w-full cursor-pointer items-center gap-2 rounded-lg border border-white/10 bg-black/10 px-3 py-2 text-[11px] text-muted transition hover:border-pink/50 hover:text-white hover:shadow-[0_0_18px_rgba(255,46,147,.12)]"><Camera size={14} /><span>Instagram Reels</span><span className={`ml-auto h-1.5 w-1.5 rounded-full ${connected("instagram") ? "bg-green shadow-[0_0_7px_#36e39b]" : "bg-amber-400 shadow-[0_0_7px_#fbbf24]"}`} /></button>
    </div>
    <div className="mt-auto space-y-3"><div className="eyebrow">AI Router</div><button type="button" onClick={() => setView("agents")} className="router-pill cursor-pointer text-left"><span className={`h-2 w-2 shrink-0 rounded-full ${routerAvailable ? "bg-green shadow-[0_0_10px_#36e39b]" : "bg-amber-400 shadow-[0_0_10px_#fbbf24]"}`} /><span className="truncate">{routerLabel}</span><Zap size={13} className="ml-auto text-gold" /></button><div className="font-mono text-[9px] text-muted">VICECLIP / OPS</div></div>
  </aside>;
}

function SocialConnector({ open, platform, onOpenChange }: { open: boolean; platform: "youtube" | "instagram"; onOpenChange: (open: boolean) => void }) {
  const [tab, setTab] = useState(platform);
  const [cookies, setCookies] = useState("");
  useEffect(() => { setTab(platform); }, [platform, open]);
  const run = (path: string, extra: AnyRecord = {}) => void safeAction(async () => {
    const result = await api(path, { method: "POST", body: JSON.stringify({ platform: tab, ...extra }) }) as AnyRecord;
    const ok = result.success === true || result.connected === true || result.ok === true;
    toast[ok ? "success" : "info"](String(result.message || (ok ? "Social connector updated" : "Connector action returned status")));
    window.dispatchEvent(new Event("viceclip:social-refresh"));
  }, "Social connector action failed");
  return <Dialog open={open} onOpenChange={onOpenChange}><DialogContent><DialogHeader><p className="eyebrow">Social Connector</p><DialogTitle>Connect publishing accounts</DialogTitle><DialogDescription>Select a platform and choose a verified login method.</DialogDescription></DialogHeader><Tabs value={tab} onValueChange={(value) => setTab(value as "youtube" | "instagram")} className="mt-5"><TabsList className="grid-cols-2"><TabsTrigger value="youtube">YouTube Shorts</TabsTrigger><TabsTrigger value="instagram">Instagram Reels</TabsTrigger></TabsList></Tabs><div className="mt-5 grid grid-cols-2 gap-3"><Button variant="outline" onClick={() => run("/api/social/import_chrome")}><Upload size={14} /> Import from Chrome</Button><Button variant="outline" onClick={() => run("/api/social/launch_login")}><Video size={14} /> Launch Desktop Login</Button><Button variant="outline" onClick={() => run("/api/social/verify_login")}><Check size={14} /> Verify Login</Button><Button variant="outline" onClick={() => run("/api/social/disconnect")}><Trash2 size={14} /> Disconnect</Button></div><div className="mt-5"><p className="eyebrow mb-2">Manual Cookie Paste</p><Textarea value={cookies} onChange={(event) => setCookies(event.target.value)} className="min-h-28" placeholder="Paste Netscape or raw cookie data..." /><Button className="mt-3 w-full" onClick={() => cookies.trim() ? run("/api/social/import_cookies", { cookies_raw: cookies.trim() }) : toast.error("Paste cookie data first.")}>Import Cookies</Button></div></DialogContent></Dialog>;
}

function Radar() {
  const [creators, setCreators] = useState<Creator[]>([]);
  const [query, setQuery] = useState("");
  const [platform, setPlatform] = useState("all");
  const [searchResults, setSearchResults] = useState<CreatorResult[]>([]);
  const [searchOpen, setSearchOpen] = useState(false);
  const [searching, setSearching] = useState(false);
  const [directUrl, setDirectUrl] = useState("");
  const [selectedCreatorId, setSelectedCreatorId] = useState("");
  const load = useCallback(async () => { const list = await api("/api/creators"); setCreators(rows(list) as unknown as Creator[]); }, []);
  useEffect(() => { void safeAction(load); }, [load]);
  useEffect(() => {
    if (!query.trim()) { setSearchOpen(false); setSearchResults([]); return; }
    const timer = window.setTimeout(() => void search(), 450);
    return () => window.clearTimeout(timer);
  }, [query, platform]);
  const search = async () => {
    if (!query.trim()) return;
    setSearching(true);
    await safeAction(async () => {
      const value = await api(`/api/creators/search?q=${encodeURIComponent(query.trim())}&platform=${encodeURIComponent(platform)}`);
      const raw = rows(value);
      const normalized = raw.map((item) => ({
        name: String(item.name || item.display_name || item.title || "Unknown Creator"),
        handle: String(item.handle || item.username || item.channel_handle || (item.name ? `@${String(item.name).replace(/\s+/g, "")}` : "@unknown")),
        platform: String(item.platform || "youtube").toLowerCase(),
        channel_url: String(item.channel_url || item.url || ""),
        avatar_url: typeof item.avatar_url === "string" ? item.avatar_url : undefined,
        subscribers: typeof item.subscribers === "number" ? item.subscribers : typeof item.subscriber_count === "number" ? item.subscriber_count : undefined,
        live: item.live === true || item.is_live === true,
      }));
      setSearchResults(normalized);
      setSearchOpen(true);
    }, "Creator search failed");
    setSearching(false);
  };
  const addCreator = async (creator: CreatorResult) => {
    await safeAction(async () => {
      const platformPayload: AnyRecord = {
        name: creator.name,
        platform: creator.platform,
        display: creator.name,
        avatar_url: creator.avatar_url,
      };
      if (creator.channel_url) {
        if (creator.platform === "youtube") platformPayload.youtube = creator.channel_url;
        if (creator.platform === "twitch") platformPayload.twitch = creator.channel_url;
        if (creator.platform === "kick") platformPayload.kick = creator.channel_url;
      }
      const result = await api("/api/creators/add", { method: "POST", body: JSON.stringify({
        ...platformPayload,
      }) });
      setCreators(rows(result) as unknown as Creator[]);
      setSearchOpen(false);
      setSearchResults([]);
      setQuery("");
      toast.success(`${creator.name} confirmed and added`);
    }, "Creator could not be added");
  };
  const addDirectUrl = () => void safeAction(async () => {
    if (!directUrl.trim()) { toast.error("Paste an exact creator URL."); return; }
    const selectedPlatform = platform === "all" ? "youtube" : platform;
    const result = await api("/api/creators/add", { method: "POST", body: JSON.stringify({ name: directUrl.trim(), platform: selectedPlatform, [selectedPlatform]: directUrl.trim() }) });
    setCreators(rows(result) as unknown as Creator[]);
    setDirectUrl("");
    toast.success("Exact creator URL added");
  }, "Exact URL could not be added");
  const scan = () => void safeAction(async () => { await api("/api/creators"); await load(); toast.success("Creator radar synced"); }, "Radar sync failed");
  const radarContacts: RadarContact[] = creators.map((creator) => ({ id: String(creator.id), name: creator.name, heat: creator.heat_score, isLive: creator.is_live }));
  return <ViewFrame title="Live creator surveillance" className="flex h-full min-h-0 flex-col gap-4" action={<Button onClick={scan}><Radio size={14} /> Scan Live</Button>}><CommandBanner view="radar" /><div className="relative z-20 grid shrink-0 grid-cols-[1.4fr_.8fr] gap-3"><Card className="mt-0 p-3"><div className="flex gap-2"><div className="relative flex-1"><Input value={query} onChange={(event) => setQuery(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter") void search(); if (event.key === "Escape") setSearchOpen(false); }} placeholder="Search live creators, handles, or channels..." /><AnimatePresence>{searchOpen && <motion.div initial={{ opacity: 0, y: -4 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -4 }} className="absolute left-0 right-0 top-[46px] z-30 max-h-[360px] overflow-y-auto rounded-xl border border-pink/50 bg-[#110C1D]/98 p-2 shadow-[0_20px_60px_rgba(0,0,0,.65),0_0_30px_rgba(255,46,147,.12)] backdrop-blur-xl">
      {searching ? <div className="p-5 text-center text-xs text-muted">Searching live platforms...</div> : searchResults.length ? searchResults.map((creator, index) => <div key={`${creator.channel_url}-${index}`} className="flex items-center gap-3 rounded-lg border border-transparent p-3 transition hover:border-white/10 hover:bg-white/[0.03]"><div className="avatar h-10 w-10 shrink-0 overflow-hidden">{creator.avatar_url ? <img src={creator.avatar_url} alt="" className="h-full w-full object-cover" /> : creator.name.slice(0, 1).toUpperCase()}</div><div className="min-w-0 flex-1"><div className="truncate text-sm font-bold">{creator.name}</div><div className="mt-1 flex flex-wrap items-center gap-2 font-mono text-[9px] text-muted"><Badge tone={creator.platform === "youtube" ? "pink" : creator.platform === "twitch" ? "cyan" : "gold"}>{creator.platform}</Badge><span>{creator.handle}</span>{creator.subscribers !== undefined && <span>{creator.subscribers.toLocaleString()} subscribers</span>}{creator.live && <Badge tone="green">LIVE</Badge>}</div></div><Button onClick={() => void addCreator(creator)}><Plus size={13} /> Confirm Add</Button></div>) : <div className="p-5 text-center text-xs text-muted">No matching creators found.</div>}
      <div className="mt-2 border-t border-white/10 px-2 pt-3"><p className="mb-2 text-[10px] text-muted">Can't find channel? Add exact URL directly</p><div className="flex gap-2"><Input value={directUrl} onChange={(event) => setDirectUrl(event.target.value)} placeholder="https://youtube.com/@channel" /><Button variant="outline" onClick={addDirectUrl}>Add URL</Button></div></div>
    </motion.div>}</AnimatePresence></div><select value={platform} onChange={(event) => setPlatform(event.target.value)} className="select w-32" aria-label="Platform filter"><option value="all">All</option><option value="youtube">YouTube</option><option value="twitch">Twitch</option><option value="kick">Kick</option></select><Button onClick={() => void search()}><Plus size={14} /> Search</Button></div></Card><LeonidaRadarMinimap contacts={radarContacts} onSelect={setSelectedCreatorId} /></div><ScrollArea className="z-10 mt-0 min-h-0 flex-1 overflow-y-auto pr-1 pb-16"><div className="grid grid-cols-2 gap-4 xl:grid-cols-3">{creators.map((creator, index) => <CreatorCard key={creator.id || index} creator={creator} selected={String(creator.id) === selectedCreatorId} onRemove={() => void safeAction(async () => { await api(`/api/creators/${encodeURIComponent(String(creator.id))}`, { method: "DELETE" }); await load(); toast.success("Creator removed"); }, "Creator could not be removed")} />)}{creators.length === 0 && <Empty icon={<Users />} title="No creators monitored" detail="Search and confirm a creator to begin scanning live platforms." />}</div></ScrollArea></ViewFrame>;
}

function CreatorCard({ creator, onRemove, selected = false }: { creator: Creator; onRemove: () => void; selected?: boolean }) {
  const values = creator.chat_velocity || [];
  const capture = () => void safeAction(async () => { if (!creator.is_live) { toast.info("This creator is offline. Capture is available when the stream is live."); return; } await api("/api/clipper/capture", { method: "POST", body: JSON.stringify({ creator_id: creator.id, duration: 45 }) }); toast.success("Capture requested"); }, "Capture request failed");
  return <motion.div whileHover={{ y: -3 }}><Card className={`group overflow-hidden p-4 ${selected ? "border-cyan/70 shadow-[0_0_24px_rgba(0,240,255,.12)]" : ""}`}><div className="flex items-start justify-between"><div className="flex items-center gap-3"><div className="avatar h-10 w-10 overflow-hidden">{creator.avatar_url ? <img src={creator.avatar_url} alt="" className="h-full w-full object-cover" /> : creator.name?.slice(0, 1).toUpperCase() || "?"}</div><div><div className="font-bold">{creator.name}</div><div className="font-mono text-[10px] uppercase text-muted">{creator.handle || creator.platform || "youtube"} / {creator.game_name || creator.game || "Live stream"}</div></div></div><Badge tone={creator.is_live ? "green" : "muted"}>{creator.is_live ? "ON AIR" : "OFFLINE"}</Badge></div><div className="mt-5 h-16">{values.length ? <ResponsiveContainer width="100%" height="100%"><AreaChart data={spark(values)}><defs><linearGradient id={`s${creator.id}`} x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor="#ff2e93" stopOpacity=".4" /><stop offset="1" stopColor="#ff2e93" stopOpacity="0" /></linearGradient></defs><Area type="monotone" dataKey="value" stroke="#ff2e93" fill={`url(#s${creator.id})`} strokeWidth={2} /></AreaChart></ResponsiveContainer> : <div className="flex h-full items-center text-[10px] text-muted">No live velocity data</div>}  </div><div className="mt-2 flex items-center justify-between font-mono text-[10px] text-muted"><span>{creator.viewers ?? 0} viewers</span><WantedHeatStars value={creator.heat_score ?? 0} max={5} size="sm" live={creator.is_live} heatScale="score" /></div><div className="mt-4 flex gap-2"><Button className="flex-1" onClick={capture}><Play size={13} /> Capture Live</Button><Button variant="ghost" onClick={onRemove}><Trash2 size={14} /></Button></div></Card></motion.div>;
}

function OnAir() {
  const [status, setStatus] = useState<AnyRecord>({});
  const [auto, setAuto] = useState(() => localStorage.getItem("viceclip:auto-pilot") === "true");
  const [threshold, setThreshold] = useState(() => Number(localStorage.getItem("viceclip:red-line") || 2.5));
  const [cap, setCap] = useState(() => Number(localStorage.getItem("viceclip:daily-cap") || 10));
  const [missionOpen, setMissionOpen] = useState(false);
  useEffect(() => {
    const load = async () => { const value = await api("/api/clipper/status"); setStatus((value as AnyRecord) || {}); };
    void safeAction(load);
    const timer = window.setInterval(() => void safeAction(load), 5000);
    return () => window.clearInterval(timer);
  }, []);
  const spikes = Array.isArray(status.chat_velocity) ? status.chat_velocity as number[] : [];
  const stars = Math.max(0, Math.min(5, Number(status.hype_stars || 0)));
  const updateAuto = (value: boolean) => { setAuto(value); localStorage.setItem("viceclip:auto-pilot", String(value)); };
  const updateThreshold = (value: number) => { setThreshold(value); localStorage.setItem("viceclip:red-line", String(value)); };
  const updateCap = (value: number) => { setCap(value); localStorage.setItem("viceclip:daily-cap", String(value)); };
  const captureNow = () => void safeAction(async () => {
    await api("/api/clipper/capture", { method: "POST", body: JSON.stringify({ duration: 45 }) });
    setMissionOpen(true);
    toast.success("Capture request sent");
  }, "Capture request failed");
  return <ViewFrame title="24/7 autonomous clipper" action={<Button onClick={captureNow}><Zap size={14} /> Capture Live Now</Button>}><CommandBanner view="air" /><div className="mt-4 grid flex-1 grid-cols-[1.4fr_1fr] gap-4 overflow-y-auto pb-16"><Card className="p-5"><div className="flex items-center justify-between"><div><div className="eyebrow">Auto-Pilot Gatekeeper</div><p className="mt-1 text-muted">Only capture verified viral spikes.</p></div><Switch checked={auto} onCheckedChange={updateAuto} /></div><div className="mt-8 flex items-end justify-between"><div><div className="eyebrow">Wanted Level Hype</div><div className="mt-2"><WantedHeatStars value={stars} max={5} /></div></div><div className="text-right font-mono text-3xl text-gold">{stars}<span className="text-base text-muted">/5</span></div></div><div className="mt-8 border-t border-white/10 pt-4"><div className="mb-2 flex justify-between text-xs"><span>Red Clip Line</span><span className="font-mono text-pink">{threshold.toFixed(1)}x</span></div><input type="range" min="0" max="10" step=".1" value={threshold} onChange={(event) => updateThreshold(Number(event.target.value))} className="range" /></div><div className="mt-5 flex items-center justify-between"><span className="text-xs text-muted">Daily capture cap</span><Input type="number" value={cap} onChange={(event) => updateCap(Number(event.target.value))} className="w-24 text-right" /></div></Card><Card className="p-5"><div className="eyebrow">Chat Velocity / min</div>{spikes.length ? <div className="mt-5 h-56"><ResponsiveContainer width="100%" height="100%"><AreaChart data={spark(spikes)}><XAxis dataKey="index" hide /><Tooltip contentStyle={{ background: "#110d1b", border: "1px solid #30253f" }} /><Area dataKey="value" stroke="#00f0ff" fill="#00f0ff" fillOpacity=".12" /></AreaChart></ResponsiveContainer></div> : <Empty icon={<MessageCircle />} title="Waiting for live chat" detail="Velocity data will appear when the engine detects activity." />}</Card></div><MissionPassedOverlay open={missionOpen} title="Capture queued" detail="The live clipper accepted a 45 second capture request." onDismiss={() => setMissionOpen(false)} /></ViewFrame>;
}

function Cutting() {
  const [url, setUrl] = useState("");
  const [presets, setPresets] = useState<Preset[]>([]);
  const [preset, setPreset] = useState(() => localStorage.getItem("viceclip:selected-preset") || "");
  const [progress, setProgress] = useState(0);
  const [subtitle, setSubtitle] = useState("");
  const [ratio, setRatio] = useState("Auto");
  const [bgm, setBgm] = useState(true);
  const [sfx, setSfx] = useState(true);
  const [musicChannel, setMusicChannel] = useState(() => localStorage.getItem("viceclip:radio") || "phonk");
  const [jobId, setJobId] = useState("");
  const [clipId, setClipId] = useState("");
  const [previewUrl, setPreviewUrl] = useState("");
  useEffect(() => {
    const handler = (event: Event) => { const style = (event as CustomEvent<AnyRecord>).detail; if (style?.recommended_preset) { setPreset(String(style.recommended_preset)); localStorage.setItem("viceclip:selected-preset", String(style.recommended_preset)); } };
    window.addEventListener("viceclip:apply-style", handler);
    void safeAction(async () => { const value = await api("/api/presets"); setPresets(rows(value) as Preset[]); });
    return () => window.removeEventListener("viceclip:apply-style", handler);
  }, []);
  useEffect(() => {
    if (!jobId) return;
    const timer = window.setInterval(() => void safeAction(async () => { const value = await api("/api/jobs"); const jobs = rows(value, ["jobs"]); const job = jobs.find((item) => String(item.id || item.job_id || "") === jobId) as EditJob | undefined; if (!job) return; if (typeof job.progress === "number") setProgress(job.progress); const output = job.output_video_url || job.rendered_video_url || job.video_url; if (output) setPreviewUrl(output); if (job.subtitle || job.subtitles) setSubtitle(job.subtitle || job.subtitles || ""); if (job.status === "completed" || job.progress === 100) window.clearInterval(timer); }), 5000);
    return () => window.clearInterval(timer);
  }, [jobId]);
  const start = () => void safeAction(async () => {
    if (!url.trim()) { toast.error("Paste a YouTube URL or choose a local video."); return; }
    if (!preset) { toast.error("Select an editing preset."); return; }
    setProgress(10); setPreviewUrl("");
    const result = await api("/api/cutting_room/start", { method: "POST", body: JSON.stringify({ url: url.trim(), preset, aspect_ratio: ratio, bgm, sfx }) });
    const payload = (result as AnyRecord) || {};
    setJobId(String(payload.job_id || ""));
    setClipId(String(payload.clip_id || ""));
    setProgress(Number(payload.progress || 25));
    toast.success("Cutting room job started");
  }, "Cutting room could not start");
  const render = () => void safeAction(async () => { if (!subtitle.trim()) { toast.error("Enter subtitle text before re-rendering."); return; } await api("/api/cutting_room/render", { method: "POST", body: JSON.stringify({ clip_id: clipId || undefined, subtitle: subtitle.trim() }) }); toast.success("Re-render queued"); }, "Re-render failed");
  const selectMusic = (channel: string) => {
    setMusicChannel(channel);
    localStorage.setItem("viceclip:radio", channel);
    setBgm(channel !== "off");
  };
  const visiblePresets = presets.slice(0, 16);
  const [selectedArchetype, setSelectedArchetype] = useState("auto-director");
  const stages = ["Hook Teaser", "Dead-Air Cut", "Smart Ratio", "Aligned Captions", "FX & Audio Mix", "Thumbnail"];
  return <ViewFrame title="Live viral editor" action={<Button onClick={start}><Clapperboard size={14} /> Start Edit</Button>}><CommandBanner view="cutting" /><div className="grid min-h-0 flex-1 grid-cols-[1fr_1.2fr] gap-4 overflow-y-auto pb-16"><Card className="space-y-5 p-5"><div><div className="eyebrow mb-2">Source / YouTube URL or local MP4</div><div className="flex gap-2"><Input value={url} onChange={(event) => setUrl(event.target.value)} placeholder="Paste a YouTube URL..." /><label className="cursor-pointer"><input type="file" accept=".mp4,video/mp4" className="hidden" onChange={(event) => { const file = event.target.files?.[0]; if (file) { setUrl(file.name); toast.success(`Local source selected: ${file.name}`); } }} /><span className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-line text-muted hover:border-cyan hover:text-cyan" aria-label="Upload local video"><Upload size={14} /></span></label></div></div><div><div className="eyebrow mb-2">Auto Director / Viral Archetype</div><div className="grid grid-cols-2 gap-2 md:grid-cols-3">{archetypes.map((archetype) => <button key={archetype.id} type="button" title={archetype.hint} onClick={() => setSelectedArchetype(archetype.id)} aria-pressed={selectedArchetype === archetype.id} className={`rounded-lg border px-2 py-2 text-left text-[10px] transition ${selectedArchetype === archetype.id ? "border-gold/70 bg-gold/10 text-gold" : "border-white/10 text-muted hover:border-cyan/50 hover:text-white"}`}><span className="block truncate font-bold">{archetype.label}</span><span className="mt-1 block truncate font-mono text-[8px] text-muted">{archetype.hint}</span></button>)}</div></div><div><div className="flex items-center justify-between"><div className="eyebrow mb-2">Editing Style Preset</div><span className="font-mono text-[9px] text-muted">{presets.length ? `${visiblePresets.length}/16 live` : "API fallback / waiting"}</span></div><div className="grid grid-cols-2 gap-2">{Array.from({ length: 16 }, (_, index) => { const item = visiblePresets[index]; const id = item ? String(item.id || item.name || index) : ""; const label = item ? String(item.name || item.title || `Preset ${index + 1}`) : `Preset ${String(index + 1).padStart(2, "0")}`; return <button key={id || index} type="button" title={item ? String(item.description || item.caption_style || item.name || "") : "Waiting for preset API"} disabled={!item} aria-pressed={Boolean(item && preset === id)} onClick={() => { if (!item) return; setPreset(id); localStorage.setItem("viceclip:selected-preset", id); }} className={`min-w-0 rounded-lg border px-2 py-2 text-left text-[10px] transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan ${item && preset === id ? "border-pink/70 bg-pink/15 text-pink" : item ? "border-line text-muted hover:border-cyan/60 hover:text-white" : "cursor-not-allowed border-white/5 text-muted/50"}`}><span className="block truncate">{label}</span>{item?.bgm_mood && <span className="mt-1 block truncate font-mono text-[8px] uppercase text-muted">{String(item.bgm_mood)}</span>}</button>; })}</div></div><div><div className="eyebrow mb-2">Aspect Ratio</div><div className="flex flex-wrap gap-2">{["Auto", "9:16 Face", "9:16 Split", "4:3 Framed", "1:1 Framed"].map((item) => <Button key={item} variant={ratio === item ? "default" : "outline"} onClick={() => setRatio(item)}>{item}</Button>)}</div></div><ViceRadioWheel value={musicChannel} onChange={selectMusic} /><div className="flex gap-5"><label className="flex items-center gap-2 text-xs"><Switch checked={bgm} onCheckedChange={setBgm} /> BGM</label><label className="flex items-center gap-2 text-xs"><Switch checked={sfx} onCheckedChange={setSfx} /> SFX</label></div><div><div className="mb-2 flex justify-between text-xs"><span>Pipeline</span><span className="font-mono text-cyan">{progress}%</span></div><Progress value={progress} /><div className="mt-3 grid grid-cols-3 gap-2">{stages.map((stage, index) => <div key={stage} className={`rounded border p-2 text-[10px] ${progress >= (index + 1) * 16 ? "border-cyan/50 text-cyan" : "border-line text-muted"}`}>{String(index + 1).padStart(2, "0")} / {stage}</div>)}</div></div></Card><Card className="p-5"><div className="eyebrow mb-3">Preview / Word-Locked Captions</div><div className="relative flex aspect-video items-center justify-center rounded-lg border border-line bg-black/40">{previewUrl ? <video controls className="max-h-full max-w-full" src={previewUrl} /> : <><Play className="mx-auto mb-2 opacity-30" /><span className="absolute mt-12 text-xs text-muted">Preview appears after processing</span></>}</div><Textarea value={subtitle} onChange={(event) => setSubtitle(event.target.value)} placeholder="Edit word-locked subtitle text..." className="mt-4 min-h-24" /><Button variant="outline" className="mt-3" onClick={render}><Scissors size={14} /> Save & Re-Render</Button></Card></div></ViewFrame>;
}

function Trendy() {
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
  const styleTags = ["Phonk", "Meme Chaos", "GTA 6", "Fast Cuts", "Hype Hooks", "Zoom Hits", "Clean Subtitles"];
  const loadStyles = useCallback(async () => { const value = await api("/api/style_ref/list"); setStyles(rows(value)); }, []);
  const loadBrain = useCallback(async () => {
    await safeAction(async () => {
      const value = await api("/api/brain/summary") as AnyRecord;
      setBrain(value || {});
      setFedItems(rows(value, ["items", "reels", "references"]));
      setAutoBrain(value?.auto_apply === true || value?.enabled === true);
    }, "Editing Brain telemetry unavailable");
  }, []);
  useEffect(() => { void loadStyles(); void loadBrain(); }, [loadStyles, loadBrain]);
  const analyze = () => void safeAction(async () => {
    if (!url.trim()) { toast.error("Paste a Reel, Shorts, or TikTok URL."); return; }
    await api("/api/style_ref/analyze_link", { method: "POST", body: JSON.stringify({ url: url.trim() }) });
    await loadStyles(); setUrl(""); toast.success("Style reference analyzed");
  }, "Style analysis failed");
  const uploadReference = async (file: File) => {
    await safeAction(async () => {
      const form = new FormData();
      form.append("file", file);
      const result = await api("/api/brain/upload", { method: "POST", body: form }) as AnyRecord;
      const ingested = typeof result.ingested === "number" ? result.ingested : 1;
      toast.success(`${ingested} reference reel ingested`);
      await loadBrain();
    }, "Reference reel upload failed");
  };
  const feedBulk = () => void safeAction(async () => {
    const urls = bulkUrls.split(/\r?\n/).map((item) => item.trim()).filter(Boolean);
    if (!urls.length) { toast.error("Paste at least one Reel or Shorts URL."); return; }
    const archetype = archetypes.find((item) => item.id === selectedArchetype);
    const result = await api("/api/brain/feed_bulk", { method: "POST", body: JSON.stringify({ urls, style_tags: tags, direction: [archetype?.label, direction.trim()].filter(Boolean).join(" — ") }) }) as AnyRecord;
    const ingested = typeof result.ingested === "number" ? result.ingested : urls.length;
    toast.success(`Editing Brain fed ${ingested} reference reel${ingested === 1 ? "" : "s"}`);
    setBulkUrls(""); await loadBrain();
  }, "Bulk brain feed failed");
  const toggleBrain = (value: boolean) => void safeAction(async () => {
    setAutoBrain(value);
    await api("/api/brain/toggle", { method: "POST", body: JSON.stringify({ enabled: value, auto_apply: value }) });
    toast.success(value ? "Brain DNA auto-apply enabled" : "Brain DNA auto-apply disabled");
    await loadBrain();
  }, "Brain toggle failed");
  const removeBrainItem = (id: string | number) => void safeAction(async () => {
    await api(`/api/brain/item/${encodeURIComponent(String(id))}`, { method: "DELETE" });
    await loadBrain();
    toast.success("Reference reel removed");
  }, "Could not remove reference reel");
  const learnedRules = rows(brain, ["active_rules", "learned_rules", "rules"]);
  return <ViewFrame title="Editing Brain + ReelMimic" action={<Button onClick={analyze}><Sparkles size={14} /> Analyze 1 Reel</Button>}><CommandBanner view="trendy" /><ScrollArea className="mt-4 flex-1"><div className="space-y-5 pb-16"><Card className="p-5"><div className="flex flex-wrap items-end justify-between gap-3"><div><p className="eyebrow">Top Tier / Training Vault</p><h2 className="mt-1">Bulk Reel Dump</h2></div><Badge tone="pink">{bulkUrls.split(/\r?\n/).filter((item) => item.trim()).length} URLs queued</Badge></div><div className="mt-4 grid grid-cols-[1fr_1fr] gap-4"><div><p className="eyebrow mb-2">Paste URL batch</p><Textarea value={bulkUrls} onChange={(event) => setBulkUrls(event.target.value)} className="min-h-44" placeholder={"Paste 5, 10, or 20+ trendy Instagram Reel / YouTube Shorts / TikTok URLs — one per line — to train VICECLIP's Editing Brain..."} /></div><label onDragOver={(event) => { event.preventDefault(); setDragging(true); }} onDragLeave={() => setDragging(false)} onDrop={(event) => { event.preventDefault(); setDragging(false); const file = event.dataTransfer.files[0]; if (file) void uploadReference(file); }} className={`flex min-h-44 cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed p-5 text-center transition ${dragging ? "border-cyan bg-cyan/10" : "border-pink/35 bg-black/20 hover:border-pink/70"}`}><Upload size={24} className="text-pink" /><span className="mt-3 text-sm font-bold">Drag & drop .mp4 reference reels</span><span className="mt-1 text-xs text-muted">or click to choose a file</span><input type="file" accept=".mp4,video/mp4" className="hidden" onChange={(event) => { const file = event.target.files?.[0]; if (file) void uploadReference(file); }} /></label></div><div className="mt-4"><p className="eyebrow mb-2">Style DNA</p><div className="flex flex-wrap gap-2">{styleTags.map((tag) => <button type="button" key={tag} onClick={() => setTags((current) => current.includes(tag) ? current.filter((item) => item !== tag) : [...current, tag])} className={`cursor-pointer rounded-full border px-3 py-2 text-[11px] transition ${tags.includes(tag) ? "border-pink/60 bg-pink/15 text-pink shadow-[0_0_16px_rgba(255,46,147,.12)]" : "border-white/10 bg-black/20 text-muted hover:border-cyan/50"}`}>{tag}</button>)}</div></div><div className="mt-4"><div className="mb-2 flex items-center justify-between"><p className="eyebrow">Hook archetype</p><span className="font-mono text-[9px] text-muted">{selectedArchetype ? "locked" : "optional"}</span></div><div className="grid grid-cols-2 gap-2 md:grid-cols-5">{archetypes.map((archetype) => <button key={archetype.id} type="button" onClick={() => setSelectedArchetype((current) => current === archetype.id ? "" : archetype.id)} aria-pressed={selectedArchetype === archetype.id} className={`rounded-lg border px-2 py-2 text-left transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan ${selectedArchetype === archetype.id ? "border-cyan/70 bg-cyan/10 text-cyan" : "border-white/10 bg-black/20 text-muted hover:border-pink/60 hover:text-white"}`}><span className="block truncate text-[10px] font-bold">{archetype.label}</span><span className="mt-1 block text-[9px] leading-tight text-muted">{archetype.hint}</span></button>)}</div></div><div className="mt-4 grid grid-cols-[1fr_auto] gap-3"><Input value={direction} onChange={(event) => setDirection(event.target.value)} placeholder="Optional direction: tighter hooks, louder drops, GTA chaos..." /><Button onClick={feedBulk}><Sparkles size={14} /> Feed Editing Brain</Button></div></Card><Card className="p-5"><div className="flex flex-wrap items-center justify-between gap-4"><div><p className="eyebrow">Editing Brain DNA Telemetry</p><h3 className="mt-1">Learned reference profile</h3></div><label className="flex items-center gap-3 text-xs"><span className="text-muted">Auto-Apply Brain DNA to All Edits</span><Switch checked={autoBrain} onCheckedChange={toggleBrain} /></label></div><div className="mt-4 grid grid-cols-4 gap-3"><div className="rounded-lg border border-white/10 bg-black/20 p-3"><p className="eyebrow">Reels Fed</p><p className="mt-2 text-2xl font-bold">{String(brain.reels_fed ?? brain.total_reels ?? fedItems.length ?? 0)}</p></div><div className="rounded-lg border border-white/10 bg-black/20 p-3"><p className="eyebrow">Learned Cut Pace</p><p className="mt-2 text-2xl font-bold">{String(brain.cut_pace_sec ?? brain.learned_cut_pace ?? "—")}<span className="ml-1 text-xs text-muted">s</span></p></div><div className="rounded-lg border border-white/10 bg-black/20 p-3"><p className="eyebrow">Preferred Hook</p><p className="mt-2 text-lg font-bold">{String(brain.preferred_hook_window ?? brain.hook_window ?? "—")}</p></div><div className="rounded-lg border border-white/10 bg-black/20 p-3"><p className="eyebrow">Active Learned Rules</p><div className="mt-2 flex max-h-16 flex-wrap gap-1 overflow-y-auto">{learnedRules.length ? learnedRules.map((rule, index) => <Badge key={index} tone="cyan">{String(rule.name || rule.rule || rule)}</Badge>) : <span className="text-xs text-muted">No rules learned</span>}</div></div></div>{fedItems.length > 0 && <div className="mt-4"><p className="eyebrow mb-2">Fed Reference Reels</p><ScrollArea className="h-32 rounded-lg border border-white/10 p-2"><div className="space-y-2">{fedItems.map((item, index) => <div key={String(item.id || index)} className="flex items-center gap-3 rounded-md bg-black/20 p-2"><Video size={14} className="text-pink" /><span className="flex-1 truncate text-xs">{String(item.title || item.name || item.url || `Reference ${index + 1}`)}</span><Button variant="ghost" onClick={() => removeBrainItem(String(item.id || index))}><Trash2 size={13} /></Button></div>)}</div></ScrollArea></div>}</Card><Card className="p-5"><div className="flex items-center justify-between"><div><p className="eyebrow">Bottom Tier / Instant 1-Reel Cloner</p><h2 className="mt-1">ReelMimic</h2></div></div><div className="mt-4 flex gap-2"><Link2 className="mt-2 shrink-0 text-cyan" size={16} /><Input value={url} onChange={(event) => setUrl(event.target.value)} onKeyDown={(event) => event.key === "Enter" && analyze()} placeholder="Instagram Reel / YouTube Shorts / TikTok URL" /><Button onClick={analyze}><Sparkles size={14} /> Analyze</Button></div><div className="mt-5 grid grid-cols-3 gap-4">{styles.map((style, index) => <Card key={String(style.id || index)} className="p-5"><Badge tone="pink">CLONED STYLE</Badge><h3 className="mt-4">{String(style.name || style.title || `Reference ${index + 1}`)}</h3><div className="mt-4 space-y-2 text-xs text-muted"><p>Cut pacing: <strong className="text-white">{String(style.pacing || "—")}</strong></p><p>Color vibe: <strong className="text-white">{String(style.color_grading || "—")}</strong></p><p>Caption style: <strong className="text-white">{String(style.caption_style || "—")}</strong></p></div><Button className="mt-5 w-full" onClick={() => { const recommended = String(style.recommended_preset || ""); if (recommended) localStorage.setItem("viceclip:selected-preset", recommended); window.dispatchEvent(new CustomEvent("viceclip:apply-style", { detail: style })); toast.success("Applied to Cutting Room"); }}><Scissors size={13} /> Apply to Cutting Room</Button></Card>)}{styles.length === 0 && <Empty icon={<Sparkles />} title="No cloned styles yet" detail="Analyze a viral reference link to build your style library." />}</div></Card></div></ScrollArea></ViewFrame>;
}

function Agents() {
  const [agents, setAgents] = useState<AnyRecord[]>([]);
  const [skills, setSkills] = useState<AnyRecord[]>([]);
  const [router, setRouter] = useState<AnyRecord>({});
  const [n8n, setN8n] = useState<AnyRecord>({});
  const [mode, setMode] = useState<"builtin" | "n8n">("builtin");
  const [n8nUrl, setN8nUrl] = useState("");
  const [operativeMode, setOperativeMode] = useState<"lucia" | "jason">("lucia");
  const [selectedOperativeId, setSelectedOperativeId] = useState("");
  const [employee, setEmployee] = useState<AnyRecord>({});
  const [android, setAndroid] = useState<AnyRecord>({});
  const [missionOpen, setMissionOpen] = useState(false);
  const load = useCallback(async () => {
    const results = await Promise.allSettled([
      api("/api/agents/status"),
      api("/api/skills/list"),
      api("/api/ai/router_status"),
      api("/api/n8n/config"),
      api("/api/employee/status"),
      api("/api/android/status"),
    ]);
    const valueAt = (index: number) => results[index].status === "fulfilled" ? results[index].value : null;
    const a = valueAt(0);
    const s = valueAt(1);
    const r = valueAt(2);
    const n = valueAt(3);
    const e = valueAt(4);
    const ad = valueAt(5);
    setAgents(rows(a)); setSkills(rows(s)); setRouter((r as AnyRecord) || {});
    const config = (n as AnyRecord) || {};
    setN8n(config);
    setN8nUrl(String(config.n8n_webhook_url || ""));
    setMode(config.auto_dispatch === true ? "n8n" : "builtin");
    setEmployee((e as AnyRecord) || {});
    setAndroid((ad as AnyRecord) || {});
  }, []);
  useEffect(() => { void safeAction(load); const timer = window.setInterval(() => void safeAction(load), 5000); return () => window.clearInterval(timer); }, [load]);
  const employeeEnabled = employee.enabled === true;
  const toggleEmployee = (enabled: boolean) => void safeAction(async () => {
    const result = await api("/api/employee/toggle", { method: "POST", body: JSON.stringify({
      enabled,
      auto_publish: employee.auto_publish,
      publish_mode: employee.publish_mode,
      dry_run: employee.dry_run,
    }) }) as AnyRecord;
    setEmployee(result);
    toast.success(enabled ? "24/7 AI Employee online" : "AI Employee switched to standby");
  }, "Employee toggle failed");
  const updateEmployee = (patch: AnyRecord) => void safeAction(async () => {
    const result = await api("/api/employee/toggle", { method: "POST", body: JSON.stringify({
      enabled: employee.enabled,
      auto_publish: employee.auto_publish,
      publish_mode: employee.publish_mode,
      dry_run: employee.dry_run,
      ...patch,
    }) }) as AnyRecord;
    setEmployee(result);
  }, "Employee configuration failed");
  const androidConnected = android.connected === true || android.adb_connected === true || android.usb_connected === true;
  const deviceModel = String(android.model || android.device_model || android.product || "No ADB device");
  const battery = typeof android.battery === "number" ? android.battery : Number(android.battery_percent ?? 0);
  const dryRunAndroid = () => void safeAction(async () => {
    const clipId = String(android.last_clip_id || android.clip_id || "test_clip");
    const result = await api("/api/android/publish", { method: "POST", body: JSON.stringify({ clip_id: clipId, dry_run: true, caption: "VICECLIP Android IG dry-run", song_query: "Bling-Bang-Bang-Born", beat_drop_offset_sec: 2.5 }) }) as AnyRecord;
    setMissionOpen(result.ok === true || result.success === true);
    toast[result.ok === true || result.success === true ? "success" : "info"](String(result.message || result.error || "Android IG dry-run completed"));
  }, "Android dry-run failed");
  const phoneBoxAdbTest = () => void safeAction(async () => {
    const result = await api("/api/phonebox/action/adb_test", { method: "POST", body: JSON.stringify({}) }) as AnyRecord;
    toast[result.ok === true ? "success" : "info"](String(result.message || "PhoneBox ADB test dispatched"));
  }, "PhoneBox action failed");
  const testN8n = () => void safeAction(async () => {
    const result = await api("/api/n8n/test", { method: "POST", body: JSON.stringify({ n8n_webhook_url: n8nUrl }) }) as AnyRecord | null;
    if (result?.reachable) toast.success(String(result.message || "n8n workflow reachable")); else toast.info(String(result?.error || result?.details || "n8n is unavailable"));
  }, "n8n test failed");
  const saveMode = (nextMode: "builtin" | "n8n") => void safeAction(async () => {
    setMode(nextMode);
    await api("/api/n8n/config", { method: "POST", body: JSON.stringify({ n8n_webhook_url: n8nUrl, auto_dispatch: nextMode === "n8n" }) });
    await load();
    toast.success(nextMode === "builtin" ? "Built-In VICECLIP Automation activated" : "External n8n automation activated");
  }, "Automation mode could not be saved");
  const routerAvailable = router.available === true;
  const operativeRoster: Operative[] = agents.map((agent, index) => ({ id: String(agent.id || index), name: String(agent.name || agent.id || `Operative ${index + 1}`), status: String(agent.status || (agent.active ? "running" : "idle")), active: agent.active === true }));
  return <ViewFrame title="Autonomous production stack">
    <CommandBanner view="agents" />
    <div className="grid min-h-0 flex-1 grid-cols-2 gap-4 overflow-y-auto pb-16">
      <Card className="p-5">
        <div className="eyebrow">Agents / Live status</div>
        <div className="mt-4"><OperativeSwitcher mode={operativeMode} onModeChange={setOperativeMode} operatives={operativeRoster} selectedId={selectedOperativeId} onSelect={setSelectedOperativeId} /></div>
        <Card className="mt-4 border-cyan/20 p-4">
          <div className="flex items-start justify-between gap-3">
            <div>
              <p className="eyebrow">24/7 AI Employee</p>
              <h3 className="mt-1">24/7 AUTOPILOT: {employeeEnabled ? "ONLINE" : "STANDBY"}</h3>
              <p className="mt-2 min-h-8 text-xs text-muted">{String(employee.current_state || "Waiting for employee telemetry")}</p>
            </div>
            <Switch checked={employeeEnabled} onCheckedChange={toggleEmployee} />
          </div>
          <div className="mt-4 grid grid-cols-2 gap-3">
            <div className="rounded-lg border border-white/10 p-3"><p className="eyebrow">Publish mode</p><select className="select mt-2 w-full" value={String(employee.publish_mode || "android_adb")} onChange={(event) => updateEmployee({ publish_mode: event.target.value })}><option value="android_adb">Android ADB</option><option value="desktop_browser">Desktop Browser</option><option value="both">Both</option></select></div>
            <div className="flex items-center justify-between rounded-lg border border-white/10 p-3"><div><p className="eyebrow">Dry run</p><p className="mt-1 text-[10px] text-muted">Safety first</p></div><Switch checked={employee.dry_run === true} onCheckedChange={(value) => updateEmployee({ dry_run: value })} /></div>
          </div>
          <div className="mt-3 flex items-center justify-between text-xs"><span className="text-muted">Auto-publish</span><Switch checked={employee.auto_publish === true} onCheckedChange={(value) => updateEmployee({ auto_publish: value })} /></div>
          <div className="mt-3 border-t border-white/10 pt-3"><p className="eyebrow">Current action ticker</p><p className="mt-2 truncate font-mono text-[10px] text-cyan">{String(employee.active_creator ? `Monitoring ${typeof employee.active_creator === "object" ? "live creator" : employee.active_creator}` : employee.last_clip_captured ? `Last clip ${employee.last_clip_captured}` : "No live action reported")}</p></div>
        </Card>
        <Card className="mt-4 border-cyan/20 p-4">
          <div className="flex items-start justify-between">
            <div><p className="eyebrow">Android ADB / PhoneBox</p><h3 className="mt-1">{deviceModel}</h3></div>
            <Badge tone={androidConnected ? "green" : "muted"}>{androidConnected ? "ADB LINKED" : "NO DEVICE"}</Badge>
          </div>
          <div className="mt-4 grid grid-cols-3 gap-3">
            <div className="rounded-lg border border-white/10 p-3"><p className="eyebrow">Battery</p><p className="mt-2 text-xl font-bold">{battery > 0 ? `${battery}%` : "—"}</p></div>
            <div className="rounded-lg border border-white/10 p-3"><p className="eyebrow">Transport</p><p className="mt-2 text-xs font-bold">{String(android.transport || (String(android.tailscale_ip || "").trim() ? "Tailscale" : "USB"))}</p></div>
            <div className="rounded-lg border border-white/10 p-3"><p className="eyebrow">PhoneBox</p><button type="button" onClick={phoneBoxAdbTest} className="mt-2 text-xs font-bold text-cyan transition hover:text-white">ADB TEST</button></div>
          </div>
          <Button variant="outline" className="mt-4 w-full" onClick={dryRunAndroid}>Test Android IG Dry-Run</Button>
        </Card>
        <div className="mt-4 space-y-2">{agents.map((agent, index) => <div key={String(agent.id || index)} className="flex items-center gap-3 rounded-lg border border-white/10 p-3"><Bot size={16} className="text-pink" /><span className="flex-1 text-xs">{String(agent.name || agent.id || "Autonomous agent")}</span><Badge tone={agent.active || agent.status === "running" ? "green" : "muted"}>{String(agent.status || (agent.active ? "running" : "idle"))}</Badge><Switch checked={Boolean(agent.active)} onCheckedChange={() => void safeAction(async () => { await api("/api/agents/toggle", { method: "POST", body: JSON.stringify({ id: agent.id, active: !agent.active }) }); await load(); }, "Agent toggle failed")} /></div>)}{agents.length === 0 && <Empty icon={<Bot />} title="No agent telemetry" detail="Backend agent status will appear here." />}</div>
      </Card>
      <Card className="p-5">
        <div className="eyebrow">AI Router failover chain</div>
        <div className="mt-4 router-big"><Gauge className={routerAvailable ? "text-green" : "text-gold"} /><div><h3>{String(router.status_label || (routerAvailable ? "Available" : "Offline / Check Key"))}</h3><p className="mt-1 text-xs text-muted">{String(router.active_model || router.model || "No live model reported")}</p></div></div>
        <div className="mt-6 eyebrow">Installed skills</div>
        <div className="mt-3 flex max-h-32 flex-wrap gap-2 overflow-y-auto">{skills.length ? skills.map((skill, index) => <Badge key={index} tone="cyan">{String(skill.name || skill.id || skill)}</Badge>) : <span className="text-xs text-muted">No skills reported.</span>}</div>
        <div className="mt-6 border-t border-white/10 pt-5"><div className="eyebrow mb-3">Automation Routing</div><div className="grid grid-cols-2 gap-2 rounded-xl border border-white/10 bg-black/20 p-1"><button type="button" onClick={() => saveMode("builtin")} className={`cursor-pointer rounded-lg px-3 py-3 text-left text-xs transition ${mode === "builtin" ? "border border-pink/40 bg-pink/15 text-pink" : "text-muted hover:text-white"}`}><strong>Built-In VICECLIP Automation</strong><span className="mt-1 block font-mono text-[9px]">Active — Zero Setup</span></button><button type="button" onClick={() => saveMode("n8n")} className={`cursor-pointer rounded-lg px-3 py-3 text-left text-xs transition ${mode === "n8n" ? "border border-cyan/40 bg-cyan/10 text-cyan" : "text-muted hover:text-white"}`}><strong>External n8n Webhook</strong><span className="mt-1 block font-mono text-[9px]">Port 5678</span></button></div>{mode === "n8n" && <motion.div initial={{ opacity: 0, y: 5 }} animate={{ opacity: 1, y: 0 }} className="mt-4"><p className="eyebrow mb-2">n8n Webhook URL</p><div className="flex gap-2"><Input value={n8nUrl} onChange={(event) => setN8nUrl(event.target.value)} placeholder="http://localhost:5678/webhook/viral-clip-ready" /><Button variant="outline" onClick={testN8n}>Test n8n</Button></div><p className="mt-2 text-[10px] text-muted">{String(n8n.status || "External workflow configuration")}</p></motion.div>}</div>
      </Card>
    </div>
    <MissionPassedOverlay open={missionOpen} title="Android IG dry-run complete" detail="No live posting occurred. The ADB request was marked dry-run." onDismiss={() => setMissionOpen(false)} />
  </ViewFrame>;
}

function Garage({ openSocial }: { openSocial: (platform: "youtube" | "instagram") => void }) {
  const [clips, setClips] = useState<Clip[]>([]);
  const [filter, setFilter] = useState("all");
  const [schedule, setSchedule] = useState(() => localStorage.getItem("viceclip:schedule") || "2/day");
  const [previewClip, setPreviewClip] = useState<Clip | null>(null);
  const [missionOpen, setMissionOpen] = useState(false);
  useEffect(() => {
    void safeAction(async () => {
      const value = await api("/api/garage");
      let baseClips = rows(value) as unknown as Clip[];
      const sprint9ShowcaseNames = [
        "SPRINT9_GAMERFLEET_BANTER",
        "SPRINT9_REGALTOS_CLUTCH",
        "SPRINT9_CARRY_HYPE",
      ];
      const discovered: Clip[] = [];
      for (const clipName of sprint9ShowcaseNames) {
        try {
          const metaResponse = await fetch(`/media/ready_to_upload/${encodeURIComponent(clipName)}_meta.json`);
          if (!metaResponse.ok) continue;
          const meta = await metaResponse.json() as AnyRecord;
          discovered.push({
            clip_id: clipName,
            id: clipName,
            title: String(meta.title || meta.viral_title || clipName),
            caption: String(meta.caption || meta.social_caption || ""),
            hashtags: Array.isArray(meta.hashtags) ? meta.hashtags.join(" ") : "",
            video_url: `/media/ready_to_upload/${encodeURIComponent(clipName)}.mp4`,
            yt_master_url: `/media/ready_to_upload/${encodeURIComponent(String(meta.yt_master || `${clipName}.mp4`))}`,
            ig_clean_url: `/media/ready_to_upload/${encodeURIComponent(String(meta.ig_clean_master || `${clipName}_ig_clean.mp4`))}`,
            thumbnail_url: `/media/ready_to_upload/${encodeURIComponent(clipName)}_thumb.jpg`,
            aspect_ratio: "9:16",
            status: "ready",
            virality_score: typeof meta.virality_score === "number" ? meta.virality_score : 0,
            music_credit_text: typeof meta.music_credit_text === "string" ? meta.music_credit_text : "",
            recommended_ig_song: typeof meta.recommended_ig_song === "string" ? meta.recommended_ig_song : "",
            beat_drop_offset_sec: typeof meta.beat_drop_offset_sec === "number" ? meta.beat_drop_offset_sec : undefined,
          });
        } catch {
          // Keep the API-backed Garage list if a proof master is unavailable.
        }
      }
      const baseIds = new Set(baseClips.map((clip) => String(clip.id || clip.clip_id || "")));
      for (const clip of discovered) {
        if (!baseIds.has(String(clip.id || clip.clip_id || ""))) {
          baseClips = [clip, ...baseClips];
        }
      }
      const reconciled = await Promise.all(baseClips.map(async (clip) => {
        const rawId = String(clip.id || clip.clip_id || "");
        const stem = rawId.startsWith("garage_") ? rawId.replace(/^garage_/i, "") : rawId;
        if (!stem) return clip;
        const sprint9ShowcaseStems = new Set([
          "SPRINT9_GAMERFLEET_BANTER",
          "SPRINT9_REGALTOS_CLUTCH",
          "SPRINT9_CARRY_HYPE",
        ]);
        if (!sprint9ShowcaseStems.has(stem)) return clip;
        try {
          const response = await fetch(`/media/ready_to_upload/${encodeURIComponent(stem)}_meta.json`);
          if (!response.ok) return clip;
          const meta = await response.json() as AnyRecord;
          const ytMaster = typeof meta.yt_master === "string" ? meta.yt_master : `${stem}.mp4`;
          const igMaster = typeof meta.ig_clean_master === "string" ? meta.ig_clean_master : `${stem}_ig_clean.mp4`;
          return {
            ...clip,
            title: String(meta.title || meta.viral_title || clip.title || "Untitled clip"),
            caption: String(meta.caption || meta.social_caption || clip.caption || ""),
            hashtags: Array.isArray(meta.hashtags) ? meta.hashtags.join(" ") : clip.hashtags,
            virality_score: typeof meta.virality_score === "number" ? meta.virality_score : clip.virality_score,
            music_credit_text: typeof meta.music_credit_text === "string" ? meta.music_credit_text : clip.music_credit_text,
            recommended_ig_song: typeof meta.recommended_ig_song === "string" ? meta.recommended_ig_song : clip.recommended_ig_song,
            beat_drop_offset_sec: typeof meta.beat_drop_offset_sec === "number" ? meta.beat_drop_offset_sec : clip.beat_drop_offset_sec,
            yt_master_url: `/media/ready_to_upload/${encodeURIComponent(ytMaster)}`,
            ig_clean_url: `/media/ready_to_upload/${encodeURIComponent(igMaster)}`,
          } as Clip;
        } catch {
          return clip;
        }
      }));
      setClips(reconciled);
    });
  }, []);
  const visible = useMemo(() => filter === "all" ? clips : clips.filter((clip) => clip.status === filter), [clips, filter]);
  const saveSchedule = (value: string) => { setSchedule(value); localStorage.setItem("viceclip:schedule", value); setMissionOpen(true); toast.success(`IST schedule saved: ${value}`); };
  const copyCredits = (clip: Clip) => void safeAction(async () => {
    const credit = String(clip.music_credit_text || "Royalty-free production master");
    await navigator.clipboard.writeText(credit);
    toast.success("Music credit copied");
  }, "Could not copy music credit");
  const downloadMaster = (url: string | undefined, filename: string) => {
    if (!url) { toast.info("This clip has no published master file yet."); return; }
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = filename;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
  };
  const dryRunPublish = (clip: Clip) => void safeAction(async () => {
    const clipId = String(clip.id || clip.clip_id || "");
    if (!clipId) { toast.error("Clip ID is missing."); return; }
    await api("/api/android/publish", { method: "POST", body: JSON.stringify({ clip_id: clipId, dry_run: true, beat_drop_offset_sec: clip.beat_drop_offset_sec ?? 2.5, song_query: clip.recommended_ig_song || "Bling-Bang-Bang-Born" }) });
    setMissionOpen(true);
  }, "Android publish dry-run failed");
  return <ViewFrame title="Clips, schedule & auto-publish" action={<Button onClick={() => openSocial("youtube")}><Send size={14} /> Connect Socials</Button>}>
    <CommandBanner view="garage" />
    <div className="mt-4 mb-4 flex flex-wrap items-center justify-between gap-3 shrink-0">
      <div className="flex gap-2">{["all", "ready", "scheduled", "published"].map((item) => <Button key={item} variant={filter === item ? "default" : "outline"} onClick={() => setFilter(item)}>{item}</Button>)}</div>
      <div className="flex items-center gap-3 text-xs text-muted">IST Growth Schedule <select className="select w-24" value={schedule} onChange={(event) => saveSchedule(event.target.value)}><option>2/day</option><option>3/day</option></select><Badge tone="gold">11:30 AM · 7:00 PM</Badge></div>
    </div>
    <ScrollArea className="flex-1">
      <div className="grid grid-cols-3 gap-4 pb-16">
        {visible.map((clip, index) => {
          const clipId = String(clip.id || clip.clip_id || `clip-${index}`);
          const ytUrl = clip.yt_master_url || clip.video_url;
          const igUrl = clip.ig_clean_url || clip.video_url;
          const heat = Number(clip.virality_score ?? 0);
          return <motion.div key={clipId} whileHover={{ y: -3 }}>
            <Card className="overflow-hidden">
              <div className="relative flex aspect-video items-center justify-center bg-gradient-to-br from-pink/20 via-purple-900/20 to-cyan/10">
                {clip.thumbnail_url && (clip.thumbnail_url.startsWith("http://") || clip.thumbnail_url.startsWith("https://") || clip.thumbnail_url.startsWith("/")) ? <img src={clip.thumbnail_url} alt="" className="h-full w-full object-cover" /> : <Clapperboard className="text-muted/40" size={32} />}
                <Badge className="absolute right-2 top-2" tone="gold">{clip.aspect_ratio || "9:16"}</Badge>
              </div>
              <div className="p-4">
                <div className="flex items-start justify-between gap-2"><h3 className="truncate">{clip.title || "Untitled clip"}</h3><WantedHeatStars value={heat} max={5} size="sm" heatScale="score" /></div>
                <Input className="mt-3" defaultValue={clip.caption || ""} placeholder="Caption" />
                <Input className="mt-2" defaultValue={clip.hashtags || ""} placeholder="#hashtags" />
                <div className="mt-3 grid grid-cols-2 gap-2">
                  <Button variant="outline" onClick={() => downloadMaster(ytUrl, `${clipId}.mp4`)}>YT Master .mp4</Button>
                  <Button variant="outline" onClick={() => downloadMaster(igUrl, `${clipId}_ig_clean.mp4`)}>IG Native .mp4</Button>
                </div>
                <div className="mt-3 rounded-lg border border-white/10 bg-black/20 p-3">
                  <p className="eyebrow">YT Royalty-Free Credit</p>
                  <p className="mt-2 min-h-8 text-[10px] leading-relaxed text-muted">{String(clip.music_credit_text || "Royalty-free production master / credit pending")}</p>
                  <Button variant="ghost" className="mt-2 w-full" onClick={() => copyCredits(clip)}>Copy music_credit_text</Button>
                </div>
                <div className="mt-3 rounded-lg border border-cyan/20 bg-cyan/5 p-3">
                  <p className="eyebrow">IG Native Audio</p>
                  <p className="mt-2 text-[10px] text-white">{String(clip.recommended_ig_song || "Recommended song pending")}</p>
                  <p className="mt-1 font-mono text-[9px] text-cyan">Beat drop +{String(clip.beat_drop_offset_sec ?? "—")}s</p>
                  <Button variant="outline" className="mt-3 w-full" onClick={() => dryRunPublish(clip)}>Publish Dry-Run</Button>
                </div>
                <div className="mt-3 flex gap-2">
                  {clip.video_url && <Button variant="outline" className="flex-1" onClick={() => setPreviewClip(clip)}><Play size={13} /> Preview</Button>}
                  <Button className="flex-1" onClick={() => openSocial("youtube")}><Send size={13} /> Schedule</Button>
                </div>
              </div>
            </Card>
          </motion.div>;
        })}
        {visible.length === 0 && <Empty icon={<Boxes />} title="Garage is empty" detail="Generated clips will land here for review and scheduling." />}
      </div>
    </ScrollArea>
    {previewClip && <Dialog open={true} onOpenChange={(open) => !open && setPreviewClip(null)}><DialogContent className="max-w-lg"><DialogHeader><p className="eyebrow">Garage preview</p><DialogTitle>{previewClip.title || "Video preview"}</DialogTitle></DialogHeader><video controls autoPlay className="mt-5 max-h-[70vh] w-full rounded-lg border border-white/10 bg-black" src={previewClip.video_url} /></DialogContent></Dialog>}
    <MissionPassedOverlay open={missionOpen} title="Schedule locked" detail={`IST growth cadence saved at ${schedule}.`} onDismiss={() => setMissionOpen(false)} />
  </ViewFrame>;
}

function ViewFrame({ title, action, className, children }: React.PropsWithChildren<{ title: string; action?: React.ReactNode; className?: string }>) {
  return <section className={cn("flex h-full min-h-0 flex-1 flex-col gap-4 p-7", className)}><div className="flex shrink-0 items-center justify-between"><div><p className="eyebrow">LIVE WORKSPACE</p><h2>{title}</h2></div>{action}</div>{children}</section>;
}

function Empty({ icon, title, detail }: { icon: React.ReactNode; title: string; detail: string }) {
  return <div className="flex min-h-48 flex-col items-center justify-center rounded-xl border border-dashed border-white/10 p-8 text-center text-muted">{icon}<h3 className="mt-3 text-white">{title}</h3><p className="mt-1 max-w-xs text-xs">{detail}</p></div>;
}

export default function App() {
  const [view, setView] = useState<View>("radar");
  const [consoleOpen, setConsoleOpen] = useState(false);
  const [socialOpen, setSocialOpen] = useState(false);
  const [socialPlatform, setSocialPlatform] = useState<"youtube" | "instagram">("youtube");
  const [hudSfx, setHudSfx] = useState(() => localStorage.getItem("viceclip:hud-sfx") !== "off");
  const [employeeOnline, setEmployeeOnline] = useState(false);
  useEffect(() => {
    localStorage.setItem("viceclip:hud-sfx", hudSfx ? "on" : "off");
  }, [hudSfx]);
  useEffect(() => {
    const loadEmployee = async () => {
      const value = await api("/api/employee/status");
      setEmployeeOnline((value as AnyRecord)?.enabled === true);
    };
    void safeAction(loadEmployee);
    const employeeTimer = window.setInterval(() => void safeAction(loadEmployee), 5000);
    return () => window.clearInterval(employeeTimer);
  }, []);
  const reduceMotion = useReducedMotion();
  const openSocial = (platform: "youtube" | "instagram") => { setSocialPlatform(platform); setSocialOpen(true); };
  const screen = { radar: <Radar />, air: <OnAir />, cutting: <Cutting />, trendy: <Trendy />, agents: <Agents />, garage: <Garage openSocial={openSocial} /> }[view];
  return <div className="shell h-screen w-screen overflow-hidden"><div className="pointer-events-none fixed inset-0 z-0 opacity-[0.07]" style={{ backgroundImage: "url('/assets/gta6/vice-city-skyline.jpg')", backgroundSize: "cover", backgroundPosition: "center", filter: "blur(18px)" }} /><Sidebar view={view} setView={setView} openSocial={openSocial} /><main className="relative z-10 flex min-w-0 flex-1 flex-col overflow-hidden bg-app/95"><Header view={view} hudSfx={hudSfx} setHudSfx={setHudSfx} employeeOnline={employeeOnline} /><AnimatePresence mode="wait"><motion.div key={view} className="flex min-h-0 flex-1 flex-col overflow-hidden" initial={reduceMotion ? false : { opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={reduceMotion ? undefined : { opacity: 0, y: -8 }} transition={{ duration: reduceMotion ? 0 : 0.22 }}>{screen}</motion.div></AnimatePresence><footer className={`console ${consoleOpen ? "console-open" : ""}`}><button type="button" className="flex items-center gap-2 text-left" onClick={() => setConsoleOpen((value) => !value)} aria-expanded={consoleOpen}><span className="h-2 w-2 rounded-full bg-muted" /><span className="font-mono text-[10px] text-muted">LIVE LOG</span></button>{consoleOpen && <span className="text-[11px] text-muted">Waiting for backend telemetry.</span>}<span className="ml-auto font-mono text-[10px] text-muted">{consoleOpen ? "No events" : "collapsed"}</span></footer></main><SocialConnector open={socialOpen} platform={socialPlatform} onOpenChange={setSocialOpen} /></div>;
}
