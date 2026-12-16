"""Where a frame's time goes, on a real story (2026-12-08: shadows turned out to be two thirds of every frame).
Renders the first PROF_FRAMES frames (default 12) the way the final render does, the visual check skipped, and
prints each frame's update / render time and the mean (the first frame compiles shaders: left out of the mean).

  blender --background --python-exit-code 1 --python tools/profile-render.py -- --story jobs/<id>/story.json
      --timeline jobs/<id>/timeline.json --out <scratch folder> [--quality fast|standard] [--preview] [--percent 50]

PROF_SET="name=value;..." tries settings on top: taa=8, blur=0, rt=0, gi=0, bloom=0, shadows=0, lightshadow=0,
fxhide=1, fxshadow=0, noshadow=fill,rim (lights whose names start so), sres=0.5, volsamp=16, pct=100.
PROF_LIGHTS=1 lists the lights. OLD_SHADOWS=1 renders with every light casting shadows (before 1.0.6).
The --out folder is emptied of earlier frames: never point it at a job's frames.
"""
import os, sys, time
sys.path.insert(0, os.path.join(os.getcwd(), "src", "blender"))
import bpy
import check
check.run = lambda *a, **k: {"pass": True, "errors": 0, "warnings": 0, "issues": []}
import render
N = int(os.environ.get("PROF_FRAMES", "12"))
orig = render.render_all
marks = []

def mk(name):
    def h(scene, *_):
        marks.append((name, scene.frame_current, time.perf_counter()))
    return h

