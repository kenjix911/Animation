"""Covers over someone lying in bed (PR 2, 2026-12-15: "I'm huddled under my duvet").

Before this, a sleeper lay ON the bed's covers: furniture.py's duvet is a flat slab 0.17 studs over the mattress and
the body rested 0.16 above it, arms folded up by the face like hands holding something invisible, feet in the air.
Now the sleeper lies on the mattress (render.stage), arms down along the body (acting.POSES["sleep"]), and for each
shot where someone lies in a bed, that bed's own flat covers give way to covers laid over the body as it is posed in
that shot: their top follows the body's shape from the shoulders to the feet, spreading softly the way cloth drapes,
and hangs over the mattress's sides and foot; the sheet is turned down at the top, under the chin. The head and the
face stay out on the pillow.

  mattress_top(place, bed)            the world height a sleeper's back rests on
  back_depth(av)                      how far a rig's back is from its origin (rig units): lying, origin over the mattress
  tuck(place, bed, av, shot, frames)  covers over av for this shot (seen only in it); the bed's own covers hidden then
"""

import math

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

THICK = 0.1    # the covers' own thickness over the body (studs)
FLAT = 0.13    # their height over the mattress where nobody is under them
OVER = 0.1     # how far they reach past the mattress's sides
DROP = 0.42    # how far they hang down the mattress's sides and foot
FOLD = 0.42    # the sheet turned down over their top edge (studs along the bed)
STEP = 0.13    # the grid they're laid on (studs)
REACH = 0.42   # how far their rise spreads past the body (cloth drapes; it doesn't shrink-wrap)
EDGE = 0.16    # the covers' top edge: this far past the neck toward the feet (over the shoulders, under the chin)

_COVER_NAMES = ("duvet", "sheet", "blanket", "quilt", "comforter")
_backs = {}
_made = {}     # (bed key, shot index) -> covers object
_states = {}   # object name -> {frame: hidden}


def _base(o):
    return o.name.split("_")[-1].rstrip("0123456789").lower()


def _key(bed):
    return bed.get("thing") or f"bed{bed.get('index', 0)}"


def parts(place, bed):
    """The bed's mattress and its own covers (the flat duvet and sheet, or a blanket)."""
    root = getattr(place, "things", {}).get(bed.get("thing") or "")
    if root is not None:
        meshes = [o for o in root.children_recursive if o.type == "MESH"]
    else:  # bedroom.py: bed{i}_mattress, bed{i}_blanket
        k = (getattr(place, "BEDS", None) or [bed]).index(bed) if bed in (getattr(place, "BEDS", None) or []) else 0
        meshes = [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith(f"bed{k}_")]
    mattress = next((o for o in meshes if _base(o) == "mattress"), None)
    own = [o for o in meshes if _base(o) in _COVER_NAMES and "_tucked" not in o.name]
    return root, mattress, own


def _bbox(o):
    ws = [o.matrix_world @ Vector(c) for c in o.bound_box]
    return Vector([min(w[i] for w in ws) for i in range(3)]), Vector([max(w[i] for w in ws) for i in range(3)])


def mattress_top(place, bed):
    _r, mattress, _o = parts(place, bed)
    return _bbox(mattress)[1].z if mattress is not None else bed["top"]


def back_depth(av):
    """Rig units from the armature's origin to the back of the body (its own meshes, the head left out: the head is
    bigger than the body and rests in the pillow). Lying on the back, the origin is this far over what it lies on."""
    arm = av.arm
    if arm.name not in _backs:
        inv = arm.matrix_world.inverted()
        neck_z = arm.data.bones["Head"].head_local.z
        ys = []
        for o in arm.children_recursive:
            if o.type != "MESH" or o.hide_render:
                continue
            pts = [inv @ o.matrix_world @ Vector(c) for c in o.bound_box]
            if sum(p.z for p in pts) / 8 > neck_z:  # the head, the hair, a hat
                continue
            ys += [p.y for p in pts]
        _backs[arm.name] = -min(ys) if ys else 0.5
    return _backs[arm.name]


