import React from "react";
import { Composition } from "remotion";
import { Final, type FinalProps } from "./Final";

const empty: FinalProps = {
  frames: 30, fps: 30, captions: [], audio: [], music: null, sfx: [],
  style: { case: "upper", color: "#FFFFFF", shadow: "#000000", position: "upper-center" },
};

// Props come from src/encode.ts (--props), media from the job folder (--public-dir).
export const Root: React.FC = () => (
  <Composition
    id="Final"
    component={Final}
    width={1080}
    height={1920}
    fps={30}
    durationInFrames={30}
    defaultProps={empty}
    calculateMetadata={({ props }) => ({ durationInFrames: Math.max(1, props.frames), fps: props.fps })}
  />
);
