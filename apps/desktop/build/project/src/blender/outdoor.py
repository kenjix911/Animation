"""Building blocks for places outside the bedroom (owner, 2026-11-30: "if it wants it happening in a canyon, the
software should build a canyon"). Sky, terrain, rocks, cliffs, trees, plants, all procedural from a seed, so every
video gets its own version. Same conventions as the bedroom: studs, characters around the origin facing +Y, the
camera usually at +Y looking toward -Y. The staging area (|x| < 7, -10 < y < 5) is always kept flat and clear."""

import math
import random

import bmesh
import bpy
from mathutils import Vector, noise

from common import _bump, _coords, _nodes, _ramp, material, rgb

CLEAR = {"x": 7.5, "y0": -10.5, "y1": 6.0}  # nothing solid may stand here: characters and cameras work in it


CAMERA = {"x": 10.0, "y0": 6.0, "y1": 24.0}  # where the cameras stand, in front of the stage: nothing solid here either


def clear_of_stage(x, y, margin=0.0):
    """True when (x, y) is outside the staging area and the camera area in front of it (both with a margin)."""
    on_stage = -CLEAR["x"] - margin < x < CLEAR["x"] + margin and CLEAR["y0"] - margin < y < CLEAR["y1"] + margin
    in_shot = -CAMERA["x"] - margin < x < CAMERA["x"] + margin and CAMERA["y0"] - margin < y < CAMERA["y1"] + margin
    return not (on_stage or in_shot)


_GROUND = {"name": None}


def height(x, y):
    """The terrain's surface height at (x, y): things outside the flat stage stand on the real rolling ground,
    never floating above a dip or buried in a bump (and never poking out of the slab's underside)."""
    g = bpy.data.objects.get(_GROUND["name"] or "")
    if g is None:
        return 0.0
    hit, loc, _n, _i = g.ray_cast(Vector((x, y, 500.0)), Vector((0, 0, -1)))
    return loc.z if hit else 0.0


class Spots:
    """Scattered things never overlap: every placement claims a circle; a new one must keep clear of all of them."""

    def __init__(self):
        self.taken = []

    def ok(self, x, y, r, gap=0.3):
        return all((x - a) ** 2 + (y - b) ** 2 > (r + c + gap) ** 2 for a, b, c in self.taken)

    def claim(self, x, y, r):
        self.taken.append((x, y, r))

    def take(self, x, y, r, gap=0.3):
        if self.ok(x, y, r, gap):
            self.claim(x, y, r)
            return True
        return False


# ----------------------------------------------------------------------------- materials

def ground_mat(name, light, dark, rough=0.95, scale=0.35, bump=0.25):
    """Grass, sand, dirt or cave floor: two-tone noise with a soft bump."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = material(name, light, rough)
    nt, nodes, links, bsdf = _nodes(m)
    bsdf.inputs["Specular IOR Level"].default_value = 0.15
    vec = _coords(nt, (scale, scale, scale))
    nz = nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 3.0
    nz.inputs["Detail"].default_value = 8.0
    links.new(vec, nz.inputs["Vector"])
    links.new(_ramp(nt, nz.outputs["Fac"], dark, light, (0.35, 0.7)), bsdf.inputs["Base Color"])
    fine = nodes.new("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = 60.0
    links.new(vec, fine.inputs["Vector"])
    links.new(_bump(nt, fine.outputs["Fac"], bump, 0.02), bsdf.inputs["Normal"])
    return m


def strata_mat(name, colors, rough=0.9, scale=1.0):
    """Layered rock (canyon walls): horizontal bands with distortion, cracks in the bump."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = material(name, colors[0], rough)
    nt, nodes, links, bsdf = _nodes(m)
    bsdf.inputs["Specular IOR Level"].default_value = 0.2
    vec = _coords(nt, (scale, scale, scale))
    wave = nodes.new("ShaderNodeTexWave")
    wave.bands_direction = "Z"
    wave.inputs["Scale"].default_value = 0.6
    wave.inputs["Distortion"].default_value = 4.0
    wave.inputs["Detail"].default_value = 3.0
    links.new(vec, wave.inputs["Vector"])
    ramp = nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.0, rgb(colors[0])
    els[1].position, els[1].color = 1.0, rgb(colors[-1])
    for i, c in enumerate(colors[1:-1], 1):
        e = els.new(i / (len(colors) - 1))
        e.color = rgb(c)
    links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    vor = nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 4.0
    links.new(vec, vor.inputs["Vector"])
    links.new(_bump(nt, vor.outputs["Distance"], 0.45, 0.1), bsdf.inputs["Normal"])
    return m


