// Talking to the local model (Ollama). Offline; the app passes WRITER_MODEL / OLLAMA_HOST per computer.
import { readFileSync } from "node:fs";
import http from "node:http";
import https from "node:https";
import { join } from "node:path";

export type Msg = { role: "system" | "user" | "assistant"; content: string };

export function modelConfig() {
  const channel = JSON.parse(readFileSync(join(process.cwd(), "config/channel.json"), "utf8"));
  const model: string = process.env.WRITER_MODEL ?? channel.writer?.model ?? "gemma3:4b";
  const host: string = (process.env.OLLAMA_HOST ?? channel.writer?.host ?? "http://localhost:11434").replace(/\/$/, "");
  return { model, host };
}

/** POST, then read the answer as it streams, with no limit on how long the first word takes. fetch() gives up after
 *  5 minutes without a byte, and a big model reading a long brief on a busy computer can take longer (the overnight
 *  test, 2026-12-08: a plan failed with "fetch failed" after 4 minutes reading the first brief, longer for the second). */
function postStream(url: string, body: string): Promise<{ status: number; stream: AsyncIterable<Buffer>; text: () => Promise<string> }> {
  const u = new URL(url);
  const mod = u.protocol === "https:" ? https : http;
  return new Promise((resolve, reject) => {
    const req = mod.request(u, { method: "POST", headers: { "content-type": "application/json", "content-length": Buffer.byteLength(body) } }, (res) => {
      resolve({ status: res.statusCode ?? 0, stream: res, text: async () => { let t = ""; for await (const c of res) t += c; return t; } });
    });
    req.setTimeout(0);
    req.on("error", reject);
    req.end(body);
  });
}

/** Fails fast with a plain message if Ollama isn't there. */
export async function ensureOllama(host: string, tag: string) {
  try { await fetch(`${host}/api/version`); } catch {
    console.log(`${tag} FAIL: can't reach Ollama at ${host}. Is Ollama installed and running on this computer?`);
    process.exit(1);
  }
}

/** One model at a time (overhaul P1: an 8 GB card can't hold qwen3:8b and gemma3:4b together): unload every other
 *  model loaded on this Ollama before using `model`. Returns what was unloaded; never fails the caller. */
export async function soloModel(host: string, model: string): Promise<string[]> {
  const same = (a: string) => a === model || a === `${model}:latest` || `${a}:latest` === model;
  const gone: string[] = [];
  try {
    const ps = (await (await fetch(`${host}/api/ps`, { signal: AbortSignal.timeout(3000) })).json()) as { models?: { name: string }[] };
    for (const m of ps.models ?? []) {
      if (same(m.name)) continue;
      await fetch(`${host}/api/generate`, { method: "POST", body: JSON.stringify({ model: m.name, keep_alive: 0 }), signal: AbortSignal.timeout(15000) });
      gone.push(m.name);
    }
  } catch { /* an older Ollama without /api/ps, or busy: it swaps models itself when memory runs out */ }
  return gone;
}

/** Streamed chat with constrained JSON output. Streaming: no timeout while a slow computer thinks. */
/** Context just big enough for this prompt plus the answer. A bigger context than needed costs graphics
 *  memory: on an 8 GB card (RTX 3060 Ti) qwen3:8b with 12k context spills onto the CPU and gets several
 *  times slower. Measured on the director's prompts: about 4 characters per token (27K characters → 6.8K tokens);
 *  3.6 keeps a margin, because a prompt longer than the context gets cut silently. */
export function contextFor(messages: Msg[], schema: object, maxOut: number) {
  return contextPlan(messages, schema, maxOut).numCtx;
}
export const MAX_CONTEXT = 16384;
/** The context and the answer's room. When the prompt and the answer don't both fit in MAX_CONTEXT, the answer gets
 *  what's left (at least 2048 tokens); a prompt too long for even that is an error, never a prompt cut short without
 *  a word (Ollama drops the start of a prompt that doesn't fit: the director lost its rules that way). */
export function contextPlan(messages: Msg[], schema: object, maxOut: number): { numCtx: number; numPredict: number; promptTokens: number } {
  const chars = messages.reduce((a, m) => a + m.content.length, 0) + JSON.stringify(schema).length / 4;
  const promptTokens = Math.ceil(chars / 3.6) + 256;
  const numCtx = Math.min(MAX_CONTEXT, Math.max(4096, Math.ceil((promptTokens + maxOut) / 1024) * 1024));
  const numPredict = Math.min(maxOut, numCtx - promptTokens);
  if (numPredict < Math.min(2048, maxOut)) {
    throw new Error(`the prompt is about ${promptTokens} tokens, too long for the ${MAX_CONTEXT}-token context with room for the answer: use a shorter script, or fewer saved objects in the library`);
  }
  return { numCtx, numPredict, promptTokens };
}

