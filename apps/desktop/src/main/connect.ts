// "Sign in with my site" (owner, 2026-12-02): a one-time listener on 127.0.0.1 that receives a key for the owner's
// account from their site's /connect page (a plain HTML form POST from the browser, so the key is never in a URL or
// the browser history). Only the request carrying the random code from this sign-in is accepted. No Electron here,
// so it can be tested on its own.
import { randomBytes } from "node:crypto";
import { createServer } from "node:http";
import type { AddressInfo } from "node:net";

export type Connected = { ok: boolean; key?: string; error?: string };
const page = (title: string, msg: string) => `<!doctype html><meta charset="utf-8"><title>Story Shorts</title><body style="font-family:system-ui,sans-serif;background:#15131d;color:#eee;display:grid;place-items:center;height:100vh;margin:0"><div style="text-align:center"><h2>${title}</h2><p style="opacity:.75">${msg}</p></div></body>`;

/** Opens `${base}/connect?...` with open() and waits for the key. accept(key) saves it and says whether that worked. */
export function waitForKey(base: string, open: (url: string) => void, accept: (key: string) => Promise<{ ok: boolean; error?: string }>,
  timeoutMs = 5 * 60_000): { result: Promise<Connected>; cancel: () => void } {
  const state = randomBytes(16).toString("hex");
  let finish: (r: Connected) => void = () => {};
  const result = new Promise<Connected>((done) => {
    let finished = false;
    const server = createServer((req, res) => {
      const url = new URL(req.url ?? "/", "http://127.0.0.1");
      if (url.pathname !== "/callback") { res.writeHead(404).end(); return; }
      let body = "";
      req.on("data", (c: Buffer) => { body += c.toString(); if (body.length > 20000) req.destroy(); });
      req.on("end", async () => {
        const form = new URLSearchParams(body);
        const got = (k: string) => form.get(k) ?? url.searchParams.get(k) ?? "";
        if (got("state") !== state) {
          res.writeHead(400, { "content-type": "text/html; charset=utf-8" }).end(page("That sign-in didn't match", "Start again from the app: Settings → Sign in with my site."));
          return;
        }
        const saved = await accept(got("key"));
        res.writeHead(saved.ok ? 200 : 400, { "content-type": "text/html; charset=utf-8" })
          .end(saved.ok ? page("Story Shorts is connected ✓", "You can close this tab and go back to the app.") : page("Couldn't connect", saved.error ?? ""));
        finish(saved.ok ? { ok: true } : { ok: false, error: saved.error });
      });
    });
    const timer = setTimeout(() => finish({ ok: false, error: "The sign-in wasn't finished within 5 minutes. Try again." }), timeoutMs);
    finish = (r) => {
      if (finished) return;
      finished = true;
      clearTimeout(timer);
      server.close();
      done(r);
    };
    server.on("error", (e) => finish({ ok: false, error: `Couldn't start the sign-in: ${e.message}` }));
    server.listen(0, "127.0.0.1", () => {
      const port = (server.address() as AddressInfo).port;
      open(`${base}/connect?app=story-shorts&port=${port}&state=${state}`);
    });
  });
  return { result, cancel: () => finish({ ok: false, error: "Sign-in cancelled." }) };
}
