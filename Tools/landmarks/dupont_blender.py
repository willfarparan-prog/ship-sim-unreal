"""Models the Alfred I. duPont Building (dupont.py has its dimensions and sources) in Blender and
writes what the game takes: triangles by landmark material with their colours.

  blender -b --factory-startup -P Tools/landmarks/dupont_blender.py [-- --render day night street match ...]

Writes models/dupont_geo.npz and, with --render, pictures of exactly that data (with the game's
own palms, trees and furniture beside it) to Saved/Landmarks/dupont/, and dupont.blend there
(--save), to look round it. --draft: small and quick; --reuse: pictures of the geometry last written.

A Face has u along it to the viewer's right, v up and d out from it. What repeats (windows,
spandrels, pleated panels, the frieze) is made once by part() and set in place by put(). The
triangle store, stones and mouldings follow courthouse_blender.py and ingraham_blender.py.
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
import dupont as DP  # noqa: E402
from kit import lin  # noqa: E402

PROJECT = os.path.dirname(os.path.dirname(HERE))
SHOTS = os.path.join(PROJECT, "Saved", "Landmarks", "dupont")
TEX = os.path.join(HERE, "models", "dyer_tex")
GROUND_TEX = os.path.join(PROJECT, "Tools", "textures", "ground")

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
RNG = random.Random(1939)
PI = math.pi
GRAIN = 5.0                        # the keystone scan laid this much finer reads as limestone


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


# --- Weather ---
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


def dirty(c, f, to=DP.GRIME):
    f = min(1.0, max(0.0, f))
    return c * (1 - f) + L(to) * f


def tone(c, spread=0.05, warm=0.02):
    """This stone's own shade of the colour."""
    c = L(c) if isinstance(c, tuple) else c
    f, w = 1 + RNG.uniform(-spread, spread), RNG.uniform(-warm, warm)
    return c * np.array([f * (1 + w), f, f * (1 - 1.6 * w)])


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


def sweep(F, prof, u0, u1, colour, e0="corner", e1="corner", step=0.16, wear=0.0, kind="Stone", alpha=0.22, base=0.0):
    """A moulding: profile [(d, v)] run from u0 to u1, mitred at a building corner or capped."""
    n = max(1, int(round((u1 - u0) / step)))
    pn = profile_normals(prof)
    c0 = L(colour) if isinstance(colour, tuple) else colour
    vtop = max(q[1] for q in prof)
    vh = max(0.01, vtop - min(q[1] for q in prof))
    us = [u0 + (u1 - u0) * i / n for i in range(n + 1)]
    joint = 1.3

    def at(i, q):
        u = us[i]
        if i == 0 and e0 == "corner":
            u -= q[0]
        if i == n and e1 == "corner":
            u += q[0]
        if i == 0 and e0 == "inner":
            u += q[0]
        if i == n and e1 == "inner":
            u -= q[0]
        return (u, q[1], q[0])

    def col(i, q):
        f = base
        if wear:
            s = streak(us[i] + F.seed)
            f += wear * s * (0.45 + 0.55 * vn((us[i] + F.seed) * 7 + q[1] * 3))
        return dirty(c0, f)
    C = [[col(i, q) for q in prof] for i in range(n + 1)]
    for i in range(n):
        t = 1.0 + 0.05 * (vn(math.floor((us[i] + 0.3) / joint) * 3.7 + F.seed) - 0.5)
        for j in range(len(prof) - 1):
            na, nb = pn[j]
            F.poly(kind, [at(i, prof[j]), at(i + 1, prof[j]), at(i + 1, prof[j + 1]), at(i, prof[j + 1])],
                   [C[i][j] * t, C[i + 1][j] * t, C[i + 1][j + 1] * t, C[i][j + 1] * t], alpha,
                   normals=[(0, na[1], na[0]), (0, na[1], na[0]), (0, nb[1], nb[0]), (0, nb[1], nb[0])])
    for e, u, s in ((e0, u0, -1), (e1, u1, 1)):
        if e == "cap":
            loop = [Vector((q[0], q[1], 0)) for q in prof] + [Vector((min(q[0] for q in prof), vtop, 0)), Vector((min(q[0] for q in prof), prof[0][1], 0))]
            for t in tessellate_polygon([loop]):
                F.poly(kind, [(u, loop[k].y, loop[k].x) for k in t], c0, alpha, want=(s, 0, 0))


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
    if m == 4 and stain is not None and getattr(stain, "fine", lambda v: False)(R[0][1]):
        lo, hi = min(q[0] for q in R), max(q[0] for q in R)      # rain runs down it: narrow columns hold them
        za, zb = min(q[1] for q in R), max(q[1] for q in R)
        n = max(1, round((hi - lo) / 0.13))
        for i in range(n):
            a, b = lo + (hi - lo) * i / n, lo + (hi - lo) * (i + 1) / n
            F.poly("Stone", [(a, za, d + d1), (b, za, d + d1), (b, zb, d + d1), (a, zb, d + d1)], [col(q, -1) for q in ((a, za), (b, za), (b, zb), (a, zb))], alpha, want=(0, 0, 1), uvo=uvo)
        return
    if m == 4:
        tris = [(0, 1, 2), (0, 2, 3)]
    else:
        tris = tessellate_polygon([[Vector((q[0], q[1], 0)) for q in R]])
    cs = [col(q, -1) for q in R]
    for t in tris:
        F.poly("Stone", [(R[k][0], R[k][1], d + d1) for k in t], [cs[k] for k in t], alpha, want=(0, 0, 1), uvo=uvo)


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
    style = style or RNG.choices(("dark", "blind", "curtain"), (8, 56, 36) if lit else (62, 26, 12))[0]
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


def part(make, *a, **k):
    """What make(F, ...) builds on a face at the origin: {kind: arrays}, for put()."""
    global G
    keep, G = G, Geo()
    make(Face((0, 0, 0), (1, 0)), *a, **k)
    out, G = G.arrays(), keep
    return out


BULK = {}
LIT = 0.10
PANE = (178, 196, 206)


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


FINE = [(0.0, -0.006, None), (0.0035, 0.0, None)]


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
    f.fine = lambda v: much > 0.45 and any(t - 0.8 * reach < v <= t for t, reach in tops)
    return f


def lips(F, u0, u1, z0, z1, colour, holes=()):
    """Closes the joints along a wall's top and foot, which would show daylight under a ledge."""
    for z, w in ((z1, -1), (z0, 1)):
        at = u0
        for a, b in sorted((h[0], h[1]) for h in holes if h[2] <= z <= h[3]) + [(u1, u1)]:      # but not over an open recess
            if a > at:
                F.poly("Stone", [(at, z, -0.2), (a, z, -0.2), (a, z, 0.0), (at, z, 0.0)], L(colour) * 0.8, 0.2, want=(0, w, 0))
            at = max(at, b)


def wall(F, u0, u1, keys, target, holes=(), ends=("c", "c"), length=1.15, colour=None, tops=(), foot=None, depth=0.42, much=0.30, shift=0.0, sides="LRTB"):
    courses(F, u0, u1, joints(keys, target), list(holes), [], length, FINE, colour or DP.STONE, weather(F, tops, foot, much), ends, shift=shift)
    lips(F, u0, u1, keys[0], keys[-1], colour or DP.STONE, holes)
    for h in holes:
        if depth:
            reveal(F, *h[:4], 0.0, -depth, colour or DP.STONE, sides=sides)


def awning(F, a, b, v1=3.93, drop=0.80, out=1.10, wear=0.1):
    """A quarter-round canvas awning with closed ends and a scalloped valance."""
    g = L(DP.AWNING)
    n, m = max(2, round((b - a) / 0.38)), 8
    P = [(0.04 + out * math.sin(PI / 2 * k / m), v1 - drop * (1 - math.cos(PI / 2 * k / m))) for k in range(m + 1)]
    N = [(math.sin(PI / 2 * k / m) * drop + 1e-6, math.cos(PI / 2 * k / m) * out) for k in range(m + 1)]
    rib = max(1, round((b - a) / 1.15))

    def c(i, k):
        t = i / n * rib
        sag = math.exp(-(((t + 0.5) % 1 - 0.5) / 0.05) ** 2)
        return dirty(g * (1.0 - 0.14 * sag), wear * (0.4 + 0.6 * vn(i * 0.9 + a * 3)) * (1 - 0.5 * k / m), (128, 138, 118))

    def dip(i):
        t = i / n * rib
        return -0.022 * math.sin(PI * (t % 1))
    for i in range(n):
        u0, u1 = a + (b - a) * i / n, a + (b - a) * (i + 1) / n
        for k in range(m):
            q = [(u0, P[k + 1][1] + dip(i), P[k + 1][0]), (u1, P[k + 1][1] + dip(i + 1), P[k + 1][0]), (u1, P[k][1] + dip(i + 1), P[k][0]), (u0, P[k][1] + dip(i), P[k][0])]
            ns = [(0, N[k + 1][1], N[k + 1][0])] * 2 + [(0, N[k][1], N[k][0])] * 2
            F.poly("Fabric", q, [c(i, k + 1), c(i + 1, k + 1), c(i + 1, k), c(i, k)], 0.2, normals=ns, want=(0, 1, 1))
            q2 = [(x, y - 0.01, z - 0.008) for x, y, z in q]
            F.poly("Fabric", q2, g * 0.45, 0.2, normals=[(0, -y, -z) for _, y, z in ns], want=(0, -1, -1))
    e, f = P[-1]
    k = max(4, round((b - a) / 0.05))
    per = (b - a) / max(1, round((b - a) / 0.30))
    for i in range(k):
        u0, u1 = a + (b - a) * i / k, a + (b - a) * (i + 1) / k
        h = [0.19 + 0.05 * abs(math.sin(PI * (u - a) / per)) for u in (u0, u1)]
        for s in (1, -1):
            F.poly("Fabric", [(u0, f - h[0], e + 0.004 * s), (u1, f - h[1], e + 0.004 * s), (u1, f, e + 0.004 * s), (u0, f, e + 0.004 * s)], g * (0.90 if s > 0 else 0.45), 0.2, want=(0, 0, s))
    F.tube("Fabric", [(a, f, e + 0.004), (b, f, e + 0.004)], 0.012, g * 0.72, 0.2, 4)
    for s, u in ((-1, a), (1, b)):
        for q in (s, -s):
            for i in range(m):
                F.poly("Fabric", [(u + 0.004 * q, f, 0.04), (u + 0.004 * q, P[i + 1][1], P[i + 1][0]), (u + 0.004 * q, P[i][1], P[i][0])], g * (0.86 if q == s else 0.45), 0.2, want=(q, 0, 0))


# --- Letters, cut and raised ----------------------------------------------------------------------
_LOOPS = {}


def text_loops(s, font):
    """The outlines of a line of type (cap height 1, from x = 0): [(outer, [holes])], and its width."""
    if (s, font) not in _LOOPS:
        cu = bpy.data.curves.new("t", "FONT")
        for root in ("/System/Library/Fonts/Supplemental/", "/System/Library/Fonts/"):
            if os.path.exists(root + font):
                cu.font = bpy.data.fonts.load(root + font, check_existing=True)
                break
        cu.body, cu.resolution_u, cu.space_character, cu.fill_mode = s, 3, 1.16, "NONE"
        o = bpy.data.objects.new("t", cu)
        scene.collection.objects.link(o)
        me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
        v = [(q.co.x, q.co.y) for q in me.vertices]
        near = {}
        for e in me.edges:
            a, b = e.vertices
            near.setdefault(a, []).append(b)
            near.setdefault(b, []).append(a)
        loops, seen = [], set()
        for a in near:
            if a in seen:
                continue
            lp, p, q = [a], None, a
            seen.add(a)
            while True:
                nx = [k for k in near[q] if k != p and k not in seen]
                if not nx:
                    break
                p, q = q, nx[0]
                seen.add(q)
                lp.append(q)
            pts = [v[k] for k in lp]
            pts = [w for i, w in enumerate(pts) if math.dist(w, pts[i - 1]) > 1e-4]
            if len(pts) > 2:
                loops.append(pts)
        bpy.data.objects.remove(o)

        def inside(q, lp):
            r = False
            for (x0, y0), (x1, y1) in zip(lp, lp[1:] + lp[:1]):
                if (y0 > q[1]) != (y1 > q[1]) and q[0] < (x1 - x0) * (q[1] - y0) / (y1 - y0) + x0:
                    r = not r
            return r
        h = max(q[1] for lp in loops for q in lp)
        x0, x1 = min(q[0] for lp in loops for q in lp), max(q[0] for lp in loops for q in lp)
        loops = [[((x - x0) / h, y / h) for x, y in lp] for lp in loops]
        over = [[k for k, m in enumerate(loops) if k != i and inside(lp[0], m)] for i, lp in enumerate(loops)]
        shapes = [(loops[i], [loops[k] for k in range(len(loops)) if over[k] == [i]]) for i in range(len(loops)) if not over[i]]
        _LOOPS[(s, font)] = shapes, (x1 - x0) / h
    return _LOOPS[(s, font)]


def edge_walls(F, kind, lp, d0, d1, colour, alpha, outward):
    """The sides of an outline between two depths, facing away from it or into it."""
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(lp, lp[1:] + lp[:1]))
    s = (1 if area > 0 else -1) * (1 if outward else -1)
    for a, b in zip(lp, lp[1:] + lp[:1]):
        F.poly(kind, [(*a, d0), (*b, d0), (*b, d1), (*a, d1)], colour, alpha, want=((b[1] - a[1]) * s, -(b[0] - a[0]) * s, 0))


def raised(F, runs, uc, v, d0, d1, colour, font="Baskerville.ttc", kind="Enamel", alpha=0.3):
    """Letters standing off the wall: runs [(text, cap height)] set on one line about uc."""
    gap = 0.34 * max(c for _, c in runs)
    widths = [text_loops(s, font)[1] * c for s, c in runs]
    u = uc - (sum(widths) + sum(gap if g else 0 for g in [r[0].startswith(" ") for r in runs])) / 2
    for (s, cap), w in zip(runs, widths):
        if s.startswith(" "):
            u += gap
        for outer, holes in text_loops(s, font)[0]:
            ls = [[(u + x * cap, v + y * cap) for x, y in lp] for lp in [outer] + holes]
            F.shape(kind, ls, d1, colour, alpha)
            for i, lp in enumerate(ls):
                edge_walls(F, kind, lp, d0, d1, (L(colour) if isinstance(colour, tuple) else colour) * 0.7, alpha, i == 0)
        u += w + 0.06 * cap


def incised(F, s, u0, u1, v0, v1, uc, v, width, colour, font="Baskerville.ttc", deep=0.028):
    """A slab with a line of type cut into it, `width` long, square-bottomed, dark with old dirt."""
    shapes, w = text_loops(s, font)
    k = width / w
    at = lambda lp: [(uc - width / 2 + x * k, v + y * k) for x, y in lp]  # noqa: E731
    outers = [at(o) for o, _ in shapes]
    c = L(colour)
    # the slab in strips between the letters, so that no triangle runs its whole length
    cuts, now = [u0], None
    for o in sorted(outers, key=lambda lp: min(q[0] for q in lp)):
        a, b = min(q[0] for q in o), max(q[0] for q in o)
        if now is not None and a > now + 0.012:
            cuts.append((a + now) / 2)
        now = b if now is None else max(now, b)
    cuts.append(u1)
    for a, b in zip(cuts[:-1], cuts[1:]):
        ls = [o for o in outers if a < o[0][0] < b]
        F.shape("Stone", [[(a, v0), (b, v0), (b, v1), (a, v1)]] + ls, 0.0, c * 1.0, 0.14)
    for (_, holes), o in zip(shapes, outers):
        for h in holes:
            F.shape("Stone", [at(h)], 0.0, c, 0.14)
            edge_walls(F, "Stone", at(h), -deep, 0.0, c * 0.6, 0.2, True)
        F.shape("Stone", [o], -deep, dirty(c, 0.45) * 0.62, 0.2)
        edge_walls(F, "Stone", o, -deep, 0.0, c * 0.62, 0.2, False)


