# "I checked the deadbolt three times" (PR 2, 2026-12-15), in real Blender: a slide bolt and a figure built from cubes,
# a bolt-check keyed by motion.key_all and read back frame by frame. Checked as many times as the words say (shot.checks,
# set by show-words): "three times" is pulled back and driven home three times, held still after each, ending shut;
# the figure's own hand keeps hold of the grip through all of them; a light is on the bolt in its shot only. "Twice" is
# two; no count is once; a bolt left open by an earlier shot is slid shut first, then checked; more checks than a short
# shot fits shows as many as fit and says so. Run: blender --background --python-exit-code 1 --python tests/bolt_check_test.py
import os
import sys
from types import SimpleNamespace

import bmesh
import bpy

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "blender"))
import motion  # noqa: E402

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
sc = bpy.context.scene
col = sc.collection


def cube(name, at, size, parent=None):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    ob.location = at
    if parent is not None:
        ob.parent = parent
    return ob


bolt = bpy.data.objects.new("deadbolt", None)
col.objects.link(bolt)
bolt.location = (-3.0, -10, 0)
cube("deadbolt_p0", (0, 0, 3.9), (0.9, 0.12, 0.5), bolt)
bar = cube("deadbolt_p1", (0.2, 0.1, 3.9), (1.3, 0.16, 0.16), bolt)
bar["slides"] = True
grip = cube("deadbolt_p3", (-0.1, 0.24, 3.9), (0.12, 0.3, 0.12), bolt)
grip["slides"] = True
place = SimpleNamespace(id="room", things={"deadbolt": bolt}, ROOM={"wall_h": 12.0}, lights=[], DOORS=[], BEDS=[])

arm = bpy.data.objects.new("figure_rig", bpy.data.armatures.new("figure_rig"))
col.objects.link(arm)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode="EDIT")
for name, head, tail in (("Upperarm.R", (1.0, 0, 5.2), (1.0, 0, 3.8)), ("Hand.R", (1.0, 0, 3.0), (1.0, 0, 2.6))):
    eb = arm.data.edit_bones.new(name)
    eb.head, eb.tail = head, tail
bpy.ops.object.mode_set(mode="OBJECT")
cube("figure_body", (0, 0, 3), (1.5, 0.8, 6), arm)
cube("figure_Right Arm", (1.0, 0, 3.9), (0.5, 0.5, 2.6), arm)
av = SimpleNamespace(id="figure", arm=arm, spec={"scale": 1.0})
bpy.context.view_layer.update()

F0, N = 20, 32  # 1.33 s, the bolt shot of the fixture ("three times before")
home = 0.2
travel = motion.BOLT_TRAVEL * bar.dimensions.x


def at(f):
    sc.frame_set(f)
    bpy.context.view_layer.update()


def opened(f):
    at(f)
    return (home - bar.location.x) / travel  # 0 shut, 1 all the way open


def backs(series):
    """Times it is pulled back from shut, most of the way (it shows)."""
    out, shut = 0, series[0] < 0.02
    for v in series:
        if shut and v > 0.5:
            out, shut = out + 1, False
        elif v < 0.02:
            shut = True
    return out


def stills(series):
    """Runs of frames held shut (a moment's stillness after each time it is driven home)."""
    runs, k = [], 0
    for v in series:
        if v < 0.02:
            k += 1
        elif k:
            runs.append(k)
            k = 0
    return runs + [k] if k else runs


def reset():
    for o in (bar, grip):
        o.animation_data_clear()
        o.location.x = home if o is bar else -0.1


def run(moves):
    """moves: [(f0, n, move, checks)]; returns the log."""
    reset()
    shots_ = []
    for i, (f0, n, move, checks) in enumerate(moves):
        sh = {"index": i, "f0": f0, "n": n, "shot": "detail", "subject": "deadbolt", "in_frame": [], "object_moves": {"deadbolt": move}}
        if checks is not None:
            sh["checks"] = checks
        shots_.append(sh)
    return motion.key_all(shots_, {x["index"]: place for x in shots_}, {}, 24, lambda a: 6.0)


