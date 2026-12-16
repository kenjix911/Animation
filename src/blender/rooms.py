"""Rooms made real (owner, 2026-12-03: after the streets and open places, the rooms; indoor places were still the
old blocky shell). The same room as before, in the builder's units (the stage at the origin, the camera from +y, the
room open toward it), with the same names (ground_room, wall_*, ceiling_*: the visual check and the cameras know
them), built the way a real room is:
- a photographed floor that fits the plan and the era: worn floorboards, a herringbone parquet in grand rooms, stone
  flags, tiles in modern kitchens and bathrooms
- photographed walls (plaster, brick, stone, wood panelling below a dado rail), a skirting board, a cornice
- a plastered ceiling, with timber beams in an old house
- real windows in the back and side walls (frames, glazing bars, sills), daylight through them and a bright sky
  beyond; none in a cellar, a vault, a cell or a lift
Everything else in the room (furniture, lamps) comes from the plan, through the kit (furniture.py makes it real)."""

import math
import re

import bpy
from mathutils import Matrix, Vector

import arch
from arch import M

OLD = ("ancient", "medieval", "early-modern", "industrial")
BEAMED = ("ancient", "medieval", "early-modern")  # timber ceilings; a Victorian room has a plastered one
WINDOWLESS = re.compile(r"(cellar|basement|vault|dungeon|cell\b|prison|elevator|lift\b|bunker|tomb|crypt|cave|mine\b|closet|sewer)", re.I)
HEAD_ROOM = 9.4  # kit.HEAD_ROOM: nothing hangs lower over the stage
COVE = [(0.0, 0.0), (0.02, 0.0), (0.04, 0.05), (0.09, 0.11), (0.15, 0.15), (0.17, 0.2), (0.0, 0.2)]  # a plaster cornice
GRAND = re.compile(r"(palace|hall|ballroom|throne|court|library|museum|mansion|chamber|parliament|cathedral)", re.I)


def floor_kind(material, era, text):
    m = (material or "").lower()
    if m in ("stone", "cobblestone", "marble") or (not m and era in ("ancient", "medieval")):
        return "tiles" if m == "marble" else "flagstone"
    if m in ("tile", "tiles", "metal", "plastic") or (not m and re.search(r"(kitchen|bathroom|hospital|lab|station)", text, re.I) and era not in OLD):
        return "tiles"
    if m == "concrete":
        return "concrete"
    if m == "carpet":
        return "cloth"
    return "parquet" if GRAND.search(text) and era not in ("ancient", "medieval") else "floorboards"


def wall_kind(material, era):
    m = (material or "").lower()
    return {"stone": "stone", "brick": "brick", "wood": "wood", "concrete": "concrete", "marble": "ashlar", "metal": "concrete",
            "tile": "plaster", "wallpaper": "plaster"}.get(m, "stone" if not m and era in ("ancient", "medieval") else "plaster")


def ubox(name, col, c, s, material, rot=None):
    """arch.box in the builder's units."""
    return arch.box(name, col, tuple(v / M for v in c), tuple(v / M for v in s), material, rot)


def _place(objs, rot_z, at):
    """Turn parts built along x (face toward +y) and set them at `at` (units)."""
    for ob in objs:
        ob.matrix_world = Matrix.Translation(Vector(at)) @ Matrix.Rotation(rot_z, 4, "Z") @ ob.matrix_world
    return objs


DADO = [(0.0, 0.0), (0.03, 0.0), (0.04, 0.02), (0.04, 0.05), (0.02, 0.07), (0.0, 0.07)]  # a chair rail


def _wainscot(col, name, a, b, wood, dz):
    """Wood panelling up to the chair rail along a wall run (metres, along x, the room side +y at y = 0): a board,
    raised panels in a row on it, the rail on top. One mesh."""
    import bmesh
    top = 0.93
    # 5 mm off the wall, 3 mm off the floor, its ends 6 mm in from the run's: in a corner its back, underside and
    # ends never lie on the skirting's, the rail's or the other wall's panelling
    board = arch.box(name, col, ((a + b) / 2, 0.011, (top + 0.003) / 2 + dz), (b - a - 0.012, 0.012, top - 0.003), wood)
    bm = bmesh.new()  # the panels: one mesh, none touching another (the inside test of a mesh needs clean boxes)
    n = max(1, int((b - a - 0.2) / 0.75))
    pitch = (b - a - 0.2) / n
    for k in range(n):
        x = a + 0.1 + pitch * (k + 0.5)
        arch._cube(bm, (x * M, 0.0245 * M, (0.6 + dz) * M), ((pitch - 0.16) * M, 0.015 * M, 0.62 * M))
    panels = arch._ob(f"{name}panels", bm, wood, col)
    rail = arch.profile_run(f"{name}rail", col, DADO, a, b, 0.0, top - 0.005 + dz, wood)
    return [board, panels, rail]


