/**
 * Diagnose narration/video sync from one generated job.
 * Run: node tools/diagnose-sync.ts jobs/<job-id>
 *
 * This is read-only. It compares the voice WAV's actual first audible sample with
 * Vosk's first-word timestamp and the timeline's absolute audio/caption placement.
 */
import { readFileSync, existsSync } from "node:fs";
import { basename, join, resolve } from "node:path";
import { pathToFileURL } from "node:url";

type Word = { w: string; start: number; end: number };
type VoiceLine = { id: string; beat: string; file: string; duration: number; words: Word[] };
type TimelineAudio = { file: string; start: number; duration: number; kind: string; character: string };
type Timeline = {
  fps: number;
  seconds?: number;
  shot_seconds: number[];
  shot_starts?: number[];
  captions?: { w: string; start: number; end: number; character: string }[];
  audio?: TimelineAudio[];
};
type Voice = { lines: VoiceLine[] };

export type WavSignal = { seconds: number; sampleRate: number; channels: number } | null;

/** Finds the first PCM16 sample above the same amplitude threshold used by voice.py's trim(). */
export function firstAudibleSample(wav: Buffer, threshold = 0.012): WavSignal {
  if (wav.length < 44 || wav.toString("ascii", 0, 4) !== "RIFF" || wav.toString("ascii", 8, 12) !== "WAVE") return null;
  let offset = 12, format = 0, channels = 0, sampleRate = 0, bits = 0, dataOffset = -1, dataSize = 0;
  while (offset + 8 <= wav.length) {
    const id = wav.toString("ascii", offset, offset + 4);
    const size = wav.readUInt32LE(offset + 4);
    const start = offset + 8;
    if (start + size > wav.length) return null;
    if (id === "fmt " && size >= 16) {
      format = wav.readUInt16LE(start);
      channels = wav.readUInt16LE(start + 2);
      sampleRate = wav.readUInt32LE(start + 4);
      bits = wav.readUInt16LE(start + 14);
    } else if (id === "data") {
      dataOffset = start;
      dataSize = size;
    }
    offset = start + size + (size % 2);
  }
  if (format !== 1 || bits !== 16 || channels < 1 || sampleRate < 1 || dataOffset < 0) return null;
  const stride = channels * 2;
  const limit = Math.min(dataOffset + dataSize, wav.length);
  for (let frame = 0, at = dataOffset; at + stride <= limit; frame++, at += stride) {
    for (let ch = 0; ch < channels; ch++) {
      if (Math.abs(wav.readInt16LE(at + ch * 2)) / 32768 >= threshold) {
        return { seconds: frame / sampleRate, sampleRate, channels };
      }
    }
  }
  return { seconds: dataSize / stride / sampleRate, sampleRate, channels };
}

const clean = (s: string) => s.toLowerCase().replace(/[^a-z0-9']/g, "");

export function auditJob(jobDir: string): string[] {
  const timelinePath = join(jobDir, "timeline.json");
  const voicePath = join(jobDir, "voice", "voice.json");
  if (!existsSync(timelinePath) || !existsSync(voicePath)) {
    throw new Error("Expected timeline.json and voice/voice.json in the job folder.");
  }
  const timeline = JSON.parse(readFileSync(timelinePath, "utf8")) as Timeline;
  const voice = JSON.parse(readFileSync(voicePath, "utf8")) as Voice;
  const lines = new Map(voice.lines.map((line) => [basename(line.file), line]));
  const out: string[] = [];
  const issues: string[] = [];
  const fps = Number(timeline.fps) || 24;
  const totalFrames = (timeline.shot_seconds ?? []).reduce((n, s) => n + Math.max(1, Math.round(s * fps)), 0);
  out.push(`SYNC AUDIT: ${resolve(jobDir)}`);
  out.push(`FPS: ${fps} | frames: ${totalFrames} | timeline seconds: ${timeline.seconds ?? (totalFrames / fps).toFixed(3)}`);
  out.push(`Shots: ${timeline.shot_seconds?.length ?? 0} | audio lines: ${timeline.audio?.length ?? 0} | voice lines: ${voice.lines.length}`);
  if ((timeline.shot_starts?.length ?? 0) !== (timeline.shot_seconds?.length ?? 0)) issues.push("shot_starts and shot_seconds have different lengths.");
  if (timeline.audio?.length !== voice.lines.length) issues.push("timeline audio line count differs from voice.json line count.");

  for (const a of timeline.audio ?? []) {
    const line = lines.get(basename(a.file));
    if (!line) {
      issues.push(`No voice.json entry matches ${a.file}.`);
      continue;
    }
    const wavPath = join(jobDir, a.file);
    if (!existsSync(wavPath)) {
      issues.push(`Missing WAV: ${wavPath}`);
      continue;
    }
    const signal = firstAudibleSample(readFileSync(wavPath));
    const firstWord = line.words?.[0];
    const wordAt = firstWord ? a.start + firstWord.start : null;
    const audibleAt = signal ? a.start + signal.seconds : null;
    const drift = signal && firstWord ? signal.seconds - firstWord.start : null;
    out.push(
      `- ${a.file}: placed=${a.start.toFixed(3)}s, duration=${a.duration.toFixed(3)}s, ` +
      `first word=${wordAt === null ? "n/a" : wordAt.toFixed(3) + "s"}, ` +
      `first audible=${audibleAt === null ? "unsupported WAV" : audibleAt.toFixed(3) + "s"}, ` +
      `WAV/word delta=${drift === null ? "n/a" : drift.toFixed(3) + "s"}`
    );
    if (signal && signal.seconds > 0.75) issues.push(`${a.file} contains ${signal.seconds.toFixed(2)}s of leading silence.`);
    if (drift !== null && Math.abs(drift) > 0.35) issues.push(`${a.file}: first audible sample and first aligned word differ by ${drift.toFixed(2)}s.`);
    if (Math.abs(a.duration - line.duration) > 0.08) issues.push(`${a.file}: timeline duration differs from voice.json by ${(a.duration - line.duration).toFixed(2)}s.`);
    if (firstWord) {
      const cap = (timeline.captions ?? []).find((c) => c.character === a.character && clean(c.w) === clean(firstWord.w) &&
        Math.abs(c.start - wordAt!) < 0.5);
      if (!cap) issues.push(`${a.file}: first word "${firstWord.w}" has no nearby matching caption.`);
    }
  }
  out.push(issues.length ? "FINDINGS:" : "No obvious timing-data inconsistencies found.");
  for (const issue of issues) out.push(`! ${issue}`);
  out.push("Note: this checks source timing data, not the encoded MP4's decoded audio/video presentation timestamps.");
  return out;
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  const jobDir = process.argv[2];
  if (!jobDir) {
    console.error("Usage: node tools/diagnose-sync.ts jobs/<job-id>");
    process.exit(2);
  }
  try {
    console.log(auditJob(jobDir).join("\n"));
  } catch (error) {
    console.error(`SYNC AUDIT ERROR: ${(error as Error).message}`);
    process.exit(1);
  }
}
