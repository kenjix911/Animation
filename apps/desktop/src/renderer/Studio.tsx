// The owner's own editors (overhaul P3): Story Editor (every shot), Cast (Character Studio: looks, the locker) and
// Places (Environment Studio: locations, saved presets). They only edit a copy of story.json; Save sends it through
// the pipeline's own check (07-edit), which refuses anything a planned story couldn't have, keeps the voice when the
// words are the same, and the renderer then remakes only the shots that changed.
import { useEffect, useState } from "react";
import type { Api, Job, Locker, Vocab } from "../shared/types";

const api = (window as unknown as { api: Api }).api;
type Raw = Record<string, any>;
const MOVES = new Set(["walk-in", "walk-out", "walk-across", "walk-forward", "run-in", "run-away", "pace", "turn-around", "sneak", "march", "sneak-in", "glide"]);
const nice = (s: string) => s.replace(/-/g, " ");

/** A copy of the job's story to edit, saved through 07-edit. Refreshes from disk while nothing is changed. */
function useDraft(job: Job) {
  const [draft, setDraft] = useState<Raw | null>(null);
  const [dirty, setDirty] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; text: string; errors?: string[] } | null>(null);
  const [saving, setSaving] = useState(false);
  const disk = JSON.stringify(job.story);
  useEffect(() => { if (!dirty && job.story) setDraft(JSON.parse(disk)); }, [disk, dirty]);
  const change = (fn: (s: Raw) => void) => {
    setDraft((d) => { const n = structuredClone(d) as Raw; fn(n); return n; });
    setDirty(true);
    setMsg(null);
  };
  const save = async () => {
    if (!draft) return;
    setSaving(true);
    const r = await api.saveStory(job.id, draft);
    setSaving(false);
    if (r.ok) { setDirty(false); setMsg({ ok: true, text: r.message ?? "Saved" }); }
    else setMsg({ ok: false, text: "Not saved: fix these first", errors: r.errors });
  };
  const discard = () => { setDirty(false); setMsg(null); if (job.story) setDraft(JSON.parse(disk)); };
  return { draft, dirty, msg, saving, change, save, discard };
}

function SaveBar({ d, busy, what }: { d: ReturnType<typeof useDraft>; busy: boolean; what: string }) {
  return (
    <div className="savebar glass">
      <button className="btn primary" disabled={!d.dirty || d.saving || busy} onClick={() => void d.save()}>{d.saving ? "Checking…" : "Save changes"}</button>
      <button className="btn" disabled={!d.dirty || d.saving} onClick={d.discard}>Discard</button>
      <span className="small muted" style={{ flex: 1 }}>
        {busy ? "This video is rendering: edits can be saved when it's done." : d.msg ? "" : d.dirty ? `Unsaved changes to the ${what}.` : `Edit the ${what}; Save checks it like a planned story.`}
      </span>
      {d.msg && <span className="small" style={{ color: d.msg.ok ? "var(--ok)" : "var(--warn)" }}>{d.msg.text}</span>}
      {d.msg?.errors?.length ? (
        <div className="small savebar-errors">{d.msg.errors.slice(0, 8).map((e, i) => <div key={i}>• {e}</div>)}</div>
      ) : null}
    </div>
  );
}

