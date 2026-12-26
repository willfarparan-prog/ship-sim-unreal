"""Models the Adrienne Arsht Center (arsht.py has its dimensions and sources) in Blender and
writes what the game takes: triangles by landmark material with their colours.

  blender -b --factory-startup -P Tools/landmarks/arsht_blender.py [-- --render day night street match ...]

Writes models/arsht_geo.npz and, with --render, pictures of exactly that data (with the game's own
trees beside it) to Saved/Landmarks/arsht/, and arsht.blend there (--save), to look round it.
--draft: small and quick; --reuse: pictures of the geometry last written.

Two kinds are new to the game and need materials there: Clear, thin tinted glass to look through,
and Lobby, the rooms behind it, which glow by night with their own colour (alpha: how much).
A line of wall is walked with its outside on the right.
"""
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.geometry import tessellate_polygon

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
bpy.ops.wm.read_factory_settings(use_empty=True)
import arsht as A  # noqa: E402
import arsht_kit as K  # noqa: E402
from arsht_kit import (BULK, PI, RNG, Face, L, Nodes, dirty, grey, import_prop, lathe, part, put, scaled_uv, scan, scene, streak, text_shape, tone, tube)  # noqa: E402
from kit import lin  # noqa: E402

PROJECT = os.path.dirname(os.path.dirname(HERE))
SHOTS = os.path.join(PROJECT, "Saved", "Landmarks", "arsht")
Z = np.array([0, 0, 1.0])

GRANITE = (211, 204, 191)            # Sardinian grey
COPING = (190, 187, 180)
JOINT = (128, 125, 119)
SHADOW = (74, 72, 69)                # the groove under the parapets
PINK = (201, 158, 134)               # the ground floor's red granite
DARK = (62, 56, 54)                  # its polished black base
ROOF = (201, 198, 188)
DECK = (186, 184, 175)
WHITE = (226, 229, 228)              # window bars
STEEL = (188, 190, 192)
TEAL = (150, 196, 190)               # the glass
CONCRETE = (196, 188, 176)
CAST = (214, 204, 182)               # benches, steps, planters
BRICK = (194, 146, 126)
TAN = (218, 176, 136)
CHARCOAL = (120, 110, 100)
CREAM = (228, 212, 184)
WARM = (255, 196, 120)
PAVERS, LAWN, MULCH, SLAB = 0.25, 0.05, 0.95, 0.45


def gp(kind, pts, colour, alpha=0.1, **k):
    K.G.poly(kind, pts, colour, alpha, **k)


def v3(p, z=None):
    return np.array([p[0], p[1], (p[2] if len(p) > 2 else 0.0) if z is None else z], float)


def lift(p, dz):
    return np.array([p[0], p[1], p[2] + dz], float)


class Plane(Face):
    """A face that may lean: u level along it, v up its slope measured as height, d out."""
    def __init__(self, a, b, c, out):
        """Through a, b and c, facing the way of `out`."""
        a, b, c = (np.asarray(q, float) for q in (a, b, c))
        n = np.cross(b - a, c - a)
        n = n if n @ np.asarray(out, float) > 0 else -n
        self.n = n / np.linalg.norm(n)
        t = np.cross(Z, self.n)
        self.U = t / np.linalg.norm(t)
        s = np.cross(self.n, self.U)
        self.s = s / s[2]                                       # one metre of height
        self.o = a - self.s * a[2]                              # v is the true height

    def p(self, u, v, d=0.0):
        return self.o + self.U * u + self.s * v + self.n * d

    def dir(self, u, v, d):
        q = self.U * u + self.s / np.linalg.norm(self.s) * v + self.n * d
        return q / np.linalg.norm(q)

    def at(self, p):
        q = np.asarray(p, float) - self.o
        v = q[2] / self.s[2]
        return float((q - self.s * v) @ self.U), float(v)


def clip(poly, k, bound, sign):
    """Keeps the part of a 2-d polygon where sign * coordinate k <= sign * bound."""
    out = []
    for i in range(len(poly)):
        p, q = poly[i - 1], poly[i]
        a, b = sign * (p[k] - bound), sign * (q[k] - bound)
        if (a <= 0) != (b <= 0):
            t = a / (a - b)
            out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
        if b <= 0:
            out.append(q)
    return out


def box_clip(poly, x0, x1, y0, y1):
    for k, b, s in ((0, x0, -1), (0, x1, 1), (1, y0, -1), (1, y1, 1)):
        poly = clip(poly, k, b, s)
        if len(poly) < 3:
            return []
    return poly


def area(poly):
    return 0.5 * sum(poly[i - 1][0] * poly[i][1] - poly[i][0] * poly[i - 1][1] for i in range(len(poly)))


def tris_of(poly):
    s, out = area(poly), []
    for a, b, c in tessellate_polygon([[Vector((x, y, 0)) for x, y in poly]]):
        out.append((a, b, c) if area([poly[a], poly[b], poly[c]]) * s > 0 else (a, c, b))
    return out


def inside(poly, x, y):
    c = False
    for i in range(len(poly)):
        (x0, y0), (x1, y1) = poly[i - 1][:2], poly[i][:2]
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0:
            c = not c
    return c


COURSE, PANEL, GAP = 0.762, 1.524, 0.016


def clad(F, poly, colour=GRANITE, w=PANEL, h=COURSE, kind="Stone", d=0.0, wear=None, spread=0.035, u0=None, v0=0.0, gap=GAP, alpha=0.14, back=JOINT):
    """A wall polygon [(u, v)] hung with stone panels on a level grid, open joints between them."""
    if area(poly) < 0:
        poly = poly[::-1]
    us, vs = [q[0] for q in poly], [q[1] for q in poly]
    u0 = min(us) if u0 is None else u0
    n = lambda c: (0, 0, 1)  # noqa: E731
    if back is not None:
        t = tris_of(poly)
        F.poly(kind, [(a, b, d - 0.02) for a, b in poly], back, 0.5, want=(0, 0, 1), tris=t)
    for j in range(math.floor((min(vs) - v0) / h), math.ceil((max(vs) - v0) / h)):
        z0, z1 = v0 + j * h, v0 + (j + 1) * h
        row = box_clip(poly, -1e6, 1e6, z0 + gap / 2, z1 - gap / 2)
        if not row:
            continue
        r0, r1 = min(q[0] for q in row), max(q[0] for q in row)
        for i in range(math.floor((r0 - u0) / w + 1e-6), math.ceil((r1 - u0) / w - 1e-6)):
            q = box_clip(row, u0 + i * w + gap / 2, u0 + (i + 1) * w - gap / 2, -1e6, 1e6)
            if not q or abs(area(q)) < 0.004:
                continue
            c = tone(colour, spread, 0.008)
            cs = [dirty(c, wear(a, b)) for a, b in q] if wear else c
            F.poly(kind, [(a, b, d) for a, b in q], cs, alpha, want=(0, 0, 1), tris=None if len(q) <= 4 else tris_of(q))


def offset(pts, d, closed=False):
    """A walked line moved d to its left (inwards), mitred; keeps the heights."""
    P = [np.asarray(q, float) for q in pts]
    n = len(P)
    out = []
    for i in range(n):
        ds = []
        for a, b in ((i - 1, i), (i, i + 1)):
            if closed or (0 <= a and b < n):
                e = P[b % n][:2] - P[a % n][:2]
                if np.linalg.norm(e) > 1e-6:
                    ds.append(e / np.linalg.norm(e))
        ns = [np.array([-e[1], e[0]]) for e in ds]
        m = sum(ns)
        m = m / max(np.linalg.norm(m), 1e-6)
        k = d / max(0.35, float(m @ ns[0]))
        q = P[i].copy()
        q[:2] += m * k
        out.append(q)
    return out


def quad(kind, a, b, c, d, colour, alpha=0.1, want=None, **k):
    gp(kind, [a, b, c, d], colour, alpha, want=want, **k)


CAPH, GROOVE = 0.62, 0.30


def capping(top, wide=0.55, back=1.15, hung=False):
    """The parapet's head along a walked line of top points: a band of panels, the dark groove
    under it (cut square to the slope), the cap and its back."""
    g, w = offset(top, 0.22), offset(top, wide)
    for i in range(len(top) - 1):
        a, b = v3(top[i]), v3(top[i + 1])
        F, ln = face(a, b)
        zz = lambda u: (a[2] + (b[2] - a[2]) * u / ln)  # noqa: E731
        n = max(1, round(ln / PANEL))
        for j in range(n):
            u0, u1 = ln * j / n + (GAP / 2 if j else 0), ln * (j + 1) / n - (GAP / 2 if j < n - 1 else 0)
            c = tone(GRANITE, 0.03, 0.006)
            F.poly("Stone", [(u0, zz(u0) - CAPH, 0), (u1, zz(u1) - CAPH, 0), (u1, zz(u1), 0), (u0, zz(u0), 0)], c, 0.14, want=(0, 0, 1))
        F.poly("Stone", [(0, a[2] - CAPH, -0.02), (ln, b[2] - CAPH, -0.02), (ln, b[2], -0.02), (0, a[2], -0.02)], JOINT, 0.5, want=(0, 0, 1))
        ga, gb, wa, wb = g[i], g[i + 1], w[i], w[i + 1]
        quad("Stone", lift(a, -CAPH), lift(b, -CAPH), lift(gb, -CAPH), lift(ga, -CAPH), SHADOW, 0.4, want=-Z)
        quad("Stone", lift(ga, -CAPH - GROOVE), lift(gb, -CAPH - GROOVE), lift(gb, -CAPH), lift(ga, -CAPH), SHADOW, 0.4, want=F.n)
        quad("Stone", lift(a, -CAPH - GROOVE), lift(b, -CAPH - GROOVE), lift(gb, -CAPH - GROOVE), lift(ga, -CAPH - GROOVE), dirty(L(GRANITE), 0.35), 0.4, want=Z)
        if hung:
            h = CAPH + GROOVE
            quad("Stone", lift(a, -h), lift(b, -h), lift(wb, -h), lift(wa, -h), dirty(L(GRANITE), 0.25), 0.4, want=-Z)
            quad("Stucco", lift(wa, -h), lift(wb, -h), wb, wa, dirty(L(COPING), 0.25), 0.5, want=-F.n)
        quad("Stone", a, b, wb, wa, dirty(L(COPING), 0.12), 0.3, want=Z)
        quad("Stucco", lift(wa, -back), lift(wb, -back), wb, wa, dirty(L(COPING), 0.25), 0.5, want=-F.n)


def face(a, b):
    """The upright face from a to b (outside on the right), v the true height; and its length."""
    a, b = v3(a), v3(b)
    e = (b - a)[:2]
    ln = float(np.linalg.norm(e))
    return Face((a[0], a[1], 0.0), e / ln), ln


def stains(ln, top):
    """Rain off the coping: dark runs, faint."""
    return lambda u, v: 0.05 + 0.30 * streak(u * 1.3 + ln) * math.exp(-max(0.0, top(u) - v) / 3.2)


def ribbon(top, z0, z1, deep=0.20):
    """A band of windows right round a walked line: long teal lights between groups of three white bars."""
    g = offset(top, deep)
    for i in range(len(top) - 1):
        F, ln = face(top[i], top[i + 1])
        G, _ = face(g[i], g[i + 1])
        P = lambda q, z: v3(q, z)  # noqa: E731
        a, b, ga, gb = top[i], top[i + 1], g[i], g[i + 1]
        quad("Stone", P(a, z0), P(b, z0), P(gb, z0), P(ga, z0), dirty(L(COPING), 0.2), 0.3, want=Z)
        quad("Stone", P(a, z1), P(b, z1), P(gb, z1), P(ga, z1), SHADOW, 0.3, want=-Z)
        n = max(1, round(ln / 5.0))
        edges = [0.0]
        for j in range(n):
            m = ln * (j + 0.5) / n
            edges += [m - 0.55, m, m + 0.55]
        edges.append(ln)
        if n == 1 and ln < 3.0:
            edges = [0.0, ln / 2, ln]
        r = glass_room()
        for k in range(len(edges) - 1):
            e0, e1 = edges[k], edges[k + 1]
            if (k % 3) == 1:
                r = glass_room()
            tip = RNG.uniform(-0.01, 0.01), RNG.uniform(-0.01, 0.01), 1
            f0, f1 = e0 / ln, e1 / ln
            q0, q1 = np.asarray(ga) * (1 - f0) + np.asarray(gb) * f0, np.asarray(ga) * (1 - f1) + np.asarray(gb) * f1
            gp("Glass", [P(q0, z0), P(q1, z0), P(q1, z1), P(q0, z1)], (112, 160, 156), r, normals=[F.dir(*tip)] * 4, want=F.n)
        h = z1 - z0
        for f in (0.0, 0.30, 0.70, 1.0):
            v = min(max(z0 + h * f, z0 + 0.05), z1 - 0.05)
            F.bar("Enamel", 0, ln, v - 0.035, v + 0.035, -deep, -deep + 0.09, WHITE, 0.45, "FTB")
        for e in edges[1:-1]:
            F.bar("Enamel", e - 0.035, e + 0.035, z0, z1, -deep, -deep + 0.11, WHITE, 0.45, "FLR")


def glass_room(lit=0.45):
    on = RNG.random() < lit
    for _ in range(99):
        r = RNG.uniform(0.79, 0.995)
        if ((r * 7.31 + 0.17) % 1.0 >= 0.45) == on:
            return r
    return 0.9


def tier(top, foot, band=None, field=True):
    """One of the shell's terraces: the walls under a walked parapet, with a band of windows near the foot."""
    capping(top, back=2.3)
    low = CAPH + GROOVE
    for i in range(len(top) - 1):
        a, b = top[i], top[i + 1]
        F, ln = face(a, b)
        t = lambda u: a[2] + (b[2] - a[2]) * u / ln  # noqa: E731
        w = stains(ln * 7 + i, t)
        if band:
            z0, z1 = band
            clad(F, [(0, foot), (ln, foot), (ln, z0), (0, z0)], wear=w)
            clad(F, [(0, z1), (ln, z1), (ln, b[2] - low), (0, a[2] - low)], wear=w)
        else:
            clad(F, [(0, foot), (ln, foot), (ln, b[2] - low), (0, a[2] - low)], wear=w)
    if band:
        ribbon(top, *band)


def surface(pts, colour, kind="Stucco", alpha=0.35, holes=()):
    """A roof or deck: any outline, its heights as they come."""
    P = [v3(q) for q in pts]
    loops = [P] + [[v3(q) for q in h] for h in holes]
    al = [q for lp in loops for q in lp]
    for t in tessellate_polygon([[Vector((q[0], q[1], 0)) for q in lp] for lp in loops]):
        q = [al[i] for i in t]
        if np.linalg.norm(np.cross(q[1] - q[0], q[2] - q[0])) > 1e-4:
            gp(kind, q, colour, alpha, want=Z)


def under(pts, drop=0.2):
    """A roof's underside, seen up through the glass."""
    P = [lift(q, -drop) for q in pts]
    for t in tessellate_polygon([[Vector((q[0], q[1], 0)) for q in P]]):
        gp("Lobby", [P[i] for i in t], (226, 220, 206), 0.4, want=-Z)


def deck(top, extra=(), drop=1.05, holes=()):
    """The membrane behind a parapet."""
    q = [lift(p, -drop) for p in offset(top, 0.5)]
    surface(list(q) + [v3(e) for e in extra], dirty(L(DECK), 0.10), holes=holes)


def standing(pts, across, w=1.9, colour=ROOF):
    """A sloping roof face (4 corners) laid in long strips running along `across`, with fine seams."""
    P = [v3(q) for q in pts]
    n = np.cross(P[1] - P[0], P[2] - P[0])
    n = n / np.linalg.norm(n)
    if len(P) == 4 and abs((P[3] - P[0]) @ n) > 0.03:              # twisted: two flat halves
        standing(P[:3], across, w, colour)
        standing([P[0], P[2], P[3]], across, w, colour)
        return
    n = n if n[2] > 0 else -n
    e = v3(across) - v3(across) @ n * n
    e = e / np.linalg.norm(e)
    f = np.cross(n, e)
    o = P[0]
    q = [(float((p - o) @ e), float((p - o) @ f)) for p in P]
    F = Face((0, 0, 0), (1, 0))
    F.p = lambda u, v, d=0.0: o + e * u + f * v + n * d
    F.dir = lambda u, v, d: n if d else e
    clad(F, q, colour, w=14.0, h=w, kind="Stucco", spread=0.022, gap=0.03, alpha=0.3, back=(150, 150, 146), v0=min(b for _, b in q))


def roof_edge(line, foot, drop=0.0):
    """The walls under the main roof's edge."""
    tier([lift(p, drop) for p in line], foot)


def lean_wall(pts, a, b, c, out, colour=GRANITE, inner=False):
    """A flat wall in any plane: pts in space, the plane through a, b, c."""
    F = Plane(a, b, c, out)
    poly = [F.at(p) for p in pts]
    clad(F, poly, colour, wear=lambda u, v: 0.05 + 0.2 * streak(u * 1.7))
    if inner:
        F.poly("Lobby", [(a, b, -0.32) for a, b in poly], (226, 216, 196), 0.55, want=(0, 0, -1), tris=tris_of(poly))
        k = 1 if area(poly) > 0 else -1
        for i in range(len(poly)):
            (u0, v0), (u1, v1) = poly[i - 1], poly[i]
            F.poly("Stone", [(u0, v0, 0), (u1, v1, 0), (u1, v1, -0.32), (u0, v0, -0.32)], colour, 0.3, want=(k * (v1 - v0), k * (u0 - u1), 0))
    return F


# --- Glass boxes ------------------------------------------------------------------------------------
def glazing(a, b, c, d, cols, rows, tint=TEAL, bar=0.085, out=0.12, alpha=0.1, big=0, skip=None):
    """A curtain wall on the four corners foot left, foot right, head right, head left (seen from outside)."""
    a, b, c, d = (v3(q) for q in (a, b, c, d))
    P = lambda s, t: (a * (1 - s) + b * s) * (1 - t) + (d * (1 - s) + c * s) * t  # noqa: E731
    n = np.cross(b - a, d - a)
    n = n / np.linalg.norm(n)
    for i in range(cols):
        for j in range(rows):
            if skip and skip(i, j):
                continue
            q = [P(i / cols, j / rows), P((i + 1) / cols, j / rows), P((i + 1) / cols, (j + 1) / rows), P(i / cols, (j + 1) / rows)]
            tip = n + np.array([RNG.gauss(0, 0.006) for _ in range(3)])
            gp("Clear", q, tone(tint, 0.05, 0.02), alpha, normals=[tip / np.linalg.norm(tip)] * 4, want=n)

    def rail(p, q, w, o, inn=0.06):
        e = q - p
        e /= np.linalg.norm(e)
        s = np.cross(n, e)
        for (x0, y0), (x1, y1), m in (((-w, o), (w, o), n), ((w, o), (w, -inn), s), ((-w, -inn), (-w, o), -s), ((w, -inn), (-w, -inn), -n)):
            gp("Enamel", [p + s * x0 + n * y0, p + s * x1 + n * y1, q + s * x1 + n * y1, q + s * x0 + n * y0], WHITE, 0.32, want=m)
    for j in range(rows + 1):
        rail(P(0, j / rows), P(1, j / rows), bar / 2, out)
    for i in range(cols + 1):
        k = 1.5 if big and i % big == 0 else 1.0
        rail(P(i / cols, 0), P(i / cols, 1), bar / 2 * k, out * 1.15)
    return n


