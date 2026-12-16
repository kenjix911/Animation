"""A real town (owner, 2026-12-03: "there's no streets at all … there needs to be space in between every building
with streets and sidewalks … a ton of windows, all the same size … use real life geography and home/city examples").

Real-world rules, in metres (arch.M turns them into units):
- a street: two lanes of 3.3 m and gutters (a 7.4 m road), stone kerbs 15 cm high, sidewalks 3 m wide; zebra
  crossings at the corners; painted lines only on modern asphalt (cobbles or stone setts before about 1900)
- trees in 1.2 m soil pits with an iron grate by the kerb, about every 9 m; lamp posts about every 25 m
- blocks about 80 m long, cross streets between them
- buildings of real types, each with the windows that type has:
    shop       a big display window and the door at street level, 2-3 ordinary windows on each floor above
    house      a big living-room window and the front door below, two windows upstairs, a front garden with a
               path, a gap to the next house (a driveway or side passage)
    terrace    narrow row house: a door and one window below, two windows above
    apartment  a central entrance under a canopy, windows in pairs, a few balconies
- fronts that aren't flat: a base course, bands at the floors, corner stones, a cornice, a drainpipe

Every building is built facing +Y round its own centre, then stood on its plot facing its street."""

import math
import random

import bmesh
import bpy
from mathutils import Vector

import arch
import outdoor as K
from arch import M, box, mat

ROAD_W, SIDEWALK, KERB = 7.4, 3.0, 0.15
NARROW_ROAD_W = 4.2  # an old lane: one cart wide (the London fire review, 2026-12-10)
# What the story's words say the buildings are made of, set by builder.py for one place and put back after it:
# "timber" (houses made of wood: timber-framed plaster and boards) or "masonry" (rebuilt in brick and stone); None
# leaves each building's own era choice (the London fire review: the words said "wood, packed close", the picture
# showed brick on a wide street, and the city rebuilt in brick looked the same as the one that burned).
STYLE = None
OLD = ("ancient", "medieval", "early-modern")


# ----------------------------------------------------------------------------- streets

def _paint(col, name, c, s):
    return box(name, col, c, s, mat("trim", "#EDEAE2"))


def _wall_mat(rng, kinds, colors):
    """A building's wall material: its own era's choice, unless the words said what the buildings are made of. Two
    choices from rng either way, so the rest of the town is laid out the same."""
    kind, color = rng.choice(kinds), rng.choice(colors)
    if STYLE == "timber":
        kind = "wood" if kind in ("wood", "brownstone") else "medieval"  # boards on some, timber frames on most
        color = color if color in ("#E3D6BC", "#D9CFC0", "#C9B89A", "#D8CBB0", "#D8D0C0") else "#DCCFB4"
    elif STYLE == "masonry":
        kind = "stone" if kind in ("stucco", "concrete", "medieval") else "brick"  # pale stone or red brick
        if kind == "stone":
            color = color if color in ("#B8B0A2", "#C9B89A", "#D8D0C0", "#D9CFC0") else "#B8B0A2"
        else:
            color = color if color in ("#8A4A3A", "#9A6A52", "#7A3E32") else "#8A4A3A"
    return mat(kind, color)


def _segments(a, b, holes):
    """[a, b] with the holes cut out: [(start, end, starts_at_a_hole, ends_at_a_hole)]."""
    segs, x, hole_before = [], a, False
    for h0, h1 in sorted(holes):
        if h1 <= x or h0 >= b:
            continue
        if h0 - x > 0.5:
            segs.append((x, h0, hole_before, True))
        x, hole_before = max(x, h1), True
    if b - x > 0.5:
        segs.append((x, b, hole_before, False))
    return segs


def street(col, name, x0, x1, axis_y, era, night, rng, crossings=(), along="x", furniture=True, walk_trim=(0.0, 0.0),
           tees=(), trims=None, every=9.0, zebras=(), walk=SIDEWALK):
    """A street from x0 to x1 (along x at y = axis_y; along="y" swaps the axes): the road, kerbs and sidewalks both
    sides, lane markings on modern roads, zebra crossings at the corners, trees in pits and lamps on the sidewalks.

    crossings  streets that cross this one at these points (both sidewalks stop at their road)
    tees       (at, side, half): a street that meets this one from one side only, a T-junction (that side's sidewalk
               stops `half` either side of `at`; the far side runs on past it, in front of the buildings that close
               the other street's end)
    trims      {side: (start, end)}: how far each side's sidewalk stops short of the road's two ends (negative: it runs
               on past them, round the outside of a corner); walk_trim for both sides when not given
    zebras     extra zebra crossings across this road at these points
    walk       the sidewalks' width (a high street's are wider: room for trees clear of the awnings)"""
    out = []
    old = era in OLD or era == "industrial"
    road_m = mat("cobbles", "#6A6460") if old else mat("asphalt", "#3A3A3C")
    walk_m = mat("paving", "#A8A094")
    kerb_m = mat("stone", "#9A968E")
    paint = mat("trim", "#E8E4D8")
    L, mid = x1 - x0, (x0 + x1) / 2
    meets = sorted(list(crossings) + [t[0] for t in tees])
    # zebra crossings only where they existed (painted from the 1930s-50s): none on setts and cobbles
    zebra_at = [] if old else [c for c in [v for m in meets for v in (m - ROAD_W / 2 - 2.5, m + ROAD_W / 2 + 2.5)] + list(zebras) if x0 + 1.5 < c < x1 - 1.5]

    def B(n, cx, cy, sx, sy, z, sz, m):  # a box in street coordinates (along, across)
        if along == "x":
            return box(n, col, (cx, cy, z), (sx, sy, sz), m)
        return box(n, col, (cy, cx, z), (sy, sx, sz), m)
    out.append(B(f"{name}_road", mid, axis_y, L, ROAD_W, -0.05, 0.1, road_m))
    walks = {}
    for sd in (-1, 1):
        t0, t1 = (trims or {}).get(sd, walk_trim)
        holes = [(c - ROAD_W / 2, c + ROAD_W / 2) for c in crossings] + [(at - half, at + half) for at, s, half in tees if s == sd]
        walks[sd] = _segments(x0 + t0, x1 - t1, holes)
        for j, (a, b, _, _) in enumerate(walks[sd]):
            out.append(B(f"{name}_walk{j}{sd}", (a + b) / 2, axis_y + sd * (ROAD_W / 2 + walk / 2 + 0.1), b - a, walk - 0.2, KERB / 2, KERB, walk_m))
            out.append(B(f"{name}_kerb{j}{sd}", (a + b) / 2, axis_y + sd * (ROAD_W / 2 + 0.1), b - a, 0.2, KERB / 2 + 0.005, KERB + 0.01, kerb_m))
    if not old:  # painted lines: a dashed centre line (3 m dashes, 6 m gaps), edge lines that stop at each junction
        x, k = x0 + 2.0, 0
        while x + 3 < x1:
            if not any(abs(x + 1.5 - c) < ROAD_W for c in meets):
                out.append(B(f"{name}_dash{k}", x + 1.5, axis_y, 3.0, 0.14, 0.004, 0.008, paint))
            x += 9.0
            k += 1
        stripes = [(z - 1.6, z + 1.6) for z in zebra_at]
        for sd in (-1, 1):
            holes = [(c - ROAD_W / 2, c + ROAD_W / 2) for c in crossings] + [(at - ROAD_W / 2, at + ROAD_W / 2) for at, s, _ in tees if s == sd]
            for j, (a, b, _, _) in enumerate(_segments(x0 + 0.3, x1 - 0.3, holes + stripes)):
                out.append(B(f"{name}_edge{sd}{j}", (a + b) / 2, axis_y + sd * (ROAD_W / 2 - 0.45), b - a, 0.12, 0.004, 0.008, paint))
    for i, c in enumerate(zebra_at):
        for j in range(7):  # a zebra crossing beside each corner
            yy = axis_y - ROAD_W / 2 + 0.5 + j * (ROAD_W - 1.0) / 6
            out.append(B(f"{name}_zebra{i}_{j}", c, yy, 3.0, 0.5, 0.006, 0.012, mat("trim", "#EDEAE2")))
    if furniture:  # trees in pits and lamps by the kerb, only on sidewalk, clear of the corners and their crossings
        for sd in (-1, 1):
            k = 0
            for a, b, ha, hb in walks[sd]:
                x, end = a + 6.0, b - 6.0  # clear of every corner (and of the next street's trees round it)
                while x <= end:
                    yy = axis_y + sd * (ROAD_W / 2 + 0.95)
                    at = (x, yy) if along == "x" else (yy, x)
                    if k % 3 == 1:
                        out += lamp(col, f"{name}_lamp{k}{sd}", at, era, night)
                    elif ROAD_W < 6.0:  # an old lane: no room for trees between the houses
                        pass
                    else:
                        out += tree_pit(col, f"{name}_tree{k}{sd}", at, rng, toward=(0.0, float(sd)) if along == "x" else (float(sd), 0.0))
                    x += every
                    k += 1
    flat, rest = [], []  # the road, kerbs, sidewalks and markings become one object; trees and lamps stay apart
    for o in out:
        flat_part = o.type == "MESH" and o.name[len(name) + 1:].startswith(("road", "walk", "kerb", "dash", "edge", "zebra"))
        (flat if flat_part else rest).append(o)
    # named as ground: feet and things rest on it as on any terrain (check.py HOSTS)
    return _merge(flat, f"ground_{name}") + rest