# --- The black granite --------------------------------------------------------------------------------
def minus(rect, holes):
    """A rectangle (u0, u1, v0, v1) less the holes, as rectangles."""
    out = [rect]
    for h in holes:
        new = []
        for a, b, c, d in out:
            if h[0] >= b - 1e-5 or h[1] <= a + 1e-5 or h[2] >= d - 1e-5 or h[3] <= c + 1e-5:
                new.append((a, b, c, d))
                continue
            if h[2] > c + 1e-5:
                new.append((a, b, c, h[2]))
            if h[3] < d - 1e-5:
                new.append((a, b, h[3], d))
            lo, hi = max(c, h[2]), min(d, h[3])
            if h[0] > a + 1e-5:
                new.append((a, h[0], lo, hi))
            if h[1] < b - 1e-5:
                new.append((h[1], b, lo, hi))
        out = new
    return out


POLISH = 0.15
OFF = 0.05                         # the granite stands this far before the limestone


def flecks(F, r, d=0.0015, much=34):
    a, b, c, e = r
    n = (b - a) * (e - c) * much
    for _ in range(int(n) + (RNG.random() < n % 1)):
        u, v, s, t = RNG.uniform(a + 0.03, b - 0.03), RNG.uniform(c + 0.03, e - 0.03), RNG.uniform(0.002, 0.009), RNG.uniform(0, PI)
        x, y = s * math.cos(t), s * math.sin(t)
        F.poly("Enamel", [(u - x, v - y, d), (u + y * 0.5, v - x * 0.5, d), (u + x, v + y, d), (u - y * 0.5, v + x * 0.5, d)], L((158, 156, 150)) * RNG.uniform(0.35, 1.0), 0.3, want=(0, 0, 1))


def slab(F, r, base, g=0.0035, d=0.0):
    a, b, c, e = r
    if b - a > 2 * g and e - c > 2 * g:
        F.flat("Enamel", a, b, c, e, d, base, POLISH)


def slabs(F, u0, u1, holes=(), keys=None, length=2.27, shift=0.0, fleck=True):
    """Polished granite in courses of long slabs with pale joints, round the holes."""
    keys = keys or DP.SLABS
    g = 0.0035
    for r in minus((u0, u1, keys[0], keys[-1]), holes):
        F.flat("Enamel", *r, -0.003, DP.JOINT, 0.8)
    for k, (za, zb) in enumerate(zip(keys[:-1], keys[1:])):
        cuts = [u0]
        s = shift + (0.5 * length if k % 2 else 0)
        u = s + math.ceil((u0 - s) / length) * length
        while u < u1 - 0.3:
            if u > u0 + 0.3:
                cuts.append(u)
            u += length
        cuts.append(u1)
        for i, (a, b) in enumerate(zip(cuts[:-1], cuts[1:])):
            base = tone(DP.GRANITE_C, 0.16, 0.03)
            for q in minus((a + (g if i else 0), b - (g if i < len(cuts) - 2 else 0), za + g, zb - g), holes):
                slab(F, q, base)
                if fleck:
                    flecks(F, q)


def before(F, d):
    """The same face, d further out."""
    return Face(F.o + F.n * d, F.U[:2], F.seed)


def octagon_window(F, uc):
    """The small eight-sided window: granite corners, a white frame, three panes by three."""
    v, R = DP.OCT_Z, DP.OCT_R
    t = math.tan(PI / 8)
    oct_ = lambda r: [(uc + r * a, v + r * b) for a, b in ((-t, -1), (t, -1), (1, -t), (1, t), (t, 1), (-t, 1), (-1, t), (-1, -t))]  # noqa: E731
    c = tone(DP.GRANITE_C, 0.1)
    for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        F.poly("Enamel", [(uc + a * R, v + b * R, 0), (uc + a * R * t, v + b * R, 0), (uc + a * R, v + b * R * t, 0)], c, POLISH, want=(0, 0, 1))
    o, m, i = oct_(R), oct_(R - 0.035), oct_(R - 0.095)
    edge_walls(F, "Enamel", o, -0.10, 0.0, c * 1.6, 0.25, False)
    F.shape("Enamel", [o, m], -0.02, DP.WHITE, 0.4)
    edge_walls(F, "Enamel", m, -0.06, -0.02, DP.WHITE, 0.4, False)
    F.shape("Enamel", [m, i], -0.06, DP.WHITE, 0.4)
    edge_walls(F, "Enamel", i, -0.12, -0.06, DP.WHITE, 0.4, False)
    pane(F, [i], -0.11, room(True, "blind"))
    r = R - 0.095
    for s in (-1, 1):
        F.bar("Enamel", uc + s * r / 3 - 0.014, uc + s * r / 3 + 0.014, v - r, v + r, -0.11, -0.075, DP.WHITE, 0.4, "FLR")
        F.bar("Enamel", uc - r, uc + r, v + s * r / 3 - 0.014, v + s * r / 3 + 0.014, -0.11, -0.077, DP.WHITE, 0.4, "FTB")


def small_window(F, a, b, v0, v1, d=-0.16):
    """An aluminium window in the granite."""
    c = L(DP.GRANITE_C) * 1.5
    for lp in ([(a, v0), (b, v0), (b, v1), (a, v1)],):
        edge_walls(F, "Enamel", lp, d - 0.03, 0.0, c, 0.2, False)
    for x0, x1, y0, y1 in ((a, a + 0.05, v0, v1), (b - 0.05, b, v0, v1), (a, b, v0, v0 + 0.05), (a, b, v1 - 0.05, v1)):
        F.bar("Enamel", x0, x1, y0, y1, d, d + 0.05, DP.ALU, 0.35)
    m = a + (b - a) * 0.62
    F.bar("Enamel", m - 0.02, m + 0.02, v0, v1, d, d + 0.045, DP.ALU, 0.35, "FLR")
    for x0, x1 in ((a, m), (m, b)):
        pane(F, [[(x0, v0), (x1, v0), (x1, v1), (x0, v1)]], d + 0.01, room(True, "blind"))


# --- The entrances -----------------------------------------------------------------------------------------
def wavy(F, x, v0, v1, d, c, hand):
    n = 12
    P = [(x + hand * 0.014 * math.sin(2 * PI * 2 * i / n), v0 + (v1 - v0) * i / n, d) for i in range(n + 1)]
    F.tube("Bronze", P, 0.0065, c, 0.3, 4)


def agave(F, x, v, w, h, d, c):
    """A fan of pointed leaves, the outer ones drooping."""
    for i, t in enumerate((-1.0, -0.72, -0.42, -0.14, 0.14, 0.42, 0.72, 1.0)):
        ln = h * (0.98 - 0.42 * abs(t) ** 1.5)
        n = 5
        mid, half = [], []
        for k in range(n + 1):
            s = k / n
            mid.append((x + t * w * 0.5 * s ** 1.25, v + ln * (s - 0.34 * abs(t) * s ** 3)))
            half.append(max(0.0012, 0.013 * math.sin(PI * (0.16 + 0.84 * s)) ** 0.8))
        for k in range(n):
            (x0, y0), (x1, y1), r0, r1 = mid[k], mid[k + 1], half[k], half[k + 1]
            e = math.hypot(x1 - x0, y1 - y0)
            nx, ny = (y1 - y0) / e, -(x1 - x0) / e
            for s in (1, -1):
                F.poly("Bronze", [(x0, y0, d + 0.014), (x0 + s * nx * r0, y0 + s * ny * r0, d), (x1 + s * nx * r1, y1 + s * ny * r1, d), (x1, y1, d + 0.014)], c, 0.3,
                       normals=[(s * nx * 0.7, s * ny * 0.7, 0.8)] * 4, want=(s * nx, s * ny, 1))


def grille_panel(F, w, h):
    """Five by four cells: leaf fans and pairs of wavy bars, turn about."""
    c = L(DP.GILT)
    cols, rows = 5, 4
    cw, ch = w / cols, h / rows
    for i in range(cols + 1):
        F.bar("Bronze", -w / 2 + i * cw - 0.008, -w / 2 + i * cw + 0.008, 0, h, -0.012, 0.012, c, 0.3, "FLR")
    for j in range(rows + 1):
        F.bar("Bronze", -w / 2, w / 2, j * ch - 0.008, j * ch + 0.008, -0.012, 0.014, c, 0.3, "FTB")
    for i in range(cols):
        for j in range(rows):
            x, v = -w / 2 + (i + 0.5) * cw, j * ch
            if (i + j) % 2 == 0:
                agave(F, x, v + 0.01, cw * 1.25, ch * 0.92, 0.004, c * (1.0 + 0.1 * (j - 1)))
            else:
                for s in (-1, 1):
                    wavy(F, x + s * cw * 0.17, v, v + ch, 0.0, c, s)
                F.bar("Bronze", x - cw / 2, x + cw / 2, v + ch * 0.62 - 0.005, v + ch * 0.62 + 0.005, -0.006, 0.008, c, 0.3, "FTB")


def leaf_door(F, w, h, hand):
    """One brass leaf: stiles and rails with a raised fillet, plate glass, two push bars, a kick plate."""
    c = L(DP.BRASS)
    st, kick, top = 0.155, 0.34, 0.16
    for x0, x1, y0, y1, f in ((0.004, st, 0.01, h, "FLR"), (w - st, w - 0.004, 0.01, h, "FLR"), (st, w - st, 0.01, kick, "FT"), (st, w - st, h - top, h, "FB")):
        F.bar("Bronze", x0, x1, y0, y1, -0.045, 0.0, c, 0.3, f)
    e = 0.014                                                  # a bead round the glass
    for x0, x1, y0, y1 in ((st - e, st, kick - e, h - top + e), (w - st, w - st + e, kick - e, h - top + e), (st, w - st, kick - e, kick), (st, w - st, h - top, h - top + e)):
        F.bar("Bronze", x0, x1, y0, y1, 0.0, 0.010, c * 1.1, 0.25)
    F.bar("Bronze", 0.03, w - 0.03, 0.04, kick - 0.045, 0.0, 0.006, c * 0.86, 0.3)
    for v in (0.98, 1.12):
        F.tube("Bronze", [(st * 0.5, v, 0.0), (st * 0.5, v, 0.055), (w - st * 0.5, v, 0.055), (w - st * 0.5, v, 0.0)], 0.013, c * 1.1, 0.22, 7)
    x = w - st * 0.5 if hand > 0 else st * 0.5
    F.tube("Bronze", [(x, 1.25, 0.0), (x, 1.25, 0.05), (x, 1.62, 0.05), (x, 1.62, 0.0)], 0.012, c, 0.25, 6)
    lathe_out(F, x, 0.90, [(0.022, 0.0), (0.022, 0.012), (0.0, 0.016)], c * 0.8, "Bronze", 10, 0.3)


def beads(F, a, b, d, c, pitch=0.05, r=0.017):
    """A row of small leaves along an edge of the frame."""
    n = max(1, round(math.dist(a, b) / pitch))
    dx, dy = (b[0] - a[0]) / n, (b[1] - a[1]) / n
    e = math.hypot(dx, dy)
    ux, uy = dx / e, dy / e
    for i in range(n):
        x, y = a[0] + dx * (i + 0.5), a[1] + dy * (i + 0.5)
        q = [(x - ux * pitch * 0.45, y - uy * pitch * 0.45, d), (x - uy * r, y + ux * r, d), (x + ux * pitch * 0.45, y + uy * pitch * 0.45, d), (x + uy * r, y - ux * r, d)]
        for k in range(4):
            F.poly("Bronze", [q[k], q[(k + 1) % 4], (x, y, d + 0.014)], c, 0.3, want=(0, 0, 1))


def entrance(F, uc, spec, number=None):
    """The recess with its reeded granite jambs, the gilt grilles, the brass doors, and the lobby behind."""
    out, inn, leaves = spec
    top, back = DP.SOFFIT, -DP.RECESS
    n = 4
    g = L(DP.GRANITE_C)
    for s in (-1, 1):
        w, dp = (out - inn) / n, DP.RECESS / n
        for i in range(n):                                     # four rounded steps, each a quarter turn
            pts, ns = [], []
            for k in range(7):
                t = PI / 2 * k / 6
                pts.append((uc + s * (out - w * i - w * math.sin(t) * 0.92), -dp * i - dp * 0.92 * (1 - math.cos(t)) - 0.0))
                ns.append((-s * math.sin(t), 0, math.cos(t)))
            pts.append((uc + s * (out - w * (i + 1)), -dp * (i + 1)))
            ns.append((-s, 0, 0.0))
            for k in range(7):
                a, b = pts[k], pts[k + 1]
                for z0, z1 in zip(DP.SLABS[:4], DP.SLABS[1:5]):
                    F.poly("Enamel", [(a[0], z0 + 0.002, a[1]), (b[0], z0 + 0.002, b[1]), (b[0], z1 - 0.002, b[1]), (a[0], z1 - 0.002, a[1])], g * 1.15, 0.16,
                           normals=[ns[k], ns[k + 1], ns[k + 1], ns[k]], want=(-s, 0, 1.0))
    F.poly("Enamel", [(uc - out, top, 0), (uc + out, top, 0), (uc + out, top, back - 0.1), (uc - out, top, back - 0.1)], g * 1.2, 0.2, want=(0, -1, 0))
    F.poly("Stucco", [(uc - out, 0.024, 0.02), (uc + out, 0.024, 0.02), (uc + out, 0.024, back), (uc - out, 0.024, back)], (92, 88, 86), 0.3, want=(0, 1, 0))
    # the bronze frame
    br, gl = L(DP.BRONZE), L(DP.GILT)
    f0, f1 = uc - inn, uc + inn
    fr = 0.10
    F.bar("Bronze", f0, f0 + fr, 0, top, back - 0.06, back + 0.05, br, 0.35, "FLR")
    F.bar("Bronze", f1 - fr, f1, 0, top, back - 0.06, back + 0.05, br, 0.35, "FLR")
    F.bar("Bronze", f0, f1, DP.GRILLE[1], top, back - 0.06, back + 0.05, br, 0.35, "FB")
    F.bar("Bronze", f0, f1, DP.DOOR_H, DP.GRILLE[0], back - 0.06, back + 0.07, br, 0.35, "FTB")
    for a, b in (((f0 + 0.03, 0.05), (f0 + 0.03, top - 0.06)), ((f1 - 0.03, 0.05), (f1 - 0.03, top - 0.06)), ((f0 + 0.05, top - 0.04), (f1 - 0.05, top - 0.04))):
        beads(F, a, b, back + 0.05, gl)
    beads(F, (f0 + 0.05, DP.GRILLE[0] - 0.035), (f1 - 0.05, DP.GRILLE[0] - 0.035), back + 0.07, gl)
    beads(F, (f0 + 0.05, DP.DOOR_H + 0.035), (f1 - 0.05, DP.DOOR_H + 0.035), back + 0.07, gl)
    k = 0.045                                                  # dentils under the grilles
    for i in range(int((f1 - f0 - 0.24) / k)):
        x = f0 + 0.12 + k * i
        F.bar("Bronze", x, x + k * 0.6, DP.GRILLE[0] - 0.10, DP.GRILLE[0] - 0.06, back + 0.07, back + 0.09, br * 1.5, 0.35)
    pairs = leaves // 2
    a, w = f0 + fr, (f1 - f0 - 2 * fr) / pairs
    lw = (w - 0.07) / 2
    panel = part(grille_panel, w - 0.10, DP.GRILLE[1] - DP.GRILLE[0] - 0.05)
    left, right = part(leaf_door, lw, DP.DOOR_H - 0.02, 1), part(leaf_door, lw, DP.DOOR_H - 0.02, -1)
    for i in range(pairs):
        x = a + w * i
        if i:
            F.bar("Bronze", x - 0.05, x + 0.05, 0, top, back - 0.06, back + 0.055, br, 0.35, "FLR")
            beads(F, (x, 0.05), (x, top - 0.08), back + 0.055, gl)
        put(panel, F, x + w / 2, DP.GRILLE[0] + 0.03, back + 0.015)
        F.flat("Glass", x, x + w, DP.GRILLE[0], DP.GRILLE[1], back - 0.03, (70, 60, 46), room(True, "blind"))
        put(left, F, x + 0.035, 0.03, back)
        put(right, F, x + 0.035 + lw, 0.03, back)
    if number:
        F.bar("Bronze", uc - 0.36, uc + 0.36, DP.GRILLE[1] - 0.40, DP.GRILLE[1] - 0.05, back + 0.02, back + 0.05, br, 0.35)
        raised(F, [(number, 0.24)], uc, DP.GRILLE[1] - 0.33, back + 0.05, back + 0.07, DP.GILT)
    lobby(F, uc, back - 0.08, inn + 1.0)
    # its name in gilt, small u's and all
    raised(F, [("A", 0.41), ("LFRED", 0.345), (" I", 0.375), (" DU", 0.25), ("PONT", 0.375)], uc, 4.90, 0.012, 0.045, DP.GILT)
    raised(F, [("B", 0.40), ("UILDING", 0.335)], uc, 4.40, 0.012, 0.045, DP.GILT)


