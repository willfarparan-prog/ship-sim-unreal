"""Models the Ingraham Building (ingraham.py has its dimensions and sources) in Blender and
writes what the game takes: triangles by landmark material with their colours.

  blender -b --factory-startup -P Tools/landmarks/ingraham_blender.py [-- --render day night street match ...]

Writes models/ingraham_geo.npz and, with --render, pictures of exactly that data (with the
game's own trees, lamps and cafe set beside it) to Saved/Landmarks/ingraham/, and
ingraham.blend there, to look round it.

The frame: x south along SE 2nd Avenue from the lot's north corner, y east into the lot, z up.
A Face has u along it to the viewer's right, v up and d out from it; every stone is a block of
its own, its joints cut as V-grooves (pillowed in the base, drafted above).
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
import ingraham as IG  # noqa: E402
from kit import lin  # noqa: E402

PROJECT = os.path.dirname(os.path.dirname(HERE))
SHOTS = os.path.join(PROJECT, "Saved", "Landmarks", "ingraham")
TEX = os.path.join(HERE, "models", "dyer_tex")
GROUND_TEX = os.path.join(PROJECT, "Tools", "textures", "ground")

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
RNG = random.Random(1926)
W, D, XT, MID = IG.W, IG.D, IG.XT, IG.MID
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


def dirty(c, f, to=IG.GRIME):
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


W_FACE = Face((0, 0, 0), (1, 0), 0.0)
S_FACE = Face((W, 0, 0), (0, 1), 300.0)


# --- Mouldings -----------------------------------------------------------------------------------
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


def dentils(F, u0, u1, v0, v1, d0, d1, pitch, width, colour, kind="Stone"):
    n = int(round((u1 - u0) / pitch))
    for i in range(n):
        u = u0 + (u1 - u0) * (i + 0.5) / n
        F.bar(kind, u - width / 2, u + width / 2, v0, v1, d0, d1, tone(colour, 0.05), 0.2, faces="FLRB")


# --- Stones ------------------------------------------------------------------------------------------
PILLOW = [(0.0, -0.060, 78), (0.008, -0.034, 66), (0.024, -0.012, 42), (0.050, -0.002, 16), (0.075, 0.0, 0)]
DRAFT = [(0.0, -0.026, None), (0.013, 0.0, None)]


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


def voussoirs(F, uc, spring, ri, ro, n, style, colour, stain=None, inner="o", foot="j"):
    """The stones of an arch: ri its radius, ro(t) the way out to the extrados at angle t."""
    for i in range(n):
        t0, t1 = PI * i / n, PI * (i + 1) / n
        ts = [t0 + (t1 - t0) * k / 3 for k in range(4)]
        outer = [(uc + ro(t) * math.cos(t), spring + ro(t) * math.sin(t)) for t in ts]
        inn = [(uc + ri * math.cos(t), spring + ri * math.sin(t)) for t in reversed(ts)]
        ks = ["j"] * 3 + ["j"] + [inner] * 3 + ["j"]
        stone(F, outer + inn, ks, style, colour, stain)


def reveal(F, u0, u1, v0, v1, d0, d1, colour, wear=0.12, sides="LRTB"):
    """The four faces of a square opening, from d0 back to d1."""
    c = L(colour) if isinstance(colour, tuple) else colour
    a, b = dirty(c, wear) * 0.92, dirty(c, wear + 0.12) * 0.86
    q = {"L": [(u0, v0, d0), (u0, v1, d0), (u0, v1, d1), (u0, v0, d1)], "R": [(u1, v0, d1), (u1, v1, d1), (u1, v1, d0), (u1, v0, d0)],
         "T": [(u0, v1, d1), (u0, v1, d0), (u1, v1, d0), (u1, v1, d1)], "B": [(u0, v0, d0), (u0, v0, d1), (u1, v0, d1), (u1, v0, d0)]}
    want = {"L": (1, 0, 0), "R": (-1, 0, 0), "T": (0, -1, 0), "B": (0, 1, 0)}
    for s in sides:
        F.poly("Stone", q[s], [a if abs(p[2] - d0) < 1e-6 else b for p in q[s]], 0.2, want=want[s])


def soffit(F, uc, r, spring, d0, d1, colour, n=16):
    for i in range(n):
        t0, t1 = PI * i / n, PI * (i + 1) / n
        q = [(uc + r * math.cos(t0), spring + r * math.sin(t0), d0), (uc + r * math.cos(t0), spring + r * math.sin(t0), d1),
             (uc + r * math.cos(t1), spring + r * math.sin(t1), d1), (uc + r * math.cos(t1), spring + r * math.sin(t1), d0)]
        F.poly("Stone", q, colour, 0.2, normals=[(-math.cos(t), -math.sin(t), 0) for t in (t0, t0, t1, t1)],
               want=(-math.cos((t0 + t1) / 2), -math.sin((t0 + t1) / 2), 0))


# --- Windows ----------------------------------------------------------------------------------------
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


PANE = (178, 196, 206)


def pane(F, loops, d, r):
    tip = RNG.uniform(-0.012, 0.012), RNG.uniform(-0.012, 0.012)
    pts = [q for lp in loops for q in lp]
    for t in tessellate_polygon([[Vector((q[0], q[1], 0)) for q in lp] for lp in loops]):
        F.poly("Glass", [(pts[k][0], pts[k][1], d) for k in t], PANE, r, normals=[(tip[0], tip[1], 1)] * 3, want=(0, 0, 1))


def sash(F, u0, u1, v0, v1, d, arch=None, frame=IG.FRAME, dark=IG.SASH, lit=None):
    """A double-hung sash window in its opening: frame, two sashes, meeting rail, blind. With
    arch (the springing), v1 is ignored and the head is a half round."""
    f, s = 0.055, 0.045
    fc, sc = tone(frame, 0.07), tone(dark, 0.12)
    lit = RNG.random() < 0.27 if lit is None else lit
    uc, r = (u0 + u1) / 2, (u1 - u0) / 2
    top = v1 if arch is None else arch
    mid = v0 + (top - v0) * (0.50 if arch is None else 0.62)
    F.bar("Enamel", u0, u0 + f, v0, top, d - 0.10, d, fc, 0.5, "FR")
    F.bar("Enamel", u1 - f, u1, v0, top, d - 0.10, d, fc, 0.5, "FL")
    F.bar("Enamel", u0 + f, u1 - f, v0, v0 + 0.06, d - 0.10, d + 0.015, fc, 0.5, "FT")
    # the lower sash, inside; the upper one, proud of it
    dl, du = d - 0.085, d - 0.05
    F.bar("Enamel", u0 + f, u1 - f, mid - 0.03, mid + 0.03, dl, du + 0.012, sc, 0.45, "FTB")
    F.bar("Enamel", u0 + f, u0 + f + s, v0 + 0.06, mid, dl - 0.03, dl, sc, 0.45, "FR")
    F.bar("Enamel", u1 - f - s, u1 - f, v0 + 0.06, mid, dl - 0.03, dl, sc, 0.45, "FL")
    F.bar("Enamel", u0 + f, u1 - f, v0 + 0.06, v0 + 0.13, dl - 0.03, dl, sc, 0.45, "FT")
    F.bar("Enamel", u0 + f, u0 + f + s, mid, top, du - 0.03, du, sc, 0.45, "FR")
    F.bar("Enamel", u1 - f - s, u1 - f, mid, top, du - 0.03, du, sc, 0.45, "FL")
    g0, g1 = u0 + f + s, u1 - f - s
    style = RNG.choices(("dark", "blind", "curtain"), (60, 27, 13))[0]
    low = "dark" if RNG.random() < 0.45 else style
    pane(F, [[(g0, v0 + 0.13), (g1, v0 + 0.13), (g1, mid - 0.03), (g0, mid - 0.03)]], dl - 0.02, room(lit, low))
    if arch is None:
        F.bar("Enamel", u0 + f, u1 - f, v1 - f, v1, d - 0.10, d, fc, 0.5, "FB")
        F.bar("Enamel", u0 + f, u1 - f, v1 - f - s, v1 - f, du - 0.03, du, sc, 0.45, "FB")
        pane(F, [[(g0, mid + 0.03), (g1, mid + 0.03), (g1, v1 - f - s), (g0, v1 - f - s)]], du - 0.02, room(lit, style))
    else:
        path = arch_path(uc, r, 0, arch, 14, legs=False)
        path_sweep(F, path, [(-f - s, du - 0.02), (-f - s, du), (-f, du), (-f, d), (0, d)], fc, "Enamel", 0.5)
        arc = [(uc + (r - f - s) * math.cos(PI * i / 12), arch + (r - f - s) * math.sin(PI * i / 12)) for i in range(13)]
        pane(F, [[(g0, mid + 0.03), (g1, mid + 0.03)] + arc], du - 0.02, room(lit, style))


# --- The walls' weather -------------------------------------------------------------------------------
def base_stain(F):
    def f(u, v):
        s = streak(u + F.seed)
        top = max(0.0, (v - 7.7) / 2.25)
        foot = max(0.0, 1 - v / 1.3)
        return 0.05 + 0.50 * s * top ** 1.6 + 0.20 * foot * (0.5 + 0.5 * vn(u * 2 + 9)) + 0.07 * vn(u * 0.7 + v * 0.9 + F.seed)
    return f


def shaft_stain(F):
    def f(u, v):
        s = streak(u + F.seed + 40)
        a = 0.34 * s * max(0.0, 1 - (IG.BAND[0] - v) / 1.2) if v < IG.BAND[0] + 0.01 else 0.0
        b = 0.26 * s * max(0.0, 1 - abs(IG.BELT[0] - v) / 1.6) if v < IG.BELT[0] else 0.0
        t = 0.34 * s * max(0.0, 1 - (IG.CROWN_TOP - v) / 1.8)
        return 0.03 + a + b + t + 0.09 * vn(u * 0.35 + v * 0.5 + F.seed) * vn(v * 1.3 + 5)
    return f


# --- The base ---------------------------------------------------------------------------------------------
JB = [0.0] + [IG.PLINTH + IG.BC * k for k in range(15)] + [IG.CORNICE[0]]
K = lambda k: IG.PLINTH + IG.BC * k  # noqa: E731
PIL = PILLOW[0][1]
WIN2 = 0.865                       # the second storey's windows, either side of the bay's centre
GR = 0.52                          # the small window behind a grille, half
ARCH_A, ARCH_B = 2.99, 3.36        # the great arch's extrados: half its width, its rise


def ellipse(a, b):
    return lambda t: 1.0 / math.sqrt((math.cos(t) / a) ** 2 + (math.sin(t) / b) ** 2)


def base_window(F, u, half):
    a, b = u - half, u + half
    reveal(F, a, b, IG.SECOND[0], IG.SECOND[1], PIL, -0.34, IG.BASE, 0.18)
    F.poly("Stone", [(a, IG.SECOND[0], PIL), (b, IG.SECOND[0], PIL), (b, IG.SECOND[0] + 0.05, -0.22), (a, IG.SECOND[0] + 0.05, -0.22)], dirty(L(IG.BASE), 0.35), 0.4)
    sash(F, a, b, IG.SECOND[0] + 0.04, IG.SECOND[1], -0.20)


def base_front():
    F = W_FACE
    st = base_stain(F)
    bays = [IG.BAYS_W[i] for i in (0, 1, 2, 6, 7, 8)]
    holes = []
    for u in bays:
        holes += [(u + s * WIN2 - 0.565, u + s * WIN2 + 0.565, IG.SECOND[0], IG.SECOND[1]) for s in (-1, 1)]
        holes.append((u - GR, u + GR, K(7), K(9)))
    holes.append((2.66, 3.79, IG.SECOND[0], IG.SECOND[1]))
    holes.append((3.02 - GR, 3.02 + GR, K(7), K(9)))
    shops = [(MID - IG.SHOP[1], MID - IG.SHOP[0]), (MID + IG.SHOP[0], MID + IG.SHOP[1]), IG.NORTH_SHOP]
    holes += [(a, b, 0.0, IG.SHOP_TOP) for a, b in shops]
    med = [MID - IG.PITCH, MID + IG.PITCH]
    holes += [(u - 0.525, u + 0.525, K(7), K(9)) for u in med]
    doors = [(MID - IG.SIDE_DOOR[1], MID - IG.SIDE_DOOR[0]), (MID + IG.SIDE_DOOR[0], MID + IG.SIDE_DOOR[1])]
    holes += [(a, b, 0.0, IG.SIDE_DOOR[2]) for a, b in doors]
    half = (IG.SIDE_DOOR[1] - IG.SIDE_DOOR[0]) / 2
    voids = [Void((a + b) / 2, lambda v: half + (v - K(4)) / (K(6) - K(4)) * 0.32, K(4), K(6)) for a, b in doors]
    sp = IG.ARCH_SPRING

    def great(v):
        if v < sp:
            return IG.MOULD_R
        return ARCH_A * math.sqrt(max(0.0, 1 - ((v - sp) / ARCH_B) ** 2))
    voids.append(Void(MID, great, 0.0, sp + ARCH_B))
    granite = (178, 168, 154)
    courses(F, 0.0, W, JB, holes, voids, 1.14, PILLOW, IG.BASE, st, ends=("c", "c"), shift=MID + 0.57, colours={0: granite})
    voussoirs(F, MID, sp, IG.MOULD_R, ellipse(ARCH_A, ARCH_B), 19, PILLOW, IG.BASE, st, inner="j")
    for a, b in doors:                                         # the doors' flat arches of five stones
        c = (a + b) / 2
        for i in range(5):
            x0, x1 = -half + 2 * half * i / 5, -half + 2 * half * (i + 1) / 5
            t = (half + 0.32) / half
            stone(F, [(c + x0, K(4)), (c + x1, K(4)), (c + x1 * t, K(6)), (c + x0 * t, K(6))], ["o", "j", "j", "j"], PILLOW, IG.BASE, st)
        side_door(F, a, b)
    for u in bays:
        for s in (-1, 1):
            base_window(F, u + s * WIN2, 0.565)
        grille(F, u)
    base_window(F, 3.225, 0.565)
    grille(F, 3.02)
    for u in med:
        medallion(F, u)
    # the arch's own mouldings, down to the plinth block
    trim = dirty(L(IG.TRIM), 0.10)
    o = IG.MOULD_R - IG.ARCH_R

    def wear(u, v):
        return 0.10 + 0.45 * streak(u * 2.2 + 17) * max(0.0, (v - sp) / 2.0)
    prof = [(0.0, -0.62), (0.0, -0.13), (0.03, -0.10)] + curve((0.03, -0.10), (0.20, -0.035), -0.30, 5) + [(0.20, 0.0)] + \
        curve((0.20, 0.0), (0.29, 0.02), 0.35, 4) + [(0.31, 0.045), (o - 0.02, 0.045), (o - 0.02, PIL), (o, PIL)]
    path_sweep(F, arch_path(MID, IG.ARCH_R, 0.0, sp, 32), prof, trim, wear=wear)
    cartouche(F, MID, 8.22, 1.34, 2.02)
    entrance(F)
    for s in (-1, 1):
        lantern(F, MID + s * 3.08, s)
        lantern(F, MID + s * 6.27, -s)
        carved(F, "INGRAHAM", MID + s * 3.06, 1.755, 0.088)
        carved(F, "BUILDING", MID + s * 3.06, 1.615, 0.088)
        for x in (3.28, 5.77):                                  # the flagpoles' iron sockets, their stays
            u = MID + s * x
            lathe_out(F, u, 8.42, [(0.10, 0.0), (0.115, 0.03), (0.085, 0.07), (0.05, 0.10), (0.0, 0.11)], (70, 46, 34))
            F.tube("Enamel", [(u, 8.32, 0.05), (u + 0.03 * s, 7.40, 0.045), (u + 0.10 * s, 6.55, 0.05)], 0.008, (120, 116, 110), 0.5, 4)
            F.bar("Enamel", u + 0.10 * s - 0.04, u + 0.10 * s + 0.04, 6.49, 6.57, 0.0, 0.06, IG.IRON, 0.5)
        F.bar("Bronze", MID + s * 6.18 - 0.42, MID + s * 6.18 + 0.42, 1.70, 1.78, 0.0, 0.02, (92, 76, 62), 0.5)
    # the fire department's connection by the north door
    u = MID - 6.2
    F.bar("Enamel", u - 0.2, u + 0.2, 1.10, 1.36, 0.0, 0.012, (196, 34, 30), 0.4)
    letters(F, "FDC", u, 1.175, 0.11, 0.016, (240, 238, 232), "Enamel", font="Helvetica.ttc")
    lathe_out(F, u + 0.05, 0.55, [(0.13, 0.0), (0.13, 0.03), (0.075, 0.05), (0.075, 0.14), (0.10, 0.15), (0.10, 0.21), (0.0, 0.21)], (170, 160, 140), "Bronze")
    F.bar("Enamel", MID + 3.75 - 1.1, MID + 3.75 - 0.96, 1.05, 1.19, 0.0, 0.02, (96, 96, 96), 0.4)
    shop_front(F, *shops[0], "bar")
    shop_front(F, *shops[1], "soon")
    shop_front(F, *shops[2], "small")


def base_south():
    F = S_FACE
    holes = []
    for u in IG.BAYS_S:
        holes += [(u + s * WIN2 - 0.565, u + s * WIN2 + 0.565, IG.SECOND[0], IG.SECOND[1]) for s in (-1, 1)]
        holes.append((u - GR, u + GR, K(7), K(9)))
        holes.append((u - IG.SHOP_S / 2, u + IG.SHOP_S / 2, 0.0, IG.SHOP_TOP))
    courses(F, 0.0, D, JB, holes, [], 1.2, PILLOW, IG.BASE, base_stain(F), shift=IG.BAYS_S[0], colours={0: (178, 168, 154)})
    for i, u in enumerate(IG.BAYS_S):
        for s in (-1, 1):
            base_window(F, u + s * WIN2, 0.565)
        grille(F, u)
        shop_front(F, u - IG.SHOP_S / 2, u + IG.SHOP_S / 2,
                   ("poster", "shutter", "palmas", "shutter", "cafe", "cafe", "dark", "poster")[i])


# --- Small iron, bronze and carving ---------------------------------------------------------------------------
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


def carved(F, s, uc, v, cap):
    """Letters cut into the stone: a dark cut, its lower lip catching the light."""
    letters(F, s, uc, v, cap, 0.012, (84, 74, 63), "Stucco", 0.1, wide=1.12)


def spiral(cx, cy, r, turns, start, n=16, hand=1):
    return [(cx + r * (1 - 0.86 * i / n) * math.cos(start + hand * 2 * PI * turns * i / n),
             cy + r * (1 - 0.86 * i / n) * math.sin(start + hand * 2 * PI * turns * i / n)) for i in range(n + 1)]


def grille(F, u):
    """A wrought-iron window grille: a studded frame standing off the wall, a lattice of
    quatrefoils, a crest of flowers and scrolls, three brackets. Behind it a small window."""
    reveal(F, u - GR, u + GR, K(7), K(9), PIL, -0.40, IG.BASE, 0.3)
    sash(F, u - GR, u + GR, K(7), K(9), -0.30, lit=RNG.random() < 0.2)
    z0, z1, h, out = 5.07, 6.69, 0.60, 0.33
    ir = tone(IG.IRON, 0.08)
    for a, b in ((-h, -h + 0.085), (h - 0.085, h)):
        F.bar("Enamel", u + a, u + b, z0, z1, out - 0.05, out, ir, 0.6, "FLRK")
        F.bar("Enamel", u + (a if a < 0 else b - 0.02), u + (a + 0.02 if a < 0 else b), z0, z1, 0.0, out - 0.05, ir, 0.6, "LR")
        for k in range(8):
            v = z0 + 0.16 + k * 0.185
            lathe_out(F, u + (a + b) / 2, v, [(0.017, out), (0.012, out + 0.012), (0, out + 0.015)], ir, seg=5)
    F.bar("Enamel", u - h, u + h, z0, z0 + 0.10, 0.02, out + 0.015, ir, 0.6)
    pr = [(out - 0.02, z1 - 0.20), (out, z1 - 0.20), (out, z1 - 0.13)] + curve((out, z1 - 0.13), (out + 0.07, z1 - 0.04), -0.35, 3) + [(out + 0.08, z1 - 0.04), (out + 0.08, z1), (0.0, z1)]
    sweep(F, pr, u - h, u + h, ir, "corner", "corner", step=0.7, kind="Enamel", alpha=0.6)
    for s, a in ((-1, u - h), (1, u + h)):                         # the cornice's returns
        F.poly("Enamel", [(a + s * 0.21, z1 - 0.04, 0.0), (a + s * 0.21, z1 - 0.04, out + 0.08), (a + s * 0.21, z1, out + 0.08), (a + s * 0.21, z1, 0.0)], ir, 0.6, want=(s, 0, 0))
    # the lattice
    gu0, gu1, gv0, gv1 = u - h + 0.085, u + h - 0.085, z0 + 0.10, z1 - 0.20
    nx, ny = 5, 7
    cw, ch = (gu1 - gu0) / nx, (gv1 - gv0) / ny
    K_ = 16
    for i in range(nx):
        for j in range(ny):
            cu, cv = gu0 + cw * (i + 0.5), gv0 + ch * (j + 0.5)
            ring = []
            for k in range(K_):                                  # each quatrefoil a bar with a raised arris
                t = 2 * PI * k / K_
                q = 0.45 + 0.10 * math.cos(4 * t)
                ring.append((cu + cw * q * math.cos(t), cv + ch * q * math.sin(t), math.cos(t), math.sin(t)))
            for k in range(K_):
                a, b = ring[k], ring[(k + 1) % K_]
                for o0, o1, e0, e1 in ((-0.019, 0.0, 0.0, 0.016), (0.0, 0.019, 0.016, 0.0)):
                    F.poly("Enamel", [(a[0] + a[2] * o0, a[1] + a[3] * o0, out - 0.04 + e0), (a[0] + a[2] * o1, a[1] + a[3] * o1, out - 0.04 + e1),
                                      (b[0] + b[2] * o1, b[1] + b[3] * o1, out - 0.04 + e1), (b[0] + b[2] * o0, b[1] + b[3] * o0, out - 0.04 + e0)], ir, 0.6)
    # the crest: a flowering stem between pairs of scrolls
    d = out - 0.02
    F.tube("Enamel", [(u, z1, d), (u, z1 + 0.50, d)], 0.012, ir, 0.6, 4)
    for s in (-1, 1):
        for y0, x1, y1 in ((0.06, 0.13, 0.22), (0.14, 0.12, 0.32), (0.26, 0.08, 0.42)):
            F.tube("Enamel", [(u, z1 + y0, d), (u + s * x1 * 0.6, z1 + y0 + 0.05, d), (u + s * x1, z1 + y1, d)], 0.008, ir, 0.6, 3)
            lathe_out(F, u + s * x1, z1 + y1, [(0.034, d - 0.01), (0.036, d + 0.01), (0.012, d + 0.02), (0, d + 0.025)], ir, seg=6)
        cx = u + s * 0.38
        F.tube("Enamel", [(cx, z1, d), (cx, z1 + 0.24, d)], [0.011, 0.004], ir, 0.6, 4)
        for q in (-1, 1):
            sc = spiral(cx + q * 0.085, z1 + 0.12, 0.075, 1.35, PI / 2 if q > 0 else PI / 2, 14, hand=-q)
            F.tube("Enamel", [(cx, z1 + 0.04, d)] + [(a, b, d) for a, b in sc], 0.008, ir, 0.6, 3)
    lathe_out(F, u, z1 + 0.52, [(0.038, d - 0.01), (0.04, d + 0.01), (0.012, d + 0.02), (0, d + 0.025)], ir, seg=6)
    for x in (-0.50, 0.0, 0.50):
        F.tube("Enamel", [(u + x, z0, out - 0.03), (u + x, z0 - 0.10, out - 0.05), (u + x, z0 - 0.19, 0.06), (u + x, z0 - 0.15, 0.0)], [0.022, 0.022, 0.018, 0.018], ir, 0.6, 5)
        F.bar("Enamel", u + x - 0.03, u + x + 0.03, z0 - 0.22, z0 - 0.05, 0.0, 0.03, ir, 0.6)


def lantern(F, u, s):
    """A wrought-iron lantern on its bracket: a tapering cage of frosted panes, a crown of
    fleurons, gilt roses, the scrolled arm and the gilt disc hanging from it."""
    ir, gi = IG.IRON_BLACK, IG.GILT
    cu, cd = u - s * 0.10, 0.62                     # the cage's centre: out from the wall, toward the door
    c = F.p(cu, 0, cd)
    z0, z1, r0, r1 = 3.36, 3.98, 0.140, 0.225
    n = 12
    glass = (214, 222, 214)
    for i in range(n):
        t0, t1 = 2 * PI * i / n, 2 * PI * (i + 1) / n
        p = [(c[0] + r * math.cos(t), c[1] + r * math.sin(t), z) for r, z, t in ((r0, z0, t0), (r0, z0, t1), (r1, z1, t1), (r1, z1, t0))]
        G.poly("Glass", p, glass, room(True, "dark"), want=(math.cos((t0 + t1) / 2), math.sin((t0 + t1) / 2), 0))
        if True:
            tube("Enamel", [(c[0] + (r0 + 0.008) * math.cos(t0), c[1] + (r0 + 0.008) * math.sin(t0), z0 - 0.02),
                            (c[0] + (r1 + 0.008) * math.cos(t0), c[1] + (r1 + 0.008) * math.sin(t0), z1 + 0.04)], 0.011, ir, 0.35, 4)
    for z, r in ((z0, r0 + 0.012), (z0 + 0.14, r0 + 0.028), (z1 - 0.11, r1 + 0.002), (z1, r1 + 0.014)):
        ring = [(c[0] + r * math.cos(2 * PI * i / 16), c[1] + r * math.sin(2 * PI * i / 16), z) for i in range(16)]
        tube("Enamel", ring, 0.016, ir, 0.35, 4, closed=True)
    for i in range(6):
        t = 2 * PI * i / 6
        ct, sn = math.cos(t), math.sin(t)
        R = r1 + 0.012
        # a tall fleuron over each rib, a small one between
        tube("Enamel", [(c[0] + R * ct, c[1] + R * sn, z1), (c[0] + (R + 0.02) * ct, c[1] + (R + 0.02) * sn, z1 + 0.12),
                        (c[0] + (R + 0.035) * ct, c[1] + (R + 0.035) * sn, z1 + 0.20), (c[0] + (R + 0.05) * ct, c[1] + (R + 0.05) * sn, z1 + 0.36)],
             [0.012, 0.012, 0.024, 0.002], ir, 0.35, 5)
        for q in (-1, 1):
            tx, ty = -sn * q, ct * q
            tube("Enamel", [(c[0] + (R + 0.02) * ct, c[1] + (R + 0.02) * sn, z1 + 0.09), (c[0] + (R + 0.03) * ct + 0.045 * tx, c[1] + (R + 0.03) * sn + 0.045 * ty, z1 + 0.15),
                            (c[0] + (R + 0.03) * ct + 0.025 * tx, c[1] + (R + 0.03) * sn + 0.025 * ty, z1 + 0.18)], 0.007, ir, 0.35, 3)
        t2 = t + PI / 6
        tube("Enamel", [(c[0] + R * math.cos(t2), c[1] + R * math.sin(t2), z1), (c[0] + (R + 0.02) * math.cos(t2), c[1] + (R + 0.02) * math.sin(t2), z1 + 0.11)], [0.02, 0.002], ir, 0.35, 4)
        for z, r in ((z1 + 0.01, R + 0.022), (z0 + 0.14, r0 + 0.05)):      # the roses
            o = np.array([ct, sn, 0.0])
            p = np.array([c[0], c[1], z]) + o * r
            tn = np.array([-sn, ct, 0.0])
            for k in range(5):
                a = 2 * PI * k / 5
                b = a + 2 * PI / 5
                pet = [p + o * 0.012, p + 0.034 * (math.cos(a) * tn + math.sin(a) * np.array([0, 0, 1])), p + 0.034 * (math.cos(b) * tn + math.sin(b) * np.array([0, 0, 1]))]
                G.poly("Bronze", pet, gi, 0.3, want=o)
        # the ribs drawn in under the cage
        tube("Enamel", [(c[0] + r0 * ct, c[1] + r0 * sn, z0), (c[0] + (r0 + 0.02) * ct, c[1] + (r0 + 0.02) * sn, z0 - 0.10),
                        (c[0] + 0.09 * ct, c[1] + 0.09 * sn, z0 - 0.16), (c[0] + 0.02 * ct, c[1] + 0.02 * sn, z0 - 0.10)], 0.010, ir, 0.35, 4)
    lathe("Enamel", c[:2], [(0.0, 3.08), (0.03, 3.10), (0.045, 3.14), (0.025, 3.18), (0.035, 3.24), (0.02, 3.30)], ir, 0.35, 8)
    # the arm, its strut and scrolls, the wall plate, the stay above
    F.tube("Enamel", [(cu, 3.09, cd), (cu + s * 0.03, 3.05, cd * 0.62), (u, 2.99, 0.03)], 0.017, ir, 0.35, 5)
    F.tube("Enamel", [(cu, 3.06, cd - 0.02), (u, 2.90, 0.30), (u, 2.72, 0.03)], 0.014, ir, 0.35, 5)
    F.tube("Enamel", [(u, 2.95 + b, 0.13 + a) for a, b in spiral(0, 0, 0.06, 1.3, 0.4)], 0.008, ir, 0.35, 4)
    F.tube("Enamel", [(u, 2.70 + b, 0.10 + a) for a, b in spiral(0, 0, 0.055, 1.3, 2.0)], 0.008, ir, 0.35, 4)
    F.bar("Enamel", u - 0.035, u + 0.035, 2.60, 3.12, 0.0, 0.03, ir, 0.35)
    for v in (2.60, 3.12):
        F.poly("Enamel", [(u - 0.06, v - 0.04, 0.032), (u + 0.06, v - 0.04, 0.032), (u + 0.06, v + 0.04, 0.032), (u - 0.06, v + 0.04, 0.032)], ir, 0.35)
    F.tube("Enamel", [(cu, 3.88, cd - 0.2), (u, 3.86, 0.22), (u, 3.90, 0.0)], 0.011, ir, 0.35, 4)
    F.bar("Enamel", u - 0.03, u + 0.03, 3.74, 3.96, 0.0, 0.02, ir, 0.35)
    F.tube("Enamel", [(cu, 3.07, cd), (cu, 3.05, cd + 0.09), (cu, 3.02, cd + 0.075)], 0.009, ir, 0.35, 4)
    # the gilt disc
    p = F.p(cu, 2.94, cd + 0.07)
    for sg in (1, -1):
        for i in range(12):
            a, b = 2 * PI * i / 12, 2 * PI * (i + 1) / 12
            q = [p + F.n * 0.012 * sg, p + 0.072 * (math.cos(a) * F.U + math.sin(a) * np.array([0, 0, 1])), p + 0.072 * (math.cos(b) * F.U + math.sin(b) * np.array([0, 0, 1]))]
            G.poly("Bronze", q, gi, 0.3, want=F.n * sg)
    tube("Enamel", [p + 0.076 * (math.cos(2 * PI * i / 14) * F.U + math.sin(2 * PI * i / 14) * np.array([0, 0, 1])) for i in range(14)], 0.009, ir, 0.35, 4, closed=True)


def bumps(X, Y, spots):
    H = np.zeros_like(X)
    for x, y, r, h in spots:
        q = 1 - ((X - x) ** 2 + (Y - y) ** 2) / r ** 2
        H = np.maximum(H, h * np.sqrt(np.clip(q, 0, None)))
    return H


def cartouche(F, uc, v0, w, h):
    """The egg-shaped shield over the arch: a plain boss in an egg-and-dart ring, a strapwork
    frame with volutes, and swags of fruit down its sides."""
    rnd = random.Random(5)

    def egg(X, Y, sx, sy, cy):
        """An egg, its point down: 1 on its edge."""
        x, y = (X - uc0) / sx, (Y - cy) / sy
        k = 1.0 + 0.30 * np.clip(-y, 0, 1.4) ** 2.0
        return np.sqrt((x * k) ** 2 + y ** 2)
    uc0 = w / 2

    def height(X, Y):
        X, Y = X * w, Y * h
        o = np.sqrt(((X - w / 2) / (w / 2)) ** 2 + ((Y - h / 2) / (h / 2)) ** 2)
        H = 0.13 + 0.05 * np.clip((o - 0.90) / 0.04, 0, 1) - 0.09 * np.clip((o - 0.97) / 0.03, 0, 1)      # the rim
        frame = egg(X, Y, 0.47, 0.70, h * 0.50)
        H = np.maximum(H, 0.13 + 0.075 * np.clip((1.0 - frame) / 0.10, 0, 1) * (o < 0.93))                 # the strapwork's shield
        ring = egg(X, Y, 0.355, 0.60, h * 0.485)
        t = np.arctan2(Y - h * 0.485, X - w / 2)
        eggs = 0.5 + 0.5 * np.cos(t * 44)
        H = np.where(ring < 1.0, 0.165 + 0.035 * eggs * np.clip((1 - ring) / 0.06, 0, 1), H)
        boss = egg(X, Y, 0.265, 0.48, h * 0.475)
        H = np.where(boss < 1.08, 0.165, H)
        H = np.where(boss < 1.0, 0.17 + 0.11 * np.sqrt(np.clip(1 - boss ** 2.2, 0, 1)), H)
        # the volutes at the head and shoulders
        for s in (-1, 1):
            for x, y, r, a in ((0.24, h - 0.20, 0.105, 0.06), (0.135, h - 0.45, 0.075, 0.055), (0.50, h * 0.655, 0.07, 0.045), (0.45, h * 0.27, 0.06, 0.04)):
                dx, dy = X - (w / 2 + s * x), Y - y
                rr = np.sqrt(dx ** 2 + dy ** 2)
                th = np.arctan2(dy, dx * s)
                sw = 0.5 + 0.5 * np.cos(2 * PI * rr / (r * 0.52) - th)
                H = np.where(rr < r, np.maximum(H, 0.185 + a * (0.35 + 0.65 * sw)), H)
        top = np.clip(1 - np.abs(X - w / 2) / 0.13, 0, 1) * np.clip(1 - np.abs(Y - (h - 0.42)) / 0.13, 0, 1)
        H = np.maximum(H, 0.14 + 0.13 * np.sqrt(top))
        spots = []
        for s in (-1, 1):
            for k in range(46):                                # the fruit, lying between the frame and the rim
                a = rnd.uniform(-1.28, 0.95)
                if 0.12 < a < 0.24 or -0.62 < a < -0.50:
                    continue
                q = rnd.uniform(0.80, 0.895)
                r = rnd.uniform(0.032, 0.056)
                spots.append((w / 2 + s * q * w / 2 * math.cos(a), h / 2 + q * h / 2 * math.sin(a), r, r * 0.9))
        for k in range(9):
            a = -PI / 2 + (k - 4) * 0.075
            spots.append((w / 2 + 0.86 * w / 2 * math.cos(a), h / 2 + 0.875 * h / 2 * math.sin(a), 0.045, 0.045))
        for k in range(7):                                     # the shell's flutes at the top
            a = PI / 2 + (k - 3) * 0.10
            spots.append((w / 2 + 0.84 * w / 2 * math.cos(a), h / 2 + 0.86 * h / 2 * math.sin(a), 0.05, 0.05))
        return np.maximum(H, np.where(bumps(X, Y, spots) > 0, 0.14 + bumps(X, Y, spots), 0))
    F.relief("Stone", uc - w / 2, v0, w, h, height, 84, 124, 0.0, dirty(L(IG.TRIM), 0.10),
             mask=lambda X, Y: ((X - 0.5) / 0.5) ** 2 + ((Y - 0.5) / 0.5) ** 2 < 0.985)
    n = 48                                                     # its edge, back to the wall
    pts = [(uc + 0.496 * w * math.cos(2 * PI * i / n), v0 + h / 2 + 0.496 * h * math.sin(2 * PI * i / n), math.cos(2 * PI * i / n), math.sin(2 * PI * i / n)) for i in range(n + 1)]
    path_sweep(F, pts, [(-0.03, 0.155), (0.0, 0.13), (0.008, 0.06), (0.0, -0.05)], dirty(L(IG.TRIM), 0.18))


def medallion(F, u):
    """The square panel either side of the arch: a plain disc in a wreath of acanthus."""
    v0, v1 = K(7), K(9)
    reveal(F, u - 0.525, u + 0.525, v0, v1, PIL, -0.075, IG.BASE)
    w, h = 1.05, v1 - v0

    def height(X, Y):
        x, y = (X - 0.5) * w, (Y - 0.5) * h
        r = np.sqrt(x ** 2 + y ** 2)
        t = np.arctan2(y, x)
        edge = np.minimum(np.minimum(X, 1 - X) * w, np.minimum(Y, 1 - Y) * h)
        H = np.where(edge < 0.07, 0.075, 0.0)
        H = np.maximum(H, np.where(edge < 0.10, 0.05 * np.clip((0.10 - edge) / 0.03, 0, 1), 0))
        rnd = random.Random(11)
        spots = []
        for _ in range(60):                                    # leaves and fruit, the same in every quarter
            a, q = rnd.uniform(0, PI / 2), rnd.uniform(0.31, 0.60)
            px, py, e = q * math.cos(a), q * math.sin(a) * 1.12, rnd.uniform(0.022, 0.055)
            if px > 0.40 or py > 0.48:
                continue
            spots += [(w / 2 + i * px, h / 2 + j * py, e, 0.5 * e + 0.03) for i in (-1, 1) for j in (-1, 1)]
        H = np.maximum(H, bumps(X * w, Y * h, spots))
        for i in (-1, 1):                                      # and a scroll in each corner
            for j in (-1, 1):
                dx, dy = x - i * 0.36, y - j * 0.43
                rr = np.sqrt(dx ** 2 + dy ** 2)
                H = np.where(rr < 0.085, 0.045 + 0.028 * np.cos(2 * PI * rr / 0.045 - np.arctan2(dy * j, dx * i)), H)
        H = np.where(r < 0.285, 0.06, H)
        H = np.where(r < 0.27, 0.050 + 0.014 * np.exp(-((r - 0.215) / 0.016) ** 2) + 0.012 * np.clip((0.125 - r) / 0.02, 0, 1), H)
        return H
    F.relief("Stone", u - 0.525, v0, w, h, height, 58, 66, -0.075, dirty(L(IG.BASE), 0.06))


# --- Doors, the canopy, the lobby ------------------------------------------------------------------------------
DARKGLASS = (150, 168, 176)


def door(F, u0, u1, v1, d, cols=3, rows=5, brass=IG.BRASS, hand=1, glass=True):
    """A brass door with small panes, a kick plate and a pull."""
    c = tone(brass, 0.06)
    st = 0.115
    F.bar("Bronze", u0, u0 + st, 0.03, v1, d - 0.045, d, c, 0.3, "FR")
    F.bar("Bronze", u1 - st, u1, 0.03, v1, d - 0.045, d, c, 0.3, "FL")
    F.bar("Bronze", u0 + st, u1 - st, 0.03, 0.34, d - 0.045, d, c, 0.3, "FT")
    F.bar("Bronze", u0 + st, u1 - st, v1 - 0.13, v1, d - 0.045, d, c, 0.3, "FB")
    F.bar("Bronze", u0 + st + 0.03, u1 - st - 0.03, 0.08, 0.29, d, d + 0.006, tone(brass, 0.04) * 0.86, 0.3)
    a0, a1, b0, b1 = u0 + st, u1 - st, 0.34, v1 - 0.13
    for i in range(1, cols):
        x = a0 + (a1 - a0) * i / cols
        F.bar("Bronze", x - 0.011, x + 0.011, b0, b1, d - 0.035, d - 0.008, c, 0.3, "FLR")
    for j in range(1, rows):
        y = b0 + (b1 - b0) * j / rows
        F.bar("Bronze", a0, a1, y - 0.011, y + 0.011, d - 0.035, d - 0.010, c, 0.3, "FTB")
    if glass:
        F.flat("Glass", a0, a1, b0, b1, d - 0.03, DARKGLASS, room(False, "dark"))
    x = (u1 - st * 0.5) if hand > 0 else (u0 + st * 0.5)
    F.tube("Bronze", [(x, 0.95, d), (x, 0.97, d + 0.055), (x, 1.32, d + 0.055), (x, 1.34, d)], 0.013, c, 0.3, 5)


def side_door(F, a, b):
    """The small doors either side of the arch: a brass leaf in a black bronze frame."""
    z = IG.SIDE_DOOR[2]
    reveal(F, a, b, 0.0, z, PIL, -0.62, IG.BASE, 0.16, "LRT")
    d = -0.50
    bk = (30, 28, 26)
    F.bar("Enamel", a, b, 2.42, 2.54, d - 0.05, d + 0.05, bk, 0.35)
    for k in range(2):
        F.bar("Bronze", a, b, 2.44 + 0.045 * k, 2.465 + 0.045 * k, d + 0.05, d + 0.07, IG.GILT, 0.3)
    F.flat("Glass", a, b, 2.54, z - 0.08, d - 0.02, DARKGLASS, room(False, "dark"))
    F.bar("Bronze", a, b, z - 0.08, z - 0.03, d, d + 0.04, IG.GILT, 0.3)
    F.bar("Enamel", a, b, z - 0.03, z, d - 0.02, d + 0.05, bk, 0.35)
    m = (a + b) / 2 - 0.05
    for x0, x1 in ((a, m - 0.44), (m + 0.44, b)):
        F.bar("Enamel", x0, x0 + 0.05, 0, 2.42, d - 0.05, d + 0.02, bk, 0.35)
        F.bar("Enamel", x1 - 0.05, x1, 0, 2.42, d - 0.05, d + 0.02, bk, 0.35)
        F.flat("Glass", x0, x1, 0.0, 2.42, d - 0.03, DARKGLASS, room(False, "dark"))
    door(F, m - 0.39, m + 0.39, 2.38, d)
    F.flat("Stone", a, b, 0, 0.03, PIL, (150, 142, 130), 0.3)
    F.poly("Stone", [(a, 0.03, PIL), (b, 0.03, PIL), (b, 0.03, d), (a, 0.03, d)], (150, 142, 130), 0.3)


CAN_A, CAN_C, CAN_P, CAN_Z = 2.02, 2.36, 2.00, 2.84     # the canopy: half width, height, how far out, its hem


def canopy(F):
    """The green canvas dome over the doors, its scalloped valance, and the gilt badge."""
    g = L(IG.GREEN)
    na, nb = 40, 14

    def at(i, j, off=0.0):
        a, b = PI * i / na, PI / 2 * j / nb
        n = np.array([-math.cos(a) * math.cos(b) / CAN_A, math.sin(b) / CAN_C, math.sin(a) * math.cos(b) / CAN_P])
        n /= np.linalg.norm(n)
        return (MID - CAN_A * math.cos(a) * math.cos(b) + n[0] * off, CAN_Z + CAN_C * math.sin(b) + n[1] * off, 0.03 + CAN_P * math.sin(a) * math.cos(b) + n[2] * off), tuple(n)

    def tint(i, j):
        seam = 1.0 - 0.16 * math.exp(-((((i / na * 6) + 0.5) % 1 - 0.5) / 0.035) ** 2)
        return dirty(g * seam, 0.10 * vn(i * 0.8 + j * 0.6) + 0.10 * (j / nb) ** 2, (150, 150, 130))
    for i in range(na):
        for j in range(nb):
            ix = ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))
            q, n = zip(*[at(*k) for k in ix])
            if j == nb - 1:
                q, n, ix = q[:3], n[:3], ix[:3]
            F.poly("Fabric", q, [tint(*k) for k in ix], 0.2, normals=n, want=n[0])
            q2, _ = zip(*[at(*k, -0.012) for k in ix])
            F.poly("Fabric", q2, [tint(*k) * 0.55 for k in ix], 0.2, normals=[tuple(-x for x in v) for v in n], want=tuple(-x for x in n[0]))
    # the valance, scalloped
    m = 84
    for i in range(m):
        q, n = [], None
        for k in (i, i + 1):
            a = PI * k / m
            q.append((MID - CAN_A * math.cos(a), 0.03 + CAN_P * math.sin(a), a))
        drop = [0.20 + 0.055 * abs(math.sin(k * PI / 6)) for k in (i, i + 1)]
        for s in (1, -1):
            off = 0.006 * s
            a = PI * (i + 0.5) / m
            nn = (-math.cos(a) * s, 0, math.sin(a) * s)
            F.poly("Fabric", [(q[0][0], CAN_Z - drop[0], q[0][1] + off), (q[1][0], CAN_Z - drop[1], q[1][1] + off), (q[1][0], CAN_Z, q[1][1] + off), (q[0][0], CAN_Z, q[0][1] + off)],
                   g * (0.92 if s > 0 else 0.5), 0.2, want=nn)
    F.tube("Fabric", [(MID - CAN_A * math.cos(PI * k / 40), CAN_Z, 0.035 + CAN_P * math.sin(PI * k / 40)) for k in range(41)], 0.012, g * 0.7, 0.2, 4)
    for a in (0.0, 0.25, 0.5, 0.75, 1.0):                      # the frame beneath
        F.tube("Enamel", [(MID - CAN_A * 0.985 * math.cos(PI * a) * math.cos(b), CAN_Z + CAN_C * 0.985 * math.sin(b), 0.02 + CAN_P * 0.985 * math.sin(PI * a) * math.cos(b)) for b in np.linspace(0, PI / 2, 9)], 0.014, (150, 150, 146), 0.5, 4)
    F.tube("Enamel", [(MID - CAN_A * 0.985 * math.cos(PI * k / 24), CAN_Z + 0.01, 0.02 + CAN_P * 0.985 * math.sin(PI * k / 24)) for k in range(25)], 0.014, (150, 150, 146), 0.5, 4)

    # the badge: the initials between palms over the water, in a shaped frame
    def on(u, v):
        q = 1 - ((u - MID) / CAN_A) ** 2 - ((v - CAN_Z) / CAN_C) ** 2
        return 0.03 + CAN_P * math.sqrt(max(0.0, q)) + 0.012
    gold = (214, 168, 74)
    cx, z0 = MID, CAN_Z + 0.42
    P = lambda x, y: (cx + x, z0 + y, on(cx + x, z0 + y))  # noqa: E731
    out = [(-0.36, 0.0), (-0.36, 0.92), (-0.30, 1.02), (-0.20, 1.06), (-0.13, 1.16), (0, 1.20), (0.13, 1.16), (0.20, 1.06), (0.30, 1.02), (0.36, 0.92), (0.36, 0.0), (0.22, -0.02), (0.12, -0.08), (-0.12, -0.08), (-0.22, -0.02)]
    for k, r in ((1.0, 0.013), (0.90, 0.007)):
        ring = []
        for a, b in zip(out, out[1:] + out[:1]):
            for t in (0.0, 0.33, 0.66):
                ring.append(P((a[0] + (b[0] - a[0]) * t) * k, 0.54 + (a[1] + (b[1] - a[1]) * t - 0.54) * k))
        F.tube("Bronze", ring, r, gold, 0.3, 4, closed=True)
    dd = lambda a, b: on(a, b) + 0.004  # noqa: E731
    letters(F, "I", cx - 0.12, z0 + 0.42, 0.42, dd, gold, "Bronze", 0.3)
    letters(F, "B", cx + 0.08, z0 + 0.18, 0.48, dd, gold, "Bronze", 0.3)
    for x, y, s in ((-0.17, 0.92, 0.13), (0.13, 0.96, 0.16)):
        F.tube("Bronze", [P(x * 0.8, y - 0.26), P(x, y)], 0.008, gold, 0.3, 3)
        for a in np.linspace(-0.5, PI + 0.5, 8):
            F.tube("Bronze", [P(x, y), P(x + s * 0.55 * math.cos(a), y + s * 0.5 * math.sin(a) + 0.02), P(x + s * math.cos(a), y + s * 0.6 * math.sin(a) - 0.035)], [0.008, 0.007, 0.002], gold, 0.3, 3)
    for k in range(3):
        F.tube("Bronze", [P(x, 0.24 - 0.03 * k + 0.008 * math.sin(x * 40 + k)) for x in np.linspace(-0.28, 0.28 - 0.2 * (k % 2), 12)], 0.005, gold, 0.3, 3)
    for k in range(15):
        x = -0.27 + 0.54 * k / 14
        F.tube("Bronze", [P(x, 0.0), P(x + 0.02 * math.sin(k * 2.1), 0.13 + 0.03 * math.sin(k * 1.7))], [0.008, 0.002], gold, 0.3, 3)


def entrance(F):
    """Under the great arch: brass doors, a bronze cornice, the glazed screen with its gilt
    colonnettes, the name in gilt, the lunette, and the lobby behind."""
    d = -0.50
    bk, r, sp = (28, 26, 24), IG.ARCH_R, IG.ARCH_SPRING
    # the doors: a pair in the middle, one either side
    xs = (-1.66, -0.86, 0.0, 0.86, 1.66)
    for i in range(4):
        door(F, MID + xs[i] + 0.04, MID + xs[i + 1] - 0.04, 2.40, d, cols=3 if i in (0, 3) else 2, rows=5, hand=1 if i in (0, 1) else -1, glass=False)
    for x in xs:
        F.bar("Enamel", MID + x - (0.06 if abs(x) > 1 else 0.045), MID + x + (0.06 if abs(x) > 1 else 0.045), 0.0, 2.46, d - 0.10, d - 0.02, bk, 0.35, "FLR")
    F.bar("Bronze", MID - r, MID + r, 0.0, 0.03, d - 0.3, 0.0, (150, 120, 76), 0.4, "FT")
    corn = [(d - 0.05, 2.42), (d + 0.02, 2.42), (d + 0.02, 2.50), (d + 0.05, 2.52), (d + 0.05, 2.58)] + curve((d + 0.05, 2.58), (d + 0.14, 2.68), -0.3, 4) + [(d + 0.15, 2.69), (d + 0.15, 2.74), (d - 0.05, 2.76)]
    sweep(F, corn, MID - r, MID + r, (110, 84, 48), "flat", "flat", step=1.2, kind="Bronze", alpha=0.35)
    dentils(F, MID - r, MID + r, 2.525, 2.575, d + 0.05, d + 0.07, 0.07, 0.038, IG.GILT, "Bronze")
    # the screen over them: four colonnettes, small panes left open to the lobby
    for x in (-1.62, -0.82, 0.82, 1.62):
        lathe("Bronze", F.p(MID + x, 0, d + 0.02)[:2], [(0.05, 2.76), (0.05, 2.84), (0.035, 2.86), (0.03, 2.95), (0.03, 3.6), (0.04, 3.63), (0.03, 3.66), (0.026, 4.55), (0.04, 4.6), (0.03, 4.63), (0.055, 4.74), (0.055, 4.80)], IG.GILT, 0.3, 8)
        F.bar("Enamel", MID + x - 0.05, MID + x + 0.05, 2.76, 4.83, d - 0.06, d - 0.02, bk, 0.35, "FLR")
    for x in (-1.22, -0.41, 0.0, 0.41, 1.22):
        F.bar("Enamel", MID + x - 0.013, MID + x + 0.013, 2.76, 4.83, d - 0.05, d - 0.02, bk, 0.35, "FLR")
    for v in (3.27, 3.78, 4.29):
        F.bar("Enamel", MID - r, MID + r, v - (0.035 if v == 3.78 else 0.013), v + (0.035 if v == 3.78 else 0.013), d - 0.05, d - 0.02, bk, 0.35, "FTB")
    F.bar("Bronze", MID - r, MID + r, 4.80, 4.86, d - 0.05, d + 0.05, IG.GILT, 0.3)
    F.bar("Enamel", MID - r, MID + r, 4.86, 5.52, d - 0.08, d + 0.02, bk, 0.4)
    F.bar("Bronze", MID - r + 0.08, MID + r - 0.08, 4.96, 4.98, d + 0.02, d + 0.03, (120, 92, 48), 0.3)
    F.bar("Bronze", MID - r + 0.08, MID + r - 0.08, 5.42, 5.44, d + 0.02, d + 0.03, (120, 92, 48), 0.3)
    letters(F, "INGRAHAM BUILDING", MID, 5.09, 0.225, d + 0.026, (222, 186, 110), "Bronze", 0.3, wide=2.84 / (0.225 * text_shape("INGRAHAM BUILDING", "Times New Roman.ttf")[1]))
    F.bar("Enamel", MID - r, MID + r, 5.52, 5.60, d - 0.08, d + 0.05, bk, 0.4)
    # the lunette
    ro = r - 0.02
    path_sweep(F, arch_path(MID, r, 0, sp, 28, legs=False), [(-0.09, d - 0.06), (-0.09, d), (0.0, d)], (28, 26, 24), "Enamel", 0.35)

    def upto(x):
        return sp + math.sqrt(max(0.0, ro ** 2 - x ** 2))
    for x, t in ((-0.86, 0.032), (0.86, 0.032), (-0.43, 0.013), (0.0, 0.013), (0.43, 0.013), (-1.28, 0.013), (1.28, 0.013)):
        F.bar("Enamel", MID + x - t, MID + x + t, 5.60, upto(x), d - 0.05, d - 0.01, bk, 0.35, "FLR")
    for v in (6.08, 6.56, 7.04):
        x = math.sqrt(max(0.0, ro ** 2 - (v - sp) ** 2)) if v > sp else ro
        F.bar("Enamel", MID - x, MID + x, v - 0.013, v + 0.013, d - 0.05, d - 0.01, bk, 0.35, "FTB")
    for s in (-1, 1):
        F.bar("Enamel", MID + s * r - (0.09 if s > 0 else 0), MID + s * r + (0.09 if s < 0 else 0), 0.0, sp, d - 0.08, d - 0.01, bk, 0.35, "FLR")
    canopy(F)
    lobby(F)


def lobby(F):
    """The lobby seen through the doors: marble floor, stone walls with Tuscan pilasters, the
    painted and gilt coffered vault, bronze lanterns, the lift doors at the end."""
    d0, d1, hw = -0.62, -13.0, 2.45
    wall, sp = (206, 178, 138), 4.05
    F.poly("Stone", [(MID - hw, 0.03, d0), (MID + hw, 0.03, d0), (MID + hw, 0.03, d1), (MID - hw, 0.03, d1)], (186, 172, 150), 0.1)
    for k in range(9):                                          # dark marble bands and squares
        a = d0 - 0.6 - k * 1.38
        F.poly("Stone", [(MID - hw, 0.034, a), (MID + hw, 0.034, a), (MID + hw, 0.034, a - 0.16), (MID - hw, 0.034, a - 0.16)], (72, 58, 48), 0.1)
        F.poly("Stone", [(MID, 0.034, a - 0.4), (MID + 0.36, 0.034, a - 0.77), (MID, 0.034, a - 1.14), (MID - 0.36, 0.034, a - 0.77)], (116, 52, 40), 0.1, want=(0, 1, 0))
    for s in (-1, 1):
        x = MID + s * hw
        F.poly("Stone", [(x, 0.03, d0), (x, 0.03, d1), (x, sp, d1), (x, sp, d0)], wall, 0.12, want=(-s, 0, 0))
        for k in range(8):                                      # the engaged columns
            c = F.p(x - s * 0.05, 0, d0 - 0.75 - k * 1.55)
            lathe("Stone", c[:2], [(0.21, 0.03), (0.21, 0.16), (0.17, 0.2), (0.155, 0.3), (0.15, 1.6), (0.13, 3.35), (0.15, 3.38), (0.135, 3.42), (0.19, 3.5), (0.2, 3.58)], (222, 200, 162), 0.1, 10)
        F.poly("Stone", [(x - s * 0.20, 3.58, d0), (x - s * 0.20, 3.58, d1), (x - s * 0.20, 3.92, d1), (x - s * 0.20, 3.92, d0)], (214, 190, 150), 0.1, want=(-s, 0, 0))
        F.poly("Stone", [(x, 3.58, d0), (x, 3.58, d1), (x - s * 0.20, 3.58, d1), (x - s * 0.20, 3.58, d0)], (170, 146, 110), 0.1, want=(0, -1, 0))
        F.poly("Bronze", [(x - s * 0.24, 3.92, d0), (x - s * 0.24, 3.92, d1), (x - s * 0.24, 4.05, d1), (x - s * 0.24, 4.05, d0)], IG.GILT, 0.3, want=(-s, 0, 0))
    # the vault: coffers in blue, red and green between gilt ribs, over a shallow curve
    hv, rise, n, m = hw - 0.24, 3.2, 9, 15
    ang = lambda i: PI * i / n  # noqa: E731
    V = lambda i, k, o=0.0: (MID + (hv - o) * math.cos(ang(i)), 4.05 + (rise - o) * math.sin(ang(i)), d0 + (d1 - d0) * k / m)  # noqa: E731
    hues = [(38, 58, 96), (112, 40, 34), (40, 84, 74)]
    for i in range(n):
        w = (-math.cos(ang(i + 0.5)), -math.sin(ang(i + 0.5)), 0)
        for k in range(m):
            h = hues[(i * 2 + k) % 3]
            F.poly("Stucco", [V(i, k), V(i, k + 1), V(i + 1, k + 1), V(i + 1, k)], h, 0.1, want=w)
            q = [V(i + a, k + b, 0.03) for a, b in ((0.30, 0.3), (0.30, 0.7), (0.70, 0.7), (0.70, 0.3))]
            F.poly("Bronze", q, (134, 98, 48), 0.3, want=w)
    for i in range(n + 1):
        F.tube("Bronze", [V(i, k, 0.02) for k in (0, m)], 0.045, (128, 94, 48), 0.3, 4)
    for k in range(m + 1):
        F.tube("Bronze", [V(i, k, 0.02) for i in range(n + 1)], 0.045, (128, 94, 48), 0.3, 4)
    B = Face(F.p(0, 0, d1), (F.U[0], F.U[1]))
    B.shape("Stone", [[(MID - hw, 0.03), (MID + hw, 0.03), (MID + hw, 4.05)] + [(MID + hv * math.cos(ang(i)), 4.05 + rise * math.sin(ang(i))) for i in range(n + 1)] + [(MID - hw, 4.05)]], 0.0, wall, 0.12)
    for s in (-1, 1):                                           # the lifts
        B.bar("Bronze", MID + s * 1.15 - 0.72, MID + s * 1.15 + 0.72, 0.03, 2.62, 0.0, 0.06, (120, 92, 52), 0.3)
        for q in (-1, 1):
            B.bar("Bronze", MID + s * 1.15 + q * 0.29 - 0.27, MID + s * 1.15 + q * 0.29 + 0.27, 0.1, 2.4, 0.06, 0.08, (176, 134, 72), 0.3)
    for y in (3.2, 7.4, 11.4):                                  # the hanging lanterns
        c = F.p(MID, 0, -y)
        lathe("Glass", c[:2], [(0.10, 4.42), (0.19, 4.5), (0.21, 4.95), (0.12, 5.05)], (255, 226, 178), room(True, "curtain"), 8)
        for z, r in ((4.42, 0.11), (4.5, 0.205), (4.95, 0.225), (5.05, 0.13)):
            tube("Bronze", [(c[0] + r * math.cos(2 * PI * i / 10), c[1] + r * math.sin(2 * PI * i / 10), z) for i in range(10)], 0.016, IG.GILT, 0.3, 4, closed=True)
        tube("Bronze", [(c[0], c[1], 5.05), (c[0], c[1], 7.1)], 0.015, IG.GILT, 0.3, 4)


# --- The shops --------------------------------------------------------------------------------------------------
def marble(F, a, b, v0, v1, d):
    """Verde antique: dark green slabs crossed by pale veins."""
    n = max(1, round((b - a) / 1.3))
    for i in range(n):
        x0, x1 = a + (b - a) * i / n + 0.006, a + (b - a) * (i + 1) / n - 0.006
        F.flat("Enamel", x0, x1, v0, v1, d, tone(IG.MARBLE, 0.18), 0.28)
        for k in range(8):
            x, y = RNG.uniform(x0 + 0.05, x1 - 0.2), RNG.uniform(v0, v0 + 0.1)
            pts = [(x, y)]
            sl = RNG.uniform(-0.5, 0.9)
            while pts[-1][1] < v1 - 0.06 and x0 + 0.03 < pts[-1][0] < x1 - 0.12:
                q = pts[-1]
                pts.append((q[0] + sl * 0.07 + RNG.uniform(-0.05, 0.05), q[1] + 0.07))
            w = RNG.uniform(0.003, 0.011)
            c = L((150, 160, 140)) * RNG.uniform(0.35, 1.0)
            for p, q in zip(pts[:-1], pts[1:]):
                F.poly("Enamel", [(p[0], p[1], d + 0.002), (p[0] + w, p[1], d + 0.002), (q[0] + w, q[1], d + 0.002), (q[0], q[1], d + 0.002)], c, 0.28)
    F.flat("Enamel", a, b, v0, v1, d - 0.004, (16, 18, 17), 0.4)


def studs(F, a, b, v, d, pitch=0.115, colour=(96, 78, 54)):
    n = max(1, round((b - a) / pitch))
    for i in range(n):
        u = a + (b - a) * (i + 0.5) / n
        s = 0.019
        tip = (u, v, d + 0.017)
        c = [(u - s, v - s, d), (u + s, v - s, d), (u + s, v + s, d), (u - s, v + s, d)]
        for k in range(4):
            F.poly("Bronze", [c[k], c[(k + 1) % 4], tip], colour, 0.35)


def awning(F, a, b, v1=3.93, drop=0.80, out=1.10, wear=0.1):
    """A quarter-round canvas awning with closed ends and a scalloped valance."""
    g = L(IG.GREEN)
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


def shutter(F, a, b, v0, v1, d, colour=(58, 56, 54)):
    n = round((v1 - v0) / 0.085)
    c = L(colour)
    for i in range(n):
        z0, z1 = v0 + (v1 - v0) * i / n, v0 + (v1 - v0) * (i + 1) / n
        k = 1 + 0.12 * (vn(i * 1.7 + a) - 0.5)
        F.poly("Enamel", [(a, z0, d), (b, z0, d), (b, z0 + 0.055, d + 0.022), (a, z0 + 0.055, d + 0.022)], c * k, 0.55)
        F.poly("Enamel", [(a, z0 + 0.055, d + 0.022), (b, z0 + 0.055, d + 0.022), (b, z1, d), (a, z1, d)], c * k * 0.8, 0.55)


def shop_window(F, a, b, v0, v1, d, lit=False, style="dark", bars=1, colour=IG.BRONZE):
    F.bar("Bronze", a, b, v0, v0 + 0.06, d - 0.03, d + 0.03, colour, 0.4, "FT")
    F.bar("Bronze", a, b, v1 - 0.06, v1, d - 0.03, d + 0.03, colour, 0.4, "FB")
    for i in range(bars + 1):
        x = a + (b - a) * i / bars
        F.bar("Bronze", max(a, x - 0.03), min(b, x + 0.03), v0, v1, d - 0.03, d + 0.035, colour, 0.4, "FLR")
        if i < bars:
            pane(F, [[(x, v0), (x + (b - a) / bars, v0), (x + (b - a) / bars, v1), (x, v1)]], d - 0.015, room(lit, style))


def poster(F, a, b, v0, v1, d, seed):
    """The wrapped shop windows: near-black panels with burnt-orange half discs and small type."""
    F.flat("Enamel", a, b, v0, v1, d, (34, 27, 25), 0.4)
    q = random.Random(seed)
    w, h = b - a, v1 - v0
    r = min(w * 0.22, 0.30)
    for i in range(2):
        for j in range(3):
            cu, cv = a + w * (0.30 + 0.42 * i), v0 + h * (0.16 + 0.27 * j)
            t0 = q.choice((0, PI / 2, PI, 3 * PI / 2))
            c = q.choice(((206, 92, 48), (170, 70, 40), (222, 128, 78), (92, 52, 40)))
            for k in range(10):
                x, y = t0 + PI * k / 10, t0 + PI * (k + 1) / 10
                F.poly("Enamel", [(cu, cv, d + 0.003), (cu + r * math.cos(x), cv + r * math.sin(x), d + 0.003), (cu + r * math.cos(y), cv + r * math.sin(y), d + 0.003)], c, 0.4)
    letters(F, "PRIME RETAIL", (a + b) / 2, v1 - 0.22, 0.075, d + 0.004, (236, 214, 196), "Enamel", 0.4, font="Helvetica.ttc")
    letters(F, "FOR LEASE", (a + b) / 2, v1 - 0.34, 0.075, d + 0.004, (236, 214, 196), "Enamel", 0.4, font="Helvetica.ttc")


def shop_front(F, a, b, what):
    """A storefront: studded bronze frame and cornice, the verde fascia, the awning, and what
    stands in it today."""
    top = IG.SHOP_TOP
    br = tone(IG.BRONZE, 0.05)
    d = -0.30
    reveal(F, a, b, 0.0, top, PIL, d - 0.05, IG.BASE, 0.3, "LR")
    e = 0.16
    corn = [(0.0, 4.40), (0.035, 4.40), (0.035, 4.47), (0.055, 4.48), (0.055, 4.545)] + curve((0.055, 4.545), (0.15, 4.65), -0.32, 4) + [(0.165, 4.655), (0.165, top), (-0.06, top + 0.012)]
    sweep(F, corn, a - 0.03, b + 0.03, br, "corner", "corner", step=1.5, kind="Bronze", alpha=0.4)
    dentils(F, a - 0.03, b + 0.03, 4.485, 4.54, 0.055, 0.08, 0.075, 0.042, (70, 60, 46), "Bronze")
    studs(F, a, b, 4.435, 0.035)
    marble(F, a + e, b - e, 3.97, 4.40, 0.0)
    F.bar("Bronze", a, b, 3.91, 3.97, -0.06, 0.035, br, 0.4)
    studs(F, a, b, 3.94, 0.035)
    for x0, x1 in ((a, a + e), (b - e, b)):                      # the frame's posts
        F.bar("Bronze", x0, x1, 0.0, 4.40, d, 0.025, br, 0.4, "FLR")
        F.bar("Bronze", x0 + 0.045, x1 - 0.045, 0.35, 3.85, 0.025, 0.034, br * 0.8, 0.4)
        for k in range(34):
            v = 0.2 + k * 0.122
            for x in (x0 + 0.022, x1 - 0.022):
                lathe_out(F, x, v, [(0.012, 0.025), (0.0, 0.036)], (120, 96, 62), "Bronze", 4, 0.35)
    F.flat("Bronze", a, b, 3.30, 3.91, d, br * 0.6, 0.45)          # the panel the awning hides
    F.poly("Bronze", [(a, 3.91, d), (a, 3.91, -0.06), (b, 3.91, -0.06), (b, 3.91, d)], br * 0.5, 0.4, want=(0, -1, 0))
    i0, i1, h = a + e, b - e, 3.30
    aw = [a - 0.08, b + 0.08]
    g = (150, 140, 128)
    if what in ("bar", "soon", "poster", "small"):                # a granite stall-riser
        lo = 0.62
    else:
        lo = 0.0
    if what == "bar":
        # an evening place, shut by day: a dark screen of narrow panes, the roller shutter, its door
        m = i0 + 8.2
        F.bar("Stone", i0, m, 0.0, lo, d - 0.1, d + 0.10, (108, 100, 92), 0.3, "FT")
        shop_window(F, i0, m, lo, h, d, False, "dark", 7)
        for k in range(7):
            x = i0 + (m - i0) * (k + 0.5) / 7
            F.bar("Bronze", x - 0.012, x + 0.012, lo, h, d - 0.01, d + 0.02, br, 0.4, "FLR")
        F.bar("Bronze", i0, m, 2.50, 2.56, d, d + 0.03, br, 0.4)
        shutter(F, m + 0.1, i1, 0.0, h - 0.32, d + 0.02, (44, 44, 45))
        F.bar("Enamel", m + 0.05, i1, h - 0.34, h, d - 0.05, d + 0.16, (40, 40, 42), 0.5)
        F.bar("Enamel", m - 0.02, m + 0.1, 0, h, d - 0.02, d + 0.08, (36, 36, 38), 0.5)
        F.bar("Enamel", i1 - 1.05, i1 - 0.35, 2.32, 2.66, 0.72, 0.75, (238, 234, 226), 0.4, "FKLRTB")
        for s in (1, -1):
            B = Face(F.p(i1 - 0.70, 0, 0.752 if s > 0 else 0.718), (F.U[0] * s, F.U[1] * s))
            letters(B, "RIGHT HAND", 0.0, 2.46, 0.062, 0.002, (190, 30, 30), "Enamel", 0.4, font="Times New Roman Bold Italic.ttf")
    elif what == "soon":
        # being fitted out: cream boards between the bronze mullions, the new cafe's name, a door
        F.bar("Stone", i0, i1, 0.0, lo, d - 0.1, d + 0.10, g, 0.3, "FT")
        n, w = 7, (i1 - i0) / 7
        for k in range(n):
            x0, x1 = i0 + w * k, i0 + w * (k + 1)
            if k == 1:
                shop_window(F, x0, x1, 2.52, h, d, False, "dark", 1)
                F.bar("Bronze", x0, x1, 0.0, 0.04, d - 0.1, d + 0.12, br, 0.4)
                pane(F, [[(x0 + 0.1, 0.1), (x1 - 0.1, 0.1), (x1 - 0.1, 2.44), (x0 + 0.1, 2.44)]], d + 0.09, room(False, "dark"))
                for y0, y1 in ((x0, x0 + 0.14), (x1 - 0.14, x1)):
                    F.bar("Bronze", y0, y1, 0.0, 2.52, d, d + 0.13, br, 0.4)
                F.bar("Bronze", x0, x1, 2.42, 2.52, d, d + 0.13, br, 0.4)
                F.bar("Bronze", x0 + 0.14, x1 - 0.14, 0.04, 0.30, d, d + 0.12, br, 0.4)
                F.tube("Bronze", [(x1 - 0.22, 0.9, d + 0.09), (x1 - 0.22, 0.92, d + 0.15), (x1 - 0.22, 1.4, d + 0.15), (x1 - 0.22, 1.42, d + 0.09)], 0.014, IG.BRASS, 0.3, 5)
                continue
            F.flat("Stucco", x0 + 0.03, x1 - 0.03, lo + 0.06, h, d, tone(IG.BOARD, 0.02), 0.08)
            for x in (x0, x1):
                F.bar("Bronze", x - 0.03, x + 0.03, lo, h, d, d + 0.05, br, 0.4, "FLR")
        F.bar("Bronze", i0, i0 + w, lo, lo + 0.06, d, d + 0.05, br, 0.4, "FT")
        F.bar("Bronze", i0 + 2 * w, i1, lo, lo + 0.06, d, d + 0.05, br, 0.4, "FT")
        ink = (70, 56, 46)
        letters(F, "COMING SOON", i0 + w * 0.5, 2.05, 0.105, d + 0.004, ink, "Stucco", 0.1, font="Avenir Next.ttc")
        for k in (2.5, 4.5, 6.5):
            letters(F, "A / CAF\u00c9", i0 + w * k, 2.0, 0.20, d + 0.004, ink, "Stucco", 0.1, font="Avenir Next.ttc")
        for k in (3.5, 5.5):
            letters(F, "COMING SOON", i0 + w * k, 1.55, 0.085, d + 0.004, ink, "Stucco", 0.1, font="Avenir Next.ttc")
    elif what == "poster":
        F.bar("Stone", i0 + 1.05, i1, 0.0, lo, d - 0.1, d + 0.10, g, 0.3, "FT")
        F.bar("Bronze", i0, i0 + 1.05, 2.40, 2.50, d - 0.05, d + 0.05, br, 0.4)
        shop_window(F, i0, i0 + 1.05, 2.50, h, d, False, "dark", 1)
        shop_window(F, i0, i0 + 1.05, 0.05, 2.40, d, False, "dark", 1, (150, 148, 142))
        m = (i0 + 1.05 + i1) / 2
        for k, (x0, x1) in enumerate(((i0 + 1.05, m), (m, i1))):
            poster(F, x0 + 0.05, x1 - 0.05, lo + 0.05, h, d, int(a * 10) + k)
            for x in (x0, x1):
                F.bar("Bronze", x - 0.03, x + 0.03, lo, h, d, d + 0.05, br, 0.4, "FLR")
    elif what == "small":
        F.bar("Stone", i0 + 1.0, i1, 0.0, lo, d - 0.1, d + 0.10, g, 0.3, "FT")
        shop_window(F, i0, i0 + 1.0, 0.05, 2.42, d, False, "dark", 1)
        shop_window(F, i0, i0 + 1.0, 2.42, h, d, False, "dark", 1)
        shop_window(F, i0 + 1.0, i1, lo, h, d, True, "blind", 2)
    elif what in ("shutter", "palmas"):
        shutter(F, i0, i1, 0.0, h - 0.3, d + 0.03, (62, 59, 57) if what == "shutter" else (38, 33, 34))
        F.bar("Enamel", i0, i1, h - 0.32, h, d - 0.02, d + 0.18, (46, 45, 45), 0.5)
        if what == "palmas":
            letters(F, "LAS PALMAS", (a + b) / 2, 4.08, 0.20, 0.004, (150, 156, 146), "Enamel", 0.4, font="Copperplate.ttc")
    elif what == "dark":
        shop_window(F, i0, i1, 0.35, 2.55, d, True, "blind", 3)
        shop_window(F, i0, i1, 2.55, h, d, False, "dark", 3)
        F.bar("Stone", i0, i1, 0.0, 0.35, d - 0.1, d + 0.06, (90, 84, 78), 0.3, "FT")
    elif what == "cafe":
        cafe_room(F, i0, i1, h, d)
    awning(F, aw[0], aw[1] if what != "soon" else b + 1.10, wear=0.06 + 0.10 * RNG.random())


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
            tube("Enamel", [(c[0], c[1], 2.5), (c[0], c[1], h)], 0.006, IG.IRON, 0.5, 3)
        c = F.p(u, 0, d - 0.9)
        lathe("Enamel", c[:2], [(0.0, 0.74), (0.36, 0.74), (0.36, 0.77), (0.0, 0.775)], (235, 230, 222), 0.4, 14)
        lathe("Enamel", c[:2], [(0.2, 0.03), (0.03, 0.06), (0.03, 0.74)], IG.IRON, 0.4, 8)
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


def umbrella(x, y, half=1.35, z=2.32):
    """A square green cafe umbrella: four slopes, a hanging valance with the name."""
    g = L(IG.GREEN)
    top = z + 0.62
    c = [(-half, -half), (half, -half), (half, half), (-half, half)]
    for i in range(4):
        a, b = c[i], c[(i + 1) % 4]
        out = np.array([(a[0] + b[0]) / 2, (a[1] + b[1]) / 2, 0]) / half
        q = [(x + a[0], y + a[1], z), (x + b[0], y + b[1], z), (x, y, top)]
        G.poly("Fabric", q, [g, g, g * 1.1], 0.2, want=out + np.array([0, 0, 1.0]))
        G.poly("Fabric", [(p[0], p[1], p[2] - 0.012) for p in q], g * 0.5, 0.2, want=-out - np.array([0, 0, 1.0]))
        q = [(x + a[0], y + a[1], z - 0.24), (x + b[0], y + b[1], z - 0.24), (x + b[0], y + b[1], z), (x + a[0], y + a[1], z)]
        G.poly("Fabric", q, g * 0.92, 0.2, want=out)
        G.poly("Fabric", [np.array(p) - out * 0.006 for p in q], g * 0.5, 0.2, want=-out)
        along = np.cross([0, 0, 1.0], out)
        B = Face(np.array([x, y, 0]) + out * (half + 0.004), (along[0], along[1]))
        letters(B, "FRATELLI MILANO", 0.0, z - 0.165, 0.10, 0.0, (240, 238, 228), "Enamel", 0.5, font="Copperplate.ttc")
        tube("Enamel", [(x, y, z + 0.02), (x + a[0] * 0.98, y + a[1] * 0.98, z - 0.02)], 0.010, (214, 208, 196), 0.5, 4)
    tube("Enamel", [(x, y, 0.05), (x, y, top + 0.05)], 0.024, (222, 216, 204), 0.4, 8)
    lathe("Enamel", (x, y), [(0.26, 0.03), (0.26, 0.08), (0.05, 0.11), (0.04, 0.3)], (40, 40, 42), 0.5, 12)


# --- Above the base -----------------------------------------------------------------------------------------------
def cornices(F, u1, e0, e1, uu0=0.0):
    """The base's great cornice, the dentilled band and the belt (F: the avenue or the street)."""
    c = IG.CORNICE
    prof = [(-0.02, c[0] - 0.02), (0.05, c[0] - 0.02), (0.05, c[0] + 0.05)] + curve((0.05, c[0] + 0.05), (0.14, c[0] + 0.13), 0.35, 4) + \
        [(0.15, c[0] + 0.13), (0.15, c[0] + 0.17)] + curve((0.15, c[0] + 0.17), (0.50, c[0] + 0.45), -0.36, 8) + \
        [(0.55, c[0] + 0.46), (0.55, c[0] + 0.50), (0.61, c[0] + 0.52), (0.65, c[0] + 0.56), (0.65, c[1]), (0.0, c[1] + 0.10)]
    sweep(F, prof, uu0, u1, (206, 190, 164), e0, e1, step=0.12, wear=0.66, base=0.02, alpha=0.35)


