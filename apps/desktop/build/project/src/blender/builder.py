"""Builds any location a scene plan describes (docs/11-scene-plans.md), from scratch, for every video.

A location is a base (a room, open land or a street) plus a list of kit objects by zone, a time of day, a mood and
the weather. The builder makes the base around the stage (characters stand near the origin facing +Y, cameras look
from +Y), places every object in its zone without overlaps and away from the stage and the camera area, lights the
place, and works out where characters stand and sit. Each location is built at the origin, then moved to its own
spot far from the others (a video can visit several places); the renderer switches each place's lights on only
during its shots. Same seed, same place; another story, another version."""

import hashlib
import math
import random
import re
from types import SimpleNamespace

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

from common import box, collection, material, rgb
import atmos
import kit
import outdoor as K

SPACING = 4000.0  # locations sit this far apart: no camera (clip 200, a town's 1800) ever sees another one
STAND = [(4.2, -1.5), (-3.4, -0.4), (6.2, 1.6)]
CONFRONT = {"kid": (1.2, -0.6), "monster": (-1.4, -4.6)}
LURK = (0.0, -8.0)
KEEP_OUT = {"x": 7.4, "y0": -7.0, "y1": 4.0}  # the stage: characters, the CONFRONT pair and the lurk spot
SIZES = {"small": (16.0, 10.5, 10.0), "medium": (20.0, 11.5, 12.0), "large": (26.0, 13.5, 15.0), "huge": (32.0, 16.0, 18.0)}
FRONT = 22.0  # rooms are open toward the camera: side walls, floor and ceiling reach this far forward

SKIES = {  # time: (top, horizon, stars, sun direction, sun colour, sun energy, world colour, world strength)
    "day": ("#4C86D8", "#CFE6F5", False, (0.5, -0.8, 0.55), "#FFF6D8", 3.8, "#A8C8E8", 0.85),
    "dusk": ("#3E5AA8", "#F6A65E", False, (-0.3, -1.0, 0.16), "#FFD9A0", 3.0, "#C99A7A", 0.65),
    "dawn": ("#7A8EC8", "#F7C6A8", False, (0.4, -1.0, 0.2), "#FFE2C8", 2.6, "#C8B0B8", 0.6),
    "night": ("#060A22", "#1E2A55", True, (0.4, -1.0, 0.5), "#F4F0D8", 1.2, "#18213F", 0.4),
}
MOODS = {  # mood: (fill colour, fill factor, key factor, haze)
    "bright": ("#FFF2DC", 1.3, 1.1, 0.0), "warm": ("#FFD7A0", 1.0, 1.0, 0.0), "cozy": ("#FFC888", 0.9, 0.9, 0.0),
    "cold": ("#B8D0FF", 0.9, 0.9, 0.0), "eerie": ("#8FB8A0", 0.55, 0.8, 0.006), "gloomy": ("#8E96A8", 0.6, 0.75, 0.005),
    "dramatic": ("#FFB070", 0.45, 1.2, 0.003),
}


class Location:
    """What the renderer needs to stage and film in one place (the same shape as the hand-built places)."""

    def __init__(self, spec, index):
        self.spec = spec
        self.id = spec["id"]
        self.index = index
        self.O = Vector((index * SPACING, 0.0, 0.0))
        self.COLLECTION = f"set_{self.id}"
        self.BEDS = []
        self.SEATS = []
        self.STAND, self.CONFRONT, self.LURK = list(STAND), dict(CONFRONT), LURK
        self.INSERTS = {"phone": {"loc": (3.2, -3.4, 0.0), "rot": (0.0, 0.0, -0.4)},
                        "light-up-sneakers": {"loc": (-0.5, 0.7, 0.0), "rot": (0.0, 0.0, 0.5)}}
        self.ROOM = {"x": 30.0, "y_back": -40.0, "y_front": 40.0, "wall_h": 50.0}
        self.lights = []
        self.world = ("#202030", 0.5)
        self.things = {}  # object id -> root (for close-ups of a thing)
        self.notes = []
        self.root = None
        self.water = None  # (y from, y to) of a river or lake: nothing stands in it
        self.street = False
        self.size = (0.0, 0.0, 0.0)
        self.burning = []  # (name, Built, kind) of things on fire
        self.placed = []  # (name, Built, kind) of everything placed
        self.smoldering = []  # what burned before (the same place later, burned): smoke still rises from it
        self.DOORS = []  # doors people walk through (built rooms): points in the world, the hinge that swings

    def choose(self, seed_text):
        pass

    def build(self):
        pass

    def lights_on(self, scary=True):
        pass


def _seed(*parts):
    return int(hashlib.sha1("|".join(str(p) for p in parts).encode()).hexdigest(), 16) % 1_000_000


def _surface(spec, key, default_material, default_color=None):
    v = spec.get(key) or {}
    if isinstance(v, str):
        v = {"material": v}
    m = v.get("material") if v.get("material") in kit.DEFAULT else default_material
    return kit.mat(m, v.get("color") or default_color)


def _keep_clear(x, y, r):
    """Outside the stage and the camera area (with the thing's radius)."""
    on_stage = -KEEP_OUT["x"] - r < x < KEEP_OUT["x"] + r and KEEP_OUT["y0"] - r < y < KEEP_OUT["y1"] + r
    return not on_stage and K.clear_of_stage(x, y, r)


# ----------------------------------------------------------------------------- bases