def _window(col, name, x0, x1, z0, z1, era, glass, frame):
    """A window in a wall along x whose room side faces +y at y = 0 (metres): a frame set into the reveal, glazing
    bars (small panes in old houses), the glass, a sill inside."""
    out = []
    t = 0.07
    # the sides reach a centimetre into the head and the sill rail, which are 4 mm deeper: parts meet by sinking into
    # each other, never face to face (exact contact read as shimmer far from the origin, 2026-12-04)
    for k, (cx, cz, sx, sz, dy) in enumerate((((x0 + x1) / 2, z0 + t / 2, x1 - x0, t, 0.104), ((x0 + x1) / 2, z1 - t / 2, x1 - x0, t, 0.104),
                                              (x0 + t / 2 + 0.001, (z0 + z1) / 2, t - 0.002, z1 - z0 - 2 * t + 0.02, 0.1),  # a millimetre in from
                                              (x1 - t / 2 - 0.001, (z0 + z1) / 2, t - 0.002, z1 - z0 - 2 * t + 0.02, 0.1))):  # the rails' ends
        out.append(arch.box(f"{name}_frame{k}", col, (cx, -0.12, cz), (sx, dy, sz), frame))
    cols, rows = (2, 3) if era in OLD else (2, 1)
    for i in range(1, cols):
        x = x0 + (x1 - x0) * i / cols
        out.append(arch.box(f"{name}_bar_v{i}", col, (x, -0.12, (z0 + z1) / 2), (0.035, 0.05, z1 - z0 - 2 * t + 0.02), frame))
    for j in range(1, rows):
        z = z0 + (z1 - z0) * j / rows
        out.append(arch.box(f"{name}_bar_h{j}", col, ((x0 + x1) / 2, -0.12, z), (x1 - x0 - 2 * t + 0.02, 0.04, 0.035), frame))  # thinner: crossings don't shimmer
    out.append(arch.box(f"{name}_glass", col, ((x0 + x1) / 2, -0.15, (z0 + z1) / 2), (x1 - x0 - 2 * t + 0.01, 0.012, z1 - z0 - 2 * t + 0.01), glass))  # 5 mm into the frame, never level with its parts
    out.append(arch.box(f"{name}_sill", col, ((x0 + x1) / 2, 0.06, z0 - 0.03), (x1 - x0 + 0.16, 0.16, 0.05), frame))
    return out


def sky_view(time):
    """What's seen through a window: pale at the horizon, deeper overhead, a soft band of far treetops along the
    bottom; glowing (it lights nothing: the window's own light does)."""
    top, low, strength = {"day": ("#8FB4DE", "#E4EEF6", 1.6), "dawn": ("#9AA8C8", "#F4D2B8", 1.2), "dusk": ("#5A6E9A", "#F0AE78", 1.0),
                          "night": ("#0C1430", "#1C2A4C", 0.4)}.get(time, ("#8FB4DE", "#E4EEF6", 1.6))
    m = bpy.data.materials.get(f"room_sky_{time}")
    if m is not None:
        return m
    m = bpy.data.materials.new(f"room_sky_{time}")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.3, 0.85
    ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = arch._rgb(low), arch._rgb(top)
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 9.0
    nz.inputs["Detail"].default_value = 6.0
    nt.links.new(tc.outputs["Generated"], nz.inputs["Vector"])
    ridge = arch._math(nt, "ADD", nz.outputs["Fac"], sep.outputs["Z"])  # the treeline: low down, wandering
    cut = arch._math(nt, "GREATER_THAN", ridge, 0.78)
    mx = nt.nodes.new("ShaderNodeMix")
    mx.data_type = "RGBA"
    nt.links.new(cut, mx.inputs["Factor"])
    mx.inputs["A"].default_value = arch._rgb("#4E6648" if time in ("day", "dawn") else "#2A3242" if time == "dusk" else "#05070E")
    nt.links.new(ramp.outputs["Color"], mx.inputs["B"])
    nt.links.new(mx.outputs["Result"], em.inputs["Color"])
    em.inputs["Strength"].default_value = strength
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return m


def _sky_card(col, name, x0, x1, z0, z1, time):
    """The view beyond a window: a glowing card outside the wall."""
    ob = arch.box(f"fx_{name}_sky", col, ((x0 + x1) / 2, -1.4, (z0 + z1) / 2), ((x1 - x0) * 2.2, 0.02, (z1 - z0) * 2.0), sky_view(time))
    ob.visible_shadow = False
    return ob


