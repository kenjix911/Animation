"""Room furniture made real (owner, 2026-12-03: "start on the realistic rooms"; the rooms were still the old blocky
kit). Same kinds, footprints, heights and seats as the kit's (kit.py), so plans, placing, sitting and holding work
unchanged; built the way the real things are instead:
- tables and chairs of photographed wood, with aprons, stretchers and turned legs (square tapered ones in a modern
  room), a chair's back of spindles, a splat or a panel by its era
- sofas and armchairs of soft cushions on a frame and feet (leather club chairs in a Victorian to 1940s room)
- a bed made up: rails and posts, a mattress, a duvet over it with the sheet turned down, pillows
- cupboards, wardrobes, dressers and desks of carcass, plinth, top and panelled doors or drawers with brass handles
- shelves of books, each its own size and colour, some leaning, some lying in a pile; a shop's shelves of goods
- a fireplace with a mantel, a sooty brick fireback, an iron grate, logs and a fire; candles, lamps and a chandelier
  that light the room; a painted picture in a gilt frame; a clock with its hours; a rug with its border and fringe

Every maker takes the kit's arguments (p: kit.Parts, s: size, c: colour, m: material name, rnd; era when the builder
gives it) and builds in the kit's units (an avatar is 5 units), centred on the origin, standing on z = 0, its front
toward +y. Wall things stand on the wall at y = 0. Registered by register_kit() when the room photos are installed."""

import math

import bmesh
import bpy
from mathutils import Matrix, Vector

import arch
from arch import M


def mat(kind, color):
    """A photographed material without the street's grime (indoors; and a part's own origin isn't the ground)."""
    return arch.mat(kind, color, clean=True)

from street_props import centre

OLD = ("ancient", "medieval", "early-modern")  # hand-made: turned, pegged, carved
PERIOD = ("industrial", "war-era")  # Victorian to the 1940s: panelled, brass, leather
HEAD_ROOM = 9.4  # kit.HEAD_ROOM: nothing hangs lower over the stage


# ----------------------------------------------------------------------------- materials

def _shader(key, color, rough, metallic=0.0, sheen=0.0, bump=0.0, scale=120.0, coat=0.0, sss=0.0):
    name = f"furn_{key}_{color.lstrip('#')}"
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = arch._rgb(color)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    if sheen:
        b.inputs["Sheen Weight"].default_value = sheen
    if coat:
        b.inputs["Coat Weight"].default_value = coat
    if sss:
        b.inputs["Subsurface Weight"].default_value = sss
        b.inputs["Subsurface Radius"].default_value = (0.3, 0.2, 0.1)
    if bump:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = scale
        nz.inputs["Detail"].default_value = 6.0
        nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
        bn = nt.nodes.new("ShaderNodeBump")
        bn.inputs["Strength"].default_value = bump
        nt.links.new(nz.outputs["Fac"], bn.inputs["Height"])
        nt.links.new(bn.outputs["Normal"], b.inputs["Normal"])
    return m


def wood(c=None, dark=False):
    return mat("finewood" if dark else "furniture", c or ("#3E2818" if dark else "#7A4A2C"))


def brass(c=None):
    return _shader("brass", c or "#B8893A", 0.32, metallic=1.0, bump=0.05, scale=40.0)


def iron(c=None):
    return _shader("iron", c or "#2A2826", 0.55, metallic=0.85, bump=0.15, scale=60.0)


def paint(c):
    return _shader("paint", c, 0.38, bump=0.01, scale=30.0)


def upholstery(c):
    return _shader("cloth", c, 0.9, sheen=0.6, bump=0.25, scale=400.0)


def linen(c="#F2EEE4"):
    return _shader("linen", c, 0.92, sheen=0.4, bump=0.2, scale=300.0)


def wax(c="#F3EBD6"):
    return _shader("wax", c, 0.45, sss=0.4)


def leather(c=None):
    return mat("leather", c or "#5E3420")


def marble(c=None):
    """Polished stone with dark veins wandering through it."""
    c = c or "#E8E4DC"
    name = f"furn_marble_{c.lstrip('#')}"
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.14
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 1.4
    nz.inputs["Detail"].default_value = 9.0
    nz.inputs["Distortion"].default_value = 1.5
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    vein = arch._math(nt, "ABSOLUTE", arch._math(nt, "SUBTRACT", nz.outputs["Fac"], 0.5))
    ramp = nt.nodes.new("ShaderNodeValToRGB")  # fine grey veins, not bold blotches
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.0, 0.018
    ramp.color_ramp.elements[0].color = tuple(v * 0.68 for v in arch._rgb(c)[:3]) + (1,)
    ramp.color_ramp.elements[1].color = arch._rgb(c)
    nt.links.new(vein, ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    return m


def glow(c, strength=12.0):
    import kit
    return kit.glow(c, strength)


def _attr_mat(key, rough=0.6, sheen=0.0):
    """One material for many small things in one mesh, each coloured by its own corners (the "Col" attribute)."""
    name = f"furn_{key}"
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = rough
    if sheen:
        b.inputs["Sheen Weight"].default_value = sheen
    at = nt.nodes.new("ShaderNodeAttribute")
    at.attribute_name = "Col"
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 30.0
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.8, 0.8, 0.8, 1)
    ramp.color_ramp.elements[1].color = (1.05, 1.05, 1.05, 1)
    nt.links.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    mx = nt.nodes.new("ShaderNodeMix")
    mx.data_type = "RGBA"
    mx.blend_type = "MULTIPLY"
    mx.inputs["Factor"].default_value = 1.0
    nt.links.new(at.outputs["Color"], mx.inputs["A"])
    nt.links.new(ramp.outputs["Color"], mx.inputs["B"])
    nt.links.new(mx.outputs["Result"], b.inputs["Base Color"])
    return m


def _main(m, c, default="wood"):
    """The plan's material name as a real one."""
    m = (m or default).lower()
    if m == "dark-wood":
        return wood(c, dark=True)
    if m in ("gold", "brass"):
        return brass(c or "#C9A227")
    if m in ("metal", "iron", "steel"):
        return iron(c) if not c else paint(c)
    if m == "stone":
        return mat("stone", c or "#A8A094")
    if m == "marble":
        return marble(c)
    if m in ("fabric", "carpet", "velvet", "cloth"):
        return upholstery(c or "#6A4A5A")
    if m == "leather":
        return leather(c)
    if m in ("plastic", "paint", "painted"):
        return paint(c or "#D8D8D8")
    return wood(c)


# ----------------------------------------------------------------------------- shapes (kit units)

def _obj(p, name, bm, material, loc=(0, 0, 0), rot=None):
    """A part from a bmesh, its faces' smoothing as built (flat unless marked)."""
    me = bpy.data.meshes.new(f"{p.name}_{name}")
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material)
    ob = bpy.data.objects.new(f"{p.name}_{name}", me)
    ob.location = loc
    if rot:
        ob.rotation_euler = rot
    p.col.objects.link(ob)
    p.parts.append(centre(ob))
    return ob


def _smooth(bm, deg=40.0):
    """Smooth shading, with a crease wherever two faces meet more sharply than `deg`."""
    lim = math.radians(deg)
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > lim:
            e.smooth = False


def _cube(bm, c, s, bev=0.0, seg=2):
    r = bmesh.ops.create_cube(bm, size=1.0)
    vs = r["verts"]
    for v in vs:
        v.co = Vector((c[0] + v.co.x * s[0], c[1] + v.co.y * s[1], c[2] + v.co.z * s[2]))
    if bev > 0:
        es = list({e for v in vs for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=es, offset=min(bev, min(s) * 0.4), segments=seg, affect="EDGES", profile=0.5, clamp_overlap=True)


def box(p, name, c, s, material, bev=0.03, rot=None, seg=2, soft=False):
    """A box (centre c, size s) with eased edges; soft: a cushion's rounded, smooth-shaded edges."""
    bm = bmesh.new()
    _cube(bm, (0, 0, 0), s, bev, 4 if soft else seg)
    if soft:
        for f in bm.faces:
            f.smooth = True
    return _obj(p, name, bm, material, loc=c, rot=rot)


def turn(p, name, prof, at, material, seg=20, rot=None, cap=True, square=False):
    """A turned part: prof = [(radius, z)] from the bottom up, spun round its own z at `at`. square: four sides
    (a tapered square leg)."""
    bm = bmesh.new()
    vs = [bm.verts.new((r, 0, z)) for r, z in prof]
    for i in range(len(vs) - 1):
        bm.edges.new((vs[i], vs[i + 1]))
    n = 4 if square else seg
    bmesh.ops.spin(bm, geom=bm.verts[:] + bm.edges[:], cent=(0, 0, 0), axis=(0, 0, 1), angle=math.tau, steps=n, use_merge=True)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
    if cap:
        bmesh.ops.holes_fill(bm, edges=bm.edges[:], sides=n + 2)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    if square:
        bmesh.ops.rotate(bm, verts=bm.verts[:], cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi / 4, 3, "Z"))
    else:
        _smooth(bm)
    return _obj(p, name, bm, material, loc=at, rot=rot)


def _frame(t):
    t = t.normalized()
    x = t.orthogonal().normalized()
    return x, t.cross(x)


def _ring(bm, c, x, y, r, seg):
    return [bm.verts.new(c + (x * math.cos(a) + y * math.sin(a)) * r) for a in (math.tau * i / seg for i in range(seg))]


