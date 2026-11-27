"""
backend/openmanus_bridge.py
OpenManus-Style Multi-Agent Orchestration Bridge

Integrates the 6 Factory Agents (Scout, Breaker, Librarian, Profiler, Maker, Editor)
into an autonomous multi-agent loop with:
  - Playwright headless browser control (lightweight OpenManus fallback)
  - Independent web browsing, search, and n8n workflow triggering
  - MCP-compatible tool registration for each agent
  - Shared workspace state machine (message board pattern)
  - Per-agent browser context isolation for safe concurrent operation

Compatible with FoundationAgents/OpenManus when available, falls back to
Playwright + asyncio for a zero-dependency autonomous agent runtime.
"""

import os
import sys
import json
import time
import asyncio
import threading
import traceback
from pathlib import Path
from typing import Dict, Any, List, Optional, Callable, Coroutine
from dataclasses import dataclass, field
from enum import Enum

from backend.config import WORKSPACE_DIR, BASE_DIR, OUTPUT_DIR


# ─────────────────────────────────────────────────────────────────────────────
# Constants & Paths
# ─────────────────────────────────────────────────────────────────────────────
OPENMANUS_STATE_PATH = WORKSPACE_DIR / "openmanus_state.json"
OPENMANUS_LOGS_DIR = WORKSPACE_DIR / "openmanus_logs"
N8N_WEBHOOK_URL = os.environ.get("N8N_WEBHOOK_URL", "http://localhost:5678/webhook/auto-publish")


class AgentRole(str, Enum):
    SCOUT = "scout"           # Trend Scout — searches web for viral trends
    BREAKER = "breaker"       # Clip Breaker — identifies viral moments in long-form
    LIBRARIAN = "librarian"   # Asset Librarian — manages SFX, fonts, overlays
    PROFILER = "profiler"     # Creator Profiler — analyzes creator editing styles
    MAKER = "maker"           # Clip Maker — renders and assembles clips
    EDITOR = "editor"         # Style Editor — applies and tweaks editing presets


class AgentStatus(str, Enum):
    IDLE = "idle"
    WORKING = "working"
    WAITING = "waiting"
    ERROR = "error"
    COMPLETED = "completed"


@dataclass
class AgentMessage:
    """Inter-agent message on the shared board."""
    sender: str
    recipient: str  # "*" for broadcast
    content: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)


@dataclass
class AgentState:
    """Runtime state for a single autonomous agent."""
    role: AgentRole
    status: AgentStatus = AgentStatus.IDLE
    current_task: str = ""
    last_result: str = ""
    error_count: int = 0
    iterations: int = 0
    browser_context_id: Optional[str] = None


# ─────────────────────────────────────────────────────────────────────────────
# Shared Message Board (Thread-Safe)
# ─────────────────────────────────────────────────────────────────────────────
class SharedMessageBoard:
    """Thread-safe message board for inter-agent communication."""

    def __init__(self, max_messages: int = 500):
        self._lock = threading.Lock()
        self._messages: List[AgentMessage] = []
        self._counter = 0
        self._max_messages = max_messages

    def post(self, sender: str, recipient: str, content: str, metadata: Optional[Dict[str, Any]] = None):
        with self._lock:
            self._counter += 1
            msg = AgentMessage(
                sender=sender,
                recipient=recipient,
                content=content,
                metadata=metadata or {},
                timestamp=time.time()
            )
            self._messages.append(msg)
            if len(self._messages) > self._max_messages:
                self._messages.pop(0)
            return self._counter

    def read(self, recipient: str, since_index: int = 0) -> List[AgentMessage]:
        with self._lock:
            return [
                m for i, m in enumerate(self._messages)
                if i >= since_index and (m.recipient == recipient or m.recipient == "*")
            ]

    def all_messages(self) -> List[Dict[str, Any]]:
        with self._lock:
            return [
                {
                    "sender": m.sender,
                    "recipient": m.recipient,
                    "content": m.content,
                    "metadata": m.metadata,
                    "timestamp": m.timestamp
                }
                for m in self._messages
            ]

    def clear(self):
        with self._lock:
            self._messages.clear()
            self._counter = 0


