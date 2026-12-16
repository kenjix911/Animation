// Fixes from the frame-by-frame review of the London fire video (2026-12-10). Watched with a kid's eyes and a
// director's, the picture kept saying something other than the words: Thomas smiled at bad news, nobody reacted to
// the fire, "overnight" and "for days" were broad daylight, "houses made of wood and packed close together" were
// brick on a wide street, the new city looked the same as the old one, the Tower the narration names never
// appeared, "future generations" had no children in it, and the crowd was one person copied.
// fixScenes runs inside fixStory (src/lib/show-words.ts), so problems() and stage 03 see what it would change.
// retold() is the one check that can't be fixed in the pictures: a beat that tells again what an earlier beat
// already told (the video went back in time at 0:26).
// Run: node tests/scene-fixes.test.ts
import type { Story } from "./story.ts";

type Shot = { shot: string; location?: string; in_frame: string[]; focus?: string | null; actions?: Record<string, string>;
  faces?: Record<string, string>; poses?: Record<string, string>; holds?: Record<string, string>; cue?: string; [k: string]: unknown };
type Beat = { id: string; narration?: string | null; dialogue?: { character: string; line: string }[]; shots: Shot[] };
type Group = { who?: string; count?: number; activity?: string; zone?: string; look?: Record<string, any> };
type Loc = { id: string; base?: string; time?: string; weather?: string; mood?: string; effects?: string[]; state?: string;
  same_as?: string; name?: string; era?: string; extras?: Group[]; buildings?: string; street?: string; preview?: boolean; [k: string]: unknown };
type Char = { id: string; name?: string; asset?: string; kind?: string; look?: Record<string, any> };

