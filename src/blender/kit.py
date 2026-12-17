"""The building kit for scene plans (assets/kit.json, docs/11-scene-plans.md): materials and object makers.

Every maker builds one thing from bevelled Roblox-style parts at the origin, front facing +Y, standing on z = 0,
and returns a Built (its root, parts, lights, footprint and, for seats, where someone sits). Anything the kit
doesn't have is a 'custom' object assembled from basic shapes the scene plan lists. The AI never writes code:
it only names makers, materials, colours and sizes. Parts of one thing share a name prefix ("throne0_seat"),
so the visual check lets them interlock but never lets two things overlap."""

import math
import random

import bmesh
import bpy
from mathutils import Euler, Vector

from common import box, cone, cylinder, fabric, glass, material, plastic, rgb, sphere, wallpaper, wood, _bump, _coords, _ramp
import outdoor as K


# ----------------------------------------------------------------------------- colours and materials

def shade(hex_color, f):
    """Lighter (f > 1) or darker (f < 1) version of a colour."""
    h = hex_color.lstrip("#")
    c = [int(h[i:i + 2], 16) for i in (0, 2, 4)]
    c = [max(0, min(255, int(v * f if f < 1 else v + (255 - v) * (f - 1)))) for v in c]
    return "#%02X%02X%02X" % tuple(c)


DEFAULT = {"wood": "#9A6B3F", "dark-wood": "#4E3221", "stone": "#8F8A82", "brick": "#9E4B36", "marble": "#E9E4DA",
           "tile": "#D8D4CC", "carpet": "#8E2F3A", "concrete": "#9A9A96", "metal": "#A8ADB4", "plaster": "#E6DDCB",
           "wallpaper": "#D9C7A6", "glass": "#CFE4F2", "gold": "#D4AF37", "grass": "#5FAF4A", "sand": "#E2C48C",
           "dirt": "#8A6A48", "snow": "#F4F7FA", "mud": "#5E4630", "cobblestone": "#8C8478", "asphalt": "#3C3E42",
           "water": "#2F7FB8", "fabric": "#7A4AA0", "plastic": "#D04A3A"}
_MATS = {}


def _nodes_mat(name, base, rough):
    m = material(name, base, rough)
    nt = m.node_tree
    return m, nt, nt.nodes["Principled BSDF"]


