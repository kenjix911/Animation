// Final composition: Blender frames + word-by-word captions + voice, music and sound effects.
// Rendered with --public-dir=<job folder>, so staticFile("frames/0001.png") is that job's frame.
import React from "react";
import { AbsoluteFill, Audio, Img, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";

export type CaptionWord = { w: string; start: number; end: number; character: string };
export type AudioCue = { file: string; start: number; duration: number; kind: string; character: string };
export type CaptionStyle = { case: "upper" | "lower" | "sentence"; color: string; outline?: string | null; shadow?: string | null; position: string; highlight_keywords?: string };
export type FinalProps = {
  frames: number;
  fps: number;
  captions: CaptionWord[];
  audio: AudioCue[];
  music: string | null;  // file under the job folder, e.g. "audio/tense-drone.wav"
  sfx: { file: string; start: number }[];
  style: CaptionStyle;
};

const pad = (n: number) => String(n).padStart(4, "0");

// computed at render time: staticFile() can't run while the module loads
const fontFace = () => `@font-face { font-family: "Inter"; src: url("${staticFile("fonts/Inter.woff2")}") format("woff2"); font-weight: 100 900; }`;

function Caption({ captions, style, fps }: Pick<FinalProps, "captions" | "style" | "fps">) {
  const frame = useCurrentFrame();
  const t = frame / fps;
  // the word being spoken, held until the next one starts (or 0.4 s after it ends)
  let idx = -1;
  for (let i = 0; i < captions.length; i++) {
    const c = captions[i]!;
    const next = captions[i + 1];
    const until = next ? Math.min(next.start, c.end + 0.4) : c.end + 0.4;
    if (t >= c.start - 0.02 && t < until) { idx = i; break; }
  }
  if (idx < 0) return null;
  const c = captions[idx]!;
  const startFrame = Math.round(c.start * fps);
  const pop = spring({ frame: frame - startFrame, fps, config: { damping: 12, stiffness: 220, mass: 0.6 } });
  const scale = interpolate(pop, [0, 1], [0.78, 1]);
  let word = c.w;
  if (style.case === "upper") word = word.toUpperCase();
  if (style.case === "lower") word = word.toLowerCase();
  // YouTube's buttons cover the bottom 20% and right 12%: captions stay clear of both
  const top = style.position.startsWith("upper") ? "24%" : "62%";
  const outline = style.outline ? `-5px -5px 0 ${style.outline}, 5px -5px 0 ${style.outline}, -5px 5px 0 ${style.outline}, 5px 5px 0 ${style.outline}, 0 6px 0 ${style.outline}` : "";
  const shadow = style.shadow ? `0 8px 0 ${style.shadow}, 0 0 28px ${style.shadow}` : "";
  return (
    <AbsoluteFill style={{ alignItems: "center", pointerEvents: "none" }}>
      <div
        style={{
          position: "absolute",
          top,
          left: "4%",
          right: "16%",
          display: "flex",
          justifyContent: "center",
          transform: `scale(${scale})`,
          fontFamily: "Inter, Arial Black, sans-serif",
          fontWeight: 900,
          fontSize: word.length > 9 ? 104 : 128,
          letterSpacing: style.case === "upper" ? 2 : 0,
          color: style.color,
          textShadow: [outline, shadow].filter(Boolean).join(", "),
          WebkitTextStroke: style.outline ? `3px ${style.outline}` : undefined,
          lineHeight: 1,
          textAlign: "center",
        }}
      >
        {word}
      </div>
    </AbsoluteFill>
  );
}

export const Final: React.FC<FinalProps> = ({ frames, fps, captions, audio, music, sfx, style }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const n = Math.min(frames, frame + 1);
  // music ducks under speech
  const speaking = (f: number) => audio.some((a) => f / fps >= a.start - 0.1 && f / fps <= a.start + a.duration + 0.15);
  return (
    <AbsoluteFill style={{ backgroundColor: "#000" }}>
      <style>{fontFace()}</style>
      <Img src={staticFile(`frames/${pad(n)}.png`)} style={{ width: "100%", height: "100%" }} />
      <Caption captions={captions} style={style} fps={fps} />
      {audio.map((a) => (
        <Sequence key={a.file} from={Math.round(a.start * fps)} durationInFrames={Math.ceil((a.duration + 0.2) * fps)}>
          <Audio src={staticFile(a.file)} volume={1} />
        </Sequence>
      ))}
      {sfx.map((s, i) => (
        <Sequence key={`${s.file}-${i}`} from={Math.round(s.start * fps)}>
          <Audio src={staticFile(s.file)} volume={0.55} />
        </Sequence>
      ))}
      {music ? (
        <Audio
          src={staticFile(music)}
          loop
          volume={(f) => {
            const fadeOut = interpolate(f, [durationInFrames - 20, durationInFrames - 6], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
            return (speaking(f) ? 0.1 : 0.22) * fadeOut;
          }}
        />
      ) : null}
    </AbsoluteFill>
  );
};
