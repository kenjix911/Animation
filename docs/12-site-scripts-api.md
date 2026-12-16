# 12 · Scripts from the owner's site

> Since 2026-12-15 Cadence Studio also exports a full **production package** per story (cast, places, props, beats
> with must-see events, shots, continuity): see `docs/15-production-packages.md`. Open it in New video → 📦.

The app's New video → "Script from my site" → **📥 Load from my site** lists the latest scripts the owner's Cadence
Studio site made, using the same API key as the voice (`GET /api/v1/scripts`). Picking one fills in the title and
script; scripts already made show "✓ made". The app then plans the video as usual (`docs/11-scene-plans.md`).

Checked 2026-11-30: the site answers `404 API endpoint not found` for `/api/v1/scripts`, so it needs the endpoint
below. Paste this prompt into Google AI Studio (in the Cadence Studio app):

```text
Add one more API endpoint to this app, next to the existing /api/v1/tts, /api/v1/generate and /api/v1/health endpoints. Do not change those endpoints or the existing UI.

PURPOSE
A desktop app ("Story Shorts") turns the scripts this app's idea generator writes into animated videos. It needs to list those scripts.

1. SAVE EVERY SCRIPT
Whenever the idea generator creates a script (an idea with its finished narration), save it in this app's persistent storage (keep using whatever storage the app already has; add simple persistent storage if it has none). Store:
- id: a unique id (string)
- title: the idea's title
- script: the full narration text exactly as shown to the user, including voice directions like <gasp> and |Emphasis|
- category: one of "history", "scary", "funny" (pick the closest; "history" for true historical stories)
- created_at: ISO 8601 date-time
Saving must never change what the user sees.

2. ENDPOINT: GET /api/v1/scripts
- AUTH: exactly like /api/v1/tts: require Authorization: Bearer <CADENCE_API_KEY> (the same secret and the same check). Missing or wrong key: HTTP 401 {"ok": false, "error": "Invalid API key."}
- Query parameters (optional): limit (default 20, max 50), since (ISO date-time: only scripts created after it).
- Response (HTTP 200), newest first:
  {"ok": true, "scripts": [{"id": "...", "title": "...", "script": "...", "category": "history", "created_at": "2026-11-30T12:00:00Z"}]}
- Errors are JSON, never HTML: 400 {"ok": false, "error": "..."}, 500 {"ok": false, "error": "Server error."}
- Never log the key or the scripts.

3. ENDPOINT: GET /api/v1/scripts/{id}
- Same auth. Returns {"ok": true, "script": {...one script as above...}} or 404 {"ok": false, "error": "Script not found."}

4. HEALTH
Add "scripts" to the "endpoints" list that GET /api/v1/health returns.

5. DOCS
In the "Connect via API" panel, add a "Scripts" tab with the request and response format above and a short curl example (with YOUR_CADENCE_API_KEY as a placeholder, never the real key).
```

Test after AI Studio builds it (should return `"ok": true`):

```bash
curl -s "https://cadencestudio911.ai.studio/api/v1/scripts?limit=3" -H "Authorization: Bearer YOUR_CADENCE_API_KEY"
```

## If the app says "Invalid API key" but the site says it works (2026-11-30)

The voice endpoint (`/api/v1/tts`) checks the keys made in the site's API panel. The endpoints built from these
prompts (`/api/v1/generate`, `/api/v1/health`, `/api/v1/scripts`) compare against the `CADENCE_API_KEY` secret in
AI Studio's Settings → Secrets. When the two differ, the voice works but scripts and scene planning are refused
(planning then quietly falls back to the local model). Fix it either way:

- Quick: in AI Studio → Settings → Secrets, set `CADENCE_API_KEY` to exactly the key saved in the app.
- Lasting: paste this into AI Studio:

```text
Make /api/v1/generate, /api/v1/health, /api/v1/scripts and /api/v1/scripts/{id} use exactly the same API key check as /api/v1/tts: reuse the very same auth code or middleware, so every key that works for /api/v1/tts also works for these endpoints (Authorization: Bearer <key> or x-api-key: <key>). Keep the JSON error {"ok": false, "error": "Invalid API key."} with HTTP 401 for a missing or wrong key. Do not change /api/v1/tts or anything else.
```

## Make the site's director think harder (2026-11-30)

Since 2026-11-30 the app plans every video in three passes through `/api/v1/generate` (imagine the film → design the
shots → a critic scores every beat → redesign the weak ones; `docs/11-scene-plans.md`). Each pass sends `system`,
`user`, `schema` (a JSON Schema), `temperature`, `max_output_tokens` (up to 14000) and `stream: true`. Paste this into
Google AI Studio (in the Cadence Studio app) so those passes get the best model and room to think:

