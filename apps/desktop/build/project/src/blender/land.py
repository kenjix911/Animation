"""Open places made real (owner, 2026-12-03: rivers and open places brought up to the town's realism, after the
River Thames came out as a flat green field with a water cooler on it).

One piece of land round the stage, in the builder's units (the stage at the origin, the camera from +y):
- the ground is photographed (CC0, config/polyhaven.json): grass in the fields, mud on the banks, pebbles where the
  water laps, forest floor under the trees, mossy rock on the steep slopes, blended by where each belongs, with a
  broad light and shade over it so a field never shows a repeating tile
- it rolls gently away from the stage and rises into hills at the edges, with tree lines on them: no void anywhere
- a river is a real one, about 25 m across, behind the stage: sloping banks of mud, pebbles at the water's edge,
  reeds, trees along the far bank, water that reflects the sky and the banks; a lake is the same, its far shore a
  long way off
- a forest is a wood of the real trees (town.py's, shared instances); a place in a town (a riverside in London)
  gets the town's buildings along its far bank
The ground is a closed slab, named as ground, and is the terrain everything else stands on (outdoor.height)."""

import math
import random

import bmesh
import bpy
from mathutils import Vector, noise

import arch
import outdoor as K
from arch import M

LAYERS = ("mud", "pebbles", "forest", "rock")  # painted over the grass, in the ground's colour attribute (r, g, b, a)
EDGE = 650.0  # the land's half size (units): past the camera's reach behind the hills
RIVER = {"near_top": -20.0, "near_edge": -24.0, "far_edge": -94.0, "far_top": -98.0, "level": -1.0, "bed": -5.0}
LAKE_FAR = -330.0  # a lake's far shore (its hills rise beyond it)
TOWN_HALF = 250.0  # a town across a river runs this far each way (units): wider than any camera sees across the water


def _photo_layer(nt, kind, co):
    """Colour, roughness and normal of one photographed ground, laid at its real size: (color, rough, normal)."""
    found = arch._photo(kind)
    if not found:
        return None
    d, res, size = found
    scale = nt.nodes.new("ShaderNodeVectorMath")
    scale.operation = "SCALE"
    scale.inputs["Scale"].default_value = 1.0 / (M * size)
    nt.links.new(co, scale.inputs[0])

    def img(short, cs):
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = bpy.data.images.load(f"{d}/{short}_{res}.jpg", check_existing=True)
        n.image.colorspace_settings.name = cs
        n.projection, n.projection_blend = "BOX", 0.35  # each slope takes the photo from the side it faces: no streaks on hills
        nt.links.new(scale.outputs["Vector"], n.inputs["Vector"])
        return n.outputs["Color"]
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(img("nor_gl", "Non-Color"), nm.inputs["Color"])
    return img("diff", "sRGB"), img("rough", "Non-Color"), nm.outputs["Normal"]


def _mix(nt, a, b, fac, kind="RGBA"):
    m = nt.nodes.new("ShaderNodeMix")
    m.data_type = kind
    nt.links.new(fac, m.inputs["Factor"])
    nt.links.new(a, m.inputs["A"])
    nt.links.new(b, m.inputs["B"])
    return m.outputs["Result"]


