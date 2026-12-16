"""Stage 04: voice. Every narration line is spoken by a local voice (Kokoro-82M through kokoro-onnx, offline and
free: overhaul 2026-12-02), or by the owner's Cadence Studio voice site when Settings chooses it. Word timings for the captions
come from Vosk, a small offline speech recognizer that aligns the known script to the audio
(measured: median 0.02 s from exact timings).

Run with Blender's bundled Python (no bpy needed):
  <blender python> src/blender/voice.py <story.json> <out voice dir>
Engine: VOICE_ENGINE=local|cadence (the app passes the Settings choice; default local).
Local: Setup installs kokoro-onnx into cache/pydeps-voice and the model into cache/kokoro (not in the installer:
its phonemizer and espeak-ng are GPL-3.0, fine to run privately, not to pass on).
Cadence: needs CADENCE_API_KEY (the app keeps it in the Keychain / Credential Manager; never in a file or log).
Writes <out>/<line>.wav and <out>/voice.json.
"""

import difflib
import io
import json
import os
import re
import ssl
import sys
import time
import urllib.error
import urllib.request
import wave

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.append(os.path.join(ROOT, "cache", "pydeps"))  # Vosk lives here (the app's Setup installs it)
VOSK_MODEL = os.path.join(ROOT, "cache", "vosk", "vosk-model-small-en-us-0.15")
KOKORO_DIR = os.path.join(ROOT, "cache", "kokoro")

import numpy as np  # noqa: E402

TRIM_THRESHOLD = 0.012


def fail(msg):
    print(f"VOICE ERROR: {msg}", flush=True)
    sys.exit(2)


def load_json(p):
    with open(p if os.path.isabs(p) else os.path.join(ROOT, p), encoding="utf-8") as fh:
        return json.load(fh)


# ---------------------------------------------------------------- the voice site

def tls():
    """Blender's bundled Python has no certificate store of its own (HTTPS fails without this)."""
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


# How the app asks the voice site (round 5, 2026-12-12). The site answered "429 Rate limit or quota reached" nine times
# and the voice stage gave up: every narration line went at once (four at a time), each tried 3 times within 9 seconds,
# and nothing fetched was kept, so a rerun asked for every line again. Now one line at a time with a gap between
# them, a 429 (or a 5xx, or no connection) waits and tries again for up to MAX_WAIT seconds in all (the site's own
# Retry-After first), and each line is saved as it arrives: a rerun only asks for the lines still missing.
MIN_GAP = float(os.environ.get("CADENCE_MIN_GAP", "1.5"))  # seconds between two requests
MAX_WAIT = float(os.environ.get("CADENCE_MAX_WAIT", "300"))  # seconds of waiting on a busy site before stopping
BACKOFF = (5, 10, 20, 40, 60)  # seconds, then 60 each time after
# Round 5, part 3 (2026-12-12): even after those waits every try got the same 429, the first line included, so the
# refusal isn't about pace. When no line at all has come back this run, stop after about 2 minutes (not 5), and if
# the local voice is installed make the video with it (CADENCE_FALLBACK=off, or "voice_fallback": "off" in
# config/channel.json, stops with the message instead). The site's whole 429 answer goes in the log once, so the
# owner can see what their site (or the speech service behind it) said.
FIRST_WAIT = float(os.environ.get("CADENCE_FIRST_WAIT", "120"))  # seconds of waiting before any line has come back


class SiteBusy(Exception):
    """The voice site kept answering 429 (or wasn't reachable) for longer than MAX_WAIT, or said to come back later
    than that. .waited: seconds spent waiting; .retry_after: what the site last asked for (seconds, or None)."""
    def __init__(self, code, detail, waited, retry_after=None, used_up=False):
        super().__init__(f"{code} {detail}".strip())
        self.code, self.detail, self.waited, self.retry_after = code, detail, waited, retry_after
        self.used_up = used_up  # the answer itself said nothing is left (remaining: 0)


class SiteStopped(Exception):
    """cadence_lines gave up: .err is the SiteBusy, .done of .total narration lines are saved."""
    def __init__(self, err, done, total):
        super().__init__(str(err))
        self.err, self.done, self.total = err, done, total


