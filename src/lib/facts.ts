// Comparing facts in plain words, for the Lab's true stories (src/stages/00-lab.ts): its fact sheets are written three
// times apart and a fact stays only when another sheet states it too (a slip rarely comes back the same way).

const STOP = new Set(("the a an and or of in on at to for from by with was were is are it its this that these those as into after before when " +
  "then than his her their they he she who what which also about over under very many much more most some there had has have been being would could should").split(" "));

const words = (x: string) => x.toLowerCase().match(/[a-z0-9]+/g) ?? [];
const key = (x: string) => words(x).filter((w) => !STOP.has(w) && (w.length > 3 || /\d/.test(w)));

/** Two sheets state the same fact: most of a's names, numbers and content words are in b ("burned"/"burning" count as
 *  one). A year or a number that differs never agrees. */
export function agree(a: string, b: string): boolean {
  const ka = key(a), kb = new Set(key(b));
  if (ka.length < 2) return false;
  if (ka.filter((w) => /\d/.test(w)).some((n) => !kb.has(n))) return false;
  const near = (w: string) => kb.has(w) || [...kb].some((v) => v.length > 4 && w.length > 4 && (v.startsWith(w.slice(0, 5)) || w.startsWith(v.slice(0, 5))));
  return ka.filter(near).length / ka.length >= 0.5;
}

/** How much of claim a's words are in fact b (the checker quotes the sheet in its own words now and then). */
export function overlap(a: string, b: string): number {
  const bs = new Set(words(b));
  const aw = words(a);
  return aw.length ? aw.filter((w) => bs.has(w)).length / aw.length : 0;
}

/** The facts several sheets agree on, each once (the first sheet's wording), and those only one sheet said. */
export function agreed(sheets: string[][]): { kept: string[]; once: string[] } {
  const kept: string[] = [], once: string[] = [];
  for (const [k, sheet] of sheets.entries()) {
    for (const f of sheet) {
      if (!sheets.some((other, j) => j !== k && other.some((g) => agree(f, g)))) { once.push(f); continue; }
      if (!kept.some((g) => agree(f, g) && agree(g, f))) kept.push(f);
    }
  }
  return { kept, once };
}

/** A true story's card, retold from its narration (the Lab, 2026-12-09: the Great Fire's narration was true, but its
 *  card still told the first pitch: a twelve-year-old Thomas, an oil lamp, a guard who stopped the fire). The hook is
 *  the narration's first sentence; beginning, middle and end are its sentences in three parts; only the people it
 *  names stay, without the pitch's invented looks; the pitch's key moments go. */
export function retold<T extends { hook: string; beginning: string; middle: string; end: string; characters: { name: string; look: string }[]; key_moments: string[] }>(idea: T, script: string): T {
  const ss = script.split(/(?<=[.!?])\s+/).map((x) => x.trim()).filter(Boolean);
  if (ss.length < 2) return idea;
  const rest = ss.slice(1);
  const third = Math.max(1, Math.round(rest.length / 3));
  const part = (k: number) => rest.slice(k * third, k === 2 ? undefined : (k + 1) * third).join(" ");
  const said = script.toLowerCase();
  const named = (c: { name: string }) => words(c.name).some((w) => w.length > 2 && !STOP.has(w) && new RegExp(`\\b${w}\\b`).test(said));
  return { ...idea, hook: ss[0]!, beginning: part(0), middle: part(1) || part(0), end: part(2) || ss[ss.length - 1]!,
    characters: idea.characters.filter(named).map((c) => ({ name: c.name, look: "" })), key_moments: [] };
}
