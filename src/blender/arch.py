"""Realistic architecture (owner, 2026-12-03: "those buildings still look so plain … the mesh details are like mobile
games. Take out the roblox aspect when making the locations and buildings. Just use roblox avatars").

Real scale: a person is 5 units tall, so 1 m = 2.78 units (a floor is about 3.3 m, a door 2.3 m). Walls are one mesh
each with real openings cut into them; windows sit back in the wall with frames, glazing bars, sills and lintels or
arches; cornices and string courses are moulded profiles; columns, pilasters, balconies with turned balusters, stoops
with iron railings, wall lamps. Materials have texture, relief and grime. Nothing is bevelled like a toy.

Every function takes metres (m) and builds in units; the front of a building faces +Y, its centre at x = 0, its
ground at z = 0. Each returns the objects it made (all parented later by kit.Parts)."""

import functools
import json
import math
import os

import bmesh
import bpy
from mathutils import Vector

M = 5.0 / 1.8  # units per metre (an avatar is 5 units, a person 1.8 m)
_MATS = {}
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PH = os.path.join(ROOT, "cache", "polyhaven")


def _photo(kind):
    """The downloaded CC0 photo texture for a material kind (config/polyhaven.json): (folder, real size in metres)."""
    try:
        cfg = json.load(open(os.path.join(ROOT, "config", "polyhaven.json")))
        tid = cfg["textures"].get(kind)
        d = os.path.join(PH, tid or "-")
        res = cfg.get("resolution", "2k")
        if tid and os.path.exists(os.path.join(d, f"diff_{res}.jpg")):
            size = (json.load(open(os.path.join(d, "license.json"))).get("real_size_mm") or [1000])[0] / 1000.0
            return d, res, size
    except (OSError, ValueError, KeyError):
        pass
    return None


TINT = {"furniture": 0.45, "finewood": 0.45, "leather": 0.6, "cloth": 0.85, "floorboards": 0.25, "parquet": 0.2, "flagstone": 0.3, "tiles": 0.15,
        "ashlar": 0.7, "trim": 0.9, "stucco": 0.85, "plaster": 0.85, "concrete": 0.5, "brownstone": 0.8, "brick": 0.35, "stone": 0.3, "medieval": 0.25,
        "roof": 0.25, "slate": 0.2, "cobbles": 0.15, "paving": 0.3, "wood": 0.3}


CLEAN = ("roof", "slate", "cobbles", "paving", "floorboards", "parquet", "flagstone", "tiles", "furniture", "finewood", "leather", "cloth")  # no grime


STONY = ("stone", "ashlar", "medieval", "brownstone", "brick", "concrete")
_LUM = {}


def _mean_lum(img):
    """A photo's average brightness (linear), measured once."""
    key = img.filepath
    if key not in _LUM:
        import numpy as np
        px = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        px = px.reshape(-1, 4)[::7, :3] ** 2.2
        _LUM[key] = float((px @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)).mean())
    return _LUM[key]


def _photo_mat(name, kind, color, found, clean=False):
    """A material from photographs of the real thing: colour, roughness, relief (normal map) and crevice shadow, laid
    out at the texture's true size along every wall, tinted toward the colour the plan asks for; grime on top."""
    d, res, size = found
    m, nt, b = _nodes(name, color, 0.8)
    co, z = _wall_coords(nt, 1.0 / (M * size))

    def img(short, colorspace):
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = bpy.data.images.load(os.path.join(d, f"{short}_{res}.jpg"), check_existing=True)
        n.image.colorspace_settings.name = colorspace
        n.interpolation = "Cubic"
        nt.links.new(co, n.inputs["Vector"])
        return n
    diff = img("diff", "sRGB")
    rough = img("rough", "Non-Color")
    nor = img("nor_gl", "Non-Color")
    col = diff.outputs["Color"]
    # tint: the photo's light and shade with the plan's colour (plaster and sandstone take any colour; brick and
    # stone keep most of their own)
    k = TINT.get(kind, 0.3)
    if clean and kind in STONY:
        k = max(k, 0.85)  # indoor stone takes the plan's colour, the photo's own light and shade kept
    if k > 0:
        lum = nt.nodes.new("ShaderNodeRGBToBW")
        nt.links.new(col, lum.inputs[0])
        tint = nt.nodes.new("ShaderNodeMix")
        tint.data_type = "RGBA"
        tint.blend_type = "MULTIPLY"
        tint.inputs["Factor"].default_value = 1.0
        rgbn = nt.nodes.new("ShaderNodeRGB")
        rgbn.outputs[0].default_value = _rgb(color)
        lc = nt.nodes.new("ShaderNodeCombineColor")
        lv = lum.outputs[0]
        if kind in ("stucco", "plaster", "concrete", "trim"):  # flat walls: keep the texture, lose the big stains
            lv = _math(nt, "ADD", _math(nt, "MULTIPLY", lv, 0.35), 0.32)
        gain = 1.8
        if clean and kind in STONY:  # indoor stone: the photo's own darkness lifted so it averages the plan's colour
            gain = min(20.0, 1.0 / max(_mean_lum(diff.image), 0.04))
        g = _math(nt, "MULTIPLY", lv, gain)
        if gain > 1.8:
            g = _math(nt, "MINIMUM", g, 1.6)  # its brightest spots never glare
        for ch in ("Red", "Green", "Blue"):
            nt.links.new(g, lc.inputs[ch])
        nt.links.new(lc.outputs[0], tint.inputs["A"])
        nt.links.new(rgbn.outputs[0], tint.inputs["B"])
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.inputs["Factor"].default_value = k
        nt.links.new(col, mix.inputs["A"])
        nt.links.new(tint.outputs["Result"], mix.inputs["B"])
        col = mix.outputs["Result"]
    if os.path.exists(os.path.join(d, f"ao_{res}.jpg")):  # the photo's own crevice shadow
        ao = img("ao", "Non-Color")
        am = nt.nodes.new("ShaderNodeMix")
        am.data_type = "RGBA"
        am.blend_type = "MULTIPLY"
        am.inputs["Factor"].default_value = 0.8
        nt.links.new(col, am.inputs["A"])
        nt.links.new(ao.outputs["Color"], am.inputs["B"])
        col = am.outputs["Result"]
    _weathered(nt, b, col, z, grime=0.3 if kind not in CLEAN and not clean else 0.0)
    nt.links.new(rough.outputs["Color"], b.inputs["Roughness"])
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = 1.0
    nt.links.new(nor.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    return m


def _sun_u(f, img):
    """Where the sun is across a sky photograph (0..1 around the horizon): its brightest spot, cached next to it."""
    cache = f + ".sun.json"
    try:
        return json.load(open(cache))["u"]
    except (OSError, ValueError, KeyError):
        pass
    import numpy as np
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    lum = px.reshape(h, w, 4)[:, :, :3].sum(axis=2)
    y, x = np.unravel_index(int(np.argmax(lum)), lum.shape)
    u = (x + 0.5) / w
    json.dump({"u": u, "v": (y + 0.5) / h}, open(cache, "w"))
    return u


def sky(scene, when="day", strength=1.0, sun_from=60.0):
    """Light a scene with a real sky photograph (CC0 HDRI, config/polyhaven.json skies): its sun casts the shadows.
    sun_from: the sun's direction in degrees from +X toward +Y as seen from the scene (60: in front and to the left
    of fronts that face +Y, so every ledge throws a shadow). Returns False when the sky isn't downloaded."""
    try:
        cfg = json.load(open(os.path.join(ROOT, "config", "polyhaven.json")))
        sid = cfg["skies"][when]
        f = os.path.join(PH, sid, f"sky_{cfg.get('sky_resolution', '4k')}.hdr")
    except (OSError, ValueError, KeyError):
        return False
    if not os.path.exists(f):
        return False
    w = scene.world or bpy.data.worlds.new("world")
    scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    for n in list(nt.nodes):
        if n.type != "OUTPUT_WORLD":
            nt.nodes.remove(n)
    out = next(n for n in nt.nodes if n.type == "OUTPUT_WORLD")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(f, check_existing=True)
    # turn the sky so its sun comes from sun_from. Blender looks a direction up at u = 0.5 - atan2(y, x) / 2pi; the
    # mapping turns the direction by R first, so the sun (at u_sun) is seen from atan2 = 2pi (0.5 - u_sun) - R
    mp.inputs["Rotation"].default_value = (0, 0, math.tau * (0.5 - _sun_u(f, env.image)) - math.radians(sun_from))
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = strength
    nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], env.inputs["Vector"])
    nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    for attr, val in (("sun_threshold", 5.0), ("sun_angle", math.radians(2.0)), ("use_sun_shadow", True), ("sun_shadow_maximum_resolution", 0.002)):
        try:
            setattr(w, attr, val)
        except (AttributeError, TypeError):
            pass
    return True


# ----------------------------------------------------------------------------- materials

def _nodes(name, color, rough):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = _rgb(color)
    b.inputs["Roughness"].default_value = rough
    return m, nt, b


def _rgb(h, a=1.0):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c) + (a,)


def _math(nt, op, a, b=None):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    for i, x in enumerate((a, b)):
        if x is None:
            continue
        if isinstance(x, (int, float)):
            n.inputs[i].default_value = x
        else:
            nt.links.new(x, n.inputs[i])
    return n.outputs[0]


