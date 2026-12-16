"""Renders a story to PNG frames with Blender (Eevee).

blender --background --python src/blender/render.py -- \
    --story templates/example-story.json --timeline templates/example-timeline.json \
    --out jobs/example-scary-photo/frames [--frames 27,78] [--percent 50] [--samples 24] [--save scene.blend]
"""

import argparse
import json
import math
import os
import sys
import time
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402
import spacing  # noqa: E402
import mathutils  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import acting  # noqa: E402
import avatar  # noqa: E402
import bedroom  # noqa: E402
import builder  # noqa: E402
import costume  # noqa: E402
import crowd  # noqa: E402
import places  # noqa: E402
import props  # noqa: E402
import motion  # noqa: E402  (things that move by themselves, a character seen only as a shadow: 2026-12-15)
import covers  # noqa: E402  (covers laid over someone lying in bed: PR 2, 2026-12-15)
from common import ROOT, box, ease, load_json, material, noise, rgb  # noqa: E402

PLACE = bedroom  # the place the current shot is filmed in (places.py or a built location); set per shot in main()
ZERO = Vector((0.0, 0.0, 0.0))


def origin():
    """Where the current place sits in the scene (built locations each have their own spot)."""
    return getattr(PLACE, "O", ZERO)
FPS = 24  # the video's frame rate: main() takes it from timeline.json (24 since the owner's 2026-12-14 choice)
VFOV = math.radians(52)
ASPECT = 1080 / 1920
SAFE_HALF_W, SAFE_HALF_H = 0.82, 0.74  # usable half-extents around the safe-area centre
SHIFT_X, SHIFT_Y = 0.034, -0.10  # lens shift: subjects sit in the caption-free safe area
OFFSTAGE = Vector((0, 300, -200))
GLOW = ["#FF3FD0", "#29E3FF", "#FFE14A", "#7CFF4A"]
SCREEN_PROPS = {"phone"}
WEARABLE = {"light-up-sneakers"}


def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--story", default="templates/example-story.json")
    p.add_argument("--timeline", default="templates/example-timeline.json")
    p.add_argument("--out", default="jobs/example-scary-photo/frames")
    p.add_argument("--frames", default="")
    p.add_argument("--percent", type=int, default=100)
    # 16 looks the same as 24 (mean pixel difference 0.15/255, measured 2026-11-29) and renders ~25% faster
    p.add_argument("--samples", type=int, default=16)
    p.add_argument("--save", default="")
    p.add_argument("--live", action="store_true", help="build in the open Blender session, don't render")
    p.add_argument("--check-only", action="store_true", help="build the scene, run the visual check, don't render")
    p.add_argument("--storyboard", action="store_true", help="build, check, then one small still per shot (no video)")
    p.add_argument("--preview", action="store_true", help="the whole video fast and small: no check, no ray tracing or motion blur")
    p.add_argument("--quality", default="standard", choices=sorted(QUALITY), help="the final render: standard, high (Eevee) or maximum (Cycles)")
    return p.parse_args(argv)


# The final render's quality (overhaul P4, owner 2026-12-04): one choice in Settings. The quick preview and the
# storyboard stay fast whatever is chosen. Standard is what every video had so far.
QUALITY = {
    # owner, 2026-12-15: 4 samples and no motion blur, about 40% less time than Fast (docs/14); a little grain on
    # hands and faces, moving arms sharp
    "fastest": {"engine": "eevee", "samples": 4, "motion_blur": False},
    "fast": {"engine": "eevee", "samples": 8},  # owner, 2026-12-08: "I need around 20 mins per video"
    "standard": {"engine": "eevee", "samples": 16},
    "high": {"engine": "eevee", "samples": 48},
    "maximum": {"engine": "cycles", "samples": 96},
}


def apply_quality(sc, name):
    """Turns the render settings up for the final frames. Returns what it set, for the log."""
    q = QUALITY.get(name, QUALITY["standard"])
    if q["engine"] == "eevee":
        sc.eevee.taa_render_samples = q["samples"]
        if name == "high":  # finer shadows, reflections and bounce light
            rt = sc.eevee.ray_tracing_options
            for attr, val in (("screen_trace_quality", 1.0), ("trace_max_roughness", 0.8)):
                try:
                    setattr(rt, attr, val)
                except (AttributeError, TypeError):
                    pass
            for attr, val in (("shadow_ray_count", 2), ("shadow_step_count", 16), ("fast_gi_resolution", "1"),
                              ("fast_gi_step_count", 16), ("volumetric_tile_size", "2"), ("volumetric_samples", 128)):
                try:
                    setattr(sc.eevee, attr, val)
                except (AttributeError, TypeError):
                    pass
        if q.get("motion_blur") is False:
            sc.render.use_motion_blur = False
            return f"Eevee, {q['samples']} samples, no motion blur"
        return f"Eevee, {q['samples']} samples"
    # maximum: Cycles path tracing, on the graphics card when there is one (OptiX/CUDA on the PC's RTX, Metal on a Mac)
    sc.render.engine = "CYCLES"
    cy = sc.cycles
    device = "CPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for kind in ("OPTIX", "CUDA", "METAL", "HIP", "ONEAPI"):
            try:
                prefs.compute_device_type = kind
            except TypeError:
                continue
            prefs.get_devices()
            gpus = [d for d in prefs.devices if d.type == kind]
            if gpus:
                for d in prefs.devices:
                    d.use = d.type == kind
                device = kind
                break
    except (KeyError, AttributeError):
        pass
    cy.device = "GPU" if device != "CPU" else "CPU"
    cy.samples = q["samples"]
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.02
    cy.use_denoising = True
    cy.denoiser = "OPTIX" if device == "OPTIX" else "OPENIMAGEDENOISE"
    for attr, val in (("denoising_use_gpu", device != "CPU"), ("max_bounces", 8), ("diffuse_bounces", 3), ("glossy_bounces", 3),
                      ("transmission_bounces", 8), ("transparent_max_bounces", 16), ("volume_bounces", 0),
                      ("volume_step_rate", 4.0), ("caustics_reflective", False), ("caustics_refractive", False),
                      ("blur_glossy", 1.0), ("sample_clamp_indirect", 10.0), ("use_light_tree", True)):
        try:
            setattr(cy, attr, val)
        except (AttributeError, TypeError):
            pass
    return f"Cycles on {device}, {q['samples']} samples, denoised"


# ----------------------------------------------------------------------------- story helpers

def flat_shots(story, timeline):
    shots, f = [], 1
    for b in story["beats"]:
        for s in b["shots"]:
            shots.append(dict(s, beat=b["id"], index=len(shots)))
    if len(shots) != len(timeline["shot_seconds"]):
        raise SystemExit(f"timeline has {len(timeline['shot_seconds'])} lengths, story has {len(shots)} shots")
    for s, sec in zip(shots, timeline["shot_seconds"]):
        n = max(1, round(sec * FPS))
        s["f0"], s["n"] = f, n
        f += n
    # where the camera stands and how it moves, shot by shot (stage 05, src/lib/camera.ts): a timeline made before the
    # plan existed has none, and the old alternating angles and slow push in are used
    cams = timeline.get("cameras") or []
    if len(cams) == len(shots):
        for s, c in zip(shots, cams):
            s["camera"] = c
    # the words heard during each shot (stage 05, round 3): the storyboard and the picture check judge a still by these
    said = timeline.get("shot_words") or []
    if len(said) == len(shots):
        for s, w in zip(shots, said):
            s["_words"] = w
    # round 4 (src/lib/plan4.ts): faces that change on the word, and how big the fire is in each shot. A timeline made
    # before round 4 has no plan4, and every shot renders as before
    p4 = timeline.get("plan4") or {}
    try:
        fire = p4.get("fire") or []
        for s in shots:
            k = s["index"]
            if k < len(fire) and isinstance(fire[k], (int, float)):
                s["_fire"] = float(fire[k])
            s["_face_cues"] = [c for c in (p4.get("faces") or []) if c.get("shot") == k]
    except Exception as e:  # a bad plan never stops a render
        print(f"plan4 skipped: {e}", flush=True)
    return shots, f - 1


# ----------------------------------------------------------------------------- props

def _text(name, body, size, loc, mat, parent):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.size = size
    cu.align_x = "RIGHT"
    ob = bpy.data.objects.new(name, cu)
    ob.data.materials.append(mat)
    ob.location = loc
    ob.parent = parent
    bpy.context.scene.collection.objects.link(ob)
    return ob


def _flat(name, w, h, loc, color, parent, emit=0.6, z=0.0):
    m = material(f"photo_{color}", color, 0.9, emission=color, strength=emit)
    ob = box(name, (w, h, 0.004), (loc[0], loc[1], z), m, bpy.context.scene.collection, bevel=0)
    ob.parent = parent
    return ob


def build_phone(name, text, figures, scale=1.0):
    """A phone whose screen shows a 'photo': flat shapes for who's in it, plus a timestamp."""
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    col = bpy.context.scene.collection
    W, H, D = 0.62 * scale, 1.15 * scale, 0.07 * scale
    body = box(f"{name}_body", (W, H, D), (0, 0, 0), material("phone_body", "#20232B", 0.35, metallic=0.3), col, 0.05 * scale)
    body.parent = root
    scr = box(f"{name}_screen", (W * 0.9, H * 0.92, 0.004), (0, 0, D / 2 + 0.002),
              material("phone_screen", "#0E1016", 0.3, emission="#0E1016", strength=0.5), col, 0)
    scr.parent = root
    z = D / 2 + 0.006
    pw, ph = W * 0.82, H * 0.58
    py = H * 0.08
    _flat(f"{name}_wall", pw, ph * 0.7, (0, py + ph * 0.15), "#3E3A28", root, z=z)
    _flat(f"{name}_floor", pw, ph * 0.3, (0, py - ph * 0.35), "#2A1E15", root, z=z)
    z2 = z + 0.003
    sleepers = [f for f in figures if f[1] == "sleep" and f[0]["kind"] == "kid"]
    monsters = [f for f in figures if f[0]["kind"] == "monster"]
    alone = not sleepers
    for a, _ in monsters:
        s = 0.45 if alone else 1.0
        base = py - ph * (0.38 if alone else 0.18)
        bw, bh, hs = pw * 0.2 * s, ph * 0.5 * s, pw * 0.24 * s
        _flat(f"{name}_mbody", bw, bh, (0, base + bh / 2), "#0B0B10", root, emit=0.0, z=z2)
        _flat(f"{name}_mhead", hs, hs, (0, base + bh + hs / 2), "#0B0B10", root, emit=0.0, z=z2)
        for sx in (-1, 1):
            _flat(f"{name}_meye{sx}", hs * 0.2, hs * 0.13, (sx * hs * 0.22, base + bh + hs * 0.62), "#FF2A2A", root, emit=6, z=z2 + 0.002)
        _flat(f"{name}_mgrin", hs * 0.62, hs * 0.16, (0, base + bh + hs * 0.28), "#FFFFFF", root, emit=2, z=z2 + 0.002)
        if alone:  # waving arm
            arm = _flat(f"{name}_marm", bw * 0.3, bh * 0.55, (bw * 0.75, base + bh * 1.1), "#0B0B10", root, emit=0.0, z=z2)
            arm.rotation_euler.z = -0.6
    for i, (a, _) in enumerate(sleepers):
        sx = -1 if i == 0 else 1
        bx, by = sx * pw * 0.3, py - ph * 0.22
        _flat(f"{name}_bed{i}", pw * 0.36, ph * 0.14, (bx, by), "#6E4428", root, emit=0.3, z=z2 + 0.004)
        _flat(f"{name}_blanket{i}", pw * 0.26, ph * 0.08, (bx + sx * -0.0 + pw * 0.04, by + ph * 0.09),
              "#C8323A" if i == 0 else "#3A63C8", root, emit=0.4, z=z2 + 0.006)
        _flat(f"{name}_kid{i}", pw * 0.11, pw * 0.11, (bx - pw * 0.12, by + ph * 0.11), a["colors"]["skin"], root, emit=0.4, z=z2 + 0.006)
    if text:
        t = _text(f"{name}_time", text, H * 0.085, (pw / 2 - 0.02 * scale, py - ph * 0.45, z2 + 0.01),
                  material("photo_time", "#FFE14A", 0.5, emission="#FFE14A", strength=3), root)
    hdr = _text(f"{name}_hdr", "Photos", H * 0.06, (-pw / 2 + 0.25 * scale, H * 0.4, z),
                material("photo_hdr", "#FFFFFF", 0.5, emission="#FFFFFF", strength=2), root)
    hdr.data.align_x = "LEFT"
    hdr.location.x = -pw / 2
    light = bpy.data.lights.new(f"{name}_glow", "POINT")
    light.energy = 25 * scale
    light.color = rgb("#AFC4FF")[:3]
    lo = bpy.data.objects.new(f"{name}_glow", light)
    lo.location = (0, 0, 0.6 * scale)
    lo.parent = root
    bpy.context.scene.collection.objects.link(lo)
    return root


def build_sneakers(name):
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    col = bpy.context.scene.collection
    white = material("sneaker_white", "#F7F7F7", 0.45)
    sole = material("sneaker_sole", "#FF3FD0", 0.4, emission="#FF3FD0", strength=6)
    for i, x in enumerate((-0.42, 0.42)):
        g = bpy.data.objects.new(f"{name}_{i}", None)
        col.objects.link(g)
        g.parent = root
        g.location = (x, i * 0.15, 0)
        g.rotation_euler.z = 0.12 if i else -0.08
        for part in (
            box(f"{name}_{i}_body", (0.6, 1.25, 0.45), (0, 0, 0.32), white, col, 0.12),
            box(f"{name}_{i}_top", (0.52, 0.55, 0.35), (0, -0.3, 0.68), white, col, 0.1),
            box(f"{name}_{i}_heel", (0.3, 0.1, 0.3), (0, -0.62, 0.8), material("sneaker_red", "#E8433B", 0.5), col, 0.04),
            box(f"{name}_{i}_toe", (0.62, 0.3, 0.26), (0, 0.5, 0.25), material("sneaker_blue", "#3BA3E8", 0.5), col, 0.08),
            box(f"{name}_{i}_sole", (0.64, 1.28, 0.13), (0, 0, 0.065), sole, col, 0.04),
        ):
            part.parent = g
        for k in range(3):
            lace = box(f"{name}_{i}_lace{k}", (0.36, 0.06, 0.04), (0, 0.05 + k * 0.18, 0.56), material("lace", "#2B2F3A"), col, 0.01)
            lace.parent = g
    ld = bpy.data.lights.new(f"{name}_glow", "POINT")
    ld.energy = 60
    lo = bpy.data.objects.new(f"{name}_glow", ld)
    lo.location = (0, 0.6, 0.5)
    lo.parent = root
    col.objects.link(lo)
    return root, sole, ld


