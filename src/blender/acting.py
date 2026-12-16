"""Poses and actions for the starter rigs.

Bone axes (found by test renders): X tips a limb forward (+) / back (-);
a sideways arm raise is +Z on Upperarm.L and -Z on Upperarm.R; Lowerarm X+ bends the elbow;
Head X+ looks up, Head Y+ turns to the character's left. .R bones are on the character's +X side.
Uppertorso X in THIS file is forward-positive (lean in); the rig's own axis is the opposite
(measured: X-20 moves the head 0.72 forward), so render.py flips it when keying.
"""

import math

from common import ease, noise

# (the right hand too: only "pour" turns it, and every frame keys it, so a turned hand never carries into the next
# shot; the elbow is a hinge, its twist locked by the rigs' own Limit Rotation)
BONES = ("Uppertorso", "Head", "Upperarm.L", "Upperarm.R", "Lowerarm.L", "Lowerarm.R",
         "Upperleg.L", "Upperleg.R", "Lowerleg.L", "Lowerleg.R", "Hand.R")

POSES = {
    "idle": {"Upperarm.L": (0, 0, 6), "Upperarm.R": (0, 0, -6), "Lowerarm.L": (8, 0, 0), "Lowerarm.R": (8, 0, 0)},
    "sit": {"Upperleg.L": (90, 0, 0), "Upperleg.R": (90, 0, 0), "Upperarm.L": (14, 0, 14), "Upperarm.R": (14, 0, -14),
            "Lowerarm.L": (102, 0, 0), "Lowerarm.R": (102, 0, 0), "Uppertorso": (-4, 0, 0)},  # hands on top of the blanket
    "chair": {"Upperleg.L": (90, 0, 0), "Upperleg.R": (90, 0, 0), "Lowerleg.L": (-90, 0, 0), "Lowerleg.R": (-90, 0, 0),
              "Upperarm.L": (24, 0, 8), "Upperarm.R": (24, 0, -8), "Lowerarm.L": (58, 0, 0), "Lowerarm.R": (58, 0, 0)},  # on a chair, hands in the lap
    # lying under the covers (PR 2, 2026-12-15): the arms along the body, hands by the hips, all under the covers (the
    # arms folded on the chest stood up out of the bed like hands holding something invisible); the chin a little down,
    # the head resting a little to one side on the pillow
    "sleep": {"Upperarm.L": (4, 0, 3), "Upperarm.R": (4, 0, -3), "Lowerarm.L": (12, 0, 0), "Lowerarm.R": (12, 0, 0),
              "Uppertorso": (12, 0, 0), "Head": (-6, 8, 0)},  # (the shoulders up on the pillow's end, the head on it)
    "point": {"Upperarm.L": (0, 0, 6), "Upperarm.R": (55, 0, -25), "Lowerarm.R": (5, 0, 0), "Head": (-14, -10, 0)},
    "stomp": {"Upperarm.L": (0, 0, 55), "Upperarm.R": (0, 0, -55), "Lowerarm.L": (20, 0, 0), "Lowerarm.R": (20, 0, 0)},
    "fall": {"Uppertorso": (-20, 0, 0), "Upperarm.L": (20, 0, 140), "Upperarm.R": (20, 0, -140), "Head": (-10, 0, 0)},
}

# Holding a phone up to look at it (right hand).
PHONE_ARM = {"Upperarm.R": (38, 0, -14), "Lowerarm.R": (104, 0, 0), "Head": (-16, 0, 0)}


# ----------------------------------------------------------------------------- temperament (overhaul P2, the acting engine,
# owner 2026-12-04: "start on them"). Who a character is shows in how they stand, shift, look and move: a nervous kid
# fidgets and glances about, a king stands tall with his hands behind his back, a soldier stands to attention, a
# villain leans in, an old man stoops and moves slowly. Derived from what the story already says (face style, hat,
# outfit, kind, preset): no new field.

TEMPERS = {  # sway (deg), shift (s between weight shifts, 0 never), head (wander deg), look (how far they turn to whoever
    # matters), antic (wind-up s), k (how fast a move lands), over (overshoot), stance
    "calm": dict(sway=1.2, shift=5.0, head=3.0, look=0.8, antic=0.10, k=7.0, over=0.08, stance="relaxed"),
    "lively": dict(sway=2.2, shift=2.6, head=6.0, look=1.0, antic=0.08, k=9.0, over=0.16, stance="lively"),
    "nervous": dict(sway=1.6, shift=1.8, head=9.0, look=0.6, antic=0.05, k=11.0, over=0.18, stance="fidget"),
    "proud": dict(sway=0.8, shift=6.5, head=2.5, look=0.5, antic=0.14, k=6.0, over=0.05, stance="proud"),
    "disciplined": dict(sway=0.4, shift=9.0, head=1.5, look=0.4, antic=0.06, k=12.0, over=0.03, stance="attention"),
    "menacing": dict(sway=0.9, shift=7.0, head=2.0, look=1.0, antic=0.16, k=5.5, over=0.04, stance="menace"),
    "weary": dict(sway=1.4, shift=4.0, head=2.5, look=0.7, antic=0.18, k=4.5, over=0.0, stance="stoop"),
    "grumpy": dict(sway=0.8, shift=5.5, head=2.0, look=0.5, antic=0.12, k=6.0, over=0.04, stance="crossed"),
    "mechanical": dict(sway=0.0, shift=0.0, head=0.0, look=0.9, antic=0.0, k=14.0, over=0.0, stance="stiff"),
}


