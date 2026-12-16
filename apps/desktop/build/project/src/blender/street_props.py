"""The kit's everyday props made real (owner, 2026-12-03, after the places: the old blocky crates, barrels, carts and
lamps). Same footprints, seats and names as the kit's, so plans, placing and sitting work unchanged; real construction
and photographed materials instead of blocks: a crate of planks with gaps between them, a barrel of bowed staves with
iron hoops, a cart on spoked wheels, a market stall under a striped awning with goods on its counter, a stone well
with a roof and a bucket, an iron lamp of its era. Registered by register_kit() when the photo textures are installed.

Every maker takes the kit's arguments (p: kit.Parts, s: size, c: colour, m: material, rnd) and builds in metres
(arch's helpers), centred on the origin, standing on z = 0."""

import math

import bmesh
import bpy
from mathutils import Matrix, Vector

import arch
from arch import M, box, lathe, mat

OLD = ("ancient", "medieval", "early-modern", "industrial", "war-era")


def centre(ob):
    """Move an object's origin to the middle of its own shape (arch's helpers leave it at the scene's origin). The
    kit's finishing step grows every part a little round its origin, so touching parts overlap instead of sharing a
    face: round a far-off origin that growth would move a small part away (a slot floating over its pillar box)."""
    me = ob.data
    if not len(me.vertices):
        return ob
    lo = Vector((min(v.co.x for v in me.vertices), min(v.co.y for v in me.vertices), min(v.co.z for v in me.vertices)))
    hi = Vector((max(v.co.x for v in me.vertices), max(v.co.y for v in me.vertices), max(v.co.z for v in me.vertices)))
    c = (lo + hi) / 2
    me.transform(Matrix.Translation(-c))
    ob.location = ob.matrix_basis @ c
    return ob


def _add(p, objs):
    for ob in (objs if isinstance(objs, list) else [objs]):
        p.parts.append(centre(ob) if ob.type == "MESH" else ob)


def _tube(p, name, a, b, r0, r1, material, seg=8):
    bm = bmesh.new()
    arch._tube(bm, Vector(a), Vector(b), r0, r1, seg=seg)
    ob = centre(arch._ob(f"{p.name}_{name}", bm, material, p.col, smooth=True))
    p.parts.append(ob)
    return ob


def crate(p, s, c, m, rnd, **_):
    """A wooden crate: planks on every side with a finger's gap between them, corner battens, a brace."""
    S = 0.82 * s
    wood, frame = mat("wood", c or "#A47C50"), mat("wood", "#6E5236")
    n, gap = 4, 0.012 * s
    w = (S - gap * (n - 1)) / n
    for side, (ax, sgn) in enumerate(((0, -1), (0, 1), (1, -1), (1, 1))):
        for k in range(n):
            z = w / 2 + k * (w + gap)
            pos = [0.0, 0.0, z]
            pos[ax] = sgn * (S / 2 - 0.01 * s)
            size = [S - 0.04 * s, S - 0.04 * s, w]
            size[ax] = 0.02 * s
            _add(p, box(f"{p.name}_plank{side}{k}", p.col, tuple(pos), tuple(size), wood))
    wl = (S - 0.03 * s - gap * (n - 1)) / n  # the lid set in a little from every side
    for k in range(n):
        x = -S / 2 + 0.015 * s + wl / 2 + k * (wl + gap)
        _add(p, box(f"{p.name}_lid{k}", p.col, (x, 0, S + 0.01 * s), (wl, S - 0.03 * s, 0.02 * s), wood))  # resting on the sides
    for sx in (-1, 1):  # corner battens
        for sy in (-1, 1):
            # standing a centimetre proud of the planks (never flush with them)
            _add(p, box(f"{p.name}_batten{sx}{sy}", p.col, (sx * (S / 2 - 0.02 * s), sy * (S / 2 - 0.02 * s), S / 2), (0.06 * s, 0.06 * s, S - 0.02 * s), frame))
    _add(p, box(f"{p.name}_brace", p.col, (0, -S / 2 - 0.006 * s, S / 2), (S * 1.25, 0.012 * s, 0.07 * s), frame, rot=(0, math.atan2(S, S), 0)))
    return p.done((2.4 * s, 2.4 * s))


