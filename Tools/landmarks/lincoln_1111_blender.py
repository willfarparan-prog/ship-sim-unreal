"""Models 1111 Lincoln Road (lincoln_1111.py has its dimensions and sources) in Blender
and writes what the game takes: triangles by landmark material with their colours.

  blender -b --factory-startup -P Tools/landmarks/lincoln_1111_blender.py [-- --render day night street match ...]

Writes models/lincoln_1111_geo.npz and, with --render, pictures of exactly that data to
Saved/Landmarks/lincoln_1111/ (and lincoln_1111.blend there, to look round it).

Five decks and a roof of cast concrete, each a slab with a thickened soffit, carried by
wedge columns that lean in the plane of the face (alone, or in V pairs), with ramps
winding between decks, a central stair, steel cable rails and parked cars on every
deck; a glazed retail floor under the canopy; a glass boutique between two decks; a roof
with a bulkhead, a penthouse and a planted oval.
"""
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lincoln_1111 as LN  # noqa: E402
from kit import lin  # noqa: E402

PROJECT = os.path.dirname(os.path.dirname(HERE))
SHOTS = os.path.join(PROJECT, "Saved", "Landmarks", "lincoln_1111")

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
RNG = random.Random(1111)
Z = np.array([0.0, 0.0, 1.0])
W, D = LN.W, LN.D


