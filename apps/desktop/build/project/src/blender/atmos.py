"""Fire, smoke, embers, snow, rain and ash (owner, 2026-11-30: "flames engulfing the archives... by dawn the library
was ash... vanished into the Russian wilderness" need to be seen, not told).

Every effect is one object with a geometry-nodes modifier: points that rise (fire, smoke, embers) or fall (snow,
rain, ash) on a loop driven by the scene's own time, each carrying an instance (a blocky puff, a flake, a streak).
Nothing is simulated or cached, so every frame of a render is the same every time, on every computer. Each point's
"life" (0 when it appears, 1 when it fades) drives its size and colour. Effect objects are named fx_*: the visual
check and the camera treat them like light, never as solids.
"""

import math

import bpy

from common import rgb

FX = "fx_"


def _socket(ng, name, in_out, kind):
    return ng.interface.new_socket(name, in_out=in_out, socket_type=kind)


def _math(nt, op, a=None, b=None, value_b=None):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    if a is not None:
        nt.links.new(a, n.inputs[0])
    if b is not None:
        nt.links.new(b, n.inputs[1])
    elif value_b is not None:
        n.inputs[1].default_value = value_b
    return n.outputs[0]


def _rand(nt, lo, hi, seed):
    n = nt.nodes.new("FunctionNodeRandomValue")
    n.data_type = "FLOAT"
    n.inputs["Min"].default_value = lo
    n.inputs["Max"].default_value = hi
    n.inputs["Seed"].default_value = seed
    return n.outputs["Value"]


