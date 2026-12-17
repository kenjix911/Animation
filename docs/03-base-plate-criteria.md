# Base-plate criteria

Every video must pass these. Presets change settings; the base plate stays fixed.
The tag after each rule says where it's enforced:
`[script]` stage 03, `[timeline]` stages 05/07, `[human]` review page.

## Format
- [ ] 1080×1920, 24 fps (owner, 2026-12-14: no more than 24; older jobs keep the rate they were timed at). `[timeline]`
- [ ] Important content inside the safe zone: nothing key in the bottom 20% or the right
      12% (YouTube's title and buttons). `[timeline]`
- [ ] Last frame loops cleanly back to the first (cut to black, flash, or matching shot). `[script]`

## Hook (first 1.5 s)
- [ ] A character's face or the premise text is on screen at 0.0 s (a teasing hook: its event, see below). `[timeline]`
- [ ] The first line or title states the strange rule, problem or question. `[script]`
- [ ] No establishing shot, logo or intro before the hook. `[script]`
- [ ] The hook shows its event (owner, 2026-12-10: "Imagine a fire that changed London forever" opened on a man's face
      in a house; "why not show the fire burning in a deserted city?"). A hook that teases what's coming ("Imagine...",
      "What if...", "Did you know...", a question, "...forever", "...in history") opens on a preview of the story's big
      moment: its place as it will look then (on fire, in ruins, in a storm), from above, then closer. The hook is its
      own beat (never merged into the next sentence). The preview is a flash-forward: the show-the-words rules skip it,
      so the bakery still stands whole until the words light it. A hook that just starts the story keeps its first shot.
      Directed stories only (`src/lib/hook.ts`, check: `03-check` checkDirected). `[script]`

## Spoken lines (owner, 2026-12-10: the baker said "The fire will change everything" right after the narrator)
- [ ] A character's line never repeats the narration of its beat or the beats beside it: not the same three words,
      and not mostly the same content words in other order ("The oven is still burning." after "left his oven
      burning"). `[script]`
- [ ] A character lives in the moment: no talk of the future or of history ("will change everything", "forever",
      "one day", "history"). `[script]`
- [ ] A character never names what the narration only says later (a name or a year). `[script]`
- The director drops a line that breaks one of these (`src/lib/lines.ts`); the check reports any that remain
  (directed stories; the writer's own dialogue isn't checked yet).

## Script (the kid-story recipe, `docs/07-kids-story-psychology.md` §9)
- [ ] Someone the hero loves is at stake (sibling, parent, best friend, pet). `[script]`
- [ ] The kid solves it: a secret test, ability, clue or courage. Adults never solve it for them. `[script]`
- [ ] Tension → release at least twice (a scare followed by a laugh or a small win). `[script]`
- [ ] The kid wins; the ending is a wink or small cliffhanger, never hopeless. `[script]`
- [ ] Named main character and at least one other named character. `[script]`
- [ ] Comedy moments (owner, 2026-11-29): where a joke lands, a comedy sound (boing, bonk,
      record-scratch, slide-whistle, rimshot, crickets, ding, cartoon-zip) and a comedy effect
      (zoom-punch, impact-burst, freeze-frame, speed-lines) on the same shot, with a face in it.
      Scary: at least 1 (the comic beat after the first scare); funny: at least 2. The writer adds
      them if the model forgets. `[script]`
- [ ] One storyteller narrates in the third person (names, he/she/they; never "I", "my", "we"); the
      characters don't speak. One narrator voice from the owner's Cadence Studio site (`config/channel.json`
      `voice_api`; a video may pick its own). Owner's choice 2026-11-29. `[script]`
- [ ] A planted detail with a setup beat and a later payoff beat. `[script]`
- [ ] Ending flips the opening or lands a punchline. `[script]`
- [ ] Ends with something viewers can comment on. `[script]`
- [ ] Facts preset: every fact has a source URL, checked before use. `[script]` + `[human]`
- [ ] Premise, place + cast not repeated within the last 20 videos. `[script]`

## Camera and pacing
- [ ] A new shot or clear camera move at least every 3 s (preset may tighten). `[timeline]`
- [ ] Default shot is the wide "player camera" above head height with 2+ characters;
      close-ups are for reactions only (≤ 25% of shots). `[script]`
- [ ] Every key prop the narration mentions gets an insert shot. `[script]`
- [ ] Faces readable in every shot, including night and scary scenes. `[human]` (stills)
- [ ] The extra angles timing adds (coverage) keep people acting (owner, 2026-12-10: "the camera movements are always
      the same"): what goes on for a while goes on (carrying, searching, arguing...), a quick reaction leads into what
      follows it (a flinch into cowering), and someone who looks scared, angry or sad shows it. A walk or run stays in
      its first cut. `[timeline]` (`05-timing` actingAfter)
- [ ] An added angle is never the kind of the shot just before it, and no kind is used more than twice in five shots
      in a row (shot and reverse shot over the shoulders excepted). `[timeline]` (`05-timing` varied)
- [ ] No silent swaps: a shot set in a place that isn't planned, or a shot kind that doesn't exist, uses the nearest
      planned one only when the name is clearly it (said in the fixes); otherwise it's a problem the director must
      fix, never quietly the first place. A beat with no shots is a problem too. `[script]` (`01-direct` build)
- [ ] Each picture the words describe gets its own shot (up to 5 a beat, about one for every 5 words), and a shot
      starts on its own words (the plan's "words" become the shot's cue). `[script]`

## Characters
- [ ] Each character has an archetype, one strong colour and one recognisable item. `[script]`
- [ ] Face changes at each emotional beat. `[script]`
- [ ] No semi-transparent parts. `[timeline]`
- [ ] Characters are built from `assets/rigs/` + `assets/faces/roblox/` as custom avatars; no Roblox logos, no other creators' characters. `[human]`
- [x] **Clothes look like cloth** (owner, 2026-12-04, the character pass; the Roblox avatar look kept). Woven fabric with
      a soft sheen and a fine twill, the dye a little uneven; stitched side and shoulder seams, hems at the sleeves,
      the shirt and the trouser legs; round buttons with a rim down a placket; a stitched pocket with its flap; the
      lapels' edges on an open jacket; soft creases at the elbows, the knees and the waist. Painted on the body, so
      nothing pokes out when it bends. Each leg's paint is measured in its own frame (one rig stores the right leg
      turned: a dress once painted one leg red). `src/blender/avatar.py`
- [x] **Real shoes on the feet**: a sole, an upper round the foot, a rounded toe cap; trainers with white soles and
      laces for children, polished leather with a heel for a suit or a dress, leather boots to mid-shin for a uniform,
      armour or a helmet. On the foot bone, so they walk, kneel and sit with it, and the check counts them as feet.
- [x] Hair shows its strands: darker between the locks, lighter where light catches.
- [x] **Every character acts like who they are** (the acting engine, owner 2026-12-04; `src/blender/acting.py`). A
      temperament from what the story already says (face style, hat, outfit, kind, preset): a lively child, a nervous
      child in a scary story, a proud king, a disciplined soldier, a menacing villain, a weary old man, a grumpy one, a
      robot. It shows in their stance (hands behind the back, wringing hands, arms crossed, a stoop, at attention), in
      their weight shifting from one leg to the other, in their head going to whoever the shot is about (and a
      listener's small nods), in their gestures on the stressed words, and in how every move lands: a small wind-up,
      then a spring with the temperament's own overshoot (none for the old, the robot or a knee meeting the floor).
- [x] **No fists pulled up to the chest** (owner, 2026-12-17: "she puts her hands to her chest and it has that
      whooshing sound effect... a recurring issue"). `hands-on-hips` drew both forearms up in front of the chest on
      these avatars (it never reached the hips), with a rustle 0.12 s into every shot that had it, and the local
      director kept giving it to anyone just standing. It is gone: from the vocabulary (so the director can't pick it),
      the acting engine, the gesture sounds and every rule that named it. A plan made before that names it is refused
      with the reason (`REMOVED`, `src/lib/story.ts`) and planned again; `tests/removed-moves.test.ts` keeps it out.
      Someone standing with nothing to do keeps their own stance (a nervous child: hands together at the waist,
      wringing), held from the shot's first frame, with no sound.

## Captions and text
- [ ] Narrated: synced to the voice word by word, bold sans-serif with outline or shadow. `[timeline]`
- [ ] Captions never cover the face they're about: on close-ups and push-ins they sit below the face,
      and stay lower-middle on wide shots; never in the bottom 20% or right 12%. `[timeline]` (compose.py)
- [ ] Captions are centred left to right (owner, 2026-11-30: "moved a little to the right"); long lines get a smaller
      font so they still end before the right 12%. `[timeline]` (compose.py)
- [ ] Caption style (docs/10, owner's study 2026-11-30): 1-4 words at a time; the connecting words small and
      white on top, the key word(s) below in big UPPERCASE colour (yellow, green, cyan, pink, orange cycling), black
      outline and drop shadow, about 65-70% down the frame, a quick pop-in. `src/blender/compose.py`
- [ ] The final video shows the frames' colours untouched: the compose step uses the Standard view transform (the
      frames are graded once, in render.py). Grading twice washed every earlier video out. `src/blender/compose.py`
- [ ] Wordless skit: a fixed "POV:" or "When..." title at the top. `[script]`
- [ ] Names written on objects where it helps (e.g. "KING" on the lion). `[script]`

## Audio
- [ ] No speech gap longer than 1.0 s, except a dramatic pause of up to 2.5 s that a sound effect fills. `[timeline]`
- [ ] Video length comes from the voice (measured from the narration audio), never from estimates. `[timeline]`
- [ ] Voice clear above music; music ducked under speech. `[timeline]`
- [ ] Every music and SFX file has a license entry. `[timeline]`
- [x] **What's seen is heard** (owner 2026-12-04): footsteps as each foot lands (soft on grass and earth, hard on
      stone, wood and roads; louder running, barely there sneaking), a thud when a knee or a body meets the floor,
      paper when someone reads or writes, a chair creaking as someone sits. No rustle for a gesture (owner,
      2026-12-17: it was the whoosh on every wave, point, shrug and crossed arms; "remove the rustle from the other
      gestures too"): only what touches something is heard. The render writes
      when (`action-sfx.json`), the encoder mixes them quietly under the narration. Original sounds made by
      `src/audio/generate.ts`, each with its license file.
- [x] **A thumbnail with every video** (`thumbnail.png` beside `video.mp4`): a strong moment (the first close-up
      reaction, after the face has turned), no captions, the title big in outlined letters; never the word "Roblox".
- [ ] The picture has its sound (owner, 2026-12-02): fire crackles, wind blows in the snow, rain falls, crowds murmur
      or panic, footsteps under walking; quietly under the narration, never louder than it. `[timeline]` (05-timing, compose.py)
- [ ] Sound effects only where something happens on screen, and well under a narration (owner, 2026-11-30: the
      stomp "plays no role... extremely loud and unneeded"): 0.3 under a voice, 0.55 in skits without one. Each preset
      lists its sounds and actions (`sfx_allowed`, `actions_allowed`): history has no stomping and no cartoon sounds.
      `[script]` `story.ts` (compose.py)

## Kid-safe (full list: `safety_gate` in `config/scoring.json`)
- [ ] No profanity, drug, sexual or graphic-violence references, including in music. `[script]` + `[human]`
- [ ] Scary stays spooky, not disturbing: fantasy threats only, no gore, no realistic harm. `[script]` + `[human]`
- [ ] No parent or caregiver hurting, abandoning or permanently replacing a child. `[script]`
- [ ] No adult horror characters, harm songs, or well-known kids' characters. `[script]`

## Visual QA (mandatory, `[visual]` = `src/blender/check.py`)

- [ ] Leg actions (stomp, cheer, fall-shrink) only for a standing character, never while sitting or
      sleeping in bed (feet and hands went through the blanket, 2026-11-29). `[script]` in
      `src/lib/story.ts`; the writer auto-repairs it to a flinch.

The check stays exact far from the origin (places sit 4000 units apart, where coordinates are half a millimetre
apart): its steps along a ray grow with the distance, and three skew rays vote on whether a point is inside a thing
(one ray grazing an edge read window frames set in their walls as shimmering, 2026-12-03).

Runs on every frame pair of every shot before a full render. Any error stops the render, and
`src/encode.ts` refuses to make a video without a passing `visual-check.json`. The review page
lists warnings; `approve` refuses a job whose check did not pass.

- [ ] No hand, foot or head visibly passes through anything (blankets, beds, walls, props).
      Resting bodies may sink into soft covers (blanket, mattress, pillow) only with the torso,
      legs and arms; shoes may touch the floor and rug but not sink below it. `[visual]`
- [ ] Characters never pass through each other. `[visual]`
- [ ] Solid things stay solid (owner, 2026-11-29: "items glitching inside each other cannot happen"):
      no piece of furniture, decoration or prop passes into another (only parts of one modelled thing
      may interlock; fixtures may sit into walls, feet of furniture 2 mm into the floor), props rest
      on the surface under them instead of sinking into it (`render.py` `rest_on_set`), and a prop
      never passes into a character (a held phone may touch its hand only). `[visual]` `solid`
- [ ] No shimmering: two surfaces never lie on top of each other facing the same way (z-fighting),
      even inside one object (frame corners, trim against panels). `[visual]` `flicker`
- [x] Hands hold what they hold (owner, 2026-12-03: "the hands never touch the object. They're usually floating
      around them … it makes it look like it's magically floating and they're not actually holding the object").
      Then: "the hands still have a pretty big gap. I want the hands to make physical contact with the object.
      Obviously not clipping too bad but touching at least." A thing held in both hands (a ledger, a book, papers,
      a map, a crate) is gripped by both, the way a person holds it: the hands come forward and together and the
      thing sits between them, fitted for each body when it's handed over (`props.py`; the blocky body's rigid
      arms included), and the arms stay on it whatever else the body does until a throw lets go of it or it slips
      into a coat. A thing held in one hand rides in the right hand. Measured on the real surfaces (never boxes,
      which hide gaps on turned arms), in the holder's own frame: each holding hand touches the thing (a gap of
      1 cm at most) and, held in both hands, presses in no more than 3.5 cm (a hand closes round what it holds
      alone: a letter pinched in the fist, a torch through it). `[visual]` `grip`
- [ ] A body part cut off by a wall or furniture counts as passing through it, even when the part
      itself is hidden behind the surface (the cut line shows). `[visual]`
- [ ] The focus character's face is visible (not blocked by a blanket, bed or another
      character) in every shot about them; the camera moves up until it is. `[visual]`
- [ ] The focus character's face is not in YouTube's button area (bottom 20%, right 12%). `[visual]` (warning)
- [ ] The camera never sees past the set (no empty background) and is never inside geometry. `[visual]`
- [x] Nothing passes right in front of the lens during a shot (the Blackwood video, 2026-12-08: a tracking camera
      slid past a shelf and the picture went black for a third of a second). Every sampled frame, not only a shot's
      ends and middle; the characters themselves and effects don't count. Repair moves the camera, to a kind of shot
      the shots beside it don't use (three wide shots in a row cut like a jump cut). `[visual]`
      (`src/blender/check.py`)
- [ ] No frame smears two shots together: motion blur looks forward only and everything holds still on a
      shot's last frame; the camera never whips more than 8 degrees between two frames of a shot. `[visual]`
- [ ] Owner feedback "the shoes are passing through the sheets" (2026-11-28) is what started
      this list. New "looks wrong" notes become a rule here and a test in `check.py`.

## Places (owner, 2026-11-30: "if it wants it happening in a canyon, the software should build a canyon")

Scripts from the owner's site get a scene plan built from scratch: see `docs/11-scene-plans.md` (its rules apply too).

- [ ] Clothes never break (owner, 2026-11-30: "no odd clothing errors"): detail is painted on the body; nothing stiff
      rides on the thighs or crosses the face; robe hems hide while sitting; hair stops under hats. Every new costume
      piece is checked on the costume test sheet, standing and seated, front and three-quarter view.
- [ ] Walking never glitches: paths stay clear of other characters and of objects, feet don't slide (the step follows
      the distance), and every kit object passes the glitch test straight and turned at two angles (kit sweep).