def marbled(F, a, b, v0, v1, d, colour, vein, much=7):
    """Slabs of polished veined marble, book-matched along their middle."""
    n = max(1, round((b - a) / 1.15))
    for i in range(n):
        x0, x1 = a + (b - a) * i / n + 0.003, a + (b - a) * (i + 1) / n - 0.003
        F.flat("Enamel", x0, x1, v0, v1, d, tone(colour, 0.08, 0.03), 0.16)
        for _ in range(int(much * (v1 - v0))):
            x, y = RNG.uniform(x0 + 0.05, x1 - 0.05), RNG.uniform(v0, v1 - 0.3)
            w, sl = RNG.uniform(0.004, 0.016), RNG.uniform(-0.9, 0.9)
            c = L(vein) * RNG.uniform(0.7, 1.5)
            for _ in range(RNG.randint(4, 9)):
                x2, y2 = x + sl * 0.09 + RNG.uniform(-0.05, 0.05), y + 0.09
                if y2 > v1 or not x0 < min(x, x2) - 0.02 < max(x, x2) + w + 0.02 < x1:
                    break
                F.poly("Enamel", [(x, y, d + 0.0015), (x + w, y, d + 0.0015), (x2 + w, y2, d + 0.0015), (x2, y2, d + 0.0015)], c, 0.18, want=(0, 0, 1))
                x, y = x2, y2


def lobby(F, uc, d0, half):
    """Gold marble, brown fluted pilasters, a chequered floor, a white coffer with its brass lamp."""
    H, deep = 4.35, 8.6
    d1 = d0 - deep
    gold, vein = (214, 178, 112), (186, 146, 90)
    brown = (160, 112, 70)
    back = before(F, d1)
    marbled(back, uc - half, uc + half, 0.25, H, 0.0, gold, vein)
    for s in (-1, 1):
        o = F.p(uc + s * half, 0, d0 if s < 0 else d1)
        S_ = Face(o, (-s * -1 * F.n[0] * -1, -s * -1 * F.n[1] * -1) if False else ((-F.n[0], -F.n[1]) if s < 0 else (F.n[0], F.n[1])))
        marbled(S_, 0, deep, 0.25, H, 0.0, gold, vein, 5)
        S_.bar("Enamel", 0, deep, 0, 0.25, 0, 0.03, (34, 30, 28), 0.2, "FT")
        for k in (1.5, 4.3, 7.1):
            S_.bar("Marble", k - 0.42, k + 0.42, 0.25, H, 0, 0.16, brown, 0.3, "FLR")
            for j in range(5):
                S_.tube("Marble", [(k - 0.30 + 0.15 * j, 0.3, 0.16), (k - 0.30 + 0.15 * j, H - 0.35, 0.16)], 0.045, brown, 0.3, 6)
            S_.bar("Enamel", k - 0.46, k + 0.46, H - 0.32, H - 0.18, 0, 0.21, DP.GILT, 0.3)
    back.bar("Enamel", uc - half, uc + half, 0, 0.25, 0, 0.03, (34, 30, 28), 0.2, "FT")
    for s in (-1.05, 1.05):                                      # the lifts' brass doors, with their palms and herons
        back.bar("Bronze", uc + s - 0.75, uc + s + 0.75, 0, 2.55, 0, 0.05, DP.BRONZE, 0.35)
        back.bar("Bronze", uc + s - 0.60, uc + s + 0.60, 0.02, 2.38, 0.05, 0.06, DP.BRASS, 0.25)
        for t in (-0.3, 0.3):
            agave(back, uc + s + t, 1.15, 0.5, 0.75, 0.06, L(DP.GILT))
            back.tube("Bronze", [(uc + s + t * 0.8, 0.35, 0.065), (uc + s + t, 1.2, 0.065)], 0.015, DP.GILT, 0.3, 5)
            agave(back, uc + s + t * 1.2, 0.2, 0.45, 0.4, 0.06, L(DP.GILT))
    k = 0.61
    nx, ny = round(2 * half / k), round(deep / k)
    for i in range(nx):
        for j in range(ny):
            a, b = uc - half + 2 * half * i / nx, uc - half + 2 * half * (i + 1) / nx
            c = (222, 200, 158) if (i + j) % 2 else (188, 138, 84)
            F.poly("Enamel", [(a, 0.026, d0 - deep * j / ny), (b, 0.026, d0 - deep * j / ny), (b, 0.026, d0 - deep * (j + 1) / ny), (a, 0.026, d0 - deep * (j + 1) / ny)], tone(c, 0.06), 0.12, want=(0, 1, 0))
    F.poly("Stucco", [(uc - half, H, d0), (uc + half, H, d0), (uc + half, H, d1), (uc - half, H, d1)], DP.WHITE, 0.1, want=(0, -1, 0))
    for e, z in ((0.5, 0.0), (0.62, 0.09), (0.76, 0.17)):        # the coffer's stepped cornice
        for x0, x1, y0, y1 in ((uc - half, uc - half + e, d0, d1), (uc + half - e, uc + half, d0, d1)):
            F.bar("Stucco", x0, x1, H - 0.26 + z, H - 0.17 + z, d1, d0, DP.WHITE, 0.1, "LRB")
    for y in (d0 - 2.4, d0 - 6.0):                               # the long brass lamps
        F.bar("Bronze", uc - 1.1, uc + 1.1, 3.42, 3.56, y - 0.12, y + 0.12, DP.BRASS, 0.3, "FKLRT")
        F.poly("Glass", [(uc - 1.08, 3.42, y - 0.10), (uc + 1.08, 3.42, y - 0.10), (uc + 1.08, 3.42, y + 0.10), (uc - 1.08, 3.42, y + 0.10)], (255, 238, 200), room(True, "curtain"), want=(0, -1, 0))
        for x in (-0.7, 0.7):
            F.tube("Bronze", [(uc + x, 3.56, y), (uc + x, H, y)], 0.012, DP.BRASS, 0.3, 5)


# --- The shops ------------------------------------------------------------------------------------------------
def cafe_room(F, a, b, h, d):
    """The cafe, open to the street: a warm room with its bar, bottles, tables and lamps."""
    back = d - 4.2
    wood, wine = (96, 58, 36), (112, 38, 32)
    F.poly("Stone", [(a, 0.03, d + 0.3), (b, 0.03, d + 0.3), (b, 0.03, back), (a, 0.03, back)], (128, 84, 58), 0.1)
    F.flat("Stucco", a, b, 0.03, h, back, wine, 0.1)
    for s, x in ((1, a), (-1, b)):
        F.poly("Stucco", [(x, 0.03, d), (x, h, d), (x, h, back), (x, 0.03, back)], (168, 122, 78), 0.1, want=(s, 0, 0))
    F.poly("Stucco", [(a, h, d), (b, h, d), (b, h, back), (a, h, back)], (92, 66, 46), 0.1, want=(0, -1, 0))
    F.bar("Enamel", a + 0.5, b, 0.03, 1.08, back + 0.9, back + 1.5, wood, 0.4)
    F.bar("Stone", a + 0.45, b, 1.08, 1.13, back + 0.85, back + 1.56, (206, 198, 186), 0.1)
    for v in (1.45, 1.85, 2.25):
        F.bar("Enamel", a + 0.3, b - 0.2, v, v + 0.03, back, back + 0.22, wood, 0.4)
        for k in range(int((b - a - 0.6) / 0.115)):
            c = RNG.choice(((30, 60, 34), (96, 30, 24), (170, 120, 50), (220, 210, 190), (26, 34, 30)))
            u = a + 0.36 + k * 0.115
            lathe("Enamel", F.p(u, 0, back + 0.11)[:2], [(0.032, v + 0.03), (0.032, v + 0.2), (0.012, v + 0.26), (0.012, v + 0.31)], c, 0.25, 5)
    for u in np.linspace(a + 0.6, b - 0.6, 3):
        for y in (d - 0.9, d - 2.0):
            c = F.p(u, 0, y)
            lathe("Glass", c[:2], [(0.10, 2.32), (0.13, 2.38), (0.09, 2.52)], (255, 214, 150), room(True, "curtain"), 8)
            tube("Enamel", [(c[0], c[1], 2.5), (c[0], c[1], h)], 0.006, DP.IRON, 0.5, 3)
        c = F.p(u, 0, d - 0.9)
        lathe("Enamel", c[:2], [(0.0, 0.74), (0.36, 0.74), (0.36, 0.77), (0.0, 0.775)], (235, 230, 222), 0.4, 14)
        lathe("Enamel", c[:2], [(0.2, 0.03), (0.03, 0.06), (0.03, 0.74)], DP.IRON, 0.4, 8)
        for s in (-1, 1):
            F.bar("Enamel", u + s * 0.55 - 0.2, u + s * 0.55 + 0.2, 0.43, 0.47, d - 1.1, d - 0.7, wood, 0.4)
            F.bar("Enamel", u + s * 0.75 - 0.02, u + s * 0.75 + 0.02, 0.43, 0.9, d - 1.1, d - 0.7, wood, 0.4)
            for x in (-0.17, 0.17):
                for y in (-1.07, -0.73):
                    F.bar("Enamel", u + s * 0.55 + x - 0.015, u + s * 0.55 + x + 0.015, 0.03, 0.43, d + y - 0.015, d + y + 0.015, wood, 0.4, "FLRK")
    for x0, x1 in ((a, a + 0.32), (b - 0.32, b)):               # the folded doors
        for k in range(3):
            u = x0 + (x1 - x0) * k / 3
            F.bar("Enamel", u, u + 0.055, 0.05, h, d - 0.35, d + 0.12, wood, 0.4)


def frames(F, a, b, v0, v1, d, n, colour, r, style, lit, rail=None):
    """Plate-glass windows between slim posts."""
    for y0, y1 in ((v0, v0 + 0.07), (v1 - 0.07, v1)) + (((rail - 0.03, rail + 0.03),) if rail else ()):
        F.bar("Enamel", a, b, y0, y1, d - 0.05, d + 0.04, colour, r, "FTB")
    for i in range(n + 1):
        x = a + (b - a) * i / n
        F.bar("Enamel", max(a, x - 0.035), min(b, x + 0.035), v0, v1, d - 0.05, d + 0.045, colour, r, "FLR")
        if i < n and style:
            for y0, y1 in (((v0, rail), (rail, v1)) if rail else ((v0, v1),)):
                pane(F, [[(x, y0), (x + (b - a) / n, y0), (x + (b - a) / n, y1), (x, y1)]], d - 0.02, room(lit, style))


def mural(F, a, b, v0, v1, d, seed):
    """A window painted over with bright rings and leaves."""
    q = random.Random(seed)
    F.flat("Enamel", a, b, v0, v1, d, (44, 104, 148), 0.4)
    pal = ((236, 226, 198), (238, 158, 60), (28, 60, 104), (232, 92, 62), (90, 176, 184), (244, 208, 92), (30, 34, 44))
    for i in range(26):
        r = q.uniform(0.10, 0.42)
        x, y = q.uniform(a, b), q.uniform(v0, v1)
        t0, t1 = q.uniform(0, 6.28), q.choice((PI, 2 * PI, PI / 2))
        r0 = r * q.choice((0.0, 0.0, 0.55, 0.75))
        c = q.choice(pal)
        for k in range(12):
            s, t = t0 + t1 * k / 12, t0 + t1 * (k + 1) / 12
            P = [(x + e * math.cos(w), y + e * math.sin(w)) for e, w in ((r0, s), (r, s), (r, t), (r0, t))]
            if all(a <= p[0] <= b and v0 <= p[1] <= v1 for p in P):
                P = P if r0 else P[:3]
                F.poly("Enamel", [(*p, d + 0.001 + 0.0002 * i) for p in P], c, 0.4, want=(0, 0, 1))


def shop(F, a, b, what):
    """One shop opening in the granite: fascia, shutter box, glazing, and the room if it stands open."""
    top, d, g = DP.SOFFIT, -0.34, L(DP.GRANITE_C) * 1.4
    edge_walls(F, "Enamel", [(a, 0), (b, 0), (b, top), (a, top)], d - 0.05, 0.0, g, 0.2, False)
    h = 3.26
    fascia = {"lostboy": (150, 116, 72), "cortadito": (232, 222, 202), "primo": (176, 180, 182), "boul": (236, 230, 216), "boul2": (236, 230, 216), "bank": (238, 238, 236)}[what]
    F.bar("Enamel", a, b, h + 0.12, top, d - 0.05, -0.05, fascia, 0.38, "FB")
    F.bar("Enamel", a, b, h - 0.06, h + 0.12, d - 0.05, 0.0, (206, 206, 202), 0.45, "FTB")
    for k in range(3):
        F.bar("Enamel", a, b, h - 0.03 + 0.045 * k, h - 0.02 + 0.045 * k, 0.0, 0.006, (150, 150, 148), 0.45)
    m, v = (a + b) / 2, h + 0.29
    if what == "lostboy":
        raised(F, [("LOST BOY", 0.40)], m, v - 0.02, -0.05, 0.03, (226, 224, 218), "Rockwell.ttc")
        frames(F, a, b, 2.55, h, d, 6, (38, 36, 36), 0.4, "dark", False)
        frames(F, a, a + 1.6, 0.0, 2.55, d, 2, (38, 36, 36), 0.4, None, True)
        frames(F, b - 0.9, b, 0.0, 2.55, d, 1, (38, 36, 36), 0.4, None, True)
        cafe_room(F, a, b, h, d - 0.1)
        aw = before(F, 0.0)
        awning(aw, a - 0.05, b + 0.05, 3.34, 0.75, 1.25, 0.06)
    elif what == "cortadito":
        raised(F, [("CORTADITO", 0.32)], m, v + 0.08, -0.05, -0.025, (92, 50, 30), "Futura.ttc")
        raised(F, [("COFFEE HOUSE", 0.12)], m, v - 0.12, -0.05, -0.035, (92, 50, 30), "Futura.ttc")
        for x0, x1 in ((a, a + 1.75), (b - 1.75, b)):
            F.bar("Enamel", x0, x1, 0, 0.62, d - 0.1, d + 0.12, g, 0.2)
            frames(F, x0, x1, 0.62, h, d, 1, (178, 178, 174), 0.4, None, False)
        cafe_room(F, a, b, h, d - 0.1)
    elif what == "primo":
        raised(F, [("EL PRIMO", 0.34), (" RED TACOS", 0.22)], m, v, -0.05, -0.02, (206, 34, 38), "Futura.ttc")
        x = a + 1.25
        cafe_room(F, a, b, h, d - 0.1)
        frames(F, a, x, 0.0, h, d, 1, (178, 180, 182), 0.4, None, True, 2.45)
        F.bar("Enamel", x, b, 0, 0.55, d - 0.1, d + 0.12, g, 0.2)
        frames(F, x, b, 0.55, h, d, 3, (178, 180, 182), 0.4, None, True, 2.62)
        w = (b - x) / 3
        for k in range(3):
            c = x + w * (k + 0.5)
            F.flat("Enamel", c - w / 2 + 0.1, c + w / 2 - 0.1, 0.66, 1.18, d, (204, 36, 40), 0.4)
            raised(F, [(("2X1", "TACOS", "OPEN LATE")[k], (0.24, 0.22, 0.14)[k])], c, 0.82, d, d + 0.002, (244, 238, 226), "Futura.ttc")
    elif what in ("boul", "boul2"):
        if what == "boul":
            raised(F, [("La Boulangerie", 0.33)], m, v + 0.02, -0.05, -0.022, (120, 40, 36), "Snell Roundhand.ttc" if False else "Baskerville.ttc")
        if what == "boul":
            n = 8
            frames(F, a, b, 2.5, h, d, n, DP.WHITE, 0.4, None, True)
            for k in (0, 1, 6, 7):
                frames(F, a + (b - a) * k / n, a + (b - a) * (k + 1) / n, 0.0, 2.5, d, 1, DP.WHITE, 0.4, None, True, 0.6)
            cafe_room(F, a, b, h, d - 0.1)
        else:
            F.bar("Enamel", a, b - 1.3, 0, 0.55, d - 0.1, d + 0.12, g, 0.2)
            frames(F, a, b - 1.3, 0.55, h, d, 3, DP.WHITE, 0.4, "blind", True, 2.62)
            frames(F, b - 1.3, b, 0.0, h, d, 1, DP.WHITE, 0.4, "blind", True, 2.45)
    else:
        raised(F, [("BANK OF AMERICA", 0.27)], m, v + 0.03, -0.05, -0.02, (24, 40, 104), "Futura.ttc")
        F.bar("Enamel", a, b, 0, 0.55, d - 0.1, d + 0.12, g, 0.2)
        n = 7
        frames(F, a, b, 0.55, h, d, n, (196, 198, 200), 0.35, "blind", True, 2.72)
        for k in range(n):
            if k not in (3,):
                mural(F, a + (b - a) * k / n + 0.05, a + (b - a) * (k + 1) / n - 0.05, 0.64, 2.66, d, 11 + k)