_SHARED = {}


def _instance(col, name, key, build, loc, turn=0.0, scale=1.0):
    """A copy of a mesh built once and shared by every copy (a linked duplicate): a street of trees costs one tree's
    building time and memory. build() makes the parts at the origin the first time; they are merged into one mesh."""
    me = _SHARED.get(key)
    try:
        ok = me is not None and me.users > 0
    except ReferenceError:  # a new scene freed it
        ok = False
    if ok:
        ob = bpy.data.objects.new(name, me)
        col.objects.link(ob)
    else:
        ob = _merge(build(), name, always=True)[0]  # a shared mesh is always one piece
        _SHARED[key] = ob.data
    ob.location = Vector(loc) * M
    ob.rotation_euler = (0.0, 0.0, turn)
    ob.scale = (scale, scale, scale)
    return ob


TREE_KINDS = 6  # street trees of a few shapes, turned and sized so no two look alike


def _tree_parts(col, kind):
    return arch.tree(col, f"street_tree{kind}", (0, 0, 0), 7.5, seed=7001 + kind * 31, leaves=0.45)


def _pit_parts(col):
    out = [box("pit_soil", col, (0, 0, KERB + 0.004), (1.2, 1.2, 0.012), mat("soil", "#4A3A2C"))]
    iron = mat("iron", "#1E1E20")
    for k, (cx, cy, sx, sy) in enumerate(((0, -0.62, 1.32, 0.06), (0, 0.62, 1.32, 0.06), (-0.62, 0, 0.06, 1.18), (0.62, 0, 0.06, 1.18))):
        out.append(box(f"pit_frame{k}", col, (cx, cy, KERB + 0.008), (sx, sy, 0.024), iron))  # set into the paving
    for k in range(5):  # the grate's bars, open round the trunk
        gx = -0.48 + k * 0.24
        if abs(gx) < 0.2:
            continue
        out.append(box(f"pit_bar{k}", col, (gx, 0, KERB + 0.013), (0.03, 1.14, 0.02), iron))
    return out


def tree_pit(col, name, at, rng, toward=(0.0, 1.0)):
    """A street tree in a square soil pit with a cast-iron grate, the way city trees stand. toward: the way to the
    buildings it stands in front of (its canopy is pruned on that side by _fit_trees once the town is built)."""
    x, y = at
    kind, h = rng.randrange(TREE_KINDS), rng.uniform(6.5, 8.5)
    pit = _instance(col, f"{name}_pit", "pit", lambda: _pit_parts(col), (x, y, 0.0))
    # turned by a half turn at most, so its own y axis runs across the street (the axis that gets pruned)
    turn = rng.choice([0.0, math.pi]) + (0.0 if abs(toward[1]) > 0.5 else math.pi / 2)
    tree = _instance(col, f"{name}_t", f"tree{kind}", lambda: _tree_parts(col, kind), (x, y, KERB - 0.05), turn=turn, scale=h / 7.5)  # rising out of the soil
    tree["fit"], tree["toward"], tree["pit"] = "street", list(toward), pit.name
    return [pit, tree]


_SHAPES = {}


def _shape(me):
    """A shared tree mesh's reach in metres: half-widths along its own x and y, where its leaves start, its top."""
    if me.name not in _SHAPES:
        leaf = {i for i, m in enumerate(me.materials) if m and "leaf" in m.name}
        vs = me.vertices
        low = [vs[v].co.z for p in me.polygons if p.material_index in leaf for v in p.vertices]
        _SHAPES[me.name] = (max(abs(v.co.x) for v in vs) / M, max(abs(v.co.y) for v in vs) / M,
                            (min(low) if low else 0.0) / M, max(v.co.z for v in vs) / M)
    return _SHAPES[me.name]


def _ray_index(trees, reach=20.0):
    """One ray index of everything visible a tree's rays could meet (within `reach` metres of the trees: a street tree
    casts from up to its canopy's width either side, 6 m each): the scene's own ray test tries every object in the
    scene for each ray, and a town's trees cast 71000 of them (2.5 minutes of the true facts video's build,
    2026-12-10). Returns the index and, for each of its triangles, the object it is of.
    The trees' own locations, where their rays start: they are hidden by now, and a hidden object's matrix_world is
    never worked out (all at 0, 0: the index held only what stood by the town's centre, and a third of the trees
    grew through walls, 2026-12-14)."""
    import numpy as np
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    xs = [t.location.x for t in trees]
    ys = [t.location.y for t in trees]
    pad = reach * M
    x0, x1, y0, y1 = min(xs) - pad, max(xs) + pad, min(ys) - pad, max(ys) + pad
    verts, tris, owner = [], [], []
    n = 0
    for o in bpy.context.view_layer.objects:
        if o.type != "MESH" or not o.visible_get():
            continue
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
        if max(c.x for c in bb) < x0 or min(c.x for c in bb) > x1 or max(c.y for c in bb) < y0 or min(c.y for c in bb) > y1:
            continue
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        me.calc_loop_triangles()
        nv, nt = len(me.vertices), len(me.loop_triangles)
        if nt:
            co = np.empty(nv * 3, dtype=np.float64)
            me.vertices.foreach_get("co", co)
            mw = np.array(o.matrix_world)
            co = co.reshape(-1, 3) @ mw[:3, :3].T + mw[:3, 3]
            tv = np.empty(nt * 3, dtype=np.int64)
            me.loop_triangles.foreach_get("vertices", tv)
            verts.append(co)
            tris.append(tv.reshape(-1, 3) + n)
            owner += [o] * nt
            n += nv
        ev.to_mesh_clear()
    if not tris:
        return BVHTree.FromPolygons([(0, 0, -1e6), (1, 0, -1e6), (0, 1, -1e6)], [(0, 1, 2)]), [None]
    return BVHTree.FromPolygons(np.concatenate(verts).tolist(), np.concatenate(tris).tolist()), owner


