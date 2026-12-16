"""A cave: a rocky chamber with stalactites and stalagmites, glowing crystals, a lantern and drifting haze.
Every video gets its own chamber shape and crystal colours (seeded)."""

import math
import random

import bmesh
from mathutils import Vector, noise

from common import collection, material
import outdoor as K

COLLECTION = "set_cave"
ROOM = {"x": 12.0, "y_back": -18.0, "y_front": 15.0, "wall_h": 13.0, "y_max": 15.0}  # inside the rock all round (y_max: the camera never leaves it)
BEDS = []
STAND = [(4.2, -1.5), (-3.4, -0.4), (6.2, 1.6)]  # wider than the bedroom: everyone stands, well clear of the CONFRONT kid
CONFRONT = {"kid": (1.2, -0.6), "monster": (-1.4, -4.6)}
LURK = (0.0, -8.0)
INSERTS = {"phone": {"loc": (3.2, -3.4, 0.0), "rot": (0.0, 0.0, -0.4)}, "light-up-sneakers": {"loc": (-0.5, 0.7, 0.0), "rot": (0.0, 0.0, 0.5)}}
SEED = 1
PALETTES = [
    {"rock": ("#5A5566", "#2E2A36"), "floor": ("#4A4552", "#2A2630"), "crystal": ["#5FE1FF", "#B07CFF"]},
    {"rock": ("#5E5248", "#30282A"), "floor": ("#4E443C", "#2C2422"), "crystal": ["#FF8A5C", "#FFD15C"]},
    {"rock": ("#4C5A58", "#26302F"), "floor": ("#3E4A48", "#222A29"), "crystal": ["#6CFFB0", "#5FE1FF"]},
]
P = PALETTES[0]


def choose(seed_text):
    import hashlib
    global SEED, P
    SEED = int(hashlib.sha1(seed_text.encode()).hexdigest(), 16) % 100000
    P = PALETTES[SEED % len(PALETTES)]
    return P


def _chamber(col, mat):
    """An inside-out lumpy dome around the staging area (walls and ceiling), open to nothing: no void."""
    off = Vector((SEED * 1.3, SEED * 2.9, 0))

    def build(bm):
        bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=32, radius=1.0)
        for v in bm.verts:
            d = v.co.copy()
            n = noise.noise(d * 2.2 + off) * 0.18 + noise.noise(d * 6.0 + off) * 0.06
            v.co = Vector((d.x * 21 * (1 + n), d.y * 27 * (1 + n) - 2, max(d.z, -0.05) * 20 * (1 + n)))
        for f in bm.faces:
            f.normal_flip()
    return K._mesh("shell_cave", col, mat, build)  # encloses everything: the check treats "shell_" specially


def _ceiling(shell, x, y):
    """Height of the cave roof above (x, y)."""
    hit, loc, _n, _i = shell.ray_cast(Vector((x, y, 2.0)), Vector((0, 0, 1)))
    return loc.z if hit else 15.0


