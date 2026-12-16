"""Things that move by themselves, and a character seen only as their shadow (2026-12-15).

The first Cadence Studio package ("The Uninvited Guest") needed three things the studio couldn't show: a door's knob
turning slowly, a deadbolt sliding shut, and a figure that is only ever a shadow ("Only manifest as a shadow ... Must
never be fully revealed; silhouette is the primary form") stretching across the bedroom floor toward the bed. The plan
names them as data, never code (shot.object_moves {object id: move}, shot.shadow {who, move}; the names are in
assets/vocabulary.json object_moves / shadow_moves, checked by src/lib/story.ts). This module keys them. render.py calls:

  stage_shadow(shot, place, avatars)        where the shadow's owner stands as the shot starts (render.stage adds it)
  key_all(shots, where, avatars, fps, height)  the knob, the bolt, the shadow's walk and its light, who the camera sees
  close_part(place, shot)                   a detail shot of a turning knob looks at the knob, not at the whole door
  film(shot, place, n, fit, clamp)          the camera of a shadow shot: the floor from the door to the bed

The figure of a shadow shot is there (posed, lit, casting its shadow) but invisible to the camera (ray visibility,
which EEVEE honours: tested 2026-12-15), so the viewer sees only the shadow. Outside its shadow shots it is seen as
before.
"""
import math

import bpy
from mathutils import Matrix, Vector

KNOB_TURN = math.radians(80)  # a knob tried from the other side: most of a quarter turn, slowly
BOLT_TRAVEL = 0.25            # a bolt's bar slides this share of its length: clear of the keeper, still on its plate
MIN_CHECK = 6                 # bolt-check: frames each check needs at least (a quarter second: back, home, still; 05-timing
                              # warns when the words ask for more checks than a shot fits, with the same sum)
CHECK_BACK = 0.7              # ...each check pulls the bar back this share of its travel, then drives it home
LIGHT_COLOR = (1.0, 0.88, 0.72)  # the hall's warm light, from the door
LIGHT_ENERGY = 8000.0         # watts: the light from the door is the one that counts in a shadow shot...
ROOM_DIM = 0.15               # ...the room's own lights at this share then (at full they washed the shadow out)
KNOB_LIGHT = 30.0             # watts: a little light on the knob while it turns (dark brass in a dark room showed nothing)
SINK_DEPTH = 0.7              # how far a mattress sinks where something unseen sits on it (studs, at the middle of the dent: at 0.5 it showed only side by side with the frame before)
SOFT = ("mattress", "duvet", "sheet", "blanket", "quilt", "cover", "comforter")  # the parts of a bed that give

_knobs = {}   # door root name -> (pivot, [knob meshes], grip mesh name)
_lights = {}  # place id -> the shadow light
_paths = {}   # shot index -> (who, start, end, facing rz)
_dents = {}   # bed id -> (the hollow's centre on top, the way from the head to the foot, its reach)
_sinking = {}  # shot index -> bed id (the shot looks at it sinking)


def _ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def _meshes(root):
    return [o for o in [root, *root.children_recursive] if o.type == "MESH"]


def _box_local(obs, inv):
    pts = [inv @ (o.matrix_world @ Vector(c)) for o in obs for c in o.bound_box]
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    return lo, hi


def _base(o):
    return o.name.split(".")[0]


# ----------------------------------------------------------------------------- a knob that turns
def _knob(place, oid):
    """The door's knob on a pivot at its centre, turning about the door's normal, with a grip bar across its face so
    the turn shows (a round knob turning looks still). Made once; returns (pivot, grip name) or None."""
    root = getattr(place, "things", {}).get(oid)
    if root is None:
        return None
    if root.name in _knobs:
        return _knobs[root.name][0], _knobs[root.name][2]
    knobs = [o for o in _meshes(root) if _base(o).endswith("_knob")]
    if not knobs:
        return None
    bpy.context.view_layer.update()
    rot = root.matrix_world.to_3x3().normalized()
    frame = Matrix.Translation(root.matrix_world.translation) @ rot.to_4x4()
    inv = frame.inverted()
    lo, hi = _box_local(knobs, inv)
    r = max(hi.x - lo.x, hi.z - lo.z) / 2
    centre = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, (lo.z + hi.z) / 2))
    pivot = bpy.data.objects.new(f"{root.name}_knobturn", None)
    pivot.empty_display_size = r
    col = knobs[0].users_collection[0]
    col.objects.link(pivot)
    parent = knobs[0].parent
    pivot.matrix_world = frame @ Matrix.Translation(centre)
    if parent is not None:
        mw = pivot.matrix_world.copy()
        pivot.parent = parent
        pivot.matrix_world = mw
    # the grip: a bar across the knob's face, as on a thumb-turn (the same brass)
    mat = knobs[0].active_material
    if mat is not None and mat.use_nodes:  # the same brass, but not a mirror: polished, it showed only the dark room
        mat = mat.copy()
        mat.name = f"{root.name}_knobgrip"
        bsdf = next((nd for nd in mat.node_tree.nodes if nd.type == "BSDF_PRINCIPLED"), None)
        if bsdf is not None:
            bsdf.inputs["Metallic"].default_value = 0.0
            bsdf.inputs["Roughness"].default_value = 0.45
    me = bpy.data.meshes.new(f"{root.name}_knobgrip")
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(1.9 * r, 0.45 * r, 0.42 * r), verts=bm.verts)
    bm.to_mesh(me)
    bm.free()
    if mat:
        me.materials.append(mat)
    grip = bpy.data.objects.new(f"{root.name}_knobgrip", me)
    col.objects.link(grip)
    grip.matrix_world = frame @ Matrix.Translation((centre.x, hi.y - 0.12 * r, centre.z))
    grip["swings"] = True  # it moves with the door's leaf (check.py follows such parts frame by frame)
    for o in knobs + [grip]:
        mw = o.matrix_world.copy()
        o.parent = pivot
        o.matrix_world = mw
    bpy.context.view_layer.update()
    _knobs[root.name] = (pivot, knobs, grip.name)
    return pivot, grip.name