def bank_door(F, uc):
    """The bank's own door beside the entrance: aluminium, deep in the granite."""
    a, b, h, d = uc - 0.76, uc + 0.76, 2.40, -0.55
    edge_walls(F, "Enamel", [(a, 0), (b, 0), (b, h), (a, h)], d - 0.05, 0.0, L(DP.GRANITE_C) * 1.4, 0.2, False)
    frames(F, a, a + 0.95, 0.03, h, d, 1, (206, 208, 208), 0.35, "dark", False)
    frames(F, a + 0.95, b, 0.03, h, d, 1, (206, 208, 208), 0.35, "dark", False)
    F.tube("Enamel", [(a + 0.84, 0.9, d + 0.04), (a + 0.84, 0.9, d + 0.09), (a + 0.84, 1.3, d + 0.09), (a + 0.84, 1.3, d + 0.04)], 0.012, (200, 200, 198), 0.25, 6)


# --- The banking floor -------------------------------------------------------------------------------------------
def bank_grille(F, w, h):
    """The cast grille over each light: gabled frames one inside the other, rungs between the outer
    two, a tree with two leaves in the middle, a scroll either side of its foot, rays in the corners."""
    c = L(DP.ALU) * 0.92
    x, base = w / 2, 0.05

    def bar(pts, r, d=0.0):
        F.tube("Enamel", [(u, v, d) for u, v in pts], r, c, 0.4, 4)

    def gable(k, top, side, tip):
        return [(-x * k, base), (-x * k, side), (-tip, top), (tip, top), (x * k, side), (x * k, base)]
    outer, mid, inner = gable(0.95, h * 0.97, h * 0.62, 0.05), gable(0.80, h * 0.84, h * 0.52, 0.004), gable(0.62, h * 0.70, h * 0.42, 0.003)
    bar(outer, 0.013)
    bar(mid, 0.011)
    bar(inner, 0.010)
    for s in (-1, 1):
        for t in (0.12, 0.34, 0.56, 0.78):                       # the rungs up the slope
            p = [(s * (0.05 + (x * 0.95 - 0.05) * (1 - t)), h * (0.62 + 0.35 * t)), (s * x * 0.80 * (1 - t), h * (0.52 + 0.32 * t))]
            bar(p, 0.010)
        for v in (0.16, 0.28, 0.40):
            bar([(s * x * 0.95, h * v), (s * x * 0.80, h * v)], 0.008)
        bar([(s * (x * 0.34 + 0.062 * (1 - t / 13) * math.cos(-0.9 + t * 0.62)), base + 0.085 + 0.062 * (1 - t / 13) * math.sin(-0.9 + t * 0.62)) for t in range(12)], 0.011)
        bar([(0, h * 0.30), (s * w * 0.07, h * 0.40), (s * w * 0.10, h * 0.36)], 0.011)
        lathe_out(F, s * w * 0.11, h * 0.36, [(0.024, -0.006), (0.020, 0.012), (0.0, 0.018)], c, "Enamel", 7, 0.4)
        for t in (0.15, 0.42, 0.70, 0.95):                        # the corners' rays
            q = t * PI / 2
            bar([(s * (x - 0.012), h * 0.985), (s * (x - 0.012 - 0.115 * math.cos(q)), h * 0.985 - 0.115 * math.sin(q))], 0.006)
    bar([(0, base), (0, h * 0.66)], 0.020)
    lathe_out(F, 0, h * 0.50, [(0.034, -0.01), (0.028, 0.016), (0.0, 0.026)], c, "Enamel", 8, 0.4)
    lathe_out(F, 0, base + 0.045, [(0.045, -0.01), (0.036, 0.016), (0.0, 0.024)], c, "Enamel", 8, 0.4)
    for y in (base - 0.02, h - 0.006):
        F.bar("Enamel", -x, x, y - 0.016, y + 0.016, -0.012, 0.016, c, 0.4, "FTB")


def bank_window(F, uc, w, v1, lights, grille=False, panel=False, colour=None):
    """A banking-hall window: a fillet and a step cut in the stone, the pale metal frame, its lights in tiers."""
    v0 = DP.BANK_SILL
    st = colour or L(DP.STONE_TRIM)
    a, b = uc - w / 2, uc + w / 2
    o = 0.24
    for x0, x1, y1, f in ((a - o, a, v1 + o, "FR"), (b, b + o, v1 + o, "FL"), (a, b, v1 + o, "FB")):      # the step
        y0 = v1 if f == "FB" else v0
        F.bar("Stone", x0, x1, y0, y1, -0.42, -0.055, st, 0.2, f)
    for x0, x1, y0, y1, f in ((a - o - 0.075, a - o, v0, v1 + o + 0.075, "FLR"), (b + o, b + o + 0.075, v0, v1 + o + 0.075, "FLR"), (a - o, b + o, v1 + o, v1 + o + 0.075, "FTB")):
        F.bar("Stone", x0, x1, y0, y1, -0.055, 0.035, st * 1.02, 0.18, f)
    F.poly("Stone", [(a - o - 0.075, v0, 0.07), (b + o + 0.075, v0, 0.07), (b + o + 0.075, v0 + 0.05, -0.42), (a - o - 0.075, v0 + 0.05, -0.42)], dirty(st, 0.25), 0.25, want=(0, 1, 0.1))
    F.bar("Stone", a - o - 0.075, b + o + 0.075, v0 - 0.13, v0, -0.02, 0.07, dirty(st, 0.1), 0.2, "FLRB")
    c, d = L(DP.ALU), -0.30
    E_ = "Enamel"
    F.bar(E_, a, a + 0.06, v0, v1, d - 0.08, d + 0.06, c, 0.42, "FR")
    F.bar(E_, b - 0.06, b, v0, v1, d - 0.08, d + 0.06, c, 0.42, "FL")
    F.bar(E_, a, b, v0 + 0.03, v0 + 0.13, d - 0.08, d + 0.08, c, 0.42, "FT")
    F.bar(E_, a, b, v1 - 0.06, v1, d - 0.08, d + 0.06, c, 0.42, "FB")
    lo, hi = v0 + 0.13, v1 - 0.06
    if grille:
        g0 = hi - 0.74
        cuts = [lo, 8.52, 10.36, g0] if panel else [lo, lo + (g0 - lo) / 3, lo + 2 * (g0 - lo) / 3, g0]
    else:
        cuts = [lo + (hi - lo) * k / 3 for k in range(4)]
    lw = (w - 0.12) / lights
    lit, hung = RNG.random() < 0.30, RNG.random() < 0.10         # the hall's upright blinds, drawn or not
    behind = "curtain" if lit or hung else "dark"
    for i in range(1, lights):
        x = a + 0.06 + lw * i
        F.bar(E_, x - 0.042, x + 0.042, lo, hi, d - 0.08, d + 0.05, c, 0.42, "FLR")
        F.bar(E_, x - 0.016, x + 0.016, lo, hi, d + 0.05, d + 0.085, c * 1.05, 0.42, "FLR")
    for y in cuts[1:-1] + ([g0] if grille else []):
        F.bar(E_, a + 0.06, b - 0.06, y - 0.045, y + 0.045, d - 0.08, d + 0.04, c, 0.42, "FTB")
        F.bar(E_, a + 0.06, b - 0.06, y - 0.014, y + 0.014, d + 0.04, d + 0.07, c * 1.05, 0.42, "FTB")
    for i in range(lights):
        x0, x1 = a + 0.06 + lw * i, a + 0.06 + lw * (i + 1)
        for k, (y0, y1) in enumerate(zip(cuts[:-1], cuts[1:])):
            if panel and k == 1:
                n = 4
                for j in range(n):
                    p, q = x0 + (x1 - x0) * j / n, x0 + (x1 - x0) * (j + 1) / n
                    t0, t1 = (0.86 + 0.28 * vn(z * 9 + F.seed) for z in (p, q))
                    base = L((98, 116, 104))
                    F.poly(E_, [(p, y0, d), (q, y0, d), (q, y1, d), (p, y1, d)], [base * t0 * 0.86, base * t1 * 0.86, base * t1, base * t0], 0.62)
                continue
            pane(F, [[(x0, y0), (x1, y0), (x1, y1), (x0, y1)]], d - 0.05, room(lit, behind))
            bars = [y1 - 0.30] + ([y0 + 0.36] if k == 0 else [])
            for y in bars:
                F.bar(E_, x0, x1, y - 0.014, y + 0.014, d - 0.05, d + 0.005, c, 0.42, "FTB")
        if grille:
            pane(F, [[(x0, g0), (x1, g0), (x1, hi), (x0, hi)]], d - 0.05, room(lit, behind))
            put(GRILLES[round(lw, 2)], F, (x0 + x1) / 2, g0 + 0.05, d + 0.02)


def frieze_unit(F, w, h):
    """One turn of the carved belt: a five-petalled flower on its stem, a scrolled leaf and a broad
    S of acanthus to either side, rolling into ringed volutes about a shield where two turns meet."""
    P = w / 2

    def spline(pts, n=60):
        q = np.array([pts[0]] + list(pts) + [pts[-1]], float)
        out = []
        m = len(pts) - 1
        for t in np.linspace(0, m - 1e-6, n):
            i, f = int(t), t - int(t)
            a, b, c, d = q[i], q[i + 1], q[i + 2], q[i + 3]
            out.append(0.5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f * f + (3 * b - a - 3 * c + d) * f ** 3))
        return np.array(out)

    def height(X, Y):
        x, y = np.abs((X - 0.5) * w), Y * h
        H = np.zeros_like(X)

        def stroke(pts, top, n=60, vein=0.0):
            """A swelling band along (x, y, radius), round in section, with a groove down it."""
            nonlocal H
            for px, py, r in spline(pts, n):
                q = np.hypot(x - px, y - py) / r
                z = top * np.sqrt(np.clip(1 - q * q, 0, None))
                if vein:
                    z = z - vein * np.exp(-(q / 0.22) ** 2) * (q < 1)
                H = np.maximum(H, z)

        def disc(cx, cy, r):
            nonlocal H
            q = np.hypot(x - cx, y - cy) / r
            ring = 0.058 * np.sqrt(np.clip(1 - ((q - 0.74) / 0.27) ** 2, 0, None))
            boss = 0.056 * np.sqrt(np.clip(1 - (q / 0.42) ** 2, 0, None))
            H = np.where(q < 1.0, np.maximum(np.maximum(ring, boss), 0.012), H)
        k = P / 1.23
        # the shield, its shoulders and the knob over it
        q = np.clip((y - 0.05) / 0.44, 0, 1)
        half = 0.175 * np.sin(PI * (0.10 + 0.62 * q)) * (y > 0.05) * (y < 0.49)
        d = P - x
        H = np.maximum(H, np.where(d < half, 0.040 * np.sqrt(np.clip(1 - (d / np.maximum(half, 1e-3)) ** 2, 0, None)) + 0.008 - 0.012 * np.exp(-(d / 0.012) ** 2), 0))
        stroke([(P, 0.50, 0.050), (P, 0.62, 0.060)], 0.050, 8)
        # lower volutes, curling up from the shield's foot
        stroke([(P - 0.02, 0.045, 0.030), (P - 0.16, 0.055, 0.045), (P - 0.31, 0.10, 0.050), (P - 0.37, 0.20, 0.046), (P - 0.30, 0.28, 0.040), (P - 0.22, 0.24, 0.034), (P - 0.235, 0.18, 0.034)], 0.048, 50, 0.010)
        # the long leaf along the foot, its tip lifting
        stroke([(0.10, 0.06, 0.035), (0.30, 0.075, 0.062), (0.50 * k, 0.085, 0.052), (0.66 * k, 0.12, 0.028), (0.74 * k, 0.17, 0.010)], 0.040, 50, 0.010)
        # fingers of acanthus standing behind
        for i in range(5):
            x1 = (0.36 + 0.075 * i) * k
            stroke([((0.36 + 0.02 * i) * k, 0.20, 0.020), ((0.37 + 0.045 * i) * k, 0.42, 0.024), (x1, 0.62 - 0.012 * i, 0.010)], 0.030, 26)
        # the great S: out of the foot, up and over into the volute
        stroke([(0.16, 0.08, 0.040), (0.38 * k, 0.17, 0.062), (0.56 * k, 0.34, 0.074), (0.72 * k, 0.53, 0.070), (0.90 * k, 0.61, 0.052), (P - 0.18, 0.585, 0.044), (P - 0.10, 0.51, 0.036)], 0.056, 70, 0.016)
        for i in range(6):                                      # eyelets drilled along it
            t = 0.30 + 0.09 * i
            H -= 0.014 * np.exp(-(((x - (0.42 + 0.075 * i) * k) / 0.011) ** 2 + ((y - (0.235 + 0.075 * i - 0.004 * i * i)) / 0.011) ** 2)) * (H > 0.02) * (t < 0.9)
        disc(P - 0.215, 0.455, 0.115)
        # the scroll beside the flower, its tip rolled over
        stroke([(0.11, 0.07, 0.030), (0.27, 0.18, 0.050), (0.335, 0.36, 0.052), (0.29, 0.53, 0.050), (0.20, 0.585, 0.044), (0.150, 0.53, 0.038)], 0.054, 60, 0.013)
        r, a = np.hypot(x, y - 0.36), np.arctan2((X - 0.5) * w, y - 0.36)
        petal = 0.140 * (0.74 + 0.26 * np.abs(np.cos(2.5 * a)) ** 0.7)
        H = np.where(r < petal, 0.030 + 0.030 * np.clip(r / 0.14, 0, 1) - 0.014 * (1 - np.abs(np.cos(2.5 * a)) ** 0.5), H)
        H = np.where(r < 0.045, 0.034 + 0.034 * np.sqrt(np.clip(1 - (r / 0.045) ** 2, 0, 1)), H)
        stem = (x < 0.10) & (y < 0.17)
        H = np.where(stem, 0.020 + 0.026 * np.abs(np.cos(x * PI / 0.066)) + 0.012 * (np.abs(y - 0.13) < 0.022), H)
        return H * np.clip(np.minimum(y, h - y) / 0.012, 0, 1)
    F.relief("Stone", -P, 0, w, h, height, 136, 40, 0.0, DP.STONE_TRIM, 0.2)


