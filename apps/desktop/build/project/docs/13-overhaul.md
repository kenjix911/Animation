# 13 · The overhaul (owner's brief, 2026-12-02)

The owner's full brief ("Story Shorts: complete software overhaul") asks for a local, zero-cost AI animation studio:
Roblox-style characters that look alive, complete environments, a director that thinks like a film crew, reliable
previews and MP4 exports, and a creator-friendly app. This file is the living plan: what's done (verified), what's
next. Work goes in the owner's order: P0 → P4. Nothing is marked done without a test.

## Decisions taken from the brief (they replace earlier ones)

- **Local AI only by default.** Ollama with `qwen3:8b` (ideas, scripts, plans, shots: text only) and `gemma3:4b`
  (images: storyboard and frame checks). Sequential, never both loaded on the 8 GB card; unloaded before Blender
  renders. Context starts at 8K. The Mac connects to the PC's Ollama over the LAN, or runs gemma3:4b itself.
- **No cloud by default.** Planning through the owner's site (Gemini) and Cadence voices become an opt-in in
  Settings, off by default. The full workflow works offline after setup.
- **Local voices** (Kokoro-82M, Apache-2.0, through Blender's bundled Python like Vosk) replace the site as the
  default narrator; Cadence stays optional.
- **No sign-in** is needed for anything in the default (local) workflow.
- **Licence of the vision model (2026-12-15, pulled with the owner's OK on the PC):** gemma3:4b (Ollama
  68ceab7e468a, 3.4 GB) is under the Gemma Terms of Use (read with `ollama show gemma3:4b --license`): not open source;
  use is bound by Google's Gemma Prohibited Use Policy; "Google claims no rights in Outputs" (3.3). It is pulled by
  Ollama on each computer and never shipped in the installer, so nothing is redistributed.
- **Licences checked for local voices (2026-12-02, before building them):** Kokoro-82M weights Apache-2.0;
  kokoro-onnx MIT; it phonemizes with espeak-ng (GPL-3.0) through espeakng-loader. Plan: like Vosk, Setup installs
  them on the owner's computer from PyPI and Hugging Face; nothing GPL goes inside the installer. Checked against
  PyPI and GitHub: kokoro-onnx 0.6.1 MIT (needs Python 3.10-3.13: Blender 5.3's 3.13 fits), espeakng-loader 0.2.4 MIT
  (a wrapper; the espeak-ng library it carries is GPL-3.0), phonemizer GPL-3.0, onnxruntime MIT. GPL only binds
  someone who passes the software on; the owner runs it privately, so that's fine as long as the installer never
  includes these files.

## P0: reliable
- [x] Visual check failed on the burned courtyard (found while testing the picture checker; a quick preview skips
      the check, so it hid there): buildings sat 1.5 cm under the ground at their centre, so on rolling ground the
      floor lay flush with the terrain in places; rubble chunks crossed with near-parallel faces. Fixed at the
      cause: things outdoors sit 5 cm below the lowest ground under their whole footprint; rubble chunks are
      sharp-edged and no two touching chunks face the same way. The check passes again (0 errors).
- [x] "Refusing to encode: visual check failed" after a quick preview: preview skipped the check and the encoder
      read a stale failing report from an earlier storyboard/check run. Previews are no longer gated by the check;
      a real failure lists the exact shot, frames and problem.
- [x] The owner's site overloaded (Gemini 503): the director retries with back-off before giving up.
- [x] A plan from the local 4B model failed the visual check with 25 errors. Fixed at the cause in code: a door's
      base lay level with its building's base (shimmer at larger sizes, once the bevel no longer hid it); things
      were spaced by half their width, but turned rectangles reach out to half their diagonal (two big buildings
      overlapped by 2.5 m); a "room" full of buildings becomes a street (people were hidden behind houses).
      Re-check of that plan: 25 errors → 0. The Stage 3 test still passes (0 errors).
- [ ] Final render → MP4 end to end on the PC (needs the owner's test).
- [x] Frame safety: a frame counts only when it's written to the end (PNG signature + IEND: a crash or power cut
      mid-write leaves a cut-short file that used to be kept). The renderer drops cut-short frames when it resumes
      and makes them again; make.ts checks every frame after rendering and repairs once on its own; the encoder
      refuses a video with a missing or damaged frame and names the frames. Damage found after the effects step
      no longer re-renders the whole video: only the bad frames and the frames the effects changed.
      Resume consistency: blink timing, idle sway and walk direction came from Python's hash(), which changes
      every run, so a resumed render could mix two takes; now a stable hash (crc32).
      Tested: unit test of the frame checker (missing, cut short, empty); a crash at frame 42 resumed with 41 frames
      kept; 3 damaged frames after effects (cut short, cut short, deleted) → "REPAIR 3", 9 frames made again (the 3
      plus the 6 the effects step had changed), untouched frames byte-identical, 0 bad frames, MP4 made.

- [x] Show the words (owner, 2026-12-03, on the Great Fire test: visuals unrelated to the story, random whooshes,
      random shake, a talking mouth on top of the drawn one): rules in code, `src/lib/show-words.ts`, run by the
      director on every plan and by 03-check as errors (docs/03 "Show the words"). On that plan: 17 fixes, 0 left.
      The talking mouth now replaces the drawn one while the character speaks.

## P1: local AI
- [x] Ollama connection manager (Settings → Local AI): this computer / my PC by IP, online state and version,
      installed models, active model, fallback to this computer's model when the PC is off (checked every 10 s),
      Download with progress (`/api/pull`), what's in memory and how much is on the graphics card (`/api/ps`),
      Unload now, Speed test. LAN guide: `OLLAMA_HOST=0.0.0.0:11434`, a firewall rule for the Private profile and the
      Mac's address only, Cancel the Windows "allow" popup, never port forwarding or tunnels; plus
      `OLLAMA_FLASH_ATTENTION=1` and `OLLAMA_KV_CACHE_TYPE=q8_0` so qwen3:8b stays on the 8 GB card.
      Tested: the panel and every button with a mocked api; the endpoints' answers against the real Ollama 0.40.19.
- [x] Model roles: creative `qwen3:8b`, vision `gemma3:4b` (settings, passed to every pipeline step as
      WRITER_MODEL / VISION_MODEL / OLLAMA_HOST). Models on this computer are unloaded (`keep_alive: 0`) before every
      render; a PC across the network keeps its models. Context sized to each pass (4K minimum, just big enough),
      the director's answer budget about 2.2× what the pass usually writes, `num_predict` capped to match.
- [x] Planning local-first: "Also plan scripts with my site" is off by default (Settings → Your site); the site's
      busy error offers "Plan with my local AI" first. Tested 2026-12-02: a 55-word Great Fire script planned fully
      offline by gemma3:4b on the Mac (imagine 6K context, design and redesign 16K, critic 4K; real prompts 0.7K–8.2K
      tokens): 3 places, 3 characters, 10 shots, passed in 600 s. On the PC qwen3:8b should be several times faster.
- [x] Idea Lab (`src/stages/00-lab.ts`, the Idea Lab page): 10 distinct ideas per list with hook, beginning/middle/
      end, characters with their look, place(s), 3 key visual moments, and for history/facts the real event it's
      based on. A separate critic scores hook, visual, fun, originality, clarity, buildable, simple (0-10); code
      weights them to 100, drops unsafe ideas, repeats and near-duplicates, tops up to 10, and lowers "buildable"
      for what the studio can't show yet (animals, vehicles, ships, space). Category (history, scary, funny,
      facts), tone, creativity (familiar/fresh/wild), length (30/45/60 s), theme. Favourite, edit, delete, a new
      idea in one slot, every list kept (history), favourites across lists. The narration is written per idea
      (a 4B model asked for 10 scripts at once cut each to ~30 words), then "Make this video" → director →
      storyboard.
- [x] Picture checker (`src/stages/04-look.ts`): after every storyboard, gemma3:4b looks at each still: what it sees,
      0-10 for "does it show the words", yes/no questions (people, dark, blocked, head cut off, right place). Code
      decides the problems and cross-checks them with the description (a 4B model ticks boxes inconsistently), and
      ignores known false alarms (night scenes are dark, over-the-shoulder shots have a shoulder in front; since
      2026-12-15 also an extreme close-up, `intent: "eyes"`, whose face fills the frame and runs off its edges, and a
      shot where someone is seen only as a shadow, `shadow`: the model is told what the shot means to show, and
      "blocked" / "cut off" don't count there; its first run on The Uninvited Guest flagged exactly those two). Advice,
      never a gate. Storyboard tab: per-shot notes, "Put its suggestions in the notes" → Redesign. One model at a
      time: the writer is unloaded before the vision model loads (and back). Tested on the Stage 3 storyboard
      (12 stills, ~20 s each on the Mac): it caught "By dawn, the library was ash" showing an intact building.

## P2: visual production
- [~] Character modelling pass (proportions, hair attachment, fabric materials, seams/pockets/buttons, shoes). Done
      2026-12-04: woven cloth with sheen and twill, stitched seams and hems, round rimmed buttons, stitched pockets,
      lapel edges, creases at elbows, knees and waist; real 3D shoes on the foot bones (trainers, polished shoes,
      boots by outfit); hair strands; each leg's clothing in its own frame (a dress painted one leg red). Not yet:
      proportions (the owner's rigs as they are).
- [x] Every kit piece real (2026-12-04): the remaining 91 old kinds (rooms' fittings, outdoor things, landmarks), the
      town's buildings outside towns, mountains as terrain; rooms grow to hold their plan; sweep of all 354 piece-era
      combinations clean; the check's inside test votes three rays (exact far from the origin).
- [~] Faces: everyone awake blinks now (before: only the old kid characters), every 2-5 s with an occasional
      double blink; when a character's feeling changes between shots the old face holds a quarter second and turns
      on camera (a reaction instead of a cut to a new face). Mouths that move come with voices per character
      (characters don't speak yet; a moving mouth under narration would look wrong).
- [x] Acting engine: per-character temperament → idle style, gestures, weight shifts, anticipation/settle (2026-12-04:
      nine temperaments from the story's own fields, stances, weight shifts, look-at with listeners' nods, beat
      gestures, damped-spring moves with wind-up and the temperament's overshoot; `acting.py`).
- [x] Realistic architecture (owner, 2026-12-03: the era buildings "still look so plain … like mobile games: take
      out the roblox aspect when making the locations and buildings, just use roblox avatars"; reference pictures of a
      villa, a brownstone café street, a classical facade): `src/blender/arch.py` builds at real scale (a floor 3.4 m,
      a door 2.3 m next to a 1.8 m avatar), walls with real openings, windows set 14 cm back with frames, glazing
      bars, blinds and a dim room behind see-through glass, stone sills, lintels and arches with keystones, moulded
      cornices with brackets, string courses, columns and pilasters, balconies with turned balusters, stoops with iron
      railings, door lamps, shop fronts with the name on the band and awnings; materials with texture, relief, grime
      rising from the ground and dirt in the corners; sun and sky light. Wired in (checked 2026-12-08): every street
      building the town builder makes (`town.shop/house/terrace`) and the kit's building kinds are made with arch.py;
      the old plain blocks remain only as the fallback on a computer without the photo textures (Setup installs them).
      Photo textures and skies (owner approved the download, 2026-12-03): 13 CC0 textures (brick, sandstone, stone,
      plaster, concrete, clay tiles, slate, cobbles, paving, weathered wood) with colour, roughness, normal and AO
      maps at their true size, and 4 CC0 sky photographs (day, dawn, dusk, night) whose sun lights the scene, turned
      so it falls on the fronts. All from Poly Haven (every asset CC0), listed in config/polyhaven.json, downloaded by
      `npm run assets` or the app's Setup into cache/polyhaven (185 MB, a license.json per asset), never in the
      installer.
      Plants (owner: "improve them first"): ivy climbing walls from the ground (vines that wander, branch and keep
      off windows), shrubs, clipped hedges, potted plants and broadleaf trees with uneven crowns, all built from
      thousands of real leaf shapes with their own shade of green, lit through, around a dark leafy core so no
      sky shows through. Night: a lit window keeps its glass and frame, the room behind glows warm and uneven and its
      lamp spills light out; street and door lamps light the pavement; a starry night sky. Columns and balusters
      in smooth stone (a wall-block texture streaked on round things).
      A real town (`src/blender/town.py`, owner's notes on the showcase): streets with lanes, kerbs, sidewalks and
      crossings, trees in grated pits, era lamps; shops, houses with front gardens, terraces and flats with the windows
      each really has; downtown and residential districts; corners with two fronts; ground under everything. Two more
      CC0 textures (asphalt, soil, 33 MB) for roads and tree pits. Closed in on every side (owner: "the ends of the
      streets you can see the void"): a ring of end and back streets with T-junctions and buildings across every
      street end, blocks built all round, outer rows, a skyline and hills; far buildings merged, trees shared as
      instances (build 275 s → 20 s). Real-looking trees (owner approved the download, 2026-12-03): a trunk
      flaring at the root, round limbs, thin branches to ~34 leaf clusters through an oval crown; leaves are cards
      cut out of a photographed leaf (ambientCG Leaf001, CC0) and trunks wear plane-tree bark (Poly Haven
      bark_platanus, CC0), 29 MB kept, fetched by `npm run assets` / Setup with a license.json each. Poly Haven's
      tree models were 0.3-17 M polygons each, too heavy for ~130 street trees. In the videos (2026-12-03): every
      "street" in a scene plan is the whole town (builder.py `_town`), turned so the high street runs along y, the
      stage on it 3 m short of a T-junction; across the junction, facing down the street, the story's own building
      (its hero or centre-back building: a town shop with its name on the sign, a house, a terrace; a church or a
      tower from the kit on a plot the town leaves empty); the plan's other buildings are the town's rows. Things
      stand on the real road and sidewalks (heights from the town's ground, its trees and lamps claimed), crowds
      walk the cross street, the sky is the photographed one, the camera sees 1800 units (places 4000 apart), and
      the check trusts pairs inside the town. Great Fire test: check passes; a full frame takes ~10 s here.
      Hands hold what they hold (owner, 2026-12-03, twice: "the hands never touch the object", then "I want the
      hands to make physical contact"): for two-handed things the hands come together and the thing is centred
      between them, fitted per body (the blocky body's rigid arms too) on the real surfaces, not boxes; arms locked
      on it through the shot; a `grip` check on real surfaces in the holder's frame. Installer 0.9.21.
      Open places made real (2026-12-03, land.py): photographed ground (6 more CC0 textures, 78 MB, owner approved),
      a real river or lake, woods with undergrowth, hills rising to the horizon, grass tufts, the photographed sky;
      places get the features their names say; the kit's tree, pine, bush, rock, boulder, bridge and boat are real
      when the photos are installed.
      Rooms made real (2026-12-03, rooms.py + furniture.py): 8 more CC0 photo textures (worn floorboards, herringbone
      parquet, stone flags, marble tiles, two woods, leather, cloth; owner approved); a real shell (photo floor,
      walls with real windows and daylight, skirting, cornice, beams, wood panelling) and 28 kinds of furniture in
      their era, same sizes and seats as the kit's. Sweep and set check: 0 problems. Found on the way and fixed:
      side-wall things faced into the wall and big furniture stood through the walls (now inside, facing in, with
      fallback spots and rooms deep enough for a bed); nothing stands in front of a low wall thing or tall in front
      of a window; the land's own trees claim their ground (a plan rock grew into one); the check is exact 4000 units
      out (it misread window frames as shimmering). Archives storyboard and Great Fire check pass. Installer 0.9.24.
- [~] Places (owner, 2026-12-03: custom places made for each story, not ready-made sets): better parts that the
      director puts together for each story. Every place has an era (ancient, medieval, early-modern, industrial,
      war-era, modern; from the plan or the story's year). Buildings in their era's style (timber-framed with jutting
      upper floors and leaded windows, Victorian brick with sash windows and sills, stone and concrete, glass), and
      new kinds: shopfront (goods behind glass, awning, its name on a board), tavern (a hanging sign with its name),
      workshop (open front, oven or forge glowing inside), church (nave, tower, spire), townhouse. "label" paints
      a name on a sign or board ("Farriner's Bakery"), "hero" puts the story's object behind the characters where
      every camera sees it, and code adds each era's clutter to towns and rooms (never to a forest or a field).
      Tested: an era sheet of every kind by day and night, 0 shimmer or overlap problems after fixing what the
      check found (window bars the full size of the glass, beams the width of the wall, see-through window glass).
- [x] World scale audit and interaction points (2026-12-08): every kit piece measured against the avatars' own bodies
      (the legs are half a real person's: a seat whose sitter's feet reach the floor is 0.21 m) and fitted (seats,
      work surfaces, beds, tall things; docs/03 "World scale"); sitters' thighs on the cushion; benches and school
      desks face their table; beds are somewhere to sleep in built rooms. Tested: 139 pieces clean (also turned 90°),
      a built bedroom with a sleeper and a sitter passes the visual check, feet on the floor; the new seated-feet
      check flags an old 0.7 m chair (50 cm). Hand attachment points for held things already existed (props, grip
      check). Not done: doors that open (no such action yet).
- [x] Burned places read as burned (the picture checker caught "By dawn, the library was ash" showing an intact
      building): roofs and cornices burn away, streets and squares turn sooty, plus the charred walls, rubble and
      smoke from before. 2026-12-04: every building gutted as a whole (roof and glass gone, the windows gaping, the
      walls broken off bay by bay at ragged, slanting heights, the breaks capped so the walls show their thickness,
      nothing left floating), the trees bare, the far rows open to the sky; a burned room open to the sky, its walls
      and what hung on them broken, its windows empty; rubble never dropped into a fireplace.
- [x] Continuity guardian across shots (2026-12-04, `src/lib/continuity.ts`, run by stage 05): inside one place, what
      someone holds, sitting or sleeping, the way they move and whether they left carry from shot to shot (the plan
      is never overridden, only its gaps filled); outfits and hair match by construction (one build per character).
      `check.py` warns when two people swap sides of the screen at a cut with nobody moving (the 180-degree rule).
      Tested on every job: 0-3 fixes each (the soldier keeps the crate he carried in; Finn stays seated), a second run
      changes nothing; stage3-test's visual check passed the carried crate (both hands on it).

### Visual storytelling (owner, 2026-12-08: "understandable with the sound off")

Audit and plan: `docs/14-visual-storytelling-audit.md` (the Blackwood Library regression). Built: narration
requirements in show-the-words (`showNamed`: held things, raised high, a book on a lectern with a close look, coming
in through a door from the night, storm and lightning, searching, hearing something behind, a ghost gliding, a
library's aisles, the place's name on screen and on its building, looks from the words), cuts on the words
(`cue`, stage 05), moves `sneak-in`, `glide`, `raise`, `look-back`, the `aisles` zone, doors that lead outside,
weather `storm` (rain, lightning, thunder), the `open-book` object. Tests: `tests/show-words-blackwood.test.ts`,
`tests/timing-cues.test.ts`.

## P3: creator experience
- [~] UI overhaul with themes: the themes are done (2026-12-04, Settings → Look: Premium Glass, Dark Studio, Minimal
      (light), Cinematic; colours only, remembered before the first paint; tested in the built app with the mocked
      api, no errors). 2026-12-07: Dashboard (home: now, needs you, ready to watch, the local AI), Story Editor (every
      shot: type, place, who, faces, actions, poses, held things, direction, effects; add, copy, move, remove),
      Cast (Character Studio: body, skin, face, hair, beard, hat, clothes and colours; a locker of saved characters
      with a note on who they are to the others), Places (Environment Studio: kind, size, era, time, weather, mood,
      state, ground, surroundings, effects, the things in it; saved places as presets), Render Center (one Blender
      at a time, a queue that starts by itself, pauses after a Stop, history with times). Edits save through stage
      07 (`07-edit`: the same validation as a planned story; the voice stays when the words do). Tested in the built
      app with the mocked api, and 07-edit on real stories. 2026-12-07 (later): Timeline (every shot with its still,
      beats, voice waveforms, words, sounds, ambience and title cards on one ruler beside the video; the playhead
      follows it; drag the cut between two shots of a beat: a `weight` per shot, saved through 07-edit, then stage 05
      times them again, the beat keeping the voice's length) and Director view (what the director imagined per beat
      and why, the critic's scores and fix, what each shot shows, what the words-on-screen rules would still change;
      "re-plan this beat": `01-direct --beat`). The director now keeps its vision and critic notes in
      `jobs/<id>/director.json`. Tested: weights move a cut (2.6+2.6 s became 3.5+1.7 s, the video still 33.2 s),
      every page in the real app and the mocked one.
- [x] The live view always shows who is working (which model, where), when it was last heard from, and a plain warning
      after two quiet minutes. 0.9.28 broke it: the status sent to the window carried the running process, which can't
      be sent, so a started plan never showed ("make this video doesn't work", owner 2026-12-08). An AI step during a
      render now shares the card (Ollama fits what it can) instead of running on the processor (an hour a plan).
- [x] The director's plans pass again (owner 2026-12-08, "make this video doesn't work"): a fix-up rule that keeps
      reporting a change it already made fails every plan. The fire rule did, for any room on fire with something
      burnable in it ("the words say fire: the bakery burns", every time); it now reports only what it changes, and every
      saved story is tested: applying the rules once leaves nothing to fix.
- [x] Cancel everything (owner 2026-12-07): story writing, directing and re-planning, the Idea Lab, model downloads,
      Setup's installs and the voice install all have a Cancel (renders already had Stop; the Render Center can clear
      its queue). The process and whatever it started end (Windows: the whole tree).
- [x] Idea Lab on the owner's site (owner 2026-12-07, opt-in per run: "Written by: this computer / my site") and any
      number of ideas (1-20, at most 10 per answer, more rounds for more). The site path is the director's own
      (`src/lib/site.ts`); tested against a stand-in for the site: ideas, the separate critic, the narration, a wrong
      key stops at once with the site's reason.
- [x] Setup no longer asks to reinstall Ollama and the model on every launch (owner 2026-12-07): Ollama counts as
      installed when its program is on disk (it may only be asleep after the PC starts: the app wakes it, never
      reinstalls it), the model when its files are in Ollama's model folder or the server lists it.
- [x] Shot-level editing (2026-12-04): a note on one storyboard shot changes only that shot ("Change just this
      shot": `01-direct --shot`, merged back into the story as it was), and the final render remakes only the frames
      of shots that changed (`shots-signature.json`); the app no longer wipes the frames before a render.
- [x] Smart Scene Repair (2026-12-07, `src/lib/repair.ts`, stage 06, `npm run repair -- <job>`, Check tab and
      storyboard button): a failed visual check changes only the failing shots in the plan, the way a director fixes
      a shot on set (closer, from above, someone stands still or steps out of frame, the camera elsewhere), one idea
      per shot per round, each checked against the plan's own rules first; then checks again, three rounds at most,
      then a new storyboard. What the plan can't fix (the set itself, motion blur at a cut) is named, never hidden;
      the check is never changed. Tested on made-up problems of every kind (4 rounds, every plan valid).
- [x] Local narrator voice (Kokoro-82M through kokoro-onnx, in Blender's Python like Vosk): the default engine
      (`config/channel.json` voice_engine: local | cadence; Settings → Narrator voice). 8 voices (American and
      British), samples made locally. Setup installs it (~150 MB packages into cache/pydeps-voice, 354 MB model into
      cache/kokoro); never inside the installer (GPL parts). Tested on the Mac: 5 lines (18 s of speech) in 11 s on
      the CPU, Vosk word timings, then make.ts voice + timing passed with no Cadence key.
- [~] Talking characters: the director may give a beat one short spoken line ("says": 3-10 words, someone on
      screen; at most `character_lines` per video: history 5, scary 4, facts 3 (2026-12-08, with mouth shapes), funny 0: its style is
      narrator-only). The voice step casts each character a Kokoro voice from their look (man, woman, kid, older,
      villain; never the narrator's, never two the same; `voice` on a character overrides), speaks the line after
      that beat's narration, and the renderer opens the speaker's mouth with the loudness of their own line, frame
      by frame (a dark open mouth drawn in the head material under each face's own mouth; closed = the face as
      drawn). Captions keep a character's words apart from the narration's and put them in quote marks.
      2026-12-08: mouth shapes per sound (`src/blender/visemes.py`): each spoken word's letters become shapes over the
      time Vosk says it took (open "a", wide with teeth "e"/"i", round "o", small and round "oo"/"w", shut "m b p",
      teeth on the lip "f v", "th"), the line's loudness says how far it opens, a frame ahead of the sound, smoothed.
      Tested: casting and voices on the Great Fire test (baker am_echo, mayor bm_lewis), timing 23.7 s.
- [x] Automatic sound design (ambience built; actions 2026-12-04: footsteps, thuds, rustles, paper, a creak, placed by
      the render), thumbnails (2026-12-04: thumbnail.png beside every video).

## P4: optimisation and QA
- [x] Hardware monitor (2026-12-04, sidebar): processor, memory, graphics card and video memory every 2.5 s, and
      what is on the card (Blender's job, the AI models loaded here); nvidia-smi on the PC, ioreg/vm_stat on a Mac,
      nothing installed. Scheduling: models on this computer are unloaded before a render; a render waits for an AI
      step already on this card; an AI step started during a render shares the card (Ollama fits what's free; the
      processor-only mode made a plan take an hour and was removed 2026-12-08). Tested in
      the real app on the Mac (self-test prints the readings).
- [~] Render presets (2026-12-04): Settings → Render quality, `--quality`: Standard (Eevee, as before), High (Eevee 48
      samples: 70 s a frame against Standard's 23 s at half size on the Mac), Maximum (Cycles on the graphics card,
      OptiX/CUDA/Metal, denoised, one Blender; the first run on a computer compiles the card's code first, about 10
      minutes on the Mac). Standard and High tested; Maximum still to be timed on the PC.
- [~] Speed (owner: "around 20 mins per video"), 2026-12-14 → 15 (docs/14, "Measured again on a five-town video"):
      24 fps; build 7.5 → 5.7 min and check about 10 → 6.9 min on a five-town video, the same scene and the same
      report; one Blender renders (two were slower on the 8 GB card); the shadow pool fits a town's lights. The
      render itself is the card's drawing: 66 min for that video's 1442 frames at Fast. 20 minutes needs the owner's
      choice of what to give up (handoff item 1).
- [ ] The five test projects end to end; offline test; Mac-to-PC test.

## Already built before the brief (2026-11-30 → 12-02)
Scene plans built from scratch (docs/11), the three-pass director with critic, film shots, 25 story actions, fire/
smoke/snow/rain/ash, crowds, held props, burned/ruined places, place cards, ambience, storyboard with notes, quick
preview, beards fitted to mouths, human-scale objects.