def _room(L, col, rnd, grow=0):
    sp = L.spec
    W, B, H = SIZES.get(sp.get("size"), SIZES["medium"])
    if grow:  # the plan holds more than this size of room can: wider (room beside the stage) and a little deeper
        W, B = min(W + 4.0 * grow, 40.0), B + 1.5 * grow
    if any(o.get("kind") in kit.ON_CEILING for o in sp.get("objects", [])):
        H = max(H, kit.HEAD_ROOM + 3.2)  # room for a chandelier above everyone's head
    deep = max([make_foot(o) for o in sp.get("objects", []) if o.get("zone") == "center-back"] + [0.0])
    B = max(B, 7.4 + deep + 0.8)  # a throne or an altar behind the stage still leaves the lurk spot free
    if any(o.get("zone") == "aisles" for o in sp.get("objects", [])):
        B, W = max(B, 30.0), max(W, 26.0)  # a library's stacks: rows of shelves going back into the dark behind the stage
    for o in sp.get("objects", []):  # a bed or a sofa too big to stand beside the stage goes behind it: room for it there
        k = o.get("kind")
        if o.get("zone") in ("left", "right", "sides", "back", "floor", None) and k not in kit.ON_WALL and k not in kit.ON_CEILING and k != "rug":
            w, d = (v * kit.clamp_size(k, o.get("size")) for v in FOOT.get(k, (2.0, 2.0)))
            if KEEP_OUT["x"] + min(w, d) + 0.3 > W / 2:
                B = max(B, -KEEP_OUT["y0"] + min(w, d) + 0.5)
    L.window_x = []
    L.wall_marks = []  # what stands against or hangs on each wall: (wall, from, to, low, high, on the wall)
    import arch
    if arch._photo("floorboards"):  # the room photos are installed: a real room (rooms.py), same size and names
        import rooms
        L.lights += rooms.shell(L, col, W, B, H, FRONT)
        L.ROOM = {"x": W / 2, "y_back": -B, "y_front": FRONT - 2.0, "wall_h": H}
        L.size = (W, B, H)
        return
    floor = _surface(sp, "floor", "wood")
    walls = _surface(sp, "walls", "plaster")
    # named as ground: feet and things rest on it as they do on terrain (check.py HOSTS / contact)
    box("ground_room", (W + 1.4, B + FRONT + 1.4, 0.5), (0, (FRONT - B) / 2, -0.25), floor, col, 0.0)
    box("wall_back", (W + 1.1, 0.6, H + 0.22), (0, -B - 0.3, (H + 0.22) / 2 - 0.06), walls, col, 0.0)
    for sd, nm in ((-1, "wall_left"), (1, "wall_right")):  # walls overlap at the corners and sink into floor and ceiling
        box(nm, (0.6, B + FRONT + 0.3, H + 0.12), (sd * (W / 2 + 0.3), (FRONT - B - 0.3) / 2, (H + 0.12) / 2 - 0.04), walls, col, 0.0)
    ceiling = sp.get("ceiling", "flat")
    if ceiling != "none":
        box("ceiling_main", (W + 1.4, B + FRONT + 1.4, 0.5), (0, (FRONT - B) / 2, H + 0.25), _surface(sp, "ceiling_material", "plaster", "#E8E2D6"), col, 0.0)
        if ceiling in ("beams", "vaulted"):
            wm = kit.mat("dark-wood")
            for i in range(int((B + 10) // 4)):
                box(f"ceiling_beam{i}", (W + 0.4, 0.7, 0.8), (0, -B + 2.0 + i * 4.0, H - 0.4), wm, col, 0.05)
    # a skirting board along the walls makes rooms feel built, not boxes
    trim = kit.mat("dark-wood", "#4E3221") if (sp.get("walls") or {}).get("material") not in ("stone", "brick") else kit.mat("stone", "#6E6860")
    box("wall_back_trim", (W - 0.2, 0.25, 0.7), (0, -B + 0.1, 0.35), trim, col, 0.04)
    for sd in (-1, 1):  # 1 cm higher than the back trim: where they cross, no two faces lie on each other
        box(f"wall_side{sd}_trim", (0.25, B + 6.0, 0.72), (sd * (W / 2 - 0.1), -B / 2 + 3.0 - 0.15, 0.37), trim, col, 0.04)
    L.ROOM = {"x": W / 2, "y_back": -B, "y_front": FRONT - 2.0, "wall_h": H}
    L.size = (W, B, H)


NAMED = [(re.compile(r"\b(river|stream|creek|brook|thames|nile|seine|tiber|danube|rhine|ganges|yangtze|mississippi|riverbank|riverside|canal)\b", re.I), "river"),
         (re.compile(r"\b(lake|pond|loch|lagoon|reservoir)\b", re.I), "lake"),
         (re.compile(r"\b(forest|woods?|woodland|jungle|grove|wilderness)\b", re.I), "forest"),
         (re.compile(r"\b(mountains?|alps|peaks?|summit|highlands)\b", re.I), "mountains")]
CITY = re.compile(r"\b(thames|seine|tiber|city|town|london|paris|rome|docks?|harbou?r|quay|wharf|embankment)\b", re.I)


def _features(sp):
    """A place's features, plus what its name says it has (owner, 2026-12-03: the River Thames came out as a field)."""
    feats = set(sp.get("features") or [])
    text = f"{sp.get('name') or ''} {sp.get('id') or ''} {sp.get('description') or ''}".replace("-", " ").replace("_", " ")
    for rx, feat in NAMED:
        if rx.search(text) and not (feat == "river" and "lake" in feats):
            feats.add(feat)
    return feats


def _land(L, col, floor):
    """An open place made real (land.py): photographed ground, a real river or lake, woods, hills all round, the
    photographed sky; a riverside in a town gets the town's buildings across the water."""
    import land
    sp = L.spec
    feats = _features(sp)
    mountains = [o for o in sp.get("objects") or [] if o.get("kind") == "mountain"]
    if mountains:  # a mountain in the plan: the land rises into real mountains round the place, not a lump of rock on it
        feats.add("mountains")
        L.consumed = getattr(L, "consumed", []) + mountains
    text = f"{sp.get('name') or ''} {sp.get('id') or ''} {sp.get('description') or ''}".replace("-", " ").replace("_", " ")
    info = land.land(col, feats, seed=_seed(L.id, "land"), town_across=bool(CITY.search(text)) or "skyline" in feats,
                     era=sp.get("era") if sp.get("era") in kit.ERAS else "industrial", night=L.night)
    L.water = info["water"]
    L.water_level = land.RIVER["level"]
    if floor is not None:  # the plan's rocks and crates keep off the land's own trees and bushes (a rock grew into a tree)
        for x, y, r in info.get("claims", []):
            floor.claim(x, y, r)
    L.land, L.clip = True, 1800.0
    L.ground_at = K.height  # things and people stand on the real land
    L.lights += [o for o in info["made"] if o.type == "LIGHT"]
    L.ROOM = {"x": 30.0, "y_back": (L.water[1] - 1.5) if L.water else -40.0, "y_front": 40.0, "wall_h": 50.0}


def _outdoor(L, col, rnd, street=False, floor=None):
    sp = L.spec
    gm = (sp.get("ground") or {}).get("material") if isinstance(sp.get("ground"), dict) else sp.get("ground")
    gm = gm if gm in kit.DEFAULT else ("cobblestone" if street else "grass")
    gc = (sp.get("ground") or {}).get("color") if isinstance(sp.get("ground"), dict) else None
    feats = set(sp.get("features") or [])
    if street:  # a street is a whole closed-in neighbourhood with its own roads and ground (town.py)
        _town(L, col, floor)
        return
    import arch
    if arch._photo("grass"):  # the photographed ground is installed: a real open place (land.py)
        _land(L, col, floor)
        return
    K.ground("ground", col, kit.mat(gm, gc), size=170, rough=0.0 if street else 1.0, seed=L.index * 7 + 3,
             trench=(-21.0, -12.0, 0.9) if "river" in feats else None)
    L.water = None
    if "river" in feats:  # across the back of the stage (its bank stones come after the objects, around the bridge)
        box("river_water", (170.0, 9.0, 0.3), (0, -16.5, 0.06), kit.mat("water", "#2F7FB8"), col, 0.0)
        L.water = (-21.0, -12.0)
        L.river = True
    if "lake" in feats:
        box("lake_water", (170.0, 60.0, 0.3), (0, -55.0, 0.06), kit.mat("water", "#2A6E9E"), col, 0.0)
        L.water = (-85.0, -25.0)
    if "road" in feats:
        box("road_main", (170.0, 7.0, 0.12), (0, -14.0, 0.0), kit.mat("asphalt"), col, 0.0)
    if "path" in feats:
        box("path_main", (3.6, 50.0, 0.12), (0, -32.0, 0.0), kit.mat("dirt", "#9A7A58"), col, 0.0)
    if street:
        L.street = True
        W = 24.0
        n = 0
        for sd in (-1, 1):
            y = -44.0
            while y < 14.0:
                b = kit.make("building", f"building{n}", col, 1.0, None, None, _seed(L.id, n), era=L.spec.get("era"), night=L.night)
                b.root.location = (sd * (W / 2 + 4.3), y + 5.3, -0.05)
                b.root.rotation_euler = (0, 0, -sd * math.pi / 2)
                y += 11.0
                n += 1
        for i in range(3):
            b = kit.make("building", f"building{n}", col, 1.0, None, None, _seed(L.id, n), era=L.spec.get("era"), night=L.night)
            b.root.location = ((-11 + i * 11), -52.0, -0.05)
            n += 1
        for sd in (-1, 1):
            for i in range(4):
                lp = kit.make("lamp-post", f"streetlamp{'l' if sd < 0 else 'r'}{i}", col, 1.0, None, None, 0, night=L.night)
                lp.root.location = (sd * (W / 2 - 1.5), -34 + i * 12, 0)
                L.lights += lp.lights
        L.ROOM = {"x": W / 2 - 1.0, "y_back": -40.0, "y_front": 40.0, "wall_h": 40.0}
    if "hills" in feats:
        for i in range(6):
            K.rock(f"hills_{'abcdef'[i]}", col, kit.mat("grass", "#6DA85A"), (-75 + i * 30 + rnd.uniform(-6, 6), rnd.uniform(-110, -90), 0), (rnd.uniform(18, 26), rnd.uniform(14, 18), rnd.uniform(7, 11)), rnd.randint(0, 9999), squash=1.0, sink=0.4)
    if "mountains" in feats:
        for i in range(3):
            m = kit.make("mountain", f"mountain{i}", col, rnd.uniform(0.9, 1.3), None, None, rnd.randint(0, 9999))
            m.root.location = (-60 + i * 60 + rnd.uniform(-8, 8), -125.0, 0)
    if "skyline" in feats:
        for i in range(8):
            b = kit.make("building", f"skyline{i}", col, 1.6, None, None, _seed(L.id, "sky", i), floors=rnd.randint(5, 9),
                         era=L.spec.get("era"), night=L.night)
            b.root.location = (-70 + i * 20, -110.0, 0)
    if "forest" in feats:
        # one list of claimed ground for the forest and every object placed later (scattered pines, rocks), and each
        # tree claims its real width: no two trees ever grow into each other (visual check, 2026-11-30)
        spots = floor if floor is not None else K.Spots()
        for i in range(60):
            a = rnd.random() * math.tau
            r = rnd.uniform(30, 52)
            x, y = math.cos(a) * r, math.sin(a) * r - 10
            if not K.clear_of_stage(x, y, 4) or (L.water and L.water[0] - 3 < y < L.water[1] + 3) or not spots.ok(x, y, 2.0):
                continue
            t = kit.make(rnd.choice(["tree", "pine"]), f"forest{i}", col, rnd.uniform(0.9, 1.3), None, None, rnd.randint(0, 9999))
            if not spots.take(x, y, max(t.foot) / 2, gap=0.3):
                for ob in t.parts + t.lights + [t.root]:
                    bpy.data.objects.remove(ob, do_unlink=True)
                continue
            t.root.location = (x, y, K.height(x, y))


# ----------------------------------------------------------------------------- a street: a real town (owner,
# 2026-12-03: "take out the roblox aspect when making the locations and buildings … fully enclose the location")

TOWN_TYPES = {"building": "shop", "shopfront": "shop", "tavern": "shop", "workshop": "shop", "house": "house", "townhouse": "terrace"}
HOMES = re.compile(r"\b(house|houses|home|homes|suburb|residential|neighbou?rhood|cottage)", re.I)
TOWN_EXTENT = 110.0  # the town's half length (metres): town.town's default


def _title(oid):
    """A story's id as a name for a sign: golden_crust -> Golden Crust (never a numbered or generic one)."""
    if not oid or any(ch.isdigit() for ch in oid) or oid.split("_")[0] in kit.ERA_KINDS:
        return None
    return " ".join(w.capitalize() for w in re.split(r"[_\- ]+", oid) if w)


def _bare(name):
    """An object's name without Blender's numbering: a story's second town (or a second building of the same name)
    is "endlotw2_building.001", and a test for "_building" missed every one of them (the true facts video, 2026-12-09:
    the second street found none of its buildings, so a sign stood inside one; nor could it have burned)."""
    return re.sub(r"\.\d+$", "", name)


def _town(L, col, floor):
    """A street is a whole neighbourhood, closed in on every side (town.py), turned so its high street runs along y:
    the stage stands on it 3 m short of a T-junction and the camera (from +y) looks down the street at the buildings
    across the junction. The story's own building (its hero, or what stands centre-back) is one of those, facing
    straight down the street with its name on the sign; the plan's other buildings are the town's own rows. Things
    the plan places stand on the real road and sidewalks, clear of the trees and lamps."""
    import town as T
    sp = L.spec
    blds = [o for o in sp.get("objects") or [] if o.get("kind") in kit.ERA_KINDS]
    hero_o = next((o for o in blds if o.get("hero")), None) or next((o for o in blds if o.get("zone") == "center-back"), None)
    L.consumed = [o for o in blds if o is not hero_o]  # the town's rows stand for these
    end = "e" if HOMES.search(f"{sp.get('name') or ''} {sp.get('description') or ''}") else "w"
    hero, L.hero_gap = None, False
    if hero_o:
        kind = TOWN_TYPES.get(hero_o["kind"])
        if kind:
            hero = {"end": end, "kind": kind, "label": hero_o.get("label") or (_title(hero_o.get("id")) if kind == "shop" else None),
                    "width": 10.0 if kind == "house" else 9.0}
            L.consumed.append(hero_o)
        else:  # a church or a tower: the kit builds it, on a plot the town leaves empty for it
            probe = kit.make(hero_o["kind"], "townprobe", col, kit.clamp_size(hero_o["kind"], hero_o.get("size")), None, None, 0,
                             era=sp.get("era"), night=L.night)
            hero = {"end": end, "width": probe.foot[0] / T.M + 1.0}
            for ob in probe.parts + probe.lights + [probe.root]:
                bpy.data.objects.remove(ob, do_unlink=True)
            L.hero_gap = True
    info, before = {}, set(bpy.data.objects)
    # what the words say the buildings are made of, and a lane where they're "packed close" (scene-fixes.ts): the town
    # reads its road width and building style while it builds, then they're put back for the next place
    lane = sp.get("street") == "narrow"
    road_w, main_walk = (T.NARROW_ROAD_W, 1.6) if lane else (T.ROAD_W, 5.0)
    kept = (T.ROAD_W, T.STYLE)
    T.ROAD_W, T.STYLE = road_w, sp.get("buildings") if sp.get("buildings") in ("timber", "masonry") else None
    try:
        T.town(col, era=sp.get("era") if sp.get("era") in kit.ERAS else "industrial", night=L.night, seed=_seed(L.id, "town"),
               extent=TOWN_EXTENT, hero=hero, info=info, main_walk=main_walk)
    finally:
        T.ROAD_W, T.STYLE = kept
    made = set(bpy.data.objects) - before
    L.plots = [o for o in made if o.type == "EMPTY" and _bare(o.name).endswith("_plot")]  # its buildings (a fire can take them)
    # turned and moved so the stage point of the town is the origin
    R, MW, M = road_w / 2, main_walk, T.M
    sx = -1.0 if end == "w" else 1.0
    stage = Vector((sx * (TOWN_EXTENT - R - 3.0), 0.0, 0.0))
    turn = math.pi / 2 if end == "w" else -math.pi / 2
    root = bpy.data.objects.new("town_root", None)
    col.objects.link(root)
    for ob in made:
        if ob.parent is None:
            ob.parent = root
    root.rotation_euler = (0.0, 0.0, turn)
    c, s_ = math.cos(turn), math.sin(turn)
    root.location = -Vector((c * stage.x - s_ * stage.y, s_ * stage.x + c * stage.y, 0.0)) * M
    bpy.context.view_layer.update()
    L.lights += [o for o in made if o.type == "LIGHT"]
    L.street, L.town, L.clip = True, True, 1800.0
    face = -(2 * R + 6.0) * M  # the buildings across the junction: the end road and its 3 m sidewalk behind the stage
    L.facade_y = face
    # where the buildings across the junction really end: steps, bays and awnings reach past their plot line (a
    # counter set "in front of" the bakery stood 0.9 m inside it, 2026-12-08)
    L.fronts = []
    for o in made:
        if o.type == "MESH" and _bare(o.name).endswith("_building"):
            cs = [o.matrix_world @ Vector(c) for c in o.bound_box]
            y0, y1 = min(c.y for c in cs), max(c.y for c in cs)
            if y0 < face - 2.0 and face - 15.0 < y1 < face + 12.0:
                L.fronts.append((min(c.x for c in cs), max(c.x for c in cs), y1))
    L.front_max = max([face] + [f[2] for f in L.fronts if f[0] < 60.0 and f[1] > -60.0])
    L.ROOM = {"x": (R + MW - 1.2) * M, "y_back": face + 1.5 * M, "y_front": 90.0, "wall_h": 40.0}
    # what stands on the ground: the roads, sidewalks and yards (heights for everything placed later)
    walk = [o for o in made if o.type == "MESH" and o.name.startswith(("ground_", "town_ground"))]
    verts, polys = [], []
    for o in walk:
        mw, base = o.matrix_world, len(verts)
        verts += [mw @ v.co for v in o.data.vertices]
        polys += [[base + i for i in p.vertices] for p in o.data.polygons]
    bvh = BVHTree.FromPolygons(verts, polys) if polys else None

    def ground_at(x, y):
        hit = bvh.ray_cast(Vector((x, y, 400.0)), Vector((0.0, 0.0, -1.0))) if bvh else (None,)
        return hit[0].z if hit[0] is not None else 0.0
    L.ground_at = ground_at
    # the street trees and lamps own their spots on the sidewalks
    for o in made:
        p = o.matrix_world.translation
        if abs(p.x) > 80 or not -60 < p.y < 140:
            continue
        if o.get("fit") == "street" or _bare(o.name).endswith("_pit"):
            floor.claim(p.x, p.y, 0.8 * M)
        elif "_lamp" in o.name and _bare(o.name).endswith("_post"):
            floor.claim(p.x, p.y, 0.45 * M)
    if info.get("hero"):  # the story's own building: a thing the shots can find, and burn
        parts = [o for o in info["hero"] if o.type == "MESH"]
        plot = parts[0].parent if parts else None
        lo, hi = _box_of(parts)
        built = SimpleNamespace(parts=parts, lights=[o for o in info["hero"] if o.type == "LIGHT"], root=plot,
                                foot=(hi.x - lo.x, hi.y - lo.y), seat=None)
        oid = hero_o.get("id") or hero_o["kind"]
        name = f"{oid}-town".replace("_", "-")
        L.things.setdefault(oid, plot)
        L.placed.append((name, built, hero_o["kind"]))
        _street_door(L, col, name, built, bool(hero_o.get("burning")))
        if hero_o.get("burning"):
            L.burning.append((name, built, hero_o["kind"]))
        if hero_o.get("smoldering"):
            L.smoldering.append((name, built, hero_o["kind"]))


def _street_door(L, col, name, built, burning=False):
    """The story's own building in a street has a front door that opens (handoff item 7, 2026-12-09: rooms had doors
    that open, a street's were painted on). Its leaf (kept apart by town.frontage) turns on a hinge at its left edge,
    into the building like a real front door, and behind it is a short hall with a lamp, so an open door never shows
    the empty inside of a building. Someone who comes out into the street comes out of it, and someone who walks off
    goes in (render.plan_move); never into it when it's on fire, and never running away into it."""
    import bmesh
    leaf = [o for o in built.parts if o.type == "MESH" and "_door_" in o.name
            and o.name.split(".")[0].rsplit("_door_", 1)[1].startswith(("leaf", "panel", "knob"))]
    main = next((o for o in leaf if o.name.split(".")[0].endswith("_door_leaf")), None)
    if main is None or main.parent is None:
        return
    plot = main.parent
    bpy.context.view_layer.update()
    Mw = plot.matrix_world.copy()  # the building's own frame: x along its front, +y out to the street, -y inside
    Mi = Mw.inverted()
    cs = [Mi @ (main.matrix_world @ Vector(c)) for c in main.bound_box]
    x0, x1 = min(c.x for c in cs), max(c.x for c in cs)
    yb, z0, top = min(c.y for c in cs), min(c.z for c in cs), max(c.z for c in cs)
    w = x1 - x0

    def block(nm, lo, hi, m):
        bm = bmesh.new()
        bm.loops.layers.uv.new()
        bmesh.ops.create_cube(bm, size=1.0, calc_uvs=True)
        for v in bm.verts:
            v.co = Vector([lo[i] + (v.co[i] + 0.5) * (hi[i] - lo[i]) for i in range(3)])
        me = bpy.data.meshes.new(nm)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(m)
        ob = bpy.data.objects.new(nm, me)
        col.objects.link(ob)
        ob.parent = plot
        ob["town"] = True  # part of the building: its walls start inside the front wall, as the town's own parts do
        return ob
    # the hall: room for the leaf to swing and for someone to wait out of sight; its walls start inside the front wall
    # (never a face on the front's own level: it would shimmer)
    ix0, ix1, back, hz = x0 - 0.5, x1 + 0.5, yb - (w + 3.0), top + 0.9
    walls = kit.mat("plaster", "#B8A890")
    floor = kit.mat("wood", "#6A4A30")
    for ob in (block(f"{name}_hall_floor", (ix0 - 0.2, back - 0.2, z0 - 0.5), (ix1 + 0.2, yb - 0.02, z0 - 0.004), floor),
               block(f"{name}_hall_l", (ix0 - 0.35, back - 0.35, z0 - 0.3), (ix0, yb + 0.05, hz + 0.4), walls),
               block(f"{name}_hall_r", (ix1, back - 0.35, z0 - 0.3), (ix1 + 0.35, yb + 0.05, hz + 0.4), walls),
               block(f"{name}_hall_back", (ix0 - 0.3, back - 0.3, z0 - 0.28), (ix1 + 0.3, back, hz + 0.38), walls),
               block(f"{name}_hall_ceiling", (ix0 - 0.25, back - 0.25, hz), (ix1 + 0.25, yb + 0.03, hz + 0.3), walls)):
        built.parts.append(ob)
    ld = bpy.data.lights.new(f"{name}_hall_lamp", "POINT")
    ld.energy, ld.color, ld.shadow_soft_size, ld.use_shadow = 120.0, (1.0, 0.86, 0.68), 0.6, False
    lamp = bpy.data.objects.new(f"{name}_hall_lamp", ld)
    col.objects.link(lamp)
    lamp.parent = plot
    lamp.matrix_basis = Matrix.Translation(((x0 + x1) / 2, (back + yb) / 2, hz - 0.8))
    L.lights.append(lamp)
    # the hinge: the leaf and what's on it turn about its left edge, on the inside of the leaf (builder.DOOR_OPEN
    # turns it into the hall, as in a room)
    hinge = bpy.data.objects.new(f"{name}_hinge", None)
    col.objects.link(hinge)
    hinge.parent = plot
    hinge.matrix_basis = Matrix.Translation((x0, yb, 0.0))
    bpy.context.view_layer.update()
    for o in leaf:
        mw = o.matrix_world.copy()
        o.parent = hinge
        o.matrix_world = mw
        o["swings"] = True  # the visual check follows it frame by frame
    cx = (x0 + x1) / 2
    L.DOORS.append({"name": name, "hinge": hinge, "width": w, "wall": "back", "street": True, "burning": burning,
                    "hall": Mw @ Vector((cx, back + 1.4, 0.0)), "sill": Mw @ Vector((cx, yb + 0.1, 0.0)),
                    "front": Mw @ Vector((cx, 2.6, 0.0)), "hinge_at": Mw @ Vector((x0, yb, 0.0))})
    L.notes.append(f"{name}: its front door opens in {L.id}")


def _box_of(parts):
    pts = [ob.matrix_world @ Vector(c) for ob in parts for c in ob.bound_box] or [Vector()]
    return (Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))),
            Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts))))


