/**
 * frontend/app.js
 * Viral Clipping Studio 4.0 - Universal 4-Hub Dashboard & 24/7 AI Clipper
 * Zero-dependency modern ES6 client application.
 */

// Global Application State
const state = {
  currentHub: "radar",
  theme: "universal_pro",
  detectedGame: "universal_pro",
  autoPilot: true,
  redClipLine: 2.5,
  dailyCap: 10,
  capturedToday: 0,
  activeCreator: "gamerfleet",
  activeJobId: null,
  activeVideoUrl: null,
  garageFilterStatus: "all",
  garageFilterMood: "all",
  lastLogId: 0,
  activeLogFilter: "ALL",
  radarData: [],
  recentSpikes: []
};

// ==============================================================================
// TOAST NOTIFICATION HELPER
// ==============================================================================
function showToast(message, type = "info") {
  const container = document.getElementById("toastContainer");
  if (!container) return;
  const t = document.createElement("div");
  t.className = `toast ${type}`;
  let icon = "ℹ️";
  if (type === "warning") icon = "⚠️";
  if (type === "success") icon = "✓";
  if (type === "error") icon = "✕";
  t.innerHTML = `<span style="font-size: 14px;">${icon}</span><span>${message}</span>`;
  container.appendChild(t);
  setTimeout(() => {
    t.style.opacity = "0";
    t.style.transform = "translateY(-8px)";
    t.style.transition = "all 0.2s ease";
    setTimeout(() => t.remove(), 250);
  }, 4500);
}

// ==============================================================================
// INITIALIZATION
// ==============================================================================
document.addEventListener("DOMContentLoaded", async () => {
  initHubTabs();
  initThemeSwitcher();
  initClipperControls();
  initCuttingRoomControls();
  initGarageFilters();
  initLogConsole();
  initModalPlayer();
  initN8nConfig();

  // Load saved UI settings
  await loadUiSettings();

  // Initial Data Fetch
  await refreshRadar();
  await refreshClipperStatus();
  await refreshCuttingRoomJobs();
  await refreshGarage();
  await refreshAiHealth();
  await refreshSocialStatus();
  await refreshGrowthHealth();
  await fetchLogs();

  // Background Polling Loops
  setInterval(refreshRadar, 4000);
  setInterval(refreshClipperStatus, 3000);
  setInterval(refreshCuttingRoomJobs, 2500);
  setInterval(refreshAiHealth, 6000);
  setInterval(refreshSocialStatus, 5000);
  setInterval(refreshGrowthHealth, 5000);
  setInterval(fetchLogs, 1500);
});

// ==============================================================================
// 1. HUB NAVIGATION TABS & HEADER BREADCRUMB
// ==============================================================================
function initHubTabs() {
  const tabs = document.querySelectorAll(".hub-tab-btn");
  tabs.forEach(btn => {
    btn.addEventListener("click", () => {
      const targetHub = btn.getAttribute("data-hub");
      switchHub(targetHub);
    });
  });

  // Collapsible Left Sidebar toggle button
  const collapseBtn = document.getElementById("sidebarCollapseBtn");
  if (collapseBtn) {
    collapseBtn.addEventListener("click", () => {
      const sidebar = document.getElementById("sidebarNav");
      if (sidebar) {
        sidebar.classList.toggle("collapsed");
      }
    });
  }

  // Quick Test Live Stream Capture Bar
  document.getElementById("btnQuickCaptureSubmit")?.addEventListener("click", async () => {
    const input = document.getElementById("quickCaptureInput");
    const url = input ? input.value.trim() : "";
    if (!url) {
      showToast("Please enter a valid live stream URL or video link", "warning");
      return;
    }
    const btn = document.getElementById("btnQuickCaptureSubmit");
    if (btn) {
      btn.innerText = "Capturing 30s...";
      btn.disabled = true;
    }
    try {
      showToast("Starting live capture via yt-dlp + ffmpeg...", "info");
      const res = await fetch("/api/clipper/capture_url", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ stream_url: url, creator_name: "test_capture", duration: 30 })
      });
      const data = await res.json();
      if (data.success) {
        showToast(data.message || "Capture complete!", "success");
        input.value = "";
        switchHub("garage");
        await refreshGarage();
      } else {
        showToast(data.error || "Capture failed", "error");
      }
    } catch (err) {
      showToast("Capture request error: " + err.message, "error");
    } finally {
      if (btn) {
        btn.innerText = "Test Live Capture";
        btn.disabled = false;
      }
    }
  });
}

function switchHub(hubName) {
  state.currentHub = hubName;
  document.querySelectorAll(".hub-tab-btn").forEach(b => {
    b.classList.toggle("active", b.getAttribute("data-hub") === hubName);
  });
  document.querySelectorAll(".hub-view").forEach(v => {
    v.classList.toggle("active", v.id === `hub-${hubName}`);
  });

  const titleEl = document.getElementById("headerHubTitle");
  if (titleEl) {
    const titles = {
      radar: { icon: "📡", name: "Stream Radar", sub: "Multi-Platform Live Harvester" },
      clipper: { icon: "⚡", name: "24/7 Clipper Engine", sub: "Dual-Trigger AI Viral Harvester" },
      cutting_room: { icon: "🎬", name: "Live Cutting Room", sub: "6-Layer Viral Video Editor" },
      garage: { icon: "📦", name: "Clip Garage & Schedule", sub: "IST Distribution & Queue" }
    };
    const cur = titles[hubName] || titles.radar;
    titleEl.innerHTML = `
      <span class="hub-title-icon">${cur.icon}</span>
      <span class="hub-title-text">${cur.name}</span>
      <span class="hub-title-sub">${cur.sub}</span>
    `;
  }

  if (hubName === "clipper") {
    renderVelocityCanvas();
  }
}

// ==============================================================================
// 2. THEME & GAME-ADAPTIVE SKIN SWITCHER
// ==============================================================================
async function loadUiSettings() {
  try {
    const res = await fetch("/api/ui/theme");
    if (res.ok) {
      const data = await res.json();
      if (data.theme) {
        state.theme = data.theme;
        const sel = document.getElementById("themeSelect");
        if (sel) sel.value = data.theme;
        applyTheme(data.theme);
      }
    }
  } catch (e) {
    console.warn("Notice: could not load UI settings", e);
  }
}

function initThemeSwitcher() {
  const select = document.getElementById("themeSelect");
  if (!select) return;

  select.addEventListener("change", async (e) => {
    const chosenTheme = e.target.value;
    state.theme = chosenTheme;
    applyTheme(chosenTheme);

    try {
      await fetch("/api/ui/theme", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ theme: chosenTheme })
      });
    } catch (err) {
      console.warn("Theme save notice:", err);
    }
  });
}

