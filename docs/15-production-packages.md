# 15 · Production packages from Cadence Studio

Cadence Studio exports a **production package** with each story: the narration plus a structured film plan (cast,
places, props, beats with the events the viewer must see, suggested shots, continuity, colour script, light, effects,
sound). Story Shorts reads it as the story's creative intent and turns it into what the studio can build. The local
model no longer imagines the film again: it only designs the shots (MASTER DIRECTIVE §6-7).

Checked against a real export, `the-uninvited-guest.cadence-bundle.json` (2026-12-15), now the test fixture
`tests/data/cadence/the-uninvited-guest.bundle.json`.

## Using it

- App: **New video → 🎬 Script from my site → 📦 Open a production package**, pick the `.json`, then **Plan the video**.
  The title, the words and the kind of video (scary / funny / history) come from the package. A package for an older
  audience than the preset shows a warning, and a box: **Make it for that audience** (see "Its own audience" below).
- Command line: `npm run import -- <bundle.json>` (add `--engine local` to use the local model; `WRITER_MODEL=qwen3:8b`
  on the PC). The same as `node src/stages/01-direct.ts --production-file <bundle.json>`.
- The job gets `production.json` (the package as read, plus the trace below) and `cadence-bundle.json` (the export
  exactly as it came) next to `story.json`.

## Versions

| Export | Read as |
|---|---|
| bundle `bundleVersion` 1.x with `productionPackage.schemaVersion` = `cadence.production.v1` | the v1 adapter |
| the package alone (`schemaVersion` at the top), its `completeNarration.fullText` as the script | the v1 adapter |
| any other `schemaVersion` or bundle major version | refused: "update the app" (never guessed at) |
| plain text scripts, site scripts with a storyboard (docs/12) | unchanged (`--script-file`, `--vision-file`) |

Adapter: `src/lib/production.ts` (`readProduction`). A new Cadence version gets its own reader that produces the same
contract; the rest of the app never sees Cadence's field names.

## The production contract (`story-shorts.production/1`)

What `readProduction` returns and `jobs/<id>/production.json` stores, in four parts:

1. **Mandatory story facts**: `narration` (the script with its sound cues, Cadence's segments marked `estimated`
   unless the export says `verified`), `characters`, `locations`, `props`, `continuity`. These may not be contradicted.
2. **Mandatory visible events**: each beat's `events` (Cadence's `mandatoryVisualRequirements` and
   `requiredVisibleActions`), each judged against the capability registry (below).
3. **Creative suggestions**: `suggestions` (shots, creative direction, colour script, lighting, effects, sound,
   caption ideas). The plan may adapt them.
4. **Technical decisions**: the plan itself (`story.json`) and `trace`: for every mandatory event, the shots that
   carry it and whether it is `planned`, `approximated` or `missing`.

Ids are the app's own (short, lowercase): `char_protagonist` "The Occupant" → `occupant`, `loc_bedroom` → `bedroom`,
`beat_1` → `b1`. Each keeps its `source_id`, so everything traces back to the package.

## What is checked (a package that fails is refused, with the reasons)

- Structure (zod): every id and every list that holds references is there; a missing one names its path
  (`productionPackage.narrativeBeats.0.locationId: …`).
- References: every beat, shot, prop, continuity entry, colour-script, lighting, effect, sound cue and narration segment
  points at a character, place, prop or beat in the package; no id is used twice.
- The words: the beats, in order, are the narration word for word (a beat that drifted is refused with the word where
  they part).
- The genre is a kind of video this app makes.

Warnings (the plan goes ahead, the owner decides): the package's audience is older than the preset's youngest viewer
(the first export says "young adults (16+)"; the scary preset is for kids 10-13 and its safety gate rules out
intruders); generic filler performances are ignored (Cadence gives a character with nothing to do
"acts visibly within the frame"); estimated timings are not used (length and cuts come from this app's own voice).

### Its own audience (owner's choice, 2026-12-15)

A package rated older than its preset can be made for that audience instead of being reworked for kids: tick **Make it
for that audience** in the app, or add `--own-audience` to `npm run import`. Only one video changes; the presets keep
their kids' limits. The story then carries `"audience": "16+"` (the package's age), and:

- the director gets `config/scoring.json` `older_audience` in place of the kids' safety gate: dark, frightening and
  realistic threats (an intruder) are allowed; gore, blood and wounds are still never shown (told at most), violence
  happens off screen, nothing sexual, no drugs as fun, nothing copyable and harmful, no real people or brands;