# --- Triangle store ---------------------------------------------------------------------
class Geo:
    def __init__(self):
        self.d = {}
        self._lin = {}

    def colour(self, c):
        if c not in self._lin:
            self._lin[c] = lin(c)
        return self._lin[c]

    def _push(self, kind, p, nn, rgb, alpha, uvs):
        e = self.d.setdefault(kind, ([], [], [], []))
        for k in range(3):
            e[0].append(p[k])
            e[1].append(nn[k])
            e[2].append(rgb + [alpha])
            e[3].append(uvs[k])

    def quad(self, kind, pts, want, colour, alpha=0.1, shade=1.0, ns=None, uv=None):
        """A quad facing `want`; ns = optional smooth normals per point."""
        p = [np.asarray(q, float) for q in pts]
        n = np.cross(p[1] - p[0], p[2] - p[0])
        if np.linalg.norm(n) < 1e-9:
            n = np.cross(p[2] - p[0], p[3] - p[0])
        ln = np.linalg.norm(n)
        if ln < 1e-9:
            return
        n /= ln
        idx = [0, 1, 2, 3]
        if np.dot(n, want) < 0:
            idx = [3, 2, 1, 0]
            n = -n
        p = [p[k] for k in idx]
        nn = [np.asarray(ns[k], float) for k in idx] if ns is not None else [n] * 4
        if uv is not None:
            uvs = [uv[k] for k in idx]
        elif abs(n[2]) > 0.7:
            uvs = [(q[0], q[1]) for q in p]
        else:
            t = np.array([-n[1], n[0], 0.0])
            uvs = [(float(q @ t), q[2]) for q in p]
        rgb = [v * shade for v in self.colour(colour)]
        self._push(kind, [p[0], p[1], p[2]], [nn[0], nn[1], nn[2]], rgb, alpha, [uvs[0], uvs[1], uvs[2]])
        self._push(kind, [p[0], p[2], p[3]], [nn[0], nn[2], nn[3]], rgb, alpha, [uvs[0], uvs[2], uvs[3]])

    def tri(self, kind, pts, want, colour, alpha=0.1, shade=1.0):
        p = [np.asarray(q, float) for q in pts]
        n = np.cross(p[1] - p[0], p[2] - p[0])
        ln = np.linalg.norm(n)
        if ln < 1e-9:
            return
        n /= ln
        if np.dot(n, want) < 0:
            p = [p[0], p[2], p[1]]
            n = -n
        if abs(n[2]) > 0.7:
            uvs = [(q[0], q[1]) for q in p]
        else:
            t = np.array([-n[1], n[0], 0.0])
            uvs = [(float(q @ t), q[2]) for q in p]
        rgb = [v * shade for v in self.colour(colour)]
        self._push(kind, p, [n, n, n], rgb, alpha, uvs)

    def tris(self):
        return sum(len(v[0]) // 3 for v in self.d.values())

    def arrays(self):
        return {k: [np.array(a, float) for a in v] for k, v in self.d.items() if v[0]}


G = Geo()


def jitter(c, amount=0.02):
    f = 1.0 + RNG.uniform(-amount, amount)
    return (min(255, int(c[0] * f)), min(255, int(c[1] * f)), min(255, int(c[2] * f)))


def box(kind, lo, hi, colour, alpha, faces="xXyYzZ", shade=1.0):
    lo, hi = np.array(lo, float), np.array(hi, float)
    for ch in faces:
        ax = "xyz".index(ch.lower())
        high = ch.isupper()
        o = [0, 1, 2]
        o.remove(ax)
        pts = []
        for (i, j) in ((0, 0), (1, 0), (1, 1), (0, 1)):
            p = lo.copy()
            p[ax] = hi[ax] if high else lo[ax]
            p[o[0]] = (hi if i else lo)[o[0]]
            p[o[1]] = (hi if j else lo)[o[1]]
            pts.append(p)
        want = np.zeros(3)
        want[ax] = 1.0 if high else -1.0
        G.quad(kind, pts, want, colour, alpha, shade)


def lit(r, on=0.55):
    return (r * 7.31 + 0.17) % 1.0 >= 1.0 - on


def room(want):
    for _ in range(64):
        r = 0.79 + 0.21 * RNG.random()
        if lit(r) == want:
            return r
    return r


def inside(x, y, rect, pad=0.0):
    return rect[0] - pad <= x <= rect[2] + pad and rect[1] - pad <= y <= rect[3] + pad


# --- Decks ------------------------------------------------------------------------------
def slab(k):
    """Deck k: a flat top, four edges, an underside that thickens inboard, holes with walls."""
    z, t, drop = LN.F[k], LN.T[k], LN.DROP[k]
    x0, y0, x1, y1 = LN.EXT[k]
    zb, zu = z - t, z - t - drop
    holes = LN.HOLES.get(k, [])
    bev = LN.BEV
    xs = sorted(set([x0, x1, x0 + bev, x1 - bev] + [h[0] for h in holes] + [h[2] for h in holes]))
    ys = sorted(set([y0, y1, y0 + bev, y1 - bev] + [h[1] for h in holes] + [h[3] for h in holes]))
    top_col, top_a = (LN.TOP, 0.25) if k == 5 else (LN.DECK, 0.62)

    def zs(x, y):
        d = min(x - x0, x1 - x, y - y0, y1 - y)
        return zb - drop * min(1.0, max(0.0, d / bev))

    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            xa, xb, ya, yb = xs[i], xs[i + 1], ys[j], ys[j + 1]
            cx, cy = (xa + xb) / 2, (ya + yb) / 2
            if any(inside(cx, cy, h) for h in holes):
                continue
            G.quad("Stucco", [(xa, ya, z), (xb, ya, z), (xb, yb, z), (xa, yb, z)], Z, jitter(top_col, 0.03), top_a)
            pts = [(xa, ya, zs(xa, ya)), (xb, ya, zs(xb, ya)), (xb, yb, zs(xb, yb)), (xa, yb, zs(xa, yb))]
            G.quad("Stucco", pts, -Z, jitter(LN.SOFFIT, 0.04), 0.30, shade=1.0)
    # the four edges
    for (a, b, n) in (((x0, y0), (x1, y0), (0, -1)), ((x1, y0), (x1, y1), (1, 0)),
                      ((x1, y1), (x0, y1), (0, 1)), ((x0, y1), (x0, y0), (-1, 0))):
        want = np.array([n[0], n[1], 0.0])
        G.quad("Stucco", [(a[0], a[1], zb), (b[0], b[1], zb), (b[0], b[1], z), (a[0], a[1], z)], want,
               jitter(LN.EDGE, 0.03), 0.22)
    # the walls round the holes
    for h in holes:
        hx0, hy0, hx1, hy1 = h
        for (a, b, n) in (((hx0, hy0), (hx1, hy0), (0, 1)), ((hx1, hy0), (hx1, hy1), (-1, 0)),
                          ((hx1, hy1), (hx0, hy1), (0, -1)), ((hx0, hy1), (hx0, hy0), (1, 0))):
            G.quad("Stucco", [(a[0], a[1], zu), (b[0], b[1], zu), (b[0], b[1], z), (a[0], a[1], z)],
                   np.array([n[0], n[1], 0.0]), LN.EDGE, 0.3)


def ramp(k):
    """The ramp up into deck k's hole: a sloped slab with edges."""
    hole, a, b = LN.RAMPS[k][0], LN.RAMPS[k][1], LN.RAMPS[k][2]
    hw = (hole[3] - hole[1]) / 2 - 0.2
    p0, p1 = np.array(a, float), np.array(b, float)
    d = (p1 - p0)
    side = np.array([0.0, 1.0, 0.0])
    th = 0.4
    A = [p0 - side * hw, p1 - side * hw, p1 + side * hw, p0 + side * hw]
    up = np.cross(p1 - p0, side * 2 * hw)
    up = up / np.linalg.norm(up)
    if up[2] < 0:
        up = -up
    G.quad("Stucco", A, up, LN.DECK, 0.62)
    G.quad("Stucco", [q - Z * th for q in A], -up, LN.SOFFIT, 0.42, shade=0.9)
    for s in (-1, 1):
        G.quad("Stucco", [A[0 if s < 0 else 3], A[1 if s < 0 else 2], A[1 if s < 0 else 2] - Z * th, A[0 if s < 0 else 3] - Z * th],
               side * s, LN.EDGE, 0.25)


# --- Columns ----------------------------------------------------------------------------
def wedge(base, top, u, v, wb, wt, th, z0, z1, colour=None, alpha=0.3):
    """A wedge column: a plate leaning in the plane of its face; wb/wt its width at the foot/head."""
    colour = colour or LN.COLUMN
    cb = np.array([base[0], base[1], z0])
    ct = np.array([top[0], top[1], z1])

    def ring(c, w):
        return [c + u * (-w / 2) + v * (-th / 2), c + u * (w / 2) + v * (-th / 2),
                c + u * (w / 2) + v * (th / 2), c + u * (-w / 2) + v * (th / 2)]

    rb, rt = ring(cb, wb), ring(ct, wt)
    mid = (cb + ct) / 2
    shade = RNG.uniform(0.94, 1.04)
    for i in range(4):
        j = (i + 1) % 4
        quad = [rb[i], rb[j], rt[j], rt[i]]
        c = sum(quad) / 4
        want = c - mid
        want[2] = 0
        G.quad("Stucco", quad, want, jitter(colour, 0.02), alpha, shade=shade)


def perimeter_columns(k):
    """Columns in the gap above deck k (between its top and the underside of deck k+1)."""
    z0 = LN.F[k]
    zn = LN.F[k + 1] - LN.T[k + 1] - LN.DROP[k + 1]
    h = zn - z0
    x0, y0, x1, y1 = LN.EXT[k + 1]
    sides = [("S", y0, x0, x1), ("N", y1, x0, x1), ("W", x0, y0, y1), ("E", x1, y0, y1)]
    for name, c, a, b in sides:
        ln = b - a
        n = max(2, round(ln / 6.6))
        pos = [a + (i + 0.5) * ln / n + RNG.uniform(-0.9, 0.9) for i in range(n)]
        for p in pos:
            ci = RNG.uniform(1.9, 3.1)
            wide_top = RNG.random() < 0.55
            ww, nw = RNG.uniform(1.5, 2.4), RNG.uniform(0.45, 0.7)
            if h < 3.2:
                ww, nw = RNG.uniform(0.9, 1.3), RNG.uniform(0.55, 0.8)
            wb, wt = (nw, ww) if wide_top else (ww, nw)
            maxlean = h * math.tan(math.radians(RNG.uniform(0, 20))) if h > 3.2 else RNG.uniform(0, 0.4)
            pair = RNG.random() < 0.4 and h > 3.2
            if name == "S":
                base = lambda q: (q, c + ci); u, v = np.array([1.0, 0, 0]), np.array([0, 1.0, 0])
            elif name == "N":
                base = lambda q: (q, c - ci); u, v = np.array([1.0, 0, 0]), np.array([0, 1.0, 0])
            elif name == "W":
                base = lambda q: (c + ci, q); u, v = np.array([0, 1.0, 0]), np.array([1.0, 0, 0])
            else:
                base = lambda q: (c - ci, q); u, v = np.array([0, 1.0, 0]), np.array([1.0, 0, 0])

            def place(q, lean):
                bx, by = base(q)
                tx, ty = base(q + lean)
                wedge((bx, by), (tx, ty), u, v, wb, wt, 0.55, z0 - 0.02, zn + 0.05)
            if pair:
                s = RNG.choice((-1, 1))
                place(p - 1.1, s * maxlean)
                place(p + 1.1, -s * maxlean)
            else:
                place(p, RNG.choice((-1, 1)) * maxlean)
            # a warm uplight on the foot of some, facing up the column
            if name in ("S", "W") and RNG.random() < 0.45 and h > 3.0:
                bx, by = base(p)
                fx, fy = (bx - v[0] * (0.34 + 0.0), by - v[1] * 0.34) if name in ("S", "W") else (bx, by)
                lo = np.array([fx - 0.1 * abs(u[0]) - 0.05 * abs(v[0]), fy - 0.1 * abs(u[1]) - 0.05 * abs(v[1]), z0 + 0.9])
                hi = np.array([fx + 0.1 * abs(u[0]) + 0.05 * abs(v[0]), fy + 0.1 * abs(u[1]) + 0.05 * abs(v[1]), z0 + 1.08])
                box("Bronze", lo, hi, LN.STEEL, 1.0)
                box("Neon", lo + np.array([0, 0, 0.17]) * 0, hi + np.array([0, 0, 0.0]), LN.WARM, 0.5, faces="Z")


def interior_columns(k):
    z0 = LN.F[k]
    zn = LN.F[k + 1] - LN.T[k + 1] - LN.DROP[k + 1]
    h = zn - z0
    holes = LN.HOLES.get(k + 1, []) + [LN.STAIR]
    for x in (12.5, 25.0, 38.0):
        for y in (8.0, 15.5, 23.0, 30.5, 38.0):
            if any(inside(x, y, hh, 1.2) for hh in holes):
                continue
            if k == 3 and inside(x, y, LN.BOUTIQUE, 0.5):
                continue
            wedge((x, y), (x, y), np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), 0.7, 0.7, 0.7, z0 - 0.02, zn + 0.05, alpha=0.35)