def _turn_knob(place, oid, f0, n, doors):
    got = _knob(place, oid)
    if not got:
        return f"{oid}: no knob to turn"
    pivot = got[0]
    a, b = f0 + int(n * 0.12), f0 + int(n * 0.78)
    for f, v in ((f0 - 1, 0.0), (a, 0.0), (b, -KNOB_TURN), (f0 + n - 1, -KNOB_TURN), (f0 + n, 0.0)):
        if f < 1:
            continue
        pivot.rotation_euler.y = v
        pivot.keyframe_insert("rotation_euler", index=1, frame=f)
    # the door tried: its leaf gives a little at the end of the turn and is held (a locked door, someone on the other side)
    # a little warm light on the knob for this shot only (as from the hall, round the door): in the dark room the brass
    # and its grip were black, and the turn didn't show (2026-12-15)
    name = f"{pivot.name}_light"
    lamp = bpy.data.objects.get(name)
    if lamp is None:
        ld = bpy.data.lights.new(name, "POINT")
        ld.color, ld.shadow_soft_size = LIGHT_COLOR, 0.3
        lamp = bpy.data.objects.new(name, ld)
        bpy.context.scene.collection.objects.link(lamp)
        m = pivot.matrix_world
        normal = (m.to_3x3() @ Vector((0, 1, 0))).normalized()
        across = (m.to_3x3() @ Vector((1, 0, 0))).normalized()
        lamp.location = m.translation + normal * 1.2 + Vector((0, 0, 0.7)) + across * 0.35
        lamp.data.energy = 0.0
        lamp.data.keyframe_insert("energy", frame=1)
    for f, v in ((f0, KNOB_LIGHT), (f0 + n, 0.0)):
        lamp.data.energy = v
        lamp.data.keyframe_insert("energy", frame=f)
    _constant(lamp.data, "energy")
    door = next((d for d in doors if _under(pivot, d["hinge"])), None)
    if door and door.get("open_from") is None:
        h = door["hinge"]
        c = b + max(2, int(n * 0.04))
        for f, v in ((b, 0.0), (c, -0.02), (c + 3, 0.0)):
            h.rotation_euler.z = v
            h.keyframe_insert("rotation_euler", index=2, frame=f)
    return f"{oid}: the knob turns slowly, frames {a}-{b}"


def _constant(idb, path):
    """Every key of idb's curve for path holds until the next (lights switched at the cuts, not faded)."""
    ad = idb.animation_data
    for c in _fcurves(ad.action if ad else None):
        if c.data_path == path:
            for kp in c.keyframe_points:
                kp.interpolation = "CONSTANT"


def _under(ob, ancestor):
    while ob is not None:
        if ob == ancestor:
            return True
        ob = ob.parent
    return False


def close_part(place, shot):
    """A detail shot of a door whose knob turns in it looks at the knob: (object to frame, nearest distance, the object
    whose meshes check.py must see: the knob's pivot, holding the knob and its grip). None for every other shot."""
    if shot.get("shot") != "detail":
        return None
    oid = shot.get("subject") or ""
    if (shot.get("object_moves") or {}).get(oid) != "handle-turn":
        return None
    got = _knob(place, oid)
    if not got:
        return None
    pivot = got[0]
    return pivot, 1.7, pivot.name


