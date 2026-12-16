import { Config } from "@remotion/cli/config";

// Each render passes --public-dir=<job folder>; frames, voice, audio and fonts are served from there.
// "angle" is required: this Mac's headless Chrome never finishes loading the page with the default renderer.
Config.setChromiumOpenGlRenderer("angle");
Config.setVideoImageFormat("jpeg");
Config.setJpegQuality(95);
Config.setOverwriteOutput(true);