def limited(sc, a, out, total, prog, story=None, shots=None):
    first = int(os.environ.get("PROF_FROM", "1"))
    render.FIRST_FRAME = first  # only frames first.. are rendered (before, PROF_FROM rendered every frame from 1)
    hs = [(bpy.app.handlers.frame_change_pre, mk("fc_pre")), (bpy.app.handlers.frame_change_post, mk("fc_post")),
          (bpy.app.handlers.render_pre, mk("r_pre")), (bpy.app.handlers.render_post, mk("r_post")), (bpy.app.handlers.render_write, mk("write"))]
    for lst, h in hs:
        lst.append(h)
    for item in filter(None, os.environ.get("PROF_SET", "").split(";")):  # settings to try: name=value
        k, v = item.split("=")
        if k == "blur": sc.render.use_motion_blur = v == "1"
        elif k == "taa": sc.eevee.taa_render_samples = int(v)
        elif k == "rt": sc.eevee.use_raytracing = v == "1"
        elif k == "gi": sc.eevee.use_fast_gi = v == "1"
        elif k == "bloom": sc.render.use_compositing = v == "1"
        elif k == "vol": sc.eevee.volumetric_tile_size = v
        elif k == "pct": sc.render.resolution_percentage = int(v)
        elif k == "rtscale": sc.eevee.ray_tracing_options.resolution_scale = v
        elif k == "shadow": sc.eevee.shadow_resolution_scale = float(v)
        elif k == "png": sc.render.image_settings.compression = int(v)
        elif k == "rgb": sc.render.image_settings.color_mode = "RGB"
        elif k == "cdev": sc.render.compositor_device = v
        elif k == "shadows": sc.eevee.use_shadows = v == "1"
        elif k == "volsamp": sc.eevee.volumetric_samples = int(v)
        elif k == "tex": sc.render.use_simplify = True; sc.render.simplify_image_texture_limit = v  # e.g. 1024
        elif k == "fxshadow":
            for o in bpy.data.objects:
                if o.name.startswith("fx_"): o.visible_shadow = v == "1"
        elif k == "fxhide":
            for o in bpy.data.objects:
                if o.name.startswith("fx_") and o.type == "MESH": o.hide_render = True
        elif k == "lightshadow":
            for l in bpy.data.lights: l.use_shadow = v == "1"
        elif k == "noshadow":  # lights whose name starts with any of these cast no shadow
            for o in bpy.data.objects:
                if o.type == "LIGHT" and any(o.name.startswith(x) for x in v.split(",")): o.data.use_shadow = False
        elif k == "noshadowfx":
            for o in bpy.data.objects:
                if o.type == "LIGHT" and o.name.startswith("fx_"): o.data.use_shadow = False
        elif k == "hidezero":  # lights off in this shot (another place's) left out of the render entirely
            for o in bpy.data.objects:
                if o.type == "LIGHT" and o.data.energy <= 0: o.hide_render = True
        elif k == "sres": sc.eevee.shadow_resolution_scale = float(v)
        elif k == "srays": sc.eevee.shadow_ray_count = int(v); sc.eevee.shadow_step_count = int(v) * 4
        elif k == "allplaces":  # every place in every frame again (before 2026-12-09's hide_other_places), to compare
            n_ = 0
            render.stop_following_places()  # (places are shown by frame, not keyed, since 2026-12-14)
            for objs in render.PLACES["own"].values():
                for o in objs:
                    o.hide_render = False
                    n_ += 1
            render.PLACES["own"], render.PLACES["runs"] = {}, []
            print(f"PROF allplaces: {n_} objects in every frame again", flush=True)
        elif k in ("hideplaces", "cull"):  # what no frame here can see, left out: other places (they stand SPACING apart),
            # and with cull also whatever of this place is outside the camera's view in every frame measured
            import builder
            from bpy_extras.object_utils import world_to_camera_view
            from mathutils import Vector
            fr = list(range(first, first + N))
            sc.frame_set(first)
            here = round(sc.camera.matrix_world.translation.x / builder.SPACING)
            views = []
            for f in fr[:: max(1, len(fr) // 4)] + [fr[-1]]:
                sc.frame_set(f)
                views.append(f)
            hidden = 0
            for o in bpy.data.objects:
                if o.type not in ("MESH", "CURVE", "VOLUME") or o.hide_render:
                    continue
                p = o.matrix_world.translation
                if round(p.x / builder.SPACING) != here and o.parent is None or (o.parent is not None and round(o.matrix_world.translation.x / builder.SPACING) != here):
                    o.hide_render = True
                    hidden += 1
            if k == "cull":
                margin = float(v) if v not in ("1", "") else 0.15
                for o in bpy.data.objects:
                    if o.type != "MESH" or o.hide_render or o.name.startswith(("fx_", "mess_")):
                        continue
                    seen = False
                    for f in views:
                        sc.frame_set(f)
                        cs = [world_to_camera_view(sc, sc.camera, o.matrix_world @ Vector(c)) for c in o.bound_box]
                        if any(c.z > 0 for c in cs) and not (all(c.x < -margin for c in cs) or all(c.x > 1 + margin for c in cs)
                                                              or all(c.y < -margin for c in cs) or all(c.y > 1 + margin for c in cs)):
                            seen = True
                            break
                    if not seen:
                        o.hide_render = True
                        hidden += 1
            sc.frame_set(first)
            print(f"PROF {k}: {hidden} objects left out (place {here})", flush=True)
        elif k == "bevel":
            for o in bpy.data.objects:
                for m in list(o.modifiers):
                    if m.type in ("BEVEL",): m.show_render = v == "1"
    dg = bpy.context.evaluated_depsgraph_get()
    tris = sum(len(o.evaluated_get(dg).data.loop_triangles) if False else 0 for o in [])
    meshes = [o for o in bpy.data.objects if o.type == "MESH" and not o.hide_render]
    tri = 0
    for o in meshes:
        try:
            me = o.evaluated_get(dg).to_mesh(); me.calc_loop_triangles(); tri += len(me.loop_triangles); o.evaluated_get(dg).to_mesh_clear()
        except Exception:
            pass
    lights = [o for o in bpy.data.objects if o.type == "LIGHT"]
    print("PROF scene", len(meshes), "meshes", tri, "triangles", len(lights), "lights", sum(1 for o in lights if o.data.use_shadow), "with shadows", sum(1 for o in meshes if o.name.startswith("fx_")), "fx", sum(1 for o in meshes if any(m.type == "BEVEL" for m in o.modifiers)), "bevelled", flush=True)
    if os.environ.get("PROF_LIGHTS"):
        for o in lights:
            print("PROF light", o.name, o.data.type, round(o.data.energy, 1), "shadow" if o.data.use_shadow else "-", tuple(round(v, 1) for v in o.matrix_world.translation), flush=True)
    print("PROF settings", os.environ.get("PROF_SET", "standard"), "pct", sc.render.resolution_percentage, "taa", sc.eevee.taa_render_samples, "rt", sc.eevee.use_raytracing, "blur", sc.render.use_motion_blur, "comp", sc.render.use_compositing, flush=True)
    t0 = time.perf_counter()
    try:
        r = orig(sc, a, out, first + N - 1, prog, story, shots)
    finally:
        for lst, h in hs:
            lst.remove(h)
    t1 = time.perf_counter()
    by = {}
    for name, f, t in marks:
        by.setdefault(f, {})[name] = t
    rows = []
    for f in sorted(by):
        m = by[f]
        if all(k in m for k in ("fc_pre", "fc_post", "r_pre", "r_post", "write")):
            rows.append((f, m["fc_post"] - m["fc_pre"], m["r_pre"] - m["fc_post"], m["r_post"] - m["r_pre"], m["write"] - m["r_post"]))
    for f, ev, gap, rend, wr in rows:
        print(f"PROF frame {f}: update {ev:.2f}s  gap {gap:.2f}s  render {rend:.2f}s  write {wr:.2f}s", flush=True)
    rows = rows[1:]  # the first frame compiles the shaders
    if rows:
        k = len(rows)
        print(f"PROF mean of {k}: update {sum(r[1] for r in rows)/k:.2f}  gap {sum(r[2] for r in rows)/k:.2f}  render {sum(r[3] for r in rows)/k:.2f}  write {sum(r[4] for r in rows)/k:.2f}  frames 2+ {sum(r[3] for r in rows)/k + sum(r[1] for r in rows)/k:.2f} s/frame", flush=True)
    return r

render.render_all = limited
if os.environ.get("OLD_SHADOWS"):
    render.shadow_policy = lambda locs: None
render.main()
