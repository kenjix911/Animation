# Round 4 (2026-12-11): compose.py's new layers and the effect pictures, without Blender. The last part runs
# compose.py's round-4 code against a stand-in for Blender's sequencer, to catch mistakes in it (not how it looks).
# Run: python3 tests/plan4_helpers_test.py
import json, os, struct, sys, tempfile, types, zlib
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src", "blender"))
import plan4_helpers as P4
import fx_sprites

FPS = 30
# no plan: the old captions, nothing new
assert P4.load_plan4({}, "") is None and P4.caption_style(None) == "channel"
assert P4.caption_style({"captions": {"style": "none"}}) == "none" and P4.caption_style({"captions": {}}) == "single-word"
tmp = tempfile.mkdtemp()
os.makedirs(os.path.join(tmp, "frames"))
with open(os.path.join(tmp, "plan4.json"), "w") as fh:
    json.dump({"version": 4, "captions": {"style": "single-word"}}, fh)
assert P4.load_plan4({}, os.path.join(tmp, "frames"))["version"] == 4, "found beside the frames folder"
assert P4.load_plan4({"plan4": {"version": 9}}, os.path.join(tmp, "frames"))["version"] == 9, "the props come first"

# one word at a time, as said: no capitals added, no punctuation, never two at once
words = [{"w": "In", "start": 0.0, "end": 0.2}, {"w": "1666,", "start": 0.2, "end": 0.7}, {"w": "—", "start": 0.7, "end": 0.75},
         {"w": "London", "start": 0.8, "end": 1.2}, {"w": "burned.", "start": 1.2, "end": 1.8}]
sp = P4.single_word_spans(words, FPS)
assert [t for t, _a, _b in sp] == ["In", "1666", "London", "burned"], sp
assert all(sp[k][2] <= sp[k + 1][1] for k in range(len(sp) - 1)), "never two words at once"
assert P4.word_size("a") == 120 and P4.word_size("extraordinarily") < 120 and P4.word_size("x" * 40) == 60

# the premise in two rows of about equal length
rows = P4.premise_rows("When your little brother finds the last cookie")
assert len(rows) == 2 and abs(len(rows[0]) - len(rows[1])) <= 8, rows
assert P4.premise_rows("Bedtime") == ["Bedtime"]
assert 44 <= P4.premise_size(rows) <= 84

# counters count up, then hold the number said; other labels show once
lab = {"kind": "counter", "text": "13,200 HOUSES", "start": 2.0, "end": 3.6, "color": "#FF3B30", "count_to": 13200}
steps = P4.count_up(lab, FPS)
assert steps[-1][0] == "13,200 HOUSES" and steps[-1][2] == int(round(3.6 * FPS)) + 1
nums = [int(t.split(" ")[0].replace(",", "")) for t, _a, _b in steps]
assert nums == sorted(nums) and nums[0] < 13200 and all(t.endswith(" HOUSES") for t, _a, _b in steps)
assert all(steps[k][2] == steps[k + 1][1] for k in range(len(steps) - 1)), "one value at a time"
assert P4.count_up({"text": "THOUSANDS OF HOMES", "start": 1, "end": 2}, FPS) == [("THOUSANDS OF HOMES", 31, 61)]
assert P4.hex_rgba("#FF3B30")[0] == 1.0 and P4.hex_rgba("bad") == (1.0, 1.0, 1.0, 1.0)

# the grade changes only where it really changes; an ungraded look is left alone
g = [{"mult": [1, 1, 1], "sat": 1, "lift": 0}, {"mult": [1.1, 0.97, 0.86], "sat": 1.1, "lift": 0}, {"mult": [1.1, 0.97, 0.86], "sat": 1.1, "lift": 0}]
runs = P4.grade_runs(g, [0, 1, 2.5], [1, 1.5, 1], FPS)
assert runs == [(31, 106, (1.1, 0.97, 0.86), 1.1, 0)], runs

# music: quiet setup, rising, a dip and a hit at the turn, 9 dB down under the voice, faded at the very end
music = {"duck": 0.355, "points": [{"t": 0, "level": 0.14}, {"t": 5, "level": 0.14}, {"t": 15, "level": 0.26}, {"t": 15.4, "level": 0.05}, {"t": 15.75, "level": 0.28}, {"t": 30, "level": 0.22}]}
assert abs(P4.music_level(2, music, [], 30) - 0.14) < 1e-9
assert abs(P4.music_level(10, music, [], 30) - 0.20) < 1e-9, "rising from the stakes"
assert P4.music_level(15.4, music, [], 30) < 0.06 and P4.music_level(15.75, music, [], 30) > 0.27, "the dip and the hit"
assert abs(P4.music_level(2, music, [(1, 3)], 30) - 0.14 * 0.355) < 1e-9, "under the voice"
assert P4.music_level(30, music, [], 30) == 0

