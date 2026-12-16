# 11 · Scene plans: any setting, built from scratch

Owner, 2026-11-30: "I want it to build literally ANY setting... once it receives the idea from the site it should
build the setting from scratch... the models' clothes, faces, all features, and the locations." Example: the Pope
Formosus script needs a papal hall with a throne, the river Tiber, a Roman street and a prison cell, plus a pope in
a mitre, a skeleton in papal robes and a deacon in a black cassock.

## How it works

1. **A script** comes from the owner's site (pasted into New video → "Script from my site").
2. **The director** (`src/stages/01-direct.ts`) splits it into beats in code, so the words never change. Voice
   directions (`<gasp>`, `|Emphasis|`) stay in the narration for the voice site and are left out of captions and word counts.
3. **The scene plan**: the owner's site (Gemini, `POST /api/v1/generate`, same key as the voice) designs it; the local
   model takes over if the site can't be reached. The plan holds every location, every character's look and the
   shots for each beat. It uses only names from `assets/kit.json` (data, never code), and code repairs anything off
   (colour names become codes, unknown objects are dropped or built from their parts, ids are fixed).
4. **The builder** (`src/blender/builder.py`) makes each location from scratch at its own spot in the scene. The
   renderer switches each place's lights and sky on only during its shots, so one video can visit several places.
5. **Costumes** (`src/blender/costume.py`, `avatar.py`, `wardrobe.py`) dress the owner's rigs from each look.
   Owner, 2026-11-30: "the hair and beard look like blocks... the hat looks like a stick and a triangle... legs poking
   through the robe". So:
   - **Hair, beards, caps, hoods and helmets** are cut from the character's own head surface and pushed out, so they
     hug the head: a domed crown, an uneven hand-drawn hairline, beards along the jaw, a mustache, fine strands.
   - **Hats with their own shape** are lofted solids around the head: a papal mitre with a gold band and lappets, a
     crown with points and pearls, brimmed hats. Hair under a hat stops at the hat line; hats over hair get room.
   - **Clothing detail is painted on the body** (trim, buttons, belts and buckles, cuffs, lapels and tie, pockets,
     zips, armour plates, aprons, sashes, dresses and coats to the knee), so it bends with the body and can't poke
     out. Paint is measured on each part's real axes and the rig's own wrist, elbow and ankle bones.
   - **The only stiff pieces** are ones that can't poke: a robe's flared hem on each shin (tucked away whenever the
     character sits, when a robe drapes over the knees), a cape hanging behind the back, a collar tab below the face.
   - Special looks (skeleton, ghost, zombie, robot, vampire, alien); each emotion's face comes from a face style
     (`assets/face-styles.json`).
6. Timing, the visual check, effects and encoding run as for any story.

## The director: a film crew in three passes (owner, 2026-11-30)

Owner, after the first full video: "It seems like it has no brain and is just animating random things... I need
connection." and "think like an artist, director, editor and photographer... wild, but never unrelated to the story."
`src/stages/01-direct.ts` works in passes, each its own call to the site's Gemini (or, only when the owner chooses it,
the local model):

1. **Imagine** (no limits): the crew (director, cinematographer, production designer, casting, crowds, editor)
   writes the film's vision, its world (places, cast, who else is there) and, for every beat, what the viewer sees,
   the camera, the people and the atmosphere. Rules it is given: every line becomes a picture of exactly what it
   says; real places are full of people; show, don't tell; the camera always has a reason; light and weather carry
   the mood; never the same framing twice; hook in the first second.
2. **Design**: that vision translated into what the app can build (kit places, costumes, film shots, actions,
   directions). Whatever it can't build yet goes into `wishes`, saved to `library/wishes.json`: the most common
   wishes are what to add to the kit next.
3. **Critic**: a separate call sees only the words and the plan in plain sentences and scores every beat: *shows
   the words* (sound off, would you understand the line?) and *cinematic*. Any beat under 7 / 6 sends the plan back
   for one redesign with the critic's fixes, and the critic checks again. The scores are in the log and the app.

Code then repairs the plan so it always builds: a detail shot of an object that isn't there becomes a close-up, a
follow shot without anyone moving becomes a wide shot, a follow shot of someone leaving goes "away" into the distance.

### Film language (render.py `cine`)

| Shot | What the camera does |
| --- | --- |
| establishing | a high, wide view of the place, drifting (rooms: from a front corner across to the far corner); may be empty |
| aerial | high above the front, looking out over the whole place to the horizon, slowly arcing |
| tracking | travels beside someone walking or running, with room ahead of them |
| follow | from behind someone leaving; keeps up for a moment, then stops and lets them go into the distance |
| low-angle | from knee height looking up: power, threat, orders |
| high-angle | from above looking down: small, trapped, beaten |
| over-shoulder | over one character's shoulder at the other; the two turn to face each other |
| detail | a close-up of one object of the location (`subject` = its id) |
| reveal | starts on a face, pulls back to show the whole place |

The camera never films a built room from outside its open front, and pulls in front of anything solid between it
and what it films. Two-shots and over-shoulder shots stand the pair close enough for a waist-up frame. A long shot's
extra angles follow the new kinds: after everyone has left, the next angle is the empty place.