# ---- the fixture: "I checked the deadbolt three times", the figure's own hand on the grip
shots = [
    {"index": 0, "f0": 1, "n": 19, "shot": "establishing", "in_frame": []},
    {"index": 1, "f0": F0, "n": N, "shot": "detail", "subject": "deadbolt", "in_frame": [], "object_moves": {"deadbolt": "bolt-check"},
     "hand": "figure", "checks": 3},
    {"index": 2, "f0": F0 + N, "n": 24, "shot": "establishing", "in_frame": []},
]
log = motion.key_all(shots, {s["index"]: place for s in shots}, {"figure": av}, 24, lambda a: 6.0)
assert any("checked 3 times" in line and "hand slides it" in line and "slid shut" not in line for line in log), log
series = [opened(f) for f in range(F0, F0 + N)]
assert series[0] < 0.02, f"shut when the shot starts (it was locked before; the words say checked): {series[0]:.2f}"
assert abs(opened(F0 + N - 1)) < 1e-3 and abs(opened(F0 + N + 10)) < 1e-3, "shut at the end, and stays shut"
assert backs(series) == 3, f"pulled back three times: {[round(v, 2) for v in series]}"
assert max(series) <= motion.CHECK_BACK + 1e-3, "pulled most of the way back, never off its plate"
runs = stills(series)
assert len([r for r in runs[1:] if r >= 2]) == 3, f"held still after each of the three: {runs}"

# the hand: not before the shot, comes in from out of the picture, on the grip through all three, gone after
hand = bpy.data.objects["figure_reach_arm"]
at(F0 - 1)
assert hand.hide_render
at(F0)
assert not hand.hide_render
far = (hand.matrix_world.translation - grip.matrix_world.translation).length
assert far > 1.0, f"comes in from out of the picture: {far:.2f}"
first = None
for f in range(F0, F0 + N):
    at(f)
    d = (hand.matrix_world.translation - grip.matrix_world.translation).length
    if d < 0.3 and first is None:
        first = f
    if first is not None:
        assert d < 0.3, f"keeps hold of the grip through the checks: frame {f}, {d:.2f}"
assert first is not None and first - F0 >= 4, f"the reach takes a moment (not one frame): frame {first}"
assert first - F0 <= 6, f"on the grip before the first check (frame {first - F0})"
at(F0 + N)
assert hand.hide_render, "gone after its shot"

# a light on the bolt in its shot only
lamp = bpy.data.objects["deadbolt_light"]
at(F0 + 5)
assert lamp.data.energy == motion.KNOB_LIGHT
at(F0 - 2)
assert lamp.data.energy == 0
at(F0 + N + 2)
assert lamp.data.energy == 0

# ---- "twice": two; no count (the words give no number): once
for checks, want in ((2, 2), (None, 1), (1, 1), (4, 4)):
    log = run([(F0, N, "bolt-check", checks)])
    got = backs([opened(f) for f in range(F0, F0 + N)])
    assert got == want, f"checks={checks}: pulled back {got} times, want {want} ({log})"
    assert f"checked {want} time" in " ".join(log), log

# ---- left open by an earlier shot (unlocked), then checked twice: slid shut first (locking it), then two checks
log = run([(1, 19, "bolt-unlock", None), (F0, N, "bolt-check", 2)])
s3 = [opened(f) for f in range(F0, F0 + N)]
assert s3[0] > 0.99, f"open as the unlock left it: {s3[0]:.2f}"
assert backs(s3) == 2 and s3[-1] < 0.02, f"slid shut, then pulled back twice: {[round(v, 2) for v in s3]}"
assert any("slid shut, then checked 2 times" in line for line in log), log

# ---- more than the shot fits (20 frames: 12 between the reach and the cut, 6 a check): as many as fit, said in the log
log = run([(F0, 20, "bolt-check", 6)])
s4 = [opened(f) for f in range(F0, F0 + 20)]
assert backs(s4) == 2, f"two fit: {[round(v, 2) for v in s4]}"
assert any("the words say 6, 2 fit in this 20-frame shot" in line for line in log), log
print(f"bolt check: as many as the words say (3, 2, 1 with no number, 4), held still after each {runs[1:]}, the hand on the "
      f"grip from frame {first - F0}; open before: slid shut, then checked; 6 in a 20-frame shot: 2, and the log says so")