# sounds: only files that are there
sfx_dir = os.path.join(tmp, "sfx"); os.makedirs(sfx_dir)
open(os.path.join(sfx_dir, "whoosh.wav"), "wb").close()
assert P4.sfx_paths([{"name": "whoosh", "start": 1, "volume": 0.6}, {"name": "cheer", "start": 9}], sfx_dir) == [(os.path.join(sfx_dir, "whoosh.wav"), 1.0, 0.6)]

# effects: inside the video, opacity by strength
ek = P4.effect_keys({"name": "red-vignette", "start": 1, "end": 3, "strength": 0.4}, FPS, 300)
assert ek[0] == 31 and ek[1] == 91 and max(a for _f, a in ek[2]) == 0.4
assert P4.effect_keys({"name": "puff", "start": 20, "end": 21}, FPS, 300) is None, "after the end"
assert P4.effect_keys({"name": "unknown", "start": 1, "end": 2}, FPS, 300) is None
assert P4.flash_keys({"start": 4.96, "end": 5.12}, FPS, 300)[2][1][1] == 0.85
assert P4.dissolve_keys({"start": 4.8, "end": 5.2}, FPS, 300) == (151, 12, 149)

# the effect pictures are real PNGs with an alpha channel
paths = fx_sprites.make_sprites(os.path.join(tmp, "fx"))
for name, path in paths.items():
    data = open(path, "rb").read()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", name
    w, h, depth, ctype = struct.unpack(">IIBB", data[16:26])
    assert depth == 8 and ctype == 6, name
    raw = zlib.decompress(data[data.index(b"IDAT") + 4:data.index(b"IEND") - 8])
    alphas = raw[4::4]
    assert len(raw) == h * (1 + 4 * w) and max(alphas) > 100, name

# compose.py's round 4 code against a stand-in sequencer
class Obj:
    def __init__(self, **kw):
        self.__dict__.update(kw)
        self.keys = []
    def keyframe_insert(self, attr, frame=None):
        self.keys.append((attr, frame, getattr(self, attr, None)))
class Strip(Obj):
    def __init__(self, name, **kw):
        super().__init__(name=name, **kw)
        self.transform = Obj(scale_x=1, scale_y=1, offset_x=0, offset_y=0)
        self.modifiers = types.SimpleNamespace(new=lambda n, type: Obj(color_balance=Obj(gain=(1, 1, 1), lift=(1, 1, 1))))
        self.id_data = types.SimpleNamespace(animation_data=None)
class Strips(dict):
    def new_effect(self, name, type, channel, frame_start, length):
        assert length > 0, name
        self[name] = Strip(name, type=type, channel=channel, frame_start=frame_start, length=length); return self[name]
    def new_image(self, name, path, channel, frame_start, fit_method=None):
        assert os.path.isfile(path), path
        self[name] = Strip(name, type="IMAGE", channel=channel, frame_start=frame_start); return self[name]
sys.modules["bpy"] = types.ModuleType("bpy")
import compose
strips = Strips()
fdir = os.path.join(tmp, "frames")
files = [f"{i:04d}.png" for i in range(300)]
for f in files[:200]:
    open(os.path.join(fdir, f), "wb").close()
strips["frames"] = Strip("frames", type="IMAGE")
made = []
def text_strip(name, text, f0, length, size, color, y, channel):
    assert length > 0 and 0 < y < 1, (name, length, y)
    made.append((name, text, channel)); return Strip(name)
p4 = {"captions": {"style": "single-word"}, "premise": {"text": "When your brother finds the last cookie", "y": 0.8},
      "labels": [lab], "grade": g, "shot_starts": [0, 1, 2.5], "shot_seconds": [1, 1.5, 1],
      "effects": [{"name": "puff", "shot": 1, "start": 1.05, "end": 1.55}, {"name": "ember-drift", "shot": 1, "start": 1, "end": 2.5},
                  {"name": "white-flash", "shot": 2, "start": 2.46, "end": 2.62}, {"name": "cross-dissolve", "shot": 2, "start": 2.3, "end": 2.7}]}
compose.round4_picture(p4, {}, strips, 300, FPS, fdir, files, None, False, words, "single-word", text_strip)
names = set(strips)
assert {"fx_0_puff", "fx_1_ember-drift", "fx_2_flash", "fx_3_dissolve"} <= names, names
assert [t for n, t, _c in made if n.startswith("w")] == ["In", "1666", "London", "burned"]
assert any(n.startswith("premise") for n, _t, _c in made) and any("label" in n for n, _t, _c in made)
assert all(c >= 58 for _n, _t, c in made), "above the effects"
assert strips["fx_1_ember-drift"].transform.keys, "embers drift"
print("plan4 helpers: ok")
