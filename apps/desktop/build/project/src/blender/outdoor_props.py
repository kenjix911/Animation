"""The kit's outdoor and odd things made real (owner, 2026-12-04: every kit piece realistic). Same kinds, footprints,
heights and seats as the kit's, built on furniture.py's and fittings.py's shapes and materials: picket fences, flowers
with real leaves, a campfire in a ring of real rocks, a canvas tent on its guy ropes, a headstone, a car, a picnic
table, a swing set and a slide, a traffic light, a red telephone kiosk, a skip, a stone fountain, a bronze cannon on
spoked wheels, an anchor, a log, a ribbed pumpkin, a scarecrow, a flag in the wind, railings, balloons, a wrapped
present, a cake, a decorated fir, a suitcase, an iron cage, a cauldron, an anvil, a spinning wheel, a telescope, a
mine cart on its rails, a sarcophagus, an obelisk, rubble, a broken wall, a charred beam, a stone arch, a cactus.

Every maker takes the kit's arguments (p, s, c, m, rnd; era and night when the builder gives them) and builds in the
kit's units, centred on the origin, standing on z = 0, its front toward +y."""

import math

import bmesh
import bpy
from mathutils import Matrix, Vector

import arch
import furniture as F
import fittings as G
from arch import M
from furniture import OLD, PERIOD, box, turn, path, rod, Blocks, brass, iron, paint, upholstery, linen, wax, wood, glow
from fittings import porcelain, chrome, steel, plastic, glass, stone, _torus, _sheet


def _bark():
    return F.mat("bark", "#5A4A3A")


def _rock(p, name, at, size_u, seed, squash=0.6):
    """A real rock (land.py's) of size_u units at `at` (units)."""
    import land
    ob = land.rock_shape(p.col, f"{p.name}_{name}", size_u / M, seed, squash)
    ob.location = Vector(at)
    p.parts.append(F.centre(ob))
    return ob


def _prism(p, name, outline, y0, y1, material, bev=0.03, loc=(0, 0, 0)):
    """A shape drawn in x-z (outline points) and pushed along y from y0 to y1 (a headstone, an anvil, an arch stone)."""
    bm = bmesh.new()
    vs = [bm.verts.new((x, y0, z)) for x, z in outline]
    f = bm.faces.new(vs)
    ex = bmesh.ops.extrude_face_region(bm, geom=[f])
    bmesh.ops.translate(bm, verts=[e for e in ex["geom"] if isinstance(e, bmesh.types.BMVert)], vec=(0, y1 - y0, 0))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    if bev:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bev, segments=2, affect="EDGES", profile=0.5, clamp_overlap=True)
    return F._obj(p, name, bm, material, loc=loc)


def _fluted(p, name, radius, z0, z1, ribs, depth, material, at=(0, 0, 0), taper=0.0, round_top=False, seg=72, rows=14, shape=None):
    """A ribbed upright (a pumpkin's lobes, a cactus's ribs): `ribs` grooves `depth` deep round it; shape(t): its
    radius up its height (t 0..1)."""
    bm = bmesh.new()
    rings = []
    for j in range(rows + 1):
        t = j / rows
        r0 = radius * (1.0 - taper * t) * (shape(t) if shape else 1.0)
        if round_top:
            r0 *= math.sqrt(max(0.0, 1.0 - max(0.0, (t - 0.7) / 0.3) ** 2))
        rings.append([bm.verts.new((math.cos(a) * r0 * (1 - depth * (0.5 - 0.5 * math.cos(ribs * a))), math.sin(a) * r0 * (1 - depth * (0.5 - 0.5 * math.cos(ribs * a))),
                                    z0 + (z1 - z0) * t)) for a in (math.tau * i / seg for i in range(seg))])
    for j in range(rows):
        for i in range(seg):
            fc = bm.faces.new((rings[j][i], rings[j][(i + 1) % seg], rings[j + 1][(i + 1) % seg], rings[j + 1][i]))
            fc.smooth = True
    bm.faces.new(list(reversed(rings[0])))
    top = rings[-1]
    if round_top:
        c = bm.verts.new((0, 0, z1 + 0.001))
        for i in range(seg):
            fc = bm.faces.new((top[i], top[(i + 1) % seg], c))
            fc.smooth = True
    else:
        bm.faces.new(top)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return F._obj(p, name, bm, material, loc=at)


def _wheel(p, name, at, r, width, wood_m, iron_m, spokes=10, axis="x"):
    """A spoked wheel turning about x (a cannon's, a cart's) or y (a spinning wheel's) at `at` (units): an iron tyre,
    a felloe, a hub, spokes."""
    x, y, z = at
    rot = (0, math.pi / 2, 0) if axis == "x" else (math.pi / 2, 0, 0)
    turn(p, f"{name}tyre", [(r - 0.08, -width / 2), (r, -width / 2), (r, width / 2), (r - 0.08, width / 2)], (x, y, z), iron_m, seg=28, rot=rot, cap=False)
    turn(p, f"{name}felloe", [(r - 0.26, -width / 2 + 0.02), (r - 0.07, -width / 2 + 0.02), (r - 0.07, width / 2 - 0.02), (r - 0.26, width / 2 - 0.02)], (x, y, z), wood_m,
         seg=28, rot=rot, cap=False)
    turn(p, f"{name}hub", [(0.0, -width / 2 - 0.12), (0.16, -width / 2 - 0.12), (0.2, 0.0), (0.16, width / 2 + 0.12), (0.0, width / 2 + 0.12)], (x, y, z), wood_m, seg=14,
         rot=rot)
    for k in range(spokes):
        a = math.tau * k / spokes
        d = Vector((0.0, math.cos(a), math.sin(a))) if axis == "x" else Vector((math.cos(a), 0.0, math.sin(a)))
        rod(p, f"{name}spoke{k}", tuple(Vector(at) + d * 0.15), tuple(Vector(at) + d * (r - 0.2)), 0.045, wood_m, seg=6)


# ----------------------------------------------------------------------------- gardens, parks and streets

def fence(p, s, c, m, rnd, era=None, **_):
    """A fence: white pickets with pointed tops on two rails between posts (weathered planks in an old place)."""
    old = era in OLD
    w = F.mat("wood", c or "#8A7A62") if old else paint(c or "#F2EEE6")
    for sd in (-1, 1):
        box(p, f"post{'l' if sd < 0 else 'r'}", (sd * 3.0 * s, -0.22 * s, 1.4 * s), (0.3 * s, 0.3 * s, 2.8 * s), w, bev=0.03 * s)
        turn(p, f"cap{'l' if sd < 0 else 'r'}", [(0.0, 0.0), (0.2 * s, 0.0), (0.0, 0.22 * s)], (sd * 3.0 * s, -0.22 * s, 2.8 * s), w, square=True)
    for k, z in enumerate((0.7, 2.1)):
        box(p, f"rail{k}", (0, -0.21 * s, z * s), (5.7 * s, 0.14 * s, 0.26 * s), w, bev=0.02 * s)
    pickets = Blocks()
    n = 9
    for i in range(n):
        x = (-2.6 + i * 5.2 / (n - 1)) * s
        h = (2.45 + (rnd.uniform(-0.15, 0.1) if old else 0.0)) * s
        pw = (0.4 if not old else rnd.uniform(0.45, 0.55)) * s
        col = c or ("#F2EEE6" if not old else rnd.choice(["#8A7A62", "#7A6A52", "#948470"]))
        pickets.box((x, 0.0, h / 2 + 0.05 * s), (pw, 0.1 * s, h), col, 0.01 * s)
        pickets.box((x, 0.0, h + 0.05 * s), (pw / math.sqrt(2), 0.1 * s, pw / math.sqrt(2)), col, 0.0, turn_y=math.pi / 4)  # the point
    pickets.part(p, "pickets", F._attr_mat("pickets_old" if old else "pickets", 0.6))
    return p.done((6.3 * s, 0.5 * s))


def flowers(p, s, c, m, rnd, era=None, **_):
    """A clump of flowers: leaves at the foot, stems curving up, each flower a ring of petals round its middle."""
    cols = [c] if c else ["#E8342E", "#F2C230", "#E86AA8", "#8A5AD8", "#F4F0E6"]
    stem = F._shader("stem", "#3E7A34", 0.7)
    spots = []
    petals = Blocks()
    hearts = Blocks()
    for i in range(8):
        a, r = rnd.uniform(0, math.tau), rnd.uniform(0.1, 0.75) * s
        base = Vector((math.cos(a) * r, math.sin(a) * r, 0.0))
        top = base + Vector((rnd.uniform(-0.2, 0.2) * s, rnd.uniform(-0.2, 0.2) * s, rnd.uniform(0.6, 0.95) * s))
        path(p, f"stem{i}", [base + Vector((0, 0, -0.02)), base.lerp(top, 0.5) + Vector((0.04 * s, 0, 0)), top], [0.025 * s, 0.022 * s, 0.018 * s], stem, seg=5)
        col = cols[i % len(cols)]
        for k in range(6):
            b = k * math.tau / 6
            petals.box(tuple(top + Vector((math.cos(b) * 0.1 * s, math.sin(b) * 0.1 * s, 0.01 * s))), (0.15 * s, 0.08 * s, 0.02 * s), col, 0.01 * s, turn_y=0.0)
        hearts.cyl(tuple(top + Vector((0, 0, 0.035 * s))), 0.05 * s, 0.04 * s, "#E8B830", seg=8)  # standing up out of the petals
        for k in range(3):
            q = base + Vector((rnd.uniform(-0.15, 0.15) * s, rnd.uniform(-0.15, 0.15) * s, rnd.uniform(0.05, 0.3) * s))
            spots.append((q / M, Vector((rnd.uniform(-0.6, 0.6), rnd.uniform(-0.6, 0.6), 0.7)).normalized(), rnd))
    petals.part(p, "petals", F._attr_mat("petals", 0.5, sheen=0.4))
    hearts.part(p, "hearts", F._attr_mat("hearts", 0.7))
    leaves = arch._leaves(f"{p.name}_leaves", p.col, spots, base="#3E6A2E", size=(0.06, 0.1))
    p.parts.append(F.centre(leaves))
    return p.done((2.0 * s, 2.0 * s))


def campfire(p, s, c, m, rnd, era=None, **_):
    """A campfire: a ring of real rocks, logs leaning together, glowing embers, flames, its light."""
    for i in range(9):
        a = i * math.tau / 9 + rnd.uniform(-0.1, 0.1)
        _rock(p, f"stone{i}", (math.cos(a) * 1.25 * s, math.sin(a) * 1.25 * s, 0.0), rnd.uniform(0.55, 0.75) * s, rnd.randint(0, 99999), squash=0.7)
    for i in range(5):
        a = i * math.tau / 5
        rod(p, f"log{i}", (math.cos(a) * 0.85 * s, math.sin(a) * 0.85 * s, 0.12 * s), (math.cos(a) * 0.12 * s, math.sin(a) * 0.12 * s, 1.15 * s), 0.13 * s, _bark(), seg=8)
    turn(p, "embers", [(0.0, 0.0), (0.7 * s, 0.0), (0.6 * s, 0.1 * s), (0.0, 0.18 * s)], (0, 0, 0.0), glow("#FF5A1A", 6.0), seg=16)
    for k, (x, y, h, r) in enumerate(((0.0, 0.0, 1.7, 0.42), (0.25, 0.1, 1.2, 0.28), (-0.22, -0.12, 1.05, 0.26), (0.05, -0.25, 0.9, 0.22))):
        F._flame(p, f"fire{k}", (x * s, y * s, 0.2 * s), h * s, r * s, 12.0)
    p.light((0, 0, 1.6 * s), 520.0 * s * s, "#FF9A4A", 0.6)
    return p.done((3.2 * s, 3.2 * s))