def frieze(F, u0, u1):
    """The belt between u0 and u1, in a sunk panel with fillets above and below."""
    v0, v1 = DP.FRIEZE
    n = max(1, round((u1 - u0) / 2.46))
    w = (u1 - u0) / n
    k = round(w, 3)
    if k not in FRIEZES:
        FRIEZES[k] = part(frieze_unit, w, v1 - v0)
    for i in range(n):
        put(FRIEZES[k], F, u0 + w * (i + 0.5), v0, -0.05, tint=RNG.uniform(0.92, 1.04))
    reveal(F, u0, u1, v0, v1, 0.0, -0.05, DP.STONE_TRIM)
    sweep(F, [(0.0, v0 - 0.20), (0.045, v0 - 0.18), (0.045, v0 - 0.10), (0.02, v0 - 0.08), (0.02, v0)], u0 - 0.1, u1 + 0.1, DP.STONE_TRIM, "cap", "cap", step=0.6, wear=0.25)
    sweep(F, [(0.0, v1), (0.02, v1), (0.02, v1 + 0.05), (0.05, v1 + 0.07), (0.05, v1 + 0.12), (0.0, v1 + 0.14)], u0 - 0.1, u1 + 0.1, DP.STONE_TRIM, "cap", "cap", step=0.6, wear=0.25)


FRIEZES, GRILLES = {}, {}
LEDGE_PROF = [(0.0, 15.66), (0.03, 15.665), (0.03, 15.735), (0.06, 15.75), (0.06, 15.84), (0.095, 15.855), (0.095, 15.94), (0.15, 15.99), (0.15, 16.06), (0.30, 16.07), (0.31, 16.09), (0.31, 16.22), (0.31, 16.36), (0.31, 16.52), (0.31, 16.70), (0.29, 16.74), (0.0, 16.90)]


def bank_floor(F, u0, u1, windows, v1, friezes=(), text=None, ends=("c", "c"), extra=()):
    """The limestone between the granite and the ledge: windows [(centre, width, lights, grille, panel)]."""
    holes = [(c - w / 2 - 0.24, c + w / 2 + 0.24, DP.BANK_SILL - 0.13, v1 + 0.24) for c, w, *_ in windows]
    holes += [(a, b, *DP.FRIEZE) for a, b in friezes] + list(extra)
    if text:
        holes.append((text[0] - 6.65, text[0] + 6.65, DP.TEXT[0] - 0.13, DP.TEXT[1] + 0.10))
    wall(F, u0, u1, [DP.GRANITE, DP.BANK_SILL - 0.13, 13.57, 14.38, DP.FRIEZE[0], DP.FRIEZE[1], DP.LEDGE[1]], 0.74, holes, ends, 1.95, DP.STONE, tops=[(15.7, 4.5)], depth=0, much=0.16, foot=DP.GRANITE)
    for w in windows:
        bank_window(F, w[0], w[1], v1, *w[2:])
    for a, b in friezes:
        frieze(F, a, b)
    if text:
        F.flat("Stone", text[0] - 6.75, text[0] + 6.75, 13.47, DP.TEXT[1] + 0.2, -0.032, DP.STONE, 0.3)      # behind its joints
        incised(F, "FLORIDA NATIONAL BANK & TRUST CO", text[0] - 6.65, text[0] + 6.65, DP.TEXT[0] - 0.13, DP.TEXT[1] + 0.10, text[0], DP.TEXT[0], 12.6, DP.STONE)


# --- The windows' strips ----------------------------------------------------------------------------------------
def sash_window(F, w, h):
    """Two over two, double hung, in green metal; the lower sash behind the upper."""
    g, s = L(DP.GREEN), L(DP.SASH)
    e = 0.05
    for x0, x1, y0, y1, f in ((-w / 2, -w / 2 + e, 0, h, "FR"), (w / 2 - e, w / 2, 0, h, "FL"), (-w / 2, w / 2, 0, e, "FT"), (-w / 2, w / 2, h - e, h, "FB")):
        F.bar("Enamel", x0, x1, y0, y1, -0.10, 0.0, g, 0.5, f)
    m = h * 0.5
    for y0, y1, d in ((e, m + 0.02, -0.085), (m - 0.02, h - e, -0.045)):
        a, b, r = -w / 2 + e, w / 2 - e, 0.034
        for x0, x1, z0, z1, f in ((a, a + r, y0, y1, "FR"), (b - r, b, y0, y1, "FL"), (a, b, y0, y0 + r + 0.008, "FT"), (a, b, y1 - r - 0.008, y1, "FB"), (-0.012, 0.012, y0, y1, "FLR")):
            F.bar("Enamel", x0, x1, z0, z1, d - 0.03, d, s, 0.45, f)
        t = 0.008 * math.sin(w * 90 + d * 300), 0.006 * math.cos(w * 70)
        F.poly("Glass", [(a, y0, d - 0.02), (b, y0, d - 0.02), (b, y1, d - 0.02), (a, y1, d - 0.02)], PANE, 0.9, normals=[(t[0], t[1], 1)] * 4)


def spandrel(F, w, h, seed, colour):
    """The panel under a window: textured metal weathered in streaks, a moulded rail at head and foot."""
    c, g = L(colour), L(DP.GREEN)
    n, m = 10, 4
    f = lambda i, j: c * (0.72 + 0.55 * vn(i * 1.7 + seed * 31) * (0.6 + 0.4 * vn(j * 1.3 + i * 0.4 + seed * 7)) - 0.14 * (j == m))  # noqa: E731
    for i in range(n):
        for j in range(m):
            x0, x1, y0, y1 = -w / 2 + w * i / n, -w / 2 + w * (i + 1) / n, h * j / m, h * (j + 1) / m
            F.poly("Stucco", [(x0, y0, -0.05), (x1, y0, -0.05), (x1, y1, -0.05), (x0, y1, -0.05)], [f(i, j), f(i + 1, j), f(i + 1, j + 1), f(i, j + 1)], 0.35)
    for y0, y1, d in ((0, 0.05, 0.0), (0.05, 0.085, -0.02), (h - 0.07, h - 0.03, -0.015), (h - 0.03, h, 0.02)):
        F.bar("Enamel", -w / 2, w / 2, y0, y1, -0.06, d, g, 0.5, "FTB")


def strip(F, uc, w, kind, sun=False, top=None):
    """One bay's window strip, sill to head, in its recess: single or paired."""
    d = -0.17
    wi = (w - 0.20) / 2 if kind == "pair" else w
    cs = [uc - (wi + 0.20) / 2, uc + (wi + 0.20) / 2] if kind == "pair" else [uc]
    key = (round(wi, 2), sun)
    if key not in STRIPS:
        STRIPS[key] = part(sash_window, wi, DP.WIN_H), [part(spandrel, wi, DP.STOREY - DP.WIN_H, k, DP.SPANDREL_SUN if sun else DP.SPANDREL) for k in range(5)], \
            part(spandrel, wi, DP.W16[0] - DP.HEAD15, 9, DP.SPANDREL_SUN if sun else DP.SPANDREL)
    win, sp, tall = STRIPS[key]
    rows = [DP.SILL + DP.STOREY * k for k in range(DP.ROWS)] + ([DP.W16[0]] if top else [])
    for u in cs:
        for k, z in enumerate(rows):
            put(win, F, u, z, d)
            if k < DP.ROWS - 1:
                put(RNG.choice(sp), F, u, z + DP.WIN_H, d, tint=RNG.uniform(0.88, 1.12))
            elif k == DP.ROWS - 1 and top:
                put(tall, F, u, z + DP.WIN_H, d)
    if kind == "pair":                                         # the mullion between them, reeded
        z0, z1 = DP.SILL, DP.HEAD15
        g = L(DP.GREEN)
        F.bar("Enamel", uc - 0.10, uc + 0.10, z0, z1, d - 0.10, d + 0.06, g, 0.5, "FLR")
        for x in (-0.055, 0.055):
            F.tube("Enamel", [(uc + x, z0 + (z1 - z0) * k / 13, d + 0.06) for k in range(14)], 0.035, g * 1.08, 0.5, 6)


STRIPS, PLEATS = {}, {}


def pleats(F, w, h, motif):
    """The parapets' Deco panel: upright pleats that step out to the middle, and there a reeded
    tongue hung from the top with a carved drop."""
    st = L(DP.STONE_TRIM)
    n = 3
    pw = min(0.56, w * 0.36) if motif else 0.0
    rw = (w - pw) / (2 * n)
    F.flat("Stone", -w / 2, w / 2, 0, h - 0.06, -0.20, st * 0.75, 0.2)
    F.bar("Stone", -w / 2, w / 2, -0.10, 0.0, -0.20, -0.02, st, 0.2, "FTB")
    for s in (-1, 1):
        for i in range(n):
            x0, x1 = -w / 2 + rw * i, -w / 2 + rw * (i + 1)
            d, top = -0.155 + 0.030 * i, h - 0.03 * (n - 1 - i) - 0.015
            P = [(x0 + rw * k / 5, d + 0.045 * math.sin(PI * k / 5)) for k in range(6)]
            ns = [(-math.cos(PI * k / 5), 0, 0.75) for k in range(6)]
            if s > 0:
                P, ns = [(-x, y) for x, y in reversed(P)], [(-a, b, c) for a, b, c in reversed(ns)]
            for k in range(5):
                (a, da), (b, db) = P[k], P[k + 1]
                for z0, z1, c0, c1 in ((0.0, h * 0.5, st * 0.95, st), (h * 0.5, top, st, dirty(st, 0.30))):
                    F.poly("Stone", [(a, z0, da), (b, z0, db), (b, z1, db), (a, z1, da)], [c0, c0, c1, c1], 0.2, normals=[ns[k], ns[k + 1], ns[k + 1], ns[k]])
                F.poly("Stone", [(a, top, da), (b, top, db), (b, top, -0.20), (a, top, -0.20)], dirty(st, 0.25), 0.3, want=(0, 1, 0))
            for x, q in ((P[0][0], -1), (P[-1][0], 1)):
                F.poly("Stone", [(x, 0, -0.20), (x, 0, d), (x, top, d), (x, top, -0.20)], st * 0.6, 0.2, want=(q, 0, 0))
    if motif:
        z0 = h * (0.19 if h > 4 else 0.34)
        F.bar("Stone", -pw / 2, pw / 2, z0, h, -0.20, 0.0, st, 0.2, "LR")
        for i in range(3):
            c = -pw / 3 + pw / 3 * i
            r = pw / 6
            top = h + (0.06 if i == 1 else 0.0)
            for k in range(6):
                t0, t1 = PI * k / 6, PI * (k + 1) / 6
                q = [(c - r * math.cos(t), z, 0.0 + (0.10 if i == 1 else 0.07) * math.sin(t)) for t, z in ((t0, z0), (t1, z0), (t1, top), (t0, top))]
                F.poly("Stone", q, [st, st, dirty(st, 0.10), dirty(st, 0.10)], 0.2, normals=[(-math.cos(t), 0, math.sin(t) + 0.1) for t in (t0, t1, t1, t0)])
                F.poly("Stone", [(c, top, -0.20), q[3], q[2]], dirty(st, 0.25), 0.3, want=(0, 1, 0))
        c = F.p(0, 0, -0.03)
        prof = [(0.0, z0 - 0.42), (0.05, z0 - 0.38), (0.085, z0 - 0.30), (0.075, z0 - 0.27), (0.14, z0 - 0.20), (0.125, z0 - 0.17), (0.20, z0 - 0.08), (0.185, z0 - 0.05), (0.235, z0), (0.0, z0 + 0.001)]
        lathe("Stone", c[:2], prof, st, 0.2, 12, PI, 2 * PI)


def pleat(F, uc, w, z0, z1, motif=True):
    k = (round(w, 2), round(z1 - z0, 2), motif)
    if k not in PLEATS:
        PLEATS[k] = part(pleats, w, z1 - z0, motif)
    put(PLEATS[k], F, uc, z0, 0.0, tint=RNG.uniform(0.95, 1.03))


def parapet(F, u0, u1, top, bays, low=1.4):
    """The parapet's back and top: the piers full height, the pleated panels a little lower."""
    st = L(DP.STONE)
    cuts = [u0]
    for c, w in sorted(bays):
        cuts += [c - w / 2, c + w / 2]
    cuts.append(u1)
    cuts[0], cuts[-1] = u0 + 0.012, u1 - 0.012                  # clear of the side walls' own faces
    for i, (a, b) in enumerate(zip(cuts[:-1], cuts[1:])):
        z = top - (0.07 if i % 2 else 0.0)
        F.bar("Stone", a, b, top - low, z, -0.50, -0.19 if i % 2 else -0.004, dirty(st, 0.22), 0.3, "FKLRT" if i % 2 else "KLRT")


def keys_to(top, *more):
    return [DP.LEDGE[1], DP.SILL] + [DP.SILL + DP.STOREY * k for k in range(1, DP.ROWS)] + [DP.HEAD15] + list(more) + [top]


def shaft(F, u0, u1, bays, ends=("c", "c"), sun=False, top=None):
    """Storeys 3 to 15 of a front between u0 and u1: bays [(centre, width, kind)]."""
    top = top or DP.PARAPET
    holes, plain_ = [], []
    for c, w, kind in bays:
        if kind == "end":
            for k in range(DP.ROWS):
                holes.append((c - w / 2, c + w / 2, DP.SILL + DP.STOREY * k, DP.SILL + DP.STOREY * k + DP.WIN_H))
        else:
            holes.append((c - w / 2, c + w / 2, DP.SILL, top))
    wall(F, u0, u1, keys_to(top), 0.58, holes, ends, 1.28, DP.STONE, tops=[(top, 15.0)], foot=DP.LEDGE[1], depth=0, much=0.85)
    for h in holes:
        reveal(F, *h[:4], 0.0, -0.30 if h[3] - h[2] < 3 else -0.24, DP.STONE, sides="LRTB" if h[3] < top else "LRB")
    for c, w, kind in bays:
        if kind == "end":
            if "end" not in STRIPS:
                STRIPS["end"] = part(sash_window, w, DP.WIN_H)
            for k in range(DP.ROWS):
                z = DP.SILL + DP.STOREY * k
                put(STRIPS["end"], F, c, z, -0.19)
                F.bar("Stone", c - w / 2 - 0.06, c + w / 2 + 0.06, z - 0.10, z, -0.02, 0.05, dirty(L(DP.STONE_TRIM), 0.12), 0.2)
            continue
        strip(F, c, w, kind, sun)
        F.bar("Stone", c - w / 2 - 0.05, c + w / 2 + 0.05, DP.SILL - 0.10, DP.SILL, -0.02, 0.05, dirty(L(DP.STONE_TRIM), 0.15), 0.2)
        F.bar("Stone", c - w / 2, c + w / 2, DP.HEAD15, DP.HEAD15 + 0.24, -0.26, -0.05, DP.STONE_TRIM, 0.2, "FTB")
        pleat(F, c, w, DP.HEAD15 + 0.34, top)
    parapet(F, u0, u1, top, [(c, w) for c, w, k in bays if k != "end"])


def ashlar(F, u0, u1, z0, z1, ends=("c", "c"), holes=(), dirt=0.7):
    wall(F, u0, u1, [z0, z1], 0.60, holes, ends, 1.28, DP.STONE, tops=[(z1, 6.0)], depth=0.24, much=dirt)


def plain(F, u0, u1, z0, z1, us, w, zs, h, colour=None):
    """A stuccoed wall with sash windows on a grid."""
    c = L(colour or DP.COURT)
    U = sorted([u0, u1] + [u + s * w / 2 for u in us for s in (-1, 1)])
    Z = sorted([z0, z1] + [q for z in zs for q in (z, z + h)])
    inside = lambda u, z: any(abs(u - q) < w / 2 for q in us) and any(q < z < q + h for q in zs)  # noqa: E731
    k = ("plain", w, h)
    if k not in STRIPS:
        STRIPS[k] = part(sash_window, w, h)
    for a, b in zip(U[:-1], U[1:]):
        for p, q in zip(Z[:-1], Z[1:]):
            if b - a < 1e-4 or q - p < 1e-4:
                continue
            if inside((a + b) / 2, (p + q) / 2):
                edge_walls(F, "Stucco", [(a, p), (b, p), (b, q), (a, q)], -0.22, 0.0, c * 0.8, 0.4, False)
                put(STRIPS[k], F, (a + b) / 2, p, -0.12)
                continue
            f = [dirty(c, 0.10 + 0.32 * streak(x * 1.3 + F.seed) * (0.4 + 0.6 * vn(y * 0.4 + x)), DP.GRIME) for x, y in ((a, p), (b, p), (b, q), (a, q))]
            F.poly("Stucco", [(a, p, 0), (b, p, 0), (b, q, 0), (a, q, 0)], f, 0.4)


