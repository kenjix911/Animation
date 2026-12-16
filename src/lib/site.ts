// The owner's own site (Cadence Studio) as a writer: POST /api/v1/generate (docs/12-site-scripts-api.md). Opt-in only:
// the director uses it to plan scenes when the owner chooses the site, the Idea Lab when the owner picks "my site".
// Same key as the voice (CADENCE_API_KEY, from the app's secure store); nothing else online.
import { readFileSync } from "node:fs";
import { join } from "node:path";

export type SiteAsk = { system: string; user: string; schema: object; temperature: number; maxOut: number; tag: string };
export type SiteDone = { text: string; model: string; outputTokens: number | null; seconds: number | null };

export function siteBase(root = process.cwd()): string {
  const url = String(JSON.parse(readFileSync(join(root, "config", "channel.json"), "utf8")).voice_api?.url ?? "");
  return url.replace(/\/api\/v1\/.*$/, "").replace(/\/$/, "");
}

/** Gemini refused the request itself ("INVALID_ARGUMENT"): not busy, but asked in a way that model won't take. */
export const siteRefused = (e: unknown) => /INVALID_ARGUMENT|invalid argument/i.test(String((e as Error)?.message ?? e));

/** The schema with only its shape: types, fields, lists, required, enums. Lengths, counts and ranges dropped (some
 *  Gemini models refuse them as a whole request; the app trims and counts what comes back itself). */
export function plainSchema(s: any): any {
  if (Array.isArray(s)) return s.map(plainSchema);
  if (!s || typeof s !== "object") return s;
  const out: any = {};
  for (const [k, v] of Object.entries(s)) {
    if (["maxLength", "minLength", "pattern", "format", "minItems", "maxItems", "minimum", "maximum", "additionalProperties"].includes(k)) continue;
    out[k] = k === "properties" ? Object.fromEntries(Object.entries(v as object).map(([pk, pv]) => [pk, plainSchema(pv)])) : plainSchema(v);
  }
  return out;
}

/** One answer from the site's model, streamed (onText gets the text so far). Throws with the site's own reason.
 *  When Gemini refuses the request itself (owner, 2026-12-08: "got status: INVALID_ARGUMENT" on the first pass of a
 *  plan that worked an hour before: the site's fallback model takes less than its first choice), it's asked again
 *  with the answer's shape only, then once more after a pause with a smaller answer budget. */
let plainFirst = false;  // this run's site refused a full schema and took the plain one: ask plainly from now on
export async function siteGenerateOnce(a: SiteAsk, onText?: (text: string) => void): Promise<SiteDone> {
  const tries: { schema: object; maxOut: number; wait: number; why?: string }[] = [
    { schema: a.schema, maxOut: a.maxOut, wait: 0 },
    { schema: plainSchema(a.schema), maxOut: a.maxOut, wait: 5, why: "asking again with a simpler answer shape" },
    { schema: plainSchema(a.schema), maxOut: Math.min(a.maxOut, 8192), wait: 20, why: "asking once more with a smaller answer" },
  ];
  for (let i = plainFirst ? 1 : 0; ; i++) {  // the shape only, from the start, once that's what worked
    try {
      const done = await siteRequest({ ...a, schema: tries[i]!.schema, maxOut: tries[i]!.maxOut }, a.schema, onText);
      if (i > 0) plainFirst = true;
      return done;
    } catch (e) {
      if (!siteRefused(e)) throw e;
      if (i + 1 >= tries.length) throw new Error(`your site's model (Google's Gemini, behind your site) refused the request ${tries.length} times `
        + `(${String((e as Error).message).slice(0, 120)}). Try again in a few minutes, or let your local AI do it (Settings → "Also plan scripts with my site" off; in the Idea Lab, Written by: This computer).`);
      const next = tries[i + 1]!;
      console.log(`${a.tag} your site's model refused the request (INVALID_ARGUMENT): ${next.why} in ${next.wait} s`);
      await new Promise((r) => setTimeout(r, next.wait * 1000));
    }
  }
}