def retry_after_seconds(value, now=None):
    """The Retry-After header in seconds: a number of seconds, or an HTTP date. None when absent or unreadable."""
    if value is None or str(value).strip() == "":
        return None
    v = str(value).strip()
    try:
        return max(0.0, float(v))
    except ValueError:
        pass
    try:
        from email.utils import parsedate_to_datetime
        when = parsedate_to_datetime(v)
        return max(0.0, when.timestamp() - (time.time() if now is None else now))
    except (TypeError, ValueError, IndexError, OverflowError):
        return None


def next_wait(attempt, retry_after):
    """Seconds to wait before try number attempt+1: the site's Retry-After when it sent one, else the backoff."""
    if retry_after is not None:
        return retry_after
    return BACKOFF[min(attempt, len(BACKOFF) - 1)]


def _answer(e):
    """(the site's own error words, its whole answer as text, the answer as JSON or {}): read once."""
    try:
        raw = e.read().decode("utf-8", "replace")
    except Exception:
        raw = ""
    try:
        body = json.loads(raw)
        body = body if isinstance(body, dict) else {}
    except Exception:
        body = {}
    detail = body.get("error") or body.get("message") or ""
    if isinstance(detail, dict):
        detail = detail.get("message") or json.dumps(detail)[:200]
    return str(detail), raw, body


def _detail(e):
    return _answer(e)[0]


def seconds_until(value, now=None):
    """A reset time in any of the usual shapes (seconds to wait, a Unix time in s or ms, an ISO or HTTP date) as
    seconds from now; None when it isn't one."""
    import email.utils
    from datetime import datetime, timezone
    now = time.time() if now is None else now
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, str):
        v = value.strip()
        try:
            value = float(v)
        except ValueError:
            try:
                when = datetime.fromisoformat(v.replace("Z", "+00:00"))
                if when.tzinfo is None:
                    when = when.replace(tzinfo=timezone.utc)
                return max(0.0, when.timestamp() - now)
            except ValueError:
                return retry_after_seconds(v, now)
    if isinstance(value, (int, float)):
        if value > 1e12:
            return max(0.0, value / 1000 - now)
        if value > 1e9:
            return max(0.0, value - now)
        return max(0.0, float(value))
    return None


LIMIT_HEADERS = ("retry-after", "x-ratelimit-", "ratelimit-", "x-rate-limit-", "x-quota-", "quota-")


def limit_info(headers, body, now=None):
    """What the 429 itself says about the limit: {"reset_in": seconds or None, "remaining": number or None}.
    Looks at Retry-After, the X-RateLimit-* / RateLimit-* / X-Quota-* headers and the usual JSON fields."""
    reset, remaining = [], None
    h = {k.lower(): v for k, v in (headers.items() if headers else [])}
    for k, v in h.items():
        if not k.startswith(LIMIT_HEADERS):
            continue
        if k.endswith("remaining"):
            try:
                remaining = float(v)
            except ValueError:
                pass
        elif k == "retry-after":
            r = retry_after_seconds(v, now)
            if r is not None:
                reset.append(r)
        elif k.endswith("reset") or k.endswith("reset-after") or k.endswith("retry-after"):
            r = seconds_until(v, now)
            if r is not None:
                reset.append(r)

    def walk(d, depth=0):
        nonlocal remaining
        if not isinstance(d, dict) or depth > 3:
            return
        for k, v in d.items():
            key = k.lower().replace("_", "")
            if isinstance(v, dict):
                walk(v, depth + 1)
            elif key in ("retryafter", "retryafterseconds", "resetat", "resetsat", "reset", "resetin", "resettime"):
                if key == "retryafter" and isinstance(v, (int, float)) and v > 1000 and v < 1e9:
                    v = v / 1000  # milliseconds
                r = seconds_until(v, now)
                if r is not None:
                    reset.append(r)
            elif key == "remaining" and isinstance(v, (int, float)) and not isinstance(v, bool):
                remaining = float(v)
    walk(body)
    return {"reset_in": max(reset) if reset else None, "remaining": remaining}


