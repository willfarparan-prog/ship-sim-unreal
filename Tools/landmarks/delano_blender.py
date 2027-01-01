"""Models the Delano (delano.py has its dimensions and sources) in Blender and writes what the
game takes: triangles by landmark material with their colours.

  blender -b --factory-startup -P Tools/landmarks/delano_blender.py [-- --render day night street match ...]

Writes models/delano_geo.npz and, with --render, pictures of exactly that data (with the
game's own plants beside it) to Saved/Landmarks/delano/, and delano.blend there.

The frame: x along the front from its north corner, y into the lot, z up. A Face has u along
it to the viewer's right, v up and d out from it.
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
import delano as DE  # noqa: E402
from kit import lin  # noqa: E402

PROJECT = os.path.dirname(os.path.dirname(HERE))
SHOTS = os.path.join(PROJECT, "Saved", "Landmarks", "delano")
TEX = os.path.join(HERE, "models", "dyer_tex")
GROUND_TEX = os.path.join(PROJECT, "Tools", "textures", "ground")

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
RNG = random.Random(1947)
W, D, C = DE.W, DE.D, DE.C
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


def dirty(c, f, to=DE.GRIME):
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


# --- Mouldings ----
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


# --- Walls ----------------------------------------------------------------------------------------
Z = np.array([0, 0, 1.0])
CH = 0.03                       # the arrises' rounding


def stucco(F, base=0.10, foot=False, sills=()):
    """The white stucco's weather: soft runs under the sills and the parapets, a grey foot."""
    c0 = L(DE.WHITE)

    def f(u, v):
        x = F.o[0] + F.U[0] * u + F.o[1] * 1.7 + F.U[1] * u + F.seed
        z = F.o[2] + v
        s = streak(x)
        k = 0.035 * vn(x * 0.6 + z * 0.21) + 0.02 * vn(z * 1.3 + 90)
        k += 0.10 * s * (0.35 + 0.65 * vn(z * 0.33 + x))
        if foot:
            k += 0.22 * max(0.0, 1 - z / 0.9) * (0.5 + 0.5 * s)
        return dirty(c0, k, DE.GRIME)
    return f


def wall(p0, p1, z0, z1, holes=(), cut=(0.0, 0.0), foot=False, reveal=0.10, step=1.6, colour=None, kind="Stucco", seed=0.0):
    """A wall from plan point p0 to p1 (its outside to the right of the way) with holes
    [(u0, u1, z0, z1, open left, open right)]: an open side wraps round the corner. `cut`
    draws the ends in for the arrises. Returns its Face (u from p0, v = z)."""
    p0, p1 = np.array(p0, float), np.array(p1, float)
    ln = np.linalg.norm(p1 - p0)
    F = Face((p0[0], p0[1], 0.0), tuple((p1 - p0) / ln), seed)
    F.length = ln
    a, b = cut[0], ln - cut[1]
    col = colour or stucco(F, foot=foot)
    us = {a, b}
    vs = {z0, z1}
    H = []
    for h in holes:
        u0, u1 = (a if h[4] else h[0]), (b if h[5] else h[1])
        H.append((u0, u1, h[2], h[3], h[4], h[5], h[0], h[1]))
        us |= {u0, u1}
        vs |= {h[2], h[3]}

    def fill(s):
        s = sorted(s)
        out = [s[0]]
        for q in s[1:]:
            if q - out[-1] < 1e-5:
                continue
            n = max(1, int(math.ceil((q - out[-1]) / step)))
            p = out[-1]
            out += [p + (q - p) * i / n for i in range(1, n + 1)]
        return out
    us, vs = fill(us), fill(vs)
    for i in range(len(us) - 1):
        um = (us[i] + us[i + 1]) / 2
        for j in range(len(vs) - 1):
            vm = (vs[j] + vs[j + 1]) / 2
            if any(h[0] < um < h[1] and h[2] < vm < h[3] for h in H):
                continue
            q = [(us[i], vs[j]), (us[i + 1], vs[j]), (us[i + 1], vs[j + 1]), (us[i], vs[j + 1])]
            F.poly(kind, [(u, v, 0) for u, v in q], [col(u, v) for u, v in q], 0.12)
    r = -reveal
    shade = L(DE.WHITE) * 0.93
    for u0, u1, v0, v1, ol, orr, h0, h1 in H:
        w0, w1 = (h0 if ol else u0), (h1 if orr else u1)
        F.poly(kind, [(w0, v0, 0), (w1, v0, 0), (w1, v0, r), (w0, v0, r)], dirty(shade, 0.12, DE.GRIME), 0.12, want=(0, 1, 0))
        F.poly(kind, [(w0, v1, 0), (w1, v1, 0), (w1, v1, r), (w0, v1, r)], shade, 0.12, want=(0, -1, 0))
        if not ol:
            F.poly(kind, [(u0, v0, 0), (u0, v1, 0), (u0, v1, r), (u0, v0, r)], shade, 0.12, want=(1, 0, 0))
        if not orr:
            F.poly(kind, [(u1, v0, 0), (u1, v1, 0), (u1, v1, r), (u1, v0, r)], shade, 0.12, want=(-1, 0, 0))
    return F


def arris(p, Ua, Ub, z0, z1, gaps=(), colour=None, kind="Stucco"):
    """The rounded corner at plan point p between walls running along Ua and then Ub."""
    p, Ua, Ub = (np.array(q, float) for q in (p, Ua, Ub))
    a, b = p - Ua * CH, p + Ub * CH
    na, nb = np.array([Ua[1], -Ua[0], 0]), np.array([Ub[1], -Ub[0], 0])
    c = L(colour or DE.TRIM)
    z = [z0]
    for g0, g1 in sorted(gaps):
        z += [g0, g1]
    z.append(z1)
    for v0, v1 in zip(z[::2], z[1::2]):
        if v1 - v0 > 1e-4:
            G.poly(kind, [(*a, v0), (*b, v0), (*b, v1), (*a, v1)], c, 0.12, normals=[na, nb, nb, na], want=na + nb)


def unit(a, b):
    d = np.array(b, float) - np.array(a, float)
    return d / np.linalg.norm(d)


def convex(a, b, c):
    u, v = unit(a, b), unit(b, c)
    return u[0] * v[1] - u[1] * v[0] > 1e-3


def run(path, tops, z0, holes=None, foot=False, ends=(False, False)):
    """Walls along a plan path; tops: one height a wall; holes: {wall: [hole]}. Rounds the arrises."""
    holes = holes or {}
    n = len(path) - 1
    turn = [ends[0]] + [convex(path[i - 1], path[i], path[i + 1]) for i in range(1, n)] + [ends[1]]
    faces = []
    for i in range(n):
        faces.append(wall(path[i], path[i + 1], z0, tops[i], holes.get(i, ()), (CH if turn[i] else 0, CH if turn[i + 1] else 0), foot, seed=31.0 * i))
    for i in range(1, n):
        if turn[i]:
            gaps = [(h[2], h[3]) for h in holes.get(i - 1, ()) if h[5]]
            arris(path[i], unit(path[i - 1], path[i]), unit(path[i], path[i + 1]), z0, min(tops[i - 1], tops[i]), gaps)
    return faces


def offset(poly, d, closed=True):
    """A plan path moved out by d (its outside to the right of the way), mitred."""
    n = len(poly)
    out = []
    for i in range(n):
        p = np.array(poly[i], float)
        a = unit(poly[i - 1], p) if closed or i > 0 else None
        b = unit(p, poly[(i + 1) % n]) if closed or i < n - 1 else None
        a = b if a is None else a
        b = a if b is None else b
        na, nb = np.array([a[1], -a[0]]), np.array([b[1], -b[0]])
        out.append(p + (na + nb) * d / max(1 + na @ nb, 0.3))
    return out


def band(path, prof, colour=None, closed=False, kind="Stucco", caps=(True, True), wear=0.08, step=1.2):
    """A moulding [(out, z)] (from the foot up, over the top and back) along a plan path."""
    c0 = L(colour or DE.TRIM)
    pn = profile_normals(prof)
    n = len(path)
    lines = [offset(path, d, closed) for d, _ in prof]
    for i in range(n if closed else n - 1):
        k = (i + 1) % n
        a, b = unit(path[i], path[k]), None
        nn = np.array([a[1], -a[0], 0])
        ln = np.linalg.norm(np.array(path[k], float) - np.array(path[i], float))
        m = max(1, int(ln / step))
        for j in range(len(prof) - 1):
            na, nb = pn[j]
            Na, Nb = nn * na[0] + Z * na[1], nn * nb[0] + Z * nb[1]
            for s in range(m):
                q = []
                for line, z, t in ((lines[j], prof[j][1], s / m), (lines[j], prof[j][1], (s + 1) / m), (lines[j + 1], prof[j + 1][1], (s + 1) / m), (lines[j + 1], prof[j + 1][1], s / m)):
                    p = line[i] * (1 - t) + line[k] * t
                    q.append((p[0], p[1], z))
                cs = [dirty(c0, wear * streak(p[0] + p[1] * 1.3) * (1.6 if Na[2] > 0.5 else 0.8), DE.GRIME) for p in q]
                G.poly(kind, q, cs, 0.12, normals=[Na, Na, Nb, Nb], want=Na + Nb)
    if not closed:
        for on, i, s in ((caps[0], 0, -1), (caps[1], n - 1, 1)):
            if on:
                t = unit(path[0], path[1]) if i == 0 else unit(path[-2], path[-1])
                loop = [(*lines[j][i], prof[j][1]) for j in range(len(prof))]
                flat_poly(kind, loop, c0, (t[0] * s, t[1] * s, 0))


def flat_poly(kind, loop, colour, want, alpha=0.12, holes=()):
    """Any flat outline in space, with holes."""
    lps = [[Vector(q) for q in lp] for lp in [loop, *holes]]
    pts = [q for lp in lps for q in lp]
    for t in tessellate_polygon(lps):
        G.poly(kind, [tuple(pts[i]) for i in t], colour, alpha, want=want)


def deck(outline, z, colour=DE.ROOF_C, kind="Stucco", alpha=0.3, down=False):
    flat_poly(kind, [(x, y, z) for x, y in outline], L(colour) if isinstance(colour, tuple) else colour, (0, 0, -1 if down else 1), alpha)


def solid(outline, z0, z1, colour=DE.WHITE, kind="Stucco", alpha=0.12, top=True, under=False, lip=0.0):
    """An upright block over a plan outline (counter-clockwise), its arrises rounded."""
    n = len(outline)
    for i in range(n):
        p, q, r = outline[i], outline[(i + 1) % n], outline[(i + 2) % n]
        o = outline[i - 1]
        c1, c2 = convex(o, p, q), convex(p, q, r)
        wall(p, q, z0, z1, cut=(CH if c1 else 0, CH if c2 else 0), colour=(lambda c: lambda u, v: c)(L(colour)) if colour != DE.WHITE else None, kind=kind)
        if c2:
            arris(q, unit(p, q), unit(q, r), z0, z1, colour=colour, kind=kind)
    if top:
        if lip:
            inner = offset(outline, -0.28)
            for i in range(n):
                k = (i + 1) % n
                G.poly(kind, [(*outline[i], z1), (*outline[k], z1), (*inner[k], z1), (*inner[i], z1)], L(DE.TRIM) * 0.96, alpha, want=(0, 0, 1))
                u = unit(outline[i], outline[k])
                G.poly(kind, [(*inner[i], z1), (*inner[k], z1), (*inner[k], z1 - lip), (*inner[i], z1 - lip)], L(DE.WHITE) * 0.9, alpha, want=(-u[1], u[0], 0))
            deck(inner, z1 - lip)
        else:
            deck(outline, z1, colour, kind, alpha)
    if under:
        deck(outline, z0, colour, kind, alpha, down=True)


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def box(kind, lo, hi, colour, alpha=0.12, faces="xXyYzZ"):
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    q = {"x": ([(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)], (-1, 0, 0)), "X": ([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], (1, 0, 0)),
         "y": ([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], (0, -1, 0)), "Y": ([(x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)], (0, 1, 0)),
         "z": ([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], (0, 0, -1)), "Z": ([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], (0, 0, 1))}
    for f in faces:
        G.poly(kind, q[f][0], colour, alpha, want=q[f][1])


# --- Windows ------------------------------------------------------------------------------------------
def is_lit(r):
    return (r * 7.31 + 0.17) % 1.0 >= 0.45


def room(lit=None, style=None):
    """What hangs behind the pane, for the game's Glass."""
    lit = RNG.random() < 0.34 if lit is None else lit
    style = style or RNG.choices(("dark", "curtain", "blind"), (36, 46, 18))[0]
    lo, hi = {"dark": (0.79, 0.995), "blind": (0.05, 0.41), "curtain": (0.43, 0.77)}[style]
    for _ in range(300):
        r = RNG.uniform(lo, hi)
        if is_lit(r) == lit:
            return r
    return lo


PANE = (132, 166, 172)


def pane_uv(u0, u1, v0, x0, x1, q0, q1, tall=False):
    """The game's Pane reads where it is in its window from the uv (kit.py)."""
    c, k = (u0 + u1) / 2, 8 * (round((u1 - u0) * 5) + (32 if tall else 0))
    return [(x0 - c, q0 - v0 + k), (x1 - c, q0 - v0 + k), (x1 - c, q1 - v0 + k), (x0 - c, q1 - v0 + k)]