function applyTheme(themeName) {
  document.body.className = "";
  if (themeName === "auto") {
    // Auto-skin based on detected game of active creator or current clip
    const gameSkin = state.detectedGame || "universal_pro";
    document.body.classList.add(`theme-${gameSkin}`);
  } else {
    document.body.classList.add(`theme-${themeName}`);
  }
}

function updateDetectedGameTheme(gameThemeId) {
  if (gameThemeId) {
    state.detectedGame = gameThemeId;
    if (state.theme === "auto") {
      applyTheme("auto");
    }
  }
}

// ==============================================================================
// 3. HUB 1: STREAM RADAR
// ==============================================================================
async function refreshRadar() {
  try {
    const res = await fetch("/api/radar/live");
    if (!res.ok) return;
    const creators = await res.json();
    state.radarData = creators;

    renderRadarTable(creators);

    const liveCount = creators.filter(c => c.is_live).length;
    document.getElementById("radarLiveCount").innerText = liveCount;
    document.getElementById("radarTotalCount").innerText = creators.length;
    document.getElementById("radarLastScan").innerText = new Date().toLocaleTimeString();

    // Check first active streamer's game for auto-skin
    const topLive = creators.find(c => c.is_live) || creators[0];
    if (topLive && topLive.game_theme) {
      updateDetectedGameTheme(topLive.game_theme);
    }
  } catch (err) {
    console.warn("Radar fetch notice:", err);
  }
}

function renderRadarTable(creators) {
  const tbody = document.getElementById("radarTableBody");
  if (!tbody) return;

  tbody.innerHTML = creators.map((c, idx) => {
    const isLive = c.is_live;
    let platClass = "offline";
    if (c.platform === "youtube") platClass = "yt";
    if (c.platform === "twitch") platClass = "twitch";
    if (c.platform === "kick") platClass = "kick";

    const vel = (c.chat_velocity !== undefined && c.chat_velocity !== null) ? c.chat_velocity : 0.0;
    const heat = (c.heat_score !== undefined && c.heat_score !== null) ? c.heat_score : 0;
    const starCount = (c.hype_stars !== undefined && c.hype_stars !== null) ? c.hype_stars : 0;
    const stars = isLive ? ("★".repeat(starCount) + "☆".repeat(5 - starCount)) : "☆☆☆☆☆";
    const sparklineSvg = generateSparklineSvg(c.sparkline || [0, 0, 0, 0, 0]);
    const heatClass = heat >= 75 ? "hot" : "";

    return `
      <tr>
        <td style="font-weight: 800; color: var(--text-dim);">#${idx + 1}</td>
        <td>
          <div class="creator-cell">
            <div class="creator-avatar">
              ${c.avatar_url ? `<img src="${c.avatar_url}" alt="${c.display}">` : c.display.slice(0, 2).toUpperCase()}
            </div>
            <div class="creator-info">
              <div class="name">${c.display}</div>
              <div class="title" title="${c.stream_title}">${c.stream_title || "Gaming Live Stream"}</div>
            </div>
          </div>
        </td>
        <td>
          <span class="badge-platform ${platClass}">${c.platform_badge || "⚫ OFFLINE"}</span>
        </td>
        <td>
          <span class="badge-game">${c.game || "Universal"}</span>
        </td>
        <td>
          <div style="display: flex; align-items: center; gap: 8px;">
            <div class="sparkline-svg">${sparklineSvg}</div>
            <span style="font-weight: 700; font-size: 11px; color: ${isLive ? '#ef4444' : 'var(--text-dim)'};">
              ${vel.toFixed(1)} msgs/m
            </span>
          </div>
        </td>
        <td>
          <div class="heat-badge ${heatClass}">
            <span>🔥</span> ${heat}
          </div>
        </td>
        <td>
          <div class="hype-stars" title="5-Star Hype Meter">${stars}</div>
        </td>
        <td>
          <button class="btn-clip-action" onclick="handleManualClipNow('${c.name}')">
            ⚡ Clip Now
          </button>
        </td>
      </tr>
    `;
  }).join("");
}

function generateSparklineSvg(points) {
  if (!points || points.length === 0) return "";
  const min = Math.min(...points);
  const max = Math.max(...points);
  if (max === 0 || (min === 0 && max === 0)) {
    return `<svg width="70" height="20"><path d="M 0 10 L 70 10" fill="none" stroke="rgba(255,255,255,0.15)" stroke-width="1.5"/></svg>`;
  }
  const range = max - min || 1;
  const width = 140;
  const height = 28;

  const step = width / (points.length - 1);
  const coords = points.map((p, i) => {
    const x = (i * step).toFixed(1);
    const y = (height - ((p - min) / range) * (height - 6) - 3).toFixed(1);
    return `${x},${y}`;
  });

  const pathD = `M ${coords.join(" L ")}`;
  return `
    <svg viewBox="0 0 ${width} ${height}" class="sparkline-svg">
      <defs>
        <linearGradient id="sparkGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="var(--accent-primary)" stop-opacity="0.4"/>
          <stop offset="100%" stop-color="var(--accent-primary)" stop-opacity="0.0"/>
        </linearGradient>
      </defs>
      <path d="${pathD}" fill="none" stroke="var(--accent-primary)" stroke-width="2" stroke-linecap="round"/>
    </svg>
  `;
}

// 1-Click Search & Auto-Detect Creator
document.getElementById("btnDiscoverCreator")?.addEventListener("click", async () => {
  const input = document.getElementById("creatorSearchInput");
  const query = input ? input.value.trim() : "";
  if (!query) {
    showToast("Enter a creator name before running Auto-Detect.", "warning");
    input?.focus();
    return;
  }

  const btn = document.getElementById("btnDiscoverCreator");
  btn.innerText = "Searching...";
  btn.disabled = true;

  try {
    const discRes = await fetch("/api/creators/discover", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query })
    });
    const discData = await discRes.json();

    if (!discRes.ok) {
      showToast(discData.error || "Creator discovery failed.", "error");
      return;
    }
    if (discData.creator) {
      await fetch("/api/creators/add", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(discData.creator)
      });
      input.value = "";
      await refreshRadar();
      showToast(`Added ${discData.creator.display || discData.creator.name}`, "success");
    } else if (discData.error) {
      showToast(discData.error, "warning");
    } else if (!discData.platforms_found || discData.platforms_found.length === 0) {
      showToast(`No verified YouTube, Twitch, or Kick account found for "${query}".`, "warning");
    } else {
      showToast(`Discovery completed for "${query}" with no addable verified account.`, "warning");
    }
  } catch (err) {
    console.error("Auto-detect error:", err);
  } finally {
    btn.innerText = "🔍 Auto-Detect";
    btn.disabled = false;
  }
});

