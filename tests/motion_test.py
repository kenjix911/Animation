# Things that move by themselves and a character seen only as its shadow (src/blender/motion.py, 2026-12-15), in real
# Blender: a door with a knob, a slide bolt, a bed and a figure, built from cubes, keyed by motion.key_all and read back
# frame by frame. Run: blender --background --python-exit-code 1 --python tests/motion_test.py
import math
import os
import sys
from types import SimpleNamespace

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "blender"))
import motion  # noqa: E402

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
sc = bpy.context.scene
col = sc.collection


def cube(name, at, size, parent=None):
    me = bpy.data.meshes.new(name)
    import bmesh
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


def empty(name, at=(0, 0, 0), parent=None):
    ob = bpy.data.objects.new(name, None)
    col.objects.link(ob)
    ob.location = at
    if parent is not None:
        ob.parent = parent
    return ob


# the room: a door on the back wall (y = -10) facing +y, a bed against the back wall to its right, a slide bolt
door = empty("door0x0", (0, -10, 0))
hinge = empty("door0x0_hinge", (-1.6, 0, 0), door)
cube("door0x0_leaf", (1.6, 0, 3.7), (3.3, 0.14, 7.4), hinge)
cube("door0x0_knob", (2.9, 0.3, 3.4), (0.17, 0.2, 0.17), hinge)
bolt = empty("deadbolt", (-3.0, -10, 0))
cube("deadbolt_p0", (0, 0, 3.9), (0.9, 0.12, 0.5), bolt)
bar = cube("deadbolt_p1", (0.2, 0.1, 3.9), (1.3, 0.16, 0.16), bolt)
bar["slides"] = True
grip = cube("deadbolt_p3", (-0.1, 0.24, 3.9), (0.12, 0.3, 0.12), bolt)
grip["slides"] = True
bed = empty("bed0x0", (8, -7, 0))
cube("bed0x0_headboard", (0, -2.8, 1.5), (4, 0.3, 3), bed)
cube("bed0x0_mattress", (0, 0, 1.0), (4, 5.6, 1.0), bed)
key = bpy.data.objects.new("key", bpy.data.lights.new("key", "AREA"))
col.objects.link(key)
key.data.energy = 1000.0
bpy.context.view_layer.update()
place = SimpleNamespace(id="room", things={"door": door, "deadbolt": bolt, "bed": bed}, ROOM={"wall_h": 12.0}, lights=[key],
                        DOORS=[{"name": "door0x0", "hinge": hinge, "sill": Vector((0, -10.8, 0)), "front": Vector((0, -7.4, 0))}],
                        BEDS=[{"x": 8, "head_y": -9.8, "thing": "bed"}])

# a figure (an armature with a body and a right arm), keyed where render.py stages it, every frame
arm = bpy.data.objects.new("figure_rig", bpy.data.armatures.new("figure_rig"))
col.objects.link(arm)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode="EDIT")
for name, head, tail in (("Upperarm.R", (1.0, 0, 5.2), (1.0, 0, 3.8)), ("Hand.R", (1.0, 0, 3.0), (1.0, 0, 2.6))):
    eb = arm.data.edit_bones.new(name)
    eb.head, eb.tail = head, tail
bpy.ops.object.mode_set(mode="OBJECT")
body = cube("figure_body", (0, 0, 3), (1.5, 0.8, 6), arm)
right_arm = cube("figure_Right Arm", (1.0, 0, 3.9), (0.5, 0.5, 2.6), arm)
av = SimpleNamespace(id="figure", arm=arm, spec={"scale": 1.0})

shots = [
    {"index": 0, "f0": 1, "n": 48, "shot": "detail", "subject": "door", "in_frame": [], "object_moves": {"door": "handle-turn"}},
    {"index": 1, "f0": 49, "n": 48, "shot": "detail", "subject": "deadbolt", "in_frame": [], "object_moves": {"deadbolt": "bolt-lock"}, "hand": "figure"},
    {"index": 2, "f0": 97, "n": 48, "shot": "establishing", "in_frame": [], "shadow": {"who": "figure", "move": "approach"}},
    {"index": 3, "f0": 145, "n": 24, "shot": "establishing", "in_frame": [], "shadow": {"who": "figure", "move": "still"}},
    {"index": 4, "f0": 169, "n": 24, "shot": "establishing", "in_frame": ["figure"], "object_moves": {"bed": "sink"}},
]
where = {s["index"]: place for s in shots}
staged = {}
for s in shots:
    st = motion.stage_shadow(s, place, {"figure": av})
    if st:
        staged[s["index"]] = st["figure"]
        for f in range(s["f0"], s["f0"] + s["n"]):
            arm.location = st["figure"][0]
            arm.keyframe_insert("location", frame=f)
assert sorted(staged) == [2, 3], staged
start = staged[2][0]
assert (start - Vector((0, -7.4, 0))).length < 1e-4, f"the walk starts just inside the door: {start}"
assert (staged[3][0] - Vector((8, -4.2 + 1.7, 0))).length < 0.05, f"stands at the foot of the bed, clear of it: {staged[3][0]}"

log = motion.key_all(shots, where, {"figure": av}, 24, lambda a: 6.0)
print("\n".join(log))


def at(f):
    sc.frame_set(f)
    bpy.context.view_layer.update()