def _frame_of(bed):
    """The bed's own frame: x across, y from the head end to the foot, z up (world heights)."""
    rz = bed.get("rz", 0.0)
    o = Vector((bed["x"], bed["head_y"], 0.0))
    ax, ay = Vector((math.cos(rz), math.sin(rz), 0.0)), Vector((-math.sin(rz), math.cos(rz), 0.0))
    to_local = lambda p: Vector(((p - o).dot(ax), (p - o).dot(ay), p.z))
    to_world = lambda x, y, z: o + ax * x + ay * y + Vector((0.0, 0.0, z))
    return to_local, to_world


def _is_face(o):
    n = o.name.lower()
    return n.endswith("head") or any(k in n for k in ("face", "eye", "mouth", "brow"))


def _body(av, to_local):
    """The posed body in the bed's frame: a BVH of everything but the head itself (the hair and a hat stay in: long
    hair lies over the shoulders, under the covers), its points (thin parts, a shoe's sole on end, fall between the
    rays), and how far toward the feet the head reaches (its chin, its corners as it turns)."""
    dg = bpy.context.evaluated_depsgraph_get()
    verts, polys, along, reach = [], [], [], -1e9
    for o in av.arm.children_recursive:
        if o.type != "MESH" or o.hide_render:
            continue
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        mw = o.matrix_world
        pts = [to_local(mw @ v.co) for v in me.vertices]
        if _is_face(o):
            if pts:
                reach = max(reach, max(p.y for p in pts))
        else:
            base = len(verts)
            verts += pts
            polys += [[base + i for i in p.vertices] for p in me.polygons]
            for e in me.edges:  # along long edges too: a shoe's sole on end is thinner than the rays' spacing, and its
                a, b = pts[e.vertices[0]], pts[e.vertices[1]]  # top edge has corners only at its ends (PR 2)
                k = int((b - a).length / (STEP * 0.45))
                along += [a.lerp(b, t / (k + 1)) for t in range(1, k + 1)]
        ev.to_mesh_clear()
    return (BVHTree.FromPolygons(verts, polys) if polys else None), verts + along, reach