def slab(poly, z0, z1, side, top, under, kind="Lobby", glow=(0.2, 0.2, 0.2)):
    """A flat slab of any outline (plan, counter-clockwise or not)."""
    p = [(q[0], q[1]) for q in poly]
    if area(p) < 0:
        p = p[::-1]
    t = tris_of(p)
    if top is not None:
        gp(kind, [v3(q, z1) for q in p], top, glow[1], want=Z, tris=t)
    if under is not None:
        gp(kind, [v3(q, z0) for q in p], under, glow[2], want=-Z, tris=t)
    if side is not None:
        for i in range(len(p)):
            F, ln = face(p[i - 1], p[i])
            if ln > 1e-4:
                F.flat(kind, 0, ln, z0, z1, 0, side, glow[0])


def bulb(p, r=0.05, colour=WARM, sides=6):
    """A lamp's own light: an octahedron or so."""
    p = np.asarray(p, float)
    lathe("Neon", p[:2], [(0.0, p[2] - r), (r, p[2]), (0.0, p[2] + r)], colour, 1.0, sides)


def handrail(path, h=1.05, posts=1.5, colour=STEEL, kind="Enamel", lines=4):
    path = [v3(p) for p in path]
    tube(kind, [lift(p, h) for p in path], 0.028, colour, 0.3, 6)
    for k in range(lines):
        tube(kind, [lift(p, 0.16 + (h - 0.24) * k / max(1, lines - 1)) for p in path], 0.010, colour, 0.35, 3)
    for a, b in zip(path[:-1], path[1:]):
        n = max(1, round(np.linalg.norm(b - a) / posts))
        for i in range(n + 1):
            q = a + (b - a) * i / n
            tube(kind, [q, lift(q, h)], 0.020, colour, 0.35, 5)


def lobby(a, b, deep, z0, z1, levels, wall=CREAM, seed=1, stairs=(), front=2.6, left=lambda d: 0.0, right=lambda d: 0.0, head=0.35, on=0.0):
    """The foyers behind a great glass wall whose foot runs from a to b: a back wall `deep` in,
    galleries with white fronts and glass rails at `levels`, columns, lamps in rows. left, right: how far
    its ends stand in from a and b at each depth; head: how far in the glass is at the ceiling."""
    F, ln = face(a, b)
    q = lambda u, d: F.p(u, 0, d)  # noqa: E731
    rnd = random.Random(seed)
    # the back wall: tall timber-coloured bays between pale piers, doors to the hall at every level
    e0, e1 = left(deep), ln - right(deep)
    n = max(2, round((e1 - e0) / 5.2))
    for i in range(n):
        u0, u1 = e0 + (e1 - e0) * i / n, e0 + (e1 - e0) * (i + 1) / n
        F.bar("Lobby", u0, u0 + 0.7, z0, z1, -deep, -deep + 0.35, (232, 224, 206), 0.75, "FLR")
        F.flat("Lobby", u0 + 0.7, u1, z0, z1, -deep, wall, 0.85)
        if i == 0 and on:                                        # on to the cheek wall beside it
            F.flat("Lobby", u0 - on, u0 + 0.1, z0 - 0.5, z1 + 1.0, -deep, wall, 0.85)
        for z in [z0] + list(levels):
            m = (u0 + u1 + 0.7) / 2
            F.bar("Lobby", m - 1.0, m + 1.0, z, z + 2.6, -deep, -deep + 0.05, (126, 74, 44), 0.45, "FLRT")
            F.bar("Lobby", m - 0.02, m + 0.02, z, z + 2.6, -deep + 0.05, -deep + 0.07, (60, 36, 24), 0.3, "F")
    for k, z in enumerate([z0] + list(levels) + [z1]):
        d0 = 0.35 if z == z0 else head if z == z1 else front
        l0, l1 = left(d0), ln - right(d0)
        p = [q(l0, -d0), q(l1, -d0), q(e1, -deep), q(e0, -deep)]
        slab(p, z - 0.42, z, (240, 238, 230), (150, 112, 84), (238, 226, 202), glow=(0.8, 0.45, 0.95))
        if z == z1:                                              # up to the hood over the glass
            F.poly("Lobby", [(l0, z, -d0), (l1, z, -d0), (l1, z + 0.95, -d0), (l0, z + 0.95, -d0)], (240, 238, 230), 0.6, want=(0, 0, 1))
            F.poly("Lobby", [(l0, z, -d0 - 0.02), (l1, z, -d0 - 0.02), (l1, z + 0.95, -d0 - 0.02), (l0, z + 0.95, -d0 - 0.02)], (240, 238, 230), 0.6, want=(0, 0, -1))
        if z not in (z0, z1):
            F.bar("Lobby", l0, l1, z, z + 0.30, -front - 0.08, -front, (244, 242, 236), 0.85, "FTK")
            F.poly("Clear", [(l0, z + 0.30, -front - 0.04), (l1, z + 0.30, -front - 0.04), (l1, z + 1.0, -front - 0.04), (l0, z + 1.0, -front - 0.04)], (206, 226, 222), 0.05)
            tube("Enamel", [F.p(l0, z + 1.03, -front - 0.04), F.p(l1, z + 1.03, -front - 0.04)], 0.03, STEEL, 0.3, 6)
        if z != z0:
            m = max(2, round(ln / 2.45))
            for i in range(m):
                for d in ((front + 0.7, front + 3.4) if z != z1 else (head + 1.3, head + 4.1)):
                    if d < deep - 0.5:
                        bulb(q(left(d) + 0.6 + (ln - left(d) - right(d) - 1.2) * (i + 0.5) / m, -d) + Z * (z - 0.60), 0.075)
    for i in range(1, max(2, round(ln / 7.8))):
        c = q(ln * i / max(2, round(ln / 7.8)), -front - 0.75)
        lathe("Lobby", c[:2], [(0.36, z0), (0.36, z1 - 0.42)], (240, 236, 226), 0.8, 14)
    for (u0, u1, k) in stairs:                                  # long flights between the galleries
        zz = [z0] + list(levels)
        if k + 1 < len(zz):
            flight(F, u0, u1, zz[k], zz[k + 1], -front + 0.1, -front + 1.7)


def flight(F, u0, u1, z0, z1, d0, d1, kind="Lobby", tread=(196, 176, 150), bulbs=0.0):
    """A straight stair along a face from (u0, z0) up to (u1, z1)."""
    n = max(3, round((z1 - z0) / 0.165))
    du, dz = (u1 - u0) / n, (z1 - z0) / n
    s = 1 if du > 0 else -1
    for i in range(n):
        a, b = u0 + du * i, u0 + du * (i + 1)
        F.poly(kind, [(a, z0 + dz * (i + 1), d0), (b, z0 + dz * (i + 1), d0), (b, z0 + dz * (i + 1), d1), (a, z0 + dz * (i + 1), d1)], tread, 0.5, want=(0, 1, 0))
        F.poly(kind, [(a, z0 + dz * i, d0), (a, z0 + dz * i, d1), (a, z0 + dz * (i + 1), d1), (a, z0 + dz * (i + 1), d0)], tread, 0.4, want=(-s, 0, 0))
    for d, w in ((d0, -1), (d1, 1)):
        F.poly(kind, [(u0, z0 - 0.25, d), (u1, z1 - 0.25, d), (u1, z1 + 0.25, d), (u0, z0 + 0.25, d)], (240, 238, 230), 0.8, want=(0, 0, w))
        F.poly(kind, [(u0, z0 - 0.25, d - 0.04 * w), (u1, z1 - 0.25, d - 0.04 * w), (u1, z1 + 0.25, d - 0.04 * w), (u0, z0 + 0.25, d - 0.04 * w)], (240, 238, 230), 0.8, want=(0, 0, -w))
        tube("Enamel", [F.p(u0, z0 + 1.0, d), F.p(u1, z1 + 1.0, d)], 0.028, STEEL, 0.3, 6)
        for i in range(0, n + 1, 4):
            tube("Enamel", [F.p(u0 + du * i, z0 + dz * i + 0.2, d), F.p(u0 + du * i, z0 + dz * i + 1.0, d)], 0.014, STEEL, 0.3, 4)
        if bulbs:
            m = max(2, round(math.hypot(u1 - u0, z1 - z0) / bulbs))
            for i in range(m + 1):
                bulb(F.p(u0 + (u1 - u0) * i / m, z0 + (z1 - z0) * i / m + 0.92, d + 0.05 * w), 0.034, (255, 170, 70))
    F.poly(kind, [(u0, z0 - 0.25, d0), (u1, z1 - 0.25, d0), (u1, z1 - 0.25, d1), (u0, z0 - 0.25, d1)], (232, 222, 202), 0.9, want=(0, -1, 0))


def lerp_ring(rings, z):
    for (p, a), (q, b) in zip(rings[:-1], rings[1:]):
        if z <= b + 1e-6:
            f = (z - a) / (b - a)
            return [tuple(np.array(s) * (1 - f) + np.array(t) * f) for s, t in zip(p, q)]
    return rings[-1][0]


def stair_tower(rings, front, side, rows, sides=(0, 1, 3), roof=True, flights=0, walls=(2,)):
    """A glazed stair tower from rings (front edge 0-1, then round): its bars, stairs and lamps."""
    for (p, z0), (q, z1) in zip(rings[:-1], rings[1:]):
        r = max(1, round(rows * (z1 - z0) / (rings[-1][1] - rings[0][1])))
        flip = area([(x, y) for x, y in p]) < 0
        for k in sides:
            i, j = (k, (k + 1) % 4) if not flip else ((k + 1) % 4, k)
            glazing(v3(p[i], z0), v3(p[j], z0), v3(q[j], z1), v3(q[i], z1), front if k in (0, 2) else side, r)
    p, z = rings[-1]
    if roof:
        c = np.mean(p, 0)
        out = [tuple(c + (np.array(q) - c) * 1.03) for q in p]
        slab(out, z - 0.05, z + 0.32, (222, 222, 216), (208, 207, 200), (210, 210, 204), "Stucco", (0.3, 0.3, 0.3))
    z0, z1 = rings[0][1], rings[-1][1]
    if flights:
        dz = (z1 - z0 - 1.4) / flights
        for i in range(flights):
            z = z0 + dz * i
            p = lerp_ring(rings, z + dz)
            if area([(x, y) for x, y in p]) < 0:
                a, b, c = np.array(p[1]), np.array(p[0]), np.array(p[3])
            else:
                a, b, c = np.array(p[0]), np.array(p[1]), np.array(p[2])
            F, ln = face(a, b)
            deep = abs(float((c - b) @ F.n[:2]))
            lane = (0.45, 0.45 + min(1.5, deep / 2 - 0.6)) if i % 2 == 0 else (deep / 2 + 0.1, min(deep - 0.3, deep / 2 + 1.6))
            e0, e1 = 1.5, ln - 1.5
            if i % 2:
                e0, e1 = e1, e0
            flight(F, e0, e1, z + 0.05, z + dz + 0.05, -lane[1], -lane[0], bulbs=0.42)
            for u0, u1 in (((e1, ln - 0.25) if e1 > e0 else (0.25, e1)),):       # the landing at its head
                F.bar("Lobby", u0, u1, z + dz - 0.2, z + dz + 0.05, -deep + 0.3, -0.35, (238, 232, 218), 0.7, "FTBLRK")
                handrail([F.p(u0, z + dz + 0.05, -0.38), F.p(u1, z + dz + 0.05, -0.38)])
        p0, p1 = rings[0][0], rings[-1][0]
        for k in walls:                                          # the walls behind
            a, b = (k, (k + 1) % 4)
            for (q0, h0), (q1, h1) in zip(rings[:-1], rings[1:]):
                i0, i1 = (np.array(q0) * 0.985 + np.mean(q0, 0) * 0.015, np.array(q1) * 0.985 + np.mean(q1, 0) * 0.015)
                gp("Lobby", [v3(i0[a], h0), v3(i0[b], h0), v3(i1[b], h1), v3(i1[a], h1)], (226, 210, 178), 0.8, want=v3(np.mean(p0, 0) - (np.array(p0[a]) + np.array(p0[b])) / 2, 0))


# --- Letters ------------------------------------------------------------------------------------------
def sign(F, s, uc, v, cap, d=0.09, colour=(244, 245, 246), kind="Enamel", alpha=0.35, font="GillSans.ttc", wide=1.0, deep=0.08, slant=0.0):
    """Raised letters: faces at d, with sides (`deep` back)."""
    tris, w = text_shape(s, font)
    edge = {}
    for t in tris:
        q = [(uc + (x - w / 2) * cap * wide + slant * y * cap, v + y * cap) for x, y in t]
        F.poly(kind, [(a, b, d) for a, b in q], colour, alpha, want=(0, 0, 1))
        if deep:
            if area(q) < 0:
                q = q[::-1]
            r = [(round(a, 4), round(b, 4)) for a, b in q]
            for i in range(3):
                e = (r[i - 1], r[i])
                if (e[1], e[0]) in edge:
                    del edge[(e[1], e[0])]
                else:
                    edge[e] = True
    for (a, b) in edge:
        F.poly(kind, [(a[0], a[1], d - deep), (b[0], b[1], d - deep), (b[0], b[1], d), (a[0], a[1], d)], dirty(L(colour), 0.25), alpha, want=(b[1] - a[1], a[0] - b[0], 0))
    return w * cap * wide


class Bent(Face):
    """A face along a curved line in plan: u its length, d out on the right."""
    def __init__(self, line):
        self.q = np.array([p[:2] for p in line], float)
        self.t = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(self.q, axis=0), axis=1))])
        self.ln = float(self.t[-1])

    def frame(self, u):
        i = int(np.clip(np.searchsorted(self.t, u) - 1, 0, len(self.t) - 2))
        e = self.q[i + 1] - self.q[i]
        e = e / np.linalg.norm(e)
        return self.q[i] + e * (u - self.t[i]), e

    def p(self, u, v, d=0.0):
        o, e = self.frame(u)
        return np.array([o[0] + e[1] * d, o[1] - e[0] * d, v])

    def dir(self, u, v, d):
        _, e = self.frame(self.ln / 2)
        q = np.array([e[0] * u + e[1] * d, e[1] * u - e[0] * d, v])
        return q / max(np.linalg.norm(q), 1e-9)


def bent_sign(line, s, uc, v, cap, d, colour, font="GillSans.ttc", kind="Enamel", alpha=0.35):
    F = Bent(line)
    tris, w = text_shape(s, font)
    for t in tris:
        q = [(uc + (x - w / 2) * cap, v + y * cap) for x, y in t]
        _, e = F.frame(sum(a for a, _ in q) / 3)
        for k, c in ((d, colour), (d - 0.05, dirty(L(colour), 0.5))):
            gp(kind, [F.p(a, b, k) for a, b in q], c, alpha, want=(e[1], -e[0], 0))


def strip(outer, inner, z0, z1, colour, kind="Stone", alpha=0.2, faces="OITB", course=None, top=None):
    """A wall between two walked lines with the same number of points: Out, In, Top, Bottom faces."""
    for i in range(len(outer) - 1):
        a, b, c, d = outer[i], outer[i + 1], inner[i + 1], inner[i]
        F, ln = face(a, b)
        col = tone(colour, 0.02, 0.005)
        if "O" in faces:
            if course:
                clad(F, [(0, z0), (ln, z0), (ln, z1), (0, z1)], colour, w=max(0.8, ln), h=course, kind=kind, alpha=alpha, v0=z0)
            else:
                F.flat(kind, 0, ln, z0, z1, 0, col, alpha)
        if "I" in faces:
            quad(kind, v3(c, z0), v3(d, z0), v3(d, z1), v3(c, z1), col, alpha, want=-F.n)
        if "T" in faces:
            quad(kind, v3(a, z1), v3(b, z1), v3(c, z1), v3(d, z1), dirty(L(top or colour), 0.12), alpha, want=Z)
        if "B" in faces:
            quad(kind, v3(a, z0), v3(b, z0), v3(c, z0), v3(d, z0), dirty(L(colour), 0.1), alpha, want=-Z)
    if "E" in faces:
        for k in (0, -1):
            a, b = outer[k], inner[k]
            e = np.array(outer[1 if k == 0 else -2][:2]) - np.array(a[:2])
            quad(kind, v3(a, z0), v3(b, z0), v3(b, z1), v3(a, z1), colour, alpha, want=(-e[0], -e[1], 0))


