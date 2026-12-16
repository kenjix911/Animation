"""Hair, beards and hats that fit the head they sit on (owner, 2026-11-30: "the hair and beard look like blocks
attached to their face... the hat looks like a stick and a triangle").

Hair, beards, caps, hoods and helmets are cut from the character's own head surface and pushed out a little, so
they hug the head's real shape with a hairline and a jaw line. Hats with a shape of their own (a mitre, a crown, a
top hat, a wizard hat) are lofted solids built around the head's outline. Everything is smooth-shaded with soft
edges; the caller attaches the pieces to the head bone."""

import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Vector, geometry, noise

from common import material, rgb, _bump, _coords, _ramp


# ----------------------------------------------------------------------------- materials

def hair_mat(name, color):
    """Hair: fine strands (vertical waves), a soft sheen and a little colour variation."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = material(name, color, 0.5)
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Sheen Weight"].default_value = 0.35
    b.inputs["Coat Weight"].default_value = 0.15
    vec = _coords(nt, (60.0, 60.0, 3.0))  # stretched along the height: fine strands running down
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 1.0
    nz.inputs["Detail"].default_value = 6.0
    nz.inputs["Distortion"].default_value = 0.6
    nt.links.new(vec, nz.inputs["Vector"])
    # (owner's character pass, 2026-12-04: the strands read, darker between the locks, lighter where light catches)
    nt.links.new(_ramp(nt, nz.outputs["Fac"], _shade(color, 0.62), _shade(color, 1.12), (0.28, 0.72)), b.inputs["Base Color"])
    nt.links.new(_bump(nt, nz.outputs["Fac"], 0.3, 0.004), b.inputs["Normal"])
    return m


def cloth_mat(name, color, rough=0.75):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = material(name, color, rough)
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Sheen Weight"].default_value = 0.45
    b.inputs["Specular IOR Level"].default_value = 0.2
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 60.0
    nt.links.new(_coords(nt), nz.inputs["Vector"])
    nt.links.new(_bump(nt, nz.outputs["Fac"], 0.06, 0.005), b.inputs["Normal"])
    return m


def gold_mat(name, color="#D4AF37"):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = material(name, color, 0.25, metallic=1.0)
    return m


def _shade(hex_color, f):
    h = hex_color.lstrip("#")
    c = [int(h[i:i + 2], 16) for i in (0, 2, 4)]
    c = [max(0, min(255, int(v * f if f < 1 else v + (255 - v) * (f - 1)))) for v in c]
    return "#%02X%02X%02X" % tuple(c)


# ----------------------------------------------------------------------------- shape tools

class Frame:
    """The head's box and helpers: zf = height fraction (0 chin .. 1 crown), front(n) = 1 facing forward .. 0 back."""

    def __init__(self, lo, hi):
        self.lo, self.hi = lo, hi
        self.w, self.d, self.h = hi.x - lo.x, hi.y - lo.y, hi.z - lo.z
        self.cx, self.cy = (lo.x + hi.x) / 2, (lo.y + hi.y) / 2

    def zf(self, p):
        return (p.z - self.lo.z) / self.h

    def xr(self, p):
        return (p.x - self.cx) / self.w

    @staticmethod
    def front(n):
        l = math.hypot(n.x, n.y)
        return 0.5 if l < 1e-4 else (1 + n.y / l) / 2


def _finish(name, col, mat, bm, thick=0.0, smooth_levels=1, offset=-1.0):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = True
    if thick > 0:
        s = ob.modifiers.new("thick", "SOLIDIFY")
        s.thickness, s.offset, s.use_even_offset = thick, offset, True
    if smooth_levels:
        sub = ob.modifiers.new("soft", "SUBSURF")
        sub.levels = sub.render_levels = smooth_levels
    return ob


