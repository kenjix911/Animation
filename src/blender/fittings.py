"""The rest of what goes in rooms made real (owner, 2026-12-04: "start 1, 2 and 3": every kit piece realistic, the
rooms' pieces first). Same kinds, footprints, heights and seats as the kit's, built on furniture.py's shapes and
materials: banners and curtains that hang in folds, a mirror that reflects, fluted columns, a marble statue, stone
stairs with nosings, kitchens and bathrooms (porcelain, steel, chrome), a piano, church pews, an altar, a lectern,
candelabra, lanterns and torches that light the room, a classroom's chalkboard, desks and lockers, an office chair on
casters, a hospital bed, a museum case, a cash register, a globe, a coffin, screens, waiting-room seats, a microwave,
a water cooler, a vending machine, lift doors and their buttons, a lab bench with glassware.

Every maker takes the kit's arguments (p, s, c, m, rnd; era when the builder gives it) and builds in the kit's units,
centred on the origin, standing on z = 0, its front toward +y; wall pieces on the wall at y = 0."""

import math

import bmesh
import bpy
from mathutils import Matrix, Vector

import arch
import furniture as F
from furniture import OLD, PERIOD, box, turn, path, rod, Blocks, brass, iron, paint, upholstery, linen, wax, wood, glow

HEAD_ROOM = 9.4


def porcelain(c=None):
    return F._shader("porcelain", c or "#F4F2EE", 0.08, coat=0.6)


def chrome():
    return F._shader("chrome", "#D8DCE0", 0.06, metallic=1.0)


def steel(c=None):
    return F._shader("steel", c or "#A8ACB0", 0.32, metallic=1.0, bump=0.02, scale=400.0)


def lacquer(c=None):
    return F._shader("lacquer", c or "#0E0E10", 0.12, coat=1.0)


def plastic(c):
    return F._shader("plastic", c, 0.45, bump=0.01, scale=60.0)


def glass():
    return arch.mat("pane", "#D0DCE2")


def stone(c=None, kind="stone"):
    return F.mat(kind, c or "#B8B0A2")


# ----------------------------------------------------------------------------- shapes

def _torus(p, name, R, r, at, material, rot=None, sy=1.0, seg=32, ring=8):
    """A ring (major radius R, tube radius r) round z, squashed along y by sy (an oval seat)."""
    bm = bmesh.new()
    rings = []
    for i in range(seg):
        a = math.tau * i / seg
        c = Vector((math.cos(a) * R, math.sin(a) * R * sy, 0.0))
        out = Vector((math.cos(a), math.sin(a) * sy, 0.0)).normalized()
        rings.append([bm.verts.new(c + out * (r * math.cos(b)) + Vector((0, 0, r * math.sin(b)))) for b in (math.tau * j / ring for j in range(ring))])
    for i in range(seg):
        a, b = rings[i], rings[(i + 1) % seg]
        for j in range(ring):
            k = (j + 1) % ring
            f = bm.faces.new((a[j], b[j], b[k], a[k]))
            f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return F._obj(p, name, bm, material, loc=at, rot=rot)


def _sheet(p, name, x0, x1, z_top, z_bot, y_at, material, thick=0.05, nx=28, nz=12):
    """Cloth hanging from z_top: z_bot(x) its lower edge, y_at(x, z) its folds. Solid, smooth."""
    bm = bmesh.new()
    grid = []
    for i in range(nx + 1):
        x = x0 + (x1 - x0) * i / nx
        zb = z_bot(x)
        grid.append([bm.verts.new((x, y_at(x, z_top + (zb - z_top) * j / nz), z_top + (zb - z_top) * j / nz)) for j in range(nz + 1)])
    for i in range(nx):
        for j in range(nz):
            f = bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]))
            f.smooth = True
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=thick)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    for f in bm.faces:
        f.smooth = True
    return F._obj(p, name, bm, material)


def _hollow(p, name, c, size, wall, depth, material, bev=0.3, rot=None):
    """A rounded box with a hollow let into its top (a bath, a basin, a sink): the rim `wall` thick, `depth` deep."""
    bm = bmesh.new()
    F._cube(bm, (0, 0, 0), size, bev, 4)
    bm.normal_update()
    top = max(bm.faces, key=lambda f: f.calc_center_median().z if f.normal.z > 0.99 else -9e9)
    bmesh.ops.inset_region(bm, faces=[top], thickness=wall, depth=0.0)  # the rim round the top face
    ex = bmesh.ops.extrude_face_region(bm, geom=[top])  # the inner face pushed down: the hollow
    bmesh.ops.translate(bm, verts=[e for e in ex["geom"] if isinstance(e, bmesh.types.BMVert)], vec=(0, 0, -depth))
    bmesh.ops.delete(bm, geom=[top], context="FACES")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    F._smooth(bm, 50.0)
    return F._obj(p, name, bm, material, loc=c, rot=rot)


def _velvet_mat(c, trim="#C9A227"):
    """A banner's cloth: its colour, a gold border down the sides and across the top, a gold device in the middle."""
    name = f"fit_banner_{c.lstrip('#')}"
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.85
    b.inputs["Sheen Weight"].default_value = 0.7
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    X, Z = sep.outputs["X"], sep.outputs["Z"]
    mm = arch._math
    edge = mm(nt, "MINIMUM", mm(nt, "MINIMUM", X, mm(nt, "SUBTRACT", 1.0, X)), mm(nt, "MULTIPLY", mm(nt, "SUBTRACT", 1.0, Z), 0.5))
    border = mm(nt, "LESS_THAN", edge, 0.06)
    dx, dz = mm(nt, "SUBTRACT", X, 0.5), mm(nt, "MULTIPLY", mm(nt, "SUBTRACT", Z, 0.6), 0.55)
    rr = mm(nt, "SQRT", mm(nt, "ADD", mm(nt, "MULTIPLY", dx, dx), mm(nt, "MULTIPLY", dz, dz)))
    ring = mm(nt, "MULTIPLY", mm(nt, "LESS_THAN", rr, 0.2), mm(nt, "GREATER_THAN", rr, 0.15))
    star = mm(nt, "LESS_THAN", mm(nt, "ADD", mm(nt, "ABSOLUTE", dx), mm(nt, "ABSOLUTE", dz)), 0.09)
    gold = mm(nt, "MINIMUM", mm(nt, "ADD", mm(nt, "ADD", border, ring), star), 1.0)
    mx = nt.nodes.new("ShaderNodeMix")
    mx.data_type = "RGBA"
    nt.links.new(gold, mx.inputs["Factor"])
    mx.inputs["A"].default_value = arch._rgb(c)
    mx.inputs["B"].default_value = arch._rgb(trim)
    nt.links.new(mx.outputs["Result"], b.inputs["Base Color"])
    nt.links.new(gold, b.inputs["Metallic"])
    return m


# ----------------------------------------------------------------------------- on the walls

def banner(p, s, c, m, rnd, era=None, **_):
    """A banner hanging in soft folds from a brass rod on brackets, a gold border and device, a pointed foot."""
    cl = _velvet_mat(c or "#9E1B2B")
    g = brass("#C9A227")
    turn(p, "rod", [(0.0, -1.62 * s), (0.07 * s, -1.6 * s), (0.07 * s, 1.6 * s), (0.0, 1.62 * s)], (0, 0.24 * s, 9.0 * s), g, seg=10, rot=(0, math.pi / 2, 0))
    for sd in (-1, 1):
        turn(p, f"finial{'l' if sd < 0 else 'r'}", [(0.0, 0.0), (0.13 * s, 0.05 * s), (0.15 * s, 0.15 * s), (0.06 * s, 0.3 * s), (0.0, 0.34 * s)],
             (sd * 1.6 * s, 0.24 * s, 9.0 * s), g, seg=12, rot=(0, sd * math.pi / 2, 0))
        box(p, f"bracket{'l' if sd < 0 else 'r'}", (sd * 1.2 * s, 0.11 * s, 9.0 * s), (0.08 * s, 0.26 * s, 0.1 * s), iron(), bev=0.02 * s)
    w = 1.3 * s
    _sheet(p, "cloth", -w, w, 8.92 * s, lambda x: (3.4 - 0.9 * (1 - abs(x) / (1.3 * s))) * s,
           lambda x, z: 0.24 * s + 0.045 * s * math.sin(x / s * 7.0) * min(1.0, (8.92 * s - z) / (1.5 * s)), cl, thick=0.04 * s)
    return p.done((3.3 * s, 0.4 * s))


def curtain(p, s, c, m, rnd, era=None, **_):
    """Curtains: a pole with finials and rings, two drapes hanging in deep folds to the floor, gathered at the edges."""
    cl = upholstery(c or "#7A1F2B")
    pole = brass() if era in OLD + PERIOD or not era else iron("#3A3A3E")
    turn(p, "pole", [(0.0, -3.3 * s), (0.07 * s, -3.28 * s), (0.07 * s, 3.28 * s), (0.0, 3.3 * s)], (0, 0.4 * s, 9.2 * s), pole, seg=10, rot=(0, math.pi / 2, 0))
    for sd in (-1, 1):
        nm = "l" if sd < 0 else "r"
        turn(p, f"finial{nm}", [(0.0, 0.0), (0.16 * s, 0.05 * s), (0.18 * s, 0.2 * s), (0.08 * s, 0.36 * s), (0.0, 0.4 * s)],
             (sd * 3.3 * s, 0.4 * s, 9.2 * s), pole, seg=12, rot=(0, sd * math.pi / 2, 0))
        box(p, f"bracket{nm}", (sd * 2.9 * s, 0.2 * s, 9.2 * s), (0.08 * s, 0.4 * s, 0.1 * s), pole, bev=0.02 * s)
        a, b = (-3.15 * s, -1.65 * s) if sd < 0 else (1.65 * s, 3.15 * s)
        _sheet(p, f"drape{nm}", a, b, 9.05 * s, lambda x: 0.06 * s,
               lambda x, z, a=a: 0.4 * s + 0.11 * s * math.sin((x - a) / s * 9.0), cl, thick=0.04 * s, nx=40, nz=10)
        for k in range(5):
            x = a + (b - a) * (k + 0.5) / 5
            _torus(p, f"ring{nm}{k}", 0.11 * s, 0.022 * s, (x, 0.4 * s, 9.2 * s), pole, rot=(0, math.pi / 2, 0), seg=16, ring=6)
    return p.done((6.6 * s, 0.7 * s))


def mirror(p, s, c, m, rnd, era=None, **_):
    """A wall mirror in a moulded frame (gilt in an old room, dark wood in a modern one): silvered glass that reflects."""
    fr = brass("#B8892E") if era in OLD + PERIOD or not era else wood(dark=True)
    w, h, z = 2.1 * s, 3.1 * s, 5.0 * s
    F.moulding(p, "frame", 0, z, w, h, F.GILT, -0.02 * s, fr, k=s)
    box(p, "glass", (0, 0.04 * s, z), (w + 0.04 * s, 0.03 * s, h + 0.04 * s), F._shader("mirror", "#E8EEF2", 0.02, metallic=1.0), bev=0.0)
    box(p, "backing", (0, -0.005 * s, z), (w + 0.5 * s, 0.03 * s, h + 0.5 * s), wood("#3A2A1E", dark=True), bev=0.0)
    return p.done((2.6 * s, 0.4 * s))