def _front_at(L, x, half):
    """The front of the buildings across the junction under a thing half as wide standing at x."""
    return max([L.facade_y] + [y1 for x0, x1, y1 in getattr(L, "fronts", []) if x0 < x + half and x1 > x - half])


def _town_spots(L, zone, foot, rnd):
    """Where things stand in a town street (the stage at the origin on the high street, the T-junction behind it)."""
    w, d = foot
    X, F = L.ROOM["x"], L.facade_y
    half = max(w, d) / 2 + 0.3
    if zone == "center-back":  # on the plot the town left for it, or in front of the story's building
        return [(0.0, F - d / 2 - 0.05, 0.0)] if L.hero_gap else [(0.0, _front_at(L, 0.0, half) + d / 2 + 0.8 * 2.78, 0.0)]
    if zone in ("back", "back-wall", "background"):  # the junction and the sidewalk across it
        xs = [0.0, -7.0, 7.0, -13.0, 13.0, -20.0, 20.0, -28.0, 28.0, -36.0, 36.0]
        return [(x, _front_at(L, x, half) + d / 2 + 0.6, 0.0) for x in xs] + [(x, F / 2 - 1.0, 0.0) for x in xs]
    if zone in ("sides", "left", "right"):  # along the sidewalks, in front of the shops
        sds = (-1,) if zone == "left" else (1,) if zone == "right" else (-1, 1)
        return [(sd * (X - max(w, d) / 2 - 0.4), -9.0 + i * 4.0, 0.0 if sd < 0 else math.pi) for i in range(10) for sd in sds]
    if zone == "center":
        return [(0.0, -1.0, 0.0)]
    return [(rnd.uniform(-X + 1, X - 1), rnd.uniform(F + 4.0, 60.0), rnd.uniform(0, math.tau)) for _ in range(60)]


# ----------------------------------------------------------------------------- placing objects

def _zone_spots(L, zone, foot, count, rnd, is_room, on_wall=False):
    """Candidate (x, y, rotation) spots for a zone, best first. Wall things (doors, banners) mount on the wall
    surface (their local y = 0); furniture along a wall stands just in front of it."""
    w, d = foot
    out = []
    if is_room:
        W, B, H = L.size
        span = W / 2 - 1.2
        off = 0.0 if on_wall else d / 2 + 0.05
        if zone == "back-wall":
            n = max(count, 1)
            xs = [(-span + w / 2) + (2 * span - w) * (i + 0.5) / n for i in range(n)] if n > 1 else [0.0]
            out = [(x, -B + off, 0.0) for x in xs]
            out += [(rnd.uniform(-span + w / 2, span - w / 2), -B + off, 0.0) for _ in range(12)]
            wins = getattr(L, "window_x", [])
            clear = [c for c in out if all(c[0] + w / 2 < a or c[0] - w / 2 > b for a, b in wins)]
            if wins and on_wall:  # a painting or a clock never hangs over a real window: on a side wall instead
                ys = [(-B + 2.0 + w / 2) + i * (w + 1.0) for i in range(12)]
                out = clear + [(sd * (W / 2 - off), y, sd * math.pi / 2) for y in ys if y + w / 2 < 6.0 for sd in (-1, 1)]
            else:  # furniture stands in front of one only when there's nowhere else
                out = clear + [c for c in out if c not in clear]
        elif zone in ("left-wall", "right-wall"):
            sd = -1 if zone == "left-wall" else 1
            ys = [(-B + 2.0 + w / 2) + i * (w + 1.0) for i in range(12)]
            out = [(sd * (W / 2 - off), y, sd * math.pi / 2) for y in ys if y + w / 2 < 6.0]  # its back to the wall
        elif zone == "sides":
            ys = [(-B + 2.5) + i * max(4.5, w + 2.0) for i in range(10)]
            for y in ys:
                if y > 5.0:
                    break
                for sd in (-1, 1):
                    out.append((sd * (W / 2 - max(w, d) / 2 - 0.8), y, sd * math.pi / 2))
        elif zone == "corners":
            out = [(sd * (W / 2 - w / 2 - 0.6), -B + d / 2 + 0.6, 0.0) for sd in (-1, 1)]
        elif zone == "center-back":
            out = [(0.0, -B + d / 2 + 0.6, 0.0)]
            if not on_wall:  # the middle taken (a door's way through it): beside the stage, turned to it
                out += [(sd * (KEEP_OUT["x"] + max(w, d) / 2 + 0.6), y, sd * 0.5) for y in (-4.5, -2.0) for sd in (-1, 1)]
        elif zone == "aisles":
            # a library's stacks (docs/14, "the endless shelves"): rows of tall shelves across the room behind the stage,
            # one behind another into the dark, their books toward the camera, a walkway down the middle (the camera
            # looks down it; someone can step out from between the rows). Side-on rows showed their wooden ends, not
            # books (the Blackwood storyboard). Nearest row first, from the walkway out.
            half = 1.7  # half the walkway
            for j in range(8):
                y = KEEP_OUT["y0"] - 0.8 - d / 2 - j * (d + 3.4)
                if y - d / 2 < -B + 0.5:
                    break
                for k in range(4):
                    x = half + w / 2 + k * (w + 0.8)  # a little apart: each claims its length plus a margin
                    if x + w / 2 > W / 2 - 0.4:
                        break
                    for sd in (-1, 1):
                        out.append((sd * x, y, 0.0))
            out.sort(key=lambda c: (-c[1], abs(c[0])))
        elif zone == "back":
            y = (-B + KEEP_OUT["y0"]) / 2
            out = [(x, y, 0.0) for x in (-5.5, 5.5, -9.0, 9.0, 0.0)]
        elif zone in ("left", "right"):
            sd = -1 if zone == "left" else 1
            out = [(sd * (KEEP_OUT["x"] + max(w, d) / 2 + 0.6 + k * 1.5), y, sd * 0.5) for k in range(3) for y in (-3.0, -0.5, -5.5, 2.0)]  # turned in toward the stage
        elif zone == "ceiling":
            out = [(x, y, 0.0) for y in (-2.0, -B + 4.0) for x in (0.0, -6.0, 6.0)]
        elif zone == "center":
            out = [(0.0, -1.0, 0.0)]
        else:  # floor anywhere: along the walls
            out = [(rnd.uniform(-span, span), rnd.uniform(-B + 2, 3.0), rnd.uniform(-0.4, 0.4)) for _ in range(30)]
        if not on_wall and zone not in ("ceiling", "center", "center-back", "aisles"):
            # when the zone's own spots won't hold it inside the walls: its back to a side wall (its own side first),
            # then behind the stage against the back wall, its long side along it
            for sd in ((1, -1) if zone in ("right", "right-wall") else (-1, 1)):
                out += [(sd * (W / 2 - d / 2 - 0.12), y, sd * math.pi / 2) for y in ((-B + w / 2 + 0.3) + k * (w + 0.5) for k in range(10))
                        if y + w / 2 < 6.0]  # never forward into the camera's ground
            ex, ey, rz = (w / 2, d / 2, 0.0) if w >= d else (d / 2, w / 2, math.pi / 2)
            out += [(x, -B + ey + 0.12, rz) for x in (0.0, -span + ex, span - ex, -span / 2, span / 2)]
    elif getattr(L, "town", False):
        out = _town_spots(L, zone, foot, rnd)
    else:
        if zone == "background":
            out = [(rnd.uniform(-45, 45), rnd.uniform(-75, -30), rnd.uniform(-0.5, 0.5)) for _ in range(40)]
            if L.water and getattr(L, "land", False):  # beyond a wide river: along the near bank instead
                out = [(rnd.uniform(-45, 45), rnd.uniform(L.water[1] + 2.0, -12.0), rnd.uniform(-0.5, 0.5)) for _ in range(40)]
        elif zone in ("back-wall", "back", "center-back"):
            y0 = (L.water[0] - 1.0 - d / 2) if L.water else -11.2 - d / 2  # behind the river, else just behind the stage
            if L.water and getattr(L, "land", False) and -11.2 - d - 0.5 > L.water[1]:
                y0 = -11.2 - d / 2  # a real river is wide: things stand on the near bank, the water behind them
            xs = [0.0] if zone == "center-back" else [0.0, -7.0, 7.0, -13.0, 13.0, -19.0, 19.0, -25.0, 25.0]
            if L.street:  # between the buildings
                xs = [x for x in xs if abs(x) + max(w, d) / 2 < L.ROOM["x"] - 0.3]
            out = [(x, y0, 0.0) for x in xs] + [(x, y0 - 7.0, 0.0) for x in xs]
        elif zone == "sides":
            for i in range(8):
                for sd in (-1, 1):
                    x = sd * (L.ROOM["x"] - max(w, d) / 2 - 0.4) if L.street else sd * (KEEP_OUT["x"] + 3.0 + max(w, d) / 2)
                    out.append((x, -9.0 + i * 4.0, 0.0 if sd < 0 else math.pi))
        elif zone in ("left", "right"):
            sd = -1 if zone == "left" else 1
            r = max(w, d) / 2
            if L.street:  # between the stage and the buildings, else further down the street
                xs = [sd * (L.ROOM["x"] - r - 0.4)]
                out = [(x, y, 0.0) for x in xs for y in (-3.0, 0.0, -6.0, -9.0 - r, -15.0 - r, -21.0 - r)]
            else:
                out = [(sd * (KEEP_OUT["x"] + r + 1.0 + k * 2.0), y, -sd * 0.4) for k in range(4) for y in (-3.0, -6.0, 0.0)]
        elif zone == "center":
            out = [(0.0, -1.0, 0.0)]
        else:  # scattered and anything else
            out = [(rnd.uniform(-28, 28), rnd.uniform(-36, 22), rnd.uniform(0, math.tau)) for _ in range(60)]
    return out