- stage 03's word check uses the older list (no gore words, nothing sexual, no swearing) instead of the kids' one
  ("dead", "knife", "stranger" are fine then);
- revisions keep it (the director reads it back from the story), and the package's own audience warning stays in
  `production.json` as the record of what Cadence said;
- **the video must never be marked made for kids.** The upload step isn't built yet: when it is, a story with
  `audience` uploads with made for kids off, whatever `config/channel.json` says.

The switch does nothing for a package that isn't rated older than the preset (the director says so). Tests:
`node tests/own-audience.test.ts`.

## How the director uses it

- **Beats**: the package's own beats (`beat_1` is `b1`), not the code's sentence split.
- **Vision**: built from the package (`directorVision`): creative direction, places, cast, and per beat what happens,
  the must-see events, the suggested camera and the colour script and light. The imagine pass is skipped.
- **Design and critic**: both get the mandatory block (`mustShow`): the ids to use, the props and what each one is in
  the kit, who is never shown in full, continuity, each beat's must-see events (with how an unbuildable one is shown
  instead). The critic marks a beat down when its events aren't in its shots.
- **No spoken lines**: the package's narration is final and gives no one a line.
- **The package's names win** (`adoptPackage`, before the plan is built): the model's own names for the places and
  people ("the-bedroom", its own id for the Occupant) become the package's ids everywhere in its plan, and the props are
  put in their place first. A close look with no subject is of the object the model named as its focus, or of the prop
  the beat's events name (b1: the deadbolt). The first real run needed both: it planned "the-bedroom" and left every
  close look's subject empty, so no shot counted for 8 events.
- **Code makes the facts true** (`applyProduction`): the props are in their place with their ids (a duvet is the
  bed's blanket in its colour, a door handle is the door's knob, a deadbolt is a metal slide bolt built from shapes); a
  character the package never shows in full ("silhouette is the primary form") is dressed all in black, taller than a
  person, kept out of close-ups, and seen only in the beats that show its shape (the shadow on the carpet, the figure
  at the foot of the bed), never in "my room is empty".
- **The room holds the story's things once**: one bed and one door when the package's props are the bed and the door
  (the first run planned two of each: which door?); a package bolt is built by the code at the height of a door's lock,
  on the door's wall, even when the model drew its own; a custom prop nothing in the kit builds is never given a
  stand-in shape: the log says the director must design it.
- **A shadow is a shadow**: a character the package never shows in full loses any kit special (the model made the
  Intruder the kit's ghost, which glows pale blue: it stood in the bedroom white).
- **In bed means in bed** (the directive's world state): once the package puts someone in bed ("huddled under my
  duvet"), every shot of them until a beat gets them up lies them there awake, and every shot that shows the bed (a
  close look at it, the room) has them in it (the first storyboard's "my room is empty" showed the bed empty, as if
  they had gone). The camera sees someone lying down from at least 40° above and from the side (`src/lib/camera.ts`):
  from the foot of the bed at mattress height the soles of their shoes hid the face. The renderer's own low angles
  and close looks don't take camera.ts's angles, so with someone lying down those become a look down on them
  (`high-angle`). A close look at a bed someone lies in put the camera inside them (two black stills).
- **The planted bed's payoff looks down on whoever is lying in it** (`src/lib/payoff.ts`, for any story, not only
  packages): the payoff detail shot of a bed showed it empty while the Occupant lay in it in every other shot of the
  beat. A look down on them in it counts as showing the bed. The picture check knows the built bed's `duvet` and
  folded-down `sheet` as covers (`src/blender/check.py`), so a head on the pillow by the sheet's fold is no longer
  "passes through" (19 errors in the first storyboard, one in every bed shot).
- **The length is the words'**: the package's narration is final, so a length outside every format of the preset
  (the first package: 38 s; scary loops are 10-30 s and stories 60-90 s) is a warning, not a failure, and the video
  keeps its format (`src/stages/05-timing.ts`). Other plans fail as before.
- **Each must-see event is carried by the right shot** (`carry`): a prop by a close look at it (only seen in the room
  counts as approximated; a knob or bolt event needs the close look in which it moves), a shadow or silhouette by a
  shot with the figure's shadow (the figure itself in frame only approximates it; never a shot of the bed it falls on), a
  face ("close up of terrified expression", "eyes darting") by a close-up of a character the package shows, anything
  else by the beat's people. Props are matched by whole words: the "bed" in "bedroom" isn't the bed.