def build():
    col = collection(COLLECTION)
    rnd = random.Random(SEED)
    floor = K.ground_mat("cave_floor", *P["floor"], scale=0.5, bump=0.5)
    K.ground("ground", col, floor, size=70, rough=0.9, seed=SEED)
    rockm = K.rock_mat("cave_rock", *P["rock"])
    shell = _chamber(col, rockm)
    # stalactites (ceiling) and stalagmites (floor), never over or in the staging area
    floor_spots, roof_spots = K.Spots(), K.Spots()
    n = 0
    for k in range(46):
        x, y = rnd.uniform(-14, 14), rnd.uniform(-20, 16)
        spots = roof_spots if k % 2 else floor_spots
        px, py = (x * 0.8, y * 0.8) if k % 2 else (x, y)
        if not K.clear_of_stage(px, py, 1.0) or not spots.take(px, py, 1.3):
            continue
        h = rnd.uniform(2.0, 5.5)
        cone = K._mesh(f"stalagmite{n}", col, rockm, lambda bm: bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=rnd.uniform(0.5, 1.2), radius2=0.05, depth=h))
        if k % 2:
            cone.name = f"ceiling_stalactite{n}"
            top = _ceiling(shell, x * 0.8, y * 0.8)  # hangs from the real rock, its root inside it (never floating)
            cone.location = (x * 0.8, y * 0.8, top + 0.35 - h / 2)
            cone.rotation_euler = (math.pi, 0, 0)
        else:
            cone.location = (x, y, K.height(x, y) + h / 2 - 0.15)
        n += 1
    # crystals with their own glow, and a lantern on a rock for faces
    m = 0
    # two clusters always sit in the background the camera looks at; the rest are scattered
    spots_xy = [(rnd.uniform(-5, -2.5), rnd.uniform(-16, -12.5)), (rnd.uniform(2.5, 5.5), rnd.uniform(-18, -13.5))]
    spots_xy += [(rnd.uniform(-12, 12), rnd.uniform(-20, 8)) for _ in range(7)]
    for k, (x, y) in enumerate(spots_xy):
        if not K.clear_of_stage(x, y, 1.5) or not floor_spots.take(x, y, 1.4):
            continue
        c = P["crystal"][k % len(P["crystal"])]
        cm = material(f"crystal{k % 2}", c, 0.15, emission=c, strength=12.0)
        a0 = rnd.random() * math.tau
        for j in range(3):
            h = rnd.uniform(1.4, 3.0)
            a = a0 + j * math.tau / 3  # shards fan out around the cluster: two never share a spot
            cr = K._mesh(f"crystalcluster{m}_shard{'abc'[j]}", col, cm, lambda bm: bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.32, radius2=0.0, depth=h))
            cx, cy = x + math.cos(a) * 0.38, y + math.sin(a) * 0.38
            cr.location = (cx, cy, K.height(cx, cy) + h / 2 - 0.12)
            cr.rotation_euler = (-math.sin(a) * rnd.uniform(0.15, 0.4), math.cos(a) * rnd.uniform(0.15, 0.4), 0)  # leaning outward
        K.light(f"crystal_glow{m}", "POINT", (x, y, 1.8), 380, c, shadow_soft_size=0.8)
        m += 1
    K.rock("lantern_rock", col, rockm, (5.2, -6.5, 0), (0.9, 0.9, 0.7), SEED + 3, on_ground=True)
    lamp = material("lantern_glass", "#FFC870", 0.2, emission="#FFB050", strength=12)
    lan = K._mesh("lantern", col, lamp, lambda bm: bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=0.25, radius2=0.2, depth=0.5))
    lan.location = (5.2, -6.5, 0.9 * 0.7 * 2 * 0.75 + 0.25)
    return col


def lights(scary=True):
    K.world("#0E1020", 0.25, haze=0.004 if scary else 0.0015)  # a little haze for depth; more hides the monster
    K.light("lantern_light", "POINT", (5.2, -6.5, 2.1), 900, "#FFB868", shadow_soft_size=0.4)
    K.light("cave_bounce", "AREA", (0, 14, 3), 500 if scary else 900, "#FFD2A0", aim=(0, -2, 3), size=10.0)  # warm floor bounce on faces
    # a shaft of light from a crack in the ceiling straight down on the stage (the far walls stay dark)
    K.light("cave_fill", "AREA", (0, -1, 14.5), 1400 if scary else 2400, "#9FB8FF", aim=(0, -2.5, 0), size=9.0)
    K.light("cave_rim", "SPOT", (-1.0, -15.0, 9.0), 4200 if scary else 3600, "#8FB0FF", aim=(-1.0, -5.0, 3.0),
            spot_size=math.radians(55), spot_blend=0.7, shadow_soft_size=1.0)  # outlines the dark monster against the dark cave
    K.character_lights(scary)
