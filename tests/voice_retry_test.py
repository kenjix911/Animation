# Round 5 (2026-12-12): the voice site's "429 Rate limit or quota reached". No internet and no voice site: the site is
# stood in. Run: python tests/voice_retry_test.py
import io, os, sys, tempfile, types, urllib.error, wave

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src", "blender"))
try:
    import numpy  # noqa: F401  (Blender's own Python has it)
except ImportError:
    print("voice retry: skipped (numpy isn't in this Python; run it with Blender's Python)")
    sys.exit(0)
import voice

os.environ["CADENCE_API_KEY"] = "test-key"


def wav_bytes(n=2400):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000)
        w.writeframes(b"\x10\x00" * n)
    return buf.getvalue()


class Res:
    def __init__(s, data): s.data = data
    def __enter__(s): return s
    def __exit__(s, *a): return False
    def read(s): return s.data


def busy(retry_after=None):
    h = {"Retry-After": retry_after} if retry_after is not None else {}
    return urllib.error.HTTPError("https://x", 429, "Too Many", h, io.BytesIO(b'{"error":"Rate limit or quota reached"}'))


class Site:
    """Answers 429 the first `busy_for` times, then a WAV."""
    def __init__(s, busy_for, retry_after=None): s.busy_for, s.calls, s.ra = busy_for, 0, retry_after
    def __call__(s, req, timeout=None, context=None):
        s.calls += 1
        if s.calls <= s.busy_for:
            raise busy(s.ra)
        return Res(wav_bytes())


api = {"url": "https://voice.example/tts"}

# 1. a 429 waits (5, 10, 20 s) and tries again, then gets the line
waits = []
site = Site(3)
data = voice.cadence_fetch("Hello there.", "v1", api, "k", urlopen=site, sleep=waits.append, max_wait=300)
assert data[:4] == b"RIFF" and site.calls == 4 and waits == [5, 10, 20], (site.calls, waits)

# 2. the site's own Retry-After is used
waits = []
voice.cadence_fetch("Hello.", "v1", api, "k", urlopen=Site(1, "7"), sleep=waits.append, max_wait=300)
assert waits == [7.0], waits
assert voice.retry_after_seconds("Wed, 21 Oct 2015 07:28:00 GMT", now=0) > 0
assert voice.retry_after_seconds("soon") is None and voice.retry_after_seconds(None) is None

# 3. busy for longer than the waiting allowed: stops with SiteBusy (not after 9 seconds)
waits = []
try:
    voice.cadence_fetch("Hello.", "v1", api, "k", urlopen=Site(99), sleep=waits.append, max_wait=300)
    raise AssertionError("should have stopped")
except voice.SiteBusy as e:
    assert e.code == 429 and sum(waits) <= 300 and sum(waits) >= 200, waits
# a Retry-After of hours stops at once and says so
try:
    voice.cadence_fetch("Hello.", "v1", api, "k", urlopen=Site(99, "7200"), sleep=lambda s: None, max_wait=300)
    raise AssertionError("should have stopped")
except voice.SiteBusy as e:
    msg = voice.busy_message(e, 3, 9)
    assert "about 2 hours" in msg and "3 of 9" in msg and "other 6" in msg and "local voice" in msg, msg

# 4. lines are fetched one at a time, a gap apart, kept, and a rerun asks only for the missing ones
todo = [(None, "narration", "narrator", f"Line number {k}.") for k in range(4)] + [(None, "dialogue", "x", "Hi.")]
out = tempfile.mkdtemp()
asked, sleeps = [], []
t = [0.0]


def fetch_ok(text, vid, a, key, **kw):
    asked.append(text)
    return wav_bytes()


got = voice.cadence_lines(todo, "v1", api, out, fetch=fetch_ok, sleep=lambda s: sleeps.append(s), clock=lambda: t[0])
assert sorted(got) == [0, 1, 2, 3] and len(asked) == 4
assert len(sleeps) == 3 and all(abs(s - voice.MIN_GAP) < 1e-9 for s in sleeps), sleeps  # a gap between requests
assert len(os.listdir(os.path.join(out, "cadence"))) == 4

