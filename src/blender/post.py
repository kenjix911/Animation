"""2D effects applied to rendered frames.

  vhs-glitch     RGB split, torn bars, scanlines, grain (the scary reveal)
  zoom-punch     a fast comedic zoom onto the face, held for the shot
  speed-lines    anime lines rushing in toward the face (shock, a big realisation)
  freeze-frame   the moment freezes with a white flash (pair with record-scratch)
  impact-burst   a cartoon starburst pops beside the head (a bonk, a fall)
  splat          something bursts (render.py throws its drops): the starburst pops at that moment, not at the cut
  and the cut-to-black loop ending. Anchors (where the face is on screen) come from render.py.
Writes a stamp so it never applies twice.
blender --background --python src/blender/post.py -- <story.json> <timeline.json> <framesDir>
"""

import json
import os
import sys

import bpy
import numpy as np


COMEDY = ("zoom-punch", "speed-lines", "freeze-frame", "impact-burst", "splat")


def _load(path):
    im = bpy.data.images.load(path)
    w, h = im.size
    px = np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4)
    bpy.data.images.remove(im)
    return px


def _save(path, px):
    h, w = px.shape[:2]
    im = bpy.data.images.new("fx", w, h, alpha=True)
    im.pixels[:] = np.clip(px, 0, 1).ravel()
    im.filepath_raw = path
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)


def _ease_out(t):
    t = min(1.0, max(0.0, t))
    return 1 - (1 - t) ** 3


def _zoom(px, ax, ay, s):
    """Scale the picture by s about the anchor (pixel coords, y up), bilinear, edges clamped."""
    h, w = px.shape[:2]
    # keep the zoomed window inside the frame
    cx = min(max(ax, w / (2 * s)), w - w / (2 * s))
    cy = min(max(ay, h / (2 * s)), h - h / (2 * s))
    xs = cx + (np.arange(w, dtype=np.float32) - w / 2) / s
    ys = cy + (np.arange(h, dtype=np.float32) - h / 2) / s
    x0 = np.clip(np.floor(xs).astype(int), 0, w - 2)
    y0 = np.clip(np.floor(ys).astype(int), 0, h - 2)
    fx = (xs - x0)[None, :, None]
    fy = (ys - y0)[:, None, None]
    a = px[y0][:, x0]
    b = px[y0][:, x0 + 1]
    c = px[y0 + 1][:, x0]
    d = px[y0 + 1][:, x0 + 1]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def _polar(h, w, ax, ay):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dx, dy = xx - ax, yy - ay
    return np.hypot(dx, dy), np.arctan2(dy, dx)


def _speed_lines(px, ax, ay, seed):
    h, w = px.shape[:2]
    r, ang = _polar(h, w, ax, ay)
    rng = np.random.default_rng(seed)
    bins = 1440
    mask = np.zeros(bins, np.float32)
    for th in rng.uniform(-np.pi, np.pi, 70):
        width = rng.uniform(1.0, 3.5)  # in bins (quarter degrees)
        c = int((th + np.pi) / (2 * np.pi) * bins)
        for k in range(-int(width), int(width) + 1):
            mask[(c + k) % bins] = max(mask[(c + k) % bins], 1 - abs(k) / (width + 1))
    idx = ((ang + np.pi) / (2 * np.pi) * bins).astype(int) % bins
    r0 = 0.30 * min(w, h)
    fade = np.clip((r - r0) / (0.25 * min(w, h)), 0, 1)
    a = (mask[idx] * fade * 0.85)[..., None]
    out = px.copy()
    out[..., :3] = px[..., :3] * (1 - a) + a
    return out


def _burst(px, ax, ay, t):
    """Cartoon starburst: pops in over 3 frames, holds, fades from frame 6 to 10."""
    h, w = px.shape[:2]
    pop = [0.0, 0.7, 1.15, 1.0][min(t, 3)] if t < 4 else 1.0
    alpha = 1.0 if t < 6 else max(0.0, 1 - (t - 6) / 4)
    if pop <= 0 or alpha <= 0:
        return px
    R = 0.13 * w * pop
    r, ang = _polar(h, w, ax, ay)
    spikes = 11
    tri = np.abs(((ang + 0.3) * spikes / (2 * np.pi)) % 1.0 - 0.5) * 2  # 0 at a spike tip, 1 between
    edge = R * (1.0 - 0.42 * tri)
    out = px.copy()
    inside = r < edge
    ring = inside & (r > edge * 0.8)
    core = r < edge * 0.45
    for m, col in ((inside, (1.0, 0.86, 0.18)), (ring, (1.0, 0.42, 0.08)), (core, (1.0, 1.0, 0.92))):
        out[m, :3] = out[m, :3] * (1 - alpha) + np.array(col, np.float32) * alpha
    return out


