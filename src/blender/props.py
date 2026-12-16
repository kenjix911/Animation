"""Things characters hold and use (owner, 2026-11-30: "one black ledger, hidden inside his own uniform" should be
seen). A held thing is built once per character, rides on their right hand (or in front of the chest for things held
in both hands), shows only in the shots where they hold it, and takes part in what they do: thrown things fly off
in an arc, hidden things disappear into the coat. It belongs to the character's own collection, so the visual check
treats it as part of them (a hand around a handle is not a collision) while still checking it against the set."""

import math

import bpy
from mathutils import Matrix, Vector

import atmos
import kit

# kind: (description for the director, held in both hands?)
HELD = {
    "ledger": ("a thick black ledger", True),
    "book": ("a book", True),
    "letter": ("a folded letter", False),
    "papers": ("a stack of papers or documents", True),
    "map": ("an unrolled map", True),
    "scroll": ("a rolled scroll", False),
    "torch": ("a burning torch (gives light)", False),
    "lantern": ("a lantern (gives light)", False),
    "candle": ("a candle (gives light)", False),
    "briefcase": ("a briefcase", False),
    "bag": ("a sack or bag", False),
    "crate": ("a wooden crate carried in both arms", True),
    "sword": ("a sword", False),
    "spear": ("a spear", False),
    "shield": ("a shield", False),
    "flag": ("a flag on a pole", False),
    "key": ("a large key", False),
    "coin-bag": ("a small bag of coins", False),
    "cup": ("a cup or goblet", False),
    "bottle": ("a bottle", False),
    "pudding": ("a pudding, cake or pie on a plate", True),
    "bucket": ("a bucket of water, held by its handle", False),
    "bread": ("a baker's tray of fresh loaves", True),
    "shaker": ("a shaker of salt, pepper or spice", False),
}

# food eaten from the hands: lifted to the mouth by a second grip while eating (acting.py "eat")
EDIBLE = ("pudding", "bread")
# what covers someone (assets/kit.json "messes"), and what a burst thing splatters
MESSES = {"jam": "#B3122A", "mud": "#5C3A1E", "flour": "#F1EDE4", "slime": "#62C23A", "soot": "#2A2826"}
# a second colour among the drops (a pudding is jam and cream: red drops alone vanished on a red coat)
MIXED = {"jam": "#F6EEDF"}
SPLATTERS = {"pudding": "jam", "bread": "flour", "bucket": "slime"}


