import { Bot, Gauge, Search, Wrench } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { toast } from "sonner";
import { type Operative, OperativeSwitcher } from "@/components/gta6/OperativeSwitcher";
import { SpotlightCard } from "@/components/reactbits/SpotlightCard";
import { Badge, Button, Card, Input, ScrollArea, Switch } from "@/components/ui";
import { type AnyRecord, api, CommandBanner, Empty, rows, safeAction, ViewFrame } from "@/lib/studio";

export function AgentsView({
  operativeMode,
  onOperativeModeChange,
}: {
  operativeMode: "lucia" | "jason";
  onOperativeModeChange: (mode: "lucia" | "jason") => void;
}) {
  const [agents, setAgents] = useState<AnyRecord[]>([]);
  const [skills, setSkills] = useState<AnyRecord[]>([]);
  const [skillFilter, setSkillFilter] = useState("");
  const [router, setRouter] = useState<AnyRecord>({});
  const [n8n, setN8n] = useState<AnyRecord>({});
  const [mode, setMode] = useState<"builtin" | "n8n">("builtin");
  const [n8nUrl, setN8nUrl] = useState("");
  const [selectedOperativeId, setSelectedOperativeId] = useState("");

  const load = useCallback(async () => {
    const results = await Promise.allSettled([
      api("/api/agents/status"),
      api("/api/skills/list"),
      api("/api/ai/router_status"),
      api("/api/n8n/config"),
    ]);
    const valueAt = (index: number) => (results[index].status === "fulfilled" ? results[index].value : null);
    setAgents(rows(valueAt(0)));
    setSkills(rows(valueAt(1)));
    setRouter((valueAt(2) as AnyRecord) || {});
    const config = (valueAt(3) as AnyRecord) || {};
    setN8n(config);
    setN8nUrl(String(config.n8n_webhook_url || ""));
    setMode(config.mode === "n8n" || config.auto_dispatch === true ? "n8n" : "builtin");
  }, []);

  useEffect(() => {
    void safeAction(load);
  }, [load]);

  const testN8n = () =>
    void safeAction(async () => {
      const result = (await api("/api/n8n/test", {
        method: "POST",
        body: JSON.stringify({ n8n_webhook_url: n8nUrl }),
      })) as AnyRecord | null;
      if (result?.reachable) {
        toast.success(String(result.message || "n8n workflow reachable"));
      } else {
        toast.info(String(result?.error || result?.details || "n8n is unavailable on port 5678"));
      }
    }, "n8n test failed");

  const saveMode = (nextMode: "builtin" | "n8n") =>
    void safeAction(async () => {
      setMode(nextMode);
      await api("/api/n8n/config", {
        method: "POST",
        body: JSON.stringify({
          mode: nextMode,
          n8n_webhook_url: n8nUrl,
          auto_dispatch: nextMode === "n8n",
        }),
      });
      await load();
      toast.success(
        nextMode === "builtin"
          ? "Built-In VICECLIP Automation activated"
          : "External n8n webhook automation activated"
      );
    }, "Automation mode could not be saved");

  const filteredSkills = useMemo(() => {
    const q = skillFilter.trim().toLowerCase();
    if (!q) return skills;
    return skills.filter((sk) =>
      `${sk.name || ""} ${sk.id || ""} ${sk.description || ""}`.toLowerCase().includes(q)
    );
  }, [skills, skillFilter]);

  const routerAvailable = router.available === true;
  const fallbackChain = Array.isArray(router.fallback_chain)
    ? (router.fallback_chain as Array<string | { provider?: string; model?: string; task?: string; available?: boolean }>)
    : [];
  const operativeRoster: Operative[] = agents.map((agent, index) => ({
    id: String(agent.id || index),
    name: String(agent.name || agent.id || `Operative ${index + 1}`),
    status: String(agent.status || (agent.active ? "running" : "idle")),
    active: agent.active === true,
  }));

  return (
    <ViewFrame title="Autonomous production crew, AI Router & skills">
      <CommandBanner view="agents" />

      <ScrollArea className="min-h-0 flex-1 pr-1">
        <div className="grid grid-cols-1 gap-4 pb-6 lg:grid-cols-2">
          <div className="space-y-4">
            <Card className="p-4.5">
              <OperativeSwitcher
                mode={operativeMode}
                onModeChange={onOperativeModeChange}
                operatives={operativeRoster}
                selectedId={selectedOperativeId}
                onSelect={setSelectedOperativeId}
              />
            </Card>

            <Card className="p-4.5">
              <div className="flex items-center justify-between">
                <p className="hud-tag text-[var(--vice-accent)]">Studio Operative Roster</p>
                <Badge tone="green">{agents.filter((a) => a.active).length} Active</Badge>
              </div>
              <div className="mt-3 grid grid-cols-1 gap-2.5">
                {agents.map((agent, index) => (
                  <SpotlightCard
                    key={String(agent.id || index)}
                    spotlightColor={agent.active ? "#36e39b" : "#ff2e93"}
                    className="flex items-center gap-3 p-3"
                  >
                    <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-white/10 bg-black/30 text-[var(--vice-accent)]">
                      <Bot size={16} />
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2">
                        <span className="truncate text-xs font-bold text-white">
                          {String(agent.name || agent.id || "Autonomous agent")}
                        </span>
                        <Badge tone={agent.active || agent.status === "running" ? "green" : "muted"}>
                          {String(agent.status || (agent.active ? "running" : "idle"))}
                        </Badge>
                      </div>
                      <p className="mt-0.5 truncate text-[11px] text-muted">
                        {String(agent.role || "Studio automation agent")}
                      </p>
                    </div>
                    <Switch
                      checked={Boolean(agent.active)}
                      ariaLabel={`Toggle ${String(agent.name || agent.id)}`}
                      onCheckedChange={() =>
                        void safeAction(async () => {
                          await api("/api/agents/toggle", {
                            method: "POST",
                            body: JSON.stringify({ id: agent.id, active: !agent.active }),
                          });
                          await load();
                        }, "Agent toggle failed")
                      }
                    />
                  </SpotlightCard>
                ))}
                {agents.length === 0 && (
                  <Empty
                    icon={<Bot size={24} />}
                    title="No agent telemetry"
                    detail="Backend agent status will appear here."
                  />
                )}
              </div>
            </Card>
          </div>

          <div className="space-y-4">
            <Card className="p-4.5">
              <p className="hud-tag text-cyan">AI Router Failover Chain</p>
              <div className="mt-3 router-big">
                <Gauge className={routerAvailable ? "text-green" : "text-amber"} size={28} />
                <div className="min-w-0 flex-1">
                  <h3 className="text-sm font-bold text-white">
                    {String(router.status_label || (routerAvailable ? "Available" : "Offline / Check Key"))}
                  </h3>
                  <p className="mt-0.5 truncate font-mono text-[11px] text-muted">
                    {String(router.active_provider || "router")} //{" "}
                    {String(router.active_model || router.model || "No live model reported")}
                  </p>
                </div>
                <Badge tone={routerAvailable ? "green" : "gold"}>
                  {routerAvailable ? "READY" : "STANDBY"}
                </Badge>
              </div>
              {fallbackChain.length > 0 && (
                <div className="mt-3 flex flex-wrap gap-1.5">
                  {fallbackChain.slice(0, 8).map((item, idx) => {
                    if (typeof item === "string") {
                      return (
                        <Badge key={`${item}-${idx}`} tone="muted">
                          {item}
                        </Badge>
                      );
                    }
                    const label = `${item.task ? `${item.task}: ` : ""}${item.provider || "model"} // ${item.model || ""}`;
                    return (
                      <Badge key={`${label}-${idx}`} tone={item.available ? "cyan" : "muted"}>
                        {label}
                      </Badge>
                    );
                  })}
                </div>
              )}

              <div className="mt-5 border-t border-white/10 pt-4">
                <p className="hud-tag mb-2.5">Automation Routing Mode</p>
                <div className="grid grid-cols-2 gap-2 rounded-xl border border-white/10 bg-black/30 p-1">
                  <button
                    type="button"
                    onClick={() => saveMode("builtin")}
                    className={`cursor-pointer rounded-lg px-3 py-2.5 text-left text-xs transition-colors ${
                      mode === "builtin"
                        ? "border border-pink/45 bg-pink/15 text-pink"
                        : "border border-transparent text-muted hover:text-white"
                    }`}
                  >
                    <strong className="block">Built-In VICECLIP</strong>
                    <span className="mt-0.5 block font-mono text-[10px]">Zero Setup Scheduler</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => saveMode("n8n")}
                    className={`cursor-pointer rounded-lg px-3 py-2.5 text-left text-xs transition-colors ${
                      mode === "n8n"
                        ? "border border-cyan/45 bg-cyan/12 text-cyan"
                        : "border border-transparent text-muted hover:text-white"
                    }`}
                  >
                    <strong className="block">External n8n Webhook</strong>
                    <span className="mt-0.5 block font-mono text-[10px]">Port 5678 Bridge</span>
                  </button>
                </div>

                {mode === "n8n" && (
                  <div className="mt-3.5 space-y-2">
                    <p className="hud-tag">n8n Webhook URL</p>
                    <div className="flex gap-2">
                      <Input
                        value={n8nUrl}
                        onChange={(event) => setN8nUrl(event.target.value)}
                        aria-label="n8n Webhook URL"
                        placeholder="http://127.0.0.1:5678/webhook/viral-clip-ready"
                      />
                      <Button variant="outline" className="shrink-0 whitespace-nowrap" onClick={testN8n}>
                        Test n8n
                      </Button>
                    </div>
                    <p className="text-[11px] text-muted">{String(n8n.status || "External workflow configuration")}</p>
                  </div>
                )}
              </div>
            </Card>

            <Card className="p-4.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <p className="hud-tag text-gold">Installed Studio Skills</p>
                  <h3 className="mt-0.5 text-sm font-bold text-white">
                    {filteredSkills.length} of {skills.length} capabilities
                  </h3>
                </div>
                <div className="relative w-48">
                  <Search size={13} className="pointer-events-none absolute left-2.5 top-2.5 text-muted" />
                  <Input
                    value={skillFilter}
                    onChange={(event) => setSkillFilter(event.target.value)}
                    aria-label="Filter installed skills"
                    placeholder="Filter skills..."
                    className="h-8 pl-8 text-[11px]"
                  />
                </div>
              </div>

              <ScrollArea className="mt-3 h-56 pr-1">
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  {filteredSkills.map((skill, index) => (
                    <div
                      key={String(skill.id || index)}
                      className="rounded-lg border border-white/10 bg-black/25 p-2.5"
                    >
                      <div className="flex items-center gap-1.5">
                        <Wrench size={12} className="shrink-0 text-cyan" />
                        <span className="truncate font-mono text-[11px] font-semibold text-white">
                          {String(skill.name || skill.id)}
                        </span>
                      </div>
                      <p className="mt-1 line-clamp-2 text-[10px] leading-relaxed text-muted">
                        {String(skill.description || "Installed workspace skill")}
                      </p>
                    </div>
                  ))}
                  {filteredSkills.length === 0 && (
                    <div className="col-span-full py-6 text-center text-xs text-muted">
                      No skills match "{skillFilter}".
                    </div>
                  )}
                </div>
              </ScrollArea>
            </Card>
          </div>
        </div>
      </ScrollArea>
    </ViewFrame>
  );
}