def head_shell(name, head, col, mat, keep, push, thick, gap=0.012, shape=None, levels=1):
    """A piece cut from the head's own surface: faces where keep(F, centre, normal) is true, pushed out along the
    surface by gap + push(F, point, normal), then given thickness toward the head (never into it)."""
    dg = bpy.context.evaluated_depsgraph_get()
    ev = head.evaluated_get(dg)
    me = ev.to_mesh()
    bm = bmesh.new()
    bm.from_mesh(me)
    ev.to_mesh_clear()
    bm.transform(head.matrix_world)
    bm.normal_update()
    xs = [v.co for v in bm.verts]
    F = Frame(Vector((min(p.x for p in xs), min(p.y for p in xs), min(p.z for p in xs))),
              Vector((max(p.x for p in xs), max(p.y for p in xs), max(p.z for p in xs))))
    kill = [f for f in bm.faces if not keep(F, f.calc_center_median(), f.normal)]
    bmesh.ops.delete(bm, geom=kill, context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    if not bm.faces:
        bm.free()
        return None
    bm.normal_update()
    moved = [(v, v.normal.copy(), v.co.copy()) for v in bm.verts]
    for v, n, p in moved:
        v.co = p + n * (gap + (push(F, p, n) if callable(push) else push))
    if shape:
        shape(F, bm)
    return _finish(name, col, mat, bm, thick, levels)


def loft(name, col, mat, rings, cap_top=True, cap_bottom=True, levels=1):
    """A solid through rings of points (each ring the same count, bottom to top)."""
    bm = bmesh.new()
    loops = [[bm.verts.new(p) for p in ring] for ring in rings]
    n = len(rings[0])
    for a, b in zip(loops, loops[1:]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    if cap_bottom:
        bm.faces.new(list(reversed(loops[0])))
    if cap_top:
        bm.faces.new(loops[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return _finish(name, col, mat, bm, 0.0, levels)


def superellipse(cx, cy, z, rx, ry, n=24, ex=0.6, ey=0.8, rot=0.0):
    out = []
    for i in range(n):
        t = i / n * math.tau + rot
        c, s = math.cos(t), math.sin(t)
        out.append(Vector((cx + rx * math.copysign(abs(c) ** ex, c), cy + ry * math.copysign(abs(s) ** ey, s), z)))
    return out


def tube(name, col, mat, path, radii, sides=12, levels=1):
    """A round tube along a path of points with a radius per point (closed ends)."""
    rings = []
    for i, p in enumerate(path):
        d = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        a = d.orthogonal().normalized()
        b = d.cross(a).normalized()
        rings.append([p + (a * math.cos(t) + b * math.sin(t)) * radii[i] for t in (k / sides * math.tau for k in range(sides))])
    return loft(name, col, mat, rings, levels=levels)


def ribbon(name, col, mat, path, width, thick, side=Vector((1, 0, 0))):
    """A flat strip along a path (lappets, bands)."""
    bm = bmesh.new()
    rows = []
    for p in path:
        rows.append([bm.verts.new(p - side * width / 2), bm.verts.new(p + side * width / 2)])
    for a, b in zip(rows, rows[1:]):
        bm.faces.new((a[0], a[1], b[1], b[0]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return _finish(name, col, mat, bm, thick, 1, offset=0.0)


def brim(name, col, mat, cx, cy, z, rx_in, ry_in, rx_out, ry_out, curl=0.0, front=0.0, thick=0.04, n=32):
    """A hat brim: a flat ring around the crown, edges curling up by curl, pulled forward by front."""
    bm = bmesh.new()
    inner = superellipse(cx, cy, z, rx_in, ry_in, n, 0.9, 0.9)
    outer = []
    for i, p in enumerate(superellipse(cx, cy, z, rx_out, ry_out, n, 0.95, 0.95)):
        side = abs(math.cos(i / n * math.tau))  # sides curl, front and back stay flat
        q = p.copy()
        q.z += curl * side ** 2
        if q.y > cy:
            q.y += front * ((q.y - cy) / ry_out)
        outer.append(q)
    vi = [bm.verts.new(p) for p in inner]
    vo = [bm.verts.new(p) for p in outer]
    for i in range(n):
        bm.faces.new((vi[i], vi[(i + 1) % n], vo[(i + 1) % n], vo[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return _finish(name, col, mat, bm, thick, 1, offset=0.0)


# ----------------------------------------------------------------------------- hair

def _hairline(style, F, c, n, cut=None):
    f = F.front(n)
    zf = F.zf(c)
    if cut is not None and zf > cut:
        return False  # under a hat
    if n.z > 0.72 and style not in ("mohawk", "bald-ring"):
        return True  # the top of the head
    if style == "mohawk":
        return abs(F.xr(c)) < 0.11 and zf > 0.45 and not (f > 0.85 and zf < 0.84)
    if style == "bald-ring":
        return 0.30 < zf < 0.64 and f < 0.72
    back, frontline = {"long": (0.0, 0.83), "curly": (0.30, 0.80), "ponytail": (0.30, 0.82)}.get(style, (0.36, 0.81))
    line = back + (frontline - back) * f ** 1.6
    if f > 0.6:  # a hand-drawn, slightly uneven fringe instead of a ruler-straight cut
        line += 0.025 * math.sin(F.xr(c) * math.pi * 6.0) * (f - 0.6) / 0.4
    if style == "swoop" and f > 0.55 and F.xr(c) < 0.05:
        line -= 0.09 * (f - 0.55) / 0.45  # a fringe swept down over one side of the forehead
    return zf > line


def hair(cid, style, color, head, col, cut=None):
    """The hair as one smooth piece hugging the head, plus extras (spikes, a bun, a ponytail, curls).
    cut: under a hat the hair stops at this height (fraction of the head) so it never pokes through."""
    m = hair_mat(f"{cid}_hair", color)
    out = []

    def push(F, p, n):
        base = F.h * (0.045 + 0.03 * max(n.z, 0.0))
        if n.z > 0.3:  # a rounded crown instead of the head's flat top
            r = min(1.0, math.hypot((p.x - F.cx) / (F.w / 2), (p.y - F.cy) / (F.d / 2)))
            base += F.h * 0.09 * (1 - r * r) * min(1.0, (n.z - 0.3) / 0.5)
        if style == "curly":
            base += F.h * 0.035 * (0.5 + 0.5 * noise.noise(p * 5.0))
        if style == "swoop" and F.front(n) > 0.6 and F.xr(p) < 0.1:
            base += F.h * 0.03
        if style == "mohawk":
            base = F.h * (0.08 + 0.2 * max(n.z, 0.0))
        return base

    def drape(F, bm):  # long hair falls past the jaw to the shoulders at the back and sides
        if style != "long":
            return
        for v in bm.verts:
            f = Frame.front(v.normal)
            zf = F.zf(v.co)
            if f < 0.62 and zf < 0.5:
                k = (0.5 - zf) * (1 - f / 0.62)
                v.co.z -= k * F.h * 1.7
                hn = Vector((v.normal.x, v.normal.y, 0.0))
                if hn.length > 1e-4:
                    v.co += hn.normalized() * k * F.h * 0.18

    shell = head_shell(f"{cid}_hair_cap", head, col, m, lambda F, c, n: _hairline(style, F, c, n, cut), push, thick=0.035, shape=drape)
    if shell:
        out.append(shell)
    lo, hi = _bounds(head)
    F = Frame(lo, hi)
    top = hi.z + F.h * 0.1
    if cut is not None:
        return out  # spikes, buns and ponytails stay under the hat
    if style == "spiky":
        for i in range(7):
            a = -0.5 + i / 6.0
            base = Vector((F.cx + a * F.w * 0.62, F.cy + (0.18 - abs(a) * 0.2) * F.d, top - F.h * 0.05 - abs(a) * F.h * 0.12))
            tip = base + Vector((a * F.w * 0.25, F.d * 0.14, F.h * (0.32 - abs(a) * 0.1)))
            out.append(tube(f"{cid}_hair_spike{i}", col, m, [base, base.lerp(tip, 0.55), tip], [F.h * 0.13, F.h * 0.08, F.h * 0.01], sides=8))
    elif style == "bun":
        c = Vector((F.cx, F.cy - F.d * 0.22, top + F.h * 0.12))
        out.append(tube(f"{cid}_hair_bun", col, m, [c - Vector((0, 0, F.h * 0.18)), c, c + Vector((0, 0, F.h * 0.16))], [F.h * 0.14, F.h * 0.24, F.h * 0.08], sides=14))
    elif style == "ponytail":
        p0 = Vector((F.cx, lo.y - F.h * 0.02, lo.z + F.h * 0.72))
        path = [p0, p0 + Vector((0, -F.h * 0.22, -F.h * 0.15)), p0 + Vector((0, -F.h * 0.32, -F.h * 0.55)), p0 + Vector((0, -F.h * 0.3, -F.h * 0.95))]
        out.append(tube(f"{cid}_hair_tail", col, m, path, [F.h * 0.12, F.h * 0.15, F.h * 0.12, F.h * 0.03], sides=12))
        out.append(tube(f"{cid}_hair_tie", col, material(f"{cid}_hair_tie_m", "#C0392B", 0.5), [p0 + Vector((0, -F.h * 0.12, -F.h * 0.06)), p0 + Vector((0, -F.h * 0.2, -F.h * 0.12))], [F.h * 0.13, F.h * 0.13], sides=12))
    return out


# ----------------------------------------------------------------------------- the mouth on each face

_FEATURES = {}


def face_features(path, grid=80):
    """Where the mouth and eyes are in a face picture (owner, 2026-11-30: "the mouths were cut off by the beard or
    mustache"). The picture's drawn marks are grouped into blobs; blobs below the middle of all marks are the mouth.
    Returns ((u0, v0, u1, v1) of the mouth, v of the lowest eye mark), v measured up from the bottom, or None."""
    if path in _FEATURES:
        return _FEATURES[path]
    out = None
    try:
        im = bpy.data.images.load(path, check_existing=True)
        w, h = im.size
        px = np.empty(w * h * 4, dtype=np.float32)
        im.pixels.foreach_get(px)
        px = px.reshape(h, w, 4)
        sy, sx = max(1, h // grid), max(1, w // grid)
        a = px[: (h // sy) * sy, : (w // sx) * sx, 3].reshape(h // sy, sy, w // sx, sx).max(axis=(1, 3)) > 0.4
        H, W = a.shape
        seen = np.zeros_like(a, dtype=bool)
        blobs = []
        for y0 in range(H):
            for x0 in range(W):
                if not a[y0, x0] or seen[y0, x0]:
                    continue
                stack, pts = [(y0, x0)], []
                seen[y0, x0] = True
                while stack:
                    y, x = stack.pop()
                    pts.append((y, x))
                    for dy in (-1, 0, 1):
                        for dx in (-1, 0, 1):
                            yy, xx = y + dy, x + dx
                            if 0 <= yy < H and 0 <= xx < W and a[yy, xx] and not seen[yy, xx]:
                                seen[yy, xx] = True
                                stack.append((yy, xx))
                if len(pts) >= 3:
                    ys, xs = [q[0] for q in pts], [q[1] for q in pts]
                    blobs.append((min(xs) / W, min(ys) / H, (max(xs) + 1) / W, (max(ys) + 1) / H, sum(ys) / len(ys) / H))
        if blobs:
            mid = (min(b[1] for b in blobs) + max(b[3] for b in blobs)) / 2
            low = [b for b in blobs if b[4] < mid]
            high = [b for b in blobs if b[4] >= mid]
            if low:
                out = ((min(b[0] for b in low), min(b[1] for b in low), max(b[2] for b in low), max(b[3] for b in low)),
                       min((b[1] for b in high), default=1.0))
    except Exception as e:  # a missing or odd picture just means no mouth-aware fitting
        print(f"WARN face_features {os.path.basename(path)}: {e}", flush=True)
    _FEATURES[path] = out
    return out


def mouth_zone(head, face_paths):
    """Where every face of this character draws its mouth, on the head itself, from the head's "Face" UVs. Returns
    {"box": (zf_lo, zf_hi, xr_lo, xr_hi, eye_zf) in the head Frame's fractions, "uv": (u0, v0, u1, v1), "eye_v",
    "at": uv -> (point, outward normal) on the head surface, "h": head height}, or None when unknown."""
    feats = [f for f in (face_features(p) for p in face_paths) if f]
    if not feats:
        return None
    u0, v0 = min(f[0][0] for f in feats), min(f[0][1] for f in feats)
    u1, v1 = max(f[0][2] for f in feats), max(f[0][3] for f in feats)
    eye_v = min(f[1] for f in feats)
    dg = bpy.context.evaluated_depsgraph_get()
    ev = head.evaluated_get(dg)
    me = ev.to_mesh()
    try:
        uvl = me.uv_layers.get("Face")
        if not uvl:
            return None
        me.calc_loop_triangles()
        mw = head.matrix_world
        xs = [mw @ v.co for v in me.vertices]
        F = Frame(Vector((min(p.x for p in xs), min(p.y for p in xs), min(p.z for p in xs))),
                  Vector((max(p.x for p in xs), max(p.y for p in xs), max(p.z for p in xs))))
        tris = []
        for lt in me.loop_triangles:
            uv = [uvl.data[li].uv.copy() for li in lt.loops]
            pw = [mw @ me.vertices[vi].co for vi in lt.vertices]
            n = (pw[1] - pw[0]).cross(pw[2] - pw[0])
            area = abs((uv[1] - uv[0]).cross(uv[2] - uv[0]))
            if area > 1e-9 and n.length > 1e-9:  # parts of the head outside the face picture have collapsed UVs
                n = n.normalized()
                if Frame.front(n) < 0.5:  # the face looks forward: make the normal point out of the head
                    n = -n
                tris.append((uv, pw, Frame.front(n), n))

        def where(u, v):
            best = None
            for uv, pw, f, n in tris:
                if geometry.intersect_point_tri_2d(Vector((u, v)), uv[0], uv[1], uv[2]) and (best is None or f > best[2]):
                    p = geometry.barycentric_transform(Vector((u, v, 0)), uv[0].to_3d(), uv[1].to_3d(), uv[2].to_3d(), *pw)
                    if all(math.isfinite(c) for c in p):
                        best = (p, n, f)
            return best

        def at(u, v):
            b = where(u, v)
            return b[0] if b else None

        us = [u0 + (u1 - u0) * k / 6 for k in range(7)]
        lo = [p for p in (at(u, v0) for u in us) if p]
        hi = [p for p in (at(u, v1) for u in us) if p]
        eye = [p for p in (at(u, eye_v) for u in (0.3, 0.5, 0.7)) if p]
        if not lo or not hi:
            return None
        side = [p for p in (at(u, (v0 + v1) / 2) for u in (u0, u1)) if p] + lo + hi
        box = (min(F.zf(p) for p in lo), max(F.zf(p) for p in hi), min(F.xr(p) for p in side), max(F.xr(p) for p in side),
               min((F.zf(p) for p in eye), default=0.62))
        edge = [p for p in (at(u, 0.03) for u in (0.3, 0.5, 0.7)) if p]  # the bottom edge of the face picture
        return {"box": box, "uv": (u0, v0, u1, v1), "eye_v": eye_v, "h": F.h, "faces": [face_features(p) for p in face_paths],
                "edge_zf": min((F.zf(p) for p in edge), default=0.1),
                "at": lambda u, v: (lambda b: (b[0], b[1]) if b else None)(where(u, v))}
    finally:
        ev.to_mesh_clear()


# ----------------------------------------------------------------------------- beards

def beard(cid, style, color, head, col, mouth=None):
    """A beard that follows the jaw (full, short, long, goatee) and a mustache, cut from the head's surface.
    mouth (from mouth_zone): the beard leaves a clear gap around every mouth this character's faces draw, and the
    mustache sits just above it, below the eyes."""
    m = hair_mat(f"{cid}_beard", color)
    out = []
    amount = {"short": 0.03, "full": 0.05, "long": 0.055, "goatee": 0.045}.get(style, 0.0)
    # the mouth's box (with a margin) on the head; without face info, the average Roblox face
    mz0, mz1, mx0, mx1, eye = mouth["box"] if mouth else (0.2, 0.42, -0.2, 0.2, 0.62)
    gap_z, gap_x = 0.035, 0.05

    def over_mouth(F, c, n):
        return F.front(n) > 0.45 and mz0 - gap_z < F.zf(c) < mz1 + gap_z and mx0 - gap_x < F.xr(c) < mx1 + gap_x

    def jaw(F, c, n):
        f, zf, xr = F.front(n), F.zf(c), F.xr(c)
        if over_mouth(F, c, n):
            return False
        if style == "goatee":
            return f > 0.62 and zf < min(0.26, mz0 - gap_z) and abs(xr) < 0.2
        chin = zf < (max(0.27, mz0 - gap_z) if f > 0.75 else 0.34) and f > 0.18
        sideburn = 0.22 < f < 0.68 and zf < 0.6
        return chin or sideburn

    def push(F, p, n):
        return F.h * amount * (0.85 + 0.3 * noise.noise(p * 6.0))

    def hang(F, bm):  # a long beard hangs below the chin, from the beard's own top edge so it stays joined to it
        if style != "long":
            return
        # with face info the chin piece covers the front down to the face's bottom edge: hang from exactly there
        start = max(0.03, min(0.22, mouth["edge_zf"])) if mouth else 0.22
        for v in bm.verts:
            zf = F.zf(v.co)
            if zf < start and Frame.front(v.normal) > 0.45:
                k = (start - zf) / start * 0.22
                v.co.z -= k * F.h * 1.9
                v.co.y += k * F.h * 0.25

    if amount:
        b = head_shell(f"{cid}_beard_jaw", head, col, m, jaw, push, thick=0.03, shape=hang)
        if b:
            out.append(b)
        if mouth and style != "goatee":
            fill = _chin_fill(cid, col, m, mouth, amount)
            if fill:
                out.append(fill)
    if style in ("mustache", "full", "long", "goatee"):
        mu = _mustache(cid, col, m, mouth) if mouth else None
        if mu is None:  # no face info: the old fixed band
            def lip(F, c, n):
                return F.front(n) > 0.8 and abs(F.xr(c)) < 0.25 and 0.40 < F.zf(c) < 0.47

            def droop(F, bm):
                for v in bm.verts:
                    v.co.z -= max(0.0, abs(F.xr(v.co)) - 0.1) * F.h * 0.5

            mu = head_shell(f"{cid}_beard_mustache", head, col, m, lip, lambda F, p, n: F.h * 0.035, thick=0.025, shape=droop)
        if mu:
            out.append(mu)
    return out


def _shape_keyed(name, col, mat, grids, nu, nv, thick=0.0):
    """A grid surface with one shape key per face ("face_<atlas index>"); grids[k] = points for face k (None: as the
    first). Avatar.key_face switches the keys with the face."""
    base = next((g for g in grids if g), None)
    if base is None:
        return None
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in base]
    for j in range(nv):
        for i in range(nu):
            a = j * (nu + 1) + i
            bm.faces.new((vs[a], vs[a + 1], vs[a + nu + 2], vs[a + nu + 1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    ob = _finish(name, col, mat, bm, thick=thick, smooth_levels=1)
    ob.shape_key_add(name="Basis", from_mix=False)
    for k, g in enumerate(grids):
        kb = ob.shape_key_add(name=f"face_{k}", from_mix=False)
        for vi, p in enumerate(g or base):
            kb.data[vi].co = p
        kb.value = 1.0 if k == 0 else 0.0
    return ob


def _chin_fill(cid, col, mat, mouth, amount):
    """The beard between the jaw piece and the mouth being shown (owner, 2026-11-30: "the beard isn't connected to the
    chin"). The jaw piece leaves room for the biggest mouth of all this character's faces; this U-shaped patch fills
    the rest for each face (one shape key per face): under the mouth up to just below the lip, and beside the mouth
    corners up to the top of that room. It lies a little under the jaw piece, so the two never fight."""
    at, h = mouth["at"], mouth["h"]
    feats = mouth["faces"]
    U0, V0, U1, V1 = mouth["uv"]
    g = 0.03
    left, right = max(0.02, U0 - g - 0.06), min(0.98, U1 + g + 0.06)
    # down to the bottom edge of the face, where the jaw piece (and a long beard's hang) takes over: the head's front is
    # a few big faces, so the jaw piece can't keep any of the front below the mouth
    bottom, side_top = 0.015, min(0.98, V1 + g + 0.02)
    nu, nv = 24, 5

    def grid_for(feat):
        (u0, v0, u1, v1), _eye = feat
        lo_c, hi_c = u0 - g, u1 + g
        pts = []
        for j in range(nv + 1):
            for i in range(nu + 1):
                u = left + (right - left) * i / nu
                # how far outside the mouth's corners (0 under the mouth, 1 well beside it)
                out = min(1.0, max(0.0, max(lo_c - u, u - hi_c) / 0.035))
                top = (v0 - g) * (1 - out) + side_top * out
                top = max(top, bottom + 0.002)
                v = bottom + (top - bottom) * j / nv
                hit = at(u, v)
                for dv in (0.01, 0.02, 0.04, 0.07, 0.1):  # the face picture may not reach this low at the corners
                    if hit is not None:
                        break
                    hit = at(u, min(v + dv, top))
                if hit is None:
                    return None
                p, n = hit
                pts.append(p + n * (0.012 + h * amount * (0.3 + 0.05 * noise.noise(Vector((u, v, 1.0)) * 20))))
        return pts

    grids = [grid_for(f) if f else None for f in feats]
    return _shape_keyed(f"{cid}_beard_chin", col, mat, grids, nu, nv)


def _mustache(cid, col, mat, mouth):
    """A mustache drawn in the face picture's own coordinates and laid onto the head, just above the mouth and below
    the eyes, its tips drooping beside the mouth's corners, never over it. Mouths sit at different heights in each
    expression, so the mustache has one shape key per face ("face_<atlas index>"): Avatar.key_face moves it with the
    face, and it always sits right above the mouth being shown. Works however coarse the head mesh is."""
    at, h = mouth["at"], mouth["h"]
    feats = mouth["faces"]
    base_feat = next((f for f in feats if f), None)
    if base_feat is None:
        return None
    nu, nv = 28, 4

    def grid_for(feat):
        (u0, v0, u1, v1), eye_v = feat
        gap = 0.02
        t = max(0.024, min(0.065, eye_v - v1 - 2 * gap))  # thickness: whatever room the eyes leave
        base = v1 + gap
        half = min(0.3, max(0.19, max(abs(u0 - 0.5), abs(u1 - 0.5)) + 0.07))
        corner = min(max(abs(u0 - 0.5), abs(u1 - 0.5)) + 0.025, half - 0.04)
        pts = []
        for j in range(nv + 1):
            for i in range(nu + 1):
                x = -1 + 2 * i / nu
                u = 0.5 + x * half
                beyond = max(0.0, abs(u - 0.5) - corner)  # past the mouth's corner: the tip droops down beside it
                taper = 1.0 - 0.8 * max(0.0, abs(x) - 0.3) / 0.7
                v = base + t * taper * j / nv - beyond * 1.2
                hit = at(u, v)
                if hit is None:
                    return None
                p, n = hit
                bulge = h * (0.022 + 0.018 * taper * math.sin(math.pi * j / nv) + 0.006 * noise.noise(Vector((x, j / nv, 0)) * 4))
                pts.append(p + n * (0.012 + bulge))
        return pts

    if grid_for(base_feat) is None:
        return None
    return _shape_keyed(f"{cid}_beard_mustache", col, mat, [grid_for(f) if f else None for f in feats], nu, nv, thick=0.022)


# ----------------------------------------------------------------------------- hats

def _bounds(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    pts = [ev.matrix_world @ v.co for v in me.vertices]
    ev.to_mesh_clear()
    return (Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))),
            Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts))))


def headwear(cid, kind, color, trim, head, col, pad=0.0):
    """pad: extra room (fraction of the head) when hair stays under the hat, so the hat sits over it."""
    lo, hi = _bounds(head)
    F = Frame(lo, hi)
    cx, cy, w, d, h = F.cx, F.cy, F.w, F.d, F.h
    if pad:  # every hat measures from the hair's outline instead of the bare head
        lo, hi = lo - Vector((w * pad, d * pad, 0)), hi + Vector((w * pad, d * pad, h * pad * 1.4))
        F = Frame(lo, hi)
        cx, cy, w, d, h = F.cx, F.cy, F.w, F.d, F.h
    m = cloth_mat(f"{cid}_hat", color)
    g = gold_mat(f"{cid}_hat_gold", trim or "#D4AF37") if (trim is None or trim.upper() in ("#D4AF37", "#E8C547", "#C9A227")) else cloth_mat(f"{cid}_hat_trim", trim)
    out = []

    def band(name, z0, z1, mat_, push_=0.03, thick=0.04):
        sh = head_shell(f"{cid}_hat_{name}", head, col, mat_, lambda F_, c, n: z0 < F_.zf(c) < z1 and abs(n.z) < 0.8, lambda F_, p, n: F_.h * (push_ + pad), thick)
        if sh:
            out.append(sh)

    def cap(name, z0, mat_, push_, thick, open_face=False):
        def keep(F_, c, n):
            if open_face and F_.front(n) > 0.7 and F_.zf(c) < 0.86:
                return False
            return F_.zf(c) > z0 or n.z > 0.7
        sh = head_shell(f"{cid}_hat_{name}", head, col, mat_, keep, lambda F_, p, n: F_.h * (push_ + pad * (1.0 + max(n.z, 0.0))), thick)
        if sh:
            out.append(sh)
        return sh

    if kind == "mitre":
        # two shield-shaped panels rising to a peak, the lappets behind, gold bands (a papal mitre)
        base_z = lo.z + h * 0.8
        rx0, ry0 = w * 0.56, d * 0.56
        H = h * 1.35
        rings = []
        for k in range(14):
            t = k / 13
            wf = (1 - 0.06 * t) if t < 0.5 else 0.94 * max(0.0, math.cos((t - 0.5) / 0.5 * math.pi / 2)) ** 0.75
            df = 1 - 0.72 * t
            rings.append(superellipse(cx, cy, base_z + H * t, max(rx0 * wf, w * 0.015), max(ry0 * df, d * 0.03), 28, 0.55, 0.85))
        out.append(loft(f"{cid}_hat_mitre", col, m, rings))
        out.append(loft(f"{cid}_hat_band", col, g, [superellipse(cx, cy, base_z - h * 0.02 + k * h * 0.14, rx0 * 1.025, ry0 * 1.03, 28, 0.55, 0.85) for k in range(2)]))
        # the gold band up the front, following the panel
        path = []
        for k in range(12):
            t = k / 11 * 0.93
            df = 1 - 0.72 * t
            path.append(Vector((cx, cy + ry0 * df + 0.012, base_z + H * t)))
        out.append(ribbon(f"{cid}_hat_orphrey", col, g, path, w * 0.16, 0.015))
        for s in (-1, 1):  # the lappets: two ribbons hanging down the back
            p0 = Vector((cx + s * w * 0.2, cy - ry0 * 0.98, base_z + h * 0.04))
            lp = [p0, p0 + Vector((0, -d * 0.05, -h * 0.35)), p0 + Vector((s * w * 0.03, -d * 0.08, -h * 0.85))]
            out.append(ribbon(f"{cid}_hat_lappet{s}", col, m, lp, w * 0.15, 0.02))
            out.append(ribbon(f"{cid}_hat_fringe{s}", col, g, [lp[-1] + Vector((0, 0, h * 0.02)), lp[-1] + Vector((0, 0, -h * 0.06))], w * 0.16, 0.025))
    elif kind == "crown":
        velvet = cloth_mat(f"{cid}_hat_velvet", trim if trim and trim.upper() not in ("#D4AF37",) else "#8E1F2E")
        cap("velvet", 0.86, velvet, 0.05, 0.03)
        band("ring", 0.74, 0.95, gold_mat(f"{cid}_crown_gold", color if color.upper() != "#FFFFFF" else "#D4AF37"), 0.07, 0.06)
        gm = gold_mat(f"{cid}_crown_gold", color if color.upper() != "#FFFFFF" else "#D4AF37")
        for i in range(8):
            a = i / 8 * math.tau
            px, py = cx + math.cos(a) * w * 0.55, cy + math.sin(a) * d * 0.55
            out.append(tube(f"{cid}_hat_point{i}", col, gm, [Vector((px, py, lo.z + h * 0.92)), Vector((px, py, lo.z + h * 1.12)), Vector((px, py, lo.z + h * 1.22))],
                            [w * 0.07, w * 0.05, w * 0.005], sides=8))
            out.append(tube(f"{cid}_hat_pearl{i}", col, material(f"{cid}_pearl", "#F6F2EA", 0.25), [Vector((px, py, lo.z + h * 1.2)), Vector((px, py, lo.z + h * 1.27))], [w * 0.04, w * 0.04], sides=10))
        out.append(tube(f"{cid}_hat_gem", col, material(f"{cid}_gem", "#C0182E", 0.15), [Vector((cx, hi.y + 0.03, lo.z + h * 0.84)), Vector((cx, hi.y + 0.09, lo.z + h * 0.84))], [w * 0.08, w * 0.06], sides=12))
    elif kind in ("top-hat", "chef-hat", "wizard-hat", "party-hat"):
        base_z = lo.z + h * 0.82
        rx0, ry0 = w * 0.54, d * 0.54
        if kind == "top-hat":
            out.append(loft(f"{cid}_hat_crown", col, m, [superellipse(cx, cy, base_z + h * 0.9 * t, rx0 * (0.92 + 0.08 * t), ry0 * (0.92 + 0.08 * t), 28, 0.9, 0.9) for t in (0, 0.5, 1.0)]))
            out.append(loft(f"{cid}_hat_ribbon", col, g, [superellipse(cx, cy, base_z + h * z, rx0 * 0.95, ry0 * 0.95, 28, 0.9, 0.9) for z in (0.04, 0.2)]))
            out.append(brim(f"{cid}_hat_brim", col, m, cx, cy, base_z, rx0 * 0.9, ry0 * 0.9, rx0 * 1.55, ry0 * 1.5, curl=h * 0.12))
        elif kind == "chef-hat":
            band("band", 0.66, 0.9, m, 0.05, 0.05)
            rings = [superellipse(cx, cy, base_z + h * (0.0 + 0.6 * t), rx0 * (1.0 + 0.35 * math.sin(t * math.pi)), ry0 * (1.0 + 0.35 * math.sin(t * math.pi)), 24, 0.9, 0.9) for t in (0, 0.25, 0.5, 0.75, 0.92)]
            out.append(loft(f"{cid}_hat_puff", col, m, rings))
        elif kind == "wizard-hat":
            rings = []
            for k in range(10):
                t = k / 9
                r = (1 - t) ** 1.1
                bend = Vector((0, -d * 0.35 * t ** 3, 0))
                rings.append([p + bend for p in superellipse(cx, cy, base_z + h * 1.5 * t, max(rx0 * r, 0.01), max(ry0 * r, 0.01), 20, 0.9, 0.9)])
            out.append(loft(f"{cid}_hat_cone", col, m, rings))
            out.append(loft(f"{cid}_hat_band", col, g, [superellipse(cx, cy, base_z + h * z, rx0 * 0.99, ry0 * 0.99, 20, 0.9, 0.9) for z in (0.02, 0.16)]))
            out.append(brim(f"{cid}_hat_brim", col, m, cx, cy, base_z, rx0 * 0.9, ry0 * 0.9, rx0 * 1.9, ry0 * 1.9, curl=-h * 0.05))
        else:
            rings = [superellipse(cx, cy, base_z + h * 0.9 * t, max(rx0 * 0.62 * (1 - t), 0.01), max(ry0 * 0.62 * (1 - t), 0.01), 20, 0.9, 0.9) for t in (0, 0.5, 1.0)]
            out.append(loft(f"{cid}_hat_cone", col, m, rings))
            out.append(tube(f"{cid}_hat_pom", col, g, [Vector((cx, cy, base_z + h * 0.88)), Vector((cx, cy, base_z + h * 1.02))], [w * 0.1, w * 0.06], sides=12))
    elif kind == "cap":
        cap("dome", 0.7, m, 0.05, 0.035)
        out.append(brim(f"{cid}_hat_brim", col, m, cx, cy + d * 0.25, lo.z + h * 0.76, w * 0.3, d * 0.3, w * 0.48, d * 0.62, front=d * 0.15, thick=0.035))
        out.append(tube(f"{cid}_hat_button", col, m, [Vector((cx, cy, hi.z + h * 0.04)), Vector((cx, cy, hi.z + h * 0.09))], [w * 0.06, w * 0.04], sides=10))
    elif kind == "beanie":
        cap("knit", 0.58, m, 0.065, 0.04)
        band("cuff", 0.56, 0.7, cloth_mat(f"{cid}_hat_cuff", _shade(color, 0.85)), 0.1, 0.05)
    elif kind == "skullcap":
        def keep(F_, c, n):
            return n.z > 0.55 and F_.front(n) < 0.8 or F_.zf(c) > 0.97
        sh = head_shell(f"{cid}_hat_skullcap", head, col, m, keep, lambda F_, p, n: F_.h * (0.02 + pad * 1.6), 0.02)
        if sh:
            out.append(sh)
    elif kind in ("hood", "veil"):
        cap("hood", 0.12 if kind == "hood" else 0.0, m, 0.1 if kind == "hood" else 0.06, 0.05, open_face=True)
        if kind == "veil":
            out.append(ribbon(f"{cid}_hat_drape", col, m, [Vector((cx, lo.y - 0.02, lo.z + h * 0.6)), Vector((cx, lo.y - d * 0.08, lo.z - h * 0.1)), Vector((cx, lo.y - d * 0.1, lo.z - h * 0.55))], w * 1.0, 0.03, Vector((1, 0, 0))))
    elif kind in ("helmet", "knight-helmet", "hard-hat"):
        metal = material(f"{cid}_hat_metal", color, 0.3, metallic=0.85) if kind != "hard-hat" else cloth_mat(f"{cid}_hat_shell", color, 0.4)
        cap("shell", 0.55, metal, 0.08, 0.05, open_face=True)
        if kind == "hard-hat":
            out.append(brim(f"{cid}_hat_brim", col, metal, cx, cy, lo.z + h * 0.7, w * 0.5, d * 0.5, w * 0.68, d * 0.74, front=d * 0.08, thick=0.04))
        if kind == "knight-helmet":
            out.append(tube(f"{cid}_hat_plume", col, cloth_mat(f"{cid}_hat_plume", trim or "#C0392B"),
                            [Vector((cx, cy, hi.z + h * 0.05)), Vector((cx, cy - d * 0.2, hi.z + h * 0.3)), Vector((cx, cy - d * 0.6, hi.z + h * 0.2))], [w * 0.1, w * 0.12, w * 0.03], sides=10))
    elif kind == "cowboy-hat":
        base_z = lo.z + h * 0.8
        out.append(loft(f"{cid}_hat_crown", col, m, [superellipse(cx, cy, base_z + h * 0.45 * t, w * 0.5 * (1 - 0.1 * t), d * 0.5 * (1 - 0.25 * t), 24, 0.9, 0.9) for t in (0, 0.6, 1.0)]))
        out.append(brim(f"{cid}_hat_brim", col, m, cx, cy, base_z, w * 0.46, d * 0.46, w * 1.05, d * 0.95, curl=h * 0.22))
        out.append(loft(f"{cid}_hat_band", col, g, [superellipse(cx, cy, base_z + h * z, w * 0.5, d * 0.5, 24, 0.9, 0.9) for z in (0.03, 0.12)]))
    elif kind == "pirate-hat":
        base_z = lo.z + h * 0.82
        out.append(loft(f"{cid}_hat_crown", col, m, [superellipse(cx, cy, base_z + h * 0.35 * t, w * 0.52, d * 0.52, 24, 0.9, 0.9) for t in (0, 1.0)]))
        out.append(brim(f"{cid}_hat_brim", col, m, cx, cy, base_z + h * 0.02, w * 0.48, d * 0.48, w * 0.95, d * 0.8, curl=h * 0.35, front=d * 0.1))
        out.append(tube(f"{cid}_hat_skull", col, material(f"{cid}_skull", "#F4F0E6", 0.4), [Vector((cx, hi.y + d * 0.02, base_z + h * 0.18)), Vector((cx, hi.y + d * 0.06, base_z + h * 0.18))], [w * 0.09, w * 0.08], sides=10))
    elif kind in ("headband", "tiara"):
        band("band", 0.7, 0.8, m if kind == "headband" else g, 0.03, 0.03)
        if kind == "tiara":
            out.append(tube(f"{cid}_hat_point", col, g, [Vector((cx, hi.y - d * 0.05, lo.z + h * 0.78)), Vector((cx, hi.y - d * 0.07, lo.z + h * 0.98))], [w * 0.08, w * 0.005], sides=8))
    elif kind == "halo":
        ring = []
        for i in range(16):
            a = i / 16 * math.tau
            ring.append(Vector((cx + math.cos(a) * w * 0.45, cy + math.sin(a) * d * 0.45, hi.z + h * 0.35)))
        glow = material(f"{cid}_halo", "#FFE680", 0.3, emission="#FFE680", strength=6.0)
        out.append(tube(f"{cid}_hat_halo", col, glow, ring + [ring[0]], [w * 0.05] * 17, sides=8))
    elif kind == "beret":
        c0 = Vector((cx + w * 0.08, cy, hi.z + h * 0.02))
        out.append(loft(f"{cid}_hat_beret", col, m, [superellipse(c0.x, c0.y, c0.z + h * z, w * r, d * r, 24, 0.9, 0.9) for z, r in ((0.0, 0.5), (0.08, 0.62), (0.16, 0.5), (0.2, 0.2))]))
    elif kind == "turban":
        for i in range(3):
            band(f"wrap{i}", 0.62 + i * 0.12, 0.8 + i * 0.12, m, 0.09 + i * 0.03, 0.06)
        cap("top", 0.9, m, 0.12, 0.05)
    return [o for o in out if o]
