"""Visual QA for a built scene. Mandatory before a full render (render.py calls run()).

Checks, sampled through every shot:
  clipping   a character's hand/foot/head (or a hard part) visibly pokes through set geometry,
             or two characters pass through each other
  solid      furniture, decorations and props pass into each other (checked once for the set, every
             sampled frame for props), or a prop passes into a character (a held phone may touch the hand)
  flicker    two surfaces lie on top of each other facing the same way (z-fighting: they shimmer)
  face       the focus character's face is blocked or off screen in a shot about them
  void       the camera sees past the edge of the set (empty background)
  camera     the camera is inside or right against geometry
  safe-zone  the focus character's face sits in YouTube's bottom 20% / right 12%
  framing    someone in a view of the place (establishing) is out of the picture
  detached   a part on a bone (head, hat, shoe, held thing) sits away from that bone

Errors block the render. Warnings are listed on the review page.
Standalone: blender --background scene.blend --python src/blender/check.py -- --story ... --timeline ... --out report.json
"""

import json
import math
import os
import re
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
from mathutils.bvhtree import BVHTree

# Soft "cover" objects a resting body may sink into, and which body parts may do so.
COVERS = {
    "blanket": {"Hips", "Lowertorso", "Uppertorso", "Upperleg", "Lowerleg", "Upperarm", "Lowerarm"},
    "fold": {"Hips", "Lowertorso", "Uppertorso", "Upperleg", "Lowerleg", "Upperarm", "Lowerarm"},
    "mattress": {"Hips", "Lowertorso", "Uppertorso", "Upperleg", "Lowerleg", "Upperarm", "Lowerarm", "Head", "Foot", "Hand"},
    "pillow": {"Head", "Uppertorso", "Upperarm", "Lowertorso", "Hips"},  # leaning back against it
    # the furniture bed's covers (furniture.py): its duvet is a blanket; its sheet is the fold turned down at the chin,
    # where a head lying on the pillow rests (every bed shot of "The Uninvited Guest", 2026-12-14: "head passes through")
    "duvet": {"Hips", "Lowertorso", "Uppertorso", "Upperleg", "Lowerleg", "Upperarm", "Lowerarm"},
    "sheet": {"Head", "Uppertorso", "Lowertorso", "Upperarm", "Lowerarm", "Hips"},
    "rug": {"Foot", "Lowerleg"},  # shoes rest on the rug / floor; real sinking is caught by FLOOR_TOLERANCE
    "ground": {"Foot", "Lowerleg"},  # grass, sand, a cave floor
    "plank": {"Foot", "Lowerleg"},
}
IGNORE_PREFIX = ("phone_", "sneakers_", "photo_", "star", "moon", "window_sky", "lamp_shade", "fx_")  # (character test)
DECALS = ("star", "moon", "window_sky", "photo_", "sky_", "fx_")  # fx_: fire, smoke, snow (light, never solid)  # flat light-only shapes behind glass: never solid
PROP_ROOTS = ("phone_", "sneakers_loose")
CONTACT = 0.025  # resting contact: two solids may meet this deep (invisible at 1080p)
HOSTS = {"wall": 9e9, "ceiling": 9e9, "plank": 0.08, "floor": 0.08, "rug": 0.08, "ground": 9e9, "shell": 9e9, "water": 9e9}  # rocks and plants sit into terrain  # fixtures sit into walls; feet of things into the floor
SOFT = {"blanket": 0.3, "fold": 0.3, "pillow": 0.2, "mattress": 0.12, "cushion": 0.2, "beanbag": 0.3}  # props resting on soft things
FLICKER_GAP = 0.002  # same-facing surfaces closer than this shimmer
GRIP_GAP = 0.03  # a hand this far from what it holds (about 1 cm, surface to surface) is visibly not touching it
GRIP_DEPTH = 0.1  # a hand pressed this far into what it holds (about 3.5 cm) is passing through it
BONES = ("Head", "Uppertorso", "Lowertorso", "Hips", "Upperarm", "Lowerarm", "Hand", "Upperleg", "Lowerleg", "Foot")
SAMPLE_EVERY = 2


HAND_BONES = ("Hand", "Thumb", "Pointer", "Middle", "Pinkie", "Finger", "Fist")
FOOT_BONES = ("Foot", "Toe")
BODY_PREFIX = BONES + HAND_BONES + FOOT_BONES
FLOOR_TOLERANCE = 0.08  # a point lower than this below the floor is a sinking foot


def _bone_family(name):
    if name.startswith(HAND_BONES):
        return "Hand"
    if name.startswith(FOOT_BONES):
        return "Foot"
    for b in BONES:
        if name.startswith(b):
            return b
    return name


def _world_mesh_bvh(ob, depsgraph):
    """A mesh as it is this frame, in the world: (BVH, (lo, hi) box, (verts, polys)). Read in one go (numpy): a vertex
    at a time it was a fifth of a five-town video's check (218 s, 2026-12-14). The points are single precision, as
    Vectors keep them."""
    import numpy as np
    ev = ob.evaluated_get(depsgraph)
    me = ev.to_mesh()
    nv, npo = len(me.vertices), len(me.polygons)
    if not nv or not npo:
        ev.to_mesh_clear()
        return None, None, None
    co = np.empty(nv * 3, dtype=np.float32)
    me.vertices.foreach_get("co", co)
    tot = np.empty(npo, dtype=np.int32)
    me.polygons.foreach_get("loop_total", tot)
    start = np.empty(npo, dtype=np.int32)
    me.polygons.foreach_get("loop_start", start)
    vi = np.empty(len(me.loops), dtype=np.int32)
    me.loops.foreach_get("vertex_index", vi)
    mw = np.array(ev.matrix_world, dtype=np.float64)
    ev.to_mesh_clear()
    pts = (co.reshape(-1, 3).astype(np.float64) @ mw[:3, :3].T + mw[:3, 3]).astype(np.float32)
    verts = [Vector(c) for c in pts.tolist()]
    k = int(tot[0])
    if (tot == k).all() and (start == np.arange(npo) * k).all():  # all triangles or all quads, in order (most meshes)
        polys = list(map(tuple, vi.reshape(-1, k).tolist()))
    else:
        polys = [tuple(vi[a:a + n].tolist()) for a, n in zip(start.tolist(), tot.tolist())]
    lo, hi = Vector(pts.min(axis=0).tolist()), Vector(pts.max(axis=0).tolist())
    return BVHTree.FromPolygons(verts, polys), (lo, hi), (verts, polys)


