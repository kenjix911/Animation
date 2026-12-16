// Stage 02: validate a story. Usage: node src/stages/02-validate.ts <story.json>
import { readFileSync } from "node:fs";
import { validateStory } from "../lib/story.ts";

const { errors } = validateStory(JSON.parse(readFileSync(process.argv[2]!, "utf8")));
for (const e of errors) console.log(`INVALID ${e}`);
console.log(errors.length ? `VALIDATE FAIL: ${errors.length} problems` : "VALIDATE PASS");
process.exit(errors.length ? 1 : 0);
