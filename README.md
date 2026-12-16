# Scene fix (December 10, 2026)

These files make the pictures follow the story. They fix the four things that went wrong in the Great Fire video:
the opening showed a man's face instead of the fire, the baker repeated the narrator ("The fire will change
everything"), the extra camera angles were the same shot again with everyone standing still, and a wrong place name
was quietly swapped for the first place in the list.

Your original Animation folder was not touched. Every file here goes in the same place inside your Animation folder.

## What changed, and why

| File | New or changed | What it does now |
| --- | --- | --- |
| src/lib/hook.ts | new | When the first line teases what's coming ("Imagine...", "What if...", "Did you know...", a question, "...forever"), the video opens on that event: the burning city from above, then closer. A line that just starts the story ("Thomas was a baker") keeps its first shot. |
| src/lib/lines.ts | new | Checks what a character says: no repeating the narrator, no talking about the future or history ("will change everything"), no naming something the story only reveals later. Bad lines are dropped. |
| src/lib/beats.ts | new | Splits the script into beats (moved out of 01-direct.ts so it can be tested). The first sentence now always stays a beat of its own, so the opening picture is only about the hook. |
| src/stages/01-direct.ts | changed | Uses the three files above. A wrong place name is matched to the nearest real place only when it's clearly the same ("pudding lane bakery"); anything else is now a problem the director must fix, never a silent swap. A beat can have up to 5 shots (about one per 5 words), and each shot can say which words it starts on, so the cut lands on them. The spoken-line instructions to Qwen are stricter, with good and bad examples. |
| src/stages/05-timing.ts | changed | The extra angles keep people acting (carrying goes on, a flinch turns into cowering, a scared face looks around) and the camera never uses the same kind of shot twice in a row or more than twice in five shots. |
| src/stages/03-check.ts | changed | The check now fails a story whose teasing hook doesn't open on its event, or whose character lines break the rules above. |
| src/lib/show-words.ts | changed | The "show the words" rules skip the opening preview, so the bakery still stands whole until the words light the fire. |
| src/lib/story.ts | changed | Allows the new values: a shot marked as a preview, and a hook that opens on an event. |
| src/lib/ollama.ts | changed | When the prompt is long, the answer gets the room that's left instead of Ollama quietly cutting the start of the prompt (the director's redesign prompt was big enough for that to happen). A prompt too long to fit gives a clear error. |
| templates/story.schema.json | changed | The same new values as story.ts. |
| docs/03-base-plate-criteria.md | changed | The new rules written down: "The hook shows its event", "Spoken lines", and the camera rules. |
| tests/hook-preview.test.ts, tests/lines.test.ts, tests/timing-acting.test.ts | new | Tests for the new rules, using your real Great Fire plan. |

## How to put them in

1. Make a backup of your Animation folder first (copy the whole folder, or commit it in git).
2. Copy each file from this folder into the same place in your Animation folder, replacing the old one.
3. If you use the desktop app, rebuild its runtime so it uses the new code: `npm run build:runtime`
   (it uses the esbuild that's already in apps/desktop, nothing new is downloaded).

## How to test

1. Run the tests. In PowerShell, from the Animation folder:
   `Get-ChildItem tests\*.test.ts | ForEach-Object { node $_.FullName }`
   Every one should end in PASS or ok.
2. Make the London fire story again with the director (your usual way in the app, or):
   `npm run direct -- --script-file london.txt --preset facts --engine local`
3. Make the storyboard stills: `npm run make -- <job id it printed> --storyboard`
4. Look at the stills (the contact sheet):
   - The first two shots are London's streets on fire, from above and then closer, with nobody's face.
   - Thomas doesn't say "The fire will change everything" or repeat the narrator. (The log lists any line it dropped,
     starting with "dropped the spoken line".)
   - The bakery isn't burning until the words say the fire started.
   - The extra angles show people doing something, and the camera kind changes from shot to shot.
5. If it looks right, make the preview video: `npm run make -- <job id> --preview`

## What I tested and what I couldn't

