// Saved objects (owner's idea, 2026-11-30): a custom object the AI designed (made of basic shapes) is kept for
// next time, so "ticket-counter" looks the same in every video and the AI doesn't redesign it. Quality gate: an
// object is saved only after its video rendered and passed the visual check (make.ts calls saveFromStory after the
// encode). The owner can delete any saved object in the app (Settings → Saved objects). Data only, never code.
// It lives in library/objects.json, which app updates never touch.
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";

export type SavedObject = { name: string; description: string; parts: unknown[]; color?: string; material?: string;
  saved_at: string; from_job: string; uses: number };

const ROOT = process.cwd();
const FILE = join(ROOT, "library", "objects.json");
const slug = (s: string) => String(s ?? "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 32);

export function loadLibrary(): Record<string, SavedObject> {
  try { return (JSON.parse(readFileSync(FILE, "utf8")).objects ?? {}) as Record<string, SavedObject>; } catch { return {}; }
}

// A body or its clothes is part of a character, not a thing in a place
const BODY = /^(eyes?|beard|moustache|mustache|hair|head|face|hands?|arms?|legs?|feet|body|robes?|cloak|cape|hat|hood|dress|shirt|coat|mask|ghost|spirit)$/;
/** A thing worth keeping: designed from at least two different shapes, and not a character or a piece of one. The
 *  Blackwood plan's ghost was saved as four objects (master-corvus, robes, beard, eyes), each one grey shape three
 *  times over, and the next story put "saved:master-corvus" in a 1666 bakery (2026-12-09). */
export function worthKeeping(name: string, parts: unknown[], characters: string[] = []): boolean {
  if (new Set((parts ?? []).map((p) => JSON.stringify(p))).size < 2) return false;
  const words = name.split("-").filter(Boolean);
  if (words.some((w) => BODY.test(w))) return false;
  return !characters.some((c) => { const cw = slug(c).split("-").filter((w) => w.length > 2); return cw.length > 0 && cw.every((w) => words.includes(w)); });
}

/** The saved objects to offer the director: only the ones worth keeping (a bad one saved before the gate stays in
 *  the owner's file, where the app can delete it, but isn't offered). */
export function usableLibrary(): Record<string, SavedObject> {
  return Object.fromEntries(Object.entries(loadLibrary()).filter(([n, o]) => worthKeeping(n, o.parts)));
}

function write(objects: Record<string, SavedObject>) {
  mkdirSync(join(ROOT, "library"), { recursive: true });
  writeFileSync(FILE, JSON.stringify({ _comment: "Custom objects saved from finished videos (src/lib/library.ts). Delete any you don't like in the app.", objects }, null, 2) + "\n");
}

/** After a video passed: keep its new custom objects (and count reuse of saved ones). Returns the names saved. */
export function saveFromStory(story: Record<string, any>): string[] {
  const lib = loadLibrary();
  const saved: string[] = [];
  const cast = (story.characters ?? []).flatMap((c: any) => [c?.id, c?.name]).filter(Boolean).map(String);
  for (const loc of story.locations ?? []) {
    for (const o of loc.objects ?? []) {
      if (o?.kind !== "custom" || !(o.parts ?? []).length) continue;
      const name = slug(o.saved_as ?? o.id ?? "");
      if (!name || /^custom/.test(name)) continue;
      if (lib[name]) { lib[name].uses += 1; continue; }
      if (!worthKeeping(name, o.parts, cast)) continue;
      lib[name] = { name, description: String(o.description ?? o.id ?? name).slice(0, 80), parts: o.parts, color: o.color, material: o.material,
        saved_at: new Date().toISOString(), from_job: String(story.id), uses: 1 };
      saved.push(name);
    }
  }
  write(lib);
  return saved;
}

export function removeObject(name: string): boolean {
  const lib = loadLibrary();
  if (!lib[name]) return false;
  delete lib[name];
  write(lib);
  return true;
}

export const libraryFile = () => (existsSync(FILE) ? FILE : null);