def _brick(name, color, mortar, scale=1.0, tiles=False):
    m, nt, b = _nodes_mat(name, color, 0.85)
    tex = nt.nodes.new("ShaderNodeTexBrick")
    tex.offset = 0.0 if tiles else 0.5
    tex.inputs["Scale"].default_value = 1.0
    tex.inputs["Mortar Size"].default_value = 0.025 if tiles else 0.035
    tex.inputs["Brick Width"].default_value = 1.0 if tiles else 0.9
    tex.inputs["Row Height"].default_value = 1.0 if tiles else 0.35
    tex.inputs["Color1"].default_value = rgb(color)
    tex.inputs["Color2"].default_value = rgb(shade(color, 0.82))
    tex.inputs["Mortar"].default_value = rgb(mortar)
    # the brick pattern is flat (x, y): upright faces use (x + y, z), so walls get courses, not vertical stripes
    co = _coords(nt, (scale * 0.6,) * 3)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(co, sep.inputs[0])
    xy = nt.nodes.new("ShaderNodeMath")
    xy.operation = "ADD"
    nt.links.new(sep.outputs["X"], xy.inputs[0])
    nt.links.new(sep.outputs["Y"], xy.inputs[1])
    wall_v = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(xy.outputs[0], wall_v.inputs["X"])
    nt.links.new(sep.outputs["Z"], wall_v.inputs["Y"])
    geo = nt.nodes.new("ShaderNodeNewGeometry")  # the face's true direction (smoothed normals bend near the edges)
    nsep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["True Normal"], nsep.inputs[0])
    up = nt.nodes.new("ShaderNodeMath")
    up.operation = "ABSOLUTE"
    nt.links.new(nsep.outputs["Z"], up.inputs[0])
    flat = nt.nodes.new("ShaderNodeMath")
    flat.operation = "GREATER_THAN"
    flat.inputs[1].default_value = 0.5
    nt.links.new(up.outputs[0], flat.inputs[0])
    pick = nt.nodes.new("ShaderNodeMix")
    pick.data_type = "VECTOR"
    nt.links.new(flat.outputs[0], pick.inputs["Factor"])
    nt.links.new(wall_v.outputs[0], pick.inputs[4])  # A (Vector)
    nt.links.new(co, pick.inputs[5])  # B (Vector)
    nt.links.new(pick.outputs[1], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(_bump(nt, tex.outputs["Fac"], 0.25, 0.03), b.inputs["Normal"])
    if tiles:
        b.inputs["Roughness"].default_value = 0.3
    return m


def _marble(name, color):
    m, nt, b = _nodes_mat(name, color, 0.25)
    nz = nt.nodes.new("ShaderNodeTexWave")
    nz.inputs["Scale"].default_value = 0.6
    nz.inputs["Distortion"].default_value = 12.0
    nz.inputs["Detail"].default_value = 6.0
    nt.links.new(_coords(nt, (0.4, 0.4, 0.4)), nz.inputs["Vector"])
    nt.links.new(_ramp(nt, nz.outputs["Fac"], shade(color, 0.86), color, (0.0, 0.12)), b.inputs["Base Color"])  # faint veins
    return m


def _noisy(name, color, rough, scale=2.0, bump=0.2, metallic=0.0):
    m, nt, b = _nodes_mat(name, color, rough)
    b.inputs["Metallic"].default_value = metallic
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = 6.0
    nt.links.new(_coords(nt), nz.inputs["Vector"])
    nt.links.new(_ramp(nt, nz.outputs["Fac"], shade(color, 0.8), shade(color, 1.08), (0.3, 0.7)), b.inputs["Base Color"])
    nt.links.new(_bump(nt, nz.outputs["Fac"], bump, 0.03), b.inputs["Normal"])
    return m


def _cobbles(name, color):
    m, nt, b = _nodes_mat(name, color, 0.85)
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = "DISTANCE_TO_EDGE"
    vor.inputs["Scale"].default_value = 1.4
    nt.links.new(_coords(nt), vor.inputs["Vector"])
    nt.links.new(_ramp(nt, vor.outputs["Distance"], shade(color, 0.45), color, (0.02, 0.09)), b.inputs["Base Color"])
    nt.links.new(_bump(nt, vor.outputs["Distance"], 0.5, 0.05), b.inputs["Normal"])
    return m


def _water(name, color):
    m, nt, b = _nodes_mat(name, color, 0.04)
    b.inputs["Coat Weight"].default_value = 0.6
    nz = nt.nodes.new("ShaderNodeTexWave")
    nz.inputs["Scale"].default_value = 0.8
    nz.inputs["Distortion"].default_value = 4.0
    nt.links.new(_coords(nt), nz.inputs["Vector"])
    nt.links.new(_bump(nt, nz.outputs["Fac"], 0.12, 0.05), b.inputs["Normal"])
    return m


def mat(kind, color=None):
    """A material by kit name and colour (cached: the same pair is one material)."""
    kind = kind if kind in DEFAULT else "plastic"
    color = color if isinstance(color, str) and color.startswith("#") and len(color) == 7 else DEFAULT[kind]
    key = (kind, color)
    if key in _MATS:
        return _MATS[key]
    n = f"kit_{kind}_{color[1:]}"
    if kind in ("wood", "dark-wood"):
        m = wood(n, color, shade(color, 0.62), 0.55, "Y", 0.7)
    elif kind == "stone":
        m = K.rock_mat(n, color, shade(color, 0.6))
    elif kind == "brick":
        m = _brick(n, color, "#CFC6B6")
    elif kind == "tile":
        m = _brick(n, color, shade(color, 0.7), 0.8, tiles=True)
    elif kind == "marble":
        m = _marble(n, color)
    elif kind in ("carpet", "fabric"):
        m = fabric(n, color)
    elif kind == "concrete":
        m = _noisy(n, color, 0.9, 3.0, 0.15)
    elif kind == "asphalt":
        m = _noisy(n, color, 0.9, 9.0, 0.25)
    elif kind == "metal":
        m = _noisy(n, color, 0.3, 4.0, 0.05, metallic=0.85)
    elif kind == "gold":
        m = _noisy(n, color, 0.22, 3.0, 0.03, metallic=1.0)
    elif kind == "plaster":
        m = _noisy(n, color, 0.92, 1.5, 0.08)
    elif kind == "wallpaper":
        m = wallpaper(n, color, shade(color, 0.9), shade(color, 0.7))
    elif kind == "glass":
        m = glass(n, color)
    elif kind in ("grass", "sand", "dirt", "snow", "mud"):
        m = K.ground_mat(n, color, shade(color, 0.7), scale=0.4, bump=0.35)
    elif kind == "cobblestone":
        m = _cobbles(n, color)
    elif kind == "water":
        m = _water(n, color)
    else:
        m = plastic(n, color)
    _MATS[key] = m
    return m


def glow(color, strength=6.0):
    key = ("glow", color, strength)
    if key not in _MATS:
        _MATS[key] = material(f"kit_glow_{color[1:]}_{int(strength)}", color, 0.4, emission=color, strength=strength)
    return _MATS[key]


# ----------------------------------------------------------------------------- building parts

class Built:
    """seat: (x across, y of the seat's front edge, z of its top[, turn]) for sitters. Without turn the sitter faces the
    thing's +Y; with turn (radians) the frame is turned first (math.pi: they face -Y, toward a table or desk behind the
    seat), and x and y are measured in that turned frame."""

    def __init__(self, root, parts, lights, foot, seat=None, kind=""):
        self.root, self.parts, self.lights, self.foot, self.seat, self.kind = root, parts, lights, foot, seat, kind
        self.lie = None  # beds: (x, y of the head end, z of the mattress top) in the thing's own frame, for sleepers


class Parts:
    """Collects the parts of one thing; every part name starts with the thing's name (one assembly)."""

    def __init__(self, name, col):
        self.name, self.col, self.parts, self.lights = name, col, [], []

    def _add(self, ob):
        self.parts.append(ob)
        return ob

    def box(self, part, size, at, m, bevel=None, rot=(0, 0, 0)):
        bev = min(0.12, min(size) * 0.3) if bevel is None else bevel
        return self._add(box(f"{self.name}_{part}", size, at, m, self.col, bev, rot))

    def cyl(self, part, r, h, at, m, rot=(0, 0, 0), verts=24):
        return self._add(cylinder(f"{self.name}_{part}", r, h, at, m, self.col, rot, verts))

    def cone(self, part, r1, r2, h, at, m, rot=(0, 0, 0), verts=24):
        return self._add(cone(f"{self.name}_{part}", r1, r2, h, at, m, self.col, rot, verts))

    def sph(self, part, r, at, m, scale=(1, 1, 1), seg=16):
        return self._add(sphere(f"{self.name}_{part}", r, at, m, self.col, scale, seg))

    def wedge(self, part, size, at, m, rot=(0, 0, 0)):
        """A ramp: full height at the back (-Y), zero at the front (+Y)."""
        sx, sy, sz = size

        def build(bm):
            v = [bm.verts.new(p) for p in ((-sx / 2, -sy / 2, -sz / 2), (sx / 2, -sy / 2, -sz / 2), (sx / 2, sy / 2, -sz / 2),
                                           (-sx / 2, sy / 2, -sz / 2), (-sx / 2, -sy / 2, sz / 2), (sx / 2, -sy / 2, sz / 2))]
            for f in ((0, 3, 2, 1), (0, 1, 5, 4), (1, 2, 5), (0, 4, 3), (3, 4, 5, 2)):
                bm.faces.new([v[i] for i in f])
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        ob = K._mesh(f"{self.name}_{part}", self.col, m, build)
        ob.location, ob.rotation_euler = at, rot
        for p in ob.data.polygons:
            p.use_smooth = False
        return self._add(ob)

    def light(self, at, energy, color, size=0.3):
        ld = bpy.data.lights.new(f"{self.name}_light", "POINT")
        ld.energy, ld.color, ld.shadow_soft_size = energy, rgb(color)[:3], size
        try:
            ld.use_custom_distance, ld.cutoff_distance = True, 40.0  # light from one place never reaches another
        except AttributeError:
            pass
        ob = bpy.data.objects.new(f"{self.name}_light", ld)
        ob.location = at
        self.col.objects.link(ob)
        self.lights.append(ob)
        return ob

    def done(self, foot, seat=None, kind=""):
        root = bpy.data.objects.new(self.name, None)
        root.empty_display_size = 0.5
        self.col.objects.link(root)
        for ob in self.parts:  # 4.2 cm bigger: parts that touch or nearly touch now overlap, no two faces lie on each other
            # (an odd amount on purpose: a round number would close the small round gaps between parts into exact contact)
            ob.scale = tuple(v * (1 + 0.042 / max(dim, 0.042)) for v, dim in zip(ob.scale, ob.dimensions))
        # the footprint is at least what the parts really cover (a tree's leaves spread wider than its trunk): placing
        # things by a guessed size let neighbours grow into each other (visual check, 2026-11-30)
        reach_x = reach_y = 0.0
        for ob in self.parts:
            m = ob.matrix_basis if ob.parent is None else ob.parent.matrix_basis @ ob.matrix_basis
            for corner in ob.bound_box:
                w = m @ Vector(corner)
                reach_x, reach_y = max(reach_x, abs(w.x)), max(reach_y, abs(w.y))
        foot = (max(foot[0], 2 * reach_x), max(foot[1], 2 * reach_y))
        for ob in self.parts + self.lights:
            ob.parent = root
        return Built(root, self.parts, self.lights, foot, seat, kind)


# ----------------------------------------------------------------------------- the makers
# p: Parts; s: size factor; c: main colour (or None); m: main material name; rnd: random.Random(seed)

def _flame(p, at, s, light=60.0):
    p.cone("flame", 0.12 * s, 0.0, 0.42 * s, (at[0], at[1], at[2] + 0.2 * s), glow("#FFB347", 14.0))
    p.light((at[0], at[1], at[2] + 0.5 * s), light * s * s, "#FFB060", 0.15)


def throne(p, s, c, m, rnd):
    g = mat(m or "gold", c or "#C9A227")
    cush = mat("fabric", "#8E1F2E")
    # wide enough for a Roblox avatar with its arms (about 4 studs) between the armrests
    p.box("base", (5.2 * s, 3.4 * s, 1.5 * s), (0, 0, 0.75 * s), mat("stone", "#7E776E"))
    p.box("seat", (4.6 * s, 3.0 * s, 0.7 * s), (0, 0.05 * s, 1.85 * s), g)
    p.box("cushion", (4.0 * s, 2.5 * s, 0.32 * s), (0, 0.15 * s, 2.34 * s), cush, 0.12)
    p.box("back", (4.6 * s, 0.6 * s, 4.6 * s), (0, -1.25 * s, 4.25 * s), g)
    p.box("backpad", (3.8 * s, 0.25 * s, 3.4 * s), (0, -0.82 * s, 4.2 * s), cush, 0.1)
    for sd in (-1, 1):
        p.box(f"arm{sd}", (0.5 * s, 2.6 * s, 0.5 * s), (sd * 2.45 * s, 0.1 * s, 3.0 * s), g)
        p.sph(f"knob{sd}", 0.32 * s, (sd * 2.45 * s, 1.35 * s, 3.05 * s), g)
        p.cone(f"spire{sd}", 0.3 * s, 0.0, 1.2 * s, (sd * 2.0 * s, -1.25 * s, 7.1 * s), g)
    p.sph("crest", 0.45 * s, (0, -1.25 * s, 6.85 * s), mat("gold", "#E8C547"))
    return p.done((5.4 * s, 3.6 * s), seat=(0, 1.58 * s, 2.5 * s))


def chair(p, s, c, m, rnd):
    w = mat(m or "wood", c)
    p.box("seat", (1.9 * s, 1.9 * s, 0.25 * s), (0, 0, 1.85 * s), w)
    for i, (x, y) in enumerate(((-0.8, -0.8), (0.8, -0.8), (-0.8, 0.8), (0.8, 0.8))):
        p.box(f"leg{i}", (0.22 * s, 0.22 * s, 1.72 * s), (x * s, y * s, 0.86 * s), w, 0.04)
    p.box("back", (1.9 * s, 0.22 * s, 2.0 * s), (0, -0.86 * s, 3.0 * s), w)
    return p.done((2.1 * s, 2.1 * s), seat=(0, 0.97 * s, 1.98 * s))


def bench(p, s, c, m, rnd, back=False):
    w = mat(m or "wood", c)
    p.box("seat", (6.0 * s, 1.7 * s, 0.3 * s), (0, 0, 1.85 * s), w)
    for x in (-2.5, 2.5):
        p.box(f"leg{int(x)}", (0.35 * s, 1.4 * s, 1.7 * s), (x * s, 0, 0.85 * s), w, 0.05)
    if back:
        p.box("back", (6.0 * s, 0.25 * s, 2.0 * s), (0, -0.78 * s, 3.05 * s), w)
    return p.done((6.2 * s, 1.9 * s), seat=(0, 0.87 * s, 2.0 * s))


def pew(p, s, c, m, rnd):
    return bench(p, s, c, m or "dark-wood", rnd, back=True)


def stool(p, s, c, m, rnd):
    w = mat(m or "wood", c)
    p.cyl("seat", 0.85 * s, 0.25 * s, (0, 0, 1.9 * s), w)
    for i in range(3):
        a = i * math.tau / 3
        p.cyl(f"leg{i}", 0.1 * s, 1.8 * s, (math.cos(a) * 0.55 * s, math.sin(a) * 0.55 * s, 0.9 * s), w, verts=10)
    return p.done((1.8 * s, 1.8 * s), seat=(0, 0.87 * s, 2.03 * s))


def sofa(p, s, c, m, rnd):
    f = mat(m or "fabric", c or "#5B6E8C")
    p.box("base", (6.0 * s, 2.6 * s, 1.4 * s), (0, 0, 0.75 * s), f, 0.2)
    p.box("cushion", (4.8 * s, 2.2 * s, 0.5 * s), (0, 0.15 * s, 1.68 * s), f, 0.2)
    p.box("back", (6.0 * s, 0.8 * s, 2.0 * s), (0, -1.0 * s, 2.3 * s), f, 0.25)
    for sd in (-1, 1):
        p.box(f"arm{sd}", (0.62 * s, 2.5 * s, 1.1 * s), (sd * 2.72 * s, 0.03 * s, 1.92 * s), f, 0.25)
    return p.done((6.2 * s, 2.8 * s), seat=(0, 1.32 * s, 1.95 * s))


def table(p, s, c, m, rnd):
    w = mat(m or "wood", c)
    p.box("top", (5.0 * s, 3.0 * s, 0.3 * s), (0, 0, 2.75 * s), w)
    for i, (x, y) in enumerate(((-2.1, -1.1), (2.1, -1.1), (-2.1, 1.1), (2.1, 1.1))):
        p.box(f"leg{i}", (0.3 * s, 0.3 * s, 2.58 * s), (x * s, y * s, 1.29 * s), w, 0.05)
    return p.done((5.2 * s, 3.2 * s))


def desk(p, s, c, m, rnd):
    w = mat(m or "wood", c)
    p.box("top", (5.0 * s, 2.6 * s, 0.3 * s), (0, 0, 2.75 * s), w)
    p.box("drawers", (1.6 * s, 2.3 * s, 2.55 * s), (1.6 * s, 0, 1.3 * s), w)
    p.box("leg", (0.3 * s, 2.3 * s, 2.58 * s), (-2.2 * s, 0, 1.29 * s), w, 0.05)
    for i in range(3):
        p.box(f"knob{i}", (0.3 * s, 0.14 * s, 0.14 * s), (1.6 * s, 1.2 * s, (0.5 + i * 0.8) * s), mat("gold"), 0.04)
    return p.done((5.2 * s, 2.8 * s))


def counter(p, s, c, m, rnd):
    w = mat(m or "wood", c or "#B98F5E")
    p.box("body", (7.0 * s, 2.2 * s, 2.9 * s), (0, 0, 1.45 * s), w)
    p.box("top", (7.3 * s, 2.5 * s, 0.25 * s), (0, 0.05 * s, 3.02 * s), mat("marble", "#EDEAE4"))
    return p.done((7.4 * s, 2.6 * s))


def bed(p, s, c, m, rnd):
    w = mat(m or "wood", c)
    p.box("frame", (4.2 * s, 7.0 * s, 1.2 * s), (0, 0, 0.6 * s), w)
    p.box("headboard", (4.4 * s, 0.4 * s, 3.4 * s), (0, -3.42 * s, 1.72 * s), w)
    p.box("mattress", (3.8 * s, 6.4 * s, 0.7 * s), (0, 0.2 * s, 1.5 * s), mat("fabric", "#F2EFE8"), 0.2)
    p.box("blanket", (4.0 * s, 4.2 * s, 0.3 * s), (0, 1.2 * s, 1.95 * s), mat("fabric", shade(c or "#4A6FB5", 1.0)), 0.15)
    p.box("pillow", (2.6 * s, 1.2 * s, 0.5 * s), (0, -2.4 * s, 2.0 * s), mat("fabric", "#FFFFFF"), 0.22)
    return p.done((4.4 * s, 7.2 * s))


def bookshelf(p, s, c, m, rnd):
    w = mat(m or "dark-wood", c)
    p.box("back", (3.9 * s, 0.15 * s, 6.85 * s), (0, -0.5 * s, 3.47 * s), w, 0.04)
    for sd in (-1, 1):
        p.box(f"side{sd}", (0.25 * s, 1.3 * s, 7.0 * s), (sd * 2.0 * s, 0, 3.5 * s), w, 0.05)
    cols = ["#B23A3A", "#2F6DB5", "#3E8E4E", "#D9A43A", "#6B3FA0", "#E8E1D0"]
    for k in range(4):
        z = (0.15 + k * 1.75) * s
        p.box(f"shelf{k}", (3.7 * s, 1.15 * s, 0.18 * s), (0, 0.02 * s, z + 0.09 * s), w, 0.03)
        x = -1.7 * s
        j = 0
        while x < 1.5 * s:
            bw = rnd.uniform(0.18, 0.32) * s
            bh = rnd.uniform(0.9, 1.35) * s
            p.box(f"book{k}x{j}", (bw - 0.06 * s, 0.85 * s, bh), (x + bw / 2, 0.05 * s, z + 0.19 * s + bh / 2), mat("plastic", cols[(j + k) % len(cols)]), 0.02)
            x += bw
            j += 1
    return p.done((4.4 * s, 1.4 * s))


def cabinet(p, s, c, m, rnd):
    w = mat(m or "wood", c)
    p.box("body", (3.6 * s, 1.6 * s, 4.2 * s), (0, 0, 2.1 * s), w)
    for sd in (-1, 1):
        p.box(f"door{sd}", (1.6 * s, 0.12 * s, 3.8 * s), (sd * 0.85 * s, 0.82 * s, 2.1 * s), mat(m or "wood", shade(c or DEFAULT["wood"], 1.1)), 0.04)
        p.sph(f"knob{sd}", 0.11 * s, (sd * 0.25 * s, 0.95 * s, 2.3 * s), mat("gold"))
    return p.done((3.8 * s, 1.9 * s))


def door(p, s, c, m, rnd):
    w = mat(m or "wood", c or "#7A4E2E")
    trim = mat(m or "wood", shade(c or "#7A4E2E", 0.7))
    p.box("frame", (4.0 * s, 0.4 * s, 7.6 * s), (0, 0, 3.8 * s), trim, 0.06)
    p.box("panel", (3.3 * s, 0.3 * s, 7.1 * s), (0, 0.12 * s, 3.56 * s), w, 0.05)
    p.sph("knob", 0.16 * s, (1.2 * s, 0.38 * s, 3.4 * s), mat("gold"))
    return p.done((4.0 * s, 0.5 * s))


def window(p, s, c, m, rnd, night=False):
    fr = mat(m or "wood", c or "#F2EEE6")
    p.box("frame", (4.2 * s, 0.35 * s, 4.6 * s), (0, 0, 4.6 * s), fr, 0.06)
    sky = "#2A3A6A" if night else "#BFDDF5"
    p.box("pane", (3.6 * s, 0.1 * s, 4.0 * s), (0, 0.15 * s, 4.6 * s), material(f"{p.name}_sky", sky, 0.1, emission=sky, strength=0.6 if night else 2.2), 0.0)
    p.box("bar_v", (0.14 * s, 0.14 * s, 3.94 * s), (0, 0.24 * s, 4.6 * s), fr, 0.03)
    p.box("bar_h", (3.6 * s, 0.14 * s, 0.14 * s), (0, 0.27 * s, 4.6 * s), fr, 0.03)
    p.box("sill", (4.6 * s, 0.7 * s, 0.25 * s), (0, 0.25 * s, 2.25 * s), fr, 0.05)
    return p.done((4.6 * s, 0.8 * s))


def column(p, s, c, m, rnd, height=11.0):
    st = mat(m or "marble", c)
    p.box("base", (2.0 * s, 2.0 * s, 0.6 * s), (0, 0, 0.3 * s), st, 0.08)
    p.cyl("shaft", 0.7 * s, height * s - 1.2 * s, (0, 0, height * s / 2), st, verts=20)
    p.box("cap", (2.0 * s, 2.0 * s, 0.6 * s), (0, 0, height * s - 0.3 * s), st, 0.08)
    return p.done((2.1 * s, 2.1 * s))


def arch(p, s, c, m, rnd):
    st = mat(m or "stone", c)
    for sd in (-1, 1):
        p.box(f"pillar{sd}", (1.4 * s, 1.4 * s, 6.0 * s), (sd * 3.0 * s, 0, 3.0 * s), st, 0.08)
    for i in range(7):
        a = math.pi * (i + 0.5) / 7
        p.box(f"stone{i}", (1.3 * s, (1.3 + 0.08 * (i % 2)) * s, 1.0 * s), (math.cos(a) * 3.0 * s, 0, 6.0 * s + math.sin(a) * 2.2 * s), st, 0.08,
              rot=(0, -(a - math.pi / 2), 0))
    return p.done((7.6 * s, 1.6 * s))


def stairs(p, s, c, m, rnd):
    st = mat(m or "stone", c)
    for i in range(4):
        p.box(f"step{i}", (5.0 * s, (4 - i) * 1.0 * s, 0.6 * s), (0, -i * 0.5 * s, (0.3 + i * 0.6) * s), st, 0.05)
    return p.done((5.2 * s, 4.2 * s))


def railing(p, s, c, m, rnd):
    w = mat(m or "metal", c or "#3A3A3E")
    p.box("rail", (6.0 * s, 0.25 * s, 0.25 * s), (0, 0, 3.0 * s), w, 0.05)
    for i in range(7):
        p.box(f"post{i}", (0.16 * s, 0.16 * s, 2.86 * s), ((-2.8 + i * 0.93) * s, 0, 1.43 * s), w, 0.03)
    return p.done((6.2 * s, 0.4 * s))


def fence(p, s, c, m, rnd):
    w = mat(m or "wood", c or "#B08A5E")
    for i in range(6):
        h = (4.0 + 0.3 * (i % 2)) * s
        p.box(f"board{i}", (0.85 * s, 0.22 * s, h), ((-2.5 + i) * s, 0, h / 2 - 0.1 * s), w, 0.04)
    p.box("rail", (6.2 * s, 0.2 * s, 0.3 * s), (0, -0.21 * s, 2.6 * s), w, 0.04)
    return p.done((6.3 * s, 0.5 * s))


def banner(p, s, c, m, rnd):
    cloth = mat("fabric", c or "#9E1B2B")
    trim = mat("gold")
    p.cyl("rod", 0.1 * s, 3.2 * s, (0, 0.2 * s, 9.0 * s), trim, rot=(0, math.pi / 2, 0), verts=10)
    p.box("cloth", (2.6 * s, 0.1 * s, 5.5 * s), (0, 0.18 * s, 6.15 * s), cloth, 0.02)
    p.wedge("tip", (2.6 * s, 0.1 * s, 0.9 * s), (0, 0.18 * s, 2.95 * s), cloth, rot=(math.pi / 2, 0, 0))
    p.box("stripe", (0.5 * s, 0.12 * s, 5.0 * s), (0, 0.22 * s, 6.2 * s), trim, 0.02)
    return p.done((3.3 * s, 0.4 * s))


def flag(p, s, c, m, rnd):
    p.cyl("pole", 0.12 * s, 10.0 * s, (0, 0, 5.0 * s), mat("metal", "#C8C8C8"), verts=10)
    p.box("cloth", (3.4 * s, 0.08 * s, 2.2 * s), (1.75 * s, 0, 8.6 * s), mat("fabric", c or "#C0392B"), 0.02)
    p.sph("top", 0.22 * s, (0, 0, 10.1 * s), mat("gold"))
    return p.done((1.0 * s, 1.0 * s))


def curtain(p, s, c, m, rnd):
    cl = mat("fabric", c or "#7A1F2B")
    p.cyl("rod", 0.08 * s, 6.4 * s, (0, 0.35 * s, 9.2 * s), mat("gold"), rot=(0, math.pi / 2, 0), verts=10)
    for sd in (-1, 1):
        for i in range(3):
            p.box(f"fold{sd}{i}", (0.6 * s, 0.35 * s, 8.8 * s), (sd * (1.9 + i * 0.5) * s, 0.2 * s + (i % 2) * 0.12 * s, 4.6 * s), cl, 0.15)
    return p.done((6.6 * s, 0.7 * s))


def painting(p, s, c, m, rnd):
    fr = mat("gold", "#B8892E")
    p.box("frame", (3.4 * s, 0.25 * s, 2.6 * s), (0, 0, 5.5 * s), fr, 0.06)
    canvas = c or rnd.choice(["#3E6E9E", "#7A9E5A", "#C27A3A", "#6A4A8A"])
    p.box("canvas", (2.9 * s, 0.1 * s, 2.1 * s), (0, 0.1 * s, 5.5 * s), mat("plaster", canvas), 0.0)
    p.sph("subject", 0.45 * s, (0, 0.14 * s, 5.6 * s), mat("plastic", shade(canvas, 1.5)), scale=(1, 0.15, 1.1))
    return p.done((3.4 * s, 0.4 * s))


def mirror(p, s, c, m, rnd):
    p.box("frame", (2.6 * s, 0.25 * s, 3.6 * s), (0, 0, 5.0 * s), mat("gold"), 0.06)
    p.box("glass", (2.2 * s, 0.1 * s, 3.2 * s), (0, 0.1 * s, 5.0 * s), material(f"{p.name}_mirror", "#E8EEF2", 0.02, metallic=1.0), 0.0)
    return p.done((2.6 * s, 0.4 * s))


def clock(p, s, c, m, rnd):
    p.cyl("rim", 0.9 * s, 0.25 * s, (0, 0, 6.5 * s), mat("dark-wood"), rot=(math.pi / 2, 0, 0))
    p.cyl("face", 0.75 * s, 0.1 * s, (0, 0.12 * s, 6.5 * s), mat("plaster", "#F6F1E4"), rot=(math.pi / 2, 0, 0))
    p.box("hand_h", (0.08 * s, 0.05 * s, 0.45 * s), (0, 0.2 * s, 6.68 * s), mat("plastic", "#222222"), 0.0)
    p.box("hand_m", (0.5 * s, 0.05 * s, 0.07 * s), (0.22 * s, 0.22 * s, 6.5 * s), mat("plastic", "#222222"), 0.0)
    return p.done((1.9 * s, 0.4 * s))


def rug(p, s, c, m, rnd):
    p.cyl("cloth", 3.2 * s, 0.05 * s, (0, 0, 0.025 * s), mat("carpet", c or "#8E2F3A"), verts=40)
    p.cyl("trim", 2.6 * s, 0.05 * s, (0, 0, 0.035 * s), mat("carpet", shade(c or "#8E2F3A", 1.35)), verts=40)
    return p.done((6.4 * s, 6.4 * s))


def candle(p, s, c, m, rnd):
    p.cyl("holder", 0.35 * s, 0.15 * s, (0, 0, 0.075 * s), mat("gold"), verts=12)
    p.cyl("wax", 0.16 * s, 1.0 * s, (0, 0, 0.65 * s), mat("plaster", c or "#F3EBD6"), verts=12)
    _flame(p, (0, 0, 1.15 * s), s, 40.0)
    return p.done((0.8 * s, 0.8 * s))


def candelabra(p, s, c, m, rnd):
    g = mat(m or "gold", c)
    p.cyl("foot", 0.6 * s, 0.2 * s, (0, 0, 0.1 * s), g, verts=16)
    p.cyl("stem", 0.12 * s, 3.4 * s, (0, 0, 1.8 * s), g, verts=10)
    p.box("arms", (2.2 * s, 0.18 * s, 0.18 * s), (0, 0, 3.4 * s), g, 0.04)
    for i, x in enumerate((-1.0, 0.0, 1.0)):
        p.cyl(f"wax{i}", 0.13 * s, 0.8 * s, (x * s, 0, 3.9 * s), mat("plaster", "#F3EBD6"), verts=10)
        _flame(p, (x * s, 0, 4.3 * s), s, 35.0)
    return p.done((2.4 * s, 1.2 * s))


def torch(p, s, c, m, rnd):
    p.box("bracket", (0.4 * s, 0.6 * s, 0.6 * s), (0, 0.1 * s, 5.4 * s), mat("metal", "#3A3836"), 0.05)
    p.cyl("stick", 0.14 * s, 1.6 * s, (0, 0.45 * s, 5.9 * s), mat("dark-wood"), rot=(-0.35, 0, 0), verts=10)
    p.sph("flame", 0.32 * s, (0, 0.72 * s, 6.75 * s), glow("#FF9A3A", 16.0), scale=(1, 1, 1.5))
    p.light((0, 1.0 * s, 7.1 * s), 180.0 * s * s, "#FF9A50", 0.25)
    return p.done((0.8 * s, 1.2 * s))


def lamp(p, s, c, m, rnd):
    p.cyl("foot", 0.6 * s, 0.15 * s, (0, 0, 0.075 * s), mat("metal", "#3A3A3E"), verts=16)
    p.cyl("pole", 0.08 * s, 4.8 * s, (0, 0, 2.5 * s), mat("metal", "#3A3A3E"), verts=10)
    p.cone("shade", 0.95 * s, 0.6 * s, 1.0 * s, (0, 0, 5.2 * s), material(f"{p.name}_shade", c or "#F2E2C0", 0.8, emission=c or "#F2E2C0", strength=1.2))
    p.light((0, 0, 4.9 * s), 160.0 * s * s, "#FFD9A0", 0.4)
    return p.done((1.3 * s, 1.3 * s))


HEAD_ROOM = 9.4  # nothing hangs lower than this over the stage: a tall character in a tall hat, arms up, stays clear


def chandelier(p, s, c, m, rnd, ceiling=12.0):
    """Hangs from the ceiling, its lowest point never below HEAD_ROOM (the builder makes rooms tall enough)."""
    g = mat(m or "gold", c)
    s = min(s, 1.4)
    z = max(ceiling - 3.2 * s, HEAD_ROOM + 0.15)
    chain = max(0.4, ceiling - (z + 0.1) + 0.3)  # from the ring up into the ceiling
    p.cyl("chain", 0.06 * s, chain, (0, 0, z + 0.1 + chain / 2), g, verts=8)
    p.cyl("ring", 1.8 * s, 0.2 * s, (0, 0, z), g, verts=24)
    for i in range(6):
        a = i * math.tau / 6
        x, y = math.cos(a) * 1.8 * s, math.sin(a) * 1.8 * s
        p.cyl(f"wax{i}", 0.12 * s, 0.6 * s, (x, y, z + 0.4 * s), mat("plaster", "#F3EBD6"), verts=10)
        p.cone(f"flame{i}", 0.1 * s, 0.0, 0.35 * s, (x, y, z + 0.88 * s), glow("#FFB347", 14.0))
    p.light((0, 0, z + 0.3 * s), 650.0 * s * s, "#FFC27A", 1.2)
    return p.done((4.0 * s, 4.0 * s))


def lantern(p, s, c, m, rnd):
    p.box("base", (0.8 * s, 0.8 * s, 0.15 * s), (0, 0, 0.075 * s), mat("metal", "#2E2C2A"), 0.03)
    p.box("glass", (0.6 * s, 0.6 * s, 0.9 * s), (0, 0, 0.6 * s), glow(c or "#FFC870", 8.0), 0.04)
    p.cone("roof", 0.55 * s, 0.05 * s, 0.4 * s, (0, 0, 1.25 * s), mat("metal", "#2E2C2A"), verts=4)
    p.light((0, 0, 0.7 * s), 140.0 * s * s, c or "#FFB868", 0.2)
    return p.done((1.0 * s, 1.0 * s))


def fireplace(p, s, c, m, rnd):
    st = mat(m or "stone", c)
    p.box("left", (1.2 * s, 1.8 * s, 4.0 * s), (-2.1 * s, 0, 2.0 * s), st, 0.08)
    p.box("right", (1.2 * s, 1.8 * s, 4.0 * s), (2.1 * s, 0, 2.0 * s), st, 0.08)
    p.box("top", (5.6 * s, 2.0 * s, 1.0 * s), (0, 0.05 * s, 4.5 * s), st, 0.08)
    p.box("hearth", (3.0 * s, 1.6 * s, 0.3 * s), (0, 0, 0.15 * s), mat("stone", "#3E3A36"), 0.05)
    for i in range(3):
        p.box(f"log{i}", (2.2 * s, 0.4 * s, 0.4 * s), (0, (-0.3 + i * 0.3) * s, (0.5 + 0.07 * i) * s), mat("dark-wood"), 0.1, rot=(0, 0, 0.2 * (i - 1)))
    p.cone("fire", 0.9 * s, 0.0, 1.6 * s, (0, 0, 1.4 * s), glow("#FF8A2A", 12.0))
    p.light((0, 1.0 * s, 1.6 * s), 420.0 * s * s, "#FF8A40", 0.6)
    return p.done((5.8 * s, 2.2 * s))


def bread_oven(p, s, c, m, rnd):
    """A baker's brick bread oven against the wall (the London fire review, 2026-12-10: a fireplace stood in for
    Thomas Farriner's oven, with no loaves): a brick base, a dome, a glowing arched mouth, a stone ledge with loaves and
    a long wooden peel leaning on it. Faces +y, like the fireplace."""
    br = mat(m or "brick", c or "#9E4B36")
    p.box("base", (4.6 * s, 3.2 * s, 2.3 * s), (0, 0, 1.15 * s), br, 0.06)
    p.sph("dome", 2.2 * s, (0, -0.1 * s, 2.3 * s), br, scale=(1.0, 0.72, 0.62), seg=20)
    p.cyl("chimney", 0.35 * s, 1.8 * s, (0, -0.9 * s, 4.2 * s), br, verts=12)
    fire = glow("#FF8A2A", 10.0)
    p.cyl("mouth_arch", 0.75 * s, 0.2 * s, (0, 1.52 * s, 2.75 * s), fire, rot=(math.pi / 2, 0, 0), verts=20)
    p.box("mouth", (1.5 * s, 0.2 * s, 0.75 * s), (0, 1.52 * s, 2.38 * s), fire, 0.0)
    p.box("ledge", (3.2 * s, 0.9 * s, 0.22 * s), (0, 1.95 * s, 2.0 * s), mat("stone", "#6E6860"), 0.03)
    crust = mat("fabric", "#C68A45")  # matte, the colour of a baked crust
    for i, x in enumerate((-1.25, -0.85, 0.95, 1.3)):
        p.sph(f"loaf{i}", 0.26 * s, (x * s, 2.0 * s, 2.24 * s), crust, scale=(1.3, 0.9, 0.7), seg=10)
    p.box("peel_handle", (0.12 * s, 0.12 * s, 3.6 * s), (2.55 * s, 1.9 * s, 1.75 * s), mat("wood"), 0.02, rot=(0.25, 0, 0))
    p.box("peel_blade", (0.7 * s, 0.06 * s, 0.6 * s), (2.55 * s, 2.3 * s, 0.25 * s), mat("wood"), 0.02, rot=(0.25, 0, 0))
    p.light((0, 2.2 * s, 2.6 * s), 380.0 * s * s, "#FF8A40", 0.6)
    return p.done((5.0 * s, 3.4 * s))


def statue(p, s, c, m, rnd):
    st = mat(m or "marble", c)
    p.box("pedestal", (2.4 * s, 2.4 * s, 2.0 * s), (0, 0, 1.0 * s), st, 0.08)
    p.box("legs", (1.3 * s, 0.7 * s, 2.2 * s), (0, 0, 3.1 * s), st, 0.08)
    p.box("body", (1.8 * s, 0.9 * s, 2.0 * s), (0, 0, 5.2 * s), st, 0.1)
    p.box("head", (1.1 * s, 1.1 * s, 1.1 * s), (0, 0, 6.85 * s), st, 0.2)
    for sd in (-1, 1):
        p.box(f"arm{sd}", (0.55 * s, 0.6 * s, 1.9 * s), (sd * 1.2 * s, 0, 5.15 * s), st, 0.08)
    return p.done((2.5 * s, 2.5 * s))


def altar(p, s, c, m, rnd):
    st = mat(m or "stone", c or "#B8B0A2")
    p.box("block", (5.0 * s, 2.2 * s, 3.0 * s), (0, 0, 1.5 * s), st, 0.08)
    p.box("cloth", (5.2 * s, 2.4 * s, 0.12 * s), (0, 0, 3.06 * s), mat("fabric", "#F4EFE4"), 0.03)
    p.box("runner", (1.2 * s, 2.5 * s, 0.14 * s), (0, 0, 3.08 * s), mat("fabric", "#9E1B2B"), 0.03)
    for sd in (-1, 1):
        p.cyl(f"wax{sd}", 0.13 * s, 0.9 * s, (sd * 2.0 * s, -0.4 * s, 3.6 * s), mat("plaster", "#F3EBD6"), verts=10)
        _flame(p, (sd * 2.0 * s, -0.4 * s, 4.05 * s), s, 30.0)
    return p.done((5.4 * s, 2.6 * s))


def podium(p, s, c, m, rnd):
    w = mat(m or "dark-wood", c)
    p.box("body", (2.0 * s, 1.6 * s, 3.6 * s), (0, 0, 1.8 * s), w)
    p.wedge("top", (2.2 * s, 1.8 * s, 0.6 * s), (0, 0.05 * s, 3.9 * s), w)
    return p.done((2.3 * s, 1.9 * s))


def crate(p, s, c, m, rnd):
    w = mat(m or "wood", c or "#B08A55")
    p.box("body", (2.2 * s, 2.2 * s, 2.2 * s), (0, 0, 1.1 * s), w, 0.06)
    for sd in (-1, 1):
        p.box(f"slat{sd}", (2.3 * s, 2.3 * s, 0.3 * s), (0, 0, (1.1 + sd * 0.75) * s), mat(m or "wood", shade(c or "#B08A55", 0.75)), 0.04)
    return p.done((2.4 * s, 2.4 * s))


def barrel(p, s, c, m, rnd):
    w = mat(m or "wood", c or "#8A5A34")
    p.cyl("body", 1.0 * s, 2.6 * s, (0, 0, 1.3 * s), w, verts=20)
    for z in (0.5, 2.1):
        p.cyl(f"hoop{int(z * 10)}", 1.05 * s, 0.2 * s, (0, 0, z * s), mat("metal", "#3A3836"), verts=20)
    return p.done((2.2 * s, 2.2 * s))


def sack(p, s, c, m, rnd):
    p.sph("body", 0.9 * s, (0, 0, 0.85 * s), mat("fabric", c or "#C2A878"), scale=(1, 0.9, 0.95))
    p.cyl("tie", 0.3 * s, 0.4 * s, (0, 0, 1.75 * s), mat("fabric", shade(c or "#C2A878", 0.8)), verts=10)
    return p.done((1.9 * s, 1.8 * s))


def chest(p, s, c, m, rnd):
    w = mat(m or "dark-wood", c)
    p.box("body", (2.6 * s, 1.7 * s, 1.5 * s), (0, 0, 0.75 * s), w, 0.06)
    p.cyl("lid", 0.85 * s, 2.5 * s, (0, 0, 1.5 * s), w, rot=(0, math.pi / 2, 0), verts=16)
    p.box("lock", (0.4 * s, 0.2 * s, 0.5 * s), (0, 0.88 * s, 1.35 * s), mat("gold"), 0.04)
    return p.done((2.8 * s, 1.9 * s))


def cart(p, s, c, m, rnd):
    w = mat(m or "wood", c)
    p.box("bed", (5.0 * s, 3.0 * s, 0.4 * s), (0, 0, 1.9 * s), w)
    for sd in (-1, 1):
        p.box(f"side{sd}", (5.0 * s, 0.2 * s, 1.0 * s), (0, sd * 1.4 * s, 2.6 * s), w, 0.04)
        p.cyl(f"wheel{sd}", 1.3 * s, 0.3 * s, (0.4 * s, sd * 1.7 * s, 1.3 * s), mat("dark-wood"), rot=(math.pi / 2, 0, 0), verts=20)
    p.box("handle", (3.0 * s, 0.2 * s, 0.2 * s), (4.0 * s, 0, 2.0 * s), w, 0.04)
    return p.done((7.0 * s, 4.0 * s))


def boat(p, s, c, m, rnd):
    w = mat(m or "wood", c or "#9A6B3F")
    p.box("hull", (2.6 * s, 6.0 * s, 1.0 * s), (0, 0, 0.5 * s), w, 0.35)
    p.wedge("bow", (2.6 * s, 1.6 * s, 1.0 * s), (0, 3.8 * s, 0.5 * s), w, rot=(0, 0, math.pi))
    p.box("seat", (2.3 * s, 0.6 * s, 0.2 * s), (0, 0, 1.05 * s), mat("wood", "#C9A27A"), 0.04)
    return p.done((2.8 * s, 7.8 * s))


def bridge(p, s, c, m, rnd, span=10.0):
    w = mat(m or "wood", c or "#8A6A48")
    p.box("deck", (4.0 * s, span * s, 0.4 * s), (0, 0, 1.0 * s), w, 0.06)
    for sd in (-1, 1):
        p.box(f"rail{sd}", (0.25 * s, span * s, 0.25 * s), (sd * 1.85 * s, 0, 3.0 * s), w, 0.04)
        for i in range(5):
            p.box(f"post{sd}{i}", (0.2 * s, 0.2 * s, 1.85 * s), (sd * 1.85 * s, (-span / 2 + 0.5 + i * (span - 1) / 4) * s, 2.1 * s), w, 0.04)
    for i, y in enumerate((-span / 2 + 0.6, span / 2 - 0.6)):
        p.box(f"pile{i}", (4.4 * s, 1.0 * s, 1.6 * s), (0, y * s, 0.2 * s), mat("stone", "#7A746C"), 0.08)
    return p.done((4.4 * s, span * s))


def _tree(p, s, c, m, rnd, kind="round"):
    bark = K.rock_mat("bark", "#7A5634", "#4E3420")
    leaves = K.leaf_mat(f"leaves_{(c or '#5DAA45')[1:]}", c or ("#3E7A3A" if kind == "pine" else "#5DAA45"), shade(c or "#5DAA45", 0.55))
    h = 12.0 * s
    trunk = K._mesh(f"{p.name}_trunk", p.col, bark, lambda bm: bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=0.6 * s, radius2=0.35 * s, depth=h * 0.55))
    trunk.location = (0, 0, h * 0.55 / 2 - 0.1)
    p.parts.append(trunk)
    if kind == "pine":
        for i in range(3):
            p.cone(f"leaves{i}", (2.8 - i * 0.7) * s, 0.1 * s, 3.6 * s, (0, 0, (5.0 + i * 2.4) * s), leaves, verts=12)
    else:
        n = rnd.randint(3, 5)
        a0 = rnd.random() * math.tau
        for k in range(n):
            a = a0 + k * math.tau / n
            r = h * (0.17 + 0.08 * rnd.random())
            ob = K.rock(f"{p.name}_leaves{k}", p.col, leaves, (math.cos(a) * r * 0.6, math.sin(a) * r * 0.6, h * 0.55 + h * (0.05 + 0.2 * rnd.random()) - r * 0.8),
                        (r, r, r * 0.85), rnd.randint(0, 9999), squash=1.0, sink=0.0)
            p.parts.append(ob)
    return p.done((3.0 * s, 3.0 * s))


