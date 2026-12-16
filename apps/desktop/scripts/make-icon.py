"""The app's icon (build-res/icon.png, 1024 px), drawn from shapes: a vertical video frame with a blocky figure in it
and a play badge, on the app's pink-to-violet gradient. Original artwork, no outside images. Run with Blender's own
Python (numpy and image saving built in):
  blender --background --python-exit-code 1 --python apps/desktop/scripts/make-icon.py
"""
import os

import bpy
import numpy as np

N = 1024
y, x = np.mgrid[0:N, 0:N].astype(np.float32) + 0.5


def hexc(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)], dtype=np.float32)


def rbox(cx, cy, hw, hh, r):  # signed distance to a rounded box
    qx, qy = np.abs(x - cx) - hw + r, np.abs(y - cy) - hh + r
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r


def circle(cx, cy, r):
    return np.hypot(x - cx, y - cy) - r


def tri(pts):  # a convex polygon, points clockwise on screen: the largest signed distance to its edges
    d = np.full((N, N), -1e9, dtype=np.float32)
    for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
        ex, ey = bx - ax, by - ay
        ln = (ex * ex + ey * ey) ** 0.5
        d = np.maximum(d, ((x - ax) * ey - (y - ay) * ex) / ln)
    return d


def cover(sd):  # anti-aliased coverage from a signed distance (one pixel of blur)
    return np.clip(0.5 - sd, 0.0, 1.0)


rgb = np.zeros((N, N, 3), dtype=np.float32)
alpha = np.zeros((N, N), dtype=np.float32)


def paint(sd, color, a=1.0):
    global rgb, alpha
    k = cover(sd) * a
    rgb = rgb * (1 - k[..., None]) + (color if np.ndim(color) == 1 else color) * k[..., None]
    alpha = alpha + k * (1 - alpha)


t = np.clip((x * 0.55 + y * 0.45) / N, 0, 1)[..., None]
grad = hexc("#ff5fa2") * (1 - t) + hexc("#7c4dff") * t
bg = rbox(512, 512, 472, 472, 210)
paint(bg, grad)
ink = hexc("#2a2340")
white = hexc("#ffffff")
# the vertical frame of a Short: a soft glass panel and a white outline
paint(rbox(500, 512, 218, 352, 64), white, 0.16)
paint(np.abs(rbox(500, 512, 218, 352, 64)) - 17, white)
# a blocky figure: square head with eyes and a smile, a block body
paint(rbox(500, 418, 118, 112, 26), white)
paint(rbox(456, 404, 15, 24, 7), ink)
paint(rbox(544, 404, 15, 24, 7), ink)
ring = np.abs(circle(500, 430, 52)) - 8
paint(np.maximum(ring, 462 - y), ink)  # its lower half
paint(rbox(500, 652, 138, 92, 26), white)
# the play badge, a ring of the background round it so it sits apart from the frame
paint(circle(738, 790, 136), grad)
paint(circle(738, 790, 118), white)
paint(tri([(704, 728), (806, 790), (704, 852)]), grad)

img = np.dstack([rgb, alpha])[::-1].astype(np.float32)  # Blender's images start at the bottom row
out = os.path.join(os.getcwd(), "apps", "desktop", "build-res", "icon.png")
im = bpy.data.images.new("icon", N, N, alpha=True)
im.pixels = img.ravel()
im.filepath_raw, im.file_format = out, "PNG"
im.save()
print("ICON", out)