# Set dressing by code (overhaul P2, places): the everyday things of a place's era, so a street or a room never looks
# empty or generic; the director only names what matters for the story (docs/11).
DRESS = {
    False: {  # outdoors and streets
        "ancient": ["sack", "crate", "market-stall", "statue", "well"],
        "medieval": ["barrel", "crate", "sack", "cart", "hay-bale", "well"],
        "early-modern": ["barrel", "crate", "sack", "cart", "market-stall", "hay-bale"],
        "industrial": ["barrel", "crate", "cart", "lamp-post", "bench", "sign"],
        "war-era": ["crate", "sack", "barrel", "lamp-post", "bench"],
        "modern": ["bin", "bench", "lamp-post", "mailbox", "fire-hydrant", "bus-stop"],
    },
    True: {  # rooms
        "ancient": ["rug", "chest", "sack"],
        "medieval": ["rug", "chest", "candle", "stool"],
        "early-modern": ["rug", "chest", "candle", "bookshelf"],
        "industrial": ["rug", "lamp", "bookshelf", "painting", "clock"],
        "war-era": ["rug", "desk", "filing-cabinet", "lamp", "clock"],
        "modern": ["rug", "plant-pot", "lamp", "bin"],
    },
}


def dress_kinds(spec, is_room):
    """The everyday things a place gets besides its plan's. A room with a counter is a workroom (a shop, a kitchen, a
    bakery): its everyday things are not a bookshelf, which a bookshop's plan names itself (the true facts video,
    2026-12-09: the plan's bakery had its bookshelves taken out, and the dressing put one back)."""
    era = spec.get("era")
    pool = DRESS[is_room].get(era) or []
    have = {}
    for o in spec.get("objects") or []:
        have[o.get("kind")] = have.get(o.get("kind"), 0) + int(o.get("count") or 1)
    if is_room and have.get("counter"):
        pool = [k for k in pool if k != "bookshelf"]
    return [k for k in pool if have.get(k, 0) < 2 and k in kit.MAKERS][: (4 if is_room else 6)]


def _dress(L, col, spots, spec, rnd, is_room):
    town = spec.get("base") == "street" or any(o.get("kind") in kit.ERA_KINDS for o in spec.get("objects") or [])
    if not is_room and not town:
        return  # a forest, a field, a mountain pass: no town clutter
    picks = dress_kinds(spec, is_room)
    for j, kind in enumerate(picks):
        o = {"kind": kind, "id": f"dress-{kind}", "count": 2 if kind in ("barrel", "crate", "sack") else 1}
        if not is_room:
            o["zone"] = "sides"
        _place(L, col, spots, o, 200 + j, rnd, is_room)


def _z_range(built):
    """How low and how high a thing reaches (before it's placed: its root is still at the origin)."""
    lo, hi = 9e9, -9e9
    for ob in built.parts:
        if ob.type != "MESH":
            continue
        for c in ob.bound_box:
            z = (ob.matrix_basis @ Vector(c)).z
            lo, hi = min(lo, z), max(hi, z)
    return (lo, hi) if hi > lo else (0.0, 0.0)


def _against(L, x, y, ex, ey, near=1.0):
    """Which walls a footprint stands against, and its span along each: [(wall, a, b)]."""
    W, B, _H = L.size
    out = []
    if y - ey < -B + near or y + ey < KEEP_OUT["y0"] + 0.5:  # behind the stage it stands in front of the back wall, as the camera sees it
        out.append(("back", x - ex, x + ex))
    if x - ex < -W / 2 + near:
        out.append(("left", y - ey, y + ey))
    if x + ex > W / 2 - near:
        out.append(("right", y - ey, y + ey))
    return out


def _blocks_wall(L, spans, lo, hi, on_wall, strict=True):
    """A floor thing in front of a wall thing (or a window) that hangs lower than the floor thing's top, or the other
    way round (owner's rooms, 2026-12-03: a banner's tip ran into a table set against the wall under it)."""
    for wall, a, b in spans:
        for w2, a2, b2, lo2, hi2, wall2, *soft in getattr(L, "wall_marks", []):
            if w2 != wall or wall2 == on_wall or b < a2 - 0.2 or a > b2 + 0.2:
                continue
            if soft and not strict and hi < (lo2 + hi2) / 2:  # a bed, a sofa or a desk may stand under a window; never a bookcase
                continue
            if (on_wall and hi2 > lo - 0.05) or (not on_wall and hi > lo2 - 0.05):  # a table just under a sill may stand there
                return True
    return False


def _clear_bridgehead(L, col, built):
    """Where a bridge lands among the buildings across the river, they make way for it (a street opening onto it):
    the bridge's far ramp ran into the far bank's row (2026-12-04)."""
    bpy.context.view_layer.update()
    pts = [ob.matrix_world @ Vector(c) for ob in built.parts if ob.type == "MESH" for c in ob.bound_box]
    if not pts:
        return
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), 0.0)) - Vector((1.5, 1.5, 0.0))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), 0.0)) + Vector((1.5, 1.5, 0.0))
    for ob in list(col.objects):
        if ob.type != "MESH" or not ob.name.startswith("farbank") or ob.name.startswith("farbank_sky"):
            continue
        cs = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
        if min(c.x for c in cs) < hi.x and max(c.x for c in cs) > lo.x and min(c.y for c in cs) < hi.y and max(c.y for c in cs) > lo.y:
            bpy.data.objects.remove(ob, do_unlink=True)
            L.notes.append(f"{L.id}: a building across the river made way for the bridge")


def _place(L, col, spots, o, i, rnd, is_room):
    kind = o.get("kind") if o.get("kind") in kit.MAKERS else "custom"
    zone = o.get("zone") or ("back-wall" if kind in kit.ON_WALL else "ceiling" if kind in kit.ON_CEILING else "background" if kind in kit.BIG and not is_room else "scattered" if not is_room else "floor")
    if is_room and kind in kit.ON_WALL and zone not in ("back-wall", "left-wall", "right-wall"):
        zone = "back-wall"
    if not is_room and kind in kit.ROOM_ONLY:
        L.notes.append(f"{kind} needs a wall or ceiling: left out of the outdoor place {L.id}")
        return 0
    if o.get("hero") and kind not in kit.ON_WALL and kind not in kit.ON_CEILING:
        zone = "center-back"  # what the story is about stands behind the characters, where every camera sees it
    if kind == "rug":
        zone = "center"
    elif zone == "center":
        zone = "back"  # the middle of the stage belongs to the characters
    count = max(1, min(int(o.get("count") or 1), 12))
    size = kit.clamp_size(kind, o.get("size"))
    extra = {}
    if kind == "custom":
        extra["parts"] = o.get("parts") or []
    if kind in ("window", "lamp-post", "traffic-light"):
        extra["night"] = L.night
    if kind in kit.ERA_KINDS:  # buildings in their era's style, lit windows at night
        extra["era"], extra["night"] = L.spec.get("era"), L.night
    if getattr(kit, "REAL_PROPS", False) and kind in getattr(kit, "ERA_AWARE", ()):  # made in the place's era (a lamp, a chair)
        extra["era"] = L.spec.get("era") if L.spec.get("era") in kit.ERAS else "industrial"  # the place's own default
        if kind == "bin" and is_room:
            extra["indoor"] = True  # a waste-paper basket, not a street bin
    if kind in kit.LABEL_KINDS and o.get("label"):  # the shop's or street's name painted on it
        extra["label"] = o["label"]
    if kind == "chandelier" and is_room:
        extra["ceiling"] = L.size[2]
    if kind == "column" and is_room:
        extra["height"] = (L.size[2] + 0.3) / max(size, 0.3)  # up into the ceiling, never flush under it
    if kind == "bridge" and L.water:
        extra["span"] = (L.water[1] - L.water[0]) + 4.0
    oid = o.get("id") or kind
    placed = 0
    for k in range(count):
        name = f"{oid}{i}x{k}".replace("_", "-")
        built = kit.make(kind, name, col, size, o.get("color"), o.get("material"), _seed(L.id, oid, k), **extra)
        foot = built.foot
        zlo, zhi = _z_range(built) if is_room else (0.0, 0.0)
        # half the diagonal: things stand turned, and a turned rectangle's corners reach past half its width
        r = math.hypot(*foot) / 2 if kind not in kit.ON_WALL else max(foot[0] / 2, 0.4)
        long_bridge = kind == "bridge" and getattr(L, "land", False)
        if long_bridge:  # long and thin: its middle here, a row of claims along its length below
            r = foot[0] / 2 + 0.5
        ok = False
        cands = _zone_spots(L, zone, foot, count, rnd, is_room, on_wall=kind in kit.ON_WALL)
        if kind == "door" and is_room:  # people walk through it (_doorways): on its own wall first, as near the stage as it allows
            side = zone in ("left-wall", "right-wall")
            if zone == "back-wall":  # every place along the wall, not a dozen random ones
                W_, B_, _H = L.size
                wins = getattr(L, "window_x", [])
                cands += [(k * 0.25, -B_, 0.0) for k in range(-200, 201) if abs(k * 0.25) + foot[0] / 2 < W_ / 2 - 1.2
                          and all(k * 0.25 + foot[0] / 2 < a or k * 0.25 - foot[0] / 2 > b for a, b in wins)]  # never over a window
            cands = sorted(cands, key=lambda c: ((abs(math.sin(c[2])) >= 0.5) != side, abs(c[1] + 2.0) if abs(math.sin(c[2])) >= 0.5 else abs(c[0])))
        if kind == "bridge" and L.water:
            cands = [(x, (L.water[0] + L.water[1]) / 2, 0.0) for x in (-10.0, 10.0, -16.0, 16.0)]
            if getattr(L, "land", False):  # a real river runs across the view: the bridge crosses off to one side,
                cands = [(x, (L.water[0] + L.water[1]) / 2, 0.0) for x in (-30.0, 30.0, -40.0, 40.0, -22.0, 22.0)]  # seen at an angle
        if kind == "boat" and L.water and getattr(L, "land", False):  # boats anywhere along the river, clear of a bridge
            mid = (L.water[0] + L.water[1]) / 2
            cands = [(sd * x, mid + dy, rnd.uniform(-0.4, 0.4)) for x in (12.0, 20.0, 52.0, 64.0, 80.0) for dy in (8.0, 0.0, -10.0) for sd in (-1, 1)]
        for strict in ((True, False) if is_room else (True,)):  # in a room: clear of the windows if it can be, else not
            if ok:
                break
            for (x, y, rz) in cands:
                wall = kind in kit.ON_WALL or zone in ("back-wall", "left-wall", "right-wall", "corners", "ceiling")
                if is_room and kind not in kit.ON_WALL and kind not in kit.ON_CEILING and zone != "ceiling":
                    # its turned footprint: inside the walls (things stood through the walls, 2026-12-03), and clear of
                    # the stage by that footprint rather than a circle round it
                    ex = abs(foot[0] / 2 * math.cos(rz)) + abs(foot[1] / 2 * math.sin(rz))
                    ey = abs(foot[0] / 2 * math.sin(rz)) + abs(foot[1] / 2 * math.cos(rz))
                    W_, B_, _H = L.size
                    if abs(x) + ex > W_ / 2 - 0.05 or y - ey < -B_ + 0.05 or y + ey > FRONT - 2.0:
                        continue
                else:
                    ex = ey = r
                if zone in ("center", "center-back"):
                    stage_ok = True
                elif is_room:
                    stage_ok = wall or not (-KEEP_OUT["x"] - ex < x < KEEP_OUT["x"] + ex and KEEP_OUT["y0"] - ey < y < KEEP_OUT["y1"] + ey)
                else:
                    stage_ok = _keep_clear(x, y, r)
                in_water = L.water and kind not in ("bridge", "boat") and L.water[0] - r < y < L.water[1] + r
                if kind == "boat" and L.water:
                    y = (L.water[0] + L.water[1]) / 2
                    in_water, stage_ok = False, abs(x) > 6
                if not stage_ok or in_water:
                    continue
                spans = []
                if is_room and kind not in kit.ON_CEILING and zone not in ("ceiling", "aisles"):  # nothing stands in front of what hangs low on the wall
                    spans = _against(L, x, y, ex, ey) if kind not in kit.ON_WALL else _against(L, x, y, *(
                        (foot[0] / 2, 0.3) if abs(math.sin(rz)) < 0.5 else (0.3, foot[0] / 2)))
                    if _blocks_wall(L, spans, zlo, zhi, kind in kit.ON_WALL, strict):
                        continue
                layer = spots["ceiling" if zone == "ceiling" else "wall" if wall and kind in kit.ON_WALL else "floor"]
                if zone == "aisles":  # long and thin: a row of small circles along its length, not one big one
                    rr = min(foot) / 2 + 0.15
                    m = max(1, int(max(foot) / (2 * rr)) + 1)
                    along = Vector((math.cos(rz), math.sin(rz)) if foot[0] >= foot[1] else (-math.sin(rz), math.cos(rz)))  # its long side
                    circles = [(x + along.x * t, y + along.y * t) for t in ((j / (m - 1) - 0.5) * (max(foot) - 2 * rr) if m > 1 else 0.0 for j in range(m))]
                    if not all(layer.ok(cx, cy, rr, gap=0.3) for cx, cy in circles):
                        continue
                    for cx, cy in circles:
                        layer.claim(cx, cy, rr)
                elif not layer.take(x, y, r, gap=0.4):
                    continue
                # sits into its floor: never face to face with it. Outdoors the ground rolls under a big footprint, so a
                # building sits below the lowest ground under all of it (a floor that crosses the terrain lies flush with
                # it in places, and those surfaces shimmer)
                z = -0.015 if is_room else _ground_under(x, y, foot, rz, L) - (0.015 if max(foot) < 1.5 else 0.05)
                if kind == "boat":
                    z = getattr(L, "water_level", 0.0)
                if kind == "bridge" and getattr(L, "land", False):
                    z = 0.0  # from bank top to bank top, its arches standing in the river
                built.root.location = (x, y, z)
                built.root.rotation_euler = (0, 0, rz)
                if zone == "aisles":  # a library's stacks tower over the people walking between them
                    built.root.scale = (1.0, 1.0, 1.5)
                    L.aisle_rows = getattr(L, "aisle_rows", set()) | {round(y, 2)}
                if kind == "door" and is_room:  # the way through it stays clear of furniture (walkers may use it)
                    way = (x - math.sin(rz) * 2.6, y + math.cos(rz) * 2.6, 2.2)
                    spots["floor"].claim(*way)
                    L.door_ways = getattr(L, "door_ways", []) + [way]
                if spans:
                    L.wall_marks = getattr(L, "wall_marks", []) + [(w_, a, b, zlo, zhi, kind in kit.ON_WALL) for w_, a, b in spans]
                ok = True
                break
        if not ok:
            for ob in built.parts + built.lights + [built.root]:
                bpy.data.objects.remove(ob, do_unlink=True)
            L.notes.append(f"no room for {oid} #{k + 1} in {L.id}")
            continue
        placed += 1
        if kind == "door" and o.get("leads") == "outside":
            L.outside_doors = getattr(L, "outside_doors", set()) | {name}
        if long_bridge:  # nothing else stands on the bridge or its ramps
            n = int(foot[1] / max(foot[0], 1.0)) + 1
            for j in range(n + 1):
                spots["floor"].claim(x, y - foot[1] / 2 + j * foot[1] / n, foot[0] / 2 + 0.5)
            _clear_bridgehead(L, col, built)
        L.lights += built.lights
        L.things.setdefault(oid, built.root)
        L.placed.append((name, built, kind))
        if o.get("smoldering"):
            L.smoldering.append((name, built, kind))
        if o.get("burning"):
            L.burning.append((name, built, kind))
        if built.seat and zone in ("center-back", "left", "right", "center", "back"):
            sx, front, top = built.seat[:3]
            turn = built.seat[3] if len(built.seat) > 3 else 0.0  # a bench at a table faces the table
            L.SEATS.append({"x": x, "y": y, "rz": rz + turn, "sx": sx, "front": front, "top": top + z, "thing": oid})
        if getattr(built, "lie", None):  # a bed: somewhere to sleep (render.stage lays a sleeper on it, head to the headboard)
            lx, ly, top = built.lie
            c_, s_ = math.cos(rz), math.sin(rz)
            L.BEDS.append({"x": x + lx * c_ - ly * s_, "head_y": y + lx * s_ + ly * c_, "rz": rz, "top": top + z, "thing": oid, "world": True})
    return placed


