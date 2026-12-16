"""Round 4 (2026-12-11): the pictures the 2D effects are made of (fix 7), drawn in plain Python as PNGs with an alpha
channel, so the app needs no image files for them. compose.py draws them once per video into jobs/<id>/fx/.

  puff      a soft grey-white cloud (someone arrives)          ring      a white ring (a fall, a stomp)
  sparks    small bright orange streaks (falling sparks)       embers    small glowing orange dots (drifting embers)
  glow      a soft warm round glow (the planted thing)         vignette  red at the edges, clear in the middle (danger)

Run: python3 tests/plan4_helpers_test.py
"""
import math
import os
import random
import struct
import zlib


def write_png(path, w, h, pixel):
    """pixel(x, y) -> (r, g, b, a), each 0-255."""
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        for x in range(w):
            raw.extend(pixel(x, y))

    def chunk(kind, data):
        c = struct.pack(">I", len(data)) + kind + data
        return c + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    with open(path, "wb") as fh:
        fh.write(b"\x89PNG\r\n\x1a\n")
        fh.write(chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)))
        fh.write(chunk(b"IDAT", zlib.compress(bytes(raw), 6)))
        fh.write(chunk(b"IEND", b""))


def _clamp(v):
    return max(0, min(255, int(v)))


def _puff(n=256):
    rnd = random.Random(4)
    blobs = [(n / 2 + rnd.uniform(-0.22, 0.22) * n, n / 2 + rnd.uniform(-0.14, 0.14) * n, rnd.uniform(0.14, 0.24) * n) for _ in range(9)]

    def px(x, y):
        a = 0.0
        for bx, by, r in blobs:
            d = math.hypot(x - bx, y - by) / r
            a = max(a, 1 - d * d) if d < 1 else a
        return (238, 238, 242, _clamp(a * 235))
    return n, n, px


def _ring(n=256):
    def px(x, y):
        d = math.hypot(x - n / 2, y - n / 2) / (n / 2)
        a = max(0.0, 1 - abs(d - 0.82) / 0.07)
        return (255, 255, 255, _clamp(a * 255))
    return n, n, px


def _dots(w, h, count, seed, streak):
    rnd = random.Random(seed)
    pts = [(rnd.uniform(0, w), rnd.uniform(0, h), rnd.uniform(1.2, 2.6)) for _ in range(count)]
    grid = {}
    for p in pts:
        grid.setdefault((int(p[0]) // 16, int(p[1]) // 16), []).append(p)

    def px(x, y):
        a = 0.0
        for gx in (x // 16 - 1, x // 16, x // 16 + 1):
            for gy in (y // 16 - 1, y // 16, y // 16 + 1):
                for cx, cy, r in grid.get((gx, gy), ()):
                    dy = (y - cy) / (streak if y < cy else 1)
                    d = math.hypot(x - cx, dy) / r
                    if d < 1:
                        a = max(a, 1 - d)
        return (255, _clamp(150 + 80 * a), 40, _clamp(a * 255))
    return w, h, px


def _glow(n=256):
    def px(x, y):
        d = math.hypot(x - n / 2, y - n / 2) / (n / 2)
        a = max(0.0, 1 - d) ** 2
        return (255, 222, 140, _clamp(a * 200))
    return n, n, px


def _vignette(w=135, h=240):
    def px(x, y):
        dx, dy = (x - w / 2) / (w / 2), (y - h / 2) / (h / 2)
        d = math.sqrt(dx * dx * 0.9 + dy * dy * 0.75)
        a = max(0.0, min(1.0, (d - 0.55) / 0.55))
        return (190, 10, 10, _clamp(a * a * 210))
    return w, h, px


SPRITES = {
    "puff": _puff,
    "ring": _ring,
    "sparks": lambda: _dots(270, 480, 70, 7, 5.0),
    "embers": lambda: _dots(270, 480, 90, 11, 1.0),
    "glow": _glow,
    "vignette": _vignette,
}


def make_sprites(folder, names=None):
    """{name: path} for the sprites asked for (all when None), drawn once; a file already there is kept."""
    os.makedirs(folder, exist_ok=True)
    out = {}
    for name in names or SPRITES:
        path = os.path.join(folder, f"{name}.png")
        if not os.path.isfile(path):
            w, h, px = SPRITES[name]()
            write_png(path, w, h, px)
        out[name] = path
    return out
