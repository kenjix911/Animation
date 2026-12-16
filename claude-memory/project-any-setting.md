---
name: project-any-setting
description: Owner wants literally any setting and costume built from scratch from the script (site ideas), not a fixed list of places
metadata:
  type: project
---

Owner (2026-11-30): the software must build literally ANY setting the script needs (elevator, airport, bathroom, caverns, a river...), from scratch, plus characters' clothes, faces and features. Ideas and scripts come from the owner's site (its idea generator makes the settings). A fixed list of places was a misunderstanding: the owner said so.

Built: scripts are pasted into the app ("Script from my site"). 01-direct.ts splits the words (never changed). The site's Gemini (/api/v1/generate, same key as the voice) writes a scene plan, with the local model as the fallback. builder.py, kit.py and costume.py build it, several locations per video (docs/11-scene-plans.md). The owner chose the history preset as 13+ PG (2026-11-30).

**Why:** a video whose shots didn't match the narration (zooming on a shoe) made the owner want scenes built for each story.

**How to apply:** grow the kit (assets/kit.json + a maker in kit.py + the kit sweep) rather than adding fixed places. Never put haze on the world: in EEVEE it kills sun and sky light. The kitchen etc. come from the kit now, not as separate place modules. Related: [[feedback-show-live-progress]]

2026-12-03: asked about ready-made places, the owner chose custom places made for each story ("custom and unique would bring better quality and connection with the story"). Agreed approach: better era building parts (shopfronts with painted names, taverns, workshops with glowing ovens, churches, timber/brick/stone by era) that the director combines uniquely per story, plus story objects and code-side set dressing, never fixed pre-made sets.

2026-12-03 (later): the owner judged even the era buildings "so plain … like mobile games" and decided: places and buildings drop the Roblox look entirely and aim for realism; only the avatars stay Roblox. References they sent: an arched Mediterranean villa with balustrades and columns, a brownstone café street (recessed windows with blinds, awnings, stoop lamps), a farm/medieval prop set, a stylised village, and a detailed classical facade. Direction: real scale (1 m = 2.78 units), real openings cut into walls, mouldings, weathered materials, sun-and-sky lighting (src/blender/arch.py).


2026-12-03 (later): the owner reviews places like a location scout and flags anything unreal: floating parts, open sides, trees not in pits, no streets, uniform windows, and finally "the ends of the streets you can see the void … fully enclose the location". Standard now: a place is a whole neighbourhood closed on every side (src/blender/town.py: ring of streets, T-junctions with buildings across every street end, blocks built all round, skyline, hills), and nothing passes through anything (trees pruned to clear awnings and balconies). Check new places from every street's end and from above, not just the hero view.