def ground_material():
    """The land's material: grass, with mud, pebbles, forest floor and rock painted over it by the "ground" colour
    attribute, and a broad light-and-shade over everything (no field shows a repeating tile)."""
    m = bpy.data.materials.get("land_ground")
    if m:
        return m
    m = bpy.data.materials.new("land_ground")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    co = tc.outputs["Object"]
    base = _photo_layer(nt, "grass", co)
    if base is None:
        return None
    # the grass a second time, larger and turned, faded in by a broad noise: no repeating tile across a field
    rot = nt.nodes.new("ShaderNodeVectorRotate")
    rot.rotation_type = "Z_AXIS"
    rot.inputs["Angle"].default_value = 0.7
    nt.links.new(co, rot.inputs["Vector"])
    big = nt.nodes.new("ShaderNodeVectorMath")
    big.operation = "SCALE"
    big.inputs["Scale"].default_value = 0.37
    nt.links.new(rot.outputs["Vector"], big.inputs[0])
    second = _photo_layer(nt, "grass", big.outputs["Vector"])
    broad = nt.nodes.new("ShaderNodeTexNoise")
    broad.inputs["Scale"].default_value = 1.0 / (30.0 * M)
    broad.inputs["Detail"].default_value = 3.0
    nt.links.new(co, broad.inputs["Vector"])
    col, rough, nor = [_mix(nt, x, y, broad.outputs["Fac"], "RGBA" if i < 2 else "VECTOR") for i, (x, y) in enumerate(zip(base, second))]
    # the photographed lawn is strewn with brown leaves: its light and shade, coloured a meadow green (a field reads
    # as grass from across it, not as bare earth)
    lum = nt.nodes.new("ShaderNodeRGBToBW")
    nt.links.new(col, lum.inputs[0])
    green = nt.nodes.new("ShaderNodeCombineColor")
    for ch, k in (("Red", 0.42), ("Green", 0.66), ("Blue", 0.22)):
        nt.links.new(arch._math(nt, "MULTIPLY", lum.outputs[0], k * 0.95), green.inputs[ch])
    keep = nt.nodes.new("ShaderNodeValue")
    keep.outputs[0].default_value = 0.72
    col = _mix(nt, col, green.outputs["Color"], keep.outputs[0])
    at = nt.nodes.new("ShaderNodeAttribute")
    at.attribute_name = "ground"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(at.outputs["Color"], sep.inputs["Color"])
    weights = {"mud": sep.outputs["Red"], "pebbles": sep.outputs["Green"], "forest": sep.outputs["Blue"], "rock": at.outputs["Alpha"]}
    for kind in LAYERS:
        layer = _photo_layer(nt, kind, co)
        if layer is None:
            continue
        w = weights[kind]
        col = _mix(nt, col, layer[0], w)
        rough = _mix(nt, rough, layer[1], w)
        nor = _mix(nt, nor, layer[2], w, "VECTOR")
    shade = nt.nodes.new("ShaderNodeMapRange")
    shade.inputs["To Min"].default_value, shade.inputs["To Max"].default_value = 0.82, 1.12
    nt.links.new(broad.outputs["Fac"], shade.inputs["Value"])
    lit = nt.nodes.new("ShaderNodeMix")
    lit.data_type, lit.blend_type = "RGBA", "MULTIPLY"
    lit.inputs["Factor"].default_value = 1.0
    nt.links.new(col, lit.inputs["A"])
    comb = nt.nodes.new("ShaderNodeCombineColor")
    for ch in ("Red", "Green", "Blue"):
        nt.links.new(shade.outputs["Result"], comb.inputs[ch])
    nt.links.new(comb.outputs["Color"], lit.inputs["B"])
    nt.links.new(lit.outputs["Result"], b.inputs["Base Color"])
    nt.links.new(rough, b.inputs["Roughness"])
    nt.links.new(nor, b.inputs["Normal"])
    return m


def _smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def _coords(lo, hi, fine, coarse, extra=()):
    """Grid lines from lo to hi: `fine` apart inside +-160, `coarse` outside, plus extra (start, end, step) bands."""
    pts = set()
    v = lo
    while v <= hi:
        pts.add(round(v, 3))
        v += fine if -160.0 <= v <= 160.0 else coarse
    for a, b, step in extra:
        v = a
        while v <= b:
            pts.add(round(v, 3))
            v += step
    pts.add(hi)
    return sorted(pts)


class Shape:
    """The land's height and what covers it, at any (x, y) in units."""

    def __init__(self, seed, water=None, mountains=False, flat=()):
        self.off = Vector((seed * 13.1, seed * 7.7, 0.0))
        self.water = water  # "river" or "lake" or None
        self.mountains = mountains
        self.flat = list(flat)  # (x0, x1, y0, y1): level ground (where a town stands)

    def river_profile(self, y):
        """Depth below the land at y across a river or lake (0 on dry land)."""
        r = RIVER
        far_edge = LAKE_FAR + 4 if self.water == "lake" else r["far_edge"]
        far_top = LAKE_FAR if self.water == "lake" else r["far_top"]
        if y >= r["near_top"] or y <= far_top:
            return 0.0
        if y > r["near_edge"]:  # the near bank sloping down to the water
            return r["level"] * _smooth((r["near_top"] - y) / (r["near_top"] - r["near_edge"]))
        if y < far_edge:  # the far bank
            return r["level"] * _smooth((y - far_top) / (far_edge - far_top))
        into = min(y - far_edge, r["near_edge"] - y)  # from the nearer water's edge
        return r["level"] + (r["bed"] - r["level"]) * _smooth(into / 4.0)

    def height(self, x, y):
        if any(x0 <= x <= x1 and y0 <= y <= y1 for x0, x1, y0, y1 in self.flat):
            return self.river_profile(y) if self.water else 0.0
        rr = math.hypot(x, y)
        calm = _smooth((max(abs(x) - 45.0, 0.0) + max(y - 60.0, 0.0) + max(-y - 14.0, 0.0)) / 40.0)  # flat round the stage
        if self.water:
            r = RIVER
            far_top = LAKE_FAR if self.water == "lake" else r["far_top"]
            near_band = r["near_top"] + 10 > y > far_top - 10
            calm *= 0.0 if near_band else 1.0  # the banks stay clean slopes
        roll = noise.noise(Vector((x / 90.0, y / 90.0, 0.0)) + self.off) * 2.6 + noise.noise(Vector((x / 30.0, y / 30.0, 0.5)) + self.off) * 0.7
        start = 430.0 if self.water == "lake" else 300.0
        # rising to the very edge (never levelling off): the land's own crest is the horizon, its edge never seen
        rise = max(0.0, (rr - start) / 320.0) ** 1.6 * (150.0 if self.mountains else 85.0)
        rise *= 0.75 + 0.5 * (noise.noise(Vector((x / 160.0, y / 160.0, 2.0)) + self.off) + 0.5)
        z = calm * roll + rise
        if self.water:
            z += self.river_profile(y)
        return z

    def cover(self, x, y, z, slope):
        """(mud, pebbles, forest, rock) weights at a point."""
        mud = pebbles = rock = 0.0
        if self.water:
            r = RIVER
            far_top = LAKE_FAR if self.water == "lake" else r["far_top"]
            if far_top - 1 < y < r["near_top"] + 1:
                pebbles = _smooth((-z - 0.55) / 0.6)  # where the water laps and under it
                mud = (1.0 - pebbles) * _smooth((-z + 0.05) / 0.3)
        # bare rock only in the mountains (on meadow hills the rock photo's striations read as terraces)
        rock = _smooth((slope - 0.85 + 0.25 * noise.noise(Vector((x / 40.0, y / 40.0, 3.0)) + self.off)) / 0.3) if self.mountains else 0.0
        return mud, pebbles, 0.0, rock


