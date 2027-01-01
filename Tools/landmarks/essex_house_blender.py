"""Models the Essex House (essex_house.py has its dimensions and sources) in Blender and
writes what the game takes: triangles by landmark material with their colours.

  blender -b --factory-startup -P Tools/landmarks/essex_house_blender.py [-- --render day night street match ...]

Writes models/essex_house_geo.npz and, with --render, pictures of exactly that data to
Saved/Landmarks/essex_house/ (and essex_house.blend there, to look round it).

The building's outline is one path (front, rounded corner, 10th Street face, rounded
corner, courtyard, back, north side): walls, windows, eyebrows and speed lines are laid
along it by distance s, height z and depth d out from the wall, so they follow the curves.
"""
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import essex_house as E  # noqa: E402
from kit import lin, stroke_outline  # noqa: E402
from letters import lay_out  # noqa: E402

PROJECT = os.path.dirname(os.path.dirname(HERE))
SHOTS = os.path.join(PROJECT, "Saved", "Landmarks", "essex_house")

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
RNG = random.Random(1938)
Z = np.array([0.0, 0.0, 1.0])
IRONC = (60, 62, 64)


# --- Triangle store ------------------------------------------------------------------------
class Geo:
    """Triangles by landmark material: positions, normals, colour (linear rgb + alpha), uv."""

    def __init__(self):
        self.d = {}
        self._lin = {}

    def colour(self, c):
        if c not in self._lin:
            self._lin[c] = lin(c)
        return self._lin[c]

    def _add(self, kind, p, n, rgb, al, uv):
        e = self.d.setdefault(kind, ([], [], [], []))
        for k in range(len(p)):
            e[0].append(p[k])
            e[1].append(n[k])
            e[2].append(rgb + [al[k]])
            e[3].append(uv[k])

    def tri(self, kind, pts, want, colour, alpha=0.1, normals=None):
        p = [np.asarray(q, float) for q in pts]
        n = np.cross(p[1] - p[0], p[2] - p[0])
        ln = np.linalg.norm(n)
        if ln < 1e-10:
            return
        n /= ln
        order = [0, 1, 2]
        if np.dot(n, want) < 0:
            order = [0, 2, 1]
            n = -n
        al = alpha if isinstance(alpha, (list, tuple)) else [alpha] * 3
        if abs(n[2]) > 0.7:
            uv = [(q[0], q[1]) for q in p]
        else:
            t = np.array([-n[1], n[0], 0.0])
            uv = [(float(q @ t), q[2]) for q in p]
        nn = normals if normals is not None else [n] * 3
        self._add(kind, [p[i] for i in order], [np.asarray(nn[i], float) for i in order],
                  [v for v in self.colour(colour)], [al[i] for i in order], [uv[i] for i in order])

    def quad(self, kind, pts, want, colour, alpha=0.1, normals=None, us=None):
        """A quad (4 points in order round) facing `want`; us: its own u along the wall."""
        p = [np.asarray(q, float) for q in pts]
        al = alpha if isinstance(alpha, (list, tuple)) else [alpha] * 4
        n = np.cross(p[2] - p[0], p[3] - p[1])
        ln = np.linalg.norm(n)
        if ln < 1e-10:
            return
        n /= ln
        order = [0, 1, 2, 3]
        if np.dot(n, want) < 0:
            order = [3, 2, 1, 0]
            n = -n
        if abs(n[2]) > 0.7:
            uv = [(q[0], q[1]) for q in p]
        elif us is not None:
            uv = [(u, q[2]) for u, q in zip(us, p)]
        else:
            t = np.array([-n[1], n[0], 0.0])
            uv = [(float(q @ t), q[2]) for q in p]
        nn = normals if normals is not None else [n] * 4
        rgb = [v for v in self.colour(colour)]
        for tri in ((0, 1, 2), (0, 2, 3)):
            ids = [order[k] for k in tri]
            self._add(kind, [p[i] for i in ids], [np.asarray(nn[i], float) for i in ids], rgb,
                      [al[i] for i in ids], [uv[i] for i in ids])

    def tris(self):
        return sum(len(v[0]) // 3 for v in self.d.values())

    def arrays(self):
        return {k: [np.array(a, float) for a in v] for k, v in self.d.items() if v[0]}


G = Geo()


def jitter(c, amount=0.02):
    f = 1.0 + RNG.uniform(-amount, amount)
    return (min(255, int(c[0] * f)), min(255, int(c[1] * f)), min(255, int(c[2] * f)))


def box(kind, lo, hi, colour, alpha=0.1, faces="xXyYzZ"):
    """An axis-aligned box: lower-case face = the low side of that axis."""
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
        G.quad(kind, pts, want, colour, alpha)


def cyl(kind, cx, cy, r0, z0, z1, colour, alpha=0.1, r1=None, sides=24, caps="Zz"):
    """A round (or tapered) upright, smooth shaded."""
    r1 = r0 if r1 is None else r1
    slope = (r0 - r1) / max(z1 - z0, 1e-6)
    for i in range(sides):
        a, b = 2 * math.pi * i / sides, 2 * math.pi * (i + 1) / sides
        ca, sa, cb, sb = math.cos(a), math.sin(a), math.cos(b), math.sin(b)
        na = np.array([ca, sa, slope]) / math.hypot(1, slope)
        nb = np.array([cb, sb, slope]) / math.hypot(1, slope)
        G.quad(kind, [(cx + r0 * ca, cy + r0 * sa, z0), (cx + r0 * cb, cy + r0 * sb, z0),
                      (cx + r1 * cb, cy + r1 * sb, z1), (cx + r1 * ca, cy + r1 * sa, z1)],
               na + nb, colour, alpha, normals=[na, nb, nb, na], us=[a * r0, b * r0, b * r0, a * r0])
        if "Z" in caps and r1 > 0:
            G.tri(kind, [(cx, cy, z1), (cx + r1 * ca, cy + r1 * sa, z1), (cx + r1 * cb, cy + r1 * sb, z1)], Z, colour, alpha)
        if "z" in caps and r0 > 0:
            G.tri(kind, [(cx, cy, z0), (cx + r0 * ca, cy + r0 * sa, z0), (cx + r0 * cb, cy + r0 * sb, z0)], -Z, colour, alpha)


def tube(kind, path, r, colour, alpha=0.1, sides=6, closed=False):
    """A round bar along a 3D polyline, smooth shaded."""
    path = [np.array(p, float) for p in path]
    path = [p for i, p in enumerate(path) if i == 0 or np.linalg.norm(p - path[i - 1]) > 1e-4]
    if len(path) < 2:
        return
    if closed and np.linalg.norm(path[0] - path[-1]) < 1e-4:
        path = path[:-1]
    n = len(path)
    rings, norms = [], []
    prev = None
    for i, p in enumerate(path):
        t = path[(i + 1) % n if closed else min(i + 1, n - 1)] - path[(i - 1) % n if closed else max(i - 1, 0)]
        t /= np.linalg.norm(t)
        if prev is None:
            a = np.cross(t, [0, 0, 1.0])
            if np.linalg.norm(a) < 0.2:
                a = np.cross(t, [1.0, 0, 0])
        else:
            a = prev - t * float(prev @ t)
        a /= np.linalg.norm(a)
        prev = a
        b = np.cross(t, a)
        ns = [math.cos(2 * math.pi * k / sides) * a + math.sin(2 * math.pi * k / sides) * b for k in range(sides)]
        norms.append(ns)
        rings.append([p + r * v for v in ns])
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        for k in range(sides):
            m = (k + 1) % sides
            G.quad(kind, [rings[i][k], rings[i][m], rings[j][m], rings[j][k]], norms[i][k] + norms[i][m], colour, alpha,
                   normals=[norms[i][k], norms[i][m], norms[j][m], norms[j][k]])


def polygon(kind, pts, z, want_up, colour, alpha=0.1):
    """A flat (possibly concave) plan polygon at height z."""
    vs = [Vector((x, y, 0.0)) for x, y in pts]
    want = Z if want_up else -Z
    for tri in tessellate_polygon([vs]):
        G.tri(kind, [(vs[i].x, vs[i].y, z) for i in tri], want, colour, alpha)


def prism(kind, ring, z0, z1, colour, alpha=0.1, top=True, bottom=False):
    """A plan outline extruded upward (ring anticlockwise or not; faces point away from it)."""
    ring = [(float(x), float(y)) for x, y in ring]
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:] + ring[:1]))
    if area < 0:
        ring = ring[::-1]
    for a, b in zip(ring, ring[1:] + ring[:1]):
        out = np.array([b[1] - a[1], a[0] - b[0], 0.0])
        if np.linalg.norm(out) < 1e-6:
            continue
        G.quad(kind, [(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)], out, colour, alpha)
    if top:
        polygon(kind, ring, z1, True, colour, alpha)
    if bottom:
        polygon(kind, ring, z0, False, colour, alpha)


# --- The outline as a path ---------------------------------------------------------------------
class Path:
    def __init__(self):
        self.segs = []
        self.length = 0.0

    def line(self, a, b):
        a, b = np.array(a, float), np.array(b, float)
        ln = float(np.linalg.norm(b - a))
        self.segs.append(("l", self.length, ln, a, (b - a) / ln))
        self.length += ln
        return self

    def arc(self, c, r, a0, a1):
        ln = r * math.radians(abs(a1 - a0))
        self.segs.append(("a", self.length, ln, np.array(c, float), r, a0, a1))
        self.length += ln
        return self

    def seg(self, s):
        for i, g in enumerate(self.segs):
            if s <= g[1] + g[2] + 1e-9:
                return i
        return len(self.segs) - 1

    def at(self, s, i=None):
        """(point, way out) in plan at distance s."""
        g = self.segs[self.seg(s) if i is None else i]
        u = s - g[1]
        if g[0] == "l":
            _, _, _, a, t = g
            return a + t * u, np.array([t[1], -t[0]])
        _, _, ln, c, r, a0, a1 = g
        th = math.radians(a0 + (a1 - a0) * u / ln)
        out = np.array([math.sin(th), -math.cos(th)])
        return c + r * out, out

    def P(self, s, z, d=0.0, i=None):
        p, n = self.at(s, i)
        return np.array([p[0] + n[0] * d, p[1] + n[1] * d, z])

    def N(self, s, i=None):
        n = self.at(s, i)[1]
        return np.array([n[0], n[1], 0.0])

    def spans(self, s0, s1, flat=0.9, curve=0.2):
        """[(segment, sa, sb)] covering s0..s1, short enough to shade and to follow curves."""
        out = []
        for i, g in enumerate(self.segs):
            a, b = max(s0, g[1]), min(s1, g[1] + g[2])
            if b - a < 1e-5:
                continue
            n = max(1, int(math.ceil((b - a) / (flat if g[0] == "l" else curve))))
            out += [(i, a + (b - a) * k / n, a + (b - a) * (k + 1) / n) for k in range(n)]
        return out


# The upper floors' outline, anticlockwise from the north corner (essex_house.py's plan).
UP = Path()
UP.line((0, 0), (E.W - E.SW_R, 0))
UP.arc((E.W - E.SW_R, E.SW_R), E.SW_R, 0, 90)
UP.line((E.W, E.SW_R), (E.W, E.WEST_D - E.SE_R))
UP.arc((E.W - E.SE_R, E.WEST_D - E.SE_R), E.SE_R, 90, 180)
UP.line((E.W - E.SE_R, E.WEST_D), (E.MID_X, E.WEST_D))
UP.line((E.MID_X, E.WEST_D), (E.MID_X, E.MID_D))
UP.line((E.MID_X, E.MID_D), (E.EAST_X, E.MID_D))
UP.line((E.EAST_X, E.MID_D), (E.EAST_X, E.D))
UP.line((E.EAST_X, E.D), (0, E.D))
UP.line((0, E.D), (0, 0))
SEG = [g[1] for g in UP.segs]           # where each segment starts
S_SW, S_SOUTH, S_SE, S_COURT_N, S_COURT_BACK, S_EAST_W, S_EAST_S, S_REAR, S_NORTH = SEG[1:]


def s_south(y):
    return S_SOUTH + (y - E.SW_R)


def s_east_wing(y):
    return S_EAST_S + (y - E.MID_D)


def s_court_back(y):
    return S_COURT_BACK + (y - E.WEST_D)


def s_court_n(x):
    return S_COURT_N + (E.W - E.SE_R - x)


def s_north(y):
    return S_NORTH + (E.D - y)


# --- Walls, mouldings and ledges along a path -----------------------------------------------------
def stain(s, z):
    """A little weathering: more low down, streaks under the ledges, uneven everywhere."""
    n = 0.5 + 0.25 * math.sin(s * 1.7 + z * 0.9 + 1.3) * math.cos(z * 0.7 - s * 0.5) + 0.25 * math.sin(s * 4.3 + 0.7) * math.sin(z * 0.35 + 1.1)
    streak = max(0.0, math.sin(s * 9.1) * math.sin(s * 2.3 + 0.7))
    under = 0.0
    for top in (E.BROW2[0], E.BROW3[0], E.CANOPY[0], E.PARAPET - 0.1):
        if 0.0 <= top - z < 0.9:
            under = max(under, (1.0 - (top - z) / 0.9))
    return float(np.clip(0.02 + 0.22 * max(0.0, 1.0 - z / 2.2) + 0.07 * n + 0.22 * streak * under, 0.0, 0.7))