Tested here: all 13 tests pass (the 10 you had and the 3 new ones). The type check shows no new errors. I also ran the
whole director stage against a stand-in for Ollama that answered with your Great Fire plan plus a made-up wrong place
name and the three bad lines from your video: the bad lines were dropped, the wrong place was caught and fixed in the
redesign, the video opened on the burning streets, and the result passed the script check.

Not tested: Blender and the real Qwen model (I can't run them here), the desktop app, and the Python render code
(I couldn't see src/blender, so I couldn't check it handles the new "preview" place, though it's built the same way as
the burning copy of a place the code already makes). The story schema library (zod) wasn't installed here, so the
schema checks ran as a stand-in. The writer stage (01-write) isn't changed: its stories still open on a face, and its
dialogue isn't checked by the new line rules yet.

# Second round: the other 12 problems from the frame-by-frame review (December 10, 2026)

The frame-by-frame review of the London fire video found 16 problems; the first round above fixed about 4. These
files fix the other 12 as far as code can. Same rule as before: copy each file into the same place in your Animation
folder. Five files and the assets folder are new to this folder: src/blender, assets, and three tests.

## What each fix does

| # | Problem in the video | What the code does now | Files |
| --- | --- | --- | --- |
| 1 | Thomas smiles at bad news | Bad-news words ("burning", "lost", "destroyed") give everyone in the shot a worried face; good news gives a happy one; plain words keep the face. Comedy plans keep their own faces. A man's worried face is now the concerned frown, not the nervous grin that read as a smile. | src/lib/scene-fixes.ts, assets/face-styles.json |
| 2 | Nobody reacts to the fire | In a burning place, people flinch, look round, cower or run; nobody nods, waves or stands about, and the background crowd runs instead of walking or chatting. | src/lib/scene-fixes.ts |
| 3 | A fireplace stands in for the oven, no apron or bread | A bakery gets a baker's brick bread oven (domed, glowing mouth, loaves on the ledge, a wooden peel). An apron the same colour as the shirt under it turns off-white so it shows. | src/lib/show-words.ts, src/blender/kit.py, assets/kit.json, src/lib/scene-fixes.ts |
| 4 | Daytime for "overnight" and "for days" | "Overnight" makes the place night. "For days" shows the fire at night first, then the day after. | src/lib/show-words.ts, src/lib/scene-fixes.ts |
| 5 | Wide brick streets for "wood, packed close" | Words about wooden houses make the street timber-framed (plaster and beams); "packed close" makes it a narrow lane with no trees. Words about brick or stone make it masonry. | src/lib/scene-fixes.ts, src/blender/town.py, src/blender/builder.py |
| 6 | The story goes backward at 0:26 | Can't be fixed in code: the narration itself says "A pie oven caught fire" after the fire has spread. The check now flags it (a warning on your own words, an error on a writer's script), so you can change that line. | src/lib/scene-fixes.ts, src/stages/03-check.ts |
| 7 | The same three angles, a push in on every shot | Stage 05 plans a camera for every shot: it stands somewhere new each time in the same place, the moves vary (hold, slide, arc, pull back), a push in comes at most once in three shots, and two people's close-ups face each other across the cut. | src/lib/camera.ts, src/stages/05-timing.ts, src/blender/render.py |
| 8 | Cuts land mid-phrase | A cut inside a beat moves to the nearest pause between words: after a comma or full stop first, then before "and" or "near", not just after "the" or "of" when another pause is close, and never past the shot-length limits. | src/stages/05-timing.ts |
| 9 | The crowd is clones that clip into each other | Each crowd group gets its own colours, and two groups in the same clothes get different hats (period hats in old eras, no t-shirts or beanies in 1666). Crowds use 5 body variants outdoors, sizes vary a little, and walkers keep clear of people standing still. | src/lib/scene-fixes.ts, src/blender/crowd.py |
| 10 | Ruins still standing; the new city looks the same | Burned streets are low walls and stumps, with only a few taller pieces left. The rebuilt city is brick and stone on wide streets, the old one wood on narrow lanes. | src/blender/builder.py, src/lib/scene-fixes.ts |
| 11 | No tower, no children for "future generations" | A named place in the words ("near the Tower of London") gets a short look at it on those words. That shot doesn't catch fire from the bakery. "Future generations" or "children" puts children, happy and waving, in the last wide shot. | src/lib/scene-fixes.ts, src/lib/show-words.ts, src/lib/story.ts, templates/story.schema.json, src/lib/hook.ts |
| 12 | Captions overlap ("imFIRE a" at 0:00, 0:35) | The two caption lines are spaced by their real sizes, and one caption ends before the next starts. | src/blender/caption_layout.py, src/blender/compose.py |

