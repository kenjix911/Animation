# CLAUDE.md — Roblox-style Story Shorts Maker

You are building a desktop tool (Mac and Windows) that turns one idea into a finished,
captioned, vertical YouTube Short in a blocky Roblox-like style, then schedules it
for upload after the owner approves it.

Read these before writing code, in this order:

1. `docs/04-system-design.md` — the architecture. Follow it.
2. `docs/05-build-plan.md` — build milestone by milestone. Do not skip ahead.
3. `docs/03-base-plate-criteria.md` — the rules every video must pass.
4. `templates/story.schema.json` — the one data format everything shares.

5. `docs/08-idea-generator.md` — the "10 scored ideas" feature and its scoring rules.
6. `docs/11-scene-plans.md` — any setting, built from scratch: scripts from the owner's site become scene plans
   (locations + costumes from `assets/kit.json`), built by `src/blender/builder.py` and `kit.py`.
   `docs/12-site-scripts-api.md`: loading scripts straight from the owner's site (the endpoint it needs).
   `docs/15-production-packages.md`: Cadence Studio's production packages (versioned adapter `src/lib/production.ts`,
   the production contract, the capability registry `src/lib/capabilities.ts`); `npm run import -- <bundle.json>`.
7. `docs/10-channel-style.md` — our channel style ("Bedtime Chaos", from a study of Tyler, RID and Mosben):
   formats, writing rules, captions and look. `config/style.json` feeds it to the writer and the idea generator.

Background research (read when designing visuals, prompts or scoring):
`docs/07-kids-story-psychology.md` (what kids like and why: the story recipe),
`docs/09-sample-scary-ideas.md` (a scored test run against real YouTube data),
`docs/01-research-example-shorts.md`, `docs/02-research-tutorials.md`,
`docs/06-policy-and-risks.md`.

Audience: kids about 10-13 on YouTube Shorts and TikTok (TikTok is 13+). Exception (owner's choice 2026-11-30): the
`history` preset is 13+ and PG (grim facts told, nothing gory shown; not made for kids). Exception (owner's choice
2026-12-15): a production package rated older than its preset may be made for its own audience, per video ("Make it for
that audience" / `--own-audience`): story.json gets `"audience": "16+"`, `config/scoring.json` `older_audience`
replaces the kids' limits, and that video is never marked made for kids (docs/15).
Every story follows the recipe in `docs/07-kids-story-psychology.md` section 9 and passes
the safety gate in `config/scoring.json`.

## Prime directive: simplicity

- One language: TypeScript on Node 20+, with one exception: Blender scene scripts in
  `src/blender/` are Python, run only by Blender's bundled interpreter
  (`blender --background --python ...`). No separately installed Python.
- The desktop app (`apps/desktop/`) runs on Mac and Windows (owner's choice 2026-11-29: one shared app,
  replacing the SwiftUI one). Electron + React + TypeScript, glass via macOS vibrancy / Windows 11 Mica.
  It only drives the pipeline and reads `jobs/` (story.json, progress.json, visual-check.json, run.log);
  it never contains pipeline logic. Everything in the pipeline must work on both systems (no `npx`,
  no shell-only tricks, `os.path` / `path.join` everywhere).
- Overhaul (owner's brief 2026-12-02, `docs/13-overhaul.md`, the living plan, P0 → P4): local AI by default, zero cost.
  Ollama `qwen3:8b` (creative) and `gemma3:4b` (vision) on the owner's PC (RTX 3060 Ti, 8 GB: one model at a time,
  unloaded before renders); the Mac uses the PC's Ollama over the LAN or its own gemma3:4b. Site planning and site
  voices are opt-in. Where this conflicts with older notes below, the brief wins.
- Standalone (owner's choice 2026-11-28): everything runs on this computer. Ideas and stories come from a local
  model (Ollama). The narration comes from the owner's own voice site, Cadence Studio (owner's choice 2026-11-29:
  the only voice engine; one API key, kept in the Keychain / Credential Manager via the app, `CADENCE_API_KEY` on the
  command line; endpoint and voices in `config/channel.json` `voice_api`). Caption word timings come from Vosk,
  offline. The only network use: posting to YouTube and the owner's site (voice, and since 2026-11-30 scene plans
  for scripts through its `/api/v1/generate`, with the local model as the fallback). No other cloud APIs.
- One data file per video: `jobs/<id>/story.json`. Every stage reads it and adds to it.
- One command per action: `npm run ideas -- --preset scary`, `npm run make -- --idea <id>`,
  `npm run approve -- <id>`, `npm run repair -- <id>` (smart scene repair), `npm run make -- <id> --quality high`.
- Idea scores must stay honest: the market part is computed by code, the judgment part by a
  separate critic call, and `npm run calibrate` checks scores against real views.
- Every stage is a plain function in `src/stages/` that is safe to re-run
  (skips work whose output already exists unless `--force`).
- No database. The `jobs/` folder is the database.
- Prefer deleting code to adding options. A new setting must earn its place.

## Hard rules

- The Blender MCP (`.mcp.json`) is a build-time tool: Claude uses it to build and check
  places, avatars and actions. Making a video never goes through the MCP.
- The LLM never writes rendering code at runtime. It writes `story.json` using only
  the names in `assets/` (places, characters, actions, shots, faces, effects), or a scene plan
  (locations and costumes) from `assets/kit.json` names plus basic shapes for anything else.
  The renderer maps names to scenes. Data only, never code; unknown names fail validation.
- Video length comes from the voiceover timing, never from the LLM's guesses.
- Nothing is uploaded without a human `approve`. No auto-publish mode.
- Music and SFX come only from `assets/audio/` with a `license` field filled in.
- Characters use the Roblox avatar look: the owner's rigs in `assets/rigs/` and faces in
  `assets/faces/roblox/`, dressed as custom avatars (own colours, clothes, accessories). This is
  the owner's decision (2026-11-28), accepting the risk that these are Roblox's artwork.
  Still never: Roblox logos or the word "Roblox" in titles, thumbnails or the channel name
  without checking Roblox's Name and Logo Guidelines; other creators' characters; real people.
- The YouTube login lives in `.env` / the Keychain (gitignored). Never log or commit it.
- Every pipeline stage reports into `jobs/<id>/progress.json` so the app shows exactly where a job is.
- The installed app runs pipeline scripts pre-built into `runtime/*.mjs` (esbuild) on its own engine, so
  every pipeline script must stay bundleable: Node built-ins and npm packages only, paths from
  `process.cwd()`, child scripts via `script()` in make.ts. `npm run app:win` rebuilds them.
- Always run Blender with `--background --python-exit-code 1`: without it a crashed script exits 0 and
  a broken stage looks successful.

## Conventions

- `src/stages/NN-name.ts`, each exporting `run(job: Job): Promise<void>`.
- Validation with `zod`; the zod schema is generated from or kept identical to
  `templates/story.schema.json`.
- Tests: one fixture story per preset in `tests/fixtures/`, rendered to stills in CI.
- When the owner says something "feels off" in plain words ("too close", "feels dead"),
  turn it into a rule in `docs/03-base-plate-criteria.md` and an automated check in
  `src/stages/03-check.ts`, then fix the code.