def face_anchors(sc, shots, avatars, kinds):
    """Where each comedic shot's focus face sits on screen (0..1, y up), for the 2D effects."""
    from bpy_extras.object_utils import world_to_camera_view
    import post
    out = {}
    for i, shot in enumerate(shots):
        if shot.get("effect") not in post.COMEDY:
            continue
        inf = [c for c in shot["in_frame"] if c in avatars]
        who = shot.get("focus") if shot.get("focus") in inf else next((c for c in inf if kinds.get(c) == "kid"), inf[0] if inf else None)
        if not who:
            continue
        sc.frame_set(shot["f0"] + shot["n"] // 2)
        arm = avatars[who].arm
        head = arm.matrix_world @ arm.pose.bones["Head"].head
        top = arm.matrix_world @ arm.pose.bones["Head Stretcher"].head if "Head Stretcher" in arm.pose.bones else head
        co = world_to_camera_view(sc, sc.camera, head.lerp(top, 0.5))
        if co.z > 0:
            out[i] = (min(max(co.x, 0.05), 0.95), min(max(co.y, 0.05), 0.95))
    return out


def bloom(sc):
    """A soft glow round lamps, screens and the sneakers' soles (compositor Glare, Bloom)."""
    ng = bpy.data.node_groups.new("finish", "CompositorNodeTree")
    rl = ng.nodes.new("CompositorNodeRLayers")
    gl = ng.nodes.new("CompositorNodeGlare")
    for name, val in (("Type", "Bloom"), ("Quality", "High"), ("Threshold", 1.2), ("Strength", 0.35), ("Size", 0.6)):
        try:
            gl.inputs[name].default_value = val
        except (KeyError, TypeError, AttributeError):
            pass
    out = ng.nodes.new("NodeGroupOutput")
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    ng.links.new(rl.outputs["Image"], gl.inputs["Image"])
    ng.links.new(gl.outputs["Image"], out.inputs[0])
    sc.compositing_node_group = ng
    sc.render.use_compositing = True


def surface_z(x, y, col_name=None, top=30.0):
    """Height of the highest set surface under (x, y): props rest on it instead of sinking in."""
    best = 0.0
    dg = bpy.context.evaluated_depsgraph_get()
    col = bpy.data.collections.get(col_name or getattr(PLACE, "COLLECTION", "set_bedroom"))
    for ob in (col.all_objects if col else []):
        if ob.type != "MESH":
            continue
        inv = ob.matrix_world.inverted()
        o = inv @ Vector((x, y, top))
        d = (inv.to_3x3() @ Vector((0, 0, -1))).normalized()
        hit, loc, _n, _i = ob.evaluated_get(dg).ray_cast(o, d)
        if hit:
            z = (ob.matrix_world @ loc).z
            if z < top - 0.01:
                best = max(best, z)
    return best


def rest_on_set(root, spot):
    """Place a prop group so its lowest point sits on the surface under each part (no sinking, no floating)."""
    root.location, root.rotation_euler = spot["loc"], spot["rot"]
    bpy.context.view_layer.update()
    low, need = 1e9, -1e9
    for ob in root.children_recursive:
        if ob.type != "MESH":
            continue
        for c in ob.bound_box:
            p = ob.matrix_world @ Vector(c)
            low = min(low, p.z)
            need = max(need, surface_z(p.x, p.y, top=p.z + 5))
    root.location.z += need - low + 0.002


def key_visible(ob, frame, on):
    ob.scale = (1, 1, 1) if on else (0.0001, 0.0001, 0.0001)
    ob.keyframe_insert("scale", frame=frame)
    # a hidden prop's glow must go dark too (a shrunken light still shines: it left bright spots on the rug and blankets)
    for ch in ob.children_recursive:
        if ch.type == "LIGHT":
            base = ch.data.get("on_energy")
            if base is None:
                ch.data["on_energy"] = base = ch.data.energy
            ch.data.energy = base if on else 0.0
            ch.data.keyframe_insert("energy", frame=frame)
            fc = ch.data.animation_data and ch.data.animation_data.action
            for curve in (_fcurves(fc) if fc else []):
                if curve.data_path == "energy":
                    for kp in curve.keyframe_points:
                        kp.interpolation = "CONSTANT"


# ----------------------------------------------------------------------------- staging

def rig_height(av):
    return av.head_box[1].z


def hip_height(av):
    return av.arm.data.bones["Upperleg.L"].head_local.z


_UNDER = {}


_HALF = {}


def half_width(av):
    """Half a character's width at rest, arms included (rig units, unscaled), measured once on its own meshes."""
    arm = av.arm
    if arm.name not in _HALF:
        inv = arm.matrix_world.inverted()
        xs = [abs((inv @ o.matrix_world @ Vector(c)).x) for o in arm.children if o.type == "MESH" and not o.hide_render for c in o.bound_box]
        _HALF[arm.name] = max(xs) if xs else 1.2
    return _HALF[arm.name]


def thigh_under(av):
    """How far below the hip joint a seated character's thighs reach (rig units, unscaled), measured once on its own
    legs posed seated: the world-scale audit (2026-12-07) found sitters hovering 10 cm above every cushion because a
    fixed 0.25 m was used. 0.156 m on the standard man; thicker trousers or a robe reach a little lower."""
    arm = av.arm
    if arm.name in _UNDER:
        return _UNDER[arm.name]
    legs = [b for b in ("Upperleg.L", "Upperleg.R", "Lowerleg.L", "Lowerleg.R") if b in arm.pose.bones]
    saved = {b: (arm.pose.bones[b].rotation_mode, arm.pose.bones[b].rotation_euler.copy()) for b in legs}
    pose = acting.base_pose("chair", False)
    for b in legs:
        pb = arm.pose.bones[b]
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = tuple(math.radians(v) for v in pose.get(b, (0, 0, 0)))
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    hip = (arm.matrix_world @ arm.pose.bones["Upperleg.L"].head).z
    low = None
    for o in arm.children:
        if o.type != "MESH" or not o.vertex_groups or o.hide_render:
            continue
        names = {g.index: g.name for g in o.vertex_groups}
        e = o.evaluated_get(dg)
        me = e.to_mesh()
        for v, ov in zip(me.vertices, o.data.vertices):
            if ov.groups and names.get(max(ov.groups, key=lambda g: g.weight).group, "").startswith(("Upperleg", "Lowertorso", "Hips")):
                z = (e.matrix_world @ v.co).z
                low = z if low is None else min(low, z)
        e.to_mesh_clear()
    for b, (mode, rot) in saved.items():
        arm.pose.bones[b].rotation_mode = mode
        arm.pose.bones[b].rotation_euler = rot
    bpy.context.view_layer.update()
    k = max(1e-6, arm.matrix_world.to_scale().z)
    _UNDER[arm.name] = (hip - low) / k if low is not None else 0.7
    return _UNDER[arm.name]


def stage(story, shot, avatars, kinds):
    """World placement for each in-frame character: {id: (location, rotation_z, lying)}."""
    kids = [c["id"] for c in story["characters"] if kinds[c["id"]] == "kid"]
    poses = shot.get("poses", {})
    inframe = shot["in_frame"]
    monster = next((i for i in inframe if kinds[i] == "monster"), None)
    standing = [i for i in inframe if kinds[i] == "kid" and poses.get(i, "idle") not in ("sit", "sleep")]
    confront = bool(monster and standing)
    out, n_stand, n_seat = {}, 0, 0
    upright = [i for i in inframe if kinds[i] != "monster" and poses.get(i, "idle") not in ("sit", "sleep")]
    pair_up = shot.get("shot") in ("two-shot", "over-shoulder") and len(upright) == 2 and not confront and hasattr(PLACE, "things")
    O = origin()
    # everyone takes their place in the cast's order, whatever order the shot lists them in: the stand slots alternate
    # sides, so a shot listing "samuel, thomas" put them the other way round from the two-shot before it (the facts video:
    # the check's two "swap sides of the screen" warnings, the camera crossing the line at a cut)
    cast_at = {c["id"]: k for k, c in enumerate(story["characters"])}
    for cid in sorted(inframe, key=lambda i: cast_at.get(i, 99)):
        av = avatars[cid]
        s = av.spec["scale"]
        pose = poses.get(cid, "idle")
        if kinds[cid] == "monster":
            x, y = PLACE.CONFRONT["monster"] if confront else PLACE.LURK
            rz = 0.0
            target = next((i for i in inframe if kinds[i] == "kid" and poses.get(i) == "sleep"), None)
            if shot.get("actions", {}).get(cid) == "reach" and target and PLACE.BEDS:
                bed = PLACE.BEDS[kids.index(target) % len(PLACE.BEDS)]
                rz = math.atan2(-(bed["x"] - x), (bed["head_y"] + 1.5) - y) * 0.6
            if confront:
                kx, ky = PLACE.CONFRONT["kid"]
                # reaching and leaning carry the monster forward: start it further back so it never ends up inside the kid
                push = {"reach": 2.6, "lean-in": 2.4}.get(shot.get("actions", {}).get(cid), 0.0)
                if push:
                    d = Vector((x - kx, y - ky)).normalized()
                    x, y = x + d.x * push, y + d.y * push
                rz = math.atan2(-(kx - x), ky - y) * 0.5
            out[cid] = (O + Vector((x, y, 0)), rz, False)
            continue
        bed = PLACE.BEDS[kids.index(cid) % len(PLACE.BEDS)] if PLACE.BEDS else None
        seats = getattr(PLACE, "SEATS", [])
        if pose == "sit" and seats and (bed is None or bed.get("world")):  # a chair, a bench, a throne in a built place
            seat = seats[n_seat % len(seats)]
            n_seat += 1
            # hips far enough back that the bent knees clear the seat's front edge, whatever the leg length
            thigh = av.arm.data.bones["Upperleg.L"].length * s
            local_y = seat["front"] + 0.7 * s - thigh  # knees 25 cm past the edge: the thick calves clear it (visual check)
            c, sn = math.cos(seat["rz"]), math.sin(seat["rz"])
            x = seat["x"] + seat["sx"] * c - local_y * sn
            y = seat["y"] + seat["sx"] * sn + local_y * c
            z = seat["top"] + thigh_under(av) * s + 0.03 - hip_height(av) * s  # thighs on the cushion (1 cm over it)
            out[cid] = (Vector((x, y, z)), seat["rz"], False)
            continue
        if pose in ("sleep", "sit") and bed is None:
            pose = "idle"  # no bed here (a canyon, a cave): everyone stands
        # a bed may be turned (a built room): its head end at (x, head_y), the sleeper's feet toward its foot end
        brz = bed.get("rz", 0.0) if bed else 0.0
        to_foot = Vector((-math.sin(brz), math.cos(brz), 0.0))
        if pose == "sleep":
            at = Vector((bed["x"], bed["head_y"], 0.0)) + to_foot * (0.35 + rig_height(av) * s)
            # lying on the mattress, under the covers (covers.py lays them over the body): the back on the mattress's
            # top, not on the bed's top surface (that was its covers: the body lay 0.16 studs over them, PR 2)
            out[cid] = (Vector((at.x, at.y, covers.mattress_top(PLACE, bed) + covers.back_depth(av) * s + 0.02)), brz, True)
            shot.setdefault("_beds", {})[cid] = bed
        elif pose == "sit":
            z = bed["top"] + 0.4 * s - hip_height(av) * s
            at = Vector((bed["x"], bed["head_y"], 0.0)) + to_foot * 1.85
            out[cid] = (Vector((at.x, at.y, z)), brz, False)
        else:
            if (shot.get("actions") or {}).get(cid) == "glide":  # a ghost comes out of the depth (between the shelves)
                x, y = PLACE.LURK
                rz = 0.0
            elif confront and cid == standing[0]:
                x, y = PLACE.CONFRONT["kid"]
                mx, my = PLACE.CONFRONT["monster"]
                rz = math.atan2(-(mx - x), my - y) * 0.45
            elif pair_up:  # a two-shot or an over-the-shoulder: the two stand close enough to share a waist-up frame
                # ...but never into each other: apart by their own widths (arms included), more if either gestures
                pair = [i for i in inframe if i in upright][:2]
                widths = sum(half_width(avatars[i]) * avatars[i].spec["scale"] for i in pair)
                moving = sum(1 for i in pair if (shot.get("actions") or {}).get(i))  # room for each one who gestures
                half = max(1.95, (widths + 0.45 + 0.8 * moving) / 2)
                # each keeps their side of the screen whatever order the shot lists them in (the 180-degree rule:
                # check.py warned when a pair swapped sides at a cut): sides follow the cast's own order
                cast = [c["id"] for c in story["characters"]]
                side = sorted(pair, key=lambda i: cast.index(i) if i in cast else 99).index(cid) if cid in pair else n_stand % 2
                x, y = ((half, -0.9), (-half, -0.6))[side]
                n_stand += 1
                rz = 0.45 if x > 0 else -0.45
            else:
                x, y = PLACE.STAND[n_stand % len(PLACE.STAND)]
                n_stand += 1
                rz = 0.3 if x > 0 else -0.3
            out[cid] = (O + Vector((x, y, 0)), rz, False)
    if shot.get("shot") == "over-shoulder":  # the two face each other (a little open to the camera)
        pair = [c for c in inframe if c in out and not out[c][2] and poses.get(c, "idle") not in ("sit", "sleep")][:2]
        if len(pair) == 2:
            (pa, _ra, la), (pb, _rb, lb) = out[pair[0]], out[pair[1]]
            for me, here, there, lying in ((pair[0], pa, pb, la), (pair[1], pb, pa, lb)):
                d = there - here
                out[me] = (here, math.atan2(-d.x, d.y) * 0.8, lying)
    return out


# ----------------------------------------------------------------------------- spacing (round 5, 2026-12-12)
def hidden_names():
    """The objects in a collection left out of the render: for every object at once, what
    any(c.hide_render for c in o.users_collection) says of one. (users_collection lists every collection's objects
    each time it is read: 2.6 ms an object in a five-town video, 41 s of its build, 2026-12-14.)"""
    return {o.name for c in bpy.data.collections if c.hide_render for o in c.objects}


def _body_bvh(av, dg, hidden=None):
    """One world-space ray index of everything a character shows (body, clothes, hair, what they hold): the same
    parts check.py tests for two characters passing through each other. Returns (index, vertices, faces).
    hidden: hidden_names(), when the caller asks for many."""
    import numpy as np
    from mathutils.bvhtree import BVHTree
    col = _AV_COL.get(av.arm.name)
    if col is None:
        col = _AV_COL[av.arm.name] = av.arm.users_collection[0]
    if hidden is None:
        hidden = hidden_names()
    verts, polys = [], []
    for o in col.all_objects:
        if o.type != "MESH" or o.hide_render or o.name.startswith("fx_") or o.name in hidden:
            continue
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        nv, nl, npl = len(me.vertices), len(me.loops), len(me.polygons)
        if nv:
            m = np.array(ev.matrix_world, dtype=np.float64)
            co = np.empty(nv * 3, dtype=np.float32)
            me.vertices.foreach_get("co", co)
            base = len(verts)
            verts += (co.reshape(-1, 3).astype(np.float64) @ m[:3, :3].T + m[:3, 3]).tolist()
            if npl:
                vi = np.empty(nl, dtype=np.int64)
                me.loops.foreach_get("vertex_index", vi)
                st = np.empty(npl, dtype=np.int64)
                me.polygons.foreach_get("loop_start", st)
                polys += [tuple(p) for p in np.split(vi + base, st[1:])]
        ev.to_mesh_clear()
    if not polys:
        return None, verts, polys
    return BVHTree.FromPolygons(verts, polys), verts, polys


_AV_COL = {}  # a character's rig -> its own collection (users_collection, once)


def _shift_keys(arm, f0, n, shift, room):
    """Move a character's location keys in frames f0..f0+n-1 by shift (x, y), kept inside the room."""
    action = arm.animation_data.action if arm.animation_data else None
    if action is None:
        return
    curves = {fc.array_index: fc for fc in _fcurves(action) if fc.data_path == "location" and fc.array_index in (0, 1)}
    if 0 not in curves or 1 not in curves:
        return
    xs = {round(kp.co.x): kp for kp in curves[0].keyframe_points if f0 <= kp.co.x <= f0 + n - 1}
    ys = {round(kp.co.x): kp for kp in curves[1].keyframe_points if f0 <= kp.co.x <= f0 + n - 1}
    clearance = 1.9 * abs(arm.scale.x)
    for f in xs.keys() & ys.keys():
        kx, ky = xs[f], ys[f]
        nx, ny = kx.co.y + shift[0], ky.co.y + shift[1]
        if room is not None:
            nx, ny = spacing.clamp_room(nx, ny, room, clearance)
        for kp, new in ((kx, nx), (ky, ny)):
            dv = new - kp.co.y
            kp.co.y = new
            kp.handle_left.y += dv
            kp.handle_right.y += dv
    for fc in curves.values():
        fc.update()


def separate_characters(sc, shots, avatars, where):
    """Two characters never pass through each other (the 2026-12-12 run: two knights, sword and shield and arms
    crossing, in four shots, and the picture check stopped the render). For every shot with two or more people in it,
    at frames through the shot, the parts that cross are found and the two are moved apart along the line between
    them, a little past touching; someone seated or lying stays put and the other moves. Everything after this (thrown
    things, cameras) works from the moved positions."""
    dg = bpy.context.evaluated_depsgraph_get()
    hidden = hidden_names()
    moved = []
    for shot in shots:
        f0, n = shot["f0"], shot["n"]
        ids = [i for i in shot.get("in_frame", []) if i in avatars]
        if len(ids) < 2 or (shot.get("shot") == "insert-prop" and shot.get("prop") in SCREEN_PROPS):
            continue
        L = where[shot["index"]]
        R = getattr(L, "ROOM", None)
        Oo = getattr(L, "O", ZERO)
        room = (Oo.x, Oo.y, R["x"], R["y_back"]) if R else None
        poses = shot.get("poses") or {}
        moves = {i: poses.get(i, "idle") not in ("sit", "sleep") for i in ids}
        frames = sorted(set(range(f0, f0 + n, 4)) | {f0 + n - 1})
        total = {i: (0.0, 0.0) for i in ids}
        for _round in range(spacing.ROUNDS):
            pushed = False
            for f in frames:
                sc.frame_set(f)
                dg = bpy.context.evaluated_depsgraph_get()
                bodies = {i: _body_bvh(avatars[i], dg, hidden) for i in ids}
                for a_i in range(len(ids)):
                    for b_i in range(a_i + 1, len(ids)):
                        a, b = ids[a_i], ids[b_i]
                        (ba, va, pa), (bb, vb, pb) = bodies[a], bodies[b]
                        if ba is None or bb is None:
                            continue
                        pairs = ba.overlap(bb)
                        if not pairs:
                            continue
                        arm_a, arm_b = avatars[a].arm, avatars[b].arm
                        d = spacing.apart_dir(arm_a.matrix_world.translation, arm_b.matrix_world.translation, arm_a.rotation_euler.z)
                        pts_a = [va[v] for pi in {i for i, _ in pairs} for v in pa[pi]]
                        pts_b = [vb[v] for pj in {j for _, j in pairs} for v in pb[pj]]
                        depth = spacing.overlap_depth(d, pts_a, pts_b)
                        share_a, share_b = spacing.split(depth, moves[a], moves[b])
                        if share_a + share_b <= 0:
                            continue
                        for cid, dd, amt in ((a, (-d[0], -d[1]), share_a), (b, d, share_b)):
                            if amt > 0:
                                before = total[cid]
                                total[cid] = spacing.add_shift(before, dd, amt)
                                step = (total[cid][0] - before[0], total[cid][1] - before[1])
                                _shift_keys(avatars[cid].arm, f0, n, step, room)
                        pushed = True  # (the rest of this frame works from the old positions; the next round looks again)
            if not pushed:
                break
        for cid, (x, y) in total.items():
            if x or y:
                moved.append(f"{cid} {math.hypot(x, y) / 2.78:.2f} m in shot {shot['index']}")
    if moved:
        print("SPACING moved apart so nobody passes through anyone: " + "; ".join(moved))
    return moved


# ----------------------------------------------------------------------------- walking (owner, 2026-11-30)

def _ang(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


DOOR_EVENTS = []  # (door, opens from, fully open at): seconds from the start of the shot plan_move just planned


def open_door(door, f0, a, b):
    """Swings a door open (builder._doorways) between a and b seconds into the shot that starts at frame f0; a = b = 0:
    open from the shot's first frame. It stays open (a door someone left by is still open in the next shot)."""
    h = door["hinge"]
    if door.get("open_from") is not None:
        return False  # already open
    fa, fb = f0 + int(round(a * FPS)), f0 + int(round(b * FPS))
    if fb <= fa:  # open from the shot's first frame: shut until the frame before (if there is one)
        fa, fb = f0 - 1, f0
    if fa >= 1:
        h.rotation_euler.z = 0.0
        h.keyframe_insert("rotation_euler", index=2, frame=1)
        h.keyframe_insert("rotation_euler", index=2, frame=fa)
    h.rotation_euler.z = builder.DOOR_OPEN
    h.keyframe_insert("rotation_euler", index=2, frame=max(1, fb))
    door["open_from"] = fa
    return True


def plan_move(action, cid, loc, rz, others, n, scale, direction=None):
    """A path for a movement action (acting.MOVES), frame by frame: [(position, facing, stride amount, phase)].
    Paths stay inside the place, keep clear of the other characters and of the set's objects, and the feet never
    slide (the walk cycle follows the distance covered). None when there is no clean way to do it."""
    kind, speed = acting.MOVES[action]
    O = origin()
    dur = n / FPS
    run = speed > 5
    stride = (2.0 if run else 1.3) * scale
    obstacles = getattr(PLACE, "OBSTACLES", None)
    W = PLACE.ROOM["x"] - 1.5
    if obstacles is None:  # a ready-made place: its beds are in the way, and walkers stay on the open stage
        obstacles = [((0 if b.get("world") else O.x) + b["x"] - math.sin(b.get("rz", 0.0)) * k, (0 if b.get("world") else O.y) + b["head_y"] + math.cos(b.get("rz", 0.0)) * k, 2.5)
                     for b in PLACE.BEDS for k in (1.5, 3.5, 5.5)]
        W = min(W, 7.0)

    def clear(pts, y_min=None):
        # y_min: how far back a path may go (a street's own front door stands behind the stage's back edge)
        lim = PLACE.ROOM["y_back"] + 1.8 if y_min is None else y_min
        for p in pts:
            if abs(p.x - O.x) > W or p.y - O.y < lim:
                return False
            if any((p.xy - q.xy).length < 2.7 * scale for q in others):
                return False
            if any(math.hypot(p.x - ox, p.y - oy) < r + 1.3 * scale for ox, oy, r in obstacles):
                return False
        return True

    def sample(poly, step=0.25):
        out = []
        for a, b in zip(poly, poly[1:]):
            k = max(1, int((b - a).length / step))
            out += [a.lerp(b, j / k) for j in range(k)]
        return out + [poly[-1]]

    def length(poly):
        return sum((b - a).length for a, b in zip(poly, poly[1:]))

    def along(poly, d):  # point and direction at distance d along a polyline
        for a, b in zip(poly, poly[1:]):
            seg = (b - a).length
            if d <= seg or b is poly[-1]:
                u = min(1.0, d / seg) if seg > 1e-6 else 1.0
                return a.lerp(b, u), (b - a).normalized() if seg > 1e-6 else Vector((0, 1, 0))
            d -= seg
        return poly[-1], Vector((0, 1, 0))

    def face(v):
        return math.atan2(-v.x, v.y)

    side = 1 if loc.x - O.x >= 0 else -1
    # screen left is +x (the camera looks down -y): "left"/"right" pick the side, "away"/"toward" go into the depth
    if direction == "left":
        side = 1
    elif direction == "right":
        side = -1
    poly = None
    d0, start = 0.0, None  # how far along the path the shot starts; when the walking starts (s)
    # through a door, when the room has one they can use (builder._doorways): from the hall behind it to their mark,
    # or from their mark out through it (a side wall's door only for someone going that way)
    doors = [dr for dr in (getattr(PLACE, "DOORS", None) or []) if kind in ("in", "out") and direction != "toward"
             and not (dr["wall"] == "left" and direction == "left") and not (dr["wall"] == "right" and direction == "right")
             # a street's own building (builder._street_door): coming out of it, or walking into it, never running away
             # into it or into its flames, and not when the plan sends them off to a side
             and not (dr.get("street") and (direction in ("left", "right") or (kind == "out" and (action != "walk-out" or dr.get("burning")))))]
    best = None
    for dr in doors:
        hall, sill, front = (Vector((p_.x, p_.y, loc.z)) for p_ in (dr["hall"], dr["sill"], dr["front"]))
        if any((p.xy - q.xy).length < 2.7 * scale for p in sample([sill, front]) for q in others):
            continue
        across = (loc - front).normalized().cross(Vector((0, 0, 1)))
        # a street's front door is across the junction, behind the stage's back edge (y_back, 1.5 m off the fronts):
        # its own approach may go back to the step in front of it (the door test, 2026-12-09: with the room's limit no
        # path ever reached it, and everyone walked in from the side past a shut door)
        y_min = min(front.y, sill.y) - O.y - 0.3 if dr.get("street") else None
        for off in (0.0, 2.8, -2.8, 4.2, -4.2):  # straight to their mark, else round whoever stands in the way
            way = [front, front.lerp(loc, 0.5) + across * off, loc] if off else [front, loc]
            if clear([p for p in sample(way) if (p.xy - loc.xy).length > 0.6], y_min):
                cand = [hall, sill, *way]
                if best is None or length(cand) < length(best[1]):
                    best = (dr, cand)
                break
    if best:
        dr, cand = best
        poly = cand if kind == "in" else list(reversed(cand))
        total = length(poly)
        if kind == "in" and action == "sneak-in":
            # creeping in (docs/14, "sneaks through the oak doors"): the door opens and they come through it, however far
            # into the room the shot lets them get
            d0, start = 0.0, 0.7
            DOOR_EVENTS.append((dr, 0.0, 0.8))
        elif kind == "in":
            # the door swings open first, then they come through it; on a short shot (or a far door) they're already on
            # their way in from it, the door open behind them
            d0 = max(0.0, total - speed * (dur - 0.4 - 0.35))
            if d0 > 0:
                d0, start = max(0.0, total - speed * (dur - 0.4)), 0.0
                DOOR_EVENTS.append((dr, 0.0, 0.0))
            else:
                start = 0.35
                DOOR_EVENTS.append((dr, 0.0, 0.6))
        else:
            start = 0.3
            at = start + length(poly[:-1]) / speed - 0.6  # to the doorway (all but the hall): open well before they reach it
            if at - 0.8 < dur - 0.1:  # they get there in this shot (else they're on their way to it as it ends)
                DOOR_EVENTS.append((dr, max(0.0, at - 0.8), max(0.6, at)))
    elif (kind, direction) in (("out", "away"), ("in", "toward")):
        # straight into the distance (leaving, escaping, vanishing) or out of it toward the camera; as far as the time allows
        budget = speed * max(0.5, dur - 0.3)
        for dist in (budget, budget * 0.8, budget * 0.6, 9.0, 6.0, 4.0):
            for off in (0.0, -2.5, 2.5, -4.5, 4.5):
                far = loc + Vector((off, -dist, 0))
                cand = [loc, loc + Vector((off * 0.3, -1.2, 0)), far] if off else [loc, far]
                if clear([p for p in sample(cand) if (p.xy - loc.xy).length > 0.6]):
                    poly = cand if kind == "out" else list(reversed(cand))
                    break
            if poly:
                break
    elif kind in ("in", "out"):
        budget = speed * dur * 0.72
        for dist in (9.0, 7.5, 6.0, 4.5, 3.2, 2.2):
            for off in (0.0, -2.6, 2.6, -4.0, 4.0):  # the far lane first: walkers don't charge at the camera
                S = loc + Vector((side * dist, off, 0))
                cand = [S, loc] if off == 0 else [S, loc + Vector((side * 1.3, off, 0)), loc]
                if length(cand) <= budget and clear(sample(cand)[:-3]):
                    poly = cand if kind == "in" else list(reversed(cand))
                    break
            if poly:
                break
    elif kind == "across":
        D0 = max(2.5, min(9.0, speed * dur * 0.45))
        dir_ = {"left": 1, "right": -1}.get(direction, 1 if (stable(cid) & 1) else -1)
        # through their own spot first, then through the open middle of the stage; shorter if the set is crowded
        mid = Vector((O.x, loc.y, loc.z))
        for D in (D0, D0 * 0.7, 2.5):
            for base in (loc, mid):
                for off in (0.0, 2.6, -2.6):
                    cand = [base + Vector((-dir_ * D, off, 0)), base + Vector((dir_ * D, off, 0))]
                    if clear([p for p in sample(cand) if (p.xy - loc.xy).length > 0.5]):
                        poly = cand
                        break
                if poly:
                    break
            if poly:
                break
    elif kind == "forward":
        cand = [loc - Vector((0, 2.4, 0)), loc]
        if clear(sample(cand)[:-3]):
            poly = cand
    elif kind == "glide":  # out of the depth toward whoever is there (else toward the camera), stopping short of them
        goal = min(others, key=lambda q: (q - loc).length) if others else loc + Vector((0, speed * dur, 0))
        to = goal - loc
        to.z = 0.0
        for keep in (3.2, 4.2, 5.5):
            far = min(speed * max(0.5, dur - 0.4), max(0.0, to.length - keep))
            if far < 0.6:
                continue
            cand = [loc, loc + to.normalized() * far]
            if clear([p for p in sample(cand) if (p.xy - loc.xy).length > 0.6]):
                poly = cand
                break
        if poly is None:  # out of a library's walkway (the Blackwood storyboard): straight out along it first, toward the camera
            for far in (speed * max(0.5, dur - 0.4), speed * max(0.5, dur - 0.4) * 0.6):
                cand = [loc, loc + Vector((0.0, far, 0.0))]
                if clear([p for p in sample(cand) if (p.xy - loc.xy).length > 0.6]):
                    poly = cand
                    break
    out = []
    if kind == "turn":
        for i in range(n):
            sec = i / FPS
            u = min(1.0, max(0.0, (sec - dur * 0.25) / 0.5))
            out.append((loc.copy(), rz + math.pi * ease(u), 0.35 * math.sin(math.pi * u), u * math.pi * 2))
        return out
    if kind == "pace":
        amp = 1.3
        pts = [loc + Vector((amp * s_, 0, 0)) for s_ in (-1, 1)]
        if not clear(pts):
            return None
        dist, last = 0.0, loc.copy()
        for i in range(n):
            sec = i / FPS
            x = amp * math.sin(2 * math.pi * sec / 3.0)
            vx = math.cos(2 * math.pi * sec / 3.0)
            p = loc + Vector((x, 0, 0))
            dist += (p - last).length
            last = p
            out.append((p, face(Vector((vx, 0.0001, 0))) if abs(vx) > 0.15 else (math.pi / 2 if out and out[-1][1] > 0 else -math.pi / 2),
                        min(1.0, abs(vx) * 1.4), dist / stride * math.pi))
        return out
    if not poly:
        return None
    L = length(poly)
    if start is None:
        start = 0.3 if kind == "out" else 0.0  # leaving: a beat to turn first
    cur = rz if kind in ("out", "forward") else face(poly[1] - poly[0])  # arriving: already walking that way
    # when they get there: after their start, from as far along as they begin (a far door: partway). Timed from L / speed
    # alone, a walker who began partway arrived "early" and the settling stride went to 20 times a step (the door test,
    # 2026-12-09: Thomas folded in half on the last frames of a walk from the bakery's door); one who began after a
    # pause (a door opening first, a sneak) stopped dead instead of settling
    arrive = start + max(0.0, L - d0) / speed if speed > 0 else start
    for i in range(n):
        sec = i / FPS
        d = min(L, d0 + max(0.0, (sec - start) * speed))
        p, v = along(poly, d)
        moving = 0.0 < d < L
        target = face(v)
        if kind in ("in", "forward") and d >= L:
            target = rz  # arrived: turn back to the scene
        if kind == "out" and d <= 0:
            target = face(poly[1] - poly[0])
        cur = cur + _ang(target - cur) * (0.35 if moving or d >= L else 0.25)
        amt = 1.0 if moving else 0.0
        if kind in ("in", "forward") and d >= L:  # settle the last step
            amt = max(0.0, min(1.0, 1.0 - (sec - arrive) / 0.3))
        out.append((p, cur, amt, d / stride * math.pi))
    return out


# ----------------------------------------------------------------------------- camera

def head_anchor(av):
    arm = av.arm
    mw = arm.matrix_world
    pb_h, pb_t = arm.pose.bones["Head"], arm.pose.bones["Head Stretcher"]
    neck, top = mw @ pb_h.head, mw @ pb_t.head
    center = neck.lerp(top, 0.55)
    rest = arm.data.bones["Head"].matrix_local.to_3x3().inverted()
    m3 = mw.to_3x3() @ pb_h.matrix.to_3x3()
    fwd = (m3 @ (rest @ Vector((0, 1, 0)))).normalized()
    up = (m3 @ (rest @ Vector((0, 0, 1)))).normalized()
    return center, fwd, up, (top - neck).length * 1.3


def _face_point(av):
    """The front of the face, between the eyes and the mouth (what an extreme close-up looks at)."""
    c, fwd, _up, size = head_anchor(av)
    return c + fwd * size * 0.38


def body_points(av, upper_only=False):
    arm = av.arm
    mw = arm.matrix_world
    pts = [head_anchor(av)[0] + head_anchor(av)[2] * head_anchor(av)[3] * 0.55]
    for b in ("Upperarm.L", "Upperarm.R", "Hips", "Hand.L", "Hand.R"):
        pts.append(mw @ arm.pose.bones[b].head)
    if not upper_only:
        for b in ("Foot.L", "Foot.R"):
            pts.append(mw @ arm.pose.bones[b].head)
        pts.append(mw.translation.copy())
    return pts


def fit(points, center, fwd, up, margin):
    right = fwd.cross(up).normalized()
    cup = right.cross(fwd).normalized()
    tan_v = math.tan(VFOV / 2)
    tan_h = tan_v * ASPECT
    d = 0.0
    for p in points:
        r = p - center
        d = max(d, r.dot(fwd) + abs(r.dot(right)) * margin / (tan_h * SAFE_HALF_W),
                r.dot(fwd) + abs(r.dot(cup)) * margin / (tan_v * SAFE_HALF_H))
    return d


def centre(points):
    lo = Vector((min(p.x for p in points), min(p.y for p in points), min(p.z for p in points)))
    hi = Vector((max(p.x for p in points), max(p.y for p in points), max(p.z for p in points)))
    return (lo + hi) / 2


def direction(elev_deg, az_deg):
    e, a = math.radians(elev_deg), math.radians(az_deg)
    return Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), -math.sin(e))).normalized()