def _material(name, colors, emit, alphas):
    """Colour and see-through by life: colors [(life, hex)], alphas (start, end)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    attr = nt.nodes.new("ShaderNodeAttribute")
    attr.attribute_type = "INSTANCER"
    attr.attribute_name = "life"
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = colors[0][0], rgb(colors[0][1])
    els[1].position, els[1].color = colors[-1][0], rgb(colors[-1][1])
    for pos, c in colors[1:-1]:
        e = els.new(pos)
        e.color = rgb(c)
    nt.links.new(attr.outputs["Fac"], ramp.inputs["Fac"])
    if emit > 0:
        sh = nt.nodes.new("ShaderNodeEmission")
        sh.inputs["Strength"].default_value = emit
        nt.links.new(ramp.outputs["Color"], sh.inputs["Color"])
    else:
        sh = nt.nodes.new("ShaderNodeBsdfDiffuse")
        nt.links.new(ramp.outputs["Color"], sh.inputs["Color"])
    # alpha: from start to end over the life (with a quick fade-in so nothing pops)
    a_ramp = nt.nodes.new("ShaderNodeMapRange")
    nt.links.new(attr.outputs["Fac"], a_ramp.inputs["Value"])
    a_ramp.inputs["To Min"].default_value, a_ramp.inputs["To Max"].default_value = alphas
    fade_in = nt.nodes.new("ShaderNodeMapRange")
    nt.links.new(attr.outputs["Fac"], fade_in.inputs["Value"])
    fade_in.inputs["From Max"].default_value = 0.08
    alpha = nt.nodes.new("ShaderNodeMath")
    alpha.operation = "MULTIPLY"
    alpha.use_clamp = True
    nt.links.new(a_ramp.outputs["Result"], alpha.inputs[0])
    nt.links.new(fade_in.outputs["Result"], alpha.inputs[1])
    clear = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(alpha.outputs[0], mix.inputs["Fac"])
    nt.links.new(clear.outputs[0], mix.inputs[1])
    nt.links.new(sh.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    try:  # dithered see-through: no per-instance sorting, much faster than blended with thousands of particles
        m.surface_render_method = "DITHERED"
    except (AttributeError, TypeError):
        m.blend_method = "HASHED"
    m.use_backface_culling = False
    return m


def stream(name, col, *, at, area, height, count, speed, size, colors, emit=0.0, alphas=(1.0, 1.0),
           wobble=0.3, falling=False, shape="puff", seed=0, spread_up=0.0, stretch=1.0):
    """One looping stream of particles. at: world centre of the base; area: (x, y) half-extents of where they start
    (a box) ; height: how far they travel; speed: units per second; size: (at birth, at the end) radius;
    spread_up: the stream widens by this much (times x/y) as it rises (smoke billows); stretch: z scale (rain)."""
    ng = bpy.data.node_groups.new(f"{FX}{name}_nodes", "GeometryNodeTree")
    _socket(ng, "Geometry", "INPUT", "NodeSocketGeometry")
    _socket(ng, "Geometry", "OUTPUT", "NodeSocketGeometry")
    nt = ng
    gout = nt.nodes.new("NodeGroupOutput")
    pts = nt.nodes.new("GeometryNodePoints")
    pts.inputs["Count"].default_value = count
    time = nt.nodes.new("GeometryNodeInputSceneTime")
    secs = time.outputs["Seconds"]
    # life: each point has its own phase and loops through 0..1 at speed/height per second
    phase = _rand(nt, 0.0, 1.0, seed * 7 + 1)
    pace = _rand(nt, 0.75, 1.25, seed * 7 + 2)
    rate = _math(nt, "MULTIPLY", secs, value_b=speed / max(height, 0.01))
    rate = _math(nt, "MULTIPLY", rate, pace)
    life = _math(nt, "FRACT", _math(nt, "ADD", phase, rate))
    # where it starts, how far it got, and a little wander
    x0 = _rand(nt, -area[0], area[0], seed * 7 + 3)
    y0 = _rand(nt, -area[1], area[1], seed * 7 + 4)
    widen = _math(nt, "ADD", _math(nt, "MULTIPLY", life, value_b=spread_up), value_b=1.0)
    wander_p = _rand(nt, 0.0, 6.283, seed * 7 + 5)
    swing = _math(nt, "SINE", _math(nt, "ADD", _math(nt, "MULTIPLY", secs, value_b=1.3), wander_p))
    x = _math(nt, "ADD", _math(nt, "MULTIPLY", x0, widen), _math(nt, "MULTIPLY", swing, value_b=wobble))
    swing2 = _math(nt, "COSINE", _math(nt, "ADD", _math(nt, "MULTIPLY", secs, value_b=0.9), wander_p))
    y = _math(nt, "ADD", _math(nt, "MULTIPLY", y0, widen), _math(nt, "MULTIPLY", swing2, value_b=wobble))
    climb = _math(nt, "MULTIPLY", life, value_b=height)
    z = _math(nt, "SUBTRACT", None, climb) if falling else climb
    if falling:
        nt.nodes[-1].inputs[0].default_value = height
    pos = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(x, pos.inputs["X"])
    nt.links.new(y, pos.inputs["Y"])
    nt.links.new(z, pos.inputs["Z"])
    nt.links.new(pos.outputs[0], pts.inputs["Position"])
    store = nt.nodes.new("GeometryNodeStoreNamedAttribute")
    store.data_type = "FLOAT"
    store.domain = "POINT"
    store.inputs["Name"].default_value = "life"
    nt.links.new(pts.outputs["Points"], store.inputs["Geometry"])
    nt.links.new(life, store.inputs["Value"])
    # the instance: a blocky puff, a flat flake or a thin streak
    if shape == "flake":
        inst = nt.nodes.new("GeometryNodeMeshCube")
        inst.inputs["Size"].default_value = (1.0, 1.0, 0.25)
    elif shape == "streak":
        inst = nt.nodes.new("GeometryNodeMeshCube")
        inst.inputs["Size"].default_value = (0.25, 0.25, 1.0)
    else:
        inst = nt.nodes.new("GeometryNodeMeshIcoSphere")
        inst.inputs["Radius"].default_value = 1.0
        inst.inputs["Subdivisions"].default_value = 1
    setm = nt.nodes.new("GeometryNodeSetMaterial")
    nt.links.new(inst.outputs["Mesh"], setm.inputs["Geometry"])
    iop = nt.nodes.new("GeometryNodeInstanceOnPoints")
    nt.links.new(store.outputs["Geometry"], iop.inputs["Points"])
    nt.links.new(setm.outputs["Geometry"], iop.inputs["Instance"])
    s = _math(nt, "ADD", _math(nt, "MULTIPLY", life, value_b=size[1] - size[0]), value_b=size[0])
    s = _math(nt, "MULTIPLY", s, _rand(nt, 0.7, 1.3, seed * 7 + 6))
    sc = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(s, sc.inputs["X"])
    nt.links.new(s, sc.inputs["Y"])
    nt.links.new(_math(nt, "MULTIPLY", s, value_b=stretch), sc.inputs["Z"])
    nt.links.new(sc.outputs[0], iop.inputs["Scale"])
    rot = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(_rand(nt, 0.0, 6.283, seed * 7 + 7), rot.inputs["Z"])
    if shape == "flake":
        nt.links.new(_math(nt, "MULTIPLY", swing, value_b=0.8), rot.inputs["X"])
    nt.links.new(rot.outputs[0], iop.inputs["Rotation"])
    nt.links.new(iop.outputs["Instances"], gout.inputs["Geometry"])
    m = _material(f"{FX}{name}_mat", colors, emit, alphas)
    setm.inputs["Material"].default_value = m
    me = bpy.data.meshes.new(f"{FX}{name}")
    ob = bpy.data.objects.new(f"{FX}{name}", me)
    col.objects.link(ob)
    mod = ob.modifiers.new("fx", "NODES")
    mod.node_group = ng
    ob.location = at
    return ob


def flicker_light(name, col, at, energy, color, seed=0, frames=2000, size=1.0, shadow=True):
    """A warm point light that breathes and flickers like a fire (keyed per frame, a few frames apart)."""
    ld = bpy.data.lights.new(f"{FX}{name}_light", "POINT")
    ld.color = rgb(color)[:3]
    ld.shadow_soft_size = size
    ld.use_shadow = shadow
    try:
        ld.use_custom_distance, ld.cutoff_distance = True, 60.0
    except AttributeError:
        pass
    ob = bpy.data.objects.new(f"{FX}{name}_light", ld)
    ob.location = at
    col.objects.link(ob)
    for f in range(1, frames + 1, 3):
        k = 0.78 + 0.14 * math.sin(f * 0.37 + seed) + 0.08 * math.sin(f * 1.13 + seed * 2.1)
        ld.energy = energy * k
        ld.keyframe_insert("energy", frame=f)
    return ob


# ----------------------------------------------------------------------------- the effects the plans name

def fire(name, col, at, width, depth, scale=1.0, seed=0, frames=2000, smoke=True, smoke_height=None, light=True):
    """A fire on something: blocky flames, sparks, a smoke column and its flickering glow.
    at: the middle of the burning top; width/depth: its size."""
    obs = []
    w, d = max(0.4, width / 2), max(0.4, depth / 2)
    big = max(w, d)
    n = int(min(260, 50 + big * 40))
    obs.append(stream(f"{name}_flames", col, at=at, area=(w * 0.8, d * 0.8), height=3.4 * scale + big * 0.6, count=n,
                      speed=3.6 * scale, size=(0.38 * scale, 0.04), emit=3.2, alphas=(1.0, 0.5), wobble=0.16,
                      colors=[(0.0, "#FFD060"), (0.3, "#FF9A1E"), (0.65, "#E8400C"), (1.0, "#6A1406")],
                      seed=seed, spread_up=-0.6))
    obs.append(stream(f"{name}_embers", col, at=at, area=(w, d), height=9.0 * scale, count=int(n * 0.25), speed=3.0,
                      size=(0.07, 0.03), emit=6.0, colors=[(0.0, "#FFC860"), (1.0, "#FF4A10")], alphas=(1.0, 0.0),
                      wobble=0.9, seed=seed + 11, spread_up=1.5))
    if smoke:
        top = (at[0], at[1], at[2] + 2.2 * scale + big * 0.4)
        obs.append(stream(f"{name}_smoke", col, at=top, area=(w * 0.6, d * 0.6), height=smoke_height or 16.0 * scale, count=int(40 + big * 18),
                          speed=1.6, size=(0.7 * scale, 2.6 * scale), emit=0.0, alphas=(0.75, 0.0), wobble=0.6,
                          colors=[(0.0, "#3A3430"), (1.0, "#8A8A8C")], seed=seed + 23, spread_up=1.2))
    if light:
        obs.append(flicker_light(name, col, (at[0], at[1], at[2] + 1.2 * scale), 900 * scale * max(1.0, big), "#FF8A3A",
                                 seed=seed, frames=frames, size=big))
    return obs


def weather(name, col, kind, at, area, seed=0):
    """Falling snow, rain or ash over an area (at: the middle of the ground; area: half-extents)."""
    if kind == "snow":
        return [stream(f"{name}_snow", col, at=at, area=area, height=24.0, count=int(min(2600, area[0] * area[1] * 2.0)),
                       speed=2.2, size=(0.07, 0.07), emit=0.6, colors=[(0.0, "#FFFFFF"), (1.0, "#F2F6FF")],
                       alphas=(0.95, 0.95), wobble=0.9, falling=True, shape="flake", seed=seed)]
    if kind == "rain":
        return [stream(f"{name}_rain", col, at=at, area=area, height=24.0, count=int(min(2400, area[0] * area[1] * 1.8)),
                       speed=22.0, size=(0.035, 0.035), emit=0.3, colors=[(0.0, "#C8D6E8"), (1.0, "#C8D6E8")],
                       alphas=(0.55, 0.55), wobble=0.05, falling=True, shape="streak", stretch=18.0, seed=seed)]
    if kind == "ash":
        return [stream(f"{name}_ash", col, at=at, area=area, height=20.0, count=int(min(2500, area[0] * area[1] * 1.6)),
                       speed=1.1, size=(0.08, 0.06), emit=0.0, colors=[(0.0, "#5A5652"), (1.0, "#9A9590")],
                       alphas=(0.9, 0.7), wobble=1.2, falling=True, shape="flake", seed=seed)]
    if kind == "embers":
        return [stream(f"{name}_embers", col, at=at, area=area, height=14.0, count=int(min(600, area[0] * area[1] * 0.5)),
                       speed=2.0, size=(0.07, 0.03), emit=6.0, colors=[(0.0, "#FFC860"), (1.0, "#FF4A10")],
                       alphas=(1.0, 0.0), wobble=1.4, seed=seed)]
    if kind == "smoke":
        return [stream(f"{name}_smoke", col, at=at, area=area, height=18.0, count=int(min(220, area[0] * area[1] * 0.12)),
                       speed=1.2, size=(1.2, 3.2), emit=0.0, alphas=(0.5, 0.0), wobble=0.8,
                       colors=[(0.0, "#4A4642"), (1.0, "#9A9A9C")], seed=seed, spread_up=0.6)]
    return []