def _make(kind, name, col):
    """The thing itself, upright, centred on where the hand holds it (origin = grip)."""
    p = kit.Parts(name, col)
    m = kit.mat
    if kind == "ledger":  # held up in both hands, cover toward the camera
        p.box("cover", (0.7, 0.18, 0.95), (0, 0.2, 0.35), m("fabric", "#141416"), 0.03)
        p.box("pages", (0.64, 0.14, 0.89), (0.02, 0.17, 0.35), m("plastic", "#EDE6D2"), 0.01)
        p.box("band", (0.72, 0.19, 0.07), (0, 0.2, 0.6), m("gold", "#B08A30"), 0.01)
    elif kind == "book":
        p.box("cover", (0.95, 0.68, 0.16), (0, 0.3, 0.05), m("fabric", "#6A2A22"), 0.03)
        p.box("pages", (0.88, 0.62, 0.12), (0, 0.3, 0.07), m("plastic", "#EDE6D2"), 0.01)
    elif kind == "letter":
        p.box("sheet", (0.5, 0.03, 0.7), (0, 0, 0.2), m("plastic", "#F2EAD3"), 0.005)
        p.box("seal", (0.12, 0.04, 0.12), (0, 0.02, 0.1), m("plastic", "#9E1B2B"), 0.02)
    elif kind == "papers":
        for k in range(5):
            p.box(f"sheet{k}", (0.85, 0.62, 0.025), (k * 0.02 - 0.04, 0.3 + k * 0.015, 0.02 + k * 0.03), m("plastic", "#F2EAD3" if k % 2 else "#E6DCC0"), 0.005,
                  rot=(0, 0, (k - 2) * 0.05))
    elif kind == "map":
        p.box("sheet", (1.4, 0.9, 0.03), (0, 0.35, 0.05), m("plastic", "#D9C79A"), 0.005)
        for x in (-0.7, 0.7):
            p.cyl(f"roll{int(x * 10)}", 0.06, 0.95, (x, 0.35, 0.08), m("wood", "#8A6A48"), rot=(math.pi / 2, 0, 0), verts=10)
    elif kind == "scroll":
        p.cyl("roll", 0.1, 0.85, (0, 0, 0.1), m("plastic", "#E6D7B0"), verts=12)
        p.cyl("tie", 0.11, 0.08, (0, 0, 0.1), m("fabric", "#9E1B2B"), verts=12)
    elif kind == "torch":
        p.cyl("stick", 0.07, 1.6, (0, 0, 0.35), m("dark-wood", "#4E3221"), verts=10)
        p.cyl("wrap", 0.11, 0.35, (0, 0, 1.05), m("fabric", "#3A2A1A"), verts=10)
    elif kind == "lantern":
        # brass, and bright enough to light the face and the dark around it (a lantern held high is the shot's light)
        # posts round the glass, so the glass shows (the Blackwood test: a solid box round the glass hid it and its light,
        # and the lantern read as a dark block); a little bigger than life, so it reads in a tall frame
        k, brass = 1.35, m("gold", "#A8823A")
        p.box("cap", (0.52 * k, 0.52 * k, 0.1 * k), (0, 0, -0.17 * k), brass, 0.02)
        p.box("roof", (0.3 * k, 0.3 * k, 0.1 * k), (0, 0, -0.09 * k), brass, 0.02)
        p.box("base", (0.5 * k, 0.5 * k, 0.08 * k), (0, 0, -0.77 * k), brass, 0.02)
        for sx in (-1, 1):
            for sy in (-1, 1):
                p.box(f"post{'ab'[sx > 0]}{'ab'[sy > 0]}", (0.06 * k, 0.06 * k, 0.56 * k), (sx * 0.21 * k, sy * 0.21 * k, -0.47 * k), brass, 0.01)
        p.box("glass", (0.38 * k, 0.38 * k, 0.52 * k), (0, 0, -0.47 * k), kit.glow("#FFC46A", 8.0), 0.02)
        p.cyl("handle", 0.03, 0.3, (0, 0, -0.04), m("gold", "#8A6A2E"), verts=8)
        lamp = p.light((0, 0, -0.47 * k), 320, "#FFB060", size=0.25)
        lamp.data.use_shadow = False  # it lights the place round it through its own glass
    elif kind == "candle":
        p.cyl("dish", 0.2, 0.05, (0, 0, -0.02), m("metal", "#B08A30"), verts=16)
        p.cyl("wax", 0.07, 0.4, (0, 0, 0.2), m("plastic", "#F2EAD3"), verts=12)
        p.sph("flame", 0.06, (0, 0, 0.47), kit.glow("#FFC46A", 6.0), scale=(1, 1, 1.8))
        p.light((0, 0, 0.55), 25, "#FFB060", size=0.1)
    elif kind == "briefcase":
        p.box("case", (0.95, 0.28, 0.7), (0, 0, -0.5), m("fabric", "#3A2418"), 0.04)
        p.box("handle", (0.3, 0.06, 0.1), (0, 0, -0.1), m("metal", "#2A2A2E"), 0.02)
    elif kind in ("bag", "coin-bag"):
        r = 0.32 if kind == "bag" else 0.18
        p.sph("sack", r, (0, 0, -r * 1.3), m("fabric", "#9A7A4E" if kind == "bag" else "#6A4A2E"), scale=(1, 1, 1.2))
        p.cyl("neck", r * 0.35, r * 0.5, (0, 0, -r * 0.1), m("fabric", "#7A5A34"), verts=10)
    elif kind == "crate":
        p.box("box", (1.4, 1.0, 1.0), (0, 0.55, 0.1), m("wood", "#9A6B3F"), 0.05)
    elif kind == "sword":
        p.box("blade", (0.08, 0.02, 1.5), (0, 0, 0.95), m("metal", "#C8CDD4"), 0.01)
        p.box("guard", (0.36, 0.06, 0.06), (0, 0, 0.18), m("gold", "#B08A30"), 0.01)
        p.cyl("grip", 0.04, 0.3, (0, 0, 0.0), m("fabric", "#3A2418"), verts=8)
    elif kind == "spear":
        p.cyl("shaft", 0.05, 3.6, (0, 0, 0.9), m("wood", "#8A6A48"), verts=8)
        p.cone("tip", 0.1, 0.0, 0.4, (0, 0, 2.9), m("metal", "#C8CDD4"), verts=8)
    elif kind == "shield":
        p.cyl("face", 0.6, 0.08, (0.0, 0.12, 0.0), m("wood", "#7A3A22"), rot=(math.pi / 2, 0, 0), verts=24)
        p.cyl("boss", 0.15, 0.1, (0.0, 0.18, 0.0), m("metal", "#B0B4BA"), rot=(math.pi / 2, 0, 0), verts=12)
    elif kind == "flag":
        p.cyl("pole", 0.04, 3.2, (0, 0, 0.9), m("wood", "#8A6A48"), verts=8)
        p.box("cloth", (1.2, 0.02, 0.8), (0.62, 0, 2.05), m("fabric", "#9E1B2B"), 0.005)
    elif kind == "key":
        p.cyl("ring", 0.12, 0.04, (0, 0, 0.1), m("gold", "#B08A30"), rot=(math.pi / 2, 0, 0), verts=12)
        p.box("shaft", (0.04, 0.04, 0.5), (0, 0, -0.2), m("gold", "#B08A30"), 0.01)
    elif kind == "cup":
        p.cyl("bowl", 0.14, 0.25, (0, 0, 0.05), m("gold", "#B08A30"), verts=14)
    elif kind == "pudding":  # a big cartoon pudding on a plate, cream on top and a cherry. The hands hold its sides,
        # so it's as wide as a book where they close (a narrow pudding on a wide thin plate left both hands 0.43 off)
        p.cyl("plate", 0.5, 0.04, (0, 0.3, -0.2), m("plastic", "#F2EEE6"), verts=24)
        p.cyl("pudding", 0.47, 0.46, (0, 0.3, 0.05), m("plastic", "#C23A4E"), verts=24)
        p.cyl("cream", 0.48, 0.07, (0, 0.3, 0.3), m("plastic", "#F7F1E3"), verts=24)
        p.cyl("cherry", 0.08, 0.12, (0, 0.3, 0.39), m("plastic", "#B0101E"), verts=10)
    elif kind == "bucket":  # a wooden pail of water hanging from the hand by its handle (the facts plan: "He grabs
        # buckets of water" left his hands empty); a little bigger than life, like the lantern, so it reads in a tall frame
        wood, band = m("wood", "#8A5A2E"), m("metal", "#3A3A3C")
        p.box("bail", (0.62, 0.05, 0.05), (0, 0, 0), band, 0.01)
        for sx in (-1, 1):
            p.box(f"bail{sx}", (0.05, 0.05, 0.42), (sx * 0.31, 0, -0.19), band, 0.01)
        p.cone("pail", 0.27, 0.35, 0.62, (0, 0, -0.71), wood, verts=16)
        for j, z in enumerate((-0.5, -0.9)):
            p.cyl(f"band{j}", 0.35 - (0.5 + z) * -0.13 + 0.015, 0.05, (0, 0, z), band, verts=16)
        p.cyl("water", 0.31, 0.02, (0, 0, -0.44), m("glass", "#3C82C8"), verts=16)
    elif kind == "bread":  # a baker's wooden tray of golden loaves (the facts plan's baker "baked bread" with empty hands);
        # as wide as the pudding where the hands close on it
        p.box("tray", (1.0, 0.66, 0.07), (0, 0.3, -0.14), m("wood", "#8A5A2E"), 0.02)
        for j, x in enumerate((-0.3, 0.0, 0.3)):
            p.sph(f"loaf{j}", 0.15, (x, 0.3, -0.03), m("plastic", "#C8873A"), scale=(1.0, 1.9, 0.8))
            p.box(f"cut{j}", (0.05, 0.36, 0.02), (x, 0.3, 0.07), m("plastic", "#E8C27A"), 0.005)
    elif kind == "bottle":
        p.cyl("body", 0.1, 0.4, (0, 0, -0.05), m("glass", "#3E6A3A"), verts=12)
        p.cyl("neck", 0.04, 0.18, (0, 0, 0.23), m("glass", "#3E6A3A"), verts=10)
    elif kind == "shaker":  # a chunky spice shaker (the funny video's "added a lot of nutmeg!" had nothing to see):
        # a white pot with a brown band, a silver cap with dark holes; bigger than life, like the bucket, and standing
        # well out of the fist both ways (life-size, 0.26 across and 0.34 tall, it hid inside Pip's hand: 2026-12-09)
        p.cyl("body", 0.2, 0.8, (0, 0, 0.1), m("plastic", "#F2EDE3"), verts=18)
        p.cyl("band", 0.205, 0.2, (0, 0, -0.05), m("plastic", "#8A4B22"), verts=18)
        p.cyl("cap", 0.21, 0.12, (0, 0, 0.56), m("metal", "#C9CCD1"), verts=18)
        for j, (x, y) in enumerate(((0.0, 0.0), (0.09, 0.0), (-0.09, 0.0), (0.0, 0.09), (0.0, -0.09))):
            p.cyl(f"hole{j}", 0.03, 0.012, (x, y, SHAKER_TOP), m("plastic", "#2A2422"), verts=8)
    else:
        p.box("thing", (0.4, 0.3, 0.4), (0, 0, 0), m("plastic"), 0.03)
    built = p.done((1.0, 1.0))
    if kind == "torch":  # a real little fire on top (its light is the torch's own, so it goes out when hidden)
        for ob in atmos.fire(f"{name}_fire", col, (0, 0, 1.3), 0.25, 0.25, 0.35, seed=len(name), frames=3600, smoke=False, light=False):
            ob.parent = built.root
        built.lights.append(_lamp(f"{name}_glow", col, built.root, (0, 0, 1.5), 140, "#FF9A40"))
    return built


