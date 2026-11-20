import json
import os

payload_file = "missing_sync_payload.json" if os.path.exists("missing_sync_payload.json") else "batch_sync_payload.json"
with open(payload_file, "r", encoding="utf-8") as f:
    sync_payload = json.load(f)

print(f"Building ig_graphql_sync.js from {payload_file} ({len(sync_payload['folders'])} folders, {sum(len(v) for v in sync_payload['folders'].values())} Reels)...")

template = r"""/**
 * INSTAGRAM HIGH-SPEED GRAPHQL BATCH SYNC (12 MISSING COLLECTIONS)
 * -----------------------------------------------------------------
 * 1. Open DevTools Console on https://www.instagram.com/_aviraj_88/saved/
 * 2. Paste this script and press Enter.
 * 3. Create 1 temporary collection named "SYNC_TEST" (with 1 reel) in the UI.
 * 4. Run: runBatchSync()
 */

(() => {
  const PAYLOAD = __PAYLOAD__;

  window.__IG_CAPTURED__ = window.__IG_CAPTURED__ || {
    collectionMutation: null,
    unsaveMutation: null
  };

  window.__IG_SYNC_STATUS__ = window.__IG_SYNC_STATUS__ || {
    running: false,
    completed: false,
    totalFolders: Object.keys(PAYLOAD.folders).length,
    completedFolders: 0,
    syncedReels: 0,
    currentFolder: "",
    logs: [],
    error: null
  };

  const origFetch = window.__ORIG_FETCH__ || window.fetch;
  window.__ORIG_FETCH__ = origFetch;

  console.log("%c=======================================================", "color: #38bdf8; font-weight: bold;");
  console.log("%c🚀 IG GRAPHQL BATCH SYNC HOOK LOADED (12 Missing Collections / 603 Reels)", "color: #38bdf8; font-size: 14px; font-weight: bold;");
  console.log("%c=======================================================", "color: #38bdf8; font-weight: bold;");
  console.log("%c👉 STEP A: In Instagram UI, create 1 collection named 'SYNC_TEST' (pick 1 reel).", "color: #facc15; font-weight: bold;");

  window.fetch = async function(...args) {
    const [resource, config] = args;
    const url = typeof resource === 'string' ? resource : resource?.url || '';

    if (config && config.method && config.method.toUpperCase() === 'POST') {
      try {
        let bodyText = "";
        if (typeof config.body === 'string') {
          bodyText = config.body;
        } else if (config.body instanceof URLSearchParams) {
          bodyText = config.body.toString();
        } else if (config.body instanceof FormData) {
          const entries = [];
          for (const [k, v] of config.body.entries()) {
            entries.push(`${encodeURIComponent(k)}=${encodeURIComponent(v)}`);
          }
          bodyText = entries.join('&');
        }

        const isGraphql = url.includes('/graphql') || url.includes('/api/graphql') || bodyText.includes('doc_id') || bodyText.includes('fb_dtsg');

        if (isGraphql && (bodyText.includes('SYNC_TEST') || bodyText.includes('collection') || bodyText.includes('save') || bodyText.includes('bookmark'))) {
          const params = new URLSearchParams(bodyText);
          const doc_id = params.get('doc_id');
          const fb_dtsg = params.get('fb_dtsg');
          const variablesRaw = params.get('variables');
          let variables = {};
          if (variablesRaw) {
            try { variables = JSON.parse(variablesRaw); } catch(e) {}
          }

          if (bodyText.includes('SYNC_TEST') || (variables && (variables.name === 'SYNC_TEST' || JSON.stringify(variables).includes('SYNC_TEST')))) {
            window.__IG_CAPTURED__.collectionMutation = {
              url,
              doc_id,
              fb_dtsg,
              headers: config.headers ? (config.headers instanceof Headers ? Object.fromEntries(config.headers.entries()) : config.headers) : {},
              variablesTemplate: variables,
              rawBody: bodyText
            };
            console.log("%c✅ [CAPTURED] Collection Creation GraphQL Mutation Captured!", "background: #059669; color: #fff; padding: 4px 8px; font-weight: bold; border-radius: 4px;");
            console.log("   URL:", url);
            console.log("   doc_id:", doc_id);
            console.log("   Variables Template:", variables);
            console.log("%c👉 NOW RUN: runBatchSync() to sync all 12 folders!", "color: #38bdf8; font-size: 14px; font-weight: bold;");
          }
        }
      } catch (err) {
        console.warn("Hook capture error:", err);
      }
    }

    return origFetch.apply(this, args);
  };

  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  async function sendGraphql(url, headers, doc_id, fb_dtsg, variables, retries = 3) {
    const params = new URLSearchParams();
    if (doc_id) params.set('doc_id', doc_id);
    if (fb_dtsg) params.set('fb_dtsg', fb_dtsg);
    params.set('variables', JSON.stringify(variables));

    const postHeaders = {
      'content-type': 'application/x-www-form-urlencoded',
      'x-requested-with': 'XMLHttpRequest',
      ...headers
    };

    for (let attempt = 1; attempt <= retries; attempt++) {
      try {
        const res = await origFetch(url, {
          method: 'POST',
          headers: postHeaders,
          body: params.toString(),
          credentials: 'include'
        });

        if (res.status === 429) {
          console.warn(`%c⚠️ Rate limited (HTTP 429). Pausing 60s (attempt ${attempt}/${retries})...`, "color: #f97316; font-weight: bold;");
          await sleep(60000);
          continue;
        }

        if (!res.ok) {
          console.warn(`HTTP ${res.status} on attempt ${attempt}`);
          await sleep(2000 * attempt);
          continue;
        }

        const data = await res.json();
        return data;
      } catch (err) {
        console.warn(`Network error attempt ${attempt}:`, err);
        await sleep(2000 * attempt);
      }
    }
    return null;
  }

  function buildFolderVariables(template, folderName, mediaIdsChunk) {
    const cloned = JSON.parse(JSON.stringify(template));
    function replaceDeep(obj) {
      for (const k in obj) {
        if (typeof obj[k] === 'string' && obj[k] === 'SYNC_TEST') {
          obj[k] = folderName;
        } else if (k === 'name' || k === 'collection_name') {
          obj[k] = folderName;
        } else if (Array.isArray(obj[k])) {
          if (obj[k].length > 0 && (typeof obj[k][0] === 'string' || typeof obj[k][0] === 'number')) {
            obj[k] = mediaIdsChunk;
          } else {
            replaceDeep(obj[k]);
          }
        } else if (typeof obj[k] === 'object' && obj[k] !== null) {
          replaceDeep(obj[k]);
        }
      }
    }
    replaceDeep(cloned);

    if (cloned.input) {
      cloned.input.name = folderName;
      if (cloned.input.added_media_ids) cloned.input.added_media_ids = mediaIdsChunk;
    }
    return cloned;
  }

  window.runBatchSync = async function(chunkSize = 25) {
    const cap = window.__IG_CAPTURED__.collectionMutation;
    if (!cap) {
      console.error("%c❌ ERROR: No collection mutation captured yet!", "color: #ef4444; font-weight: bold;");
      console.log("%cPlease create 1 collection named 'SYNC_TEST' with 1 Reel in Instagram first, then re-run runBatchSync().", "color: #facc15;");
      window.__IG_SYNC_STATUS__.error = "No collection mutation captured yet";
      return false;
    }

    window.__IG_SYNC_STATUS__.running = true;
    window.__IG_SYNC_STATUS__.completed = false;
    window.__IG_SYNC_STATUS__.error = null;

    console.log("%c⚡ STARTING 4-WORKER BATCH GRAPHQL SYNC FOR 12 MISSING COLLECTIONS", "color: #10b981; font-size: 14px; font-weight: bold;");

    const folderEntries = Object.entries(PAYLOAD.folders);
    let currentFolderIndex = 0;

    async function worker(workerId) {
      while (currentFolderIndex < folderEntries.length) {
        const idx = currentFolderIndex++;
        const [folderName, mediaIds] = folderEntries[idx];
        window.__IG_SYNC_STATUS__.currentFolder = folderName;

        const chunks = [];
        for (let i = 0; i < mediaIds.length; i += chunkSize) {
          chunks.push(mediaIds.slice(i, i + chunkSize));
        }

        console.log(`[Worker ${workerId}] 📂 Creating "${folderName}" (${mediaIds.length} Reels in ${chunks.length} batches)...`);

        for (let c = 0; c < chunks.length; c++) {
          const chunk = chunks[c];
          const vars = buildFolderVariables(cap.variablesTemplate, folderName, chunk);
          const res = await sendGraphql(cap.url, cap.headers, cap.doc_id, cap.fb_dtsg, vars);

          if (res) {
            window.__IG_SYNC_STATUS__.syncedReels += chunk.length;
            const logMsg = `[Worker ${workerId}] "${folderName}" batch ${c+1}/${chunks.length} (+${chunk.length} Reels | Total: ${window.__IG_SYNC_STATUS__.syncedReels})`;
            window.__IG_SYNC_STATUS__.logs.push(logMsg);
            console.log(`%c${logMsg}`, "color: #4ade80;");
          } else {
            const warnMsg = `[Worker ${workerId}] ⚠️ "${folderName}" batch ${c+1}/${chunks.length} failed`;
            window.__IG_SYNC_STATUS__.logs.push(warnMsg);
            console.warn(warnMsg);
          }

          await sleep(600 + Math.random() * 400);
        }
        window.__IG_SYNC_STATUS__.completedFolders++;
      }
    }

    const startTime = Date.now();
    await Promise.all([worker(1), worker(2), worker(3), worker(4)]);
    const elapsedSec = ((Date.now() - startTime) / 1000).toFixed(1);

    window.__IG_SYNC_STATUS__.running = false;
    window.__IG_SYNC_STATUS__.completed = true;

    console.log("%c=======================================================", "color: #38bdf8; font-weight: bold;");
    console.log(`%c🎉 BATCH SYNC COMPLETE IN ${elapsedSec}s!`, "color: #38bdf8; font-size: 15px; font-weight: bold;");
    console.log(`%cSynced ${window.__IG_SYNC_STATUS__.syncedReels} Reels into ${folderEntries.length} Collections.`, "color: #4ade80; font-weight: bold;");
    return true;
  };
})();
"""

final_code = template.replace("__PAYLOAD__", json.dumps(sync_payload))

with open("ig_graphql_sync.js", "w", encoding="utf-8") as f:
    f.write(final_code)

print(f"ig_graphql_sync.js updated successfully. Size: {len(final_code)} bytes.")
