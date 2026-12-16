# System design

Goal: one idea in, one approved Short out, with as few moving parts as possible.

## The big idea

Split the work into two halves that never mix:

- **The AI decides *what* happens** — it writes a `story.json` using a fixed vocabulary
  (these places, these characters, these shot types, these faces, these effects).
- **Code decides *how it looks*** — a deterministic renderer turns that JSON into frames.

Why: AI-written rendering code is slow, expensive, and breaks in new ways every video.
A fixed vocabulary is fast, cheap, testable, and gets better every time you add one
well-built place or shot. Both tutorials hit this wall (see `02-research-tutorials.md`):
their best results came after they stopped letting the AI improvise the scene and gave
it a rule book plus reusable places.

## Pipeline

Each stage is one file in `src/stages/`, reads `jobs/<id>/story.json`, writes its output
next to it, and can be re-run on its own.

```
00 ideas ─▶ [human picks] ─▶ 01 write ─▶ 02 validate ─▶ 03 check ─▶ 04 voice ─▶ 05 timing ─▶ 06 stills ─▶ 07 render ─▶ 08 review ─▶ [human] ─▶ 09 publish ─▶ 10 track
```

Stage 00 (`npm run ideas`) and stage 10 (views at 7 and 28 days, feeding `npm run calibrate`)
are specified in `docs/08-idea-generator.md`.

| # | Stage | Input | Output | Notes |
| --- | --- | --- | --- | --- |
| 01 | write | preset, optional idea, recent history | `story.json` | Claude API + `prompts/write-story.md`; structured JSON output |
| 02 | validate | `story.json` | pass / errors | zod schema; every name must exist in `assets/`; on fail, send errors back to 01 once |
| 03 | check | `story.json` | `check.json` | Script-level criteria (hook, names, planted detail, ending, variety vs last 20 videos) |
| 04 | voice | narration lines | `voice/*.wav`, `voice/voice.json` | `src/blender/voice.py`: the owner's Cadence Studio voice site (API key), one narrator per video; word times from Vosk aligning the script offline |
| 05 | timing | voice.json | `timeline.json` | `src/stages/05-timing.ts`: shot lengths from the voice, caption words, audio and SFX cues; fails on dead air, over-long shots, wrong total length |
| 06 | stills | `timeline.json` | `stills/*.png` | One frame per shot. Cheap. Catches camera/lighting mistakes before the slow render |
| 07 | render | `timeline.json` | `frames/*.png`, `video.mp4` | `src/blender/render.py` (Eevee, 1080×1920, 24 fps) renders frames; `src/encode.ts` adds 2D effects (VHS glitch, cut to black) and encodes with Remotion's bundled ffmpeg. Captions and audio join here in milestone 3 |
| 08 | review | everything | `review.html` | One page: video, stills grid, checklist results, title/description draft |
| 09 | publish | approved job | YouTube video id | YouTube Data API `videos.insert`, scheduled with `publishAt` |

`ideas` runs 00. `make --idea <id>` runs 01-08 starting from that idea. `approve` runs 09.
A daily `npm run track` runs 10. `redo --note` appends the note to the job and
re-runs from 01 (or from 06 if the note is visual, e.g. "too dark").

## Tech choices (and why)

| Need | Choice | Why this one |
| --- | --- | --- |
| Language | TypeScript / Node | One runtime for everything; Claude Code is strong at it |
| 3D scenes + animation | **Blender 5.3** (headless: `blender --background --python src/blender/render.py`) | Owner decision 2026-11-28: real Roblox-avatar look and real character animation (walks, reaches, reactions), which the three.js prototype could not reach. Eevee renders fast on Apple Silicon |
| Avatars | `assets/rigs/*.blend` (Roblox starter rigs) + `assets/faces/roblox/*.png` | Custom avatars = rig + colours + clothing + accessories + face swaps, defined as data in `assets/characters/*.json` |
| Video assembly | Blender's video sequencer (`src/blender/compose.py`) | Captions (text strips), voice, music and SFX (sound strips, music ducked under speech) and the H.264/AAC encode, headless on Mac and Windows. Replaced Remotion, whose headless Chrome stalls when the Mac's display sleeps |
| Music and SFX | `src/audio/generate.ts` | Original procedural tracks and effects with license sidecars; no third-party audio |
| Building assets | Blender MCP (Blender Lab add-on + `blender-mcp` server, see `.mcp.json`) | Claude builds and inspects places, avatars and actions in a live Blender. Build time only |
| Story writing | Local model via Ollama (owner decision 2026-11-28: standalone, no cloud APIs) | JSON output against the schema, then zod validation and the critic pass; runs offline |
| Voice | The owner's Cadence Studio site (Gemini TTS behind one API), Vosk for word timing | One narrator voice the owner designed; captions stay on the words (median 0.02 s) |
| App | `apps/desktop/`: Electron + React + TypeScript, Mac and Windows | Library, live pipeline progress, visual check, review and posting in one window; real glass on both systems |
| Upload | YouTube Data API v3 `videos.insert` | Supports `status.publishAt` (scheduling) and `status.containsSyntheticMedia` (AI disclosure) |
| Validation | zod | Same schema guards AI output and code |
| Storage | Folders + JSON | No database to run or migrate |

