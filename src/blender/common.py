"""Shared helpers for the Blender scene scripts. Run only inside Blender's bundled Python."""

import json
import math
import os

import bpy
import mathutils

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
ASSETS = os.path.join(ROOT, "assets")
CACHE = os.path.join(ROOT, "cache", "blender")

# World units are Roblox-like "studs": a kid avatar is ~5.2 tall.
# The old three.js layout used ~1.9 for a kid, so its numbers are scaled by U.
U = 2.75


def load_json(path):
    with open(path if os.path.isabs(path) else os.path.join(ROOT, path), encoding="utf-8") as fh:
        return json.load(fh)


def rgb(hex_color, alpha=1.0):
    """'#RRGGBB' (sRGB) -> linear RGBA tuple for Blender colour sockets."""
    h = hex_color.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (*out, alpha)


def material(name, color, rough=0.6, emission=None, strength=0.0, metallic=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = rgb(color)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metallic
    if emission:
        bsdf.inputs["Emission Color"].default_value = rgb(emission)
        bsdf.inputs["Emission Strength"].default_value = strength
    return m


def _nodes(m):
    nt = m.node_tree
    return nt, nt.nodes, nt.links, nt.nodes.get("Principled BSDF")


def _coords(nt, scale=(1, 1, 1), rot=(0, 0, 0)):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = scale
    mp.inputs["Rotation"].default_value = rot
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    return mp.outputs["Vector"]


def _ramp(nt, fac, a, b, pos=(0.0, 1.0)):
    r = nt.nodes.new("ShaderNodeValToRGB")
    r.color_ramp.elements[0].position, r.color_ramp.elements[1].position = pos
    r.color_ramp.elements[0].color, r.color_ramp.elements[1].color = rgb(a), rgb(b)
    nt.links.new(fac, r.inputs["Fac"])
    return r.outputs["Color"]


def _bump(nt, height, strength, dist=0.02):
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = strength
    bp.inputs["Distance"].default_value = dist
    nt.links.new(height, bp.inputs["Height"])
    return bp.outputs["Normal"]


def wood(name, light, dark, rough=0.5, grain_axis="Y", scale=1.0):
    """Painted-look wood with visible grain and ring streaks (procedural, no image files)."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = material(name, light, rough)
    nt, nodes, links, bsdf = _nodes(m)
    s = {"X": (0.6, 6, 6), "Y": (6, 0.6, 6), "Z": (6, 6, 0.6)}[grain_axis]
    vec = _coords(nt, tuple(v * scale for v in s))
    wave = nodes.new("ShaderNodeTexWave")
    wave.wave_type, wave.bands_direction = "BANDS", "X" if grain_axis != "X" else "Y"
    wave.inputs["Scale"].default_value = 1.6
    wave.inputs["Distortion"].default_value = 7.0
    wave.inputs["Detail"].default_value = 4.0
    links.new(vec, wave.inputs["Vector"])
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 3.0
    links.new(vec, noise.inputs["Vector"])
    mix = nodes.new("ShaderNodeMath")
    mix.operation = "MULTIPLY_ADD"
    links.new(wave.outputs["Fac"], mix.inputs[0])
    mix.inputs[1].default_value = 0.7
    links.new(noise.outputs["Fac"], mix.inputs[2])
    links.new(_ramp(nt, mix.outputs[0], light, dark, (0.25, 1.05)), bsdf.inputs["Base Color"])
    links.new(_bump(nt, wave.outputs["Fac"], 0.12), bsdf.inputs["Normal"])
    rr = nodes.new("ShaderNodeMapRange")
    links.new(noise.outputs["Fac"], rr.inputs["Value"])
    rr.inputs["To Min"].default_value, rr.inputs["To Max"].default_value = rough - 0.12, rough + 0.12
    links.new(rr.outputs["Result"], bsdf.inputs["Roughness"])
    return m


def fabric(name, color, stripe=None, stripe_scale=4.0, checker=None, rough=0.92, sheen=0.5):
    """Soft cloth: fine weave bump and sheen, optional stripes or a quilted check."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = material(name, color, rough)
    nt, nodes, links, bsdf = _nodes(m)
    bsdf.inputs["Sheen Weight"].default_value = sheen
    bsdf.inputs["Specular IOR Level"].default_value = 0.12  # cloth has almost no shine: no plastic hot spots
    vec = _coords(nt)
    weave = nodes.new("ShaderNodeTexNoise")
    weave.inputs["Scale"].default_value = 90.0
    weave.inputs["Detail"].default_value = 2.0
    links.new(vec, weave.inputs["Vector"])
    height = weave.outputs["Fac"]
    if stripe or checker:
        if checker:
            ck = nodes.new("ShaderNodeTexChecker")
            ck.inputs["Scale"].default_value = stripe_scale
            ck.inputs["Color1"].default_value, ck.inputs["Color2"].default_value = rgb(color), rgb(checker)
            links.new(vec, ck.inputs["Vector"])
            links.new(ck.outputs["Color"], bsdf.inputs["Base Color"])
            # quilting: soft seams between the squares
            wv = nodes.new("ShaderNodeTexWave")
            wv.inputs["Scale"].default_value = stripe_scale / 2
            links.new(vec, wv.inputs["Vector"])
            height = wv.outputs["Fac"]
        else:
            wv = nodes.new("ShaderNodeTexWave")
            wv.inputs["Scale"].default_value = stripe_scale
            wv.wave_profile = "SAW"
            links.new(vec, wv.inputs["Vector"])
            links.new(_ramp(nt, wv.outputs["Fac"], color, stripe, (0.49, 0.51)), bsdf.inputs["Base Color"])
    links.new(_bump(nt, height, 0.08, 0.01), bsdf.inputs["Normal"])
    return m


def wallpaper(name, base, stripe, accent=None, scale=1.0):
    """Wallpaper: soft vertical stripes with a faint dotted motif and a paper texture."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = material(name, base, 0.85)
    nt, nodes, links, bsdf = _nodes(m)
    vec = _coords(nt, (scale, scale, scale))
    wv = nodes.new("ShaderNodeTexWave")
    wv.bands_direction = "X"
    wv.inputs["Scale"].default_value = 0.9
    links.new(vec, wv.inputs["Vector"])
    col = _ramp(nt, wv.outputs["Fac"], base, stripe, (0.45, 0.55))
    if accent:
        vor = nodes.new("ShaderNodeTexVoronoi")
        vor.inputs["Scale"].default_value = 2.2
        links.new(vec, vor.inputs["Vector"])
        dots = nodes.new("ShaderNodeMath")
        dots.operation = "LESS_THAN"
        links.new(vor.outputs["Distance"], dots.inputs[0])
        dots.inputs[1].default_value = 0.07
        mx = nodes.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        links.new(dots.outputs[0], mx.inputs[0])
        links.new(col, mx.inputs[6])
        mx.inputs[7].default_value = rgb(accent)
        col = mx.outputs[2]
    links.new(col, bsdf.inputs["Base Color"])
    paper = nodes.new("ShaderNodeTexNoise")
    paper.inputs["Scale"].default_value = 40.0
    links.new(vec, paper.inputs["Vector"])
    links.new(_bump(nt, paper.outputs["Fac"], 0.05, 0.01), bsdf.inputs["Normal"])
    return m


def plastic(name, color, rough=0.38, emission=None, strength=0.0):
    """Roblox 'smooth plastic': a clear coat and the faintest surface variation so it never looks flat."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = material(name, color, rough, emission, strength)
    nt, nodes, links, bsdf = _nodes(m)
    bsdf.inputs["Coat Weight"].default_value = 0.25
    bsdf.inputs["Coat Roughness"].default_value = 0.15
    nz = nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 12.0
    links.new(_coords(nt), nz.inputs["Vector"])
    rr = nodes.new("ShaderNodeMapRange")
    links.new(nz.outputs["Fac"], rr.inputs["Value"])
    rr.inputs["To Min"].default_value, rr.inputs["To Max"].default_value = rough - 0.06, rough + 0.06
    links.new(rr.outputs["Result"], bsdf.inputs["Roughness"])
    return m


def glass(name, tint="#DDE8FF"):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = material(name, tint, 0.03)
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Transmission Weight"].default_value = 1.0
    bsdf.inputs["Alpha"].default_value = 0.25
    try:
        m.surface_render_method = "BLENDED"
    except AttributeError:
        pass
    return m


def sphere(name, radius, loc, mat, col, scale=(1, 1, 1), segments=24):
    import bmesh
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=max(8, segments // 2), radius=radius)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    ob.location, ob.scale = loc, scale
    me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = True
    col.objects.link(ob)
    return ob


def cone(name, r1, r2, depth, loc, mat, col, rot=(0, 0, 0), verts=40):
    import bmesh
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=verts, radius1=r1, radius2=r2, depth=depth)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    ob.location, ob.rotation_euler = loc, rot
    me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = True
    col.objects.link(ob)
    return ob


def collection(name, parent=None):
    col = bpy.data.collections.get(name)
    if not col:
        col = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(col)
    return col


def box(name, size, loc, mat, col, bevel=0.12, rot=(0, 0, 0)):
    """A rounded box (Roblox 'smooth plastic' part). size/loc in world units."""
    mesh = bpy.data.meshes.new(name)
    sx, sy, sz = (s / 2 for s in size)
    verts = [(x * sx, y * sy, z * sz) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    ob = bpy.data.objects.new(name, mesh)
    ob.location = loc
    ob.rotation_euler = rot
    if bevel > 0:
        bev = ob.modifiers.new("Bevel", "BEVEL")
        bev.width = min(bevel, *(s * 0.45 for s in size))
        bev.segments = 3
        bev.limit_method = "NONE"
        wn = ob.modifiers.new("WN", "WEIGHTED_NORMAL")
        wn.keep_sharp = True
    mesh.materials.append(mat)
    col.objects.link(ob)
    for p in mesh.polygons:
        p.use_smooth = True
    return ob


def cylinder(name, radius, depth, loc, mat, col, rot=(0, 0, 0), verts=32):
    bm_mesh = bpy.data.meshes.new(name)
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=verts, radius1=radius, radius2=radius, depth=depth)
    bm.to_mesh(bm_mesh)
    bm.free()
    ob = bpy.data.objects.new(name, bm_mesh)
    ob.location = loc
    ob.rotation_euler = rot
    bm_mesh.materials.append(mat)
    for p in bm_mesh.polygons:
        p.use_smooth = True
    col.objects.link(ob)
    return ob


def look_at(ob, target, up=(0, 0, 1)):
    d = mathutils.Vector(target) - ob.location
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def ease(t):
    t = max(0.0, min(1.0, t))
    return 4 * t * t * t if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


def noise(seed, t):
    """Smooth deterministic wobble in [-1, 1] (sum of sines)."""
    return (math.sin(t * 1.7 + seed * 12.9) * 0.5 + math.sin(t * 3.1 + seed * 4.3) * 0.3
            + math.sin(t * 5.3 + seed * 7.7) * 0.2)