def tent(p, s, c, m, rnd, era=None, **_):
    """A ridge tent: canvas over a ridge pole on two uprights, the door flaps tied back, guy ropes to pegs."""
    can = upholstery(c or "#C8A878")
    pole = wood("#6E5236")
    hw, L, H = 2.1 * s, 4.2 * s, 3.2 * s
    for sd in (-1, 1):  # the two sides, sagging a little between the ends
        nm = "l" if sd < 0 else "r"
        bm = bmesh.new()
        n = 10
        grid = []
        for i in range(n + 1):
            y = -L / 2 + L * i / n
            sag = 0.12 * s * math.sin(math.pi * i / n)
            grid.append([bm.verts.new((0.0 + sd * 0.02 * s, y, H - 0.05 * s)), bm.verts.new((sd * (hw / 2 + 0.02 * s), y, H / 2 - sag)),
                         bm.verts.new((sd * hw, y, 0.05 * s))])
        for i in range(n):
            for j in range(2):
                f = bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]))
                f.smooth = True
        bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.04 * s)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        for f in bm.faces:
            f.smooth = True
        F._obj(p, f"side{nm}", bm, can)
        _prism(p, f"back{nm}", [(0.0, H - 0.1 * s), (sd * hw * 0.98, 0.05 * s), (0.0, 0.05 * s)], -L / 2 - 0.02 * s, -L / 2 + 0.02 * s, can, bev=0.0)
        _prism(p, f"flap{nm}", [(0.0, H - 0.25 * s), (sd * hw * 0.98, 0.05 * s), (sd * hw * 0.6, 0.05 * s)], L / 2 - 0.02 * s, L / 2 + 0.02 * s, can, bev=0.0)
        for k, y in enumerate((-L / 2 + 0.3 * s, L / 2 - 0.3 * s)):
            rod(p, f"guy{nm}{k}", (sd * hw * 0.55, y, H * 0.55), (sd * (hw + 0.9 * s), y, 0.05 * s), 0.015 * s, linen("#D8CCB0"), seg=4)
            rod(p, f"peg{nm}{k}", (sd * (hw + 0.92 * s), y, -0.1 * s), (sd * (hw + 0.95 * s), y, 0.2 * s), 0.04 * s, pole, seg=6)
    rod(p, "ridge", (0, -L / 2 - 0.15 * s, H + 0.02 * s), (0, L / 2 + 0.15 * s, H + 0.02 * s), 0.07 * s, pole, seg=8)
    for k, y in enumerate((-L / 2 - 0.1 * s, L / 2 + 0.1 * s)):
        rod(p, f"upright{k}", (0, y, 0.0), (0, y, H), 0.07 * s, pole, seg=8)
    return p.done((4.6 * s, 4.6 * s))


def gravestone(p, s, c, m, rnd, era=None, **_):
    """A headstone: weathered stone, a rounded top, a sunk panel for its name, on a low base; the grave in front
    grassed over."""
    st = stone(c or "#A8A49C")
    pts = [(-0.95 * s, 0.35 * s), (0.95 * s, 0.35 * s), (0.95 * s, 2.45 * s)] + [(math.cos(a) * 0.95 * s, 2.45 * s + math.sin(a) * 0.55 * s) for a in
                                                                                 (math.pi * k / 10 for k in range(1, 10))] + [(-0.95 * s, 2.45 * s)]
    _prism(p, "slab", pts, -0.2 * s, 0.2 * s, st, bev=0.04 * s)
    box(p, "panel", (0, 0.22 * s, 1.75 * s), (1.2 * s, 0.04 * s, 0.9 * s), stone("#8E8A82"), bev=0.01 * s)
    box(p, "base", (0, 0, 0.2 * s), (2.3 * s, 0.7 * s, 0.4 * s), st, bev=0.04 * s)
    box(p, "mound", (0, 2.15 * s, 0.05 * s), (2.0 * s, 3.5 * s, 0.4 * s), F.mat("grass", "#5E8A42"), bev=0.18 * s, soft=True)
    return p.done((2.4 * s, 4.4 * s))


def picnic_table(p, s, c, m, rnd, era=None, **_):
    """A picnic table: a top of planks on crossed legs, a bench of planks along its front."""
    w = F.mat("wood", c or "#9A7A58")
    planks = Blocks()
    for k in range(5):
        planks.box((0, (-1.6 + (k - 2) * 0.52) * s, 2.79 * s), (6.0 * s, 0.48 * s, 0.18 * s), c or "#9A7A58", 0.02 * s)
    for k in range(2):
        planks.box((0, (0.6 + (k - 0.5) * 0.55) * s, 1.88 * s), (6.0 * s, 0.5 * s, 0.18 * s), c or "#9A7A58", 0.02 * s)
    planks.part(p, "planks", w)
    for sd in (-1, 1):
        nm = "l" if sd < 0 else "r"
        rod(p, f"legf{nm}", (sd * 2.4 * s, 0.85 * s, 0.0), (sd * 2.4 * s, -1.6 * s, 2.7 * s), 0.12 * s, w, seg=6)
        rod(p, f"legb{nm}", (sd * 2.4 * s, -2.9 * s, 0.0), (sd * 2.4 * s, -1.0 * s, 2.7 * s), 0.12 * s, w, seg=6)
        box(p, f"bearer{nm}", (sd * 2.4 * s, -1.6 * s, 2.64 * s), (0.22 * s, 2.5 * s, 0.14 * s), w, bev=0.02 * s)
        box(p, f"seatbearer{nm}", (sd * 2.4 * s, 0.4 * s, 1.73 * s), (0.22 * s, 1.4 * s, 0.14 * s), w, bev=0.02 * s)
    # the sitter faces the table (turned: -Y), the bench's front edge the one by the table
    return p.done((6.2 * s, 5.4 * s), seat=(0, -0.07 * s, 1.97 * s, math.pi))


def swing_set(p, s, c, m, rnd, era=None, **_):
    """A swing set: two A-frames of steel tube, the top bar, two swings on chains."""
    met = paint(c or "#3E6EA8")
    for sd in (-1, 1):
        for k, y in enumerate((-1.2, 1.2)):
            rod(p, f"leg{'l' if sd < 0 else 'r'}{k}", (sd * 3.2 * s, y * s, 0.0), (sd * 3.05 * s, 0.0, 7.0 * s), 0.11 * s, met, seg=10)
        rod(p, f"brace{'l' if sd < 0 else 'r'}", (sd * 3.12 * s, -0.75 * s, 2.6 * s), (sd * 3.12 * s, 0.75 * s, 2.6 * s), 0.06 * s, met, seg=8)
    rod(p, "top", (-3.2 * s, 0, 7.05 * s), (3.2 * s, 0, 7.05 * s), 0.13 * s, met, seg=12)
    seat = plastic("#2E3A4E")
    for k, x in enumerate((-1.4, 1.4)):
        for sd in (-1, 1):
            rod(p, f"chain{k}{'l' if sd < 0 else 'r'}", ((x + sd * 0.6) * s, 0, 6.95 * s), ((x + sd * 0.6) * s, 0, 2.48 * s), 0.025 * s, steel(), seg=5)
        box(p, f"seat{k}", (x * s, 0, 2.4 * s), (1.4 * s, 0.6 * s, 0.12 * s), seat, bev=0.05 * s, soft=True)
    return p.done((6.6 * s, 2.6 * s))


def slide(p, s, c, m, rnd, era=None, **_):
    """A playground slide: a ladder up to a railed platform, a chute with raised sides curving down to the ground."""
    met = steel("#B8BCC0")
    col = plastic(c or "#F2C230")
    box(p, "platform", (0, -2.5 * s, 4.0 * s), (1.8 * s, 1.8 * s, 0.16 * s), met, bev=0.03 * s)
    for i, (x, y) in enumerate(((-0.85, -1.65), (0.85, -1.65), (-0.85, -3.35), (0.85, -3.35))):
        rod(p, f"post{i}", (x * s, y * s, 0.0), (x * s, y * s, 5.2 * s), 0.07 * s, met, seg=8)
    for sd in (-1, 1):
        rod(p, f"guard{'l' if sd < 0 else 'r'}", (sd * 0.85 * s, -3.35 * s, 5.0 * s), (sd * 0.85 * s, -1.65 * s, 5.0 * s), 0.05 * s, met, seg=8)
    for i in range(5):
        rod(p, f"rung{i}", (-0.85 * s, -3.4 * s, (0.6 + i * 0.75) * s), (0.85 * s, -3.4 * s, (0.6 + i * 0.75) * s), 0.04 * s, met, seg=6)
    bm = bmesh.new()  # the chute: a channel along its curve (a U in section), down from the platform to the ground
    n = 16
    prof = [(-0.75, 0.32), (-0.7, 0.0), (0.7, 0.0), (0.75, 0.32)]
    rows = []
    for i in range(n + 1):
        t = i / n
        y = -1.6 + t * 5.0
        z = 4.05 - 3.85 * (t - 0.18 * math.sin(math.pi * t))
        rows.append([bm.verts.new((px * s, y * s, (z + pz) * s)) for px, pz in prof])
    for i in range(n):
        for j in range(len(prof) - 1):
            f = bm.faces.new((rows[i][j], rows[i + 1][j], rows[i + 1][j + 1], rows[i][j + 1]))
            f.smooth = True
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.06 * s)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    for f in bm.faces:
        f.smooth = True
    F._obj(p, "chute", bm, col)
    rod(p, "leg", (0, 3.3 * s, 0.0), (0, 3.3 * s, 0.26 * s), 0.08 * s, met, seg=8)
    return p.done((2.0 * s, 7.0 * s))


def traffic_light(p, s, c, m, rnd, era=None, night=False, **_):
    """A traffic light: a steel pole on its base, a black head with three hooded lenses, one lit."""
    met = paint("#3A3E42")
    turn(p, "base", [(0.0, 0.0), (0.4 * s, 0.0), (0.35 * s, 0.4 * s), (0.18 * s, 0.6 * s), (0.0, 0.6 * s)], (0, 0, 0), met, seg=16)
    rod(p, "pole", (0, 0, 0.5 * s), (0, 0, 7.4 * s), 0.14 * s, met, seg=12)
    box(p, "head", (0, 0.3 * s, 8.4 * s), (0.9 * s, 0.7 * s, 2.4 * s), plastic("#1A1A1C"), bev=0.08 * s)
    box(p, "backboard", (0, 0.0, 8.4 * s), (1.3 * s, 0.06 * s, 2.8 * s), plastic("#121214"), bev=0.03 * s)
    cols = ["#E8342E", "#F2A830", "#3AD860"]
    on = 2 if rnd.random() < 0.6 else 0
    for i in range(3):
        z = (9.15 - i * 0.75) * s
        turn(p, f"lens{i}", [(0.0, 0.0), (0.27 * s, 0.0), (0.27 * s, 0.05 * s), (0.0, 0.08 * s)], (0, 0.66 * s, z), glow(cols[i], 6.0 if i == on else 0.5), seg=18,
             rot=(-math.pi / 2, 0, 0))
        G._hollow(p, f"hood{i}", (0, 0.85 * s, z + 0.12 * s), (0.66 * s, 0.4 * s, 0.4 * s), 0.04 * s, 0.35 * s, plastic("#1A1A1C"), bev=0.03 * s,
                  rot=(math.pi / 2, 0, 0))
    p.light((0, 1.2 * s, (9.15 - on * 0.75) * s), 40.0 * s * s, cols[on], 0.2)
    return p.done((1.0 * s, 1.2 * s))