- **An event with no shot gets one** (`coverEvents`, the last word after the model and the critic): a shot of its beat
  that carries nothing only it carries becomes the close look at the prop, the close-up of the face (with the event's
  emotion), or gets the figure in it. Each change is said in the log. An event no free shot can take stays `missing`
  and the plan fails: it is never counted as shown when it isn't.

## Capabilities (`src/lib/capabilities.ts`)

The registry is the vocabulary and the kit (shots, actions, faces, effects, places, objects, held things, costumes)
plus the gaps no block covers yet, each with the faithful stand-in the plan uses and records:

| Event | Today |
|---|---|
| a door handle turning | **supported** (2026-12-15): the knob turns slowly in the close look at the door, which looks at the knob; a grip bar across its face makes the turn show, and the door gives a little at the end, held by its lock (no door sounds: the kit has none) |
| a bolt sliding | **supported**: its bar and grip slide shut (or open) in the close look at it, on the door's wall at lock height |
| a bolt checked ("I checked the deadbolt three times") | **supported** (PR 2, 2026-12-15): object move `bolt-check` when the beat's words say it was checked or tried, as many times as they say (`shot.checks`: "three times" 3, "twice" 2, "double-checked" 2, "again and again" 3, no number once, at most 6), each a deliberate try held a moment: pulled most of the way back and driven home; slid shut first if an earlier shot left it open; it ends shut. A small warm light on the bolt in the shots that work it (black iron on a dark wall hardly showed). A shot too short for the count shows as many as fit (6 frames each), and 05-timing warns; no click (the kit has no lock sound) |
| a hand sliding the bolt | **supported** (2026-12-15): the character's own right arm (their sleeve, skin and hand, copied straight from their rig) comes up into the close look from the lower corner, takes the grip, slides it with the bar and lets go (`shot.hand`) |
| a hand turning a knob, trembling hands | approximated: the knob turns by itself; a face close-up with the emotion |
| a long shadow, a silhouette, a figure never shown | **supported** in a room with a door and a bed: the figure is never in the picture, only its shadow. A light at the door throws its long shadow across the floor; it comes from the door toward the foot of the bed (`approach`, walking, arms held out) or stands there (`still`). Elsewhere: a tall figure all in black, wide only (approximated) |
| a mattress sinking, weight shifting | **supported** (2026-12-15): the mattress and covers sink at the foot, on the side nearer the door, over most of the shot, and stay sunk (object move `sink`) |
| the eyes in extreme close-up, eyes darting | **supported** (2026-12-15): an extreme close-up (`intent: "eyes"`): the face fills the picture edge to edge, its eyes large at the top, the mouth at the foot for the breath, the camera aimed at the face itself and moving with it; with `look-around` the eyes glance from side to side (the face picture above the line between mouth and eyes slides sideways; the mouth stays) |
| one eye in extreme close-up | approximated: that close-up of the face (one eye alone would hide the held breath; in a tall picture both eyes can't fill it without the face round them) |
| holding a breath, exhaling, a gasp | **supported** (2026-12-15): actions `hold-breath` (chest up, chin up, dead still, lips pressed; then the shoulders drop, the head sinks and the mouth opens) and `gasp` (the head snaps back, the hands jump, the mouth flies open and stays open) |
| lying under the covers, huddled under a duvet | **supported** (PR 2, 2026-12-15): the sleeper lies on the mattress, arms down along the body, head on the pillow; for each shot `src/blender/covers.py` lays covers over the body as posed in it (they rise and settle with it, frame by frame), the sheet turned down under the chin, the face always out. The bed's own flat duvet is hidden for those frames (before: lying on top of it, hands up by the face). On a bed narrower than the body (bedroom.py's, 3.2 studs) the covers reach past the arms; the classic quilt keeps its colour. Kept by `tests/covers_test.py` (Blender) and the render check |
| peeking over the covers | **supported** (PR 2, 2026-12-15): action `peek-over-covers`, lying in bed (pose `sleep`, a place with a bed): the head comes up off the pillow in small nervous pushes, chin tucked, eyes over the covers and darting, then sinks back a little; filmed low from beyond the feet, the covers across the bottom of the picture (`covers.film`). With the big avatar head the face is never wholly behind the covers: the shot is the head rising over them |
| slow breathing, a blink | approximated: always there but small (the idle breathing, the automatic blink) |
| indoor fog, lens tricks (rack focus, vignette) | approximated: light, mood and the camera moves the vocabulary has |