# --- Rails, kerbs, cars --------------------------------------------------------------------
def rails(k):
    z = LN.F[k]
    x0, y0, x1, y1 = LN.EXT[k]
    inset = 0.3
    ring = [(x0 + inset, y0 + inset), (x1 - inset, y0 + inset), (x1 - inset, y1 - inset), (x0 + inset, y1 - inset)]
    for i in range(4):
        a, b = np.array(ring[i]), np.array(ring[(i + 1) % 4])
        ln = np.linalg.norm(b - a)
        d = (b - a) / ln
        nrm = np.array([d[1], -d[0]])           # outward (ring runs counter-clockwise)
        # the kerb
        lo = np.array([min(a[0], b[0]) - (0.15 if abs(d[0]) < 0.5 else 0), min(a[1], b[1]) - (0.15 if abs(d[1]) < 0.5 else 0), z])
        hi = np.array([max(a[0], b[0]) + (0.15 if abs(d[0]) < 0.5 else 0), max(a[1], b[1]) + (0.15 if abs(d[1]) < 0.5 else 0), z + 0.22])
        if abs(d[0]) > 0.5:
            lo[1], hi[1] = a[1] - 0.15, a[1] + 0.15
        else:
            lo[0], hi[0] = a[0] - 0.15, a[0] + 0.15
        box("Stucco", lo, hi, LN.EDGE, 0.3, faces="xXyYZ")
        # posts every 1.6 m, three cables
        npost = max(2, int(ln / 1.6) + 1)
        for j in range(npost):
            p = a + d * (ln * j / (npost - 1))
            box("Bronze", (p[0] - 0.025, p[1] - 0.025, z + 0.22), (p[0] + 0.025, p[1] + 0.025, z + 1.15), LN.STEEL, 1.0, faces="xXyYZ")
        for hz in (0.55, 0.85, 1.12):
            if abs(d[0]) > 0.5:
                box("Bronze", (min(a[0], b[0]), a[1] - 0.008, z + hz - 0.008), (max(a[0], b[0]), a[1] + 0.008, z + hz + 0.008), LN.STEEL, 1.0, faces="yYzZ")
            else:
                box("Bronze", (a[0] - 0.008, min(a[1], b[1]), z + hz - 0.008), (a[0] + 0.008, max(a[1], b[1]), z + hz + 0.008), LN.STEEL, 1.0, faces="xXzZ")


CAR_COLOURS = [(22, 22, 24), (232, 232, 232), (178, 180, 184), (108, 112, 118), (150, 28, 32), (26, 40, 80),
               (205, 205, 200), (40, 44, 48), (96, 22, 26), (204, 190, 152), (30, 30, 32), (240, 240, 238)]