Swap points (keep these behind small interfaces so one can change without the rest):
`VoiceProvider`, `Renderer`, `Publisher`. Nothing else needs an interface.

The first renderer was three.js (milestone 1 prototype, `src/render/`). It is replaced by
`BlenderRenderer`; the three.js scene code is deleted once Blender renders the example.

## The asset vocabulary (`assets/`)

This is where quality lives. Grow it slowly; each item should look good on its own.

```
assets/
  characters/   hero-kid.json, bully.json, little-sibling.json, mom.json, monster-shadow.json ...
  faces/        roblox/*.png (382 faces, kebab-case names) + faces.json mapping story names
                (happy, shocked, scared, sleeping ...) to a face file per character
  rigs/         Starter_Boy_Rig.blend, Starter_Girl_Rig.blend ... (third-party, not redistributable)
  actions/      actions.blend: idle-breathe, walk, run, sit, sleep, reach, point, stomp, fall,
                wave, talk, flinch, cheer, shrink ... (Blender actions on the starter rig)
  places/       bedroom/, school-hallway/, street/, kitchen/, forest-night/ ... (three.js scene modules)
  shots/        wide-player, two-shot, close-up-reaction, insert-prop, pov, push-in, overhead, whip-pan
  props/        phone, light-up-sneakers, calendar, notebook, birthday-cake ...
  effects/      vhs-glitch, camera-shake, slash-marks, gas-cloud, sparkle-burst, embers, pop-up-label, arrow
  audio/        music/<mood>/*.mp3, sfx/*.wav, each with a sidecar .json { "license": "...", "source": "..." }
```

Characters move, not just the camera: each shot lists what each character does
(`actions`, with start times), plus blinks and face swaps on the beat. The renderer turns
that into keyframes on the rig. A shot where nobody moves fails the timeline check.

A character is data, not a model per story:

```json
{ "id": "bully", "archetype": "big-kid bully", "color": "#D23C3C",
  "item": "backwards red cap", "body": "blocky-r15", "voice": "elevenlabs:<voice_id>" }
```

Transitions (`cut-to-black`, `flash-out`, `match-first-shot`) are not effects. They are the
values of `ending.loop` and are built into the renderer.

Each story picks names from these folders. The renderer loads them. Adding a new place
is a one-time job (by you or Claude Code), then every future story can use it.

Start small: **4 places, 6 characters, 8 shot types, 11 faces, 9 poses, 8 effects** is enough
for all three presets. `templates/example-story.json` uses only names from these starter lists.

## Presets

A preset is a JSON file in `config/presets/` that changes settings, never code:
length range, narration on/off, caption style, lighting, camera habits, allowed effects,
music moods, story shape. Adding a fourth preset = adding a fourth file.

## Automated checks

The checklist in `03-base-plate-criteria.md` is split by when it can be checked:

- **Script checks (stage 03):** hook line states the premise; face in first shot;
  at least two named characters; planted detail with setup and payoff beats; ending
  type set; comment prompt present; every fact has a source URL (facts preset);
  premise/place/cast not too similar to the last 20 jobs.
- **Timeline checks (stage 05/07):** first face visible by 0.0 s; no shot longer than
  the preset max; no silence over 1.0 s; total length inside the range for the story's
  `format` (e.g. scary `loop` 10-30 s);
  captions inside the safe zone; every audio file has a license.
- **Human checks (stage 08):** does it make you want to watch twice? Is the joke or scare
  clear? Anything a kid shouldn't see?

A failed automated check stops the pipeline with a plain-words reason. Most failures
loop back to stage 01 once with the error attached before stopping.

## Variety guard

To stay clear of YouTube's "generic or repetitive content" monetization rule, stage 03
keeps `jobs/history.json` (premise, place, cast, ending type per published video) and
rejects a new story that repeats the same premise or the same place + cast combination
within the last 20 videos. It also rotates ending types and openers.

## Folder layout

```
Animation/
  CLAUDE.md  README.md  .env  package.json
  config/      channel.json, scoring.json, presets/*.json
  templates/   story.schema.json, example-story.json
  prompts/     generate-ideas.md, score-ideas.md, write-story.md
  ideas/       <date>-<preset>.md / .json   (generated idea lists)
  cache/       youtube/                     (API results, 7-day cache)
  assets/      (see above)
  src/
    cli.ts               ideas | make | approve | redo | stills | track | calibrate
    stages/              00-ideas.ts, 01-write.ts ... 09-publish.ts, 10-track.ts
    render/              Remotion compositions; places/, shots/, effects/ as React components
    lib/                 job.ts (load/save), schema.ts, assets.ts, providers/
  jobs/<id>/             story.json, check.json, voice/, timeline.json, stills/, video.mp4, review.html
  tests/fixtures/        one story per preset
```

## Later, not now

- (Done early at the owner's request: the desktop app in `apps/desktop/` replaces the planned web page.)
- Batch mode: `make --count 5` to fill a week, still one approval each.
- Thumbnails/title A/B ideas.
- Other platforms.

Each of these reuses the same stages. None of them should be built before milestone 5.
