// Round 3 (2026-12-11): the shots follow the words as they are spoken, by what each shot shows.
//
// Before this, a shot's cut came on its `cue` (the first words of the phrase it shows), and only the model or a few
// special rules (fire, the oven, a held thing, a name in a later sentence) set one. A shot with no cue shared the
// beat's time by weight, so "The King sat on his throne. Then the clock struck twelve." could show the clock while
// the narrator was still on the King, or show the clock first and the King on "the clock struck". Two rules here:
//
// - syncShots: every shot is matched to the phrase of the narration that names what it shows (a character by name,
//   a thing by its kind, a place by its name, a burning place by fire words). Shots keep the plan's order where the
//   words agree; two shots in the wrong order for the words are swapped; a shot whose phrase comes later than the one
//   before it gets a cue there, so the cut lands as the narrator says it.
// - namedThings: a thing the narration names ("the old well", "a cannon", "the clock") that the kit has, and that
//   no place of that beat has, is put in the place, where the shots can see it; and when the beat has room, a close
//   look at it comes on its words.
//
// Both only add or move; neither removes a shot. Both do nothing the second time over (03-check runs every rule
// again on the fixed plan and calls any change an error).

type Shot = { shot: string; location: string; in_frame: string[]; focus?: string | null; actions?: Record<string, string>;
  holds?: Record<string, string>; cue?: string; subject?: string | null; prop?: string | null; [k: string]: unknown };
type Beat = { id: string; narration?: string; shots: Shot[] };
type Obj = { kind: string; id?: string; zone?: string; [k: string]: unknown };
type Loc = { id: string; name?: string; base?: string; era?: string; effects?: string[]; state?: string; same_as?: string; objects?: Obj[] };
type Story = { beats: Beat[]; locations?: Loc[]; characters?: { id: string; name?: string; kind?: string }[] };

