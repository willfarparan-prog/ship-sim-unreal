"""Models the Miami-Dade County Courthouse (courthouse.py has its dimensions and sources) in
Blender and writes what the game takes: triangles by landmark material with their colours.

  blender -b --factory-startup -P Tools/landmarks/courthouse_blender.py [-- --render day night street match ...]

Writes models/courthouse_geo.npz and, with --render, pictures of exactly that data (with the
game's own palms and plants beside it) to Saved/Landmarks/courthouse/, and courthouse.blend
there (--save), to look round it. --draft: small and quick; --reuse: pictures of the geometry last written.

It works about the building's centre (x east, y north, z up) and moves to courthouse.py's frame at the
end. A Face has u along it to the viewer's right, v up and d out from it; fronts are numbered 0
south, 1 east, 2 north, 3 west, with u = 0 in the middle. Every stone is a block of its own, its
joints cut as V-grooves. What repeats (columns, windows, balusters, carvings) is made once by
part() and set in place by put(). The triangle store, stones and mouldings follow ingraham_blender.py.
"""
import json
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
import courthouse as CH  # noqa: E402
from kit import lin  # noqa: E402

PROJECT = os.path.dirname(os.path.dirname(HERE))
SHOTS = os.path.join(PROJECT, "Saved", "Landmarks", "courthouse")
TEX = os.path.join(HERE, "models", "dyer_tex")
GROUND_TEX = os.path.join(PROJECT, "Tools", "textures", "ground")

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
RNG = random.Random(1928)
PI = math.pi
GRAIN = 5.0                        # the keystone scan laid this much finer reads as granite


# --- Triangle store ------------------------------------------------------------------------

_LIN = {}


def L(c):
    if c not in _LIN:
        _LIN[c] = np.array(lin(c), float)
    return _LIN[c]


class Geo:
    def __init__(self):
        self.d = {}

    def tri(self, kind, p, n, c, a, uv):
        e = self.d.setdefault(kind, ([], [], [], []))
        for k in range(3):
            e[0].append(p[k])
            e[1].append(n[k])
            e[2].append((c[k][0], c[k][1], c[k][2], a[k]))
            e[3].append(uv[k])

    def poly(self, kind, pts, colour, alpha=0.1, normals=None, want=None, uv=None, uvo=(0.0, 0.0), tris=None):
        """A polygon, counter-clockwise from outside (or turned to face `want`). colour: sRGB
        tuple, linear array, or one linear array a corner; alpha: one or one a corner."""
        p = [np.asarray(q, float) for q in pts]
        k = len(p)
        if tris is None:
            tris = [(0, i, i + 1) for i in range(1, k - 1)]
        nx = ny = nz = 0.0                                     # the area's normal (Newell)
        for i in range(k):
            ax, ay, az = p[i]
            bx, by, bz = p[(i + 1) % k]
            nx += (ay - by) * (az + bz)
            ny += (az - bz) * (ax + bx)
            nz += (ax - bx) * (ay + by)
        ln = math.sqrt(nx * nx + ny * ny + nz * nz)
        if ln < 1e-10:
            return
        n = np.array([nx / ln, ny / ln, nz / ln])
        flip = want is not None and float(n @ np.asarray(want, float)) < 0
        if flip:
            n = -n
        if isinstance(colour, tuple):
            colour = L(colour)
        cs = colour if isinstance(colour, list) else [colour] * k
        al = alpha if isinstance(alpha, (list, np.ndarray)) else [alpha] * k
        ns = normals if normals is not None else [n] * k
        if uv is None:
            g = GRAIN if kind == "Stone" else 1.0
            if abs(n[2]) > 0.7:
                uv = [(q[0] * g + uvo[0], q[1] * g + uvo[1]) for q in p]
            else:
                h = math.hypot(n[0], n[1])
                t = (-n[1] / h, n[0] / h)
                uv = [((q[0] * t[0] + q[1] * t[1]) * g + uvo[0], q[2] * g + uvo[1]) for q in p]
        for t in tris:
            if flip:
                t = (t[0], t[2], t[1])
            self.tri(kind, [p[i] for i in t], [ns[i] for i in t], [cs[i] for i in t], [al[i] for i in t], [uv[i] for i in t])

    def arrays(self):
        return {k: [np.array(a, float) for a in v] for k, v in self.d.items() if v[0]}

    def count(self):
        return {k: len(v[0]) // 3 for k, v in self.d.items()}


G = Geo()


# --- Weather ----------------------------------------------------------------------------------
_H = np.random.RandomState(7).rand(4096)


def vn(x):
    """Value noise in one direction, 0..1."""
    i = math.floor(x)
    f = x - i
    f = f * f * (3 - 2 * f)
    return _H[i % 4096] * (1 - f) + _H[(i + 1) % 4096] * f


def streak(u):
    """Runs of dirty water down a ledge: 0..1, in narrow columns gathered in patches."""
    return min(1.0, max(0.0, (0.40 * vn(u * 0.9 + 11) + 0.35 * vn(u * 4.1 + 71) + 0.25 * vn(u * 11.0 + 401) - 0.40) * 2.6))


def dirty(c, f, to=CH.GRIME):
    f = min(1.0, max(0.0, f))
    return c * (1 - f) + L(to) * f


def tone(c, spread=0.05, warm=0.02):
    """This stone's own shade of the colour."""
    c = L(c) if isinstance(c, tuple) else c
    f, w = 1 + RNG.uniform(-spread, spread), RNG.uniform(-warm, warm)
    return c * np.array([f * (1 + w), f, f * (1 - 1.6 * w)])


# --- Faces ---------------------------------------------------------------------------------------
class Face:
    def __init__(self, origin, along, seed=0.0):
        self.o = np.array(origin, float)
        self.U = np.array([along[0], along[1], 0.0], float)
        self.n = np.cross(self.U, [0, 0, 1.0])
        self.seed = seed

    def p(self, u, v, d=0.0):
        o, U, n = self.o, self.U, self.n
        return np.array([o[0] + U[0] * u + n[0] * d, o[1] + U[1] * u + n[1] * d, o[2] + v])

    def dir(self, u, v, d):
        k = 1.0 / math.sqrt(u * u + v * v + d * d)
        U, n = self.U, self.n
        return np.array([(U[0] * u + n[0] * d) * k, (U[1] * u + n[1] * d) * k, v * k])

    def poly(self, kind, pts, colour, alpha=0.1, normals=None, want=None, **k):
        G.poly(kind, [self.p(*q) for q in pts], colour, alpha,
               None if normals is None else [self.dir(*q) for q in normals],
               None if want is None else self.dir(*want), **k)

    def flat(self, kind, u0, u1, v0, v1, d, colour, alpha=0.1, **k):
        self.poly(kind, [(u0, v0, d), (u1, v0, d), (u1, v1, d), (u0, v1, d)], colour, alpha, **k)

    def bar(self, kind, u0, u1, v0, v1, d0, d1, colour, alpha=0.1, faces="FLRTB"):
        """A box standing from d0 out to d1: Front, Left, Right, Top, Bottom, bacK."""
        q = {"F": [(u0, v0, d1), (u1, v0, d1), (u1, v1, d1), (u0, v1, d1)],
             "K": [(u1, v0, d0), (u0, v0, d0), (u0, v1, d0), (u1, v1, d0)],
             "L": [(u0, v0, d0), (u0, v0, d1), (u0, v1, d1), (u0, v1, d0)],
             "R": [(u1, v0, d1), (u1, v0, d0), (u1, v1, d0), (u1, v1, d1)],
             "T": [(u0, v1, d1), (u1, v1, d1), (u1, v1, d0), (u0, v1, d0)],
             "B": [(u0, v0, d0), (u1, v0, d0), (u1, v0, d1), (u0, v0, d1)]}
        for f in faces:
            self.poly(kind, q[f], colour, alpha)

    def shape(self, kind, loops, d, colour, alpha=0.1, **k):
        """A flat shape of an outline and its holes ([(u, v)]), facing out at depth d."""
        pts = [q for lp in loops for q in lp]
        tris = tessellate_polygon([[Vector((q[0], q[1], 0)) for q in lp] for lp in loops])
        cs = [colour(*q) for q in pts] if callable(colour) else None
        for t in tris:
            q = [pts[i] for i in t]
            self.poly(kind, [(a[0], a[1], d) for a in q], colour if cs is None else [cs[i] for i in t], alpha, want=(0, 0, 1), **k)

    def tube(self, kind, path, r, colour, alpha=0.4, sides=6, closed=False):
        tube(kind, [self.p(*q) for q in path], r, colour, alpha, sides, closed)

    def relief(self, kind, u0, v0, w, h, height, nu, nv, base, colour, alpha=0.15, mask=None):
        """A carved panel: height(x, y) (metres; x, y arrays in 0..1) on a grid over base."""
        X, Y = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1))
        H = height(X, Y)
        gx = np.gradient(H, w / nu, axis=1)
        gy = np.gradient(H, h / nv, axis=0)
        N = np.stack([-gx, -gy, np.ones_like(H)], -1)
        N /= np.linalg.norm(N, axis=-1, keepdims=True)
        # what lies below its surroundings is in the shade of the carving, and dirty
        k = np.ones(9) / 9
        B = np.apply_along_axis(lambda r: np.convolve(np.pad(r, 4, "edge"), k, "valid"), 1, H)
        B = np.apply_along_axis(lambda r: np.convolve(np.pad(r, 4, "edge"), k, "valid"), 0, B)
        occ = np.clip((B - H) / 0.014, 0, 1) * 0.62
        c = L(colour) if isinstance(colour, tuple) else colour
        M = np.ones_like(H, bool) if mask is None else mask(X, Y)
        for j in range(nv):
            for i in range(nu):
                ix = ((j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i))
                if not all(M[q] for q in ix):
                    continue
                self.poly(kind, [(u0 + X[q] * w, v0 + Y[q] * h, base + H[q]) for q in ix],
                          [dirty(c, occ[q], (66, 55, 44)) for q in ix], alpha, normals=[N[q] for q in ix])


def tube(kind, path, r, colour, alpha=0.4, sides=6, closed=False):
    path = [np.array(p, float) for p in path]
    path = [p for i, p in enumerate(path) if i == 0 or np.linalg.norm(p - path[i - 1]) > 1e-5]
    m = len(path)
    if m < 2:
        return
    rad = r if isinstance(r, (list, tuple)) else [r] * m
    rings, norms = [], []
    a = None
    for i, p in enumerate(path):
        q0, q1 = (path[(i - 1) % m], path[(i + 1) % m]) if closed else (path[max(i - 1, 0)], path[min(i + 1, m - 1)])
        t = q1 - q0
        t /= max(np.linalg.norm(t), 1e-9)
        if a is None:
            a = np.cross(t, [0, 0, 1.0])
            if np.linalg.norm(a) < 1e-3:
                a = np.cross(t, [1.0, 0, 0])
        a = a - t * (a @ t)
        a /= max(np.linalg.norm(a), 1e-9)
        b = np.cross(t, a)
        ds = [math.cos(2 * PI * k / sides) * a + math.sin(2 * PI * k / sides) * b for k in range(sides)]
        rings.append([p + rad[i] * v for v in ds])
        norms.append(ds)
    for i in range(m if closed else m - 1):
        j = (i + 1) % m
        for k in range(sides):
            k2 = (k + 1) % sides
            G.poly(kind, [rings[i][k], rings[i][k2], rings[j][k2], rings[j][k]], colour, alpha,
                   normals=[norms[i][k], norms[i][k2], norms[j][k2], norms[j][k]], want=norms[i][k] + norms[i][k2])


def lathe(kind, c, prof, colour, alpha=0.1, seg=12, a0=0.0, a1=2 * PI, squash=1.0):
    """A turned shape about the upright axis at c = (x, y): prof [(r, z)] from the bottom up."""
    pn = profile_normals([(r, z) for r, z in prof])
    for j in range(len(prof) - 1):
        for i in range(seg):
            t0, t1 = a0 + (a1 - a0) * i / seg, a0 + (a1 - a0) * (i + 1) / seg
            q, ns = [], []
            for t, k, e in ((t0, j, 0), (t1, j, 0), (t1, j + 1, 1), (t0, j + 1, 1)):
                r, z = prof[k]
                q.append((c[0] + r * math.cos(t), c[1] + r * math.sin(t), z))
                nr, nz = pn[j][e]
                ns.append(np.array([nr * math.cos(t), nr * math.sin(t), nz]))
            m = sum(ns)
            if np.linalg.norm(np.array(q[0]) - q[1]) < 1e-6:
                q, ns = [q[0], q[2], q[3]], [ns[0], ns[2], ns[3]]
            elif np.linalg.norm(np.array(q[2]) - q[3]) < 1e-6:
                q, ns = q[:3], ns[:3]
            G.poly(kind, q, colour, alpha, normals=ns, want=m)

def profile_normals(prof):
    """For each segment of [(d, v)] (going up, solid behind), the normals (nd, nv) at its two ends,
    smoothed where the turn is gentle."""
    seg = []
    for a, b in zip(prof[:-1], prof[1:]):
        t = np.array([b[0] - a[0], b[1] - a[1]], float)
        t /= max(np.linalg.norm(t), 1e-9)
        seg.append(np.array([t[1], -t[0]]))
    out = []
    for i, n in enumerate(seg):
        ends = []
        for j in (i - 1, i + 1):
            m = n
            if 0 <= j < len(seg) and n @ seg[j] > 0.72:
                m = n + seg[j]
                m = m / np.linalg.norm(m)
            ends.append(m)
        out.append(ends)
    return out

def curve(a, b, bulge, n=5):
    """Points after a up to b on a circular arc (bulge > 0 swells to the right of a->b)."""
    a, b = np.array(a, float), np.array(b, float)
    if abs(bulge) < 1e-6:
        return [tuple(b)]
    th = 4 * math.atan(bulge)
    ch = b - a
    ln = np.linalg.norm(ch)
    r = ln / (2 * math.sin(th / 2))
    right = np.array([ch[1], -ch[0]]) / ln
    c = (a + b) / 2 - right * r * math.cos(th / 2)
    s = a - c
    out = []
    for i in range(1, n + 1):
        t = th * i / n
        out.append((c[0] + s[0] * math.cos(t) - s[1] * math.sin(t), c[1] + s[0] * math.sin(t) + s[1] * math.cos(t)))
    return out

def path_sweep(F, path, prof, colour, kind="Stone", alpha=0.18, wear=None):
    """A moulding round an arch: path [(u, v, ou, ov)] (point, and the way out from the
    opening), profile [(out, d)] from the inside out."""
    c0 = L(colour) if isinstance(colour, tuple) else colour
    pn = []
    for a, b in zip(prof[:-1], prof[1:]):
        t = np.array([b[0] - a[0], b[1] - a[1]], float)
        t /= max(np.linalg.norm(t), 1e-9)
        pn.append((-t[1], t[0]))
    ends = []
    for i, n in enumerate(pn):
        e = []
        for j in (i - 1, i + 1):
            m = np.array(n)
            if 0 <= j < len(pn) and m @ np.array(pn[j]) > 0.72:
                m = m + np.array(pn[j])
            e.append(m)
        ends.append(e)
    for (a, b) in zip(path[:-1], path[1:]):
        for j in range(len(prof) - 1):
            (o0, d0), (o1, d1) = prof[j], prof[j + 1]
            q, ns, cs = [], [], []
            for (P, o, d, e) in ((a, o0, d0, 0), (a, o1, d1, 1), (b, o1, d1, 1), (b, o0, d0, 0)):
                q.append((P[0] + P[2] * o, P[1] + P[3] * o, d))
                m = ends[j][e]
                ns.append((P[2] * m[0], P[3] * m[0], m[1]))
                cs.append(dirty(c0, wear(P[0], P[1])) if wear else c0)
            F.poly(kind, q, cs, alpha, normals=ns)

def arch_path(uc, half, v0, spring, n=24, legs=True):
    out = []
    if legs:
        out += [(uc + half, v0, 1, 0)]
    out += [(uc + half * math.cos(PI * i / n), spring + half * math.sin(PI * i / n), math.cos(PI * i / n), math.sin(PI * i / n)) for i in range(n + 1)]
    if legs:
        out += [(uc - half, v0, -1, 0)]
    return out

def stone(F, poly, kinds, style, colour, stain=None, alpha=0.12, d=0.0):
    """One block: its outline (counter-clockwise [(u, v)]) and what each side meets: 'j' a
    joint (its half of the groove), 'o' an opening (a clean arris), 'c' the building's corner."""
    # drop doubled points
    pts, ks = [], []
    m = len(poly)
    for i in range(m):
        a, b = poly[i], poly[(i + 1) % m]
        if math.hypot(b[0] - a[0], b[1] - a[1]) > 1e-4:
            pts.append(np.array(a, float))
            ks.append(kinds[i])
    m = len(pts)
    if m < 3:
        return
    area = sum(pts[i][0] * pts[(i + 1) % m][1] - pts[(i + 1) % m][0] * pts[i][1] for i in range(m)) / 2
    if area < 1e-3:
        return
    en = []
    for i in range(m):
        t = pts[(i + 1) % m] - pts[i]
        t /= np.linalg.norm(t)
        en.append(np.array([t[1], -t[0]]))
    small = min(1.0, math.sqrt(area) / 0.30)
    rings = []
    for inset, depth, _ in style:
        ring = []
        for i in range(m):
            e1, e2 = en[i - 1], en[i]
            a1, a2 = [{"j": inset * small, "c": -depth, "o": 0.0}[k] for k in (ks[i - 1], ks[i])]
            det = e1[0] * e2[1] - e1[1] * e2[0]
            if abs(det) < 0.12:
                s = e1 + e2
                o = -s * (a1 + a2) / max(1e-6, s @ s)
            else:
                o = np.array([(-a1 * e2[1] + a2 * e1[1]) / det, (-a2 * e1[0] + a1 * e2[0]) / det])
                lim = 2.6 * max(a1, a2)
                if np.linalg.norm(o) > lim > 0:
                    o *= lim / np.linalg.norm(o)
            ring.append(pts[i] + o)
        rings.append((ring, depth))
    c = tone(colour)
    uvo = (RNG.uniform(0, 9), RNG.uniform(0, 9))
    shade = [0.40] + [0.74, 0.96, 1.0, 1.0][5 - len(style):] if len(style) == 5 else [0.52, 1.0]

    def col(q, r):
        base = c if stain is None else dirty(c, stain(q[0], q[1]))
        return base * shade[r]
    for r in range(len(rings) - 1):
        (R0, d0), (R1, d1) = rings[r], rings[r + 1]
        for i in range(m):
            if ks[i] == "c":
                continue
            j = (i + 1) % m
            q = [(R0[i][0], R0[i][1], d + d0), (R0[j][0], R0[j][1], d + d0), (R1[j][0], R1[j][1], d + d1), (R1[i][0], R1[i][1], d + d1)]
            if style[r][2] is None or ks[i] == "o":
                ns = None
            else:
                s0, s1 = math.radians(style[r][2]), math.radians(style[r + 1][2])
                n0 = (en[i][0] * math.sin(s0), en[i][1] * math.sin(s0), math.cos(s0))
                n1 = (en[i][0] * math.sin(s1), en[i][1] * math.sin(s1), math.cos(s1))
                ns = [n0, n0, n1, n1]
            cc = [col(R0[i], r), col(R0[j], r), col(R1[j], r + 1), col(R1[i], r + 1)]
            if ks[i] == "o":
                cc = [x * 0.9 for x in (col(R0[i], -1), col(R0[j], -1), col(R1[j], -1), col(R1[i], -1))]
            F.poly("Stone", q, cc, alpha, normals=ns, uvo=uvo)
    R, d1 = rings[-1]
    if m == 4:
        tris = [(0, 1, 2), (0, 2, 3)]
    else:
        tris = tessellate_polygon([[Vector((q[0], q[1], 0)) for q in R]])
    cs = [col(q, -1) for q in R]
    for t in tris:
        F.poly("Stone", [(R[k][0], R[k][1], d + d1) for k in t], [cs[k] for k in t], alpha, want=(0, 0, 1), uvo=uvo)

class Void:
    """An opening the courses stop against: half its width at any height (0 above its top)."""

    def __init__(self, uc, half, z0, z1, kind="j"):
        self.uc, self.half, self.z0, self.z1, self.kind = uc, half, z0, z1, kind

def courses(F, u0, u1, joints, holes, voids, length, style, colour, stain=None, ends=("c", "c"), shift=0.0, pier=3, colours=None):
    """Lays the wall [u0, u1] in courses between the joints, round the holes (u0, u1, v0, v1)
    and the voids, in running bond; the short piers between windows in 3, 2, 3 stones."""
    E = 1e-4
    for r, (za, zb) in enumerate(zip(joints[:-1], joints[1:])):
        c = colour if colours is None or r not in colours else colours[r]
        segs = [dict(a=u0, b=u1, z0=za, z1=zb, ak=ends[0], bk=ends[1], ac=None, bc=None, bot="j", top="j")]
        for s in voids:
            if s.z0 > zb - E or s.z1 < za + E:
                continue
            vs = [za + (zb - za) * i / 8 for i in range(9)]
            hs = [max(0.0, s.half(min(max(v, za + 1e-6), zb - 1e-6))) for v in vs]
            if all(abs(hs[i - 1] - 2 * hs[i] + hs[i + 1]) < 1e-5 for i in range(1, 8)):      # straight
                vs, hs = [za, zb], [hs[0], hs[-1]]
            new = []
            for g in segs:
                if not g["a"] - E < s.uc < g["b"] + E:
                    new.append(g)
                    continue
                left, right = dict(g), dict(g)
                left.update(b=s.uc - max(hs), bk=s.kind, bc=[(s.uc - h, v) for h, v in zip(hs, vs)])
                right.update(a=s.uc + max(hs), ak=s.kind, ac=[(s.uc + h, v) for h, v in zip(hs, vs)])
                new += [left, right]
            segs = new
        for h in holes:
            if h[2] > zb - E or h[3] < za + E:
                continue
            new = []
            for g in segs:
                if h[1] <= g["a"] + E or h[0] >= g["b"] - E or g["z0"] != za or g["z1"] != zb:
                    new.append(g)
                    continue
                if h[0] > g["a"] + E:
                    new.append(dict(g, b=h[0], bk="o", bc=None))
                if h[1] < g["b"] - E:
                    new.append(dict(g, a=h[1], ak="o", ac=None))
                if h[3] < zb - E:
                    new.append(dict(g, a=max(h[0], g["a"]), b=min(h[1], g["b"]), z0=h[3], ak="j", bk="j", ac=None, bc=None, bot="o"))
                if h[2] > za + E:
                    new.append(dict(g, a=max(h[0], g["a"]), b=min(h[1], g["b"]), z1=h[2], ak="j", bk="j", ac=None, bc=None, top="o"))
            segs = new
        for g in segs:
            a, b = g["a"], g["b"]
            wide = b - a
            if g["ac"] is None and g["bc"] is None and wide < 2.75 and g["ak"] == "o" and g["bk"] == "o":
                n = 1 if wide < 0.9 else pier - (r % 2)
                cuts = [a + wide * i / n for i in range(1, n)]
            else:
                k0 = math.floor((a - shift) / length) - 1
                cuts = []
                for k in range(k0, k0 + int(wide / length) + 5):
                    u = shift + (k + 0.5 * (r % 2)) * length
                    if a + 0.36 * length < u < b - 0.36 * length:
                        cuts.append(u)
            us = [a] + cuts + [b]
            for i in range(len(us) - 1):
                l, rr = us[i], us[i + 1]
                lk = g["ak"] if i == 0 else "j"
                rk = g["bk"] if i == len(us) - 2 else "j"
                bottom, top = g["z0"], g["z1"]
                pts, ks = [], []
                if i == 0 and g["ac"]:
                    pl = g["ac"]
                else:
                    pl = [(l, bottom), (l, top)]
                if i == len(us) - 2 and g["bc"]:
                    pr = g["bc"]
                else:
                    pr = [(rr, bottom), (rr, top)]
                pts = [pl[0]] + list(pr) + list(reversed(pl[1:]))
                ks = [g["bot"]] + [rk] * (len(pr) - 1) + [g["top"]] + [lk] * (len(pl) - 1)
                stone(F, pts, ks, style, c, stain)

def reveal(F, u0, u1, v0, v1, d0, d1, colour, wear=0.12, sides="LRTB"):
    """The four faces of a square opening, from d0 back to d1."""
    c = L(colour) if isinstance(colour, tuple) else colour
    a, b = dirty(c, wear) * 0.92, dirty(c, wear + 0.12) * 0.86
    q = {"L": [(u0, v0, d0), (u0, v1, d0), (u0, v1, d1), (u0, v0, d1)], "R": [(u1, v0, d1), (u1, v1, d1), (u1, v1, d0), (u1, v0, d0)],
         "T": [(u0, v1, d1), (u0, v1, d0), (u1, v1, d0), (u1, v1, d1)], "B": [(u0, v0, d0), (u0, v0, d1), (u1, v0, d1), (u1, v0, d0)]}
    want = {"L": (1, 0, 0), "R": (-1, 0, 0), "T": (0, -1, 0), "B": (0, 1, 0)}
    for s in sides:
        F.poly("Stone", q[s], [a if abs(p[2] - d0) < 1e-6 else b for p in q[s]], 0.2, want=want[s])

def is_lit(r):
    return (r * 7.31 + 0.17) % 1.0 >= 0.45

def room(lit=None, style=None):
    """What hangs behind the pane, for the game's Glass: blinds, curtains or the dark room; lit at night or not."""
    lit = RNG.random() < 0.27 if lit is None else lit
    style = style or RNG.choices(("dark", "blind", "curtain"), (62, 26, 12))[0]
    lo, hi = {"dark": (0.79, 0.995), "blind": (0.05, 0.41), "curtain": (0.43, 0.77)}[style]
    for _ in range(200):
        r = RNG.uniform(lo, hi)
        if is_lit(r) == lit:
            return r
    return lo