```text
Improve the existing POST /api/v1/generate endpoint. Keep its URL, its auth (exactly as it is now), its streaming format (server-sent events with {"text": "..."} pieces and a final {"done": true, "ok": true, "json": {...}, "model": "...", "usage": {"output_tokens": n, "seconds": n}}) and its error format. Change only this:

1. MODEL: use the most capable Gemini Pro model available to this app, with thinking turned on and a generous thinking budget. If that model fails or is rate-limited, retry once with the next best model, and put the model actually used in "model".
2. LENGTH AND TIME: honour max_output_tokens from the request up to 32000 (the thinking budget comes on top of it), and allow each request to run for up to 5 minutes before timing out.
3. SCHEMA: pass the request's "schema" to Gemini as a JSON Schema for structured output (responseMimeType "application/json" with responseJsonSchema), so every keyword it uses works (enum, maxLength, minItems, maxItems, required, nested objects and arrays). If Gemini rejects the schema, retry once without it but still ask for JSON, and parse the answer.
4. JSON: "json" in the final event must be the parsed answer object. If the text isn't valid JSON, try once to repair it (strip code fences, cut anything after the last closing brace) before reporting {"ok": false, "error": "The model's answer wasn't valid JSON."}.
5. Never log the key, the prompts or the answers.

Do not change any other endpoint or the UI.
```

After AI Studio builds it, plan any script in the app: the log shows `DIRECT imagining: site model …`, then the critic's
scores per beat (`DIRECT critic b1: shows the words 8/10, cinematic 7/10`).

## A storyboard with every script (Stage 5, 2026-12-02)

The site's idea generator knows the story best while it writes it, so it also writes the storyboard: for every
sentence, what the viewer sees. The app loads it with the script (📥 Load from my site) and the director starts from
it instead of imagining the film from scratch (it still designs the shots, runs the critic and makes a storyboard
for you to check). Paste this into Google AI Studio (in the Cadence Studio app):

```text
Extend the idea generator and the scripts API. Do not change anything the user sees except where step 4 says so, and keep every existing endpoint working exactly as before.

PURPOSE
A desktop app ("Story Shorts") turns this app's scripts into animated vertical videos (YouTube Shorts) in a blocky Roblox-like 3D style. Besides the narration, it needs a storyboard: for every sentence, what the viewer sees. Write it while writing the script, when the story is clearest.

1. STORYBOARD WITH EVERY SCRIPT
Whenever the idea generator finishes a script, write a storyboard for it in the same generation step (or a second call with the finished script), and save it with the script (field "storyboard"). It is a JSON object:
{
  "vision": "one paragraph: the look and feel of the whole film (era, colours, light, pace)",
  "era": "when and where, e.g. 'Königsberg, East Prussia, winter 1945'",
  "places": [{"name": "the burning Prussian archives", "looks_like": "what the set looks like, concretely", "light_and_weather": "night, snow, orange fire glow", "who_else_is_there": "soldiers loading crates, civilians fleeing with papers"}],
  "cast": [{"name": "Captain Richter", "role": "army officer in charge", "looks_like": "grey-green uniform, peaked cap, thin mustache"}],
  "lines": [{"line": "the sentence exactly as it appears in the script", "we_see": "what the viewer sees, as a film director would describe the shot", "camera": "how the camera sees it (wide establishing, low angle, close-up on the ledger, following him from behind...)", "people": "who is on screen and what each one is doing, including crowds and extras", "atmosphere": "light, weather, fire, smoke, fog"}]
}
Rules for the storyboard:
- One entry in "lines" for every sentence of the script, in order; "line" copies the sentence word for word (voice directions like <gasp> may stay or be left out).
- Every sentence becomes a picture of exactly what it says. "The library burned" shows the library burning. "He vanished into the wilderness" shows him walking or running into deep wilderness until he is gone, then the empty place.
- Real places are full of life: streets, squares, battles, markets, palaces and churches have people doing something that fits the moment. Whenever the words imply other people ("his men", "anyone who leaves", "the crowd"), show them. Only a private room may be empty.
- Show, don't tell: objects and actions carry the meaning (the ledger slipped inside the uniform, papers thrown into the fire).
- The camera always has a reason: open a new place wide, go close for emotion, low angle for power, high angle for weakness, follow someone who leaves, pick out the object that matters. Vary the shots.
- Light and weather carry the mood (fire glow at night, cold dawn, snow, fog).
- The first sentence opens on the most striking image of the story.
- Audience: for "history" scripts 13+ and PG: grim facts may be told, but nothing gory is shown; violence happens off screen (show the moment before, the faces, the aftermath). For "scary" and "funny" scripts: kids 10-13, nothing frightening beyond spooky fun.
- Plain words, no markdown.

2. ENDPOINTS
- GET /api/v1/scripts: add "storyboard" to every script that has one (the object above).
- GET /api/v1/scripts/{id}: the same. If a saved script has no storyboard yet (it was written before this change), write one now from its script, save it, and return it.
- Same auth, same errors as now. Never log the key, the scripts or the storyboards.

3. HEALTH
Add "storyboards" to the "endpoints" list that GET /api/v1/health returns.

4. DOCS AND UI
- In the "Connect via API" panel's Scripts tab, add "storyboard" to the response format.
- Wherever the app shows a generated script, add a small collapsible "Storyboard" section under it listing each line with its "we_see" (read-only). Nothing else in the UI changes.
```

