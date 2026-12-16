"""Crowds of extras (owner, 2026-11-30: "If the scene is in a city then there must be bystanders walking around and
other things going on just like real life... It's never going to be just 3 people unless you're in a room").

A location's plan lists groups of extras: who they are (civilians, soldiers, servants), how many, how they're dressed,
what they're doing and where. Each group is a few dressed variants (avatar.py) copied many times; copies share the
meshes, so a crowd costs little. Walkers move along clear lanes behind and beside the stage: outdoors they pass
through and come round again, indoors they walk back and forth. Their walk is a few per-bone formulas driven by the
frame number (no thousands of keyframes). Standing extras hold a settled pose from acting.py (watching, guarding,
kneeling, cowering, carrying, working). Extras never stand on the stage, in front of the camera or inside objects.
"""

import math
import random

import bpy
from mathutils import Vector

import acting
import avatar
import costume


def _fps():
    """The video's frame rate (render.py sets the scene's from timeline.json before the crowds are built)."""
    return bpy.context.scene.render.fps or 24


# what a tall (9:16) wide shot sees: half its width per metre away (render.py: 52° tall, so tan 26° x 9/16), and how
# far its camera stands in front of the stage at least (render.py shot_camera: 8.5 m)
SEEN, WIDE_D = math.tan(math.radians(26)) * 9 / 16, 8.5
SKINS =["#F1C27D", "#E8C29A", "#D9A27A", "#C98E62", "#8D5A3B", "#5C3A24", "#FFDBAC"]
MOVING = {"walk": (3.4, False), "flee": (7.2, True), "march": (3.0, False)}  # activity: (speed, running)
STILL = {"stand": "", "watch": "look-around", "guard": "stand-guard", "work": "search", "kneel": "kneel", "cower": "cower",
         "carry": "carry", "talk": "argue", "pray": "pray", "cheer": "", "point": "point"}
ACTIVITIES = list(MOVING) + list(STILL)


def _look(group, v, rnd):
    """A variant's look: the group's clothes and colours, varied a little per variant."""
    look = dict(group.get("look") or {})
    palette = [c for c in (look.get("colors") or []) if isinstance(c, str) and c.startswith("#")] or ["#5A6048", "#4A4E58", "#7A5A3A", "#8A8A8E", "#3A3A44"]
    outfit = [dict(o) for o in (look.get("outfit") or [{"item": "shirt"}])]
    for o in outfit:
        o["color"] = o.get("color") if v == 0 and o.get("color") else palette[(v + outfit.index(o)) % len(palette)]
    body = look.get("body") or ("woman" if v % 2 else "man")
    out = {"body": body, "skin": SKINS[(v * 3 + rnd.randint(0, 6)) % len(SKINS)], "outfit": outfit,
           "bottom": palette[(v + 1) % len(palette)], "face_style": look.get("face_style") or ("woman" if body in ("woman", "girl") else "man")}
    if look.get("headwear"):
        out["headwear"] = look["headwear"]
    hair_styles = ["short", "swoop", "curly", "bun", "ponytail", "long"] if body in ("woman", "girl") else ["short", "swoop", "curly", "bald-ring", "spiky"]
    out["hair"] = {"style": hair_styles[(v + rnd.randint(0, 5)) % len(hair_styles)], "color": rnd.choice(["#2A1A10", "#4A3020", "#6A4426", "#A07850", "#1A1210", "#8A8A8A"])}
    return out


def _clone(av, name, col):
    """A copy of a dressed avatar that shares its meshes and materials (cheap). Returns the new armature."""
    src_col = av.arm.users_collection[0]
    mapping = {}
    for ob in src_col.objects:
        new = ob.copy()
        new.name = f"{name}_{ob.name}"
        new.animation_data_clear()
        col.objects.link(new)
        mapping[ob] = new
    for ob, new in mapping.items():
        if ob.parent in mapping:
            # (Blender 5 resets the parent inverse when the parent changes: every copied extra's head, hat and shoes
            # floated off its body, the facts video's fleeing crowd headless with their heads in the air)
            inv = ob.matrix_parent_inverse.copy()
            new.parent = mapping[ob.parent]
            new.matrix_parent_inverse = inv
        for m in new.modifiers:
            if m.type == "ARMATURE" and m.object in mapping:
                m.object = mapping[m.object]
    arm = mapping[av.arm]
    for pb in arm.pose.bones:
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = (0, 0, 0)
    return arm