# Global singleton
MESSAGE_BOARD = SharedMessageBoard()


# ─────────────────────────────────────────────────────────────────────────────
# Playwright Browser Pool (Lightweight OpenManus Runtime)
# ─────────────────────────────────────────────────────────────────────────────
class PlaywrightBrowserPool:
    """
    Manages a pool of isolated Playwright browser contexts for concurrent agent use.
    Each agent gets its own browser context with separate cookies, localStorage, and history.
    Falls back gracefully if Playwright is not installed (agents operate without browser).
    """

    def __init__(self):
        self._browser = None
        self._contexts: Dict[str, Any] = {}
        self._playwright = None
        self._lock = threading.Lock()
        self._initialized = False

    async def _ensure_initialized(self):
        if self._initialized:
            return
        try:
            from playwright.async_api import async_playwright
            self._playwright = await async_playwright().__aenter__()
            self._browser = await self._playwright.chromium.launch(
                headless=True,
                args=[
                    "--no-sandbox",
                    "--disable-setuid-sandbox",
                    "--disable-gpu",
                    "--disable-dev-shm-usage",
                    "--window-size=1280,720"
                ]
            )
            self._initialized = True
            print("[OpenManusBridge] ✓ Playwright headless Chromium browser pool initialized.")
        except ImportError:
            print("[OpenManusBridge] ⚠ Playwright not fully configured. Agents will operate without browser capabilities.")
            self._initialized = True
        except Exception as e:
            print(f"[OpenManusBridge] ⚠ Browser pool init note: {e}. Agents will operate without browser.")
            self._initialized = True

    async def get_context(self, agent_id: str):
        """Gets or creates an isolated browser context for the given agent."""
        await self._ensure_initialized()
        if not self._browser:
            return None
        if agent_id not in self._contexts:
            ctx = await self._browser.new_context(
                viewport={"width": 1280, "height": 720},
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
            )
            self._contexts[agent_id] = ctx
        return self._contexts[agent_id]

    async def navigate(self, agent_id: str, url: str, wait_ms: int = 3000) -> Optional[str]:
        """Navigates the agent's browser to a URL and returns the page content."""
        ctx = await self.get_context(agent_id)
        if not ctx:
            return None
        try:
            page = await ctx.new_page()
            await page.goto(url, wait_until="domcontentloaded", timeout=15000)
            await page.wait_for_timeout(wait_ms)
            content = await page.content()
            await page.close()
            return content
        except Exception as e:
            print(f"[OpenManusBridge] Browser navigate error for {agent_id}: {e}")
            return None

    async def search_web(self, agent_id: str, query: str) -> Optional[str]:
        """Performs a web search using the agent's browser context."""
        encoded_query = query.replace(" ", "+")
        search_url = f"https://www.google.com/search?q={encoded_query}"
        return await self.navigate(agent_id, search_url, wait_ms=2000)

    async def close_all(self):
        """Closes all browser contexts and the browser."""
        for ctx in self._contexts.values():
            try:
                await ctx.close()
            except Exception:
                pass
        self._contexts.clear()
        if self._browser:
            try:
                await self._browser.close()
            except Exception:
                pass
        if self._playwright:
            try:
                await self._playwright.__aexit__(None, None, None)
            except Exception:
                pass
        self._initialized = False


BROWSER_POOL = PlaywrightBrowserPool()