Test after AI Studio builds it (the newest script should have a storyboard):

```bash
curl -s "https://cadencestudio911.ai.studio/api/v1/scripts?limit=1" -H "Authorization: Bearer YOUR_CADENCE_API_KEY"
```

In the app, New video → 📥 Load from my site shows "🎞 storyboard" next to scripts that have one; picking one brings it
along, and the plan's log says `DIRECT using your site's storyboard`.

## Sign in with my site (2026-12-02)

The site signs in with Firebase (a Google pop-up), which Google refuses inside an app's own window. So the app's
**🔑 Sign in with my site** (Settings → Voice, and New video when loading scripts fails) opens the site's `/connect`
page in the owner's normal browser; they sign in as usual and press Connect; the site creates a key for their
account and hands it to the app on this computer only (an HTML form POST to a one-time listener on 127.0.0.1 with a
random code; `apps/desktop/src/main/connect.ts`). The key is saved encrypted like a pasted one; no password ever
passes through the app. Paste this into Google AI Studio (in the Cadence Studio app):

```text
Add a way for the desktop app "Story Shorts" to connect to the signed-in user's account, and make the scripts API return that user's ideas. Keep everything else working exactly as now.

1. CONNECT PAGE: /connect
- The app opens: /connect?app=story-shorts&port=<number>&state=<code>
- If the visitor isn't signed in, show the existing sign-in first, then come back to this page with the same query.
- When signed in, show a simple card: "Connect Story Shorts on this computer to your Cadence Studio account (<their email>)?" with a "Connect" button and a "Cancel" link.
- Check the query: port must be a whole number from 1024 to 65535 and state must be 16 to 128 letters and digits. Otherwise show "This link isn't valid. Start again from the app." and do nothing else.
- On Connect: create a new API key for the signed-in user, exactly like the keys made in the Remote API panel (same format, accepted everywhere those keys are), labelled "Story Shorts desktop app", stored with the user's account. Then hand it to the app by submitting a normal HTML form (method POST, not fetch or XHR) to http://127.0.0.1:<port>/callback with two fields: state (exactly as received) and key. Only ever 127.0.0.1 and the given port. Never show the key on the page, never put it in a URL, never log it.
- List this key in the Remote API panel like the others, so the user can revoke it.

2. KEYS BELONG TO AN ACCOUNT
Every API key (from the Remote API panel or the connect page) belongs to the account that made it. All /api/v1 endpoints (tts, generate, health, scripts) accept these keys with Authorization: Bearer <key> or x-api-key: <key> and know which account a key belongs to. A revoked or unknown key gets HTTP 401 {"ok": false, "error": "Invalid API key."}. Keep accepting the CADENCE_API_KEY secret exactly as now.

3. SCRIPTS ARE THE ACCOUNT'S IDEAS
GET /api/v1/scripts and GET /api/v1/scripts/{id} return the ideas and scripts of the account that owns the key: the same ones the website shows that user in the Story Creator after signing in (read on the server from the same place). If they're only kept in the browser today, also save them with the user's account on the server (and keep showing them exactly as now). Same response as before: newest first, {"ok": true, "scripts": [{"id": "...", "title": "...", "script": "...", "category": "history", "created_at": "...", "storyboard": {...}}]}.

Do not change any other part of the UI.
```

Test: in the app, Settings → Voice → 🔑 Sign in with my site → sign in in the browser → Connect → the tab says
"Story Shorts is connected ✓", the app says "Signed in", and New video → 📥 Load from my site lists your ideas.

## What the app sends and accepts (2026-12-08)

- Every request carries a non-empty `system` message (the site refuses one without: "Field 'system' is required").
  The Idea Lab's narration once sent its instructions as the user's message only.
- The site's model doesn't always keep to the schema it's given. Every answer is fitted to the schema it was asked for
  before the app reads it (`src/lib/site.ts`, `conform`): one item where a list was asked becomes a list of one, a
  list where one thing was asked becomes its first, `"Pip: Hi!"` where a spoken line was asked becomes who says what,
  a number where text was asked becomes text. Nothing is invented; what's missing stays missing. (Gemini returned a
  spoken line as one item and the plan stopped: "(mb.says ?? []).slice is not a function".)
- When Gemini refuses a request itself ("got status: INVALID_ARGUMENT", 2026-12-08: the first pass of a plan that had
  worked an hour before), the app asks again with the schema's shape only (types, fields, lists, required, enums; no
  lengths, counts or ranges), then once more after 20 s with a smaller answer budget, and keeps the plain shape for
  the rest of that run. Worth checking on the site: which model answered, and whether its fallback model takes
  `responseJsonSchema` with `maxLength`/`minItems` and a thinking budget.