def upper_cornices(F, u0, u1):
    b = IG.BAND
    prof = [(0.0, IG.CORNICE[1] + 0.05), (0.035, IG.CORNICE[1] + 0.05), (0.035, IG.THIRD_SILL - 0.05), (0.0, IG.THIRD_SILL)]
    sweep(F, prof, u0, u1, IG.TRIM, wear=0.3, step=0.5)
    prof = [(-0.03, b[0]), (0.04, b[0]), (0.04, b[0] + 0.05)] + curve((0.04, b[0] + 0.05), (0.08, b[0] + 0.10), 0.35, 3) + [(0.08, b[0] + 0.12), (0.08, b[0] + 0.245), (0.21, b[0] + 0.25), (0.21, b[0] + 0.30)] + \
        curve((0.21, b[0] + 0.30), (0.30, b[0] + 0.39), 0.35, 4) + [(0.31, b[1] - 0.03), (0.0, b[1])]
    sweep(F, prof, u0, u1, (186, 170, 146), wear=0.75, base=0.08, alpha=0.35, step=0.24)
    dentils(F, u0 - 0.10, u1 + 0.10, b[0] + 0.125, b[0] + 0.245, 0.08, 0.175, 0.185, 0.105, (184, 168, 144))
    e = IG.BELT
    prof = [(-0.03, e[0]), (0.03, e[0]), (0.03, e[0] + 0.10)] + curve((0.03, e[0] + 0.10), (0.12, e[0] + 0.20), -0.3, 4) + [(0.13, e[0] + 0.21)] + curve((0.13, e[0] + 0.21), (0.13, e[0] + 0.40), 0.75, 7) + [(0.10, e[1] - 0.06), (0.0, IG.CROWN_SILL)]
    sweep(F, prof, u0, u1, (194, 178, 152), wear=0.45, base=0.05, alpha=0.3, step=0.4)
    t = IG.CROWN_TOP
    prof = [(-0.03, t), (0.03, t), (0.03, t + 0.12)] + curve((0.03, t + 0.12), (0.12, t + 0.24), 0.32, 5) + [(0.12, t + 0.28)] + curve((0.12, t + 0.28), (0.26, t + 0.46), -0.32, 6) + [(0.30, t + 0.47), (0.30, t + 0.60), (0.33, t + 0.62), (0.33, t + 0.69), (0.05, t + 0.72), (0.05, IG.SOFFIT + 0.02)]
    sweep(F, prof, u0, u1, (196, 176, 148), wear=0.65, base=0.08, alpha=0.35, step=0.28)


