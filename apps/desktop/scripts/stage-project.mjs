// Copies the parts of the project the installed app needs into build/project (bundled as a resource).
// On first run the app copies them into Documents/Story Shorts. Rebuilds the pipeline runtime first.
import { buildSync } from "esbuild";
import { cpSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";

const root = resolve(import.meta.dirname, "..", "..", "..");
const out = resolve(import.meta.dirname, "..", "build", "project");
buildSync({
  entryPoints: ["src/make.ts", "src/stages/00-ideas.ts", "src/stages/00-lab.ts", "src/encode.ts", "src/stages/01-write.ts", "src/stages/01-direct.ts", "src/stages/02-validate.ts", "src/stages/03-check.ts",
    "src/stages/04-look.ts", "src/stages/05-timing.ts", "src/stages/06-repair.ts", "src/stages/07-edit.ts", "src/audio/generate.ts", "src/assets/polyhaven.ts"].map((e) => join(root, e)),
  bundle: true, platform: "node", format: "esm", target: "node20", outdir: join(root, "runtime"), outbase: join(root, "src"),
  outExtension: { ".js": ".mjs" }, logLevel: "warning",
});
rmSync(out, { recursive: true, force: true });
mkdirSync(out, { recursive: true });
const skip = (p) => /\.DS_Store$|__pycache__/.test(p);
for (const d of ["src/blender", "runtime", "assets", "config", "prompts", "templates", "docs"]) {
  cpSync(join(root, d), join(out, d), { recursive: true, filter: (p) => !skip(p) });
}
const version = JSON.parse(readFileSync(resolve(import.meta.dirname, "..", "package.json"), "utf8")).version;
writeFileSync(join(out, "project-version.txt"), `${version}-${new Date().toISOString()}`);
console.log(`staged project ${version} into ${out}`);
