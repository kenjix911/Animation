// Round 3 (2026-12-11): the picture checker's word counts before the long render.
//
// 04-look looks at every storyboard still with the local vision model and says what's wrong ("show the fire the
// narrator mentions", "nobody in the shot"), but it was advice only: the final render went ahead on a storyboard it had
// flagged, and the problems showed up in the video. Now the final render stops when the checker, on the storyboard of
// this very plan, found a serious problem (nobody in a shot that should have people, the view blocked, an effect the
// words name that isn't there), and says which shots and what to change. `--ignore-look` renders anyway (the vision
// model is small and can be wrong). No storyboard, or one older than the plan: nothing to go by, and the render goes on.
import { createHash } from "node:crypto";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";

export const SEVERE = ["no-people", "view-blocked", "missing-effect"];
type Board = { made_at: number; story_sha256?: string | null; shots: { index: number; beat: string; words: string; shot: string }[] };
type LookFile = { board_made_at: number; done: boolean; error?: string; shots: { index: number; problems: string[]; fix: string; see?: string }[] };

/** What the picture check says about this plan's storyboard: stop (and why) or go on (and a note, if any). */
export function lookGate(board: Board | null, look: LookFile | null, storySha: string): { stop: boolean; lines: string[] } {
  if (!board) return { stop: false, lines: ["LOOK no storyboard for this video: the pictures weren't checked before the render (make one with --storyboard)"] };
  if (board.story_sha256 !== storySha) return { stop: false, lines: ["LOOK the storyboard is older than the plan: the pictures of this plan weren't checked (make a new one with --storyboard)"] };
  if (!look || look.board_made_at !== board.made_at || !look.done || look.error) return { stop: false, lines: ["LOOK the picture check didn't finish on this storyboard: rendering without it"] };
  const bad = look.shots.filter((s) => s.problems.some((p) => SEVERE.includes(p)));
  if (!bad.length) return { stop: false, lines: ["LOOK the picture check found nothing serious on the storyboard"] };
  const lines = bad.map((s) => {
    const sh = board.shots.find((x) => x.index === s.index);
    const words = (sh?.words ?? "").trim();
    return `  shot ${s.index + 1}${sh ? ` (${sh.beat}, ${sh.shot})` : ""}${words ? ` on "${words.slice(0, 70)}${words.length > 70 ? "..." : ""}"` : ""}: ${s.problems.filter((p) => SEVERE.includes(p)).join(", ")}${s.fix ? `: ${s.fix}` : ""}`;
  });
  return { stop: true, lines: [`LOOK the picture check found ${bad.length} shot${bad.length > 1 ? "s" : ""} that don't show the words:`, ...lines,
    "LOOK change those shots (a note on them in the storyboard, or --repair) and make the storyboard again, or render anyway with --ignore-look"] };
}

/** lookGate for a job folder. */
export function lookGateFor(jobDir: string): { stop: boolean; lines: string[] } {
  const read = <T>(p: string): T | null => { try { return existsSync(p) ? JSON.parse(readFileSync(p, "utf8")) as T : null; } catch { return null; } };
  const board = read<Board>(join(jobDir, "storyboard", "storyboard.json"));
  const look = read<LookFile>(join(jobDir, "storyboard", "look.json"));
  return lookGate(board, look, createHash("sha256").update(readFileSync(join(jobDir, "story.json"))).digest("hex"));
}