def strip(path, s0, s1, z0, z1, d, kind, colour, alpha=0.1, out=True):
    """A band on the wall face at depth d."""
    for i, a, b in path.spans(s0, s1):
        na, nb = path.N(a, i), path.N(b, i)
        if not out:
            na, nb = -na, -nb
        G.quad(kind, [path.P(a, z0, d, i), path.P(b, z0, d, i), path.P(b, z1, d, i), path.P(a, z1, d, i)], na + nb, colour, alpha,
               normals=[na, nb, nb, na], us=[a, b, b, a])


def box_s(path, s0, s1, z0, z1, d0, d1, kind, colour, alpha=0.1, faces="oTBle"):
    """A box bent along the path: o outer, i inner, T top, B bottom, l/e the ends."""
    if "o" in faces:
        strip(path, s0, s1, z0, z1, d1, kind, colour, alpha)
    if "i" in faces:
        strip(path, s0, s1, z0, z1, d0, kind, colour, alpha, out=False)
    for i, a, b in path.spans(s0, s1):
        for f, z, w in (("T", z1, Z), ("B", z0, -Z)):
            if f in faces:
                G.quad(kind, [path.P(a, z, d0, i), path.P(b, z, d0, i), path.P(b, z, d1, i), path.P(a, z, d1, i)], w, colour, alpha)
    for f, s, sign in (("l", s0, -1), ("e", s1, 1)):
        if f in faces:
            i = path.seg(s + (-1e-6 if sign > 0 else 1e-6))
            n = path.N(s, i)
            t = np.array([-n[1], n[0], 0.0])
            G.quad(kind, [path.P(s, z0, d0, i), path.P(s, z0, d1, i), path.P(s, z1, d1, i), path.P(s, z1, d0, i)], t * sign, colour, alpha)


def ledge(path, s0, s1, z0, z1, proj, colour=E.TRIM, edge=E.BLUE_GREY, round_l=True, round_r=True):
    """An eyebrow: a thin slab out from the wall, its ends rounded in plan, a grey line
    along the top of its edge."""
    r = proj * 0.96
    ss = {s0, s1}
    for i, a, b in path.spans(s0, s1, flat=0.8):
        ss.update((a, b))
    for k in range(1, 9):
        t = r * (1 - math.cos(k * math.pi / 16))
        if round_l and s0 + t < s1:
            ss.add(s0 + t)
        if round_r and s1 - t > s0:
            ss.add(s1 - t)
    ss = sorted(ss)

    def depth(s):
        dd = proj
        for on, e in ((round_l, s - s0), (round_r, s1 - s)):
            if on and e < r:
                dd = min(dd, proj - r + math.sqrt(max(r * r - (r - e) ** 2, 0.0)))
        return max(dd, 0.02)

    zg = z1 - 0.075
    for a, b in zip(ss[:-1], ss[1:]):
        if b - a < 1e-5:
            continue
        i = path.seg((a + b) / 2)
        da, db = depth(a), depth(b)
        for lo, hi, c in ((z0, zg, colour), (zg, z1, edge)):
            q = [path.P(a, lo, da, i), path.P(b, lo, db, i), path.P(b, hi, db, i), path.P(a, hi, da, i)]
            G.quad("Stucco", q, path.N((a + b) / 2, i), jitter(c, 0.01), 0.08)
        G.quad("Stucco", [path.P(a, z1, 0, i), path.P(b, z1, 0, i), path.P(b, z1, db, i), path.P(a, z1, da, i)], Z, colour, 0.18)
        G.quad("Stucco", [path.P(a, z0, 0, i), path.P(b, z0, 0, i), path.P(b, z0, db, i), path.P(a, z0, da, i)], -Z, colour, 0.08)
    for s, on, sign in ((s0, round_l, -1), (s1, round_r, 1)):
        dd = depth(s)
        i = path.seg(s + (-1e-6 if sign > 0 else 1e-6))
        n = path.N(s, i)
        G.quad("Stucco", [path.P(s, z0, 0, i), path.P(s, z0, dd, i), path.P(s, z1, dd, i), path.P(s, z1, 0, i)],
               np.array([-n[1], n[0], 0.0]) * sign, colour, 0.08)


def wall(path, s0, s1, z0, z1, holes, colour=E.WHITE, kind="Stucco", d=0.0, plain=False):
    """The wall from s0 to s1 and z0 to z1 with rectangular holes (sa, sb, za, zb) left out."""
    holes = [h for h in holes if h[1] > s0 + 1e-6 and h[0] < s1 - 1e-6 and h[3] > z0 + 1e-6 and h[2] < z1 - 1e-6]
    vs = sorted({z0, z1} | {min(max(h[2], z0), z1) for h in holes} | {min(max(h[3], z0), z1) for h in holes})
    for za, zb in zip(vs[:-1], vs[1:]):
        if zb - za < 1e-6:
            continue
        cover = sorted([h for h in holes if h[2] <= za + 1e-6 and h[3] >= zb - 1e-6])
        cur, pieces = s0, []
        for h in cover:
            if h[0] > cur + 1e-6:
                pieces.append((cur, h[0]))
            cur = max(cur, h[1])
        if cur < s1 - 1e-6:
            pieces.append((cur, s1))
        nz = max(1, int(math.ceil((zb - za) / 0.8)))
        for sa, sb in pieces:
            for i, a, b in path.spans(sa, sb):
                na, nb = path.N(a, i), path.N(b, i)
                for j in range(nz):
                    v0, v1 = za + (zb - za) * j / nz, za + (zb - za) * (j + 1) / nz
                    al = 0.06 if plain else [stain(a, v0), stain(b, v0), stain(b, v1), stain(a, v1)]
                    G.quad(kind, [path.P(a, v0, d, i), path.P(b, v0, d, i), path.P(b, v1, d, i), path.P(a, v1, d, i)],
                           na + nb, colour, al, normals=[na, nb, nb, na], us=[a, b, b, a])


def reveal(path, h, depth, colour=(224, 224, 220)):
    """The four faces of an opening, going in `depth`."""
    s0, s1, z0, z1 = h
    for s, sign in ((s0, 1), (s1, -1)):
        i = path.seg(s + 1e-6 * sign)
        n = path.N(s, i)
        t = np.array([-n[1], n[0], 0.0])
        G.quad("Stucco", [path.P(s, z0, 0, i), path.P(s, z0, -depth, i), path.P(s, z1, -depth, i), path.P(s, z1, 0, i)], t * sign, colour, 0.1)
    for i, a, b in path.spans(s0, s1):
        for z, w in ((z0, Z), (z1, -Z)):
            G.quad("Stucco", [path.P(a, z, 0, i), path.P(b, z, 0, i), path.P(b, z, -depth, i), path.P(a, z, -depth, i)], w, colour, 0.12)


# --- Flat frames: for windows, doors and anything on a straight piece ------------------------------
class Facet:
    """An upright plane from plan point a to b (a on the viewer's left): at(u, z, d)."""

    def __init__(self, a, b):
        self.a = np.array(a[:2], float)
        v = np.array(b[:2], float) - self.a
        self.L = float(np.linalg.norm(v))
        self.u = v / self.L
        self.n = np.array([self.u[1], -self.u[0]])
        self.N = np.array([self.n[0], self.n[1], 0.0])
        self.T = np.array([self.u[0], self.u[1], 0.0])

    def at(self, u, z, d=0.0):
        p = self.a + self.u * u + self.n * d
        return np.array([p[0], p[1], z])

    def quad(self, kind, u0, u1, z0, z1, d, colour, alpha=0.1):
        G.quad(kind, [self.at(u0, z0, d), self.at(u1, z0, d), self.at(u1, z1, d), self.at(u0, z1, d)], self.N, colour, alpha, us=[u0, u1, u1, u0])

    def box(self, kind, u0, u1, z0, z1, d0, d1, colour, alpha=0.1, faces="olerTB"):
        if "o" in faces:
            self.quad(kind, u0, u1, z0, z1, d1, colour, alpha)
        for f, u, sign in (("l", u0, -1), ("e", u1, 1), ("r", u1, 1)):
            if f in faces and (f != "e" or "r" not in faces):
                G.quad(kind, [self.at(u, z0, d0), self.at(u, z0, d1), self.at(u, z1, d1), self.at(u, z1, d0)], self.T * sign, colour, alpha)
        for f, z, w in (("T", z1, Z), ("B", z0, -Z)):
            if f in faces:
                G.quad(kind, [self.at(u0, z, d0), self.at(u1, z, d0), self.at(u1, z, d1), self.at(u0, z, d1)], w, colour, alpha)


def lit(r, on=0.55):
    return (r * 7.31 + 0.17) % 1.0 >= 1.0 - on


def room(want=None, lo=0.43, hi=0.77):
    """A pane's room for M_LandmarkGlass: curtains by default (alpha 0.42 to 0.78), lit or not."""
    want = RNG.random() < 0.55 if want is None else want
    for _ in range(96):
        r = lo + (hi - lo) * RNG.random()
        if lit(r) == want:
            return r
    return r


def casement(f, u0, u1, z0, z1, cols, rows, alpha, frame=E.FRAME):
    """A steel casement in facet f at its d = 0: the outer frame, `cols` = [(width share,
    panes)], `rows` panes high, thin glazing bars in front of the glass."""
    c = jitter(frame, 0.015)
    f.box("Enamel", u0, u0 + 0.055, z0, z1, 0.0, 0.055, c, 0.45)
    f.box("Enamel", u1 - 0.055, u1, z0, z1, 0.0, 0.055, c, 0.45)
    f.box("Enamel", u0 + 0.055, u1 - 0.055, z0, z0 + 0.07, 0.0, 0.055, c, 0.45, "oTB")
    f.box("Enamel", u0 + 0.055, u1 - 0.055, z1 - 0.055, z1, 0.0, 0.055, c, 0.45, "oTB")
    total = sum(w for w, _ in cols)
    u = u0 + 0.055
    span = (u1 - 0.055) - u
    for k, (w, panes) in enumerate(cols):
        a, b = u, u + span * w / total
        u = b
        f.quad("Glass", a, b, z0 + 0.07, z1 - 0.055, 0.004, jitter(E.GLASS, 0.05), alpha)
        if k:
            f.box("Enamel", a - 0.028, a + 0.028, z0 + 0.07, z1 - 0.055, 0.0, 0.048, c, 0.45, "oler")
        for p in range(1, panes):
            x = a + (b - a) * p / panes
            f.box("Enamel", x - 0.011, x + 0.011, z0 + 0.07, z1 - 0.055, 0.0, 0.026, c, 0.45, "oler")
        for r in range(1, rows):
            z = z0 + 0.07 + (z1 - z0 - 0.125) * r / rows
            f.box("Enamel", a + 0.01, b - 0.01, z - 0.010, z + 0.010, 0.0, 0.022, c, 0.45, "oTB")


REVEAL = 0.14


def window(path, h, cols=((1.0, 1), (1.7, 2), (1.0, 1)), rows=5, alpha=None, sill=True):
    """A window in a straight piece of wall: reveal, casement at the back of it, sill."""
    s0, s1, z0, z1 = h
    reveal(path, h, REVEAL)
    i = path.seg((s0 + s1) / 2)
    f = Facet(path.P(s0, 0, -REVEAL, i), path.P(s1, 0, -REVEAL, i))
    casement(f, 0.0, f.L, z0, z1, cols, rows, room() if alpha is None else alpha)
    if sill:
        box_s(path, s0 - 0.05, s1 + 0.05, z0 - 0.055, z0 + 0.006, -REVEAL + 0.05, 0.045, "Stucco", E.TRIM, 0.15)


def bay(path, h, parts=((0.62, 1), (1.0, 2), (1.0, 2), (1.0, 2), (0.62, 1)), rows=5):
    """A curved window: flat lights in facets round the corner."""
    s0, s1, z0, z1 = h
    reveal(path, h, 0.17)
    total = sum(w for w, _ in parts)
    s = s0
    alpha = room()
    for w, panes in parts:
        t = s + (s1 - s0) * w / total
        f = Facet(path.P(s, 0, -0.14), path.P(t, 0, -0.14))
        casement(f, -0.004, f.L + 0.004, z0, z1, ((1.0, panes),), rows, alpha)
        s = t
    box_s(path, s0 - 0.04, s1 + 0.04, z0 - 0.07, z0 + 0.006, -0.12, 0.05, "Stucco", E.TRIM, 0.15)


def porthole(path, s, z, r=E.PORTHOLE_R):
    """A blind porthole: a blue-grey disc in a fine raised ring."""
    n = 28
    c = path.P(s, z, 0.022)
    pts = [path.P(s + r * math.cos(2 * math.pi * k / n), z + r * math.sin(2 * math.pi * k / n), 0.022) for k in range(n)]
    for k in range(n):
        G.tri("Stucco", [c, pts[k], pts[(k + 1) % n]], path.N(s), E.BLUE_GREY, 0.1)
    tube("Stucco", pts, 0.024, E.TRIM, 0.1, 6, closed=True)