_SHOWN = []  # the site's whole 429 answer goes in the log once a run


def show_answer(code, headers, raw):
    """The site's whole answer, once a run, so the owner can see what their site (or the speech service behind it)
    said: the status, the body and the headers about limits and who answered. Never the API key (it isn't in there)."""
    if _SHOWN:
        return
    _SHOWN.append(code)
    keep = []
    for k, v in (headers.items() if headers else []):
        lk = k.lower()
        if lk.startswith(LIMIT_HEADERS) or lk in ("server", "via", "cf-ray", "x-vercel-id", "x-request-id", "fly-request-id",
                                                    "x-powered-by", "x-cache", "x-amz-cf-id", "date"):
            keep.append(f"{k}: {v}")
    text = " ".join(raw.split())[:400] or "(empty)"
    print(f"VOICE the voice site's whole answer: {code}; body: {text}; headers: {'; '.join(keep) or '(none about limits)'}", flush=True)


def cadence_fetch(text, voice_id, api, key, urlopen=None, sleep=None, max_wait=None):
    """The WAV bytes for one line from the Cadence Studio API (POST {voiceId, text, format: wav}). Waits and tries
    again on 429, 5xx and no connection; raises SiteBusy when the waiting would pass max_wait."""
    urlopen = urlopen or urllib.request.urlopen
    sleep = sleep or time.sleep
    max_wait = MAX_WAIT if max_wait is None else max_wait
    body = json.dumps({"voiceId": voice_id, "text": text, "format": "wav"}).encode()
    waited, attempt = 0.0, 0
    while True:
        req = urllib.request.Request(api["url"], data=body, method="POST", headers={
            "Authorization": f"Bearer {key}", "Content-Type": "application/json"})
        try:
            with urlopen(req, timeout=180, context=tls()) as res:
                return res.read()
        except urllib.error.HTTPError as e:
            detail, raw, answer = _answer(e)
            if e.code in (401, 403):
                fail(f"the voice site rejected the API key ({detail or e.code}). Check it in Settings → Voice, "
                     "and that CADENCE_API_KEY is set in your studio's Settings → Secrets.")
            if e.code == 400:
                fail(f"the voice site refused this line ({detail or 'bad request'}): {text[:80]}")
            if e.code != 429 and e.code < 500:
                fail(f"the voice site answered {e.code} {detail}".strip())
            show_answer(e.code, e.headers, raw)
            info = limit_info(e.headers, answer)
            ra = info["reset_in"]
            if info["remaining"] == 0 and ra is None:
                raise SiteBusy(e.code, detail, waited, None, used_up=True)  # says it's used up, and not when it comes back
            wait = next_wait(attempt, ra)
            if waited + wait > max_wait:
                raise SiteBusy(e.code, detail, waited, ra, used_up=info["remaining"] == 0)
            print(f"VOICE waiting {wait:.0f}s: the voice site answered {e.code}"
                  f"{' (it asked for this wait)' if ra is not None else ''}, trying again", flush=True)
        except (urllib.error.URLError, TimeoutError) as e:
            wait = next_wait(attempt, None)
            if waited + wait > max_wait:
                fail(f"can't reach the voice site at {api['url']} ({getattr(e, 'reason', e)}). Voices need the internet.")
            print(f"VOICE waiting {wait:.0f}s: can't reach the voice site ({getattr(e, 'reason', e)}), trying again", flush=True)
        sleep(wait)
        waited += wait
        attempt += 1


def decode_wav(data):
    """WAV bytes from the site to (mono float audio, sample rate); fails on anything else."""
    try:
        with wave.open(io.BytesIO(data)) as w:
            sr, ch, width = w.getframerate(), w.getnchannels(), w.getsampwidth()
            raw = w.readframes(w.getnframes())
    except (wave.Error, EOFError):
        fail(f"the voice site didn't send a WAV file (got {data[:60]!r})")
    if width != 2:
        fail(f"the voice site sent {8 * width}-bit audio; expected 16-bit WAV")
    audio = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    if ch > 1:
        audio = audio.reshape(-1, ch).mean(axis=1)
    return audio, sr