def clamp_room(pos):
    O = origin()
    pos = pos - O
    w = PLACE.ROOM["x"]
    pos.x = max(-w + 0.6, min(w - 0.6, pos.x))
    pos.y = max(PLACE.ROOM["y_back"] + 0.6, pos.y)
    if "y_max" in PLACE.ROOM:  # an enclosed place (a cave): the camera stays inside, in front too
        pos.y = min(PLACE.ROOM["y_max"] - 0.6, pos.y)
    if "y_front" in PLACE.ROOM:  # a built room is open toward the camera only so far: never film it from outside
        pos.y = min(PLACE.ROOM["y_front"] - 0.6, pos.y)
    pos.z = min(PLACE.ROOM["wall_h"] - 0.3, max(0.4, pos.z))
    return pos + O


def stable(*parts):
    """A number from names that's the same in every run. Python's hash() of text changes each time Blender starts,
    so a resumed render would mix two "takes" (a blink, a walk direction, an idle sway jumping at the resume point)."""
    return zlib.crc32("|".join(str(p) for p in parts).encode())


def talk_mouths(timeline, avatars, job_dir):
    """The speaking mouth for every spoken (dialogue) line, frame by frame: its shape from the word being said
    (visemes.py: open "a", wide "e", round "o", shut "m b p", teeth on the lip "f v"; the word timings are Vosk's, in
    the timeline's captions) and how far it opens from the loudness of the line's own audio. Narration never moves a
    mouth."""
    import wave
    import numpy as np
    import visemes
    captions = timeline.get("captions") or []
    for line in timeline.get("audio") or []:
        av = avatars.get(line.get("character"))
        if line.get("kind") != "dialogue" or not av or not av.mouth:
            continue
        try:
            with wave.open(os.path.join(job_dir, line["file"])) as w:
                sr, ch = w.getframerate(), w.getnchannels()
                pcm = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768.0
        except (OSError, wave.Error):
            continue
        if ch > 1:
            pcm = pcm.reshape(-1, ch).mean(axis=1)
        hop = sr / FPS
        n = int(len(pcm) / hop)
        rms = np.array([np.sqrt(np.mean(pcm[int(i * hop):int((i + 1) * hop)] ** 2) + 1e-12) for i in range(n)])
        loud = np.percentile(rms, 90) if n else 1.0
        t0 = line["start"]
        words = [(c["start"] - t0, c["end"] - t0, c["w"]) for c in captions
                 if c.get("character") == line.get("character") and t0 - 0.05 <= c["start"] <= t0 + line["duration"] + 0.05]
        spans = visemes.timeline(words)
        f0 = 1 + round(t0 * FPS)
        av.key_speaking(True, f0)
        po, pw, pt = 0.0, 1.0, 0.0
        for i in range(n):
            lv = max(0.0, min(1.0, (rms[i] / max(loud, 1e-6) - 0.18) * 1.35))
            if spans:
                shape = visemes.shape_at(spans, i / FPS + 0.03)  # a hair ahead: lips move just before the sound
                so, sw, st = visemes.SHAPES[shape]
                o = 0.0 if shape == "MBP" else 0.25 * lv if shape == "REST" else so * (0.45 + 0.55 * min(1.0, lv * 1.3))
            else:  # no word timings: the loudness alone, a neutral shape
                o, sw, st = lv, 1.0, 0.3
            o = 0.6 * o + 0.4 * po  # a mouth can't snap shut or open in 1/30 s
            sw, st = 0.5 * sw + 0.5 * pw, 0.5 * st + 0.5 * pt
            av.key_talk(round(o, 3), f0 + i, round(sw, 3), round(st, 3))
            po, pw, pt = o, sw, st
        av.key_talk(0.0, f0 + n, 1.0, 0.0)
        av.key_speaking(False, f0 + n + 2)  # the drawn face comes back a moment after the last word


def png_complete(path):
    """A frame written to the end: the PNG signature first and the IEND chunk last. A crash or power cut in the
    middle of writing leaves a file that's there and not empty but cut short: kept, the encoder stops or the video
    glitches (overhaul P0: frame safety). Same test as src/lib/frames.ts."""
    try:
        if os.path.getsize(path) < 64:
            return False
        with open(path, "rb") as fh:
            head = fh.read(8)
            fh.seek(-12, 2)
            tail = fh.read(12)
        return head == b"\x89PNG\r\n\x1a\n" and b"IEND" in tail
    except OSError:
        return False


def _shot_sigs(a, story, shots, total, code):
    """One signature for what every frame shares (the places, the cast, the timing, the quality, the code) and one per
    shot (its own plan, and the faces it turns from): a change to one shot makes only that shot's frames again
    (overhaul P3, shot-level editing)."""
    import hashlib
    import json
    timeline = load_json(a.timeline)
    # the shots' own lengths are in each shot's f0/n below: a shot that takes another share of its beat moves only its
    # neighbours in that beat, not the whole video
    shared = {k: v for k, v in timeline.items() if k not in ("shot_seconds", "shot_starts", "checks")}
    rest = {k: v for k, v in story.items() if k != "beats"}
    base = hashlib.sha1(json.dumps([shared, rest], sort_keys=True, default=str).encode() + code
                        + f"{a.samples}|{a.percent}|{total}|{'preview' if getattr(a, 'preview', False) else 'final'}|{getattr(a, 'quality', 'standard')}".encode()).hexdigest()
    beats = {b["id"]: {k: v for k, v in b.items() if k != "shots"} for b in story["beats"]}  # its words, who speaks
    sigs, prev_faces = [], {}
    for sh in shots:
        own = {k: v for k, v in sh.items() if not k.startswith("_")}
        sigs.append(hashlib.sha1((base + json.dumps([own, beats.get(sh.get("beat"), {}), prev_faces], sort_keys=True, default=str)).encode()).hexdigest())
        prev_faces = sh.get("faces") or {}
    return base, sigs