def car(cx, cy, z, yaw, colour, suv=False):
    c, s = math.cos(yaw), math.sin(yaw)
    a, b = np.array([c, s, 0.0]), np.array([-s, c, 0.0])
    o = np.array([cx, cy, z])

    def pt(u, v, h):
        return o + a * u + b * v + Z * h
    L = 4.75 if suv else 4.6
    hl = L / 2
    body = [(-hl, 0.30), (hl, 0.30), (hl + 0.02, 0.62), (hl - 0.45, 0.84), (-hl + 0.45, 0.88), (-hl - 0.02, 0.66)]
    for i in range(len(body)):
        j = (i + 1) % len(body)
        quad = [pt(body[i][0], -0.92, body[i][1]), pt(body[j][0], -0.92, body[j][1]), pt(body[j][0], 0.92, body[j][1]), pt(body[i][0], 0.92, body[i][1])]
        cen = pt(0, 0, 0.55)
        G.quad("Enamel", quad, sum(quad) / 4 - cen, colour, 0.15)
    for sgn in (-1, 1):
        pts = [pt(u, 0.92 * sgn, h) for u, h in body]
        want = b * sgn
        for i in range(1, len(pts) - 1):
            G.tri("Enamel", [pts[0], pts[i], pts[i + 1]], want, colour, 0.15)
    top = 1.42 if suv else 1.28
    cab = [(-1.35, 0.86), (1.05, 0.82), (0.62, top), (-1.0 if not suv else -1.35, top + 0.02)]
    glass = (20, 26, 34)
    for i in range(4):
        j = (i + 1) % 4
        quad = [pt(cab[i][0], -0.8, cab[i][1]), pt(cab[j][0], -0.8, cab[j][1]), pt(cab[j][0], 0.8, cab[j][1]), pt(cab[i][0], 0.8, cab[i][1])]
        cen = pt(-0.2, 0, 1.1)
        if i == 2:
            G.quad("Enamel", quad, Z, colour, 0.15)
        else:
            G.quad("Curtain", quad, sum(quad) / 4 - cen, glass, 0.02)
    for sgn in (-1, 1):
        pts = [pt(u, 0.8 * sgn, h) for u, h in cab]
        G.tri("Curtain", [pts[0], pts[1], pts[2]], b * sgn, glass, 0.02)
        G.tri("Curtain", [pts[0], pts[2], pts[3]], b * sgn, glass, 0.02)
    for du in (-1.42, 1.42):
        for sgn in (-1, 1):
            lo = pt(du - 0.33, sgn * 0.92 - (0.0 if sgn > 0 else 0.22), 0.0)
            hi = pt(du + 0.33, sgn * 0.92 + (0.22 if sgn > 0 else 0.0), 0.62)
            box("Enamel", np.minimum(lo, hi), np.maximum(lo, hi), (18, 18, 20), 0.5, faces="xXyYzZ")


def cars(k, density):
    x0, y0, x1, y1 = LN.EXT[k]
    holes = LN.HOLES.get(k, []) + [LN.STAIR]
    z = LN.F[k]
    inset = 0.6
    depth = 4.8
    rows = []
    for (side, xs, ys, yaw) in (
            ("S", (x0 + 1.5, x1 - 1.5), (y0 + inset + depth / 2,), math.pi / 2),
            ("N", (x0 + 1.5, x1 - 1.5), (y1 - inset - depth / 2,), math.pi / 2),
            ("W", (x0 + inset + depth / 2,), (y0 + 1.5, y1 - 1.5), 0.0),
            ("E", (x1 - inset - depth / 2,), (y0 + 1.5, y1 - 1.5), 0.0)):
        rows.append((side, xs, ys, yaw))
    for side, xs, ys, yaw in rows:
        if side in ("S", "N"):
            n = int((xs[1] - xs[0]) / 2.55)
            pts = [(xs[0] + i * 2.55, ys[0]) for i in range(n)]
        else:
            n = int((ys[1] - ys[0]) / 2.55)
            pts = [(xs[0], ys[0] + i * 2.55) for i in range(n)]
        for (x, y) in pts:
            if RNG.random() > density:
                continue
            if any(inside(x, y, hh, 1.4) for hh in holes):
                continue
            if k == 3 and inside(x, y, LN.BOUTIQUE, 1.5):
                continue
            if k == 0 and (x < 8 or y < 6) and False:
                continue
            col = RNG.choice(CAR_COLOURS)
            car(x, y, z, yaw + RNG.uniform(-0.03, 0.03) + (math.pi if RNG.random() < 0.5 else 0), col, suv=RNG.random() < 0.35)