# ----------------------------------------------------------------------------- light

def _photo_sky(L):
    """This place is under the photographed sky (a town, open land, a burned room whose roof fell in): the visual check
    counts what the camera sees of it above the horizon as sky, not as a hole in the set (no dome object to hit)."""
    sc = bpy.context.scene
    sc["photo_sky"] = [x for x in sc.get("photo_sky", []) if abs(x - L.O.x) > 1.0] + [L.O.x]


DOOR_LEAF = ("leaf", "planks", "strap", "ring", "panel", "plate", "knob", "hinge")  # what swings with a door's leaf
DOOR_OPEN = -1.53  # radians about the hinge: the leaf swings out of the room, into the hall behind it


def _doorways(L, col):
    """Doors that open (owner, 2026-12-08). A door the plan hangs on a room's wall is a real doorway: the wall (and its
    skirting and panelling) cut through where the leaf stands, a short lit hall behind it (an open door never shows a
    void), the leaf and what's on it turning on a hinge at its left edge. It swings out, into the hall, clear of
    everything in the room. People who walk in or out of the room go through it (render.plan_move)."""
    import bmesh
    import arch
    t = 0.6 * arch.M  # the walls' thickness (rooms.py builds them 0.6 m thick)
    mats = {}
    for o in col.objects:  # the room's own surfaces: its plaster, its floorboards, its ceiling
        base = o.name.split(".")[0]
        if o.type == "MESH" and o.active_material:
            for key, ok in (("wall", base in ("wall_back", "wall_left", "wall_right")), ("floor", base == "ground_room"),
                            ("ceiling", base.startswith("ceiling_") and "beam" not in base)):
                if ok and key not in mats:
                    mats[key] = o.active_material
    bpy.context.view_layer.update()
    for name, built, kind in list(L.placed):
        if kind != "door":
            continue
        root = built.root
        Mw = root.matrix_world.copy()
        Mi = Mw.inverted()

        def part(o):
            base = o.name.split(".")[0]
            return base[len(name) + 1:] if base.startswith(name + "_") else ""
        leaf = [o for o in built.parts if o.type == "MESH" and part(o).startswith(DOOR_LEAF)]
        main = next((o for o in leaf if part(o) == "leaf"), None)
        if main is None:
            continue
        cs = [Mi @ (main.matrix_world @ Vector(c)) for c in main.bound_box]
        x0, x1 = min(c.x for c in cs), max(c.x for c in cs)
        yb, top = min(c.y for c in cs), max(c.z for c in cs)
        rz = root.rotation_euler.z
        wall = "back" if abs(math.sin(rz)) < 0.5 else ("left" if root.location.x < 0 else "right")

        def block(nm, lo, hi, mat=None):  # a box in the door's own frame (x along the wall, +y into the room)
            bm = bmesh.new()
            uv = bm.loops.layers.uv.new()
            bmesh.ops.create_cube(bm, size=1.0, calc_uvs=True)
            for v in bm.verts:
                v.co = Vector([lo[i] + (v.co[i] + 0.5) * (hi[i] - lo[i]) for i in range(3)])
            me = bpy.data.meshes.new(nm)
            bm.to_mesh(me)
            bm.free()
            if mat:
                me.materials.append(mat)
            ob = bpy.data.objects.new(nm, me)
            col.objects.link(ob)
            ob.matrix_world = Mw
            return ob

        def aabb(ob):
            ws = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
            return Vector([min(w[i] for w in ws) for i in range(3)]), Vector([max(w[i] for w in ws) for i in range(3)])

        def meets(a, b, pad=0.0):
            return all(a[0][i] - pad <= b[1][i] and b[0][i] - pad <= a[1][i] for i in range(3))
        # the doorway: through the wall and everything along it there (skirting, panelling), never the windows
        cutter = block(f"{name}_doorcut", (x0 - 0.06, -t - 0.5, -0.5), (x1 + 0.06, 0.5, top + 0.05))
        bpy.context.view_layer.update()
        cut = aabb(cutter)
        for ob in [o for o in col.objects if o.type == "MESH" and o.name.startswith(f"wall_{wall}") and "_win" not in o.name]:
            if not meets(aabb(ob), cut):
                continue
            mod = ob.modifiers.new("doorway", "BOOLEAN")
            mod.operation, mod.object = "DIFFERENCE", cutter
            try:
                mod.solver = "EXACT"
            except (TypeError, AttributeError):
                pass
            dg = bpy.context.evaluated_depsgraph_get()
            me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
            ob.modifiers.remove(mod)
            old, ob.data = ob.data, me
            if old.users == 0:
                bpy.data.meshes.remove(old)
        bpy.data.objects.remove(cutter, do_unlink=True)
        # the hall behind it: room for the leaf to swing and for someone to wait out of sight. Every face of it on
        # its own level (no two parts share a surface: they would shimmer)
        w = x1 - x0
        ix0, ix1, back, hz = x0 - 0.5, x1 + 0.5, -t - (w + 3.0), top + 1.3
        outside = name in getattr(L, "outside_doors", set())
        hall = [block(f"ground_{name}_hall", (ix0 - 0.2, back - 0.2, -0.5), (ix1 + 0.2, -0.7, 0.0), mats.get("floor")),
                block(f"wall_{wall}_hall_{name}_l", (ix0 - 0.35, back - 0.35, -0.3), (ix0, -t + 0.6, hz + 0.4), mats.get("wall")),
                block(f"wall_{wall}_hall_{name}_r", (ix1, back - 0.35, -0.3), (ix1 + 0.35, -t + 0.6, hz + 0.4), mats.get("wall"))]
        if outside:
            # the door opens onto the night (docs/14: "sneaks in through the oak doors on a stormy night"): a porch open to
            # the sky, the dark street beyond, rain falling in it, a cold light; lightning lights it (render.lightning)
            night = material(f"{name}_night_sky", "#121A2C", 1.0, emission="#1A2440", strength=1.0)
            L.flash_cards = getattr(L, "flash_cards", []) + [(night, 1.0)]
            hall.append(block(f"fx_{name}_night", (ix0 - 30.0, back - 30.4, -2.0), (ix1 + 30.0, back - 30.0, hz + 30.0), night))
            hall.append(block(f"fx_{name}_street", (ix0 - 30.0, back - 30.0, -0.6), (ix1 + 30.0, back - 0.25, -0.12), mats.get("floor")))
            dark = material(f"{name}_houses", "#0B0D14", 0.9)
            lit = kit.glow("#FFC46A", 4.0)
            for k, (bx, bh) in enumerate(((-16.0, 6.0), (-8.5, 9.0), (-1.5, 7.0), (6.0, 10.0), (13.0, 6.5))):  # houses far across the street
                hall.append(block(f"fx_{name}_house{k}", (ix0 + bx - 3.4, back - 26.0, -0.5), (ix0 + bx + 3.4, back - 22.0, bh), dark))
                if k % 2 == 0:  # a lit window here and there
                    hall.append(block(f"fx_{name}_lit{k}", (ix0 + bx - 0.5, back - 21.95, bh * 0.55), (ix0 + bx + 0.5, back - 21.9, bh * 0.55 + 1.2), lit))
            ld = bpy.data.lights.new(f"{name}_porch_light", "POINT")
            ld.energy, ld.color, ld.shadow_soft_size = 45.0, (0.62, 0.72, 1.0), 1.5
            lamp = bpy.data.objects.new(f"{name}_porch_light", ld)
            col.objects.link(lamp)
            lamp.matrix_world = Mw @ Matrix.Translation(((x0 + x1) / 2, back + 0.5, hz + 1.5))
            L.lights.append(lamp)
            fd = bpy.data.lights.new(f"{name}_lightning", "AREA")  # a flash from the sky behind them, in through the door
            fd.energy, fd.color, fd.size, fd.use_shadow = 0.0, (0.78, 0.85, 1.0), 6.0, False
            flash = bpy.data.objects.new(f"{name}_lightning", fd)
            col.objects.link(flash)
            flash.matrix_world = Mw @ Matrix.Translation(((x0 + x1) / 2, back - 3.0, hz + 6.0)) @ Matrix.Rotation(1.1, 4, "X")
            L.flashes = getattr(L, "flashes", []) + [(flash, 9000.0)]
            c0, c1 = Mw @ Vector((ix0 - 1.0, back - 5.5, 0.0)), Mw @ Vector((ix1 + 1.0, -t - 0.4, 0.0))
            atmos.weather(f"{name}_rain", col, "rain", ((c0.x + c1.x) / 2, (c0.y + c1.y) / 2, 0.0),
                          (abs(c1.x - c0.x) / 2, abs(c1.y - c0.y) / 2), seed=L.index + 7)
            L.notes.append(f"{name}: opens onto the night outside in {L.id}")
        else:
            hall += [block(f"wall_{wall}_hall_{name}_back", (ix0 - 0.3, back - 0.3, -0.28), (ix1 + 0.3, back, hz + 0.38), mats.get("wall")),
                     block(f"ceiling_{name}_hall", (ix0 - 0.25, back - 0.25, hz), (ix1 + 0.25, -t + 0.55, hz + 0.3), mats.get("ceiling") or mats.get("wall"))]
            ld = bpy.data.lights.new(f"{name}_hall_lamp", "POINT")
            ld.energy, ld.color, ld.shadow_soft_size = 120.0, (1.0, 0.86, 0.68), 0.6
            lamp = bpy.data.objects.new(f"{name}_hall_lamp", ld)
            col.objects.link(lamp)
            lamp.matrix_world = Mw @ Matrix.Translation(((x0 + x1) / 2, (back - t) / 2, hz - 0.8))
            L.lights.append(lamp)
        bpy.context.view_layer.update()
        # a window's painted view never reaches into the hall: it stops at the hall's side
        core = [o for o in hall if not o.name.startswith("fx_")]  # the hall itself, not the night beyond an outside door
        lo_h = Vector([min(aabb(o)[0][i] for o in core) for i in range(3)])
        hi_h = Vector([max(aabb(o)[1][i] for o in core) for i in range(3)])
        for card in [o for o in col.objects if o.name.startswith("fx_") and o.name.split(".")[0].endswith("_sky")]:
            a = aabb(card)
            if not meets(a, (lo_h, hi_h), 0.05):
                continue
            ax = 0 if a[1].x - a[0].x >= a[1].y - a[0].y else 1
            left, right = lo_h[ax] - 0.05 - a[0][ax], a[1][ax] - (hi_h[ax] + 0.05)
            keep = (a[0][ax], lo_h[ax] - 0.05) if left >= right else (hi_h[ax] + 0.05, a[1][ax])
            mi = card.matrix_world.inverted()
            for v in card.data.vertices:
                p = card.matrix_world @ v.co
                p[ax] = min(max(p[ax], keep[0]), keep[1])
                v.co = mi @ p
        # the hinge: the leaf and what's on it turn about its left edge, on the hall side of the leaf
        hinge = bpy.data.objects.new(f"{name}_hinge", None)
        col.objects.link(hinge)
        hinge.parent = root
        hinge.matrix_world = Mw @ Matrix.Translation((x0, yb, 0.0))
        bpy.context.view_layer.update()
        for o in leaf:
            mw = o.matrix_world.copy()
            o.parent = hinge
            o.matrix_world = mw
            o["swings"] = True  # the visual check follows it frame by frame
        cx = (x0 + x1) / 2
        L.DOORS.append({"name": name, "hinge": hinge, "width": w, "wall": wall,
                        "hall": Mw @ Vector((cx, back + 1.4, 0.0)),  # where someone waits, clear of the swing
                        "sill": Mw @ Vector((cx, -t / 2, 0.0)), "front": Mw @ Vector((cx, 2.6, 0.0)),
                        "hinge_at": Mw @ Vector((x0, yb, 0.0))})
        L.notes.append(f"{name}: a doorway people walk through in {L.id}")


