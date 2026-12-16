/**
 * Deterministic cue repair for object-detail shots.
 *
 * A shot cue is a narration position, not just any phrase that happens to occur
 * later in the sentence. For a detail shot, the object being shown is the
 * strongest available anchor: use the first spoken mention of that object.
 */
const words = (value: string): string[] =>
  String(value ?? "").toLowerCase().replace(/['’]/g, "").replace(/[^a-z0-9-]+/g, " ")
    .trim().split(/\s+/).filter(Boolean);

export type CueObject = { id?: string; kind?: string; label?: string };
export type DetailCue = { cue: string; index: number };

/** Find the earliest spoken mention of a detail-shot subject in its location. */
export function detailShotCue(narration: string, subject: string, objects: CueObject[]): DetailCue | null {
  const spoken = words(narration);
  const object = objects.find((o) =>
    [o.id, o.kind].some((v) => v && (v === subject || v.replace(/-/g, " ") === subject.replace(/-/g, " ")))
  ) ?? objects.find((o) => [o.id, o.kind, o.label].some((v) =>
    v && v.toLowerCase().replace(/-/g, " ") === subject.toLowerCase().replace(/-/g, " ")
  ));
  const labels = [...new Set([subject, object?.id, object?.kind, object?.label]
    .filter((v): v is string => typeof v === "string" && v.trim().length > 0)
    .map((v) => words(v.replace(/-/g, " ")).filter((w) => w.length > 2))
    .filter((parts) => parts.length > 0))];
  // Prefer the complete object phrase; otherwise use its head noun ("handle" in "door handle")
  // before falling back to another descriptive word ("door").
  for (const parts of labels) {
    for (let i = 0; i <= spoken.length - parts.length; i++) {
      if (parts.every((w, j) => spoken[i + j] === w)) return { cue: spoken[i]!, index: i };
    }
  }
  for (const parts of labels) {
    const head = parts[parts.length - 1]!;
    const at = spoken.indexOf(head);
    if (at >= 0) return { cue: head, index: at };
  }
  for (const parts of labels) {
    for (const term of parts) {
      const at = spoken.indexOf(term);
      if (at >= 0) return { cue: term, index: at };
    }
  }
  return null;
}

/** Return the first word index for an existing cue, or Infinity when it isn't in the narration. */
export function cueWordIndex(narration: string, cue?: string): number {
  if (!cue) return Number.POSITIVE_INFINITY;
  const spoken = words(narration);
  const wanted = words(cue);
  if (!wanted.length) return Number.POSITIVE_INFINITY;
  for (let i = 0; i <= spoken.length - wanted.length; i++) {
    if (wanted.every((w, j) => spoken[i + j] === w)) return i;
  }
  return Number.POSITIVE_INFINITY;
}

/** Keep the first hook shot fixed; order the remaining shots by their spoken cue, stably. */
export function orderShotsAfterHook<T extends { cue?: string }>(shots: T[], narration: string): T[] {
  if (shots.length < 3) return shots;
  const ordered = shots.slice(1).map((shot, order) => ({ shot, order, at: cueWordIndex(narration, shot.cue) }))
    .sort((a, b) => a.at - b.at || a.order - b.order)
    .map(({ shot }) => shot);
  return [shots[0]!, ...ordered];
}
