import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import {
  Camera,
  Check,
  CheckCircle2,
  ChevronRight,
  ChevronUp,
  CircleDot,
  ExternalLink,
  Loader2,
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
import {
  type AnyRecord,
  api,
  type CuttingJobState,
  type EditJob,
  nav,
  rows,
  safeAction,
  type View,
} from "@/lib/studio";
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

const CUTTING_JOB_STORAGE_KEY = "viceclip:cutting_job";

const EMPTY_CUTTING_JOB: CuttingJobState = {
  jobId: "",
  clipId: "",
  status: "idle",
  progress: 0,
  stage: "",
  message: "",
  sourceUrl: "",
  previewUrl: "",
  subtitle: "",
  missionOpen: false,
};

function loadInitialCuttingJob(): CuttingJobState {
  try {
    const raw = sessionStorage.getItem(CUTTING_JOB_STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as Partial<CuttingJobState>;
      return {
        ...EMPTY_CUTTING_JOB,
        ...parsed,
        progress: Number(parsed.progress ?? 0),
        missionOpen: false,
      };
    }
  } catch {
    // Ignore storage parse issues
  }
  return EMPTY_CUTTING_JOB;
}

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
  social,
}: {
  view: View;
  setView: (view: View) => void;
  openSocial: (platform: "youtube" | "instagram") => void;
  operativeMode: "lucia" | "jason";
  social: AnyRecord;
}) {
  const [router, setRouter] = useState<AnyRecord>({});

  useEffect(() => {
    void api("/api/ai/router_status")
      .then((res) => {
        if (res) setRouter((res as AnyRecord) || {});
      })
      .catch(() => undefined);
  }, []);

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
            style={{ background: "linear-gradient(90deg, var(--vice-accent), #22b8cf, transparent)" }}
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
            data-testid="social-dot-youtube"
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
            data-testid="social-dot-instagram"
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
  social,
  onOpenChange,
}: {
  open: boolean;
  platform: "youtube" | "instagram";
  social: AnyRecord;
  onOpenChange: (open: boolean) => void;
}) {
  const [tab, setTab] = useState(platform);
  const [cookies, setCookies] = useState("");
  const [busyStep, setBusyStep] = useState<"" | "launch" | "verify" | "disconnect" | "cookies" | "chrome">("");
  const [stepNotice, setStepNotice] = useState<{ ok: boolean; text: string } | null>(null);

  useEffect(() => {
    setTab(platform);
    setStepNotice(null);
  }, [platform, open]);

  const platState = (social[tab] as AnyRecord | undefined) || {};
  const isConnected = platState.connected === true;

  const runAction = async (
    step: "launch" | "verify" | "disconnect" | "cookies" | "chrome",
    path: string,
    extra: AnyRecord = {}
  ) => {
    setBusyStep(step);
    setStepNotice(null);
    await safeAction(async () => {
      const result = (await api(path, {
        method: "POST",
        body: JSON.stringify({ platform: tab, ...extra }),
      })) as AnyRecord;
      const ok = result?.success === true || result?.connected === true || result?.ok === true;
      const text = String(
        result?.message || result?.error || (ok ? "Connected!" : "Action finished")
      );
      setStepNotice({ ok, text });
      toast[ok ? "success" : "info"](text);
      window.dispatchEvent(new Event("viceclip:social-refresh"));
    }, "Social connector action failed");
    setBusyStep("");
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <div className="flex items-center gap-2.5">
            <p className="hud-tag text-cyan">2-Step Desktop Login</p>
            <Badge tone={isConnected ? "green" : "gold"}>
              {isConnected ? "Connected!" : "Not Connected"}
            </Badge>
          </div>
          <DialogTitle>
            {tab === "youtube" ? "YouTube Shorts Account" : "Instagram Reels Account"}
          </DialogTitle>
          <DialogDescription>
            Sign in inside the desktop browser window, then verify your session cookies.
          </DialogDescription>
        </DialogHeader>

        <Tabs
          value={tab}
          onValueChange={(value) => {
            setTab(value as "youtube" | "instagram");
            setStepNotice(null);
          }}
          className="mt-4"
        >
          <TabsList className="grid-cols-2">
            <TabsTrigger value="youtube">YouTube Shorts</TabsTrigger>
            <TabsTrigger value="instagram">Instagram Reels</TabsTrigger>
          </TabsList>
        </Tabs>

        {isConnected && (
          <div className="mt-4 flex items-center justify-between gap-3 rounded-xl border border-green/40 bg-green/10 px-3.5 py-2.5 text-xs text-green">
            <div className="flex items-center gap-2">
              <CheckCircle2 size={15} className="shrink-0" />
              <div>
                <p className="font-semibold">Connected! ({String(platState.label || "Verified Session")})</p>
                {Boolean(platState.updated_at) && (
                  <p className="font-mono text-[10px] opacity-80">Updated {String(platState.updated_at)}</p>
                )}
              </div>
            </div>
            <Button
              variant="danger"
              disabled={busyStep !== ""}
              onClick={() => void runAction("disconnect", "/api/social/disconnect")}
              className="px-2.5 py-1.5 text-[11px]"
            >
              <Trash2 size={13} /> Disconnect
            </Button>
          </div>
        )}

        <div className="mt-4 space-y-2.5">
          <div className="rounded-xl border border-white/10 bg-black/25 p-3.5">
            <div className="flex items-center justify-between gap-3">
              <div>
                <p className="font-mono text-[10px] uppercase tracking-wider text-cyan">Step 1</p>
                <p className="mt-0.5 text-xs font-semibold text-white">
                  Open visible {tab === "youtube" ? "YouTube Studio" : "Instagram"} browser window
                </p>
              </div>
              <Button
                disabled={busyStep !== ""}
                onClick={() => void runAction("launch", "/api/social/launch_login")}
              >
                {busyStep === "launch" ? (
                  <Loader2 size={14} className="animate-spin" />
                ) : (
                  <ExternalLink size={14} />
                )}
                Open Desktop Login
              </Button>
            </div>
          </div>

          <div className="rounded-xl border border-white/10 bg-black/25 p-3.5">
            <div className="flex items-center justify-between gap-3">
              <div>
                <p className="font-mono text-[10px] uppercase tracking-wider text-cyan">Step 2</p>
                <p className="mt-0.5 text-xs font-semibold text-white">
                  Verify session &amp; export yt-dlp cookies
                </p>
              </div>
              <Button
                variant="gold"
                disabled={busyStep !== ""}
                onClick={() => void runAction("verify", "/api/social/verify_login")}
              >
                {busyStep === "verify" ? (
                  <Loader2 size={14} className="animate-spin" />
                ) : (
                  <Check size={14} />
                )}
                Verify Login
              </Button>
            </div>
          </div>
        </div>

        {stepNotice && (
          <div
            className={`mt-3 rounded-lg border px-3 py-2 text-xs ${
              stepNotice.ok
                ? "border-green/40 bg-green/10 text-green"
                : "border-amber/40 bg-amber/10 text-amber"
            }`}
          >
            {stepNotice.text}
          </div>
        )}

        <details className="mt-4 rounded-xl border border-white/10 bg-black/20 px-3.5 py-2.5 text-xs text-muted">
          <summary className="cursor-pointer font-mono text-[10px] uppercase tracking-wider text-muted hover:text-white">
            Advanced Fallback (Chrome Import / Manual Cookie Paste)
          </summary>
          <div className="mt-3 space-y-2.5">
            <Button
              variant="outline"
              disabled={busyStep !== ""}
              onClick={() => void runAction("chrome", "/api/social/import_chrome")}
              className="w-full"
            >
              <Upload size={14} /> Import from Local Chrome
            </Button>
            <Textarea
              value={cookies}
              onChange={(event) => setCookies(event.target.value)}
              aria-label="Manual Netscape or raw cookie data"
              className="min-h-20"
              placeholder="Paste Netscape cookies.txt or raw cookie JSON..."
            />
            <Button
              variant="outline"
              disabled={busyStep !== ""}
              className="w-full"
              onClick={() =>
                cookies.trim()
                  ? void runAction("cookies", "/api/social/import_cookies", { cookies_raw: cookies.trim() })
                  : toast.error("Paste cookie data first.")
              }
            >
              Import Cookies
            </Button>
          </div>
        </details>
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
  const [social, setSocial] = useState<AnyRecord>({});
  const [hudSfx, setHudSfx] = useState(() => localStorage.getItem("viceclip:hud-sfx") !== "off");
  const [employeeOnline, setEmployeeOnline] = useState(false);
  const [cuttingJob, setCuttingJob] = useState<CuttingJobState>(loadInitialCuttingJob);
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
    try {
      sessionStorage.setItem(CUTTING_JOB_STORAGE_KEY, JSON.stringify(cuttingJob));
    } catch {
      // Ignore sessionStorage quota issues
    }
  }, [cuttingJob]);

  const loadSocialStatus = useCallback(async () => {
    try {
      const res = await api("/api/social/status");
      if (res) setSocial((res as AnyRecord) || {});
    } catch {
      // Ignore transient errors
    }
  }, []);

  useEffect(() => {
    void loadSocialStatus();
    const handler = () => void loadSocialStatus();
    window.addEventListener("viceclip:social-refresh", handler);
    return () => window.removeEventListener("viceclip:social-refresh", handler);
  }, [loadSocialStatus]);

  const syncCuttingJobFromBackend = useCallback(async () => {
    try {
      const value = await api("/api/jobs");
      const jobs = rows(value, ["jobs"]) as EditJob[];
      if (!jobs.length) return;

      setCuttingJob((prev) => {
        let matched: EditJob | undefined;
        if (prev.jobId) {
          matched = jobs.find((item) => String(item.id || item.job_id || "") === prev.jobId);
        } else {
          matched = jobs.find(
            (item) =>
              (item as AnyRecord).type === "cutting_room" &&
              (item.status === "running" || item.status === "queued")
          );
        }
        if (!matched) return prev;

        const nextStatus = String(matched.status || prev.status || "running");
        const backendProg = typeof matched.progress === "number" ? matched.progress : prev.progress;
        const nextProgress =
          nextStatus === "running" || nextStatus === "queued"
            ? Math.max(prev.progress, backendProg)
            : nextStatus === "completed"
              ? 100
              : backendProg;

        const output = matched.output_video_url || matched.rendered_video_url || matched.video_url || prev.previewUrl;
        const sub = matched.subtitle || matched.subtitles || prev.subtitle;
        const msg = String(matched.message || prev.message || "");
        const srcFromMeta = String((matched.metadata as AnyRecord | undefined)?.source || "");
        const nextSource = prev.sourceUrl || srcFromMeta;
        const nextJobId = String(matched.id || matched.job_id || prev.jobId);
        const nextClipId = String(matched.clip_id || prev.clipId || "");

        const justCompleted = prev.status !== "completed" && nextStatus === "completed";
        if (prev.status !== "failed" && nextStatus === "failed") {
          toast.error(String(matched.error || matched.message || "Cutting Room render failed"));
        }

        return {
          ...prev,
          jobId: nextJobId,
          clipId: nextClipId,
          status: nextStatus,
          progress: nextProgress,
          stage: String(matched.stage || msg || prev.stage),
          message: msg,
          sourceUrl: nextSource,
          previewUrl: output || "",
          subtitle: sub || "",
          missionOpen: justCompleted ? true : prev.missionOpen,
        };
      });
    } catch {
      // Ignore transient poll errors
    }
  }, []);

  useEffect(() => {
    void syncCuttingJobFromBackend();
  }, [syncCuttingJobFromBackend]);

  useEffect(() => {
    const isActive =
      Boolean(cuttingJob.jobId) &&
      (cuttingJob.status === "running" || cuttingJob.status === "queued");
    if (!isActive) return;
    const timer = window.setInterval(() => void syncCuttingJobFromBackend(), 2500);
    return () => window.clearInterval(timer);
  }, [cuttingJob.jobId, cuttingJob.status, syncCuttingJobFromBackend]);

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
    const timer = window.setInterval(() => void loadTelemetry(), 3000);
    return () => window.clearInterval(timer);
  }, []);

  const startCuttingJob = async (params: {
    url: string;
    preset: string;
    aspect_ratio: string;
    renderer: "remotion" | "ffmpeg";
    max_clips: number;
    bgm: boolean;
    sfx: boolean;
    archetype: string;
  }) => {
    await safeAction(async () => {
      const result = (await api("/api/cutting_room/start", {
        method: "POST",
        body: JSON.stringify(params),
      })) as AnyRecord;

      const nextJobId = String(result?.job_id || "");
      const nextClipId = String(result?.clip_id || "");
      const nextProg = Number(result?.progress ?? 5);
      const nextStatus = String(result?.status || "running");
      const deduplicated = Boolean(result?.deduplicated);

      setCuttingJob((prev) => ({
        jobId: nextJobId,
        clipId: nextClipId,
        status: nextStatus,
        progress: deduplicated && prev.jobId === nextJobId ? Math.max(prev.progress, nextProg) : nextProg,
        stage: String(result?.message || "Queued Cutting Room job..."),
        message: String(result?.message || "Cutting Room job started..."),
        sourceUrl: params.url,
        previewUrl: "",
        subtitle: prev.jobId === nextJobId ? prev.subtitle : "",
        missionOpen: false,
      }));
      toast.success(deduplicated ? "Reattached to active Cutting Room job" : "Cutting room job started");
    }, "Cutting room could not start");
  };

  const cancelCuttingJob = async (jobId: string) => {
    if (!jobId) return;
    await safeAction(async () => {
      await api(`/api/cutting_room/cancel/${encodeURIComponent(jobId)}`, {
        method: "POST",
        body: JSON.stringify({ job_id: jobId }),
      });
      setCuttingJob((prev) => ({
        ...prev,
        status: "cancelled",
        message: "Job cancelled by user.",
        stage: "Cancelled",
      }));
      toast.info("Cutting Room job cancelled");
    }, "Could not cancel job");
  };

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
    setCuttingJob((prev) => ({
      ...prev,
      sourceUrl,
    }));
    setView("cutting");
    toast.success(`Loaded ${label || "live stream"} in Cutting Room`);
  };

  const screen = {
    radar: <RadarView onSendToCuttingRoom={handleSendToCuttingRoom} />,
    air: <OnAirView onSendToCuttingRoom={handleSendToCuttingRoom} />,
    cutting: (
      <CuttingView
        cuttingJob={cuttingJob}
        onSourceChange={(url) =>
          setCuttingJob((prev) => ({ ...prev, sourceUrl: url }))
        }
        onSubtitleChange={(subtitle) =>
          setCuttingJob((prev) => ({ ...prev, subtitle }))
        }
        onStartJob={startCuttingJob}
        onCancelJob={cancelCuttingJob}
        onDismissMission={() =>
          setCuttingJob((prev) => ({ ...prev, missionOpen: false }))
        }
      />
    ),
    trendy: <TrendyView openSocial={openSocial} />,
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
        social={social}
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

      <SocialConnector
        open={socialOpen}
        platform={socialPlatform}
        social={social}
        onOpenChange={setSocialOpen}
      />
    </div>
  );
}