# ─────────────────────────────────────────────────────────────────────────────
# MCP-Compatible Tool Registry
# ─────────────────────────────────────────────────────────────────────────────
class AgentToolRegistry:
    """
    Registers and resolves tools available to each agent.
    Compatible with MCP (Model Context Protocol) tool schema format.
    """

    def __init__(self):
        self._tools: Dict[str, Dict[str, Callable]] = {}

    def register(self, agent_role: str, tool_name: str, fn: Callable, description: str = ""):
        if agent_role not in self._tools:
            self._tools[agent_role] = {}
        self._tools[agent_role][tool_name] = fn

    def get_tools(self, agent_role: str) -> Dict[str, Callable]:
        return self._tools.get(agent_role, {})

    def list_tools(self, agent_role: str) -> List[str]:
        return list(self._tools.get(agent_role, {}).keys())

    def invoke(self, agent_role: str, tool_name: str, **kwargs) -> Any:
        tools = self._tools.get(agent_role, {})
        if tool_name not in tools:
            raise ValueError(f"Tool '{tool_name}' not registered for agent '{agent_role}'")
        return tools[tool_name](**kwargs)


TOOL_REGISTRY = AgentToolRegistry()


# ─────────────────────────────────────────────────────────────────────────────
# Built-in Agent Tools
# ─────────────────────────────────────────────────────────────────────────────
def tool_read_workspace_file(relative_path: str) -> str:
    """Reads a file from the workspace directory."""
    target = WORKSPACE_DIR / relative_path
    if target.exists() and target.is_file():
        return target.read_text(encoding="utf-8", errors="replace")[:50000]
    return f"File not found: {relative_path}"


def tool_write_workspace_file(relative_path: str, content: str) -> str:
    """Writes content to a file in the workspace directory."""
    target = WORKSPACE_DIR / relative_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return f"Written {len(content)} bytes to {relative_path}"


def tool_list_output_clips() -> str:
    """Lists all rendered clips in the output directory."""
    clips = []
    for f in sorted(OUTPUT_DIR.glob("*_rendered.mp4")):
        clips.append(f"{f.name} ({f.stat().st_size // 1024} KB)")
    return json.dumps(clips, indent=2)


def tool_list_ready_uploads() -> str:
    """Lists all clips ready for upload."""
    from backend.config import READY_TO_UPLOAD_DIR
    uploads = []
    ready_res = READY_TO_UPLOAD_DIR.resolve()
    for f in sorted(READY_TO_UPLOAD_DIR.rglob("*.mp4")):
        if f.is_file() and "capcut_drafts" not in f.parts:
            try:
                rel = "/".join(f.resolve().relative_to(ready_res).parts)
            except Exception:
                rel = f.name
            uploads.append(f"{rel} ({f.stat().st_size // 1024} KB)")
    return json.dumps(uploads, indent=2)


def tool_trigger_n8n_webhook(payload: Dict[str, Any]) -> str:
    """Triggers the n8n auto-publisher webhook with the given payload."""
    try:
        import urllib.request
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            N8N_WEBHOOK_URL,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            return f"n8n webhook triggered: HTTP {resp.status}"
    except Exception as e:
        return f"n8n webhook error: {e}"


def tool_post_to_board(sender: str, recipient: str, content: str) -> str:
    """Posts a message to the shared agent message board."""
    seq = MESSAGE_BOARD.post(sender, recipient, content)
    return f"Posted message #{seq} from {sender} to {recipient}"


def tool_read_board(recipient: str, since_index: int = 0) -> str:
    """Reads messages from the shared board for a specific recipient."""
    messages = MESSAGE_BOARD.read(recipient, since_index)
    return json.dumps([
        {"sender": m.sender, "content": m.content[:200], "timestamp": m.timestamp}
        for m in messages
    ], indent=2)