def cadence_tts(text, voice_id, api):
    """One line from the Cadence Studio API → (audio, sample rate). (Kept for anything else that calls it.)"""
    key = os.environ.get("CADENCE_API_KEY", "").strip()
    if not key:
        fail("no voice API key is saved. In the app: Settings → Voice → paste your Cadence Studio API key.")
    return decode_wav(cadence_fetch(text, voice_id, api, key))


def line_key(voice_id, text):
    """A saved line's file name: the same voice and the same words give the same file."""
    import hashlib
    return hashlib.sha1(f"{voice_id}\n{text}".encode("utf-8")).hexdigest()[:16]


def busy_reason(err):
    """One sentence on what the site said, in plain words."""
    if err.retry_after is not None and err.retry_after > MAX_WAIT:
        hours = err.retry_after / 3600
        when = f"in about {hours:.0f} hours" if hours >= 1.5 else f"in about {max(1, round(err.retry_after / 60))} minutes"
        return f"the voice site answered {err} and says to come back {when}."
    if err.used_up:
        return f"the voice site answered {err} and says nothing is left (remaining: 0), without saying when that resets."
    return f"the voice site answered {err} to every try for about {max(1, round(err.waited / 60))} minutes."


def busy_message(err, done, total):
    """What to tell the owner when the site keeps refusing: which lines are kept, where the refusal comes from,
    and the ways on."""
    left = total - done
    return (f"{busy_reason(err)} {done} of {total} narration lines are saved, so running again only asks for the "
            f"other {left}. The refusal comes from the site, not the app: the app now sends one line at a time. If "
            "your site passes the text on to a speech service, that service's limit or credits is the usual cause; "
            "the site's own server log for these requests shows which. What you can do: run again later; check "
            "the speech service behind the site; or choose the local voice in Settings → Voice (free, on this "
            "computer, but a different voice).")


def cadence_lines(todo, voice_id, api, out_dir, fetch=None, sleep=None, clock=None):
    """{todo index: (audio, sr)} for every narration line, from the saved copies in <out>/cadence where they're
    there, else from the site one at a time, MIN_GAP apart, each saved as soon as it arrives."""
    key = os.environ.get("CADENCE_API_KEY", "").strip()
    if not key:
        fail("no voice API key is saved. In the app: Settings → Voice → paste your Cadence Studio API key.")
    fetch = fetch or cadence_fetch
    sleep = sleep or time.sleep
    clock = clock or time.monotonic
    keep = os.path.join(out_dir, "cadence")
    os.makedirs(keep, exist_ok=True)
    jobs = [(i, t) for i, (_, k, _, t) in enumerate(todo) if k == "narration"]
    out, last, saved, fetched = {}, None, 0, 0
    for n, (i, text) in enumerate(jobs):
        path = os.path.join(keep, line_key(voice_id, text) + ".wav")
        data = None
        if os.path.exists(path) and os.path.getsize(path) > 44:
            with open(path, "rb") as fh:
                data = fh.read()
            saved += 1
        else:
            if last is not None and clock() - last < MIN_GAP:
                sleep(MIN_GAP - (clock() - last))
            try:
                data = fetch(text, voice_id, api, key, max_wait=MAX_WAIT if fetched else FIRST_WAIT)
            except SiteBusy as e:
                raise SiteStopped(e, n, len(jobs))
            last, fetched = clock(), fetched + 1
            out[i] = decode_wav(data)  # (a bad file stops here, before it's kept)
            tmp = path + ".part"
            with open(tmp, "wb") as fh:
                fh.write(data)
            os.replace(tmp, path)
            continue
        out[i] = decode_wav(data)
    if saved:
        print(f"VOICE {saved} of {len(jobs)} narration lines were already saved from the voice site; asked for {len(jobs) - saved}", flush=True)
    return out


# ---------------------------------------------------------------- the local voice (offline)

_kokoro = None