# --- All the fronts ------------------------------------------------------------------------------------------------
W, D, XT, CX, CY = DP.W, DP.D, DP.XT, DP.CX, DP.CY
S_F = Face((0, 0, 0), (1, 0), 3.0)
E_F = Face((W, 0, 0), (0, 1), 41.0)
B_F = Face((W + DP.OUT, 0, 0), (0, 1), 57.0)
N_F = Face((W, D, 0), (-1, 0), 83.0)
WS_F = Face((XT, DP.WING_S, 0), (0, -1), 120.0)             # the south wing's west end, u from the court
WN_F = Face((XT, D, 0), (0, -1), 150.0)


def street_storey():
    g = OFF
    S, E, B = before(S_F, g), before(E_F, g), before(B_F, g)
    # Flagler Street
    o, _, _ = DP.ENT_S
    holes = [(CX - o, CX + o, 0, DP.SOFFIT)] + [(CX + a, CX + b, 0, DP.SOFFIT) for a, b in DP.SHOPS_S]
    r = DP.OCT_R
    for s in (-1, 1):
        c = CX + s * DP.OCT_S
        holes += [(c - r, c + r, DP.OCT_Z - r, DP.OCT_Z + r), (c - 0.52, c + 0.52, 1.25, 2.40)]
    holes += [(0.55, 4.55, 0, 3.17), (5.15, 8.9, 0, 3.17)]
    slabs(S, -g, W + g, holes, shift=CX)
    for s in (-1, 1):
        c = CX + s * DP.OCT_S
        octagon_window(S, c)
        small_window(S, c - 0.52, c + 0.52, 1.25, 2.40)
    entrance(S, CX, DP.ENT_S, "169")
    for (a, b), what in zip(DP.SHOPS_S, ("lostboy", "cortadito", "primo", "boul2")):
        shop(S, CX + a, CX + b, what)
    annex(S)
    # NE 2nd Avenue
    y0, y1 = CY - DP.BREAK, CY + DP.BREAK
    slabs(E, -g, y0, [(CY + a, CY + b, 0, DP.SOFFIT) for a, b in DP.SHOPS_E[:1]], shift=CY)
    slabs(E, y1, D, [(CY + a, CY + b, 0, DP.SOFFIT) for a, b in DP.SHOPS_E[1:]], shift=CY)
    for (a, b), what in zip(DP.SHOPS_E, ("boul", "bank")):
        shop(E, CY + a, CY + b, what)
    o, _, _ = DP.ENT_E
    holes = [(CY - o, CY + o, 0, DP.SOFFIT)]
    for s in (-1, 1):
        c = CY + s * DP.OCT_E
        holes += [(c - r, c + r, DP.OCT_Z - r, DP.OCT_Z + r)]
    holes += [(CY - DP.OCT_E - 0.76, CY - DP.OCT_E + 0.76, 0.95, 2.40), (CY + DP.OCT_E - 0.76, CY + DP.OCT_E + 0.76, 0, 2.40)]
    slabs(B, y0 - g, y1 + g, holes, shift=CY)
    for s in (-1, 1):
        octagon_window(B, CY + s * DP.OCT_E)
        c = CY + s * DP.OCT_E
        for a, b, z0, z1 in ((c - 1.20, c - 1.185, 0, 3.17), (c + 1.185, c + 1.20, 0, 3.17), (c - 1.2, c + 1.2, 3.155, 3.17)):      # the slab that frames each
            B.bar("Enamel", a, b, z0, z1, 0, 0.012, L(DP.GRANITE_C) * 3.0, 0.2)
    small_window(B, CY - DP.OCT_E - 0.76, CY - DP.OCT_E + 0.76, 0.95, 2.40)
    bank_door(B, CY + DP.OCT_E)
    entrance(B, CY, DP.ENT_E)
    for y, t in ((y0, -1), (y1, 1)):                            # the breakfront's sides
        f = Face((W, y - g, 0), (1, 0)) if t < 0 else Face((W + DP.OUT + g, y + g, 0), (-1, 0))
        slabs(f, 0, DP.OUT + g, [], fleck=False)
        f = Face((W, y, 0), (1, 0)) if t < 0 else Face((W + DP.OUT, y, 0), (-1, 0))
        for z0, z1 in ((DP.GRANITE, DP.PARAPET), (DP.PARAPET, DP.SHOULDER_TOP + 0.02)):
            f.flat("Stone", 0, DP.OUT, z0, z1, 0, dirty(L(DP.STONE), 0.08), 0.15)
    # the granite's top edge, and its ends
    pts = [(0, 0), (W, 0), (W, y0), (W + DP.OUT, y0), (W + DP.OUT, y1), (W, y1), (W, D)]
    ring(pts, [(g, DP.GRANITE - 0.001), (g - 0.012, DP.GRANITE + 0.012), (-0.1, DP.GRANITE + 0.014)], (96, 94, 92), closed=False, step=3.0, kind="Enamel", alpha=0.35, caps=False)
    N_F.flat("Stucco", 0, W - XT, 0, DP.GRANITE, 0, DP.COURT, 0.4)
    E.poly("Enamel", [(D, 0, 0), (D, 0, -0.5), (D, DP.GRANITE, -0.5), (D, DP.GRANITE, 0)], DP.GRANITE_C, 0.2, want=(1, 0, 0))
    S.poly("Enamel", [(-g, 0, 0), (-g, 0, -0.5), (-g, DP.GRANITE, -0.5), (-g, DP.GRANITE, 0)], DP.GRANITE_C, 0.2, want=(-1, 0, 0))


def annex(S):
    """The one-storey strip at the west: two small shops under a thin metal canopy, a flat roof."""
    g = L(DP.GRANITE_C) * 1.4
    for a, b, name, col in ((0.55, 4.55, "to let", (232, 228, 218)), (5.15, 8.9, "THE UPS STORE", (232, 178, 60))):
        edge_walls(S, "Enamel", [(a, 0), (b, 0), (b, 3.17), (a, 3.17)], -0.40, 0, g, 0.2, False)
        S.bar("Enamel", a, b, 2.62, 3.17, -0.40, -0.22, (58, 44, 34) if name != "to let" else (36, 36, 38), 0.4, "FB")
        if name != "to let":
            raised(S, [(name, 0.22)], (a + b) / 2, 2.79, -0.22, -0.20, col, "Futura.ttc")
        frames(S, a, b, 0.0, 2.62, -0.34, 4, (180, 182, 184), 0.35, "blind", True, 2.12)
    S.bar("Enamel", 0.3, 9.2, 3.22, 3.36, 0.0, 1.35, (214, 214, 210), 0.4, "FLRTB")
    S.bar("Enamel", 0.3, 9.2, 3.25, 3.33, 1.35, 1.37, (150, 152, 154), 0.35)
    W_ = Face((0, D, 0), (0, -1), 9.0)
    W_.flat("Stucco", 0, D, 0, DP.GRANITE, 0, DP.COURT, 0.5)
    N_F.flat("Stucco", W - XT, W, 0, DP.GRANITE, 0, DP.COURT, 0.5)
    ring([(XT, D - 0.0), (0.0, D), (0.0, 0.0), (XT, 0.0)], [(0.0, DP.GRANITE), (0.0, DP.GRANITE + 0.02), (-0.35, DP.GRANITE + 0.02), (-0.35, DP.GRANITE - 0.7)], DP.COURT, closed=False, step=2.0, kind="Stucco", alpha=0.5, caps=False)
    deck([(0.3, 0.3), (XT, 0.3), (XT, D - 0.3), (0.3, D - 0.3)], DP.GRANITE - 0.65, (196, 194, 188))
    Face((XT, D, 0), (0, -1), 9.5).flat("Stucco", 0.3, D - 0.3, DP.GRANITE - 0.7, DP.GRANITE + 0.02, 0, DP.COURT, 0.5)      # the tower's foot over this roof
    for y in (14.0, 26.0, 33.0):
        crate(4.8, y, DP.GRANITE - 0.65, 2.2, 1.6, 1.2)


def crate(x, y, z, w, d, h, c=(170, 172, 170)):
    """An air-handling unit on its rails: louvres, a fan's ring."""
    for s in (-0.35, 0.35):
        f = Face((x, y, z), (1, 0))
        f.bar("Enamel", -w / 2, w / 2, 0, 0.16, s * d - 0.05, s * d + 0.05, (90, 90, 90), 0.6, "FKLRT")
    for F, ln, off in ((Face((x, y - d / 2, z), (1, 0)), w, 0), (Face((x + w / 2, y, z), (0, 1)), d, 0), (Face((x, y + d / 2, z), (-1, 0)), w, 0), (Face((x - w / 2, y, z), (0, -1)), d, 0)):
        F.flat("Enamel", -ln / 2, ln / 2, 0.16, h, 0, c, 0.5)
        for k in range(int((h - 0.4) / 0.09)):
            v = 0.3 + 0.09 * k
            F.poly("Enamel", [(-ln / 2 + 0.1, v, 0.002), (ln / 2 - 0.1, v, 0.002), (ln / 2 - 0.1, v + 0.06, 0.03), (-ln / 2 + 0.1, v + 0.06, 0.03)], (128, 130, 130), 0.5)
    G.poly("Enamel", [(x - w / 2, y - d / 2, z + h), (x + w / 2, y - d / 2, z + h), (x + w / 2, y + d / 2, z + h), (x - w / 2, y + d / 2, z + h)], c, 0.5, want=(0, 0, 1))
    lathe("Enamel", (x, y), [(d * 0.32, z + h), (d * 0.34, z + h + 0.14), (d * 0.28, z + h + 0.14), (d * 0.27, z + h + 0.02), (0.0, z + h + 0.03)], (80, 82, 84), 0.5, 16)


def fronts():
    y0, y1 = CY - DP.BREAK, CY + DP.BREAK
    GRILLES[round((2.75 - 0.12) / 4, 2)] = part(bank_grille, (2.75 - 0.12) / 4 - 0.09, 0.66)
    GRILLES[round((1.90 - 0.12) / 3, 2)] = part(bank_grille, (1.90 - 0.12) / 3 - 0.09, 0.66)
    # south
    bank_floor(S_F, XT, W, [(CX + c, 4.24, 6, False, False) for c in (-13.93, -6.95, 0, 6.95, 13.93)], DP.BANK_S, [(CX - 16.5, CX + 16.5)], (CX,))
    shaft(S_F, XT, W, [(CX + c, w, k) for c, w, k in DP.SOUTH], sun=True)
    # east: the wings, the breakfront
    for a, b, s, ends in ((0.0, y0, -1, ("c", "j")), (y1, D, 1, ("j", "c"))):
        c = [CY + s * q for q in (9.18, 12.42, 15.72)]
        bank_floor(E_F, a, b, [(q, 1.90, 3, True, False) for q in c], DP.BANK_E, [(min(c) - 0.9, max(c) + 0.9)], ends=ends)
        shaft(E_F, a, b, [(CY + q, w, k) for q, w, k in DP.EAST_WINGS if q * s > 0], ends)
    bank_floor(B_F, y0, y1, [(CY + q, 2.75, 4, True, True) for q in (-4.38, 0, 4.38)], DP.BANK_E, [(CY - 7.7, CY + 7.7)], (CY,))
    crown_front(y0, y1)
    # north: the same strips, over a plain foot
    bays = [((W - CX) + c, w, k) for c, w, k in DP.SOUTH]
    ashlar(N_F, 0, W - XT, DP.GRANITE, DP.LEDGE[1])
    shaft(N_F, 0, W - XT, bays)
    # the wings' west ends
    ln = DP.WING_S
    west = lambda n: [(n / 2 + a + b, 1.12, "single") for a in (-5.0, 0, 5.0) for b in (-1.0, 1.0)]  # noqa: E731
    v0 = 7.1
    bank_floor(WS_F, 0, ln, [(q, 1.90, 3, True, False) for q in (2.4, 5.5, 8.6)], DP.BANK_E, [(1.4, 9.6)], extra=[(12.4, 13.5, v0, v0 + 1.5)])
    reveal(WS_F, 12.4, 13.5, v0, v0 + 1.5, 0, -0.24, DP.STONE)
    put(part(sash_window, 1.10, 1.5), WS_F, 12.95, v0, -0.16)
    shaft(WS_F, 0, ln, west(ln))
    ln = DP.WING_N
    ashlar(WN_F, 0, ln, DP.GRANITE, DP.LEDGE[1])
    shaft(WN_F, 0, ln, west(ln))
    # the ledge round it all
    pts = [(XT, DP.WING_S), (XT, 0), (W, 0), (W, y0), (W + DP.OUT, y0), (W + DP.OUT, y1), (W, y1), (W, D), (XT, D), (XT, D - DP.WING_N)]
    ring(pts, LEDGE_PROF[:10], DP.STONE_TRIM, closed=False, step=0.60, wear=0.35, base=0.04, block=2.2)
    lichen(pts)
    seal([(XT, 0), (W, 0), (W, D), (XT, D)], DP.GRANITE, DP.PARAPET - 0.02, DP.STONE)


def lichen(pts):
    """The ledge's slab: pale stone run with black drips, thickest near its lip, jointed every 2.2 m."""
    c0 = L(DP.STONE_TRIM)
    prof = LEDGE_PROF[9:]
    up = (0.75, 1.0, 0.92, 0.66, 0.40, 0.26, 0.30, 0.22)

    def dye(u, j):
        fine = max(0.0, vn(u * 23.0 + 9) * 0.55 + vn(u * 47.0 + 77) * 0.45 - 0.42) * 2.6
        patch = min(1.0, max(0.0, vn(u * 0.55 + 31) * 0.6 + vn(u * 1.7 + 5) * 0.5 - 0.28) * 2.0)
        f = 0.10 + 0.80 * up[j] * patch * min(1.0, 0.25 + fine) + 0.10 * vn(u * 3 + j * 11)
        return dirty(c0 * (0.94 + 0.12 * vn(math.floor(u / 2.2) * 5.3)), f, (44, 41, 37))
    m = len(pts)
    n_ = [np.array([(b[1] - a[1]), -(b[0] - a[0])]) / math.dist(a, b) for a, b in zip(pts[:-1], pts[1:])]
    mit = [n_[0]] + [(p + q) / (1 + p @ q) for p, q in zip(n_[:-1], n_[1:])] + [n_[-1]]
    s0 = 0.0
    for i in range(m - 1):
        a, b = np.array(pts[i]), np.array(pts[i + 1])
        ln = math.dist(a, b)
        n = max(1, round(ln / 0.045))
        for x in range(n):
            t0, t1 = x / n, (x + 1) / n
            gap = math.floor((s0 + t0 * ln) / 2.2) != math.floor((s0 + t1 * ln) / 2.2)
            for j in range(len(prof) - 1):
                q = []
                for t, k in ((t0, j), (t1, j), (t1, j + 1), (t0, j + 1)):
                    d, z = prof[k]
                    p = (a + mit[i] * d) * (1 - t) + (b + mit[i + 1] * d) * t
                    q.append((p[0], p[1], z))
                c = [dye(s0 + t * ln, k) for t, k in ((t0, j), (t1, j), (t1, j + 1), (t0, j + 1))]
                if gap:
                    c = [v * 0.55 for v in c]
                dz, dd = prof[j + 1][1] - prof[j][1], prof[j + 1][0] - prof[j][0]
                G.poly("Stone", q, c, 0.25, want=(n_[i][0] * dz, n_[i][1] * dz, -dd))
        s0 += ln