def phone_booth(p, s, c, m, rnd, era=None, **_):
    """A red telephone kiosk: a domed roof, a lit sign under it, doors and sides of small glazed panes."""
    red = paint(c or "#B8201C")
    box(p, "plinth", (0, 0, 0.15 * s), (2.7 * s, 2.7 * s, 0.3 * s), red, bev=0.03 * s)
    for k, (x, y) in enumerate(((-1.2, -1.2), (1.2, -1.2), (-1.2, 1.2), (1.2, 1.2))):
        box(p, f"corner{k}", (x * s, y * s, 3.8 * s), (0.3 * s, 0.3 * s, 7.0 * s), red, bev=0.04 * s)
    panes = Blocks()
    for side, (cx, cy, ax) in enumerate(((0, 1.25, 0), (0, -1.25, 0), (1.25, 0, 1), (-1.25, 0, 1))):
        for r in range(8):
            for k in range(3):
                off = (-0.6 + k * 0.6) * s
                z = (1.0 + r * 0.62) * s
                c_ = (cx * s + (off if ax == 0 else 0.0), cy * s + (off if ax == 1 else 0.0), z + 0.3 * s)
                panes.box(c_, ((0.55 if ax == 0 else 0.03) * s, (0.03 if ax == 0 else 0.55) * s, 0.56 * s), "#B8201C")
    panes.part(p, "bars", red)
    box(p, "glazing", (0, 0, 3.8 * s), (2.44 * s, 2.44 * s, 5.0 * s), glass(), bev=0.0)
    box(p, "frieze", (0, 0, 6.65 * s), (2.6 * s, 2.6 * s, 0.7 * s), red, bev=0.03 * s)
    for k, (cx, cy, w, d) in enumerate(((0, 1.32, 1.8, 0.03), (0, -1.32, 1.8, 0.03), (1.32, 0, 0.03, 1.8), (-1.32, 0, 0.03, 1.8))):
        box(p, f"sign{k}", (cx * s, cy * s, 6.65 * s), (w * s, d * s, 0.36 * s), glow("#F6F2EA", 2.0), bev=0.0)
    q = math.sqrt(2)  # a square dome: the profile's radii are half-diagonals
    turn(p, "dome", [(0.0, 0.0), (1.45 * q * s, 0.0), (1.4 * q * s, 0.25 * s), (1.15 * q * s, 0.55 * s), (0.6 * q * s, 0.75 * s), (0.0, 0.8 * s)], (0, 0, 7.0 * s), red,
         square=True)
    return p.done((2.9 * s, 2.9 * s))


def dumpster(p, s, c, m, rnd, era=None, **_):
    """A skip: a steel bin with ribs and lifting pockets, a sloped front, two black lids, castors."""
    g = paint(c or "#2E5A3A")
    _prism(p, "bin", [(-2.5 * s, 0.35 * s), (2.5 * s, 0.35 * s), (2.5 * s, 3.0 * s), (-2.5 * s, 3.0 * s)], -1.4 * s, 1.4 * s, g, bev=0.05 * s)
    for k, x in enumerate((-1.7, 0.0, 1.7)):
        box(p, f"rib{k}", (x * s, 1.45 * s, 1.7 * s), (0.2 * s, 0.1 * s, 2.5 * s), g, bev=0.03 * s)
    for sd in (-1, 1):
        box(p, f"pocket{'l' if sd < 0 else 'r'}", (sd * 2.6 * s, 0, 2.4 * s), (0.2 * s, 1.0 * s, 0.4 * s), g, bev=0.03 * s)
    for k, x in enumerate((-1.25, 1.25)):
        box(p, f"lid{k}", (x * s, -0.05 * s, 3.1 * s), (2.45 * s, 2.95 * s, 0.12 * s), plastic("#1E1E22"), bev=0.04 * s, rot=(0.06, 0, 0))
    for i, (x, y) in enumerate(((-2.1, -1.1), (2.1, -1.1), (-2.1, 1.1), (2.1, 1.1))):
        turn(p, f"castor{i}", [(0.0, -0.1 * s), (0.17 * s, -0.1 * s), (0.17 * s, 0.1 * s), (0.0, 0.1 * s)], (x * s, y * s, 0.17 * s), plastic("#111111"), seg=12,
             rot=(0, math.pi / 2, 0))
    return p.done((5.2 * s, 3.0 * s))


def fountain(p, s, c, m, rnd, era=None, **_):
    """A stone fountain: a round basin with a moulded rim, water in it, a turned pedestal, a bowl above, water
    falling from it."""
    st = stone(c or "#C8C0B0", "ashlar")
    turn(p, "basin", [(0.0, 0.0), (3.2 * s, 0.0), (3.25 * s, 0.9 * s), (3.3 * s, 1.0 * s), (3.3 * s, 1.15 * s), (2.95 * s, 1.15 * s), (2.9 * s, 0.25 * s), (0.0, 0.25 * s)],
         (0, 0, 0), st, seg=40)
    water = F._shader("fountainwater", "#3A6A88", 0.03, coat=0.8)
    turn(p, "water", [(0.0, 0.0), (2.92 * s, 0.0), (2.92 * s, 0.06 * s), (0.0, 0.06 * s)], (0, 0, 0.9 * s), water, seg=40)
    turn(p, "pedestal", [(0.0, 0.0), (0.7 * s, 0.0), (0.6 * s, 0.25 * s), (0.4 * s, 0.4 * s), (0.32 * s, 2.0 * s), (0.5 * s, 2.4 * s), (0.0, 2.45 * s)], (0, 0, 0.2 * s),
         st, seg=24)
    turn(p, "bowl", [(0.0, 0.0), (0.4 * s, 0.0), (1.3 * s, 0.35 * s), (1.35 * s, 0.5 * s), (1.2 * s, 0.5 * s), (0.4 * s, 0.25 * s), (0.0, 0.25 * s)], (0, 0, 2.6 * s), st,
         seg=32)
    turn(p, "bowlwater", [(0.0, 0.0), (1.18 * s, 0.0), (1.18 * s, 0.03 * s), (0.0, 0.03 * s)], (0, 0, 2.98 * s), water, seg=32)
    spray = arch.mat("pane", "#D8ECF4")  # clear water: you see the bowl and the light through it
    turn(p, "spout", [(0.0, 0.0), (0.1 * s, 0.0), (0.04 * s, 1.0 * s), (0.0, 1.1 * s)], (0, 0, 3.0 * s), spray, seg=12)
    turn(p, "fall", [(1.36 * s, 0.0), (1.42 * s, -0.6 * s), (1.55 * s, -1.65 * s)], (0, 0, 3.05 * s), spray, seg=32, cap=False)
    return p.done((6.5 * s, 6.5 * s))


def cannon(p, s, c, m, rnd, era=None, **_):
    """A cannon: a bronze barrel with its rings and muzzle swell on a wooden carriage, two spoked wheels."""
    br = brass(c or "#8A6A3A") if era in OLD else iron("#2A2A2C")
    prof = [(0.0, 0.0), (0.42 * s, 0.0), (0.55 * s, 0.25 * s), (0.55 * s, 0.6 * s), (0.5 * s, 0.7 * s), (0.5 * s, 1.6 * s), (0.45 * s, 1.7 * s), (0.4 * s, 3.4 * s),
            (0.48 * s, 3.7 * s), (0.45 * s, 3.9 * s), (0.22 * s, 3.9 * s), (0.22 * s, 3.6 * s), (0.0, 3.6 * s)]
    turn(p, "barrel", prof, (0, -1.3 * s, 2.05 * s), br, seg=24, rot=(-math.pi / 2 + 0.12, 0, 0))
    turn(p, "cascabel", [(0.0, 0.0), (0.15 * s, 0.0), (0.18 * s, 0.2 * s), (0.0, 0.35 * s)], (0, -1.5 * s, 2.0 * s), br, seg=12, rot=(math.pi / 2 + 0.12, 0, 0))
    w = wood("#5E4630", dark=True)
    for sd in (-1, 1):
        _prism(p, f"cheek{'l' if sd < 0 else 'r'}", [(-1.6 * s, 0.6 * s), (1.6 * s, 1.2 * s), (1.6 * s, 2.0 * s), (0.6 * s, 2.0 * s), (-0.2 * s, 1.6 * s), (-1.6 * s, 1.0 * s)],
               0.0, 0.18 * s, w, bev=0.03 * s, loc=(0, 0, 0)).rotation_euler = (0, 0, math.pi / 2)
    for sd in (-1, 1):
        p.parts[-1 if sd > 0 else -2].location.x = sd * 0.5 * s
    rod(p, "axle", (-1.15 * s, 0.4 * s, 0.9 * s), (1.15 * s, 0.4 * s, 0.9 * s), 0.1 * s, iron(), seg=10)
    for sd in (-1, 1):
        _wheel(p, f"wheel{'l' if sd < 0 else 'r'}", (sd * 1.05 * s, 0.4 * s, 0.9 * s), 0.9 * s, 0.18 * s, w, iron(), spokes=10)
    return p.done((2.6 * s, 4.4 * s))


def anchor(p, s, c, m, rnd, era=None, **_):
    """An anchor: an iron shank with its ring, a wooden stock across the top, curved arms ending in flukes."""
    fe = iron(c or "#2E2C2A")
    rod(p, "shank", (0, 0, 0.45 * s), (0, 0, 3.55 * s), 0.14 * s, fe, seg=10)
    _torus(p, "ring", 0.3 * s, 0.06 * s, (0, 0, 3.85 * s), fe, rot=(math.pi / 2, 0, 0), seg=20, ring=8)
    box(p, "stock", (0, 0, 3.3 * s), (2.0 * s, 0.22 * s, 0.22 * s), wood("#5E4630", dark=True), bev=0.04 * s)
    path(p, "arms", [(-1.2 * s, 0, 1.3 * s), (-0.9 * s, 0, 0.6 * s), (0.0, 0, 0.35 * s), (0.9 * s, 0, 0.6 * s), (1.2 * s, 0, 1.3 * s)], 0.12 * s, fe, seg=10)
    for sd in (-1, 1):
        _prism(p, f"fluke{'l' if sd < 0 else 'r'}", [(sd * 1.05 * s, 0.95 * s), (sd * 1.5 * s, 1.15 * s), (sd * 1.25 * s, 1.75 * s)], -0.05 * s, 0.05 * s, fe, bev=0.01 * s)
    return p.done((2.6 * s, 0.6 * s))


def log(p, s, c, m, rnd, era=None, **_):
    """A fallen log: bark round it, its cut ends showing the rings."""
    rod(p, "body", (-2.5 * s, 0, 0.55 * s), (2.5 * s, 0, 0.55 * s), 0.58 * s, _bark(), seg=18)
    rings = _rings_mat()
    for sd in (-1, 1):
        turn(p, f"end{'l' if sd < 0 else 'r'}", [(0.0, 0.0), (0.54 * s, 0.0), (0.54 * s, 0.03 * s), (0.0, 0.03 * s)], (sd * 2.51 * s, 0, 0.55 * s), rings, seg=18,
             rot=(0, sd * math.pi / 2, 0))
    return p.done((5.2 * s, 1.4 * s), seat=(0, 0.55 * s, 1.15 * s))