def pane(F, loops, d, r):
    tip = RNG.uniform(-0.012, 0.012), RNG.uniform(-0.012, 0.012)
    pts = [q for lp in loops for q in lp]
    for t in tessellate_polygon([[Vector((q[0], q[1], 0)) for q in lp] for lp in loops]):
        F.poly("Glass", [(pts[k][0], pts[k][1], d) for k in t], PANE, r, normals=[(tip[0], tip[1], 1)] * 3, want=(0, 0, 1))

def lathe_out(F, u, v, prof, colour, kind="Enamel", seg=12, alpha=0.5):
    """A turned boss standing out of the wall: prof [(r, d)] from the wall out."""
    for (r0, d0), (r1, d1) in zip(prof[:-1], prof[1:]):
        nr, nd = d1 - d0, r0 - r1
        for i in range(seg):
            t0, t1 = 2 * PI * i / seg, 2 * PI * (i + 1) / seg
            q = [(u + r * math.cos(t), v + r * math.sin(t), d) for r, d, t in ((r0, d0, t0), (r0, d0, t1), (r1, d1, t1), (r1, d1, t0))]
            ns = [(nr * math.cos(t), nr * math.sin(t), nd + 1e-6) for t in (t0, t1, t1, t0)]
            if r1 < 1e-6:
                q, ns = q[:3], ns[:3]
            F.poly(kind, q, colour, alpha, normals=ns, want=(nr * math.cos((t0 + t1) / 2), nr * math.sin((t0 + t1) / 2), nd + 1e-6))

_TEXT = {}

def text_shape(s, font):
    """[(triangle of (x, y))], and the size: a line of type set by Blender, cap height 1."""
    if (s, font) not in _TEXT:
        cu = bpy.data.curves.new("t", "FONT")
        for root in ("/System/Library/Fonts/Supplemental/", "/System/Library/Fonts/"):
            if os.path.exists(root + font):
                cu.font = bpy.data.fonts.load(root + font, check_existing=True)
        cu.body = s
        cu.resolution_u = 3
        cu.space_character = 1.12
        o = bpy.data.objects.new("t", cu)
        scene.collection.objects.link(o)
        me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
        me.calc_loop_triangles()
        v = [(q.co.x, q.co.y) for q in me.vertices]
        tris = [[v[i] for i in t.vertices] for t in me.loop_triangles]
        xs, ys = [q[0] for q in v], [q[1] for q in v]
        x0, y0, h = min(xs), 0.0, max(ys)
        tris = [[((x - x0) / h, (y - y0) / h) for x, y in t] for t in tris]
        _TEXT[(s, font)] = tris, (max(xs) - x0) / h
        bpy.data.objects.remove(o)
    return _TEXT[(s, font)]

def letters(F, s, uc, v, cap, d, colour, kind="Enamel", alpha=0.4, font="Times New Roman.ttf", wide=1.0):
    tris, w = text_shape(s, font)
    for t in tris:
        q = [(uc + (x - w / 2) * cap * wide, v + y * cap) for x, y in t]
        F.poly(kind, [(a, b, d(a, b) if callable(d) else d) for a, b in q], colour, alpha, want=(0, 0, 1))

def bumps(X, Y, spots):
    H = np.zeros_like(X)
    for x, y, r, h in spots:
        q = 1 - ((X - x) ** 2 + (Y - y) ** 2) / r ** 2
        H = np.maximum(H, h * np.sqrt(np.clip(q, 0, None)))
    return H

def street_lamp(x, y, along):
    """Downtown's black post with a pair of frosted globes, 5.4 m to their tops."""
    k = (30, 31, 32)
    lathe("Enamel", (x, y), [(0.24, 0.02), (0.24, 0.10), (0.20, 0.14), (0.19, 0.55), (0.21, 0.58), (0.15, 0.66), (0.105, 0.80), (0.10, 1.0), (0.115, 1.03), (0.085, 1.08), (0.060, 4.30), (0.09, 4.33), (0.09, 4.40), (0.05, 4.46), (0.045, 4.62), (0.07, 4.68), (0.0, 4.86)], k, 0.45, 12)
    for i in range(8):
        t = 2 * PI * i / 8
        tube("Enamel", [(x + 0.083 * math.cos(t), y + 0.083 * math.sin(t), 1.1), (x + 0.060 * math.cos(t), y + 0.060 * math.sin(t), 4.28)], 0.010, k, 0.45, 3)
    dx, dy = along
    for s in (-1, 1):
        at = lambda a, z: (x + dx * a * s, y + dy * a * s, z)  # noqa: E731
        tube("Enamel", [at(0.03, 4.36), at(0.20, 4.28), at(0.36, 4.34), at(0.40, 4.52), at(0.40, 4.66)], 0.024, k, 0.45, 5)
        tube("Enamel", [at(0.05 + 0.10 * (1 + math.cos(t)), 4.40 + 0.09 * math.sin(t)) for t in np.linspace(PI, -PI * 0.6, 9)], 0.012, k, 0.45, 4)
        c = at(0.40, 0)[:2]
        lathe("Enamel", c, [(0.03, 4.62), (0.11, 4.70), (0.13, 4.78), (0.11, 4.80)], k, 0.45, 10)
        lathe("Glass", c, [(0.10, 4.80), (0.165, 4.90), (0.19, 5.03), (0.17, 5.16), (0.11, 5.25)], (240, 240, 232), room(True, "curtain"), 12)
        lathe("Enamel", c, [(0.125, 5.24), (0.10, 5.30), (0.035, 5.34), (0.045, 5.38), (0.0, 5.46)], k, 0.45, 10)


# --- Parts made once and set in place ------------------------------------------------------------
def part(make, *a, **k):
    """What make(F, ...) builds on a face at the origin: {kind: arrays}, for put()."""
    global G
    keep, G = G, Geo()
    make(Face((0, 0, 0), (1, 0)), *a, **k)
    out, G = G.arrays(), keep
    return out


BULK = {}


def put(what, F, u, v, d=0.0, s=1.0, tint=1.0, mirror=False):
    """Sets a part on face F with its origin at (u, v, d). Its panes get rooms of their own."""
    M = np.array([[F.U[0], -F.n[0], 0], [F.U[1], -F.n[1], 0], [0, 0, 1.0]])
    o = F.p(u, v, d)
    for kind, (P, N, C, U) in what.items():
        P, N, C = P * s, N, C.copy()
        if mirror:
            P = P * [-1, 1, 1]
            N = N * [-1, 1, 1]
            q = np.arange(len(P)).reshape(-1, 3)[:, [0, 2, 1]].ravel()
            P, N, C, U = P[q], N[q], C[q], U[q]
        if kind == "Glass":
            lit = RNG.random() < LIT
            style = RNG.choices(("dark", "blind", "curtain"), (84, 12, 4))[0]
            for i in range(0, len(C), 6):
                if C[i, 3] == 0.9:                             # (a lantern's glass keeps its own)
                    C[i:i + 6, 3] = room(lit, style)
        else:
            C[:, :3] *= tint
        shift = np.array([o[0] * (1 if abs(F.U[0]) > 0.5 else 0) + o[1], o[2]]) * (GRAIN if kind == "Stone" else 1.0)
        BULK.setdefault(kind, []).append((P @ M.T + o, N @ M.T, C, U + shift % 7.0))


LIT = 0.09
PANE = (178, 196, 206)


def everything():
    """All of it, by material, moved to courthouse.py's frame."""
    out = G.arrays()
    for kind, chunks in BULK.items():
        more = [np.concatenate([c[i] for c in chunks]) for i in range(4)]
        out[kind] = [np.concatenate([a, b]) for a, b in zip(out[kind], more)] if kind in out else more
    for a in out.values():
        a[0] = a[0] + [CH.C, CH.C, 0]
    return out


# --- Faces and plans ----------------------------------------------------------------------------------
ALONG = ((1, 0), (0, 1), (-1, 0), (0, -1))


def front(k, h):
    """Front k at h from the centre, u from its middle."""
    ux, uy = ALONG[k]
    return Face((uy * h, -ux * h, 0), (ux, uy), 100.0 * k + h)


def between(a, b, seed=0.0):
    ln = math.hypot(b[0] - a[0], b[1] - a[1])
    return Face((a[0], a[1], 0), ((b[0] - a[0]) / ln, (b[1] - a[1]) / ln), a[0] * 3.1 + a[1] * 1.7 + 90 + seed), ln


def plan(points):
    """A closed plan from one front's [(u, h)], left to right, turned round the four."""
    return [CH.turn(k, u, h) for k in range(4) for u, h in points]


def square(h):
    return plan([(h, h)])


NOTCHED = plan([(-CH.ARM, CH.H2), (CH.ARM, CH.H2), (CH.ARM, CH.ARM)])
SHAFT = plan([(-CH.BREAK, CH.H7), (-CH.BREAK, CH.H7C), (CH.BREAK, CH.H7C), (CH.BREAK, CH.H7), (CH.H7, CH.H7)])
CROWN = plan([(-CH.BREAK, CH.H7C - CH.RET), (-CH.BREAK, CH.H7C), (CH.BREAK, CH.H7C), (CH.BREAK, CH.H7C - CH.RET)])


def octagon(h, p):
    return plan([(-p, h), (p, h)])


def ring(points, prof, colour, closed=True, step=0.45, wear=0.0, kind="Stone", alpha=0.22, base=0.0, block=1.3, seed=0.0, caps=True):
    """A moulding, profile [(d, z)] going up, run round a plan (anticlockwise from above), mitred."""
    m = len(points)
    segs = m if closed else m - 1
    c0 = L(colour) if isinstance(colour, tuple) else colour
    pn = profile_normals(prof)
    ns = []
    for i in range(segs):
        a, b = points[i], points[(i + 1) % m]
        ln = math.hypot(b[0] - a[0], b[1] - a[1])
        ns.append(np.array([(b[1] - a[1]) / ln, -(b[0] - a[0]) / ln]))
    mit = []
    for i in range(m):
        if not closed and i in (0, m - 1):
            mit.append(ns[0] if i == 0 else ns[-1])
        else:
            p, q = ns[i - 1], ns[i % segs]
            mit.append((p + q) / (1 + p @ q))
    for i in range(segs):
        a, b = np.array(points[i]), np.array(points[(i + 1) % m])
        ln = np.linalg.norm(b - a)
        n = max(1, int(round(ln / step)))
        s0 = seed + i * 37.0
        nn = ns[i]
        ends = [np.array([a + mit[i] * d for d, _ in prof]), np.array([b + mit[(i + 1) % m] * d for d, _ in prof])]

        def at(t, j):
            q = ends[0][j] * (1 - t) + ends[1][j] * t
            return np.array([q[0], q[1], prof[j][1]])

        def col(t, j):
            u = t * ln + s0
            f = base + (wear * streak(u) * (0.45 + 0.55 * vn(u * 7 + prof[j][1] * 3)) if wear else 0)
            return dirty(c0, f)
        C = [[col(x / n, j) for j in range(len(prof))] for x in range(n + 1)]
        for x in range(n):
            t = 1.0 + 0.06 * (vn(math.floor((x + 0.5) / n * ln / block) * 3.7 + s0) - 0.5)
            for j in range(len(prof) - 1):
                (na, za), (nb, zb) = pn[j]
                va, vb = np.array([nn[0] * na, nn[1] * na, za]), np.array([nn[0] * nb, nn[1] * nb, zb])
                G.poly(kind, [at(x / n, j), at((x + 1) / n, j), at((x + 1) / n, j + 1), at(x / n, j + 1)],
                       [C[x][j] * t, C[x + 1][j] * t, C[x + 1][j + 1] * t, C[x][j + 1] * t], alpha, normals=[va, va, vb, vb], want=va + vb)
    if not closed and caps:
        for e, s in ((0, -1), (-1, 1)):
            p, n2 = points[e], ns[e]
            tang = np.array([-n2[1], n2[0], 0]) * s
            back = min(d for d, _ in prof)
            loop = [(d, z) for d, z in prof] + [(back, prof[-1][1]), (back, prof[0][1])]
            for t in tessellate_polygon([[Vector((d, z, 0)) for d, z in loop]]):
                G.poly(kind, [(p[0] + n2[0] * loop[q][0], p[1] + n2[1] * loop[q][0], loop[q][1]) for q in t], c0, alpha, want=tang)


def deck(points, z, colour, kind="Stucco", alpha=0.5, cell=None):
    """A flat roof over a plan."""
    for t in tessellate_polygon([[Vector((p[0], p[1], 0)) for p in points]]):
        G.poly(kind, [(points[i][0], points[i][1], z) for i in t], colour, alpha, want=(0, 0, 1))


def seal(points, z0, z1, colour, closed=True):
    """Closes the joints that two walls leave where they meet in a corner, or daylight shows through."""
    m = len(points)
    for i in range(m) if closed else range(1, m - 1):
        a, p, b = (np.array(points[j % m], float) for j in (i - 1, i, i + 1))
        n = [np.array([(q[1] - o[1]), -(q[0] - o[0])]) / np.hypot(*(q - o)) for o, q in ((a, p), (p, b))]
        q = [p - k * 0.015 for k in n]
        if np.hypot(*(q[1] - q[0])) > 1e-4:
            G.poly("Stone", [(*q[0], z0), (*q[1], z0), (*q[1], z1), (*q[0], z1)], L(colour) * 0.8, 0.2, want=(*(n[0] + n[1]), 0))


def joints(keys, target):
    """Courses between the levels that must be joints."""
    out = [keys[0]]
    for a, b in zip(keys[:-1], keys[1:]):
        n = max(1, int(round((b - a) / target)))
        out += [a + (b - a) * (i + 1) / n for i in range(n)]
    return out


FINE = [(0.0, -0.016, None), (0.008, 0.0, None)]


def weather(F, tops, foot=None, much=0.30):
    """Runs of dirt under the ledges at `tops`, and a grey foot."""
    def f(u, v):
        s = streak(u + F.seed)
        q = 0.03 + 0.05 * vn((u + F.seed) * 0.7 + v * 0.9)
        for t, reach in tops:
            if v <= t + 0.01:
                q += much * s * max(0.0, 1 - (t - v) / reach) ** 1.6
        if foot is not None and v < foot + 1.2:
            q += 0.16 * (1 - (v - foot) / 1.2)
        return q
    return f


def lips(F, u0, u1, z0, z1, colour):
    """Closes the joints along a wall's top and foot, which would show daylight under a ledge."""
    for z, w in ((z1, -1), (z0, 1)):
        F.poly("Stone", [(u0, z, -0.2), (u1, z, -0.2), (u1, z, 0.0), (u0, z, 0.0)], L(colour) * 0.8, 0.2, want=(0, w, 0))


def wall(F, u0, u1, keys, target, holes=(), ends=("c", "c"), length=1.15, colour=None, tops=(), foot=None, depth=0.42, much=0.30, shift=0.0, sides="LRTB"):
    courses(F, u0, u1, joints(keys, target), list(holes), [], length, FINE, colour or CH.TERRA, weather(F, tops, foot, much), ends, shift=shift)
    lips(F, u0, u1, keys[0], keys[-1], colour or CH.TERRA)
    for h in holes:
        if depth:
            reveal(F, *h[:4], 0.0, -depth, colour or CH.TERRA, sides=sides)


# --- Windows: steel casements between cream mullions -----------------------------------------------------------
def casement(F, w, h, lights=2, cols=2, rows=4, transom=None, mull=0.11, edge=0.055, lattice=False):
    """In an opening w by h, foot at v = 0, glass a little behind d = 0. lights: how many side by side, or
    their widths; transom: the height of the bar with a row of panes over it."""
    fc, sc = CH.FRAME, CH.SASH
    ws = lights if isinstance(lights, (list, tuple)) else [1.0] * lights
    F.bar("Enamel", -w / 2, -w / 2 + edge, 0, h, -0.09, 0, fc, 0.55, "FR")
    F.bar("Enamel", w / 2 - edge, w / 2, 0, h, -0.09, 0, fc, 0.55, "FL")
    F.bar("Enamel", -w / 2, w / 2, 0, edge, -0.09, 0.012, fc, 0.55, "FT")
    F.bar("Enamel", -w / 2, w / 2, h - edge, h, -0.09, 0, fc, 0.55, "FB")
    free = w - 2 * edge - mull * (len(ws) - 1)
    a = -w / 2 + edge
    for i, q in enumerate(ws):
        b = a + free * q / sum(ws)
        if i:
            F.bar("Enamel", a - mull, a, edge, h - edge, -0.09, 0.02, fc, 0.55, "FLR")
        parts = [(edge, h - edge, rows)] if transom is None else [(edge, transom - mull / 2, rows), (transom + mull / 2, h - edge, 1)]
        if transom is not None:
            F.bar("Enamel", a, b, transom - mull / 2, transom + mull / 2, -0.09, 0.012, fc, 0.55, "FTB")
        for z0, z1, rr in parts:
            s = 0.026
            for x0, x1, y0, y1, f in ((a, a + s, z0, z1, "FR"), (b - s, b, z0, z1, "FL"), (a, b, z0, z0 + s, "FT"), (a, b, z1 - s, z1, "FB")):
                F.bar("Enamel", x0, x1, y0, y1, -0.075, -0.045, sc, 0.45, f)
            n = cols[i] if isinstance(cols, (list, tuple)) else cols
            for c in range(1, n):
                x = a + (b - a) * c / n
                F.bar("Enamel", x - 0.011, x + 0.011, z0 + s, z1 - s, -0.075, -0.048, sc, 0.45, "FLR")
            for r in range(1, rr):
                y = z0 + (z1 - z0) * r / rr
                F.bar("Enamel", a + s, b - s, y - 0.011, y + 0.011, -0.075, -0.046, sc, 0.45, "FTB")
            tip = RNG.uniform(-0.01, 0.01), RNG.uniform(-0.01, 0.01)
            F.poly("Glass", [(a, z0, -0.07), (b, z0, -0.07), (b, z1, -0.07), (a, z1, -0.07)], PANE, 0.9, normals=[(tip[0], tip[1], 1)] * 4)
        a = b + mull


def lattice(F, w, h):
    """The pierced stone transoms of the second base's north and south fronts: a criss-cross in a frame."""
    c = CH.TERRA
    F.flat("Enamel", -w / 2, w / 2, 0, h, -0.16, (30, 31, 32), 0.6)
    n = 4
    p = w / n
    for i in range(n):
        x = -w / 2 + p * i
        for a, b in (((x, 0), (x + p, h)), ((x, h), (x + p, 0))):
            F.tube("Stucco", [(a[0], a[1], -0.05), (b[0], b[1], -0.05)], 0.035, c, 0.2, 5)
        F.bar("Stucco", x + p / 2 - 0.08, x + p / 2 + 0.08, h / 2 - 0.08, h / 2 + 0.08, -0.12, 0.0, c, 0.2, "FLRTB")
    for y in (0.0, h - 0.05):
        F.bar("Stucco", -w / 2, w / 2, y, y + 0.05, -0.12, -0.02, c, 0.2, "FTB")


# --- Columns -----------------------------------------------------------------------------------------------------
def fluted(F, z0, z1, r0, r1, flutes, drums, colour, a0=0.0, a1=2 * PI, cut=0.060, seg=6, fillet=0.0, swell=0.012):
    """A fluted shaft about (0, d = 0), entasis and all, in drums with fine joints."""
    n = flutes * seg
    th = np.array([a0 + (a1 - a0) * i / n for i in range(n + 1)])
    t = (np.arange(n + 1) % seg) / seg
    e = np.clip((np.abs(t - 0.5) * 2), 0, 1 - fillet) / (1 - fillet) if fillet else np.abs(t - 0.5) * 2
    dip = np.sqrt(np.clip(1 - e ** 2, 0, 1))
    zs = []
    for i in range(drums):
        a, b = z0 + (z1 - z0) * i / drums, z0 + (z1 - z0) * (i + 1) / drums
        zs += [(a + 0.007, i), (b - 0.007, i)]
    rad = lambda z: r0 + (r1 - r0) * (z - z0) / (z1 - z0) + swell * math.sin(PI * (z - z0) / (z1 - z0))  # noqa: E731
    tones = [tone(colour, 0.045, 0.012) for _ in range(drums)]

    def row(z, k=1.0):
        r = rad(z) * k
        q = r * (1 - cut * 1.6 * dip)
        return [(float(q[i] * math.sin(th[i])), z, float(q[i] * math.cos(th[i]))) for i in range(n + 1)]
    # the flutes' own normals, the arrises kept sharp
    shade = 1 - 0.16 * dip
    for i in range(len(zs) - 1):
        (za, ia), (zb, ib) = zs[i], zs[i + 1]
        gap = ia != ib
        A, B = row(za, 0.988 if gap else 1), row(zb, 0.988 if gap else 1)
        c = tones[ia]
        for j in range(n):
            k = j + 1
            nrm = []
            for q, side in ((j, 1), (k, -1)):
                x = q % seg
                w = th[q] + 0.65 * ((1 - 2 * x / seg) if x else side)
                nrm.append((math.sin(w), 0, math.cos(w)))
            f = 0.72 if gap else 1.0
            foot = 0.90 if za < z0 + 0.4 else 1.0
            F.poly("Stone", [A[j], A[k], B[k], B[j]], [c * shade[j] * f * foot, c * shade[k] * f * foot, c * shade[k] * f, c * shade[j] * f], 0.2,
                   normals=[nrm[0], nrm[1], nrm[1], nrm[0]], want=(math.sin((th[j] + th[k]) / 2), 0, math.cos((th[j] + th[k]) / 2)))


def spin(F, prof, colour, seg=24, a0=0.0, a1=2 * PI, kind="Stone", alpha=0.2):
    """A turned moulding about the upright axis at (0, d = 0): prof [(r, v)] upward."""
    pn = profile_normals(prof)
    for j in range(len(prof) - 1):
        for i in range(seg):
            t0, t1 = a0 + (a1 - a0) * i / seg, a0 + (a1 - a0) * (i + 1) / seg
            q, ns = [], []
            for t, k, e in ((t0, j, 0), (t1, j, 0), (t1, j + 1, 1), (t0, j + 1, 1)):
                q.append((prof[k][0] * math.sin(t), prof[k][1], prof[k][0] * math.cos(t)))
                ns.append((pn[j][e][0] * math.sin(t), pn[j][e][1], pn[j][e][0] * math.cos(t)))
            if prof[j][0] < 1e-6:
                q, ns = [q[0], q[2], q[3]], [ns[0], ns[2], ns[3]]
            elif prof[j + 1][0] < 1e-6:
                q, ns = q[:3], ns[:3]
            m = [sum(x[i] for x in ns) for i in range(3)]
            F.poly(kind, q, colour, alpha, normals=ns, want=m)


def doric(F, half=False):
    """A colossal Doric column, floor to architrave: 1.42 m thick at the foot, 1.15 at the neck."""
    a0, a1 = (-PI * 0.62, PI * 0.62) if half else (0, 2 * PI)
    z0, (ze, za, zt) = CH.FLOOR, CH.CAP
    g = CH.GRANITE
    fluted(F, z0, ze - 0.16, 0.71, 0.585, 12 if half else 20, 7, g, a0, a1)
    if not half:                                                 # a solid heart: far off the drums' joints open, and the sun shone through
        spin(F, [(0.61, z0 + 0.01), (0.485, ze + 0.02), (0.485, za + 0.05)], L(g) * 0.8, 16)
    n = 24 if half else 36
    spin(F, [(0.585, ze - 0.16), (0.592, ze - 0.13), (0.575, ze - 0.12), (0.575, ze - 0.02), (0.600, ze - 0.015), (0.600, ze + 0.03), (0.585, ze + 0.035), (0.610, ze + 0.05), (0.610, ze + 0.09)]
         + curve((0.610, ze + 0.09), (0.765, za - 0.06), 0.22, 6) + curve((0.765, za - 0.06), (0.755, za), 0.3, 3), L(g) * 0.97, n, a0, a1)
    s = 0.785
    F.bar("Stone", -s, s, za, zt, -s, s, L(g), 0.2, "FLRKB")


def slender(F):
    """The second base's engaged column: a moulded base, a fluted shaft, a bell of upright leaves."""
    a0, a1 = -PI * 0.60, PI * 0.60
    c = CH.TERRA
    z0, zc, zt = CH.DECK1, CH.CAP2[0], CH.CAP2[1]
    F.bar("Stone", -0.70, 0.70, z0, z0 + 0.42, -0.5, 0.70, L(c), 0.2, "FLRT")
    spin(F, [(0.68, z0 + 0.42)] + curve((0.68, z0 + 0.42), (0.62, z0 + 0.60), 0.6, 5) + curve((0.60, z0 + 0.62), (0.58, z0 + 0.70), -0.4, 3) + curve((0.60, z0 + 0.71), (0.55, z0 + 0.82), 0.6, 4) + [(0.53, z0 + 0.86)], L(c), 24, a0, a1)
    fluted(F, z0 + 0.86, zc - 0.05, 0.515, 0.445, 14, 7, c, a0, a1, cut=0.075, seg=6, fillet=0.22)
    spin(F, [(0.45, zc - 0.05), (0.49, zc - 0.03), (0.49, zc + 0.02), (0.44, zc + 0.03), (0.44, zc + 0.25)] + curve((0.44, zc + 0.25), (0.62, zt - 0.14), -0.18, 6) + [(0.60, zt - 0.13)], L(c) * 0.94, 24, a0, a1)
    for lv, (n, z, h, r) in enumerate(((9, zc + 0.03, 0.46, 0.455), (9, zc + 0.10, 0.72, 0.475))):
        for i in range(n):
            t = a0 + (a1 - a0) * (i + 0.5 * (lv + 1) - 0.25 * lv) / n
            leaf(F, t, z, h, r, 0.13, c)
    s = 0.63
    F.bar("Stone", -s, s, zt - 0.14, zt, -0.5, s, L(c), 0.2, "FLRTB")


