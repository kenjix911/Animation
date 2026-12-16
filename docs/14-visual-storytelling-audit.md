# 14. Visual storytelling audit (2026-12-08)

The owner's test for the overhaul: **with the sound off, can a viewer follow the story from the picture alone?**
This audit was done before any change, on the Blackwood Library video (the owner's job, planned through the site,
rendered as a preview) and on the code that made it. It says where the meaning is lost, and why.

## What the old Blackwood video shows, sound off

25 shots, reviewed as contact sheets of the middle frame of each shot:

| Narration | What the picture shows | Readable? |
|---|---|---|
| "a blank book in Blackwood Library" | a stone room with a rug and a few shelves against the walls; a red slab on a stand | no: not a library, no book |
| "never write your name in it" | close-ups of Pip, neutral | no |
| "On a stormy night" | a street with a toy shop, rain, no Pip, no storm light | partly (rain) |
| "Pip sneaks through the oak doors" | Pip standing in the room; no door seen opening | no |
| "Holding his brass lantern high" | Pip holding a crate / bag; no lantern | no |
| "he searches the endless shelves" | empty-room shots (the same angle twice), a few shelves | no |
| "he hears a whisper behind him" | Pip close-up, neutral face | no |
| "Corvus … glides out from between the shelves" | a muscular pale figure standing; no glide, no shelves around him | no |

The render is fine, but the story doesn't come through.

## Where the meaning is lost (root causes, by stage)

1. **The design pass can't say what the vision imagined, and swaps without a word** (`src/stages/01-direct.ts`,
   `designSystem` / `build()`). The vision said "an open blank book on a lectern", "rows of towering shelves",
   "a lantern held high". The kit had no open book, no rows of shelves and no "hold up" pose, so the design pass
   picked the nearest names (a custom box, shelves on the walls, a crate). Its wishes were logged and dropped.
2. **The critic doesn't block anything** (`01-direct.ts`: `weak = shows_words < 7 || cinematic < 6`, one redesign,
   then accepted whatever the score). In the Blackwood plan its last scores (`director.json`, after the one redesign)
   were still 3/10 for the first beat and 4/10 for the second, and the plan was kept. It is also a language model
   grading itself: it gave the lantern beat 9/10, while Pip holds a *book* in all three of its shots.
3. **"Show the words" only removes things** (`src/lib/show-words.ts` `fixStory`). It adds fire, night, weather and
   crowds, and removes held props with no reason. It never adds a thing the narration names ("brass lantern",
   "blank book", "oak doors"), or an action it names ("sneaks", "glides", "hears … behind him").
4. **Empty shots carry the hook** (`01-direct.ts` plan, `src/stages/05-timing.ts` `nextAngle`). The first beat,
   the one that names the blank book, is establishing → aerial → establishing of an empty room: the book is never
   framed. A long beat with nobody in frame gets "another view of the place", so the empty angles repeat.
5. **Shots aren't tied to the words they show** (`05-timing.ts`). A beat's time is shared out by shot weight. In
   "Then he hears a whisper behind him. Master Corvus … glides out", the cut to Corvus lands wherever the weights
   put it, not on "Master Corvus".
6. **Places have no recognisable layout** (`src/blender/builder.py` `_zone_spots`). A room keeps its middle empty
   for the characters and lines its walls: a library is a hall with shelves on the walls, never aisles between
   tall shelves. "Endless shelves" can't be built, and "out from between the shelves" has nowhere to come from.
7. **A door can't lead outside** (`builder._doorways`). Every doorway opens on a short, warm, lit hall, so "sneaks
   in through the oak doors on a stormy night" shows a door to a corridor.
8. **Missing moves** (`src/blender/acting.py`, `render.py`): no glide (a ghost walks), no "hold it up high" (a
   lantern is held out at waist height), no "hears something behind and turns". One action per character per shot.
9. **No storm** (`builder._light_it`, `atmos.py`): rain exists, lightning doesn't. A "stormy night" is a dark night.
10. **Who someone is doesn't come from what the story says about them.** "The ancient ghost librarian" came out on
    the "strong" (superhero) body: nothing turns "ancient" into an old face and a stoop, or "ghost" into gliding.

## What already works and stays

The three-pass director (imagine → design → critic), scene plans and the kit, the continuity guardian, held props
with a grip check, the acting engine (temperaments, anticipation), doors that open, visemes and talking mouths,
the visual check and Smart Scene Repair, resumable rendering. None of it is the bottleneck: the losses above happen
**between** the narration and the plan, and in what the kit can build.

## The fix, in order (the Blackwood milestone)

