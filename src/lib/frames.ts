// Frame safety (overhaul P0): every frame must be written to the end before the video is put together. A crash or
// power cut in the middle of writing leaves a frame that's there and not empty but cut short. Same test as
// png_complete() in src/blender/render.py: the PNG signature first, the IEND chunk last.
import { closeSync, existsSync, openSync, readSync, statSync } from "node:fs";
import { join } from "node:path";

const SIGNATURE = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);

export function pngComplete(path: string): boolean {
  try {
    const size = statSync(path).size;
    if (size < 64) return false;
    const fd = openSync(path, "r");
    try {
      const head = Buffer.alloc(8), tail = Buffer.alloc(12);
      readSync(fd, head, 0, 8, 0);
      readSync(fd, tail, 0, 12, size - 12);
      return head.equals(SIGNATURE) && tail.includes("IEND");
    } finally { closeSync(fd); }
  } catch { return false; }
}

/** Frame numbers (1..total) that are missing or cut short in a frames folder (0001.png, 0002.png, ...). */
export function badFrames(dir: string, total: number): number[] {
  const bad: number[] = [];
  for (let f = 1; f <= total; f++) {
    const p = join(dir, `${String(f).padStart(4, "0")}.png`);
    if (!existsSync(p) || !pngComplete(p)) bad.push(f);
  }
  return bad;
}

/** "0412, 0413 and 0977" for messages (at most 8 listed). */
export function frameList(bad: number[]): string {
  const names = bad.slice(0, 8).map((f) => String(f).padStart(4, "0"));
  const more = bad.length > 8 ? ` and ${bad.length - 8} more` : "";
  return names.length > 1 && !more ? `${names.slice(0, -1).join(", ")} and ${names.at(-1)}` : names.join(", ") + more;
}
