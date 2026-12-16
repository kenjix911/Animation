# "I checked the deadbolt three times" (PR 2, 2026-12-15), in real Blender: a slide bolt and a figure built from cubes,
# a bolt-check keyed by motion.key_all and read back frame by frame. The bar is driven home three times (slid shut from
# open, then pulled back and driven home twice), held still after each, ends shut; the figure's own hand keeps hold of
# the grip through all three; a light is on the bolt in its shot only. A check of a bolt already shut pulls it back
# three times. Run: blender --background --python-exit-code 1 --python tests/bolt_check_test.py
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
shots = [
    {"index": 0, "f0": 1, "n": 19, "shot": "establishing", "in_frame": []},
    {"index": 1, "f0": F0, "n": N, "shot": "detail", "subject": "deadbolt", "in_frame": [], "object_moves": {"deadbolt": "bolt-check"}, "hand": "figure"},
    {"index": 2, "f0": F0 + N, "n": 24, "shot": "establishing", "in_frame": []},
]
log = motion.key_all(shots, {s["index"]: place for s in shots}, {"figure": av}, 24, lambda a: 6.0)
assert any("checked 3 times" in line and "hand slides it" in line for line in log), log

home = 0.2
travel = motion.BOLT_TRAVEL * bar.dimensions.x


def at(f):
    sc.frame_set(f)
    bpy.context.view_layer.update()


def opened(f):
    at(f)
    return (home - bar.location.x) / travel  # 0 shut, 1 all the way open


series = [opened(f) for f in range(F0, F0 + N)]
assert series[0] > 0.99, f"open when the shot starts (the package: Unlocked, then Locked): {series[0]:.2f}"
assert abs(opened(F0 + N - 1)) < 1e-3 and abs(opened(F0 + N + 10)) < 1e-3, "shut at the end, and stays shut"
# driven home three times: each time it reaches shut (from open, or from pulled back), counted once
homes, was_out = 0, True
for v in series:
    if was_out and v < 0.02:
        homes += 1
        was_out = False
    elif v > 0.3:
        was_out = True
assert homes == 3, f"driven home three times: {homes} ({[round(v, 2) for v in series]})"
# pulled back twice in between, most of the way (it shows), never further than open
shut_at = next(i for i, v in enumerate(series) if v < 0.02)
backs = sum(1 for i in range(shut_at + 1, len(series) - 1) if series[i] >= series[i - 1] and series[i] > series[i + 1] and series[i] > 0.5)
assert backs == 2, f"pulled back twice: {backs} ({[round(v, 2) for v in series]})"
assert max(series) <= 1.0 + 1e-6
# deliberate: a moment's stillness after each time it is driven home (at least two frames shut before it moves again)
runs, k = [], 0
for v in series:
    if v < 0.02:
        k += 1
    elif k:
        runs.append(k)
        k = 0
runs.append(k)
assert len([r for r in runs if r >= 2]) == 3, f"held still after each: {runs}"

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

# checked when it was already shut (locked in an earlier shot): pulled back and driven home three times
for o in (bar, grip):
    o.animation_data_clear()
    o.location.x = home if o is bar else -0.1
shots2 = [
    {"index": 0, "f0": 1, "n": 24, "shot": "detail", "subject": "deadbolt", "in_frame": [], "object_moves": {"deadbolt": "bolt-lock"}},
    {"index": 1, "f0": 25, "n": 32, "shot": "detail", "subject": "deadbolt", "in_frame": [], "object_moves": {"deadbolt": "bolt-check"}},
]
motion.key_all(shots2, {s["index"]: place for s in shots2}, {}, 24, lambda a: 6.0)
series2 = [opened(f) for f in range(25, 57)]
assert series2[0] < 0.02, "shut from the lock before it"
assert sum(1 for i in range(1, len(series2) - 1) if series2[i] >= series2[i - 1] and series2[i] > series2[i + 1] and series2[i] > 0.5) == 3, \
    f"pulled back three times: {[round(v, 2) for v in series2]}"
assert series2[-1] < 0.02
print(f"bolt check: driven home 3 times, pulled back twice, held after each {runs}, the hand on the grip from frame {first - F0}; "
      "already shut: tried 3 times")