def glazing(F, u0, u1, v0, v1, d, r, lights=2, bars=3, frame=DE.FRAME, post=0.055, left=True, right=True):
    """The hotel's grey aluminium windows: `lights` side by side, each of a fixed pane with
    glazing bars over a sash, the meeting rail stouter and lower down."""
    al = 0.42
    c = tone(frame, 0.05, 0.01)
    t = 0.05
    F.bar("Enamel", u0, u1, v0, v0 + 0.055, d - 0.05, d + 0.045, c, al, "FT")
    F.bar("Enamel", u0, u1, v1 - t, v1, d - 0.05, d + 0.045, c, al, "FB")
    if left:
        F.bar("Enamel", u0, u0 + post, v0, v1, d - 0.05, d + 0.045, c, al, "FR")
    if right:
        F.bar("Enamel", u1 - post, u1, v0, v1, d - 0.05, d + 0.045, c, al, "FL")
    a, b = u0 + (post if left else 0), u1 - (post if right else 0)
    w = (b - a) / lights
    for i in range(lights):
        x0, x1 = a + w * i, a + w * (i + 1)
        if i:
            F.bar("Enamel", x0 - 0.05, x0 + 0.05, v0, v1, d - 0.05, d + 0.055, c, al, "FLR")
        x0 += 0.05 if i else 0
        x1 -= 0.05 if i < lights - 1 else 0
        h = v1 - v0
        for k in range(1, bars + 1):
            z = v0 + h * k / (bars + 1)
            low = k == max(1, bars // 2)
            s = 0.026 if low else 0.011
            F.bar("Enamel", x0, x1, z - s, z + s, d - 0.02, d + (0.035 if low else 0.018), c, al, "FTB")
        zs = v0 + h * max(1, bars // 2) / (bars + 1)
        for q0, q1, dd in ((v0 + 0.055, zs, d - 0.03), (zs, v1 - t, d)):
            tip = RNG.uniform(-0.010, 0.010), RNG.uniform(-0.010, 0.010)
            F.poly("Pane", [(x0, q0, dd), (x1, q0, dd), (x1, q1, dd), (x0, q1, dd)], PANE, r, normals=[(tip[0], tip[1], 1)] * 4, uv=pane_uv(u0, u1, v0, x0, x1, q0, q1))


def corner_post(p, Ua, Ub, z0, z1, back=0.09, size=0.085):
    """The stout grey post where a window turns the corner at plan point p."""
    p, Ua, Ub = (np.array(q, float) for q in (p, Ua, Ub))
    na, nb = np.array([Ua[1], -Ua[0]]), np.array([Ub[1], -Ub[0]])
    m = p - (na + nb) * (back - 0.045) / (1 + na @ nb)
    a, b = m - Ua * size, m + Ub * size
    c = L(DE.FRAME) * 1.05
    G.poly("Enamel", [(*a, z0), (*m, z0), (*m, z1), (*a, z1)], c, 0.42, want=(*na, 0))
    G.poly("Enamel", [(*m, z0), (*b, z0), (*b, z1), (*m, z1)], c, 0.42, want=(*nb, 0))


def rows(n, first=0):
    return [(DE.HEAD0 + DE.STOREY * k - DE.GLASS_H, DE.HEAD0 + DE.STOREY * k) for k in range(first, n)]


# --- The tower -------------------------------------------------------------------------------------------
def tower():
    c, zb = DE.C, DE.LEDGE[1] - 0.05
    f, v1, ap, v2, pl, v3 = DE.FLAT, DE.VALLEY1, DE.APEX, DE.VALLEY2, DE.PLAIN, DE.VALLEY3
    half = [v3, pl, v2, ap, v1, f]
    path = [(0.0, 0.0)] + [(c - x, y) for x, y in half] + [(c + x, y) for x, y in half[::-1]] + [(DE.W, 0.0)]
    tn, ts = DE.TOP_BOX
    pn, ps = DE.TOP_PLAIN
    ta = DE.TOP_ANGLED
    # one top a wall: box, return, plain, return, angled, return, centre, and back again
    tops = [tn, pn, pn, ta, ta, ta, DE.CROWN[0], ta, ta, ta, ps, ps, ts]
    lens = [np.linalg.norm(np.array(path[i + 1]) - np.array(path[i])) for i in range(13)]
    holes = {i: [] for i in range(13)}
    set_ = 0.09
    todo = []
    for side in (0, 1):
        n = DE.ROWS_N if side == 0 else DE.ROWS_S

        def put(i, u0, u1, z0, z1, to_corner, lights, r):
            """to_corner: the window reaches the wall's end nearer the arris (its outer end)."""
            j = i if side == 1 else 12 - i
            if side == 0:
                u0, u1 = lens[j] - u1, lens[j] - u0
            left, right = (to_corner == "lo"), (to_corner == "hi")
            if side == 0:
                left, right = right, left
            holes[j].append((u0, u1, z0, z1, left, right))
            todo.append((j, u0, u1, z0, z1, left, right, lights, r))
        # (the walls of the south half: 7 the centre's return, 8 angled, 9 its return, 10 plain, 11 its return, 12 box)
        for z0, z1 in rows(DE.ROWS_N):
            r = room()
            put(8, lens[8] - 2.42, lens[8], z0, z1, "hi", 2, r)
            put(9, 0.0, 0.98, z0, z1, "lo", 1, r)
            r = room()
            put(7, 0.0, 0.92, z0, z1, "lo", 1, r)
        for z0, z1 in rows(n):
            r = room()
            put(10, lens[10] - 2.06, lens[10], z0, z1, "hi", 2, r)
            put(11, 0.0, 0.86, z0, z1, "lo", 1, r)
    for z0, z1 in rows(DE.ROWS_N):                                   # the narrow windows beside the fin
        r = room()
        w = lens[6]
        for a, b, lo in ((0.0, 1.02, True), (w - 1.02, w, False)):
            holes[6].append((a, b, z0, z1, lo, not lo))
            todo.append((6, a, b, z0, z1, lo, not lo, 1, r))
    F = run(path, tops, zb, holes, ends=(True, True))
    for j, u0, u1, z0, z1, left, right, lights, r in todo:
        inset = 0.012
        glazing(F[j], u0 + (0 if left else 0), u1, z0, z1, -set_, r, lights, left=not left, right=not right)
    for i in range(1, 13):
        if not convex(path[i - 1], path[i], path[i + 1]):
            continue
        for h in holes[i]:
            if h[4]:
                corner_post(path[i], unit(path[i - 1], path[i]), unit(path[i], path[i + 1]), h[2], h[3])
    # the upright rib beside each plain window
    for s in (-1, 1):
        x = c + s * 7.47
        top = rows(DE.ROWS_N if s < 0 else DE.ROWS_S)[-1][1] - 0.02
        solid(rect(x - 0.085, v2[1] - 0.13, x + 0.085, v2[1] + 0.02), zb, top)
    boxes(F[0], F[12])
    # the plain pleats stand out past the podium's face: close them underneath
    y0 = DE.BASE_Y
    for s in (-1, 1):
        u = pl[0] + (v3[0] - pl[0]) * (y0 - pl[1]) / (v3[1] - pl[1])
        under = [(c + s * v2[0], y0 + 0.02), (c + s * v2[0], v2[1]), (c + s * pl[0], pl[1]), (c + s * u, y0 + 0.02)]
        deck(under if s > 0 else under[::-1], zb, DE.TRIM, down=True)
    # behind the fronts: each pleat a mass of its own, as deep as the crown
    back = 5.4
    for pts, z, low in (([(0, 0.0), (c - v3[0], 0.0), (c - v3[0], back), (0, back)], tn, 42),
                        ([(c - v3[0], 0.0), (c - pl[0], pl[1]), (c - v2[0], v2[1]), (c - v2[0], back), (c - v3[0], back)], pn, 40),
                        ([(c - v2[0], v2[1]), (c - ap[0], ap[1]), (c - v1[0], v1[1]), (c, v1[1]), (c, back), (c - v2[0], back)], ta, 40),
                        ([(c, v1[1]), (c + v1[0], v1[1]), (c + ap[0], ap[1]), (c + v2[0], v2[1]), (c + v2[0], back), (c, back)], ta, 40),
                        ([(c + v2[0], v2[1]), (c + pl[0], pl[1]), (c + v3[0], 0.0), (c + v3[0], back), (c + v2[0], back)], ps, 40),
                        ([(c + v3[0], 0.0), (DE.W, 0.0), (DE.W, back), (c + v3[0], back)], ts, 40)):
        inner = offset(pts, -0.27)
        n = len(pts)
        for i in range(n):
            k = (i + 1) % n
            u = unit(pts[i], pts[k])
            G.poly("Stucco", [(*pts[i], z), (*pts[k], z), (*inner[k], z), (*inner[i], z)], L(DE.TRIM) * 0.96, 0.12, want=(0, 0, 1))
            G.poly("Stucco", [(*inner[i], z), (*inner[k], z), (*inner[k], z - 0.75), (*inner[i], z - 0.75)], L(DE.WHITE) * 0.9, 0.2, want=(-u[1], u[0], 0))
            street = max(pts[i][1], pts[k][1]) <= 0.01                       # (the fronts are built already)
            if not street:
                wall(pts[i], pts[k], low, z)
        deck(inner, z - 0.75)
    fin()
    crown()


def boxes(FN, FS):
    """The end bays' windows: a stucco tray standing off the wall and round the corner, with
    the glass set back in it; the north end's top storey is glazed from side to side."""
    t, out, side = 0.12, 0.30, 1.35
    cw = L(DE.TRIM)
    for s, F in ((-1, FN), (1, FS)):
        n = DE.ROWS_S
        a = F.length - 2.92 if s > 0 else 0.0
        for z0, z1 in rows(n):
            lo, hi = z0 - 0.02, z1 + 0.02
            r = room()
            xe = DE.W if s > 0 else 0.0
            xi = xe - s * 2.92
            # the tray's plan: along the front and round the side
            ring = [(xi, 0.0), (xi, -out), (xe + s * out, -out), (xe + s * out, side), (xe, side)]
            if s < 0:
                ring = ring[::-1]
            for za, zb, w in ((lo - t, lo, 1), (hi, hi + t, 0)):
                outl = [(xi, 0.0), (xi, -out), (xe + s * out, -out), (xe + s * out, side), (xe, side), (xe, 0.0)]
                if s < 0:
                    outl = outl[::-1]
                flat_poly("Stucco", [(x, y, zb) for x, y in outl], dirty(cw, 0.10 if w else 0.05, DE.GRIME), (0, 0, 1))
                flat_poly("Stucco", [(x, y, za) for x, y in outl], cw * 0.97, (0, 0, -1))
                pr = [(0.0, za), (0.0, zb)]
                band(ring, pr, caps=(False, False), wear=0.10)
            # its end cheeks
            box("Stucco", (min(xi, xi + s * t), -out, lo), (max(xi, xi + s * t), 0.0, hi), cw, 0.12, "xXy")
            box("Stucco", (min(xe, xe + s * out), side - t, lo), (max(xe, xe + s * out), side, hi), cw, 0.12, "xXyY")
            # the glass, a hand's depth inside
            g = out - 0.11
            if s > 0:
                P = Face((xi + t, -g, 0), (1, 0))
                Q = Face((xe + g, -g, 0), (0, 1))
                ln, lq = xe + g - xi - t, side - t + g
                glazing(P, 0, ln, lo, hi, 0.0, r, 2, right=False)
                glazing(Q, 0, lq, lo, hi, 0.0, r, 1, left=False)
                corner_post((xe + g, -g), (1, 0), (0, 1), lo, hi, back=0.0)
            else:
                Q = Face((xe - g, side - t, 0), (0, -1))
                P = Face((xe - g, -g, 0), (1, 0))
                ln, lq = xi - t - xe + g, side - t + g
                glazing(Q, 0, lq, lo, hi, 0.0, r, 1, right=False)
                glazing(P, 0, ln, lo, hi, 0.0, r, 2, left=False)
                corner_post((xe - g, -g), (0, -1), (1, 0), lo, hi, back=0.0)


def penthouse():
    """The north end's top storey: dark glass from the first pleat round to 17th Street."""
    z0, z1 = DE.HEAD0 + DE.STOREY * 10 - 1.75, DE.HEAD0 + DE.STOREY * 10 + 0.15
    F = Face((0.0, 0.0, 0), (1, 0))
    N = Face((0.0, 6.4, 0), (0, -1))
    r = room(True, "dark")
    F.bar("Stucco", -0.10, 3.55, z0 - 0.14, z0, 0, 0.10, L(DE.TRIM), 0.12, "FTBR")
    N.bar("Stucco", 0.0, 6.5, z0 - 0.14, z0, 0, 0.10, L(DE.TRIM), 0.12, "FTBL")
    glazing(F, 0.0, 3.4, z0, z1, 0.05, r, 2, bars=1, left=False)
    glazing(N, 0.2, 6.4, z0, z1, 0.05, r, 4, bars=1, right=False)
    corner_post((0.0, 0.0), (0, -1), (1, 0), z0, z1, back=-0.05)


# --- The fin, the crown, its wings -------------------------------------------------------------------------
def wing(at, way, foot, tip, r_in, r_out0, r_out1, crown_z, thick=0.30, board=0.44, gores=6, arc=None):
    """A ribbed wing standing on edge: its plane holds `way` (plan) and the upright. Its outer
    edge a stout board, its top an arc down to the crown, its two faces a fan of blades that
    lap one over the next."""
    at, way = np.array(at, float), np.array(way, float)
    side = np.array([way[1], -way[0]])
    c = L(DE.TRIM)

    def p(r, z, s):
        q = at + way * r + side * s
        return (q[0], q[1], z)
    # the arc, from the tip's inner end down to the crown
    n = gores * 4
    r_tip = r_out1 - board * 0.75
    arcp = []
    for i in range(n + 1):
        t = i / n
        a = t * PI / 2
        arcp.append((r_tip - (r_tip - r_in) * math.sin(a) ** 1.0 * 1.0, crown_z + (tip - crown_z) * math.cos(a) ** 0.72))
    # its blades spread from a point low on the inner side
    base0, base1 = (r_in + (r_out0 - r_in) * 0.15, foot), (r_out0 - board * 0.55, foot)
    for s in (-1, 1):
        for g in range(gores):
            q0, q1 = arcp[g * 4:(g + 1) * 4 + 1], None
            t0, t1 = g / gores, (g + 1) / gores
            b0 = tuple(base1[k] * (1 - t0) + base0[k] * t0 for k in (0, 1))
            b1 = tuple(base1[k] * (1 - t1) + base0[k] * t1 for k in (0, 1))
            hi, lo = thick / 2, thick / 2 - 0.075                                     # proud at its outer edge
            m = 4
            nrm = None
            for k in range(m):
                a0, a1 = q0[k], q0[k + 1]
                e0 = tuple(b0[j] + (b1[j] - b0[j]) * k / m for j in (0, 1))
                e1 = tuple(b0[j] + (b1[j] - b0[j]) * (k + 1) / m for j in (0, 1))
                d0, d1 = hi + (lo - hi) * k / m, hi + (lo - hi) * (k + 1) / m
                steps = 6
                for w in range(steps):
                    u0, u1 = w / steps, (w + 1) / steps
                    mixp = lambda e, a, u, d: p(e[0] + (a[0] - e[0]) * u, e[1] + (a[1] - e[1]) * u, s * d)  # noqa: E731
                    z = foot + (a0[1] - foot) * u0
                    G.poly("Stucco", [mixp(e0, a0, u0, d0), mixp(e1, a1, u0, d1), mixp(e1, a1, u1, d1), mixp(e0, a0, u1, d0)],
                           dirty(c, 0.10 * (k / m) + 0.05 * vn(z * 1.1 + g * 5), DE.GRIME), 0.12, want=(side[0] * s, side[1] * s, 0))
            # the step to the next blade
            if g < gores - 1:
                a = q0[-1]
                G.poly("Stucco", [p(b1[0], b1[1], s * lo), p(a[0], a[1], s * lo), p(a[0], a[1], s * hi), p(b1[0], b1[1], s * hi)], c * 0.86, 0.12,
                       want=(way[0], way[1], 0.2))
    for i, ((r0, z0), (r1, z1)) in enumerate(zip(arcp[:-1], arcp[1:])):                    # the arc's own edge
        d0, d1 = thick / 2 - 0.075 * (i % 4) / 4, thick / 2 - 0.075 * (i % 4 + 1) / 4
        G.poly("Stucco", [p(r0, z0, -d0), p(r0, z0, d0), p(r1, z1, d1), p(r1, z1, -d1)], c, 0.12, want=(-way[0] * 0.5, -way[1] * 0.5, 1))
    # the board
    o0, o1 = r_out0, r_out1
    i0, i1 = r_out0 - board * 0.8, r_out1 - board * 0.8
    b, e = board / 2, 0.035
    ring = lambda ro, ri: [(ri, -b), (ro - e, -b), (ro, -b + e), (ro, b - e), (ro - e, b), (ri, b)]  # noqa: E731
    A, B = ring(o0, i0), ring(o1, i1)
    m = 8
    for j in range(5):
        for k in range(m):
            t0, t1 = k / m, (k + 1) / m
            at_ = lambda i, t: p(A[i][0] + (B[i][0] - A[i][0]) * t, foot + (tip - foot) * t, A[i][1])  # noqa: E731
            mid = np.array([(A[j][0] + A[j + 1][0]) / 2 - (o0 + i0) / 2, (A[j][1] + A[j + 1][1]) / 2])
            want = way * mid[0] + side * mid[1]
            G.poly("Stucco", [at_(j, t0), at_(j + 1, t0), at_(j + 1, t1), at_(j, t1)], c, 0.12, want=(want[0], want[1], 0))
    flat_poly("Stucco", [p(r, tip, s) for r, s in B], c, (0, 0, 1))
    flat_poly("Stucco", [p(r, foot, s) for r, s in A], c * 0.9, (0, 0, -1))
    G.poly("Stucco", [p(i0, foot, -b), p(i0, foot, b), p(i1, tip, b), p(i1, tip, -b)], c, 0.12, want=(-way[0], -way[1], 0))


def fin():
    """The rib down the middle of the front, which opens into the west wing."""
    hw, y = DE.FIN
    foot = 43.2
    zb = DE.LEDGE[1] - 0.05
    solid(rect(DE.C - hw, y, DE.C + hw, DE.FLAT[1] + 0.02), zb, foot + 0.02, DE.TRIM, top=False)
    d = DE.FLAT[1] - y
    wing((DE.C, DE.FLAT[1]), (0, -1), foot, DE.FIN_TIP, -1.15, d, d, DE.CROWN[3] + 0.02, thick=0.28, board=2 * hw)


def crown_plan():
    c, (sx, sy) = DE.C, DE.CROWN_S
    fx, fy = DE.FLAT
    by = DE.CROWN_BACK
    return [(c - fx, fy), (c + fx, fy), (c + sx, sy), (c + fx, by), (c - fx, by), (c - sx, sy)]


def crown():
    P = crown_plan()
    z0, z1, z2, z3 = DE.CROWN
    # its walls above the pleats (the front's is part of the pleats)
    for i in range(1, 6):
        a, b = np.array(P[i], float), np.array(P[(i + 1) % 6], float)
        if i in (1, 5):                                              # the pleats' returns are these walls lower down
            v = np.array([DE.C + (1 if i == 1 else -1) * DE.VALLEY1[0], DE.VALLEY1[1]])
            q0, q1 = (a, v) if i == 1 else (v, b)
            wall(q0, q1, DE.TOP_ANGLED, z0, cut=(CH, 0) if i == 1 else (0, CH), seed=9.0 * i)
            q0, q1 = (v, b) if i == 1 else (a, v)
            wall(q0, q1, 42.6, z0, cut=(0, CH) if i == 1 else (CH, 0), seed=9.0 * i)
        else:
            wall(a, b, 42.6, z0, cut=(CH, CH), seed=9.0 * i)
    for i in range(6):
        k = (i + 1) % 6
        arris(P[k], unit(P[i], P[k]), unit(P[k], P[(k + 1) % 6]), DE.TOP_ANGLED if k in (0, 1) else 42.6, z0)
    band(P, [(0.0, z0), (0.05, z0), (0.36, z0 + 0.10), (0.40, z0 + 0.12), (0.40, z1 + 0.02), (0.37, z1 + 0.05), (0.06, z1 + 0.09), (0.06, z2),
             (0.24, z2 + 0.02), (0.30, z2 + 0.08), (0.30, z3 - 0.03), (0.27, z3), (-0.25, z3)], closed=True, wear=0.12)
    inner = offset(P, -0.25)
    for i in range(6):
        k = (i + 1) % 6
        u = unit(P[i], P[k])
        G.poly("Stucco", [(*inner[i], z3), (*inner[k], z3), (*inner[k], z3 - 0.5), (*inner[i], z3 - 0.5)], L(DE.WHITE) * 0.9, 0.2, want=(-u[1], u[0], 0))
    deck(inner, z3 - 0.5)
    # the round studs on the band
    for i, ts in ((0, (0.24, 0.76)), (1, (0.2, 0.5, 0.8)), (2, (0.2, 0.5, 0.8)), (3, (0.24, 0.76)), (4, (0.2, 0.5, 0.8)), (5, (0.2, 0.5, 0.8))):
        a, b = np.array(P[i]), np.array(P[(i + 1) % 6])
        F = Face((*a, 0), tuple(unit(a, b)))
        ln = np.linalg.norm(b - a)
        for t in ts:
            stud(F, ln * t, (z1 + z2) / 2 + 0.03, 0.155, 0.06, 0.17, 16)
    # the wings at its other three corners
    sx, sy = DE.CROWN_S
    for at, way in (((DE.C + sx, sy), (1, 0)), ((DE.C - sx, sy), (-1, 0)), ((DE.C, DE.CROWN_BACK), (0, 1))):
        wing(at, way, 43.0, DE.WING_TIP, -1.05, 0.44, DE.WING_OUT, z3 + 0.02)
    signs(P)


def stud(F, u, v, r, d0, d1, sides, inner=0.62, turn=None):
    """A turned boss on a wall: a stepped, bevelled disc, or with 8 sides the front's octagon."""
    turn = PI / sides if turn is None else turn
    c = L(DE.TRIM)
    ring = lambda q, d: [(u + q * math.cos(turn + 2 * PI * i / sides), v + q * math.sin(turn + 2 * PI * i / sides), d) for i in range(sides)]  # noqa: E731
    h = d1 - d0
    prof = [(r, d0), (r, d0 + h * 0.55), (r * 0.86, d0 + h * 0.7), (r * inner, d0 + h * 0.7), (r * inner, d1 - h * 0.08), (r * (inner - 0.08), d1)]
    for (r0, e0), (r1, e1) in zip(prof[:-1], prof[1:]):
        A, B = ring(r0, e0), ring(r1, e1)
        for i in range(sides):
            k = (i + 1) % sides
            t = turn + 2 * PI * (i + 0.5) / sides
            want = (math.cos(t) * (e1 - e0 + 1e-4), math.sin(t) * (e1 - e0 + 1e-4), (r0 - r1) + 1e-5)
            F.poly("Stucco", [A[i], A[k], B[k], B[i]], c * (0.97 if e1 - e0 > r0 - r1 else 1), 0.12, want=want)
    F.poly("Stucco", ring(prof[-1][0], d1), c, 0.12, want=(0, 0, 1))


def stroke(F, pts, w, d0, d1, colour, closed=False):
    """A flat bar bent along pts [(u, v)]: a letter's stroke, standing d0..d1 off the wall."""
    n = len(pts)
    L_, R_ = [], []
    for i in range(n):
        p = np.array(pts[i], float)
        a = unit(pts[i - 1], p) if closed or i else None
        b = unit(p, pts[(i + 1) % n]) if closed or i < n - 1 else None
        a = b if a is None else a
        b = a if b is None else b
        m = np.array([-(a[1] + b[1]), a[0] + b[0]]) / max(1 + a @ b, 0.35)
        L_.append(p + m * w / 2)
        R_.append(p - m * w / 2)
    for i in range(n if closed else n - 1):
        k = (i + 1) % n
        F.poly("Enamel", [(*R_[i], d1), (*R_[k], d1), (*L_[k], d1), (*L_[i], d1)], colour, 0.35, want=(0, 0, 1))
        for A, s in ((L_, 1), (R_, -1)):
            m = (L_[i] - R_[i]) * s
            F.poly("Enamel", [(*A[i], d0), (*A[k], d0), (*A[k], d1), (*A[i], d1)], colour, 0.35, want=(m[0], m[1], 0))
    if not closed:
        for i, s in ((0, -1), (n - 1, 1)):
            t = unit(pts[0], pts[1]) if i == 0 else unit(pts[-2], pts[-1])
            F.poly("Enamel", [(*L_[i], d0), (*R_[i], d0), (*R_[i], d1), (*L_[i], d1)], colour, 0.35, want=(t[0] * s, t[1] * s, 0))


def signs(P):
    """DELANO on the crown's two street faces: tall thin steel letters, the D the tallest."""
    H, h, b = DE.SIGN_D, DE.SIGN_REST, DE.SIGN_BASE
    c = L(DE.STEEL)
    for i, near in ((1, 0.42), (5, None)):
        a, q = np.array(P[i]), np.array(P[(i + 1) % 6])
        F = Face((*a, 0), tuple(unit(a, q)))
        ln = np.linalg.norm(q - a)
        total = 3.12 * 1.13
        u = near if near is not None else ln - total - 0.42
        k = dict(w=0.062, d0=0.09, d1=0.17, colour=c)

        def go(pts, closed=False):
            stroke(F, [(u + x * 1.13, b + y) for x, y in pts], closed=closed, **k)
            for x, y in (pts[0], pts[len(pts) // 2]):                                     # its pins to the wall
                F.bar("Enamel", u + x * 1.13 - 0.012, u + x * 1.13 + 0.012, b + y - 0.012, b + y + 0.012, 0, 0.09, c, 0.4, "LRTB")
        w = 0.56
        go([(0, 0), (0, H)])
        go([(0, H), (0.12, H)] + [(0.12 + (w - 0.12) * math.sin(t), H / 2 + H / 2 * math.cos(t)) for t in np.linspace(0.12, PI - 0.12, 15)] + [(0.12, 0), (0, 0)])
        u += 1.13 * (w + 0.10)
        go([(0.36, h), (0, h), (0, 0), (0.36, 0)])
        go([(0.03, h * 0.40), (0.31, h * 0.40)])
        u += 1.13 * (0.36 + 0.11)
        go([(0, h), (0, 0), (0.34, 0)])
        u += 1.13 * (0.34 + 0.07)
        go([(0, 0), (0.24, h), (0.48, 0)])
        go([(0.09, h * 0.33), (0.39, h * 0.33)])
        u += 1.13 * (0.48 + 0.10)
        go([(0, 0), (0, h), (0.42, 0), (0.42, h)])
        u += 1.13 * (0.42 + 0.11)
        r = 0.20
        go([(r + r * math.cos(t), (h - 0.26 if math.sin(t) >= 0 else 0.26) + 0.26 * math.sin(t)) for t in np.linspace(0, 2 * PI, 25)[:-1]], True)


# --- The tower's sides and back ---------------------------------------------------------------------------------
def punched(p0, p1, z0, z1, cols, levels, foot=False, lights=1, bars=3, cut=(0, 0), sill=True):
    """A plain wall with windows: cols [(middle, width)], levels [(sill, head)]."""
    holes = [(m - w / 2, m + w / 2, a, b, False, False) for m, w in cols for a, b in levels]
    F = wall(p0, p1, z0, z1, holes, cut, foot)
    for m, w in cols:
        for a, b in levels:
            glazing(F, m - w / 2, m + w / 2, a, b, -0.09, room(), max(lights, 2 if w > 1.25 else 1), bars)
            if sill:
                F.bar("Stucco", m - w / 2 - 0.06, m + w / 2 + 0.06, a - 0.07, a, 0, 0.05, L(DE.TRIM) * 0.97, 0.12, "FLRTB")
    return F


def sides():
    zb = DE.LEDGE[1] - 0.05
    tn, ts = DE.TOP_BOX
    lv = rows(DE.ROWS_S)
    ln = rows(DE.ROWS_N)
    sd, nd, nx = DE.SOUTH_D, DE.NORTH_D, DE.NORTH_X
    # the south side, its face to the National
    punched((DE.W, 0), (DE.W, sd), zb, ts, [(3.7, 0.95), (6.1, 0.62), (9.4, 1.6), (12.6, 0.62), (15.6, 1.6)], lv, cut=(CH, CH))
    arris((DE.W, sd), (0, 1), (-1, 0), zb, ts)
    # the back of the south arm, and the north arm's south and east faces
    punched((DE.W, sd), (nx, sd), zb, ts, [(1.9, 1.9), (5.0, 1.9), (8.1, 1.9), (11.2, 1.9)], lv, cut=(CH, 0))
    punched((nx, sd), (nx, nd), zb, tn, [(3.0, 1.6), (6.6, 0.62), (9.4, 1.6), (13.4, 1.6)], ln, cut=(0, CH))
    arris((nx, nd), (0, 1), (-1, 0), zb, tn)
    r = DE.TOOTH[2]
    punched((nx, nd), (r, nd), zb, tn, [(2.0, 1.9), (5.2, 1.9), (8.6, 1.9), (11.6, 1.9)], ln, cut=(CH, CH))
    arris((r, nd), (-1, 0), (0, -1), zb, tn)
    # 17th Street: the plain end, the saw teeth, the plain wall toward Collins
    long_, short, deep = DE.TOOTH
    zl = 8.45
    path = [(r, nd), (r, DE.TEETH[-1] + short)]
    for a in DE.TEETH[::-1]:
        path += [(0.0, a), (r, a - long_)]
    path[-1] = (r, DE.TEETH[0] - long_)
    path += [(r, DE.RECESS), (0.0, DE.RECESS), (0.0, 0.0)]
    holes, todo = {}, []
    lens = [float(np.linalg.norm(np.array(path[i + 1]) - np.array(path[i]))) for i in range(len(path) - 1)]
    holes[0] = [(m - w / 2, m + w / 2, a, b, False, False) for m, w in ((2.4, 0.62), (5.4, 1.6), (9.0, 0.62)) for a, b in ln]
    todo += [(0, *h, 2 if h[1] - h[0] > 1.2 else 1, room()) for h in holes[0]]
    for t in range(4):
        i = 1 + 2 * t                                              # the short side, then the long
        for a, b in ln:
            q = room()
            for j, h in ((i, (lens[i] - 0.95, lens[i], a, b, False, True)), (i + 1, (0.0, 2.05, a, b, True, False))):
                holes.setdefault(j, []).append(h)
                todo.append((j, *h, 1 if j == i else 2, q))
    last = len(lens) - 1
    holes[last] = [(DE.RECESS - m - 0.29, DE.RECESS - m + 0.29, a, b, False, False) for m in (5.35, 7.1) for a, b in ln if True]
    todo += [(last, *h, 1, room()) for h in holes[last]]
    F = run(path, [tn] * len(lens), zl, holes, ends=(True, True))
    for j, u0, u1, a, b, l, rr, lights, q in todo:
        glazing(F[j], u0, u1, a, b, -0.09, q, lights, left=not l, right=not rr)
        if l:
            corner_post(path[j], unit(path[j - 1], path[j]), unit(path[j], path[j + 1]), a, b)
    arris((0.0, 0.0), (0, -1), (1, 0), zb, DE.HEAD0 + DE.STOREY * 10 - 1.9)
    arris((DE.W, 0.0), (1, 0), (0, 1), zb, ts)
    penthouse()
    # the roofs behind the front's masses, and what stands on them
    b = 5.4
    south = [(DE.C, b), (DE.W, b), (DE.W, sd), (DE.C, sd)]
    north = path[:-1] + [(0.0, b), (DE.C, b), (DE.C, sd), (nx, sd), (nx, nd)]
    parapet(south, ts, {1, 2})
    parapet(north[::-1] if not ccw(north) else north, tn, None)
    wall((DE.C, b), (DE.C, sd), ts - 0.8, tn)
    solid(rect(4.0, 13.0, 11.5, 20.0), tn - 0.8, tn + 3.2, lip=0.25)                       # the lifts' house
    solid(rect(16.5, 9.0, 22.0, 15.0), ts - 0.8, ts + 2.4, lip=0.25)
    for x, y, s in ((6.0, 24.0, 1.5), (9.5, 24.0, 1.5), (6.0, 28.5, 1.5), (9.8, 28.5, 1.2), (24.4, 8.2, 1.2), (24.4, 11.0, 1.2), (24.4, 14.0, 1.2)):
        z = (tn if x < DE.C else ts) - 0.8
        box("Enamel", (x - s / 2, y - s / 2, z + 0.15), (x + s / 2, y + s / 2, z + 0.15 + s * 0.8), (178, 180, 180), 0.6, "xXyYZ")
        lathe("Enamel", (x, y), [(s * 0.40, z + 0.15 + s * 0.8), (s * 0.40, z + 0.24 + s * 0.8), (s * 0.34, z + 0.24 + s * 0.8), (0.0, z + 0.2 + s * 0.8)], (60, 62, 64), 0.6, 16)


def ccw(P):
    return sum(P[i][0] * P[(i + 1) % len(P)][1] - P[(i + 1) % len(P)][0] * P[i][1] for i in range(len(P))) > 0


def parapet(outline, z, _sides=None, drop=0.8, w=0.26):
    """The parapet's top, its inner face and the roof behind."""
    inner = offset(outline, -w)
    n = len(outline)
    for i in range(n):
        k = (i + 1) % n
        u = unit(outline[i], outline[k])
        G.poly("Stucco", [(*outline[i], z), (*outline[k], z), (*inner[k], z), (*inner[i], z)], L(DE.TRIM) * 0.95, 0.12, want=(0, 0, 1))
        G.poly("Stucco", [(*inner[i], z), (*inner[k], z), (*inner[k], z - drop), (*inner[i], z - drop)], L(DE.WHITE) * 0.88, 0.2, want=(-u[1], u[0], 0))
    deck(inner, z - drop)


# --- The podium ------------------------------------------------------------------------------------------------
def framed(F, m, lit=0.5):
    """The podium front's pair of windows, one over the other, in a raised surround with a
    carved panel between them."""
    w = 0.46
    (a0, a1), (b0, b1) = DE.GROUND_Z
    c = L(DE.TRIM)
    top, foot = b1 + 0.12, DE.TERRACE + 0.02
    for s in (-1, 1):                                             # the surround's two flat pilasters
        u = m + s * (w + 0.13)
        F.bar("Stucco", u - 0.13, u + 0.13, foot, top, 0, 0.09, c, 0.12, "FLR")
        F.bar("Stucco", u - 0.09 + s * 0.02, u + 0.05 + s * 0.02, foot, top - 0.1, 0.09, 0.115, c, 0.12, "FLRT")
    F.bar("Stucco", m - w - 0.26, m + w + 0.26, top, top + 0.10, 0, 0.12, c, 0.12, "FLRTB")
    for z0, z1 in ((a0, a1), (b0, b1)):
        glazing(F, m - w, m + w, z0, z1, -0.09, room(RNG.random() < lit), 1, 3)
        F.bar("Stucco", m - w, m + w, z0 - 0.07, z0, 0, 0.07, c, 0.12, "FTB")
    p0, p1 = a1 + 0.16, b0 - 0.16                                  # the panel: a frame, a field, a raised tablet
    F.bar("Stucco", m - 0.38, m + 0.38, p0, p1, 0, 0.04, c, 0.12, "FLRTB")
    for q, d0, d1, e in ((0.30, 0.04, 0.02, 0.0), (0.24, 0.04, 0.085, 0.05)):
        h = (p1 - p0) / 2 - (0.38 - q)
        zc = (p0 + p1) / 2
        A = [(m - q, zc - h), (m + q, zc - h), (m + q, zc + h), (m - q, zc + h)]
        B = [(m - q + e, zc - h + e), (m + q - e, zc - h + e), (m + q - e, zc + h - e), (m - q + e, zc + h - e)]
        if e:
            for i in range(4):
                k = (i + 1) % 4
                F.poly("Stucco", [(*A[i], d0), (*A[k], d0), (*B[k], d1), (*B[i], d1)], c * 0.96, 0.12, want=(0, 0, 1))
            F.poly("Stucco", [(*q_, d1) for q_ in B], c, 0.12)


def porthole(F, u, v):
    """An octagonal window: a wide bevelled ring round a deep eye with a boss on its glass."""
    c = L(DE.TRIM)
    t = PI / 8
    ring = lambda q, d: [(u + q * math.cos(t + PI / 4 * i), v + q * math.sin(t + PI / 4 * i), d) for i in range(8)]  # noqa: E731
    prof = [(0.61, 0.0), (0.61, 0.10), (0.55, 0.15), (0.43, 0.15), (0.38, 0.11), (0.38, -0.13)]
    for (r0, d0), (r1, d1) in zip(prof[:-1], prof[1:]):
        A, B = ring(r0, d0), ring(r1, d1)
        for i in range(8):
            k = (i + 1) % 8
            a = t + PI / 4 * (i + 0.5)
            o = 1 if d1 > d0 else -1
            want = (math.cos(a) * o * (abs(d1 - d0)), math.sin(a) * o * abs(d1 - d0), (r0 - r1) + 1e-6)
            F.poly("Stucco", [A[i], A[k], B[k], B[i]], c * (0.9 if o < 0 else 1.0), 0.12, want=want)
    F.poly("Glass", ring(0.38, -0.13), PANE, room(True, "curtain"), want=(0, 0, 1))
    for r0, r1, d in ((0.38, 0.345, -0.10), ):
        A, B = ring(r0, d), ring(r1, d)
        for i in range(8):
            k = (i + 1) % 8
            F.poly("Enamel", [A[i], A[k], B[k], B[i]], L(DE.FRAME), 0.42, want=(0, 0, 1))
    stud(F, u, v, 0.20, -0.13, -0.05, 8, 0.7, t)


LEDGE_PROF = [(0.0, -0.42), (0.03, -0.42), (0.10, -0.36), (0.26, -0.20), (0.30, -0.16), (0.30, -0.03), (0.27, 0.0), (-0.6, 0.02)]


def ledge(path, z=None, caps=(True, True), out=1.0):
    z = DE.LEDGE[1] if z is None else z
    band(path, [(d * out if d > 0 else d, z + h) for d, h in LEDGE_PROF], caps=caps, wear=0.16)


def grooves(F, u0, u1, zs, d=0.0, h=0.035, deep=0.03):
    """Lines cut along a face, drawn as the dark of their lower halves and the light of their lips."""
    for z in zs:
        F.bar("Stucco", u0, u1, z - h / 2, z + h / 2, d, d + 0.004, L(DE.WHITE) * 0.62, 0.12, "F")
        F.bar("Stucco", u0, u1, z + h / 2, z + h / 2 + 0.05, d, d + 0.022, L(DE.TRIM), 0.12, "FTB")


def podium():
    c, y0 = DE.C, DE.BASE_Y
    top = DE.LEDGE[1] - 0.02
    inn = DE.PORTICO_IN
    (a0, a1), (b0, b1) = DE.GROUND_Z
    w = 0.46
    for s in (-1, 1):
        x0, x1 = (0.0, c - inn) if s < 0 else (c + inn, DE.W)
        us = [(c + s * (g - c)) - x0 for g in DE.GROUND_X]
        ph = (c + s * (DE.PORTHOLE_X - c)) - x0
        holes = [(u - w, u + w, z0, z1, False, False) for u in us for z0, z1 in DE.GROUND_Z]
        holes += [(ph - 0.40, ph + 0.40, z - 0.40, z + 0.40, False, False) for z in DE.PORTHOLES]
        # the service doors under the north terrace are on 17th Street's side
        F = wall((x0, y0), (x1, y0), 0.0, top, holes, (CH if s < 0 else 0, CH if s > 0 else 0), True)
        for u in us:
            framed(F, u)
        for z in DE.PORTHOLES:
            porthole(F, ph, z)
        for u in (*us, ph):
            stud(F, u, 8.68, 0.27, 0.0, 0.12, 8, 0.72)
        grooves(F, 0.0, x1 - x0, (8.12,))
    arris((0.0, y0), (0, -1), (1, 0), 0.0, top)
    arris((DE.W, y0), (1, 0), (0, 1), 0.0, top)
    # 17th Street's side: the plain end, then the long recess under its own ledge
    up, low, small = (6.27, 7.72), (2.95, 4.45), (0.75, 1.75)
    m = lambda y: y - y0  # noqa: E731
    N = Face((0.0, DE.D, 0), (0, -1))
    hs = []
    for y, wd in ((1.35, 0.72), (4.2, 0.72), (7.0, 0.72)):
        hs += [(y, wd, up, 1), (y, wd, low, 1)]
    for y, wd in ((11.2, 1.55), (15.0, 1.75), (18.55, 1.45), (22.1, 1.05), (23.75, 0.9), (30.0, 1.6), (33.4, 1.6), (39.0, 1.6), (44.0, 1.6), (49.0, 1.6), (54.0, 1.6)):
        hs.append((y, wd, up, 2 if wd > 1.2 else 1))
    for y, wd in ((11.2, 0.9), (17.55, 0.8), (19.35, 0.75), (22.9, 2.2), (25.5, 1.45), (30.0, 1.6), (33.4, 1.6), (39.0, 1.6), (44.0, 1.6)):
        hs.append((y, wd, low, 2 if wd > 1.2 else 1))
    for y, wd in ((2.4, 0.8), (18.4, 1.0)):
        hs.append((y, wd, small, 1))
    doors = [(15.1, 1.45, (0.05, 4.3)), (5.2, 1.6, (0.05, 2.25)), (27.8, 2.6, (0.05, 2.7)), (50.5, 1.8, (0.05, 2.3))]
    holes = [(DE.D - y - wd / 2, DE.D - y + wd / 2, z0, z1, False, False) for y, wd, (z0, z1), _ in hs]
    holes += [(DE.D - y - wd / 2, DE.D - y + wd / 2, z0, z1, False, False) for y, wd, (z0, z1) in doors]
    F = wall((0.0, DE.D), (0.0, y0), 0.0, top, holes, (CH, CH), True)
    for y, wd, (z0, z1), n in hs:
        glazing(F, DE.D - y - wd / 2, DE.D - y + wd / 2, z0, z1, -0.09, room(), n, 3)
        F.bar("Stucco", DE.D - y - wd / 2 - 0.05, DE.D - y + wd / 2 + 0.05, z0 - 0.07, z0, 0, 0.05, L(DE.TRIM), 0.12, "FLRTB")
    for y, wd, (z0, z1) in doors:
        door(F, DE.D - y - wd / 2, DE.D - y + wd / 2, z0, z1)
    slab = [(0.0, 27.4), (0.0, DE.RECESS)]
    band(slab, [(0.0, 8.05), (0.62, 8.15), (0.66, 8.19), (0.66, 8.42), (0.62, 8.46), (-1.05, 8.50)], wear=0.2)
    # the south side, close by the National; the back, to the pool
    cols = [(y - y0, 1.0) for y in (2.6, 5.4)] + [(y - y0, 1.6) for y in (10, 14, 18, 24, 30, 36, 42, 48, 54)]
    punched((DE.W, y0), (DE.W, DE.D), 0.0, top, cols, [low, up], True, cut=(CH, CH))
    arris((DE.W, DE.D), (0, 1), (-1, 0), 0.0, top)
    arris((0.0, DE.D), (-1, 0), (0, -1), 0.0, top)
    back = [(2.6 + 3.73 * i, 2.5) for i in range(7)]
    F = wall((DE.W, DE.D), (0.0, DE.D), 0.0, top, [(q - k / 2, q + k / 2, 0.5, 6.9, False, False) for q, k in back], (CH, CH), True, 0.35)
    for q, k in back:
        glazing(F, q - k / 2, q + k / 2, 0.5, 6.9, -0.30, room(True, "curtain"), 2, 5)
    # its ledge, all round, and the roof about the tower's foot
    # (the front's ledge runs into the portico's cornice)
    ledge([(0.0, DE.RECESS), (0.0, y0), (c - inn, y0)], caps=(True, False))
    ledge([(c + inn, y0), (DE.W, y0), (DE.W, DE.D), (0.0, DE.D), (0.0, 27.4)], caps=(False, True))
    z = DE.LEDGE[1]
    for q in (rect(0.0, y0, DE.W, 5.0), rect(DE.NORTH_X - 0.1, 5.0, DE.W, DE.D), rect(0.9, DE.NORTH_D - 0.3, DE.NORTH_X, DE.D), rect(0, 27.3, 1.1, DE.D)):
        deck(q, z - 0.03)


def door(F, u0, u1, z0, z1, colour=(196, 198, 196)):
    n = 2 if u1 - u0 > 1.1 else 1
    w = (u1 - u0) / n
    c = L(colour)
    for i in range(n):
        a, b = u0 + w * i + 0.02, u0 + w * (i + 1) - 0.02
        F.bar("Enamel", a, b, z0, min(z1, z0 + 2.4), -0.10, -0.06, c, 0.55, "FLRT")
        F.bar("Enamel", (b - 0.14 if i == 0 else a + 0.08), (b - 0.08 if i == 0 else a + 0.14), z0 + 0.95, z0 + 1.15, -0.06, -0.01, (90, 92, 94), 0.35, "FLRTB")
    if z1 > z0 + 2.45:
        glazing(F, u0, u1, z0 + 2.45, z1, -0.08, room(), n, 1)


# --- The portico -------------------------------------------------------------------------------------------------
def shaft(x0, x1, y0, y1, z0, z1):
    """A square pier: plinth, shaft, and three rounds under its cap."""
    P = rect(x0, y0, x1, y1)
    solid(P, z0 + 0.28, z1, top=False)
    band(P, [(0.0, z0), (0.05, z0), (0.05, z0 + 0.25), (0.02, z0 + 0.29), (0.0, z0 + 0.29)], closed=True, wear=0.35)
    for i in range(3):
        z = z1 - 0.52 + 0.15 * i
        band(P, [(0.0, z)] + [(0.045 * math.sin(a), z + 0.055 - 0.055 * math.cos(a)) for a in np.linspace(0.3, PI - 0.3, 6)] + [(0.0, z + 0.11)], closed=True, step=9)


def portico():
    c, y0, y1 = DE.C, DE.BASE_Y, DE.PORTICO_Y
    a, b = DE.PORTICO_IN, DE.PORTICO_OUT
    zs, zt = DE.SOFFIT, DE.LEDGE[1]
    hw, yc = DE.CENTRE_HW, DE.CENTRE_Y
    plan = [(c - a, y0), (c - b, y1), (c - hw, y1), (c - hw, yc), (c + hw, yc), (c + hw, y1), (c + b, y1), (c + a, y0)]
    top = zt - 0.02
    F = run(plan, [top] * 7, zs, ends=(False, False))
    ledge(plan, caps=(False, False))
    for i in (1, 5):
        for u in (1.0, 2.35, 3.7):
            stud(F[i], u, 8.72, 0.27, 0.0, 0.12, 8, 0.72)
    for i in (0, 6):
        for u in (1.2, 3.2, 5.2):
            stud(F[i], u, 8.72, 0.27, 0.0, 0.12, 8, 0.72)
    for i in (0, 1, 5, 6):
        grooves(F[i], 0.03, F[i].length - 0.03, (8.17, 8.05))
    deck(plan, zt + 0.0, DE.ROOF_C)
    # the ceiling, a step up inside its beams, with a cove
    deck([(c - a, y0), (c - b, y1), (c - hw, y1), (c - hw, yc), (c + hw, yc), (c + hw, y1), (c + b, y1), (c + a, y0)], zs, DE.TRIM, down=True)
    for dx in (-5.6, 0.0, 5.6):                                       # its recessed lamps
        for y in (-5.2, -2.3):
            for q in (-0.45, 0.45):
                lathe("Enamel", (c + dx + q, y), [(0.085, zs - 0.022), (0.115, zs - 0.022), (0.115, zs - 0.004)], (226, 226, 222), 0.4, 16)
                P = [(c + dx + q + 0.085 * math.cos(t), y + 0.085 * math.sin(t), zs - 0.012) for t in np.linspace(0, 2 * PI, 13)[:-1]]
                G.poly("Glass", P, (255, 244, 224), room(True, "dark"), want=(0, 0, -1))
    # piers and columns, the wall's pilasters
    for s in (-1, 1):
        x = c + s * (b - 0.55)
        shaft(x - 0.55, x + 0.55, y1 + 0.02, y1 + 0.87, DE.TERRACE, zs)
        x = c + s * DE.COLUMN_X
        shaft(x - 0.40, x + 0.40, y1 + 0.02, y1 + 0.82, DE.TERRACE, zs)
        for px in (a - 0.32, 3.2):
            x = c + s * px
            shaft(x - 0.32, x + 0.32, y0 - 0.30, y0 + 0.05, DE.TERRACE, zs)
    canopy()
    lobby_front()
    drapes()


def canopy():
    """The thin slab that bows out over the steps under the portico's middle."""
    z0, z1, hw, y = DE.CANOPY
    c = DE.C
    n = 48
    front = [(c + hw * (2 * i / n - 1), DE.PORTICO_Y - 0.1 + (y - DE.PORTICO_Y + 0.1) * min(1.0, (1 - abs(2 * i / n - 1)) / 0.17) * (0.90 + 0.10 * (1 - (2 * i / n - 1) ** 2))) for i in range(n + 1)]
    band(front, [(-0.05, z0), (-0.02, z0 + 0.02), (0.0, z0 + 0.06), (0.0, z1 - 0.05), (-0.03, z1), (-0.3, z1 + 0.02)], caps=(True, True), wear=0.35, step=9)
    ring = front + [(c + hw, DE.PORTICO_Y + 0.3), (c - hw, DE.PORTICO_Y + 0.3)]
    deck(offset(front, -0.05, False) + ring[-2:], z0, DE.TRIM, down=True)
    deck(offset(front, -0.3, False) + ring[-2:], z1 + 0.02, DE.ROOF_C)
    path = [(x, q + 0.02, z0 + 0.05) for x, q in offset(front, -0.4, False)]
    tube("Enamel", path, 0.012, (210, 210, 206), 0.6, 4)                 # its drip


def lobby_front():
    """Behind the columns: tall gridded doors in the middle, a wide window either side."""
    c, y0, t, zs = DE.C, DE.BASE_Y, DE.TERRACE, DE.SOFFIT
    a = DE.PORTICO_IN
    F = Face((c - a, y0, 0), (1, 0))
    holes = [(a - 2.6, a + 2.6, t, 7.0, False, False)] + [(a + s * 4.7 - 1.12, a + s * 4.7 + 1.12, t + 0.55, 7.0, False, False) for s in (-1, 1)]
    wall((c - a, y0), (c + a, y0), 0.0, DE.LEDGE[1], holes, reveal=0.22)
    black = (44, 46, 48)

    def grid(u0, u1, v0, v1, nu, nv, r, d=-0.16):
        m, hw = (a, 2.6) if abs((u0 + u1) / 2 - a) < 2.6 else ((u0 + u1) / 2, (u1 - u0) / 2)
        F.bar("Enamel", u0, u1, v0, v0 + 0.07, d - 0.04, d + 0.05, black, 0.4, "FTB")
        F.bar("Enamel", u0, u1, v1 - 0.07, v1, d - 0.04, d + 0.05, black, 0.4, "FTB")
        for i in range(nu + 1):
            u = u0 + (u1 - u0) * i / nu
            F.bar("Enamel", max(u0, u - 0.025), min(u1, u + 0.025), v0, v1, d - 0.03, d + 0.035, black, 0.4, "FLR")
        for j in range(1, nv):
            v = v0 + (v1 - v0) * j / nv
            F.bar("Enamel", u0, u1, v - 0.018, v + 0.018, d - 0.02, d + 0.025, black, 0.4, "FTB")
        for i in range(nu):
            for j in range(nv):
                p0, p1 = u0 + (u1 - u0) * i / nu, u0 + (u1 - u0) * (i + 1) / nu
                q0, q1 = v0 + (v1 - v0) * j / nv, v0 + (v1 - v0) * (j + 1) / nv
                tip = RNG.uniform(-0.008, 0.008), RNG.uniform(-0.008, 0.008)
                F.poly("Pane", [(p0, q0, d), (p1, q0, d), (p1, q1, d), (p0, q1, d)], PANE, r, normals=[(*tip, 1)] * 4, uv=pane_uv(m - hw, m + hw, DE.TERRACE, p0, p1, q0, q1, True))
    r = room(True, "curtain")
    grid(a - 2.6, a + 2.6, 4.55, 7.0, 8, 3, r)                           # over the doors
    F.bar("Enamel", a - 2.6, a + 2.6, 4.46, 4.58, -0.21, -0.12, black, 0.4, "FTB")         # the transom, and
    for i in range(5):                                                              # the stiles behind the leaves
        u = a - 2.6 + 1.3 * i
        F.bar("Enamel", max(a - 2.6, u - 0.05), min(a + 2.6, u + 0.05), t, 4.5, -0.21, -0.18, black, 0.4, "FLR")
    F.bar("Enamel", a - 2.6, a + 2.6, t, t + 0.05, -0.21, -0.13, black, 0.4, "FTB")
    for i in range(4):
        u = a - 2.6 + 1.3 * i
        grid(u + 0.01, u + 1.29, t + 0.02, 4.5, 2, 4, r)
        h = u + (1.16 if i % 2 == 0 else 0.14)
        F.tube("Enamel", [(h, t + 0.75, -0.12), (h, t + 0.78, -0.04), (h, t + 1.75, -0.04), (h, t + 1.78, -0.12)], 0.016, (176, 152, 104), 0.3, 6)
    for s in (-1, 1):
        grid(a + s * 4.7 - 1.12, a + s * 4.7 + 1.12, t + 0.55, 7.0, 4, 5, room(True, "curtain"))


def drapes():
    """The white curtains hung at the columns, gathered and tied half way down."""
    c, zs, t = DE.C, DE.SOFFIT, DE.TERRACE
    white = L((240, 239, 234))
    for s, x, lean in ((-1, c - DE.COLUMN_X + 0.45, 1), (1, c + DE.COLUMN_X - 0.45, -1), (-1, c - DE.PORTICO_OUT + 1.15, 1), (1, c + DE.PORTICO_OUT - 1.15, -1)):
        y = DE.PORTICO_Y + 0.45
        rows_, cols = 26, 60
        grid = []
        for j in range(rows_ + 1):
            v = j / rows_                                                  # 0 at the head
            tie = 0.60
            if v < tie:
                k = v / tie
                wide, off = 0.95 * (1 - k) ** 0.8 * 0.85 + 0.14, 0.0
            else:
                k = (v - tie) / (1 - tie)
                wide, off = 0.14 + 0.26 * math.sin(min(1, k * 1.6) * PI / 2), 0.0
            z = zs - 0.06 - (zs - 0.10 - t) * v
            line = []
            for i in range(cols + 1):
                u = i / cols
                fold = 0.055 * (0.5 + 0.5 * wide) * math.sin(u * 2 * PI * 9 + 0.5 * math.sin(v * 5)) + 0.02 * math.sin(u * 2 * PI * 4 + 2 * v)
                sag = 0.10 * math.sin(PI * min(1, v / tie)) * u if v < tie else 0
                line.append(np.array([x + lean * (u * wide + sag), y + fold, z - (0.22 * u if v < tie else 0.0) * (v / tie if v < tie else 0)]))
            grid.append(line)
        A = np.array(grid)
        du, dv = np.gradient(A, axis=1), np.gradient(A, axis=0)
        N = np.cross(du, dv)
        N /= np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-9)
        for sg in (1, -1):
            for j in range(rows_):
                for i in range(cols):
                    ix = [(j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i)]
                    n = np.cross(A[j, i + 1] + A[j + 1, i + 1] - A[j, i] - A[j + 1, i], A[j + 1, i] + A[j + 1, i + 1] - A[j, i] - A[j, i + 1]) * sg
                    n /= max(np.linalg.norm(n), 1e-9)
                    cs = [white * (0.86 + 0.14 * min(1.0, max(0.0, 0.5 + 9 * (-(A[q][1] - y)) * sg))) for q in ix]
                    G.poly("Enamel", [A[q] + N[q] * sg * 0.003 for q in ix], cs, 0.95, normals=[N[q] * sg if N[q] @ n * sg > 0.1 else n for q in ix], want=n)
        z = zs - 0.06 - (zs - 0.10 - t) * 0.60
        lathe("Enamel", (x + lean * 0.07, y), [(0.10, z - 0.06), (0.125, z - 0.03), (0.125, z + 0.03), (0.10, z + 0.06)], (214, 206, 188), 0.8, 14)


# --- The forecourt ---------------------------------------------------------------------------------------------------
def slabs(x0, y0, x1, y1, z, size, colour, spread=0.05, kind="Stone", alpha=0.25, joint=0.008, bond=0.0, keep=None, slope=None):
    """Paving laid piece by piece on a dark bed."""
    nx, ny = max(1, int(round((x1 - x0) / size[0]))), max(1, int(round((y1 - y0) / size[1])))
    sx, sy = (x1 - x0) / nx, (y1 - y0) / ny
    zf = slope or (lambda x, y: z)
    for j in range(ny):
        off = bond * sx * (j % 2)
        for i in range(-1 if off else 0, nx):
            a, b = max(x0, x0 + sx * i + off), min(x1, x0 + sx * (i + 1) + off)
            c, d = y0 + sy * j, y0 + sy * (j + 1)
            if b - a < 0.02 or (keep and not keep((a + b) / 2, (c + d) / 2)):
                continue
            q = [(a + joint / 2, c + joint / 2), (b - joint / 2, c + joint / 2), (b - joint / 2, d - joint / 2), (a + joint / 2, d - joint / 2)]
            G.poly(kind, [(x, y, zf(x, y)) for x, y in q], tone(colour, spread, 0.012), alpha, uvo=(RNG.random(), RNG.random()), want=(0, 0, 1))


def leaves(kind, pts, normal, size, greens, n, jitter=0.5, round_=False):
    """n leaf blades (both sides) scattered by pts() -> (point, outward)."""
    for _ in range(n):
        p, o = pts()
        p, o = np.array(p, float), np.array(o, float)
        d = o + np.array([RNG.gauss(0, jitter) for _ in range(3)])
        d /= max(np.linalg.norm(d), 1e-6)
        t = np.cross(d, [RNG.gauss(0, 1) for _ in range(3)])
        t /= max(np.linalg.norm(t), 1e-6)
        b = np.cross(d, t)
        s = size * RNG.uniform(0.7, 1.3)
        c = tone(RNG.choice(greens), 0.18, 0.05)
        if round_:                                             # an obovate leaf, cupped along its rib
            q = [p + t * s * u + b * s * v + d * s * 0.35 * abs(v) for u, v in ((-0.5, 0), (-0.12, -0.24), (0.28, -0.27), (0.5, 0), (0.28, 0.27), (-0.12, 0.24))]
        else:
            q = [p - t * s * 0.5, p + b * s * 0.32 + d * s * 0.1, p + t * s * 0.5, p - b * s * 0.32 + d * s * 0.1]
        G.poly(kind, q, c, 0.1, normals=[d] * len(q), want=d)
        G.poly(kind, [x - d * 0.001 for x in q], c * 0.8, 0.1, normals=[-d] * len(q), want=-d)


GREENS = [(52, 78, 34), (66, 96, 40), (84, 114, 48), (44, 66, 32)]


def ball(x, y, z, r, n):
    core = L((34, 48, 24))
    seg, st = 10, 6
    for j in range(st):
        for i in range(seg):
            q = []
            for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                t, f = 2 * PI * a / seg, PI * b / st - PI / 2
                q.append(np.array([math.cos(t) * math.cos(f), math.sin(t) * math.cos(f), math.sin(f)]))
            G.poly("Enamel", [np.array([x, y, z]) + v * r * 0.93 for v in q], core, 0.95, normals=q, want=sum(q))

    def one():
        v = np.array([RNG.gauss(0, 1) for _ in range(3)])
        v /= np.linalg.norm(v)
        return np.array([x, y, z]) + v * r * RNG.uniform(0.93, 1.04), v
    leaves("Leaf", one, None, 0.045 + r * 0.05, GREENS, n)


def topiary(x, y, z, tall=True):
    """A white pot with a clipped plant: three balls on a stem, or one."""
    lathe("Enamel", (x, y), [(0.0, z), (0.17, z), (0.20, z + 0.03), (0.25, z + 0.62), (0.265, z + 0.64), (0.265, z + 0.70), (0.235, z + 0.70), (0.23, z + 0.62), (0.0, z + 0.62)] if tall else
          [(0.0, z), (0.16, z), (0.19, z + 0.03), (0.23, z + 0.40), (0.24, z + 0.45), (0.215, z + 0.45), (0.21, z + 0.39), (0.0, z + 0.39)], (232, 232, 228), 0.55, 20)
    h = 0.62 if tall else 0.39
    lathe("Stucco", (x, y), [(0.225, z + h + 0.004), (0.0, z + h + 0.03)], (62, 48, 36), 0.6, 12)
    if tall:
        tube("Enamel", [(x, y, z + h), (x + 0.01, y, z + 2.0)], 0.022, (92, 74, 54), 0.9, 6)
        for dz, r in ((0.36, 0.27), (0.88, 0.22), (1.32, 0.17)):
            ball(x, y, z + h + dz, r, int(2600 * r))
    else:
        ball(x, y, z + h + 0.22, 0.24, 620)


def hedge(x0, y0, x1, y1, z0, h, per=150):
    """A clipped bed of low glossy leaves."""
    box("Enamel", (x0 + 0.06, y0 + 0.06, z0), (x1 - 0.06, y1 - 0.06, z0 + h * 0.82), L((36, 50, 24)), 0.95, "xXyYZ")
    a, b = x1 - x0, y1 - y0
    area = [a * b, a * h, a * h, b * h, b * h]

    def one():
        k = RNG.choices(range(5), area)[0]
        u, v = RNG.random(), RNG.random()
        lump = 0.07 * math.sin(u * a * 3.1 + v * 2) * math.cos(v * b * 2.7)
        if k == 0:
            return (x0 + a * u, y0 + b * v, z0 + h + lump), (0, 0, 1)
        if k < 3:
            return (x0 + a * u, y0 if k == 1 else y1, z0 + h * v), (0, -1 if k == 1 else 1, 0.35)
        return (x0 if k == 3 else x1, y0 + b * u, z0 + h * v), (-1 if k == 3 else 1, 0, 0.35)
    leaves("Leaf", one, None, 0.105, GREENS, int(sum(area) * per), 0.6)


def rail(path, posts, z_of, colour=(150, 156, 160)):
    """A steel handrail on posts."""
    top = [(x, y, z_of(x, y) + 0.92) for x, y in path]
    tube("Enamel", top, 0.022, colour, 0.3, 8)
    for x, y in posts:
        z = z_of(x, y)
        tube("Enamel", [(x, y, z), (x, y, z + 0.92)], 0.019, colour, 0.3, 8)
        lathe("Enamel", (x, y), [(0.05, z + 0.001), (0.05, z + 0.012), (0.02, z + 0.02)], colour, 0.3, 10)


def ground_z(y, x=0.0):
    """The forecourt: level by the building, on the game's sidewalk at the kerb."""
    return 0.03 + float(DE.climb(y - DE.kerb_w(x)))


def steps_z(y):
    k = (DE.TERRACE_Y - y) / DE.TREAD
    return max(0.03, DE.TERRACE - (math.floor(k) + 1) * DE.TERRACE / DE.RISERS) if k > 0 else DE.TERRACE


def forecourt():
    c, t = DE.C, DE.TERRACE
    hw, ty = DE.STEPS_HW, DE.TERRACE_Y
    foot = ty - DE.TREAD * (DE.RISERS - 1)
    # the terrace: under the portico, and narrower before the wings
    wing_y = -2.7
    b = DE.PORTICO_OUT + 0.45
    plan = [(0.0, DE.BASE_Y), (0.0, wing_y), (c - b, wing_y), (c - b, ty), (c - hw - 0.45, ty), (c + hw + 0.45, ty), (c + b, ty), (c + b, wing_y), (DE.W, wing_y), (DE.W, DE.BASE_Y)]
    for i in range(len(plan) - 1):
        if i == 4:
            continue
        wall(plan[i], plan[i + 1], 0.0, t - 0.06, foot=True)
    band(plan[:5], [(0.0, t - 0.14), (0.05, t - 0.14), (0.06, t - 0.12), (0.06, t - 0.02), (0.04, t), (-0.2, t + 0.004)], caps=(True, True), wear=0.3)
    band(plan[5:], [(0.0, t - 0.14), (0.05, t - 0.14), (0.06, t - 0.12), (0.06, t - 0.02), (0.04, t), (-0.2, t + 0.004)], caps=(True, True), wear=0.3)
    deck(plan, t - 0.012, (110, 110, 108), "Stone", 0.25)
    slabs(c - b, ty, c + b, DE.BASE_Y, t, (0.9, 0.9), DE.GRANITE, 0.05)
    slabs(0.0, wing_y, c - b, DE.BASE_Y, t, (0.9, 0.9), DE.GRANITE, 0.05)
    slabs(c + b, wing_y, DE.W, DE.BASE_Y, t, (0.9, 0.9), DE.GRANITE, 0.05)
    # the steps, with a dark strip near each nosing
    for i in range(DE.RISERS):
        y0 = ty - DE.TREAD * i
        z1, z0 = t - t / DE.RISERS * i, t - t / DE.RISERS * (i + 1)
        F = Face((c - hw, y0, 0), (1, 0))
        F.flat("Stone", 0, 2 * hw, z0, z1 - 0.03, 0, L(DE.GRANITE) * 0.82, 0.25)
        F.bar("Stone", 0, 2 * hw, z1 - 0.03, z1 + 0.001, -0.02, 0.022, L(DE.GRANITE) * 0.95, 0.25, "FTB")
        if i < DE.RISERS - 1:
            n = 5
            for k in range(n):
                u0, u1 = 2 * hw * k / n + 0.003, 2 * hw * (k + 1) / n - 0.003
                G.poly("Stone", [(c - hw + u0, y0 - DE.TREAD, z0), (c - hw + u1, y0 - DE.TREAD, z0), (c - hw + u1, y0, z0), (c - hw + u0, y0, z0)],
                       tone(DE.GRANITE, 0.05, 0.01), 0.25, uvo=(RNG.random(), RNG.random()), want=(0, 0, 1))
            G.poly("Enamel", [(c - hw, y0 - DE.TREAD + 0.03, z0 + 0.003), (c + hw, y0 - DE.TREAD + 0.03, z0 + 0.003), (c + hw, y0 - DE.TREAD + 0.065, z0 + 0.003), (c - hw, y0 - DE.TREAD + 0.065, z0 + 0.003)],
                   (92, 92, 92), 0.8, want=(0, 0, 1))
    # the cheeks: a white wall stepping down either side, an octagon boss on its pedestals
    for s in (-1, 1):
        x0, x1 = sorted((c + s * hw, c + s * (hw + 0.42)))
        for y1_, y0_, z in ((ty, ty - 1.35, t + 0.42), (ty - 1.35, ty - 2.7, t - 0.28), (ty - 2.7, foot - 0.35, t - 0.95)):
            P = rect(x0, y0_, x1, y1_)
            solid(P, 0.0, z)
            band(P, [(0.0, z - 0.10), (0.035, z - 0.09), (0.035, z - 0.01), (0.02, z + 0.012), (-0.1, z + 0.014)], closed=True, wear=0.3)
            deck(rect(x0 + 0.08, y0_ + 0.08, x1 - 0.08, y1_ - 0.08), z + 0.014, DE.TRIM)
        P = Face((x0, foot - 0.35, 0), (1, 0))
        stud(P, 0.21, 0.5, 0.13, 0.0, 0.06, 8, 0.7)
        topiary(c + s * (hw + 0.95), ty + 0.55, t)
        topiary(c + s * (hw - 0.55), ty + 0.55, t, False)
        topiary(c + s * (hw + 0.21), ty - 0.7, t + 0.43, False)
    for x in (c - hw + 0.22, c, c + hw - 0.22):
        ys = [ty + 0.25, ty - 0.05, foot - 0.05, foot - 0.32]
        z_of = lambda x_, y_: float(np.interp(y_, [foot, ty], [0.03, t]))  # noqa: E731
        rail([(x, y) for y in ys], [(x, ty + 0.15), (x, (ty + foot) / 2), (x, foot - 0.12)], z_of)
    # the drive's grey pavers up to the steps, the planting either side in white kerbs
    walk = 3.6
    ap = 4.6
    back = lambda x: DE.kerb_w(x) + walk  # noqa: E731
    bed = lambda x, y: back(x) < y  # noqa: E731
    x0, x1 = -0.2, DE.W + 1.3
    slabs(c - ap - 0.6, back(c + ap) - 0.4, c + ap + 0.6, foot, 0.045, (0.20, 0.10), DE.PAVER, 0.10, joint=0.006, bond=0.5, keep=bed, alpha=0.25)
    for u0, u1 in ((x0, c - ap - 0.6), (c + ap + 0.6, 21.6)):                 # and round the ends of the beds
        slabs(u0, back(u1) - 0.4, u1, back(u0) + 2.4, 0.045, (0.20, 0.10), DE.PAVER, 0.10, joint=0.006, bond=0.5, keep=lambda x, q: back(x) < q < back(x) + 2.0, alpha=0.25)
    for i in range(48):                                                    # a soldier course where they meet the sidewalk
        a, b_ = x0 + (x1 - x0) * i / 48 + 0.003, x0 + (x1 - x0) * (i + 1) / 48 - 0.003
        G.poly("Stone", [(a, back(a) - 0.09, 0.05), (b_, back(b_) - 0.09, 0.05), (b_, back(b_) + 0.09, 0.05), (a, back(a) + 0.09, 0.05)], tone(DE.PAVER, 0.06, 0.01) * 0.8, 0.25, want=(0, 0, 1))
    deck([(-0.2, back(0) + 0.0), (x1, back(x1)), (x1, 0), (-0.2, 0)], 0.022, (96, 95, 92), "Stucco", 0.5)
    # north: one bed from the drive to the corner; south: a tongue beside the drive's mouth, the
    # drive to the car park, and a bed behind it under the terrace
    n = 14
    a, b_ = 0.35, c - ap - 0.6
    low = [(a + (b_ - a) * i / n, back(a + (b_ - a) * i / n) + 0.45 + 0.9 * (max(0, 1 - i / 2.2) ** 2 + max(0, 1 - (n - i) / 2.2) ** 2)) for i in range(n + 1)]
    bed_(low + [(b_, foot + 0.2), (c - hw - 0.42, foot + 0.2), (c - hw - 0.42, ty), (c - b, ty), (c - b, wing_y), (a, wing_y)])
    a, b_ = c + ap + 0.6, 21.55
    y = back(a) + 0.5
    bed_([(a, y + 0.7), (a + 0.35, y + 0.15), (a + 1.0, y), (b_ - 1.0, y + 0.1), (b_ - 0.35, y + 0.25), (b_, y + 0.8), (b_, -10.3), (27.2, -9.6), (27.4, wing_y), (c + b, wing_y), (c + b, ty), (c + hw + 0.42, ty), (c + hw + 0.42, foot + 0.2), (a, foot + 0.2)])
    slabs(b_ + 0.05, back(28.0) - 0.4, x1, 0.0, 0.045, (0.20, 0.10), DE.PAVER, 0.10, joint=0.006, bond=0.5, keep=lambda x, q: bed(x, q) and (q < -9.5 or x > 27.35), alpha=0.25)
    hedge(0.5, wing_y - 1.0, c - b - 0.1, wing_y - 0.12, 0.30, 1.25, 110)
    hedge(c - b, ty - 0.95, c - hw - 1.0, ty - 0.12, 0.30, 1.1, 110)
    hedge(c + b + 0.1, wing_y - 1.0, 27.2, wing_y - 0.12, 0.30, 1.25, 110)
    hedge(c + hw + 1.0, ty - 0.95, c + b, ty - 0.12, 0.30, 1.1, 110)
    for x, y, h, r in DE.CLUSIAS:
        clusia(x, y, 0.3, h, r)
    # the white wall that climbs the corner's side
    for k in range(4):
        P = rect(0.05, -15.6 + 1.5 * k, 0.33, -14.1 + 1.5 * k)
        solid(P, 0.0, 0.9 + 0.35 * k, DE.TRIM)
    sidewalks()
    lantern_pier(22.05, back(22.05) + 0.75)
    for x in (c - ap + 0.1, c - 1.4, c + 1.7, c + ap - 0.1):                    # white posts across the drive's mouth
        y = back(x) + 0.30
        lathe("Enamel", (x, y), [(0.12, 0.05), (0.12, 0.07), (0.04, 0.085), (0.034, 0.10), (0.034, 0.98), (0.02, 1.0), (0.0, 1.01)], (236, 236, 232), 0.5, 12)
        lathe("Enamel", (x, y), [(0.036, 0.80), (0.036, 0.90)], (190, 194, 196), 0.3, 12)


def inside(P, x, y):
    n, r = len(P), False
    for i in range(n):
        (x0, y0), (x1, y1) = P[i], P[i - 1]
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0:
            r = not r
    return r


def bed_(loop):
    """A planting bed in a low white kerb, thick with ground cover."""
    inner = offset(loop, -0.16)
    m = len(loop)
    kerb = lambda u, v: dirty(L(DE.TRIM), 0.25 * max(0, 1 - v / 0.3), DE.GRIME)  # noqa: E731
    for i in range(m):
        k = (i + 1) % m
        u = unit(loop[i], loop[k])
        wall(loop[i], loop[k], 0.0, 0.42, colour=kerb)
        G.poly("Stucco", [(*loop[i], 0.42), (*loop[k], 0.42), (*inner[k], 0.42), (*inner[i], 0.42)], L(DE.TRIM), 0.12, want=(0, 0, 1))
        G.poly("Stucco", [(*inner[i], 0.42), (*inner[k], 0.42), (*inner[k], 0.26), (*inner[i], 0.26)], L(DE.TRIM), 0.12, want=(-u[1], u[0], 0))
    flat_poly("Ground", [(x, y, 0.30) for x, y in inner], (112, 88, 66), (0, 0, 1), 0.95)
    xs, ys = [q[0] for q in inner], [q[1] for q in inner]
    seg = [(np.array(inner[i]), np.array(inner[(i + 1) % m])) for i in range(m)]

    def edge(x, y):
        q = np.array([x, y])
        return min(np.linalg.norm(q - a - (b - a) * min(1, max(0, (q - a) @ (b - a) / max((b - a) @ (b - a), 1e-9)))) for a, b in seg)

    def height(x, y):
        e = min(1.0, edge(x, y) / 0.8)
        return 0.36 + 0.36 * math.sqrt(e) + 0.09 * math.sin(x * 3.1 + 1.3 * math.sin(y * 1.7)) * math.cos(y * 2.6) * e
    s = 0.30
    for i in range(int((max(xs) - min(xs)) / s)):                          # its shaded inside
        for j in range(int((max(ys) - min(ys)) / s)):
            q = [(min(xs) + s * (i + p), min(ys) + s * (j + w)) for p, w in ((0, 0), (1, 0), (1, 1), (0, 1))]
            if all(inside(inner, *p) for p in q):
                G.poly("Enamel", [(*p, height(*p) - 0.09) for p in q], L((34, 48, 22)), 0.95, want=(0, 0, 1))
    greens = [(70, 100, 38), (90, 122, 46), (104, 134, 54), (56, 84, 34)]
    area = abs(sum(inner[i][0] * inner[i - 1][1] - inner[i - 1][0] * inner[i][1] for i in range(m))) / 2

    def one():
        while True:
            x, y = RNG.uniform(min(xs), max(xs)), RNG.uniform(min(ys), max(ys))
            if inside(inner, x, y):
                return (x, y, height(x, y) + RNG.uniform(-0.06, 0.04)), (0, -0.25, 1)
    leaves("Leaf", one, None, 0.135, greens, int(area * 140), 0.65, True)


def clusia(x, y, z, h, r):
    """A clusia grown to a dense tree: several bare stems, a deep crown of thick round leaves."""
    greens = [(40, 60, 28), (52, 76, 34), (66, 92, 40), (84, 108, 50), (34, 50, 26)]
    lobes = []
    for i in range(11):
        a, k = 2.4 * i, i / 10
        zc = z + h * (0.30 + 0.56 * k)
        q = r * (0.62 if k < 0.75 else 0.30) * (0.75 + 0.35 * RNG.random())
        lobes.append((np.array([x + q * math.cos(a), y + q * math.sin(a), zc]), r * (0.62 - 0.22 * k) * RNG.uniform(0.9, 1.15)))
    for i in range(6):
        c, q = lobes[i * 2 - (i > 4)]
        s = np.array([x + 0.16 * math.cos(i * 1.05), y + 0.16 * math.sin(i * 1.05), z - 0.05])
        tube("Stucco", [s, s * 0.6 + c * 0.4 + np.array([0, 0, 0.1]), c], [0.065, 0.05, 0.03], (110, 98, 84), 0.7, 7)
    core = L((34, 50, 24))
    for c, q in lobes:
        seg, st = 8, 5
        for j in range(st):
            for i in range(seg):
                v = []
                for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                    t_, f = 2 * PI * a / seg, PI * b / st - PI / 2
                    v.append(np.array([math.cos(t_) * math.cos(f), math.sin(t_) * math.cos(f), 0.9 * math.sin(f)]))
                G.poly("Enamel", [c + w * q * 0.50 for w in v], core, 0.95, normals=v, want=sum(v))

    def one():
        while True:
            c, q = RNG.choices(lobes, [l[1] ** 2 for l in lobes])[0]
            v = np.array([RNG.gauss(0, 1) for _ in range(3)])
            v /= np.linalg.norm(v)
            p = c + v * q * RNG.uniform(0.72, 1.08) * np.array([1, 1, 0.92])
            if all(np.linalg.norm(p - c2) > 0.62 * q2 for c2, q2 in lobes) and p[2] > z + 0.5:
                return p, v + np.array([0, 0, 0.35])
    leaves("Leaf", one, None, 0.155, greens, int(1000 * r * h / 2.0), 0.55, True)


def sidewalks():
    """Rose pavers along Collins, concrete along 17th Street, both out to the game's kerbs."""
    x0, x1 = -8.3, DE.W + 1.3
    walk = 3.6
    n = 40
    for i in range(n):
        a, b = x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n
        for j in range(4):
            q = []
            for x, k in ((a, j), (b, j), (b, j + 1), (a, j + 1)):
                y = DE.kerb_w(max(x, -4.5) if x < -4.5 else x) + (1.6 * max(0, -4.5 - x) / 3.8 if x < -4.5 else 0)
                q.append((x, y + walk * k / 4, ground_z(y + walk * k / 4, x)))
            G.poly("Stone", [(p_[0], p_[1], p_[2] - 0.012) for p_ in q], L(DE.ROSE) * 0.35, 0.25, want=(0, 0, 1))
            e = 0.004                                                            # tinted slabs, a joint between them
            q = [(q[0][0] + e, q[0][1] + e, q[0][2]), (q[1][0] - e, q[1][1] + e, q[1][2]), (q[2][0] - e, q[2][1] - e, q[2][2]), (q[3][0] + e, q[3][1] - e, q[3][2])]
            G.poly("Stone", q, tone(DE.ROSE, 0.05, 0.012), 0.25, uvo=(RNG.random(), RNG.random()), want=(0, 0, 1))
        if i % 3 == 0:                                                       # a darker course across, as laid
            x = a
            y = DE.kerb_w(max(x, -4.5))
            if x > -4.5:
                G.poly("Stone", [(x, y + 0.1, ground_z(y + 0.1, x) + 0.004), (x + 0.12, y + 0.1, ground_z(y + 0.1, x) + 0.004), (x + 0.12, y + walk, 0.036), (x, y + walk, 0.036)],
                       L((176, 128, 118)), 0.25, want=(0, 0, 1))
    y0 = DE.kerb_w(-4.5) + 3.6
    m = 30
    for j in range(m):
        a, b = y0 + (DE.D - y0) * j / m, y0 + (DE.D - y0) * (j + 1) / m
        for u0, u1 in ((0.0, 1.8), (1.8, 3.6)):
            q = [(DE.kerb_n(a) + u0, a), (DE.kerb_n(a) + u1, a), (DE.kerb_n(b) + u1, b), (DE.kerb_n(b) + u0, b)]
            G.poly("Stone", [(x, y, 0.03 + float(DE.climb(x - DE.kerb_n(y)))) for x, y in q], tone(DE.CONCRETE, 0.05, 0.01), 0.25, uvo=(RNG.random(), RNG.random()), want=(0, 0, 1))
    deck([(-4.95, y0), (0.0, y0), (0.0, DE.D), (-6.0, DE.D)], 0.026, DE.CONCRETE, "Stone", 0.25)
    # the bed along the building on 17th Street, in a low white kerb
    for y0_, y1_ in ((-10.5, 3.8), (7.4, 13.6), (17.0, 25.6), (30.2, 48.4)):
        P = rect(-3.4, y0_, -1.9 if y0_ > -1 else -1.2, y1_)
        solid(P, 0.0, 0.40, DE.TRIM)
        x1_ = P[1][0]
        hedge(-3.25, y0_ + 0.15, x1_ - 0.15, y1_ - 0.15, 0.36, 0.75, 85)


def lantern_pier(x, y):
    """The gate pier with its square lantern."""
    solid(rect(x - 0.40, y - 0.40, x + 0.40, y + 0.40), 0.0, 1.95, (198, 192, 182))
    for F in (Face((x - 0.40, y - 0.40, 0), (1, 0)), Face((x + 0.40, y - 0.40, 0), (0, 1)), Face((x + 0.40, y + 0.40, 0), (-1, 0)), Face((x - 0.40, y + 0.40, 0), (0, -1))):
        F.bar("Enamel", 0.10, 0.70, 0.22, 1.78, 0, 0.02, (58, 52, 48), 0.35, "FLRTB")
        F.bar("Enamel", 0.16, 0.64, 0.28, 1.72, 0.02, 0.032, (74, 66, 60), 0.35, "FLRTB")
    P = rect(x - 0.40, y - 0.40, x + 0.40, y + 0.40)
    band(P, [(0.0, 1.95), (0.07, 1.98), (0.07, 2.05), (0.03, 2.09), (-0.2, 2.10)], (206, 202, 194), closed=True)
    deck(rect(x - 0.3, y - 0.3, x + 0.3, y + 0.3), 2.10, (206, 202, 194))
    z0, z1, s = 2.12, 2.96, 0.23
    grey = (206, 208, 208)
    for a in (-1, 1):
        for b in (-1, 1):
            box("Enamel", (x + a * s - 0.028, y + b * s - 0.028, z0), (x + a * s + 0.028, y + b * s + 0.028, z1), grey, 0.4, "xXyY")
    for z, r, h in ((z0 - 0.02, 0.30, 0.06), (z1 - 0.02, 0.30, 0.05), (z1 + 0.03, 0.22, 0.05), (z1 + 0.08, 0.10, 0.05)):
        box("Enamel", (x - r, y - r, z), (x + r, y + r, z + h), grey, 0.4)
    q = room(True, "curtain")
    for F in (Face((x - s, y - s, 0), (1, 0)), Face((x + s, y - s, 0), (0, 1)), Face((x + s, y + s, 0), (-1, 0)), Face((x - s, y + s, 0), (0, -1))):
        F.flat("Glass", 0.03, 2 * s - 0.03, z0 + 0.03, z1 - 0.02, 0.0, (240, 240, 232), q)
        F.bar("Enamel", s - 0.012, s + 0.012, z0, z1, 0, 0.012, grey, 0.4, "FLR")


def furniture():
    """White low sofas and round tables in the portico's ends."""
    t = DE.TERRACE
    white, wood = L((236, 234, 226)), L((150, 118, 84))
    for x, y, turn in ((DE.C - 6.3, -1.75, 0), (DE.C + 6.3, -1.75, 0)):
        box("Enamel", (x - 1.0, y - 0.05, t + 0.10), (x + 1.0, y + 0.80, t + 0.40), white, 0.9, "xXyYZ")
        box("Enamel", (x - 1.0, y + 0.58, t + 0.40), (x + 1.0, y + 0.80, t + 0.80), white, 0.9, "xXyYZ")
        for s in (-1, 1):
            box("Enamel", (x + s * 1.0 - 0.10, y - 0.05, t + 0.10), (x + s * 1.0 + 0.10, y + 0.80, t + 0.60), white, 0.9, "xXyYZ")
            box("Enamel", (x + s * 0.47 - 0.42, y + 0.40, t + 0.41), (x + s * 0.47 + 0.36, y + 0.57, t + 0.76), white * 0.94, 0.9, "xXyYZ")
            for q in (0.0, 0.72):
                box("Enamel", (x + s * 0.95 - 0.03, y + q, t), (x + s * 0.95 + 0.03, y + q + 0.06, t + 0.10), wood, 0.6, "xXyY")
        lathe("Enamel", (x, y - 0.75), [(0.20, t), (0.20, t + 0.02), (0.03, t + 0.04), (0.03, t + 0.36), (0.36, t + 0.38), (0.36, t + 0.41), (0.0, t + 0.41)], (226, 224, 216), 0.4, 24)


def arrivals():
    """What stands about a hotel's door: the bell desk under its parasol, a brass luggage cart."""
    brass, white, wood = (186, 150, 84), L((236, 235, 228)), (74, 52, 38)
    x, y, z = DE.C - 4.05, -14.6, 0.05
    solid(rect(x - 0.32, y - 0.24, x + 0.32, y + 0.24), z, z + 1.08, wood, "Enamel", 0.4)
    box("Enamel", (x - 0.36, y - 0.28, z + 1.08), (x + 0.36, y + 0.28, z + 1.12), brass, 0.3)
    F = Face((x - 0.32, y - 0.24, 0), (1, 0))
    F.bar("Enamel", 0.08, 0.56, z + 0.2, z + 0.92, 0, 0.012, (92, 66, 48), 0.35, "FLRTB")
    px, py = x + 0.1, y + 0.75
    lathe("Enamel", (px, py), [(0.30, z), (0.30, z + 0.07), (0.05, z + 0.09), (0.035, z + 0.4), (0.03, z + 2.62), (0.0, z + 2.64)], (226, 226, 222), 0.4, 16)
    n, R, top, low = 8, 1.45, z + 2.72, z + 2.22
    at_ = lambda i, q, h: np.array([px + q * math.cos(2 * PI * i / n), py + q * math.sin(2 * PI * i / n), h])  # noqa: E731
    for i in range(n):
        for k in range(5):
            a0, a1 = k / 5, (k + 1) / 5
            h = lambda a: top - (top - low) * (a * 0.8 + 0.2 * a * a)  # noqa: E731
            q = [at_(i, R * a0, h(a0)), at_(i, R * a1, h(a1)), at_(i + 1, R * a1, h(a1)), at_(i + 1, R * a0, h(a0))]
            for s in (1, -1):
                G.poly("Enamel", [v - Z * 0.006 * (s < 0) for v in q][:: 1] if a0 else [q[0], q[1] - Z * 0.006 * (s < 0), q[2] - Z * 0.006 * (s < 0)], white * (1 if s > 0 else 0.82), 0.95, want=(0, 0, s))
        q = [at_(i, R, low), at_(i + 1, R, low), at_(i + 1, R, low - 0.16), at_(i, R, low - 0.16)]
        o = at_(i + 0.5, 1, 0) - np.array([px, py, 0])
        G.poly("Enamel", q, white, 0.95, want=o)
        G.poly("Enamel", [v - o * 0.006 for v in q], white * 0.8, 0.95, want=-o)
        tube("Enamel", [at_(i, 0.02, z + 2.60), at_(i, R * 0.99, low - 0.012)], 0.009, (206, 206, 200), 0.4, 4)
    # the cart, on the terrace by the doors
    cx, cy, cz = DE.C - 4.35, -1.35, DE.TERRACE
    box("Enamel", (cx - 0.52, cy - 0.30, cz + 0.20), (cx + 0.52, cy + 0.30, cz + 0.25), (112, 34, 34), 0.8)
    tube("Enamel", [(cx - 0.54, cy - 0.32, cz + 0.22), (cx + 0.54, cy - 0.32, cz + 0.22), (cx + 0.54, cy + 0.32, cz + 0.22), (cx - 0.54, cy + 0.32, cz + 0.22)], 0.028, brass, 0.25, 8, True)
    for a in (-1, 1):
        for b in (-1, 1):
            lathe("Enamel", (cx + a * 0.44, cy + b * 0.24), [(0.02, cz + 0.0), (0.075, cz + 0.02), (0.085, cz + 0.08), (0.075, cz + 0.15), (0.02, cz + 0.19)], (40, 40, 42), 0.5, 10)
    for b in (-1, 1):
        arc = [(cx - 0.50, cy + b * 0.28, cz + 0.24)] + [(cx - 0.50 * math.cos(t), cy + b * 0.28 * (1 - 0.0 * t), cz + 1.35 + 0.42 * math.sin(t)) for t in np.linspace(0, PI, 15)] + [(cx + 0.50, cy + b * 0.28, cz + 0.24)]
        tube("Enamel", arc, 0.02, brass, 0.25, 8)
    tube("Enamel", [(cx, cy - 0.28, cz + 1.77), (cx, cy + 0.28, cz + 1.77)], 0.018, brass, 0.25, 8)
    for lo, hi, c in (((-0.44, -0.22, 0.25), (0.20, 0.20, 0.52), (58, 66, 78)), ((-0.36, -0.18, 0.52), (0.12, 0.18, 0.74), (150, 112, 74)), ((0.24, -0.20, 0.25), (0.46, 0.20, 0.86), (70, 72, 74))):
        solid(rect(cx + lo[0], cy + lo[1], cx + hi[0], cy + hi[1]), cz + lo[2], cz + hi[2], c, "Enamel", 0.55)


def model():
    arrivals()
    podium()
    tower()
    sides()
    portico()
    forecourt()
    furniture()


def export(data):
    os.makedirs(os.path.join(HERE, "models"), exist_ok=True)
    np.savez_compressed(DE.GEOMETRY, **{kind + s: v.astype(np.float32)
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
    elif kind == "Ground":                                     # rose pavers, concrete or mulch, by alpha
        pave = g.image(scan("Pavers")[0], per=2.0)
        slab = g.image(scan("Concrete")[0], per=3.0)
        wild = g.image(scan("Wild")[0], per=1.6)
        tint = lambda im: g.times(colour, g.math("ADD", 0.45, g.math("MULTIPLY", grey(g, im), 0.55)))  # noqa: E731
        base = g.mix(g.math("GREATER_THAN", alpha, 0.35), tint(pave), tint(slab))
        base = g.mix(g.math("GREATER_THAN", alpha, 0.90), base, tint(wild))
        g.link(g.normal(scan("Pavers")[1], 2.0, 0.6), b.inputs["Normal"])
        b.inputs["Roughness"].default_value = 0.85
    elif kind == "Fabric":
        b.inputs["Roughness"].default_value = 0.9
        thru = g.new("ShaderNodeBsdfTranslucent")
        g.link(colour, thru.inputs[0])
        mx = g.new("ShaderNodeMixShader")
        mx.inputs[0].default_value = 0.25
        g.link(b.outputs[0], mx.inputs[1])
        g.link(thru.outputs[0], mx.inputs[2])
        g.link(mx.outputs[0], g.nt.nodes["Material Output"].inputs[0])
    elif kind in ("Glass", "Pane"):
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
        a = g.math("LESS_THAN", g.math("FRACT", g.math("MULTIPLY", h, 1 / 3.4)), 0.42)
        d = g.math("LESS_THAN", g.math("FRACT", g.math("MULTIPLY", sep.outputs[2], 1 / 3.05)), 0.46)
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
    """The game's props where delano.props() puts them, from their source models."""
    pieces = os.path.join(PROJECT, "Saved", "Props", "pieces")
    with open(os.path.join(PROJECT, "Content", "Data", "props.json")) as f:
        table = {q["name"]: q for q in json.load(f)["kinds"]}
    for p in DE.props():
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


def sheet(name, pts, c, rough=0.9):
    me = bpy.data.meshes.new(name)
    me.from_pydata(pts, [], [tuple(range(len(pts)))])
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    g = Nodes(name)
    g.bsdf.inputs["Base Color"].default_value = (*c, 1)
    g.bsdf.inputs["Roughness"].default_value = rough
    me.materials.append(g.m)


def picture_scene(data, night, props=True):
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
    k0, k1 = DE.kerb_w(-300), DE.kerb_w(300)
    sheet("ground", [(-500, -500, -0.16), (600, -500, -0.16), (600, 600, -0.16), (-500, 600, -0.16)], (0.34, 0.31, 0.27))
    sheet("avenue", [(-300, k0 - 15.4, -0.06), (300, k1 - 15.4, -0.06), (300, k1, -0.06), (-300, k0, -0.06)], asphalt)
    sheet("street", [(-16.0, -26, -0.055), (-8.45, -26, -0.055), (-10.4, 90, -0.055), (-18.0, 90, -0.055)], asphalt)
    sheet("south walk", [(DE.W + 1.3, DE.kerb_w(29), 0.05), (300, k1, 0.05), (300, k1 + 3.6, 0.05), (DE.W + 1.3, DE.kerb_w(29) + 3.6, 0.05)], (0.50, 0.33, 0.28))
    sheet("south court", [(DE.W + 1.3, DE.kerb_w(29) + 3.6, 0.03), (300, k1 + 3.6, 0.03), (300, 0, 0.03), (DE.W + 1.3, 0, 0.03)], (0.30, 0.29, 0.27))
    for x in np.arange(-60, 120, 9.0):                                     # the lanes' marks
        for q, w, c in ((-7.55, 0.12, (0.6, 0.42, 0.05)), (-7.85, 0.12, (0.6, 0.42, 0.05)), (-4.0, 0.12, (0.6, 0.6, 0.58)), (-11.4, 0.12, (0.6, 0.6, 0.58))):
            ln = 9.0 if c[2] < 0.1 else 3.0
            if -17 < x < -4:
                continue
            a, b = DE.kerb_w(x) + q, DE.kerb_w(x + ln) + q
            sheet("mark", [(x, a, -0.05), (x + ln, b, -0.05), (x + ln, b + w, -0.05), (x, a + w, -0.05)], c)
    for name, lo, hi, c in (("national", (30.2, -4.0, 0), (59, 104, 38.0), (0.66, 0.62, 0.52)), ("national tower", (38, 2.0, 38), (50, 14, 47.0), (0.66, 0.62, 0.52)),
                            ("north", (-52, -4, 0), (-20.5, 40, 32.0), (0.72, 0.71, 0.68)), ("west", (-20, -100, 0), (80, -52, 9.0), (0.60, 0.56, 0.50)),
                            ("ritz", (72, -6, 0), (130, 70, 36.0), (0.68, 0.67, 0.64)), ("west2", (-90, -100, 0), (-30, -46, 14.0), (0.62, 0.60, 0.56))):
        block(name, lo, hi, c, kind="windows")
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
        sky.sun_elevation = math.radians(42)
        sky.sun_rotation = math.radians(150)
        sky.sun_disc = False
        haze = nt.nodes.new("ShaderNodeMix")
        haze.data_type = "RGBA"
        haze.inputs[0].default_value = 0.50
        haze.inputs[7].default_value = (0.80, 0.80, 0.79, 1)
        nt.links.new(sky.outputs[0], haze.inputs[6])
        path = nt.nodes.new("ShaderNodeLightPath")
        see = nt.nodes.new("ShaderNodeMix")                     # but the camera sees it blue
        see.data_type = "RGBA"
        nt.links.new(path.outputs["Is Camera Ray"], see.inputs[0])
        nt.links.new(haze.outputs[2], see.inputs[6])
        nt.links.new(sky.outputs[0], see.inputs[7])
        nt.links.new(see.outputs[2], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 0.40
        d = bpy.data.lights.new("sun", "SUN")
        d.energy, d.color, d.angle = 4.0, (1.0, 0.93, 0.83), math.radians(0.53)
        o = bpy.data.objects.new("sun", d)
        scene.collection.objects.link(o)
        # mid afternoon, the sun in the south-west (+x is south, -y west)
        o.rotation_euler = (-Vector((0.62, -0.62, 0.66))).to_track_quat("-Z", "Y").to_euler()
    else:
        bg.inputs["Color"].default_value = (0.010, 0.014, 0.040, 1)
        bg.inputs["Strength"].default_value = 1.0
        for q in DE.lights():
            if q["kind"] == "rect":
                d = bpy.data.lights.new("a", "AREA")
                d.shape = "RECTANGLE"
                d.size, d.size_y = q["width"], q["height"]
                d.energy, d.color = q["lumens"] * PREVIEW_WATTS, lin(q["colour"])
                o = bpy.data.objects.new("a", d)
                o.rotation_euler = Vector(q["aim"]).to_track_quat("-Z", "Y").to_euler()
                o.visible_camera = False
            else:
                d = bpy.data.lights.new("p", "POINT")
                d.energy, d.color = q["lumens"] * PREVIEW_WATTS * 0.55, lin(q["colour"])
                d.shadow_soft_size = 0.12
                o = bpy.data.objects.new("p", d)
            scene.collection.objects.link(o)
            o.location = q["at"]


PREVIEW_WATTS = 0.66            # a lumen of the game's, about: it shows washes three times a 0.22 preview


def camera(eye, at, fov, size, roll=0.0):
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
    scene.cycles.transparent_max_bounces = 16
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "Khronos PBR Neutral"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = -1.05 if "night" not in name else 0.55
    scene.render.filepath = os.path.join(SHOTS, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", scene.render.filepath)


def pano(eye, yaw, pitch, fov):
    """A solved panorama camera: yaw from straight in, toward the south."""
    h, t = math.radians(yaw), math.radians(pitch)
    look = Vector((math.sin(h) * math.cos(t), math.cos(h) * math.cos(t), math.sin(t)))
    return tuple(eye), tuple(Vector(eye) + look * 10), fov, (1280, 850)


VIEWS = {
    "day": ((54.0, -52.0, 5.0), (12.6, 0.0, 26.5), 60, (1300, 1500)),
    "front": ((C, -88.0, 18.0), (C, 0.0, 27.5), 40, (1100, 1500)),
    "street": ((33.0, -23.0, 1.75), (9.0, 3.0, 9.0), 74, (1500, 1050)),
    "entrance": ((C + 3.2, -23.5, 1.75), (C - 0.4, 0.0, 5.6), 58, (1500, 1100)),
    "porch": ((C + 6.4, -6.0, 3.45), (C - 4.0, -1.0, 4.3), 66, (1500, 1000)),
    "crown": ((C + 24.0, -30.0, 41.0), (C + 0.6, 0.0, 48.6), 28, (1400, 1200)),
    "base": ((27.5, -12.0, 5.5), (22.6, 0.0, 6.3), 50, (1400, 1100)),
    "north": ((-14.5, 47.0, 1.75), (0.5, 9.0, 20.0), 74, (1200, 1400)),
    "aerial": ((70.0, -72.0, 78.0), (C, 14.0, 20.0), 38, (1500, 1200)),
    "back": ((9.0, 135.0, 34.0), (13.0, 20.0, 19.0), 40, (1500, 1200)),
    "match": pano((47.5, -41.8, 2.97), -49.0, 7.5, 45),                 # Collins Avenue, August 2026
    "match_n": pano((-9.92, -13.76, 2.40), 60.0, 5.0, 75),              # the corner, July 2024
    "match_side": pano((-10.32, 25.73, 2.35), 125.4, 25.0, 90),          # 17th Street, July 2024
    "match_front": ((C, -42.96, 17.7), (C, 0.0, 17.7), 77.4, (968, 1500)),     # the square-on photograph
}
SHIFT = {"match_front": 0.137}
BARE = ("match_front", "match_n", "match_side", "crown", "back")


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if "--reuse" in args:                                      # pictures only, of the geometry last written
        d = np.load(DE.GEOMETRY)
        data = {k[:-2]: [d[k[:-2] + t].astype(float) for t in ("_P", "_N", "_C", "_U")] for k in d.files if k.endswith("_P")}
    else:
        model()
        data = G.arrays()
        export(data)
    if "--render" not in args:
        return
    os.makedirs(SHOTS, exist_ok=True)
    wanted = [a for a in args if not a.startswith("--")]
    samples = 24 if "--draft" in args else 128
    scene.render.resolution_percentage = 60 if "--draft" in args else 100
    for night in (False, True):
        names = [w for w in wanted if w.startswith("night") == night]
        if not names:
            continue
        picture_scene(data, night, any(w.replace("night_", "") not in BARE for w in names))
        for name in names:
            view = name[6:] if name.startswith("night_") else ("day" if name == "night" else name)
            camera(*VIEWS[view])
            scene.camera.data.shift_y = SHIFT.get(view, 0.0)
            render(name, samples)
    if "--draft" not in args and "--blend" in args:
        picture_scene(data, False)
        camera(*VIEWS["day"])
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SHOTS, "delano.blend"), compress=True)


main()