- [ ] The picture shows the words (owner, 2026-11-30: "I need scenes that are showing whatever is happening in
      the story"): a separate critic scores every beat for *shows the words* and *cinematic* before anything is
      built; any beat under 7 / 6 is redesigned once with its notes. Places full of the people the words imply; the
      camera always has a reason (docs/11 film language). `[script]` `01-direct.ts`
- [ ] Real places are full of life (owner, 2026-11-30: "It's never going to be just 3 people unless you're in a
      room"): streets, squares, battles, markets and halls get extras doing something that fits; the critic marks a
      busy place shown empty down. Extras keep clear of the stage, the camera's view of the characters and every
      object. In a room they stand where the tall frame sees them, behind the characters at the sides of the
      picture: a vertical wide shot sees about 2.3 m either side of the stage (5 m ten metres behind it), and the
      funny hall's dignitaries, 9-15 m out to the sides, were in no shot at all. Outdoors, people walking or running
      cross the street only as far as the widest view of the stage sees, and come in again at the other edge (along
      the whole 120 m street each one was on screen a second in twelve: "People panic" in the burning street showed
      Samuel standing alone). Every extra is whole: head, hat and shoes on the body (copies of an extra lost theirs to
      a Blender 5 change, and the fleeing crowd ran headless with their heads in the air beside them; check.py
      `detached`). `[script]` + `[visual]` (crowd.py)
- [ ] Events are seen, not told: fire, smoke, ash, snow and rain are real effects (docs/11 Stage 3); effects are
      light, never solid, and never hide a face. Thrown things never fly at the camera. `[visual]`
- [ ] Things people use stay human scale (owner, 2026-11-30: "the tables are bigger than the characters
      themselves"): furniture and props 0.9-1.1x, custom objects 0.8-1.25x; only scenery (trees, rocks, buildings,
      statues, columns...) may be resized, 0.5-3x. `[script]` `kit.clamp_size`
- [ ] Beards and mustaches never cover the mouth (owner, 2026-11-30: "they basically had no mouth"): the mouth of
      every face a character makes is found in the face picture; the beard leaves a gap around it and the mustache
      has one shape per face, always just above the mouth being shown and below the eyes. `[visual]` (wardrobe.py,
      checked on the beard sheet in all expressions)

- [ ] Each story has one `setting` (a place in `assets/vocabulary.json`); every shot uses it. The idea generator
      gives each idea a setting and spreads them over all places; the writer keeps it, or picks the place that
      fits. `[script]` `src/lib/story.ts`
- [ ] The words match the place: a story may not mention a thing from another place (`place_words`: a bed in the
      canyon) or a thing no place has (`not_in_world`). The writer rewrites the narration. `[script]` `01-write.ts`
- [ ] Only the bedroom has beds: elsewhere nobody sits or sleeps and no one has the sleeping face (the writer
      repairs it, the renderer agrees). `[script]`
- [ ] Every place is built fresh for each video from its seed (own colours and layout), and every layout must pass
      the solid and shimmer checks: scattered things claim their ground (`outdoor.Spots`), stand on the real
      terrain height, and keep out of the stage and the camera area in front of it. `[visual]`
- [ ] Outdoor places are lit by a sun from behind the camera, high enough that walls never shade the stage, plus a
      soft sky light on the shaded side. Haze lives in a box, never on the world: a world volume swallows all
      sunlight and sky light in EEVEE (the canyon came out dark, 2026-11-30). Enclosed places (a cave) keep the
      camera inside (`ROOM.y_max`).

## Show the words (owner, 2026-12-03, after the Great Fire test: "what was happening visually had no correlation with the story", "a random whoosh sound", "the intro shaking is completely random", "the talking … looks like a random object on the face")

Rules in code (`src/lib/show-words.ts`): the director repairs every plan with them (`fixStory`), and the story
check (`src/stages/03-check.ts`) fails a directed story that still breaks one (`problems`). They apply whatever model
planned the video.

- [x] **What the words name is on screen.** Fire, flames or burning: the place burns (effects fire, smoke, embers,
      a building alight; "spread", "house to house": every building there). Night: the place at night. Ash, ruins,
      burned down: the place shown burned or ruined (a copy "after" when it was seen intact earlier). A river, a
      forest, snow, rain or fog: the land or the weather has it.
- [x] **People do what the words say.** Ran, fled, rushed: they run in a wide shot of that beat. Carried, grabbed:
      someone carries a sack or a crate.
- [x] **Understandable with the sound off** (owner, 2026-12-08, the Blackwood test, docs/14). What the words name
      is shown, not just told: a thing in someone's hands ("holding his brass lantern") is in their hands, held up
      when the words say high; a book in the place ("a blank book") stands open on a lectern and gets a close look;
      "sneaks through the oak doors" is a door opening and them creeping in through it (from the night outside when
      it's night or a storm); a storm has rain and lightning; "searches" looks around; "hears a whisper behind him"
      freezes and looks back, scared; a ghost "glides" toward whoever is there, out of the depth of the place; a
      library has rows of shelves with aisles; the place's name ("Blackwood Library") is on screen and on its
      building; who someone is follows the words about them (a twelve-year-old is a kid, "the ancient ghost
      librarian" an old ghost in a robe, never a superhero's body). The shots of a beat follow its words: whoever the
      words name first is shown first ("But Pip, a mischievous sprite, added a lot of nutmeg!" showed Barnaby with
      the pudding, and Pip only as the words moved on to Barnaby). A shot that shows a later part of a beat starts
      on its words (a cue: the cut lands as "Master Corvus" is said), and each piece of a beat between two such
      cuts has shots enough for its own time, an angle added where one would run over the limit (the funny video's
      "A miniature Roman chariot model tumbled down." was one 2.8 s shot before the cut to Pip; `src/stages/05-timing.ts`,
      `tests/timing-pieces.test.ts`). Added angles never go back to the angle of two shots ago: wide, close, wide,
      close reads as one picture flickering (the facts video's first 15 s were a boy at a bakery cut that way six
      times). The third angle is the place, with them small in it; shot and reverse shot over the shoulders keep
      their back-and-forth (`tests/timing-angles.test.ts`). Small, but in the picture: outdoors that view centres
      on them and drifts only a little (it drifted 14 m past a fixed point, and three views of the burning street
      lost Thomas or Samuel off the edge); indoors the view from a front corner turns just enough to have them in
      it (three views of the hall missed the King or Pip). `[visual]` check.py `framing`.
      Someone walking across a shot on their own is a tracking shot: the camera travels beside them, on the
      camera's side of the stage. A still wide shot sees about 2 m either side of them in the tall frame, so the
      walk was an empty street with a boy crossing it in a second (the facts video's first frame, its hook).
      From the Blackwood storyboards: a place someone sneaks into, or that the words call empty, has nobody in it
      but the characters (four extras dressed like Pip made him impossible to find); a library is stone with rows of
      book-filled shelves facing the camera and a walkway down the middle (side-on shelves showed wooden ends); a
      held lantern glows and lights the face (a closed box hid it); a ghost's glide is a wide shot, out of the
      walkway; a beat that opens on the empty room before someone comes in shows the door, shut, first.
      `[script]` (`src/lib/show-words.ts`, `tests/show-words-blackwood.test.ts`)
- [x] A strong feeling holds on the face: someone scared, shocked, worried or angry doesn't blink (the blink is one
      picture, closed eyes and a calm smile: the terrified Pip flashed a grin every few seconds). Whoever a ghost
      glides toward stays scared while it's beside them. `[visual]` (`src/blender/render.py`)
- [x] A child looks like a child: the boy and girl bodies are made 0.85 of a grown-up's height (their rigs are exactly
      as tall as the man's: "twelve-year-old Pip" read as an adult beside the ghost). A child's feet may hang from a
      chair. `[visual]` (`src/blender/costume.py`)
- [x] Everyone wears their own colours: a plan whose colours are nearly all greys wasn't coloured (the local model
      wrote #444444 for coats, hats, hair and shelves): characters get colours of their own, a ghost a pale robe, the
      set its materials' colours. No two characters share a main colour. `[script]` (`src/lib/dress.ts`,
      `tests/dress.test.ts`)
- [x] An over-the-shoulder keeps the shoulder at the edge: the camera 3 head-heights behind and 2 aside (the
      ghost's face was half behind Pip's head). `[visual]` (`src/blender/render.py`)
- [x] A place isn't burned before the words burn it: whole until the beat that says ash, ruins or "burned", a burned
      copy from there; never burned when the words never burn it. `[script]` (`src/lib/show-words.ts`,
      `tests/burned-too-early.test.ts`)
- [x] Someone who sneaks creeps: a run in a beat whose words say sneak (and nothing about running) becomes a creep.
      A child's hair isn't white unless the words say so. A background group named for what a character is (a
      "ghost" when the only ghost is Master Corvus) is that character again: gone, unless the words speak of several.
      `[script]` (`src/lib/show-words.ts`, `tests/show-words-blackwood.test.ts` on the second local plan)
- [x] Fire only where the words make one: a place whose beats never say fire, smoke or sparks has no flames, smoke or
      embers and nothing burning (the model set the library on fire: blobs of flame on the ceiling, sparks in every
      shot). Narration is only what a narrator says: never a model's own tokens (`<start_of_image>` in a Lab
      script), markdown emphasis (`*a lot*`), empty or lone quote marks, or a bare length note (the funny Lab script
      ended in “ ” 45 seconds. ” ” 45 seconds. ..., and the first funny video's voice read "45 seconds" five times,
      which no sound-off review can catch). The Lab and the director clean a script as they read it; validation
      fails a story whose narration still has any. `[script]` (`src/lib/story.ts` `cleanScript`, `narrationJunk`;
      `src/stages/00-lab.ts`, `src/stages/01-direct.ts`, `src/lib/show-words.ts`)
- [x] Fire starts where the words start it. A hook that tells what's coming ("Imagine a baker... who started the
      biggest fire in history") isn't a fire now; a spark alone isn't one yet, but in a story with a fire a spark that
      lands is ("A sudden gust of wind carries a spark. It lands on a pile of dry straw!" showed no fire at all). A
      place seen whole before the words light it, in an earlier beat or earlier in the same beat, burns from the
      sentence that lights it, as a copy of it (`<place>-fire`), the cut to it on those words; the plan's own fire
      on that place before then is taken out. The cut to the fire is a planned shot even when timing had added it
      as an angle, so timing that redoes its angles keeps it (re-timing the facts story dropped it once). A cut
      lands on words that are said: a cue skips a model token left in the narration (`<start_of_image>` made the
      cue "start of"), and "He's" is one word in it, as the voice says it (cues were "he s", never found, and the
      cut fell back to sharing the beat's time). `[script]` (`src/lib/show-words.ts`, `tests/show-words-facts.test.ts`)
- [x] A fire kept where it belongs is no fire in the place, and a line about what will come is none yet (the true
      Great Fire plan, 2026-12-09: "left his oven burning overnight" and Thomas's line "The fire will change
      everything" each set the bakery ablaze from the first shot, before "The fire started in his bakery"). An oven,
      stove, candle, fireplace, lamp or lantern burning or lit isn't a fire; "will" or "going to" with change, be,
      start, burn, spread or destroy isn't one yet (the name Will is still a name). `[script]`
      (`src/lib/show-words.ts`, `tests/show-words-true-fire.test.ts`)
- [x] The words put it in a place the story has: a shot is there. "The fire started in his bakery on Pudding Lane"
      was shown on the street outside, so the bakery never caught. "In", "inside" or "into" and a word of exactly
      one place's name ("bakery" for the Pudding Lane bakery; "in September" is no place; "London" could be three):
      when none of that beat's planned shots is there (or at its burning or after copy), the one nearest that
      sentence moves there. `[script]` (`src/lib/show-words.ts` `placeNamed`)
- [x] A place stands in the story's time unless its words leave it: "New buildings were made of brick and stone"
      was planned in a modern city, in a story set in 1666 (London was rebuilt in brick in the 1670s). A place whose
      era is later than the story's year goes back to the story's era, unless the words shown there say "today",
      "now", "years later", "still stands" or a later year of that era. `[script]` (`src/lib/show-words.ts`)
- [x] Whoever the words give a feeling (realizes, gasps, panics, worries, a mistake, angry, proud) gets the beat's
      close-up nearest those words, with that face: the one named nearest before the feeling word, not in a
      possessive ("Thomas realizes the terrible mistake" was two close-ups of Samuel, whom that beat never names).
      A beat with no close-up of its own gets one of them, cut in on those words. Someone is named by the role the
      words gave them too: "Pip, a mischievous sprite" makes "The silly sprite proved ... delightfully silly" Pip's
      (the funny video ended on Barnaby, smiling, for that line). Only planned shots count: an
      angle timing added is redone on every timing, and a face given to one is lost (it lost Thomas's shocked
      face). `[script]` (`src/lib/show-words.ts`, `tests/show-words-facts.test.ts`)
- [x] Whoever the words name is on screen in that beat (the funny plan never showed Pip, its prankster), grinning
      when the words say they giggle or laugh, in a shot placed where the words name them (not at the beat's end:
      Pip's giggle first played 14 s after it was said). A possessive doesn't name anyone: "the King's table" puts no king and
      no "King's Guards" on screen; someone the words call a role is it ("Thomas is a baker": no second baker).
      `[script]` (`src/lib/show-words.ts`)
- [x] A funny video's jokes land: when the funny preset's two comedy moments are missing, the beats with the most
      joke words (sneezes, explosions, tumbles, pranks, giggles) get a comedy sound and a comedy effect together on a
      face (an explosion: bonk and impact burst; a fall: slide whistle and speed lines; a prank: record scratch and
      freeze frame). Four sounds at most in the video, the jokes' kept. On planned shots, never on an angle timing
      added (re-timing the funny story took both jokes with those angles), on the face nearest the joke's own
      words (the tumble's slide whistle came two sentences late, at "It was all a prank!"). A joke that happens to
      someone on screen comes first, on their face: "A miniature Roman chariot model tumbled down" is a thing falling,
      and its speed lines on Barnaby looking around read, sound off, as Barnaby falling; "Pip ... simply giggled"
      gets the record scratch and freeze frame (the sound-off review, 2026-12-09). `[script]` (`src/lib/show-words.ts`,
      `tests/show-words-funny.test.ts`)
- [x] Whoever the words say gives an order gives it on screen (the `order` gesture, in a shot that shows them):
      "The King's guard orders it taken away" had the guard standing and grinning beside the others. Only the
      one named right before the verb ("Thomas follows the King's orders" gives none). `[script]`
      (`src/lib/show-words.ts`, `tests/show-words-facts.test.ts`)
- [x] What the words put in hands is held: a pudding, cake or pie (a new kit prop, `pudding`, on a plate in both
      hands), a bucket of water (`bucket`, by its handle: "He grabs buckets of water" left his hands empty); taking or using a thing counts ("using a new oil lamp", "confiscates the lamp"). Reading needs something
      to read (no "reading" a sack): someone who reads or writes holds what the words name, and with nothing
      named they don't read (Barnaby and the king "read" in close-ups, hands up around nothing). What the words destroy, eat, drop, throw or give away leaves the hands after that
      beat, in the continuity guardian too ("the pudding exploded": Barnaby carried it on in the next beat). The
      wind, water or smoke carrying a spark isn't a person carrying. A grown-up the
      words give a beard has it, in the words' colour ("a magnificent red beard": long, red). `[script]`
      (`src/lib/show-words.ts`, `src/lib/continuity.ts`, `src/blender/props.py`, `assets/kit.json`)
- [x] Eating, sneezing, bursting, mess and baking are shown, not only said (the funny video's King "took a bite",
      "let out a HUGE sneeze", "the pudding exploded" and "Dignitaries were covered in red!" while he looked around,
      smug, empty-handed, in a clean hall; the facts baker "baked" with nothing in his hands). Whoever the words name
      before the verb ("He ..." is the last one named): a bite (`eat`: the food lifted to the mouth by its own grip,
      the head chomping into it, happy); a sneeze (`sneeze`: tips back, then snaps forward with the eyes shut at
      0.75 s, shocked after it, the cut on its words); what bursts (`splat`, a new effect: the held pudding or bread
      bursts at the sneeze, drops fly in arcs and splat flat on the floor inside the walls, the 2D starburst and a
      splat sound at that moment, and everyone in that shot and the extras of that place are covered from then on);
      "Dignitaries were covered" gets a view of the whole place after the burst, on those words; "Pip, covered in
      nutmeg and strawberry" covers Pip (a shot's `covered`: jam, mud, flour, slime or soot, from the words; it stays
      for the rest of the video; never over a face). What burst is gone from the hands after it, in the continuity
      guardian too. Baking ("baked bread", "making gingerbread") puts a baker's tray of loaves (`bread`) in their
      hands. `[script]` (`src/lib/show-words.ts`, `src/lib/continuity.ts`, `tests/show-words-funny.test.ts`) `[build]`
      (`src/blender/acting.py`, `src/blender/props.py`, `src/blender/render.py`, `src/blender/post.py`)
- [x] Pouring and sprinkling are shown (the funny video's "But Pip, a mischievous sprite, added a lot of nutmeg!", the
      prank the story turns on, was Pip grinning with empty hands). Words that pour, sprinkle, add, tip or shake out
      something give whoever the clause names before the verb (a sprite too) the `pour` action and what it comes
      from: a `shaker` for salt, pepper, nutmeg and spices, a `bottle` for a potion, oil or sauce, a `bucket` for water.
      The arm goes out at chest height, the hand turns so the thing tips over (top down, forward and in toward the
      middle, measured on the rig), and a shaker shakes. It's in their hands in each of their shots of that beat with
      free hands; never over something already held. Nobody pours for "The ground shook as water flooded the
      street" or "Tom shook his head". `[script]` (`src/lib/show-words.ts`, `tests/show-words-funny.test.ts`)
      `[build]` (`src/blender/acting.py`, `src/blender/props.py`)
      Seen in the remade video (2026-12-09), it still didn't read: the life-size shaker hid inside Pip's fist, and
      "added a lot of nutmeg!" fell on the next angle, Pip standing still. The shaker is bigger than life now (like
      the bucket), standing out of the fist both ways; once it's tipped, spice falls from its holes straight down; and
      a pour carries on across a cut: the next angle keeps it, still tipped, the spice falling from the cut (a walk
      still belongs to the first cut). `[build]` (`props.sprinkle`, `acting.CARRY_ON`, `src/stages/05-timing.ts`,
      `tests/timing-angles.test.ts`)
- [x] A place looks like what it is (the true Great Fire video, 2026-12-09, sound off: Thomas's bakery was three
      rows of bookshelves under a chandelier, its stove where no shot saw it, so "left his oven burning overnight" was
      a man in a library). A bakery has its oven's fire on the back wall (a hearth with a real fire), a counter, sacks
      of flour and a table of loaves (the plan's own table, when it has one: a second found no room); no bookshelves unless the words say books; a stove goes against a side wall, and
      nothing stands in front of the oven. `[script]` (`src/lib/show-words.ts` `placeLooks`)
- [x] An oven the words name ("left his oven burning", "A pie oven caught fire") gets a close look in that beat: a
      detail shot of the place's oven, in the copy of the room the beat is in (whole, or on fire). A detail shot in a
      copy of a place (on fire, the morning after) finds the original's objects, since the copy is built with them.
      `[script]` (`src/lib/show-words.ts`, `src/lib/story.ts`)
- [x] Fire that spreads leaves the room: "spread to nearby houses" puts that part of the beat in the story's street
      (when it has one), burning, and nobody there smiles (the video kept it inside: a smiling neighbour by the
      bookshelves). Nobody is calm in any place on fire: a blank or happy face there becomes worried (neighbours
      stood blank-faced while "The Great Fire of London raged for days"). A comedy keeps its own faces. `[script]`
- [x] Words about buildings ("New buildings were made of brick and stone", "the city was rebuilt") are shown in a
      street of them, not on open land with a few buildings far off (the video showed a grassy field). `[script]`
- [x] Firefighters carry buckets, never a bag. `[script]`
- [x] A street's shop signs belong to its era: an old street (ancient, medieval, early-modern) has an apothecary, a
      chandler, a smithy, an inn; never a "Post Office", a "Pharmacy" or "Toys" (one stood on the corner of 1666
      London). `[build]` (`src/blender/arch.py` `shop_names`, `src/blender/town.py`, `src/blender/outdoor_props.py`)
- [x] Homes the words say were destroyed ("destroying thousands of homes") in a burning place are shown gutted from
      those words on: the beat's last shot there moves to a burned copy (ash, smoke, broken buildings), cued on the
      words, nobody calm in it (the true facts video showed a firefighter's close-up on them). `[direct]`
      (`src/lib/show-words.ts` DESTROYED)
- [x] The close look at an oven comes on its own words, from the comma before them ("..., a baker, left his oven"
      comes on "left his"); oven words that open a beat ("A pie oven caught fire...") open it with the close look; a cut to
      the street for "spread to nearby houses" comes on "spread to", not on the beat's last word. `[direct]`
- [x] A room with a counter (a shop, a kitchen, a bakery) gets no bookshelf from the set dressing: a bookshop's plan
      names its own (the bakery's were taken out of the plan and the dressing put one back). `[build]`
      (`src/blender/builder.py` `dress_kinds`)
- [x] A story with two streets builds both whole: Blender numbers the second town's objects ("_building.001"), and
      every test for a town's buildings, plots, trees and lamps ignores the numbering (the second street of the facts
      video found none of its buildings: a sign stood inside one, and it could never have burned). `[build]`
      (`src/blender/builder.py` `_bare`)
- [x] A saved object is a thing, designed from at least two different shapes, never a character or a piece of one.
      The Blackwood plan's ghost had been saved as four objects (master-corvus, robes, beard, eyes: one grey shape
      three times over each), the director offered them to every story, and "saved:master-corvus" stood in the 1666
      bakery. Such objects are no longer saved or offered, and a plan that has one loses it; the four stay in the
      owner's library file, where the app can delete them. `[script]` (`src/lib/library.ts`, `src/lib/show-words.ts`)
- [x] A shocked face reads as shocked: raised brows and an open "O" (`zomg` for kids and women, `shocked` for men);
      the old kid/woman face was wide eyes over a big open grin, which read as excited. `[build]`
      (`assets/face-styles.json`)
- [x] Two people keep their sides of the screen at every cut: everyone takes their place in the cast's order,
      whatever order a shot lists them in (a two-shot used the cast's order, other shots the shot's own: the facts
      video's two "swap sides" warnings). `[visual]` (`src/blender/render.py` `stage`)
- [x] A true story is written from the record, not from its pitch, and checked before it's made (the facts idea had
      a "twelve-year-old Thomas", an oil lamp and a guard who stopped the Great Fire, all invented, while the prompt
      already said "every fact must be true"; written again from that pitch, the inventions survived two rewrites).
      First a fact sheet: the real people by name and what they did, dates, numbers, surprising true details, written
      three times apart; a fact stays only when another sheet states it too, with the same numbers (a slip rarely
      comes back the same way: "King Charles II was in Oxford" came once; he was in London, fighting it), nothing the
      safety gate bans (its "six deaths" put "died" in every narration), and then a separate checker reads it. The
      narration uses only those facts (the pitch gives only its title and hook). Then the checker judges every claim
      of the narration; what's false or made up is rewritten from the facts or taken out (twice at most), and what it
      still can't vouch for is listed on the idea in the Lab, in orange; "every fact checked" still says a local
      model checked it. A small local model still slips now and then ("the streets were wooden": the houses were): the
      owner reads it before making it. `[script]` (`src/stages/00-lab.ts`, `src/lib/facts.ts`,
      `tests/facts-agree.test.ts`, the Lab card in the app)
- [x] Clothes are worn in layers whatever the plan's order: a jacket, uniform or robe covers a t-shirt or shirt (the
      facts plan listed each man's jacket before one shared orange t-shirt; the t-shirts won, and Thomas, Samuel and
      the King's Guards all wore orange). Dressing apart compares the colour that shows, and two strong colours a
      few degrees of hue apart are the same colour on screen (Barnaby's brown #8B4513 and Pip's orange #FF4500 both
      read orange in the hall's warm light); a new colour isn't anyone else's in the cast, and what they wore in the
      old colour changes with it (`tests/dress.test.ts`). A crowd doesn't wear the
      cast's colours, and one or two "extras" named for a cast member (a Thomas and a Samuel among the fleeing crowd)
      are taken out: that's the character, already there. `[script]` (`src/blender/costume.py`, `src/lib/dress.ts`,
      `src/lib/show-words.ts`)
- [x] A street on fire burns its own buildings: the town's three buildings in view nearest the stage (the facts
      plan's London "on fire" showed one smoke column behind the houses, then a burning stall was all of it). A
      burning building's flames come out of its doors and windows all along its front, at a person's height (3 to 6
      flames, one with smoke and a glow on the street): flames at 30-80% of a 52 m front stood 15-40 m up, above every
      street shot, and "Flames erupt" showed a calm street. `[build]` (`src/blender/builder.py`)
- [x] A close-up keeps its near frame clear, not only the eyes and mouth: under a third of 15 rays may hit something
      before three quarters of the way to the face, or the camera rises (a table top filled the bottom half of the
      ghost's close-up). `[visual]` (`src/blender/render.py` `_frame_clear`)
- [x] The director keeps the better of its two plans: fewer rule problems, then the critic's higher total (the
      redesign had scored lower and was kept). `[script]` (`src/stages/01-direct.ts`)
- [x] **Nothing from the wrong era.** A story set before 1900 (its words or its place card's year) has no modern
      things: no water cooler, car, TV, hydrant or traffic light.
- [x] **A prop in someone's hands has a reason.** The words name it, the action uses it (carry, throw, read, write,
      hide), it lights the dark (torch, lantern, candle at night), or it's their job (a soldier's sword or shield).
      Otherwise their hands are free.
- [x] **A sound effect only with what makes it on screen.** A whoosh only with fast movement (running, throwing,
      walking out); a deep boom only on a reveal or an impact in the words. At most one per beat, four per video.
- [x] **Camera shake only for an impact in the words** (an explosion, a crash, a collapse, cannon, thunder…). No
      comedy effects (zoom punch, speed lines, freeze frame, starburst) outside the funny preset.
- [x] **One mouth on a face.** While a character speaks, their drawn mouth is painted over and one moving mouth
      takes its place (closed between words, open with the voice); never a second mouth drawn on top.

## Realistic places (owner, 2026-12-03, on the showcase renders: "the canopy … just floating", "the balconies rails only are at the front", "the pillars … don't go all the way up / down", "the map isn't filled in so you can see void")

Built by `src/blender/arch.py`. Checked on every new part with the showcase renders (day and night) and the
visual check's shimmer and overlap test (`check.solid_issues`).

- [x] **Nothing floats.** Every part is held by what would hold it in real life: an awning is fixed to the wall on a
      batten with iron arms to its front edge and fabric cheeks closing its sides; a column runs from what it stands on
      (the ground, or a pedestal that does) up to what it carries (a band, an entablature, a cornice).
- [x] **Safe to stand on.** A balcony has railings on every open side (front and both sides back to the wall); a stoop
      has railings on both sides.
- [x] **No void.** A place is surrounded: the far side of a street, the rows behind, gardens and trees, hills on the
      horizon, and ground under the whole world. Never an empty plane meeting the sky, never a hole at the edge.
- [x] **Buildings work, streets are a city** (owner, 2026-12-03: "most of the buildings lack any type of real
      functionality … there isn't any doors … no space in between like an actual city"). Every building, even in the
      background, has a way in on its street: a framed front door up a step with a lamp, or a shop with a lit window,
      an awning and its trade on a sign. A street has narrow alleys between some buildings and a cross street every
      few blocks.
- [x] **Real streets, real geography** (owner, 2026-12-03: "the trees are just floating and aren't sitting in a
      planter or designated dirt patch … there's no streets at all … a ton of windows, all the same size … use real
      life geography and home/city examples"). `src/blender/town.py`, in real measurements: two 3.3 m lanes, 15 cm
      stone kerbs, 3 m sidewalks (5 m on the high street, where trees stand clear of the shops' awnings), zebra
      crossings at corners, blocks about 80 m with cross streets; painted lines only
      on modern asphalt (stone setts or cobbles before about 1900). Street trees stand in 1.2 m soil pits with iron
      grates, lamp posts about every 25 m. Buildings are real types with the windows that type has: a shop's big
      display window and door with two or three windows on each floor above; a house's big living-room window and
      front door, two windows upstairs, a front garden with a path and a hedge, a gap to the next house; a terrace's
      door and one window, two above; flats with windows in pairs and a few balconies; a corner building with
      windows on both streets. Fronts have a base course, bands, corner stones or pilasters, a cornice, a drainpipe.
- [x] **Real scale.** A floor is about 3.4 m and a door 2.3 m next to an avatar of 1.8 m (5 units); no toy-sized
      buildings, no toy bevels.
- [x] **A closed neighbourhood** (owner, 2026-12-03: "the ends of the streets you can see the void. There needs to be
      other buildings at the end to make it feel like a real neighborhood and fully enclose the location"). No street
      runs off into nothing: every street ends at a T-junction with another street, with buildings across it facing
      straight down the street. `town.town()` is a ring of streets (end streets and back streets) round the main
      street and its side streets; every block is built on all four sides with back gardens or yards in the middle;
      outside the ring more buildings face in, taller ones behind make the skyline, and hills close the horizon. From
      above, no street is open to the edge. Far rows are simpler buildings (still with doors and shops) merged into
      one object each, and street trees are a few shapes shared as instances, so the whole town builds in about 20 s.
- [x] **Trees clear what's beside them.** Street trees are pruned the way city trees are: once the town stands, each
      one looks toward its buildings at every height its leaves span and narrows its canopy to clear walls, and also
      everything that juts out of them (awnings, balconies, porch roofs; each building records how far, at what
      heights), grows taller so its leaves start above the awnings when it must, or is left out when nothing fits.
      Grates are set into the paving, trunks rise out of the soil, and no tree stands within 6 m of a corner.
      A tree looks grown, not modelled: limbs and branches you can see, leaf clusters with sky between them (never
      a ball of leaves), photographed leaves and bark.
      Checked with `check.solid_issues` on an unmerged town (`town.MERGE = False`): nothing between two different
      things passes into the other.

## Real open places (owner, 2026-12-03: rivers and open places up to the town's realism, after the Great Fire's River Thames came out as a flat field with a water cooler on it)

Built by `src/blender/land.py` when the photographed ground is installed.

- [x] **The ground is photographed and belongs where it lies.** Grass in the fields (a meadow green, never a
      repeating tile: a second, larger sample and broad light and shade over it), mud on the banks, pebbles where the
      water laps, forest floor under the trees, bare rock only in the mountains. Photos follow each slope (box
      projection): no streaks on hills. Grass tufts in front of the camera, where the ground is seen close.
- [x] **No void, no edge.** The land rolls away from the stage and keeps rising to its edge, so its own crest is
      the horizon, with clumps of trees along it. The sky is the photographed one.
- [x] **A river is a real one.** About 25 m across, behind the stage with room on the near bank; sloping banks,
      reeds, trees along the far bank, water that reflects. A lake's far shore is well out, its hills beyond. A
      riverside in a town (the Thames) has a stone quay, a paved quayside and the town's buildings across the water.
- [x] **A place is what its name says.** A place called a river, lake, forest or mountain gets one even when the
      plan forgot to list it.
- [x] **Outdoor things are real too.** Trees (photographed leaves and bark), conifers, bushes, weathered rocks, a
      stone arch bridge (arches clear of the water, ramps to the banks, crossing to one side so the camera sees it),
      a wooden rowing boat sitting a third into the water. Soft things (grass, reeds) are named `fx_`: feet stand in
      them.
- [x] **Everyday props are real** (owner, 2026-12-03, after the places: the old blocky crates, barrels, carts and
      lamps; `src/blender/street_props.py`). Same footprints and seats as the kit's; real construction: a crate of
      planks with gaps and proud corner battens under a set-in lid, a barrel of bowed staves with iron hoops, a sack,
      a rounded straw bale with twine, a cart on spoked wheels, a market stall with a striped awning and goods, a
      stone well with a roof and a bucket, a slatted bench on iron ends, a lamp and a hanging sign of the place's era,
      a bin, a pillar box, a hydrant, a bus shelter. Every part's origin sits in its middle (the kit grows parts a
      little round their origins to keep faces apart), and no two parts of one prop share a face (the kit sweep).

## Every kit piece is real (owner, 2026-12-04: "start 1, 2 and 3")

All 139 kinds of the kit are built real when the photos are installed: `furniture.py` (rooms' furniture),
`fittings.py` (kitchens, bathrooms, churches, schools, offices, shops, wall pieces), `outdoor_props.py` (gardens,
parks, streets, camps, history, ruins, parties, and the landmarks: church, tower, castle wall, pyramid, ship, rocket),
`street_props.py`, `land.py` (plants, rocks, bridge, boat). Houses, shops, taverns and workshops outside a town are the
town's own buildings standing alone; a mountain in an open place is the land's own mountains.

- [x] **Each in its era** (a cast-iron range or a steel cooker, a roll-top bath on claw feet or a panelled one, a
      1940s saloon or a modern car, iron spear-top railings or a steel tube rail), same sizes and seats as before.
- [x] **No shimmer, no overlaps**: the sweep of every piece in three eras (354 combinations) finds none. What the
      sweep taught: parts meet by sinking into each other, never face to face; a sign, a screen or a clock face stands
      2.5 cm proud of what it's on (the kit grows every part a little, and a closer one ends up inside); glass is one
      closed piece, not panes meeting at corners; things lying at random (rubble) are one mesh; a big building is
      merged into one object, as the town's are.
- [x] **Indoor stone takes its colour**: a dark stone photo indoors is lifted to average the plan's colour (the great
      hall's walls were nearly black).
- [x] A bridge landing among the buildings across a river: they make way for it.
- [x] **Burned means gutted** (owner 2026-12-04): a burned town's buildings lose their roofs and glass (the windows
      gape), their walls break off bay by bay at ragged, slanting heights (capped: the broken top shows the wall's
      thickness), every part of a building cut by the same breaks so no balcony or sign is left floating; the trees
      stand bare; everything charred. A burned room is open to the sky, its walls and what hung on them broken, its
      windows empty; its rubble never lands in the fireplace. A ruined place breaks the same way without the char.

## Real rooms (owner, 2026-12-03: "start on the realistic rooms", after the streets and open places)

Built by `src/blender/rooms.py` (the shell) and `src/blender/furniture.py` (what's in it) when the room photos are
installed. Same sizes, names, feet and seats as before, so plans, placing and sitting are unchanged.

- [x] **A room is built like one.** A photographed floor that fits the plan and the era (worn floorboards, herringbone
      parquet in a grand room, stone flags, marble tiles in a kitchen), plaster, stone or brick walls, a skirting
      board, a plaster cornice, timber beams in an old house (never into the head room over the stage), wood
      panelling below a chair rail where the walls are "wood" after the medieval eras (a barn's planks only before).
- [x] **Real windows, real daylight.** Two windows in the back wall out toward the corners and one in each side wall
      toward the front: openings through the wall, frames, glazing bars (small panes in an old house, arched in a
      medieval one), a sill, a sky with far treetops beyond and daylight coming in (no glare patch on a polished
      floor). None in a cellar, a vault, a cell, a lift or a cave. Nothing hangs over a window (a painting or a clock
      goes to a side wall instead) and furniture stands in front of one only when there's nowhere else.
- [x] **Furniture is real and of its era.** Turned legs, aprons and stretchers (square tapered legs in a modern
      room); chairs with spindle, splat or panel backs; soft cushions on sofas and armchairs (leather club chairs in a
      Victorian to 1940s room); a bed made up with a duvet, a turned-down sheet and pillows; carcass, plinth, top and
      panelled doors or drawers with brass pulls; a bookcase of books each its own size and colour, some leaning,
      some piled; a shop's shelves of labelled goods; a fireplace with a mantel, a sooty fireback, a grate, logs and a
      fire; candles, lamps and a chandelier that light the room; a painted landscape in a mitred gilt frame; a clock
      with its hours; a rug with a border and fringe; a house plant with real leaves; a waste-paper basket (not a
      street bin) indoors. Materials are photographed (wood, fine wood, leather, cloth) or made to look real (brass,
      iron, marble, glaze, wax), never grimed like a street.
- [x] **Everything stands inside the room, facing into it** (found on the real rooms, 2026-12-03: a bed and a desk
      placed beyond the walls, clocks and bookcases on a side wall facing into it). A thing's turned footprint stays
      inside the walls and clear of the stage; what won't fit beside the stage goes with its back to a side wall or
      behind the stage along the back wall (a room is made deep enough for a bed there), never forward into the
      camera's ground. Nothing stands in front of what hangs low on a wall (a banner, a door, a fireplace), and only
      low furniture (a bed, a sofa, a desk) under a window. A room that can't hold everything its plan lists is built
      again a step bigger (up to three steps, with a note), never with a thing left out or put through a wall; only
      the era's extra clutter may be left out. A small room has one window in its back wall.
- [x] **No shimmer, no overlaps** (`furniture.py` sweep of every piece in three eras, and the set check on whole
      rooms): no two faces of one piece lie on each other; moulding and panelling runs stop short of the corners and
      the side runs sit a few millimetres off the back ones.

## Continuity (overhaul P3, 2026-12-04: "continuity guardian across shots: outfits, props, hair, positions")

A scene is the shots in a row at one place. Inside a scene, what the viewer saw in the last shot is still true in
the next one, the way a script supervisor keeps a film's shots matching. The plan is never overridden: the guardian
only fills what a shot left unsaid (`src/lib/continuity.ts`, run by stage 05 before the shots are timed, so extra
angles inherit it; each fix is logged as `CONTINUITY ...`).

- Outfits, hair and faces' looks: each character is built once per video, so they match in every shot by construction.
- Held things stay held: someone who held the ledger still holds it in the next shots of the scene, until a throw or
  hide lets go of it, the plan hands them something else, they sleep, or their hands are busy (carry, pray, write).
- Seated stays seated: someone sitting keeps sitting while they only talk, nod, point, read and the like (the
  renderer's legs-free actions); asleep stays asleep while they do nothing and wake to no other face.
- In bed stays in bed (PR 2, 2026-12-15: a scared close-up between two shots of her under the duvet stood her up for a
  moment): someone lying in bed who is lying again in their next shot in that place stays lying in the shots between,
  while they only look around, hold their breath, gasp, flinch, cower or peek. Validation refuses a plan that has them
  up (any other pose) or their hand working a bolt at the door between two shots of them lying in bed in one beat and
  place (`src/lib/story.ts`).
- Gone is gone: someone who walked out or ran away walks back in when they next appear in that scene (not in a
  close-up, where nobody can be seen walking in), instead of popping up where they left from.
- The same move keeps its way across a cut: a run to the left is still to the left in the next shot.
- `[visual]` Two people keep their sides of the screen across a cut in one place (the 180-degree rule) unless one of
  them moves: swapping sides is a warning naming both and the cut (`check.py`, kind `continuity`).

## Shot-level editing (overhaul P3, 2026-12-04)

- A note on exactly one storyboard shot (and none on the whole video) redesigns only that shot: the director gets
  the note with the shot named and the result is merged back so every other shot, place and character is the story
  as it was (`01-direct --revise <job> --notes-file <f> --shot <n>`). The words and the voice never change.
- The final render remakes only the frames of shots that changed (`render.py` writes `shots-signature.json`: one
  signature for what every frame shares, one per shot); anything shared changing (places, cast, timing, quality,
  the renderer's code) still remakes the whole video. The app no longer deletes the frames before a render.

## World scale: fitted to the avatars' bodies (overhaul P2, 2026-12-08)

Measured on the rigs (1.82 m tall): knee 0.37 m, hip 0.74 m, standing elbow 1.08 m; seated, the thighs rest 0.16 m
below the hip joint. These legs are half a real person's, so furniture is sized for them, not for real people:

- Seats (chairs, sofas, benches, pews, stools, toilets, thrones, bus stops, seat rows, desks' and picnic tables'
  benches): the seat's top at 0.21 m, where a sitter's feet reach the floor. Before: 0.7 m, feet hanging 0.6 m up.
- Work surfaces at the seated elbow: tables and desks 0.72 m, coffee tables 0.3 m; standing: counters, lab tables and
  tills 0.9 m, sinks 0.85 m, altars 0.95 m, lecterns 1.1 m. Beds' tops 0.32 m, hospital beds 0.45 m, bath rims 0.5 m.
- Tall things to the 1.82 m person: fridges and lockers 1.85 m, vending machines 1.9 m, wardrobes 2.1 m, bookcases
  2.2 m, water coolers 1.3 m, phone booths and doors 2.35 m, lift doors 2.45 m, pianos 1.3 m.
- How (`kit.BODY_FIT`, `kit.fit_body`): below its anchor (seat, surface, top) a thing's tall parts get shorter (the
  legs); thin parts move whole in groups, so the small gaps between parts stay as built (squashed, they shimmer); above
  the anchor everything moves down unchanged. Things simply too big all round are built smaller (`kit.SIZE_FIT`).
- Sitters rest their thighs on the cushion (1 cm over it, measured per avatar: `render.thigh_under`), knees 25 cm past
  the seat's edge so the calves clear it. A seat may face a table (`seat` turn): picnic-table benches and school
  desks seat people facing their table, the school chair's backrest behind them.
- Beds in built places are somewhere to sleep (`Built.lie`, `L.BEDS`): the sleeper lies on the bed's top, head to the
  headboard, turned with the bed. Before, a sleeper in a built room just stood.
- `[visual]` A seated character's feet within 6 cm of what's under them, else a warning naming the gap.

## Pairs and faces (the overnight test projects, 2026-12-08)

- A two-shot or over-the-shoulder pair stands apart by their own widths (arms included), plus room for each one who
  gestures: two blocky men talking passed through each other in every two-shot at the old fixed 1.4 m. `[visual]`
- A pair keeps its sides of the screen through a scene whatever order a shot lists them in (sides follow the cast's
  order): the continuity check caught them swapping at a cut.
- A look the plan left half-filled is completed, never a bald head by accident: a beard colour with no style is a short
  beard (men), no hairstyle is short hair (long for women and girls) in the beard's colour if there is one; "none"
  stays none.
- A one-shot or one-beat edit that comes back unchanged says so ("say what should be different in more detail")
  instead of "changed".
- The format follows the voice's length: a video that fits another of the preset's formats becomes it; one within
  15% of the nearest range is made with a warning; only one far outside every range is refused. The Idea Lab aims
  inside a real format (a scary idea at 45 s is written for 60 s: scary runs 10-30 s or 60-90 s).
- A shot made for people (wide, two-shot, close-up, push-in, low/high angle, tracking, follow, reveal) has people in it:
  whoever the beat's words name, else the lead; two for a two-shot. An extra angle of an empty shot is another view of
  the place, and a close-up with nobody in it is filmed as one, never a stopped render.
- A room's trim (skirting, wainscot, cornice) sinks 1 cm into the floor and ceiling: lying flush on them, the two
  surfaces shimmered (the check stopped a pasted script's room). `[visual]`
- In a town street, what stands "in front of" the buildings across the junction stands past their real fronts (steps,
  bays, awnings measured from the built geometry), not their plot line: a counter and a chair stood 0.9 m inside the
  bakery. The crowds' far-sidewalk lane keeps to the same line. `[visual]`
- A burned set's parts each break a few millimetres lower than the bigger ones: cut by one plane, a room's back and
  side walls left two broken tops lying on each other in the corners (and a window frame on its wall). What hangs on
  a wall never stands above the wall's break. `[visual]`
- A broken wall stays a solid: it is split into one piece per bay and each piece is closed before its own break is
  cut, so every broken top is a flat cap. Cut while the bays still shared their seam, one bay's break took the
  seam's corners out of the next bay's wall: holes above a window, filled by warped faces. A small thing (a clock, a
  picture, a window's frame) breaks whole, under the break of every bay it spans: split between two, a clock's dial
  was cut at two heights. `[visual]`
- Under the photographed sky (a town, open land, a burned room whose roof fell in), what the camera sees of it above
  the horizon is sky, not a hole in the set; below the horizon, seeing past the set is still an error. Before, the
  check only knew the painted dome, and failed every close-up of a gutted room. `[visual]`

## Render time (owner, 2026-12-08: "I need around 20 mins per video")

- Only the lights that make the picture's shadows cast them: in each built place the key light and the sun, and of
  its lamps, candles, street lamps and fires the three that light the stage most. Fill, rim, window and hall lights
  never; effects (flames, sparks, smoke, snow, rain) cast none. Shadows were two thirds of every frame (every light
  cast its own, and the effects were drawn again into each of them every frame). Measured on the Mac, full size,
  a manor with three fires: Standard 4.8 s a frame against 10.1 before (2.1 times faster), the picture the same.
- Render quality Fast: 8 samples, 2.8 s a frame there (3.7 times the old Standard). The speed and time left count every Blender that
  renders (two on a strong PC); counting one doubled the time left.
- A frame draws only the place it shows: every built place and its crowd are left out of the render outside their
  own shots (handoff item 5, 2026-12-09: a town frame took 2.7 s against a room's 1.1, the facts video about 2
  hours at Fast; all its places, two towns and a hall, were posed, lit and drawn in every frame, though no camera
  can see one place from another, 4000 units apart). Not keyed (2026-12-14: 135,000 keys took 18 s of a five-town
  build, and a keyed object is worked out again every frame): a frame change shows that frame's place (`render.
  _follow_places`, for the cameras, the check and stills), and the render draws each run of shots in one place on
  its own; the runs and places are kept in the saved scene, so another Blender rendering from it does the same
  (`load_saved_places`). Measured on this PC (RTX 3060 Ti), Fast, the Great Fire's burning street: 4.56 s a frame with every
  place drawn (2,859 meshes, 12.7 M triangles), 3.42 s with only its own (1,071 meshes, 4.4 M): 1.33 times faster;
  `[build]` (`src/blender/render.py` `hide_other_places`; `tools/profile-render.py` `PROF_SET=allplaces=1` times it
  the old way, `PROF_FROM` a stretch of a story)
- The picture check follows the places too (2026-12-15): every place's own set is checked for pieces inside each
  other and for shimmering surfaces, built as it stands on that place's first shot (where its errors are told), and a
  prop is tested against the set of the place its frame shows. Before, only the set shown when the check started was
  checked, whichever that was: "The Marching Statues of 1760" showed its sunrise stalls' four shimmering posts only
  when the check started in the sunrise plaza, and the lane's market stall's two only when it started in the lane.
  The same scene gives the same report whatever frame the check starts on. `[visual]` (`check.py` `run`,
  `_first_shots`, `_in_place`; `tests/check_helpers_test.py`)
- 24 frames a second, no more (owner, 2026-12-14): a fifth fewer frames than 30 for the same video. A job timed at
  30 before then renders at 30 (render.py takes the rate from the timeline). `[timeline]`
- One Blender renders (2026-12-15): two at once on the PC's 8 GB card each took 5.4 s a town frame against one's 2.5
  (slower together) and filled 7.6 of the 8 GB. With one, the shadow pool is 1 GB: a town's lights need about 2,540
  shadow pages and the default pool holds 2,048, so shadows went missing ("Shadow buffer full"), at the same speed.
  (`RENDER_WORKERS`, `apps/desktop/src/main/main.ts`; `render.render_all`)

## A job always says where it is (owner, 2026-12-08)

- A finished storyboard says so: "Storyboard ready", nothing rendering, the way on (open it, render the video). No
  step shows as running when nothing runs. (A storyboard's last still left "Render frames" running: it looked stuck.)

## Doors that open (owner, 2026-12-08)

- A door in a room is a real doorway: the wall, its skirting and panelling are cut through where the leaf stands, a
  short lit hall stands behind it (an open door shows a hall, never the void), and the leaf with everything on it
  turns on a hinge at its edge. It swings out, into the hall, clear of the room's furniture; the floor in front of it
  is kept clear.
- A room someone walks into or out of has a door: the plan's own, or one the builder adds in the back wall, near the
  middle (a tall vertical frame sees the back wall behind the characters; a side wall is mostly out of the frame). A
  room with a door in its back wall has one window there, not two.
- People who walk in come through the door: it swings open first and they come through it, or on a short shot (or a
  far door) they're already on their way in from it, the door open behind them. People who walk out go to it; it
  opens well before they reach it, and only when they reach it in that shot. An open door stays open.
- `[visual]` The check measures a swinging leaf where it is on every frame (a walker passes where it stood shut).
- In a street, the story's own building (the bakery on Pudding Lane, across the junction behind the stage) has a
  front door that opens (handoff item 7, 2026-12-09: a street's doors were painted on): its leaf is kept apart when
  the town merges each building into one object, turns on a hinge into the building like a real front door, and a
  short hall with a lamp stands behind it. Someone who comes out into the street comes out of it; someone who walks
  off may go in, but never runs away into it, never into it while it burns, and never when the plan sends them off
  to a side. `[build]` (`src/blender/town.py`, `src/blender/builder.py` `_street_door`, `src/blender/render.py`
  `plan_move`)
- A walker's last step settles over 0.3 s from the moment they arrive, wherever on the path they began; the stride
  never goes past a full step (a walk from the bakery's far door ended with Thomas folded in half: its settling was
  timed as if he had walked the whole path). `[build]` (`src/blender/render.py` `plan_move`)
- A burned room stands in burned land: over its broken walls a high shot sees ground to the horizon, not the void
  under a room built in the air. `[visual]`

## Smart scene repair (overhaul P3, 2026-12-07)

- A failed visual check is fixed in the plan, never in the check: `src/lib/repair.ts` changes each failing shot the
  way a director would on set, one idea per shot per round, worst problem first (clipping, grip, face, camera, void):
  whoever walks into something stands still (a tracking shot whose walker stops becomes a wide shot); someone sitting
  or lying where there's nothing to sit on stands; an extra in the way steps out of frame (never the person the shot
  is about, never one of an over-the-shoulder pair); a blocked face gets a close-up; a camera that saw past the set
  looks down or comes closer; a camera inside something goes elsewhere.
- Every idea must keep the plan valid (02-validate's rules) before it's used; what was tried is kept in
  `jobs/<id>/repair.json`, so the next round tries the next idea. Three rounds at most (`npm run repair -- <job>`).
- What a plan can't fix is reported as such: the set itself (`solid`, `flicker`), motion blur at a cut, and any shot
  whose ideas ran out (write a note on it in the storyboard: the director changes that one shot).

## The owner's own edits (overhaul P3, 2026-12-07)

- The Story, Cast and Places tabs edit a copy of story.json; Save goes through stage 07 (`07-edit`), which applies
  exactly the validation a planned story gets and refuses the save with each problem named. Same words: the voice
  stays. The renderer then remakes only the shots that changed.

## Render quality (overhaul P4, 2026-12-04)

- Settings → Render quality, for the final video only (the storyboard and quick preview stay fast): Fastest (owner,
  2026-12-15: Fast with 4 samples and no motion blur, about 40% less time than Fast; a little grain on hands and
  faces, moving arms sharp; docs/14 "Measured again on a five-town video"), Fast (8 samples), Standard (Eevee
  with ray tracing, 16 samples: every video so far), High (Eevee, 48 samples, about 3× the time: 70 s a frame against 23 s at half size on the Mac; finer shadows, reflections and bounce
  light), Maximum (Cycles path tracing on the graphics card, adaptive 96 samples, denoised; one Blender process).
  CLI: `npm run make -- <job> --quality high`. Changing it makes the next render remake every frame.

## The shot plays on its words (round 3, 2026-12-11)

- Every shot cuts in on the phrase of the narration that names what it shows: a character by name (or the role the
  words gave them: "Pip, a mischievous sprite" is "the silly sprite"), a thing by its kind, a place by its name, a
  burning place by fire words. Shots in the wrong order for the words are swapped; the first shot of a beat and any
  shot with a walk in or out stay where they are (src/lib/sync.ts, run with the show-the-words rules).
- A thing the narration names that the kit has ("an old stone well", "the cannons", "the great clock") is put in the
  place shown on those words, where the shots can see it, and a close look at it comes on its words when the beat has
  room (five shots at most, four words a shot). Not: a simile ("like a statue"), a body part ("his chest"), a name
  ("Captain Anchor"), an indoor thing outdoors or the other way round, a modern thing before 1910.
- 05-timing writes the words heard during each shot (`shot_words` in timeline.json) and warns when someone is named
  over a shot that doesn't show them.
- A close look at what the words name, and a peek over the covers, come on their words (PR 2, 2026-12-15: "I checked
  the deadbolt" showed the bolt 4.6 s later, on "under someone"): from the voice's own word times, the shot may not
  be gone before its cue is said, nor start more than 1 s after it. Either is a timing error; a cue never said in its
  beat is a warning (`offCue`, `src/lib/shot-cues.ts`). The fix is in the plan's cue and the cut, never in the audio
  (no delay on the voice). The storyboard and the picture check judge a still by those words, not the
  whole beat's.
- A bolt is checked as many times as the words say (PR 2, 2026-12-15: "I checked the deadbolt three times" was three
  whatever the words said): "three times" 3, "twice" 2, "double-checked" 2, "again and again" 3, no number once, at most
  6 (`shot.checks`, set by show-the-words; a planner's other count is put right). Each check is pulled back and
  driven home with a moment's stillness after; a shot too short for them shows as many as fit and 05-timing warns.
- The visual check (check.py): whoever the narrator names during a shot, and who is in it, can be seen (an error,
  "cast"); a fire the words name has its flames in the frame in at least one shot of the beat in the burning place
  (an error, "event"; behind something in every shot is a warning). Smart repair tries a closer or wider shot on the
  named person, or a view of the burning place from further out or above.
- The final render stops when the picture check (04-look) found a serious problem on this plan's own storyboard (no
  people, the view blocked, an effect the words name missing). `--ignore-look` (or IGNORE_LOOK=1) renders anyway.

## Presets

| Setting | Funny | Scary | Cool facts |
| --- | --- | --- | --- |
| Length (`format`) | `skit` 20-45 s or `story` 60-90 s | `loop` 10-30 s or `story` 60-90 s | `explainer` 30-60 s |
| Narration | Optional (skits run on music + SFX) | First-person, calm, slightly slow | Energetic explainer |
| Captions | lowercase, white + black outline, lower-centre | ALL CAPS, white + shadow, upper-centre | Bold, keyword highlight colour |
| Lighting | Bright daytime | Warm interior; the monster carries the contrast | Bright, clean |
| Camera | Whip pans, extreme close-ups, shake on hits | Slow push-ins, POV, glitch only on reveal | Steady, one object per fact |
| Max shot length | 2.5 s | 3 s (holds allowed on reveal) | 3 s |
| Effects | Slash marks, gas cloud, camera shake | VHS glitch (reveal only), camera shake | Pop-up labels, arrows, sparkle burst |
| Loop ending | Flash-out or matching shot | Cut to black | Matching shot |
| Story shape | Relatable premise → escalation → absurd ending | Loved one + normal moment → wrong detail → reveal → comic beat → kid's clever move → relief + wink | Surprising claim → proof → "but wait" bonus |