def _light_it(L, col, is_room):
    sp = L.spec
    time = sp.get("time") if sp.get("time") in SKIES else ("night" if L.night else "day")
    mood = sp.get("mood") if sp.get("mood") in MOODS else ("eerie" if L.scary else "warm")
    fill_col, fill_k, key_k, haze = MOODS[mood]
    if sp.get("weather") == "fog":
        haze = max(haze, 0.012)
    if sp.get("state") == "burned":
        haze = 0.0  # a burned place is clear and black, with smoke rising: no pale morning haze washing it out
    top, horizon, stars, sun, sun_col, sun_e, w_col, w_str = SKIES[time]
    before = {o.name for o in bpy.data.objects if o.type == "LIGHT"}
    if is_room:
        W, B, H = L.size
        K.light("room_fill", "AREA", (0, -B / 2 + 2, H - 0.6), (1700 if time != "night" else 950) * fill_k * max(1.0, W * B / 230), fill_col, aim=(0, -B / 2 + 2, 0), size=min(W, B))
        L.world = ("#2A2A34" if time == "night" else "#5A5A64", 0.35)
        import arch
        if getattr(L, "open_sky", False) and arch.sky(bpy.context.scene, time, strength=0.9 if time == "night" else 1.0, sun_from=125.0):
            L.world = ("#FFFFFF", 0.9 if time == "night" else 1.0)  # the roof is gone: the real sky over the ruin
            _photo_sky(L)
    else:
        if sp.get("weather") in ("rain", "fog", "snow", "storm"):
            top, horizon = kit.shade(top, 0.6 if sp.get("weather") != "storm" else 0.4), kit.shade(horizon, 0.7 if sp.get("weather") != "storm" else 0.45)
            sun_e *= 0.55
        import arch
        if (getattr(L, "town", False) or getattr(L, "land", False)) and sp.get("weather") not in ("rain", "fog", "snow", "storm") and arch.sky(bpy.context.scene, time, strength=0.9 if time == "night" else 1.0, sun_from=125.0):
            # a town reaches far past the sky dome (150): a photographed sky (CC0) all round instead, its own sun
            # from behind the camera's left, lighting the buildings across the junction (the world follows the place)
            L.world = ("#FFFFFF", 0.9 if time == "night" else 1.0)
            _photo_sky(L)
        else:
            dome = K.sky(col, top, horizon, stars=stars, sun=sun, sun_color=sun_col, sun_size=5.0 if time == "night" else 7.0)
            if getattr(L, "town", False) or getattr(L, "land", False):  # no photo sky: the dome made big enough for it all
                dome.scale = (11.0, 11.0, 11.0)
                for ob in col.objects:
                    if ob.name.startswith("sky_sun"):
                        ob.location = ob.location * 11.0
                        ob.scale = (11.0, 11.0, 11.0)
            aim = (22, -29, 0) if time != "night" else (-22, -29, 0)
            K.light("sun", "SUN", (0, 0, 50), sun_e, sun_col if time != "day" else "#FFF0D0", aim=aim, angle=math.radians(2.0))
            K.sky_fill(1.6 if time != "night" else 0.4, "#B8C8F0" if time != "night" else "#4A5C9C", (-0.6, -0.35, -0.72))
            L.world = (w_col, w_str)
    K.character_lights(L.scary or time == "night", daylight=(not is_room and time == "day"))
    for ob in bpy.data.objects:
        if ob.type == "LIGHT" and ob.name not in before:
            if not is_room or ob.data.type != "SUN":
                ob.data.energy *= key_k if ob.name.startswith(("key", "rim")) else 1.0
            if is_room and ob.name.startswith(("key", "fill", "rim")):
                # the character lights stand inside this room: in a small room they'd be behind the walls and
                # above the ceiling, and the walls would block them (a dark room, 2026-11-30)
                W, B, H = L.size
                lx, ly, lz = ob.location
                ob.location = (max(-W / 2 + 0.8, min(W / 2 - 0.8, lx)), max(-B + 0.8, min(FRONT - 1.0, ly)), min(H - 0.6, lz))
                if ob.data.type == "AREA":
                    ob.data.size = min(ob.data.size, W * 0.5, H * 0.5)
                aim = Vector((0.0, -2.0, 2.5)) - ob.location
                ob.rotation_euler = aim.to_track_quat("-Z", "Y").to_euler()
            L.lights.append(ob)
    if haze:  # in a box around this place only (a world volume swallows sunlight, docs/03 Places)
        m = bpy.data.materials.new("sky_haze_mat")
        m.use_nodes = True
        mt = m.node_tree
        mt.nodes.clear()
        out = mt.nodes.new("ShaderNodeOutputMaterial")
        vol = mt.nodes.new("ShaderNodeVolumeScatter")
        vol.inputs["Density"].default_value = haze
        mt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
        hb = K._mesh("sky_haze", col, m, lambda bm: __import__("bmesh").ops.create_cube(bm, size=1.0))
        hb.scale = (120.0, 120.0, 60.0)
        hb.location = (0.0, 0.0, 25.0)


# ----------------------------------------------------------------------------- fire, smoke, snow, rain, ash (atmos.py)

BURNABLE = ("house", "building", "townhouse", "shopfront", "tavern", "workshop", "church", "tower", "bookshelf", "cart", "crate", "barrel", "tent", "hay-bale", "market-stall", "curtain",
            "banner", "table", "desk", "wardrobe", "cabinet", "tree", "pine", "chest", "sack", "throne", "bench", "pew", "filing-cabinet")
FRAMES = 3600  # fire lights flicker for up to two minutes