Other changed files: tests/show-words-true-fire.test.ts now expects the bread oven and the night fire.
New tests: tests/scene-fixes.test.ts, tests/camera-plan.test.ts, tests/phrase-cuts.test.ts, tests/caption_layout_test.py.

The src/blender files and the two assets files are your originals with these changes added. If you've changed any of
them since you uploaded the Animation folder, compare before you copy.

## How to test the second round

1. Run the tests (PowerShell, from the Animation folder):
   `Get-ChildItem tests\*.test.ts | ForEach-Object { node $_.FullName }`
   then `python tests\caption_layout_test.py`. Every one should end in PASS or ok.
2. Make the London fire story again, then the storyboard stills, as in steps 2 and 3 above.
3. In the stills, look for:
   - Thomas looking worried in the "left his oven burning overnight" shot, at night, with a brick bread oven and an apron you can see.
   - A shot of the Tower on "near the Tower of London".
   - Narrow wooden streets on fire at night, then low ruins, then a brick and stone city with children waving.
   - A crowd that looks different from person to person and runs from the fire.
4. Make the preview video and check: the camera stands somewhere new from shot to shot and doesn't push in every time,
   cuts fall between phrases, and captions never sit on each other.
5. The script check will warn that beat 5 tells the fire's start again. Change "A pie oven caught fire and spread to
   nearby houses" to something that moves forward, like "By morning, the flames had jumped from street to street."

## What I tested and what I couldn't (second round)

Tested here: all 16 TypeScript tests pass (your 10, the 3 from the first round, and the 3 new ones), and the caption
test passes. The type check shows no new errors in the changed files. On your Great Fire plan, the fixes give: night
in the bakery, a bread oven, Thomas worried in a shirt and off-white apron, a Tower shot, wooden narrow lanes burning
at night, a brick and stone city, children at the end, and beat 5 flagged.

Not tested: everything that only Blender can show. That's the camera moves in render.py, the captions in compose.py,
the bread oven model, the timber houses and narrow lanes, the low ruins and the crowd changes. The Python files pass a
syntax check, and the caption spacing has its own test, but I couldn't render any of it. Also untested: how the real Qwen plans work with these rules.
Still not fixed: the man's ordinary face ("man-face") can read as a smirk; it needs a new face picture.

# Third round: the pictures follow the words as they're spoken (December 11, 2026)

The first two rounds fixed the problems seen in the London video one by one. This round fixes the cause underneath
most of them: nothing tied each shot to the words heard while it's on screen. A shot only cut in on its own words
when the model remembered to say where, so the picture could be a line early or a line late, or show the King while
the narrator talked about Pip. And the checks judged every picture against its whole beat, not its own words.

## What changed, and why

| File | New or changed | What it does now |
| --- | --- | --- |
| src/lib/sync.ts | new | Matches every shot to the phrase that names what it shows (a person's name, a thing, a place, fire words for a burning place) and makes the cut land on that phrase. Two shots in the wrong order for the words are swapped. A thing the narration names that the kit has ("an old stone well", "the cannons") is put in the place, and gets a close look on its words when the beat has room. |
| src/lib/show-words.ts | changed | Runs the two new rules last, after all the others. |
| src/stages/01-direct.ts | changed | The critic now sees which words each shot plays on, and marks down a shot that shows something before or after it's said. A plan with no places or no characters is now a problem to fix, not a silent empty room or stand-in host. |
| src/stages/05-timing.ts | changed | Writes the words heard during each shot into timeline.json, and warns (in the log) when someone is named over a shot that doesn't show them. |
| src/blender/render.py | changed | The storyboard stores each still's own words (not the whole beat's) and which version of the plan it shows. |
| src/blender/check.py | changed (new here) | Two new picture checks: whoever the narrator names during a shot can actually be seen in it, and a fire the words name has its flames in the frame in at least one shot of that beat. |
| src/lib/repair.ts | changed (new here) | Smart repair knows how to fix those two: a closer or wider shot on the named person, or a view of the burning place from further out or above. |
| src/lib/look-gate.ts | new | Reads what the picture checker (the local vision model) said about the storyboard. |
| src/make.ts | changed (new here) | Before the final render, if the picture checker found a serious problem on this plan's storyboard (nobody in a shot that needs people, the view blocked, or a fire or other effect the words name missing), it stops and lists the shots. Add `--ignore-look` to render anyway, since the vision model is small and can be wrong. A preview only prints the list. |
| docs/03-base-plate-criteria.md | changed | The new rules, under "The shot plays on its words". |
| tests/sync-shots.test.ts, tests/look-gate.test.ts, tests/shot-words.test.ts, tests/repair-round3.test.ts, tests/check_helpers_test.py | new | Tests for all of the above. |