const lower = (t: string | null | undefined) => (t ?? "").toLowerCase();
const wordsOf = (b: Beat) => lower([b.narration ?? "", ...(b.dialogue ?? []).map((d) => d.line)].join(" "));
const CALM_FACES = [undefined, "neutral", "happy", "grin", "smug", "smile"];
const CLOSE = ["close-up-reaction", "push-in"];
const NO_PEOPLE = ["detail", "insert-prop"];
const STANDING = [undefined, "", "stand", "idle", "standing"];
const cue = (clause: string, n = 2) => clause.replace(/<[^<>]{1,30}>/g, " ").toLowerCase().replace(/['’]/g, "")
  .replace(/[^a-z0-9'\s-]/g, " ").split(/\s+/).filter(Boolean).slice(0, n).join(" ");

// ------------------------------------------------------------------ 1. faces follow the words
/** Bad news: nobody looks calm or pleased while the words say it (Thomas smiled while his oven was left burning). */
export const BAD_NEWS = /\b(fire|fires|flames?|burn\w*|blaze|ablaze|destroy\w*|disaster|danger\w*|died|death|dead|lost|ruin\w*|panic\w*|trapped|collaps\w*|flood\w*|sank|sinking|crash\w*|war|attack\w*|scream\w*|terrif\w*|afraid|scared|plague|sick|caught fire)\b/;
/** Good news with no bad news in it: a blank face becomes a glad one ("making London safer for future generations"). */
export const GOOD_NEWS = /\b(safer|safe|rebuilt|celebrat\w*|happy|happily|hope\w*|better|saved|rescued|cheer\w*|proud|together again|finally)\b/;
function moodFaces(s: Story, fixes: string[], comedy: boolean) {
  if (comedy) return;  // a comedy keeps its own faces
  for (const b of s.beats as Beat[]) {
    const w = wordsOf(b);
    const bad = BAD_NEWS.test(w), good = !bad && GOOD_NEWS.test(w);
    if (!bad && !good) continue;
    const to = bad ? "worried" : "happy";
    const from = bad ? CALM_FACES : [undefined, "neutral"];
    const changed = new Set<string>();
    for (const sh of b.shots) {
      if (NO_PEOPLE.includes(sh.shot) || (sh as { preview?: boolean }).preview) continue;
      for (const id of sh.in_frame) if (from.includes(sh.faces?.[id])) { sh.faces = { ...(sh.faces ?? {}), [id]: to }; changed.add(id); }
    }
    if (changed.size) fixes.push(`${b.id}: the words are ${bad ? "bad" : "good"} news: ${[...changed].join(", ")} ${to}, not blank${bad ? " or smiling" : ""}`);
  }
}

// ------------------------------------------------------------------ 2. people react to a fire
const CALM_ACTS = [undefined, "", "nod", "lean-in", "cross-arms", "hands-on-hips", "show-off", "cheer", "wave", "shrug", "read",
  "write", "eat", "bow", "salute", "stand-guard", "slump", "talk", "argue"];
const CALM_EXTRAS: Record<string, string> = { walk: "flee", talk: "flee", work: "flee", stand: "watch" };
const burning = (l: Loc | undefined) => !!l && !l.state && (l.effects ?? []).includes("fire");
function fireReactions(s: Story, fixes: string[], comedy: boolean) {
  if (comedy) return;
  const locs = (s.locations ?? []) as Loc[];
  const at = (id?: string) => locs.find((l) => l.id === id);
  for (const b of s.beats as Beat[]) {
    const speakers = new Set((b.dialogue ?? []).map((d) => d.character));
    for (const sh of b.shots) {
      if (!burning(at(sh.location)) || NO_PEOPLE.includes(sh.shot) || (sh as { preview?: boolean }).preview) continue;
      const did: string[] = [];
      for (const id of sh.in_frame) {
        const a = sh.actions?.[id];
        if (!CALM_ACTS.includes(a) || ((a === "talk" || a === "argue") && speakers.has(id))) continue;
        if (sh.holds?.[id]) continue;  // a firefighter with a bucket is doing something already
        const standing = STANDING.includes(sh.poses?.[id]);
        const r = CLOSE.includes(sh.shot) || !standing ? "flinch" : id === sh.focus || sh.in_frame.length === 1 ? "look-around" : "cower";
        sh.actions = { ...(sh.actions ?? {}), [id]: r };
        did.push(`${id} ${r}`);
      }
      if (did.length) fixes.push(`${b.id}: ${sh.location} is on fire: ${did.join(", ")} (nobody stands still in a fire)`);
    }
  }
  for (const l of locs) {
    if (!burning(l)) continue;
    const did: string[] = [];
    for (const g of l.extras ?? []) {
      const to = CALM_EXTRAS[g.activity ?? ""];
      if (!to) continue;
      did.push(`${g.who ?? "extras"} ${to}`);
      g.activity = to;
    }
    if (did.length) fixes.push(`${l.id} is on fire: the crowd reacts (${did.join(", ")})`);
  }
}

// ------------------------------------------------------------------ 4. "for days": the fire burns at night too
const FOR_DAYS = /\b(for (?:days|weeks|nights)|days and nights|day and night|night and day|days on end)\b/;
function forDays(s: Story, fixes: string[]) {
  const locs = (s.locations ??= []) as Loc[];
  for (const b of s.beats as Beat[]) {
    if (!FOR_DAYS.test(lower(b.narration))) continue;
    if (b.shots.some((sh) => locs.find((l) => l.id === sh.location)?.time === "night")) continue;  // a night already
    const sh = b.shots.find((x) => burning(locs.find((l) => l.id === x.location)) && !NO_PEOPLE.includes(x.shot));
    if (!sh) continue;
    const l = locs.find((x) => x.id === sh.location)!;
    const base = l.same_as ? locs.find((x) => x.id === l.same_as) ?? l : l;
    const id = `${base.id}-night`.slice(0, 24);
    if (!locs.some((x) => x.id === id)) {
      locs.push({ id, name: `${base.name ?? base.id} at night`, same_as: base.id, time: "night", weather: l.weather, mood: l.mood,
        effects: [...(l.effects ?? [])], ...(l.extras ? { extras: structuredClone(l.extras) } : {}) } as Loc);
    }
    sh.location = id;
    fixes.push(`${b.id}: the words say "${FOR_DAYS.exec(lower(b.narration))![0]}": ${base.id} burning at night first (it was all daylight)`);
  }
}

// ------------------------------------------------------------------ 5 and 10. wooden lanes, rebuilt brick
const WOOD = /\b(?:made|built)\s+(?:of|from|out of)\s+(?:\w+\s+){0,2}?(?:wood|timber)\b|\b(?:wooden|timber(?:-framed)?)\s+(?:houses|homes|buildings|shops|streets?)\b/;
const CLOSE_PACKED = /\bpacked\s+(?:close|tight|together|in)|\bclose together\b|\bcrammed\b|\bnarrow\s+(?:streets?|lanes?|alleys?)\b|\bcrowded\s+(?:together|streets?|lanes?)\b/;
const MASONRY = /\b(?:made|built|rebuilt)\s+(?:of|from|out of|in|with)\s+(?:\w+\s+){0,2}?(?:brick|stone)\b|\bbrick and stone\b|\bstone and brick\b/;
function streetLooks(s: Story, fixes: string[]) {
  const locs = (s.locations ?? []) as Loc[];
  const baseOf = (id?: string) => { const l = locs.find((x) => x.id === id); return l?.same_as ? locs.find((x) => x.id === l.same_as) : l; };
  for (const b of s.beats as Beat[]) {
    const w = lower(b.narration);
    const style = MASONRY.test(w) ? "masonry" : WOOD.test(w) ? "timber" : null;
    const narrow = CLOSE_PACKED.test(w);
    if (!style && !narrow) continue;
    const bases = new Set(b.shots.filter((sh) => !sh.landmark).map((sh) => baseOf(sh.location)).filter((l): l is Loc => !!l && l.base !== "room"));
    for (const l of bases) {
      const did: string[] = [];
      if (style && !l.buildings) { l.buildings = style; did.push(style === "timber" ? "timber-framed wooden houses" : "brick and stone buildings"); }
      if (narrow && l.street !== "narrow") { l.street = "narrow"; did.push("a narrow lane, the houses close together"); }
      if (did.length) fixes.push(`${b.id}: the words describe the buildings: ${l.id} has ${did.join(" and ")}`);
    }
  }
  // the city built again doesn't look like the one that burned (both were the same early-modern street)
  const rebuilt = locs.filter((l) => !l.same_as && l.buildings === "masonry");
  for (const l of rebuilt) {
    const old = locs.find((x) => x !== l && !x.same_as && x.buildings === "timber");
    if (old && l.street === "narrow") { delete l.street; fixes.push(`${l.id}: the new city has wide streets, not the old lanes`); }
  }
}

// ------------------------------------------------------------------ 11. what the words name is shown
const SMALL = new Set(["near", "by", "at", "in", "beside", "behind", "outside", "inside", "the", "to", "from", "of"]);
function namedPlaces(s: Story, fixes: string[]) {
  const locs = (s.locations ?? []) as Loc[];
  const used = (l: Loc) => (s.beats as Beat[]).some((b) => b.shots.some((sh) => sh.location === l.id || locs.find((x) => x.id === sh.location)?.same_as === l.id));
  for (const l of locs) {
    if (l.same_as || l.preview || used(l)) continue;
    const phrase = lower(String(l.name ?? l.id.replace(/-/g, " "))).replace(/\([^)]*\)/g, "").replace(/[^a-z0-9' ]/g, " ").replace(/\s+/g, " ").trim();
    // a real name of two words or more ("tower of london"), not a common noun ("the shelves") or a character's
    // name that the plan used as a place (the Blackwood plan's "master-corvus")
    const bare = phrase.replace(/^(?:the|a|an)\s+/, "");
    if (bare.split(" ").length < 2) continue;
    if ((s.characters as Char[]).some((c) => lower(c.name).replace(/[^a-z0-9' ]/g, " ").replace(/\s+/g, " ").trim() === bare || c.id === l.id)) continue;
    for (const b of s.beats as Beat[]) {
      const text = b.narration ?? "";
      const at = lower(text).replace(/[^a-z0-9' ]/g, " ").replace(/\s+/g, " ").indexOf(phrase);
      if (at < 0) continue;
      // the cut comes on the words that lead to the name ("near the Tower"), at most two small words before it
      const before = lower(text).replace(/[^a-z0-9' ]/g, " ").replace(/\s+/g, " ").slice(0, at).trim().split(" ").filter(Boolean);
      let k = before.length;
      while (k > 0 && before.length - k < 2 && SMALL.has(before[k - 1]!)) k--;
      const c = cue([...before.slice(k), ...phrase.split(" ")].join(" "), Math.min(3, before.length - k + 1));
      const shot: Shot = { shot: "establishing", location: l.id, in_frame: [], focus: null, faces: {}, poses: {}, actions: {}, prop: null,
        effect: null, sfx: null, on_screen_text: null, cue: c, landmark: true };
      b.shots.push(shot);
      fixes.push(`${b.id}: the words name ${l.name ?? l.id}: a shot of it on "${c}" (the place was planned and never shown)`);
      break;
    }
  }
}

const KIDS_WORDS = /\b(future generations?|generations to come|next generation|children|kids|grandchildren|young people|little ones)\b/;
const KID_BODIES = ["kid", "boy", "girl"];
const KID_ASSETS = ["hero-kid", "little-sibling"];
const isKid = (c: Char | undefined) => !!c && (KID_BODIES.includes(c.look?.body) || KID_ASSETS.includes(c.asset ?? ""));
function childrenShown(s: Story, fixes: string[]) {
  const chars = s.characters as Char[];
  for (const b of s.beats as Beat[]) {
    const m = KIDS_WORDS.exec(lower(b.narration));
    if (!m) continue;
    if (b.shots.some((sh) => sh.in_frame.some((id) => isKid(chars.find((c) => c.id === id))))) continue;
    const sh = [...b.shots].reverse().find((x) => !NO_PEOPLE.includes(x.shot) && !CLOSE.includes(x.shot) && !(x as { preview?: boolean }).preview);
    if (!sh) continue;
    let kid = chars.find(isKid);
    if (!kid) {
      kid = { id: "children", name: "Children", kind: "person", look: { body: "kid", outfit: [{ item: "shirt", color: "#3A7BD5" }], hair: { style: "short", color: "#4A3020" }, face_style: "kid" } };
      chars.push(kid as never);
    }
    sh.in_frame = [...sh.in_frame, kid.id];
    sh.faces = { ...(sh.faces ?? {}), [kid.id]: "happy" };
    sh.actions = { ...(sh.actions ?? {}), [kid.id]: "wave" };
    fixes.push(`${b.id}: the words say "${m[0]}": ${kid.name ?? kid.id} in the ${sh.shot} (the children were only far-off extras)`);
  }
}

// ------------------------------------------------------------------ 9. a crowd of different people
// Each group gets its own colours (crowd.py varies every extra inside a group from them), and a group whose look is a
// copy of another's is dressed differently. An old era's crowd wears shirts, not t-shirts.
const PALETTES = [
  ["#7A4A2A", "#4A5A3A", "#8A7A5A", "#3A3A4A", "#A08060"], ["#5A3A5A", "#6A6A4A", "#2A4A5A", "#8A5A3A", "#B0A080"],
  ["#4A3A2A", "#7A2A2A", "#5A6A7A", "#9A8A6A", "#2A3A2A"], ["#6A5A3A", "#3A4A6A", "#8A3A3A", "#5A5A5A", "#C0B090"],
];
const HATS = ["cap", "beanie", "hood", "none", "beret"];
const OLD_HATS = ["cap", "hood", "none", "beret"];  // no knitted beanies before the modern eras
const OLD_ERAS = ["ancient", "medieval", "early-modern"];
function crowdLooks(s: Story, fixes: string[]) {
  const locs = (s.locations ?? []) as Loc[];
  const seen = new Map<string, number>();
  let n = 0;
  for (const l of locs) {
    const era = l.era ?? (l.same_as ? locs.find((x) => x.id === l.same_as)?.era : undefined);
    for (const g of l.extras ?? []) {
      const look = (g.look ??= {});
      const did: string[] = [];
      if (OLD_ERAS.includes(era ?? "")) for (const o of look.outfit ?? []) if (o?.item === "t-shirt") { o.item = "shirt"; did.push("shirts for its era, not t-shirts"); }
      const key = JSON.stringify({ body: look.body, outfit: look.outfit, headwear: look.headwear });
      const k = seen.get(key) ?? 0;
      seen.set(key, k + 1);
      if (k > 0 && !look.colors) {  // the same clothes as a group before it: other colours and another hat
        const p = PALETTES[(n + k) % PALETTES.length]!;
        look.outfit = (look.outfit ?? [{ item: "shirt" }]).map((o: any, i: number) => ({ ...o, color: p[i % p.length] }));
        const hats = OLD_ERAS.includes(era ?? "") ? OLD_HATS : HATS;
        const hat = hats[(n + k) % hats.length]!;
        look.headwear = hat === "none" ? undefined : { item: hat, color: p[(k + 2) % p.length] };
        if (!look.headwear) delete look.headwear;
        did.push("dressed apart from the group before it");
      }
      if (!look.colors) { look.colors = PALETTES[n % PALETTES.length]; did.push("its own colours, every extra a little different"); }
      n++;
      if (did.length) fixes.push(`${l.id}: ${g.who ?? "extras"}: ${[...new Set(did)].join(", ")}`);
    }
  }
  // the story's own people too: a story set only in old times has no t-shirts (Thomas the baker, 1666, wore one)
  const eras = locs.map((l) => l.era ?? (l.same_as ? locs.find((x) => x.id === l.same_as)?.era : undefined)).filter(Boolean) as string[];
  if (eras.length && eras.every((e) => OLD_ERAS.includes(e)))
    for (const c of (s.characters ?? []) as Char[]) for (const o of c.look?.outfit ?? []) if (o?.item === "t-shirt") { o.item = "shirt"; fixes.push(`${c.id}: a shirt for the story's time, not a t-shirt`); }
}

// ------------------------------------------------------------------ 3. an apron you can see
const near = (a?: string, b?: string) => {
  if (!a || !b || !/^#[0-9a-f]{6}$/i.test(a) || !/^#[0-9a-f]{6}$/i.test(b)) return a === b;
  const ch = (h: string) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
  const [x, y] = [ch(a), ch(b)];
  return Math.hypot(x[0]! - y[0]!, x[1]! - y[1]!, x[2]! - y[2]!) < 60;
};
/** An apron the colour of the shirt under it isn't seen (Thomas the baker's brown apron on his brown shirt: the
 *  review saw no apron at all): a baker's or cook's apron is off-white linen, any other a lighter cloth. */
function apronsShow(s: Story, fixes: string[]) {
  for (const c of (s.characters ?? []) as Char[]) {
    const outfit = (c.look?.outfit ?? []) as { item?: string; color?: string }[];
    const apron = outfit.find((o) => o?.item === "apron");
    const under = outfit.find((o) => o && o !== apron && ["shirt", "t-shirt", "dress", "jacket", "robe", "hoodie", "uniform"].includes(o.item ?? ""));
    if (!apron || !under || !near(apron.color, under.color)) continue;
    apron.color = "#EDE6D6";
    fixes.push(`${c.id}: an off-white apron, seen against the shirt (it was the shirt's colour)`);
  }
}

export function fixScenes(s: Story, fixes: string[], comedy = false): void {
  apronsShow(s, fixes);
  streetLooks(s, fixes);
  forDays(s, fixes);
  namedPlaces(s, fixes);
  childrenShown(s, fixes);
  moodFaces(s, fixes, comedy);
  fireReactions(s, fixes, comedy);
  crowdLooks(s, fixes);
}

// ------------------------------------------------------------------ 6. the story never goes back
const STOP = new Set(("a an the and but so or of to in on at for with his her their its he she they it him them was were is are be been had " +
  "has have did do that this then when just into from up out as by if not no all every one you your we our i my me what who why how there " +
  "here very even because made which while near nearby quickly").split(" "));
const STARTED = /\b(caught fire|started|began|broke out|ignited|set (?:on )?fire|sparked)\b/;
const stem = (w: string) => w.replace(/(?:ing|ed|es|s)$/, "");
const content = (t: string) => new Set(lower(t).replace(/<[^<>]{1,30}>/g, " ").replace(/[^a-z0-9' ]/g, " ").split(/\s+/)
  .filter((w) => w.length >= 3 && !STOP.has(w)).map(stem));
/** Beats that tell again what an earlier beat told (the video went back in time at 0:26: "A pie oven caught fire and
 *  spread to nearby houses" came after the fire had started in beat 3 and spread in beat 4). The hook (the first beat)
 *  is a tease, so later beats may say its words again. Returns one line per beat. */
export function retold(s: Story): string[] {
  const beats = s.beats as Beat[];
  const out: string[] = [];
  beats.forEach((b, i) => {
    if (i < 2) return;
    const own = content(b.narration ?? "");
    if (own.size < 3) return;
    const earlier = beats.slice(1, i);
    const said = new Set(earlier.flatMap((e) => [...content(e.narration ?? "")]));
    const again = [...own].filter((w) => said.has(w));
    const restart = STARTED.test(lower(b.narration)) && earlier.find((e) => STARTED.test(lower(e.narration)));
    if (restart || (again.length >= 4 && again.length / own.size >= 0.55)) {
      const from = restart ? restart.id : earlier.filter((e) => [...content(e.narration ?? "")].some((w) => own.has(w))).map((e) => e.id).join(", ");
      out.push(`${b.id} tells again what ${from} already told ("${String(b.narration).slice(0, 50)}"): the story goes back in time; cut that sentence or say what happened next`);
    }
  });
  return out;
}