def third_storey(F, u0, u1, bays):
    r, sp = IG.THIRD_R, IG.THIRD_SPRING
    R = 0.846
    half = IG.WIN_W / 2 + IG.WIN_GAP / 2
    cs = [u + s * half for u in bays for s in (-1, 1)]

    def h(v):
        return r if v < sp else math.sqrt(max(0.0, R * R - (v - sp) ** 2))
    joints = [IG.THIRD_SILL, 11.44, 11.93, sp, 12.95, 13.46, IG.BAND[0]]
    st = shaft_stain(F)
    voids = [Void(c, h, 10.0, sp + R, "j") for c in cs]
    courses(F, u0, u1, joints, [], voids, 0.98, DRAFT, IG.SHAFT, st, shift=bays[0])
    for c in cs:
        voussoirs(F, c, sp, r, lambda t: R, 7, DRAFT, IG.SHAFT, st)
        j = DRAFT[0][1]
        reveal(F, c - r, c + r, IG.THIRD_SILL, sp, 0.0, -0.40, IG.SHAFT, 0.14, "LRB")
        soffit(F, c, r, sp, j, -0.40, L(IG.SHAFT) * 0.82)
        sash(F, c - r, c + r, IG.THIRD_SILL + 0.03, None, -0.30, arch=sp)