1. **Narration requirements, enforced by code** (`src/lib/show-words.ts` `showNamed`): every beat's narration is read
   for what it names (things held, a book in the place, a door they come through, weather, moves, a sound behind
   them, who someone is, the place's name) and the plan is made to show it. It only adds; a second pass changes
   nothing (the check runs it again and reports anything left). The model decides *what*; code makes sure the
   picture carries it. Test: `node tests/show-words-blackwood.test.ts` (the 12 things the owner's test names).
2. **Shots cut on their words**: a shot can name the word it starts on (`cue`). The director's beat split already
   knows each clause; timing cuts at that word's real start (Vosk word times). The cut to Corvus lands on "Master".
3. **Library aisles**: a zone `aisles` (rows of tall shelves going back from the stage, a walkway down the middle),
   so a library looks like one and a character can step out from between the shelves.
4. **Doors to the outside**: a door with `leads: "outside"` opens onto the night (rain, lightning) instead of a hall.
5. **New moves**: `glide` (floats, no steps), `raise` (holds the thing up high, for a lantern, a torch, a trophy),
   `look-back` (freezes, then looks back over the shoulder), `sneak-in` (creeps in through a door).
6. **Lightning**: weather `storm` = rain + lightning flashes that light the place (and come through windows and
   open doors).
7. **An open book** (`open-book`): a big open book on a lectern, its pages blank or written on, for detail shots.
8. **Roles from words**: "ancient", "old" → the old face and a stoop; "ghost" → glides; a body never "strong"
   unless the words say so.
9. **Coverage never repeats an empty place**: when there's no one to cover, the extra angle is a detail of what the
   beat names.

## Speed bottlenecks measured (2026-12-08, this PC: RTX 3060 Ti 8 GB)

- **Render**: Standard 3.0 s a frame, Fast 1.9 s (every shot of the old Blackwood video sampled; the opening shot
  2.98 / 1.96). A 52-second video (1548 frames) is about 78 min of frames at Standard and 49 min at Fast, plus about
  6.5 min to build the scene, 1-2 min of visual check and 1.5-2 min to compose. Not a storytelling problem.
- **The new Blackwood video, measured end to end** (Fast, 22.2 s, 665 frames, all rendered fresh): 12.2 min from
  start to finished video, 1.0 s a frame. One library instead of several places (rooms no shot goes to aren't built)
  makes each frame about half the old cost.
- **Local planning spills onto the CPU**: the director's design and revise passes ask for 16k of context (an ~8k
  prompt plus 2.2 x the expected answer reserved). With qwen3:8b that leaves only 31 of 37 layers on the graphics
  card (Ollama's log: 2.3 GB of f16 context cache; Wallpaper Engine and the desktop also use graphics memory) and the
  model writes about 2 tokens a second instead of 30: a design pass of ~3200 tokens takes ~25 min instead of ~2.
  The imagine pass (6k context) runs fully on the card at 30 tokens a second. Fix (a setting of Ollama's, the owner's
  call): `OLLAMA_KV_CACHE_TYPE=q8_0` halves the cache (flash attention is already on), which fits the whole model.
  **Set (owner's OK, 2026-12-08):** `OLLAMA_KV_CACHE_TYPE=q8_0` for the user, Ollama restarted. qwen3:8b at 16k now
  loads all 37 layers on the card (cache 1.2 GB instead of 2.3) and writes 53 tokens a second instead of about 2.
  The card is nearly full while Roblox, Wallpaper Engine and Chrome are open (7.9 of 8 GB).

### Measured again on a five-town video (2026-12-14 → 15, owner: "around 20 mins per video")

The test: "The Marching Statues of 1760" (five towns and a town-hall cellar, 28 shots, 60 s), timed at 24 fps
(1442 frames), Fast, one Blender, every stage timed as the app runs it (render.py; the check runs in full; the
render goes on past its known fault, the sunrise stalls' posts on their fronts). Every speed change was checked
against the code before it: the built scene object by object (8039 objects: the same places, sizes and shapes; only
avatar parts are numbered in another order, and merged buildings list the same materials in another order), the
check's report on the same scenes (identical), and the rays the trees are fitted with (all 4544 of a town agree).

- **24 frames a second** (owner, 2026-12-14): a fifth fewer frames than 30 for the same video (`05-timing.ts`;
  render.py takes the rate from the timeline, crowd steps from the scene). In the installed app from 1.0.7.
- **Build: 5.7 min** (the app's own run of this story the day before: 7.5 min). Avatars are built in a small scene
  of their own and moved in (16 s an avatar in the five-town file, 5 s on its own: Blender re-works the whole file
  after each change), the rigs are loaded before the places (3 s a load into the five-town file, 0.05 s into an
  empty one: `avatar.preload`, `crowd.rigs`), characters' collision shapes are read with numpy (`render._body_bvh`,
  4 times faster), and the places' visibility isn't keyed any more (a frame-change handler: docs/03).
  Tried and undone: removing a town's merged parts in one batch at its end; every object made after them got slower
  and the batch alone took 12 min.
- **A bug found on the way**: the trees' ray index (`town._ray_index`, 2026-12-10's speed work) read the trees'
  positions after they were hidden, when Blender no longer works them out: all at 0, 0, so the index held only what
  stood at the town's centre. A third of the trees were sized as if the buildings beside them weren't there (they
  grew into walls and awnings, and trees were kept that had no room). Fixed: the trees' own locations, where their
  rays start; the scene is the old one again.
- **Check: 6.9 min** (about 10 before). The same report, faster: the characters' meshes read with numpy each
  sampled frame, and one numpy box test per character or prop against the whole set instead of a Python test for
  every set object (118 million of them; old and new on the same five towns: 594 → 457 s, identical reports). What's
  left is mostly Blender posing the whole file for each of its ~900 sampled frames (the other places' crowds too:
  hiding them from the viewport would make a frame change 0.10 → 0.04 s, about a minute; not done).
  The check tested the set's static solids only for the place shown when it started (whichever frame was current),
  so the other places' sets were never checked for pieces inside each other or shimmering. The keyed hiding before
  had the same gap. Fixed 2026-12-15 (docs/03, Render time): each place's set is checked on its own, built on that
  place's first shot, and props meet the set of their frame's place. On this video the old check reported the
  sunrise stalls' 4 shimmering posts when it started in the sunrise plaza, and instead the lane's market stall's 2
  when it started on frame 1. The new check reports all of them from either start.
- **Render: 66 min** for the 1442 frames, 2.75 s a frame on average (the day plaza about 2.2, the night plaza and
  its crowd 2.5-2.9, the burning plaza 3.8, the cellar 1.7). The whole Blender step: 79 min. No frame missing, no
  shadow warning, and every run of shots shows only its own place (the frames either side of each change of place,
  looked at).
  - Settings that keep the look buy little: coarser volumes, quarter-size GI and medium bloom together saved 0-10% a
    frame, and the quarter-size GI took the fire's warm light off the characters in the cellar. Not used.
  - Two Blenders at once (the app's default on this PC): each took 5.4 s a town frame against one's 2.5, slower
    together, and they filled 7.6 of the 8 GB. The graphics card is the limit (nvidia-smi's "utilization" reads low
    on Windows and misled at first). The app now runs one (`main.ts`).
  - The shadow pool: a town's lights need about 2,540 shadow pages; the default pool holds 2,048, so shadows went
    missing ("Shadow buffer full"). One Blender gets a 1 GB pool: the warning gone, the same speed.
  - What costs a town frame (night plaza, 2.5 s): shadows about a third (all off: 1.8 s), samples (Fast's 8 → 4:
    about a quarter less), motion blur 5-20% (the scene is worked out at several moments of each frame), raytracing
    5-10% (the table below).
- **About 20 minutes a video** is out of reach for a video like this one without giving something up: the Blender
  step is 79 min (build 5.7, check 6.9, render 66). Four savings that change the look a little, timed on the same
  frames (seconds a frame: day plaza, night plaza with its crowd, cellar; the night numbers ran while the owner was
  using the PC, so they are rough):

  | | day | night | cellar | this video's render |
  |---|---|---|---|---|
  | Fast, as now | 2.10 | 3.76 | 2.09 | 66 min |
  | 4 samples instead of 8 | (card busy) | 2.72 | 1.57 | |
  | no motion blur | 1.99 | 3.44 | 1.63 | |
  | no raytracing | 1.99 | 3.50 | 1.91 | |
  | 75% size, scaled up to 1080x1920 | 1.79 | 3.27 | 1.60 | |
  | 4 samples and no motion blur | 1.26 | 2.21 | 1.15 | about 38 min |
  | all four | 1.00 | 1.86 | 0.89 | about 31 min |

  At phone size the three look nearly the same (`docs/render-tradeoffs-2026-12-15.jpg`: the same frames now, with 4 samples
  and no blur, and with all four). Close up, 4 samples leaves a little grain on hands and faces, no motion blur makes
  moving arms sharp (steppier motion at 24 fps), no raytracing flattens the shine on shoes and clothes, and 75% size
  softens the cobbles. Even with all four, this video takes about 44 min in Blender. A video in one or two rooms
  (about 1.1 s a frame at Fast now) would come to about 20 min with them. The owner chose 4 samples and no motion blur as an option (2026-12-15): Settings → Render quality →
  Fastest, or `--quality fastest`; the default stays as it was.
  The 75% size also needs the encoder to scale frames up, and 1080x1920 stays the rule without the owner's OK.

## The regression run (2026-12-08, local only: qwen3:8b plans, Kokoro voice, Blender 5.2 Fast)

`node src/stages/01-direct.ts --script-file <script> --preset scary --engine local` → job
`the-blank-book-of-blackwood-library`, then `node src/make.ts <job> --storyboard`, reviewed sound off, fixed, and
again (four storyboards), then the video at `--quality fast`.

- The plan: 45 min on this PC (the spill above), 5 beats, 10 shots. The model used the new moves itself (sneak-in,
  raise, look-back, glide): the vocabulary reached it. Show-the-words added the blank book on a lectern and its close
  look, the storm, the held and raised lantern, the search, the aisles and the name on screen.
- Storyboard 1 failed sound off: four grey extras dressed like Pip (who's who?), the lantern invisible (a solid box
  round its light), a modern hallway (parquet, plaster, a floor lamp; two shelves far back), the glide over a
  shoulder with the ghost already beside him, a grinning burglar. Each became a rule (docs/03, "Understandable with
  the sound off") and a test (`tests/show-words-blackwood.test.ts` runs them on the model's real plan,
  `tests/data/blackwood-local-plan.json`).
- Storyboard 4, the 12 things: a library (rows of book-filled shelves, stone) yes; the blank book yes (open on a
  lectern, its close look); a stormy night partly (rain beyond the open door, night windows; lightning only moves
  in the video); a consistent Pip yes (one build, the lantern carried from beat 3 on); approaching the oak doors
  partly (the shut door, then him in it; no shot from outside); opening and entering yes (the door swings open, he
  creeps in, worried); the lantern raised yes (beside his head, lighting his face); moving through the shelves yes;
  reacting to the whisper yes (looks back, scared); Corvus out from between the shelves yes (in the walkway between
  the rows); gliding toward Pip yes; framing for each event mostly (the planner's two over-shoulder shots after he
  arrives are cramped).
- Left for later (fixed 2026-12-08 evening, see docs/03: the greys, the adult-sized Pip, the critic scoring the raw
  plan, the cramped over-the-shoulder): everyone dressed in one grey (#444444) by the local model; no outside shot of the library (the
  plan had no street); Pip reads older than twelve; the critic still scores the model's raw plan, before the code's
  fixes (so its scores undersell the final plan).
- The video (Fast, 22.2 s, 665 frames): the lightning shows (12 flashes, each lifting the whole picture 30-60 levels
  of brightness for a few frames, thunder after). Watching it found what the stills couldn't: a tracking camera slid
  past a shelf and the picture went black for 11 frames. The visual check looked at the camera only at each shot's
  ends and middle; it now looks at every sampled frame for something right in front of the lens (`check.py`), and
  smart repair (`npm run repair`) moved that shot to a high angle. Repair now prefers a kind of shot its neighbours
  don't use (it had made three wide shots in a row). Frame by frame it also showed the terrified Pip flashing a
  grin when he blinked (the blink face is a calm one): a strong feeling no longer blinks. The final video: no dark
  frame except the story's own cut to black in the last 6 frames (`post.py`), Pip scared from the whisper to the last frame, the visual check passes.
- Second local run (2026-12-08 evening, after the speed fix): planned in 6.5 min. The new plan approached through a
  stormy forest (an outside approach at last) and brought new faults, each a rule now (docs/03): Pip ran away in the
  sneaking beat, a twelve-year-old with white hair, a background "ghost" in black besides Corvus, a table top filling
  the ghost's close-up. Found on the way: `EMPTY` (and two newer patterns) held a backspace character where `\b`
  was meant (an escaping slip in an edit), so "the words say it's empty" had never matched; fixed and narrowed.

- Its video (Fast, 20.9 s, 627 frames): 22.8 min end to end (plan to MP4: voice, build, the visual check about
  2.5 min, frames 1.84 s each: 1.3-1.5 s in the library, 3.8 s in the forest's grass and trees, 2.6 s for the
  ghost's lit close-up). Sound off it reads: the boy, the open book on its lectern, the stormy forest approach, him
  creeping in with the lantern, the whisper (his face), the ghost behind him, the ghost's close-up. The one fault:
  the planner had set the library on fire (blobs of flame on the ceiling, sparks in every shot) with no fire in the
  words. Fire is now only where the words make one (docs/03).

## Funny and facts, end to end (2026-12-09, local only)

The two Lab ideas, planned by qwen3:8b with the q8_0 cache: "The Royal Pudding Panic" (funny, 8.7 min to plan: the
critic preferred the first plan) and "The Great Fire of London (Baker's Secret)" (facts, 5.7 min). Both passed the
visual check; neither passed the sound-off test. What the storyboards showed, and the rule each became (docs/03):

- Funny: the sprite Pip, who plays the prank, never appeared; the pudding was a sack; the king's "magnificent red
  beard" missing; no joke landed (no comedy sound or effect anywhere: the comedy-moment check only ran for the
  writer's stories, not the director's). Now: whoever the words name is on screen in that beat; a pudding prop held
  in both hands; beards from the words; two comedy moments on the jokiest beats. Barnaby also "read" a sack: reading
  now needs something to read.
- Facts: the bakery burned from the hook ("Imagine a baker... who started the biggest fire in history") while
  Thomas still baked gingerbread; "the King's table" brought the King's Guards into the bakery; "Thomas is a baker"
  got a second baker beside him; "a gust of wind carries a spark" made Thomas carry a sack; the oil lamp he uses and
  the guard confiscates was never in a hand; a model token (`<start_of_image>`) sat in the narration (the voice and
  captions already skip it; the director now strips it from any script). Each is a rule now.
- The facts storyboard (17.5 min: the town is the slow part) then showed what the plan's data hid: Thomas, Samuel
  ("a stern man in a red uniform") and the King's Guards all in one orange, because each wore a jacket listed
  before a shared orange t-shirt and Blender let the last top win; a Thomas and a Samuel among the fleeing extras, in
  the same orange; and London "on fire" with one smoke column behind the houses, because the plan's burning building
  had become one of the town's own rows. Clothes are layered now, a crowd keeps off the cast's colours, cast doubles
  leave the crowd, and a town on fire burns its own buildings. Its tracking shot also slid through an extra (the
  visual check caught it; repair handles that kind).
- The funny storyboard after the rules: Pip on screen when named, the pudding carried in both hands (the first
  pudding was too narrow at hand height, and the grip check failed in 41 frames; it's book-wide now), the red-bearded
  king, the two jokes landing, no pudding left after it explodes. Visual check: 0 errors, 0 warnings.
- Still the planner's: both plans cut between the same two shot kinds of one character for long stretches (the
  funny plan's last beat: ten shots of Barnaby alone), and things the words describe that the kit can't show (a
  pudding exploding over the hall, a tumbling chariot model, buckets of water) stay unseen. Those need the planner,
  or new kit pieces, not a rule.

### The two videos, watched with the sound off (2026-12-09)

- **Funny** ("The Royal Pudding Panic", Fast, 61 s, 1832 frames): 38.5 min to make; visual check 0 errors, 0 warnings;
  no dark frames but the planned cut to black. It reads: Barnaby carries the pudding in both hands, Pip appears and
  grins, the king has his red beard, an impact burst lands on the king at 27 s and speed lines on Barnaby at 42 s,
  and no pudding is left after it explodes. Weak: Pip's giggle played 14 s after the words said it (a shot added for
  someone named now stands where the words name them), the last beat is Barnaby alone for ten shots, and Pip reads as
  an ordinary kid (the kit has no tiny sprite body). Worse, and invisible with the sound off: the Lab's script
  ended in model junk (“ ” 45 seconds. ” ” 45 seconds. ...), and the voice read "45 seconds" five times over the
  last shots, with the quote marks in the captions. Scripts are cleaned where they're read now, and validation fails
  narration that still has any (docs/03). Re-making it, the cut to Pip left "A miniature Roman chariot model tumbled
  down." as one 2.8 s shot and timing failed: each piece of a beat between two cuts on the words now gets shots
  enough for its own time.
- **Facts** ("The Great Fire of London (Baker's Secret)", Fast, 58 s, 1750 frames): 99 min to make; check 0 errors,
  2 screen-direction warnings. Thomas, Samuel and the guard read apart (orange, red, blue), the oil lamp is in
  Thomas's hand and then in Samuel's. But the fire didn't read: "It lands on a pile of dry straw!" showed a calm lane,
  "Flames erupt" a calm street, and the town's burning buildings showed only a corner flame at the top of the frame.
  Causes and rules (docs/03): the town's buildings are 18-52 m tall and their facade flames sat at 30-80% of that,
  above every street shot (now out of the doors and windows, all along the front, one with smoke and a glow); a
  spark that lands didn't count as a fire (now it does, in a story with a fire, from that sentence, with the cut on
  those words; the plan's own fire before then is taken out); "Thomas realizes the terrible mistake" was two
  close-ups of Samuel (the close-up now goes to whoever the words give a feeling, with that face); "He grabs buckets
  of water" had nothing to hold (a new `bucket` prop).
- **Render time**: the London scenes cost about 2.7 s a frame at Fast before anything burns, against about 1.1 s for
  the funny video's rooms; the town (254 building plots, about 140 trees each) is the slow part, not the fire. Hiding
  what no shot of a place can see is the likely win (not done).
- **Facts honesty**: the facts plan is mostly invented: a twelve-year-old Thomas, an oil lamp, a gust and a guard who
  confiscates the lamp. The real fire began in Thomas Farriner's bakery on Pudding Lane (he was a grown man) and the
  cause is unknown; "the biggest fire in history" is not true. The safeguard is the owner's check before `approve`
  (docs/06): the director lists the narration's checkable claims with a link, but it listed one, the invented
  twelve-year-old, and not "the biggest fire in history" or the lamp. Don't approve this one as facts.
- Still the kit's: nobody can be shown baking (no cook or work action), a pudding exploding over a hall, a tumbling
  chariot.

### The facts video again, after those fixes (2026-12-09)

Fast, 58.3 s, 1750 frames, 24 shots: 135 min to make (108 of them rendering: about 3.7 s a frame, against 2.7 before
the fire, which now burns all along the street); check 0 errors, the same 2 screen-direction warnings; no dark frames
but the fade at the end. With the sound off the middle reads: the bakery is calm, then smoking and burning as the spark
lands (22 s); the London street burns at the doors and windows (25 s on); Thomas's face is shocked when he realizes
(36 s); he runs and comes back with a bucket (37-44 s); Samuel holds the lamp in front of the burning street. Faults:

- **The first 15 s are one picture.** Thomas stands at the bakery while the hook and "It's 1666..." are read, and
  timing's six added angles went wide, close, wide, close: it reads as one shot flickering, not as anything
  happening. Added angles now never go back to the angle of two shots ago; the third is the place with him small in
  it (docs/03, `tests/timing-angles.test.ts`). The kit still can't show him baking.
- **Re-timing broke the fire.** Redoing the angles dropped the cut to the burning bakery and Thomas's shocked face:
  both rules had changed angles that timing had added, and timing makes those afresh. The rules now work on planned
  shots only (the fire's cut becomes one; the feeling gets a close-up of its own when the beat has none), and
  `tests/show-words-facts.test.ts` takes timing's angles away and checks nothing needs fixing again.
- **A cue from a token.** "<start_of_image> Thomas realizes..." gave the cue "start of", which is never said (the
  voice and captions drop the token, so no one hears or sees it). Cues come from the words said now.

### The funny video again (2026-12-09)

Fast, 51.5 s, 1544 frames, 31 shots: 32.7 min to make (about 1 s a frame); check 0 errors, 0 warnings; no dark frames
but the fade at the end; the captions and the voice end on the story now (no "45 seconds"). With the sound off it
reads: Barnaby and the king in the hall, Barnaby worried with the pudding in both hands, Pip grinning, the burst on
the king's face at the sneeze, speed lines at the tumble. Faults:

- **Wide, close, wide, close** here too (the king's beat cut that way seven times): the rotating angles above.
- **The ending was Barnaby's.** "It was all a prank! The silly sprite proved..." showed Barnaby smiling for 9 s; the
  sprite is Pip ("Pip, a mischievous sprite"). Someone is named by the role the words gave them now, so the last
  close-up is Pip's, happy. The tumble's slide whistle had landed at that line too, two sentences late: a joke goes
  on the face nearest its own words.
- **Pip looked like Barnaby**: an orange-red sprite beside a brown courtier, both orange in the warm hall. Two strong
  colours a few degrees of hue apart count as one now; Pip wears red, cape and all.
- **The hall's crowd was never seen.** Four dignitaries and two guards stood 9-15 m out at the sides; a tall wide
  shot sees about 2.3 m either side of the stage. In a room, extras stand behind the characters inside the picture.
- **Reading air.** The plan gave Barnaby and the king "read" in their close-ups: hands up around nothing (and once
  around the pudding). Someone who reads now holds what the words name, or doesn't read.
- Checked on a storyboard of the rebuilt story (26 stills, 4.6 min beside the facts render): the dignitaries line the
  hall behind the cast in most shots, Pip is red, and the last close-up is Pip's.
- Still the kit's: the pudding can't explode over the hall, and nobody can be covered in red.

### The facts video, third time (2026-12-09)

Fast, 58.3 s, 1750 frames, 25 shots: 149 min to make (slowed by visual checks run beside it; about 4 s a frame);
check 0 errors, the same 2 screen-direction warnings; no dark frames but the fade at the end. With the sound off it
reads: Thomas at his bakery from three angles that turn (wide, close, the place), the shocked close-up with the lamp,
the bakery catching as the spark lands (22 s), the burning street, Thomas running (a tracking shot), his shocked face
at "Thomas realizes" (34 s), the bucket, Samuel with the lamp, the King's guard in blue at the end. Faults, all fixed:

- **It opened on an empty street.** The first shot was a still wide shot of Thomas walking across: the tall frame
  sees about 2 m either side of him, so he came in and went out within 2.5 s and the first frame (the hook) showed
  nobody. Someone walking across a shot alone is a tracking shot now, the camera beside them on its side of the stage
  (checked on six stills: he is in every one).
- **Views of the place lost their people.** The angle added as "the place, with them small in it" drifted 14 m
  sideways past a fixed point; three views of the street lost Thomas or Samuel off the edge. The funny hall's corner
  view missed the King and Pip three times too. Outdoors the view centres on them and drifts less; everywhere it
  turns just enough to fit them all; check.py fails a render (`framing`) when someone in such a view is out of it.
- **"People panic" showed two people.** The burning street's ten fleeing extras ran the whole 120 m street, each on
  screen about a second in twelve. Outdoors they cross only as far as the widest view sees, and come in again at
  the other edge.
- **The order was told, not given.** "The King's guard orders it taken away": the guard stood grinning. Whoever the
  words say gives an order makes the `order` gesture now.
- **The crowd ran headless.** Once the fleeing crowd was on screen, stills showed it: copies of an extra (every one
  after the first three of a group) had their head, cap and shoes floating beside the body. Blender 5 resets an
  object's parent inverse when its parent changes, and the crowd's copier reassigned parents. It keeps the inverse
  now, and check.py fails a render (`detached`) when a part on a bone sits away from it (whole extras: 0.5 or less;
  the broken copies: 4 or more).

### The funny video, fifth time (2026-12-09)

Fast, 51.5 s, 1544 frames, 26 shots: 36 min to make; check 0 errors, 0 warnings (with the new `framing` check: the
hall's corner views now turn to keep the King and Pip in, which had failed three times). With the sound off it reads:
the dignitaries line the hall, Barnaby worried with the pudding in both hands, Pip in red and grinning, the burst on
the King's face at the sneeze, speed lines and the slide whistle at the tumble, Pip's happy close-up to the end. One
fault: **the pictures ran against the words.** "But Pip, a mischievous sprite, added a lot of nutmeg!" showed Barnaby
carrying the pudding, and Pip came on as the words moved to Barnaby. The shots of a beat follow the order the words
name their people now, a moved shot cutting in on its own words. Still the kit's: no bite, no sneeze, no exploding
pudding, nobody covered in red; the King keeps the plan's smug face through it all.

### The kit's last gaps, filled (2026-12-09)

What the fifth funny video and the third facts video still couldn't show, now in the kit (docs/03, "Show the
words"), checked on stills of the funny story before making it again:

- **A bite**: `eat` lifts the held food to the mouth by its own second grip (the pudding meets the King's face, not
  his chest) and the head chomps into it; the face is happy, not the plan's smug.
- **A sneeze**: `sneeze` tips back, trembles, then snaps forward 0.75 s in with the eyes shut; the face is a clear
  gasp after it. The old "shocked" face for kids and women was wide eyes over a big open grin and read as excited:
  it's the raised-brow "O" now (`zomg`; men keep `shocked`).
- **An exploding pudding**: `splat` bursts what's in the hands at the sneeze: drops of jam and cream fly out in arcs
  and splat flat on the floor, with the starburst and a splat sound at that moment. Everyone in that shot and the
  hall's extras are covered from then on, drops stuck on their bodies (never their faces), and "Dignitaries were
  covered in red!" gets a view of the whole hall on those words. "Pip, covered in nutmeg and strawberry" covers Pip
  to the end. Red drops alone vanished on Pip's red coat: a pudding is jam and cream, every third drop cream.
  The extras first got no drops at all: each had a hidden part at the world's origin, thousands of units away, so
  every ray aimed at "their body" missed.
- **Baking**: "baked bread", "making gingerbread" put a baker's tray of loaves in their hands.
- **Screen direction**: two people swapped sides between shots because a two-shot placed them in the cast's order
  and other shots in the shot's own; every shot uses the cast's order now.
- **True facts**: the facts story was invented by its pitch (a twelve-year-old Thomas, an oil lamp, a guard who
  stopped the fire). A fact-checker alone didn't help: the narration was rewritten from the same pitch and kept its
  inventions, and the checker, the same small model with nothing to check against, called the real baker Thomas
  Farriner made up and let "King Charles II was in Oxford" through. What works: a fact sheet first, written three
  times apart, keeping only what two of them state with the same numbers, read by the checker, and the narration
  written from that alone. The Great Fire narration now: Thomas Farriner's bakery on Pudding Lane, September 1666,
  timber houses packed close, days of fire, rebuilt in brick and stone. One slip remains ("the streets were
  wooden": the houses were), so the owner still reads a true story before making it.
- **Speed**: every place was drawn in every frame; now only the place on screen is (docs/03, "Render time").
- **Doors**: the story's own building in a street has a front door that opens, with a hall behind it.

### The true Great Fire, planned (2026-12-09)

The fact-checked narration ("In September 1666, Thomas Farriner, a baker, left his oven burning overnight. The fire
started in his bakery on Pudding Lane...") planned locally in 6.8 min (qwen3:8b), 0 problems, and still pictured
three things wrong, each a rule with a test now (docs/03, `tests/show-words-true-fire.test.ts`):

- **The bakery burned from the first shot.** The director gave Thomas the line "The fire will change everything",
  and "left his oven burning overnight" read as the fire starting. An oven, stove, candle, lamp or fireplace burning
  is a fire kept where it belongs; a line about what will come is no fire yet.
- **"The fire started in his bakery" was on the street outside**, so the bakery never caught. Words that put a beat
  in one of the story's places ("in his bakery") move that beat's nearest shot there.
- **"New buildings were made of brick and stone" stood in a modern city.** London was rebuilt in brick in the
  1670s: a place later than the story's year goes back to its era unless its words jump ahead ("today", "now").

The Lab card of a true story still told its first pitch (a twelve-year-old Thomas, an oil lamp), though the video
only uses the narration: the card is retold from the narration now (`src/lib/facts.ts` `retold`), its people only
those the narration names.

Measured: town frames with only the place on screen drawn, 3.42 s at Fast against 4.56 s with every place drawn
(the burning street, 10 frames each). Rooms were never the slow part (about 1 s a frame).

### The afternoon: a recovery, the funny joke, doors and Cycles (2026-12-09)

- **The project was overwritten at 12:47** by the installed 1.0.5 app: it copies its own bundle into the project
  whenever `project-version.txt` differs, and the dev folder is its project. Every file changed that day was rebuilt
  from the session's record and checked against Python's compiled caches; the app now leaves a source checkout alone
  (`apps/desktop/src/main/main.ts` `ensureProject`, docs/HANDOFF-PC.md). A video made through the overwrite lost one
  effect: the funny video's sneeze had no starburst (post.py is loaded at the end of a render, so it ran the old one).
  Applied again to those frames alone.
- **The funny video, watched sound-off again** (contact sheet, one frame a shot with its words): it reads, except
  b4. "A miniature Roman chariot model tumbled down" got the slide whistle and speed lines on Barnaby looking
  around, which reads as Barnaby falling, and no chariot is ever seen. A joke that happens to someone on screen
  now comes first ("Pip ... simply giggled": record scratch and freeze frame on Pip; docs/03, the funny test).
  "Added a lot of nutmeg!" (Pip grinning, empty-handed, for the prank the story turns on) is now shown: a `pour`
  action and a `shaker` to pour from (docs/03, "Pouring and sprinkling"; the tipped shaker measured on Pip's rig,
  not yet seen in a render). The chariot still has no picture: a named object that falls is later work.
- **A splat the funny preset didn't allow**: today's `splat` effect was missing from `config/presets/funny.json`, so
  every funny story with one failed validation, which stops smart repair (each idea is gated on it) and a director's
  one-beat redo. Allowed now, and the funny test validates the story it makes.
- **Doors**: the bakery's front door was built in the street, and nobody walked through it: a street's walking area
  stopped 1.5 m short of the door's step. Paths to a street's own door may now go back to its step.
- **Cycles on the PC**: about 49 s a frame at Maximum (OptiX, 96 samples, denoised) after a 4-minute first frame,
  so about 9 hours for Blackwood (665 frames).
- **The true Great Fire video, watched sound-off** (made 15:10–16:50, the check passed with nothing to report): it
  doesn't read. Thomas's bakery was three rows of bookshelves under a chandelier (a library), its stove out of
  every shot, so "left his oven burning overnight" was a man looking around a library; "A pie oven caught fire and
  spread to nearby houses" stayed inside, a smiling neighbour by the bookshelves; "New buildings were made of brick
  and stone" was a grassy field with buildings far off; a "Post Office" stood on the corner of 1666 London; the
  firefighters carried a bag. The causes: nothing said what a bakery has; the spread had no rule to leave the room;
  "brick and stone" in an outdoor place kept the open land; the town's shop names were one modern list; and the
  director's saved-object library offered "saved:master-corvus" (the Blackwood ghost, saved as an object, one grey
  shape three times over) to every story, so it stood in the bakery. Fixed in code with tests (docs/03, "A place
  looks like what it is" to "A saved object is a thing"); the video is made again from its fixed plan.
- **The street door, tested** (a 19-second trim of the facts street, 11 stills): the walk-in now comes from the
  bakery's front door (`DOOR shopfront-town opens for thomas (walk-in)`), and the check passes. On screen the door
  itself isn't seen: from a far door the walker starts partway along, the door open behind him, out of a tracking
  shot's frame. The last frames of that walk showed Thomas folded over at the waist, one arm up, on the open street:
  the settling of the last step was timed as if he had walked the whole path, and a walker who starts partway
  arrives sooner, so the stride went to about 20 times a step once he arrived. Timed from his own start now
  (`src/blender/render.py` `plan_move`); a walker who began after a pause (a door opening first) had stopped dead
  instead of settling, also fixed.
- **The funny video, remade** (51 min, check passed with nothing to report) and watched sound-off: the joke now lands
  on Pip (record scratch and freeze frame on "Pip ... simply giggled"), and the chariot shot is clean. The nutmeg
  still didn't read: the arm went out and the hand turned, but the life-size shaker (0.26 across) hid inside Pip's
  fist, and "added a lot of nutmeg!" fell on the next angle, Pip standing still, because an added angle drops the
  action. The shaker is bigger than life now, spice falls from its holes once it's tipped (`props.sprinkle`, tried
  on its own in a CPU render), and a pour carries on into the next angle, still tipped (docs/03). Made again after
  the facts video.
- **The facts video's remake stopped at its check** (nothing rendered): a sign post stood inside a building across the
  junction of the second street. With "new-london" now a street, the story has two towns, and Blender numbers the
  second one's objects ("endlotw2_building.001"); the builder found the buildings across the junction, the plots a
  fire burns, the street trees and the lamp posts by names ending "_building", "_plot", "_pit", "_post", so the second
  town had none: things were set in front of buildings whose real fronts it didn't know, and that street could never
  have burned. Names are matched without the numbering now (`builder._bare`). And the bakery had "no room" for a
  second table, the loaves': the plan's own table carries the loaves instead.
- **The funny video, made again** (46 min, check passed with nothing to report): it reads with the sound off. Pip
  holds the shaker up, tips it, and the nutmeg falls; on "added a lot of nutmeg!" the close-up keeps pouring; he
  still has the shaker when the joke lands on him. Left: "A miniature Roman chariot model tumbled down" shows no
  chariot (a thing the words name that falls: later work). Sent to the owner (a 720p copy: Remote Control takes
  30 MB at most).
- **The true facts video, made again** (117 min, check passed with nothing to report; sent as a 720p copy): it reads
  with the sound off. The oven burns overnight (a close look on "left his oven burning overnight"), the bakery catches,
  the fire is in a brick street with people running, firefighters carry buckets, and the new brick town has period
  shop signs. Four faults seen, all fixed in code with tests (not yet in a render):
  1. a bookshelf stood in the bakery: the plan's were taken out, but the 1600s set dressing puts one in every room. A
     room with a counter (a shop, a kitchen, a bakery) gets none from the dressing (`builder.dress_kinds`);
  2. "A pie oven caught fire and spread to nearby houses" showed Thomas on "A pie oven caught fire" and the oven on
     "and spread": oven words that open a beat open it with the close look;
  3. the cut to the street came on "houses.", the last word: the spread rule cues it on "spread to";
  4. "raged for days, destroying thousands of homes" showed a firefighter's close-up, nothing destroyed: homes the
     words say were destroyed in a burning place are shown gutted from those words on (a burned copy of the street,
     ash and smoke), nobody calm in it.
- **The true facts video, made a third time** (2026-12-10, 158 min; three towns now, so the build took longer; check
  passed with nothing to report; sent as a 720p copy). Fixes 1, 3 and 4 above are seen working: no bookshelf, the cut
  to the street on "spread to", and the street standing gutted, with ash, smoke and bare trees, on "destroying
  thousands of homes and changing the city forever". Fix 2 worked in b5 ("A pie oven caught" opens on the oven) but
  broke b2: "In September 1666, Thomas Farriner, a baker, left his oven burning overnight" is one sentence, so its
  oven words counted as opening it, and the oven showed on "In September 1666". The rule now looks at where the oven
  words are: from the comma or sentence before them (b2: on "left his"), and only words that really open the beat
  open it with the oven. Tested; the re-planned story changes b2 only, not yet rendered.