# --- The retail floor ------------------------------------------------------------------------
def shopfront():
    gl = LN.GLASS_LINE
    zt = LN.GLASS_TOP
    nb = 3                                   # panes to a bay
    # south (the Lincoln Road mall) and west (Alton Road)
    for (name, a, b, c, n) in (("S", 0.4, W - 0.4, gl, np.array([0, -1.0, 0])), ("W", gl, D - 9.0, gl, np.array([-1.0, 0, 0]))):
        ln = b - a
        bays = max(1, round(ln / 4.2))
        bw = ln / bays
        for i in range(bays):
            for j in range(nb):
                u0 = a + i * bw + j * bw / nb
                u1 = u0 + bw / nb
                if name == "S":
                    pts = [(u0, c, 0.28), (u1, c, 0.28), (u1, c, zt - 0.55), (u0, c, zt - 0.55)]
                    pts2 = [(u0, c, zt - 0.55), (u1, c, zt - 0.55), (u1, c, zt), (u0, c, zt)]
                else:
                    pts = [(c, u0, 0.28), (c, u1, 0.28), (c, u1, zt - 0.55), (c, u0, zt - 0.55)]
                    pts2 = [(c, u0, zt - 0.55), (c, u1, zt - 0.55), (c, u1, zt), (c, u0, zt)]
                r1 = room(RNG.random() < 0.7)
                G.quad("Curtain", pts, n, jitter(LN.SHOP, 0.08), r1)
                G.quad("Curtain", pts2, n, jitter(LN.SHOP, 0.08), r1)
            # mullions and transom
            for j in range(nb + 1):
                u = a + i * bw + j * bw / nb
                big = j in (0, nb)
                w_ = 0.16 if big else 0.07
                if name == "S":
                    box("Enamel", (u - w_ / 2, c - 0.09, 0.0), (u + w_ / 2, c + 0.05, zt), LN.WHITE, 0.3, faces="xXyYZ")
                else:
                    box("Enamel", (c - 0.09, u - w_ / 2, 0.0), (c + 0.05, u + w_ / 2, zt), LN.WHITE, 0.3, faces="xXyYZ")
            if name == "S":
                box("Enamel", (a + i * bw, c - 0.09, zt - 0.6), (a + (i + 1) * bw, c + 0.05, zt - 0.5), LN.WHITE, 0.3, faces="yYzZ")
                box("Stucco", (a + i * bw, c - 0.12, 0.0), (a + (i + 1) * bw, c + 0.05, 0.28), LN.EDGE, 0.5, faces="yYZ")
            else:
                box("Enamel", (c - 0.09, a + i * bw, zt - 0.6), (c + 0.05, a + (i + 1) * bw, zt - 0.5), LN.WHITE, 0.3, faces="xXzZ")
                box("Stucco", (c - 0.12, a + i * bw, 0.0), (c + 0.05, a + (i + 1) * bw, 0.28), LN.EDGE, 0.5, faces="xXZ")
        # the header band under the canopy
        if name == "S":
            box("Enamel", (a, c - 0.09, zt), (b, c + 0.05, zt + 0.2), LN.WHITE, 0.3, faces="yYzZ")
        else:
            box("Enamel", (c - 0.09, a, zt), (c + 0.05, b, zt + 0.2), LN.WHITE, 0.3, faces="xXzZ")
    # slim columns at the glass line and the corner
    for x in [gl + i * (W - 2 * gl) / 12 for i in range(13)]:
        box("Stucco", (x - 0.22, gl - 0.5, 0.0), (x + 0.22, gl - 0.06, LN.F[0] - LN.T[0] - LN.DROP[0] + 0.05), LN.COLUMN, 0.3, faces="xXyY")
    for y in [gl + i * (D - 9 - gl) / 7 for i in range(1, 8)]:
        box("Stucco", (gl - 0.5, y - 0.22, 0.0), (gl - 0.06, y + 0.22, LN.F[0] - LN.T[0] - LN.DROP[0] + 0.05), LN.COLUMN, 0.3, faces="xXyY")
    zc = LN.F[0] - LN.T[0] - LN.DROP[0]
    # the north and east ground walls: concrete, with the garage's mouths
    wall_n = D - 1.4
    for (x0_, x1_) in ((0.0, 9.0), (16.0, 36.0), (43.0, W)):
        box("Stucco", (x0_, wall_n, 0.0), (x1_, wall_n + 0.4, zc), LN.EDGE, 0.35, faces="xXyYz")
    for (x0_, x1_) in ((9.0, 16.0), (36.0, 43.0)):
        box("Enamel", (x0_, wall_n + 0.3, 0.0), (x1_, wall_n + 0.4, zc), (14, 14, 16), 0.5, faces="yY")
    box("Stucco", (W - 1.4, 2.0, 0.0), (W - 1.0, D - 1.4, zc), LN.EDGE, 0.35, faces="xXyY")
    # the glass shop front on the west, north of the shops: solid wall to the corner
    box("Stucco", (gl - 0.3, D - 9.0, 0.0), (gl + 0.1, D - 1.4, zc), LN.EDGE, 0.35, faces="xXyY")


# --- The boutique --------------------------------------------------------------------------------
def boutique():
    x0, y0, x1, y1 = LN.BOUTIQUE
    z0 = LN.F[3] + 0.0
    z1 = LN.F[4] - LN.T[4] - LN.DROP[4] - 0.25
    # glass on the west and the north and south ends, a back wall of concrete
    sides = [("W", x0, y0, y1), ("S", y0, x0, x1), ("N", y1, x0, x1)]
    for name, c, a, b in sides:
        ln = b - a
        nb_ = max(1, round(ln / 1.35))
        for i in range(nb_):
            u0, u1 = a + i * ln / nb_, a + (i + 1) * ln / nb_
            if name == "W":
                pts, n = [(c, u0, z0), (c, u1, z0), (c, u1, z1), (c, u0, z1)], np.array([-1.0, 0, 0])
            elif name == "S":
                pts, n = [(u0, c, z0), (u1, c, z0), (u1, c, z1), (u0, c, z1)], np.array([0, -1.0, 0])
            else:
                pts, n = [(u0, c, z0), (u1, c, z0), (u1, c, z1), (u0, c, z1)], np.array([0, 1.0, 0])
            G.quad("Curtain", pts, n, jitter(LN.GLASS, 0.06), room(RNG.random() < 0.55),
                   uv=[(i * 1.35, 0), ((i + 1) * 1.35, 0), ((i + 1) * 1.35, 3.2), (i * 1.35, 3.2)])
            # mullion
            if name == "W":
                box("Bronze", (c - 0.07, u0 - 0.03, z0), (c, u0 + 0.03, z1), LN.STEEL, 1.0, faces="xXyYZ")
            else:
                box("Bronze", (u0 - 0.03, c - (0.07 if name == "S" else 0), z0), (u0 + 0.03, c + (0.07 if name == "N" else 0), z1), LN.STEEL, 1.0, faces="xXyYZ")
    # transoms
    for hz in (z0 + 0.05, z0 + (z1 - z0) / 2, z1 - 0.05):
        box("Bronze", (x0 - 0.07, y0, hz - 0.04), (x0, y1, hz + 0.04), LN.STEEL, 1.0, faces="xXzZ")
    box("Stucco", (x1, y0, z0), (x1 + 0.3, y1, z1), LN.EDGE, 0.3, faces="xXyYz")
    # the boutique's floor, a low plinth of concrete under the glass
    box("Stucco", (x0 - 0.1, y0 - 0.1, z0 - 0.02), (x1, y1 + 0.1, z0 + 0.18), LN.EDGE, 0.3, faces="xXyYZ")
    # the red "A": a small sign on the front
    for dy in (-0.55, 0.0, 0.55):
        pass