def shaft(F, u0, u1, bays):
    half = IG.WIN_W / 2 + IG.WIN_GAP / 2
    joints, holes = [IG.BAND[1]], []
    for k in range(IG.ROWS):
        head = IG.HEAD0 + IG.STOREY * k
        sill = head - IG.WIN_H
        if k:
            joints += [(head - IG.STOREY + sill) / 2, sill]
        joints += [sill + IG.WIN_H / 3, sill + 2 * IG.WIN_H / 3, head]
        holes += [(u + s * half - IG.WIN_W / 2, u + s * half + IG.WIN_W / 2, sill if k else IG.BAND[1] - 0.01, head) for u in bays for s in (-1, 1)]
    joints.append(IG.BELT[0])
    courses(F, u0, u1, joints, holes, [], 0.88, DRAFT, IG.SHAFT, shaft_stain(F), shift=bays[0] + 0.1)
    j = DRAFT[0][1]
    for a, b, v0, v1 in holes:
        v0 = max(v0, IG.BAND[1])
        reveal(F, a, b, v0, v1, j, -0.36, IG.SHAFT, 0.10)
        sash(F, a, b, v0 + 0.03, v1, -0.25)


def crown(F, u0, u1, bays):
    """The two-storey arcade: paired arched windows in a broader arch, a colonnette between
    them, a panel between the storeys and a carved roundel over the capital."""
    sp, r = IG.CROWN_SPRING, IG.CROWN_R
    ex = ellipse(2.18, 2.48)

    def h(v):
        return r if v < sp else 2.18 * math.sqrt(max(0.0, 1 - ((v - sp) / 2.48) ** 2))
    n = 12
    joints = [IG.CROWN_SILL + (sp - IG.CROWN_SILL) * i / n for i in range(n + 1)] + [sp + (IG.CROWN_TOP - sp) * i / 6 for i in range(1, 7)]
    st = shaft_stain(F)
    courses(F, u0, u1, joints, [], [Void(u, h, 30.0, sp + 2.48, "j") for u in bays], 0.92, DRAFT, IG.SHAFT, st, shift=bays[0])
    trim = L((206, 192, 166))
    for u in bays:
        voussoirs(F, u, sp, r, ex, 13, DRAFT, IG.SHAFT, st, inner="j")
        prof = [(-0.13, -0.34), (-0.13, -0.24)] + curve((-0.13, -0.24), (-0.05, -0.14), 0.3, 4) + [(-0.045, -0.10), (0.0, -0.06), (0.0, -0.026)]
        path_sweep(F, arch_path(u, r, IG.CROWN_SILL, sp, 24), prof, trim)
        crown_bay(F, u, trim)


