import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import {
  Camera,
  Check,
  ChevronRight,
  ChevronUp,
  CircleDot,
  RefreshCw,
  Trash2,
  Upload,
  Video,
  Zap,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { toast } from "sonner";
import { applyOperativeTheme, OperativeSwitcher } from "@/components/gta6/OperativeSwitcher";
import { Noise } from "@/components/reactbits/Noise";
import { ShinyText } from "@/components/reactbits/ShinyText";
import {
  Badge,
  Button,
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  Tabs,
  TabsList,
  TabsTrigger,
  Textarea,
} from "@/components/ui";
import { type AnyRecord, api, nav, safeAction, type View } from "@/lib/studio";
import { AgentsView } from "@/views/AgentsView";
import { CuttingView } from "@/views/CuttingView";
import { GarageView } from "@/views/GarageView";
import { OnAirView } from "@/views/OnAirView";
import { RadarView } from "@/views/RadarView";
import { TrendyView } from "@/views/TrendyView";

type LogEntry = {
  id?: number;
  time?: string;
  level?: string;
  message?: string;
};

function Header({
  view,
  hudSfx,
  setHudSfx,
  employeeOnline,
  operativeMode,
  onOperativeModeChange,
}: {
  view: View;
  hudSfx: boolean;
  setHudSfx: (value: boolean) => void;
  employeeOnline: boolean;
  operativeMode: "lucia" | "jason";
  onOperativeModeChange: (mode: "lucia" | "jason") => void;
}) {
  const current = nav.find((item) => item.id === view)!;
  const [clock, setClock] = useState(() =>
    new Date().toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" })
  );

  useEffect(() => {
    const timer = window.setInterval(() => {
      setClock(new Date().toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" }));
    }, 30000);
    return () => window.clearInterval(timer);
  }, []);

  return (
    <header className="relative z-20 flex h-[68px] shrink-0 items-center justify-between gap-3 border-b border-white/10 bg-rail/60 px-6 backdrop-blur-md">
      <div className="min-w-0">
        <p className="hud-tag truncate text-[var(--vice-accent)]">{current.note} // VICECLIP NETWORK</p>
        <h1 className="truncate text-white">{current.label}</h1>
      </div>

      <div className="flex shrink-0 items-center gap-2.5">
        <OperativeSwitcher
          mode={operativeMode}
          onModeChange={onOperativeModeChange}
          operatives={[]}
          onSelect={() => undefined}
          compact
        />
        <Badge tone={employeeOnline ? "green" : "muted"} className="hidden xl:inline-flex">
          <CircleDot size={11} /> 24/7 AUTOPILOT: {employeeOnline ? "ONLINE" : "STANDBY"}
        </Badge>
        <button
          type="button"
          onClick={() => setHudSfx(!hudSfx)}
          className="cursor-pointer rounded-lg border border-white/12 bg-white/[0.03] px-2.5 py-1.5 font-mono text-[10px] text-muted transition-colors hover:border-gold/50 hover:text-gold"
        >
          HUD SFX: {hudSfx ? "ON" : "OFF"}
        </button>
        <span className="hidden font-mono text-[11px] text-muted sm:inline">IST {clock}</span>
        <Button variant="outline" className="px-2.5 py-1.5" onClick={() => window.location.reload()}>
          <RefreshCw size={13} /> Sync
        </Button>
      </div>
    </header>
  );
}

function Sidebar({
  view,
  setView,
  openSocial,
  operativeMode,
}: {
  view: View;
  setView: (view: View) => void;
  openSocial: (platform: "youtube" | "instagram") => void;
  operativeMode: "lucia" | "jason";
}) {
  const [social, setSocial] = useState<AnyRecord>({});
  const [router, setRouter] = useState<AnyRecord>({});

  const loadStatus = useCallback(async () => {
    const results = await Promise.allSettled([api("/api/social/status"), api("/api/ai/router_status")]);
    if (results[0].status === "fulfilled" && results[0].value) {
      setSocial((results[0].value as AnyRecord) || {});
    }
    if (results[1].status === "fulfilled" && results[1].value) {
      setRouter((results[1].value as AnyRecord) || {});
    }
  }, []);

  useEffect(() => {
    void loadStatus();
  }, [loadStatus]);

  useEffect(() => {
    const handler = () => void loadStatus();
    window.addEventListener("viceclip:social-refresh", handler);
    return () => window.removeEventListener("viceclip:social-refresh", handler);
  }, [loadStatus]);

  const connected = (key: string) =>
    social[key] === true || (social[key] as AnyRecord | undefined)?.connected === true;
  const routerAvailable = router.available === true;
  const routerModel = String(router.active_model || router.active_provider || "");
  const routerLabel = routerAvailable ? routerModel || "Router Online" : "Offline / Check Key";

  return (
    <aside className="relative z-20 flex w-[236px] shrink-0 flex-col border-r border-white/10 bg-rail/95 p-4">
      <div className="mb-7 flex items-center gap-3 border-b border-white/10 pb-4">
        <div className="brand-mark">V</div>
        <div className="min-w-0">
          <div className="brand">
            <ShinyText text="VICECLIP" color="#ffffff" shineColor="#ffe600" speed={3.2} delay={2.5} />
          </div>
          <div
            className="mt-1 h-px w-full"
            style={{ background: "linear-gradient(90deg, var(--vice-accent), #00f0ff, transparent)" }}
          />
          <div className="mt-1 font-mono text-[9px] tracking-[0.22em] text-cyan">COMMAND CENTER</div>
        </div>
      </div>

      <p className="hud-tag mb-2.5 px-1">Navigation</p>
      <nav aria-label="Primary" className="space-y-1">
        {nav.map((item) => {
          const Icon = item.icon;
          const active = view === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => setView(item.id)}
              aria-current={active ? "page" : undefined}
              className={`nav-item ${active ? "active" : ""}`}
            >
              <Icon size={16} className="nav-icon shrink-0" />
              <span className="truncate">{item.label}</span>
              <ChevronRight size={13} className="ml-auto shrink-0 opacity-45" />
            </button>
          );
        })}
      </nav>

      <p className="hud-tag mt-6 mb-2.5 px-1">Social Connectors</p>
      <div className="space-y-2">
        <button
          type="button"
          onClick={() => openSocial("youtube")}
          className="flex w-full cursor-pointer items-center gap-2.5 rounded-lg border border-white/10 bg-black/20 px-3 py-2 text-xs text-muted transition-colors hover:border-[var(--vice-accent)]/50 hover:text-white"
        >
          <Video size={14} className="shrink-0 text-pink" />
          <span className="truncate">YouTube Shorts</span>
          <span
            className={`ml-auto h-2 w-2 shrink-0 rounded-full ${
              connected("youtube")
                ? "bg-green shadow-[0_0_8px_#36e39b]"
                : "bg-amber shadow-[0_0_8px_#ffb800]"
            }`}
          />
        </button>
        <button
          type="button"
          onClick={() => openSocial("instagram")}
          className="flex w-full cursor-pointer items-center gap-2.5 rounded-lg border border-white/10 bg-black/20 px-3 py-2 text-xs text-muted transition-colors hover:border-[var(--vice-accent)]/50 hover:text-white"
        >
          <Camera size={14} className="shrink-0 text-cyan" />
          <span className="truncate">Instagram Reels</span>
          <span
            className={`ml-auto h-2 w-2 shrink-0 rounded-full ${
              connected("instagram")
                ? "bg-green shadow-[0_0_8px_#36e39b]"
                : "bg-amber shadow-[0_0_8px_#ffb800]"
            }`}
          />
        </button>
      </div>

      <div className="mt-auto space-y-2.5 pt-4">
        <p className="hud-tag px-1">AI Router</p>
        <button type="button" onClick={() => setView("agents")} className="router-pill cursor-pointer text-left">
          <span
            className={`h-2 w-2 shrink-0 rounded-full ${
              routerAvailable
                ? "bg-green shadow-[0_0_10px_#36e39b]"
                : "bg-amber shadow-[0_0_10px_#ffb800]"
            }`}
          />
          <span className="min-w-0 flex-1 truncate">{routerLabel}</span>
          <Zap size={13} className="shrink-0 text-gold" />
        </button>
        <div className="flex items-center justify-between px-1 font-mono text-[9px] text-muted">
          <span>OPERATIVE: {operativeMode.toUpperCase()}</span>
          <span className="text-[var(--vice-accent)]">v4.0</span>
        </div>
      </div>
    </aside>
  );
}

