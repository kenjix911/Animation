// "Show the words" (owner, 2026-12-03, after the Great Fire test: "what was happening visually had no correlation
// with the story", "a random whoosh sound", "the intro shaking is completely random"). Rules in code, so the picture
// follows the narration whichever model planned it (docs/03-base-plate-criteria.md, "Show the words"):
// - what the words name is on screen: fire, night, ash and ruins, a river, a forest, snow, rain, fog;
// - what the words say people do, they do: running, carrying;
// - nothing from the wrong era (no water cooler in 1666);
// - a prop in someone's hands has a reason (the words name it, the action uses it, it lights the dark, it's their job);
// - a sound effect only with what makes that sound on screen; camera shake only for an impact in the words.
// fixStory() repairs a directed plan (the director calls it); problems() lists what's still wrong (03-check errors).
import { checksSaid, MAX_CHECKS, PEEK, timesWord } from "./capabilities.ts";
import { worthKeeping } from "./library.ts";
import { fixScenes } from "./scene-fixes.ts";
import { namedThings, syncShots } from "./sync.ts";

type Shot = { shot: string; location: string; in_frame: string[]; focus?: string | null; actions?: Record<string, string>;
  holds?: Record<string, string>; covered?: Record<string, string>; effect?: string | null; sfx?: string | null; [k: string]: unknown };
type Beat = { id: string; narration?: string; dialogue?: { character: string; line: string }[]; shots: Shot[] };
type Loc = { id: string; base?: string; time?: string; weather?: string; effects?: string[]; features?: string[]; era?: string;
  objects?: { kind: string; id?: string; burning?: boolean; zone?: string }[]; same_as?: string; state?: string; name?: string; [k: string]: unknown };
type Story = { beats: Beat[]; locations?: Loc[]; characters?: { id: string; name?: string; look?: Record<string, unknown> }[]; preset?: string };

const has = (re: RegExp, text: string) => re.test(text.toLowerCase());
// a hook that tells what's coming isn't a fire now ("Imagine a baker... who started the biggest fire in history")
// ...nor a line about what will come ("The fire will change everything": a line the director gave Thomas, and the
// bakery burned from the first shot)
const TEASE = /\b(imagine|what if|did you know|would (?:become|be|start|cause|burn)|(?:was|were|is) about to|biggest|worst|greatest|deadliest|most famous|in history|(?:will|going to)\s+(?:change|be|become|start|burn|spread|destroy|cause|never|soon|one day))\b/;
const fireSaid = (text: string) => text.split(/(?<=[.!?…])\s+/).some((t) => has(FIRE, t) && !has(NOT_FIRE, t) && !has(TEASE, t));
const SPARK = /\bsparks?\b(?!\s+of\b)/;
const LANDS = /\b(lands?|landed|landing|fell|falls|falling|hits?|catch(?:es)?|caught|ignit\w*|lights? up|lit)\b/;
/** The sentence where a fire starts: the first that says fire, or, in a story with a fire, where a spark lands (the
 *  facts plan's "A sudden gust of wind carries a spark. It lands on a pile of dry straw!" showed no fire). -1: none. */
