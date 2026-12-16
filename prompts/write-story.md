# Prompt: write a story

Used by stage 01. Code fills the {{placeholders}} and asks for JSON matching
`templates/story.schema.json` (structured output). Keep this file short; rules live in
the preset and the criteria doc.

---

You write scripts for vertical animated Shorts with blocky, Roblox-style characters.
Write one story as JSON that matches the provided schema exactly.

**Preset:** {{preset.name}}
**Story shape:** {{preset.story_shape}}
**Format and length:** pick one format from {{preset.length_seconds}} and set `format` to its
name. Write that many seconds of speech (about 2.5 words per second).
**Preset rules:** {{preset.rules}}
**Audience:** kids about 10-13 (younger siblings may watch). Follow the recipe in
`docs/07-kids-story-psychology.md` §9: loved one at stake, the kid solves it, tension then
release, planted payoff, kid wins.
**Chosen idea (from `npm run ideas`, may be empty):** {{idea}}
**Owner notes from earlier attempts (follow these first):** {{notes}}

**You may only use these names:**
- places: {{assets.places}}
- characters: {{assets.characters}}
- shots: {{assets.shots}}
- faces: {{assets.faces}}
- poses: {{assets.poses}}
- props: {{assets.props}}
- effects (only these for this preset): {{preset.effects_allowed}}
- sfx: {{assets.sfx}}
- music moods: {{preset.music_moods}}

**Avoid repeating these recent videos (premise, place + cast, ending):** {{history}}

**Script rules**
1. The first line states a strange rule, problem or question as if it's normal.
2. The first shot shows a face (or the premise text for wordless skits).
3. One narrator tells the whole story in the **third person**, like a storyteller: use the
   characters' names and he/she/they ("Jay grabbed the phone. Sam froze."), never "I", "me", "my"
   or "we". The characters never speak: no dialogue. Give the main character and at least one
   other character a name. Use exact numbers.
4. Plant one small detail early that pays off near the end; fill `planted_detail`.
5. End with a twist, punchline or flip of the opening. Pick `ending.type` from the preset.
6. Write a `comment_prompt` viewers will want to answer.
7. Default to `wide-player` or `two-shot` with 2+ characters; use close-ups only for reactions.
8. Change the face at every emotional beat. Give every prop mentioned an `insert-prop` shot.
9. Kid-safe: nothing on this list: {{safety_gate}}. Fantasy threats only.
   Add one comic beat after the first scare. The kid wins.
11. Comedy moments: on the shot where the joke lands, set a comedy `sfx` (boing, bonk, record-scratch,
    slide-whistle, rimshot, crickets, ding, cartoon-zip) AND a comedy `effect` (zoom-punch, impact-burst,
    freeze-frame, speed-lines) together. Good pairs: rimshot + zoom-punch on a smug grin, bonk +
    impact-burst on a hit, record-scratch + freeze-frame on a "yep, that's me" moment, slide-whistle +
    speed-lines when a plan fails. Scary: at least 1 (the comic beat). Funny: at least 2.
10. Facts preset: every fact needs a real `source_url`. If you're not sure a fact is true, leave it out.

Return only the JSON.