def crown_bay(F, u, trim):
    sp, r, z0 = IG.CROWN_SPRING, IG.CROWN_R - 0.13, IG.CROWN_SILL
    wr, wu, ws = 0.565, 0.80, 41.52
    d = -0.34
    top = [(u + r * math.cos(PI * i / 24), sp + r * math.sin(PI * i / 24)) for i in range(25)]
    outer = [(u - r, z0), (u + r, z0)] + top
    hole = lambda s: [(u + s * wu - wr, z0 + 0.04), (u + s * wu + wr, z0 + 0.04)] + [(u + s * wu + wr * math.cos(PI * i / 14), ws + wr * math.sin(PI * i / 14)) for i in range(15)]  # noqa: E731
    F.shape("Stone", [outer, hole(-1), hole(1)], d, trim * 0.97, 0.15)
    for s in (-1, 1):
        c = u + s * wu
        prof = [(0.0, d - 0.30), (0.0, d), (0.0, d + 0.035), (0.055, d + 0.045), (0.075, d + 0.02), (0.075, d)]
        path_sweep(F, arch_path(c, wr, z0 + 0.04, ws, 14), prof, trim)
        reveal(F, c - wr, c + wr, z0 + 0.04, 42, d, d - 0.30, trim, 0.2, "B")
        sash(F, c - wr, c + wr, z0 + 0.06, 38.98, d - 0.20)
        sash(F, c - wr, c + wr, 39.58, None, d - 0.20, arch=ws)
        F.bar("Stone", c - wr, c + wr, 38.98, 39.58, d - 0.30, d - 0.10, trim * 0.96, 0.2, "FTB")
        F.bar("Stone", c - wr, c + wr, 39.50, 39.58, d - 0.10, d - 0.04, trim, 0.2)
        F.bar("Stone", c - 0.42, c + 0.42, 39.08, 39.42, d - 0.10, d - 0.075, trim * 1.02, 0.12)
    # the colonnette
    c = F.p(u, 0, d + 0.02)[:2]
    a0 = math.atan2(F.n[1], F.n[0])
    shaft_p = [(0.24, z0), (0.24, z0 + 0.16), (0.215, z0 + 0.18), (0.225, z0 + 0.23), (0.19, z0 + 0.27), (0.20, z0 + 0.31), (0.170, z0 + 0.36), (0.170, 38.4), (0.148, 40.98), (0.165, 41.0), (0.165, 41.03), (0.145, 41.05)]
    lathe("Stone", c, shaft_p, trim, 0.12, 10, a0 - PI * 0.62, a0 + PI * 0.62)
    lathe("Stone", c, [(0.145, 41.05), (0.150, 41.30), (0.215, 41.50)], trim * 0.72, 0.15, 10, a0 - PI * 0.62, a0 + PI * 0.62)
    for ring, (zz, n, hh, rr) in enumerate(((41.05, 7, 0.20, 0.155), (41.12, 6, 0.27, 0.160))):     # two rows of acanthus
        for k in range(n):
            t = a0 + (k - (n - 1) / 2) * PI * 1.05 / (n - 1)
            o, tn = np.array([math.cos(t), math.sin(t), 0]), np.array([-math.sin(t), math.cos(t), 0])
            pts = [(0.0, 0.0, 0.040), (0.018, 0.55, 0.048), (0.045, 0.88, 0.040), (0.080, 1.0, 0.022), (0.092, 0.90, 0.008)]
            for (a, b, w0), (e, f, w1) in zip(pts[:-1], pts[1:]):
                p = [np.array([c[0], c[1], zz + hh * y]) + o * (rr + x) + tn * w * s for x, y, w, s in ((a, b, w0, -1), (a, b, w0, 1), (e, f, w1, 1), (e, f, w1, -1))]
                G.poly("Stone", p, trim, 0.12, want=o + np.array([0, 0, 0.3 if a < 0.08 else -1]))
                G.poly("Stone", [q - o * 0.004 for q in p], trim * 0.6, 0.12, want=-o)
    for s in (-1, 1):
        F.tube("Stone", [(u + s * 0.17 + x * s, 41.46 + y, d + 0.21) for x, y in spiral(0, 0, 0.05, 1.2, PI, 10)], 0.013, trim, 0.12, 4)
    F.bar("Stone", u - 0.25, u + 0.25, 41.50, 41.57, d - 0.02, d + 0.27, trim, 0.15)
    F.bar("Stone", u - 0.225, u + 0.225, 41.57, 41.62, d - 0.02, d + 0.24, trim, 0.15)

    # the roundel and its leaves
    def height(X, Y):
        x, y = (X - 0.5) * 1.5, (Y - 0.5) * 0.9 - 0.02
        rr = np.sqrt(x ** 2 + y ** 2)
        t = np.arctan2(y, x)
        H = np.where(rr < 0.30, 0.03 + 0.045 * np.exp(-((rr - 0.255) / 0.03) ** 2), 0.0)
        H = np.where(rr < 0.21, 0.035 + 0.06 * (0.5 + 0.5 * np.cos(6 * t)) * np.clip(1 - rr / 0.21, 0, 1) ** 0.5 * (0.6 + 0.4 * np.cos(rr * 30)), H)
        leaf = np.clip(1 - np.abs(y + 0.18 + 0.5 * np.abs(x) ** 1.6) / 0.11, 0, 1) * (np.abs(x) < 0.68) * (np.abs(x) > 0.22)
        return np.maximum(H, 0.06 * np.sqrt(leaf) * (0.6 + 0.4 * np.sin(np.abs(x) * 46 + y * 20)))
    F.relief("Stone", u - 0.75, 42.04, 1.5, 0.9, height, 34, 22, d + 0.003, trim,
             mask=lambda X, Y: (np.abs(height(X, Y)) > 0) & ((((X - 0.5) * 1.5) / (r - 0.03)) ** 2 + ((42.04 + Y * 0.9 - sp) / (r - 0.03)) ** 2 < 1))