def _discard(arm):
    """Remove an extra completely (its armature and everything on it)."""
    for ob in list(arm.children_recursive) + [arm]:
        bpy.data.objects.remove(ob, do_unlink=True)


def _set_pose(arm, pose):
    for b, (x, y, z) in pose.items():
        pb = arm.pose.bones.get(b)
        if not pb:
            continue
        if b == "Uppertorso":
            x = -x  # acting.py uses forward-positive torso lean
        pb.rotation_euler = (math.radians(x), math.radians(y), math.radians(z))


def _walk_drivers(arm, speed, run, scale, offset):
    """Legs and arms swing with the frame number; the stride matches the speed, so feet don't slide."""
    stride = (2.0 if run else 1.3) * scale
    k = speed / (stride * _fps()) * math.pi
    leg, knee, sw = (math.radians(50), math.radians(75), math.radians(55)) if run else (math.radians(30), math.radians(38), math.radians(26))
    ph = f"(frame*{k:.5f}+{offset:.3f})"
    exprs = {
        ("Upperleg.L", 0): f"{leg:.4f}*sin{ph}", ("Upperleg.R", 0): f"-{leg:.4f}*sin{ph}",
        ("Lowerleg.L", 0): f"-{knee:.4f}*max(0,cos{ph})", ("Lowerleg.R", 0): f"-{knee:.4f}*max(0,-cos{ph})",
        ("Upperarm.L", 0): f"-{sw:.4f}*sin{ph}", ("Upperarm.R", 0): f"{sw:.4f}*sin{ph}",
    }
    for (bone, idx), expr in exprs.items():
        pb = arm.pose.bones.get(bone)
        if not pb:
            continue
        fc = pb.driver_add("rotation_euler", idx)
        fc.driver.type = "SCRIPTED"
        fc.driver.expression = expr
    for b, x in (("Lowerarm.L", 70 if run else 18), ("Lowerarm.R", 70 if run else 18)):
        if arm.pose.bones.get(b):
            arm.pose.bones[b].rotation_euler[0] = math.radians(x)
    if arm.pose.bones.get("Uppertorso"):
        arm.pose.bones["Uppertorso"].rotation_euler[0] = -math.radians(12 if run else 4)


def _clear(x0, x1, y, obstacles, margin):
    for ox, oy, r in obstacles:
        # distance from the obstacle to the lane segment
        cx = min(max(ox, min(x0, x1)), max(x0, x1))
        if math.hypot(ox - cx, oy - y) < r + margin:
            return False
    return True


def rigs(story):
    """{rig name: how many} the crowds below may dress at most (avatar.preload): every group's variants, as populate
    makes them (a crowd held back by the budget dresses fewer)."""
    from collections import Counter
    out = Counter()
    rnd = random.Random(0)  # (a variant's body, and so its rig, never depends on the draw)
    for spec in story.get("locations") or []:
        for g in [g for g in (spec.get("extras") or []) if isinstance(g, dict)][:4]:
            try:
                count = max(1, int(g.get("count") or 6))
            except (TypeError, ValueError):
                continue
            for v in range(min(3, count)):
                out[costume.spec_for(_look(g, v, rnd))["rig"]] += 1
    return out