// Scan All Creators Now Button
document.getElementById("btnScanAll")?.addEventListener("click", async () => {
  const btn = document.getElementById("btnScanAll");
  btn.innerText = "Scanning...";
  btn.disabled = true;
  try {
    await fetch("/api/stream_watcher/scan_now", { method: "POST" });
    await refreshRadar();
  } catch (e) {
    console.error("Scan notice:", e);
  } finally {
    btn.innerHTML = "<span>🔄</span> Scan Now";
    btn.disabled = false;
  }
});

// ==============================================================================
// 4. HUB 2: 24/7 CLIPPER ENGINE
// ==============================================================================
async function refreshClipperStatus() {
  try {
    const res = await fetch("/api/stream_watcher/status");
    if (!res.ok) return;
    const data = await res.json();

    state.autoPilot = data.auto_pilot !== false;
    state.redClipLine = data.red_clip_line || 2.5;
    state.dailyCap = data.daily_clip_cap || 10;
    state.capturedToday = data.clips_captured_today || 0;
    state.recentSpikes = data.recent_spikes || [];

    const autoToggle = document.getElementById("autopilotToggle");
    if (autoToggle) autoToggle.checked = state.autoPilot;

    const redSlider = document.getElementById("redLineSlider");
    if (redSlider) redSlider.value = state.redClipLine;

    const redVal = document.getElementById("redLineVal");
    if (redVal) redVal.innerText = `${state.redClipLine}x`;

    const threshLbl = document.getElementById("graphThresholdLabel");
    if (threshLbl) threshLbl.innerText = `${state.redClipLine}x`;

    const capInput = document.getElementById("dailyCapInput");
    if (capInput) capInput.value = state.dailyCap;

    const capStatus = document.getElementById("dailyCapStatus");
    if (capStatus) capStatus.innerText = `Captured: ${state.capturedToday} / ${state.dailyCap}`;

    renderSpikesFeed(state.recentSpikes);
    if (state.currentHub === "clipper") {
      renderVelocityCanvas();
    }
  } catch (e) {
    console.warn("Clipper status notice:", e);
  }
}

function initClipperControls() {
  // Red Clip Line Slider
  const slider = document.getElementById("redLineSlider");
  slider?.addEventListener("input", (e) => {
    const val = parseFloat(e.target.value);
    state.redClipLine = val;
    document.getElementById("redLineVal").innerText = `${val}x`;
    document.getElementById("graphThresholdLabel").innerText = `${val}x`;
    renderVelocityCanvas();
    saveClipperConfig();
  });

  // Daily Cap Input
  const capInput = document.getElementById("dailyCapInput");
  capInput?.addEventListener("change", (e) => {
    state.dailyCap = parseInt(e.target.value) || 10;
    saveClipperConfig();
  });

  // Autopilot Master Toggle
  const autoToggle = document.getElementById("autopilotToggle");
  autoToggle?.addEventListener("change", async (e) => {
    state.autoPilot = e.target.checked;
    await fetch("/api/stream_watcher/autopilot", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ auto_pilot: state.autoPilot })
    });
  });

  // Manual Clip Button
  document.getElementById("btnManualClipNow")?.addEventListener("click", () => {
    handleManualClipNow(state.activeCreator || "gamerfleet");
  });
}

let saveConfigTimer = null;
function saveClipperConfig() {
  clearTimeout(saveConfigTimer);
  saveConfigTimer = setTimeout(async () => {
    try {
      await fetch("/api/clipper/config", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          red_clip_line: state.redClipLine,
          daily_clip_cap: state.dailyCap
        })
      });
    } catch (e) {
      console.warn("Config save notice:", e);
    }
  }, 400);
}

async function handleManualClipNow(creatorName) {
  try {
    const res = await fetch("/api/clipper/clip_now", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ streamer_name: creatorName })
    });
    const data = await res.json();
    if (data.status === "offline") {
      showToast(data.message, "warning");
    } else if (data.success) {
      showToast(data.message || `Live capture triggered for ${creatorName}!`, "success");
      switchHub("clipper");
      await refreshClipperStatus();
    } else {
      showToast(data.message || data.error || "Notice capturing buffer", "warning");
    }
  } catch (err) {
    console.error("Manual clip notice:", err);
    showToast("Clip request notice: " + err.message, "error");
  }
}