Anything with no rule is `unknown` ("check it on the storyboard"), never claimed. Still to build: a POV shot (from the
eyes of someone in bed, over the covers' edge), a hand on a knob, one eye alone in the picture.

### Moves and shadows (`src/blender/motion.py`)

The plan names them as data; the validator (`src/lib/story.ts`) refuses anything the renderer can't build:

- `shot.object_moves: { "<object id>": "handle-turn" | "bolt-lock" | "bolt-unlock" | "bolt-check" | "sink" }`: a door's knob, a
  custom object with parts marked `"slides": true` (the package's bolt: its bar and grip), or a bed. The move happens
  in that shot only (the extra camera angles of stage 05 don't repeat it); a bolt keeps each move's end, and starts open
  when the first move locks it (shut when it's checked or unlocked); a bed stays sunk. `shot.checks` (1-6): how many
  times a `bolt-check` works it, from the beat's words (show-words `countChecks`, `checksSaid` in capabilities.ts);
  only on a shot with a bolt-check. A sinking bed's soft parts (mattress, duvet, sheet...) are cut finer
  first and get a shape key: a hollow 0.7 studs deep where something sits at the foot, on the door's side (at half a stud it showed only next to the frame before). Its shot is filmed high from beyond the foot of the bed, looking up it (the hollow near, the sleeper's face beyond), with the light from the door across the bed and the room dim: lit flat by the room and framed on the sleeper from the side, nothing was seen to sink.
- `shot.hand: "<character id>"`: a detail shot with a bolt move; their own arm slides it (never in `in_frame`).
- `shot.shadow: { "who": "<character id>", "move": "approach" | "still" }`: the character is posed and lit but
  invisible to the camera (EEVEE's ray visibility: casting a shadow, never seen), never in `in_frame`. The place must
  have a door and a bed. "approach": three steps straight in from the door (toward the bed, the shadow fell on the dark
  blanket and read as a blot), walking, the arms held out from the body (arms hanging and gliding, the first try, made
  a block with a head); "still": standing just past the foot of the bed, arms a little out, head on one side.
- How a shadow shot is made: a spotlight in the doorway at 1.75 times the figure's height, on only in its shadow shots
  (at just above head height, the first try, the shadow was a smear three times the room's length; at 1.75 it is about
  1.3 times longer than the figure is tall, still a person's shape); the room's own lights at 15% for those shots (at
  full they washed the shadow out); the camera high and steep, from behind the shadow's feet looking along it, so it
  lies up the picture head at the top (from beyond its head, the first camera, it came at the lens and its head was a
  blot), the angle chosen from a few so the shadow from feet to head and the bed with its sleeper fit inside the room.
  The picture check looks past a figure the camera can't see.
- The eyes and the breath: `intent: "eyes"` on a close-up (src/lib/intent.ts: tight 0.22, held still) frames the eyes; the eyes
  dart in `look-around` (avatar.py `key_look`: the face picture above the line between its mouth and its eyes,
  measured per face picture, slides sideways); `hold-breath` and `gasp` move the body (acting.py) and key the mouth
  (`acting.mouth_keys`: closed and pressed, then open on the exhale; snapped open on the gasp).
- A turning knob gets a grip bar (a knob is round: its turn didn't show) and a small warm light for its shot (dark
  brass in a dark room was black).

The names are in `assets/vocabulary.json` (`object_moves`, `shadow_moves`, actions `hold-breath`, `gasp` and
`peek-over-covers`). The package's rules put them on the shots (`stageMoves` with the hand, `stageBody` for the eyes,
the breath, a peek over the covers (on a close-up of someone in bed; one the world state leaves up is taken off) and the bed,
and the silhouette pass for shadows). The director (`01-direct.ts`, scripts and packages) may use them too: each shot
of its plan may carry `move` (with `subject`), `hand`, `shadow_of` / `shadow_move` and `eyes`; anything the place or
the shot can't stage is dropped and said. The preset writer (`01-write.ts`) can't: its ready-made places (the
bedroom, the backyard, ...) have no door and bed objects for motion.py to work on.
Tests: `node tests/motion-plan.test.ts` (the real plan of the first package, 14 wrong uses refused and 2 right ones
kept), and in Blender `tests/motion_test.py` (a door, a bolt, a bed and a figure built from boxes, keyed, and read
back frame by frame: the knob turns and returns, the bolt starts open and ends shut and the figure's own arm holds the
grip as it slides, the figure is unseen only in its shadow shots and walks in with its arms out, the mattress sinks at
the foot and stays sunk, the lights switch at the cuts).

## The first package: what the real export showed

- `|precise|` is a **stressed spoken word**, not a direction: Cadence's own timing counts it (16 words at 0.409 s =
  6.55 s for that segment) and leaves `<breath>` out. The app used to delete it from the voice and the captions;
  `spoken()` (TypeScript and Python) now keeps the word.
- `story.scenes` (4 scenes) and `narrativeBeats` (8 beats) describe the same narration at two grains; the beats are
  the ones with ids, events and references, so they are the ones used. Scene captions go to `suggestions.captions`.
- `estimatedSeconds` / `intendedDurationSec` (45) are estimates; the video's length comes from the voice.
- `recommendedVoiceId` (`shorts-viral-hook`) is a Cadence voice; it is kept as `voice_hint` and used only with the
  site's voice engine.

### The first storyboard, watched with the sound off (2026-12-14)

Planned locally (qwen3:8b, 386 s, 0 problems), voiced with Kokoro, 25 shots, 38.3 s, the picture check 0 errors.
Readable with no sound: someone checks a door bolt, goes to bed, lies there frightened, the door, more fear, a tall
dark figure standing in the bedroom, terror, and the ending still in bed. **Not readable** without the words, because
nothing builds them yet: the handle turning and the bolt sliding (both still), the shadow stretching across the
carpet (the figure is shown standing instead), the humming (sound only), and the mattress dipping. The close-ups of
someone lying down show the face upright. The two wide shots with the figure look greyer than the rest: that is the
"gloomy" mood's haze box (builder.py), which a camera far back sees more of. The picture checker (LOOK) didn't run:
it needs gemma3:4b, which isn't installed.

### The second storyboard, with the moves and the shadow (2026-12-15)

Same plan and voice, 25 shots, 38.3 s, the picture check 0 errors. Frames across each moving shot were rendered and
looked at, not just the middle still: the bolt's bar slides into its keeper (frames 130-150); the knob's grip turns
from flat to upright (292-324) and the door gives a little; the figure's shadow grows across a pool of light beside the
bed as it comes in, then a long figure's shadow lies from the foot of the bed. Readable with no sound now: the bolt is
locked, the knob turns by itself, something dark comes in, it stands at the foot of the bed. Still weak: the shadow
coming in reads as a big dark shape with a head more than as a person (the figure's arms hang at its sides, and it comes
toward the camera, which foreshortens it); the humming and the gasp are sound only; the mattress doesn't sink.

### The third pass: hands, breath, eyes, the bed (2026-12-15)

Same plan and voice; frames across every moving shot rendered and looked at (`jobs/the-uninvited-guest/moves-sheet.png`),
the picture check 0 errors and 0 warnings. With no sound: a hand comes up and slides the bolt shut; the face fills the
picture, lips pressed and still, then the mouth falls open on the breath out; the eyes glance about; a person's shadow,
arms out, stretches across the floor toward the bed while the sleeper lies there; the gasp is a gasp (head back, hands
up, mouth wide); the foot of the bed sinks into a hollow in the light from the door and stays sunk. Found and fixed on
the way: the sheet and the duvet crossed at their rounded bottom edges (seen once the duvet was cut finer for the
hollow); the shadow's camera, pushed in against a wall, cut the sleeper's face; the bed's hollow was out of the
picture, then too faint, until the shot looked up the bed from its foot with the door's light across it; the eye
close-up began on the whole face (a push in) and drifted as the head moved. Not built: one eye alone, a POV over the
covers, a hand on a knob, trembling hands. LOOK didn't run (gemma3:4b isn't installed).

Tests: `node tests/production-import.test.ts` (the real export, broken copies, a newer version, the package alone, and
a second unrelated package read after it, `tests/data/cadence/the-pudding-heist.bundle.json`, sharing nothing with it).