def crown_front(y0, y1):
    """The breakfront above the ledge: six window strips to the 16th storey, slots, tall pleats."""
    F = B_F
    w = DP.MID_W
    cs = [CY + q for q in DP.EAST_MID]
    lo, hi = DP.W16[1], DP.CROWN
    holes = [(c - w / 2, c + w / 2, DP.SILL, hi) for c in cs]
    wall(F, y0, y1, keys_to(hi, DP.PARAPET, DP.SHOULDER_TOP), 0.58, holes, ("c", "c"), 1.28, DP.STONE, tops=[(hi, 16.0)], foot=DP.LEDGE[1], depth=0, much=0.85)
    for h in holes:
        reveal(F, *h, 0.0, -0.24, DP.STONE, sides="LRB")
    t = L(DP.STONE_TRIM)
    for c in cs:
        F.flat("Stone", c - w / 2, c + w / 2, lo - 0.05, DP.W17[0], -0.21, t * 0.8, 0.2)
        F.flat("Stone", c - w / 2, c + w / 2, DP.W17[1], hi - 0.1, -0.21, t * 0.8, 0.2)
        strip(F, c, w, "single", top=True)
        F.bar("Stone", c - w / 2 - 0.05, c + w / 2 + 0.05, DP.SILL - 0.10, DP.SILL, -0.02, 0.05, dirty(t, 0.15), 0.2)
        n = 5                                                    # the scallops over the topmost window
        for k in range(n):
            x, r = c - w / 2 + w * (k + 0.5) / n, w / n / 2
            q = [(x + r * math.cos(a), lo + 0.10 - r * math.sin(a)) for a in np.linspace(0, PI, 7)]
            F.shape("Stone", [[(x - r, lo + 0.14), (x + r, lo + 0.14)] + q], -0.05, t, 0.2)
        F.bar("Stone", c - w / 2, c + w / 2, lo + 0.13, lo + 0.20, -0.24, -0.03, t, 0.2, "FTB")
        a, b = DP.W17
        pleat(F, c, w, lo + 0.30, a - 0.26, False)
        F.bar("Stone", c - w / 2 - 0.05, c + w / 2 + 0.05, a - 0.14, a, -0.24, 0.05, t, 0.2, "FLRTB")
        F.bar("Stone", c - w / 2, c + w / 2, b, b + 0.16, -0.24, -0.01, t, 0.2, "FTB")
        k = ("17",)
        if k not in STRIPS:
            STRIPS[k] = part(sash_window, w, b - a)
        put(STRIPS[k], F, c, a, -0.16)
        pleat(F, c, w, b + 0.26, hi)
    parapet(F, y0, y1, hi, [(c, w) for c in cs])


def upper():
    """The set-back storeys' other sides, the roofs and what stands on them."""
    y0, y1, X = CY - DP.BREAK, CY + DP.BREAK, W + DP.OUT
    a, b, x16, x17 = CY - DP.SHOULDER, CY + DP.SHOULDER, DP.BACK16, DP.BACK17
    P, T, H = DP.PARAPET, DP.SHOULDER_TOP, DP.CROWN
    t = L(DP.STONE_TRIM)
    for u0, u1, s, ends in ((a, y0, -1, ("c", "j")), (y1, b, 1, ("j", "c"))):      # the shoulders, on the avenue
        c, w = CY + s * 9.18, 1.45
        z0, z1 = 64.15, 66.05
        wall(E_F, u0, u1, [P, T], 0.58, [(c - 1.10, c + 1.10, P, T)], ends, 1.28, DP.STONE, tops=[(T, 6)], depth=0, much=0.8)
        reveal(E_F, c - 1.10, c + 1.10, P, T, 0, -0.24, DP.STONE, sides="LR")
        E_F.flat("Stone", c - 1.10, c + 1.10, P - 0.2, T - 0.2, -0.215, t * 0.8, 0.2) if False else None
        for x0, x1 in ((c - 1.10, c - w / 2), (c + w / 2, c + 1.10)):
            E_F.flat("Stone", x0, x1, P - 0.2, z1 + 0.2, -0.10, t, 0.2)
        E_F.bar("Stone", c - w / 2 - 0.08, c + w / 2 + 0.08, z0 - 0.14, z0, -0.24, 0.0, t, 0.2)
        E_F.flat("Stone", c - w / 2, c + w / 2, P - 0.2, z0 - 0.14, -0.10, t, 0.2)
        E_F.bar("Stone", c - 1.10, c + 1.10, z1, z1 + 0.22, -0.24, -0.02, t, 0.2, "FTB")
        E_F.bar("Stone", c - w / 2, c - w / 2 + 0.001, z0, z1, -0.24, -0.10, t, 0.2, "R")
        E_F.bar("Stone", c + w / 2 - 0.001, c + w / 2, z0, z1, -0.24, -0.10, t, 0.2, "L")
        put(part(sash_window, w, z1 - z0), E_F, c, z0, -0.16)
        pleat(E_F, c, 2.20, z1 + 0.32, T)
        parapet(E_F, u0, u1, T, [(c, 2.20)])
    # the 16th storey's south, north and west walls; the 17th's
    for F, ln in ((Face((x16, a, 0), (1, 0), 7.0), W - x16), (Face((W, b, 0), (-1, 0), 8.0), W - x16)):
        us = [2.6, 5.2, 9.2, 11.8, 15.8] if ln > 16 else [3, 7]
        hs = [(u - 0.52, u + 0.52, 64.15, 66.05) for u in us]
        ashlar(F, 0, ln, P - 1.2, T, holes=hs)
        for u in us:
            put(STRIPS["end"], F, u, 64.15, -0.18)
        F.bar("Stone", 0.012, ln - 0.012, T - 1.0, T, -0.45, -0.004, dirty(L(DP.STONE), 0.3), 0.3, "KLRT")
    for F, ln in ((Face((x17, y0, 0), (1, 0), 9.0), X - x17), (Face((X, y1, 0), (-1, 0), 10.0), X - x17)):
        us = [3.0, 6.2, 9.4, 12.6]
        ashlar(F, 0, ln, T - 1.2, H, holes=[(u - 0.6, u + 0.6, 71.5, H) for u in us])
        for u in us:
            F.bar("Stone", u - 0.6, u + 0.6, 71.4, 71.5, -0.24, 0.02, t, 0.2)
            pleat(F, u, 1.2, 71.6, H)
        parapet(F, 0, ln, H, [(u, 1.2) for u in us])
    plain(Face((x16, b, 0), (0, -1), 11.0), 0, 2 * DP.SHOULDER, P - 1.2, T, [2.5, 6.0, 9.5, 12.9, 16.4, 19.9], 1.1, [64.4], 1.7)
    plain(Face((x17, y1, 0), (0, -1), 12.0), 0, 2 * DP.BREAK, T - 1.2, H, [3.0, 8.0, 13.0], 1.1, [71.0], 1.7)
    for x, u0, u1, z in ((x16, a, b, T), (x17, y0, y1, H)):
        Face((x, u1, 0), (0, -1)).bar("Stucco", 0, u1 - u0, z - 1.0, z, -0.40, -0.004, DP.COURT, 0.5, "KLRT")
    # the light court, open to the west
    ys, yn, xs = DP.WING_S, D - DP.WING_N, DP.SPINE
    rows = [DP.SILL + DP.STOREY * k for k in range(DP.ROWS)]
    ln = xs - XT
    plain(Face((xs, ys, 0), (-1, 0), 13.0), 0, ln, DP.GRANITE, P, [2.2, 5.6, 9.0, 12.4, 15.8, 19.2, 22.6], 1.1, rows, 1.8)
    plain(Face((XT, yn, 0), (1, 0), 14.0), 0, ln, DP.GRANITE, P, [2.2, 5.6, 9.0, 12.4, 15.8, 19.2, 22.6], 1.1, rows, 1.8)
    plain(Face((xs, yn, 0), (0, -1), 15.0), 0, yn - ys, DP.GRANITE, P, [2.2, 6.3, 10.4], 1.1, rows, 1.8)
    for F, n in ((Face((xs, ys, 0), (-1, 0)), ln), (Face((XT, yn, 0), (1, 0)), ln), (Face((xs, yn, 0), (0, -1)), yn - ys)):
        F.bar("Stucco", 0, n, P - 1.1, P, -0.40, -0.004, DP.COURT, 0.5, "KLRT")
    deck([(XT, ys), (xs, ys), (xs, yn), (XT, yn)], 16.4, (176, 172, 164))
    Face((XT, yn, 0), (0, -1)).flat("Stucco", 0, yn - ys, DP.GRANITE, 17.2, 0, DP.COURT, 0.5)
    Face((XT + 0.3, ys, 0), (0, 1)).flat("Stucco", 0, yn - ys, 16.3, 17.2, 0, DP.COURT, 0.5)
    G.poly("Stucco", [(XT, ys, 17.2), (XT + 0.3, ys, 17.2), (XT + 0.3, yn, 17.2), (XT, yn, 17.2)], DP.COURT, 0.5, want=(0, 0, 1))
    # the roofs, white-coated
    white = (214, 213, 207)
    e = 0.45
    deck([(XT + e, e), (W - e, e), (W - e, D - e), (XT + e, D - e), (XT + e, yn + 0.4), (xs + 0.4, yn + 0.4), (xs + 0.4, ys - 0.4), (XT + e, ys - 0.4)], P - 1.0, white)
    deck([(x16 + 0.3, a + 0.3), (W - 0.3, a + 0.3), (W - 0.3, b - 0.3), (x16 + 0.3, b - 0.3)], T - 0.95, white)
    deck([(x17 + 0.3, y0 + 0.3), (X - 0.4, y0 + 0.3), (X - 0.4, y1 - 0.3), (x17 + 0.3, y1 - 0.3)], H - 0.95, white)
    # the machine room (its height is OSM's 260 ft), the chimney at the north-west, plant
    bx0, bx1, by0, by1 = 38.5, 47.0, CY - 3.6, CY + 3.6
    m = DP.MACHINE
    for F, n, us in ((Face((bx0, by0, 0), (1, 0), 21.0), bx1 - bx0, [2.2, 6.2]), (Face((bx1, by0, 0), (0, 1), 22.0), by1 - by0, [3.6]), (Face((bx1, by1, 0), (-1, 0), 23.0), bx1 - bx0, [2.2, 6.2]), (Face((bx0, by1, 0), (0, -1), 24.0), by1 - by0, [3.6])):
        plain(F, 0, n, H - 1.0, m, us, 1.0, [H + 0.9], 1.3)
        F.bar("Stucco", -0.08, n + 0.08, m - 0.22, m, 0, 0.08, DP.COURT, 0.4, "FLRTB")
    deck([(bx0, by0), (bx1, by0), (bx1, by1), (bx0, by1)], m, white)
    cx, cy, r = XT + 1.7, D - 1.7, 0.85
    q = [(cx - r, cy - r), (cx + r, cy - r), (cx + r, cy + r), (cx - r, cy + r)]
    for i in range(4):
        F = Face((*q[i], 0), ((q[(i + 1) % 4][0] - q[i][0]) / (2 * r), (q[(i + 1) % 4][1] - q[i][1]) / (2 * r)), 30.0 + i)
        F.flat("Stucco", 0, 2 * r, P - 1.0, P + 2.9, 0, DP.WHITE, 0.4)
        F.bar("Stucco", -0.08, 2 * r + 0.08, P + 2.7, P + 2.9, 0, 0.08, DP.WHITE, 0.4)
        G.poly("Stucco", [(*q[i], P + 2.9), (*q[(i + 1) % 4], P + 2.9), (cx, cy, P + 4.3)], DP.WHITE, 0.4, want=((q[i][0] + q[(i + 1) % 4][0]) / 2 - cx, (q[i][1] + q[(i + 1) % 4][1]) / 2 - cy, 1))
    for x, y, z, w, d, h in ((16, 7.5, P - 1, 3.4, 2.2, 1.7), (24, 7.6, P - 1, 3.4, 2.2, 1.7), (18, D - 7.5, P - 1, 3.0, 2.0, 1.6), (28, D - 8, P - 1, 4.2, 2.4, 1.9), (42, 5, P - 1, 2.4, 1.8, 1.4), (49, D - 6, P - 1, 2.4, 1.8, 1.4)):
        crate(x, y, z, w, d, h)
    for x, y in ((31, 6.5), (33, D - 6.5)):                       # the stairs' heads
        for F in (Face((x - 2, y - 1.6, 0), (1, 0), x), Face((x + 2, y - 1.6, 0), (0, 1), x), Face((x + 2, y + 1.6, 0), (-1, 0), x), Face((x - 2, y + 1.6, 0), (0, -1), x)):
            F.flat("Stucco", 0, 4 if abs(F.U[0]) > 0.5 else 3.2, P - 1, P + 1.7, 0, DP.COURT, 0.4)
        deck([(x - 2, y - 1.6), (x + 2, y - 1.6), (x + 2, y + 1.6), (x - 2, y + 1.6)], P + 1.7, white)


# --- The street -------------------------------------------------------------------------------------------------------
def tile(x0, x1, y0, y1, z, c, kind="Stucco", alpha=0.4):
    G.poly(kind, [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], c, alpha, want=(0, 0, 1))


def paving():
    ks, ke = DP.KERB_S, DP.KERB_E
    x0, x1 = -0.3, W + ke
    dark, pale = (74, 74, 78), (196, 188, 174)
    for a, b in ((x0, W), (W, x1)):                            # (the bed, cut where the walk begins to climb the other way)
        for p, q in ((-ks, -ks / 2), (-ks / 2, 0.0), (0.0, 0.6)):
            tile(a, b, p, q, -0.004, (92, 88, 82))
    tile(W, x1, 0.0, D + 0.3, -0.004, (92, 82, 74))
    tile(W - 0.4, W, 0.0, D + 0.3, -0.004, (92, 82, 74))
    # Flagler Street: pale pavers laid on the diagonal, in fields between dark granite bands
    n = 13
    w = (x1 - x0) / n
    for i in range(n):
        a, b = x0 + w * i, x0 + w * (i + 1)
        tile(a, a + 0.36, -ks + 0.62, -0.02, 0.018, tone(dark, 0.10), alpha=0.3)
        f, g = (a + 0.37, b - 0.005), (-ks + 0.62, -0.42)
        s = 0.42
        for k in range(-int((g[1] - g[0]) / s) - 1, int((f[1] - f[0]) / s) + 2):      # the diamonds, clipped to the field
            for j in range(0, int((f[1] - f[0] + g[1] - g[0]) / s) + 2):
                cx, cy = f[0] + (k + j) * s / 2 * 1.0, g[0] + (j - k) * s / 2
                if not (f[0] - s / 2 < cx < f[1] + s / 2 and g[0] - s / 2 < cy < g[1] + s / 2):
                    continue
                h = s / 2 - 0.005
                P = clip([(cx - h, cy), (cx, cy - h), (cx + h, cy), (cx, cy + h)], f[0], f[1], g[0], g[1])
                if len(P) > 2:
                    c = dirty(tone(pale, 0.07, 0.02), 0.30 * max(0.0, vn(cx * 0.9 + 3) + vn(cy * 1.1 + 40) - 0.9), (96, 88, 78))
                    G.poly("Stucco", [(*p, 0.018) for p in P], c, 0.35, want=(0, 0, 1))
        tile(a + 0.37, b, -0.41, -0.02, 0.018, tone(dark, 0.08), alpha=0.3)
        for q in range(3):                                      # the kerb: long granite stones
            u, v = a + w * q / 3 + 0.004, a + w * (q + 1) / 3 - 0.004
            tile(u, v, -ks, -ks + 0.30, 0.018, tone((172, 160, 148), 0.08), alpha=0.35)
            G.poly("Stucco", [(u, -ks, -0.17), (v, -ks, -0.17), (v, -ks, 0.018), (u, -ks, 0.018)], tone((158, 146, 136), 0.08), 0.4, want=(0, -1, 0))
        tile(a, b, -ks + 0.305, -ks + 0.615, 0.018, tone(dark, 0.08), alpha=0.3)
    # NE 2nd Avenue: rosy concrete, scored
    s = 1.52
    nx, ny = 3, round(D / s)
    for i in range(nx):
        for j in range(ny):
            a, b = W + (ke - 0.18) * i / nx, W + (ke - 0.18) * (i + 1) / nx
            p, q = (D + 0.3) * j / ny, (D + 0.3) * (j + 1) / ny
            c = dirty(tone((186, 168, 154), 0.05, 0.02), 0.10 + 0.35 * max(0.0, vn(i * 1.3 + j * 2.7) - 0.5), (92, 80, 72))
            tile(max(a, W - 0.4) + 0.005 if i else W - 0.4, b - 0.005, p + 0.005, q - 0.005, 0.018, c)
    for j in range(16):
        p, q = (D + 0.3) * j / 16 + 0.004, (D + 0.3) * (j + 1) / 16 - 0.004
        tile(x1 - 0.18, x1, p, q, 0.018, tone((166, 156, 146), 0.06))
        G.poly("Stucco", [(x1, p, -0.17), (x1, q, -0.17), (x1, q, 0.018), (x1, p, 0.018)], tone((158, 148, 138), 0.06), 0.4, want=(1, 0, 0))
    G.poly("Stucco", [(x1, -ks, -0.17), (x1, 0, -0.17), (x1, 0, 0.018), (x1, -ks, 0.018)], (158, 148, 138), 0.4, want=(1, 0, 0))
    for x, y in ((26.6, -2.0), (43.0, -3.2)):
        lathe("Enamel", (x, y), [(0.36, 0.018), (0.36, 0.024), (0.0, 0.025)], (62, 58, 54), 0.6, 20)


