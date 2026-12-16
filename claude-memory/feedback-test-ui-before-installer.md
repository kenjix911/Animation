---
name: feedback-test-ui-before-installer
description: "Before shipping a Windows installer with app UI changes, load the built renderer in the browser with a mocked window.api and click through"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 03a41c79-6254-4cd5-a39c-3c673d49c0fd
  modified: 2026-12-01T01:32:05.345Z
---

Installer 0.9.8 shipped a React hook placed after an early return in the Settings voice panel. The Settings page went black on the owner's PC (2026-11-30). Typecheck can't catch this kind of bug.

**Why:** the owner tests only on the Windows PC, and every broken installer costs them a reinstall round-trip.

**How to apply:** after any change to apps/desktop/src/renderer, run `npm run build:renderer`, serve dist/renderer with a `<script>` that sets `window.api` to a Proxy returning canned data, open each changed page (#settings, #library/new, ...) in the browser pane, and click the changed controls before building the installer. App.tsx now has a PageGuard error boundary, so a crash shows a message instead of a black window. Related: [[feedback-show-live-progress]]