const Pick = ({ value, options, onChange, empty, label }: { value: string | null | undefined; options: string[]; onChange: (v: string) => void; empty?: string; label?: (v: string) => string }) => (
  <select className="field pick" value={value ?? ""} onChange={(e) => onChange(e.target.value)}>
    {empty !== undefined && <option value="">{empty}</option>}
    {value && !options.includes(value) && <option value={value}>{value}</option>}
    {options.map((o) => <option key={o} value={o}>{label ? label(o) : nice(o)}</option>)}
  </select>
);
const Colour = ({ value, onChange }: { value: string | undefined; onChange: (v: string) => void }) => (
  <input type="color" className="swatch-input" value={/^#[0-9a-fA-F]{6}$/.test(value ?? "") ? value : "#888888"} onChange={(e) => onChange(e.target.value.toUpperCase())} />
);
/** Sets or clears one entry of a per-character map on a shot (faces, actions, poses, holds, direction). */
function setIn(obj: Raw, key: string, id: string, v: string) {
  const m = { ...(obj[key] ?? {}) };
  if (v) m[id] = v; else delete m[id];
  obj[key] = m;
}

// ------------------------------------------------------------------ Story Editor

export function StoryEditor({ job, busy }: { job: Job; busy: boolean }) {
  const [vocab, setVocab] = useState<Vocab | null>(null);
  useEffect(() => void api.vocabulary().then(setVocab), []);
  const d = useDraft(job);
  const s = d.draft;
  if (!s) return <div className="panel glass muted">story.json could not be read.</div>;
  if (!vocab) return null;
  const name = (id: string) => s.characters.find((c: Raw) => c.id === id)?.name ?? id;
  const locs: Raw[] = s.locations ?? [];
  const objectsAt = (loc: string | undefined) => {
    const l = locs.find((x) => x.id === loc);
    const base = l?.same_as ? locs.find((x) => x.id === l.same_as) : l;
    return ((base?.objects ?? []) as Raw[]).filter((o) => o.id).map((o) => String(o.id));
  };
  let flat = 0;
  return (
    <>
      {s.hook && <div className="panel glass"><div className="small muted">Hook</div><div style={{ fontSize: 17, fontWeight: 650, marginTop: 4 }}>“{s.hook.line}”</div></div>}
      {Array.isArray(s.facts) && s.facts.length > 0 && (
        <div className="panel glass">
          <b>Facts to check before you upload</b>
          <div className="small muted" style={{ marginTop: 2 }}>What this video states as true. Check each one; the link searches the encyclopedia for its subject.</div>
          {(s.facts as Raw[]).map((f, i) => (
            <div key={i} className="row" style={{ gap: 8, marginTop: 6 }}>
              <span className="small" style={{ flex: 1 }}>{i + 1}. {f.claim}</span>
              <a className="small" href={f.source_url} target="_blank" rel="noreferrer">check ›</a>
            </div>
          ))}
        </div>
      )}
      {(s.beats as Raw[]).map((b, bi) => (
        <div key={b.id} className="panel glass">
          <div className="beat-id">{String(b.id).toUpperCase()}</div>
          <textarea className="field" rows={2} value={b.narration ?? ""} placeholder="Narration (what the narrator says)"
            onChange={(e) => d.change((n) => { n.beats[bi].narration = e.target.value || null; })} />
          {(b.dialogue ?? []).map((ln: Raw, li: number) => (
            <div key={li} className="row" style={{ marginTop: 6 }}>
              <span className="small" style={{ width: 120, flex: "none" }}>{name(ln.character)} says</span>
              <input className="field" value={ln.line} onChange={(e) => d.change((n) => { n.beats[bi].dialogue[li].line = e.target.value; })} />
            </div>
          ))}
          {(b.shots as Raw[]).map((sh, si) => {
            const num = ++flat;
            const upd = (fn: (x: Raw) => void) => d.change((n) => fn(n.beats[bi].shots[si]));
            const inFrame: string[] = sh.in_frame ?? [];
            return (
              <div key={si} className="shot-edit">
                <div className="row" style={{ flexWrap: "wrap", gap: 6 }}>
                  <b className="small" style={{ width: 52 }}>Shot {num}</b>
                  <Pick value={sh.shot} options={vocab.shots} onChange={(v) => upd((x) => { x.shot = v; })} />
                  {locs.length > 0 && <Pick value={sh.location} options={locs.map((l) => l.id)} label={(id) => locs.find((l) => l.id === id)?.name ?? id} onChange={(v) => upd((x) => { x.location = v; })} />}
                  <Pick value={sh.effect} options={vocab.effects} empty="no effect" onChange={(v) => upd((x) => { x.effect = v || null; })} />
                  {sh.shot === "detail" && <Pick value={sh.subject} options={objectsAt(sh.location)} empty="choose the object" onChange={(v) => upd((x) => { x.subject = v || null; })} />}
                  {sh.shot === "insert-prop" && <Pick value={sh.prop} options={vocab.props} empty="choose the prop" onChange={(v) => upd((x) => { x.prop = v || null; })} />}
                  {sh.coverage && <span className="chip" title="Added by timing: an extra angle cut into a long line">extra angle</span>}
                  <span style={{ marginLeft: "auto" }} />
                  <button className="btn small" title="Earlier" disabled={si === 0} onClick={() => d.change((n) => { const a = n.beats[bi].shots; [a[si - 1], a[si]] = [a[si], a[si - 1]]; })}>↑</button>
                  <button className="btn small" title="Later" disabled={si === b.shots.length - 1} onClick={() => d.change((n) => { const a = n.beats[bi].shots; [a[si + 1], a[si]] = [a[si], a[si + 1]]; })}>↓</button>
                  <button className="btn small" title="Another shot like this one" onClick={() => d.change((n) => { const a = n.beats[bi].shots; a.splice(si + 1, 0, { ...structuredClone(a[si]), coverage: undefined }); })}>⧉</button>
                  <button className="btn small" title="Remove this shot" disabled={b.shots.length === 1} onClick={() => d.change((n) => { n.beats[bi].shots.splice(si, 1); })}>✕</button>
                </div>
                <div className="row" style={{ flexWrap: "wrap", gap: 6, marginTop: 6 }}>
                  <span className="small muted">In the shot:</span>
                  {(s.characters as Raw[]).map((c) => {
                    const on = inFrame.includes(c.id);
                    return <button key={c.id} className={`chip toggle ${on ? "on" : ""}`} onClick={() => upd((x) => {
                      x.in_frame = on ? inFrame.filter((i) => i !== c.id) : [...inFrame, c.id];
                      if (on) { for (const m of ["faces", "actions", "poses", "holds", "direction"]) if (x[m]) delete x[m][c.id]; if (x.focus === c.id) x.focus = x.in_frame[0] ?? null; }
                      else x.faces = { ...(x.faces ?? {}), [c.id]: x.faces?.[c.id] ?? "neutral" };
                    })}>{c.name}</button>;
                  })}
                  {inFrame.length > 0 && <><span className="small muted" style={{ marginLeft: 8 }}>about:</span>
                    <Pick value={sh.focus} options={inFrame} label={name} empty="nobody" onChange={(v) => upd((x) => { x.focus = v || null; })} /></>}
                </div>
                {inFrame.map((id) => (
                  <div key={id} className="row cast-row">
                    <span className="small" style={{ width: 130, flex: "none", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{name(id)}</span>
                    <Pick value={sh.faces?.[id]} options={vocab.faces} empty="face" onChange={(v) => upd((x) => setIn(x, "faces", id, v))} />
                    <Pick value={sh.actions?.[id]} options={vocab.actions} empty="no action" onChange={(v) => upd((x) => { setIn(x, "actions", id, v); if (!MOVES.has(v) && x.direction) delete x.direction[id]; })} />
                    <Pick value={sh.poses?.[id]} options={vocab.poses} empty="standing" onChange={(v) => upd((x) => setIn(x, "poses", id, v === "idle" ? "" : v))} />
                    <Pick value={sh.holds?.[id]} options={vocab.held} empty="empty hands" onChange={(v) => upd((x) => setIn(x, "holds", id, v))} />
                    {MOVES.has(sh.actions?.[id]) && <Pick value={sh.direction?.[id]} options={["left", "right", "away", "toward"]} empty="any way" onChange={(v) => upd((x) => setIn(x, "direction", id, v))} />}
                  </div>
                ))}
              </div>
            );
          })}
          <button className="btn small" style={{ marginTop: 8 }} onClick={() => d.change((n) => {
            const a = n.beats[bi].shots; const last = a[a.length - 1];
            a.push({ shot: "wide-player", location: last?.location, in_frame: last?.in_frame ?? [], focus: last?.focus ?? null, faces: { ...(last?.faces ?? {}) }, poses: {}, actions: {}, effect: null, sfx: null, prop: null });
          })}>＋ Add a shot to {String(b.id).toUpperCase()}</button>
        </div>
      ))}
      <SaveBar d={d} busy={busy} what="shots" />
    </>
  );
}

// ------------------------------------------------------------------ Cast (Character Studio)

export function CastStudio({ job, busy }: { job: Job; busy: boolean }) {
  const [vocab, setVocab] = useState<Vocab | null>(null);
  const [locker, setLocker] = useState<Locker | null>(null);
  const [notes, setNotes] = useState<Record<string, string>>({});
  useEffect(() => { void api.vocabulary().then(setVocab); void api.locker().then(setLocker); }, []);
  const d = useDraft(job);
  const s = d.draft;
  if (!s || !vocab) return null;
  const cast = s.characters as Raw[];
  const newId = (base: string) => { let id = base.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "someone"; let k = 2; const b0 = id; while (cast.some((c) => c.id === id)) id = `${b0}-${k++}`; return id; };
  return (
    <>
      {locker && locker.cast.length > 0 && (
        <div className="panel glass">
          <b>Your locker</b>
          <div className="small muted" style={{ marginTop: 2 }}>Characters you saved. Add one to this video, then put them in shots in the Story tab.</div>
          <div className="locker">
            {locker.cast.map((e) => (
              <div key={e.name} className="locker-item">
                <div><b className="small">{e.name}</b>{e.note && <div className="small muted">{e.note}</div>}</div>
                <button className="btn small" onClick={() => d.change((n) => { n.characters.push({ ...structuredClone(e.data), id: newId(String(e.data.name ?? e.name)) }); })}>Add</button>
                <button className="btn small" title="Remove from the locker" onClick={() => void api.deleteFromLocker("cast", e.name).then(setLocker)}>✕</button>
              </div>
            ))}
          </div>
        </div>
      )}
      {cast.map((c, ci) => {
        const L: Raw | undefined = c.look;
        const upd = (fn: (l: Raw, ch: Raw) => void) => d.change((n) => fn(n.characters[ci].look, n.characters[ci]));
        const used = (s.beats as Raw[]).some((b) => (b.shots as Raw[]).some((x) => (x.in_frame ?? []).includes(c.id)));
        return (
          <div key={c.id} className="panel glass">
            <div className="row" style={{ gap: 8 }}>
              <input className="field" style={{ maxWidth: 260, fontWeight: 600 }} value={c.name} onChange={(e) => d.change((n) => { n.characters[ci].name = e.target.value; })} />
              <span className="small muted">{c.id}{used ? "" : " · not in any shot yet"}</span>
              <span style={{ marginLeft: "auto" }} />
              <input className="field" style={{ maxWidth: 240 }} placeholder="Note for the locker (who they are to the others)" value={notes[c.id] ?? ""} onChange={(e) => setNotes({ ...notes, [c.id]: e.target.value })} />
              <button className="btn small" onClick={() => void api.saveToLocker("cast", { name: c.name, note: notes[c.id] ?? "", data: c }).then(setLocker)}>Save to locker</button>
              {!used && <button className="btn small" title="Remove from this video" onClick={() => d.change((n) => { n.characters.splice(ci, 1); })}>✕</button>}
            </div>
            {!L ? <div className="small muted" style={{ marginTop: 8 }}>A built-in avatar ({c.asset}): its look comes with it.</div> : (
              <div className="look-grid">
                <label>Body <Pick value={L.body} options={vocab.bodies} onChange={(v) => upd((l) => { l.body = v; })} /></label>
                <label>Skin <Colour value={L.skin} onChange={(v) => upd((l) => { l.skin = v; })} /></label>
                <label>Face <Pick value={L.face_style} options={vocab.face_styles} empty="default" onChange={(v) => upd((l) => { if (v) l.face_style = v; else delete l.face_style; })} /></label>
                <label>Hair <Pick value={L.hair?.style} options={vocab.hair} onChange={(v) => upd((l) => { l.hair = { ...(l.hair ?? {}), style: v }; })} />
                  <Colour value={L.hair?.color} onChange={(v) => upd((l) => { l.hair = { ...(l.hair ?? { style: "short" }), color: v }; })} /></label>
                <label>Beard <Pick value={L.beard?.style} options={vocab.beards} empty="none" onChange={(v) => upd((l) => { if (v && v !== "none") l.beard = { ...(l.beard ?? {}), style: v }; else delete l.beard; })} />
                  {L.beard && <Colour value={L.beard.color} onChange={(v) => upd((l) => { l.beard = { ...l.beard, color: v }; })} />}</label>
                <label>Hat <Pick value={L.headwear?.item} options={vocab.headwear} empty="none" onChange={(v) => upd((l) => { if (v && v !== "none") l.headwear = { ...(l.headwear ?? {}), item: v }; else delete l.headwear; })} />
                  {L.headwear && <Colour value={L.headwear.color} onChange={(v) => upd((l) => { l.headwear = { ...l.headwear, color: v }; })} />}</label>
                <div className="look-outfit">
                  <span className="small muted">Clothes</span>
                  {((L.outfit ?? []) as Raw[]).map((o, oi) => (
                    <div key={oi} className="row" style={{ gap: 6, marginTop: 4 }}>
                      <Pick value={o.item} options={vocab.outfits} onChange={(v) => upd((l) => { l.outfit[oi].item = v; })} />
                      <Colour value={o.color} onChange={(v) => upd((l) => { l.outfit[oi].color = v; })} />
                      <span className="small muted">trim</span>
                      <Colour value={o.trim} onChange={(v) => upd((l) => { l.outfit[oi].trim = v; })} />
                      <button className="btn small" onClick={() => upd((l) => { l.outfit.splice(oi, 1); })}>✕</button>
                    </div>
                  ))}
                  <button className="btn small" style={{ marginTop: 6 }} onClick={() => upd((l) => { l.outfit = [...(l.outfit ?? []), { item: "shirt", color: "#6A7A8A" }]; })}>＋ Clothing</button>
                </div>
              </div>
            )}
          </div>
        );
      })}
      <SaveBar d={d} busy={busy} what="cast" />
    </>
  );
}

// ------------------------------------------------------------------ Places (Environment Studio)

export function PlacesStudio({ job, busy }: { job: Job; busy: boolean }) {
  const [vocab, setVocab] = useState<Vocab | null>(null);
  const [locker, setLocker] = useState<Locker | null>(null);
  useEffect(() => { void api.vocabulary().then(setVocab); void api.locker().then(setLocker); }, []);
  const d = useDraft(job);
  const s = d.draft;
  if (!s || !vocab) return null;
  const locs = (s.locations ?? []) as Raw[];
  if (!locs.length) return <div className="panel glass muted">This video uses a built-in place ({s.setting ?? "the bedroom"}), not one built from a plan, so there's nothing to edit here.</div>;
  const newId = (base: string) => { let id = base.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 24) || "place"; let k = 2; const b0 = id; while (locs.some((l) => l.id === id)) id = `${b0}-${k++}`; return id; };
  const toggle = (list: string[] | undefined, v: string) => (list ?? []).includes(v) ? (list ?? []).filter((x) => x !== v) : [...(list ?? []), v];
  return (
    <>
      {locker && locker.places.length > 0 && (
        <div className="panel glass">
          <b>Saved places</b>
          <div className="small muted" style={{ marginTop: 2 }}>Places you saved as presets. Add one to this video, then choose it for shots in the Story tab.</div>
          <div className="locker">
            {locker.places.map((e) => (
              <div key={e.name} className="locker-item">
                <div><b className="small">{e.name}</b>{e.note && <div className="small muted">{e.note}</div>}</div>
                <button className="btn small" onClick={() => d.change((n) => { const { same_as: _x, ...rest } = structuredClone(e.data) as Raw; n.locations.push({ ...rest, id: newId(String(e.data.name ?? e.name)) }); })}>Add</button>
                <button className="btn small" title="Remove from saved places" onClick={() => void api.deleteFromLocker("places", e.name).then(setLocker)}>✕</button>
              </div>
            ))}
          </div>
        </div>
      )}
      {locs.map((l, li) => {
        const upd = (fn: (x: Raw) => void) => d.change((n) => fn(n.locations[li]));
        const used = (s.beats as Raw[]).some((b) => (b.shots as Raw[]).some((x) => x.location === l.id));
        const twin = l.same_as ? locs.find((x) => x.id === l.same_as) : null;
        return (
          <div key={l.id} className="panel glass">
            <div className="row" style={{ gap: 8 }}>
              <input className="field" style={{ maxWidth: 320, fontWeight: 600 }} value={l.name ?? ""} onChange={(e) => upd((x) => { x.name = e.target.value; })} />
              <span className="small muted">{l.id}{twin ? ` · the same place as ${twin.name ?? twin.id}, at another time` : ""}{used ? "" : " · no shot uses it yet"}</span>
              <span style={{ marginLeft: "auto" }} />
              {!twin && <button className="btn small" onClick={() => void api.saveToLocker("places", { name: l.name ?? l.id, data: l }).then(setLocker)}>Save as preset</button>}
              {!used && !locs.some((x) => x.same_as === l.id) && <button className="btn small" title="Remove from this video" onClick={() => d.change((n) => { n.locations.splice(li, 1); })}>✕</button>}
            </div>
            <div className="look-grid">
              {!twin && <label>Kind <Pick value={l.base} options={vocab.bases} onChange={(v) => upd((x) => { x.base = v; })} /></label>}
              {!twin && <label>Size <Pick value={l.size} options={["small", "medium", "large", "huge"]} empty="medium" onChange={(v) => upd((x) => { if (v) x.size = v; else delete x.size; })} /></label>}
              {!twin && <label>Era <Pick value={l.era} options={vocab.eras} empty="from the story" onChange={(v) => upd((x) => { if (v) x.era = v; else delete x.era; })} /></label>}
              <label>Time <Pick value={l.time} options={vocab.times} onChange={(v) => upd((x) => { x.time = v; })} /></label>
              <label>Weather <Pick value={l.weather} options={vocab.weather} empty="clear" onChange={(v) => upd((x) => { if (v) x.weather = v; else delete x.weather; })} /></label>
              <label>Mood <Pick value={l.mood} options={vocab.moods} onChange={(v) => upd((x) => { x.mood = v; })} /></label>
              <label>State <Pick value={l.state} options={["burned", "ruined"]} empty="as built" onChange={(v) => upd((x) => { if (v) x.state = v; else delete x.state; })} /></label>
              {!twin && <label>Ground <Pick value={l.ground?.material} options={vocab.materials} empty="default" onChange={(v) => upd((x) => { if (v) x.ground = { ...(x.ground ?? {}), material: v }; else delete x.ground; })} />
                {l.ground && <Colour value={l.ground.color} onChange={(v) => upd((x) => { x.ground = { ...x.ground, color: v }; })} />}</label>}
            </div>
            {!twin && (<>
              <div className="row" style={{ flexWrap: "wrap", gap: 6, marginTop: 10 }}>
                <span className="small muted">Around it:</span>
                {vocab.features.map((f) => <button key={f} className={`chip toggle ${(l.features ?? []).includes(f) ? "on" : ""}`} onClick={() => upd((x) => { x.features = toggle(x.features, f); })}>{nice(f)}</button>)}
                <span className="small muted" style={{ marginLeft: 8 }}>Effects:</span>
                {vocab.place_effects.map((f) => <button key={f} className={`chip toggle ${(l.effects ?? []).includes(f) ? "on" : ""}`} onClick={() => upd((x) => { x.effects = toggle(x.effects, f); })}>{nice(f)}</button>)}
              </div>
              <div className="small muted" style={{ marginTop: 10 }}>Things in it</div>
              {((l.objects ?? []) as Raw[]).map((o, oi) => (
                <div key={oi} className="row" style={{ gap: 6, marginTop: 4, flexWrap: "wrap" }}>
                  <Pick value={o.kind} options={vocab.objects} onChange={(v) => upd((x) => { x.objects[oi].kind = v; })} />
                  <Pick value={o.zone} options={vocab.zones} empty="anywhere" onChange={(v) => upd((x) => { if (v) x.objects[oi].zone = v; else delete x.objects[oi].zone; })} />
                  <input className="field" type="number" min={1} max={12} style={{ width: 64 }} value={o.count ?? 1} onChange={(e) => upd((x) => { const k = Math.max(1, Math.min(12, Number(e.target.value) || 1)); if (k > 1) x.objects[oi].count = k; else delete x.objects[oi].count; })} />
                  {o.id && <span className="small muted">id: {o.id}</span>}
                  {o.kind === "custom" && <span className="small muted">(a custom shape from the plan)</span>}
                  <button className="btn small" onClick={() => upd((x) => { x.objects.splice(oi, 1); })}>✕</button>
                </div>
              ))}
              <button className="btn small" style={{ marginTop: 6 }} onClick={() => upd((x) => { x.objects = [...(x.objects ?? []), { kind: vocab.objects.includes("table") ? "table" : vocab.objects[0], zone: "center-back" }]; })}>＋ Thing</button>
            </>)}
          </div>
        );
      })}
      <SaveBar d={d} busy={busy} what="places" />
    </>
  );
}