def leaf(F, t, z, h, r, w, c):
    """One upright leaf on a capital's bell, its tip curling out."""
    pts = []
    for i in range(6):
        q = i / 5
        out = r + 0.02 + 0.10 * q ** 2.4 + (0.05 if i == 5 else 0)
        zz = z + h * (q if i < 5 else 0.93)
        half = w * (0.75 + 0.5 * math.sin(PI * min(q * 0.9 + 0.1, 1))) * (0.35 if i == 5 else 1)
        pts.append((out, zz, half))
    for (o0, z0, w0), (o1, z1, w1) in zip(pts[:-1], pts[1:]):
        for s in (-1, 1):
            q = []
            for o, zz, k in ((o0, z0, 0), (o0, z0, s * w0), (o1, z1, s * w1), (o1, z1, 0)):
                lift = 0.022 if k == 0 else -0.02
                q.append(((o + lift) * math.sin(t) + k * math.cos(t), zz, (o + lift) * math.cos(t) - k * math.sin(t)))
            F.poly("Stone", q, [L(c) * (1.0 if k == 0 else 0.80) for k in (0, 1, 1, 0)], 0.2, want=(math.sin(t), -0.1, math.cos(t)))


# --- Carving -------------------------------------------------------------------------------------------------------
def coil(X, Y, cx, cy, r0, turns, start, hand, thick, high):
    """The height of a scroll's stem winding in to its eye."""
    H = np.zeros_like(X)
    R = np.hypot(X - cx, Y - cy)
    A = np.arctan2(Y - cy, X - cx) * hand
    for k in range(int(turns) + 2):
        a = (A - start) % (2 * PI) + 2 * PI * k
        ok = a <= 2 * PI * turns
        r = r0 * (1 - 0.80 * a / (2 * PI * turns))
        w = thick * (1 - 0.55 * a / (2 * PI * turns))
        H = np.maximum(H, np.where(ok, high * np.sqrt(np.clip(1 - ((R - r) / w) ** 2, 0, None)), 0))
    return H


def rosette(X, Y, cx, cy, r, high, petals=8):
    R, A = np.hypot(X - cx, Y - cy) / r, np.arctan2(Y - cy, X - cx)
    f = 0.80 + 0.20 * np.abs(np.cos(petals / 2 * A))
    return high * np.where(R < f, 0.35 + 0.65 * np.sin(np.clip(R / f, 0, 1) * PI) ** 0.8, 0) + high * 0.9 * np.sqrt(np.clip(1 - (R / 0.24) ** 2, 0, None))


def plaque(F, w, h, double):
    """The shaft's panels at the ninth and nineteenth floors: a framed field with rosettes in scrolls."""
    c = CH.TERRA
    for a, b, d in ((0.0, 0.07, 0.05), (0.07, 0.12, 0.02)):
        x, y = w / 2 - a, h / 2 - a
        i, j = w / 2 - b, h / 2 - b
        for q in ([(-x, -y), (x, -y), (i, -j), (-i, -j)], [(x, -y), (x, y), (i, j), (i, -j)], [(x, y), (-x, y), (-i, j), (i, j)], [(-x, y), (-x, -y), (-i, -j), (-i, j)]):
            F.poly("Stone", [(q[0][0], q[0][1], d), (q[1][0], q[1][1], d), (q[2][0], q[2][1], d - 0.035), (q[3][0], q[3][1], d - 0.035)], L(c), 0.2, want=(0, 0, 1))
    F.bar("Stone", -w / 2, w / 2, -h / 2, h / 2, 0, 0.05, L(c), 0.2, "LRTB")
    W0, H0 = w - 0.24, h - 0.24

    def height(X, Y):
        x, y = (X - 0.5) * W0, (Y - 0.5) * H0
        Z = np.zeros_like(x)
        for s in ((-1, 1) if double else (0,)):
            cx = s * W0 * 0.235
            xx = np.abs(x) if double else x
            Z = np.maximum(Z, rosette(xx, y, abs(cx), 0.03, 0.27, 0.075))
            Z = np.maximum(Z, coil(xx, y, abs(cx), 0.03, 0.46, 1.15, 2.2, -1, 0.055, 0.06))
        xo = np.abs(x)
        Z = np.maximum(Z, coil(xo, y, W0 * 0.44, H0 * 0.34, 0.15, 1.3, 3.6, 1, 0.045, 0.055))
        Z = np.maximum(Z, coil(xo, y, W0 * 0.40, -H0 * 0.36, 0.14, 1.2, 2.0, -1, 0.045, 0.05))
        for k in range(5):
            Z = np.maximum(Z, 0.045 * np.sqrt(np.clip(1 - ((xo - W0 * (0.33 + 0.03 * k)) / 0.05) ** 2 - ((y - H0 * (0.10 - 0.09 * k)) / 0.07) ** 2, 0, None)))
        return Z
    nu = 46 if double else 26
    F.relief("Stone", -W0 / 2, -H0 / 2, W0, H0, height, nu, 28, -0.02, L(c), 0.2)


def palmette(F):
    """The cornices' upright ornament: a fan of nine lobes over a lion's mask, about 0.75 m tall."""
    c = L(CH.TERRA)
    for i in range(9):
        a = math.radians(-72 + 18 * i)
        ln = 0.47 - 0.10 * abs(i - 4) / 4
        path, rad = [], []
        for j in range(5):
            q = j / 4
            path.append((ln * q * math.sin(a) * (1 + 0.15 * q), 0.27 + ln * q * math.cos(a), 0.03 - 0.05 * q + 0.06 * q ** 4))
            rad.append((0.022, 0.034, 0.046, 0.052, 0.026)[j])
        F.tube("Stone", path, rad, c * (0.97 + 0.03 * (i % 2)), 0.2, 6)
    F.poly("Stone", [(-0.33, 0.2, -0.05), (0.33, 0.2, -0.05), (0.42, 0.48, -0.05), (0.2, 0.74, -0.05), (-0.2, 0.74, -0.05), (-0.42, 0.48, -0.05)], c * 0.7, 0.2, want=(0, 0, 1))
    F.poly("Stone", [(-0.33, 0.2, -0.06), (0.33, 0.2, -0.06), (0.42, 0.48, -0.06), (0.2, 0.74, -0.06), (-0.2, 0.74, -0.06), (-0.42, 0.48, -0.06)], c * 0.8, 0.2, want=(0, 0, -1))

    def mask(X, Y):
        return bumps(X, Y, [(0.5, 0.5, 0.42, 0.15), (0.5, 0.36, 0.20, 0.20), (0.32, 0.62, 0.12, 0.17), (0.68, 0.62, 0.12, 0.17), (0.5, 0.80, 0.22, 0.14), (0.20, 0.45, 0.17, 0.10), (0.80, 0.45, 0.17, 0.10), (0.5, 0.18, 0.15, 0.15)])
    F.relief("Stone", -0.21, -0.12, 0.42, 0.42, mask, 12, 12, 0.02, c, 0.2)


def swag(F, w):
    """A length of the eave's cresting: a festoon of leaves and fruit hung between two discs."""
    c = L(CH.TERRA)
    n = 14
    rnd = random.Random(5)
    path = [(-w / 2 + w * i / n, 0.52 - 0.26 * math.sin(PI * i / n), 0.05 + 0.07 * math.sin(PI * i / n)) for i in range(n + 1)]
    F.tube("Stone", path, [0.07 + 0.075 * math.sin(PI * i / n) for i in range(n + 1)], c * 0.90, 0.2, 7)
    for i in range(1, n):
        for k in range(4):
            a = rnd.uniform(-0.4, 2.3)
            r = 0.06 + 0.075 * math.sin(PI * i / n)
            p = path[i]
            q = (p[0] + rnd.uniform(-0.03, 0.03), p[1] + r * math.cos(a), p[2] + r * math.sin(a))
            lathe_out(F, q[0], q[1], [(0.055, q[2] - 0.03), (0.045, q[2] + 0.03), (0, q[2] + 0.055)], c * rnd.uniform(0.9, 1.06), "Stone", 5, 0.2)
    lathe_out(F, -w / 2, 0.60, [(0.23, -0.10), (0.23, 0.13), (0.20, 0.17), (0.15, 0.15), (0.12, 0.17), (0.0, 0.20)], c, "Stone", 14, 0.2)
    F.bar("Stone", -w / 2, w / 2, 0.0, 0.62, -0.25, -0.06, c * 0.8, 0.2, "FTK")


def tympanum(F, half, rise):
    """The pediment's carving: a roundel, and acanthus scrolls running out to the corners."""
    def height(X, Y):
        x, y = np.abs(X - 0.5) * 2 * half, Y * rise
        Z = np.zeros_like(x)
        r = np.hypot((X - 0.5) * 2 * half, y - 0.42 * rise)
        R = 0.36 * rise
        Z = np.maximum(Z, 0.13 * np.sqrt(np.clip(1 - ((r - R) / 0.09) ** 2, 0, None)))
        Z = np.maximum(Z, np.where(r < R, 0.03 + 0.05 * bumps(X * 2 * half, y, [(half - 0.12, 0.42 * rise, 0.24, 1), (half + 0.16, 0.52 * rise, 0.2, 1), (half + 0.05, 0.28 * rise, 0.22, 1), (half - 0.2, 0.62 * rise, 0.14, 1)]), 0))
        cx, sgn = R + 0.62, 1
        while cx < half * 0.86:
            q = 0.40 * rise * (1 - cx / half) + 0.10
            cy = 0.42 * rise * (1 - cx / half) + 0.10
            Z = np.maximum(Z, coil(x, y, cx, cy, q * 1.15, 1.5, PI if sgn > 0 else 0.5, sgn, 0.24 * q + 0.03, 0.12))
            Z = np.maximum(Z, rosette(x, y, cx, cy, q * 0.42, 0.10, 6))
            for a in range(5):
                t = a * 1.25 + cx
                Z = np.maximum(Z, 0.085 * np.sqrt(np.clip(1 - ((x - cx - 1.25 * q * math.cos(t)) / (0.35 * q)) ** 2 - ((y - cy - 1.1 * q * math.sin(t)) / (0.24 * q)) ** 2, 0, None)))
            cx += 1.95 * q + 0.05
            sgn = -sgn
        return np.where(y < rise * (1 - x / half) * 0.97, Z, 0)
    F.relief("Stone", -half, 0.0, 2 * half, rise, height, 250, 38, 0.0, L(CH.TERRA), 0.2,
             mask=lambda X, Y: Y <= 1 - np.abs(X - 0.5) * 2 + 0.05)


# --- Small repeated things ---------------------------------------------------------------------------------------------
def triglyph(F, w, h, drops=True):
    c = L(CH.GRANITE)
    a = w / 2
    prof = [(-a, 0.03), (-a + 0.10 * w, 0.075), (-a + 0.27 * w, 0.075), (-a + 0.34 * w, 0.025), (-a + 0.41 * w, 0.075), (-a + 0.59 * w, 0.075), (-a + 0.66 * w, 0.025), (-a + 0.73 * w, 0.075), (-a + 0.90 * w, 0.075), (a, 0.03)]
    top = h - 0.10
    for (x0, d0), (x1, d1) in zip(prof[:-1], prof[1:]):
        F.poly("Stone", [(x0, 0, d0), (x1, 0, d1), (x1, top, d1), (x0, top, d0)], [c * (0.82 if d < 0.03 else 1) for d in (d0, d1, d1, d0)], 0.2)
    F.bar("Stone", -a, a, top, h, 0, 0.09, c, 0.2, "FLRTB")
    F.bar("Stone", -a, -a + 0.001, 0, top, 0, 0.03, c, 0.2, "L")
    F.bar("Stone", a - 0.001, a, 0, top, 0, 0.03, c, 0.2, "R")
    if drops:                                                  # the regula and its guttae, under the taenia
        F.bar("Stone", -a, a, -0.155, -0.10, 0, 0.055, c, 0.2, "FLRB")
        for i in range(6):
            x = -a + w * (i + 0.5) / 6
            F.bar("Stone", x - 0.022, x + 0.022, -0.215, -0.155, 0, 0.05, c * 0.95, 0.2, "FLRB")


def baluster(F, h=0.72, c=None):
    c = L(c or CH.TERRA)
    k = h / 0.72
    spin(F, [(0.075, 0.0), (0.075, 0.05 * k), (0.045, 0.08 * k), (0.082, 0.22 * k), (0.078, 0.30 * k), (0.040, 0.50 * k), (0.038, 0.56 * k), (0.062, 0.60 * k), (0.045, 0.63 * k), (0.075, 0.67 * k), (0.075, h)], c, 8)


def balustrade(points, z, h, bays, closed=True, wearing=0.5, seed=0, runs=None):
    """A stone balustrade along a plan: plinth, moulded rail, solid dies and balusters between them.
    bays: roughly how long a run of balusters is."""
    c = CH.TERRA
    rail = h - 0.20
    ring(points, [(0.0, z), (0.0, z + 0.22), (-0.03, z + 0.25), (-0.30, z + 0.25), (-0.33, z + 0.22), (-0.33, z)], c, closed, wear=wearing, seed=seed)
    ring(points, [(-0.31, z + rail), (-0.02, z + rail), (0.05, z + rail + 0.04), (0.05, z + h - 0.05), (0.02, z + h), (-0.35, z + h), (-0.38, z + h - 0.05), (-0.38, z + rail + 0.04), (-0.31, z + rail)], c, closed, wear=wearing, base=0.05, seed=seed)
    m = len(points)
    for i in range(m if closed else m - 1):
        F, ln = between(points[i], points[(i + 1) % m])
        if runs:
            r0, r1 = runs(i, ln)
            for a, b in ((0, r0), (r1, ln)):
                F.bar("Stone", a, b, z + 0.25, z + rail, -0.31, -0.02, tone(c, 0.04), 0.2, "FKLR")
            k = int((r1 - r0) / 0.235)
            for q in range(k):
                put(BALUSTER, F, r0 + (r1 - r0) * (q + 0.5) / k, z + 0.25, -0.165, (rail - 0.25) / 0.72, RNG.uniform(0.94, 1.03))
            continue
        n = max(1, int(round(ln / bays)))
        die = 0.55
        p = (ln - die) / n
        for j in range(n + 1):
            u = p * j
            a, b = (u - 0.0, u + die) if n > 0 else (0, ln)
            if j == 0:
                a = 0
            F.bar("Stone", a, min(b, ln), z + 0.25, z + rail, -0.31, -0.02, tone(c, 0.04), 0.2, "FKLR")
            if j < n:
                k = max(2, int((p - die) / 0.235))
                for q in range(k):
                    put(BALUSTER, F, u + die + (p - die) * (q + 0.5) / k, z + 0.25, -0.165, (rail - 0.25) / 0.72, RNG.uniform(0.94, 1.03))


def pierced(F, w, h):
    """The terrace's cast panels: a square in the crossing of an X, in a frame; seen from both sides."""
    c = L(CH.CONC)
    a, t = w / 2, 0.085
    d0, d1 = -0.07, 0.07
    F.bar("Stucco", -a, a, 0, t, d0, d1, c, 0.35, "FKT")
    F.bar("Stucco", -a, a, h - t, h, d0, d1, c, 0.35, "FKB")
    F.bar("Stucco", -a, -a + t, t, h - t, d0, d1, c, 0.35, "FKR")
    F.bar("Stucco", a - t, a, t, h - t, d0, d1, c, 0.35, "FKL")
    m = h / 2
    b = 0.115
    k = 0.055
    for sx in (-1, 1):
        for sy in (-1, 1):
            x0, y0, x1, y1 = sx * b * 0.8, m + sy * b * 0.8, sx * (a - t), m + sy * (m - t)
            ln = math.hypot(x1 - x0, y1 - y0)
            nx, ny = -(y1 - y0) / ln * k, (x1 - x0) / ln * k
            q = [(x0 + nx, y0 + ny), (x0 - nx, y0 - ny), (x1 - nx, y1 - ny), (x1 + nx, y1 + ny)]
            F.poly("Stucco", [(*p, d1 - 0.01) for p in q], c * 0.97, 0.35, want=(0, 0, 1))
            F.poly("Stucco", [(*p, d0 + 0.01) for p in q], c * 0.97, 0.35, want=(0, 0, -1))
            for (p0, p1, s) in ((q[0], q[3], 1), (q[1], q[2], -1)):
                F.poly("Stucco", [(*p0, d0), (*p1, d0), (*p1, d1), (*p0, d1)], c * 0.84, 0.35, want=(nx * s, ny * s, 0))
    for s in (-1, 1):                                          # and half squares at the ends
        F.bar("Stucco", s * (a - t) - (0.07 if s > 0 else 0), s * (a - t) + (0.07 if s < 0 else 0), m - 0.09, m + 0.09, d0, d1, c, 0.35, "FKLRTB")
    F.bar("Stucco", -b, b, m - b, m + b, d0 - 0.01, d1 + 0.01, c, 0.35, "FKLRTB")
    F.bar("Stucco", -b * 0.45, b * 0.45, m - b * 0.45, m + b * 0.45, d0 - 0.03, d1 + 0.03, c, 0.35, "FKLRTB")


def fence(a, b, z, h=0.98, post=0.42, ends=(True, True), slope=0.0):
    """The terrace's balustrade from a to b (plan points), pierced panels between plain posts."""
    F, ln = between(a, b)
    c = CH.CONC
    n = max(1, int(round(ln / 1.95)))
    p = ln / n
    for i in range(n):
        zz = z + slope * (i + 0.5) / n
        put(PIERCED, F, p * (i + 0.5), zz + 0.12, -0.14, 1.0, RNG.uniform(0.93, 1.04))
        for s in (0, 1):                                       # what is left either side of the panel
            u0, u1 = (p * i, p * (i + 0.5) - 0.76) if s == 0 else (p * (i + 0.5) + 0.76, p * (i + 1))
            F.bar("Stucco", u0, u1, zz, zz + h - 0.14, -0.23, -0.05, tone(c, 0.04), 0.35, "FKLR")
        F.bar("Stucco", p * (i + 0.5) - 0.76, p * (i + 0.5) + 0.76, zz, zz + 0.12, -0.21, -0.07, tone(c, 0.04), 0.4, "FK")
    for i in range(n):
        z0 = z + slope * (i + 0.5) / n
        cc = tone(c, 0.03)
        F.bar("Stucco", p * i, p * (i + 1), z0 + h - 0.14, z0 + h, -0.29, 0.01, cc * 0.98, 0.45, "FKTBLR")


# --- The base -----------------------------------------------------------------------------------------------------------
def fluting_anta(F, u0, u1, z0, out, proud=0.09, deep=0.6, inner=None):
    """A plain pilaster with the columns' cap."""
    ze, za, zt = CH.CAP
    g = CH.GRANITE
    P = Face(F.p(0, 0, proud), F.U[:2], F.seed + 3)
    courses(P, u0, u1, joints([z0, ze - 0.12], 0.62), [], [], 3.0, FINE, g, weather(P, [(ze, 3)], z0, 0.2), ("c", "c"))
    lips(P, u0, u1, z0, ze - 0.12, g)
    for s, u in (("L", u0), ("R", u1)):
        F.bar("Stone", u - 0.0005, u + 0.0005, z0, ze - 0.12, -0.02, proud, L(g) * 0.97, 0.2, s)
    prof = [(0.0, ze - 0.12), (0.02, ze - 0.10), (0.0, ze - 0.08), (0.0, ze + 0.02), (0.03, ze + 0.04), (0.03, ze + 0.09)] + curve((0.03, ze + 0.09), (0.115, za - 0.05), 0.22, 4) + [(0.10, za), (0.14, za), (0.14, zt)]
    a, b, c, d = F.p(u0, 0, -0.05)[:2], F.p(u0, 0, proud)[:2], F.p(u1, 0, proud)[:2], F.p(u1, 0, -0.05)[:2]
    ring([a, b, c, d], prof, L(g), False, step=1.0, caps=False)


def big_windows(F, cs, w1, w2, d, lights=2, skip2=()):
    """The main storeys' windows on a face, glass d behind it: the tall ones with a transom."""
    for u in cs:
        put(W1[w1], F, u, CH.WIN1[0], -d)
        if u not in skip2:
            put(W2[w2], F, u, CH.WIN2[0], -d)


def base():
    g = CH.GRANITE
    z0 = CH.FLOOR
    f1, f2 = CH.WIN1, CH.WIN2
    zt = CH.CAP[2]
    for k in range(4):
        F = front(k, CH.H1)
        # below the main floor: the granite foot, stepping out, with the basement's vents
        foot = joints([CH.TERRACE - 0.02, z0 - 0.22], 0.55)
        P = Face(F.p(0, 0, 0.16), F.U[:2], F.seed + 9)
        for a, b, e in ((-CH.H1, -ANT, ("c", "j")), (ANT, CH.H1, ("j", "c"))) if k in (0, 2) else ((-CH.H1, CH.H1, ("c", "c")),):
            vents = [(s * u - 0.42, s * u + 0.42, 1.85, 2.35) for s in (-1, 1) for u in (CH.CORNER_WINS if k in (0, 2) else (*CH.CORNER_WINS, 13.6, 9.1)) if a < s * u < b]
            courses(P, a, b, foot, vents, [], 1.6, FINE, g, weather(P, [(z0, 1.2)], CH.TERRACE, 0.35), e)
            for q in vents:
                reveal(P, *q, 0, -0.12, g)
                P.flat("Enamel", *q, -0.12, (34, 33, 31), 0.6)
                for j in range(9):
                    x = q[0] + 0.84 * (j + 0.5) / 9
                    P.bar("Enamel", x - 0.012, x + 0.012, q[2], q[3], -0.10, -0.06, (70, 68, 62), 0.6, "FLR")
        # the corner walls
        for s in (-1, 1):
            a, b = sorted((s * (CH.ANTA[1] - 0.02), s * CH.H1))
            holes = [(s * u - 0.81, s * u + 0.81, *w) for u in CH.CORNER_WINS for w in (f1, f2)]
            wall(F, a, b, [z0, *f1, *f2, zt], 0.58, holes, ("c", "j") if s < 0 else ("j", "c"), 1.35, g, [(zt, 1.2), (f2[0], 1.4), (f1[0], 1.0)], z0)
            big_windows(F, [s * u for u in CH.CORNER_WINS], "small", "small", 0.42)
            for u in CH.CORNER_WINS:                             # sills
                for z in (f1[0], f2[0]):
                    F.bar("Stone", s * u - 0.86, s * u + 0.86, z - 0.13, z, -0.02, 0.05, tone(g), 0.2, "FLRTB")
            fluting_anta(F, *sorted((s * CH.ANTA[0], s * CH.ANTA[1])), z0, 0)
        # the entablature's plain face over the colonnade is ring()ed below; the bays:
        (porch if k in (0, 2) else bays)(k, F)
        n = 15
        for i in range(-n, n + 1):
            put(TRIGLYPH, F, i * CH.BAY / 4, CH.ARCH + 0.08, 0.0, tint=RNG.uniform(0.95, 1.03))
        n = int(2 * CH.H1 / 0.235)                                # the cornice's fine blocks
        for i in range(n):
            u = -CH.H1 + 2 * CH.H1 * (i + 0.5) / n
            F.bar("Stone", u - 0.065, u + 0.065, CH.CORN[0] - 0.075, CH.CORN[0] + 0.02, 0.0, 0.135, L(g), 0.2, "FLRB")
        # the third storey
        third = [s * u for u in CH.W3 for s in ((1,) if u == 0 else (-1, 1))]
        wall(F, -CH.H1, CH.H1, [CH.CORN[1] - 0.05, *CH.WIN3, CH.STRING[0]], 0.56, [(u - 0.84, u + 0.84, *CH.WIN3) for u in third], length=1.2, colour=g, tops=[(CH.STRING[0], 1.3)], foot=CH.CORN[1])
        for u in third:
            put(W3P, F, u, CH.WIN3[0], -0.42)
        wall(F, -CH.H1, CH.H1, [CH.STRING[1] - 0.02, CH.COPING[0] + 0.02], 0.3, (), length=1.4, colour=g, tops=[(CH.COPING[0], 0.6)], depth=0)
        wall(F, -CH.H1 + 0.02, CH.H1 - 0.02, [CH.COPING[0], CH.COPING[1] - 0.10], 0.5, (), length=1.4, colour=g, tops=[(CH.COPING[1], 1.0)], depth=0, much=0.45)
        F.poly("Stone", [(-CH.H1 + 0.03, CH.STRING[0] - 0.10, -0.03), (CH.H1 - 0.03, CH.STRING[0] - 0.10, -0.03), (CH.H1 - 0.03, CH.STRING[1] + 0.20, -0.03), (-CH.H1 + 0.03, CH.STRING[1] + 0.20, -0.03)],
               L(g) * 0.8, 0.2, want=(0, 0, 1))                   # behind the string course: its seams open far off, and the sun comes in
        for u in [x + 2.3 for x in (-18.4, -9.2, 0, 9.2, 13.8)]:  # the scuppers' little hoods
            F.bar("Enamel", u - 0.09, u + 0.09, CH.STRING[0] - 0.28, CH.STRING[0] - 0.06, 0.0, 0.10, (72, 68, 62), 0.7, "FLRTB")
    sq = square(CH.H1)
    a, f, c0, c1 = CH.ARCH, CH.FRIEZE, *CH.CORN
    ring(sq, [(0.16, z0 - 0.22), (0.16, z0 - 0.10), (0.10, z0 - 0.02), (0.0, z0 + 0.02)], g, wear=0.4)
    ring(sq, [(-0.62, zt), (0.0, zt), (0.0, zt + 0.30), (0.018, zt + 0.31), (0.018, a - 0.02), (0.07, a), (0.07, a + 0.08), (0.0, a + 0.082), (0.0, f), (0.03, f + 0.02), (0.05, f + 0.09), (0.05, f + 0.12), (0.02, c0)], g, wear=0.5, step=0.4)
    ring(sq, [(0.02, c0), (0.42, c0 + 0.03), (0.42, c0 + 0.0), (0.46, c0), (0.46, c0 + 0.17), (0.48, c0 + 0.19)] + curve((0.48, c0 + 0.19), (0.62, c0 + 0.36), -0.25, 4) + [(0.63, c0 + 0.37), (0.63, c0 + 0.41), (0.30, c1 - 0.02), (0.0, c1)], g, wear=0.75, step=0.3)
    s0, s1 = CH.STRING
    ring(sq, [(0.0, s0), (0.03, s0 + 0.01), (0.09, s0 + 0.10), (0.09, s0 + 0.16), (0.02, s1)], g, wear=0.6)
    p0, p1 = CH.COPING
    ring(sq, [(0.0, p0 - 0.02), (0.05, p0), (0.05, p0 + 0.05), (-0.02, p0 + 0.09)], g, wear=0.5)
    ring(sq, [(-0.02, p1 - 0.10), (0.05, p1 - 0.08), (0.05, p1 - 0.01), (0.03, p1), (-0.50, p1), (-0.52, p1 - 0.02), (-0.52, CH.DECK1 - 0.05)], g, wear=0.7, step=0.35)
    deck(square(CH.H1 - 0.5), CH.DECK1, (150, 146, 138))


