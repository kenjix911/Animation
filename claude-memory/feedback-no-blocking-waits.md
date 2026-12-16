---
name: feedback-no-blocking-waits
description: The owner keeps sending long blocking waits to the background; run long jobs in the background and keep working or report
metadata:
  node_type: memory
  type: feedback
  originSessionId: 03a41c79-6254-4cd5-a39c-3c673d49c0fd
  modified: 2026-12-03T04:27:55.336Z
---

On 2026-12-02 the owner manually moved every long blocking wait (until-loops that waited on renders, idea runs and builds) to the background, about six times in one session.

**Why:** a blocking wait freezes the session for many minutes, so they can't follow progress or step in.

**How to apply:**
- Start renders, model runs and installer builds with `run_in_background`.
- Get the finish signal from task notifications or a Monitor, not a foreground `until` loop.
- In the meantime, do other useful work: tests, docs, code review.
- When nothing else is left, give a short status line rather than sitting in a long wait.

Related: [[feedback-show-live-progress]]