def path(p, name, pts, radii, material, seg=10):
    """A round bar along a path of points (a chandelier's arm, a stretcher, a candle's wick), both ends closed."""
    bm = bmesh.new()
    pts = [Vector(q) for q in pts]
    radii = radii if isinstance(radii, (list, tuple)) else [radii] * len(pts)
    x = None
    rings = []
    for i, q in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        if x is None:
            x = t.orthogonal().normalized()
        else:  # carried along the path, so the bar never twists
            x = (x - t * x.dot(t)).normalized()
        rings.append(_ring(bm, q, x, t.cross(x), radii[i], seg))
    for a, b in zip(rings, rings[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    _smooth(bm, 60.0)
    return _obj(p, name, bm, material)


def rod(p, name, a, b, r, material, seg=10):
    return path(p, name, [a, b], r, material, seg)


def half_cyl(p, name, r, length, at, material, seg=18, rot=None):
    """A rounded lid: half a cylinder along x, its flat side down."""
    bm = bmesh.new()
    ends = []
    for x in (-length / 2, length / 2):
        ends.append([bm.verts.new((x, r * math.cos(math.pi * i / seg), r * math.sin(math.pi * i / seg))) for i in range(seg + 1)])
    a, b = ends
    for i in range(seg):
        f = bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
        f.smooth = True
    bm.faces.new(a)
    bm.faces.new(list(reversed(b)))
    bm.faces.new((a[0], b[0], b[seg], a[seg]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return _obj(p, name, bm, material, loc=at, rot=rot)


class Blocks:
    """Many small things in one mesh, each its own colour (books on a shelf, goods in a shop): one part, not fifty."""

    def __init__(self):
        self.bm = bmesh.new()
        try:
            self.layer = self.bm.loops.layers.float_color.new("Col")
        except AttributeError:
            self.layer = self.bm.loops.layers.color.new("Col")
        self.done = set()

    def _paint(self, colour):
        rgba = arch._rgb(colour)
        for f in self.bm.faces:
            if f not in self.done:
                for lp in f.loops:
                    lp[self.layer] = rgba
                self.done.add(f)

    def box(self, c, s, colour, bev=0.0, turn_y=0.0, turn_x=0.0, soft=False, turn_z=0.0):
        before = set(self.bm.verts)
        _cube(self.bm, (0, 0, 0), s, bev, 3 if soft else 1)
        new = [v for v in self.bm.verts if v not in before]
        rot = Matrix.Rotation(turn_z, 3, "Z") @ Matrix.Rotation(turn_x, 3, "X") @ Matrix.Rotation(turn_y, 3, "Y")
        for v in new:
            v.co = rot @ v.co + Vector(c)
        if soft:
            for f in self.bm.faces:
                if f not in self.done:
                    f.smooth = True
        self._paint(colour)

    def cyl(self, c, r, h, colour, seg=12, r_top=None):
        bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r, radius2=r if r_top is None else r_top, depth=h,
                              matrix=Matrix.Translation(Vector(c)))
        self._paint(colour)

    def part(self, p, name, material):
        return _obj(p, name, self.bm, material)


def _turned_leg(h, r):
    """A baluster leg's profile (radius, height) from the floor up: a foot, a slim shaft, a bulb, a collar, a block."""
    return [(0.0, 0.0), (r * 0.7, 0.0), (r * 0.75, 0.05 * h), (r * 0.55, 0.1 * h), (r * 0.5, 0.36 * h), (r * 0.85, 0.5 * h),
            (r * 0.55, 0.62 * h), (r * 0.7, 0.68 * h), (r * 0.6, 0.72 * h), (r, 0.75 * h), (r, h), (0.0, h)]


def _leg(p, name, x, y, h, r, material, era):
    """A leg of its era: turned in an old room, square and tapering in a modern one."""
    if era in OLD + PERIOD:
        return turn(p, name, _turned_leg(h, r), (x, y, 0), material, seg=14)
    return turn(p, name, [(0.0, 0.0), (r * 0.8, 0.0), (r * 1.25, h), (0.0, h)], (x, y, 0), material, square=True)


def _knob(p, name, at, r, material, facing=1):
    """A turned knob standing out from a door or drawer front (toward +y, or -y)."""
    prof = [(0.0, 0.0), (r * 0.55, 0.0), (r * 0.4, r * 0.6), (r, r * 1.3), (r * 0.85, r * 1.9), (0.0, r * 2.0)]
    return turn(p, name, prof, at, material, seg=12, rot=(-math.pi / 2 * facing, 0, 0))


def _pull(p, name, at, w, material):
    """A bar handle on a drawer (a brass cup in an old room)."""
    return box(p, name, at, (w, 0.08, 0.08), material, bev=0.025)


# ----------------------------------------------------------------------------- tables and seats

def table(p, s, c, m, rnd, era=None, **_):
    """A table: a thick top with eased edges, an apron under it, four legs (turned, or square and tapered)."""
    w = _main(m, c)
    top, th = 2.9 * s, 0.18 * s
    box(p, "top", (0, 0, top - th / 2), (5.0 * s, 3.0 * s, th), w, bev=0.05 * s)
    lx, ly, r = 2.1 * s, 1.1 * s, 0.16 * s
    ap = 0.42 * s
    for sd in (-1, 1):  # the apron, set back from the legs' outer faces
        nm = "a" if sd < 0 else "b"
        box(p, f"apronx{nm}", (0, sd * (ly + r - 0.1 * s), top - th - ap / 2), (2 * lx - r, 0.07 * s, ap), w, bev=0.01 * s)
        box(p, f"aprony{nm}", (sd * (lx + r - 0.1 * s), 0, top - th - ap / 2), (0.07 * s, 2 * ly - r, ap), w, bev=0.01 * s)
    for i, (x, y) in enumerate(((-lx, -ly), (lx, -ly), (-lx, ly), (lx, ly))):
        _leg(p, f"leg{i}", x, y, top - th + 0.01 * s, r, w, era)
    return p.done((5.2 * s, 3.2 * s))


def coffee_table(p, s, c, m, rnd, era=None, **_):
    w = _main(m, c)
    top, th = 1.58 * s, 0.14 * s
    box(p, "top", (0, 0, top - th / 2), (4.0 * s, 2.2 * s, th), w, bev=0.04 * s)
    box(p, "shelf", (0, 0, 0.42 * s), (3.4 * s, 1.7 * s, 0.08 * s), w, bev=0.02 * s)
    for i, (x, y) in enumerate(((-1.7, -0.85), (1.7, -0.85), (-1.7, 0.85), (1.7, 0.85))):
        _leg(p, f"leg{i}", x * s, y * s, top - th + 0.01 * s, 0.12 * s, w, era)
    return p.done((4.2 * s, 2.4 * s))


def chair(p, s, c, m, rnd, era=None, **_):
    """A chair: a seat (padded in a modern or Victorian room), legs with stretchers, back legs rising into the posts
    of its back: spindles in an old room, a shaped splat in a Victorian one, a curved panel in a modern one."""
    w = _main(m, c)
    st = 1.98 * s
    th = 0.14 * s
    pad = era not in OLD
    seat_top = st - (0.12 * s if pad else 0.0)
    box(p, "seat", (0, 0.02 * s, seat_top - th / 2), (1.86 * s, 1.84 * s, th), w, bev=0.03 * s)
    if pad:
        box(p, "pad", (0, 0.04 * s, st - 0.07 * s), (1.7 * s, 1.68 * s, 0.14 * s),
            leather(c if c and m == "leather" else "#5A2A1E") if era in PERIOD else upholstery(c or "#4E5E6E"), bev=0.06 * s, soft=True)
    lx, ly = 0.78 * s, 0.76 * s
    for i, x in enumerate((-lx, lx)):  # front legs, then back legs rising past the seat into the back's posts
        _leg(p, f"leg{i}", x, ly, seat_top - th + 0.01 * s, 0.11 * s, w, era)
        path(p, f"post{i}", [(x, -ly, 0), (x, -ly - 0.02 * s, seat_top), (x, -ly - 0.14 * s, 4.1 * s)], 0.085 * s, w)
        rod(p, f"stretcher{i}", (x, -ly, 0.6 * s), (x, ly, 0.6 * s), 0.05 * s, w)
    rod(p, "stretcherx", (-lx, 0.0, 0.6 * s), (lx, 0.0, 0.6 * s), 0.045 * s, w)
    lean = math.atan2(0.12, 4.1 - 1.98)
    yb = -ly - 0.1 * s
    box(p, "rail", (0, -ly - 0.12 * s, 3.85 * s), (2 * lx + 0.05 * s, 0.13 * s, 0.38 * s), w, bev=0.04 * s, rot=(lean, 0, 0))
    if era in OLD:
        for k in range(3):
            x = (k - 1) * 0.42 * s
            rod(p, f"spindle{k}", (x, -ly - 0.03 * s, seat_top - 0.02 * s), (x, -ly - 0.1 * s, 3.7 * s), 0.045 * s, w)
    elif era in PERIOD:
        box(p, "splat", (0, yb + 0.02 * s, 2.9 * s), (0.62 * s, 0.08 * s, 1.6 * s), w, bev=0.03 * s, rot=(lean, 0, 0))
    else:
        box(p, "panel", (0, yb + 0.03 * s, 3.25 * s), (2 * lx - 0.1 * s, 0.1 * s, 0.9 * s), w, bev=0.04 * s, rot=(lean, 0, 0))
    return p.done((2.1 * s, 2.1 * s), seat=(0, 0.97 * s, 1.98 * s))


def stool(p, s, c, m, rnd, era=None, **_):
    """A stool: a round seat with an eased edge on three splayed legs (four in a modern room), a stretcher between."""
    w = _main(m, c)
    st = 2.03 * s
    turn(p, "seat", [(0.0, st - 0.16 * s), (0.78 * s, st - 0.16 * s), (0.84 * s, st - 0.09 * s), (0.8 * s, st), (0.0, st)], (0, 0, 0), w, seg=24)
    n = 3 if era in OLD else 4
    feet = []
    for i in range(n):
        a = i * math.tau / n + 0.3
        top = (math.cos(a) * 0.46 * s, math.sin(a) * 0.46 * s, st - 0.15 * s)
        foot = (math.cos(a) * 0.72 * s, math.sin(a) * 0.72 * s, 0.0)
        rod(p, f"leg{i}", foot, top, 0.07 * s, w)
        feet.append(Vector(foot).lerp(Vector(top), 0.32))
    for i in range(n):
        rod(p, f"rung{i}", feet[i], feet[(i + 1) % n], 0.035 * s, w)
    return p.done((1.8 * s, 1.8 * s), seat=(0, 0.87 * s, 2.03 * s))


def _feet(p, xs, ys, h, material):
    for i, (x, y) in enumerate((x, y) for x in xs for y in ys):
        turn(p, f"foot{i}", [(0.0, 0.0), (0.09, 0.0), (0.15, h * 0.45), (0.12, h), (0.0, h)], (x, y, 0), material, seg=12)


def sofa(p, s, c, m, rnd, era=None, **_):
    """A sofa: a frame on short turned feet, three seat cushions, back cushions leaning on the back, rolled arms."""
    f = leather(c) if (m or "") == "leather" or era in PERIOD and not c else upholstery(c or "#5B6E8C")
    _feet(p, (-2.7 * s, 2.7 * s), (-1.0 * s, 1.0 * s), 0.36 * s, wood(dark=True))
    box(p, "frame", (0, 0, 0.83 * s), (5.9 * s, 2.5 * s, 0.95 * s), f, bev=0.14 * s, soft=True)
    n, inner = 3, 4.86 * s
    cw = (inner - 0.08 * s * (n - 1)) / n
    for k in range(n):
        x = -inner / 2 + cw / 2 + k * (cw + 0.08 * s)
        box(p, f"cushion{k}", (x, 0.2 * s, 1.64 * s), (cw, 2.24 * s, 0.62 * s), f, bev=0.2 * s, soft=True)
        box(p, f"backcushion{k}", (x, -0.62 * s, 2.55 * s), (cw, 0.52 * s, 1.25 * s), f, bev=0.22 * s, soft=True, rot=(0.18, 0, 0))
    box(p, "back", (0, -1.0 * s, 2.3 * s), (5.9 * s, 0.5 * s, 2.0 * s), f, bev=0.2 * s, soft=True)
    for sd in (-1, 1):
        nm = "l" if sd < 0 else "r"
        box(p, f"arm{nm}", (sd * 2.72 * s, 0.03 * s, 1.72 * s), (0.5 * s, 2.45 * s, 0.95 * s), f, bev=0.15 * s, soft=True)
        turn(p, f"roll{nm}", [(0.0, 0.0), (0.32 * s, 0.0), (0.34 * s, 0.1 * s), (0.34 * s, 2.35 * s), (0.32 * s, 2.45 * s), (0.0, 2.45 * s)],
             (sd * 2.75 * s, 1.25 * s, 2.15 * s), f, seg=18, rot=(math.pi / 2, 0, 0))
    return p.done((6.2 * s, 2.8 * s), seat=(0, 1.32 * s, 1.95 * s))


def armchair(p, s, c, m, rnd, era=None, **_):
    """An armchair: a buttoned leather club chair in a Victorian or 1940s room, a soft fabric one otherwise; a wing
    back in an old room."""
    f = leather(c or "#6A3A22") if (m or "") == "leather" or era in PERIOD else upholstery(c or "#8A4A3A")
    _feet(p, (-1.4 * s, 1.4 * s), (-1.1 * s, 1.1 * s), 0.34 * s, wood(dark=True))
    box(p, "frame", (0, 0, 0.82 * s), (3.3 * s, 2.7 * s, 0.96 * s), f, bev=0.15 * s, soft=True)
    box(p, "cushion", (0, 0.3 * s, 1.6 * s), (2.3 * s, 2.24 * s, 0.6 * s), f, bev=0.2 * s, soft=True)
    box(p, "back", (0, -1.05 * s, 2.5 * s), (3.3 * s, 0.6 * s, 2.4 * s), f, bev=0.25 * s, soft=True, rot=(0.1, 0, 0))
    for sd in (-1, 1):
        nm = "l" if sd < 0 else "r"
        box(p, f"arm{nm}", (sd * 1.42 * s, 0.05 * s, 1.75 * s), (0.5 * s, 2.6 * s, 1.0 * s), f, bev=0.18 * s, soft=True)
        if era in OLD:
            box(p, f"wing{nm}", (sd * 1.42 * s, -0.75 * s, 3.1 * s), (0.36 * s, 0.9 * s, 1.5 * s), f, bev=0.15 * s, soft=True)
    return p.done((3.6 * s, 3.0 * s), seat=(0, 1.42 * s, 1.9 * s))


def throne(p, s, c, m, rnd, era=None, **_):
    """A throne on a stepped stone dais: a gilded seat and high back with a velvet cushion and panel, scrolled arms,
    turned finials."""
    g = _main(m or "gold", c or "#C9A227")
    st = marble("#D8D0C4")
    vel = upholstery("#7E1A28")
    box(p, "dais", (0, 0, 0.45 * s), (5.2 * s, 3.4 * s, 0.9 * s), st, bev=0.04 * s)
    box(p, "step", (0, 0.05 * s, 1.15 * s), (4.8 * s, 3.1 * s, 0.5 * s), st, bev=0.04 * s)
    box(p, "seat", (0, 0.05 * s, 1.85 * s), (4.4 * s, 2.9 * s, 0.9 * s), g, bev=0.08 * s)
    box(p, "cushion", (0, 0.2 * s, 2.37 * s), (3.7 * s, 2.5 * s, 0.26 * s), vel, bev=0.1 * s, soft=True)
    box(p, "back", (0, -1.25 * s, 4.4 * s), (4.4 * s, 0.5 * s, 4.4 * s), g, bev=0.08 * s)
    box(p, "backpad", (0, -0.95 * s, 4.25 * s), (3.4 * s, 0.14 * s, 3.4 * s), vel, bev=0.06 * s, soft=True)
    moulding(p, "backframe", 0, 4.25 * s, 3.4 * s, 3.4 * s, GILT, -1.0 * s, g, k=s)
    half_cyl(p, "crest", 1.25 * s, 0.4 * s, (0, -1.25 * s, 6.5 * s), g, rot=(0, 0, math.pi / 2))
    turn(p, "crown", [(0.0, 0.0), (0.22 * s, 0.0), (0.3 * s, 0.2 * s), (0.18 * s, 0.4 * s), (0.08 * s, 0.6 * s), (0.0, 0.7 * s)], (0, -1.25 * s, 7.65 * s), g, seg=14)
    for sd in (-1, 1):
        nm = "l" if sd < 0 else "r"
        box(p, f"arm{nm}", (sd * 2.25 * s, 0.1 * s, 3.0 * s), (0.45 * s, 2.6 * s, 0.4 * s), g, bev=0.08 * s)
        box(p, f"armpost{nm}", (sd * 2.25 * s, 1.15 * s, 2.6 * s), (0.4 * s, 0.4 * s, 0.9 * s), g, bev=0.06 * s)
        turn(p, f"knob{nm}", [(0.0, 0.0), (0.2 * s, 0.0), (0.32 * s, 0.25 * s), (0.2 * s, 0.5 * s), (0.0, 0.55 * s)], (sd * 2.25 * s, 1.3 * s, 3.15 * s), g, seg=14)
        turn(p, f"finial{nm}", [(0.0, 0.0), (0.3 * s, 0.0), (0.22 * s, 0.25 * s), (0.3 * s, 0.6 * s), (0.08 * s, 1.0 * s), (0.0, 1.3 * s)],
             (sd * 2.0 * s, -1.25 * s, 6.55 * s), g, seg=14)
    return p.done((5.4 * s, 3.6 * s), seat=(0, 1.58 * s, 2.5 * s))


# ----------------------------------------------------------------------------- a bed

def bed(p, s, c, m, rnd, era=None, **_):
    """A bed made up: side rails, posts, a headboard and a footboard, a deep mattress, a duvet over it with the
    sheet turned down at the top, two pillows."""
    w = _main(m, c)
    hx, hy = 2.05 * s, 3.45 * s
    for sd in (-1, 1):
        nm = "l" if sd < 0 else "r"
        box(p, f"rail{nm}", (sd * hx, 0, 0.72 * s), (0.18 * s, 2 * hy - 0.2 * s, 0.5 * s), w, bev=0.03 * s)
    for i, (x, y, h) in enumerate(((-hx, -hy, 3.7), (hx, -hy, 3.7), (-hx, hy, 2.4), (hx, hy, 2.4))):
        if era in OLD + PERIOD:
            turn(p, f"post{i}", [(0.0, 0.0), (0.16 * s, 0.0), (0.16 * s, h * 0.3 * s), (0.11 * s, h * 0.34 * s), (0.11 * s, h * 0.9 * s),
                                 (0.17 * s, h * 0.95 * s), (0.0, h * s)], (x, y, 0), w, seg=14)
        else:
            box(p, f"post{i}", (x, y, h * s / 2), (0.24 * s, 0.24 * s, h * s), w, bev=0.03 * s)
    head = upholstery(c or "#8A9AAE") if era not in OLD + PERIOD else w
    box(p, "headboard", (0, -hy, 2.55 * s), (2 * hx - 0.18 * s, 0.16 * s, 2.0 * s), head, bev=0.06 * s, soft=era not in OLD + PERIOD)
    box(p, "footboard", (0, hy, 1.55 * s), (2 * hx - 0.18 * s, 0.14 * s, 1.1 * s), w, bev=0.03 * s)
    box(p, "base", (0, 0.1 * s, 0.99 * s), (2 * hx - 0.1 * s, 2 * hy - 0.3 * s, 0.1 * s), w, bev=0.0)
    box(p, "mattress", (0, 0.12 * s, 1.43 * s), (3.8 * s, 6.45 * s, 0.8 * s), linen(), bev=0.14 * s, soft=True)
    duvet = mat("cloth", c) if c else upholstery("#4A6FB5" if era not in OLD else "#7A5A3A")
    box(p, "duvet", (0, 1.04 * s, 1.47 * s), (3.98 * s, 4.62 * s, 1.03 * s), duvet, bev=0.16 * s, soft=True)
    # (the sheet holds the duvet's end inside it: a little wider, higher and lower than the duvet, its edges as round, so
    # no surface of the one comes near the other's. Its bottom a little above the duvet's, as it was, the two rounded
    # bottom edges crossed almost flat and shimmered, found when the duvet was cut finer for a mattress that sinks,
    # 2026-12-15; level with it, the faces lay on each other)
    box(p, "sheet", (0, -1.22 * s, 1.47 * s), (4.0 * s, 0.5 * s, 1.08 * s), linen("#FAF7F0"), bev=0.16 * s, soft=True)
    for k, x in enumerate((-0.95 * s, 0.95 * s)):
        box(p, f"pillow{k}", (x, -2.55 * s, 2.03 * s), (1.65 * s, 1.0 * s, 0.42 * s), linen("#FAF7F0"), bev=0.18 * s, soft=True, rot=(-0.25, 0, 0))
    return p.done((4.4 * s, 7.2 * s))


# ----------------------------------------------------------------------------- cupboards, shelves, desks

def _carcass(p, w, s, width, depth, z0, z1, top_over=0.1, plinth=0.3, front_y=None):
    """A cabinet's body: a plinth set back, the box, a top overhanging it."""
    box(p, "plinth", (0, -0.05 * s, z0 + plinth / 2), (width - 0.2 * s, depth - 0.2 * s, plinth), w, bev=0.02 * s)
    box(p, "body", (0, 0, (z0 + plinth + z1) / 2), (width, depth, z1 - z0 - plinth), w, bev=0.02 * s)
    box(p, "top", (0, top_over / 2, z1 + 0.08 * s), (width + 2 * top_over, depth + top_over, 0.16 * s), w, bev=0.04 * s)


def _panel_door(p, name, x, y, z0, z1, width, w, s, knob_x=None, rows=1):
    """A door of a frame with raised panels set in it, a knob."""
    box(p, f"{name}", (x, y + 0.035 * s, (z0 + z1) / 2), (width, 0.07 * s, z1 - z0), w, bev=0.02 * s)
    gap = 0.22 * s
    ph = (z1 - z0 - gap * (rows + 1)) / rows
    for r in range(rows):
        z = z0 + gap + ph / 2 + r * (ph + gap)
        box(p, f"{name}panel{r}", (x, y + 0.085 * s, z), (width - 2 * gap, 0.05 * s, ph), w, bev=0.05 * s)
    if knob_x is not None:
        _knob(p, f"{name}knob", (knob_x, y + 0.1 * s, (z0 + z1) / 2), 0.07 * s, brass())


def cabinet(p, s, c, m, rnd, era=None, **_):
    w = _main(m, c)
    _carcass(p, w, s, 3.6 * s, 1.6 * s, 0.0, 4.0 * s)
    for sd in (-1, 1):
        _panel_door(p, f"door{'l' if sd < 0 else 'r'}", sd * 0.88 * s, 0.8 * s, 0.42 * s, 3.9 * s, 1.72 * s, w, s, knob_x=sd * 0.22 * s)
    return p.done((3.8 * s, 1.9 * s))


def dresser(p, s, c, m, rnd, era=None, **_):
    """A chest of drawers: two small drawers over two long ones, brass pulls, on bun feet."""
    w = _main(m, c)
    box(p, "body", (0, 0, 1.78 * s), (4.0 * s, 2.0 * s, 2.96 * s), w, bev=0.02 * s)
    box(p, "top", (0, 0.06 * s, 3.33 * s), (4.2 * s, 2.14 * s, 0.15 * s), w, bev=0.04 * s)
    _feet(p, (-1.75 * s, 1.75 * s), (-0.8 * s, 0.8 * s), 0.32 * s, w)
    rows = [(0.42, 1.27), (1.33, 2.18), (2.24, 3.12)]
    pull = brass()
    for r, (z0, z1) in enumerate(rows):
        z0, z1 = z0 * s, z1 * s
        cols = [(-0.97 * s, 1.9 * s), (0.97 * s, 1.9 * s)] if r == 2 else [(0.0, 3.84 * s)]
        for k, (x, wd) in enumerate(cols):
            box(p, f"drawer{r}{k}", (x, 1.03 * s, (z0 + z1) / 2), (wd, 0.07 * s, z1 - z0), w, bev=0.025 * s)
            for j, dx in enumerate((-wd / 4, wd / 4) if wd > 2.5 * s else (0.0,)):
                _pull(p, f"pull{r}{k}{j}", (x + dx, 1.1 * s, (z0 + z1) / 2), 0.42 * s, pull)
    return p.done((4.2 * s, 2.2 * s))


def wardrobe(p, s, c, m, rnd, era=None, **_):
    """A wardrobe: plinth, body, a moulded cornice, two tall panelled doors."""
    w = _main(m or "dark-wood", c)
    box(p, "plinth", (0, -0.05 * s, 0.18 * s), (3.9 * s, 2.0 * s, 0.36 * s), w, bev=0.02 * s)
    box(p, "body", (0, 0, 3.66 * s), (4.0 * s, 2.2 * s, 6.6 * s), w, bev=0.02 * s)
    box(p, "cornice", (0, 0.08 * s, 7.07 * s), (4.3 * s, 2.4 * s, 0.26 * s), w, bev=0.07 * s)
    for sd in (-1, 1):
        nm = "l" if sd < 0 else "r"
        _panel_door(p, f"door{nm}", sd * 1.0 * s, 1.1 * s, 0.56 * s, 6.78 * s, 1.92 * s, w, s, knob_x=sd * 0.2 * s, rows=2)
    return p.done((4.2 * s, 2.4 * s))


def filing_cabinet(p, s, c, m, rnd, era=None, **_):
    """A steel filing cabinet: four drawers, each with a recessed handle and a card holder."""
    body = paint(c or ("#6E7468" if era in PERIOD else "#8A9098"))
    box(p, "body", (0, 0, 2.2 * s), (1.8 * s, 2.2 * s, 4.4 * s), body, bev=0.04 * s)
    steel = iron("#B8BCC0")
    for i in range(4):
        z = (0.62 + i * 1.04) * s
        box(p, f"drawer{i}", (0, 1.13 * s, z), (1.62 * s, 0.07 * s, 0.94 * s), body, bev=0.03 * s)
        box(p, f"handle{i}", (0, 1.2 * s, z + 0.12 * s), (0.6 * s, 0.08 * s, 0.1 * s), steel, bev=0.02 * s)
        box(p, f"label{i}", (0, 1.18 * s, z + 0.32 * s), (0.42 * s, 0.03 * s, 0.18 * s), paint("#EDE6D2"), bev=0.0)
    return p.done((1.9 * s, 2.3 * s))


BOOKS = {"old": ["#5A1E1A", "#2E3E2A", "#3A2A1E", "#6A4A2A", "#1E2A3E", "#7A6A4A", "#4A1E2E", "#2A2420"],
         "new": ["#B23A3A", "#2F6DB5", "#3E8E4E", "#D9A43A", "#6B3FA0", "#E8E1D0", "#E86A2A", "#2A2A2E"]}


def _books(blocks, rnd, x0, x1, z, y_front, depth, room, palette):
    """A shelf's books from x0 to x1: each its own width, height and colour, a gap now and then, one leaning in a
    gap, sometimes a pile lying flat."""
    x = x0
    while x < x1 - 0.12:
        roll = rnd.random()
        if roll < 0.08 and x1 - x > 1.2:  # a gap with a book leaning into it
            bw, bh = rnd.uniform(0.16, 0.24), rnd.uniform(0.85, min(1.15, room - 0.1))
            blocks.box((x + 0.35, y_front - depth / 2, z + bh / 2 - 0.02), (bw, depth, bh), rnd.choice(palette), 0.015, turn_y=0.32)
            x += 0.75
            continue
        if roll < 0.14 and x1 - x > 1.1:  # a pile lying flat
            for k in range(rnd.randint(2, 4)):
                th = rnd.uniform(0.12, 0.2)
                bl = rnd.uniform(0.8, 1.0)
                blocks.box((x + 0.5, y_front - depth / 2 + rnd.uniform(-0.05, 0.03), z + th / 2 + k * (th + 0.005)), (bl, depth * rnd.uniform(0.85, 1.0), th),
                           rnd.choice(palette), 0.015)
            x += 1.05
            continue
        bw = rnd.uniform(0.14, 0.3)
        bh = rnd.uniform(0.8, min(1.3, room - 0.05))
        d = depth * rnd.uniform(0.78, 1.0)
        blocks.box((x + bw / 2, y_front - d / 2 + rnd.uniform(-0.04, 0.02), z + bh / 2), (bw - 0.02, d, bh), rnd.choice(palette), 0.015)
        x += bw


def bookshelf(p, s, c, m, rnd, era=None, **_):
    """A bookcase: sides, back, plinth, a capped top, four shelves of books."""
    w = _main(m or "dark-wood", c)
    for sd in (-1, 1):
        box(p, f"side{'l' if sd < 0 else 'r'}", (sd * 1.95 * s, 0, 3.45 * s), (0.16 * s, 1.3 * s, 6.9 * s), w, bev=0.02 * s)
    box(p, "back", (0, -0.6 * s, 3.45 * s), (3.76 * s, 0.06 * s, 6.84 * s), w, bev=0.0)
    box(p, "kick", (0, 0.58 * s, 0.2 * s), (3.76 * s, 0.1 * s, 0.4 * s), w, bev=0.01 * s)
    box(p, "top", (0, 0.03 * s, 6.97 * s), (4.3 * s, 1.42 * s, 0.14 * s), w, bev=0.03 * s)
    box(p, "cap", (0, 0.06 * s, 7.1 * s), (4.42 * s, 1.5 * s, 0.1 * s), w, bev=0.04 * s)
    palette = BOOKS["old" if era in OLD + PERIOD else "new"]
    blocks = Blocks()
    levels = [0.4, 2.0, 3.6, 5.2]
    for k, z in enumerate(levels):
        z *= s
        box(p, f"shelf{k}", (0, 0.02 * s, z + 0.05 * s), (3.76 * s, 1.2 * s, 0.1 * s), w, bev=0.015 * s)
        room = ((levels[k + 1] * s if k + 1 < len(levels) else 6.9 * s) - z - 0.1 * s)
        _books(blocks, rnd, -1.82 * s, 1.82 * s, z + 0.105 * s, 0.5 * s, 0.95 * s, room, palette)
    blocks.part(p, "books", _attr_mat("books", 0.55))
    return p.done((4.4 * s, 1.4 * s))


def desk(p, s, c, m, rnd, era=None, **_):
    """A desk: a top (a leather writing surface let into it in an old office), a pedestal of drawers with brass
    pulls, a cupboard pedestal or a panel leg, a modesty panel at the back."""
    w = _main(m, c)
    box(p, "top", (0, 0, 2.825 * s), (5.0 * s, 2.6 * s, 0.15 * s), w, bev=0.03 * s)
    if era in OLD + PERIOD:
        box(p, "inlay", (0, 0.05 * s, 2.905 * s), (4.2 * s, 1.9 * s, 0.02 * s), leather("#2E4A32"), bev=0.0)
    box(p, "pedestal", (1.6 * s, 0, 1.45 * s), (1.6 * s, 2.3 * s, 2.6 * s), w, bev=0.02 * s)
    box(p, "pedplinth", (1.6 * s, -0.02 * s, 0.08 * s), (1.66 * s, 2.36 * s, 0.16 * s), w, bev=0.02 * s)
    pull = brass() if era in OLD + PERIOD else iron("#B8BCC0")
    for i in range(3):
        z0, z1 = (0.24 + i * 0.84) * s, (1.02 + i * 0.84) * s
        box(p, f"drawer{i}", (1.6 * s, 1.185 * s, (z0 + z1) / 2), (1.42 * s, 0.07 * s, z1 - z0), w, bev=0.025 * s)
        _pull(p, f"pull{i}", (1.6 * s, 1.26 * s, (z0 + z1) / 2), 0.4 * s, pull)
    if era in OLD + PERIOD:
        box(p, "cupboard", (-1.6 * s, 0, 1.45 * s), (1.6 * s, 2.3 * s, 2.6 * s), w, bev=0.02 * s)
        box(p, "cupplinth", (-1.6 * s, -0.02 * s, 0.08 * s), (1.66 * s, 2.36 * s, 0.16 * s), w, bev=0.02 * s)
        _panel_door(p, "cupdoor", -1.6 * s, 1.15 * s, 0.26 * s, 2.66 * s, 1.42 * s, w, s, knob_x=-1.05 * s)
    else:
        box(p, "leg", (-2.3 * s, 0, 1.38 * s), (0.14 * s, 2.3 * s, 2.76 * s), w, bev=0.02 * s)
    box(p, "modesty", (0, -1.0 * s, 2.05 * s), (2.9 * s, 0.08 * s, 1.3 * s), w, bev=0.01 * s)
    return p.done((5.2 * s, 2.8 * s))


def counter(p, s, c, m, rnd, era=None, **_):
    """A counter: a plinth set back, panelled (or cupboard-doored) front, a worktop of marble (wood in an old room)."""
    w = _main(m, c or ("#6E4A2E" if era in OLD + PERIOD else "#E6E0D4"))
    if era not in OLD + PERIOD and not m:
        w = paint(c or "#E6E0D4")
    box(p, "plinth", (0, -0.1 * s, 0.15 * s), (6.9 * s, 1.9 * s, 0.3 * s), wood(dark=True) if era in OLD + PERIOD else paint("#3A3A3E"), bev=0.01 * s)
    box(p, "body", (0, 0, 1.6 * s), (7.0 * s, 2.2 * s, 2.6 * s), w, bev=0.02 * s)
    if era in OLD + PERIOD:
        for k in range(4):
            x = (-2.6 + k * 1.733) * s
            box(p, f"panel{k}", (x, 1.125 * s, 1.6 * s), (1.4 * s, 0.05 * s, 1.95 * s), w, bev=0.06 * s)
    else:
        handle = iron("#C8CCD0")
        for k in range(4):
            x = (-2.6 + k * 1.733) * s
            box(p, f"door{k}", (x, 1.135 * s, 1.6 * s), (1.67 * s, 0.07 * s, 2.5 * s), w, bev=0.02 * s)
            box(p, f"handle{k}", (x + (0.6 if k % 2 else -0.6) * s, 1.21 * s, 2.45 * s), (0.08 * s, 0.08 * s, 0.6 * s), handle, bev=0.025 * s)
    top = wood("#5A3A24") if era in OLD else marble("#EAE6DE" if era in PERIOD else "#D8D4CC")
    box(p, "worktop", (0, 0.05 * s, 3.02 * s), (7.3 * s, 2.5 * s, 0.25 * s), top, bev=0.03 * s)
    return p.done((7.4 * s, 2.6 * s))


GOODS = ["#E8342E", "#F2C230", "#2F6DB5", "#4E9C3C", "#E8742A", "#8A4AA0", "#F4F0E6", "#2A2A2E"]
OLD_GOODS = ["#C2A878", "#8A6A48", "#6E4A2E", "#D8C8A0", "#4A5A3A", "#9A3A2A", "#E8DCC0"]


def shop_shelf(p, s, c, m, rnd, era=None, **_):
    """A shop's shelves: a steel gondola in a modern shop (boxes, cans, bottles), wooden shelving in an old one
    (sacks, jars, tins, parcels)."""
    old = era in OLD + PERIOD
    frame = wood("#6E4A2E") if old else paint(c or "#E8ECEF")
    for sd in (-1, 1):
        box(p, f"upright{'l' if sd < 0 else 'r'}", (sd * 2.8 * s, -0.1 * s, 3.0 * s), (0.14 * s, 1.5 * s if old else 0.14 * s, 6.0 * s), frame, bev=0.02 * s)
    box(p, "back", (0, -0.75 * s, 3.1 * s), (5.46 * s, 0.06 * s, 5.8 * s), frame, bev=0.0)
    box(p, "kick", (0, 0.0, 0.18 * s), (5.4 * s, 1.4 * s, 0.36 * s), frame, bev=0.01 * s)
    goods = Blocks()
    palette = OLD_GOODS if old else GOODS
    levels = [0.36, 1.9, 3.4, 4.9]
    for k, z in enumerate(levels):
        z *= s
        box(p, f"shelf{k}", (0, 0.0, z + 0.03 * s), (5.46 * s, 1.5 * s, 0.06 * s), frame, bev=0.01 * s)
        if not old:
            box(p, f"lip{k}", (0, 0.76 * s, z + 0.08 * s), (5.42 * s, 0.03 * s, 0.14 * s), paint("#F4F0E6"), bev=0.0)
        x = -2.6 * s
        base = z + 0.06 * s
        kind = rnd.choice(["box", "can", "bottle"] if not old else ["jar", "sack", "tin", "parcel"])
        while x < 2.45 * s:
            col = rnd.choice(palette)
            if kind in ("box", "parcel"):  # a box with a printed panel on its front (a parcel: string round it)
                w_, h_ = rnd.uniform(0.42, 0.6) * s, rnd.uniform(0.6, 0.95) * s
                goods.box((x + w_ / 2, 0.15 * s, base + h_ / 2), (w_ - 0.05 * s, 0.7 * s, h_), col, 0.02 * s)
                if kind == "box":
                    goods.box((x + w_ / 2, 0.505 * s, base + h_ * 0.55), (w_ - 0.15 * s, 0.01 * s, h_ * 0.45), rnd.choice(["#F4F0E6", "#F2C230", "#2A2A2E"]))
                else:
                    goods.box((x + w_ / 2, 0.15 * s, base + h_ / 2), (0.03 * s, 0.72 * s, h_ + 0.02 * s), "#6E5A3A")
                x += w_
            elif kind in ("can", "tin"):  # tins two deep, two high, each with its label round the middle
                r = 0.16 * s
                label = rnd.choice(["#F4F0E6", "#E8D8A0", "#2A2A2E"])
                for row in (0.35, -0.05):
                    for zz in (0.2, 0.61):
                        goods.cyl((x + r, row * s, base + zz * s), r * 0.97, 0.4 * s, "#B8BCC0")
                        goods.cyl((x + r, row * s, base + zz * s), r, 0.26 * s, label if rnd.random() < 0.5 else col)
                x += 2 * r + 0.06 * s
            elif kind == "bottle":
                r = 0.12 * s
                goods.cyl((x + r, 0.3 * s, base + 0.3 * s), r, 0.6 * s, col)
                goods.cyl((x + r, 0.3 * s, base + 0.3 * s), r * 1.02, 0.24 * s, "#F4F0E6")
                goods.cyl((x + r, 0.3 * s, base + 0.72 * s), r * 0.4, 0.26 * s, col, r_top=r * 0.3)
                x += 2 * r + 0.08 * s
            elif kind == "jar":
                r = 0.2 * s
                goods.cyl((x + r, 0.2 * s, base + 0.3 * s), r, 0.6 * s, "#9AB0A8")
                goods.cyl((x + r, 0.2 * s, base + 0.64 * s), r * 0.85, 0.08 * s, col)
                x += 2 * r + 0.08 * s
            else:  # a sack
                w_ = 0.7 * s
                goods.box((x + w_ / 2, 0.15 * s, base + 0.33 * s), (w_ - 0.08 * s, 0.72 * s, 0.66 * s), rnd.choice(["#C2A878", "#B49A6E", "#D2BC90"]), 0.24 * s, soft=True)
                x += w_
    goods.part(p, "goods", _attr_mat("goods", 0.45))
    return p.done((5.8 * s, 1.7 * s))


def chest(p, s, c, m, rnd, era=None, **_):
    """A chest: a body of boards, a rounded lid, iron straps over both, a lock plate, ring handles at the ends."""
    w = _main(m or "dark-wood", c)
    fe = iron()
    box(p, "body", (0, 0, 0.73 * s), (2.6 * s, 1.7 * s, 1.46 * s), w, bev=0.03 * s)
    half_cyl(p, "lid", 0.87 * s, 2.64 * s, (0, 0, 1.45 * s), w)
    for k, x in enumerate((-0.85 * s, 0.85 * s)):
        box(p, f"strapf{k}", (x, 0.87 * s, 0.73 * s), (0.14 * s, 0.04 * s, 1.46 * s), fe, bev=0.01 * s)
        box(p, f"strapb{k}", (x, -0.87 * s, 0.73 * s), (0.14 * s, 0.04 * s, 1.46 * s), fe, bev=0.01 * s)
        half_cyl(p, f"band{k}", 0.9 * s, 0.14 * s, (x, 0, 1.46 * s), fe)  # its flat underside never on the lid's
    box(p, "lock", (0, 0.89 * s, 1.3 * s), (0.36 * s, 0.05 * s, 0.46 * s), brass() if era not in OLD else fe, bev=0.02 * s)
    for sd in (-1, 1):
        path(p, f"handle{'l' if sd < 0 else 'r'}", [(sd * 1.33 * s, -0.25 * s, 1.1 * s), (sd * 1.42 * s, -0.25 * s, 0.95 * s),
                                                   (sd * 1.42 * s, 0.25 * s, 0.95 * s), (sd * 1.33 * s, 0.25 * s, 1.1 * s)], 0.035 * s, fe, seg=8)
    return p.done((2.8 * s, 1.9 * s))


# ----------------------------------------------------------------------------- fire and light

def _flame(p, name, at, h, r, strength=14.0):
    """A flame: a teardrop of light."""
    prof = [(0.0, 0.0), (r * 0.7, h * 0.08), (r, h * 0.28), (r * 0.75, h * 0.55), (r * 0.3, h * 0.85), (0.0, h)]
    return turn(p, name, prof, at, glow("#FFB347", strength), seg=10)


def candle(p, s, c, m, rnd, era=None, **_):
    """A candle in a brass chamberstick: a dish, a socket, wax, a wick, a flame."""
    holder = brass() if era not in ("ancient", "medieval") else iron()
    turn(p, "holder", [(0.0, 0.0), (0.36 * s, 0.0), (0.38 * s, 0.05 * s), (0.3 * s, 0.09 * s), (0.11 * s, 0.11 * s), (0.09 * s, 0.3 * s),
                       (0.17 * s, 0.34 * s), (0.17 * s, 0.38 * s), (0.0, 0.38 * s)], (0, 0, 0), holder, seg=18)
    top = 1.2 * s
    turn(p, "wax", [(0.0, 0.36 * s), (0.14 * s, 0.36 * s), (0.14 * s, top - 0.03 * s), (0.12 * s, top), (0.0, top - 0.02 * s)], (0, 0, 0),
         wax(c or "#F3EBD6"), seg=14)
    rod(p, "wick", (0, 0, top - 0.04 * s), (0.01 * s, 0, top + 0.08 * s), 0.012 * s, paint("#1A1612"), seg=6)
    _flame(p, "flame", (0, 0, top + 0.04 * s), 0.38 * s, 0.07 * s)
    p.light((0, 0, top + 0.3 * s), 40.0 * s * s, "#FFB060", 0.15)
    return p.done((0.8 * s, 0.8 * s))


def lamp(p, s, c, m, rnd, era=None, **_):
    """A floor lamp of its era: an iron candle stand in an old room, a turned standard lamp under a pleated shade in a
    Victorian one, a slim steel lamp with a drum shade in a modern one."""
    if era in OLD:
        fe = iron()
        for i in range(3):
            a = i * math.tau / 3
            path(p, f"foot{i}", [(math.cos(a) * 0.6 * s, math.sin(a) * 0.6 * s, 0.0), (math.cos(a) * 0.35 * s, math.sin(a) * 0.35 * s, 0.25 * s),
                                 (0, 0, 0.55 * s)], 0.05 * s, fe)
        rod(p, "pole", (0, 0, 0.5 * s), (0, 0, 4.45 * s), 0.06 * s, fe)
        turn(p, "pan", [(0.0, 0.0), (0.42 * s, 0.0), (0.46 * s, 0.1 * s), (0.4 * s, 0.12 * s), (0.0, 0.12 * s)], (0, 0, 4.4 * s), fe, seg=18)
        turn(p, "wax", [(0.0, 0.0), (0.2 * s, 0.0), (0.2 * s, 0.55 * s), (0.0, 0.53 * s)], (0, 0, 4.5 * s), wax(), seg=14)
        _flame(p, "flame", (0, 0, 5.05 * s), 0.5 * s, 0.1 * s)
        p.light((0, 0, 5.3 * s), 160.0 * s * s, "#FFB060", 0.2)
        return p.done((1.3 * s, 1.3 * s))
    shade_c = c or ("#E8D2A8" if era in PERIOD else "#F2EEE6")
    shade = _shader("shade", shade_c, 0.8, sss=0.0)
    shade_glow = glow(shade_c, 1.4)
    if era in PERIOD:
        w = wood(dark=True)
        turn(p, "base", [(0.0, 0.0), (0.62 * s, 0.0), (0.62 * s, 0.08 * s), (0.45 * s, 0.18 * s), (0.14 * s, 0.32 * s), (0.0, 0.32 * s)], (0, 0, 0), w, seg=20)
        turn(p, "pole", [(0.0, 0.0), (0.1 * s, 0.0), (0.18 * s, 0.4 * s), (0.08 * s, 0.8 * s), (0.07 * s, 3.7 * s), (0.12 * s, 3.9 * s), (0.06 * s, 4.1 * s),
                         (0.0, 4.1 * s)], (0, 0, 0.3 * s), w, seg=14)
        turn(p, "shade", [(1.0 * s, 0.0), (0.98 * s, 0.06 * s), (0.62 * s, 1.0 * s), (0.6 * s, 1.06 * s)], (0, 0, 4.55 * s), shade_glow, seg=24, cap=False)
    else:
        st = iron("#9A9EA2")
        turn(p, "base", [(0.0, 0.0), (0.6 * s, 0.0), (0.6 * s, 0.06 * s), (0.55 * s, 0.1 * s), (0.0, 0.1 * s)], (0, 0, 0), st, seg=24)
        rod(p, "pole", (0, 0, 0.08 * s), (0, 0, 4.8 * s), 0.045 * s, st)
        turn(p, "shade", [(0.8 * s, 0.0), (0.8 * s, 0.95 * s)], (0, 0, 4.6 * s), shade_glow, seg=28, cap=False)
    turn(p, "bulb", [(0.0, 0.0), (0.12 * s, 0.05 * s), (0.16 * s, 0.2 * s), (0.0, 0.36 * s)], (0, 0, 4.75 * s), glow("#FFE8C0", 8.0), seg=12)
    _ = shade
    p.light((0, 0, 4.95 * s), 160.0 * s * s, "#FFD9A0", 0.4)
    return p.done((1.3 * s, 1.3 * s))


def chandelier(p, s, c, m, rnd, era=None, ceiling=12.0, **_):
    """A brass chandelier hanging from a ceiling rose: a turned stem, six arms curving out and up to candle cups,
    candles and flames. Its lowest point never comes below HEAD_ROOM."""
    g = _main(m or "gold", c or "#B8893A")
    s = min(s, 1.4)
    z = max(ceiling - 3.2 * s, HEAD_ROOM + 0.15 + 0.55 * s)  # the arms' root; the finial hangs 0.55 below it
    turn(p, "rose", [(0.0, 0.0), (0.42 * s, 0.0), (0.4 * s, 0.08 * s), (0.2 * s, 0.2 * s), (0.0, 0.22 * s)], (0, 0, ceiling - 0.2 * s), g, seg=18)
    stem_top = z + 1.1 * s
    rod(p, "chain", (0, 0, stem_top - 0.05 * s), (0, 0, ceiling - 0.1 * s), 0.05 * s, g, seg=8)
    turn(p, "stem", [(0.0, 0.0), (0.04 * s, 0.0), (0.18 * s, 0.15 * s), (0.28 * s, 0.4 * s), (0.2 * s, 0.6 * s), (0.08 * s, 0.75 * s),
                     (0.16 * s, 1.05 * s), (0.1 * s, 1.4 * s), (0.14 * s, 1.55 * s), (0.0, 1.65 * s)], (0, 0, z - 0.55 * s), g, seg=16)
    for i in range(6):
        a = i * math.tau / 6
        d = Vector((math.cos(a), math.sin(a), 0.0))
        pts = [d * 0.15 * s + Vector((0, 0, z + 0.05 * s)), d * 0.7 * s + Vector((0, 0, z - 0.2 * s)), d * 1.3 * s + Vector((0, 0, z - 0.1 * s)),
               d * 1.7 * s + Vector((0, 0, z + 0.2 * s)), d * 1.8 * s + Vector((0, 0, z + 0.45 * s))]
        path(p, f"arm{i}", pts, 0.05 * s, g, seg=8)
        cup = d * 1.8 * s + Vector((0, 0, z + 0.45 * s))
        turn(p, f"cup{i}", [(0.0, 0.0), (0.06 * s, 0.0), (0.24 * s, 0.08 * s), (0.25 * s, 0.12 * s), (0.0, 0.12 * s)], tuple(cup), g, seg=14)
        turn(p, f"wax{i}", [(0.0, 0.0), (0.09 * s, 0.0), (0.09 * s, 0.55 * s), (0.0, 0.54 * s)], tuple(cup + Vector((0, 0, 0.1 * s))), wax(), seg=10)
        _flame(p, f"flame{i}", tuple(cup + Vector((0, 0, 0.66 * s))), 0.3 * s, 0.06 * s)
    p.light((0, 0, z + 0.6 * s), 650.0 * s * s, "#FFC27A", 1.2)
    return p.done((4.0 * s, 4.0 * s))


def fireplace(p, s, c, m, rnd, era=None, **_):
    """A fireplace against the wall: a hearth, jambs and a frieze (stone in an old house, marble in a Victorian one,
    painted wood in a modern one), a mantel shelf, a sooty brick fireback, an iron grate with logs and a fire."""
    sur = mat("stone", c or "#B8B0A2") if era in OLD else marble(c or "#E4DED4") if era in PERIOD else paint(c or "#E8E4DC")
    if m:
        sur = _main(m, c)
    box(p, "hearth", (0, 0.8 * s, 0.09 * s), (5.2 * s, 1.7 * s, 0.18 * s), mat("stone", "#5E5852") if era in OLD else marble("#3A3634"), bev=0.03 * s)
    for sd in (-1, 1):
        box(p, f"jamb{'l' if sd < 0 else 'r'}", (sd * 2.45 * s, 0.45 * s, 1.95 * s), (0.9 * s, 1.0 * s, 3.54 * s), sur, bev=0.04 * s)
    box(p, "frieze", (0, 0.45 * s, 4.07 * s), (5.4 * s, 1.0 * s, 0.7 * s), sur, bev=0.04 * s)
    box(p, "mantel", (0, 0.56 * s, 4.53 * s), (6.0 * s, 1.32 * s, 0.22 * s), sur if era in OLD else wood(dark=True) if era in PERIOD else sur, bev=0.05 * s)
    box(p, "fireback", (0, 0.03 * s, 1.95 * s), (4.1 * s, 0.1 * s, 3.6 * s), mat("brick", "#3A2A24"), bev=0.0)
    box(p, "chimney", (0, 0.46 * s, 3.62 * s), (4.0 * s, 0.92 * s, 0.24 * s), paint("#141210"), bev=0.0)  # its back inside the fireback
    fe = iron("#1E1C1A")
    for sd in (-1, 1):  # the grate's legs and the firedogs
        rod(p, f"dog{'l' if sd < 0 else 'r'}", (sd * 1.1 * s, 0.95 * s, 0.18 * s), (sd * 1.1 * s, 0.95 * s, 0.95 * s), 0.06 * s, fe)
    box(p, "grate", (0, 0.55 * s, 0.4 * s), (2.3 * s, 0.8 * s, 0.1 * s), fe, bev=0.01 * s)
    for k in range(4):
        rod(p, f"bar{k}", (-1.1 * s, 0.97 * s, (0.45 + k * 0.14) * s), (1.1 * s, 0.97 * s, (0.45 + k * 0.14) * s), 0.025 * s, fe, seg=6)
    bark = mat("bark", "#4A3A2E")
    for k, (a, b) in enumerate((((-0.9, 0.45, 0.6), (0.9, 0.6, 0.62)), ((-0.8, 0.75, 0.62), (0.85, 0.5, 0.66)), ((-0.4, 0.55, 0.85), (0.6, 0.7, 0.88)))):
        rod(p, f"log{k}", tuple(v * s for v in a), tuple(v * s for v in b), 0.16 * s, bark, seg=10)
    box(p, "embers", (0, 0.58 * s, 0.5 * s), (1.9 * s, 0.6 * s, 0.06 * s), glow("#FF5A1A", 6.0), bev=0.02 * s)
    for k, (x, h, r) in enumerate(((-0.55, 1.1, 0.24), (0.0, 1.45, 0.3), (0.5, 1.0, 0.22), (0.25, 0.75, 0.18))):
        _flame(p, f"fire{k}", (x * s, 0.62 * s, 0.7 * s), h * s, r * s, 10.0)
    p.light((0, 1.3 * s, 1.5 * s), 420.0 * s * s, "#FF8A40", 0.6)
    return p.done((5.8 * s, 2.2 * s))


# ----------------------------------------------------------------------------- on the walls

def _picture(seed, c):
    """A painted landscape: a sky going pale to the horizon with drifting clouds, a sun or a moon with a halo, blue far
    hills, nearer hills in the land's colour shading toward the front, a dark foreground, the paint in dabs."""
    kinds = [("#6E9CC8", "#E8E0C8", "#5E7A3E", "#F4E8B0"), ("#3A4A7A", "#E8A070", "#4A3A3A", "#F8D890"), ("#1A2440", "#3A4A6A", "#1E2A22", "#E8E8D8"),
             ("#8AB0D0", "#F0E8D8", "#7A6A3A", "#FFF4D0"), ("#5A7A9A", "#D8D0B8", "#3E5A4A", "#F0E0C0"), ("#9A6A5A", "#F0C890", "#5A4A2A", "#FFE0A0")]
    k = seed % len(kinds)
    name = f"furn_picture_{k}_{(c or '').lstrip('#')}"
    m = bpy.data.materials.get(name)
    if m:
        return m
    top, low, land, sun = kinds[k]
    land = c or land
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.5
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    X, Z = sep.outputs["X"], sep.outputs["Z"]
    mm = lambda op, a, b_=None: arch._math(nt, op, a, b_)  # noqa: E731

    def mix(fac, a, b_, blend="MIX"):
        n = nt.nodes.new("ShaderNodeMix")
        n.data_type = "RGBA"
        n.blend_type = blend
        for sock, v in (("Factor", fac), ("A", a), ("B", b_)):
            if isinstance(v, (float, int)):
                n.inputs[sock].default_value = v
            elif isinstance(v, tuple):
                n.inputs[sock].default_value = v
            else:
                nt.links.new(v, n.inputs[sock])
        return n.outputs["Result"]

    def noise(scale, w, detail=3.0, stretch=(1.0, 1.0, 1.0)):
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = stretch
        nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.noise_dimensions = "4D"
        n.inputs["W"].default_value = w
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])
        return n.outputs["Fac"]

    sky = nt.nodes.new("ShaderNodeValToRGB")
    sky.color_ramp.elements[0].position, sky.color_ramp.elements[1].position = 0.4, 1.0
    sky.color_ramp.elements[0].color, sky.color_ramp.elements[1].color = arch._rgb(low), arch._rgb(top)
    nt.links.new(Z, sky.inputs["Fac"])
    col = sky.outputs["Color"]
    clouds = mm("MULTIPLY", mm("MAXIMUM", mm("SUBTRACT", noise(3.0, seed * 0.37, 5.0, (0.5, 1.0, 2.2)), 0.52), 0.0), 3.0)
    col = mix(mm("MULTIPLY", clouds, mm("GREATER_THAN", Z, 0.5)), col, arch._rgb(low))
    sx, sz = 0.22 + (seed % 5) * 0.14, 0.74
    dx, dz = mm("SUBTRACT", X, sx), mm("MULTIPLY", mm("SUBTRACT", Z, sz), 0.72)
    r = mm("SQRT", mm("ADD", mm("MULTIPLY", dx, dx), mm("MULTIPLY", dz, dz)))
    col = mix(mm("MULTIPLY", mm("MAXIMUM", mm("SUBTRACT", 1.0, mm("DIVIDE", r, 0.2)), 0.0), 0.45), col, arch._rgb(sun))  # the halo
    col = mix(mm("LESS_THAN", r, 0.06), col, arch._rgb(sun))
    far = mm("ADD", mm("MULTIPLY", noise(2.0, seed * 0.11 + 3.0), 0.3), 0.3)
    haze = tuple(0.55 * a + 0.45 * b_ for a, b_ in zip(arch._rgb(land)[:3], arch._rgb(low)[:3])) + (1,)
    col = mix(mm("LESS_THAN", Z, far), col, haze)
    near = mm("ADD", mm("MULTIPLY", noise(1.6, seed * 0.23 + 7.0), 0.32), 0.12)
    shade = mm("MINIMUM", mm("ADD", mm("MULTIPLY", Z, 1.6), 0.35), 1.0)
    ground = mix(mm("SUBTRACT", 1.0, shade), arch._rgb(land), (0.35, 0.35, 0.35, 1.0), "MULTIPLY")
    col = mix(mm("LESS_THAN", Z, near), col, ground)
    col = mix(mm("LESS_THAN", Z, mm("ADD", mm("MULTIPLY", noise(5.0, seed * 0.5), 0.08), 0.05)), col, tuple(v * 0.3 for v in arch._rgb(land)[:3]) + (1,))
    dabs = nt.nodes.new("ShaderNodeTexNoise")  # the paint: dabs a little lighter and darker
    dabs.inputs["Scale"].default_value = 40.0
    nt.links.new(tc.outputs["Object"], dabs.inputs["Vector"])
    br = nt.nodes.new("ShaderNodeValToRGB")
    br.color_ramp.elements[0].color, br.color_ramp.elements[1].color = (0.84, 0.84, 0.84, 1), (1.08, 1.08, 1.08, 1)
    nt.links.new(dabs.outputs["Fac"], br.inputs["Fac"])
    nt.links.new(mix(1.0, col, br.outputs["Color"], "MULTIPLY"), b.inputs["Base Color"])
    bn = nt.nodes.new("ShaderNodeBump")
    bn.inputs["Strength"].default_value = 0.15
    nt.links.new(dabs.outputs["Fac"], bn.inputs["Height"])
    nt.links.new(bn.outputs["Normal"], b.inputs["Normal"])
    return m


GILT = [(0.0, 0.0), (0.0, 0.05), (0.03, 0.1), (0.07, 0.12), (0.1, 0.17), (0.15, 0.19), (0.2, 0.15), (0.23, 0.12), (0.26, 0.14),
        (0.29, 0.1), (0.3, 0.04), (0.3, 0.0)]  # (outward from the picture, out from the wall): a bead, a cove, a rounded rim


def moulding(p, name, cx, cz, w, h, prof, y, material, k=1.0):
    """A moulded frame round a w x h opening (in the wall's plane at y, facing +y), mitred at the corners like a real
    one: the profile swept round the rectangle in one piece."""
    bm = bmesh.new()
    corners = [(1, 1), (-1, 1), (-1, -1), (1, -1)]
    rings = [[bm.verts.new((cx + sx * (w / 2 + o * k), y + d * k, cz + sz * (h / 2 + o * k))) for o, d in prof] for sx, sz in corners]
    n = len(prof)
    for a in range(4):
        r0, r1 = rings[a], rings[(a + 1) % 4]
        for i in range(n):
            j = (i + 1) % n
            try:
                bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
            except ValueError:
                pass
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    _smooth(bm, 35.0)
    return _obj(p, name, bm, material)


def _frame4(p, name, cx, cz, w, h, bar, depth, y, material, bev):
    """A frame of four moulded bars round a w x h opening: top and bottom across, the sides between them."""
    box(p, f"{name}top", (cx, y, cz + h / 2 + bar / 2), (w + 2 * bar, depth, bar), material, bev=bev)
    box(p, f"{name}bottom", (cx, y, cz - h / 2 - bar / 2), (w + 2 * bar, depth, bar), material, bev=bev)
    for sd in (-1, 1):
        box(p, f"{name}{'l' if sd < 0 else 'r'}", (cx + sd * (w / 2 + bar / 2), y, cz), (bar, depth, h), material, bev=bev)


def painting(p, s, c, m, rnd, era=None, **_):
    """A painted landscape in a moulded frame, gilt in an old room, dark wood in a modern one."""
    fr = brass("#B8892E") if era in OLD + PERIOD or not era else wood(dark=True)
    w, h, z = 2.9 * s, 2.1 * s, 5.5 * s
    moulding(p, "frame", 0, z, w, h, GILT, -0.02 * s, fr, k=s)
    box(p, "canvas", (0, 0.03 * s, z), (w + 0.04 * s, 0.06 * s, h + 0.04 * s), _picture(rnd.randint(0, 999), c), bev=0.0)
    box(p, "backing", (0, -0.005 * s, z), (w + 0.5 * s, 0.03 * s, h + 0.5 * s), wood("#3A2A1E", dark=True), bev=0.0)
    return p.done((3.4 * s, 0.4 * s))


def clock(p, s, c, m, rnd, era=None, **_):
    """A wall clock: a turned wooden case, a white dial with its twelve hours, two hands."""
    case = wood(c, dark=True) if era in OLD + PERIOD else paint(c or "#2A2A2E")
    z = 6.5 * s
    face_out = (-math.pi / 2, 0, 0)  # turned parts' z out of the wall (toward +y)
    turn(p, "case", [(0.0, 0.0), (0.95 * s, 0.0), (0.95 * s, 0.12 * s), (0.88 * s, 0.22 * s), (0.79 * s, 0.22 * s), (0.77 * s, 0.13 * s), (0.0, 0.13 * s)],
         (0, -0.02 * s, z), case, seg=32, rot=face_out)
    turn(p, "dial", [(0.0, 0.0), (0.76 * s, 0.0), (0.76 * s, 0.03 * s), (0.0, 0.03 * s)], (0, 0.1 * s, z), paint("#F6F1E4"), seg=32, rot=face_out)
    marks = Blocks()
    for i in range(12):
        a = i * math.tau / 12
        big = i % 3 == 0
        marks.box((math.sin(a) * 0.62 * s, 0.145 * s, z + math.cos(a) * 0.62 * s), (0.05 * s, 0.02 * s, (0.16 if big else 0.09) * s), "#1A1A1A", turn_y=-a)
    marks.part(p, "hours", _attr_mat("marks", 0.5))
    hands = paint("#141414")
    box(p, "hourhand", (0.12 * s, 0.17 * s, z + 0.12 * s), (0.06 * s, 0.02 * s, 0.4 * s), hands, bev=0.0, rot=(0, math.radians(45), 0))
    box(p, "minutehand", (-0.21 * s, 0.19 * s, z + 0.12 * s), (0.04 * s, 0.02 * s, 0.58 * s), hands, bev=0.0, rot=(0, math.radians(-60), 0))
    turn(p, "boss", [(0.0, 0.0), (0.05 * s, 0.0), (0.05 * s, 0.06 * s), (0.0, 0.06 * s)], (0, 0.15 * s, z), brass(), seg=10, rot=face_out)
    return p.done((1.9 * s, 0.4 * s))


def door(p, s, c, m, rnd, era=None, **_):
    """A door on the wall: an architrave round it, a leaf of planks with iron straps in an old house, of raised
    panels in a later one, a knob or a ring, hinges."""
    trim = wood(dark=True) if era in OLD + PERIOD else paint("#EDE8DE")
    leaf = _main(m, c or ("#5A3A22" if era in OLD else "#4A2E1E" if era in PERIOD else "#F2EEE6"))
    if not m and era not in OLD + PERIOD:
        leaf = paint(c or "#F2EEE6")
    for sd in (-1, 1):
        box(p, f"casing{'l' if sd < 0 else 'r'}", (sd * 1.83 * s, 0.06 * s, 3.72 * s), (0.34 * s, 0.22 * s, 7.44 * s), trim, bev=0.04 * s)
    box(p, "head", (0, 0.07 * s, 7.6 * s), (4.0 * s, 0.24 * s, 0.36 * s), trim, bev=0.04 * s)
    box(p, "leaf", (0, 0.02 * s, 3.72 * s), (3.3 * s, 0.14 * s, 7.44 * s), leaf, bev=0.01 * s)
    if era in OLD:
        planks = Blocks()
        n = 6
        for k in range(n):
            x = -1.65 * s + (k + 0.5) * 3.3 * s / n
            planks.box((x, 0.1 * s, 3.72 * s), (3.3 * s / n - 0.04 * s, 0.04 * s, 7.3 * s), rnd.choice(["#5A3A22", "#62402A", "#543620"]), 0.01 * s)
        planks.part(p, "planks", _attr_mat("planks", 0.7))
        fe = iron()
        for k, zz in enumerate((1.3, 6.0)):
            box(p, f"strap{k}", (-0.3 * s, 0.14 * s, zz * s), (2.6 * s, 0.03 * s, 0.22 * s), fe, bev=0.01 * s)
        path(p, "ring", [(1.15 * s, 0.17 * s, 3.6 * s), (1.3 * s, 0.17 * s, 3.4 * s), (1.15 * s, 0.17 * s, 3.2 * s), (1.0 * s, 0.17 * s, 3.4 * s),
                         (1.15 * s, 0.17 * s, 3.6 * s)], 0.035 * s, fe, seg=8)
    else:
        for r, (z0, z1) in enumerate(((0.55, 3.2), (3.75, 6.95))):
            for k, x in enumerate((-0.72, 0.72)):
                box(p, f"panel{r}{k}", (x * s, 0.115 * s, (z0 + z1) / 2 * s), (1.0 * s, 0.05 * s, (z1 - z0) * s), leaf, bev=0.06 * s)
        box(p, "plate", (1.42 * s, 0.1 * s, 3.4 * s), (0.2 * s, 0.03 * s, 0.7 * s), brass(), bev=0.02 * s)  # on the stile, clear of the panels
        _knob(p, "knob", (1.42 * s, 0.11 * s, 3.45 * s), 0.1 * s, brass())
    for k, zz in enumerate((0.9, 6.5)):
        box(p, f"hinge{k}", (-1.62 * s, 0.1 * s, zz * s), (0.1 * s, 0.05 * s, 0.5 * s), iron(), bev=0.01 * s)
    return p.done((4.0 * s, 0.5 * s))


def window(p, s, c, m, rnd, era=None, night=False, **_):
    """A window on the wall: the sky seen through glazing bars in a painted frame, a sill under it."""
    import rooms
    fr = paint(c or "#F2EEE6") if era not in ("ancient", "medieval") else wood(dark=True)
    w, h, z = 3.6 * s, 4.0 * s, 4.6 * s
    box(p, "view", (0, 0.025 * s, z), (w + 0.1 * s, 0.04 * s, h + 0.1 * s), rooms.sky_view("night" if night else "day"), bev=0.0)  # off the frame's back
    _frame4(p, "frame", 0, z, w, h, 0.3 * s, 0.26 * s, 0.13 * s, fr, 0.04 * s)
    rows = 3 if era in OLD + PERIOD or not era else 1
    box(p, "barv", (0, 0.12 * s, z), (0.08 * s, 0.09 * s, h), fr, bev=0.01 * s)
    for j in range(1, rows):
        box(p, f"barh{j}", (0, 0.12 * s, z - h / 2 + h * j / rows), (w, 0.07 * s, 0.08 * s), fr, bev=0.01 * s)
    box(p, "glass", (0, 0.04 * s, z), (w, 0.01 * s, h), arch.mat("pane", "#D0DCE2"), bev=0.0)  # clear of the bars
    box(p, "sill", (0, 0.3 * s, z - h / 2 - 0.39 * s), (4.6 * s, 0.6 * s, 0.18 * s), fr, bev=0.04 * s)
    return p.done((4.6 * s, 0.8 * s))


# ----------------------------------------------------------------------------- on the floor

def _rug_mat(c, seed, plain):
    """A woven rug: a field with a medallion, a dark border with a light guard stripe each side (a plain rug: a border
    only), and the wool's speckle."""
    c = c or "#8E2F3A"
    name = f"furn_rug_{c.lstrip('#')}_{'p' if plain else 'm'}"
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.95
    b.inputs["Sheen Weight"].default_value = 0.5
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    X, Y = sep.outputs["X"], sep.outputs["Y"]
    ex = arch._math(nt, "MINIMUM", X, arch._math(nt, "SUBTRACT", 1.0, X))
    ey = arch._math(nt, "MULTIPLY", arch._math(nt, "MINIMUM", Y, arch._math(nt, "SUBTRACT", 1.0, Y)), 0.68)  # its proportions
    edge = arch._math(nt, "MINIMUM", ex, ey)
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "CONSTANT"
    els = ramp.color_ramp.elements
    dark = tuple(v * 0.35 for v in arch._rgb(c)[:3]) + (1,)
    cream = arch._rgb("#E6D8B8")
    els[0].position, els[0].color = 0.0, dark
    els[1].position, els[1].color = 0.02, cream
    for pos, col in ((0.03, dark), (0.085, cream), (0.095, arch._rgb(c))):
        e = els.new(pos)
        e.color = col
    nt.links.new(edge, ramp.inputs["Fac"])
    col = ramp.outputs["Color"]
    if not plain:  # a medallion in the middle
        dx = arch._math(nt, "SUBTRACT", X, 0.5)
        dy = arch._math(nt, "MULTIPLY", arch._math(nt, "SUBTRACT", Y, 0.5), 0.68)
        rr = arch._math(nt, "ADD", arch._math(nt, "ABSOLUTE", dx), arch._math(nt, "ABSOLUTE", dy))  # a diamond
        med = nt.nodes.new("ShaderNodeValToRGB")
        med.color_ramp.interpolation = "CONSTANT"
        me = med.color_ramp.elements
        me[0].position, me[0].color = 0.0, arch._rgb("#1E2A4A")
        me[1].position, me[1].color = 0.1, cream
        e = me.new(0.13)
        e.color = (0, 0, 0, 0)
        nt.links.new(rr, med.inputs["Fac"])
        mm = nt.nodes.new("ShaderNodeMix")
        mm.data_type = "RGBA"
        nt.links.new(med.outputs["Alpha"], mm.inputs["Factor"])
        nt.links.new(col, mm.inputs["A"])
        nt.links.new(med.outputs["Color"], mm.inputs["B"])
        col = mm.outputs["Result"]
    wool = nt.nodes.new("ShaderNodeTexNoise")
    wool.inputs["Scale"].default_value = 160.0
    nt.links.new(tc.outputs["Object"], wool.inputs["Vector"])
    wr = nt.nodes.new("ShaderNodeValToRGB")
    wr.color_ramp.elements[0].color, wr.color_ramp.elements[1].color = (0.75, 0.75, 0.75, 1), (1.1, 1.1, 1.1, 1)
    nt.links.new(wool.outputs["Fac"], wr.inputs["Fac"])
    fin = nt.nodes.new("ShaderNodeMix")
    fin.data_type = "RGBA"
    fin.blend_type = "MULTIPLY"
    fin.inputs["Factor"].default_value = 1.0
    nt.links.new(col, fin.inputs["A"])
    nt.links.new(wr.outputs["Color"], fin.inputs["B"])
    nt.links.new(fin.outputs["Result"], b.inputs["Base Color"])
    bn = nt.nodes.new("ShaderNodeBump")
    bn.inputs["Strength"].default_value = 0.3
    nt.links.new(wool.outputs["Fac"], bn.inputs["Height"])
    nt.links.new(bn.outputs["Normal"], b.inputs["Normal"])
    return m


def rug(p, s, c, m, rnd, era=None, **_):
    """A rug: woven with a border (and a medallion, but in a modern room), a fringe at each end. Its parts are named
    as a rug: feet and furniture legs may press into it."""
    W, D = 6.0 * s, 4.1 * s
    c = c or rnd.choice(["#7A1E28", "#1E2E5A", "#2E4A32", "#8A5A1E", "#5A2A4A", "#8E2F3A"])
    box(p, "rug", (0, 0, 0.025 * s), (W, D, 0.05 * s), _rug_mat(c, rnd.randint(0, 99), plain=era not in OLD + PERIOD and era is not None), bev=0.012 * s)
    fringe = Blocks()
    for sd in (-1, 1):
        for k in range(36):
            y = -D / 2 + (k + 0.5) * D / 36
            fringe.box((sd * (W / 2 + 0.12 * s), y, 0.012 * s), (0.26 * s, 0.035 * s, 0.024 * s), "#E6D8B8")
    fringe.part(p, "rugfringe", _attr_mat("fringe", 0.9))
    return p.done((6.4 * s, 6.4 * s))


def plant_pot(p, s, c, m, rnd, era=None, **_):
    """A house plant: a glazed pot with a rim, soil, stems curving up and out, broad leaves along them."""
    pot = _shader("glaze", c or rnd.choice(["#B85A3A", "#E8E2D6", "#3A5A6A", "#2A2A2E"]), 0.25) if era not in OLD else mat("brick", c or "#A05A3A")
    turn(p, "pot", [(0.0, 0.0), (0.52 * s, 0.0), (0.56 * s, 0.06 * s), (0.72 * s, 1.15 * s), (0.8 * s, 1.18 * s), (0.8 * s, 1.32 * s),
                    (0.7 * s, 1.32 * s), (0.66 * s, 1.2 * s), (0.0, 1.2 * s)], (0, 0, 0), pot, seg=24)
    turn(p, "soil", [(0.0, 0.0), (0.68 * s, 0.0), (0.68 * s, 0.05 * s), (0.0, 0.07 * s)], (0, 0, 1.14 * s), mat("soil", "#3A2A1E"), seg=20)
    stem = _shader("stem", "#4A5A2E", 0.7)
    spots = []
    for i in range(7):
        a = i * math.tau / 7 + rnd.uniform(-0.3, 0.3)
        reach, h = rnd.uniform(0.5, 1.0) * s, rnd.uniform(1.2, 2.2) * s
        d = Vector((math.cos(a), math.sin(a), 0.0))
        pts = [Vector((0, 0, (1.0 + 0.013 * i) * s)) + d * 0.1 * s, Vector((0, 0, 1.15 * s + h * 0.45)) + d * reach * 0.35,  # rooted in the soil
               Vector((0, 0, 1.15 * s + h * 0.85)) + d * reach * 0.8, Vector((0, 0, 1.15 * s + h)) + d * reach]
        path(p, f"stem{i}", pts, [0.035 * s, 0.03 * s, 0.022 * s, 0.015 * s], stem, seg=6)
        for k in range(8):
            t = 0.3 + 0.7 * k / 7
            q = pts[1].lerp(pts[2], t) if t < 0.8 else pts[2].lerp(pts[3], (t - 0.8) / 0.2)
            n = (d * 0.6 + Vector((0, 0, 0.8)) + Vector((rnd.uniform(-0.4, 0.4), rnd.uniform(-0.4, 0.4), 0))).normalized()
            spots.append((q / M + n * 0.04, n, rnd))
    leaves = arch._leaves(f"{p.name}_leaves", p.col, spots, base="#3E6A2E", size=(0.16, 0.26))
    p.parts.append(centre(leaves))
    return p.done((2.0 * s, 2.0 * s))


def bin_(p, s, c, m, rnd, era=None, indoor=False, **kw):
    """A bin: in a room a waste-paper basket (woven in an old room, painted steel in a modern one); outdoors the street
    bin."""
    if not indoor:
        import street_props
        return street_props.bin_(p, s, c, m, rnd, **kw)
    side = wood("#8A6A3A") if era in OLD + PERIOD else paint(c or "#5A6068")
    turn(p, "basket", [(0.42 * s, 0.0), (0.5 * s, 1.25 * s), (0.52 * s, 1.3 * s)], (0, 0, 0), side, seg=24, cap=False)
    turn(p, "bottom", [(0.0, 0.0), (0.43 * s, 0.0), (0.43 * s, 0.04 * s), (0.0, 0.04 * s)], (0, 0, 0), side, seg=24)
    turn(p, "paper", [(0.0, 0.0), (0.3 * s, 0.0), (0.36 * s, 0.25 * s), (0.2 * s, 0.4 * s), (0.0, 0.45 * s)], (0.05 * s, 0.02 * s, 0.04 * s), paint("#EEEAE0"), seg=9)
    return p.done((1.2 * s, 1.2 * s))


MAKERS = {"plant-pot": plant_pot, "bin": bin_, "table": table, "coffee-table": coffee_table, "chair": chair, "stool": stool, "sofa": sofa, "armchair": armchair, "throne": throne,
          "bed": bed, "cabinet": cabinet, "dresser": dresser, "wardrobe": wardrobe, "filing-cabinet": filing_cabinet, "bookshelf": bookshelf,
          "desk": desk, "counter": counter, "shop-shelf": shop_shelf, "chest": chest, "candle": candle, "lamp": lamp, "chandelier": chandelier,
          "fireplace": fireplace, "painting": painting, "clock": clock, "door": door, "window": window, "rug": rug}
ERA_AWARE = set(MAKERS)  # every one is made in the place's era


def register_kit():
    import kit
    kit.MAKERS.update(MAKERS)
    kit.REAL_PROPS = True
    kit.ERA_AWARE = getattr(kit, "ERA_AWARE", set()) | ERA_AWARE