def terrain(col, shape, forest_spots=()):
    """The land as one closed slab (outdoor.height and the visual check need a solid): heights from shape, the
    "ground" colour attribute from shape.cover (forest floor round forest_spots: (x, y, radius))."""
    water = shape.water
    extra = []
    if water:
        r = RIVER
        far_top = LAKE_FAR if water == "lake" else r["far_top"]
        extra = [(r["near_edge"] - 6.0, r["near_top"] + 4.0, 0.8), (far_top - 4.0, (LAKE_FAR + 10 if water == "lake" else r["far_edge"]) + 6.0, 0.8)]
    xs = _coords(-EDGE, EDGE, 4.0, 10.0)
    ys = _coords(-EDGE, EDGE, 4.0, 10.0, extra)
    bm = bmesh.new()
    lay = bm.verts.layers.float_color.new("ground")
    grid = []
    for y in ys:
        row = []
        for x in xs:
            row.append(bm.verts.new((x, y, shape.height(x, y))))
        grid.append(row)
    for j in range(len(ys) - 1):
        for i in range(len(xs) - 1):
            bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
    for j, y in enumerate(ys):
        for i, x in enumerate(xs):
            v = grid[j][i]
            dx = (shape.height(x + 1.0, y) - shape.height(x - 1.0, y)) / 2.0
            dy = (shape.height(x, y + 1.0) - shape.height(x, y - 1.0)) / 2.0
            mud, peb, _f, rock = shape.cover(x, y, v.co.z, math.hypot(dx, dy))
            forest = max([_smooth(1.0 - math.hypot(x - fx, y - fy) / fr) for fx, fy, fr in forest_spots] + [0.0])
            v[lay] = (mud, peb, forest * (1 - peb), rock)
    # a solid slab, not a sheet (the top stays where it is)
    top = {v: v.co.z for v in bm.verts}
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=6.0)
    for v in bm.verts:
        if v in top:
            v.co.z = top[v]
    bm.normal_update()
    me = bpy.data.meshes.new("ground_land")
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(ground_material())
    ob = bpy.data.objects.new("ground_land", me)
    col.objects.link(ob)
    K._GROUND["name"] = ob.name  # everything placed later stands on this land
    return ob


def water_material():
    m = bpy.data.materials.get("land_water")
    if m:
        return m
    m = bpy.data.materials.new("land_water")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = arch._rgb("#14282C")
    b.inputs["Roughness"].default_value = 0.04
    b.inputs["IOR"].default_value = 1.33
    tc = nt.nodes.new("ShaderNodeTexCoord")
    ripple = nt.nodes.new("ShaderNodeTexNoise")  # small ripples, stretched along the current
    ripple.inputs["Scale"].default_value = 0.35
    ripple.inputs["Detail"].default_value = 6.0
    stretch = nt.nodes.new("ShaderNodeMapping")
    stretch.inputs["Scale"].default_value = (0.35, 1.0, 1.0)
    nt.links.new(tc.outputs["Object"], stretch.inputs["Vector"])
    nt.links.new(stretch.outputs["Vector"], ripple.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.18
    nt.links.new(ripple.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def water(col, shape):
    """The water's surface across the river or the lake, its edges hidden in the banks."""
    r = RIVER
    far = (LAKE_FAR + 2.0) if shape.water == "lake" else r["far_edge"] - 2.5
    near = r["near_edge"] + 2.5
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * 2 * EDGE / 2, far + (v.co.y + 1) / 2 * (near - far), r["level"]))
    me = bpy.data.meshes.new("water_surface")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(water_material())
    ob = bpy.data.objects.new("water_surface", me)
    col.objects.link(ob)
    return ob