def _aabb_hit(a, b, pad=0.0):
    return all(a[0][i] - pad <= b[1][i] and b[0][i] - pad <= a[1][i] for i in range(3))


class _Boxes:
    """Many named things at once, [(name, (bvh, (lo, hi), ...))]: the ones whose box touches a box, in one numpy step
    (a Python _aabb_hit for every set object, every part and frame, was 118 million tests and a third of a five-town
    video's check, 2026-12-14). The same test as _aabb_hit, in the same order."""

    def __init__(self, items):
        import numpy as np
        self.items = list(items)
        n = len(self.items)
        self.lo = np.array([tuple(it[1][1][0]) for it in self.items], dtype=np.float64).reshape(n, 3)
        self.hi = np.array([tuple(it[1][1][1]) for it in self.items], dtype=np.float64).reshape(n, 3)

    def touching(self, box, pad=0.0):
        import numpy as np
        if not self.items:
            return []
        lo, hi = np.array(tuple(box[0]), dtype=np.float64), np.array(tuple(box[1]), dtype=np.float64)
        hit = ((self.lo - pad <= hi) & (lo - pad <= self.hi)).all(axis=1)
        return [self.items[i] for i in np.flatnonzero(hit).tolist()]


def _union(boxes):
    """The box round several boxes."""
    return (Vector([min(b[0][i] for b in boxes) for i in range(3)]), Vector([max(b[1][i] for b in boxes) for i in range(3)]))


def _characters():
    """{id: {"arm": armature, "parts": [mesh objects incl. hair/accessories]}}"""
    out = {}
    for col in bpy.data.collections:
        if not col.name.startswith("avatar_"):
            continue
        cid = col.name[len("avatar_"):]
        arm = next((o for o in col.objects if o.type == "ARMATURE"), None)
        parts = [o for o in col.all_objects if o.type == "MESH" and not o.hide_render and not o.name.startswith("fx_")
                 and not any(c.hide_render for c in o.users_collection)]
        out[cid] = {"arm": arm, "parts": parts}
    return out


def _nearest_bone(arm, p):
    best, bd = "?", 1e9
    mw = arm.matrix_world
    for pb in arm.pose.bones:
        if not pb.bone.use_deform or not pb.name.startswith(BODY_PREFIX):
            continue
        a, b = mw @ pb.head, mw @ pb.tail
        ab = b - a
        t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-9)))
        d = (a + ab * t - p).length
        if d < bd:
            best, bd = pb.name, d
    return _bone_family(best)


def _nearest_side(arm, p):
    """' (left)' / ' (right)' from the character's point of view; .R bones sit on the rig's +X side."""
    local = arm.matrix_world.inverted() @ p
    if abs(local.x) < 0.3:
        return ""
    return " (right)" if local.x > 0 else " (left)"


def _visible(scene, depsgraph, cam, p, owner_names):
    """True if point p is in view and the first thing the camera ray hits belongs to the owner."""
    co = world_to_camera_view(scene, cam, p)
    if co.z <= 0 or not (0.0 <= co.x <= 1.0 and 0.0 <= co.y <= 1.0):
        return False, co
    origin = cam.matrix_world.translation
    d = p - origin
    for _ in range(8):  # snowflakes, sparks and smoke puffs don't hide a face: look past them
        hit, loc, _n, _i, ob, _m = scene.ray_cast(depsgraph, origin, d.normalized(), distance=d.length + 0.05)
        # ...nor does a figure the camera can't see (motion.py: seen only as its shadow), though rays still hit it
        if not (hit and (ob.name.startswith("fx_") or not ob.visible_camera)):
            break
        origin = loc + d.normalized() * 0.01
        d = p - origin
    if not hit:
        return True, co
    # 0.2: the body's own surface, or the set surface right where the body is cut off by it (the cut line shows)
    return (ob.name in owner_names) or (loc - p).length < 0.2, co


def _assembly(name):
    """Parts of one modelled thing may interlock: 'bed0_frame' + 'bed0_mattress' -> 'bed0',
    'sneakers_loose_0_body' -> 'sneakers_loose_0' (each shoe is its own thing), 'phone_held_scr' -> 'phone'."""
    tok = name.split("_")
    for i, t in enumerate(tok):
        if t.isdigit() or (t.lstrip("-").isdigit()):
            return "_".join(tok[:i + 1])
    return tok[0]


def _kind(name, table):
    return next((k for k in table if name.startswith(k) or f"_{k}" in name), None)


def _eps(p, base):
    """A step that still moves a point at p: places sit thousands of units from the origin (builder.SPACING), where
    single-precision coordinates are half a millimetre apart and a 1e-4 step does nothing (the ray then counted the
    same face over and over, and window frames set in their walls read as shimmering, 2026-12-03)."""
    return max(base, max(abs(p.x), abs(p.y), abs(p.z)) * 2e-6)


RAYS = [Vector(v).normalized() for v in ((0.137, 0.291, 0.947), (-0.613, 0.177, 0.770), (0.411, -0.825, 0.388))]


def _crossings(bvh, p, d):
    o, n = p.copy(), 0
    for _ in range(32):
        hit, _nrm, _i, dist = bvh.ray_cast(o, d)
        if hit is None:
            break
        n += 1
        o = hit + d * _eps(hit, 1e-4)
    return n


def _inside(bvh, p):
    """Point inside a closed mesh: count crossings along skew rays (works whatever the normals). Three rays, the
    majority wins: one ray grazing an edge can count it twice (far from the origin, edges are fuzzy)."""
    return sum(_crossings(bvh, p, d) % 2 for d in RAYS) >= 2


def _depth(geo_a, bvh_b, polys_a):
    """How deep A goes into B: A's vertices plus points on A's faces that touch B, measured to B's surface."""
    verts, polys = geo_a
    pts = list(verts)
    for pi in polys_a:
        poly = polys[pi]
        c = sum((verts[v] for v in poly), Vector()) / len(poly)
        pts.append(c)
        pts += [c.lerp(verts[v], 0.6) for v in poly]
    best = 0.0
    for p in pts:
        loc, _n, _i, dist = bvh_b.find_nearest(p)
        if loc is not None and dist > best and _inside(bvh_b, p):
            best = dist
    return best


_CLOSED = {}