def _lamp(name, col, parent, at, energy, color):
    ld = bpy.data.lights.new(name, "POINT")
    ld.energy, ld.color, ld.shadow_soft_size = energy, kit.rgb(color)[:3], 0.2
    ob = bpy.data.objects.new(name, ld)
    col.objects.link(ob)
    ob.location = at
    ob.parent = parent
    return ob


def _bone_world(arm, bone):
    pb = arm.pose.bones[bone]
    return arm.matrix_world @ pb.head, arm.matrix_world @ pb.tail


# how the arms hold things (acting.py adds these to the pose while someone holds something)
ONE_HAND = {"Upperarm.R": (14.0, 0.0, -4.0), "Lowerarm.R": (74.0, 0.0, 0.0)}
TWO_HANDS = {"Upperarm.L": (34.0, 0.0, -8.0), "Upperarm.R": (34.0, 0.0, 8.0), "Lowerarm.L": (62.0, 0.0, 0.0), "Lowerarm.R": (62.0, 0.0, 0.0)}
# eating from the hands: the same grip, raised to just under the chin (the head bites down into it)
MOUTH = {"Upperarm.L": (62.0, 0.0, -8.0), "Upperarm.R": (62.0, 0.0, 8.0), "Lowerarm.L": (74.0, 0.0, 0.0), "Lowerarm.R": (74.0, 0.0, 0.0)}