def _material(src, fallback_name, color):
    if src is not None and src.active_material is not None:
        return src.active_material
    m = bpy.data.materials.get(fallback_name) or bpy.data.materials.new(fallback_name)
    m.diffuse_color = (*color, 1.0)
    m.use_nodes = True
    bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = (*color, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.9
    return m


def _key_hidden(o, frame, hidden):
    """Shown or hidden from this frame on (constant: no fading); the latest call for a frame wins."""
    _states.setdefault(o.name, {})[max(1, frame)] = hidden
    o.hide_render = o.hide_viewport = hidden
    o.keyframe_insert("hide_render", frame=max(1, frame))
    o.keyframe_insert("hide_viewport", frame=max(1, frame))


def tuck(place, bed, av, shot, frames):
    """Covers over av, lying in this bed, for this shot: built from the body's pose at the given frames, seen from the
    shot's first frame to its last; the bed's own flat covers hidden for those frames. Returns a line for the log."""
    sc = bpy.context.scene
    root, mattress, own = parts(place, bed)
    if mattress is None:
        return f"{_key(bed)}: no mattress found, covers left as built"
    f0, n = shot["f0"], shot["n"]
    to_local, to_world = _frame_of(bed)
    lo, hi = _bbox(mattress)
    corners = [to_local(Vector((x, y, 0))) for x in (lo.x, hi.x) for y in (lo.y, hi.y)]
    hw = max(abs(c.x) for c in corners)
    y_foot = max(c.y for c in corners) - 0.04  # inside the mattress's end: clear of a footboard
    top = hi.z
    keep = sc.frame_current
    sc.frame_set(f0 + n // 2)
    neck_y = to_local(av.arm.matrix_world @ av.arm.pose.bones["Head"].head).y
    posed = []
    for f in frames:  # the body as it is through the shot: the covers never cut into it
        sc.frame_set(f)
        posed.append(_body(av, to_local))
    chin = max([neck_y] + [r for _b, _v, r in posed])
    y_edge = max(neck_y + EDGE * av.spec["scale"], chin + 0.12)
    xs = [-hw - OVER + i * (2 * (hw + OVER)) / round(2 * (hw + OVER) / STEP) for i in range(round(2 * (hw + OVER) / STEP) + 1)]
    ny = max(2, round((y_foot - y_edge) / STEP))
    ys = [y_edge + j * (y_foot - y_edge) / ny for j in range(ny + 1)]
    dx, dy = xs[1] - xs[0], ys[1] - ys[0]
    h = [[-1e9] * len(ys) for _ in xs]
    for bvh, pts, _r in posed:
        if bvh is None:
            continue
        for i, x in enumerate(xs):
            for j, y in enumerate(ys):
                hit = bvh.ray_cast(Vector((x, y, top + 20.0)), Vector((0, 0, -1)), 40.0)
                if hit[0] is not None:
                    h[i][j] = max(h[i][j], hit[0].z)
        for p in pts:  # each point of the body lifts the cells around it: nothing thin slips between the rays
            if p.y < y_edge - dy:
                continue
            i0, j0 = int(round((p.x - xs[0]) / dx)), int(round((p.y - ys[0]) / dy))
            for i in range(i0 - 1, i0 + 2):
                for j in range(j0 - 1, j0 + 2):
                    if 0 <= i < len(xs) and 0 <= j < len(ys):
                        h[i][j] = max(h[i][j], p.z)
    sc.frame_set(keep)
    base = top + FLAT
    r = int(math.ceil(REACH / STEP))
    lift = [[base] * len(ys) for _ in xs]
    for i in range(len(xs)):  # the rise spreads past the body, falling away like cloth
        for j in range(len(ys)):
            best = base
            for di in range(-r, r + 1):
                for dj in range(-r, r + 1):
                    a, b = i + di, j + dj
                    if 0 <= a < len(xs) and 0 <= b < len(ys) and h[a][b] > -1e8:
                        d = math.hypot(di * STEP, dj * STEP)
                        if d <= REACH:
                            best = max(best, h[a][b] + THICK - 0.9 * d * (d / REACH))
            lift[i][j] = best
    for _ in range(2):  # softened: no steps where an arm meets the body
        lift = [[max(base, sum(lift[a][b] for a in range(max(0, i - 1), min(len(xs), i + 2)) for b in range(max(0, j - 1), min(len(ys), j + 2)))
                     / (len(range(max(0, i - 1), min(len(xs), i + 2))) * len(range(max(0, j - 1), min(len(ys), j + 2)))))
                 if h[i][j] < -1e8 else max(lift[i][j], h[i][j] + THICK)
                 for j in range(len(ys))] for i in range(len(xs))]
    for i, x in enumerate(xs):  # over the mattress's edge they round down to it
        if abs(x) > hw - 0.25:
            k = min(1.0, (abs(x) - (hw - 0.25)) / (0.25 + OVER))
            for j in range(len(ys)):
                lift[i][j] = lift[i][j] + (base - lift[i][j]) * k * k
    for j, y in enumerate(ys):  # the sheet turned down: a little thicker, its very edge rolled
        if y < y_edge + FOLD:
            for i in range(len(xs)):
                lift[i][j] += 0.035 if j else 0.0
    nx, nyy = len(xs), len(ys)
    for i in range(nx):  # never thinner than a cloth over the body (the edge's rounding is cloth, not a cut)
        for j in range(nyy):
            if h[i][j] > -1e8:
                lift[i][j] = max(lift[i][j], h[i][j] + 0.06)
    # their underside lies on the body and the mattress (a layer of cloth, not a block: the shoulders, the arms and
    # long hair go on under the top edge, where a wall down to the skirt cut through them, PR 2); at the sides and the
    # foot it hangs down past the mattress's top
    floor = top - DROP
    under = [[floor if i in (0, nx - 1) or j == nyy - 1 else (h[i][j] + 0.012 if h[i][j] > -1e8 else top + 0.012)
              for j in range(nyy)] for i in range(nx)]
    bm = bmesh.new()
    grid = [[bm.verts.new(to_world(x, y, lift[i][j])) for j, y in enumerate(ys)] for i, x in enumerate(xs)]
    low = [[bm.verts.new(to_world(x, y, under[i][j])) for j, y in enumerate(ys)] for i, x in enumerate(xs)]
    for i in range(nx - 1):
        for j in range(nyy - 1):
            f = bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]))
            f.material_index = 1 if ys[j] < y_edge + FOLD else 0
            bm.faces.new((low[i][j + 1], low[i + 1][j + 1], low[i + 1][j], low[i][j]))
    ring = [(i, 0) for i in range(nx)] + [(nx - 1, j) for j in range(1, nyy)] + [(i, nyy - 1) for i in range(nx - 2, -1, -1)] \
        + [(0, j) for j in range(nyy - 2, 0, -1)]
    for k in range(len(ring)):  # the sides and the foot (down past the mattress's top), the top edge (the hem)
        (a, b), (c, d) = ring[k], ring[(k + 1) % len(ring)]
        f = bm.faces.new((grid[a][b], grid[c][d], low[c][d], low[a][b]))
        f.material_index = 1 if b == 0 and d == 0 else 0
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    name = f"{root.name if root is not None else _key(bed)}_tucked{shot['index']}_duvet"
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    src_duvet = next((o for o in own if _base(o) in ("duvet", "blanket", "quilt", "comforter")), None)
    src_sheet = next((o for o in own if _base(o) == "sheet"), None)
    me.materials.append(_material(src_duvet, "covers_cloth", (0.29, 0.43, 0.71)))
    me.materials.append(_material(src_sheet, "covers_sheet", (0.98, 0.97, 0.94)))
    ob = bpy.data.objects.new(name, me)
    ob["swings"] = True  # seen in one shot only: the check measures it where (and when) it is, frame by frame
    (root.users_collection[0] if root is not None else (mattress.users_collection[0])).objects.link(ob)
    if root is not None:
        ob.parent = root
        ob.matrix_parent_inverse = root.matrix_world.inverted()
    _made[(_key(bed), shot["index"])] = ob
    _key_hidden(ob, 1, True)
    _key_hidden(ob, f0, False)
    _key_hidden(ob, f0 + n, True)
    for o in own:
        o["swings"] = True  # hidden while someone lies under the covers laid over them: the check sees it only when shown
        if 1 not in _states.get(o.name, {}):
            _key_hidden(o, 1, False)
        _key_hidden(o, f0, True)
        if (f0 + n) not in _states.get(o.name, {}):  # (the next shot may tuck someone in too: it keys its own start)
            _key_hidden(o, f0 + n, False)
    return f"{_key(bed)}: {av.id} under the covers in shot {shot['index']} (their edge {y_edge - neck_y:.2f} past the neck, under the chin)"


def tuck_all(shots, where, avatars, lying):
    """lying: {shot index: [(character id, bed)]}, from render.stage. Covers over each sleeper in each of their shots."""
    out = []
    for shot in shots:
        for cid, bed in lying.get(shot["index"], []):
            f0, n = shot["f0"], shot["n"]
            frames = sorted(set(range(f0, f0 + n, 3)) | {f0 + n - 1})  # every third frame: a breath, a turn
            out.append(tuck(where[shot["index"]], bed, avatars[cid], shot, frames))
    for name, keys in _states.items():  # constant: a cover is there or not, never half there
        o = bpy.data.objects.get(name)
        if o is None or not o.animation_data or not o.animation_data.action:
            continue
        for fc in _fcurves(o.animation_data.action):
            for kp in fc.keyframe_points:
                kp.interpolation = "CONSTANT"
    return out


def _fcurves(action):
    """An action's F-curves (Blender 5 keeps them in layers and channel bags)."""
    try:
        return list(action.fcurves)
    except AttributeError:
        out = []
        for layer in getattr(action, "layers", []):
            for strip in layer.strips:
                for bag in getattr(strip, "channelbags", []):
                    out += list(bag.fcurves)
        return out