# --- The two halls -------------------------------------------------------------------------------------
def knight():
    a = A
    fall = lambda p, q: v3(q) - v3(p)  # noqa: E731
    # roofs
    standing((a.R1, a.R4, a.R3, a.R2), fall(a.R4, a.R3))
    gp("Stucco", [a.R2, a.R3, a.N2], L(ROOF), 0.3, want=Z)
    standing((a.R4, a.F1, a.F2, a.R3), fall(a.R4, a.R3))
    standing((a.F1, a.F4, a.F3, a.F2), fall(a.F1, a.F2))
    standing((a.C1, a.C1T, a.F4B, a.F1), fall(a.C1, a.C1T), 1.2)
    standing((a.D1, a.D1T, a.F3B, a.F2), fall(a.D1, a.D1T), 1.2)
    for q in ((a.F2, a.D1, a.R3), (a.R4, a.C1, a.F1)):               # the roof out to the wings
        gp("Stucco", [lift(k, -0.04) for k in q], L(ROOF), 0.3, want=Z)
    skylight(a.K_SKY, (a.F1, a.F4, a.F3, a.F2))
    # the roof's own edges, west and east (the west one is the tall flush wall by the glass box)
    fold_w, fold_e = a.K_B[0], a.K_B[-1]
    tier([a.N1[:2] + (a.R1[2],), a.R4[:2] + (a.R4[2],)], 4.0)
    tier([a.R4, a.C1, a.C1T], 23.0)
    tier([a.D1T, a.D1, a.R3], 23.0)
    tier([a.R3, a.N2], 5.0)
    # the fly tower: its south wall leans, and carries the sign
    F = lean_wall([a.F4B, a.F3B, a.F3, a.F4], a.F4B, a.F3B, a.F4, (0.4, -1, 0.2))
    capping([a.F1, a.F4, a.F3, a.F2], hung=True)
    for top0, top1, foot in ((a.F1, a.F4, a.F4B), (a.F3, a.F2, a.F3B)):
        p, q = v3(top0), v3(top1)
        o = np.cross((q - p), Z)
        base = v3(top0 if foot is a.F4B else top1, 24.0)
        pts = [p, q, v3(foot), base] if foot is a.F4B else [p, q, base, v3(foot)]
        lean_wall([p - Z * 0.9, q - Z * 0.9, *pts[2:]], p, q, v3(foot), o)
    for p, q in ((a.F4, a.F4B), (a.F3, a.F3B)):                      # its corner stones
        tube("Stone", [lift(p, -0.9), v3(q)], 0.17, GRANITE, 0.2, 8)
    u0, _ = F.at(a.F4B)
    u1, _ = F.at(a.F3B)
    m = (u0 + u1) / 2
    sign(F, "AdrienneArsht", m - 0.1, 37.0, 0.98, 0.16, font="Trebuchet MS Italic.ttf")
    sign(F, "Center", m + 1.7, 35.6, 0.98, 0.16, font="Trebuchet MS Italic.ttf")
    # terraces
    kb = [(18.45, 7.2, a.K_B[0][2])] + a.K_B
    tier(kb, 13.5)
    deck(kb)
    ku, kl = [(18.4, 7.3, a.K_U[0][2])] + a.K_U + [(52.6, 27.4, a.K_U[-1][2])], [(17.9, 8.2, a.K_L[0][2])] + a.K_L + [(51.0, 30.8, a.K_L[-1][2])]
    tier(ku, 8.4, (11.95, 13.35))
    deck(ku)
    tier(kl, 5.2, (6.75, 8.15))
    deck(kl)
    vents([(36, -24, 0), (60, 8, 0), (62, 0, 0), (20, -30, 9.9), (31, -44, 9.9), (70, 0, 15.0)], None)
    # the glass box on the north, leaning out at its foot
    skin = ((a.G2B, a.G1B, a.G1, a.G2, 18, 18), (a.G1B, (a.N1[0], a.N1[1], a.G1B[2]), a.N1, a.G1, 6, 18))
    for q in skin:
        glazing(*q, big=0)
    lean_wall([(47.2, 38.5, 5.0), v3(a.N2), v3(a.G2), v3(a.G2B, 5.0)], v3(a.N2), v3(a.G2), v3(a.G2B, 5.9), (1, 0.4, 0), inner=True)
    surface([a.G1, a.G2, a.N2, a.R2, a.R1, a.N1], dirty(L(ROOF), 0.05))
    under([a.G1, a.G2, a.N2, a.R2, a.R1, a.N1])
    capping([lift(a.N2, 0), lift(a.G2, 0.35), lift(a.G1, 0.35), lift(a.N1, 0.1)], wide=0.8, back=0.7, hung=True)
    lobby((44.6, 41.6), (3.2, 40.4), 10.5, 6.0, 26.9, (10.6, 14.9, 19.2, 23.4), seed=3, front=4.7, left=lambda d: -0.4 * d + 0.3, right=lambda d: 0.7 + 0.55 * d, head=2.8,
          stairs=((6.0, 13.0, 0), (36.5, 29.5, 0), (14.0, 21.0, 1), (29.0, 22.0, 2), (8.0, 15.0, 3)))
    quad("Lobby", (10.0, 30.8, 6.0), (9.7, 26.0, 6.0), (9.7, 26.0, 27.4), (10.0, 30.8, 27.4), (226, 216, 196), 0.6, want=(-1, 0, 0))
    # stair towers
    stair_tower(a.TN, 6, 5, 13, flights=5, walls=(1, 2))
    stair_tower(a.TS, 8, 7, 12, flights=4)
    p = a.TS[0][0]                                                # its stone foot
    for i, j in ((3, 0), (0, 1), (1, 2)):
        F, ln = face(p[i], p[j])
        clad(F, [(0, 0), (ln, 0), (ln, 6.4), (0, 6.4)], wear=lambda u, v: 0.08)
        if i == 0:
            m = ln / 2
            F.bar("Enamel", m - 1.75, m + 1.75, 1.1, 4.0, 0.02, 0.10, (60, 62, 62), 0.4, "FLRT")
            door_row(F, m - 1.6, m + 1.6, 1.1, 3.8, 0.12, 4)
            sign(F, "ADRIENNE ARSHT CENTER", m, 4.75, 0.20, 0.05, (92, 90, 86), deep=0.03)
            sign(F, "KNIGHT CONCERT HALL", m, 4.42, 0.20, 0.05, (92, 90, 86), deep=0.03)
    side_tower(a.TW, a.TW_CAP)


def skylight(q, roof):
    """A glazed hatch on the roof face `roof` (4 corners, split as standing() does), on a kerb."""
    P = [v3(k) for k in roof]

    def high(x, y):
        out = []
        for a, b, c in ((P[0], P[1], P[2]), (P[0], P[2], P[3])):
            m = np.cross(b - a, c - a)
            z = a[2] - (m[0] * (x - a[0]) + m[1] * (y - a[1])) / m[2]
            if inside([a, b, c], x, y):
                return z
            out.append(z)
        return min(out)
    foot = [np.array([x, y, high(x, y)]) for x, y, _ in q]
    if area([(k[0], k[1]) for k in foot]) < 0:
        foot = foot[::-1]
    p = [lift(k, 0.42) for k in foot]
    gp("Curtain", p, (70, 92, 108), 0.02, want=Z)
    for i in range(4):
        a, b = foot[i], foot[(i + 1) % 4]
        e = b - a
        quad("Stucco", lift(a, -0.3), lift(b, -0.3), p[(i + 1) % 4], p[i], (176, 176, 172), 0.4, want=(e[1], -e[0], 0))
        tube("Enamel", [p[i], p[(i + 1) % 4]], 0.09, (168, 170, 170), 0.5, 4)
    for f in (0.33, 0.67):
        tube("Enamel", [p[0] * (1 - f) + p[1] * f, p[3] * (1 - f) + p[2] * f], 0.04, (168, 170, 170), 0.5, 4)


def vents(at, _):
    for i, (x, y, z) in enumerate(at):
        if z:
            lathe("Enamel", (x, y), [(0.22, z - 1.5), (0.22, z + 0.55), (0.34, z + 0.60), (0.30, z + 0.75), (0.0, z + 0.85)], (150, 152, 150), 0.6, 10)


def door_row(F, u0, u1, v0, v1, d, n, frame=(70, 72, 72)):
    """Glazed doors with bars and pulls."""
    w = (u1 - u0) / n
    r = glass_room(1.0)
    for i in range(n):
        a, b = u0 + w * i, u0 + w * (i + 1)
        F.poly("Glass", [(a, v0, d), (b, v0, d), (b, v1, d), (a, v1, d)], (120, 160, 156), r, want=(0, 0, 1))
        F.bar("Enamel", a, a + 0.07, v0, v1, d, d + 0.06, frame, 0.4, "FLR")
        F.bar("Enamel", b - 0.07, b, v0, v1, d, d + 0.06, frame, 0.4, "FLR")
        for z, h in ((v0, 0.22), (v0 + 2.25, 0.08), (v1 - 0.08, 0.08)):
            F.bar("Enamel", a + 0.07, b - 0.07, z, z + h, d, d + 0.05, frame, 0.4, "FTB")
        x = b - 0.16 if i % 2 == 0 else a + 0.16
        tube("Enamel", [F.p(x, v0 + 0.85, d + 0.10), F.p(x, v0 + 1.45, d + 0.10)], 0.018, STEEL, 0.25, 5)


def side_tower(rings, cap):
    """The west/east stair towers over the plaza: glass tapering up the wall, two round balconies, a small lantern on top."""
    def turned(rr):
        return rr if area(rr[0][0]) > 0 else [([p[1], p[0], p[3], p[2]], z) for p, z in rr]
    rings, cap = turned(rings), turned(cap)
    glass = lambda rr, c, s, r: stair_tower(rr, c, s, r, sides=(0, 1, 3), flights=0)  # noqa: E731
    glass(rings, 6, 3, 14)
    glass(cap, 3, 1, 1)
    z0, z1 = rings[0][1], rings[-1][1]
    p0, p1 = rings[0][0], rings[-1][0]
    n = v3(np.mean(p0[:2], 0) - np.mean(p0[2:], 0), 0)
    n /= np.linalg.norm(n)
    e = v3(np.array(p0[1]) - np.array(p0[0]), 0)
    e /= np.linalg.norm(e)
    gp("Lobby", [v3(p0[2], z0) + n * 0.7, v3(p0[3], z0) + n * 0.7, v3(p1[3], z1) + n * 0.7, v3(p1[2], z1) + n * 0.7], (230, 216, 188), 0.85, want=n)
    for z in (z0 + 4.2, z0 + 8.6, z0 + 13.0):                     # its floors, their lamps
        p = lerp_ring(rings, z)
        c = np.mean(p, 0)
        q = [tuple(c + (np.array(k) - c) * 0.96) for k in p]
        slab(q, z - 0.3, z, (240, 236, 226), (150, 112, 84), (236, 224, 200), glow=(0.8, 0.4, 0.9))
        for f in (0.2, 0.4, 0.6, 0.8):
            b = np.array(p[0]) * (1 - f) + np.array(p[1]) * f
            bulb(v3(b, z - 0.42) - n * 1.0, 0.06)
    for z in (z0 + 4.2, z0 + 11.2):                               # the balconies
        p = lerp_ring(rings, z)
        m = v3((np.array(p[0]) + np.array(p[1])) / 2, z)
        ring = [m + (e * math.cos(t) * 1.9 + n * (0.05 + 1.35 * math.sin(t))) for t in np.linspace(PI, 0, 13)]
        slab([q[:2] for q in ring], z - 0.32, z, (236, 236, 230), (190, 186, 176), (226, 224, 216), "Stucco", (0.3, 0.3, 0.3))
        for k in range(12):
            a, b = ring[k], ring[k + 1]
            o = (a + b) / 2 - m
            quad("Stucco", a, b, lift(b, 0.55), lift(a, 0.55), (240, 240, 235), 0.3, want=o)
            quad("Stucco", a - n * 0.06, b - n * 0.06, lift(b, 0.55) - n * 0.06, lift(a, 0.55) - n * 0.06, (240, 240, 235), 0.3, want=-o)
        handrail(ring, 1.08, 0.9, lines=2)


def ziff():
    a = A
    fall = lambda p, q: v3(q) - v3(p)  # noqa: E731
    standing((a.B1, a.B2, a.B3, a.B4), fall(a.B4, a.B3), colour=(196, 198, 196))
    skylight(a.Z_SKY, (a.B1, a.B2, a.B3, a.B4))
    standing((a.B4, a.B3, a.B5, a.B6), fall(a.B4, a.B3))
    standing((a.B6, a.B5, a.B7, a.B8), fall(a.B6, a.B5))
    standing((a.B8, a.B7, a.T1, a.T2), fall(a.B8, a.B7))
    standing((a.Q1, a.Q2, a.Q3, a.Q4), fall(a.Q1, a.Q4), 1.6)
    standing((a.E0, a.E1, a.E2, a.T1), fall(a.E1, a.E2), 1.6)
    for p, q in ((a.B4, a.B3), (a.B6, a.B5), (a.B8, a.B7)):       # the dark gutters between
        e = v3(q) - v3(p)
        s = np.cross(Z, e)
        s /= np.linalg.norm(s)
        gp("Stucco", [v3(p) + s * 0.22 + Z * 0.05, v3(p) - s * 0.22 + Z * 0.05, v3(q) - s * 0.22 + Z * 0.05, v3(q) + s * 0.22 + Z * 0.05], (92, 92, 90), 0.5, want=Z)
    tier([a.B2, a.B1, a.B4, a.B6, a.B8, a.T2], 26.0)              # the main roof's walls, round by the west
    tier([a.T1, a.B7, a.B5, a.B3, a.B2], 26.0)
    surface([a.Q3, a.H1, a.H2, a.H3, a.E2, a.T1, a.T2, a.Q4], dirty(L(ROOF), 0.06))
    under([a.Q3, a.H1, a.H2, a.H3, a.E2, a.T1, a.T2, a.Q4])
    # the terraces, walked clockwise from the plaza side round the north to the south-west (outside on the right)
    die = lambda k: k + [(-79.65, -23.4, k[-1][2])]                  # on into the tall wall  # noqa: E731
    z2, z3, z4, z5 = (list(reversed(k)) for k in (a.Z_2, die(a.Z_3), die(a.Z_4), a.Z_5))
    tier(z2, 18.0)
    deck(z2)
    tier(z3, 11.5)
    deck(z3, holes=[[(x, y, 25.0) for x, y in a.WELL]])
    well(a.WELL)
    tier(z4, 9.0, (11.95, 13.30))
    deck(z4)
    tier(z5, 5.2, (6.75, 8.15))
    deck(z5)
    c5 = right_way(die(a.Z_5C), (-50.0, -15.0))
    tier(c5, 5.2, (6.75, 8.15))
    # the deck between the curve, the screens' box and the fourth terrace
    surface([(-39.9, 28.0, 10.6)] + [lift(p, -1.05) for p in a.Z_5C[1:]] + [(-82.0, -18.0, 10.6), (-76.0, 19.5, 10.6), (-75.5, 48.2, 10.6), (-59.4, 50.2, 10.6), (-40.2, 50.2, 10.6)], dirty(L(DECK), 0.1))
    # beside the screens' box, and the strip roof by the glass: its side, and the gutter to the main roof
    F, ln = face((-39.6, 25.9), (-39.6, 29.1))
    clad(F, [(0, 4.0), (ln, 4.0), (ln, 11.7), (0, 11.7)])
    F, ln = face(a.Q1, a.Q2)
    clad(F, [(-2.0, 28.0), (ln, 28.0), (ln, a.Q2[2]), (0, a.Q1[2]), (-2.0, a.Q1[2])])
    surface([lift(a.Q1, -0.05), lift(a.Q4, -0.05), (-102.4, -51.4, a.Q4[2]), (-113.2, -39.4, a.Q1[2])], dirty(L(ROOF), 0.3))
    # the south-west cheek beside the glass, with its five slots; and the tall plain wall over the plaza
    F = lean_wall([lift(a.Q2, -0.92), lift(a.H1, -0.92), v3(a.H1B, 4.0), v3(a.Q2, 4.0)], a.Q2, a.H1, a.H1B, (-1, -0.5, 0), inner=True)
    capping([a.Q2, a.H1])
    uh, _ = F.at(a.H1)
    for k in range(5):
        z = 9.4 + 4.35 * k
        F.bar("Enamel", uh - 4.6, uh - 0.9, z, z + 0.62, 0.0, 0.05, (178, 180, 180), 0.4, "FLRTB")
        F.flat("Glass", uh - 4.5, uh - 1.0, z + 0.08, z + 0.54, 0.055, (112, 160, 156), glass_room(0.8))
    # the sign high on the west wall
    F, ln = face(a.Z_2[1], a.Q2)
    sign(F, "AdrienneArsht", ln - 9.2, 31.0, 1.45, 0.16, font="Trebuchet MS Italic.ttf")
    sign(F, "Center", ln - 6.4, 29.05, 1.45, 0.16, font="Trebuchet MS Italic.ttf")
    F, ln = face(a.Z_3[3], a.Z_3[2])
    sign(F, "AdrienneArsht Center", ln * 0.45, 20.9, 0.95, 0.12, font="Trebuchet MS Italic.ttf")
    lean_wall([lift(a.E1, -0.92), lift(a.H3, -0.92), v3(a.H3B, 4.0), v3(a.E1, 4.0)], a.E1, a.H3, a.H3B, (1, 0.4, 0), inner=True)
    capping([a.H3, a.E1])
    side_tower(a.BT, a.BT_CAP)
    # the glass box on the south, leaning out at its head
    glazing(a.H1B, a.H2B, a.H2, a.H1, 20, 20)
    glazing(a.H2B, a.H3B, a.H3, a.H2, 6, 20)
    capping([lift(a.H1, 0.3), lift(a.H2, 0.3), lift(a.H3, 0.2)], wide=0.8, back=0.7, hung=True)
    lobby((-114.8, -56.4), (-64.6, -55.0), 11.0, 6.0, 28.2, (10.8, 15.4, 20.0, 24.6), seed=5, front=3.0, left=lambda d: -0.45 * d - 0.3, right=lambda d: 0.51 * d, head=-3.0, on=1.75,
          stairs=((5.0, 12.5, 0), (45.0, 37.5, 0), (14.0, 21.5, 1), (36.0, 28.5, 1), (22.0, 29.0, 2), (12.0, 19.0, 3)))
    logo()


def outward_is_right(line, towards):
    m = len(line) // 2
    e = np.array(line[m + 1][:2]) - np.array(line[m][:2])
    return float(np.array([e[1], -e[0]]) @ (np.array(towards) - np.array(line[m][:2]))) > 0


def logo():
    """The red banner hung inside the south glass: a frame, and the hall's stepped peak in waves."""
    a, b, c, d = (v3(q) for q in (A.H1B, A.H2B, A.H2, A.H1))
    P = lambda s, t: (a * (1 - s) + b * s) * (1 - t) + (d * (1 - s) + c * s) * t  # noqa: E731
    n = np.cross(b - a, d - a)
    n /= np.linalg.norm(n)
    red, pale = (196, 32, 48), (226, 230, 228)
    s0, s1, t0, t1 = 0.475, 0.655, 0.20, 0.80
    q = lambda x, y, o=0.0: P(s0 + (s1 - s0) * x, t0 + (t1 - t0) * y) + n * (0.012 + o)  # noqa: E731
    put_ = lambda pts, c, o: gp("Lobby", [q(x, y, o) for x, y in pts], c, 0.7, want=n)  # noqa: E731
    put_([(0, 0), (1, 0), (1, 1), (0, 1)], pale, 0.0)
    for r in ([(0.08, .06), (0.92, .06), (0.92, .12), (0.08, .12)], [(0.08, .80), (0.92, .80), (0.92, .86), (0.08, .86)], [(0.08, .12), (0.16, .12), (0.16, .80), (0.08, .80)], [(0.84, .12), (0.92, .12), (0.92, .80), (0.84, .80)]):
        put_(r, red, 0.015)
    for k in range(6):                                            # the peak, in bands that thin upward
        y, h = 0.16 + 0.095 * k, 0.062 - 0.003 * k
        x0, x1 = 0.20 + 0.035 * k, 0.80 - 0.035 * k
        m = 0.42 + 0.03 * k
        rise = 0.035 + 0.012 * k
        put_([(x0, y), (m, y + rise), (m, y + rise + h), (x0, y + h * 0.7)], red, 0.015)
        put_([(m, y + rise), (x1, y - 0.01), (x1, y + h * 0.7), (m, y + rise + h)], red, 0.015)
    tris, w = text_shape("Arsht", "GillSans.ttc")
    asp = 0.060 * (t1 - t0) * 24.0 / ((s1 - s0) * 52.0)
    for t in tris:
        put_([(0.08 + x * asp, 0.895 + y * 0.060) for x, y in t], red, 0.015)


def well(plan):
    """The open yard in the Ziff's third deck: walls, two chillers, a steel lattice over it."""
    p = plan if area(plan) > 0 else plan[::-1]
    for i in range(len(p)):
        F, ln = face(p[i], p[i - 1])
        F.bar("Stucco", 0, ln, 17.0, 24.6, -0.2, 0, (168, 166, 158), 0.5, "FKT")
    slab(p, 16.9, 17.0, None, (120, 118, 112), None, "Stucco", (0.6, 0.6, 0.6))
    for x, y in ((-111.0, 37.6), (-104.4, 35.0)):
        F = Face((x, y, 0), (0.85, 0.53))
        F.bar("Enamel", -4.2, 4.2, 17.0, 20.6, -1.6, 1.6, (92, 128, 112), 0.55, "FKLRT")
        for u in (-2.8, 0, 2.8):
            lathe("Enamel", F.p(u, 0, 0)[:2], [(1.05, 20.6), (1.05, 21.2), (0.9, 21.2), (0.86, 20.8), (0.0, 20.8)], (70, 98, 86), 0.5, 16)
        for k in range(12):
            F.bar("Enamel", -4.1 + 0.7 * k, -4.05 + 0.7 * k, 17.2, 20.4, 1.6, 1.66, (70, 98, 86), 0.5, "FLR")
    c = np.mean(p, 0)
    rim = [v3(q, 24.6) for q in p]
    steel = (196, 198, 196)
    for i in range(len(p)):
        a, b = rim[i - 1], rim[i]
        tube("Enamel", [a, b], 0.13, steel, 0.5, 6)
        tube("Enamel", [lift(a, -1.8), lift(a, 0)], 0.11, steel, 0.5, 6)
        m = (a + b) / 2
        inn = [v3(c + (q[:2] - c) * 0.55, 25.0) for q in (a, b)]
        tube("Enamel", [inn[0], inn[1]], 0.10, steel, 0.5, 6)
        for s, t in ((a, inn[0]), (m, inn[0]), (m, inn[1])):
            tube("Enamel", [s, t], 0.08, steel, 0.5, 5)
    A_ = [v3(c + (q[:2] - c) * 0.55, 25.0) for q in rim]
    for i in range(len(A_)):
        tube("Enamel", [A_[i], v3(c, 25.2)], 0.08, steel, 0.5, 5)