def kokoro_tts(text, voice_id, speed=1.0):
    """One line from Kokoro-82M on this computer: 24 kHz mono float audio."""
    global _kokoro
    if _kokoro is None:
        sys.path.insert(0, os.path.join(ROOT, "cache", "pydeps-voice"))
        try:
            from kokoro_onnx import Kokoro
        except ImportError:
            fail("the local voice isn't installed yet. In the app: Setup → Install (local voice, about 350 MB).")
        model, voices = os.path.join(KOKORO_DIR, "kokoro-v1.0.onnx"), os.path.join(KOKORO_DIR, "voices-v1.0.bin")
        if not (os.path.exists(model) and os.path.exists(voices)):
            fail("the local voice's model files are missing. In the app: Setup → Install (local voice).")
        _kokoro = Kokoro(model, voices)
    lang = "en-gb" if voice_id.startswith("b") else "en-us"  # Kokoro ids: a = American, b = British; f/m = female/male
    audio, sr = _kokoro.create(text, voice=voice_id, speed=speed, lang=lang)
    return np.asarray(audio, dtype=np.float32), sr


# ---------------------------------------------------------------- word timings (offline)

_vosk = None
norm = lambda w: re.sub(r"[^a-z0-9']", "", w.lower().replace("’", "'"))  # noqa: E731


def align(audio, sr, text):
    """When each word of the known script is spoken. Vosk recognises the audio with a grammar made
    only of the script's words; matched words get its times, the rest are spread between neighbours."""
    global _vosk
    try:
        from vosk import KaldiRecognizer, Model, SetLogLevel
    except ImportError:
        fail("caption timing (Vosk) isn't installed on this computer yet. In the app: Setup → Install.")
    if not os.path.isdir(VOSK_MODEL):
        fail("caption timing model is missing. In the app: Setup → Install.")
    if _vosk is None:
        SetLogLevel(-1)
        _vosk = Model(VOSK_MODEL)
    n = int(len(audio) * 16000 / sr)
    pcm = (np.clip(np.interp(np.linspace(0, len(audio) - 1, n), np.arange(len(audio)), audio), -1, 1) * 32767).astype("<i2").tobytes()
    words = text.split()
    vocab = sorted({norm(w) for w in words if norm(w)})
    rec = KaldiRecognizer(_vosk, 16000, json.dumps(vocab + ["[unk]"]))
    rec.SetWords(True)
    got = []
    for i in range(0, len(pcm), 8000):
        if rec.AcceptWaveform(pcm[i:i + 8000]):
            got += json.loads(rec.Result()).get("result", [])
    got += json.loads(rec.FinalResult()).get("result", [])
    a, b = [norm(w) for w in words], [g["word"] for g in got]
    times = [None] * len(words)
    for blk in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for k in range(blk.size):
            times[blk.a + k] = (got[blk.b + k]["start"], got[blk.b + k]["end"])
    total = len(audio) / sr
    i = 0
    while i < len(words):  # unmatched runs (names, numbers): spread by letter count between known neighbours
        if times[i] is not None:
            i += 1
            continue
        j = i
        while j < len(words) and times[j] is None:
            j += 1
        lo = times[i - 1][1] if i > 0 else 0.0
        hi = times[j][0] if j < len(words) else total
        wts = [max(1, len(norm(w))) for w in words[i:j]]
        acc = 0
        for k, wt in zip(range(i, j), wts):
            s = lo + (hi - lo) * acc / sum(wts)
            acc += wt
            times[k] = (s, lo + (hi - lo) * acc / sum(wts))
        i = j
    return [(w, s, e) for w, (s, e) in zip(words, times)]


def trim(audio, sr):
    loud = np.where(np.abs(audio) > TRIM_THRESHOLD)[0]
    if not len(loud):
        return audio
    return audio[max(0, loud[0] - int(0.02 * sr)):min(len(audio), loud[-1] + int(0.06 * sr))]


def write_wav(path, audio, sr):
    pcm = (np.clip(audio, -1, 1) * 32767 * 0.95).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def spoken(text):
    """The words a listener hears: the voice site's sounds (<gasp>, <breath>) taken out, its stressed words (|precise|)
    kept as words (Cadence's own timings count them as spoken; src/lib/story.ts spoken() is the same)."""
    import re
    t = re.sub(r"\|([^|]{1,30})\|", r" \1 ", re.sub(r"<[^<>]{1,30}>", " ", text or ""))
    return re.sub(r"\s+([,.;:!?…])", r"\1", re.sub(r"\s+", " ", t)).strip()