# ----------------------------------------------------------------------------- a bolt that slides
def _slide_bolt(place, oid, shots_moves):
    """shots_moves: [(f0, n, "bolt-lock" | "bolt-unlock" | "bolt-check", hand, checks)] in story order. The bar and its
    grip start where the first move needs them (open before it locks; shut before it's unlocked or checked: it was locked
    before) and keep each move's end. A check (PR 2, "I checked the deadbolt three times"): as many deliberate tries as
    the words say (shot.checks), each pulling it most of the way back and driving it home, a moment's stillness after
    each; if it was open it is slid shut first. It ends shut. A shot too short for them all shows as many as fit, and
    says so."""
    root = getattr(place, "things", {}).get(oid)
    if root is None:
        return [f"{oid}: no such thing to slide"]
    bars = [o for o in root.children_recursive if o.get("slides")]
    if not bars:
        return [f"{oid}: nothing on it slides"]
    length = max(max(o.dimensions.x for o in bars), 0.2)
    travel = BOLT_TRAVEL * length
    home = {o.name: o.location.x for o in bars}  # as built: shut (in the keeper)
    out = []

    def key(f, opened):  # opened: 0 shut, 1 all the way open
        for o in bars:
            o.location.x = home[o.name] - travel * float(opened)
            o.keyframe_insert("location", index=0, frame=max(1, round(f)))
    now = 1.0 if shots_moves[0][2] == "bolt-lock" else 0.0
    key(1, now)
    for f0, n, move, hand, checks in shots_moves:
        if move == "bolt-check":
            # the hand comes in over a sixth of a second or more (at 12% of the shot it was there in one frame), works it
            # to the cut, and is still on the grip as the picture changes
            a, b = f0 + max(6, int(n * 0.2)), f0 + n - max(2, int(n * 0.06))
            opening = now > 0.0
            fit = max(1, int((b - a) // MIN_CHECK) - (1 if opening else 0))
            shown = min(checks, fit)
            seg = (b - a) / (shown + (1 if opening else 0))
            s0 = a
            if opening:  # open: slid shut first (that's locking it, not a check)
                key(s0, now)
                key(s0 + 0.7 * seg, 0.0)
                now, s0 = 0.0, s0 + seg
            for _k in range(shown):
                key(s0, 0.0)
                key(s0 + 0.35 * seg, CHECK_BACK)  # pulled back...
                key(s0 + 0.7 * seg, 0.0)          # ...driven home, and held still to the next
                s0 += seg
            key(b, 0.0)
            line = (f"{oid}: {'slid shut, then ' if opening else ''}checked {shown} time{'s' if shown != 1 else ''} "
                    f"(pulled back and driven home), frames {a}-{b}")
            if shown < checks:
                line += f"; the words say {checks}, {shown} fit in this {n}-frame shot"
        else:
            a, b = f0 + int(n * 0.3), f0 + int(n * 0.75)
            key(a, move == "bolt-lock")
            key(b, move == "bolt-unlock")
            now = 1.0 if move == "bolt-unlock" else 0.0
            line = f"{oid}: {'slides shut' if move == 'bolt-lock' else 'slides open'}, frames {a}-{b}"
        _light_bolt(root, bars, f0, n)
        if hand is not None:
            grip = min(bars, key=lambda o: o.dimensions.x)  # the knob the bar is slid by
            line += ", " + _reach(hand, grip, f0, n, a, b)
        out.append(line)
    return out


def _light_bolt(root, bars, f0, n):
    """A little warm light on the bolt for the shots that work it, as on a turning knob (PR 2: black iron on a dark wall,
    the three checks of "I checked the deadbolt three times" hardly showed)."""
    name = f"{root.name}_light"
    lamp = bpy.data.objects.get(name)
    if lamp is None:
        bar = max(bars, key=lambda o: o.dimensions.x)
        m = bar.matrix_world
        normal = (m.to_3x3() @ Vector((0, 1, 0))).normalized()
        ld = bpy.data.lights.new(name, "POINT")
        ld.color, ld.shadow_soft_size = LIGHT_COLOR, 0.3
        lamp = bpy.data.objects.new(name, ld)
        bpy.context.scene.collection.objects.link(lamp)
        lamp.location = m.translation + normal * 1.2 + Vector((0, 0, 0.7))
        lamp.data.energy = 0.0
        lamp.data.keyframe_insert("energy", frame=1)
    for f, v in ((f0, KNOB_LIGHT), (f0 + n, 0.0)):
        lamp.data.energy = v
        lamp.data.keyframe_insert("energy", frame=f)
    _constant(lamp.data, "energy")


# ----------------------------------------------------------------------------- a hand that works it, seen close
def _arm_copy(av):
    """The character's right arm as it is built (sleeve, skin, hand), straight, as a mesh of its own: (object, the palm
    in its own space at the origin, the way from the palm to the shoulder). Made once per character."""
    name = f"{av.id}_reach_arm"
    ob = bpy.data.objects.get(name)
    if ob is not None:
        return ob
    src = next((o for o in av.arm.children_recursive if o.type == "MESH" and _base(o).endswith("Right Arm")), None)
    if src is None:
        return None
    bones = av.arm.data.bones
    keep = av.arm.data.pose_position
    av.arm.data.pose_position = "REST"  # the arm as built: straight down the side, the hand open
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(src.evaluated_get(dg))
    mw = src.matrix_world.copy()
    am = av.arm.matrix_world.copy()
    av.arm.data.pose_position = keep
    bpy.context.view_layer.update()
    hand = bones.get("Hand.R")
    palm = am @ ((hand.head_local + hand.tail_local) / 2) if hand else None
    shoulder = am @ bones["Upperarm.R"].head_local if bones.get("Upperarm.R") else None
    if palm is None or shoulder is None:
        bpy.data.meshes.remove(me)
        return None
    me.transform(Matrix.Translation(-palm) @ mw)  # world size, the palm at the origin
    ob = bpy.data.objects.new(name, me)
    av.arm.users_collection[0].objects.link(ob)
    ob["along"] = tuple((shoulder - palm).normalized())
    ob["swings"] = True  # it moves (check.py follows such parts frame by frame)
    return ob


def _reach(av, grip, f0, n, a, b):
    """The character's hand comes in from below the frame, takes the bolt's grip, slides it with the bar and lets go:
    their own arm (sleeve, skin) seen close, the rest of them out of the picture. Seen only in this shot."""
    ob = _arm_copy(av)
    if ob is None:
        return f"{av.id}'s arm couldn't be copied: the bolt moves by itself"
    sc = bpy.context.scene
    keep = sc.frame_current
    normal =(grip.matrix_world.to_3x3() @ Vector((0, 1, 0))).normalized()  # the bolt's face looks out along +y
    shut = (grip.matrix_world.to_3x3() @ Vector((1, 0, 0))).normalized()   # the bar slides shut along +x
    # where the shoulder is: in front of the door, a little below the bolt and back from the way it slides, so the arm
    # comes up into the frame from the lower corner and pushes the bar along, the bolt itself clear
    sc.frame_set(a)
    at_a = grip.matrix_world.translation.copy()
    shoulder = at_a + normal * 1.9 - shut * 0.9 - Vector((0, 0, 1.2))
    rest = Vector(ob["along"])
    rot = rest.rotation_difference((shoulder - at_a).normalized())
    away = (shoulder - at_a).normalized()
    grip_r = max(grip.dimensions) * 0.5
    for f in range(f0, f0 + n):
        sc.frame_set(f)
        g = grip.matrix_world.translation + normal * grip_r * 0.6
        if f < a:  # reaching in: from out of the picture to the grip
            k = _ease((f - f0) / max(1, a - 2 - f0))
            pos = g + away * 2.2 * (1 - k)
        elif f > b + 2:  # letting go: back out
            k = _ease((f - b - 2) / max(1, f0 + n - 1 - b - 2))
            pos = g + away * 1.6 * k
        else:
            pos = g
        ob.matrix_world = Matrix.Translation(pos) @ rot.to_matrix().to_4x4()
        ob.keyframe_insert("location", frame=f)
        ob.keyframe_insert("rotation_euler", frame=f)
    for f, hidden in ((1, True), (f0, False), (f0 + n, True)):
        ob.hide_render = ob.hide_viewport = hidden
        ob.keyframe_insert("hide_render", frame=f)
        ob.keyframe_insert("hide_viewport", frame=f)
    sc.frame_set(keep)
    return f"{av.id}'s hand slides it"


# ----------------------------------------------------------------------------- a bed something unseen sits on
def _sink_bed(place, oid, f0, n, side_hint=None):
    """The soft parts of the bed (mattress, covers) sink where something sits at the foot, on the side nearer the door,
    over a moment, and stay sunk: a shape key on each, keyed from 0 to 1 in this shot. Thin parts are cut finer
    first, so the dent is a smooth hollow and not a tilted box."""
    root = getattr(place, "things", {}).get(oid)
    if root is None:
        return f"{oid}: no such bed to sink"
    ends = _bed_ends(place) if getattr(place, "BEDS", []) and getattr(place, "BEDS")[0].get("thing") == oid else None
    bpy.context.view_layer.update()
    mw = root.matrix_world
    rot = mw.to_3x3().normalized()
    frame = Matrix.Translation(mw.translation) @ rot.to_4x4()
    inv = frame.inverted()
    soft = [o for o in _meshes(root) if any(k in _base(o).lower() for k in SOFT)]
    if not soft:
        return f"{oid}: nothing soft on it to sink"
    lo, hi = _box_local(soft, inv)
    width, length = hi.x - lo.x, hi.y - lo.y
    if ends:
        foot, out = ends
        foot_l = inv @ foot
        toward = 1.0 if foot_l.y > (lo.y + hi.y) / 2 else -1.0
    else:
        toward = 1.0
    side = 1.0
    if side_hint is not None:  # the side nearer where it came from (the door)
        side = 1.0 if (inv @ side_hint).x > (lo.x + hi.x) / 2 else -1.0
    sit = Vector(((lo.x + hi.x) / 2 + side * width * 0.27, (hi.y if toward > 0 else lo.y) - toward * min(1.6, length * 0.22), 0.0))
    rx, ry = max(0.9, width * 0.3), max(1.2, min(2.0, length * 0.2))
    import bmesh
    dented = []
    for o in soft:
        # only the parts the hollow reaches (the sheet turned down at the head stays as built)
        plo, phi = _box_local([o], inv)
        nx = min(abs(sit.x - plo.x), abs(sit.x - phi.x)) if not plo.x <= sit.x <= phi.x else 0.0
        ny = min(abs(sit.y - plo.y), abs(sit.y - phi.y)) if not plo.y <= sit.y <= phi.y else 0.0
        if (nx / rx) ** 2 + (ny / ry) ** 2 >= 1.0:
            continue
        dented.append(o)
        if o.data.users > 1:
            o.data = o.data.copy()
        me = o.data
        if len(me.vertices) < 3000 and me.shape_keys is None:  # (covers laid over a sleeper move by shape keys)
            # cut by planes across it a third of a unit apart, as a grid: a hollow needs points to bend at. (Every edge
            # cut 22 times, the first way, made 50,000 points a part, and so many samples that the picture check found
            # every near-crossing of the covers' rounded edges)
            bm = bmesh.new()
            bm.from_mesh(me)
            for ax in (0, 1):
                lo_ax = min(v.co[ax] for v in bm.verts)
                hi_ax = max(v.co[ax] for v in bm.verts)
                size = (hi_ax - lo_ax) * o.matrix_world.to_scale()[ax]
                k = max(3, min(24, int(size / 0.33)))
                no = Vector((1.0, 0.0, 0.0)) if ax == 0 else Vector((0.0, 1.0, 0.0))
                for j in range(1, k + 1):
                    co = Vector((0.0, 0.0, 0.0))
                    co[ax] = lo_ax + (hi_ax - lo_ax) * j / (k + 1)
                    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=no)
            bm.to_mesh(me)
            bm.free()
        if me.shape_keys is None:
            o.shape_key_add(name="Basis", from_mix=False)
        kb = o.shape_key_add(name="sink", from_mix=False)
        omw = o.matrix_world
        to_local = omw.inverted().to_3x3()
        zs = [(omw @ v.co).z for v in me.vertices]
        z0, z1 = min(zs), max(zs)
        for v, z in zip(me.vertices, zs):
            p = inv @ (omw @ v.co)
            r2 = ((p.x - sit.x) / rx) ** 2 + ((p.y - sit.y) / ry) ** 2
            if r2 >= 1.0:
                continue
            fall = (1.0 - r2) ** 2
            up = (z - z0) / max(1e-6, z1 - z0)  # the top gives, the underside stays on the frame
            kb.data[v.index].co = v.co + to_local @ Vector((0, 0, -SINK_DEPTH * fall * up))
        a, b = f0 + int(n * 0.15), f0 + int(n * 0.8)  # slowly: it takes the weight
        for f, v in ((1, 0.0), (a, 0.0), (b, 1.0)):
            kb.value = v
            kb.keyframe_insert("value", frame=max(1, f))
    if not dented:
        return f"{oid}: the hollow at the foot reaches none of its soft parts"
    _, top = _box_local(dented, inv)
    _dents[oid] = (frame @ Vector((sit.x, sit.y, top.z)), (rot @ Vector((0.0, toward, 0.0))).normalized(), max(rx, ry))
    return f"{oid}: the mattress sinks at the foot, frames {f0 + int(n * 0.15)}-{f0 + int(n * 0.8)}, and stays sunk"


# ----------------------------------------------------------------------------- a character seen only as a shadow
def _bed_ends(place):
    """(foot centre on the floor, the way out from the foot) of the place's first bed, or None."""
    beds = getattr(place, "BEDS", [])
    if not beds:
        return None
    root = getattr(place, "things", {}).get(beds[0].get("thing"))
    if root is None:
        return None
    bpy.context.view_layer.update()
    mw = root.matrix_world
    rot = mw.to_3x3().normalized()
    frame = Matrix.Translation(mw.translation) @ rot.to_4x4()
    lo, hi = _box_local(_meshes(root), frame.inverted())
    cx = (lo.x + hi.x) / 2
    ends = [frame @ Vector((cx, lo.y, 0.0)), frame @ Vector((cx, hi.y, 0.0))]
    head = next((o for o in _meshes(root) if "headboard" in _base(o)), None)
    if head is not None:
        hc = sum((head.matrix_world @ Vector(c) for c in head.bound_box), Vector()) / 8
        ends.sort(key=lambda e: -(Vector((e.x, e.y)) - Vector((hc.x, hc.y))).length)  # the foot: away from the headboard
    else:
        ends.reverse()  # the kit's beds: the head at -y, the foot at +y
    foot = ends[0]
    out = foot - ends[1]
    out.z = 0
    return Vector((foot.x, foot.y, mw.translation.z)), out.normalized()


def _path(shot, place):
    """(start, end, rz) of the shadow's owner: from inside the door to the foot of the bed, or standing at the foot."""
    doors = getattr(place, "DOORS", [])
    bed = _bed_ends(place)
    if not doors or not bed:
        return None
    foot, out = bed
    door = doors[0]
    stand = foot + out * 1.7  # at the foot of the bed, clear of it
    stand.z = foot.z
    start = Vector(door["front"])  # just inside the door, out of the light's own glare
    start.z = stand.z
    d = foot - stand
    rz = math.atan2(-d.x, d.y)  # facing the bed
    if (shot.get("shadow") or {}).get("move") == "still":
        return stand, stand, rz
    # coming on: a few steps straight in from the door, so the shadow slides and grows across the open floor (the further
    # from the light, the longer). Toward the bed, its shadow fell on the dark blanket and read as a blot
    inward = Vector(door["front"]) - Vector(door["sill"])
    inward.z = 0
    inward.normalize()
    end = start + inward * 3.0
    return start, end, math.atan2(-inward.x, inward.y)


def stage_shadow(shot, place, avatars):
    """{who: (where they stand as the shot starts, facing, False)}: render.stage's form, so they're posed like anyone
    in the shot (the camera doesn't see them). Empty when the shot has no shadow or the place can't stage one."""
    sh = shot.get("shadow") or {}
    who = sh.get("who")
    if who not in avatars:
        return {}
    got = _path(shot, place)
    if not got:
        print(f"MOTION shot {shot['index']}: no door and bed to stage {who}'s shadow between", flush=True)
        return {}
    start, end, rz = got
    _paths[shot["index"]] = (who, start, end, rz)
    return {who: (start, rz, False)}


def _walk_t(i, n):
    """How far along its path the shadow's owner is at frame i of the shot (0..1): a slow start, a slow stop."""
    return _ease(0.1 + 0.85 * i / max(1, n - 1)) if n > 1 else 1.0


def shadow_pose(shot, cid, i, n, pose, scale, fps):
    """The body of a character seen only as their shadow, frame i of the shot (render.py's pose for that frame, changed
    in place): the arms held out from the body, so the shadow has arms and not a block with a head, and walking legs
    while it comes on (the stride follows the distance, as acting.walk's does). Returns the body's bob. 0 and nothing
    changed outside its shadow shots. The first try (arms hanging, gliding) read as a dark shape, not a person."""
    got = _paths.get(shot["index"])
    if not got or got[0] != cid:
        return 0.0
    import acting
    _who, start, end, _rz = got
    length = (end - start).length
    bob = 0.0
    if length > 0.01:
        stride = 1.3 * scale
        dist = length * (_walk_t(i, n) - _walk_t(0, n))
        speed = length * abs(_walk_t(min(n - 1, i + 1), n) - _walk_t(max(0, i - 1), n)) / 2 * fps
        bob = acting.walk(pose, dist / stride * math.pi, min(1.0, speed / (1.8 * scale))) * scale
        out, fwd = 38, 22
    else:
        out, fwd = 30, 10
        acting._add(pose, "Head", dy=9)  # head a little on one side: wrong, watching
    acting._add(pose, "Upperarm.L", dx=fwd, dz=out)
    acting._add(pose, "Upperarm.R", dx=fwd, dz=-out)
    acting._add(pose, "Lowerarm.L", dx=16)
    acting._add(pose, "Lowerarm.R", dx=16)
    return bob


def _shadow_light(place, height):
    pid = getattr(place, "id", "place")
    if pid in _lights:
        return _lights[pid]
    doors = getattr(place, "DOORS", [])
    bed = _bed_ends(place)
    door = doors[0]
    foot, out = bed
    # in the doorway, in front of the shut leaf (the spot faces into the room: the leaf behind it stays dark)
    sill, front = Vector(door["sill"]), Vector(door["front"])
    inward = front - sill
    inward.z = 0
    at = sill + inward.normalized() * 1.3  # clear of the wall and its trim (at 0.6 it lit nothing)
    room = getattr(place, "ROOM", {})
    top = room.get("wall_h", 30.0) - 0.6
    # well above their head: the shadow is longer than they are, and still a person's shape. Just above the head (the
    # first try) stretched it to a smear three times the room's length
    at.z = foot.z + min(top - foot.z, height * 1.75)
    ld = bpy.data.lights.new(f"shadow_light_{pid}", "SPOT")
    ld.energy, ld.color = 0.0, LIGHT_COLOR
    ld.spot_size, ld.spot_blend = math.radians(95), 0.55
    ld.shadow_soft_size = 0.12  # a crisp silhouette
    try:
        ld.use_custom_distance, ld.cutoff_distance = True, 60.0
    except AttributeError:
        pass
    ob = bpy.data.objects.new(f"shadow_light_{pid}", ld)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = at
    aim = (foot + out * 2.5) - at
    aim.z = min(aim.z, -0.6 * Vector((aim.x, aim.y)).length)  # down onto the floor where the shadow falls
    ob.rotation_euler = aim.to_track_quat("-Z", "Y").to_euler()
    ob["height"] = height
    _lights[pid] = ob
    return ob


def _key_visible_camera(av, frame, seen):
    for o in [av.arm, *av.arm.children_recursive]:
        if o.type in ("MESH", "CURVE"):
            o.visible_camera = seen
            o.keyframe_insert("visible_camera", frame=frame)
            fc = o.animation_data.action if o.animation_data else None
            for curve in _fcurves(fc):
                if curve.data_path == "visible_camera":
                    for kp in curve.keyframe_points:
                        kp.interpolation = "CONSTANT"


def _fcurves(action):
    if action is None:
        return []
    if hasattr(action, "fcurves") and len(getattr(action, "fcurves", [])):
        return list(action.fcurves)
    out = []
    for layer in getattr(action, "layers", []):
        for strip in layer.strips:
            for bag in getattr(strip, "channelbags", []):
                out += list(bag.fcurves)
    return out


def key_all(shots, where, avatars, fps, height):
    """Keys every object move and shadow of the film. shots: render's flat shots (index, f0, n, ...); where: shot index
    -> its place; height(av): a character's standing height. Returns what it did, for the log."""
    log = []
    doors_of = lambda pl: getattr(pl, "DOORS", [])  # noqa: E731
    bolts = {}
    for shot in shots:
        place = where[shot["index"]]
        for oid, move in (shot.get("object_moves") or {}).items():
            if move == "handle-turn":
                log.append(f"shot {shot['index']}: " + _turn_knob(place, oid, shot["f0"], shot["n"], doors_of(place)))
            elif move in ("bolt-lock", "bolt-unlock", "bolt-check"):
                hand = avatars.get(shot.get("hand")) if shot.get("shot") == "detail" else None
                bolts.setdefault((id(place), oid), (place, []))[1].append((shot["f0"], shot["n"], move, hand,
                                                                           int(shot.get("checks") or 1)))
            elif move == "sink":
                doors = doors_of(place)
                log.append(f"shot {shot['index']}: " + _sink_bed(place, oid, shot["f0"], shot["n"],
                                                                   Vector(doors[0]["sill"]) if doors else None))
                if oid in _dents:
                    _sinking[shot["index"]] = oid
    for (_pid, oid), (place, moves) in bolts.items():
        log += _slide_bolt(place, oid, moves)
    # shadows: the figure walks (or stands), unseen; its light is on for the shot only
    owners = {p[0] for p in _paths.values()}
    for cid in owners:
        av = avatars[cid]
        for shot in shots:
            _key_visible_camera(av, shot["f0"], _paths.get(shot["index"], (None,))[0] != cid)
    lit = {}  # shot index -> the light that throws its shadow
    for shot in shots:
        got = _paths.get(shot["index"])
        if got:
            lit[shot["index"]] = _shadow_light(where[shot["index"]], height(avatars[got[0]]))
        elif shot["index"] in _sinking and doors_of(where[shot["index"]]) and avatars:
            # the light from the door, low across the bed, the room dim: the hollow's far side lit, its near side in
            # shade. Lit flat by the room, the dark covers showed no hollow at all (2026-12-15)
            lit[shot["index"]] = _shadow_light(where[shot["index"]], max(height(av) for av in avatars.values()))
    for lamp in set(lit.values()):  # on in its shadow shots only, switched at the cuts
        for shot in shots:
            lamp.data.energy = LIGHT_ENERGY if lit.get(shot["index"]) == lamp else 0.0
            lamp.data.keyframe_insert("energy", frame=shot["f0"])
        _constant(lamp.data, "energy")
    for shot in shots:  # aimed, in each shot, at the floor where its shadow falls (or at the bed's hollow)
        got = _paths.get(shot["index"])
        lamp = lit.get(shot["index"])
        if lamp is None:
            continue
        if got:
            _who, start, end, _rz = got
            away = end - lamp.location
            away.z = 0
            spot = end + away.normalized() * 4.0
            spot.z = end.z
        else:
            spot = _dents[_sinking[shot["index"]]][0]
        lamp.rotation_euler = (spot - lamp.location).to_track_quat("-Z", "Y").to_euler()
        lamp.keyframe_insert("rotation_euler", frame=shot["f0"])
        _constant(lamp, "rotation_euler")
    log += _dim_rooms(shots, where, lit)
    for shot in shots:
        got = _paths.get(shot["index"])
        f0, n = shot["f0"], shot["n"]
        if not got:
            continue
        who, start, end, rz = got
        av = avatars[who]
        # the walk: the staged spot (already keyed every frame, with the pose's own small shifts) moved along the path
        arm = av.arm
        curves = {c.array_index: c for c in _fcurves(arm.animation_data.action if arm.animation_data else None) if c.data_path == "location"}
        if len(curves) == 3 and (end - start).length > 0.01:
            for i in range(n):
                f = f0 + i
                t = _walk_t(i, n)
                base =Vector([curves[k].evaluate(f) for k in range(3)])
                arm.location = base + (start.lerp(end, t) - start)
                arm.keyframe_insert("location", frame=f)
        step = "comes from the door toward the foot of the bed" if (end - start).length > 0.01 else "stands at the foot of the bed"
        log.append(f"shot {shot['index']}: {who} is a shadow only: {step}, lit from the door")
    return log


def _energy_at(light, f):
    ad = light.data.animation_data
    for c in _fcurves(ad.action if ad else None):
        if c.data_path == "energy":
            return c.evaluate(f)
    return light.data.energy


def _dim_rooms(shots, where, lit):
    """The place's own lights at ROOM_DIM in its shadow shots (the hall's lamp and the shadow's light aside), as they
    were before and after. Every value is read before any key is set, so two shadow shots in a row stay dim."""
    keys = []  # (light, frame, value, dim?)
    for shot in shots:
        if shot["index"] not in lit:
            continue
        f0, n = shot["f0"], shot["n"]
        for ob in getattr(where[shot["index"]], "lights", []):
            if ob.type != "LIGHT" or ob == lit[shot["index"]] or any(k in ob.name for k in ("hall_lamp", "porch", "lightning")):
                continue
            v0 = _energy_at(ob, f0)
            if f0 > 1:
                keys.append((ob, f0 - 1, _energy_at(ob, f0 - 1), False))
            keys.append((ob, f0 + n, _energy_at(ob, f0 + n), False))
            keys.append((ob, f0, v0 * ROOM_DIM, True))
            keys.append((ob, f0 + n - 1, _energy_at(ob, f0 + n - 1) * ROOM_DIM, True))
    for ob, f, v, _dim in sorted(keys, key=lambda k: k[3]):  # the dimmed keys last: they win where two shots meet
        ob.data.energy = v
        ob.data.keyframe_insert("energy", frame=f)
    done = {k[0] for k in keys}
    for ob in done:
        frames = {k[1] for k in keys if k[0] == ob}
        ad = ob.data.animation_data
        for c in _fcurves(ad.action if ad else None):
            if c.data_path == "energy":
                for kp in c.keyframe_points:
                    if int(round(kp.co.x)) in frames:
                        kp.interpolation = "CONSTANT"
    return [f"the room's own lights at {int(ROOM_DIM * 100)}% in the shots lit from the door ({len(done)} lights)"] if done else []


# ----------------------------------------------------------------------------- the camera of a shadow shot
def _shadow_head(lamp, feet):
    """Where the head of the shadow of someone standing at feet falls: away from the lamp, the longer the further they
    are from it and the nearer their height is to the lamp's."""
    h, lz = lamp["height"], lamp.location.z - feet.z
    away = feet - lamp.location
    away.z = 0
    if away.length < 0.05:
        return feet.copy()
    return feet + away.normalized() * min(16.0, away.length * h / max(0.3, lz - h))


def _bed_points(place):
    beds = getattr(place, "BEDS", [])
    root = getattr(place, "things", {}).get(beds[0].get("thing")) if beds else None
    if root is None:
        return []
    return [o.matrix_world @ Vector(c) for o in _meshes(root) for c in o.bound_box]


_TAN_V = math.tan(math.radians(26.0))  # half the picture's height (a 52 degree lens), and its width (9:16)
_TAN_H = _TAN_V * 9.0 / 16.0


def _outside(pos, c, pts, room=0.9):
    """How many of pts a camera at pos aimed at c leaves out of the picture (or behind it); room: the part of the
    picture they must stay inside."""
    f = c - pos
    if f.length < 1e-6:
        return len(pts)
    f.normalize()
    r = f.cross(Vector((0.0, 0.0, 1.0)))
    r = r.normalized() if r.length > 1e-6 else Vector((1.0, 0.0, 0.0))
    u = r.cross(f)
    out = 0
    for p in pts:
        v = p - pos
        zc = v.dot(f)
        if zc <= 0.05 or abs(v.dot(r) / zc) > _TAN_H * room or abs(v.dot(u) / zc) > _TAN_V * room:
            out += 1
    return out


def _pillows(place):
    """The corners of the first bed's pillows: where the sleeper's face is."""
    beds = getattr(place, "BEDS", [])
    root = getattr(place, "things", {}).get(beds[0].get("thing")) if beds else None
    if root is None:
        return []
    return [o.matrix_world @ Vector(c) for o in _meshes(root) if "pillow" in _base(o) for c in o.bound_box]


def _film_sink(shot, place, n, fit, clamp):
    """Per-frame (pos, target, up) for a shot of a bed sinking: high, from beyond its foot, looking up the bed, so the
    hollow is near and the sleeper's face beyond it. From the side, framed on the sleeper (the plan's own high angle),
    the foot of the bed was out of the picture and nothing was seen to sink (2026-12-15)."""
    oid = _sinking.get(shot["index"])
    pts = _bed_points(place) if oid else []
    if not pts:
        return None
    centre, foot, reach = _dents[oid]
    # the top of the bed only (its legs and the floor under it made the bed small in the picture, the floor half of it)
    pts = [p for p in pts if p.z > centre.z - 0.8] or pts
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    c = (lo + hi) / 2
    c.z = centre.z
    off = centre - c
    side = 1.0 if foot.x * off.y - foot.y * off.x > 0 else -1.0  # the hollow's side: the camera leans that way
    across = Vector((-foot.y, foot.x, 0.0)) * reach * 0.8
    hollow = [centre + foot * reach * 0.8, centre - foot * reach * 0.8, centre + across, centre - across]
    pillows = _pillows(place)
    back = math.atan2(foot.y, foot.x)
    z = Vector((0, 0, 1))
    best = None
    for k, de in enumerate((55, 62, 48, 70)):  # high: from low at the foot, the soles of the feet hid the face
        for da in (15, 0, 30, -15, 45):
            a, e = back + side * math.radians(da), math.radians(de)
            fwd = Vector((-math.cos(a) * math.cos(e), -math.sin(a) * math.cos(e), -math.sin(e)))
            d = fit(pts, c, fwd, z, 1.1)  # room for the slow push in
            pos = c - fwd * d
            end = clamp(c - fwd * d * 0.96)
            # the sleeper's pillow and the hollow in the picture to the end, pushed in and kept inside the room
            score = ((clamp(pos.copy()) - pos).length * 4 + k * 0.3 + abs(da - 15) * 0.01 + (0.3 if da < 0 else 0.0)
                     + 6 * _outside(end, c, pillows) / max(1, len(pillows)) + 6 * _outside(end, c, hollow) / 4)
            if best is None or score < best[0]:
                best = (score, fwd, d)
    _score, fwd, d = best
    return [(clamp(c - fwd * d * (1.0 - 0.04 * _ease(i / max(1, n - 1)))), c.copy(), z.copy()) for i in range(n)]


def film(shot, place, n, fit, clamp):
    """Per-frame (pos, target, up) for a shadow shot: high, from behind the shadow's feet, looking along it, so the
    shadow lies up the picture from their feet to its head, and the bed with its sleeper in it. Of a few angles, the
    one that frames all that from inside the room. A shot of a bed sinking: _film_sink. None for any other shot."""
    if shot["index"] in _sinking and shot["index"] not in _paths:
        return _film_sink(shot, place, n, fit, clamp)
    got = _paths.get(shot["index"])
    lamp = _lights.get(getattr(place, "id", "place"))
    if not got or lamp is None or not lamp.get("height"):
        return None
    _who, start, end, _rz = got
    z = Vector((0, 0, 1))
    heads = [_shadow_head(lamp, p) for p in (start, end)]
    pts = [start, end, *heads] + _bed_points(place)
    for feet, head in zip((start, end), heads):  # its width: shoulders and arms, about half its height across
        side = head - feet
        side = Vector((-side.y, side.x, 0.0))
        if side.length > 0.01:
            side = side.normalized() * lamp["height"] * 0.3
            pts += [feet.lerp(head, 0.75) + side, feet.lerp(head, 0.75) - side]
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    c = (lo + hi) / 2
    c.z = start.z + 1.0
    u = heads[1] - end
    u.z = 0
    if u.length < 0.01:
        u = end - lamp.location
        u.z = 0
    back = math.atan2(u.y, u.x)
    best = None
    # from behind its feet first, looking along it, steep: the shadow lies up the picture, head at the top, arms out,
    # as a person lying on the floor. From beyond its head (the first camera) it came at the lens, its head a big blot
    pillows = _pillows(place)
    shade = [start, end, *heads]
    # (and, wherever the room's walls pushed the camera in, the sleeper's pillow kept in the picture to the end of the
    # push: pushed in against a wall, the first camera cut the sleeper's face at the edge of the picture)
    for behind, extra in ((math.pi, 0.0), (math.pi / 2, 0.8), (-math.pi / 2, 0.8), (0.0, 1.2)):
        for k, de in enumerate((66, 58, 74, 50, 80)):  # steep: the shadow reads on the floor
            for da in (0, 20, -20, 35, -35, 50, -50):
                a, e = back + behind + math.radians(da), math.radians(de)
                fwd = Vector((-math.cos(a) * math.cos(e), -math.sin(a) * math.cos(e), -math.sin(e)))
                d = fit(pts, c, fwd, z, 1.1)  # room for the slow push in
                pos = c - fwd * d
                end_at = clamp(c - fwd * d * 0.95)
                score = ((clamp(pos.copy()) - pos).length * 4 + k * 0.3 + abs(da) * 0.01 + extra
                         + 6 * _outside(end_at, c, pillows) / max(1, len(pillows)) + 3 * _outside(end_at, c, shade) / len(shade))
                if best is None or score < best[0]:
                    best = (score, fwd, d)
    _score, fwd, d = best
    frames = []
    for i in range(n):
        q = _ease(i / max(1, n - 1))
        frames.append((clamp(c - fwd * d * (1.0 - 0.05 * q)), c.copy(), z.copy()))
    return frames
