// Production packages from Cadence Studio (src/lib/production.ts, docs/15). Checked against the real export the owner
// sent (2026-12-15, "The Uninvited Guest"): it reads, every reference resolves, the beats are the narration word for
// word, and what the studio can't show yet is said, not hidden. A broken package is refused with a reason, a newer
// version is refused, and two unrelated packages read one after the other share nothing.
// Run: node tests/production-import.test.ts
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { adoptPackage, applyProduction, beatProp, propObject, directorVision, mustShow, readProduction, traceProduction } from "../src/lib/production.ts";
import { spoken } from "../src/lib/story.ts";

const load = (f: string) => JSON.parse(readFileSync(new URL(`./data/cadence/${f}`, import.meta.url), "utf8"));
const audience = (p: string) => (p === "history" ? "13+" : "kids 10-13");
const guest = load("the-uninvited-guest.bundle.json");

// ---- the real export
const r = readProduction(guest, audience);
assert.deepEqual(r.errors, [], "the real Cadence export reads without errors");
const p = r.production!;
assert.equal(p.preset, "scary");
assert.equal(p.production_id, "prod_story-1797310053140-652792_350cf0d12f");
assert.equal(p.source.package_schema, "cadence.production.v1");
assert.deepEqual(p.beats.map((b) => b.id), ["b1", "b2", "b3", "b4", "b5", "b6", "b7", "b8"], "one beat per package beat, in order");
assert.deepEqual(p.beats.map((b) => b.source_id), ["beat_1", "beat_2", "beat_3", "beat_4", "beat_5", "beat_6", "beat_7", "beat_8"], "each beat keeps its package id");
assert.equal(spoken(p.beats.map((b) => b.text).join(" ")), spoken(p.narration.script), "the beats are the narration, word for word");
assert.equal(p.narration.timing, "estimated", "Cadence's timings are estimates: the app's own voice sets the length");
// the audience: the package says 16+, the channel's scary videos are for kids 10-13
assert.ok(r.warnings.some((w) => /16\+/.test(w) && /10-13/.test(w)), "the audience mismatch is said out loud");
assert.equal(p.audience.min_age, 16);
// the cast: the intruder is never shown in full
assert.deepEqual(p.characters.map((c) => [c.id, c.shown_as]), [["occupant", "full"], ["intruder", "silhouette"]]);
// the props become what the kit builds
const prop = (id: string) => p.props.find((x) => x.source_id === id)!;
assert.deepEqual([prop("prop_duvet").use.kind, prop("prop_duvet").use.part, prop("prop_duvet").use.color], ["bed", "blanket", "#1F2A44"], "the dark blue duvet is the bed's blanket");
assert.deepEqual([prop("prop_doorhandle").use.kind, prop("prop_doorhandle").use.part], ["door", "knob"], "the door handle is the door's knob");
assert.equal(prop("prop_deadbolt").use.as, "custom", "the deadbolt is built from shapes");
// the boilerplate performances Cadence gives a character with nothing to do are ignored, not acted out
assert.ok(p.notes.some((n) => /filler/.test(n)));
assert.ok(p.beats.every((b) => b.people.every((x) => !/acts visibly within the frame/.test(x))));
// what can't be shown yet is judged, never claimed
const ev = (beat: string) => p.beats.find((b) => b.id === beat)!.events;
assert.ok(ev("b3").every((e) => e.capability === "supported" && /knob turns/.test(e.how)), "the handle turning: the knob turns (motion.py, 2026-12-15)");
assert.deepEqual(ev("b1").map((e) => e.capability), ["supported", "supported"], "the bolt slides, and the hand sliding it is the character's own arm (motion.py, 2026-12-15)");
assert.ok(ev("b1")[0]!.how.includes("shot.hand"));
assert.ok([...ev("b5"), ev("b6")[0]!].every((e) => e.capability === "supported" && /only as its shadow/.test(e.how)), "the shadow: a shadow, staged");
assert.ok(ev("b8").every((e) => e.capability === "supported" && /mattress sinks/.test(e.how)), "the mattress sinking: built (object move sink)");
assert.deepEqual(ev("b2").map((e) => e.capability), ["approximated", "supported"], "one eye: the face edge to edge, its eyes large (said); the held breath let out");
assert.match(ev("b2")[0].how, /one eye alone isn.t built/);
assert.ok(ev("b4")[1]!.how.includes("look-around") && ev("b6")[1]!.how.includes("action gasp"), "eyes darting; a gasp");
assert.equal(ev("b4")[0]!.capability, "supported", "a terrified close-up: the studio does that");
// stressed words are spoken: Cadence counts "|precise|" as a word (16 words at its 0.409 s a word = 6.55 s)
assert.match(spoken(p.beats[2]!.text), /the precise click/);
assert.doesNotMatch(spoken(p.beats[1]!.text), /breath/, "a sound like <breath> isn't a word");
const seg = guest.productionPackage.completeNarration.segments[2];
assert.equal(spoken(seg.text).split(" ").length, Math.round(seg.estimatedDurationSec / (7.36 / 18)), "Cadence's own timing counts the stressed word");
// the director's starting point and the mandatory block come from the package
const v = directorVision(p);
assert.equal(v.beats.length, 8);
assert.match(v.beats[0]!.we_see, /deadbolt/i);
assert.equal(v.world.era, "Contemporary");
const must = mustShow(p);
assert.match(must, /intruder = The Intruder \(NEVER shown in full/);
assert.match(must, /b8 MUST SHOW: Mattress indentation visible; Feeling the weight shift \| /, "built now: no note on it");

// ---- broken packages are refused with the reason
const broken = structuredClone(guest);
broken.productionPackage.narrativeBeats[2].propIds = ["prop_lamp"];
broken.productionPackage.narrativeBeats[4].locationId = "loc_attic";
broken.productionPackage.continuityRequirements[0].mustRemainTrueUntil = "beat_9";
const b1 = readProduction(broken, audience);
assert.equal(b1.production, null);
assert.ok(b1.errors.some((e) => /beat beat_3: prop "prop_lamp"/.test(e)), b1.errors.join("\n"));
assert.ok(b1.errors.some((e) => /beat beat_5: location "loc_attic"/.test(e)));
assert.ok(b1.errors.some((e) => /continuity cont_001: beat "beat_9"/.test(e)));
const drift = structuredClone(guest);
drift.productionPackage.narrativeBeats[1].exactNarrationText = "It's rhythmic and slow.";
assert.ok(readProduction(drift, audience).errors.some((e) => /doesn't match the script from word 21: beats say "and slow/.test(e)), "a beat that drifted from the script is refused");
const v2 = structuredClone(guest);
v2.productionPackage.schemaVersion = "cadence.production.v2";
assert.match(readProduction(v2, audience).errors[0]!, /cadence\.production\.v2.*update the app/, "a newer package version is refused, not guessed at");
const big = structuredClone(guest);
big.bundleVersion = "2.0";
assert.match(readProduction(big, audience).errors[0]!, /version 2\.0/);
const missing = structuredClone(guest);
delete missing.productionPackage.narrativeBeats[0].locationId;
assert.ok(readProduction(missing, audience).errors.some((e) => /narrativeBeats\.0\.locationId/.test(e)), "a missing id says where");
assert.match(readProduction({ title: "x" }, audience).errors[0]!, /isn't a Cadence Studio production package/);
const genre = structuredClone(guest);
genre.productionPackage.genre = "romance";
genre.story.genre = "romance";
assert.match(readProduction(genre, audience).errors[0]!, /genre "romance"/);
// the package alone (without the bundle around it) reads too, its own full narration as the script
const bare = readProduction(guest.productionPackage, audience);
assert.deepEqual(bare.errors, []);
assert.equal(bare.production!.beats.length, 8);

// ---- two unrelated stories, one after the other, share nothing (MASTER DIRECTIVE §8)
const heist = readProduction(load("the-pudding-heist.bundle.json"), audience);
assert.deepEqual(heist.errors, []);
const h = heist.production!;
assert.equal(h.preset, "funny");
assert.notEqual(h.production_id, p.production_id);
assert.deepEqual(h.locations.map((l) => l.id), ["grandma-s-kitchen", "back-garden"], "two connected places");
assert.deepEqual(h.characters.map((c) => c.id), ["mia", "biscuit"]);
assert.equal(h.audience.conflict, null, "a family story fits the channel");
assert.equal(h.props.find((x) => x.source_id === "prop_fridge")!.use.kind, "fridge", "a kit object");
assert.equal(h.props.find((x) => x.source_id === "prop_pudding")!.use.as, "held", "a held thing");
assert.equal(h.props.find((x) => x.source_id === "prop_crumbs")!.use.as, "custom", "a new prop, built from shapes");
const hText = JSON.stringify([directorVision(h), mustShow(h), h]);
for (const word of ["deadbolt", "intruder", "bedroom", "duvet", "occupant", "prod_story-1797310053140"]) assert.ok(!hText.toLowerCase().includes(word), `nothing of the other story in the second: ${word}`);
// and reading the first again gives exactly what it gave before (no state carried between reads)
assert.deepEqual(readProduction(guest, audience).production, p, "the same package reads the same, whatever was read in between");

// ---- after the plan: the facts made true, and each event traced to its shots
const plan: any = {
  locations: [{ id: "bedroom", name: "The Bedroom", base: "room", objects: [{ kind: "door", zone: "back-wall" }, { kind: "lamp", zone: "corners" }] }],
  characters: [{ id: "occupant", name: "The Occupant", look: { body: "man" } }, { id: "intruder", name: "The Intruder", look: { body: "man", skin: "#F0C8A0", special: "ghost", outfit: [{ item: "hoodie", color: "#334455" }] } }],
  beats: p.beats.map((b) => ({ id: b.id, narration: b.text, shots: [{ shot: "close-up-reaction", location: "bedroom", in_frame: ["occupant"], focus: "occupant", faces: { occupant: "scared" } }] })),
};
plan.beats[0].shots.unshift({ shot: "detail", location: "bedroom", subject: "deadbolt", in_frame: ["occupant"] });
plan.beats[4].shots = [{ shot: "close-up-reaction", location: "bedroom", in_frame: ["intruder"], focus: "intruder" }];
plan.beats[6].shots.push({ shot: "establishing", location: "bedroom", in_frame: ["occupant", "intruder"], faces: { intruder: "neutral" } });
plan.beats[6].shots.push({ shot: "detail", location: "bedroom", subject: "bed", in_frame: [] });  // "my room is empty": the bed
const fixes = applyProduction(plan, p);
const objs = plan.locations[0].objects;
assert.ok(objs.some((o: any) => o.kind === "bed" && o.color === "#1F2A44"), `the bed with its dark blue duvet is added: ${fixes.join(" | ")}`);
assert.ok(objs.some((o: any) => o.id === "deadbolt" && o.kind === "custom" && o.parts.length >= 2), "the deadbolt is added, built from shapes");
assert.ok(objs.some((o: any) => o.kind === "door" && o.hero), "the door the story is about stands where the camera sees it");
const dark = plan.characters[1].look;
assert.equal(dark.skin, "#0B0B0F");
assert.ok(dark.outfit.every((o: any) => o.color === "#0B0B0F") && dark.height >= 1.3, "the intruder: all in black and too tall");
assert.equal(dark.special, "none", "a shadow, not the kit's glowing ghost (the first run's Intruder stood there white)");
assert.equal(plan.beats[4].shots[0].shot, "establishing", "the intruder is never in a close-up");
assert.ok(!plan.beats[6].shots[1].in_frame.includes("intruder"), "'my room is empty': the intruder isn't seen in b7");
assert.ok(!("intruder" in plan.beats[6].shots[1].faces));
// world state: into bed in b2 ("Pulling further into blankets") and there until the end; at the door in b1
const lies = (beat: number) => plan.beats[beat].shots.some((sh: any) => sh.poses?.occupant === "sleep");
assert.ok(!lies(0), "b1: at the door, checking the deadbolt");
assert.ok([1, 2, 3, 4, 5, 6, 7].filter((i) => plan.beats[i].shots.some((sh: any) => (sh.in_frame ?? []).includes("occupant"))).every(lies), `b2-b8: lying in bed, awake: ${fixes.join(" | ")}`);
const lookAtBed = plan.beats[6].shots[2];
assert.ok(lookAtBed.in_frame.includes("occupant") && lookAtBed.poses.occupant === "sleep", `b7's look at the bed: the Occupant is still in it, not gone: ${fixes.join(" | ")}`);
assert.equal(lookAtBed.shot, "high-angle", "seen from above (a close look at a bed with someone on it put the camera inside them)");
assert.equal(lookAtBed.focus, "occupant");
const trace = traceProduction(plan, p);
const t = (beat: string) => trace.filter((x) => x.beat === beat);
// "I checked the deadbolt three times": checked, not just slid (PR 2), as many times as the words say, ending shut
assert.deepEqual(plan.beats[0].shots[0].object_moves, { deadbolt: "bolt-check" }, `b1: the bolt is checked in the close look at it: ${fixes.join(" | ")}`);
assert.equal(plan.beats[0].shots[0].checks, 3, "three times, as the words say");
assert.ok(fixes.some((f) => /^b1: the bedroom door deadbolt is checked three times, ending shut in the close look at it$/.test(f)), `and it is said: ${fixes.join(" | ")}`);
assert.deepEqual(t("b1").map((x) => [x.status, x.shots]), [["planned", [0]], ["planned", [0]]], "the bolt sliding and the hand sliding it: planned");
assert.equal(plan.beats[0].shots[0].hand, "occupant", "the Occupant's own hand slides it (motion.py: their arm reaches in)");
assert.ok(!(plan.beats[0].shots[0].in_frame ?? []).includes("occupant"), "only the hand is seen, not the whole of them");
assert.ok(fixes.some((f) => /^b1: The Occupant's hand slides the bedroom door deadbolt/.test(f)), `and it is said: ${fixes.join(" | ")}`);
assert.ok(objs.find((o: any) => o.id === "deadbolt").parts.filter((q: any) => q.slides).length === 2, "its bar and grip slide");
assert.ok(t("b4").some((x) => x.status === "planned"), "the terrified close-up: planned");
// b3's only shot carried nothing it must: it becomes the close look at the door and its knob (knobs don't turn yet)
assert.equal(plan.beats[2].shots[0].shot, "detail");
assert.deepEqual(plan.beats[2].shots[0].object_moves, { door: "handle-turn" }, "and its knob turns in it");
assert.ok(t("b3").every((x) => x.status === "planned"), `the handle turning: planned: ${fixes.join(" | ")}`);
assert.ok(fixes.some((f) => /^b3: nothing showed "Handle rotating slowly": shot 1 is a close look at the bedroom door handle$/.test(f)), `and it is said: ${fixes.join(" | ")}`);
assert.ok(fixes.some((f) => /^b3: the bedroom door handle turns slowly in the close look at it$/.test(f)));
// b6's only shot is the close-up that shows the gasp (its person gasps in it): the shadow at the foot of the bed can't
// take it, so it stays missing and the plan fails (never a shot of the bed counted as the shadow)
assert.equal(t("b6").find((x) => /gasp/i.test(x.text))!.status, "planned");
assert.equal(plan.beats[5].shots[0].actions.occupant, "gasp", "the gasp is acted (action gasp), not just a scared face");
// b2: its close-up is an extreme close-up of the eyes, the breath held and let out in it; b4: the eyes dart
assert.deepEqual([plan.beats[1].shots[0].intent, plan.beats[1].shots[0].actions.occupant], ["eyes", "hold-breath"]);
assert.deepEqual(t("b2").map((x) => x.status), ["approximated", "planned"], "one eye: the face edge to edge (said, not claimed); the breath: planned");
assert.match(t("b2")[0].how, /one eye alone/);
assert.equal(plan.beats[3].shots[0].actions.occupant, "look-around");
assert.ok(t("b4").every((x) => x.status === "planned"), "the terrified face, the eyes darting: planned");
// b8's only shot is a face close-up: the bed can't be seen sinking there, and the trace says so
assert.ok(t("b8").every((x) => x.status === "approximated" && /doesn't sink/.test(x.how)), "no shot looks at the bed: approximated, with the reason");
const bedShot: any = structuredClone(plan);
bedShot.beats[7].shots.push({ shot: "high-angle", location: "bedroom", in_frame: ["occupant"], focus: "occupant", poses: { occupant: "sleep" }, subject: "bed" });
applyProduction(bedShot, p);
assert.deepEqual(bedShot.beats[7].shots[1].object_moves, { bed: "sink" }, "a shot that looks at the bed: it sinks there");
assert.ok(traceProduction(bedShot, p).filter((x) => x.beat === "b8").every((x) => x.status === "planned"));
assert.equal(t("b6").find((x) => /shadow/i.test(x.text))!.status, "missing", "no figure in b6: missing");
// b5's figure: the close-up of it became a wide with only its shadow in it, coming from the door
const b5 = plan.beats[4].shots[0];
assert.deepEqual([b5.shot, b5.in_frame, b5.poses, b5.shadow], ["establishing", ["occupant"], { occupant: "sleep" }, { who: "intruder", move: "approach" }],
  "b5: the Intruder seen only as its shadow, coming toward the Occupant lying in bed");
assert.ok(t("b5").every((x) => x.status === "planned" && x.shots.length === 1), "the long shadow sliding: planned");
// with no door and bed to throw it between, the figure stays in the picture, dark and wide, and that is said
const hall: any = structuredClone({ ...plan, locations: [...plan.locations, { id: "hall", name: "Hall", objects: [{ kind: "door", zone: "back-wall" }] }] });
hall.beats[4].shots = [{ shot: "close-up-reaction", location: "hall", in_frame: ["intruder"], focus: "intruder" }];
applyProduction(hall, p);
assert.deepEqual([hall.beats[4].shots[0].shot, hall.beats[4].shots[0].in_frame, hall.beats[4].shots[0].shadow], ["establishing", ["intruder"], undefined]);
assert.ok(traceProduction(hall, p).filter((x) => x.beat === "b5").every((x) => x.status === "approximated" && /the figure seen, not its shadow/.test(x.how)), "approximated, with the reason");

// ---- before the plan is built: the model's own names become the package's ids, the props go in their place
const raw: any = {
  locations: [{ id: "the-bedroom", name: "Bedroom", base: "room", objects: [{ kind: "door", zone: "back-wall" }] }],
  characters: [{ id: "protagonist", name: "Sam" }, { id: "stranger", name: "The Intruder" }],
  beats: [{ id: "b1", shots: [{ shot: "detail", location: "the-bedroom", focus: "deadbolt", cast: [{ id: "protagonist", face: "worried" }] }] },
    { id: "b6", shots: [{ shot: "wide-player", location: "The Bedroom", focus: "stranger", cast: [{ id: "stranger" }, { id: "protagonist" }] }] }],
};
const adopted = adoptPackage(raw, p);
assert.equal(raw.locations[0].id, "bedroom", `the place: ${adopted.join(" | ")}`);
assert.deepEqual(raw.characters.map((c: any) => c.id), ["occupant", "intruder"], "char_protagonist by its source id, the Intruder by name");
assert.deepEqual([raw.beats[0].shots[0].location, raw.beats[1].shots[0].location], ["bedroom", "bedroom"]);
assert.deepEqual(raw.beats[1].shots[0].cast.map((c: any) => c.id), ["intruder", "occupant"]);
assert.equal(raw.beats[1].shots[0].focus, "intruder");
const ro = raw.locations[0].objects;
assert.deepEqual(ro.slice(0, 2).map((o: any) => o.id ?? o.kind).sort(), ["bed", "deadbolt"], "the package's new props first in the list (the plan keeps 14 objects)");
assert.ok(ro.some((o: any) => o.kind === "bed" && o.color === "#1F2A44"), "and the bed with its duvet");
assert.equal(propObject(p, "deadbolt", ro), "deadbolt", "the bolt's object, by its id");
assert.equal(propObject(p, "door-deadbolt", ro), "deadbolt", "and by the prop's id");
assert.equal(propObject(p, "lamp", ro), null, "nothing in the room by that name");
assert.equal(propObject(p, "Door Handle", ro), "door", "the handle is the door's");
assert.equal(propObject(p, "duvet", ro), "bed", "the duvet is the bed's");
assert.equal(beatProp(p, "b1", ro), "deadbolt", "b1's close look: the deadbolt its events name");
assert.equal(beatProp(p, "b3", ro), "door", "b3's: the door, for its handle");
assert.equal(beatProp(p, "b4", ro), null, "b4 names no prop");

// the room the model planned on the first run that passed (2026-12-14): two beds, two doors, its own bolt on the floor
const floorBolt = [{ shape: "cylinder", size: [0.1, 0.1, 0.5], at: [0, 0, 0.25], color: "#4A4A4A", material: "metal" }];
const room: any = { locations: [{ id: "bedroom", name: "The Bedroom", objects: [
  { kind: "bed", zone: "center-back", hero: true }, { kind: "door", zone: "back-wall", count: 2 }, { kind: "bed", zone: "back" },
  { kind: "custom", zone: "left-wall", id: "deadbolt", parts: floorBolt }, { kind: "door", zone: "right-wall" }] }], characters: [], beats: [] };
const roomFixes = adoptPackage(room, p);
const kinds = room.locations[0].objects.map((o: any) => o.kind);
assert.deepEqual([kinds.filter((k: string) => k === "bed").length, kinds.filter((k: string) => k === "door").length], [1, 1], `one bed, one door: ${roomFixes.join(" | ")}`);
const door = room.locations[0].objects.find((o: any) => o.kind === "door");
assert.equal(door.zone, "back-wall", "the first door stays");
assert.equal(door.count, 1);
const bolt = room.locations[0].objects.find((o: any) => o.id === "deadbolt");
assert.equal(bolt.zone, "back-wall", "the bolt on the door's wall");
assert.ok(bolt.parts.every((q: any) => q.at[2] > 3), "at the height of the door's lock, not on the floor");
// a prop nothing builds (the funny package's trail of crumbs) is never given a stand-in shape: it is said
const kitchen: any = { locations: [{ id: "kitchen", name: "Grandma's Kitchen", objects: [] }, { id: "back-garden", name: "The Back Garden", objects: [] }], characters: [], beats: [] };
const kFixes = adoptPackage(kitchen, h);
assert.ok(!kitchen.locations.some((l: any) => l.objects.some((o: any) => o.kind === "custom")), "no bolt-shaped crumbs");
assert.ok(kFixes.some((f) => /Trail of Crumbs .*nothing in the kit builds it/i.test(f)), `and it is said: ${kFixes.join(" | ")}`);
console.log(`production import: ${trace.length} events traced, ${fixes.length} fixes; all checks passed`);