async function siteRequest(a: SiteAsk, shape: object, onText?: (text: string) => void): Promise<SiteDone> {
  const key = process.env.CADENCE_API_KEY;
  if (!key) throw new Error("no Cadence Studio API key (Settings → Voice)");
  const res = await fetch(`${siteBase()}/api/v1/generate`, {
    method: "POST", headers: { "content-type": "application/json", authorization: `Bearer ${key}`, "x-api-key": key },
    // the site requires a non-empty system message (it refused the Idea Lab's narration without one, 2026-12-08)
    body: JSON.stringify({ system: a.system.trim() || "You write for a YouTube Shorts channel. Answer with JSON that matches the schema, nothing else.",
      user: a.user, schema: a.schema, temperature: a.temperature, max_output_tokens: a.maxOut, stream: true }),
    signal: AbortSignal.timeout(300_000),
  });
  if (!res.ok || !res.body) {
    let why = `${res.status}`;
    try { why = (await res.json() as { error?: string }).error ?? why; } catch { /* not JSON */ }
    if (res.status === 401) why += " (the site checks /api/v1/generate against its CADENCE_API_KEY secret, which must match the key saved in the app: see docs/12-site-scripts-api.md)";
    throw new Error(`the site answered: ${why}`);
  }
  let text = "", buf = "", done: any = null;
  const dec = new TextDecoder();
  for await (const part of res.body as unknown as AsyncIterable<Uint8Array>) {
    buf += dec.decode(part, { stream: true });
    let k;
    while ((k = buf.indexOf("\n\n")) >= 0) {
      const ev = buf.slice(0, k).split("\n").filter((l) => l.startsWith("data:")).map((l) => l.slice(5).trim()).join("");
      buf = buf.slice(k + 2);
      if (!ev) continue;
      const j = JSON.parse(ev);
      if (j.text) { text += j.text; onText?.(text); }
      if (j.done) done = j;
    }
  }
  if (!done?.ok) throw new Error(done?.error ?? "the site's answer stopped early");
  console.log(`${a.tag} site model ${done.model ?? "?"}, ${done.usage?.output_tokens ?? "?"} tokens in ${done.usage?.seconds ?? "?"} s`);
  const answer = conform(done.json ?? JSON.parse(text), shape);  // in the full shape the app asked for
  return { text: JSON.stringify(answer), model: String(done.model ?? "your site"), outputTokens: done.usage?.output_tokens ?? null, seconds: done.usage?.seconds ?? null };
}

/** A site answer fitted to the schema it was asked for. The local model is held to the schema word by word; the site's
 *  model isn't always (owner, 2026-12-08: a spoken line came back as one item, not a list of one, and the plan
 *  stopped with "(mb.says ?? []).slice is not a function"). Only the shapes are fixed: one item where a list was
 *  asked is a list of one, a list where one thing was asked is its first, "Pip: Hi!" where a line was asked is who
 *  says what, a number where text was asked is text. Nothing is made up; what's missing stays missing. */
export function conform(v: any, s: any): any {
  if (v == null || !s || typeof s !== "object") return v;
  const type = Array.isArray(s.type) ? s.type.find((t: string) => t !== "null") : s.type;
  if (type === "array") {
    const items = s.items ?? {};
    let list: any[] = Array.isArray(v) ? v : [v];
    if (!Array.isArray(v) && typeof v === "string" && (items.type ?? "string") === "string" && v.includes(",")) list = v.split(",").map((x) => x.trim()).filter(Boolean);
    return list.map((x) => conform(x, items));
  }
  if (type === "object") {
    let o: any = v;
    if (Array.isArray(o)) o = o.find((x) => x && typeof x === "object" && !Array.isArray(x)) ?? {};
    if (typeof o === "string") {
      const props = s.properties ?? {};
      const m = o.match(/^\s*([^:]{1,40}):\s*(.+)$/s);
      if ("line" in props && "character" in props) o = m ? { character: m[1]!.trim(), line: m[2]!.trim() } : { line: o };
      else { try { o = JSON.parse(o); } catch { o = {}; } }
    }
    if (!o || typeof o !== "object" || Array.isArray(o)) return {};
    const out: any = { ...o };
    for (const [k, ps] of Object.entries(s.properties ?? {})) if (k in out) out[k] = conform(out[k], ps);
    return out;
  }
  if (type === "string") {
    if (typeof v === "string") return v;
    if (typeof v === "number" || typeof v === "boolean") return String(v);
    if (Array.isArray(v)) return v.map((x) => (typeof x === "string" ? x : JSON.stringify(x))).join(" ");
    return JSON.stringify(v);
  }
  if (type === "number" || type === "integer") {
    const n = Number(Array.isArray(v) ? v[0] : v);
    return Number.isFinite(n) ? (type === "integer" ? Math.round(n) : n) : v;
  }
  if (type === "boolean") return typeof v === "boolean" ? v : v === "true" ? true : v === "false" ? false : v;
  return v;
}

/** The site's model is busy (Gemini "high demand", rate limits): it usually frees up within a minute. */
export const siteBusy = (e: unknown) => /\b(503|429)\b|high demand|overloaded|UNAVAILABLE|RESOURCE_EXHAUSTED|rate.?limit|try again later/i.test(String((e as Error)?.message ?? e));

/** siteGenerateOnce, tried again after 15, 30 and 60 s while the site's model is busy. */
export async function siteGenerate(a: SiteAsk, onText?: (text: string) => void, onWait?: (seconds: number, attempt: number) => void): Promise<SiteDone> {
  for (let tries = 0; ; tries++) {
    try { return await siteGenerateOnce(a, onText); } catch (e) {
      if (!siteBusy(e) || tries >= 3) throw e;
      const wait = [15, 30, 60][tries]!;
      console.log(`${a.tag}: your site is busy (${String((e as Error).message).slice(0, 80)}); trying again in ${wait} s`);
      onWait?.(wait, tries + 2);
      await new Promise((r) => setTimeout(r, wait * 1000));
    }
  }
}