function SocialConnector({
  open,
  platform,
  onOpenChange,
}: {
  open: boolean;
  platform: "youtube" | "instagram";
  onOpenChange: (open: boolean) => void;
}) {
  const [tab, setTab] = useState(platform);
  const [cookies, setCookies] = useState("");

  useEffect(() => {
    setTab(platform);
  }, [platform, open]);

  const run = (path: string, extra: AnyRecord = {}) =>
    void safeAction(async () => {
      const result = (await api(path, {
        method: "POST",
        body: JSON.stringify({ platform: tab, ...extra }),
      })) as AnyRecord;
      const ok = result?.success === true || result?.connected === true || result?.ok === true;
      toast[ok ? "success" : "info"](
        String(result?.message || (ok ? "Social connector updated" : "Connector action returned status"))
      );
      window.dispatchEvent(new Event("viceclip:social-refresh"));
    }, "Social connector action failed");

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <p className="hud-tag text-cyan">Social Connector</p>
          <DialogTitle>Connect publishing accounts</DialogTitle>
          <DialogDescription>Select a platform and choose a verified login method.</DialogDescription>
        </DialogHeader>
        <Tabs
          value={tab}
          onValueChange={(value) => setTab(value as "youtube" | "instagram")}
          className="mt-4"
        >
          <TabsList className="grid-cols-2">
            <TabsTrigger value="youtube">YouTube Shorts</TabsTrigger>
            <TabsTrigger value="instagram">Instagram Reels</TabsTrigger>
          </TabsList>
        </Tabs>
        <div className="mt-4 grid grid-cols-2 gap-2.5">
          <Button variant="outline" onClick={() => run("/api/social/import_chrome")}>
            <Upload size={14} /> Import from Chrome
          </Button>
          <Button variant="outline" onClick={() => run("/api/social/launch_login")}>
            <Video size={14} /> Desktop Login
          </Button>
          <Button variant="outline" onClick={() => run("/api/social/verify_login")}>
            <Check size={14} /> Verify Login
          </Button>
          <Button variant="outline" onClick={() => run("/api/social/disconnect")}>
            <Trash2 size={14} /> Disconnect
          </Button>
        </div>
        <div className="mt-4">
          <p className="hud-tag mb-2">Manual Cookie Paste</p>
          <Textarea
            value={cookies}
            onChange={(event) => setCookies(event.target.value)}
            aria-label="Manual Netscape or raw cookie data"
            className="min-h-24"
            placeholder="Paste Netscape or raw cookie data..."
          />
          <Button
            className="mt-3 w-full"
            onClick={() =>
              cookies.trim()
                ? run("/api/social/import_cookies", { cookies_raw: cookies.trim() })
                : toast.error("Paste cookie data first.")
            }
          >
            Import Cookies
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}