def temperament(char, kind, preset=None):
    """A character's temperament from what the story already says about them."""
    look = char.get("look") or {}
    face = look.get("face_style") or ""
    hat = (look.get("headwear") or {}).get("item") if isinstance(look.get("headwear"), dict) else look.get("headwear")
    wear = {o.get("item") for o in look.get("outfit") or [] if isinstance(o, dict)}
    if face == "robot" or look.get("special") == "robot":
        return "mechanical"
    if kind == "monster" or face in ("villain", "vampire", "skeleton", "alien"):
        return "menacing"
    hair = (look.get("hair") or {}).get("style") if isinstance(look.get("hair"), dict) else None
    if face in ("old", "zombie") or hair == "bald-ring":
        return "weary"
    if face == "grumpy":
        return "grumpy"
    if hat in ("crown", "tiara", "mitre", "top-hat") or wear & {"robe", "cape"} and hat not in ("hood", "wizard-hat"):
        return "proud"
    if hat in ("helmet", "knight-helmet") or wear & {"uniform", "armor"}:
        return "disciplined"
    if face == "kid" or kind == "kid":
        return "nervous" if preset == "scary" else "lively"
    if face == "cheerful":
        return "lively"
    return "calm"


ARMS_FREE = ("", "talk", "nod", "shake-head", "look-around")  # actions that leave the arms to the character's own way
LEGS_FREE = ("", "talk", "nod", "shake-head", "look-around", "point", "order", "wave", "beckon", "shrug", "argue", "cross-arms",
             "hands-on-hips", "read", "write", "carry", "salute", "pray", "hide", "slump", "flinch", "reach", "show-off", "raise",
             "look-back", "pour")


def snap(sec, T):
    """How far into a move the body is: a small wind-up the other way, then a spring to it, overshooting a little and
    settling (anticipation and follow-through), at the character's own pace."""
    T = TEMPERS.get(T, TEMPERS["calm"]) if isinstance(T, str) or T is None else T
    a = T["antic"]
    if a > 0 and sec < a:
        return -0.12 * math.sin(math.pi * sec / a)
    u = sec - a
    k, over = T["k"], T["over"]
    if u > 3.0:
        return 1.0
    if over <= 0.001:
        return 1.0 - math.exp(-k * u) * (1.0 + k * u)  # lands without overshoot
    z = -math.log(over) / math.sqrt(math.pi ** 2 + math.log(over) ** 2)  # damping that overshoots by exactly `over`
    wd = k * math.sqrt(1.0 - z * z)
    return 1.0 - math.exp(-z * k * u) * (math.cos(wd * u) + z / math.sqrt(1.0 - z * z) * math.sin(wd * u))


def _stance(pose, T, sec, seed):
    """How the character stands when their arms are their own."""
    st = T["stance"]
    if st == "relaxed":
        _add(pose, "Upperarm.L", dx=5, dz=-2)
        _add(pose, "Upperarm.R", dx=5, dz=2)
        _add(pose, "Lowerarm.L", dx=8)
        _add(pose, "Lowerarm.R", dx=8)
    elif st == "lively":
        bob = math.sin(sec * 2 * math.pi / 1.7 + seed)
        _add(pose, "Upperarm.L", dx=6 + 4 * bob, dz=-1)
        _add(pose, "Upperarm.R", dx=6 - 4 * bob, dz=1)
        _add(pose, "Lowerarm.L", dx=14)
        _add(pose, "Lowerarm.R", dx=14)
        _add(pose, "Head", dx=3)
    elif st == "fidget":  # hands together in front, wringing; head a little down, eyes up
        w = math.sin(sec * 5.3 + seed)
        _add(pose, "Upperarm.L", dx=24, dy=28, dz=-6)
        _add(pose, "Upperarm.R", dx=24, dy=-28, dz=6)
        _add(pose, "Lowerarm.L", dx=68 + 6 * w)
        _add(pose, "Lowerarm.R", dx=68 - 6 * w)
        _add(pose, "Head", dx=-4)
        _add(pose, "Uppertorso", dx=3)
    elif st == "proud":  # chest out, chin up, hands behind the back
        _add(pose, "Upperarm.L", dx=-20, dz=-6)
        _add(pose, "Upperarm.R", dx=-20, dz=6)
        _add(pose, "Lowerarm.L", dx=55)
        _add(pose, "Lowerarm.R", dx=55)
        _add(pose, "Uppertorso", dx=-4)
        _add(pose, "Head", dx=6)
    elif st == "attention":  # arms straight down the seams, chin up
        _add(pose, "Upperarm.L", dz=-3)
        _add(pose, "Upperarm.R", dz=3)
        _add(pose, "Lowerarm.L", dx=-6)
        _add(pose, "Lowerarm.R", dx=-6)
        _add(pose, "Uppertorso", dx=-3)
        _add(pose, "Head", dx=3)
    elif st == "menace":  # leaning in a little, head down, hands clasped low in front
        _add(pose, "Uppertorso", dx=6)
        _add(pose, "Head", dx=-6)
        _add(pose, "Upperarm.L", dx=16, dy=22, dz=-6)
        _add(pose, "Upperarm.R", dx=16, dy=-22, dz=6)
        _add(pose, "Lowerarm.L", dx=40)
        _add(pose, "Lowerarm.R", dx=40)
    elif st == "stoop":  # bent with age, head up to see
        _add(pose, "Uppertorso", dx=10)
        _add(pose, "Head", dx=7)
        _add(pose, "Upperarm.L", dx=10, dz=-1)
        _add(pose, "Upperarm.R", dx=10, dz=1)
        _add(pose, "Lowerarm.L", dx=22)
        _add(pose, "Lowerarm.R", dx=22)
    elif st == "crossed":
        _add(pose, "Upperarm.L", dx=14, dy=75, dz=-6)
        _add(pose, "Upperarm.R", dx=14, dy=-75, dz=6)
        _add(pose, "Lowerarm.L", dx=100)
        _add(pose, "Lowerarm.R", dx=100)
        _add(pose, "Head", dx=-2)
    elif st == "stiff":
        _add(pose, "Upperarm.L", dz=-4)
        _add(pose, "Upperarm.R", dz=4)
        _add(pose, "Lowerarm.L", dx=-8)
        _add(pose, "Lowerarm.R", dx=-8)


