
    let STATE = {
      selected_video_id: null,
      available_videos: [],
      clips: [],
      presets: [],
      brand_preset: {},
      social: {}
    };
    let ACTIVE_CLIP_ID = null;
    let ACTIVE_FILTER = 'all';

    async function loadStudioState(videoId = null) {
      try {
        const url = videoId ? `/api/state?video_id=${encodeURIComponent(videoId)}` : '/api/state';
        const res = await fetch(url);
        STATE = await res.json();

        // 1. Project Selector
        const pSel = document.getElementById('project-select') || document.getElementById('videoSelect');
        if (pSel) {
          pSel.innerHTML = '';
          (STATE.projects || []).forEach(p => {
            const opt = document.createElement('option');
            opt.value = p.video_id;
            opt.innerText = `🎬 ${p.title || p.video_id} (${p.clip_count || (STATE.clips || []).length} Clips)`;
            if (p.video_id === STATE.active_video_id || p.video_id === STATE.selected_video_id) opt.selected = true;
            pSel.appendChild(opt);
          });
        }
        const vSel = document.getElementById('videoSelect');
        if (vSel && vSel !== pSel && pSel) {
          vSel.innerHTML = pSel.innerHTML;
        }

        // 2. Social Status
        if (STATE.social) {
          const ytDot = document.getElementById('ytStatusDot');
          const igDot = document.getElementById('igStatusDot');
          if (STATE.social.youtube && STATE.social.youtube.connected) ytDot.classList.add('active');
          if (STATE.social.instagram && STATE.social.instagram.connected) igDot.classList.add('active');
        }

        // 3. Presets
        await loadPresets();

        // 4. Clips
        renderClipsList();

        // Auto select first clip
        if (STATE.clips && STATE.clips.length > 0 && !ACTIVE_CLIP_ID) {
          selectClip(STATE.clips[0].clip_id);
        }

        if (window.lucide) lucide.createIcons();
      } catch (err) {
        showToast("Error connecting to Studio API: " + err);
      }
    }

    async function loadPresets() {
      try {
        const res = await fetch('/api/presets');
        const data = await res.json();
        const pSel = document.getElementById('presetSelect');
        if (!pSel) return;
        pSel.innerHTML = '';
        (data.presets || []).forEach(p => {
          const opt = document.createElement('option');
          opt.value = p.id;
          const cat = p.category || p.description || p.tagline || 'Pro Preset';
          opt.innerText = `${p.name || p.id} (${cat})`;
          pSel.appendChild(opt);
        });
      } catch (e) {}
    }

    function setClipFilter(filter) {
      ACTIVE_FILTER = filter;
      document.querySelectorAll('.filter-tabs .tab-pill').forEach(btn => btn.classList.remove('active'));
      event.target.classList.add('active');
      renderClipsList();
    }

    function renderClipsList() {
      const cont = document.getElementById('clipsListContainer');
      const countPill = document.getElementById('discoveredMomentsCount');
      cont.innerHTML = '';

      let list = STATE.clips || [];
      if (ACTIVE_FILTER === 'viral') {
        list = list.filter(c => (c.virality_score || 0) >= 90);
      } else if (ACTIVE_FILTER === 'ready') {
        list = list.filter(c => c.has_rendered_video);
      }

      countPill.innerText = `${list.length} MOMENTS`;

      if (list.length === 0) {
        cont.innerHTML = '<div style="padding: 24px; text-align: center; color: var(--text-muted); font-size: 13px;">No matching moments found.</div>';
        return;
      }

      list.forEach(c => {
        const card = document.createElement('div');
        card.className = `clip-card ${c.clip_id === ACTIVE_CLIP_ID ? 'active' : ''}`;
        card.onclick = () => selectClip(c.clip_id);

        const vScore = (c.virality_score || 85.0).toFixed(1);
        const dur = (c.duration || (c.end_time - c.start_time) || 35.0).toFixed(1);

        card.innerHTML = `
          <div class="clip-top-meta">
            <span class="virality-badge">🔥 ${vScore}</span>
            <span class="duration-badge">${dur}s</span>
          </div>
          <div class="clip-title-text">${escapeHtml(c.title || `Clip ${c.clip_id}`)}</div>
          <div class="clip-hook-text">⚡ ${escapeHtml(c.hook_banner || 'YEH SECRET DEKHO!')}</div>
          <div class="clip-bottom-meta">
            <span>${c.clip_id}</span>
            <span class="status-badge ${c.has_rendered_video ? 'ready' : 'pending'}">
              ${c.has_rendered_video ? 'READY TO POST' : 'PENDING'}
            </span>
          </div>
        `;
        cont.appendChild(card);
      });
    }

    function selectClip(clipId) {
      ACTIVE_CLIP_ID = clipId;
      renderClipsList();

      const clip = (STATE.clips || []).find(c => c.clip_id === clipId);
      if (!clip) return;

      // Update Inspector Form
      document.getElementById('activeClipTitleInp').value = clip.title || '';
      document.getElementById('activeHookBannerInp').value = clip.hook_banner || '';
      const dur = (clip.duration || (clip.end_time - clip.start_time) || 35.0).toFixed(1);
      document.getElementById('activeDurationInp').value = `${dur}s (${clip.start_time?.toFixed(1)}s -> ${clip.end_time?.toFixed(1)}s)`;
      document.getElementById('activeViralityBadge').innerText = `${(clip.virality_score || 85.0).toFixed(1)} VIRAL`;

      // Scene Beats
      const beatsCont = document.getElementById('sceneBeatsTrack');
      beatsCont.innerHTML = '';
      (clip.scene_beats || []).forEach(b => {
        const bDiv = document.createElement('div');
        bDiv.className = 'beat-card';
        bDiv.innerHTML = `
          <span class="beat-time">${b.start_sec?.toFixed(1)}s - ${b.end_sec?.toFixed(1)}s</span>
          <span class="beat-layout">${escapeHtml(b.layout_mode || 'preset_default')}</span>
          <span class="beat-prim">${escapeHtml(b.primitive_type || 'hero_keyword_slam')}</span>
        `;
        beatsCont.appendChild(bDiv);
      });

      // Load Subtitles into Table
      loadSubtitles(clipId);

      // Load Video into Player
      loadVideoPlayer(clip);

      // Load Thumbnail Covers
      loadThumbnailVariants(clipId);
    }

    async function loadSubtitles(clipId) {
      const tbody = document.getElementById('subtitlesTableBody');
      tbody.innerHTML = '<tr><td colspan="4" style="text-align:center;padding:12px;color:var(--text-muted);">Loading subtitles...</td></tr>';
      try {
        const res = await fetch(`/api/subtitles/${clipId}`);
        const data = await res.json();
        tbody.innerHTML = '';
        (data.subtitles || []).forEach((s, idx) => {
          const tr = document.createElement('tr');
          tr.id = `sub-row-${idx}`;
          tr.innerHTML = `
            <td><input type="text" class="sub-inp-time sub-inp-start" value="${formatTime(s.start)}"></td>
            <td><input type="text" class="sub-inp-time sub-inp-end" value="${formatTime(s.end)}"></td>
            <td>
              <select class="sub-inp-spk" style="padding:4px !important;font-size:11px !important;">
                <option value="gamerfleet" ${s.speaker==='gamerfleet'?'selected':''}>GF</option>
                <option value="techno_gamerz" ${s.speaker==='techno_gamerz'?'selected':''}>TG</option>
                <option value="carryminati" ${s.speaker==='carryminati'?'selected':''}>CM</option>
                <option value="gareebooo" ${s.speaker==='gareebooo'?'selected':''}>GB</option>
              </select>
            </td>
            <td><input type="text" class="sub-inp-text" value="${escapeHtml(s.text || s.word || '')}"></td>
          `;
          tbody.appendChild(tr);
        });
      } catch (e) {
        tbody.innerHTML = '<tr><td colspan="4" style="color:#ef4444;text-align:center;">Failed to load subtitles</td></tr>';
      }
    }

    function loadVideoPlayer(clip) {
      const video = document.getElementById('studio-video-player') || document.getElementById('studioVideoPlayer');
      if (!video) return;
      const videoUrl = clip.rendered_mp4_url || clip.preview_url || clip.effective_video_url || `/media/output/${STATE.active_video_id || 'BVIsBVKLdV0'}_source.mp4#t=${clip.start_time || 0},${clip.end_time || 30}`;
      video.src = videoUrl;
      video.load();
    }

    async function loadThumbnailVariants(clipId) {
      const grid = document.getElementById('coversGrid');
      grid.innerHTML = '';
      try {
        const res = await fetch(`/api/thumbnails/${clipId}`);
        const data = await res.json();
        (data.variants || []).forEach(v => {
          const cDiv = document.createElement('div');
          cDiv.className = `cover-card ${v.is_recommended ? 'selected' : ''}`;
          cDiv.innerHTML = `
            ${v.is_recommended ? '<span class="recommended-ribbon">#1 PICK</span>' : ''}
            <img src="${v.url}" alt="Cover Variant">
            <div class="cover-meta">
              <span>Cover ${v.index}</span>
              <span style="color:var(--accent-lime);">${v.score.toFixed(0)}% Contrast</span>
            </div>
          `;
          grid.appendChild(cDiv);
        });
      } catch (e) {}
    }

    // Video Playback Controls & Precision Subtitle Synchronizer
    const video = document.getElementById('studio-video-player') || document.getElementById('studioVideoPlayer');
    const playBtn = document.getElementById('videoPlayBtn');
    const timeDisplay = document.getElementById('videoTimeDisplay');
    const seekSlider = document.getElementById('videoSeekSlider');

    function toggleVideoPlay() {
      if (video.paused) {
        video.play();
        playBtn.innerText = '⏸';
      } else {
        video.pause();
        playBtn.innerText = '▶';
      }
    }

    video.addEventListener('timeupdate', () => {
      const curTime = video.currentTime;
      const dur = video.duration || 1;
      seekSlider.value = (curTime / dur) * 100;
      timeDisplay.innerText = `${formatSeconds(curTime)} / ${formatSeconds(dur)}`;

      // Highlight active subtitle row & scroll ONLY container (Zero Screen Jump)
      const rows = document.querySelectorAll('#subtitlesTableBody tr');
      let activeRow = null;
      rows.forEach(tr => {
        const sInp = tr.querySelector('.sub-inp-start');
        const eInp = tr.querySelector('.sub-inp-end');
        if (sInp && eInp) {
          const s = parseTimeToSec(sInp.value);
          const e = parseTimeToSec(eInp.value);
          if (curTime >= s && curTime <= e) {
            activeRow = tr;
            if (!tr.classList.contains('active-sub-row')) {
              rows.forEach(r => r.classList.remove('active-sub-row'));
              tr.classList.add('active-sub-row');
            }
          }
        }
      });

      const container = document.getElementById('subtitle-rows-scroll');
      if (container && activeRow) {
        const topPos = activeRow.offsetTop - container.offsetTop - (container.clientHeight / 2) + 15;
        container.scrollTop = Math.max(0, topPos);
      }
    });

    function onSeekInput(val) {
      if (video.duration) {
        video.currentTime = (val / 100) * video.duration;
      }
    }

    async function saveSubtitlesAndRerender() {
      if (!ACTIVE_CLIP_ID) return;
      showToast(`Saving subtitles & re-rendering ${ACTIVE_CLIP_ID}...`);
      const hookBanner = document.getElementById('activeHookBannerInp').value;
      const rows = [];
      document.querySelectorAll('#subtitlesTableBody tr').forEach(tr => {
        const sInp = tr.querySelector('.sub-inp-start');
        const eInp = tr.querySelector('.sub-inp-end');
        const spkInp = tr.querySelector('.sub-inp-spk');
        const tInp = tr.querySelector('.sub-inp-text');
        if (sInp && eInp && tInp) {
          rows.push({
            start: sInp.value.trim(),
            end: eInp.value.trim(),
            speaker: spkInp ? spkInp.value : "gamerfleet",
            text: tInp.value.trim()
          });
        }
      });

      try {
        const res = await fetch(`/api/subtitles/${ACTIVE_CLIP_ID}`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ hook_banner: hookBanner, subtitles: rows })
        });
        const data = await res.json();
        if (data.success) {
          showToast("✓ Subtitles saved & re-rendered successfully!");
          await loadStudioState();
          selectClip(ACTIVE_CLIP_ID);
        } else {
          showToast("Error: " + data.error);
        }
      } catch (err) {
        showToast("Error saving subtitles: " + err);
      }
    }

    function switchNavSection(secId, btn) {
      document.querySelectorAll('#studioNavTabs .nav-tab-btn').forEach(b => b.classList.remove('active'));
      if (btn) btn.classList.add('active');
      const target = document.getElementById(`sec_${secId}`);
      if (target) {
        target.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    }

    async function triggerRenderActiveClip() {
      if (!ACTIVE_CLIP_ID) return;
      showToast(`Rendering vertical reel for ${ACTIVE_CLIP_ID}...`);
      try {
        const res = await fetch(`/api/render/${ACTIVE_CLIP_ID}`, { method: 'POST' });
        const data = await res.json();
        showToast(data.message || "✓ Render completed!");
        await loadStudioState();
        selectClip(ACTIVE_CLIP_ID);
      } catch (e) {
        showToast("Error: " + e);
      }
    }

    async function triggerCapCutGUIActive() {
      if (!ACTIVE_CLIP_ID) return;
      showToast(`🤖 Launching CapCut GUI Robot for ${ACTIVE_CLIP_ID}...`);
      try {
        const res = await fetch(`/api/capcut_gui/${ACTIVE_CLIP_ID}`, { method: 'POST' });
        const data = await res.json();
        showToast(data.message || "✓ CapCut Robot session active!");
      } catch (e) {
        showToast("Error: " + e);
      }
    }

    async function triggerCapCutDraftActive() {
      if (!ACTIVE_CLIP_ID) return;
      showToast(`Exporting multi-track CapCut draft for ${ACTIVE_CLIP_ID}...`);
      try {
        const res = await fetch(`/api/capcut/${ACTIVE_CLIP_ID}`, { method: 'POST' });
        const data = await res.json();
        showToast(data.message || `✓ Draft created: ${data.draft_path}`);
      } catch (e) {
        showToast("Error: " + e);
      }
    }

    async function triggerPublishActive() {
      if (!ACTIVE_CLIP_ID) return;
      showToast(`Scheduling ${ACTIVE_CLIP_ID} for optimal IST slots...`);
      try {
        const res = await fetch(`/api/social/publish`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ clip_id: ACTIVE_CLIP_ID, platforms: ['youtube_shorts', 'instagram_reels'] })
        });
        const data = await res.json();
        showToast(data.message || "✓ Scheduled for Indian prime time!");
      } catch (e) {
        showToast("Error: " + e);
      }
    }

    async function triggerAutoQAAndHeal() {
      showToast("🛡️ Running Autonomous Headless QA Inspector & Self-Healer...");
      try {
        const res = await fetch('/api/qa/heal', { method: 'POST' });
        const data = await res.json();
        if (data.success) {
          showToast(`✓ Auto-QA Passed: 0 bugs on iteration ${data.final_iteration}!`);
          await loadStudioState();
        } else {
          showToast(`QA Result: ${data.bug_count} bug(s) detected.`);
        }
      } catch (e) {
        showToast("QA error: " + e);
      }
    }

    async function triggerIngestDiscover() {
      const url = document.getElementById('quickUrlInp').value.trim();
      if (!url) {
        showToast("Please enter a YouTube URL or local file path.");
        return;
      }
      showToast(`Ingesting & discovering viral moments from ${url}...`);
      try {
        const res = await fetch('/api/discover', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ url: url })
        });
        const data = await res.json();
        showToast(data.message || "Discovery started!");
      } catch (e) {
        showToast("Error: " + e);
      }
    }

    async function openOutputFolder() {
      try {
        await fetch('/api/open_folder', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ folder: 'ready_to_upload' })
        });
      } catch (e) {}
    }

    function onVideoSelectChange(v) {
      if (v) loadStudioState(v);
    }

    function showToast(msg) {
      const t = document.getElementById('studioToast');
      t.innerText = msg;
      t.style.display = 'block';
      setTimeout(() => { t.style.display = 'none'; }, 4000);
    }

    function formatTime(sec) {
      if (typeof sec === 'string') return sec;
      const m = Math.floor(sec / 60);
      const s = sec % 60;
      return `${String(m).padStart(2, '0')}:${s.toFixed(3).padStart(6, '0')}`;
    }

    function formatSeconds(sec) {
      const m = Math.floor(sec / 60);
      const s = Math.floor(sec % 60);
      return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
    }

    function parseTimeToSec(ts) {
      if (!ts) return 0.0;
      const parts = ts.trim().split(':');
      if (parts.length === 2) return parseFloat(parts[0]) * 60 + parseFloat(parts[1]);
      if (parts.length === 3) return parseFloat(parts[0]) * 3600 + parseFloat(parts[1]) * 60 + parseFloat(parts[2]);
      return parseFloat(ts) || 0.0;
    }

    function escapeHtml(str) {
      return (str || '').replace(/"/g, '&quot;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    }

    let LAST_LOG_ID = 0;
    let ACTIVE_LOG_FILTER = 'all';
    let ALL_LOGS = [];

    function toggleLogsDrawer() {
      const drawer = document.getElementById('liveLogsDrawer');
      if (drawer) {
        drawer.classList.toggle('expanded');
        const btn = document.getElementById('toggleLogsBtn');
        if (btn) btn.innerText = drawer.classList.contains('expanded') ? '▼ Collapse' : '▲ Logs';
      }
    }

    function setLogFilter(f) {
      ACTIVE_LOG_FILTER = f;
      document.querySelectorAll('.logs-filter-group .tab-pill').forEach(b => b.classList.remove('active'));
      if (window.event && window.event.target) window.event.target.classList.add('active');
      filterRenderLogs();
    }

    function filterRenderLogs() {
      const cont = document.getElementById('terminalLogsContainer');
      if (!cont) return;
      cont.innerHTML = '';
      const filtered = ALL_LOGS.filter(l => {
        if (ACTIVE_LOG_FILTER === 'all') return true;
        return l.tag.toLowerCase().includes(ACTIVE_LOG_FILTER.toLowerCase());
      });
      filtered.forEach(l => {
        const row = document.createElement('div');
        row.className = 'log-line';
        row.innerHTML = `<span class="log-ts">[${l.timestamp}]</span> <span class="log-tag ${l.tag}">[${l.tag}]</span> <span>${escapeHtml(l.message)}</span>`;
        cont.appendChild(row);
      });
      cont.scrollTop = cont.scrollHeight;
    }

    async function pollStudioLogs() {
      try {
        const res = await fetch(`/api/logs?since=${LAST_LOG_ID}`);
        const data = await res.json();
        if (data.logs && data.logs.length > 0) {
          ALL_LOGS = ALL_LOGS.concat(data.logs);
          if (ALL_LOGS.length > 500) ALL_LOGS = ALL_LOGS.slice(-500);
          LAST_LOG_ID = data.last_id || LAST_LOG_ID;
          const countPill = document.getElementById('logLinesCount');
          if (countPill) countPill.innerText = `${ALL_LOGS.length} LINES`;
          filterRenderLogs();
        }
      } catch (e) {}
    }

    async function clearTerminalLogs() {
      try {
        await fetch('/api/logs/clear', { method: 'POST' });
        ALL_LOGS = [];
        LAST_LOG_ID = 0;
        filterRenderLogs();
        const countPill = document.getElementById('logLinesCount');
        if (countPill) countPill.innerText = '0 LINES';
      } catch (e) {}
    }

    function copyTerminalLogs() {
      const text = ALL_LOGS.map(l => `[${l.timestamp}] [${l.tag}] ${l.message}`).join(String.fromCharCode(10));
      navigator.clipboard.writeText(text);
      showToast('✓ Logs copied to clipboard!');
    }

    window.onload = () => {
      loadStudioState();
      pollStudioLogs();
      setInterval(pollStudioLogs, 1000);
    };
  