def tree(p, s, c, m, rnd):
    return _tree(p, s, c, m, rnd, "round")


def pine(p, s, c, m, rnd):
    return _tree(p, s, c, m, rnd, "pine")


def bush(p, s, c, m, rnd):
    ob = K.rock(f"{p.name}_body", p.col, K.leaf_mat(f"bush_{(c or '#4E9C3C')[1:]}", c or "#4E9C3C", shade(c or "#4E9C3C", 0.55)),
                (0, 0, 0), (1.4 * s, 1.4 * s, 1.0 * s), rnd.randint(0, 9999), squash=0.9, sink=0.35)
    p.parts.append(ob)
    return p.done((3.6 * s, 3.6 * s))


def rock(p, s, c, m, rnd):
    ob = K.rock(f"{p.name}_body", p.col, mat(m or "stone", c), (0, 0, 0), (1.0 * s, 0.9 * s, 0.8 * s), rnd.randint(0, 9999))
    p.parts.append(ob)
    return p.done((2.7 * s, 2.7 * s))


def boulder(p, s, c, m, rnd):
    return rock(p, s * 2.4, c, m, rnd)


def flowers(p, s, c, m, rnd):
    cols = [c] if c else ["#F25C8C", "#FFD24A", "#9B6BFF", "#FF8A3D", "#FFFFFF"]
    for i in range(7):
        a, r = i * 2.4, 0.35 + 0.25 * (i % 3)
        x, y = math.cos(a) * r * s, math.sin(a) * r * s
        p.cyl(f"stem{i}", 0.04 * s, 0.8 * s, (x, y, 0.38 * s), mat("plastic", "#3E8A34"), verts=6)
        p.sph(f"head{i}", 0.2 * s, (x, y, 0.86 * s), mat("plastic", cols[i % len(cols)]), seg=10)
    return p.done((2.0 * s, 2.0 * s))


def cactus(p, s, c, m, rnd):
    K.cactus(p.name, p.col, K.leaf_mat("cactus", c or "#5E9A4A", "#3E7234"), (0, 0), 3.6 * s, rnd.randint(0, 999))
    p.parts.extend(o for o in p.col.objects if o.name.startswith(p.name + "_") and o not in p.parts)
    return p.done((2.4 * s, 2.4 * s))


def house(p, s, c, m, rnd):
    wall = mat(m or "plaster", c or "#E8DCC4")
    p.box("walls", (9.0 * s, 8.0 * s, 7.0 * s), (0, 0, 3.5 * s), wall, 0.08)
    p.wedge("roof_f", (10.0 * s, 4.6 * s, 3.4 * s), (0, 2.25 * s, 8.65 * s), mat("brick", "#8E3A2E"))
    p.wedge("roof_b", (10.0 * s, 4.6 * s, 3.4 * s), (0, -2.25 * s, 8.65 * s), mat("brick", "#8E3A2E"), rot=(0, 0, math.pi))
    p.box("door", (2.0 * s, 0.3 * s, 4.0 * s), (0, 4.08 * s, 2.0 * s - 0.03), mat("wood", "#6A4426"), 0.05)  # sill below the walls' base: never flush
    for sd in (-1, 1):
        p.box(f"win{sd}", (1.8 * s, 0.3 * s, 1.8 * s), (sd * 2.9 * s, 4.08 * s, 4.4 * s), glow("#FFD58A", 1.5), 0.04)
    return p.done((10.2 * s, 9.4 * s))


def building(p, s, c, m, rnd, floors=None):
    floors = floors or rnd.randint(3, 6)
    col = c or rnd.choice(["#C9B79C", "#B5876A", "#9FA8B0", "#D8C9A8", "#8C6F5A"])
    wall = mat(m or "brick", col)
    h = floors * 4.0 * s
    p.box("body", (10.0 * s, 8.0 * s, h), (0, 0, h / 2), wall, 0.08)
    p.box("cornice", (10.6 * s, 8.6 * s, 0.6 * s), (0, 0, h + 0.3 * s), mat("stone", "#CFC8BC"), 0.06)
    win = glow("#FFD58A", 1.2) if rnd.random() < 0.5 else mat("glass", "#4E6A86")
    for f in range(floors):
        for i in range(3):
            if f == 0 and i == 1:
                continue  # the door is here
            p.box(f"win{f}x{i}", (1.6 * s, 0.3 * s, 2.0 * s), ((-3.2 + i * 3.2) * s, 4.06 * s, (2.4 + f * 4.0) * s), win, 0.03)
    p.box("door", (2.2 * s, 0.3 * s, 3.4 * s), (0, 4.06 * s, 1.7 * s - 0.03), mat("dark-wood"), 0.05)  # sill below the base: never flush
    return p.done((10.6 * s, 8.6 * s))


def tower(p, s, c, m, rnd):
    st = mat(m or "stone", c)
    p.cyl("body", 3.0 * s, 16.0 * s, (0, 0, 8.0 * s), st, verts=24)
    p.cone("roof", 3.6 * s, 0.0, 6.0 * s, (0, 0, 19.0 * s), mat("brick", "#4E5A7A"), verts=24)
    p.box("window", (1.0 * s, 0.4 * s, 1.8 * s), (0, 2.9 * s, 12.0 * s), glow("#FFD58A", 2.0), 0.04)
    return p.done((6.2 * s, 6.2 * s))


def tent(p, s, c, m, rnd):
    p.cone("body", 3.2 * s, 0.05 * s, 5.0 * s, (0, 0, 2.5 * s), mat("fabric", c or "#D9732E"), verts=4, rot=(0, 0, math.pi / 4))
    p.box("flap", (1.4 * s, 0.1 * s, 2.4 * s), (0, 2.2 * s, 1.2 * s), mat("fabric", "#2A2A2A"), 0.02, rot=(-0.5, 0, 0))
    return p.done((4.6 * s, 4.6 * s))


def well(p, s, c, m, rnd):
    st = mat(m or "stone", c)
    p.cyl("ring", 1.8 * s, 2.0 * s, (0, 0, 1.0 * s), st, verts=20)
    p.cyl("water", 1.45 * s, 0.1 * s, (0, 0, 1.9 * s), mat("water", "#1E4E6E"), verts=20)
    for sd in (-1, 1):
        p.box(f"post{sd}", (0.3 * s, 0.3 * s, 4.0 * s), (sd * 1.7 * s, 0, 3.0 * s), mat("wood"), 0.04)
    p.wedge("roof", (4.4 * s, 2.0 * s, 1.2 * s), (0, -0.6 * s, 5.6 * s), mat("wood", "#6A4426"))
    return p.done((3.8 * s, 3.8 * s))


def lamp_post(p, s, c, m, rnd, night=True):
    p.cyl("pole", 0.15 * s, 8.0 * s, (0, 0, 4.0 * s), mat("metal", c or "#2E2E32"), verts=10)
    p.box("head", (0.8 * s, 0.8 * s, 1.0 * s), (0, 0, 8.5 * s), glow("#FFE2A0", 8.0 if night else 1.0), 0.06)
    p.cone("cap", 0.75 * s, 0.1 * s, 0.5 * s, (0, 0, 9.25 * s), mat("metal", c or "#2E2E32"), verts=4)
    if night:
        p.light((0, 0, 8.2 * s), 520.0 * s * s, "#FFD590", 0.4)
    return p.done((1.2 * s, 1.2 * s))


def sign(p, s, c, m, rnd):
    p.box("post", (0.3 * s, 0.3 * s, 5.0 * s), (0, 0, 2.5 * s), mat("wood"), 0.04)
    p.box("board", (3.0 * s, 0.2 * s, 1.2 * s), (0.4 * s, 0.18 * s, 4.2 * s), mat("wood", c or "#C9A27A"), 0.05)
    return p.done((3.4 * s, 0.6 * s))


def bin(p, s, c, m, rnd):
    p.cyl("body", 0.8 * s, 2.2 * s, (0, 0, 1.1 * s), mat("metal", c or "#4A6A4E"), verts=16)
    p.cyl("lid", 0.86 * s, 0.2 * s, (0, 0, 2.3 * s), mat("metal", shade(c or "#4A6A4E", 0.8)), verts=16)
    return p.done((1.8 * s, 1.8 * s))


def toilet(p, s, c, m, rnd):
    w = mat("plastic", c or "#F4F4F2")
    p.box("base", (1.2 * s, 1.6 * s, 1.3 * s), (0, 0.2 * s, 0.65 * s), w, 0.2)
    p.box("bowl", (1.7 * s, 2.1 * s, 0.5 * s), (0, 0.4 * s, 1.55 * s), w, 0.22)
    p.box("tank", (1.9 * s, 0.8 * s, 1.7 * s), (0, -0.95 * s, 2.3 * s), w, 0.15)
    return p.done((2.0 * s, 2.6 * s), seat=(0, 1.47 * s, 1.85 * s))


def sink(p, s, c, m, rnd):
    w = mat("plastic", c or "#F4F4F2")
    p.box("stand", (0.8 * s, 0.8 * s, 2.6 * s), (0, 0, 1.3 * s), w, 0.1)
    p.box("basin", (2.2 * s, 1.6 * s, 0.6 * s), (0, 0.2 * s, 2.9 * s), w, 0.2)
    p.cyl("tap", 0.1 * s, 0.6 * s, (0, -0.4 * s, 3.4 * s), mat("metal"), verts=8)
    return p.done((2.3 * s, 1.9 * s))


def bathtub(p, s, c, m, rnd):
    w = mat("plastic", c or "#F4F4F2")
    p.box("tub", (3.2 * s, 6.4 * s, 2.0 * s), (0, 0, 1.0 * s), w, 0.4)
    p.box("water", (2.6 * s, 5.8 * s, 0.1 * s), (0, 0, 1.7 * s), mat("water", "#8FC8E8"), 0.04)
    return p.done((3.4 * s, 6.6 * s))


def elevator_doors(p, s, c, m, rnd):
    met = mat("metal", c or "#B9BEC4")
    p.box("frame", (5.6 * s, 0.5 * s, 8.4 * s), (0, 0, 4.2 * s), mat("metal", shade(c or "#B9BEC4", 0.7)), 0.06)
    for sd in (-1, 1):
        p.box(f"door{sd}", (2.3 * s, 0.25 * s, 7.6 * s), (sd * 1.18 * s, 0.25 * s, 3.85 * s), met, 0.03)
    p.box("display", (1.6 * s, 0.2 * s, 0.6 * s), (0, 0.3 * s, 8.0 * s), glow("#FF5A3A", 3.0), 0.03)
    return p.done((5.8 * s, 0.8 * s))