ANT = CH.ANTA[1] + 0.35
HOOD = 0.0


def bays(k, F):
    """East and west: seven bays of windows between engaged columns."""
    g, z0, zt = CH.GRANITE, CH.FLOOR, CH.CAP[2]
    f1, f2 = CH.WIN1, CH.WIN2
    back = 0.98
    B = Face(F.p(0, 0, -back), F.U[:2], F.seed + 5)
    a = CH.ANTA[0] + 0.02
    cs = [i * CH.BAY for i in range(-3, 4)]
    w = 1.16
    filled = (0.0,) if k == 3 else ()
    holes = [(u - w, u + w, *f1) for u in cs] + [(u - w, u + w, *f2) for u in cs if u not in filled]
    wall(B, -a, a, [z0, *f1, *f2, zt], 0.58, holes, ("j", "j"), 1.35, g, [(zt, 1.2), (f2[0], 1.2), (f1[0], 0.9)], z0, depth=0.32)
    for u in cs:
        put(W1["big"], B, u, f1[0], -0.30)
        if u not in filled:
            put(W2["big"], B, u, f2[0], -0.30)
        else:
            B.bar("Stone", u - 1.05, u + 1.05, f2[0], f2[0] + 0.06, 0, 0.03, tone(g), 0.2, "FLRTB")
        for z, h in ((f1[0], 0.16), (f2[0], 0.13)):
            B.bar("Stone", u - w - 0.08, u + w + 0.08, z - h, z, -0.02, 0.06, tone(g), 0.2, "FLRTB")
        B.bar("Stone", u - w - 0.02, u + w + 0.02, 8.42, 9.02, 0.0, 0.035, tone(g), 0.2, "FLRTB")      # the panel between
    for s in (-1, 1):                                            # the antae's inner sides
        F.poly("Stone", [(s * a, z0, 0.05), (s * a, z0, -back), (s * a, zt, -back), (s * a, zt, 0.05)], L(g) * 0.95, 0.2, want=(-s, 0, 0))
    F.poly("Stone", [(-a, z0, -back), (a, z0, -back), (a, z0, 0.02), (-a, z0, 0.02)], L(CH.STEP), 0.3, want=(0, 1, 0))
    F.poly("Fabric", [(-a, zt, -back - 0.06), (a, zt, -back - 0.06), (a, zt, 0.0), (-a, zt, 0.0)], SHADE, 0.3, want=(0, -1, 0))
    for s in (-1, 1):
        w = [F.p(s * a, 0, 0.05)[:2], F.p(s * a, 0, -back)[:2], F.p(0, 0, -back)[:2]]
        seal(w if s < 0 else w[::-1], z0, zt, g, False)
    for i in range(6):
        put(DORIC_HALF, F, (i - 2.5) * CH.BAY, 0, -0.71, tint=RNG.uniform(0.96, 1.03))


SHADE = (124, 119, 110)                                           # soffits, which only the Fabric's own glow lights in the game


def lantern(F):
    """A bronze wall lantern: a scrolled bracket, a purple glass, an iron crown; its wall at d = 0."""
    b = CH.DARKBRONZE
    F.bar("Enamel", -0.09, 0.09, -0.55, 0.05, 0.0, 0.03, b, 0.55, "FLRTB")
    F.tube("Enamel", [(0, -0.50, 0.03), (0, -0.62, 0.14), (0, -0.60, 0.30), (0, -0.45, 0.40), (0, -0.25, 0.42), (0, -0.08, 0.42)], 0.030, b, 0.55, 7)
    F.tube("Enamel", [(0, -0.05, 0.03), (0, -0.10, 0.12), (0, -0.22, 0.16), (0, -0.30, 0.10), (0, -0.24, 0.05)], 0.020, b, 0.55, 6)
    O = Face(F.p(0, 0, 0.42), F.U[:2])
    spin(O, [(0.0, -0.20), (0.05, -0.16), (0.04, -0.10), (0.14, -0.06), (0.17, -0.02), (0.17, 0.02), (0.13, 0.03)], b, 10, kind="Enamel", alpha=0.55)
    spin(O, [(0.125, 0.03), (0.15, 0.62)], CH.PURPLE, 10, kind="Glass", alpha=0.66)
    for i in range(10):
        a = 2 * PI * i / 10
        O.tube("Enamel", [(0.128 * math.sin(a), 0.02, 0.128 * math.cos(a)), (0.153 * math.sin(a), 0.64, 0.153 * math.cos(a))], 0.010, b, 0.55, 4)
    spin(O, [(0.155, 0.30), (0.150, 0.33)], b, 10, kind="Enamel", alpha=0.55)
    spin(O, [(0.17, 0.61), (0.19, 0.64), (0.19, 0.69), (0.14, 0.73), (0.13, 0.80), (0.06, 0.86), (0.03, 0.92), (0.045, 0.96), (0.0, 1.02)], b, 10, kind="Enamel", alpha=0.55)
    for i in range(6):
        a = 2 * PI * i / 6
        O.tube("Enamel", [(0.185 * math.sin(a), 0.68, 0.185 * math.cos(a)), (0.20 * math.sin(a), 0.78, 0.20 * math.cos(a))], 0.012, b, 0.55, 4)


def coffers(F, u0, u1, d0, d1, z, nu, nd):
    """A bay of the portico's ceiling: beams' undersides at z, nu by nd sunk panels between ribs."""
    rib = 0.17
    c, dark = SHADE, tuple(int(x * 0.80) for x in SHADE)
    us = [u0 + (u1 - u0) * i / nu for i in range(nu + 1)]
    ds = [d0 + (d1 - d0) * i / nd for i in range(nd + 1)]
    up = 0.22
    for i in range(nu):
        for j in range(nd):
            a, b, e, f = us[i] + rib / 2, us[i + 1] - rib / 2, ds[j] + rib / 2, ds[j + 1] - rib / 2
            for (x0, x1, y0, y1) in ((us[i], us[i + 1], ds[j], e), (us[i], us[i + 1], f, ds[j + 1]), (us[i], a, e, f), (b, us[i + 1], e, f)):
                F.poly("Fabric", [(x0, z, y0), (x1, z, y0), (x1, z, y1), (x0, z, y1)], c, 0.3, want=(0, -1, 0))
            for (q0, q1, w) in (((a, e), (b, e), (0, 0, 1)), ((b, e), (b, f), (-1, 0, 0)), ((b, f), (a, f), (0, 0, -1)), ((a, f), (a, e), (1, 0, 0))):
                F.poly("Stone", [(q0[0], z, q0[1]), (q1[0], z, q1[1]), (q1[0], z + up, q1[1]), (q0[0], z + up, q0[1])], L(CH.GRANITE) * 0.92, 0.2, want=w)
            F.poly("Fabric", [(a, z + up, e), (b, z + up, e), (b, z + up, f), (a, z + up, f)], dark, 0.3, want=(0, -1, 0))
            s = 0.10
            for (x0, x1, y0, y1) in ((a, b, e, e + s), (a, b, f - s, f), (a, a + s, e, f), (b - s, b, e, f)):
                F.poly("Fabric", [(x0, z + up - 0.07, y0), (x1, z + up - 0.07, y0), (x1, z + up - 0.07, y1), (x0, z + up - 0.07, y1)], c, 0.3, want=(0, -1, 0))


def porch(k, F):
    """North and south: the portico, its back wall, the alcove with its inner columns, the doors."""
    g, z0, zt = CH.GRANITE, CH.FLOOR, CH.CAP[2]
    f1, f2 = (4.43, 7.80), (9.20, 11.05)
    a, deep, al, scr, door = CH.ANTA[0], CH.PORCH, CH.ALCOVE, CH.SCREEN, CH.DOORWALL
    for i in range(6):
        put(DORIC, F, (i - 2.5) * CH.BAY, 0, -0.71, tint=RNG.uniform(0.96, 1.03))
    # floor: pale marble slabs in bands
    for (u0, u1, d0, d1) in ((-a - 0.02, a + 0.02, -deep, -0.18), (-al, al, -door, -deep)):
        nu, nd = int(round((u1 - u0) / 0.92)), int(round((d1 - d0) / 0.92))
        for i in range(nu):
            for j in range(nd):
                x0, x1 = u0 + (u1 - u0) * i / nu, u0 + (u1 - u0) * (i + 1) / nu
                y0, y1 = d0 + (d1 - d0) * j / nd, d0 + (d1 - d0) * (j + 1) / nd
                c = tone(CH.STEP if (i + j) % 2 else (190, 184, 172), 0.05)
                F.poly("Stone", [(x0, z0, y0), (x1, z0, y0), (x1, z0, y1), (x0, z0, y1)], c, 0.12, want=(0, 1, 0))
    B = Face(F.p(0, 0, -deep), F.U[:2], F.seed + 5)
    for s in (-1, 1):
        # the end walls, a window in each storey
        E = Face(F.p(s * a, 0, 0.0 if s < 0 else -deep), (-F.n[:2]) if s < 0 else F.n[:2], F.seed + 7 * s)
        m = 2.95 if s < 0 else deep - 2.95
        wall(E, 0, deep, [z0, *f1, *f2, zt], 0.58, [(m - 0.62, m + 0.62, *f1), (m - 0.62, m + 0.62, *f2)], ("j", "j"), 1.35, g, [(zt, 1)], z0, depth=0.3)
        put(W1["side"], E, m, f1[0], -0.28)
        put(W2["side"], E, m, f2[0], -0.28)
        put(LANTERN, E, 1.35 if s < 0 else deep - 1.35, 8.55)
        # the back wall: two bays of windows, pilasters between
        cs = [s * 9.08, s * 12.98]
        w = 1.10
        u0, u1 = sorted((s * al, s * a))
        wall(B, u0, u1, [z0, *f1, *f2, zt], 0.58, [(u - w, u + w, *q) for u in cs for q in (f1, f2)], ("c", "j") if s > 0 else ("j", "c"), 1.35, g, [(zt, 1)], z0, depth=0.3)
        for u in cs:
            put(W1["porch"], B, u, f1[0], -0.28)
            put(W2["porch"], B, u, f2[0], -0.28)
            for z in (f1[0], f2[0]):
                B.bar("Stone", u - w - 0.08, u + w + 0.08, z - 0.13, z, -0.02, 0.06, tone(g), 0.2, "FLRTB")
            B.bar("Stone", u - w - 0.02, u + w + 0.02, 8.22, 8.82, 0.0, 0.035, tone(g), 0.2, "FLRTB")
        for u in (s * 2.5 * CH.BAY * 0.975, s * (al + 0.62)):
            fluting_anta(B, u - 0.58, u + 0.58, z0, 0, proud=0.22)
            put(LANTERN, B, u, 8.55, 0.22)
        # the alcove's side: a tall sunk panel, a narrow window high up, a lantern; then the inner screen
        A = Face(F.p(s * al, 0, -deep if s < 0 else -door), (-F.n[:2]) if s < 0 else F.n[:2], F.seed + 11 * s)
        ln = door - deep
        t = lambda x: x if s < 0 else ln - x  # noqa: E731
        q0, q1 = sorted((t(1.05), t(1.95)))
        wall(A, 0, ln, [z0, 4.6, 7.7, 9.35, 10.75, zt], 0.58, [(q0, q1, 4.6, 7.7), (q0 + 0.10, q1 - 0.10, 9.35, 10.75)], ("j", "j"), 1.35, g, [(zt, 1)], z0, depth=0.14)
        A.flat("Stone", q0, q1, 4.6, 7.7, -0.14, L(g) * 0.93, 0.2)
        A.bar("Stone", q0 + 0.16, q1 - 0.16, 4.76, 7.54, -0.14, -0.10, L(g), 0.2, "FLRTB")
        put(W2["slit"], A, (q0 + q1) / 2, 9.35, -0.12)
        put(LANTERN, A, t(2.55), 8.45)
        # an anta juts to meet the inner columns
        for face, dd in ((F, -scr + 0.55),):
            u0, u1 = sorted((s * 4.55, s * al))
            J = Face(F.p(0, 0, dd), F.U[:2], F.seed + 13)
            courses(J, u0, u1, joints([z0, zt], 0.62), [], [], 3.0, FINE, g, weather(J, [(zt, 1)], z0, 0.1), ("c", "j") if s > 0 else ("j", "c"))
            J.bar("Stone", u0, u1, z0, zt, -1.1, 0.0, L(g) * 0.96, 0.2, "K" + ("L" if s > 0 else "R"))
    for u in (-0.5 * CH.BAY, 0.5 * CH.BAY):
        put(DORIC, F, u, 0, -scr, tint=0.97)
    # the ceilings
    beam = 0.62
    zz = zt - 0.02
    for i in range(-3, 4):
        u = i * CH.BAY
        lo, hi = max(-a, u - CH.BAY / 2 + beam), min(a, u + CH.BAY / 2 - beam)
        coffers(F, lo, hi, -deep + 0.05, -1.42, zz + 0.16, 3, 3)
        for x0, x1 in ((u - CH.BAY / 2, lo), (hi, u + CH.BAY / 2)):
            x0, x1 = max(-a, x0), min(a, x1)
            if x1 - x0 > 0.01:
                F.poly("Fabric", [(x0, zz, -deep), (x1, zz, -deep), (x1, zz, -1.42), (x0, zz, -1.42)], SHADE, 0.3, want=(0, -1, 0))
        for x, w in ((lo, 1), (hi, -1)):
            F.poly("Stone", [(x, zz, -deep), (x, zz, -1.42), (x, zz + 0.16, -1.42), (x, zz + 0.16, -deep)], L(g) * 0.92, 0.2, want=(w, 0, 0))
    F.poly("Fabric", [(-a, zt, -1.42), (a, zt, -1.42), (a, zt, -0.02), (-a, zt, -0.02)], SHADE, 0.3, want=(0, -1, 0))
    F.poly("Stone", [(-a, zt, -1.42), (a, zt, -1.42), (a, zt + 0.20, -1.42), (-a, zt + 0.20, -1.42)], L(g) * 0.92, 0.2, want=(0, 0, -1))
    F.poly("Stone", [(-a, zt - 0.02, -deep), (a, zt - 0.02, -deep), (a, zt + 0.20, -deep), (-a, zt + 0.20, -deep)], L(g) * 0.92, 0.2, want=(0, 0, 1))
    for u0, u1 in ((-al, -al / 3), (-al / 3, al / 3), (al / 3, al)):
        coffers(F, u0 + 0.2, u1 - 0.2, -scr + 0.8, -deep - 0.1, zz + 0.1, 3, 2)
        coffers(F, u0 + 0.2, u1 - 0.2, -door, -scr - 0.8, zz + 0.1, 3, 1)
    F.poly("Fabric", [(-al, zz + 0.09, -scr - 0.8), (al, zz + 0.09, -scr - 0.8), (al, zz + 0.09, -scr + 0.8), (-al, zz + 0.09, -scr + 0.8)], SHADE, 0.3, want=(0, -1, 0))
    F.poly("Fabric", [(-al, zz + 0.34, -door), (al, zz + 0.34, -door), (al, zz + 0.34, -deep), (-al, zz + 0.34, -deep)], SHADE, 0.3, want=(0, -1, 0))
    for s in (-1, 1):
        w = [F.p(s * a, 0, 0.05)[:2], F.p(s * a, 0, -deep)[:2], F.p(s * al, 0, -deep)[:2], F.p(s * al, 0, -door)[:2], F.p(0, 0, -door)[:2]]
        seal(w if s < 0 else w[::-1], z0, zt + 0.45, g, False)
        for (p, q), n in ((((a, 0.0), (a, -deep)), (-s, 0, 0)), (((al, -deep), (al, -door)), (-s, 0, 0)), (((a, -deep), (al, -deep)), (0, 0, 1))):
            F.poly("Stone", [(s * p[0], zt - 0.03, p[1]), (s * q[0], zt - 0.03, q[1]), (s * q[0], zt + 0.45, q[1]), (s * p[0], zt + 0.45, p[1])], L(g) * 0.85, 0.2, want=n)
    for u, d0, d1 in ((a + 0.3, 0.0, -deep - 0.3), (al + 0.3, -deep - 0.3, -door - 0.3)):
        F.poly("Fabric", [(-u, zt + 0.42, d0), (u, zt + 0.42, d0), (u, zt + 0.42, d1), (-u, zt + 0.42, d1)], SHADE, 0.3, want=(0, -1, 0))
    for d, w in ((-scr + 0.8, -1), (-scr - 0.8, 1), (-deep - 0.1, -1), (-door + 0.005, 1), (-deep + 0.05, 1)):      # the beams' cheeks
        F.poly("Stone", [(-a if d == -deep + 0.05 else -al, zt - 0.03, d), (a if d == -deep + 0.05 else al, zt - 0.03, d), (a if d == -deep + 0.05 else al, zt + 0.42, d), (-a if d == -deep + 0.05 else -al, zt + 0.42, d)], L(g) * 0.9, 0.2, want=(0, 0, w))
    shell(F)
    doors(k, F)


def shell(F):
    """The portico's outside, which nobody sees: a roof over its ceiling, ends and a back. The game's
    faces are one-sided and cast no shadow from behind, so without it the sun that finds a seam
    anywhere in the storeys above falls straight through the ceiling onto the walls."""
    a, al, top, bed = CH.ANTA[0] + 0.55, CH.ALCOVE + 0.55, CH.CAP[2] + 0.45, CH.CAP[2] + 0.015
    back, deep, z0 = -CH.PORCH - 0.6, -CH.DOORWALL - 2.6, CH.FLOOR - 0.3
    c = L(CH.GRANITE) * 0.8

    def sheet(p, q, zs, want):                                   # an upright one, plan points (u, d)
        F.poly("Stone", [(p[0], zs[0], p[1]), (q[0], zs[0], q[1]), (q[0], zs[1], q[1]), (p[0], zs[1], p[1])], c, 0.2, want=want)
    for u0, u1, d0, d1 in ((-a, 0, -0.25, back), (0, a, -0.25, back), (-al, al, back, deep)):
        F.poly("Stone", [(u0, top, d0), (u1, top, d0), (u1, top, d1), (u0, top, d1)], c, 0.2, want=(0, 1, 0))
    for s in (-1, 1):
        sheet((0, -0.25), (s * a, -0.25), (bed, top), (0, 0, 1))
        sheet((s * a, -0.25), (s * a, back), (z0, top), (s, 0, 0))
        sheet((s * a, back), (s * al, back), (z0, top), (0, 0, -1))
        sheet((s * al, back), (s * al, deep), (z0, top), (s, 0, 0))
    sheet((-al, deep), (al, deep), (z0, top), (0, 0, -1))


def doors(k, F):
    """The door wall: a bronze frame, the revolving door in it, a carved transom, three windows over."""
    g, z0, zt = CH.GRANITE, CH.FLOOR, CH.CAP[2]
    al = CH.ALCOVE
    B = Face(F.p(0, 0, -CH.DOORWALL), F.U[:2], F.seed + 17)
    h, top, ledge = 1.95, 7.55, 7.75
    f2 = (9.15, 11.0)
    side = [(-5.05, -4.05, 4.5, 7.2), (4.05, 5.05, 4.5, 7.2)]
    wall(B, -al, al, [z0, 4.5, 7.2, top, *f2, zt], 0.58, [(-h, h, z0, top), (-1.55, 1.55, *f2)] + side, ("j", "j"), 1.35, g, [(zt, 1)], z0, depth=0.35)
    put(W2["triple"], B, 0, f2[0], -0.33)
    b, br = CH.DARKBRONZE, (104, 78, 46)
    for q in side:                                               # notice cases
        B.flat("Enamel", q[0], q[1], q[2], q[3], -0.35, (222, 218, 206), 0.7)
        B.bar("Enamel", q[0], q[0] + 0.07, q[2], q[3], -0.35, -0.28, b, 0.5, "FR")
        B.bar("Enamel", q[1] - 0.07, q[1], q[2], q[3], -0.35, -0.28, b, 0.5, "FL")
        for j, (y0, y1) in enumerate(((4.75, 5.4), (5.5, 6.1), (6.25, 6.95))):
            B.bar("Enamel", q[0] + 0.16, q[1] - 0.16, y0, y1, -0.35, -0.34, ((214, 210, 196), (236, 233, 224), (228, 222, 204))[j], 0.6, "F")
    # architrave of the doorway
    ring([B.p(-h, 0, 0)[:2], B.p(h, 0, 0)[:2]], [(0.0, top), (0.05, top + 0.02), (0.05, top + 0.16), (0.10, top + 0.20), (0.20, top + 0.30), (0.20, top + 0.36), (0.0, top + 0.38)], L(g), False)
    d = -0.30
    B.bar("Enamel", -h, -h + 0.16, z0, top, d - 0.1, d + 0.06, b, 0.45, "FR")
    B.bar("Enamel", h - 0.16, h, z0, top, d - 0.1, d + 0.06, b, 0.45, "FL")
    tz = 5.95
    B.bar("Enamel", -h, h, tz, tz + 0.20, d - 0.1, d + 0.10, b, 0.45, "FTB")
    for i in range(28):
        B.bar("Enamel", -h + 0.2 + i * 0.128, -h + 0.26 + i * 0.128, tz + 0.06, tz + 0.13, d + 0.10, d + 0.125, br, 0.4, "FLRTB")
    B.bar("Enamel", -h, h, top - 0.12, top, d - 0.1, d + 0.06, b, 0.45, "FB")
    B.flat("Glass", -h, h, tz, top, d - 0.12, PANE, room(True, "dark"))
    w0, w1, v0, v1 = -h + 0.16, h - 0.16, tz + 0.20, top - 0.12

    def carve(X, Y):
        x, y = np.abs(X - 0.5) * (w1 - w0), Y * (v1 - v0)
        Z = np.zeros_like(x)
        m = (v1 - v0) / 2
        for cx, s in ((0.48, 1), (1.02, -1), (1.48, 1)):
            Z = np.maximum(Z, coil(x, y, cx, m, 0.36, 1.6, 0.5, s, 0.055, 0.05))
            Z = np.maximum(Z, rosette(x, y, cx, m, 0.13, 0.05, 6))
        Z = np.maximum(Z, 0.06 * np.sqrt(np.clip(1 - (np.hypot(x, y - m) / 0.24) ** 2, 0, None)))
        for cx in (0.24, 0.75, 1.25, 1.66):
            for cy in (0.16, 2 * m - 0.16):
                Z = np.maximum(Z, 0.045 * np.sqrt(np.clip(1 - ((x - cx) / 0.10) ** 2 - ((y - cy) / 0.13) ** 2, 0, None)))
        return Z
    NX, NY = np.meshgrid(np.linspace(0, 1, 97), np.linspace(0, 1, 37))
    solid = carve(NX, NY) > 0.004
    B.relief("Enamel", w0, v0, w1 - w0, v1 - v0, carve, 96, 36, d - 0.04, L((74, 60, 42)), 0.45,
             mask=lambda X, Y: solid)
    # the revolving door: a drum of glass and bronze, three wings
    R = Face(B.p(0, 0, d - 0.25), B.U[:2])
    r = 1.12
    for t0, t1 in ((-0.42 * PI, -0.2 * PI), (0.2 * PI, 0.42 * PI)):
        for i in range(5):
            a0, a1 = t0 + (t1 - t0) * i / 5, t0 + (t1 - t0) * (i + 1) / 5
            q = [(r * math.sin(a0), z0 + 0.1, r * math.cos(a0)), (r * math.sin(a1), z0 + 0.1, r * math.cos(a1)), (r * math.sin(a1), 5.7, r * math.cos(a1)), (r * math.sin(a0), 5.7, r * math.cos(a0))]
            R.poly("Glass", q, PANE, room(True, "dark"), want=(math.sin(a0), 0, math.cos(a0)))
        for t in (t0, t1):
            R.tube("Enamel", [(r * math.sin(t), z0, r * math.cos(t)), (r * math.sin(t), 5.8, r * math.cos(t))], 0.045, b, 0.4, 6)
    for z in (z0 + 0.1, 5.72):
        R.tube("Enamel", [(r * math.sin(t), z, r * math.cos(t)) for t in np.linspace(-0.45 * PI, 0.45 * PI, 15)], 0.06, b, 0.4, 6)
    R.poly("Enamel", [(r * 1.04 * math.sin(t), 5.8, r * 1.04 * math.cos(t)) for t in np.linspace(-PI / 2, PI / 2, 15)], b, 0.45, want=(0, 1, 0))
    for a in (0.12, 0.12 + 2 * PI / 3, 0.12 + 4 * PI / 3):
        x, y = 1.05 * math.sin(a), 1.05 * math.cos(a)
        for s in (-1, 1):
            R.poly("Glass", [(0, z0 + 0.12, 0.004 * s), (x, z0 + 0.12, y), (x, 5.62, y), (0, 5.62, 0.004 * s)], PANE, room(True, "dark"), want=(-y * s, 0, x * s))
        R.tube("Enamel", [(0, z0 + 0.12, 0), (x, z0 + 0.12, y), (x, 5.62, y), (0, 5.62, 0)], 0.035, b, 0.4, 5)
        R.tube("Enamel", [(x * 0.25, 4.45, y * 0.25), (x * 0.92, 4.45, y * 0.92)], 0.022, br, 0.3, 5)
    for s in (-1, 1):                                            # sidelights
        u0, u1 = sorted((s * 1.2, s * (h - 0.16)))
        B.flat("Glass", u0, u1, z0 + 0.35, tz, d - 0.08, PANE, room(True, "dark"))
        B.bar("Enamel", u0, u1, z0, z0 + 0.35, d - 0.1, d, b, 0.45, "FT")
        B.bar("Enamel", (u0 + u1) / 2 - 0.03, (u0 + u1) / 2 + 0.03, z0 + 0.35, tz, d - 0.1, d, b, 0.45, "FLR")
    B.flat("Enamel", -h, h, z0, tz, d - 1.4, (40, 36, 30), 0.7)