def clip_spans(s0, s1, cuts):
    """[s0, s1] with the intervals `cuts` taken out."""
    out, cur = [], s0
    for a, b in sorted(cuts):
        if b <= s0 or a >= s1:
            continue
        if a > cur + 0.02:
            out.append((cur, a))
        cur = max(cur, b)
    if s1 > cur + 0.02:
        out.append((cur, s1))
    return out


def speed_lines(path, s0, s1, mid, holes):
    """Three raised blue-grey lines centred on `mid`, broken at the windows."""
    for z in (mid - 0.2, mid, mid + 0.2):
        cuts = [(h[0] - 0.06, h[1] + 0.06) for h in holes if h[2] - 0.08 < z < h[3] + 0.04]
        for a, b in clip_spans(s0, s1, cuts):
            box_s(path, a, b, z - 0.042, z + 0.042, 0.0, 0.032, "Stucco", E.BLUE_GREY, 0.08)


# --- The upper floors ------------------------------------------------------------------------------
BAY_SW = (23.20, 27.55)
BAY_SE = (S_SE + 0.30, S_SE + 4.55)


def upper():
    z0, zp = E.CANOPY[1] - 0.05, E.PARAPET
    two = ((1.0, 2), (1.0, 2))
    narrow = ((1.0, 1),)
    flats, bays = [], []        # (hole, kwargs)
    # Collins
    for a, b in E.BAYS:
        for f in (E.F2, E.F3):
            flats.append(((a, b, f[0], f[1]), {}))
    for a, b in E.NARROW:
        for f in (E.NARROW_F2, E.NARROW_F3):
            flats.append(((a, b, f[0], f[1]), dict(cols=narrow, rows=4)))
    # the corners
    for f in (E.F2, E.F3):
        bays.append((BAY_SW[0], BAY_SW[1], f[0], f[1]))
        bays.append((BAY_SE[0], BAY_SE[1], f[0], f[1]))
    # 10th Street
    for a, b in E.S_BAYS:
        for f in (E.F2, E.F3):
            flats.append(((s_south(a), s_south(b), f[0], f[1]), {}))
    # the courtyard (by eye)
    for f in (E.F2, E.F3):
        for x0, x1 in ((13.8, 14.9), (17.2, 18.8), (20.6, 22.2)):
            flats.append(((s_court_n(x1), s_court_n(x0), f[0], f[1]), dict(cols=two)))
        for y0, y1 in ((17.5, 18.5), (19.9, 20.9)):
            flats.append(((s_court_back(y0), s_court_back(y1), f[0], f[1]), dict(cols=two, rows=4)))
        flats.append(((S_EAST_W + 1.1, S_EAST_W + 2.7, f[0], f[1]), dict(cols=two)))
        for y0, y1 in E.WING_WINDOWS:
            flats.append(((s_east_wing(y0), s_east_wing(y1), f[0], f[1]), {}))
        for y0, y1 in E.WING_NARROW:
            flats.append(((s_east_wing(y0), s_east_wing(y1), f[0], f[1]), dict(cols=narrow, rows=5)))
    # the north corner's window round the side, under the wrapped brow
    for f in (E.F2, E.F3):
        flats.append(((s_north(1.3), s_north(0.35), f[0], f[1]), dict(cols=two)))
    # the back on Ocean Court and the narrow north side (not seen from any street: estimates)
    for f in (E.F2, E.F3):
        for k in range(5):
            x = 1.4 + k * 3.0
            flats.append(((S_REAR + (E.EAST_X - x - 1.3), S_REAR + (E.EAST_X - x), f[0], f[1]), dict(cols=two, sill=False)))
        for k in range(11):
            y = 2.6 + k * 3.5
            flats.append(((s_north(y + 1.2), s_north(y), f[0], f[1]), dict(cols=two, sill=False)))

    holes = [h for h, _ in flats] + bays
    wall(UP, 0.0, UP.length, z0, zp, holes)
    for h, kw in flats:
        window(UP, h, **kw)
    for h in bays:
        bay(UP, h)

    # --- eyebrows -------------------------------------------------------------------------
    for b in (E.BROW2, E.BROW3):
        ledge(UP, 0.0, 2.55, b[0], b[1], 0.45, round_l=False)
        ledge(UP, E.BROW_LONG[0], E.BROW_LONG[1], b[0], b[1], 0.45)
        ledge(UP, s_south(E.S_BROW[0]), s_south(E.S_BROW[1]), b[0], b[1], 0.45)
        # the corners' rounder, deeper hats
        ledge(UP, BAY_SW[0] - 0.45, BAY_SW[1] + 0.45, b[0], b[1], 0.66)
        ledge(UP, BAY_SE[0] - 0.35, BAY_SE[1] + 0.35, b[0], b[1], 0.66)
        # the north corner's short brow carries round onto the side
        ledge(UP, s_north(1.5), UP.length, b[0], b[1], 0.45, round_r=False)
        box("Stucco", (-0.45, -0.45, b[0]), (0.0, 0.0, b[1]), E.TRIM, 0.1, "xyzZ")
        for y0, y1 in ((27.9, 30.25), (31.35, 33.75), (38.7, 41.1)):
            ledge(UP, s_east_wing(y0), s_east_wing(y1), b[0], b[1], 0.42)

    # --- speed lines -------------------------------------------------------------------------
    for mid in E.STRIPES:
        speed_lines(UP, 0.0, S_SE + UP.segs[3][2], mid, holes)
        speed_lines(UP, s_east_wing(27.0), s_east_wing(34.6), mid, holes)
    # below the south-west corner's second floor: three ribs
    for z in (4.62, 4.84, 5.06):
        box_s(UP, BAY_SW[0] - 0.5, BAY_SW[1] + 0.5, z - 0.05, z + 0.05, 0.0, 0.045, "Stucco", E.BLUE_GREY, 0.08)
    # the grey aprons: behind the corner sign, and under both of the other corner's windows
    box_s(UP, BAY_SW[0] - 0.12, BAY_SW[1] + 0.12, E.BROW2[1], E.F3[0] - 0.07, 0.0, 0.05, "Stucco", (158, 168, 184), 0.1)
    for za, zb in ((4.5, E.F2[0] - 0.07), (E.BROW2[1], E.F3[0] - 0.07)):
        box_s(UP, BAY_SE[0] - 0.1, BAY_SE[1] + 0.1, za, zb, 0.0, 0.07, "Stucco", (158, 168, 184), 0.1)
    # the grey aprons down the east wing's two narrow windows
    for y0, y1 in E.WING_NARROW:
        for za, zb in ((4.45, E.F2[0] - 0.06), (E.F2[1], E.F3[0] - 0.06), (E.F3[1], 11.1)):
            box_s(UP, s_east_wing(y0), s_east_wing(y1), za, zb, 0.0, 0.035, "Stucco", E.BLUE_GREY, 0.08)

    # --- portholes ---------------------------------------------------------------------------
    for x in E.PORTHOLES:
        porthole(UP, x, E.PORTHOLE_Z)
    for y in E.S_PORTHOLES:
        porthole(UP, s_south(y), E.PORTHOLE_Z)
    for y in E.WING_PORTHOLES:
        porthole(UP, s_east_wing(y), E.PORTHOLE_Z)

    # --- the parapet ---------------------------------------------------------------------------
    west_end = S_SE + UP.segs[3][2]
    for z in (12.30, 12.64):
        for a, b in ((0.0, S_SW), (S_SOUTH, S_SE)):
                box_s(UP, a, b, z - 0.045, z + 0.045, 0.0, 0.035, "Stucco", E.BLUE_GREY, 0.08)
    for a, b in ((S_SW - 0.05, S_SOUTH + 0.05), (S_SE - 0.05, west_end)):
        for z in (11.38, 11.69, 12.0, 12.31):
            box_s(UP, a, b, z - 0.085, z + 0.05, 0.0, 0.085, "Stucco", E.TRIM, 0.1)
            box_s(UP, a, b, z + 0.05, z + 0.085, 0.0, 0.05, "Stucco", E.BLUE_GREY, 0.1, "oT")
        box_s(UP, a, b, 12.60, 12.69, 0.0, 0.05, "Stucco", E.BLUE_GREY, 0.08)
    # coping and the parapet's back
    for i, a, b in UP.spans(0.0, UP.length):
        na, nb = -UP.N(a, i), -UP.N(b, i)
        G.quad("Stucco", [UP.P(a, E.ROOF, -0.3, i), UP.P(b, E.ROOF, -0.3, i), UP.P(b, zp, -0.3, i), UP.P(a, zp, -0.3, i)],
               na + nb, E.WHITE, 0.25, normals=[na, nb, nb, na])
    box_s(UP, 0.0, UP.length, zp, zp + 0.09, -0.34, 0.07, "Stucco", E.TRIM, 0.2, "oiTB")


def roof():
    ring = [tuple(UP.P(a, 0, -0.02, i)[:2]) for i, a, b in UP.spans(0.0, UP.length, flat=60.0, curve=0.3)]
    polygon("Stucco", ring, E.ROOF, True, E.ROOF_C, 0.45)

    def unit(x, y, lx, ly, h):
        box("Enamel", (x, y, E.ROOF + 0.15), (x + lx, y + ly, E.ROOF + 0.15 + h), jitter((176, 180, 182), 0.05), 0.55, "xXyYZ")
        for dx in (0.1, lx - 0.2):
            box("Enamel", (x + dx, y + 0.1, E.ROOF), (x + dx + 0.1, y + ly - 0.1, E.ROOF + 0.15), (90, 92, 96), 0.6, "xXyY")
        cyl("Enamel", x + lx / 2, y + ly / 2, min(lx, ly) * 0.33, E.ROOF + 0.15 + h, E.ROOF + 0.2 + h, (60, 62, 66), 0.6, sides=12, caps="Z")

    for x in (3.0, 6.0, 9.2, 13.4, 17.0):
        unit(x, 5.5 + RNG.uniform(-0.6, 0.6), 1.3, 1.0, 0.8)
        unit(x + 0.5, 9.6 + RNG.uniform(-0.6, 0.6), 1.1, 1.1, 0.7)
    for y in (24.0, 27.5, 31.0, 34.5):
        unit(4.5, y, 1.4, 1.0, 0.75)
        unit(9.5, y + 0.8, 1.1, 1.1, 0.7)
    box("Stucco", (6.0, 17.0, E.ROOF), (10.5, 21.0, E.ROOF + 2.3), (222, 222, 218), 0.3, "xXyYZ")
    box("Stucco", (5.9, 16.9, E.ROOF + 2.3), (10.6, 21.1, E.ROOF + 2.42), E.ROOF_C, 0.4, "xXyYZ")
    tube("Enamel", [(8.0, 12.0, E.ROOF + 0.12), (8.0, 24.0, E.ROOF + 0.12)], 0.09, (120, 122, 126), 0.5, 8)


def corner_cap():
    """Above the south-west corner: stepped drums up to the spire's foot."""
    c = (E.W - E.SW_R, E.SW_R)
    ring = [(c[0] + 4.08 * math.sin(math.radians(a)), c[1] - 4.08 * math.cos(math.radians(a))) for a in range(0, 91, 5)]
    ring += [(c[0] + 2.2, c[1] + 0.9), (c[0] + 0.1, c[1] + 0.2), (c[0] - 0.9, c[1] - 2.2)]
    prism("Stucco", ring, E.ROOF, 12.98, E.WHITE, 0.08)
    for z in (12.86,):
        tube("Stucco", [(c[0] + 4.1 * math.sin(math.radians(a)), c[1] - 4.1 * math.cos(math.radians(a)), z) for a in range(0, 91, 4)],
             0.035, E.BLUE_GREY, 0.1, 6)
    cyl("Stucco", 24.0, 2.7, 1.75, 12.98, 13.40, E.WHITE, 0.08, sides=48)
    cyl("Stucco", 24.0, 2.7, 1.83, 13.40, 13.48, E.TRIM, 0.08, sides=48)
    cyl("Stucco", E.SPIRE_AT[0], E.SPIRE_AT[1], 1.12, 13.48, 14.08, E.WHITE, 0.08, sides=40)
    cyl("Stucco", E.SPIRE_AT[0], E.SPIRE_AT[1], 0.9, 14.08, 14.22, E.BLUE_GREY, 0.08, sides=40)


