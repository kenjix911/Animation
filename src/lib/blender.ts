// Where Blender is, for the pipeline scripts run from the command line (the app passes its own path in BLENDER, from
// Settings). Windows: the newest Blender in Program Files. The scripts named "Blender 5.3" and the PC has 5.2: every
// make from the command line stopped before it began, and the composer failed after a whole render (2026-12-09).
import { existsSync, readdirSync } from "node:fs";
import { join } from "node:path";

export function blenderPath(): string {
  if (process.env.BLENDER) return process.env.BLENDER;
  if (process.platform === "darwin") return "/Applications/Blender.app/Contents/MacOS/Blender";
  if (process.platform !== "win32") return "blender";
  const base = join(process.env.ProgramFiles ?? "C:\\Program Files", "Blender Foundation");
  const ver = (d: string) => (d.match(/(\d+)\.(\d+)/) ?? []).slice(1).map(Number);
  try {
    const found = readdirSync(base).filter((d) => /^Blender \d+\.\d+/.test(d) && existsSync(join(base, d, "blender.exe")))
      .sort((a, b) => { const [x, y] = [ver(a), ver(b)]; return (y[0]! - x[0]!) || (y[1]! - x[1]!); });
    if (found.length) return join(base, found[0]!, "blender.exe");
  } catch { /* no Blender Foundation folder: the caller says what to do */ }
  return join(base, "Blender 5.3", "blender.exe");
}