UPRIGHT = ("lantern", "candle")


def two_handed(kind):
    return HELD.get(kind, ("", False))[1]


def hold_pose(kind, av=None):
    """The arms' pose while holding this: fitted to this character and this thing when it was attached (both hands on
    it), else the general one."""
    fitted = getattr(av, "hold_poses", {}).get(kind) if av is not None else None
    return fitted or (TWO_HANDS if two_handed(kind) else ONE_HAND)


def _arm_mesh(arm, side):
    """The arm mesh that the {side} hand bone moves. Picked by its Hand.{side} vertex group first, because one body (the
    girl) names its arm objects the other way round from their groups: its object called "Right Arm" holds Hand.L and
    its "Left Arm" holds Hand.R. Falls back to the object name for a body whose arms carry no hand groups."""
    want = "Left Arm" if side == "L" else "Right Arm"
    arms = [o for o in arm.children if o.type == "MESH" and o.name.endswith("Arm")]
    grouped = [o for o in arms if o.vertex_groups.get(f"Hand.{side}") is not None]
    if grouped:
        return next((o for o in grouped if o.name.endswith(want)), grouped[0])
    return next((o for o in arms if o.name.endswith(want)), None)


def _hand(arm, side):
    """A character's hand as it is now, in the character's own frame (so one turned to the side measures the same as
    one facing front): (every vertex of the arm mesh, the hand's vertex ids, the arm's faces that touch the hand)."""
    mesh = _arm_mesh(arm, side)
    g = mesh.vertex_groups.get(f"Hand.{side}") if mesh else None
    if g is None:
        return None
    ids = mesh.get("_hand_ids_" + side)
    if ids is None:
        ids = [v.index for v in mesh.data.vertices if any(gg.group == g.index and gg.weight > 0.5 for gg in v.groups)]
        if not ids:  # one block for the whole arm (the blocky body): the hand is its last 0.55 (about 20 cm)
            bone = arm.data.bones.get(f"Hand.{side}")
            if bone is not None:
                to_arm = arm.matrix_world.inverted() @ mesh.matrix_world
                d = (bone.tail_local - bone.head_local).normalized()
                along = {v.index: ((to_arm @ v.co) - bone.head_local).dot(d) for v in mesh.data.vertices}
                end = max(along.values())
                ids = [i for i, a in along.items() if a >= end - 0.55]
        mesh["_hand_ids_" + side] = ids
    if not ids:
        return None
    ev = mesh.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    to_own = arm.matrix_world.inverted() @ mesh.matrix_world
    verts = [to_own @ v.co for v in me.vertices]
    idset = set(ids)
    polys = [list(p.vertices) for p in me.polygons if idset.intersection(p.vertices)]
    ev.to_mesh_clear()
    return verts, list(ids), polys