export default function App() {
  const [view, setView] = useState<View>("radar");
  const [consoleOpen, setConsoleOpen] = useState(false);
  const [logLevel, setLogLevel] = useState<"ALL" | "INFO" | "WARN" | "ERROR">("ALL");
  const [logs, setLogs] = useState<LogEntry[]>([]);
  const [socialOpen, setSocialOpen] = useState(false);
  const [socialPlatform, setSocialPlatform] = useState<"youtube" | "instagram">("youtube");
  const [hudSfx, setHudSfx] = useState(() => localStorage.getItem("viceclip:hud-sfx") !== "off");
  const [employeeOnline, setEmployeeOnline] = useState(false);
  const [cuttingSource, setCuttingSource] = useState("");
  const [operativeMode, setOperativeMode] = useState<"lucia" | "jason">(() => {
    const saved = localStorage.getItem("viceclip:operative");
    return saved === "jason" ? "jason" : "lucia";
  });

  useEffect(() => {
    applyOperativeTheme(operativeMode);
    localStorage.setItem("viceclip:operative", operativeMode);
  }, [operativeMode]);

  useEffect(() => {
    localStorage.setItem("viceclip:hud-sfx", hudSfx ? "on" : "off");
  }, [hudSfx]);

  useEffect(() => {
    const loadTelemetry = async () => {
      const results = await Promise.allSettled([api("/api/employee/status"), api("/api/logs")]);
      if (results[0].status === "fulfilled" && results[0].value) {
        setEmployeeOnline((results[0].value as AnyRecord)?.enabled === true);
      }
      if (results[1].status === "fulfilled" && results[1].value) {
        const logPayload = results[1].value as AnyRecord;
        if (Array.isArray(logPayload?.logs)) {
          setLogs((logPayload.logs as LogEntry[]).slice(-80));
        }
      }
    };
    void loadTelemetry();
    const timer = window.setInterval(() => void loadTelemetry(), 5000);
    return () => window.clearInterval(timer);
  }, []);

  const filteredLogs = useMemo(() => {
    if (logLevel === "ALL") return logs;
    return logs.filter((entry) => String(entry.level || "INFO").toUpperCase().includes(logLevel));
  }, [logs, logLevel]);

  const latestLog = filteredLogs[filteredLogs.length - 1];
  const reduceMotion = useReducedMotion();
  const openSocial = (platform: "youtube" | "instagram") => {
    setSocialPlatform(platform);
    setSocialOpen(true);
  };

  const handleSendToCuttingRoom = (sourceUrl: string, label?: string) => {
    setCuttingSource(sourceUrl);
    setView("cutting");
    toast.success(`Loaded ${label || "captured clip"} in Cutting Room`);
  };

  const screen = {
    radar: <RadarView />,
    air: <OnAirView onSendToCuttingRoom={handleSendToCuttingRoom} />,
    cutting: <CuttingView initialSourceUrl={cuttingSource} />,
    trendy: <TrendyView />,
    agents: (
      <AgentsView
        operativeMode={operativeMode}
        onOperativeModeChange={setOperativeMode}
      />
    ),
    garage: <GarageView openSocial={openSocial} />,
  }[view];

  return (
    <div className="shell h-screen w-screen overflow-hidden">
      <div
        className="pointer-events-none fixed inset-0 z-0 opacity-[0.07]"
        style={{
          backgroundImage: "url('/assets/gta6/vice-city-skyline.jpg')",
          backgroundSize: "cover",
          backgroundPosition: "center",
          filter: "blur(18px)",
        }}
      />
      <Noise opacity={0.028} fps={14} fixed zIndex={1} />

      <Sidebar
        view={view}
        setView={setView}
        openSocial={openSocial}
        operativeMode={operativeMode}
      />

      <main className="relative z-10 flex min-w-0 flex-1 flex-col overflow-hidden bg-app/90">
        <Header
          view={view}
          hudSfx={hudSfx}
          setHudSfx={setHudSfx}
          employeeOnline={employeeOnline}
          operativeMode={operativeMode}
          onOperativeModeChange={setOperativeMode}
        />

        <AnimatePresence mode="wait">
          <motion.div
            key={view}
            className="flex min-h-0 flex-1 flex-col overflow-hidden"
            initial={reduceMotion ? false : { opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={reduceMotion ? undefined : { opacity: 0, y: -6 }}
            transition={{ duration: reduceMotion ? 0 : 0.18 }}
          >
            {screen}
          </motion.div>
        </AnimatePresence>

        <footer className={`console ${consoleOpen ? "console-open" : ""}`}>
          <div className="flex w-full items-center gap-3">
            <button
              type="button"
              className="flex cursor-pointer items-center gap-2 text-left"
              onClick={() => setConsoleOpen((value) => !value)}
              aria-expanded={consoleOpen}
            >
              <span
                className={`h-2 w-2 rounded-full ${
                  logs.length ? "bg-green shadow-[0_0_8px_#36e39b]" : "bg-muted"
                }`}
              />
              <span className="font-mono text-[10px] font-semibold tracking-wider text-white">LIVE LOG</span>
              <ChevronUp
                size={13}
                className={`text-muted transition-transform ${consoleOpen ? "rotate-180" : ""}`}
              />
            </button>

            {!consoleOpen ? (
              <span className="min-w-0 flex-1 truncate font-mono text-[11px] text-muted">
                {latestLog
                  ? `[${latestLog.level || "INFO"}] ${latestLog.message || ""}`
                  : "Telemetry stream connected — awaiting events"}
              </span>
            ) : (
              <div className="flex items-center gap-1.5">
                {(["ALL", "INFO", "WARN", "ERROR"] as const).map((lvl) => (
                  <button
                    key={lvl}
                    type="button"
                    onClick={() => setLogLevel(lvl)}
                    className={`cursor-pointer rounded px-2 py-0.5 font-mono text-[10px] transition-colors ${
                      logLevel === lvl
                        ? "bg-[var(--vice-accent)]/20 text-[var(--vice-accent)]"
                        : "text-muted hover:text-white"
                    }`}
                  >
                    {lvl}
                  </button>
                ))}
              </div>
            )}

            <span className="ml-auto shrink-0 font-mono text-[10px] text-muted">
              {filteredLogs.length} events
            </span>
          </div>

          {consoleOpen && (
            <div className="mt-1.5 min-h-0 flex-1 overflow-y-auto rounded-lg border border-white/10 bg-black/40 px-3 py-1.5 font-mono text-[10px]">
              {filteredLogs.length ? (
                filteredLogs.slice(-25).map((entry, idx) => (
                  <div key={`${entry.id ?? idx}`} className="flex gap-2 py-0.5 leading-relaxed">
                    <span className="shrink-0 text-muted/70">{entry.time || "--:--"}</span>
                    <span
                      className={`shrink-0 font-semibold ${
                        String(entry.level).toUpperCase().includes("ERR")
                          ? "text-red"
                          : String(entry.level).toUpperCase().includes("WARN")
                            ? "text-gold"
                            : "text-cyan"
                      }`}
                    >
                      [{entry.level || "INFO"}]
                    </span>
                    <span className="min-w-0 truncate text-white/85">{entry.message}</span>
                  </div>
                ))
              ) : (
                <div className="py-2 text-muted">No matching telemetry events in buffer.</div>
              )}
            </div>
          )}
        </footer>
      </main>

      <SocialConnector open={socialOpen} platform={socialPlatform} onOpenChange={setSocialOpen} />
    </div>
  );
}
