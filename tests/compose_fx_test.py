"""The effects compose.py lays over the picture fill the size the plan gives them (The Uninvited Guest, 2026-12-15:
Blender 5 fits a strip by setting its scale, compose then set the scale outright, and every effect was drawn at its
sprite's pixel size; the red vignette, meant to redden the edges of the frame, was a small red box mid-frame).
Runs the real compose.py on 12 grey frames with one red vignette, then reads the video back.
Run: blender --background --factory-startup --python-exit-code 1 --python tests/compose_fx_test.py"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

import bpy
import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
tmp = tempfile.mkdtemp(prefix="compose-fx-")
try:
    frames = os.path.join(tmp, "frames")
    os.makedirs(frames)
    grey = bpy.data.images.new("grey", 1080, 1920)
    grey.pixels = [0.5, 0.5, 0.5, 1.0] * (1080 * 1920)
    grey.filepath_raw = os.path.join(frames, "0001.png")
    grey.file_format = "PNG"
    grey.save()
    for f in range(2, 13):
        shutil.copy(grey.filepath_raw, os.path.join(frames, f"{f:04d}.png"))
    props = {
        "frames": 12, "fps": 24, "frames_dir": frames, "captions": [], "audio": [], "music": None, "sfx": [],
        "ambience": [], "cards": [], "shots": [{"type": "wide-player", "start": 0}],
        "style": {"mode": "word", "case": "upper", "font": "Inter ExtraBold", "color": "#FFFFFF", "outline": None,
                  "shadow": "#000000", "position": "upper-center"},
        "plan4": {"version": 4, "seconds": 0.5, "shot_starts": [0], "shot_seconds": [0.5],
                  "effects": [{"name": "red-vignette", "shot": 0, "start": 0, "end": 0.5, "strength": 1.0}]},
    }
    with open(os.path.join(tmp, "props.json"), "w", encoding="utf-8") as fh:
        json.dump(props, fh)
    out = os.path.join(tmp, "video.mp4")
    r = subprocess.run([bpy.app.binary_path, "--background", "--factory-startup", "--python-exit-code", "1", "--python",
                        os.path.join(ROOT, "src", "blender", "compose.py"), "--", os.path.join(tmp, "props.json"), out],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0 and os.path.exists(out), f"compose failed:\n{r.stdout[-1500:]}\n{r.stderr[-1500:]}"

    # the video's frame 6 (the vignette at full strength), read with no view transform
    sc = bpy.context.scene
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1080, 1920, 100
    sc.sequence_editor_create()
    strips = sc.sequence_editor.strips if hasattr(sc.sequence_editor, "strips") else sc.sequence_editor.sequences
    strips.new_movie("v", out, 1, 1)
    sc.frame_set(6)
    sc.render.filepath = os.path.join(tmp, "f6.png")
    sc.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(sc.render.filepath)
    px = np.array(im.pixels[:]).reshape(1920, 1080, 4)[::-1, :, :3]  # top row first
    red = px[:, :, 0] - (px[:, :, 1] + px[:, :, 2]) / 2  # how much redder than grey
    edges = np.concatenate([red[:60].ravel(), red[-60:].ravel(), red[:, :60].ravel(), red[:, -60:].ravel()])
    middle = red[760:1160, 400:680]
    print(f"compose fx: red at the edges {edges.mean():.3f}, in the middle {middle.mean():.3f} (max {middle.max():.3f})")
    assert edges.mean() > 0.04, "the red vignette reaches the edges of the frame"
    assert middle.max() < 0.02, "and leaves the middle of the frame as it was (no red box)"
    print("compose fx: ok")
finally:
    shutil.rmtree(tmp, ignore_errors=True)