def _idle(pose, action, sec, seed, ctx):
    """The character's own life between and under their actions: their stance, their weight shifting from one leg to
    the other, their head going to whoever matters. Returns the body's sideways shift (toward the standing leg)."""
    T = TEMPERS.get(ctx.get("temper") or "calm", TEMPERS["calm"])
    standing = ctx["pose"] not in ("sit", "chair", "sleep")
    side = 0.0
    if standing and action in ARMS_FREE and not ctx.get("holding_phone") and not ctx.get("holding"):
        _stance(pose, T, sec, seed)
    if standing and action in LEGS_FREE and T["shift"] > 0 and not ctx.get("moving"):
        # weight on one leg, then the other: the relaxed knee bends a little, the body leans over the standing foot
        w = math.tanh(3.0 * math.sin(sec * math.pi / T["shift"] + seed * 1.7))
        for leg, sgn in (("L", 1), ("R", -1)):
            relaxed = max(0.0, sgn * w)
            _add(pose, f"Upperleg.{leg}", dx=4.0 * relaxed)
            _add(pose, f"Lowerleg.{leg}", dx=-7.0 * relaxed)
        _add(pose, "Uppertorso", dy=T["sway"] * w)
        side = 0.04 * w
    # the head goes to whoever matters in the shot (the speaker, the one acting), now and then back; the mechanical
    # turn in steps
    yaw = ctx.get("look_yaw")
    if yaw is not None and T["look"] > 0:
        turn_in = ease(min(1.0, max(0.0, sec - 0.15) / 0.5))
        away = 0.0
        if T["stance"] in ("fidget", "lively"):  # glancing away and back
            away = max(0.0, math.sin(sec * 0.9 + seed * 2.3)) ** 6
        h = max(-40.0, min(40.0, yaw)) * T["look"] * turn_in * (1.0 - away)
        if T["stance"] == "stiff":
            h = round(h / 10.0) * 10.0
        _add(pose, "Head", dy=h)
        _add(pose, "Uppertorso", dy=0.2 * h)
        if action == "" and T["stance"] in ("relaxed", "lively", "proud", "stoop"):  # listening: a small nod now and then
            beat = (sec + seed * 0.7) % 3.4
            _add(pose, "Head", dx=-6.0 * math.sin(math.pi * min(1.0, beat / 0.5)) if beat < 0.5 else 0.0)
    elif T["head"] > 0:
        _add(pose, "Head", dy=T["head"] * noise(seed + 11, sec * 0.35))
    return side


def base_pose(name, holding_phone=False):
    pose = {b: (0.0, 0.0, 0.0) for b in BONES}
    pose.update(POSES.get(name, POSES["idle"]))
    if holding_phone:
        pose.update(PHONE_ARM)
    return pose


def _add(pose, bone, dx=0.0, dy=0.0, dz=0.0):
    x, y, z = pose[bone]
    pose[bone] = (x + dx, y + dy, z + dz)