# --- Letters ------------------------------------------------------------------------------------
def channel(strokes, place, sx, sz, sw, depth, body, neon, tube_r=0.016, edge=None):
    """One channel letter: strokes (letter units) scaled by sx, sz; place(u, v, d) -> 3D."""
    for line, closed in strokes:
        outer, holes = stroke_outline(line, sw, closed)
        rings = [[(u * sx, v * sz) for u, v in r] for r in [outer] + list(holes)]
        flat = [p for r in rings for p in r]
        front = place(0, 0, 1.0) - place(0, 0, 0.0)
        for tri in tessellate_polygon([[Vector((u, v, 0)) for u, v in r] for r in rings]):
            G.tri("Enamel", [place(flat[i][0], flat[i][1], depth) for i in tri], front, body, 0.42)
        if edge:    # the raised rim of the channel letter
            for r in rings:
                tube("Enamel", [place(u, v, depth + 0.004) for u, v in r], 0.008, edge, 0.45, 5, closed=True)
        for k, r in enumerate(rings):
            area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(r, r[1:] + r[:1]))
            turn = 1.0 if (area > 0) == (k == 0) else -1.0
            for a, b in zip(r, r[1:] + r[:1]):
                nu, nv = (b[1] - a[1]) * turn, (a[0] - b[0]) * turn
                if math.hypot(nu, nv) < 1e-7:
                    continue
                want = place(a[0] + nu, a[1] + nv, 0) - place(a[0], a[1], 0)
                G.quad("Enamel", [place(a[0], a[1], 0), place(b[0], b[1], 0), place(b[0], b[1], depth), place(a[0], a[1], depth)],
                       want, body, 0.5)
        if neon:    # one tube along the middle of each stroke
            run = list(line) + ([line[0]] if closed else [])
            pts = []
            for a, b in zip(run[:-1], run[1:]):
                n = max(1, int(math.hypot((b[0] - a[0]) * sx, (b[1] - a[1]) * sz) / 0.07))
                pts += [place((a[0] + (b[0] - a[0]) * t / n) * sx, (a[1] + (b[1] - a[1]) * t / n) * sz, depth + tube_r * 1.6) for t in range(n)]
            if not closed:
                pts.append(place(run[-1][0] * sx, run[-1][1] * sz, depth + tube_r * 1.6))
            tube("Neon", pts, tube_r, neon, 1.0, 6, closed=closed)


def deco(ch):
    """The hotel's own sign letters, as centre lines in a box 1 tall: (width, strokes, knobs).
    E and H carry a round boss on the middle bar; S is drawn with a straight slant."""
    h, b, t = 0.11, 0.11, 0.89
    if ch == "E":
        w = 0.66
        return w, [([(w - 0.05, t), (h, t), (h, b), (w - 0.05, b)], False), ([(h, 0.51), (0.40, 0.51)], False)], [(0.46, 0.51, 0.15)]
    if ch == "S":
        w = 0.64
        line = [(w - 0.09, 0.78), (0.44, t), (0.25, t - 0.01), (h, 0.77), (0.17, 0.66), (w - 0.17, 0.34), (w - h, 0.23), (w - 0.25, b + 0.01), (0.20, b), (0.09, 0.22)]
        return w, [(line, False)], []
    if ch == "H":
        w = 0.72
        return w, [([(h, b), (h, t)], False), ([(w - h, b), (w - h, t)], False), ([(h, 0.51), (w - h, 0.51)], False)], [(w / 2, 0.51, 0.16)]
    if ch == "X":
        w = 0.72
        return w, [([(h, t), (w - h, b)], False)], []
    if ch == "O":
        glyphs, total = lay_out("O", 0.22, wide=0.86)
        return total, glyphs[0][1], []
    if ch == "U":
        glyphs, total = lay_out("U", 0.22, wide=0.74)
        return total, glyphs[0][1], []
    return 0.34, [], []


def thin_x(place, sx, sz, depth, colour):
    """The X's second arm: a pair of thin bars."""
    w = 0.72
    for off in (-0.055, 0.055):
        channel([([(w - 0.11 + off, 0.89), (0.11 + off, 0.11)], False)], place, sx, sz, 0.055, depth, colour, None)
    a, b = (w - 0.11, 0.89), (0.11, 0.11)
    tube("Neon", [place((a[0] + (b[0] - a[0]) * t / 8) * sx, (a[1] + (b[1] - a[1]) * t / 8) * sz, depth + 0.03) for t in range(9)],
         0.014, E.NEON_SIGN, 1.0, 6)


def word(text, place_at, length, height, depth, gap=0.14):
    """The sign's letters side by side, `length` metres long: place_at(u, v, d) -> 3D."""
    parts = [deco(c) for c in text]
    total = sum(w for w, _, _ in parts) + gap * (len(parts) - 1)
    sx, x = length / total, 0.0
    for ch, (w, strokes, knobs) in zip(text, parts):
        place = (lambda o: (lambda u, v, d: place_at(o + u, v, d)))(x * sx)
        channel(strokes, place, sx, height, 0.21 if ch not in "OU" else 0.22, depth, E.LETTER, E.NEON_SIGN, edge=E.LETTER_EDGE)
        for kx, kz, r in knobs:
            ring = [(kx * sx + r * height * math.cos(a), kz * height + r * height * math.sin(a)) for a in [2 * math.pi * k / 18 for k in range(18)]]
            for p, q in zip(ring, ring[1:] + ring[:1]):
                G.tri("Enamel", [place(kx * sx, kz * height, depth + 0.012), place(p[0], p[1], depth + 0.012), place(q[0], q[1], depth + 0.012)],
                      place(0, 0, 1.0) - place(0, 0, 0.0), E.LETTER, 0.42)
            tube("Enamel", [place(u, v, depth + 0.012) for u, v in ring], 0.009, E.LETTER_EDGE, 0.45, 5, closed=True)
        if ch == "X":
            thin_x(place, sx, height, depth - 0.02, E.LETTER)
        x += w + gap


def signs():
    x0, x1, z0, z1 = E.SIGN
    # on the Collins front, standing on the lowest ledge
    word("ESSEX HOUSE", lambda u, v, d: np.array([x0 + u, -0.27 - d, z0 + v]), x1 - x0, z1 - z0, 0.09)
    box("Enamel", (x0 - 0.15, -0.34, E.CANOPY[1] + 0.02), (x1 + 0.15, -0.27, z0 + 0.015), E.LETTER_EDGE, 0.5)
    for x in np.linspace(x0, x1, 9):
        box("Enamel", (x - 0.02, -0.30, E.CANOPY[1] - 0.01), (x + 0.02, -0.26, E.CANOPY[1] + 0.05), IRONC, 0.5)
    # round the corner, on the second floor's hat
    length, s0 = 5.45, 22.2
    cz0, czh = E.BROW2[1] + 0.09, 0.58
    word("ESSEX HOUSE", lambda u, v, d: UP.P(s0 + u, cz0 + v, 0.46 + d), length, czh, 0.09)
    box_s(UP, s0 - 0.15, s0 + length + 0.15, E.BROW2[1] + 0.03, cz0 + 0.015, 0.45, 0.52, "Enamel", E.LETTER_EDGE, 0.5, "oiTBle")


def spire():
    """The two-faced pylon: a square shaft with a stepped wing on each face's outer side,
    E S S E X down each face in raised boxes with aqua neon."""
    cx, cy = E.SPIRE_AT
    zb, zt = E.SPIRE
    h = 0.52
    x0, x1, y0, y1 = cx - h, cx + h, cy - h, cy + h
    white = (232, 232, 226)
    box("Stucco", (x0, y0, zb), (x1, y1, zt), white, 0.08, "xXyYZ")
    # the wings, stepped at the top
    for a, b, top in ((0.34, 0.0, 17.0), (0.20, 0.34, 16.5)):
        box("Stucco", (x0 - b - a, y0 + 0.16, zb), (x0 - b, y0 + 0.40, top), white, 0.08)
        box("Stucco", (x1 - 0.40, y1 + b, zb), (x1 - 0.16, y1 + b + a, top), white, 0.08)
    # the cap
    box("Stucco", (x0 - 0.04, y0 - 0.04, zt), (x1 + 0.04, y1 + 0.04, zt + 0.12), E.TRIM, 0.08)
    box("Stucco", (x0 + 0.2, y0 + 0.2, zt + 0.12), (x1 - 0.2, y1 - 0.2, zt + 0.27), E.TRIM, 0.08)
    # the rod on the corner between the faces
    tube("Enamel", [(x1 + 0.05, y0 - 0.05, zb + 0.2), (x1 + 0.05, y0 - 0.05, zt - 0.3)], 0.024, (200, 200, 196), 0.4, 8)
    pitch, top, cap, width, sw = 1.00, zt - 0.25, 0.86, 0.66, 0.20
    for k, ch in enumerate("ESSEX"):
        glyphs, total = lay_out(ch, sw, wide=0.78)
        strokes = glyphs[0][1]
        sx = width / total
        z = top - cap - k * pitch
        # the box behind each letter, then the letter, on the Collins face (-y) and 10th Street's (+x)
        box("Stucco", (cx - 0.44, y0 - 0.055, z - 0.045), (cx + 0.44, y0, z + cap + 0.045), (214, 218, 214), 0.12)
        box("Stucco", (x1, cy - 0.44, z - 0.045), (x1 + 0.055, cy + 0.44, z + cap + 0.045), (214, 218, 214), 0.12)
        channel(strokes, lambda u, v, d: np.array([cx - width / 2 + u, y0 - 0.055 - d, z + v]), sx, cap, sw, 0.05, (188, 198, 196), E.NEON_SPIRE, 0.03)
        channel(strokes, lambda u, v, d: np.array([x1 + 0.055 + d, cy - width / 2 + u, z + v]), sx, cap, sw, 0.05, (188, 198, 196), E.NEON_SPIRE, 0.03)
        # the dark brackets sticking out behind
        for bz in (z + 0.18, z + 0.66):
            box("Enamel", (x0 - 0.11, y0 + 0.02, bz), (x0, y0 + 0.09, bz + 0.09), IRONC, 0.5)
            box("Enamel", (x1 - 0.09, y1, bz), (x1 - 0.02, y1 + 0.11, bz + 0.09), IRONC, 0.5)


# --- Planting ------------------------------------------------------------------------------------
LEAVES = [(62, 98, 40), (78, 116, 46), (52, 84, 36), (94, 128, 52), (70, 106, 38)]


def leaf(c, n, up, lx, ly, colour):
    """One leaf card, both its faces."""
    u = np.cross(n, up)
    if np.linalg.norm(u) < 1e-4:
        u = np.cross(n, [1.0, 0, 0])
    u /= np.linalg.norm(u)
    v = np.cross(n, u)
    pts = [c - u * lx / 2, c - v * ly / 2, c + u * lx / 2, c + v * ly / 2]
    G.quad("Leaf", pts, n, colour, 0.1)
    G.quad("Leaf", [p - n * 0.001 for p in pts], -n, colour, 0.1)


def rand_dir():
    v = np.array([RNG.gauss(0, 1), RNG.gauss(0, 1), RNG.gauss(0, 1)])
    return v / np.linalg.norm(v)


def hedge(x0, x1, y0, y1, z0, z1, density=150, size=0.11):
    """A clipped hedge: a dark core and leaves over its faces."""
    box("Leaf", (x0 + 0.07, y0 + 0.07, z0), (x1 - 0.07, y1 - 0.07, z1 - 0.07), (28, 48, 20), 0.1, "xXyYZ")
    faces = [((0, -1, 0), lambda a, b: (x0 + (x1 - x0) * a, y0, z0 + (z1 - z0) * b), (x1 - x0) * (z1 - z0)),
             ((0, 1, 0), lambda a, b: (x0 + (x1 - x0) * a, y1, z0 + (z1 - z0) * b), (x1 - x0) * (z1 - z0)),
             ((-1, 0, 0), lambda a, b: (x0, y0 + (y1 - y0) * a, z0 + (z1 - z0) * b), (y1 - y0) * (z1 - z0)),
             ((1, 0, 0), lambda a, b: (x1, y0 + (y1 - y0) * a, z0 + (z1 - z0) * b), (y1 - y0) * (z1 - z0)),
             ((0, 0, 1), lambda a, b: (x0 + (x1 - x0) * a, y0 + (y1 - y0) * b, z1), (x1 - x0) * (y1 - y0))]
    for n, f, area in faces:
        n = np.array(n, float)
        for _ in range(int(area * density)):
            p = np.array(f(RNG.random(), RNG.random())) + n * RNG.uniform(-0.06, 0.035)
            d = n + rand_dir() * 0.9
            leaf(p, d / np.linalg.norm(d), rand_dir(), size * RNG.uniform(0.8, 1.3), size * 0.62, RNG.choice(LEAVES))


def clump(c, rx, ry, rz, count, size=0.14):
    """A loose ball of leaves."""
    c = np.array(c, float)
    for _ in range(count):
        v = rand_dir() * RNG.uniform(0.45, 1.0) ** 0.5
        leaf(c + v * np.array([rx, ry, rz]), rand_dir(), rand_dir(), size * RNG.uniform(0.8, 1.3), size * 0.55, RNG.choice(LEAVES))


def grass(x0, x1, y0, y1, z, count, height=0.75):
    """Long-leaf grasses (liriope): arching blades from tufts."""
    for _ in range(count):
        base = np.array([RNG.uniform(x0, x1), RNG.uniform(y0, y1), z])
        a = RNG.uniform(0, 2 * math.pi)
        out = np.array([math.cos(a), math.sin(a), 0.0])
        h = height * RNG.uniform(0.6, 1.15)
        reach = h * RNG.uniform(0.25, 0.75)
        side = np.cross(out, Z) * 0.011
        colour = RNG.choice([(84, 112, 52), (108, 134, 62), (70, 98, 46), (128, 146, 78)])
        pts = [base + out * reach * t + Z * h * (1.9 * t - 1.05 * t * t) for t in (0.0, 0.33, 0.66, 1.0)]
        for k in range(3):
            w0, w1 = 1.0 - k / 3.2, 1.0 - (k + 1) / 3.2
            q = [pts[k] - side * w0, pts[k] + side * w0, pts[k + 1] + side * w1, pts[k + 1] - side * w1]
            n = np.cross(side, pts[k + 1] - pts[k])
            n /= np.linalg.norm(n)
            if n[2] < 0:
                n = -n
            G.quad("Leaf", q, n, colour, 0.1)
            G.quad("Leaf", [p - n * 0.001 for p in q], -n, colour, 0.1)


