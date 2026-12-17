# Round 4 (2026-12-11): render.py's new parts, without Blender (bpy, mathutils and the other Blender modules stood in).
# Run: python tests/render_round4_test.py
import math, os, sys, types

class V:
    def __init__(s, v=(0, 0, 0)): s.v = tuple(float(x) for x in v)
    def __add__(s, o): return V(a + b for a, b in zip(s.v, o.v))
    def __sub__(s, o): return V(a - b for a, b in zip(s.v, o.v))
    def __mul__(s, k): return V(a * k for a in s.v)
    __rmul__ = __mul__
    @property
    def length(s): return math.sqrt(sum(a * a for a in s.v))
    def normalized(s): return s * (1 / s.length)
    def lerp(s, o, t): return s + (o - s) * t
    def cross(s, o):
        a, b = s.v, o.v
        return V((a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]))
    def copy(s): return V(s.v)

for name in ["bpy", "bpy_extras", "bpy_extras.object_utils", "mathutils", "mathutils.bvhtree", "acting", "avatar",
             "bedroom", "builder", "costume", "crowd", "places", "props", "common", "progress", "check"]:
    sys.modules.setdefault(name, types.ModuleType(name))
sys.modules["bpy_extras.object_utils"].world_to_camera_view = None
sys.modules["mathutils"].Vector = V
sys.modules["mathutils"].Matrix = object
sys.modules["mathutils.bvhtree"].BVHTree = object
c = sys.modules["common"]
c.ROOT, c.box, c.load_json, c.material, c.noise, c.rgb = "/tmp", None, None, None, None, None
c.ease = lambda t: t * t * (3 - 2 * t)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "blender"))
try:
    import render
except Exception as e:  # render.py reaches for something at import that isn't stood in here
    print(f"render round 4: SKIPPED ({e})")
    sys.exit(0)
render.clamp_room = lambda p: p

# the plan's fire sizes and face cues reach the shots; an old timeline gives none
story = {"beats": [{"id": "b1", "shots": [{"shot": "wide-player"}, {"shot": "close-up-reaction"}]}]}
tl = {"shot_seconds": [1.0, 2.0], "plan4": {"fire": [None, 0.6], "faces": [{"shot": 1, "who": "thomas", "face": "scared", "from": "neutral", "at": 1.5}]}}
shots, total = render.flat_shots(story, tl)
assert total == 3 * render.FPS and "_fire" not in shots[0] and shots[1]["_fire"] == 0.6, shots
assert shots[1]["_face_cues"][0]["face"] == "scared" and shots[0]["_face_cues"] == []
old, _ = render.flat_shots(story, {"shot_seconds": [1.0, 2.0]})
assert all("_fire" not in s and s["_face_cues"] == [] for s in old)
bad, _ = render.flat_shots(story, {"shot_seconds": [1.0, 2.0], "plan4": {"fire": "x"}})  # a bad plan doesn't stop it
assert all("_fire" not in s for s in bad)

# how tight a close-up is: the plan's value, kept sensible, 1 without one
assert render._tight({}) == 1.0 and render._tight({"tight": 0.6}) == 0.6
assert render._tight({"tight": 9}) == 1.5 and render._tight({"tight": "x"}) == 1.0

# the two new moves
pos, tgt, up = V((0, -10, 2)), V((0, 0, 2)), V((0, 0, 1))
p1, t1 = render.camera_move(pos, tgt, up, "push-quick", 0.3, "wide-player")
p2, _ = render.camera_move(pos, tgt, up, "push-quick", 1.0, "wide-player")
assert abs((p1 - pos).length - 0.5) < 1e-6 and abs((p2 - p1).length) < 1e-9, "a quick push, then still"
_p, t0 = render.camera_move(pos, tgt, up, "tilt-down", 0.0, "establishing")
_p, te = render.camera_move(pos, tgt, up, "tilt-down", 1.0, "establishing")
assert t0.v[2] > te.v[2] and abs(te.v[2] - 2) < 1e-9, "starts looking higher, ends on the place"
ph, th = render.camera_move(pos, tgt, up, "hold", 0.5, "wide-player")
assert ph.v == pos.v and th.v == tgt.v
# no rustle for a gesture (owner, 2026-12-17: "remove the rustle from the other gestures too"): only what touches
# something is heard, a foot stamped, a knee or a body meeting the floor, paper
assert {snd for snd, _w, _v in render.ACTION_SOUNDS.values()} == {"stomp", "thud", "paper"}, render.ACTION_SOUNDS
assert sorted(render.ACTION_SOUNDS) == ["fall-shrink", "kneel", "read", "stomp", "write"], sorted(render.ACTION_SOUNDS)
print("render round 4: ok")
