---
name: project-director-brain
description: Owner wants the director to think like a whole film crew and every public place full of people; each shot must show what its line says
metadata:
  node_type: memory
  type: project
  originSessionId: 03a41c79-6254-4cd5-a39c-3c673d49c0fd
  modified: 2026-12-02T23:34:12.983Z
---

On 2026-11-30 the owner watched the first full history video. It had a grass field for "flames engulfed the archives", characters stomping, and a face close-up for "the library was ash". Their verdict: the animation must show what the narration says, like a movie.

What they want:
- **Wild but on-story.** The director should think freely as director, cinematographer, editor and production designer, but every shot must stay tied to the story.
- **Cinematic staging.** Example: "vanished into the Russian wilderness" means running into a deep snowy forest that fog swallows, not a thin wood where he stays visible.
- **Crowded places.** Public places are full of extras doing real things (soldiers, fleeing civilians, passers-by). Never just the named characters, unless the scene is a small room.

**Why:** they called the narration and captions fine, but said the visuals ruined the video "to the point of no return".

**How to apply:**
- Plan in passes: free treatment → shot list → separate critic.
- Build cinematic "moments" in code, so quality doesn't depend on the model knowing film tricks.
- Add crowds by default.
- Log what the AI wanted but the app couldn't build.

**Plan the owner approved (2026-11-30), in order:**
1. Quick fixes. Done the same day: captions, beards around the mouth, human scale, no comedy sounds in history.
2. Director brain. Done the same day: three passes, film shots, story actions, wishes.
3. Effects, crowds and props. Built 2026-12-02 (atmos.py, props.py, crowd.py, vanish fog).
4. Storyboard preview in the app. Built 2026-12-02: the Storyboard tab, redesign from notes.
5. An AI Studio prompt for the site's storyboard. Written 2026-12-02 (docs/12); the owner still has to paste it, and it's untested against the real site.

The owner also clarified that not everyone needs a beard.

Related: [[project-any-setting]], [[feedback-show-live-progress]]