# the site goes busy on the third line: the first two are kept, and the message says so
out2 = tempfile.mkdtemp()
asked.clear()


def fetch_busy_on_3(text, vid, a, key, **kw):
    if text == "Line number 2.":
        raise voice.SiteBusy(429, "Rate limit or quota reached", 300)
    asked.append(text)
    return wav_bytes()


try:
    voice.cadence_lines(todo, "v1", api, out2, fetch=fetch_busy_on_3, sleep=lambda s: None, clock=lambda: 0.0)
    raise AssertionError("should have stopped")
except voice.SiteStopped as stop:
    assert stop.done == 2 and stop.total == 4, (stop.done, stop.total)
    msg = voice.busy_message(stop.err, stop.done, stop.total)
    assert "2 of 4 narration lines are saved" in msg and "local voice" in msg, msg
assert len(os.listdir(os.path.join(out2, "cadence"))) == 2
# run again: only the two missing lines are asked for
asked.clear()
voice.cadence_lines(todo, "v1", api, out2, fetch=fetch_ok, sleep=lambda s: None, clock=lambda: 0.0)
assert asked == ["Line number 2.", "Line number 3."], asked
# a new voice or new words are asked for again
assert voice.line_key("v1", "a") != voice.line_key("v2", "a") != voice.line_key("v1", "b")

# ---- round 5, part 3: every try refused, the first line included

import builtins, json, time as _time
real_print = print


def capture(fn):
    printed = []
    builtins.print = lambda *a, **k: printed.append(" ".join(str(x) for x in a))
    try:
        fn()
    finally:
        builtins.print = real_print
    return printed


# 5. the limit the 429 itself names: headers and JSON fields, in seconds from now
now = 1_800_000_000.0
assert voice.limit_info({"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": str(now + 3600)}, {}, now) == \
    {"reset_in": 3600.0, "remaining": 0.0}
assert voice.limit_info({"RateLimit-Reset": "90"}, {}, now)["reset_in"] == 90.0
assert voice.limit_info({}, {"error": {"message": "x", "resetAt": "2027-02-01T08:00:00Z"}}, now)["reset_in"] > 0
assert voice.limit_info({}, {"retryAfter": 30000}, now)["reset_in"] == 30.0  # milliseconds
assert voice.limit_info({}, {"retry_after": 12}, now)["reset_in"] == 12.0
assert voice.limit_info({}, {"error": "Rate limit or quota reached"}, now) == {"reset_in": None, "remaining": None}
assert voice.seconds_until((now + 60) * 1000, now) == 60.0


def site_used_up(req, timeout=None, context=None):
    raise urllib.error.HTTPError("https://x", 429, "Too Many", {"X-RateLimit-Remaining": "0", "Server": "edge"},
                                 io.BytesIO(b'{"error":"Rate limit or quota reached for speech synthesis"}'))


# "nothing left" with no reset time stops at once, and the whole answer is in the log once a run
voice._SHOWN.clear()
waits = []
caught = []


def go():
    for _ in range(2):
        try:
            voice.cadence_fetch("Hello.", "v1", api, "k", urlopen=site_used_up, sleep=waits.append, max_wait=300)
        except voice.SiteBusy as e:
            caught.append(e)


printed = capture(go)
assert waits == [] and len(caught) == 2 and caught[0].used_up, (waits, caught)
shown = [p for p in printed if "whole answer" in p]
assert len(shown) == 1 and "speech synthesis" in shown[0] and "X-RateLimit-Remaining: 0" in shown[0] and "Server: edge" in shown[0], printed
assert "nothing is left" in voice.busy_message(caught[0], 0, 9)

# 6. before any line has come back the waiting stops sooner (FIRST_WAIT); after one has, the full MAX_WAIT
asked_wait = []