# Voices for the characters themselves (overhaul P2, "talking characters"): Kokoro's English voices by the kind of
# person. Chosen from the character's look, never the narrator's voice, never two characters with the same voice.
CAST = {
    "man": ["am_adam", "am_eric", "am_liam", "bm_daniel", "am_echo", "bm_lewis", "am_michael", "am_puck"],
    "woman": ["af_sarah", "af_nicole", "bf_alice", "af_jessica", "bf_isabella", "af_river", "af_nova", "bf_lily"],
    "old-man": ["bm_george", "bm_lewis", "am_santa", "bm_fable"],
    "old-woman": ["bf_emma", "bf_alice", "af_sarah"],
    "kid": ["af_sky", "am_puck", "af_kore", "af_aoede"],
    "villain": ["am_onyx", "am_fenrir", "bm_daniel", "am_echo"],
}
KOKORO_VOICES = {v for vs in CAST.values() for v in vs} | {"af_heart", "af_bella", "af_alloy", "am_michael", "am_fenrir", "bm_fable", "bm_george", "bf_emma"}


def _kind_of(c):
    look = c.get("look") or {}
    body, face, special = look.get("body", ""), look.get("face_style", ""), look.get("special", "")
    female = body in ("woman", "girl") or face == "woman"
    if body in ("kid", "boy", "girl") or face == "kid":
        return "kid"
    if face in ("villain", "vampire", "zombie", "skeleton") or special in ("vampire", "zombie", "skeleton"):
        return "villain"
    if face == "old":
        return "old-woman" if female else "old-man"
    return "woman" if female else "man"


def cast_voices(story, narrator):
    """{character id: Kokoro voice}: the story's own choice when it names one, else one that fits the look."""
    import zlib
    taken, out = {narrator}, {}
    for c in story.get("characters") or []:
        want = c.get("voice")
        if want in KOKORO_VOICES and want not in taken:
            out[c["id"]] = want
        else:
            pool = CAST[_kind_of(c)]
            start = zlib.crc32(c["id"].encode()) % len(pool)
            free = [pool[(start + k) % len(pool)] for k in range(len(pool)) if pool[(start + k) % len(pool)] not in taken]
            out[c["id"]] = free[0] if free else pool[start]
        taken.add(out[c["id"]])
    return out


def local_ready():
    return os.path.isdir(os.path.join(ROOT, "cache", "pydeps-voice", "kokoro_onnx")) and \
        os.path.exists(os.path.join(KOKORO_DIR, "kokoro-v1.0.onnx"))