def _fit_trees(out):
    """Trees pruned to clear what stands beside them, the way city trees are (owner's rule: nothing passes through
    anything). With the town built, each tree looks toward its buildings at every height its canopy spans, and
    narrows its canopy that way to clear walls, awnings and balconies; when that would leave it too thin, it grows
    taller so its leaves start above the awnings; when nothing fits, the tree (and its pit) is left out."""
    trees = [o for o in out if o.type == "MESH" and "fit" in o]
    if not trees:
        return out
    for t in trees:
        t.hide_viewport = True  # rays see the buildings, not the trees
    bpy.context.view_layer.update()
    bvh, owner = _ray_index(trees)

    def clear(x, y, z, d, far=6.0):
        """How far is free that way, and the plot of the building that stops it."""
        o = Vector((x * M, y * M, z * M))
        loc, _n, i, _d = bvh.ray_cast(o, Vector((d[0], d[1], 0.0)).normalized(), far * M)
        if loc is None:
            return far, None
        ob = owner[i]
        while ob.parent is not None:
            ob = ob.parent  # up to the plot it stands on, which knows what juts out of it
        return (loc - o).length / M, ob if "reach" in ob else None
    dropped = []
    for t in trees:
        x, y = t.location.x / M, t.location.y / M
        rx, ry, low, top = _shape(t.data)
        s = t.scale.z
        street_tree = t["fit"] == "street"
        if street_tree:
            dx, dy = t["toward"]
            span = int(rx * s) + 1  # along the street as far as its leaves reach, a ray every metre
            dirs, offs = [(dx, dy)], [(abs(dy) * o, abs(dx) * o) for o in range(-span, span + 1)]
        else:
            dirs, offs = [(1, 0), (-1, 0), (0, 1), (0, -1)], [(0.0, 0.0)]
        room, plots = {}, set()
        for i in range(22):
            z = KERB + 2.0 + i * 0.5
            best = 6.0
            for d in dirs:
                for ox, oy in offs:
                    dist, plot = clear(x + ox, y + oy, z, d)
                    best = min(best, dist)
                    if plot is not None and street_tree:
                        plots.add(plot)
            room[z] = best
        fit = None
        for sz in (s, s * 1.2, s * 1.4):
            lo, hi = low * sz - 0.3, top * sz
            near = [v for z, v in room.items() if KERB + lo <= z <= KERB + hi]
            gap = min(near or [6.0]) - 0.3
            for plot in plots:  # what juts out of the buildings it stands before, at the heights of its leaves
                r = list(plot["reach"])
                out_ = max([r[i + 2] for i in range(0, len(r), 3) if r[i] < hi and r[i + 1] > lo] or [0.0])
                face = abs((plot.location.x / M - x) * dx + (plot.location.y / M - y) * dy)
                gap = min(gap, face - out_ - 0.3)
            if gap >= 1.5:
                fit = (sz, gap)
                break
        if fit is None:
            dropped.append(t)
            continue
        sz, gap = fit
        if street_tree:
            sy = min(s, gap / ry)
            t.scale = (min(s, sy * 1.5), sy, sz)
        else:
            sxy = min(s, gap / max(rx, ry))
            t.scale = (sxy, sxy, sz)
    for t in trees:
        t.hide_viewport = False
    doomed = [o for t in dropped for o in (t, bpy.data.objects.get(t.get("pit", ""))) if o is not None]
    names = {o.name for o in doomed}
    out = [o for o in out if o.name not in names]  # before removing them: a removed object can't be read
    for o in doomed:
        bpy.data.objects.remove(o, do_unlink=True)
    print(f"TOWN trees: {len(trees) - len(dropped)} fitted, {len(dropped)} left out (no room beside their buildings)")
    return out


def lamp(col, name, at, era, night):
    """A street lamp of its era: a fluted iron post with a lantern (old), a slim post with an arm (modern)."""
    x, y = at
    iron = mat("iron", "#18181A")
    out = []
    if era in OLD or era in ("industrial", "war-era"):
        out.append(arch.lathe(f"{name}_post", col, [(0, 0), (0.16, 0), (0.14, 0.12), (0.09, 0.4), (0.06, 3.3), (0.09, 3.4), (0, 3.45)], (x, y, KERB), iron))
        out.append(arch.lathe(f"{name}_lantern", col, [(0, 0), (0.12, 0), (0.24, 0.42), (0.16, 0.6), (0, 0.66)], (x, y, KERB + 3.45),
                              mat("glow", "#FFD9A0") if night else mat("glass", "#B8B4A8")))
        top = KERB + 3.75
    else:
        out.append(arch.lathe(f"{name}_post", col, [(0, 0), (0.1, 0), (0.07, 0.3), (0.05, 6.2), (0, 6.25)], (x, y, KERB), mat("iron", "#5A5E62")))
        out.append(box(f"{name}_head", col, (x, y, KERB + 6.15), (0.25, 0.7, 0.12), mat("glow", "#FFF1D6") if night else mat("iron", "#5A5E62")))
        top = KERB + 6.0
    if night:
        ld = bpy.data.lights.new(f"{name}_light", "POINT")
        ld.energy, ld.color, ld.shadow_soft_size = 1600.0, (1.0, 0.82, 0.58), 0.25
        lo = bpy.data.objects.new(f"{name}_light", ld)
        lo.location = (x * M, y * M, top * M)
        col.objects.link(lo)
    return out


# ----------------------------------------------------------------------------- building parts

