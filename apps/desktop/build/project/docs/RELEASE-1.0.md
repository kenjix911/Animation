# Story Shorts 1.0 (V1)

Built 2026-12-08 overnight from 0.9.29; 1.0.1 (midday) adds the scene fixes the last tests found. Everything runs on
your own computers; online only when you choose it (your Cadence Studio site for voices, planning or ideas; YouTube
after you approve a video).

## 1.0.9 (2026-12-15, afternoon)

- **Effects drawn at their planned size**: the red vignette reddens the edges of the frame instead of showing a small
  red box in the middle of the picture; impact rings, glows, sparks and puffs are full size again. Blender 5 fits an
  overlay to the frame by setting its scale, and the video step then set the scale outright, so every effect came out
  at its tiny sprite size (found in the full video of The Uninvited Guest). Test: `tests/compose_fx_test.py`.
- Everything else as 1.0.8, Fastest included. The picture check is still 1.0.7's (the every-place fix comes later).

## 1.0.8 (2026-12-15, afternoon)

- **Render quality Fastest** (Settings → Render quality, or per video in the Render Center): Fast with 4 samples and
  no motion blur, about 40% less time than Fast (on a five-town video: about 38 min of render instead of 66). A little
  grain on hands and faces; moving arms look sharp instead of blurred. The default quality is unchanged.
- Everything else as 1.0.7. The picture check is 1.0.7's: the fix being made to it (every place's set checked, not
  only the first) comes later.
- Not tested yet on the installed app: pick Fastest in Settings and render a video.

## 1.0.7 (2026-12-15)

The first installer since the work moved to the PC. A week of changes; the newest:

- **Production packages from Cadence Studio** (📦 Open a production package, docs/15): the words, beats, cast,
  places, props and the events each beat must show come from the package, and what the studio can't show yet is
  listed as approximated or missing, never hidden.
- **Things move**: a door knob turns, a hand slides a bolt shut, someone is seen only as a shadow walking in with
  arms out, a bed sinks where someone sits, the face fills the picture for a held breath, a gasp is a gasp. The
  local director can plan these for any script.
- **Make it for that audience**: a package rated older than its preset (16+ on the kids' scary preset) can be made
  for its own audience, one video at a time; the kids' limits are lifted for that video only, and it must never be
  uploaded as made for kids.
- **The picture checker** knows that an extreme close-up fills the frame and that a shadow is the subject, so it no
  longer stops the render for those.
- **Render speed, measured on the PC** (a 60-second video in five towns and a cellar, Fast): 79 min in Blender, from
  about 95. Videos are 24 frames a second instead of 30 (a fifth fewer frames). One Blender renders instead of two:
  two at once each took twice as long and filled the 8 GB card. Building the scene takes 5.7 min (was 7.5) and the
  picture check 6.9 (was about 10), with the same scene and the same report. Towns had lost shadows (the shadow
  buffer was full); they have them again, at the same speed. Fixed: a third of the trees in every town were sized as
  if the buildings beside them weren't there. 20 minutes a video needs a look trade-off you choose (docs/HANDOFF-PC.md
  item 1, `docs/render-tradeoffs-2026-12-15.jpg`).
- Not tested yet on the installed app: install it, open a package, plan, storyboard, render.

## 1.0.6 (2026-12-08, night)