def barrel(p, s, c, m, rnd, **_):
    """A barrel of bowed oak staves, three iron hoops, a lid."""
    h, rm, re = 0.92 * s, 0.31 * s, 0.26 * s
    prof = [(0, 0)] + [(re + (rm - re) * math.sin(math.pi * k / 10), h * k / 10) for k in range(11)] + [(0, h)]
    _add(p, lathe(f"{p.name}_staves", p.col, prof, (0, 0, 0), mat("wood", c or "#7A5434"), seg=20))
    for k, t in enumerate((0.1, 0.5, 0.9)):
        r = re + (rm - re) * math.sin(math.pi * t) + 0.006 * s
        _add(p, lathe(f"{p.name}_hoop{k}", p.col, [(r - 0.004 * s, -0.025 * s), (r + 0.004 * s, -0.025 * s), (r + 0.004 * s, 0.025 * s), (r - 0.004 * s, 0.025 * s), (r - 0.004 * s, -0.025 * s)],
                      (0, 0, h * t), mat("iron", "#2A2A2C"), seg=20))
    return p.done((2.2 * s, 2.2 * s))


def sack(p, s, c, m, rnd, **_):
    """A full sack: a lumpy bag slumped on its base, its neck tied off."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
    off = Vector((rnd.uniform(0, 50), 0, 0))
    from mathutils import noise
    for v in bm.verts:
        n = v.co.normalized()
        bump = 1.0 + 0.08 * noise.noise(n * 2.5 + off)
        z = max(n.z, -0.75)  # sits flat
        v.co = Vector((n.x * 0.27, n.y * 0.22, (z + 0.75) * 0.3)) * s * bump * M
    _add(p, arch._ob(f"{p.name}_bag", bm, mat("fabric", c or "#B49A6E"), p.col, smooth=True))
    _add(p, lathe(f"{p.name}_neck", p.col, [(0, 0), (0.06 * s, 0), (0.035 * s, 0.08 * s), (0.07 * s, 0.14 * s), (0, 0.16 * s)], (0, 0, 0.5 * s), mat("fabric", c or "#B49A6E"), seg=10))
    return p.done((1.9 * s, 1.8 * s))


def _straw():
    m = bpy.data.materials.get("props_straw")
    if m:
        return m
    m = bpy.data.materials.new("props_straw")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.85
    tc = nt.nodes.new("ShaderNodeTexCoord")
    fibres = nt.nodes.new("ShaderNodeMapping")  # straw runs along the bale: fine across it, long along it
    fibres.inputs["Scale"].default_value = (0.8, 22.0, 22.0)
    nt.links.new(tc.outputs["Object"], fibres.inputs["Vector"])
    wave = nt.nodes.new("ShaderNodeTexNoise")
    wave.inputs["Scale"].default_value = 3.0
    wave.inputs["Detail"].default_value = 8.0
    wave.inputs["Roughness"].default_value = 0.7
    nt.links.new(fibres.outputs["Vector"], wave.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.2, arch._rgb("#8A6A2A")
    els[1].position, els[1].color = 0.8, arch._rgb("#E6C878")
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.5
    nt.links.new(wave.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def hay_bale(p, s, c, m, rnd, **_):
    """A small square bale of straw (its edges pressed round, the straw running along it), two strings round it."""
    L, W, H = 1.0 * s, 0.5 * s, 0.42 * s
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * L, v.co.y * W, v.co.z * H + H / 2)) * M
    bmesh.ops.bevel(bm, geom=bm.edges[:] + bm.verts[:], offset=0.05 * s * M, segments=3, affect="EDGES")
    _add(p, arch._ob(f"{p.name}_bale", bm, _straw(), p.col, smooth=True))
    for k, x in enumerate((-L / 4, L / 4)):
        _add(p, box(f"{p.name}_twine{k}", p.col, (x, 0, H / 2), (0.012 * s, W + 0.012 * s, H + 0.012 * s), mat("fabric", "#3A2E20")))
    return p.done((3.2 * s, 2.0 * s))


def _wheel(p, name, at, r, width, wood, iron, spokes=10):
    """A spoked wheel facing along y at `at` (metres): an iron-shod rim, a hub, spokes."""
    x, y, z = at
    rim = [(r - 0.05, -width / 2), (r, -width / 2), (r, width / 2), (r - 0.05, width / 2), (r - 0.05, -width / 2)]
    ob = lathe(f"{p.name}_{name}_rim", p.col, rim, (0, 0, 0), iron, seg=28)
    ob.rotation_euler = (math.pi / 2, 0, 0)
    ob.location = (x * M, y * M, z * M)
    _add(p, ob)
    hub = lathe(f"{p.name}_{name}_hub", p.col, [(0, -0.09), (0.08, -0.09), (0.09, 0.09), (0, 0.09)], (0, 0, 0), wood, seg=12)
    hub.rotation_euler = (math.pi / 2, 0, 0)
    hub.location = (x * M, y * M, z * M)
    _add(p, hub)
    for k in range(spokes):
        a = math.tau * k / spokes
        d = Vector((math.cos(a), 0.0, math.sin(a)))
        _tube(p, f"{name}_spoke{k}", Vector(at) + d * 0.07, Vector(at) + d * (r - 0.05), 0.022, 0.016, wood, seg=6)


def cart(p, s, c, m, rnd, **_):
    """A two-wheeled farm cart along x: a plank bed with sides, spoked wheels on an iron axle, two shafts forward."""
    wood, dark, iron = mat("wood", c or "#8A6A48"), mat("wood", "#5E4630"), mat("iron", "#2A2A2C")
    L, W, bed = 1.7 * s, 1.0 * s, 0.75 * s
    r = 0.55 * s
    _add(p, box(f"{p.name}_bed", p.col, (-0.1 * s, 0, bed), (L, W, 0.06 * s), wood))
    for sd in (-1, 1):  # the sides fixed outside the bed's edges, reaching a little below it
        _add(p, box(f"{p.name}_side{'l' if sd < 0 else 'r'}", p.col, (-0.1 * s, sd * (W / 2 + 0.02 * s), bed + 0.145 * s), (L + 0.04 * s, 0.04 * s, 0.39 * s), wood))
        _wheel(p, f"wheel{'l' if sd < 0 else 'r'}", (0.0, sd * (W / 2 + 0.12 * s), r), r, 0.07 * s, dark, iron)
        _tube(p, f"shaft{'l' if sd < 0 else 'r'}", (L / 2 - 0.2 * s, sd * 0.32 * s, bed - 0.05 * s), (L / 2 + 0.85 * s, sd * 0.28 * s, 0.45 * s), 0.04 * s, 0.03 * s, dark)
    _add(p, box(f"{p.name}_back", p.col, (-L / 2 - 0.14 * s, 0, bed + 0.145 * s), (0.04 * s, W + 0.06 * s, 0.39 * s), wood))
    _tube(p, "axle", (0, -(W / 2 + 0.16 * s), r), (0, W / 2 + 0.16 * s, r), 0.03 * s, 0.03 * s, iron)
    _add(p, box(f"{p.name}_prop", p.col, (-L / 2 + 0.1 * s, 0, (bed) / 2), (0.06 * s, 0.06 * s, bed), dark))  # the rest at the back
    return p.done((7.0 * s, 4.0 * s))


def _awning_mat(c):
    key = f"props_awning_{(c or '#8A2A2A').lstrip('#')}"
    m = bpy.data.materials.get(key)
    if m:
        return m
    m = bpy.data.materials.new(key)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.9
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    stripes = nt.nodes.new("ShaderNodeMath")
    stripes.operation = "PINGPONG"
    stripes.inputs[1].default_value = 0.25 * M
    nt.links.new(sep.outputs["X"], stripes.inputs[0])
    step = arch._math(nt, "GREATER_THAN", stripes.outputs[0], 0.125 * M)
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    nt.links.new(step, mix.inputs["Factor"])
    mix.inputs["A"].default_value = arch._rgb(c or "#8A2A2A")
    mix.inputs["B"].default_value = arch._rgb("#E8E0CC")
    nt.links.new(mix.outputs["Result"], b.inputs["Base Color"])
    return m


def market_stall(p, s, c, m, rnd, **_):
    """A market stall: a trestle counter with goods on it (apples, loaves, cloth), four posts, a striped canvas awning
    sloping to the front with a scalloped valance."""
    wood, dark = mat("wood", "#9A7448"), mat("wood", "#5E4630")
    W, D = 2.0 * s, 1.0 * s
    top = 0.9 * s
    _add(p, box(f"{p.name}_counter", p.col, (0, 0, top), (W, D, 0.05 * s), wood))
    # in front of the posts, from the stall's foot like the posts (the stall stands 0.05 into the ground): starting
    # 2.5 cm up left its underside lying on the sidewalk, read as two surfaces shimmering (2026-12-12)
    _add(p, box(f"{p.name}_front", p.col, (0, D / 2 + 0.005 * s, (top - 0.025 * s) / 2), (W + 0.02 * s, 0.03 * s, top - 0.025 * s), wood))
    for sx in (-1, 1):
        for sy in (-1, 1):
            h = (2.3 if sy < 0 else 2.0) * s  # the back posts taller: the awning slopes to the front
            _add(p, box(f"{p.name}_post{sx}{sy}", p.col, (sx * (W / 2 - 0.04 * s), sy * (D / 2 - 0.04 * s), h / 2), (0.07 * s, 0.07 * s, h), dark))
    tilt = math.atan2(0.3, D + 0.3)
    _add(p, box(f"{p.name}_awning", p.col, (0, 0.15 * s, 2.17 * s), (W + 0.2 * s, D + 0.5 * s, 0.02 * s), _awning_mat(c), rot=(tilt, 0, 0)))
    _add(p, box(f"{p.name}_valance", p.col, (0, D / 2 + 0.38 * s, 1.92 * s), (W + 0.2 * s, 0.015 * s, 0.22 * s), _awning_mat(c)))
    goods = [("apple", "#A82A22", 0.045), ("apple", "#C8A030", 0.045), ("loaf", "#B07A3E", 0.09)]
    for k in range(3):  # three trays of goods along the counter
        cx = (-W / 3 + k * W / 3)
        _add(p, box(f"{p.name}_tray{k}", p.col, (cx, 0, top + 0.04 * s), (W / 3.4, D * 0.7, 0.05 * s), wood))
        kind, col, r = goods[k % len(goods)]
        for j in range(9 if kind == "apple" else 4):
            gx = cx + ((j % 3) - 1) * (0.13 if kind == "apple" else 0.18) * s
            gy = ((j // 3) - 1) * 0.13 * s
            bm = bmesh.new()
            bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=6, radius=r * s * M)
            ob = arch._ob(f"{p.name}_{kind}{k}{j}", bm, mat("door", col), p.col, loc=(gx * M, gy * M, (top + 0.07 * s + r * s * (0.8 if kind == "apple" else 0.5)) * M), smooth=True)
            if kind == "loaf":
                ob.scale = (1.8, 1.0, 0.7)
            _add(p, ob)
    return p.done((5.8 * s, 3.4 * s))


def well(p, s, c, m, rnd, **_):
    """A village well: a ring of stone with a capping course, two posts, a winch roller under a little roof, a bucket on
    its rope."""
    stone, wood, dark = mat("stone", c or "#9A948A"), mat("wood", "#7A5A3A"), mat("wood", "#4E3A26")
    ro, ri, h = 0.72 * s, 0.52 * s, 0.82 * s
    _add(p, lathe(f"{p.name}_ring", p.col, [(ri, 0), (ro, 0), (ro, h), (ri, h), (ri, 0.05)], (0, 0, 0), stone, seg=24))
    _add(p, lathe(f"{p.name}_cap", p.col, [(ri - 0.03 * s, 0), (ro + 0.04 * s, 0), (ro + 0.04 * s, 0.08 * s), (ri - 0.03 * s, 0.08 * s), (ri - 0.03 * s, 0)], (0, 0, h), stone, seg=24))
    _add(p, lathe(f"{p.name}_water", p.col, [(0, 0), (ri, 0)], (0, 0, 0.15 * s), mat("glass", "#1E2A2C"), seg=20))
    for sd in (-1, 1):
        _add(p, box(f"{p.name}_post{'l' if sd < 0 else 'r'}", p.col, (sd * (ro - 0.1 * s), 0, (0.05 * s + 1.65 * s) / 2), (0.1 * s, 0.1 * s, 1.6 * s), dark))  # set in the ring's wall
    _tube(p, "roller", (-ro + 0.02 * s, 0, 1.55 * s), (ro - 0.02 * s, 0, 1.55 * s), 0.06 * s, 0.06 * s, wood)
    for sd in (-1, 1):  # the roof: two boards meeting at a ridge
        _add(p, box(f"{p.name}_roof{'f' if sd < 0 else 'b'}", p.col, (0, sd * 0.32 * s, 2.0 * s), (ro * 2 + 0.3 * s, 0.75 * s, 0.03 * s), mat("roof", "#7A4A32"), rot=(sd * math.radians(-35), 0, 0)))
    _tube(p, "rope", (0.1 * s, 0, 1.5 * s), (0.1 * s, 0, 1.05 * s), 0.008 * s, 0.008 * s, mat("fabric", "#8A7A5A"))
    _add(p, lathe(f"{p.name}_bucket", p.col, [(0, 0), (0.1 * s, 0), (0.12 * s, 0.2 * s), (0.11 * s, 0.2 * s), (0.09 * s, 0.015 * s), (0, 0.015 * s)], (0.1 * s, 0, 0.85 * s), wood, seg=12))
    return p.done((3.8 * s, 3.8 * s))


def bench(p, s, c, m, rnd, back=False, **_):
    """A park bench: wooden slats on cast-iron ends, a slatted back (the kit's seat height, so sitting works)."""
    wood, iron = mat("wood", c or "#8A6A48"), mat("iron", "#1E1E20")
    W, seat = 2.1 * s, 2.0 * s / M  # metres; the seat's top where the kit's is
    for k in range(4):
        _add(p, box(f"{p.name}_slat{k}", p.col, (0, -0.2 * s + k * 0.11 * s, seat - 0.02 * s), (W, 0.09 * s, 0.035 * s), wood))
    for k in range(3):
        _add(p, box(f"{p.name}_back{k}", p.col, (0, -0.3 * s - k * 0.02 * s, seat + 0.18 * s + k * 0.14 * s), (W, 0.035 * s, 0.1 * s), wood, rot=(math.radians(-12), 0, 0)))
    for sd in (-1, 1):  # the iron ends: a leg front and back, the arm, the back support
        x = sd * (W / 2 - 0.15 * s)
        _tube(p, f"legf{sd}", (x, 0.18 * s, 0), (x, 0.12 * s, seat - 0.04 * s), 0.025 * s, 0.022 * s, iron)
        _tube(p, f"legb{sd}", (x, -0.25 * s, 0), (x, -0.22 * s, seat - 0.04 * s), 0.025 * s, 0.022 * s, iron)
        _tube(p, f"support{sd}", (x, -0.22 * s, seat - 0.04 * s), (x, -0.36 * s, seat + 0.5 * s), 0.022 * s, 0.018 * s, iron)
        _tube(p, f"arm{sd}", (x, 0.16 * s, seat + 0.2 * s), (x, -0.28 * s, seat + 0.22 * s), 0.02 * s, 0.02 * s, iron)
    return p.done((6.2 * s, 1.9 * s), seat=(0, 0.87 * s, 2.0 * s))


def lamp_post(p, s, c, m, rnd, night=True, era=None, **_):
    """A street lamp of its era: a fluted iron post with a glazed lantern (gas lamps, before about 1950), a slim steel
    post with a head (after); lit at night."""
    iron = mat("iron", "#18181A")
    old = era in OLD or era is None
    if old:
        _add(p, lathe(f"{p.name}_post", p.col, [(0, 0), (0.16 * s, 0), (0.14 * s, 0.12 * s), (0.09 * s, 0.4 * s), (0.06 * s, 3.3 * s), (0.09 * s, 3.4 * s), (0, 3.45 * s)], (0, 0, 0), iron))
        _add(p, lathe(f"{p.name}_lantern", p.col, [(0, 0), (0.12 * s, 0), (0.24 * s, 0.42 * s), (0.16 * s, 0.6 * s), (0, 0.66 * s)], (0, 0, 3.45 * s),
                      mat("glow", "#FFD9A0") if night else mat("glass", "#B8B4A8")))
        top = 3.75 * s
    else:
        _add(p, lathe(f"{p.name}_post", p.col, [(0, 0), (0.1 * s, 0), (0.07 * s, 0.3 * s), (0.05 * s, 6.2 * s), (0, 6.25 * s)], (0, 0, 0), mat("iron", "#5A5E62")))
        _add(p, box(f"{p.name}_head", p.col, (0, 0, 6.15 * s), (0.25 * s, 0.7 * s, 0.12 * s), mat("glow", "#FFF1D6") if night else mat("iron", "#5A5E62")))
        top = 6.0 * s
    if night:
        p.light((0, 0, top * M), 900.0 * s * s, "#FFD590", 0.3)
    return p.done((1.2 * s, 1.2 * s))


def sign(p, s, c, m, rnd, label=None, era=None, **_):
    """A hanging sign: an iron bracket on a post, a painted board on two rings, its words on both faces."""
    from kit import label_text
    wood, iron = mat("wood", "#4E3A26"), mat("iron", "#1E1E20")
    _add(p, box(f"{p.name}_post", p.col, (0, 0, 1.4 * s), (0.12 * s, 0.12 * s, 2.8 * s), wood))
    _tube(p, "bracket", (0, 0, 2.6 * s), (0.95 * s, 0, 2.6 * s), 0.02 * s, 0.02 * s, iron)
    _tube(p, "brace", (0, 0, 2.2 * s), (0.5 * s, 0, 2.6 * s), 0.015 * s, 0.015 * s, iron)
    board = c or "#2A3A2E"
    _add(p, box(f"{p.name}_board", p.col, (0.55 * s, 0, 2.15 * s), (0.75 * s, 0.05 * s, 0.5 * s), mat("door", board)))
    for k, x in enumerate((0.3 * s, 0.8 * s)):
        _tube(p, f"ring{k}", (x, 0, 2.4 * s), (x, 0, 2.6 * s), 0.008 * s, 0.008 * s, iron)
    if label:
        label_text(p, label, (0.55 * s * M, 0.03 * s * M, 2.15 * s * M), 0.65 * s * M, 0.35 * s * M, "#E8D8A8", 0.01 * M)
    return p.done((3.4 * s, 0.6 * s))


def bin_(p, s, c, m, rnd, **_):
    """A street litter bin: a slatted steel drum with a domed lid on a short post."""
    met = mat("door", c or "#2E4A36")
    _add(p, lathe(f"{p.name}_drum", p.col, [(0, 0.15 * s), (0.24 * s, 0.15 * s), (0.25 * s, 0.85 * s), (0.27 * s, 0.88 * s), (0.18 * s, 0.97 * s), (0, 0.99 * s)], (0, 0, 0), met, seg=20))
    _add(p, lathe(f"{p.name}_post", p.col, [(0, 0), (0.06 * s, 0), (0.05 * s, 0.16 * s), (0, 0.16 * s)], (0, 0, 0), mat("iron", "#1E1E20"), seg=10))
    return p.done((1.8 * s, 1.8 * s))


def mailbox(p, s, c, m, rnd, **_):
    """A pillar box: a red cast-iron column, a rounded cap, the posting slot."""
    red = mat("door", c or "#A8201C")
    _add(p, lathe(f"{p.name}_body", p.col, [(0, 0), (0.25 * s, 0), (0.24 * s, 0.08 * s), (0.22 * s, 1.25 * s), (0.25 * s, 1.3 * s), (0.2 * s, 1.42 * s), (0, 1.48 * s)], (0, 0, 0), red, seg=22))
    _add(p, box(f"{p.name}_slot", p.col, (0, 0.215 * s, 1.12 * s), (0.22 * s, 0.03 * s, 0.035 * s), mat("iron", "#111114")))
    return p.done((1.2 * s, 1.8 * s))


def fire_hydrant(p, s, c, m, rnd, **_):
    """A fire hydrant: a painted cast-iron body, its bonnet and two outlet caps."""
    red = mat("door", c or "#C03A2A")
    _add(p, lathe(f"{p.name}_body", p.col, [(0, 0), (0.16 * s, 0), (0.16 * s, 0.06 * s), (0.12 * s, 0.1 * s), (0.11 * s, 0.6 * s), (0.14 * s, 0.63 * s), (0.1 * s, 0.75 * s), (0.03 * s, 0.8 * s), (0, 0.8 * s)], (0, 0, 0), red, seg=18))
    for sd in (-1, 1):
        _tube(p, f"outlet{sd}", (0, 0, 0.45 * s), (sd * 0.2 * s, 0, 0.45 * s), 0.05 * s, 0.05 * s, red)
    return p.done((1.4 * s, 1.0 * s))


def bus_stop(p, s, c, m, rnd, **_):
    """A bus shelter: a steel frame, glass back and sides, a flat roof, a bench (the kit's seat), the stop's sign."""
    steel, glass = mat("iron", "#5A6470"), mat("glass", "#A8B8C0")
    W, D, H = 2.4 * s, 0.9 * s, 2.3 * s
    for sx in (-1, 1):
        for sy in (-1, 1):
            _add(p, box(f"{p.name}_post{sx}{sy}", p.col, (sx * (W / 2 - 0.03 * s), sy * (D / 2 - 0.03 * s), H / 2), (0.06 * s, 0.06 * s, H), steel))
    _add(p, box(f"{p.name}_roof", p.col, (0, 0.05 * s, H + 0.04 * s), (W + 0.2 * s, D + 0.3 * s, 0.08 * s), steel))
    _add(p, box(f"{p.name}_back", p.col, (0, -D / 2 + 0.03 * s, H / 2 + 0.15 * s), (W - 0.1 * s, 0.015 * s, H - 0.5 * s), glass))
    for sx in (-1, 1):
        _add(p, box(f"{p.name}_glass{sx}", p.col, (sx * (W / 2 - 0.03 * s), 0, H / 2 + 0.15 * s), (0.015 * s, D - 0.1 * s, H - 0.5 * s), glass))
    seat = 1.95 * s / M
    _add(p, box(f"{p.name}_seat", p.col, (0, -D / 2 + 0.22 * s, seat - 0.02 * s), (W * 0.8, 0.3 * s, 0.04 * s), steel))
    for sx in (-1, 1):
        _add(p, box(f"{p.name}_seatleg{sx}", p.col, (sx * W * 0.35, -D / 2 + 0.22 * s, (seat - 0.04 * s) / 2), (0.04 * s, 0.25 * s, seat - 0.04 * s), steel))
    _add(p, box(f"{p.name}_signpost", p.col, (W / 2 + 0.35 * s, D / 2, 1.3 * s), (0.06 * s, 0.06 * s, 2.6 * s), steel))
    disc = lathe(f"{p.name}_sign", p.col, [(0, -0.01 * s), (0.2 * s, -0.01 * s), (0.2 * s, 0.01 * s), (0, 0.01 * s)], (0, 0, 0), mat("door", "#C8302A"), seg=20)
    disc.rotation_euler = (math.pi / 2, 0, 0)
    disc.location = ((W / 2 + 0.35 * s) * M, (D / 2 + 0.05 * s) * M, 2.5 * s * M)
    _add(p, disc)
    return p.done((6.6 * s, 2.6 * s), seat=(0, 0.3 * s, 1.95 * s))


MAKERS = {"crate": crate, "barrel": barrel, "sack": sack, "hay-bale": hay_bale, "cart": cart, "market-stall": market_stall,
          "well": well, "bench": bench, "lamp-post": lamp_post, "sign": sign, "bin": bin_, "mailbox": mailbox,
          "fire-hydrant": fire_hydrant, "bus-stop": bus_stop}
ERA_AWARE = {"lamp-post", "sign"}  # take the place's era


def register_kit():
    import kit
    kit.MAKERS.update(MAKERS)
    kit.REAL_PROPS = True
    kit.ERA_AWARE = getattr(kit, "ERA_AWARE", set()) | ERA_AWARE
