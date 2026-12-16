# Round 5 (2026-12-12): the fixes for the 22 picture-check errors, without Blender (bpy, mathutils and the other
# Blender modules stood in). Run: python tests/round5_test.py
import math, os, sys, types
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "src", "blender")


class V:
    def __init__(s, v=(0, 0, 0)): s.v = tuple(float(x) for x in v)
    def __add__(s, o): return V(a + b for a, b in zip(s.v, o.v))
    def __sub__(s, o): return V(a - b for a, b in zip(s.v, o.v))
    def __mul__(s, k): return V(a * k for a in s.v)
    __rmul__ = __mul__
    def __truediv__(s, k): return V(a / k for a in s.v)
    def __neg__(s): return V(-a for a in s.v)
    def __getitem__(s, i): return s.v[i]
    x = property(lambda s: s.v[0]); y = property(lambda s: s.v[1]); z = property(lambda s: s.v[2])
    @property
    def length(s): return math.sqrt(sum(a * a for a in s.v))
    def normalized(s): return s * (1 / s.length)
    def dot(s, o): return sum(a * b for a, b in zip(s.v, o.v))
    def cross(s, o):
        a, b = s.v, o.v
        return V((a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]))
    def lerp(s, o, t): return s + (o - s) * t
    def normalize(s): s.v = s.normalized().v
    def copy(s): return V(s.v)


for name in ["bpy", "bmesh", "bpy_extras", "bpy_extras.object_utils", "mathutils", "mathutils.bvhtree", "atmos", "kit",
             "acting", "avatar", "bedroom", "builder", "costume", "crowd", "places", "common", "progress"]:
    sys.modules.setdefault(name, types.ModuleType(name))
sys.modules["bpy_extras.object_utils"].world_to_camera_view = None
sys.modules["mathutils"].Vector = V
sys.modules["mathutils"].Matrix = object
sys.modules["mathutils.bvhtree"].BVHTree = object
c = sys.modules["common"]
c.ROOT, c.box, c.load_json, c.material, c.noise, c.rgb = "/tmp", None, None, None, None, None
c.ease = lambda t: t * t * (3 - 2 * t)
sys.path.insert(0, SRC)

# ---- 1. the lantern hand: the arm is found by its hand group, not its name -----------------------------------------
import props


class Groups:
    def __init__(s, names): s.names = set(names)
    def get(s, n): return n if n in s.names else None


class Ob:
    def __init__(s, name, groups=(), type="MESH"):
        s.name, s.type, s.vertex_groups = name, type, Groups(groups)


class Arm:
    def __init__(s, kids): s.children = kids


# the girl body: its "Right Arm" object holds the left hand's groups and the other way round
girl = Arm([Ob("clara_Torso", ["Uppertorso"]), Ob("clara_Right Arm", ["Upperarm.L", "Hand.L"]),
            Ob("clara_Left Arm", ["Upperarm.R", "Hand.R"]), Ob("clara_Head")])
assert props._arm_mesh(girl, "R").name == "clara_Left Arm", props._arm_mesh(girl, "R").name
assert props._arm_mesh(girl, "L").name == "clara_Right Arm"
# the other bodies are named the same way as their groups: nothing changes for them
boy = Arm([Ob("sam_Right Arm", ["Hand.R"]), Ob("sam_Left Arm", ["Hand.L"])])
assert props._arm_mesh(boy, "R").name == "sam_Right Arm" and props._arm_mesh(boy, "L").name == "sam_Left Arm"
# a blocky body with no hand groups: by name, as before
blocky = Arm([Ob("bob_Right Arm"), Ob("bob_Left Arm")])
assert props._arm_mesh(blocky, "R").name == "bob_Right Arm"
assert props._arm_mesh(Arm([Ob("x_Torso")]), "R") is None
print("lantern hand: ok")

# ---- 2. crates beside a street tree: depth is measured only into closed meshes -------------------------------------
sys.modules["bpy_extras.object_utils"].world_to_camera_view = None
import check

cube_v = [V(p) for p in ((0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1))]
cube_f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
crate = (cube_v, cube_f)
assert check._closed(crate)
assert not check._closed((cube_v, cube_f[:5])), "a box with a face missing is open"
leaves = ([V((0, 0, 3)), V((1, 0, 3)), V((1, 1, 3)), V((0, 1, 3))], [(0, 1, 2, 3)])  # one leaf card
assert not check._closed(leaves)


