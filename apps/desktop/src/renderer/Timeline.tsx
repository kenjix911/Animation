// Timeline and Director view (overhaul P3). The Timeline lays every shot, voice line, word, sound and title card on one
// ruler beside the video; dragging a cut between two shots of a beat sets their shares of it (a weight per shot, saved
// through 07-edit, then stage 05 times them again: the video's length still comes from the voice). The Director view
// shows what the director imagined for each beat, what the critic said, what is on screen, and re-plans one beat.
import { useEffect, useRef, useState } from "react";
import type { Api, DirectorData, Job, TimelineData } from "../shared/types";

const api = (window as unknown as { api: Api }).api;
const go = (path: string) => { location.hash = "#/" + path; };
const fmt = (s: number) => `${Math.floor(s / 60)}:${(s % 60).toFixed(1).padStart(4, "0")}`;
const MIN_SHOT = 0.6;  // seconds: the shortest a dragged shot may get

export function TimelineView({ job, busy }: { job: Job; busy: boolean }) {
  const [t, setT] = useState<TimelineData | null>(null);
  const [zoom, setZoom] = useState(70);  // pixels per second
  const [time, setTime] = useState(0);
  const [cuts, setCuts] = useState<Record<number, number>>({});  // edited seconds, by shot index
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [working, setWorking] = useState(false);
  const video = useRef<HTMLVideoElement>(null);
  const scroller = useRef<HTMLDivElement>(null);
  const storyKey = JSON.stringify(job.story).length + (job.progress?.updated_at ?? 0);
  const load = () => void api.timeline(job.id).then(setT);
  useEffect(load, [job.id, storyKey]);
  // the playhead follows the video, smoothly while it plays
  useEffect(() => {
    let raf = 0;
    const tick = () => { const v = video.current; if (v) setTime(v.currentTime); raf = requestAnimationFrame(tick); };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [t?.video]);
  // keep the playhead in view while playing
  useEffect(() => {
    const el = scroller.current, v = video.current;
    if (!el || !v || v.paused) return;
    const x = time * zoom + 110;
    if (x < el.scrollLeft + 40 || x > el.scrollLeft + el.clientWidth - 60) el.scrollLeft = x - el.clientWidth / 3;
  }, [time, zoom]);
  if (!t) return null;
  if (!t.ok) return <div className="panel glass muted">{t.error}</div>;

  // the shots as they'd be with the dragged cuts (each beat keeps its length)
  const dur = t.shots.map((s) => cuts[s.index] ?? s.seconds);
  const starts: number[] = [];
  // a beat's first shot starts where timing put it; each next shot in the beat starts where the one before ends
  t.shots.forEach((s, i) => { starts.push(i > 0 && t.shots[i - 1]!.beat === s.beat ? starts[i - 1]! + dur[i - 1]! : s.start); });
  const edited = Object.keys(cuts).length > 0;
  const W = Math.max(400, t.seconds * zoom + 40);
  const seek = (sec: number) => { const s = Math.max(0, Math.min(t.seconds, sec)); setTime(s); if (video.current) video.current.currentTime = s; };
  const onCanvas = (e: React.MouseEvent<HTMLDivElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    seek((e.clientX - r.left) / zoom);
  };
  const drag = (i: number) => (e: React.MouseEvent) => {
    e.stopPropagation(); e.preventDefault();
    const x0 = e.clientX, a = dur[i]!, b = dur[i + 1]!;
    const move = (ev: MouseEvent) => {
      const na = Math.max(MIN_SHOT, Math.min(a + b - MIN_SHOT, a + (ev.clientX - x0) / zoom));
      setCuts((c) => ({ ...c, [i]: na, [i + 1]: a + b - na }));
    };
    const up = () => { window.removeEventListener("mousemove", move); window.removeEventListener("mouseup", up); };
    window.addEventListener("mousemove", move);
    window.addEventListener("mouseup", up);
  };
  const saveCuts = async (reset = false) => {
    if (!job.story) return;
    setWorking(true); setMsg(null);
    const story = structuredClone(job.story) as unknown as { beats: { id: string; shots: Record<string, unknown>[] }[] };
    const beats = new Set(reset ? t.shots.map((s) => s.beat) : Object.keys(cuts).map((i) => t.shots[Number(i)]!.beat));
    for (const s of t.shots) {
      if (!beats.has(s.beat)) continue;
      const sh = story.beats.find((b) => b.id === s.beat)?.shots[s.pos];
      if (!sh) continue;
      if (reset) delete sh.weight;
      else sh.weight = Math.max(0.2, Math.min(5, Math.round(dur[s.index]! * 100) / 100));
    }
    const r = await api.saveStory(job.id, story);
    if (!r.ok) { setWorking(false); setMsg({ ok: false, text: (r.errors ?? ["Not saved"]).join("; ") }); return; }
    const rt = await api.retime(job.id);
    setWorking(false);
    setCuts({});
    setMsg(rt.ok ? { ok: true, text: reset ? "Back to automatic cuts, timed again." : "Saved and timed again. The next storyboard or render uses these cuts." } : { ok: false, text: rt.error ?? "Timing failed" });
    load();
  };
  const now = t.shots.findIndex((s, i) => time >= starts[i]! && time < starts[i]! + dur[i]!);
  const shotNow = now >= 0 ? t.shots[now] : null;
  const word = t.captions.find((c) => time >= c.start && time <= c.end + 0.05);
  const beatNow = t.beats.find((b) => time >= b.start && time < b.end);
  const hue = (beat: string) => (t.beats.findIndex((b) => b.id === beat) * 67) % 360;
  const step = zoom >= 90 ? 1 : zoom >= 45 ? 2 : 5;
  return (
    <>
      <div className="tl-top">
        {t.video ? <video ref={video} className="tl-video" src={api.fileUrl(t.video)} controls playsInline />
          : <div className="tl-video tl-novideo small muted">Make a quick preview to watch along</div>}
        <div className="panel glass tl-info">
          <div className="row"><b className="mono">{fmt(time)}</b><span className="small muted">of {fmt(t.seconds)}</span>
            <span style={{ marginLeft: "auto" }} className="small muted">Zoom</span>
            <input type="range" min={25} max={200} value={zoom} onChange={(e) => setZoom(Number(e.target.value))} /></div>
          {shotNow && <div style={{ marginTop: 8 }}><b>Shot {shotNow.index + 1}</b> · {shotNow.shot.replace(/-/g, " ")}{shotNow.coverage ? " (extra angle)" : ""}
            <div className="small muted">{shotNow.who.length ? shotNow.who.join(", ") : "nobody in it"} · {dur[shotNow.index]!.toFixed(2)} s{shotNow.weight !== null ? " · your cut" : ""}</div></div>}
          {beatNow && <div className="small tl-words">{beatNow.words.split(/\s+/).map((w, i) => <span key={i} className={word && w.replace(/[^\w']/g, "").toLowerCase() === word.w.replace(/[^\w']/g, "").toLowerCase() ? "on" : ""}>{w} </span>)}</div>}
          {t.stale && <div className="small" style={{ color: "var(--warn)", marginTop: 8 }}>The shots changed since they were timed.
            <button className="btn small" style={{ marginLeft: 8 }} disabled={busy || working} onClick={() => void api.retime(job.id).then((r) => { setMsg(r.ok ? { ok: true, text: "Timed again." } : { ok: false, text: r.error ?? "" }); load(); })}>Time them again</button></div>}
          <div className="small muted" style={{ marginTop: 8 }}>Drag the line between two shots of a beat to move the cut. The beat keeps its length: the voice sets it.</div>
          {(edited || msg) && <div className="row" style={{ gap: 8, marginTop: 10, flexWrap: "wrap" }}>
            {edited && <button className="btn primary small" disabled={busy || working} onClick={() => void saveCuts()}>{working ? "Saving…" : "Save the cuts"}</button>}
            {edited && <button className="btn small" disabled={working} onClick={() => setCuts({})}>Undo</button>}
            {msg && <span className="small" style={{ color: msg.ok ? "var(--ok)" : "var(--warn)" }}>{msg.text}</span>}
          </div>}
          {!edited && t.shots.some((s) => s.weight !== null) && <button className="btn small" style={{ marginTop: 10 }} disabled={busy || working} onClick={() => void saveCuts(true)}>Back to automatic cuts</button>}
        </div>
      </div>
      <div className="panel glass tl-panel">
        <div className="tl-labels">
          {["", "Beats", "Shots", "Voice", "Words", "Sounds", "Text"].map((l, i) => <div key={i} className={`tl-label r${i}`}>{l}</div>)}
        </div>
        <div className="tl-scroll" ref={scroller}>
          <div className="tl-canvas" style={{ width: W }} onMouseDown={onCanvas}>
            <div className="tl-row r0">
              {Array.from({ length: Math.floor(t.seconds / step) + 1 }, (_, k) => k * step).map((s) => (
                <div key={s} className="tl-tick" style={{ left: s * zoom }}><span>{s}s</span></div>
              ))}
            </div>
            <div className="tl-row r1">
              {t.beats.map((b) => (
                <div key={b.id} className="tl-beat" style={{ left: b.start * zoom, width: Math.max(2, (b.end - b.start) * zoom - 2), borderColor: `hsl(${hue(b.id)} 70% 60%)` }} title={b.words}>
                  <b>{b.id.toUpperCase()}</b> {b.words}
                </div>
              ))}
            </div>
            <div className="tl-row r2">
              {t.shots.map((s, i) => (
                <div key={s.index} className={`tl-shot ${s.coverage ? "cov" : ""} ${cuts[i] !== undefined ? "edited" : ""} ${i === now ? "now" : ""}`}
                  style={{ left: starts[i]! * zoom, width: Math.max(2, dur[i]! * zoom - 2), borderTopColor: `hsl(${hue(s.beat)} 70% 60%)`,
                    backgroundImage: s.still ? `url("${api.fileUrl(s.still)}")` : undefined }}
                  title={`Shot ${s.index + 1}: ${s.shot}${s.who.length ? " · " + s.who.join(", ") : ""} · ${dur[i]!.toFixed(2)} s`}>
                  <span>{s.index + 1} · {s.shot.replace(/-/g, " ")}</span>
                  {i < t.shots.length - 1 && t.shots[i + 1]!.beat === s.beat && !busy && <div className="tl-cut" onMouseDown={drag(i)} title="Drag to move this cut" />}
                </div>
              ))}
            </div>
            <div className="tl-row r3">
              {t.voice.map((v, i) => {
                const w = Math.max(2, v.duration * zoom);
                const n = v.peaks.length || 1;
                const pts = v.peaks.map((p, k) => `${(k / n) * w},${18 - p * 16}`).join(" ");
                const low = v.peaks.map((p, k) => `${((n - 1 - k) / n) * w},${18 + v.peaks[n - 1 - k]! * 16}`).join(" ");
                return (
                  <div key={i} className={`tl-voice ${v.kind}`} style={{ left: v.start * zoom, width: w }} title={`${v.character} · ${v.duration.toFixed(2)} s`}>
                    <svg width={w} height={36}><polygon points={`${pts} ${low}`} /></svg>
                    <span>{v.character}</span>
                  </div>
                );
              })}
            </div>
            <div className="tl-row r4">
              {t.captions.map((c, i) => <span key={i} className={`tl-word ${word === c ? "on" : ""}`} style={{ left: c.start * zoom, top: i % 2 ? 15 : 2 }}>{c.w}</span>)}
            </div>
            <div className="tl-row r5">
              {t.ambience.map((a, i) => <div key={`a${i}`} className="tl-amb" style={{ left: a.start * zoom, width: Math.max(2, (a.end - a.start) * zoom), top: 24 + (i % 3) * 5 }} title={`${a.name} (ambience)`} />)}
              {t.sounds.map((s, i) => <span key={i} className={`tl-sound ${s.action ? "act" : ""}`} style={{ left: s.start * zoom }} title={s.name}>◆{s.action ? "" : ` ${s.name}`}</span>)}
            </div>
            <div className="tl-row r6">
              {t.cards.map((c, i) => <div key={i} className="tl-card" style={{ left: c.start * zoom, width: Math.max(2, c.seconds * zoom) }}>{c.text}</div>)}
            </div>
            <div className="tl-playhead" style={{ left: time * zoom }} />
          </div>
        </div>
      </div>
    </>
  );
}

// ------------------------------------------------------------------ Director view

export function DirectorView({ job, busy }: { job: Job; busy: boolean }) {
  const [d, setD] = useState<DirectorData | null>(null);
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [err, setErr] = useState<string | null>(null);
  const storyKey = JSON.stringify(job.story).length;
  useEffect(() => void api.director(job.id).then(setD), [job.id, storyKey]);
  if (!d) return null;
  if (!d.ok) return <div className="panel glass muted">story.json could not be read.</div>;
  const replan = async (beat: string) => {
    const r = await api.replanBeat(job.id, beat, (notes[beat] ?? "").trim());
    if (!r.ok) { setErr(r.error ?? "Couldn't start"); return; }
    setNotes({ ...notes, [beat]: "" });
    go(`job/${job.id}/storyboard`);
  };
  const score = (n: number, good: number) => <span className="chip" style={{ color: n >= good ? "var(--ok)" : "var(--warn)" }}>{n}/10</span>;
  return (
    <>
      <div className="panel glass">
        <div className="row"><b>The director's vision</b>{d.era && <span className="chip">{d.era}</span>}
          {d.made_at && <span className="small muted" style={{ marginLeft: "auto" }}>planned {new Date(d.made_at).toLocaleString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" })}</span>}</div>
        <div style={{ marginTop: 6 }}>{d.vision ?? <span className="muted">This plan was made before the director's notes were kept, so what it imagined wasn't saved. Each beat still shows what's on screen; re-planning a beat keeps its notes from then on.</span>}</div>
        {err && <div className="small" style={{ color: "var(--warn)", marginTop: 6 }}>{err}</div>}
      </div>
      {d.beats.map((b) => (
        <div key={b.id} className="panel glass">
          <div className="row" style={{ gap: 8 }}><span className="beat-id">{b.id.toUpperCase()}</span>
            {b.critic && <><span className="small muted">shows the words</span>{score(b.critic.shows_words, 7)}<span className="small muted">cinematic</span>{score(b.critic.cinematic, 6)}</>}</div>
          <div className="dir-words">“{b.words}”</div>
          <div className="dir-grid">
            <div>
              <div className="small muted">The director imagined</div>
              {b.we_see ? <>
                <div style={{ marginTop: 4 }}>{b.we_see}</div>
                {b.camera && <div className="small" style={{ marginTop: 4 }}><b>Camera:</b> {b.camera}</div>}
                {b.people && <div className="small"><b>People:</b> {b.people}</div>}
                {b.atmosphere && <div className="small"><b>Mood:</b> {b.atmosphere}</div>}
                {b.why && <div className="small"><b>Why:</b> {b.why}</div>}
              </> : <div className="small muted" style={{ marginTop: 4 }}>Not saved for this plan.</div>}
              {b.critic?.fix && <div className="small" style={{ marginTop: 6 }}><b>The critic:</b> {b.critic.fix}</div>}
            </div>
            <div>
              <div className="small muted">On screen</div>
              {b.shots.map((s, i) => <div key={i} className="small" style={{ marginTop: 4 }}>{s}</div>)}
              {b.notes.length > 0 && <>
                <div className="small muted" style={{ marginTop: 8 }}>The words-on-screen rules would still change</div>
                {b.notes.map((n, i) => <div key={i} className="small" style={{ color: "var(--warn)" }}>• {n}</div>)}
              </>}
            </div>
          </div>
          <div className="row" style={{ gap: 8, marginTop: 10 }}>
            <input className="field" placeholder="What should this beat show instead? (the director re-plans only this beat)" value={notes[b.id] ?? ""}
              onChange={(e) => setNotes({ ...notes, [b.id]: e.target.value })} />
            <button className="btn" disabled={busy || !(notes[b.id] ?? "").trim()} onClick={() => void replan(b.id)}>Re-plan this beat</button>
          </div>
        </div>
      ))}
    </>
  );
}