function renderVelocityCanvas() {
  const canvas = document.getElementById("velocityCanvas");
  if (!canvas) return;

  const ctx = canvas.getContext("2d");
  const rect = canvas.getBoundingClientRect();
  canvas.width = rect.width * window.devicePixelRatio;
  canvas.height = rect.height * window.devicePixelRatio;
  ctx.scale(window.devicePixelRatio, window.devicePixelRatio);

  const w = rect.width;
  const h = rect.height;

  ctx.clearRect(0, 0, w, h);

  // Background Grid Lines
  ctx.strokeStyle = "rgba(255, 255, 255, 0.04)";
  ctx.lineWidth = 1;
  for (let y = 30; y < h; y += 30) {
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(w, y);
    ctx.stroke();
  }

  // Get active creator's actual real metrics (zero fake data)
  const topCreator = state.radarData.find(c => c.name === state.activeCreator) || state.radarData[0];
  const isLive = topCreator ? topCreator.is_live : false;
  const heat = topCreator ? (topCreator.heat_score || 0) : 0;
  const stars = topCreator ? (topCreator.hype_stars || 0) : 0;

  // Dynamically update real Hype Meter
  const hypeMeterStars = document.getElementById("hypeMeterStars");
  const hypeMeterLabel = document.getElementById("hypeMeterLabel");
  if (hypeMeterStars && hypeMeterLabel) {
    if (isLive && heat > 0) {
      hypeMeterStars.innerText = "★".repeat(stars) + "☆".repeat(5 - stars);
      const levelText = heat >= 85 ? "Extreme" : heat >= 65 ? "High" : heat >= 40 ? "Medium" : "Low";
      hypeMeterLabel.innerText = `Hype Level: ${levelText} (${heat}/100)`;
      hypeMeterLabel.style.color = heat >= 75 ? "var(--accent-success)" : "var(--accent-warning)";
    } else {
      hypeMeterStars.innerText = "☆☆☆☆☆";
      hypeMeterLabel.innerText = "Hype Level: Idle (0/100)";
      hypeMeterLabel.style.color = "var(--text-dim)";
    }
  }

  // Actual sparkline points from engine or zero baseline
  const rawPoints = (topCreator && topCreator.sparkline) ? topCreator.sparkline : [];
  const points = (rawPoints.length > 0) ? rawPoints : Array(20).fill(0.0);
  const baseline = (topCreator && topCreator.baseline_velocity) ? topCreator.baseline_velocity : 0.0;
  const maxVal = Math.max(...points, baseline * state.redClipLine * 1.2, 50);
  const step = w / Math.max(points.length - 1, 1);

  if (!isLive || points.every(p => p === 0)) {
    // Draw flat zero line and informational notice
    ctx.beginPath();
    ctx.moveTo(0, h - 20);
    ctx.lineTo(w, h - 20);
    ctx.strokeStyle = "rgba(255, 255, 255, 0.15)";
    ctx.lineWidth = 1.5;
    ctx.stroke();

    ctx.fillStyle = "rgba(255, 255, 255, 0.35)";
    ctx.font = "12px sans-serif";
    ctx.textAlign = "center";
    const displayName = topCreator ? topCreator.display : "Creator";
    ctx.fillText(`${displayName} is currently offline / idle • Monitoring real-time chat velocity`, w / 2, h / 2);
    return;
  }

  // Fill gradient
  const grad = ctx.createLinearGradient(0, 0, 0, h);
  grad.addColorStop(0, "rgba(99, 102, 241, 0.35)");
  grad.addColorStop(1, "rgba(99, 102, 241, 0.0)");

  ctx.beginPath();
  points.forEach((p, idx) => {
    const x = idx * step;
    const y = h - (p / maxVal) * (h - 20) - 10;
    if (idx === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  });
  ctx.lineTo(w, h);
  ctx.lineTo(0, h);
  ctx.closePath();
  ctx.fillStyle = grad;
  ctx.fill();

  // Waveform Line
  ctx.beginPath();
  points.forEach((p, idx) => {
    const x = idx * step;
    const y = h - (p / maxVal) * (h - 20) - 10;
    if (idx === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  });
  ctx.strokeStyle = "var(--accent-primary)";
  ctx.lineWidth = 2.5;
  ctx.stroke();

  // Draw RED CLIP LINE
  if (baseline > 0) {
    const redY = h - ((baseline * state.redClipLine) / maxVal) * (h - 20) - 10;
    ctx.beginPath();
    ctx.setLineDash([6, 4]);
    ctx.moveTo(0, redY);
    ctx.lineTo(w, redY);
    ctx.strokeStyle = "#ef4444";
    ctx.lineWidth = 2;
    ctx.stroke();
    ctx.setLineDash([]);
  }
}

function renderSpikesFeed(spikes) {
  const container = document.getElementById("spikesList");
  if (!container) return;

  if (!spikes || spikes.length === 0) {
    container.innerHTML = `
      <div style="font-size: 11px; color: var(--text-dim); text-align: center; padding: 20px 0;">
        Zero chat spikes detected yet. 24/7 AI Watcher is monitoring active live streams...
      </div>
    `;
    return;
  }

  container.innerHTML = spikes.slice(0, 10).map(s => {
    const isHit = s.status === "auto_editing" || (s.virality_score && s.virality_score >= 85);
    return `
      <div class="spike-card ${isHit ? 'viral-hit' : ''}">
        <div class="spike-header">
          <span>${s.streamer || s.name}</span>
          <span class="spike-velocity">⚡ ${s.velocity} msgs/m</span>
        </div>
        <div style="font-size: 10px; color: var(--text-dim);">${s.timestamp} • ${s.multiplier || 2.8}x baseline</div>
        <div class="spike-keywords">
          ${(s.keywords || []).map(k => `<span class="kw-pill">${k}</span>`).join("")}
        </div>
        ${s.virality_score ? `
          <div style="font-size: 10px; font-weight: 700; color: ${s.virality_score >= 85 ? 'var(--accent-success)' : 'var(--text-muted)'}; margin-top: 2px;">
            AI Gatekeeper Score: ${s.virality_score}/100 (${s.status || 'review'})
          </div>
        ` : ''}
      </div>
    `;
  }).join("");
}

// ==============================================================================
// 5. HUB 3: LIVE CUTTING ROOM
// ==============================================================================
async function refreshCuttingRoomJobs() {
  try {
    const res = await fetch("/api/viral_editor/jobs");
    if (!res.ok) return;
    const data = await res.json();
    const jobs = data.jobs || [];

    if (jobs.length > 0) {
      const latestJob = jobs[0];
      state.activeJobId = latestJob.job_id;
      updateVisualPipelineStages(latestJob);

      if (latestJob.output_video && latestJob.status === "COMPLETED") {
        showVideoPlayer(latestJob.output_video);
      } else if (latestJob.preview_frame_path) {
        showPreviewFrame(latestJob.preview_frame_path);
      }
    }
  } catch (e) {
    console.warn("Cutting room jobs notice:", e);
  }
}

function updateVisualPipelineStages(job) {
  const stageNames = [
    "hook_teaser",
    "dead_air_cut",
    "smart_ratio",
    "aligned_captions",
    "fx_and_audio_mix",
    "thumbnail_and_metadata"
  ];

  const stages = job.stages || {};
  stageNames.forEach(name => {
    const pill = document.getElementById(`pill-${name}`);
    if (!pill) return;

    pill.className = "stage-pill";
    const st = stages[name] ? stages[name].status : "PENDING";

    if (st === "DONE") {
      pill.classList.add("done");
      pill.innerHTML = `<span>✓ ${formatStageName(name)}</span>`;
    } else if (st === "RUNNING") {
      pill.classList.add("running");
      pill.innerHTML = `<span>⏳ ${formatStageName(name)}...</span>`;
    } else if (st === "FAILED") {
      pill.classList.add("failed");
      pill.innerHTML = `<span>✕ ${formatStageName(name)}</span>`;
    } else {
      pill.innerHTML = `<span>${formatStageName(name)}</span>`;
    }
  });
}

function formatStageName(name) {
  const map = {
    "hook_teaser": "1. Hook Teaser",
    "dead_air_cut": "2. Dead-Air Cut",
    "smart_ratio": "3. Smart Ratio",
    "aligned_captions": "4. Captions",
    "fx_and_audio_mix": "5. FX & Audio",
    "thumbnail_and_metadata": "6. Thumbnail"
  };
  return map[name] || name;
}

function showVideoPlayer(videoPath) {
  const player = document.getElementById("cuttingVideoPlayer");
  const img = document.getElementById("cuttingPreviewFrame");
  const placeholder = document.getElementById("viewportPlaceholder");

  let url = videoPath;
  if (!url.startsWith("/media/") && !url.startsWith("http")) {
    const fname = videoPath.split(/[\/\\]/).pop();
    url = `/media/ready_to_upload/${fname}`;
  }

  if (player) {
    player.src = url;
    player.style.display = "block";
  }
  if (img) img.style.display = "none";
  if (placeholder) placeholder.style.display = "none";
}

function showPreviewFrame(framePath) {
  const player = document.getElementById("cuttingVideoPlayer");
  const img = document.getElementById("cuttingPreviewFrame");
  const placeholder = document.getElementById("viewportPlaceholder");
  if (!framePath) {
    if (img) img.style.display = "none";
    if (player) player.style.display = "none";
    if (placeholder) placeholder.style.display = "flex";
    return;
  }

  let url = framePath;
  if (!url.startsWith("/media/") && !url.startsWith("http")) {
    const fname = framePath.split(/[\/\\]/).pop();
    url = `/media/workspace/${fname}`;
  }

  if (img) {
    img.src = url;
    img.style.display = "block";
  }
  if (player) player.style.display = "none";
  if (placeholder) placeholder.style.display = "none";
}

function initCuttingRoomControls() {
  // Re-Edit Clip Button
  document.getElementById("btnReEditClip")?.addEventListener("click", async () => {
    const ratio = document.getElementById("selectAspectRatio")?.value || "auto";
    const style = document.getElementById("selectEditStyle")?.value || "phonk_clutch";
    const text = document.getElementById("subtitlesTweakText")?.value || "";
    const bgmEnabled = document.getElementById("checkBgmDucking")?.checked !== false;
    const sfxEnabled = document.getElementById("checkSemanticSfx")?.checked !== false;

    const btn = document.getElementById("btnReEditClip");
    btn.innerText = "Dispatching Re-Edit...";
    btn.disabled = true;

    try {
      await fetch("/api/viral_editor/edit", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          clip_id: state.activeJobId || "clip_reedit",
          ratio_mode: ratio,
          style_name: style,
          subtitle_override: text,
          enable_bgm: bgmEnabled,
          enable_sfx: sfxEnabled
        })
      });
      await refreshCuttingRoomJobs();
    } catch (e) {
      console.error("Re-edit error:", e);
    } finally {
      btn.innerText = "⚡ Re-Edit Clip With New Settings";
      btn.disabled = false;
    }
  });

  // Manual Drop Local Video / URL Submit
  document.getElementById("btnManualEditSubmit")?.addEventListener("click", async () => {
    const input = document.getElementById("manualVideoInput");
    const val = input ? input.value.trim() : "";
    if (!val) {
      showToast("Enter a local MP4 path or a valid YouTube URL.", "warning");
      input?.focus();
      return;
    }

    try {
      await fetch("/api/cutting_room/upload_or_url", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ source: val })
      });
      input.value = "";
      await refreshCuttingRoomJobs();
    } catch (err) {
      console.error("Manual edit error:", err);
    }
  });
}