def _rings_mat():
    m = bpy.data.materials.get("op_rings")
    if m:
        return m
    m = bpy.data.materials.new("op_rings")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.8
    tc = nt.nodes.new("ShaderNodeTexCoord")
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "RINGS"
    wave.inputs["Scale"].default_value = 2.5
    wave.inputs["Distortion"].default_value = 3.0
    nt.links.new(tc.outputs["Object"], wave.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = arch._rgb("#8A6A44")
    ramp.color_ramp.elements[1].color = arch._rgb("#D8B888")
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    return m


def pumpkin(p, s, c, m, rnd, era=None, **_):
    """A pumpkin: deep lobes round a squat body, a curved woody stalk."""
    _fluted(p, "body", 1.0 * s, 0.0, 1.35 * s, 10, 0.16, F._shader("pumpkin", c or "#E8742A", 0.4, coat=0.3), rows=18,
            shape=lambda t: max(0.08, math.sin(math.pi * (0.06 + 0.88 * t)) ** 0.7))  # a squashed ball, its lobes down to the stalk
    path(p, "stalk", [(0, 0, 1.25 * s), (0.04 * s, 0, 1.5 * s), (0.18 * s, 0.05 * s, 1.62 * s)], [0.1 * s, 0.08 * s, 0.06 * s], F._shader("stalk", "#6A6A3A", 0.8), seg=8)
    return p.done((2.0 * s, 2.0 * s))


def scarecrow(p, s, c, m, rnd, era=None, **_):
    """A scarecrow: a rough post and crossbar, an old shirt hung on it with straw spilling from the cuffs, a sacking
    head, a battered straw hat."""
    w = F.mat("wood", "#8A6A48")
    box(p, "post", (0, 0, 3.0 * s), (0.25 * s, 0.25 * s, 6.0 * s), w, bev=0.03 * s)
    box(p, "bar", (0, 0.15 * s, 4.6 * s), (4.0 * s, 0.2 * s, 0.2 * s), w, bev=0.03 * s)
    shirt = upholstery(c or "#8A4A3A")
    box(p, "shirt", (0, 0.3 * s, 3.95 * s), (1.6 * s, 0.9 * s, 1.9 * s), shirt, bev=0.3 * s, soft=True)
    for sd in (-1, 1):
        box(p, f"sleeve{'l' if sd < 0 else 'r'}", (sd * 1.3 * s, 0.3 * s, 4.6 * s), (1.2 * s, 0.6 * s, 0.6 * s), shirt, bev=0.22 * s, soft=True)
    straw = Blocks()
    for sd in (-1, 1):
        for k in range(7):
            a = rnd.uniform(-0.6, 0.6)
            straw.box(((sd * 1.95 + sd * 0.18) * s, (0.3 + rnd.uniform(-0.2, 0.2)) * s, (4.6 + rnd.uniform(-0.2, 0.2)) * s), (0.45 * s, 0.03 * s, 0.03 * s), "#D8B860",
                      turn_y=a)
    for k in range(9):
        straw.box((rnd.uniform(-0.5, 0.5) * s, (0.3 + rnd.uniform(-0.3, 0.3)) * s, 2.98 * s), (0.03 * s, 0.03 * s, 0.4 * s), "#D8B860", turn_x=rnd.uniform(-0.4, 0.4))
    straw.part(p, "straw", F._attr_mat("straw", 0.8))
    import outdoor as K
    turn(p, "head", [(0.0, 0.0), (0.35 * s, 0.05 * s), (0.62 * s, 0.4 * s), (0.65 * s, 0.7 * s), (0.5 * s, 1.05 * s), (0.0, 1.2 * s)], (0, 0.3 * s, 5.05 * s),
         K.ground_mat("burlap", "#D8C08A", "#A8905A", scale=2.0, bump=0.3), seg=18)
    hat = F._shader("strawhat", "#C8A860", 0.85, bump=0.3, scale=200.0)
    turn(p, "brim", [(0.0, 0.0), (1.05 * s, 0.0), (1.05 * s, 0.05 * s), (0.0, 0.08 * s)], (0, 0.3 * s, 6.1 * s), hat, seg=24, rot=(0.08, 0, 0.0))
    turn(p, "crown", [(0.0, 0.0), (0.55 * s, 0.0), (0.5 * s, 0.55 * s), (0.3 * s, 0.68 * s), (0.0, 0.7 * s)], (0, 0.3 * s, 6.12 * s), hat, seg=18)
    return p.done((4.2 * s, 1.2 * s))


def flag(p, s, c, m, rnd, era=None, **_):
    """A flagpole: a white tapering pole with a gilt ball, its rope, the flag flying in folds."""
    turn(p, "pole", [(0.0, 0.0), (0.16 * s, 0.0), (0.06 * s, 10.0 * s), (0.0, 10.0 * s)], (0, 0, 0), paint("#ECE8E0"), seg=12)
    turn(p, "ball", [(math.sin(math.pi * k / 10) * 0.2 * s, -math.cos(math.pi * k / 10) * 0.2 * s) for k in range(11)], (0, 0, 10.15 * s), brass("#C9A227"), seg=14)
    rod(p, "rope", (0.08 * s, 0.05 * s, 1.0 * s), (0.08 * s, 0.05 * s, 9.9 * s), 0.012 * s, linen("#D8D0C0"), seg=4)
    cloth = F._shader("flagcloth", c or "#C0392B", 0.8, sheen=0.4)
    _sheet(p, "cloth", 0.1 * s, 3.5 * s, 9.6 * s, lambda x: 7.5 * s - 0.15 * s * (x / (3.5 * s)),
           lambda x, z: 0.18 * s * math.sin(x / s * 2.2) * (x / (3.5 * s)), cloth, thick=0.03 * s, nx=24, nz=8)
    return p.done((1.0 * s, 1.0 * s))


def railing(p, s, c, m, rnd, era=None, **_):
    """Railings: iron bars with spear tips between rails on posts (a steel tube rail in a modern place)."""
    if era in OLD + PERIOD:
        fe = iron(c or "#1E1E20")
        for k, z in enumerate((0.3, 2.6)):
            box(p, f"rail{k}", (0, 0, z * s), (6.0 * s, 0.12 * s, 0.12 * s), fe, bev=0.02 * s)
        bars = Blocks()
        for i in range(25):
            x = (-2.88 + i * 0.24) * s
            bars.box((x, 0, 1.55 * s), (0.06 * s, 0.06 * s, 3.0 * s), "#1E1E20")
            bars.box((x, 0, 3.1 * s), (0.1 * s, 0.03 * s, 0.1 * s), "#1E1E20", turn_y=math.pi / 4)
        bars.part(p, "bars", fe)
        for sd in (-1, 1):
            box(p, f"post{'l' if sd < 0 else 'r'}", (sd * 3.0 * s, 0, 1.6 * s), (0.2 * s, 0.2 * s, 3.2 * s), fe, bev=0.03 * s)
        return p.done((6.2 * s, 0.4 * s))
    st = steel(c or "#A8ACB0")
    rod(p, "rail", (-3.0 * s, 0, 3.0 * s), (3.0 * s, 0, 3.0 * s), 0.1 * s, st, seg=12)
    rod(p, "midrail", (-3.0 * s, 0, 1.6 * s), (3.0 * s, 0, 1.6 * s), 0.06 * s, st, seg=10)
    for i in range(4):
        x = (-2.8 + i * 1.866) * s
        rod(p, f"post{i}", (x, 0, 0.0), (x, 0, 2.95 * s), 0.08 * s, st, seg=10)
    return p.done((6.2 * s, 0.4 * s))


def balloons(p, s, c, m, rnd, era=None, **_):
    """A bunch of balloons: shiny, egg-shaped, each knotted, their strings curving down to a weight."""
    cols = [c] if c else ["#E8342E", "#2F6DB5", "#F2C230", "#4E9C3C", "#E86AA8"]
    box(p, "weight", (0, 0, 0.15 * s), (0.4 * s, 0.4 * s, 0.3 * s), plastic("#B8BCC0"), bev=0.08 * s)
    prof = [(0.0, 0.0), (0.12, 0.05), (0.35, 0.25), (0.5, 0.6), (0.52, 0.85), (0.44, 1.12), (0.25, 1.3), (0.0, 1.36)]
    for i in range(5):
        a = i * math.tau / 5 + rnd.uniform(-0.3, 0.3)
        x, y, z = math.cos(a) * 0.75 * s, math.sin(a) * 0.75 * s, (4.2 + rnd.uniform(-0.4, 0.6)) * s
        turn(p, f"balloon{i}", [(r * s, h * s) for r, h in prof], (x, y, z), F._shader("latex", cols[i % len(cols)], 0.15, coat=1.0), seg=20,
             rot=(rnd.uniform(-0.2, 0.2), rnd.uniform(-0.2, 0.2), 0))
        path(p, f"string{i}", [(x, y, z), (x * 0.6, y * 0.6 + 0.1 * s, z * 0.55), (0, 0, 0.3 * s)], 0.012 * s, linen("#F4F4F4"), seg=4)
    return p.done((2.4 * s, 2.4 * s))


def gift(p, s, c, m, rnd, era=None, **_):
    """A present: a box in shiny paper, a ribbon both ways, a bow of two loops and tails."""
    paper = F._shader("giftpaper", c or "#C0392B", 0.25, coat=0.5)
    rib = F._shader("ribbon", "#F2C230", 0.2, sheen=0.5, coat=0.4)
    box(p, "box", (0, 0, 0.7 * s), (1.6 * s, 1.6 * s, 1.4 * s), paper, bev=0.03 * s)
    box(p, "ribbonx", (0, 0, 0.7 * s), (1.65 * s, 0.25 * s, 1.45 * s), rib, bev=0.01 * s)
    box(p, "ribbony", (0, 0, 0.7 * s), (0.25 * s, 1.67 * s, 1.47 * s), rib, bev=0.01 * s)
    for sd in (-1, 1):
        lp = _torus(p, f"loop{'l' if sd < 0 else 'r'}", 0.22 * s, 0.05 * s, (sd * 0.24 * s, 0, 1.6 * s), rib, rot=(math.pi / 2, 0, sd * 0.3), seg=18, ring=6)
        lp.scale = (1.0, 0.6, 1.0)
    turn(p, "knot", [(0.0, 0.0), (0.1 * s, 0.0), (0.12 * s, 0.1 * s), (0.0, 0.16 * s)], (0, 0, 1.44 * s), rib, seg=10)
    return p.done((1.8 * s, 1.8 * s))


def cake(p, s, c, m, rnd, era=None, **_):
    """A birthday cake on its stand: two iced tiers with piped borders, candles burning on top."""
    turn(p, "stand", [(0.0, 0.0), (0.7 * s, 0.0), (0.65 * s, 0.1 * s), (0.2 * s, 0.3 * s), (0.15 * s, 2.3 * s), (1.2 * s, 2.5 * s), (1.25 * s, 2.6 * s), (0.0, 2.6 * s)],
         (0, 0, 0), porcelain("#F4F2EE"), seg=28)
    icing = F._shader("icing", c or "#F6E6EE", 0.4, sss=0.2)
    turn(p, "tier0", [(0.0, 0.0), (1.1 * s, 0.0), (1.1 * s, 0.55 * s), (1.05 * s, 0.6 * s), (0.0, 0.6 * s)], (0, 0, 2.6 * s), icing, seg=32)
    turn(p, "tier1", [(0.0, 0.0), (0.75 * s, 0.0), (0.75 * s, 0.45 * s), (0.7 * s, 0.5 * s), (0.0, 0.5 * s)], (0, 0, 3.2 * s), icing, seg=32)
    _torus(p, "pipe0", 1.1 * s, 0.06 * s, (0, 0, 2.63 * s), F._shader("piping", "#F4F0E6", 0.4), seg=40, ring=6)
    _torus(p, "pipe1", 0.75 * s, 0.05 * s, (0, 0, 3.23 * s), F._shader("piping", "#F4F0E6", 0.4), seg=32, ring=6)
    for i in range(5):
        a = i * math.tau / 5
        x, y = math.cos(a) * 0.45 * s, math.sin(a) * 0.45 * s
        turn(p, f"candle{i}", [(0.0, 0.0), (0.05 * s, 0.0), (0.05 * s, 0.35 * s), (0.0, 0.35 * s)], (x, y, 3.69 * s), wax(["#5AA8F0", "#E86AA8", "#F2C230"][i % 3]), seg=8)
        F._flame(p, f"flame{i}", (x, y, 4.06 * s), 0.14 * s, 0.035 * s)
    p.light((0, 0, 4.4 * s), 25.0 * s * s, "#FFB060", 0.1)
    return p.done((2.3 * s, 2.3 * s))


def christmas_tree(p, s, c, m, rnd, era=None, **_):
    """A Christmas tree: a real fir (needles on drooping whorls) in a pot, shiny baubles, little lights, a star."""
    fir = F._shader("fir", "#1E4A28", 0.75, bump=0.8, scale=90.0)
    rod(p, "trunk", (0, 0, 0.0), (0, 0, 6.8 * s), 0.16 * s, _bark(), seg=8)
    for k in range(6):  # tiers of boughs, each drooping to a ragged edge, smaller toward the top
        z = (1.1 + k * 0.95) * s
        r = (2.5 - k * 0.38) * s
        prof = [(0.12 * s, 1.25 * s), (r * 0.55, 0.75 * s), (r, 0.0), (r * 0.8, 0.12 * s), (0.12 * s, 0.35 * s)]
        bm = bmesh.new()
        seg = 28
        rings = []
        for j, (rr, hz) in enumerate(prof):
            rings.append([bm.verts.new((math.cos(a) * rr * (1 + (0.12 if j == 2 else 0.0) * math.sin(7 * a + k)), math.sin(a) * rr * (1 + (0.12 if j == 2 else 0.0)
                                        * math.sin(7 * a + k)), hz - (0.18 * s * (1 + math.sin(7 * a + k)) if j == 2 else 0.0))) for a in (math.tau * i / seg for i in range(seg))])
        for j in range(len(prof)):
            a_, b_ = rings[j], rings[(j + 1) % len(prof)]
            for i in range(seg):
                f = bm.faces.new((a_[i], a_[(i + 1) % seg], b_[(i + 1) % seg], b_[i]))
                f.smooth = True
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        F._obj(p, f"tier{k}", bm, fir, loc=(0, 0, z))
    turn(p, "top", [(0.0, 0.0), (0.45 * s, 0.0), (0.0, 1.0 * s)], (0, 0, 6.25 * s), fir, seg=16)
    turn(p, "pot", [(0.0, 0.0), (0.8 * s, 0.0), (1.0 * s, 0.9 * s), (1.05 * s, 1.0 * s), (0.0, 1.0 * s)], (0, 0, -0.1 * s), F._shader("glaze", "#8A1E1E", 0.25), seg=20)
    cols = ["#E8342E", "#F2C230", "#2F6DB5", "#C8CCD0"]
    for i in range(18):
        a = rnd.uniform(0, math.tau)
        z = rnd.uniform(1.6, 6.0) * s
        r = (2.2 - (z / s - 1.4) * 0.38) * s * rnd.uniform(0.75, 0.95)
        turn(p, f"bauble{i}", [(math.sin(math.pi * k / 8) * 0.17 * s, -math.cos(math.pi * k / 8) * 0.17 * s) for k in range(9)], (math.cos(a) * r, math.sin(a) * r, z),
             F._shader("bauble", cols[i % 4], 0.08, metallic=0.8, coat=1.0), seg=12)
    lights = Blocks()
    for i in range(60):
        t = i / 60
        z = (1.5 + t * 4.8) * s
        r = (2.0 - t * 1.8) * s
        a = t * math.tau * 5
        lights.cyl((math.cos(a) * r, math.sin(a) * r, z), 0.05 * s, 0.08 * s, "#FFE8A0", seg=6)
    lights.part(p, "lights", glow("#FFE8A0", 6.0))
    bm = bmesh.new()  # a five-pointed star
    pts = [(math.sin(math.tau * k / 10) * (0.45 if k % 2 == 0 else 0.2) * s, math.cos(math.tau * k / 10) * (0.45 if k % 2 == 0 else 0.2) * s) for k in range(10)]
    f = bm.faces.new([bm.verts.new((x, 0.0, z)) for x, z in pts])
    bmesh.ops.solidify(bm, geom=[f], thickness=0.1 * s)
    F._obj(p, "star", bm, glow("#FFD84A", 8.0), loc=(0, 0, 7.35 * s))
    p.light((0, 1.5 * s, 4.0 * s), 160.0 * s * s, "#FFD9A0", 1.0)
    return p.done((5.4 * s, 5.4 * s))


def suitcase(p, s, c, m, rnd, era=None, **_):
    """A suitcase: leather (or hard plastic in a modern place) with rounded edges, a handle, clasps, corner caps."""
    body = F.leather(c or "#6A4A2E") if era in OLD + PERIOD else plastic(c or "#2E4A7A")
    box(p, "body", (0, 0, 1.3 * s), (1.8 * s, 0.9 * s, 2.4 * s), body, bev=0.15 * s, soft=True)
    box(p, "seam", (0, 0, 1.3 * s), (1.84 * s, 0.94 * s, 0.06 * s), F._shader("seam", "#2A2420", 0.6), bev=0.02 * s)
    path(p, "handle", [(-0.35 * s, 0, 2.48 * s), (-0.3 * s, 0, 2.72 * s), (0.3 * s, 0, 2.72 * s), (0.35 * s, 0, 2.48 * s)], 0.06 * s, F._shader("seam", "#2A2420", 0.6), seg=8)
    for sd in (-1, 1):
        box(p, f"clasp{'l' if sd < 0 else 'r'}", (sd * 0.5 * s, 0.47 * s, 2.25 * s), (0.18 * s, 0.05 * s, 0.22 * s), brass(), bev=0.02 * s)
    return p.done((2.0 * s, 1.1 * s))


def cage(p, s, c, m, rnd, era=None, **_):
    """An iron cage: a floor and a roof of plate, bars all round, a barred door with a padlock."""
    fe = iron(c or "#2E2C2A")
    box(p, "floor", (0, 0, 0.15 * s), (4.0 * s, 4.0 * s, 0.3 * s), fe, bev=0.04 * s)
    box(p, "roof", (0, 0, 6.15 * s), (4.0 * s, 4.0 * s, 0.3 * s), fe, bev=0.04 * s)
    bars = Blocks()
    for i in range(10):
        t = -1.8 + i * 0.4
        for x, y in ((t, -1.9), (t, 1.9), (-1.9, t), (1.9, t)):
            bars.cyl((x * s, y * s, 3.15 * s), 0.06 * s, 5.72 * s, "#2E2C2A", seg=8)
    bars.part(p, "bars", fe)
    for k, z in enumerate((1.6, 4.6)):
        box(p, f"band{k}", (0, 0, z * s), (3.9 * s, 3.9 * s, 0.12 * s), fe, bev=0.02 * s)
    box(p, "lock", (0.6 * s, 2.0 * s, 3.0 * s), (0.3 * s, 0.14 * s, 0.36 * s), brass("#8A7A4A"), bev=0.04 * s)
    return p.done((4.2 * s, 4.2 * s))


def cauldron(p, s, c, m, rnd, era=None, **_):
    """A cauldron: a bulging iron pot on three legs, a thick rim, a glowing brew bubbling in it."""
    fe = iron("#1E1E20")
    turn(p, "pot", [(0.0, 0.25 * s), (0.6 * s, 0.25 * s), (1.15 * s, 0.7 * s), (1.32 * s, 1.3 * s), (1.2 * s, 1.95 * s), (1.02 * s, 2.25 * s), (1.12 * s, 2.32 * s),
                    (1.12 * s, 2.42 * s), (0.95 * s, 2.42 * s), (0.95 * s, 2.1 * s), (0.0, 2.1 * s)], (0, 0, 0), fe, seg=32)
    brew = glow(c or "#6CE85A", 4.0)
    turn(p, "brew", [(0.0, 0.0), (0.98 * s, 0.0), (0.98 * s, 0.1 * s), (0.0, 0.12 * s)], (0, 0, 2.15 * s), brew, seg=28)
    for k in range(4):
        a = rnd.uniform(0, math.tau)
        r = rnd.uniform(0.1, 0.7) * s
        turn(p, f"bubble{k}", [(math.sin(math.pi * j / 6) * 0.12 * s, -math.cos(math.pi * j / 6) * 0.12 * s) for j in range(7)],
             (math.cos(a) * r, math.sin(a) * r, 2.28 * s), brew, seg=10)
    for i in range(3):
        a = i * math.tau / 3
        rod(p, f"leg{i}", (math.cos(a) * 0.75 * s, math.sin(a) * 0.75 * s, 0.4 * s), (math.cos(a) * 0.9 * s, math.sin(a) * 0.9 * s, 0.0), 0.12 * s, fe, seg=8)
    p.light((0, 0, 3.0 * s), 160.0 * s * s, c or "#6CE85A", 0.6)
    return p.done((2.8 * s, 2.8 * s))


def anvil(p, s, c, m, rnd, era=None, **_):
    """An anvil on a stump: a steel face with its horn, waisted down to a broad foot, on a sawn log."""
    rod(p, "stump", (0, 0, 0.0), (0, 0, 1.8 * s), 0.8 * s, _bark(), seg=16)
    turn(p, "stumptop", [(0.0, 0.0), (0.76 * s, 0.0), (0.76 * s, 0.03 * s), (0.0, 0.03 * s)], (0, 0, 1.79 * s), _rings_mat(), seg=16)
    fe = iron("#3A3A3E")
    outline = [(-0.7, 1.82), (0.9, 1.82), (0.9, 1.98), (0.55, 2.12), (0.5, 2.38), (1.0, 2.55), (1.25, 2.6), (1.25, 2.85), (-0.85, 2.85), (-1.1, 2.75), (-1.85, 2.7),
               (-1.1, 2.48), (-0.5, 2.38), (-0.55, 2.12), (-0.7, 1.98)]
    _prism(p, "anvil", [(x * s, z * s) for x, z in outline], -0.4 * s, 0.4 * s, fe, bev=0.03 * s)
    return p.done((2.6 * s, 1.8 * s))


def spinning_wheel(p, s, c, m, rnd, era=None, **_):
    """A spinning wheel: a bench on splayed legs, a big spoked wheel between its uprights, the treadle, the flyer."""
    w = wood(c or "#8A6440")
    box(p, "bench", (0, 0, 1.6 * s), (3.0 * s, 1.0 * s, 0.22 * s), w, bev=0.04 * s)
    for i, (x, y) in enumerate(((-1.2, -0.35), (-1.2, 0.35), (1.2, 0.0))):
        rod(p, f"leg{i}", (x * 1.15 * s, y * 1.3 * s, 0.0), (x * s, y * s, 1.55 * s), 0.08 * s, w, seg=8)
    for sd in (-1, 1):
        rod(p, f"upright{'l' if sd < 0 else 'r'}", (0.6 * s, sd * 0.25 * s, 1.6 * s), (0.6 * s, sd * 0.25 * s, 3.3 * s), 0.07 * s, w, seg=8)
    _wheel(p, "wheel", (0.6 * s, 0, 3.2 * s), 1.3 * s, 0.1 * s, w, w, spokes=12, axis="y")
    box(p, "treadle", (0.3 * s, 0, 0.25 * s), (0.7 * s, 0.6 * s, 0.06 * s), w, bev=0.02 * s, rot=(0, 0.2, 0))
    rod(p, "footman", (0.3 * s, 0.05 * s, 0.3 * s), (0.6 * s, 0.1 * s, 2.5 * s), 0.025 * s, w, seg=6)
    turn(p, "flyer", [(0.0, 0.0), (0.12 * s, 0.0), (0.18 * s, 0.3 * s), (0.08 * s, 0.6 * s), (0.0, 0.62 * s)], (-1.0 * s, 0, 2.2 * s), w, seg=12, rot=(0, math.pi / 2, 0))
    return p.done((3.2 * s, 1.2 * s))


def telescope(p, s, c, m, rnd, era=None, **_):
    """A brass telescope on a wooden tripod: a tube of sections, its eyepiece and lens."""
    w = wood("#5E4630", dark=True)
    for i in range(3):
        a = i * math.tau / 3 + 0.5
        rod(p, f"leg{i}", (math.cos(a) * 0.75 * s, math.sin(a) * 0.75 * s, 0.0), (0, 0, 3.4 * s), 0.07 * s, w, seg=8)
    turn(p, "head", [(0.0, 0.0), (0.2 * s, 0.0), (0.2 * s, 0.3 * s), (0.0, 0.3 * s)], (0, 0, 3.35 * s), brass(), seg=12)
    tube = [(0.0, -1.7 * s), (0.08 * s, -1.7 * s), (0.08 * s, -1.4 * s), (0.2 * s, -1.35 * s), (0.22 * s, -0.4 * s), (0.27 * s, -0.35 * s), (0.3 * s, 1.4 * s),
            (0.36 * s, 1.45 * s), (0.36 * s, 1.7 * s), (0.0, 1.7 * s)]
    turn(p, "tube", tube, (0, 0.5 * s, 3.95 * s), brass(c or "#B8893A"), seg=20, rot=(-math.pi / 2 + 0.5, 0, 0))
    return p.done((1.6 * s, 3.0 * s))


def mine_cart(p, s, c, m, rnd, era=None, **_):
    """A mine cart on its track: steel rails on wooden sleepers, a riveted iron tub on four wheels, full of ore."""
    st = steel("#6A6A6E")
    for sd in (-1, 1):
        box(p, f"rail{'l' if sd < 0 else 'r'}", (sd * 1.2 * s, 0, 0.32 * s), (0.16 * s, 9.0 * s, 0.24 * s), st, bev=0.02 * s)
    sleepers = Blocks()
    for i in range(7):
        sleepers.box((0, (-3.9 + i * 1.3) * s, 0.1 * s), (3.4 * s, 0.4 * s, 0.2 * s), rnd.choice(["#5A4630", "#4E3E2A", "#62503A"]), 0.02 * s)
    sleepers.part(p, "sleepers", F._attr_mat("sleepers", 0.85))
    fe = iron(c or "#4A4642")
    G._hollow(p, "tub", (0, 0, 1.85 * s), (2.8 * s, 3.6 * s, 1.9 * s), 0.12 * s, 1.5 * s, fe, bev=0.15 * s)
    for k, y in enumerate((-1.2, 0.0, 1.2)):
        box(p, f"band{k}", (0, y * s, 1.85 * s), (2.86 * s, 0.14 * s, 1.92 * s), fe, bev=0.03 * s)
    for sx in (-1, 1):
        for sy in (-1, 1):
            turn(p, f"wheel{'l' if sx < 0 else 'r'}{'f' if sy > 0 else 'b'}", [(0.0, -0.1 * s), (0.48 * s, -0.1 * s), (0.48 * s, 0.1 * s), (0.0, 0.1 * s)],
                 (sx * 1.2 * s, sy * 1.2 * s, 0.9 * s), iron("#2A2A2E"), seg=18, rot=(0, math.pi / 2, 0))
    for k in range(6):
        _rock(p, f"ore{k}", (rnd.uniform(-0.8, 0.8) * s, rnd.uniform(-1.1, 1.1) * s, 2.55 * s), rnd.uniform(0.6, 0.9) * s, rnd.randint(0, 99999), squash=0.8)
    return p.done((3.6 * s, 9.2 * s))


def sarcophagus(p, s, c, m, rnd, era=None, **_):
    """An Egyptian sarcophagus: a stone chest carved with bands, a lid shaped round the head, a gold mask, striped
    in blue and gold."""
    st = stone("#C8B48A", "ashlar")
    box(p, "base", (0, 0, 0.9 * s), (2.8 * s, 6.4 * s, 1.8 * s), st, bev=0.05 * s)
    gold = brass(c or "#C9A227")
    box(p, "lid", (0, 0.1 * s, 2.1 * s), (2.6 * s, 6.1 * s, 0.6 * s), F._shader("gilt", "#B8923A", 0.35, metallic=0.85, coat=0.4), bev=0.25 * s, soft=True)
    turn(p, "headdress", [(0.0, 0.0), (1.0 * s, 0.0), (0.9 * s, 0.6 * s), (0.0, 0.8 * s)], (0, -2.3 * s, 2.3 * s), F._shader("lapis", "#2E4A8A", 0.3, coat=0.5), seg=20)
    turn(p, "mask", [(0.0, 0.0), (0.42 * s, 0.05 * s), (0.5 * s, 0.4 * s), (0.42 * s, 0.75 * s), (0.0, 0.9 * s)], (0, -2.25 * s, 2.55 * s), gold, seg=18,
         rot=(math.pi / 2 + 0.3, 0, 0))
    for i in range(4):
        box(p, f"band{i}", (0, (-0.6 + i * 0.9) * s, 2.15 * s), (2.64 * s, 0.24 * s, 0.6 * s), F._shader("lapis", "#2E4A8A", 0.3, coat=0.5), bev=0.1 * s, soft=True)
    return p.done((3.0 * s, 6.6 * s))


def obelisk(p, s, c, m, rnd, era=None, **_):
    """An obelisk: a tall tapering shaft of granite on a stepped base, a gilt pyramid at its tip."""
    st = stone(c or "#B8988A")
    box(p, "step", (0, 0, 0.3 * s), (3.0 * s, 3.0 * s, 0.6 * s), st, bev=0.03 * s)
    box(p, "base", (0, 0, 0.95 * s), (2.2 * s, 2.2 * s, 0.7 * s), st, bev=0.03 * s)
    turn(p, "shaft", [(0.0, 0.0), (1.0 * s * math.sqrt(2) * 0.72, 0.0), (0.7 * s * math.sqrt(2) * 0.72, 12.0 * s), (0.0, 12.0 * s)], (0, 0, 1.3 * s), st, square=True)
    turn(p, "tip", [(0.0, 0.0), (0.7 * s * math.sqrt(2) * 0.72, 0.0), (0.0, 1.2 * s)], (0, 0, 13.3 * s), brass("#C9A227"), square=True)
    return p.done((3.2 * s, 3.2 * s))


# ----------------------------------------------------------------------------- ruins and fire

def rubble(p, s, c, m, rnd, era=None, **_):
    """A heap of rubble: broken bricks and stones of real material, some on end, dust in the gaps."""
    heaps = (Blocks(), Blocks())  # bricks and stones in one heap, one mesh: chunks lying at random never shimmer on each other
    for k in range(10):
        r = rnd.uniform(0, 1.2) * s
        a = rnd.uniform(0, math.tau)
        size = (rnd.uniform(0.4, 0.9) * s, rnd.uniform(0.3, 0.6) * s, rnd.uniform(0.2, 0.45) * s)
        z = max(0.1 * s, (1.0 - r / (1.3 * s)) * 0.8 * s) + k * 0.011 * s
        heaps[0].box((math.cos(a) * r, math.sin(a) * r, z), size, "#FFFFFF", 0.03 * s, turn_y=rnd.uniform(-0.6, 0.6),
                                     turn_x=rnd.uniform(-0.6, 0.6), turn_z=rnd.uniform(0, math.tau))
    heaps[0].part(p, "bricks", F.mat("brick", c or "#8A4A3A"))
    turn(p, "dust", [(0.0, 0.0), (1.45 * s, 0.0), (1.0 * s, 0.25 * s), (0.4 * s, 0.6 * s), (0.0, 0.7 * s)], (0, 0, -0.05 * s), F.mat("soil", "#6A6058"), seg=16)
    return p.done((3.0 * s, 3.0 * s))


def broken_wall(p, s, c, m, rnd, era=None, **_):
    """What's left of a wall: brick courses standing to ragged heights, the broken ends of bricks along the top."""
    brick = F.mat("brick", c or "#8A4A3A")
    hs = [rnd.uniform(1.5, 4.5) for _ in range(6)]
    hs[rnd.randint(0, 5)] = 5.0
    for k, h in enumerate(hs):
        box(p, f"col{k}", ((-2.5 + k) * s, 0, h * s / 2), (1.02 * s, 0.8 * s, h * s), brick, bev=0.02 * s)
        for j in range(rnd.randint(1, 2)):
            box(p, f"top{k}x{j}", ((-2.5 + k + rnd.uniform(-0.25, 0.25)) * s, rnd.uniform(-0.15, 0.15) * s, (h + 0.12) * s), (0.55 * s, 0.32 * s, 0.22 * s), brick,
                bev=0.02 * s, rot=(0, rnd.uniform(-0.3, 0.3), rnd.uniform(-0.3, 0.3)))
    return p.done((6.4 * s, 1.2 * s))


def _char_mat():
    m = bpy.data.materials.get("op_char")
    if m:
        return m
    m = bpy.data.materials.new("op_char")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = arch._rgb("#121010")
    b.inputs["Roughness"].default_value = 0.9
    tc = nt.nodes.new("ShaderNodeTexCoord")
    vor = nt.nodes.new("ShaderNodeTexVoronoi")  # the alligator cracks of burnt wood, glowing deep in
    vor.feature = "DISTANCE_TO_EDGE"
    vor.inputs["Scale"].default_value = 9.0
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
    crack = arch._math(nt, "LESS_THAN", vor.outputs["Distance"], 0.025)
    patch = nt.nodes.new("ShaderNodeTexNoise")  # embers only in patches: most of the char is cold
    patch.inputs["Scale"].default_value = 1.2
    nt.links.new(tc.outputs["Object"], patch.inputs["Vector"])
    hot = arch._math(nt, "GREATER_THAN", patch.outputs["Fac"], 0.58)
    b.inputs["Emission Color"].default_value = arch._rgb("#FF5A1A")
    nt.links.new(arch._math(nt, "MULTIPLY", arch._math(nt, "MULTIPLY", crack, hot), 2.0), b.inputs["Emission Strength"])
    bn = nt.nodes.new("ShaderNodeBump")
    bn.inputs["Strength"].default_value = 0.6
    nt.links.new(vor.outputs["Distance"], bn.inputs["Height"])
    nt.links.new(bn.outputs["Normal"], b.inputs["Normal"])
    return m


def charred_beam(p, s, c, m, rnd, era=None, **_):
    """A charred beam fallen across the ground: black, cracked into squares, embers glowing in the cracks."""
    ch = _char_mat()
    box(p, "beam", (0, 0, 0.9 * s), (6.0 * s, 0.7 * s, 0.7 * s), ch, bev=0.08 * s, rot=(0, math.radians(12), math.radians(rnd.uniform(-20, 20))))
    box(p, "stub", (-2.8 * s, 0.2 * s, 0.3 * s), (1.2 * s, 0.6 * s, 0.6 * s), ch, bev=0.08 * s, rot=(0, 0, 0.4))
    return p.done((6.4 * s, 1.6 * s))


def arch_(p, s, c, m, rnd, era=None, **_):
    """A stone arch: two piers on plinths, wedge-shaped stones round a half circle, a keystone at the crown."""
    st = stone(c or "#C8C0B0", "ashlar")
    for sd in (-1, 1):
        nm = "l" if sd < 0 else "r"
        box(p, f"plinth{nm}", (sd * 3.0 * s, 0, 0.25 * s), (1.6 * s, 1.6 * s, 0.5 * s), st, bev=0.03 * s)
        box(p, f"pier{nm}", (sd * 3.0 * s, 0, 3.25 * s), (1.4 * s, 1.4 * s, 5.5 * s), st, bev=0.02 * s)
        box(p, f"impost{nm}", (sd * 3.0 * s, 0, 6.08 * s), (1.6 * s, 1.6 * s, 0.16 * s), st, bev=0.03 * s)
    n = 11
    r0, r1 = 2.3 * s, 3.7 * s
    for i in range(n):
        a0, a1 = math.pi * i / n + 0.004, math.pi * (i + 1) / n - 0.004
        key = i == n // 2
        ro = r1 + (0.25 * s if key else 0.0)
        pts = [(math.cos(a0) * r0, 6.16 * s + math.sin(a0) * r0), (math.cos(a0) * ro, 6.16 * s + math.sin(a0) * ro),
               (math.cos(a1) * ro, 6.16 * s + math.sin(a1) * ro), (math.cos(a1) * r0, 6.16 * s + math.sin(a1) * r0)]
        _prism(p, f"voussoir{i}", pts, -0.68 * s - (0.04 * s if key else 0.0), 0.68 * s + (0.04 * s if key else 0.0), st, bev=0.02 * s)
    return p.done((7.6 * s, 1.6 * s))


def cactus(p, s, c, m, rnd, era=None, **_):
    """A saguaro: a ribbed green column, two arms turning up, a rounded top."""
    skin = F._shader("cactus", c or "#4E7A3A", 0.55, bump=0.2, scale=80.0)
    _fluted(p, "trunk", 0.42 * s, 0.0, 3.6 * s, 14, 0.12, skin, round_top=True)
    for sd, h, up in ((-1, 1.5, 1.2), (1, 2.1, 0.9)):
        nm = "l" if sd < 0 else "r"
        path(p, f"arm{nm}", [(sd * 0.3 * s, 0, h * s), (sd * 0.8 * s, 0, (h + 0.05) * s), (sd * 0.95 * s, 0, (h + 0.35) * s), (sd * 0.95 * s, 0, (h + up) * s)],
             0.25 * s, skin, seg=14)
        turn(p, f"armtop{nm}", [(0.0, -0.05 * s), (0.25 * s, -0.05 * s), (0.22 * s, 0.12 * s), (0.12 * s, 0.22 * s), (0.0, 0.25 * s)], (sd * 0.95 * s, 0, (h + up) * s),
             skin, seg=14)
    return p.done((2.4 * s, 2.4 * s))


def car(p, s, c, m, rnd, era=None, **_):
    """A car: a 1940s saloon with rounded wings and running boards in a war-era place, a modern hatchback otherwise;
    a glass cabin with pillars, tyres on rims, lights at both ends."""
    body = F._shader("carpaint", c or ("#2A2E36" if era in PERIOD else "#B8202A"), 0.18, coat=1.0)
    dark = plastic("#1A1A1C")
    old = era in OLD + PERIOD
    if old:
        box(p, "body", (0, 0, 2.0 * s), (3.9 * s, 8.6 * s, 1.5 * s), body, bev=0.45 * s, soft=True)
        for sx in (-1, 1):
            for sy in (-1, 1):
                F.half_cyl(p, f"wing{'l' if sx < 0 else 'r'}{'f' if sy > 0 else 'b'}", 1.25 * s, 0.9 * s, (sx * 2.0 * s, sy * 2.9 * s, 1.3 * s), body,
                           rot=(0, 0, math.pi / 2))
            box(p, f"board{'l' if sx < 0 else 'r'}", (sx * 2.15 * s, 0, 0.9 * s), (0.5 * s, 3.6 * s, 0.12 * s), dark, bev=0.03 * s)
        box(p, "cabin", (0, -0.6 * s, 3.3 * s), (3.4 * s, 4.0 * s, 1.6 * s), body, bev=0.5 * s, soft=True)
        box(p, "windows", (0, -0.6 * s, 3.35 * s), (3.52 * s, 3.4 * s, 0.9 * s), F._shader("carglass", "#2A3442", 0.05, coat=1.0), bev=0.32 * s, soft=True)
        box(p, "grille", (0, 4.3 * s, 1.95 * s), (1.1 * s, 0.06 * s, 0.9 * s), plastic("#141416"), bev=0.04 * s)
        bars = Blocks()
        for k in range(9):
            bars.box(((-0.48 + k * 0.12) * s, 4.35 * s, 1.95 * s), (0.04 * s, 0.05 * s, 0.86 * s), "#D8DCE0")
        bars.part(p, "grillebars", chrome())
    else:
        box(p, "body", (0, 0, 1.9 * s), (4.3 * s, 8.8 * s, 1.7 * s), body, bev=0.4 * s, soft=True)
        box(p, "cabin", (0, -0.7 * s, 3.3 * s), (3.9 * s, 5.0 * s, 1.5 * s), body, bev=0.45 * s, soft=True)
        box(p, "windows", (0, -0.7 * s, 3.35 * s), (3.96 * s, 4.6 * s, 1.0 * s), F._shader("carglass", "#2A3442", 0.05, coat=1.0), bev=0.35 * s, soft=True)
        box(p, "grille", (0, 4.41 * s, 1.75 * s), (2.0 * s, 0.06 * s, 0.4 * s), dark, bev=0.03 * s)
        for sy in (-1, 1):
            box(p, f"bumper{'f' if sy > 0 else 'b'}", (0, sy * 4.4 * s, 1.15 * s), (4.2 * s, 0.3 * s, 0.4 * s), dark, bev=0.12 * s)
    for sx in (-1, 1):
        for sy in (-1, 1):
            nm = f"{'l' if sx < 0 else 'r'}{'f' if sy > 0 else 'b'}"
            at = (sx * 1.95 * s, sy * 2.9 * s, 0.95 * s)
            tyre = _torus(p, f"tyre{nm}", 0.68 * s, 0.28 * s, at, plastic("#141414"), rot=(0, math.pi / 2, 0), seg=28, ring=10)
            tyre.scale = (1.0, 1.0, 1.35)
            turn(p, f"rim{nm}", [(0.0, -0.18 * s), (0.5 * s, -0.18 * s), (0.55 * s, 0.0), (0.5 * s, 0.18 * s), (0.0, 0.2 * s)], at, chrome() if old else steel(), seg=18,
                 rot=(0, math.pi / 2, 0))
        for sy in (-1, 1):
            lamp = glow("#FFF4D8", 1.4) if sy > 0 else glow("#E8342E", 1.2)
            turn(p, f"lamp{'l' if sx < 0 else 'r'}{'f' if sy > 0 else 'b'}", [(0.0, 0.0), (0.2 * s, 0.0), (0.2 * s, 0.08 * s), (0.0, 0.1 * s)],
                 (sx * 1.5 * s, sy * (4.42 if not old else 4.32) * s, 2.15 * s), lamp, seg=14, rot=(-sy * math.pi / 2, 0, 0))
    return p.done((5.0 * s, 9.4 * s))


# ----------------------------------------------------------------------------- landmarks (each merged into one object,
# as the town's buildings are: a big thing's many parts never shimmer on each other)

def _whole(p):
    import town as T
    meshes = [o for o in p.parts if o.type == "MESH"]
    rest = [o for o in p.parts if o.type != "MESH"]
    merged = T._merge(meshes, f"{p.name}_whole", always=True)
    p.parts[:] = [F.centre(o) if o.type == "MESH" else o for o in merged] + rest


def _arch_panel(p, name, cx, z0, w, h, y, material, proud=0.12, axis="y", rot_z=0.0, at=None):
    """An arched panel (a window's glass, a door, a belfry opening) standing `proud` out from a wall at y."""
    pts = arch.outline(cx - w / 2, z0, cx + w / 2, z0 + h, True, n=10)
    ob = _prism(p, name, pts, y, y + proud, material, bev=0.0)
    if at is not None:
        ob.location = Vector(at)
        ob.rotation_euler = (0, 0, rot_z)
    return ob


def church(p, s, c, m, rnd, era=None, night=False, label=None, **_):
    """A stone church: a buttressed nave with tall arched windows under a steep slate roof, a square tower at the
    front with its arched door, a clock, belfry openings, a parapet and a spire with a weathervane."""
    st = stone(c or "#B8B0A2", "ashlar")
    slate = F.mat("slate", "#4A4E58")
    glass_m = glow("#FFC878", 1.6) if night else F._shader("leaded", "#2A3442", 0.08, coat=1.0)
    dark = wood("#3A2418", dark=True)
    W, D, H = 26.0 * s, 40.0 * s, 20.0 * s
    yn = -D / 2  # the nave from yn to yn + D, the tower in front of it
    box(p, "nave", (0, yn + D / 2, H / 2), (W, D, H), st, bev=0.05 * s)
    box(p, "plinth", (0, yn + D / 2, 0.6 * s), (W + 0.8 * s, D + 0.8 * s, 1.2 * s), st, bev=0.05 * s)
    _prism(p, "roof", [(-W / 2 - 1.0 * s, H - 0.3 * s), (W / 2 + 1.0 * s, H - 0.3 * s), (0.0, H + 12.0 * s)], yn - 1.0 * s, yn + D + 1.0 * s, slate, bev=0.04 * s)
    for sd in (-1, 1):
        for k in range(4):
            y = yn + 5.0 * s + k * 10.0 * s
            box(p, f"buttress{'l' if sd < 0 else 'r'}{k}", (sd * (W / 2 + 0.8 * s), y, H * 0.38), (1.6 * s, 1.8 * s, H * 0.76), st, bev=0.05 * s)
            if k < 3:
                win = _prism(p, f"win{'l' if sd < 0 else 'r'}{k}", arch.outline(-1.4 * s, 6.0 * s, 1.4 * s, 15.0 * s, True, n=10), 0.0, 0.14 * s, glass_m, bev=0.0)
                win.rotation_euler = (0, 0, -sd * math.pi / 2)
                win.location = Vector((sd * (W / 2 + 0.02 * s), y + 5.0 * s, 0.0)) + win.location
    T = 13.0 * s
    yt = yn + D  # the tower's back against the nave's front
    box(p, "tower", (0, yt + T / 2 - 0.5 * s, 23.0 * s), (T, T, 46.0 * s), st, bev=0.06 * s)
    box(p, "parapet", (0, yt + T / 2 - 0.5 * s, 46.5 * s), (T + 1.0 * s, T + 1.0 * s, 1.4 * s), st, bev=0.06 * s)
    turn(p, "spire", [(0.0, 0.0), (T * 0.62, 0.0), (0.0, 22.0 * s)], (0, yt + T / 2 - 0.5 * s, 47.2 * s), slate, square=True)
    path(p, "vane", [(0, yt + T / 2 - 0.5 * s, 69.0 * s), (0, yt + T / 2 - 0.5 * s, 72.0 * s), (1.2 * s, yt + T / 2 - 0.5 * s, 71.6 * s)], 0.08 * s, iron(), seg=6)
    front = yt + T - 0.5 * s
    _arch_panel(p, "door", 0.0, 0.0, 4.4 * s, 10.0 * s, front - 0.06 * s, dark, proud=0.14 * s)
    _arch_panel(p, "doorway", 0.0, -0.01 * s, 5.6 * s, 11.2 * s, front - 0.1 * s, stone("#A8A094", "ashlar"), proud=0.1 * s)
    turn(p, "clock", [(0.0, 0.0), (2.0 * s, 0.0), (2.0 * s, 0.15 * s), (0.0, 0.15 * s)], (0, front, 30.0 * s), paint("#ECE8DC"), seg=28, rot=(-math.pi / 2, 0, 0))
    for k in range(2):
        a = [0.9, 2.6][k]
        box(p, f"hand{k}", (math.sin(a) * 0.7 * s, front + 0.2 * s, 30.0 * s + math.cos(a) * 0.7 * s), (0.18 * s, 0.06 * s, 1.5 * s), paint("#141414"), bev=0.0,
            rot=(0, a, 0))
    for side, (cx, cy, rz) in enumerate(((0.0, front, 0.0), (0.0, yt - 0.5 * s, math.pi), (T / 2, yt + T / 2 - 0.5 * s, -math.pi / 2),
                                          (-T / 2, yt + T / 2 - 0.5 * s, math.pi / 2))):
        ob = _prism(p, f"belfry{side}", arch.outline(-1.6 * s, 36.0 * s, 1.6 * s, 42.0 * s, True, n=10), -0.05 * s, 0.1 * s, paint("#141210"), bev=0.0)
        ob.rotation_euler = (0, 0, rz)
        ob.location = Vector((cx, cy, 0)) + Matrix.Rotation(rz, 3, "Z") @ ob.location
    _whole(p)
    if night:
        p.light((0, front + 3.0 * s, 6.0 * s), 300.0 * s * s, "#FFC878", 2.0)
    return p.done((W + 3.0 * s, D + T))


def tower(p, s, c, m, rnd, era=None, **_):
    """A round stone tower: a battered base, a string course, slit windows, a corbelled top under a conical slate roof
    with a finial."""
    st = stone(c or "#A8A094", "ashlar")
    turn(p, "body", [(0.0, 0.0), (3.4 * s, 0.0), (3.1 * s, 2.0 * s), (3.0 * s, 16.0 * s), (3.35 * s, 16.6 * s), (3.35 * s, 17.4 * s), (0.0, 17.4 * s)], (0, 0, 0), st, seg=32)
    _torus(p, "course", 3.02 * s, 0.12 * s, (0, 0, 8.0 * s), st, seg=40, ring=6)
    for k in range(5):
        a = k * math.tau / 5 + 0.3
        z = (4.0 + k * 2.5) * s
        ob = _prism(p, f"slit{k}", arch.outline(-0.25 * s, z, 0.25 * s, z + 1.6 * s, True, n=6), -0.1 * s, 0.05 * s, paint("#141210"), bev=0.0)
        ob.rotation_euler = (0, 0, a - math.pi / 2)
        ob.location = Vector((math.cos(a) * 3.0 * s, math.sin(a) * 3.0 * s, 0.0)) + Matrix.Rotation(a - math.pi / 2, 3, "Z") @ ob.location
    turn(p, "roof", [(0.0, 0.0), (3.9 * s, 0.0), (3.7 * s, 0.4 * s), (0.0, 7.0 * s)], (0, 0, 17.3 * s), F.mat("slate", "#4E5A6A"), seg=32)
    turn(p, "finial", [(0.0, 0.0), (0.2 * s, 0.0), (0.25 * s, 0.4 * s), (0.0, 1.2 * s)], (0, 0, 24.2 * s), brass(), seg=10)
    _whole(p)
    return p.done((6.2 * s, 6.2 * s))


def castle_wall(p, s, c, m, rnd, era=None, **_):
    """A stretch of castle wall: a curtain of stone with a battered foot, merlons along its top, a round tower with
    its own battlements at each end."""
    st = stone(c or "#9A948A", "ashlar")
    box(p, "wall", (0, 0, 5.0 * s), (24.0 * s, 3.0 * s, 10.0 * s), st, bev=0.05 * s)
    _prism(p, "batter", [(-12.0 * s, 0.0), (12.0 * s, 0.0), (12.0 * s, 2.0 * s), (-12.0 * s, 2.0 * s)], 1.5 * s, 2.3 * s, st, bev=0.0)
    for i in range(9):
        for sd in (-1, 1):
            box(p, f"merlon{i}{'f' if sd > 0 else 'b'}", ((-10.4 + i * 2.6) * s, sd * 1.3 * s, 10.8 * s), (1.4 * s, 0.5 * s, 1.6 * s), st, bev=0.04 * s)
    for sd in (-1, 1):
        nm = "l" if sd < 0 else "r"
        turn(p, f"tower{nm}", [(0.0, 0.0), (3.6 * s, 0.0), (3.2 * s, 2.0 * s), (3.2 * s, 13.0 * s), (3.5 * s, 13.4 * s), (0.0, 13.4 * s)], (sd * 13.0 * s, 0, 0), st, seg=28)
        for k in range(10):
            a = k * math.tau / 10
            box(p, f"tmerlon{nm}{k}", (sd * 13.0 * s + math.cos(a) * 3.2 * s, math.sin(a) * 3.2 * s, 14.2 * s), (1.0 * s, 0.6 * s, 1.6 * s), st, bev=0.04 * s,
                rot=(0, 0, a + math.pi / 2))
    _whole(p)
    return p.done((32.0 * s, 6.4 * s))


def pyramid(p, s, c, m, rnd, era=None, **_):
    """A pyramid of limestone courses, each a little smaller than the one below, weathered at its edges; a capstone."""
    blocks = Blocks()
    n = 30
    for k in range(n):
        half = (22.0 - k * 0.72) * s
        z = k * 0.93 * s
        blocks.box((rnd.uniform(-0.05, 0.05) * s, rnd.uniform(-0.05, 0.05) * s, z + 0.465 * s), (2 * half, 2 * half, 0.93 * s), "#FFFFFF", 0.12 * s)
    blocks.part(p, "courses", stone(c or "#D8C49A", "ashlar"))
    turn(p, "cap", [(0.0, 0.0), (0.72 * 1.4 * s, 0.0), (0.0, 1.6 * s)], (0, 0, n * 0.93 * s), stone(c or "#D8C49A", "ashlar"), square=True)
    _whole(p)
    return p.done((44.0 * s, 44.0 * s))


def rocket(p, s, c, m, rnd, era=None, **_):
    """A rocket on its pad: a white body in stages with dark bands, a red nose cone, four swept fins, engine bells, a
    concrete pad with its clamps."""
    body = F._shader("rocketpaint", c or "#F2F2F0", 0.3, coat=0.4)
    box(p, "pad", (0, 0, 0.6 * s), (7.0 * s, 7.0 * s, 1.2 * s), F.mat("concrete", "#A8A49C"), bev=0.06 * s)
    turn(p, "body", [(0.0, 0.0), (1.9 * s, 0.0), (2.0 * s, 0.4 * s), (2.0 * s, 8.0 * s), (1.85 * s, 8.4 * s), (1.85 * s, 14.0 * s), (0.0, 14.0 * s)], (0, 0, 2.2 * s), body,
         seg=32)
    for k, z in enumerate((5.0, 9.0, 13.4)):
        _torus(p, f"band{k}", 1.95 * s if z < 9 else 1.82 * s, 0.1 * s, (0, 0, z * s), paint("#222226"), seg=32, ring=6)
    turn(p, "nose", [(0.0, 0.0), (1.85 * s, 0.0), (1.6 * s, 1.8 * s), (1.0 * s, 3.6 * s), (0.0, 5.0 * s)], (0, 0, 16.2 * s), paint(c and "#D03A2E" or "#D03A2E"), seg=32)
    for i in range(4):
        a = i * math.tau / 4 + math.pi / 4
        fin = _prism(p, f"fin{i}", [(1.6 * s, 2.4 * s), (3.6 * s, 1.4 * s), (3.4 * s, 4.0 * s), (1.6 * s, 6.5 * s)], -0.12 * s, 0.12 * s, paint("#D03A2E"), bev=0.04 * s)
        fin.rotation_euler = (0, 0, a)
        fin.location = Matrix.Rotation(a, 3, "Z") @ fin.location
        turn(p, f"bell{i}", [(0.3 * s, 0.0), (0.6 * s, -0.9 * s), (0.65 * s, -1.0 * s)], (math.cos(a) * 0.9 * s, math.sin(a) * 0.9 * s, 2.2 * s), steel("#5A5E64"), seg=16,
             cap=False)
        box(p, f"clamp{i}", (math.cos(a) * 2.6 * s, math.sin(a) * 2.6 * s, 1.8 * s), (0.6 * s, 0.6 * s, 1.2 * s), steel("#6A6E74"), bev=0.05 * s, rot=(0, 0, a))
    _whole(p)
    return p.done((7.0 * s, 7.0 * s))


def ship(p, s, c, m, rnd, era=None, **_):
    """A sailing ship: a planked hull curving up to its bow, a square stern with a raised deck, three masts with
    yards and full sails, a bowsprit, rigging; floating with its waterline at the ground."""
    hull_m = F.mat("wood", c or "#5E3E26")
    L0, L1 = -13.0 * s, 16.0 * s
    bm = bmesh.new()
    rows = []
    n = 22
    for i in range(n + 1):
        t = i / n
        y = L0 + (L1 - L0) * t
        w = 4.0 * s * (math.sin(math.pi * (0.18 + 0.82 * t)) ** 0.55) if t < 0.98 else 0.15 * s
        top = (4.6 + 1.6 * max(0.0, (0.15 - t) / 0.15) + 1.2 * max(0.0, (t - 0.8) / 0.2)) * s
        sec = [(-w, top), (-w * 0.97, 2.6 * s), (-w * 0.75, 0.6 * s), (-w * 0.2, -0.9 * s), (0.0, -1.0 * s), (w * 0.2, -0.9 * s), (w * 0.75, 0.6 * s), (w * 0.97, 2.6 * s),
               (w, top)]
        rows.append([bm.verts.new((x, y, z)) for x, z in sec])
    for i in range(n):
        for j in range(len(rows[0]) - 1):
            f = bm.faces.new((rows[i][j], rows[i + 1][j], rows[i + 1][j + 1], rows[i][j + 1]))
            f.smooth = True
    bm.faces.new(list(reversed(rows[0])))  # the transom
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    F._obj(p, "hull", bm, hull_m)
    deck = F.mat("floorboards", "#A88A64")
    box(p, "deck", (0, 1.0 * s, 4.2 * s), (6.6 * s, 22.0 * s, 0.2 * s), deck, bev=0.02 * s)
    box(p, "sterncastle", (0, -10.0 * s, 5.4 * s), (7.4 * s, 5.0 * s, 2.6 * s), hull_m, bev=0.08 * s)
    box(p, "stripe", (0, 0.5 * s, 3.4 * s), (8.1 * s, 22.0 * s, 0.5 * s), paint("#C8A040"), bev=0.05 * s)
    sail = F._shader("sailcloth", "#EDE4D0", 0.85, sheen=0.3)
    w_ = wood("#4E3A26", dark=True)
    rod(p, "bowsprit", (0, 14.0 * s, 5.2 * s), (0, 22.0 * s, 8.0 * s), 0.25 * s, w_, seg=10)
    for k, (y, h) in enumerate(((-6.0, 20.0), (2.0, 24.0), (10.0, 18.0))):
        rod(p, f"mast{k}", (0, y * s, 3.0 * s), (0, y * s, (4.2 + h) * s), 0.32 * s, w_, seg=10)
        for j, (zf, half) in enumerate(((0.45, 5.0), (0.8, 3.8))):
            z = (4.2 + h * zf) * s
            rod(p, f"yard{k}{j}", (-half * s, y * s + 0.35 * s, z + 0.3 * s), (half * s, y * s + 0.35 * s, z + 0.3 * s), 0.14 * s, w_, seg=8)
            zb = z - h * 0.3 * s
            _sheet(p, f"sail{k}{j}", -half * 0.95 * s, half * 0.95 * s, z, lambda x, zb=zb: zb,
                   lambda x, zz, y=y, z=z, zb=zb: y * s + 0.5 * s + 0.9 * s * math.sin(math.pi * (z - zz) / max(z - zb, 1e-3)) * (1 - (x / (5.0 * s)) ** 2),
                   sail, thick=0.05 * s, nx=14, nz=8)
        for sd in (-1, 1):
            rod(p, f"shroud{k}{'l' if sd < 0 else 'r'}", (sd * 3.9 * s, (y - 1.5) * s, 4.4 * s), (0, y * s, (4.2 + h * 0.92) * s), 0.04 * s, linen("#3A3228"), seg=4)
    _whole(p)
    return p.done((9.0 * s, 34.0 * s))


def _town_building(kind):
    """A building of the real town (town.py) standing on its own in an open place: a house, a shop (a tavern, a
    workshop) with its name on the sign, a row house; centred, its front toward +y."""
    def make(p, s, c, m, rnd, era=None, night=False, label=None, **_):
        import kit
        import town as T
        era = era if era in kit.ERAS else "industrial"
        w = {"house": 9.0, "townhouse": 6.5}.get(kind, 8.0) * max(0.7, min(s, 1.5))
        if kind == "house":
            objs, d = T.house(p.col, p.name, w, era, night, rnd)
        elif kind == "townhouse":
            objs, d = T.terrace(p.col, p.name, w, era, night, rnd)
        else:
            name = label or {"tavern": "The Crown", "workshop": "Smithy"}.get(kind) or rnd.choice(T.arch.shop_names(era))
            objs, d = T.shop(p.col, p.name, w, era, night, rnd, name)
        for ob in objs:
            ob.location.y += d / 2 * M  # its middle on the origin
        objs = T._merge(objs, f"{p.name}_building", always=True)  # one object, as in the town: its parts keep their places
        for ob in objs:
            if ob.type == "MESH":
                p.parts.append(F.centre(ob))
            elif ob.type == "LIGHT":
                p.lights.append(ob)
            else:
                p.parts.append(ob)
        return p.done((w * M, d * M))
    return make


def ladder(p, s, c, m, rnd, era=None, **_):
    """A wooden ladder leaning back: two rails, round rungs let into them, the rails' feet a little worn."""
    w = F.mat("wood", c or "#B8925E")
    lean = 0.12
    for sd in (-1, 1):
        box(p, f"rail{'l' if sd < 0 else 'r'}", (sd * 0.8 * s, -0.48 * s, 3.95 * s), (0.18 * s, 0.26 * s, 8.0 * s), w, bev=0.03 * s, rot=(lean, 0, 0))
    for i in range(8):
        z = (0.6 + i * 0.95) * s
        y = -0.48 * s - (z - 3.95 * s) * math.tan(lean)
        rod(p, f"rung{i}", (-0.82 * s, y, z), (0.82 * s, y, z), 0.07 * s, w, seg=8)
    return p.done((2.0 * s, 1.6 * s))


MAKERS = {"ladder": ladder, "fence": fence, "flowers": flowers, "campfire": campfire, "tent": tent, "gravestone": gravestone, "picnic-table": picnic_table,
          "swing-set": swing_set, "slide": slide, "traffic-light": traffic_light, "phone-booth": phone_booth, "dumpster": dumpster,
          "fountain": fountain, "cannon": cannon, "anchor": anchor, "log": log, "pumpkin": pumpkin, "scarecrow": scarecrow, "flag": flag,
          "railing": railing, "balloons": balloons, "gift": gift, "cake": cake, "christmas-tree": christmas_tree, "suitcase": suitcase,
          "cage": cage, "cauldron": cauldron, "anvil": anvil, "spinning-wheel": spinning_wheel, "telescope": telescope, "mine-cart": mine_cart,
          "sarcophagus": sarcophagus, "obelisk": obelisk, "rubble": rubble, "broken-wall": broken_wall, "charred-beam": charred_beam,
          "arch": arch_, "cactus": cactus, "car": car}
MAKERS.update({k: _town_building(k) for k in ("house", "building", "townhouse", "shopfront", "tavern", "workshop")})
MAKERS.update({"church": church, "tower": tower, "castle-wall": castle_wall, "pyramid": pyramid, "rocket": rocket, "ship": ship})


def register_kit():
    import kit
    kit.MAKERS.update(MAKERS)
    kit.REAL_PROPS = True
    kit.ERA_AWARE = getattr(kit, "ERA_AWARE", set()) | set(MAKERS)
