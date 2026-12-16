"""The bedroom set, in studs. Characters face +Y; the camera usually sits at +Y looking toward -Y.
+X is screen-left from that camera. Back wall at -Y, no front wall, no ceiling.

Detail pass (owner, 2026-11-29: "the best quality, fantastic graphics, nothing glitching"): procedural
wood, wallpaper and fabric; wainscoting, skirting and a chair rail; a curtained window with moonlight;
a desk corner, a bookshelf, string lights, framed posters, a plant and toys. Every solid rests on or
mounts to something without passing into it: check.py fails the render if anything overlaps or two
surfaces lie on top of each other. The staging spots below are unchanged, so cameras and blocking work."""

import math

import bpy
import bmesh

from common import box, cone, collection, cylinder, fabric, glass, material, plastic, rgb, sphere, wallpaper, wood

COLLECTION = "set_bedroom"
ROOM = {"x": 11.0, "y_back": -9.9, "y_front": 9.6, "wall_h": 26.0}

BEDS = [  # the hero's bed (screen-left), the sibling's bed (screen-right)
    {"x": 4.6, "top": 1.5, "head_y": -8.8, "blanket": "#C8323A", "check": "#D9545B"},
    {"x": -4.6, "top": 1.5, "head_y": -8.8, "blanket": "#3A63C8", "check": "#5A7FDA"},
]
BED_W, BED_L = 3.2, 6.6
STAND = [(1.6, -1.2), (-2.2, -0.6), (4.2, 1.8)]
CONFRONT = {"kid": (1.2, -0.6), "monster": (-1.4, -4.6)}  # kid clear of the bed footboard
LURK = (0.0, -8.0)
INSERTS = {
    "phone": {"loc": (4.2, -4.6, 2.93), "rot": (0.0, 0.0, -0.25)},  # resting on top of the hero's blanket
    "light-up-sneakers": {"loc": (-0.5, 0.7, 0.0), "rot": (0.0, 0.0, 0.5)},  # fully on the rug's centre; render.py rests them on top
}

# Each video gets its own version of the room (owner, 2026-11-30: "build its own scenes and settings without using
# the same ones"): a palette chosen from the story id. Geometry and staging spots stay the same, so every check holds.
PALETTES = [
    {"paper": ("#E9DDB0", "#DED09C", "#F4ECCC"), "paper_side": ("#E2D5A6", "#D7C893", "#EEE5C3"), "panel": ("#F3EEDF", "#E3DCC7"),
     "blankets": (("#C8323A", "#D9545B"), ("#3A63C8", "#5A7FDA")), "rug": (("#3FA6A0", "#4BB5AE"), ("#F2D16B", "#E8C55A")),
     "curtain": ("#3E5C8E", "#4D6CA0"), "chair": "#3E5C8E", "cushion": ("#F4C430", "#F7D35E"), "chest": ("#4C86C8", "#F4C430")},
    {"paper": ("#CFE3E8", "#BCD6DD", "#E6F2F4"), "paper_side": ("#C4DCE2", "#B2CFD6", "#DDEEF1"), "panel": ("#FFFFFF", "#ECEFF1"),
     "blankets": (("#2F9E6B", "#4DB886"), ("#E8762B", "#F0965A")), "rug": (("#5A4E8C", "#6B5FA0"), ("#E9D8A6", "#DCC890")),
     "curtain": ("#E8762B", "#F0965A"), "chair": "#2F9E6B", "cushion": ("#E9D8A6", "#F2E6C2"), "chest": ("#E8433B", "#F2F2F2")},
    {"paper": ("#E8D3E0", "#DDC0D2", "#F5E7EF"), "paper_side": ("#E0C8D7", "#D4B4C8", "#EFDDE8"), "panel": ("#F7F1E8", "#E8E0D2"),
     "blankets": (("#7B4FC8", "#9670DA"), ("#2E9FC8", "#55B6DA")), "rug": (("#E8B33A", "#F0C65E"), ("#7B4FC8", "#9670DA")),
     "curtain": ("#7B4FC8", "#9670DA"), "chair": "#E8B33A", "cushion": ("#7B4FC8", "#9670DA"), "chest": ("#2E9FC8", "#E8B33A")},
    {"paper": ("#D9E4C8", "#C8D7B2", "#ECF2E2"), "paper_side": ("#D0DDBE", "#BFD0A6", "#E5EDD8"), "panel": ("#F2EFE6", "#E2DDD0"),
     "blankets": (("#C8323A", "#E8E8E8"), ("#2F5E9E", "#E8E8E8")), "rug": (("#8C5A3C", "#A06E4E"), ("#E8D3A6", "#DCC48E")),
     "curtain": ("#8C5A3C", "#A06E4E"), "chair": "#C8323A", "cushion": ("#2F5E9E", "#4A78B8"), "chest": ("#3E8C4A", "#E8D3A6")},
    {"paper": ("#2E3550", "#353D5C", "#4B5578"), "paper_side": ("#2A3049", "#313856", "#454F70"), "panel": ("#E6E2D8", "#D6D0C2"),
     "blankets": (("#E8433B", "#F07068"), ("#F4C430", "#F7D35E")), "rug": (("#3FA6A0", "#4BB5AE"), ("#E8433B", "#F07068")),
     "curtain": ("#F4C430", "#F7D35E"), "chair": "#3FA6A0", "cushion": ("#E8433B", "#F07068"), "chest": ("#F4C430", "#E8433B")},
    {"paper": ("#F2E2C8", "#E8D2B0", "#FAF0E0"), "paper_side": ("#ECDABE", "#E0C8A4", "#F6EAD6"), "panel": ("#FFFFFF", "#F0ECE4"),
     "blankets": (("#3A8FC8", "#5AA8DA"), ("#E8762B", "#F0965A")), "rug": (("#C8323A", "#D9545B"), ("#F2F2F2", "#E2E2E2")),
     "curtain": ("#3A8FC8", "#5AA8DA"), "chair": "#E8762B", "cushion": ("#3A8FC8", "#5AA8DA"), "chest": ("#C8323A", "#3A8FC8")},
]
P = dict(PALETTES[0])