# --- The second base --------------------------------------------------------------------------------------------------------
def second():
    c = CH.TERRA
    f4, f5, f6 = CH.WIN4, CH.WIN5, CH.WIN6
    z0, zt = CH.DECK1 - 0.05, CH.CAP2[1]
    m = len(NOTCHED)
    for i in range(m):
        F, ln = between(NOTCHED[i], NOTCHED[(i + 1) % m])
        if ln > 10:
            k = i // 3
            F = front(k, CH.H2)
            for s in (-1, 1):                                    # the arm's ends, one window a storey
                a, b = sorted((s * 11.95, s * CH.ARM))
                u = s * 13.85
                wall(F, a, b, [z0, *f4, *f5, *f6, zt], 0.57, [(u - 0.87, u + 0.87, *q) for q in (f4, f5, f6)], ("c", "j") if s < 0 else ("j", "c"), 1.2, c, [(zt, 1.3), (f6[0], 1.2), (f5[0], 1.0)], z0)
                for q, w in ((f4, W4), (f5, W5), (f6, W6)):
                    put(w, F, u, q[0], -0.42)
                    F.bar("Stone", u - 0.92, u + 0.92, q[0] - 0.12, q[0], -0.02, 0.05, tone(c), 0.2, "FLRTB")
                pilaster(F, s * 11.40)
            second_bays(k, F)
        else:
            u = ln / 2
            left = "c" if i % 3 == 1 else "j"                    # from the arm's corner in, or out to the next arm's
            right = "j" if i % 3 == 1 else "c"
            wall(F, 0, ln, [z0, *f4, *f5, *f6, zt], 0.57, [(u - 0.87, u + 0.87, *q) for q in (f4, f5, f6)], (left, right), 1.2, c, [(zt, 1.3), (f6[0], 1.2), (f5[0], 1.0)], z0)
            for q, w in ((f4, W4), (f5, W5), (f6, W6)):
                put(w, F, u, q[0], -0.42)
                F.bar("Stone", u - 0.92, u + 0.92, q[0] - 0.12, q[0], -0.02, 0.05, tone(c), 0.2, "FLRTB")
    seal(NOTCHED, z0, zt, c)
    a, f, (c0, c1) = CH.ARCH2, CH.FRIEZE2, CH.CORN2
    ring(NOTCHED, [(-0.55, zt), (0.0, zt), (0.0, zt + 0.24), (0.025, zt + 0.25), (0.025, a - 0.08), (0.08, a - 0.02), (0.08, a + 0.02), (0.0, a + 0.04), (0.0, f), (0.05, f + 0.05), (0.09, f + 0.16), (0.12, c0)], c, wear=0.45)
    ring(NOTCHED, [(0.12, c0), (0.50, c0 + 0.03), (0.50, c0 + 0.0), (0.54, c0), (0.54, c0 + 0.24), (0.57, c0 + 0.26)] + curve((0.57, c0 + 0.26), (0.74, c0 + 0.50), -0.25, 4) + [(0.75, c0 + 0.51), (0.75, c0 + 0.57), (0.40, c1 - 0.08), (0.06, c1)], c, wear=0.75, step=0.3)
    balustrade([(x, y) for x, y in inset(NOTCHED, -0.04)], c1, CH.RAIL2 - c1, 2.7)
    deck(inset(NOTCHED, 0.3), c1 - 0.05, (150, 146, 138))


def inset(points, d):
    m = len(points)
    out = []
    ns = []
    for i in range(m):
        a, b = points[i], points[(i + 1) % m]
        ln = math.hypot(b[0] - a[0], b[1] - a[1])
        ns.append(np.array([(b[1] - a[1]) / ln, -(b[0] - a[0]) / ln]))
    for i in range(m):
        p, q = ns[i - 1], ns[i]
        o = (p + q) / (1 + p @ q)
        out.append((points[i][0] - o[0] * d, points[i][1] - o[1] * d))
    return out


def pilaster(F, u, w=0.58):
    """The fluted pilasters that end the second base's colonnade."""
    c = CH.TERRA
    z0, zc, zt = CH.DECK1, *CH.CAP2
    F.bar("Stone", u - w - 0.12, u + w + 0.12, z0, z0 + 0.42, -0.4, 0.20, tone(c), 0.2, "FLRT")
    F.bar("Stone", u - w - 0.06, u + w + 0.06, z0 + 0.42, z0 + 0.82, -0.4, 0.15, tone(c), 0.2, "FLRT")
    n = 5
    p = 2 * w / n
    for j in range(7):
        a, b = z0 + 0.82 + (zc - z0 - 0.86) * j / 7, z0 + 0.82 + (zc - z0 - 0.86) * (j + 1) / 7 - 0.012
        t = tone(c, 0.04)
        F.bar("Stone", u - w, u + w, a, b, -0.4, 0.10, t, 0.2, "LR")
        for i in range(n):
            x = u - w + p * i
            q = [(x, 0.10), (x + 0.22 * p, 0.10), (x + 0.32 * p, 0.045), (x + 0.5 * p, 0.03), (x + 0.68 * p, 0.045), (x + 0.78 * p, 0.10), (x + p, 0.10)]
            for (x0, d0), (x1, d1) in zip(q[:-1], q[1:]):
                F.poly("Stone", [(x0, a, d0), (x1, a, d1), (x1, b, d1), (x0, b, d0)], [t * (1 if d > 0.09 else 0.82) for d in (d0, d1, d1, d0)], 0.2)
    F.bar("Stone", u - w - 0.02, u + w + 0.02, zc - 0.05, zc + 0.03, -0.4, 0.14, L(c), 0.2, "FLRTB")
    F.bar("Stone", u - w, u + w, zc + 0.03, zt - 0.14, -0.4, 0.09, L(c) * 0.93, 0.2, "FLR")
    for lv in range(2):
        for i in range(4 + lv):
            x = u + (i - (3 + lv) / 2) * 0.27
            O = Face(F.p(x, 0, -0.36), F.U[:2])
            leaf(O, 0.0, zc + 0.03 + 0.07 * lv, 0.44 + 0.26 * lv, 0.45 + 0.02 * lv, 0.12, c)
    F.bar("Stone", u - w - 0.10, u + w + 0.10, zt - 0.14, zt, -0.4, 0.24, L(c), 0.2, "FLRTB")


def second_bays(k, F):
    c = CH.TERRA
    back = 0.62
    B = Face(F.p(0, 0, -back), F.U[:2], F.seed + 5)
    z0, zt = CH.DECK1 - 0.05, CH.CAP2[1]
    f4, f5, f6 = CH.WIN4, CH.WIN5, CH.WIN6
    a = 11.95
    cs = [i * CH.B2 for i in range(-2, 3)]
    w, ws = 1.13, 1.62
    holes = []
    for i, u in enumerate(cs):
        tall = k in (0, 2) and 1 <= i <= 3
        holes += [(u - 0.80, u + 0.80, *f6), (u - ws, u - 1.10, *f6), (u + 1.10, u + ws, *f6)]
        if tall:
            holes += [(u - w, u + w, z0 + 0.14, 21.0), (u - w, u + w, 21.72, 23.10)]
        else:
            holes += [(u - w, u + w, *f4), (u - w, u + w, *f5)]
    keys = [z0, *f4, *f5, *f6, zt]
    wall(B, -a, a, keys, 0.57, holes, ("j", "j"), 1.2, c, [(zt, 1.0), (23.4, 1.0)], z0, depth=0.30)
    for s in (-1, 1):
        F.poly("Stone", [(s * a, z0, 0), (s * a, z0, -back), (s * a, zt, -back), (s * a, zt, 0)], L(c) * 0.95, 0.2, want=(-s, 0, 0))
    F.poly("Fabric", [(-a, zt, -back - 0.06), (a, zt, -back - 0.06), (a, zt, 0.0), (-a, zt, 0.0)], SHADE, 0.3, want=(0, -1, 0))
    for i, u in enumerate(cs):
        tall = k in (0, 2) and 1 <= i <= 3
        put(W6M, B, u, f6[0], -0.28)
        for s in (-1, 1):
            put(W6S, B, u + s * 1.36, f6[0], -0.28)
        if tall:
            put(W4T, B, u, z0 + 0.14, -0.28)
            put(LATTICE, B, u, 21.72, -0.10)
            B.bar("Stone", u - w - 0.10, u + w + 0.10, 21.02, 21.70, 0.0, 0.07, tone(c), 0.2, "FLRTB")
        else:
            put(W5B, B, u, f5[0], -0.28)
            put(W4B, B, u, f4[0], -0.28)
            B.bar("Stone", u - w - 0.10, u + w + 0.10, 19.95, 20.95, 0.0, 0.05, tone(c), 0.2, "FLRTB")
        # the frame round the fifth floor's window, its hood, and the ledge under the sixth's
        for s in (-1, 1):
            B.bar("Stone", u + s * (w + 0.13) - 0.13, u + s * (w + 0.13) + 0.13, z0 if tall else f4[0] - 0.4, 23.36, 0.0, 0.06, tone(c), 0.2, "FLR")
        p = [B.p(u - w - 0.26, 0, 0)[:2], B.p(u + w + 0.26, 0, 0)[:2]]
        ring(p, [(0.0, 23.30), (0.08, 23.32), (0.08, 23.42), (0.14, 23.46), (0.30, 23.58), (0.30, 23.66), (0.0, 23.72)], c, False, wear=0.4)
        q = 1.76
        p = [B.p(u - q, 0, 0)[:2], B.p(u + q, 0, 0)[:2]]
        ring(p, [(0.0, 24.34), (0.05, 24.36), (0.05, 24.44), (0.16, 24.56), (0.16, 24.66), (0.0, 24.72)], c, False, wear=0.4)
        for j in range(9):                                       # a guilloche's worth of little bosses on the band
            lathe_out(B, u - 1.5 + 0.375 * j, 24.05, [(0.10, 0.0), (0.10, 0.02), (0.06, 0.035), (0.0, 0.05)], L(c), "Stone", 8, 0.2)
        for s in (-1, 1):                                        # mullions between the sixth's lights
            for x in (0.95,):
                B.bar("Stone", u + s * x - 0.09, u + s * x + 0.09, f6[0], f6[1], 0.0, 0.05, tone(c), 0.2, "FLR")
    for i in range(4):
        u = (i - 1.5) * CH.B2
        put(SLENDER, F, u, 0, -0.42, tint=RNG.uniform(0.96, 1.03))
    for u in [(i - 1.5) * CH.B2 for i in range(4)] + [-11.4, 11.4]:       # the frieze's discs
        lathe_out(F, u, (CH.ARCH2 + CH.FRIEZE2) / 2 + 0.02, [(0.27, 0.0), (0.27, 0.045), (0.22, 0.07), (0.17, 0.045), (0.08, 0.05), (0.0, 0.08)], L(c), "Stone", 18, 0.2)


# --- The shaft ------------------------------------------------------------------------------------------------------------------
def shaft():
    c = CH.TERRA
    rows = [CH.HEAD19 - CH.STOREY * i for i in range(CH.ROWS - 1, -1, -1)]      # window heads, 7th to 19th
    z0, zt = CH.CORN2[1] - 0.1, CH.SHAFT_TOP - 0.55
    special = (2, 12)                                            # the ninth and nineteenth floors
    keys = [z0]
    for h in rows:
        keys += [h - CH.WINH, h]
    keys.append(zt)
    w = 0.85
    for k in range(4):
        for where in (-1, 0, 1):
            F = front(k, CH.H7C if where == 0 else CH.H7)
            cs = [-4.64, 0.0, 4.64] if where == 0 else [where * 9.55]
            u0, u1 = (-CH.BREAK, CH.BREAK) if where == 0 else sorted((where * CH.BREAK, where * CH.H7))
            holes = [(u - w, u + w, h - CH.WINH, h) for u in cs for h in rows]
            ends = ("c", "c") if where == 0 else (("c", "j") if where < 0 else ("j", "c"))
            wall(F, u0, u1, keys, 0.54, holes, ends, 1.08, c, [(rows[2] - 2.35, 2.5), (rows[12] - 2.35, 2.5)] + [(h - CH.WINH, 0.9) for h in rows], None, depth=0.40, much=0.20)
            for u in cs:
                for r, h in enumerate(rows):
                    put(W7[RNG.randrange(3)], F, u, h - CH.WINH, -0.38)
            for r in special:                                    # the carved floors
                z = rows[r] - CH.WINH / 2
                if where == 0:
                    for u in (-2.32, 2.32):
                        put(PLAQUE2, F, u, z, 0.0, tint=RNG.uniform(0.97, 1.03))
                    for s in (-1, 1):
                        put(PLAQUE1, F, s * 6.62, z, 0.0, tint=RNG.uniform(0.97, 1.03), mirror=s > 0)
                else:
                    put(PLAQUE1, F, where * 11.52, z, 0.0, tint=RNG.uniform(0.97, 1.03), mirror=where > 0)
                    u = where * 8.30
                    F.bar("Stone", u - 0.26, u + 0.26, z - 0.85, z + 0.85, 0.0, 0.03, tone(c), 0.2, "FLRTB")
                    F.bar("Stone", u - 0.17, u + 0.17, z - 0.74, z + 0.74, 0.03, 0.05, tone(c), 0.2, "FLRTB")
        for s in (-1, 1):                                        # the break's sides
            F = front(k, CH.H7C)
            F.poly("Stone", [(s * CH.BREAK, z0, 0), (s * CH.BREAK, z0, -0.32), (s * CH.BREAK, zt, -0.32), (s * CH.BREAK, zt, 0)], L(c) * 0.97, 0.2, want=(s, 0, 0))
    for r in special:                                            # belts under and over the carved floors
        z = rows[r] - CH.WINH - 0.02
        ring(SHAFT, [(0.0, z - 0.90), (0.05, z - 0.87), (0.05, z - 0.78), (0.03, z - 0.76), (0.03, z - 0.62), (0.07, z - 0.58)] + curve((0.07, z - 0.58), (0.22, z - 0.40), -0.25, 4) + [(0.24, z - 0.38), (0.24, z - 0.24), (0.03, z - 0.10), (0.0, z - 0.09)], c, wear=0.55, step=0.4)
    z = rows[2] + 0.10
    ring(SHAFT, [(0.0, z), (0.04, z + 0.02), (0.04, z + 0.10), (0.14, z + 0.22), (0.14, z + 0.30), (0.0, z + 0.38)], c, wear=0.4)
    zt, z1 = CH.SHAFT_TOP - 0.55, CH.SHAFT_TOP
    ring(SHAFT, [(0.0, zt - 0.02), (0.05, zt), (0.05, zt + 0.10), (0.08, zt + 0.12)] + curve((0.08, zt + 0.12), (0.30, zt + 0.36), -0.22, 4) + [(0.32, zt + 0.37), (0.32, zt + 0.46), (0.05, z1)], c, wear=0.55, step=0.35)
    deck(inset(SHAFT, 0.1), z1 - 0.04, (158, 154, 146))
    for k in range(4):                                           # the corner balconies' balustrades
        pts = [CH.turn(k, CH.BREAK, CH.H7 - 0.06), CH.turn(k, CH.H7 - 0.06, CH.H7 - 0.06), CH.turn(k, CH.H7 - 0.06, CH.BREAK)]
        balustrade(pts, z1 - 0.03, CH.RAIL7 - z1 + 0.03, 3.9, closed=False, seed=k * 50,
                   runs=lambda i, ln: (0.55, 2.35) if i == 0 else (ln - 2.35, ln - 0.55))


# --- The crown ---------------------------------------------------------------------------------------------------------------------
def crown():
    c = CH.TERRA
    z0 = CH.SHAFT_TOP - 0.05
    f0, f1, (c0, c1) = CH.FR23[0], CH.FR23[1], CH.CORN23
    p0 = CH.PED
    cs = (-4.78, 0.0, 4.78)
    for k in range(4):
        F = front(k, CH.H7C)
        # the piers and the bays between, three tiers of triple windows in each
        back = 0.26
        B = Face(F.p(0, 0, -back), F.U[:2], F.seed + 5)
        for u0, u1 in ((-CH.BREAK, -6.50), (-3.06, -1.72), (1.72, 3.06), (6.50, CH.BREAK)):
            wall(F, u0, u1, [z0, 79.62], 0.54, (), ("c", "c"), 1.6, c, [(79.6, 2.0)], z0, depth=0)
            for s, u in ((-1, u0), (1, u1)):
                if abs(u) < CH.BREAK - 0.01:
                    F.poly("Stone", [(u, z0, 0), (u, z0, -back), (u, f0, -back), (u, f0, 0)], L(c) * 0.96, 0.2, want=(s, 0, 0))
            pr = [(0.0, 79.60), (0.03, 79.62), (0.03, 79.72), (0.0, 79.74), (0.0, 79.90), (0.04, 79.92)] + curve((0.04, 79.92), (0.15, 80.22), -0.2, 4) + [(0.17, 80.24), (0.17, 80.46), (0.12, 80.52), (0.0, 80.54)]
            ring([F.p(u0, 0, -back)[:2], F.p(u0, 0, 0)[:2], F.p(u1, 0, 0)[:2], F.p(u1, 0, -back)[:2]], pr, c, False, wear=0.2, caps=False)
            F.flat("Stone", u0, u1, 79.6, f0, 0.0, L(c), 0.2)
        lights3 = ((-1.09, 0.26), (0.0, 0.59), (1.09, 0.26))
        for u in cs:
            u0, u1 = max(u - 1.80, -6.52), min(u + 1.80, 6.52)
            holes = [(u + x - h, u + x + h, *q) for x, h in lights3 for q in (CH.W20, (CH.W21[0], CH.W22[1]))]
            wall(B, u0, u1, [z0, *CH.W20, CH.W21[0], CH.W22[1], f0], 0.54, holes, ("j", "j"), 1.4, c, [(f0, 0.8)], z0, depth=0.26)
            for x, h in lights3:
                for z, W_ in ((CH.W20, (W20S, W20M)), (CH.W21, (W21S, W21M)), (CH.W22, (W22S, W22M))):
                    put(W_[0 if h < 0.5 else 1], B, u + x, z[0], -0.22)
                B.bar("Stone", u + x - h, u + x + h, CH.W21[1], CH.W22[0], -0.26, -0.10, tone((176, 172, 162)), 0.2, "FTB")      # the spandrels' sunk panels
                B.bar("Stone", u + x - h + 0.07, u + x + h - 0.07, CH.W21[1] + 0.09, CH.W22[0] - 0.09, -0.10, -0.06, tone((184, 180, 170)), 0.2, "FLRTB")
            ring([B.p(u0, 0, 0)[:2], B.p(u1, 0, 0)[:2]], [(0.0, 74.0), (0.05, 74.02), (0.05, 74.12), (0.16, 74.28), (0.16, 74.40), (0.06, 74.50), (0.0, 74.56)], c, False, wear=0.45)
        F.poly("Fabric", [(-6.5, f0, -back - 0.06), (6.5, f0, -back - 0.06), (6.5, f0, 0), (-6.5, f0, 0)], SHADE, 0.3, want=(0, -1, 0))
        pitch = 2 * (CH.BREAK - 0.32) / 12
        for i in range(13):                                      # triglyphs and discs, a block under the cornice over each
            u = -(CH.BREAK - 0.32) + pitch * i
            put(TRIGLYPH2, F, u, f0 + 0.22, 0.0, tint=RNG.uniform(0.97, 1.03))
            F.bar("Stone", u - 0.29, u + 0.29, c0 - 0.02, c0 + 0.10, 0.1, 0.56, tone(c, 0.03), 0.2, "FLRB")
            if i < 12:
                lathe_out(F, u + pitch / 2, (f0 + 0.22 + f1) / 2, [(0.31, 0.0), (0.31, 0.03), (0.27, 0.055), (0.23, 0.025), (0.0, 0.03)], L(c), "Stone", 20, 0.2)
        # the twenty-third floor
        holes = [(u + x - h, u + x + h, *CH.W23) for u in cs for x, h in ((-1.09, 0.27), (0.0, 0.60), (1.09, 0.27))]
        wall(F, -CH.BREAK, CH.BREAK, [c1 - 0.05, *CH.W23, p0], 0.5, holes, ("c", "c"), 1.15, c, [(p0, 1.2)], c1, depth=0.28)
        for u in cs:
            put(W23M, F, u, CH.W23[0], -0.25)
            for s in (-1, 1):
                put(W23S, F, u + s * 1.09, CH.W23[0], -0.25)
        pediment(k, F)
    # the returns and the diagonal walls
    m = len(CROWN)
    for i in range(m):
        F, ln = between(CROWN[i], CROWN[(i + 1) % m])
        if i % 4 == 1:
            continue
        if i % 4 in (0, 2):
            e = ("j", "c") if i % 4 == 0 else ("c", "j")
            wall(F, 0, ln, [z0, f0 + 0.1], 0.54, (), e, 1.6, c, [(f0, 2)], z0, depth=0)
            wall(F, 0, ln, [c1 - 0.05, p0], 0.5, (), e, 1.15, c, [(p0, 1)], c1, depth=0)
            pr = [(0.0, 79.60), (0.03, 79.62), (0.03, 79.72), (0.0, 79.74), (0.0, 79.90), (0.04, 79.92)] + curve((0.04, 79.92), (0.15, 80.22), -0.2, 4) + [(0.17, 80.24), (0.17, 80.46), (0.12, 80.52), (0.0, 80.54)]
            ring([CROWN[i], CROWN[(i + 1) % m]], pr, c, False, wear=0.2, caps=False)
            put(TRIGLYPH2, F, ln - 0.32 if i % 4 == 0 else 0.32, f0 + 0.22, 0.0)
        else:
            mid = ln / 2
            q = 0.86
            rows = [(71.95, 73.80), (74.95, 76.85), (77.95, 79.75)]
            wins = [(mid + s * q - 0.52, mid + s * q + 0.52, *r) for s in (-1, 1) for r in rows]
            wall(F, 0, ln, [z0, *rows[0], *rows[1], *rows[2], f0 + 0.1], 0.54, wins, ("j", "j"), 1.08, c, [(f1, 1.5)] + [(r[0], 0.8) for r in rows], z0, depth=0.30)
            top = [(mid + s * q - 0.52, mid + s * q + 0.52, *CH.W23) for s in (-1, 1)]
            wall(F, 0, ln, [c1 - 0.05, *CH.W23, p0], 0.5, top, ("j", "j"), 1.08, c, [(p0, 1.2)], c1, depth=0.28)
            for s in (-1, 1):
                for r in rows:
                    put(WD[0], F, mid + s * q, r[0], -0.28, )
                put(WD[1], F, mid + s * q, CH.W23[0], -0.26)
            ring([CROWN[i], CROWN[(i + 1) % m]], [(0.0, 80.02), (0.04, 80.04), (0.04, 80.16), (0.12, 80.28), (0.12, 80.38), (0.0, 80.44)], c, False, wear=0.3, caps=False)
    seal(CROWN, z0, f0 + 0.2, c)
    seal(CROWN, c1 - 0.05, p0, c)
    ring(CROWN, [(0.0, f0), (0.03, f0 + 0.01), (0.03, f0 + 0.12), (0.075, f0 + 0.15), (0.075, f0 + 0.22), (0.0, f0 + 0.225)], c, wear=0.2)
    ring(CROWN, [(0.0, f0 + 0.2), (0.0, f1), (0.06, f1 + 0.04), (0.10, f1 + 0.14), (0.10, c0 + 0.10), (0.60, c0 + 0.12), (0.60, c0 + 0.08), (0.64, c0 + 0.08), (0.64, c0 + 0.36), (0.67, c0 + 0.38)]
         + curve((0.67, c0 + 0.38), (0.86, c0 + 0.66), -0.25, 4) + [(0.87, c0 + 0.67), (0.87, c0 + 0.75), (0.45, c1 - 0.10), (0.0, c1)], c, wear=0.6, step=0.3)
    # the pediments' bed runs on round the corners as a cornice, with a palmette every metre
    ring(CROWN, [(0.0, p0 - 0.02), (0.05, p0), (0.05, p0 + 0.07), (0.14, p0 + 0.15), (0.14, p0 + 0.22), (0.0, p0 + 0.28)], c, wear=0.4)
    z = p0 + 0.28
    for k in range(4):
        pts = [CH.turn(k, CH.BREAK, CH.H7C), CH.turn(k, CH.BREAK, CH.H7C - CH.RET), CH.turn(k, CH.H7C - CH.RET, CH.BREAK), CH.turn(k, CH.H7C, CH.BREAK)]
        ring(pts, [(0.0, z), (0.10, z + 0.04), (0.36, z + 0.06), (0.36, z + 0.20), (0.40, z + 0.22)] + curve((0.40, z + 0.22), (0.54, z + 0.42), -0.25, 3) + [(0.55, z + 0.48), (0.2, z + 0.56), (-0.3, z + 0.56)], c, False, wear=0.55)
        F, ln = between(pts[1], pts[2])
        for i in range(4):
            put(PALMETTE, F, ln * (i + 0.5) / 4, z + 0.52, 0.30, 0.92, RNG.uniform(0.94, 1.02))
        for a, b in ((pts[0], pts[1]), (pts[2], pts[3])):
            E, le = between(a, b)
            put(PALMETTE, E, le / 2, z + 0.52, 0.30, 0.92)
    deck(inset(CROWN, 0.05), z + 0.50, (158, 154, 146))