def _wall_coords(nt, scale):
    """Coordinates that run along a wall: (x + y, z) on upright faces, (x, y) on flat ones, so patterns are courses."""
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    along = _math(nt, "ADD", sep.outputs["X"], sep.outputs["Y"])
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    nsep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["True Normal"], nsep.inputs[0])
    flat = _math(nt, "GREATER_THAN", _math(nt, "ABSOLUTE", nsep.outputs["Z"]), 0.5)
    up = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(along, up.inputs["X"])
    nt.links.new(sep.outputs["Z"], up.inputs["Y"])
    fl = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(sep.outputs["X"], fl.inputs["X"])
    nt.links.new(sep.outputs["Y"], fl.inputs["Y"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "VECTOR"
    nt.links.new(flat, mix.inputs["Factor"])
    nt.links.new(up.outputs[0], mix.inputs["A"])
    nt.links.new(fl.outputs[0], mix.inputs["B"])
    sc = nt.nodes.new("ShaderNodeVectorMath")
    sc.operation = "SCALE"
    nt.links.new(mix.outputs["Result"], sc.inputs[0])
    sc.inputs["Scale"].default_value = scale
    return sc.outputs[0], sep.outputs["Z"]


def _weathered(nt, b, base_col, z, grime=0.35, ao=True):
    """Colour variation, grime rising from the ground and dirt in the corners: what makes a wall look old and real."""
    tc = nt.nodes.new("ShaderNodeTexCoord")
    big = nt.nodes.new("ShaderNodeTexNoise")
    big.inputs["Scale"].default_value = 0.35
    big.inputs["Detail"].default_value = 6.0
    nt.links.new(tc.outputs["Object"], big.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.78, 0.76, 0.72, 1)
    ramp.color_ramp.elements[1].color = (1.06, 1.04, 1.0, 1)
    nt.links.new(big.outputs["Fac"], ramp.inputs["Fac"])
    v2 = nt.nodes.new("ShaderNodeMix")
    v2.data_type = "RGBA"
    v2.blend_type = "MULTIPLY"
    v2.inputs["Factor"].default_value = 1.0
    nt.links.new(base_col, v2.inputs["A"])
    nt.links.new(ramp.outputs["Color"], v2.inputs["B"])
    col = v2.outputs["Result"]
    # grime: darker and browner in the first metre and a half above the ground, streaky
    streak = nt.nodes.new("ShaderNodeTexNoise")
    streak.inputs["Scale"].default_value = 2.0
    nt.links.new(tc.outputs["Object"], streak.inputs["Vector"])
    low = _math(nt, "SUBTRACT", 1.0, _math(nt, "MINIMUM", _math(nt, "DIVIDE", z, 1.6 * M), 1.0))
    g = _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", low, low), _math(nt, "ADD", 0.5, streak.outputs["Fac"]))
    gm = nt.nodes.new("ShaderNodeMix")
    gm.data_type = "RGBA"
    gm.blend_type = "MULTIPLY"
    nt.links.new(_math(nt, "MULTIPLY", g, grime), gm.inputs["Factor"])
    nt.links.new(col, gm.inputs["A"])
    gm.inputs["B"].default_value = (0.42, 0.38, 0.33, 1)
    col = gm.outputs["Result"]
    if ao:  # dirt where things meet: under sills, around frames, in the corners
        aon = nt.nodes.new("ShaderNodeAmbientOcclusion")
        aon.inputs["Distance"].default_value = 0.6 * M
        am = nt.nodes.new("ShaderNodeMix")
        am.data_type = "RGBA"
        am.blend_type = "MULTIPLY"
        nt.links.new(_math(nt, "SUBTRACT", 1.0, aon.outputs["AO"]), am.inputs["Factor"])
        nt.links.new(col, am.inputs["A"])
        am.inputs["B"].default_value = (0.45, 0.42, 0.38, 1)
        col = am.outputs["Result"]
    nt.links.new(col, b.inputs["Base Color"])


def _bump(nt, b, height, strength=0.35, distance=0.02):
    bn = nt.nodes.new("ShaderNodeBump")
    bn.inputs["Strength"].default_value = strength
    bn.inputs["Distance"].default_value = distance
    nt.links.new(height, bn.inputs["Height"])
    nt.links.new(bn.outputs["Normal"], b.inputs["Normal"])


def mat(kind, color, clean=False):
    """A realistic material: stucco, stone (ashlar blocks), brownstone, brick, roof (tiles or slate), wood (painted),
    door (painted, glossier), glass, iron, glow (a lamp), fabric (awnings), paving, cobbles. clean: no grime rising
    from the ground (indoors, and things that move: their own origin isn't the ground)."""
    key = (kind, color) if not clean else (kind, color, "clean")
    if key in _MATS:
        return _MATS[key]
    name = f"arch_{kind}_{color.lstrip('#')}" + ("_clean" if clean else "")
    found = _photo(kind)
    if found:  # a photo texture of the real thing (downloaded, CC0)
        _MATS[key] = _photo_mat(name, kind, color, found, clean)
        return _MATS[key]
    if kind in ("stucco", "plaster"):
        m, nt, b = _nodes(name, color, 0.9)
        co, z = _wall_coords(nt, 1.0 / M)
        rgb = nt.nodes.new("ShaderNodeRGB")
        rgb.outputs[0].default_value = _rgb(color)
        _weathered(nt, b, rgb.outputs[0], z)
        fine = nt.nodes.new("ShaderNodeTexNoise")
        fine.inputs["Scale"].default_value = 60.0
        fine.inputs["Detail"].default_value = 8.0
        nt.links.new(co, fine.inputs["Vector"])
        _bump(nt, b, fine.outputs["Fac"], 0.25)
    elif kind in ("stone", "brownstone", "brick"):
        m, nt, b = _nodes(name, color, 0.85 if kind != "brick" else 0.9)
        # blocks of real size: ashlar 0.6 x 0.3 m, brownstone 0.9 x 0.45 m, brick 0.22 x 0.075 m
        w, h, mortar = {"stone": (0.6, 0.3, 0.008), "brownstone": (0.9, 0.45, 0.005), "brick": (0.215, 0.075, 0.011)}[kind]
        co, z = _wall_coords(nt, 1.0 / M)
        bt = nt.nodes.new("ShaderNodeTexBrick")
        bt.offset = 0.5
        bt.inputs["Scale"].default_value = 1.0
        bt.inputs["Brick Width"].default_value = w
        bt.inputs["Row Height"].default_value = h
        bt.inputs["Mortar Size"].default_value = mortar
        bt.inputs["Mortar Smooth"].default_value = 0.2
        bt.inputs["Bias"].default_value = 0.0
        bt.inputs["Color1"].default_value = _rgb(color)
        bt.inputs["Color2"].default_value = tuple(c * 0.74 for c in _rgb(color)[:3]) + (1,)
        bt.inputs["Mortar"].default_value = _rgb("#7E766C" if kind == "brick" else "#6E685E")
        nt.links.new(co, bt.inputs["Vector"])
        _weathered(nt, b, bt.outputs["Color"], z, grime=0.45)
        fine = nt.nodes.new("ShaderNodeTexNoise")
        fine.inputs["Scale"].default_value = 90.0
        fine.inputs["Detail"].default_value = 6.0
        nt.links.new(co, fine.inputs["Vector"])
        height = _math(nt, "ADD", _math(nt, "SUBTRACT", 1.0, bt.outputs["Fac"]), _math(nt, "MULTIPLY", fine.outputs["Fac"], 0.25))
        _bump(nt, b, height, 0.5)
    elif kind in ("roof", "slate"):
        m, nt, b = _nodes(name, color, 0.75)
        co, z = _wall_coords(nt, 1.0 / M)
        bt = nt.nodes.new("ShaderNodeTexBrick")
        bt.offset = 0.5
        bt.inputs["Brick Width"].default_value = 0.32 if kind == "roof" else 0.4
        bt.inputs["Row Height"].default_value = 0.2
        bt.inputs["Mortar Size"].default_value = 0.006
        bt.inputs["Color1"].default_value = _rgb(color)
        bt.inputs["Color2"].default_value = tuple(c * 0.8 for c in _rgb(color)[:3]) + (1,)
        bt.inputs["Mortar"].default_value = (0.03, 0.03, 0.03, 1)
        nt.links.new(co, bt.inputs["Vector"])
        _weathered(nt, b, bt.outputs["Color"], z, grime=0.0)
        _bump(nt, b, _math(nt, "SUBTRACT", 1.0, bt.outputs["Fac"]), 0.6)
    elif kind in ("wood", "door"):
        m, nt, b = _nodes(name, color, 0.55 if kind == "door" else 0.7)
        tc = nt.nodes.new("ShaderNodeTexCoord")
        grain = nt.nodes.new("ShaderNodeTexWave")
        grain.inputs["Scale"].default_value = 6.0
        grain.inputs["Distortion"].default_value = 4.0
        nt.links.new(tc.outputs["Object"], grain.inputs["Vector"])
        rgb = nt.nodes.new("ShaderNodeRGB")
        rgb.outputs[0].default_value = _rgb(color)
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        mx.blend_type = "MULTIPLY"
        mx.inputs["Factor"].default_value = 0.12
        nt.links.new(rgb.outputs[0], mx.inputs["A"])
        nt.links.new(grain.outputs["Color"], mx.inputs["B"])
        nt.links.new(mx.outputs["Result"], b.inputs["Base Color"])
        _bump(nt, b, grain.outputs["Fac"], 0.08)
    elif kind == "glass":  # glazing: it reflects the street and you see the dim room behind it
        m, nt, b = _nodes(name, color, 0.06)
        b.inputs["IOR"].default_value = 1.5
        b.inputs["Alpha"].default_value = 0.45
        try:
            m.surface_render_method = "DITHERED"
        except AttributeError:
            m.blend_method = "HASHED"
    elif kind == "pane":  # a room's own window from inside: clear glass, a faint reflection, the view sharp through it
        m, nt, b = _nodes(name, color, 0.03)
        b.inputs["IOR"].default_value = 1.5
        b.inputs["Alpha"].default_value = 0.1
        try:
            m.surface_render_method = "BLENDED"
        except AttributeError:
            m.blend_method = "BLEND"
    elif kind == "roomlit":  # a lit room seen through a window: warm, brighter in the middle, never a white slab
        m, nt, b = _nodes(name, "#000000", 0.9)
        tc = nt.nodes.new("ShaderNodeTexCoord")
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = 0.5
        nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = tuple(c * 0.25 for c in _rgb(color)[:3]) + (1,)
        ramp.color_ramp.elements[1].color = _rgb(color)
        nt.links.new(nz.outputs["Fac"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = 0.9
    elif kind == "room":  # the inside of a room seen through a window: dim, warm, a little uneven
        m, nt, b = _nodes(name, color, 0.9)
        tc = nt.nodes.new("ShaderNodeTexCoord")
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = 0.8
        nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = tuple(c * 0.35 for c in _rgb(color)[:3]) + (1,)
        ramp.color_ramp.elements[1].color = _rgb(color)
        nt.links.new(nz.outputs["Fac"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    elif kind == "plastic_glass":  # distant windows: dark, a little glossy
        m, nt, b = _nodes(name, color, 0.15)
    elif kind == "iron":
        m, nt, b = _nodes(name, color, 0.45)
        b.inputs["Metallic"].default_value = 0.9
    elif kind == "glow":  # a lit room or a lamp: warm, bright, never a blown-out white block
        m, nt, b = _nodes(name, color, 0.4)
        b.inputs["Base Color"].default_value = (0.0, 0.0, 0.0, 1.0)
        b.inputs["Emission Color"].default_value = _rgb(color)
        b.inputs["Emission Strength"].default_value = 1.6
    elif kind == "fabric":
        m, nt, b = _nodes(name, color, 0.95)
        tc = nt.nodes.new("ShaderNodeTexCoord")
        weave = nt.nodes.new("ShaderNodeTexNoise")
        weave.inputs["Scale"].default_value = 300.0
        nt.links.new(tc.outputs["Object"], weave.inputs["Vector"])
        _bump(nt, b, weave.outputs["Fac"], 0.15)
    elif kind in ("paving", "cobbles"):
        m, nt, b = _nodes(name, color, 0.85)
        co, z = _wall_coords(nt, 1.0 / M)
        bt = nt.nodes.new("ShaderNodeTexBrick")
        bt.offset = 0.5 if kind == "cobbles" else 0.0
        bt.inputs["Brick Width"].default_value = 0.6 if kind == "paving" else 0.14
        bt.inputs["Row Height"].default_value = 0.6 if kind == "paving" else 0.1
        bt.inputs["Mortar Size"].default_value = 0.01
        bt.inputs["Color1"].default_value = _rgb(color)
        bt.inputs["Color2"].default_value = tuple(c * 0.84 for c in _rgb(color)[:3]) + (1,)
        bt.inputs["Mortar"].default_value = _rgb("#4A4640")
        nt.links.new(co, bt.inputs["Vector"])
        _weathered(nt, b, bt.outputs["Color"], z, grime=0.0)
        _bump(nt, b, _math(nt, "SUBTRACT", 1.0, bt.outputs["Fac"]), 0.6)
    else:
        m, nt, b = _nodes(name, color, 0.6)
    _MATS[key] = m
    return m


# ----------------------------------------------------------------------------- geometry

def _ob(name, bm, material, col, loc=(0, 0, 0), smooth=False):
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material)
    for p in me.polygons:
        p.use_smooth = smooth
    ob = bpy.data.objects.new(name, me)
    ob.location = loc
    col.objects.link(ob)
    return ob


def _cube(bm, c, s):
    """An axis-aligned box into a bmesh: centre c, size s (units)."""
    r = bmesh.ops.create_cube(bm, size=1.0)
    for v in r["verts"]:
        v.co = Vector((c[0] + v.co.x * s[0], c[1] + v.co.y * s[1], c[2] + v.co.z * s[2]))
    return r["verts"]


def box(name, col, c, s, material, rot=None):
    """A box from metres: centre c, size s; rot (radians) turns it about its own centre."""
    bm = bmesh.new()
    if rot is None:
        _cube(bm, [x * M for x in c], [x * M for x in s])
        return _ob(name, bm, material, col)
    _cube(bm, (0, 0, 0), [x * M for x in s])
    ob = _ob(name, bm, material, col, loc=tuple(x * M for x in c))
    ob.rotation_euler = rot
    return ob


def outline(x0, z0, x1, z1, arch, n=12):
    """An opening's edge as points (metres, counter-clockwise from bottom left). arch: a round top (half circle)."""
    if not arch:
        return [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
    r = (x1 - x0) / 2
    cx, zs = (x0 + x1) / 2, z1 - r
    pts = [(x0, z0), (x1, z0), (x1, zs)]
    for k in range(1, n):
        a = math.pi * k / n
        pts.append((cx + r * math.cos(a), zs + r * math.sin(a)))
    pts.append((x0, zs))
    return pts


def wall(name, col, x0, x1, z0, z1, thick, openings, material, y=0.0):
    """A wall (metres) from x0 to x1 and z0 to z1, its face at y, `thick` deep, with openings cut right through:
    [(x0, z0, x1, z1, arch)]. One mesh: the reveals of every opening are its own faces (they catch the shadow)."""
    bm = bmesh.new()
    loops = [outline(x0, z0, x1, z1, False)] + [outline(*o) for o in openings]
    edges = []
    for k, lp in enumerate(loops):
        if k:  # holes go the other way round
            lp = list(reversed(lp))
        vs = [bm.verts.new((px * M, y * M, pz * M)) for px, pz in lp]
        for i in range(len(vs)):
            edges.append(bm.edges.new((vs[i], vs[(i + 1) % len(vs)])))
    bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=True, edges=edges, normal=Vector((0, 1, 0)))
    for f in bm.faces:
        if f.normal.y < 0:
            f.normal_flip()
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=thick * M)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return _ob(name, bm, material, col)


def profile_run(name, col, pts, x0, x1, y, z, material):
    """A moulding: a profile (list of (out, up) in metres, from the wall face outward) run along x from x0 to x1 at
    height z on a wall whose face is at y. Cornices, string courses, plinths, hoods."""
    bm = bmesh.new()
    a = [bm.verts.new((x0 * M, (y + o) * M, (z + u) * M)) for o, u in pts]
    b = [bm.verts.new((x1 * M, (y + o) * M, (z + u) * M)) for o, u in pts]
    for i in range(len(pts) - 1):
        bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
    bm.faces.new(a)
    bm.faces.new(list(reversed(b)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return _ob(name, bm, material, col)


CORNICE = [(0.0, 0.0), (0.05, 0.0), (0.05, 0.06), (0.12, 0.1), (0.14, 0.16), (0.32, 0.22), (0.36, 0.28), (0.36, 0.34),
           (0.0, 0.34)]  # a bold top cornice: fillet, ogee, corona, cyma
BAND = [(0.0, 0.0), (0.06, 0.0), (0.08, 0.04), (0.08, 0.12), (0.04, 0.16), (0.0, 0.16)]  # a string course
PLINTH = [(0.0, 0.0), (0.1, 0.0), (0.1, 0.55), (0.06, 0.62), (0.0, 0.62)]


def lathe(name, col, prof, at, material, seg=16):
    """A turned shape (balusters, column shafts, lamp posts): prof = [(radius, z)] in metres, spun round z."""
    bm = bmesh.new()
    vs = [bm.verts.new((r * M, 0, z * M)) for r, z in prof]
    for i in range(len(vs) - 1):
        bm.edges.new((vs[i], vs[i + 1]))
    bmesh.ops.spin(bm, geom=bm.verts[:] + bm.edges[:], cent=(0, 0, 0), axis=(0, 0, 1), angle=math.tau, steps=seg, use_merge=True)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
    bmesh.ops.holes_fill(bm, edges=bm.edges[:], sides=seg + 2)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return _ob(name, bm, material, col, loc=tuple(v * M for v in at), smooth=True)


BALUSTER = [(0.0, 0.0), (0.07, 0.0), (0.07, 0.05), (0.04, 0.08), (0.035, 0.15), (0.075, 0.32), (0.06, 0.42), (0.03, 0.5),
            (0.045, 0.55), (0.07, 0.6), (0.07, 0.65), (0.0, 0.65)]
SHAFT = lambda h, r: [(0.0, 0.0), (r * 1.35, 0.0), (r * 1.35, 0.12), (r * 1.15, 0.2), (r, 0.3), (r * 0.9, h - 0.35),  # noqa: E731
                      (r * 1.05, h - 0.28), (r * 1.4, h - 0.12), (r * 1.4, h), (0.0, h)]


# ----------------------------------------------------------------------------- parts of a facade

def window(name, col, x0, z0, x1, z1, arch, wall_y, depth, glaze="6-over-6", night=False, lit=False, frame_col="#E8E2D6",
           blinds=0.0, glass="#10161C"):
    """A window in an opening: frame and glass set back in the wall, glazing bars, blinds behind the glass."""
    out = []
    fy = wall_y - 0.14  # the frame's face, 14 cm back from the wall face: the reveal casts its shadow
    fw = 0.06
    fm = mat("wood", frame_col)
    # the frame: a ring between the opening's edge and an inset edge, 7 cm deep
    pa, pb = outline(x0, z0, x1, z1, arch), outline(x0 + fw, z0 + fw, x1 - fw, z1 - fw, arch)
    bm = bmesh.new()
    fa = [bm.verts.new((px * M, fy * M, pz * M)) for px, pz in pa]
    fb = [bm.verts.new((px * M, fy * M, pz * M)) for px, pz in pb]
    for i in range(len(pa)):
        j = (i + 1) % len(pa)
        bm.faces.new((fa[i], fa[j], fb[j], fb[i]))
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.07 * M)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    out.append(_ob(f"{name}_frame", bm, fm, col))
    # the glass, 4 cm behind the frame's face
    gy = fy - 0.04
    bm = bmesh.new()
    gv = [bm.verts.new((px * M, gy * M, pz * M)) for px, pz in pb]
    bm.faces.new(gv)
    out.append(_ob(f"{name}_glass", bm, mat("glass", glass), col))
    # glazing bars (in front of the glass, behind the frame's face)
    if glaze != "none":
        cols, rows = {"6-over-6": (3, 4), "2-over-2": (2, 2), "casement": (2, 3), "french": (2, 4)}.get(glaze, (2, 2))
        iw, top = (x1 - x0) - 2 * fw, (z1 - fw - ((x1 - x0) / 2 if arch else 0))
        by = fy - 0.02
        for c in range(1, cols):
            x = x0 + fw + iw * c / cols
            h = (z1 - fw) - (z0 + fw) if arch else top - (z0 + fw)
            if arch:  # up to the arch above this bar
                r = (x1 - x0) / 2 - fw
                dx = x - (x0 + x1) / 2
                h = (z1 - (x1 - x0) / 2) + math.sqrt(max(0.0, r * r - dx * dx)) - (z0 + fw)
            out.append(box(f"{name}_bar{c}", col, (x, by, z0 + fw + h / 2), (0.03, 0.03, h), fm))
        for r_ in range(1, rows):
            z = z0 + fw + (top - z0 - fw) * r_ / rows
            out.append(box(f"{name}_rail{r_}", col, ((x0 + x1) / 2, by - 0.003, z), (iw - 0.01, 0.031, 0.03 if r_ != rows // 2 else 0.05), fm))
    # the room behind: a dim back wall a metre inside (warm and bright when the light is on)
    room_col = ["#6A5A4A", "#4E4A46", "#7A6650", "#5A4E44"][int(abs(x0 * 7 + z0 * 3)) % 4]
    out.append(box(f"{name}_room", col, ((x0 + x1) / 2, wall_y - depth - 1.0, (z0 + z1) / 2), (x1 - x0 + 0.6, 0.05, z1 - z0 + 0.6),
                   mat("roomlit", "#FFB870") if lit else mat("room", room_col)))
    if lit:  # the lamp in that room: its light falls through the window onto the sill and the street
        ld = bpy.data.lights.new(f"{name}_roomlight", "POINT")
        ld.energy, ld.color, ld.shadow_soft_size = 60.0, (1.0, 0.78, 0.5), 0.4
        # a soft glow, not a shadow caster: a town at night has hundreds of lit rooms, and with every one casting
        # shadows Eevee runs out of shadow memory and drops the street lamps' shadows (the ones you see)
        ld.use_shadow = False
        ld.use_custom_distance, ld.cutoff_distance = True, 5.0 * M
        lo = bpy.data.objects.new(f"{name}_roomlight", ld)
        lo.location = ((x0 + x1) / 2 * M, (wall_y - depth - 0.5) * M, (z0 + z1) / 2 * M)
        col.objects.link(lo)
    if blinds > 0 and not lit:  # a blind pulled part way down behind the glass
        h = (z1 - z0 - 2 * fw) * blinds
        out.append(box(f"{name}_blind", col, ((x0 + x1) / 2, gy - 0.05, z1 - fw - h / 2 - (((x1 - x0) / 2) if arch else 0)),
                       (x1 - x0 - 2 * fw - 0.02, 0.01, h), mat("fabric", "#E6DCC6")))
    return out


def sill(name, col, x0, x1, z, wall_y, material):
    return box(name, col, ((x0 + x1) / 2, wall_y + 0.04, z - 0.04), (x1 - x0 + 0.18, 0.16, 0.08), material)


def lintel(name, col, x0, x1, z, wall_y, material, keystone=True):
    out = [box(name, col, ((x0 + x1) / 2, wall_y + 0.03, z + 0.12), (x1 - x0 + 0.2, 0.1, 0.24), material)]
    if keystone:
        out.append(box(f"{name}_key", col, ((x0 + x1) / 2, wall_y + 0.055, z + 0.15), (0.16, 0.13, 0.34), material))
    return out


def archivolt(name, col, x0, x1, z1, wall_y, material, n=14):
    """The stone ring round an arched opening, standing 4 cm proud of the wall, with a keystone."""
    r = (x1 - x0) / 2
    cx, zs = (x0 + x1) / 2, z1 - r
    bm = bmesh.new()
    inner, outer = [], []
    for k in range(n + 1):
        a = math.pi * k / n
        inner.append(bm.verts.new(((cx + r * math.cos(a)) * M, wall_y * M, (zs + r * math.sin(a)) * M)))
        outer.append(bm.verts.new(((cx + (r + 0.16) * math.cos(a)) * M, wall_y * M, (zs + (r + 0.16) * math.sin(a)) * M)))
    for k in range(n):
        bm.faces.new((inner[k], outer[k], outer[k + 1], inner[k + 1]))
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=-0.045 * M)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    out = [_ob(name, bm, material, col)]
    out.append(box(f"{name}_key", col, (cx, wall_y + 0.06, z1 + 0.06), (0.2, 0.12, 0.36), material))
    return out


def door(name, col, x0, x1, z0, z1, wall_y, color="#1E2A22", lamps=False, night=False, transom=True):
    """A panelled door set back in its opening, a fanlight above it, lamps either side."""
    out = []
    dy = wall_y - 0.16
    top = z1 - (0.45 if transom else 0.0)
    dm = mat("door", color)
    out.append(box(f"{name}_leaf", col, ((x0 + x1) / 2, dy, (z0 + top) / 2), (x1 - x0 - 0.04, 0.07, top - z0 - 0.02), dm))
    # raised panels: two columns of three
    pw, ph = (x1 - x0 - 0.32) / 2, (top - z0 - 0.5) / 3
    for i in range(2):
        for k in range(3):
            cx = x0 + 0.14 + pw / 2 + i * (pw + 0.04)
            cz = z0 + 0.18 + ph / 2 + k * (ph + 0.07)
            out.append(box(f"{name}_panel{i}{k}", col, (cx, dy + 0.045, cz), (pw, 0.025, ph), dm))
    out.append(box(f"{name}_knob", col, (x1 - 0.12, dy + 0.07, z0 + 1.05), (0.05, 0.06, 0.05), mat("iron", "#B89A5A")))
    if transom:
        out.append(box(f"{name}_transom", col, ((x0 + x1) / 2, dy - 0.01, top + 0.23), (x1 - x0 - 0.06, 0.02, 0.38),
                       mat("glow", "#FFD9A0") if night else mat("glass", "#10161C")))
        out.append(box(f"{name}_transom_bar", col, ((x0 + x1) / 2, dy + 0.03, top + 0.02), (x1 - x0 - 0.02, 0.06, 0.06), dm))
    if lamps:
        for sd, lx in ((-1, x0 - 0.35), (1, x1 + 0.35)):
            out.append(lathe(f"{name}_lamp{sd}", col, [(0.0, 0.0), (0.09, 0.0), (0.11, 0.18), (0.08, 0.36), (0.0, 0.4)],
                             (lx, wall_y + 0.16, z0 + 1.9), mat("glow", "#FFE3B0") if night else mat("glass", "#C8C0A8")))
            out.append(box(f"{name}_lampbracket{sd}", col, (lx, wall_y + 0.07, z0 + 1.9), (0.05, 0.14, 0.05), mat("iron", "#1E1E20")))
            if night:
                ld = bpy.data.lights.new(f"{name}_light{sd}", "POINT")
                ld.energy, ld.color, ld.shadow_soft_size = 140.0, (1.0, 0.82, 0.6), 0.2
                ld.use_shadow = False  # a glow on the doorway; the street lamps cast the night's shadows
                ld.use_custom_distance, ld.cutoff_distance = True, 6.0 * M
                lo = bpy.data.objects.new(f"{name}_light{sd}", ld)
                lo.location = (lx * M, (wall_y + 0.4) * M, (z0 + 2.0) * M)
                col.objects.link(lo)
    return out


def balustrade(name, col, x0, x1, y, z, material, rail_col=None):
    """Turned balusters between a base and a hand rail (balconies, parapets)."""
    out = [box(f"{name}_base", col, ((x0 + x1) / 2, y, z + 0.06), (x1 - x0, 0.26, 0.12), material),
           box(f"{name}_rail", col, ((x0 + x1) / 2, y, z + 0.82), (x1 - x0 + 0.04, 0.3, 0.12), material)]
    n = max(2, int((x1 - x0) / 0.24))
    for i in range(n):
        x = x0 + (x1 - x0) * (i + 0.5) / n
        out.append(lathe(f"{name}_b{i}", col, BALUSTER, (x, y, z + 0.12), mat("trim", "#E2D6BC"), seg=12))
    return out


def balustrade_y(name, col, x, y0, y1, z, material):
    """A balustrade running from the wall outward (the side of a balcony)."""
    out = [box(f"{name}_base", col, (x, (y0 + y1) / 2, z + 0.06), (0.26, y1 - y0, 0.12), material),
           box(f"{name}_rail", col, (x, (y0 + y1) / 2, z + 0.82), (0.3, y1 - y0 + 0.04, 0.12), material)]
    n = max(2, int((y1 - y0) / 0.24))
    for i in range(n):
        out.append(lathe(f"{name}_b{i}", col, BALUSTER, (x, y0 + (y1 - y0) * (i + 0.5) / n, z + 0.12), mat("trim", "#E2D6BC"), seg=12))
    return out


def railing(name, col, pts, height, material):
    """An iron railing along a polyline [(x, y, z)] in metres: bars, a top rail."""
    out = []
    for i in range(len(pts) - 1):
        a, b = Vector(pts[i]), Vector(pts[i + 1])
        n = max(1, int((b - a).length / 0.13))
        for k in range(n + 1):
            p = a.lerp(b, k / n)
            out.append(box(f"{name}_bar{i}_{k}", col, (p.x, p.y, p.z + height / 2), (0.022, 0.022, height), material))
        mid, d = (a + b) / 2, b - a
        out.append(box(f"{name}_top{i}", col, (mid.x, mid.y, mid.z + height), (d.length + 0.04, 0.05, 0.045), material,
                       rot=(0, -math.atan2(d.z, math.hypot(d.x, d.y)), math.atan2(d.y, d.x))))
    return out


def stoop(name, col, x0, x1, wall_y, rise, material, iron):
    """Steps up to a raised front door, iron railings both sides (a brownstone stoop)."""
    steps = max(2, round(rise / 0.17))
    h, d = rise / steps, 0.3
    pts = [(0.0, 0.0), (d * steps, 0.0)]  # one mesh: the staircase profile run across the stoop's width
    for k in range(steps):
        pts += [(d * (steps - k), h * (k + 1)), (d * (steps - k - 1), h * (k + 1))]
    return [profile_run(f"{name}_steps", col, pts, x0, x1, wall_y, 0.0, material)]


# ----------------------------------------------------------------------------- whole facades

def brownstone(col, name, x, width=7.0, floors=4, night=False, shop=None, color="#6E4A3A", trim="#D9D2C4", door_col="#1F2B24"):
    """A New York style row house (owner's reference): stone or brick front, tall 2-over-2 windows with stone
    lintels and sills, a bold bracketed cornice, a stoop to an arched door. shop: a ground-floor shop instead,
    (its name, its awning colour), with a glazed shop front, a sign band and awnings."""
    made = []
    fh = 3.4
    H = fh * floors
    wm = mat("brownstone" if shop is None else "brick", color)
    tm = mat("trim", trim)
    bays = 3
    bw = width / bays
    ops, wins = [], []
    base = 1.2 if shop is None else 0.0  # a raised ground floor over the stoop
    for f in range(floors):
        for i in range(bays):
            if f == 0 and shop is not None:
                continue
            cx = x - width / 2 + bw * (i + 0.5)
            if f == 0 and i == 0:  # the front door, up the stoop
                ops.append((cx - 0.6, base, cx + 0.6, base + 2.6, True))
                continue
            z0 = (base if f == 0 else 0) + f * fh + 0.9
            ww, wh = 1.0, 2.0 if f < floors - 1 else 1.7
            ops.append((cx - ww / 2, z0, cx + ww / 2, z0 + wh, False))
            wins.append((cx - ww / 2, z0, cx + ww / 2, z0 + wh))
    if shop is not None:  # the shop front: one wide opening on the ground floor
        ops.append((x - width / 2 + 0.35, 0.25, x + width / 2 - 0.35, 3.0, False))
    made.append(wall(f"{name}_wall", col, x - width / 2, x + width / 2, 0, H, 0.45, ops, wm))
    for k, (a, z0, b, z1) in enumerate(wins):
        made += window(f"{name}_w{k}", col, a, z0, b, z1, False, 0.0, 0.45, "2-over-2", night, night and (k * 7) % 5 < 2,
                       frame_col="#E6E0D2", blinds=0.25 + 0.45 * ((k * 13) % 7) / 7)
        made.append(sill(f"{name}_sill{k}", col, a, b, z0, 0.0, tm))
        made += lintel(f"{name}_lintel{k}", col, a, b, z1, 0.0, tm, keystone=False)
    # string courses and the cornice with brackets
    for f in range(1, floors):
        made.append(profile_run(f"{name}_band{f}", col, BAND, x - width / 2, x + width / 2, 0.0, f * fh + (base if f == 1 and shop is None else 0) - 0.08, tm))
    made.append(profile_run(f"{name}_cornice", col, CORNICE, x - width / 2 - 0.05, x + width / 2 + 0.05, 0.0, H - 0.34, mat("door", "#3A2E28")))
    for i in range(int(width / 0.9) + 1):
        bx = x - width / 2 + 0.2 + i * (width - 0.4) / int(width / 0.9)
        made.append(box(f"{name}_bracket{i}", col, (bx, 0.17, H - 0.62), (0.12, 0.32, 0.36), mat("door", "#3A2E28")))
    made.append(profile_run(f"{name}_frieze", col, [(0.0, 0.0), (0.04, 0.0), (0.04, 0.5), (0.0, 0.5)], x - width / 2, x + width / 2, 0.0, H - 0.9, mat("door", "#3A2E28")))
    if shop is None:
        d0 = x - width / 2 + bw * 0.5
        made += door(f"{name}_door", col, d0 - 0.6, d0 + 0.6, base, base + 2.6, 0.0, door_col, lamps=True, night=night, transom=True)
        made += archivolt(f"{name}_arch", col, d0 - 0.6, d0 + 0.6, base + 2.6, 0.0, tm)
        made += stoop(f"{name}_stoop", col, d0 - 0.75, d0 + 0.75, 0.0, base, tm, None)
        iron = mat("iron", "#141416")
        steps = max(2, round(base / 0.17))
        for sd in (-1, 1):
            xr = d0 + sd * 0.72
            made += railing(f"{name}_rail{sd}", col, [(xr, 0.3 * steps + 0.1, 0.0), (xr, 0.15, base)], 0.9, iron)
        made.append(profile_run(f"{name}_plinth", col, PLINTH, x - width / 2, x + width / 2, 0.0, 0.0, tm))
    else:
        label, awning_color = shop
        made += shopfront(col, f"{name}_shop", x - width / 2 + 0.35, x + width / 2 - 0.35, 0.25, 3.0, label, awning_color, night)
    return made


def awning(name, col, x0, x1, wall_y, z_top, depth, drop, material):
    """A shop awning fixed to the wall (owner, 2026-12-03: the old ones floated): a fabric sheet from the wall down and
    out, a valance along its front, fabric cheeks closing both sides, two iron arms holding it up."""
    out = []
    yb, yf, zf = wall_y, wall_y + depth, z_top - drop
    bm = bmesh.new()
    v = [bm.verts.new((px * M, py * M, pz * M)) for px, py, pz in ((x0, yb, z_top), (x1, yb, z_top), (x1, yf, zf), (x0, yf, zf))]
    bm.faces.new(v)
    for x in (x0, x1):  # the cheeks: a triangle under the slope at each end
        bm.faces.new([bm.verts.new((px * M, py * M, pz * M)) for px, py, pz in ((x, yb, z_top), (x, yf, zf), (x, yb, zf))])
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.015 * M)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    out.append(_ob(name, bm, material, col))
    out.append(box(f"{name}_valance", col, ((x0 + x1) / 2, yf + 0.008, zf - 0.11), (x1 - x0, 0.016, 0.22), material))
    iron = mat("iron", "#1A1A1C")
    for k, x in enumerate((x0 + 0.06, x1 - 0.06)):  # arms from the wall up to the front edge
        a, b = Vector((x, yb, zf - 0.35)), Vector((x, yf - 0.03, zf - 0.02))
        d = b - a
        out.append(box(f"{name}_arm{k}", col, tuple((a + b) / 2), (0.025, d.length, 0.025), iron, rot=(math.atan2(d.z, d.y), 0, 0)))
    out.append(box(f"{name}_rail", col, ((x0 + x1) / 2, yb + 0.02, z_top + 0.02), (x1 - x0 + 0.04, 0.05, 0.05), iron))  # its batten on the wall
    return out


def shopfront(col, name, x0, x1, z0, z1, label, awning_color, night):
    """A glazed shop front in an opening: pilasters, a sign band with the shop's name, glazing, a door, awnings."""
    out = []
    pm = mat("door", "#3E4A40")
    n = 3
    w = (x1 - x0) / n
    for i in range(n + 1):  # pilasters between the windows
        px = x0 + i * w
        out.append(box(f"{name}_pil{i}", col, (px, -0.05, (z0 + z1) / 2), (0.22, 0.2, z1 - z0), pm))
    out.append(box(f"{name}_band", col, ((x0 + x1) / 2, 0.02, z1 - 0.3), (x1 - x0 + 0.2, 0.18, 0.6), pm))
    from kit import label_text, Parts  # the shop's name painted on its band
    if label:
        p = Parts(f"{name}_sign", col)
        label_text(p, label, ((x0 + x1) / 2 * M, 0.13 * M, (z1 - 0.3) * M), (x1 - x0) * 0.7 * M, 0.42 * M, "#E8D8A8", 0.015 * M)
        out += p.parts
    for i in range(n):
        a, b = x0 + i * w + 0.12, x0 + (i + 1) * w - 0.12
        if i == n - 1:  # the shop's door in the last bay
            out += door(f"{name}_door", col, a + 0.1, b - 0.1, z0, z1 - 0.65, -0.05, "#2A3A30", night=night, transom=False)
            continue
        out.append(box(f"{name}_stall{i}", col, ((a + b) / 2, -0.05, z0 + 0.35), (b - a, 0.2, 0.7), pm))
        out += window(f"{name}_win{i}", col, a, z0 + 0.7, b, z1 - 0.65, False, -0.05, 0.3, "none", night, night, frame_col="#3E4A40",
                      blinds=0.0)
        # an awning over each window, fixed to the shop front just under the sign band
        out += awning(f"{name}_awning{i}", col, a - 0.04, b + 0.04, 0.06, z1 - 0.62, 1.05, 0.48, mat("fabric", awning_color))
    return out


def villa(col, name, x, width=16.0, night=False, color="#E3D3B4", roof="#9A4A32"):
    """A Mediterranean villa (owner's reference): an arcade of round arches on columns below, arched windows with
    balconies above, a moulded cornice, a red tile roof."""
    made = []
    H1, H2 = 4.2, 3.8
    sm = mat("stucco", color)
    tm = mat("trim", "#E2D6BC")
    n = 5
    bw = width / n
    # ground floor: a deep arcade (a back wall with doors, then a front of arches on columns)
    arches = [(x - width / 2 + bw * i + 0.45, 0.0, x - width / 2 + bw * (i + 1) - 0.45, 3.6, True) for i in range(n)]
    made.append(wall(f"{name}_arcade", col, x - width / 2, x + width / 2, 0, H1, 0.55, arches, sm, y=0.0))
    made.append(wall(f"{name}_back", col, x - width / 2, x + width / 2, 0, H1, 0.3,
                     [(x - width / 2 + bw * i + 0.75, 0.0, x - width / 2 + bw * (i + 1) - 0.75, 2.9, True) for i in range(n)], sm, y=-2.6))
    for i, (a, _z, b, z1, _ar) in enumerate(arches):
        made += archivolt(f"{name}_av{i}", col, a, b, z1, 0.0, tm)
        made += window(f"{name}_gd{i}", col, a + 0.3, 0.0, b - 0.3, 2.9, True, -2.6, 0.3, "french", night, night and i % 2 == 0,
                       frame_col="#5A3A26")
    for i in range(n + 1):
        cx = x - width / 2 + bw * i
        made.append(lathe(f"{name}_col{i}", col, SHAFT(H1 - 0.13, 0.17), (cx, 0.18, 0.0), mat("trim", "#E2D6BC")))  # up to the band
    # the loggia: a ceiling, a stone floor and the two end walls between the arches and the back wall
    made.append(box(f"{name}_loggia_ceiling", col, (x, -1.6, H1 - 0.15), (width - 0.1, 2.3, 0.3), sm))
    made.append(box(f"{name}_loggia_floor", col, (x, -1.6, 0.03), (width - 0.1, 2.3, 0.06), mat("paving", "#C8BCA4")))
    for sd in (-1, 1):
        made.append(box(f"{name}_loggia_end{sd}", col, (x + sd * (width / 2 - 0.2), -1.6, H1 / 2), (0.4, 2.3, H1 - 0.02), sm))
    made += body(f"{name}_block", col, x - width / 2, x + width / 2, 7.0, H1 + H2, sm, 2.9)
    made.append(profile_run(f"{name}_band", col, BAND, x - width / 2, x + width / 2, 0.0, H1 - 0.12, tm))
    # upper floor: arched windows with balconies
    ups = [(x - width / 2 + bw * (i + 0.5) - 0.65, H1 + 0.35, x - width / 2 + bw * (i + 0.5) + 0.65, H1 + 3.1, True) for i in range(n)]
    made.append(wall(f"{name}_upper", col, x - width / 2, x + width / 2, H1, H1 + H2, 0.45, ups, sm))
    for i, (a, z0, b, z1, _ar) in enumerate(ups):
        made += window(f"{name}_up{i}", col, a, z0, b, z1, True, 0.0, 0.45, "french", night, night and i % 3 == 1, frame_col="#5A3A26")
        made += archivolt(f"{name}_uav{i}", col, a, b, z1, 0.0, tm)
        made.append(box(f"{name}_balc{i}", col, ((a + b) / 2, 0.35, z0 - 0.08), (b - a + 0.7, 0.75, 0.16), tm))
        made += balustrade(f"{name}_bal{i}", col, a - 0.3, b + 0.3, 0.62, z0, tm)
        for sd, bx in (("l", a - 0.3), ("r", b + 0.3)):  # and its sides, back to the wall: nobody falls off
            made += balustrade_y(f"{name}_bal{i}{sd}", col, bx, 0.02, 0.6, z0, tm)
    made.append(profile_run(f"{name}_cornice", col, CORNICE, x - width / 2 - 0.1, x + width / 2 + 0.1, 0.0, H1 + H2 - 0.34, tm))
    # a hipped tile roof over the whole block (front slope only matters for the camera; a full hip is built)
    made.append(_hip_roof(f"{name}_roof", col, x - width / 2 - 0.5, x + width / 2 + 0.5, -7.0, 0.85, H1 + H2, 2.6, mat("roof", roof)))
    return made


def body(name, col, x0, x1, depth, height, material, front_thick):
    """The rest of the building behind a front: two side walls and a back wall (metres), so it's a block."""
    span = depth - front_thick
    yc = -(front_thick + depth) / 2
    return [box(f"{name}_side_l", col, (x0 + 0.15, yc, height / 2), (0.3, span, height - 0.01), material),
            box(f"{name}_side_r", col, (x1 - 0.15, yc, height / 2), (0.3, span, height - 0.01), material),
            box(f"{name}_back", col, ((x0 + x1) / 2, -depth + 0.15, height / 2), (x1 - x0 - 0.6, 0.3, height - 0.02), material)]


def _hip_roof(name, col, x0, x1, y0, y1, z, rise, material):
    bm = bmesh.new()
    c = [bm.verts.new((px * M, py * M, z * M)) for px, py in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    inset = min((y1 - y0) / 2, (x1 - x0) / 2) * 0.9
    ym = (y0 + y1) / 2
    r0 = bm.verts.new(((x0 + inset) * M, ym * M, (z + rise) * M))
    r1 = bm.verts.new(((x1 - inset) * M, ym * M, (z + rise) * M))
    bm.faces.new((c[0], c[1], r1, r0))
    bm.faces.new((c[2], c[3], r0, r1))
    bm.faces.new((c[1], c[2], r1))
    bm.faces.new((c[3], c[0], r0))
    bm.faces.new((c[3], c[2], c[1], c[0]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return _ob(name, bm, material, col)


def classical(col, name, x, width=18.0, night=False, color="#D9D4C8"):
    """A classical stone building (owner's reference): a rusticated base, tall windows with pediments between giant
    columns, a balustraded parapet."""
    made = []
    sm = mat("ashlar", color)
    H0, fh, floors = 4.4, 3.8, 3
    H = H0 + fh * (floors - 1)
    n = 6
    bw = width / n
    ops = []
    for f in range(floors):
        for i in range(n):
            cx = x - width / 2 + bw * (i + 0.5)
            if f == 0:
                ops.append((cx - 0.75, 0.6, cx + 0.75, 3.6, True))
            else:
                z0 = H0 + (f - 1) * fh + 0.8
                ops.append((cx - 0.65, z0, cx + 0.65, z0 + 2.4, False))
    made.append(wall(f"{name}_wall", col, x - width / 2, x + width / 2, 0, H, 0.6, ops, sm))
    for k, (a, z0, b, z1, ar) in enumerate(ops):
        made += window(f"{name}_w{k}", col, a, z0, b, z1, ar, 0.0, 0.6, "6-over-6" if not ar else "french", night, night and k % 4 == 1,
                       frame_col="#EAE6DC", blinds=0.0)
        if ar:
            made += archivolt(f"{name}_av{k}", col, a, b, z1, 0.0, sm)
        else:
            made.append(sill(f"{name}_sill{k}", col, a, b, z0, 0.0, sm))
            # a pediment: a cornice piece and a low triangle over every upper window
            made.append(profile_run(f"{name}_hood{k}", col, BAND, a - 0.15, b + 0.15, 0.0, z1 + 0.06, sm))
            made.append(_pediment(f"{name}_ped{k}", col, a - 0.15, b + 0.15, z1 + 0.22, 0.0, sm))
    made.append(profile_run(f"{name}_band", col, BAND, x - width / 2, x + width / 2, 0.0, H0 - 0.1, sm))
    # giant columns between the upper bays
    for i in range(n + 1):
        cx = x - width / 2 + bw * i
        # a pedestal from the ground up to the column's foot, capped by a moulded slab: the column stands on it
        made.append(box(f"{name}_ped{i}", col, (cx, 0.34, (H0 - 0.04) / 2), (0.84, 0.86, H0 - 0.04), sm))
        made.append(box(f"{name}_pedcap{i}", col, (cx, 0.36, H0 + 0.02), (0.98, 0.98, 0.14), mat("trim", color)))
        made.append(lathe(f"{name}_col{i}", col, SHAFT(H - H0 - 0.12, 0.26), (cx, 0.36, H0 + 0.09), mat("trim", color)))
    made.append(profile_run(f"{name}_cornice", col, CORNICE, x - width / 2 - 0.1, x + width / 2 + 0.1, 0.0, H - 0.34, sm))
    made += balustrade(f"{name}_parapet", col, x - width / 2, x + width / 2, 0.15, H, sm)
    made += body(f"{name}_block", col, x - width / 2, x + width / 2, 12.0, H, sm, 0.6)
    made.append(_hip_roof(f"{name}_roof", col, x - width / 2 + 0.3, x + width / 2 - 0.3, -11.8, -0.3, H + 0.02, 3.0, mat("slate", "#4A4E52")))
    return made


def _pediment(name, col, x0, x1, z, y, material):
    bm = bmesh.new()
    h = (x1 - x0) * 0.18
    vs = [bm.verts.new((px * M, y * M, pz * M)) for px, pz in ((x0, z), (x1, z), ((x0 + x1) / 2, z + h))]
    bm.faces.new(vs)
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=-0.12 * M)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return _ob(name, bm, material, col)


# ----------------------------------------------------------------------------- plants (owner's references: ivy on the
# walls, trees and shrubs around): leaves are real little leaf shapes, thousands of them in one mesh, each with its
# own shade of green (a colour attribute), lit through from behind like real leaves.

@functools.lru_cache(maxsize=1)  # one look per Blender run
def _leaf_photo():
    """The downloaded CC0 photo of a real leaf (ambientCG, config/polyhaven.json "leaves"): {map: file} or None.
    The photo shows the leaf twice, its top on the left half and its underside on the right."""
    try:
        cfg = json.load(open(os.path.join(ROOT, "config", "polyhaven.json")))
        lid, res = cfg["leaves"]["leaf1"], cfg.get("leaf_resolution", "1K-PNG")
        files = {k: os.path.join(ROOT, "cache", "ambientcg", lid, f"{lid}_{res}_{k}.png") for k in ("Color", "Opacity", "NormalGL", "Roughness")}
        return files if all(os.path.exists(f) for f in files.values()) else None
    except (OSError, ValueError, KeyError):
        return None


def _leaf_mat(name="leaf", base="#3E6A2E"):
    key = ("leaf", name, base)
    if key in _MATS:
        return _MATS[key]
    photo = _leaf_photo() if name == "leaf" else None
    m, nt, b = _nodes(f"arch_{name}" + ("_photo" if photo else ""), base, 0.55)
    at = nt.nodes.new("ShaderNodeAttribute")
    at.attribute_name = "shade"
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    nt.links.new(at.outputs["Fac"], ramp.inputs["Fac"])
    if photo:  # a real leaf: its photo, cut out by its own outline, its veins in relief; each leaf a shade of its own
        tone = [c + (1 - c) * 0.55 for c in _rgb(base)[:3]]  # the plan's green, as a multiplier on the photo
        els[0].position, els[0].color = 0.0, tuple(c * 0.55 for c in tone) + (1.0,)
        els[1].position, els[1].color = 1.0, tuple(min(1.0, c * 1.25) for c in tone) + (1.0,)
        uv = nt.nodes.new("ShaderNodeUVMap")
        uv.uv_map = "UVMap"

        def img(kind, cs):
            n = nt.nodes.new("ShaderNodeTexImage")
            n.image = bpy.data.images.load(photo[kind], check_existing=True)
            n.image.colorspace_settings.name = cs
            n.extension = "CLIP"
            nt.links.new(uv.outputs["UV"], n.inputs["Vector"])
            return n
        colr = img("Color", "sRGB")
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        nt.links.new(colr.outputs["Color"], mix.inputs["A"])
        nt.links.new(ramp.outputs["Color"], mix.inputs["B"])
        nt.links.new(mix.outputs["Result"], b.inputs["Base Color"])
        nt.links.new(img("Opacity", "Non-Color").outputs["Color"], b.inputs["Alpha"])
        nt.links.new(img("Roughness", "Non-Color").outputs["Color"], b.inputs["Roughness"])
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.uv_map = "UVMap"
        nm.inputs["Strength"].default_value = 0.6
        nt.links.new(img("NormalGL", "Non-Color").outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
        for attr, val in (("surface_render_method", "DITHERED"), ("blend_method", "HASHED"), ("use_transparent_shadow", True)):
            try:
                setattr(m, attr, val)
            except (AttributeError, TypeError):
                pass
    else:
        els[0].position, els[0].color = 0.0, _rgb("#1F3A16")
        els[1].position, els[1].color = 1.0, _rgb("#7FA048")
        mid = els.new(0.55)
        mid.color = _rgb(base)
        nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    for inp, val in (("Subsurface Weight", 0.15), ("Transmission Weight", 0.12), ("Coat Weight", 0.15)):
        if inp in b.inputs:
            b.inputs[inp].default_value = val
    _MATS[key] = m
    return m


def _core(name, col, centres, base="#24401A"):
    """The dark leafy mass inside a crown or a hedge, so the gaps between leaves show foliage, not sky.
    centres: [(centre (m), radius (m) or a box size triple)]."""
    bm = bmesh.new()
    for c, r in centres:
        if isinstance(r, (tuple, list)):
            _cube(bm, [v * M for v in c], [v * M for v in r])
        else:
            res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r * M)
            for v in res["verts"]:
                v.co += Vector(c) * M
    return _ob(name, bm, _leaf_mat("leafcore", base), col, smooth=True)


def _leaves(name, col, spots, base="#3E6A2E", size=(0.06, 0.12)):
    """One mesh of leaves. spots: [(position (m), normal it faces, random generator)]. With the leaf photo: a card
    the photo's leaf is cut out of (two triangles), tilted and turned at random. Without it: a pointed oval of 6
    points, a little cupped."""
    import random
    bm = bmesh.new()
    lay = bm.faces.layers.float.new("shade")  # before any face: adding a layer later invalidates them
    photo = _leaf_photo() is not None
    uvl = bm.loops.layers.uv.new("UVMap") if photo else None
    for p, n, rnd in spots:
        s = rnd.uniform(*size)
        n = Vector(n).normalized()
        t = n.orthogonal().normalized()
        t.rotate(__import__("mathutils").Quaternion(n, rnd.uniform(0, math.tau)))
        u = n.cross(t).normalized()
        c = Vector(p)
        tilt = rnd.uniform(-0.6, 0.6)
        def at(a, b, lift=0.0):
            return (c + t * (a * s) + u * (b * s) + n * (lift * s + tilt * a * s * 0.5)) * M
        if photo:  # the left half of the photo: the leaf's top, stalk at the bottom (v 0.12), tip at the top (v 0.9)
            corners = ((-0.55, -0.325, 0.05, 0.12), (-0.55, 0.325, 0.47, 0.12), (0.65, 0.325, 0.47, 0.9), (0.65, -0.325, 0.05, 0.9))
            f = bm.faces.new([bm.verts.new(at(a, b_)) for a, b_, _u, _v in corners])
            for loop, (_a, _b, uu, vv) in zip(f.loops, corners):
                loop[uvl].uv = (uu, vv)
        else:
            vs = [bm.verts.new(at(-0.5, 0.0)), bm.verts.new(at(-0.15, 0.32, 0.12)), bm.verts.new(at(0.3, 0.28, 0.1)),
                  bm.verts.new(at(0.62, 0.0, 0.02)), bm.verts.new(at(0.3, -0.28, 0.1)), bm.verts.new(at(-0.15, -0.32, 0.12))]
            f = bm.faces.new(vs)
        f[lay] = rnd.random()
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(_leaf_mat(base=base))
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    return ob


def ivy(col, name, x0, x1, top, wall_y, seed=1, density=1.0, avoid=()):
    """Ivy climbing a wall that faces +Y at wall_y: vines from the ground, wandering up and sideways, branching,
    leaves thick near the stems; thinner and patchy towards the top. avoid: openings (x0, z0, x1, z1) it stays off."""
    import random
    rnd = random.Random(seed)
    spots = []
    stems = max(3, int((x1 - x0) * 1.6 * density))
    tips = [(rnd.uniform(x0, x1), 0.0, rnd.uniform(top * 0.5, top)) for _ in range(stems)]
    while tips and len(spots) < 40000:
        x, z, end = tips.pop()
        while z < end:
            x = min(x1, max(x0, x + rnd.uniform(-0.12, 0.12)))
            z += rnd.uniform(0.08, 0.16)
            if rnd.random() < 0.05 and z < end - 0.6:
                tips.append((x, z, rnd.uniform(z + 0.4, end)))
            inside = any(a + 0.05 < x < b - 0.05 and c + 0.05 < z < d for a, c, b, d in avoid)
            for _ in range(rnd.randint(7, 12) if not inside else (1 if rnd.random() < 0.2 else 0)):
                px, pz = x + rnd.gauss(0, 0.16), z + rnd.gauss(0, 0.09)
                n = Vector((rnd.uniform(-0.35, 0.35), 1.0, rnd.uniform(-0.1, 0.6)))
                spots.append(((px, wall_y + rnd.uniform(0.03, 0.14), pz), n, rnd))
    return _leaves(name, col, spots, "#3A6430", (0.08, 0.15))


def bush(col, name, at, radius, seed=1, base="#456E30", flat=1.0):
    """A shrub: leaves over a lumpy round crown (several overlapping balls), facing out."""
    import random
    rnd = random.Random(seed)
    spots = []
    blobs = [(Vector((rnd.uniform(-0.4, 0.4) * radius, rnd.uniform(-0.4, 0.4) * radius, rnd.uniform(0.6, 1.1) * radius)), radius * rnd.uniform(0.55, 0.85))
             for _ in range(5)]
    n_leaves = int(2600 * radius * radius / 0.25)
    for _ in range(min(n_leaves, 40000)):
        c, r = blobs[rnd.randrange(len(blobs))]
        d = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized()
        p = c + d * r * rnd.uniform(0.86, 1.05)  # all outside the dark core (r 0.82): no leaf lies on it
        p.z = max(0.05, p.z * flat)
        spots.append(((at[0] + p.x, at[1] + p.y, at[2] + p.z), d + Vector((0, 0, 0.3)), rnd))
    _core(f"{name}_core", col, [((at[0] + c.x, at[1] + c.y, at[2] + c.z * flat), r * 0.82) for c, r in blobs])
    return _leaves(name, col, spots, base, (0.06, 0.12))


def hedge(col, name, x0, x1, y, height=1.0, depth=0.7, seed=1):
    """A clipped hedge along x: leaves on a box-like shape with soft edges."""
    import random
    rnd = random.Random(seed)
    spots = []
    _core(f"{name}_core", col, [(((x0 + x1) / 2, y, height / 2), (x1 - x0 - 0.1, depth - 0.1, height - 0.08))])
    n = int((x1 - x0) * height * 2200)
    for _ in range(min(n, 60000)):
        face = rnd.random()
        x = rnd.uniform(x0, x1)
        if face < 0.45:
            p, nn = (x, y + depth / 2 + rnd.uniform(-0.04, 0.03), rnd.uniform(0.05, height)), (0, 1, 0.1)
        elif face < 0.6:
            p, nn = (x, y - depth / 2 - rnd.uniform(-0.04, 0.03), rnd.uniform(0.05, height)), (0, -1, 0.1)
        else:
            p, nn = (x, y + rnd.uniform(-depth / 2, depth / 2), height + rnd.uniform(-0.05, 0.04)), (0, 0, 1)
        spots.append((p, Vector(nn) + Vector((rnd.uniform(-0.4, 0.4), rnd.uniform(-0.4, 0.4), rnd.uniform(-0.2, 0.4))), rnd))
    return _leaves(name, col, spots, "#3C6228", (0.04, 0.08))


def potted_plant(col, name, at, seed=1, size=1.0):
    """A terracotta pot with a shrub in it."""
    out = [lathe(f"{name}_pot", col, [(0, 0), (0.18 * size, 0), (0.26 * size, 0.42 * size), (0.29 * size, 0.46 * size), (0.29 * size, 0.5 * size),
                                       (0.24 * size, 0.5 * size), (0, 0.46 * size)], at, mat("roof", "#B5603A"))]
    out.append(bush(col, f"{name}_bush", (at[0], at[1], at[2] + 0.35 * size), 0.38 * size, seed))
    return out


def _tube(bm, a, b, r0, r1, seg=7):
    """A tapering round branch from a to b (metres), its end closed."""
    a, b = Vector(a), Vector(b)
    if (b - a).length < 1e-4:
        return
    z = (b - a).normalized()
    x = z.orthogonal().normalized()
    y = z.cross(x)
    ang = [math.tau * i / seg for i in range(seg)]
    r0v = [bm.verts.new((a + (x * math.cos(t) + y * math.sin(t)) * r0) * M) for t in ang]
    r1v = [bm.verts.new((b + (x * math.cos(t) + y * math.sin(t)) * r1) * M) for t in ang]
    for i in range(seg):
        j = (i + 1) % seg
        bm.faces.new((r0v[i], r0v[j], r1v[j], r1v[i]))
    bm.faces.new(list(reversed(r1v)))


def tree(col, name, at, height=7.0, seed=1, base="#4A7232", leaves=1.0):
    """A broadleaf tree grown the way real ones are: a trunk flaring at the root, four or five limbs, thin branches out
    to some thirty small clusters of leaves spread through an oval crown (sky shows between them), the leaves filling
    each cluster. leaves: how dense the clusters are (1.0 a park tree, less for a street of them)."""
    import random
    rnd = random.Random(seed)
    at = Vector(at)
    trunk_h = height * 0.4
    crown_h = height - trunk_h
    wood = bmesh.new()
    _tube(wood, at, at + Vector((0, 0, 0.35)), 0.3, 0.2)  # the root flare
    _tube(wood, at + Vector((0, 0, 0.3)), at + Vector((0, 0, trunk_h)), 0.2, 0.13)
    fork = at + Vector((0, 0, trunk_h * 0.95))
    limbs = []
    k_limbs = rnd.randint(4, 5)
    for k in range(k_limbs):
        az = math.tau * (k + rnd.uniform(-0.3, 0.3)) / k_limbs
        up = math.radians(rnd.uniform(38, 62))
        d = Vector((math.cos(az) * math.cos(up), math.sin(az) * math.cos(up), math.sin(up)))
        start = fork - Vector((0, 0, rnd.uniform(0.0, 0.5)))
        tip = start + d * height * rnd.uniform(0.28, 0.38)
        _tube(wood, start, tip, 0.12, 0.05)
        limbs.append((start, tip, d))
    centre = at + Vector((0, 0, trunk_h + crown_h * 0.5))
    rad = Vector((height * 0.33, height * 0.33, crown_h * 0.52))
    spots = []
    per = int(700 * leaves)
    for _ in range(34):
        while True:  # a cluster somewhere in the outer part of the crown
            v = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-0.8, 1)))
            if 0.45 < v.length <= 1.0:
                break
        cc = centre + Vector((v.x * rad.x, v.y * rad.y, v.z * rad.z))
        start, tip, d = max(limbs, key=lambda l: (cc - l[0]).normalized().dot(l[2]))  # the limb that points its way
        from_ = start + (tip - start) * rnd.uniform(0.6, 1.0)
        _tube(wood, from_, cc, 0.05, 0.02, seg=5)
        r = rnd.uniform(0.5, 0.85)
        for _ in range(per):
            while True:
                q = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1)))
                if q.length <= 1.0:
                    break
            out = q.normalized() if q.length > 1e-3 else Vector((0, 0, 1))
            n = out * 0.6 + Vector((0, 0, 0.55)) + Vector((rnd.gauss(0, 0.35), rnd.gauss(0, 0.35), rnd.gauss(0, 0.2)))
            spots.append((tuple(cc + Vector((q.x * r, q.y * r, q.z * r * 0.8))), n, rnd))
    bark = mat("bark", "#9A9080") if _photo("bark") else mat("wood", "#4A3A2C")  # plane-tree bark, photographed
    return [_ob(f"{name}_wood", wood, bark, col, smooth=True), _leaves(f"{name}_crown", col, spots, base, (0.1, 0.18))]


# ----------------------------------------------------------------------------- the surroundings (owner, 2026-12-03:
# "the map isn't filled in so you can see void"): background blocks, distant rows, hills. Cheap to build, meant to be
# seen from a distance; the buildings the story happens in are the detailed ones above.

SHOP_NAMES = ["Bakery", "Books", "Grocer", "Tailor", "Pharmacy", "Hardware", "Florist", "Butcher", "Barber", "Post Office",
              "Toys", "Hats", "Tea Room", "Bank", "Cobbler", "Fishmonger"]
# the trades of an old street (the true Great Fire video's London of 1666 had a "Post Office" on its corner)
PERIOD_SHOP_NAMES = ["Bakery", "Books", "Grocer", "Tailor", "Apothecary", "Ironmonger", "Chandler", "Butcher", "Barber", "Inn",
                     "Smithy", "Hats", "Draper", "Goldsmith", "Cobbler", "Fishmonger"]
OLD_ERAS = ("ancient", "medieval", "early-modern")


def shop_names(era=None):
    """The shop signs a street of this era can have."""
    return PERIOD_SHOP_NAMES if era in OLD_ERAS else SHOP_NAMES


def backdrop_block(name, col, x, y, w, d, h, wall="brick", color="#8A4A3A", roof="slate", roof_col="#4A4E52", facing=1.0, night=False,
                   seed=1, ground="door", cornice_over=0.15, era=None):
    """A whole building for the background, built to work (owner, 2026-12-03: "most of the buildings lack any type of
    real functionality … there isn't any doors"): an entrance on the street (a framed front door up a step with a
    lamp) or a shop (a lit window of goods, an awning, its trade on a sign); windows up every floor, a cornice, a roof.
    Built facing +Y round its own centre, then turned to face the street (facing -1: the other side)."""
    import random
    rnd = random.Random(seed)
    out = [box(f"{name}_body", col, (0, 0, h / 2), (w, d, h), mat(wall, color))]
    fy = d / 2
    cols, rows = max(2, int(w / 2.2)), max(1, int(h / 3.4))
    trim = mat("trim", "#E6E0D2")
    if ground == "shop":
        sw = min(w - 1.6, 5.5)
        out.append(box(f"{name}_shopframe", col, (0, fy + 0.03, 1.45), (sw + 0.3, 0.06, 2.6), mat("door", rnd.choice(["#2E3A30", "#3A2A24", "#2A3442", "#4A2A2A"]))))
        out.append(box(f"{name}_shopglass", col, (-0.6, fy + 0.07, 1.5), (sw - 1.8, 0.04, 2.0), mat("roomlit", "#FFC890") if night else mat("room", "#5A4E40")))
        out.append(box(f"{name}_shopdoor", col, (sw / 2 - 0.65, fy + 0.07, 1.2), (0.95, 0.05, 2.3), mat("door", "#1E2622")))
        out.append(box(f"{name}_signboard", col, (0, fy + 0.08, 3.1), (sw + 0.3, 0.1, 0.62), mat("door", "#1E1E20")))
        from kit import Parts, label_text
        pp = Parts(f"{name}_sign", col)
        names = shop_names(era)
        label_text(pp, names[seed % len(names)], (0, (fy + 0.16) * M, 3.1 * M), sw * 0.7 * M, 0.5 * M, "#E8D8A8", 0.012 * M)
        out += pp.parts
        out += awning(f"{name}_awning", col, -sw / 2 + 0.2, sw / 2 - 0.2, fy + 0.06, 2.75, 1.0, 0.45,
                      mat("fabric", rnd.choice(["#7A2A2A", "#2A4A3A", "#2A3A5A", "#6A5A2A", "#4A2A4A"])))
    else:
        dx = rnd.choice([-1, 1]) * (w / 2 - 1.3) if w > 6 else 0.0
        out.append(box(f"{name}_doorframe", col, (dx, fy + 0.04, 1.35), (1.5, 0.08, 2.7), trim))
        out.append(box(f"{name}_door", col, (dx, fy + 0.08, 1.25), (1.1, 0.06, 2.4), mat("door", rnd.choice(["#1E2A22", "#3A2218", "#1E2430", "#4A3020"]))))
        out.append(box(f"{name}_step", col, (dx, fy + 0.35, 0.09), (1.7, 0.7, 0.18), mat("trim", "#C8C2B4")))
        out.append(box(f"{name}_lamp", col, (dx + 1.0, fy + 0.14, 2.3), (0.16, 0.16, 0.3), mat("glow", "#FFE0B0") if night else mat("glass", "#B8B4A8")))
    for r in range(rows):
        for c in range(cols):
            wx = -w / 2 + (c + 0.5) * w / cols
            if r == 0 and (ground == "shop" or abs(wx - (dx if ground != "shop" else 0)) < 1.4):
                continue  # the ground floor: the shop front, or the door
            wz = 1.2 + r * 3.4 + 0.9
            lit = night and rnd.random() < 0.35
            ww = min(1.1, w / cols * 0.5)
            # a window that reads as one from across the street: a pale frame, dark glass set in it, a sill
            out.append(box(f"{name}_wf{r}_{c}", col, (wx, fy + 0.02, wz), (ww + 0.16, 0.05, 1.86), trim))
            out.append(box(f"{name}_w{r}_{c}", col, (wx, fy + 0.05, wz), (ww, 0.04, 1.7),
                           mat("roomlit", "#FFB870") if lit else mat("plastic_glass", "#1C232B")))
            out.append(box(f"{name}_ws{r}_{c}", col, (wx, fy + 0.09, wz - 0.95), (ww + 0.3, 0.16, 0.08), mat("trim", "#D8D0C0")))
    # the cornice juts past the sides by cornice_over (0 in a terrace, where it would run into the next building)
    out.append(box(f"{name}_cornice", col, (0, 0.12, h + 0.15), (w + 2 * cornice_over, d + 0.25, 0.3), mat("trim", "#D8D0C0")))
    if roof:
        out.append(_hip_roof(f"{name}_roof", col, -w / 2, w / 2, -d / 2, d / 2, h + 0.3, min(w, d) * 0.3, mat(roof, roof_col)))
    # stand it on its plot, facing its street
    pivot = bpy.data.objects.new(f"{name}_plot", None)
    col.objects.link(pivot)
    pivot.location = (x * M, y * M, 0.0)
    pivot.rotation_euler = (0, 0, 0.0 if facing > 0 else math.pi)
    for ob in out:
        ob.parent = pivot
    return out


def backdrop_row(col, name, x0, x1, y, facing=1.0, depth=10.0, night=False, seed=1, palette=None):
    """A street of background buildings from x0 to x1 along y, like a real one: varied widths, heights and colours,
    front doors and shops on the ground floor, narrow alleys between some, a cross street every few blocks."""
    import random
    rnd = random.Random(seed)
    palette = palette or [("brick", "#8A4A3A"), ("brick", "#7A3E32"), ("stucco", "#D8CBB0"), ("brownstone", "#9A6A52"), ("stucco", "#C9B89A"),
                          ("stone", "#B8B0A2")]
    out, x, k, run = [], x0, 0, rnd.randint(3, 5)
    while x < x1:
        w = rnd.uniform(6.0, 10.0)
        wall, colr = palette[rnd.randrange(len(palette))]
        out += backdrop_block(f"{name}{k}", col, x + w / 2, y, w + 0.02, depth, rnd.uniform(9.0, 16.0), wall, colr,
                              roof=rnd.choice(["slate", "roof", None]), roof_col=rnd.choice(["#4A4E52", "#9A4A32", "#5A4A42"]),
                              facing=facing, night=night, seed=seed * 100 + k, ground="shop" if rnd.random() < 0.45 else "door")
        x += w
        k += 1
        run -= 1
        if run <= 0:  # a cross street, then a new block
            x += rnd.uniform(8.0, 11.0)
            run = rnd.randint(3, 5)
        elif rnd.random() < 0.3:  # a narrow alley
            x += rnd.uniform(1.6, 3.0)
    return out


def hills(col, name, y, x0=-120.0, x1=120.0, seed=1, color="#5E7A44"):
    """Low green hills along the horizon (seen past the last buildings)."""
    import random
    rnd = random.Random(seed)
    bm = bmesh.new()
    x = x0
    while x < x1:
        r = rnd.uniform(18, 34)
        res = bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
        for v in res["verts"]:
            v.co = Vector((x + v.co.x * r, y + v.co.y * r * 0.6, v.co.z * r * rnd.uniform(0.22, 0.35) - 2.0)) * M
        x += r * 1.1
    import outdoor as K
    return _ob(name, bm, K.ground_mat(f"arch_hills_{seed}", color, "#3E5A2E", scale=0.4, bump=0.3), col, smooth=True)


def lawn(col, name, x0, x1, y0, y1, color="#5E8A44"):
    import outdoor as K
    bm = bmesh.new()
    _cube(bm, (((x0 + x1) / 2) * M, ((y0 + y1) / 2) * M, -0.05 * M), ((x1 - x0) * M, (y1 - y0) * M, 0.1 * M))
    return _ob(name, bm, K.ground_mat(f"arch_lawn_{name}", color, "#3E6A2E", scale=0.6, bump=0.25), col)