def choose(seed_text: str):
    """Pick this video's palette from its id (the same story always gets the same room)."""
    import hashlib
    global P
    P = dict(PALETTES[int(hashlib.sha1(seed_text.encode()).hexdigest(), 16) % len(PALETTES)])
    BEDS[0]["blanket"], BEDS[0]["check"] = P["blankets"][0]
    BEDS[1]["blanket"], BEDS[1]["check"] = P["blankets"][1]
    return P


PANEL_T = 0.06  # wainscot boards in front of each wall
PANEL_H = 3.4  # below the window sill (3.525)
DOOR_Y = (0.1, 3.1)
SHELF_Y = (-3.3, -0.7)  # bookshelf on the screen-right wall


def _bed(col, b, i):
    x, top, hy = b["x"], b["top"], b["head_y"]
    yc = hy + BED_L / 2
    frame = wood("bed_wood", "#8A5631", "#5E3519", 0.5, "Y")
    dark = wood("bed_wood_dark", "#74431F", "#4A2810", 0.5, "X")
    box(f"bed{i}_frame", (BED_W + 0.3, BED_L, 0.8), (x, yc, 0.65), frame, col, 0.15)
    box(f"bed{i}_head", (BED_W + 0.4, 0.4, 3.2), (x, hy - 0.15, 1.6), dark, col, 0.15)
    box(f"bed{i}_cap", (BED_W + 0.7, 0.55, 0.22), (x, hy - 0.15, 3.25), dark, col, 0.08)
    for s in (-1, 1):  # corner posts with round knobs
        px = x + s * (BED_W / 2 + 0.28)
        cylinder(f"bed{i}_post{s:+d}", 0.17, 3.5, (px, hy - 0.15, 1.75), dark, col)
        sphere(f"bed{i}_knob{s:+d}", 0.24, (px, hy - 0.15, 3.62), dark, col)
    box(f"bed{i}_foot", (BED_W + 0.4, 0.35, 1.7), (x, hy + BED_L + 0.05, 0.85), dark, col, 0.12)
    box(f"bed{i}_mattress", (BED_W, BED_L - 0.2, 0.5), (x, yc, top - 0.25), fabric("mattress", "#F2EEE6", "#E4DED2", 6.0), col, 0.15)
    box(f"bed{i}_pillow", (2.1, 1.15, 0.4), (x, hy + 0.9, top + 0.2), fabric("pillow", "#FFFFFF", rough=0.95), col, 0.18)
    box(f"bed{i}_blanket", (BED_W + 0.22, 3.85, 1.5), (x, hy + 4.6, top + 0.62), _quilt(f"blanket{i}", b["blanket"], b["check"]), col, 0.25)


def _quilt(name, color, check):
    """Quilted blanket with the white sheet turned down over its top edge, all in one surface."""
    m = fabric(name, color, checker=check, stripe_scale=1.6)
    nt = m.node_tree
    nodes, links = nt.nodes, nt.links
    bsdf = nodes["Principled BSDF"]
    quilt_col = bsdf.inputs["Base Color"].links[0].from_socket
    tc = nodes.new("ShaderNodeTexCoord")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    links.new(tc.outputs["Object"], sep.inputs["Vector"])
    band = nodes.new("ShaderNodeMath")
    band.operation = "LESS_THAN"
    links.new(sep.outputs["Y"], band.inputs[0])
    band.inputs[1].default_value = -1.45  # the blanket runs -1.925..1.925 along Y: the head end gets the sheet
    mx = nodes.new("ShaderNodeMix")
    mx.data_type = "RGBA"
    links.new(band.outputs[0], mx.inputs[0])
    links.new(quilt_col, mx.inputs[6])
    mx.inputs[7].default_value = rgb("#F7F4EC")
    links.new(mx.outputs[2], bsdf.inputs["Base Color"])
    return m


