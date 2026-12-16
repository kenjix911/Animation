// What a character may say aloud (owner, 2026-12-10: in the Great Fire video the narrator said "Imagine a fire that
// changed London forever" and then the baker said "The fire will change everything": a character repeated the
// narrator, and talked about the future as if he knew it). Rules in code (docs/03, "Spoken lines"):
// - a line never repeats the narration around it (the same words, or mostly the same content words);
// - a character lives in the moment: no "will change everything", "forever", "history", "one day";
// - a character doesn't name what the story only reveals later (a name or a year the narration hasn't said yet).
// checkLine() gives the reason a line breaks a rule, or null when it's fine. The director drops a line that breaks
// one (stage 01-direct) and the script check reports any that remain (stage 03-check).
import { spoken } from "./story.ts";

const STOP = new Set(("a an the and or but so of to in on at by for from with into onto over under up down out off " +
  "is are was were be been being am do does did done have has had having it its it's this that these those there here " +
  "i me my we us our you your he him his she her they them their what who whom which when where why how " +
  "not no yes oh ah hey just very too also all any some more most can could would should shall will may might must " +
  "let lets let's get got go going gonna come now then than as if like").split(" "));

const words = (t: string) => spoken(t).toLowerCase().replace(/['’]/g, "").replace(/[^a-z0-9\s-]/g, " ").split(/\s+/).filter(Boolean);
/** a rough stem, so "changed" and "change", "burning" and "burn", "houses" and "house" count as the same word */
const stem = (w: string) => w.replace(/(ing|ed|es|s)$/, "").replace(/e$/, "");
const content = (t: string) => words(t).filter((w) => !STOP.has(w) && w.length > 2).map(stem);

// talking about the future, or about history, as if the character knew how it ends
const FUTURE = /\b(will|would|going to|gonna)\s+(?:\w+\s+)?(change|changed|be remembered|become|go down|never be|always be|make history|end)\b|\bone day\b|\bsomeday\b|\bforever\b|\bin history\b|\bhistory\b|\bfuture\b|\bcenturies\b|\bgenerations\b|\bimagine\b|\bwhat if\b|\bdid you know\b/i;

/** Why the line breaks a rule, or null. narrations: every beat's narration in order; at: the line's beat. */
export function checkLine(line: string, narrations: string[], at: number): string | null {
  const said = spoken(line);
  if (FUTURE.test(said)) return "a character talks about the future or history as if they knew it";
  const near = [narrations[at - 1], narrations[at], narrations[at + 1]].filter((x): x is string => !!x);
  // the same run of words as the narration (3 words, two of them meaningful)
  const lw = words(said);
  for (const n of near) {
    const nw = words(n).join(" ");
    for (let i = 0; i + 3 <= lw.length; i++) {
      const run = lw.slice(i, i + 3);
      if (run.filter((w) => !STOP.has(w)).length >= 2 && ` ${nw} `.includes(` ${run.join(" ")} `)) return `repeats the narration ("${run.join(" ")}")`;
    }
  }
  // mostly the narration's content words, said again
  const lc = [...new Set(content(said))];
  if (lc.length) for (const n of near) {
    const nc = new Set(content(n));
    const shared = lc.filter((w) => nc.has(w));
    if (shared.length >= 2 && shared.length / lc.length >= 0.6) return `says what the narration says (${shared.join(", ")})`;
  }
  // names what the story only reveals later: a capitalised name or a year first said in a later beat
  const before = new Set(narrations.slice(0, at + 1).flatMap((n) => words(n)));
  for (const later of narrations.slice(at + 1)) {
    const names = [...spoken(later).matchAll(/\b([A-Z][a-z]{2,}|\d{3,4})\b/g)].map((m) => m[1]!.toLowerCase());
    const early = names.find((n) => lw.includes(n) && !before.has(n));
    if (early) return `names "${early}" before the narration does`;
  }
  return null;
}