def hand_box(arm, side):
    """The box of a character's hand (L or R) in the character's own frame."""
    h = _hand(arm, side)
    if h is None:
        return None
    pts = [h[0][i] for i in h[1]]
    return (Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))),
            Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts))))


def _thing_surface(root, arm):
    to_own = arm.matrix_world.inverted()
    verts, polys = [], []
    for o in root.children_recursive:
        if o.type != "MESH":
            continue
        base = len(verts)
        mw = to_own @ o.matrix_world
        verts += [mw @ v.co for v in o.data.vertices]
        polys += [[base + i for i in p.vertices] for p in o.data.polygons]
    return verts, polys


def contact(arm, side, root):
    """How a hand meets what it holds, measured on the real surfaces (owner, 2026-12-03: "the hands still have a
    pretty big gap. I want the hands to make physical contact with the object … not clipping too bad but touching
    at least"): (gap, depth). gap: the distance between the hand's surface and the thing's (0 when they meet);
    depth: how far the hand presses into the thing (its box, in the holder's frame). None if the hand isn't found."""
    from mathutils.bvhtree import BVHTree
    h = _hand(arm, side)
    tv, tp = _thing_surface(root, arm)
    if h is None or not tp:
        return None
    verts, ids, polys = h
    hand_bvh = BVHTree.FromPolygons(verts, polys) if polys else None
    thing_bvh = BVHTree.FromPolygons(tv, tp)
    if hand_bvh is not None and hand_bvh.overlap(thing_bvh):
        gap = 0.0
    else:
        gap = min([d for d in (thing_bvh.find_nearest(verts[i])[3] for i in ids) if d is not None] +
                  [d for d in (hand_bvh.find_nearest(v)[3] for v in tv) if d is not None] if hand_bvh else [9e9])
    lo, hi = thing_box(root, arm)
    depth = 0.0
    for i in ids:
        p = verts[i]
        if lo.x < p.x < hi.x and lo.y < p.y < hi.y and lo.z < p.z < hi.z:
            depth = max(depth, min(p.x - lo.x, hi.x - p.x, p.y - lo.y, hi.y - p.y, p.z - lo.z, hi.z - p.z))
    return gap, depth


def box_gap(a, b):
    """How far apart two world boxes are (0 when they touch or overlap)."""
    return max(0.0, a[0].x - b[1].x, b[0].x - a[1].x, a[0].y - b[1].y, b[0].y - a[1].y, a[0].z - b[1].z, b[0].z - a[1].z)


def thing_box(root, arm=None):
    """A held thing's box, in its holder's own frame (arm: the holder; by default the armature it rides on)."""
    arm = arm or root.parent
    to_own = arm.matrix_world.inverted() if arm is not None else Matrix.Identity(4)
    pts = [to_own @ o.matrix_world @ Vector(c) for o in root.children_recursive if o.type == "MESH" for c in o.bound_box]
    return (Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))),
            Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))) if pts else None


def _fit_two_hands(av, kind, root, base=None):
    """Both hands on the thing (owner, 2026-12-03: "the hands never touch the object … it looks like it's magically
    floating"; then: "I want the hands to make physical contact … not clipping too bad but touching at least").
    The way a person holds something: the hands come forward and together, and the thing sits between them. Bodies
    differ (jointed arms bend at the elbow; the blocky body's arms are rigid blocks turning only at the shoulder, and
    their axes point different ways), so the shoulders search: from the usual hold, a few degrees at a time on each
    axis (the left arm mirroring the right), finer near the end; for each pose the thing is centred between the two
    hands, and the pose kept is the one where both hands touch its sides (real surfaces), pressing in 2 cm at most."""
    arm = av.arm
    bpy.context.view_layer.update()  # the thing was just put in place: measure it where it is now
    home = root.matrix_world.copy()

    def centre_between_hands():
        hands = [hand_box(arm, sd) for sd in ("L", "R")]
        item = thing_box(root, arm)
        if None in hands or item is None:
            return False
        mid = ((hands[0][0] + hands[0][1]) / 2 + (hands[1][0] + hands[1][1]) / 2) / 2
        at = (item[0] + item[1]) / 2
        shift = arm.matrix_world.to_3x3() @ (mid - at)  # holder's frame -> world
        root.matrix_world = Matrix.Translation(shift) @ root.matrix_world
        bpy.context.view_layer.update()
        return True

    base = base or TWO_HANDS

    def cost(rx, ry, rz):
        pose = dict(base)
        bx, by, bz = base["Upperarm.R"]
        pose["Upperarm.R"] = (bx + rx, by + ry, bz + rz)
        lx, ly, lz = base["Upperarm.L"]
        pose["Upperarm.L"] = (lx + rx, ly - ry, lz - rz)
        for bn, r in pose.items():
            arm.pose.bones[bn].rotation_euler = tuple(math.radians(v) for v in r)
        root.matrix_world = home
        bpy.context.view_layer.update()
        if not centre_between_hands():
            return None, pose
        cs = [contact(arm, sd, root) for sd in ("L", "R")]
        if None in cs:
            return None, pose
        return sum(g + 4.0 * max(0.0, d - 0.06) for g, d in cs), pose
    cur = (0.0, 0.0, 0.0)
    best, pose = cost(*cur)
    if best is None:
        root.matrix_world = home
        return None
    for step in (8.0, 4.0, 2.0, 1.0):
        for _ in range(30):
            if best <= 0.004:
                break
            tries = []
            for axis in range(3):
                for sgn in (-1.0, 1.0):
                    cand = list(cur)
                    cand[axis] += sgn * step
                    if abs(cand[axis]) > 80:
                        continue
                    c, p_ = cost(*cand)
                    if c is not None:
                        tries.append((c, tuple(cand), p_))
            if not tries:
                break
            c, cand, p_ = min(tries, key=lambda t: t[0])
            if c >= best - 1e-5:
                break  # nothing better at this step size: try smaller steps
            best, cur, pose = c, cand, p_
    cost(*cur)  # leave the arms and the thing where the best grip has them
    if best > 0.02:
        root.matrix_world = home
        return None
    return pose