# --- Sign, stair core, roof ------------------------------------------------------------------------
def sign_1111():
    """Four red neon 1s hung on wires just outside the south columns, between decks 1 and 2 (an estimate)."""
    z0 = LN.F[1] + 0.85
    y = LN.EXT[1][1] - 0.12
    x00 = W / 2 - 1.9
    for i in range(4):
        cx = x00 + i * 1.25
        box("Neon", (cx - 0.05, y - 0.04, z0), (cx + 0.05, y + 0.04, z0 + 1.3), LN.RED, 1.0, faces="xXyYzZ")
        G.quad("Neon", [(cx - 0.05, y - 0.04, z0 + 1.3), (cx + 0.05, y - 0.04, z0 + 1.3), (cx - 0.34, y - 0.04, z0 + 1.0), (cx - 0.44, y - 0.04, z0 + 1.0)],
               np.array([0, -1.0, 0]), LN.RED, 1.0)
        box("Bronze", (cx - 0.01, y - 0.01, z0 + 1.3), (cx + 0.01, y + 0.01, LN.F[2] - LN.T[2] - LN.DROP[2]), LN.STEEL, 1.0)


def stair_core():
    x0, y0, x1, y1 = LN.STAIR
    # a concrete core with a glass lift, and the winding stair as flights of slabs
    for k in range(4):
        za, zb = LN.F[k], LN.F[k + 1] - LN.T[k + 1]
        nst = max(6, int((zb - za) / 0.18))
        for i in range(nst):
            t = i / nst
            ang = t * 4.2
            cx, cy = (x0 + x1) / 2 - 0.4, (y0 + y1) / 2
            r = 2.4
            px, py = cx + r * math.cos(ang), cy + r * math.sin(ang)
            z = za + (zb - za) * t
            box("Stucco", (px - 0.65, py - 0.65, z - 0.1), (px + 0.65, py + 0.65, z + 0.0), LN.EDGE, 0.3, faces="xXyYzZ")
    box("Stucco", (x1 - 2.2, y0 + 0.5, 0.0), (x1 - 0.8, y0 + 2.0, LN.F[5]), LN.EDGE, 0.3)
    # the lift's glass
    for sx in (x1 - 2.2, x1 - 0.8):
        pass


def roof():
    z = LN.F[5]
    # the bulkhead, the penthouse, the garden
    cx0, cy0, cx1, cy1 = LN.CORE
    box("Stucco", (cx0, cy0, z), (cx1, cy1, z + 3.2), LN.EDGE, 0.3)
    px0, py0, px1, py1 = LN.PENTHOUSE
    # glass walls
    zt = z + 3.7
    for (a, b, n) in (((px0, py0), (px1, py0), (0, -1)), ((px1, py0), (px1, py1), (1, 0)), ((px1, py1), (px0, py1), (0, 1)), ((px0, py1), (px0, py0), (-1, 0))):
        ln = np.hypot(b[0] - a[0], b[1] - a[1])
        nn = max(1, round(ln / 1.4))
        for i in range(nn):
            p0 = np.array(a) + (np.array(b) - np.array(a)) * i / nn
            p1 = np.array(a) + (np.array(b) - np.array(a)) * (i + 1) / nn
            G.quad("Curtain", [(p0[0], p0[1], z), (p1[0], p1[1], z), (p1[0], p1[1], zt), (p0[0], p0[1], zt)], np.array([n[0], n[1], 0.0]), LN.GLASS, room(RNG.random() < 0.5))
    box("Stucco", (px0 - 1.2, py0 - 1.2, zt), (px1 + 1.2, py1 + 1.2, zt + 0.4), LN.TOP, 0.25)
    # the planted oval: a low mound
    gx0, gy0, gx1, gy1 = LN.ROOF_GARDEN
    ox, oy = (gx0 + gx1) / 2, (gy0 + gy1) / 2
    a, b = (gx1 - gx0) / 2, (gy1 - gy0) / 2
    rings = [(1.0, 0.15), (0.8, 0.55), (0.55, 0.9), (0.28, 1.15), (0.0, 1.25)]
    nseg = 40
    for ri in range(len(rings) - 1):
        r0, h0 = rings[ri]
        r1, h1 = rings[ri + 1]
        for i in range(nseg):
            t0, t1 = 2 * math.pi * i / nseg, 2 * math.pi * (i + 1) / nseg
            p = lambda r, t, h: (ox + a * r * math.cos(t), oy + b * r * math.sin(t), z + h)
            q = [p(r0, t0, h0), p(r0, t1, h0), p(r1, t1, h1), p(r1, t0, h1)]
            if r1 == 0.0:
                G.tri("Ground", [q[0], q[1], q[2]], Z, (96, 130, 70), 0.05)
            else:
                G.quad("Ground", q, Z, (96, 130, 70), 0.05)
    # paving round the oval and shrubs: a few green blobs
    for i in range(26):
        t = RNG.uniform(0, 2 * math.pi)
        r = RNG.uniform(0.15, 0.85)
        sx, sy = ox + a * r * math.cos(t), oy + b * r * math.sin(t)
        hh = 1.25 * (1 - r * 0.8) + 0.1
        s = RNG.uniform(0.6, 1.3)
        box("Ground", (sx - s / 2, sy - s / 2, z + hh), (sx + s / 2, sy + s / 2, z + hh + s * 0.8), (70, 120, 60), 0.05, faces="xXyYZ")


# --- Ground --------------------------------------------------------------------------------------
def ground():
    x0, x1, y0, y1 = -9.0, W + 4.0, -12.0, D + 5.0
    G.quad("Ground", [(x0, y0, 0.02), (x1, y0, 0.02), (x1, y1, 0.02), (x0, y1, 0.02)], Z, (240, 238, 232), 0.45)
    # the planters along Alton Road: grey concrete pots of red and green foliage
    for i in range(14):
        y = 1.5 + i * 3.4
        x = -6.8
        r0, r1, hh = 0.42, 0.56, 0.85
        n = 12
        for s in range(n):
            a0, a1 = 2 * math.pi * s / n, 2 * math.pi * (s + 1) / n
            q = [(x + r0 * math.cos(a0), y + r0 * math.sin(a0), 0.02), (x + r0 * math.cos(a1), y + r0 * math.sin(a1), 0.02),
                 (x + r1 * math.cos(a1), y + r1 * math.sin(a1), hh), (x + r1 * math.cos(a0), y + r1 * math.sin(a0), hh)]
            G.quad("Stucco", q, np.array([math.cos((a0 + a1) / 2), math.sin((a0 + a1) / 2), 0.0]), (168, 166, 160), 0.4)
        col = (140, 30, 48) if i % 3 else (70, 110, 56)
        for k in range(10):
            ang = RNG.uniform(0, 2 * math.pi)
            lean = RNG.uniform(0.15, 0.5)
            tip = np.array([x + math.cos(ang) * lean, y + math.sin(ang) * lean, hh + RNG.uniform(0.7, 1.15)])
            base = np.array([x, y, hh])
            sd = np.array([-math.sin(ang), math.cos(ang), 0]) * 0.07
            G.quad("Enamel", [base - sd, base + sd, tip + sd * 0.2, tip - sd * 0.2], np.array([math.cos(ang), math.sin(ang), 0.2]), col, 0.15)
            G.quad("Enamel", [base - sd, base + sd, tip + sd * 0.2, tip - sd * 0.2], -np.array([math.cos(ang), math.sin(ang), 0.2]), col, 0.15)