def apply(story, timeline, frames_dir, anchors=None):
    stamp = os.path.join(frames_dir, "fx-applied.json")
    if os.path.exists(stamp):
        print("POST already applied")
        return
    anchors = anchors or {}
    shots = [s for b in story["beats"] for s in b["shots"]]
    fps = timeline["fps"]
    f, glitch, comedy = 1, set(), {}
    for i, (s, sec) in enumerate(zip(shots, timeline["shot_seconds"])):
        n = max(1, round(sec * fps))
        if s.get("effect") == "vhs-glitch":
            glitch.update(range(f, f + n))
        elif s.get("effect") in COMEDY:
            comedy[i] = (s["effect"], f, n)
            if s["effect"] == "splat":  # the burst comes when it bursts (render.py: at the sneeze, else early in the shot)
                try:
                    import acting
                    sneeze = acting.sneeze_at(n / fps)
                except ImportError:
                    sneeze = min(0.75, 0.4 * n / fps)
                k0 = round((sneeze if "sneeze" in (s.get("actions") or {}).values() else min(0.5, 0.3 * n / fps)) * fps)
                comedy[i] = ("splat", f + k0, max(1, n - k0))
        f += n
    total = f - 1
    done = []
    for i, (fx, f0, n) in comedy.items():
        probe = os.path.join(frames_dir, f"{f0:04d}.png")
        if not os.path.exists(probe):
            continue
        h, w = _load(probe).shape[:2]
        ax, ay = anchors.get(i, (0.5, 0.6))
        ax, ay = ax * w, ay * h
        hold = _load(os.path.join(frames_dir, f"{min(f0 + max(1, n // 4), f0 + n - 1):04d}.png")) if fx == "freeze-frame" else None
        for k in range(n):
            path = os.path.join(frames_dir, f"{f0 + k:04d}.png")
            if not os.path.exists(path):
                continue
            if fx == "freeze-frame":
                px = hold.copy()
                g = px[..., :3].mean(axis=2, keepdims=True)
                px[..., :3] = px[..., :3] * 0.75 + g * 0.25  # a little drained of colour
                if k < 3:
                    px[..., :3] = px[..., :3] * (k / 3) + (1 - k / 3)  # white flash
            else:
                px = _load(path)
                if fx == "zoom-punch":
                    px = _zoom(px, ax, ay, 1 + 0.22 * _ease_out(k / 5))
                elif fx == "speed-lines":
                    px = _speed_lines(px, ax, ay, f0 * 31 + k // 2)
                elif fx in ("impact-burst", "splat"):
                    if k > 10:
                        continue
                    px = _burst(px, min(w * 0.85, ax + 0.16 * w), min(h * 0.9, ay + 0.1 * h), k)
            _save(path, px)
            done.append(f0 + k)
    black = set(range(total - 5, total + 1)) if story["ending"]["loop"] == "cut-to-black" else set()
    for fr in sorted(glitch | black):
        path = os.path.join(frames_dir, f"{fr:04d}.png")
        if not os.path.exists(path):
            continue
        im = bpy.data.images.load(path)
        w, h = im.size
        px = np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4)
        if fr in black:
            px[..., :3] = 0.0
        else:
            rng = np.random.default_rng(fr)
            k = max(1, round(9 * w / 1080))
            out = px.copy()
            out[..., 0] = np.roll(px[..., 0], k, axis=1)   # red right
            out[..., 2] = np.roll(px[..., 2], -k, axis=1)  # blue left
            for _ in range(3):  # torn horizontal bars
                y0 = int(rng.integers(0, h - 40))
                bh = int(rng.integers(6, 36) * h / 1920)
                out[y0:y0 + bh, :, :3] = np.roll(out[y0:y0 + bh, :, :3], int(rng.integers(-60, 60) * w / 1080), axis=1)
                out[y0:y0 + bh, :, :3] = np.minimum(1.0, out[y0:y0 + bh, :, :3] * 1.15 + 0.04)
            out[::4, :, :3] *= 0.72  # scanlines
            out[..., :3] += rng.normal(0, 0.035, size=(h, w, 1)).astype(np.float32)  # grain
            m = out[..., :3].mean(axis=2, keepdims=True)
            out[..., :3] = np.clip((out[..., :3] - m) * 1.25 + m, 0, 1)  # saturation
            out[..., :3] = np.clip((out[..., :3] - 0.5) * 1.12 + 0.5, 0, 1)  # contrast
            px = out
        im.pixels[:] = px.ravel()
        im.filepath_raw = path
        im.file_format = "PNG"
        im.save()
        bpy.data.images.remove(im)
        done.append(fr)
    with open(stamp, "w") as fh:
        json.dump({"glitch": sorted(glitch), "black": sorted(black), "comedy": {str(k): v[0] for k, v in comedy.items()}, "processed": done}, fh)
    print(f"POST applied to {len(done)} frames")


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    load = lambda p: json.load(open(p if os.path.isabs(p) else os.path.join(root, p)))
    fd = a[2] if os.path.isabs(a[2]) else os.path.join(root, a[2])
    apply(load(a[0]), load(a[1]), fd)
