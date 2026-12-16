"""A backyard: grass, a wooden fence, the back of the house with a lit door and windows, a big tree, a swing set,
bushes and flower beds. Funny stories get a sunny afternoon; scary stories get night with a porch light.
Each video gets its own house colour, fence and plant layout (seeded)."""

import math
import random

import bpy

from common import box, collection, cylinder, fabric, material, plastic, sphere, wood
import outdoor as K

COLLECTION = "set_backyard"
ROOM = {"x": 30.0, "y_back": -40.0, "y_front": 40.0, "wall_h": 50.0}
BEDS = []
STAND = [(4.2, -1.5), (-3.4, -0.4), (6.2, 1.6)]  # wider than the bedroom: everyone stands, well clear of the CONFRONT kid
CONFRONT = {"kid": (1.2, -0.6), "monster": (-1.4, -4.6)}
LURK = (0.0, -8.0)
INSERTS = {"phone": {"loc": (3.2, -3.4, 0.0), "rot": (0.0, 0.0, -0.4)}, "light-up-sneakers": {"loc": (-0.5, 0.7, 0.0), "rot": (0.0, 0.0, 0.5)}}
SEED = 1
PALETTES = [
    {"house": ("#E9E2D0", "#D8CFB8"), "trim": "#FFFFFF", "door": "#3E6E9E", "fence": ("#B08A5E", "#8A6640"), "grass": ("#6DBA55", "#418B3A")},
    {"house": ("#F2D8B8", "#E2C49E"), "trim": "#FFFFFF", "door": "#C8423A", "fence": ("#E8E4DA", "#CFC9BC"), "grass": ("#78C25A", "#4A9440")},
    {"house": ("#B8CFE0", "#A2BDD2"), "trim": "#F7F7F2", "door": "#E0A030", "fence": ("#9E7A52", "#7A5A38"), "grass": ("#66B04E", "#3E8238")},
]
P = PALETTES[0]
SCARY = False


def choose(seed_text):
    import hashlib
    global SEED, P
    SEED = int(hashlib.sha1(seed_text.encode()).hexdigest(), 16) % 100000
    P = PALETTES[SEED % len(PALETTES)]
    return P