def column(p, s, c, m, rnd, era=None, height=11.0, **_):
    """A classical column: a square plinth, a moulded base, a fluted shaft narrowing toward the top, a capital and an
    abacus slab."""
    st = F._main(m or "marble", c or "#E4DED4") if (m or "marble") != "stone" else stone(c)
    H = height * s
    box(p, "plinth", (0, 0, 0.18 * s), (2.0 * s, 2.0 * s, 0.36 * s), st, bev=0.02 * s)
    turn(p, "base", [(0.0, 0.0), (0.9 * s, 0.0), (0.9 * s, 0.12 * s), (0.82 * s, 0.22 * s), (0.75 * s, 0.26 * s), (0.79 * s, 0.34 * s), (0.72 * s, 0.42 * s), (0.0, 0.42 * s)],
         (0, 0, 0.35 * s), st, seg=32)
    z0, z1 = 0.75 * s, H - 0.95 * s
    bm = bmesh.new()  # the shaft: 20 flutes, swelling a little a third of the way up (entasis)
    seg, rows = 80, 16
    ringv = []
    for j in range(rows + 1):
        t = j / rows
        r0 = 0.7 * s * (1.0 - 0.14 * t + 0.04 * math.sin(math.pi * min(1.0, t * 1.4)))
        ringv.append([bm.verts.new((math.cos(a) * r0 * (1 - 0.045 * max(0.0, math.cos(20 * a)) ** 2), math.sin(a) * r0 * (1 - 0.045 * max(0.0, math.cos(20 * a)) ** 2),
                                    z0 + (z1 - z0) * t)) for a in (math.tau * i / seg for i in range(seg))])
    for j in range(rows):
        for i in range(seg):
            f = bm.faces.new((ringv[j][i], ringv[j][(i + 1) % seg], ringv[j + 1][(i + 1) % seg], ringv[j + 1][i]))
            f.smooth = True
    bm.faces.new(list(reversed(ringv[0])))
    bm.faces.new(ringv[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    F._obj(p, "shaft", bm, st)
    turn(p, "capital", [(0.0, 0.0), (0.62 * s, 0.0), (0.64 * s, 0.08 * s), (0.6 * s, 0.14 * s), (0.66 * s, 0.2 * s), (0.86 * s, 0.42 * s), (0.9 * s, 0.5 * s), (0.0, 0.5 * s)],
         (0, 0, z1 - 0.02 * s), st, seg=32)
    box(p, "abacus", (0, 0, H - 0.22 * s), (2.0 * s, 2.0 * s, 0.44 * s), st, bev=0.03 * s)
    return p.done((2.1 * s, 2.1 * s))


def statue(p, s, c, m, rnd, era=None, **_):
    """A marble statue on a moulded pedestal: a robed figure, one hand on its chest, the other holding up a scroll."""
    st = F._main(m or "marble", c or "#ECE6DC")
    box(p, "plinth", (0, 0, 0.15 * s), (2.4 * s, 2.4 * s, 0.3 * s), st, bev=0.03 * s)
    box(p, "die", (0, 0, 1.0 * s), (2.0 * s, 2.0 * s, 1.4 * s), st, bev=0.02 * s)
    box(p, "cap", (0, 0, 1.85 * s), (2.4 * s, 2.4 * s, 0.3 * s), st, bev=0.04 * s)
    z = 2.0 * s
    robe = turn(p, "robe", [(0.0, 0.0), (0.82 * s, 0.0), (0.8 * s, 0.25 * s), (0.66 * s, 1.2 * s), (0.56 * s, 2.2 * s), (0.6 * s, 2.9 * s), (0.66 * s, 3.3 * s),
                            (0.5 * s, 3.55 * s), (0.2 * s, 3.65 * s), (0.0, 3.66 * s)], (0, 0, z), st, seg=28)
    robe.scale = (1.0, 0.72, 1.0)
    turn(p, "neck", [(0.0, 0.0), (0.16 * s, 0.0), (0.15 * s, 0.35 * s), (0.0, 0.36 * s)], (0, 0, z + 3.5 * s), st, seg=14)
    turn(p, "head", [(0.0, 0.0), (0.2 * s, 0.02 * s), (0.34 * s, 0.25 * s), (0.38 * s, 0.5 * s), (0.34 * s, 0.75 * s), (0.2 * s, 0.92 * s), (0.0, 0.96 * s)],
         (0, 0, z + 3.75 * s), st, seg=20)
    path(p, "armr", [(0.55 * s, 0, z + 3.3 * s), (0.75 * s, 0.1 * s, z + 2.6 * s), (0.35 * s, 0.45 * s, z + 2.45 * s), (0.05 * s, 0.5 * s, z + 2.75 * s)],
         [0.17 * s, 0.15 * s, 0.13 * s, 0.12 * s], st, seg=12)
    path(p, "arml", [(-0.55 * s, 0, z + 3.3 * s), (-0.85 * s, 0.1 * s, z + 3.9 * s), (-0.95 * s, 0.15 * s, z + 4.6 * s)],
         [0.17 * s, 0.14 * s, 0.12 * s], st, seg=12)
    turn(p, "scroll", [(0.0, -0.4 * s), (0.11 * s, -0.4 * s), (0.11 * s, 0.4 * s), (0.0, 0.4 * s)], (-0.98 * s, 0.15 * s, z + 4.75 * s), st, seg=12,
         rot=(0, math.pi / 2, 0))
    path(p, "sash", [(0.5 * s, 0.38 * s, z + 3.1 * s), (0.0, 0.5 * s, z + 2.5 * s), (-0.5 * s, 0.45 * s, z + 1.8 * s)], 0.09 * s, st, seg=10)
    return p.done((2.5 * s, 2.5 * s))


def chalkboard(p, s, c, m, rnd, era=None, **_):
    """A chalkboard: a wooden frame, slate written on in chalk and half wiped, a ledge with chalk and a duster."""
    fr = wood("#8A6A48")
    board = F._shader("slate", c or "#22302A", 0.85, bump=0.08, scale=60.0)
    box(p, "board", (0, 0.03 * s, 5.0 * s), (7.6 * s, 0.06 * s, 3.6 * s), board, bev=0.0)
    for k, (cx, cz, w, h) in enumerate(((0, 6.9, 8.0, 0.2), (0, 3.1, 8.0, 0.2), (-3.9, 5.0, 0.2, 3.6), (3.9, 5.0, 0.2, 3.6))):
        box(p, f"frame{k}", (cx * s, 0.07 * s, cz * s), (w * s, 0.14 * s, h * s), fr, bev=0.02 * s)
    box(p, "ledge", (0, 0.3 * s, 2.98 * s), (7.6 * s, 0.4 * s, 0.08 * s), fr, bev=0.015 * s)
    writing = Blocks()
    for row in range(4):  # lines of writing: short strokes, a word at a time (on its own part, clear of the board)
        x = -3.2
        while x < 2.6 - row * 0.6:
            w = rnd.uniform(0.25, 0.8)
            writing.box(((x + w / 2) * s, 0.09 * s, (6.2 - row * 0.55) * s), (w * s, 0.01 * s, 0.07 * s), "#E8E8E2")
            x += w + rnd.uniform(0.12, 0.25)
    writing.part(p, "writing", F._attr_mat("chalk", 0.9))
    chalk = Blocks()
    for k in range(3):
        chalk.box(((-2.6 + k * 0.4) * s, 0.36 * s, 3.06 * s), (0.3 * s, 0.07 * s, 0.07 * s), "#F2F0EA")
    chalk.box((2.4 * s, 0.32 * s, 3.1 * s), (0.7 * s, 0.24 * s, 0.16 * s), "#5A4A3A", 0.03 * s)
    chalk.part(p, "chalk", F._attr_mat("chalk", 0.9))
    return p.done((8.0 * s, 0.6 * s))


def kitchen_cabinets(p, s, c, m, rnd, era=None, **_):
    """Wall cupboards: a carcass, three shaker doors with bar handles, a light strip under them."""
    w = F._main(m, c or "#E6E0D4") if m else paint(c or "#E6E0D4")
    box(p, "body", (0, 0.4 * s, 7.0 * s), (6.0 * s, 1.3 * s, 2.4 * s), w, bev=0.02 * s)
    for i in range(3):
        x = (-2.0 + i * 2.0) * s
        box(p, f"door{i}", (x, 1.085 * s, 7.0 * s), (1.9 * s, 0.07 * s, 2.3 * s), w, bev=0.02 * s)
        box(p, f"panel{i}", (x, 1.13 * s, 7.0 * s), (1.45 * s, 0.03 * s, 1.85 * s), w, bev=0.01 * s)
        box(p, f"handle{i}", (x + (0.75 if i < 2 else -0.75) * s, 1.18 * s, 6.3 * s), (0.06 * s, 0.07 * s, 0.5 * s), steel(), bev=0.02 * s)
    box(p, "strip", (0, 0.7 * s, 5.79 * s), (5.6 * s, 0.12 * s, 0.03 * s), glow("#FFF0D8", 4.0), bev=0.0)
    return p.done((6.1 * s, 1.4 * s))


def screen(p, s, c, m, rnd, era=None, **_):
    """A big screen on the wall: a thin black bezel, a bright picture (a headline band and lines of text)."""
    box(p, "case", (0, 0.1 * s, 6.6 * s), (6.0 * s, 0.2 * s, 3.4 * s), plastic("#121214"), bev=0.04 * s)
    col = c or "#2A5AA8"
    box(p, "display", (0, 0.225 * s, 6.6 * s), (5.7 * s, 0.01 * s, 3.1 * s), glow(col, 2.2), bev=0.0)
    lines = Blocks()
    lines.box((0, 0.25 * s, 7.75 * s), (5.4 * s, 0.01 * s, 0.5 * s), "#E8EEF8")
    for i in range(4):
        lines.box((-0.4 * s, 0.25 * s, (7.1 - i * 0.45) * s), ((4.4 - i * 0.5) * s, 0.01 * s, 0.18 * s), "#FFE38A")
    lines.part(p, "text", glow("#F4F0E0", 3.0))
    p.light((0, 1.6 * s, 6.6 * s), 160.0 * s * s, col, 1.0)
    return p.done((6.0 * s, 0.6 * s))


def torch(p, s, c, m, rnd, era=None, **_):
    """A torch in an iron sconce on the wall: a back plate, an arm, a ring holding the torch, its head bound in cloth,
    a flame."""
    fe = iron()
    box(p, "plate", (0, 0.03 * s, 5.4 * s), (0.4 * s, 0.06 * s, 0.9 * s), fe, bev=0.02 * s)
    path(p, "arm", [(0, 0.05 * s, 5.2 * s), (0, 0.3 * s, 5.25 * s), (0, 0.45 * s, 5.55 * s)], 0.04 * s, fe, seg=8)
    _ = F._knob
    _torus(p, "ring", 0.17 * s, 0.03 * s, (0, 0.47 * s, 5.55 * s), fe, seg=16, ring=6)
    rod(p, "stick", (0, 0.4 * s, 5.0 * s), (0, 0.62 * s, 6.5 * s), 0.12 * s, wood("#4A3220", dark=True))
    turn(p, "head", [(0.0, 0.0), (0.16 * s, 0.0), (0.2 * s, 0.2 * s), (0.18 * s, 0.45 * s), (0.0, 0.5 * s)], (0, 0.64 * s, 6.4 * s), F.mat("bark", "#3A2A1E"),
         seg=12, rot=(-0.14, 0, 0))
    F._flame(p, "flame", (0, 0.7 * s, 6.82 * s), 0.9 * s, 0.24 * s, 16.0)
    p.light((0, 1.0 * s, 7.1 * s), 180.0 * s * s, "#FF9A50", 0.25)
    return p.done((0.8 * s, 1.2 * s))


def elevator_doors(p, s, c, m, rnd, era=None, **_):
    """Lift doors: a steel surround, two brushed steel doors meeting in the middle, the floor number lit above, a call
    button beside."""
    st = steel(c or "#B9BEC4")
    for k, (cx, cz, w, h) in enumerate(((-2.6, 4.0, 0.6, 8.0), (2.6, 4.0, 0.6, 8.0), (0, 8.2, 5.88, 0.6))):
        # the head piece is 4 cm wider, 2 cm proud at the front and 2 cm in at the back: no face shared with the sides
        box(p, f"surround{k}", (cx * s, 0.12 * s + (0.02 * s if k == 2 else 0.0), cz * s), (w * s, 0.24 * s, h * s), steel("#8A9096"), bev=0.03 * s)
    for sd in (-1, 1):
        box(p, f"door{'l' if sd < 0 else 'r'}", (sd * 1.16 * s, 0.06 * s, 3.97 * s), (2.24 * s, 0.1 * s, 7.86 * s), st, bev=0.01 * s)
    box(p, "sill", (0, 0.3 * s, 0.02 * s), (4.6 * s, 0.6 * s, 0.04 * s), steel("#6E7378"), bev=0.0)
    box(p, "display", (0, 0.26 * s, 8.2 * s), (1.2 * s, 0.04 * s, 0.36 * s), plastic("#101012"), bev=0.01 * s)
    box(p, "number", (0, 0.32 * s, 8.2 * s), (0.5 * s, 0.01 * s, 0.24 * s), glow("#FF5A3A", 3.0), bev=0.0)
    return p.done((5.8 * s, 0.8 * s))


def button_panel(p, s, c, m, rnd, era=None, **_):
    """A lift's buttons: a steel plate with screws, round buttons in steel rings, one lit."""
    box(p, "plate", (0, 0.03 * s, 4.4 * s), (1.0 * s, 0.06 * s, 2.3 * s), steel(), bev=0.02 * s)
    for i in range(6):
        x, z = (-0.22 + 0.44 * (i % 2)) * s, (3.75 + 0.42 * (i // 2)) * s
        _torus(p, f"bezel{i}", 0.13 * s, 0.025 * s, (x, 0.07 * s, z), chrome(), rot=(math.pi / 2, 0, 0), seg=16, ring=6)
        turn(p, f"btn{i}", [(0.0, 0.0), (0.11 * s, 0.0), (0.11 * s, 0.04 * s), (0.0, 0.05 * s)], (x, 0.06 * s, z),
             glow("#FFD58A", 2.0) if i == 3 else plastic("#3A3E44"), seg=14, rot=(-math.pi / 2, 0, 0))
    for k, (x, z) in enumerate(((-0.38, 5.4), (0.38, 5.4), (-0.38, 3.4), (0.38, 3.4))):
        turn(p, f"screw{k}", [(0.0, 0.0), (0.04 * s, 0.0), (0.035 * s, 0.02 * s), (0.0, 0.025 * s)], (x * s, 0.06 * s, z * s), chrome(), seg=8,
             rot=(-math.pi / 2, 0, 0))
    return p.done((1.2 * s, 0.3 * s))


# ----------------------------------------------------------------------------- kitchens and bathrooms

def fridge(p, s, c, m, rnd, era=None, **_):
    """A fridge: rounded and white with a chrome lever in a 1940s kitchen; a two-door modern one with long handles."""
    if era in PERIOD:
        body = porcelain(c or "#F2EEE4")
        box(p, "body", (0, 0, 3.4 * s), (2.8 * s, 2.5 * s, 6.0 * s), body, bev=0.45 * s, soft=True)
        box(p, "plinth", (0, -0.05 * s, 0.2 * s), (2.6 * s, 2.3 * s, 0.4 * s), plastic("#2A2A2E"), bev=0.03 * s)
        box(p, "door", (0, 1.27 * s, 3.9 * s), (2.5 * s, 0.08 * s, 4.6 * s), body, bev=0.06 * s)
        box(p, "lever", (0.95 * s, 1.36 * s, 4.4 * s), (0.18 * s, 0.14 * s, 0.7 * s), chrome(), bev=0.05 * s)
        return p.done((2.9 * s, 2.8 * s))
    body = steel(c or "#C8CCD0") if not c else paint(c)
    box(p, "body", (0, 0, 3.2 * s), (2.8 * s, 2.5 * s, 6.4 * s), body, bev=0.08 * s)
    for k, (z0, z1) in enumerate(((0.3, 4.2), (4.28, 6.35))):
        box(p, f"door{k}", (0, 1.285 * s, (z0 + z1) / 2 * s), (2.72 * s, 0.07 * s, (z1 - z0) * s), body, bev=0.04 * s)
        box(p, f"handle{k}", (1.05 * s, 1.42 * s, ((z0 + z1) / 2 + (0.6 if k == 0 else -0.2)) * s), (0.1 * s, 0.1 * s, 1.3 * s), chrome(), bev=0.03 * s)
        rod(p, f"hstand{k}a", (1.05 * s, 1.32 * s, ((z0 + z1) / 2 + (0.6 if k == 0 else -0.2) - 0.55) * s),
            (1.05 * s, 1.4 * s, ((z0 + z1) / 2 + (0.6 if k == 0 else -0.2) - 0.55) * s), 0.03 * s, chrome(), seg=6)
    box(p, "kick", (0, 1.1 * s, 0.15 * s), (2.6 * s, 0.1 * s, 0.26 * s), plastic("#2A2A2E"), bev=0.01 * s)
    return p.done((2.9 * s, 2.8 * s))


def stove(p, s, c, m, rnd, era=None, **_):
    """A cooker: a black iron range with a brass rail in an old kitchen; a modern one with a glass oven door, a steel
    hob with four burners and knobs along the front."""
    if era in OLD + PERIOD:
        fe = iron("#1C1C1E")
        box(p, "body", (0, 0, 1.5 * s), (3.0 * s, 2.3 * s, 2.8 * s), fe, bev=0.04 * s)
        box(p, "top", (0, 0.02 * s, 2.96 * s), (3.1 * s, 2.4 * s, 0.12 * s), fe, bev=0.03 * s)
        for k, x in enumerate((-0.72, 0.72)):
            box(p, f"door{k}", (x * s, 1.17 * s, 1.5 * s), (1.2 * s, 0.06 * s, 1.4 * s), fe, bev=0.03 * s)
            F._knob(p, f"latch{k}", (x * s + 0.4 * s, 1.2 * s, 1.6 * s), 0.07 * s, brass())
        rod(p, "rail", (-1.4 * s, 1.35 * s, 2.5 * s), (1.4 * s, 1.35 * s, 2.5 * s), 0.05 * s, brass(), seg=10)
        for k, (x, y) in enumerate(((-0.7, 0.0), (0.7, 0.0))):
            turn(p, f"plate{k}", [(0.0, 0.0), (0.5 * s, 0.0), (0.5 * s, 0.05 * s), (0.0, 0.05 * s)], (x * s, y, 3.0 * s), iron("#2A2826"), seg=20)
        rod(p, "flue", (0, -0.9 * s, 3.0 * s), (0, -0.9 * s, 6.0 * s), 0.25 * s, fe, seg=14)
        return p.done((3.1 * s, 2.6 * s))
    body = steel(c or "#C8CCD0") if not c else paint(c)
    box(p, "body", (0, 0, 1.45 * s), (3.0 * s, 2.4 * s, 2.9 * s), body, bev=0.04 * s)
    box(p, "hob", (0, 0, 2.94 * s), (3.04 * s, 2.44 * s, 0.1 * s), F._shader("hobglass", "#141416", 0.08, coat=1.0), bev=0.02 * s)
    for i, (x, y) in enumerate(((-0.75, -0.55), (0.75, -0.55), (-0.75, 0.55), (0.75, 0.55))):
        _torus(p, f"burner{i}", 0.3 * s, 0.035 * s, (x * s, y * s, 3.0 * s), iron("#2A2A2E"), seg=24, ring=6)
    box(p, "door", (0, 1.22 * s, 1.25 * s), (2.6 * s, 0.06 * s, 1.8 * s), body, bev=0.03 * s)
    box(p, "window", (0, 1.255 * s, 1.15 * s), (1.9 * s, 0.01 * s, 1.0 * s), F._shader("ovenglass", "#18181A", 0.05, coat=1.0), bev=0.0)
    rod(p, "handle", (-1.0 * s, 1.36 * s, 2.0 * s), (1.0 * s, 1.36 * s, 2.0 * s), 0.05 * s, chrome(), seg=10)
    for k in range(4):
        turn(p, f"knob{k}", [(0.0, 0.0), (0.13 * s, 0.0), (0.12 * s, 0.14 * s), (0.0, 0.15 * s)], ((-1.05 + k * 0.7) * s, 1.2 * s, 2.55 * s), plastic("#2A2A2E"),
             seg=14, rot=(-math.pi / 2, 0, 0))
    return p.done((3.1 * s, 2.6 * s))


def sink(p, s, c, m, rnd, era=None, **_):
    """A basin on a fluted pedestal: porcelain, its bowl let into the top, a chrome tap curving over it."""
    po = porcelain(c)
    turn(p, "pedestal", [(0.0, 0.0), (0.55 * s, 0.0), (0.5 * s, 0.1 * s), (0.32 * s, 0.4 * s), (0.28 * s, 2.2 * s), (0.45 * s, 2.6 * s), (0.0, 2.62 * s)],
         (0, -0.05 * s, 0), po, seg=24)
    _hollow(p, "basin", (0, 0.2 * s, 2.92 * s), (2.2 * s, 1.6 * s, 0.6 * s), 0.18 * s, 0.4 * s, po, bev=0.22 * s)
    path(p, "tap", [(0, -0.5 * s, 3.2 * s), (0, -0.5 * s, 3.65 * s), (0, -0.3 * s, 3.75 * s), (0, -0.12 * s, 3.55 * s)], 0.05 * s, chrome(), seg=10)
    for sd in (-1, 1):
        turn(p, f"valve{'l' if sd < 0 else 'r'}", [(0.0, 0.0), (0.08 * s, 0.0), (0.06 * s, 0.12 * s), (0.11 * s, 0.18 * s), (0.0, 0.22 * s)],
             (sd * 0.42 * s, -0.5 * s, 3.2 * s), chrome(), seg=10)
    return p.done((2.3 * s, 1.9 * s))


def toilet(p, s, c, m, rnd, era=None, **_):
    """A toilet: a porcelain pan on its foot, an oval seat (its top where people sit), the lid up against the cistern,
    a flush lever."""
    po = porcelain(c)
    foot = turn(p, "foot", [(0.0, 0.0), (0.55 * s, 0.0), (0.5 * s, 0.15 * s), (0.42 * s, 0.9 * s), (0.62 * s, 1.35 * s), (0.0, 1.36 * s)], (0, 0.3 * s, 0), po, seg=24)
    foot.scale = (1.0, 1.35, 1.0)
    _hollow(p, "pan", (0, 0.45 * s, 1.52 * s), (1.6 * s, 2.0 * s, 0.4 * s), 0.16 * s, 0.32 * s, po, bev=0.19 * s)
    seat = _torus(p, "seat", 0.6 * s, 0.1 * s, (0, 0.5 * s, 1.77 * s), plastic("#F4F2EE"), sy=1.3, seg=28, ring=8)
    seat.scale = (1.0, 1.0, 0.75)
    box(p, "lid", (0, -0.5 * s, 2.55 * s), (1.45 * s, 0.1 * s, 1.5 * s), plastic("#F4F2EE"), bev=0.05 * s, rot=(-0.12, 0, 0))
    box(p, "cistern", (0, -0.98 * s, 2.35 * s), (1.9 * s, 0.7 * s, 1.6 * s), po, bev=0.12 * s, soft=True)
    box(p, "cistern_lid", (0, -0.98 * s, 3.2 * s), (2.0 * s, 0.8 * s, 0.12 * s), po, bev=0.04 * s)
    path(p, "lever", [(-0.75 * s, -0.6 * s, 2.9 * s), (-0.75 * s, -0.52 * s, 2.9 * s), (-0.5 * s, -0.52 * s, 2.92 * s)], 0.03 * s, chrome(), seg=6)
    return p.done((2.0 * s, 2.6 * s), seat=(0, 1.47 * s, 1.85 * s))


def bathtub(p, s, c, m, rnd, era=None, **_):
    """A bath: a roll-top on four claw feet in an old house, a panelled one in a modern bathroom; hollow, water in it,
    a chrome tap."""
    po = porcelain(c)
    old = era in OLD + PERIOD
    z0 = 0.4 * s if old else 0.0
    _hollow(p, "tub", (0, 0, z0 + (1.6 * s if old else 2.0 * s) / 2), (3.2 * s, 6.4 * s, 1.6 * s if old else 2.0 * s), 0.18 * s, 1.25 * s, po, bev=0.5 * s)
    if old:
        for k, (x, y) in enumerate(((-1.15, -2.5), (1.15, -2.5), (-1.15, 2.5), (1.15, 2.5))):
            turn(p, f"foot{k}", [(0.0, 0.0), (0.22 * s, 0.0), (0.25 * s, 0.08 * s), (0.12 * s, 0.25 * s), (0.18 * s, 0.45 * s), (0.0, 0.5 * s)],
                 (x * s, y * s, 0), brass("#B8893A"), seg=12)
    top = z0 + (1.6 * s if old else 2.0 * s)
    box(p, "water", (0, 0, top - 0.42 * s), (2.6 * s, 5.8 * s, 0.04 * s), F._shader("bathwater", "#A8D0E0", 0.02, coat=0.0), bev=0.0)
    path(p, "tap", [(0, -3.0 * s, top - 0.1 * s), (0, -3.0 * s, top + 0.45 * s), (0, -2.75 * s, top + 0.55 * s), (0, -2.55 * s, top + 0.35 * s)], 0.06 * s, chrome(), seg=10)
    return p.done((3.4 * s, 6.6 * s))


def microwave(p, s, c, m, rnd, era=None, **_):
    """A microwave on a small cupboard: its door with a dark window, a keypad, a handle."""
    w = wood("#B98F5E") if not c else paint(c)
    box(p, "stand", (0, 0, 1.5 * s), (2.2 * s, 1.6 * s, 3.0 * s), w, bev=0.03 * s)
    F._panel_door(p, "standdoor", 0, 0.8 * s, 0.3 * s, 2.8 * s, 1.9 * s, w, s, knob_x=0.7 * s)
    body = paint(c or "#2A2A2E")
    box(p, "body", (0, 0, 3.6 * s), (2.0 * s, 1.4 * s, 1.2 * s), body, bev=0.06 * s)
    # (decals stand 2.5 cm proud: the kit grows every part a little, and a closer one ends up inside the body)
    box(p, "window", (-0.3 * s, 0.725 * s, 3.6 * s), (1.2 * s, 0.01 * s, 0.8 * s), F._shader("ovenglass", "#18181A", 0.05, coat=1.0), bev=0.0)
    box(p, "keypad", (0.62 * s, 0.725 * s, 3.6 * s), (0.5 * s, 0.01 * s, 0.9 * s), plastic("#4A4A50"), bev=0.0)
    box(p, "clock", (0.62 * s, 0.75 * s, 3.92 * s), (0.36 * s, 0.01 * s, 0.14 * s), glow("#6CE85A", 2.0), bev=0.0)
    return p.done((2.3 * s, 1.7 * s))


def water_cooler(p, s, c, m, rnd, era=None, **_):
    """A water cooler: a white body with a drip tray and two taps, a blue bottle upside down on top."""
    body = plastic(c or "#E8ECEF")
    box(p, "body", (0, 0, 1.7 * s), (1.4 * s, 1.4 * s, 3.4 * s), body, bev=0.1 * s)
    box(p, "recess", (0, 0.66 * s, 2.3 * s), (0.9 * s, 0.1 * s, 0.9 * s), plastic("#B8BEC4"), bev=0.04 * s)
    box(p, "tray", (0, 0.78 * s, 1.9 * s), (0.9 * s, 0.3 * s, 0.08 * s), plastic("#5A5E64"), bev=0.02 * s)
    for k, (x, col) in enumerate(((-0.22, "#3A7AE0"), (0.22, "#E04A3A"))):
        box(p, f"tap{k}", (x * s, 0.76 * s, 2.55 * s), (0.16 * s, 0.24 * s, 0.14 * s), plastic(col), bev=0.03 * s)
    turn(p, "bottle", [(0.0, 3.4 * s), (0.12 * s, 3.4 * s), (0.12 * s, 3.55 * s), (0.55 * s, 3.8 * s), (0.6 * s, 4.0 * s), (0.6 * s, 4.8 * s), (0.5 * s, 5.0 * s),
                       (0.0, 5.02 * s)], (0, 0, 0), F._shader("bottleglass", "#9CC8E8", 0.05, coat=0.5), seg=24)
    return p.done((1.5 * s, 1.5 * s))


def vending_machine(p, s, c, m, rnd, era=None, **_):
    """A vending machine: a coloured cabinet, a lit window of rows of snacks and drinks, a coin panel, the tray."""
    body = paint(c or "#C0392B")
    box(p, "body", (0, -0.25 * s, 3.3 * s), (3.0 * s, 1.7 * s, 6.6 * s), body, bev=0.04 * s)  # its front at y 0.6: the window's recess before it
    for k, (cx, cz, w, h) in enumerate(((-1.4, 3.3, 0.2, 6.6), (1.0, 3.3, 1.0, 6.6), (-0.4, 6.3, 1.8, 0.6), (-0.4, 1.0, 1.8, 2.0))):
        box(p, f"front{k}", (cx * s, 0.85 * s, cz * s), (w * s, 0.5 * s, h * s), body, bev=0.02 * s)
    goods = Blocks()
    cols = ["#E8342E", "#F2C230", "#2F6DB5", "#4E9C3C", "#E8742A", "#8A4AA0", "#F4F0E6"]
    for r in range(5):
        z = (2.25 + r * 0.75) * s
        goods.box((-0.4 * s, 0.85 * s, z - 0.06 * s), (1.74 * s, 0.4 * s, 0.04 * s), "#B8BCC0")
        for k in range(5):
            goods.box(((-1.12 + k * 0.36) * s, 0.86 * s, z + 0.2 * s), (0.27 * s, 0.2 * s, 0.44 * s), cols[(r + k * 2) % len(cols)], 0.02 * s)
    goods.part(p, "goods", F._attr_mat("goods", 0.4))
    box(p, "glass", (-0.4 * s, 1.07 * s, 4.0 * s), (1.84 * s, 0.01 * s, 4.04 * s), glass(), bev=0.0)
    box(p, "panel", (1.0 * s, 1.13 * s, 4.2 * s), (0.5 * s, 0.03 * s, 1.6 * s), plastic("#2A2A2E"), bev=0.01 * s)
    box(p, "tray", (-0.4 * s, 1.13 * s, 1.0 * s), (1.5 * s, 0.03 * s, 0.6 * s), plastic("#1A1A1E"), bev=0.01 * s)
    box(p, "light", (-0.4 * s, 0.85 * s, 5.93 * s), (1.7 * s, 0.2 * s, 0.06 * s), glow("#E8F0FF", 6.0), bev=0.0)
    p.light((0, 2.0 * s, 4.0 * s), 120.0 * s * s, "#DDEEFF", 0.8)
    return p.done((3.2 * s, 2.4 * s))


# ----------------------------------------------------------------------------- churches and halls

def pew(p, s, c, m, rnd, era=None, **_):
    """A church pew: shaped solid ends, a seat, a panelled back with a rail, a book ledge behind."""
    w = F._main(m or "dark-wood", c)
    for sd in (-1, 1):
        bm = bmesh.new()  # the end: a board with a rounded shoulder at the top front
        pts = [(-0.85, 0.0), (0.85, 0.0), (0.85, 2.0), (0.55, 2.4), (0.2, 2.55), (-0.3, 2.5), (-0.75, 3.9), (-0.95, 4.0), (-1.0, 3.8), (-0.85, 0.0)]
        vs = [bm.verts.new((0.0, y * s, z * s)) for y, z in pts[:-1]]
        f = bm.faces.new(vs)
        bmesh.ops.solidify(bm, geom=[f], thickness=0.16 * s)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        F._obj(p, f"end{'l' if sd < 0 else 'r'}", bm, w, loc=(sd * 2.9 * s + 0.08 * s, 0, 0))
    box(p, "seat", (0, 0.05 * s, 1.92 * s), (5.7 * s, 1.6 * s, 0.16 * s), w, bev=0.03 * s)
    box(p, "back", (0, -0.82 * s, 3.0 * s), (5.7 * s, 0.1 * s, 1.9 * s), w, bev=0.02 * s, rot=(0.12, 0, 0))
    box(p, "rail", (0, -0.95 * s, 3.95 * s), (5.7 * s, 0.24 * s, 0.14 * s), w, bev=0.04 * s)
    box(p, "ledge", (0, -1.1 * s, 3.4 * s), (5.7 * s, 0.4 * s, 0.08 * s), w, bev=0.02 * s)
    box(p, "rail_low", (0, -0.3 * s, 0.5 * s), (5.7 * s, 0.12 * s, 0.25 * s), w, bev=0.02 * s)
    return p.done((6.2 * s, 1.9 * s), seat=(0, 0.87 * s, 2.0 * s))


def altar(p, s, c, m, rnd, era=None, **_):
    """An altar: a stone table on a moulded base under a white cloth falling down its front, a red runner, two brass
    candlesticks with their candles lit."""
    st = F.marble(c or "#E4DED4") if era not in OLD else stone(c or "#C8C0B0", "ashlar")
    box(p, "base", (0, 0, 0.2 * s), (5.2 * s, 2.4 * s, 0.4 * s), st, bev=0.04 * s)
    box(p, "block", (0, 0, 1.6 * s), (4.8 * s, 2.0 * s, 2.4 * s), st, bev=0.03 * s)
    box(p, "slab", (0, 0, 2.92 * s), (5.2 * s, 2.4 * s, 0.24 * s), st, bev=0.04 * s)
    box(p, "cloth", (0, 0.02 * s, 3.07 * s), (5.3 * s, 2.46 * s, 0.06 * s), linen("#F4EFE4"), bev=0.02 * s)
    box(p, "frontal", (0, 1.235 * s, 2.55 * s), (5.3 * s, 0.04 * s, 1.0 * s), linen("#F4EFE4"), bev=0.01 * s)
    box(p, "runner", (0, 0.4 * s, 3.11 * s), (1.2 * s, 1.7 * s, 0.03 * s), upholstery("#9E1B2B"), bev=0.0)
    for sd in (-1, 1):
        nm = "l" if sd < 0 else "r"
        turn(p, f"stick{nm}", [(0.0, 0.0), (0.3 * s, 0.0), (0.32 * s, 0.06 * s), (0.12 * s, 0.2 * s), (0.08 * s, 0.6 * s), (0.18 * s, 0.75 * s), (0.18 * s, 0.82 * s),
                               (0.0, 0.82 * s)], (sd * 2.0 * s, -0.4 * s, 3.1 * s), brass(), seg=16)
        turn(p, f"wax{nm}", [(0.0, 0.0), (0.11 * s, 0.0), (0.11 * s, 0.75 * s), (0.0, 0.73 * s)], (sd * 2.0 * s, -0.4 * s, 3.9 * s), wax(), seg=12)
        F._flame(p, f"flame{nm}", (sd * 2.0 * s, -0.4 * s, 4.68 * s), 0.32 * s, 0.07 * s)
        p.light((sd * 2.0 * s, -0.4 * s, 5.0 * s), 30.0 * s * s, "#FFB060", 0.15)
    return p.done((5.4 * s, 2.6 * s))


def podium(p, s, c, m, rnd, era=None, **_):
    """A lectern: a panelled wooden stand on a plinth, a sloping desk with a lip to hold the book."""
    w = F._main(m or "dark-wood", c)
    box(p, "plinth", (0, 0, 0.15 * s), (2.3 * s, 1.9 * s, 0.3 * s), w, bev=0.03 * s)
    box(p, "body", (0, 0, 1.9 * s), (1.9 * s, 1.5 * s, 3.2 * s), w, bev=0.02 * s)
    box(p, "panel", (0, 0.775 * s, 1.9 * s), (1.3 * s, 0.05 * s, 2.5 * s), w, bev=0.05 * s)
    box(p, "desk", (0, 0.1 * s, 3.75 * s), (2.3 * s, 2.0 * s, 0.14 * s), w, bev=0.03 * s, rot=(0.3, 0, 0))
    box(p, "lip", (0, 1.04 * s, 3.47 * s), (2.2 * s, 0.1 * s, 0.18 * s), w, bev=0.02 * s)
    box(p, "book", (0, 0.2 * s, 3.85 * s), (1.2 * s, 0.9 * s, 0.1 * s), F.leather("#5A1E1A"), bev=0.02 * s, rot=(0.3, 0, 0))
    return p.done((2.3 * s, 1.9 * s))


def open_book(p, s, c, m, rnd, era=None, **_):
    """A big book lying open on a lectern (docs/14: "a blank book" must be seen): the lectern's sloping desk, the
    leather cover, two fans of pages rising to a spine, blank and faintly glowing; c colours the cover."""
    w = F._main(m or "dark-wood", None)  # c is the book's cover, not the lectern
    box(p, "plinth", (0, 0, 0.15 * s), (2.3 * s, 1.9 * s, 0.3 * s), w, bev=0.03 * s)
    box(p, "body", (0, 0, 1.6 * s), (1.6 * s, 1.3 * s, 2.6 * s), w, bev=0.02 * s)
    box(p, "panel", (0, 0.665 * s, 1.6 * s), (1.1 * s, 0.05 * s, 2.0 * s), w, bev=0.04 * s)
    tilt = 0.32
    box(p, "desk", (0, 0.05 * s, 3.0 * s), (2.6 * s, 2.0 * s, 0.14 * s), w, bev=0.03 * s, rot=(tilt, 0, 0))
    box(p, "lip", (0, 1.0 * s, 2.73 * s), (2.5 * s, 0.1 * s, 0.18 * s), w, bev=0.02 * s)
    lift = Vector((0.0, -math.sin(tilt), math.cos(tilt)))  # up off the desk's top, across its slope
    on = Vector((0, 0.05 * s, 3.0 * s)) + lift * 0.07 * s
    box(p, "cover", tuple(on + lift * 0.03 * s), (2.3 * s, 1.6 * s, 0.06 * s), F.leather(c or "#4A1A16"), bev=0.02 * s, rot=(tilt, 0, 0))
    pages = glow("#F4ECD6", 0.8)  # blank parchment, lit from within
    for sd in (-1, 1):  # each half rises from the cover's edge to the spine: a shallow V
        box(p, f"pages{'l' if sd < 0 else 'r'}", tuple(on + Vector((sd * 0.55 * s, 0, 0)) + lift * 0.14 * s), (1.05 * s, 1.45 * s, 0.14 * s), pages,
            bev=0.015 * s, rot=(tilt, sd * -0.08, 0))
    box(p, "spine", tuple(on + lift * 0.2 * s), (0.08 * s, 1.5 * s, 0.06 * s), F.leather(c or "#4A1A16"), bev=0.01 * s, rot=(tilt, 0, 0))
    p.light(tuple(on + lift * 0.9 * s), 40.0 * s * s, "#FFF0C8", 0.6)
    return p.done((2.6 * s, 2.0 * s))


def candelabra(p, s, c, m, rnd, era=None, **_):
    """A candelabra: a turned brass foot and stem, two arms curving out and up to cups, three candles lit."""
    g = F._main(m or "gold", c or "#B8893A")
    turn(p, "foot", [(0.0, 0.0), (0.6 * s, 0.0), (0.6 * s, 0.06 * s), (0.42 * s, 0.2 * s), (0.16 * s, 0.32 * s), (0.0, 0.34 * s)], (0, 0, 0), g, seg=20)
    turn(p, "stem", [(0.0, 0.0), (0.1 * s, 0.0), (0.18 * s, 0.4 * s), (0.08 * s, 0.9 * s), (0.07 * s, 2.6 * s), (0.16 * s, 2.9 * s), (0.1 * s, 3.3 * s), (0.0, 3.32 * s)],
         (0, 0, 0.3 * s), g, seg=14)
    cups = [(0.0, 3.6)]
    for sd in (-1, 1):
        path(p, f"arm{'l' if sd < 0 else 'r'}", [(0, 0, 3.0 * s), (sd * 0.5 * s, 0, 2.85 * s), (sd * 0.95 * s, 0, 3.05 * s), (sd * 1.0 * s, 0, 3.4 * s)], 0.05 * s, g, seg=8)
        cups.append((sd * 1.0, 3.4))
    for k, (x, z) in enumerate(cups):
        turn(p, f"cup{k}", [(0.0, 0.0), (0.05 * s, 0.0), (0.2 * s, 0.08 * s), (0.2 * s, 0.12 * s), (0.0, 0.12 * s)], (x * s, 0, z * s), g, seg=14)
        turn(p, f"wax{k}", [(0.0, 0.0), (0.1 * s, 0.0), (0.1 * s, 0.7 * s), (0.0, 0.68 * s)], (x * s, 0, (z + 0.1) * s), wax(), seg=10)
        F._flame(p, f"flame{k}", (x * s, 0, (z + 0.82) * s), 0.32 * s, 0.07 * s)
    p.light((0, 0, 4.6 * s), 90.0 * s * s, "#FFB060", 0.3)
    return p.done((2.4 * s, 1.2 * s))


def lantern(p, s, c, m, rnd, era=None, **_):
    """A lantern: an iron frame of four posts, glass panes, a candle burning inside, a pyramid roof with a ring."""
    fe = iron("#2E2C2A")
    box(p, "base", (0, 0, 0.06 * s), (0.8 * s, 0.8 * s, 0.12 * s), fe, bev=0.02 * s)
    for k, (x, y) in enumerate(((-0.33, -0.33), (0.33, -0.33), (-0.33, 0.33), (0.33, 0.33))):
        box(p, f"post{k}", (x * s, y * s, 0.6 * s), (0.06 * s, 0.06 * s, 0.98 * s), fe, bev=0.01 * s)
    box(p, "glass", (0, 0, 0.6 * s), (0.62 * s, 0.62 * s, 0.9 * s), glass(), bev=0.0)  # one closed box of glass
    box(p, "cap", (0, 0, 1.12 * s), (0.82 * s, 0.82 * s, 0.08 * s), fe, bev=0.02 * s)
    turn(p, "roof", [(0.0, 0.0), (0.42 * s, 0.0), (0.0, 0.35 * s)], (0, 0, 1.16 * s), fe, square=True)
    _torus(p, "ring", 0.12 * s, 0.025 * s, (0, 0, 1.62 * s), fe, rot=(math.pi / 2, 0, 0), seg=16, ring=6)
    turn(p, "wax", [(0.0, 0.0), (0.09 * s, 0.0), (0.09 * s, 0.45 * s), (0.0, 0.44 * s)], (0, 0, 0.12 * s), wax(), seg=10)
    F._flame(p, "flame", (0, 0, 0.6 * s), 0.26 * s, 0.06 * s)
    p.light((0, 0, 0.7 * s), 140.0 * s * s, c or "#FFB868", 0.2)
    return p.done((1.0 * s, 1.0 * s))


def stairs(p, s, c, m, rnd, era=None, **_):
    """Steps: four treads with rounded nosings over their risers, rising toward the back, a strings at the sides."""
    st = F._main(m, c) if m else stone(c or "#B8B0A2")
    for i in range(4):
        d = (4 - i) * 1.0
        box(p, f"riser{i}", (0, (-i * 0.5 + 0.03) * s, (0.27 + i * 0.6) * s), (5.0 * s, (d - 0.06) * s, 0.54 * s), st, bev=0.01 * s)
        box(p, f"tread{i}", (0, (-i * 0.5 + 0.06) * s, (0.57 + i * 0.6) * s), (5.04 * s, (d + 0.06) * s, 0.08 * s), st, bev=0.035 * s)
    return p.done((5.2 * s, 4.2 * s))


def coffin(p, s, c, m, rnd, era=None, **_):
    """A coffin: six-sided (wide at the shoulders) of dark wood, its lid moulded, brass handles along the sides."""
    w = F._main(m or "dark-wood", c)
    outline = [(-0.8, -3.0), (0.8, -3.0), (1.2, -1.4), (0.75, 3.0), (-0.75, 3.0), (-1.2, -1.4)]
    for nm, (z0, h, grow) in (("body", (0.0, 1.35, 0.0)), ("lid", (1.35, 0.25, 0.06))):
        bm = bmesh.new()
        vs = [bm.verts.new(((x + math.copysign(grow, x)) * s, (y + math.copysign(grow, y)) * s, z0 * s)) for x, y in outline]
        f = bm.faces.new(vs)
        r = bmesh.ops.extrude_face_region(bm, geom=[f])
        bmesh.ops.translate(bm, verts=[e for e in r["geom"] if isinstance(e, bmesh.types.BMVert)], vec=(0, 0, h * s))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        es = bm.edges[:]
        bmesh.ops.bevel(bm, geom=es, offset=0.04 * s, segments=2, affect="EDGES", profile=0.5, clamp_overlap=True)
        F._obj(p, nm, bm, w)
    for sd in (-1, 1):
        for k, y in enumerate((-1.6, 0.0, 1.6)):
            xo = 1.2 - (1.2 - 0.75) * (y + 1.4) / 4.4 if y > -1.4 else 1.2
            path(p, f"handle{'l' if sd < 0 else 'r'}{k}", [(sd * (xo + 0.02) * s, (y - 0.3) * s, 0.8 * s), (sd * (xo + 0.14) * s, (y - 0.3) * s, 0.75 * s),
                                                          (sd * (xo + 0.14) * s, (y + 0.3) * s, 0.75 * s), (sd * (xo + 0.02) * s, (y + 0.3) * s, 0.8 * s)],
                 0.035 * s, brass(), seg=6)
    return p.done((2.6 * s, 6.2 * s))


def display_case(p, s, c, m, rnd, era=None, **_):
    """A museum case: a moulded wooden base, a glass case with brass edges, treasures inside on red velvet."""
    w = F._main(m or "dark-wood", c)
    box(p, "base", (0, 0, 1.1 * s), (4.0 * s, 2.0 * s, 1.8 * s), w, bev=0.04 * s)  # on its plinth, not beside it
    box(p, "plinth", (0, 0, 0.1 * s), (4.1 * s, 2.1 * s, 0.2 * s), w, bev=0.03 * s)
    box(p, "velvet", (0, 0, 2.03 * s), (3.76 * s, 1.76 * s, 0.06 * s), upholstery("#7E1A28"), bev=0.01 * s)
    box(p, "glass", (0, 0, 2.74 * s), (3.8 * s, 1.8 * s, 1.4 * s), glass(), bev=0.0)  # one closed case of glass, its foot in the velvet
    g = brass()
    for k, (x, y) in enumerate(((-1.9, -0.9), (1.9, -0.9), (-1.9, 0.9), (1.9, 0.9))):
        box(p, f"edge{k}", (x * s, y * s, 2.74 * s), (0.05 * s, 0.05 * s, 1.34 * s), g, bev=0.01 * s)
    turn(p, "vase", [(0.0, 0.0), (0.15 * s, 0.0), (0.28 * s, 0.25 * s), (0.22 * s, 0.55 * s), (0.1 * s, 0.7 * s), (0.16 * s, 0.82 * s), (0.0, 0.83 * s)],
         (-1.1 * s, 0, 2.06 * s), g, seg=18)
    _torus(p, "crown", 0.32 * s, 0.06 * s, (0.3 * s, 0, 2.15 * s), g, seg=24, ring=6)
    for k in range(5):
        a = k * math.tau / 5
        turn(p, f"point{k}", [(0.0, 0.0), (0.06 * s, 0.0), (0.0, 0.25 * s)], (0.3 * s + math.cos(a) * 0.32 * s, math.sin(a) * 0.32 * s, 2.18 * s), g, seg=6)
    box(p, "tablet", (1.3 * s, 0.1 * s, 2.25 * s), (0.6 * s, 0.1 * s, 0.4 * s), stone("#8A8478"), bev=0.02 * s, rot=(-0.3, 0, 0))
    return p.done((4.2 * s, 2.2 * s))


def globe(p, s, c, m, rnd, era=None, **_):
    """A globe: a turned wooden stand, a brass meridian ring, the earth tilted on its axis (sea and land)."""
    w = wood("#6E4A2E", dark=True)
    turn(p, "foot", [(0.0, 0.0), (0.6 * s, 0.0), (0.6 * s, 0.08 * s), (0.4 * s, 0.2 * s), (0.12 * s, 0.3 * s), (0.0, 0.3 * s)], (0, 0, 0), w, seg=20)
    turn(p, "stem", [(0.0, 0.0), (0.1 * s, 0.0), (0.16 * s, 0.5 * s), (0.08 * s, 1.0 * s), (0.08 * s, 1.75 * s), (0.0, 1.76 * s)], (0, 0, 0.28 * s), w, seg=14)
    tilt = (0, math.radians(23.0), 0)
    _torus(p, "meridian", 0.92 * s, 0.035 * s, (0, 0, 3.0 * s), brass(), rot=(math.pi / 2, math.radians(23.0), 0), seg=40, ring=6)
    earth = turn(p, "earth", [(math.sin(math.pi * k / 16) * 0.82 * s, -math.cos(math.pi * k / 16) * 0.82 * s) for k in range(17)], (0, 0, 3.0 * s), _earth_mat(), seg=32,
                 rot=tilt)
    _ = earth
    rod(p, "axis", (math.sin(0.4) * -0.95 * s, 0, 3.0 * s - math.cos(0.4) * 0.95 * s), (math.sin(0.4) * 0.95 * s, 0, 3.0 * s + math.cos(0.4) * 0.95 * s),
        0.03 * s, brass(), seg=6)
    return p.done((1.4 * s, 1.4 * s))


def _earth_mat():
    m = bpy.data.materials.get("fit_earth")
    if m:
        return m
    m = bpy.data.materials.new("fit_earth")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.35
    b.inputs["Coat Weight"].default_value = 0.5
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 1.6
    nz.inputs["Detail"].default_value = 8.0
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "CONSTANT"
    ramp.color_ramp.elements[0].color = arch._rgb("#2E5E8E")
    ramp.color_ramp.elements[1].position = 0.56
    ramp.color_ramp.elements[1].color = arch._rgb("#B8A870")
    e = ramp.color_ramp.elements.new(0.62)
    e.color = arch._rgb("#7A9A5A")
    nt.links.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    return m


# ----------------------------------------------------------------------------- schools, offices, hospitals, shops

def school_desk(p, s, c, m, rnd, era=None, **_):
    """A school desk with its chair joined on: a wooden top and seat on a bent steel frame."""
    w = wood(c or "#C9A27A")
    met = steel("#5A6A7A") if era not in OLD + PERIOD else iron("#2A2A2C")
    box(p, "top", (0, -1.3 * s, 2.67 * s), (2.6 * s, 1.8 * s, 0.12 * s), w, bev=0.03 * s)
    box(p, "tray", (0, -1.4 * s, 2.25 * s), (2.3 * s, 1.4 * s, 0.06 * s), met, bev=0.01 * s)
    for sd in (-1, 1):
        nm = "l" if sd < 0 else "r"
        path(p, f"frame{nm}", [(sd * 1.1 * s, -2.0 * s, 0.0), (sd * 1.1 * s, -2.0 * s, 2.6 * s), (sd * 1.1 * s, -0.6 * s, 2.6 * s), (sd * 1.1 * s, -0.6 * s, 0.0)],
             0.06 * s, met, seg=8)
        path(p, f"chair{nm}", [(sd * 0.8 * s, 1.35 * s, 0.0), (sd * 0.8 * s, 1.3 * s, 1.8 * s), (sd * 0.8 * s, -0.12 * s, 1.8 * s), (sd * 0.8 * s, -0.12 * s, 0.0)],
             0.055 * s, met, seg=8)
        rod(p, f"rest{nm}", (sd * 0.8 * s, 1.3 * s, 1.7 * s), (sd * 0.8 * s, 1.39 * s, 3.1 * s), 0.05 * s, met, seg=8)
    rod(p, "join", (0, -0.6 * s, 0.25 * s), (0, -0.12 * s, 0.25 * s), 0.05 * s, met, seg=8)
    rod(p, "foot", (-1.1 * s, -1.3 * s, 0.25 * s), (1.1 * s, -1.3 * s, 0.25 * s), 0.05 * s, met, seg=8)
    box(p, "seat", (0, 0.6 * s, 1.86 * s), (1.9 * s, 1.6 * s, 0.12 * s), w, bev=0.03 * s)
    # the pupil faces the desk (turned: -Y): the backrest is at the far end of the seat, away from the desk
    box(p, "back", (0, 1.37 * s, 2.75 * s), (1.9 * s, 0.1 * s, 0.9 * s), w, bev=0.03 * s, rot=(-0.1, 0, 0))
    return p.done((2.8 * s, 4.4 * s), seat=(0, 0.2 * s, 1.93 * s, math.pi))


def lockers(p, s, c, m, rnd, era=None, **_):
    """A row of four steel lockers: doors with louvres, handles and number plates, on a plinth."""
    col = c or "#3E6EA8"
    import kit
    body = paint(kit.shade(col, 0.85))
    box(p, "body", (0, -0.05 * s, 3.2 * s), (6.0 * s, 1.5 * s, 6.0 * s), body, bev=0.02 * s)
    box(p, "plinth", (0, -0.1 * s, 0.1 * s), (5.9 * s, 1.4 * s, 0.2 * s), paint("#2A2A2E"), bev=0.01 * s)
    vents = Blocks()
    for i in range(4):
        x = (-2.25 + i * 1.5) * s
        box(p, f"door{i}", (x, 0.735 * s, 3.2 * s), (1.42 * s, 0.07 * s, 5.9 * s), paint(col), bev=0.02 * s)
        for j in range(5):
            vents.box((x, 0.78 * s, (5.3 + j * 0.16) * s), (0.8 * s, 0.03 * s, 0.07 * s), "#1E2430", turn_x=0.4)
            vents.box((x, 0.78 * s, (0.7 + j * 0.16) * s), (0.8 * s, 0.03 * s, 0.07 * s), "#1E2430", turn_x=0.4)
        box(p, f"handle{i}", (x + 0.48 * s, 0.8 * s, 3.2 * s), (0.08 * s, 0.07 * s, 0.45 * s), steel(), bev=0.02 * s)
        box(p, f"plate{i}", (x, 0.79 * s, 4.6 * s), (0.36 * s, 0.03 * s, 0.2 * s), steel("#C8CCD0"), bev=0.01 * s)
    vents.part(p, "vents", F._attr_mat("vents", 0.6))
    return p.done((6.2 * s, 1.8 * s))


def office_chair(p, s, c, m, rnd, era=None, **_):
    """An office chair: five legs on casters, a gas lift, a padded seat and a curved back, armrests."""
    f = upholstery(c or "#2A2A2E")
    met = plastic("#1E1E22")
    for k in range(5):
        a = k * math.tau / 5 + 0.3
        d = Vector((math.cos(a), math.sin(a), 0.0))
        path(p, f"leg{k}", [Vector((0, 0, 0.42 * s)) + d * 0.1 * s, Vector((0, 0, 0.32 * s)) + d * 0.85 * s], [0.09 * s, 0.06 * s], met, seg=8)
        turn(p, f"caster{k}", [(0.0, 0.0), (0.11 * s, 0.0), (0.13 * s, 0.11 * s), (0.11 * s, 0.22 * s), (0.0, 0.22 * s)],
             tuple(Vector((0, 0, 0.0)) + d * 0.88 * s), met, seg=10)
    rod(p, "lift", (0, 0, 0.4 * s), (0, 0, 1.55 * s), 0.1 * s, chrome(), seg=12)
    box(p, "pan", (0, 0, 1.6 * s), (1.2 * s, 1.2 * s, 0.1 * s), met, bev=0.03 * s)
    box(p, "seat", (0, 0.05 * s, 1.84 * s), (1.9 * s, 1.85 * s, 0.38 * s), f, bev=0.15 * s, soft=True)
    path(p, "spine", [(0, -0.6 * s, 1.7 * s), (0, -1.0 * s, 1.85 * s), (0, -1.0 * s, 2.5 * s)], 0.07 * s, met, seg=8)
    box(p, "back", (0, -0.98 * s, 3.15 * s), (1.75 * s, 0.32 * s, 2.0 * s), f, bev=0.14 * s, soft=True, rot=(0.12, 0, 0))
    for sd in (-1, 1):
        nm = "l" if sd < 0 else "r"
        path(p, f"armpost{nm}", [(sd * 0.85 * s, -0.4 * s, 1.75 * s), (sd * 1.0 * s, -0.4 * s, 1.9 * s), (sd * 1.0 * s, -0.3 * s, 2.55 * s)], 0.05 * s, met, seg=8)
        box(p, f"armpad{nm}", (sd * 1.0 * s, -0.1 * s, 2.62 * s), (0.25 * s, 0.9 * s, 0.12 * s), met, bev=0.05 * s)
    return p.done((2.0 * s, 2.0 * s), seat=(0, 0.97 * s, 2.03 * s))


def computer_desk(p, s, c, m, rnd, era=None, **_):
    """A computer desk: a top on panel legs, a thin-bezel monitor on its foot, a keyboard of keys, a mouse, the
    computer under the desk."""
    w = F._main(m, c) if m else paint(c or "#E8E2D6")
    box(p, "top", (0, 0, 2.81 * s), (5.0 * s, 2.4 * s, 0.12 * s), w, bev=0.03 * s)
    for sd in (-1, 1):
        box(p, f"side{'l' if sd < 0 else 'r'}", (sd * 2.35 * s, 0, 1.375 * s), (0.12 * s, 2.2 * s, 2.75 * s), w, bev=0.02 * s)
    box(p, "modesty", (0, -1.0 * s, 1.9 * s), (4.6 * s, 0.06 * s, 1.5 * s), w, bev=0.01 * s)
    dark = plastic("#1A1A1E")
    box(p, "monitor", (0, -0.55 * s, 3.95 * s), (2.6 * s, 0.1 * s, 1.55 * s), dark, bev=0.03 * s)
    box(p, "display", (0, -0.475 * s, 3.97 * s), (2.48 * s, 0.01 * s, 1.4 * s), glow("#5A9AE8", 2.0), bev=0.0)
    box(p, "neck", (0, -0.65 * s, 3.1 * s), (0.2 * s, 0.1 * s, 0.6 * s), dark, bev=0.02 * s)
    box(p, "base", (0, -0.6 * s, 2.89 * s), (0.8 * s, 0.6 * s, 0.04 * s), dark, bev=0.01 * s)
    box(p, "keyboard", (0, 0.45 * s, 2.9 * s), (1.8 * s, 0.6 * s, 0.06 * s), dark, bev=0.01 * s)
    keys = Blocks()
    for r in range(4):
        for k in range(14):
            keys.box(((-0.8 + k * 0.123) * s, (0.25 + r * 0.13) * s, 2.945 * s), (0.1 * s, 0.1 * s, 0.03 * s), "#3A3A40")
    keys.part(p, "keys", F._attr_mat("keys", 0.5))
    turn(p, "mouse", [(0.0, 0.0), (0.12 * s, 0.0), (0.12 * s, 0.04 * s), (0.08 * s, 0.09 * s), (0.0, 0.1 * s)], (1.25 * s, 0.5 * s, 2.87 * s), dark, seg=12)
    box(p, "tower", (1.6 * s, 0.0, 1.0 * s), (0.8 * s, 1.8 * s, 1.9 * s), dark, bev=0.04 * s)
    box(p, "power", (1.6 * s, 0.925 * s, 1.7 * s), (0.08 * s, 0.01 * s, 0.08 * s), glow("#6CA8FF", 3.0), bev=0.0)
    p.light((0, 0.8 * s, 3.9 * s), 50.0 * s * s, "#8AB8F8", 0.6)
    return p.done((5.2 * s, 2.6 * s))


def hospital_bed(p, s, c, m, rnd, era=None, **_):
    """A hospital bed: a steel frame on casters, plastic head and foot boards, side rails, a mattress made up."""
    met = steel("#C9CDD2")
    box(p, "frame", (0, 0, 2.0 * s), (3.5 * s, 7.0 * s, 0.3 * s), met, bev=0.04 * s)
    for i, (x, y) in enumerate(((-1.6, -3.2), (1.6, -3.2), (-1.6, 3.2), (1.6, 3.2))):
        rod(p, f"leg{i}", (x * s, y * s, 0.3 * s), (x * s, y * s, 1.9 * s), 0.08 * s, met, seg=10)
        turn(p, f"caster{i}", [(0.0, 0.0), (0.14 * s, 0.0), (0.16 * s, 0.15 * s), (0.14 * s, 0.3 * s), (0.0, 0.3 * s)], (x * s, y * s, 0), plastic("#2A2A2E"), seg=10)
    board = plastic(c or "#D8DEE4")
    box(p, "head", (0, -3.45 * s, 2.9 * s), (3.6 * s, 0.14 * s, 2.0 * s), board, bev=0.08 * s)
    box(p, "foot", (0, 3.45 * s, 2.5 * s), (3.6 * s, 0.14 * s, 1.2 * s), board, bev=0.08 * s)
    for sd in (-1, 1):
        nm = "l" if sd < 0 else "r"
        for k, z in enumerate((2.75, 3.15)):
            rod(p, f"rail{nm}{k}", (sd * 1.85 * s, -2.6 * s, z * s), (sd * 1.85 * s, 0.4 * s, z * s), 0.04 * s, met, seg=8)
        for k, y in enumerate((-2.4, -1.0, 0.2)):
            rod(p, f"rpost{nm}{k}", (sd * 1.85 * s, y * s, 2.2 * s), (sd * 1.85 * s, y * s, 3.17 * s), 0.035 * s, met, seg=8)
    box(p, "mattress", (0, 0, 2.47 * s), (3.3 * s, 6.6 * s, 0.6 * s), linen(), bev=0.14 * s, soft=True)
    box(p, "blanket", (0, 1.2 * s, 2.5 * s), (3.42 * s, 4.1 * s, 0.7 * s), upholstery(c or "#8AB8D8"), bev=0.14 * s, soft=True)
    box(p, "pillow", (0, -2.6 * s, 2.92 * s), (2.0 * s, 1.0 * s, 0.4 * s), linen("#FAF7F0"), bev=0.17 * s, soft=True, rot=(-0.2, 0, 0))
    return p.done((3.8 * s, 7.2 * s))


def cash_register(p, s, c, m, rnd, era=None, **_):
    """A shop counter with its till: an ornate brass register with rows of keys in an old shop, a card terminal and a
    screen in a modern one."""
    w = F._main(m, c or "#B98F5E") if m or era in OLD + PERIOD else paint(c or "#E6E0D4")
    box(p, "counter", (0, 0, 1.35 * s), (3.4 * s, 2.0 * s, 2.7 * s), w, bev=0.02 * s)
    box(p, "worktop", (0, 0.03 * s, 2.76 * s), (3.5 * s, 2.1 * s, 0.12 * s), wood("#5A3A24", dark=True) if era in OLD + PERIOD else F.marble("#D8D4CC"),
        bev=0.03 * s)
    if era in OLD + PERIOD:
        g = brass("#C8A050")
        box(p, "till", (0, -0.1 * s, 3.25 * s), (1.4 * s, 1.1 * s, 0.86 * s), g, bev=0.06 * s)
        box(p, "drawer", (0, 0.47 * s, 3.0 * s), (1.3 * s, 0.06 * s, 0.3 * s), wood(dark=True), bev=0.02 * s)
        box(p, "sign", (0, -0.3 * s, 3.9 * s), (1.1 * s, 0.1 * s, 0.45 * s), g, bev=0.04 * s)
        keys = Blocks()
        for r in range(3):
            for k in range(6):
                keys.cyl(((-0.5 + k * 0.2) * s, (0.25 - r * 0.18) * s, (3.7 - r * 0.06) * s), 0.06 * s, 0.06 * s, "#F2EEE4")
        keys.part(p, "keys", F._attr_mat("tillkeys", 0.3))
    else:
        dark = plastic("#1E1E22")
        box(p, "screen", (0, -0.4 * s, 3.4 * s), (1.2 * s, 0.1 * s, 0.8 * s), dark, bev=0.03 * s, rot=(-0.25, 0, 0))
        box(p, "display", (0, -0.34 * s, 3.42 * s), (1.1 * s, 0.01 * s, 0.7 * s), glow("#6CA8E8", 2.0), bev=0.0, rot=(-0.25, 0, 0))
        box(p, "drawer", (0, 0.1 * s, 2.98 * s), (1.4 * s, 1.1 * s, 0.32 * s), dark, bev=0.03 * s)
        box(p, "terminal", (1.0 * s, 0.5 * s, 2.92 * s), (0.4 * s, 0.6 * s, 0.2 * s), dark, bev=0.04 * s)
    return p.done((3.5 * s, 2.1 * s))


def lab_table(p, s, c, m, rnd, era=None, **_):
    """A lab bench: a black top over white cupboards with steel handles, flasks and beakers of glowing liquids."""
    box(p, "top", (0, 0, 2.81 * s), (5.6 * s, 2.4 * s, 0.12 * s), F._shader("epoxy", c or "#1E1E22", 0.25, coat=0.6), bev=0.02 * s)
    body = paint("#E8ECEF")
    box(p, "body", (0, 0, 1.4 * s), (5.2 * s, 2.0 * s, 2.7 * s), body, bev=0.02 * s)
    for k in range(3):
        x = (-1.7 + k * 1.7) * s
        box(p, f"door{k}", (x, 1.035 * s, 1.45 * s), (1.62 * s, 0.07 * s, 2.3 * s), body, bev=0.02 * s)
        box(p, f"handle{k}", (x + 0.6 * s, 1.1 * s, 2.2 * s), (0.06 * s, 0.07 * s, 0.4 * s), steel(), bev=0.02 * s)
    cols = ["#6CE85A", "#5AA8F0", "#F25C8C", "#F2C230"]
    gl = F._shader("labglass", "#E8F4FA", 0.03, coat=0.6)
    for i in range(4):
        x = (-2.0 + i * 1.3) * s
        if i % 2 == 0:  # a flask
            turn(p, f"flask{i}", [(0.0, 0.0), (0.3 * s, 0.0), (0.32 * s, 0.1 * s), (0.08 * s, 0.6 * s), (0.08 * s, 0.85 * s), (0.1 * s, 0.88 * s), (0.0, 0.88 * s)],
                 (x, -0.3 * s, 2.87 * s), gl, seg=16)
            turn(p, f"liquid{i}", [(0.0, 0.0), (0.27 * s, 0.0), (0.27 * s, 0.05 * s), (0.17 * s, 0.25 * s), (0.0, 0.25 * s)], (x, -0.3 * s, 2.89 * s),
                 glow(cols[i], 2.5), seg=16)
        else:  # a beaker
            turn(p, f"flask{i}", [(0.0, 0.0), (0.2 * s, 0.0), (0.2 * s, 0.55 * s), (0.0, 0.55 * s)], (x, -0.3 * s, 2.87 * s), gl, seg=16, cap=True)
            turn(p, f"liquid{i}", [(0.0, 0.0), (0.18 * s, 0.0), (0.18 * s, 0.3 * s), (0.0, 0.3 * s)], (x, -0.3 * s, 2.89 * s), glow(cols[i], 2.5), seg=16)
    p.light((0, 1.0 * s, 3.6 * s), 80.0 * s * s, "#8AF0B0", 0.8)
    return p.done((5.8 * s, 2.6 * s))


# ----------------------------------------------------------------------------- living rooms and bedrooms

def tv(p, s, c, m, rnd, era=None, **_):
    """A television on a low cabinet: a wooden set with a rounded screen in a 1940s room; a thin flat screen on its
    foot in a modern one."""
    w = wood(dark=True) if era in OLD + PERIOD else paint("#2A2A2E")
    box(p, "stand", (0, 0, 0.92 * s), (4.6 * s, 1.6 * s, 1.7 * s), w, bev=0.03 * s)
    box(p, "standplinth", (0, -0.03 * s, 0.04 * s), (4.4 * s, 1.5 * s, 0.08 * s), w, bev=0.01 * s)
    for k, x in enumerate((-1.15, 1.15)):
        box(p, f"standdoor{k}", (x * s, 0.82 * s, 0.95 * s), (2.2 * s, 0.05 * s, 1.5 * s), w, bev=0.02 * s)
    col = c or "#4A8AE0"
    if era in OLD + PERIOD:
        box(p, "set", (0, -0.1 * s, 3.05 * s), (3.0 * s, 1.4 * s, 2.3 * s), wood("#6E4A2E"), bev=0.12 * s)
        box(p, "screen", (-0.4 * s, 0.6 * s, 3.1 * s), (1.8 * s, 0.04 * s, 1.5 * s), glow("#8A9A94", 0.9), bev=0.18 * s)  # a grey-green glow, not a white card
        for k in range(2):
            turn(p, f"dial{k}", [(0.0, 0.0), (0.12 * s, 0.0), (0.11 * s, 0.08 * s), (0.0, 0.09 * s)], (1.05 * s, 0.6 * s, (3.4 - k * 0.5) * s), brass(), seg=12,
                 rot=(-math.pi / 2, 0, 0))
        p.light((0, 1.4 * s, 3.1 * s), 50.0 * s * s, "#D8E0D8", 1.0)
        return p.done((4.8 * s, 1.8 * s))
    dark = plastic("#121214")
    box(p, "foot", (0, -0.1 * s, 1.82 * s), (1.4 * s, 0.7 * s, 0.06 * s), dark, bev=0.02 * s)
    box(p, "neck", (0, -0.15 * s, 2.1 * s), (0.3 * s, 0.12 * s, 0.6 * s), dark, bev=0.02 * s)
    box(p, "panel", (0, -0.1 * s, 3.3 * s), (4.3 * s, 0.12 * s, 2.5 * s), dark, bev=0.03 * s)
    box(p, "screen", (0, -0.015 * s, 3.32 * s), (4.15 * s, 0.01 * s, 2.35 * s), glow(col, 2.2), bev=0.0)
    p.light((0, 1.4 * s, 3.2 * s), 90.0 * s * s, c or "#7AA8F0", 1.0)
    return p.done((4.8 * s, 1.8 * s))


def nightstand(p, s, c, m, rnd, era=None, **_):
    """A bedside table: a drawer over an open shelf, a book on it, a small lamp under a fabric shade, lit."""
    w = F._main(m, c)
    box(p, "top", (0, 0.02 * s, 1.95 * s), (1.8 * s, 1.6 * s, 0.1 * s), w, bev=0.03 * s)
    for sd in (-1, 1):
        box(p, f"side{'l' if sd < 0 else 'r'}", (sd * 0.82 * s, 0, 0.95 * s), (0.12 * s, 1.5 * s, 1.9 * s), w, bev=0.015 * s)
    box(p, "back", (0, -0.7 * s, 0.95 * s), (1.52 * s, 0.06 * s, 1.9 * s), w, bev=0.0)
    box(p, "shelf", (0, 0, 0.5 * s), (1.52 * s, 1.4 * s, 0.08 * s), w, bev=0.01 * s)
    box(p, "drawer", (0, 0.72 * s, 1.55 * s), (1.5 * s, 0.07 * s, 0.6 * s), w, bev=0.02 * s)
    F._knob(p, "knob", (0, 0.76 * s, 1.55 * s), 0.06 * s, brass())
    box(p, "book", (0.1 * s, 0.1 * s, 0.6 * s), (1.0 * s, 0.75 * s, 0.13 * s), F.leather("#2E3E5A"), bev=0.02 * s)
    turn(p, "lampbase", [(0.0, 0.0), (0.26 * s, 0.0), (0.28 * s, 0.05 * s), (0.2 * s, 0.25 * s), (0.24 * s, 0.45 * s), (0.08 * s, 0.6 * s), (0.04 * s, 0.85 * s),
                         (0.0, 0.85 * s)], (-0.3 * s, -0.2 * s, 2.0 * s), F._shader("glaze", "#E8DCC0", 0.25), seg=18)
    turn(p, "shade", [(0.5 * s, 0.0), (0.32 * s, 0.55 * s)], (-0.3 * s, -0.2 * s, 2.72 * s), glow("#F2E2C0", 1.2), seg=24, cap=False)
    p.light((-0.3 * s, -0.2 * s, 2.95 * s), 60.0 * s * s, "#FFD9A0", 0.3)
    return p.done((1.9 * s, 1.7 * s))


def piano(p, s, c, m, rnd, era=None, **_):
    """An upright piano in black lacquer (or wood): the case, a keyboard of white and black keys under its lip, the
    music desk, legs to the floor, brass pedals."""
    w = lacquer(c) if not m else F._main(m, c)
    box(p, "case", (0, -0.45 * s, 2.35 * s), (5.6 * s, 1.5 * s, 3.9 * s), w, bev=0.04 * s)
    box(p, "lid", (0, -0.4 * s, 4.34 * s), (5.7 * s, 1.65 * s, 0.1 * s), w, bev=0.03 * s)
    box(p, "keybed", (0, 0.75 * s, 2.45 * s), (5.4 * s, 0.9 * s, 0.25 * s), w, bev=0.02 * s)
    for sd in (-1, 1):
        box(p, f"cheek{'l' if sd < 0 else 'r'}", (sd * 2.65 * s, 0.75 * s, 2.75 * s), (0.3 * s, 0.9 * s, 0.4 * s), w, bev=0.04 * s)
        rod(p, f"leg{'l' if sd < 0 else 'r'}", (sd * 2.6 * s, 1.0 * s, 0.0), (sd * 2.6 * s, 1.0 * s, 2.33 * s), 0.12 * s, w, seg=12)
    keys = Blocks()
    n = 36
    kw = 4.9 / n
    for k in range(n):
        keys.box(((-2.45 + (k + 0.5) * kw) * s, 0.8 * s, 2.62 * s), ((kw - 0.02) * s, 0.75 * s, 0.08 * s), "#F6F4EE")
    for k in range(n - 1):
        if k % 7 in (2, 6):
            continue
        keys.box(((-2.45 + (k + 1) * kw) * s, 0.65 * s, 2.7 * s), (kw * 0.55 * s, 0.45 * s, 0.1 * s), "#141416")
    keys.part(p, "keys", F._attr_mat("pianokeys", 0.25))
    box(p, "fall", (0, 0.36 * s, 2.95 * s), (5.0 * s, 0.12 * s, 0.4 * s), w, bev=0.03 * s, rot=(-0.3, 0, 0))
    box(p, "desk", (0, 0.42 * s, 3.55 * s), (3.0 * s, 0.08 * s, 0.7 * s), w, bev=0.02 * s, rot=(-0.15, 0, 0))
    for k, x in enumerate((-0.3, 0.0, 0.3)):
        box(p, f"pedal{k}", (x * s, 0.45 * s, 0.25 * s), (0.12 * s, 0.5 * s, 0.06 * s), brass(), bev=0.02 * s)
    return p.done((5.8 * s, 2.8 * s))


def seat_row(p, s, c, m, rnd, era=None, **_):
    """A row of four waiting-room seats: moulded shells on a steel beam and two legs."""
    shell = plastic(c or "#2F5D9E")
    met = steel("#8A9096")
    box(p, "beam", (0, -0.2 * s, 1.0 * s), (7.6 * s, 0.3 * s, 0.24 * s), met, bev=0.04 * s)
    for sd in (-1, 1):
        path(p, f"leg{'l' if sd < 0 else 'r'}", [(sd * 3.2 * s, -0.8 * s, 0.0), (sd * 3.2 * s, -0.2 * s, 1.0 * s), (sd * 3.2 * s, 0.4 * s, 0.0)], 0.07 * s, met, seg=8)
    for i in range(4):
        x = (-2.85 + i * 1.9) * s
        box(p, f"seat{i}", (x, 0.1 * s, 1.86 * s), (1.7 * s, 1.7 * s, 0.22 * s), shell, bev=0.09 * s, soft=True)
        box(p, f"back{i}", (x, -0.85 * s, 2.95 * s), (1.7 * s, 0.2 * s, 1.9 * s), shell, bev=0.09 * s, soft=True, rot=(0.12, 0, 0))
        rod(p, f"post{i}", (x, -0.2 * s, 1.1 * s), (x, -0.1 * s, 1.75 * s), 0.07 * s, met, seg=8)
    return p.done((7.8 * s, 2.0 * s), seat=(-0.95 * s, 0.97 * s, 1.98 * s))


MAKERS = {"banner": banner, "curtain": curtain, "mirror": mirror, "column": column, "statue": statue, "chalkboard": chalkboard,
          "kitchen-cabinets": kitchen_cabinets, "screen": screen, "torch": torch, "elevator-doors": elevator_doors, "button-panel": button_panel,
          "fridge": fridge, "stove": stove, "sink": sink, "toilet": toilet, "bathtub": bathtub, "microwave": microwave, "water-cooler": water_cooler,
          "vending-machine": vending_machine, "pew": pew, "altar": altar, "podium": podium, "open-book": open_book, "candelabra": candelabra, "lantern": lantern,
          "stairs": stairs, "coffin": coffin, "display-case": display_case, "globe": globe, "school-desk": school_desk, "lockers": lockers,
          "office-chair": office_chair, "computer-desk": computer_desk, "hospital-bed": hospital_bed, "cash-register": cash_register,
          "lab-table": lab_table, "tv": tv, "nightstand": nightstand, "piano": piano, "seat-row": seat_row}


def register_kit():
    import kit
    kit.MAKERS.update(MAKERS)
    kit.REAL_PROPS = True
    kit.ERA_AWARE = getattr(kit, "ERA_AWARE", set()) | set(MAKERS)