// the same word as 05-timing's: lower case, letters and digits only
const norm = (w: string) => w.toLowerCase().replace(/[’']/g, "").replace(/[^a-z0-9]/g, "");
const sing = (w: string) => /[a-z]{3}(?:ch|sh|ss|x|z)es$/.test(w) ? w.slice(0, -2) : w.replace(/(?<=[a-z]{3})s$/, "");
const STOP = new Set(["the", "a", "an", "of", "and", "in", "at", "on", "to", "old", "new", "day", "night", "inside", "outside", "interior",
  "exterior", "fire", "burning", "burned", "burnt", "morning", "evening", "after", "before", "copy", "ruin", "ruins", "later", "his", "her",
  "their", "its", "main", "big", "small", "little", "great", "room", "place", "area", "scene", "location", "home"]);
const NAME_SKIP = new Set(["the", "master", "mister", "miss", "lady", "lord", "sir", "old", "young", "little", "big", "doctor", "captain", "mr", "mrs", "ms", "dr"]);
const FIRE_SAID = /\b(fire|fires|flames?|burn\w*|blaze|blazing|ablaze|inferno|spread\w*|smoke|embers)\b/;
const RUIN_SAID = /\b(ash|ashes|ruins?|rubble|burned down|burnt down|destroyed|gone|nothing left|rebuil\w*)\b/;
const MOVES = /^(walk-in|walk-out|run-in|run-away|walk-across|sneak|march|enter|exit)$/;

/** The kit things that narration names plainly, and the words for each (the first word is the kit's own). */
const THINGS: Record<string, { words: string[]; where: "in" | "out" | "any"; zone: [string, string]; modern?: boolean }> = {
  throne: { words: ["throne"], where: "in", zone: ["center-back", "center-back"] },
  clock: { words: ["clock"], where: "any", zone: ["back-wall", "background"] },
  painting: { words: ["painting", "portrait"], where: "in", zone: ["back-wall", "back-wall"] },
  mirror: { words: ["mirror"], where: "in", zone: ["back-wall", "back-wall"] },
  chandelier: { words: ["chandelier"], where: "in", zone: ["ceiling", "ceiling"] },
  statue: { words: ["statue"], where: "any", zone: ["back", "back"] },
  altar: { words: ["altar"], where: "any", zone: ["center-back", "back"] },
  podium: { words: ["podium", "lectern"], where: "any", zone: ["center-back", "back"] },
  barrel: { words: ["barrel"], where: "any", zone: ["left", "left"] },
  sack: { words: ["sack"], where: "any", zone: ["left", "left"] },
  chest: { words: ["treasure chest", "chest"], where: "any", zone: ["back", "back"] },
  cart: { words: ["cart", "wagon"], where: "out", zone: ["left", "left"] },
  boat: { words: ["boat", "rowboat", "rowing boat"], where: "out", zone: ["background", "background"] },
  bridge: { words: ["bridge"], where: "out", zone: ["background", "background"] },
  tent: { words: ["tent"], where: "out", zone: ["back", "back"] },
  well: { words: ["well"], where: "out", zone: ["back", "back"] },
  cage: { words: ["cage"], where: "any", zone: ["right", "right"] },
  gravestone: { words: ["gravestone", "tombstone", "headstone", "grave"], where: "out", zone: ["back", "back"] },
  piano: { words: ["piano"], where: "in", zone: ["left-wall", "left"] },
  globe: { words: ["globe"], where: "in", zone: ["right", "right"] },
  fountain: { words: ["fountain"], where: "out", zone: ["back", "back"] },
  campfire: { words: ["campfire", "camp fire", "bonfire"], where: "out", zone: ["back", "back"] },
  "hay-bale": { words: ["hay bale", "haystack", "bale of hay"], where: "out", zone: ["left", "left"] },
  scarecrow: { words: ["scarecrow"], where: "out", zone: ["back", "back"] },
  pumpkin: { words: ["pumpkin"], where: "any", zone: ["left", "left"] },
  "market-stall": { words: ["market stall", "stall"], where: "out", zone: ["left", "left"] },
  anvil: { words: ["anvil"], where: "any", zone: ["right", "right"] },
  cauldron: { words: ["cauldron"], where: "any", zone: ["back", "back"] },
  "spinning-wheel": { words: ["spinning wheel"], where: "in", zone: ["left", "left"] },
  coffin: { words: ["coffin"], where: "any", zone: ["back", "back"] },
  sarcophagus: { words: ["sarcophagus", "mummy case"], where: "any", zone: ["center-back", "back"] },
  pyramid: { words: ["pyramid"], where: "out", zone: ["background", "background"] },
  obelisk: { words: ["obelisk"], where: "out", zone: ["background", "background"] },
  ship: { words: ["ship", "galleon"], where: "out", zone: ["background", "background"] },
  anchor: { words: ["anchor"], where: "out", zone: ["left", "left"] },
  cannon: { words: ["cannon"], where: "any", zone: ["right", "right"] },
  telescope: { words: ["telescope"], where: "any", zone: ["right", "right"] },
  ladder: { words: ["ladder"], where: "any", zone: ["right-wall", "right"] },
  cake: { words: ["cake"], where: "any", zone: ["back", "back"] },
  "christmas-tree": { words: ["christmas tree"], where: "in", zone: ["corners", "back"] },
  chalkboard: { words: ["chalkboard", "blackboard"], where: "in", zone: ["back-wall", "back-wall"] },
  "mine-cart": { words: ["mine cart", "minecart"], where: "any", zone: ["left", "left"] },
  rocket: { words: ["rocket"], where: "out", zone: ["background", "background"], modern: true },
  car: { words: ["car"], where: "out", zone: ["left", "left"], modern: true },
  tv: { words: ["tv", "television"], where: "in", zone: ["back-wall", "back-wall"], modern: true },
  fridge: { words: ["fridge", "refrigerator"], where: "in", zone: ["left-wall", "left"], modern: true },
  "vending-machine": { words: ["vending machine"], where: "any", zone: ["right-wall", "right"], modern: true },
  "phone-booth": { words: ["phone booth", "phone box"], where: "out", zone: ["right", "right"], modern: true },
};
const OLD_ERAS = new Set(["ancient", "medieval", "early-modern", "industrial"]);
// "a" or "the" or a describing word close before the thing: a thing, not a verb or a word in a phrase ("as well",
// "ship it", "well-known")
const BEFORE = "(?:a|an|the|this|that|his|her|their|its|our|my|your|one|two|three|four|some|old|giant|huge|big|small|little|tiny|wooden|stone|iron|golden|gold|silver|broken|ancient|great|tall|dusty|creepy|secret|deep|magic|village|wishing)";
const SIMILE = /\b(?:like|as\s+[a-z]+\s+as)\s+(?:a|an|the)\s+(?:[a-z'-]+\s+){0,2}$/;  // "fast as a rocket", "like a statue" (not "as the boats came")
const BODY = /\b(his|her|their|my|your|its)\s+$/;  // "his chest"

function wordsOfLoc(l: Loc | undefined): string[] {
  if (!l) return [];
  return [...new Set(`${l.id} ${l.name ?? ""}`.toLowerCase().split(/[^a-z]+/).filter((w) => w.length > 2 && !STOP.has(w)).map(sing))];
}
function nameWordsOf(c: { id: string; name?: string } | undefined): string[] {
  if (!c) return [];
  return [...new Set(`${c.name ?? ""} ${c.id}`.toLowerCase().split(/[\s-]+/).filter((w) => !/['’]s$/.test(w)).map((w) => w.replace(/[^a-z0-9]/g, ""))
    .filter((w) => w.length >= 3 && !NAME_SKIP.has(w)))];
}
const thingWords = (kind: string): string[] => (THINGS[kind]?.words ?? [kind.replace(/-/g, " ")]).flatMap((w) => w.split(" ")).map(sing);

/** The narration's phrases: a full stop, comma or semicolon ends one; "and", "but", "then", "as", "while", "when" start
 *  one when the phrase so far has three words or more. Each phrase is a range of the narration's words (05-timing's
 *  words: split on spaces). */
type Phrase = { from: number; to: number; words: string[]; text: string };
export function phrasesOf(narration: string): Phrase[] {
  const raw = narration.split(/\s+/).filter(Boolean);
  const out: Phrase[] = [];
  let from = 0;
  const close = (to: number) => { if (to > from) out.push({ from, to, words: raw.slice(from, to).map(norm).filter(Boolean).map(sing), text: raw.slice(from, to).join(" ") }); from = to; };
  raw.forEach((w, i) => {
    if (i > from && i - from >= 3 && /^(and|but|then|as|while|when|until|so)$/i.test(norm(w))) close(i);
    if (/[.,;:!?…]["'’”)]*$/.test(w)) close(i + 1);
  });
  close(raw.length);
  return out;
}

/** What the words call someone besides their name: "Pip, a mischievous sprite," is the sprite ("The silly sprite
 *  proved..." is Pip). */
const ANYONE = new Set(["man", "woman", "boy", "girl", "fellow", "guy", "person", "kid", "child", "lady", "gentleman", "one", "friend", "people"]);
const rolesCache = new WeakMap<Story, Map<string, string[]>>();
function rolesOf(s: Story): Map<string, string[]> {
  const known = rolesCache.get(s);
  if (known) return known;
  const text = s.beats.map((b) => b.narration ?? "").join(" ").toLowerCase();
  const out = new Map<string, string[]>();
  for (const c of s.characters ?? []) {
    const ws = nameWordsOf(c);
    for (const w of ws) for (const m of text.matchAll(new RegExp(`\\b${w},\\s+(?:a|an|the)\\s+(?:[a-z'-]+\\s+){0,3}?([a-z]+)(?=,|\\.|\\s+(?:with|in|of|who|from)\\b)`, "g")))
      if (!ANYONE.has(m[1]!) && !ws.includes(m[1]!)) out.set(c.id, [...new Set([...(out.get(c.id) ?? []), sing(m[1]!)])]);
  }
  rolesCache.set(s, out);
  return out;
}

/** What a shot shows, as words the narration would use for it. */
function anchorsOf(s: Story, sh: Shot): { words: string[]; fire: boolean; ruin: boolean } {
  const loc = (s.locations ?? []).find((l) => l.id === sh.location);
  const root = loc?.same_as ? (s.locations ?? []).find((l) => l.id === loc.same_as) : loc;
  const fire = !loc?.state && (loc?.effects ?? []).includes("fire");
  const ruin = loc?.state === "burned" || loc?.state === "ruined";
  const words: string[] = [];
  if (sh.shot === "detail" && sh.subject) {
    const o = [...(loc?.objects ?? []), ...(root?.objects ?? [])].find((x) => (x.id ?? x.kind) === sh.subject);
    words.push(...String(sh.subject).toLowerCase().split(/[^a-z]+/).filter((w) => w.length > 2 && !STOP.has(w)).map(sing));
    if (o) words.push(...thingWords(o.kind));
    if (o && ["bread-oven", "fireplace", "stove"].includes(o.kind)) words.push("oven", "stove", "hearth", "furnace");
  } else if (sh.shot === "insert-prop" && sh.prop) {
    words.push(...String(sh.prop).toLowerCase().split(/[^a-z]+/).filter(Boolean).map(sing));
  } else if (sh.in_frame.length) {
    for (const id of sh.in_frame) words.push(...nameWordsOf((s.characters ?? []).find((c) => c.id === id)), ...(rolesOf(s).get(id) ?? []));
    for (const k of Object.values(sh.holds ?? {})) words.push(...String(k).split(/[^a-z]+/).filter(Boolean).map(sing));
  } else {
    words.push(...wordsOfLoc(loc), ...wordsOfLoc(root));
  }
  return { words: [...new Set(words)], fire, ruin };
}

function score(a: ReturnType<typeof anchorsOf>, p: Phrase, peopleShot: boolean): number {
  let n = a.words.filter((w) => p.words.includes(w)).length;
  const t = p.text.toLowerCase();
  if (!peopleShot && a.fire && FIRE_SAID.test(t)) n += 1;
  if (!peopleShot && a.ruin && RUIN_SAID.test(t)) n += 1;
  return n;
}

/** Where each shot's existing cue is found in the narration (05-timing's way: in order, from after the last one);
 *  -1 for no cue or one the voice wouldn't find. */
function cuePlaces(b: Beat, shots: Shot[] = b.shots): number[] {
  const said = (b.narration ?? "").split(/\s+/).filter(Boolean).map(norm);
  let from = 0;
  return shots.map((sh, i) => {
    if (i === 0 || typeof sh.cue !== "string" || !sh.cue.trim()) return -1;
    const cue = sh.cue.replace(/\b([a-z]+) (s|t|re|ll|ve|d|m)\b/gi, "$1$2").split(/\s+/).map(norm).filter(Boolean);
    for (let k = from; k < said.length; k++) if (cue.every((c, j) => said[k + j] === c)) { from = k + cue.length; return k; }
    return -1;
  });
}

/** A cue for the phrase that starts at word `at`: its first two words, or more when those two come earlier, after
 *  `after` (05-timing takes the first match after the last cut). */
function cueAt(b: Beat, at: number, after: number): string | null {
  const raw = (b.narration ?? "").split(/\s+/).filter(Boolean);
  const said = raw.map(norm);
  for (let len = 2; len <= 4 && at + len <= said.length; len++) {
    const cue = said.slice(at, at + len);
    if (cue.some((w) => !w)) return null;
    let first = -1;
    for (let k = Math.max(0, after); k < said.length && first < 0; k++) if (cue.every((c, j) => said[k + j] === c)) first = k;
    // (written as the words are, without their stops and apostrophes: "twelve-year-old pip", "its 1666")
    if (first === at) return raw.slice(at, at + len).map((w) => w.toLowerCase().replace(/['’]/g, "").replace(/[^a-z0-9-]/g, "")).join(" ");
  }
  return null;
}

export function syncShots(s: Story, fixes: string[]) {
  for (const b of s.beats) {
    const nar = b.narration ?? "";
    const ph = phrasesOf(nar);
    // the planned shots (timing's added angles share their time and take no cue)
    const shots = b.shots.filter((sh) => !(sh as { coverage?: boolean }).coverage && !(sh as { preview?: boolean }).preview);
    if (ph.length < 2 || shots.length < 2) continue;
    const plain = shots.length === b.shots.length;
    const people = (sh: Shot) => sh.in_frame.length > 0 && !["detail", "insert-prop"].includes(sh.shot);
    const best = (sh: Shot) => {
      const a = anchorsOf(s, sh);
      let at = -1, top = 0;
      ph.forEach((p, j) => { const n = score(a, p, people(sh)); if (n > top) { top = n; at = j; } });
      return at;
    };
    const moving = (sh: Shot) => Object.values(sh.actions ?? {}).some((a) => MOVES.test(String(a)));
    // two shots in the wrong order for the words: swapped (never the first shot, never one with a cue, never a move)
    for (let pass = 0; plain && pass < b.shots.length; pass++) {
      let swapped = false;
      for (let i = 1; i + 1 < b.shots.length; i++) {
        const x = b.shots[i]!, y = b.shots[i + 1]!;
        if (x.cue || y.cue || moving(x) || moving(y)) continue;
        const bx = best(x), by = best(y);
        if (bx < 0 || by < 0 || by >= bx) continue;
        b.shots[i] = y; b.shots[i + 1] = x;
        fixes.push(`${b.id}: shot ${i + 2} (${y.shot}) comes before shot ${i + 1} (${x.shot}): the words say "${ph[by]!.text}" first`);
        swapped = true;
      }
      if (!swapped) break;
    }
    // each shot's phrase, in order: the cues the plan has stay; a shot whose phrase comes after the one before it gets
    // a cue there (the phrase it shows best, from the one before's on)
    const places = cuePlaces(b, shots);
    const phraseOf = (w: number) => ph.findIndex((p) => w >= p.from && w < p.to);
    let prevPhrase = 0, prevWord = 0;
    shots.forEach((sh, i) => {
      if (i === 0) return;
      if (places[i]! >= 0) { prevPhrase = Math.max(prevPhrase, phraseOf(places[i]!)); prevWord = places[i]!; return; }
      if (sh.cue) return;  // a cue the voice won't find: 05-timing warns; left as it is
      const a = anchorsOf(s, sh);
      // the next cue the plan has: this shot's phrase comes before it
      const nextCue = places.slice(i + 1).find((p) => p >= 0);
      const limit = nextCue === undefined ? ph.length : phraseOf(nextCue);
      let at = -1, top = 0;
      for (let j = prevPhrase + 1; j < limit; j++) { const n = score(a, ph[j]!, people(sh)); if (n > top) { top = n; at = j; } }
      if (at < 0) return;
      // a later shot that shows the same phrase better takes it
      const cue = cueAt(b, ph[at]!.from, prevWord);
      if (!cue) return;
      sh.cue = cue;
      fixes.push(`${b.id}: shot ${i + 1} (${sh.shot}) comes on "${ph[at]!.text}"`);
      prevPhrase = at; prevWord = ph[at]!.from;
    });
  }
}

/** Where a thing's words are said in this text, as a thing (after "a", "the" or a describing word, not in a simile or a
 *  body part): the place of its first word, else -1. */
export function thingSaid(kind: string, text: string): number {
  const t = text.toLowerCase();
  for (const w of THINGS[kind]?.words ?? []) {
    const re = new RegExp(`\\b${BEFORE}\\s+(?:[a-z'-]+\\s+){0,2}?(${w.replace(/ /g, "\\s+")})(?:e?s)?\\b(?![-'’])`, "gd");
    for (const m of t.matchAll(re)) {
      const at = m.indices![1]![0];
      const before = t.slice(0, at);
      if (SIMILE.test(before) || (kind === "chest" && w === "chest" && BODY.test(before))) continue;
      if (kind === "cake" && /piece of\s+$/.test(before)) continue;
      if (kind === "well" && /\b(as|very|so|pretty|quite)\s+$/.test(before)) continue;
      if (kind === "grave" && /\b(grave)\s+(danger|mistake|news)/.test(t.slice(at))) continue;
      return at;
    }
  }
  return -1;
}

export function namedThings(s: Story, fixes: string[]) {
  const locs = s.locations ?? [];
  const rootOf = (id: string) => { const l = locs.find((x) => x.id === id); return l?.same_as ? locs.find((x) => x.id === l.same_as) ?? l : l; };
  const names = new Set([...(s.characters ?? []).flatMap((c) => nameWordsOf(c))]);
  for (const b of s.beats) {
    const nar = b.narration ?? "";
    if (!nar.trim() || !b.shots.length) continue;
    const ph = phrasesOf(nar);
    const words = nar.split(/\s+/).filter(Boolean).length;
    for (const kind of Object.keys(THINGS)) {
      const at = thingSaid(kind, nar);
      if (at < 0) continue;
      const def = THINGS[kind]!;
      if (def.words.some((w) => w.split(" ").every((x) => names.has(x)))) continue;  // a name ("Captain Anchor")
      const here = [...new Set(b.shots.map((sh) => sh.location))];
      const roots = here.map(rootOf).filter((l): l is Loc => !!l);
      // a place that is the thing (the bridge in "on the bridge", a ship's deck) needs nothing
      if (roots.some((l) => wordsOfLoc(l).some((w) => thingWords(kind).includes(w)))) continue;
      if (roots.some((l) => (l.objects ?? []).some((o) => o.kind === kind))) {
        // it is there: a close look when nothing shows it and the beat has room
        const o = roots.flatMap((l) => (l.objects ?? []).map((x) => [l, x] as const)).find(([, x]) => x.kind === kind)!;
        showThing(b, o[0], o[1], ph, at, words, locs, fixes);
        continue;
      }
      if (b.shots.some((sh) => Object.values(sh.holds ?? {}).includes(kind))) continue;
      // which place: the one shown when the words say it (placeNamed's way: by where the phrase falls in the beat)
      const word = nar.slice(0, at).split(/\s+/).filter(Boolean).length;
      const share = word / Math.max(1, words);
      const planned = b.shots.filter((sh) => !["detail", "insert-prop"].includes(sh.shot));
      const near = (planned.length ? planned : b.shots)[Math.min((planned.length || b.shots.length) - 1, Math.floor(share * (planned.length || b.shots.length)))]!;
      const l = rootOf(near.location);
      if (!l) continue;
      const outdoors = (l.base ?? "room") !== "room";
      if ((def.where === "in" && outdoors) || (def.where === "out" && !outdoors)) continue;
      if (def.modern && OLD_ERAS.has(l.era ?? "")) continue;
      const taken = new Set((l.objects ?? []).map((o) => o.id ?? o.kind));
      let id = kind;
      for (let n = 2; taken.has(id); n++) id = `${kind}-${n}`;
      const zone = def.zone[outdoors ? 1 : 0];
      (l.objects ??= []).push({ kind, id, zone, from_words: true } as Obj);
      fixes.push(`${b.id}: the words name a ${def.words[0]}: one in ${l.id} (${zone})`);
      showThing(b, l, l.objects[l.objects.length - 1]!, ph, at, words, locs, fixes);
    }
  }
}

/** A close look at a named thing on its words, when no shot of the beat looks at it and the beat has room for one
 *  more shot (five at most, four words a shot at least). */
function showThing(b: Beat, l: Loc, o: Obj, ph: Phrase[], at: number, words: number, locs: Loc[], fixes: string[]) {
  const id = o.id ?? o.kind;
  const family = new Set([l.id, ...locs.filter((x) => x.same_as === l.id).map((x) => x.id)]);
  if (b.shots.some((sh) => sh.shot === "detail" && sh.subject === id && family.has(sh.location))) return;
  // the planned shots (timing's added angles share their time)
  const shots = b.shots.filter((sh) => !(sh as { coverage?: boolean }).coverage);
  if (shots.length + 1 > Math.min(5, Math.floor(words / 4))) return;
  const nar = b.narration ?? "";
  const word = nar.slice(0, at).split(/\s+/).filter(Boolean).length;
  const p = ph.findIndex((x) => word >= x.from && word < x.to);
  // in the beat's place that it stands in, after the shots of the phrases before it (syncShots sets its cue)
  const loc = b.shots.map((sh) => sh.location).find((x) => family.has(x)) ?? l.id;
  const sh = { shot: "detail", location: loc, in_frame: [], focus: null, subject: id, faces: {}, poses: {}, actions: {}, prop: null, effect: null,
    sfx: null, on_screen_text: null } as unknown as Shot;
  // after the last shot whose own phrase (by its cue, else its place in the beat) comes before this one's
  const places = cuePlaces(b, shots);
  let after = 0;
  shots.forEach((x, i) => {
    if (i === 0) return;
    const w = places[i]!;
    const xp = w >= 0 ? ph.findIndex((q) => w >= q.from && w < q.to) : Math.floor((i / shots.length) * ph.length);
    if (xp <= p) after = i;
  });
  b.shots.splice(b.shots.indexOf(shots[after]!) + 1, 0, sh);
  fixes.push(`${b.id}: a close look at the ${o.kind} on "${ph[p]?.text ?? ""}"`);
}