export type ChatProgress = { tokens: number; tps: number | null; text: string; stage: "loading" | "reading" | "writing" | "done";
  promptTokens?: number; loadSeconds?: number; promptSeconds?: number; seconds?: number };

/** One progress line for the app (parsed by apps/desktop): `PROGRESS {...}`. */
export function progress(obj: Record<string, unknown>) {
  console.log(`PROGRESS ${JSON.stringify(obj)}`);
}

export async function chat(messages: Msg[], schema: object, opts: { model: string; host: string; tag: string; temperature?: number; maxOut?: number;
  onProgress?: (p: ChatProgress) => void }): Promise<string> {
  // "thinking" models (qwen3, deepseek-r1) would reason for minutes before the JSON: switch it off
  const thinking = /^(qwen3|deepseek-r1|magistral)/i.test(opts.model);
  const { numCtx, numPredict } = contextPlan(messages, schema, opts.maxOut ?? 4096);
  if (numPredict < (opts.maxOut ?? 4096)) console.log(`${opts.tag} the prompt is long: room for ${numPredict} tokens of answer (asked ${opts.maxOut ?? 4096})`);
  const gone = await soloModel(opts.host, opts.model);
  if (gone.length) console.log(`${opts.tag} unloaded ${gone.join(", ")} first (one model at a time)`);
  console.log(`${opts.tag} context ${numCtx} tokens`);
  const res = await postStream(`${opts.host}/api/chat`, JSON.stringify({
    model: opts.model, messages, format: schema, stream: true, ...(thinking ? { think: false } : {}),
    keep_alive: "15m", // ideas → critic → writer reuse the loaded model instead of reloading it
    // num_predict: never write past the context we sized (a run-on answer would push the prompt out of memory)
    options: { temperature: opts.temperature ?? 0.8, num_ctx: numCtx, num_predict: numPredict },
  }));
  if (res.status === 404) throw new Error(`The model "${opts.model}" isn't installed on ${opts.host}. Install it with: ollama pull ${opts.model}`);
  if (res.status < 200 || res.status >= 300) throw new Error(`Ollama answered ${res.status}: ${await res.text()}`);
  let text = "", buf = "", last = 0, tokens = 0, first = 0, finished = false;
  const t0 = Date.now();
  opts.onProgress?.({ tokens: 0, tps: null, text: "", stage: "reading" });
  const decoder = new TextDecoder();
  for await (const part of res.stream) {
    buf += decoder.decode(part, { stream: true });
    let nl;
    while ((nl = buf.indexOf("\n")) >= 0) {
      const line = buf.slice(0, nl).trim();
      buf = buf.slice(nl + 1);
      if (!line) continue;
      const j = JSON.parse(line) as { message?: { content?: string }; error?: string; done?: boolean; eval_count?: number; eval_duration?: number;
        prompt_eval_count?: number; prompt_eval_duration?: number; load_duration?: number; total_duration?: number };
      if (j.error) throw new Error(`Ollama: ${j.error}`);
      const piece = j.message?.content ?? "";
      if (piece) { tokens++; if (!first) first = Date.now(); }
      text += piece;
      if (j.done) {
        finished = true;
        const tps = j.eval_count && j.eval_duration ? j.eval_count / (j.eval_duration / 1e9) : null;
        const stats = { tokens: j.eval_count ?? tokens, tps, text, stage: "done" as const, promptTokens: j.prompt_eval_count,
          loadSeconds: (j.load_duration ?? 0) / 1e9, promptSeconds: (j.prompt_eval_duration ?? 0) / 1e9, seconds: (j.total_duration ?? 0) / 1e9 };
        console.log(`${opts.tag} model stats: ${stats.tokens} tokens written at ${tps ? tps.toFixed(1) : "?"} tokens/s; read ${stats.promptTokens ?? "?"} prompt tokens in ${stats.promptSeconds.toFixed(1)} s; model load ${stats.loadSeconds.toFixed(1)} s; total ${stats.seconds.toFixed(1)} s`);
        opts.onProgress?.(stats);
      } else if (Date.now() - last > 700) {
        const secs = first ? (Date.now() - first) / 1000 : 0;
        opts.onProgress?.({ tokens, tps: secs > 1 ? tokens / secs : null, text, stage: first ? "writing" : "reading" });
        last = Date.now();
      }
    }
  }
  void t0;
  // Ollama ends the stream without finishing when the model crashes (out of graphics memory, e.g. while a video renders)
  if (!finished) throw new Error("the local model stopped before finishing (often: not enough graphics memory while something else, like a render, uses the graphics card). Try again when nothing else is running.");
  return text;
}