def _window_light(col, name, at, normal, w, h, time):
    energy = {"day": 260.0, "dawn": 140.0, "dusk": 110.0, "night": 0.0}.get(time, 260.0) * w * h
    if energy <= 0:
        return None
    ld = bpy.data.lights.new(f"{name}_daylight", "AREA")
    ld.shape, ld.size, ld.size_y = "RECTANGLE", w * M, h * M
    ld.energy = energy
    ld.color = (0.95, 0.97, 1.0) if time == "day" else (1.0, 0.85, 0.7)
    ld.specular_factor = 0.15  # its glare on a polished floor comes from the window's own view (ray traced), not a blown-out patch
    ob = bpy.data.objects.new(f"{name}_daylight", ld)
    col.objects.link(ob)
    ob.location = Vector(at)
    ob.rotation_euler = Vector(normal).to_track_quat("-Z", "Y").to_euler()
    return ob


def shell(L, col, W, B, H, front):
    """The room's floor, walls, ceiling and windows (units: W wide, B deep behind the stage, H high, open toward
    the camera `front` units in front of it). Returns its lights (daylight through the windows)."""
    sp = L.spec
    era = sp.get("era") or "industrial"
    text = f"{sp.get('name') or ''} {sp.get('id') or ''} {sp.get('description') or ''}"
    fl = sp.get("floor") if isinstance(sp.get("floor"), str) else (sp.get("floor") or {}).get("material")
    wl = sp.get("walls") if isinstance(sp.get("walls"), str) else (sp.get("walls") or {}).get("material")
    wcol = (sp.get("walls") or {}).get("color") if isinstance(sp.get("walls"), dict) else None
    time = sp.get("time") if sp.get("time") in ("day", "dawn", "dusk", "night") else ("night" if L.night else "day")
    fk = floor_kind(fl, era, text)
    fcol = (sp.get("floor") or {}).get("color") if isinstance(sp.get("floor"), dict) else None
    floor_m = arch.mat(fk, clean=True, color=fcol or {"floorboards": "#8A6A48", "parquet": "#A07A50", "flagstone": "#8E8A84", "tiles": "#E0DCD4",
                                     "concrete": "#B0ACA4", "cloth": "#7A3A3A"}[fk])
    wk = wall_kind(wl, era)
    panelled = wk == "wood" and era not in OLD  # an office or a study: wood panelling, not a barn's planks
    if panelled:
        wk = "plaster"
        wcol = wcol if wcol and wl != "wood" else "#D8C8A8"
    wall_m = arch.mat(wk, clean=True, color=wcol or {"plaster": "#D8CFC0", "stone": "#A8A094", "brick": "#8A4A3A", "wood": "#7A5A3A", "concrete": "#B8B4AC", "ashlar": "#D8CEB8"}[wk])
    panel_wood = arch.mat("finewood", "#5A3A24", clean=True)
    trim = arch.mat("finewood", "#4E3221", clean=True) if era in OLD or panelled else arch.mat("door", "#E8E2D6")
    frame = arch.mat("door", "#EDE8DE") if era not in ("ancient", "medieval") else arch.mat("wood", "#5E4630", clean=True)  # painted sashes
    glass = arch.mat("pane", "#C8D4DA")
    lights = []
    # the floor: named as ground (feet and things rest on it)
    ubox("ground_room", col, (0, (front - B) / 2, -0.25), (W + 1.4, B + front + 1.4, 0.5), floor_m)
    windows = not WINDOWLESS.search(text) and sp.get("windows") is not False
    # the back wall, its windows a quarter of the way in from each side (clear of what stands in the middle)
    sill, top = 1.05, min(2.75, H / M - 0.5)
    w_half = 0.62
    # out toward the corners (a fireplace or a dresser has the middle of the wall), a hand's width kept clear round them
    wx = max(W / 4, W / 2 - 4.2)
    # a small room has one window in its back wall (room for a bed or a wardrobe); so has a room with a door in it
    # (builder._doorways: the door goes near the middle, where the camera sees it)
    door_back = any(o.get("kind") == "door" and o.get("zone", "back-wall") == "back-wall" for o in sp.get("objects") or [])
    sides = (-1, 1) if W > 18 and not door_back else (1,)
    ops_back = [(sd * wx / M - w_half, sill, sd * wx / M + w_half, top, era in ("ancient", "medieval")) for sd in sides] if windows and W > 14 else []
    L.window_x = [(sd * wx - w_half * M - 0.4, sd * wx + w_half * M + 0.4) for sd in sides] if ops_back else []
    for x0, z0, x1, z1, _a in ops_back:  # nothing tall stands in front of a window (a low table or a sofa may)
        L.wall_marks.append(("back", x0 * M, x1 * M, z0 * M, z1 * M, True, "soft"))
    back = arch.wall("wall_back", col, (-W / 2 - 0.55) / M, (W / 2 + 0.55) / M, -0.06 / M, (H + 0.22) / M, 0.6 / M, ops_back, wall_m)
    parts = [back]
    for k, (x0, z0, x1, z1, _a) in enumerate(ops_back):
        parts += _window(col, f"wall_back_win{k}", x0, x1, z0, z1, era, glass, frame)
        parts.append(_sky_card(col, f"wall_back_win{k}", x0, x1, z0, z1, time))
        lt = _window_light(col, f"wall_back_win{k}", (((x0 + x1) / 2) * M, -B + 0.4, ((z0 + z1) / 2) * M), (0, 1, 0), x1 - x0, z1 - z0, time)
        if lt:
            lights.append(lt)
    _place(parts, 0.0, (0, -B, 0))
    # the side walls, a window each toward the front (clear of the wall furniture further back)
    for sd, nm in ((-1, "wall_left"), (1, "wall_right")):
        y0, y1 = -B - 0.3, front
        wy0, wy1 = 6.5 / M, (6.5 + 2 * w_half * M) / M  # the window's span along the room (metres)
        ops = []
        if windows and front > 10:
            a, b = (-wy1, -wy0) if sd < 0 else (wy0, wy1)
            ops = [(a, sill, b, top, era in ("ancient", "medieval"))]
        lo, hi = (-y1 / M, -y0 / M) if sd < 0 else (y0 / M, y1 / M)
        wall = arch.wall(nm, col, lo, hi, -0.04 / M, (H + 0.12) / M, 0.6 / M, ops, wall_m)
        parts = [wall]
        for k, (x0, z0, x1, z1, _a) in enumerate(ops):
            parts += _window(col, f"{nm}_win{k}", x0, x1, z0, z1, era, glass, frame)
            parts.append(_sky_card(col, f"{nm}_win{k}", x0, x1, z0, z1, time))
        rot = -math.pi / 2 if sd < 0 else math.pi / 2
        _place(parts, rot, (sd * W / 2, 0, 0))
        for k, (x0, z0, x1, z1, _a) in enumerate(ops):
            ymid = ((x0 + x1) / 2) * (-M if sd < 0 else M)
            lt = _window_light(col, f"{nm}_win{k}", (sd * (W / 2 - 0.4), ymid, ((z0 + z1) / 2) * M), (-sd, 0, 0), x1 - x0, z1 - z0, time)
            if lt:
                lights.append(lt)
    # skirting and cornice round the three walls; panelling below a dado rail in a wood-panelled or grand room
    # (the side runs sit 4 mm higher: where they cross the back ones in the corners, no two faces lie on each other)
    # and every run stops 0.01 short of the wall it meets (its end never lies on the other run's back)
    e = 0.01
    for nm, (a, b, rot, at, dz) in {"back": (-W / 2 + e, W / 2 - e, 0.0, (0, -B, 0), 0.0),
                                    "left": (-front, B - e, -math.pi / 2, (-W / 2, 0, 0), 0.004),
                                    "right": (-B + e, front, math.pi / 2, (W / 2, 0, 0), 0.004)}.items():
        # every run sinks 1 cm into the floor and the ceiling it meets: face to face with the floor's top, a skirting
        # shimmered in a place built far out (the overnight test, 2026-12-08: the check's rounding grows with distance)
        run = _wainscot(col, f"wall_{nm}_wainscot", a / M, b / M, panel_wood, dz - 0.01) if panelled else []
        run += [arch.profile_run(f"wall_{nm}_skirting", col, [(0.0, 0.0), (0.03, 0.0), (0.03, 0.17), (0.015, 0.21), (0.0, 0.21)], a / M, b / M, 0.0, dz - 0.01, trim),
               arch.profile_run(f"wall_{nm}_cornice", col, COVE, a / M, b / M, 0.0, H / M - 0.2 - dz + 0.01, arch.mat("trim", "#E8E2D6"))]
        _place(run, rot, at)
    # the ceiling: plaster, with timber beams in an old house
    ceiling = sp.get("ceiling", "flat")
    if ceiling != "none":
        ubox("ceiling_main", col, (0, (front - B) / 2, H + 0.25), (W + 1.4, B + front + 1.4, 0.5), arch.mat("plaster", "#EDE8DE", clean=True))
        deep = min(0.9, H - HEAD_ROOM - 0.2)  # nothing hangs into the head room over the stage
        if (era in BEAMED or ceiling in ("beams", "vaulted")) and deep >= 0.4:
            for i in range(int((B + front) // 6.5)):
                ubox(f"ceiling_beam{i}", col, (0, -B + 2.5 + i * 6.5, H - deep / 2), (W + 0.4, 0.75, deep), arch.mat("wood", "#4E3A26", clean=True))
    return lights