// ==============================================================================
// 6. HUB 4: CLIP GARAGE & SCHEDULE
// ==============================================================================
async function refreshGarage() {
  try {
    const query = new URLSearchParams({
      status: state.garageFilterStatus,
      mood: state.garageFilterMood
    });
    const res = await fetch(`/api/garage?${query.toString()}`);
    if (!res.ok) return;
    const data = await res.json();
    const clips = data.clips || [];
    renderGarageCards(clips);
  } catch (e) {
    console.warn("Garage fetch notice:", e);
  }
}

function initGarageFilters() {
  document.querySelectorAll(".filter-tab-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".filter-tab-btn").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      state.garageFilterStatus = btn.getAttribute("data-status");
      refreshGarage();
    });
  });

  const moodSelect = document.getElementById("garageMoodSelect");
  moodSelect?.addEventListener("change", (e) => {
    state.garageFilterMood = e.target.value;
    refreshGarage();
  });
}

function renderGarageCards(clips) {
  const container = document.getElementById("garageCardsGrid");
  if (!container) return;

  if (clips.length === 0) {
    container.innerHTML = `
      <div style="grid-column: 1 / -1; text-align: center; color: var(--text-dim); padding: 40px 0;">
        Zero clips match the selected filter. Captured clips will appear here automatically.
      </div>
    `;
    return;
  }

  container.innerHTML = clips.map(clip => {
    const thumbUrl = clip.thumbnail_url || "";
    const reactions = (clip.top_reactions || []).map(r => `<span class="kw-pill">${r}</span>`).join("");
    const isPosted = clip.status === "posted";
    const proofUrl = clip.proof_url || "";

    return `
      <div class="garage-card" data-clip-id="${clip.clip_id}">
        <div class="card-media-wrap">
          ${thumbUrl ? `<img src="${thumbUrl}" alt="Thumbnail" onerror="this.style.display='none'">` : ''}
          <div class="score-badge">🔥 ${clip.virality_score || 85}/100</div>
          <div class="ratio-badge">${clip.aspect_ratio || "9:16 Split"}</div>
        </div>
        <div class="card-body">
          <div class="card-title">${clip.title || "Viral Clip"}</div>
          <div style="font-size: 11px; color: var(--text-dim); display: flex; justify-content: space-between;">
            <span>${clip.creator || "Streamer"} • <span style="color: var(--accent-secondary);">${clip.game || "Game"}</span></span>
            <span style="font-weight: 700; color: ${isPosted ? 'var(--accent-success)' : 'var(--accent-primary)'};">
              ${isPosted ? '● Posted' : (clip.status === 'scheduled' ? '📅 Scheduled' : (clip.status === 'ready_to_post' ? '⚡ Ready' : 'Review'))}
            </span>
          </div>
          <div class="card-reactions">${reactions}</div>
          <textarea class="card-caption-edit" onblur="handleSaveCaption('${clip.clip_id}', this.value)">${clip.caption || ""}</textarea>
          
          <!-- Actions Row -->
          <div class="card-actions-row">
            ${isPosted ? `
              <span style="font-size: 11px; color: var(--accent-success); font-weight: 700;">
                ✓ Published (${clip.last_publish_platform || 'Reels'})
              </span>
              ${proofUrl ? `
                <button class="btn-proof-card" onclick="openProofModal('${proofUrl}', '${clip.title}')" title="Inspect Automated Proof">
                  🖼 View Proof
                </button>
              ` : ''}
            ` : `
              <button class="btn-dryrun-card" onclick="handlePublishClip('${clip.clip_id}', 'instagram', true)" title="Safely test form fill without submitting">
                🧪 Dry-Run
              </button>
              <button class="btn-publish-card" onclick="handlePublishClip('${clip.clip_id}', 'instagram', false)" title="Publish live now">
                🚀 Publish
              </button>
              ${clip.status !== "scheduled" ? `
                <button class="btn-approve-ist" onclick="handleApproveIst('${clip.clip_id}')" title="Queue for next optimal IST slot">
                  ✓ Queue IST
                </button>
              ` : `
                <span style="font-size: 10px; color: var(--accent-warning); font-weight: 700;">
                  📅 ${clip.scheduled_slot || "Scheduled"}
                </span>
              `}
            `}
            <button class="btn-preview-card" onclick="openPreviewModal('${clip.video_url || ''}', '${clip.title || ''}')" title="Preview Video">
              ▶ Preview
            </button>
            <button class="btn-delete-card" onclick="handleDeleteGarageClip('${clip.clip_id}')" title="Delete Clip">
              🗑
            </button>
          </div>
        </div>
      </div>
    `;
  }).join("");
}