def pediment(k, F):
    c = CH.TERRA
    p0, ap = CH.PED + 0.28, CH.APEX
    half = CH.BREAK + 0.02
    rise = ap - p0 - 0.35
    T = Face(F.p(0, 0, -0.08), F.U[:2])
    T.poly("Stone", [(-half, p0 - 0.05, 0), (half, p0 - 0.05, 0), (0, p0 + rise + 0.3, 0)], L(c) * 0.90, 0.2)
    put(TYMPANUM, T, 0, p0 + 0.02, 0.0)
    # the raking cornices
    sl = math.atan2(rise, half)
    prof = [(0.0, -0.08), (0.0, 0.03), (0.10, 0.08), (0.12, 0.34), (0.26, 0.36), (0.28, 0.40)] + [(o, d) for d, o in curve((0.40, 0.28), (0.54, 0.42), -0.25, 3)] + [(0.48, 0.55), (0.54, 0.20)]
    for s in (-1, 1):
        n = 26
        path = []
        for i in range(n + 1):
            t = i / n
            u = s * (half + 0.40) * (1 - t)
            v = p0 + rise * (1 - abs(u) / half)
            ou, ov = (0.0, 1 / math.cos(sl)) if i in (0, n) else (s * math.sin(sl), math.cos(sl))
            if i in (0, n):
                ov = 1.0 / math.cos(sl)
            path.append((u, v, ou, ov))
        if s > 0:
            pass
        else:
            path = list(reversed(path))
        # path_sweep wants the way out to the left of travel reversed: from the right foot up, then down to the left
        path_sweep(F, path, prof, c, alpha=0.2, wear=lambda u, v: 0.45 * streak(u * 1.3 + F.seed))
        loop = [(d, o) for o, d in prof] + [(-0.08, 0.54)]
        u = s * (half + 0.40)
        v = p0 + rise * (1 - abs(u) / half)
        k1 = 1 / math.cos(sl)
        for t in tessellate_polygon([[Vector((d, o, 0)) for d, o in loop]]):
            F.poly("Stone", [(u, v + loop[q][1] * k1, loop[q][0]) for q in t], L(c), 0.2, want=(s, 0, 0))
        # and the little roof behind, down to the crown's deck
        y = lambda u: p0 + rise * (1 - abs(u) / half) + 0.52 * k1  # noqa: E731
        for (a, b) in ((0.0, 0.5), (0.5, 1.0)):
            ua, ub = s * (half + 0.40) * a, s * (half + 0.40) * b
            F.poly("Stucco", [(ua, y(ua), 0.22), (ub, y(ub), 0.22), (ub, y(ub), -2.6), (ua, y(ua), -2.6)], L((150, 148, 142)), 0.6, want=(0, 1, 0))
        for i in range(6):                                       # palmettes up the slope
            u = s * (half + 0.10) * (1 - (i + 0.02) / 5.6)
            put(PALMETTE, F, u, y(u) - 0.06, 0.30, 0.92, RNG.uniform(0.94, 1.02))
    put(PALMETTE, F, 0, p0 + rise + 0.52, 0.32, 1.12)


# --- The attic, and the stepped roof of lead ----------------------------------------------------------------------------------------------
def roof():
    c = CH.TERRA
    A = octagon(CH.HA, CH.PA)
    z0, zt = CH.PED + 0.6, CH.EAVE
    m = len(A)
    for i in range(m):
        F, ln = between(A[i], A[(i + 1) % m])
        mid = ln / 2
        wide = i % 2 == 0
        cs = [mid + x for x in ((-5.0, -2.5, 0, 2.5, 5.0) if wide else (0.0,))]
        w = 0.56
        holes = [(u - w, u + w, *CH.W24) for u in cs] + ([] if wide else [(mid - 0.62, mid + 0.62, 86.85, 87.35)])
        wall(F, 0, ln, [z0, 86.85, 87.35, *CH.W24, zt], 0.5, holes, ("j", "j"), 1.08, c, [(zt, 1.5), (CH.W24[0], 1.2)], z0, depth=0.30)
        for u in cs:
            put(WD[2], F, u, CH.W24[0], -0.28)
        if not wide:
            F.flat("Enamel", mid - 0.62, mid + 0.62, 86.85, 87.35, -0.28, (30, 29, 28), 0.7)
        else:                                                    # a carved drop by each end
            for s in (-1, 1):
                put(PALMETTE, F, mid + s * 6.35, 88.7, 0.0, 1.1)
    seal(A, z0, zt, c)
    e = CH.EAVE
    ring(A, [(0.0, e - 0.42), (0.05, e - 0.40), (0.05, e - 0.30), (0.0, e - 0.28)], c, wear=0.3)
    ring(A, [(0.0, e - 0.02), (0.06, e), (0.10, e + 0.16), (0.34, e + 0.20), (0.34, e + 0.32), (0.42, e + 0.44), (0.42, e + 0.50), (0.0, e + 0.54), (-0.4, e + 0.54)], c, wear=0.5, step=0.3)
    E = octagon(CH.HA + 0.18, CH.PA + 0.08)
    for i in range(m):
        F, ln = between(E[i], E[(i + 1) % m])
        n = 12 if i % 2 == 0 else 3
        for j in range(n):
            put(SWAG[0 if i % 2 == 0 else 1], F, ln * (j + 0.5) / n, e + 0.46, 0.0, tint=RNG.uniform(0.95, 1.03))
    # the lead: a tall first tier, then fifteen steps, each of sheets with rolled seams
    n = CH.TIERS
    h0, h1 = CH.HA + 0.02, 1.25
    zs = [CH.TIER0 - 0.9, CH.TIER1] + [CH.TIER1 + (CH.TOP - CH.TIER1) * (i + 1) / n for i in range(n)]
    for i in range(n + 1):
        h = h0 + (h1 - h0) * i / n
        p = h * (CH.PA / CH.HA) * (1 - 0.10 * i / n)
        nxt = h0 + (h1 - h0) * (i + 1) / n
        O = octagon(h, p)
        za, zb = zs[i], zs[i + 1]
        for j in range(8):
            F, ln = between(O[j], O[(j + 1) % 8], seed=i * 7.7)
            k = max(1, int(round(ln / 1.05)))
            tuck = h - nxt + 0.12
            for q in range(k):
                u0, u1 = ln * q / k, ln * (q + 1) / k
                t = tone(CH.LEAD, 0.075, 0.012)
                dk = [dirty(t, 0.10 + 0.30 * streak(F.seed + u0 + 3), (92, 94, 96)), dirty(t, 0.10 + 0.30 * streak(F.seed + u1 + 3), (92, 94, 96))]
                lt = t * 1.10
                F.poly("Stucco", [(u0, za, 0), (u1, za, 0), (u1, zb - 0.05, 0), (u0, zb - 0.05, 0)], [dk[0], dk[1], lt, lt], 0.35)
                F.poly("Stucco", [(u0, zb - 0.05, 0.0), (u1, zb - 0.05, 0.0), (u1, zb - 0.05, 0.045), (u0, zb - 0.05, 0.045)], t * 0.7, 0.35, want=(0, -1, 0))
                F.poly("Stucco", [(u0, zb - 0.05, 0.045), (u1, zb - 0.05, 0.045), (u1, zb, 0.035), (u0, zb, 0.035)], lt, 0.35)
                s0 = tuck * 0.42 if j % 2 == 0 else tuck * 0.42
                a, b = (u0 + (s0 if q == 0 else 0), u1 - (s0 if q == k - 1 else 0))
                if b > a:
                    F.poly("Stucco", [(u0, zb, 0.035), (u1, zb, 0.035), (b, zb + 0.03, -tuck), (a, zb + 0.03, -tuck)], t * 1.04, 0.45, want=(0, 1, 0))
                if q:
                    F.tube("Stucco", [(u0, za, 0.01), (u0, zb - 0.03, 0.01), (u0, zb + 0.01, -0.02), (u0, zb + 0.03, -tuck + 0.1)], 0.022, t * 1.05, 0.35, 5)
            F.tube("Stucco", [(0, za, 0), (0, zb, 0.02)], 0.035, L(CH.LEAD) * 1.05, 0.35, 6)
            if i == 3 and j % 2 == 0:                            # the vents let into the third step
                for s in (-1.8, 0, 1.8):
                    F.bar("Enamel", ln / 2 + s - 0.8, ln / 2 + s + 0.8, za + 0.12, zb - 0.22, 0.0, 0.03, (40, 41, 43), 0.6, "FLRTB")
                    for x in range(1, 8):
                        F.bar("Enamel", ln / 2 + s - 0.8 + 0.2 * x - 0.01, ln / 2 + s - 0.8 + 0.2 * x + 0.01, za + 0.12, zb - 0.22, 0.03, 0.05, (110, 112, 114), 0.6, "FLR")
    # a rod of the lightning conductor up each hip's corner
    for j in range(8):
        for i in (3, 7, 11):
            h = h0 + (h1 - h0) * i / n
            p = h * (CH.PA / CH.HA) * (1 - 0.10 * i / n)
            x, y = octagon(h, p)[j]
            tube("Enamel", [(x, y, zs[i + 1]), (x, y, zs[i + 1] + 0.75)], 0.014, (150, 150, 146), 0.4, 4)
    # the lantern: louvred on all four sides, a low roof, a turned finial
    z0, z1 = CH.TOP - 0.1, CH.LANTERN
    h, p = 1.02, 0.62
    O = octagon(h, p)
    for j in range(8):
        F, ln = between(O[j], O[(j + 1) % 8])
        F.flat("Stucco", 0, ln, z0, z1, -0.05, L(CH.LEAD) * 0.5, 0.35)
        for a, b in ((0, 0.10), (ln - 0.10, ln)):
            F.bar("Stucco", a, b, z0, z1, -0.05, 0.03, L(CH.LEAD), 0.35, "FLR")
        for a, b in ((z0, z0 + 0.32), (z1 - 0.18, z1)):
            F.bar("Stucco", 0, ln, a, b, -0.05, 0.035, L(CH.LEAD), 0.35, "FTB")
        for q in range(9):
            z = z0 + 0.36 + q * 0.145
            F.poly("Stucco", [(0.1, z, 0.03), (ln - 0.1, z, 0.03), (ln - 0.1, z + 0.12, -0.05), (0.1, z + 0.12, -0.05)], L(CH.LEAD) * 0.9, 0.35, want=(0, 1, 1))
    ring(O, [(0.03, z1 - 0.02), (0.18, z1 + 0.05), (0.18, z1 + 0.13), (0.0, z1 + 0.20), (-0.30, z1 + 0.42), (-0.62, z1 + 0.70), (-0.80, z1 + 0.88)], L(CH.LEAD), kind="Stucco", alpha=0.35)
    s = CH.SPIRE
    lathe("Stucco", (0, 0), [(0.30, s - 0.05), (0.24, s + 0.05), (0.12, s + 0.12), (0.10, s + 0.20), (0.20, s + 0.30), (0.24, s + 0.42), (0.20, s + 0.54), (0.09, s + 0.60), (0.11, s + 0.66), (0.05, s + 0.72), (0.0, CH.FINIAL)], L((176, 178, 176)), 0.35, 14)


# --- The terrace, its steps and the street ----------------------------------------------------------------------------------------------------
def step_run(k, u0, u1, d0, z0, z1, n, tread, wrap=(0.0, 0.0), colour=None, clear=0):
    """n risers up from z0 to z1 on front k; the top nosing at d0 from the centre, the rest going out.
    wrap: how much each lower step is longer at its left and right ends (steps that turn the corner)."""
    F = front(k, 0.0)
    c = colour or CH.STEP
    r = (z1 - z0) / n
    for i in range(n):                                           # i = 0 the top riser
        d = d0 + tread * i
        zt = z1 - r * i
        a, b = u0 - wrap[0] * max(0, i - clear), u1 + wrap[1] * max(0, i - clear)
        F.poly("Stucco", [(a, zt - r, d - 0.012), (b, zt - r, d - 0.012), (b, zt - 0.012, d - 0.012), (a, zt - 0.012, d - 0.012)], (74, 70, 64), 0.5)
        F.poly("Stucco", [(a, zt - 0.012, d - 0.012), (b, zt - 0.012, d - 0.012), (b, zt - 0.012, d - tread - 0.3), (a, zt - 0.012, d - tread - 0.3)], (74, 70, 64), 0.5, want=(0, 1, 0))
        cnt = max(1, int(round((b - a) / 2.05)))
        off = 0.0 if i % 2 else 0.5
        us = [a] + [a + (b - a) * (q + off) / cnt for q in range(cnt + 1) if 0.2 < (b - a) * (q + off) / cnt < b - a - 0.2] + [b]
        for x0, x1 in zip(us[:-1], us[1:]):
            t = tone(c, 0.075, 0.015)
            f = 0.08 + 0.34 * vn(x0 * 0.7 + i * 3.1) + 0.16 * streak(x0 + i)
            t = dirty(t, f)
            g = 0.004
            F.poly("Stucco", [(x0 + g, zt - r, d), (x1 - g, zt - r, d), (x1 - g, zt - 0.02, d), (x0 + g, zt - 0.02, d)], [t * 0.44, t * 0.44, t * 0.80, t * 0.80], 0.45)
            F.poly("Stucco", [(x0 + g, zt - 0.02, d), (x1 - g, zt - 0.02, d), (x1 - g, zt, d - 0.02), (x0 + g, zt, d - 0.02)], t * 1.08, 0.4, normals=[(0, 0.5, 0.85)] * 4)
            back = d0 - 0.45 if i == 0 else d - tread - 0.02
            F.poly("Stucco", [(x0 + g, zt, d - 0.02), (x1 - g, zt, d - 0.02), (x1 - g, zt, back), (x0 + g, zt, back)], [t, t, t * 0.80, t * 0.80], 0.45, want=(0, 1, 0))
        for s, x, w in ((-1, a, wrap[0]), (1, b, wrap[1])):      # its ends
            deep = d0 - 6.0
            F.poly("Stucco", [(x, zt - r, d), (x, zt - r, deep), (x, zt, deep), (x, zt, d)], tone(c, 0.05) * 0.85, 0.45, want=(s, 0, 0))
            if w and i:
                q = sorted((x, x - s * w))
                F.poly("Stucco", [(q[0], zt, d - tread), (q[1], zt, d - tread), (q[1], zt, deep), (q[0], zt, deep)], tone(c, 0.06) * 0.95, 0.45, want=(0, 1, 0))


def slabs(x0, x1, y0, y1, z, size, colours, spread=0.06, kind="Stucco", alpha=0.4, skip=None, gap=0.006, under=(70, 66, 60), jitter=False):
    """Paving in slabs, over a dark bed that shows as the joints."""
    sx, sy = size if isinstance(size, tuple) else (size, size)
    nx, ny = max(1, int(round((x1 - x0) / sx))), max(1, int(round((y1 - y0) / sy)))
    dx, dy = (x1 - x0) / nx, (y1 - y0) / ny
    for i in range(nx):
        for j in range(ny):
            a, b = x0 + i * dx, y0 + j * dy
            if skip and skip(a + dx / 2, b + dy / 2):
                continue
            c = colours[RNG.randrange(len(colours))]
            c = dirty(tone(c, spread, 0.02), 0.05 + 0.22 * max(0.0, vn(a * 0.31 + b * 0.77 + 50) - 0.4), (84, 80, 72))
            if skip is None:                                     # (piece by piece: courthouse.settle() bends the pavement)
                G.poly(kind, [(a, b, z - 0.012), (a + dx, b, z - 0.012), (a + dx, b + dy, z - 0.012), (a, b + dy, z - 0.012)], under, alpha, want=(0, 0, 1))
            G.poly(kind, [(a + gap, b + gap, z), (a + dx - gap, b + gap, z), (a + dx - gap, b + dy - gap, z), (a + gap, b + dy - gap, z)], c, alpha, want=(0, 0, 1))


def terrace():
    c = CH.CONC
    w, e, s, n, z = CH.T_W, CH.T_E, CH.T_S, CH.T_N, CH.TERRACE
    h = CH.H1
    # slate in a random checker of greens, greys and purples
    strips = [(w, e, s + 0.3, -h), (w, e, h, n - 0.3), (w + 1.5, -h, -h, h), (h, e - 1.5, -h, h)]
    for sgn, x0, x1 in ((-1, w, w + 1.5), (1, e - 1.5, e)):      # the outer edge, where the side stairs are let in
        v = -h
        for m, hw in sorted((m, hw) for sd, m, hw in CH.SIDE_STEPS if sd == sgn):
            strips.append((x0, x1, v, m - hw))
            v = m + hw
        strips.append((x0, x1, v, h))
    for q in strips:
        slabs(*q, z, 0.61, CH.SLATES, 0.09)
        G.poly("Stucco", [(q[0], q[2], z - 0.008), (q[1], q[2], z - 0.008), (q[1], q[3], z - 0.008), (q[0], q[3], z - 0.008)], (84, 86, 82), 0.5, want=(0, 0, 1))
    r, t = 10, 0.375
    up, ut = 12, 0.32
    # the great flights, north and south, and the ones up to the portico
    step_run(0, -CH.STEPS, CH.STEPS, -s, 0.0, z, r, t)
    step_run(2, -CH.STEPS, CH.STEPS, n, 0.0, z, r, t)
    a = CH.ANTA[1] + 0.35
    step_run(2, -a, a, h + 0.26, z, CH.FLOOR, up, ut, (ut, ut))
    step_run(0, -10.9, a, h + 0.26, z, CH.FLOOR, up, ut, (0.0, ut))
    ramp()
    # the terrace's outer wall and balustrade, broken by the side stairs
    def side(x, sgn, k):
        F = front(k, abs(x))
        cuts = sorted((sgn * m, hw) for sd, m, hw in CH.SIDE_STEPS if sd == sgn)      # u along the front runs with +v on the east, against it on the west
        lo, hi = (s, n) if sgn > 0 else (-n, -s)
        gu, gw = CH.GARAGE[sgn][0] * sgn, CH.GARAGE[sgn][1]
        at_ = lo
        spans = []
        for m, hw in cuts:
            spans.append((at_, m - hw))
            at_ = m + hw
            step_run(k, m - hw, m + hw, abs(x) - 0.95, 0.0, z, r, 0.30, (0.30, 0.30), None, 3)
            for x0 in (m - hw, m + hw):                          # the cheeks where the stair is let in
                F.poly("Stucco", [(x0, 0, 0), (x0, 0, -1.5), (x0, z, -1.5), (x0, z, 0)], tone(c), 0.4, want=(1 if x0 < m else -1, 0, 0))
        spans.append((at_, hi))
        for a0, a1 in spans:
            holes = [(gu - gw, gu + gw, 0.0, z)] if a0 < gu < a1 else []
            V = weather(F, [(z, 1.4)], 0.0, 0.5)
            courses(F, a0, a1, [0.0, 0.46, 0.98, z - 0.14], [(q[0], q[1], -0.1, z) for q in holes], [], 1.7, FINE, c, V, ("c", "c"))
            for b0, b1 in ((a0, gu - gw - 1.9), (gu + gw + 1.9, a1)) if holes else ((a0, a1),):
                ring([F.p(b0, 0, 0)[:2], F.p(b1, 0, 0)[:2]], [(0.0, z - 0.16), (0.06, z - 0.12), (0.06, z), (-0.30, z + 0.01)], c, False, wear=0.6, kind="Stucco", alpha=0.45)
                fence(F.p(b0, 0, 0)[:2], F.p(b1, 0, 0)[:2], z)
            if holes:
                garage(k, F, gu, gw)
    side(e, 1, 1)
    side(w, -1, 3)
    # the pedestals at the great steps' ends, the building's name on the front ones, and the corners' balustrade
    for k, d, x0, x1 in ((0, -s, w, e), (2, n, -e, -w)):
        F = front(k, d)
        for sg, end in ((-1, x0), (1, x1)):
            a0, a1 = sorted((sg * CH.STEPS, sg * (CH.STEPS + 2.6)))
            top = 2.45
            F.bar("Stucco", a0, a1, 0.0, 0.30, -2.0, 1.36, tone(c), 0.5, "FLRT")
            P = Face(F.p(0, 0, 1.30), F.U[:2], F.seed)
            courses(P, a0 + 0.05, a1 - 0.05, [0.30, 0.95, 1.62, top - 0.16], [], [], 1.3, FINE, c, weather(P, [(top, 1.2)], 0.0, 0.5), ("c", "c"))
            F.bar("Stucco", a0 + 0.05, a1 - 0.05, 0.30, top - 0.16, -1.9, 1.30, tone(c), 0.45, "LRK")
            F.bar("Stucco", a0 - 0.02, a1 + 0.02, top - 0.16, top, -1.97, 1.38, tone(c), 0.45, "FLRKTB")
            m = (a0 + a1) / 2
            P.bar("Enamel", m - 0.98, m + 0.98, 1.28, 2.02, 0.0, 0.05, (38, 40, 40), 0.45, "FLRTB")
            for line, v, cap in (("DADE COUNTY", 1.76, 0.135), ("COURTHOUSE", 1.55, 0.135), ("1928", 1.37, 0.10)):
                letters(P, line, m, v, cap, 0.056, (196, 186, 160), wide=1.0)
            b0, b1 = sorted((sg * (CH.STEPS + 2.6), end))
            if b1 - b0 > 0.5:
                courses(F, b0, b1, [0.0, 0.46, 0.98, z - 0.14], [], [], 1.7, FINE, c, weather(F, [(z, 1.4)], 0.0, 0.5), ("c", "c"))
                ring([F.p(b0, 0, 0)[:2], F.p(b1, 0, 0)[:2]], [(0.0, z - 0.16), (0.06, z - 0.12), (0.06, z), (-0.30, z + 0.01)], c, False, wear=0.6, kind="Stucco", alpha=0.45)
                fence(F.p(b0, 0, 0)[:2], F.p(b1, 0, 0)[:2], z)
    # handrails of bent steel on the steps
    for k, d in ((0, -s), (2, n)):
        F = front(k, d)
        for u in (-6.2, 11.0) if k == 0 else (4.2, -14.0):
            for x in (u, u + 0.001):
                pts = [(x, z + 0.95, -0.55), (x, z + 0.95, 0.0), (x, 0.95, 3.75), (x, 0.95, 4.1), (x, 0.62, 4.1), (x, 0.62, 3.8)]
                F.tube("Enamel", pts, 0.024, (150, 150, 146), 0.35, 6)
                break
            for q in (0.0, 1.85, 3.75):
                zz = z - min(9, math.floor(q / t + 0.01)) * z / 10
                F.tube("Enamel", [(u, max(0, zz - 0.15), q), (u, z + 0.95 - z * q / 3.75, q)], 0.022, (150, 150, 146), 0.35, 6)
        U = front(k, h)
        for u in ((-1.1, 9.3) if k == 0 else (1.5,)):
            hh = CH.FLOOR - z
            U.tube("Enamel", [(u, CH.FLOOR + 0.92, -0.2), (u, CH.FLOOR + 0.92, 0.26), (u, z + 0.92, 3.9), (u, z + 0.92, 4.2), (u, z + 0.6, 4.2)], 0.024, (150, 150, 146), 0.35, 6)
            for q in (0.1, 2.0, 3.9):
                U.tube("Enamel", [(u, CH.FLOOR - hh * max(0, q - 0.26) / 3.64 - 0.1, q), (u, CH.FLOOR + 0.92 - hh * max(0, q - 0.26) / 3.64, q)], 0.022, (150, 150, 146), 0.35, 6)


def ramp():
    """The accessible ramp up to the south portico from the west, inside solid panelled walls."""
    F = front(0, CH.H1)
    c = CH.GRANITE
    z0, z1 = CH.TERRACE, CH.FLOOR
    u0, u1, turn_, out, inn = -25.2, -10.9, -14.4, 2.35, 0.18
    y = lambda u: z0 + 0.10 + (z1 - z0 - 0.10) * min(1.0, (u - u0) / (turn_ - u0))  # noqa: E731
    F.poly("Stucco", [(u0, y(u0), inn), (turn_, y(turn_), inn), (turn_, y(turn_), out), (u0, y(u0), out)], L((168, 164, 154)), 0.5, want=(0, 1, 0))
    F.poly("Stucco", [(turn_, z1, 0), (u1, z1, 0), (u1, z1, out), (turn_, z1, out)], L((168, 164, 154)), 0.5, want=(0, 1, 0))
    n = 7
    for i in range(n):
        a, b = u0 + (u1 - u0) * i / n, u0 + (u1 - u0) * (i + 1) / n
        ta, tb = y(a) + 0.95, y(b) + 0.95
        t = tone(c, 0.05)
        F.poly("Stone", [(a, z0, out), (b, z0, out), (b, tb, out), (a, ta, out)], [dirty(t, 0.25), dirty(t, 0.25), t, t], 0.2)
        F.poly("Stone", [(b, z0, out - 0.26), (a, z0, out - 0.26), (a, ta, out - 0.26), (b, tb, out - 0.26)], t, 0.2)
        m0, m1, ya, yb = a + 0.28, b - 0.12, y(a), y(b)
        F.poly("Stone", [(m0, ya + 0.12, out + 0.035), (m1, yb + 0.12, out + 0.035), (m1, yb + 0.72, out + 0.035), (m0, ya + 0.72, out + 0.035)], tone(c, 0.04), 0.2)
        for p, q, w in (((m0, ya + 0.12), (m1, yb + 0.12), (0, -1, 0)), ((m1, yb + 0.12), (m1, yb + 0.72), (1, 0, 0)), ((m1, yb + 0.72), (m0, ya + 0.72), (0, 1, 0)), ((m0, ya + 0.72), (m0, ya + 0.12), (-1, 0, 0))):
            F.poly("Stone", [(*p, out), (*q, out), (*q, out + 0.035), (*p, out + 0.035)], L(c) * 0.9, 0.2, want=w)
        F.bar("Stone", a, a + 0.16, z0, ta - 0.02, out, out + 0.06, tone(c), 0.2, "FLRT")
        # the coping, following the slope
        for (d0, z_0), (d1, z_1), w in (((out + 0.09, 0.0), (out + 0.09, 0.14), (0, 0, 1)), ((out + 0.09, 0.14), (out - 0.35, 0.14), (0, 1, 0)), ((out - 0.35, 0.14), (out - 0.35, 0.0), (0, 0, -1)), ((out - 0.35, 0.0), (out + 0.09, 0.0), (0, -1, 0))):
            F.poly("Stone", [(a, ta + z_0, d0), (b, tb + z_0, d0), (b, tb + z_1, d1), (a, ta + z_1, d1)], tone(c, 0.03), 0.2, want=w)
    for u, s in ((u0, -1), (u1, 1)):
        t = y(u) + 1.09
        F.bar("Stone", u - 0.17, u + 0.17, z0, t, out - 0.35, out + 0.09, tone(c), 0.2, "FLRTK")
    F.bar("Stone", u1 - 0.24, u1, z0, z1 + 0.95, 0.30, out, tone(c), 0.2, "FLRT")
    F.poly("Stone", [(u1, z0, 0), (u1, z0, out), (u1, z1, out), (u1, z1, 0)], L(c), 0.2, want=(1, 0, 0))
    for u in (-23.4,):                                            # the fire department's red pipes
        F.bar("Enamel", u - 0.32, u + 0.32, 2.30, 2.52, 0.18, 0.21, (190, 36, 30), 0.4, "FLRTB")
        for s in (-1, 1):
            lathe_out(F, u + s * 0.15, 2.02, [(0.075, 0.16), (0.075, 0.34), (0.09, 0.35), (0.09, 0.39), (0.0, 0.40)], (150, 104, 48), "Enamel", 10, 0.35)