# --- The ground floor and the porch ------------------------------------------------------------------
# The ground floor's walls: Collins as far as the porch, a rounded return into it, the
# wall with the lobby window, the corner doors on the slant, then along 10th Street.
GR = Path()
GR.line((0, 0), (18.0, 0))
GR.arc((18.0, 0.4), 0.4, 0, 90)
GR.line((18.4, 0.4), (18.4, 0.9))
GR.line((18.4, 0.9), (21.0, 0.9))
GR.line((21.0, 0.9), (24.2, 4.1))
GR.line((24.2, 4.1), (24.2, E.WEST_D))
G_DOORWALL, G_SLANT, G_PORCH = GR.segs[3][1], GR.segs[4][1], GR.segs[5][1]


def octagon_ring(cx, cz, w, h, c):
    return [(cx - w / 2 + c, cz - h / 2), (cx + w / 2 - c, cz - h / 2), (cx + w / 2, cz - h / 2 + c), (cx + w / 2, cz + h / 2 - c),
            (cx + w / 2 - c, cz + h / 2), (cx - w / 2 + c, cz + h / 2), (cx - w / 2, cz + h / 2 - c), (cx - w / 2, cz - h / 2 + c)]


def octagons():
    w, h, cz = E.OCTAGON
    c = 0.43
    for cx in E.OCTAGONS:
        x0, x1, z0, z1 = cx - w / 2, cx + w / 2, cz - h / 2, cz + h / 2
        # the wall's corners round the opening
        for p, a, b in (((x0, z0), (x0 + c, z0), (x0, z0 + c)), ((x1, z0), (x1, z0 + c), (x1 - c, z0)),
                        ((x1, z1), (x1 - c, z1), (x1, z1 - c)), ((x0, z1), (x0, z1 - c), (x0 + c, z1))):
            G.tri("Stucco", [(q[0], 0.0, q[1]) for q in (p, a, b)], (0, -1, 0), E.WHITE, 0.08)
        ring = octagon_ring(cx, cz, w, h, c)
        outer = octagon_ring(cx, cz, w + 0.22, h + 0.22, c + 0.064)
        inner = octagon_ring(cx, cz, w - 0.10, h - 0.10, c - 0.029)
        n = len(ring)
        for i in range(n):
            j = (i + 1) % n
            mid = np.array([(ring[i][0] + ring[j][0]) / 2 - cx, 0, (ring[i][1] + ring[j][1]) / 2 - cz])
            # the raised surround: its face, outer and inner edges
            G.quad("Stucco", [(outer[i][0], -0.06, outer[i][1]), (outer[j][0], -0.06, outer[j][1]), (ring[j][0], -0.075, ring[j][1]), (ring[i][0], -0.075, ring[i][1])], (0, -1, 0), E.TRIM, 0.1)
            G.quad("Stucco", [(outer[i][0], 0.0, outer[i][1]), (outer[j][0], 0.0, outer[j][1]), (outer[j][0], -0.06, outer[j][1]), (outer[i][0], -0.06, outer[i][1])], mid, E.TRIM, 0.1)
            G.quad("Stucco", [(ring[i][0], -0.075, ring[i][1]), (ring[j][0], -0.075, ring[j][1]), (ring[j][0], 0.13, ring[j][1]), (ring[i][0], 0.13, ring[i][1])], -mid, (214, 214, 210), 0.15)
            # the steel frame
            G.quad("Enamel", [(ring[i][0], 0.09, ring[i][1]), (ring[j][0], 0.09, ring[j][1]), (inner[j][0], 0.09, inner[j][1]), (inner[i][0], 0.09, inner[i][1])], (0, -1, 0), (96, 98, 100), 0.35)
        al = room(True, 0.80, 0.99)
        for i in range(1, n - 1):
            G.tri("Glass", [(q[0], 0.12, q[1]) for q in (inner[0], inner[i], inner[i + 1])], (0, -1, 0), (30, 38, 44), al)
        box("Enamel", (cx - 0.018, 0.085, z0 + 0.04), (cx + 0.018, 0.12, z1 - 0.04), (96, 98, 100), 0.35, "xXy")
    # the wall under and over them
    holes = [(cx - w / 2, cx + w / 2, cz - h / 2, cz + h / 2) for cx in E.OCTAGONS]
    return holes


def tiled_surround(f, uc, width, z0, z1):
    """The stepped grey tile surround of the porch's doors."""
    size, gap = 0.19, 0.018
    for ring, (du, dz, depth) in enumerate(((0.10, 0.10, 0.045), (0.34, 0.34, 0.03), (0.58, 0.02, 0.018))):
        for side in (-1, 1):
            u = uc + side * (width / 2 + du)
            z = z0
            while z + size <= z1 + (0.34 if ring == 1 else 0.10) + 1e-6:
                f.box("Stucco", u - size / 2, u + size / 2, z + gap, z + size, 0.0, depth, jitter(E.TILE_GREY, 0.08), 0.1)
                z += size + gap
        if ring < 2:
            u = uc - width / 2 - du + size / 2 + gap
            while u + size <= uc + width / 2 + du - size / 2 + 1e-6:
                f.box("Stucco", u, u + size, z1 + dz - size / 2, z1 + dz + size / 2, 0.0, depth, jitter(E.TILE_GREY, 0.08), 0.1)
                u += size + gap


def doors(f, uc, width, z0, z1):
    """Double glazed doors in a dark steel frame, pulls, a transom; the surround and monogram."""
    u0, u1 = uc - width / 2, uc + width / 2
    frame = (40, 42, 44)
    for a, b in ((u0, u0 + 0.07), (u1 - 0.07, u1), (uc - 0.05, uc + 0.05)):
        f.box("Enamel", a, b, z0, z1, 0.0, 0.07, frame, 0.35)
    for a, b in ((z0, z0 + 0.16), (z0 + 2.1, z0 + 2.2), (z1 - 0.07, z1)):
        f.box("Enamel", u0, u1, a, b, 0.0, 0.06, frame, 0.35, "oTB")
    f.quad("Glass", u0, u1, z0, z1, 0.015, (40, 48, 52), room(True, 0.80, 0.99))
    for side in (-1, 1):
        u = uc + side * 0.14
        tube("Enamel", [f.at(u, z0 + 0.85, 0.07), f.at(u, z0 + 0.85, 0.13), f.at(u, z0 + 1.45, 0.13), f.at(u, z0 + 1.45, 0.07)], 0.014, (196, 178, 120), 0.3, 8)
        for zz in (z0 + 0.62, z0 + 1.68):
            f.box("Enamel", uc + side * width / 4 - 0.28, uc + side * width / 4 + 0.28, zz - 0.012, zz + 0.012, 0.015, 0.035, frame, 0.35, "oTB")
    tiled_surround(f, uc, width, z0, z1)
    # the hotel's monogram on its grey plaque
    f.box("Stucco", uc - 0.34, uc + 0.34, z1 + 0.05, z1 + 0.68, 0.0, 0.07, (104, 110, 116), 0.1)
    glyphs, total = lay_out("EH", 0.18, gap=0.12, wide=0.7)
    s = 0.34
    for off, strokes in glyphs:
        channel(strokes, lambda u, v, d, o=off: f.at(uc - total * s / 2 + o * s + u, z1 + 0.19 + v, 0.07 + d), s, s, 0.18, 0.02, (188, 192, 190), None)


def ground_floor():
    top = E.CANOPY[0] + 0.02
    octs = octagons()
    wins = [(a, b, E.GROUND_Z[0], E.GROUND_Z[1]) for a, b in E.GROUND_WINDOWS]
    dw = E.DOOR_WINDOW
    door_s = lambda x: G_DOORWALL + (x - 18.4)  # noqa: E731
    lobby = (door_s(dw[0]), door_s(dw[1]), dw[2], dw[3])
    wall(GR, 0.0, GR.length, 0.0, top, octs + wins + [lobby])
    for h in wins:
        window(GR, h, rows=4)
    window(GR, lobby, cols=((1.0, 1), (1.0, 1), (1.0, 1)), rows=3, alpha=room(True, 0.80, 0.99))
    # the ledges over the ground windows are the canopy; the grey band between the octagons
    cuts = [(cx - E.OCTAGON[0] / 2 - 0.10, cx + E.OCTAGON[0] / 2 + 0.10) for cx in E.OCTAGONS]
    for a, b in clip_spans(8.0, G_DOORWALL - 0.4, cuts):
        box_s(GR, a, b, E.BAND[0], E.BAND[1], 0.0, 0.014, "Stucco", E.BLUE_GREY, 0.12, "o")
    # a plinth
    for a, b in ((0.0, G_DOORWALL + 2.6),):
        box_s(GR, a, b, 0.0, 0.34, 0.0, 0.04, "Stucco", (196, 196, 192), 0.35, "oT")
    # the doors: on the slant at the corner, and along 10th Street
    slant = Facet((21.0, 0.9), (24.2, 4.1))
    doors(slant, slant.L / 2, 1.7, E.PORCH_Z, 3.0)
    south = Facet((24.2, 4.1), (24.2, E.WEST_D))
    doors(south, 9.55 - 4.1, 1.5, E.PORCH_Z, 2.65)
    for y in (13.4, 14.9):     # two windows on the porch wall
        south.box("Enamel", y - 4.1 - 0.55, y - 4.1 + 0.55, 1.1, 2.9, 0.0, 0.03, (58, 60, 62), 0.4)
        south.quad("Glass", y - 4.1 - 0.48, y - 4.1 + 0.48, 1.17, 2.83, 0.035, (40, 48, 52), room(True, 0.80, 0.99))
        south.box("Enamel", y - 4.1 - 0.015, y - 4.1 + 0.015, 1.17, 2.83, 0.03, 0.05, (58, 60, 62), 0.4, "oler")
    # green neon writing on the porch wall (only its look: no words)
    for line, (z, phase) in enumerate(((2.55, 0.0), (2.28, 1.7))):
        pts = []
        for k in range(121):
            t = k / 120
            y = 11.35 + 1.55 * t + 0.022 * math.sin(t * 53 + phase)
            pts.append((24.26, y, z + 0.075 * math.sin(t * 71 + phase) * (0.45 + 0.55 * abs(math.sin(t * 17 + phase)))))
        tube("Neon", pts, 0.012, (70, 255, 130), 1.0, 5)
    # a lamp over the lobby window
    cyl("Enamel", 19.75, 0.6, 0.17, 3.74, 3.85, (210, 208, 196), 0.4, sides=16)


def canopy_depth(s):
    """How far the porch slab stands out at distance s along the upper outline."""
    def smooth(a, b, x):
        t = min(1.0, max(0.0, (x - a) / (b - a)))
        return t * t * (3 - 2 * t)
    d = 0.42 + 0.83 * smooth(18.2, 21.6, s)
    end = S_COURT_N - 0.05
    if s > end - 1.0:
        e = max(0.0, end - s)
        d = min(d, 0.12 + math.sqrt(max(1.0 - (1.0 - e) ** 2, 0.0)) * 1.13)
    return d


def canopy():
    z0, z1 = E.CANOPY
    end = S_COURT_N - 0.05
    ss = sorted({0.0, end} | {a for i, a, b in UP.spans(0.0, end, flat=0.7, curve=0.18)}
                | {end - 1.0 + (1 - math.cos(k * math.pi / 16)) for k in range(9)})
    edge = [UP.P(s, 0, canopy_depth(s))[:2] for s in ss]
    for k, (a, b) in enumerate(zip(ss[:-1], ss[1:])):
        i = UP.seg((a + b) / 2)
        da, db = canopy_depth(a), canopy_depth(b)
        n = UP.N((a + b) / 2, i)
        for lo, hi, c in ((z0, z1 - 0.09, E.TRIM), (z1 - 0.09, z1, E.BLUE_GREY)):
            G.quad("Stucco", [UP.P(a, lo, da, i), UP.P(b, lo, db, i), UP.P(b, hi, db, i), UP.P(a, hi, da, i)], n, c, 0.1, us=[a, b, b, a])
        G.quad("Stucco", [UP.P(a, z1, 0, i), UP.P(b, z1, 0, i), UP.P(b, z1, db, i), UP.P(a, z1, da, i)], Z, E.TRIM, 0.3)
    # the ceiling: from the ground floor's walls out to the edge
    inner = [(0, 0), (18.0, 0)] + [(18.0 + 0.4 * math.sin(math.radians(t)), 0.4 - 0.4 * math.cos(math.radians(t))) for t in (30, 60, 90)]
    inner += [(18.4, 0.9), (21.0, 0.9), (24.2, 4.1), (24.2, E.WEST_D)]
    ring = [tuple(p) for p in edge] + inner[::-1]
    polygon("Stucco", ring, z0, False, (230, 230, 224), 0.08)
    # its north end, carried round the corner
    box("Stucco", (-0.42, -0.42, z0), (0.0, 1.3, z1), E.TRIM, 0.12, "xyYzZ")