def fetch_note(text, vid, a, key, max_wait=None):
    asked_wait.append(max_wait)
    return wav_bytes()


voice.cadence_lines(todo, "v1", api, tempfile.mkdtemp(), fetch=fetch_note, sleep=lambda s: None, clock=lambda: 0.0)
assert asked_wait == [voice.FIRST_WAIT] + [voice.MAX_WAIT] * 3, asked_wait
# with no reset time from the site, the first line gives up after 5+10+20+40 = 75 s of waiting
waits = []
try:
    voice.cadence_fetch("Hello.", "v1", api, "k", urlopen=Site(99), sleep=waits.append, max_wait=voice.FIRST_WAIT)
except voice.SiteBusy:
    pass
assert waits == [5, 10, 20, 40], waits

# 7. the whole voice stage: the site refuses, so the video is made in the local voice, and the next run tries again
job = tempfile.mkdtemp()
story_file = os.path.join(job, "story.json")
story = {"characters": [{"id": "bob", "name": "Bob", "look": {"body": "man"}}],
         "beats": [{"id": "b1", "narration": "The fire <gasp> spread.", "dialogue": [{"character": "bob", "line": "Run!"}]},
                   {"id": "b2", "narration": "London burned."}]}
with open(story_file, "w") as fh:
    json.dump(story, fh)
channel = {"voice_engine": "cadence",
           "voice_api": {"url": "https://voice.example/tts", "default_voice": "cad1", "voices": [{"id": "cad1", "label": "Studio Ann"}]},
           "local_voice": {"default_voice": "af_heart", "speed": 1.0, "voices": [{"id": "af_heart", "label": "Heart"}]}}
real = {k: getattr(voice, k) for k in ("load_json", "cadence_lines", "local_ready", "kokoro_tts", "align")}
spoke = []
voice.load_json = lambda p: channel if "channel" in str(p) else real["load_json"](p)
voice.local_ready = lambda: True
voice.kokoro_tts = lambda text, vid, speed=1.0: (spoke.append((vid, text)) or __import__("numpy").full(4800, 0.2, "float32"), 24000)
voice.align = lambda audio, sr, text: [(w, 0.0, 0.1) for w in text.split()]


def refuse(todo, vid, a, out_dir):
    raise voice.SiteStopped(voice.SiteBusy(429, "Rate limit or quota reached", 75), 0, 2)


voice.cadence_lines = refuse
os.environ.pop("VOICE_ENGINE", None)
out3 = os.path.join(job, "voice")
printed = capture(lambda: voice.main(story_file, out3))
vj = json.load(open(os.path.join(out3, "voice.json")))
assert vj["engine"] == "local" and vj["fallback_from"] == "cadence" and vj["narrator_voice"] == "af_heart", vj
assert "Kokoro" in vj["credits"] and "Cadence" not in vj["credits"], vj["credits"]
assert [v for v, _ in spoke].count("af_heart") == 2 and vj["cast"]["bob"] != "af_heart", (spoke, vj["cast"])
assert os.path.getmtime(os.path.join(out3, "voice.json")) < os.path.getmtime(story_file)  # the next run makes it again
assert any("switching to the local voice" in p for p in printed), printed

# switching off (CADENCE_FALLBACK=off), or no local voice installed: stops with the message instead
for setup in (lambda: os.environ.__setitem__("CADENCE_FALLBACK", "off"),
              lambda: (os.environ.pop("CADENCE_FALLBACK", None), setattr(voice, "local_ready", lambda: False))):
    setup()
    story["beats"][0]["dialogue"] = []  # (dialogue needs the local voice anyway)
    with open(story_file, "w") as fh:
        json.dump(story, fh)
    try:
        printed = capture(lambda: voice.main(story_file, os.path.join(job, "voice2")))
        raise AssertionError("should have stopped")
    except SystemExit:
        pass
os.environ.pop("CADENCE_FALLBACK", None)
for k, v in real.items():
    setattr(voice, k, v)
print("voice retry: ok")