def _closed(geo):
    """Whether a mesh is closed (every edge shared by exactly two faces). Only a closed mesh has an inside: counting
    ray crossings against an open one (a tree's canopy with its cut leaves, a single sheet) puts whatever stands under
    it 'inside' it. Crates beside a street tree read as 7.7 deep in the tree that way (2026-12-12)."""
    key = id(geo)
    hit = _CLOSED.get(key)
    if hit is not None and hit[0] is geo:
        return hit[1]
    count = {}
    for poly in geo[1]:
        n = len(poly)
        for k in range(n):
            e = (poly[k], poly[(k + 1) % n])
            e = e if e[0] < e[1] else (e[1], e[0])
            count[e] = count.get(e, 0) + 1
    closed = bool(count) and all(c == 2 for c in count.values())
    _CLOSED[key] = (geo, closed)
    return closed


def penetration(a, b):
    """a, b: (bvh, box, geo). Depth of the worst overlap between two solids, 0 if they only touch. Depth into a mesh
    is measured only when that mesh is closed (see _closed); when neither is closed both are measured, as before."""
    if not (a[0] and b[0]) or not _aabb_hit(a[1], b[1]):
        return 0.0
    a_in_b, b_in_a = _closed(b[2]), _closed(a[2])
    if not (a_in_b or b_in_a):
        a_in_b = b_in_a = True
    pairs = a[0].overlap(b[0])
    if not pairs:  # no crossing surfaces: one could still sit wholly inside the other
        best = 0.0
        if a_in_b:
            ca = sum(a[2][0][:8], Vector()) / min(8, len(a[2][0]))
            best = max(best, _depth(a[2], b[0], []) if _inside(b[0], ca) else 0.0)
        if b_in_a:
            cb = sum(b[2][0][:8], Vector()) / min(8, len(b[2][0]))
            best = max(best, _depth(b[2], a[0], []) if _inside(a[0], cb) else 0.0)
        return best
    return max(_depth(a[2], b[0], sorted({i for i, _ in pairs})[:200]) if a_in_b else 0.0,
               _depth(b[2], a[0], sorted({j for _, j in pairs})[:200]) if b_in_a else 0.0)


def flicker(a, b, ground=None):
    """Point on a face of A lying on a face of B (within FLICKER_GAP) with both facing the same way. ground: "a" or "b"
    when that one is a ground (a street, a plaza, terrain): those are merged from overlapping pieces, so counting ray
    crossings can't tell their outside; a flat ground is seen from above, so its outward side there is up."""
    if not (a[0] and b[0]) or not _aabb_hit(a[1], b[1], FLICKER_GAP):
        return None
    verts, polys = a[2]
    for poly in polys:
        pv = [verts[v] for v in poly]
        if len(pv) < 3:
            continue
        na = (pv[1] - pv[0]).cross(pv[2] - pv[0])
        if na.length < 1e-6:
            continue
        na.normalize()
        c = sum(pv, Vector()) / len(pv)
        for p in [c] + [c.lerp(v, 0.7) for v in pv]:
            loc, nb, _i, dist = b[0].find_nearest(p, FLICKER_GAP)
            if loc is None or nb is None or abs(na.dot(nb)) < 0.995:
                continue
            # outward normals from the shapes themselves (face winding can't be trusted): back-to-back
            # contact is hidden and fine; the same outward direction means both surfaces are seen together
            if ground == "a" and abs(na.z) > 0.9:
                oa = na if na.z > 0 else -na
            else:
                oa = na if not _inside(a[0], p + na * _eps(p, 1e-3)) else -na
            if ground == "b" and abs(nb.z) > 0.9:
                ob = nb if nb.z > 0 else -nb
            else:
                ob = nb if not _inside(b[0], loc + nb * _eps(loc, 1e-3)) else -nb
            if oa.dot(ob) > 0.995:
                return p
    return None


def solid_issues(named, trusted=()):
    """named: {object name: (bvh, box, geo)} for solids that don't move. Returns [(a, b, kind, depth)]. trusted: names
    whose pairs among themselves are checked where they're built (a town: town.py, part by part, unmerged)."""
    out = []
    names = sorted(named)
    trusted = set(trusted)
    for i, an in enumerate(names):
        for bn in names[i + 1:]:
            if an in trusted and bn in trusted:
                continue
            A, B = named[an], named[bn]
            if not _aabb_hit(A[1], B[1], FLICKER_GAP):
                continue
            if _assembly(an) != _assembly(bn):  # parts of one thing may interlock; separate things may not
                host = max(HOSTS.get(_kind(an, HOSTS) or "", 0), HOSTS.get(_kind(bn, HOSTS) or "", 0))
                d = penetration(A, B)
                if d > max(CONTACT, host):
                    out.append((an, bn, "solid", d))
                    continue
            ga, gb = _kind(an, HOSTS) == "ground", _kind(bn, HOSTS) == "ground"
            g_ab = "a" if ga and not gb else "b" if gb and not ga else None
            g_ba = {"a": "b", "b": "a"}.get(g_ab)
            if flicker(A, B, g_ab) or flicker(B, A, g_ba):  # shimmering surfaces look broken even inside one thing
                out.append((an, bn, "flicker", 0.0))
    return out


def _own_sky(scene, depsgraph, origin, d):
    """A ray that leaves the set is fine when it reaches this place's own sky dome: a town's dome is 11 times the
    standard one (1650 units), so through a gutted skyline, over a low roof or from a camera far out in the town the
    camera sees real sky, not a void. Only its own: the dome's centre must be this place's (places are 4000 apart), so
    a room with no sky never counts the next place's. Under a photographed sky (no dome), the sky above the horizon
    counts; below it, a ray that leaves the set sees nothing (no ground there)."""
    if d.z > 0.0 and any(abs(origin.x - x) < 1200 for x in scene.get("photo_sky", [])):
        return True  # under this place's photographed sky (builder._photo_sky), above the horizon: real sky
    hit, loc, _n, _i, ob, *_ = scene.ray_cast(depsgraph, origin + d * 500, d, distance=3500)
    if not (hit and ob and ob.name.startswith(("sky_dome", "sky_sun"))):
        return False
    if ob.name.startswith("sky_sun"):  # a sun disc sits just inside its dome
        return (loc - origin).length < 2400
    centre = ob.matrix_world @ (sum((Vector(c) for c in ob.bound_box), Vector()) / 8)
    return (centre - origin).length < 1200