# --- The ground floor --------------------------------------------------------------------------------
BAY = 4.9
Z_HEAD = 4.75                                                     # the top of the pink band


def bay_part(w, pier):
    """One bay of the street walls, w wide, its pier at the left (in a part of its own)."""
    def make(F):
        half = pier / 2
        win0, win1 = half, w - half
        for u0, u1 in ((0, half), (w - half, w)):                 # half a pier at each end, in blocks
            for k in range(6):
                v0, v1 = 0.0 + 0.6 * k, 0.6 * (k + 1) - 0.012
                F.flat("Stone", u0, u1, v0, v1, 0.16, tone(PINK, 0.05, 0.03), 0.16)
            F.flat("Stone", u0, u1, 0, 3.6, 0.15, dirty(L(PINK), 0.4), 0.4)
        F.poly("Stone", [(half, 0, 0.16), (half, 0, -0.42), (half, 3.6, -0.42), (half, 3.6, 0.16)], dirty(L(PINK), 0.12), 0.2, want=(1, 0, 0))
        F.poly("Stone", [(w - half, 0, 0.16), (w - half, 0, -0.42), (w - half, 3.6, -0.42), (w - half, 3.6, 0.16)], dirty(L(PINK), 0.12), 0.2, want=(-1, 0, 0))
        F.bar("Stone", win0, win1, 0, 0.74, -0.42, -0.22, DARK, 0.5, "FT")
        F.bar("Enamel", win0, win1, 3.02, 3.6, -0.42, -0.30, (40, 38, 37), 0.25, "FB")
        F.poly("Stone", [(win0, 3.6, 0.0), (win1, 3.6, 0.0), (win1, 3.6, -0.42), (win0, 3.6, -0.42)], dirty(L(PINK), 0.3), 0.3, want=(0, -1, 0))
        # the white grid: four rows, a narrow pair in the middle
        c = (win0 + win1) / 2
        us = [win0, c - 0.42, c, c + 0.42, win1]
        vs = [0.74, 1.10, 1.72, 2.42, 3.02]
        for i in range(4):
            for j in range(4):
                F.flat("Glass", us[i], us[i + 1], vs[j], vs[j + 1], -0.36, (112, 150, 146), 0.9)
        for u in us:
            F.bar("Enamel", max(u - 0.035, win0), min(u + 0.035, win1), vs[0], vs[-1], -0.36, -0.27, WHITE, 0.4, "FLR")
        for v in vs:
            F.bar("Enamel", win0, win1, v - 0.03, v + 0.03, -0.36, -0.28, WHITE, 0.4, "FTB")
        # the pink band over it
        for k in range(3):
            u0, u1 = w * k / 3 + 0.007, w * (k + 1) / 3 - 0.007
            for v0, v1 in ((3.6, 4.16), (4.175, 4.70)):
                F.flat("Stone", u0, u1, v0, v1, 0.0, tone(PINK, 0.05, 0.03), 0.16)
        F.flat("Stone", 0, w, 3.6, 4.7, -0.02, dirty(L(PINK), 0.5), 0.4)
        F.poly("Stone", [(0, 3.6, 0.16), (half, 3.6, 0.16), (half, 3.6, 0), (0, 3.6, 0)], PINK, 0.3, want=(0, 1, 0))
        F.poly("Stone", [(w - half, 3.6, 0.16), (w, 3.6, 0.16), (w, 3.6, 0), (w - half, 3.6, 0)], PINK, 0.3, want=(0, 1, 0))
        F.bar("Stone", 0, w, 4.70, 4.80, -0.05, 0.10, dirty(L(PINK), 0.05), 0.2, "FTB")
    return part(make)


_BAYS = {}


def street_wall(a, b, pier=0.72):
    """A stretch of the podium: bays, and the grey wall over them."""
    F, ln = face(a, b)
    n = max(1, round(ln / BAY))
    w = ln / n
    key = round(w, 2)
    if key not in _BAYS:
        _BAYS[key] = [bay_part(w, pier) for _ in range(2)]
    for i in range(n):
        put(glazed(_BAYS[key][i % 2]), F, w * i, 0, tint=RNG.uniform(0.97, 1.03))
    grey_band(F, ln)
    wall_ends(F, ln)


def wall_ends(F, ln, foot=0.0):
    """The cut ends of a stretch of wall, seen past the corner where it meets the next."""
    for u, sg in ((0.0, -1), (ln, 1)):
        for v0, v1, d, c in ((foot, 3.6, 0.155, PINK), (3.6, 4.80, 0.0, PINK), (4.80, A.PODIUM, 0.0, GRANITE)):
            F.poly("Stone", [(u, v0, -0.6), (u, v0, d), (u, v1, d), (u, v1, -0.6)], dirty(L(c), 0.12), 0.2, want=(sg, 0, 0))


def glazed(p):
    """A part with rooms of its own behind its panes."""
    q = dict(p)
    P, N, C, U = q["Glass"]
    C = C.copy()
    C[:, 3] = glass_room(0.5)
    q["Glass"] = [P, N, C, U]
    return q


def grey_band(F, ln):
    clad(F, [(0, 4.80), (ln, 4.80), (ln, A.PODIUM - 0.14), (0, A.PODIUM - 0.14)], w=ln / max(1, round(ln / 1.6)), h=0.61, v0=4.80, d=-0.05, wear=stains(ln, lambda u: A.PODIUM))
    F.bar("Stone", 0, ln, A.PODIUM - 0.14, A.PODIUM, -0.5, 0.02, COPING, 0.3, "FTBK")
    F.flat("Stucco", 0, ln, 0, 0, 0, DECK, 0.4)


def pier_at(x, y, z1, e=(1, 0), w=0.82, z0=0.0, colour=PINK):
    """A free-standing pier of pink blocks."""
    F = Face((x, y, 0), e)
    h = 0.62
    n = max(1, round((z1 - z0) / h))
    for k in range(n):
        v0, v1 = z0 + (z1 - z0) * k / n, z0 + (z1 - z0) * (k + 1) / n - 0.014
        F.bar("Stone", -w / 2, w / 2, v0, v1, -w / 2, w / 2, tone(colour, 0.05, 0.03), 0.16, "FKLR")
    F.bar("Stone", -w / 2 + 0.012, w / 2 - 0.012, z0, z1, -w / 2 + 0.012, w / 2 - 0.012, dirty(L(colour), 0.45), 0.4, "FKLR")


def glass_front(a, b, z0, z1, doors=(), lit=0.9):
    """A set-back shopfront: tall panes in bronze-grey bars, pairs of doors where asked (fractions of its length)."""
    F, ln = face(a, b)
    if z0 > 0:
        F.flat("Stone", 0, ln, 0, z0, 0.02, DARK, 0.4)
    n = max(1, round(ln / 1.55))
    w = ln / n
    isdoor = {int(f * n) + k for f in doors for k in (0, 1)}
    fr = (104, 104, 102)
    r = glass_room(lit)
    for i in range(n):
        u0, u1 = w * i, w * (i + 1)
        if i % 4 == 0:
            r = glass_room(lit)
        if i in isdoor:
            door_row(F, u0, u1, z0, z0 + 2.5, 0.0, 1, fr)
            F.poly("Glass", [(u0, z0 + 2.5, 0), (u1, z0 + 2.5, 0), (u1, z1, 0), (u0, z1, 0)], (118, 156, 150), r, want=(0, 0, 1))
        else:
            tip = (RNG.uniform(-0.01, 0.01), RNG.uniform(-0.01, 0.01), 1)
            F.poly("Glass", [(u0, z0, 0), (u1, z0, 0), (u1, z1, 0), (u0, z1, 0)], (118, 156, 150), r, normals=[tip] * 4, want=(0, 0, 1))
        F.bar("Enamel", u0 - 0.03, u0 + 0.03, z0, z1, 0, 0.10, fr, 0.4, "FLR")
    for v in (z0 + 0.06, z0 + 2.5, z1 - 0.05):
        F.bar("Enamel", 0, ln, v - 0.05, v + 0.05, 0, 0.10, fr, 0.4, "FTB")


def ceiling(poly, z, colour=(214, 206, 192), alpha=0.6):
    p = [q[:2] for q in poly]
    if area(p) < 0:
        p = p[::-1]
    gp("Lobby", [v3(q, z) for q in p], colour, alpha, want=-Z, tris=tris_of(p))


def downlights(line, z, every=2.4):
    F = Bent(line)
    n = max(1, round(F.ln / every))
    for i in range(n):
        p = F.p(F.ln * (i + 0.5) / n, z)
        lathe("Neon", p[:2], [(0.0, z - 0.012), (0.085, z - 0.010), (0.09, z)], WARM, 1.0, 8)


def podiums():
    a = A
    # Ziff: street walls on the west, north and north-east; open under the glass on the south
    P = list(reversed(a.Z_PODIUM))                                # (-39.4,26)..: walk it with the street on the right
    # P: SE.. order reversed: (-39.4,26),(-39.4,51.4),(-121.1,49.4),(-151.8,33.8),(-154.6,-19.8),(-139.2,-52.6),(-123.9,-51.7),(-119.7,-60.3),(-57.6,-59.3)
    for i in (0, 1, 2, 3, 4):
        street_wall(P[i], P[i + 1])
    south = P[5:]                                                  # the open part
    back = offset([(*q, 0.0) for q in south], 5.6)
    back[0][:2] = np.array(P[5]) + (np.array(P[4]) - np.array(P[5])) / 36.0 * 5.6
    open_front(south, back, doors=(0.2, 0.45, 0.7))
    # its east end, round to the plaza's corner by the tower
    end = [P[8], (-53.6, -45.4), (-53.3, -43.0)]
    for q0, q1 in zip(end[:-1], end[1:]):
        F, ln = face(q0, q1)
        street_wall(q0, q1) if ln > 4 else F.flat("Stone", 0, ln, 0, a.PODIUM, 0, GRANITE, 0.15)
    roof = [(*q, a.PODIUM - 0.45) for q in ([P[i] for i in range(1, 9)] + [(-53.3, -43.0), (-69.4, -43.4), (-80.0, -20.0), (-76.0, 25.0), (-39.8, 27.0)])]
    surface(roof, dirty(L(DECK), 0.12))
    # Knight
    Q = a.K_PODIUM
    k = len(Q)
    n_arc = 8
    first = [(3.1, 24.1)] + []
    for i in range(0, 5):                                          # W, SW, S, SE, E
        if i == 3:                                                 # the south-east side stops at the stair tower's stone foot
            d = (np.array(Q[4]) - np.array(Q[3]))
            d = d / np.linalg.norm(d)
            u = [float((np.array(p) - np.array(Q[3])) @ d) for p in a.TS[0][0][:2]]
            street_wall(Q[3], tuple(np.array(Q[3]) + d * u[0]))
            street_wall(tuple(np.array(Q[3]) + d * u[1]), Q[4])
        else:
            street_wall(Q[i], Q[i + 1])
    curve = Q[5:5 + n_arc + 1]
    pts = [curve[0], curve[2], curve[4], curve[6], curve[8]]
    for q0, q1 in zip(pts[:-1], pts[1:]):
        street_wall(q0, q1)
    entry = [Q[13], Q[14]]                                         # under the marquee
    open_front(entry, offset([(*q, 0.0) for q in entry], 6.5), doors=(0.15, 0.38, 0.6, 0.82))
    F, ln = face(Q[14], Q[15])
    clad(F, [(0, 0), (ln, 0), (ln, a.PODIUM), (0, a.PODIUM)])
    street_wall(Q[15], Q[16])
    street_wall(Q[16], Q[17])
    street_wall(Q[17], (3.1, 24.4))
    surface([(*q, a.PODIUM - 0.45) for q in list(Q[1:]) + [(3.1, 24.4), (18.0, 5.0), (7.0, -16.0), (2.2, -21.3)]], dirty(L(DECK), 0.12))
    marquee((-112.4, -60.6), (-73.6, -60.0), 6.4, 4.75, 6.65, "SANFORD AND DOLORES ZIFF BALLET OPERA HOUSE")
    marquee((53.5, 46.4), (24.6, 46.2), 7.8, 4.6, 6.35, "JOHN S. AND JAMES L. KNIGHT CONCERT HALL")


def open_front(line, back, doors=()):
    """A deep porch: piers at the edge, the pink band and grey wall over them, glass doors behind."""
    a = A
    for i in range(len(line) - 1):
        F, ln = face(line[i], line[i + 1])
        n = max(1, round(ln / 6.2))
        for j in range(n + (1 if i == len(line) - 2 else 0)):
            p = F.p(ln * j / n, 0, -0.5)
            pier_at(p[0], p[1], 3.6, F.U[:2], 0.95)
        clad(F, [(0, 3.6), (ln, 3.6), (ln, 4.70), (0, 4.70)], PINK, w=ln / max(1, round(ln / 1.6)), h=0.55, v0=3.6, spread=0.05)
        F.bar("Stone", 0, ln, 4.70, 4.80, -0.05, 0.10, dirty(L(PINK), 0.05), 0.2, "FTB")
        F.poly("Stone", [(0, 3.6, 0), (ln, 3.6, 0), (ln, 3.6, -1.0), (0, 3.6, -1.0)], dirty(L(PINK), 0.2), 0.3, want=(0, -1, 0))
        F.flat("Stone", 0, ln, 3.6, 4.3, -1.0, PINK, 0.2) if False else None
        F.poly("Stone", [(ln, 3.6, -1.0), (0, 3.6, -1.0), (0, 4.4, -1.0), (ln, 4.4, -1.0)], dirty(L(PINK), 0.1), 0.2, want=(0, 0, -1))
        grey_band(F, ln)
        wall_ends(F, ln, 3.6)
        glass_front(back[i], back[i + 1], a.DRIVE if len(line) == 2 else 0.6, 4.4, doors if ln > 20 else ())
    ceiling([q[:2] for q in line] + [q[:2] for q in reversed(back)], 4.4)
    for i, j in ((0, 1), (-1, -2)):                                  # its end walls
        p, q, m = v3(line[i], 0), v3(back[i], 0), v3(line[j], 0)
        e = (m - p) / np.linalg.norm(m - p) * 0.55
        p, q = p + e, q + e
        quad("Stone", p, q, lift(q, 4.4), lift(p, 4.4), PINK, 0.2, want=m - p)
    mid = [(np.array(p[:2]) * 0.5 + np.array(q[:2]) * 0.5) for p, q in zip(line, back)]
    for f in (0.3, 0.7):
        downlights([np.array(p[:2]) * (1 - f) + np.array(q[:2]) * f for p, q in zip(line, back)], 4.4, 2.6)
    del mid


def marquee(p, q, deep, z0, z1, text):
    """A stainless marquee along p-q (outside on the right), its soffit rising to the wall, rows of bulbs under it."""
    F, ln = face(p, q)
    inset = 1.0
    n = max(1, round(ln / 3.0))
    zs = z0 + 0.45
    for i in range(n):
        u0, u1 = ln * i / n + 0.006, ln * (i + 1) / n - 0.006
        F.flat("Enamel", u0, u1, z0, z1, deep, tone((196, 197, 198), 0.02, 0.004), 0.30)
    F.flat("Enamel", 0, ln, z0, z1, deep - 0.01, (90, 90, 90), 0.5)
    for u, s in ((0, -1), (ln, 1)):
        F.poly("Enamel", [(u, z0, deep), (u, z1, deep), (u, z1, -0.05), (u, zs, -0.05)], (190, 191, 192), 0.3, want=(s, 0, 0))
    F.bar("Enamel", -0.05, ln + 0.05, z1, z1 + 0.07, -0.05, deep + 0.05, (176, 178, 178), 0.35, "FLRTB")
    F.bar("Enamel", -0.03, ln + 0.03, z0 - 0.06, z0, deep - 0.25, deep + 0.03, (176, 178, 178), 0.35, "FLRB")
    F.poly("Enamel", [(0, z0, deep), (ln, z0, deep), (ln, zs, 0), (0, zs, 0)], (150, 134, 112), 0.45, want=(0, -1, 0))
    cap = 0.86
    w = text_shape(text, "GillSans.ttc")[1] * cap
    k = min(1.0, (ln - 2 * inset) / w)
    sign(F, text, ln / 2, z0 + (z1 - z0 - cap) / 2 - 0.02, cap, deep + 0.035, (46, 46, 48), wide=k, deep=0.03, alpha=0.4)
    m = round(ln / 1.55)
    for i in range(m):                                            # bulbs, in slanting rows as they are
        u = ln * (i + 0.5) / m
        for j in range(9):
            f = (j + 0.6) / 9.6
            z = zs + (z0 - zs) * f - 0.02
            uu = u + (0.18 if j % 2 else -0.18)
            lathe("Neon", F.p(uu, 0, deep * f)[:2], [(0.0, z - 0.10), (0.042, z - 0.06), (0.03, z)], WARM, 1.0, 5)


# --- The promenade and the bridge ------------------------------------------------------------------------
def right_way(line, towards):
    return list(line) if outward_is_right(line, towards) else list(reversed(line))


def parapet(line, z0=None, z1=None, thick=0.34):
    """The promenade's solid parapet: pale panels, a metal cap line, along a walked line."""
    z0, z1 = A.BEAM if z0 is None else z0, A.RAIL if z1 is None else z1
    inn = offset([(p[0], p[1], 0.0) for p in line], thick)
    P = [(p[0], p[1], 0.0) for p in line]
    strip(P, inn, z0, z1, (222, 217, 205), "Stone", 0.15, "OITBE", course=(z1 - z0) / 2 + 1e-4, top=COPING)
    F = Bent(line)
    for q in (z1 - 0.06,):
        tube("Enamel", [F.p(u, q, 0.03) for u in np.linspace(0, F.ln, max(3, int(F.ln / 1.5)))], 0.035, COPING, 0.4, 5)