class FakeBVH:
    def __init__(s, pairs=()): s.pairs = list(pairs)
    def overlap(s, o): return s.pairs


calls = []
box = (V((0, 0, 0)), V((1, 1, 1)))
with mock.patch.object(check, "_depth", lambda geo, bvh, polys: calls.append(geo) or 7.7), \
        mock.patch.object(check, "_inside", lambda bvh, p: True):
    # the crate (closed) under the tree's open canopy, no crossing surfaces: the crate is not "inside" the tree
    calls.clear()
    d = check.penetration((FakeBVH(), box, crate), (FakeBVH(), box, leaves))
    assert d == 7.7 and calls == [leaves], "only the canopy-inside-the-crate direction is measured"
    # crossing surfaces: the crate's points are not measured against the open canopy
    calls.clear()
    check.penetration((FakeBVH([(0, 0)]), box, crate), (FakeBVH([(0, 0)]), box, leaves))
    assert calls == [leaves], calls
    # two closed boxes: both ways, as before
    calls.clear()
    check.penetration((FakeBVH([(0, 0)]), box, crate), (FakeBVH([(0, 0)]), box, (list(cube_v), list(cube_f))))
    assert len(calls) == 2
    # two open meshes: both ways, as before (nothing better to go on)
    calls.clear()
    check.penetration((FakeBVH([(0, 0)]), box, leaves), (FakeBVH([(0, 0)]), box, ([V((0, 0, 3))] * 4, [(0, 1, 2, 3)])))
    assert len(calls) == 2
print("crates by the tree: ok")

# ---- 3. a stall's underside on the street: the ground is seen from above -----------------------------------------
UP, DOWN = V((0, 0, 1)), V((0, 0, -1))


class Near:
    """A flat ground at z = 0 whose own ray count is broken (it says every point is inside)."""
    def __init__(s, n): s.n = n
    def find_nearest(s, p, dist=None):
        if abs(p.z) > 0.002:
            return None, None, None, None
        return V((p.x, p.y, 0.0)), s.n, 0, abs(p.z)


plank_bottom = ([V((0, 0, 0)), V((0, 1, 0)), V((1, 1, 0)), V((1, 0, 0))], [(0, 1, 2, 3)])  # wound to face down
decal_top = ([V((0, 0, 0)), V((1, 0, 0)), V((1, 1, 0)), V((0, 1, 0))], [(0, 1, 2, 3)])  # faces up
gbox = (V((-5, -5, -1)), V((5, 5, 0)))
ground = Near(UP)
own = object()  # the plank's own (correct) ray index


def inside(bvh, p):
    return bvh is ground or (bvh is own and p.z > 0)  # below the plank is outside it; the ground's count is broken


with mock.patch.object(check, "_inside", inside):
    pb = (own, (V((0, 0, 0)), V((1, 1, 0.03))), plank_bottom)
    assert check.flicker(pb, (ground, gbox, None)) is not None, "without the rule the broken count reads as shimmer"
    assert check.flicker(pb, (ground, gbox, None), ground="b") is None, "an underside resting on the ground is hidden"

    def inside2(bvh, p):
        return bvh is ground or (bvh is own and p.z < 0)
    with mock.patch.object(check, "_inside", inside2):
        pd = (own, (V((0, 0, 0)), V((1, 1, 0.0))), decal_top)
        assert check.flicker(pd, (ground, gbox, None), ground="b") is not None, "a sheet lying face up on the ground still shimmers"
print("stall on the street: ok")

# ---- 4. the stall's front now starts at its foot, like its posts --------------------------------------------------
a = sys.modules.setdefault("arch", types.ModuleType("arch"))
a.M, a.box, a.lathe, a.mat = 1.0, None, None, None
import street_props
made = {}
street_props.box = lambda name, col, loc, size, m, **k: made.setdefault(name, (loc, size))
street_props._add = lambda p, ob: None
street_props.mat = lambda *a, **k: None
street_props._awning_mat = lambda *a, **k: None
street_props.bmesh = mock.MagicMock()
street_props.arch = mock.MagicMock()
p = mock.MagicMock()
p.name = "stall"
street_props.market_stall(p, 1.0, None, None, None)
(cz, h) = made["stall_front"][0][2], made["stall_front"][1][2]
assert abs(cz - h / 2) < 1e-9, "the front's bottom is at the stall's foot (0)"
assert abs((cz + h / 2) - (0.9 - 0.025)) < 1e-9, "its top still meets the counter"
print("stall front: ok")