SHAKER_TOP = 0.625  # the shaker's holes, above the grip


def sprinkle(root, name):
    """What a shaker pours: spice falling from its holes, straight down however the shaker turns (it follows the
    holes' place, never their turn). Hidden here; render.py shows it while the shaker pours (the funny video's nutmeg:
    the shaker tipped over and nothing came out)."""
    col = root.users_collection[0]
    holes = bpy.data.objects.new(f"{name}_holes", None)
    col.objects.link(holes)
    holes.parent = root
    holes.location = (0.0, 0.0, SHAKER_TOP + 0.04)
    fall = 1.7
    ob = atmos.stream(name, col, at=(0.0, 0.0, -fall), area=(0.05, 0.05), height=fall, count=70, speed=2.4,
                      size=(0.04, 0.03), colors=[(0.0, "#8A5530"), (1.0, "#6A3C1E")], falling=True, wobble=0.03,
                      seed=11)
    c = ob.constraints.new("COPY_LOCATION")
    c.target = holes
    c.use_offset = True  # (a falling stream starts at its height above the object: the top of the fall at the holes)
    ob.scale = (0.0001, 0.0001, 0.0001)
    return ob


def attach(av, kind, name):
    """Build a held thing for this avatar and fix it where the hand holds it, in the holding pose (so a torch stands
    up out of the fist instead of running through a hanging arm). Returns its root."""
    arm = av.arm
    col = arm.users_collection[0]  # the character's own collection: the check sees it as part of them
    built = _make(kind, name, col)
    root = built.root
    two = HELD.get(kind, ("", False))[1]
    keep = {b: tuple(arm.pose.bones[b].rotation_euler) for b in hold_pose(kind)}
    for b, r in hold_pose(kind).items():
        arm.pose.bones[b].rotation_mode = "XYZ"
        arm.pose.bones[b].rotation_euler = tuple(math.radians(v) for v in r)
    bpy.context.view_layer.update()
    if two:
        bone = "Uppertorso" if "Uppertorso" in arm.pose.bones else "Hips"
        grip = (_bone_world(arm, "Hand.L")[1] + _bone_world(arm, "Hand.R")[1]) / 2
    else:
        bone = "Hand.R"
        head, tail = _bone_world(arm, bone)
        grip = tail.lerp(head, 0.35)
    pb = arm.pose.bones[bone]
    tail_m = arm.matrix_world @ pb.matrix @ Matrix.Translation((0, pb.length, 0))
    root.parent = arm
    root.parent_type = "BONE"
    root.parent_bone = bone
    root.matrix_parent_inverse = tail_m.inverted()
    root.matrix_basis = Matrix.Translation(grip)
    if two:  # both hands on it, for this character's size and this thing's width
        fitted = _fit_two_hands(av, kind, root)
        if fitted:
            if not hasattr(av, "hold_poses"):
                av.hold_poses = {}
            av.hold_poses[kind] = fitted
            keep.update({b: keep.get(b, tuple(arm.pose.bones[b].rotation_euler)) for b in fitted})
        root["grip"] = list(root.matrix_basis.translation)
        if kind in EDIBLE and fitted:  # eaten from the hands: a second grip with it up under the chin ("eat")
            normal = root.matrix_basis.copy()
            up = _fit_two_hands(av, kind, root, base=MOUTH)
            if up:
                av.hold_poses[kind + "@mouth"] = up
                root["mouth"] = list(root.matrix_basis.translation)
            root.matrix_basis = normal
    for b, r in keep.items():
        arm.pose.bones[b].rotation_euler = r
    if kind in UPRIGHT:  # a lantern hangs from its handle and a candle stands, however high the arm goes (raise)
        c = root.constraints.new("LIMIT_ROTATION")
        c.owner_space = "WORLD"
        c.use_limit_x = c.use_limit_y = True
        c.min_x = c.max_x = c.min_y = c.max_y = 0.0
    bpy.context.view_layer.update()
    return root