# Register built-in tools for all agents
def _register_default_tools():
    for role in AgentRole:
        TOOL_REGISTRY.register(role.value, "read_workspace_file", tool_read_workspace_file, "Read a file from workspace/")
        TOOL_REGISTRY.register(role.value, "write_workspace_file", tool_write_workspace_file, "Write a file to workspace/")
        TOOL_REGISTRY.register(role.value, "list_output_clips", tool_list_output_clips, "List rendered clips")
        TOOL_REGISTRY.register(role.value, "list_ready_uploads", tool_list_ready_uploads, "List upload-ready clips")
        TOOL_REGISTRY.register(role.value, "trigger_n8n_webhook", tool_trigger_n8n_webhook, "Trigger n8n auto-publisher")
        TOOL_REGISTRY.register(role.value, "post_to_board", lambda s, r, c: tool_post_to_board(s, r, c), "Post agent message")
        TOOL_REGISTRY.register(role.value, "read_board", lambda r, s=0: tool_read_board(r, s), "Read agent messages")


_register_default_tools()


# ─────────────────────────────────────────────────────────────────────────────
# Autonomous Agent Loop (OpenManus-compatible iteration pattern)
# ─────────────────────────────────────────────────────────────────────────────
class AutonomousAgent:
    """
    A single autonomous agent that runs in an OpenManus-style think-act-observe loop.
    Each agent can:
      - Browse the web via its own Playwright context
      - Read/write workspace files
      - Post/read from the shared message board
      - Execute registered tools
      - Call Gemini for reasoning (via gemini_utils)
    """

    def __init__(self, role: AgentRole, task_description: str = ""):
        self.role = role
        self.state = AgentState(role=role)
        self.task_description = task_description
        self.max_iterations = 10
        self._log_path = OPENMANUS_LOGS_DIR / f"{role.value}_agent.log"
        OPENMANUS_LOGS_DIR.mkdir(parents=True, exist_ok=True)

    def _log(self, message: str):
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        line = f"[{timestamp}] [{self.role.value.upper()}] {message}\n"
        try:
            with open(self._log_path, "a", encoding="utf-8") as f:
                f.write(line)
        except Exception:
            pass
        print(line.strip())

    async def _think(self, context: str) -> Dict[str, Any]:
        """
        Uses Gemini to reason about the current context and decide the next action.
        Returns a dict with 'thought', 'action', and 'action_input' keys.
        """
        try:
            from backend.gemini_utils import call_gemini_with_fallback
            system_prompt = (
                f"You are the {self.role.value.upper()} agent in a 6-agent autonomous content factory.\n"
                f"Your task: {self.task_description}\n"
                f"Available tools: {TOOL_REGISTRY.list_tools(self.role.value)}\n"
                f"Respond with JSON: {{\"thought\": \"...\", \"action\": \"tool_name_or_FINISH\", \"action_input\": {{...}}}}\n"
                f"Use action='FINISH' with action_input={{\"result\": \"summary\"}} when your task is complete."
            )
            response = call_gemini_with_fallback(
                prompt=f"Context:\n{context}\n\nDecide your next action.",
                system_prompt=system_prompt,
                max_tokens=1024
            )
            # Parse JSON from response
            text = response if isinstance(response, str) else str(response)
            # Extract JSON block
            json_start = text.find("{")
            json_end = text.rfind("}") + 1
            if json_start >= 0 and json_end > json_start:
                return json.loads(text[json_start:json_end])
            return {"thought": "Could not parse response", "action": "FINISH", "action_input": {"result": text}}
        except Exception as e:
            self._log(f"Think error: {e}")
            return {"thought": f"Error: {e}", "action": "FINISH", "action_input": {"result": f"Error: {e}"}}

    async def _act(self, action: str, action_input: Dict[str, Any]) -> str:
        """Executes a tool or finishes the agent loop."""
        if action == "FINISH":
            return action_input.get("result", "Task completed.")

        if action == "browse_web":
            url = action_input.get("url", "")
            content = await BROWSER_POOL.navigate(self.role.value, url)
            return content[:5000] if content else "Failed to load page."

        if action == "search_web":
            query = action_input.get("query", "")
            content = await BROWSER_POOL.search_web(self.role.value, query)
            return content[:5000] if content else "Search failed."

        try:
            result = TOOL_REGISTRY.invoke(self.role.value, action, **action_input)
            return str(result)
        except Exception as e:
            return f"Tool error: {e}"

    async def run(self) -> str:
        """
        Runs the autonomous agent loop: think → act → observe → repeat.
        Returns the final result string.
        """
        self.state.status = AgentStatus.WORKING
        self._log(f"Starting task: {self.task_description}")

        context_history: List[str] = [f"Task: {self.task_description}"]
        final_result = ""

        for iteration in range(self.max_iterations):
            self.state.iterations = iteration + 1

            # Think
            decision = await self._think("\n".join(context_history[-10:]))
            thought = decision.get("thought", "")
            action = decision.get("action", "FINISH")
            action_input = decision.get("action_input", {})

            self._log(f"[Iter {iteration + 1}] Thought: {thought}")
            self._log(f"[Iter {iteration + 1}] Action: {action}({json.dumps(action_input)[:200]})")

            # Act
            observation = await self._act(action, action_input)
            self._log(f"[Iter {iteration + 1}] Observation: {observation[:300]}")

            context_history.append(f"Thought: {thought}\nAction: {action}\nObservation: {observation[:500]}")

            if action == "FINISH":
                final_result = observation
                break

            # Post progress to message board
            MESSAGE_BOARD.post(
                sender=self.role.value,
                recipient="*",
                content=f"[Iter {iteration + 1}] {thought[:100]}",
                metadata={"action": action, "iteration": iteration + 1}
            )

        self.state.status = AgentStatus.COMPLETED
        self.state.last_result = final_result[:500]
        self._log(f"Completed: {final_result[:300]}")

        return final_result