# --- The eave and the roof ---------------------------------------------------------------------------------------------
EX0, EX1, EY0, EY1 = XT - IG.OVERHANG, W + IG.OVERHANG, -IG.OVERHANG, D + IG.OVERHANG


def eave(F, u0, u1, e0=True, e1=True):
    """The bracketed soffit: stepped brackets over coffered panels, all painted green once."""
    o, sf, ev = IG.OVERHANG, IG.SOFFIT, IG.EAVE
    hues = [(92, 124, 110), (84, 110, 92), (116, 136, 112), (76, 122, 116), (128, 130, 100), (100, 112, 88)]
    a, b = u0 - (o if e0 else 0), u1 + (o if e1 else 0)
    # the soffit, mitred at the corners
    F.poly("Fabric", [(u0, sf, 0.0), (u1, sf, 0.0), (b, sf, o), (a, sf, o)], (58, 84, 78), 0.3, want=(0, -1, 0))
    prof = [(o, sf - 0.02), (o + 0.03, sf - 0.02), (o + 0.03, ev - 0.24)] + curve((o + 0.03, ev - 0.24), (o + 0.13, ev - 0.10), -0.3, 4) + [(o + 0.14, ev - 0.10), (o + 0.14, ev - 0.02), (o - 0.05, ev)]
    sweep(F, prof, u0, u1, (116, 122, 98), "corner" if e0 else "flat", "corner" if e1 else "flat", step=0.35, kind="Enamel", alpha=0.7, wear=0.4)
    n = round((b - a) / 1.03)
    p = (b - a) / n
    for i in range(n + 1):
        u = a + p * i
        inside = u0 + 0.05 < u < u1 - 0.05
        reach = 0.0 if inside else max(u0 - u, u - u1, 0.0) + 0.05         # past the corner they start at the hip
        if reach > o - 0.45:
            continue
        w = 0.165
        for k, (z0, z1, d1) in enumerate(((sf - 0.62, sf - 0.40, 0.62), (sf - 0.42, sf - 0.20, 1.18), (sf - 0.22, sf, 1.70))):
            c = tone(RNG.choice(hues), 0.12)
            d0 = max(0.0, reach) if k else reach
            if d1 - d0 < 0.12:
                continue
            F.bar("Enamel", u - w, u + w, z0, z1, d0, d1 - 0.06, c, 0.7, "LR")
            F.poly("Fabric", [(u - w, z0, d0), (u + w, z0, d0), (u + w, z0, d1 - 0.06), (u - w, z0, d1 - 0.06)], c * 0.9, 0.3, want=(0, -1, 0))
            F.poly("Enamel", [(u - w, z0, d1 - 0.06), (u + w, z0, d1 - 0.06), (u + w, z0 + 0.08, d1), (u - w, z0 + 0.08, d1)], c, 0.7, want=(0, -0.4, 1))
            F.poly("Enamel", [(u - w, z0 + 0.08, d1), (u + w, z0 + 0.08, d1), (u + w, z1, d1), (u - w, z1, d1)], c, 0.7)
        if i < n:                                                            # the panels between
            x0, x1 = u + w + 0.07, u + p - w - 0.07
            if x0 < u0 or x1 > u1:
                continue
            for q0, q1 in ((0.12, 0.86), (0.98, 1.66)):
                c = tone(RNG.choice(hues), 0.15)
                for (y0, y1, t0, t1) in ((q0, q0 + 0.07, x0, x1), (q1 - 0.07, q1, x0, x1), (q0 + 0.07, q1 - 0.07, x0, x0 + 0.07), (q0 + 0.07, q1 - 0.07, x1 - 0.07, x1)):
                    F.poly("Fabric", [(t0, sf - 0.05, y0), (t1, sf - 0.05, y0), (t1, sf - 0.05, y1), (t0, sf - 0.05, y1)], c, 0.3, want=(0, -1, 0))
                F.bar("Enamel", x0, x1, sf - 0.05, sf, q0, q1, c, 0.7, "FLRK")
                F.poly("Fabric", [(x0 + 0.17, sf - 0.03, q0 + 0.17), (x1 - 0.17, sf - 0.03, q0 + 0.17), (x1 - 0.17, sf - 0.03, q1 - 0.17), (x0 + 0.17, sf - 0.03, q1 - 0.17)], tone(RNG.choice(hues), 0.15) * 0.7, 0.3, want=(0, -1, 0))


def slope(p0, p1, q1, q0, out):
    """A tiled slope: the eave p0-p1, the head q0-q1; the tile's uv along the eave and up the slope."""
    p0, p1, q0, q1 = [np.array(p, float) for p in (p0, p1, q0, q1)]
    t = (p1 - p0) / np.linalg.norm(p1 - p0)
    n = np.cross(t, q0 - p0)
    n /= np.linalg.norm(n)
    if n[2] < 0:
        n = -n
    up = np.cross(n, t)
    if up[2] < 0:
        up = -up
    N = max(1, int(np.linalg.norm(p1 - p0) / 2.2))
    M = max(1, int(np.linalg.norm((q0 - p0) @ up) / 1.6))
    P = lambda i, j: (p0 + (p1 - p0) * i / N) * (1 - j / M) + (q0 + (q1 - q0) * i / N) * j / M  # noqa: E731
    C = [[tone(IG.TILE, 0.16, 0.05) for _ in range(M + 1)] for _ in range(N + 1)]
    for i in range(N):
        for j in range(M):
            ix = ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))
            q = [P(*k) for k in ix]
            G.poly("Terracotta", q, [C[a][b] for a, b in ix], 1.0, want=n, uv=[(float((x - p0) @ t), float((x - p0) @ up)) for x in q])
    # the butts of the barrel tiles along the eave
    k = int(np.linalg.norm(p1 - p0) / 0.24)
    o = np.array([out[0], out[1], 0.0])
    for i in range(k):
        c = p0 + (p1 - p0) * (i + 0.5) / k + np.array([0, 0, 0.015])
        col = tone(IG.BUTT, 0.22, 0.06)
        ring = [c + t * 0.085 * math.cos(PI * a / 5) + n * 0.085 * math.sin(PI * a / 5) for a in range(6)]
        for a in range(5):
            m = t * math.cos(PI * (a + 0.5) / 5) + n * math.sin(PI * (a + 0.5) / 5)
            G.poly("Enamel", [ring[a] + o * 0.07 - up * 0.02, ring[a + 1] + o * 0.07 - up * 0.02, ring[a + 1] + up * 0.35, ring[a] + up * 0.35], col, 0.8, want=m)
        G.poly("Enamel", [r + o * 0.07 - up * 0.02 for r in ring], col * 0.35, 0.8, want=o)