def columns():
    for x, y in E.COLUMNS:
        z = E.PORCH_Z
        cyl("Stone", x, y, E.COLUMN_R + 0.045, z, z + 0.09, (170, 172, 176), 0.2)
        cyl("Stucco", x, y, E.COLUMN_R + 0.008, z + 0.09, 1.55, E.BLUE_GREY, 0.1)
        cyl("Stucco", x, y, E.COLUMN_R, 1.55, 3.45, E.WHITE, 0.08)
        for k in range(3):
            cyl("Stucco", x, y, E.COLUMN_R + 0.035, 3.46 + k * 0.11, 3.53 + k * 0.11, E.BLUE_GREY, 0.1)
            cyl("Stucco", x, y, E.COLUMN_R + 0.008, 3.53 + k * 0.11, 3.57 + k * 0.11, E.WHITE, 0.08)
        cyl("Stucco", x, y, E.COLUMN_R + 0.06, 3.79, 3.85, E.TRIM, 0.08)


def arc_pts(c, r, a0, a1, n):
    return [(c[0] + r * math.sin(math.radians(a0 + (a1 - a0) * i / n)), c[1] - r * math.cos(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def porch_floor():
    c = (E.W - E.SW_R, E.SW_R)
    outer = [(18.45, 0.0), (20.4, -0.55)] + arc_pts(c, 5.30, 0, 90, 24) + [(c[0] + 5.30, 13.0), (27.2, 14.6), (26.0, 15.9), (24.2, E.WEST_D)]
    inner = [(24.2, 4.1), (21.0, 0.9), (18.4, 0.9), (18.4, 0.4)]
    ring = outer + inner
    polygon("Stone", ring, E.PORCH_Z, True, (176, 172, 164), 0.1)
    for a, b in zip(outer[:-1], outer[1:]):
        out = np.array([b[1] - a[1], a[0] - b[0], 0.0])
        G.quad("Stone", [(a[0], a[1], 0), (b[0], b[1], 0), (b[0], b[1], E.PORCH_Z), (a[0], a[1], E.PORCH_Z)], out, (186, 184, 176), 0.15)
    # two rounded steps below the floor round the corner entrance, a brass nosing on each
    for k, z in ((1, 0.30), (2, 0.15)):
        r = 5.30 + 0.31 * k
        line = [(20.4 - 0.2 * k, -0.55 - 0.31 * k)] + arc_pts(c, r, 0, 62, 20)
        back = [(20.4, -0.55)] + arc_pts(c, 5.30, 0, 62, 20)
        polygon("Stone", line + back[::-1], z, True, (178, 174, 166), 0.1)
        for a, b in zip(line[:-1], line[1:]):
            out = np.array([b[1] - a[1], a[0] - b[0], 0.0])
            G.quad("Stone", [(a[0], a[1], 0), (b[0], b[1], 0), (b[0], b[1], z), (a[0], a[1], z)], out, (188, 186, 178), 0.15)
        G.quad("Stone", [(line[-1][0], line[-1][1], 0), (back[-1][0], back[-1][1], 0), (back[-1][0], back[-1][1], z), (line[-1][0], line[-1][1], z)], (-0.5, 0.86, 0), (188, 186, 178), 0.15)
    # black hand rails down the steps
    for a in (26.0, 50.0):
        top = (c[0] + 5.2 * math.sin(math.radians(a)), c[1] - 5.2 * math.cos(math.radians(a)))
        bot = (c[0] + 6.1 * math.sin(math.radians(a)), c[1] - 6.1 * math.cos(math.radians(a)))
        tube("Enamel", [(top[0], top[1], 0.45), (top[0], top[1], 1.38), (bot[0], bot[1], 1.0), (bot[0], bot[1], 0.05)], 0.025, E.IRON, 0.35, 8)


def ring_pts(c, u, v, r, n=20, a0=0.0, a1=360.0):
    c, u, v = np.array(c, float), np.array(u, float), np.array(v, float)
    return [c + u * r * math.cos(math.radians(a0 + (a1 - a0) * i / n)) + v * r * math.sin(math.radians(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]


def chair(x, y, yaw, z):
    c, s = math.cos(yaw), math.sin(yaw)
    f = Facet((x - c * 0.21, y - s * 0.21), (x + c * 0.21, y + s * 0.21))
    f.box("Enamel", 0.0, 0.42, z + 0.44, z + 0.475, -0.21, 0.21, E.WOOD, 0.55)
    for u in (0.03, 0.39):
        for d in (-0.19, 0.19):
            tube("Enamel", [f.at(u, z, d), f.at(u, z + 0.45, d)], 0.016, E.IRON, 0.4, 6)
        tube("Enamel", [f.at(u, z + 0.45, -0.19), f.at(u, z + 0.90, -0.23)], 0.016, E.IRON, 0.4, 6)
    f.box("Enamel", 0.02, 0.40, z + 0.70, z + 0.88, -0.245, -0.215, E.WOOD, 0.55)


def table(x, y, z):
    cyl("Enamel", x, y, 0.36, z + 0.72, z + 0.755, (146, 104, 68), 0.45, sides=24)
    cyl("Enamel", x, y, 0.035, z, z + 0.72, E.IRON, 0.4, sides=8, caps="")
    cyl("Enamel", x, y, 0.24, z, z + 0.03, E.IRON, 0.4, sides=16)
    for k in range(3):
        a = RNG.uniform(0, 6.28)
        cyl("Enamel", x + 0.2 * math.cos(a), y + 0.2 * math.sin(a), 0.035, z + 0.755, z + 0.755 + RNG.uniform(0.1, 0.24),
            RNG.choice([(210, 214, 214), (160, 40, 36), (60, 100, 60), (230, 228, 216)]), 0.2, sides=10)


def furniture():
    z = E.PORCH_Z
    # the counter along 10th Street, its black iron of rings and arcs
    for y0, y1 in ((5.25, 10.2), (10.8, 12.3)):
        x = 27.62
        box("Enamel", (x - 0.16, y0, z + 1.02), (x + 0.16, y1, z + 1.08), E.WOOD, 0.45)
        n = max(1, int(round((y1 - y0) / 0.95)))
        for k in range(n + 1):
            y = y0 + (y1 - y0) * k / n
            tube("Enamel", [(x, y, z), (x, y, z + 1.02)], 0.022, E.IRON, 0.4, 8)
        for k in range(n):
            a, b = y0 + (y1 - y0) * k / n, y0 + (y1 - y0) * (k + 1) / n
            m, r = (a + b) / 2, (b - a) / 2 - 0.03
            tube("Enamel", ring_pts((x, m, z + 0.12), (0, 1, 0), (0, 0, 1), r, 20, 0, 180), 0.013, E.IRON, 0.4, 6)
            tube("Enamel", ring_pts((x, m, z + 0.66), (0, 1, 0), (0, 0, 1), 0.17, 20), 0.013, E.IRON, 0.4, 6)
            tube("Enamel", [(x, a, z + 0.86), (x, b, z + 0.86)], 0.015, E.IRON, 0.4, 6)
            tube("Enamel", [(x, a, z + 0.12), (x, b, z + 0.12)], 0.015, E.IRON, 0.4, 6)
        for k in range(int((y1 - y0) / 0.7)):
            y = y0 + 0.4 + k * 0.7
            cyl("Enamel", x, y + RNG.uniform(-0.1, 0.1), 0.035, z + 1.08, z + 1.08 + RNG.uniform(0.1, 0.22),
                RNG.choice([(214, 220, 220), (160, 40, 36), (230, 228, 216)]), 0.2, sides=10)
    # tables and chairs
    for x, y in ((25.6, 3.9), (26.3, 6.2), (25.4, 7.9), (26.4, 11.6), (25.5, 13.6), (26.6, 14.2)):
        table(x, y, z)
        for a in (0.3, 3.5):
            chair(x + 0.55 * math.cos(a), y + 0.55 * math.sin(a), a + math.pi / 2, z)
    for k in range(5):
        y = 5.8 + k * 1.05
        chair(27.05, y, -math.pi / 2, z)
    # ceiling fans
    for x, y in ((26.0, 5.4), (26.0, 9.0), (26.0, 12.9)):
        cyl("Enamel", x, y, 0.025, 3.55, 3.85, (190, 186, 170), 0.4, sides=8, caps="")
        cyl("Enamel", x, y, 0.13, 3.42, 3.56, (190, 186, 170), 0.35, sides=20)
        cyl("Enamel", x, y, 0.09, 3.35, 3.42, (240, 236, 220), 0.3, sides=20)
        for k in range(5):
            a = k * 2 * math.pi / 5 + x + y
            u, v = np.array([math.cos(a), math.sin(a), 0]), np.array([-math.sin(a), math.cos(a), 0])
            c = np.array([x, y, 3.49])
            q = [c + u * 0.16 - v * 0.05, c + u * 0.72 - v * 0.09, c + u * 0.72 + v * 0.07 + Z * 0.02, c + u * 0.16 + v * 0.05 + Z * 0.015]
            G.quad("Enamel", q, -Z, (196, 190, 172), 0.5)
            G.quad("Enamel", [p + Z * 0.008 for p in q], Z, (196, 190, 172), 0.5)
    # the tall terracotta pots by the corner doors, each with a small tree
    for x, y in ((21.5, 0.25), (24.6, 3.3)):
        cyl("Stucco", x, y, 0.24, z, z + 1.0, E.TERRACOTTA, 0.3, r1=0.36, caps="")
        cyl("Stucco", x, y, 0.39, z + 1.0, z + 1.08, E.TERRACOTTA, 0.25)
        tube("Enamel", [(x, y, z + 1.0), (x + 0.04, y, z + 1.55), (x, y + 0.02, z + 1.9)], 0.035, (92, 74, 54), 0.8, 8)
        clump((x, y, z + 2.15), 0.5, 0.5, 0.62, 520, 0.16)
    # the low white planters outside the columns along 10th Street, with grasses
    for y0, y1 in ((5.35, 10.1), (10.9, 12.2)):
        box("Stucco", (28.0, y0, 0.0), (28.55, y1, 0.48), E.WHITE, 0.2)
        box("Stucco", (27.98, y0 - 0.02, 0.48), (28.57, y1 + 0.02, 0.55), E.TRIM, 0.2)
        grass(28.1, 28.45, y0 + 0.1, y1 - 0.1, 0.55, int((y1 - y0) * 55), 0.5)


def front_planters():
    """Along Collins: white walls with a grey band, black iron between them, rust-brown
    boxes behind with long grasses."""
    y0, y1 = -1.42, -1.16

    def wall_piece(a, b, h):
        box("Stucco", (a, y0, 0.0), (b, y1, h), E.WHITE, 0.25)
        box("Stucco", (a - 0.02, y0 - 0.02, h), (b + 0.02, y1 + 0.02, h + 0.09), E.BLUE_GREY, 0.2)
        box("Stucco", (a, y0 - 0.012, 0.50), (b, y0, 0.74), E.BLUE_GREY, 0.2, "xXyzZ")

    wall_piece(7.4, 11.05, 1.18)
    wall_piece(17.9, 21.6, 1.18)
    for x in (12.2, 14.6):
        wall_piece(x - 0.14, x + 0.14, 1.2)
    box("Stucco", (11.05, y0, 0.0), (17.9, y1, 0.22), (178, 176, 170), 0.35, "xXyYZ")
    for a, b in ((11.07, 12.05), (12.35, 14.45), (14.75, 17.88)):
        y = -1.30
        for z in (0.34, 1.14):
            tube("Enamel", [(a, y, z), (b, y, z)], 0.022, E.IRON, 0.4, 8)
        n = max(1, int(round((b - a) / 0.6)))
        for k in range(n + 1):
            x = a + (b - a) * k / n
            tube("Enamel", [(x, y, 0.22), (x, y, 1.14)], 0.016, E.IRON, 0.4, 6)
        for k in range(n):
            p, q = a + (b - a) * k / n, a + (b - a) * (k + 1) / n
            tube("Enamel", ring_pts(((p + q) / 2, y, 0.74), (1, 0, 0), (0, 0, 1), min((q - p) / 2, 0.40) * 0.86, 24), 0.012, E.IRON, 0.4, 6)
            tube("Enamel", [(p, y, 0.34), (q, y, 1.14)], 0.009, E.IRON, 0.4, 5)
            tube("Enamel", [(p, y, 1.14), (q, y, 0.34)], 0.009, E.IRON, 0.4, 5)
    box("Stucco", (11.05, -1.14, 0.2), (17.9, -0.42, 0.95), E.RUST, 0.4, "xXyYZ")
    box("Stucco", (7.55, -1.16, 0.2), (11.05, -0.42, 0.95), E.WHITE, 0.3, "xXyYZ")
    box("Stucco", (17.9, -1.16, 0.2), (21.45, -0.42, 0.95), E.WHITE, 0.3, "xXyYZ")
    grass(7.6, 21.4, -1.02, -0.52, 0.95, 1600, 0.8)


def street_ground():
    """The pavements out to the road edges, the courtyard floor."""
    def paved(x0, y0, x1, y1, z, colour, alpha, step=2.0):
        nx, ny = max(1, int((x1 - x0) / step)), max(1, int((y1 - y0) / step))
        for i in range(nx):
            for j in range(ny):
                a, b = x0 + (x1 - x0) * i / nx, x0 + (x1 - x0) * (i + 1) / nx
                c, d = y0 + (y1 - y0) * j / ny, y0 + (y1 - y0) * (j + 1) / ny
                G.quad("Ground", [(a, c, z), (b, c, z), (b, d, z), (a, d, z)], Z, jitter(colour, 0.025), alpha)

    paved(-0.6, -4.98, 31.6, 0.0, 0.03, E.WALK, 0.3)    # 0.3: the game's pale pavers
    paved(27.2, 0.0, 31.6, E.D, 0.03, E.WALK, 0.3)    # 0.3: the game's pale pavers
    paved(16.5, E.WEST_D, 27.2, E.D, 0.02, E.CONCRETE, 0.45)
    paved(12.8, E.WEST_D, 16.5, E.MID_D, 0.02, E.CONCRETE, 0.45)
    paved(18.4, 0.0, 27.2, E.WEST_D, 0.025, E.CONCRETE, 0.45)
    # the fire hydrant on Collins
    x, y = 18.85, -4.3
    yellow = (222, 178, 32)
    cyl("Enamel", x, y, 0.17, 0.03, 0.10, yellow, 0.35, sides=16)
    cyl("Enamel", x, y, 0.12, 0.10, 0.62, yellow, 0.35, sides=16)
    cyl("Enamel", x, y, 0.16, 0.62, 0.68, yellow, 0.35, sides=16)
    cyl("Enamel", x, y, 0.13, 0.68, 0.82, yellow, 0.35, r1=0.02, sides=16)
    for dx in (-0.17, 0.17):
        tube("Enamel", [(x, y, 0.45), (x + dx, y, 0.45)], 0.065, yellow, 0.35, 12)
    tube("Enamel", [(x, y, 0.42), (x, y - 0.18, 0.42)], 0.085, yellow, 0.35, 12)


def corner_palm(x=30.15, y=1.5, h=9.0):
    """The one thin coconut palm in the corner bed: modelled here, because the game's own palm
    is a stout pair and would hide the corner sign."""
    def spine_at(t):
        return np.array([x - 0.35 * math.sin(math.pi * t) + 0.25 * t * t, y + 0.2 * t * t, h * t])

    tube("Enamel", [spine_at(i / 16) for i in range(17)], 0.115, (132, 116, 96), 0.95, 10)
    for i in range(1, 30):      # the rings the old fronds leave
        t = i / 31
        c = spine_at(t)
        tube("Enamel", [c + np.array([0.122 * math.cos(a), 0.122 * math.sin(a), 0.0]) for a in np.linspace(0, 2 * math.pi, 13)[:-1]],
             0.012, (104, 90, 74), 0.95, 4, closed=True)
    top = spine_at(1.0)
    tube("Enamel", [top - Z * 0.15, top + Z * 0.55], 0.14, (112, 128, 70), 0.6, 10)     # the green crown shaft
    top = top + Z * 0.45
    greens = [(62, 92, 36), (82, 112, 44), (104, 130, 52), (128, 140, 58)]
    for f in range(17):
        a = 2 * math.pi * f / 17 + RNG.uniform(-0.2, 0.2)
        out = np.array([math.cos(a), math.sin(a), 0.0])
        side = np.array([-math.sin(a), math.cos(a), 0.0])
        length, lift = RNG.uniform(1.9, 2.6), RNG.uniform(0.15, 1.35)
        rib = [top + out * length * t + Z * length * (lift * t - (0.5 + 0.55 * lift) * t * t) for t in [i / 26 for i in range(27)]]
        tube("Enamel", rib[::2], 0.016, (122, 134, 60), 0.7, 4)
        colour = RNG.choice(greens)
        for i in range(2, 26):
            t = i / 26
            w = 0.55 * math.sin(math.pi * min(1.0, t * 0.9 + 0.08))
            for sgn in (-1, 1):
                tip = rib[i] + side * sgn * w + out * 0.28 - Z * w * RNG.uniform(0.35, 0.75)
                pts = [rib[i] - out * 0.042, rib[i] + out * 0.042, tip]
                n = np.cross(pts[1] - pts[0], pts[2] - pts[0])
                n /= np.linalg.norm(n)
                G.tri("Leaf", pts, n, colour, 0.1)
                G.tri("Leaf", [p - n * 0.001 for p in pts], -n, colour, 0.1)
    for k in range(5):          # the nuts
        a = 2 * math.pi * k / 5
        c = top + np.array([0.19 * math.cos(a), 0.19 * math.sin(a), -0.22 - 0.05 * (k % 2)])
        tube("Enamel", [c - Z * 0.09, c + Z * 0.09], 0.085, (146, 132, 52), 0.55, 8)


def planting():
    corner_palm()
    hedge(-0.5, 7.3, -1.5, -0.45, 0.0, 2.3)
    hedge(19.3, 25.5, -4.6, -3.75, 0.0, 0.52, 190, 0.08)
    hedge(29.3, 30.95, 0.55, 3.35, 0.0, 0.50, 190, 0.08)


def courtyard():
    """The garden wall along 10th Street, its gates and hedges, the awnings."""
    x0, x1 = 27.22, 27.52
    gates = (E.IRON_GATE, E.SLAT_GATE)
    for a, b in clip_spans(14.6, E.D - 0.05, gates):
        box("Stucco", (x0, a, 0.0), (x1, b, 2.08), E.WHITE, 0.3)
        box("Stucco", (x1, a, 0.0), (x1 + 0.025, b, 0.42), (150, 154, 166), 0.35, "XyYZ")
        box("Stucco", (x0 - 0.03, a, 2.08), (x1 + 0.04, b, 2.16), E.TRIM, 0.25)
    # the iron gate
    a, b = gates[0]
    for k in range(10):
        y = a + 0.08 + (b - a - 0.16) * k / 9
        tube("Enamel", [(27.42, y, 0.1), (27.42, y, 2.15)], 0.014, E.IRON, 0.4, 6)
    for z in (0.16, 1.15, 2.12):
        tube("Enamel", [(27.42, a, z), (27.42, b, z)], 0.025, E.IRON, 0.4, 8)
    for yy, r in (((a + b) / 2, 0.42), (a + 0.35, 0.22), (b - 0.35, 0.22)):
        tube("Enamel", ring_pts((27.45, yy, 1.62), (0, 1, 0), (0, 0, 1), r, 24), 0.018, E.IRON, 0.4, 6)
    # the white slatted gate
    a, b = gates[1]
    y = a + 0.03
    while y < b - 0.1:
        box("Enamel", (27.42, y, 0.06), (27.47, y + 0.10, 2.22), (236, 236, 230), 0.45)
        y += 0.135
    for z in (0.3, 1.9):
        box("Enamel", (27.37, a, z), (27.42, b, z + 0.1), (236, 236, 230), 0.45)
    # hedges over the wall
    hedge(26.45, 27.18, 14.8, E.IRON_GATE[0] - 0.15, 1.6, 3.15, 130, 0.13)
    hedge(26.45, 27.18, E.IRON_GATE[1] + 0.15, E.SLAT_GATE[0] - 0.1, 1.6, 3.35, 130, 0.13)
    hedge(26.45, 27.18, E.SLAT_GATE[1] + 0.1, 39.6, 1.6, 2.9, 130, 0.13)
    hedge(25.6, 27.18, 39.7, E.D - 0.1, 1.2, 4.35, 120, 0.14)
    # the barrel hood over the entrance
    cy, ry, rz, zb = sum(E.IRON_GATE) / 2, 1.9, 1.05, 2.85
    n = 18
    arc_ = [(cy - ry * math.cos(math.pi * k / n), zb + rz * math.sin(math.pi * k / n)) for k in range(n + 1)]
    for (ya, za), (yb, zbb) in zip(arc_[:-1], arc_[1:]):
        out = np.array([0.0, (ya + yb) / 2 - cy, (za + zbb) / 2 - zb])
        G.quad("Enamel", [(25.0, ya, za), (27.8, ya, za), (27.8, yb, zbb), (25.0, yb, zbb)], out, (178, 182, 188), 0.55)
        G.quad("Enamel", [(25.0, ya, za - 0.04), (27.8, ya, za - 0.04), (27.8, yb, zbb - 0.04), (25.0, yb, zbb - 0.04)], -out, (150, 154, 160), 0.6)
        G.tri("Enamel", [(27.8, cy, zb), (27.8, ya, za), (27.8, yb, zbb)], (1, 0, 0), (168, 172, 180), 0.55)
    tube("Enamel", [(27.82, y_, z_) for y_, z_ in arc_], 0.04, (214, 216, 218), 0.45, 8)
    for y_ in (cy - ry + 0.06, cy + ry - 0.06):
        tube("Enamel", [(27.7, y_, 2.1), (27.7, y_, zb)], 0.035, E.IRON, 0.4, 8)
    # the flat awning beside the porch
    box("Enamel", (23.6, E.WEST_D + 0.05, 3.18), (27.0, 25.3, 3.40), (170, 174, 180), 0.6)
    for x, y in ((23.8, 25.1), (26.0, 25.1), (23.8, 20.5)):
        tube("Enamel", [(x, y, 0.0), (x, y, 3.2)], 0.04, E.IRON, 0.4, 8)
    # the ground windows of the courtyard's faces
    for y0, y1 in ((23.4, 25.0), (28.2, 29.9), (31.7, 33.4), (39.0, 40.7)):
        f = Facet((E.EAST_X, y0), (E.EAST_X, y1))
        f.box("Enamel", 0.0, f.L, 0.95, 2.95, 0.0, 0.04, E.FRAME, 0.45)
        f.quad("Glass", 0.07, f.L - 0.07, 1.02, 2.88, 0.045, E.GLASS, room(None))
        f.box("Enamel", f.L / 2 - 0.02, f.L / 2 + 0.02, 1.02, 2.88, 0.04, 0.065, E.FRAME, 0.45, "oler")
    # planting in the court
    for x, y in ((18.6, 23.5), (19.0, 31.0), (18.4, 39.0), (23.5, 32.0)):
        clump((x, y, 1.2), 1.0, 1.0, 1.2, 700, 0.24)


def side_ground():
    """The ground floor on the courtyard, Ocean Court and the north side."""
    z1 = E.CANOPY[1] - 0.05
    wall(UP, S_COURT_N, UP.length, 0.0, z1, [])
    for y in (4.0, 11.0, 18.0, 25.0, 32.0, 39.0):
        f = Facet((0.0, y + 0.6), (0.0, y - 0.6))
        f.box("Enamel", 0.0, f.L, 1.2, 2.9, 0.0, 0.04, E.FRAME, 0.45)
        f.quad("Glass", 0.07, f.L - 0.07, 1.27, 2.83, 0.045, E.GLASS, room(None))
    for x in (3.0, 9.0, 13.5):
        f = Facet((x + 0.6, E.D), (x - 0.6, E.D))
        f.box("Enamel", 0.0, f.L, 1.2, 2.7, 0.0, 0.04, E.FRAME, 0.45)
        f.quad("Glass", 0.07, f.L - 0.07, 1.27, 2.63, 0.045, E.GLASS, room(None))


def model():
    upper()
    roof()
    corner_cap()
    spire()
    signs()
    ground_floor()
    canopy()
    columns()
    porch_floor()
    furniture()
    front_planters()
    planting()
    courtyard()
    side_ground()
    street_ground()
    print("TRIANGLES", G.tris(), {k: len(v[0]) // 3 for k, v in G.d.items()})


def export(data):
    os.makedirs(os.path.join(HERE, "models"), exist_ok=True)
    np.savez_compressed(E.GEOMETRY, **{kind + s: v.astype(np.float32)
                                       for kind, arrays in data.items() for s, v in zip(("_P", "_N", "_C", "_U"), arrays)})
    print("GEOMETRY", {k: len(v[0]) // 3 for k, v in data.items()}, "total", sum(len(v[0]) // 3 for v in data.values()))


# --- Pictures of that data -----------------------------------------------------------------------------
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

    def mix(self, fac, a, b, blend="MIX"):
        n = self.new("ShaderNodeMix", data_type="RGBA", blend_type=blend)
        for sock, v in ((n.inputs[0], fac), (n.inputs[6], a), (n.inputs[7], b)):
            if isinstance(v, (int, float)):
                sock.default_value = v
            elif isinstance(v, tuple):
                sock.default_value = (*v, 1)
            else:
                self.link(v, sock)
        return n.outputs[2]


def preview_material(kind, night):
    """Cycles stand-ins that follow the game's materials' sums (Tools/unreal/setup.py)."""
    g = Nodes(kind)
    b = g.bsdf
    col = g.new("ShaderNodeAttribute", attribute_name="col")
    colour, alpha = col.outputs["Color"], col.outputs["Alpha"]
    b.inputs["Roughness"].default_value = 0.6
    base = colour
    if kind in ("Stucco", "Stone", "Ground"):
        geo = g.new("ShaderNodeNewGeometry")
        noise = g.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 1.6
        noise.inputs["Detail"].default_value = 8.0
        g.link(geo.outputs["Position"], noise.inputs["Vector"])
        base = g.mix(g.math("MULTIPLY_ADD", noise.outputs["Fac"], 0.35, -0.10), colour, g.mix(1.0, colour, (0.72, 0.70, 0.66), "MULTIPLY"))
        base = g.mix(g.math("MULTIPLY", alpha, 0.85), base, g.mix(1.0, base, (0.52, 0.48, 0.42), "MULTIPLY"))
        fine = g.new("ShaderNodeTexNoise")
        fine.inputs["Scale"].default_value = 60.0
        g.link(geo.outputs["Position"], fine.inputs["Vector"])
        bump = g.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.25
        bump.inputs["Distance"].default_value = 0.006
        g.link(fine.outputs["Fac"], bump.inputs["Height"])
        g.link(bump.outputs[0], b.inputs["Normal"])
        b.inputs["Roughness"].default_value = 0.82 if kind != "Stone" else 0.5
    elif kind == "Glass":
        uv = g.new("ShaderNodeUVMap")
        uv.uv_map = "uv"
        sep = g.new("ShaderNodeSeparateXYZ")
        g.link(uv.outputs[0], sep.inputs[0])
        folds = g.math("SINE", g.math("MULTIPLY_ADD", sep.outputs["X"], 38.0, g.math("MULTIPLY", g.math("SINE", g.math("MULTIPLY", sep.outputs["X"], 7.0)), 2.0)))
        shade = g.math("MULTIPLY_ADD", folds, 0.15, 0.85)
        combine = g.new("ShaderNodeCombineColor")
        for i, k in enumerate((0.78, 0.74, 0.64)):
            g.link(g.math("MULTIPLY", shade, k), combine.inputs[i])
        curtain = combine.outputs[0]
        is_curtain = g.math("LESS_THAN", alpha, 0.78)
        behind = g.mix(is_curtain, (0.05, 0.05, 0.055), curtain)
        base = g.mix(0.55, g.mix(1.0, colour, (0.12, 0.12, 0.12), "MULTIPLY"), behind)
        b.inputs["Roughness"].default_value = 0.06
        b.inputs["Specular IOR Level"].default_value = 0.9
        if night:
            on = g.math("GREATER_THAN", g.math("FRACT", g.math("MULTIPLY_ADD", alpha, 7.31, 0.17)), 0.45)
            warm = g.mix(is_curtain, (1.0, 0.72, 0.42), g.mix(1.0, curtain, (1.0, 0.72, 0.42), "MULTIPLY"))
            g.link(warm, b.inputs["Emission Color"])
            open_ = g.math("MULTIPLY_ADD", is_curtain, -0.4, 1.0)
            g.link(g.math("MULTIPLY", g.math("MULTIPLY", on, open_), 1.6), b.inputs["Emission Strength"])
    elif kind == "Neon":
        g.link(colour, b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = (9.0 if night else 0.0)
        b.inputs["Roughness"].default_value = 0.25
    elif kind == "Enamel":
        g.link(alpha, b.inputs["Roughness"])
    elif kind == "Leaf":
        b.inputs["Roughness"].default_value = 0.6
        b.inputs["Specular IOR Level"].default_value = 0.25
    g.link(base, b.inputs["Base Color"])
    return g.m


def plain(name, colour, rough=0.9):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*colour, 1)
    m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = rough
    return m


def mesh_object(name, verts, faces, mat):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    return o


def stand_in_palm(x, y, h, seed, trunk, frond):
    """A plain palm for the pictures only: the game places its own scanned one."""
    rng = random.Random(seed)
    lean = (rng.uniform(-0.6, 0.6), rng.uniform(-0.6, 0.6))
    n, sides = 10, 8
    verts, faces = [], []
    for i in range(n + 1):
        t = i / n
        r = 0.19 - 0.07 * t + (0.05 if i == 0 else 0.0)
        cx, cy = x + lean[0] * t * t, y + lean[1] * t * t
        verts += [(cx + r * math.cos(6.283 * k / sides), cy + r * math.sin(6.283 * k / sides), h * t) for k in range(sides)]
    for i in range(n):
        for k in range(sides):
            a, b = i * sides + k, i * sides + (k + 1) % sides
            faces.append((a, b, b + sides, a + sides))
    mesh_object("trunk", verts, faces, trunk)
    top = Vector((x + lean[0], y + lean[1], h))
    for f in range(15):
        a = 6.283 * f / 15 + rng.uniform(-0.2, 0.2)
        out = Vector((math.cos(a), math.sin(a), 0))
        side = Vector((-math.sin(a), math.cos(a), 0))
        length, lift = rng.uniform(2.6, 3.4), rng.uniform(0.2, 1.3)
        verts, faces = [], []
        spine = [top + out * length * t + Vector((0, 0, length * (lift * t - (0.55 + 0.5 * lift) * t * t))) for t in [i / 22 for i in range(23)]]
        for i in range(1, 22):
            t = i / 22
            w = 0.75 * math.sin(math.pi * min(1.0, t * 0.9 + 0.08))
            for sgn in (-1, 1):
                k = len(verts)
                tip = spine[i] + side * sgn * w + out * 0.35 - Vector((0, 0, w * 0.55))
                verts += [tuple(spine[i] - out * 0.055), tuple(spine[i] + out * 0.055), tuple(tip)]
                faces.append((k, k + 1, k + 2))
        mesh_object("frond", verts, faces, frond)


def picture_scene(data, night, palms=True):
    for o in list(scene.collection.objects):
        bpy.data.objects.remove(o)
    for kind, (P, N, C, U) in data.items():
        n = len(P) // 3
        me = bpy.data.meshes.new(kind)
        me.from_pydata([tuple(v) for v in P], [], [(i * 3, i * 3 + 1, i * 3 + 2) for i in range(n)])
        attr = me.color_attributes.new("col", "FLOAT_COLOR", "POINT")
        attr.data.foreach_set("color", C.astype(np.float32).ravel())
        layer = me.uv_layers.new(name="uv")
        layer.data.foreach_set("uv", U.astype(np.float32)[np.array([l.vertex_index for l in me.loops])].ravel())
        me.normals_split_custom_set([tuple(v) for v in N])
        me.materials.append(preview_material(kind, night))
        o = bpy.data.objects.new(kind, me)
        scene.collection.objects.link(o)

    def slab(name, x0, y0, x1, y1, z, c):
        mesh_object(name, [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [(0, 1, 2, 3)], plain(name, c))

    slab("ground", -400, -400, 400, 400, -0.04, (0.14, 0.13, 0.12))
    slab("collins", -400, -16.0, 400, -5.0, 0.0, (0.055, 0.055, 0.058))
    slab("tenth", 31.6, -400, 38.8, 400, 0.002, (0.055, 0.055, 0.058))
    slab("farwalk", -400, -20.5, 400, -16.0, 0.01, (0.20, 0.12, 0.10))
    slab("farwalk2", 38.8, -5.0, 43.0, 400, 0.01, (0.20, 0.12, 0.10))
    slab("yellow1", -400, -10.66, 31.6, -10.54, 0.006, (0.5, 0.32, 0.02))
    slab("kerb1", -400, -5.12, 31.6, -4.98, 0.02, (0.45, 0.30, 0.03))
    slab("kerb2", 31.6, -5.0, 31.74, 400, 0.02, (0.45, 0.30, 0.03))
    # the neighbours: plain boxes, so the sun and sky meet something
    for x0, y0, x1, y1, h, c in ((-24.0, 0.5, -3.2, 40.0, 12.5, (0.62, 0.62, 0.58)), (6.0, 49.0, 40.0, 70.0, 15.0, (0.55, 0.52, 0.46)),
                                 (43.5, 6.0, 60.0, 40.0, 17.0, (0.60, 0.60, 0.58))):
        v = [(x0, y0, 0), (x1, y0, 0), (x1, y1, 0), (x0, y1, 0), (x0, y0, h), (x1, y0, h), (x1, y1, h), (x0, y1, h)]
        mesh_object("nb", v, [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], plain("nb", c))
    if palms:
        trunk, frond = plain("trunk", (0.13, 0.10, 0.07)), plain("frond", (0.045, 0.10, 0.025), 0.6)
        for k, (x, y, yaw, scale) in enumerate(E.PALMS):
            stand_in_palm(x, y, 4.6 * scale, k + 3, trunk, frond)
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
        sky.sun_elevation = math.radians(48)
        sky.sun_rotation = math.radians(150)
        sky.sun_disc = False
        nt.links.new(sky.outputs[0], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 0.22
        d = bpy.data.lights.new("sun", "SUN")
        d.energy, d.color, d.angle = 3.6, (1.0, 0.93, 0.82), math.radians(0.53)
        o = bpy.data.objects.new("sun", d)
        scene.collection.objects.link(o)
        # early afternoon: from the south-west (+x is south, -y west), so both street faces are lit
        o.rotation_euler = Vector((-0.45, 0.60, -0.66)).to_track_quat("-Z", "Y").to_euler()
    else:
        bg.inputs["Color"].default_value = (0.008, 0.016, 0.055, 1)
        bg.inputs["Strength"].default_value = 1.0
        for L in E.lights():
            colour = L["colour"]
            if L["kind"] == "rect":
                d = bpy.data.lights.new("a", "AREA")
                d.shape = "RECTANGLE"
                d.size, d.size_y = L["width"], L["height"]
                d.energy, d.color = L["lumens"] * 0.55, lin(colour)
                o = bpy.data.objects.new("a", d)
                scene.collection.objects.link(o)
                o.location = L["at"]
                o.rotation_euler = Vector(L["aim"]).to_track_quat("-Z", "Y").to_euler()
            else:
                d = bpy.data.lights.new("p", "POINT")
                d.energy, d.color = L["lumens"] * 0.3, lin(colour)
                d.shadow_soft_size = 0.2
                o = bpy.data.objects.new("p", d)
                scene.collection.objects.link(o)
                o.location = L["at"]


def camera(eye, at=None, fov=40, size=(1500, 1000), yaw=None, pitch=None, roll=0.0):
    d = bpy.data.cameras.new("cam")
    d.sensor_fit = "VERTICAL"
    d.angle_y = math.radians(fov)
    d.clip_end = 5000
    o = bpy.data.objects.new("cam", d)
    scene.collection.objects.link(o)
    o.location = eye
    if yaw is None:
        look = Vector(at) - Vector(eye)
    else:
        look = Vector((math.sin(yaw) * math.cos(pitch), math.cos(yaw) * math.cos(pitch), math.sin(pitch)))
    q = look.to_track_quat("-Z", "Y")
    if roll:
        from mathutils import Quaternion
        q = Quaternion(look.normalized(), roll) @ q
    o.rotation_euler = q.to_euler()
    scene.camera = o
    scene.render.resolution_x, scene.render.resolution_y = size


SV = (1456, 827)


def solved(cx, cy, cz, yaw, pitch, fov, roll=0.0, k=1.0):
    """A Street View camera from the fits (heights there are 0.3 m over the sidewalk's)."""
    v = 2 * math.degrees(math.atan(math.tan(math.radians(fov) / 2) / k))
    return dict(eye=(cx, cy, cz - 0.3), yaw=yaw, pitch=pitch, roll=roll, fov=v, size=SV)


VIEWS = {
    "day": dict(eye=(56.0, -34.0, 7.0), at=(17.0, 7.0, 9.6), fov=36),
    "front": dict(eye=(13.6, -48.0, 6.0), at=(13.6, 0.0, 10.0), fov=34),
    "street": dict(eye=(-17.0, -9.5, 1.8), at=(17.0, 0.5, 7.6), fov=52),
    "close": dict(eye=(30.5, -12.5, 1.75), at=(22.5, 2.0, 3.8), fov=55),
    "porch": dict(eye=(34.0, 9.5, 1.7), at=(24.0, 8.0, 2.4), fov=55),
    "planters": dict(eye=(13.0, -10.0, 1.7), at=(14.0, 0.0, 3.0), fov=55),
    "south": dict(eye=(42.0, 39.0, 5.0), at=(20.0, 22.0, 6.0), fov=62),
    "spire": dict(eye=(40.0, -16.0, 6.0), at=(24.47, 2.2, 16.0), fov=30),
    "aerial": dict(eye=(62.0, -34.0, 55.0), at=(14.0, 18.0, 6.0), fov=36),
    "match": solved(18.761, -14.042, 2.5, -0.018, 0.238, 90, k=1.004),
    "match70": solved(18.761, -14.042, 2.5, 0.016, 0.202, 70, k=1.004),
    "match_south": solved(36.817, 8.3, 2.503, -1.94, 0.219, 90, -0.006),
}


def match_corner():
    """The corner camera from its saved fit (solve_c)."""
    return solved(44.312, -7.566, 2.723, -0.883, 0.07, 45, 0.004)


VIEWS["match_corner"] = match_corner()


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
    scene.view_settings.view_transform = "Khronos PBR Neutral"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = (-0.7 if not name.startswith("night") else -0.1)
    scene.render.filepath = os.path.join(SHOTS, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", scene.render.filepath)


def main():
    model()
    data = G.arrays()
    export(data)
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if "--render" not in args:
        return
    os.makedirs(SHOTS, exist_ok=True)
    wanted = [a for a in args if a != "--render"]
    samples = 48
    for night in (False, True):
        names = [w for w in wanted if w.startswith("night") == night]
        for name in names:
            view = name[6:] if name.startswith("night_") else ("day" if name == "night" else name)
            picture_scene(data, night, palms=not view.startswith("match"))
            camera(**VIEWS[view])
            render(name, samples)
    picture_scene(data, False)
    camera(**VIEWS["day"])
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SHOTS, "essex_house.blend"))


main()
