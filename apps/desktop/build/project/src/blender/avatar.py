"""Builds a custom avatar from a starter rig + colours + hair/accessory + a face atlas."""

import math
import hashlib
import os

import bpy
import mathutils
import numpy as np

from common import ASSETS, CACHE, box, collection, cylinder, material, rgb, sphere

ATLAS_GRID = 4  # 4x4 faces per atlas
ATLAS_CELL = 512
PARTS = ("Head", "Torso", "Left Arm", "Right Arm", "Left Leg", "Right Leg")


class Avatar:
    def __init__(self, cid, spec, arm, faces, head_box, glow_value, glow_color, face_mapping):
        self.id = cid
        self.spec = spec
        self.arm = arm
        self.faces = faces  # face name -> atlas index
        self.head_box = head_box  # (min, max) world vectors at rest, before scaling
        self.glow_value = glow_value  # shader Value node: sneaker glow on/off
        self.glow_color = glow_color  # shader RGB node: sneaker glow colour
        self.face_mapping = face_mapping  # shader Mapping node: which atlas cell
        self.mouth = {}  # shader Value nodes of the talking mouth (talk, mu, mtop, rx, ry)
        self.mouth_boxes = {}  # face name -> (u0, v0, u1, v1) of the mouth that face picture draws
        self.eye_cuts = {}  # face name -> v of the line between its mouth and its eyes (the eyes above it can look aside)

    def face_offset(self, name):
        i = self.faces.get(name, self.faces.get("neutral", 0))
        return ((i % ATLAS_GRID) / ATLAS_GRID, (i // ATLAS_GRID) / ATLAS_GRID, 0.0)

    def key_face(self, name, frame):
        self.face_mapping.inputs["Location"].default_value = self.face_offset(name)
        self.face_mapping.inputs["Location"].keyframe_insert("default_value", frame=frame)
        # the talking mouth sits where this face draws its own (which it covers while the character speaks)
        if self.mouth:
            u0, v0, u1, v1 = self.mouth_boxes.get(name) or self.mouth_boxes.get("neutral") or (0.38, 0.22, 0.62, 0.36)
            hw, hh = (u1 - u0) / 2, (v1 - v0) / 2
            rx = max(0.055, min(0.14, hw * 0.8))
            for key, val in (("mu", (u0 + u1) / 2), ("mv", (v0 + v1) / 2), ("bw", hw + 0.025), ("bh", hh + 0.025),
                             ("rx", rx), ("ry0", 0.011), ("ry1", max(0.04, min(0.075, rx * 0.6)))):
                self.mouth[key].outputs[0].default_value = val
                self.mouth[key].outputs[0].keyframe_insert("default_value", frame=frame)
            if "cut" in self.mouth:
                self.mouth["cut"].outputs[0].default_value = self.eye_cuts.get(name, self.eye_cuts.get("neutral", 0.45))
                self.mouth["cut"].outputs[0].keyframe_insert("default_value", frame=frame)
        # the mustache and the beard under the lip follow the mouth: one shape key per face (wardrobe._shape_keyed)
        want = f"face_{self.faces.get(name, self.faces.get('neutral', 0))}"
        for part in ("mustache", "chin"):
            ob = bpy.data.objects.get(f"{self.id}_beard_{part}")
            keys = ob.data.shape_keys if ob else None
            if keys:
                for kb in keys.key_blocks[1:]:
                    kb.value = 1.0 if kb.name == want else 0.0
                    kb.keyframe_insert("value", frame=frame)

    def key_talk(self, amount, frame, wide=1.0, teeth=0.0):
        """The speaking mouth this frame: how open (0 = closed: a thin line), how wide, how much of the teeth shows."""
        if self.mouth:
            for key, val in (("talk", amount), ("wide", wide), ("teeth", teeth)):
                if key in self.mouth:
                    self.mouth[key].outputs[0].default_value = val
                    self.mouth[key].outputs[0].keyframe_insert("default_value", frame=frame)

    def key_look(self, amount, frame):
        """The eyes look aside this frame: a share of the face's width, + one way, - the other, 0 straight ahead."""
        if "look" in self.mouth:
            self.mouth["look"].outputs[0].default_value = amount
            self.mouth["look"].outputs[0].keyframe_insert("default_value", frame=frame)

    def key_speaking(self, on, frame):
        """From here the character speaks (their drawn mouth hides, the moving one shows), or stops."""
        if self.mouth:
            self.mouth["speaking"].outputs[0].default_value = 1.0 if on else 0.0
            self.mouth["speaking"].outputs[0].keyframe_insert("default_value", frame=frame)


def _atlas(cid, face_files):
    os.makedirs(CACHE, exist_ok=True)
    # keyed by the faces too: the same character id in another video (or with another face style) gets its own atlas
    key = hashlib.sha1("|".join(face_files).encode()).hexdigest()[:10]
    path = os.path.join(CACHE, f"atlas_{cid}_{key}.png")
    n = ATLAS_GRID * ATLAS_CELL
    if not os.path.exists(path) or os.path.getmtime(path) < max(
            os.path.getmtime(os.path.join(ASSETS, "faces", "roblox", f + ".png")) for f in face_files):
        out = np.zeros((n, n, 4), dtype=np.float32)
        for i, f in enumerate(face_files):
            im = bpy.data.images.load(os.path.join(ASSETS, "faces", "roblox", f + ".png"))
            im.scale(ATLAS_CELL, ATLAS_CELL)
            px = np.array(im.pixels[:], dtype=np.float32).reshape(ATLAS_CELL, ATLAS_CELL, 4)
            r, c = i // ATLAS_GRID, i % ATLAS_GRID
            out[r * ATLAS_CELL:(r + 1) * ATLAS_CELL, c * ATLAS_CELL:(c + 1) * ATLAS_CELL] = px
            bpy.data.images.remove(im)
        img = bpy.data.images.new(f"atlas_{cid}_tmp", n, n, alpha=True)
        img.pixels[:] = out.ravel()
        img.filepath_raw = path
        img.file_format = "PNG"
        img.save()
        bpy.data.images.remove(img)
    img = bpy.data.images.load(path, check_existing=True)
    img.alpha_mode = "STRAIGHT"
    return img


def _body_material(name, spec, part, axes=(2, 1, 1, 1), marks=None):
    """Shirt/sleeve/skin/pants/shoes by height within the part (Generated Z, 0 = bottom), plus painted clothing
    details for dressed characters (spec["details"]): trim, buttons, belts, cuffs, lapels... Paint bends with the
    body, so it can never poke out the way a stiff extra piece can. axes: (up axis, sign, front axis, sign) of the
    part in its own frame: some rigs store parts turned 90 degrees, so "up" isn't always the part's own Z."""
    c = spec["colors"]
    det = set(spec.get("details") or [])
    dc = spec.get("detail_colors") or {}
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.55 if spec.get("face_ink") is None else 0.85
    if "details" in spec:  # dressed characters wear cloth: matte, with the soft sheen of woven fabric
        bsdf.inputs["Roughness"].default_value = 0.78
        bsdf.inputs["Sheen Weight"].default_value = 0.35
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    ua, us, fa, fs = axes

    def coord(i, sign):
        out = sep.outputs["XYZ"[i]]
        if sign > 0:
            return out
        n = nt.nodes.new("ShaderNodeMath")
        n.operation = "SUBTRACT"
        n.inputs[0].default_value = 1.0
        nt.links.new(out, n.inputs[1])
        return n.outputs[0]
    if "details" in spec:  # dressed characters: height, front and across measured on the part's real axes
        z = coord(ua, us)
        depth = coord(fa, fs)
        across = sep.outputs["XYZ"[3 - ua - fa]]
        fs = 1  # depth now runs 0 (back) .. 1 (front)
    else:  # the ready-made characters keep exactly the look they always had
        z = sep.outputs["Z"]
        across = sep.outputs["Y" if fa == 0 else "X"]
        depth = sep.outputs["XYZ"[fa]]

    def math_(op, a, b=None):
        n = nt.nodes.new("ShaderNodeMath")
        n.operation = op
        for k, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[k].default_value = v
            else:
                nt.links.new(v, n.inputs[k])
        return n.outputs[0]

    def step(edge, coord=None):  # 1 where coord > edge
        return math_("GREATER_THAN", coord if coord is not None else z, edge)

    def band(coord, lo_, hi_):
        return math_("MULTIPLY", math_("GREATER_THAN", coord, lo_), math_("LESS_THAN", coord, hi_))

    def mul(*xs):
        out = xs[0]
        for x in xs[1:]:
            out = math_("MULTIPLY", out, x)
        return out

    def mix(fac, a, b):
        n = nt.nodes.new("ShaderNodeMix")
        n.data_type = "RGBA"
        if isinstance(fac, float):
            n.inputs["Factor"].default_value = fac
        else:
            nt.links.new(fac, n.inputs["Factor"])
        for sock, val in (("A", a), ("B", b)):
            if isinstance(val, tuple):
                n.inputs[sock].default_value = val
            else:
                nt.links.new(val, n.inputs[sock])
        return n.outputs["Result"]

    def darker(cc, f):
        n = nt.nodes.new("ShaderNodeMix")
        n.data_type = "RGBA"
        n.blend_type = "MULTIPLY"
        n.inputs["Factor"].default_value = 1.0
        if isinstance(cc, tuple):
            n.inputs["A"].default_value = cc
        else:
            nt.links.new(cc, n.inputs["A"])
        n.inputs["B"].default_value = (f, f, f, 1.0)
        return n.outputs["Result"]

    def dashes(coord, n_=34.0):  # stitching: short dashes along a seam
        return math_("LESS_THAN", math_("FRACT", math_("MULTIPLY", coord, n_)), 0.6)

    def folds(cc, at, width, strength=0.14):
        """Soft creases where the cloth bunches (elbow, knee, waist): wavy darker bands fading out from `at`."""
        wv = nt.nodes.new("ShaderNodeTexWave")
        wv.bands_direction = "Z"
        wv.inputs["Scale"].default_value = 9.0
        wv.inputs["Distortion"].default_value = 6.0
        wv.inputs["Detail"].default_value = 2.0
        nt.links.new(tc.outputs["Object"], wv.inputs["Vector"])
        near = math_("MAXIMUM", math_("SUBTRACT", 1.0, math_("DIVIDE", math_("ABSOLUTE", math_("SUBTRACT", z, at)), width)), 0.0)
        return mix(math_("MULTIPLY", math_("MULTIPLY", near, wv.outputs["Fac"]), strength), cc, darker(cc, 0.55))

    front_mask = math_("GREATER_THAN", depth, 0.88) if fs > 0 else math_("LESS_THAN", depth, 0.12)
    centre = math_("ABSOLUTE", math_("SUBTRACT", across, 0.5))  # 0 in the middle of the front, 0.5 at the sides
    trim = rgb(c.get("stripe", c["shirt"]))
    glow_value = glow_color = None
    if part == "Torso":
        if "details" in spec:  # dressed characters: no default stripe, painted details instead
            col = rgb(c["shirt"])
        else:
            col = mix(band(z, 0.42, 0.52), rgb(c["shirt"]), rgb(c["stripe"]))
        if "apron" in det:
            col = mix(mul(front_mask, math_("LESS_THAN", centre, 0.3), math_("LESS_THAN", z, 0.8)), col, rgb(dc.get("apron", "#F2EEE6")))
        if "bib" in det:  # overalls: the bib and its two straps
            col = mix(mul(front_mask, math_("LESS_THAN", centre, 0.26), math_("LESS_THAN", z, 0.62)), col, rgb(c["pants"]))
            col = mix(mul(front_mask, band(centre, 0.16, 0.24), step(0.6)), col, rgb(c["pants"]))
        if "front_stripe" in det:  # a robe's gold band down the front (or a coat's opening)
            col = mix(mul(front_mask, math_("LESS_THAN", centre, 0.07)), col, trim)
        if "collar_v" in det:  # a robe's V neckline in the trim colour
            col = mix(mul(front_mask, step(0.78), math_("LESS_THAN", centre, math_("MULTIPLY", math_("SUBTRACT", z, 0.78), 1.1))), col, trim)
        if "v_neck" in det:  # a jacket or suit open over a shirt, the lapels' edges drawn
            vee = math_("MULTIPLY", math_("SUBTRACT", z, 0.5), 0.75)
            col = mix(mul(front_mask, step(0.5), math_("LESS_THAN", centre, vee)), col, rgb(dc.get("under", "#F4F4F4")))
            col = mix(mul(front_mask, step(0.5), math_("LESS_THAN", math_("ABSOLUTE", math_("SUBTRACT", centre, vee)), 0.012)), col, darker(rgb(c["shirt"]), 0.55))
            col = mix(mul(front_mask, step(0.5), band(math_("SUBTRACT", centre, vee), 0.012, 0.09), step(0.62)), col, darker(rgb(c["shirt"]), 0.88))
        if "tie" in det:
            col = mix(mul(front_mask, math_("LESS_THAN", centre, 0.035), band(z, 0.3, 0.92)), col, rgb(dc.get("tie", "#B3122E")))
        if "zip" in det:
            col = mix(mul(front_mask, math_("LESS_THAN", centre, 0.012), step(0.12)), col, rgb(dc.get("zip", "#C9CDD2")))
        if "pouch" in det:  # a hoodie's front pocket
            col = mix(mul(front_mask, math_("LESS_THAN", centre, 0.28), band(z, 0.1, 0.34)), col, rgb(dc.get("shade", "#000000")))
        if "pocket" in det:  # a chest pocket on the wearer's left: stitched round, a flap across its top
            pa = band(across, 0.6, 0.8) if fs > 0 else band(across, 0.2, 0.4)
            inner = mul(band(across, 0.612, 0.788) if fs > 0 else band(across, 0.212, 0.388), band(z, 0.592, 0.728))
            col = mix(mul(front_mask, pa, band(z, 0.66, 0.74)), col, darker(col, 0.86))
            col = mix(mul(front_mask, pa, band(z, 0.58, 0.74), math_("SUBTRACT", 1.0, inner)), col, darker(col, 0.62))
        if "buttons" in det:  # round buttons with a rim, down a placket
            dz = math_("DIVIDE", math_("SUBTRACT", math_("FRACT", math_("MULTIPLY", z, 6.0)), 0.5), 6.0)
            dx = math_("SUBTRACT", across, 0.5)
            r = math_("SQRT", math_("ADD", math_("MULTIPLY", dx, dx), math_("MULTIPLY", dz, dz)))
            on = mul(front_mask, band(z, 0.15, 0.9))
            col = mix(mul(front_mask, step(0.12), math_("LESS_THAN", math_("ABSOLUTE", math_("SUBTRACT", centre, 0.04)), 0.004)), col, darker(col, 0.72))
            bc = rgb(dc.get("button", "#E8E4DA"))
            col = mix(mul(on, math_("LESS_THAN", r, 0.026)), col, darker(bc, 0.6))
            col = mix(mul(on, math_("LESS_THAN", r, 0.019)), col, bc)
        if "sash" in det:  # across the chest, shoulder to hip
            diag = math_("ABSOLUTE", math_("SUBTRACT", math_("SUBTRACT", across, 0.15), math_("MULTIPLY", z, 0.7)))
            col = mix(mul(front_mask, math_("LESS_THAN", diag, 0.08)), col, rgb(dc.get("sash", "#B3122E")))
        if "plates" in det:  # armour: plate seams and a metal shine
            seams = math_("LESS_THAN", math_("FRACT", math_("MULTIPLY", z, 4.0)), 0.07)
            col = mix(seams, col, rgb(dc.get("shade", "#000000")))
            bsdf.inputs["Metallic"].default_value = 0.8
            bsdf.inputs["Roughness"].default_value = 0.32
        sides = math_("MAXIMUM", math_("LESS_THAN", across, 0.012), math_("GREATER_THAN", across, 0.988))
        mid = math_("LESS_THAN", math_("ABSOLUTE", math_("SUBTRACT", depth, 0.5)), 0.014)
        col = mix(mul(sides, mid, dashes(z)), col, darker(col, 0.68))  # side seams
        col = mix(mul(step(0.985), mid, dashes(across)), col, darker(col, 0.68))  # shoulder seams
        col = mix(band(z, 0.0, 0.018), col, darker(col, 0.75))  # the hem
        col = folds(col, 0.12, 0.14, 0.12)
        if "belt" in det:
            col = mix(band(z, 0.03, 0.12), col, rgb(dc.get("belt", "#3A2A1E")))
            col = mix(mul(front_mask, math_("LESS_THAN", centre, 0.07), band(z, 0.04, 0.11)), col, rgb(dc.get("buckle", "#D4AF37")))
    elif "Arm" in part:  # long sleeves stop at the wrist, short ones above the elbow (measured on this rig's bones)
        mk = marks or {}
        wrist = mk.get("wrist", 0.14) if "details" in spec else 0.14
        short = min(0.85, mk.get("elbow", 0.5) + 0.12) if "details" in spec else 0.6
        col = mix(step(wrist if spec.get("sleeves") == "long" else short), rgb(c["skin"]), rgb(c["shirt"]))
        if "cuffs" in det and spec.get("sleeves") == "long":
            col = mix(band(z, wrist, wrist + 0.08), col, trim)
        if "details" in spec:
            edge = wrist if spec.get("sleeves") == "long" else short
            col = mix(band(z, edge, edge + 0.014), col, darker(col, 0.7))  # the sleeve's hem
            if spec.get("sleeves") == "long":
                col = folds(col, mk.get("elbow", 0.5), 0.12, 0.16)
        if "plates" in det:  # metal sleeves, bare hands
            nt.links.new(math_("MULTIPLY", step(wrist), 0.8), bsdf.inputs["Metallic"])
            bsdf.inputs["Roughness"].default_value = 0.32
    else:  # legs
        ankle = (marks or {}).get("ankle", 0.13) if "details" in spec else 0.13
        lower = rgb(c["skin"]) if "bare_shins" in det else rgb(c["pants"])
        col = mix(step(ankle), rgb(c["shoes"]), lower)
        if "skirt" in det:  # a dress or a long coat over the upper legs, to just above the knee
            col = mix(step(spec.get("skirt_to", 0.48)), col, rgb(c["shirt"]))
            if "hem" in det:
                col = mix(band(z, spec.get("skirt_to", 0.48), spec.get("skirt_to", 0.48) + 0.05), col, trim)
        elif "hem" in det:
            col = mix(band(z, ankle, ankle + 0.06), col, trim)
        if "details" in spec and "bare_shins" not in det:
            sides = math_("MAXIMUM", math_("LESS_THAN", across, 0.012), math_("GREATER_THAN", across, 0.988))
            mid = math_("LESS_THAN", math_("ABSOLUTE", math_("SUBTRACT", depth, 0.5)), 0.014)
            col = mix(mul(sides, mid, dashes(z), step(ankle)), col, darker(col, 0.68))  # the trousers' seams
            col = mix(band(z, ankle + 0.004, ankle + 0.02), col, darker(col, 0.7))  # their hem, just above the shoe
            col = folds(col, 0.5, 0.1, 0.14)  # creases behind and over the knee
        if "pant_stripe" in det:
            # a narrow stripe down the middle of each side of the leg (not the whole side)
            col = mix(mul(math_("GREATER_THAN", centre, 0.42), math_("LESS_THAN", math_("ABSOLUTE", math_("SUBTRACT", depth, 0.5)), 0.13), step(ankle)), col, trim)
        # light-up soles: emission in the bottom band, colour + on/off are keyframed
        sole = nt.nodes.new("ShaderNodeMath")
        sole.operation = "LESS_THAN"
        nt.links.new(z, sole.inputs[0])
        sole.inputs[1].default_value = 0.045
        glow = nt.nodes.new("ShaderNodeValue")
        glow.name = "glow"
        glow.outputs[0].default_value = 1.0 if spec.get("glow_shoes") else 0.0
        gc = nt.nodes.new("ShaderNodeRGB")
        gc.name = "glowcol"
        gc.outputs[0].default_value = rgb("#FF3FD0")
        strength = nt.nodes.new("ShaderNodeMath")
        strength.operation = "MULTIPLY"
        nt.links.new(sole.outputs[0], strength.inputs[0])
        nt.links.new(glow.outputs[0], strength.inputs[1])
        s2 = nt.nodes.new("ShaderNodeMath")
        s2.operation = "MULTIPLY"
        nt.links.new(strength.outputs[0], s2.inputs[0])
        s2.inputs[1].default_value = 6.0
        nt.links.new(gc.outputs[0], bsdf.inputs["Emission Color"])
        nt.links.new(s2.outputs[0], bsdf.inputs["Emission Strength"])
        glow_value, glow_color = glow, gc
    if "details" in spec:  # woven cloth on dressed characters: a fine diagonal twill, the dye a little uneven
        twill = nt.nodes.new("ShaderNodeTexWave")
        twill.wave_type = "BANDS"
        twill.bands_direction = "DIAGONAL"
        twill.inputs["Scale"].default_value = 160.0
        twill.inputs["Distortion"].default_value = 0.6
        nt.links.new(tc.outputs["Object"], twill.inputs["Vector"])
        weave = nt.nodes.new("ShaderNodeTexNoise")
        weave.inputs["Scale"].default_value = 90.0
        nt.links.new(tc.outputs["Object"], weave.inputs["Vector"])
        h = math_("ADD", math_("MULTIPLY", twill.outputs["Fac"], 0.6), math_("MULTIPLY", weave.outputs["Fac"], 0.4))
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = 0.1
        bp.inputs["Distance"].default_value = 0.004
        nt.links.new(h, bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], bsdf.inputs["Normal"])
        dye = nt.nodes.new("ShaderNodeTexNoise")
        dye.inputs["Scale"].default_value = 3.0
        nt.links.new(tc.outputs["Object"], dye.inputs["Vector"])
        col = mix(math_("MULTIPLY", dye.outputs["Fac"], 0.25), col if not isinstance(col, tuple) else col, darker(col, 0.8))
    if isinstance(col, tuple):  # a plain colour, no painted details
        bsdf.inputs["Base Color"].default_value = col
    else:
        nt.links.new(col, bsdf.inputs["Base Color"])
    return m, glow_value, glow_color


_MOUTH_NODES = {}  # head material name -> its talking-mouth Value nodes


def _head_material(name, spec, atlas):
    c = spec["colors"]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.5
    uv = nt.nodes.new("ShaderNodeUVMap")
    uv.uv_map = "Face"
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.name = "face_cell"
    mp.inputs["Scale"].default_value = (1 / ATLAS_GRID, 1 / ATLAS_GRID, 1)
    nt.links.new(uv.outputs["UV"], mp.inputs["Vector"])
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = atlas
    tex.extension = "CLIP"
    tex.interpolation = "Cubic"
    nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
    # only inside the face UV square (avoid neighbouring atlas cells)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(uv.outputs["UV"], sep.inputs[0])
    mask = None
    for axis in ("X", "Y"):
        for op, edge in (("GREATER_THAN", 0.001), ("LESS_THAN", 0.999)):
            n = nt.nodes.new("ShaderNodeMath")
            n.operation = op
            nt.links.new(sep.outputs[axis], n.inputs[0])
            n.inputs[1].default_value = edge
            if mask is None:
                mask = n.outputs[0]
            else:
                mm = nt.nodes.new("ShaderNodeMath")
                mm.operation = "MULTIPLY"
                nt.links.new(mask, mm.inputs[0])
                nt.links.new(n.outputs[0], mm.inputs[1])
                mask = mm.outputs[0]
    alpha = nt.nodes.new("ShaderNodeMath")
    alpha.operation = "MULTIPLY"
    nt.links.new(tex.outputs["Alpha"], alpha.inputs[0])
    nt.links.new(mask, alpha.inputs[1])
    face_col = tex.outputs["Color"]
    if spec.get("face_ink"):
        # dark ink would vanish on a black body: turn it into glowing colour
        lum = nt.nodes.new("ShaderNodeRGBToBW")
        nt.links.new(tex.outputs["Color"], lum.inputs[0])
        recol = nt.nodes.new("ShaderNodeMix")
        recol.data_type = "RGBA"
        nt.links.new(lum.outputs[0], recol.inputs["Factor"])
        recol.inputs["A"].default_value = rgb(spec["face_ink"])
        # push mid-greys toward ink so outlines read red, keep only bright whites (teeth) white
        curve = nt.nodes.new("ShaderNodeMath")
        curve.operation = "POWER"
        nt.links.new(lum.outputs[0], curve.inputs[0])
        curve.inputs[1].default_value = 3.0
        nt.links.new(curve.outputs[0], recol.inputs["Factor"])
        nt.links.new(tex.outputs["Color"], recol.inputs["B"])
        face_col = recol.outputs["Result"]
        dark = nt.nodes.new("ShaderNodeMath")
        dark.operation = "SUBTRACT"
        dark.inputs[0].default_value = 1.0
        nt.links.new(lum.outputs[0], dark.inputs[1])
        es = nt.nodes.new("ShaderNodeMath")
        es.operation = "MULTIPLY"
        nt.links.new(dark.outputs[0], es.inputs[0])
        nt.links.new(alpha.outputs[0], es.inputs[1])
        es2 = nt.nodes.new("ShaderNodeMath")
        es2.operation = "MULTIPLY"
        nt.links.new(es.outputs[0], es2.inputs[0])
        es2.inputs[1].default_value = 4.0
        bsdf.inputs["Emission Color"].default_value = rgb(spec["face_ink"])
        nt.links.new(es2.outputs[0], bsdf.inputs["Emission Strength"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    nt.links.new(alpha.outputs[0], mix.inputs["Factor"])
    mix.inputs["A"].default_value = rgb(c["skin"])
    nt.links.new(face_col, mix.inputs["B"])
    # the talking mouth (overhaul P2; owner 2026-12-03: "the talking seemed to overlap the faces that were already
    # there … like a random object on the face"): while a character speaks, the face picture's own mouth is painted
    # over with skin and ONE mouth moves in its place: a thin closed line between words, open with the voice
    val = {}
    for k, d in (("speaking", 0.0), ("talk", 0.0), ("mu", 0.5), ("mv", 0.29), ("bw", 0.13), ("bh", 0.08), ("rx", 0.08), ("ry0", 0.012), ("ry1", 0.06),
                 ("wide", 1.0), ("teeth", 0.0)):  # the shape of the sound (visemes.py): how wide, teeth showing
        val[k] = nt.nodes.new("ShaderNodeValue")
        val[k].name = f"mouth_{k}"
        val[k].outputs[0].default_value = d

    def op(o, a, b):
        n = nt.nodes.new("ShaderNodeMath")
        n.operation = o
        for i, x in enumerate((a, b)):
            if isinstance(x, (int, float)):
                n.inputs[i].default_value = x
            else:
                nt.links.new(x, n.inputs[i])
        return n.outputs[0]
    V = lambda k: val[k].outputs[0]  # noqa: E731
    du = op("SUBTRACT", sep.outputs["X"], V("mu"))
    dv = op("SUBTRACT", sep.outputs["Y"], V("mv"))
    speaking = op("MULTIPLY", op("GREATER_THAN", V("speaking"), 0.5), mask)
    # the drawn mouth's box, painted with skin while speaking
    in_box = op("MULTIPLY", op("LESS_THAN", op("ABSOLUTE", du, 0.0), V("bw")), op("LESS_THAN", op("ABSOLUTE", dv, 0.0), V("bh")))
    cover = op("MULTIPLY", in_box, speaking)
    skin_mix = nt.nodes.new("ShaderNodeMix")
    skin_mix.data_type = "RGBA"
    nt.links.new(cover, skin_mix.inputs["Factor"])
    nt.links.new(mix.outputs["Result"], skin_mix.inputs["A"])
    skin_mix.inputs["B"].default_value = rgb(c["skin"])
    # one mouth in its place: an ellipse as wide as the drawn mouth, from a line (closed) to open with the voice
    ryo = op("ADD", V("ry0"), op("MULTIPLY", V("ry1"), V("talk")))
    ex, ey = op("DIVIDE", du, op("MULTIPLY", V("rx"), V("wide"))), op("DIVIDE", dv, ryo)
    inside = op("LESS_THAN", op("ADD", op("MULTIPLY", ex, ex), op("MULTIPLY", ey, ey)), 1.0)
    fac = op("MULTIPLY", inside, speaking)
    mouth_mix = nt.nodes.new("ShaderNodeMix")
    mouth_mix.data_type = "RGBA"
    nt.links.new(fac, mouth_mix.inputs["Factor"])
    nt.links.new(skin_mix.outputs["Result"], mouth_mix.inputs["A"])
    mouth_mix.inputs["B"].default_value = rgb("#2A0D0D")
    # the upper teeth: a pale band along the top of the open mouth, for "e", "f", "th" (how much: the "teeth" value)
    upper = op("GREATER_THAN", ey, 0.32)
    teeth_f = op("MULTIPLY", op("MULTIPLY", fac, upper), V("teeth"))
    teeth_mix = nt.nodes.new("ShaderNodeMix")
    teeth_mix.data_type = "RGBA"
    nt.links.new(teeth_f, teeth_mix.inputs["Factor"])
    nt.links.new(mouth_mix.outputs["Result"], teeth_mix.inputs["A"])
    teeth_mix.inputs["B"].default_value = rgb("#EDE6DA")
    nt.links.new(teeth_mix.outputs["Result"], bsdf.inputs["Base Color"])
    # the eyes look aside (2026-12-15: "eyes darting around", the first Cadence package): the face picture above the
    # line between the mouth and the eyes ("cut", set with each face) slides sideways by "look" (a share of the face's
    # width); the mouth stays where it is
    for k, d in (("look", 0.0), ("cut", 0.45)):
        val[k] = nt.nodes.new("ShaderNodeValue")
        val[k].name = f"eye_{k}"
        val[k].outputs[0].default_value = d
    shift = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(op("MULTIPLY", op("GREATER_THAN", sep.outputs["Y"], V("cut")), V("look")), shift.inputs["X"])
    moved = nt.nodes.new("ShaderNodeVectorMath")
    moved.operation = "ADD"
    nt.links.new(uv.outputs["UV"], moved.inputs[0])
    nt.links.new(shift.outputs[0], moved.inputs[1])
    nt.links.new(moved.outputs["Vector"], mp.inputs["Vector"])
    m["mouth_nodes"] = True
    _MOUTH_NODES[m.name] = val
    return m, mp


def _attach_to_head(ob, arm):
    """Parent to the Head bone, keeping the current world transform."""
    bone = arm.data.bones["Head"]
    ob.parent = arm
    ob.parent_type = "BONE"
    ob.parent_bone = "Head"
    tail = arm.matrix_world @ bone.matrix_local @ mathutils.Matrix.Translation((0, bone.length, 0))
    ob.matrix_parent_inverse = tail.inverted()


def _hair_and_accessory(cid, spec, arm, hb, col, head, face_paths=()):
    """Hair, beard and hat (wardrobe.py: shaped to this head), plus the hero kid's headphones."""
    import wardrobe
    lo, hi = hb
    w, d, h = hi.x - lo.x, hi.y - lo.y, hi.z - lo.z
    cx, cy = (lo.x + hi.x) / 2, (lo.y + hi.y) / 2
    top = hi.z
    parts = []
    hair = spec.get("hair")
    acc = spec.get("accessory")
    # under a hat the hair stops at the hat line (or hides completely under hoods and helmets); hats that
    # sit on top of the hair get room for it. Nothing pokes through.
    cut = {"cap": 0.7, "beanie": 0.56, "hard-hat": 0.6, "mitre": 0.8, "crown": 0.78, "top-hat": 0.82, "cowboy-hat": 0.8,
           "wizard-hat": 0.82, "chef-hat": 0.66, "pirate-hat": 0.82, "turban": 0.6}.get(acc)
    hidden = acc in ("hood", "veil", "helmet", "knight-helmet")
    pad = 0.08 if hair and not hidden and cut is None else 0.0
    if hair and not hidden:
        parts += wardrobe.hair(cid, hair.get("style", "short"), hair.get("color", "#3A2418"), head, col, cut)
    if acc == "headphones":
        m = material(f"{cid}_acc", spec["accessory_color"], rough=0.35)
        dark = material(f"{cid}_acc_pad", "#2B2F3A", rough=0.8)
        parts.append(box(f"{cid}_hp_band", (w * 1.25, d * 0.18, h * 0.09), (cx, cy, top + h * 0.16), m, col, 0.04))
        for s in (-1, 1):
            parts.append(box(f"{cid}_hp_arm{s}", (w * 0.08, d * 0.16, h * 0.55), (cx + s * w * 0.64, cy, top - h * 0.16), m, col, 0.03))
            parts.append(cylinder(f"{cid}_hp_cup{s}", h * 0.24, w * 0.14, (cx + s * w * 0.64, cy, lo.z + h * 0.45), dark, col,
                                  rot=(0, 1.5708, 0)))
            parts.append(cylinder(f"{cid}_hp_shell{s}", h * 0.2, w * 0.06, (cx + s * w * 0.72, cy, lo.z + h * 0.45), m, col,
                                  rot=(0, 1.5708, 0)))
    elif acc and acc != "none":
        parts += wardrobe.headwear(cid, acc, spec.get("accessory_color") or "#FFFFFF", spec.get("accessory_trim"), head, col, pad)
    beard = spec.get("beard")
    if beard and beard.get("style") not in (None, "none"):
        mouth = wardrobe.mouth_zone(head, face_paths)  # every face this character makes: the beard keeps clear of the mouth
        print(f"AVATAR {cid} mouth zone {None if mouth is None else tuple(round(v, 3) for v in mouth['box'])}", flush=True)
        parts += wardrobe.beard(cid, beard["style"], beard.get("color", "#6A5A4A"), head, col, mouth)
    for p in parts:
        _attach_to_head(p, arm)


def _attach(ob, arm, bone_name):
    """Parent to a bone (its tail), keeping the current world transform."""
    bone = arm.data.bones[bone_name]
    ob.parent = arm
    ob.parent_type = "BONE"
    ob.parent_bone = bone_name
    tail = arm.matrix_world @ bone.matrix_local @ mathutils.Matrix.Translation((0, bone.length, 0))
    ob.matrix_parent_inverse = tail.inverted()


def _bounds(ob):
    """World box of a part as it is drawn (after the rig deforms it: some rigs' meshes sit elsewhere at rest)."""
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    pts = [ev.matrix_world @ v.co for v in me.vertices] or [ob.matrix_world @ mathutils.Vector(c) for c in ob.bound_box]
    ev.to_mesh_clear()
    lo = mathutils.Vector((min(c.x for c in pts), min(c.y for c in pts), min(c.z for c in pts)))
    hi = mathutils.Vector((max(c.x for c in pts), max(c.y for c in pts), max(c.z for c in pts)))
    return lo, hi


def _outfit(cid, spec, arm, meshes, col):
    """Clothes that are more than paint (most detail is painted on the body: _body_material). Only pieces that
    can't poke: a flared robe hem on each shin (it moves with the shin, open at the top for the knee), a cape that
    hangs behind the back, a collar below the face. Nothing rides on the thighs, so sitting never breaks a robe."""
    import bmesh
    import wardrobe
    items = spec.get("outfit_items") or []
    if not items or "Torso" not in meshes:
        return
    tlo, thi = _bounds(meshes["Torso"])
    if "Head" in meshes:  # some torsos include a neck stub that reaches into the head: the shoulders are below the head
        thi.z = min(thi.z, _bounds(meshes["Head"])[0].z + 0.02)
    tw, td, th = thi.x - tlo.x, thi.y - tlo.y, thi.z - tlo.z
    tcx = (tlo.x + thi.x) / 2
    bones = arm.data.bones
    torso_bone = "Uppertorso" if "Uppertorso" in bones else None
    for it in items:
        kind, c = it.get("item"), it.get("color") or "#FFFFFF"
        trim = it.get("trim")
        m = wardrobe.cloth_mat(f"{cid}_{kind}", c)
        tm = wardrobe.gold_mat(f"{cid}_{kind}_trim") if not trim or trim.upper() in ("#D4AF37", "#E8C547") else wardrobe.cloth_mat(f"{cid}_{kind}_trim", trim)
        made = []
        if kind in ("robe", "toga") and "Lowerleg.L" in bones:
            for side, leg_name in (("L", "Left Leg"), ("R", "Right Leg")):
                leg = meshes.get(leg_name)
                bn = f"Lowerleg.{side}"
                if not leg or bn not in bones:
                    continue
                knee = (arm.matrix_world @ bones[bn].head_local).z
                dg = bpy.context.evaluated_depsgraph_get()
                ev = leg.evaluated_get(dg)
                me = ev.to_mesh()
                pts = [ev.matrix_world @ v.co for v in me.vertices]
                ev.to_mesh_clear()
                low = [p for p in pts if p.z < knee] or pts
                lx0, lx1 = min(p.x for p in low), max(p.x for p in low)
                ly0, ly1 = min(p.y for p in low), max(p.y for p in low)
                lz0 = min(p.z for p in low)
                lcx, lcy, rx, ry = (lx0 + lx1) / 2, (ly0 + ly1) / 2, (lx1 - lx0) / 2, (ly1 - ly0) / 2
                z_top, z_bot = knee - (knee - lz0) * 0.06, lz0 + (knee - lz0) * 0.04  # just under the knee to nearly the floor
                rings = []
                for k in range(6):
                    t = k / 5
                    f = 1.03 + 0.34 * t ** 1.8  # snug under the knee (no visible rim when sitting), flaring out at the hem
                    rings.append(wardrobe.superellipse(lcx, lcy, z_top + (z_bot - z_top) * t, rx * f, ry * f, 20, 0.5, 0.5))
                hem = wardrobe.loft(f"{cid}_{kind}_hem{side}", col, m, rings, cap_top=False, cap_bottom=False)
                s = hem.modifiers.new("thick", "SOLIDIFY")
                s.thickness, s.offset = 0.04, 1.0  # thickness outward: the inside never touches the leg
                bpy.context.view_layer.objects.active = hem
                hem.modifiers.move(len(hem.modifiers) - 1, 0)
                made.append((hem, bn))
                band = wardrobe.loft(f"{cid}_{kind}_hemband{side}", col, tm, [wardrobe.superellipse(lcx, lcy, z_bot + (z_top - z_bot) * q, rx * f2, ry * f2, 20, 0.5, 0.5)
                                     for q, f2 in ((0.0, 1.42), (0.09, 1.38))], cap_top=False, cap_bottom=False)
                sb = band.modifiers.new("thick", "SOLIDIFY")
                sb.thickness, sb.offset = 0.03, 1.0
                band.modifiers.move(len(band.modifiers) - 1, 0)
                made.append((band, bn))
        elif kind in ("cape", "cloak") and torso_bone:
            bm = bmesh.new()
            rows, ncol = 10, 9
            grid = []
            for r in range(rows):
                t = r / (rows - 1)
                half = tw * (0.47 + 0.14 * t)
                z = thi.z - th * 0.04 - t * th * 1.08
                row = []
                for k in range(ncol):
                    u = k / (ncol - 1) * 2 - 1
                    y = tlo.y - 0.05 - th * 0.06 * math.sin(t * math.pi) - 0.04 * u * u  # hangs away from the back, folds at the sides
                    row.append(bm.verts.new((tcx + u * half, y, z)))
                grid.append(row)
            for r in range(rows - 1):
                for k in range(ncol - 1):
                    bm.faces.new((grid[r][k], grid[r][k + 1], grid[r + 1][k + 1], grid[r + 1][k]))
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
            cape = wardrobe._finish(f"{cid}_{kind}_back", col, m, bm, 0.045, 1, offset=0.0)
            made.append((cape, torso_bone))
            for s_ in (-1, 1):  # clasps where it ties at the front of the shoulders
                made.append((sphere(f"{cid}_{kind}_clasp{s_}", th * 0.06, (tcx + s_ * tw * 0.3, thi.y + 0.02, thi.z - th * 0.07), tm, col, segments=14), torso_bone))
        elif kind == "collar" and torso_bone:
            white = c.upper() in ("#FFFFFF", "#F4F4F4", "#F4F1EA") and spec.get("special") != "vampire"
            if white:  # a priest's collar: the white tab at the throat, below the face
                made.append((box(f"{cid}_collar_tab", (tw * 0.16, 0.05, th * 0.1), (tcx, thi.y + 0.015, thi.z - th * 0.08), m, col, 0.015), torso_bone))
            else:  # a tall collar standing behind the head
                made.append((box(f"{cid}_collar_back", (tw * 0.72, 0.05, th * 0.38), (tcx, tlo.y + td * 0.1, thi.z + th * 0.14), m, col, 0.02, rot=(-0.25, 0, 0)), torso_bone))
        for ob, bn in made:
            _attach(ob, arm, bn)


def _shoes(cid, spec, arm, meshes, col):
    """Real shoes on the feet (owner, 2026-12-04, the character pass): a sole, an upper round the foot with a
    rounded toe cap. Trainers with white soles and laces for children, polished leather shoes with a heel for a suit
    or a dress, boots to mid-shin for a uniform or armour. On the foot bone: they walk, kneel and sit with it."""
    import bmesh
    import furniture as F
    items = set(spec.get("wearing") or []) | {it.get("item") for it in spec.get("outfit_items") or []}
    if spec.get("accessory") in ("helmet", "knight-helmet"):
        items.add("uniform")  # a soldier or a knight: boots
    body = spec.get("rig", "")
    kind = "boot" if items & {"uniform", "armor"} else "dress" if items & {"suit", "dress", "robe", "toga"} or "Man" in body or "Woman" in body \
        else "trainer"
    shoe_c = spec["colors"].get("shoes", "#2A2A2E")
    bones = arm.data.bones
    for side, leg_name in (("L", "Left Leg"), ("R", "Right Leg")):
        leg = meshes.get(leg_name)
        bone = f"Foot.{side}" if f"Foot.{side}" in bones else f"Lowerleg.{side}" if f"Lowerleg.{side}" in bones else None
        if not leg or not bone:
            continue
        dg = bpy.context.evaluated_depsgraph_get()
        ev = leg.evaluated_get(dg)
        me = ev.to_mesh()
        pts = [ev.matrix_world @ v.co for v in me.vertices]
        ev.to_mesh_clear()
        z0 = min(p.z for p in pts)
        H = max(p.z for p in pts) - z0
        top = z0 + H * {"boot": 0.36, "dress": 0.16, "trainer": 0.19}[kind]  # over the painted shoe band
        low = [p for p in pts if p.z < top]
        x0, x1 = min(p.x for p in low), max(p.x for p in low)
        y0, y1 = min(p.y for p in low), max(p.y for p in low)
        w, d = x1 - x0, y1 - y0
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        pad, toe = w * 0.03, d * 0.15  # a close fit: a shoe a little round the foot, its toe just past it
        sole_h = H * (0.032 if kind == "trainer" else 0.022)
        upper_m = F.leather(shoe_c) if kind != "trainer" else _shoe_cloth(f"{cid}_shoe", shoe_c)
        if kind == "dress":
            upper_m = F._shader("polish", shoe_c, 0.22, coat=0.8)
        sole_m = F._shader("rubber", "#F2F0EA" if kind == "trainer" else "#1A1614", 0.7)
        parts = []

        def soft(name, c, sz, m_, bev):
            bm = bmesh.new()
            F._cube(bm, (0, 0, 0), sz, bev, 4)
            for f in bm.faces:
                f.smooth = True
            me2 = bpy.data.meshes.new(name)
            bm.to_mesh(me2)
            bm.free()
            me2.materials.append(m_)
            ob = bpy.data.objects.new(name, me2)
            ob.location = c
            col.objects.link(ob)
            parts.append(ob)
            return ob
        n = f"{cid}_shoe{side}"
        soft(f"{n}_sole", (cx, cy + toe / 2, z0 + sole_h / 2), (w + pad * 2.5, d + toe + pad * 2.4, sole_h), sole_m, sole_h * 0.45)
        soft(f"{n}_upper", (cx, cy, z0 + sole_h + (top - z0 - sole_h) / 2), (w + pad * 2, d + pad * 2, top - z0 - sole_h), upper_m, min(w, d) * 0.16)
        cap_h = min(top - z0 - sole_h, H * 0.085)
        soft(f"{n}_toe", (cx, cy + d / 2 + toe / 2 - d * 0.1, z0 + sole_h + cap_h / 2), (w + pad * 1.6, toe + d * 0.2, cap_h), upper_m, min(w, cap_h) * 0.45)
        if kind == "dress":  # a heel under the back
            soft(f"{n}_heel", (cx, cy - d / 2 + d * 0.14, z0 + sole_h * 0.6), (w + pad * 1.6, d * 0.3, sole_h * 1.4), sole_m, sole_h * 0.3)
        if kind == "trainer":  # laces across the top of the foot
            for k in range(3):
                soft(f"{n}_lace{k}", (cx, cy + d / 2 + pad * 1.05, z0 + sole_h + cap_h + (top - z0 - sole_h - cap_h) * (0.25 + 0.25 * k)),
                     (w * 0.5, pad * 0.5, H * 0.008), _shoe_cloth(f"{cid}_lace", "#F4F2EC"), H * 0.003)
        for ob in parts:
            _attach(ob, arm, bone)


def _shoe_cloth(name, c):
    import wardrobe
    return wardrobe.cloth_mat(name, c, rough=0.8)


def _special(cid, spec, meshes):
    """See-through ghosts and shiny robots: changes to the body materials."""
    sp = spec.get("special")
    if sp not in ("ghost", "robot"):
        return
    for part, ob in meshes.items():
        for m in ob.data.materials:
            b = m.node_tree.nodes.get("Principled BSDF") if m and m.use_nodes else None
            if not b:
                continue
            if sp == "ghost":
                b.inputs["Alpha"].default_value = 0.55
                b.inputs["Emission Color"].default_value = rgb("#DDEBFF")
                b.inputs["Emission Strength"].default_value = 0.6
                try:
                    m.surface_render_method = "BLENDED"
                except AttributeError:
                    pass
            else:
                b.inputs["Metallic"].default_value = 0.8
                b.inputs["Roughness"].default_value = 0.3


def build(cid, spec, faces_wanted):
    """Append the rig and dress it. faces_wanted: face names this story uses (plus neutral/blink).
    Built in a small scene of its own, then moved into the video's: measuring the parts (_bounds, the shoes, the hats)
    works the scene out, and in the video's scene that meant every town and crowd already built, about 0.6 s a time
    (2026-12-14, five towns: 16 s an avatar there, 5 s on its own, the same parts)."""
    home = bpy.context.scene
    work = bpy.data.scenes.new(f"_build_{cid}")
    try:
        with bpy.context.temp_override(scene=work, view_layer=work.view_layers[0]):
            av = _build(cid, spec, faces_wanted)
        for col in list(work.collection.children):
            home.collection.children.link(col)
            work.collection.children.unlink(col)
        for ob in list(work.collection.objects):  # (nothing is built loose, but nothing is lost if it is)
            home.collection.objects.link(ob)
            work.collection.objects.unlink(ob)
    finally:
        bpy.data.scenes.remove(work)
    return av


_POOL = {}  # rig name -> rigs loaded before the places were built, waiting to be dressed (preload)


def _load_rig(rig):
    """A fresh copy of one of the owner's rigs (its own armature, meshes and materials), in no scene yet."""
    with bpy.data.libraries.load(os.path.join(ASSETS, "rigs", rig + ".blend"), link=False) as (src, dst):
        dst.collections = [c for c in src.collections if c.endswith("Rig")]
    return dst.collections[0]


def preload(counts):
    """Load the rigs this video will dress now, while the file is still small: loading one looks through the whole
    file, 0.05 s in an empty one and 2 to 3 s once five towns are built (2026-12-14). counts: {rig name: how many},
    at most what will be worn (render.py: the cast; crowd.rigs: the crowds). Each is its own load, as before."""
    for rig, n in counts.items():
        for _ in range(n):
            _POOL.setdefault(rig, []).append(_load_rig(rig))


def release():
    """Remove the preloaded rigs nobody wore (a crowd smaller than its plan's count)."""
    ids = []
    for cols in _POOL.values():
        for col in cols:
            objs = list(col.all_objects)
            ids += [*objs, *{o.data for o in objs if o.data is not None}, *col.children_recursive, col]
    _POOL.clear()
    if ids:
        bpy.data.batch_remove(ids)


def _build(cid, spec, faces_wanted):
    pool = _POOL.get(spec["rig"])
    rig_col = pool.pop(0) if pool else _load_rig(spec["rig"])
    rig_col.name = f"avatar_{cid}"
    bpy.context.scene.collection.children.link(rig_col)
    for ch in rig_col.children:
        ch.hide_render = True
        ch.hide_viewport = True
    arm = next(o for o in rig_col.objects if o.type == "ARMATURE")
    arm.name = f"{cid}_rig"
    bpy.context.view_layer.update()

    # every rig names its parts a little differently ("Man Head.004", "Torso ", "Head.002"): one name per part
    def part_name(n):
        n = n.split(".")[0].strip()
        for pre in ("Man ", "Woman "):
            n = n[len(pre):] if n.startswith(pre) else n
        return n
    meshes = {part_name(o.name): o for o in rig_col.objects if o.type == "MESH" and not o.hide_render}
    head = meshes["Head"]
    lo, hi = _bounds(head)

    names = [n for n in dict.fromkeys(["neutral", "blink", *faces_wanted]) if n in spec["faces"]]
    face_files = [spec["faces"][n] for n in names]
    atlas = _atlas(cid, face_files)
    head_mat, mapping = _head_material(f"{cid}_head", spec, atlas)

    glow_value = glow_color = None
    glows = []
    for part in PARTS:
        ob = meshes.get(part)
        if not ob:
            continue
        ob.name = f"{cid}_{part}"
        if part == "Head":
            m = head_mat
        else:
            # which way is up and which way the front faces in the part's own frame (rigs store some parts turned)
            inv = ob.matrix_world.inverted().to_3x3()
            lu, lf = inv @ mathutils.Vector((0, 0, 1)), inv @ mathutils.Vector((0, 1, 0))
            ua = max(range(3), key=lambda i: abs(lu[i]))
            fa = max((i for i in range(3) if i != ua), key=lambda i: abs(lf[i]))
            # where the wrist, elbow and ankle fall on this part, from the rig's own bones
            plo, phi = _bounds(ob)
            frac = lambda zz: max(0.02, min(0.98, (zz - plo.z) / max(phi.z - plo.z, 1e-4)))
            pcx = (plo.x + phi.x) / 2
            marks = {}
            for seg, key, end in (("Lowerarm", "wrist", "tail"), ("Lowerarm", "elbow", "head"), ("Lowerleg", "ankle", "tail")):
                cands = [arm.data.bones.get(f"{seg}.{s}") for s in ("L", "R")]
                cands = [b for b in cands if b]
                if cands:
                    b = min(cands, key=lambda b: abs((arm.matrix_world @ b.head_local).x - pcx))
                    marks[key] = frac((arm.matrix_world @ (b.tail_local if end == "tail" else b.head_local)).z)
            if "ankle" in marks:  # the shoe starts a little above the ankle joint
                marks["ankle"] = min(0.3, marks["ankle"] + 0.03)
            m, gv, gc = _body_material(f"{cid}_{part}", spec, part, (ua, 1 if lu[ua] > 0 else -1, fa, 1 if lf[fa] > 0 else -1), marks)
            if gv is not None:  # each leg its own material, measured in its own frame (one rig stores the right
                glows.append((gv, gc))  # leg turned: a dress painted one leg red, 2026-12-04); both soles keyed
                if glow_value is None:
                    glow_value, glow_color = gv, gc
        ob.data.materials.clear()
        ob.data.materials.append(m)

    _hair_and_accessory(cid, spec, arm, (lo, hi), rig_col, head,
                        [os.path.join(ASSETS, "faces", "roblox", f + ".png") for f in face_files])
    _outfit(cid, spec, arm, meshes, rig_col)
    if "details" in spec:
        _shoes(cid, spec, arm, meshes, rig_col)
    _special(cid, spec, meshes)
    arm.scale = (spec["scale"],) * 3
    for pb in arm.pose.bones:
        pb.rotation_mode = "XYZ"
    av = Avatar(cid, spec, arm, {n: i for i, n in enumerate(names)}, (lo, hi), glow_value, glow_color, mapping)
    av.glows = glows
    av.mouth = _MOUTH_NODES.get(head_mat.name, {})
    import wardrobe
    for n, f in zip(names, face_files):
        feat = wardrobe.face_features(os.path.join(ASSETS, "faces", "roblox", f + ".png"))
        if feat:
            av.mouth_boxes[n] = feat[0]
            if feat[1] < 1.0 and feat[1] > feat[0][3]:  # between the mouth's top and the eyes' lowest mark
                av.eye_cuts[n] = (feat[0][3] + feat[1]) / 2
    av.key_face("neutral", 1)
    return av