async function handleSaveCaption(clipId, newCaption) {
  try {
    await fetch("/api/garage/update", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ clip_id: clipId, caption: newCaption })
    });
  } catch (e) {
    console.error("Caption save error:", e);
  }
}

async function handleApproveIst(clipId) {
  try {
    await fetch("/api/garage/publish_ist", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ clip_id: clipId })
    });
    await refreshGarage();
    await refreshGrowthHealth();
  } catch (e) {
    console.error("Approve error:", e);
  }
}

async function handleDeleteGarageClip(clipId) {
  if (!confirm("Are you sure you want to remove this clip from the garage?")) return;
  try {
    await fetch("/api/garage/delete", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ clip_id: clipId })
    });
    await refreshGarage();
    await refreshGrowthHealth();
  } catch (e) {
    console.error("Delete error:", e);
  }
}

async function handlePublishClip(clipId, platform = "instagram", dryRun = false) {
  try {
    const res = await fetch("/api/social/publish", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ clip_id: clipId, platform: platform, dry_run: dryRun })
    });
    const data = await res.json();
    if (data.success) {
      alert(data.message || `✓ ${dryRun ? 'Dry-run simulated' : 'Published'} successfully!`);
    } else {
      alert(`Publish notice: ${data.error || 'Failed'}`);
    }
    await refreshGarage();
    await refreshGrowthHealth();
    await refreshSocialStatus();
  } catch (e) {
    console.error("Publish error:", e);
    alert(`Publish notice: ${e.message}`);
  }
}

// ==============================================================================
// 6b. SMART IST GROWTH SCHEDULER & CADENCE HANDLERS
// ==============================================================================
async function refreshGrowthHealth() {
  try {
    const res = await fetch("/api/growth/summary");
    if (!res.ok) return;
    const data = await res.json();

    const tsEl = document.getElementById("healthTimestamp");
    if (tsEl) tsEl.innerText = data.generated_at || "Live IST Telemetry";

    const modeBadge = document.getElementById("healthModeBadge");
    const isScale = data.cadence_mode === "scale_mode";
    if (modeBadge) {
      modeBadge.innerText = isScale ? "Scale Mode (3/day)" : "Growth Launch (2/day)";
      modeBadge.style.color = isScale ? "var(--accent-warning)" : "var(--accent-secondary)";
    }

    // Toggle button styles
    const btnLaunch = document.getElementById("btnModeLaunch");
    const btnScale = document.getElementById("btnModeScale");
    if (btnLaunch && btnScale) {
      if (isScale) {
        btnScale.classList.add("active");
        btnLaunch.classList.remove("active");
      } else {
        btnLaunch.classList.add("active");
        btnScale.classList.remove("active");
      }
    }

    // Slot 3 card active toggle
    const slot3 = document.getElementById("slotCard3");
    if (slot3) {
      if (isScale) {
        slot3.classList.add("active");
        slot3.classList.remove("inactive");
      } else {
        slot3.classList.remove("active");
        slot3.classList.add("inactive");
      }
    }

    // Update KPI Boxes
    const scoutEl = document.getElementById("kpiScoutStatus");
    if (scoutEl) scoutEl.innerText = `● ${data.scout_status || 'Active'}`;

    const aiEl = document.getElementById("kpiAiStatus");
    const aiMod = document.getElementById("kpiAiModel");
    if (aiEl) aiEl.innerText = `● ${data.ai_router?.status || 'Healthy'}`;
    if (aiMod) aiMod.innerText = data.ai_router?.active_model || "Groq Free Tier";

    const postsEl = document.getElementById("kpiPostsToday");
    const postsSub = document.getElementById("kpiPostsSub");
    if (postsEl) postsEl.innerText = data.posts_today?.display || "0 / 2";
    if (postsSub) postsSub.innerText = `${data.posts_today?.percentage || 0}% Target (${data.min_spacing_hours || 4}h Spacing)`;

    const bankedEl = document.getElementById("kpiBankedClips");
    if (bankedEl) bankedEl.innerText = `${data.banked_clips?.count || 0}`;

    const ytStat = document.getElementById("kpiYtStatus");
    const ytDet = document.getElementById("kpiYtDetails");
    const isYtConnected = data.social_accounts?.youtube?.connected;
    if (ytStat) {
      ytStat.innerText = isYtConnected ? "● Connected" : "○ Disconnected";
      ytStat.className = isYtConnected ? "kpi-value text-success" : "kpi-value text-dim";
    }
    if (ytDet) ytDet.innerText = isYtConnected ? (data.social_accounts.youtube.channel_name || "Verified") : "Connect via Local Chrome";

    const igStat = document.getElementById("kpiIgStatus");
    const igDet = document.getElementById("kpiIgDetails");
    const isIgConnected = data.social_accounts?.instagram?.connected;
    if (igStat) {
      igStat.innerText = isIgConnected ? "● Connected" : "○ Disconnected";
      igStat.className = isIgConnected ? "kpi-value text-success" : "kpi-value text-dim";
    }
    if (igDet) igDet.innerText = isIgConnected ? (data.social_accounts.instagram.username || "Verified") : "Connect via Local Chrome";

    // Proofs Strip
    const proofsWrap = document.getElementById("proofsThumbnailsWrap");
    if (proofsWrap && data.proofs && data.proofs.length > 0) {
      proofsWrap.innerHTML = data.proofs.map(p => `
        <div class="proof-thumb-item" onclick="openProofModal('${p.url}', '${p.filename}')" title="Inspect Automated Proof">
          <img src="${p.url}" alt="Publish Proof" onerror="this.parentElement.style.display='none'">
          <span class="proof-thumb-time">${p.timestamp_str}</span>
        </div>
      `).join("");
    }
  } catch (e) {
    console.warn("Growth health notice:", e);
  }
}