def model():
    for k in range(6):
        slab(k)
    for k in range(1, 5):
        ramp(k)
    for k in range(5):
        perimeter_columns(k)
        interior_columns(k)
        rails(k)
        cars(k, {0: 0.6, 1: 0.7, 2: 0.7, 3: 0.65, 4: 0.22}[k])
    shopfront()
    boutique()
    sign_1111()
    stair_core()
    roof()
    ground()
    print("TRIANGLES", G.tris(), {k: len(v[0]) // 3 for k, v in G.d.items()})


def export(data):
    os.makedirs(os.path.join(HERE, "models"), exist_ok=True)
    np.savez_compressed(LN.GEOMETRY, **{kind + s: v.astype(np.float32)
                                        for kind, arrays in data.items() for s, v in zip(("_P", "_N", "_C", "_U"), arrays)})
    print("GEOMETRY", {k: len(v[0]) // 3 for k, v in data.items()}, "total", sum(len(v[0]) // 3 for v in data.values()))


# --- Pictures of that data -----------------------------------------------------------------
class Nodes:
    def __init__(self, kind):
        self.m = bpy.data.materials.new(kind)
        self.m.use_nodes = True
        self.nt = self.m.node_tree
        self.bsdf = self.nt.nodes["Principled BSDF"]

    def new(self, type, **values):
        n = self.nt.nodes.new(type)
        for k, v in values.items():
            setattr(n, k, v)
        return n

    def link(self, a, b):
        self.nt.links.new(a, b)

    def math(self, op, *inputs):
        n = self.new("ShaderNodeMath", operation=op)
        for i, v in enumerate(inputs):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                self.link(v, n.inputs[i])
        return n.outputs[0]


def preview_material(kind, night):
    g = Nodes(kind)
    b = g.bsdf
    col = g.new("ShaderNodeAttribute", attribute_name="col")
    colour, alpha = col.outputs["Color"], col.outputs["Alpha"]
    b.inputs["Roughness"].default_value = {"Stucco": 0.85, "Ground": 0.9, "Bronze": 0.5, "Enamel": 0.3}.get(kind, 0.5)
    base = colour
    if kind == "Curtain":
        b.inputs["Roughness"].default_value = 0.04
        b.inputs["Specular IOR Level"].default_value = 0.5
        dark = g.new("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        dark.inputs[0].default_value = 1.0
        g.link(colour, dark.inputs[6])
        dark.inputs[7].default_value = (0.5, 0.55, 0.7, 1)
        base = dark.outputs[2]
        if night:
            frac = g.math("FRACT", g.math("MULTIPLY_ADD", alpha, 7.31, 0.17))
            on = g.math("GREATER_THAN", frac, 0.45)
            on = g.math("MULTIPLY", on, g.math("GREATER_THAN", alpha, 0.04))
            warm = g.new("ShaderNodeRGB")
            warm.outputs[0].default_value = (1.0, 0.62, 0.30, 1)
            cool = g.new("ShaderNodeRGB")
            cool.outputs[0].default_value = (1.0, 0.82, 0.58, 1)
            pick = g.math("GREATER_THAN", g.math("FRACT", g.math("MULTIPLY", alpha, 13.7)), 0.6)
            mix = g.new("ShaderNodeMix", data_type="RGBA")
            g.link(pick, mix.inputs[0])
            g.link(warm.outputs[0], mix.inputs[6])
            g.link(cool.outputs[0], mix.inputs[7])
            g.link(mix.outputs[2], b.inputs["Emission Color"])
            g.link(g.math("MULTIPLY", on, 2.2), b.inputs["Emission Strength"])
    elif kind == "Neon":
        b.inputs["Emission Color"].default_value = (0.8, 0.5, 0.3, 1)
        g.link(colour, b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = 5.0 if night else 0.0
    elif kind == "Bronze":
        b.inputs["Metallic"].default_value = 0.3
    g.link(base, b.inputs["Base Color"])
    return g.m


def picture_scene(data, night):
    for o in list(scene.collection.objects):
        bpy.data.objects.remove(o)
    for kind, (P, N, C_, U) in data.items():
        n = len(P) // 3
        me = bpy.data.meshes.new(kind)
        me.from_pydata([tuple(v) for v in P], [], [(i * 3, i * 3 + 1, i * 3 + 2) for i in range(n)])
        attr = me.color_attributes.new("col", "FLOAT_COLOR", "POINT")
        attr.data.foreach_set("color", C_.astype(np.float32).ravel())
        layer = me.uv_layers.new(name="uv")
        layer.data.foreach_set("uv", U.astype(np.float32)[np.array([l.vertex_index for l in me.loops])].ravel())
        me.materials.append(preview_material(kind, night))
        o = bpy.data.objects.new(kind, me)
        scene.collection.objects.link(o)

    def plane(name, x0, y0, x1, y1, z, c):
        me = bpy.data.meshes.new(name)
        me.from_pydata([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [], [(0, 1, 2, 3)])
        o = bpy.data.objects.new(name, me)
        scene.collection.objects.link(o)
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (c, c, c, 1)
        m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
        me.materials.append(m)

    def block(name, x0, y0, x1, y1, h, c):
        me = bpy.data.meshes.new(name)
        v = [(x0, y0, 0), (x1, y0, 0), (x1, y1, 0), (x0, y1, 0), (x0, y0, h), (x1, y0, h), (x1, y1, h), (x0, y1, h)]
        f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        me.from_pydata(v, [], f)
        o = bpy.data.objects.new(name, me)
        scene.collection.objects.link(o)
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (c, c, c * 0.97, 1)
        m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.8
        me.materials.append(m)

    plane("ground", -900, -900, 900, 900, -0.05, 0.12)
    plane("alton", -36, -400, -13, 400, -0.03, 0.05)
    # context (not in the game's mesh): the old bank tower beside it, the Regal and the lot beyond
    block("bank", W + 6.5, -1.0, W + 50.0, 46.0, 43.0, 0.62)
    block("regal", 8, -100, 90, -64, 22.0, 0.55)
    block("ace", -80, 4.0, -48, 40.0, 7.0, 0.6)
    block("north", -12, D + 12, 72, D + 36, 17.0, 0.5)
    world = bpy.data.worlds.new("sky")
    world.use_nodes = True
    scene.world = world
    nt = world.node_tree
    bg = nt.nodes["Background"]
    if not night:
        sky = nt.nodes.new("ShaderNodeTexSky")
        for t in ("MULTIPLE_SCATTERING", "SINGLE_SCATTERING", "NISHITA"):
            try:
                sky.sky_type = t
                break
            except TypeError:
                continue
        sky.sun_elevation = math.radians(50)
        sky.sun_rotation = math.radians(210)
        sky.sun_disc = False
        nt.links.new(sky.outputs[0], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 1.0
        d = bpy.data.lights.new("sun", "SUN")
        d.energy, d.color, d.angle = 3.2, (1.0, 0.95, 0.86), math.radians(0.53)
        o = bpy.data.objects.new("sun", d)
        scene.collection.objects.link(o)
        e, n = LN.enu_vec(0.3, -0.5)
        o.rotation_euler = (-Vector((e, n, 0.9))).to_track_quat("-Z", "Y").to_euler()
    else:
        bg.inputs["Color"].default_value = (0.010, 0.014, 0.040, 1)
        for L in LN.lights():
            if L["kind"] == "rect":
                d = bpy.data.lights.new("a", "AREA")
                d.shape = "RECTANGLE"
                d.size, d.size_y = L["width"], L["height"]
                d.energy, d.color = L["lumens"] * 0.22, lin(L["colour"])
                o = bpy.data.objects.new("a", d)
                scene.collection.objects.link(o)
                o.location = L["at"]
                o.rotation_euler = Vector(L["aim"]).to_track_quat("-Z", "Y").to_euler()
            else:
                d = bpy.data.lights.new("p", "POINT")
                d.energy, d.color = L["lumens"] * 0.28, lin(L["colour"])
                d.shadow_soft_size = 0.2
                o = bpy.data.objects.new("p", d)
                scene.collection.objects.link(o)
                o.location = L["at"]


def camera(eye, at, fov, size):
    d = bpy.data.cameras.new("cam")
    d.sensor_fit = "VERTICAL"
    d.angle_y = math.radians(fov)
    d.clip_end = 6000
    o = bpy.data.objects.new("cam", d)
    scene.collection.objects.link(o)
    o.location = eye
    o.rotation_euler = (Vector(at) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    scene.camera = o
    scene.render.resolution_x, scene.render.resolution_y = size


def street_view(lat, lon, heading, pitch, fov, h=2.6, size=(1547, 784)):
    """A Street View panorama's camera: position, compass heading, pitch up, vertical fov."""
    x, y = LN.to_frame(lat, lon)
    hd, pt = math.radians(heading), math.radians(pitch)
    fx, fy = LN.enu_vec(math.sin(hd) * math.cos(pt), math.cos(hd) * math.cos(pt))
    eye = (x, y, h)
    return eye, (x + fx * 100, y + fy * 100, h + math.sin(pt) * 100), fov, size


def render(name, samples):
    import addon_utils
    addon_utils.enable("cycles")
    cp = bpy.context.preferences.addons["cycles"].preferences
    cp.compute_device_type = "METAL"
    cp.get_devices()
    for d in cp.devices:
        d.use = d.type == "METAL"
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    scene.cycles.samples = samples
    scene.cycles.transparent_max_bounces = 16
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = -0.3
    scene.render.filepath = os.path.join(SHOTS, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", scene.render.filepath)


VIEWS = {
    "day": ((-58, -62, 14), (W / 2 - 4, D / 2, 17), 36, (1500, 1100)),
    "street": ((W / 2 + 6, -34, 2.2), (W / 2, 4, 17), 70, (1500, 1100)),
    "west": ((-32, 22, 2.4), (0, 22, 20), 65, (1500, 1100)),
    "aerial": ((-55, 70, 110), (W / 2, D / 2, 14), 36, (1600, 1000)),
    "base": ((-4, -16, 1.8), (8, 2, 5), 70, (1500, 1000)),
    "match": street_view(25.7908364, -80.1413048, 90, 40, 90),
    "match2": street_view(25.7908364, -80.1413048, 90, 5, 90),
    "match3": street_view(25.7902612, -80.1412921, 40, 10, 60),
    "match4": street_view(25.7902612, -80.1412921, 75, 25, 90),
}


def main():
    model()
    data = G.arrays()
    export(data)
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if "--render" not in args:
        return
    os.makedirs(SHOTS, exist_ok=True)
    wanted = [a for a in args if a != "--render"]
    samples = 64
    for night in (False, True):
        names = [w for w in wanted if w.startswith("night") == night]
        if not names:
            continue
        picture_scene(data, night)
        for name in names:
            view = name[6:] if name.startswith("night_") else ("day" if name == "night" else name)
            camera(*VIEWS[view])
            render(name, samples)
    picture_scene(data, False)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SHOTS, "lincoln_1111.blend"))


main()
