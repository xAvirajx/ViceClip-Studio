---
name: free-llm-router
description: Multi-model quota router and resilient fallback engine in backend/gemini_utils.py. Automatically switches across gemini-3.8-flash, gemini-2.5-pro, gemini-3.5-flash-lite, and local fallbacks so quota limits never stop a run.
---

# Free LLM Router & Quota Shield

Guarantees uninterrupted pipeline execution even under heavy rate limits, 429 quota exhaustion, or 503 transient API overloads.

## Fallback Priority Chain
1. `gemini-3.8-flash` (Primary high-speed intelligence engine)
2. `gemini-2.5-pro` (Deep reasoning & structured extraction fallback)
3. `gemini-3.5-flash-lite` (Ultra-lightweight fallback)
4. `gemini-2.5-flash` (Resilient high-quota fallback)
5. Local Rule-Based Heuristic Fallback (Instant offline completion with zero API dependence)

## Integrated in `backend/gemini_utils.py`
Calls `generate_with_fallback()` with automatic retry, exponential backoff with jitter (3s, 6s), and active background heartbeats.\n