def _world_box(built):
    bpy.context.view_layer.update()
    pts = [ob.matrix_world @ Vector(c) for ob in built.parts for c in ob.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def _burn(L, col, name, built, kind, seed, ceiling=None):
    lo, hi = _world_box(built)
    w, d, h = hi.x - lo.x, hi.y - lo.y, hi.z - lo.z
    c = (lo + hi) / 2
    scale = max(0.8, min(2.2, max(w, d) / 3.0))
    room_above = (ceiling - hi.z) if ceiling else None
    smoke = room_above is None or room_above > 2.0
    atmos.fire(name, col, (c.x, c.y, hi.z - 0.1), w, d, scale, seed=seed, frames=FRAMES, smoke=smoke,
               smoke_height=min(16.0 * scale, room_above - 0.5) if room_above else None)
    if kind in ("house", "building", "townhouse", "shopfront", "tavern", "workshop", "church", "tower"):  # flames out of the front
        rz = built.root.matrix_world.to_euler()[2]  # (in the world: a town's buildings turn with the town)
        front = Vector((-math.sin(rz), math.cos(rz), 0))
        across = Vector((math.cos(rz), math.sin(rz), 0))
        half = abs(front.x) * w / 2 + abs(front.y) * d / 2
        wide = abs(across.x) * w + abs(across.y) * d
        # out of its doors and windows, where a camera at a person's height sees them, all along the front (the facts
        # video's town: flames at 30-80% of a 52 m front stood 15-40 m up, over every street shot, and "Flames erupt"
        # showed a calm street)
        n = max(3, min(6, round(wide / 7.0)))
        size = max(2.2, min(5.0, wide / n * 0.7))
        for j in range(n):
            u = (j + 0.5) / n - 0.5
            z = min(h * 0.75, (0.4, 3.2, 1.4, 5.5, 0.8, 2.4)[j])
            spot = c + front * (half + 0.3) + across * (u * wide * 0.9) + Vector((0, 0, lo.z - c.z + z))
            atmos.fire(f"{name}_front{j}", col, tuple(spot), size, 1.2, 1.3 if size > 3.0 else 1.0, seed=seed + 31 * (j + 1),
                       frames=FRAMES, smoke=j == n // 2, light=j == n // 2)


def _effects(L, col, spec, rnd, is_room):
    """Things on fire, a place on fire, and what falls from the sky."""
    eff = set(spec.get("effects") or [])
    ceiling = L.size[2] if is_room and spec.get("ceiling", "flat") != "none" else None
    if "fire" in eff and not L.burning:  # the place is on fire: set its biggest burnable things alight
        cands = [(n, b, k) for n, b, k in L.placed if k in BURNABLE]
        cands.sort(key=lambda t: -max(t[1].foot))
        L.burning = cands[:3]
        if getattr(L, "plots", None):  # a town on fire: its own buildings burn, those in view nearest the stage
            # (the facts plan's burning building became one of the town's rows, and the flames went with it: the
            # streets "on fire" showed one smoke column behind the houses; then a burning stall was all of it)
            L.burning = cands[:1]
            bpy.context.view_layer.update()
            near = sorted((p for p in L.plots if p.matrix_world.translation.y < 4.0 and abs(p.matrix_world.translation.x) < 26.0),
                          key=lambda p: (p.matrix_world.translation - Vector((0.0, -12.0, 0.0))).length)
            lit = 0  # three of them (a burning stall in the street doesn't count for the buildings)
            for p in near:
                parts = [o for o in p.children_recursive if o.type == "MESH" and not o.name.startswith("fx_")]
                if parts:
                    L.burning.append((p.name, SimpleNamespace(parts=parts, root=p), "building"))
                    lit += 1
                if lit == 3:
                    break
        if not L.burning and not is_room:  # nothing to burn: fires in the background
            for j, x in enumerate((-12.0, 3.0, 14.0)):
                y = -20.0 - rnd.uniform(0, 8)
                atmos.fire(f"blaze{j}", col, (x, y, 0.2), 3.0, 3.0, 1.6, seed=j * 13 + 5, frames=FRAMES)
    for j, (name, built, kind) in enumerate(L.burning):
        _burn(L, col, f"burn-{name}", built, kind, seed=j * 17 + 3, ceiling=ceiling)
    for j, (name, built, kind) in enumerate(L.smoldering):  # the morning after: thin smoke and a few sparks
        lo, hi = _world_box(built)
        c = (lo + hi) / 2
        w, d = max(1.0, (hi.x - lo.x) / 2), max(1.0, (hi.y - lo.y) / 2)
        atmos.stream(f"smolder-{name}", col, at=(c.x, c.y, hi.z - 0.3), area=(w * 0.6, d * 0.6), height=14.0, count=int(30 + w * 8),
                     speed=1.1, size=(0.5, 2.2), emit=0.0, alphas=(0.55, 0.0), wobble=0.5, colors=[(0.0, "#2E2A28"), (1.0, "#6A6866")],
                     seed=j * 29 + 7, spread_up=1.0)
    open_sky = not is_room or spec.get("ceiling") == "none"
    W = L.size[0] / 2 if is_room else 24.0
    area_at = (0.0, -6.0 if is_room else -8.0, 0.0)
    area = (W, (L.size[1] + 22.0) / 2 if is_room else 32.0)
    weather = spec.get("weather")
    if weather in ("snow", "rain", "storm") and open_sky:
        atmos.weather("sky", col, "rain" if weather == "storm" else weather, area_at, area, seed=L.index)
    if weather == "storm":
        # lightning (docs/14, "a stormy night"): a flash from the sky, keyed by the renderer in this place's shots
        # (render.lightning). Outdoors it lights everything; in a room it comes in through the windows, and through a
        # door to the outside (builder._doorways)
        H = L.size[2] if is_room else 40.0
        ld = bpy.data.lights.new("sky_lightning", "SUN" if not is_room else "AREA")
        ld.energy, ld.color, ld.use_shadow = 0.0, (0.8, 0.86, 1.0), not is_room
        if is_room:
            ld.size = L.size[0]
        flash = bpy.data.objects.new("sky_lightning", ld)
        col.objects.link(flash)
        flash.location = (0.0, -2.0, H - 0.5) if is_room else (0.0, -30.0, 60.0)
        flash.rotation_euler = (0.0, 0.0, 0.0) if is_room else (0.6, 0.0, 0.3)
        L.flashes = getattr(L, "flashes", []) + [(flash, 1600.0 if is_room else 9.0)]
    if "ash" in eff or ("fire" in eff and spec.get("time") == "dawn"):
        atmos.weather("air", col, "ash", area_at, area, seed=L.index + 1)
    if "embers" in eff or "fire" in eff:
        atmos.weather("sparks", col, "embers", (0.0, -10.0, 0.0), (W * 0.8, 10.0), seed=L.index + 2)
    if "smoke" in eff and not is_room:
        for j, x in enumerate((-16.0, 6.0, 20.0)):
            atmos.weather(f"haze{j}", col, "smoke", (x, -34.0 - j * 4, 0.0), (3.0, 3.0), seed=L.index * 5 + j)


# ----------------------------------------------------------------------------- the same place, later (owner, 2026-12-02)
# "By dawn, the library was ash": the archive the viewer saw burning, now black and smoking, not a new empty room.

STATE_KEYS = ("base", "size", "floor", "walls", "ceiling", "ceiling_material", "ground", "features", "objects", "era",
              "buildings", "street")  # (what the buildings are made of, a narrow lane: the street on fire is the same street)
_CHARRED = {}


def _charred(m, k=1.0):
    """A burnt copy of a material: almost black, dull, any glow put out. k < 1 is lighter: soot on a street (0.3 =
    the colour kept at about a third)."""
    if m is None:
        return None
    key = (m.name, k)
    if key in _CHARRED:
        return _CHARRED[key]
    c = m.copy()
    c.name = f"{m.name}_{'charred' if k >= 1 else 'sooty'}"
    f = (0.07, 0.06, 0.055) if k >= 1 else (k, k * 0.95, k * 0.9)  # the share of each colour channel kept
    if c.use_nodes and c.node_tree:
        nt = c.node_tree
        for n in list(nt.nodes):
            if n.type == "BSDF_PRINCIPLED":
                base = n.inputs["Base Color"]
                if base.is_linked:
                    mul = nt.nodes.new("ShaderNodeMix")
                    mul.data_type, mul.blend_type = "RGBA", "MULTIPLY"
                    mul.inputs["Factor"].default_value = 1.0
                    nt.links.new(base.links[0].from_socket, mul.inputs["A"])
                    mul.inputs["B"].default_value = (*f, 1.0)
                    nt.links.new(mul.outputs["Result"], base)
                else:
                    r, g, b, a = base.default_value
                    base.default_value = (r * f[0] + 0.012, g * f[1] + 0.011, b * f[2] + 0.01, a)
                n.inputs["Roughness"].default_value = 0.95
                if "Emission Strength" in n.inputs:
                    n.inputs["Emission Strength"].default_value = 0.0
            elif n.type == "EMISSION":
                n.inputs["Strength"].default_value = 0.0
    _CHARRED[key] = c
    return c


def _ground_under(x, y, foot, rz, L=None):
    """The lowest terrain under a footprint (w, d) turned by rz: a 4 x 4 grid of samples over it. In a town: the
    road, sidewalk or yard under its middle (it stands on one of them, kept clear of the kerbs' edge by its zone)."""
    if getattr(L, "ground_at", None):
        return L.ground_at(x, y)
    c, s = math.cos(rz), math.sin(rz)
    pts = [((i / 3 - 0.5) * foot[0], (j / 3 - 0.5) * foot[1]) for i in range(4) for j in range(4)]
    return min(K.height(x + px * c - py * s, y + px * s + py * c) for px, py in pts)


_GONE = []


def _gone():
    """A material that isn't there (a burned tree's leaves): seen through, casting nothing."""
    if not _GONE:
        m = bpy.data.materials.new("burned_gone")
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        nt.links.new(tr.outputs[0], out.inputs["Surface"])
        try:
            m.surface_render_method = "DITHERED"
        except AttributeError:
            m.blend_method = "CLIP"
        _GONE.append(m)
    return _GONE[0]


def _ruin(pivot, meshes, rnd, burned, low=False):
    """A building gutted as a whole (owner, 2026-12-04: burned places that read as burned): its roof gone, its glass
    gone (the windows gape), its walls broken off bay by bay at ragged, slanting heights. Every part of it (walls,
    balconies, signs, awnings) is cut by the same breaks, in the frame of the plot it stands on, so nothing is left
    floating where the wall behind it fell."""
    import bmesh
    bpy.context.view_layer.update()
    inv = pivot.matrix_world.inverted()
    rel = {o: inv @ o.matrix_world for o in meshes}
    corners = [rel[o] @ Vector(c) for o in meshes for c in o.bound_box]
    if not corners:
        return
    x0, x1 = min(c.x for c in corners), max(c.x for c in corners)
    z0, z1 = min(c.z for c in corners), max(c.z for c in corners)
    n = max(2, int((x1 - x0) / 9.0))  # bays about 3 m wide
    bounds = [x0 + (x1 - x0) * i / n for i in range(n + 1)]
    # low: a street burned down (the London fire review, 2026-12-10: "destroying thousands of homes", and the ruins
    # still stood two storeys tall): stubs of wall, a chimney or a gable end standing here and there
    def top():
        if low:
            return rnd.uniform(0.45, 0.62) if rnd.random() < 0.2 else rnd.uniform(0.1, 0.38)
        return rnd.uniform(0.42, 0.8 if burned else 0.9)
    cuts = [(bounds[i], bounds[i + 1], z0 + (z1 - z0) * top(), rnd.uniform(-0.35, 0.35)) for i in range(n)]

    def bulk(o):
        cs = [rel[o] @ Vector(c) for c in o.bound_box]
        return (max(c.x for c in cs) - min(c.x for c in cs)) * (max(c.y for c in cs) - min(c.y for c in cs)) * (max(c.z for c in cs) - min(c.z for c in cs))
    # each part breaks a little lower than the bigger ones (7 mm a step): where two parts overlap (a room's walls in
    # its corners, a window frame set into its wall) their broken tops never lie on each other and shimmer, and what
    # hangs on a wall never stands above the wall's break
    drop = {o: 0.02 * min(j, 24) for j, o in enumerate(sorted(meshes, key=bulk, reverse=True))}
    for ob in meshes:
        A = rel[ob]
        Ai = A.inverted()
        A3t = A.to_3x3().transposed()

        def plane(co, no):  # a plane given in the plot's frame, in this part's own
            return Ai @ Vector(co), (A3t @ Vector(no)).normalized()
        me = ob.data
        names = [m.name if m else "" for m in me.materials]
        gone = {i for i, nm in enumerate(names) if nm.startswith(("arch_roof", "arch_slate", "arch_glass", "arch_plastic_glass", "arch_pane"))}
        bm = bmesh.new()
        bm.from_mesh(me)
        closed = not gone and bool(bm.edges) and not any(e.is_boundary for e in bm.edges)
        if gone:
            bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in gone], context="FACES")
        bmesh.ops.triangulate(bm, faces=bm.faces[:])  # big many-sided faces don't cut cleanly; triangles do
        ox = [(A @ Vector(c)).x for c in ob.bound_box]
        if max(ox) - min(ox) < 0.5 * (x1 - x0) / n:
            # a small thing (a clock, a picture, a window's frame) breaks whole, under the break of every bay it spans:
            # split between two bays, a clock's dial was cut at two heights and its hole filled by one warped face
            for xa, xb, h, tilt in cuts:
                if max(ox) < xa or min(ox) > xb or not bm.faces:
                    continue
                co, no = plane(((xa + xb) / 2, 0.0, h - drop[ob]), (tilt, 0.0, 1.0))
                bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=no, clear_outer=True)
                bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
                if closed:  # capped flat on this break before the next one cuts it
                    cap = bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=4096)["faces"]
                    if cap:
                        bmesh.ops.triangulate(bm, faces=cap)
        else:
            # split into one piece per bay first, each closed on its own: cut while the bays shared their seam, one
            # bay's cut took the seam's points from the next bay's wall and left holes (filled by warped faces)
            seam = []
            for xb in bounds[1:-1]:
                if bm.faces:
                    co, no = plane((xb, 0.0, 0.0), (1.0, 0.0, 0.0))
                    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=no)
                    tol = 1e-3 + abs(xb) * 2e-6
                    seam += [e for e in bm.edges if all(abs((A @ v.co).x - xb) < tol for v in e.verts)]
            if seam:
                bmesh.ops.split_edges(bm, edges=list(set(seam)))
                if closed:
                    bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=4096)
            pieces, seen = [], set()
            for f0 in bm.faces:  # the connected pieces, each in the bay where most of it stands
                if f0 in seen:
                    continue
                stack, piece = [f0], []
                seen.add(f0)
                while stack:
                    f = stack.pop()
                    piece.append(f)
                    for e in f.edges:
                        for g in e.link_faces:
                            if g not in seen:
                                seen.add(g)
                                stack.append(g)
                pieces.append(piece)
            bays = [[] for _ in cuts]
            for piece in pieces:
                vs = {v for f in piece for v in f.verts}
                mx = sum((A @ v.co).x for v in vs) / len(vs)
                k = next((i for i, c in enumerate(cuts) if c[0] <= mx <= c[1]), 0 if mx < cuts[0][0] else len(cuts) - 1)
                bays[k] += piece
            for (xa, xb, h, tilt), faces in zip(cuts, bays):  # one cut a bay: its pieces share nothing with the next bay's
                if not faces:
                    continue
                co, no = plane(((xa + xb) / 2, 0.0, h - drop[ob]), (tilt, 0.0, 1.0))
                geom = list({v for f in faces for v in f.verts}) + list({e for f in faces for e in f.edges}) + faces
                bmesh.ops.bisect_plane(bm, geom=geom, plane_co=co, plane_no=no, clear_outer=True)
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
            if closed:  # each piece's broken top capped, flat on its own break: a wall shows its thickness where it
                bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=4096)  # broke, and stays a solid
        bm.to_mesh(me)
        bm.free()
        if not me.polygons:
            ob.hide_render = ob.hide_viewport = True
        ob["ruined"] = True


