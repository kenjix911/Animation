# Research: two "how to make these" tutorials

Both tutorials build these Shorts with an AI coding assistant generating every scene as
code, not with an AI video generator. They differ in the engine.

| | laSenu | Revealing Bro |
| --- | --- | --- |
| Video | [How to Make ACTUALLY Viral Roblox Shorts](https://www.youtube.com/watch?v=U62htHO08QI) (14:45, Nov 2026) | [Viral Roblox "In This Town" Shorts Without Paid Claude](https://www.youtube.com/watch?v=sY5WFOPIH_I) |
| Engine | Real Roblox Studio, driven by Claude through Studio's assistant connection | A small three.js engine imitating the Roblox look |
| Hardware | Computer that runs Studio well | Ordinary laptop |
| AI | Claude (paid) | Free models via OpenCode (DeepSeek, Nvidia, Gemini keys), switching when one runs out; Claude optional |
| Voice | Not covered | Fish Audio or ElevenLabs key |
| Format | "In this town..." narrated stories, 50-75 s | Same |
| Skill | Free on GitHub | Free, only in their Discord |

## laSenu's lessons across 7 versions (the most useful part)

- **Story decides views.** Same channel, same animation: one story got 140,000 likes,
  the next 5,500.
- Hits run 71-108 s, use names, and are never silent. A quarter silence killed v1.
- **First face in frame one.** First face at 3.6 s matched the flop pattern.
- **More is not better.** Random extras reacting late made it worse.
- **Build one lively place and travel through it** with one continuous camera move,
  instead of many cuts across empty rooms.
- **Default "player camera":** wide lens, above head height, 2+ people in frame.
  Shots with 2+ people went 0% → 44%; close-ups 70% → 7%.
- **Pros barely animate.** They pose characters and swap faces.
- Semi-transparent body parts flicker in Roblox; avoid.
- Every character gets an archetype, one strong colour, one recognisable item.
- **Render test stills first.** They caught ~20 mistakes (camera in tree tops, nights
  too dark to see faces, a black ball reflecting blue sky) before the full render.
- Feedback loop: tell the AI what feels off in plain words ("too close", "feels dead").

### Their five script rules

1. Open with a strange rule said as if it's normal.
2. A whole story: names, exact numbers, dialogue.
3. Hide small details early that pay off at the end.
4. End with a twist that flips the opening.
5. Give viewers a question to comment on.

## Revealing Bro's lessons

- three.js runs on any laptop and costs far fewer AI tokens than driving Studio or Blender.
- Keep the engine modular (characters, worlds, camera, pacing as separate parts) so any
  piece can be swapped.
- Pipeline they describe: write story → voice it → build every shot → check shots →
  render, all by the AI.
- Before installing any downloaded skill, have an AI read every file and confirm it's safe.

## How this shaped our design

- Engine: three.js (Revealing Bro) rendered through Remotion, so it runs on a Mac with no
  Studio. Roblox Studio kept as a possible later renderer.
- Process: rule book + reusable places + stills check before render (laSenu).
- The AI writes stories against a fixed vocabulary instead of improvising scenes each time,
  which is the main simplification over both tutorials.
- We copy the process, not their assets or skill files.