def clip(P, x0, x1, y0, y1):
    for ax, lim, s in ((0, x0, 1), (0, x1, -1), (1, y0, 1), (1, y1, -1)):
        out = []
        for a, b in zip(P, P[1:] + P[:1]):
            ia, ib = (a[ax] - lim) * s >= 0, (b[ax] - lim) * s >= 0
            if ia:
                out.append(a)
            if ia != ib:
                t = (lim - a[ax]) / (b[ax] - a[ax])
                out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
        P = out
        if not P:
            break
    return P


def furniture():
    post = part(lambda F: street_lamp(0, 0, (1, 0)))
    for x, y, way in DP.STREET_LAMPS:
        put(post, Face((x, y, 0), (1, 0) if way == 0 else (0, 1)), 0, 0, 0, 1.22)
    for x, y, k in DP.PALMS:                                     # low stone beds under the palms
        r = 0.72
        lathe("Stone", (x, y), [(r + 0.10, 0.018), (r + 0.12, 0.10), (r + 0.06, 0.34), (r - 0.04, 0.36), (r - 0.06, 0.22), (0, 0.26)], (196, 188, 174), 0.2, 28)
        lathe("Stucco", (x, y), [(r - 0.05, 0.27), (0, 0.30)], (62, 46, 36), 0.6, 20)
        groundcover(x, y, r - 0.08, 0.29)
    for x, y, *_ in DP.TREES:
        h = 0.62
        tile(x - h, x + h, y - h, y + h, 0.022, (58, 46, 38), alpha=0.6)
        for a in np.linspace(-h, h, 13):
            for s in (0, 1):
                p = [(x + a, y - h, 0.03), (x + a, y + h, 0.03)] if s else [(x - h, y + a, 0.03), (x + h, y + a, 0.03)]
                tube("Enamel", p, 0.010, DP.IRON, 0.6, 3)
    for x, y, w, h in DP.BOXES:                                  # the bank's square planter
        c = (74, 72, 58)
        for F in (Face((x - 0.5, y - w / 2, 0), (1, 0)), Face((x + 0.5, y - w / 2, 0), (0, 1)), Face((x + 0.5, y + w / 2, 0), (-1, 0)), Face((x - 0.5, y + w / 2, 0), (0, -1))):
            ln = 1.0 if abs(F.U[0]) > 0.5 else w
            F.flat("Enamel", 0, ln, 0.03, h, 0, c, 0.4)
            F.bar("Enamel", 0, ln, h - 0.05, h, -0.06, 0.012, c, 0.4)
        tile(x - 0.46, x + 0.46, y - w / 2 + 0.04, y + w / 2 - 0.04, h - 0.07, (58, 44, 34), alpha=0.6)
    for i, (x, y) in enumerate(DP.SEATS):                        # the pebble seats of the new Flagler Street
        for k, (dx, dy, r, h) in enumerate(((0, 0, 0.44, 0.44), (0.85, 0.18, 0.32, 0.34))):
            prof = [(r * 0.82, 0.018), (r * 0.97, h * 0.25), (r, h * 0.5), (r * 0.93, h * 0.78), (r * 0.70, h * 0.95), (0.0, h)]
            lathe("Stone", (x + dx, y + dy), prof, (206, 202, 192), 0.15, 24)


def groundcover(x, y, r, z):
    """Low strap-leaved planting."""
    for _ in range(90):
        a, q = RNG.uniform(0, 2 * PI), r * math.sqrt(RNG.random())
        px, py = x + q * math.cos(a), y + q * math.sin(a)
        c = L(RNG.choice(((70, 104, 48), (90, 122, 56), (52, 84, 44))))
        for k in range(5):
            b = RNG.uniform(0, 2 * PI)
            ln, w = RNG.uniform(0.14, 0.26), 0.012
            t = (math.cos(b), math.sin(b))
            G.poly("Leaf", [(px - t[1] * w, py + t[0] * w, z), (px + t[1] * w, py - t[0] * w, z), (px + t[0] * ln * 0.55, py + t[1] * ln * 0.55, z + ln)], c, 0.4, want=(t[0], t[1], 0.6))


def model():
    import time
    t = time.time()
    for f in (street_storey, fronts, upper, paving, furniture):
        f()
        print("%-14s %5.1f s  %8d triangles" % (f.__name__, time.time() - t, sum(G.count().values()) + sum(len(c[0]) // 3 for v in BULK.values() for c in v)), flush=True)


def everything():
    out = G.arrays()
    for kind, chunks in BULK.items():
        more = [np.concatenate([c[i] for c in chunks]) for i in range(4)]
        out[kind] = [np.concatenate([a, b]) for a, b in zip(out[kind], more)] if kind in out else more
    for P, *_ in out.values():                                 # the pavement climbs to its kerb, with all that stands on it
        P[:, 2] += DP.climb(P[:, 0], P[:, 1]) * np.clip((2.8 - P[:, 2]) / 0.8, 0, 1)
    return out


def export(data):
    os.makedirs(os.path.join(HERE, "models"), exist_ok=True)
    np.savez_compressed(DP.GEOMETRY, **{kind + s: v.astype(np.float32)
                                        for kind, arrays in data.items() for s, v in zip(("_P", "_N", "_C", "_U"), arrays)})
    print("GEOMETRY", {k: len(v[0]) // 3 for k, v in data.items()}, "total", sum(len(v[0]) // 3 for v in data.values()))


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
    for p in DP.props():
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
SUN = (0.52, -0.66, 0.74)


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
    asphalt = (0.13, 0.128, 0.125)
    ks, ke = DP.KERB_S, DP.KERB_E

    def lay(name, x0, y0, z0, x1, y1, z1, col, kind=None):
        block(name, (x0, y0, z0), (x1, y1, z1), col, kind=kind)
        return scene.collection.objects[-1]
    lay("ground", -700, -700, -0.16, 700, 700, -0.16, (0.17, 0.165, 0.155))
    lay("flagler", -700, -16.5, -0.13, 700, -ks, -0.13, asphalt)
    lay("avenue", W + ke, -700, -0.12, W + ke + 11.5, 700, -0.12, asphalt)
    lay("walk_s", -700, -21.0, -0.13, W + ke, -16.5, 0.02, (0.46, 0.43, 0.38))
    lay("walk_e", W + ke + 11.5, -5, -0.13, W + ke + 16, 700, 0.02, (0.46, 0.42, 0.37))
    lay("walk_w", -700, -ks, -0.13, -0.3, 0, 0.02, (0.46, 0.43, 0.38))
    lay("walk_n", W, D + 0.3, -0.13, W + ke, 200, 0.02, (0.44, 0.39, 0.34))
    for k in range(-20, 24):
        lay("dash", 5.0 * k, -10.9, -0.126, 5.0 * k + 2.4, -10.75, -0.126, (0.62, 0.45, 0.10))
    # its neighbours, plain: the 777 mall, the block to the north, what faces it over the two streets
    for name, *q, col in (("mall", -34, 0.2, 0, -0.35, 40, 13.5, (0.56, 0.50, 0.44)), ("north", 8, D + 0.35, 0, W, D + 34, 12.6, (0.72, 0.66, 0.52)),
                          ("across1", 4, -52, 0, 50, -21, 11, (0.46, 0.36, 0.28)), ("across2", -40, -50, 0, 2, -21, 15, (0.55, 0.52, 0.47)),
                          ("ave1", W + ke + 16, 2, 0, W + ke + 48, 40, 11, (0.62, 0.59, 0.53)), ("tower", W + ke + 60, 30, 0, W + ke + 90, 60, 120, (0.62, 0.64, 0.66)), ("ave2", W + ke + 16, -60, 0, W + ke + 46, -21, 12, (0.52, 0.45, 0.37))):
        NEIGHBOURS.append(lay(name, *q, col, "windows"))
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
        # what it throws on the stone is half cloud: greyer than the blue the camera sees
        bw, mix, path = (nt.nodes.new("ShaderNode" + n) for n in ("RGBToBW", "Mix", "LightPath"))
        mix.data_type = "RGBA"
        nt.links.new(sky.outputs[0], bw.inputs[0])
        f = nt.nodes.new("ShaderNodeMath")
        f.operation = "MULTIPLY_ADD"
        nt.links.new(path.outputs["Is Diffuse Ray"], f.inputs[0])
        f.inputs[1].default_value, f.inputs[2].default_value = 0.7, 0.0
        nt.links.new(f.outputs[0], mix.inputs["Factor"])
        nt.links.new(sky.outputs[0], next(i for i in mix.inputs if i.name == "A" and i.type == "RGBA"))
        nt.links.new(bw.outputs[0], next(i for i in mix.inputs if i.name == "B" and i.type == "RGBA"))
        nt.links.new(next(o for o in mix.outputs if o.type == "RGBA"), bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 0.34
        d = bpy.data.lights.new("sun", "SUN")
        d.energy, d.color, d.angle = 4.8, (1.0, 0.94, 0.84), math.radians(0.53)
        o = bpy.data.objects.new("sun", d)
        scene.collection.objects.link(o)
        o.rotation_euler = (-Vector(SUN)).to_track_quat("-Z", "Y").to_euler()
        return
    bg.inputs["Color"].default_value = (0.026, 0.026, 0.040, 1)
    bg.inputs["Strength"].default_value = 1.0
    for q in DP.lights():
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
        scene.collection.objects.link(o)
        o.location = q["at"]
        o.visible_glossy = False


def camera(eye, at, fov, size):
    d = bpy.data.cameras.new("cam")
    d.sensor_fit = "VERTICAL"
    d.angle_y = math.radians(fov)
    d.clip_end = 5000
    o = bpy.data.objects.new("cam", d)
    scene.collection.objects.link(o)
    o.location = eye
    o.rotation_euler = (Vector(at) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    scene.camera = o
    scene.render.resolution_x, scene.render.resolution_y = size


def street_view(eye, look, tilt, fov, size=(1323, 896)):
    """A solved Street View camera: `look` its bearing in the frame, degrees from +y towards +x."""
    h, t = math.radians(look), math.radians(tilt - 90)
    return eye, (eye[0] + 10 * math.sin(h) * math.cos(t), eye[1] + 10 * math.cos(h) * math.cos(t), eye[2] + 10 * math.sin(t)), fov, size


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
    scene.view_settings.exposure = -0.75 if "night" not in name else 0.55
    scene.render.filepath = os.path.join(SHOTS, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", scene.render.filepath, flush=True)


X = W + DP.OUT
VIEWS = {
    "day": ((W + 66.0, -78.0, 5.0), (CX + 9, 12, 37.0), 52, (1300, 1600)),
    "front": ((CX, -200.0, 38.0), (CX, 0.0, 39.0), 24, (1300, 1600)),
    "east": ((W + 200.0, CY, 38.0), (W, CY, 39.0), 25, (1300, 1600)),
    "street": ((8.0, -13.5, 1.7), (38.0, 0.0, 8.0), 68, (1600, 1100)),
    "avenue": ((W + 13.0, -4.0, 1.7), (W, 24.0, 7.5), 68, (1600, 1100)),
    "corner": ((W + 18.0, -17.0, 1.7), (W - 8, 8.0, 13.0), 74, (1600, 1200)),
    "door": ((CX - 1.6, -7.6, 1.7), (CX, 0.6, 3.0), 52, (1500, 1200)),
    "door_e": ((X + 8.2, CY, 1.8), (X, CY, 3.2), 52, (1500, 1200)),
    "brass": ((CX - 0.5, -2.2, 1.7), (CX, 1.0, 2.5), 62, (1400, 1200)),
    "frieze": ((X + 14.0, CY - 3.0, 9.0), (X, CY + 0.5, 14.6), 30, (1600, 1000)),
    "shaft": ((X + 22.0, CY + 1.0, 14.0), (X, CY + 5.0, 22.0), 32, (1500, 1100)),
    "crown": ((X + 48.0, CY - 16.0, 46.0), (X, CY, 67.5), 28, (1600, 1100)),
    "walk": ((30.0, -6.0, 9.0), (30.0, -2.5, 0.0), 60, (1400, 900)),
    "cap": ((X + 9.0, CY - 1.0, 72.0), (X, CY + 1.5, 75.2), 26, (1400, 900)),
    "pend": ((X + 10.0, CY + 10.0, 61.5), (X, CY + 12.4, 62.2), 26, (1400, 900)),
    "shops": ((22.0, -10.0, 1.7), (17.6, 0.0, 2.7), 60, (1600, 1000)),
    "bank": ((W + 9.0, CY + 9.0, 1.7), (W, CY + 13.0, 2.6), 62, (1600, 1000)),
    "aerial": ((-70.0, -95.0, 118.0), (CX, CY, 36.0), 36, (1500, 1400)),
    "west": ((-58.0, -46.0, 4.0), (CX - 8, 8, 32.0), 56, (1300, 1600)),
    "match": street_view((W + 8.15, 20.3, 1.95), -91.8, 90, 90),
    "match_up": street_view((W + 8.15, 20.3, 1.95), -91.8, 125, 90),
    "match_e21": street_view((X + 11.07, CY - 0.6, 2.5), -90.0, 92, 75),
    "match_s": street_view((27.0, -9.2, 1.95), 2.7, 90, 90),
    "match_s22": street_view((CX - 1.75, -12.6, 2.3), 0.0, 95, 75),
}
NEAR = ("street", "avenue", "corner", "door", "door_e", "brass", "shops", "bank", "match", "match_up", "match_e21", "match_s", "match_s22", "frieze", "shaft")


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if "--reuse" in args:                                      # pictures only, of the geometry last written
        d = np.load(DP.GEOMETRY)
        data = {k[:-2]: [d[k[:-2] + t].astype(float) for t in ("_P", "_N", "_C", "_U")] for k in d.files if k.endswith("_P")}
    else:
        model()
        data = everything()
        export(data)
    if "--render" not in args:
        return
    os.makedirs(SHOTS, exist_ok=True)
    wanted = [a for a in args if not a.startswith("--")]
    samples = 20 if "--draft" in args else 80
    scene.render.resolution_percentage = 50 if "--draft" in args else 100
    plain_name = lambda n: n[6:] if n.startswith("night_") else ("day" if n == "night" else n)  # noqa: E731
    for night in (False, True):
        names = [w for w in wanted if w.startswith("night") == night]
        if not names:
            continue
        picture_scene(data, night, "--bare" not in args)
        for name in sorted(names, key=lambda n: plain_name(n) in NEAR):
            for o in NEIGHBOURS:                               # the views from afar leave the neighbours out
                o.hide_render = plain_name(name) not in NEAR
            camera(*VIEWS[plain_name(name)])
            render(name, samples)
    if "--save" in args:                                       # the scene by day, to open and look round
        if not any(not w.startswith("night") for w in wanted):
            picture_scene(data, False)
        for o in NEIGHBOURS:
            o.hide_render = True
        camera(*VIEWS["day"])
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SHOTS, "dupont.blend"), compress=True)


main()