async function handleSetCadenceMode(mode) {
  try {
    await fetch("/api/growth/config", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ cadence_mode: mode })
    });
    await refreshGrowthHealth();
  } catch (e) {
    console.error("Cadence mode error:", e);
  }
}

async function handleDispatchSlot(slotId, dryRun = false) {
  try {
    const res = await fetch("/api/growth/dispatch", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ slot_id: slotId, dry_run: dryRun })
    });
    const data = await res.json();
    if (data.success) {
      alert(data.message || `✓ Slot dispatched successfully (${dryRun ? 'Dry-Run' : 'Live'})`);
    } else {
      alert(`Notice: ${data.error || 'Dispatch prevented by cadence guard'}`);
    }
    await refreshGarage();
    await refreshGrowthHealth();
  } catch (e) {
    console.error("Slot dispatch error:", e);
  }
}

// ==============================================================================
// 6c. SOCIAL CONNECTOR AUTH HANDLERS
// ==============================================================================
async function refreshSocialStatus() {
  try {
    const res = await fetch("/api/social/status");
    if (!res.ok) return;
    const data = await res.json();

    // 1. Top-Bar Badges (Grey when disconnected, Green ONLY when verified non-expired)
    const ytTop = document.getElementById("topbarYtBadge");
    const igTop = document.getElementById("topbarIgBadge");

    if (ytTop) {
      if (data.youtube?.connected) {
        ytTop.className = "social-badge connected";
        ytTop.title = `YouTube Shorts: Connected (${data.youtube.channel_name || data.youtube.method})`;
      } else {
        ytTop.className = "social-badge disconnected";
        ytTop.title = "YouTube Shorts: Disconnected";
      }
    }

    if (igTop) {
      if (data.instagram?.connected) {
        igTop.className = "social-badge connected";
        igTop.title = `Instagram Reels: Connected (${data.instagram.username || data.instagram.method})`;
      } else {
        igTop.className = "social-badge disconnected";
        igTop.title = "Instagram Reels: Disconnected";
      }
    }

    // 2. Hub 4 Social Panel Badges
    const ytBadge = document.getElementById("ytStatusBadge");
    const ytText = document.getElementById("ytDetailsText");
    if (ytBadge) {
      if (data.youtube?.connected) {
        ytBadge.className = "conn-status-badge connected";
        ytBadge.innerText = "● Connected";
      } else {
        ytBadge.className = "conn-status-badge disconnected";
        ytBadge.innerText = "Disconnected";
      }
    }
    if (ytText) {
      ytText.innerText = data.youtube?.connected
        ? `✓ Connected (${data.youtube.channel_name || data.youtube.method || 'Session OK'}) • ${data.youtube.cookie_count || 0} cookies`
        : "No active session verified. Choose 1-Click Import or Desktop Login:";
    }

    const igBadge = document.getElementById("igStatusBadge");
    const igText = document.getElementById("igDetailsText");
    if (igBadge) {
      if (data.instagram?.connected) {
        igBadge.className = "conn-status-badge connected";
        igBadge.innerText = "● Connected";
      } else {
        igBadge.className = "conn-status-badge disconnected";
        igBadge.innerText = "Disconnected";
      }
    }
    if (igText) {
      igText.innerText = data.instagram?.connected
        ? `✓ Connected (${data.instagram.username || data.instagram.method || 'Session OK'}) • ${data.instagram.cookie_count || 0} cookies`
        : "No active session verified. Choose 1-Click Import or Desktop Login:";
    }
  } catch (e) {
    console.warn("Social status notice:", e);
  }
}

async function handleImportChrome(platform) {
  try {
    const res = await fetch("/api/social/import_chrome", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ platform })
    });
    const data = await res.json();
    alert(data.message || data.error || "Operation complete");
    await refreshSocialStatus();
    await refreshGrowthHealth();
  } catch (e) {
    alert(`Chrome import notice: ${e.message}`);
  }
}

async function handleLaunchLogin(platform) {
  try {
    const res = await fetch("/api/social/launch_login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ platform })
    });
    const data = await res.json();
    alert(data.message || data.error || "Login window triggered");
  } catch (e) {
    alert(`Launch login notice: ${e.message}`);
  }
}

async function handleVerifyLogin(platform) {
  try {
    const res = await fetch("/api/social/verify_login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ platform })
    });
    const data = await res.json();
    alert(data.message || data.error || "Verification completed");
    await refreshSocialStatus();
    await refreshGrowthHealth();
  } catch (e) {
    alert(`Verify notice: ${e.message}`);
  }
}

async function handleImportCookies(platform) {
  const inputId = platform === "youtube" ? "inputYtCookies" : "inputIgCookies";
  const el = document.getElementById(inputId);
  const val = el?.value?.trim() || "";
  if (!val) {
    showToast("Please paste cookie JSON or Netscape cookies first.", "warning");
    return;
  }
  try {
    const res = await fetch("/api/social/import_cookies", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ platform, cookies_raw: val })
    });
    const data = await res.json();
    if (data.success) {
      showToast(data.message || "Cookies imported successfully.", "success");
    } else {
      showToast(data.error || data.message || "Cookie import failed.", "error");
    }
    if (el) el.value = "";
    await refreshSocialStatus();
    await refreshGrowthHealth();
  } catch (e) {
    alert(`Import notice: ${e.message}`);
  }
}

async function handleDisconnectSocial(platform) {
  if (!confirm(`Are you sure you want to disconnect ${platform}?`)) return;
  try {
    const res = await fetch("/api/social/disconnect", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ platform })
    });
    const data = await res.json();
    alert(data.message || "Disconnected");
    await refreshSocialStatus();
    await refreshGrowthHealth();
  } catch (e) {
    alert(`Disconnect notice: ${e.message}`);
  }
}

async function initN8nConfig() {
  try {
    const res = await fetch("/api/n8n/config");
    if (!res.ok) return;
    const data = await res.json();
    const urlInput = document.getElementById("n8nWebhookUrl");
    const autoInput = document.getElementById("n8nAutoDispatch");
    if (urlInput) urlInput.value = data.n8n_webhook_url || "";
    if (autoInput) autoInput.checked = data.auto_dispatch !== false;
  } catch (e) {
    showToast(`n8n configuration notice: ${e.message}`, "warning");
  }
}