def populate(story, locs, total, report=print):
    """Build every location's extras. locs: {id: builder.Location}. Returns {location id: [armatures]}."""
    made = 0
    out = {}
    for spec in story.get("locations") or []:
        L = locs.get(spec.get("id"))
        groups = [g for g in (spec.get("extras") or []) if isinstance(g, dict)][:4]
        if not L or not groups:
            continue
        rnd = random.Random(f"{story.get('id')}|{L.id}|crowd")
        col = bpy.data.collections.new(f"crowd_{L.id}")
        bpy.context.scene.collection.children.link(col)
        O = L.O
        room = bool(getattr(L, "size", (0, 0, 0))[0])
        town = getattr(L, "town", False)
        W = (L.size[0] / 2 - 1.6) if room else 30.0
        back = (L.ROOM["y_back"] + 1.8) if room else -34.0
        ground = getattr(L, "ground_at", None) or (lambda x, y: 0.0)
        if not room and getattr(L, "water", None):  # never in the river: lanes and spots stay on the near bank
            back = max(back, L.water[1] + 2.0)
        if town:
            # a town street: people stand on the high street's sidewalks and road, and walk along the cross street at
            # the T-junction behind the characters (on its road or the far sidewalk), in and out beyond the frame
            W, F = L.ROOM["x"] - 1.0, getattr(L, "front_max", L.facade_y)  # past the steps and awnings across it
            lanes = [(-27.0, -10.0), (F + 1.6, F + 4.6)]
        obstacles = [(x - O.x, y - O.y, r) for x, y, r in getattr(L, "OBSTACLES", [])]
        budget = 14 if room else 26
        used_lanes, used_spots = [], []
        for gi, g in enumerate(groups):
            count = max(1, min(int(g.get("count") or 6), budget - made if budget - made > 0 else 0))
            if count <= 0:
                break
            activity = g.get("activity") if g.get("activity") in ACTIVITIES else "stand"
            zone = g.get("zone") or ("background" if activity in MOVING else "sides")
            variants = []
            # five looks outdoors, four in a room (the London fire review, 2026-12-10: three looks copied over and
            # over read as one person cloned)
            for v in range(min(4 if room else 5, count)):
                faces = {"flee": "scared", "cower": "scared", "kneel": "worried", "watch": "worried", "guard": "neutral"}.get(activity, "neutral")
                av = avatar.build(f"x-{L.id}-{gi}-{v}", costume.spec_for(_look(g, v, rnd)), [faces])
                av.key_face(faces, 1)
                variants.append(av)
            for i in range(count):
                src = variants[i % len(variants)]
                arm = src.arm if i < len(variants) else _clone(src, f"x{gi}-{i}", col)
                if i < len(variants):  # the variant itself takes part (moved out of its own collection's way)
                    for pb in arm.pose.bones:
                        pb.rotation_mode = "XYZ"
                s = src.spec["scale"]
                if i >= len(variants):  # a copy a little taller or shorter than its look, so no two read as twins
                    s *= rnd.uniform(0.93, 1.07)
                arm.scale = (s,) * 3
                if activity in MOVING:
                    speed, run = MOVING[activity]
                    speed *= rnd.uniform(0.85, 1.15)
                    placed = False
                    for attempt in range(40):
                        # close behind the characters first (seen in every wide shot), deeper only when that's full
                        near_lo, near_hi = (-12.5, -7.5) if not room else (max(back, -9.0), -6.5)
                        deep = attempt >= 20
                        y = (rnd.uniform(back, near_lo) if deep else rnd.uniform(near_lo, near_hi)) if zone != "sides" else rnd.uniform(-9.0, 1.0)
                        if room and zone == "sides":  # behind the characters, where the tall frame sees (below)
                            y = rnd.uniform(max(back, -9.0), -3.5)
                        if town:
                            y = rnd.uniform(*lanes[1 if deep else 0])
                        if any(abs(y - ly) < 1.8 for ly in used_lanes):
                            continue
                        if any(abs(y - sy) < 1.3 * s for _sx, sy in used_spots):  # never through someone standing
                            continue
                        x0, x1 = (-W, W) if rnd.random() < 0.5 or activity == "march" and gi % 2 == 0 else (W, -W)
                        if town or zone != "sides" and not room:
                            # outdoors, along the street to just past the widest view of the stage at that depth (the
                            # establishing camera stands 22 m out), then in again at the other edge: along the whole
                            # street, 60 m each way, a runner was in the tall frame one second in twelve, and the
                            # burning street's ten fleeing people were in no shot of the facts video
                            E = min(60.0 if town else W, SEEN * (22.0 - y) + 2.0)
                            x0, x1 = (-E, E) if x0 < 0 else (E, -E)
                        elif zone == "sides":  # passing along one side of the stage only
                            side = rnd.choice((-1, 1))
                            x0, x1 = side * W, side * (2.0 if room else 9.5)  # (in a room, into the picture)
                        if not _clear(x0, x1, y, obstacles, 1.6 * s):
                            continue
                        used_lanes.append(y)
                        placed = True
                        break
                    if not placed:
                        if i >= len(variants):
                            _discard(arm)
                        else:
                            arm.location = (O.x, O.y + 400.0, -300.0)  # an unused variant waits out of sight
                        continue
                    length = abs(x1 - x0)
                    cross = max(1, int(length / speed * _fps()))
                    heading = math.atan2(-(x1 - x0), 0.0)
                    arm.rotation_euler = (0, 0, heading)
                    start = -rnd.randint(0, cross)
                    f = start
                    forward = True
                    while f < total + cross:
                        a, b = (x0, x1) if forward else (x1, x0)
                        for frame, x in ((f, a), (f + cross, b)):
                            arm.location = (O.x + x, O.y + y, ground(0.0, y))  # one level all along a lane
                            arm.keyframe_insert("location", frame=frame)
                        if room:  # back and forth inside a room
                            arm.rotation_euler = (0, 0, math.atan2(-(b - a), 0.0))
                            arm.keyframe_insert("rotation_euler", frame=f + 1)
                            forward = not forward
                        f += cross + (0 if room else 1)
                    ad = arm.animation_data
                    for fc in (ad.action.fcurves if hasattr(ad.action, "fcurves") else [c for l in ad.action.layers for st in l.strips for bag in st.channelbags for c in bag.fcurves]):
                        for kp in fc.keyframe_points:
                            kp.interpolation = "LINEAR" if fc.data_path == "location" else "CONSTANT"
                    if not room:  # outdoors: off one edge, back in at the other (the jump happens out of sight)
                        for fc in (ad.action.fcurves if hasattr(ad.action, "fcurves") else [c for l in ad.action.layers for st in l.strips for bag in st.channelbags for c in bag.fcurves]):
                            pts = fc.keyframe_points
                            for j in range(1, len(pts), 2):
                                pts[j].interpolation = "CONSTANT"
                    _walk_drivers(arm, speed, run, s, rnd.uniform(0, 6.28))
                else:
                    act = STILL[activity]
                    spot = None
                    for _ in range(40):
                        if zone in ("sides", "left", "right"):
                            sd = -1 if zone == "left" else 1 if zone == "right" else rnd.choice((-1, 1))
                            # in a town: on the sidewalk, clear of the kerb
                            x, y = sd * (rnd.uniform(12.5, W) if town else rnd.uniform(9.0, min(W, 15.0))), rnd.uniform(max(back, -10.0), 1.5)
                            if room:
                                # a room is seen in a tall frame: its sides are the sides of the picture, behind the
                                # characters (9-15 m out, the funny hall's dignitaries were in no shot: a wide shot
                                # sees about 2.3 m either side of the stage, and 5 m ten metres behind it)
                                y = rnd.uniform(max(back, -10.0), -3.5)
                                x = sd * min(W, rnd.uniform(1.8, max(2.0, 0.85 * SEEN * (WIDE_D - y))))
                        else:  # close behind the characters, a little deeper if that's taken
                            near = (-13.0, -7.5) if not room else (max(back, -9.0), -6.5)
                            x, y = rnd.uniform(-W * 0.7, W * 0.7), rnd.uniform(*near) if _ < 25 else rnd.uniform(back, near[0])
                            if room:  # inside the tall frame's width at that depth
                                lim = min(W * 0.7, 0.85 * SEEN * (WIDE_D - y))
                                x = rnd.uniform(-lim, lim)
                        if any(math.hypot(x - a, y - b) < 2.6 * s for a, b in used_spots):
                            continue
                        if any(abs(y - ly) < 1.3 * s for ly in used_lanes):  # off the lanes people walk along
                            continue
                        if not _clear(x, x, y, obstacles, 1.4 * s):
                            continue
                        spot = (x, y)
                        break
                    if spot is None:
                        if i >= len(variants):
                            _discard(arm)
                        else:
                            arm.location = (O.x, O.y + 400.0, -300.0)
                        continue
                    used_spots.append(spot)
                    x, y = spot
                    pose = acting.base_pose("idle")
                    dz = 0.0
                    if act:
                        thigh = arm.data.bones["Upperleg.L"].length * s
                        dz, _dy, _k = acting.act(pose, act, 1.0, 2.0 + i, rnd.uniform(0, 6), {"pose": "idle", "thigh": thigh})
                    _set_pose(arm, pose)
                    facing = math.atan2(-(0.0 - x), (0.0 - y)) if activity in ("watch", "talk", "point", "cheer") else rnd.uniform(-0.5, 0.5)
                    arm.location = (O.x + x, O.y + y, dz + ground(x, y))
                    arm.rotation_euler = (0, 0, facing)
                made += 1
                out.setdefault(L.id, []).append(arm)
        report(f"CROWD {L.id}: {len(out.get(L.id, []))} extras")
    return out