def _curtain(name, y0, y1, x, z0, z1, mat, col, folds=5, amp=0.11):
    """A hanging curtain: a wavy sheet with real thickness."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    nu, nv = folds * 8, 6
    grid = []
    for j in range(nv + 1):
        z = z0 + (z1 - z0) * j / nv
        row = []
        for i in range(nu + 1):
            t = i / nu
            y = y0 + (y1 - y0) * t
            xx = x + amp * math.sin(t * folds * 2 * math.pi) * (0.7 + 0.3 * j / nv)
            row.append(bm.verts.new((xx, y, z)))
        grid.append(row)
    for j in range(nv):
        for i in range(nu):
            bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    sol = ob.modifiers.new("Solidify", "SOLIDIFY")
    sol.thickness, sol.offset = 0.05, 0.0
    me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = True
    col.objects.link(ob)
    return ob


def _walls(col, w, yb, yf, wh):
    paper = wallpaper("wallpaper", P["paper"][0], P["paper"][1], accent=P["paper"][2])
    paper_side = wallpaper("wallpaper_side", P["paper_side"][0], P["paper_side"][1], accent=P["paper_side"][2])
    box("wall_back", (2 * w + 0.6, 0.6, wh), (0, yb - 0.3, wh / 2), paper, col, 0)
    box("wall_left", (0.6, yf - yb, wh), (w + 0.3, (yf + yb) / 2, wh / 2), paper_side, col, 0)
    box("wall_right", (0.6, yf - yb, wh), (-w - 0.3, (yf + yb) / 2, wh / 2), paper_side, col, 0)
    # wainscoting: painted boards up to the chair rail (vertical grooves in the material)
    panel = wood("wainscot", P["panel"][0], P["panel"][1], 0.55, "Z", scale=0.4)
    box("wall_panel_back", (2 * w, PANEL_T, PANEL_H), (0, yb + PANEL_T / 2, PANEL_H / 2), panel, col, 0)
    ys = yb + PANEL_T  # side panels start where the back panel ends: no doubled corner
    box("wall_panel_left", (PANEL_T, yf - ys, PANEL_H), (w - PANEL_T / 2, (yf + ys) / 2, PANEL_H / 2), panel, col, 0)
    box("wall_panel_right", (PANEL_T, yf - ys, PANEL_H), (-w + PANEL_T / 2, (yf + ys) / 2, PANEL_H / 2), panel, col, 0)
    trim = plastic("trim", "#F7F2E4", 0.45)
    # (trim never shares the wall's surface with the panels: it sits 5 mm proud, inside the panel)
    box("wall_rail_back", (2 * w - 0.02, 0.16, 0.2), (0, yb + 0.085, PANEL_H), trim, col, 0.04)
    yr = yb + 0.17
    box("wall_rail_left", (0.16, yf - 0.01 - yr, 0.2), (w - 0.085, (yf - 0.01 + yr) / 2, PANEL_H), trim, col, 0.04)
    for k, (a, b) in enumerate(((yr, SHELF_Y[0] - 0.05), (SHELF_Y[1] + 0.05, DOOR_Y[0] - 0.25), (DOOR_Y[1] + 0.25, yf - 0.01))):
        box(f"wall_rail_right{k}", (0.16, b - a, 0.2), (-w + 0.085, (a + b) / 2, PANEL_H), trim, col, 0.04)
    # skirting in front of the panels; on the right wall it stops at the bookshelf and the door frame
    sk = PANEL_T + 0.06
    box("skirt_back", (2 * w - 0.13, 0.12, 0.5), (0, yb + sk, 0.25), trim, col, 0.04)
    y2 = yb + sk + 0.065
    box("skirt_left", (0.12, yf - y2, 0.5), (w - sk, (yf + y2) / 2, 0.25), trim, col, 0.04)
    for k, (a, b) in enumerate(((y2, SHELF_Y[0] - 0.05), (SHELF_Y[1] + 0.05, DOOR_Y[0] - 0.25), (DOOR_Y[1] + 0.25, yf))):
        box(f"skirt_right{k}", (0.12, b - a, 0.5), (-w + sk, (a + b) / 2, 0.25), trim, col, 0.04)


def _floor(col, w, yb, yf):
    tones = [("plank_a", "#B07A4B", "#8A5A33"), ("plank_b", "#A2703F", "#7E5230"), ("plank_c", "#B8835A", "#93633E")]
    for i in range(22):
        x = -w + 0.5 + i * 1.0
        # staggered joints: each row is two boards meeting at a different place
        cut = yb + 4.0 + (i * 3.7) % 9.0
        name, light, dark = tones[i % 3]
        m = wood(name, light, dark, 0.45, "Y", scale=0.7)
        box(f"plank{i}", (1.0, cut - yb, 0.3), (x, (cut + yb) / 2, -0.15), m, col, 0.04)
        far = yf + 30
        box(f"plank{i}b", (1.0, far - cut, 0.3), (x, (far + cut) / 2, -0.15), m, col, 0.04)
    box("floor_base", (2 * w + 1.2, yf - yb + 31, 0.3), (0, (yf + 30 + yb) / 2, -0.45), material("subfloor", "#1A120C", 1.0), col, 0)


def _window(col, w):
    trim = plastic("trim", "#F7F2E4", 0.45)
    sky = material("night_sky", "#1B2A5A", 1.0, emission="#22336B", strength=1.2)
    s = box("window_sky", (0.05, 4.4, 3.3), (w - 0.02, -2.5, 5.4), sky, col, 0)
    s.visible_shadow = False
    moon = material("moon", "#FFF3C4", 1.0, emission="#FFF3C4", strength=4.0)
    m = cylinder("moon", 0.45, 0.05, (w - 0.06, -3.6, 6.1), moon, col, rot=(0, math.pi / 2, 0))
    m.visible_shadow = False
    for i, (yy, zz) in enumerate([(-1.0, 6.4), (-1.9, 5.6), (-3.0, 4.6), (-0.8, 4.4), (-4.2, 6.7), (-1.4, 6.9)]):
        st = box(f"star{i}", (0.05, 0.08, 0.08), (w - 0.06, yy, zz), moon, col, 0)
        st.visible_shadow = False
    for name, sz, loc in (("win_top", (0.34, 4.8, 0.25), (w - 0.1, -2.5, 7.15)), ("win_bot", (0.6, 5.0, 0.25), (w - 0.25, -2.5, 3.65)),
                          ("win_l", (0.3, 0.25, 3.62), (w - 0.1, -0.2, 5.4)), ("win_r", (0.3, 0.25, 3.62), (w - 0.1, -4.8, 5.4)),
                          ("win_mid", (0.26, 0.15, 3.3), (w - 0.1, -2.5, 5.4)), ("win_cross", (0.22, 4.38, 0.13), (w - 0.1, -2.5, 5.4))):
        box(name, sz, loc, trim, col, 0.05)
    g = box("win_glass", (0.02, 4.36, 3.26), (w - 0.09, -2.5, 5.4), glass("window_glass"), col, 0)
    g.visible_shadow = False
    # curtains on a rod, clear of the sill and the desk
    cloth = fabric("curtain", P["curtain"][0], P["curtain"][1], 5.0, rough=0.9, sheen=0.7)
    _curtain("curtain_l", -6.3, -4.75, w - 0.8, 2.2, 7.72, cloth, col)
    _curtain("curtain_r", -0.25, 1.3, w - 0.8, 2.2, 7.72, cloth, col)
    brass = plastic("brass", "#D9B26A", 0.3)
    cylinder("curtain_rod", 0.07, 8.2, (w - 0.8, -2.5, 7.8), brass, col, rot=(math.pi / 2, 0, 0))
    for s, yy in ((-1, -6.6), (1, 1.6)):
        sphere(f"curtain_end{s:+d}", 0.14, (w - 0.8, yy + s * 0.1, 7.8), brass, col)
    for k, yy in enumerate((-5.9, 0.9)):
        box(f"curtain_bracket{k}", (0.8, 0.09, 0.09), (w - 0.4, yy, 7.8), brass, col, 0.02)


def _desk(col, w):
    top_m = wood("desk_wood", "#C49A6C", "#9C7246", 0.45, "Y")
    leg_m = wood("desk_leg", "#A87E52", "#82592F", 0.5, "Z")
    box("desk_top", (1.9, 3.6, 0.16), (w - 1.0, -2.5, 2.62), top_m, col, 0.05)
    for k, (lx, ly) in enumerate(((w - 1.8, -4.15), (w - 1.8, -0.85), (w - 0.32, -4.15), (w - 0.32, -0.85))):
        box(f"desk_leg{k}", (0.16, 0.16, 2.54), (lx, ly, 1.27), leg_m, col, 0.03)
    box("desk_drawer", (1.6, 1.2, 0.6), (w - 1.05, -1.5, 2.23), top_m, col, 0.05)
    sphere("desk_knob", 0.07, (w - 1.87, -1.5, 2.24), plastic("brass", "#D9B26A", 0.3), col)
    # laptop: base on the desk, screen tilted back, a softly glowing display
    alu = plastic("laptop_alu", "#C9CDD4", 0.3)
    box("laptop_base", (1.0, 1.3, 0.06), (w - 1.4, -2.9, 2.73), alu, col, 0.02)
    a = 0.25
    box("laptop_screen", (0.05, 1.3, 0.85), (w - 0.9 + 0.105, -2.9, 2.76 + 0.412), alu, col, 0.02, rot=(0, a, 0))
    disp = material("laptop_display", "#6FA8FF", 0.3, emission="#5D8FE8", strength=2.2)
    box("laptop_disp", (0.012, 1.14, 0.7), (w - 0.9 + 0.105 - 0.0271, -2.9, 2.76 + 0.412 + 0.0069), disp, col, 0, rot=(0, a, 0))
    # desk lamp
    lamp_m = plastic("desk_lamp", "#E8433B", 0.35)
    cylinder("desklamp_base", 0.24, 0.08, (w - 0.55, -1.0, 2.74), lamp_m, col)
    box("desklamp_arm", (0.08, 0.08, 0.95), (w - 0.62, -1.0, 3.2), lamp_m, col, 0.03, rot=(0, -0.25, 0))
    cone("desklamp_head", 0.3, 0.12, 0.34, (w - 0.85, -1.0, 3.62), lamp_m, col, rot=(0, -2.3, 0))
    # books and a pencil cup
    for k, (c, h) in enumerate((("#3BA3E8", 0.16), ("#F4C430", 0.13), ("#49C15A", 0.18))):
        z = 2.70 + sum(hh for _, hh in ((("#3BA3E8", 0.16), ("#F4C430", 0.13), ("#49C15A", 0.18))[:k])) + h / 2
        box(f"deskbook{k}", (0.85 - k * 0.08, 0.62 - k * 0.04, h), (w - 1.45, -4.0 + k * 0.02, z), plastic(f"book_{c}", c, 0.5), col, 0.02)
    cylinder("cup", 0.16, 0.42, (w - 0.45, -4.0, 2.91), plastic("cup", "#F4F1EA", 0.35), col)
    for k, (dx, dy, c) in enumerate(((0.04, 0.03, "#F4C430"), (-0.05, 0.0, "#E8433B"), (0.0, -0.06, "#3BA3E8"))):
        cylinder(f"cup_pencil{k}", 0.025, 0.7, (w - 0.45 + dx, -4.0 + dy, 3.15), plastic(f"pencil{k}", c, 0.4), col)
    # chair
    seat_m = plastic("chair", P["chair"], 0.4)
    box("chair_seat", (1.4, 1.4, 0.16), (w - 2.65, -2.5, 1.65), seat_m, col, 0.06)
    box("chair_back", (0.16, 1.3, 1.8), (w - 3.28, -2.5, 2.63), seat_m, col, 0.06)
    for k, (lx, ly) in enumerate(((w - 3.25, -3.1), (w - 3.25, -1.9), (w - 2.05, -3.1), (w - 2.05, -1.9))):
        box(f"chair_leg{k}", (0.12, 0.12, 1.57), (lx, ly, 0.785), plastic("chair_leg", "#2E3A4E", 0.35), col, 0.03)
    box("chair_cushion", (1.15, 1.15, 0.12), (w - 2.6, -2.5, 1.79), fabric("cushion", P["cushion"][0], P["cushion"][1], 3.0), col, 0.05)


def _bookshelf(col, w):
    m = wood("shelf_wood", "#9C6B40", "#74482A", 0.5, "Y")
    y0, y1 = SHELF_Y
    xc, depth = -w + PANEL_T + 0.505, 1.0
    box("bookshelf_back", (0.06, y1 - y0 - 0.24, 5.88), (-w + PANEL_T + 0.03, (y0 + y1) / 2, 3.0), m, col, 0)
    for s, yy in ((0, y0 + 0.06), (1, y1 - 0.06)):
        box(f"bookshelf_side{s}", (depth, 0.12, 6.0), (xc, yy, 3.0), m, col, 0.03)
    levels = (0.06, 1.55, 3.05, 4.55, 5.94)
    for k, z in enumerate(levels):
        box(f"bookshelf_board{k}", (depth, y1 - y0 - 0.24, 0.12), (xc, (y0 + y1) / 2, z), m, col, 0.02)
    colors = ["#E8433B", "#3BA3E8", "#F4C430", "#49C15A", "#9B59D0", "#F28C28", "#2E3A4E", "#F4F1EA", "#D9545B", "#5A7FDA"]
    for k, z in enumerate(levels[:-1]):
        y = y0 + 0.16
        j = 0
        while True:
            bw = 0.16 + ((j * 7 + k * 3) % 5) * 0.035
            bh = min(0.95 + ((j * 5 + k) % 4) * 0.12, levels[k + 1] - z - 0.2)  # always clear of the board above
            if y + bw > y1 - 0.16 - (0.6 if k == 1 else 0):
                break
            c = colors[(j + k * 3) % len(colors)]
            box(f"book_s{k}_{j}", (0.72, bw - 0.01, bh), (xc + 0.06, y + bw / 2, z + 0.06 + bh / 2), plastic(f"book_{c}", c, 0.5), col, 0.02)
            y += bw
            j += 1
    # a trophy on the second shelf, in the gap left for it
    gold = plastic("gold", "#E9C36A", 0.25)
    cylinder("trophy_base", 0.2, 0.15, (xc + 0.06, y1 - 0.5, 1.61 + 0.075), plastic("trophy_base", "#2E3A4E", 0.4), col)
    cone("trophy_cup", 0.12, 0.26, 0.4, (xc + 0.06, y1 - 0.5, 1.61 + 0.15 + 0.2), gold, col)


def _decor(col, w, yb):
    # shelf with toy blocks above the hero's bed, on brackets, flush to the wall
    sh = wood("shelf_wood", "#9C6B40", "#74482A", 0.5, "Y")
    box("shelf", (3.9, 0.86, 0.18), (4.6, yb + 0.43, 5.9), sh, col, 0.05)
    for k, bx in enumerate((3.2, 6.0)):
        box(f"shelf_bracket{k}", (0.12, 0.6, 0.45), (bx, yb + 0.3, 5.585), sh, col, 0.02)
    for i, (c, x, h) in enumerate([("#E8433B", 3.3, 0.6), ("#F4C430", 4.1, 0.5), ("#3BA3E8", 4.9, 0.72), ("#49C15A", 5.7, 0.55)]):
        box(f"toy{i}", (0.55, 0.55, h), (x, yb + 0.43, 5.99 + h / 2), plastic(f"toy{i}", c, 0.35), col, 0.08)
    # framed poster above the sibling's bed: an original rocket
    frame_m = wood("frame_wood", "#2E2A26", "#1C1916", 0.4, "X")
    box("poster", (2.5, 0.06, 3.0), (-4.6, yb + 0.03, 6.2), material("poster", "#22305E", 0.8), col, 0)
    for k, (sx, sz, lx, lz, d) in enumerate(((2.78, 0.15, 0, 1.575, 0.12), (2.78, 0.15, 0, -1.575, 0.12), (0.15, 3.28, 1.325, 0, 0.13), (0.15, 3.28, -1.325, 0, 0.13))):
        box(f"poster_frame{k}", (sx, d, sz), (-4.6 + lx, yb + 0.005 + 0.004 * (k // 2) + d / 2, 6.2 + lz), frame_m, col, 0.02)
    box("poster_rocket", (0.6, 0.06, 1.55), (-4.6, yb + 0.08, 6.35), plastic("rocket", "#F2F2F2", 0.4), col, 0.15)
    box("poster_win", (0.35, 0.06, 0.35), (-4.6, yb + 0.1, 6.75), plastic("rocket_win", "#3BA3E8", 0.3), col, 0.05)
    box("poster_fins", (1.1, 0.06, 0.38), (-4.6, yb + 0.075, 5.75), plastic("rocket_fin", "#E8433B", 0.4), col, 0.05)
    box("poster_fire", (0.32, 0.06, 0.45), (-4.6, yb + 0.08, 5.35), material("fire", "#F4C430", 0.5, emission="#F4C430", strength=1.5), col, 0.05)
    for k, (px, pz) in enumerate(((-5.6, 7.2), (-3.5, 7.0), (-5.4, 5.3), (-3.6, 5.6))):
        sphere(f"poster_star{k}", 0.07, (px, yb + 0.08, pz), material("poster_star", "#FFF3C4", 1.0, emission="#FFF3C4", strength=2), col)
    # framed planets poster on the screen-right wall, above the toy chest
    PY = -5.1
    box("planets", (0.06, 2.4, 2.8), (-w + 0.03, PY, 6.6), material("planets_bg", "#161B33", 0.8), col, 0)
    for k, (sy, sz, lyy, lzz, d) in enumerate(((0.15, 3.08, 1.275, 0, 0.13), (0.15, 3.08, -1.275, 0, 0.13), (2.68, 0.15, 0, 1.475, 0.12), (2.68, 0.15, 0, -1.475, 0.12))):
        box(f"planets_frame{k}", (d, sy, sz), (-w + 0.005 + 0.004 * (k // 2) + d / 2, PY + lyy, 6.6 + lzz), frame_m, col, 0.02)
    for k, (c, r, yy, zz) in enumerate((("#F28C28", 0.42, PY + 0.5, 7.3), ("#3BA3E8", 0.3, PY - 0.6, 6.6), ("#E8433B", 0.22, PY + 0.3, 5.9), ("#E9C36A", 0.36, PY - 0.4, 7.6))):
        cylinder(f"planets_p{k}", r, 0.06, (-w + 0.09, yy, zz), plastic(f"planet{k}", c, 0.5), col, rot=(0, math.pi / 2, 0))
    # string lights across the back wall
    pts = []
    for k in range(41):
        t = k / 40
        x = -8.6 + 17.2 * t
        seg = (t * 4) % 1.0
        z = 10.6 - 0.75 * math.sin(seg * math.pi)  # sags between five hooks
        pts.append((x, yb + 0.3, z))
    cu = bpy.data.curves.new("fairy_wire", "CURVE")
    cu.dimensions = "3D"
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for p, (x, y, z) in zip(sp.points, pts):
        p.co = (x, y, z, 1)
    cu.bevel_depth = 0.018
    wire = bpy.data.objects.new("fairy_wire", cu)
    wire.data.materials.append(material("wire", "#2B2F3A", 0.5))
    col.objects.link(wire)
    warm = ["#FFD27A", "#FF8F6B", "#FFE9A8", "#9FD3FF", "#C7A6FF"]
    for k, (x, y, z) in enumerate(pts[1:-1:2]):
        c = warm[k % len(warm)]
        sphere(f"fairy_bulb{k}", 0.1, (x, y, z - 0.16), material(f"bulb{k % len(warm)}", c, 0.3, emission=c, strength=9), col, segments=12)
    # plant in the front corner, basketball by the door
    cone("plant_pot", 0.55, 0.72, 1.2, (9.4, 4.4, 0.6), plastic("pot", "#C8673E", 0.6), col)
    cylinder("plant_soil", 0.66, 0.05, (9.4, 4.4, 1.15), material("soil", "#3B2A1E", 1.0), col)
    leaf = plastic("leaf", "#3E9A4A", 0.5)
    for k in range(7):
        ang = k * 2 * math.pi / 7
        sphere(f"plant_leaf{k}", 0.55, (9.4 + 0.55 * math.cos(ang), 4.4 + 0.55 * math.sin(ang), 1.75 + 0.25 * (k % 3)), leaf, col,
               scale=(1.0, 0.45, 0.22), segments=16).rotation_euler = (0.5 * math.sin(ang), -0.5 * math.cos(ang), ang)
    ball = material("ball", "#E8762B", 0.55)
    sphere("ball", 0.5, (-8.5, 4.6, 0.5), ball, col)


def build():
    col = collection("set_bedroom")
    w, yb, yf, wh = ROOM["x"], ROOM["y_back"], ROOM["y_front"], ROOM["wall_h"]
    _floor(col, w, yb, yf)
    _walls(col, w, yb, yf, wh)
    for i, b in enumerate(BEDS):
        _bed(col, b, i)

    # rug: woven, two rings, raised a little off the boards
    cylinder("rug", 3.7, 0.06, (0, -0.5, 0.03), fabric("rug", P["rug"][0][0], P["rug"][0][1], 9.0), col, verts=64)
    cylinder("rug_in", 2.5, 0.07, (0, -0.5, 0.04), fabric("rug_in", P["rug"][1][0], P["rug"][1][1], 9.0), col, verts=64)

    # nightstands, lamp (screen-left), clock (screen-right)
    ns = wood("nightstand", "#94603A", "#6E4222", 0.5, "X")
    brass = plastic("brass", "#D9B26A", 0.3)
    for s in (1, -1):
        box(f"nightstand{s}", (1.7, 1.4, 1.7), (s * 8.2, -8.6, 0.85), ns, col, 0.12)
        box(f"knob{s}", (0.25, 0.1, 0.12), (s * 8.2, -7.85, 1.2), brass, col, 0.03)
    sphere("lamp_base", 0.36, (8.2, -8.6, 2.06), plastic("lamp_base", "#E6D3A6", 0.3), col, scale=(1, 1, 1.0))
    cylinder("lamp_neck", 0.06, 0.5, (8.2, -8.6, 2.6), brass, col)
    shade = material("lamp_shade", "#FFE0B0", 0.7, emission="#FFB65C", strength=5.0)
    cone("lamp_shade", 0.7, 0.42, 0.75, (8.2, -8.6, 3.15), shade, col)
    box("clock", (1.0, 0.4, 0.6), (-8.2, -8.6, 2.0), plastic("clock", "#2B2F3A", 0.35), col, 0.08)
    box("clock_face", (0.75, 0.05, 0.32), (-8.2, -8.38, 2.0), material("clock_face", "#FF5A3A", 0.3, emission="#FF5A3A", strength=3), col, 0.02)

    _window(col, w)

    # door on the screen-right wall, framed, dark gap under it
    door = wood("door", "#A56C3E", "#7E4D27", 0.5, "Z")
    panel = wood("door_panel", "#B47B4A", "#8C5A30", 0.5, "Z")
    trim = plastic("trim", "#F7F2E4", 0.45)
    box("door", (0.25, 3.0, 6.1), (-w + 0.12, 1.6, 3.2), door, col, 0.08)
    box("door_panel_top", (0.1, 2.2, 2.2), (-w + 0.28, 1.6, 4.5), panel, col, 0.05)
    box("door_panel_bot", (0.1, 2.2, 1.7), (-w + 0.28, 1.6, 1.8), panel, col, 0.05)
    cylinder("door_knob", 0.14, 0.2, (-w + 0.38, 0.5, 3.0), brass, col, rot=(0, math.pi / 2, 0))
    box("door_gap", (0.3, 2.96, 0.165), (-w + 0.12, 1.6, 0.0925), material("gap", "#120E0C", 1.0), col, 0)
    box("door_trim", (0.35, 3.5, 0.3), (-w + 0.12, 1.6, 6.35), trim, col, 0.05)
    for k, yy in enumerate((DOOR_Y[0] - 0.1, DOOR_Y[1] + 0.1)):
        box(f"door_side{k}", (0.32, 0.3, 6.18), (-w + 0.15, yy, 3.09), trim, col, 0.05)
    box("switch", (0.06, 0.45, 0.7), (-w + 0.09, 3.9, 4.2), trim, col, 0.03)

    # toy chest by the screen-right wall
    box("chest", (2.5, 1.5, 1.5), (-9.0, -4.6, 0.75), plastic("chest", P["chest"][0], 0.4), col, 0.12)
    box("chest_lid", (2.6, 1.6, 0.28), (-9.0, -4.6, 1.6), plastic("chest_lid", P["chest"][1], 0.4), col, 0.08)
    box("chest_handle", (0.7, 0.12, 0.14), (-9.0, -3.82, 1.1), brass, col, 0.04)

    _desk(col, w)
    _bookshelf(col, w)
    _decor(col, w, yb)
    return col


def lights(scary=True):
    sc = bpy.context.scene
    world = bpy.data.worlds.get("world") or bpy.data.worlds.new("world")
    sc.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes["Background"]
    bg.inputs[0].default_value = rgb("#3A3550")
    bg.inputs[1].default_value = 0.35 if scary else 0.8
    # a faint haze in the air: the moonlight and the lamp glow show as soft beams
    out = nt.nodes.get("World Output")
    vol = nt.nodes.new("ShaderNodeVolumeScatter")
    vol.inputs["Density"].default_value = 0.0035 if scary else 0.0015
    vol.inputs["Anisotropy"].default_value = 0.35
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])

    def add(name, kind, loc, energy, color, **kw):
        ld = bpy.data.lights.new(name, kind)
        ld.energy = energy
        ld.color = rgb(color)[:3]
        for k, v in kw.items():
            setattr(ld, k, v)
        ob = bpy.data.objects.new(name, ld)
        ob.location = loc
        sc.collection.objects.link(ob)
        return ob

    def aim(ob, target):
        from mathutils import Vector
        ob.rotation_euler = (Vector(target) - ob.location).to_track_quat("-Z", "Y").to_euler()

    # key: warm, soft, from the front-left, readable faces
    key = add("key", "AREA", (6, 12, 14), 3400 if scary else 4500, "#FFE6C4", size=8.0)
    key.rotation_euler = (math.radians(55), 0, math.radians(155))
    # fill from the other side, cooler and weaker
    fill = add("fill", "AREA", (-9, 10, 8), 700 if scary else 1500, "#BFD0FF", size=10.0)
    fill.rotation_euler = (math.radians(65), 0, math.radians(-140))
    # practicals: the bedside lamp, the desk lamp, the laptop, the string lights
    add("lamp", "POINT", (8.2, -8.6, 3.1), 900, "#FFB060", shadow_soft_size=0.6)
    dl = add("desklamp", "SPOT", (10.15, -1.0, 3.5), 260, "#FFD9A0", spot_size=math.radians(80), spot_blend=0.9, shadow_soft_size=0.15)
    aim(dl, (9.7, -2.0, 2.7))
    lap = add("laptop_glow", "AREA", (10.0, -2.9, 3.2), 40, "#7FA8FF", size=1.0)
    aim(lap, (8.0, -2.9, 3.0))
    for k, x in enumerate((-6.0, 0.0, 6.0)):
        add(f"fairy_glow{k}", "POINT", (x, -9.2, 10.0), 70, "#FFC98A", shadow_soft_size=1.5)
    # moonlight through the window: soft-edged, falling across the floor
    moon = add("moonlight", "SPOT", (10.3, -2.5, 6.8), 2600, "#8FA8FF", spot_size=math.radians(70), spot_blend=0.9, shadow_soft_size=0.8)
    aim(moon, (2.5, -2.0, 0.0))
    # cool rim from behind the beds so dark shapes separate from the wall
    rim = add("rim", "SPOT", (0, -9.3, 11), 1800 if scary else 900, "#9FB6FF", spot_size=math.radians(55), spot_blend=0.8, shadow_soft_size=1.5)
    rim.rotation_euler = (math.radians(38), 0, 0)  # aimed at the characters' backs, not the wall