def act(pose, action, t, sec, seed, ctx):
    """Changes pose in place for this frame. Returns root offsets: (dz height, dy forward, scale multiplier)."""
    root_dz, root_dy, scale = 0.0, 0.0, 1.0
    awake = ctx["pose"] != "sleep"

    # always alive: breathing, a little head drift
    breath = math.sin(sec * 2 * math.pi / 3.2 + seed)
    _add(pose, "Uppertorso", dx=1.6 * breath)
    if awake:
        _add(pose, "Head", dx=2.0 * noise(seed, sec * 0.7), dy=4.0 * noise(seed + 3, sec * 0.5))
        _add(pose, "Upperarm.L", dz=1.5 * breath)
        _add(pose, "Upperarm.R", dz=-1.5 * breath)
        ctx["side"] = _idle(pose, action, sec, seed, ctx)

    if action == "flinch":  # jolt back, hands up, then settle
        k = math.sin(min(1.0, sec / 0.45) * math.pi) if sec < 0.45 else 0.0
        hold = min(1.0, sec / 0.25)
        _add(pose, "Uppertorso", dx=-14 * k - 4 * hold)
        _add(pose, "Head", dx=10 * k)
        if not ctx.get("holding_phone"):
            _add(pose, "Upperarm.L", dx=55 * hold, dz=10 * hold)
            _add(pose, "Upperarm.R", dx=55 * hold, dz=-10 * hold)
            _add(pose, "Lowerarm.L", dx=70 * hold)
            _add(pose, "Lowerarm.R", dx=70 * hold)
        else:  # startled: both arms jump up (never down into the blanket)
            _add(pose, "Upperarm.R", dx=14 * k)
            _add(pose, "Upperarm.L", dx=30 * k, dz=8 * k)
            _add(pose, "Lowerarm.L", dx=30 * k)
    elif action == "talk":  # beats: the hands rise and drop on the stressed words, one hand then the other
        T = TEMPERS.get(ctx.get("temper") or "calm", TEMPERS["calm"])
        size = {"lively": 1.3, "nervous": 0.7, "proud": 0.6, "disciplined": 0.3, "menacing": 0.8, "weary": 0.5, "grumpy": 0.6}.get(
            ctx.get("temper"), 1.0)
        beat = max(0.0, math.sin(sec * math.pi * 2.2 + seed)) ** 3
        hand = "L" if math.sin(sec * 1.9 + seed) > -0.3 else "R"
        _add(pose, "Head", dx=4 * beat * size - 2, dy=6 * math.sin(sec * 1.3 + seed))
        if not ctx.get("holding") and T["stance"] not in ("crossed",):
            sgn = 1 if hand == "L" else -1
            _add(pose, f"Upperarm.{hand}", dx=(22 + 26 * beat) * size, dz=sgn * 6 * size)
            _add(pose, f"Lowerarm.{hand}", dx=(30 + 35 * beat) * size)
    elif action == "show-off":  # proud bounce, pointing at his shoes
        b = abs(math.sin(sec * 2 * math.pi * 1.4))
        root_dz = 0.35 * b
        _add(pose, "Head", dx=-6 * b, dy=8 * math.sin(sec * 3))
        _add(pose, "Upperarm.L", dz=20 + 10 * b)
        _add(pose, "Lowerarm.L", dx=60)
        _add(pose, "Uppertorso", dy=6 * math.sin(sec * 2.8))
    elif action == "lean-in":  # creeping forward, head tilting
        e = ease(t)
        root_dy = 1.4 * e
        _add(pose, "Uppertorso", dx=8 + 12 * e)
        _add(pose, "Head", dx=-10 * e, dz=12 * math.sin(sec * 1.6))
        _add(pose, "Upperarm.L", dx=20 * e, dz=10)
        _add(pose, "Upperarm.R", dx=20 * e, dz=-10)
        _add(pose, "Lowerarm.L", dx=25 * e)
        _add(pose, "Lowerarm.R", dx=25 * e)
    elif action == "reach":  # slow reach toward the target with one arm
        e = ease(min(1.0, t * 1.15))
        arm = "Upperarm.R" if ctx.get("target_side", 1) > 0 else "Upperarm.L"
        fore = arm.replace("Upper", "Lower")
        side = -1 if arm.endswith("R") else 1
        _add(pose, arm, dx=20 + 70 * e, dz=side * 18 * e)
        _add(pose, fore, dx=10 * (1 - e))
        _add(pose, "Uppertorso", dx=14 * e, dy=-side * 10 * e)
        _add(pose, "Head", dx=-8 * e)
        root_dy = 0.8 * e
        # fingers creeping: small tremble
        _add(pose, arm, dx=2.5 * math.sin(sec * 14))
    elif action == "stomp":  # lift... and SLAM
        if t < 0.38:
            k = ease(t / 0.38)
        elif t < 0.46:
            k = 1 - (t - 0.38) / 0.08
        else:
            k = 0.0
        _add(pose, "Upperleg.L", dx=75 * k)
        _add(pose, "Lowerleg.L", dx=-65 * k)
        _add(pose, "Uppertorso", dx=-10 * k + (10 if t >= 0.46 else 0) * max(0.0, 1 - (t - 0.46) * 4))
        root_dz = 0.6 * k
        if t >= 0.46:  # dip the torso after impact (never push feet into the floor)
            _add(pose, "Uppertorso", dx=8 * max(0.0, 1 - (t - 0.46) * 5))
    elif action == "fall-shrink":  # knocked back, flails, shrinks to a tiny squeak
        e = ease(t)
        _add(pose, "Uppertorso", dx=-18 * e)
        flail = math.sin(sec * 18)
        _add(pose, "Upperarm.L", dx=25 * flail)
        _add(pose, "Upperarm.R", dx=-25 * flail)
        _add(pose, "Upperleg.L", dx=35 * abs(flail))
        root_dy = -1.5 * e
        scale = 1.0 - 0.72 * ease(max(0.0, (t - 0.25) / 0.75))
        root_dz = 0.4 * abs(math.sin(sec * 9)) * (1 - e)
    elif action == "cheer":  # jump for joy, arms up
        hop = abs(math.sin(sec * 2 * math.pi * 1.25 + seed))
        root_dz = 0.9 * hop
        up = 0.6 + 0.4 * hop
        _add(pose, "Upperarm.L", dz=150 * up)
        _add(pose, "Upperarm.R", dz=-150 * up)
        _add(pose, "Lowerarm.L", dx=20)
        _add(pose, "Lowerarm.R", dx=20)
        _add(pose, "Upperleg.L", dx=20 * hop)
        _add(pose, "Lowerleg.L", dx=-35 * hop)
        _add(pose, "Head", dx=8 * hop)
    else:
        root_dz, root_dy = _story_action(pose, action, t, sec, seed, ctx, root_dz, root_dy)
    if not awake:  # under the covers: whatever the action, the arms and legs stay down along the body (a gasp's hands
        # jumping up would lift them through the covers); the head, the face and the chest still act
        for b in ARMS_LEGS:
            pose[b] = POSES["sleep"].get(b, (0.0, 0.0, 0.0))
    return root_dz, root_dy, scale


ARMS_LEGS = ("Upperarm.L", "Upperarm.R", "Lowerarm.L", "Lowerarm.R", "Hand.R",
             "Upperleg.L", "Upperleg.R", "Lowerleg.L", "Lowerleg.R")

# Peeking over the covers (PR 2, 2026-12-15: "I slowly peek over the covers"): lying under them, the head comes up off
# the pillow, slowly and in small nervous steps, the chin tucked so the eyes clear the covers' edge and look down the
# bed to the room; it holds there, trembling, the eyes darting (render.py), then sinks a little back.
PEEK_UP = (0.1, 0.62)  # the rise, as shares of the shot: it starts after a beat and takes half the shot


def peek(t, sec, seed):
    """How far up the head is (0 resting, 1 peeking) at this point of a peek, in nervous steps, with a tremble."""
    a, b = PEEK_UP
    u = max(0.0, min(1.0, (t - a) / (b - a)))
    steps = u + 0.07 * math.sin(u * math.pi * 3.0)  # three hesitant pushes, not one smooth lift
    rise = ease(max(0.0, min(1.0, steps)))
    back = 0.15 * ease(max(0.0, (t - 0.9) / 0.1))  # at the very end, sinking back a little
    return max(0.0, rise - back) + 0.012 * math.sin(sec * 21.0 + seed) * rise


# ----------------------------------------------------------------------------- actions that tell a story (owner, 2026-11-30)
# "The models don't look like they're doing anything... I need connection." Each one eases in, then keeps living.

STORY_ACTIONS = ("order", "point", "salute", "kneel", "bow", "pray", "read", "write", "hide", "look-around", "cower",
                 "nod", "shake-head", "shrug", "argue", "cross-arms", "hands-on-hips", "wave", "beckon", "search",
                 "stand-guard", "carry", "throw", "slump", "raise", "look-back", "eat", "sneeze", "pour",
                 "hold-breath", "gasp", "peek-over-covers")

# Breathing you can see with the sound off (2026-12-15, the first Cadence package: "holding breath, then exhaling",
# "gasping"): the body and the mouth. When in the shot (shares of it) the breath is held, let out, or caught.
HOLD, EXHALE = 0.38, 0.58      # hold-breath: held still, chest up, lips pressed, until HOLD; out by EXHALE; then easier
GASP = 0.15                    # gasp: the sharp breath in, at this share of the shot