def _cover_kind(name):
    for k in COVERS:
        if k in name:
            return k
    return None


NAME_SKIP = {"the", "master", "mister", "miss", "lady", "lord", "sir", "old", "young", "little", "big", "doctor", "captain", "king", "queen"}
FIRE_SAID = re.compile(r"\b(fire|fires|flames?|burn|burns|burning|blaze|blazing|ablaze|inferno)\b")


def _name_words(c):
    """The words that name a character (05-timing's nameMisses: three letters or more, not a title)."""
    ws = [w for w in re.split(r"[\s-]+", f"{c.get('name') or ''} {c['id']}".lower()) if w and not re.search(r"['’]s$", w)]
    return {re.sub(r"[^a-z0-9]", "", w) for w in ws} - NAME_SKIP - {""} if ws else set()


def _flames():
    """The flames of the places' fires (atmos.fire streams), not a torch's or a candle's own small flame."""
    return [o for o in bpy.data.objects if o.name.startswith("fx_") and o.name.split(".")[0].endswith("_flames")
            and not o.name.split(".")[0].endswith("_fire_flames")]


def _saved_places(scene):
    """The runs of frames shot in each place, [[first, last, place id]], and each place's objects {place id: names},
    as render.hide_other_places keeps them in the scene. A one-place story has neither."""
    runs = json.loads(scene.get("place_runs") or "[]")
    own = {lid: set(names) for lid, names in json.loads(scene.get("place_own") or "{}").items()}
    return runs, own


def _place_at(runs, f):
    """The place shot on frame f, as render.place_at finds it (before the first run: the first one's; after the last:
    the last one's). None in a one-place story."""
    for a, b, here in runs:
        if a <= f <= b:
            return here
    return runs[0][2] if runs and f < runs[0][0] else runs[-1][2] if runs else None


def _first_shots(runs, shots):
    """{place id: the first shot there}, in the order the places come: each place's set is built and checked once, on
    its first shot's first frame (each frame shows only its own place)."""
    out = {}
    for sh in sorted(shots, key=lambda s: s["f0"]):
        out.setdefault(_place_at(runs, sh["f0"]), sh)
    return out


def _in_place(name, hidden, here, own, owned):
    """Whether a set object is in the picture in place `here`: a place's own objects are while it's shown (render.
    show_place), whatever the frame the check started on; anything no place owns, while it isn't hidden."""
    return name in own.get(here, ()) if name in owned else not hidden