(This entry was rewritten on 2026-12-09 from the PC handoff notes: the PC's copy of the file was overwritten.)

- **Renders take hours**: shadows were two thirds of every frame. Every lamp, window, fill and rim light cast its own,
  and the flames, sparks and smoke were drawn again into each of them. Now only the key light, the sun and the three
  lamps or fires that light the stage most cast shadows, and effects cast none. Measured on the Mac (a manor with
  three fires, full size): Standard 10.1 → 4.8 s a frame (2.1 times faster, the picture the same), the quick preview
  0.83 → 0.69 s.
- **Render quality Fast** (Settings): 8 samples, 2.8 s a frame there, 3.7 times the old Standard.
- **The time left came out double**: the speed counted only one Blender's frames while two render together on a
  strong PC. It now counts every Blender's.
- Not yet measured on the PC.

## 1.0.5 (2026-12-08, evening)

- **A finished storyboard looked stuck on "Render frames"**: it wasn't rendering. The storyboard was done and
  waiting for you, but its last still left the "Render frames" step marked as running, and the page said
  "Finished". Now the job says **Storyboard ready** (in the library and on the Dashboard under "Needs you"), the
  Pipeline page says nothing is rendering, with **Open the storyboard** and **▶ Render the video**, the render steps
  show "after the storyboard", and the picture shows the storyboard's first shot. Jobs made with 1.0.4 show this too.
- The picture checker after a storyboard needs the vision model (gemma3:4b, about 3.3 GB) on the PC: Settings →
  Local AI → Vision model → Download. Without it the storyboard is still fine; only the checker's notes are missing.

## 1.0.4 (2026-12-08, evening)

- **"Plan the video" with your site stopped at once**: "got status: INVALID_ARGUMENT". That's Google's model behind
  your site refusing the request itself (most likely the site's fallback model, which takes less than its first
  choice). The app now asks again with a simpler answer shape (it trims and counts what comes back itself), then once
  more after a pause, and keeps the simpler shape for the rest of that plan. If your site still refuses three times,
  the message says so and how to let your local AI plan instead. Tested with a stand-in that refuses the way Gemini
  did; not yet against the live site.

## 1.0.3 (2026-12-08, evening)

- **"Plan the video" with your site stopped**: "(mb.says ?? []).slice is not a function". Your site's model (Gemini)
  gave a spoken line as one item instead of a list of one. Every answer from your site is now fitted to the shape the
  app asked for before it's read (lists, single items, "Name: line", numbers as text), so a near-miss in shape no
  longer stops a plan. Tested with a stand-in for your site answering in those wrong shapes: the plan passes, the
  spoken line kept. Not yet tested against the live site.

## 1.0.2 (2026-12-08, afternoon)

- **"Make this video" with your site writing**: the narration failed with "Field 'system' is required". The Idea Lab
  sent the narration as one message with no system part, which your site refuses. Now it sends the instructions as
  the system message and the idea as the user's (tested against a stand-in that enforces the same rule; not against
  the live site). The live view also said "qwen3:8b (offline)" while your site was writing: it now names the list's
  own writer.
- **Doors that open**: a door in a room is a real doorway with a lit hall behind it, its leaf on a hinge. Someone who
  walks in comes through it; someone who walks out goes through it, and it swings open before they reach it. A room
  where someone walks in or out gets a door in its back wall if the plan didn't give it one.
- **Burned rooms** stand in burned land (a high shot looked over the broken walls into nothing).
- **The app has its own icon** (it was Electron's default).
- Tested on the Mac: a room where one person walks in and another walks out (the door seen swinging open, both
  through it, check passes), the same room burned (passes), the saved scary story whose manor house has a door in its
  plan (now a real doorway, passes), the two saved Great Fire plans with burned rooms (pass), the app's self-test (all
  16 screens), and the icon read back out of the built .exe.

## Test first on the PC

1. **Make a video from an idea** (Idea Lab → Make this video) and **plan a pasted script** (Library → New video). The
   live view now always shows who is working ("qwen3:8b on this computer"), when it was last heard from, and a plain
   warning after two quiet minutes. Both were broken: see "Fixed" below.
2. **Render one video to the end at Standard** and watch the MP4: the last unchecked item of the reliability phase.
3. **One shot at Maximum quality** (Settings → Render quality): the first Cycles render on a computer spends several
   minutes preparing the graphics card before frame 1 (once). Note how long a frame takes after that.
4. **A funny and a facts video**: the two kinds whose overnight runs were fixed but not run again end to end.
5. **Cancel** something halfway (a story, ideas, a download) and **launch the app twice**: Setup should not ask to
   reinstall Ollama or the model.

## Fixed since 0.9.28

