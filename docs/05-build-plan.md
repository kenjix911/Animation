# Build plan

Build in this order. Each milestone ends with something you can watch.
Don't start the next one until the current one's "done when" is true.

## Milestone 1 — One hard-coded video renders

- Set up the Node/TypeScript project, Remotion, React Three Fiber.
- Build exactly what `templates/example-story.json` uses, nothing more:
  1 place (bedroom); 3 characters (hero-kid, little-sibling, monster-shadow);
  6 shot types (wide-player, two-shot, close-up-reaction, insert-prop, overhead, push-in);
  9 faces (shocked, sleeping, sleepy, worried, smug, grin, scared, angry, happy) plus `neutral`, the default;
  6 poses (idle, sit, sleep, point, stomp, fall); 2 props (phone, light-up-sneakers);
  2 effects (vhs-glitch, camera-shake); the cut-to-black loop.
- Render `templates/example-story.json` by hand-written timeline (no AI, no voice yet).

**Done when:** `npm run render:example` outputs a 1080×1920 MP4 that looks like a
Roblox-style scene with readable faces and good lighting.

## Milestone 1b — Blender renders the example like a short movie

Done in three.js first (prototype). Owner feedback: "doesn't look like Roblox", "still avatars
with camera movement", "needs to be a short movie, top-notch quality". So:

- Avatars from `assets/rigs/` + `assets/faces/roblox/`: Jay, Sam and the shadow monster as
  custom avatars (colours, clothes, accessories) in `assets/characters/*.json`.
- `assets/actions/actions.blend`: idle-breathe, sit, sleep, reach, point, stomp, fall,
  shrink, wave, cheer, talk, flinch; automatic blinking; face swaps on the beat.
- The bedroom rebuilt in Blender, Roblox-like materials and lighting (spookier for scary).
- `src/blender/render.py` reads story + timeline and renders 1080×1920 PNG frames with Eevee;
  Remotion adds overlays and encodes. Camera: handheld sway, push-ins, punch-ins on scares.
- Schema gains per-shot `actions` (who does what, when).

**Done when:** `npm run render:example` gives a video the owner calls "a Roblox short movie":
every shot has a character moving, faces read, nothing feels like a still.

## Milestone 2 — Story JSON drives the render

- `src/lib/schema.ts` (zod) mirrors `templates/story.schema.json`.
- `src/lib/assets.ts` lists every available name from `assets/`.
- Stages 02 (validate), 06 (stills), 07 (render) work from a story file.
- Placeholder timing: fixed 2 s per shot.

**Done when:** editing the example story's shots changes the video, and an unknown
place name fails with a clear message.

## Milestone 3 — Voice and captions

- Stage 04: ElevenLabs with timestamps, one voice per character, narrator voice per preset.
- Stage 05: characters → words → caption cues; shot durations stretch to fit the lines.
- Caption styles from the preset (word-by-word pop, outline/shadow, position).
- Music bed + SFX from `assets/audio/`, ducked under the voice.

**Done when:** the example video has synced word-by-word captions, no gaps over 1 s,
and audio that sounds mixed, not stacked.

## Milestone 4 — The AI writes the story

- Stage 01 with `prompts/write-story.md` and the schema as structured output.
- Stage 03 script checks + variety guard.
- One automatic retry with the validation/check errors attached.
- `npm run make -- --preset <name> [--idea "..."]` runs 01-07.

**Done when:** 5 runs per preset produce valid stories that render without hand edits.

## Milestone 5 — Review and approve

- Stage 08 builds `review.html` (video, stills grid, checklist, title/description/tags draft).
- `approve` and `redo --note` commands.
- Stage 09 uploads with the YouTube Data API: OAuth on first run, `privacyStatus: private`
  plus `publishAt` for scheduling, `containsSyntheticMedia: true`, made-for-kids flag from
  `config/channel.json`. Saves the video id to the job and adds it to `jobs/history.json`.

**Done when:** you can go from `make` to a scheduled video in under 5 minutes of your time.

## Milestone 5.5 — Idea generator

- Stage 00 per `docs/08-idea-generator.md`: generate (14 candidates), YouTube market check
  with 7-day cache, separate critic call, code-computed score, safety gate, top 10 with variety.
- `ideas/<date>-<preset>.md` in the output format from the spec.
- `make --idea <id>` passes the chosen idea into stage 01.
- Stage 10 `track` + `calibrate` (needs published videos, so it starts collecting now and
  becomes useful after ~20 uploads).

**Done when:** `npm run ideas -- --preset scary` returns 10 ideas in under 2 minutes, scores
spread honestly (rerunning `docs/09-sample-scary-ideas.md`'s ideas lands within ±5 of the
hand scores), and the market numbers match what YouTube shows.

## Milestone 6 — Grow the vocabulary

- Add places/characters/effects needed by the scary and facts presets
  (forest-night, street, school-hallway, monster-shadow, vhs-glitch, embers, pop-up label).
- Make 10 videos, watch them, turn every "feels off" into a rule + check.

**Done when:** you'd post 8 of 10 without edits.

## Milestone 7+ (optional)

Local web UI, batch mode, schedule calendar, more presets. See "Later, not now" in
`04-system-design.md`.