def garage(k, F, u, hw):
    """The way down to the garage: a roll-down grille under the terrace, side walls, a raised landing over."""
    c = CH.CONC
    top = 2.15
    F.bar("Enamel", u - hw, u + hw, 0.0, top, -3.2, -3.1, (18, 18, 18), 0.8, "F")
    F.poly("Enamel", [(u - hw, 0.02, -3.2), (u + hw, 0.02, -3.2), (u + hw, 0.02, 0.2), (u - hw, 0.02, 0.2)], (92, 90, 86), 0.8, want=(0, 1, 0))
    for s in (-1, 1):
        F.poly("Stucco", [(u + s * hw, 0, 0), (u + s * hw, 0, -3.2), (u + s * hw, top, -3.2), (u + s * hw, top, 0)], L((120, 114, 104)), 0.5, want=(-s, 0, 0))
        q = sorted((u + s * hw, u + s * (hw + 0.28)))
        F.bar("Stucco", q[0], q[1], 0.0, 1.05, 0.0, 2.3, tone(c), 0.5, "FLRT")
        F.bar("Enamel", u + s * (hw - 0.12) - 0.05, u + s * (hw - 0.12) + 0.05, 0, 1.2, 0.35, 0.45, (226, 178, 40), 0.5, "FLRT")
    n = int(2 * hw / 0.09)
    for i in range(n + 1):
        x = u - hw + 2 * hw * i / n
        F.tube("Enamel", [(x, 0.02, -0.55), (x, top - 0.32, -0.55)], 0.009, (58, 50, 44), 0.6, 4)
    for i in range(11):
        F.tube("Enamel", [(u - hw, 0.05 + 0.18 * i, -0.55), (u + hw, 0.05 + 0.18 * i, -0.55)], 0.009, (58, 50, 44), 0.6, 4)
    F.bar("Enamel", u - hw - 0.05, u + hw + 0.05, top - 0.34, top + 0.02, -0.4, 0.06, (150, 148, 142), 0.45, "FLRTB")
    # the landing raised over it, reached by a few steps; its balustrade cants back to the rest
    zt = CH.TERRACE
    r0, r1 = u - hw - 0.55, u + hw + 0.55
    hh = 0.72
    F.bar("Stucco", r0, r1, zt - 0.17, zt + hh, -3.4, -0.02, tone(c), 0.45, "FLRTK")
    ring([F.p(r0, 0, 0)[:2], F.p(r1, 0, 0)[:2]], [(0.0, zt + hh - 0.14), (0.05, zt + hh - 0.12), (0.05, zt + hh), (-0.3, zt + hh + 0.01)], c, False, wear=0.6, kind="Stucco", alpha=0.45)
    fence(F.p(r0, 0, 0)[:2], F.p(r1, 0, 0)[:2], zt + hh)
    for s in (-1, 1):
        a, b = u + s * (hw + 0.55), u + s * (hw + 1.9)
        p, q = (F.p(b, 0, 0)[:2], F.p(a, 0, 0)[:2]) if s < 0 else (F.p(a, 0, 0)[:2], F.p(b, 0, 0)[:2])
        E, ln = between(p, q)
        lo, hi = (zt, zt + hh) if s < 0 else (zt + hh, zt)
        for d, w in ((-0.05, (0, 0, 1)), (-0.23, (0, 0, -1))):
            E.poly("Stucco", [(0, zt - 0.17, d), (ln, zt - 0.17, d), (ln, hi + 0.86, d), (0, lo + 0.86, d)], tone(c, 0.02), 0.45, want=w)
        for (d0, y0), (d1, y1), w in (((0.01, 0.84), (0.01, 0.98), (0, 0, 1)), ((0.01, 0.98), (-0.29, 0.98), (0, 1, 0)), ((-0.29, 0.98), (-0.29, 0.84), (0, 0, -1))):
            E.poly("Stucco", [(0, lo + y0, d0), (ln, hi + y0, d0), (ln, hi + y1, d1), (0, lo + y1, d1)], tone(c, 0.02), 0.45, want=w)


def street():
    """Sidewalks: scored concrete on Flagler Street, 1st Avenue and Miami Court, grey-pink pavers on 1st Street."""
    w, e, s, n = CH.CURB_W, CH.CURB_E, CH.CURB_S, CH.CURB_N
    foot_s, foot_n = CH.T_S - 3.36, CH.T_N + 3.36
    pale = [(186, 180, 168), (180, 174, 162), (190, 184, 174)]
    z = 0.02
    slabs(w, e, s, CH.T_S + 0.05, z, (1.52, 1.52), pale, 0.05, under=(110, 104, 96))
    slabs(w, CH.T_W + 0.05, CH.T_S + 0.05, CH.T_N - 0.05, z, (1.27, 1.52), pale, 0.05, under=(110, 104, 96))
    slabs(CH.T_E - 0.05, e, CH.T_S + 0.05, CH.T_N - 0.05, z, (1.05, 1.52), pale, 0.05, under=(110, 104, 96))
    xs = [w, w + 1.5, w + 3.05, w + 4.05, *np.linspace(w + 8, e - 8, 15), e - 4.05, e - 3.05, e - 1.5, e]
    ys = [CH.T_N - 0.05, CH.T_N + 3.4, 0.5 * (CH.T_N + n), n - 4.05, n - 3.05, n - 1.5, n]
    for x0, x1 in zip(xs, xs[1:]):
        for y0, y1 in zip(ys, ys[1:]):
            G.poly("Ground", [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], (236, 214, 198), 0.30, want=(0, 0, 1))
    for k in range(20):                                          # a paler band by the curb
        x0, x1 = w + (e - w) * k / 20, w + (e - w) * (k + 1) / 20
        G.poly("Stucco", [(x0 + 0.006, n - 0.62, z + 0.006), (x1 - 0.006, n - 0.62, z + 0.006), (x1 - 0.006, n - 0.02, z + 0.006), (x0 + 0.006, n - 0.02, z + 0.006)], tone((186, 176, 164), 0.05), 0.45, want=(0, 0, 1))
    ring([(w, s), (e, s), (e, n), (w, n)], [(0.0, -0.13), (0.0, -0.01), (-0.02, 0.022), (-0.16, 0.024)], (168, 162, 152), kind="Stucco", alpha=0.5, step=1.5)
    for sgn, v0, v1 in CH.HEDGES:                                # the hedges' beds
        x = CH.T_W if sgn < 0 else CH.T_E
        a, b = sorted((x + sgn * 0.05, x + sgn * 1.75))
        for p0, p1, q0, q1 in ((a, b, v0 - 0.15, v0), (a, b, v1, v1 + 0.15), ((b, b + 0.15, v0 - 0.15, v1 + 0.15) if sgn > 0 else (a - 0.15, a, v0 - 0.15, v1 + 0.15))):
            block_(p0, p1, q0, q1, 0.0, 0.16, tone(CH.CONC), 0.5)
        G.poly("Ground", [(a, v0, 0.10), (b, v0, 0.10), (b, v1, 0.10), (a, v1, 0.10)], (96, 74, 56), 0.95, want=(0, 0, 1))
    for x, y in ((9.5, CH.CURB_N - 3.2), (-6.0, CH.CURB_N - 2.4), (-18.0, CH.CURB_S + 2.6)):      # pavement covers
        lathe("Enamel", (x, y), [(0.40, 0.022), (0.38, 0.034), (0.0, 0.034)], (72, 66, 60), 0.7, 20)


def block_(x0, x1, y0, y1, z0, z1, c, alpha=0.4, kind="Stucco"):
    F = Face((x0, y0, 0), (1, 0))
    F.bar(kind, 0, x1 - x0, z0, z1, -(y1 - y0), 0, c, alpha, "FLRTK")


def hedges():
    """Clipped hedges of small glossy leaves, thousands of them over a dark, uneven heart."""
    rnd = np.random.RandomState(12)
    for sgn, v0, v1 in CH.HEDGES:
        x = CH.T_W if sgn < 0 else CH.T_E
        a, b = sorted((x + sgn * 0.30, x + sgn * 1.55))
        top = 1.22
        ln = v1 - v0
        nx, ny = 7, int(ln / 0.22)                               # the heart: a lumpy box
        dark = L((26, 36, 16))
        lump = lambda p, q: 0.07 * (vn(p * 2.1 + q * 1.3 + 9 * sgn) - 0.5) + 0.05 * (vn(p * 5.7 - q * 3.1 + 40) - 0.5)  # noqa: E731
        rows = [("top", a, b)] + [("x", a, -1), ("x", b, 1)]
        for kind, p, q in rows:
            for j in range(ny):
                y0, y1 = v0 + ln * j / ny, v0 + ln * (j + 1) / ny
                for i in range(nx):
                    if kind == "top":
                        xs = p + (q - p) * i / nx, p + (q - p) * (i + 1) / nx
                        Q = [(xs[0], y0), (xs[1], y0), (xs[1], y1), (xs[0], y1)]
                        G.poly("Leaf", [(u, v, top - 0.08 + lump(u, v)) for u, v in Q], dark, 0.5, want=(0, 0, 1))
                    else:
                        zs = 0.1 + (top - 0.16) * i / nx, 0.1 + (top - 0.16) * (i + 1) / nx
                        Q = [(y0, zs[0]), (y1, zs[0]), (y1, zs[1]), (y0, zs[1])]
                        G.poly("Leaf", [(p - q * 0.07 + q * lump(u, v), u, v) for u, v in Q], dark, 0.5, want=(q, 0, 0))
        for y, s in ((v0 + 0.06, -1), (v1 - 0.06, 1)):
            G.poly("Leaf", [(a, y, 0.1), (b, y, 0.1), (b, y, top - 0.08), (a, y, top - 0.08)], dark, 0.5, want=(0, s, 0))
        # the leaves
        parts_ = (("t", ln * (b - a), 330), ("x-", ln * (top - 0.1), 230), ("x+", ln * (top - 0.1), 230), ("y-", (b - a) * top, 230), ("y+", (b - a) * top, 230))
        for f, area, dens in parts_:
            n = int(area * dens)
            u, v, d = rnd.rand(n), rnd.rand(n), rnd.normal(0, 0.035, n)
            nrm = {"t": (0, 0, 1), "x-": (-1, 0, 0), "x+": (1, 0, 0), "y-": (0, -1, 0), "y+": (0, 1, 0)}[f]
            if f == "t":
                P = np.stack([a + (b - a) * u, v0 + ln * v, np.full(n, top)], 1)
            elif f[0] == "x":
                P = np.stack([np.full(n, a if f == "x-" else b), v0 + ln * u, 0.12 + (top - 0.1) * v], 1)
            else:
                P = np.stack([a + (b - a) * u, np.full(n, v0 if f == "y-" else v1), 0.12 + (top - 0.1) * v], 1)
            nn = np.array(nrm, float)
            lum = np.array([lump(p[0] + p[2], p[1]) for p in P])
            P = P + nn * (d + lum - 0.02)[:, None]
            out = nn + rnd.normal(0, 0.55, (n, 3))
            out /= np.linalg.norm(out, axis=1, keepdims=True)
            ax = np.cross(out, rnd.normal(0, 1, (n, 3)))
            ax /= np.linalg.norm(ax, axis=1, keepdims=True)
            bx = np.cross(out, ax)
            size = rnd.uniform(0.030, 0.052, n)[:, None]
            tip, foot = P + ax * size, P - ax * size
            l_, r_ = P + bx * size * 0.42 - out * 0.006, P - bx * size * 0.42 - out * 0.006
            tri = np.stack([foot, r_, tip, foot, tip, l_], 1).reshape(-1, 3)
            shade = rnd.uniform(0.65, 1.25, n) * (0.55 + 0.45 * np.clip(P[:, 2] / top, 0, 1))
            col = np.where((rnd.rand(n) < 0.12)[:, None], L((158, 172, 74))[None], L((98, 126, 48))[None]) * shade[:, None]
            C = np.concatenate([np.repeat(col, 6, 0), np.full((6 * n, 1), 0.5)], 1)
            N = np.repeat(out * 0.6 + nn * 0.4, 6, 0)
            N /= np.linalg.norm(N, axis=1, keepdims=True)
            BULK.setdefault("Leaf", []).append((tri, N, C, np.zeros((6 * n, 2))))


def terrace_lamp(x, y):
    """The terrace's bronze standards: a turned, fluted post and two hooded lanterns of purple glass."""
    k, z = CH.BRONZE, CH.TERRACE
    lathe("Enamel", (x, y), [(0.40, z), (0.40, z + 0.07), (0.32, z + 0.10), (0.30, z + 0.24), (0.34, z + 0.28), (0.24, z + 0.38), (0.20, z + 0.60), (0.24, z + 0.66), (0.24, z + 0.72), (0.16, z + 0.80), (0.13, z + 1.05), (0.16, z + 1.10), (0.115, z + 1.16),
                               (0.085, z + 3.05), (0.12, z + 3.09), (0.12, z + 3.15), (0.075, z + 3.22), (0.13, z + 3.36), (0.14, z + 3.46), (0.08, z + 3.56), (0.06, z + 3.95), (0.10, z + 4.02), (0.12, z + 4.12), (0.06, z + 4.22), (0.075, z + 4.28), (0.0, z + 4.44)], k, 0.6, 16)
    for i in range(10):
        t = 2 * PI * i / 10
        tube("Enamel", [(x + 0.112 * math.cos(t), y + 0.112 * math.sin(t), z + 1.2), (x + 0.084 * math.cos(t), y + 0.084 * math.sin(t), z + 3.02)], 0.013, k, 0.6, 3)
    for s in (-1, 1):
        at = lambda a, h: (x + a * s, y, z + h)  # noqa: E731
        tube("Enamel", [at(0.05, 3.40), at(0.16, 3.26), at(0.34, 3.22), at(0.50, 3.32), at(0.56, 3.50), at(0.56, 3.62)], [0.035, 0.034, 0.032, 0.030, 0.028, 0.03], k, 0.6, 7)
        tube("Enamel", [at(0.18 + 0.09 * math.cos(t), 3.42 + 0.09 * math.sin(t)) for t in np.linspace(-PI / 2, PI * 1.1, 10)], 0.014, k, 0.6, 4)
        c = at(0.56, 0)[:2]
        lathe("Enamel", c, [(0.0, z + 3.56), (0.06, z + 3.58), (0.12, z + 3.66), (0.19, z + 3.70), (0.19, z + 3.75), (0.15, z + 3.76)], k, 0.6, 12)
        lathe("Glass", c, [(0.145, z + 3.76), (0.185, z + 4.24)], CH.PURPLE, 0.66, 12)
        for i in range(12):
            t = 2 * PI * i / 12
            tube("Enamel", [(c[0] + 0.148 * math.cos(t), c[1] + 0.148 * math.sin(t), z + 3.74), (c[0] + 0.190 * math.cos(t), c[1] + 0.190 * math.sin(t), z + 4.26)], 0.009, k, 0.6, 3)
        lathe("Enamel", c, [(0.19, z + 4.22), (0.22, z + 4.25), (0.22, z + 4.30), (0.18, z + 4.33)], k, 0.6, 12)
        lathe("Enamel", c, [(0.18, z + 4.33), (0.16, z + 4.44), (0.09, z + 4.53), (0.0, z + 4.57)], (196, 194, 184), 0.5, 12)


def statue():
    """Henry M. Flagler in bronze, 2 m tall, coat and all, on a stepped block of dark granite."""
    x, y = CH.STATUE
    z = CH.TERRACE
    g = (62, 62, 62)
    for h, a, b in ((1.15, 0.0, 0.26), (0.98, 0.26, 0.40), (0.80, 0.40, 1.46), (0.90, 1.46, 1.60), (0.76, 1.60, 1.70)):
        block_(x - h, x + h, y - h, y + h, z + a, z + b, L(g), 0.3, "Stucco")
    F = Face((x, y - 0.81, 0), (1, 0))
    F.bar("Enamel", -0.36, 0.36, z + 0.52, z + 0.98, 0.0, 0.02, (120, 92, 52), 0.4, "FLRTB")
    z += 1.70
    mb = bpy.data.metaballs.new("man")
    mb.resolution = 0.055
    mb.threshold = 0.6
    ob = bpy.data.objects.new("man", mb)
    scene.collection.objects.link(ob)

    def ball(px, py, pz, r, sx=1.0, sy=1.0, sz=1.0):
        q = mb.elements.new(type="ELLIPSOID")
        q.co = (px, py, pz)
        q.radius = r * 1.75
        q.size_x, q.size_y, q.size_z = sx, sy, sz

    def limb(p, q, r0, r1, n=6, flat=1.0):
        for i in range(n + 1):
            t = i / n
            ball(*[p[j] + (q[j] - p[j]) * t for j in range(3)], r0 + (r1 - r0) * t, 1, flat, 1.0)
    for s in (-1, 1):
        limb((0.11 * s, 0.0, 0.92), (0.15 * s, -0.03 * s, 0.10), 0.115, 0.075, 8)
        ball(0.17 * s, -0.09 - 0.03 * s, 0.06, 0.09, 0.85, 1.6, 0.6)
    limb((0, 0, 0.88), (0, 0.0, 1.52), 0.19, 0.215, 6, 0.75)
    limb((-0.19, 0.02, 0.62), (-0.21, 0.01, 1.05), 0.10, 0.10, 4)       # the long coat's skirts
    limb((0.19, 0.02, 0.62), (0.21, 0.01, 1.05), 0.10, 0.10, 4)
    limb((0, 0.10, 0.62), (0, 0.08, 1.1), 0.15, 0.15, 4, 0.7)
    limb((-0.25, 0, 1.55), (0.25, 0, 1.55), 0.105, 0.105, 4)
    limb((-0.29, 0.0, 1.52), (-0.35, 0.03, 1.18), 0.085, 0.075, 5)
    limb((-0.35, 0.03, 1.18), (-0.33, -0.12, 0.92), 0.070, 0.055, 4)
    limb((0.29, 0.0, 1.52), (0.36, 0.04, 1.20), 0.085, 0.075, 5)
    limb((0.36, 0.04, 1.20), (0.20, -0.16, 1.12), 0.070, 0.055, 4)
    limb((0, 0, 1.62), (0, -0.01, 1.72), 0.075, 0.07, 2)
    ball(0, -0.01, 1.86, 0.115, 0.86, 1.0, 1.18)
    ball(0, -0.11, 1.84, 0.03)
    ball(0, -0.09, 1.79, 0.045, 1.4, 0.8, 0.6)
    me = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    me.calc_loop_triangles()
    V = np.array([v.co for v in me.vertices])
    N = np.array([v.normal for v in me.vertices])
    lo = V[:, 2].min()
    k = 2.55 / (V[:, 2].max() - lo)
    print("STATUE", len(V), "height", 2.0 / k)
    b0, b1 = L((58, 48, 36)), L((92, 110, 92))
    for t in me.loop_triangles:
        i = list(t.vertices)
        P = [((V[j][0]) * k + x, (V[j][1]) * k + y, (V[j][2] - lo) * k + z) for j in i]
        cs = [b0 * (1 - f) + b1 * f for f in (0.30 + 0.35 * vn(V[j][2] * 9 + V[j][0] * 7) for j in i)]
        G.poly("Enamel", P, cs, 0.5, normals=[N[j] for j in i])
    bpy.data.objects.remove(ob)