- **1.0.1, scenes**: things set in front of a street's buildings stood inside them; a burned room's walls broke with
  holes and overlapping tops (a clock's dial cut at two heights); the check called the real sky over a roofless room
  "empty frame"; a room's skirting lay flush on the floor. All found by the tests below, fixed, and re-checked.
- **"Make this video" / "Plan the video" showed nothing**: the status sent to the window carried the running process,
  which can't be sent, so every progress check failed. The plan ran unseen.
- **Plans with a fire indoors always failed**: a fix-up rule kept reporting the fire it had already added ("the
  bakery burns"), so the director's plan never passed. Every saved story is now tested to settle in one pass. The
  same script that failed passes: 3 places, 8 shots, 0 problems.
- **AI during a render** no longer runs on the processor alone (an hour a plan); it shares the graphics card.
- **Setup reinstalling Ollama and the model on every launch**: it now looks for them on disk and wakes Ollama.
- **A plan dropped after 5 minutes of the model reading** ("fetch failed"): the local model's answer is now read
  over a plain connection with no time limit on the first word (a long brief on a busy computer can take longer).
- **Scary videos refused for length** ("57 s is outside 60-90 s"): the voice decides the length and the format
  follows it; the Idea Lab aims inside a real format (a scary idea at 45 s is written for 60 s).
- **A plan with nobody on screen stopped the render**: shots made for people get the people the words name (or the
  lead); a close-up of no one is filmed as a view of the place.
- **Two-shots**: the pair stands apart by their own widths (they passed through each other) and keeps their sides.
- **Bald heads**: a look the plan half-filled gets hair (and a beard when it named a beard colour).

## New in 1.0 (since 0.9.26)

- **World scale fitted to the characters**: the avatars' legs are half a real person's, so seats are 0.21 m high
  (sitters' feet on the floor; before, they hung 0.6 m up), tables 0.72 m, counters 0.9 m, beds 0.32 m, fridges,
  lockers, wardrobes and doors to a 1.82 m person. Sitters' thighs rest on the cushion. Benches and school desks face
  their tables. Beds in built rooms are somewhere to sleep. The visual check warns if a sitter's feet don't reach.
- **Talking mouths with real shapes**: open for "a", wide with teeth for "e/i", round for "o", shut for "m/b/p",
  teeth on the lip for "f/v", timed to each word. More spoken lines: history up to 5, scary 4, facts 3.
- **Idea Lab**: written by this computer or your site, 1-20 ideas at a time.
- **Timeline** (every shot, voice waveform, word and sound on one ruler; drag a cut between two shots) and
  **Director view** (what the director imagined for each beat, the critic's scores, re-plan one beat).
- **Smart scene repair**, **Dashboard**, **Story / Cast / Places editors** (with a locker of saved characters and
  places), **Render Center** (queue and history), **Cancel everywhere**, **hardware monitor**, **render quality**
  (Standard / High / Maximum), **four looks** (Premium Glass, Dark Studio, Minimal, Cinematic), **one-shot edits**
  that re-render only that shot, **continuity guardian**.

## Tested overnight on the Mac

- The director's plans pass again: the script that failed ("a fire in a bakery") passes, 3 places, 8 shots.
- Mouth shapes: the baker's and the mayor's lines rendered frame by frame, open, wide, round and shut as they speak.
- Smart repair for real: a history video's check found 4 clashes; one round of repair fixed them, the check passed.
- One-shot editing: a changed shot re-rendered only its beat's 202 frames, the other 1,571 kept.
- Two-shots space their pair by width and keep each on their side; half-filled looks get hair and beards.
- Five test projects, one per kind, from idea to check (the Mac ran them one at a time: run together, Blender, the
  story model and the vision model filled its 8 GB and stalled it):
  1. **History** (The Siege of Masada): idea, voice, plan, storyboard (4 clashes), smart repair (1 round), check
     passed, preview made (1,773 frames), then a one-beat edit re-planned only that beat.
  2. **Scary** (The Clockwork Echo): plan passed; the storyboard first stopped on the length (57 s) and on a close-up
     of nobody, both fixed; then the check passed (0 problems) and the look scored 7.4/10. No preview made.
  3. **Funny** (The Royal Pudding Panic): the plan dropped after 30 minutes ("fetch failed"), fixed. **Not re-run.**
  4. **Facts** (The Great Fire of London): the plan was refused for a missing source link, fixed (facts to check with
     search links, in the Story tab). **Not re-run.**
  5. **Pasted script**: plan passed; the check found a room's skirting lying flush on the floor, fixed; check passed.
- A fresh plan of a fire in a bakery (3 places, 8 shots) passed; its check then found three things, all fixed, and
  now passes (0 problems): a counter and a chair stood inside the bakery's front (a street building's steps and bays
  reach past its plot line); in the burned mayor's office the walls' broken tops lay on each other in the corners and
  a clock's dial was cut at two heights, and a wall broke with holes above its window; and the check called the real
  sky over a roofless room "empty frame". Two more saved stories re-checked after these changes, both pass: another
  Great Fire plan with a burned room, a ruined street and ruined land, and one with two ordinary streets.

## Not in 1.0

- **Places burned too early**: the director can mark a place "burned" (a gutted ruin) from its first shot, before the
  words say it burned. The fresh bakery plan showed Pudding Lane gutted on "a small fire started" and the mayor's
  office in ruins while he's woken. Until a rule catches it, change the place's state in the Places tab (or re-plan
  that beat). The fix needs care: a new rule would fail the check of plans already saved.
- Doors in outdoor buildings (shop and house fronts) are still painted on; only rooms have doors that open. A walk
  in or out still comes from the side when no door is free (someone stands in the way), and a door on a side wall is
  mostly outside a vertical frame.
- Body proportions: the world was fitted to your rigs as they are (your call if you want longer legs).
- A Mac-to-PC test and an offline test with the network unplugged need both computers.