def ridge(a, b):
    a, b = np.array(a, float), np.array(b, float)
    n = int(np.linalg.norm(b - a) / 0.42)
    for i in range(n):
        p, q = a + (b - a) * i / n, a + (b - a) * (i + 1.12) / n
        tube("Enamel", [p + np.array([0, 0, 0.05]), q + np.array([0, 0, 0.03])], [0.13, 0.105], tone(IG.BUTT, 0.2, 0.05), 0.8, 7)


def roof():
    z, up, i = IG.EAVE, IG.ROOF_RISE, IG.ROOF_IN
    ix0, ix1, iy0, iy1 = EX0 + i, EX1 - i, EY0 + i, EY1 - i
    h = z + up
    c0, c1 = IG.COURT_MOUTH[0], IG.COURT_MOUTH[1]
    slope((EX0, EY0, z), (EX1, EY0, z), (ix1, iy0, h), (ix0, iy0, h), (0, -1))                       # west
    slope((EX1, EY0, z), (EX1, EY1, z), (ix1, iy1, h), (ix1, iy0, h), (1, 0))                       # south
    slope((EX0, EY1, z), (EX0, EY0, z), (ix0, iy0, h), (ix0, iy1, h), (-1, 0))                      # north
    slope((EX1, EY1, z), (c1, EY1, z), (c1, iy1, h), (ix1, iy1, h), (0, 1))                         # east, the south arm
    slope((c0, EY1, z), (EX0, EY1, z), (ix0, iy1, h), (c0, iy1, h), (0, 1))                         # and the north arm
    for a, b in (((EX0, EY0), (ix0, iy0)), ((EX1, EY0), (ix1, iy0)), ((EX1, EY1), (ix1, iy1)), ((EX0, EY1), (ix0, iy1))):
        ridge((*a, z), (*b, h))
    # the flat roofs within: white membrane, red tile at the arms' ends; a low parapet round them
    cx0, cx1, cy = IG.COURT
    my = IG.COURT_MOUTH[2]
    deck = h - 0.55
    ring = [(ix0, iy0), (ix1, iy0), (ix1, iy1), (c1, iy1), (c1, my), (cx1, my), (cx1, cy), (cx0, cy), (cx0, my), (c0, my), (c0, iy1), (ix0, iy1)]
    vv = [Vector((x, y, 0)) for x, y in ring]
    for t in tessellate_polygon([vv]):
        q = [ring[k] for k in t]
        G.poly("Stucco", [(x, y, deck) for x, y in q], (216, 214, 208), 0.5, want=(0, 0, 1))
    for (ax, ay), (bx, by) in zip(ring, ring[1:] + ring[:1]):
        m = np.array([-(by - ay), bx - ax, 0.0])
        G.poly("Stucco", [(ax, ay, deck), (bx, by, deck), (bx, by, h), (ax, ay, h)], (186, 180, 168), 0.5, want=m)
    for x0, y0, x1, y1 in ((ix0 + 0.1, cy + 2, cx0 - 0.6, iy1 - 0.1), (cx1 + 0.6, cy + 2, ix1 - 0.1, iy1 - 0.1)):
        G.poly("Stucco", [(x0, y0, deck + 0.01), (x1, y0, deck + 0.01), (x1, y1, deck + 0.01), (x0, y1, deck + 0.01)], (170, 108, 88), 0.5, want=(0, 0, 1))
    # the pavilion
    px0, px1, py0, py1, ph = 21.7, 36.3, 5.2, 17.4, h + 2.6
    for f, a, b in ((Face((px0, py0, 0), (1, 0)), 0, px1 - px0), (Face((px1, py0, 0), (0, 1)), 0, py1 - py0),
                    (Face((px1, py1, 0), (-1, 0)), 0, px1 - px0), (Face((px0, py1, 0), (0, -1)), 0, py1 - py0)):
        f.flat("Stucco", a, b, deck, ph, 0.0, (206, 190, 164), 0.3)
        for k in range(1, int(b / 3)):
            u = b * k / int(b / 3)
            f.bar("Enamel", u - 0.6, u + 0.6, deck + 1.1, deck + 2.3, 0.0, 0.04, IG.FRAME, 0.5)
            f.flat("Glass", u - 0.52, u + 0.52, deck + 1.18, deck + 2.22, 0.045, PANE, room(False, "dark"))
        f.poly("Stucco", [(-0.55, ph, 0.55), (b + 0.55, ph, 0.55), (b, ph, 0.0), (0, ph, 0.0)], (120, 108, 92), 0.3, want=(0, -1, 0))
    q0, q1, r0, r1 = px0 - 0.6, px1 + 0.6, py0 - 0.6, py1 + 0.6
    e = (r1 - r0) / 2
    my2, top = (r0 + r1) / 2, ph + 0.08 + e * 0.40
    a, b = (q0 + e, my2, top), (q1 - e, my2, top)
    pz = ph + 0.08
    slope((q0, r0, pz), (q1, r0, pz), b, a, (0, -1))
    slope((q1, r1, pz), (q0, r1, pz), a, b, (0, 1))
    slope((q1, r0, pz), (q1, r1, pz), b, b, (1, 0))
    slope((q0, r1, pz), (q0, r0, pz), a, a, (-1, 0))
    ridge(a, b)
    for s, t in (((q0, r0, pz), a), ((q1, r0, pz), b), ((q1, r1, pz), b), ((q0, r1, pz), a)):
        ridge(s, t)
    for x, y in ((13.2, 31.6), (42.2, 33.0)):                    # the lift houses with their cooling fans
        f = 1.9
        for face in (Face((x - f, y - f, 0), (1, 0)), Face((x + f, y - f, 0), (0, 1)), Face((x + f, y + f, 0), (-1, 0)), Face((x - f, y + f, 0), (0, -1))):
            face.flat("Stucco", 0, 2 * f, deck, h + 1.3, 0.0, (176, 170, 160), 0.6)
            for k in range(6):
                face.bar("Enamel", 0.5, 2 * f - 0.5, h - 0.2 + k * 0.18, h - 0.1 + k * 0.18, 0, 0.05, (120, 118, 114), 0.6)
        G.poly("Stucco", [(x - f, y - f, h + 1.3), (x + f, y - f, h + 1.3), (x + f, y + f, h + 1.3), (x - f, y + f, h + 1.3)], (196, 192, 184), 0.6, want=(0, 0, 1))
        lathe("Enamel", (x, y), [(1.05, h + 1.3), (1.05, h + 1.75), (0.95, h + 1.75), (0.95, h + 1.6), (0.0, h + 1.6)], (110, 110, 108), 0.6, 16)


# --- The brick walls: north, east, the light court ----------------------------------------------------------------------------
def brick_wall(F, length, z0, bays, quoin=(0.0, 0.0), simple=False, top=None):
    """Buff brick with limestone corners; pairs of windows a storey, the belts carried round."""
    holes = []
    half = IG.WIN_W / 2 + IG.WIN_GAP / 2
    levels = [(IG.HEAD0 + IG.STOREY * k - IG.WIN_H, IG.HEAD0 + IG.STOREY * k) for k in range(IG.ROWS)]
    levels += [(11.0, 12.9), (36.7, 38.4), (45.2 - 5.4, 41.6), (42.7, 43.8)]
    if z0 < 7:
        levels += [(IG.SECOND[0], IG.SECOND[1])]
    levels = [q for q in levels if q[0] > z0 + 0.3]
    for u in bays:
        for a, b in levels:
            holes += [(u + s * half - IG.WIN_W / 2, u + s * half + IG.WIN_W / 2, a, b) for s in (-1, 1)]
    u0, u1 = quoin[0], length - quoin[1]
    top = top or (IG.SOFFIT + 0.02 if not simple else IG.EAVE + IG.ROOF_RISE)
    us = sorted({u0, u1} | {h[0] for h in holes} | {h[1] for h in holes})
    vs = sorted({z0, top} | {h[2] for h in holes} | {h[3] for h in holes})
    st = shaft_stain(F)
    for a, b in zip(us[:-1], us[1:]):
        for c, e in zip(vs[:-1], vs[1:]):
            if any(h[0] < (a + b) / 2 < h[1] and h[2] < (c + e) / 2 < h[3] for h in holes):
                continue
            n = max(1, round((e - c) / 3.5))
            for k in range(n):
                q0, q1 = c + (e - c) * k / n, c + (e - c) * (k + 1) / n
                q = [(a, q0), (b, q0), (b, q1), (a, q1)]
                F.poly("Brick", [(*p, 0.0) for p in q], [dirty(L(IG.BRICK), 0.8 * st(*p)) for p in q], 0.1)
    for a, b, v0, v1 in holes:
        c = (206, 196, 176)
        for s, q in (("L", [(a, v0, 0), (a, v1, 0), (a, v1, -0.2), (a, v0, -0.2)]), ("R", [(b, v0, -0.2), (b, v1, -0.2), (b, v1, 0), (b, v0, 0)]), ("T", [(a, v1, -0.2), (a, v1, 0), (b, v1, 0), (b, v1, -0.2)])):
            F.poly("Brick", q, L(IG.BRICK) * 0.8, 0.1, want={"L": (1, 0, 0), "R": (-1, 0, 0), "T": (0, -1, 0)}[s])
        F.bar("Stone", a - 0.06, b + 0.06, v0 - 0.12, v0, -0.2, 0.05, c, 0.3)
        sash(F, a, b, v0, v1, -0.12)
    if quoin[0] or quoin[1]:                                    # the limestone returned round the corner
        js = [z0]
        while js[-1] < IG.CROWN_TOP - 0.7:
            js.append(js[-1] + 0.62)
        js.append(IG.CROWN_TOP)
        for a, b, e in ((0.0, quoin[0], ("c", "o")), (length - quoin[1], length, ("o", "c"))):
            if b - a > 0.1:
                courses(F, a, b, js, [], [], 1.1, DRAFT, IG.SHAFT, st, ends=e)
                F.flat("Stone", a, b, IG.CROWN_TOP, IG.SOFFIT + 0.02, 0.0, IG.SHAFT, 0.2)
    if not simple:
        for v0, v1, d in ((IG.BAND[0], IG.BAND[1], 0.12), (IG.BELT[0], IG.CROWN_SILL, 0.12), (IG.CROWN_TOP, IG.CROWN_TOP + 0.7, 0.14)):
            sweep(F, [(0.0, v0), (d, v0 + 0.05), (d, v1 - 0.06), (0.0, v1)], 0.0, length, (196, 180, 154), "flat", "flat", step=0.5, wear=0.5, base=0.05)


def side_walls():
    c0, c1, my = IG.COURT_MOUTH
    cx0, cx1, cy = IG.COURT
    # north: over the low wing, over the neighbours
    north = Face((XT, D, 0), (0, -1), 700.0)
    brick_wall(north, D, 11.0, [5.2 + 4.65 * k for k in range(8)], (0.0, 2.3))
    eave(north, 0.0, D)
    # the east ends of the two arms
    south_arm = Face((W, D, 0), (-1, 0), 500.0)
    brick_wall(south_arm, W - c1, 0.0, [4.1, 9.0, 14.6], (2.3, 0.0))
    eave(south_arm, 0.0, W - c1, True, False)
    north_arm = Face((c0, D, 0), (-1, 0), 600.0)
    brick_wall(north_arm, c0 - XT, 0.0, [2.9, 7.8, 12.8], (0.0, 0.0))
    eave(north_arm, 0.0, c0 - XT, False, True)
    # the light court
    for o, along, ln in (((c1, D), (0, -1), D - my), ((c0, my), (0, 1), D - my), ((cx1, my), (0, -1), my - cy), ((cx0, cy), (0, 1), my - cy), ((cx1, cy), (-1, 0), cx1 - cx0),
                         ((cx1, my), (0, 0), 0), ((cx0, my), (0, 0), 0)):
        if ln:
            f = Face((*o, 0), along, 800.0 + ln)
            n = max(1, int(ln / 4.6))
            brick_wall(f, ln, 11.0, [ln * (k + 0.5) / n for k in range(n)], simple=True, top=IG.SOFFIT if o[0] in (c0, c1) else None)
    h = IG.EAVE + IG.ROOF_RISE
    for x, s in ((c0, 1), (c1, -1)):
        q = [(my, IG.SOFFIT), (EY1, IG.SOFFIT), (EY1, IG.EAVE), (EY1 - IG.ROOF_IN, h), (my, h)]
        G.poly("Brick", [(x, a, b) for a, b in q], L(IG.BRICK) * 0.9, 0.1, want=(s, 0, 0))
    for a, b in (((c1, my), (cx1, my)), ((cx0, my), (c0, my))):
        G.poly("Brick", [(a[0], a[1], 11.0), (b[0], b[1], 11.0), (b[0], b[1], IG.EAVE + IG.ROOF_RISE), (a[0], a[1], IG.EAVE + IG.ROOF_RISE)], L(IG.BRICK) * 0.9, 0.1, want=(0, -1, 0))
    G.poly("Stucco", [(cx0, cy, 11.0), (cx1, cy, 11.0), (cx1, D, 11.0), (cx0, D, 11.0)], (150, 146, 138), 0.6, want=(0, 0, 1))
    for (x0, x1) in ((c0, c1),):
        G.poly("Brick", [(x0, D, 0.0), (x1, D, 0.0), (x1, D, 11.6), (x0, D, 11.6)], IG.BRICK, 0.1, want=(0, 1, 0))
    # the low wing's own back, side and roof
    z = IG.CORNICE[1] + 0.45
    F = W_FACE
    F.bar("Stone", 0.0, XT, IG.CORNICE[1] + 0.02, z, -0.35, 0.0, dirty(L(IG.TRIM), 0.2), 0.3, "FTKLR")
    G.poly("Stucco", [(0, 0.35, z - 0.35), (XT, 0.35, z - 0.35), (XT, D, z - 0.35), (0, D, z - 0.35)], (176, 172, 164), 0.7, want=(0, 0, 1))
    nw = Face((0.0, D, 0), (0, -1), 900.0)
    nw.flat("Brick", 0.0, D, 0.0, z, 0.0, L(IG.BRICK) * 0.86, 0.1)
    eb = Face((XT, D, 0), (-1, 0), 950.0)
    eb.flat("Brick", 0.0, XT, 0.0, z, 0.0, L(IG.BRICK) * 0.86, 0.1)


