---
name: reference-installer-download-link
description: "How the owner gets Windows installers: a LAN download link served from the Mac; the Mac's IP changes, so look it up and test before sending"
metadata:
  node_type: memory
  type: reference
  originSessionId: 03a41c79-6254-4cd5-a39c-3c673d49c0fd
  modified: 2026-12-08T04:50:18.716Z
---

The owner downloads each Windows installer on the PC from a plain HTTP server on the Mac:
`python3 -m http.server 8000 --bind 0.0.0.0 --directory apps/desktop/release/download` (Blender's bundled
python3.13), files named `Story-Shorts-Setup-<version>.exe`.

The Mac's LAN address is DHCP and changes (192.168.4.58 on 2026-12-04, 192.168.4.73 on 2026-12-07, 192.168.4.35 on 2026-12-08). Before giving a
link, run `ipconfig getifaddr en0` and `curl -sI http://<ip>:8000/<file>` to confirm a 200, then send
`http://<ip>:8000/Story-Shorts-Setup-<version>.exe`.

Browsers on the PC cancel a plain-http .exe download clicked from the chat, so also give the PowerShell line:
`curl.exe -o "$env:USERPROFILE\Downloads\Story-Shorts-Setup-<version>.exe" http://<ip>:8000/Story-Shorts-Setup-<version>.exe`.

**Why:** a link with a stale address silently fails on the PC; the owner asked for the link to be resent after one.
**How to apply:** every time an installer is built and handed over. Related: [[feedback-test-ui-before-installer]].