def mouth_keys(action, n):
    """The mouth of a breathing action, as (frame in the shot, how open 0..1, how wide 1 = as drawn): render.py keys
    them on the talking mouth. [] for every other action."""
    if action == "hold-breath":
        h, x = int(n * HOLD), int(n * EXHALE)
        return [(0, 0.0, 0.8), (h, 0.0, 0.8), (h + max(2, (x - h) // 3), 0.5, 0.55), (x, 0.35, 0.6), (n - 1, 0.08, 0.8)]
    if action == "gasp":
        g = int(n * GASP)
        return [(0, 0.0, 1.0), (g, 0.0, 1.0), (g + 3, 1.0, 0.7), (int(n * 0.8), 0.85, 0.72), (n - 1, 0.6, 0.75)]
    return []


def eye_darts(n, fps, seed):
    """The eyes darting around (look-around), as keys (frame in the shot, how far aside): quick glances one way and
    the other, held a moment each, each move two frames long. The same in every run."""
    spots = (-1.0, 0.9, -0.6, 1.0, -0.9, 0.5, -1.0, 0.8)
    out, f, k, at = [(0, 0.0)], int(fps * 0.15), int(seed * 7) % len(spots), 0.0
    while f + 2 < n:
        out.append((f, at))
        at = 0.085 * spots[k % len(spots)]  # a share of the face's width: the eyes go most of the way to its edge
        out.append((f + 2, at))
        k += 1
        f += 2 + int(fps * (0.32 + 0.2 * ((k * 37 + int(seed * 10)) % 10) / 10))
    out.append((n - 1, at))
    return out


# "pour": how the right hand turns to tip what's held over (degrees, the hand bone's own X, Y, Z). Measured on
# Pip's rig with a shaker in the hand (2026-12-09): its top points down 0.66, in toward the middle 0.62 and
# forward 0.42; the forearm's own twist does nothing (the rigs lock it)
POUR_HAND = (-20.0, -145.0, -30.0)


def sneeze_at(dur):
    """When a sneeze goes off, in seconds into its shot: after a short "ah... ah..." (the words say it right after the
    cut). The face shuts its eyes then, and a splat in the same shot bursts then (render.py, post.py)."""
    return min(0.75, 0.4 * dur)


def _story_action(pose, action, t, sec, seed, ctx, root_dz, root_dy):
    # every action winds up, springs in and settles, at the character's own pace (the acting engine); a kneel or a cower
    # meets the floor, so those ease in without overshoot
    e = snap(sec, ctx.get("temper")) if action not in ("kneel", "cower") else ease(min(1.0, sec / 0.35))
    wob = math.sin(sec * 2.1 + seed)
    thigh = ctx.get("thigh", 1.2)
    if action == "order":  # the arm thrusts out at the order, jabbing on the words, chin up
        jab = 0.5 + 0.5 * max(0.0, math.sin(sec * 5.5))
        _add(pose, "Upperarm.R", dx=66 * e + 6 * jab, dy=50 * e, dz=-6 * e)  # forward arm: Y swings it outward
        _add(pose, "Lowerarm.R", dx=-8 * e)
        _add(pose, "Upperarm.L", dz=8 * e)
        _add(pose, "Head", dx=6 * e, dy=-6 * e)
        _add(pose, "Uppertorso", dx=6 * e * jab)
    elif action == "point":  # points at something, holding it
        _add(pose, "Upperarm.R", dx=82 * e, dy=48 * e, dz=-6 * e)
        _add(pose, "Lowerarm.R", dx=-6 * e)
        _add(pose, "Head", dy=-14 * e)
    elif action == "salute":  # right hand up to the brow, stiff
        _add(pose, "Upperarm.R", dx=95 * e, dz=-62 * e)
        _add(pose, "Lowerarm.R", dx=118 * e)
        _add(pose, "Head", dx=4 * e)
        _add(pose, "Uppertorso", dx=-3 * e)
    elif action == "kneel":  # down on one knee
        _add(pose, "Upperleg.L", dx=70 * e)
        _add(pose, "Lowerleg.L", dx=-70 * e)
        _add(pose, "Upperleg.R", dx=-16 * e)
        _add(pose, "Lowerleg.R", dx=-96 * e)
        _add(pose, "Uppertorso", dx=8 * e)
        _add(pose, "Head", dx=-10 * e)
        _add(pose, "Upperarm.L", dx=30 * e)
        _add(pose, "Lowerarm.L", dx=40 * e)
        root_dz -= thigh * 0.64 * e  # the kneeling knee rests on the floor, never in it
    elif action == "bow":  # a deep bow, then slowly up
        k = e * (1 - 0.3 * ease(max(0.0, (t - 0.6) / 0.4)))
        _add(pose, "Uppertorso", dx=38 * k)
        _add(pose, "Head", dx=-12 * k)
        _add(pose, "Upperarm.L", dx=12 * k)
        _add(pose, "Upperarm.R", dx=12 * k)
    elif action == "peek-over-covers":  # lying: chest curls up off the pillow, chin tucked, eyes over the covers' edge
        k = peek(t, sec, seed)
        _add(pose, "Uppertorso", dx=16 * k)  # (forward lean is up, lying on the back)
        _add(pose, "Head", dx=-26 * k, dy=5 * math.sin(sec * 1.6 + seed) * k)  # chin down: looking down the bed
    elif action == "pray":  # hands together at the chest, head down
        _add(pose, "Upperarm.L", dx=18 * e, dy=60 * e, dz=-8 * e)
        _add(pose, "Upperarm.R", dx=18 * e, dy=-60 * e, dz=8 * e)
        _add(pose, "Lowerarm.L", dx=95 * e)
        _add(pose, "Lowerarm.R", dx=95 * e)
        _add(pose, "Head", dx=-16 * e + 2 * wob)
    elif action in ("read", "write", "carry"):  # both hands out in front, holding something; reading looks down at it
        _add(pose, "Upperarm.L", dx=34 * e, dz=-8 * e)
        _add(pose, "Upperarm.R", dx=34 * e, dz=8 * e)
        _add(pose, "Lowerarm.L", dx=62 * e)
        _add(pose, "Lowerarm.R", dx=62 * e)
        if action != "carry":
            _add(pose, "Head", dx=-22 * e, dy=4 * math.sin(sec * 1.3))
        if action == "write":
            _add(pose, "Lowerarm.R", dx=6 * math.sin(sec * 9))
            _add(pose, "Upperarm.R", dz=4 * math.sin(sec * 4.5))
    elif action == "hide":  # slips something inside the coat, glancing around
        k = ease(min(1.0, sec / 0.6))
        _add(pose, "Upperarm.R", dx=26 * k, dz=18 * k)
        _add(pose, "Lowerarm.R", dx=112 * k)
        _add(pose, "Head", dy=22 * math.sin(sec * 1.8), dx=-6)
        _add(pose, "Uppertorso", dx=6 * k)
    elif action == "look-around":  # head (and a little of the body) turns one way, then the other
        _add(pose, "Head", dy=34 * math.sin(sec * 1.5 + seed), dx=4 * math.sin(sec * 0.9))
        _add(pose, "Uppertorso", dy=8 * math.sin(sec * 1.5 + seed - 0.4))
    elif action == "cower":  # crouched, arms over the head
        _add(pose, "Upperleg.L", dx=62 * e)
        _add(pose, "Upperleg.R", dx=62 * e)
        _add(pose, "Lowerleg.L", dx=-95 * e)
        _add(pose, "Lowerleg.R", dx=-95 * e)
        _add(pose, "Uppertorso", dx=22 * e)
        _add(pose, "Upperarm.L", dx=150 * e, dz=-18 * e)
        _add(pose, "Upperarm.R", dx=150 * e, dz=18 * e)
        _add(pose, "Lowerarm.L", dx=60 * e)
        _add(pose, "Lowerarm.R", dx=60 * e)
        _add(pose, "Head", dx=-18 * e)
        root_dz -= thigh * 0.42 * e
        _add(pose, "Uppertorso", dy=3 * math.sin(sec * 17))  # trembling
    elif action == "nod":
        _add(pose, "Head", dx=10 * math.sin(sec * 7.0) * (1 if sec < 1.6 else 0.3))
    elif action == "shake-head":
        _add(pose, "Head", dy=16 * math.sin(sec * 8.0) * (1 if sec < 1.6 else 0.3))
    elif action == "shrug":
        k = math.sin(min(1.0, sec / 0.8) * math.pi)
        _add(pose, "Upperarm.L", dx=20 * k, dz=24 * k)
        _add(pose, "Upperarm.R", dx=20 * k, dz=-24 * k)
        _add(pose, "Lowerarm.L", dx=70 * k)
        _add(pose, "Lowerarm.R", dx=70 * k)
        _add(pose, "Head", dy=10 * k)
    elif action == "argue":  # both arms going, leaning in, head bobbing
        g1 = 0.5 + 0.5 * math.sin(sec * 4.3 + seed)
        g2 = 0.5 + 0.5 * math.sin(sec * 3.7 + seed + 1.9)
        _add(pose, "Upperarm.L", dx=55 * g1 * e, dz=10)
        _add(pose, "Upperarm.R", dx=55 * g2 * e, dz=-10)
        _add(pose, "Lowerarm.L", dx=50 * g2 * e)
        _add(pose, "Lowerarm.R", dx=50 * g1 * e)
        _add(pose, "Uppertorso", dx=10 * e)
        _add(pose, "Head", dx=5 * math.sin(sec * 8), dy=8 * math.sin(sec * 2.6))
    elif action == "cross-arms":
        _add(pose, "Upperarm.L", dx=14 * e, dy=75 * e, dz=-6 * e)
        _add(pose, "Upperarm.R", dx=14 * e, dy=-75 * e, dz=6 * e)
        _add(pose, "Lowerarm.L", dx=100 * e)
        _add(pose, "Lowerarm.R", dx=100 * e)
        _add(pose, "Head", dx=4 * e, dy=6 * wob)
    elif action == "hands-on-hips":
        _add(pose, "Upperarm.L", dx=-14 * e, dz=34 * e)
        _add(pose, "Upperarm.R", dx=-14 * e, dz=-34 * e)
        _add(pose, "Lowerarm.L", dx=95 * e)
        _add(pose, "Lowerarm.R", dx=95 * e)
        _add(pose, "Head", dx=5 * e)
    elif action == "wave":
        _add(pose, "Upperarm.R", dx=20 * e, dz=-130 * e)
        _add(pose, "Lowerarm.R", dx=(20 + 25 * math.sin(sec * 9)) * e)
    elif action == "beckon":  # come here
        _add(pose, "Upperarm.R", dx=62 * e, dy=42 * e)
        _add(pose, "Lowerarm.R", dx=(30 + 55 * (0.5 + 0.5 * math.sin(sec * 7))) * e)
        _add(pose, "Head", dy=-8 * e)
    elif action == "search":  # bent over, looking at the ground, moving
        _add(pose, "Uppertorso", dx=30 * e)
        _add(pose, "Head", dx=-14 * e, dy=24 * math.sin(sec * 1.4))
        _add(pose, "Upperarm.L", dx=24 * e)
        _add(pose, "Upperarm.R", dx=36 * e + 10 * math.sin(sec * 2.2))
        _add(pose, "Lowerarm.R", dx=30 * e)
    elif action == "stand-guard":  # stiff, chest out, hands behind the back
        _add(pose, "Upperarm.L", dx=-24 * e, dz=-6 * e)
        _add(pose, "Upperarm.R", dx=-24 * e, dz=6 * e)
        _add(pose, "Lowerarm.L", dx=60 * e)
        _add(pose, "Lowerarm.R", dx=60 * e)
        _add(pose, "Uppertorso", dx=-4 * e)
        _add(pose, "Head", dx=4 * e)
    elif action == "throw":  # winds up and throws
        if t < 0.35:
            k = ease(t / 0.35)
            _add(pose, "Upperarm.R", dx=-50 * k, dz=-40 * k)
            _add(pose, "Lowerarm.R", dx=60 * k)
            _add(pose, "Uppertorso", dy=-14 * k)
        else:
            k = ease(min(1.0, (t - 0.35) / 0.15))
            _add(pose, "Upperarm.R", dx=-50 + 150 * k, dz=-40 + 30 * k)
            _add(pose, "Lowerarm.R", dx=60 - 55 * k)
            _add(pose, "Uppertorso", dy=-14 + 26 * k, dx=10 * k)
    elif action == "raise":  # holds it up high (a lantern into the dark, a torch, a trophy): the arm up, the eyes after it
        # up beside the head (the way a wave lifts the arm: -dz), a little forward, so what's held hangs beside the head and
        # lights the face (the Blackwood storyboard: +dx alone is the salute's hand to the brow, the lantern hid behind it)
        _add(pose, "Upperarm.R", dx=28 * e, dz=-138 * e)
        _add(pose, "Lowerarm.R", dx=14 * e + 3 * wob)
        _add(pose, "Head", dx=9 * e, dy=10 * math.sin(sec * 1.1 + seed))
        _add(pose, "Uppertorso", dx=-4 * e)
    elif action == "pour":  # tips what's in the hand out over something in front ("added a lot of nutmeg", "poured
        # water on the flames"): the arm out at chest height and in toward the middle, the forearm turned so the thing
        # tips over, quick little shakes for a shaker, the eyes on it
        held = ctx.get("holding") or ""
        tip = ease(min(1.0, max(0.0, (sec - 0.15) / 0.45)))
        if ctx.get("continued"):  # the same pour seen from the next angle: still tipped, the arm still out
            tip = e = 1.0
        shake = math.sin(sec * 2 * math.pi * 4.5) * tip if held in ("shaker", "") else 0.0
        for b, tx in (("Upperarm.R", 64.0), ("Lowerarm.R", 36.0)):  # to this arm pose, from whatever holds it now
            x, y, z = pose[b]
            _add(pose, b, dx=(tx - x) * e)
        _add(pose, "Upperarm.R", dz=12 * e, dx=4 * shake)
        _add(pose, "Lowerarm.R", dx=9 * shake)
        _add(pose, "Hand.R", dx=POUR_HAND[0] * tip, dy=POUR_HAND[1] * tip, dz=POUR_HAND[2] * tip + 8 * shake)
        _add(pose, "Head", dx=-12 * e, dy=8 * e)
        _add(pose, "Uppertorso", dx=6 * e)
    elif action == "look-back":  # hears something behind: freezes, then looks back over the shoulder, hands up
        jolt = math.sin(min(1.0, sec / 0.3) * math.pi) if sec < 0.3 else 0.0
        k = ease(min(1.0, max(0.0, (sec - 0.3) / 0.5)))
        _add(pose, "Uppertorso", dx=-8 * jolt, dy=34 * k)
        _add(pose, "Head", dx=6 * jolt, dy=72 * k + 3 * math.sin(sec * 9) * k)
        if not ctx.get("holding"):
            _add(pose, "Upperarm.L", dx=34 * k, dz=12 * k)
            _add(pose, "Upperarm.R", dx=34 * k, dz=-12 * k)
            _add(pose, "Lowerarm.L", dx=58 * k)
            _add(pose, "Lowerarm.R", dx=58 * k)
    elif action == "eat":  # bites (the funny plan's "took a bite" was a smug look around): the food at the mouth, the head
        # snapping into it about twice a second and chewing between. Something held in both hands is lifted to the mouth by
        # its own grip (props.py, "@mouth"); with nothing held, the hand brings each bite up
        chomp = max(0.0, math.sin(sec * 2 * math.pi * 1.7 + seed)) ** 3
        chew = math.sin(sec * 2 * math.pi * 4.0) * (1 - chomp)
        if not ctx.get("holding"):
            _add(pose, "Upperarm.R", dx=(58 + 8 * chomp) * e, dy=-34 * e, dz=4 * e)
            _add(pose, "Lowerarm.R", dx=(112 + 10 * chomp) * e)
        _add(pose, "Head", dx=(-6 - 14 * chomp + 2.5 * chew) * e)
        _add(pose, "Uppertorso", dx=(5 + 7 * chomp) * e)
    elif action == "hold-breath":  # chest up, chin up, held dead still; then the breath goes out: shoulders drop, head
        held = ease(min(1.0, sec / 0.3))  # sinks, the body slumps a little, and breathes easier
        out = ease(max(0.0, min(1.0, (t - HOLD) / max(0.01, EXHALE - HOLD))))
        _add(pose, "Uppertorso", dx=-7 * held * (1 - out) + 9 * out + 2.0 * out * math.sin(sec * 2 * math.pi / 2.6))
        _add(pose, "Head", dx=8 * held * (1 - out) - 12 * out)
        _add(pose, "Upperarm.L", dz=-5 * held * (1 - out) + 4 * out, dx=6 * held * (1 - out))
        _add(pose, "Upperarm.R", dz=5 * held * (1 - out) - 4 * out, dx=6 * held * (1 - out))
        _add(pose, "Lowerarm.L", dx=14 * held * (1 - out))
        _add(pose, "Lowerarm.R", dx=14 * held * (1 - out))
        if out == 0.0:
            _add(pose, "Uppertorso", dx=-1.6 * math.sin(sec * 2 * math.pi / 3.2 + seed))  # the breathing stops
    elif action == "gasp":  # the sharp breath in: head snaps back, chest up, hands jump, then held, frozen
        dur = sec / t if t > 0 else 1.0
        at = GASP * dur
        k = ease(min(1.0, max(0.0, (sec - at) / 0.12)))
        settle = 1 - 0.3 * ease(max(0.0, min(1.0, (sec - at - 0.3) / 0.8)))
        _add(pose, "Head", dx=18 * k * settle)
        _add(pose, "Uppertorso", dx=-12 * k * settle)
        _add(pose, "Upperarm.L", dx=26 * k * settle, dz=10 * k)
        _add(pose, "Upperarm.R", dx=26 * k * settle, dz=-10 * k)
        _add(pose, "Lowerarm.L", dx=40 * k * settle)
        _add(pose, "Lowerarm.R", dx=40 * k * settle)
    elif action == "sneeze":  # "ah... ah..." the head and chest tip back, then CHOO: a hard snap forward, arms jolting,
        # and a shake of the head after it
        dur = sec / t if t > 0 else 0.0
        at = sneeze_at(dur) if dur else 1.0
        if sec < at:
            w = ease(sec / at)
            _add(pose, "Uppertorso", dx=-12 * w)
            _add(pose, "Head", dx=24 * w + 3 * math.sin(sec * 20) * w)
            _add(pose, "Upperarm.L", dx=16 * w, dz=6 * w)
            _add(pose, "Upperarm.R", dx=16 * w, dz=-6 * w)
            _add(pose, "Lowerarm.L", dx=30 * w)
            _add(pose, "Lowerarm.R", dx=30 * w)
        else:
            u = sec - at
            jolt = min(1.0, u / 0.08) if u < 0.08 else max(0.0, 1 - (u - 0.08) / 0.55)
            _add(pose, "Uppertorso", dx=-12 * (1 - min(1.0, u / 0.08)) + 30 * jolt)
            _add(pose, "Head", dx=24 * (1 - min(1.0, u / 0.08)) - 30 * jolt, dy=14 * math.sin(u * 22) * max(0.0, 1 - u / 0.9))
            _add(pose, "Upperarm.L", dx=40 * jolt, dz=18 * jolt)
            _add(pose, "Upperarm.R", dx=40 * jolt, dz=-18 * jolt)
            _add(pose, "Lowerarm.L", dx=50 * jolt)
            _add(pose, "Lowerarm.R", dx=50 * jolt)
            root_dy -= 0.25 * jolt
    elif action == "slump":  # defeated: shoulders and head drop
        _add(pose, "Uppertorso", dx=16 * e)
        _add(pose, "Head", dx=-24 * e)
        _add(pose, "Upperarm.L", dz=-4 * e)
        _add(pose, "Upperarm.R", dz=4 * e)
    return root_dz, root_dy


# ----------------------------------------------------------------------------- walking and running (owner, 2026-11-30)
# Movement actions move the whole character along a path (render.py plans it); this is the body's part: a walk or run
# cycle. phase advances with the distance covered, so the feet never slide.

MOVES = {  # action: (kind of path, speed in studs per second)
    "walk-in": ("in", 3.6), "run-in": ("in", 7.5), "walk-out": ("out", 3.6), "run-away": ("out", 7.5),
    "walk-across": ("across", 3.6), "walk-forward": ("forward", 2.8), "pace": ("pace", 2.6), "turn-around": ("turn", 0.0),
    "sneak": ("across", 2.0), "march": ("across", 3.2), "sneak-in": ("in", 2.2),
    "glide": ("glide", 2.6),  # a ghost floats toward whoever is there, no steps
}
SNEAKS = ("sneak", "sneak-in")
# actions that carry on across a cut: the next angle (05-timing.ts) sees the same pour still going, not a new one
CARRY_ON = ("pour",)


def move_style(pose, action, amount):
    """How a movement looks on top of the walk: sneaking crouches low, marching swings stiff straight arms, a ghost
    glides above the floor, legs trailing, arms a little out. Returns the body's height change (in thigh lengths)."""
    if action == "glide":
        _add(pose, "Upperleg.L", dx=-8)
        _add(pose, "Upperleg.R", dx=-4)
        _add(pose, "Lowerleg.L", dx=-22)
        _add(pose, "Lowerleg.R", dx=-16)
        _add(pose, "Upperarm.L", dx=38, dz=14)
        _add(pose, "Upperarm.R", dx=38, dz=-14)
        _add(pose, "Lowerarm.L", dx=16)
        _add(pose, "Lowerarm.R", dx=16)
        _add(pose, "Head", dx=-6)
        return 0.42
    if action in SNEAKS:
        _add(pose, "Upperleg.L", dx=28)
        _add(pose, "Upperleg.R", dx=28)
        _add(pose, "Lowerleg.L", dx=-40)
        _add(pose, "Lowerleg.R", dx=-40)
        _add(pose, "Uppertorso", dx=18)
        _add(pose, "Upperarm.L", dx=20, dz=10)
        _add(pose, "Upperarm.R", dx=20, dz=-10)
        _add(pose, "Lowerarm.L", dx=40)
        _add(pose, "Lowerarm.R", dx=40)
        return -0.35
    if action == "march":
        _add(pose, "Lowerarm.L", dx=-15 * amount)
        _add(pose, "Lowerarm.R", dx=-15 * amount)
        _add(pose, "Uppertorso", dx=-5)
        _add(pose, "Head", dx=4)
    return 0.0


def walk(pose, phase, amount=1.0, run=False):
    """Adds a walk (or run) cycle to a pose, scaled by amount (0 standing .. 1 full stride). Returns the body bob."""
    if amount <= 0.0:
        return 0.0
    sw = math.sin(phase)
    leg = (50.0 if run else 30.0) * amount
    knee = (75.0 if run else 38.0) * amount
    arm = (55.0 if run else 26.0) * amount
    _add(pose, "Upperleg.L", dx=leg * sw)
    _add(pose, "Upperleg.R", dx=-leg * sw)
    # the knee bends while that leg swings forward, so the foot clears the floor
    _add(pose, "Lowerleg.L", dx=-knee * max(0.0, math.cos(phase)))
    _add(pose, "Lowerleg.R", dx=-knee * max(0.0, -math.cos(phase)))
    _add(pose, "Upperarm.L", dx=-arm * sw)
    _add(pose, "Upperarm.R", dx=arm * sw)
    _add(pose, "Lowerarm.L", dx=(70.0 if run else 18.0) * amount)
    _add(pose, "Lowerarm.R", dx=(70.0 if run else 18.0) * amount)
    _add(pose, "Uppertorso", dx=(12.0 if run else 4.0) * amount)
    return (0.16 if run else 0.07) * amount * abs(math.cos(phase))