def reed_material():
    m = bpy.data.materials.get("land_reeds")
    if m:
        return m
    m = bpy.data.materials.new("land_reeds")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.6
    at = nt.nodes.new("ShaderNodeAttribute")
    at.attribute_name = "up"  # 0 at the root, 1 at the tip: green below, straw at the tips
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.0, arch._rgb("#3A5228")
    els[1].position, els[1].color = 1.0, arch._rgb("#A89A5A")
    mid = els.new(0.55)
    mid.color = arch._rgb("#6E7A3A")
    nt.links.new(at.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    if "Transmission Weight" in b.inputs:
        b.inputs["Transmission Weight"].default_value = 0.1
    return m


def reeds(col, name, spots, seed):
    """Reed clumps (blades leaning out from a root, green below, straw at the tips) at spots: [(x, y, z)]."""
    rnd = random.Random(seed)
    bm = bmesh.new()
    up = bm.verts.layers.float.new("up")
    for x, y, z in spots:
        for _ in range(rnd.randint(10, 18)):
            h = rnd.uniform(0.9, 1.7) * M
            a = rnd.uniform(0, math.tau)
            lean = Vector((math.cos(a), math.sin(a), 0.0)) * rnd.uniform(0.05, 0.4) * h
            root = Vector((x + rnd.gauss(0, 0.35 * M) * 0.3, y + rnd.gauss(0, 0.35 * M) * 0.3, z - 0.05 * M))
            side = Vector((-math.sin(a), math.cos(a), 0.0)) * rnd.uniform(0.012, 0.02) * M
            mid = root + lean * 0.35 + Vector((0, 0, h * 0.55))
            tip = root + lean + Vector((0, 0, h))
            vs = [bm.verts.new(root - side), bm.verts.new(root + side), bm.verts.new(mid + side * 0.7), bm.verts.new(mid - side * 0.7), bm.verts.new(tip)]
            for v, u in zip(vs, (0.0, 0.0, 0.55, 0.55, 1.0)):
                v[up] = u
            bm.faces.new((vs[0], vs[1], vs[2], vs[3]))
            bm.faces.new((vs[3], vs[2], vs[4]))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(reed_material())
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    return ob


def blade_material():
    m = bpy.data.materials.get("land_blades")
    if m:
        return m
    m = bpy.data.materials.new("land_blades")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.55
    at = nt.nodes.new("ShaderNodeAttribute")
    at.attribute_name = "up"
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.0, arch._rgb("#2C4418")
    els[1].position, els[1].color = 1.0, arch._rgb("#8E9A4A")
    mid = els.new(0.6)
    mid.color = arch._rgb("#4E6A26")
    nt.links.new(at.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    if "Transmission Weight" in b.inputs:
        b.inputs["Transmission Weight"].default_value = 0.15
    return m


def grass(col, name, shape, x0, x1, y0, y1, seed, per_m2=5.0):
    """Grass tufts over the ground in front of the camera, where it is seen close (blades 12-35 cm, darker at the
    root): named fx_ (soft: feet stand in grass, the visual check never counts it as solid)."""
    rnd = random.Random(seed)
    bm = bmesh.new()
    up = bm.verts.layers.float.new("up")
    n = int((x1 - x0) * (y1 - y0) / (M * M) * per_m2)
    for _ in range(n):
        x, y = rnd.uniform(x0, x1), rnd.uniform(y0, y1)
        z = shape.height(x, y)
        if shape.water and shape.river_profile(y) < -0.05:
            continue  # not on the banks or in the water
        for _b in range(rnd.randint(6, 12)):
            h = rnd.uniform(0.12, 0.35) * M
            a = rnd.uniform(0, math.tau)
            lean = Vector((math.cos(a), math.sin(a), 0.0)) * rnd.uniform(0.1, 0.45) * h
            root = Vector((x + rnd.gauss(0, 0.06 * M), y + rnd.gauss(0, 0.06 * M), z - 0.01 * M))
            side = Vector((-math.sin(a), math.cos(a), 0.0)) * 0.006 * M
            vs = [bm.verts.new(root - side), bm.verts.new(root + side), bm.verts.new(root + lean + Vector((0, 0, h)))]
            for v, u in zip(vs, (0.0, 0.0, 1.0)):
                v[up] = u
            bm.faces.new(vs)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(blade_material())
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    return ob


def _bush_parts(col, kind):
    before = set(bpy.data.objects)
    arch.bush(col, f"undergrowth{kind}", (0, 0, 0), 1.0, seed=4100 + kind)
    return [o for o in set(bpy.data.objects) - before]  # its leaves and the dark mass inside them


def bushes(col, name, spots, seed):
    """Undergrowth: photo-leaf bushes of a few shapes, shared: spots [(x, y, z, radius in metres)]."""
    import town as T
    rnd = random.Random(seed)
    out = []
    for k, (x, y, z, r) in enumerate(spots):
        kind = rnd.randrange(3)
        out.append(T._instance(col, f"{name}{k}", f"bush{kind}", lambda kind=kind: _bush_parts(col, kind),
                               (x / M, y / M, z / M - 0.05), turn=rnd.uniform(0, math.tau), scale=r))
    return out


def trees(col, name, spots, seed):
    """Real trees (town.py's shapes, shared): spots [(x, y, z, height in metres)]."""
    import town as T
    rnd = random.Random(seed)
    out = []
    for k, (x, y, z, h) in enumerate(spots):
        kind = rnd.randrange(T.TREE_KINDS)
        out.append(T._instance(col, f"{name}{k}", f"tree{kind}", lambda kind=kind: T._tree_parts(col, kind), (x / M, y / M, z / M - 0.08),
                               turn=rnd.uniform(0, math.tau), scale=h / 7.5))
    return out


def land(col, features=(), seed=1, stage_clear=None, town_across=False, era="industrial", night=False):
    """A whole open place round the stage. features: river, lake, forest, hills, mountains, path, road, skyline.
    Returns {"water": (far y, near y) or None, "ground": the land object}."""
    rnd = random.Random(seed)
    feats = set(features)
    wat = "lake" if "lake" in feats else "river" if "river" in feats else None
    town_band = (-TOWN_HALF - 20.0, TOWN_HALF + 20.0, RIVER["far_top"] - 130.0, RIVER["far_top"]) if town_across and wat == "river" else None
    shape = Shape(seed, wat, mountains="mountains" in feats, flat=[town_band] if town_band else [])
    clear = stage_clear or K.clear_of_stage
    # where the woods stand (forest floor under them)
    wood = []
    if "forest" in feats:
        for _ in range(2500):
            a, r = rnd.uniform(0, math.tau), rnd.uniform(24.0, 250.0)
            x, y = math.cos(a) * r, math.sin(a) * r - 10.0
            if wat and RIVER["far_top"] - 6 < y < RIVER["near_top"] + 3 or (wat == "lake" and y < RIVER["near_top"] + 3):
                continue
            if clear(x, y, 6.0) and all(math.hypot(x - a2, y - b2) > 7.0 for a2, b2, _ in wood):
                wood.append((x, y, 16.0))
            if len(wood) >= 230:
                break
    ground = terrain(col, shape, wood)
    made = [ground]
    if wat:
        made.append(water(col, shape))
        r = RIVER
        far_top = LAKE_FAR if wat == "lake" else r["far_top"]
        banks = []
        for side_y in ((r["near_edge"] + 1.2,) + (() if wat == "lake" else (r["far_edge"] - 1.2,))):
            x = -EDGE + rnd.uniform(0, 10)
            while x < EDGE:
                if rnd.random() < 0.55 and (side_y < r["near_edge"] - 20 or not -18 < x < 18):  # the stage's own bank stays open
                    banks.append((x, side_y + rnd.uniform(-0.8, 0.8), shape.height(x, side_y)))
                x += rnd.uniform(5.0, 14.0)
        made.append(reeds(col, "fx_reeds_banks", banks, seed + 3))
        if wat == "river":  # trees along the far bank (past the town's ends, when a town stands there)
            spots = []
            x = -EDGE + 20
            while x < EDGE - 20:
                if town_band and town_band[0] - 10 < x < town_band[1] + 10:
                    x += 20.0
                    continue
                y = far_top - rnd.uniform(4.0, 16.0)
                spots.append((x, y, shape.height(x, y), rnd.uniform(8.0, 13.0)))
                x += rnd.uniform(12.0, 26.0)
            made += trees(col, "bank_tree", spots, seed + 5)
    claims = []  # ground the land's own trees and bushes stand on (the plan's things keep off it)
    if wood:
        made += trees(col, "wood_tree", [(x, y, shape.height(x, y), rnd.uniform(9.0, 16.0)) for x, y, _ in wood], seed + 7)
        claims += [(x, y, 3.0) for x, y, _ in wood]
        under = []
        for x, y, _ in wood:  # bushes between the trunks
            for _ in range(rnd.randint(0, 2)):
                bx, by = x + rnd.uniform(-6, 6), y + rnd.uniform(-6, 6)
                if clear(bx, by, 4.0):
                    under.append((bx, by, shape.height(bx, by), rnd.uniform(0.7, 1.4)))
        made += bushes(col, "undergrowth", under, seed + 8)
        claims += [(bx, by, r * M) for bx, by, _z, r in under]
    # tree lines on the rising land all round, in clumps (a horizon of hills and woods, never an empty edge)
    ring = []
    for k in range(48):
        a0 = k / 48 * math.tau + rnd.uniform(-0.04, 0.04)
        rr0 = rnd.uniform(330.0, 480.0) + (130.0 if wat == "lake" else 0.0)
        for _ in range(rnd.randint(2, 5)):
            a, rr = a0 + rnd.uniform(-0.03, 0.03), rr0 + rnd.uniform(-14.0, 14.0)
            x, y = math.cos(a) * rr, math.sin(a) * rr
            if wat == "lake" and LAKE_FAR - 6 < y < RIVER["near_top"]:
                continue
            if town_band and town_band[0] - 30 < x < town_band[1] + 30 and town_band[2] - 40 < y < town_band[3]:
                continue  # where the town across the river stands
            ring.append((x, y, shape.height(x, y), rnd.uniform(10.0, 17.0)))
    made += trees(col, "edge_tree", ring, seed + 9)
    if wat == "lake":  # trees along the far shore
        x, spots = -EDGE + 30, []
        while x < EDGE - 30:
            y = LAKE_FAR - rnd.uniform(5.0, 20.0)
            spots.append((x, y, shape.height(x, y), rnd.uniform(9.0, 15.0)))
            x += rnd.uniform(10.0, 22.0)
        made += trees(col, "shore_tree", spots, seed + 11)
    # grass in front of the camera, where the ground is seen close
    near_y0 = (RIVER["near_top"] + 1.0) if wat else -60.0
    made.append(grass(col, "fx_grass", shape, -70.0, 70.0, near_y0, 70.0, seed + 13))
    if town_across and wat == "river":  # a riverside in a town: a stone quay, a paved quayside, the town's buildings
        import town as T
        r = RIVER
        quay = arch.mat("stone", "#8A847A")
        face, back, front = r["far_edge"], r["far_edge"] - 1.2, r["far_top"] - 1.0  # units: the wall's two faces, the fronts
        top, z0 = 1.6, r["bed"]  # the wall from the river bed to a parapet above the quayside
        made.append(arch.box("quay_wall", col, (0.0, (face + back) / 2 / M, (top + z0) / 2 / M), (2 * EDGE / M, (face - back) / M, (top - z0) / M), quay))
        pave_top = T.KERB * M - 0.02  # just under the buildings' feet (they stand at kerb height)
        made.append(arch.box("ground_quayside", col, (0.0, (back + front) / 2 / M, (pave_top - 2.0) / 2 / M), (2 * EDGE / M, (back - front) / M, (pave_top + 2.0) / M),
                             arch.mat("paving", "#9A9286")))
        far = (RIVER["far_top"] - 1.0) / M  # metres: the fronts stand here, facing back across the water (side -1)
        before = set(bpy.data.objects)
        reach = T.ROAD_W / 2 + T.SIDEWALK
        half = TOWN_HALF / M
        T.frontage(col, "farbank", -half, half, far + reach, -1, era, night, rnd, "downtown", far=True)
        T.frontage(col, "farbank_sky", -half, half, far - 22.0 + reach, -1, era, night, rnd, "tall", far=True)
        # its yards: level ground just under the buildings' feet, as in the town
        y_back = town_band[2] / M
        made.append(arch.box("ground_farbank", col, (0.0, (far + y_back) / 2, (T.KERB - 0.02 - 0.3) / 2), (2 * half + 20.0, far - y_back, T.KERB - 0.02 + 0.3),
                             arch.mat("concrete", "#8E887E")))
        made += [o for o in set(bpy.data.objects) - before]
    for o in made:
        if o.type == "MESH":
            o["land"] = True
    return {"water": (LAKE_FAR + 4 if wat == "lake" else RIVER["far_edge"], RIVER["near_edge"]) if wat else None, "ground": ground,
            "made": made, "shape": shape, "claims": claims}


# ----------------------------------------------------------------------------- the kit's outdoor things, made real
# (when the photographed ground is installed, these build the plan's trees, pines, bushes, rocks, bridges and boats
# instead of the kit's blocky ones: builder.py registers them)

def _needle_material():
    m = bpy.data.materials.get("land_needles")
    if m:
        return m
    m = bpy.data.materials.new("land_needles")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.65
    at = nt.nodes.new("ShaderNodeAttribute")
    at.attribute_name = "shade"
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.0, arch._rgb("#16261A")
    els[1].position, els[1].color = 1.0, arch._rgb("#3E5A34")
    nt.links.new(at.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    if "Transmission Weight" in b.inputs:
        b.inputs["Transmission Weight"].default_value = 0.08
    return m


def pine(col, name, height=12.0, seed=1):
    """A conifer (metres, at the origin): a straight trunk tapering to the top, whorls of branches drooping a little,
    shorter toward the top, each fringed with needle sprays."""
    rnd = random.Random(seed)
    wood = bmesh.new()
    arch._tube(wood, Vector((0, 0, 0)), Vector((0, 0, height)), 0.24 * height / 12, 0.03)
    nb = bmesh.new()
    shade = nb.faces.layers.float.new("shade")
    tiers = int(height * 1.1)
    for i in range(tiers):
        z = height * (0.18 + 0.8 * i / tiers)
        reach = (1.0 - (z / height)) * height * 0.32 + 0.35
        for k in range(rnd.randint(5, 7)):
            a = rnd.uniform(0, math.tau)
            d = Vector((math.cos(a), math.sin(a), -0.25 - rnd.uniform(0, 0.2))).normalized()
            start = Vector((0, 0, z))
            tip = start + d * reach
            arch._tube(wood, start, tip, 0.035, 0.012, seg=4)
            side = Vector((-math.sin(a), math.cos(a), 0.0))
            for j in range(int(reach / 0.18) + 2):
                p0 = start.lerp(tip, (j + 0.5) / (int(reach / 0.18) + 2))
                for sd in (-1, 1):  # sprays fanning out both sides of the branch, drooping
                    out = (side * sd + d * 0.4 + Vector((0, 0, -0.35))).normalized() * rnd.uniform(0.22, 0.4)
                    w = side * 0.05
                    vs = [nb.verts.new(p0 * M - w * M), nb.verts.new(p0 * M + w * M), nb.verts.new((p0 + out) * M + w * 0.4 * M), nb.verts.new((p0 + out) * M - w * 0.4 * M)]
                    f = nb.faces.new(vs)
                    f[shade] = rnd.random()
    bark = arch.mat("bark", "#6A5A4A") if arch._photo("bark") else arch.mat("wood", "#4A3A2C")
    return [arch._ob(f"{name}_wood", wood, bark, col, smooth=True), arch._ob(f"{name}_needles", nb, _needle_material(), col)]


def rock_shape(col, name, size, seed, squash=0.6):
    """A weathered rock (metres): a lumpy, flattened stone in the mossy-rock photo, a fifth of it under the ground."""
    rnd = random.Random(seed)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
    off = Vector((rnd.uniform(0, 100), rnd.uniform(0, 100), 0))
    sx, sy = size * rnd.uniform(0.85, 1.1) / 2, size * rnd.uniform(0.7, 0.95) / 2
    for v in bm.verts:
        n = v.co.normalized()
        bump = 1.0 + 0.22 * noise.noise(n * 1.7 + off) + 0.07 * noise.noise(n * 5.0 + off)
        v.co = Vector((n.x * sx, n.y * sy, n.z * size * squash / 2)) * bump * M
        v.co.z -= size * squash * 0.2 * M  # sunk into the ground
    return arch._ob(name, bm, arch.mat("rock", "#8A867A"), col, smooth=True)


def stone_bridge(col, name, span, width=3.0):
    """A stone arch bridge (metres) along y, centred: its deck 2.6 m up, round arches springing below the water so
    their crowns stand about 2 m clear of it, spandrel walls with a capped parapet, each arch's curved underside,
    and a ramp down to the bank at each end."""
    stone = arch.mat("ashlar", "#C8BCA8")
    n = max(1, round(span / 9.0))
    each = span / n
    deck = 2.6  # above the banks
    bottom, crown = -4.5, deck - 0.7
    ops = []
    for k in range(n):
        x0 = -span / 2 + k * each + 0.8
        x1 = -span / 2 + (k + 1) * each - 0.8
        ops.append((x0, bottom + 0.4, x1, crown, True))
    out = []
    for sd in (-1, 1):
        nm = "l" if sd < 0 else "r"
        out.append(arch.wall(f"{name}_side{nm}", col, -span / 2, span / 2, bottom, deck + 0.9, 0.45, ops, stone, y=sd * width / 2 + (0.45 if sd < 0 else 0.0)))
        out.append(arch.box(f"{name}_cap{nm}", col, (0, sd * (width / 2 - 0.2), deck + 0.97), (span + 0.1, 0.6, 0.14), stone))
    out.append(arch.box(f"{name}_deck", col, (0, 0, deck - 0.25), (span, width - 0.9, 0.5), arch.mat("cobbles", "#7A746C")))
    for k, (x0, _z0, x1, z1, _a) in enumerate(ops):  # the underside of each arch, between the two walls
        r = (x1 - x0) / 2
        cx, zs = (x0 + x1) / 2, z1 - r
        bm = bmesh.new()
        rows = []
        for i in range(17):
            a = math.pi * i / 16
            px, pz = cx + r * math.cos(a), zs + r * math.sin(a)
            rows.append([bm.verts.new((px * M, y * M, pz * M)) for y in (-width / 2 + 0.45, width / 2 - 0.45)])
        for i in range(16):
            bm.faces.new((rows[i][0], rows[i + 1][0], rows[i + 1][1], rows[i][1]))
        out.append(arch._ob(f"{name}_vault{k}", bm, stone, col))
    ramp = deck * 4.0  # a gentle slope (1 in 4) down to each bank
    tilt = math.atan2(deck, ramp)
    run = math.hypot(deck, ramp)
    for e in (-1, 1):  # the ramps, with a low kerb each side
        cx = e * (span / 2 + ramp / 2)
        out.append(arch.box(f"{name}_ramp{'a' if e < 0 else 'b'}", col, (cx, 0, deck / 2 - 0.3), (run, width, 0.6), stone, rot=(0, e * tilt, 0)))
        for sd in (-1, 1):
            out.append(arch.box(f"{name}_kerb{'a' if e < 0 else 'b'}{'l' if sd < 0 else 'r'}", col, (cx, sd * (width / 2 - 0.15), deck / 2 + 0.15),
                                (run, 0.3, 0.3), stone, rot=(0, e * tilt, 0)))
    for ob in out:  # turned to run along y
        if ob.rotation_euler.y:
            ob.rotation_euler = (0, ob.rotation_euler.y, 0)
            ob.location = Vector((-ob.location.y, ob.location.x, ob.location.z))
            ob.rotation_euler = (0, ob.rotation_euler.y, math.pi / 2)
        else:
            ob.rotation_euler = (0, 0, math.pi / 2)
    return out


def rowing_boat(col, name, length=4.2, seed=1):
    """A wooden rowing boat (metres) along y: a planked hull lofted from rounded sections, gunwales, three thwarts."""
    wood = arch.mat("wood", "#6E5238")
    beam, depth = length * 0.34, length * 0.15
    bm = bmesh.new()
    secs = 14
    rows = []
    for i in range(secs + 1):
        t = i / secs
        y = (t - 0.5) * length
        w = beam / 2 * math.sin(math.pi * t) ** 0.6 + 0.02
        dz = depth * (0.4 + 0.6 * math.sin(math.pi * t) ** 0.4)
        sheer = depth * 0.25 * (2 * t - 1) ** 2  # the ends rise
        ring = []
        for j in range(9):
            a = math.pi * j / 8
            ring.append(bm.verts.new((w * math.cos(a) * M, y * M, (depth * 0.7 + sheer - dz * math.sin(a)) * M)))  # a third of it in the water
        rows.append(ring)
    for i in range(secs):
        for j in range(8):
            bm.faces.new((rows[i][j], rows[i + 1][j], rows[i + 1][j + 1], rows[i][j + 1]))
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.04 * M)
    out = [arch._ob(f"{name}_hull", bm, wood, col, smooth=True)]
    for k, y in enumerate((-0.25, 0.1, 0.45)):
        w = beam / 2 * math.sin(math.pi * (y + 0.5)) ** 0.6
        out.append(arch.box(f"{name}_thwart{k}", col, (0, y * length, depth * 0.48), (2 * w - 0.06, 0.2, 0.04), arch.mat("wood", "#8A6A48")))
    return out


def register_kit():
    """The kit builds these outdoor things real from now on (trees, pines, bushes, rocks, bridges, boats)."""
    import kit

    def grown(parts):  # a plant's own leaves touch its own twigs, as real ones do: checked by construction
        for o in parts:
            o["land"] = True
        return parts

    def tree_(p, s, c, m, rnd, **_):
        p.parts += grown(arch.tree(p.col, p.name, (0, 0, 0), 8.0 * s, seed=rnd.randint(0, 99999), leaves=0.8))
        return p.done((1.0, 1.0))

    def pine_(p, s, c, m, rnd, **_):
        p.parts += grown(pine(p.col, p.name, 11.0 * s, seed=rnd.randint(0, 99999)))
        return p.done((1.0, 1.0))

    def bush_(p, s, c, m, rnd, **_):
        before = set(bpy.data.objects)
        arch.bush(p.col, p.name, (0, 0, 0), 0.9 * s, seed=rnd.randint(0, 99999))
        p.parts += grown([o for o in set(bpy.data.objects) - before])
        return p.done((1.0, 1.0))

    def rock_(p, s, c, m, rnd, **_):
        p.parts.append(rock_shape(p.col, f"{p.name}_body", 1.0 * s, rnd.randint(0, 99999)))
        return p.done((1.0, 1.0))

    def boulder_(p, s, c, m, rnd, **_):
        p.parts.append(rock_shape(p.col, f"{p.name}_body", 2.6 * s, rnd.randint(0, 99999), squash=0.7))
        return p.done((1.0, 1.0))

    def bridge_(p, s, c, m, rnd, span=10.0, **_):
        p.parts += stone_bridge(p.col, p.name, span * s / M, 3.0 * s)
        return p.done((3.0 * s * M, span * s))

    def boat_(p, s, c, m, rnd, **_):
        p.parts += rowing_boat(p.col, p.name, 4.2 * s, rnd.randint(0, 99999))
        return p.done((1.0, 1.0))
    kit.MAKERS.update({"tree": tree_, "pine": pine_, "bush": bush_, "rock": rock_, "boulder": boulder_, "bridge": bridge_, "boat": boat_})
