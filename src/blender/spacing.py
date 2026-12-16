"""Round 5 (2026-12-12): keeping two characters from passing through each other, worked out with no Blender in it so
it can be tested alone. render.py's separate_characters() does the Blender part: it finds the parts that cross and
moves the characters by what these say.

The 2026-12-12 run's check stopped the render on two knights passing through each other in four shots (an
over-the-shoulder, a wide, a high and a low angle). Each stood where its shot put it, a sword or a shield or an arm
reaching across into the other. Now each overlap moves them apart along the line between them, a little past touching.

Run: python3 tests/spacing_test.py
"""
import math

MARGIN = 0.15  # world units past touching (about 5 cm): the check counts any overlap at all
MOST = 6.0  # never move anyone more than this in one shot (about 2 m): past that, it's the shot that's wrong
ROUNDS = 4


def apart_dir(hip_a, hip_b, facing_a=0.0):
    """The flat (x, y) direction from A to B. When they stand on the same spot, A's own right (rz facing_a)."""
    dx, dy = hip_b[0] - hip_a[0], hip_b[1] - hip_a[1]
    L = math.hypot(dx, dy)
    if L < 1e-4:
        return (math.cos(facing_a), math.sin(facing_a))
    return (dx / L, dy / L)


def overlap_depth(d, pts_a, pts_b, margin=MARGIN):
    """How far B has to move away from A along d (and A the other way, together) so the crossing parts clear:
    the furthest of A's crossing points along d, past the nearest of B's, plus the margin. 0 if nothing crosses."""
    if not pts_a or not pts_b:
        return 0.0
    a_far = max(p[0] * d[0] + p[1] * d[1] for p in pts_a)
    b_near = min(p[0] * d[0] + p[1] * d[1] for p in pts_b)
    return max(0.0, a_far - b_near + margin)


def split(depth, a_moves, b_moves):
    """(A's share, B's share) of a push. Someone seated or lying stays put and the other takes all of it; when
    neither can move, nobody does."""
    if a_moves and b_moves:
        return depth / 2, depth / 2
    if a_moves:
        return depth, 0.0
    if b_moves:
        return 0.0, depth
    return 0.0, 0.0


def clamp_room(x, y, room, clearance):
    """Keep a standing character inside the room, the way render.py's per-frame clamp does: room is
    (origin x, origin y, half width, back wall y measured from the origin)."""
    ox, oy, w, y_back = room
    y = max(y, oy + y_back + clearance)
    x = max(ox - w + clearance, min(ox + w - clearance, x))
    return x, y


def add_shift(total, d, amount):
    """Add amount along d to a running (x, y) shift, keeping the whole shift within MOST."""
    x, y = total[0] + d[0] * amount, total[1] + d[1] * amount
    L = math.hypot(x, y)
    if L > MOST:
        x, y = x * MOST / L, y * MOST / L
    return (x, y)