def _gable(name, col, x0, x1, y_front, y_back, z, rise, material):
    """A pitched roof, ridge along x, its two triangular gable ends closed."""
    bm = bmesh.new()
    ym = (y_front + y_back) / 2
    v = [bm.verts.new((px * M, py * M, pz * M)) for px, py, pz in (
        (x0, y_front, z), (x1, y_front, z), (x1, ym, z + rise), (x0, ym, z + rise), (x0, y_back, z), (x1, y_back, z))]
    bm.faces.new((v[0], v[1], v[2], v[3]))
    bm.faces.new((v[3], v[2], v[5], v[4]))
    bm.faces.new((v[0], v[3], v[4]))
    bm.faces.new((v[1], v[5], v[2]))
    bm.faces.new((v[0], v[4], v[5], v[1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return arch._ob(name, bm, material, col)


def _dressing(col, name, w, h, era, wall_m, trim_m, rng, bands=()):
    """What keeps a front from being flat: a base course, bands at the floors, corner stones or pilasters, a cornice
    and a drainpipe down one side."""
    e = w / 2 - 0.005  # every moulding stops just short of the party walls: the next building's mouldings meet them there
    out = [arch.profile_run(f"{name}_base", col, arch.PLINTH, -e, e, 0.0, -0.005, trim_m)]  # sat into the ground
    for k, z in enumerate(bands):
        out.append(arch.profile_run(f"{name}_band{k}", col, arch.BAND, -e, e, 0.0, z, trim_m))
    if era in OLD or era in ("industrial",):  # quoins: alternating long and short stones up both corners
        z, k = 0.65, 0
        while z < h - 0.6:
            for sd in (-1, 1):
                long_ = k % 2 == 0
                out.append(box(f"{name}_quoin{k}{sd}", col, (sd * (w / 2 - (0.335 if long_ else 0.225)), 0.03, z + 0.14),
                               (0.66 if long_ else 0.44, 0.06, 0.28), trim_m))
            z += 0.32
            k += 1
    else:  # pilasters up the corners
        for sd in (-1, 1):
            out.append(box(f"{name}_pilaster{sd}", col, (sd * (w / 2 - 0.205), 0.04, h / 2), (0.4, 0.08, h - 0.05), trim_m))
    # the cornice ends at the party walls (past them it would run into the next building in the row)
    out.append(arch.profile_run(f"{name}_cornice", col, arch.CORNICE if h > 7 else arch.BAND, -e, e, 0.0, h - (0.34 if h > 7 else 0.16), trim_m))
    px = (w / 2 - 0.12) * rng.choice([-1, 1])  # the drainpipe
    out.append(arch.lathe(f"{name}_pipe", col, [(0, 0), (0.05, 0), (0.05, h - 0.4), (0, h - 0.4)], (px, 0.08, 0.0), mat("iron", "#2A2A2C"), seg=8))
    return out


def _windows(col, name, wins, wall_y, era, night, rng, depth=0.35):
    """Windows in their openings, with sills and lintels: [(x0, z0, x1, z1)]."""
    out = []
    trim = mat("trim", "#E2DCCC")
    glaze = "6-over-6" if era in OLD else "2-over-2" if era in ("industrial", "war-era") else "casement"
    for k, (a, z0, b, z1) in enumerate(wins):
        lit = night and rng.random() < 0.4
        out += arch.window(f"{name}_w{k}", col, a, z0, b, z1, False, wall_y, depth, glaze if b - a < 1.8 else "casement", night, lit,
                           frame_col="#E8E2D6" if era != "modern" else "#3A3E44", blinds=rng.uniform(0.0, 0.6))
        out.append(arch.sill(f"{name}_sill{k}", col, a, b, z0, wall_y, trim))
        if era != "modern":
            out += arch.lintel(f"{name}_lin{k}", col, a, b, z1, wall_y, trim, keystone=era in OLD)
    return out


# ----------------------------------------------------------------------------- building types

def shop(col, name, w, era, night, rng, label):
    """A shop with rooms above: a big display window and the door at street level, a sign band with its name, an
    awning; two or three ordinary windows on each floor above."""
    floors = rng.randint(2, 4)
    g, fh = 4.0, 3.4
    H = g + fh * (floors - 1)
    d = rng.uniform(10.0, 14.0)
    wall_m = _wall_mat(rng, ["brick", "stucco", "brownstone"] if era != "modern" else ["concrete", "brick"],
                       ["#8A4A3A", "#C9B89A", "#9A6A52", "#B8B0A2", "#7A3E32"])
    trim_m = mat("trim", "#E2DCCC")
    shop_ops = [(-w / 2 + 0.6, 0.45, w / 2 - 2.0, 3.0, False), (w / 2 - 1.7, 0.0, w / 2 - 0.6, 3.0, False)]
    n = 2 if w < 8 else 3
    ups = []
    for f in range(1, floors):
        for i in range(n):
            cx = -w / 2 + w * (i + 0.5) / n
            ww, wh = (1.2, 1.8) if era not in OLD else (1.0, 1.5)
            z0 = g + (f - 1) * fh + 0.85
            ups.append((cx - ww / 2, z0, cx + ww / 2, z0 + wh))
    out = [arch.wall(f"{name}_front", col, -w / 2, w / 2, 0, H, 0.35, shop_ops + [(a, b, c, e, False) for a, b, c, e in ups], wall_m)]
    out += arch.body(f"{name}_body", col, -w / 2, w / 2, d, H, wall_m, 0.35)
    # the shop front: a stall riser under the window, the window, the door, the sign band, the awning
    a, b = -w / 2 + 0.6, w / 2 - 2.0
    out.append(box(f"{name}_riser", col, ((a + b) / 2, -0.12, 0.225), (b - a, 0.2, 0.45), mat("door", "#2E3A30")))
    out += arch.window(f"{name}_display", col, a, 0.45, b, 3.0, False, 0.0, 0.35, "none", night, night, frame_col="#2E3A30", blinds=0.0)
    out += arch.door(f"{name}_door", col, w / 2 - 1.7, w / 2 - 0.6, 0.0, 3.0, 0.0, "#24302A", night=night, transom=True)
    out.append(box(f"{name}_band", col, (0, 0.08, 3.4), (w - 0.4, 0.16, 0.7), mat("door", rng.choice(["#2E3A30", "#3A2A24", "#2A3442"]))))
    from kit import Parts, label_text
    pp = Parts(f"{name}_sign", col)
    label_text(pp, label, (0, 0.2 * M, 3.4 * M), (w - 1.0) * 0.8 * M, 0.55 * M, "#E8D8A8", 0.012 * M)
    out += pp.parts
    out += arch.awning(f"{name}_awning", col, a - 0.05, b + 0.05, 0.05, 3.02, 1.2, 0.5, mat("fabric", rng.choice(["#6A2A2A", "#2A4A3A", "#2A3A5A", "#5A4A2A"])))
    out += _windows(col, name, ups, 0.0, era, night, rng)
    out += _dressing(col, name, w, H, era, wall_m, trim_m, rng, bands=[g + (f - 1) * fh - 0.1 for f in range(1, floors)])
    out.append(box(f"{name}_roof", col, (0, -d / 2, H + 0.05), (w - 0.02, d - 0.02, 0.1), mat("slate", "#4A4E52")))
    return out, d


def house(col, name, w, era, night, rng):
    """A family house: the front door under a little porch roof and a big living-room window below, two windows
    upstairs, a pitched roof with a chimney; a front garden with a path and a low hedge or fence."""
    d, fh = rng.uniform(8.0, 10.0), 3.0
    H = fh * 2
    wall_m = _wall_mat(rng, ["brick", "stucco", "wood"] if era not in OLD else ["stucco", "medieval"],
                       ["#8A4A3A", "#E3D6BC", "#C9B89A", "#B5A58A", "#9AA4A8", "#D9CFC0"])
    trim_m = mat("trim", "#EEE8DC")
    left_door = rng.random() < 0.5
    dx = (-1 if left_door else 1) * (w / 2 - 1.7)
    px = -dx * 0.55  # the big window on the other side
    pw = min(2.6, w / 2 - 0.8)
    downs = [(dx - 0.55, 0.0, dx + 0.55, 2.3, False), (px - pw / 2, 0.75, px + pw / 2, 2.25, False)]
    ups = [(dx - 0.5, fh + 0.8, dx + 0.5, fh + 2.1), (px - 0.6, fh + 0.8, px + 0.6, fh + 2.1)]
    out = [arch.wall(f"{name}_front", col, -w / 2, w / 2, 0, H, 0.3, downs + [(a, b, c, e, False) for a, b, c, e in ups], wall_m)]
    out += arch.body(f"{name}_body", col, -w / 2, w / 2, d, H, wall_m, 0.3)
    out += arch.door(f"{name}_door", col, dx - 0.55, dx + 0.55, 0.0, 2.3, 0.0, rng.choice(["#2A3A5A", "#6A2A2A", "#2A4A3A", "#E8E2D6", "#3A2A20"]),
                     lamps=False, night=night, transom=False)
    out += _windows(col, name, [(px - pw / 2, 0.75, px + pw / 2, 2.25)] + ups, 0.0, era, night, rng, depth=0.3)
    # a porch roof on two brackets over the door, a step
    out.append(box(f"{name}_porch", col, (dx, 0.55, 2.65), (1.9, 1.1, 0.12), trim_m))
    for sd in (-1, 1):
        out.append(box(f"{name}_bracket{sd}", col, (dx + sd * 0.8, 0.3, 2.45), (0.08, 0.6, 0.3), trim_m))
    out.append(box(f"{name}_step", col, (dx, 0.4, 0.09), (1.5, 0.8, 0.18), mat("stone", "#A8A49C")))
    out += _dressing(col, name, w, H, era, wall_m, trim_m, rng, bands=[fh - 0.08])
    out.append(_gable(f"{name}_roof", col, -w / 2 - 0.4, w / 2 + 0.4, 0.5, -d - 0.5, H, rng.uniform(2.4, 3.2), mat(rng.choice(["slate", "roof"]), rng.choice(["#4A4E52", "#9A4A32", "#5A4A42"]))))
    out.append(box(f"{name}_chimney", col, ((w / 2 - 1.2) * rng.choice([-1, 1]), -d * 0.35, H + 2.2), (0.8, 0.8, 2.6), mat("brick", "#8A4A3A")))
    for sx in (-1, 1):  # a house has windows on its sides too (a hall, a kitchen, the stairs), not blank walls
        out += side_windows(col, f"{name}_side{'l' if sx < 0 else 'r'}", sx * w / 2, d, H, 2, 3.0, 0.0, era, night, rng)
    return out, d


def terrace(col, name, w, era, night, rng):
    """A row house: the door and one window below, two windows on each floor above."""
    floors, fh = rng.randint(2, 3), 3.2
    H = fh * floors
    d = rng.uniform(9.0, 11.0)
    wall_m = _wall_mat(rng, ["brick", "brownstone", "stucco"], ["#8A4A3A", "#9A6A52", "#7A3E32", "#D8CBB0"])
    trim_m = mat("trim", "#E2DCCC")
    dx = -w / 2 + 1.2
    downs = [(dx - 0.55, 0.0, dx + 0.55, 2.4, False), (w / 4 - 0.7, 0.8, w / 4 + 0.7, 2.5, False)]
    ups = []
    for f in range(1, floors):
        for cx in (-w / 4, w / 4):
            ups.append((cx - 0.55, f * fh + 0.8, cx + 0.55, f * fh + 2.4))
    out = [arch.wall(f"{name}_front", col, -w / 2, w / 2, 0, H, 0.3, downs + [(a, b, c, e, False) for a, b, c, e in ups], wall_m)]
    out += arch.body(f"{name}_body", col, -w / 2, w / 2, d, H, wall_m, 0.3)
    out += arch.door(f"{name}_door", col, dx - 0.55, dx + 0.55, 0.0, 2.4, 0.0, rng.choice(["#1E2A22", "#3A2218", "#1E2430"]), lamps=True, night=night, transom=True)
    out += _windows(col, name, [(w / 4 - 0.7, 0.8, w / 4 + 0.7, 2.5)] + ups, 0.0, era, night, rng, depth=0.3)
    out += _dressing(col, name, w, H, era, wall_m, trim_m, rng, bands=[f * fh - 0.08 for f in range(1, floors)])
    out.append(box(f"{name}_roof", col, (0, -d / 2, H + 0.05), (w - 0.02, d - 0.02, 0.1), mat("slate", "#4A4E52")))
    return out, d


def apartment(col, name, w, era, night, rng):
    """A block of flats: a central entrance under a canopy, windows in pairs, balconies on some floors."""
    floors, fh = rng.randint(4, 6), 3.1
    H = fh * floors
    d = rng.uniform(12.0, 16.0)
    wall_m = _wall_mat(rng, ["brick", "stucco", "concrete"], ["#8A4A3A", "#D8D0C0", "#B8B0A2", "#9A8A7A"])
    trim_m = mat("trim", "#E2DCCC")
    bays = max(2, int(w / 3.6))
    wins, ents = [], [(-1.1, 0.0, 1.1, 2.6, False)]
    for f in range(floors):
        for i in range(bays):
            cx = -w / 2 + w * (i + 0.5) / bays
            for sd in (-1, 1):  # a pair: two windows close together
                a, b = cx + sd * 0.55 - 0.42, cx + sd * 0.55 + 0.42
                if f == 0 and a < 1.4 and b > -1.4:
                    continue  # never into the entrance (an opening over an opening breaks the wall)
                wins.append((a, f * fh + 0.9, b, f * fh + 2.35))
    out = [arch.wall(f"{name}_front", col, -w / 2, w / 2, 0, H, 0.35, ents + [(a, b, c, e, False) for a, b, c, e in wins], wall_m)]
    out += arch.body(f"{name}_body", col, -w / 2, w / 2, d, H, wall_m, 0.35)
    out += arch.door(f"{name}_door", col, -1.1, 1.1, 0.0, 2.6, 0.0, "#2A2E34", lamps=True, night=night, transom=True)
    out.append(box(f"{name}_canopy", col, (0, 0.7, 3.05), (3.2, 1.4, 0.14), trim_m))
    out += _windows(col, name, wins, 0.0, era, night, rng)
    iron = mat("iron", "#1E1E20")
    for f in range(1, floors):
        for i in range(bays):
            if (f + i) % 3 != 0:
                continue
            cx = -w / 2 + w * (i + 0.5) / bays
            out.append(box(f"{name}_balc{f}{i}", col, (cx, 0.5, f * fh + 0.05), (2.4, 1.0, 0.14), trim_m))
            out += arch.railing(f"{name}_brail{f}{i}", col, [(cx - 1.15, 0.97, f * fh + 0.12), (cx + 1.15, 0.97, f * fh + 0.12)], 1.0, iron)
            for sd in (-1, 1):
                out += arch.railing(f"{name}_bside{f}{i}{sd}", col, [(cx + sd * 1.15, 0.05, f * fh + 0.12), (cx + sd * 1.15, 0.97, f * fh + 0.12)], 1.0, iron)
    out += _dressing(col, name, w, H, era, wall_m, trim_m, rng, bands=[fh - 0.1])
    out.append(box(f"{name}_roof", col, (0, -d / 2, H + 0.05), (w - 0.02, d - 0.02, 0.1), mat("slate", "#4A4E52")))
    return out, d


def front_garden(col, name, w, depth, path_x, rng):
    """A front garden between the sidewalk and a house: lawn, a stone path to the door, a low hedge with a gap."""
    d = depth - 0.01  # up to the sidewalk, not into it
    lawn = K.ground_mat("town_lawn", "#5E8A44", "#3E6A2E", scale=0.6, bump=0.25)
    out = [box(f"{name}_lawn", col, (0, d / 2, -0.006), (w, d, 0.012), lawn)]  # the plot stands at kerb height
    out.append(box(f"{name}_path", col, (path_x, d / 2, 0.015), (1.2, d, 0.04), mat("paving", "#B8B0A2")))  # set into the lawn
    for k, (a, b) in enumerate(((-w / 2 + 0.2, path_x - 0.8), (path_x + 0.8, w / 2 - 0.2))):
        if b - a > 0.6:
            out.append(arch.hedge(col, f"{name}_hedge{k}", a, b, depth - 0.35, 0.8, 0.5, seed=rng.randrange(10 ** 6)))
    return out


def side_windows(col, name, side_x, depth, H, floors, fh, ground_z, era, night, rng):
    """Windows on a corner building's side, the wall that faces the cross street (a corner building has two fronts):
    a frame, glass and a sill on each floor, in the building's own frame (side_x: the side wall's outer face)."""
    out = []
    sx = 1 if side_x > 0 else -1
    trim = mat("trim", "#E2DCCC")
    n = max(2, int(depth / 3.4))
    for f in range(floors):
        for i in range(n):
            y = -depth + depth * (i + 0.5) / n
            z = ground_z + f * fh + 0.9
            lit = night and rng.random() < 0.35
            out.append(box(f"{name}_sf{f}{i}", col, (side_x + sx * 0.03, y, z + 0.75), (0.06, 1.22, 1.72), trim))
            out.append(box(f"{name}_sw{f}{i}", col, (side_x + sx * 0.065, y, z + 0.75), (0.03, 1.0, 1.5),
                           mat("roomlit", "#FFB870") if lit else mat("plastic_glass", "#1C232B")))
            out.append(box(f"{name}_ss{f}{i}", col, (side_x + sx * 0.1, y, z - 0.05), (0.18, 1.3, 0.08), trim))
    return out


def _reach(objs):
    """What juts out in front of a building's face, by height: a flat list z0, z1, metres, ... in its own frame (front
    at y = 0, ground at z = 0). Awnings, balconies, porch roofs, canopies: a street tree must clear them even where
    they are too thin for a ray to find (rails, arms, valances)."""
    out = []
    # the parts and their children, found in one look through the file (Object.children looks through all of it for
    # each part: 61000 times in the true facts video's build)
    ids = set(objs)
    kids = [x for x in bpy.data.objects if x.parent is not None and x.parent in ids]
    for o in [*objs, *kids]:
        if o.type != "MESH":
            continue
        if "reach" in o:  # measured before it was merged
            out += list(o["reach"])
            continue
        mw = o.matrix_basis if o.parent is None else o.parent.matrix_basis @ o.matrix_basis
        cs = [mw @ Vector(c) for c in o.bound_box]
        y = max(c.y for c in cs) / M
        if y > 0.25:
            out += [min(c.z for c in cs) / M, max(c.z for c in cs) / M, y]
    return out


def stand(objs, x, y, facing, z=KERB, name="plot", col=None):
    """Stand a building (built facing +Y round its centre) on its plot at (x, y), turned to face its street."""
    pivot = bpy.data.objects.new(name, None)
    (col or bpy.context.scene.collection).objects.link(pivot)
    pivot.location = (x * M, y * M, z * M)
    pivot.rotation_euler = (0, 0, {"+y": 0.0, "-y": math.pi, "+x": -math.pi / 2, "-x": math.pi / 2}[facing])
    for ob in objs:
        if ob.parent is None:
            ob.parent = pivot
    return pivot


# ----------------------------------------------------------------------------- a town

SHOP_NAMES = ["Bakery", "Books", "Grocer", "Tailor", "Pharmacy", "Hardware", "Florist", "Butcher", "Barber", "Post Office", "Toys",
              "Tea Room", "Bank", "Cobbler", "Fishmonger", "Corner Cafe", "Newsagent", "Ironmonger"]


MERGE = True  # merge each building and street into one object (off: every part apart, for the part-by-part check)
DOOR_LEAF = ("leaf", "panel", "knob")  # arch.door's parts that swing with its leaf


def _merge(objs, name, always=False, col=None):
    """One object from a far building's many parts: a far building needs no separate pieces, and a town of fewer
    objects builds and renders faster. The parts' meshes are put together directly (no modifiers are used on them, so
    nothing is lost); lights and empties stay as they are."""
    meshes = [o for o in objs if o.type == "MESH"]
    if len(meshes) < 2 or len({o.parent for o in meshes}) > 1 or not (MERGE or always):
        return objs
    rest = [o for o in objs if o.type != "MESH"]
    mats, bm = [], bmesh.new()
    for o in meshes:
        remap = []
        for m in o.data.materials:
            if m not in mats:
                mats.append(m)
            remap.append(mats.index(m))
        nv, nf = len(bm.verts), len(bm.faces)
        bm.from_mesh(o.data)  # adds to what is already there
        bm.verts.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        # into the frame the parts share (their parent's, or the world's)
        bmesh.ops.transform(bm, matrix=o.matrix_basis, verts=bm.verts[nv:])
        if remap:
            for f in bm.faces[nf:]:
                f.material_index = remap[f.material_index]
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    # into the parts' collection (col, when the caller knows it: users_collection lists every collection's objects
    # each time it is read)
    for c in ((col,) if col is not None else meshes[0].users_collection):
        c.objects.link(ob)
    ob.parent = meshes[0].parent
    # the parts go in one batch: every removal looks through the whole file, and one at a time (a temporary mesh per
    # part as well) a town's 1360 buildings took 19 of a 28-minute build (the true facts video, 2026-12-10)
    # (each merge removes its own parts: kept for one batch per town, the parts slowed every object made after them and
    # the batch took 12 minutes of a five-town build, 2026-12-14)
    olds = {o.data for o in meshes}
    bpy.data.batch_remove(meshes)
    bpy.data.batch_remove([m for m in olds if m.users == 0])
    return [ob] + rest


_FAR_WALLS = {"old": [("stucco", "#D8CBB0"), ("stucco", "#C9B89A"), ("stone", "#B8B0A2"), ("medieval", "#B5A58A")],
              "new": [("brick", "#8A4A3A"), ("brick", "#7A3E32"), ("stucco", "#D8CBB0"), ("brownstone", "#9A6A52"), ("stucco", "#C9B89A"),
                      ("stone", "#B8B0A2")]}


def far_block(col, name, w, era, night, rng, tall=False, avoid=()):
    """A city building for the far rows (seen across or down a street): a front door or a shop with its sign and
    awning, windows up every floor, a cornice and a roof, merged into one object. Built facing +Y, front at y = 0."""
    d = rng.uniform(10.0, 14.0)
    h = rng.uniform(15.0, 26.0) if tall else rng.uniform(9.0, 16.0)
    wall, colr = rng.choice(_FAR_WALLS["old" if era in OLD else "new"])
    seed = rng.randrange(10 ** 6)
    names = arch.shop_names(era)
    while names[seed % len(names)] in avoid:  # (its trade, if it is a shop, comes from the seed)
        seed += 1
    is_shop = rng.random() < 0.45 and not tall
    parts = arch.backdrop_block(name, col, 0.0, -d / 2, w - 0.01, d, h, wall, colr, roof=rng.choice(["slate", "roof", None]),
                                roof_col=rng.choice(["#4A4E52", "#9A4A32", "#5A4A42"]), facing=1.0, night=night,
                                seed=seed, ground="shop" if is_shop else "door", cornice_over=0.0, era=era)
    reach = _reach(parts)
    merged = _merge(parts, name, col=col)
    merged[0]["reach"] = reach
    merged[0]["trade"] = names[seed % len(names)] if is_shop else ""
    return merged, d


def far_house(col, name, w, era, night, rng):
    """A family house for the far rows: the front door under a porch roof and a big window below, two windows
    upstairs, a pitched roof with a chimney, merged into one object. Built facing +Y, front at y = 0."""
    d, H = rng.uniform(8.0, 10.0), 6.0
    wall = mat(rng.choice(["brick", "stucco", "wood"]) if era not in OLD else rng.choice(["stucco", "medieval"]),
               rng.choice(["#8A4A3A", "#E3D6BC", "#C9B89A", "#B5A58A", "#9AA4A8", "#D9CFC0"]))
    trim = mat("trim", "#EEE8DC")
    out = [box(f"{name}_body", col, (0, -d / 2, H / 2), (w, d, H), wall)]
    dx = rng.choice([-1, 1]) * (w / 2 - 1.7)
    px, pw = -dx * 0.55, min(2.6, w / 2 - 0.8)
    for k, (cx, z0, z1, ww) in enumerate(((px, 0.75, 2.25, pw), (dx, 3.8, 5.1, 1.0), (px, 3.8, 5.1, 1.2))):
        lit = night and rng.random() < 0.4
        out.append(box(f"{name}_wf{k}", col, (cx, 0.03, (z0 + z1) / 2), (ww + 0.16, 0.06, z1 - z0 + 0.16), trim))
        out.append(box(f"{name}_w{k}", col, (cx, 0.0675, (z0 + z1) / 2), (ww, 0.015, z1 - z0),
                       mat("roomlit", "#FFB870") if lit else mat("plastic_glass", "#1C232B")))
        out.append(box(f"{name}_ws{k}", col, (cx, 0.1, z0 - 0.06), (ww + 0.3, 0.16, 0.08), trim))
    out.append(box(f"{name}_doorframe", col, (dx, 0.03, 1.19), (1.26, 0.06, 2.38), trim))
    out.append(box(f"{name}_door", col, (dx, 0.0675, 1.15), (1.0, 0.015, 2.3), mat("door", rng.choice(["#2A3A5A", "#6A2A2A", "#2A4A3A", "#3A2A20"]))))
    out.append(box(f"{name}_step", col, (dx, 0.4, 0.09), (1.5, 0.8, 0.18), mat("stone", "#A8A49C")))
    out.append(box(f"{name}_porch", col, (dx, 0.55, 2.65), (1.9, 1.1, 0.12), trim))
    out.append(_gable(f"{name}_roof", col, -w / 2 - 0.4, w / 2 + 0.4, 0.5, -d - 0.5, H, rng.uniform(2.4, 3.2),
                      mat(rng.choice(["slate", "roof"]), rng.choice(["#4A4E52", "#9A4A32", "#5A4A42"]))))
    out.append(box(f"{name}_chimney", col, ((w / 2 - 1.2) * rng.choice([-1, 1]), -d * 0.35, H + 2.2), (0.8, 0.8, 2.6), mat("brick", "#8A4A3A")))
    for sx in (-1, 1):  # a house has windows on its sides too (a hall, a kitchen, the stairs), not blank walls
        out += side_windows(col, f"{name}_side{'l' if sx < 0 else 'r'}", sx * w / 2, d, H, 2, 3.0, 0.0, era, night, rng)
    reach = _reach(out)
    merged = _merge(out, name, col=col)
    merged[0]["reach"] = reach
    return merged, d


def frontage(col, name, x0, x1, street_c, side, era, night, rng, district, along="x", far=False, walk=SIDEWALK, only=None):
    """Buildings along one side of a street from x0 to x1 (along x at y = street_c, or along y at x = street_c), on
    the `side` (-1 or +1) of it, facing it. Downtown: shops and flats with narrow alleys now and then, built out to the
    corners. Residential: detached houses with front gardens and a gap between each (a driveway or side passage).
    far: simpler buildings, merged, for the rows only seen from a distance; "tall" for the skyline behind them.
    only: {"kind": shop | house | terrace | apartment, "label": its sign}: just that one building, the whole width
    (a story's own building: the bakery on Pudding Lane)."""
    out = []
    face = ({-1: "+y", 1: "-y"} if along == "x" else {-1: "+x", 1: "-x"})[side]
    swap = face in ("-y", "+x")  # turned round to face its street, a building's left and right swap
    edge = street_c + side * (ROAD_W / 2 + walk)  # the back of the sidewalk
    city = district in ("downtown", "tall")
    x, k, recent = x0, 0, []  # the last few shops' trades: two bakeries side by side is not a real street
    while x < x1 - 4:
        if only:
            kind, w, gap = only["kind"], x1 - x0, 0.0
            setback = rng.uniform(4.0, 6.0) if kind == "house" else 0.0
        elif city:
            kind = "far" if far else rng.choices(["shop", "terrace", "apartment"], [0.55, 0.25, 0.2])[0]
            w = {"far": rng.uniform(6.0, 10.0), "shop": rng.uniform(7.0, 10.0), "terrace": rng.uniform(5.5, 6.5), "apartment": rng.uniform(14.0, 18.0)}[kind]
            gap = rng.choice([0.0, 0.0, 0.0, 1.8])  # mostly built wall to wall, an alley now and then
            setback = 0.0
        else:
            kind, w, gap, setback = "far_house" if far else "house", rng.uniform(8.5, 11.0), rng.uniform(3.0, 5.0), rng.uniform(4.0, 6.0)
        if only:
            pass
        elif x + w > x1:
            if not city or x1 - x < 4.5:
                break
            w = x1 - x  # the last one built out to the corner
        elif city and x1 - (x + w + gap) < 4.5:
            w, gap = x1 - x, 0.0  # no room for one more: built out to the corner
        cx = x + w / 2
        nm = f"{name}{k}"
        before = set(bpy.data.objects)
        if kind == "far":
            objs, d = far_block(col, nm, w, era, night, rng, tall=district == "tall", avoid=recent[-3:])
            recent.append(objs[0].get("trade", ""))
        elif kind == "far_house":
            objs, d = far_house(col, nm, w, era, night, rng)
        elif kind == "shop":
            trade = (only or {}).get("label") or rng.choice([t for t in (arch.PERIOD_SHOP_NAMES if era in OLD else SHOP_NAMES) if t not in recent[-4:]])
            recent.append(trade)
            objs, d = shop(col, nm, w, era, night, rng, trade)
        elif kind == "terrace":
            objs, d = terrace(col, nm, w, era, night, rng)
        elif kind == "apartment":
            objs, d = apartment(col, nm, w, era, night, rng)
        else:
            objs, d = house(col, nm, w, era, night, rng)
            objs += [o for o in front_garden(col, f"{nm}_garden", w, setback, -(w / 2 - 1.7) if rng.random() < 0.5 else (w / 2 - 1.7), rng)]
        if not far and city and not only and (k == 0 or x + w + 4.5 >= x1):  # a corner: windows on the side street too
            H = max((o.dimensions.z / M for o in objs if o.name.split(".")[0].endswith("_front")), default=8.0)
            corner_x = -w / 2 if k == 0 else w / 2
            if swap:
                corner_x = -corner_x
            objs += side_windows(col, nm, corner_x, d, H, max(1, int(H / 3.3)), 3.3, 0.6, era, night, rng)
        made = [o for o in set(bpy.data.objects) - before if o.parent is None]
        reach = _reach(made)
        # the story's own building keeps its door's leaf apart: it opens (builder._street_door)
        leaf = [o for o in made if only and o.type == "MESH"
                and o.name.split(".")[0].startswith(tuple(f"{nm}_door_{p}" for p in DOOR_LEAF))]
        made = _merge([o for o in made if o not in leaf], f"{nm}_building", col=col) + leaf  # one object: the parts never move apart, and the town stays light
        depth_at = edge + side * setback
        plot = stand(made, cx, depth_at, face, name=f"{nm}_plot", col=col) if along == "x" else stand(made, depth_at, cx, face, name=f"{nm}_plot", col=col)
        plot["reach"] = reach
        out += made
        if only:
            break
        if not city and x - x0 > 18.0 and x1 - (x + w) > 18.0 and rng.random() < 0.6:
            # a tree in the back garden: houses stand among trees, and a gap between two houses shows leaves, not a
            # bare field (clear of the corners, where the side street's houses stand)
            along_at, back_at = cx + rng.uniform(-w / 3, w / 3), depth_at + side * (d + rng.uniform(3.0, 6.0))
            kind, h = rng.randrange(TREE_KINDS), rng.uniform(8.0, 11.0)
            gt = _instance(col, f"{nm}_gardentree", f"tree{kind}", lambda: _tree_parts(col, kind),
                           ((along_at, back_at) if along == "x" else (back_at, along_at)) + (KERB - 0.05,), turn=rng.uniform(0, math.tau), scale=h / 7.5)
            gt["fit"] = "garden"
            out.append(gt)
        x += w + gap
        k += 1
    return out


def _ground(col, name, x0, x1, y0, y1, kind, top=KERB - 0.02, bottom=-0.3):
    """The ground of a block behind its sidewalks, up to just under kerb height: back gardens (grass) where people
    live, paved yards downtown. Nothing stands over a void."""
    m = (K.ground_mat("town_lawn", "#5E8A44", "#3E6A2E", scale=0.6, bump=0.25) if kind == "lawn" else mat("concrete", "#8E887E"))
    return box(name, col, ((x0 + x1) / 2, (y0 + y1) / 2, (top + bottom) / 2), (x1 - x0, y1 - y0, top - bottom), m)


def town(col, era="industrial", night=False, seed=1, extent=110.0, blocks=(-80.0, 0.0, 80.0), back=70.0, main_walk=5.0,
          hero=None, info=None):
    """A whole neighbourhood round a main street along x at y = 0, closed in on every side the way a real one is
    (owner, 2026-12-03: "the ends of the streets you can see the void … there needs to be other buildings at the end
    to make it feel like a real neighbourhood and fully enclose the location"):

    - the main street is a high street: 5 m sidewalks (room for full trees clear of the shops' awnings), 3 m on
      the others
    - the main street ends at T-junctions with end streets at x = -extent and +extent, with buildings across them
      that face straight down the main street
    - cross streets at `blocks` run from the main street to back streets at y = -back and +back, which close them
      the same way
    - every block is built all round: fronts on the main street, on its two side streets and on its back street, with
      back gardens or yards in the middle
    - beyond the ring of streets, more buildings face in, taller ones behind them make the skyline, and hills close
      the horizon
    Downtown is west of x = 0, houses are east of it. Street, plot and house sizes are real ones.

    hero: the story's own building, across the T-junction at one end, facing straight down the main street:
    {"end": "w" | "e", "kind": shop | house | terrace | apartment, "label": its sign, "width": metres}, or
    {"end": ..., "width": metres} alone to leave its plot empty (something else is built there). info (a dict) gets
    "hero": that building's objects (its plot is their parent). Every mesh made is marked ob["town"] (the visual
    check skips pairs inside the town: town.MERGE = False and check.solid_issues check those part by part)."""
    made_before = set(bpy.data.objects)
    rng = random.Random(seed)
    E, Yb, R, S, MW = extent, back, ROAD_W / 2, SIDEWALK, main_walk
    edges = [-E] + list(blocks) + [E]  # every street that runs along y: the two end streets and the cross streets
    corner = R + S  # from a street's centre line to the back of its sidewalk
    out = []

    def district(x):
        return "downtown" if x < 0 else "residential"

    # the ring and the streets inside it (streets along x own the corners: their sidewalks run to the other road)
    out += street(col, "main", -E + R, E - R, 0.0, era, night, rng, crossings=blocks, zebras=(-E + R + 2.5, E - R - 2.5), walk=MW)
    for sy, nm in ((Yb, "backn"), (-Yb, "backs")):
        inner = -1 if sy > 0 else 1
        out += street(col, nm, -E + R, E - R, sy, era, night, rng, tees=[(c, inner, R) for c in blocks],
                      trims={inner: (0.0, 0.0), -inner: (-(2 * R + S), -(2 * R + S))}, every=13.5)
    for sx, nm in ((-E, "endw"), (E, "ende")):
        inner = 1 if sx < 0 else -1
        out += street(col, nm, -Yb - R, Yb + R, sx, era, night, rng, along="y", tees=[(0.0, inner, R + MW)],
                      trims={inner: (2 * R + S, 2 * R + S), -inner: (0.0, 0.0)}, every=13.5)
    for i, bx in enumerate(blocks):
        out += street(col, f"cross{i}n", R, Yb - R, bx, era, night, rng, along="y", walk_trim=(MW, S))
        out += street(col, f"cross{i}s", -Yb + R, -R, bx, era, night, rng, along="y", walk_trim=(S, MW))

    # the blocks inside the ring, built all round
    margin = 17.0  # the corner buildings of the long streets take this much of a side street
    for j in range(len(edges) - 1):
        a, b = edges[j] + corner, edges[j + 1] - corner
        dist = district((a + b) / 2)
        for sy in (-1, 1):
            n = "n" if sy > 0 else "s"
            near, far_ = sy * (R + MW), sy * (Yb - corner)  # the backs of the main street's and the back street's sidewalks
            out.append(_ground(col, f"ground_yard{j}{n}", a, b, min(near, far_), max(near, far_), "lawn" if dist == "residential" else "yard"))
            out += frontage(col, f"lot{j}{n}", a + 0.5, b - 0.5, 0.0, sy, era, night, rng, dist, walk=MW)
            out += frontage(col, f"backlot{j}{n}", a + 0.5, b - 0.5, sy * Yb, -sy, era, night, rng, dist, far=True)
            lo, hi = sorted((near + sy * margin, far_ - sy * margin))
            if hi - lo > 6.0:  # the side streets: buildings between the corner buildings
                out += frontage(col, f"sidelot{j}{n}a", lo, hi, edges[j], 1, era, night, rng, dist, along="y")
                out += frontage(col, f"sidelot{j}{n}b", lo, hi, edges[j + 1], -1, era, night, rng, dist, along="y")

    # outside the ring: buildings facing in across every street, then the skyline, then hills on the horizon
    deep = 60.0
    for sy in (-1, 1):
        n = "n" if sy > 0 else "s"
        y0 = sy * (Yb + corner)
        for x0, x1 in ((-E - corner - deep, 0.0), (0.0, E + corner + deep)):
            dist = district((x0 + x1) / 2)
            out.append(_ground(col, f"ground_out{n}{int(x0)}", x0, x1, min(y0, y0 + sy * deep), max(y0, y0 + sy * deep), "lawn" if dist == "residential" else "yard"))
            # along the back street only as far as its sidewalk goes: past the corner, these fronts (steps, awnings)
            # would run into the end street's row
            a, b = max(x0, -E - corner), min(x1, E + corner)
            out += frontage(col, f"outlot{n}{int(x0)}", a + 0.5, b - 0.5, sy * Yb, sy, era, night, rng, dist, far=True)
            out += frontage(col, f"sky{n}{int(x0)}", x0 + 0.5, x1 - 0.5, sy * (Yb + 30.0), sy, era, night, rng,
                            "tall" if dist == "downtown" else dist, far=True)
    for sx in (-1, 1):
        e = "w" if sx < 0 else "e"
        x0 = sx * (E + corner)
        dist = district(sx)
        out.append(_ground(col, f"ground_out{e}", min(x0, x0 + sx * deep), max(x0, x0 + sx * deep), -Yb - corner, Yb + corner, "lawn" if dist == "residential" else "yard"))
        # straight down the main street: full buildings (the story's own in the middle, if it has one); along the
        # rest, the far ones
        if hero and hero.get("end") == e:
            g = hero.get("width", 12.0) / 2 + 0.25
            out += frontage(col, f"endlot{e}a", -24.0, -g, sx * E, sx, era, night, rng, dist, along="y")
            out += frontage(col, f"endlot{e}b", g, 24.0, sx * E, sx, era, night, rng, dist, along="y")
            if hero.get("kind"):
                own = frontage(col, f"hero{e}", -g + 0.25, g - 0.25, sx * E, sx, era, night, rng, dist, along="y",
                               only={"kind": hero["kind"], "label": hero.get("label")})
                out += own
                if info is not None:
                    info["hero"] = own
        else:
            out += frontage(col, f"endlot{e}", -24.0, 24.0, sx * E, sx, era, night, rng, dist, along="y")
        out += frontage(col, f"endlot{e}s", -Yb - corner + 0.5, -24.5, sx * E, sx, era, night, rng, dist, along="y", far=True)
        out += frontage(col, f"endlot{e}n", 24.5, Yb + corner - 0.5, sx * E, sx, era, night, rng, dist, along="y", far=True)
        out += frontage(col, f"sky{e}", -Yb - corner + 0.5, Yb + corner - 0.5, sx * (E + 30.0), sx, era, night, rng,
                        "tall" if dist == "downtown" else dist, along="y", far=True)
    out = _fit_trees(out)  # every tree clear of the buildings beside it
    reach = max(E, Yb) + deep + 60.0
    out.append(_ground(col, "town_ground", -reach - 120, reach + 120, -reach - 120, reach + 120, "lawn", top=-0.02, bottom=-0.6))  # deeper than the yards: no two undersides on one level
    dy, dx = Yb + deep + 50, E + deep + 50  # each line of hills as long as its side, so they meet at the corners
    for k, (rot, d, half) in enumerate(((0.0, dy, dx), (math.pi, dy, dx), (math.pi / 2, dx, dy), (-math.pi / 2, dx, dy))):
        h = arch.hills(col, f"town_hills{k}", -d, x0=-half - 20, x1=half + 20, seed=seed + k)
        h.rotation_euler = (0.0, 0.0, rot)
        out.append(h)
    for o in set(bpy.data.objects) - made_before:
        if o.type == "MESH":
            o["town"] = True
    return out
