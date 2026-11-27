import { Activity, BatteryCharging, Cpu, MessageCircle, Scissors, Smartphone, Terminal, Zap } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Area, AreaChart, ResponsiveContainer, Tooltip, XAxis } from "recharts";
import { toast } from "sonner";
import { MissionPassedOverlay } from "@/components/gta6/MissionPassedOverlay";
import { WantedHeatStars } from "@/components/gta6/WantedHeatStars";
import { CountUp } from "@/components/reactbits/CountUp";
import { SpotlightCard } from "@/components/reactbits/SpotlightCard";
import { Badge, Button, Card, Input, ScrollArea, Switch } from "@/components/ui";
import { type AnyRecord, api, CommandBanner, Empty, rows, safeAction, spark, ViewFrame } from "@/lib/studio";

const EMPLOYEE_STATES = ["IDLE", "WATCHING", "CAPTURING", "RENDERING", "PUBLISHING_SLOT"] as const;

export function OnAirView({
  onSendToCuttingRoom,
}: {
  onSendToCuttingRoom: (sourceUrl: string, label?: string) => void;
}) {
  const [status, setStatus] = useState<AnyRecord>({});
  const [employee, setEmployee] = useState<AnyRecord>({});
  const [android, setAndroid] = useState<AnyRecord>({});
  const [capturedClips, setCapturedClips] = useState<AnyRecord[]>([]);
  const [auto, setAuto] = useState(() => localStorage.getItem("viceclip:auto-pilot") === "true");
  const [threshold, setThreshold] = useState(() => Number(localStorage.getItem("viceclip:red-line") || 2.5));
  const [cap, setCap] = useState(() => Number(localStorage.getItem("viceclip:daily-cap") || 10));
  const [missionOpen, setMissionOpen] = useState(false);
  const [missionTitle, setMissionTitle] = useState("Capture queued");
  const [missionDetail, setMissionDetail] = useState("The live clipper accepted a 45 second capture request.");

  const loadAll = useCallback(async () => {
    const results = await Promise.allSettled([
      api("/api/clipper/status"),
      api("/api/employee/status"),
      api("/api/android/status"),
      api("/api/clipper/captured"),
    ]);
    if (results[0].status === "fulfilled" && results[0].value) setStatus(results[0].value as AnyRecord);
    if (results[1].status === "fulfilled" && results[1].value) setEmployee(results[1].value as AnyRecord);
    if (results[2].status === "fulfilled" && results[2].value) setAndroid(results[2].value as AnyRecord);
    if (results[3].status === "fulfilled" && results[3].value) setCapturedClips(rows(results[3].value));
  }, []);

  useEffect(() => {
    void safeAction(loadAll);
    const timer = window.setInterval(() => void safeAction(loadAll), 5000);
    return () => window.clearInterval(timer);
  }, [loadAll]);

  const spikes = Array.isArray(status.chat_velocity) ? (status.chat_velocity as number[]) : [];
  const stars = Math.max(0, Math.min(5, Number(status.hype_stars || 0)));
  const employeeOnline = employee.enabled === true;
  const currentState = String(employee.current_state || "IDLE").toUpperCase();
  const androidConnected = android.connected === true || android.adb_connected === true || android.usb_connected === true;
  const deviceModel = String(android.model || android.device_model || android.product || "No ADB Device Linked");
  const battery = typeof android.battery === "number" ? android.battery : Number(android.battery_percent ?? 0);

  const updateAuto = (value: boolean) => {
    setAuto(value);
    localStorage.setItem("viceclip:auto-pilot", String(value));
  };
  const updateThreshold = (value: number) => {
    setThreshold(value);
    localStorage.setItem("viceclip:red-line", String(value));
  };
  const updateCap = (value: number) => {
    setCap(value);
    localStorage.setItem("viceclip:daily-cap", String(value));
  };

  const toggleEmployee = (patch: AnyRecord) =>
    void safeAction(async () => {
      const result = (await api("/api/employee/toggle", {
        method: "POST",
        body: JSON.stringify({
          enabled: employee.enabled,
          auto_publish: employee.auto_publish,
          publish_mode: employee.publish_mode,
          dry_run: employee.dry_run,
          ...patch,
        }),
      })) as AnyRecord;
      setEmployee(result);
      toast.success(String(result.message || "24/7 AI Employee updated"));
    }, "Could not update AI Employee");

  const phoneBoxAction = (action: string, label: string) =>
    void safeAction(async () => {
      const result = (await api(`/api/phonebox/action/${encodeURIComponent(action)}`, {
        method: "POST",
        body: JSON.stringify({}),
      })) as AnyRecord;
      toast[result?.ok === false ? "info" : "success"](String(result?.message || `${label} dispatched`));
      await loadAll();
    }, `PhoneBox ${label} failed`);

  const captureNow = () =>
    void safeAction(async () => {
      await api("/api/clipper/capture", { method: "POST", body: JSON.stringify({ duration: 45 }) });
      setMissionTitle("Live Capture Queued");
      setMissionDetail("The 24/7 clipper queued a 45-second stream capture.");
      setMissionOpen(true);
      await loadAll();
    }, "Capture request failed");

  return (
    <ViewFrame
      title="24/7 autonomous engine & hardware deck"
      action={
        <Button onClick={captureNow}>
          <Zap size={14} /> Capture Live Now
        </Button>
      }
    >
      <CommandBanner view="air" />

      <ScrollArea className="min-h-0 flex-1 pr-1">
        <div className="space-y-4 pb-6">
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-[1.35fr_1fr]">
            <SpotlightCard spotlightColor="#00f0ff" className="p-4.5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <p className="hud-tag text-cyan">24/7 AI Employee State Machine</p>
                  <h3 className="mt-1 font-display text-base font-bold text-white">
                    AUTOPILOT: {employeeOnline ? "ONLINE" : "STANDBY"}
                  </h3>
                </div>
                <div className="flex items-center gap-3">
                  <Badge tone={employeeOnline ? "green" : "muted"}>{currentState}</Badge>
                  <Switch
                    checked={employeeOnline}
                    ariaLabel="Toggle 24/7 AI Employee"
                    onCheckedChange={(val) => toggleEmployee({ enabled: val })}
                  />
                </div>
              </div>

              <div className="mt-4 grid grid-cols-5 gap-1.5">
                {EMPLOYEE_STATES.map((stateName) => {
                  const active = currentState === stateName;
                  return (
                    <div
                      key={stateName}
                      className={`rounded-lg border px-2 py-2 text-center font-mono text-[9px] font-semibold transition-colors ${
                        active
                          ? "border-cyan/70 bg-cyan/15 text-cyan shadow-[0_0_14px_rgba(0,240,255,0.2)]"
                          : "border-white/10 bg-black/25 text-muted"
                      }`}
                    >
                      {stateName.replace("_", " ")}
                    </div>
                  );
                })}
              </div>

              <div className="mt-4 grid grid-cols-1 gap-2.5 sm:grid-cols-3">
                <div className="rounded-lg border border-white/10 bg-black/25 p-2.5">
                  <p className="hud-tag">Publish Mode</p>
                  <select
                    aria-label="Publish mode"
                    className="select mt-1.5 h-8 w-full text-[11px]"
                    value={String(employee.publish_mode || "android_adb")}
                    onChange={(event) => toggleEmployee({ publish_mode: event.target.value })}
                  >
                    <option value="android_adb">Android ADB</option>
                    <option value="desktop_browser">Desktop Browser</option>
                    <option value="both">Both</option>
                  </select>
                </div>
                <div className="flex items-center justify-between rounded-lg border border-white/10 bg-black/25 p-2.5">
                  <div>
                    <p className="hud-tag">Auto-Publish</p>
                    <p className="mt-1 text-[11px] text-white/80">
                      {employee.auto_publish === true ? "Armed" : "Manual"}
                    </p>
                  </div>
                  <Switch
                    checked={employee.auto_publish === true}
                    ariaLabel="Toggle Auto Publish"
                    onCheckedChange={(val) => toggleEmployee({ auto_publish: val })}
                  />
                </div>
                <div className="flex items-center justify-between rounded-lg border border-white/10 bg-black/25 p-2.5">
                  <div>
                    <p className="hud-tag">Dry-Run Guard</p>
                    <p className="mt-1 text-[11px] text-white/80">
                      {employee.dry_run === true ? "Safe Mode" : "Live Post"}
                    </p>
                  </div>
                  <Switch
                    checked={employee.dry_run === true}
                    ariaLabel="Toggle Dry Run"
                    onCheckedChange={(val) => toggleEmployee({ dry_run: val })}
                  />
                </div>
              </div>

              <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-white/10 pt-3 font-mono text-[10px] text-muted">
                <span>
                  Active:{" "}
                  <strong className="text-white">
                    {employee.active_creator
                      ? typeof employee.active_creator === "object"
                        ? "Live Creator"
                        : String(employee.active_creator)
                      : "Standby"}
                  </strong>
                </span>
                <span className="text-gold">
                  Next IST Slot: {String(employee.next_ist_publish_slot || "18:00 IST")}
                </span>
              </div>
            </SpotlightCard>

            <SpotlightCard spotlightColor="#ffe600" className="p-4.5">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <p className="hud-tag text-amber">Android ADB & PhoneBox Deck</p>
                  <h3 className="mt-1 flex items-center gap-2 font-display text-base font-bold text-white">
                    <Smartphone size={15} className="text-cyan" /> {deviceModel}
                  </h3>
                </div>
                <Badge tone={androidConnected ? "green" : "muted"}>
                  {androidConnected ? "ADB LINKED" : "NO DEVICE"}
                </Badge>
              </div>

              <div className="mt-4 grid grid-cols-3 gap-2.5">
                <div className="rounded-lg border border-white/10 bg-black/25 p-2.5">
                  <p className="hud-tag flex items-center gap-1">
                    <BatteryCharging size={11} className="text-green" /> Battery
                  </p>
                  <p className="mt-1 font-mono text-lg font-bold text-white">
                    {battery > 0 ? <CountUp to={battery} suffix="%" duration={0.6} /> : "—"}
                  </p>
                </div>
                <div className="rounded-lg border border-white/10 bg-black/25 p-2.5">
                  <p className="hud-tag flex items-center gap-1">
                    <Cpu size={11} className="text-cyan" /> Transport
                  </p>
                  <p className="mt-1 font-mono text-xs font-bold text-cyan">
                    {String(
                      android.transport || (String(android.tailscale_ip || "").trim() ? "Tailscale" : "USB")
                    )}
                  </p>
                </div>
                <div className="rounded-lg border border-white/10 bg-black/25 p-2.5">
                  <p className="hud-tag flex items-center gap-1">
                    <Terminal size={11} className="text-gold" /> Queue
                  </p>
                  <p className="mt-1 font-mono text-lg font-bold text-gold">
                    <CountUp to={Number(employee.queue_length ?? capturedClips.length)} duration={0.5} />
                  </p>
                </div>
              </div>

              <div className="mt-4 grid grid-cols-2 gap-2">
                <Button className="h-9 whitespace-nowrap" variant="outline" onClick={() => phoneBoxAction("toggle_employee", "Toggle Employee")}>
                  <Activity size={13} /> Toggle Engine
                </Button>
                <Button className="h-9 whitespace-nowrap" variant="outline" onClick={() => phoneBoxAction("force_capture", "Force Capture")}>
                  <Zap size={13} /> Force Capture
                </Button>
                <Button className="h-9 whitespace-nowrap" variant="outline" onClick={() => phoneBoxAction("publish_next", "Publish Next")}>
                  <Smartphone size={13} /> Publish Next
                </Button>
                <Button className="h-9 whitespace-nowrap" variant="gold" onClick={() => phoneBoxAction("adb_test", "ADB Ping Test")}>
                  <Terminal size={13} /> ADB Ping Test
                </Button>
              </div>
            </SpotlightCard>
          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-[1.1fr_1fr]">
            <Card className="p-4.5">
              <div className="flex items-center justify-between">
                <div>
                  <p className="hud-tag text-pink">Auto-Pilot Gatekeeper</p>
                  <p className="mt-1 text-xs text-muted">Only capture verified viral spikes above threshold.</p>
                </div>
                <Switch checked={auto} ariaLabel="Toggle Auto-Pilot Gatekeeper" onCheckedChange={updateAuto} />
              </div>
              <div className="mt-5 flex items-end justify-between">
                <div>
                  <p className="hud-tag">Wanted Level Hype</p>
                  <div className="mt-2">
                    <WantedHeatStars value={stars} max={5} />
                  </div>
                </div>
                <div className="font-mono text-2xl font-bold text-gold">
                  {stars}
                  <span className="text-sm text-muted">/5</span>
                </div>
              </div>
              <div className="mt-5 border-t border-white/10 pt-3.5">
                <div className="mb-1.5 flex justify-between text-xs">
                  <span>Red Clip Line</span>
                  <span className="font-mono text-pink">{threshold.toFixed(1)}x</span>
                </div>
                <input
                  type="range"
                  min="0"
                  max="10"
                  step="0.1"
                  aria-label="Red Clip Line multiplier"
                  value={threshold}
                  onChange={(event) => updateThreshold(Number(event.target.value))}
                  className="range"
                />
              </div>
              <div className="mt-4 flex items-center justify-between">
                <span className="text-xs text-muted">Daily capture cap</span>
                <Input
                  type="number"
                  aria-label="Daily capture cap"
                  value={cap}
                  onChange={(event) => updateCap(Number(event.target.value))}
                  className="w-24 text-right font-mono"
                />
              </div>
            </Card>

            <Card className="p-4.5">
              <div className="flex items-center justify-between">
                <p className="hud-tag text-cyan">Chat Velocity / min</p>
                <span className="font-mono text-[10px] text-muted">
                  {Number(status.clips_captured_today ?? 0)} captured today
                </span>
              </div>
              {spikes.length ? (
                <div className="mt-4 h-44">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={spark(spikes)}>
                      <XAxis dataKey="index" hide />
                      <Tooltip
                        contentStyle={{
                          background: "#110d1b",
                          border: "1px solid rgba(0,240,255,0.35)",
                          borderRadius: "8px",
                          fontSize: "11px",
                        }}
                      />
                      <Area
                        type="monotone"
                        dataKey="value"
                        stroke="#00f0ff"
                        fill="#00f0ff"
                        fillOpacity="0.14"
                        strokeWidth={2}
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <div className="mt-4">
                  <Empty
                    icon={<MessageCircle size={24} />}
                    title="Waiting for live chat"
                    detail="Velocity spikes appear here when a monitored creator goes live."
                  />
                </div>
              )}
            </Card>
          </div>

          <Card className="p-4.5">
            <div className="flex items-center justify-between">
              <div>
                <p className="hud-tag text-[var(--vice-accent)]">Captured Clips Queue</p>
                <h3 className="mt-0.5 text-sm font-bold text-white">
                  Raw Stream Captures ({capturedClips.length})
                </h3>
              </div>
              <Badge tone="cyan">Instant Cutting Room Dispatch</Badge>
            </div>
            <div className="mt-3 space-y-2">
              {capturedClips.length ? (
                capturedClips.map((clip, idx) => {
                  const source = String(clip.video_url || clip.clip_path || clip.filename || "");
                  const displayName = String(clip.display_name || clip.creator_name || clip.filename || `Capture ${idx + 1}`);
                  return (
                    <div
                      key={String(clip.id || idx)}
                      className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-white/10 bg-black/25 px-3.5 py-2.5"
                    >
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-xs font-semibold text-white">{displayName}</p>
                        <p className="mt-0.5 font-mono text-[10px] text-muted">
                          {clip.duration ? `${Number(clip.duration).toFixed(1)}s` : "45s"} //{" "}
                          {String(clip.status || "ready")}
                        </p>
                      </div>
                      <Button
                        variant="outline"
                        onClick={() => {
                          if (!source) {
                            toast.info("This capture record has no playable path yet.");
                            return;
                          }
                          onSendToCuttingRoom(source, displayName);
                        }}
                      >
                        <Scissors size={13} /> Send to Cutting Room
                      </Button>
                    </div>
                  );
                })
              ) : (
                <div className="rounded-xl border border-dashed border-white/10 px-4 py-5 text-center text-xs text-muted">
                  No captured stream clips queued yet. Trigger Capture Live Now or wait for a live creator spike.
                </div>
              )}
            </div>
          </Card>
        </div>
      </ScrollArea>

      <MissionPassedOverlay
        open={missionOpen}
        title={missionTitle}
        detail={missionDetail}
        onDismiss={() => setMissionOpen(false)}
      />
    </ViewFrame>
  );
}
