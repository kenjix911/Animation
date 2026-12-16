// The words, split into beats by code (moved here from stage 01-direct so it can be tested).
// The first sentence is the hook: it stays a beat of its own, so the opening picture can show what the hook is
// about (docs/03, "The hook shows its event"). Before, a short hook could be merged into the next sentence, and the
// first shot then had to cover two different ideas at once.
import { spoken } from "./story.ts";

/** Sentences end at . ! ? (a voice direction like <gasp> right after stays with its sentence). */
export function sentencesOf(text: string): string[] {
  const parts = text.replace(/\s+/g, " ").match(/[^.!?]+[.!?]+["”’)]*(\s*(<[^<>]{1,30}>|\|[^|]{1,30}\|)\s*)*|[^.!?]+$/g) ?? [text];
  return parts.map((s) => s.trim()).filter(Boolean);
}

const count = (s: string) => spoken(s).split(" ").filter(Boolean).length;

export function splitBeats(text: string): string[] {
  const sentences = sentencesOf(text);
  const beats: string[] = [];
  // a hook of 4 words or more stands alone ("Run!" or "Wait." still joins the next sentence)
  const hookAlone = sentences.length > 1 && count(sentences[0]!) >= 4;
  for (const s of sentences) {
    const prev = beats[beats.length - 1];
    const prevIsHook = hookAlone && beats.length === 1;
    // short sentences join their neighbour; long scripts get fewer, fuller beats (at most 10)
    if (prev && !prevIsHook && (count(s) < 7 || count(prev) < 6 || sentences.length > 12 && count(prev + s) < 34)) beats[beats.length - 1] = `${prev} ${s}`;
    else beats.push(s);
  }
  while (beats.length > 10) {  // merge the shortest neighbours (never into the hook)
    let k = hookAlone ? 1 : 0, best = 1e9;
    for (let i = k; i + 1 < beats.length; i++) { const n = (beats[i]! + beats[i + 1]!).length; if (n < best) { best = n; k = i; } }
    beats.splice(k, 2, `${beats[k]} ${beats[k + 1]}`);
  }
  return beats;
}