FIRST_FRAME = 1  # where the render starts: always 1, but tools/profile-render.py (PROF_FROM) times a later stretch


def render_all(sc, a, out, total, prog, story=None, shots=None):
    """Every frame in one animation render (about 12% faster than a render call per frame), resumable,
    optionally shared with extra Blender processes (RENDER_WORKERS, for PCs with a strong graphics card).
    Frames from an earlier run are kept only if the story, timeline and quality are unchanged."""
    import glob
    import hashlib
    import json
    import subprocess
    out = os.path.abspath(out)
    sig = hashlib.sha1()
    for p in (a.story, a.timeline):
        with open(p if os.path.isabs(p) else os.path.join(ROOT, p), "rb") as fh:
            sig.update(fh.read())
    sig.update(f"{a.samples}|{a.percent}|{total}|{'preview' if getattr(a, 'preview', False) else 'final'}|{getattr(a, 'quality', 'standard')}".encode())
    # the renderer's own code too: after an app update, an old job's frames are made again with the new look
    here = os.path.dirname(os.path.abspath(__file__))
    code = b""
    for name in sorted(f for f in os.listdir(here) if f.endswith(".py")):
        with open(os.path.join(here, name), "rb") as fh:
            code += fh.read()
    sig.update(code)
    sig = sig.hexdigest()
    sig_path = os.path.join(out, "frames-signature.txt")
    old = open(sig_path).read().strip() if os.path.exists(sig_path) else ""
    # only some shots changed (a note on one shot of the storyboard): keep every other shot's frames
    partial, base, shot_sigs = None, None, None
    if story is not None and shots:
        base, shot_sigs = _shot_sigs(a, story, shots, total, code)
        shot_path = os.path.join(out, "shots-signature.json")
        if old and old != sig and os.path.exists(shot_path):
            try:
                with open(shot_path) as fh:
                    prev = json.load(fh)
            except (OSError, ValueError):
                prev = None
            if prev and prev.get("base") == base:  # same places, cast, words, timing of the beats, quality and code
                # a shot keeps its frames when it is the same shot on the same frames; a changed shot can move its
                # neighbours in the same beat (another kind of shot takes another share of the beat): they go too
                was = {(p_["f0"], p_["n"], p_["sig"]) for p_ in prev.get("shots", [])}
                changed = [i for i, (sh, sg) in enumerate(zip(shots, shot_sigs)) if (sh["f0"], sh["n"], sg) not in was]
                partial = {f for i in changed for f in range(shots[i]["f0"], shots[i]["f0"] + shots[i]["n"])}
                print(f"SHOTS changed {changed}: only their {len(partial)} frames are made again, the other {total - len(partial)} kept", flush=True)
    stamp = os.path.join(out, "fx-applied.json")
    pngs = glob.glob(os.path.join(out, "*.png"))
    expected = [os.path.join(out, f"{f:04d}.png") for f in range(1, total + 1)]
    bad = [p for p in expected if not png_complete(p)]
    if old == sig and os.path.exists(stamp) and not bad:
        # the same video, already rendered with its effects: nothing to redo (encode checks the frame dates)
        now = time.time()
        for p in pngs:
            os.utime(p, (now, now))
        print(f"FRAMES up to date: all {total} frames and effects are already done", flush=True)
        return False
    had_fx = os.path.exists(stamp)  # effects already baked into some frames
    redo_fx = set()
    if had_fx:
        if old == sig or partial is not None:
            # the same video, finished, but frames went missing or got damaged (a crash, a power cut, a full disk):
            # make again only those, plus the frames the effects step changed, so effects are never applied twice
            try:
                with open(stamp) as fh:
                    redo_fx = {os.path.join(out, f"{f:04d}.png") for f in json.load(fh).get("processed", [])}
            except (OSError, ValueError):
                redo_fx = set(pngs)  # an unreadable stamp: start clean
            if partial is None:
                print(f"REPAIR {len(bad)} missing or damaged frames: making them again (and {len(redo_fx)} with effects)", flush=True)
        os.remove(stamp)
    for p in pngs:
        try:
            num = int(os.path.basename(p)[:4])
        except ValueError:
            num = -1
        whole = old != sig and partial is None
        if whole or (partial is not None and num in partial) or p in redo_fx or not png_complete(p):
            os.remove(p)  # changed video (or this shot of it), a stopped run's placeholder, a cut-off frame
    with open(sig_path, "w") as fh:
        fh.write(sig)
    if shot_sigs is not None:
        with open(os.path.join(out, "shots-signature.json"), "w") as fh:
            json.dump({"base": base, "shots": [{"sig": sg, "f0": s_["f0"], "n": s_["n"]} for sg, s_ in zip(shot_sigs, shots)]}, fh)
    done = lambda: sum(1 for p in glob.glob(os.path.join(out, "*.png")) if os.path.getsize(p) > 0)
    if done():
        print(f"RESUME {done()} of {total} frames already rendered", flush=True)
        now = time.time()  # kept frames belong to this exact story and timeline (signature), so they count as new
        for p in glob.glob(os.path.join(out, "*.png")):
            os.utime(p, (now, now))

    sc.frame_start, sc.frame_end = FIRST_FRAME, total
    sc.render.filepath = os.path.join(out, "####")
    sc.render.use_overwrite = False  # skip frames already on disk
    sc.render.use_placeholder = True  # claim a frame before rendering it, so workers never double up
    # one place at a time: each run of shots in one place is rendered on its own, the other places out of it
    runs = [[max(a_, FIRST_FRAME), min(b_, total), here] for a_, b_, here in PLACES["runs"] if b_ >= FIRST_FRAME and a_ <= total]
    stop_following_places()  # (a run at a time from here: the place is set before each)
    if runs:
        sc["place_runs"] = json.dumps(runs)
        sc["place_own"] = json.dumps({lid: [o.name for o in objs] for lid, objs in PLACES["own"].items()})
    else:
        runs = [[FIRST_FRAME, total, None]]
    workers = max(1, min(4, int(os.environ.get("RENDER_WORKERS", "1") or 1)))
    cycles = sc.render.engine == "CYCLES"
    if cycles:  # path tracing fills the graphics card on its own, and a second Blender wouldn't know which card to use
        workers = 1
    # a town's lights need about 2540 shadow pages and the default pool holds 2048: shadows went missing ("Shadow
    # buffer full") at the same speed. One Blender has the room for a bigger pool; two on an 8 GB card don't
    # (7.6 GB with the default pool, 2026-12-15), so they keep it
    if not cycles:
        sc.eevee.shadow_pool_size = "1024" if workers == 1 else "512"
    procs = []
    if workers > 1:
        blend = os.path.join(os.path.dirname(out), "scene-render.blend")
        bpy.ops.wm.save_as_mainfile(filepath=blend, copy=True)
        for _ in range(workers - 1):
            procs.append(subprocess.Popen([bpy.app.binary_path, "--background", blend, "--python-exit-code", "1",
                                           "--python", os.path.abspath(__file__), "--", "--worker"],
                                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
    if prog:
        prog.stage("render", f"Rendering {total} frames (1080x1920, {'Cycles' if cycles else 'Eevee'}{f', {workers} at a time' if workers > 1 else ''})"
                   + (". The first Cycles render on a computer prepares its graphics card first: several minutes before frame 1, once" if cycles else ""))

    def on_write(_scene, _dg=None):
        n = done()
        print(f"FRAME {n}/{total}", flush=True)
        if prog:
            prog.frame(n, os.path.join(out, f"{_scene.frame_current:04d}.png"))
    bpy.app.handlers.render_write.append(on_write)
    try:
        for a_, b_, here in runs:
            show_place(here)
            sc.frame_start, sc.frame_end = a_, b_
            bpy.ops.render.render(animation=True)
    finally:
        bpy.app.handlers.render_write.remove(on_write)
        sc.frame_start, sc.frame_end = FIRST_FRAME, total
    for p in procs:  # the other workers finish the frames they claimed
        p.wait()
    # anything a crashed worker left behind (an empty placeholder or a gap) is rendered here
    sc.render.use_placeholder = False
    for f in range(FIRST_FRAME, total + 1):
        path = os.path.join(out, f"{f:04d}.png")
        if not png_complete(path):
            show_place(next((h for a_, b_, h in runs if a_ <= f <= b_), runs[-1][2]))
            sc.frame_set(f)
            sc.render.filepath = path
            bpy.ops.render.render(write_still=True)
            print(f"FRAME {done()}/{total} (filled {f})", flush=True)
    if procs:
        os.remove(os.path.join(os.path.dirname(out), "scene-render.blend"))
    return True


def shot_camera(shot, staged_avs, focus):
    """(pos, target, up) for a shot at its current pose."""
    kind = shot["shot"]
    z_up = Vector((0, 0, 1))
    if kind == "insert-prop":
        spot = PLACE.INSERTS[shot["prop"]]
        loc = Vector(spot["loc"])
        if shot["prop"] == "phone":
            rz = spot["rot"][2]
            return loc + Vector((0, 0, 1.5)), loc, Vector((-math.sin(rz), math.cos(rz), 0))
        tgt = loc + Vector((0, 0, 0.45))
        return tgt + Vector((2.3, 4.6, 2.4)), tgt, z_up
    cam = shot.get("camera") or {}
    if kind in ("close-up-reaction",) or (kind == "push-in" and focus is None):
        return close_up(focus or staged_avs[0], tight=_tight(cam), lean=0.25 * cam.get("side", 1))
    if kind == "overhead":
        pts = [p for av in staged_avs for p in body_points(av, upper_only=True)]
        c = centre(pts)
        # beds side by side run along the tall axis of the portrait frame
        fwd, up = Vector((0, 0, -1)), Vector((1, 0, 0))
        d = fit(pts, c, fwd, up, 1.08)
        return clamp_room(c - fwd * d), c, up
    upper = kind == "two-shot"
    pts = [p for av in staged_avs for p in body_points(av, upper)]
    c = centre(pts)
    az = cam.get("az", 12 if shot["index"] % 2 else -12)
    el = cam.get("el")
    # the plan's height (round 4): from a little below eye level (power, -8) to high above (someone small or falling, 70)
    fwd = direction(el if isinstance(el, (int, float)) and el != 0 and -8 <= el <= 70 else (10 if upper else 14), az)
    d = max(6.0 if upper else 8.5, fit(pts, c, fwd, z_up, 1.1 if upper else 1.2))
    return clamp_room(c - fwd * d), c, z_up


def _clear_line(origin, target, owner_names):
    sc = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    d = target - origin
    hit, loc, _n, _i, ob, _m = sc.ray_cast(dg, origin, d.normalized(), distance=d.length)
    return (not hit) or ob.name in owner_names or (loc - target).length < 0.1 or ob.name.startswith("fx_")


LIFTS = (0.15, 0.35, 0.55, 0.8, 1.1, 1.5, 2.0)


def _close_up_at(av, lift, tight, lean=0.25):
    c, fwd, up, size = head_anchor(av)
    side = fwd.cross(up).normalized()
    head_w = size * 1.05
    frame_h = head_w / 0.48 / ASPECT * tight
    d = frame_h / 2 / math.tan(VFOV / 2)
    # an extreme close-up (the eyes): aimed at the face itself, between the eyes and the mouth, measured from it (from
    # the middle of the head, as a close-up is, the camera would be inside the head): the eyes from side to side, the
    # mouth at the foot of the picture for the breath. At 0.32 from the middle of the head the eyes were a quarter of it
    tgt = c - up * size * 0.12 if tight >= 0.5 else c + fwd * size * 0.38
    look_from = (fwd + up * lift + side * lean).normalized()  # lean: which side of the face, and how far (camera plan)
    faces = [c + fwd * size * 0.4 + up * size * z + side * size * s for z in (0.15, -0.25) for s in (-0.2, 0.2)]
    return clamp_room(tgt + look_from * d), tgt, up, faces


def _frame_clear(pos, tgt, up, owner, limit=5):
    """Nothing but the subject in the near part of a close-up's frame: under a third of 15 rays across the picture
    may hit something before three quarters of the way to the face (the Whispering Library storyboard: a round table
    top filled the bottom half of the ghost's close-up while its eyes and mouth were clear)."""
    sc = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    fwd = (tgt - pos).normalized()
    right = fwd.cross(up).normalized()
    upv = right.cross(fwd)
    half = math.tan(sc.camera.data.angle / 2)  # the wider side of the picture gets the lens's angle
    aspect = sc.render.resolution_x / sc.render.resolution_y
    tx, ty = (half * aspect, half) if aspect < 1 else (half, half / aspect)
    near = (tgt - pos).length * 0.75
    hits = 0
    for gy in range(5):
        for gx in range(3):
            u, v = (gx + 0.5) / 3 * 2 - 1, (gy + 0.5) / 5 * 2 - 1
            d = (fwd + right * tx * u * 0.9 + upv * ty * v * 0.9).normalized()
            hit, _l, _n, _i, ob, _m = sc.ray_cast(dg, pos, d, distance=near)
            if hit and ob.name not in owner and not ob.name.startswith("fx_"):
                hits += 1
    return hits < limit


def close_up(av, tight=1.0, frames=None, lean=0.25):
    """Face close-up. If anything (a blanket, a bed) blocks the eyes or mouth at any sampled
    frame of the shot, or fills the near part of the picture, the camera rises until it's clear at all of them."""
    sc = bpy.context.scene
    keep = sc.frame_current
    frames = frames or [keep]
    owner = {o.name for o in av.arm.users_collection[0].all_objects}
    chosen = LIFTS[-1]
    for lift in LIFTS:
        ok = True
        for f in frames:
            sc.frame_set(f)
            pos, _t, _u, faces = _close_up_at(av, lift, tight, lean)
            if not all(_clear_line(pos, p, owner) for p in faces) or not _frame_clear(pos, _t, _u, owner):
                ok = False
                break
        if ok:
            chosen = lift
            break
    sc.frame_set(keep)
    pos, tgt, up, _ = _close_up_at(av, chosen, tight, lean)
    return pos, tgt, up


def _tight(cam):
    """How much of the frame a close-up's face fills (round 4: a feeling closer, a number on a sign a little wider).
    Kept between 0.5 and 1.5, and 1 when the plan gives none."""
    v = cam.get("tight", 1.0)  # down to 0.2 (2026-12-15): an extreme close-up of the eyes (intent "eyes")
    return min(1.5, max(0.2, float(v))) if isinstance(v, (int, float)) else 1.0


def camera_move(pos, tgt, up, move, t, kind):
    """The camera's move during a held shot (the camera plan, src/lib/camera.ts). Before the plan, every shot pushed
    in by the same 8% (the London fire review, 2026-12-10: the whole film read as one long zoom)."""
    e = ease(t)
    dist = (tgt - pos).length
    if move == "dolly-in":
        return pos.lerp(tgt, (0.12 if kind == "insert-prop" else 0.08) * e), tgt
    if move == "dolly-out":
        return pos.lerp(tgt, 0.09 * (1 - e)), tgt
    if move in ("truck-left", "truck-right"):
        right = (tgt - pos).normalized().cross(up).normalized()
        off = right * dist * 0.07 * (e - 0.5) * (1 if move == "truck-right" else -1)
        return clamp_room(pos + off), tgt + off * 0.6
    if move == "arc":
        rot = Matrix.Rotation(math.radians(7.0) * (e - 0.5), 3, Vector((0, 0, 1)))
        return clamp_room(tgt + rot @ (pos - tgt)), tgt
    if move == "push-quick":  # round 4: a short snap in over the first 0.3 of the shot, then still (a reaction, a thing)
        return pos.lerp(tgt, 0.05 * ease(min(1.0, t / 0.3))), tgt
    if move == "tilt-down":  # round 4: an opening that starts on the sky or roofs and comes down to the place
        return pos, tgt + up * dist * 0.12 * (1 - e)
    return pos, tgt  # hold: only the hand-held sway below


def set_cam(cam, pos, tgt, up):
    fwd = (tgt - pos).normalized()
    right = fwd.cross(up).normalized()
    true_up = right.cross(fwd)
    m = Matrix((right, true_up, -fwd)).transposed().to_4x4()
    m.translation = pos
    cam.matrix_world = m


# ----------------------------------------------------------------------------- film language (owner, 2026-11-30)
# "I need scenes that are showing whatever is happening in the story": shots that show a place, follow someone,
# look up at power or down at weakness, frame an order over a shoulder, pick out an object, and pull back to reveal.

CINE = {"establishing", "aerial", "tracking", "follow", "low-angle", "high-angle", "over-shoulder", "detail", "reveal"}


def _place_box():
    """The current place's filmable box: origin, half width, back, front, height, indoors?"""
    R = PLACE.ROOM
    size = getattr(PLACE, "size", (0.0, 0.0, 0.0))
    indoor = bool(size and size[0]) or R.get("wall_h", 50.0) < 30.0
    return origin(), R["x"], R["y_back"], R.get("y_front", 12.0), R.get("wall_h", 12.0), indoor


def _unblock(pos, tgt, owners):
    """Pull the camera in front of anything solid between it and what it films (a tree, a wall, a pillar)."""
    sc = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    d = pos - tgt
    if d.length < 0.5:
        return pos
    hit, loc, _n, _i, ob, _m = sc.ray_cast(dg, tgt + d.normalized() * 0.4, d.normalized(), distance=d.length - 0.4)
    if hit and ob.name not in owners and not ob.name.startswith(("sky", "haze", "ground", "fx_")):
        return loc - d.normalized() * 0.6
    return pos


def _facing(av):
    rz = av.arm.rotation_euler[2]
    return Vector((-math.sin(rz), math.cos(rz), 0.0))


def _track(av, f0, n, step=3):
    """Where a character's hips are on each frame of a shot (sampled, then filled in)."""
    sc = bpy.context.scene
    keep = sc.frame_current
    marks = {}
    for i in list(range(0, n, step)) + [n - 1]:
        sc.frame_set(f0 + i)
        marks[i] = av.arm.matrix_world @ av.arm.pose.bones["Hips"].head
    sc.frame_set(keep)
    keys = sorted(marks)
    out = []
    for i in range(n):
        a = max(k for k in keys if k <= i)
        b = min(k for k in keys if k >= i)
        out.append(marks[a] if a == b else marks[a].lerp(marks[b], (i - a) / (b - a)))
    return out


def _bbox(root):
    pts = []
    for ob in [root, *root.children_recursive]:
        if ob.type == "MESH":
            pts += [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    return pts


def _keep_in(pos, tgt, pts, side_max=math.radians(11.0), up_max=math.radians(20.0)):
    """The camera at pos looking at tgt, turned (where it stands) just enough that every point is within side_max of the
    middle of the picture sideways and up_max up or down (the tall frame is about 15 degrees wide either side of its
    middle and 26 high); when they can't all fit, the middle of them is in the middle. Returns the new target, as far
    away as the old one. (The facts video's last view of the street kept the middle of three people in and lost the
    King's guard off the edge.)"""
    d = tgt - pos

    def turn(offs, lim):
        lo, hi = min(offs), max(offs)
        if hi - lo > 2 * lim:
            return (lo + hi) / 2
        return hi - lim if hi > lim else lo + lim if lo < -lim else 0.0

    yaw, pitch = math.atan2(d.y, d.x), math.atan2(d.z, d.xy.length)
    es = [p_ - pos for p_ in pts]
    yaw += turn([(math.atan2(e.y, e.x) - yaw + math.pi) % (2 * math.pi) - math.pi for e in es], side_max)
    pitch += turn([math.atan2(e.z, e.xy.length) - pitch for e in es], up_max)
    return pos + Vector((math.cos(yaw) * math.cos(pitch), math.sin(yaw) * math.cos(pitch), math.sin(pitch))) * d.length


def _face_seen(pos, hero, c, fwd, size):
    """How many of five points on a face the camera at pos sees (a ray from the camera reaching the face first): the
    picture check wants most of them for a shot about that character (the 2026-12-12 run: knight-one's face behind
    the other knight in an over-the-shoulder and a low angle)."""
    sc = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    mine = {o.name for o in hero.arm.users_collection[0].all_objects}
    z = Vector((0, 0, 1))
    across = fwd.cross(z)
    across = across.normalized() if across.length > 1e-4 else Vector((1, 0, 0))
    pts = [c + fwd * size * 0.3] + [c + fwd * size * 0.3 + v for v in (z * size * 0.25, -z * size * 0.2, across * size * 0.25, -across * size * 0.25)]
    seen = 0
    for p in pts:
        d = p - pos
        if d.length < 1e-3:
            continue
        hit, loc, _n, _i, ob, _m = sc.ray_cast(dg, pos, d.normalized(), distance=d.length)
        if not hit or ob.name in mine or (loc - p).length < 0.2 or ob.name.startswith(("sky", "haze", "fx_")):
            seen += 1
    return seen


def _clearest(cands, hero, c, fwd, size, enough=5):
    """The first camera spot that sees enough of the face, else the one that sees most (the first on a tie)."""
    best, best_n = cands[0], -1
    for pos in cands:
        k = _face_seen(pos, hero, c, fwd, size)
        if k >= enough:
            return pos
        if k > best_n:
            best, best_n = pos, k
    return best


def cine(shot, in_avs, focus, f0, n):
    """Per-frame (pos, target, up) for the film-language shots, or None to use the standard framing."""
    kind = shot["shot"]
    sc = bpy.context.scene
    z = Vector((0, 0, 1))
    side = 1 if shot["index"] % 2 else -1
    if (shot.get("camera") or {}).get("az") is not None:  # the camera plan: from the side it stands on
        side = 1 if shot["camera"]["az"] >= 0 else -1
    O, w, back, front, h, indoor = _place_box()
    owners = {o.name for av in in_avs for o in av.arm.users_collection[0].all_objects}
    # someone lying in bed under covers laid over them (covers.py): the covers are part of what's filmed, never
    # something in the way (the camera of a high angle on a sleeper slid in front of them, into the body: PR 2)
    owners |= {o.name for o in bpy.data.objects if "_tucked" in o.name}
    out = []
    if kind in ("establishing", "aerial"):
        # whoever is in the shot stays in it, small (docs/03): outdoors the facts video's added views of the street
        # drifted 14 m sideways past a fixed point and lost Thomas off their edge, so the view is centred on them and
        # drifts less; indoors the view from a front corner to the far one missed the King and Pip near the camera's
        # side, so it turns just enough to have them in the picture
        cx, folk = None, None
        if in_avs and kind == "establishing":
            sc.frame_set(f0 + n // 2)
            hips = [av.arm.matrix_world @ av.arm.pose.bones["Hips"].head for av in in_avs]
            xs = [p_.x - O.x for p_ in hips]
            folk = hips
            if not indoor:
                cx = max(-w * 0.6, min(w * 0.6, (min(xs) + max(xs)) / 2))
        for i in range(n):
            t = i / max(1, n - 1)
            if indoor:  # from a front corner across to the far corner (a side wall and the back wall), drifting inward
                tgt = O + Vector((-side * w * 0.35, back * 0.55, h * 0.3))
                pos = O + Vector((side * w * (0.78 - 0.25 * t), front - 1.0, h * (0.55 if kind == "establishing" else 0.85) - h * 0.05 * t))
                pos = clamp_room(pos)
            elif kind == "establishing" and cx is not None:  # the same, round the people in it
                tgt = O + Vector((cx, -14.0, 3.0))
                pos = O + Vector((cx + side * (3.0 - 6.0 * t), 22.0 - 2.0 * t, 13.0 - 3.0 * t))
            elif kind == "establishing":  # high in the camera area, a slow sideways drift and a little crane down
                tgt = O + Vector((0, -14.0, 3.0))
                pos = O + Vector((side * (8.0 - 14.0 * t), 22.0 - 2.0 * t, 13.0 - 3.0 * t))
            else:  # aerial: high above the front, looking out over the whole place to the horizon, slowly arcing
                sway = min(12.0, w * 0.5)  # a street: stay over the road, clear of the buildings
                tgt = O + Vector((side * sway * (0.5 - t), -38.0, 0.0))
                pos = O + Vector((side * sway * (1.0 - 2.0 * t), 22.0, 27.0 - 2.0 * t))
            if folk is not None:
                tgt = _keep_in(pos, tgt, folk)
            out.append((pos, tgt, z))
        return out
    if kind == "detail":
        part = motion.close_part(PLACE, shot)  # a knob turning in the shot: a close look at the knob, not the whole door
        root = part[0] if part else getattr(PLACE, "things", {}).get(shot.get("subject") or "")
        if root is None:
            return None
        shot["_subject_obj"] = part[2] if part else root.name  # check.py makes sure it's really in view
        pts = _bbox(root)
        if not pts:
            return None
        c = centre(pts)
        fwd_obj = (root.matrix_world.to_3x3() @ Vector((0, 1, 0))).normalized()
        look = -(fwd_obj * 0.85 + z * 0.5 + fwd_obj.cross(z) * 0.25 * side).normalized()
        d = max(part[1] if part else 2.2, fit(pts, c, look, z, 1.15))
        mine = {o.name for o in [root, *root.children_recursive]}
        for i in range(n):
            e = ease(i / max(1, n - 1))
            pos = c - look * d * (1.0 - 0.12 * e)
            pos = clamp_room(pos) if indoor else pos
            out.append((_unblock(pos, c, mine), c, z))  # nobody (an extra, another crate) stands in front of it
        return out
    if not in_avs:
        return None
    hero = focus or in_avs[0]
    if kind in ("tracking", "follow"):
        path = _track(hero, f0, n)
        travel = path[-1] - path[0]
        travel.z = 0
        if travel.length < 1.0:  # nobody is going anywhere: an ordinary wide shot
            return None
        dirv = travel.normalized()
        across = dirv.cross(z).normalized() * side
        if kind == "tracking" and abs(dirv.y) < 0.7 and across.y < 0:
            across = -across  # on the camera's side of the stage: the far side is the back wall or the houses
        if kind == "tracking":  # alongside, matching their pace, with room ahead of them
            for i, p in enumerate(path):
                tgt = p + dirv * 1.6 + z * 1.7
                pos = p + across * 11.5 - dirv * 1.0 + z * 2.2
                out.append((_unblock(pos, tgt, owners), tgt, z))
        else:  # from behind; the camera keeps up for a moment, then stops and lets them go into the distance
            stop = max(1, int(n * 0.35))
            anchor = path[min(stop, n - 1)] - dirv * 6.0 + z * 2.2 + across * 0.8
            for i, p in enumerate(path):
                pos = (p - dirv * 6.0 + z * 2.2 + across * 0.8) if i < stop else anchor
                tgt = p + z * 1.4 + dirv * 2.0
                out.append((_unblock(pos, tgt, owners), tgt, z))
        return out
    sc.frame_set(f0 + n // 2)
    c, hfwd, hup, size = head_anchor(hero)
    body_fwd = _facing(hero)
    right = body_fwd.cross(z).normalized()
    hips = hero.arm.matrix_world @ hero.arm.pose.bones["Hips"].head
    if kind == "low-angle":  # from knee height, looking up at the face: power, menace, a commanding order
        tgt = hips.lerp(c, 0.75)
        cands = []
        for sd, aside in ((side, 1.6), (-side, 1.6), (side, 3.2), (-side, 3.2)):  # round 5: another side if someone's in the way
            b = hips + body_fwd * 7.5 + right * aside * sd
            b.z = max(hero.arm.location.z + 0.5, hips.z - 0.9)
            cands.append(b)
        base = _clearest(cands, hero, c, hfwd, size) if len(in_avs) > 1 else cands[0]
        for i in range(n):
            e = ease(i / max(1, n - 1))
            pos = base.lerp(tgt, 0.1 * e)
            out.append((_unblock(clamp_room(pos) if indoor else pos, tgt, owners), tgt, z))
        return out
    if kind == "high-angle":  # from above, looking down: small, trapped, beaten
        tgt = hips.lerp(c, 0.4)
        base = c + body_fwd * 4.6 + right * 1.2 * side + z * 6.5
        for i in range(n):
            e = ease(i / max(1, n - 1))
            pos = base.lerp(tgt, 0.08 * e)
            out.append((_unblock(clamp_room(pos) if indoor else pos, tgt, owners), tgt, z))
        return out
    if kind == "over-shoulder":  # behind someone's shoulder, looking at the focus
        other = next((av for av in in_avs if av is not hero), None)
        if other is None:
            return None
        oc, ofwd, oup, osize = head_anchor(other)
        to_hero = (c - oc)
        to_hero.z = 0
        to_hero = to_hero.normalized() if to_hero.length > 1e-4 else body_fwd
        oright = to_hero.cross(z).normalized() * side
        tgt = c - z * size * 0.1
        # 3 head-heights back and 2 aside (was 2.2 and 1.6): the shoulder frames the edge of a tall frame instead of
        # filling half of it (the Blackwood video, 2026-12-08: the ghost's face half behind Pip's head). Round 5: when
        # that shoulder (or a helmet, a shield) still hides the face, further aside, then from the other shoulder
        cands = [oc - to_hero * osize * 3.0 + oright * osize * a * sd + z * osize * 0.3 for sd in (1, -1) for a in (2.0, 2.8, 3.6)]
        start = _clearest(cands, hero, c, hfwd, size)
        for i in range(n):
            e = ease(i / max(1, n - 1))
            pos = start.lerp(tgt, 0.06 * e)
            out.append((clamp_room(pos) if indoor else pos, tgt, z))
        return out
    if kind == "reveal":  # starts on the face, pulls back to show the whole place around them
        sc.frame_set(f0)
        start = close_up(hero, 1.0, frames=[f0, f0 + n // 5])
        pts = [p for av in in_avs for p in body_points(av)]
        cc = centre(pts)
        look = direction(16, 12 * side)
        d = max(14.0, fit(pts, cc, look, z, 1.2) * 2.0)
        end_pos = cc - look * d
        end_pos = clamp_room(end_pos) if indoor else end_pos
        end_tgt = cc.lerp(O + Vector((0, back * 0.4, 2.0)), 0.35)
        for i in range(n):
            e = ease(i / max(1, n - 1))
            out.append((start[0].lerp(end_pos, e), start[1].lerp(end_tgt, e), start[2].lerp(z, e).normalized()))
        return out
    return None


# ----------------------------------------------------------------------------- vanishing into fog (owner, 2026-11-30)
# "He vanished into the Russian wilderness": outdoors, someone who leaves into the distance is swallowed by fog that
# thickens during their shot and stays over the empty place afterwards.

def vanish_fog(shots, where):
    fogs = {}
    for sh in shots:
        L = where[sh["index"]]
        if not hasattr(L, "spec"):  # the ready-made places (bedroom, canyon...) have their own air
            continue
        size = getattr(L, "size", (0.0, 0.0, 0.0))
        if size and size[0]:  # rooms: no fog bank
            continue
        dirs = sh.get("direction") or {}
        leaving = any(a in ("run-away", "walk-out") and dirs.get(c) == "away" for c, a in (sh.get("actions") or {}).items())
        if not leaving:
            continue
        if L.id not in fogs:
            snow = (L.spec.get("weather") in ("snow", "fog"))
            m = bpy.data.materials.new(f"fx_fog_{L.id}_mat")
            _nodes_on(m)
            nt = m.node_tree
            nt.nodes.clear()
            out = nt.nodes.new("ShaderNodeOutputMaterial")
            vol = nt.nodes.new("ShaderNodeVolumePrincipled")
            vol.inputs["Color"].default_value = rgb("#E8ECF2" if snow else "#AEB8C8")
            vol.inputs["Density"].default_value = 0.0
            nt.links.new(vol.outputs[0], out.inputs["Volume"])
            me = bpy.data.meshes.new(f"fx_fog_{L.id}")
            import bmesh as _bm
            bm = _bm.new()
            _bm.ops.create_cube(bm, size=1.0)
            bm.to_mesh(me)
            bm.free()
            me.materials.append(m)
            ob = bpy.data.objects.new(f"fx_fog_{L.id}", me)
            bpy.context.scene.collection.objects.link(ob)
            O = L.O
            ob.location = (O.x, O.y - 36.0, 8.0)
            ob.scale = (90.0, 56.0, 18.0)
            fogs[L.id] = vol
            vol.inputs["Density"].keyframe_insert("default_value", frame=1)
        vol = fogs[L.id]
        f0, n = sh["f0"], sh["n"]
        vol.inputs["Density"].default_value = 0.004
        vol.inputs["Density"].keyframe_insert("default_value", frame=f0)
        vol.inputs["Density"].default_value = 0.09
        vol.inputs["Density"].keyframe_insert("default_value", frame=f0 + int(n * 0.85))
    return fogs


# ----------------------------------------------------------------------------- several places in one video

def shadow_policy(locs):
    """Only the lights that make a picture's shadows cast them (owner, 2026-12-08: a video took hours to render, and
    shadows were two thirds of every frame: every lamp, window, fill and rim light cast its own, and the flames,
    sparks and smoke were drawn again into every one of them on every frame). In each built place: the key light and
    the sun, and of its lamps, candles, street lamps and fires the three that light the stage most. Fill, rim,
    window and hall lights never; effects (flames, smoke, snow, rain) cast none. Measured on a manor with three fires:
    2.3 times faster at the same samples."""
    if not locs:
        return  # the ready-made places (bedroom, canyon...) keep their own lighting
    for ob in bpy.data.objects:
        if ob.type == "MESH" and ob.name.startswith("fx_"):
            ob.visible_shadow = False
    practical = {}
    for ob in bpy.data.objects:
        if ob.type != "LIGHT" or not ob.data.use_shadow:
            continue
        base = ob.name.split(".")[0]
        if base.startswith(("key", "sun")) or ob.data.type == "SUN":
            continue
        if ob.data.type == "POINT" and base.endswith(("_light", "_glow")) and not base.endswith("hall_lamp"):
            p = ob.matrix_world.translation
            place = round(p.x / builder.SPACING)
            stage = Vector((place * builder.SPACING, 0.0, 2.0))
            practical.setdefault(place, []).append((float(ob.get("full", ob.data.energy)) / max(1.0, (p - stage).length) ** 2, ob))
        ob.data.use_shadow = False
    for lights in practical.values():
        for _w, ob in sorted(lights, key=lambda x: -x[0])[:3]:
            ob.data.use_shadow = True


def hide_other_places(shots, where, locs):
    """Each built place is in the picture only during its own shots (handoff item 5, 2026-12-09: a town took 2.7 s a
    frame against a room's 1.1 s, and the facts video about 2 hours: every place was in every frame, its crowd posed
    and its lamps and shadows worked out, though no camera ever sees one place from another, SPACING apart). The set
    and its crowd are left out of the render from the first frame of a shot elsewhere to the first frame back.
    Not keyed: a frame change shows that frame's place (_follow_places, for the cameras, the visual check and the
    stills), and the final render shows one run of shots at a time (render_all). Keyed, it was 135000 keys made in 18 s
    of a five-town build, and every keyed object was worked out again on every frame (2026-12-10: the bakery 2.9 s a
    frame keyed, 1.45 s not; a street 4.2 and 2.7)."""
    if len(locs) < 2:
        return 0
    import re
    own = {}
    for L in locs.values():
        objs = set()
        # its set, its crowd, and the crowd's first few people, built as avatars of their own (crowd.populate)
        variant = re.compile(rf"^avatar_x-{re.escape(L.id)}-\d+-\d+$")
        for c in bpy.data.collections:
            if c.name in (L.COLLECTION, f"crowd_{L.id}") or variant.match(c.name):
                objs |= set(c.all_objects)
        own[L.id] = [o for o in objs if not o.hide_render]  # what's left out for good stays out
    runs = []
    for sh in sorted(shots, key=lambda s: s["f0"]):
        here = getattr(where[sh["index"]], "id", None)
        if runs and runs[-1][2] == here:
            runs[-1][1] = sh["f0"] + sh["n"] - 1
        else:
            runs.append([sh["f0"], sh["f0"] + sh["n"] - 1, here])
    sc = bpy.context.scene  # (kept in the file too: a saved scene shows the right place again, load_saved_places)
    sc["place_runs"] = json.dumps(runs)
    sc["place_own"] = json.dumps({lid: [o.name for o in objs] for lid, objs in own.items()})
    load_saved_places(sc)
    return sum(len(v) for v in own.values())


def load_saved_places(sc):
    """Each frame shows its own place (the runs and places hide_other_places kept in the scene), from now on."""
    PLACES["runs"] = json.loads(sc.get("place_runs", "[]"))
    PLACES["own"] = {lid: [bpy.data.objects[n] for n in names if n in bpy.data.objects]
                     for lid, names in json.loads(sc.get("place_own", "{}")).items()}
    PLACES["shown"] = object()
    if PLACES["runs"] and _follow_places not in bpy.app.handlers.frame_change_pre:
        bpy.app.handlers.frame_change_pre.append(_follow_places)
    _follow_places(sc)


PLACES = {"own": {}, "runs": [], "shown": None}  # each place's objects, the runs of frames shot there (hide_other_places)


def place_at(f):
    """The place shot on frame f (before the first shot: the first one's; after the last: the last one's)."""
    runs = PLACES["runs"]
    for a_, b_, here in runs:
        if a_ <= f <= b_:
            return here
    return runs[0][2] if runs and f < runs[0][0] else runs[-1][2] if runs else None


def _follow_places(scene, *_):
    """On every frame change until the final render: that frame's place is in the picture, the others are not."""
    if PLACES["runs"]:
        here = place_at(scene.frame_current)
        if here != PLACES["shown"]:
            show_place(here)


def stop_following_places():
    if _follow_places in bpy.app.handlers.frame_change_pre:
        bpy.app.handlers.frame_change_pre.remove(_follow_places)


def show_place(here):
    """Only this place's set and crowd in the render (what's left out for good stays out)."""
    PLACES["shown"] = here
    for lid, objs in PLACES["own"].items():
        hide = lid != here
        for o in objs:
            try:
                if o.hide_render != hide:  # (a write marks the object changed, even to the same value: 2 s a call)
                    o.hide_render = hide
            except ReferenceError:
                pass


def _nodes_on(block):
    """Turn on a world's or material's node tree. Blender 5 always uses them and warns that use_nodes goes away in
    6.0 (seen in the 2026-12-12 log), so it is set only where it's still needed: older Blender, or no tree yet."""
    if bpy.app.version < (5, 0, 0) or getattr(block, "node_tree", None) is None:
        block.use_nodes = True


def switch_places(sc, shots, where, locs):
    """Each built place's lights are on only during its shots, and the world (ambient light) follows the place."""
    w = sc.world or bpy.data.worlds.new("world")
    sc.world = w
    _nodes_on(w)
    bg = w.node_tree.nodes["Background"]
    for L in locs.values():
        for ob in L.lights:
            ob["full"] = ob.data.energy
    for sh in shots:
        here = where[sh["index"]]
        for L in locs.values():
            for ob in L.lights:
                ob.data.energy = ob["full"] if L is here else 0.0
                ob.data.keyframe_insert("energy", frame=sh["f0"])
        col, strength = here.world
        bg.inputs[0].default_value = rgb(col)
        bg.inputs[1].default_value = strength
        bg.inputs[0].keyframe_insert("default_value", frame=sh["f0"])
        bg.inputs[1].keyframe_insert("default_value", frame=sh["f0"])
    for owner in [w.node_tree] + [ob.data for L in locs.values() for ob in L.lights]:
        ad = owner.animation_data
        for fc in (_fcurves(ad.action) if ad and ad.action else []):
            for kp in fc.keyframe_points:
                kp.interpolation = "CONSTANT"


FIREY = ("fire", "flame", "burn", "ember", "blaze")


def grow_fire(shots, where, locs):
    """Round 4: the fire grows through the video (plan4.fire, 0.6 to 1.5 over the burning shots). A fire light's
    brightness and a place's flames are scaled shot by shot; a shot with no size leaves them as built."""
    try:
        lights = [(L, ob) for L in locs.values() for ob in L.lights if any(w in ob.name.lower() for w in FIREY)]
        flames = [o for o in bpy.data.objects if o.name.startswith("fx_burn-") and o.name.split(".")[0].endswith("_flames")]
        size0 = {o.name: o.scale.copy() for o in flames}
        for sh in shots:
            k = sh.get("_fire")
            if k is None:
                continue
            here = where[sh["index"]]
            for L, ob in lights:
                if L is here:
                    ob.data.energy = ob["full"] * k
                    ob.data.keyframe_insert("energy", frame=sh["f0"])
            for o in flames:
                if getattr(here, "root", None) is not None and o.parent is not here.root:
                    continue
                o.scale = size0[o.name] * k
                o.keyframe_insert("scale", frame=sh["f0"])
        for o in [ob.data for _L, ob in lights] + flames:
            ad = o.animation_data
            for fc in (_fcurves(ad.action) if ad and ad.action else []):
                for kp in fc.keyframe_points:
                    kp.interpolation = "CONSTANT"
    except Exception as e:  # never stop a render for this
        print(f"fire growth skipped: {e}", flush=True)


def lightning(sc, shots, where, locs):
    """A storm's lightning (docs/14, "a stormy night"): in every shot of a stormy place a flash soon after the cut, so the
    viewer sees the storm at once, then one every few seconds. A flash is a double strike: its lights (builder: the sky,
    the windows, an open door to the outside), the sky behind an outside door and the world light up together, and the
    thunder follows. The same flashes in every run. Returns the thunder: [(sound, seconds, volume)]."""
    import random
    flashes = [(ob, peak) for L in locs.values() for ob, peak in getattr(L, "flashes", [])]
    cards = [(m, base) for L in locs.values() for m, base in getattr(L, "flash_cards", [])]
    if not flashes:
        return []
    bg = sc.world.node_tree.nodes["Background"]
    thunder = []
    for sh in shots:
        L = where[sh["index"]]
        f0, n = sh["f0"], sh["n"]
        for ob, _p in flashes:  # dark between flashes, and in every other place
            ob.data.energy = 0.0
            ob.data.keyframe_insert("energy", frame=f0)
        mine = [(ob, p) for ob, p in getattr(L, "flashes", [])]
        if not mine:
            continue
        rnd = random.Random(sh["index"] * 7919 + 13)
        t, times = int(FPS * rnd.uniform(0.2, 0.5)), []
        while t < n - 6:
            times.append(t)
            t += int(FPS * rnd.uniform(2.4, 4.2))
        col, strength = L.world
        for t in times:
            for k, amt in ((0, 1.0), (2, 0.12), (3, 0.75), (5, 0.3), (7, 0.0)):  # strike, flicker, strike, fade
                f = f0 + t + k
                if f >= f0 + n:
                    break
                for ob, peak in mine:
                    ob.data.energy = peak * amt
                    ob.data.keyframe_insert("energy", frame=f)
                for m, base in [c for c in cards if c[0] in [x[0] for x in getattr(L, "flash_cards", [])]]:
                    m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = base * (1.0 + 7.0 * amt)
                    m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].keyframe_insert("default_value", frame=f)
                bg.inputs[1].default_value = strength * (1.0 + 3.0 * amt)
                bg.inputs[1].keyframe_insert("default_value", frame=f)
            thunder.append(("thunder", (f0 - 1 + t) / FPS + rnd.uniform(0.25, 0.6), 0.7))
    for owner in [sc.world.node_tree] + [ob.data for ob, _p in flashes] + [m.node_tree for m, _b in cards]:
        ad = owner.animation_data
        for fc in (_fcurves(ad.action) if ad and ad.action else []):
            for kp in fc.keyframe_points:
                kp.interpolation = "CONSTANT"
    print(f"LIGHTNING {len(thunder)} flashes", flush=True)
    return thunder


# ----------------------------------------------------------------------------- main

ACTION_SOUNDS = {  # action: (sound, when (s from the shot's start; under 1 for a stomp, a throw or a fall: a share of it), volume)
    "stomp": ("stomp", 0.46, 0.7), "throw": ("rustle", 0.4, 0.6), "fall-shrink": ("thud", 0.12, 0.6), "kneel": ("thud", 0.4, 0.45),
    "cower": ("rustle", 0.15, 0.5), "flinch": ("rustle", 0.04, 0.55), "bow": ("rustle", 0.12, 0.35), "salute": ("rustle", 0.12, 0.35),
    "point": ("rustle", 0.1, 0.3), "order": ("rustle", 0.1, 0.35), "wave": ("rustle", 0.1, 0.3), "beckon": ("rustle", 0.1, 0.3),
    "shrug": ("rustle", 0.1, 0.3), "cross-arms": ("rustle", 0.12, 0.3), "hands-on-hips": ("rustle", 0.12, 0.3), "pray": ("rustle", 0.12, 0.3),
    "hide": ("rustle", 0.2, 0.4), "argue": ("rustle", 0.1, 0.3), "search": ("rustle", 0.15, 0.3), "read": ("paper", 0.25, 0.45),
    "write": ("paper", 0.3, 0.35), "carry": ("rustle", 0.1, 0.3),
}


def main():
    a = args()
    story = load_json(a.story)
    timeline = load_json(a.timeline)
    global FPS
    FPS = int(timeline.get("fps") or FPS)  # the timing stage's rate: 24, or the 30 an older job was timed at
    shots, total = flat_shots(story, timeline)
    out = a.out if os.path.isabs(a.out) else os.path.join(ROOT, a.out)
    prog = None
    if not a.frames and not a.live:  # full renders and check-only runs report live progress
        from progress import Progress
        prog = Progress(os.path.dirname(out.rstrip("/")), total, story.get("title", ""))
        prog.stage("build", "Building the set, avatars, acting and cameras")

    if not a.live:
        bpy.ops.wm.read_homefile(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 1, total

    global PLACE
    # the rigs this video dresses, loaded before the places fill the file (avatar.preload)
    from collections import Counter
    rigs = Counter((costume.spec_for(c["look"]) if c.get("look") else load_json(f"assets/characters/{c['asset']}.json")["blender"])["rig"]
                   for c in story["characters"])
    if story.get("locations"):
        rigs.update(crowd.rigs(story))
    avatar.preload(rigs)
    if story.get("locations"):  # a scene plan: every place is built from scratch for this video (builder.py)
        LOCS = builder.build_all(story)
        first = next(iter(LOCS.values()))
        where = {sh["index"]: LOCS.get(sh.get("location")) or first for sh in shots}
        for L in LOCS.values():
            for note in L.notes:
                print(f"BUILD note: {note}", flush=True)
    else:
        PLACE = places.for_story(story)  # bedroom, backyard, cave, canyon... (the story's setting)
        PLACE.choose(story.get("id", story.get("title", "story")))  # this video's own version of the place
        PLACE.build()
        PLACE.lights(scary=story["preset"] == "scary")
        LOCS = None
        where = {sh["index"]: PLACE for sh in shots}
    for sh in shots:  # nobody lies down or sits where there is nothing to sit on (staging, acting and the check agree)
        pl = where[sh["index"]]
        can_sit = bool(pl.BEDS or getattr(pl, "SEATS", []))
        if not pl.BEDS:
            sh["poses"] = {k: ("idle" if v == "sleep" or (v == "sit" and not can_sit) else v) for k, v in (sh.get("poses") or {}).items()}
            sh["faces"] = {k: ("neutral" if v == "sleeping" else v) for k, v in (sh.get("faces") or {}).items()}
    PLACE = where[shots[0]["index"]] if shots else PLACE

    # avatars
    # a character from a scene plan is dressed from its look; the others are ready-made assets
    char_assets = {c["id"]: ({"kind": "monster" if c.get("kind") == "creature" else "kid", "blender": costume.spec_for(c["look"])}
                             if c.get("look") else load_json(f"assets/characters/{c['asset']}.json")) for c in story["characters"]}
    kinds = {cid: d["kind"] for cid, d in char_assets.items()}
    avatars = {}
    for c in story["characters"]:
        used = {s.get("faces", {}).get(c["id"]) for s in shots} - {None}
        avatars[c["id"]] = avatar.build(c["id"], char_assets[c["id"]]["blender"], sorted(used))
        thigh_under(avatars[c["id"]])  # measured now, on the rest pose, before any animation

    hems = {cid: [o for o in av.arm.users_collection[0].all_objects if "_hem" in o.name] for cid, av in avatars.items()}

    # the people who fill each place: passers-by, soldiers, servants (crowd.py)
    extras = crowd.populate(story, LOCS, total, report=lambda m: print(m, flush=True)) if LOCS else {}
    avatar.release()  # (rigs loaded for a crowd that came out smaller)

    # things characters hold (props.py): one of each per character, shown only in the shots where they hold it
    held_items = {}
    for s_ in shots:
        for cid, kind in (s_.get("holds") or {}).items():
            if cid in avatars and kind in props.HELD and (cid, kind) not in held_items:
                held_items[(cid, kind)] = props.attach(avatars[cid], kind, f"held-{cid}-{kind}")
    # a shaker that pours lets its spice fall (shown in the shot loop while it's tipped)
    sprinkles = {k: props.sprinkle(root, f"sprinkle-{k[0]}") for k, root in held_items.items() if k[1] == "shaker"}
    throws = []  # (shot, character, kind, release frame)
    # mess (props.py): whoever is in a shot where something bursts ("splat") ends up covered in it, and so do the extras
    # of that place; a shot's "covered" covers someone too. Built now, on bodies standing at rest, hidden until it lands,
    # and it stays (the funny video: "Dignitaries were covered in red!" over a clean hall)
    mess_of, crowd_mess = {}, {}
    for s_ in shots:
        if s_.get("effect") == "splat":
            m_ = next((props.SPLATTERS[k] for k in (s_.get("holds") or {}).values() if k in props.SPLATTERS), "jam")
            for c in s_["in_frame"]:
                mess_of.setdefault(c, m_)
            crowd_mess.setdefault(getattr(where[s_["index"]], "id", ""), m_)
        for c, m_ in (s_.get("covered") or {}).items():
            mess_of.setdefault(c, m_ if m_ in props.MESSES else "jam")
    drops = {c: props.splatter(avatars[c].arm, c, m_, stable(c) % 97) for c, m_ in mess_of.items() if c in avatars}
    crowd_drops = {lid: [d for j, ex in enumerate(extras.get(lid, [])) for d in props.splatter(ex, ex.name, m_, j * 13 + 5, n=7)]
                   for lid, m_ in crowd_mess.items()}
    splats, burst_gone = [], set()  # (shot, (character, held kind) or None, frame, mess); held things that burst

    # props
    phone_inserts = [s for s in shots if s["shot"] == "insert-prop" and s.get("prop") == "phone"]
    phones = {}
    for s in phone_inserts:
        figs = [(char_assets[i]["blender"] | {"kind": kinds[i]}, s.get("poses", {}).get(i, "idle")) for i in s["in_frame"]]
        ph = build_phone(f"phone_{s['index']}", s.get("on_screen_text"), figs)
        rest_on_set(ph, PLACE.INSERTS["phone"])
        phones[s["index"]] = ph
    held = None
    if any(s.get("prop") == "phone" and s["shot"] != "insert-prop" for s in shots):
        src = phone_inserts[0] if phone_inserts else None
        figs = [(char_assets[i]["blender"] | {"kind": kinds[i]}, src.get("poses", {}).get(i, "idle")) for i in src["in_frame"]] if src else []
        held = build_phone("phone_held", src.get("on_screen_text") if src else None, figs, scale=0.75)
    sneakers = None
    if any(s.get("prop") == "light-up-sneakers" and s["shot"] == "insert-prop" for s in shots):
        sneakers, sneaker_sole, sneaker_light = build_sneakers("sneakers_loose")
        rest_on_set(sneakers, PLACE.INSERTS["light-up-sneakers"])

    cam_data = bpy.data.cameras.new("cam")
    cam_data.sensor_fit = "VERTICAL"
    cam_data.sensor_height = 24
    cam_data.lens = 12 / math.tan(VFOV / 2)
    cam_data.shift_x, cam_data.shift_y = SHIFT_X, SHIFT_Y
    # far enough for every place in the video (a town is seen to the buildings closing its streets), never so far
    # that another place shows: places stand builder.SPACING apart
    cam_data.clip_start, cam_data.clip_end = 0.05, max([200.0] + [getattr(L, "clip", 200.0) for L in (LOCS or {}).values()])
    cam = bpy.data.objects.new("cam", cam_data)
    cam.rotation_mode = "QUATERNION"  # Euler angles flip near straight-down views; quaternions don't
    sc.collection.objects.link(cam)
    sc.camera = cam

    kids = [c["id"] for c in story["characters"] if kinds[c["id"]] == "kid"]
    tempers = {c["id"]: acting.temperament(c, kinds[c["id"]], story.get("preset")) for c in story["characters"]}  # the acting engine
    action_sfx = []  # the sounds of what the characters do on screen: (name, seconds, volume)
    last_pose = {}
    last_act = {}  # character: (shot index, action), to carry an action across a cut (a pour seen again)

    if LOCS:
        switch_places(sc, shots, where, LOCS)
        grow_fire(shots, where, LOCS)
        action_sfx += lightning(sc, shots, where, LOCS)
        shadow_policy(LOCS)
    last_face = {}  # each character's feeling in the shot before (reactions turn on camera)
    for shot in shots:
        f0, n = shot["f0"], shot["n"]
        PLACE = where[shot["index"]]
        staged = stage(story, shot, avatars, kinds)
        staged.update(motion.stage_shadow(shot, PLACE, avatars))  # posed like anyone here, unseen: only their shadow shows
        is_screen_insert = shot["shot"] == "insert-prop" and shot.get("prop") in SCREEN_PROPS
        holder = shot.get("focus") if shot.get("focus") in kids and shot.get("focus") in shot["in_frame"] else \
            next((i for i in shot["in_frame"] if i in kids), None)
        actions = shot.get("actions", {})

        # props visibility for this shot
        for idx, ph in phones.items():
            key_visible(ph, f0, idx == shot["index"])
        holding_phone = shot.get("prop") == "phone" and shot["shot"] != "insert-prop"
        if held:
            key_visible(held, f0, holding_phone)
        if sneakers:
            key_visible(sneakers, f0, shot["shot"] == "insert-prop" and shot.get("prop") == "light-up-sneakers")

        holds = {c: k for c, k in (shot.get("holds") or {}).items() if c in staged and (c, k) in held_items and (c, k) not in burst_gone}
        # something bursts here (a sneeze into the pudding): when, from what, and everyone here covered in it after
        burst_at = {}
        if shot.get("effect") == "splat":
            sneezing = any(a_ == "sneeze" for a_ in actions.values())
            ft = f0 + int(round((acting.sneeze_at(n / FPS) if sneezing else min(0.5, 0.3 * n / FPS)) * FPS))
            src = next(((c, k) for c, k in sorted(holds.items(), key=lambda ck: ck[0] != shot.get("focus")) if k in props.SPLATTERS), None)
            mess = props.SPLATTERS[src[1]] if src else "jam"
            splats.append((shot, src, ft, mess))
            if src:
                burst_gone.add(src)
                burst_at[src[0]] = ft
            for c in shot["in_frame"]:
                if c in drops and c in staged:
                    props.key_mess(drops[c], ft + 5, True)
            props.key_mess(crowd_drops.get(getattr(PLACE, "id", ""), []), ft + 7, True)
        for c, _m in (shot.get("covered") or {}).items():
            if c in drops:
                props.key_mess(drops[c], f0, True)
        for (cid, kind), sp in sprinkles.items():  # the spice falls once the shaker has tipped over (acting.py "pour")
            pours = holds.get(cid) == kind and actions.get(cid) == "pour"
            key_visible(sp, f0, False)
            on = 0 if last_act.get(cid) == (shot["index"] - 1, "pour") else int(0.5 * FPS)  # (from the cut, seen again)
            if pours and n > on + 1:
                key_visible(sp, f0 + on, True)
        for (cid, kind), root in held_items.items():
            shown = holds.get(cid) == kind
            key_visible(root, f0, shown)
            if shown and burst_at.get(cid):
                key_visible(root, burst_at[cid], False)
            if shown and "grip" in root:  # food at the mouth while eating, in the hands otherwise
                eating = actions.get(cid) == "eat" and "mouth" in root
                root.location = tuple(root["mouth"] if eating else root["grip"])
                root.keyframe_insert("location", frame=f0)
                props._const(root)
            act_ = actions.get(cid, "")
            if shown and act_ in ("throw", "hide"):
                gone = f0 + int(n * (0.47 if act_ == "throw" else 0.62))  # leaves the hand / slips into the coat
                key_visible(root, gone, False)
                if act_ == "throw":
                    throws.append((shot, cid, kind, gone))
        for cid, av in avatars.items():
            arm = av.arm
            if cid not in staged or is_screen_insert:
                arm.location = OFFSTAGE
                arm.keyframe_insert("location", frame=f0)
                arm.keyframe_insert("location", frame=f0 + n - 1)
                continue
            loc, rz, lying = staged[cid]
            pose_name = shot.get("poses", {}).get(cid, "idle")
            if pose_name == "sit" and getattr(PLACE, "SEATS", []) and (not PLACE.BEDS or PLACE.BEDS[0].get("world")):
                pose_name = "chair"  # on a chair or a throne: knees bent, feet down
            # a robe's flared hem hangs from the shins when standing; sitting, the robe drapes over the knees instead
            for hem in hems.get(cid, []):
                hem.scale = (0.001,) * 3 if pose_name in ("chair", "sit", "sleep") else (1.0, 1.0, 1.0)
                hem.keyframe_insert("scale", frame=f0)
            phone_here = holding_phone and cid == holder
            if held and phone_here:
                held.parent = arm
                held.parent_type = "BONE"
                held.parent_bone = "Hand.R"
                held.matrix_parent_inverse = Matrix.Identity(4)
                held.location = (0.0, 0.55, -0.25)
                held.rotation_euler = (math.radians(-80), 0, math.radians(180))
            # sneaker glow (worn)
            if av.glow_value is not None:
                wearing = av.spec.get("glow_shoes") or (shot.get("prop") in WEARABLE and cid == holder)
                for gv, _gc in getattr(av, "glows", None) or [(av.glow_value, av.glow_color)]:  # both feet
                    gv.outputs[0].default_value = 1.0 if wearing else 0.0
                    gv.outputs[0].keyframe_insert("default_value", frame=f0)
            face = shot.get("faces", {}).get(cid, "neutral")
            # a reaction on camera (overhaul P2): when the feeling changes between shots, the old face holds for a
            # moment and then turns, so the viewer sees the character react instead of a cut to a new face
            prev = last_face.get(cid)
            onset = f0
            if prev and prev != face and n > FPS and "sleeping" not in (prev, face):
                av.key_face(prev, f0)
                onset = f0 + int(FPS * 0.25)
            av.key_face(face, onset)
            last_face[cid] = face
            for cue in shot.get("_face_cues") or []:  # round 4: the face turns on the word that names the feeling
                if cue.get("who") != cid:
                    continue
                try:
                    at = min(f0 + n - 2, max(f0 + 2, 1 + int(round(float(cue["at"]) * FPS))))
                    av.key_face(cue.get("from") or face, f0)
                    av.key_face(cue["face"], at)
                    onset, face = at, cue["face"]  # blinks below go back to the new face
                    last_face[cid] = face
                except Exception as e:
                    print(f"face cue skipped: {e}", flush=True)
            if actions.get(cid) == "sneeze" and n > 8:  # eyes squeezed shut at the CHOO, then the shot's face
                fs = f0 + int(round(acting.sneeze_at(n / FPS) * FPS))
                av.key_face("sleeping", max(onset + 1, fs - 2))
                av.key_face(face, min(f0 + n - 1, fs + 7))
            # blinking: everyone awake with open eyes, every 2-5 s, now and then twice in a row (the same in every
            # run: a resumed render never mixes two takes). Not with a strong feeling on the face: the blink is one
            # picture, closed eyes and a calm smile, so a terrified face flashed a grin (the Blackwood video); a scared
            # or furious stare doesn't blink
            if face not in ("sleeping", "blink", "sleepy", "scared", "shocked", "worried", "angry") and kinds[cid] != "monster":
                k = 0
                f = onset + int(FPS * (0.5 + stable(cid, shot["index"], "first") % 100 / 100))
                while f + 4 < f0 + n:
                    av.key_face("blink", f)
                    av.key_face(face, f + 3)
                    r = stable(cid, shot["index"], k) % 1000 / 1000
                    f += 6 if r < 0.12 else int(FPS * (2.0 + r * 3.0))  # 12%: a quick double blink
                    k += 1
            # the eyes dart about while they look around, and a held or caught breath shows on the mouth (acting.py)
            if actions.get(cid) in ("look-around", "peek-over-covers") and face not in ("sleeping", "blink"):
                up_ = int(n * acting.PEEK_UP[1]) if actions.get(cid) == "peek-over-covers" else 0  # (once over the covers)
                for i_, v_ in acting.eye_darts(n - up_, FPS, (stable(cid, shot["index"]) % 100) / 10):
                    av.key_look(v_, f0 + up_ + i_)
                av.key_look(0.0, f0 + n)
            breath = acting.mouth_keys(actions.get(cid, ""), n)
            if breath and av.mouth:
                av.key_speaking(True, f0)
                for i_, o_, w_ in breath:
                    av.key_talk(o_, f0 + i_, w_, 0.0)
                av.key_talk(0.0, f0 + n, 1.0, 0.0)
                av.key_speaking(False, f0 + n)
            target_side = 1
            if kinds[cid] == "monster":
                tgt = next((i for i in shot["in_frame"] if kinds[i] == "kid" and shot.get("poses", {}).get(i) == "sleep"), None) \
                    or next((i for i in shot["in_frame"] if kinds[i] == "kid"), None)
                if tgt:
                    d = staged[tgt][0] - loc
                    local_x = d.x * math.cos(rz) + d.y * math.sin(rz)
                    target_side = 1 if local_x > 0 else -1
            s = av.spec["scale"]
            thigh = av.arm.data.bones["Upperleg.L"].length * s
            # whom this character looks at: whoever the shot is about (the one acting or speaking), unless that's them
            look_yaw = None
            focus = shot.get("focus")
            if focus and focus != cid and focus in staged:
                d = staged[focus][0] - loc
                fwd0, left0 = Vector((-math.sin(rz), math.cos(rz), 0)), Vector((-math.cos(rz), -math.sin(rz), 0))
                look_yaw = math.degrees(math.atan2(d.dot(left0), d.dot(fwd0)))
            ctx = {"pose": pose_name, "holding_phone": phone_here, "target_side": target_side, "thigh": thigh,
                   "temper": tempers.get(cid), "holding": holds.get(cid), "look_yaw": look_yaw}
            seed = (stable(cid) % 100) / 10
            act_name = actions.get(cid, "")
            ctx["continued"] = act_name in acting.CARRY_ON and last_act.get(cid) == (shot["index"] - 1, act_name)
            last_act[cid] = (shot["index"], act_name)
            # the sound of it (the acting engine): when a body meets the floor, an arm sweeps, a chair takes the weight
            t0s = (f0 - 1) / FPS
            hit = ACTION_SOUNDS.get(act_name)
            if hit:
                name, when, vol = hit
                action_sfx.append((name, t0s + (when * (n - 1) / FPS if when < 1.0 and act_name in ("stomp", "throw", "fall-shrink") else when), vol))
            if pose_name in ("chair", "sit") and last_pose.get(cid) not in (None, "chair", "sit", "sleep"):
                action_sfx.append(("creak", t0s + 0.05, 0.45))
            last_pose[cid] = pose_name
            path = None
            if act_name in acting.MOVES and not lying and pose_name not in ("chair", "sit", "sleep") \
                    and shot["shot"] not in ("close-up-reaction", "push-in"):
                others = [staged[o][0] for o in staged if o != cid]
                DOOR_EVENTS.clear()
                path = plan_move(act_name, cid, loc, rz, others, n, s, (shot.get("direction") or {}).get(cid))
                for dr, a_, b_ in (DOOR_EVENTS if path else []):
                    print(f"DOOR {dr['name']} {'opens' if open_door(dr, f0, a_, b_) else 'is open'} for {cid} ({act_name}) in shot {shot['index']}", flush=True)
                DOOR_EVENTS.clear()
                ctx["moving"] = bool(path)
                shot.setdefault("_moves", {})[cid] = acting.MOVES[act_name][0] if path else None
                if not path:
                    print(f"MOVE {cid} can't {act_name} cleanly in shot {shot['index']}: stays put", flush=True)
            for i in range(n):
                f = f0 + i
                t = i / max(1, n - 1)
                sec = i / FPS
                pose = acting.base_pose(pose_name, phone_here)
                held_kind = holds.get(cid)
                if held_kind and not props.two_handed(held_kind) and act_name not in ("throw", "read", "write", "carry", "raise"):
                    pose.update(props.hold_pose(held_kind, av))  # the arm holds it out (it rides in the hand)
                dz, dy, k = acting.act(pose, "" if act_name in acting.MOVES else act_name, t, sec, seed, ctx)
                dz += motion.shadow_pose(shot, cid, i, n, pose, s, FPS)  # seen only as a shadow: arms out, walking
                if path:
                    step_pos, rz, amount, phase = path[i]
                    gliding = act_name == "glide"
                    if gliding:
                        dz += (0.09 * math.sin(sec * 2.4 + seed)) * s  # floating, never walking
                    else:
                        dz += acting.walk(pose, phase, amount, run=acting.MOVES[act_name][1] > 5) * s
                    beat = int(phase // math.pi)  # a foot lands every half stride
                    if i and amount > 0.3 and not gliding and beat != int(path[i - 1][3] // math.pi):
                        soft = getattr(PLACE, "land", False) and not getattr(PLACE, "town", False)
                        action_sfx.append((f"step-{'soft' if soft else 'hard'}-{beat % 4 + 1}", (f - 1) / FPS,
                                           0.75 if acting.MOVES[act_name][1] > 5 else 0.5 if act_name not in acting.SNEAKS else 0.25))
                    dz += acting.move_style(pose, act_name, amount) * thigh
                    loc, dy = step_pos, 0.0
                # something held in both hands stays in both hands, whatever else the body does (owner, 2026-12-03:
                # "the hands never touch the object … it looks like it's magically floating"), until a throw lets
                # go of it or it slips into the coat
                if held_kind and props.two_handed(held_kind) and not (act_name == "throw" and t >= 0.47) and not (act_name == "hide" and t >= 0.62) \
                        and not (burst_at.get(cid) and f >= burst_at[cid]):  # (what burst is gone: the arms fly free)
                    up = f"{held_kind}@mouth"
                    pose.update(props.hold_pose(up if act_name == "eat" and up in getattr(av, "hold_poses", {}) else held_kind, av))
                for b, (x, y, z) in pose.items():
                    if b == "Uppertorso":
                        x = -x  # acting.py uses forward-positive torso lean
                    pb = arm.pose.bones[b]
                    pb.rotation_euler = (math.radians(x), math.radians(y), math.radians(z))
                    pb.keyframe_insert("rotation_euler", frame=f)
                    if b.startswith("Lowerarm"):
                        twin = arm.pose.bones.get(b + ".002")
                        if twin:
                            twin.rotation_mode = "XYZ"
                            twin.rotation_euler = pb.rotation_euler
                            twin.keyframe_insert("rotation_euler", frame=f)
                fwd = Vector((-math.sin(rz), math.cos(rz), 0))
                right = Vector((math.cos(rz), math.sin(rz), 0))
                p = loc + fwd * dy + right * (ctx.get("side", 0.0) * s) + Vector((0, 0, dz))  # over the standing foot
                if not lying:  # never pushed into a wall, whatever the action does
                    clearance = 1.9 * s * k
                    w, O = PLACE.ROOM["x"], origin()
                    p.y = max(p.y, O.y + PLACE.ROOM["y_back"] + clearance)
                    p.x = max(O.x - w + clearance, min(O.x + w - clearance, p.x))
                arm.location = p
                arm.rotation_euler = (math.pi / 2 if lying else 0.0, 0.0, rz)
                arm.scale = (s * k,) * 3
                arm.keyframe_insert("location", frame=f)
                arm.keyframe_insert("rotation_euler", frame=f)
                arm.keyframe_insert("scale", frame=f)

        # sneaker colour cycle (worn soles + loose pair)
        for i in range(0, n, 5):
            c = rgb(GLOW[((f0 + i) // 5) % len(GLOW)])
            for av in avatars.values():
                if av.glow_color is not None:
                    for _gv, gc in getattr(av, "glows", None) or [(av.glow_value, av.glow_color)]:  # both feet
                        gc.outputs[0].default_value = c
                        gc.outputs[0].keyframe_insert("default_value", frame=f0 + i)
            if sneakers:
                sneaker_sole.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = c
                sneaker_sole.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].keyframe_insert("default_value", frame=f0 + i)
                sneaker_light.color = c[:3]
                sneaker_light.keyframe_insert("color", frame=f0 + i)

    # nobody passes through anybody (round 5): before thrown things and cameras, which work from where people stand
    separate_characters(sc, shots, avatars, where)
    # covers over whoever lies in a bed, from their pose in each shot (covers.py); before motion, so a sinking mattress
    # takes them down with it
    for line in covers.tuck_all(shots, where, avatars, {s_["index"]: list((s_.get("_beds") or {}).items()) for s_ in shots}):
        print(f"COVERS {line}", flush=True)
    # a knob turning, a bolt sliding, a figure seen only as its shadow (motion.py): from the places as built and posed
    for line in motion.key_all(shots, where, avatars, FPS, lambda av: rig_height(av) * av.spec["scale"]):
        print(f"MOTION {line}", flush=True)

    # thrown things fly from the hand in an arc and are gone when they land (papers into a fire, a stone)
    flyers = []
    for k_, (shot, cid, kind, f_rel) in enumerate(throws):
        av = avatars[cid]
        sc.frame_set(f_rel)
        hand = av.arm.matrix_world @ av.arm.pose.bones["Hand.R"].tail
        rz = av.arm.rotation_euler[2]
        # toward the nearest fire in this place ("into the flames"), else across the frame, never at the camera
        L = where[shot["index"]]
        fires = [o.matrix_world.translation for o in bpy.data.objects if o.name.startswith("fx_burn-") and o.name.split(".")[0].endswith("_flames")
                 and L.root is not None and o.parent is L.root] if hasattr(L, "spec") else []
        fires = [p for p in fires if (p - hand).length < 14.0]
        if fires:
            goal = min(fires, key=lambda p: (p - hand).length)
            fwd = goal - hand
            fwd.z = 0
            fwd = fwd.normalized() * min(1.0, fwd.length / 6.5) if fwd.length > 0.5 else Vector((1, 0, 0))
        else:
            right = Vector((math.cos(rz), math.sin(rz), 0))
            fwd = (right * (1 if hand.x - L.O.x >= 0 else -1) * 0.9 + Vector((0, -0.45, 0))).normalized() if hasattr(L, "O") else right
        fly = props.thrown_copy(kind, f"thrown{k_}-{kind}", sc.collection)
        flyers.append(fly)
        land = int(FPS * 0.7)
        key_visible(fly, 1, False)
        for j in range(land + 1):
            u = j / land
            p = hand + fwd * 6.5 * u + Vector((0, 0, 2.2 * math.sin(math.pi * u) - (hand.z - 0.3) * u))
            fly.location = p
            fly.rotation_euler = (u * 7.0, u * 3.0, rz)
            fly.keyframe_insert("location", frame=f_rel + j)
            fly.keyframe_insert("rotation_euler", frame=f_rel + j)
        key_visible(fly, f_rel, True)
        key_visible(fly, f_rel + land, False)

    # bursts: drops fly from what burst (or from in front of the face) and splat on the floor, inside the place's walls
    for k_, (shot, src, ft, mess) in enumerate(splats):
        L = where[shot["index"]]
        sc.frame_set(ft)
        who = src[0] if src else (shot.get("focus") if shot.get("focus") in avatars else next((c for c in shot["in_frame"] if c in avatars), None))
        if who is None:
            continue
        arm = avatars[who].arm
        if src:
            at = held_items[src].matrix_world.translation.copy()
        else:
            rz = arm.rotation_euler[2]
            at = arm.matrix_world @ arm.pose.bones["Head"].head + Vector((-math.sin(rz), math.cos(rz), 0)) * 0.6
        floor = arm.matrix_world.translation.z
        O, R = getattr(L, "O", ZERO), getattr(L, "ROOM", {"x": 12.0, "y_back": -12.0})
        box = (O.x - R["x"] + 0.3, O.x + R["x"] - 0.3, O.y + R["y_back"] + 0.3, at.y + 3.0)
        flyers += props.burst(f"splat{k_}", sc.collection, mess, at, floor, box, ft, FPS, seed=k_ * 7 + 3)
        action_sfx.append(("splat", (ft - 1) / FPS, 0.8))
        print(f"SPLAT shot {shot['index']}: {('the ' + src[1] + ' of ' + src[0]) if src else 'in front of ' + who} bursts at frame {ft} ({mess})", flush=True)

    # talking mouths (overhaul P2): whoever speaks a line opens their mouth with their own voice, frame by frame
    talk_mouths(timeline, avatars, os.path.dirname(os.path.abspath(a.story if os.path.isabs(a.story) else os.path.join(ROOT, a.story))))

    # constant interpolation: shots cut, never blend into each other
    for ob in [cam, *[av.arm for av in avatars.values()], *phones.values(), *(x for x in (held, sneakers) if x), *[h for hs in hems.values() for h in hs],
               *held_items.values(), *sprinkles.values(), *flyers]:
        ad = ob.animation_data
        if ad and ad.action:
            for fc in _fcurves(ad.action):
                if fc.data_path in ("scale",) and ob not in [av.arm for av in avatars.values()]:  # props and robe hems switch, never grow
                    for kp in fc.keyframe_points:
                        kp.interpolation = "CONSTANT"
    for m in bpy.data.materials:
        if m.node_tree and m.node_tree.animation_data and m.node_tree.animation_data.action:
            for fc in _fcurves(m.node_tree.animation_data.action):
                for kp in fc.keyframe_points:
                    kp.interpolation = "CONSTANT"
    for keys in bpy.data.shape_keys:  # mustaches jump with the face they follow, never slide
        if keys.animation_data and keys.animation_data.action:
            for fc in _fcurves(keys.animation_data.action):
                for kp in fc.keyframe_points:
                    kp.interpolation = "CONSTANT"

    vanish_fog(shots, where)
    if LOCS:
        kept = hide_other_places(shots, where, LOCS)
        if kept:
            print(f"PLACES each of the {len(LOCS)} places in the picture only in its own shots ({kept} objects)", flush=True)
    # the action sounds for the encoder (src/encode.ts mixes them in, under the narration): never two of one kind on top
    # of each other
    events, seen = [], {}
    for name, t, vol in sorted(action_sfx, key=lambda e: e[1]):
        if t - seen.get(name, -9.0) < 0.12:
            continue
        seen[name] = t
        events.append({"name": name, "start": round(t, 3), "volume": vol})
    try:
        with open(os.path.join(os.path.dirname(out.rstrip("/")), "action-sfx.json"), "w") as fh:
            json.dump(events, fh)
        print(f"ACTION SOUNDS {len(events)}", flush=True)
    except OSError as e:
        print(f"ACTION SOUNDS not written: {e}", flush=True)

    # a close-up of an object: extras standing near it step out of the frame for that one shot (an old film-set cheat)
    for shot in shots:
        if shot["shot"] != "detail":
            continue
        L = where[shot["index"]]
        root = getattr(L, "things", {}).get(shot.get("subject") or "")
        if root is None:
            continue
        here = root.matrix_world.translation
        for arm in extras.get(getattr(L, "id", ""), []):
            sc.frame_set(shot["f0"])
            if (arm.matrix_world.translation - here).length < 9.0:
                s_ = arm.scale.copy()
                for f, k in ((shot["f0"] - 1, 1.0), (shot["f0"], 0.0001), (shot["f0"] + shot["n"], 1.0)):
                    if f < 1:
                        continue
                    arm.scale = s_ * k if k < 1 else s_
                    arm.keyframe_insert("scale", frame=f)
                fc_scale = [fc for fc in _fcurves(arm.animation_data.action) if fc.data_path == "scale"]
                for fc in fc_scale:
                    for kp in fc.keyframe_points:
                        kp.interpolation = "CONSTANT"

    # camera: per frame, from the posed characters
    for shot in shots:
        f0, n = shot["f0"], shot["n"]
        PLACE = where[shot["index"]]
        in_avs = [avatars[i] for i in shot["in_frame"] if not (shot["shot"] == "insert-prop" and shot.get("prop") in SCREEN_PROPS)]
        focus = avatars.get(shot.get("focus")) if shot.get("focus") in avatars else None
        acts = shot.get("actions", {})
        kinds_moving = set((shot.get("_moves") or {}).values())
        sc.frame_set(f0 + int(n * 0.94) if kinds_moving & {"in", "forward"} else f0 + 1 if "out" in kinds_moving else f0 + n // 2)
        samples = sorted({f0, f0 + n // 4, f0 + n // 2, f0 + 3 * n // 4, f0 + n - 1})
        film = covers.film(shot, avatars, n, head_anchor) or motion.film(shot, PLACE, n, fit, clamp_room) \
            or (cine(shot, in_avs, focus, f0, n) if shot["shot"] in CINE else None)
        if film is None and shot["shot"] in CINE:  # nothing to film that way (nobody moves, no such object): a wide shot
            shot["_as"] = "wide-player"
        if shot["shot"] == "close-up-reaction" and (focus or in_avs):  # (nobody in it: a view of the place, below)
            base = close_up(focus or in_avs[0], tight=_tight(shot.get("camera") or {}), frames=samples, lean=0.25 * (shot.get("camera") or {}).get("side", 1))
        elif film is None and in_avs:
            base = shot_camera(dict(shot, shot="wide-player") if shot["shot"] in CINE else shot, in_avs, focus)
        elif film is None:  # an empty establishing shot that couldn't be planned: look at the place
            O, w, back, front, h, indoor = _place_box()
            base = (O + Vector((0, front - 2.0 if indoor else 20.0, h * 0.6 if indoor else 10.0)), O + Vector((0, back * 0.5, 2.0)), Vector((0, 0, 1)))
        else:
            base = film[0]
        push_from = None
        if shot["shot"] == "push-in" and focus:
            sc.frame_set(f0)
            wide_shot = dict(shot, shot="wide-player")
            push_from = shot_camera(wide_shot, in_avs, focus)
            sc.frame_set(f0 + n - 1)
            base = close_up(focus, 1.1, frames=[f0 + 3 * n // 4, f0 + n - 1])
        follow = None  # an extreme close-up (the eyes) moves with the face: so close, the head's own moves (chin up for a
        # held breath, slumping on the exhale) took the eyes from the top of the picture to below its middle (2026-12-15)
        if shot["shot"] == "close-up-reaction" and (focus or in_avs) and _tight(shot.get("camera") or {}) < 0.5:
            who_, mid_ = focus or in_avs[0], sc.frame_current
            c_mid = _face_point(who_)  # the face itself: following the middle of the head, a chin raised still lifted the eyes
            follow = []
            for i_ in range(n):
                sc.frame_set(f0 + i_)
                follow.append(_face_point(who_) - c_mid)
            sc.frame_set(mid_)
        punch = shot["shot"] == "close-up-reaction" and focus and kinds.get(shot.get("focus")) == "monster"
        stomp_t = 0.46 if "stomp" in acts.values() else None
        prev_q = None
        for i in range(n):
            f = f0 + i
            t = i / max(1, n - 1)
            sec = i / FPS
            if film:
                pos, tgt, up = film[i][0].copy(), film[i][1].copy(), film[i][2].copy()
            elif push_from:
                e = ease(t)
                pos = push_from[0].lerp(base[0], e)
                tgt = push_from[1].lerp(base[1], e)
                up = push_from[2].lerp(base[2], e).normalized()
            else:
                pos, tgt, up = base[0].copy(), base[1].copy(), base[2].copy()
                pos, tgt = camera_move(pos, tgt, up, (shot.get("camera") or {}).get("move", "dolly-in"), t, shot["shot"])
                if follow:
                    pos, tgt = pos + follow[i], tgt + follow[i]
            dist = (tgt - pos).length
            if punch:  # quick punch-in on the reveal
                k = 1 - ease(min(1.0, sec / 0.18))
                pos = pos + (pos - tgt) * 0.35 * k
            # handheld sway
            sway = dist * (0.004 if shot["shot"] in ("aerial", "establishing") else 0.012)
            off = Vector((noise(1.3, sec * 1.1), noise(2.1, sec * 0.9), noise(3.7, sec * 1.3))) * sway
            pos += off
            tgt += off * 0.4
            # shakes
            strength = 0.0
            if shot.get("effect") == "camera-shake":
                strength = 0.05 * max(0.0, 1 - t * 0.8)
            if shot.get("effect") == "vhs-glitch":
                strength = 0.015
            if stomp_t is not None and t >= stomp_t:
                strength = max(strength, 0.09 * max(0.0, 1 - (t - stomp_t) * 3.5))
            if strength:
                j = Vector((math.sin(f * 1.9) * 0.6 + math.sin(f * 4.3) * 0.4,
                            math.sin(f * 2.7 + 1) * 0.6 + math.sin(f * 5.1) * 0.4, math.sin(f * 3.3) * 0.5)) * dist * strength
                pos += j
                tgt += j * 0.5
            set_cam(cam, pos, tgt, up)
            q = cam.matrix_world.to_quaternion()
            if prev_q is not None and q.dot(prev_q) < 0:  # same rotation, other sign: keep keys continuous
                q.negate()
            prev_q = q.copy()
            cam.rotation_quaternion = q
            cam.keyframe_insert("location", frame=f)
            cam.keyframe_insert("rotation_quaternion", frame=f)

    # render settings
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = 1080, 1920
    sc.render.resolution_percentage = a.percent
    sc.eevee.taa_render_samples = a.samples
    sc.eevee.use_raytracing = True
    sc.eevee.use_shadows = True
    # max detail: full-resolution reflections, soft accurate shadows, bounce light, light through the haze
    rt = sc.eevee.ray_tracing_options
    for attr, val in (("resolution_scale", "1"), ("screen_trace_quality", 0.75), ("trace_max_roughness", 0.6), ("use_denoise", True)):
        try:
            setattr(rt, attr, val)
        except (AttributeError, TypeError):
            pass
    for attr, val in (("shadow_ray_count", 1), ("shadow_step_count", 8), ("shadow_resolution_scale", 1.0),
                      ("use_fast_gi", True), ("fast_gi_method", "GLOBAL_ILLUMINATION"), ("fast_gi_resolution", "2"),
                      ("use_volumetric_shadows", True), ("volumetric_tile_size", "4"), ("volumetric_samples", 64),
                      ("volumetric_end", 60.0)):
        try:
            setattr(sc.eevee, attr, val)
        except (AttributeError, TypeError):
            pass
    bloom(sc)
    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = 0.35
    # blur looks forward from each frame only, and every key on a shot's last frame is CONSTANT,
    # so nothing (camera, characters) slides into the next shot inside the blur: no smears at cuts
    sc.render.motion_blur_position = "START"
    cut_frames = {s["f0"] + s["n"] - 1 for s in shots}
    animated = [cam, *[av.arm for av in avatars.values()]]
    for ob in animated:
        ad = ob.animation_data
        if not (ad and ad.action):
            continue
        for fc in _fcurves(ad.action):
            for kp in fc.keyframe_points:
                if int(round(kp.co.x)) in cut_frames:
                    kp.interpolation = "CONSTANT"
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    sc.render.image_settings.file_format = "PNG"
    os.makedirs(out, exist_ok=True)
    if a.preview:  # owner, 2026-12-02: the whole video in minutes, to judge motion, timing and sound before the final
        sc.render.resolution_percentage = min(a.percent, 40)
        sc.eevee.taa_render_samples = min(a.samples, 6)
        sc.eevee.use_raytracing = False
        sc.render.use_motion_blur = False
        for attr, val in (("use_fast_gi", False), ("volumetric_tile_size", "8"), ("volumetric_samples", 24), ("shadow_resolution_scale", 0.5)):
            try:
                setattr(sc.eevee, attr, val)
            except (AttributeError, TypeError):
                pass

    # Mandatory visual QA. A full render never starts with errors; encode.ts also refuses. A quick preview skips it
    # (it is only for looking; the final render still has to pass).
    import check
    report_path = os.path.join(os.path.dirname(out.rstrip("/")), "visual-check.json")
    if prog and not a.preview:
        prog.stage("check", "Looking for clipping, hidden faces, hidden props, void and camera problems")
    report = {"pass": True, "errors": 0, "warnings": 0, "issues": []} if a.preview else check.run(sc, shots, story, report_path if not a.frames else None)
    if prog and not a.preview:
        prog.checked(report)
    if a.check_only:
        if prog:
            prog.finish_check("Check passed (check only, nothing rendered)") if report["pass"] else prog.fail(f"Visual check failed: {report['errors']} errors")
        sys.exit(0 if report["pass"] else 1)
    if a.storyboard:  # one still per shot, with its words and anything the check found, for the owner to approve
        storyboard(sc, story, shots, report, os.path.join(os.path.dirname(out.rstrip("/")), "storyboard"), prog, a.story)
        sys.exit(0)
    if not report["pass"] and not a.frames:
        print("Visual check failed: fix the errors above. Nothing was rendered.", flush=True)
        if prog:
            prog.fail(f"Visual check failed: {report['errors']} errors. Nothing was rendered.")
        sys.exit(1)
    if a.save:
        bpy.ops.wm.save_as_mainfile(filepath=a.save if os.path.isabs(a.save) else os.path.join(ROOT, a.save))
    if a.live:
        sc.frame_set(1)
        return
    if not a.preview and not a.check_only and not a.storyboard:
        print(f"QUALITY {a.quality}: {apply_quality(sc, a.quality)}", flush=True)
    if a.frames:  # stills for tests and checks
        for f in [int(x) for x in a.frames.split(",") if x]:
            sc.frame_set(f)
            sc.render.filepath = os.path.join(out, f"{f:04d}.png")
            bpy.ops.render.render(write_still=True)
            print(f"FRAME {f}/{total}", flush=True)
    else:
        need_fx = render_all(sc, a, out, total, prog, story, shots)
    if not a.frames:
        if prog:
            prog.stage("effects", "Glitch on the reveal, cut to black at the end")
        if need_fx:
            import post
            post.apply(story, timeline, out, face_anchors(sc, shots, avatars, kinds))
        if prog:
            prog.stage("compose", "Waiting for captions and sound")


def storyboard(sc, story, shots, report, folder, prog, story_path=None):
    """Owner, 2026-11-30: see the plan before the long render. One still from the middle of every shot (small and
    quick), saved with the shot's words and kind and whatever the visual check found, in storyboard/storyboard.json."""
    import glob
    import json as _json
    os.makedirs(folder, exist_ok=True)
    for old in glob.glob(os.path.join(folder, "shot-*.png")):
        os.remove(old)
    words = {b["id"]: b.get("narration") or " ".join(d.get("line", "") for d in b.get("dialogue") or []) for b in story["beats"]}
    keep = (sc.render.resolution_percentage, sc.eevee.taa_render_samples, sc.render.use_motion_blur)
    sc.render.resolution_percentage, sc.eevee.taa_render_samples, sc.render.use_motion_blur = 30, 8, False
    names = {c["id"]: c.get("name", c["id"]) for c in story["characters"]}
    out = []
    for i, sh in enumerate(shots):
        f = sh["f0"] + sh["n"] // 2
        sc.frame_set(f)
        path = os.path.join(folder, f"shot-{i:02d}.png")
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        who = [f"{names.get(c, c)}{' ' + sh['actions'][c] if (sh.get('actions') or {}).get(c) else ''}"
               f"{' holding ' + sh['holds'][c] if (sh.get('holds') or {}).get(c) else ''}" for c in sh.get("in_frame", [])]
        # "words": what the narrator says while this shot is on screen (its whole beat's words when the timeline is older)
        out.append({"index": i, "beat": sh["beat"], "words": sh.get("_words") or words.get(sh["beat"], ""),
                    "beat_words": words.get(sh["beat"], ""), "shot": sh.get("_as") or sh["shot"],
                    "planned": sh["shot"], "location": sh.get("location"), "who": who, "coverage": bool(sh.get("coverage")),
                    "seconds": round(sh["n"] / FPS, 2), "still": os.path.basename(path),
                    "issues": [x["message"] for x in report.get("issues", []) if x.get("shot") == i]})
        print(f"STORYBOARD {i + 1}/{len(shots)}", flush=True)
        if prog:
            prog.stage("render", f"Storyboard: still {i + 1} of {len(shots)}")
            prog.frame(i + 1, path)
    sc.render.resolution_percentage, sc.eevee.taa_render_samples, sc.render.use_motion_blur = keep
    with open(os.path.join(folder, "storyboard.json"), "w", encoding="utf-8") as fh:
        # which plan these stills are of (round 3): the final render's picture-check gate (src/lib/look-gate.ts) only
        # goes by a storyboard of the very story.json it renders
        import hashlib
        sig = None
        if story_path and os.path.exists(story_path):
            with open(story_path, "rb") as sf:
                sig = hashlib.sha256(sf.read()).hexdigest()
        _json.dump({"made_at": time.time(), "story_sha256": sig, "pass": report["pass"], "errors": report["errors"], "warnings": report["warnings"],
                    "shots": out}, fh, indent=1)
    if prog:
        prog.finish_check(f"Storyboard ready: {len(shots)} shots" + ("" if report["pass"] else f", {report['errors']} problems to fix"), mode="storyboard")
    print(f"STORYBOARD done: {folder}", flush=True)


def _fcurves(action):
    try:
        return list(action.fcurves)
    except AttributeError:  # Blender 4.4+ layered actions
        out = []
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    out.extend(bag.fcurves)
        return out


def worker():
    """Another Blender's share of the final render (RENDER_WORKERS): the saved scene, one run of shots in one place at
    a time, the frames claimed one by one with the first Blender (placeholders)."""
    import json
    sc = bpy.context.scene
    load_saved_places(sc)
    stop_following_places()  # (a run at a time, as render_all)
    for a_, b_, here in PLACES["runs"] or [[sc.frame_start, sc.frame_end, None]]:
        show_place(here)
        sc.frame_start, sc.frame_end = a_, b_
        bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    if "--worker" in sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else False:
        worker()
    else:
        main()