def rock_mat(name, light, dark):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = material(name, light, 0.85)
    nt, nodes, links, bsdf = _nodes(m)
    vec = _coords(nt, (1.5, 1.5, 1.5))
    nz = nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 2.5
    nz.inputs["Detail"].default_value = 10.0
    links.new(vec, nz.inputs["Vector"])
    links.new(_ramp(nt, nz.outputs["Fac"], dark, light, (0.3, 0.75)), bsdf.inputs["Base Color"])
    links.new(_bump(nt, nz.outputs["Fac"], 0.5, 0.08), bsdf.inputs["Normal"])
    return m


def leaf_mat(name, light, dark):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = material(name, light, 0.6)
    nt, nodes, links, bsdf = _nodes(m)
    bsdf.inputs["Sheen Weight"].default_value = 0.3
    vec = _coords(nt, (2, 2, 2))
    nz = nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 4.0
    links.new(vec, nz.inputs["Vector"])
    links.new(_ramp(nt, nz.outputs["Fac"], dark, light, (0.35, 0.65)), bsdf.inputs["Base Color"])
    links.new(_bump(nt, nz.outputs["Fac"], 0.3, 0.05), bsdf.inputs["Normal"])
    return m


# ----------------------------------------------------------------------------- shapes

def _mesh(name, col, mat, build):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    build(bm)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = True
    col.objects.link(ob)
    return ob


def ground(name, col, mat, size=160.0, res=96, rough=1.6, seed=0, edge_rise=0.0, trench=None):
    """A wide terrain: flat in the staging area, gently rolling outside it, optionally rising at the far edges."""
    off = Vector((seed * 13.1, seed * 7.7, 0))

    def build(bm):
        bmesh.ops.create_grid(bm, x_segments=res, y_segments=res, size=size / 2)
        for v in bm.verts:
            x, y = v.co.x, v.co.y
            d = max(0.0, max(abs(x) - CLEAR["x"] - 3, 0) + max(CLEAR["y0"] - 3 - y, 0, y - CLEAR["y1"] - 3)) / 12
            k = min(1.0, d) ** 1.5
            v.co.z = rough * k * noise.noise(Vector((x / 14, y / 14, 0)) + off) + edge_rise * min(1.0, (abs(x) / (size / 2)) ** 3)
            v.co.z = max(v.co.z, -0.05 * k)  # never dips below the flat stage (no seams with the stage)
            if trench:  # a river bed: well below the water, sloping up to the banks
                y0, y1, depth = trench
                edge = min(y - y0, y1 - y)
                if edge > -2.5:
                    v.co.z = min(v.co.z, -depth * min(1.0, (edge + 2.5) / 2.5) + 0.25 * max(0.0, -edge))
        # a solid slab, not a sheet: the check's inside/outside tests need a closed shape (top stays where it is)
        top = max(v.co.z for v in bm.verts)
        bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=3.0)
        shift = max(v.co.z for v in bm.verts) - top
        if shift > 0.01:
            for v in bm.verts:
                v.co.z -= shift
    ob = _mesh(name, col, mat, build)
    _GROUND["name"] = ob.name
    return ob


def rock(name, col, mat, loc, size, seed, squash=0.75, sink=0.25, on_ground=False):
    """A boulder: a lumpy icosphere, sunk a little into the ground so it never floats (on_ground: loc z is measured
    from the terrain surface there)."""
    rnd = random.Random(seed)
    sx, sy, sz = size if isinstance(size, (tuple, list)) else (size, size, size)

    def shape(bm, off):
        bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
        for v in bm.verts:
            n = noise.noise(v.co * 1.6 + off)
            v.co *= 1.0 + 0.32 * n
            v.co.z *= squash

    def flat_at_ground(off):
        """A facet lying flat right where the rock meets the ground would shimmer against it."""
        zp = -squash * (1 - sink)
        bm = bmesh.new()
        shape(bm, off)
        bm.normal_update()
        bad = False
        for f in bm.faces:
            zs = [v.co.z for v in f.verts]
            if min(zs) - 0.04 <= zp <= max(zs) + 0.04:
                nn = Vector((f.normal.x / sx, f.normal.y / sy, f.normal.z / sz)).normalized()
                if abs(nn.z) > 0.97:
                    bad = True
                    break
        bm.free()
        return bad
    off = Vector((rnd.random() * 50, rnd.random() * 50, rnd.random() * 50))
    for _ in range(10):
        if sink <= 0 or not flat_at_ground(off):
            break
        off = Vector((rnd.random() * 50, rnd.random() * 50, rnd.random() * 50))
    ob = _mesh(name, col, mat, lambda bm: shape(bm, off))
    ob.scale = (sx, sy, sz)
    ob.rotation_euler = (0, 0, rnd.random() * math.tau)
    base = height(loc[0], loc[1]) if on_ground else 0.0
    ob.location = (loc[0], loc[1], base + loc[2] + sz * squash * (1 - sink))
    return ob