def key_shown(root, frame, on):
    root.scale = (1, 1, 1) if on else (0.0001, 0.0001, 0.0001)
    root.keyframe_insert("scale", frame=frame)


def thrown_copy(kind, name, col):
    """A free copy for the moment it leaves the hand."""
    return _make(kind, name, col).root


# ----------------------------------------------------------------------------- mess (owner's funny video, 2026-12-09:
# "The pudding exploded across the grand hall ... Dignitaries were covered in red!" showed a clean hall and clean people)

_MESS_MESH = {}


def _mess_mesh(mess, k=0):
    """One drop shape per mess, shared by every drop of it (cheap); every third drop of a mixed mess the other colour."""
    import bmesh
    alt = mess in MIXED and k % 3 == 2
    key = (mess, alt)
    if key not in _MESS_MESH:
        me = bpy.data.meshes.new(f"mess-{mess}{'-2' if alt else ''}")
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=1.0)
        bm.to_mesh(me)
        bm.free()
        for p_ in me.polygons:
            p_.use_smooth = True
        me.materials.append(kit.mat("plastic", MIXED[mess] if alt else MESSES.get(mess, MESSES["jam"])))
        _MESS_MESH[key] = me
    return _MESS_MESH[key]


def _const(ob):
    """Its keys switch, never blend (shown or not, in place or not)."""
    act = ob.animation_data.action if ob.animation_data else None
    if act is None:
        return
    try:
        fcs = list(act.fcurves)
    except AttributeError:  # Blender 4.4+ layered actions
        fcs = [fc for layer in act.layers for st in layer.strips for bag in st.channelbags for fc in bag.fcurves]
    for fc in fcs:
        for kp in fc.keyframe_points:
            kp.interpolation = "CONSTANT"


def key_mess(drops, frame, on):
    """Show or hide drops from this frame on (each keeps its own flattened shape when shown)."""
    for ob in drops:
        ob.scale = tuple(ob["on_scale"]) if on else (0.0001, 0.0001, 0.0001)
        ob.keyframe_insert("scale", frame=frame)
        _const(ob)