"New here" means the file wasn't in this folder before: it's your original with the change added.

## How to put them in

Same as before: back up your Animation folder, then copy every file from this folder into the same place in your
Animation folder, replacing the old one. Copy the whole folder again (the first two rounds' files are still here,
some with more changes). If you use the desktop app, run `npm run build:runtime` afterwards.

## How to test the third round

1. Run the tests (PowerShell, from the Animation folder):
   `Get-ChildItem tests\*.test.ts | ForEach-Object { node $_.FullName }`
   then `python tests\caption_layout_test.py` and `python tests\check_helpers_test.py`. Every one should end in PASS or ok.
2. Make the London fire story again:
   `npm run direct -- --script-file london.txt --preset facts --engine local`
   In the log, lines with "comes on" show where a shot now cuts in on its words, and "comes before" shows a swap.
3. Make the storyboard: `npm run make -- <job id> --storyboard`. Each still in the Check tab now lists only the
   words heard during that shot. Read each still against its own words: the person or thing named should be in it.
4. Make the preview: `npm run make -- <job id> --preview`. If the picture checker found serious problems, the log
   lists them as LOOK lines first.
5. The final render: `npm run make -- <job id>`. If it stops with "The picture check found shots that don't show the
   words", fix those shots (a note on them in the storyboard, or `--repair`) and make the storyboard again, or add
   `--ignore-look` if you think the checker is wrong.

## What I tested and what I couldn't (third round)