def cliff(name, col, mat, x0, y0, y1, height, depth, side, seed, res=48):
    """A canyon or cave wall: a thick slab whose inner face is carved with noise (overhangs, ledges)."""
    off = Vector((seed * 3.3, seed * 9.1, seed * 1.7))

    def build(bm):
        bmesh.ops.create_grid(bm, x_segments=res, y_segments=max(6, res // 3), size=1.0)
        for v in bm.verts:
            u, w = (v.co.x + 1) / 2, (v.co.y + 1) / 2  # u along the wall, w up it
            y = y0 + (y1 - y0) * u
            z = height * w
            carve = 2.2 * noise.noise(Vector((y / 9, z / 6, 0)) + off) + 0.8 * noise.noise(Vector((y / 3, z / 2.5, 5)) + off)
            ledge = 0.9 * math.sin(z / height * math.pi * 3 + seed) * (0.5 + 0.5 * noise.noise(Vector((y / 20, 0, 3)) + off))
            v.co = Vector((x0 + side * (carve + ledge), y, z))
        bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=depth)
    ob = _mesh(name, col, mat, build)
    return ob


def tree(prefix, col, loc, height, seed, bark, leaves, kind="round"):
    """A chunky stylised tree: tapered trunk and three to five leaf clusters (parts of one tree interlock)."""
    rnd = random.Random(seed)
    x, y = loc
    h0 = globals()["height"](x, y) - 0.1  # the trunk foot sits into the terrain
    trunk_h = height * 0.55
    me_trunk = _mesh(f"{prefix}_trunk", col, bark, lambda bm: bmesh.ops.create_cone(
        bm, cap_ends=True, segments=10, radius1=0.45 * height / 8, radius2=0.28 * height / 8, depth=trunk_h))
    me_trunk.location = (x, y, h0 + trunk_h / 2)
    n = rnd.randint(3, 5)
    a0 = rnd.random() * math.tau
    for k in range(n):
        a = a0 + k * math.tau / n + rnd.uniform(-0.35, 0.35)  # spread around the trunk: two clumps never sit in one spot
        r = height * (0.16 + 0.1 * rnd.random())
        cx, cy = x + math.cos(a) * r * 0.6, y + math.sin(a) * r * 0.6
        cz = h0 + trunk_h + height * (0.1 + 0.25 * rnd.random())
        blob = rock(f"{prefix}_leaves{k}", col, leaves, (cx, cy, cz - r * 0.8), (r, r, r * 0.85), seed * 31 + k, squash=1.0, sink=0.0)
        if kind == "pine":
            blob.scale = (r * 0.7, r * 0.7, r * 1.4)
    return me_trunk


def bush(name, col, mat, loc, size, seed):
    return rock(name, col, mat, (loc[0], loc[1], 0), (size, size, size * 0.7), seed, squash=0.9, sink=0.35, on_ground=True)


def cactus(prefix, col, mat, loc, height, seed):
    rnd = random.Random(seed)
    x, y = loc
    h0 = globals()["height"](x, y) - 0.12  # the foot sits into the terrain
    body = _mesh(f"{prefix}_body", col, mat, lambda bm: bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=0.42, radius2=0.38, depth=height))
    body.location = (x, y, h0 + height / 2)
    cap = _mesh(f"{prefix}_top", col, mat, lambda bm: bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=0.38))
    cap.location = (x, y, h0 + height)
    for k, s in enumerate((-1, 1)):
        if rnd.random() < 0.75:
            h = height * (0.35 + 0.2 * rnd.random())
            arm = _mesh(f"{prefix}_arm{k}", col, mat, lambda bm: bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=0.26, radius2=0.24, depth=h * 0.8))
            arm.location = (x + s * 0.85, y, h0 + height * 0.45 + h * 0.4)
            elbow = _mesh(f"{prefix}_elbow{k}", col, mat, lambda bm: bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=0.24, radius2=0.24, depth=0.9))
            elbow.location = (x + s * 0.5, y, h0 + height * 0.45)
            elbow.rotation_euler = (0, math.pi / 2, 0)
            tip = _mesh(f"{prefix}_tip{k}", col, mat, lambda bm: bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=6, radius=0.24))
            tip.location = (x + s * 0.85, y, h0 + height * 0.45 + h * 0.8)
    return body


