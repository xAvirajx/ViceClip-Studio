---
name: ponytail-token-optimizer
description: Prompt context optimizer and token compression engine. Strips repetitive boilerplate, optimizes structured JSON payloads, and preserves critical agent instructions within budget.
---

# Ponytail Token Optimizer

Maintains lean prompt sizes and high attention concentration for long video transcripts and multi-agent conversations.

## Optimization Rules
- Transcripts: Compresses word timestamps to 2-decimal floats (`[start, end, "word"]`).
- JSON Schemas: Uses compact schema definitions without redundant descriptions.
- Error Traces: Extracts only relevant stack frame lines and error messages.\n