async function handleSaveN8n() {
  const urlInput = document.getElementById("n8nWebhookUrl");
  const autoInput = document.getElementById("n8nAutoDispatch");
  const webhookUrl = urlInput?.value?.trim() || "";
  if (!webhookUrl) {
    showToast("Enter a valid n8n webhook URL.", "warning");
    urlInput?.focus();
    return;
  }
  try {
    const res = await fetch("/api/n8n/config", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        n8n_webhook_url: webhookUrl,
        auto_dispatch: autoInput?.checked === true
      })
    });
    const data = await res.json();
    if (!res.ok || !data.success) {
      showToast(data.error || "n8n configuration could not be saved.", "error");
      return;
    }
    showToast("n8n webhook configuration saved.", "success");
  } catch (e) {
    showToast(`n8n save notice: ${e.message}`, "error");
  }
}

async function handleTestN8n() {
  const urlInput = document.getElementById("n8nWebhookUrl");
  const details = document.getElementById("n8nDetailsText");
  const badge = document.getElementById("n8nStatusBadge");
  const webhookUrl = urlInput?.value?.trim() || "";
  try {
    const res = await fetch("/api/n8n/test", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ n8n_webhook_url: webhookUrl })
    });
    const data = await res.json();
    if (details) details.innerText = data.message || "n8n test completed.";
    if (badge) {
      badge.className = data.success ? "conn-status-badge connected" : "conn-status-badge disconnected";
      badge.innerText = data.success ? "● Connected" : "Not Reachable";
    }
    showToast(data.message || "n8n test completed.", data.success ? "success" : "warning");
  } catch (e) {
    if (details) details.innerText = `n8n test error: ${e.message}`;
    showToast(`n8n test notice: ${e.message}`, "error");
  }
}

function openProofModal(imageUrl, title) {
  const modal = document.getElementById("previewModal");
  const video = document.getElementById("modalVideo");
  const img = document.getElementById("modalImage");
  const titleEl = document.getElementById("modalTitle");

  if (!imageUrl) {
    showToast("No publish proof image is available for this clip.", "warning");
    return;
  }

  if (titleEl) titleEl.innerText = title || "Visual Publish Proof";
  if (video) {
    video.pause();
    video.style.display = "none";
  }
  if (img) {
    img.src = imageUrl;
    img.style.display = "block";
  }
  if (modal) modal.classList.add("open");
}

// ==============================================================================
// 7. AI ROUTER HEALTH PILL
// ==============================================================================
async function refreshAiHealth() {
  try {
    const res = await fetch("/api/ai/router_status");
    if (!res.ok) return;
    const data = await res.json();

    const activeModel = data.active_text_model || data.active_model || "Groq / Llama-3.3-70b";
    const pill = document.getElementById("aiActiveModel");
    const dot = document.getElementById("aiStatusDot");

    if (pill) pill.innerText = activeModel;
    if (dot) {
      dot.className = "status-dot";
      if (data.cooldown_active) dot.classList.add("cooldown");
    }
  } catch (e) {
    console.warn("AI health notice:", e);
  }
}

// ==============================================================================
// 8. COLLAPSIBLE LIVE LOG CONSOLE
// ==============================================================================
function initLogConsole() {
  const header = document.getElementById("consoleHeaderBar");
  const drawer = document.getElementById("logConsoleDrawer");

  header?.addEventListener("click", () => {
    drawer?.classList.toggle("collapsed");
  });

  document.querySelectorAll(".console-chip[data-filter]").forEach(chip => {
    chip.addEventListener("click", () => {
      document.querySelectorAll(".console-chip[data-filter]").forEach(c => c.classList.remove("active"));
      chip.classList.add("active");
      state.activeLogFilter = chip.getAttribute("data-filter");
      filterRenderedLogs();
    });
  });

  document.getElementById("btnClearLogs")?.addEventListener("click", () => {
    const body = document.getElementById("consoleBody");
    if (body) body.innerHTML = "";
  });
}

async function fetchLogs() {
  try {
    const res = await fetch(`/api/logs?since=${state.lastLogId}`);
    if (!res.ok) return;
    const data = await res.json();
    if (data.logs && data.logs.length > 0) {
      appendLogs(data.logs);
      state.lastLogId = data.last_id || state.lastLogId;
    }
  } catch (e) {
    // Silent polling
  }
}

function appendLogs(logs) {
  const body = document.getElementById("consoleBody");
  if (!body) return;

  logs.forEach(l => {
    const line = document.createElement("div");
    line.className = `log-line tag-${l.tag}`;
    line.setAttribute("data-tag", l.tag);
    line.innerHTML = `
      <span class="log-time">[${l.timestamp}]</span>
      <span class="log-tag ${l.tag}">[${l.tag}]</span>
      <span class="log-msg">${l.message}</span>
    `;
    body.appendChild(line);
  });

  filterRenderedLogs();
  body.scrollTop = body.scrollHeight;
}

function filterRenderedLogs() {
  const lines = document.querySelectorAll(".log-line");
  const f = state.activeLogFilter;
  lines.forEach(l => {
    if (f === "ALL" || l.getAttribute("data-tag") === f) {
      l.style.display = "flex";
    } else {
      l.style.display = "none";
    }
  });
}

// ==============================================================================
// 9. MODAL VIDEO PLAYER
// ==============================================================================
function initModalPlayer() {
  const modal = document.getElementById("previewModal");
  const btnClose = document.getElementById("btnCloseModal");
  const video = document.getElementById("modalVideo");

  btnClose?.addEventListener("click", () => {
    if (modal) modal.classList.remove("open");
    if (video) video.pause();
  });

  modal?.addEventListener("click", (e) => {
    if (e.target === modal) {
      modal.classList.remove("open");
      if (video) video.pause();
    }
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && modal?.classList.contains("open")) {
      modal.classList.remove("open");
      if (video) video.pause();
    }
  });
}

function openPreviewModal(videoUrl, title) {
  const modal = document.getElementById("previewModal");
  const video = document.getElementById("modalVideo");
  const img = document.getElementById("modalImage");
  const titleEl = document.getElementById("modalTitle");

  if (!videoUrl) {
    showToast("No rendered video is available for preview.", "warning");
    return;
  }

  if (titleEl) titleEl.innerText = title || "Video Preview";
  if (img) img.style.display = "none";
  if (video) {
    video.style.display = "block";
    video.src = videoUrl;
    video.play().catch(() => {});
  }
  if (modal) modal.classList.add("open");
}