function fireStart(text: string, sparks: boolean): number {
  const ts = text.split(/(?<=[.!?…])\s+/);
  for (let i = 0; i < ts.length; i++) {
    const t = ts[i]!;
    if (has(TEASE, t)) continue;
    if (has(FIRE, t) && !has(NOT_FIRE, t)) return i;
    if (sparks && has(SPARK, t)) {
      if (has(LANDS, t)) return i;
      if (i + 1 < ts.length && has(LANDS, ts[i + 1]!)) return i + 1;
    }
  }
  return -1;
}
const FIRE = /\b(fire|fires|flames?|burn|burns|burning|burned|burnt|blaze|blazing|ablaze|inferno|on fire)\b/;
// guns and jobs, not flames; and a fire kept where it belongs, an oven, a stove or a candle burning ("left his oven
// burning overnight" set the bakery ablaze a sentence before the fire started)
const NOT_FIRE = /\b(fired|firing|ceasefire|cease-fire|fire at|opened fire|(?:ovens?|stoves?|candles?|fireplaces?|hearths?|lamps?|lanterns?|furnaces?|kilns?|campfires?)\s+(?:\w+\s+){0,2}?(?:burning|burned|burnt|lit|alight|glowing)|burning\s+(?:ovens?|stoves?|candles?|lamps?|lanterns?))\b/;
const SPREAD = /\b(spread|spreads|spreading|house to house|street to street|engulfed|swept|whole street|whole city|the city)\b/;
// "overnight" too (the London fire review, 2026-12-10: "left his oven burning overnight" was shown in daylight)
const NIGHT = /\b(night|overnight|midnight|nighttime|night-time|after dark|in the dark|moonlight|moonlit)\b/;
const ASH = /\b(ash|ashes|burned down|burnt down|burned to the ground|in ruins|ruins|rubble|razed|reduced to)\b/;
// homes the words say were destroyed (a fire's work: shown burned, see fixStory)
const DESTROYED = /\b(destroy(?:s|ed|ing)?|wip(?:ed|ing) out|flatten(?:s|ed|ing)?|gutt(?:ed|ing))\b(?:\s+[a-z']+){0,3}?\s+(homes?|houses?|buildings?|streets?|churches|the city|the town|the village)\b/;
const RIVER = /\b(river|rivers|riverbank|thames|seine|nile|danube|rhine|canal|stream)\b/;
const FOREST = /\b(forest|woods|woodland|wilderness|jungle)\b/;
const SNOW = /\b(snow|snowy|snowing|blizzard|frozen|winter)\b/;
const RAIN = /\b(rain|raining|rainy|storm|stormy|downpour)\b/;
const FOG = /\b(fog|foggy|mist|misty)\b/;
const RUN = /\b(ran|run|runs|running|fled|flee|flees|fleeing|escaped|escape|raced|rushed|bolted|sprinted|chased)\b/;
const CARRY = /\b(carr(y|ies|ied|ying)|grabbed|hauled|loaded|dragged|lugged)\b/;
// the wind, water or smoke carrying something isn't a person carrying ("a sudden gust of wind carries a spark")
const NATURE_CARRIES = /\b(wind|winds|gust|breeze|river|current|waves?|water|smoke|air|storm)\s+(?:\w+\s+)?carr(?:y|ies|ied|ying)\b/g;
const IMPACT = /\b(explo\w*|blast\w*|crash\w*|collaps\w*|earthquake|quake|cannon\w*|bomb\w*|thunder\w*|struck|slam\w*|smash\w*|shook|shaking|rumbl\w*|tumbled|toppled|shatter\w*|boom)\b/;
const REVEAL = /\b(revealed?|discover\w*|found|secret|suddenly|never|vanished|gone|dead|died|death|executed|ash|ruins|truth)\b/;

// the people the words name: groups become a crowd in that place, roles a character dressed for the part
const GROUPS = /\b(londoners|parisians|romans|citizens|townspeople|townsfolk|villagers|crowds?|people|everyone|families|neighbou?rs|soldiers|troops|army|guards|workers|sailors|monks|nuns|priests|peasants|merchants|refugees|prisoners)\b/;
const ROLES: [RegExp, string, Record<string, unknown>][] = [
  [/\bking\b/, "the king", { body: "man", outfit: [{ item: "robe", color: "#6A1E2E" }, { item: "cape", color: "#B5332E" }], headwear: { item: "crown", color: "#D4AF37" }, beard: { style: "full", color: "#5A4632" }, face_style: "man" }],
  [/\bqueen\b/, "the queen", { body: "woman", outfit: [{ item: "dress", color: "#3A2A6A" }, { item: "cape", color: "#6A1E2E" }], headwear: { item: "tiara", color: "#D4AF37" }, face_style: "woman" }],
  [/\b(mayor|lord mayor)\b/, "the mayor", { body: "man", outfit: [{ item: "robe", color: "#2E2A4A" }, { item: "sash", color: "#B5332E" }], headwear: { item: "top-hat", color: "#1E1E22" }, face_style: "man" }],
  [/\bbaker\b/, "the baker", { body: "man", outfit: [{ item: "shirt", color: "#E8E2D6" }, { item: "apron", color: "#F2EEE6" }], headwear: { item: "chef-hat", color: "#F4F4F2" }, face_style: "man" }],
  [/\b(priest|bishop|monk)\b/, "the priest", { body: "man", outfit: [{ item: "robe", color: "#1E1E22" }, { item: "collar", color: "#F4F4F2" }], headwear: { item: "skullcap", color: "#1E1E22" }, face_style: "old" }],
  [/\b(captain|general|officer|soldier)\b/, "the officer", { body: "man", outfit: [{ item: "uniform", color: "#3E4A3A" }, { item: "belt", color: "#2A2A2E" }], headwear: { item: "helmet", color: "#3A4034" }, face_style: "man" }],
];

const BURNABLE = ["building", "house", "townhouse", "shopfront", "tavern", "workshop", "church", "cart", "hay-bale", "market-stall", "tent", "crate", "barrel"];
// things that didn't exist before the 20th century (dropped from any place whose story is set earlier)
const MODERN = new Set(["water-cooler", "vending-machine", "computer-desk", "office-chair", "tv", "fridge", "microwave", "traffic-light",
  "phone-booth", "car", "bus-stop", "fire-hydrant", "elevator-doors", "button-panel", "screen", "cash-register", "lockers", "dumpster",
  "hospital-bed", "rocket", "filing-cabinet", "seat-row", "slide", "swing-set", "mailbox"]);
const OLD_ERAS = new Set(["ancient", "medieval", "early-modern", "industrial"]);
const FAST = ["run-away", "run-in", "throw", "walk-out", "walk-in", "march"];
const ACROSS = ["walk-across", "sneak", "march"];  // acting.MOVES' "across" paths: from one side of the stage to the other
const PEOPLE_SHOTS = ["wide-player", "two-shot", "over-shoulder", "close-up-reaction", "push-in", "low-angle", "high-angle", "tracking", "follow", "reveal"];
const CARRIABLE = ["crate", "bag", "coin-bag", "briefcase", "papers", "book", "ledger", "pudding", "bucket", "bread"];  // all kit "held" things
const LIGHTS = ["torch", "lantern", "candle"];
const USES = ["carry", "throw", "read", "write", "hide", "eat", "pour"];
// pouring or sprinkling something out of what holds it ("But Pip ... added a lot of nutmeg!", "poured water on the
// flames"): the word for doing it, and what it's poured from, by what's poured
const POUR = /\b(pour\w*|sprinkl\w*|add(?:s|ed|ing)?|tip(?:s|ped|ping)|dump\w*|spik(?:e|es|ed|ing)|season\w*|shook|shakes?|shaking)\b/;
const POURED: [string, RegExp][] = [
  ["shaker", /\b(nutmeg|salt|pepper|spices?|cinnamon|sugar|chill?i|paprika|herbs?|glitter|sneezing powder|itching powder)\b/],
  ["bottle", /\b(potions?|poison|oil|sauce|vinegar|syrup|juice|ink)\b/],
  ["bucket", /\b(water|paint|slime)\b/],
];
const READABLE = ["book", "ledger", "letter", "papers", "map", "scroll"];
const SOLDIER = /\b(soldier|guard|knight|warrior|legion|army|captain|general|officer|sergeant|centurion)\b/;
const WEAPONS = ["sword", "spear", "shield", "flag"];
// a held thing the words may call by another name
const NAMES: Record<string, RegExp> = {
  ledger: /\b(ledger|book|list|records?|accounts?)\b/, book: /\b(book|books|bible|diary|journal)\b/, letter: /\b(letter|note|message|warning)\b/,
  papers: /\b(papers?|documents?|files?|records?|plans?|orders)\b/, map: /\b(map|maps|chart)\b/, scroll: /\b(scroll|decree|proclamation|edict|order)\b/,
  torch: /\b(torch|torches|fire|flames?)\b/, lantern: /\b(lantern|lamp|light)\b/, candle: /\b(candle|candles)\b/, briefcase: /\b(briefcase|case)\b/,
  bag: /\b(bag|bags|belongings|things)\b/, crate: /\b(crate|crates|box|boxes|goods)\b/, sword: /\b(sword|swords|blade)\b/, spear: /\b(spear|spears|pike)\b/,
  shield: /\b(shield|shields)\b/, flag: /\b(flag|banner|colours)\b/, key: /\b(key|keys)\b/, "coin-bag": /\b(coins?|gold|money|treasure)\b/,
  cup: /\b(cup|drink|wine|poison|goblet)\b/, bottle: /\b(bottle|potion)\b/, shaker: /\b(shakers?|salt cellars?|pepper pots?)\b/,
  pudding: /\b(pudding|cake|pie|trifle|dessert|jelly)s?\b/, bread: /\b(bread|loaf|loaves|buns?|gingerbread|bak(?:e|es|ed|ing|er|ery))\b/,
};

/** The story's year from its words or its place cards (the first 3-4 digit year between 100 and 2100). */
export function storyYear(s: Story): number | null {
  const text = [...s.beats.map((b) => b.narration ?? ""), ...(s.locations ?? []).map((l) => String(l.caption ?? ""))].join(" ");
  for (const m of text.matchAll(/\b(\d{3,4})\s*(AD|CE|BC|BCE)?\b/g)) {
    const y = Number(m[1]);
    if (/B/i.test(m[2] ?? "")) return -y;
    if (y >= 100 && y <= 2100) return y;
  }
  return null;
}

function beatLocs(s: Story, b: Beat): Loc[] {
  // a landmark shot is a glance at a place the words name ("near the Tower of London"): the fire, night and crowd
  // rules are about where the beat happens, not the place it is near (the London fire review, 2026-12-10)
  const ids = [...new Set(b.shots.filter((sh) => !(sh as { landmark?: boolean }).landmark).map((sh) => sh.location))];
  return ids.map((id) => (s.locations ?? []).find((l) => l.id === id)).filter(Boolean) as Loc[];
}
const lower = (t: string | undefined) => (t ?? "").toLowerCase();
const wordsOf = (b: Beat) => [b.narration ?? "", ...(b.dialogue ?? []).map((d) => d.line)].join(" ");

// ---------------------------------------------------------------- what the words name, the picture shows (docs/14)
// The owner's test (2026-12-08): with the sound off, can a viewer follow the story? Each rule below reads one kind of
// thing the narration names (a thing in someone's hands, a door they come through, a storm, a sound behind them, a ghost
// gliding, a book in the place, its name) and makes the plan show it, whichever model planned it. They only add: what
// the planner already shows stays.

const STORM = /\b(storm|storms|stormy|thunder\w*|lightning)\b/;
// (and taking or using one: "using a new oil lamp", "Samuel confiscates the lamp" in the facts plan)
const HOLD = /\b(hold|holds|holding|held|clutch\w*|grip\w*|grasp\w*|carr(?:y|ies|ied|ying)|rais\w*|lift\w*|swing\w*|brandish\w*|wield\w*|grab\w*|snatch\w*|seiz\w*|confiscat\w*|using|uses)\b/;
const HIGH = /\b(high|aloft|overhead|up high|above (?:his|her|their) head|rais\w*|lift\w*)\b/;
// a held thing the words destroy, eat, drop or take away is gone from then on (the continuity guardian reads it too)
export const GONE = /\b(explod\w*|splatter\w*|smash\w*|shatter\w*|ate|eats|eaten|devour\w*|gobbl\w*|swallow\w*|dropp\w*|drops|threw|throws|thrown|toss\w*|gave|gives|handed|lost|vanish\w*|disappear\w*)\b/;  // (not taking: who confiscates the lamp holds it)
export const HELD_WORDS: Record<string, RegExp> = {  // what a held thing is called (stricter than NAMES: a "light" isn't a lantern here)
  lantern: /\b(lanterns?|lamps?)\b/, torch: /\btorch(es)?\b/, candle: /\bcandles?\b/, book: /\b(book|tome|diary|journal)s?\b/,
  letter: /\b(letter|note)s?\b/, map: /\bmaps?\b/, scroll: /\bscrolls?\b/, sword: /\b(sword|blade)s?\b/, spear: /\bspears?\b/,
  shield: /\bshields?\b/, key: /\bkeys?\b/, cup: /\b(cup|goblet)s?\b/, bottle: /\b(bottle|potion)s?\b/, bag: /\b(bag|sack)s?\b/,
  flag: /\b(flag|banner)s?\b/, "coin-bag": /\bcoins?\b/, pudding: /\b(pudding|cake|pie|trifle|dessert|jelly)s?\b/, bucket: /\b(bucket|pail)s?\b/,
  bread: /\b(bread|loaf|loaves|buns?|gingerbread)\b/, shaker: /\b(shakers?|salt cellars?|pepper pots?)\b/,
};
const LAUGH = /\b(giggl\w*|laugh\w*|chuckl\w*|grinn\w*|cackl\w*|snicker\w*)\b/;
const FEELS: [string, RegExp][] = [  // a face for what the words say someone feels (the first that matches)
  ["shocked", /\b(realiz\w*|realis\w*|gasp\w*|shock\w*|stunn\w*|horrif\w*|can'?t believe|cannot believe)\b/],
  ["scared", /\b(panic\w*|terrif\w*|scream\w*|afraid|scared|frighten\w*|trembl\w*)\b/],
  ["worried", /\b(worr\w*|nervous\w*|guilt\w*|ashamed|mistake)\b/],
  ["angry", /\b(angry|anger|furious|rage|fuming|scowl\w*)\b/],
  ["happy", /\b(happy|smil\w*|cheer\w*|proud|delight\w*|beam\w*)\b/],
];
const BEARD = /\b(beard|bearded|moustache|mustache|goatee)\b/;
const BEARD_TONES: Record<string, string> = { red: "#A0401E", ginger: "#A0401E", black: "#1E1A18", brown: "#5A3A22", grey: "#9A9AA0",
  gray: "#9A9AA0", silver: "#B8B8C0", white: "#E8E8EC", golden: "#C8A060", blond: "#C8A060", blonde: "#C8A060" };
// a joke's comedy moment (the same lists as COMEDY_FX / COMEDY_SFX in story.ts: this file imports nothing)
const COMEDY_EFFECTS = ["zoom-punch", "impact-burst", "freeze-frame", "speed-lines", "splat"];
const COMEDY_SOUNDS = ["boing", "bonk", "record-scratch", "slide-whistle", "rimshot", "crickets", "ding", "cartoon-zip", "splat"];
const JOKE = /\b(sneez\w*|explod\w*|burst\w*|boom|splat\w*|splash\w*|fell|falls?|falling|tumbl\w*|slipp\w*|trip\w*|crash\w*|toppl\w*|prank\w*|joke\w*|giggl\w*|laugh\w*|silly|oops|burp\w*|huge)\b/g;
const EMPTY = /\b(alone|empty|deserted|abandoned|nobody|no one)\b/;  // not "silent" or "closed": a crowd falls silent, eyes close
const SNEAK = /\b(sneak\w*|creep\w*|crept|tiptoe\w*|slip(?:s|ped|ping)?|steal(?:s|ing)? in)\b/;
const ENTER = /\b(walk\w*|step\w*|come|comes|came|enter\w*|burst\w*|push\w*|slip\w*|sneak\w*|creep\w*|crept|tiptoe\w*)\b[^.]*\b(through|into|in at)\b[^.]*\b(doors?|doorway|gates?|entrance)\b/;
const SEARCH = /\b(search\w*|looks? for|looking for|hunt\w* for|scour\w*|rummag\w*|explor\w*)\b/;
const HEAR_BEHIND = /\b(hear\w*|heard|listen\w*|whisper\w*|voice|footsteps|noise|sound)\b[^.]*\bbehind\b/;
const GLIDE = /\b(glide\w*|gliding|float\w*|drift\w*|hover\w*)\b/;
const BETWEEN_SHELVES = /\b(shelves|bookshelves|bookcases|stacks|aisles?)\b/;
const LIBRARY = /\b(library|libraries|archive|archives|bookshop|bookstore|reading room|stacks)\b/;
const BOOK_THING = /\b(?:(blank|old|ancient|strange|cursed|magic|spell|open|giant|dusty|empty|secret)\s+)?(book|tome|register|grimoire)\b/;
const PLACE_NAME = /\b((?:[A-Z][a-z]+\s){1,2}(?:Library|Manor|Castle|School|Academy|Museum|Hospital|Hotel|Asylum|Mansion|Tower|Abbey|Inn|Tavern|Lighthouse|Cathedral))\b/;
const OLD = /(?<![-\w])(ancient|old|elderly|aged|wrinkled|grey-bearded|gray-bearded|centuries-old|hundred-year-old)\b/;
const GHOST = /\b(ghost|ghostly|spirit|phantom|spectre|specter|wraith)\b/;
const STRONG = /\b(strong|muscular|giant|huge|brute|mighty|hulking|buff)\b/;
const ROBED = /\b(librarian|scholar|wizard|sorcerer|monk|priest|mage|witch|keeper|scribe)\b/;
const YOUNG = /\b(?:(?:[1-9]|1[0-3]|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen)-year-old|kid|little (?:boy|girl))\b/;
const CLOSE = ["close-up-reaction", "push-in", "detail", "insert-prop"];

const slugId = (t: string) => t.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
const clauses = (text: string) => text.split(/(?<=[.!?;])\s+|,\s+(?=(?:then|and then|but|as|while|when|until)\b)/i).map((c) => c.trim()).filter(Boolean);
// (from the words said: a <start_of_image> left in a script isn't, and "start of" was never heard; spoken() in story.ts)
// (and "He's" is one word, as the voice says it: "he s" was never found, and the cut fell back to sharing time)
const cueOf = (clause: string) => clause.replace(/<[^<>]{1,30}>/g, " ").toLowerCase().replace(/['’]/g, "").replace(/[^a-z0-9'\s-]/g, " ").split(/\s+/).filter(Boolean).slice(0, 2).join(" ");

/** The characters a piece of text names (by any word of their name or id, three letters or more). */
/** The words that name a character: its name's and id's, but not a possessive's (the facts plan's "King's Guards" are
 *  guards: "the King's table" doesn't name them, and they aren't the king) */
function nameWords(c: { id: string; name?: string | null }): string[] {
  const own = new Set(lower(c.name ?? "").split(/\s+/).filter((w) => /['’]s$/.test(w)).map((w) => w.replace(/['’]s$/, "")));
  return lower(`${c.name ?? ""} ${c.id}`).split(/[\s-]+/).filter((w) => !/['’]s$/.test(w) && !own.has(w)).map((w) => w.replace(/[^a-z0-9]/g, "")).filter(Boolean);
}

/** What the words call someone: "Name, a/an/the [words] role," ("Pip, a mischievous sprite," is a sprite), so that later
 *  "the silly sprite" is them (the funny video's last line was about Pip and showed Barnaby). Not a word for anyone. */
const ANYONE = new Set(["man", "woman", "boy", "girl", "fellow", "guy", "person", "kid", "child", "lady", "gentleman", "one", "friend", "people"]);
function rolesOf(s: Story): Map<string, string[]> {
  const text = lower(s.beats.map((b) => b.narration ?? "").join(" "));
  const out = new Map<string, string[]>();
  for (const c of s.characters ?? []) {
    const ws = nameWords(c).filter((w) => w.length >= 3);
    for (const w of ws) for (const m of text.matchAll(new RegExp(`\\b${w},\\s+(?:a|an|the)\\s+((?:[a-z'-]+\\s+){0,3}?)([a-z]+)(?=,|\\.|\\s+(?:with|in|of|who|from)\\b)`, "g"))) {
      if (!ANYONE.has(m[2]!) && !ws.includes(m[2]!)) out.set(c.id, [...new Set([...(out.get(c.id) ?? []), m[2]!])]);
    }
  }
  return out;
}
/** Where text calls someone by their role ("the silly sprite"): the place of that word, else -1. */
const roleAt = (roles: Map<string, string[]>, id: string, t: string) =>
  Math.max(-1, ...(roles.get(id) ?? []).map((r) => { const m = new RegExp(`\\bthe\\s+(?:[a-z'-]+\\s+){0,2}?${r}\\b`).exec(t); return m ? m.index + m[0].length - r.length : -1; }));

function namedIn(s: Story, text: string): string[] {
  const t = lower(text);
  const skip = new Set(["the", "master", "mister", "miss", "lady", "lord", "sir", "old", "young", "little", "big", "doctor", "captain"]);
  return (s.characters ?? []).filter((c) => nameWords(c).some((w) => w.length >= 3 && !skip.has(w) && new RegExp(`\\b${w}\\b`).test(t))).map((c) => c.id);
}

/** A shot of this beat that shows `who`, for an action of their own: one without another action of theirs first, a wide
 *  one when it's a move; else an empty one turned into theirs; else a new one (a copy of the beat's last, its own cue). */
function shotFor(b: Beat, who: string, opts: { wide?: boolean; cue?: string; free?: boolean; fixes: string[]; why: string; loc?: string }): Shot {
  const ok = (sh: Shot) => sh.in_frame.includes(who) && !(opts.wide && CLOSE.includes(sh.shot)) && sh.shot !== "detail" && (!opts.loc || sh.location === opts.loc);
  let sh = b.shots.find((x) => ok(x) && !(opts.free && x.actions?.[who])) ?? (opts.free ? undefined : b.shots.find(ok));
  if (!sh) {
    sh = b.shots.find((x) => !x.in_frame.length && x.shot !== "detail" && (!opts.loc || x.location === opts.loc));
    if (sh) { sh.in_frame = [who]; sh.focus = who; sh.shot = "wide-player"; (sh as any).faces = { [who]: "neutral" }; }
  }
  if (!sh) {
    const last = b.shots[b.shots.length - 1]!;
    sh = { shot: "wide-player", location: opts.loc ?? last.location, in_frame: [who], focus: who, faces: { [who]: (last as any).faces?.[who] ?? "neutral" },
      poses: {}, actions: {}, prop: null, effect: null, sfx: null, on_screen_text: null } as Shot;
    if (last.holds?.[who]) sh.holds = { [who]: last.holds[who]! };
    b.shots.push(sh);
    opts.fixes.push(`${b.id}: ${opts.why}: a shot of its own`);
  }
  if (opts.wide && CLOSE.includes(sh.shot)) sh.shot = "wide-player";
  if (opts.cue && b.shots.indexOf(sh) > 0 && !sh.cue) sh.cue = opts.cue;
  return sh;
}

function showNamed(s: Story, fixes: string[]) {
  const comedyStory = (s as any).preset === "comedy";
  const locs = s.locations ?? [];
  const people = (s.characters ?? []).filter((c) => (c as any).kind !== "creature").map((c) => c.id);
  const rooms = () => locs.filter((l) => (l.base ?? "room") === "room" && !l.same_as);
  const text = s.beats.map((b) => b.narration ?? "").join(" ");
  let subject = people[0] ?? (s.characters ?? [])[0]?.id;  // "he" is whoever was named last
  // who each character is, from the words about them ("Master Corvus, the ancient ghost librarian"; "twelve-year-old Pip")
  // the words around each mention of them (four before, eight after), up to where another character is named
  const tokens = text.split(/\s+/);
  const isName = (tok: string, id: string) => namedIn(s, tok).includes(id);
  const aboutOf = new Map<string, string>();  // what the words say each character is (the extras rule below reads it too)
  for (const c of s.characters ?? []) {
    const near: string[] = [];
    tokens.forEach((tok, i) => {
      if (!isName(tok, c.id)) return;
      let a = i, z = i;
      while (a > Math.max(0, i - 4) && !(s.characters ?? []).some((o) => o.id !== c.id && isName(tokens[a - 1]!, o.id)) && !/[.!?;]$/.test(tokens[a - 1]!)) a--;
      while (z < Math.min(tokens.length - 1, i + 8) && !(s.characters ?? []).some((o) => o.id !== c.id && isName(tokens[z + 1]!, o.id)) && !/[.!?;]$/.test(tokens[z]!)) z++;
      near.push(tokens.slice(a, z + 1).join(" "));
    });
    const about = lower(near.join(" "));
    aboutOf.set(c.id, about);
    const look = ((c as any).look ??= {}) as Record<string, any>;
    const changed: string[] = [];
    if (GHOST.test(about) && look.special !== "ghost" && !/\b(not a ghost|no ghost)\b/.test(about)) { look.special = "ghost"; changed.push("a ghost"); }
    // the beard the words give a grown-up ("a magnificent red beard": the funny local plan's king had none)
    const bearded = typeof look.beard === "string" ? look.beard !== "none" : !!look.beard && ((look.beard.style && look.beard.style !== "none") || !!look.beard.color);
    const at = about.search(BEARD);
    if (at >= 0 && !bearded && !YOUNG.test(about) && !["kid", "boy", "girl"].includes(look.body) && !/\b(no|without a|beardless)\s+beard/.test(about)) {
      const before = about.slice(Math.max(0, at - 30), at), word = about.slice(at).match(BEARD)![1]!;
      const style = word === "goatee" ? "goatee" : /mous?tache/.test(word) ? "mustache" : /\b(long|flowing|huge|enormous|magnificent|bushy|great)\b/.test(before) ? "long"
        : /\b(short|stubbl\w*|neat|trim\w*)\b/.test(before) ? "short" : "full";
      const tone = before.match(/\b(red|ginger|black|brown|grey|gray|silver|white|golden|blond|blonde)\b/)?.[1];
      look.beard = { style, color: tone ? BEARD_TONES[tone] : typeof look.hair === "object" && look.hair?.color ? look.hair.color : "#5A3A22" };
      changed.push(`a ${tone ? `${tone} ` : ""}${style === "mustache" ? "moustache" : style === "goatee" ? "goatee" : "beard"}`);
    }
    if (OLD.test(about) && look.face_style !== "old") {
      look.face_style = "old";
      if (look.beard?.style && look.beard.style !== "none") look.beard = { ...look.beard, color: "#E8E8EC" };
      if (look.hair && typeof look.hair === "object") look.hair = { ...look.hair, color: "#D8D8DC" };
      changed.push("old");
    }
    if (look.body === "strong" && !STRONG.test(about)) { look.body = "man"; changed.push("not a superhero's body"); }
    if (YOUNG.test(about) && !["kid", "boy", "girl"].includes(look.body)) { look.body = "kid"; changed.push("a kid"); }
    // a child's hair isn't white or grey unless the words say so (the second local Blackwood plan gave twelve-year-old
    // Pip white hair: he read as an old man)
    const hc = typeof look.hair === "object" && typeof look.hair?.color === "string" && /^#[0-9a-fA-F]{6}$/.test(look.hair.color) ? look.hair.color : null;
    const pale = hc && ((c) => Math.min(...c) > 0xB0 && Math.max(...c) - Math.min(...c) < 40)([1, 3, 5].map((i) => parseInt(hc.slice(i, i + 2), 16)));
    if (YOUNG.test(about) && pale && !/\b(white|silver|grey|gray|pale|snowy|platinum)[- ]hair/.test(about)) { look.hair = { ...look.hair, color: "#3A2418" }; changed.push("a child's brown hair"); }
    if (ROBED.test(about) && !(look.outfit ?? []).some((o: any) => ["robe", "cloak", "cape"].includes(o?.item))) {
      look.outfit = [...(look.outfit ?? []).filter((o: any) => !["t-shirt", "shirt", "hoodie", "jacket", "suit"].includes(o?.item)), { item: "robe", color: "#3A3550" }];
      changed.push("in a robe");
    }
    if (changed.length) fixes.push(`${c.id}: the words say ${changed.join(", ")}: dressed for it`);
  }
  // the place's name on screen, over its first shot ("Blackwood Library")
  const placeName = text.match(PLACE_NAME)?.[1];
  if (placeName) {
    const first = s.beats.flatMap((b) => b.shots)[0];
    const l = locs.find((x) => x.id === first?.location);
    if (l && !l.caption) { l.caption = placeName; fixes.push(`${l.id}: the words name ${placeName}: its name on screen`); }
    // seen from the street: the building itself, facing down it, its name on the sign (not a random shop)
    if (l?.base === "street" && !(l.objects ?? []).some((o) => (o as any).hero)) {
      (l.objects ??= []).push({ kind: "building", id: slugId(placeName), hero: true, label: placeName } as never);
      fixes.push(`${l.id}: ${placeName} itself in the street, its name on it`);
    }
  }
  // a place someone sneaks into, or that the words call empty, has nobody in it but whoever the words name (the local
  // plan filled the library Pip sneaks into at night with four extras dressed like him: nobody could tell which was Pip)
  for (const b of s.beats) {
    const w = lower(wordsOf(b));
    if (!SNEAK.test(w) && !EMPTY.test(w)) continue;
    for (const l of beatLocs(s, b)) {
      const groups = (((l as any).extras ?? []) as { who?: string }[]);
      // ...and a "ghost" in the background when the words' only ghost is Master Corvus is him again, a stranger in black
      // (the second local plan): a word that says what a character is names that character, unless the words speak of
      // several ("ghosts")
      const isCharacter = (t: string) => [...aboutOf.values()].some((a) => new RegExp(`\\b${t}\\b`).test(a)) && !new RegExp(`\\b${t}(s|es)\\b`).test(lower(text));
      const keep = groups.filter((g) => (g.who ?? "").toLowerCase().split(/[^a-z]+/).some((t) => t.length > 3 && lower(text).includes(t) && !isCharacter(t)));
      if (keep.length < groups.length) {
        (l as any).extras = keep;
        fixes.push(`${l.id}: the words say ${SNEAK.test(w) ? "someone sneaks in" : "it's empty"}: no extras there`);
      }
    }
  }
  // one or two "extras" named for someone in the cast are that character again, a double in the crowd (the facts plan
  // had a Thomas and a Samuel among the fleeing extras, in their clothes)
  for (const l of s.locations ?? []) {
    const groups = (((l as any).extras ?? []) as { who?: string; count?: number }[]);
    const keep = groups.filter((g) => (g.count ?? 1) > 2 || !namedIn(s, g.who ?? "").length);
    if (keep.length < groups.length) {
      (l as any).extras = keep;
      fixes.push(`${l.id}: ${groups.filter((g) => !keep.includes(g)).map((g) => g.who).join(" and ")} in the crowd ${groups.length - keep.length > 1 ? "were" : "was"} the cast again: taken out`);
    }
  }
  s.beats.forEach((b) => {
    const w = lower(wordsOf(b));
    const here = beatLocs(s, b);
    const parts = clauses(b.narration ?? "");
    // a storm: every place of the beat (and the rooms after it: the storm goes on outside)
    if (STORM.test(w)) for (const l of [...here, ...rooms()]) if (l.weather !== "storm" && !l.state) { l.weather = "storm"; fixes.push(`${b.id}: the words say a storm: ${l.id} in a storm`); }
    // a library is rows of shelves, and "between the shelves" needs them
    const lib = LIBRARY.test(lower(text)) || here.some((l) => LIBRARY.test(lower(`${l.name ?? ""} ${l.id}`)));
    if (lib && (BETWEEN_SHELVES.test(w) || LIBRARY.test(w))) for (const l of here.filter((x) => (x.base ?? "room") === "room" && !x.same_as)) {
      // a library looks like one: wooden floor, stone walls (left open, the room photos make a modern house's hallway:
      // glossy parquet and pale plaster, the Blackwood storyboard)
      const lx = l as any;
      if (!lx.floor?.material || !lx.walls?.material) {
        if (!lx.floor?.material) lx.floor = { ...(lx.floor ?? {}), material: "stone" };
        if (!lx.walls?.material) lx.walls = { ...(lx.walls ?? {}), material: "stone" };
        fixes.push(`${l.id}: a library: a stone floor and walls`);
      }
      const shelves = (l.objects ?? []).filter((o) => ["bookshelf", "shop-shelf"].includes(o.kind));
      // already in aisles: still rows of them going back (one shelf "in aisles" is not a library: the local plan)
      const rows = shelves.filter((o) => o.zone === "aisles");
      if (rows.length && rows.reduce((n, o) => n + (Number((o as any).count) || 1), 0) >= 12) continue;
      if (rows.length) rows.forEach((o, k) => { if (k === 0) (o as any).count = Math.max(Number((o as any).count) || 1, 12); });
      else if (shelves.length) shelves.forEach((o, k) => { o.zone = "aisles"; (o as any).count = Math.max(Number((o as any).count) || 1, k === 0 ? 12 : 1); });
      else (l.objects ??= []).push({ kind: "bookshelf", id: "stacks", zone: "aisles", count: 12 } as never);
      fixes.push(`${b.id}: a library: rows of shelves with aisles between them in ${l.id}`);
    }
    // a book the words name, not in anyone's hands: a big open book in the place, and the beat shows it
    const bm = w.match(BOOK_THING);
    if (bm && !parts.some((p) => BOOK_THING.test(lower(p)) && HOLD.test(lower(p)))) {
      const room = here.find((l) => (l.base ?? "room") === "room" && !l.same_as) ?? rooms()[0];
      if (room) {
        let book = (room.objects ?? []).find((o) => o.kind === "open-book")
          ?? (room.objects ?? []).find((o) => /book/.test(`${o.id ?? ""}`) && ["custom", "podium"].includes(o.kind));
        if (book && book.kind !== "open-book") { book.kind = "open-book"; delete (book as any).parts; (book as any).hero = true; fixes.push(`${b.id}: the ${bm[0]}: an open book on a lectern in ${room.id}`); }
        if (!book) { book = { kind: "open-book", id: "book", hero: true } as never; (room.objects ??= []).push(book!); fixes.push(`${b.id}: the words name ${bm[0]}: an open book on a lectern in ${room.id}`); }
        const id = book!.id ?? book!.kind;
        if (!b.shots.some((sh) => sh.shot === "detail" && sh.subject === id)) {
          const cl = parts.find((p) => BOOK_THING.test(lower(p)));
          const sh = b.shots.find((x) => !x.in_frame.length && x !== b.shots[0]) ?? b.shots.find((x) => !x.in_frame.length);
          const det = { shot: "detail", location: room.id, in_frame: [], focus: null, subject: id, faces: {}, poses: {}, actions: {}, prop: null, effect: null, sfx: null, on_screen_text: null } as unknown as Shot;
          if (sh && (b.shots.indexOf(sh) > 0 || b.shots.length === 1)) Object.assign(sh, det, { in_frame: [], holds: undefined, direction: undefined });
          else b.shots.splice(Math.min(1, b.shots.length), 0, det);
          const at = b.shots.findIndex((x) => x.shot === "detail" && x.subject === id);
          if (at > 0 && cl && parts.indexOf(cl) > 0) b.shots[at]!.cue = cueOf(cl);
          fixes.push(`${b.id}: the words name ${bm[0]}: a close look at it`);
        }
      }
    }
    // an oven the words name ("left his oven burning overnight", "A pie oven caught fire"): the place's oven, and the
    // beat shows it, in the copy of the room the beat is in (on fire or not)
    const om = w.match(OVEN_WORD);
    if (om) {
      const at = here.map((l) => [l, l.same_as ? locs.find((x) => x.id === l.same_as) : l] as const).find(([, r]) => r && (r.base ?? "room") === "room");
      const objs = at?.[1]?.objects ?? [];
      const oven = objs.find((o) => o.id === "oven") ?? objs.find((o) => o.kind === "bread-oven") ?? objs.find((o) => o.kind === "fireplace") ?? objs.find((o) => o.kind === "stove");
      if (at && oven) {
        if (!oven.id) oven.id = oven.kind;
        const id = oven.id;
        if (!b.shots.some((sh) => sh.shot === "detail" && sh.subject === id)) {
          const sh = b.shots.find((x) => !x.in_frame.length && x !== b.shots[0] && x.location === at[0].id);
          const det = { shot: "detail", location: at[0].id, in_frame: [], focus: null, subject: id, faces: {}, poses: {}, actions: {}, prop: null, effect: null, sfx: null, on_screen_text: null } as unknown as Shot;
          if (sh) { Object.assign(sh, det, { in_frame: [], holds: undefined, direction: undefined }); delete (sh as { coverage?: boolean }).coverage; }
          else b.shots.splice(Math.min(1, b.shots.length), 0, det);
          const k = b.shots.findIndex((x) => x.shot === "detail" && x.subject === id);
          // the close look comes on the oven's own words, from the comma or sentence before them ("left his oven
          // burning overnight", after "In September 1666, Thomas Farriner, a baker,"). Words that open the beat ("A pie
          // oven caught fire and spread...") open it with the close look: second, it came a line late, on "and
          // spread". (A beat of one sentence is not opened by its oven words: the remake showed the oven on "In
          // September 1666".) The video's opening shot stays the place.
          const nar = b.narration ?? "";
          const ow = lower(nar).search(OVEN_WORD);
          const from = ow < 0 ? -1 : Math.max(...[",", ".", ";", ":", "!", "?", "…"].map((c) => nar.lastIndexOf(c, ow))) + 1;
          if (k > 0 && from > 0) b.shots[k]!.cue = cueOf(nar.slice(from));
          else if (k > 0 && from === 0 && s.beats.indexOf(b) > 0) b.shots.unshift(...b.shots.splice(k, 1));
          fixes.push(`${b.id}: the words name ${om[0]}: a close look at it`);
        }
      }
    }
    for (const part of parts) {
      const p = lower(part);
      // "he" is whoever was named last, the story's point of view: a ghost or a creature named in passing doesn't take it
      const pov = namedIn(s, p).filter((id) => people.includes(id) && (((s.characters ?? []).find((c) => c.id === id) as any)?.look?.special ?? "none") === "none");
      const who = pov[0] ?? subject;
      if (pov.length) subject = pov[0];
      // whoever the words name is on screen in that beat (the funny local plan never once showed Pip, the prankster)
      for (const id of namedIn(s, p)) {
        if (b.shots.some((sh) => sh.in_frame.includes(id))) continue;
        const had = b.shots.length;
        const sh = shotFor(b, id, { fixes, why: `the words name ${id}`, cue: parts.indexOf(part) > 0 ? cueOf(part) : undefined });
        // a new shot stands where the words name them, not at the beat's end (Pip giggled mid-beat, and was seen 14 s later)
        if (b.shots.length > had && parts.length > 1) {
          b.shots.pop();
          b.shots.splice(Math.min(had, Math.max(1, Math.round((had * parts.indexOf(part)) / parts.length))), 0, sh);
        }
        if (LAUGH.test(p)) (sh as any).faces = { ...((sh as any).faces ?? {}), [id]: "grin" };
        fixes.push(`${b.id}: the words name ${id}: on screen`);
      }
      if (!who) continue;
      const cue = parts.indexOf(part) > 0 ? cueOf(part) : undefined;
      // a thing in their hands: they hold it in every shot of theirs in this beat (the continuity guardian carries it on)
      if (HOLD.test(p)) for (const [kind, re] of Object.entries(HELD_WORDS)) {
        if (!re.test(p)) continue;
        let any = false;
        for (const sh of b.shots) if (sh.in_frame.includes(who) && sh.shot !== "detail" && sh.holds?.[who] !== kind) { sh.holds = { ...(sh.holds ?? {}), [who]: kind }; any = true; }
        if (!b.shots.some((sh) => sh.in_frame.includes(who))) { const sh = shotFor(b, who, { fixes, why: `${who} holds the ${kind}`, cue }); sh.holds = { ...(sh.holds ?? {}), [who]: kind }; any = true; }
        if (any) fixes.push(`${b.id}: the words put a ${kind} in ${who}'s hands: holding it`);
        if (HIGH.test(p.replace(re, " ")) && !b.shots.some((sh) => sh.actions?.[who] === "raise")) {
          const sh = shotFor(b, who, { free: true, fixes, why: `${who} holds the ${kind} up`, cue });
          sh.actions = { ...(sh.actions ?? {}), [who]: "raise" };
          sh.holds = { ...(sh.holds ?? {}), [who]: kind };
          fixes.push(`${b.id}: the words say up high: ${who} raises the ${kind}`);
        }
        break;
      }
      // pouring or sprinkling it out: what it comes from in their hands, tipped out on screen (the funny video showed
      // Pip grinning, empty-handed, for "added a lot of nutmeg!", the prank the whole story turns on). Not over a thing
      // already in their hands (Barnaby's pudding stays a pudding)
      const poured = POURED.find(([, re]) => re.test(p));
      if (poured && POUR.test(p)) {
        // whoever the words name nearest before it does it, a sprite or a creature too (Pip is one: the "he" of the
        // story stayed Barnaby, who was carrying the pudding)
        const verb = p.search(POUR);
        const named = namedIn(s, p).map((id) => {
          const c = (s.characters ?? []).find((x) => x.id === id);
          const ps = (c ? nameWords(c) : [id]).filter((x) => x.length >= 3).map((x) => p.search(new RegExp(`\\b${x}\\b`))).filter((k) => k >= 0 && k < verb);
          return [id, ps.length ? Math.max(...ps) : -1] as const;
        }).filter(([, k]) => k >= 0).sort((a, z) => z[1] - a[1]);
        const doer = named[0]?.[0] ?? who;
        const kind = poured[0];
        // (only someone doing it: "The ground shook as water flooded the street" names no one and no "he")
        const someone = named.length > 0 || /\b(he|she|they|we|i)\b/.test(p.slice(0, verb));
        if (someone && !b.shots.some((sh) => sh.actions?.[doer] === "pour")) {
          const sh = shotFor(b, doer, { free: true, fixes, why: `${doer} pours it out`, cue });
          if (!sh.holds?.[doer] || sh.holds[doer] === kind) {
            sh.actions = { ...(sh.actions ?? {}), [doer]: "pour" };
            // (theirs in every shot of the beat that has free hands, so it doesn't come and go between the cuts)
            for (const x of b.shots) if (x.in_frame.includes(doer) && x.shot !== "detail" && !x.holds?.[doer]) x.holds = { ...(x.holds ?? {}), [doer]: kind };
            fixes.push(`${b.id}: the words have ${doer} pour out ${p.match(poured[1])![0]}: a ${kind}, tipped out`);
          }
        }
      }
      // coming in through a door: a room with a door (to the outside when it's night or a storm), and they come through it
      if (ENTER.test(p) && !b.shots.some((sh) => ["walk-in", "sneak-in", "run-in"].includes(sh.actions?.[who] ?? ""))) {
        const room = here.find((l) => (l.base ?? "room") === "room" && !l.same_as) ?? rooms().find((l) => s.beats.some((x) => x !== b && x.shots.some((sh) => sh.location === l.id)));
        if (room) {
          let door = (room.objects ?? []).find((o) => o.kind === "door");
          if (!door) { door = { kind: "door", id: "doors", zone: "back-wall" } as never; (room.objects ??= []).push(door!); }
          if (!(door as any).leads && (NIGHT.test(lower(text)) || STORM.test(lower(text)) || RAIN.test(lower(text)) || locs.some((l) => l.base !== "room"))) (door as any).leads = "outside";
          const act = SNEAK.test(p) ? "sneak-in" : /\b(burst\w*|ran|run\w*|rush\w*|dash\w*)\b/.test(p) ? "run-in" : "walk-in";
          const sh = shotFor(b, who, { wide: true, free: true, fixes, why: `${who} comes in`, cue, loc: room.id }) ;
          sh.location = room.id;
          sh.actions = { ...(sh.actions ?? {}), [who]: act };
          if (["tracking", "follow"].includes(sh.shot) && sh.focus !== who) sh.focus = who;
          const dir = (sh as any).direction;
          if (dir?.[who]) delete dir[who];
          fixes.push(`${b.id}: the words say ${who} comes in through the door: ${act} through it, in ${room.id}`);
        }
      }
      // the beat opens on the empty room before they come in: the door itself instead, shut (in the storm), so it opens
      // on them in the next shot (the Blackwood storyboard opened on an empty room that said nothing)
      if (ENTER.test(p)) {
        const inShot = b.shots.find((x) => ["walk-in", "sneak-in", "run-in"].includes(x.actions?.[who] ?? ""));
        const room = inShot ? locs.find((l) => l.id === inShot.location) : undefined;
        const door = (room?.objects ?? []).find((o) => o.kind === "door") as any;
        const empty = inShot && door ? b.shots.slice(0, b.shots.indexOf(inShot)).find((x) => !(x.in_frame ?? []).length && x.location === room!.id && ["establishing", "aerial"].includes(x.shot)) : undefined;
        if (empty) {
          empty.shot = "detail";
          (empty as any).subject = door.id ?? door.kind;
          empty.focus = null;
          fixes.push(`${b.id}: before ${who} comes in: the door, shut`);
        }
      }
      if (!ENTER.test(p) && SNEAK.test(p) && !b.shots.some((sh) => ["sneak", "sneak-in"].includes(sh.actions?.[who] ?? ""))) {
        const sh = shotFor(b, who, { wide: true, free: true, fixes, why: `${who} sneaks`, cue });
        sh.actions = { ...(sh.actions ?? {}), [who]: "sneak" };
        fixes.push(`${b.id}: the words say ${who} sneaks: sneaking`);
      }
      // creeping, not running (the local plan had Pip run away through the woods while the words say he sneaks)
      if (SNEAK.test(p) && !RUN.test(p)) for (const sh of b.shots) {
        const was = sh.actions?.[who];
        if (was !== "run-away" && was !== "run-in") continue;
        sh.actions = { ...sh.actions, [who]: was === "run-in" ? "sneak-in" : "sneak" };
        fixes.push(`${b.id}: the words say ${who} sneaks: creeping, not running`);
      }
      if (SNEAK.test(p) && !comedyStory) for (const sh of b.shots) {
        // sneaking in is tense: worried, not the default smile (the storyboard's grinning burglar)
        if (["sneak", "sneak-in"].includes(sh.actions?.[who] ?? "") && [undefined, "neutral", "happy", "grin"].includes((sh as any).faces?.[who])) {
          (sh as any).faces = { ...((sh as any).faces ?? {}), [who]: "worried" };
          fixes.push(`${b.id}: ${who} sneaks: worried`);
        }
      }
      // peeking over the covers (PR 2, "I slowly peek over the covers"): whoever lies in bed in this beat lifts their head
      // and looks over the covers, in their close-up if there is one (filmed from the foot of the bed: covers.py). Only
      // someone already lying in bed: a bed isn't invented for it
      if (PEEK.test(p) && !b.shots.some((sh) => sh.actions?.[who] === "peek-over-covers")) {
        const lying = b.shots.filter((sh) => sh.in_frame.includes(who) && (sh as any).poses?.[who] === "sleep");
        const sh = lying.find((x) => x.shot === "close-up-reaction" && x.focus === who) ?? lying[0];
        if (sh) {
          sh.actions = { ...(sh.actions ?? {}), [who]: "peek-over-covers" };
          fixes.push(`${b.id}: the words say ${who} peeks over the covers: lying in bed, the head comes up over them`);
        }
      }
      // searching: looking around (or along the ground)
      if (SEARCH.test(p) && !b.shots.some((sh) => ["search", "look-around"].includes(sh.actions?.[who] ?? ""))) {
        const sh = shotFor(b, who, { free: true, fixes, why: `${who} searches`, cue });
        sh.actions = { ...(sh.actions ?? {}), [who]: /\b(ground|floor|dirt|sand|grass)\b/.test(p) ? "search" : "look-around" };
        fixes.push(`${b.id}: the words say ${who} searches: looking around`);
      }
      // a sound behind them: they freeze and look back, afraid
      if (HEAR_BEHIND.test(p) && !b.shots.some((sh) => sh.actions?.[who] === "look-back")) {
        const sh = shotFor(b, who, { free: true, fixes, why: `${who} hears something behind`, cue });
        sh.actions = { ...(sh.actions ?? {}), [who]: "look-back" };
        (sh as any).faces = { ...((sh as any).faces ?? {}), [who]: "scared" };
        if (sh.shot === "detail" || sh.shot === "establishing" || sh.shot === "aerial") sh.shot = "wide-player";
        fixes.push(`${b.id}: the words say ${who} hears something behind: looks back, scared`);
      }
      // a ghost glides: out of the depth toward whoever is there, both in the shot
      if (GLIDE.test(p)) {
        const glider = namedIn(s, p).find((id) => id !== who) ?? namedIn(s, p)[0];
        const glides = b.shots.find((sh) => sh.actions?.[glider ?? ""] === "glide");
        // the plan has them glide already: whoever they glide toward reacts to it (not walking at it, unafraid)
        const other0 = glider && (who !== glider ? who : people.find((id) => id !== glider));
        if (glides && ["over-shoulder", "two-shot", "close-up-reaction", "push-in", "detail", "establishing", "aerial"].includes(glides.shot)) {
          // over a shoulder or close, nobody sees them glide out of the depth (the local plan's over-shoulder: a head
          // filled half the frame and the ghost was already beside him)
          fixes.push(`${b.id}: ${glider} glides: a wide shot (not ${glides.shot}) to see it`);
          glides.shot = "wide-player";
          glides.focus = glider;
        }
        // ...and stays afraid while it's beside them, the rest of the beat (the Blackwood video smiled at the ghost)
        if (glides && other0) for (const sh of b.shots.slice(b.shots.indexOf(glides) + 1)) {
          if (sh.in_frame.includes(other0) && sh.in_frame.includes(glider!) && [undefined, "neutral", "happy", "grin"].includes((sh as any).faces?.[other0])) {
            (sh as any).faces = { ...((sh as any).faces ?? {}), [other0]: "scared" };
            fixes.push(`${b.id}: ${glider} is beside ${other0}: still scared`);
          }
        }
        if (glides && other0 && glides.in_frame.includes(other0)) {
          const act = glides.actions?.[other0] ?? "";
          const face = (glides as any).faces?.[other0];
          const walksAt = ["walk", "walk-forward"].includes(act), calm = [undefined, "neutral", "happy"].includes(face);
          if (walksAt) glides.actions = { ...(glides.actions ?? {}), [other0]: "flinch" };
          if (walksAt || calm) {
            (glides as any).faces = { ...((glides as any).faces ?? {}), [other0]: "scared" };
            fixes.push(`${b.id}: ${glider} glides toward ${other0}: ${other0} ${walksAt ? "flinches, " : "is "}scared`);
          }
        }
        if (glider && !glides) {
          const sh = shotFor(b, glider, { wide: true, free: true, fixes, why: `${glider} glides`, cue: cueOf(part) });
          sh.actions = { ...(sh.actions ?? {}), [glider]: "glide" };
          const other = who !== glider ? who : people.find((id) => id !== glider);
          if (other && !sh.in_frame.includes(other)) sh.in_frame = [...sh.in_frame, other];
          if (other && [undefined, "neutral", "happy"].includes((sh as any).faces?.[other])) (sh as any).faces = { ...((sh as any).faces ?? {}), [other]: "scared" };
          if (["over-shoulder", "two-shot", "close-up-reaction", "push-in", "detail", "establishing", "aerial"].includes(sh.shot)) sh.shot = "wide-player";
          sh.focus = glider;
          if (b.shots.indexOf(sh) > 0 && !sh.cue) sh.cue = cueOf(part);
          fixes.push(`${b.id}: the words say ${glider} glides: gliding toward ${other ?? "the camera"}`);
        }
      }
    }
  });
}

/** Repair a directed plan so the pictures follow the words. Returns what it changed (shown as the director's fixes). */
// eating, sneezing, something bursting, the mess it leaves, and baking: shown, not only said. The funny video's King
// "took a bite", "let out a HUGE sneeze", "the pudding exploded" and "Dignitaries were covered in red!" while he looked
// around, smug, with empty hands, in a clean hall; the facts video's baker "baked bread" with nothing in his hands.
const EAT = /\b(took a bite|takes? a bite|taking a bite|bit into|bites? into|ate|eats|eating|munch\w*|chomp\w*|gobbl\w*|devour\w*|tast(?:e|es|ed|ing))\b/;
const SNEEZE = /\b(sneez\w*|achoo|a-choo)\b/;
const BURST = /\b(explod\w*|splatter\w*|splat\w*|blew up|blows up|blown up|burst (?:open|apart|everywhere)|went flying everywhere)\b/;
const COVERED = /\b(covered|coated|splattered|smeared|drenched|caked|dripping)\s+(?:in|with)\s+([^,.;!?]{1,40})/;
const BAKE = /\b(bak(?:e|es|ed|ing)|(?:mak(?:e|es|ing)|made|knead\w*)\s+(?:\w+\s+){0,2}?(?:bread|loaves|gingerbread|buns|rolls|pies))\b/;
const MESS_WORDS: [string, RegExp][] = [["soot", /\b(soot|ash|ashes|coal|grime|smoke)\b/], ["slime", /\b(slime|goo|ooze|snot)\b/],
  ["mud", /\b(mud|muddy|dirt|chocolate|gravy|sauce)\b/], ["flour", /\b(flour|sugar|cream|snow|powder|icing|dust)\b/]];
const FOODS = ["pudding", "bread"];  // kit "held" food: eaten from the hands, burst by a sneeze
const CROWD_WORDS = /\b(dignitar\w*|guests?|everyone|everybody|courtiers?|nobles?|lords?|ladies|crowd|audience|people|onlookers|servants|all of them)\b/;
const PRONOUN = /^\s*(?:and\s+|then\s+|suddenly,?\s+)*(he|she|they|it)\b/;

function eatSneezeBurst(s: Story, b: Beat, bi: number, roles: Map<string, string[]>, fixes: string[]) {
  const sents = (b.narration ?? "").split(/(?<=[.!?…])\s+/).filter(Boolean);
  if (!sents.length) return;
  const said = lower(sents.join(" "));
  if (!(EAT.test(said) || SNEEZE.test(said) || BURST.test(said) || COVERED.test(said) || BAKE.test(said))) return;
  const planned = () => b.shots.filter((sh) => !(sh as { coverage?: boolean }).coverage);
  const unowned = (t: string) => lower(t).replace(/\b[a-z]+['’]s\b/g, " ");
  // who's named in a piece of text, where (the last mention): by name or by the role the words gave them
  const mentions = (t0: string) => (s.characters ?? []).map((c) => [c.id, Math.max(roleAt(roles, c.id, t0),
    ...nameWords(c).filter((x) => x.length >= 3).map((x) => Math.max(-1, ...[...t0.matchAll(new RegExp(`\\b${x}\\b`, "g"))].map((m) => m.index!))))] as const)
    .filter(([, p]) => p >= 0).sort((a, z) => z[1] - a[1]);
  // who does it: the one named nearest before the words, in their sentence; "He ..." or no one: the last one named before
  const doer = (si: number, at: number): string | undefined => {
    const t0 = unowned(sents[si]!).slice(0, at);
    const here = PRONOUN.test(t0) ? undefined : mentions(t0)[0]?.[0];
    if (here) return here;
    for (let k = si - 1; k >= 0; k--) { const m = mentions(unowned(sents[k]!))[0]?.[0]; if (m) return m; }
    return planned().find((sh) => sh.focus)?.focus ?? undefined;
  };
  // their shot nearest those words (a close-up when one is about as near and close is wanted)
  const shotOf = (who: string, si: number, close: boolean) => {
    const ps = planned();
    const pos = (ps.length * si) / sents.length;
    return ps.filter((sh) => sh.in_frame.includes(who) && sh.shot !== "detail")
      .sort((a, z) => Math.abs(ps.indexOf(a) - pos) - (close && CLOSE.includes(a.shot) ? 0.6 : 0) - (Math.abs(ps.indexOf(z) - pos) - (close && CLOSE.includes(z.shot) ? 0.6 : 0)))[0];
  };
  const face = (sh: Shot, id: string, f: string, only?: string[]) => {
    const cur = (sh as { faces?: Record<string, string> }).faces?.[id];
    if (cur === f || (only && cur && !only.includes(cur))) return false;
    (sh as { faces?: Record<string, string> }).faces = { ...((sh as { faces?: Record<string, string> }).faces ?? {}), [id]: f };
    return true;
  };
  const before = lower(s.beats.slice(0, bi + 1).map(wordsOf).join(" "));
  const food = FOODS.find((k) => HELD_WORDS[k]!.test(said)) ?? FOODS.find((k) => HELD_WORDS[k]!.test(before));
  let sneezed: Shot | undefined;
  sents.forEach((t, si) => {
    const t0 = unowned(t);
    // a bite: the food up at the mouth, chomping, pleased with it
    const ate = EAT.exec(t0);
    const eater = ate ? doer(si, ate.index) : undefined;
    if (ate && eater && !planned().some((sh) => sh.actions?.[eater] === "eat")) {
      const sh = shotOf(eater, si, false);
      if (sh) {
        sh.actions = { ...(sh.actions ?? {}), [eater]: "eat" };
        if (food && !sh.holds?.[eater]) sh.holds = { ...(sh.holds ?? {}), [eater]: food };
        face(sh, eater, "happy", ["neutral", "smug", "grin"]);
        fixes.push(`${b.id}: the words say ${eater} eats: a bite${food ? ` of the ${food}` : ""}`);
      }
    }
    // a sneeze: ah... CHOO, eyes shut, then shocked (not the plan's smug face through it)
    const sn = SNEEZE.exec(t0);
    const sneezer = sn ? doer(si, sn.index) : undefined;
    if (sn && sneezer) {
      const had = planned().find((sh) => sh.actions?.[sneezer] === "sneeze");
      if (had) sneezed = had;
      else {
        const sh = shotOf(sneezer, si, true);
        if (sh) {
          sh.actions = { ...(sh.actions ?? {}), [sneezer]: "sneeze" };
          face(sh, sneezer, "shocked");
          if (b.shots.indexOf(sh) > 0 && !sh.cue) sh.cue = cueOf(t);  // the cut lands on "He let out a HUGE sneeze"
          sneezed = sh;
          fixes.push(`${b.id}: the words say ${sneezer} sneezes: a sneeze, shocked after it`);
        }
      }
    }
    // it bursts: on the sneeze that set it off (one in this beat), else in the shot of whoever has it
    const bang = BURST.exec(t0);
    if (bang && !b.shots.some((sh) => sh.effect === "splat")) {
      const thing = FOODS.find((k) => HELD_WORDS[k]!.test(t0)) ?? (HELD_WORDS.bucket!.test(t0) ? "bucket" : food);
      const sh = sneezed ?? (() => { const who = doer(si, bang.index); return who ? shotOf(who, si, false) : undefined; })();
      if (sh) {
        const holder = sh.focus && sh.in_frame.includes(sh.focus) ? sh.focus : sh.in_frame[0];
        if (thing && holder && !sh.holds?.[holder]) sh.holds = { ...(sh.holds ?? {}), [holder]: thing };
        sh.effect = "splat";
        sh.sfx = "splat";
        fixes.push(`${b.id}: the words say ${thing ? `the ${thing}` : "it"} bursts: it splats everywhere`);
      }
    }
    // covered in it: whoever the words name before it; a crowd ("Dignitaries were covered") is seen in a wide view of
    // the place after the burst (the burst covers everyone there)
    const cov = COVERED.exec(t0);
    if (cov) {
      const mess = MESS_WORDS.find(([, re]) => re.test(cov[2]!))?.[0] ?? "jam";
      const subj = t0.slice(0, cov.index);
      const named = PRONOUN.test(subj) ? doer(si, cov.index) : mentions(subj)[0]?.[0];
      const splat = planned().find((sh) => sh.effect === "splat");
      if (named && !CROWD_WORDS.test(subj)) {
        if (!planned().some((sh) => sh.covered?.[named])) {
          const sh = shotOf(named, si, false);
          if (sh) { sh.covered = { ...(sh.covered ?? {}), [named]: mess }; fixes.push(`${b.id}: the words say ${named} is covered in ${mess}: covered`); }
        }
      } else if (splat) {
        const after = b.shots.slice(b.shots.indexOf(splat) + 1);
        const seen = after.some((sh) => !(sh as { coverage?: boolean }).coverage && ["establishing", "wide-player", "aerial"].includes(sh.shot));
        if (!seen) {
          const who = splat.focus ?? splat.in_frame[0];
          const sh = { shot: "establishing", location: splat.location, in_frame: who ? [who] : [], focus: who ?? null, faces: who ? { [who]: "shocked" } : {},
            poses: {}, actions: {}, prop: null, effect: null, sfx: null, on_screen_text: null, cue: cueOf(t) } as unknown as Shot;
          let at = b.shots.indexOf(splat);
          while ((b.shots[at + 1] as { coverage?: boolean } | undefined)?.coverage) at++;
          b.shots.splice(at + 1, 0, sh);
          fixes.push(`${b.id}: the words say they're all covered: a view of the whole place after it bursts`);
        }
      }
    }
  });
  // baking: the baker with a tray of fresh loaves in the shot nearest the words (the role's hat and apron say "baker";
  // the bread says what he does)
  const bk = BAKE.exec(said);
  if (bk) {
    const si = Math.max(0, sents.findIndex((t) => BAKE.test(lower(t))));
    const who = doer(si, BAKE.exec(unowned(sents[si]!))?.index ?? 0);
    if (who && !planned().some((sh) => sh.holds?.[who] === "bread")) {
      const sh = planned().filter((x) => x.in_frame.includes(who) && !x.holds?.[who] && x.shot !== "detail" && !FAST.includes(x.actions?.[who] ?? ""))
        .sort((a, z) => Math.abs(planned().indexOf(a) - (planned().length * si) / sents.length) - Math.abs(planned().indexOf(z) - (planned().length * si) / sents.length))[0];
      if (sh) { sh.holds = { ...(sh.holds ?? {}), [who]: "bread" }; fixes.push(`${b.id}: the words say ${who} bakes: a tray of fresh bread in their hands`); }
    }
  }
}

/** The words put it in a place the story has: a shot is there. "The fire started in his bakery on Pudding Lane" was
 *  shown on the street outside (the true facts plan, 2026-12-09), so the bakery never caught. "in", "inside" or
 *  "into" and then a word of the place's own name ("bakery" for pudding-lane-bakery); "near the Tower" is only a
 *  landmark. When none of the beat's planned shots is there (or at its copy, on fire or afterwards), the one nearest
 *  that sentence moves there. */
const IN_PLACE = /\b(?:in|inside|into)\s+(?:his|her|their|the|a|an|its|our|my|that|this)?\s*([a-z][a-z'-]*)(?:\s+([a-z][a-z'-]*))?/g;
const PLACE_WORDS_NOT = new Set(["the", "of", "and", "a", "an", "on", "in", "at", "fire", "after", "afterwards", "night", "day"]);
function placeNamed(s: Story, fixes: string[]) {
  const locs = (s.locations ?? []).filter((l) => !l.same_as);
  const sing = (w: string) => w.replace(/'s$/, "").replace(/(?<=[a-z]{3})s$/, "");
  const wordsOfLoc = (l: Loc) => new Set(`${l.id} ${l.name ?? ""}`.toLowerCase().split(/[^a-z]+/).filter((w) => w.length > 2 && !PLACE_WORDS_NOT.has(w)).map(sing));
  const family = (id: string) => new Set([id, ...(s.locations ?? []).filter((x) => x.same_as === id).map((x) => x.id)]);
  for (const b of s.beats) {
    const ts = (b.narration ?? "").split(/(?<=[.!?…])\s+/).filter(Boolean);
    ts.forEach((t, si) => {
      for (const m of t.toLowerCase().matchAll(IN_PLACE)) {
        const said = [m[1], m[2]].filter(Boolean).map((w) => sing(w!));
        const named = locs.filter((l) => said.some((w) => wordsOfLoc(l).has(w)));
        if (named.length !== 1) continue;  // none, or more than one place it could be: leave it to the plan
        const l = named[0]!;
        const planned = b.shots.filter((sh) => !(sh as { coverage?: boolean }).coverage);
        if (!planned.length || planned.some((sh) => family(l.id).has(sh.location))) continue;
        const near = planned.filter((sh) => !["detail", "insert-prop"].includes(sh.shot))
          .sort((a, z) => Math.abs(planned.indexOf(a) - (planned.length * si) / ts.length) - Math.abs(planned.indexOf(z) - (planned.length * si) / ts.length))[0];
        if (!near) continue;
        fixes.push(`${b.id}: the words say "${m[0].trim()}": the shot is in ${l.id}, not ${near.location}`);
        near.location = l.id;
      }
    });
  }
}

// What the true Great Fire video showed with the sound off (2026-12-09): Thomas's bakery was three rows of bookshelves,
// a chandelier and candles, its stove where no shot saw it, so "left his oven burning overnight" was a man in a
// library; "A pie oven caught fire and spread to nearby houses" stayed inside, a smiling neighbour by the bookshelves;
// "New buildings were made of brick and stone" was a grassy field; the firefighters carried a bag.
const BAKERY = /\b(bakery|bakeries|bakehouse|bakers?|pie ?shop)\b/;
const BOOKISH = /\b(books?|library|libraries|bookshel\w*|scrolls?|scholars?)\b/;
export const OVEN_WORD = /\b(ovens?|stoves?|hearths?|furnaces?)\b/;
const OVENS = ["bread-oven", "fireplace", "stove"];
// a baker's table of loaves, made of the kit's shapes
const LOAVES = { kind: "custom", id: "loaves", zone: "right", parts: [
  { shape: "box", size: [3.0, 1.4, 0.15], at: [0, 0, 2.45], color: "#8A5A2E", material: "wood" },
  ...[[-1.3, -0.55], [1.3, -0.55], [-1.3, 0.55], [1.3, 0.55]].map(([x, y]) => ({ shape: "box", size: [0.15, 0.15, 2.4], at: [x, y, 1.2], color: "#6A4426", material: "wood" })),
  ...[-1.0, -0.33, 0.33, 1.0].map((x) => ({ shape: "sphere", size: [0.6, 0.95, 0.42], at: [x, 0, 2.72], color: "#C8873A", material: "plastic" })),
] };
function placeLooks(s: Story, fixes: string[]) {
  const words = s.beats.map((b) => (b.narration ?? "").toLowerCase()).join(" ");
  // a saved object that is a character or a piece of one (the Blackwood ghost, saved as "master-corvus", stood in
  // the 1666 bakery as three grey glass cylinders)
  for (const l of s.locations ?? []) {
    const bad = (l.objects ?? []).filter((o: any) => o.kind === "custom" && o.saved_as && !worthKeeping(String(o.saved_as), o.parts ?? []));
    if (!bad.length) continue;
    l.objects = l.objects!.filter((o) => !bad.includes(o));
    fixes.push(`${l.id}: took out ${bad.map((o: any) => o.saved_as).join(", ")} (a saved object that isn't a thing)`);
  }
  for (const l of s.locations ?? []) {
    if (l.same_as || (l.base ?? "room") !== "room" || !BAKERY.test(`${l.id} ${l.name ?? ""}`.toLowerCase().replace(/[-_]/g, " "))) continue;
    const did: string[] = [];
    if ((l.objects ?? []).some((o) => o.kind === "bookshelf") && !BOOKISH.test(words)) { l.objects = l.objects!.filter((o) => o.kind !== "bookshelf"); did.push("no bookshelves"); }
    const objs = (l.objects ??= []);
    // a baker's brick oven, not a living-room fireplace (the London fire review, 2026-12-10: "a fireplace stands in
    // for the oven"); an older plan's fireplace oven becomes one
    for (const o of objs) if (o.kind === "fireplace" && o.id === "oven") { o.kind = "bread-oven"; did.push("a baker's brick oven, not a fireplace"); }
    if (!objs.some((o) => o.kind === "bread-oven" || o.kind === "fireplace")) { objs.push({ kind: "bread-oven", id: "oven", zone: "back-wall" } as never); did.push("its brick oven on the back wall"); }
    for (const o of objs) if (["center-back", "back"].includes(o.zone ?? "") && !(o as { hero?: boolean }).hero && !OVENS.includes(o.kind)) { o.zone = "left"; did.push(`the ${o.kind} to the side, out of the oven's way`); }
    for (const o of objs) if (o.kind === "stove" && !["left-wall", "right-wall"].includes(o.zone ?? "")) { o.zone = "right-wall"; did.push("the stove against a side wall, the oven's fire in view"); }
    if (!objs.some((o) => o.kind === "counter")) { objs.push({ kind: "counter", id: "counter", zone: "right" } as never); did.push("a counter"); }
    if (!objs.some((o) => o.kind === "sack")) { objs.push({ kind: "sack", id: "flour", zone: "corners", count: 2 } as never); did.push("sacks of flour"); }
    // the baker's table is the one with the loaves on it: the plan's own table when it has one (a second table found
    // no room, and the true facts video's bakery was built without bread)
    if (!objs.some((o) => o.id === "loaves")) {
      const table = objs.findIndex((o) => o.kind === "table");
      if (table >= 0) { objs[table] = { ...structuredClone(LOAVES), zone: objs[table]!.zone ?? "left" } as never; did.push("loaves on its table"); }
      else { objs.push(structuredClone(LOAVES) as never); did.push("a table of loaves"); }
    }
    if (did.length) fixes.push(`${l.id}: a bakery: ${did.join(", ")}`);
  }
}

/** "spread to nearby houses": that part of the beat is in the story's street (its one street), and they're scared. */
const SPREAD_TO = /\b(?:spread|spreads|spreading|leapt|leaped|jumped|raced|swept)\b(?:\s+[a-z']+){0,3}?\s+(?:to|into|through|across|along)\s+(?:the\s+)?(?:nearby|neighbou?ring|next-door|other|surrounding|wooden|whole)?\s*(?:houses|homes|buildings|streets?|city|town|neighbou?rhood|lanes?)\b/;
function spreadTo(s: Story, fixes: string[]) {
  const locs = s.locations ?? [];
  const streets = locs.filter((l) => !l.same_as && l.base === "street");
  if (streets.length !== 1) return;  // none, or which one isn't clear
  const st = streets[0]!;
  const family = new Set([st.id, ...locs.filter((x) => x.same_as === st.id).map((x) => x.id)]);
  for (const b of s.beats) {
    const text = (b.narration ?? "").toLowerCase();
    const m = SPREAD_TO.exec(text);
    if (!m) continue;
    const planned = b.shots.filter((sh) => !(sh as { coverage?: boolean }).coverage);
    if (!planned.length || planned.some((sh) => family.has(sh.location ?? ""))) continue;
    const pos = (planned.length * (m.index + m[0].length / 2)) / Math.max(1, text.length) - 0.5;
    const dist = (sh: Shot) => Math.abs(planned.indexOf(sh) - pos);
    const near = planned.filter((sh) => !["detail", "insert-prop", "close-up-reaction"].includes(sh.shot)).sort((a, z) => dist(a) - dist(z))[0];
    if (!near) continue;
    const fire = locs.find((x) => x.same_as === st.id && /-fire$/.test(x.id));
    near.location = (fire ?? st).id;
    // the cut comes on the words (the true facts video cut to the street on "houses.", the beat's last word)
    if (planned.indexOf(near) > 0 && !near.cue) near.cue = cueOf((b.narration ?? "").slice(m.index));
    for (const id of near.in_frame) if (["happy", "grin", "smug", "neutral", undefined].includes((near as any).faces?.[id])) (near as any).faces = { ...((near as any).faces ?? {}), [id]: "scared" };
    fixes.push(`${b.id}: the words say "${m[0]}": that shot is in ${near.location}`);
  }
}

/** Words about buildings ("New buildings were made of brick and stone", "the city was rebuilt") are shown in a
 *  street of them, not on open land with a few far off. */
const BUILT = /\b(?:new|rebuilt|built)\s+(?:[a-z]+\s+){0,2}?(?:buildings|houses|homes|streets|city|town)\b|\b(?:buildings|houses|homes)\s+(?:were|was|are)\s+(?:made|built|rebuilt)\b|\brebuil(?:t|d|ding)\b/;
function builtStreets(s: Story, fixes: string[]) {
  const locs = s.locations ?? [];
  for (const b of s.beats) {
    if (!BUILT.test((b.narration ?? "").toLowerCase())) continue;
    for (const id of new Set(b.shots.map((sh) => sh.location))) {
      const l = locs.find((x) => x.id === id && !x.same_as);
      if (!l || l.base !== "outdoor") continue;
      l.base = "street";
      fixes.push(`${b.id}: the words are about buildings: ${l.id} is a street of them, not open land`);
    }
  }
}

/** Firefighters carry buckets (the true Great Fire video's carried a bag). */
const FIRE_CREW = /\b(fire ?fighters?|fire ?m[ae]n|fire brigade|fire crew|bucket chain)\b/;
function fireCrews(s: Story, fixes: string[]) {
  for (const c of (s.characters ?? []).filter((x) => FIRE_CREW.test(`${x.id} ${x.name ?? ""}`.toLowerCase().replace(/-/g, " ")))) {
    let n = 0;
    for (const b of s.beats) for (const sh of b.shots) {
      if (!sh.in_frame.includes(c.id) || sh.shot === "detail" || sh.holds?.[c.id] === "bucket") continue;
      if (sh.holds?.[c.id] || sh.actions?.[c.id] === "carry") { sh.holds = { ...(sh.holds ?? {}), [c.id]: "bucket" }; n++; }
    }
    if (n) fixes.push(`${c.id}: firefighters: a bucket in their hands`);
  }
}

/** fixStory without the hook's preview (src/lib/hook.ts): the preview shots and their place are a flash-forward, not
 *  the story, so the rules below don't see them (the burning city of the opening doesn't set the bakery on fire in
 *  beat 1, and the bakery standing whole in beat 2 doesn't put the opening's fire out). A beat that is all preview is
 *  left out while the rules run; a beat with a preview and its own shots keeps its own shots. */
export function fixStory(s: Story, comedy = false): string[] {
  const isPreview = (x: unknown) => (x as { preview?: unknown }).preview === true;
  const beats = s.beats;
  const held = beats.map((b) => b.shots.map((sh, i) => [i, sh] as const).filter(([, sh]) => isPreview(sh)));
  const allPreview = new Set(beats.filter((b) => b.shots.length && b.shots.every(isPreview)));
  const heldLocs = (s.locations ?? []).filter(isPreview);
  if (!held.some((h) => h.length) && !heldLocs.length) return fixPlan(s, comedy);
  for (const b of beats) if (!allPreview.has(b)) b.shots = b.shots.filter((sh) => !isPreview(sh));
  s.beats = beats.filter((b) => !allPreview.has(b));
  if (s.locations) s.locations = s.locations.filter((l) => !isPreview(l));
  try {
    return fixPlan(s, comedy);
  } finally {
    s.beats = beats;
    beats.forEach((b, k) => { if (!allPreview.has(b)) for (const [i, sh] of held[k]!) b.shots.splice(i, 0, sh); });
    if (heldLocs.length) (s.locations ??= []).push(...heldLocs);
  }
}

/** A bolt checked as many times as the words say (PR 2, owner 2026-12-15: "make the bolt check count match the words"):
 *  every bolt-check shot gets `checks` from its beat's narration ("three times" 3, "twice" 2, "double-checked" 2, "again
 *  and again" 3, no number once), at most MAX_CHECKS; a shot with no bolt-check carries none. */
function countChecks(s: Story, fixes: string[]) {
  for (const b of s.beats) {
    b.shots.forEach((sh, i) => {
      const x = sh as { object_moves?: Record<string, string>; checks?: number };
      const oid = Object.entries(x.object_moves ?? {}).find(([, m]) => m === "bolt-check")?.[0];
      if (!oid) {
        if (x.checks !== undefined) { delete x.checks; fixes.push(`${b.id} shot ${i + 1}: no bolt is checked here, so no count of checks`); }
        return;
      }
      const said = checksSaid(b.narration ?? "");
      const n = Math.min(MAX_CHECKS, said?.n ?? 1);
      if (x.checks === n) return;
      x.checks = n;
      fixes.push(`${b.id} shot ${i + 1}: ${said?.said ? `the words say "${said.said}"` : "the words give no number"}: the ${oid} is checked ${timesWord(n)}`
        + (said && said.n > MAX_CHECKS ? ` (at most ${MAX_CHECKS} in one close look)` : ""));
    });
  }
}

function fixPlan(s: Story, comedy = false): string[] {
  const fixes: string[] = [];
  placeLooks(s, fixes);  // (first: the close-ups below look for the bakery's oven)
  showNamed(s, fixes);
  placeNamed(s, fixes);
  spreadTo(s, fixes);
  builtStreets(s, fixes);
  fireCrews(s, fixes);
  countChecks(s, fixes);
  const locs = s.locations ?? [];
  const year = storyYear(s);
  const firedAt = new Set<string>();
  // the era of every place: the plan's own, or the story's year (the buildings and the clutter follow it)
  const byYear = (y: number) => (y < 500 ? "ancient" : y < 1500 ? "medieval" : y < 1750 ? "early-modern" : y < 1910 ? "industrial" : y < 1955 ? "war-era" : "modern");
  for (const l of locs) if (!l.era && !l.same_as && year !== null) { l.era = byYear(year); fixes.push(`${l.id}: set in ${year}: ${l.era} buildings and things`); }
  // a place later than the story's time, while its words never leave that time: back to the story's era (the true
  // Great Fire plan put "New buildings were made of brick and stone" in a modern city: London was rebuilt in the
  // 1670s). Words that jump ahead keep it: "today", "now", "years later", a later year.
  if (year !== null) {
    const ERAS = ["ancient", "medieval", "early-modern", "industrial", "war-era", "modern"];
    const own = byYear(year);
    const AHEAD = /\b(today|nowadays|now|modern|these days|centuries later|years later|still stands?|to this day)\b/;
    for (const l of locs) {
      if (l.same_as || !l.era || ERAS.indexOf(l.era) <= ERAS.indexOf(own)) continue;
      const words = s.beats.filter((b) => b.shots.some((sh) => sh.location === l.id)).map((b) => b.narration ?? "").join(" ");
      const later = [...words.matchAll(/\b(\d{3,4})\b/g)].some((m) => Number(m[1]) > year && byYear(Number(m[1])) === l.era);
      if (has(AHEAD, words) || later) continue;
      fixes.push(`${l.id}: ${l.era} buildings in a story set in ${year}, and its words stay there: ${own}`);
      l.era = own;
    }
  }
  for (const l of locs) {
    const old = l.era ? OLD_ERAS.has(l.era) : year !== null && year < 1900;
    if (!old) continue;
    const before = (l.objects ?? []).length;
    l.objects = (l.objects ?? []).filter((o) => !MODERN.has(o.kind));
    if (l.objects.length < before) fixes.push(`${l.id}: took out ${before - l.objects.length} thing${before - l.objects.length > 1 ? "s" : ""} from the wrong era`);
  }
  // fire only where the words make one (the second local Blackwood plan set the library on fire: glowing blobs on the
  // ceiling and sparks in every shot, while nothing in the words burns)
  const HOT = /\b(smoke|smoky|smould\w*|smold\w*|embers?)\b/;  // (a spark alone isn't a fire yet: it has to land)
  const storyFire = s.beats.some((b) => fireSaid(wordsOf(b)));
  const roles = rolesOf(s);
  /** The shot of beat b from which a place burns: where its "-fire" copy starts, else the shot nearest the sentence that
   *  starts the fire (-1: the words light nothing here) */
  const fireShot = (b: Beat, id: string) => {
    const had = b.shots.findIndex((sh) => sh.location === `${id}-fire`.slice(0, 24));
    if (had >= 0) return had;
    if (fireStart(wordsOf(b), storyFire) < 0) return -1;
    const ts = (b.narration ?? "").split(/(?<=[.!?…])\s+/).filter(Boolean);
    const at = Math.max(0, fireStart(b.narration ?? "", storyFire));
    return at > 0 ? Math.min(b.shots.length - 1, Math.round((b.shots.length * at) / ts.length)) : 0;
  };
  for (const l of locs) {
    const burning = (l.objects ?? []).some((o) => o.burning);
    if (l.state || (!burning && !(l.effects ?? []).some((e) => ["fire", "smoke", "embers"].includes(e)))) continue;
    const ids = new Set([l.id, ...locs.filter((x) => x.same_as === l.id).map((x) => x.id)]);
    const said = s.beats.some((b) => b.shots.some((sh) => ids.has(sh.location)) && (fireStart(wordsOf(b), storyFire) >= 0 || has(HOT, wordsOf(b))));
    // and from its first shot: a place seen before the words light it stands whole until then, and burns as a copy of
    // itself from there (the fire rule below: the facts plan's bakery burned from the hook, a beat before the spark)
    const fb = l.same_as ? undefined : s.beats.find((b) => b.shots.some((sh) => sh.location === l.id));
    const k = fb ? (fireShot(fb, l.id) < 0 && has(HOT, wordsOf(fb)) ? 0 : fireShot(fb, l.id)) : 0;
    const early = !!fb && (k < 0 || fb.shots.slice(0, k).some((sh) => sh.location === l.id));
    if (said && !early) continue;
    l.effects = (l.effects ?? []).filter((e) => !["fire", "smoke", "embers"].includes(e));
    for (const o of l.objects ?? []) if (o.burning) delete o.burning;
    fixes.push(said ? `${l.id}: on fire before the words light it: whole until then` : `${l.id}: the words never say fire: no fire there`);
  }
  // burned before the words burn it (handoff, 2026-12-08): the model can mark a place burned from its first shot. It
  // stands whole until the beat whose words say it burned (ash, ruins, "burned"); from there a burned copy of it is
  // used. When the words never burn it, it isn't burned at all.
  for (const l of [...locs]) {
    if (l.state !== "burned" || l.same_as) continue;
    const at = s.beats.findIndex((b) => { const w = lower(wordsOf(b)); return has(ASH, w) || /\b(burned|burnt)\b/.test(w); });
    const first = s.beats.findIndex((b) => b.shots.some((sh) => sh.location === l.id));
    if (first < 0 || (at >= 0 && first >= at)) continue;
    delete l.state;
    if (at < 0) { fixes.push(`${l.id}: the words never burn it: shown whole`); continue; }
    const id = `${l.id}-after`.slice(0, 24);
    if (!locs.some((x) => x.id === id)) locs.push({ id, name: `${l.name ?? l.id} afterwards`, same_as: l.id, state: "burned", time: has(NIGHT, lower(wordsOf(s.beats[at]!))) ? "night" : "dawn", mood: "gloomy" });
    for (const b of s.beats.slice(at)) for (const sh of b.shots) if (sh.location === l.id) sh.location = id;
    fixes.push(`${l.id}: burned before the words say so: whole until ${s.beats[at]!.id}, burned from there`);
  }
  const carried = { place: null as string | null, hands: {} as Record<string, string> };  // what each person held a shot ago
  const storyWords = lower(s.beats.map(wordsOf).join(" "));
  s.beats.forEach((b, bi) => {
    const w = lower(wordsOf(b));
    const here = beatLocs(s, b);
    // a shot made for people has people in it (the overnight test, 2026-12-08: a scary plan from the small model had
    // its two characters in no shot at all): whoever the words name, else the lead; two for a two-shot
    const cast = (s.characters ?? []).map((c) => c.id);
    for (const sh of b.shots) {
      if (!cast.length || !PEOPLE_SHOTS.includes(sh.shot) || sh.in_frame.length) continue;
      const named = cast.filter((id) => w.includes(lower(String((s.characters ?? []).find((c) => c.id === id)?.name ?? id)).split(" ").pop()!));
      const pick = [...named, ...cast.filter((id) => !named.includes(id))].slice(0, ["two-shot", "over-shoulder"].includes(sh.shot) ? 2 : 1);
      if (sh.shot === "over-shoulder" && pick.length < 2) sh.shot = "close-up-reaction";
      sh.in_frame = pick;
      sh.focus = pick[0];
      (sh as Record<string, any>).faces = { ...((sh as Record<string, any>).faces ?? {}), ...Object.fromEntries(pick.map((id) => [id, (sh as Record<string, any>).faces?.[id] ?? "neutral"])) };
      fixes.push(`${b.id}: a ${sh.shot} with nobody in it: ${pick.join(" and ")} in it`);
    }
    // a group the words name fills the place (fleeing when they run)
    const group = w.match(GROUPS)?.[1];
    if (group) for (const l of here) {
      if ((l.extras as unknown[] | undefined)?.length || l.state) continue;
      l.extras = [{ who: group, count: 8, activity: has(RUN, w) ? "flee" : has(CARRY, w) ? "carry" : /soldier|troop|army|guard/.test(group) ? "guard" : "watch", zone: "background", look: {} }];
      fixes.push(`${b.id}: the words name ${group}: a crowd of them in ${l.id}`);
    }
    // a role the words name is someone on screen in that beat
    // (not a possessive: "the King's table" puts no king on screen) and someone the words call it is it ("Thomas is a
    // baker": the facts plan got a second baker beside him)
    const unowned = w.replace(/\b[a-z]+['’]s\b/g, " ");
    for (const [re, name, look] of ROLES) {
      if (!re.test(unowned) || !b.shots.length) continue;
      const calls = (c: { id: string; name?: string | null }) => {
        const ws = nameWords(c).filter((x) => x.length >= 3);
        return ws.length > 0 && new RegExp(`\\b(${ws.join("|")})(?:,|\\s+(?:is|was))\\s+(?:a|an|the)\\s+(?:[a-z'’-]+\\s+){0,3}${re.source}`).test(storyWords);
      };
      const known = (s.characters ?? []).find((c) => re.test(nameWords(c).join(" "))) ?? (s.characters ?? []).find(calls);
      const id = known?.id ?? name.replace(/^the /, "").replace(/\s+/g, "-");
      if (!known) {
        (s.characters ??= []).push({ id, name: name[0]!.toUpperCase() + name.slice(1), kind: "person", look, label: null } as never);
        fixes.push(`${b.id}: the words name ${name}: added ${name}, dressed for the part`);
      }
      if (!b.shots.some((sh) => sh.in_frame.includes(id))) {
        const sh = b.shots.find((x) => x.in_frame.length < 4 && !["detail", "aerial"].includes(x.shot)) ?? b.shots[0]!;
        if (sh.in_frame.length < 4) {
          sh.in_frame = [...sh.in_frame, id];
          sh.focus = id;
          (sh as Record<string, unknown>).faces = { ...((sh as Record<string, any>).faces ?? {}), [id]: "neutral" };
          if (sh.shot === "establishing" || sh.shot === "aerial") sh.shot = "wide-player";
          fixes.push(`${b.id}: ${name} is on screen when the words name them`);
        }
      }
    }
    // the pictures follow the words: shots of someone the words name later in the beat come after the shots of whom they
    // name first, and cut in on their words (the funny video's "But Pip, a mischievous sprite, added a lot of nutmeg!"
    // showed Barnaby with the pudding, then Pip as the words moved on to Barnaby). A shot with nobody named keeps to
    // the shot before it; the angles timing added go with their shot.
    {
      const sents = (b.narration ?? "").split(/(?<=[.!?…])\s+/).filter(Boolean);
      const names = (id: string, t: string) => {
        const c = (s.characters ?? []).find((x) => x.id === id);
        const t0 = lower(t).replace(/\b[a-z]+['’]s\b/g, " ");
        return (c ? nameWords(c) : [id]).filter((x) => x.length >= 3).some((x) => new RegExp(`\\b${x}\\b`).test(t0)) || roleAt(roles, id, t0) >= 0;
      };
      const units: Shot[][] = [];
      for (const sh of b.shots) {
        if ((sh as { coverage?: boolean }).coverage && units.length) units[units.length - 1]!.push(sh);
        else units.push([sh]);
      }
      let last = 0;
      const keys = units.map((u) => {
        const who = u[0]!.focus ?? (u[0]!.in_frame.length === 1 ? u[0]!.in_frame[0] : undefined);
        const k = who ? sents.findIndex((t) => names(who, t)) : -1;
        return (last = k >= 0 ? k : last);
      });
      if (keys.some((k, i) => i > 0 && k < keys[i - 1]!)) {
        const order = units.map((u, i) => [u, keys[i]!] as const).sort((a, z) => a[1] - z[1]);
        b.shots = order.flatMap(([u]) => u);
        order.forEach(([u, k], i) => {
          if (i > 0 && k > order[i - 1]![1] && !u[0]!.cue) u[0]!.cue = cueOf(sents[k]!);
        });
        fixes.push(`${b.id}: the shots follow the words: ${order.map(([u]) => u[0]!.focus ?? u[0]!.shot).join(", ")}`);
      }
    }
    // whoever the words give a feeling gets the beat's close-up, nearest those words, with that face (the facts plan's
    // "Thomas realizes the terrible mistake" was two close-ups of Samuel, whom that beat never names)
    const sents = (b.narration ?? "").split(/(?<=[.!?…])\s+/).filter(Boolean);
    sents.forEach((t, si) => {
      // (the one named nearest before the feeling word, not in a possessive: in "Barnaby Buttons, a nervous young
      // courtier, ... the King's favorite pudding" the nerves are Barnaby's)
      const t0 = lower(t).replace(/\b[a-z]+['’]s\b/g, " ");
      const feel = FEELS.find(([, re]) => re.test(t0));
      if (!feel) return;
      const at = t0.search(feel[1]);
      const where = (id: string) => {
        const c = (s.characters ?? []).find((x) => x.id === id);
        const ps = [...(c ? nameWords(c) : [id]).filter((x) => x.length >= 3).map((x) => t0.search(new RegExp(`\\b${x}\\b`))), roleAt(roles, id, t0)].filter((p) => p >= 0 && p < at);
        return ps.length ? Math.max(...ps) : -1;
      };
      const face = feel[0];
      // (by name, or by the role the words gave them: "The silly sprite proved ... delightfully silly" is Pip's)
      const called = (s.characters ?? []).filter((c) => roleAt(roles, c.id, t0) >= 0).map((c) => c.id);
      const near = [...new Set([...namedIn(s, t0), ...called])].map((id) => [id, where(id)] as const).filter(([, p]) => p >= 0).sort((a, z) => z[1] - a[1])[0];
      for (const id of near ? [near[0]] : []) {
        // (the angles timing adds don't count: it redoes them, and a close-up given to one of them went with it: re-timing
        // the facts story lost Thomas's shocked face)
        const planned = b.shots.filter((sh) => !(sh as { coverage?: boolean }).coverage);
        const ups = planned.map((sh, i) => [sh, i] as const).filter(([sh]) => sh.shot === "close-up-reaction" && sh.in_frame.length === 1);
        if (ups.some(([sh]) => sh.in_frame[0] === id)) continue;
        const pos = (planned.length * si) / sents.length;
        if (ups.length) {
          const [sh] = ups.sort((a, z) => Math.abs(a[1] - pos) - Math.abs(z[1] - pos))[0]!;
          sh.in_frame = [id];
          sh.focus = id;
          (sh as any).faces = { [id]: face };
          fixes.push(`${b.id}: the words give ${id} a feeling: the close-up is theirs, ${face}`);
          continue;
        }
        // no close-up in the beat: one of them, cut in on those words (after the shot before them and its angles)
        const prev = planned[Math.min(planned.length, Math.max(1, Math.round(pos))) - 1];
        if (!prev) continue;
        let at = b.shots.indexOf(prev);
        while ((b.shots[at + 1] as { coverage?: boolean } | undefined)?.coverage) at++;
        const sh = { shot: "close-up-reaction", location: prev.location, in_frame: [id], focus: id, faces: { [id]: face }, poses: {}, actions: {},
          prop: null, effect: null, sfx: null, on_screen_text: null, cue: cueOf(t) } as unknown as Shot;
        if (prev.holds?.[id]) sh.holds = { [id]: prev.holds[id]! };
        b.shots.splice(at + 1, 0, sh);
        fixes.push(`${b.id}: the words give ${id} a feeling: a close-up of them, ${face}`);
      }
    });
    // fire: flames on the place, its buildings burning. A place seen whole before the words light it (in an earlier
    // beat, or in this one before the sentence that starts the fire) burns from that sentence on, as a copy of it (the
    // facts plan: the bakery stood in flames while Thomas still baked gingerbread; then a spark landed in the straw
    // and nothing burned)
    if (fireStart(w, storyFire) >= 0) for (const l0 of here) {
      if (l0.state) continue;
      let l = l0;
      const id = `${l0.id}-fire`.slice(0, 24);
      const ts = (b.narration ?? "").split(/(?<=[.!?…])\s+/).filter(Boolean);
      const at = Math.max(0, fireStart(b.narration ?? "", storyFire));
      const k = Math.max(0, fireShot(b, l0.id));
      const seen = s.beats.slice(0, bi).some((pb) => pb.shots.some((sh) => sh.location === l0.id)) || b.shots.slice(0, k).some((sh) => sh.location === l0.id);
      if (!l0.same_as && !(l0.effects ?? []).includes("fire") && seen) {
        const later = b.shots.slice(k).some((sh) => sh.location === l0.id || sh.location === id) || s.beats.slice(bi + 1).some((pb) => pb.shots.some((sh) => sh.location === l0.id));
        if (!later) continue;  // the words light it after its last shot
        let moved = !locs.some((x) => x.id === id);
        l = locs.find((x) => x.id === id) ?? (locs.push({ id, name: `${l0.name ?? l0.id} on fire`, same_as: l0.id, time: l0.time, weather: l0.weather, mood: l0.mood } as Loc), locs[locs.length - 1]!);
        b.shots.forEach((sh, i) => { if (i >= k && sh.location === l0.id) { sh.location = id; moved = true; } });
        for (const pb of s.beats.slice(bi + 1)) for (const sh of pb.shots) if (sh.location === l0.id) { sh.location = id; moved = true; }
        const first = b.shots[k];  // the cut to the fire comes on the words that start it
        if (k > 0 && first?.location === id && !first.cue && ts[at]) { first.cue = cueOf(ts[at]!); moved = true; }
        // the cut to the fire is a planned shot now, even if timing added it as an angle: timing that redoes its
        // angles keeps it (re-timing the facts story dropped it, and the bakery never caught)
        if (first?.location === id && (first as { coverage?: boolean }).coverage) delete (first as { coverage?: boolean }).coverage;
        if (moved) fixes.push(`${b.id}: the words say fire: ${l0.id} burns from ${k > 0 ? `"${ts[at]!.slice(0, 30)}"` : "here"} (a copy of the place, on fire)`);
      }
      const fx = new Set(l.effects ?? []);
      const before = fx.size;
      ["fire", "smoke", "embers"].forEach((e) => fx.add(e));
      l.effects = [...fx];
      const burning = (l.objects ?? []).some((o) => o.burning);
      const burnable = (l.objects ?? []).filter((o) => BURNABLE.includes(o.kind));
      const spread = has(SPREAD, w) && burnable.some((o) => !o.burning);
      let lit = false;
      if (l.base !== "room") {
        if (spread) burnable.forEach((o) => { if (!o.burning) { o.burning = true; lit = true; } });  // "from house to house"
        else if (!burning && burnable[0]) { burnable[0].burning = true; lit = true; }
      }
      // only what changed counts (owner 2026-12-08: a room on fire kept reporting "burns" after it already burned, so
      // the director's plan never passed and "make this video" ended in nothing)
      if (fx.size > before || lit) fixes.push(`${b.id}: the words say fire${spread && lit ? " spreading" : ""}: ${l.id} burns`);
      firedAt.add(l.id);
    }
    // night
    if (has(NIGHT, w)) for (const l of here) if (l.time !== "night" && !l.state) { l.time = "night"; fixes.push(`${b.id}: the words say night: ${l.id} at night`); }
    // ash and ruins: the place is shown burned (or ruined); a place seen intact earlier gets its own "after" copy
    if (has(ASH, w)) for (const l of here) {
      if (l.state) continue;
      const state = firedAt.size || has(FIRE, w) || /\bash/.test(w) ? "burned" : "ruined";
      const earlier = s.beats.slice(0, bi).some((pb) => pb.shots.some((sh) => sh.location === l.id));
      if (!earlier) { l.state = state; delete l.effects; fixes.push(`${b.id}: the words say ${state === "burned" ? "ash" : "ruins"}: ${l.id} shown ${state}`); continue; }
      const id = `${l.id}-after`.slice(0, 24);
      if (!locs.some((x) => x.id === id)) locs.push({ id, name: `${l.name ?? l.id} afterwards`, same_as: l.id, state, time: "dawn", mood: "gloomy" });
      for (const sh of b.shots) if (sh.location === l.id) sh.location = id;
      fixes.push(`${b.id}: the words say ${state === "burned" ? "ash" : "ruins"}: ${l.id} shown ${state} (a copy of the place, after)`);
    }
    // "raged for days, destroying thousands of homes": a burning place stands gutted from those words on, the beat's
    // last shot there (its first keeps the flames). The true facts video showed a firefighter's close-up on them:
    // nothing destroyed in sight.
    const dm = lower(b.narration ?? "").match(DESTROYED);
    if (dm && !has(ASH, w)) for (const l of here) {
      if (l.base === "room" || l.same_as || l.state || !(firedAt.has(l.id) || (l.effects ?? []).includes("fire"))) continue;
      const there = b.shots.filter((sh) => sh.location === l.id && !(sh as { coverage?: boolean }).coverage);
      const sh = there.length > 1 ? there[there.length - 1]! : null;
      if (!sh) continue;
      const id = `${l.id}-after`.slice(0, 24);
      if (!locs.some((x) => x.id === id)) locs.push({ id, name: `${l.name ?? l.id} afterwards`, same_as: l.id, state: "burned", time: l.time, mood: "gloomy" } as Loc);
      sh.location = id;
      const from = lower(b.narration ?? "").indexOf(dm[0]);
      if (from > 0) sh.cue = cueOf((b.narration ?? "").slice(from));
      const faces = (sh.faces ??= {}) as Record<string, string | undefined>;
      for (const c of sh.in_frame) if ([undefined, "neutral", "happy", "grin", "smug", "smile"].includes(faces[c])) faces[c] = "worried";
      fixes.push(`${b.id}: the words say ${dm[2]} destroyed: ${l.id} shown burned from "${dm[0].slice(0, 30)}" (a copy of the place, after)`);
    }
    // the land the words name
    for (const l of here) {
      if (l.base === "room" || l.state) continue;
      const feats = new Set(l.features ?? []);
      const add = (cond: boolean, f: string) => { if (cond && !feats.has(f)) { feats.add(f); fixes.push(`${b.id}: the words name a ${f}: added to ${l.id}`); } };
      add(has(RIVER, w), "river");
      add(has(FOREST, w), "forest");
      l.features = [...feats];
      const wx = has(SNOW, w) ? "snow" : has(RAIN, w) ? "rain" : has(FOG, w) ? "fog" : null;
      if (wx && (!l.weather || l.weather === "clear")) { l.weather = wx; fixes.push(`${b.id}: the words say ${wx}: ${l.id}`); }
    }
    // people do what the words say
    if (has(RUN, w) && !b.shots.some((sh) => Object.values(sh.actions ?? {}).some((a) => ["run-away", "run-in"].includes(a)))) {
      const sh = b.shots.find((x) => x.in_frame.length && !["close-up-reaction", "push-in", "detail", "low-angle"].includes(x.shot));
      if (sh) {
        sh.actions = sh.actions ?? {};
        for (const id of sh.in_frame.slice(0, 3)) sh.actions[id] = "run-away";
        fixes.push(`${b.id}: the words say they ran: they run in the ${sh.shot}`);
      }
    }
    if (has(CARRY, lower(w).replace(NATURE_CARRIES, " ")) && !b.shots.some((sh) => Object.values(sh.actions ?? {}).includes("carry"))) {
      const sh = b.shots.find((x) => x.in_frame.length);
      if (sh) {
        const who = sh.in_frame.find((id) => !["run-away", "run-in"].includes(sh.actions?.[id] ?? "")) ?? sh.in_frame[0]!;
        sh.actions = { ...(sh.actions ?? {}), [who]: "carry" };
        fixes.push(`${b.id}: the words say they carried things: ${who} carries`);
      }
    }
    // whoever the words say gives an order gives it on screen: "The King's guard orders it taken away" (the facts
    // video's guard stood grinning beside the others while the words said it); the one named nearest before the verb
    {
      const t0 = lower(w).replace(/\b[a-z]+['’]s\b/g, " ");
      const verb = /\b(orders|ordered|commands|commanded|demands|demanded)\b/.exec(t0);
      const before = verb ? t0.slice(0, verb.index) : "";
      const lastAt = (re: RegExp) => Math.max(-1, ...[...before.matchAll(re)].map((m) => m.index!));
      const who = verb && (s.characters ?? []).map((c) => [c.id, Math.max(roleAt(roles, c.id, before),
        ...nameWords(c).filter((x) => x.length >= 3).map((x) => lastAt(new RegExp(`\\b${x.replace(/s$/, "")}s?\\b`, "g"))))] as const)
        // (right before it, as its subject: "Thomas follows the King's orders" gives none)
        .filter(([, p]) => p >= 0 && before.slice(p).trim().split(/\s+/).length <= 2).sort((a, z) => z[1] - a[1])[0]?.[0];
      const planned = b.shots.filter((sh) => !(sh as { coverage?: boolean }).coverage);
      if (who && !planned.some((sh) => ["order", "point"].includes(sh.actions?.[who] ?? ""))) {
        const sh = planned.find((x) => x.in_frame.includes(who) && !CLOSE.includes(x.shot) && x.shot !== "detail");
        if (sh) {
          sh.actions = { ...(sh.actions ?? {}), [who]: "order" };
          fixes.push(`${b.id}: the words say ${who} gives an order: they give it`);
        }
      }
    }
    eatSneezeBurst(s, b, bi, roles, fixes);
    for (const sh of b.shots) {
      // someone walking across a still wide shot is out of the tall frame most of the time (it shows about 2 m either
      // side of them): the facts video opened on an empty street, Thomas crossing it in a second. The camera travels
      // with them instead.
      const crossing = sh.in_frame.filter((id) => ACROSS.includes(sh.actions?.[id] ?? ""));
      if (sh.shot === "wide-player" && !(sh as { coverage?: boolean }).coverage && crossing.length && crossing.length === sh.in_frame.length) {
        const who = crossing.includes(sh.focus ?? "") ? sh.focus! : crossing[0]!;
        sh.shot = "tracking";
        sh.focus = who;
        fixes.push(`${b.id}: ${who} walks across a tall frame and out of it: the camera travels with them`);
      }
      for (const [id, a] of Object.entries(sh.actions ?? {})) {
        if (a === "carry" && !CARRIABLE.includes(sh.holds?.[id] ?? "")) {
          sh.holds = { ...(sh.holds ?? {}), [id]: has(/\b(box|crate|goods)\b/, w) ? "crate" : "bag" };
        }
      }
      // reading or writing needs a thing to read: the one the words name, in their hands; with none named, they don't
      // read (the funny plan's Barnaby and King "read" in their close-ups, hands up around nothing or the pudding)
      for (const [id, a] of Object.entries(sh.actions ?? {})) {
        if ((a !== "read" && a !== "write") || READABLE.includes(sh.holds?.[id] ?? "")) continue;
        const thing = READABLE.find((x) => NAMES[x]?.test(w) ?? new RegExp(`\\b${x}s?\\b`).test(lower(w)));
        if (thing && !sh.holds?.[id]) { sh.holds = { ...(sh.holds ?? {}), [id]: thing }; fixes.push(`${b.id}: ${id} ${a}s: the ${thing} in their hands`); }
        else { delete sh.actions![id]; fixes.push(`${b.id}: ${id} ${a === "read" ? "reads" : "writes"} with nothing to ${a}: hands still`); }
      }
      // a prop in someone's hands has a reason
      for (const [id, item] of Object.entries(sh.holds ?? {})) {
        const act = sh.actions?.[id] ?? "";
        const person = lower(`${(s.characters ?? []).find((c) => c.id === id)?.name ?? ""} ${id}`);
        const night = here.some((l) => l.time === "night" || l.time === "dusk");
        // still holding what they had a shot ago in the same place (the continuity guardian, src/lib/continuity.ts)
        const kept = carried.place === (sh.location ?? null) && carried.hands[id] === item;
        // reading needs something to read (the funny local plan had Barnaby "reading" a sack)
        const uses = act === "read" || act === "write" ? READABLE.includes(item) : USES.includes(act);
        const reason = (NAMES[item]?.test(w) ?? w.includes(item)) || uses || (LIGHTS.includes(item) && night)
          || (WEAPONS.includes(item) && SOLDIER.test(person)) || kept;
        if (!reason) { delete sh.holds![id]; fixes.push(`${b.id}: ${id} had a ${item} for no reason: hands free`); }
      }
      if ((sh.location ?? null) !== carried.place) carried.hands = {};
      carried.place = sh.location ?? null;
      for (const [id, item] of Object.entries(sh.holds ?? {})) carried.hands[id] = item;
      for (const [id, a] of Object.entries(sh.actions ?? {})) if (a === "throw" || a === "hide") delete carried.hands[id];
      // a sound effect only with what makes it on screen; camera shake only for an impact in the words
      const moving = Object.values(sh.actions ?? {}).some((a) => FAST.includes(a));
      if (sh.sfx === "whoosh" && !moving) { sh.sfx = null; fixes.push(`${b.id}: a whoosh with nothing moving fast: taken out`); }
      if (sh.sfx === "low-hit" && !(has(REVEAL, w) || has(IMPACT, w))) { sh.sfx = null; fixes.push(`${b.id}: a boom with nothing to reveal: taken out`); }
      if (sh.effect === "camera-shake" && !has(IMPACT, w)) { sh.effect = null; fixes.push(`${b.id}: camera shake without an impact in the words: taken out`); }
      if (!comedy && sh.effect && ["zoom-punch", "speed-lines", "freeze-frame", "impact-burst"].includes(sh.effect)) { sh.effect = null; fixes.push(`${b.id}: a comedy effect in a serious video: taken out`); }
    }
    // what the words destroy or drop leaves the hands after this beat ("the pudding exploded across the grand hall":
    // Barnaby still carried it in the next)
    if (has(GONE, w)) for (const [id, item] of Object.entries(carried.hands)) if (HELD_WORDS[item]?.test(lower(w))) delete carried.hands[id];
    // at most one sound effect in a beat (the first that has a reason)
    let seen = false;
    for (const sh of b.shots) if (sh.sfx) { if (seen) sh.sfx = null; seen = true; }
  });
  // and few in a whole video
  let n = 0;
  for (const sh of s.beats.flatMap((b) => b.shots)) if (sh.sfx && ++n > 4) sh.sfx = null;
  // a funny video's jokes land: a comedy sound and a comedy effect together, on a face, where the words make a joke
  // (the funny local plan had none; 03-check asks for config/presets/funny.json comedy.min_moments, 2)
  if (comedy) {
    const isMoment = (sh: Shot) => COMEDY_SOUNDS.includes(sh.sfx ?? "") && COMEDY_EFFECTS.includes(sh.effect ?? "");
    const onFace = (sh: Shot) => sh.in_frame.length > 0 && !["insert-prop", "detail", "aerial", "establishing"].includes(sh.shot);
    // (on planned shots: timing redoes the angles it added, and re-timing the funny story took both jokes with them)
    const planned = (b: Beat) => b.shots.filter((x) => !(x as { coverage?: boolean }).coverage);
    let moments = s.beats.flatMap(planned).filter(isMoment).length;
    const funny = (b: Beat) => (lower(wordsOf(b)).match(JOKE) ?? []).length * 2 + (wordsOf(b).match(/!/g) ?? []).length;
    const order = s.beats.filter((b) => !planned(b).some(isMoment) && planned(b).some(onFace)).sort((a, z) => funny(z) - funny(a));
    for (const b of order) {
      if (moments >= 2) break;
      const w = lower(wordsOf(b));
      const kinds: [RegExp, string, string][] = [[/\b(sneez|explod|burst|boom|blast|splat|splash)/, "impact-burst", "bonk"],
        [/\b(fell|falls?|falling|tumbl|slipp|trip|crash|toppl)/, "speed-lines", "slide-whistle"], [/\b(prank|joke|giggl|laugh|silly|oops)/, "freeze-frame", "record-scratch"],
        [/!/, "zoom-punch", "boing"]];
      const sents = (b.narration ?? "").split(/(?<=[.!?…])\s+/).filter(Boolean);
      // whom a joke's sentence is about: the people it names who are on a face in this beat
      const onScreen = (id: string) => planned(b).some((x) => onFace(x) && x.in_frame.includes(id));
      const whoIn = (re: RegExp) => {
        const k = sents.findIndex((x) => re.test(lower(x)) && namedIn(s, lower(x)).some(onScreen));
        return k < 0 ? null : { si: k, ids: namedIn(s, lower(sents[k]!)).filter(onScreen) };
      };
      // a joke that happens to someone on screen first: "A miniature Roman chariot model tumbled down" happens to a
      // thing, and its speed lines and slide whistle landed on Barnaby looking around, as if he fell (the funny video's
      // sound-off review, 2026-12-09); "Pip ... simply giggled" is the joke a face can show
      const fits = kinds.filter(([r]) => r.test(w));
      const [re, fx, sfx] = fits.find(([r]) => whoIn(r)) ?? fits[0] ?? [/./, "zoom-punch", "boing"];
      const about = whoIn(re);
      // on the face nearest the joke's words (theirs when it names them), a close-up when one is about as near (the
      // funny video's tumble got its slide whistle at "It was all a prank!", two sentences later)
      const si = about?.si ?? Math.max(0, sents.findIndex((x) => re.test(lower(x))));
      const pos = (planned(b).length * si) / Math.max(1, sents.length);
      const dist = (x: Shot) => Math.abs(planned(b).indexOf(x) - pos) - (x.shot === "close-up-reaction" ? 0.5 : 0)
        - (about && x.in_frame.some((id) => about.ids.includes(id)) ? 100 : 0);
      const sh = planned(b).filter(onFace).sort((a, z) => dist(a) - dist(z))[0]!;
      for (const x of b.shots) if (x !== sh) x.sfx = null;  // the beat's one sound
      sh.effect = fx; sh.sfx = sfx; moments++;
      fixes.push(`${b.id}: a joke lands here: ${sfx} and ${fx}`);
    }
    // still four sounds at most in the video (the jokes' kept, the last others dropped)
    const all = s.beats.flatMap((b) => b.shots).filter((sh) => sh.sfx);
    for (const sh of all.filter((x) => !isMoment(x)).reverse()) if (s.beats.flatMap((b) => b.shots).filter((x) => x.sfx).length > 4) sh.sfx = null;
  }
  // the London fire review (2026-12-10): faces that follow the words, people who react to a fire, night for
  // "overnight" and "for days", wooden lanes and rebuilt brick, the named place and the children shown, a varied crowd
  fixScenes(s, fixes, comedy);
  // nobody is calm in a place on fire (the true Great Fire video: neighbours with a blank face in the burning street
  // while "The Great Fire of London raged for days"); a comedy keeps its own faces
  if (!comedy) for (const b of s.beats) for (const sh of b.shots) {
    const l = locs.find((x) => x.id === sh.location);
    if (!l || l.state || !(l.effects ?? []).includes("fire")) continue;
    const faces = ((sh as any).faces ??= {}) as Record<string, string>;
    const calm = sh.in_frame.filter((id) => [undefined, "neutral", "happy", "grin", "smug", "smile"].includes(faces[id]));
    if (!calm.length) continue;
    for (const id of calm) faces[id] = "worried";
    fixes.push(`${b.id}: ${calm.join(", ")} in ${l.id}, on fire: worried`);
  }
  // round 3 (2026-12-11): a thing the words name is there and seen on its words; every shot cuts in on the phrase
  // that names what it shows, in the words' order (src/lib/sync.ts)
  namedThings(s, fixes);
  syncShots(s, fixes);
  return [...new Set(fixes)];
}

/** What still doesn't follow the words (03-check errors for a directed story). */
export function problems(s: Story, comedy = false): string[] {
  const copy = JSON.parse(JSON.stringify(s)) as Story;
  return fixStory(copy, comedy).map((f) => `show the words: ${f}`);
}