def button_panel(p, s, c, m, rnd):
    p.box("plate", (1.1 * s, 0.15 * s, 2.4 * s), (0, 0, 4.4 * s), mat("metal", "#C9CDD2"), 0.04)
    for i in range(6):
        p.cyl(f"btn{i}", 0.15 * s, 0.1 * s, ((-0.22 + 0.44 * (i % 2)) * s, 0.1 * s, (3.7 + 0.42 * (i // 2)) * s),
              glow("#FFD58A", 2.0) if i == 3 else mat("metal", "#8A8E94"), rot=(math.pi / 2, 0, 0), verts=12)
    return p.done((1.2 * s, 0.3 * s))


def seat_row(p, s, c, m, rnd):
    seatm = mat("plastic", c or "#2F5D9E")
    p.box("beam", (7.6 * s, 0.4 * s, 0.4 * s), (0, -0.2 * s, 1.0 * s), mat("metal"), 0.05)
    for sd in (-1, 1):
        p.box(f"leg{sd}", (0.3 * s, 1.4 * s, 0.9 * s), (sd * 3.2 * s, -0.2 * s, 0.45 * s), mat("metal"), 0.05)
    for i in range(4):
        x = (-2.85 + i * 1.9) * s
        p.box(f"seat{i}", (1.7 * s, 1.7 * s, 0.25 * s), (x, 0.1 * s, 1.85 * s), seatm, 0.1)
        p.box(f"back{i}", (1.7 * s, 0.25 * s, 1.9 * s), (x, -0.85 * s, 2.95 * s), seatm, 0.1)
        p.box(f"post{i}", (0.25 * s, 0.25 * s, 0.6 * s), (x, -0.2 * s, 1.45 * s), mat("metal"), 0.04)
    return p.done((7.8 * s, 2.0 * s), seat=(-0.95 * s, 0.97 * s, 1.98 * s))


def screen(p, s, c, m, rnd):
    p.box("case", (6.0 * s, 0.4 * s, 3.4 * s), (0, 0, 6.6 * s), mat("plastic", "#1E1E22"), 0.08)
    col = c or "#3A7AE0"
    p.box("display", (5.5 * s, 0.1 * s, 2.9 * s), (0, 0.22 * s, 6.6 * s), glow(col, 3.0), 0.0)
    for i in range(4):
        p.box(f"line{i}", (4.4 * s, 0.05 * s, 0.22 * s), (-0.3 * s, 0.29 * s, (7.6 - i * 0.6) * s), glow("#FFE38A", 4.0), 0.0)
    p.light((0, 1.6 * s, 6.6 * s), 160.0 * s * s, col, 1.0)
    return p.done((6.0 * s, 0.6 * s))


def plant_pot(p, s, c, m, rnd):
    p.cone("pot", 0.9 * s, 0.7 * s, 1.4 * s, (0, 0, 0.7 * s), mat("plastic", c or "#B85A3A"), verts=16)
    ob = K.rock(f"{p.name}_leaves", p.col, K.leaf_mat("pot_leaves", "#4E9C3C", "#2C6E2A"), (0, 0, 1.2 * s), (1.0 * s, 1.0 * s, 1.3 * s), rnd.randint(0, 999), squash=1.0, sink=0.1)
    p.parts.append(ob)
    return p.done((2.0 * s, 2.0 * s))


def vending_machine(p, s, c, m, rnd):
    p.box("body", (3.0 * s, 2.2 * s, 6.6 * s), (0, 0, 3.3 * s), mat("plastic", c or "#C0392B"), 0.1)
    p.box("window", (2.0 * s, 0.1 * s, 4.0 * s), (-0.3 * s, 1.12 * s, 4.0 * s), glow("#DDEEFF", 2.5), 0.0)
    p.light((0, 2.0 * s, 4.0 * s), 120.0 * s * s, "#DDEEFF", 0.8)
    return p.done((3.2 * s, 2.4 * s))


def suitcase(p, s, c, m, rnd):
    p.box("body", (1.8 * s, 0.9 * s, 2.4 * s), (0, 0, 1.3 * s), mat("plastic", c or "#2E4A7A"), 0.15)
    p.box("handle", (0.8 * s, 0.2 * s, 0.4 * s), (0, 0, 2.7 * s), mat("plastic", "#222222"), 0.05)
    return p.done((2.0 * s, 1.1 * s))


def car(p, s, c, m, rnd):
    body = mat("plastic", c or "#C0392B")
    p.box("body", (4.4 * s, 9.0 * s, 2.0 * s), (0, 0, 1.9 * s), body, 0.4)
    p.box("cabin", (4.0 * s, 4.8 * s, 1.8 * s), (0, -0.6 * s, 3.7 * s), mat("glass", "#4E6A86"), 0.3)
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.cyl(f"wheel{sx}{sy}", 1.0 * s, 0.6 * s, (sx * 2.1 * s, sy * 3.0 * s, 1.0 * s), mat("plastic", "#1E1E1E"), rot=(0, math.pi / 2, 0), verts=20)
    return p.done((5.0 * s, 9.4 * s))


def cage(p, s, c, m, rnd):
    met = mat("metal", c or "#3A3836")
    p.box("floor", (4.0 * s, 4.0 * s, 0.3 * s), (0, 0, 0.15 * s), met, 0.05)
    p.box("roof", (4.0 * s, 4.0 * s, 0.3 * s), (0, 0, 6.15 * s), met, 0.05)
    for i in range(8):  # each corner and each side's middle once
        side, t = divmod(i, 2)
        x, y = [(-1.85 + t * 1.85, -1.85), (1.85, -1.85 + t * 1.85), (1.85 - t * 1.85, 1.85), (-1.85, 1.85 - t * 1.85)][side]
        p.cyl(f"bar{i}", 0.08 * s, 5.7 * s, (x * s, y * s, 3.15 * s), met, verts=8)
    return p.done((4.2 * s, 4.2 * s))


def gravestone(p, s, c, m, rnd):
    st = mat(m or "stone", c or "#8A8A8A")
    p.box("slab", (2.0 * s, 0.5 * s, 2.6 * s), (0, 0, 1.3 * s), st, 0.1)
    p.cyl("top", 1.0 * s, 0.46 * s, (0, 0, 2.6 * s), st, rot=(math.pi / 2, 0, 0), verts=20)
    p.box("mound", (2.2 * s, 3.6 * s, 0.4 * s), (0, 2.1 * s, 0.1 * s), mat("dirt"), 0.15)
    return p.done((2.4 * s, 4.4 * s))


def mountain(p, s, c, m, rnd):
    ob = K.rock(f"{p.name}_body", p.col, mat(m or "stone", c or "#7E7A86"), (0, 0, 0), (22.0 * s, 18.0 * s, 26.0 * s), rnd.randint(0, 9999), squash=1.0, sink=0.1)
    p.parts.append(ob)
    cap = K.rock(f"{p.name}_snow", p.col, mat("snow"), (0, 0, 18.0 * s), (9.0 * s, 8.0 * s, 9.0 * s), rnd.randint(0, 9999), squash=1.0, sink=0.0)
    p.parts.append(cap)
    return p.done((44.0 * s, 36.0 * s))


# ----------------------------------------------------------------------------- more ready-made things (owner, 2026-11-30)
# home and kitchen

def fridge(p, s, c, m, rnd):
    body = mat("plastic", c or "#E8ECEF")
    p.box("body", (2.8 * s, 2.6 * s, 6.4 * s), (0, 0, 3.2 * s), body, 0.15)
    p.box("seam", (2.7 * s, 0.05 * s, 0.08 * s), (0, 1.31 * s, 4.4 * s), mat("plastic", "#B8BEC4"), 0.0)
    for z in (2.2, 5.3):
        p.box(f"handle{int(z)}", (0.16 * s, 0.2 * s, 1.2 * s), (1.05 * s, 1.38 * s, z * s), mat("metal", "#C9CDD2"), 0.05)
    return p.done((2.9 * s, 2.8 * s))


def stove(p, s, c, m, rnd):
    p.box("body", (3.0 * s, 2.4 * s, 2.9 * s), (0, 0, 1.45 * s), mat("plastic", c or "#F2F2F0"), 0.1)
    p.box("top", (3.04 * s, 2.44 * s, 0.12 * s), (0, 0, 2.95 * s), mat("plastic", "#222226"), 0.03)
    p.box("door", (2.4 * s, 0.1 * s, 1.5 * s), (0, 1.22 * s, 1.2 * s), mat("glass", "#2A2A2E"), 0.04)
    for i, (x, y) in enumerate(((-0.75, -0.55), (0.75, -0.55), (-0.75, 0.55), (0.75, 0.55))):
        p.cyl(f"burner{i}", 0.42 * s, 0.06 * s, (x * s, y * s, 3.03 * s), mat("metal", "#3A3A3E"), verts=16)
    p.box("knobs", (2.4 * s, 0.1 * s, 0.25 * s), (0, 1.24 * s, 2.6 * s), mat("metal", "#C9CDD2"), 0.04)
    return p.done((3.1 * s, 2.6 * s))


def microwave(p, s, c, m, rnd):
    p.box("body", (2.0 * s, 1.4 * s, 1.2 * s), (0, 0, 3.6 * s), mat("plastic", c or "#2A2A2E"), 0.08)
    p.box("window", (1.2 * s, 0.06 * s, 0.8 * s), (-0.3 * s, 0.7 * s, 3.6 * s), glow("#FFD58A", 0.6), 0.02)
    p.box("stand", (2.2 * s, 1.6 * s, 3.0 * s), (0, 0, 1.5 * s), mat("wood", "#B98F5E"), 0.06)
    return p.done((2.3 * s, 1.7 * s))


def kitchen_cabinets(p, s, c, m, rnd):
    w = mat(m or "wood", c or "#D8C3A0")
    p.box("body", (6.0 * s, 1.3 * s, 2.4 * s), (0, 0.4 * s, 7.0 * s), w, 0.06)
    for i in range(3):
        p.box(f"door{i}", (1.85 * s, 0.1 * s, 2.1 * s), ((-2.0 + i * 2.0) * s, 1.07 * s, 7.0 * s), mat(m or "wood", shade(c or "#D8C3A0", 1.08)), 0.04)
        p.sph(f"knob{i}", 0.08 * s, ((-1.3 + i * 2.0) * s, 1.15 * s, 6.3 * s), mat("metal"))
    return p.done((6.1 * s, 1.4 * s))


def dresser(p, s, c, m, rnd):
    w = mat(m or "wood", c)
    p.box("body", (4.0 * s, 2.0 * s, 3.4 * s), (0, 0, 1.7 * s), w, 0.06)
    for i in range(3):
        p.box(f"drawer{i}", (3.6 * s, 0.1 * s, 0.9 * s), (0, 1.02 * s, (0.65 + i * 1.02) * s), mat(m or "wood", shade(c or DEFAULT["wood"], 1.1)), 0.04)
        p.box(f"pull{i}", (0.6 * s, 0.12 * s, 0.12 * s), (0, 1.1 * s, (0.75 + i * 1.02) * s), mat("gold"), 0.03)
    return p.done((4.2 * s, 2.2 * s))


def wardrobe(p, s, c, m, rnd):
    w = mat(m or "dark-wood", c)
    p.box("body", (4.0 * s, 2.2 * s, 7.2 * s), (0, 0, 3.6 * s), w, 0.08)
    for sd in (-1, 1):
        p.box(f"door{sd}", (1.85 * s, 0.1 * s, 6.6 * s), (sd * 0.98 * s, 1.12 * s, 3.6 * s), mat(m or "dark-wood", shade(c or DEFAULT["dark-wood"], 1.15)), 0.04)
        p.sph(f"knob{sd}", 0.1 * s, (sd * 0.2 * s, 1.2 * s, 3.6 * s), mat("gold"))
    return p.done((4.2 * s, 2.4 * s))


def armchair(p, s, c, m, rnd):
    f = mat(m or "fabric", c or "#8A4A3A")
    p.box("base", (3.4 * s, 2.8 * s, 1.4 * s), (0, 0, 0.75 * s), f, 0.25)
    p.box("cushion", (2.4 * s, 2.3 * s, 0.45 * s), (0, 0.18 * s, 1.67 * s), f, 0.2)
    p.box("back", (3.4 * s, 0.75 * s, 2.3 * s), (0, -1.05 * s, 2.45 * s), f, 0.3)
    for sd in (-1, 1):
        p.box(f"arm{sd}", (0.55 * s, 2.6 * s, 1.15 * s), (sd * 1.45 * s, 0.05 * s, 1.95 * s), f, 0.25)
    return p.done((3.6 * s, 3.0 * s), seat=(0, 1.42 * s, 1.9 * s))


def coffee_table(p, s, c, m, rnd):
    w = mat(m or "wood", c)
    p.box("top", (4.0 * s, 2.2 * s, 0.25 * s), (0, 0, 1.45 * s), w, 0.06)
    for i, (x, y) in enumerate(((-1.7, -0.85), (1.7, -0.85), (-1.7, 0.85), (1.7, 0.85))):
        p.box(f"leg{i}", (0.22 * s, 0.22 * s, 1.36 * s), (x * s, y * s, 0.68 * s), w, 0.04)
    return p.done((4.2 * s, 2.4 * s))


def tv(p, s, c, m, rnd):
    p.box("stand", (4.6 * s, 1.6 * s, 1.8 * s), (0, 0, 0.9 * s), mat("dark-wood"), 0.06)
    p.box("screen_back", (4.2 * s, 0.3 * s, 2.5 * s), (0, -0.1 * s, 3.25 * s), mat("plastic", "#1A1A1E"), 0.06)
    p.box("screen", (3.9 * s, 0.06 * s, 2.2 * s), (0, 0.08 * s, 3.25 * s), glow(c or "#4A8AE0", 2.2), 0.0)
    p.box("foot", (1.2 * s, 0.8 * s, 0.4 * s), (0, -0.1 * s, 1.95 * s), mat("plastic", "#1A1A1E"), 0.04)
    p.light((0, 1.4 * s, 3.2 * s), 90.0 * s * s, c or "#7AA8F0", 1.0)
    return p.done((4.8 * s, 1.8 * s))


def nightstand(p, s, c, m, rnd):
    w = mat(m or "wood", c)
    p.box("body", (1.8 * s, 1.6 * s, 2.0 * s), (0, 0, 1.0 * s), w, 0.06)
    p.box("drawer", (1.5 * s, 0.1 * s, 0.6 * s), (0, 0.82 * s, 1.4 * s), mat(m or "wood", shade(c or DEFAULT["wood"], 1.1)), 0.03)
    p.cyl("lamp_base", 0.3 * s, 0.7 * s, (0, 0, 2.35 * s), mat("plastic", "#E8DCC0"), verts=14)
    p.cone("lamp_shade", 0.55 * s, 0.35 * s, 0.6 * s, (0, 0, 3.0 * s), material(f"{p.name}_shade", "#F2E2C0", 0.8, emission="#F2E2C0", strength=1.0))
    p.light((0, 0, 2.9 * s), 60.0 * s * s, "#FFD9A0", 0.3)
    return p.done((1.9 * s, 1.7 * s))


def piano(p, s, c, m, rnd):
    w = mat("plastic", c or "#141416")
    p.box("body", (5.6 * s, 2.0 * s, 4.2 * s), (0, -0.4 * s, 2.1 * s), w, 0.1)
    p.box("keybed", (5.2 * s, 1.0 * s, 0.4 * s), (0, 1.05 * s, 2.5 * s), w, 0.05)
    p.box("keys", (5.0 * s, 0.8 * s, 0.1 * s), (0, 1.1 * s, 2.75 * s), mat("plastic", "#F6F4EE"), 0.02)
    for i in range(14):
        if i % 7 in (2, 6):
            continue
        p.box(f"black{i}", (0.16 * s, 0.45 * s, 0.1 * s), ((-2.25 + i * 0.35) * s, 0.92 * s, 2.84 * s), w, 0.01)
    return p.done((5.8 * s, 2.8 * s))


def christmas_tree(p, s, c, m, rnd):
    p.cyl("trunk", 0.35 * s, 1.0 * s, (0, 0, 0.5 * s), mat("dark-wood"), verts=10)
    for i in range(4):
        p.cone(f"leaves{i}", (2.6 - i * 0.55) * s, 0.15 * s, 2.4 * s, (0, 0, (1.9 + i * 1.5) * s), K.leaf_mat("pine_leaves", "#2E7A3A", "#1A4E24"), verts=14)
    cols = ["#E8342E", "#F2C230", "#2F6DB5", "#F4F4F4"]
    for i in range(12):
        a, z = i * 2.4, 1.6 + (i % 4) * 1.4
        r = (2.2 - (i % 4) * 0.5) * 0.8
        p.sph(f"bauble{i}", 0.18 * s, (math.cos(a) * r * s, math.sin(a) * r * s, z * s), glow(cols[i % 4], 3.0), seg=10)
    p.cone("star", 0.4 * s, 0.0, 0.7 * s, (0, 0, 7.6 * s), glow("#FFD84A", 8.0), verts=5)
    p.light((0, 1.5 * s, 4.0 * s), 160.0 * s * s, "#FFD9A0", 1.0)
    return p.done((5.4 * s, 5.4 * s))


# school and office

def school_desk(p, s, c, m, rnd):
    w = mat(m or "wood", c or "#C9A27A")
    met = mat("metal", "#5A6A7A")
    p.box("top", (2.6 * s, 1.8 * s, 0.15 * s), (0, -1.3 * s, 2.6 * s), w, 0.04)
    for i, (x, y) in enumerate(((-1.1, -2.0), (1.1, -2.0), (-1.1, -0.6), (1.1, -0.6))):
        p.cyl(f"leg{i}", 0.07 * s, 2.5 * s, (x * s, y * s, 1.25 * s), met, verts=8)
    p.box("seat", (1.9 * s, 1.6 * s, 0.15 * s), (0, 0.6 * s, 1.85 * s), w, 0.04)
    p.box("back", (1.9 * s, 0.15 * s, 1.2 * s), (0, -0.15 * s, 2.6 * s), w, 0.04)
    for i, (x, y) in enumerate(((-0.8, -0.1), (0.8, -0.1), (-0.8, 1.3), (0.8, 1.3))):
        p.cyl(f"cleg{i}", 0.06 * s, 1.8 * s, (x * s, y * s, 0.9 * s), met, verts=8)
    return p.done((2.8 * s, 4.4 * s), seat=(0, 1.42 * s, 1.93 * s))


def chalkboard(p, s, c, m, rnd):
    p.box("frame", (8.0 * s, 0.3 * s, 4.0 * s), (0, 0, 5.0 * s), mat("wood", "#8A6A48"), 0.05)
    p.box("board", (7.5 * s, 0.1 * s, 3.5 * s), (0, 0.14 * s, 5.0 * s), mat("plaster", c or "#2E4A3A"), 0.0)
    for i in range(3):
        p.box(f"scribble{i}", ((2.0 + i * 0.9) * s, 0.04 * s, 0.1 * s), ((-1.5 + i * 0.6) * s, 0.2 * s, (6.0 - i * 0.7) * s), mat("plaster", "#E8E8E2"), 0.0)
    p.box("ledge", (7.5 * s, 0.5 * s, 0.15 * s), (0, 0.35 * s, 3.05 * s), mat("wood", "#8A6A48"), 0.03)
    return p.done((8.0 * s, 0.6 * s))


def lockers(p, s, c, m, rnd):
    col = c or "#3E6EA8"
    for i in range(4):
        x = (-2.25 + i * 1.5) * s
        p.box(f"locker{i}", (1.42 * s, 1.6 * s, 6.2 * s), (x, 0, 3.1 * s), mat("metal", col if i % 2 == 0 else shade(col, 0.9)), 0.04)
        for j in range(3):
            p.box(f"vent{i}x{j}", (0.8 * s, 0.06 * s, 0.06 * s), (x, 0.81 * s, (5.3 + j * 0.22) * s), mat("metal", shade(col, 0.6)), 0.0)
        p.box(f"handle{i}", (0.1 * s, 0.1 * s, 0.4 * s), (x + 0.5 * s, 0.84 * s, 3.2 * s), mat("metal", "#C9CDD2"), 0.02)
    return p.done((6.2 * s, 1.8 * s))


def computer_desk(p, s, c, m, rnd):
    w = mat(m or "wood", c or "#E8E2D6")
    p.box("top", (5.0 * s, 2.4 * s, 0.25 * s), (0, 0, 2.75 * s), w, 0.05)
    for sd in (-1, 1):
        p.box(f"side{sd}", (0.25 * s, 2.2 * s, 2.6 * s), (sd * 2.3 * s, 0, 1.3 * s), w, 0.04)
    p.box("monitor", (2.4 * s, 0.2 * s, 1.5 * s), (0, -0.5 * s, 3.95 * s), mat("plastic", "#1A1A1E"), 0.06)
    p.box("display", (2.2 * s, 0.05 * s, 1.3 * s), (0, -0.38 * s, 3.95 * s), glow("#5A9AE8", 2.0), 0.0)
    p.box("neck", (0.25 * s, 0.25 * s, 0.4 * s), (0, -0.55 * s, 3.05 * s), mat("plastic", "#1A1A1E"), 0.03)
    p.box("keyboard", (1.8 * s, 0.6 * s, 0.1 * s), (0, 0.45 * s, 2.93 * s), mat("plastic", "#2A2A2E"), 0.02)
    p.light((0, 0.8 * s, 3.9 * s), 50.0 * s * s, "#8AB8F8", 0.6)
    return p.done((5.2 * s, 2.6 * s))


def office_chair(p, s, c, m, rnd):
    f = mat("fabric", c or "#2A2A2E")
    met = mat("metal", "#3A3A3E")
    p.cyl("base", 0.9 * s, 0.15 * s, (0, 0, 0.2 * s), met, verts=5)
    p.cyl("post", 0.12 * s, 1.5 * s, (0, 0, 1.0 * s), met, verts=10)
    p.box("seat", (1.9 * s, 1.9 * s, 0.35 * s), (0, 0, 1.85 * s), f, 0.15)
    p.box("back", (1.8 * s, 0.3 * s, 2.0 * s), (0, -0.9 * s, 3.1 * s), f, 0.15)
    return p.done((2.0 * s, 2.0 * s), seat=(0, 0.97 * s, 2.03 * s))


def filing_cabinet(p, s, c, m, rnd):
    p.box("body", (1.8 * s, 2.2 * s, 4.4 * s), (0, 0, 2.2 * s), mat("metal", c or "#8A9098"), 0.05)
    for i in range(3):
        p.box(f"drawer{i}", (1.6 * s, 0.06 * s, 1.2 * s), (0, 1.12 * s, (0.8 + i * 1.4) * s), mat("metal", shade(c or "#8A9098", 1.1)), 0.02)
        p.box(f"pull{i}", (0.5 * s, 0.1 * s, 0.1 * s), (0, 1.17 * s, (1.1 + i * 1.4) * s), mat("metal", "#3A3A3E"), 0.02)
    return p.done((1.9 * s, 2.3 * s))


def water_cooler(p, s, c, m, rnd):
    p.box("body", (1.4 * s, 1.4 * s, 3.4 * s), (0, 0, 1.7 * s), mat("plastic", c or "#E8ECEF"), 0.1)
    p.cyl("bottle", 0.6 * s, 1.6 * s, (0, 0, 4.25 * s), mat("glass", "#8CC8F0"), verts=16)
    p.box("tap", (0.3 * s, 0.2 * s, 0.25 * s), (0, 0.75 * s, 2.6 * s), mat("plastic", "#3A7AE0"), 0.03)
    return p.done((1.5 * s, 1.5 * s))


def globe(p, s, c, m, rnd):
    p.cyl("foot", 0.6 * s, 0.15 * s, (0, 0, 0.075 * s), mat("wood", "#8A6A48"), verts=16)
    p.cyl("stem", 0.08 * s, 2.4 * s, (0, 0, 1.3 * s), mat("gold"), verts=8)
    p.sph("earth", 0.8 * s, (0, 0, 3.0 * s), mat("plastic", "#3A7AC8"))
    p.sph("land", 0.5 * s, (0.25 * s, 0.25 * s, 3.15 * s), mat("plastic", "#4E9C3C"), scale=(1.0, 1.0, 0.6))
    return p.done((1.4 * s, 1.4 * s))


# city and outdoors

def fountain(p, s, c, m, rnd):
    st = mat(m or "stone", c or "#B8B2A6")
    p.cyl("basin", 3.2 * s, 1.2 * s, (0, 0, 0.6 * s), st, verts=28)
    p.cyl("water", 2.85 * s, 0.1 * s, (0, 0, 1.12 * s), mat("water", "#5AA8D8"), verts=28)
    p.cyl("column", 0.45 * s, 2.6 * s, (0, 0, 2.3 * s), st, verts=14)
    p.cyl("bowl", 1.3 * s, 0.4 * s, (0, 0, 3.6 * s), st, verts=20)
    p.cone("spout", 0.25 * s, 0.05 * s, 1.0 * s, (0, 0, 4.3 * s), mat("water", "#8CC8F0"), verts=10)
    return p.done((6.5 * s, 6.5 * s))


def mailbox(p, s, c, m, rnd):
    p.box("post", (0.25 * s, 0.25 * s, 3.0 * s), (0, 0, 1.5 * s), mat("wood", "#6A4426"), 0.03)
    p.cyl("box", 0.5 * s, 1.6 * s, (0, 0, 3.4 * s), mat("metal", c or "#2F5D9E"), rot=(math.pi / 2, 0, 0), verts=16)
    p.box("flag", (0.08 * s, 0.4 * s, 0.6 * s), (0.55 * s, -0.2 * s, 3.7 * s), mat("plastic", "#D03A2E"), 0.02)
    return p.done((1.2 * s, 1.8 * s))


def fire_hydrant(p, s, c, m, rnd):
    r = mat("plastic", c or "#D03A2E")
    p.cyl("body", 0.45 * s, 1.8 * s, (0, 0, 0.9 * s), r, verts=14)
    p.sph("cap", 0.48 * s, (0, 0, 1.85 * s), r, scale=(1, 1, 0.6))
    for sd in (-1, 1):
        p.cyl(f"nozzle{sd}", 0.2 * s, 0.5 * s, (sd * 0.55 * s, 0, 1.2 * s), r, rot=(0, math.pi / 2, 0), verts=10)
    return p.done((1.4 * s, 1.0 * s))


def traffic_light(p, s, c, m, rnd, night=False):
    met = mat("metal", "#3A3E44")
    p.cyl("pole", 0.15 * s, 7.5 * s, (0, 0, 3.75 * s), met, verts=10)
    p.box("head", (0.9 * s, 0.8 * s, 2.4 * s), (0, 0.3 * s, 8.4 * s), mat("plastic", "#2A2A2E"), 0.08)
    for i, col in enumerate(("#E8342E", "#F2C230", "#3EC85A")):
        p.cyl(f"lamp{i}", 0.28 * s, 0.1 * s, (0, 0.72 * s, (9.1 - i * 0.72) * s), glow(col, 5.0 if i == 2 else 0.8), rot=(math.pi / 2, 0, 0), verts=14)
    return p.done((1.0 * s, 1.2 * s))


def phone_booth(p, s, c, m, rnd):
    r = mat("plastic", c or "#C0282E")
    p.box("body", (2.6 * s, 2.6 * s, 7.6 * s), (0, 0, 3.8 * s), r, 0.1)
    p.box("roof", (2.8 * s, 2.8 * s, 0.4 * s), (0, 0, 7.8 * s), r, 0.1)
    p.box("sign", (2.0 * s, 0.1 * s, 0.4 * s), (0, 1.33 * s, 7.1 * s), glow("#F6F2EA", 2.0), 0.02)
    for i in range(3):
        p.box(f"pane{i}", (1.8 * s, 0.08 * s, 1.4 * s), (0, 1.32 * s, (1.8 + i * 1.6) * s), mat("glass", "#CFE4F2"), 0.02)
    return p.done((2.9 * s, 2.9 * s))


def dumpster(p, s, c, m, rnd):
    g = mat("metal", c or "#2E6A4A")
    p.box("body", (5.0 * s, 2.8 * s, 2.8 * s), (0, 0, 1.6 * s), g, 0.1)
    p.box("lid", (5.1 * s, 2.9 * s, 0.2 * s), (0, -0.1 * s, 3.1 * s), mat("plastic", "#1E1E22"), 0.05, rot=(0.08, 0, 0))
    for i, (x, y) in enumerate(((-2.0, -1.0), (2.0, -1.0), (-2.0, 1.0), (2.0, 1.0))):
        p.cyl(f"wheel{i}", 0.2 * s, 0.25 * s, (x * s, y * s, 0.2 * s), mat("plastic", "#111111"), rot=(0, math.pi / 2, 0), verts=12)
    return p.done((5.2 * s, 3.0 * s))


def picnic_table(p, s, c, m, rnd):
    w = mat(m or "wood", c or "#A87A4E")
    p.box("top", (6.0 * s, 2.6 * s, 0.25 * s), (0, -1.6 * s, 2.75 * s), w, 0.05)
    for sd in (-1, 1):
        p.box(f"leg{sd}", (0.3 * s, 2.4 * s, 2.6 * s), (sd * 2.5 * s, -1.6 * s, 1.3 * s), w, 0.04)
    p.box("bench", (6.0 * s, 1.1 * s, 0.22 * s), (0, 0.6 * s, 1.85 * s), w, 0.04)
    for sd in (-1, 1):
        p.box(f"bleg{sd}", (0.3 * s, 0.9 * s, 1.75 * s), (sd * 2.5 * s, 0.6 * s, 0.87 * s), w, 0.04)
    return p.done((6.2 * s, 5.4 * s), seat=(0, 1.17 * s, 1.97 * s))


def campfire(p, s, c, m, rnd):
    for i in range(8):
        a = i * math.tau / 8
        p.sph(f"stone{i}", 0.42 * s, (math.cos(a) * 1.2 * s, math.sin(a) * 1.2 * s, 0.25 * s), mat("stone", "#7E7A72"), scale=(1, 1, 0.7))
    for i in range(3):
        p.box(f"log{i}", (2.0 * s, 0.35 * s, 0.35 * s), (0, 0, (0.3 + i * 0.12) * s), mat("dark-wood"), 0.1, rot=(0, 0.25, i * math.tau / 3))
    p.cone("fire", 0.7 * s, 0.0, 1.8 * s, (0, 0, 1.3 * s), glow("#FF8A2A", 12.0), verts=10)
    p.cone("fire2", 0.4 * s, 0.0, 1.2 * s, (0.2 * s, 0.1 * s, 1.06 * s), glow("#FFD25A", 14.0), verts=8)
    p.light((0, 0, 1.6 * s), 520.0 * s * s, "#FF9A4A", 0.6)
    return p.done((3.2 * s, 3.2 * s))


def log(p, s, c, m, rnd):
    p.cyl("body", 0.6 * s, 5.0 * s, (0, 0, 0.55 * s), mat("dark-wood", c or "#6A4426"), rot=(0, math.pi / 2, 0), verts=16)
    for sd in (-1, 1):
        p.cyl(f"end{sd}", 0.55 * s, 0.05 * s, (sd * 2.51 * s, 0, 0.55 * s), mat("wood", "#C9A27A"), rot=(0, math.pi / 2, 0), verts=16)
    return p.done((5.2 * s, 1.4 * s), seat=(0, 0.55 * s, 1.15 * s))


def rubble(p, s, c, m, rnd):
    """A heap of broken bricks and stones (ruins, a collapsed wall, a bombed street)."""
    stone, dark = mat(m or "brick", c or "#7A4A3A"), mat("stone", "#5A5650")
    # Chunks tumble every which way, and two that touch never have faces turned the same way: near-parallel faces
    # that cross each other shimmer along the crossing (the visual check's "surfaces on top of each other"). Unbevelled,
    # a chunk's faces only point along its 3 axes, so comparing axes rules every such pair out.
    laid = []  # (centre, radius, axes)
    for k in range(14):
        for _try in range(40):
            a, r = rnd.uniform(0, math.tau), rnd.uniform(0, 1.2) * s
            h = (1.0 - r / (1.5 * s)) * 0.9 * s
            size = (rnd.uniform(0.5, 1.1) * s, rnd.uniform(0.35, 0.7) * s, rnd.uniform(0.3, 0.55) * s)
            at = Vector((math.cos(a) * r, math.sin(a) * r, 0.15 * s + h * rnd.uniform(0.2, 0.9)))
            rot = (rnd.uniform(0, math.tau), rnd.uniform(0, math.tau), rnd.uniform(0, math.tau))
            axes = list(Euler(rot).to_matrix().col)
            rad = 0.5 * Vector(size).length
            if not any((at - c2).length < rad + r2 and any(abs(u.dot(v)) > 0.99 for u in axes for v in ax2) for c2, r2, ax2 in laid):
                laid.append((at, rad, axes))
                p.box(f"chunk{k}", size, tuple(at), stone if k % 3 else dark, 0.0, rot=rot)  # sharp: a bevel adds slanted faces
                break
    return p.done((3.0 * s, 3.0 * s))


def charred_beam(p, s, c, m, rnd):
    """A burnt roof beam lying across a heap: black, cracked, a few embers still glowing."""
    burnt = mat("dark-wood", c or "#1E1814")
    p.box("beam", (6.0 * s, 0.7 * s, 0.7 * s), (0, 0, 0.9 * s), burnt, 0.06, rot=(0, math.radians(12), math.radians(rnd.uniform(-20, 20))))
    p.box("stub", (1.2 * s, 0.6 * s, 0.6 * s), (-2.8 * s, 0.2 * s, 0.3 * s), burnt, 0.06, rot=(0, 0, 0.4))
    glow_m = glow("#FF5A1A", 3.0)
    for k in range(3):
        p.box(f"ember{k}", (0.3 * s, 0.2 * s, 0.12 * s), ((-1.5 + k * 1.4) * s, 0.36 * s, (0.62 + k * 0.15) * s), glow_m, 0.03)
    return p.done((6.4 * s, 1.6 * s))


def broken_wall(p, s, c, m, rnd):
    """What's left of a wall: a jagged stub of masonry with a broken window gap."""
    wall = mat(m or "brick", c or "#8A5040")
    steps = [rnd.uniform(1.5, 6.5) * s for _ in range(6)]
    for k, h in enumerate(steps):
        p.box(f"col{k}", (1.05 * s, 0.8 * s, h), ((-2.5 + k) * s, 0, h / 2), wall, 0.04)
    return p.done((6.4 * s, 1.2 * s))


def hay_bale(p, s, c, m, rnd):
    p.box("body", (3.0 * s, 1.8 * s, 1.6 * s), (0, 0, 0.8 * s), K.ground_mat("hay", c or "#E2C46A", "#B8963E", scale=1.2, bump=0.5), 0.2)
    for x in (-0.8, 0.8):
        p.box(f"twine{int(x * 10)}", (0.08 * s, 1.84 * s, 1.64 * s), (x * s, 0, 0.8 * s), mat("fabric", "#8A6A3A"), 0.02)
    return p.done((3.2 * s, 2.0 * s))


def scarecrow(p, s, c, m, rnd):
    p.box("post", (0.25 * s, 0.25 * s, 6.0 * s), (0, 0, 3.0 * s), mat("wood", "#8A6A48"), 0.03)
    p.box("bar", (4.0 * s, 0.2 * s, 0.2 * s), (0, 0.15 * s, 4.6 * s), mat("wood", "#8A6A48"), 0.03)
    p.box("shirt", (1.6 * s, 0.9 * s, 1.8 * s), (0, 0.3 * s, 4.0 * s), mat("fabric", c or "#B85A3A"), 0.15)
    p.sph("head", 0.65 * s, (0, 0.3 * s, 5.6 * s), K.ground_mat("burlap", "#D8C08A", "#A8905A", scale=2.0, bump=0.3))
    p.cyl("hat_brim", 1.0 * s, 0.08 * s, (0, 0.3 * s, 6.15 * s), mat("fabric", "#5A4A30"), verts=20)
    p.cone("hat", 0.55 * s, 0.25 * s, 0.7 * s, (0, 0.3 * s, 6.5 * s), mat("fabric", "#5A4A30"), verts=16)
    return p.done((4.2 * s, 1.2 * s))


def pumpkin(p, s, c, m, rnd):
    p.sph("body", 0.8 * s, (0, 0, 0.7 * s), mat("plastic", c or "#E8742A"), scale=(1.2, 1.2, 0.85))
    p.cyl("stem", 0.12 * s, 0.4 * s, (0, 0, 1.45 * s), mat("plastic", "#4E6A2A"), verts=8)
    return p.done((2.0 * s, 2.0 * s))


def market_stall(p, s, c, m, rnd):
    w = mat(m or "wood", "#A87A4E")
    p.box("counter", (5.0 * s, 2.2 * s, 2.8 * s), (0, 0, 1.4 * s), w, 0.06)
    for sd in (-1, 1):
        p.box(f"pole{sd}", (0.25 * s, 0.25 * s, 6.5 * s), (sd * 2.3 * s, -0.9 * s, 3.29 * s), w, 0.03)
    p.wedge("awning", (5.6 * s, 3.2 * s, 0.8 * s), (0, 0.3 * s, 6.6 * s), mat("fabric", c or "#C0392B"))
    cols = ["#E8342E", "#F2C230", "#4E9C3C", "#E8742A"]
    for i in range(8):
        p.sph(f"fruit{i}", 0.3 * s, ((-1.8 + (i % 4) * 1.2) * s, (0.35 - (i // 4) * 0.6) * s, 3.05 * s), mat("plastic", cols[i % 4]), seg=10)
    return p.done((5.8 * s, 3.4 * s))


def swing_set(p, s, c, m, rnd):
    met = mat("metal", c or "#C8423A")
    for i, (x, y) in enumerate(((-3.0, -1.0), (-3.0, 1.0), (3.0, -1.0), (3.0, 1.0))):
        leg = p.cyl(f"leg{i}", 0.12 * s, 7.2 * s, (x * s, y * s * 0.75, 3.5 * s), met, verts=10)
        leg.rotation_euler = (math.atan2(y * 0.25, 7.0), 0, 0)
    p.cyl("top", 0.14 * s, 6.4 * s, (0, 0, 7.05 * s), met, rot=(0, math.pi / 2, 0), verts=10)
    for k, x in enumerate((-1.4, 1.4)):
        for sd in (-1, 1):
            p.cyl(f"rope{k}{sd}", 0.03 * s, 4.6 * s, ((x + sd * 0.55) * s, 0, 4.7 * s), mat("fabric", "#E8DCC0"), verts=6)
        p.box(f"seat{k}", (1.4 * s, 0.6 * s, 0.14 * s), (x * s, 0, 2.38 * s), mat("plastic", "#2E3A4E"), 0.04)
    return p.done((6.6 * s, 2.6 * s))


def slide(p, s, c, m, rnd):
    met = mat("metal", "#8A9098")
    p.box("platform", (1.8 * s, 1.8 * s, 0.2 * s), (0, -2.5 * s, 4.0 * s), met, 0.04)
    for i, (x, y) in enumerate(((-0.8, -3.3), (0.8, -3.3), (-0.8, -1.7), (0.8, -1.7))):
        p.cyl(f"post{i}", 0.08 * s, 4.0 * s, (x * s, y * s, 2.0 * s), met, verts=8)
    p.box("chute", (1.4 * s, 5.6 * s, 0.15 * s), (0, 0.3 * s, 2.1 * s), mat("plastic", c or "#F2C230"), 0.05, rot=(-0.72, 0, 0))
    for i in range(5):
        p.box(f"rung{i}", (1.6 * s, 0.1 * s, 0.1 * s), (0, -3.35 * s, (0.6 + i * 0.75) * s), met, 0.02)
    return p.done((2.0 * s, 7.0 * s))


def bus_stop(p, s, c, m, rnd):
    met = mat("metal", "#5A6A7A")
    for sd in (-1, 1):
        p.box(f"post{sd}", (0.2 * s, 0.2 * s, 6.5 * s), (sd * 2.8 * s, -0.8 * s, 3.25 * s), met, 0.03)
    p.box("roof", (6.4 * s, 2.4 * s, 0.25 * s), (0, 0, 6.6 * s), mat("glass", "#9ABCD0"), 0.04)
    p.box("back", (5.6 * s, 0.1 * s, 4.0 * s), (0, -0.9 * s, 3.4 * s), mat("glass", "#CFE4F2"), 0.02)
    p.box("bench", (4.0 * s, 1.0 * s, 0.2 * s), (0, -0.2 * s, 1.85 * s), mat("wood", "#A87A4E"), 0.04)
    p.box("sign", (1.0 * s, 0.1 * s, 0.8 * s), (2.8 * s, -0.68 * s, 5.2 * s), mat("plastic", c or "#2F6DB5"), 0.03)
    return p.done((6.6 * s, 2.6 * s), seat=(0, 0.3 * s, 1.95 * s))


# history, fantasy and science

def anvil(p, s, c, m, rnd):
    met = mat("metal", c or "#3A3A3E")
    p.box("stump", (1.6 * s, 1.6 * s, 1.8 * s), (0, 0, 0.9 * s), mat("dark-wood"), 0.1)
    p.box("waist", (0.8 * s, 0.7 * s, 0.6 * s), (0, 0, 2.1 * s), met, 0.05)
    p.box("face", (2.2 * s, 0.9 * s, 0.5 * s), (0.2 * s, 0, 2.6 * s), met, 0.06)
    p.cone("horn", 0.4 * s, 0.05 * s, 1.0 * s, (-1.35 * s, 0, 2.6 * s), met, rot=(0, -math.pi / 2, 0), verts=12)
    return p.done((2.6 * s, 1.8 * s))


def cauldron(p, s, c, m, rnd):
    met = mat("metal", "#2A2A2E")
    p.sph("pot", 1.3 * s, (0, 0, 1.3 * s), met, scale=(1, 1, 0.85))
    p.cyl("rim", 1.1 * s, 0.2 * s, (0, 0, 2.3 * s), met, verts=24)
    p.cyl("brew", 0.98 * s, 0.1 * s, (0, 0, 2.28 * s), glow(c or "#6CE85A", 4.0), verts=24)
    for i in range(3):
        a = i * math.tau / 3
        p.cyl(f"leg{i}", 0.12 * s, 0.6 * s, (math.cos(a) * 0.8 * s, math.sin(a) * 0.8 * s, 0.3 * s), met, verts=8)
    p.light((0, 0, 3.0 * s), 160.0 * s * s, c or "#6CE85A", 0.6)
    return p.done((2.8 * s, 2.8 * s))


def spinning_wheel(p, s, c, m, rnd):
    w = mat("wood", c or "#A87A4E")
    p.box("bench", (3.0 * s, 1.0 * s, 0.25 * s), (0, 0, 1.6 * s), w, 0.04)
    for i, x in enumerate((-1.2, 1.2)):
        p.box(f"leg{i}", (0.2 * s, 0.9 * s, 1.5 * s), (x * s, 0, 0.75 * s), w, 0.03)
    p.cyl("wheel", 1.3 * s, 0.12 * s, (0.6 * s, 0, 3.2 * s), w, rot=(0, math.pi / 2, 0), verts=24)
    p.cyl("hub", 0.2 * s, 0.4 * s, (0.6 * s, 0, 3.2 * s), w, rot=(0, math.pi / 2, 0), verts=10)
    p.box("upright", (0.2 * s, 0.25 * s, 1.6 * s), (0.6 * s, 0, 2.5 * s), w, 0.03)
    return p.done((3.2 * s, 1.2 * s))


def coffin(p, s, c, m, rnd):
    w = mat(m or "dark-wood", c)
    p.box("body", (2.4 * s, 6.0 * s, 1.4 * s), (0, 0, 0.7 * s), w, 0.1)
    p.box("lid", (2.5 * s, 6.1 * s, 0.25 * s), (0, 0, 1.5 * s), mat(m or "dark-wood", shade(c or DEFAULT["dark-wood"], 1.15)), 0.06)
    p.box("cross_v", (0.25 * s, 1.6 * s, 0.08 * s), (0, -1.6 * s, 1.66 * s), mat("gold"), 0.02)
    p.box("cross_h", (1.0 * s, 0.25 * s, 0.08 * s), (0, -1.95 * s, 1.67 * s), mat("gold"), 0.02)
    return p.done((2.6 * s, 6.2 * s))


def sarcophagus(p, s, c, m, rnd):
    st = mat(m or "gold", c or "#C9A227")
    p.box("base", (2.8 * s, 6.4 * s, 1.8 * s), (0, 0, 0.9 * s), mat("stone", "#B8A882"), 0.1)
    p.box("lid", (2.6 * s, 6.2 * s, 0.6 * s), (0, 0, 2.1 * s), st, 0.2)
    p.sph("face", 0.7 * s, (0, -2.2 * s, 2.5 * s), st, scale=(1, 0.8, 0.5))
    for i in range(4):
        p.box(f"band{i}", (2.65 * s, 0.25 * s, 0.62 * s), (0, (-0.9 + i * 0.9) * s, 2.1 * s), mat("plastic", "#2E4A8A"), 0.05)
    return p.done((3.0 * s, 6.6 * s))


def pyramid(p, s, c, m, rnd):
    p.cone("body", 30.0 * s, 0.5 * s, 28.0 * s, (0, 0, 14.0 * s), mat(m or "sand", c or "#D8B47A"), verts=4, rot=(0, 0, math.pi / 4))
    return p.done((44.0 * s, 44.0 * s))


def obelisk(p, s, c, m, rnd):
    st = mat(m or "stone", c or "#C8B48A")
    p.box("base", (3.0 * s, 3.0 * s, 1.0 * s), (0, 0, 0.5 * s), st, 0.08)
    p.cone("shaft", 1.0 * s, 0.7 * s, 12.0 * s, (0, 0, 7.0 * s), st, verts=4, rot=(0, 0, math.pi / 4))
    p.cone("tip", 0.72 * s, 0.0, 1.4 * s, (0, 0, 13.7 * s), mat("gold"), verts=4, rot=(0, 0, math.pi / 4))
    return p.done((3.2 * s, 3.2 * s))


def ship(p, s, c, m, rnd):
    w = mat(m or "dark-wood", c or "#6A4426")
    p.box("hull", (8.0 * s, 26.0 * s, 4.0 * s), (0, 0, 1.2 * s), w, 1.2)
    p.wedge("bow", (8.0 * s, 6.0 * s, 4.0 * s), (0, 16.0 * s, 1.2 * s), w, rot=(0, 0, math.pi))
    p.box("deck", (7.0 * s, 24.0 * s, 0.4 * s), (0, 0, 3.3 * s), mat("wood", "#C9A27A"), 0.1)
    for i, y in enumerate((-6.0, 5.0)):
        p.cyl(f"mast{i}", 0.4 * s, 16.0 * s, (0, y * s, 11.0 * s), w, verts=12)
        p.box(f"sail{i}", (9.0 * s, 0.2 * s, 8.0 * s), (0, (y + 0.4) * s, 12.5 * s), mat("fabric", "#F2EAD3"), 0.05)
    return p.done((9.0 * s, 34.0 * s))


def anchor(p, s, c, m, rnd):
    met = mat("metal", c or "#3A3A3E")
    p.box("shank", (0.3 * s, 0.3 * s, 3.4 * s), (0, 0, 1.9 * s), met, 0.05)
    p.cyl("ring", 0.35 * s, 0.15 * s, (0, 0, 3.8 * s), met, rot=(math.pi / 2, 0, 0), verts=14)
    p.box("stock", (1.6 * s, 0.25 * s, 0.25 * s), (0, 0, 3.3 * s), met, 0.04)
    for sd in (-1, 1):
        p.box(f"arm{sd}", (1.3 * s, 0.3 * s, 0.3 * s), (sd * 0.6 * s, 0, 0.6 * s), met, 0.05, rot=(0, -sd * 0.5, 0))
    return p.done((2.6 * s, 0.6 * s))


def cannon(p, s, c, m, rnd):
    met = mat("metal", c or "#2A2A2E")
    p.cyl("barrel", 0.55 * s, 4.0 * s, (0, 0.6 * s, 2.0 * s), met, rot=(-math.pi / 2 + 0.2, 0, 0), verts=16)
    p.box("carriage", (1.8 * s, 3.2 * s, 1.0 * s), (0, 0, 1.0 * s), mat("dark-wood"), 0.08)
    for sd in (-1, 1):
        p.cyl(f"wheel{sd}", 0.9 * s, 0.25 * s, (sd * 1.05 * s, 0.4 * s, 0.9 * s), mat("dark-wood"), rot=(0, math.pi / 2, 0), verts=18)
    return p.done((2.6 * s, 4.4 * s))


def castle_wall(p, s, c, m, rnd):
    st = mat(m or "stone", c or "#9A948A")
    p.box("wall", (24.0 * s, 3.0 * s, 10.0 * s), (0, 0, 5.0 * s), st, 0.1)
    for i in range(9):
        p.box(f"merlon{i}", (1.6 * s, 3.2 * s, 1.6 * s), ((-11.2 + i * 2.8) * s, 0, 10.7 * s), st, 0.08)
    for sd in (-1, 1):
        p.cyl(f"tower{sd}", 3.0 * s, 14.0 * s, (sd * 13.0 * s, 0, 7.05 * s), st, verts=20)
        p.cone(f"roof{sd}", 3.6 * s, 0.0, 5.0 * s, (sd * 13.0 * s, 0, 16.5 * s), mat("brick", "#4E5A7A"), verts=20)
    p.box("gate", (4.0 * s, 0.4 * s, 6.0 * s), (0, 1.55 * s, 3.0 * s), mat("dark-wood"), 0.05)
    return p.done((32.0 * s, 6.4 * s))


def telescope(p, s, c, m, rnd):
    met = mat("metal", c or "#C9A227")
    for i in range(3):
        a = i * math.tau / 3
        leg = p.cyl(f"leg{i}", 0.08 * s, 3.6 * s, (math.cos(a) * 0.6 * s, math.sin(a) * 0.6 * s, 1.7 * s), mat("dark-wood"), verts=8)
        leg.rotation_euler = (math.sin(a) * 0.3, -math.cos(a) * 0.3, 0)
    p.cyl("tube", 0.35 * s, 3.4 * s, (0, 0.6 * s, 3.9 * s), met, rot=(-1.0, 0, 0), verts=16)
    p.cyl("lens", 0.4 * s, 0.3 * s, (0, 2.0 * s, 4.75 * s), mat("metal", "#2A2A2E"), rot=(-1.0, 0, 0), verts=16)
    return p.done((1.6 * s, 3.0 * s))


def lab_table(p, s, c, m, rnd):
    p.box("top", (5.6 * s, 2.4 * s, 0.25 * s), (0, 0, 2.75 * s), mat("plastic", c or "#2A2A2E"), 0.05)
    p.box("body", (5.2 * s, 2.0 * s, 2.55 * s), (0, 0, 1.28 * s), mat("plastic", "#E8ECEF"), 0.05)
    cols = ["#6CE85A", "#5AA8F0", "#F25C8C", "#F2C230"]
    for i in range(4):
        x = (-2.0 + i * 1.3) * s
        p.cyl(f"flask{i}", 0.25 * s, 0.6 * s, (x, -0.3 * s, 3.2 * s), mat("glass", "#E8F4FA"), verts=12)
        p.cyl(f"liquid{i}", 0.21 * s, 0.35 * s, (x, -0.3 * s, 3.1 * s), glow(cols[i], 2.5), verts=12)
    p.light((0, 1.0 * s, 3.6 * s), 80.0 * s * s, "#8AF0B0", 0.8)
    return p.done((5.8 * s, 2.6 * s))


def rocket(p, s, c, m, rnd):
    body = mat("plastic", c or "#F2F2F0")
    p.cyl("body", 2.0 * s, 14.0 * s, (0, 0, 9.0 * s), body, verts=24)
    p.cone("nose", 2.0 * s, 0.0, 5.0 * s, (0, 0, 18.5 * s), mat("plastic", "#D03A2E"), verts=24)
    for i in range(4):
        a = i * math.tau / 4
        p.wedge(f"fin{i}", (0.4 * s, 3.0 * s, 4.0 * s), (math.cos(a) * 2.6 * s, math.sin(a) * 2.6 * s, 3.5 * s), mat("plastic", "#D03A2E"), rot=(0, 0, a + math.pi / 2))
    p.cyl("window", 0.8 * s, 0.2 * s, (0, 1.95 * s, 12.0 * s), mat("glass", "#5AA8F0"), rot=(math.pi / 2, 0, 0), verts=16)
    p.cone("flame", 1.6 * s, 0.0, 3.0 * s, (0, 0, 0.5 * s), glow("#FF8A2A", 10.0), rot=(math.pi, 0, 0), verts=16)
    return p.done((7.0 * s, 7.0 * s))


def hospital_bed(p, s, c, m, rnd):
    met = mat("metal", "#C9CDD2")
    p.box("frame", (3.6 * s, 7.0 * s, 0.4 * s), (0, 0, 2.0 * s), met, 0.06)
    p.box("mattress", (3.3 * s, 6.6 * s, 0.6 * s), (0, 0, 2.5 * s), mat("fabric", "#F4F4F2"), 0.2)
    p.box("blanket", (3.5 * s, 4.0 * s, 0.25 * s), (0, 1.2 * s, 2.9 * s), mat("fabric", c or "#8AB8D8"), 0.12)
    p.box("headboard", (3.6 * s, 0.25 * s, 2.0 * s), (0, -3.4 * s, 3.0 * s), met, 0.05)
    for i, (x, y) in enumerate(((-1.6, -3.2), (1.6, -3.2), (-1.6, 3.2), (1.6, 3.2))):
        p.cyl(f"leg{i}", 0.08 * s, 1.8 * s, (x * s, y * s, 0.9 * s), met, verts=8)
    return p.done((3.8 * s, 7.2 * s))


def mine_cart(p, s, c, m, rnd):
    met = mat("metal", c or "#5A4A3A")
    for sd in (-1, 1):
        p.box(f"rail{sd}", (0.2 * s, 9.0 * s, 0.2 * s), (sd * 1.2 * s, 0, 0.1 * s), mat("metal", "#6A6A6E"), 0.03)
    for i in range(6):
        p.box(f"tie{i}", (3.4 * s, 0.4 * s, 0.15 * s), (0, (-3.75 + i * 1.5) * s, 0.06 * s), mat("dark-wood"), 0.03)
    p.box("bin", (2.8 * s, 3.6 * s, 2.0 * s), (0, 0, 1.75 * s), met, 0.1)
    p.sph("ore", 1.2 * s, (0, 0, 2.7 * s), mat("stone", "#4A4652"), scale=(1.0, 1.3, 0.5))
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.cyl(f"wheel{sx}{sy}", 0.45 * s, 0.2 * s, (sx * 1.2 * s, sy * 1.2 * s, 0.55 * s), mat("metal", "#2A2A2E"), rot=(0, math.pi / 2, 0), verts=14)
    return p.done((3.6 * s, 9.2 * s))


def shop_shelf(p, s, c, m, rnd):
    w = mat("metal", "#E8ECEF")
    p.box("back", (5.6 * s, 0.2 * s, 6.0 * s), (0, -0.7 * s, 3.0 * s), w, 0.04)
    cols = ["#E8342E", "#F2C230", "#2F6DB5", "#4E9C3C", "#E8742A", "#8A4AA0"]
    for k in range(4):
        z = (0.4 + k * 1.5) * s
        p.box(f"shelf{k}", (5.6 * s, 1.5 * s, 0.12 * s), (0, 0, z), w, 0.02)
        for j in range(7):
            p.box(f"item{k}x{j}", (0.55 * s, 0.9 * s, (0.6 + 0.3 * ((j + k) % 3)) * s), ((-2.4 + j * 0.8) * s, 0.05 * s, z + (0.38 + 0.15 * ((j + k) % 3)) * s),
                  mat("plastic", cols[(j + k * 2) % len(cols)]), 0.05)
    return p.done((5.8 * s, 1.7 * s))


def cash_register(p, s, c, m, rnd):
    p.box("counter", (3.4 * s, 2.0 * s, 2.8 * s), (0, 0, 1.4 * s), mat("wood", c or "#B98F5E"), 0.06)
    p.box("register", (1.4 * s, 1.2 * s, 0.7 * s), (0, -0.1 * s, 3.2 * s), mat("plastic", "#2A2A2E"), 0.08)
    p.box("screen", (0.9 * s, 0.1 * s, 0.5 * s), (0, -0.35 * s, 3.85 * s), glow("#6CE85A", 2.0), 0.02)
    return p.done((3.5 * s, 2.1 * s))


def display_case(p, s, c, m, rnd):
    p.box("base", (4.0 * s, 2.0 * s, 2.0 * s), (0, 0, 1.0 * s), mat(m or "dark-wood", c), 0.06)
    p.box("glass", (3.8 * s, 1.8 * s, 1.4 * s), (0, 0, 2.72 * s), mat("glass", "#E0F0FA"), 0.03)
    for i in range(3):
        p.sph(f"item{i}", 0.3 * s, ((-1.2 + i * 1.2) * s, 0, 2.35 * s), mat("gold"), seg=12)
    return p.done((4.2 * s, 2.2 * s))


def cake(p, s, c, m, rnd):
    p.cyl("stand", 0.9 * s, 2.6 * s, (0, 0, 1.3 * s), mat("wood", "#E8E2D6"), verts=16)
    p.cyl("layer0", 1.1 * s, 0.6 * s, (0, 0, 2.9 * s), mat("plastic", c or "#F6E6EE"), verts=24)
    p.cyl("layer1", 0.75 * s, 0.5 * s, (0, 0, 3.45 * s), mat("plastic", c or "#F6E6EE"), verts=24)
    for i in range(5):
        a = i * math.tau / 5
        p.cyl(f"candle{i}", 0.05 * s, 0.35 * s, (math.cos(a) * 0.45 * s, math.sin(a) * 0.45 * s, 3.85 * s), mat("plastic", "#5AA8F0"), verts=6)
        p.sph(f"flame{i}", 0.06 * s, (math.cos(a) * 0.45 * s, math.sin(a) * 0.45 * s, 4.08 * s), glow("#FFB347", 10.0), seg=8)
    return p.done((2.3 * s, 2.3 * s))


def balloons(p, s, c, m, rnd):
    cols = [c] if c else ["#E8342E", "#F2C230", "#2F6DB5", "#F25C8C", "#4E9C3C"]
    p.box("weight", (0.4 * s, 0.4 * s, 0.3 * s), (0, 0, 0.15 * s), mat("plastic", "#8A8A8E"), 0.05)
    for i in range(5):
        a = i * math.tau / 5
        x, y, z = math.cos(a) * 0.6 * s, math.sin(a) * 0.6 * s, (5.5 + 0.4 * (i % 2)) * s
        p.cyl(f"string{i}", 0.015 * s, z - 0.3 * s, (x / 2, y / 2, z / 2), mat("plastic", "#F4F4F4"), verts=4)
        p.sph(f"balloon{i}", 0.55 * s, (x, y, z), mat("plastic", cols[i % len(cols)]), scale=(1, 1, 1.2))
    return p.done((2.4 * s, 2.4 * s))


def gift(p, s, c, m, rnd):
    p.box("box", (1.6 * s, 1.6 * s, 1.4 * s), (0, 0, 0.7 * s), mat("plastic", c or "#C0392B"), 0.05)
    p.box("ribbon_x", (1.65 * s, 0.25 * s, 1.45 * s), (0, 0, 0.71 * s), mat("plastic", "#F2C230"), 0.02)
    p.box("ribbon_y", (0.25 * s, 1.67 * s, 1.47 * s), (0, 0, 0.74 * s), mat("plastic", "#F2C230"), 0.02)
    p.sph("bow", 0.3 * s, (0, 0, 1.55 * s), mat("plastic", "#F2C230"), scale=(1.4, 0.8, 0.6))
    return p.done((1.8 * s, 1.8 * s))


def ladder(p, s, c, m, rnd):
    w = mat("wood", c or "#C9A27A")
    for sd in (-1, 1):
        p.box(f"rail{sd}", (0.2 * s, 0.25 * s, 8.0 * s), (sd * 0.8 * s, -0.4 * s, 3.95 * s), w, 0.03, rot=(0.12, 0, 0))
    for i in range(8):
        p.box(f"rung{i}", (1.5 * s, 0.18 * s, 0.18 * s), (0, (-0.4 + 0.46 - i * 0.12) * s, (0.6 + i * 0.95) * s), w, 0.03)
    return p.done((2.0 * s, 1.6 * s))


SHAPES = {"box", "cylinder", "sphere", "cone", "wedge"}


def custom(p, s, c, m, rnd, parts=()):
    """Anything else, from basic shapes: [{shape, size [x,y,z], at [x,y,z] (centre, z up from the floor), color, material}]."""
    w = d = 1.0
    for i, q in enumerate(parts[:40]):
        shape = q.get("shape", "box") if q.get("shape") in SHAPES else "box"
        sz = [max(0.05, min(30.0, float(v))) * s for v in (list(q.get("size") or [1, 1, 1]) + [1, 1, 1])[:3]]
        at = [max(-30.0, min(30.0, float(v))) * s for v in (list(q.get("at") or [0, 0, sz[2] / 2 / s]) + [0, 0, 0])[:3]]
        mm = mat(q.get("material") or m or "plastic", q.get("color") or c)
        if shape == "box":
            ob = p.box(f"p{i}", sz, at, mm)
        elif shape == "cylinder":
            ob = p.cyl(f"p{i}", sz[0] / 2, sz[2], at, mm)
        elif shape == "sphere":
            ob = p.sph(f"p{i}", 0.5, at, mm, scale=tuple(sz))
        elif shape == "cone":
            ob = p.cone(f"p{i}", sz[0] / 2, 0.0, sz[2], at, mm)
        else:
            ob = p.wedge(f"p{i}", sz, at, mm)
        if q.get("slides"):  # a bolt's bar and grip: motion.py slides them (shot.object_moves "bolt-lock" / "bolt-unlock" / "bolt-check")
            ob["slides"] = True
        w, d = max(w, abs(at[0]) * 2 + sz[0]), max(d, abs(at[1]) * 2 + sz[1])
    if not p.parts:
        p.box("p0", (2.0 * s, 2.0 * s, 2.0 * s), (0, 0, 1.0 * s), mat(m or "plastic", c))
    return p.done((w, d))


# ----------------------------------------------------------------------------- era buildings (overhaul P2, "places")
# Every place is still made for its story (owner, 2026-12-03: custom places connect with the story better than
# ready-made ones). What changes is the quality of the parts the director puts together: buildings in the style of
# their era, shops with their names painted on them, a workshop's oven glowing in its open front.
# The front of every building faces +Y. Details on a front stick out by different amounts (beams 0.08, rails 0.11,
# braces 0.095, sills 0.14 ...) so no two faces ever lie on each other (the visual check's shimmer rule).

ERAS = ("ancient", "medieval", "early-modern", "industrial", "war-era", "modern")
_ERA_LOOK = {  # walls, ground floor, roof, trim, door
    "ancient": ("stone", "#D9C9A3", "stone", "#C9B993", "#B8A880", "#CFC2A0", "#3A2C20"),
    "medieval": ("plaster", "#E9DFC8", "stone", "#9C948A", "#4A3B33", "#3B2A1E", "#4A3424"),
    "early-modern": ("plaster", "#EADFC6", "stone", "#A39A8E", "#4E3E34", "#3A281C", "#3E2A1C"),
    "industrial": ("brick", "#9A4E3C", "brick", "#8A4434", "#4A4E58", "#E8E2D6", "#2E4A3A"),
    "war-era": ("stone", "#B9B2A4", "stone", "#A8A090", "#6A6660", "#D8D2C4", "#3A3A3E"),
    "modern": ("concrete", "#C8CCD0", "concrete", "#B0B6BC", "#7A8088", "#E8ECEF", "#2A2E34"),
}


def _era(era):
    return era if era in _ERA_LOOK else "industrial"


def label_text(p, text, at, width, height, color="#F2E2B0", depth=0.05):
    """Words painted on a sign: a text mesh fitted into width x height, centred on `at`, facing +Y (readable from the
    street). Blender's own font; letters, numbers and simple punctuation (the director cleans the label)."""
    text = (text or "").strip()[:28]
    if not text:
        return None
    cu = bpy.data.curves.new(f"{p.name}_label", "FONT")
    cu.body = text
    cu.align_x, cu.align_y = "CENTER", "CENTER"
    cu.size = 1.0
    tmp = bpy.data.objects.new(f"{p.name}_label_tmp", cu)
    # the words are measured and made in a scene of their own: in the video's scene every sign updated the whole town
    # twice (160 signs, half a minute of the true facts video's build)
    fit = bpy.data.scenes.new("_label_fit")
    fit.collection.objects.link(tmp)
    with bpy.context.temp_override(scene=fit, view_layer=fit.view_layers[0]):
        dg = bpy.context.evaluated_depsgraph_get()
    dims = tmp.evaluated_get(dg).dimensions
    w, h = max(dims.x, 1e-3), max(dims.y, 1e-3)
    k = min(width * 0.88 / w, height * 0.7 / h)
    cu.extrude = depth / (2 * k)
    dg.update()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.batch_remove([tmp, cu, fit])
    ob = bpy.data.objects.new(f"{p.name}_label", me)
    p.col.objects.link(ob)
    me.materials.append(mat("plastic", color))
    ob.scale = (k, k, k)
    ob.rotation_euler = (math.pi / 2, 0, math.pi)  # text +X runs along -X, its up along +Z, its face toward +Y
    ob.location = at
    return p._add(ob)


def _windows(p, s, era, w, front, floors, rnd, night, skip=(), z0=2.3):
    """Rows of windows in the era's style across a front at y = front. skip: (floor, column) left blank (doors)."""
    cols = max(2, int(w / (3.3 * s)))
    lit = glow("#FFD58A", 1.3)
    for f in range(floors):
        for i in range(cols):
            if (f, i) in skip:
                continue
            x = (-(cols - 1) / 2 + i) * (w / cols)
            z = (z0 + f * 4.0) * s
            # an unlit window is dark glass you can't see through (clear glass would show the wall behind it)
            pane = lit if night and rnd.random() < 0.45 else mat("plastic", "#2A3440")
            tag = f"w{f}x{i}"
            if era == "ancient":
                p.box(tag, (0.9 * s, 0.2 * s, 1.2 * s), (x, front + 0.04 * s, z), lit if pane is lit else mat("plastic", "#2A2420"), 0.02)
            elif era in ("medieval", "early-modern"):
                p.box(tag, (1.2 * s, 0.2 * s, 1.5 * s), (x, front + 0.03 * s, z), pane, 0.02)
                dw = mat("dark-wood", "#3B2A1E")
                # the leaded cross: a little shorter than the glass, so no bar face lies on a glass face
                p.box(f"{tag}v", (0.12 * s, 0.24 * s, 1.42 * s), (x, front + 0.07 * s, z), dw, 0.01)
                p.box(f"{tag}h", (1.12 * s, 0.26 * s, 0.12 * s), (x, front + 0.085 * s, z), dw, 0.01)
            elif era == "industrial":
                p.box(tag, (1.3 * s, 0.2 * s, 2.3 * s), (x, front + 0.03 * s, z + 0.2 * s), pane, 0.02)
                white = mat("plastic", "#EDE7DA")
                p.box(f"{tag}m", (1.22 * s, 0.25 * s, 0.12 * s), (x, front + 0.075 * s, z + 0.2 * s), white, 0.01)  # sash rail
                p.box(f"{tag}s", (1.6 * s, 0.45 * s, 0.18 * s), (x, front + 0.12 * s, z - 1.0 * s), mat("stone", "#D8D0C0"), 0.02)  # sill
            elif era == "war-era":
                p.box(tag, (1.8 * s, 0.2 * s, 2.0 * s), (x, front + 0.03 * s, z), pane, 0.02)
                for j, dx in enumerate((-0.3, 0.3)):
                    p.box(f"{tag}m{j}", (0.08 * s, 0.24 * s, 1.92 * s), (x + dx * s, front + 0.07 * s, z), mat("metal", "#3A3E44"), 0.005)
                p.box(f"{tag}s", (2.1 * s, 0.4 * s, 0.16 * s), (x, front + 0.11 * s, z - 1.05 * s), mat("concrete", "#C8C2B4"), 0.02)
            else:  # modern: a band of glass per floor
                if i == 0:
                    p.box(f"band{f}", (w * 0.9, 0.2 * s, 2.6 * s), (0, front + 0.03 * s, z), pane, 0.02)
                    p.box(f"band{f}r", (w * 0.88, 0.26 * s, 0.14 * s), (0, front + 0.08 * s, z + 1.4 * s), mat("metal", "#8A9098"), 0.01)


def _facade(p, s, c, m, rnd, era, w, d, floors, night, door=True, ground_windows=True, gable=None):
    """One era building: body, its windows, a door, a roof. Returns (front y, total height)."""
    era = _era(era)
    wk, wc, gk, gc, roof_c, trim_c, door_c = _ERA_LOOK[era]
    wall = mat(m or wk, c or wc)
    h = floors * 4.0 * s
    front = d / 2
    timber = era in ("medieval", "early-modern")
    gable = timber or era == "industrial" and floors <= 3 if gable is None else gable
    if timber and floors >= 2:  # a stone ground floor, the upper floors jut out over the street
        p.box("ground", (w, d, 4.0 * s), (0, 0, 2.0 * s), mat(gk, gc), 0.06)
        p.box("body", (w + 0.3 * s, d + 0.8 * s, h - 4.0 * s), (0, 0.5 * s, 4.0 * s + (h - 4.0 * s) / 2), wall, 0.06)
        upper_front = front + 0.9 * s
        dw = mat("dark-wood", trim_c)
        cols = max(2, int(w / (3.3 * s)))
        for f in range(1, floors):
            zf = f * 4.0 * s
            p.box(f"beam{f}", (w + 0.42 * s, 0.36 * s, 0.3 * s), (0, upper_front + 0.08 * s, zf + 0.2 * s), dw, 0.02)  # its underside clear of the floor's
            for i in range(cols + 1):
                x = (-cols / 2 + i) * (w / cols)
                p.box(f"post{f}x{i}", (0.28 * s, 0.24 * s, 4.0 * s - 0.3 * s), (x, upper_front + 0.11 * s, zf + 2.15 * s), dw, 0.02)
        _windows(p, s, era, w, upper_front, floors, rnd, night, skip={(0, i) for i in range(9)})
        if ground_windows:
            _windows(p, s, era, w, front, 1, rnd, night, skip={(0, max(2, int(w / (3.3 * s))) // 2)} if door else set())
    else:
        p.box("body", (w, d, h), (0, 0, h / 2), wall, 0.06)
        skip = set()
        cols = max(2, int(w / (3.3 * s)))
        if door:
            skip.add((0, cols // 2))
        if not ground_windows:
            skip |= {(0, i) for i in range(cols)}
        _windows(p, s, era, w, front, floors, rnd, night, skip=skip)
        if era in ("industrial", "war-era"):  # stone bands between the floors
            for f in range(1, floors):
                p.box(f"band{f}x", (w + 0.2 * s, 0.25 * s, 0.25 * s), (0, front + 0.06 * s, f * 4.0 * s), mat("stone", trim_c), 0.02)
        if era == "ancient":
            for i, x in enumerate((-w / 2 + 0.6 * s, w / 2 - 0.6 * s)):
                p.cyl(f"pillar{i}", 0.45 * s, h, (x, front + 0.5 * s, h / 2), mat("stone", trim_c), verts=16)
    if door:
        dz = 1.7 * s - 0.03
        if era == "ancient":
            p.box("door", (2.0 * s, 0.25 * s, 3.4 * s), (0, front + 0.05 * s, dz), mat("plastic", "#2A2018"), 0.02)
        elif era in ("war-era", "modern"):
            p.box("door", (2.4 * s, 0.25 * s, 3.4 * s), (0, front + 0.06 * s, dz), mat("plastic", "#2A3440") if era == "modern" else mat("dark-wood", door_c), 0.03)
        else:
            p.box("door", (1.9 * s, 0.3 * s, 3.4 * s), (0, front + 0.07 * s, dz), mat("dark-wood" if timber else "wood", door_c), 0.04)
            if era == "industrial":
                p.box("fanlight", (1.9 * s, 0.22 * s, 0.6 * s), (0, front + 0.05 * s, 3.75 * s), glow("#FFD58A", 1.0) if night else mat("plastic", "#2A3440"), 0.02)
    # roof
    top = h
    if gable:
        rw, rd, rh = w + 0.8 * s, (d + (0.9 * s if timber else 0)) / 2 + 0.5 * s, (3.8 if timber else 2.6) * s
        yc = 0.45 * s if timber else 0.0
        rm = mat("tile" if not timber else "wood", roof_c)
        p.wedge("roof_f", (rw, rd, rh), (0, yc + rd / 2, h + rh / 2), rm)
        p.wedge("roof_b", (rw, rd, rh), (0, yc - rd / 2, h + rh / 2), rm, rot=(0, 0, math.pi))
        top = h + rh
        if era != "ancient":
            p.box("roof_chimney", (1.0 * s, 1.0 * s, 2.6 * s), (w / 2 - 1.2 * s, yc - 0.6 * s, h + rh * 0.6 + 0.4 * s), mat("brick", "#7A3E30"), 0.04)
    else:
        p.box("roof_slab", (w + 0.5 * s, d + 0.5 * s, 0.4 * s), (0, 0, h + 0.2 * s), mat("stone", trim_c), 0.04)
        top = h + 0.4 * s
        if era in ("war-era", "ancient"):
            p.box("roof_parapet", (w + 0.5 * s, 0.4 * s, 0.9 * s), (0, front + 0.05 * s, h + 0.85 * s), mat("stone", trim_c), 0.03)
    return front + (0.9 * s if timber and floors >= 2 else 0.0), top


def _board(p, s, label, x, front, z, width):
    """A dark painted name board on a front, its words in gold."""
    p.box("board", (width, 0.3 * s, 1.0 * s), (x, front + 0.15 * s, z), mat("wood", "#2E2620"), 0.03)
    if label:
        label_text(p, label, (x, front + 0.38 * s, z), width, 1.0 * s, "#F2D68A")


def building_era(p, s, c, m, rnd, era=None, night=False, label=None, floors=None):
    floors = floors or (rnd.randint(3, 5) if _era(era) not in ("medieval", "ancient") else rnd.randint(2, 3))
    w, d = 10.0 * s, 8.0 * s
    front, _ = _facade(p, s, c, m, rnd, era, w, d, floors, night)
    if label:
        _board(p, s, label, 0, front, 4.5 * s, 6.0 * s)
    return p.done((w + 0.8 * s, d + 1.4 * s))


def house_era(p, s, c, m, rnd, era=None, night=False, label=None):
    w, d = 9.0 * s, 8.0 * s
    _facade(p, s, c, m, rnd, era, w, d, 2 if _era(era) in ("medieval", "early-modern") else 1, night, gable=_era(era) != "ancient")
    return p.done((w + 0.8 * s, d + 1.4 * s))


def townhouse(p, s, c, m, rnd, era=None, night=False, label=None):
    w, d = 6.0 * s, 7.0 * s
    _facade(p, s, c, m, rnd, era, w, d, rnd.randint(3, 4), night)
    return p.done((w + 0.8 * s, d + 1.4 * s))


def shopfront(p, s, c, m, rnd, era=None, night=False, label=None):
    """A shop at street level: a big window of goods behind glass, an awning in the shop's colour, its name above."""
    era = _era(era)
    w, d = 10.0 * s, 8.0 * s
    front, _top = _facade(p, s, None, m, rnd, era, w, d, rnd.randint(2, 3), night, door=False, ground_windows=False)
    gf = d / 2  # the shop is on the ground floor, under any jutting upper floors
    # the display window: a shallow glass bay with goods inside it
    p.box("display_back", (w * 0.62, 0.5 * s, 2.6 * s), (-w * 0.12, gf + 0.25 * s, 2.0 * s), mat("dark-wood", "#2E2218"), 0.02)
    p.box("display_glass", (w * 0.64, 0.9 * s, 2.2 * s), (-w * 0.12, gf + 0.75 * s, 2.05 * s), mat("glass", "#DDE8FF"), 0.02)
    p.box("display_ledge", (w * 0.66, 1.3 * s, 0.3 * s), (-w * 0.12, gf + 0.7 * s, 0.75 * s), mat("wood", "#7A5434"), 0.03)
    goods = ["#C8963C", "#E8C27A", "#B5532E", "#E8DCC0", "#7A4A2E", "#D8A050"]
    for i in range(7):
        x = -w * 0.12 + (-2.4 + i * 0.8) * s
        if i % 2:
            p.sph(f"good{i}", 0.32 * s, (x, gf + 0.75 * s, 1.25 * s), mat("plastic", goods[i % len(goods)]), scale=(1.3, 1.0, 0.8), seg=10)
        else:
            p.box(f"good{i}", (0.55 * s, 0.5 * s, (0.5 + 0.2 * (i % 3)) * s), (x, gf + 0.7 * s, (1.15 + 0.1 * (i % 3)) * s), mat("plastic", goods[i % len(goods)]), 0.04)
    if night:
        p.light((-w * 0.12, gf + 1.6 * s, 2.4 * s), 120.0 * s * s, "#FFC878", 0.6)
    # the shop door beside the window
    p.box("door", (1.9 * s, 0.3 * s, 3.0 * s), (w * 0.34, gf + 0.07 * s, 1.5 * s - 0.03), mat("wood", "#3E2A1C"), 0.04)
    # the awning over the window, and the shop's name above it (on the jutting upper floor in timber towns)
    p.wedge("awning", (w * 0.92, 2.2 * s, 0.9 * s), (0, gf + 1.3 * s, 3.6 * s), mat("fabric", c or rnd.choice(["#B5332E", "#2E6A4A", "#2E4E8A", "#8A6A2E"])))
    _board(p, s, label, 0, front, 4.62 * s, w * 0.8)
    return p.done((w + 0.8 * s, d + 3.4 * s))


def tavern(p, s, c, m, rnd, era=None, night=False, label=None):
    """An inn: warm windows, a lantern at the door, a sign hanging over the street on an iron bracket."""
    era = _era(era if era not in ("modern",) else "industrial")
    w, d = 10.0 * s, 8.0 * s
    _facade(p, s, c, m, rnd, era, w, d, 2, True)  # an inn's windows are always lit
    gf = d / 2
    iron = mat("metal", "#2A2A2E")
    p.box("bracket", (0.15 * s, 2.6 * s, 0.15 * s), (w * 0.3, gf + 1.3 * s, 5.0 * s), iron, 0.01)
    for sd in (-1, 1):
        p.box(f"chain{sd}", (0.06 * s, 0.06 * s, 0.6 * s), (w * 0.3 + sd * 1.1 * s, gf + 2.2 * s, 4.65 * s), iron, 0.005)
    p.box("hangsign", (2.9 * s, 0.2 * s, 1.7 * s), (w * 0.3, gf + 2.2 * s, 3.55 * s), mat("wood", "#5A3A22"), 0.03)
    label_text(p, label or "", (w * 0.3, gf + 2.38 * s, 3.55 * s), 2.9 * s, 1.7 * s, "#F2D68A", 0.04)
    p.box("lantern", (0.5 * s, 0.5 * s, 0.7 * s), (-1.6 * s, gf + 0.4 * s, 3.4 * s), glow("#FFC060", 5.0), 0.04)
    p.light((-1.6 * s, gf + 1.2 * s, 3.4 * s), 90.0 * s * s, "#FFB860", 0.3)
    p.cyl("barrel", 0.7 * s, 1.6 * s, (-3.4 * s, gf + 0.9 * s, 0.8 * s), mat("wood", "#7A5434"), verts=16)
    return p.done((w + 0.8 * s, d + 4.8 * s))


def workshop(p, s, c, m, rnd, era=None, night=False, label=None):
    """A working shop open to the street: a dark open front with an oven or forge glowing inside (a bakery, a smithy)."""
    era = _era(era)
    w, d = 10.0 * s, 8.0 * s
    front, _ = _facade(p, s, c, m, rnd, era, w, d, 2, night, door=False, ground_windows=False)
    gf = d / 2
    p.box("opening", (5.4 * s, 0.2 * s, 3.4 * s), (-0.8 * s, gf + 0.04 * s, 1.7 * s), mat("plastic", "#120E0C"), 0.02)
    p.box("oven", (2.4 * s, 0.22 * s, 1.5 * s), (-0.8 * s, gf + 0.1 * s, 1.4 * s), mat("brick", "#6A3A2A"), 0.04)
    p.box("oven_mouth", (1.3 * s, 0.2 * s, 0.8 * s), (-0.8 * s, gf + 0.16 * s, 1.35 * s), glow("#FF7A2A", 9.0), 0.03)
    p.light((-0.8 * s, gf + 1.0 * s, 1.6 * s), 160.0 * s * s, "#FF8A3A", 0.4)
    _board(p, s, label, -0.8 * s, front, 4.62 * s, 5.6 * s)
    p.box("door", (1.9 * s, 0.3 * s, 3.4 * s), (3.4 * s, gf + 0.07 * s, 1.7 * s - 0.03), mat("dark-wood", "#3E2A1C"), 0.04)
    return p.done((w + 0.8 * s, d + 1.6 * s))


def church(p, s, c, m, rnd, era=None, night=False, label=None):
    """A church: a long nave with a steep roof, a square bell tower and spire at the front, a tall door, a round window."""
    st = mat(m or "stone", c or "#B8B0A2")
    nw, nd, nh = 9.0 * s, 16.0 * s, 8.0 * s
    p.box("nave", (nw, nd, nh), (0, -2.0 * s, nh / 2), st, 0.06)
    rm = mat("tile", "#4A4E58")
    for sd, name in ((1, "roof_r"), (-1, "roof_l")):  # high at the ridge (the middle), low at the side walls
        p.wedge(name, (nd + 0.4 * s, nw / 2 + 0.4 * s, 4.5 * s), (sd * (nw / 4 + 0.1 * s), -2.0 * s, nh + 2.25 * s), rm, rot=(0, 0, -sd * math.pi / 2))
    tw = 4.4 * s
    p.box("tower", (tw, tw, 17.0 * s), (0, nd / 2 - 2.0 * s + tw / 2 - 0.4 * s, 8.5 * s), st, 0.06)
    p.cone("roof_spire", tw * 0.72, 0.0, 8.0 * s, (0, nd / 2 - 2.0 * s + tw / 2 - 0.4 * s, 21.0 * s), mat("metal", "#3E4A50"), verts=4,
           rot=(0, 0, math.pi / 4))
    ty = nd / 2 - 2.0 * s + tw - 0.4 * s
    p.box("door", (2.0 * s, 0.3 * s, 4.2 * s), (0, ty + 0.07 * s, 2.1 * s - 0.03), mat("dark-wood", "#3A281C"), 0.04)
    p.cyl("rose", 0.9 * s, 0.25 * s, (0, ty + 0.06 * s, 6.6 * s), glow("#FFC878", 2.0) if night else mat("plastic", "#2E3A5A"), rot=(math.pi / 2, 0, 0), verts=20)
    p.box("belfry", (1.4 * s, 0.25 * s, 2.0 * s), (0, ty + 0.05 * s, 13.5 * s), mat("plastic", "#1E1A16"), 0.02)
    for i in range(3):
        for sd in (-1, 1):
            p.box(f"slit{i}{sd}", (0.22 * s, 0.9 * s, 2.6 * s), (sd * (nw / 2 + 0.05 * s), -7.0 * s + i * 4.0 * s, 4.2 * s),
                  glow("#FFC878", 1.5) if night else mat("plastic", "#2E3A5A"), 0.02)
    if label:
        label_text(p, label, (0, ty + 0.4 * s, 9.6 * s), 4.0 * s, 0.9 * s)
    return p.done((max(nw, tw) + 1.0 * s, nd + 2.0 * s))


def sign_labelled(p, s, c, m, rnd, label=None, era=None):
    p.box("post", (0.3 * s, 0.3 * s, 5.0 * s), (0, 0, 2.5 * s), mat("wood"), 0.04)
    p.box("board", (3.0 * s, 0.2 * s, 1.2 * s), (0.4 * s, 0.18 * s, 4.2 * s), mat("wood", c or "#C9A27A"), 0.05)
    label_text(p, label or "", (0.4 * s, 0.38 * s, 4.2 * s), 3.0 * s, 1.2 * s, "#2A1E14")
    return p.done((3.4 * s, 0.6 * s))


MAKERS = {
    "rubble": rubble, "charred-beam": charred_beam, "broken-wall": broken_wall,
    "throne": throne, "chair": chair, "bench": bench, "pew": pew, "stool": stool, "sofa": sofa, "table": table, "desk": desk,
    "counter": counter, "bed": bed, "bookshelf": bookshelf, "cabinet": cabinet, "door": door, "window": window, "column": column,
    "arch": arch, "stairs": stairs, "railing": railing, "fence": fence, "banner": banner, "flag": flag, "curtain": curtain,
    "painting": painting, "mirror": mirror, "clock": clock, "rug": rug, "candle": candle, "candelabra": candelabra, "torch": torch,
    "lamp": lamp, "chandelier": chandelier, "lantern": lantern, "fireplace": fireplace, "bread-oven": bread_oven, "statue": statue, "altar": altar,
    "podium": podium, "open-book": podium, "crate": crate, "barrel": barrel, "sack": sack, "chest": chest, "cart": cart, "boat": boat, "bridge": bridge,
    "tree": tree, "pine": pine, "bush": bush, "rock": rock, "boulder": boulder, "flowers": flowers, "cactus": cactus,
    "house": house_era, "building": building_era, "townhouse": townhouse, "shopfront": shopfront, "tavern": tavern,
    "workshop": workshop, "church": church, "tower": tower, "tent": tent, "well": well, "lamp-post": lamp_post, "sign": sign_labelled,
    "bin": bin, "toilet": toilet, "sink": sink, "bathtub": bathtub, "elevator-doors": elevator_doors, "button-panel": button_panel,
    "seat-row": seat_row, "screen": screen, "plant-pot": plant_pot, "vending-machine": vending_machine, "suitcase": suitcase,
    "car": car, "cage": cage, "gravestone": gravestone, "mountain": mountain,
    "fridge": fridge, "stove": stove, "microwave": microwave, "kitchen-cabinets": kitchen_cabinets, "dresser": dresser,
    "wardrobe": wardrobe, "armchair": armchair, "coffee-table": coffee_table, "tv": tv, "nightstand": nightstand, "piano": piano,
    "christmas-tree": christmas_tree, "school-desk": school_desk, "chalkboard": chalkboard, "lockers": lockers,
    "computer-desk": computer_desk, "office-chair": office_chair, "filing-cabinet": filing_cabinet, "water-cooler": water_cooler,
    "globe": globe, "fountain": fountain, "mailbox": mailbox, "fire-hydrant": fire_hydrant, "traffic-light": traffic_light,
    "phone-booth": phone_booth, "dumpster": dumpster, "picnic-table": picnic_table, "campfire": campfire, "log": log,
    "hay-bale": hay_bale, "scarecrow": scarecrow, "pumpkin": pumpkin, "market-stall": market_stall, "swing-set": swing_set,
    "slide": slide, "bus-stop": bus_stop, "anvil": anvil, "cauldron": cauldron, "spinning-wheel": spinning_wheel,
    "coffin": coffin, "sarcophagus": sarcophagus, "pyramid": pyramid, "obelisk": obelisk, "ship": ship, "anchor": anchor,
    "cannon": cannon, "castle-wall": castle_wall, "telescope": telescope, "lab-table": lab_table, "rocket": rocket,
    "hospital-bed": hospital_bed, "mine-cart": mine_cart, "shop-shelf": shop_shelf, "cash-register": cash_register,
    "display-case": display_case, "cake": cake, "balloons": balloons, "gift": gift, "ladder": ladder,
    "custom": custom,
}
ON_WALL = {"door", "window", "banner", "curtain", "painting", "mirror", "clock", "torch", "fireplace", "bread-oven", "elevator-doors", "button-panel", "screen",
           "kitchen-cabinets", "chalkboard"}
ON_CEILING = {"chandelier"}
BIG = {"house", "building", "townhouse", "shopfront", "tavern", "workshop", "church", "tower", "mountain", "pyramid", "ship",
       "castle-wall", "rocket"}  # background pieces
ERA_KINDS = {"house", "building", "townhouse", "shopfront", "tavern", "workshop", "church"}  # built in their era's style
LABEL_KINDS = ERA_KINDS | {"sign"}  # a name painted on them
ROOM_ONLY = ON_WALL | ON_CEILING
# Things people use are made at human scale and stay there (owner, 2026-11-30: "the tables are bigger than the
# characters themselves"): only scenery may be made bigger or smaller.
SCENERY = BIG | {"tree", "pine", "bush", "rock", "boulder", "flowers", "cactus", "tent", "obelisk", "statue", "column", "arch",
                 "fountain", "banner", "flag", "curtain", "rug", "christmas-tree", "scarecrow", "balloons", "bridge", "boat",
                 "castle-wall", "well", "rubble", "broken-wall"}


def clamp_size(kind, size):
    """The size multiplier a scene plan may give an object: scenery 0.5-3, everything people use 0.9-1.1. Custom
    objects already have real measurements in their parts (a person is 5 tall), so they only get 0.8-1.25."""
    try:
        size = float(size or 1.0)
    except (TypeError, ValueError):
        size = 1.0
    if kind in SCENERY:
        return max(0.5, min(size, 3.0))
    if kind == "custom":
        return max(0.8, min(size, 1.25))
    return max(0.9, min(size, 1.1))


def make(kind, name, col, size=1.0, color=None, material_name=None, seed=0, **extra):
    """Build one thing of a kit kind. Unknown kinds become a plain custom block (the validator warns earlier)."""
    fn = MAKERS.get(kind, custom)
    p = Parts(name, col)
    s = max(0.3, min(3.0, float(size or 1.0))) * SIZE_FIT.get(kind, 1.0)
    built = fn(p, s, color, material_name, random.Random(seed), **extra)
    built.kind = kind
    if kind in BODY_FIT:
        fit_body(built, BODY_FIT[kind])
    if kind in LIE_ON:  # somewhere to sleep: the head just inside the headboard (-Y), on the made bed's top
        top = surface_z(built, 0.15 * M_)
        if top:
            built.lie = (0.0, -built.foot[1] / 2 + 0.25, top)
    return built


# ----------------------------------------------------------------------------- fitted to the avatars' bodies
# The world-scale audit (overhaul P2, 2026-12-07): measured on the rigs, a 1.82 m avatar's knee is 0.37 m off the floor
# and, seated, its thighs rest 0.17 m below the hip joint: a seat whose sitter's feet reach the floor is 0.21 m high
# (a real person's is 0.45 m: these legs are half as long). A seated elbow is 0.72 m up (tables, desks), a standing one
# 1.08 m (counters 0.9 m). Before, seats were 0.7 m and tables 1.05 m: sitters hung their feet 0.6 m above the floor.
# Each thing keeps its own shape: below its anchor (the seat, the work surface, the top) it gets shorter (the legs),
# above it everything moves down unchanged (the backrest, the things on the desk).
M_ = 5.0 / 1.8  # units a metre (arch.M)
LIE_ON = ("bed", "hospital-bed")  # beds in built places are somewhere to sleep (the renderer lays sleepers on them)
SEAT, DESK, COUNTER = 0.21, 0.72, 0.9
BODY_FIT = {
    **{k: [("seat", SEAT)] for k in ("chair", "armchair", "sofa", "bench", "pew", "stool", "toilet", "office-chair",
                                     "bus-stop", "seat-row", "throne")},
    "school-desk": [("seat", SEAT), ("surface", DESK)], "picnic-table": [("seat", SEAT), ("surface", DESK)],
    "table": [("surface", DESK)], "desk": [("surface", DESK)], "computer-desk": [("surface", DESK)],
    "coffee-table": [("surface", 0.3)], "nightstand": [("surface", 0.38)], "bed": [("surface", 0.32)],
    "hospital-bed": [("surface", 0.45)], "bathtub": [("top", 0.5)],
    "counter": [("surface", COUNTER)], "lab-table": [("surface", COUNTER)], "cash-register": [("surface", COUNTER)],
    "sink": [("surface", 0.85)], "altar": [("surface", 0.95)], "podium": [("surface", 1.1)], "open-book": [("surface", 1.1)],
    "fridge": [("top", 1.85)], "lockers": [("top", 1.85)], "wardrobe": [("top", 2.1)],
    "bookshelf": [("top", 2.2)], "water-cooler": [("top", 1.3)], "phone-booth": [("top", 2.35)],
    "piano": [("top", 1.3)],
}
# simply too big all round: built smaller by the maker's own size (every gap it leaves between parts stays as designed)
SIZE_FIT = {"door": 2.35 / 2.81, "elevator-doors": 2.45 / 3.07, "vending-machine": 1.9 / 2.38}


def _meshes(built):
    return [o for o in [built.root, *built.root.children_recursive] if o.type == "MESH"]


def surface_z(built, above=0.0):
    """The height of a thing's work surface (units): the highest level where flat, upward faces cover a quarter of its
    footprint (a table top, a desk, a mattress, a counter), above `above`. None if it has none."""
    bpy.context.view_layer.update()
    levels = {}
    for o in _meshes(built):
        mw = o.matrix_world
        nm = mw.to_3x3().inverted_safe().transposed()
        for poly in o.data.polygons:
            nz = (nm @ poly.normal).normalized().z
            if nz < 0.9:
                continue
            z = (mw @ poly.center).z
            if z <= above:
                continue
            area = poly.area * abs(mw.to_3x3().determinant()) ** (2 / 3)
            key = round(z / 0.05)  # 1.8 cm levels
            levels[key] = levels.get(key, 0.0) + area
    need = 0.25 * built.foot[0] * built.foot[1]
    good = [k for k, a in levels.items() if a >= need]
    return max(good) * 0.05 if good else None


def fit_body(built, anchors):
    """Shortens a thing so its anchors (seat, work surface, top) are at these heights (m); see BODY_FIT."""
    import numpy as np
    bpy.context.view_layer.update()
    pts = []
    meshes = _meshes(built)
    zs = [(o.matrix_world @ Vector(c)).z for o in meshes for c in o.bound_box]
    if not zs:
        return
    for what, target in anchors:
        if what == "seat":
            cur = built.seat[2] if built.seat else None
        elif what == "surface":
            cur = surface_z(built, above=(pts[-1][0] + 0.2 * M_) if pts else 0.15 * M_)
        else:
            cur = max(zs)
        if cur and cur > target * M_ + 0.01:
            pts.append((cur, target * M_))
    if not pts:
        return
    pts.sort()
    cur_z = np.array([0.0] + [c for c, _ in pts])
    new_z = np.array([0.0] + [t for _, t in pts])
    shift = pts[-1][0] - pts[-1][1]

    def mapz(z):  # the floor stays, the legs get shorter up to each anchor, above the last everything moves down
        return np.where(z >= cur_z[-1], z - shift, np.interp(z, cur_z, new_z))
    # tall parts (legs, sides, bodies) get shorter; thin parts move whole, in groups of parts at about the same height,
    # so the small gaps the maker left between them stay as they were (squashed, they would shimmer: visual check)
    top_anchor = cur_z[-1]
    spans = []
    for o in meshes:
        z = [(o.matrix_world @ Vector(c)).z for c in o.bound_box]
        spans.append((o, min(z), max(z)))
    thin = sorted([t for t in spans if t[2] - t[1] < 0.35 * M_ and t[2] < top_anchor + 0.05 * M_], key=lambda t: t[1])
    groups, cur = [], []
    for t in thin:
        if cur and t[1] > max(x[2] for x in cur) + 0.03:
            groups.append(cur)
            cur = []
        cur.append(t)
    if cur:
        groups.append(cur)
    rigid = {}
    for g in groups:
        lo, hi = min(t[1] for t in g), max(t[2] for t in g)
        near = [c for c in cur_z[1:] if abs(hi - c) < 0.08 * M_]  # carries a seat or a top: that lands exactly
        ref = near[0] if near else (lo + hi) / 2
        for t in g:
            rigid[t[0].name] = float(mapz(np.array([ref]))[0]) - ref
    done = set()
    for o in meshes:
        if o.data.users > 1:
            o.data = o.data.copy()  # this one only
        if o.data.name in done:
            continue
        done.add(o.data.name)
        n = len(o.data.vertices)
        if not n:
            continue
        co = np.empty(n * 3, dtype=np.float64)
        o.data.vertices.foreach_get("co", co)
        co = co.reshape(n, 3)
        mw = np.array(o.matrix_world)
        world = co @ mw[:3, :3].T + mw[:3, 3]
        if o.name in rigid:
            world[:, 2] += rigid[o.name]
        else:
            world[:, 2] = mapz(world[:, 2])
        inv = np.linalg.inv(mw)
        co = world @ inv[:3, :3].T + inv[:3, 3]
        o.data.vertices.foreach_set("co", co.ravel().astype(np.float32))
        o.data.update()
    for o in [built.root, *built.root.children_recursive]:
        if o.type != "MESH" and o is not built.root:  # lights and markers ride along
            w = o.matrix_world.copy()
            w.translation.z = float(mapz(np.array([w.translation.z]))[0])
            o.matrix_world = w
    if built.seat:
        built.seat = (built.seat[0], built.seat[1], float(mapz(np.array([built.seat[2]]))[0]), *built.seat[3:])