# the knob: still, then turned most of a quarter turn, back for the next shot; a grip on it; a close look at it
pivot = bpy.data.objects["door0x0_knobturn"]
at(3)
assert abs(pivot.rotation_euler.y) < 1e-4
at(40)
assert abs(pivot.rotation_euler.y + math.radians(80)) < 1e-3, pivot.rotation_euler.y
at(60)
assert abs(pivot.rotation_euler.y) < 1e-4, "back for the next shot"
assert bpy.data.objects["door0x0_knobgrip"].parent == pivot and bpy.data.objects["door0x0_knob"].parent == pivot
part = motion.close_part(place, shots[0])
assert part and part[0] == pivot and part[2] == pivot.name and part[1] > 1.0, part
assert motion.close_part(place, shots[1]) is None
assert motion.close_part(place, dict(shots[0], object_moves={})) is None
knob_light = bpy.data.objects["door0x0_knobturn_light"]
at(20)
assert knob_light.data.energy > 0
at(60)
assert knob_light.data.energy == 0, "the knob's light only while it turns"

# the bolt: open until its shot, sliding shut in it, shut after
home = 0.2
at(10)
assert bar.location.x < home - 0.2 and abs((bar.location.x - home) - (grip.location.x + 0.1)) < 1e-4, (bar.location.x, grip.location.x)
at(96)
assert abs(bar.location.x - home) < 1e-4, "shut at the end of its shot"
at(180)
assert abs(bar.location.x - home) < 1e-4, "and stays shut"

# the shadow: unseen in its shots, seen elsewhere; its light on only then; it comes in from the door; the room dims
at(100)
assert not body.visible_camera and arm.location.y < -6.0
lamp = bpy.data.objects["shadow_light_room"]
assert lamp.data.energy == motion.LIGHT_ENERGY and abs(key.data.energy - 1000.0 * motion.ROOM_DIM) < 1e-3
assert lamp.location.z > 6.0 * 1.4, "the light well above the figure's head: a person's shadow, not a smear"
at(144)
assert arm.location.y > -4.8, f"came in from the door: {arm.location}"
at(150)
assert not body.visible_camera and abs(key.data.energy - 1000.0 * motion.ROOM_DIM) < 1e-3, "still dim in the next shadow shot"
at(170)  # the bed sinking: the figure seen again; the door's light across the bed, the room dim, so the hollow shows
assert body.visible_camera and lamp.data.energy == motion.LIGHT_ENERGY and abs(key.data.energy - 1000.0 * motion.ROOM_DIM) < 1e-3
at(20)
assert body.visible_camera and lamp.data.energy == 0 and abs(key.data.energy - 1000.0) < 1e-3

# the camera of a shadow shot: one spot a frame, inside the room, looking down
cams = motion.film(shots[2], place, 48, lambda pts, c, fwd, up, m: 20.0, lambda p: p)
assert len(cams) == 48 and all(p.z > c.z for p, c, _u in cams), "from above"
assert motion.film(shots[0], place, 48, lambda *a: 1.0, lambda p: p) is None
# the hand on the bolt: the figure's own right arm, copied straight, only in the bolt's shot; it comes in from out of
# the picture, holds the grip while the bar slides, and goes
hand = bpy.data.objects["figure_reach_arm"]
assert any("hand slides it" in line for line in log), log
at(20)
assert hand.hide_render, "not in the other shots"
at(50)
assert not hand.hide_render
far = (hand.matrix_world.translation - grip.matrix_world.translation).length
at(74)
near = (hand.matrix_world.translation - grip.matrix_world.translation).length
assert near < 0.3 < 1.5 < far, (near, far)
g74 = grip.matrix_world.translation.copy()
at(84)
assert (hand.matrix_world.translation - grip.matrix_world.translation).length < 0.3, "it keeps hold of the grip as it slides"
assert (grip.matrix_world.translation - g74).length > 0.05, "(and the grip did slide)"
at(100)
assert hand.hide_render, "gone after its shot"

# the bed sinks where something unseen sits, at the foot, and stays sunk
mat = bpy.data.objects["bed0x0_mattress"]
assert len(mat.data.vertices) > 100, "cut finer first, so the dent is a hollow, not a tilted box"
sink = mat.data.shape_keys.key_blocks["sink"]
at(170)
assert sink.value < 1e-4
at(192)
assert sink.value > 0.999
drop = max(((v.co - sink.data[v.index].co).length) for v in mat.data.vertices)
assert 0.3 < drop <= motion.SINK_DEPTH + 1e-4, drop
low = min(mat.data.vertices, key=lambda v: sink.data[v.index].co.z - v.co.z)
w = mat.matrix_world @ low.co
assert w.y > -7 + 1.0, f"the dent is at the foot of the bed (+y), not the head: {w}"
assert any("mattress sinks" in line for line in log)
assert len(mat.data.vertices) < 6000, f"cut by planes, not every edge many times: {len(mat.data.vertices)} points"
# filmed from beyond the foot of the bed, high, looking up the bed (the hollow near, the sleeper's face beyond it)
sinkcam = motion.film(shots[4], place, 24, lambda pts, c, fwd, up, m: 12.0, lambda p: p)
assert sinkcam and len(sinkcam) == 24
p0, c0, _u = sinkcam[0]
assert p0.z > c0.z + 3 and p0.y > w.y, f"above and beyond the foot: camera {p0}, the hollow {w}"

# the shadow's body: arms out, walking while it comes on; nothing changed outside its shots
import acting  # noqa: E402
poses = []
for i in (5, 15, 25):
    pose = acting.base_pose("idle")
    motion.shadow_pose(shots[2], "figure", i, 48, pose, 1.0, 24)
    poses.append(pose)
assert all(p["Upperarm.L"][2] > 25 and p["Upperarm.R"][2] < -25 for p in poses), "arms held out from the body"
assert len({round(p["Upperleg.L"][0], 1) for p in poses}) == 3, "the legs walk"
pose = acting.base_pose("idle")
assert motion.shadow_pose(shots[4], "figure", 5, 24, pose, 1.0, 24) == 0.0 and pose == acting.base_pose("idle")
print("motion: knob, bolt (and the hand on it), shadow (arms out, walking), the bed sinking, lights and camera all keyed as planned")
