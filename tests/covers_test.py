# Lying under the covers (PR 2, 2026-12-15: "I'm huddled under my duvet"), in real Blender, on bedroom.py's narrow bed:
# a mattress 3.2 studs wide and a figure built from cubes lying on it, its arms down at its sides reaching 1.73 from the
# middle, past the mattress's side (the case that put the covers' side through the hands). covers.tuck lays the covers
# over it; read back: no arm, leg or the body passes through them (check.py's own BVH overlap), they reach past the
# arms, the head is left out (the covers start past the chin), the quilt keeps its colour (its sheet band was painted
# by the blanket's own position and made the covers all sheet), and the bed's own blanket is hidden only in the shot.
# Run: blender --background --python-exit-code 1 --python tests/covers_test.py
import os
import sys
from types import SimpleNamespace

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "blender"))
import check  # noqa: E402
import covers  # noqa: E402

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
sc = bpy.context.scene
col = sc.collection


def cube(name, at, size, parent=None, mat=None):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    bm.to_mesh(me)
    bm.free()
    if mat is not None:
        me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    ob.location = at
    if parent is not None:
        ob.parent = parent
    return ob


def quilt():
    """bedroom.py's _quilt, in short: the quilt's colour, and the sheet painted over the blanket's head end by its y."""
    m = bpy.data.materials.new("blanket0")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tc, sep, band, mx = (nt.nodes.new(t) for t in ("ShaderNodeTexCoord", "ShaderNodeSeparateXYZ", "ShaderNodeMath", "ShaderNodeMix"))
    nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])
    band.operation = "LESS_THAN"
    nt.links.new(sep.outputs["Y"], band.inputs[0])
    band.inputs[1].default_value = -1.45
    mx.data_type = "RGBA"
    nt.links.new(band.outputs[0], mx.inputs[0])
    mx.inputs[6].default_value = (0.23, 0.39, 0.78, 1.0)  # the quilt
    mx.inputs[7].default_value = (0.97, 0.96, 0.93, 1.0)  # the sheet
    nt.links.new(mx.outputs[2], bsdf.inputs["Base Color"])
    return m


TOP, HEAD_Y = 1.5, -3.3
cube("bed0_mattress", (0, HEAD_Y + 3.2, TOP - 0.25), (3.2, 6.4, 0.5))
blanket = cube("bed0_blanket", (0, HEAD_Y + 4.6, TOP + 0.62), (3.42, 3.85, 1.5), mat=quilt())
bed = {"x": 0.0, "top": TOP, "head_y": HEAD_Y}
place = SimpleNamespace(id="bedroom", things={}, BEDS=[bed])

arm = bpy.data.objects.new("figure_rig", bpy.data.armatures.new("figure_rig"))
col.objects.link(arm)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode="EDIT")
eb = arm.data.edit_bones.new("Head")
eb.head, eb.tail = (0, -1.7, 2.0), (0, -3.0, 2.0)
bpy.ops.object.mode_set(mode="OBJECT")
head = cube("figure_head", (0, -2.4, 2.1), (1.2, 1.2, 1.2), arm)
parts = [cube("figure_body", (0, -0.7, 1.95), (2.2, 2.0, 0.9), arm),
         cube("figure_Left Arm", (-1.48, -0.7, 1.95), (0.5, 2.0, 0.8), arm),
         cube("figure_Right Arm", (1.48, -0.7, 1.95), (0.5, 2.0, 0.8), arm),
         cube("figure_Left Leg", (-0.5, 1.4, 1.9), (0.9, 2.2, 0.8), arm),
         cube("figure_Right Leg", (0.5, 1.4, 1.9), (0.9, 2.2, 0.8), arm)]
av = SimpleNamespace(id="figure", arm=arm, spec={"scale": 1.0})
bpy.context.view_layer.update()

F0, N = 10, 24
line = covers.tuck(place, bed, av, {"index": 3, "f0": F0, "n": N}, [F0, F0 + 12, F0 + N - 1])
print(line)
cov = bpy.data.objects.get("bed0_tucked3_duvet")
assert cov is not None, f"no covers made: {line}"

sc.frame_set(F0 + 5)
dg = bpy.context.evaluated_depsgraph_get()
c_bvh, c_box, c_geo = check._world_mesh_bvh(cov, dg)
crossings = {}
for p in parts:
    bvh, box, _geo = check._world_mesh_bvh(p, dg)
    crossings[p.name] = len(bvh.overlap(c_bvh)) if check._aabb_hit(box, c_box) else 0
print("crossings with the covers:", crossings)
assert all(v == 0 for v in crossings.values()), f"the covers pass through the body: {crossings}"

xs = [v.x for v in c_geo[0]]
arm_x = max(max(abs((p.matrix_world @ Vector(c)).x) for c in p.bound_box) for p in parts)
assert min(xs) < -arm_x and max(xs) > arm_x, f"the covers ({min(xs):.2f}..{max(xs):.2f}) don't reach past the arms (±{arm_x:.2f})"
chin = max((head.matrix_world @ Vector(c)).y for c in head.bound_box)
assert min(v.y for v in c_geo[0]) > chin, "the covers reach over the face"
# every point of the body past their top edge (the hem lies under the chin, 0.16 past the neck: above it the top of the
# shoulders shows, as in a bed) is under them: straight up from it, the first thing hit is the covers' underside.
# Points over the top of each part and down its sides, not only its corners.
hem = min(v.y for v in c_geo[0])
checked = 0
for p in parts:
    lo = Vector([min((p.matrix_world @ Vector(c))[i] for c in p.bound_box) for i in range(3)])
    hi = Vector([max((p.matrix_world @ Vector(c))[i] for c in p.bound_box) for i in range(3)])
    pts = [Vector((lo.x + (hi.x - lo.x) * a / 6, lo.y + (hi.y - lo.y) * b / 6, hi.z)) for a in range(7) for b in range(7)]
    pts += [Vector((x, lo.y + (hi.y - lo.y) * b / 6, lo.z + (hi.z - lo.z) * c / 3)) for x in (lo.x, hi.x) for b in range(7) for c in range(1, 4)]
    for w in pts:
        if w.y <= hem + 1e-3:
            continue
        loc, nrm, _i, _d = c_bvh.ray_cast(w + Vector((0, 0, 1e-3)), Vector((0, 0, 1)))
        assert loc is not None and nrm.z < 0, f"{p.name} pokes out of the covers at {tuple(round(x, 2) for x in w)}"
        checked += 1
assert checked > 300, checked

m0 = cov.data.materials[0]
mix = next(n for n in m0.node_tree.nodes if n.type == "MIX")
assert not mix.inputs[0].is_linked and mix.inputs[0].default_value == 0.0, "the quilt's sheet band is still painted by position"
assert next(n for n in blanket.active_material.node_tree.nodes if n.type == "MIX").inputs[0].is_linked, "the bed's own blanket changed"
assert cov.data.materials[1].name != m0.name, "the turned-down sheet has its own material"

for f, hidden in ((F0 - 1, False), (F0 + 5, True), (F0 + N + 1, False)):
    sc.frame_set(f)
    assert blanket.hide_render == hidden, f"the bed's own blanket at frame {f}: hidden={blanket.hide_render}"
    assert cov.hide_render == (not hidden), f"the covers at frame {f}: hidden={cov.hide_render}"
print(f"covers: over a body wider than the mattress (arms to ±{arm_x:.2f}, covers {min(xs):.2f}..{max(xs):.2f}), nothing "
      f"through them, the face left out, the quilt's colour kept, the bed's own blanket hidden only in the shot")