def _aftermath(L, col, spec, rnd, is_room, made, spots):
    """Burned: the town's buildings gutted (roofs and glass gone, walls broken off), every surface charred, the trees
    bare, lamps out, rubble and charred beams among the things. Ruined: the buildings broken, rubble, nothing charred."""
    burned = spec.get("state") == "burned"
    if is_room and burned:
        # a burned room: the ceiling fell in (the sky overhead), the glass is gone, the walls stand broken, and what
        # hung on them is broken with them or gone
        for ob in made:
            if ob.type == "MESH" and (ob.name.startswith("ceiling_") or ("_win" in ob.name and ob.name.endswith(("_glass", "_sky")))):
                ob.hide_render = ob.hide_viewport = True  # (a window's painted view too: the real sky shows through it now)
        pivot = bpy.data.objects.new(f"{L.id}_ruin", None)
        col.objects.link(pivot)
        walls = [o for o in made if o.type == "MESH" and o.name.startswith("wall_") and o.data.users == 1]
        walls += [o for _n, b, k in L.placed if k in kit.ON_WALL for o in b.parts if o.type == "MESH" and o.data.users == 1]
        if walls:
            _ruin(pivot, walls, rnd, True)
        L.open_sky = True
        # and it stands in burned land: over its broken walls the camera sees ground to the horizon, not the void
        # under a room built in the air (a high wide shot looked down past the walls into nothing, 2026-12-08)
        box("ground_ruin_land", (3000.0, 3000.0, 0.3), (0.0, 0.0, -0.17), K.ground_mat("ruin_ash", "#433C35", "#2E2925", scale=2.5, bump=0.2), col, 0.0)
    if not is_room:
        # each building as a whole: the town's plots, and the kit's own buildings standing in an open place
        groups = [o for o in made if o.type == "EMPTY" and _bare(o.name).endswith("_plot")]
        groups += [b.root for _n, b, k in L.placed if k in kit.ERA_KINDS or k in ("church", "tower")]
        for g in groups:
            meshes = [o for o in g.children_recursive if o.type == "MESH" and o.data.users == 1 and not o.name.startswith("fx_")]
            names = {sl.material.name for o in meshes for sl in o.material_slots if sl.material}
            walls = ("arch_roof", "arch_slate", "arch_brick", "arch_stucco", "arch_stone", "arch_ashlar", "arch_medieval", "arch_brownstone",
                     "arch_concrete", "arch_plaster", "arch_wood", "furn_")
            if meshes and (not _bare(g.name).endswith("_plot") or any(nm.startswith(walls) for nm in names)):  # a building, not a garden tree
                _ruin(g, meshes, rnd, burned, low=burned)
        for ob in made:
            if ob.type != "MESH":
                continue
            names = [sl.material.name if sl.material else "" for sl in ob.material_slots]
            if burned and any(n.startswith("leaf") or n.startswith("arch_leaf") for n in names):
                for slot in ob.material_slots:  # the leaves burned off: this tree only (copies elsewhere keep theirs)
                    if slot.material and slot.material.name.startswith(("leaf", "arch_leaf")):
                        slot.link = "OBJECT"
                        slot.material = _gone()
    for ob in made:
        if ob.type == "LIGHT" and ob.name.split("_")[0] not in ("key", "fill", "rim", "room", "sun"):
            ob.data.energy = 0.0  # the lamps and candles of the place before are out
            continue
        if ob.type != "MESH" or not burned:
            continue
        part = ob.name.split("_", 1)[1].split(".")[0] if "_" in ob.name else ""
        if part.startswith("roof") or part == "cornice":
            # the roofs burned away: the walls stand open to the sky (hidden, not deleted: the object lists keep them)
            ob.hide_render = ob.hide_viewport = True
            continue
        if not is_room and ob.name.startswith(("river", "lake", "hills", "mountain", "sky_", "town_")):
            continue  # outdoors the land around didn't burn (the town's far rows, "skyn" and the like, did)
        if ob.data.users > 1:  # a shared mesh (the town's trees): char this one, not every copy in every place
            for slot in ob.material_slots:
                m_ = slot.material
                slot.link = "OBJECT"
                slot.material = m_
        if any(slot.material is _GONE[0] for slot in ob.material_slots if _GONE):
            for slot in ob.material_slots:
                if slot.material is not _GONE[0]:
                    slot.material = _charred(slot.material)
            continue
        if not is_room and ob.name.startswith(("ground", "road", "path")):
            for slot in ob.material_slots:  # the streets of a burned town are black with soot
                slot.material = _charred(slot.material, 0.3)
            continue
        for slot in ob.material_slots:
            slot.material = _charred(slot.material)
    pieces = (["rubble"] * 4 + (["charred-beam"] * 2 if burned else []))
    for k, kind in enumerate(pieces):
        built = kit.make(kind, f"aftermath{k}", col, rnd.uniform(0.9, 1.3), None, None, rnd.randint(0, 9999))
        r = max(built.foot) / 2
        zlo, zhi = _z_range(built)
        for _ in range(30):
            if is_room:
                W, B, _H = L.size
                x, y = rnd.uniform(-W / 2 + r + 0.5, W / 2 - r - 0.5), rnd.uniform(-B + r + 0.5, -7.5 - r)
                if _blocks_wall(L, _against(L, x, y, r, r), zlo, zhi, False):
                    continue  # never into the fireplace or under a door
            else:
                x, y = rnd.uniform(-18, 18), rnd.uniform(-26, -9)
            if (not is_room and not _keep_clear(x, y, r)) or not spots.take(x, y, r, gap=0.4):
                continue
            rz = rnd.uniform(0, math.tau)
            built.root.location = (x, y, -0.015 if is_room else _ground_under(x, y, built.foot, rz, L) - 0.05)
            built.root.rotation_euler = (0, 0, rz)
            break
        else:
            for ob in built.parts + built.lights + [built.root]:
                bpy.data.objects.remove(ob, do_unlink=True)


# ----------------------------------------------------------------------------- one location

def build_location(spec, index, scary=False, layout=None):
    """Build one location of a scene plan at its own spot. Returns a Location. layout: (id, name, index) of the place
    whose layout this one repeats (the same place later: everything stands where it stood)."""
    L = Location(spec, index)
    L.scary = scary
    L.night = spec.get("time") == "night" or (spec.get("time") is None and scary)
    before = set(bpy.data.objects)
    col = collection(L.COLLECTION)
    seed = _seed(*(layout or (spec.get("id"), spec.get("name"), index)))
    base = spec.get("base") if spec.get("base") in ("room", "outdoor", "street") else "room"
    is_room = base == "room"
    grow = 0
    while True:
        rnd = random.Random(seed)
        spots = {"floor": K.Spots(), "wall": K.Spots(), "ceiling": K.Spots()}
        if is_room:
            _room(L, col, rnd, grow)
        else:
            _outdoor(L, col, rnd, street=base == "street", floor=spots["floor"])
        if L.street and not getattr(L, "town", False):  # the street lamps already stand on the pavements
            for sd in (-1, 1):
                for i in range(4):
                    spots["floor"].claim(sd * 10.5, -34 + i * 12, 0.8)
        # seats behind and beside the stage first (thrones, benches), then the rest
        taken = [id(o) for o in getattr(L, "consumed", [])]
        for o in getattr(L, "consumed", []):
            if not (o.get("hero") or o.get("zone") == "center-back"):
                L.notes.append(f"{o.get('id') or o.get('kind')}: part of the place itself in {L.id} (the town's own buildings, the land's own mountains)")
        objs = sorted([o for o in spec.get("objects") or [] if id(o) not in taken],  # a door next: near the middle of its wall
                      key=lambda o: (o.get("zone") not in ("center-back", "center"), o.get("kind") != "door", o.get("kind") in kit.BIG))
        missing = 0
        for i, o in enumerate(objs[:40]):
            want = max(1, min(int(o.get("count") or 1), 12)) if o.get("kind") in kit.MAKERS else 0
            missing += max(0, want - (_place(L, col, spots, o, i, rnd, is_room) or 0))
        if not (is_room and missing and grow < 3):
            break
        # more than the room the plan asked for can hold: the same room a step bigger (owner, 2026-12-03: a small
        # room left its sofa out), never a thing left out or put through a wall
        for ob in set(bpy.data.objects) - before:
            bpy.data.objects.remove(ob, do_unlink=True)
        grow += 1
        L = Location(spec, index)
        L.scary = scary
        L.night = spec.get("time") == "night" or (spec.get("time") is None and scary)
    if grow:
        L.notes.append(f"{L.id}: built {grow} size{'s' if grow > 1 else ''} bigger than asked, to hold everything in its plan")
    _dress(L, col, spots, spec, rnd, is_room)
    if is_room:
        _doorways(L, col)
    if any(t.startswith(tuple(o.get("id") or o.get("kind") for o in objs if o.get("zone") == "center-back")) for t in L.things):
        L.LURK = (-5.0, -5.0)  # a throne or an altar fills the middle behind the stage: a lurking creature waits beside it
    rows = sorted(getattr(L, "aisle_rows", ()), reverse=True)
    if len(rows) >= 2:  # a library: whoever lurks waits in the walkway between the first two rows, out of sight until they step out
        L.LURK = (0.0, (rows[0] + rows[1]) / 2)
    if getattr(L, "river", False) and not getattr(L, "land", False):  # stones along both banks, wherever a bridge or a boat isn't
        sm = kit.mat("stone", "#7E7A72")
        for sd in (-1, 1):
            for i in range(16):
                x, s = -66 + i * 8.6 + rnd.uniform(-2, 2), rnd.uniform(0.6, 1.2)
                y = -16.5 + sd * (4.5 + s * 1.5)  # on the bank, clear of the water
                if spots["floor"].take(x, y, s * 1.5, gap=0.3):
                    K.rock(f"riverbank{'n' if sd > 0 else 's'}{i}", col, sm, (x, y, 0), s, rnd.randint(0, 9999), on_ground=True)
    if spec.get("state") in ("burned", "ruined"):
        _aftermath(L, col, spec, rnd, is_room, set(bpy.data.objects) - before, spots["floor"])
    _light_it(L, col, is_room)
    _effects(L, col, spec, rnd, is_room)
    # where things stand on the floor, for walking paths (world coordinates once the place has moved)
    L.OBSTACLES = [(x + index * SPACING, y, r) for x, y, r in spots["floor"].taken if (x, y, r) not in getattr(L, "door_ways", [])]
    # move the whole place to its own spot
    root = bpy.data.objects.new(f"loc_{L.id}", None)
    col.objects.link(root)
    for ob in set(bpy.data.objects) - before:
        if ob is not root and ob.parent is None:
            ob.parent = root
    root.location = L.O
    L.root = root
    for s in L.SEATS:  # seat and bed spots in the world (the renderer seats each character for its own legs)
        s["x"] += L.O.x
        s["y"] += L.O.y
    for b in L.BEDS:
        b["x"] += L.O.x
        b["head_y"] += L.O.y
    for d in L.DOORS:
        for k in ("hall", "sill", "front", "hinge_at"):
            d[k] = d[k] + L.O
    return L


FOOT = {"bed": (4.4, 7.2), "sofa": (6.2, 2.8), "table": (5.2, 3.2), "desk": (5.2, 2.8), "wardrobe": (4.2, 2.4), "bookshelf": (4.4, 1.4),
        "counter": (7.4, 2.6), "shop-shelf": (5.8, 1.7), "throne": (5.4, 3.6), "armchair": (3.6, 3.0), "dresser": (4.2, 2.2),
        "cabinet": (3.8, 1.9), "chest": (2.8, 1.9), "piano": (5.4, 2.6), "bathtub": (6.0, 3.0)}  # the kit's footprints (w, d)


def make_foot(o):
    """Rough depth of an object kind before it's built (for sizing a room around a throne or an altar)."""
    d = {"throne": 3.6, "altar": 2.6, "desk": 2.8, "table": 3.2, "bed": 7.2, "counter": 2.6, "podium": 1.9, "statue": 2.5}
    return d.get(o.get("kind"), 2.0) * kit.clamp_size(o.get("kind"), o.get("size"))


kit.make_foot = make_foot


def build_all(story):
    """Every location of a story's scene plan, keyed by id. A location with "same_as" repeats that place's layout (the
    same set, built again with its own time, weather, effects and state: burned or ruined)."""
    scary = story.get("preset") == "scary"
    specs = story.get("locations") or []
    import arch
    if arch._photo("grass"):  # the photographed ground is installed: the kit's trees, rocks, bridges and boats are real
        import land
        import street_props
        land.register_kit()
        street_props.register_kit()  # and its everyday props: crates, barrels, carts, stalls, lamps, benches...
        import outdoor_props
        outdoor_props.register_kit()  # and the rest outdoors: fences, tents, fountains, cannons, cars, playgrounds...
    if arch._photo("floorboards"):  # the room photos are installed: rooms and their furniture are real (rooms.py, furniture.py)
        import fittings
        import furniture
        furniture.register_kit()
        fittings.register_kit()  # and the rest of what goes in rooms: kitchens, bathrooms, churches, schools, offices
    # a room someone walks into or out of has a door to do it through (owner, 2026-12-08: doors that open), when the
    # plan didn't hang one: in the back wall, where a tall vertical frame sees it behind the characters
    walkers = {}
    for b in story.get("beats") or []:
        for sh in b.get("shots") or []:
            for cid, act in (sh.get("actions") or {}).items():
                if act in ("walk-in", "run-in", "sneak-in", "walk-out", "run-away"):
                    walkers.setdefault(sh.get("location"), (sh.get("direction") or {}).get(cid))
    specs = [{**sp, "objects": [*(sp.get("objects") or []), {"kind": "door", "id": "door", "zone": "back-wall"}]}
             if sp.get("id") in walkers and (sp.get("base") or "room") == "room" and not sp.get("same_as")
             and not any(o.get("kind") == "door" for o in sp.get("objects") or []) else sp for sp in specs]
    by_id = {sp.get("id"): (i, sp) for i, sp in enumerate(specs)}
    # a place no shot goes to isn't built (the Blackwood test: two of three were never seen, minutes of building);
    # each keeps its own number, so the places that are built stand where they always did
    used = {sh.get("location") for b in story.get("beats") or [] for sh in b.get("shots") or []} & set(by_id)
    out = {}
    for i, spec in enumerate(specs):
        if used and spec.get("id") not in used:
            print(f"BUILD skipped {spec.get('id')}: no shot goes there", flush=True)
            continue
        layout = None
        base = by_id.get(spec.get("same_as"))
        if base and base[1] is not spec and not base[1].get("same_as"):
            bi, bs = base
            # the set itself (and every object, where it stood) comes from the earlier place; the rest is this one's own
            spec = {**{k: bs[k] for k in STATE_KEYS if k in bs}, **{k: v for k, v in spec.items() if k not in STATE_KEYS}}
            if spec.get("state") in ("burned", "ruined"):  # nothing still burns or glows the morning after
                spec["objects"] = [{**{k: v for k, v in o.items() if k != "burning"},
                                    **({"smoldering": True} if o.get("burning") or ("fire" in (bs.get("effects") or []) and o.get("kind") in BURNABLE[:3]) else {})}
                                   for o in bs.get("objects") or []]
                if spec.get("state") == "burned" and not spec.get("effects"):
                    spec["effects"] = ["ash", "smoke"]
            layout = (bs.get("id"), bs.get("name"), bi + 1)
        out[spec["id"]] = build_location(spec, i + 1, scary, layout)
    return out