# ─────────────────────────────────────────────────────────────────────────────
# Multi-Agent Orchestrator
# ─────────────────────────────────────────────────────────────────────────────
class OpenManusOrchestrator:
    """
    Spawns and coordinates the 6 Factory Agents in parallel or sequential pipelines.
    Manages the shared message board, browser pool, and workspace state.
    """

    def __init__(self):
        self.agents: Dict[str, AutonomousAgent] = {}
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._state_path = OPENMANUS_STATE_PATH

    def _create_agents(self, tasks: Optional[Dict[str, str]] = None) -> Dict[str, AutonomousAgent]:
        default_tasks = {
            AgentRole.SCOUT: "Search the web for the latest viral gaming Reels trends on Instagram and YouTube Shorts. Find top-performing content from Indian gaming creators.",
            AgentRole.BREAKER: "Analyze the source video to identify the most viral-potential moments. Score each segment by engagement potential, punchline density, and viewer retention hooks.",
            AgentRole.LIBRARIAN: "Audit and organize the SFX library, font assets, and overlay graphics. Ensure all assets referenced in presets exist on disk.",
            AgentRole.PROFILER: "Analyze editing styles of top gaming creators (GamerFleet, Techno Gamerz, CarryMinati). Document their subtitle fonts, color palettes, zoom timings, and SFX patterns.",
            AgentRole.MAKER: "Render the selected clips using the ffmpeg renderer with the latest style preset. Verify output quality and generate thumbnail variants.",
            AgentRole.EDITOR: "Fine-tune editing parameters: subtitle pop-in scale, color coding thresholds, SFX volume levels, and camera shake intensity based on profiler findings.",
        }
        agents = {}
        for role in AgentRole:
            task = (tasks or {}).get(role.value, default_tasks.get(role, f"Execute {role.value} duties."))
            agent = AutonomousAgent(role=role, task_description=task)
            agents[role.value] = agent
        return agents

    def get_orchestrator_status(self) -> Dict[str, Any]:
        """Returns current status of all agents for the UI."""
        agent_states = {}
        for role_name, agent in self.agents.items():
            agent_states[role_name] = {
                "role": agent.role.value,
                "status": agent.state.status.value,
                "current_task": agent.state.current_task,
                "iterations": agent.state.iterations,
                "last_result": agent.state.last_result[:200],
                "error_count": agent.state.error_count
            }
        return {
            "running": self._running,
            "agents": agent_states,
            "message_board_count": len(MESSAGE_BOARD._messages),
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
        }

    async def _run_all_agents(self, tasks: Optional[Dict[str, str]] = None):
        """Runs all 6 agents concurrently."""
        self.agents = self._create_agents(tasks)
        self._running = True

        try:
            # Phase 1: Scout + Profiler (research phase, run in parallel)
            print("[OpenManus] ═══ Phase 1: Research (Scout + Profiler) ═══")
            research_results = await asyncio.gather(
                self.agents[AgentRole.SCOUT.value].run(),
                self.agents[AgentRole.PROFILER.value].run(),
                return_exceptions=True
            )
            for i, r in enumerate(research_results):
                if isinstance(r, Exception):
                    print(f"[OpenManus] Phase 1 agent error: {r}")

            # Phase 2: Librarian + Breaker (preparation phase)
            print("[OpenManus] ═══ Phase 2: Preparation (Librarian + Breaker) ═══")
            prep_results = await asyncio.gather(
                self.agents[AgentRole.LIBRARIAN.value].run(),
                self.agents[AgentRole.BREAKER.value].run(),
                return_exceptions=True
            )
            for i, r in enumerate(prep_results):
                if isinstance(r, Exception):
                    print(f"[OpenManus] Phase 2 agent error: {r}")

            # Phase 3: Editor → Maker (production pipeline)
            print("[OpenManus] ═══ Phase 3: Production (Editor → Maker) ═══")
            await self.agents[AgentRole.EDITOR.value].run()
            await self.agents[AgentRole.MAKER.value].run()

            # Save final state
            self._save_state()
            print("[OpenManus] ═══ All 6 agents completed. ═══")

        except Exception as e:
            print(f"[OpenManus] Orchestrator error: {e}")
            traceback.print_exc()
        finally:
            self._running = False

    def _save_state(self):
        """Persists orchestrator state to disk."""
        try:
            state = self.get_orchestrator_status()
            state["messages"] = MESSAGE_BOARD.all_messages()[-50:]
            self._state_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self._state_path, "w", encoding="utf-8") as f:
                json.dump(state, f, indent=2, default=str)
        except Exception as e:
            print(f"[OpenManus] State save error: {e}")

    def load_state(self) -> Dict[str, Any]:
        """Loads the last saved orchestrator state."""
        if self._state_path.exists():
            try:
                with open(self._state_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {"running": False, "agents": {}, "message_board_count": 0}

    def run_in_background(self, tasks: Optional[Dict[str, str]] = None):
        """Launches the multi-agent orchestrator in a background thread."""
        if self._running:
            print("[OpenManus] Orchestrator already running. Ignoring duplicate launch.")
            return

        def _thread_target():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                loop.run_until_complete(self._run_all_agents(tasks))
            finally:
                loop.close()

        self._thread = threading.Thread(target=_thread_target, daemon=True, name="OpenManus-Orchestrator")
        self._thread.start()
        print("[OpenManus] ✓ 6-Agent Orchestrator launched in background thread.")


# ─────────────────────────────────────────────────────────────────────────────
# Module-level singleton
# ─────────────────────────────────────────────────────────────────────────────
ORCHESTRATOR = OpenManusOrchestrator()


def launch_openmanus_factory(tasks: Optional[Dict[str, str]] = None):
    """Public API to launch the OpenManus multi-agent factory."""
    ORCHESTRATOR.run_in_background(tasks)


def get_openmanus_status() -> Dict[str, Any]:
    """Public API to query current orchestrator status for the web UI."""
    if ORCHESTRATOR._running:
        return ORCHESTRATOR.get_orchestrator_status()
    return ORCHESTRATOR.load_state()
