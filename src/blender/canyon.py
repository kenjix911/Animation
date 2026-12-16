"""A desert canyon: layered sandstone walls, a sandy floor, boulders, cacti and mesas in the distance.
Funny stories get a warm sunset; scary stories get a starry night. Every video carves its own walls (seeded)."""

import math
import random

from common import collection
import outdoor as K

COLLECTION = "set_canyon"
ROOM = {"x": 30.0, "y_back": -60.0, "y_front": 40.0, "wall_h": 60.0}  # camera bounds (no walls to bump into)
BEDS = []
STAND = [(4.2, -1.5), (-3.4, -0.4), (6.2, 1.6)]  # wider than the bedroom: everyone stands, well clear of the CONFRONT kid
CONFRONT = {"kid": (1.2, -0.6), "monster": (-1.4, -4.6)}
LURK = (0.0, -8.0)
INSERTS = {"phone": {"loc": (3.2, -3.4, 0.0), "rot": (0.0, 0.0, -0.4)}, "light-up-sneakers": {"loc": (-0.5, 0.7, 0.0), "rot": (0.0, 0.0, 0.5)}}
SEED = 1
PALETTES = [
    {"sand": ("#E0A86C", "#B97C47"), "strata": ["#C9663A", "#E09A5B", "#B4532F", "#E8B57A", "#9E4A2C"], "rock": ("#B8734A", "#7E4A2F")},
    {"sand": ("#E8C08A", "#C49862"), "strata": ["#D8894E", "#F0C089", "#C26A3C", "#E6A66A", "#A85A34"], "rock": ("#C9925E", "#8C5E3A")},
    {"sand": ("#D99A7A", "#B07058"), "strata": ["#B85A4A", "#D88A6A", "#9C4A3C", "#E4A88A", "#7E3A32"], "rock": ("#A8645A", "#6E3E38")},
]
P = PALETTES[0]


def choose(seed_text):
    import hashlib
    global SEED, P
    SEED = int(hashlib.sha1(seed_text.encode()).hexdigest(), 16) % 100000
    P = PALETTES[SEED % len(PALETTES)]
    return P


def build():
    col = collection(COLLECTION)
    rnd = random.Random(SEED)
    sand = K.ground_mat("sand", *P["sand"], scale=0.3, bump=0.35)
    K.ground("ground", col, sand, size=170, rough=1.4, seed=SEED)
    strata = K.strata_mat("sandstone", P["strata"], scale=0.9)
    K.cliff("wall_canyon_l", col, strata, 15.5, -75, 45, 30, 5.0, +1, SEED)
    K.cliff("wall_canyon_r", col, strata, -15.5, -75, 45, 30, 5.0, -1, SEED + 7)
    rockm = K.rock_mat("canyon_rock", *P["rock"])
    # mesas far down the canyon, boulders along the walls, rubble
    # three mesas past the end of the walls (y -75), far enough apart that none touch each other or a wall
    for k, (x, y, w) in enumerate(((rnd.uniform(-5, 5), rnd.uniform(-118, -108), rnd.uniform(11, 15)),
                                   (rnd.uniform(-46, -40), rnd.uniform(-96, -88), rnd.uniform(8, 11)),
                                   (rnd.uniform(40, 46), rnd.uniform(-100, -90), rnd.uniform(8, 11)))):
        K.rock(f"mesa_{'abc'[k]}", col, strata, (x, y, 0), (w, w * 0.7, rnd.uniform(14, 22)), SEED + k, squash=1.0, sink=0.1, on_ground=True)
    spots = K.Spots()
    n = 0
    for k in range(40):
        x, y = rnd.uniform(-13, 13), rnd.uniform(-60, 35)
        s = rnd.uniform(0.6, 2.4) if abs(x) > 9 else rnd.uniform(0.4, 1.2)
        if not K.clear_of_stage(x, y, 1.5 + s) or not spots.take(x, y, s * 1.45):
            continue
        K.rock(f"boulder{n}", col, rockm, (x, y, 0), s, SEED * 7 + k, on_ground=True)
        n += 1
    cac = K.leaf_mat("cactus", "#5E9A4A", "#3E7234")
    m = 0
    for k in range(14):
        x, y = rnd.uniform(-12, 12), rnd.uniform(-45, 25)
        if not K.clear_of_stage(x, y, 2.5) or not spots.take(x, y, 1.6):
            continue
        K.cactus(f"cactus{m}", col, cac, (x, y), rnd.uniform(2.5, 4.5), SEED + k)
        m += 1
    return col


def lights(scary=True):
    col = collection(COLLECTION)
    if scary:
        K.sky(col, "#070B24", "#25305E", stars=True, sun=(0.35, -1.0, 0.45), sun_color="#F4F0D8", sun_size=4.0)
        K.world("#1B2448", 0.45, haze=0.002)
        K.light("moon", "SUN", (0, 0, 50), 1.4, "#9DB4FF", aim=(-22, -29, 0), angle=math.radians(1.5))  # high enough to clear the walls
        K.sky_fill(0.5, "#5A6CB0", (0.6, -0.4, -0.7))
    else:
        K.sky(col, "#3E5AA8", "#F6A65E", sun=(-0.3, -1.0, 0.14), sun_color="#FFD9A0", sun_size=8.0)
        K.world("#C99A7A", 0.7, haze=0.0015)
        K.light("sun", "SUN", (0, 0, 50), 4.0, "#FFC88A", aim=(22, -29, 0), angle=math.radians(2.5))  # from behind the camera, high enough that the walls never shade the stage; one sunny wall
        K.sky_fill(2.0, "#B4A6E8", (-0.6, -0.35, -0.72))  # purple sky light on the shaded wall
    K.character_lights(scary, daylight=not scary)
