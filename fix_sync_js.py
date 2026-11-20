import json

with open("batch_sync_payload.json", "r", encoding="utf-8") as f:
    sync_payload = json.load(f)

js_code = f"""(async () => {{
  const PAYLOAD = {json.dumps(sync_payload)};
  const csrfMatch = document.cookie.match(/csrftoken=([^;]+)/);
  if (!csrfMatch) {{
    console.error("ERROR: csrftoken cookie not found. Make sure you are logged into instagram.com!");
    return;
  }}
  const csrfToken = csrfMatch[1];
  const baseHeaders = {{
    "x-csrftoken": csrfToken,
    "x-ig-app-id": "936619743392459",
    "x-requested-with": "XMLHttpRequest",
    "x-asbd-id": "129477"
  }};

  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  async function safeJson(res) {{
    const text = await res.text();
    try {{
      return JSON.parse(text);
    }} catch (e) {{
      return {{ _raw: text.slice(0, 120), _status: res.status }};
    }}
  }}

  async function igPost(url, paramsObj, retries = 3) {{
    const body = new URLSearchParams(paramsObj).toString();
    for (let attempt = 1; attempt <= retries; attempt++) {{
      const res = await fetch(url, {{
        method: "POST",
        headers: {{
          ...baseHeaders,
          "content-type": "application/x-www-form-urlencoded"
        }},
        body,
        credentials: "include"
      }});
      if (res.status === 429) {{
        console.warn("Rate limited (429). Waiting 60s before retry...");
        await sleep(60000);
        continue;
      }}
      const data = await safeJson(res);
      if (!res.ok) {{
        console.warn(`HTTP ${{res.status}} on ${{url}} (attempt ${{attempt}})`, data);
        if (res.status === 404) return {{ _status: 404 }};
        await sleep(2000 * attempt);
        continue;
      }}
      return data;
    }}
    return null;
  }}

  console.log("=== STEP 1: Checking existing Instagram collections ===");
  const existingCollections = {{}};
  try {{
    const listRes = await fetch("/api/v1/collections/list/", {{
      headers: baseHeaders,
      credentials: "include"
    }});
    if (listRes.ok) {{
      const listData = await safeJson(listRes);
      for (const item of (listData.items || [])) {{
        if (item.collection_name && item.collection_id) {{
          existingCollections[item.collection_name.toLowerCase()] = item.collection_id;
        }}
      }}
      console.log(`Found ${{Object.keys(existingCollections).length}} existing collections.`);
    }} else {{
      console.warn(`Skipping collection pre-check (HTTP ${{listRes.status}}) — proceeding directly to creation.`);
    }}
  }} catch (err) {{
    console.warn("Skipping collection pre-check due to network error:", err);
  }}

  console.log("=== STEP 2: Creating folders & batch-adding Reels (4 parallel workers) ===");
  const folderEntries = Object.entries(PAYLOAD.folders);
  let folderIndex = 0;

  async function folderWorker(workerId) {{
    while (folderIndex < folderEntries.length) {{
      const currentIdx = folderIndex++;
      const [folderName, mediaIds] = folderEntries[currentIdx];
      const chunks = [];
      for (let i = 0; i < mediaIds.length; i += 50) {{
        chunks.push(mediaIds.slice(i, i + 50));
      }}

      let collectionId = existingCollections[folderName.toLowerCase()] || null;
      let startChunk = 0;

      if (!collectionId && chunks.length > 0) {{
        let createRes = await igPost("/api/v1/collections/create/", {{
          name: folderName,
          added_media_ids: JSON.stringify(chunks[0])
        }});
        if (createRes && createRes._status === 404) {{
          createRes = await igPost("/api/v1/web/collections/create/", {{
            name: folderName,
            added_media_ids: JSON.stringify(chunks[0])
          }});
        }}
        if (createRes && (createRes.collection_id || (createRes.collection && createRes.collection.collection_id))) {{
          collectionId = createRes.collection_id || createRes.collection.collection_id;
          startChunk = 1;
          console.log(`[Worker ${{workerId}}] Created "${{folderName}}" + added ${{chunks[0].length}} Reels`);
        }} else {{
          console.error(`[Worker ${{workerId}}] Failed creating "${{folderName}}"`, createRes);
          continue;
        }}
        await sleep(800);
      }}

      for (let c = startChunk; c < chunks.length; c++) {{
        if (!collectionId) break;
        let editRes = await igPost(`/api/v1/collections/${{collectionId}}/edit/`, {{
          added_media_ids: JSON.stringify(chunks[c])
        }});
        if (editRes && editRes._status === 404) {{
          editRes = await igPost(`/api/v1/web/collections/${{collectionId}}/edit/`, {{
            added_media_ids: JSON.stringify(chunks[c])
          }});
        }}
        console.log(`[Worker ${{workerId}}] Added ${{chunks[c].length}} more Reels to "${{folderName}}"`);
        await sleep(800);
      }}
    }}
  }}

  await Promise.all([folderWorker(1), folderWorker(2), folderWorker(3), folderWorker(4)]);

  console.log("=== STEP 3: Unsaving USELESS Reels (4 parallel workers) ===");
  const unsaveList = PAYLOAD.unsave_media_ids || [];
  let unsaveIndex = 0;
  let unsaveDone = 0;

  async function unsaveWorker(workerId) {{
    while (unsaveIndex < unsaveList.length) {{
      const idx = unsaveIndex++;
      const mediaId = unsaveList[idx];
      await igPost(`/api/v1/web/save/${{mediaId}}/unsave/`, {{}});
      unsaveDone++;
      if (unsaveDone % 10 === 0 || unsaveDone === unsaveList.length) {{
        console.log(`[Unsave] Completed ${{unsaveDone}}/${{unsaveList.length}}`);
      }}
      await sleep(700);
    }}
  }}

  await Promise.all([unsaveWorker(1), unsaveWorker(2), unsaveWorker(3), unsaveWorker(4)]);
  console.log("=== ALL DONE! Refresh your Instagram Saved page to see your organized collections. ===");
}})();
"""

with open("ig_instant_sync.js", "w", encoding="utf-8") as f:
    f.write(js_code)

print("Updated ig_instant_sync.js successfully!")