def promenade():
    a = A
    plaza = (-45.0, -8.0)
    out_w, in_w = right_way(a.WALK_OUT, plaza), right_way(a.WALK_IN, plaza)
    ter = right_way(a.TERRACE_W, plaza)
    # the floor, brick on top, plaster under
    for o, i in ((out_w, in_w),):
        for k in range(len(o) - 1):
            pave_quad([o[k], o[k + 1], i[k + 1], i[k]], BRICK, a.WALK)
        w = right_way([p[:2] for p in a.Z_5C], plaza)
        for k in range(min(len(w), len(i)) - 1):
            pave_quad([i[k], i[k + 1], w[k + 1], w[k]], BRICK, a.WALK)
        ceiling(list(o) + list(reversed(i)), a.BEAM + 0.12)
    whole = out_w + (ter if np.linalg.norm(np.array(ter[0]) - np.array(out_w[-1])) < 3 else list(reversed(ter)))
    parapet(out_w)
    ter = a.TERRACE_W if outward_is_right(a.TERRACE_W, (-60, -25)) else list(reversed(a.TERRACE_W))
    parapet(ter)
    room = [q for q in a.TERRACE_W] + [(-71.4, -43.4), (-79.6, -22.8), (-78.7, -20.0)]
    pave_poly(room, BRICK, a.WALK)
    ceiling(room, a.BEAM + 0.12)
    pave_poly(a.WEDGE, BRICK, a.WALK)
    ceiling(a.WEDGE, a.BEAM + 0.12)
    parapet(right_way(a.WEDGE[:4], (-60, -25)))
    # under it: piers along its edge, the lobby's glass set back
    F = Bent(out_w)
    n = round(F.ln / 4.9)
    for k in range(n + 1):
        u = F.ln * k / n
        p = F.p(min(max(u, 0.3), F.ln - 0.3), 0, -0.55)
        _, e = F.frame(min(max(u, 0.01), F.ln - 0.01))
        pier_at(p[0], p[1], a.BEAM + 0.1, e, 0.86)
    F = Bent(ter)
    for u in np.linspace(0.4, F.ln - 0.4, 5):
        p = F.p(u, 0, -0.6)
        lathe("Stone", p[:2], [(0.44, 0), (0.44, a.BEAM + 0.1)], (224, 218, 206), 0.2, 18)
    front = [in_w[k] for k in range(0, len(in_w), 4)] + ([in_w[-1]] if (len(in_w) - 1) % 4 else [])
    for p, q in zip(front[:-1], front[1:]):
        glass_front(p, q, 0.0, a.BEAM + 0.12, doors=(0.4,))
    inner = right_way([(-78.7, -20.0), (-75.6, -27.5), (-73.6, -36.0), (-69.4, -41.6)], (-60, -28))
    for p, q in zip(inner[:-1], inner[1:]):
        glass_front(p, q, 0.6, a.BEAM + 0.12, doors=(0.3, 0.6))
    p, q = (-53.4, -42.9), (-69.4, -41.6)                              # the foyer's back, under the terrace
    glass_front(p, q, 0.0, a.BEAM + 0.12, doors=(0.35, 0.65))
    F, ln = face(p, q)
    F.bar("Stone", 0, ln, a.WALK - 0.2, a.PODIUM, -0.3, 0, GRANITE, 0.15, "FKT")
    mid = [(np.array(p) + np.array(q)) / 2 for p, q in zip(out_w, in_w)]
    downlights(mid, a.BEAM + 0.12, 2.45)
    # the east hall's terrace over the plaza
    te = right_way(a.TERRACE_E, (-20, 5))
    parapet(te)
    wall = [(9.3, 26.3), (19.2, 5.0), (17.6, 6.0), (7.0, -16.2), (2.2, -21.3)]
    room = list(a.TERRACE_E) + [(2.4, -21.3), (8.0, -16.5), (18.6, 5.5), (9.6, 25.0)]
    pave_poly(room, BRICK, a.WALK)
    ceiling(room, a.BEAM + 0.12)
    F = Bent(te)
    for u in np.linspace(0.5, F.ln - 0.5, 9):
        p = F.p(u, 0, -0.65)
        _, e = F.frame(u)
        pier_at(p[0], p[1], a.BEAM + 0.1, e, 0.86)
    back = right_way([(3.1, 28.0), (5.6, 26.6), (11.2, 17.0), (15.4, 5.5), (8.0, -8.0), (2.4, -18.0), (2.3, -21.4)], (-20, 5))
    for p, q in zip(back[:-1], back[1:]):
        glass_front(p, q, 0.9, a.BEAM + 0.12, doors=(0.3, 0.6))
    downlights([(4.6, 22.0), (9.0, 12.0), (12.0, 5.0), (6.0, -7.6), (1.4, -16.0)], a.BEAM + 0.12, 2.6)
    F, ln = face((-0.75, -21.25), (2.6, -21.35))                     # its cut south end
    F.bar("Stone", 0, ln, a.BEAM, a.RAIL - 0.02, -0.3, 0, (222, 217, 205), 0.15, "FKTB")
    # KNIGHT, in steel on a dark band where the terrace turns
    band = [p for p in te if -6.0 < p[1] < 14.5]
    B = Bent(band)
    for k in range(len(band) - 1):
        F, ln = face(band[k], band[k + 1])
        F.bar("Stone", 0, ln, a.BEAM + 0.25, a.RAIL - 0.45, 0.0, 0.06, (104, 98, 92), 0.35, "FTB")
    bent_sign(band, "KNIGHT CONCERT HALL", B.ln / 2, a.BEAM + 0.62, 0.82, 0.16, (206, 208, 208))
    # the bridge
    south, north = right_way(a.BRIDGE_S, (-20, -10)), right_way(a.BRIDGE_N, (-20, 60))
    s2 = south if south[0][0] < south[-1][0] else list(reversed(south))
    n2 = north if north[0][0] < north[-1][0] else list(reversed(north))
    for k in range(len(s2) - 1):
        pave_quad([s2[k], s2[k + 1], n2[k + 1], n2[k]], BRICK, a.WALK)
        gp("Stucco", [v3(s2[k], a.BEAM + 0.15), v3(s2[k + 1], a.BEAM + 0.15), v3(n2[k + 1], a.BEAM + 0.15), v3(n2[k], a.BEAM + 0.15)], (206, 202, 192), 0.4, want=-Z)
    parapet(south, a.BEAM - 0.05)
    parapet(north, a.BEAM - 0.05)
    for line in (south, north):
        B = Bent(line)
        bent_sign(line, "AdrienneArsht Center", B.ln * 0.5, 5.84, 0.62, 0.09, (84, 84, 84), font="Trebuchet MS Italic.ttf")
        bent_sign(line, "CARNIVAL ARTS BRIDGE", B.ln * 0.5, 5.20, 0.42, 0.09, (84, 84, 84))
        for u in np.arange(1.5, B.ln - 1, 3.6):                    # little steel lights along its foot
            p, (_, e) = B.p(u, 4.86, 0.12), B.frame(u)
            tube("Enamel", [B.p(u, 4.92, 0.0), p, B.p(u, 4.72, 0.13)], 0.035, STEEL, 0.3, 5)
            bulb(B.p(u, 4.70, 0.13), 0.035)
    for x in (a.BISC[0] - 1.2, a.BISC[1] + 1.4):
        for y in ((22.9 if x < -20 else 25.9),):
            for dy in (0.9, 3.4):
                lathe("Stone", (x, y + dy), [(0.42, 0), (0.42, a.BEAM + 0.14)], (226, 222, 212), 0.2, 18)


# --- Paving --------------------------------------------------------------------------------------------
def pave_quad(q, colour, z):
    c = tone(colour, 0.05, 0.02)
    gp("Ground", [v3(p, z) for p in q], c, PAVERS, want=Z)


def pave_poly(poly, colour, z, cell=2.6, alpha=PAVERS, spread=0.05, skip=None, kind="Ground"):
    """Paving laid in patches, each a shade of its own."""
    p = [(float(q[0]), float(q[1])) for q in poly]
    xs, ys = [q[0] for q in p], [q[1] for q in p]
    for i in range(math.floor(min(xs) / cell), math.ceil(max(xs) / cell)):
        for j in range(math.floor(min(ys) / cell), math.ceil(max(ys) / cell)):
            if skip and skip((i + 0.5) * cell, (j + 0.5) * cell):
                continue
            q = box_clip(p, i * cell, (i + 1) * cell, j * cell, (j + 1) * cell)
            if q and abs(area(q)) > 0.002:
                gp(kind, [(x, y, z) for x, y in q], tone(colour, spread, 0.02), alpha, want=Z, tris=None if len(q) <= 4 else tris_of(q))


def band_line(path, w, colour, z, keep):
    """A dark course of bricks along a path, drawn only where keep(x, y)."""
    for a, b in zip(path[:-1], path[1:]):
        a, b = np.array(a, float), np.array(b, float)
        ln = np.linalg.norm(b - a)
        n = max(1, round(ln / 0.55))
        e = (b - a) / ln
        s = np.array([-e[1], e[0]]) * w / 2
        for i in range(n):
            p, q = a + (b - a) * i / n - e * (w / 2 if i == 0 else 0), a + (b - a) * (i + 1) / n
            m = (p + q) / 2
            if keep(*m):
                gp("Ground", [v3(p - s, z), v3(q - s, z), v3(q + s, z), v3(p + s, z)], tone(colour, 0.05, 0.01), PAVERS, want=Z)


PLAZA = [(-28.5, 13.0), (-34.6, 9.3), (-42.5, 5.1), (-49.0, 0.4), (-53.2, -4.9), (-56.1, -9.1), (-58.5, -13.2), (-61.1, -20.9), (-57.0, -25.6), (-46.2, -25.9), (-28.5, -25.9)]