# ---- 5. two characters moved apart -------------------------------------------------------------------------------
import spacing
d = spacing.apart_dir((0, 0), (3, 4))
assert abs(d[0] - 0.6) < 1e-9 and abs(d[1] - 0.8) < 1e-9
d = spacing.apart_dir((1, 1), (1, 1), facing_a=0.0)
assert d == (1.0, 0.0), "on the same spot: A's right"
# a sword of A's reaching 0.5 past the front of B's shield, along x
assert abs(spacing.overlap_depth((1, 0), [(2.0, 0), (2.5, 0)], [(2.0, 0), (3.0, 0)]) - (0.5 + spacing.MARGIN)) < 1e-9
assert spacing.overlap_depth((1, 0), [], [(1, 0)]) == 0.0
assert spacing.split(1.0, True, True) == (0.5, 0.5)
assert spacing.split(1.0, False, True) == (0.0, 1.0), "the seated one stays put"
assert spacing.split(1.0, False, False) == (0.0, 0.0)
assert spacing.clamp_room(100, -100, (0, 0, 10, -5), 2) == (8, -3)
t = spacing.add_shift((0, 0), (1, 0), 100)
assert abs(t[0] - spacing.MOST) < 1e-9, "never more than MOST in one shot"

import render


class P:
    def __init__(s, x, y): s.x, s.y = x, y


class KP:
    def __init__(s, f, v): s.co, s.handle_left, s.handle_right = P(f, v), P(f - 0.3, v), P(f + 0.3, v)


class FC:
    def __init__(s, path, i, keys): s.data_path, s.array_index, s.keyframe_points = path, i, keys
    def update(s): pass


xs = [KP(f, 0.0) for f in range(0, 30)]
ys = [KP(f, 0.0) for f in range(0, 30)]
act = types.SimpleNamespace(fcurves=[FC("location", 0, xs), FC("location", 1, ys), FC("location", 2, [KP(0, 1.0)])])
arm = types.SimpleNamespace(animation_data=types.SimpleNamespace(action=act), scale=P(1.0, 1.0))
render._shift_keys(arm, 10, 10, (1.5, -0.5), (0.0, 0.0, 50.0, -50.0))
assert all(k.co.y == 0.0 for k in xs[:10] + xs[20:]), "keys outside the shot don't move"
assert all(k.co.y == 1.5 and k.handle_left.y == 1.5 for k in xs[10:20])
assert all(k.co.y == -0.5 for k in ys[10:20])
render._shift_keys(arm, 10, 10, (100.0, 0.0), (0.0, 0.0, 50.0, -50.0))
assert all(abs(k.co.y - (50 - 1.9)) < 1e-9 for k in xs[10:20]), "kept inside the room"
print("characters apart: ok")

# ---- 6. the camera finds a spot where the face shows ---------------------------------------------------------------
counts = {"a": 2, "b": 3, "c": 5, "d": 6}
with mock.patch.object(render, "_face_seen", lambda pos, *a: counts[pos]):
    assert render._clearest(["a", "b", "c", "d"], None, None, None, None) == "c", "the first that sees enough"
    assert render._clearest(["a", "b"], None, None, None, None) == "b", "else the one that sees most"
    assert render._clearest(["d", "a"], None, None, None, None) == "d", "the planned spot when it's clear"
print("face in view: ok")

# ---- 7. World.use_nodes: not set on Blender 5 when the tree is there -----------------------------------------------
sys.modules["bpy"].app = types.SimpleNamespace(version=(5, 2, 3))
w = types.SimpleNamespace(node_tree=object())
render._nodes_on(w)
assert not hasattr(w, "use_nodes"), "Blender 5 with a tree: left alone (no warning)"
w2 = types.SimpleNamespace(node_tree=None)
render._nodes_on(w2)
assert w2.use_nodes is True
sys.modules["bpy"].app = types.SimpleNamespace(version=(4, 2, 0))
w3 = types.SimpleNamespace(node_tree=object())
render._nodes_on(w3)
assert w3.use_nodes is True, "older Blender still turns it on"
print("world nodes: ok")
print("round 5: all ok")