# ----------------------------------------------------------------------------- sky and light

def sky(col, top, horizon, stars=False, sun=None, sun_color="#FFF3C4", sun_size=6.0):
    """A big dome behind everything: a gradient sky, optional stars and a sun or moon disk. Not solid (sky_ prefix)."""
    m = bpy.data.materials.new("sky_mat")  # its own material: a video with two outdoor places has two skies
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Strength"].default_value = 1.0
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = 0.48, rgb(horizon)
    ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = 0.8, rgb(top)
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    col_out = ramp.outputs["Color"]
    if stars:
        vor = nt.nodes.new("ShaderNodeTexVoronoi")
        vor.inputs["Scale"].default_value = 260.0
        nt.links.new(tc.outputs["Generated"], vor.inputs["Vector"])
        dots = nt.nodes.new("ShaderNodeMath")
        dots.operation = "LESS_THAN"
        nt.links.new(vor.outputs["Distance"], dots.inputs[0])
        dots.inputs[1].default_value = 0.035
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        nt.links.new(dots.outputs[0], mix.inputs[0])
        nt.links.new(col_out, mix.inputs[6])
        mix.inputs[7].default_value = (1.6, 1.6, 1.5, 1)
        col_out = mix.outputs[2]
    nt.links.new(col_out, emit.inputs["Color"])
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    dome = _mesh("sky_dome", col, m, lambda bm: bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=24, radius=150.0))
    for p in dome.data.polygons:
        p.flip()
    dome.visible_shadow = False
    if sun is not None:
        d = Vector(sun).normalized()
        disk = _mesh("sky_sun", col, material(f"sky_sun_mat_{sun_color[1:]}", sun_color, 1.0, emission=sun_color, strength=6.0),
                     lambda bm: bmesh.ops.create_circle(bm, cap_ends=True, segments=32, radius=sun_size))
        disk.location = d * 140
        disk.rotation_euler = (-d).to_track_quat("Z", "Y").to_euler()
        disk.visible_shadow = False
    return dome


def world(color, strength, haze=0.0):
    sc = bpy.context.scene
    w = bpy.data.worlds.get("world") or bpy.data.worlds.new("world")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes["Background"]
    bg.inputs[0].default_value = rgb(color)
    bg.inputs[1].default_value = strength
    # Haze lives in a big box, never on the world: EEVEE treats a world volume as endless, so it swallowed all
    # sunlight and sky light (the outdoor places were lit by the character lamps alone and looked dark).
    if haze:
        m = bpy.data.materials.new("sky_haze_mat")
        m.use_nodes = True
        mt = m.node_tree
        mt.nodes.clear()
        out = mt.nodes.new("ShaderNodeOutputMaterial")
        vol = mt.nodes.new("ShaderNodeVolumeScatter")
        vol.inputs["Density"].default_value = haze
        vol.inputs["Anisotropy"].default_value = 0.3
        mt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
        box = _mesh("sky_haze", sc.collection, m, lambda bm: bmesh.ops.create_cube(bm, size=1.0))
        box.scale = (200.0, 200.0, 74.0)
        box.location = (0.0, 0.0, 33.0)


def light(name, kind, loc, energy, color, aim=None, **kw):
    ld = bpy.data.lights.new(name, kind)
    ld.energy = energy
    ld.color = rgb(color)[:3]
    for k, v in kw.items():
        setattr(ld, k, v)
    ob = bpy.data.objects.new(name, ld)
    ob.location = loc
    if aim is not None:
        ob.rotation_euler = (Vector(aim) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(ob)
    return ob


def sky_fill(energy, color, direction):
    """A soft shadowless second sun from the other side: the shaded canyon wall or house side stays readable."""
    ob = light("sky_fill", "SUN", (0, 0, 50), energy, color, aim=tuple(Vector((0, 0, 50)) + Vector(direction) * 50), angle=math.radians(30))
    ob.data.use_shadow = False
    return ob


def character_lights(scary, daylight=False):
    """Soft key and fill on the staging area so faces stay readable in any place (in daylight the sun does most of it)."""
    k = 0.4 if daylight else 1.0
    light("key", "AREA", (6, 12, 14), (2600 if scary else 3800) * k, "#FFE6C4", aim=(0, -2, 2.5), size=8.0)
    light("fill", "AREA", (-9, 10, 8), (600 if scary else 1300) * k, "#BFD0FF", aim=(0, -2, 2.5), size=10.0)
    light("rim", "SPOT", (0, -11, 11), (1500 if scary else 800) * k, "#9FB6FF", aim=(0, -3, 3), spot_size=math.radians(60), spot_blend=0.8, shadow_soft_size=1.5)
