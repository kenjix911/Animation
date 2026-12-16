/** Clothes that tell people apart, for the director's plans (src/stages/01-direct.ts). */

const isHex = (c: unknown): c is string => typeof c === "string" && /^#[0-9a-fA-F]{6}$/.test(c);
// Clothes that tell people apart (the Blackwood run, 2026-12-08): the local model wrote one grey, #444444, for every
// colour in the plan (coats, hats, hair, shelves), so the hero vanished into a dark library and looked like the ghost.
// A plan in greys wasn't coloured at all: characters get their own colours from these, the set its materials' own. Then no two characters wear the same main colour.
const OUTFIT = ["#2F6DB5", "#B3122E", "#E8A52A", "#3E8E4E", "#6B3FA0", "#E8742A"];
const HAIR = ["#3A2418", "#1E1A18", "#C8A060", "#7A3A1E"];
// the things that colour the body, by layer (as src/blender/costume.py LAYER: inner 0, worn over it 1)
const TOP_LAYER: Record<string, number> = { "t-shirt": 0, shirt: 0, dress: 0, hoodie: 1, jacket: 1, suit: 1, uniform: 1, "lab-coat": 1,
  armor: 1, robe: 1, toga: 1 };
const PALE: Record<string, string> = { ghost: "#DCE4EE", skeleton: "#ECE6D6", vampire: "#2A1A2E", zombie: "#5A6A4A", robot: "#9AA3AD", alien: "#4E8E5A" };
const rgb = (h: string) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
const hsv = (h: string) => {
  const [r, g, b] = rgb(h).map((v) => v / 255) as [number, number, number];
  const mx = Math.max(r, g, b), d = mx - Math.min(r, g, b);
  const hue = !d ? 0 : mx === r ? ((g - b) / d + 6) % 6 : mx === g ? (b - r) / d + 2 : (r - g) / d + 4;
  return [hue * 60, mx ? d / mx : 0, mx] as const;
};
// the same colour on screen: close in red, green and blue, or two strong colours a few degrees of hue apart (the funny
// plan's brown #8B4513 and orange #FF4500 both read orange in the hall's warm light: Pip looked like Barnaby)
const near = (a?: string, b?: string) => {
  if (!a || !b || !isHex(a) || !isHex(b)) return false;
  if (rgb(a).reduce((n, v, i) => n + Math.abs(v - rgb(b)[i]!), 0) < 60) return true;
  const [h1, s1, v1] = hsv(a), [h2, s2, v2] = hsv(b);
  const dh = Math.min(Math.abs(h1 - h2), 360 - Math.abs(h1 - h2));
  return s1 > 0.45 && s2 > 0.45 && v1 > 0.25 && v2 > 0.25 && dh < 20;
};
const darker = (h: string, f = 0.6) => "#" + rgb(h).map((v) => Math.round(v * f).toString(16).padStart(2, "0")).join("").toUpperCase();
export function dressApart(raw: any): string[] {
  const fixes: string[] = [];
  const fields: { o: any; k: string }[] = [];
  const walk = (o: any) => {
    if (Array.isArray(o)) { o.forEach(walk); return; }
    if (!o || typeof o !== "object") return;
    for (const [k, v] of Object.entries(o)) {
      if (typeof v === "string" && isHex(v) && /^(color|skin|top|bottom|shoes|trim)$/.test(k)) fields.push({ o, k });
      else if (k === "colors" && Array.isArray(v)) v.forEach((c, i) => { if (isHex(c)) fields.push({ o: v, k: String(i) }); });  // an extras group's
      else walk(v);
    }
  };
  walk(raw.locations); walk(raw.characters);
  // greys, not near black or white (#FFFFFF glass and #FFD700 gold were real choices in that plan)
  const grey = (h: string) => { const c = rgb(h); return Math.max(...c) - Math.min(...c) < 12 && Math.max(...c) > 0x20 && Math.min(...c) < 0xD0; };
  const greys = fields.filter((f) => grey(String(f.o[f.k])));
  if (fields.length >= 6 && greys.length >= fields.length * 0.75) {
    for (const f of greys) f.o[f.k] = null;
    const tidy = (o: any): void => {  // the emptied fields go, and the emptied places in a group's colours
      if (Array.isArray(o)) { o.forEach(tidy); return; }
      if (!o || typeof o !== "object") return;
      for (const [k, v] of Object.entries(o)) {
        if (v === null && /^(color|skin|top|bottom|shoes|trim)$/.test(k)) delete o[k];
        else if (k === "colors" && Array.isArray(v)) { const left = v.filter((c) => c !== null); if (left.length) o[k] = left; else delete o[k]; }
        else tidy(v);
      }
    };
    tidy(raw.locations); tidy(raw.characters);
    fixes.push(`${greys.length} of the plan's ${fields.length} colours were greys: not a choice, so the set keeps its materials' colours and each character gets their own`);
  }
  const used: string[] = [];
  // the colour that shows: the outer top over the inner one, whatever the plan's order (costume.py LAYER: a jacket
  // listed before a t-shirt is still worn over it)
  const outfitOf = (c: any): any[] => (Array.isArray(c?.look?.outfit) ? c.look.outfit.filter((o: any) => o && typeof o === "object") : []);
  const mainOf = (c: any) => {
    const outfit = outfitOf(c);
    const tops = outfit.filter((o: any) => o.item in TOP_LAYER).sort((a: any, b: any) => TOP_LAYER[a.item]! - TOP_LAYER[b.item]!);
    return tops[tops.length - 1] ?? outfit[0];
  };
  (raw.characters ?? []).forEach((c: any, i: number) => {
    const look = c?.look;
    if (!look || typeof look !== "object") return;
    const special = PALE[look.special] ? look.special : null;
    const outfit = outfitOf(c);
    const main = mainOf(c);
    const clash = main && used.some((u) => near(u, main.color));
    if (main && (!main.color || clash)) {
      // (not the colour of someone dressed after them either: Pip in the king's blue would make the king change too)
      const later = (raw.characters ?? []).slice(i + 1).map((x: any) => mainOf(x)?.color).filter(isHex);
      const free = (x: string) => !used.some((u) => near(u, x)) && !later.some((u: string) => near(u, x));
      const pick = special ? PALE[special]! : OUTFIT.find(free) ?? OUTFIT.find((x) => !used.some((u) => near(u, x))) ?? OUTFIT[i % OUTFIT.length]!;
      if (clash) fixes.push(`${c.id}: dressed like someone else: now ${pick}`);
      // what they wore in the old colour goes with it (Pip's new red shirt under his old orange cape)
      if (clash) for (const o of outfit) if (o !== main && near(o.color, main.color)) o.color = darker(pick, 0.75);
      main.color = pick;
    }
    outfit.filter((o: any) => o !== main).forEach((o: any) => { if (!o.color) o.color = darker(main?.color ?? OUTFIT[i % OUTFIT.length]!, 0.75); });
    if (look.headwear && typeof look.headwear === "object" && !look.headwear.color) look.headwear.color = darker(main?.color ?? "#3A3A3A", 0.55);
    if (look.hair && typeof look.hair === "object" && !look.hair.color && !special) look.hair.color = HAIR[i % HAIR.length];
    if (main?.color) used.push(main.color);
  });
  // a crowd doesn't wear the cast's colours (the facts plan's fleeing crowd wore Thomas's orange: which one was he?).
  // What's left of its own colours stays; with none left it wears crowd.py's everyday ones
  for (const l of raw.locations ?? []) for (const g of (Array.isArray(l?.extras) ? l.extras : [])) {
    const look = g?.look;
    if (!look || typeof look !== "object") continue;
    let changed = false;
    if (Array.isArray(look.colors)) {
      const kept = look.colors.filter((c: any) => !(typeof c === "string" && isHex(c) && used.some((u) => near(u, c))));
      if (kept.length < look.colors.length) { changed = true; if (kept.length) look.colors = kept; else delete look.colors; }
    }
    for (const o of Array.isArray(look.outfit) ? look.outfit : []) {
      if (o && typeof o.color === "string" && isHex(o.color) && used.some((u) => near(u, o.color))) { delete o.color; changed = true; }
    }
    if (changed) fixes.push(`${l.id}: the ${g.who ?? "crowd"} wore the cast's colours: their own instead`);
  }
  return fixes;
}
