---
name: feedback-show-live-progress
description: "The owner wants every long step in the Story Shorts app to show live, visual progress, and wants generated work to actually pass, not just be generated"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 03a41c79-6254-4cd5-a39c-3c673d49c0fd
  modified: 2026-11-30T08:16:18.805Z
---

Every long-running step in the app (writing a story, generating ideas, rendering) must show live, visual progress: the current step, a progress bar, speed, time left, and the content as it appears. A log alone is not enough.

**Why:** On 2026-11-30 the owner said that after clicking "Write this story" they had no idea whether anything was happening and were "just sitting there wondering if it's working"; they also complained that ideas and stories took "WAYYYY too long" and that stories "rarely pass the checks", so ideas felt useless.

**How to apply:** When adding or changing a pipeline step, emit `PROGRESS {json}` lines (see `src/lib/ollama.ts` `progress()`) and show them in the app (`LiveWork` in `apps/desktop/src/renderer/App.tsx`). Prefer fixing problems in code over regenerating whole outputs with the model, and only offer ideas that can be made with the current assets. Related: [[project-channel-style]].