def main(story_path, out_dir):
    story = load_json(story_path)
    os.makedirs(out_dir, exist_ok=True)
    channel = load_json("config/channel.json")
    engine = os.environ.get("VOICE_ENGINE") or channel.get("voice_engine", "local")
    api = channel["local_voice"] if engine == "local" else channel["voice_api"]
    voices = {v["id"]: v for v in api["voices"]}
    voice_id = story.get("narrator_voice") if story.get("narrator_voice") in voices else api["default_voice"]
    speed = channel.get("local_voice", {}).get("speed", 1.0)
    names = {c["id"]: c.get("name", c["id"]) for c in story.get("characters") or []}
    # every spoken line in story order: the beat's narration, then what its characters say
    todo = []
    for b in story["beats"]:
        if b.get("narration"):
            todo.append((b, "narration", "narrator", b["narration"]))
        for d in b.get("dialogue") or []:
            if d.get("line") and d.get("character") in names:
                todo.append((b, "dialogue", d["character"], d["line"]))
    if any(k == "dialogue" for _, k, _, _ in todo) and not local_ready():
        fail("characters speak in this video, and their voices come from the local voice. In the app: Setup → Install (local voice).")
    results = [None] * len(todo)
    fell_back = None
    if engine != "local":
        # the narration from the site: one line at a time, kept as it arrives (round 5: all at once hit its 429 limit)
        try:
            for i, got in cadence_lines(todo, voice_id, api, out_dir).items():
                results[i] = got
        except SiteStopped as stop:
            if os.environ.get("CADENCE_FALLBACK", "").lower() == "off" or channel.get("voice_fallback") == "off":
                fail(busy_message(stop.err, stop.done, stop.total))
            if not (local_ready() and channel.get("local_voice")):
                fail(busy_message(stop.err, stop.done, stop.total) + " (The app would have switched to the local "
                     "voice by itself, but it isn't installed: Setup → Install.)")
            fell_back = stop
            # the whole narration in the local voice, so it doesn't change voice partway; the site's lines stay saved
            api = channel["local_voice"]
            voices = {v["id"]: v for v in api["voices"]}
            voice_id = api["default_voice"]
            engine = "local"
            results = [None] * len(todo)
            print(f"VOICE switching to the local voice ({voices[voice_id]['label']}) for this video: "
                  f"{busy_reason(stop.err)} {stop.done} of {stop.total} lines from your site are saved for next time. "
                  "The next run tries your site again (CADENCE_FALLBACK=off stops instead of switching).", flush=True)
    cast = cast_voices(story, voice_id) if any(k == "dialogue" for _, k, _, _ in todo) else {}
    for i, (b, kind, who, text) in enumerate(todo):  # the rest on this computer, one after another (the CPU)
        if results[i] is None:
            results[i] = kokoro_tts(spoken(text), voice_id if kind == "narration" else cast[who], speed)
    lines, count = [], {}
    for (b, kind, who, raw), (audio, sr) in zip(todo, results):
        text = spoken(raw)  # the voice site got the directions (<gasp>, |Emphasis|); captions get the words
        audio = trim(audio, sr)
        words = align(audio, sr, text)
        k = count[b["id"]] = count.get(b["id"], -1) + 1
        lid = f"{b['id']}-{k}"
        write_wav(os.path.join(out_dir, f"{lid}.wav"), audio, sr)
        lines.append({"id": lid, "beat": b["id"], "kind": kind, "character": who, "text": text,
                      "file": f"{lid}.wav", "duration": round(len(audio) / sr, 3),
                      "words": [{"w": w, "start": round(a, 3), "end": round(e, 3)} for w, a, e in words]})
        print(f"VOICE {lid} {kind} {who} {voice_id if kind == 'narration' else cast[who]} {len(audio) / sr:.2f}s {len(words)} words", flush=True)
    voice_json = os.path.join(out_dir, "voice.json")
    with open(voice_json, "w", encoding="utf-8") as fh:
        json.dump({"lines": lines, "narrator_voice": voice_id, "engine": engine, "cast": cast,
                   **({"fallback_from": "cadence", "fallback_reason": busy_reason(fell_back.err)} if fell_back else {}),
                   "credits": f"Voice: {'Kokoro-82M (Apache-2.0), on this computer' if engine == 'local' else 'Cadence Studio'} ({voices[voice_id]['label']})"
                              + (" · character voices: Kokoro-82M" if cast and engine != "local" else "")},
                  fh, indent=1)
    if fell_back:
        mark_stale(voice_json, story_path)


def mark_stale(voice_json, story_path):
    """After a switch to the local voice: make voice.json older than story.json, so the app's next run makes the
    voice again and tries the site first (the app reruns the voice when voice.json isn't newer than story.json)."""
    story_file = story_path if os.path.isabs(story_path) else os.path.join(ROOT, story_path)
    when = os.path.getmtime(story_file) - 2
    os.utime(voice_json, (when, when))


def preview(voice_id, out_path):
    """A sample of a local voice for Settings: <python> voice.py --preview <voice id> <out.wav>."""
    audio, sr = kokoro_tts("The fire started in a bakery on Pudding Lane. By morning, half of London was in flames.", voice_id,
                           load_json("config/channel.json").get("local_voice", {}).get("speed", 1.0))
    write_wav(out_path, trim(audio, sr), sr)
    print(f"VOICE preview {voice_id}: {out_path}", flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "--preview":
        preview(sys.argv[2], sys.argv[3])
    else:
        main(sys.argv[1], sys.argv[2])