def splatter(arm, name, mess, seed=0, n=11):
    """Drops of mess stuck on a body: flattened blobs on its front and its head and shoulders, each riding on the bone
    under it, so they go wherever the body goes. Built hidden (key_mess shows them). Works for a character or an extra."""
    import random
    from mathutils.bvhtree import BVHTree
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    to_own = arm.matrix_world.inverted()
    verts, polys = [], []
    for o in arm.children_recursive:
        if o.type != "MESH" or o.name.startswith("mess_") or max(o.scale) < 0.01:
            continue
        mw = to_own @ o.matrix_world
        if o.hide_render or mw.translation.length > 12.0:  # not part of the body: a hidden or far-off child (the
            continue  # crowd's extras had one at the world's origin, thousands of metres off: every ray missed)
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        base = len(verts)
        verts += [mw @ v.co for v in me.vertices]
        polys += [[base + i for i in p_.vertices] for p_ in me.polygons]
        ev.to_mesh_clear()
    if not polys:
        return []
    bvh = BVHTree.FromPolygons(verts, polys)
    lo = Vector((min(v.x for v in verts), min(v.y for v in verts), min(v.z for v in verts)))
    hi = Vector((max(v.x for v in verts), max(v.y for v in verts), max(v.z for v in verts)))
    rnd = random.Random(seed)
    col = arm.users_collection[0]
    size = max(arm.scale) if max(arm.scale) > 0 else 1.0
    bones = [(pb.name, pb.head.copy(), pb.tail.copy()) for pb in arm.pose.bones]

    def nearest_bone(p):
        def d(seg):
            _n, a, b = seg
            ab = b - a
            u = max(0.0, min(1.0, (p - a).dot(ab) / max(1e-9, ab.length_squared)))
            return (a + ab * u - p).length
        return min(bones, key=d)[0]
    out, misses, turned = [], 0, 0
    for k in range(n * 4):
        if len(out) >= n:
            break
        top = k % 4 == 3  # one in four lands on the head and shoulders from above
        mid = (lo + hi) / 2
        x = mid.x + rnd.uniform(-0.42, 0.42) * (hi.x - lo.x)
        if top:
            hit = bvh.ray_cast(Vector((x, mid.y + rnd.uniform(-0.35, 0.35) * (hi.y - lo.y), hi.z + 1.0)), Vector((0, 0, -1)))
        else:  # the front (+y is where a character faces), from the knees up
            hit = bvh.ray_cast(Vector((x, hi.y + 1.0, lo.z + rnd.uniform(0.3, 0.97) * (hi.z - lo.z))), Vector((0, -1, 0)))
        if hit[0] is None:
            misses += 1
            continue
        at, nrm = hit[0], hit[1].normalized()
        if nrm.dot(Vector((0, 1, 0)) if not top else Vector((0, 0, 1))) < 0.2:
            turned += 1
            continue
        bone = nearest_bone(at)
        if bone == "Head" and not top:  # never over the face (the close-up must still read)
            turned += 1
            continue
        r = rnd.uniform(0.09, 0.17)  # in the body's own units: the drop grows with the body
        ob = bpy.data.objects.new(f"mess_{name}_{len(out)}", _mess_mesh(mess, len(out)))
        col.objects.link(ob)
        ob.parent = arm
        ob.parent_type = "BONE"
        ob.parent_bone = bone
        bpy.context.view_layer.update()
        rot = nrm.to_track_quat("Z", "Y").to_matrix().to_4x4()
        world = arm.matrix_world @ (Matrix.Translation(at + nrm * 0.02) @ rot @ Matrix.Diagonal((r * 1.2, r, r * 0.38, 1.0)))
        ob.matrix_world = world
        ob["on_scale"] = list(ob.scale)
        out.append(ob)
    key_mess(out, 1, False)
    print(f"MESS {name}: {len(out)} drops of {mess} (body {size:.2f}; {len(polys)} faces, {misses} rays missed, {turned} hit a side; box {tuple(round(v, 2) for v in lo)} to {tuple(round(v, 2) for v in hi)})", flush=True)
    return out


def burst(name, col, mess, at, floor_z, box, frame, fps, seed=0, n=34):
    """Something bursts: drops of it fly out from `at` in arcs, fast, and splat flat where they land (the floor, inside
    `box` = (x0, x1, y0, y1), the place's walls), staying there. Never toward the camera's face: they fly out to the
    sides, up and away (-y). Built hidden; they appear at `frame`. Returns them."""
    import random
    rnd = random.Random(seed)
    out = []
    g = 9.8
    for k in range(n):
        ang = rnd.uniform(-math.pi, math.pi)
        dirv = Vector((math.cos(ang), min(0.35, math.sin(ang)), 0.0))
        sp = rnd.uniform(2.5, 8.5)
        vz = rnd.uniform(2.0, 6.5)
        h = at.z - floor_z
        tl = (vz + math.sqrt(vz * vz + 2 * g * max(0.0, h))) / g  # until it meets the floor
        land = at + dirv * sp * tl
        lx, ly = min(max(land.x, box[0]), box[1]), min(max(land.y, box[2]), box[3])
        if (lx, ly) != (land.x, land.y):  # the wall stops it: it lands at the foot of the wall instead
            d = Vector((lx - at.x, ly - at.y, 0.0))
            sp = d.length / tl
            dirv = d.normalized() if d.length > 1e-6 else dirv
        r = rnd.uniform(0.1, 0.24)
        ob = bpy.data.objects.new(f"mess_{name}_{k}", _mess_mesh(mess, k))
        col.objects.link(ob)
        frames = max(2, int(round(tl * fps)))
        for j in range(frames + 1):
            u = j / fps if j < frames else tl
            ob.location = at + dirv * sp * u + Vector((0, 0, vz * u - 0.5 * g * u * u))
            ob.location.z = max(ob.location.z, floor_z + 0.03)
            ob.scale = (r, r, r) if j < frames else (r * 2.6, r * 2.2, r * 0.22)  # a ball in the air, a splat on the floor
            ob.rotation_euler = (0.0, 0.0, ang)
            ob.keyframe_insert("location", frame=frame + j)
            ob.keyframe_insert("scale", frame=frame + j)
            ob.keyframe_insert("rotation_euler", frame=frame + j)
        ob.scale = (0.0001,) * 3
        ob.keyframe_insert("scale", frame=frame - 1)
        ob.keyframe_insert("scale", frame=1)
        _const(ob)
        out.append(ob)
    return out