def flags():
    """Two white poles on the south terrace: the Stars and Stripes, and Florida's saltire."""
    for n, (x, y) in enumerate(CH.FLAGPOLES):
        z, top = CH.TERRACE, 19.2
        lathe("Stucco", (x, y), [(0.42, z), (0.42, z + 0.22), (0.36, z + 0.26), (0.0, z + 0.26)], CH.CONC, 0.4, 20)
        lathe("Enamel", (x, y), [(0.13, z + 0.2), (0.12, z + 0.5), (0.085, z + 0.6), (0.075, z + 7), (0.045, top)], (222, 222, 218), 0.35, 12)
        lathe("Enamel", (x, y), [(0.03, top), (0.10, top + 0.06), (0.11, top + 0.12), (0.07, top + 0.20), (0.0, top + 0.23)], (196, 158, 70), 0.3, 12)
        w, h = 2.75, 1.65
        nu, nv = 30, 26
        t0 = top - 0.15 - h if n == 0 else top - 0.15 - h
        a = math.radians(-24 + 9 * n)

        def at(u, v):
            q = u / w
            d = 0.16 * math.sin(q * 7.4 + v * 0.9 + n) * q ** 0.7 + 0.05 * math.sin(q * 15 + v * 2)
            r = u * 0.90
            return np.array([x + 0.06 + r * math.cos(a) - d * math.sin(a), y + r * math.sin(a) + d * math.cos(a), t0 + v - 0.42 * q ** 1.5 - 0.10 * math.sin(q * 5)])
        for i in range(nu):
            for j in range(nv):
                u0, u1, v0, v1 = w * i / nu, w * (i + 1) / nu, h * j / nv, h * (j + 1) / nv
                um, vm = (i + 0.5) / nu, (j + 0.5) / nv
                if n == 0:
                    c = (176, 30, 44) if (j // 2) % 2 == 0 else (240, 238, 232)
                    if um < 0.4 and j >= 12:
                        c = (40, 44, 92)
                        if (i % 2 == 1) and (j % 3 == 1):
                            c = (225, 225, 232)
                else:
                    c = (242, 240, 234)
                    if min(abs(um - vm), abs(um - 1 + vm)) < 0.10:
                        c = (184, 34, 40)
                    r = math.hypot((um - 0.5) * w, (vm - 0.5) * h)
                    if r < 0.34:
                        c = (196, 170, 96) if r > 0.26 else (96, 140, 150)
                q = [at(u0, v0), at(u1, v0), at(u1, v1), at(u0, v1)]
                nn = np.cross(q[1] - q[0], q[3] - q[0])
                G.poly("Fabric", q, c, 0.6, want=nn)
                back = nn / np.linalg.norm(nn) * 0.006
                G.poly("Fabric", [p - back for p in q], c, 0.6, want=-nn)


def planters():
    """The street's black bowl planters: a rim, a swelling body, earth in it."""
    for x, y, r in CH.POTS:
        lathe("Enamel", (x, y), [(0.60 * r, 0.02), (0.66 * r, 0.05), (0.66 * r, 0.09), (0.72 * r, 0.14), (0.92 * r, 0.42 * r + 0.1), (0.98 * r, 0.80 * r), (1.05 * r, 0.84 * r), (1.05 * r, 0.93 * r), (0.93 * r, 0.93 * r), (0.90 * r, 0.80 * r), (0.0, 0.84 * r)],
              (44, 44, 45), 0.6, 24)
        lathe("Stucco", (x, y), [(0.91 * r, 0.845 * r), (0.0, 0.86 * r)], (56, 42, 32), 0.5, 14)


# --- All of it ------------------------------------------------------------------------------------------------------------------------------
def make_parts():
    global BALUSTER, PIERCED, TRIGLYPH, TRIGLYPH2, DORIC, DORIC_HALF, SLENDER, LANTERN, PLAQUE1, PLAQUE2, PALMETTE, SWAG, TYMPANUM, LATTICE
    global W1, W2, W3P, W4, W5, W6, W4B, W5B, W4T, W6M, W6S, W7, W20S, W20M, W21S, W21M, W22S, W22M, W23M, W23S, WD
    BALUSTER = part(baluster)
    PIERCED = part(pierced, 1.52, 0.72)
    TRIGLYPH = part(triglyph, 0.50, CH.FRIEZE - CH.ARCH - 0.08)
    TRIGLYPH2 = part(triglyph, 0.56, CH.FR23[1] - CH.FR23[0] - 0.22)
    DORIC, DORIC_HALF, SLENDER = part(doric), part(doric, True), part(slender)
    LANTERN = part(lantern)
    PLAQUE1, PLAQUE2 = part(plaque, 1.12, 1.72, False), part(plaque, 2.30, 1.72, True)
    PALMETTE = part(palmette)
    e0, e1 = 2 * (CH.PA + 0.08) / 12, math.sqrt(2) * (CH.HA + 0.18 - CH.PA - 0.08) / 3
    SWAG = [part(swag, e0), part(swag, e1)]
    TYMPANUM = part(tympanum, CH.BREAK - 0.9, CH.APEX - CH.PED - 0.95)
    LATTICE = part(lattice, 2.26, 1.38)
    h1, h2 = CH.WIN1[1] - CH.WIN1[0], CH.WIN2[1] - CH.WIN2[0]
    W1 = {"small": part(casement, 1.62, h1, 2, 2, 4, 2.78), "big": part(casement, 2.32, h1, [0.55, 1.5, 0.55], [1, 3, 1], 5, 2.78, 0.10),
          "porch": part(casement, 2.20, 3.37, [0.55, 1.5, 0.55], [1, 3, 1], 5, 2.65, 0.10), "side": part(casement, 1.24, 3.37, 2, 2, 5, 2.65)}
    W2 = {"small": part(casement, 1.62, h2, 2, 2, 4), "big": part(casement, 2.32, h2, [0.55, 1.5, 0.55], [1, 3, 1], 4, None, 0.10),
          "porch": part(casement, 2.20, 1.85, [0.55, 1.5, 0.55], [1, 3, 1], 4, None, 0.10), "side": part(casement, 1.24, 1.85, 2, 2, 4),
          "slit": part(casement, 0.70, 1.40, 1, 2, 4), "triple": part(casement, 3.10, 1.85, [0.8, 1.5, 0.8], [2, 4, 2], 4, None, 0.12)}
    W3P = part(casement, 1.68, CH.WIN3[1] - CH.WIN3[0], 2, 2, 3)
    W4, W5, W6 = (part(casement, 1.74, q[1] - q[0], 2, 2, 4) for q in (CH.WIN4, CH.WIN5, CH.WIN6))
    W4B, W5B = (part(casement, 2.26, q[1] - q[0], [0.5, 1.4, 0.5], [1, 3, 1], 4, None, 0.09) for q in (CH.WIN4, CH.WIN5))
    W4T = part(casement, 2.26, 21.0 - CH.DECK1 - 0.09, [0.5, 1.4, 0.5], [1, 3, 1], 7, None, 0.09)
    h = CH.WIN6[1] - CH.WIN6[0]
    W6M, W6S = part(casement, 1.60, h, 1, 4, 5), part(casement, 0.52, h, 1, 1, 5)
    W7 = [part(casement, 1.70, CH.WINH, 2, 2, 4) for _ in range(3)]
    q = CH.W20[1] - CH.W20[0]
    W20S, W20M = part(casement, 0.52, q, 1, 2, 4), part(casement, 1.18, q, 1, 4, 4)
    q = CH.W21[1] - CH.W21[0]
    W21S, W21M = part(casement, 0.52, q, 1, 2, 5), part(casement, 1.18, q, 1, 4, 5)
    q = CH.W22[1] - CH.W22[0]
    W22S, W22M = part(casement, 0.52, q, 1, 2, 5), part(casement, 1.18, q, 1, 4, 5)
    q = CH.W23[1] - CH.W23[0]
    W23S, W23M = part(casement, 0.54, q, 1, 2, 3), part(casement, 1.20, q, 2, 2, 3)
    WD = [part(casement, 1.04, 1.85, 2, 2, 4), part(casement, 1.04, q, 2, 2, 3), part(casement, 1.12, CH.W24[1] - CH.W24[0], 2, 2, 4)]


def model():
    import time
    t = time.time()
    for f in (make_parts, base, second, shaft, crown, roof, terrace, street, hedges, statue, flags, planters):
        f()
        print("%-12s %5.1f s  %8d triangles" % (f.__name__, time.time() - t, sum(G.count().values()) + sum(len(c[0]) // 3 for v in BULK.values() for c in v)), flush=True)
    for x, y in CH.LAMPS:
        terrace_lamp(x, y)
    post = part(lambda F: street_lamp(0, 0, (1, 0)))
    for x, y, way in CH.STREET_LAMPS:                            # 7.2 m tall in the photographs
        put(post, Face((x, y, 0), (1, 0) if way == 0 else (0, 1)), 0, 0, 0, 1.32)


def export(data):
    os.makedirs(os.path.join(HERE, "models"), exist_ok=True)
    np.savez_compressed(CH.GEOMETRY, **{kind + s: v.astype(np.float32)
                                        for kind, arrays in data.items() for s, v in zip(("_P", "_N", "_C", "_U"), arrays)})
    print("GEOMETRY", {k: len(v[0]) // 3 for k, v in data.items()}, "total", sum(len(v[0]) // 3 for v in data.values()))


# --- Pictures of that data -------------------------------------------------------------------------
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
        for i, v in ((0, fac), (6, a), (7, b)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v if i == 0 else (v, v, v, 1)
            else:
                self.link(v, n.inputs[i])
        return n.outputs[2]

    def times(self, a, b):
        return self.mix(1.0, a, b, "MULTIPLY")

    def image(self, path, data=False, per=1.0, vector=None):
        n = self.new("ShaderNodeTexImage")
        n.image = bpy.data.images.load(path, check_existing=True)
        if data:
            n.image.colorspace_settings.name = "Non-Color"
        if vector is None:
            coord = self.new("ShaderNodeTexCoord")
            scale = self.new("ShaderNodeVectorMath", operation="SCALE")
            self.link(coord.outputs["UV"], scale.inputs[0])
            scale.inputs["Scale"].default_value = 1 / per
            vector = scale.outputs[0]
        self.link(vector, n.inputs["Vector"])
        return n

    def normal(self, path, per, strength, vector=None):
        n = self.image(path, True, per, vector)
        split = self.new("ShaderNodeSeparateColor")
        self.link(n.outputs["Color"], split.inputs[0])
        join = self.new("ShaderNodeCombineColor")
        self.link(split.outputs[0], join.inputs[0])
        self.link(self.math("SUBTRACT", 1.0, split.outputs[1]), join.inputs[1])
        self.link(split.outputs[2], join.inputs[2])
        out = self.new("ShaderNodeNormalMap", uv_map="uv")
        out.inputs["Strength"].default_value = strength
        self.link(join.outputs[0], out.inputs["Color"])
        return out.outputs[0]

def scaled_uv(g, su, sv):
    coord = g.new("ShaderNodeUVMap", uv_map="uv")
    scale = g.new("ShaderNodeVectorMath", operation="MULTIPLY")
    g.link(coord.outputs["UV"], scale.inputs[0])
    scale.inputs[1].default_value = (1 / su, 1 / sv, 1)
    return scale.outputs[0]

def grey(g, image):
    """A scan as a tone about its own mean (what the game's Stone and Stucco do with it)."""
    bw = g.new("ShaderNodeRGBToBW")
    g.link(image.outputs["Color"], bw.inputs[0])
    px = np.empty(len(image.image.pixels), np.float32)
    image.image.pixels.foreach_get(px)
    m = float((px.reshape(-1, 4)[::7, :3] @ np.array([0.2126, 0.7152, 0.0722])).mean())
    if image.image.colorspace_settings.name == "sRGB":
        rgb = px.reshape(-1, 4)[::7, :3]
        m = float((np.where(rgb < 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4) @ np.array([0.2126, 0.7152, 0.0722])).mean())
    return g.math("DIVIDE", bw.outputs[0], max(m, 0.01))

def scan(name):
    return os.path.join(GROUND_TEX, "T_%s_C.png" % name), os.path.join(GROUND_TEX, "T_%s_N.png" % name)

def preview_material(kind, night):
    """The game's landmark materials, near enough: the same scans at the same scale."""
    g = Nodes(kind)
    b = g.bsdf
    col = g.new("ShaderNodeAttribute", attribute_name="col")
    colour, alpha = col.outputs["Color"], col.outputs["Alpha"]
    base = colour
    if kind in ("Stone", "Stucco"):
        c, n = scan("Keystone" if kind == "Stone" else "Stucco")
        per = 1.23 if kind == "Stone" else 2.0
        t = grey(g, g.image(c, per=per))
        base = g.times(colour, g.math("ADD", 0.5 if kind == "Stone" else 0.68, g.math("MULTIPLY", t, 0.5 if kind == "Stone" else 0.32)))
        g.link(g.normal(n, per, 1.0), b.inputs["Normal"])
        b.inputs["Roughness"].default_value = 0.86
    elif kind == "Brick":
        c, n = scan("Brick")
        base = g.times(colour, g.image(c, vector=scaled_uv(g, 1.26, 1.242)).outputs["Color"])
        g.link(g.normal(n, 1.0, 1.0, vector=scaled_uv(g, 1.26, 1.242)), b.inputs["Normal"])
        b.inputs["Roughness"].default_value = 0.85
    elif kind == "Bronze":
        c, n = scan("Bronze")
        base = g.times(colour, g.math("ADD", 0.5, g.math("MULTIPLY", grey(g, g.image(c, per=1.0)), 0.5)))
        b.inputs["Metallic"].default_value = 0.75
        b.inputs["Roughness"].default_value = 0.34
    elif kind == "Terracotta":
        tile = g.image(os.path.join(TEX, "tile_c.png"), vector=scaled_uv(g, 1.2, 1.25))
        base = g.times(colour, tile.outputs["Color"])
        g.link(g.normal(os.path.join(TEX, "tile_n.png"), 1.0, 1.0, vector=scaled_uv(g, 1.2, 1.25)), b.inputs["Normal"])
        b.inputs["Roughness"].default_value = 0.8
    elif kind == "Enamel":
        g.link(alpha, b.inputs["Roughness"])
    elif kind == "Leaf":
        b.inputs["Roughness"].default_value = 0.55
    elif kind == "Ground":                                     # pale pavers, or mulch
        name, per = ("Pavers", 2.0)
        px = g.image(scan(name)[0], per=per)
        base = g.mix(g.math("GREATER_THAN", alpha, 0.6), g.times(colour, g.math("MULTIPLY", grey(g, px), 0.42)), colour)
        b.inputs["Roughness"].default_value = 0.9
    elif kind == "Fabric":
        b.inputs["Roughness"].default_value = 0.9
        thru = g.new("ShaderNodeBsdfTranslucent")
        g.link(colour, thru.inputs[0])
        mx = g.new("ShaderNodeMixShader")
        mx.inputs[0].default_value = 0.25
        g.link(b.outputs[0], mx.inputs[1])
        g.link(thru.outputs[0], mx.inputs[2])
        g.link(mx.outputs[0], g.nt.nodes["Material Output"].inputs[0])
    elif kind == "Glass":
        # by the vertex alpha: blinds, curtains or a dark room behind the pane, lit at night or not
        b.inputs["Roughness"].default_value = 0.06
        b.inputs["Specular IOR Level"].default_value = 0.9
        uv = g.new("ShaderNodeUVMap", uv_map="uv")
        sep = g.new("ShaderNodeSeparateXYZ")
        g.link(uv.outputs[0], sep.inputs[0])
        slat = g.math("ADD", 0.72, g.math("MULTIPLY", 0.28, g.math("SINE", g.math("MULTIPLY", sep.outputs[1], 2 * PI / 0.045))))
        fold = g.math("ADD", 0.85, g.math("MULTIPLY", 0.15, g.math("SINE", g.math("MULTIPLY", sep.outputs[0], 38.0))))

        def rgb(*v):
            n = g.new("ShaderNodeRGB")
            n.outputs[0].default_value = (*v, 1)
            return n.outputs[0]
        blind = g.times(rgb(0.42, 0.30, 0.19), slat)
        drape = g.times(rgb(0.78, 0.74, 0.64), fold)
        behind = g.mix(g.math("GREATER_THAN", alpha, 0.42), blind, drape)
        behind = g.mix(g.math("GREATER_THAN", alpha, 0.78), behind, rgb(0.05, 0.05, 0.055))
        base = g.mix(0.55, g.times(colour, 0.12), behind)
        if night:
            on = g.math("GREATER_THAN", g.math("FRACT", g.math("MULTIPLY_ADD", alpha, 7.31, 0.17)), 0.45)
            hue = g.mix(g.math("GREATER_THAN", alpha, 0.78), behind, rgb(0.9, 0.9, 0.95))
            opening = g.math("ADD", 0.45, g.math("MULTIPLY", 0.55, g.math("GREATER_THAN", alpha, 0.78)))
            g.link(g.times(hue, rgb(1.0, 0.72, 0.42)), b.inputs["Emission Color"])
            g.link(g.math("MULTIPLY", g.math("MULTIPLY", on, opening), 1.1), b.inputs["Emission Strength"])
    g.link(base, b.inputs["Base Color"])
    if kind != "Leaf":                                         # the game does not draw back faces: nor does this
        out = g.nt.nodes["Material Output"]
        last = out.inputs[0].links[0].from_socket
        clear, both, geo, ray = (g.new("ShaderNode" + n) for n in ("BsdfTransparent", "MixShader", "NewGeometry", "LightPath"))
        g.link(g.math("MULTIPLY", geo.outputs["Backfacing"], ray.outputs["Is Camera Ray"]), both.inputs[0])
        g.link(last, both.inputs[1])
        g.link(clear.outputs[0], both.inputs[2])
        g.link(both.outputs[0], out.inputs[0])
    return g.m

def block(name, lo, hi, c, rough=0.9, kind=None):
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)] if z1 > z0 else [(0, 1, 2, 3)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    g = Nodes(name)
    b = g.bsdf
    b.inputs["Roughness"].default_value = rough
    if kind == "windows":                                    # a neighbour: rows of windows in a plain wall
        co = g.new("ShaderNodeTexCoord")
        sep = g.new("ShaderNodeSeparateXYZ")
        g.link(co.outputs["Object"], sep.inputs[0])
        h = g.math("ADD", sep.outputs[0], sep.outputs[1])
        a = g.math("LESS_THAN", g.math("FRACT", g.math("MULTIPLY", h, 1 / 3.4)), 0.55)
        d = g.math("LESS_THAN", g.math("FRACT", g.math("MULTIPLY", sep.outputs[2], 1 / 3.6)), 0.55)
        w = g.new("ShaderNodeRGB")
        w.outputs[0].default_value = (*c, 1)
        k = g.new("ShaderNodeRGB")
        k.outputs[0].default_value = (0.05, 0.07, 0.09, 1)
        g.link(g.mix(g.math("MULTIPLY", a, d), w.outputs[0], k.outputs[0]), b.inputs["Base Color"])
    else:
        b.inputs["Base Color"].default_value = (*c, 1)
    me.materials.append(g.m)
    return o

def import_prop(path, height):
    """A glb or gltf as one parent, its foot at the origin, `height` tall."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in new if o.type == "MESH" for c in o.bound_box]
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    s = height / (hi.z - lo.z) if height else 1.0
    M = Matrix.Scale(s, 4) @ Matrix.Translation(-Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z)) if height else Vector((0, 0, 0)))
    out = []
    for o in new:
        if o.type == "MESH":
            o.data.name = o.name
            out.append((o.data, M @ o.matrix_world))
    for o in new:
        bpy.data.objects.remove(o)
    return out


_PROPS = {}
TREES = {"IslandTree0%d" % i: "island_tree_0%d" % i for i in (1, 2, 3)}


def import_palm(name):
    """The game's date palm from its source model, an old text FBX that Blender does not read."""
    import re
    folder = os.path.join(PROJECT, "Saved", "Import", "plants", name)
    path = next(os.path.join(r, f) for r, _, fs in os.walk(folder) for f in fs if f.endswith(".fbx"))
    with open(path, errors="replace") as f:
        text = f.read()
    pictures = dict(re.findall(r'Connect: "OO", "Texture::([^"]+)", "Model::([^"]+)"', text))
    pictures = {m: t for t, m in pictures.items()}
    out = []
    for body in re.split(r'\n\tModel: |\n Model: ', text.split("Connections:")[0])[1:]:
        model = re.match(r'"Model::([^"]+)"', body)
        if not model or "Vertices:" not in body:
            continue

        def numbers(key, kind):
            m = re.search(r"\b" + key + r":([-\d.,e+\s]+)", body)
            return np.array([kind(q) for q in m.group(1).replace("\n", "").replace(" ", "").replace("\t", "").strip(",").split(",")])
        V, I, T = numbers("Vertices", float).reshape(-1, 3), numbers("PolygonVertexIndex", int), numbers("UV", float).reshape(-1, 2)
        faces, now = [], []
        for i in I:
            now.append(int(i) if i >= 0 else int(-i - 1))
            if i < 0:
                faces.append(now)
                now = []
        me = bpy.data.meshes.new(name)
        me.from_pydata([(x / 100, -z / 100, y / 100) for x, y, z in V], [], faces)
        uv = me.uv_layers.new(name="uv")
        for l in me.loops:
            uv.data[l.index].uv = T[l.vertex_index]
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        pic = os.path.join(os.path.dirname(path), re.sub(r"_(png|jpg)$", r".\1", pictures[model.group(1)]))
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
        im = nt.nodes.new("ShaderNodeTexImage")
        im.image = bpy.data.images.load(pic)
        nt.links.new(im.outputs["Color"], b.inputs["Base Color"])
        nt.links.new(im.outputs["Alpha"], b.inputs["Alpha"])
        b.inputs["Roughness"].default_value = 0.7
        me.materials.append(m)
        out.append((me, Matrix()))
    pts = np.array([v.co for me, _ in out for v in me.vertices])
    print("PALM", name, "parts", len(out), "from", pts.min(0).round(2), "to", pts.max(0).round(2))
    return out


def set_out_props():
    """The game's props where courthouse.props() puts them, from their source models."""
    pieces = os.path.join(PROJECT, "Saved", "Props", "pieces")
    with open(os.path.join(PROJECT, "Content", "Data", "props.json")) as f:
        table = {q["name"]: q for q in json.load(f)["kinds"]}
    for p in CH.props():
        key = p["kind"] if "kind" in p else p["mesh"].split("SM_")[-1]
        if key not in _PROPS:
            if "mesh" in p:
                _PROPS[key] = import_palm(key) if "Palm" in key else import_prop(os.path.join(PROJECT, "Tools", "plants", "polyhaven", TREES[key], TREES[key] + "_2k.gltf"), 0)
                pts = [m @ Vector(c) for me, m in _PROPS[key] for c in (v.co for v in list(me.vertices)[::40])]
                print("PLANT", key, "from", [round(min(p[i] for p in pts), 2) for i in range(3)], "to", [round(max(p[i] for p in pts), 2) for i in range(3)])
            else:
                path = os.path.join(pieces, key.split("_")[0], key + ".glb")
                if not os.path.exists(path):
                    path = os.path.join(pieces, "Hydrant", key + ".glb") if "Hydrant" in key else path
                _PROPS[key] = import_prop(path, table[key]["size"][2]) if os.path.exists(path) else []
            if not _PROPS[key]:
                print("NO MODEL", key)
        M = Matrix.Translation(Vector(p["at"])) @ Matrix.Rotation(math.radians(p["yaw"]), 4, "Z") @ Matrix.Scale(p["scale"], 4)
        for me, m in _PROPS[key]:
            o = bpy.data.objects.new(key, me)
            scene.collection.objects.link(o)
            o.matrix_world = M @ m


NEIGHBOURS = []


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
        attr = me.color_attributes.new("col", "FLOAT_COLOR", "POINT")
        attr.data.foreach_set("color", C.astype(np.float32).ravel())
        layer = me.uv_layers.new(name="uv")
        layer.data.foreach_set("uv", U.astype(np.float32).ravel())
        me.polygons.foreach_set("use_smooth", [True] * n)
        me.normals_split_custom_set_from_vertices(N.astype(np.float32))
        me.materials.append(preview_material(kind, night))
        scene.collection.objects.link(bpy.data.objects.new(kind, me))
    if props:
        set_out_props()
    c = CH.C
    asphalt = (0.13, 0.128, 0.125)

    def lay(name, x0, y0, z0, x1, y1, z1, col, kind=None):
        block(name, (x0 + c, y0 + c, z0), (x1 + c, y1 + c, z1), col, kind=kind)
    lay("ground", -700, -700, -0.14, 700, 700, -0.14, (0.17, 0.165, 0.155))
    lay("flagler", -700, -55.0, -0.13, 700, CH.CURB_S, -0.13, asphalt)
    lay("first", -700, CH.CURB_N, -0.125, 700, 57.0, -0.125, asphalt)
    lay("avenue", -46.5, -700, -0.12, CH.CURB_W, 700, -0.12, asphalt)
    lay("court", CH.CURB_E, -700, -0.115, 44.0, 700, -0.115, asphalt)
    # its neighbours, plain: the new justice centre, the blocks on Flagler Street and Miami Court
    for name, *q, col in (("justice", -76, -42, 0, -52, 42, 112, (0.50, 0.52, 0.55)), ("flagler1", -30, -95, 0, 6, -60, 14, (0.46, 0.42, 0.36)), ("flagler2", 10, -95, 0, 40, -60, 11, (0.50, 0.47, 0.42)),
                          ("court1", 62, -36, 0, 92, 8, 12, (0.50, 0.46, 0.40)), ("bank", 60, 62, 0, 100, 96, 34, (0.42, 0.33, 0.26))):
        lay(name, *q, col, kind="windows")
        NEIGHBOURS.append(scene.collection.objects[-1])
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
        sky.sun_elevation = math.radians(46)
        sky.sun_rotation = math.radians(150)
        sky.sun_disc = False
        # what it throws on the stone is half cloud: greyer than the blue the camera sees
        bw, mix, path = (nt.nodes.new("ShaderNode" + n) for n in ("RGBToBW", "Mix", "LightPath"))
        mix.data_type = "RGBA"
        nt.links.new(sky.outputs[0], bw.inputs[0])
        f = nt.nodes.new("ShaderNodeMath")
        f.operation = "MULTIPLY_ADD"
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
        # a spring noon and after: the sun south, a little east or west of it by the view
        o.rotation_euler = (-Vector(SUN)).to_track_quat("-Z", "Y").to_euler()
    else:
        bg.inputs["Color"].default_value = (0.010, 0.014, 0.040, 1)
        bg.inputs["Strength"].default_value = 1.0
        for q in CH.lights():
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
                d.energy, d.color = q["lumens"] * 0.24, lin(q["colour"])
                d.shadow_soft_size = 0.12
                o = bpy.data.objects.new("p", d)
            d.use_shadow = True
            scene.collection.objects.link(o)
            o.location = q["at"]


SUN = (0.42, -0.62, 0.72)


def camera(eye, at, fov, size, roll=0.0):
    d = bpy.data.cameras.new("cam")
    d.sensor_fit = "VERTICAL"
    d.angle_y = math.radians(fov)
    d.clip_end = 5000
    o = bpy.data.objects.new("cam", d)
    scene.collection.objects.link(o)
    o.location = [eye[0] + CH.C, eye[1] + CH.C, eye[2]]
    o.rotation_euler = (Matrix.Rotation(0, 3, "Z") @ (Vector(at) - Vector(eye)).to_track_quat("-Z", "Y").to_matrix()).to_euler()
    scene.camera = o
    scene.render.resolution_x, scene.render.resolution_y = size


# The solved Google cameras (courthouse.py): NW 1st Street and W Flagler Street, from the centre.
PANOS = {"n": ((-2.18, 52.21, 1.76), 182.23, 1.46), "s": ((-11.75, -51.0, 3.29), 1.38, -1.12)}


def street_view(where, head, tilt, fov, size=(1491, 812)):
    eye, yaw, dt = PANOS[where]
    h, t = math.radians(yaw + head), math.radians(tilt - 90 + dt)
    look = (math.sin(h) * math.cos(t), math.cos(h) * math.cos(t), math.sin(t))
    return eye, tuple(e + 10 * q for e, q in zip(eye, look)), fov, size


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
    scene.render.use_persistent_data = True
    scene.cycles.transparent_max_bounces = 24
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "Khronos PBR Neutral"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = -0.7 if "night" not in name else 0.55
    scene.render.filepath = os.path.join(SHOTS, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", scene.render.filepath, flush=True)


VIEWS = {
    "day": ((58.0, -138.0, 9.0), (-3.0, 0.0, 51.0), 46, (1300, 1600)),
    "front": ((0.0, -210.0, 30.0), (0.0, 0.0, 53.0), 31, (1200, 1600)),
    "street": ((-27.0, -46.5, 1.7), (4.0, -22.0, 12.5), 66, (1600, 1100)),
    "steps": ((9.0, -44.0, 1.7), (-2.0, -22.0, 7.6), 58, (1600, 1100)),
    "porch": ((3.4, -31.5, 3.2), (-1.0, -16.0, 7.6), 70, (1500, 1100)),
    "column": ((8.5, -33.0, 4.0), (6.4, -25.0, 10.6), 48, (1200, 1200)),
    "west": ((-49.0, -8.0, 1.8), (-25.0, 1.0, 13.0), 74, (1600, 1100)),
    "east": ((47.5, 6.0, 1.8), (25.0, 0.0, 12.0), 74, (1600, 1100)),
    "corner": ((-62.0, -84.0, 24.0), (-6.0, -8.0, 22.0), 34, (1600, 1100)),
    "crown": ((-78.0, 62.0, 80.0), (0.0, 0.0, 88.5), 31, (1400, 1400)),
    "crown_up": ((-83.92, 59.71, 7.07), (-6.5, 4.5, 84.0), 24, (1300, 1700)),
    "aerial": ((-128.0, 106.0, 70.0), (0.0, 0.0, 44.0), 40, (1500, 1600)),
    "bay": ((-34.0, -58.0, 30.0), (-4.0, -20.0, 24.5), 26, (1500, 1100)),
    "garage": ((-41.5, -9.0, 1.7), (-33.0, -5.5, 2.3), 62, (1500, 1000)),
    "sign": ((-26.0, -43.0, 1.7), (-29.5, -33.0, 2.1), 50, (1500, 1000)),
    "pediment": ((-9.0, -48.0, 80.0), (-3.0, -12.0, 83.5), 26, (1500, 1100)),
    "match": street_view("n", 0, 110, 90),
    "match_near": street_view("n", 0, 100, 45),
    "match_up": street_view("n", 0, 135, 45),
    "match_s": street_view("s", 0, 110, 90),
}


ON_THE_STREET = ("street", "steps", "porch", "column", "west", "east", "match", "match_near", "match_up", "match_s", "garage", "sign")


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if "--reuse" in args:                                      # pictures only, of the geometry last written
        d = np.load(CH.GEOMETRY)
        data = {k[:-2]: [d[k[:-2] + t].astype(float) for t in ("_P", "_N", "_C", "_U")] for k in d.files if k.endswith("_P")}
    else:
        model()
        data = everything()
        export(data)
    if "--render" not in args:
        return
    os.makedirs(SHOTS, exist_ok=True)
    wanted = [a for a in args if not a.startswith("--")]
    samples = 20 if "--draft" in args else 72
    scene.render.resolution_percentage = 50 if "--draft" in args else 100
    for night in (False, True):
        names = [w for w in wanted if w.startswith("night") == night]
        if not names:
            continue
        picture_scene(data, night, "--bare" not in args)
        plain = lambda n: n[6:] if n.startswith("night_") else ("day" if n == "night" else n)  # noqa: E731
        for name in sorted(names, key=lambda n: plain(n) in ON_THE_STREET):
            near = plain(name) in ON_THE_STREET                  # the views from afar leave the neighbours out
            for o in NEIGHBOURS:
                o.hide_render = not near
            camera(*VIEWS[plain(name)])
            render(name, samples)
    if "--save" in args:                                       # the scene by day, to open and look round
        if not any(not w.startswith("night") for w in wanted):
            picture_scene(data, False)
        for o in NEIGHBOURS:
            o.hide_render = True
        camera(*VIEWS["day"])
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SHOTS, "courthouse.blend"), compress=True)


main()