def run(scene, shots, story, report_path=None):
    """shots: dicts with f0, n, shot, in_frame, focus, faces, index (from render.flat_shots)."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    cam = scene.camera
    chars = _characters()
    set_cols = [c for c in bpy.data.collections if c.name.startswith("set_")]  # whichever place this is
    set_all = [o for c in set_cols for o in c.all_objects]
    set_obs = [o for o in set_all if o.type == "MESH" and not o.name.startswith(IGNORE_PREFIX)]
    set_bvh = {}
    swinging = [o for o in set_obs if o.get("swings")]  # a door's leaf (builder._doorways): measured where it is, every frame
    for o in set_obs:
        if o.get("swings"):
            continue
        bvh, box, _ = _world_mesh_bvh(o, depsgraph)
        if bvh:
            set_bvh[o.name] = (bvh, box)

    issues = []
    # the set solids that never move (walls, furniture, decorations), place by place: each frame shows only its own
    # place (render.hide_other_places), and the set shown when the check started was the only one checked (the
    # marching statues' sunrise stalls shimmered unseen unless the check started in the sunrise plaza, 2026-12-15)
    runs, own = _saved_places(scene)
    owned = set().union(*own.values())
    first_shots = _first_shots(runs, shots)
    solids_by_place = {}  # place id: (its first shot, {name: (bvh, box, geo)}, _Boxes)
    for here, sh in first_shots.items():
        scene.frame_set(sh["f0"])  # (a door's leaf swings: built where it is on the place's first frame)
        depsgraph = bpy.context.evaluated_depsgraph_get()
        solids = {}
        for o in set_all:
            if o.type == "MESH" and not o.name.startswith(DECALS) and _in_place(o.name, o.hide_render, here, own, owned):
                built_o = _world_mesh_bvh(o, depsgraph)
                if built_o[0]:
                    solids[o.name] = built_o
        solids_by_place[here] = (sh, solids, _Boxes(solids.items()))
    set_boxes = _Boxes(set_bvh.items())

    def prop_meshes():
        """Visible prop parts this frame (hidden props are scaled to ~0 between their shots)."""
        out = []
        for root in bpy.data.objects:
            if not root.name.startswith(PROP_ROOTS) or root.parent is not None and root.parent.name.startswith(PROP_ROOTS):
                continue
            if root.matrix_world.to_scale().length < 0.05:
                continue
            for o in [root, *root.children_recursive]:
                if o.type == "MESH" and not o.hide_render and not o.name.startswith(DECALS):
                    out.append(o)
        return out

    def add(level, kind, shot, frame, msg, **extra):
        key = (kind, shot["index"], msg)
        if any((i["kind"], i["shot"], i["message"]) == key for i in issues):
            for i in issues:
                if (i["kind"], i["shot"], i["message"]) == key:
                    i["frames"].append(frame)
            return
        issues.append({"level": level, "kind": kind, "shot": shot["index"], "beat": shot.get("beat"),
                       "shot_type": shot["shot"], "frames": [frame], "message": msg, **extra})

    # --- the set itself: nothing may sit inside anything else, no surfaces on top of each other (each place's own set,
    # told on its first shot)
    trusted = {o.name for o in set_all if o.get("town") or o.get("land")}
    for sh, solids, _b in solids_by_place.values():
        for an, bn, kind, d in solid_issues(solids, trusted=trusted):
            if kind == "solid":
                add("error", "solid", sh, sh["f0"], f"{an} and {bn} pass into each other ({d:.2f} deep)")
            else:
                add("error", "flicker", sh, sh["f0"], f"{an} and {bn} have surfaces on top of each other (they will shimmer)")

    # --- everyone is in one piece: a part on a bone (a head, a hat, a shoe, a held thing) sits at that bone (copied crowd
    # extras lost theirs when Blender 5 reset the parent inverse: the facts video's fleeing crowd ran headless, their
    # heads in the air beside them)
    if shots:
        scene.frame_set(shots[0]["f0"])
        for arm in [o for o in scene.objects if o.type == "ARMATURE" and not o.hide_render]:
            reach = 1.6 * max(arm.scale)
            for ob in arm.children:
                if ob.type != "MESH" or ob.parent_type != "BONE" or ob.hide_render or ob.parent_bone not in arm.pose.bones:
                    continue
                pb = arm.pose.bones[ob.parent_bone]
                c = sum((ob.matrix_world @ Vector(v) for v in ob.bound_box), Vector()) / 8
                d = min((c - arm.matrix_world @ pb.head).length, (c - arm.matrix_world @ pb.tail).length)
                if d > reach:
                    add("error", "detached", shots[0], shots[0]["f0"], f"{ob.name} is {d:.1f} away from {arm.name}'s {ob.parent_bone}")

    for shot in shots:
        frames = list(range(shot["f0"], shot["f0"] + shot["n"], SAMPLE_EVERY))
        if frames[-1] != shot["f0"] + shot["n"] - 1:
            frames.append(shot["f0"] + shot["n"] - 1)
        screen_insert = shot["shot"] == "insert-prop" and shot.get("prop") == "phone"
        prev_q, prev_f = None, None
        grid_frames = {frames[0], frames[len(frames) // 2], frames[-1]}  # the camera path is smooth: ends and middle
        blocked_once = False
        for f in frames:
            scene.frame_set(f)
            depsgraph = bpy.context.evaluated_depsgraph_get()
            present = {cid: c for cid, c in chars.items() if cid in shot["in_frame"] and not screen_insert}
            built = {}
            for cid, c in present.items():
                built[cid] = [(o, *_world_mesh_bvh(o, depsgraph)) for o in c["parts"]]

            # --- seated feet reach the floor (the world-scale audit, 2026-12-07: seats were 0.7 m high, the avatars' legs
            # reach 0.2 m: sitters' feet hung 0.6 m in the air and nothing noticed)
            if f == frames[0] and shot.get("location"):  # places built from a plan (their seats are fitted to the
                # avatars); the classic bedroom's kids sit on the edge of a tall bed on purpose
                for cid, parts in built.items():
                    if (shot.get("poses") or {}).get(cid) != "sit" or (chars[cid]["arm"] and chars[cid]["arm"].scale.x < 0.95):
                        continue  # (a child's feet hang from a grown-up's chair, as they do)
                    low = min((v for o, bvh, box, geo in parts if bvh for v in geo[0]), key=lambda v: v.z, default=None)
                    if low is None:
                        continue
                    # the set only (never the sitter's own shoes), from just above the sole: a ray started under the
                    # sole begins inside the floor and finds its underside instead
                    below = []
                    for _sn, (sbvh, _sbox) in set_bvh.items():
                        hit = sbvh.ray_cast(low + Vector((0, 0, 0.3)), Vector((0, 0, -1)), 8.0)
                        if hit[0] is not None:
                            below.append(hit[0].z)
                    gap = (low.z - max(below)) / (5.0 / 1.8) if below else None
                    if gap is not None and gap > 0.06:
                        add("warning", "seat", shot, f, f"{cid}'s feet hang {round(gap * 100)} cm above the floor while sitting")

            # --- clipping: character vs set
            swung = []  # the doors' leaves where they are this frame (after the rest of the set, as before)
            if swinging and built:
                for o in swinging:
                    if not o.hide_render:
                        bvh, box, _ = _world_mesh_bvh(o, depsgraph)
                        if bvh:
                            swung.append((o.name, (bvh, box)))
            for cid, parts in built.items():
                owner = {o.name for o, *_ in parts}
                arm = present[cid]["arm"]
                boxes = [box for o, bvh, box, geo in parts if bvh]
                near = (set_boxes.touching(_union(boxes)) if boxes else []) + swung  # the set this body could touch
                for o, bvh, box, geo in parts:
                    if not bvh:
                        continue
                    for sname, (sbvh, sbox) in near:
                        if not _aabb_hit(box, sbox):
                            continue
                        pairs = bvh.overlap(sbvh)
                        if not pairs:
                            continue
                        allowed = COVERS.get(_cover_kind(sname) or "", set())
                        verts, polys = geo
                        bad = {}
                        for pi, _si in pairs[:400]:
                            p = sum((verts[v] for v in polys[pi]), Vector()) / len(polys[pi])
                            fam = "Head" if ("_hair" in o.name or "_hp_" in o.name or "_cap" in o.name) else _nearest_bone(arm, p)
                            side = _nearest_side(arm, p)
                            if fam in allowed and not (_cover_kind(sname) in ("plank", "rug") and p.z < -FLOOR_TOLERANCE):
                                continue
                            vis, co = _visible(scene, depsgraph, cam, p, owner)
                            if vis:
                                bad.setdefault(f"{fam}{side}", []).append((round(co.x, 2), round(co.y, 2)))
                        for fam, pts in bad.items():  # fam may carry a side, e.g. "Hand (left)"
                            if len(pts) >= 2:
                                add("error", "clipping", shot, f,
                                    f"{cid}'s {fam.lower()} passes through {sname}",
                                    screen=pts[0])

            # --- clipping: character vs character
            ids = list(built)
            for i in range(len(ids)):
                for j in range(i + 1, len(ids)):
                    a, b = ids[i], ids[j]
                    for oa, ba, xa, ga in built[a]:
                        for ob_, bb, xb, gb in built[b]:
                            if ba and bb and _aabb_hit(xa, xb) and ba.overlap(bb):
                                add("error", "clipping", shot, f, f"{a} and {b} pass through each other")

            # --- grip: what someone holds is in their hands, never floating beside them (owner, 2026-12-03: "the
            # hands never touch the object … it makes it look like it's magically floating"). Two-handed things touch
            # both hands, the rest the right hand, on screen, while shown.
            if f in grid_frames:
                import props as held_props
                for cid in present:
                    arm = present[cid]["arm"]
                    for root in [o for o in bpy.data.objects if o.name.startswith(f"held-{cid}-") and o.parent is arm]:
                        if root.matrix_world.to_scale().length < 0.05:
                            continue  # not held in this shot
                        kind = root.name[len(f"held-{cid}-"):].split(".")[0]
                        box = held_props.thing_box(root)
                        if box is None:
                            continue
                        co = world_to_camera_view(scene, cam, arm.matrix_world @ ((box[0] + box[1]) / 2))  # (boxes are in the holder's frame)
                        if co.z <= 0 or not (0.0 <= co.x <= 1.0 and 0.0 <= co.y <= 1.0):
                            continue
                        for sd in (("L", "R") if held_props.two_handed(kind) else ("R",)):
                            hand = "left" if sd == "L" else "right"
                            c = held_props.contact(arm, sd, root)  # real surfaces, not boxes
                            if c is None:  # never a silent pass: a hand the check can't find can't be checked
                                add("error", "grip", shot, f, f"{cid}'s {hand} hand can't be found to check the {kind} they hold")
                                continue
                            gap, depth = c
                            if gap > GRIP_GAP:
                                add("error", "grip", shot, f, f"{cid}'s {hand} hand doesn't touch the {kind} they hold ({gap:.2f} away)")
                            elif depth > GRIP_DEPTH and held_props.two_handed(kind):  # (one hand closes round its grip)
                                add("error", "grip", shot, f, f"{cid}'s {hand} hand passes into the {kind} they hold ({depth:.2f} deep)")

            # --- props: never inside the set, a character or each other (a held phone may touch its hand)
            props = {o.name: (o, _world_mesh_bvh(o, depsgraph)) for o in prop_meshes()}
            solid_boxes = solids_by_place[_place_at(runs, f)][2] if props else None  # this frame's place's set
            for pn, (po, P) in props.items():
                if not P[0]:
                    continue
                pc = (P[1][0] + P[1][1]) / 2
                co = world_to_camera_view(scene, cam, pc)
                if co.z <= 0 or not (-0.05 <= co.x <= 1.05 and -0.05 <= co.y <= 1.05):
                    continue  # off screen this frame
                for sn, S in solid_boxes.touching(P[1]):  # (penetration is 0 for a set solid whose box it misses)
                    tol = SOFT.get(_kind(sn, SOFT) or "", 0) or CONTACT  # props rest on floors and rugs, never in them
                    if sn.startswith("shell_") and not P[0].overlap(S[0]):
                        continue  # a cave dome encloses everything: only crossing its surface counts
                    d = penetration(P, S)
                    if d > tol:
                        add("error", "solid", shot, f, f"{_assembly(pn)} passes into {sn} ({d:.2f} deep)")
                for qn, (qo, Q) in props.items():
                    if qn < pn and _assembly(qn) != _assembly(pn) and Q[0]:
                        d = penetration(P, Q)
                        if d > CONTACT:
                            add("error", "solid", shot, f, f"{_assembly(pn)} and {_assembly(qn)} pass into each other ({d:.2f} deep)")
                for cid, parts in built.items():
                    arm = present[cid]["arm"]
                    held_here = pn.startswith("phone_held") and po.parent is not None
                    for o, bvh, box, geo in parts:
                        if not bvh or not _aabb_hit(P[1], box):
                            continue
                        pairs = P[0].overlap(bvh)
                        if not pairs:
                            continue
                        verts, polys = geo
                        keep = []
                        for pi, ci in pairs:
                            cp = sum((verts[v] for v in polys[ci]), Vector()) / len(polys[ci])
                            if held_here and _nearest_bone(arm, cp) == "Hand":
                                continue  # fingers wrapped round the phone
                            keep.append((pi, ci))
                        if not keep:
                            continue
                        d = max(_depth(P[2], bvh, sorted({i for i, _ in keep})[:200]),
                                _depth(geo, P[0], sorted({j for _, j in keep})[:200]))
                        if d > CONTACT:
                            fam = _nearest_bone(arm, sum((verts[v] for v in polys[keep[0][1]]), Vector()) / len(polys[keep[0][1]]))
                            if "_hair" in o.name or "_hp_" in o.name or "_cap" in o.name:
                                fam = "head"
                            add("error", "solid", shot, f, f"{_assembly(pn)} passes into {cid}'s {fam.lower()} ({d:.2f} deep)")

            # --- face visible and readable for the focus character
            focus = shot.get("focus")
            entering = (shot.get("_moves") or {}).get(focus) in ("in", "out", "across")  # walks in or out of the frame on purpose
            if focus in present and not entering and shot.get("_as", shot["shot"]) in ("close-up-reaction", "two-shot", "push-in", "wide-player",
                                                                                     "low-angle", "high-angle", "over-shoulder", "reveal"):
                arm = present[focus]["arm"]
                mw = arm.matrix_world
                top = mw @ arm.pose.bones["Head Stretcher"].head
                neck = mw @ arm.pose.bones["Head"].head
                centre = neck.lerp(top, 0.5)
                rest = arm.data.bones["Head"].matrix_local.to_3x3().inverted()
                fwd = (mw.to_3x3() @ arm.pose.bones["Head"].matrix.to_3x3() @ (rest @ Vector((0, 1, 0)))).normalized()
                hl = (top - neck).length
                side = fwd.cross(Vector((0, 0, 1)))
                side = side.normalized() if side.length > 1e-6 else Vector((1, 0, 0))
                owner = {o.name for o in present[focus]["parts"]}
                samples = [centre + fwd * hl * 0.5 + side * s * hl * 0.25 + Vector((0, 0, z * hl * 0.2))
                           for s in (-1, 0, 1) for z in (-1, 1)]
                seen = [_visible(scene, depsgraph, cam, p, owner) for p in samples]
                n_vis = sum(1 for v, _ in seen if v)
                co = seen[2][1]
                to_cam = (cam.matrix_world.translation - centre).normalized()
                close = shot["shot"] in ("close-up-reaction", "push-in", "low-angle")  # an over-shoulder frames past a shoulder
                must_show = close or fwd.dot(to_cam) > 0.2
                if must_show and n_vis < (5 if close else 4):
                    add("error", "face", shot, f, f"{focus}'s face is blocked or off screen ({n_vis}/6 points visible)")
                elif n_vis and (co.y < 0.2 or co.x > 0.88):
                    add("warning", "safe-zone", shot, f, f"{focus}'s face is in YouTube's button area")

            # --- a view of the place keeps whoever it shows in the picture, small (the facts video's views of the street
            # drifted past Thomas and lost him off the edge); someone walking in or out leaves on purpose
            if shot.get("_as", shot["shot"]) == "establishing":
                for cid in shot.get("in_frame") or []:
                    if cid not in present or (shot.get("_moves") or {}).get(cid):
                        continue
                    arm = present[cid]["arm"]
                    co = world_to_camera_view(scene, cam, arm.matrix_world @ arm.pose.bones["Hips"].head)
                    if co.z <= 0 or not (0.03 <= co.x <= 0.97 and 0.0 <= co.y <= 1.0):
                        add("error", "framing", shot, f, f"{cid} is out of the picture in this view of the place")

            # --- a detail shot must show its object
            if shot["shot"] == "detail" and not shot.get("_as"):
                root = bpy.data.objects.get(shot.get("_subject_obj") or "")  # render.cine names the filmed object
                if root is not None:
                    meshes = [o for o in root.children_recursive if o.type == "MESH"]
                    owner = {o.name for o in meshes}
                    vis = sum(_visible(scene, depsgraph, cam, o.matrix_world @ (sum((Vector(c) for c in o.bound_box), Vector()) / 8), owner)[0]
                              for o in meshes[:12])
                    if vis < max(1, min(3, len(meshes) // 3)):
                        add("error", "prop", shot, f, f"the {shot.get('subject')} is hidden or off screen in its detail shot")

            # --- an insert shot must show its prop, not something in front of it
            if shot["shot"] == "insert-prop":
                root = bpy.data.objects.get(f"phone_{shot['index']}") if shot.get("prop") == "phone" \
                    else bpy.data.objects.get("sneakers_loose")
                if root is None:
                    add("error", "prop", shot, f, f"insert shot has no {shot.get('prop')} in the scene")
                else:
                    meshes = [o for o in root.children_recursive if o.type == "MESH"]
                    owner = {o.name for o in meshes}
                    vis = 0
                    for o in meshes[:12]:
                        p = o.matrix_world @ (sum((Vector(c) for c in o.bound_box), Vector()) / 8)
                        vis += _visible(scene, depsgraph, cam, p, owner)[0]
                    if vis < max(1, min(4, len(meshes) // 3)):
                        add("error", "prop", shot, f, f"the {shot.get('prop')} is hidden or off screen in its insert shot")

            # --- camera spin: within a shot the camera may sway and push, never whip around
            # (compared with the previous sample instead of re-evaluating the scene twice per sample: much faster)
            q = cam.matrix_world.to_quaternion()
            if prev_q is not None and f > prev_f:
                a = prev_q.rotation_difference(q).angle  # q and -q are the same rotation: take the short way round
                turn = math.degrees(min(a, 2 * math.pi - a)) / (f - prev_f)
                if turn > 8:
                    add("error", "camera", shot, f, f"camera turns {turn:.0f} degrees per frame (a rotation flip smears the picture)")
            prev_q, prev_f = q.copy(), f

            # --- void and camera-inside, from a 9x16 grid of rays
            # --- nothing passes right in front of the lens (the Blackwood video, 2026-12-08: a tracking camera slid past
            # a shelf and the picture went black for a third of a second; the grid below looks only at a shot's ends and
            # middle). Every sampled frame, 15 short rays; the characters themselves (an over-shoulder's shoulder) and
            # effects don't count, nor a detail shot's own subject up close.
            if not blocked_once and shot.get("_as", shot["shot"]) not in ("detail", "insert-prop"):
                o_ = cam.matrix_world.translation
                corners = cam.data.view_frame(scene=scene)
                own = {c["arm"].users_collection[0] for c in present.values()}
                close_hits, hitter = 0, "the set"
                for gy in range(5):
                    for gx in range(3):
                        u, v = (gx + 0.5) / 3, (gy + 0.5) / 5
                        local = corners[3].lerp(corners[2], u).lerp(corners[0].lerp(corners[1], u), v)
                        d_ = (cam.matrix_world.to_3x3() @ local).normalized()
                        hit, _loc, _n, _i, ob, _m = scene.ray_cast(depsgraph, o_, d_, distance=1.6)
                        if hit and not ob.name.startswith("fx_") and not (ob.users_collection and ob.users_collection[0] in own):
                            close_hits, hitter = close_hits + 1, ob.name
                if close_hits >= 9:
                    blocked_once = True
                    add("error", "camera", shot, f, f"something passes right in front of the camera ({hitter}): the picture goes dark")
            if f not in grid_frames:
                continue
            origin = cam.matrix_world.translation
            misses = near = 0
            frame_corners = cam.data.view_frame(scene=scene)
            total = 0
            for gy in range(16):
                for gx in range(9):
                    u, v = (gx + 0.5) / 9, (gy + 0.5) / 16
                    tl, tr, br, bl = frame_corners[0], frame_corners[1], frame_corners[2], frame_corners[3]
                    local = bl.lerp(br, u).lerp(tl.lerp(tr, u), v)
                    d = (cam.matrix_world.to_3x3() @ local).normalized()
                    hit, loc, *_ = scene.ray_cast(depsgraph, origin, d, distance=500)
                    total += 1
                    if not hit and not _own_sky(scene, depsgraph, origin, d):
                        misses += 1
                    elif (loc - origin).length < 0.25:
                        near += 1
            if misses / total > 0.04:
                add("error", "void", shot, f, f"camera sees past the set ({round(100 * misses / total)}% of the frame is empty)")
            if near / total > 0.15:
                add("error", "camera", shot, f, "camera is inside or touching geometry")

    # --- motion blur must not reach across a cut (it smears two shots into one frame)
    if scene.render.use_motion_blur:
        first = shots[0] if shots else None
        if scene.render.motion_blur_position != "START" and first:
            add("error", "cut-blur", first, first["f0"], "motion blur samples around each frame: frames at cuts get smeared (use START)")
        cuts = {s["f0"] + s["n"] - 1: s for s in shots[:-1]}
        ad = cam.animation_data
        fcs = []
        if ad and ad.action:
            try:
                fcs = list(ad.action.fcurves)
            except AttributeError:
                fcs = [fc for layer in ad.action.layers for strip in layer.strips for bag in strip.channelbags for fc in bag.fcurves]
        for fc in fcs:
            for kp in fc.keyframe_points:
                f = int(round(kp.co.x))
                if f in cuts and kp.interpolation != "CONSTANT":
                    add("error", "cut-blur", cuts[f], f, "the camera slides into the next shot inside the motion blur: the cut frame will smear")
                    break

    # --- continuity (the continuity guardian, overhaul P3): across a cut inside one place, two people keep their sides
    # of the screen (the 180-degree rule). Swapping sides while nobody moves loses the viewer: who is where now?
    for a_, b_ in zip(shots, shots[1:]):
        if a_.get("location") != b_.get("location"):
            continue
        moving = {k for sh in (a_, b_) for k, v in (sh.get("_moves") or {}).items() if v}
        both = [c for c in a_.get("in_frame", []) if c in b_.get("in_frame", []) and c in chars and chars[c]["arm"] and c not in moving]
        if len(both) < 2:
            continue
        xs = []
        for f in (a_["f0"] + a_["n"] - 1, b_["f0"]):
            scene.frame_set(f)
            row = {}
            for c in both:
                arm = chars[c]["arm"]
                hb = arm.pose.bones.get("Head")
                v = world_to_camera_view(scene, cam, arm.matrix_world @ (hb.head if hb else Vector()))
                row[c] = v.x if v.z > 0 and -0.1 <= v.x <= 1.1 else None
            xs.append(row)
        for i, c1 in enumerate(both):
            for c2 in both[i + 1:]:
                xa1, xa2, xb1, xb2 = xs[0][c1], xs[0][c2], xs[1][c1], xs[1][c2]
                if None in (xa1, xa2, xb1, xb2) or abs(xa1 - xa2) < 0.08 or abs(xb1 - xb2) < 0.08:
                    continue  # one is off screen or straight behind the other: no side to keep
                if (xa1 < xa2) != (xb1 < xb2):
                    add("warning", "continuity", b_, b_["f0"], f"{c1} and {c2} swap sides of the screen at the cut from shot {a_['index']} (the camera crossed the line)")

    # --- round 3 (2026-12-11): the picture shows the words. Whoever the narrator names while a shot is on screen, and
    # who is in it, can be seen (the face check only looks at the focus); and a fire the words name is in view in at
    # least one shot of its beat in the burning place (the London video's "flames spread" over a street with no fire
    # in the frame).
    named = {c["id"]: {w for w in _name_words(c) if len(w) >= 3} for c in story.get("characters") or []}
    for shot in shots:
        words = shot.get("_words") or ""
        if not words or shot.get("_as", shot["shot"]) in ("detail", "insert-prop"):
            continue
        said = {re.sub(r"[^a-z0-9]", "", re.sub(r"['’]s$", "", w)) for w in words.lower().split()}
        who = [cid for cid in shot.get("in_frame") or [] if named.get(cid, set()) & said and cid in chars and chars[cid]["arm"]
               and not (shot.get("_moves") or {}).get(cid)]
        if not who:
            continue
        mid = shot["f0"] + shot["n"] // 2
        scene.frame_set(mid)
        for cid in who:
            arm = chars[cid]["arm"]
            mw = arm.matrix_world
            pbs = arm.pose.bones
            pts = [mw @ pbs[b].head for b in ("Head", "Hips") if b in pbs]
            if "Head" in pbs and "Head Stretcher" in pbs:
                pts.append(mw @ pbs["Head"].head.lerp(pbs["Head Stretcher"].head, 0.5))
            owner = {o.name for o in chars[cid]["parts"]}
            if pts and not any(_visible(scene, depsgraph, cam, p, owner)[0] for p in pts):
                add("error", "cast", shot, mid, f"{cid} can't be seen while the narrator says \"{words[:60]}\"")
    flames = _flames()
    locs = {l["id"]: l for l in story.get("locations") or []}
    by_beat = {}
    for shot in shots:
        by_beat.setdefault(shot.get("beat"), []).append(shot)
    for b in story.get("beats") or []:
        here = [s for s in by_beat.get(b["id"]) or [] if "fire" in (locs.get(s.get("location"), {}).get("effects") or [])
                and not locs.get(s.get("location"), {}).get("state")]
        if not here or not flames or not FIRE_SAID.search((b.get("narration") or "").lower()):
            continue
        in_view = seen = False
        for s in here:
            mid = s["f0"] + s["n"] // 2
            scene.frame_set(mid)
            origin = cam.matrix_world.translation
            for o in flames:
                if o.hide_render or o.matrix_world.to_scale().length < 0.05 or (o.matrix_world.translation - origin).length > 90:
                    continue
                for dz in (0.6, 1.5, 2.5):
                    p = o.matrix_world.translation + Vector((0, 0, dz))
                    ok, co = _visible(scene, depsgraph, cam, p, {o.name})
                    if co.z > 0 and 0.0 <= co.x <= 1.0 and 0.0 <= co.y <= 1.0:
                        in_view = True
                    if ok:
                        seen = True
                        break
                if seen:
                    break
            if seen:
                break
        first = here[0]
        if not in_view:
            add("error", "event", first, first["f0"] + first["n"] // 2, f"the words of {b['id']} name the fire, but no shot of it in the burning place has the flames in the frame")
        elif not seen:
            add("warning", "event", first, first["f0"] + first["n"] // 2, f"the fire {b['id']} names is in the frame but behind something in every shot")

    errors = [i for i in issues if i["level"] == "error"]
    report = {"pass": not errors, "errors": len(errors), "warnings": len(issues) - len(errors), "issues": issues}
    if report_path:
        os.makedirs(os.path.dirname(report_path), exist_ok=True)
        with open(report_path, "w", encoding="utf-8") as fh:
            json.dump(report, fh, indent=1)
    for i in issues:
        fr = i["frames"]
        print(f"CHECK {i['level'].upper():7} shot {i['shot']:>2} ({i['shot_type']}) frames {fr[0]}-{fr[-1]}: {i['message']}")
    print(f"CHECK RESULT {'PASS' if report['pass'] else 'FAIL'}: {report['errors']} errors, {report['warnings']} warnings")
    return report


if __name__ == "__main__" and "--story" in sys.argv:
    import argparse
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from common import load_json
    import render as _r  # noqa: F401  (only for flat_shots; render.main is not run on import)
    argv = sys.argv[sys.argv.index("--") + 1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--story")
    ap.add_argument("--timeline")
    ap.add_argument("--out", default="")
    a = ap.parse_args(argv)
    st, tl = load_json(a.story), load_json(a.timeline)
    shots, _ = _r.flat_shots(st, tl)
    _r.load_saved_places(bpy.context.scene)  # each frame shows its own place, as in the build
    rep = run(bpy.context.scene, shots, st, a.out or None)
    sys.exit(0 if rep["pass"] else 1)