def build():
    col = collection(COLLECTION)
    rnd = random.Random(SEED)
    grass = K.ground_mat("grass", *P["grass"], scale=0.45, bump=0.4)
    K.ground("ground", col, grass, size=170, rough=1.0, seed=SEED)
    # the back of the house, across the back of the yard
    siding = wood("siding", P["house"][0], P["house"][1], 0.7, "X", scale=0.25)
    trim = plastic("house_trim", P["trim"], 0.4)
    hy = -18.0
    box("wall_house", (44, 1.0, 14.5), (0, hy - 0.5, 6.75), siding, col, 0)  # its foot sits into the ground
    box("wall_house_roof", (46, 4.5, 1.2), (0, hy + 0.9, 14.3), plastic("roof", "#4A4F5C", 0.6), col, 0.1)
    box("house_door", (3.2, 0.25, 5.9), (2.5, hy + 0.12, 3.45), plastic("house_door", P["door"], 0.35), col, 0.06)
    sphere("house_knob", 0.14, (1.3, hy + 0.32, 3.0), plastic("brass", "#D9B26A", 0.3), col)
    for k, x in enumerate((-9.0, 11.0)):
        box(f"house_win{k}", (4.6, 0.3, 3.6), (x, hy + 0.15, 7.5), trim, col, 0.05)
        # night: warm lit rooms; day: dark glass that reflects the sky (a glowing window in daylight looks fake)
        glass = material(f"house_glass{k}", "#FFD490", 0.2, emission="#FFD490", strength=3.5) if SCARY else material(f"house_glass{k}", "#2E4A66", 0.05)
        box(f"house_glass{k}", (4.0, 0.06, 3.0), (x, hy + 0.33, 7.5), glass, col, 0)
    box("house_step", (5.0, 2.0, 0.6), (2.5, hy + 1.0, 0.2), plastic("step", "#9C9A94", 0.7), col, 0.05)
    box("house_lamp", (0.5, 0.4, 0.7), (5.0, hy + 0.2, 7.2), material("porch_lamp", "#FFE0A0", 0.3, emission="#FFC870", strength=10 if SCARY else 1), col, 0.05)
    # fence on both sides
    fw = wood("fence", P["fence"][0], P["fence"][1], 0.6, "Z", scale=0.5)
    for s in (-1, 1):
        x = s * 20.0
        for k in range(16):
            y = hy + 1.5 + k * 2.4
            hgt = 5.1 + 0.4 * ((k + SEED) % 2)
            box(f"fence{'l' if s > 0 else 'r'}_board{k}", (0.25, 2.2, hgt), (x, y, hgt / 2 - 0.1), fw, col, 0.04)
        box(f"fence{'l' if s > 0 else 'r'}_rail", (0.3, 38.6, 0.3), (x - s * 0.28, hy + 20.2, 3.6), fw, col, 0.03)
    # a big tree, a swing set, bushes and flowers (all clear of the staging area)
    bark = K.rock_mat("bark", "#7A5634", "#4E3420")
    leaves = K.leaf_mat("leaves", "#5DAA45", "#2F7A2E")
    K.tree("tree0", col, (12.0, -11.0), 14.0, SEED, bark, leaves)
    if rnd.random() < 0.7:
        K.tree("tree1", col, (-15.5, 8.0), 11.0, SEED + 5, bark, leaves)
    metal = plastic("swing_metal", "#C8423A" if SEED % 2 else "#3E7EC8", 0.35)
    sx, sy = -11.0, -9.0
    for k, (dx, dy) in enumerate(((-2.4, -1.1), (-2.4, 1.1), (2.4, -1.1), (2.4, 1.1))):
        leg = cylinder(f"swing_leg{k}", 0.12, 7.4, (sx + dx * 0.85, sy + dy * 0.75, 3.55), metal, col)
        leg.rotation_euler = (math.atan2(dy * 0.25, 7.2), math.atan2(-dx * 0.15, 7.2), 0)
    cylinder("swing_top", 0.14, 4.6, (sx, sy, 7.05), metal, col, rot=(0, math.pi / 2, 0))
    for k, dx in enumerate((-0.9, 0.9)):
        cylinder(f"swing_rope{k}", 0.03, 4.6, (sx + dx * 0.6, sy, 4.7), plastic("rope", "#E8DCC0", 0.8), col)
    box("swing_seat", (1.6, 0.6, 0.14), (sx, sy, 2.38), plastic("swing_seat", "#2E3A4E", 0.4), col, 0.04)
    # nothing scattered may overlap: trees, the swing set and the path to the door claim their ground first
    spots = K.Spots()
    spots.claim(12.0, -11.0, 1.2)
    if bpy.data.objects.get("tree1_trunk"):
        spots.claim(-15.5, 8.0, 1.1)
    spots.claim(sx, sy, 3.6)
    for k in range(6):
        spots.claim(2.5, hy + 2.6 + k * 1.9, 1.1)
    bushm = K.leaf_mat("bush", "#4E9C3C", "#2C6E2A")
    n = 0
    for k in range(14):
        x, y, size = rnd.uniform(-18, 18), rnd.uniform(hy + 2, 14), rnd.uniform(0.9, 1.8)
        r = size * 1.4  # lumps reach about this far
        if abs(x) > 20 - r - 0.4 or not K.clear_of_stage(x, y, r + 0.5) or not spots.take(x, y, r):
            continue
        K.bush(f"bush{n}", col, bushm, (x, y), size, SEED + k)
        n += 1
    flower_cols = ["#F25C8C", "#FFD24A", "#9B6BFF", "#FF8A3D", "#FFFFFF"]
    for k in range(24):
        x, y = rnd.uniform(-18, 18), hy + rnd.uniform(1.6, 3.2)
        if abs(x - 2.5) < 3 or not spots.ok(x, y, 0.25, gap=0.1):
            continue  # the path to the door stays clear; flowers never grow into a bush (they may touch each other)
        c = flower_cols[k % len(flower_cols)]
        z0 = K.height(x, y)
        cylinder(f"flowerbed_stem{k}", 0.04, 0.8, (x, y, z0 + 0.36), plastic("stem", "#3E8A34", 0.5), col)  # one bed: may touch
        sphere(f"flowerbed_head{k}", 0.2, (x, y, z0 + 0.86), plastic(f"petal{k % len(flower_cols)}", c, 0.4), col, segments=10)
    for k in range(5):
        cylinder(f"path_stone{k}", 0.75, 0.1, (2.5 + rnd.uniform(-0.3, 0.3), hy + 3.2 + k * 1.9, 0.02), K.rock_mat("stone", "#B8B4AA", "#8E8A80"), col, verts=16)
    return col


def lights(scary=True):
    col = collection(COLLECTION)
    if scary:
        K.sky(col, "#060A22", "#1E2A55", stars=True, sun=(0.4, -1.0, 0.5), sun_color="#F4F0D8", sun_size=4.0)
        K.world("#18213F", 0.4, haze=0.003)
        K.light("moon", "SUN", (0, 0, 50), 1.2, "#9DB4FF", aim=(-10, -26, 0), angle=math.radians(1.5))
        K.sky_fill(0.35, "#4A5C9C", (0.5, -0.4, -0.77))
        K.light("porch_light", "POINT", (5.0, -16.6, 7.0), 900, "#FFC070", shadow_soft_size=0.4)
    else:
        K.sky(col, "#4C86D8", "#CFE6F5", sun=(0.5, -0.8, 0.55), sun_color="#FFF6D8", sun_size=6.0)
        K.world("#A8C8E8", 0.9)
        K.light("sun", "SUN", (0, 0, 50), 3.8, "#FFF0D0", aim=(26, -34, 0), angle=math.radians(2.0))  # from behind the camera: the house is lit
        K.sky_fill(1.4, "#B8D4FF", (-0.5, -0.4, -0.77))
    K.character_lights(scary, daylight=not scary)