# --- The sidewalks ----------------------------------------------------------------------------------------------------------------
def paving():
    """Scored concrete, warm grey, on both streets, a stained slab here and there; the trees' pits."""
    pits = [(x, y) for x, y, _ in IG.TREES]
    s = 1.24
    nx, ny = int(round((W + 10.2) / s)), int(round((D + 0.5 + IG.KERB) / s))
    sx, sy = (W + 10.2) / nx, (D + 0.5 + IG.KERB) / ny
    for i in range(nx):
        for j in range(ny):
            x0, y0 = -0.4 + i * sx, -IG.KERB + j * sy
            x1, y1 = x0 + sx, y0 + sy
            if x1 < W - 0.01 and y0 > 0.02:
                continue
            c = tone((160, 149, 136), 0.06, 0.025)
            f = 0.30 * max(0.0, vn(i * 1.31 + j * 2.7) - 0.45) + 0.06
            c = dirty(c, f, (92, 82, 72))
            if any(x0 - 0.1 < px + 0.62 and x1 + 0.1 > px - 0.62 and y0 - 0.1 < py + 0.62 and y1 + 0.1 > py - 0.62 for px, py in pits):
                c = c * 0.93
            g = 0.006
            G.poly("Stucco", [(x0, y0, 0.006), (x1, y0, 0.006), (x1, y1, 0.006), (x0, y1, 0.006)], (74, 66, 58), 0.3, want=(0, 0, 1))      # the joints
            for a, b, n in (((x0, y0), (x1, y0), (0, -1, 0)) if j == 0 else (0, 0, 0), ((x1, y0), (x1, y1), (1, 0, 0)) if i == nx - 1 else (0, 0, 0)):
                if n:                                                  # the kerb's face
                    G.poly("Stucco", [(*a, 0.018), (*b, 0.018), (*b, -0.17), (*a, -0.17)], (150, 142, 132), 0.45, want=n)
            G.poly("Stucco", [(x0 + g, y0 + g, 0.018), (x1 - g, y0 + g, 0.018), (x1 - g, y1 - g, 0.018), (x0 + g, y1 - g, 0.018)], c, 0.35, want=(0, 0, 1))
    for px, py in pits:                                             # iron grates over earth
        h = 0.62
        G.poly("Stucco", [(px - h, py - h, 0.022), (px + h, py - h, 0.022), (px + h, py + h, 0.022), (px - h, py + h, 0.022)], (58, 44, 34), 0.5, want=(0, 0, 1))
        f = Face((px, py, 0.0), (1, 0))
        for k in range(4):
            a = [(-h, -h), (h, -h), (h, h), (-h, h)]
            p, q = a[k], a[(k + 1) % 4]
            tube("Enamel", [(px + p[0], py + p[1], 0.03), (px + q[0], py + q[1], 0.03)], 0.02, IG.IRON, 0.6, 4)
        for r in (0.26, 0.38, 0.50):
            tube("Enamel", [(px + r * math.cos(2 * PI * i / 20), py + r * math.sin(2 * PI * i / 20), 0.028) for i in range(20)], 0.014, IG.IRON, 0.6, 4, closed=True)
        for i in range(12):
            t = 2 * PI * i / 12
            tube("Enamel", [(px + 0.24 * math.cos(t), py + 0.24 * math.sin(t), 0.026), (px + 0.58 * math.cos(t), py + 0.58 * math.sin(t), 0.026)], 0.010, IG.IRON, 0.6, 3)
    for x, y in ((MID - 1.2, -1.9), (W + 2.4, 35.2)):               # a pavement cover or two
        G.poly("Enamel", [(x, y, 0.021), (x + 1.1, y, 0.021), (x + 1.1, y + 0.6, 0.021), (x, y + 0.6, 0.021)], (96, 90, 84), 0.6, want=(0, 0, 1))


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


def trees():
    """The street trees' trunks and limbs (their leaves are the game's, by ingraham.props())."""
    for i in range(len(IG.TREES)):
        for path, rad in IG.street_tree(i)[0]:
            thick = rad[0] > 0.09
            sides, sub = (14, 4) if thick else (5, 1)
            P = [np.array(p) for p in path]
            pts = [P[0]] + [P[j] + (P[j + 1] - P[j]) * (k + 1) / sub for j in range(len(P) - 1) for k in range(sub)]
            rr = [rad[0]] + [rad[j] + (rad[j + 1] - rad[j]) * (k + 1) / sub for j in range(len(P) - 1) for k in range(sub)]
            rings = []
            for j, (c, r) in enumerate(zip(pts, rr)):            # fissured bark: ridges that wander as they climb
                ring = []
                for k in range(sides):
                    t = 2 * PI * k / sides
                    q = 1 + ((0.13 * (vn(k * 1.9 + i * 7 + j * 0.31) - 0.5) + 0.05 * math.sin(3 * t + i + j * 0.12)) if thick else 0)
                    ring.append((c + np.array([math.cos(t), math.sin(t), 0]) * r * q, q))
                rings.append(ring)
            for j in range(len(rings) - 1):
                for k in range(sides):
                    m = (k + 1) % sides
                    q = [rings[j][k], rings[j][m], rings[j + 1][m], rings[j + 1][k]]
                    t = [2 * PI * (k + x) / sides for x in (0, 1, 1, 0)]
                    cs = [L((104, 92, 78)) * (0.62 + 2.6 * (x[1] - 0.93)) * (0.85 + 0.3 * vn(j * 1.3 + k * 2.7 + i)) for x in q]
                    G.poly("Stucco", [x[0] for x in q], cs, 0.75, normals=[np.array([math.cos(x), math.sin(x), 0.05]) for x in t], want=(math.cos(t[0]) + math.cos(t[1]), math.sin(t[0]) + math.sin(t[1]), 0.1))


def planters():
    """The street's black bowl planters: a rim, a swelling body, earth in it."""
    for x, y, r in IG.POTS:
        lathe("Enamel", (x, y), [(0.60 * r, 0.02), (0.66 * r, 0.05), (0.66 * r, 0.09), (0.72 * r, 0.14), (0.92 * r, 0.42 * r + 0.1), (0.98 * r, 0.80 * r), (1.05 * r, 0.84 * r), (1.05 * r, 0.93 * r), (0.93 * r, 0.93 * r), (0.90 * r, 0.80 * r), (0.0, 0.84 * r)],
              (44, 44, 45), 0.6, 20)
        lathe("Stucco", (x, y), [(0.91 * r, 0.845 * r), (0.0, 0.86 * r)], (56, 42, 32), 0.5, 14)


def model():
    planters()
    trees()
    for x, y in IG.STREET_LAMPS:
        street_lamp(x, y, (1, 0) if y < 0 else (0, 1))
    base_front()
    base_south()
    cornices(W_FACE, W, "cap", "corner")
    cornices(S_FACE, D, "corner", "cap")
    T = Face((XT, 0, 0), (1, 0), 0.0)
    bw = [u - XT for u in IG.BAYS_W]
    for F, ln, bays in ((T, W - XT, bw), (S_FACE, D, IG.BAYS_S)):
        upper_cornices(F, 0.0, ln)
        third_storey(F, 0.0, ln, bays)
        shaft(F, 0.0, ln, bays)
        crown(F, 0.0, ln, bays)
        eave(F, 0.0, ln)
    side_walls()
    roof()
    paving()
    for x, y in IG.CAFE:
        umbrella(x, y)


def to_kerb(data):
    """The game's sidewalks climb 5 cm to their kerb: so do the pavement and all that stands on it."""
    for arrays in data.values():
        P = np.asarray(arrays[0])
        P[:, 2] += IG.climb(np.maximum(-P[:, 1], P[:, 0] - W)) * np.clip((2.8 - P[:, 2]) / 0.8, 0, 1)


def export(data):
    os.makedirs(os.path.join(HERE, "models"), exist_ok=True)
    np.savez_compressed(IG.GEOMETRY, **{kind + s: v.astype(np.float32)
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


def set_out_props():
    """The game's props where ingraham.props() puts them, from their source models."""
    pieces = os.path.join(PROJECT, "Saved", "Props", "pieces")
    table = {}
    with open(os.path.join(PROJECT, "Content", "Data", "props.json")) as f:
        data = json.load(f)
    for q in data["kinds"]:
        table[q["name"]] = q
    for p in IG.props():
        if "mesh" in p:
            key = p["mesh"].split("_")[-1]
            if key not in _PROPS:                               # the boughs, each from its own foot
                for me, m in import_prop(os.path.join(PROJECT, "Tools", "plants", "polyhaven", "searsia_lucida", "searsia_lucida_2k.gltf"), None):
                    k = me.name.split("lucida_")[1][0]
                    m = m.copy()
                    m.translation = Vector((0, 0, 0))
                    _PROPS.setdefault(k, []).append((me, m))
        else:
            key = p["kind"]
            path = os.path.join(pieces, key.split("_")[0], key + ".glb")
            height = table[key]["size"][2] if key in table else None
        if key not in _PROPS and "kind" in p:
            _PROPS[key] = import_prop(path, height) if os.path.exists(path) else []
            if not _PROPS[key]:
                print("NO MODEL", key, path)
        M = Matrix.Translation(Vector(p["at"])) @ Matrix.Rotation(math.radians(p["yaw"]), 4, "Z") @ Matrix.Scale(p["scale"], 4)
        for me, m in _PROPS[key]:
            o = bpy.data.objects.new(key, me)
            scene.collection.objects.link(o)
            o.matrix_world = M @ m


def picture_scene(data, night, props=True):
    for o in list(scene.collection.objects):
        bpy.data.objects.remove(o)
    for kind, (P, N, C, U) in data.items():
        n = len(P) // 3
        me = bpy.data.meshes.new(kind)
        me.from_pydata([tuple(v) for v in P], [], [(i * 3, i * 3 + 1, i * 3 + 2) for i in range(n)])
        attr = me.color_attributes.new("col", "FLOAT_COLOR", "POINT")
        attr.data.foreach_set("color", C.astype(np.float32).ravel())
        layer = me.uv_layers.new(name="uv")
        layer.data.foreach_set("uv", U.astype(np.float32).ravel())
        me.polygons.foreach_set("use_smooth", [True] * n)
        me.normals_split_custom_set_from_vertices([tuple(v) for v in N])
        me.materials.append(preview_material(kind, night))
        scene.collection.objects.link(bpy.data.objects.new(kind, me))
    if props:
        set_out_props()
    asphalt = (0.16, 0.155, 0.15)
    block("ground", (-400, -400, -0.14), (500, 500, -0.14), (0.10, 0.10, 0.10))
    block("avenue", (-400, -14.6, -0.13), (500, -3.6, -0.13), asphalt)
    block("street", (W + 9.9, -400, -0.125), (W + 18.5, 500, -0.125), asphalt)
    for name, lo, hi, c in (("kerbA", (-0.4, -3.90, -0.14), (W + 9.8, -3.72, 0.02), (0.42, 0.40, 0.37)),
                            ("walkA", (-400, -3.72, -0.14), (-0.4, 0, 0.0), (0.42, 0.38, 0.34)),
                            ("walkC", (W - 10, D + 0.5, -0.14), (W + 9.8, 400, 0.0), (0.42, 0.38, 0.34)),
                            ("walkB", (-400, -20, -0.14), (W + 9.8, -14.6, 0.0), (0.42, 0.38, 0.34))):
        block(name, lo, hi, c)
    for name, lo, hi, c in (("north", (-26, 0.4, 0), (-0.2, 40, 12.5), (0.52, 0.47, 0.40)),
                            ("olympia", (-30, -44, 0), (17.5, -20, 15.0), (0.30, 0.16, 0.10)),
                            ("east", (W - 40, D + 2.6, 0), (W - 1.0, D + 45, 11.0), (0.44, 0.44, 0.42))):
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
        sky.sun_elevation = math.radians(48)
        sky.sun_rotation = math.radians(150)
        sky.sun_disc = False
        haze = nt.nodes.new("ShaderNodeMix")
        haze.data_type = "RGBA"
        haze.inputs[0].default_value = 0.55
        haze.inputs[7].default_value = (0.80, 0.80, 0.79, 1)
        nt.links.new(sky.outputs[0], haze.inputs[6])
        path = nt.nodes.new("ShaderNodeLightPath")
        see = nt.nodes.new("ShaderNodeMix")                     # but the camera sees it blue
        see.data_type = "RGBA"
        nt.links.new(path.outputs["Is Camera Ray"], see.inputs[0])
        nt.links.new(haze.outputs[2], see.inputs[6])
        nt.links.new(sky.outputs[0], see.inputs[7])
        nt.links.new(see.outputs[2], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 0.62
        d = bpy.data.lights.new("sun", "SUN")
        d.energy, d.color, d.angle = 4.6, (1.0, 0.93, 0.82), math.radians(0.53)
        o = bpy.data.objects.new("sun", d)
        scene.collection.objects.link(o)
        # early afternoon, the sun high in the south-south-west: both fronts lit (+x is south, -y west)
        o.rotation_euler = (-Vector((0.50, -0.52, 0.80))).to_track_quat("-Z", "Y").to_euler()
    else:
        bg.inputs["Color"].default_value = (0.010, 0.014, 0.040, 1)
        bg.inputs["Strength"].default_value = 1.0
        for q in IG.lights():
            if q["kind"] == "rect":
                d = bpy.data.lights.new("a", "AREA")
                d.shape = "RECTANGLE"
                d.size, d.size_y = q["width"], q["height"]
                d.energy, d.color = q["lumens"] * 0.22, lin(q["colour"])
                o = bpy.data.objects.new("a", d)
                o.rotation_euler = Vector(q["aim"]).to_track_quat("-Z", "Y").to_euler()
                o.visible_camera = False
            else:
                d = bpy.data.lights.new("p", "POINT")
                d.energy, d.color = q["lumens"] * 0.12, lin(q["colour"])
                d.shadow_soft_size = 0.12
                o = bpy.data.objects.new("p", d)
            scene.collection.objects.link(o)
            o.location = q["at"]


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


def street_view(tilt, fov, head=90.0):
    """The solved Google camera on SE 2nd Avenue (ingraham.py), at its tilt, field and heading."""
    eye = Vector((30.59, -11.17, 2.02))
    t, h = math.radians(tilt - 90.0) - 0.013, math.radians(head - 90.0) + 0.032
    look = Vector((math.sin(h) * math.cos(t), math.cos(h) * math.cos(t), math.sin(t)))
    return tuple(eye), tuple(eye + look * 10), fov, (1491, 812)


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
    scene.view_settings.exposure = -0.9 if "night" not in name else 0.55
    scene.render.filepath = os.path.join(SHOTS, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", scene.render.filepath)


BARE = ("door", "carving", "lantern", "crown", "match", "match_up", "match_door", "match_crown")      # nothing of the street in these
VIEWS = {
    "day": ((W + 40.0, -50.0, 7.0), (W - 9.0, 6.0, 21.0), 52, (1500, 1350)),
    "front": ((MID, -95.0, 12.0), (MID, 0.0, 23.5), 33, (1400, 1300)),
    "street": ((W + 13.0, -12.5, 1.7), (W - 13.0, 6.0, 9.5), 72, (1500, 1050)),
    "door": ((MID + 1.6, -8.6, 1.7), (MID, 0.0, 4.0), 66, (1500, 1050)),
    "avenue": ((12.0, -8.0, 1.7), (34.0, 0.0, 6.0), 62, (1500, 1000)),
    "south": ((W + 11.5, 20.0, 1.7), (W, 27.0, 3.4), 66, (1500, 1000)),
    "crown": ((MID + 16.0, -30.0, 26.0), (MID + 7.0, 0.0, 41.0), 26, (1500, 1050)),
    "carving": ((MID + 1.0, -8.0, 7.4), (MID, 0.0, 7.6), 40, (1400, 1100)),
    "lantern": ((MID + 5.2, -3.6, 3.0), (MID + 3.4, 0.0, 3.4), 40, (1200, 1200)),
    "aerial": ((W + 62.0, -66.0, 92.0), (W / 2 + 2, D / 2 - 4, 24.0), 36, (1500, 1200)),
    "match": street_view(90, 90),
    "match_up": street_view(135, 90),
    "match_door": street_view(103, 40),
    "match_crown": street_view(158, 30),
}


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if "--reuse" in args:                                      # pictures only, of the geometry last written
        d = np.load(IG.GEOMETRY)
        data = {k[:-2]: [d[k[:-2] + t].astype(float) for t in ("_P", "_N", "_C", "_U")] for k in d.files if k.endswith("_P")}
    else:
        model()
        data = G.arrays()
        to_kerb(data)
        export(data)
    if "--render" not in args:
        return
    os.makedirs(SHOTS, exist_ok=True)
    wanted = [a for a in args if not a.startswith("--")]
    samples = 20 if "--draft" in args else 128
    scene.render.resolution_percentage = 50 if "--draft" in args else 100
    for night in (False, True):
        names = [w for w in wanted if w.startswith("night") == night]
        if not names:
            continue
        picture_scene(data, night, any(w.replace("night_", "") not in BARE for w in names))
        for name in names:
            view = name[6:] if name.startswith("night_") else ("day" if name == "night" else name)
            camera(*VIEWS[view])
            render(name, samples)
    if "--draft" not in args:
        picture_scene(data, False)
        camera(*VIEWS["day"])
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SHOTS, "ingraham.blend"), compress=True)


main()
