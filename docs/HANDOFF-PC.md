# Handoff: carrying on from the Windows PC (2026-12-08)

Until now Claude worked on the owner's Mac (`/Users/kenji/Desktop/Animation`) and sent Windows installers over the
home network. From here the work happens on the PC (RTX 3060 Ti, 8 GB; 34 GB RAM), so renders, the app and the
installer can be tested where they run. This note is what the new session needs; read CLAUDE.md first, then
`docs/13-overhaul.md` and `docs/RELEASE-1.0.md` (what each version changed and what was and wasn't tested).

## Setting up the PC (once)

1. Unzip the package to its own folder, e.g. `C:\Users\Kenji\Desktop\Animation` (not over
   `C:\Users\Kenji\Downloads\Animation`: that's the installed app's project folder, with the owner's jobs and videos).
2. Node 24 LTS (nodejs.org): the pipeline runs its .ts files directly (`node src\make.ts`), which needs Node 23.6 or
   newer (the Mac had 26). Then in the project: `npm ci`, and in `apps\desktop`: `npm ci`.
3. Blender 5.x is already installed (the app found it: 5.2.3), Ollama too (qwen3:8b). The vision model for the
   picture checker (gemma3:4b) isn't yet: the app's Settings → Local AI → Vision model → Download.
   Ollama runs with `OLLAMA_KV_CACHE_TYPE=q8_0` (a user environment variable, set 2026-12-08 with the owner's OK):
   without it qwen3:8b's 16k context spills off the 8 GB card and a plan takes 45 min instead of a few.
4. The photo textures (Poly Haven, CC0) live in `cache\polyhaven`: not in the package (1 GB). The app's Setup
   downloads them, or `npm run assets`. Without them the places build with plain colours.
5. Claude's notes from the Mac are in `claude-memory\` in this package: save them as this project's memories (they
   were in `~/.claude/projects/-Users-kenji-Desktop-Animation/memory/`). `reference-installer-download-link.md` was
   about sending installers from the Mac; on the PC it no longer applies.

## Building and testing on the PC

- The installer: `npm run app:win` (root) → `apps\desktop\release\Story Shorts Setup <version>.exe`. Bump
  `apps\desktop\package.json` "version" first. Code signing is off (`signExecutable: false`); the icon and the app's
  details are written into the .exe (`build-res\icon.png`, drawn by `apps\desktop\scripts\make-icon.py`).
- The app's self-test: in `apps\desktop`, `npm run build`, then `set SS_SHOTS=1&& npx electron .` (`npm run shots`
  uses the Unix form) screenshots all 16 screens into `cache\app-shots` and checks the status calls.
- A job: `node src\make.ts <jobId> --check-only` (visual check), `--storyboard`, `--preview`, `--quality fast|standard`.
  Always Blender with `--background --python-exit-code 1`.
- Render speed: `tools\profile-render.py` times every part of a frame on a real story (see its header). Run it on
  the owner's library job to see where a PC frame's time goes.
- **The working project is also the installed app's project folder** (`C:\Users\Kenji\Downloads\Animation`). On
  2026-12-09 12:47 the installed 1.0.5 app saw `project-version.txt` differ from its own and copied its 1.0.5 files
  over `src\blender`, `assets`, `docs`, `templates`, `prompts` and `runtime`. A day's changes were rebuilt from the
  session's records and checked against them: every recorded read of those files, and the compiled caches. One thing
  couldn't be recovered word for word: the 1.0.6 entry in `docs\RELEASE-1.0.md`, rewritten from these notes. The app now leaves a
  folder that holds `apps\desktop\package.json` alone (`ensureProject` in `main.ts`), but only installers built after
  2026-12-09 have that. Until one is installed, leave `project-version.txt` as it is.
  On 2026-12-15 at 15:49 the folder's whole contents went to the Recycle Bin (cause not known; the 1.0.9 installer had
  been moved into the folder itself). The newly installed 1.0.9 app then found it empty and filled it with its bundle;
  the guard can't help once `apps\` is gone. Everything was restored from the Recycle Bin with the owner's OK, and the
  app's bundle is kept aside in `Downloads\Animation-app-copy-2026-12-15`. **Never clear this folder to reinstall:**
  install over it; the app leaves a source checkout alone. If it looks wiped, look in the Recycle Bin first.

## Where things stand (1.0.6 is the last installer)

Open, in the order the owner cares:

1. **Render time: the owner needs about 20 minutes a video.** Measured on the PC 2026-12-15 (docs/14, "Measured
   again on a five-town video"): "The Marching Statues of 1760" (five towns and a cellar, 60 s) at 24 fps (owner,
   2026-12-14), Fast, one Blender: build 5.7 min, check 6.9, render 66 (2.75 s a frame), 79 min in Blender. Done:
   24 fps; build and check about a third faster (the same scene and report); one Blender instead of two (two were
   slower on the 8 GB card: `RENDER_WORKERS` in `apps/desktop/src/main/main.ts`); a 1 GB shadow pool (towns had
   lost shadows). In the 1.0.7 installer (built 2026-12-15).
   **The owner's choice, open:** settings that keep the look save at most 10%. Four that change it a little (4
   samples instead of 8, no motion blur, no raytracing, 75% size scaled up): 4 samples and no blur bring this
   video's render to about 38 min, all four to about 31 (Blender in all about 44 min); a one- or two-room video to
   about 20 min. Picture: `docs/render-tradeoffs-2026-12-15.jpg`. 75% size also lowers 1080x1920 (needs the
   owner's OK). 2026-12-15: the owner asked for 4 samples and no blur as an option: Settings → Render quality →
   Fastest (`--quality fastest`, `render.QUALITY`). In the 1.0.8 installer.
2. **Your site, live**: three fixes tested only against stand-ins (the real key is in the Credential Manager):
   the narration's system message (1.0.2), answers fitted to the schema (`site.conform`, 1.0.3), and asking again
   with a plain schema when Gemini answers INVALID_ARGUMENT (1.0.4). Plan one script with the site and watch the log.
3. ~~**Places burned too early**~~ (fixed 2026-12-08: `show-words.ts`, `tests/burned-too-early.test.ts`): the director can mark a place "burned" from its first shot, before the words say it
   burned. A show-the-words rule should fix it, with the saved plans updated rather than failing their check.
4. Funny and facts videos: planned locally end to end on 2026-12-09 (the Lab's "Royal Pudding Panic" and "Great Fire
   of London (Baker's Secret)", qwen3:8b, 8.7 and 5.7 min). Both passed the check but not the sound-off test; each fault
   is now a rule with a test (`tests/show-words-funny.test.ts`, `tests/show-words-facts.test.ts`, docs/03). Notes in
   docs/14. Both made as Fast videos the same day: funny 38.5 min, facts 99 min. Watched sound-off, the funny one
   reads, and the facts fire didn't (the town's facade flames were 15-40 m up; a spark landing wasn't a fire), so
   more rules followed (docs/14, "watched with the sound off"). The facts script is mostly invented (a twelve-year-old
   Thomas, an oil lamp, a guard): don't approve it as facts. Made again with those rules (facts 135 min): the fire
   reads, but the first 15 s were one picture (timing's angles went wide, close, wide, close), and redoing the angles
   dropped what the rules had put on them (the fire's cut, Thomas's shocked face, the funny jokes). Angles now rotate,
   and the rules work on planned shots only (docs/14, "The facts video again"). The funny video's third make (32.7
   min) added more: its ending showed Barnaby for a line about Pip ("the silly sprite"), Pip and Barnaby both read
   orange, the hall's crowd stood out of every tall frame, and two people "read" with nothing in their hands (docs/14,
   "The funny video again"; all rules with tests now). Made again (facts 149 min, funny 36 min), both read with the
   sound off; the last faults, all fixed with tests or visual checks (docs/14, "third time" and "fifth time"): the
   facts video opened on an empty street (a walk across a still wide shot: now a tracking shot), the added views of
   the place lost people off their edge (check.py `framing`), the burning street's crowd was off screen and, once on
   it, headless (a Blender 5 parent change: check.py `detached`), the guard didn't give his order, and the funny
   video's shots ran against the words' order. Made once more with every rule (2026-12-09): the true facts video
   (`jobs/the-great-fire-of-london-baker-s-sec-2`) passed its check but failed sound-off (a bakery like a library,
   the spread kept indoors, "brick and stone" a grassy field, a Post Office in 1666, a saved ghost object in the
   bakery): all fixed with tests (docs/14, "The true Great Fire video"); made again 2026-12-09/10 and it reads (four
   smaller faults fixed and seen). Left: b2's oven close-up comes on "In September 1666"; fixed in code, not rendered. The
   funny video was made again (the nutmeg pour seen, the joke on Pip) and reads; its chariot is still never shown.
5. **Towns render slowly**: about 2.7 s a frame at Fast before anything burns and 3.7 s with the street on fire,
   against about 1.1 s for rooms (the town is 254 building plots and about 140 trees); about 4 s with the crowd on
   screen (the facts video: 1750 frames, about 2 hours at Fast). Since 2026-12-09 a frame draws only its own place
   (docs/03, "Render time"); measured again 2026-12-15 on five towns and a cellar (docs/14, "Measured again on a
   five-town video"): day plaza 2.2 s, night plaza with its crowd 2.5-2.9 s, burning plaza 3.8 s, cellar 1.7 s.
   What's left of a town frame is the card's own drawing (shadows about a third). Settings that keep the look save
   at most 10%; the rest is the owner's call (item 1).
6. Maximum quality (Cycles) timed on the PC 2026-12-09 (`tools/profile-render.py`, Blackwood, OptiX, 96 samples,
   denoised): about 49 s a frame after a 4-minute first frame, so about 9 hours for Blackwood's 665 frames (Fast is
   about 1.1 s a frame in a room). Maximum is for one special video, not every day. The offline test: the facts video
   made again with every connection logged (`scratchpad/net-facts.log` that day); a Mac-to-PC test is still to do.
7. Doors: rooms have doors that open (1.0.2). A street's own building (the story's hero, across the junction) now has
   a front door that opens too, with a lit hall behind it (`builder._street_door`, 2026-12-09). The first test
   (11 stills of the bakery) built it, but nobody used it: a street's walking area stopped 1.5 m short of the
   door's step, so every path through it was refused. Paths to that door may now go back to its step
   (`render.plan_move`). The second test (the street beat, 11 stills) used it: Thomas comes out of the bakery's door,
   check passed. Still to do: the door is never seen, because from a far door the walker starts partway along, the
   door open behind him, outside a tracking shot. That walk also showed the last-step bug (Thomas folded in half),
   fixed (docs/14). A shot that opens on the door itself would make the door count on screen.
8. **Cadence production packages** (2026-12-15, `docs/15-production-packages.md`): New video → 📦 Open a production
   package, or `npm run import -- <bundle.json>`. Read by a versioned adapter (`src/lib/production.ts`, cadence.production.v1),
   checked (references, words, version), planned from the package's own beats, cast, props and must-see events, with
   a trace in `jobs/<id>/production.json`. The first export ("The Uninvited Guest") is for 16+ and about an intruder: it
   doesn't fit the kids' scary preset (its safety gate rules out intruders). The owner chose (2026-12-15) to make it for
   its own audience: its story.json has `"audience": "16+"` (docs/15 "Its own audience"); never upload it as made for kids.
   Since 2026-12-15 its door knob turns; the occupant's own hand slides the bolt (`shot.hand`); the figure is seen only
   as its long shadow, walking in with its arms out (`shot.shadow`); the face gets an extreme close-up, edge to edge
   (intent `eyes`), and the eyes dart (`look-around`); the breath is held and let out (`hold-breath`), the gasp is a gasp
   (`gasp`); the mattress sinks at the foot, lit across from the door, filmed from the foot of the bed (object move
   `sink`). All in `src/blender/motion.py` (+ small hooks in render.py, avatar.py, acting.py); trace: 13 planned,
   3 approximated (one eye alone, and the POV over the duvet: not built), 0 missing. The director (`01-direct.ts`, scripts and packages) can plan all of these too
   (`move`, `hand`, `shadow_of`, `eyes` per shot, checked against the place and the shot); the preset writer can't (its
   ready-made places have no door and bed objects). Not built: a hand on a door knob, trembling hands, a POV shot.
   Nothing is approved or uploaded; voiced only with Kokoro (no Cadence voice used). The picture checker (gemma3:4b,
   pulled on the PC 2026-12-15) passes its storyboard: 0 of 25 stills need work, average 7.2/10, once it was told an
   extreme close-up fills the frame and a shadow is the subject (`onPurpose` in `04-look.ts`). Installer 1.0.7
   (2026-12-15, `apps\desktop\release\Story Shorts Setup 1.0.7.exe`) has all of this and the "Make it for that
   audience" box; not yet installed or tried as the installed app. Its full video (2026-12-15, Standard, 918 frames,
   about 20 min with the build and check; picture check 0/0) showed an old bug: every overlay effect was drawn at its
   sprite's pixel size (Blender 5 fits a strip by its scale, compose set the scale outright), so the red vignette was
   a small red box mid-frame. Fixed in `compose.py` (`fit`), test `tests/compose_fx_test.py`; the video was composed
   again from its frames. Installer 1.0.9 (2026-12-15 15:43) has the fix, Fastest and 1.0.7's tested
   check.py (the every-place check.py was still being edited); not yet installed or run.

## The owner's standing rules (verbatim where quoted)

- "Restrict the Windows Firewall rule to the trusted private network and, where practical, the Mac's address."
  "Do not expose port 11434 publicly." "Never create router port-forwarding rules." "Do not enable public tunnels."
- "Do not send requests to cloud inference endpoints." "Never require Ollama cloud sign-in." The owner's own
  Cadence Studio site is the exception, opt-in (voices, planning, ideas).
- "No paid services should be introduced without my explicit approval." "All model downloads, third-party
  dependencies, and asset libraries must be evaluated for licensing."
- "Do not disable the validation. Fix the actual cause." "Do not claim a feature is finished without testing it."
- Nothing is uploaded without a human approve. No Roblox logos or the word "Roblox" in titles or thumbnails. The
  YouTube login and the site key never get logged, read or committed. Ask before downloading files.
- How the owner likes to work: every long step shows live progress in the app; run long jobs in the background and
  keep working; click through the app's screens before building an installer; fix outputs in code, not by
  regenerating; say plainly what was and wasn't verified.