Tested here: all 20 TypeScript tests and both Python tests pass (your 10, the 6 from the first two rounds, and 5 new
ones, plus the caption test). The type check shows no new errors in the changed files. On your saved plans in tests/data, the new
rules add cuts where a named person comes in later in a beat (Pip sneaking in, Guard Samuel, Barnaby, "the silly
sprite") and leave everything else as it was.

Not tested: Blender and the real Qwen and vision models, which I can't run here. So the two new picture checks in
check.py, the storyboard changes in render.py, and the stop before the final render have only been checked for
mistakes in the code, not run for real. The new checks could also be too strict on some shots; if they stop a render
you think is fine, `--repair` tries to fix it, and the log names the shot.

Still not fixed in code: the man's ordinary face can read as a smirk (it needs a new face picture), and beat 5's
narration going back to the fire's start is a wording change for you. The writer stage (01-write) still doesn't use
these rules. A thing the kit doesn't have (a gingerbread house, a horse) can't be added by these rules; the director
has to build it from shapes, and nothing checks that it looks right.

# Fourth round: what the two reference Shorts do that the London video doesn't (December 11, 2026)

This round adds the 12 changes from the comparison with the two reference Shorts ("Reference Shorts vs the London
fire video"). Most of them are worked out once in stage 05, after the voice is timed, into one plan called plan4. It's
saved in timeline.json and in jobs/<id>/plan4.json. render.py and compose.py read it. A job made before this round has
no plan4, and renders exactly as before.

## What each fix does

| # | Fix | Where | What it does now |
| --- | --- | --- | --- |
| 1 | Story rules | src/lib/story-rules.ts (new), 03-check, 01-write, 01-direct | The first line must name something the camera can show in its first 10 words, and never open with "Imagine", "Did you know", "What if" or "Have you ever". One line after the opening should turn things ("But", "Suddenly", "Until"). The last line should come back to the first (a word or the place). The writer is told all this. For a story the writer made, a tease opening is an error; for your own script (site or local) these are only warnings, since your words are final. First person is allowed only when the story's "narrator" is set to a character's id; third person stays the default. |
| 2 | A shot for each thing named | src/lib/word-shots.ts (new), 05-timing | When a shot runs long and the narrator names a person, place, thing or feeling during it, the shot is split there, so a new picture comes every 0.6 to 2.5 seconds. A place name only cuts to that place if it isn't already on screen, and never back to a burning street after the fire is over. After a big event, one short reaction shot can come in. |
| 3 | Camera by purpose | src/lib/intent.ts (new), camera.ts, story.ts, story.schema.json | Every shot gets a purpose (establish, show a thing, a number, who's speaking, a reaction, power, weakness or a fall, a journey, a feeling, a reveal, the payoff). Each purpose has its own height, closeness and moves, so a low angle means power and a high one means someone small. The plan can set "intent" on a shot; otherwise it's worked out from the shot. A push in comes at most once in 4 shots, and the same move isn't used again within 3 shots. |
| 4 | Plant and payoff | src/lib/payoff.ts (new), 03-check, 05-timing, 01-direct | The director names one "planted" object. Stage 05 makes sure it's seen in the first third and again in the last third, adding a close look where the place is already on screen. A writer's story with no planted object is an error; your own script only gets a warning. |
| 5 | Numbers and place names on screen | plan4 labels, compose.py | A year ("1666") shows big in yellow. A count ("13,200 houses", "thousands of homes") shows as a counter that counts up, red when the line is about harm. A place name said aloud ("Pudding Lane") shows as a sign. They show while they're said, one at a time, above the captions. |
| 6 | Faces on the word | plan4 faces, render.py | A face changes on the word that names the feeling ("gasped", "laughed"), and a reaction shot turns from the face before to the new one on its first word. Blinks go back to the new face. Mouths still come from your talking visemes. Poses for verbs use your existing actions. |
| 7 | Effects on events | plan4 effects, src/blender/fx_sprites.py (new), compose.py | A puff when someone arrives, an impact ring on a fall or stomp, falling sparks and drifting embers at a burning place that has none of its own, a soft glow on the planted object, a red edge when the line is about danger, a white flash on the turn, and a cross-dissolve on a jump in time. The effect pictures are drawn by the app itself (no image files needed). |
| 8 | Colour and growing fire | plan4 grade and fire, render.py, compose.py | Each shot is graded by its place's time of day and mood, warmer where things burn and greyer where they've burned. The fire's lights and flames grow from 60% to 150% over the burning shots. |
| 9 | One word at a time | compose.py, src/blender/plan4_helpers.py (new) | Captions now show one word at a time, white, bold, with a thick black outline, centred about 60% down, as spoken (no capitals or colours added). To keep the old coloured two-line style, set `"captions": { "style": "channel" }` in the preset. |
| 10 | Skits | story-rules.ts, plan4 premise, compose.py | A skit with no narration puts its premise in "title_bar" ("POV: you left the oven on"). It shows in two rows at the top, about 20% down, for the whole video, and there are no word captions. A skit without one is an error. |
| 11 | Music and sounds | plan4 music and sfx, 05-timing, compose.py | The music is quiet in the setup, rises from the moment things go wrong, dips just before the turn and hits on it. It's 9 dB lower whenever someone speaks. The voice pauses 0.35 s before the turn line. Sounds are added on events: a whoosh on journeys, falls and time jumps, a puff, a bell for an alarm, a cheer on the payoff and a low hit on the turn. A sound you don't have is swapped for the nearest one you do (a puff becomes your pop, a bell your ding), or left out. You have no cheer sound yet, so none plays until you add assets/audio/sfx/cheer.wav. |
| 12 | Ending that loops | story-rules.ts, 05-timing, camera.ts | When the story's `ending.loop` is "match-first-shot", a last shot is added that shows the opening place again from the same camera, so the end runs into the start. |

New tests: tests/intent.test.ts, tests/word-shots.test.ts, tests/story-rules.test.ts, tests/plan4.test.ts,
tests/round4-timing.test.ts, tests/render_round4_test.py and tests/plan4_helpers_test.py.

## How to put them in

Same as before: back up your Animation folder, then copy every file from this folder into the same place in your
Animation folder, replacing the old one. Copy the whole folder again, since the earlier rounds' files are here too.
src/stages/01-write.ts is new here: it's your original with the story rules added to the writer's instructions. If you
use the desktop app, run `npm run build:runtime` afterwards.

## How to test the fourth round

1. Run the tests (PowerShell, from the Animation folder):
   `Get-ChildItem tests\*.test.ts | ForEach-Object { node $_.FullName }`
   then `Get-ChildItem tests\*_test.py | ForEach-Object { python $_.FullName }`. Every one should end in PASS or ok.
2. Make the London fire story again:
   `npm run direct -- --script-file london.txt --preset facts --engine local`
   The log may warn that the script has no turn, or that the ending doesn't come back to the opening. Those are only
   suggestions for your words.
3. Look at jobs/<job id>/plan4.json. On the London story it should list the year 1666, the signs PUDDING LANE and
   TOWER OF LONDON, a red THOUSANDS OF HOMES counter, the fire growing from 0.6 to 1.5, and a cross-dissolve into
   the new London.
4. Make the preview: `npm run make -- <job id> --preview`. Check that a new picture comes on each thing named, the
   captions are one white word at a time, the labels and signs show while they're said, and the music drops under
   the voice.
5. To try a skit: give a funny story no narration and a "title_bar", and check the premise stays at the top.

## What I tested and what I couldn't (fourth round)

Tested here: all 16 TypeScript tests and 4 Python tests in this folder pass (the 13 from before and 7 new ones). On your saved London plan with a
voice timed at a normal pace, the plan has 19 shots, most cuts fall between 0.9 and 2.5 seconds, and the labels,
effects, fire growth and music points come out as in step 3. compose.py's new code was run against a stand-in for
Blender's video editor, which catches mistakes in the code but not how it looks.

Not tested: Blender, Qwen and the vision model, which I can't run here. So the face changes, camera heights and
moves, growing fire, effects, colour grade, labels, captions and music in the real video have only been checked for
mistakes in the code, not seen. Each new layer is wrapped so that if it fails, it's skipped with a "plan4 ... skipped"
line in the log and the video is still made.

Not done in code: the puff and impact ring sit in the middle of the frame, not on the person (render.py doesn't
yet report where each person is on screen). Signs and counters are text on top of the picture, not objects in the
scene. Mouth shapes are your existing visemes; nothing new was added for them. The writer (01-write) won't choose
first person by itself; set "narrator" to a character's id for that. The director doesn't set "intent" on shots yet,
so it's worked out from each shot.

# Fifth round (2026-12-12): the 22 errors that stopped the final render

Your run stopped with "CHECK RESULT FAIL: 22 errors". For each one I worked out whether the scene was really wrong or
the check was reading it wrong, and fixed whichever it was.

## What changed, and why

| Error in your log | What was wrong | Fix | File |
|---|---|---|---|
| "clara's right hand can't be found to check the lantern" (7 shots) | The check was wrong. The girl body's arm pieces are named the other way round from the bones that move them: the piece called "Right Arm" is moved by the left hand bone. The check looked in "Right Arm" for the right hand and found nothing. | The arm is now found by the hand it carries, then by its name. The lantern itself was always in the right hand. This also fixes two-handed holds for girl characters. | src/blender/props.py (new here: your original with this change) |
| Three crate planks "pass into" main_tree0-1_t, 7.7 deep (set check) | The check was wrong. A street tree's leaves are separate little cards, so the tree has no closed inside. The check counted anything under the leaves as being inside the tree. | How deep one thing is inside another is now only measured against things that are closed solids. | src/blender/check.py |
| ground_main and two stall fronts "on top of each other" (shimmer) | Partly both. The stall front started 2.5 cm above the stall's foot, so its underside lay on the pavement, and the check couldn't tell which side of the merged street is the top. | The stall front now starts at the stall's foot like its posts, so it sits into the pavement. The check now knows a ground is seen from above, so an underside resting on it is hidden, while a sheet lying face up on it still counts as shimmer. | src/blender/street_props.py (new here), src/blender/check.py |
| knight-one and knight-two pass through each other (shots 5, 14, 15, 27) | The scene was wrong. Each shot put them a set distance apart, measured on their bodies only, so swords, shields and reaching arms crossed. | After everyone is posed and moved, a spacing pass looks through each shot with two or more people, finds the parts that cross and moves those two apart along the line between them, about 5 cm past touching. Anyone seated or lying stays put and the other moves. People stay inside the room and never move more than about 2 m. It writes a "SPACING moved apart" line in the log. | src/blender/render.py, src/blender/spacing.py (new) |
| knight-one's face blocked or off screen (shots 5 and 27) | The scene was wrong. The low-angle camera ignored other people when it checked for things in the way, and the over-the-shoulder camera never checked. | Both cameras now test their spot by casting rays at the face. If the other knight (or a helmet or shield) hides it, they move further aside, then try the other side, and keep the spot that shows the most face. | src/blender/render.py |
| DeprecationWarning: World.use_nodes (render.py:1631) | Our code. | Node trees are turned on only on Blender before 5.0 or when the world has none yet, so Blender 5.2 no longer warns. | src/blender/render.py |
| "Invalid driver" lines for Plane.116, .117, .118 | Not our code. The starter character rigs carry their own drivers on their Plane pieces (Subdivision and WeightedNormal settings). Copies of those pieces lose what the driver reads, so Blender says so and leaves the setting as it was. | Nothing to fix: they don't change the picture. Nothing in the app adds drivers. | none |
| "MOVE knight-two can't march cleanly in shot 14: stays put" | Only a note: there was no clear path to march along, so knight-two stands. | none | none |

New test: tests/round5_test.py.

## How to put them in

Back up your Animation folder, then copy these files into the same places in your Animation folder, replacing the
old ones:
- src/blender/check.py
- src/blender/render.py
- src/blender/props.py
- src/blender/street_props.py
- src/blender/spacing.py (new)
- tests/round5_test.py (new)

Copying the whole folder again also works. If you use the desktop app, run `npm run build:runtime` afterwards.

## How to test the fifth round

1. Run the tests as before. Every one should end in PASS or ok, including "round 5: all ok".
2. Run the same command that gave you the 22 errors.
3. In the log, look for a "SPACING moved apart" line naming the knights and their shots. CHECK RESULT should no
   longer list the lantern, the crates in the tree, the stall shimmer or the knights passing through each other.
4. If the check still stops the render, send me the CHECK RESULT part of the log. `--ignore-look` still renders
   anyway, if you only want to see the video.

## What I tested and what I couldn't (fifth round)

Tested here: all 16 TypeScript tests and 5 Python tests pass. The new test covers the arm lookup on the girl, boy
and blocky bodies, the closed-solid rule with a crate and a leaf card, the ground rule (an underside on the street
is fine, a face-up sheet still shimmers), the stall front's height, the spacing maths and the moved keyframes
staying inside the room, the camera picking a spot that shows the face, and the World setting. I read the girl and
other rigs' arm pieces from the .blend files themselves to confirm the swapped names.

Not tested: Blender itself, which I can't run here. So I haven't seen the spacing pass or the new camera spots in a
real render. How far the knights get moved depends on how they're posed in each shot, and a very wide camera may
now sit a little further aside. The Starter Man rig couldn't be read here (it's compressed), so I couldn't confirm
its arm names, but the new lookup works whichever way round they are.

## Fifth round, part 2 (2026-12-12): the voice site's "429 Rate limit or quota reached"

Your next run stopped at the voice: the Cadence Studio site answered 429 nine times, then "Voice failed".

**Whose problem it is:** both. 429 is the voice site saying "too many requests, or the account's usage is used up".
The app made it much more likely. It sent every narration line at once (four at a time), tried each one only 3 times
within 9 seconds, and threw away the lines it had already got, so every rerun asked for all of them again.

**What changed** (src/blender/voice.py, new here: your original with this change):
- Lines go to the site one at a time, 1.5 seconds apart.
- On a 429, a server error (5xx) or no connection, it waits and tries again: 5, 10, 20, 40, then 60 seconds each
  time, or however long the site's own Retry-After says, for up to 5 minutes per line. You'll see
  "VOICE waiting …" lines while it does.
- Each line is saved in jobs/<job>/voice/cadence/ as soon as it arrives. A rerun only asks for the lines that are
  still missing. New words or a new narrator voice are asked for again.
- If the site is still busy after 5 minutes, or says to come back hours later (a usage cap), it stops and tells you
  how many lines are saved and your three options:
  1. Wait a few minutes and run again.
  2. Check the usage or quota on your Cadence Studio account.
  3. Choose the local voice in Settings → Voice (free and on your computer, but a different voice).
- The waits can be changed with CADENCE_MIN_GAP and CADENCE_MAX_WAIT (seconds), if you ever need to.

(Part 3 below changes this: when the site refuses every try, the app now makes the video in the local voice.)

**Copy in:** src/blender/voice.py and tests/voice_retry_test.py. No rebuild needed: the app runs voice.py directly.

**Tested here:** tests/voice_retry_test.py stands in for the voice site. It checks the waits, Retry-After, stopping
after 5 minutes, the usage-cap message, the gap between lines, the saved lines and that a rerun asks only for the
missing ones. It needs numpy, so plain Python without numpy skips it. Run it with Blender's Python:
`& "C:\Program Files\Blender Foundation\Blender 5.2\5.2\python\bin\python.exe" tests\voice_retry_test.py`.
**Not tested:** the real Cadence Studio site, which I can't reach from here.

## Fifth round, part 3 (2026-12-12): the site still answers 429 to every try

With part 2 in place, the very first line still got "429 Rate limit or quota reached for speech synthesis" after
waiting 5, 10, 20, 40, 60 and 60 seconds. The app now sends one line at a time, so the app isn't what's being
limited: the refusal comes from the voice site, or from a speech service behind it whose limit or credits ran out.
Nothing else in voice.py makes requests.

**What changed** (src/blender/voice.py):
- The first time the site answers 429 in a run, the log shows its whole answer once: the body and any headers about
  limits (Retry-After, X-RateLimit-*, RateLimit-*, X-Quota-*) and who answered (Server, Via, CF-Ray and the like).
  Look for the line that starts "VOICE the voice site's whole answer".
- If that answer says when it resets, or says nothing is left, the app stops waiting at once instead of trying for
  minutes. Before any line has come back in a run it gives up after about 75 seconds of waiting
  (CADENCE_FIRST_WAIT, 120 by default); once one line has worked, the full 5 minutes per line still applies.
- When it gives up and the local voice is installed, it makes this video in the local voice (the channel's
  local default voice, for the whole narration so it doesn't change voice partway). You'll see "VOICE switching to
  the local voice". The lines your site did send stay saved. voice.json notes "fallback_from": "cadence".
- The next run tries your site again first. To keep the local-voice video instead, don't rerun the voice.
- To stop with the message instead of switching, set CADENCE_FALLBACK=off, or add "voice_fallback": "off" to
  config/channel.json.
- If the local voice isn't installed, it stops with the message as before.

src/stages/05-timing.ts and src/stages/01-direct.ts: when voice.json is the local stand-in, they no longer mark it
up to date, so the next run really does try your site again.

**Copy in:** src/blender/voice.py, tests/voice_retry_test.py, src/stages/05-timing.ts and src/stages/01-direct.ts.
voice.py works straight away. The two stage files need `npm run build:runtime` if you use the desktop app; without
the rebuild everything still works, but a video that switched to the local voice may keep it on later runs.

**On your site's side:** the words "Rate limit or quota reached for speech synthesis" are your site's own reply.
Its server log for one of these requests shows what it got from the speech service behind it (if it uses one),
including that service's own error. Common causes: the speech service's free-tier or daily request limit, credits
used up, or a rate limiter in the site's code keyed on the API key or the computer's address.

**Tested here:** tests/voice_retry_test.py now also checks reading the reset time from headers and JSON, the
one-time log of the whole answer, stopping at once when nothing is left, the shorter first wait, and the whole voice
stage switching to the local voice (and stopping instead when switched off or not installed). 16 TS and 6 Python
tests pass. **Not tested:** the real Cadence Studio site and the real local voice.