### Actions that tell the story (acting.py)

order, point, salute, kneel, bow, pray, read, write, hide, look-around, cower, nod, shake-head, shrug, argue,
cross-arms, hands-on-hips, wave, beckon, search, stand-guard, carry, throw, slump, plus the moves sneak and march and
`direction` (left, right, away, toward) for every walk and run. Each preset lists the actions it allows
(`actions_allowed`; history: no comedy).

## Fire, weather, held things and crowds (Stage 3, owner, 2026-11-30)

"The flames engulfed the Prussian archives... by dawn, the library was ash... he vanished into the Russian
wilderness... kill anyone who leaves with a piece of paper." These are now things the plan can show:

- **Fire and air** (`atmos.py`): any object can have `"burning": true` (blocky flames, sparks, a smoke column and a
  flickering glow; buildings also burn out of their windows and door). A location's `effects`: `fire` (its biggest
  burnable things burn; outdoors with nothing to burn, fires in the background), `smoke` (columns in the distance),
  `embers`, `ash` (falling grey flakes; also automatic for a fire at dawn). Weather `snow` and `rain` really fall
  outdoors (or in a room without a ceiling). Every effect is a looping stream of particles driven by the scene's own
  time: nothing is simulated, so every render of a frame is identical. Effects are named `fx_*`; the visual check and
  the camera treat them as light, never as solid (a snowflake can't "block a face").
- **Vanishing** (`render.py vanish_fog`): outdoors, someone who runs or walks away into the distance is swallowed by
  fog that thickens during their shot and stays over the empty place afterwards.
- **Ruins**: kit objects `rubble`, `charred-beam` (with glowing embers) and `broken-wall`. "The morning after" is its
  own location (dawn, gloomy, ash, rubble).
- **Held things** (`props.py`, `holds` per character in a shot): ledger, book, letter, papers, map, scroll, torch
  (really burning), lantern, candle, briefcase, bag, crate, sword, spear, shield, flag, key, coin-bag, cup, bottle.
  The arm holds them out (both hands in front of the chest for books, papers, crates). With `throw` the thing leaves
  the hand and flies in an arc toward the nearest fire (or across the frame, never at the camera); with `hide` it
  disappears into the coat; with `read`, `write`, `carry` it is held in front. Held things belong to the character's
  own collection, so the check treats a hand around a handle as one body but still checks the thing against the set.
- **Crowds** (`crowd.py`, a location's `extras`): up to 4 groups (civilians, soldiers, servants...) of 1-12 each, up
  to 26 extras outdoors and 14 in a room. Activities: walk, flee, march (moving along clear lanes behind or beside the
  stage; outdoors they pass through and come round again, indoors back and forth) and stand, watch, guard, work,
  kneel, cower, carry, talk, pray, point (a settled pose from acting.py, facing the action when they watch). Each
  group is up to 3 dressed variants copied with shared meshes; walking legs and arms are formulas on the frame number.
  Extras never stand on the stage, in front of the camera or in an object's footprint.

## Storyboard before the render (Stage 4, owner, 2026-11-30)

"Show me what it will look like before the long render." `npm run make -- <job> --storyboard` (the app does it right
after planning when "Show me a storyboard first" is ticked, or Storyboard tab → Make a storyboard) makes the voice
and timing, builds the scene, runs the visual check, and renders one small still from the middle of every shot into
`jobs/<id>/storyboard/` with `storyboard.json` (each shot's words, kind, who does what, length and check issues).
In the app's Storyboard tab the owner writes what should change on any shot (or the whole video) and presses
Redesign: `01-direct.ts --revise <job> --notes-file <notes>` sends the current plan and the notes to the designer
(the words, beats and voice stay; the voice is kept marked up to date), the critic checks it, and a new storyboard is
made. "Looks good: render the video" starts the full render.

## Sound, place cards, the same place later, quick preview (owner, 2026-12-02)

- **Ambience** (`src/audio/generate.ts` → `assets/audio/ambience/`, each with its license sidecar): 20-second seamless
  loops of fire, wind, rain, crowd, crowd-panic and footsteps, generated from code. 05-timing picks them per shot
  from the plan (a burning place → fire; rain → rain; snow, fog or a cold or eerie outdoor place → wind; extras
  fleeing or cowering → crowd-panic, 4+ extras → crowd; someone walking or running → footsteps) and joins them into
  stretches (`timeline.ambience`); compose.py lays the loops end to end, quiet under the narration (ducked while it
  speaks) with short fades at the cuts.
- **Place cards** (`location.caption`, e.g. "Königsberg, January 1945"): shown the first time a place appears, upper
  part of the frame on a dark band, serif, fading in and out (`timeline.cards`, compose.py). For real places and
  times (history); invented places have none.
- **The same place later** (`same_as` + `state`): a location that repeats an earlier one is built with exactly its
  layout and objects (same seed), with its own time, mood, weather and effects. `state: burned`: every surface
  charred (outdoors only the built things, not the land), lamps out, rubble and charred beams among the things,
  ash and smoke; `ruined`: rubble only. Nothing still burns.
- **Quick preview** (`npm run make -- <job> --preview`, app: ⚡ Quick preview): the whole video at 40% size, 6
  samples, no ray tracing, motion blur or visual check, with captions and sound, into `preview.mp4` (the final
  frames and video are untouched). For judging motion, timing and sound before the final render.

## Movement (owner, 2026-11-30)

Actions walk-in, walk-out, walk-across, walk-forward, run-in, run-away, pace and turn-around move the whole character
(`render.py plan_move`, `acting.py walk`). A path stays inside the place, keeps 2.7 studs from the other characters
and clear of the set's objects (`Location.OBSTACLES`; in the ready-made places the beds and the open stage), and the
walk cycle follows the distance covered, so feet never slide. Walk-ins are framed on where the walker ends up (they
enter from off screen), walk-outs on where they start. The face rule skips characters entering or leaving on purpose.
Movement is for wide and two-shots; sitting characters don't walk (LEG_ACTIONS). The next camera angle after an exit
doesn't show the one who left.

## Saved objects (owner's idea, 2026-11-30)

A custom object the AI designed is saved to `library/objects.json` once its video rendered and passed every check
(`make.ts` → `src/lib/library.ts`). The director offers saved objects to the AI as `saved:<name>`, so things look the
same from video to video. The owner deletes any bad one in Settings → Saved objects. Data only, never code; app
updates never touch `library/`.

## A location

```json
{"id": "synod-hall", "name": "the papal hall in Rome", "base": "room", "size": "large",
 "floor": {"material": "marble", "color": "#D9D2C4"}, "walls": {"material": "stone"}, "ceiling": "beams",
 "time": "night", "mood": "dramatic", "weather": "clear",
 "objects": [{"id": "throne", "kind": "throne", "zone": "center-back"}, {"kind": "column", "zone": "sides", "count": 6},
             {"kind": "custom", "id": "cell-bars", "zone": "right-wall", "parts": [{"shape": "box", "size": [0.25, 0.25, 7.5], "at": [0, 0, 3.75], "material": "metal"}]}]}
```

- **base**: room (any indoor space, open toward the camera; a real room, `rooms.py`: its floor from `floor`, plaster,
  stone or brick walls from `walls` ("wood" after the medieval eras: panelled), real windows unless the name says a
  cellar, vault, cell, lift or cave, its furniture made in the place's era by `furniture.py`), outdoor (terrain and sky, with features such as a
  river, lake, road, path, hills, mountains, forest or skyline) or street (a whole real town, `town.py`: the
  characters on its high street just short of a T-junction, and across the junction, facing them, the story's own
  building, its hero or centre-back building with its label on the sign; the town's own rows stand for the plan's
  other buildings).
- **zones**: where objects go. The stage (characters) and the camera area in front of it always stay free. Seats
  (throne, chair, bench, pew, stool, sofa, toilet, seat-row) in center-back, back, left or right are where "sit" goes.
- **time/mood/weather** set the sky, sun, room light, colour and haze.

## A character

```json
{"id": "stephen", "name": "Pope Stephen VI", "kind": "person",
 "look": {"body": "man", "skin": "#E8C29A", "outfit": [{"item": "robe", "color": "#F4F1EA", "trim": "#D4AF37"}, {"item": "cape", "color": "#B3122E"}],
          "headwear": {"item": "mitre", "color": "#F4F1EA"}, "beard": {"style": "full", "color": "#A0A0A0"}, "face_style": "villain"}}
```

A "creature" behaves like the monster (it lurks); a "person" blinks and can hold things.

## Rules (also in docs/03 Places)

- Every kit object passes the solid and shimmer checks on its own (`kitsweep`: build each maker alone and check it).
  Parts grow 2 cm so touching parts overlap instead of lying face to face; everything sits 1.5 cm into its floor.
- Things that hang on a wall mount on the wall surface; furniture along a wall stands just in front of it.
- Seated characters sit back far enough that their bent knees clear the seat's front edge, a little above the
  cushion, in the "chair" pose.
- Adding a kit object: write the maker in `kit.py`, list it in `assets/kit.json` with a one-line description, run
  the kit sweep. The AI can use it from then on.
- Audience: the `history` preset is 13+ (PG): grim facts can be told, nothing gory is shown; violent events happen
  off screen and the shots show the faces and the place instead.

## Eras, names and story objects (2026-12-03)

Places stay custom for each story (the owner's choice); what improved is the parts. A location has an `era`
(`assets/kit.json` eras: ancient, medieval, early-modern, industrial, war-era, modern), set by the director or from the
story's year; every building kind is built in that era's style, and the same place later (`same_as`) keeps it.
New kinds: `shopfront`, `tavern`, `workshop`, `church`, `townhouse`. Any object may carry `label` (up to 28
characters painted on its sign or board: a shop's or a street's real name) and `hero: true` (at most 2 per place:
the object the story is about, placed behind the characters). The builder adds the era's everyday clutter to streets,
towns and rooms by itself (`DRESS` in `src/blender/builder.py`), so the plan names only what makes this place.
Whatever the narration names must be there: `src/lib/show-words.ts` (docs/03, "Show the words").