def paving():
    a = A
    k = a.biscayne
    road = [(k(23, -1), 23.0), (k(23, 1), 23.0), (k(-30, 1), -30.0), (k(-38, -1), -38.0)]
    zone = [(k(13.2, -1), 13.2), (k(14.2, 1), 14.2), (k(-23.5, 1), -23.5), (k(-30, -1), -30.0)]
    apron = [(k(13, -1), 13.0), (-28.5, 13.0), (-28.5, -25.9), (k(-25.9, -1), -25.9)]      # the plaza, out to the game's kerb
    podz, podk = a.Z_PODIUM, a.K_PODIUM
    deep = lambda P, x, y: all(inside(P, x + dx, y + dy) for dx in (-9.0, 9.0) for dy in (-9.0, 9.0))  # noqa: E731
    hidden = lambda x, y: x < -86 and deep(podz, x, y) or x > 20 and deep(podk, x, y) or inside(PLAZA, x, y) and all(inside(PLAZA, x + dx, y + dy) for dx in (-2, 2) for dy in (-2, 2))  # noqa: E731
    west, east = a.GAME_WEST, a.GAME_EAST
    pave_poly(west, BRICK, 0.02, skip=hidden)
    pave_poly(east, BRICK, 0.02, skip=hidden)
    pave_poly(PLAZA, TAN, 0.024, spread=0.04)
    pave_poly(road, BRICK, -0.075, kind="Road", spread=0.07)
    pave_poly(zone, TAN, -0.066, kind="Road", spread=0.06)
    side = [(k(14.2, 1), 14.2), (-3.0, 14.2), (-4.4, 0.0), (-4.6, -9.0), (k(-23.5, 1), -23.5)]
    pave_poly(side, TAN, 0.024)
    pave_poly(apron, TAN, 0.024, spread=0.04)
    # the stepped zigzags, charcoal brick, running on from the plaza over the boulevard
    step = [(0.0, 0.0), (0.95, 0.95), (1.25, 0.65), (1.55, 0.95), (2.40, 1.80), (3.35, 0.85), (3.05, 0.55), (3.35, 0.25), (3.95, -0.35)]
    per = 4.75
    one = []
    for i in range(-9, 14):
        one += [(x * per / 3.95 + i * per, y) for x, y in ([(0, 0), (1.0, 1.0), (1.3, 0.7), (1.9, 1.3), (2.95, 0.25), (3.25, 0.55)])]
    for r in range(-20, 12):
        path = [(-34.0 + x, r * 2.15 + y) for x, y in one]
        band_line(path, 0.21, CHARCOAL, 0.032, lambda x, y: inside(PLAZA, x, y) or inside(side, x, y) or inside(apron, x, y))
        band_line(path, 0.21, CHARCOAL, -0.057, lambda x, y: inside(zone, x, y) and k(y, -1) + 0.2 < x < k(y, 1) - 0.2)
    del step
    # kerbs
    for poly in (west, east):
        P = [(*q, 0.0) for q in poly]
        P = P if area([q[:2] for q in P]) > 0 else P[::-1]
        P = P + [P[0]]
        inn = offset(P[:-1], 0.17, True)
        inn = inn + [inn[0]]
        strip(P, inn, -0.16, 0.035, (186, 180, 170), "Stucco", 0.5, "OT")
    # the entrance drives, their walls and rails
    del k
    for line, back, colour in ((a.Z_DRIVE, [(-45.0, -59.9), (-57.6, -59.9), (-119.7, -60.6), (-139.0, -60.2)], (206, 196, 178)), (a.K_DRIVE, [(6.0, 51.6), (24.8, 51.6), (24.8, 46.2), (61.0, 46.6), (62.0, 48.0)], (190, 178, 164))):
        w = right_way(line, (line[len(line) // 2][0], -90 if line is a.Z_DRIVE else 90))
        B = Bent(w)
        zt = lambda u: a.DRIVE * min(1.0, max(0.05, min(u, B.ln - u) / (B.ln * 0.23)))  # noqa: E731,B023
        n = 28
        top = [(B.p(B.ln * i / n, zt(B.ln * i / n)), zt(B.ln * i / n)) for i in range(n + 1)]
        for (p, z0), (q, z1) in zip(top[:-1], top[1:]):
            F, ln = face(p, q)
            F.poly("Stucco", [(0, 0, 0), (ln, 0, 0), (ln, z1 + 0.18, 0), (0, z0 + 0.18, 0)], tone(CONCRETE, 0.03), 0.6, want=(0, 0, 1))
            F.poly("Stucco", [(0, z0 + 0.18, 0), (ln, z1 + 0.18, 0), (ln, z1 + 0.18, -0.28), (0, z0 + 0.18, -0.28)], CONCRETE, 0.6, want=(0, 1, 0))
            F.poly("Stucco", [(0, z0, -0.28), (ln, z1, -0.28), (ln, z1 + 0.18, -0.28), (0, z0 + 0.18, -0.28)], CONCRETE, 0.6, want=(0, 0, -1))
            put(chevron_rail(round(ln, 2), round(z1 - z0, 2)), F, 0, z0 + 0.18, -0.14)
        full = [t[0] for t in top] + [v3(q, a.DRIVE if 0 < i < len(back) - 1 else 0.1) for i, q in enumerate(back if (np.linalg.norm(top[-1][0][:2] - np.array(back[0])) < np.linalg.norm(top[-1][0][:2] - np.array(back[-1]))) else back[::-1])]
        P2 = [q[:2] for q in full]
        for t in tris_of(P2):
            q = [full[i] for i in t]
            gp("Ground", q, colour, SLAB, want=Z)
        # grass and crotons at the wall's foot
        g = offset([(*q[:2], 0.0) for q, _ in top], -1.5 if line is a.Z_DRIVE else -0.55)
        for i in range(n):
            gp("Ground", [v3(top[i][0], 0.05), v3(top[i + 1][0], 0.05), v3(g[i + 1], 0.05), v3(g[i], 0.05)], (255, 255, 255), LAWN, want=Z)
        for i in range(2, n - 1, 2):
            q = (np.array(top[i][0][:2]) + np.array(g[i][:2])) / 2 + [RNG.uniform(-0.3, 0.3), 0]
            croton(q[0], q[1], RNG.uniform(0.7, 1.05))
    # Knight's south-east: the ramp to the stair tower's door, red steps up to it
    d = np.array(a.K_PODIUM[4]) - np.array(a.K_PODIUM[3])
    d = d / np.linalg.norm(d)
    n = np.array([d[1], -d[0]])
    at = lambda u, o: tuple(np.array(a.K_PODIUM[3]) + d * u + n * o)  # noqa: E731
    uf = float((np.array(a.TS[0][0][0]) - np.array(a.K_PODIUM[3])) @ d)
    F = Face((*at(0, 0), 0), d)
    F.poly("Ground", [(5.0, 0.03, 3.4), (uf - 2, 1.1, 3.4), (uf - 2, 1.1, 0.2), (5.0, 0.03, 0.2)], (214, 196, 176), SLAB, want=(0, 1, 0))
    F.poly("Ground", [(uf - 2, 1.1, 5.4), (uf + 13, 1.1, 5.4), (uf + 13, 1.1, 0.0), (uf - 2, 1.1, 0.0)], BRICK, PAVERS, want=(0, 1, 0))
    F.poly("Stucco", [(5.0, 0, 3.4), (uf - 2, 0, 3.4), (uf - 2, 1.3, 3.4), (5.0, 0.2, 3.4)], (206, 184, 168), 0.5, want=(0, 0, 1))
    F.poly("Stucco", [(uf - 2, 0, 5.4), (uf + 13, 0, 5.4), (uf + 13, 1.3, 5.4), (uf - 2, 1.3, 5.4)], (206, 184, 168), 0.5, want=(0, 0, 1))
    F.poly("Stucco", [(uf - 2, 0, 3.4), (uf - 2, 0, 5.4), (uf - 2, 1.3, 5.4), (uf - 2, 1.3, 3.4)], (206, 184, 168), 0.5, want=(-1, 0, 0))
    for k in range(6):
        put(chevron_rail(2.5, 0.0), F, uf - 2 + 2.5 * k, 1.3, 5.3)
    for k in range(7):
        F.bar("Stucco", uf + 13, uf + 13 + 0.32 * (7 - k), 0.157 * k, 0.157 * (k + 1), 0.0, 5.4, (178, 92, 76), 0.4, "FRT")
    for x, y, r in ((77.1, -51.2, 2.6),):                           # the round bed at the corner
        ring_bed(x, y, r)


def ring_bed(x, y, r, h=0.5):
    lathe("Stone", (x, y), [(r, 0), (r, h), (r - 0.4, h), (r - 0.4, h - 0.12)], CAST, 0.3, 32)
    p = [(x + (r - 0.4) * math.cos(t), y + (r - 0.4) * math.sin(t)) for t in np.linspace(0, 2 * PI, 28, endpoint=False)]
    gp("Ground", [(q[0], q[1], h - 0.12) for q in p], (150, 128, 104), MULCH, want=Z, tris=tris_of(p))
    for k in range(16):
        t = 2.4 * k
        croton(x + (r - 0.9) * math.sqrt((k + 0.5) / 16) * math.cos(t), y + (r - 0.9) * math.sqrt((k + 0.5) / 16) * math.sin(t), 0.9, h - 0.12)


_RAILS = {}


def chevron_rail(w, rise):
    """The steel guard: a hand rail, posts, and a sheet cut through with rows of chevrons."""
    if (w, rise) in _RAILS:
        return _RAILS[(w, rise)]

    def make(F):
        k = rise / w
        P = lambda u, v, d=0.0: (u, v + k * u, d)  # noqa: E731
        c = (176, 176, 174)
        for u in (0.05, w - 0.05):
            F.poly("Enamel", [P(u - 0.03, 0, 0.03), P(u + 0.03, 0, 0.03), P(u + 0.03, 1.06, 0.03), P(u - 0.03, 1.06, 0.03)], c, 0.35, want=(0, 0, 1))
            F.poly("Enamel", [P(u + 0.03, 0, -0.03), P(u - 0.03, 0, -0.03), P(u - 0.03, 1.06, -0.03), P(u + 0.03, 1.06, -0.03)], c, 0.35, want=(0, 0, -1))
            for sg in (-1, 1):
                x = u + 0.03 * sg
                F.poly("Enamel", [P(x, 0, -0.03), P(x, 0, 0.03), P(x, 1.06, 0.03), P(x, 1.06, -0.03)], c, 0.35, want=(sg, 0, 0))
        F.tube("Enamel", [P(0, 1.08), P(w, 1.08)], 0.026, c, 0.3, 6)
        for v in (0.16, 0.84):
            F.tube("Enamel", [P(0, v), P(w, v)], 0.018, c, 0.35, 4)
        n = max(2, round((w - 0.24) / 0.17))
        u0, du = 0.12, (w - 0.24) / n
        up = lambda i: 0.075 if i % 2 else 0.0  # noqa: E731
        edges = [(0.20, None, 0.24, 1), (0.30, 0, 0.36, 0), (0.42, 0, 0.48, 0), (0.54, 0, 0.60, 0), (0.66, 1, 0.80, None)]
        for i in range(n):
            a, b = u0 + du * i, u0 + du * (i + 1)
            for lo, l_, hi, h_ in edges:
                la, lb = (0, 0) if l_ is None else (up(i), up(i + 1))
                ha, hb = (0, 0) if h_ is None else (up(i), up(i + 1))
                q = [P(a, lo + la), P(b, lo + lb), P(b, hi + hb), P(a, hi + ha)]
                F.poly("Enamel", q, c, 0.35, want=(0, 0, 1))
                F.poly("Enamel", [(x, y, -0.006) for x, y, _ in q], c, 0.35, want=(0, 0, -1))
            for s in (1, -1):                                      # the webs that hold the rows together
                q = [P(a - 0.012, 0.22 + up(i)), P(a + 0.012, 0.22 + up(i)), P(a + 0.012, 0.74), P(a - 0.012, 0.74)]
                F.poly("Enamel", [(x, y, 0.002 * s - 0.003) for x, y, _ in q], c, 0.35, want=(0, 0, s))
    _RAILS[(w, rise)] = part(make)
    return _RAILS[(w, rise)]


# --- The plaza ----------------------------------------------------------------------------------------------
def grate(x, y, r=0.95):
    """A round iron tree grate."""
    lathe("Enamel", (x, y), [(r, 0.02), (r, 0.045), (0.28, 0.045), (0.28, 0.02)], (58, 52, 48), 0.6, 24)
    for rr in (0.48, 0.70):
        lathe("Enamel", (x, y), [(rr + 0.03, 0.048), (rr, 0.049)], (22, 20, 19), 0.8, 24)


def bench(x, y, r, a0, a1):
    """A curved cast-stone bench round a tree, in blocks."""
    n = max(1, round(r * (a1 - a0) / 1.15))
    for k in range(n):
        t0, t1 = a0 + (a1 - a0) * k / n + 0.015, a0 + (a1 - a0) * (k + 1) / n - 0.015
        c = tone(CAST, 0.05, 0.02)
        ts = np.linspace(t0, t1, 5)
        prof = [(r, 0.02), (r + 0.02, 0.40), (r - 0.03, 0.46), (r - 0.42, 0.46), (r - 0.46, 0.40), (r - 0.44, 0.02)]
        for i in range(4):
            for (r0, z0), (r1, z1) in zip(prof[:-1], prof[1:]):
                q = [(x + rr * math.cos(t), y + rr * math.sin(t), zz) for rr, zz, t in ((r0, z0, ts[i]), (r0, z0, ts[i + 1]), (r1, z1, ts[i + 1]), (r1, z1, ts[i]))]
                m = (ts[i] + ts[i + 1]) / 2
                nr, nz = z1 - z0, r0 - r1
                gp("Stone", q, c, 0.3, want=(nr * math.cos(m), nr * math.sin(m), nz))
        for t, s in ((t0, -1), (t1, 1)):
            gp("Stone", [(x + rr * math.cos(t), y + rr * math.sin(t), zz) for rr, zz in prof], c, 0.3, want=(-s * math.sin(t), s * math.cos(t), 0))


def hedge(line, w, z0, z1, colour=(66, 92, 42)):
    """A clipped hedge along a line: a dark core and a skin of small leaves."""
    B = Bent(line)
    n = max(1, round(B.ln / 1.2))
    for i in range(n):
        F, ln = face(B.p(B.ln * i / n, 0), B.p(B.ln * (i + 1) / n, 0))
        F.bar("Leaf", -0.05, ln + 0.05, z0, z1 - 0.05, -w + 0.06, -0.06, dirty(L(colour), 0.45, (20, 28, 12)), 0.9, "FKTLR")
        for _ in range(int(230 * ln * (w + 2 * (z1 - z0)) / 2.6)):
            s = RNG.uniform(0, w + 2 * (z1 - z0))
            h = z1 - z0
            if s < h:
                p, o = (z0 + s, -0.02), (0.25, 1.0)
            elif s < h + w:
                p, o = (z1, -(s - h)), (1.0, 0.1)
            else:
                p, o = (z0 + (s - h - w), -w + 0.02), (0.25, -1.0)
            leaf(F.p(RNG.uniform(0, ln), p[0] + RNG.uniform(-0.05, 0.03), p[1] + RNG.uniform(-0.04, 0.04)), F.dir(RNG.uniform(-0.6, 0.6), o[0] + RNG.uniform(-0.5, 0.5), o[1]), RNG.uniform(0.045, 0.08), tone(colour, 0.28, 0.08))


def leaf(p, n, s, c):
    t = np.cross(n, [RNG.uniform(-1, 1), RNG.uniform(-1, 1), RNG.uniform(-1, 1)])
    t /= max(np.linalg.norm(t), 1e-6)
    b = np.cross(n, t)
    gp("Leaf", [p - t * s, p + b * s * 0.5, p + t * s, p - b * s * 0.5], c, 0.8, normals=[n] * 4)


def _croton(F):
    pal = [(196, 74, 34), (214, 136, 40), (92, 104, 38), (150, 44, 36), (206, 178, 62), (70, 90, 36)]
    for i in range(95):
        a, e = RNG.uniform(0, 2 * PI), RNG.uniform(0.15, 1.25)
        r = RNG.uniform(0.12, 0.5)
        base = np.array([r * 0.8 * math.cos(a) * math.cos(e), r * 0.8 * math.sin(a) * math.cos(e), 0.18 + r * 1.35 * math.sin(e)])
        d = np.array([math.cos(a) * math.cos(e * 0.8), math.sin(a) * math.cos(e * 0.8), 0.35 + 0.5 * math.sin(e)])
        d /= np.linalg.norm(d)
        s = np.cross(d, Z)
        s /= max(np.linalg.norm(s), 1e-6)
        ln, w = RNG.uniform(0.18, 0.28), RNG.uniform(0.030, 0.045)
        m = base + d * ln * 0.5 + Z * 0.02
        tip = base + d * ln - Z * 0.06
        c = tone(RNG.choice(pal), 0.2, 0.05)
        n = np.cross(s, d)
        gp("Leaf", [base, m - s * w, tip, m + s * w], c, 0.6, normals=[n] * 4)
    for a in np.linspace(0, 2 * PI, 6)[:-1]:
        tube("Enamel", [(0, 0, 0), (0.16 * math.cos(a), 0.16 * math.sin(a), 0.45)], 0.012, (92, 78, 60), 0.9, 4)


_CROTONS = []


def croton(x, y, s, z=0.0):
    if not _CROTONS:
        _CROTONS.extend(part(_croton) for _ in range(4))
    t = RNG.uniform(0, 2 * PI)
    put(RNG.choice(_CROTONS), Face((x, y, z), (math.cos(t), math.sin(t))), 0, 0, 0, s)


def _palm(F, seed, height, crown=17):
    """A royal palm: a pale ringed bole, a green crownshaft, feather fronds."""
    rnd = random.Random(seed)
    t = np.linspace(0, 1, 12)
    lean = np.array([rnd.uniform(-.02, .02), rnd.uniform(-.02, .02), 1.0])
    path = lean * (height * t)[:, None]
    r = .20 * (1.0 + .28 * np.sin(PI * np.clip(t * 1.2, 0, 1)) - .30 * t + .45 * np.exp(-t * 26))
    tube("Enamel", list(path), list(r), (178, 172, 160), .92, 12)
    for k in range(int(height / .42)):
        f = (k + .5) * .42 / height
        q = path[-1] * f
        rr = float(np.interp(f, t, r))
        lathe("Enamel", (q[0], q[1]), [(rr - .003, q[2] - .02), (rr + .005, q[2]), (rr - .003, q[2] + .02)], (150, 143, 130), .92, 10)
    top = path[-1].copy()
    tube("Leaf", [top, top + Z * .8, top + Z * 1.6], [r[-1] * 1.12, r[-1] * 1.05, r[-1] * .5], (118, 142, 74), .5, 10)
    top = top + Z * 1.45
    cols = ((98, 130, 56), (114, 144, 62), (82, 112, 50), (134, 154, 74))
    for i in range(crown):
        a = 2 * PI * i * .382 + rnd.uniform(-.2, .2)
        f = i / crown
        rise = 1.25 - 1.55 * f + rnd.uniform(-.1, .1)
        ln = 3.5 * rnd.uniform(.88, 1.1) * (1 - .25 * (f < .15))
        da = np.array([math.cos(a), math.sin(a), 0])
        s = np.linspace(0, 1, 11)
        spine = top + np.outer(ln * (s * (.55 + .4 * f) + .06 * s * s), da) + np.outer(ln * (rise * s - (.62 + .25 * f) * s ** 2.1), Z)
        tube("Leaf", list(spine), list(.026 * (1 - .8 * s)), (116, 126, 66), .6, 4)
        side = np.cross(da, Z)
        for j in range(1, 10):
            g = spine[j + 1] - spine[j]
            g = g / np.linalg.norm(g)
            for sg in (-1, 1):
                for m in range(4):
                    b = spine[j] + (spine[j + 1] - spine[j]) * m / 4
                    ll = ln * .27 * math.sin(PI * min(1, (j + m / 4) / 10.6) ** .75) + .06
                    dr = rnd.uniform(.0, .45)
                    mid = b + (side * sg * .42 + g * .28) * ll + Z * (.02 - dr * .15) * ll
                    tip = b + (side * sg * .76 + g * .50) * ll - Z * dr * ll
                    w = g * .034
                    c = cols[rnd.randrange(4)]
                    n = np.cross(g, side * sg) * sg + np.array([0, 0, .2])
                    n = n if n[2] > 0 else -n
                    n = n / np.linalg.norm(n)
                    gp("Leaf", [b - w, b + w, mid + w, mid - w], c, .55, normals=[n] * 4)
                    gp("Leaf", [mid - w, mid + w, tip], c, .55, normals=[n] * 3)


def lamp_post(F):
    """The boulevard's tall silver lamp: a tapered pole, its arm a pair of bent tubes, a coiled lantern."""
    c = (186, 190, 193)
    lathe("Enamel", (0, 0), [(0.26, 0.02), (0.26, 0.09), (0.15, 0.11), (0.13, 1.4), (0.085, 7.6), (0.0, 7.62)], c, 0.4, 12)
    arc_ = [(0.0 + 2.6 * math.sin(t), 0, 7.0 + 1.75 * (1 - (1 - math.sin(t)) ** 2) - 0.1 * t) for t in np.linspace(0, 1.45, 10)]
    for dy in (-0.07, 0.07):
        tube("Enamel", [(x * 0.96, dy, z) for x, _, z in arc_], 0.03, c, 0.35, 6)
    for k in (3, 6, 9):
        x, _, z = arc_[k]
        tube("Enamel", [(x * 0.96, -0.07, z), (x * 0.96, 0.07, z)], 0.018, c, 0.35, 4)
    x, _, z = arc_[-1]
    x = x * 0.96
    tube("Enamel", [(x, 0, z), (x, 0, z - 0.3)], 0.05, c, 0.35, 8)
    for k in range(4):
        lathe("Enamel", (x, 0), [(0.10, z - 0.44 - 0.11 * k), (0.18, z - 0.40 - 0.11 * k), (0.10, z - 0.36 - 0.11 * k)], c, 0.35, 12)
    lathe("Neon", (x, 0), [(0.0, z - 0.98), (0.12, z - 0.92), (0.13, z - 0.80), (0.09, z - 0.76)], (255, 226, 180), 1.0, 10)


def slim_post(F):
    """The sidewalks' slim silver post with a dish and prongs."""
    c = (198, 200, 200)
    lathe("Enamel", (0, 0), [(0.13, 0.02), (0.13, 0.08), (0.07, 0.10), (0.065, 4.1), (0.09, 4.12), (0.09, 4.2), (0.05, 4.24), (0.05, 4.62), (0.0, 4.64)], c, 0.4, 10)
    lathe("Enamel", (0, 0), [(0.06, 4.30), (0.42, 4.44), (0.44, 4.47), (0.06, 4.38)], c, 0.35, 16)
    lathe("Enamel", (0, 0), [(0.06, 4.50), (0.24, 4.58), (0.25, 4.60), (0.05, 4.56)], c, 0.35, 14)
    for a in (0.5, 2.6, 4.7):
        tube("Enamel", [(0.05 * math.cos(a), 0.05 * math.sin(a), 4.2), (0.16 * math.cos(a), 0.16 * math.sin(a), 4.95)], 0.012, c, 0.35, 4)
    lathe("Neon", (0, 0), [(0.052, 4.40), (0.075, 4.44), (0.052, 4.49)], (255, 226, 180), 1.0, 10)


def pylon(F, title, colour):
    """A steel poster pylon."""
    F.bar("Enamel", -0.62, 0.62, 0.02, 0.35, -0.30, 0.30, (120, 96, 74), 0.6, "FKLRT")
    F.bar("Enamel", -0.56, 0.56, 0.35, 2.95, -0.24, 0.24, (150, 150, 146), 0.35, "FKLRT")
    for G_ in (F, Face((0, 0, 0), (-1, 0))):
        G_.flat("Lobby", -0.48, 0.48, 0.62, 2.40, 0.245, colour, 0.9)
        G_.flat("Lobby", -0.48, 0.48, 0.62, 1.15, 0.248, tuple(int(v * 0.5) for v in colour), 0.7)
        s = text_shape(title, "Futura.ttc")[1]
        letters_(G_, title, 0, 1.55, min(0.30, 0.86 / s), 0.255, (244, 240, 230))
        letters_(G_, "ARSHTCENTER.ORG", 0, 0.82, 0.055, 0.255, (244, 240, 230))
        letters_(G_, "AdrienneArsht Center", 0, 2.62, 0.075, 0.25, (60, 60, 60))


def letters_(F, s, uc, v, cap, d, colour, kind="Lobby", alpha=0.9, font="Futura.ttc"):
    K.letters(F, s, uc, v, cap, d, colour, kind, alpha, font)


def plaza():
    a = A
    # the hedge and its stone wall round the plaza's inner edge; a low kerb behind
    inn = [(-36.0, 8.6)] + PLAZA[2:8]
    B = Bent(right_way(inn, (-30, -12)))
    line = [tuple(B.p(u, 0)[:2]) for u in np.linspace(0.5, B.ln - 0.5, 22)]
    P = [(*q, 0.0) for q in line]
    strip(P, offset(P, 0.42), 0.0, 0.92, CAST, "Stone", 0.25, "OITBE", course=0.46)
    hedge([q[:2] for q in offset(P, 0.46)], 1.25, 0.0, 1.32)
    strip(offset(P, 1.75), offset(P, 2.05), 0.0, 0.62, CAST, "Stone", 0.25, "OITBE")
    # beds under the palms
    for i, (x, y) in enumerate(a.PALMS):
        if x < -28 and y > -26:
            grate(x, y, 0.85)
        else:
            grate(x, y, 0.8)
    for x, y, k in a.SHADE:
        if inside(PLAZA, x, y) or abs(y) < 30 and -12 < x < 0:
            grate(x, y, 1.1)
            t = math.atan2(y + 8, x + 40) if x < -20 else 0.0
            if k > 0.7:
                bench(x, y, 2.15, t + 0.6, t + 2.7)
                bench(x, y, 2.15, t + 3.6, t + 5.4)
        else:
            lathe("Ground", (x, y), [(1.15, 0.03), (0.9, 0.10), (0.0, 0.14)], (150, 128, 104), MULCH, 18)
            for j in range(9):
                croton_green(x + 0.75 * math.cos(j * 0.7), y + 0.75 * math.sin(j * 0.7))
    for i in range(5):                                              # straight benches before the hedge
        u = 6.0 + 5.4 * i
        F = Face((*B.p(u, 0, 1.0)[:2], 0), B.frame(u)[1])
        F.bar("Stone", -1.0, 1.0, 0.02, 0.45, -0.28, 0.28, tone(CAST, 0.04), 0.3, "FKLRT")
    # steps up to the west lobby, in a fan, and the broad ones on the east with their walls
    for k in range(4):
        r = 8.6 - 0.36 * k
        c = (-77.5, -33.5)
        t = np.linspace(0.05, 1.12, 15)
        ring = [(c[0] + (r + 2.8) * math.cos(q), c[1] + (r + 2.8) * math.sin(q)) for q in t]
        slab(ring + [c], 0.15 * k + 0.02, 0.15 * (k + 1), tone(CAST, 0.03), tone(CAST, 0.03), None, "Stone", (0.3, 0.3, 0.3))
    F = Face((-1.6, 4.4, 0), (0.0, -1.0) if False else (-0.42, 0.907))
    F = Face((2.2, 9.4, 0), (0.50, -0.866))
    F = Face((-0.8, 13.6, 0), (0.55, -0.835))
    for k in range(6):
        F.bar("Stone", -3.2, 3.2, 0.02, 0.15 * (k + 1), -9.0, 1.2 - 0.36 * k, tone(CAST, 0.03), 0.3, "FT")
    for s in (-1, 1):
        F.bar("Stone", s * 3.4 - 0.22, s * 3.4 + 0.22, 0.0, 1.25, -7.5, 1.6, CAST, 0.3, "FLRTK")
    for u in (-1.1, 1.1):
        tube("Enamel", [F.p(u, 0.0, 1.4), F.p(u, 0.95, 1.4), F.p(u, 1.85, -0.9), F.p(u, 1.85, -1.4), F.p(u, 0.9, -1.4)], 0.024, STEEL, 0.25, 6)
    wall = right_way([(1.2, 6.8), (-0.8, 1.6), (-3.4, -4.6), (-4.0, -8.6)], (-20, 0))
    P = [(*q, 0.0) for q in wall]
    strip(P, offset(P, 0.45), 0.0, 0.80, CAST, "Stone", 0.25, "OITBE", course=0.40)
    hedge([q[:2] for q in offset(P, 0.5)], 1.2, 0.2, 1.35)
    pyl = [("BALLET", (150, 40, 60), -35.8, 0.5, 0.3), ("OPERA", (30, 64, 110), -31.4, -57.5, 1.57), ("JAZZ", (190, 110, 30), -6.6, -20.4, 1.57), ("SYMPHONY", (40, 90, 84), 70.0, 52.2, 2.4), ("BROADWAY", (120, 30, 90), 72.0, -58.6, 0.4)]
    for title, col, x, y, t in pyl:
        put(part(pylon, title, col), Face((x, y, 0), (math.cos(t), math.sin(t))), 0, 0)
    for x, y in ((-31.6, 2.4), (-31.0, -33.8), (-6.4, 9.0), (82.0, -12.0), (-161.6, 9.0), (75.0, 50.0)):      # litter bins
        lathe("Enamel", (x, y), [(0.28, 0.02), (0.28, 0.86), (0.32, 0.88), (0.30, 0.98), (0.14, 1.04), (0.0, 1.04)], (74, 78, 80), 0.5, 14)


_GREEN = []


def croton_green(x, y):
    if not _GREEN:
        def make(F):
            for i in range(46):
                q, e = RNG.uniform(0, 2 * PI), RNG.uniform(0.1, 1.3)
                p = np.array([0.28 * math.cos(q) * math.cos(e), 0.28 * math.sin(q) * math.cos(e), 0.08 + 0.30 * math.sin(e)])
                leaf(p, p / np.linalg.norm(p), RNG.uniform(0.05, 0.08), tone((70, 96, 44), 0.25, 0.06))
        _GREEN.extend(part(make) for _ in range(3))
    put(RNG.choice(_GREEN), Face((x, y, 0.05), (1, 0)), 0, 0, 0, RNG.uniform(0.8, 1.2))


def planting():
    a = A
    kinds = [part(_palm, 31 + i, h) for i, h in enumerate((9.2, 10.4, 11.3))]
    for i, (x, y) in enumerate(a.PALMS):
        t = 2.4 * i
        put(kinds[i % 3], Face((x, y, 0), (math.cos(t), math.sin(t))), 0, 0, 0, 0.94 + 0.03 * (i % 5))
    for i in range(len(a.SHADE)):
        for path, rad in a.shade_tree(i)[0]:
            tube("Enamel", path, rad, tone((104, 92, 78), .06), .95, 8 if rad[0] > .09 else 5)
    lp, sp = part(lamp_post), part(slim_post)
    for x, y, s in a.LAMPS:
        put(lp, Face((x, y, 0), (s, 0.0)), 0, 0)
    for x, y, _ in a.POLES:
        put(sp, Face((x, y, 0), (1, 0)), 0, 0)


# --- The Carnival Tower ----------------------------------------------------------------------------------------
def carnival():
    a = A
    white, trim = (228, 224, 212), (238, 235, 225)
    base, zb = a.BASE[1]
    shaft, zs = a.SHAFT[1]
    base = base if area(base) > 0 else base[::-1]
    lobby_h = 4.0

    def steel_window(F, u0, u1, v0, v1, cols, rows, deep=0.24):
        F.poly("Stucco", [(u0, v0, 0), (u0, v1, 0), (u0, v1, -deep), (u0, v0, -deep)], white, 0.4, want=(1, 0, 0))
        F.poly("Stucco", [(u1, v0, 0), (u1, v1, 0), (u1, v1, -deep), (u1, v0, -deep)], white, 0.4, want=(-1, 0, 0))
        F.poly("Stucco", [(u0, v1, 0), (u1, v1, 0), (u1, v1, -deep), (u0, v1, -deep)], dirty(L(white), 0.2), 0.4, want=(0, -1, 0))
        F.bar("Stucco", u0 - 0.06, u1 + 0.06, v0 - 0.10, v0, -deep, 0.07, trim, 0.4, "FTBLR")
        F.flat("Glass", u0, u1, v0, v1, -deep, (110, 142, 146), glass_room(0.4))
        for i in range(cols + 1):
            u = u0 + (u1 - u0) * i / cols
            F.bar("Enamel", max(u0, u - 0.025), min(u1, u + 0.025), v0, v1, -deep, -deep + 0.05, (200, 206, 202), 0.45, "FLR")
        for j in range(rows + 1):
            v = v0 + (v1 - v0) * j / rows
            F.bar("Enamel", u0, u1, max(v0, v - 0.025), min(v1, v + 0.025), -deep, -deep + 0.05, (200, 206, 202), 0.45, "FTB")

    def plain(F, ln, v0, v1, holes, seed=0):
        cells(F, 0, ln, v0, v1, holes, lambda u, v: dirty(L(white), 0.05 + 0.22 * streak(u * 1.9 + seed) * (0.4 + 0.6 * (v - v0) / (v1 - v0))))

    def flutes(F, u0, u1, v0, v1, n):
        w = (u1 - u0) / n
        for k in range(n):
            F.bar("Stucco", u0 + w * k + w * 0.18, u0 + w * (k + 1) - w * 0.18, v0, v1, 0, 0.07, trim, 0.4, "FLRTB")

    for i in range(len(base)):
        p, q = base[i - 1], base[i]
        F, ln = face(p, q)
        out = F.n[:2]
        holes, wins = [], []
        se = out[0] > 0.3 and out[1] < -0.3
        north = out[1] > 0.9
        if not se and not north and ln > 6:
            m = ln / 2
            for z in (5.3, 9.1, 12.9):
                for k in (-1, 0, 1):
                    wins.append((m + k * 1.55 - 0.62, m + k * 1.55 + 0.62, z, z + 2.05))
            shop = [(m - 3.4 + 2.3 * k, m - 3.4 + 2.3 * (k + 1) - 0.25, 0.7, 3.2) for k in range(3)]
            holes = wins + shop
        if north:
            shop = [(ln * f - 1.1, ln * f + 1.1, 0.7, 3.0) for f in (0.25, 0.5, 0.75)]
            holes = shop
        if se:                                                       # the shaft comes down through it, with the door
            holes = [(ln / 2 - 2.14, ln / 2 + 2.98, 0.0, zb)]
            for u, sg in ((ln / 2 - 2.14, 1), (ln / 2 + 2.98, -1)):
                F.poly("Stucco", [(u, 0, 0), (u, zb, 0), (u, zb, -0.6), (u, 0, -0.6)], white, 0.4, want=(sg, 0, 0))
        plain(F, ln, 0.0, zb, holes, i * 9)
        for h in wins:
            steel_window(F, *h, 2, 3)
        if (not se and not north and ln > 6) or north:
            for h in shop:
                steel_window(F, *h, 2, 2)
        for u0, u1 in (((0, ln / 2 - 2.14), (ln / 2 + 2.98, ln)) if se else ((0, ln),)):
            F.bar("Stucco", u0, u1, 0, 0.45, 0, 0.09, dirty(L(white), 0.2), 0.5, "FTLR")
            F.bar("Stucco", u0, u1, zb - 0.30, zb, 0, 0.08, trim, 0.4, "FTBLR")
        if not north and not se and ln > 6:
            flutes(F, 0.35, 1.75, 0.6, zb - 0.5, 5)
            flutes(F, ln - 1.75, ln - 0.35, 0.6, zb - 0.5, 5)
        if north:                                                    # the painted wall, a sunburst of our own, and the name
            u0, u1, v0, v1 = 1.0, ln - 1.0, 4.3, 14.6
            F.flat("Stucco", u0, u1, v0, v1, 0.02, (38, 46, 58), 0.3)
            c = ((u0 + u1) / 2, v0 + 1.0)
            pal = [(196, 160, 110), (92, 120, 140), (168, 96, 70), (120, 140, 150), (214, 190, 150)]
            for k in range(17):
                t0, t1 = PI * k / 17 + 0.02, PI * (k + 1) / 17 - 0.02
                r = 4.2 + 1.6 * math.sin(k * 1.7) ** 2
                q_ = [(c[0] + 1.1 * math.cos(t0), c[1] + 1.1 * math.sin(t0)), (c[0] + r * math.cos(t0), c[1] + r * 1.5 * math.sin(t0)), (c[0] + r * math.cos(t1), c[1] + r * 1.5 * math.sin(t1)), (c[0] + 1.1 * math.cos(t1), c[1] + 1.1 * math.sin(t1))]
                q_ = [(min(max(x, u0 + 0.1), u1 - 0.1), min(y, v1 - 0.1)) for x, y in q_]
                F.poly("Stucco", [(x, y, 0.03) for x, y in q_], tone(pal[k % 5], 0.1), 0.3, want=(0, 0, 1))
            K.letters(F, "CARNIVAL TOWER", ln / 2, 15.25, 0.95, 0.12, (54, 54, 56), "Enamel", 0.4, "GillSans.ttc")
        if ln > 6:                                                    # floodlight arms on the roof's edge
            for k in range(4):
                u = ln * (0.2 + 0.2 * k)
                tube("Enamel", [F.p(u, zb, -0.2), F.p(u, zb + 0.7, 0.5), F.p(u, zb + 0.95, 1.4)], 0.035, (206, 206, 200), 0.4, 5)
                F.bar("Enamel", u - 0.22, u + 0.22, zb + 0.80, zb + 1.02, 1.25, 1.65, (206, 206, 200), 0.4, "FKLRTB")
    surface([v3(q, zb - 0.55) for q in base], (198, 194, 182))
    ring = [(*q, zb) for q in base] + [(*base[0], zb)]
    strip(ring, offset([r for r in ring[:-1]], 0.3, True) + offset([r for r in ring[:-1]], 0.3, True)[:1], zb - 0.6, zb + 0.001, white, "Stucco", 0.4, "IT")
    # the shaft
    shaft = shaft if area(shaft) > 0 else shaft[::-1]
    for i in range(8):
        F, ln = face(shaft[i - 1], shaft[i])
        out = F.n[:2]
        ne = out[0] > 0.3 and out[1] > 0.3
        se = out[0] > 0.3 and out[1] < -0.3
        wins = []
        z0 = 0.0 if se else zb - 0.6
        if ne:
            wins = [(ln / 2 - 0.95 + 1.0 * k, ln / 2 - 0.05 + 1.0 * k, z, z + 2.1) for z in (19.3, 24.0, 28.7) for k in (0, 1)]
        if se:
            wins = [(ln / 2 - 0.45, ln / 2 + 0.45, 9.0, 11.0)]
        door = [(ln / 2 - 1.5, ln / 2 + 1.5, 0.02, 3.3)] if se else []
        top = zs - 4.4
        plain(F, ln, z0, top, wins + door, 100 + i * 7)
        for h in wins:
            steel_window(F, *h, 2, 3)
        if door:
            F.bar("Stucco", door[0][0] - 0.3, door[0][1] + 0.3, 3.3, 3.75, 0, 0.5, trim, 0.4, "FTBLR")
            F.flat("Stucco", door[0][0], door[0][1], 0, 3.3, -0.62, (60, 60, 60), 0.5)
            for u, s in ((door[0][0], 1), (door[0][1], -1)):
                F.poly("Stucco", [(u, 0, 0), (u, 3.3, 0), (u, 3.3, -0.6), (u, 0, -0.6)], white, 0.4, want=(s, 0, 0))
            F.poly("Stucco", [(door[0][0], 3.3, 0), (door[0][1], 3.3, 0), (door[0][1], 3.3, -0.6), (door[0][0], 3.3, -0.6)], white, 0.4, want=(0, -1, 0))
            door_row(F, door[0][0], door[0][1], 0.02, 3.3, -0.6, 4, (50, 52, 54))
        # the crown: a course of small blocks, then ribbed panels under stepped caps
        for k in range(9):
            u = ln * (k + 0.5) / 9
            F.bar("Stucco", u - 0.14, u + 0.14, top - 0.30, top + 0.05, 0, 0.10, trim, 0.4, "FLRTB")
        F.flat("Stucco", 0, ln, top, zs - 0.9, 0.0, white, 0.4)
        F.bar("Stucco", 0, ln, top + 0.05, top + 0.30, 0, 0.13, trim, 0.4, "FTB")
        diag = abs(out[0]) > 0.3 and abs(out[1]) > 0.3
        if diag:
            for k in range(7):
                u = ln * (0.14 + 0.72 * (k + 0.5) / 7)
                h = 2.5 - 0.28 * abs(k - 3)
                F.bar("Stucco", u - 0.17, u + 0.17, top + 0.45, top + 0.45 + h, 0, 0.17, trim, 0.4, "FLRT")
                F.bar("Stucco", u - 0.09, u + 0.09, top + 0.45, top + 0.75 + h, 0.17, 0.27, trim, 0.4, "FLRTB")
            F.bar("Stucco", ln * 0.12, ln * 0.88, zs - 0.95, zs, -0.45, 0.10, trim, 0.4, "FKLRTB")
        else:
            for u in (0.35, ln - 0.35):
                F.bar("Stucco", u - 0.24, u + 0.24, top + 0.3, zs - 0.3, 0, 0.14, trim, 0.4, "FLRTB")
            for k in range(5):
                u = ln * (0.28 + 0.11 * k)
                F.bar("Stucco", u - 0.05, u + 0.05, top + 1.1, zs - 1.3, 0, 0.09, trim, 0.4, "FLRTB")
        F.bar("Stucco", 0, ln, zs - 0.9, zs - 0.5, -0.35, 0.06, trim, 0.4, "FTBK")
        if se:                                                      # the long pilasters down the front
            for u in (0.5, 1.0, ln - 1.0, ln - 0.5):
                F.bar("Stucco", u - 0.13, u + 0.13, 0.5, top - 0.4, 0, 0.09, trim, 0.4, "FLRT")
    surface([v3(q, zs - 1.6) for q in shaft], (190, 186, 176))
    for i in range(8):
        F, ln = face(shaft[i], shaft[i - 1])
        F.flat("Stucco", 0.1, ln - 0.1, zs - 1.7, zs - 0.5, 0.35, dirty(L(white), 0.2), 0.4)


def cells(F, u0, u1, v0, v1, holes, colour, kind="Stucco", alpha=0.4):
    """A wall with square openings, in a grid of cells."""
    us = sorted({round(x, 4) for h in holes for x in h[:2]} | {u0, u1} | {round(x, 4) for x in np.linspace(u0, u1, 1 + max(1, round((u1 - u0) / 1.1)))})
    vs = sorted({round(x, 4) for h in holes for x in h[2:]} | {v0, v1} | {round(x, 4) for x in np.linspace(v0, v1, 1 + max(1, round((v1 - v0) / 2.6)))})
    for a, b in zip(us[:-1], us[1:]):
        for c, d in zip(vs[:-1], vs[1:]):
            m, n = (a + b) / 2, (c + d) / 2
            if b - a < 1e-3 or d - c < 1e-3 or any(h[0] < m < h[1] and h[2] < n < h[3] for h in holes):
                continue
            q = [(a, c), (b, c), (b, d), (a, d)]
            F.poly(kind, [(x, y, 0) for x, y in q], [colour(x, y) for x, y in q], alpha)


# --- The big screens --------------------------------------------------------------------------------------------
SHOWS = [("BROADWAY", "IN MIAMI", (168, 32, 40), (246, 206, 96)), ("BALLET", "SEASON", (32, 40, 92), (232, 212, 232)), ("JAZZ", "ROOTS", (206, 120, 24), (40, 22, 20)),
         ("OPERA", "NIGHTS", (92, 20, 60), (240, 208, 170)), ("SYMPHONY", "MASTERWORKS", (16, 84, 96), (224, 238, 232)), ("FLAMENCO", "FESTIVAL", (190, 60, 24), (252, 236, 208))]


def screens():
    x0, y0, x1, y1 = A.BOX
    z0, z1 = A.BOXZ
    dark = (62, 68, 68)
    slab([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z1 - 0.7, z1 - 0.55, None, dirty(L(DECK), 0.05), None, "Stucco", (0.4, 0.4, 0.4))
    ring = [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1), (x0, y0, z1)]
    strip(ring, offset(ring[:-1], 0.3, True) + offset(ring[:-1], 0.3, True)[:1], z1 - 0.75, z1, (120, 124, 124), "Enamel", 0.5, "IT")
    slab([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z0 + 0.1, None, None, dark, "Stucco", (0.4, 0.4, 0.4))
    for (p, q), lit in ((((x0, y0), (x1, y0)), False), (((x1, y0), (x1, y1)), True), (((x1, y1), (x0, y1)), True), (((x0, y1), (x0, y0)), False)):
        F, ln = face(p, q)
        F.flat("Stucco", 0, ln, z0, z1, 0, dark, 0.5)
        F.bar("Enamel", 0, ln, z1 - 0.35, z1, 0, 0.12, (104, 108, 108), 0.4, "FTBLR")
        F.bar("Enamel", 0, ln, z0, z0 + 0.35, 0, 0.12, (104, 108, 108), 0.4, "FTBLR")
        if not lit:
            for k in range(round(ln / 2.4)):
                F.bar("Stucco", ln * k / round(ln / 2.4) - 0.02, ln * k / round(ln / 2.4) + 0.02, z0 + 0.35, z1 - 0.35, 0, 0.02, (40, 44, 44), 0.5, "FLR")
            continue
        a, b, c, d = 0.5, ln - 0.5, z0 + 0.6, z1 - 0.6
        F.flat("Neon", a, b, c, d, 0.10, (12, 14, 26), 0.25)
        t = d - 1.9
        letters_(F, "ADRIENNE ARSHT CENTER   2026 - 27 SEASON", ln / 2, t + 0.62, min(0.72, (b - a - 1.2) / text_shape("ADRIENNE ARSHT CENTER   2026 - 27 SEASON", "GillSans.ttc")[1]), 0.15, (236, 236, 240), "Neon", 0.28, "GillSans.ttc")
        for i in range(3):
            for j in range(2):
                n = SHOWS[(i + 3 * j + (0 if ln > 21 else 3)) % 6]
                u0, u1 = a + (b - a) * i / 3 + 0.25, a + (b - a) * (i + 1) / 3 - 0.25
                v0, v1 = c + (t - c) * j / 2 + 0.22, c + (t - c) * (j + 1) / 2 - 0.1
                F.flat("Neon", u0, u1, v0, v1, 0.112, n[2], 0.25)
                m = ((u0 + u1) / 2, v0 + (v1 - v0) * 0.34)
                for k in range(9):                                  # rays behind the title
                    t0, t1 = PI * (k + 0.15) / 9, PI * (k + 0.75) / 9
                    r = 8.0
                    q_ = box_clip([m, (m[0] + r * math.cos(t0), m[1] + r * math.sin(t0)), (m[0] + r * math.cos(t1), m[1] + r * math.sin(t1))], u0, u1, v0, v1)
                    if q_:
                        F.poly("Neon", [(x, y, 0.135) for x, y in q_], tuple(int(w * 0.8 + e * 0.2) for w, e in zip(n[2], n[3])), 0.25, want=(0, 0, 1))
                s = text_shape(n[0], "Futura.ttc")[1]
                letters_(F, n[0], m[0], m[1] + 0.35, min(1.15, (u1 - u0 - 0.6) / s), 0.18, n[3], "Neon", 0.27)
                letters_(F, n[1], m[0], m[1] - 0.75, min(0.55, (u1 - u0 - 0.6) / text_shape(n[1], "Futura.ttc")[1]), 0.18, n[3], "Neon", 0.27)
    # flag brackets under the screens
    for (p, q) in (((x1, y0 + 1), (x1, y1 - 1)), ((x1 - 1, y1), (x0 + 1, y1))):
        F, ln = face(p, q)
        for k in range(9):
            u = ln * (k + 0.5) / 9
            tube("Enamel", [F.p(u, z0 - 0.9, 0.05), F.p(u, z0 - 0.15, 1.5)], 0.03, (150, 152, 152), 0.4, 5)


# --- All of it ---------------------------------------------------------------------------------------
def everything():
    out = K.G.arrays()
    for kind, chunks in BULK.items():
        more = [np.concatenate([c[i] for c in chunks]) for i in range(4)]
        out[kind] = [np.concatenate([a, b]) for a, b in zip(out[kind], more)] if kind in out else more
    return out


def model():
    import time
    for f in (knight, ziff, podiums, promenade, paving, plaza, carnival, screens, planting):
        t = time.time()
        f()
        n = sum(len(v[0]) for v in K.G.d.values()) + sum(len(c[0]) for v in BULK.values() for c in v)
        print("%-10s %5.1f s  %8d triangles so far" % (f.__name__, time.time() - t, n // 3), flush=True)


def export(data):
    os.makedirs(os.path.join(HERE, "models"), exist_ok=True)
    np.savez_compressed(A.GEOMETRY, **{k + s: v.astype(np.float32) for k, a in data.items() for s, v in zip(("_P", "_N", "_C", "_U"), a)})
    print("GEOMETRY", {k: len(v[0]) // 3 for k, v in data.items()}, "total", sum(len(v[0]) // 3 for v in data.values()), flush=True)


# --- Pictures of that data ----------------------------------------------------------------------------
def material(kind, night):
    """The game's landmark materials, near enough: the same scans at the same scale."""
    g = Nodes(kind)
    b = g.bsdf
    col = g.new("ShaderNodeAttribute", attribute_name="col")
    colour, alpha = col.outputs["Color"], col.outputs["Alpha"]
    base = colour

    def rgb(*v):
        n = g.new("ShaderNodeRGB")
        n.outputs[0].default_value = (*v, 1)
        return n.outputs[0]
    out = g.nt.nodes["Material Output"]
    if kind in ("Stone", "Stucco"):
        c, n = scan("Keystone" if kind == "Stone" else "Stucco")
        per, k = (1.23, 0.30) if kind == "Stone" else (2.0, 0.32)
        base = g.times(colour, g.math("ADD", 1 - k, g.math("MULTIPLY", grey(g, g.image(c, per=per)), k)))
        g.link(g.normal(n, per, 0.35 if kind == "Stone" else 0.8), b.inputs["Normal"])
        b.inputs["Roughness"].default_value = 0.62 if kind == "Stone" else 0.88
    elif kind == "Enamel":
        g.link(alpha, b.inputs["Roughness"])
    elif kind == "Leaf":
        b.inputs["Roughness"].default_value = 0.55
        thru = g.new("ShaderNodeBsdfTranslucent")
        g.link(colour, thru.inputs[0])
        mx = g.new("ShaderNodeMixShader")
        mx.inputs[0].default_value = 0.25
        g.link(b.outputs[0], mx.inputs[1])
        g.link(thru.outputs[0], mx.inputs[2])
        g.link(mx.outputs[0], out.inputs[0])
    elif kind in ("Ground", "Road"):
        def laid(name, per):
            return g.times(colour, grey(g, g.image(scan(name)[0], per=per)))
        base = laid("Pavers", 2.0)
        if kind == "Ground":
            lawn = g.times(colour, g.image(scan("Lawn")[0], per=2.6).outputs["Color"])
            base = g.mix(g.math("LESS_THAN", alpha, 0.15), base, lawn)
            base = g.mix(g.math("GREATER_THAN", alpha, 0.35), base, laid("Concrete", 3.0))
            base = g.mix(g.math("GREATER_THAN", alpha, 0.90), base, laid("Wild", 1.6))
        g.link(g.normal(scan("Pavers")[1], 2.0, 0.6), b.inputs["Normal"])
        b.inputs["Roughness"].default_value = 0.85
    elif kind == "Curtain":
        b.inputs["Roughness"].default_value = 0.08
    elif kind == "Clear":                                        # thin tinted glass
        thru, gloss, mx, fr = (g.new("ShaderNode" + n) for n in ("BsdfTransparent", "BsdfGlossy", "MixShader", "Fresnel"))
        g.link(g.mix(0.75 if night else 0.35, colour, rgb(1, 1, 1)), thru.inputs[0])
        gloss.inputs["Roughness"].default_value = 0.02
        fr.inputs["IOR"].default_value = 1.75
        g.link(g.math("ADD", g.math("MULTIPLY", fr.outputs[0], 0.95), 0.10), mx.inputs[0])
        g.link(thru.outputs[0], mx.inputs[1])
        g.link(gloss.outputs[0], mx.inputs[2])
        haze, mh = g.new("ShaderNodeBsdfDiffuse"), g.new("ShaderNodeMixShader")      # its fired dots and dust
        g.link(colour, haze.inputs[0])
        mh.inputs[0].default_value = 0.05 if night else 0.20
        g.link(mx.outputs[0], mh.inputs[1])
        g.link(haze.outputs[0], mh.inputs[2])
        g.link(mh.outputs[0], out.inputs[0])
    elif kind == "Lobby":
        b.inputs["Roughness"].default_value = 0.7
        g.link(g.times(colour, rgb(1.0, 0.60, 0.33)) if night else colour, b.inputs["Emission Color"])
        g.link(g.math("MULTIPLY", alpha, 0.42 if night else 0.05), b.inputs["Emission Strength"])
    elif kind == "Neon":
        b.inputs["Roughness"].default_value = 0.4
        g.link(colour, b.inputs["Emission Color"])
        g.link(g.math("MULTIPLY", alpha, 7.0 if night else 1.6), b.inputs["Emission Strength"])
    elif kind == "Glass":
        b.inputs["Roughness"].default_value = 0.06
        b.inputs["Specular IOR Level"].default_value = 0.9
        base = g.times(colour, rgb(0.35, 0.40, 0.40))
        if night:
            on = g.math("GREATER_THAN", g.math("FRACT", g.math("MULTIPLY_ADD", alpha, 7.31, 0.17)), 0.45)
            g.link(rgb(1.0, 0.64, 0.34), b.inputs["Emission Color"])
            g.link(g.math("MULTIPLY", on, g.math("ADD", 0.16, g.math("MULTIPLY", 0.30, g.math("FRACT", g.math("MULTIPLY", alpha, 53.0))))), b.inputs["Emission Strength"])
    g.link(base, b.inputs["Base Color"])
    if kind != "Leaf":                                           # the game does not draw back faces: nor does this
        last = out.inputs[0].links[0].from_socket
        clear, both, geo, ray = (g.new("ShaderNode" + n) for n in ("BsdfTransparent", "MixShader", "NewGeometry", "LightPath"))
        g.link(g.math("MULTIPLY", geo.outputs["Backfacing"], ray.outputs["Is Camera Ray"]), both.inputs[0])
        g.link(last, both.inputs[1])
        if CHECK and kind != "Clear":                                                # the check: back faces in magenta
            clear = g.new("ShaderNodeEmission")
            clear.inputs[0].default_value = (1, 0, 1, 1)
            clear.inputs[1].default_value = 4.0
        g.link(clear.outputs[0], both.inputs[2])
        g.link(both.outputs[0], out.inputs[0])
    return g.m


CHECK = "--check" in sys.argv
NEIGHBOURS = []


def block(name, lo, hi, c, windows=False, rough=0.9):
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)] if z1 > z0 else [(0, 1, 2, 3)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    g = Nodes(name)
    g.bsdf.inputs["Roughness"].default_value = rough
    if windows:
        sep = g.new("ShaderNodeSeparateXYZ")
        g.link(g.new("ShaderNodeTexCoord").outputs["Object"], sep.inputs[0])
        a = g.math("LESS_THAN", g.math("FRACT", g.math("MULTIPLY", g.math("ADD", sep.outputs[0], sep.outputs[1]), 1 / 3.4)), 0.6)
        d = g.math("LESS_THAN", g.math("FRACT", g.math("MULTIPLY", sep.outputs[2], 1 / 3.5)), 0.6)
        w, k = g.new("ShaderNodeRGB"), g.new("ShaderNodeRGB")
        w.outputs[0].default_value, k.outputs[0].default_value = (*c, 1), (0.05, 0.08, 0.10, 1)
        g.link(g.mix(g.math("MULTIPLY", a, d), w.outputs[0], k.outputs[0]), g.bsdf.inputs["Base Color"])
    else:
        g.bsdf.inputs["Base Color"].default_value = (*c, 1)
    me.materials.append(g.m)
    return o


def boughs():
    have = {}
    for me, m in import_prop(os.path.join(PROJECT, "Tools", "plants", "polyhaven", "searsia_lucida", "searsia_lucida_2k.gltf"), 0):
        m = m.copy()
        m.translation = Vector((0, 0, 0))
        have.setdefault(me.name.split("lucida_")[1][0], []).append((me, m))
    done = set()
    for parts in have.values():                                   # a fresher green (wants a tint in the game too)
        for me, _ in parts:
            for mt in me.materials:
                if mt.name in done or not mt.use_nodes:
                    continue
                done.add(mt.name)
                nt = mt.node_tree
                sock = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
                sock = sock and sock.inputs["Base Color"]
                if sock and sock.links:
                    mx = nt.nodes.new("ShaderNodeMix")
                    mx.data_type, mx.blend_type, mx.clamp_factor = "RGBA", "MULTIPLY", False
                    mx.inputs[0].default_value = 1.0
                    nt.links.new(sock.links[0].from_socket, mx.inputs[6])
                    mx.inputs[7].default_value = (1.10, 1.50, 0.82, 1)
                    nt.links.new(mx.outputs[2], sock)
    for p in A.props():
        M = Matrix.Translation(Vector(p["at"])) @ Matrix.Rotation(math.radians(p["yaw"]), 4, "Z") @ Matrix.Scale(p["scale"], 4)
        for me, m in have[p["mesh"][-1]]:
            o = bpy.data.objects.new("bough", me)
            scene.collection.objects.link(o)
            o.matrix_world = M @ m


SUN = (0.34, -0.66, 0.74)


def picture_scene(data, night, props=True):
    del NEIGHBOURS[:]
    for o in list(scene.collection.objects):
        bpy.data.objects.remove(o)
    for kind, (P, N, C, U) in data.items():
        n = len(P) // 3
        me = bpy.data.meshes.new(kind)
        me.vertices.add(3 * n)
        me.vertices.foreach_set("co", P.astype(np.float32).ravel())
        me.loops.add(3 * n)
        me.loops.foreach_set("vertex_index", np.arange(3 * n, dtype=np.int32))
        me.polygons.add(n)
        me.polygons.foreach_set("loop_start", np.arange(0, 3 * n, 3, dtype=np.int32))
        me.update()
        me.color_attributes.new("col", "FLOAT_COLOR", "POINT").data.foreach_set("color", C.astype(np.float32).ravel())
        me.uv_layers.new(name="uv").data.foreach_set("uv", U.astype(np.float32).ravel())
        me.polygons.foreach_set("use_smooth", [True] * n)
        me.normals_split_custom_set_from_vertices(N.astype(np.float32))
        me.materials.append(material(kind, night))
        scene.collection.objects.link(bpy.data.objects.new(kind, me))
    if props:
        boughs()
    asphalt = (0.10, 0.10, 0.10)
    block("ground", (-900, -900, -0.16), (900, 900, -0.16), (0.17, 0.165, 0.155))
    for name, *q in (("biscayne", A.BISC[0], -900, A.BISC[1], 900, -0.13), ("ne2", -178, -900, A.KERB_W, 900, -0.128), ("bayshore", A.KERB_E, -900, 97, 900, -0.126), ("n14", -900, A.KERB_N, 900, 69, -0.124), ("s13", -900, -84, 900, -68.0, -0.122)):
        block(name, (q[0], q[1], q[4]), (q[2], q[3], q[4]), asphalt)
    for k in range(-40, 40):                                     # Biscayne's lane lines
        for x in (-22.4, -15.8):
            block("line", (x - 0.06, k * 12.0, -0.118 if not -30 < k * 12.0 < 23 else -0.09), (x + 0.06, k * 12.0 + 3, -0.118 if not -30 < k * 12.0 < 23 else -0.09), (0.7, 0.7, 0.68))
    for name, *q, col in (("sq", -90, 84, -45, 130, 120, (.52, .54, .56)), ("mel", 10, 84, 60, 120, 128, (.55, .54, .50)), ("w1", -240, -30, -190, 20, 34, (.5, .47, .42)), ("w2", -236, 40, -190, 90, 18, (.46, .44, .4)),
                          ("s1", -150, -150, -100, -100, 60, (.5, .5, .5)), ("e1", 130, 40, 170, 90, 90, (.56, .56, .54))):
        NEIGHBOURS.append(block(name, (q[0], q[1], -0.1), (q[2], q[3], q[4]), col, True))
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
        sky.sun_elevation, sky.sun_rotation, sky.sun_disc = math.radians(46), math.radians(150), False
        bw, mix, path, f = (nt.nodes.new("ShaderNode" + n) for n in ("RGBToBW", "Mix", "LightPath", "Math"))
        mix.data_type, f.operation = "RGBA", "MULTIPLY_ADD"
        nt.links.new(sky.outputs[0], bw.inputs[0])
        nt.links.new(path.outputs["Is Camera Ray"], f.inputs[0])
        f.inputs[1].default_value, f.inputs[2].default_value = -0.75, 0.75
        nt.links.new(f.outputs[0], mix.inputs["Factor"])
        nt.links.new(sky.outputs[0], next(i for i in mix.inputs if i.name == "A" and i.type == "RGBA"))
        nt.links.new(bw.outputs[0], next(i for i in mix.inputs if i.name == "B" and i.type == "RGBA"))
        nt.links.new(next(o for o in mix.outputs if o.type == "RGBA"), bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 0.34
        d = bpy.data.lights.new("sun", "SUN")
        d.energy, d.color, d.angle = 5.2, (1.0, 0.93, 0.82), math.radians(0.53)
        o = bpy.data.objects.new("sun", d)
        scene.collection.objects.link(o)
        o.rotation_euler = (-Vector(SUN)).to_track_quat("-Z", "Y").to_euler()
    else:
        bg.inputs["Color"].default_value = (0.016, 0.026, 0.075, 1)
        bg.inputs["Strength"].default_value = 1.0
        for q in A.lights():
            if q["kind"] == "rect":
                d = bpy.data.lights.new("a", "AREA")
                d.shape = "RECTANGLE"
                d.size, d.size_y = q["width"], q["height"]
                d.energy, d.color = q["lumens"] * 0.55, lin(q["colour"])
                o = bpy.data.objects.new("a", d)
                o.rotation_euler = Vector(q["aim"]).to_track_quat("-Z", "Y").to_euler()
                o.visible_camera = False
            else:
                d = bpy.data.lights.new("p", "POINT")
                d.energy, d.color, d.shadow_soft_size = q["lumens"] * 0.24, lin(q["colour"]), 0.12
                o = bpy.data.objects.new("p", d)
            scene.collection.objects.link(o)
            o.location = q["at"]


def camera(eye, at, fov, size, shift=(0.0, 0.0)):
    d = bpy.data.cameras.new("cam")
    d.sensor_fit, d.angle_y, d.clip_end = "VERTICAL", math.radians(fov), 5000
    d.shift_x, d.shift_y = shift
    o = bpy.data.objects.new("cam", d)
    scene.collection.objects.link(o)
    o.location = eye
    o.rotation_euler = (Vector(at) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    scene.camera = o
    scene.render.resolution_x, scene.render.resolution_y = size


def render(name, samples):
    import addon_utils
    addon_utils.enable("cycles")
    cp = bpy.context.preferences.addons["cycles"].preferences
    cp.compute_device_type = "METAL"
    cp.get_devices()
    for d in cp.devices:
        d.use = d.type == "METAL"
    scene.render.engine = "CYCLES"
    c = scene.cycles
    c.device, c.samples, c.transparent_max_bounces, c.use_denoising = "GPU", samples, 24, True
    scene.render.use_persistent_data = True
    scene.view_settings.view_transform, scene.view_settings.look = "Khronos PBR Neutral", "None"
    scene.view_settings.exposure = 0.55 if name.startswith("night") else -0.7
    scene.render.filepath = os.path.join(SHOTS, name + ("_check" if CHECK else "") + ".png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", scene.render.filepath, flush=True)


VIEWS = {
    "flank": ((110.0, 20.0, 55.0), (58.0, -22.0, 34.0), 22, (1200, 900)),
    "corner": ((-120.0, -92.0, 4.0), (-138.0, -48.0, 4.0), 30, (1200, 900)),
    "rail": ((52.0, 64.0, 1.8), (50.0, 57.0, 1.6), 40, (1200, 800)),
    "day": ((40.0, -190.0, 62.0), (-32.0, -4.0, 12.0), 38, (1600, 1000)),
    "ziff": ((-66.0, -118.0, 5.0), (-88.0, -50.0, 15.0), 44, (1600, 1100)),
    "knight": ((79.0, 80.0, 2.0), (36.0, 38.0, 13.5), 56, (1600, 1100)),
    "plaza": ((-27.0, -3.0, 1.75), (-66.0, -9.0, 9.0), 62, (1600, 1000)),
    "street": ((-15.5, -58.0, 1.7), (-19.5, 26.0, 8.5), 50, (1600, 1100)),
    "plaza_e": ((-27.0, -7.0, 1.75), (10.0, 9.0, 9.5), 64, (1600, 1000)),
    "marquee_z": ((-60.0, -80.0, 1.7), (-90.0, -60.0, 8.0), 52, (1600, 1000)),
    "marquee_k": ((63.0, 66.0, 1.7), (36.0, 47.0, 8.0), 56, (1600, 1000)),
    "tower": ((-14.0, -68.0, 1.7), (-41.0, -34.0, 17.0), 58, (1100, 1500)),
    "west": ((-176.0, -58.0, 1.7), (-140.0, 0.0, 10.0), 60, (1600, 1000)),
    "screens": ((-13.0, 74.0, 1.7), (-46.0, 40.0, 11.0), 56, (1600, 1000)),
    "aerial": ((95.0, 185.0, 78.0), (-20.0, 0.0, 10.0), 38, (1600, 1000)),
    "knight_s": ((62.0, -96.0, 3.0), (42.0, -40.0, 14.0), 54, (1600, 1100)),
}


def earth(name):
    """One of the Google Earth views, from its own camera."""
    import re
    lat, lon, alt, dist, h, t = MATCH[name]
    e, n = lat, lon
    h, t = math.radians(h), math.radians(t)
    f = np.array([math.sin(h) * math.sin(t), math.cos(h) * math.sin(t), -math.cos(t)])
    eye = np.array([e, n, alt - A.GROUND]) - f * dist
    return tuple(eye), tuple(eye + f * 100), 35.0, (1174, 795)


MATCH = {}


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    wanted = [a for a in args if not a.startswith("--")]
    with open(os.path.join(HERE, "models", "arsht_views.txt")) as f:       # Earth cameras in metres (arsht_measure.py views)
        for ln in f:
            k, *v = ln.split()
            MATCH["earth_" + k] = tuple(float(x) for x in v)
    VIEWS.update({k: earth(k) for k in MATCH})
    if "--reuse" in args:
        d = np.load(A.GEOMETRY)
        data = {k[:-2]: [d[k[:-2] + t].astype(float) for t in ("_P", "_N", "_C", "_U")] for k in d.files if k.endswith("_P")}
    else:
        model()
        data = everything()
        export(data)
    os.makedirs(SHOTS, exist_ok=True)
    samples = 20 if "--draft" in args else 56
    scene.render.resolution_percentage = 50 if "--draft" in args else 100
    for night in (False, True):
        names = [w for w in wanted if w.startswith("night") == night]
        if not names:
            continue
        picture_scene(data, night, "--bare" not in args)
        for name in names:
            v = name[6:] if name.startswith("night_") else ("day" if name == "night" else name)
            for o in NEIGHBOURS:
                o.hide_render = True
            camera(*VIEWS[v])
            render(name, samples)
    if "--save" in args:
        picture_scene(data, False)
        camera(*VIEWS["day"])
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SHOTS, "arsht.blend"), compress=True)
        print("SAVED")


main()
