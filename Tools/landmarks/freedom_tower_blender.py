"""Models the Freedom Tower (freedom_tower.py has its dimensions and sources) in Blender and writes
what the game takes: triangles by landmark material with their colours.

  blender -b --factory-startup -P Tools/landmarks/freedom_tower_blender.py [-- --render day night street match ...]

Writes models/freedom_tower_geo.npz and, with --render, pictures of exactly that data to
Saved/Landmarks/freedom_tower/, and freedom_tower.blend there (--save), to look round it.
--draft: small and quick; --reuse: pictures of the geometry last written; --only a,b: just those parts.

It works about the front's middle (x north, y west into the lot, z up; the front faces -y) and moves
to freedom_tower.py's frame at the end. A Face has u along it to the viewer's right, v up and d out
from it; sides are numbered 0 east (the front), 1 north, 2 west, 3 south. What repeats is made once
by part() and set in place by put(). The toolkit's first half follows courthouse_blender.py.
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
import freedom_tower as FT  # noqa: E402
from kit import lin  # noqa: E402

PROJECT = os.path.dirname(os.path.dirname(HERE))
SHOTS = os.path.join(PROJECT, "Saved", "Landmarks", "freedom_tower")
TEX = os.path.join(HERE, "models", "dyer_tex")
OWN_TEX = os.path.join(HERE, "models", "freedom_tex")
GROUND_TEX = os.path.join(PROJECT, "Tools", "textures", "ground")

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
RNG = random.Random(1925)
PI = math.pi
GRAIN = 3.0                        # the keystone scan laid finer: cast stone
_LIN = {}
_TEXT = {}
_PROPS = {}
BULK = {}
LIT = 0.16
PANE = (170, 190, 200)
BLINDS = (84, 12, 4)               # the odds of a dark room, a blind, a curtain behind a part's panes
FINE = [(0.0, -0.016, None), (0.008, 0.0, None)]
SCORED = [(0.0, -0.022, None), (0.016, 0.0, None)]
TREES = {"IslandTree0%d" % i: "island_tree_0%d" % i for i in (1, 2, 3)}
NEIGHBOURS = []
_H = np.random.RandomState(7).rand(4096)


# --- The toolkit ------------------------------------------------------------------------------------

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


def vn(x):
    """Value noise in one direction, 0..1."""
    i = math.floor(x)
    f = x - i
    f = f * f * (3 - 2 * f)
    return _H[i % 4096] * (1 - f) + _H[(i + 1) % 4096] * f


def streak(u):
    """Runs of dirty water down a ledge: 0..1, in narrow columns gathered in patches."""
    return min(1.0, max(0.0, (0.40 * vn(u * 0.9 + 11) + 0.35 * vn(u * 4.1 + 71) + 0.25 * vn(u * 11.0 + 401) - 0.40) * 2.6))


def dirty(c, f, to=FT.GRIME):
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


def part(make, *a, **k):
    """What make(F, ...) builds on a face at the origin: {kind: arrays}, for put()."""
    global G
    keep, G = G, Geo()
    make(Face((0, 0, 0), (1, 0)), *a, **k)
    out, G = G.arrays(), keep
    return out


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
            style = RNG.choices(("dark", "blind", "curtain"), BLINDS)[0]
            for i in range(0, len(C), 6):
                if C[i, 3] == 0.9:                             # (a lantern's glass keeps its own)
                    C[i:i + 6, 3] = room(lit, style)
        else:
            C[:, :3] *= tint
        shift = np.array([o[0] * (1 if abs(F.U[0]) > 0.5 else 0) + o[1], o[2]]) * (GRAIN if kind == "Stone" else 1.0)
        BULK.setdefault(kind, []).append((P @ M.T + o, N @ M.T, C, U + shift % 7.0))


def between(a, b, seed=0.0):
    ln = math.hypot(b[0] - a[0], b[1] - a[1])
    return Face((a[0], a[1], 0), ((b[0] - a[0]) / ln, (b[1] - a[1]) / ln), a[0] * 3.1 + a[1] * 1.7 + 90 + seed), ln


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


def joints(keys, target):
    """Courses between the levels that must be joints."""
    out = [keys[0]]
    for a, b in zip(keys[:-1], keys[1:]):
        n = max(1, int(round((b - a) / target)))
        out += [a + (b - a) * (i + 1) / n for i in range(n)]
    return out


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


def casement(F, w, h, lights=2, cols=2, rows=4, transom=None, mull=0.11, edge=0.055, lattice=False):
    """In an opening w by h, foot at v = 0, glass a little behind d = 0. lights: how many side by side, or
    their widths; transom: the height of the bar with a row of panes over it."""
    fc, sc = FT.FRAME, FT.SASH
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


def baluster(F, h=0.72, c=None):
    c = L(c or FT.TERRA)
    k = h / 0.72
    spin(F, [(0.075, 0.0), (0.075, 0.05 * k), (0.045, 0.08 * k), (0.082, 0.22 * k), (0.078, 0.30 * k), (0.040, 0.50 * k), (0.038, 0.56 * k), (0.062, 0.60 * k), (0.045, 0.63 * k), (0.075, 0.67 * k), (0.075, h)], c, 8)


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


def block_(x0, x1, y0, y1, z0, z1, c, alpha=0.4, kind="Stucco"):
    F = Face((x0, y0, 0), (1, 0))
    F.bar(kind, 0, x1 - x0, z0, z1, -(y1 - y0), 0, c, alpha, "FLRTK")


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
    elif kind == "Trowel":
        c, n = (os.path.join(OWN_TEX, "trowel_%s.png" % q) for q in "cn")
        base = g.times(colour, g.math("ADD", 0.25, g.math("MULTIPLY", grey(g, g.image(c, per=3.0)), 0.75)))
        g.link(g.normal(n, 3.0, 1.0), b.inputs["Normal"])
        b.inputs["Roughness"].default_value = 0.88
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
        blind = g.times(rgb(0.52, 0.47, 0.38), slat)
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


def set_out_props():
    """The game's props where courthouse.props() puts them, from their source models."""
    pieces = os.path.join(PROJECT, "Saved", "Props", "pieces")
    with open(os.path.join(PROJECT, "Content", "Data", "props.json")) as f:
        table = {q["name"]: q for q in json.load(f)["kinds"]}
    for p in FT.props():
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


G = Geo()


# --- More tools: faces, sheets of stucco, mouldings on a face ----------------------------------------------
def side(k, h, cy=FT.AY):
    """Side k of something centred on the tower's axis, h out from it."""
    ux, uy = FT.ALONG[k]
    return Face((uy * h, cy - ux * h, 0), (ux, uy), 100.0 * k + h)


FRONT = Face((0, 0, 0), (1, 0), 3.0)
NORTH_ = Face((FT.C, 0, 0), (0, 1), 240.0)              # u = back from the corner
SOUTH_ = Face((-FT.C, 0, 0), (0, -1), 410.0)            # u = -(back from the corner)


def grid(lo, hi, marks, cell):
    q = sorted({round(lo, 5), round(hi, 5)} | {round(m, 5) for m in marks if lo < m < hi})
    out = [q[0]]
    for a, b in zip(q[:-1], q[1:]):
        n = max(1, int(math.ceil((b - a) / cell - 1e-6)))
        out += [a + (b - a) * (i + 1) / n for i in range(n)]
    return out


def mottled(F, c, tops=(), foot=None, much=0.30):
    """The wall's own colour at (u, v): patches, weather under the ledges, runs, a grey foot."""
    c = L(c) if isinstance(c, tuple) else c
    w = weather(F, tops, foot, much)

    def f(u, v):
        s = u + F.seed
        k = 1 + 0.07 * (vn(s * 0.55 + 3 * vn(v * 0.35 + 9)) - 0.5) + 0.06 * (vn(v * 0.62 + 5 * vn(s * 0.27 + 31) + 60) - 0.5)
        return dirty(c * k, w(u, v))
    return f


def sheet(F, u0, u1, v0, v1, holes=(), colour=FT.STUCCO, kind="Trowel", cell=0.7, tops=(), foot=None, much=0.30, d=0.0, alpha=0.3, deep=None, sides="LRTB"):
    """A plain wall with square holes [(u0, u1, v0, v1)], its colour changing over it."""
    us, vs = grid(u0, u1, [h[i] for h in holes for i in (0, 1)], cell), grid(v0, v1, [h[i] for h in holes for i in (2, 3)], cell)
    col = mottled(F, colour, tops, foot, much)
    C = {(i, j): col(u, v) for i, u in enumerate(us) for j, v in enumerate(vs)}
    for i in range(len(us) - 1):
        for j in range(len(vs) - 1):
            um, vm = (us[i] + us[i + 1]) / 2, (vs[j] + vs[j + 1]) / 2
            if any(h[0] < um < h[1] and h[2] < vm < h[3] for h in holes):
                continue
            F.poly(kind, [(us[i], vs[j], d), (us[i + 1], vs[j], d), (us[i + 1], vs[j + 1], d), (us[i], vs[j + 1], d)],
                   [C[i, j], C[i + 1, j], C[i + 1, j + 1], C[i, j + 1]], alpha)
    if deep:
        for h in holes:
            jambs(F, *h[:4], d, d - deep, colour, kind, sides)


def jambs(F, u0, u1, v0, v1, d0, d1, colour, kind="Trowel", sides="LRTB"):
    c = L(colour) if isinstance(colour, tuple) else colour
    q = {"L": ([(u0, v0), (u0, v1)], (1, 0, 0)), "R": ([(u1, v0), (u1, v1)], (-1, 0, 0)), "T": ([(u0, v1), (u1, v1)], (0, -1, 0)), "B": ([(u0, v0), (u1, v0)], (0, 1, 0))}
    for s in sides:
        (a, b), w = q[s]
        F.poly(kind, [(*a, d0), (*b, d0), (*b, d1), (*a, d1)], [c * 0.95, c * 0.95, c * 0.82, c * 0.82], 0.3, want=w)


def fill(F, box, loop, colour, kind="Trowel", d=0.0, deep=0.4, alpha=0.3, rim=None):
    """The part of a wall round an opening of any shape inside a square hole, and the opening's sides."""
    u0, u1, v0, v1 = box
    col = mottled(F, colour) if not callable(colour) else colour
    F.shape(kind, [[(u0, v0), (u1, v0), (u1, v1), (u0, v1)], loop], d, col, alpha)
    tunnel(F, loop, d, d - deep, rim or colour, kind)


def tunnel(F, loop, d0, d1, colour, kind="Stone", smooth=True, alpha=0.2):
    """The sides of an opening: loop anticlockwise, seen from inside it."""
    m = len(loop)
    c = L(colour) if isinstance(colour, tuple) else (colour(loop[0][0], loop[0][1]) if callable(colour) else colour)
    ns = []
    for i in range(m):
        a, b = loop[i], loop[(i + 1) % m]
        l = math.hypot(b[0] - a[0], b[1] - a[1]) or 1
        ns.append(((a[1] - b[1]) / l, (b[0] - a[0]) / l))
    for i in range(m):
        a, b = loop[i], loop[(i + 1) % m]
        na, nb = ns[i], ns[i]
        if smooth:
            for j, w in ((i - 1, 0), ((i + 1) % m, 1)):
                if ns[j][0] * ns[i][0] + ns[j][1] * ns[i][1] > 0.75:
                    q = (ns[j][0] + ns[i][0], ns[j][1] + ns[i][1])
                    if w:
                        nb = q
                    else:
                        na = q
        F.poly(kind, [(*a, d0), (*b, d0), (*b, d1), (*a, d1)], [c * 0.94, c * 0.94, c * 0.80, c * 0.80], alpha,
               normals=[(*na, 0), (*nb, 0), (*nb, 0), (*na, 0)], want=(*ns[i], 0))


def arch_loop(uc, half, v0, spring, n=20):
    """An arched opening's outline, anticlockwise."""
    return [(uc - half, v0), (uc + half, v0)] + [(uc + half * math.cos(PI * i / n), spring + half * math.sin(PI * i / n)) for i in range(n + 1)]


def bev(F, u0, u1, v0, v1, d0, d1, colour, b=0.014, kind="Stone", alpha=0.2, faces="LRTB", tint=0.04, wear=0.0):
    """A block with bevelled front edges, standing from d0 out to d1."""
    c = tone(colour, tint, 0.012)
    top, bot = dirty(c, wear), c
    F.poly(kind, [(u0 + b, v0 + b, d1), (u1 - b, v0 + b, d1), (u1 - b, v1 - b, d1), (u0 + b, v1 - b, d1)], [bot, bot, top, top], alpha)
    for s, q, w in (("L", [(u0, v0, d1 - b), (u0 + b, v0 + b, d1), (u0 + b, v1 - b, d1), (u0, v1, d1 - b)], (-1, 0, 1)), ("R", [(u1 - b, v0 + b, d1), (u1, v0, d1 - b), (u1, v1, d1 - b), (u1 - b, v1 - b, d1)], (1, 0, 1)),
                    ("T", [(u0 + b, v1 - b, d1), (u1 - b, v1 - b, d1), (u1, v1, d1 - b), (u0, v1, d1 - b)], (0, 1, 1)), ("B", [(u0, v0, d1 - b), (u1, v0, d1 - b), (u1 - b, v0 + b, d1), (u0 + b, v0 + b, d1)], (0, -1, 1))):
        F.poly(kind, q, c * (0.93 if s != "T" else 1.0), alpha, want=w)
    q = {"L": ([(u0, v0), (u0, v1)], (-1, 0, 0)), "R": ([(u1, v0), (u1, v1)], (1, 0, 0)), "T": ([(u0, v1), (u1, v1)], (0, 1, 0)), "B": ([(u0, v0), (u1, v0)], (0, -1, 0))}
    for s in faces:
        (a, e), w = q[s]
        F.poly(kind, [(*a, d0), (*e, d0), (*e, d1 - b), (*a, d1 - b)], [c * 0.86, c * 0.86, c * 0.97, c * 0.97] if s != "T" else dirty(c, wear + 0.1), alpha, want=w)


def mould(F, u0, u1, prof, colour, back=0.02, d=0.0, ends=(True, True), wear=0.35, base=0.02, step=0.5, kind="Stone", alpha=0.22):
    """A moulding across a face from u0 to u1, profile [(d, z)] going up, turned back to the wall at its ends."""
    P = lambda u, q: tuple(F.p(u, 0, q)[:2])  # noqa: E731
    pts = ([P(u0, -back)] if ends[0] else []) + [P(u0, d), P(u1, d)] + ([P(u1, -back)] if ends[1] else [])
    ring(pts, prof, colour, False, step, wear, kind, alpha, base, seed=F.seed + u0, caps=not (ends[0] and ends[1]))


def lifted(prof, z):
    return [(d, v + z) for d, v in prof]


def sweep(F, pts, prof, colour, d=0.0, closed=False, kind="Stone", alpha=0.2, wear=0.0, scale=None, caps=False):
    """A moulding along any line on a face: pts [(u, v)] run so that the way out is on their right;
    prof [(out, d)] from the inside out. scale: a depth factor at each point."""
    pts = [np.array(p, float) for p in pts]
    m = len(pts)
    segs = m if closed else m - 1
    ns = []
    for i in range(segs):
        t = pts[(i + 1) % m] - pts[i]
        t /= max(np.linalg.norm(t), 1e-9)
        ns.append(np.array([t[1], -t[0]]))
    path = []
    for i in range(m):
        p, q = (ns[i - 1], ns[i % segs]) if closed or 0 < i < m - 1 else (ns[0],) * 2 if i == 0 else (ns[-1],) * 2
        k = (p + q) / max(0.35, 1 + p @ q)
        path.append((pts[i], k))
    c0 = L(colour) if isinstance(colour, tuple) else colour
    pn = profile_normals([(q[1], q[0]) for q in prof])               # (its (nd, nv) are (d, out) here)
    sc = scale or [1.0] * m
    for i in range(segs):
        j = (i + 1) % m
        for a in range(len(prof) - 1):
            q, no, cs = [], [], []
            for (P, k), s, b, e in ((path[i], sc[i], a, 0), (path[i], sc[i], a + 1, 1), (path[j], sc[j], a + 1, 1), (path[j], sc[j], a, 0)):
                o, dd = prof[b]
                x = P + k * o
                q.append((x[0], x[1], d + dd * s))
                nd, nv = pn[a][e]
                nn = k / max(np.linalg.norm(k), 1e-9)
                no.append((nn[0] * nv, nn[1] * nv, nd + 1e-9))
                cs.append(dirty(c0, wear * streak(x[0] * 1.3 + x[1] * 0.4 + F.seed) + (0.15 if nv > 0.8 and nn[1] > 0.5 else 0)))
            F.poly(kind, q, cs, alpha, normals=no, want=tuple(sum(v[t] for v in no) for t in range(3)))
    if caps and not closed:
        for (P, k), s, w in ((path[0], sc[0], -1), (path[-1], sc[-1], 1)):
            loop = [(o, dd) for o, dd in prof] + [(prof[-1][0], 0.0), (prof[0][0], 0.0)]
            nn = (-k[1] * w, k[0] * w)
            for t in tessellate_polygon([[Vector((o, dd, 0)) for o, dd in loop]]):
                F.poly(kind, [(P[0] + k[0] * loop[b][0], P[1] + k[1] * loop[b][0], d + loop[b][1] * s) for b in t], c0 * 0.92, alpha, want=(*nn, 0))


def smooth_line(pts, n=6):
    """A Catmull-Rom curve through points."""
    P = [np.array(p, float) for p in pts]
    P = [2 * P[0] - P[1]] + P + [2 * P[-1] - P[-2]]
    out = [tuple(P[1])]
    for i in range(1, len(P) - 2):
        a, b, c, d = P[i - 1:i + 3]
        for k in range(1, n + 1):
            t = k / n
            out.append(tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)))
    return out


def frame(F, w, h, wide, prof, colour, ears=0.0, foot=True, **k):
    """An architrave round an opening w by h (foot at v = 0), with ears at its head if asked."""
    a = w / 2
    pts = [(-a, 0.0), (-a, h), (a, h), (a, 0.0)] if not foot else [(-a, 0.0), (-a, h), (a, h), (a, 0.0)]
    sweep(F, pts[::-1], prof, colour, closed=foot, **k)              # out is on the right going anticlockwise about the hole
    if ears:
        for s in (-1, 1):
            x = sorted((s * (a + wide), s * (a + wide + ears)))
            bev(F, x[0], x[1], h - 0.30, h + wide, 0, prof[1][1], colour, 0.012)


# --- Ornament ---------------------------------------------------------------------------------------------------
def shell(F, w, h, high=0.10, colour=FT.STONE):
    """A scallop, its hinge at (0, 0), fanned upward between two little scrolls."""
    def height(X, Y):
        x, y = (X - 0.5) * w, Y * h
        r, a = np.hypot(x / (w * 0.40), (y - 0.10 * h) / (h * 0.86)), np.arctan2(y - 0.1 * h, x)
        Z = np.where((r < 1) & (y > 0.05 * h), high * (0.45 + 0.35 * r) * (0.72 + 0.28 * np.abs(np.sin(a * 5.5))), 0)
        for s in (-1, 1):
            Z = np.maximum(Z, coil(x * s, y, w * 0.38, 0.22 * h, 0.17 * h, 1.2, 2.4, -1, 0.07 * h, high * 0.8))
        return np.maximum(Z, high * 0.9 * np.sqrt(np.clip(1 - (x / (0.10 * w)) ** 2 - ((y - 0.14 * h) / (0.14 * h)) ** 2, 0, None)))
    F.relief("Stone", -w / 2, 0, w, h, height, 26, 16, -0.012, colour, 0.2)


def cartouche(F, w, h, high, colour, nu=34, nv=44):
    """A shield in a scrolled, curling frame."""
    def height(X, Y):
        x, y = (X - 0.5) * w, (Y - 0.5) * h
        e = np.sqrt((x / (0.30 * w)) ** 2 + ((y + 0.02 * h) / (0.34 * h)) ** 2)
        Z = np.where(e < 1, high * (0.42 + 0.34 * np.sqrt(np.clip(1 - e ** 2, 0, 1))), 0)
        a = np.arctan2(y, x)
        R = 1.30 + 0.10 * np.cos(4 * a) + 0.05 * np.cos(8 * a + 0.7)
        Z = np.maximum(Z, high * np.sqrt(np.clip(1 - ((e - 1.0 - (R - 1) / 2) / 0.24) ** 2, 0, None)) * (0.62 + 0.04 * np.cos(10 * a)))
        ax = np.abs(x)
        for cx, cy, r, st, hd in ((0.30, 0.36, 0.13, 3.4, 1), (0.34, -0.10, 0.11, 2.0, -1), (0.22, -0.38, 0.11, 2.6, 1), (0.10, 0.43, 0.08, 0.5, -1)):
            Z = np.maximum(Z, coil(ax, y, cx * w, cy * h, r * w, 1.0, st, hd, 0.042 * w, high * 0.55))
        return np.maximum(Z, high * 0.8 * np.sqrt(np.clip(1 - (x / (0.09 * w)) ** 2 - ((y - 0.43 * h) / (0.07 * h)) ** 2, 0, None)))

    def mask(X, Y):
        return ((X - 0.5) / 0.52) ** 2 + ((Y - 0.5) / 0.52) ** 2 < 1.12
    F.relief("Stone", -w / 2, -h / 2, w, h, height, nu, nv, -0.02, colour, 0.2, mask)
    if h > 1.0:
        shell(Face(F.p(0, 0.30 * h, high * 0.45), F.U), 0.55 * w, 0.24 * h, high * 0.6, colour)


def leafage(F, w, h, high, colour, nu, nv, seed=0, mask=None, big=0.30):
    """A field of acanthus scrolls, each with its rosette, and leaves between."""
    r = random.Random(seed)
    n = max(1, int(round(max(w, h) / (big * 1.9))))
    up = h > w

    def height(X, Y):
        x, y = X * w, Y * h
        Z = np.zeros_like(x)
        for i in range(n):
            t = (i + 0.5) / n
            cx, cy = (w * (0.5 + 0.12 * (-1) ** i), h * t) if up else (w * t, h * (0.5 + 0.10 * (-1) ** i))
            q = min(big, 0.44 * min(w, h)) * r.uniform(0.9, 1.05)
            Z = np.maximum(Z, coil(x, y, cx, cy, q * 0.95, 1.35, r.uniform(0, 6), (-1) ** i, 0.24 * q, high * 0.85))
            Z = np.maximum(Z, rosette(x, y, cx, cy, q * 0.42, high, 6))
            for k in range(6):
                a = k * 1.05 + i
                dx, dy = x - cx - 1.18 * q * math.cos(a), y - cy - 1.18 * q * math.sin(a)
                ca, sa = math.cos(a + 0.8), math.sin(a + 0.8)
                Z = np.maximum(Z, high * 0.75 * np.sqrt(np.clip(1 - ((dx * ca + dy * sa) / (0.34 * q)) ** 2 - ((-dx * sa + dy * ca) / (0.15 * q)) ** 2, 0, None)))
        return Z
    F.relief("Stone", 0, 0, w, h, height, nu, nv, -0.004, colour, 0.2, mask)


def garland(F, h, w=0.22, colour=FT.STONE, seed=3):
    """Fruit and leaves hung down a strip, top at v = 0."""
    r = random.Random(seed)
    n = int(h / 0.085)
    c = L(colour)
    for i in range(n):
        v = -h * (i + 0.5) / n
        fat = 0.5 + 0.5 * math.sin(PI * min(1, (i + 1) / n * 1.15))
        for s in (-1, 0, 1):
            q = 0.050 * (0.8 + 0.5 * fat) * r.uniform(0.85, 1.1)
            lathe_out(F, s * w * 0.30 * fat + r.uniform(-0.01, 0.01), v, [(q, 0.0), (q, 0.03 + 0.03 * fat), (q * 0.7, 0.06 + 0.045 * fat), (0, 0.075 + 0.05 * fat)], c * r.uniform(0.88, 1.05), "Stone", 6, 0.2)


def obelisk(F, h=2.0, w=0.62, colour=FT.STONE):
    """On a moulded block: four balls, a flared slab, a tapering needle and a ball at its tip. Centred on d = 0."""
    c = L(colour)
    a = w / 2
    F.bar("Stone", -a * 0.92, a * 0.92, 0.0, 0.07, -a * 0.92, a * 0.92, c, 0.2, "FLRKTB")
    r = 0.085 * w / 0.62
    x0 = a * 0.62
    for u in (-x0, x0):
        for d in (-x0, x0):
            q = Face(F.p(u, 0, d), (F.U[0], F.U[1]))
            spin(q, [(0.0, 0.07)] + [(r * math.sin(t), 0.07 + r - r * math.cos(t)) for t in (0.6, 1.1, 1.6, 2.2, 2.7)] + [(0.0, 0.07 + 2 * r)], c, 7)
    z = 0.07 + 2 * r - 0.01
    levels = [(a, z), (a, z + 0.05), (a * 0.80, z + 0.10), (a * 0.66, z + 0.17), (a * 0.17, h - 0.17), (0.0, h - 0.12)]
    G_ = [(F.p(0, 0, 0)[0], F.p(0, 0, 0)[1])]
    F.bar("Stone", -a, a, z, z + 0.001, -a, a, c * 0.8, 0.2, "B")
    for (a0, z0), (a1, z1) in zip(levels[:-1], levels[1:]):
        k0, k1 = c * (0.93 if z0 < z + 0.2 else 1.0), c * (0.88 if z1 > h - 0.3 else 1.0)
        for s in range(4):
            cs, sn = ((1, 0), (0, 1), (-1, 0), (0, -1))[s]
            q = [(-a0, z0, a0), (a0, z0, a0), (a1, z1, a1), (-a1, z1, a1)]
            q = [(x * cs + y_ * sn, zz, -x * sn + y_ * cs) for x, zz, y_ in q]
            F.poly("Stone", q, [k0, k0, k1, k1], 0.2, want=(sn, (a0 - a1) / max(z1 - z0, 1e-3), cs))
    q = Face(F.p(0, 0, 0), (F.U[0], F.U[1]))
    b = 0.085 * w / 0.62
    spin(q, [(0.0, h - 2 * b)] + [(b * math.sin(t), h - b - b * math.cos(t)) for t in (0.5, 1.0, 1.57, 2.1, 2.65)] + [(0.0, h)], c, 9)


def urn(F, h=1.9, colour=FT.TRIM):
    """The lantern's finials: a fat ribbed gadroon and a slim neck."""
    k = h / 1.9
    prof = [(0.26, 0), (0.26, 0.08), (0.17, 0.12), (0.16, 0.26), (0.24, 0.34)] + curve((0.24, 0.34), (0.42, 0.62), 0.12, 3) + curve((0.42, 0.62), (0.36, 0.86), 0.35, 4) + curve((0.36, 0.86), (0.14, 0.98), 0.1, 3) + \
        [(0.12, 1.06), (0.10, 1.40), (0.13, 1.52), (0.19, 1.56), (0.19, 1.62), (0.10, 1.68), (0.11, 1.78), (0.06, 1.87), (0.0, 1.9)]
    spin(F, [(r * k, z * k) for r, z in prof], L(colour), 16)


def corinthian(F, r, h, colour, full=True):
    """A bell in two tiers of curling leaves, corner scrolls and a hollow-sided abacus, foot at v = 0."""
    c = L(colour)
    a0, a1 = (0, 2 * PI) if full else (-PI / 2, PI / 2)
    spin(F, [(r * 1.0, 0.0), (r * 1.10, 0.02 * h), (r * 1.10, 0.06 * h), (r * 0.98, 0.08 * h), (r * 0.98, 0.45 * h), (r * 1.12, 0.72 * h), (r * 1.28, 0.86 * h)], c * 0.80, 18, a0, a1)
    n = 8 if full else 5
    for lv, (z, hh, rr, w) in enumerate(((0.07, 0.36, 1.0, 0.40), (0.10, 0.60, 1.04, 0.36))):
        for i in range(n):
            t = a0 + (a1 - a0) * (i + 0.5 * lv) / (n if full else n - 1)
            if not full and t > a1 + 0.01:
                continue
            acanthus(F, t, z * h, hh * h, r * rr, w * r, c)
    for q in ((PI / 4, 3 * PI / 4, 5 * PI / 4, 7 * PI / 4) if full else (-PI / 4 * 1.05, PI / 4 * 1.05)):
        ux, dx = math.sin(q), math.cos(q)
        path, rad = [], []
        for i in range(22):
            t = i / 21
            if t < 0.4:
                s = t / 0.4
                path.append((r * (1.0 + 0.45 * s ** 1.6), h * (0.50 + 0.33 * s)))
            else:
                a = PI * 0.75 - (t - 0.4) / 0.6 * 3.1 * PI
                R = 0.17 * h * (1 - 0.75 * (t - 0.4) / 0.6)
                path.append((r * 1.50 + R * math.cos(a), h * 0.76 + R * math.sin(a)))
            rad.append(0.040 * h * (1.2 - 0.6 * t))
        F.tube("Stone", [(o * ux, v, o * dx) for o, v in path], rad, c, 0.2, 5)
    for m in ((0, PI / 2, PI, 3 * PI / 2) if full else (0,)):               # the fleurons
        rr = r * 1.30
        F2 = Face(F.p(rr * math.sin(m), 0, rr * math.cos(m)), (F.U[0] * math.cos(m) - F.n[0] * math.sin(m), F.U[1] * math.cos(m) - F.n[1] * math.sin(m)))
        lathe_out(F2, 0, 0.90 * h, [(0.09 * h, -0.04), (0.10 * h, 0.03), (0.05 * h, 0.06), (0.0, 0.06)], c, "Stone", 8, 0.2)
    k = r * 1.62
    out = []
    for s in range(4 if full else 1):                                      # the abacus, its sides hollow
        m = s * PI / 2
        for i in range(6):
            t = -1 + 2 * i / 5
            u, d = k * 0.93 * t, k * (0.80 + 0.17 * t * t)
            out.append((u * math.cos(m) + d * math.sin(m), -u * math.sin(m) + d * math.cos(m)))
    if not full:
        out = [(-k * 0.93, 0.0)] + out + [(k * 0.93, 0.0)]
    for v0, v1, g0, g1 in ((0.86 * h, 0.92 * h, 0.95, 0.95), (0.92 * h, h, 0.97, 1.03)):
        m = len(out)
        for i in range(m if full else m - 1):
            a, b = out[i], out[(i + 1) % m]
            F.poly("Stone", [(a[0] * g0, v0, a[1] * g0), (b[0] * g0, v0, b[1] * g0), (b[0] * g1, v1, b[1] * g1), (a[0] * g1, v1, a[1] * g1)], c, 0.2, want=(a[0] + b[0], 0, a[1] + b[1]))
    for v, g, w in ((0.86 * h, 0.95, -1), (h, 1.03, 1)):
        for t in tessellate_polygon([[Vector((q[0], q[1], 0)) for q in out]]):
            F.poly("Stone", [(out[i][0] * g, v, out[i][1] * g) for i in t], c * 0.9, 0.2, want=(0, w, 0))


def acanthus(F, t, z, h, r, w, c):
    """One leaf of a capital: ribbed, notched, its tip curled over."""
    rows = []
    for i in range(8):
        q = i / 7
        out = r * (1.02 + 0.05 * q) + (0.30 * r * max(0, q - 0.45) ** 1.5 * 2.2)
        v = z + h * (q if q < 0.86 else 0.86 + 0.5 * (q - 0.86) - 6 * (q - 0.86) ** 2)
        half = w * (0.72 + 0.35 * math.sin(PI * min(1, q + 0.15))) * (0.55 if i == 7 else 1) * (1.0 if i % 2 else 0.84)
        rows.append((out, v, half))
    ribs = ((-1, -0.035, 0.74), (-0.5, 0.004, 0.96), (-0.22, -0.010, 0.82), (0, 0.028, 1.06), (0.22, -0.010, 0.82), (0.5, 0.004, 0.96), (1, -0.035, 0.74))
    for (o0, v0, w0), (o1, v1, w1) in zip(rows[:-1], rows[1:]):
        for (a, la, ca), (b, lb, cb) in zip(ribs[:-1], ribs[1:]):
            q = []
            for o, v, k, l_ in ((o0, v0, a * w0, la), (o0, v0, b * w0, lb), (o1, v1, b * w1, lb), (o1, v1, a * w1, la)):
                l_ = l_ * r / 0.3
                q.append(((o + l_) * math.sin(t) + k * math.cos(t), v, (o + l_) * math.cos(t) - k * math.sin(t)))
            F.poly("Stone", q, [c * ca, c * cb, c * cb, c * ca], 0.2, want=(math.sin(t), 0.1, math.cos(t)))


def flat_capital(F, w, h, colour):
    """A pilaster's capital: the same leaves, laid against the wall."""
    c = L(colour)

    def height(X, Y):
        x, y = (X - 0.5) * w * 1.30, Y * h
        Z = np.zeros_like(x) + 0.015
        for n, y0, hh, z in ((3, 0.05, 0.40, 0.09), (4, 0.10, 0.62, 0.065)):
            for i in range(n):
                cx = (i - (n - 1) / 2) * w / 3.05
                q = np.clip((y - y0 * h) / (hh * h), 0, 1)
                wide = w * 0.165 * (0.75 + 0.4 * np.sin(PI * q)) * (0.88 + 0.12 * np.abs(np.sin(q * 13)))
                e = 1 - ((x - cx) / wide) ** 2
                Z = np.maximum(Z, np.where((y > y0 * h) & (y < (y0 + hh) * h), z * (0.55 + 0.75 * q ** 2) * np.sqrt(np.clip(e, 0, None)) * (0.85 + 0.15 * np.cos((x - cx) / wide * 9)), 0))
        ax = np.abs(x)
        Z = np.maximum(Z, coil(ax, y, w * 0.50, 0.74 * h, 0.13 * h, 1.5, 2.6, -1, 0.05 * h, 0.13))
        Z = np.maximum(Z, coil(ax, y, w * 0.12, 0.73 * h, 0.09 * h, 1.3, 0.6, 1, 0.035 * h, 0.09))
        Z = np.maximum(Z, rosette(x, y, 0, 0.89 * h, 0.09 * h, 0.12, 6))
        return Z
    F.relief("Stone", -w * 0.65, 0, w * 1.30, h * 0.87, height, 34, 26, 0.0, colour, 0.2)
    F.bar("Stone", -w * 0.56, w * 0.56, 0.0, 0.05 * h, 0, 0.05, c, 0.2, "FLRTB")
    bev(F, -w * 0.66, w * 0.66, 0.87 * h, h, -0.02, 0.17, colour, 0.02)


def bracket(F, w, h, out, colour):
    """A console: an S from the wall at its foot out to its full reach at the head (v = h)."""
    c = L(colour)
    prof = [(0.03, 0.0), (0.10 * out + 0.05, 0.02 * h)] + curve((0.10 * out + 0.05, 0.02 * h), (0.30 * out, 0.34 * h), 0.45, 5) + curve((0.30 * out, 0.36 * h), (out * 0.96, 0.80 * h), -0.28, 6) + [(out, 0.84 * h), (out, h)]
    pn = profile_normals(prof)
    for i in range(len(prof) - 1):
        (d0, v0), (d1, v1) = prof[i], prof[i + 1]
        n = [(0, pn[i][0][1], pn[i][0][0])] * 2 + [(0, pn[i][1][1], pn[i][1][0])] * 2
        for a, b, lift in ((-w / 2, -w / 5, 0), (-w / 5, w / 5, 0.012), (w / 5, w / 2, 0)):
            F.poly("Stone", [(a, v0, d0 + lift), (b, v0, d0 + lift), (b, v1, d1 + lift), (a, v1, d1 + lift)], c, 0.2, normals=n)
    loop = [(d, v) for d, v in prof] + [(0.0, h), (0.0, 0.0)]
    for t in tessellate_polygon([[Vector((d, v, 0)) for d, v in loop]]):
        for s in (-1, 1):
            F.poly("Stone", [(s * w / 2, loop[i][1], loop[i][0]) for i in t], c * 0.92, 0.2, want=(s, 0, 0))
    F.poly("Stone", [(-w / 2, h, 0), (w / 2, h, 0), (w / 2, h, out), (-w / 2, h, out)], c, 0.2, want=(0, 1, 0))


def quoins(F, u, s, v0, v1, d, colour, long=0.42, short=0.20, high=0.50, clear=()):
    """The ragged edge of a run of dressed stone: blocks long and short by turns, from u outwards (s = +-1)."""
    n = max(1, int(round((v1 - v0) / high)))
    p = (v1 - v0) / n
    for i in range(n):
        a, b = v0 + p * i, v0 + p * (i + 1)
        if any(a < q1 and b > q0 for q0, q1 in clear):
            continue
        x = sorted((u, u + s * (long if i % 2 else short)))
        bev(F, x[0], x[1], a + 0.004, b - 0.004, -0.02, d, colour, 0.012, faces="LTB" if s < 0 else "RTB", tint=0.05)


def sash(F, w, h, cols=2, rows=2, mid=True, deep=0.0, c=None):
    """A window in an opening w by h, foot at v = 0: a frame, two sashes one behind the other, bars, glass."""
    c = c or FT.FRAME
    e = 0.055
    for x0, x1, y0, y1, f in ((-w / 2, -w / 2 + e, 0, h, "FR"), (w / 2 - e, w / 2, 0, h, "FL"), (-w / 2, w / 2, 0, e, "FT"), (-w / 2, w / 2, h - e, h, "FB")):
        F.bar("Enamel", x0, x1, y0, y1, -0.10, 0, c, 0.42, f)
    parts_ = [(e, h / 2 + 0.02, -0.075, rows // 2 or 1), (h / 2 - 0.02, h - e, -0.045, rows - rows // 2 or 1)] if mid else [(e, h - e, -0.05, rows)]
    a, b = -w / 2 + e, w / 2 - e
    for y0, y1, d, rr in parts_:
        s = 0.045
        for x0, x1, v0, v1, f in ((a, a + s, y0, y1, "FR"), (b - s, b, y0, y1, "FL"), (a, b, y0, y0 + s, "FTB"), (a, b, y1 - s, y1, "FTB")):
            F.bar("Enamel", x0, x1, v0, v1, d - 0.035, d, c, 0.42, f)
        for i in range(1, cols):
            x = a + (b - a) * i / cols
            F.bar("Enamel", x - 0.012, x + 0.012, y0 + s, y1 - s, d - 0.03, d - 0.006, c, 0.42, "FLR")
        for i in range(1, rr):
            y = y0 + (y1 - y0) * i / rr
            F.bar("Enamel", a + s, b - s, y - 0.012, y + 0.012, d - 0.03, d - 0.006, c, 0.42, "FTB")
        t = RNG.uniform(-0.01, 0.01), RNG.uniform(-0.01, 0.01)
        F.poly("Glass", [(a, y0, d - 0.025), (b, y0, d - 0.025), (b, y1, d - 0.025), (a, y1, d - 0.025)], PANE, 0.9, normals=[(t[0], t[1], 1)] * 4)


def arched_sash(F, half, v0, spring, cols=4, rows=5, fan=5):
    """A window with a round head: frame, bars, a fan of them in the head."""
    c = FT.FRAME
    pts = arch_loop(0, half, v0, spring, 20)
    sweep(F, [(p[0], p[1]) for p in pts][::-1], [(-0.06, -0.10), (-0.06, 0.0), (0.0, 0.0)], c, closed=True, kind="Enamel", alpha=0.42)
    loop = [(p[0] * 0.995, p[1]) for p in pts]
    for t in tessellate_polygon([[Vector((q[0], q[1], 0)) for q in loop]]):
        F.poly("Glass", [(loop[i][0], loop[i][1], -0.07) for i in t], PANE, 0.9, want=(0, 0, 1))
    F.bar("Enamel", -half, half, spring - 0.035, spring + 0.035, -0.08, 0.0, c, 0.42, "FTB")
    for i in range(1, cols):
        x = -half + 2 * half * i / cols
        k = 0.030 if cols % 2 == 0 and i == cols // 2 else 0.013
        F.bar("Enamel", x - k, x + k, v0 + 0.05, spring - 0.03, -0.075, -0.015 if k < 0.02 else 0.0, c, 0.42, "FLR")
    for i in range(1, rows):
        y = v0 + (spring - v0) * i / rows
        F.bar("Enamel", -half + 0.05, half - 0.05, y - 0.013, y + 0.013, -0.075, -0.016, c, 0.42, "FTB")
    for i in range(1, fan):
        a = PI * i / fan
        F.tube("Enamel", [(half * 0.30 * math.cos(a), spring + half * 0.30 * math.sin(a), -0.04), (half * 0.96 * math.cos(a), spring + half * 0.96 * math.sin(a), -0.04)], 0.014, c, 0.42, 4)
    F.tube("Enamel", [(half * 0.30 * math.cos(PI * i / 10), spring + half * 0.30 * math.sin(PI * i / 10), -0.04) for i in range(11)], 0.014, c, 0.42, 4)


def scored(F, u0, u1, v0, v1, holes=(), ends=("c", "c"), colour=FT.STONE, high=0.55, length=1.15, tops=(), foot=0.0, deep=0.35, d=0.0):
    """Stucco scored and coloured as stone blocks."""
    O = F if d == 0 else Face(F.p(0, 0, d), F.U, F.seed)
    courses(O, u0, u1, joints([v0] + sorted({q for h in holes for q in h[2:4] if v0 < q < v1}) + [v1], high), list(holes), [], length, SCORED, colour, weather(F, tops, foot, 0.3), ends)
    for h in holes:
        reveal(O, *h, 0.0, -deep, colour)
    for v in (v0, v1):
        O.poly("Stone", [(u0, v, -0.2), (u1, v, -0.2), (u1, v, 0.0), (u0, v, 0.0)], L(colour) * 0.8, 0.2, want=(0, 1 if v == v0 else -1, 0))


def rail(F, u0, u1, z, h, colour, dies=(), t=0.30, d=0.0, gap=0.21, bal=None, ends=(True, True), panels=()):
    """A balustrade across a face: plinth, moulded rail, dies [(u0, u1)] and turned balusters between.
    panels: runs that are solid, with a sunk field."""
    c = colour
    a, b = d - t, d
    for prof in ([(0.0, z), (0.0, z + 0.13), (-0.025, z + 0.16)], [(-0.02, z + h - 0.21), (0.015, z + h - 0.19), (0.05, z + h - 0.12), (0.05, z + h - 0.04), (0.02, z + h)]):
        ring([tuple(F.p(u0, 0, a)[:2]), tuple(F.p(u0, 0, b)[:2]), tuple(F.p(u1, 0, b)[:2]), tuple(F.p(u1, 0, a)[:2])], prof, c, True, 0.6, 0.45, base=0.03, seed=F.seed + u0)
    for v, w in ((z + 0.16, 1), (z + h - 0.21, -1), (z + h, 1)):
        k = 0.02 if v > z + 1e-6 else 0
        F.poly("Stone", [(u0 + k, v, a + k), (u1 - k, v, a + k), (u1 - k, v, b - k), (u0 + k, v, b - k)], dirty(L(c), 0.18 if w > 0 else 0.05), 0.2, want=(0, w, 0))
    solid = sorted(list(dies) + list(panels))
    at_ = u0
    lo, hi = z + 0.16, z + h - 0.21
    for q in solid + [(u1, u1)]:
        ln = q[0] - at_
        if ln > 0.12:
            n = max(1, int(round(ln / gap)))
            for i in range(n):
                put(bal or BALUSTER, F, at_ + ln * (i + 0.5) / n, lo, (a + b) / 2, (hi - lo) / 0.72, RNG.uniform(0.94, 1.03))
        if q[1] > q[0]:
            bev(F, q[0], q[1], lo, hi, a + 0.02, b - 0.02, c, 0.01, faces="LR")
            F.poly("Stone", [(q[0], lo, a + 0.02), (q[1], lo, a + 0.02), (q[1], hi, a + 0.02), (q[0], hi, a + 0.02)], tone(c, 0.03), 0.2, want=(0, 0, -1))
            if q in panels or q[1] - q[0] > 0.3:
                m = 0.09
                frame_at(F, q[0] + m, q[1] - m, lo + m, hi - m, b - 0.02, c)
        at_ = q[1]


def frame_at(F, u0, u1, v0, v1, d, colour, wide=0.035, out=0.014, kind="Stone"):
    """A thin raised fillet round a field."""
    if u1 - u0 < 0.1 or v1 - v0 < 0.1:
        return
    sweep(F, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)][::1], [(-wide, 0.0), (-wide * 0.8, out), (-wide * 0.2, out), (0.0, 0.0)], colour, d, True, kind)


# --- Parts made once ------------------------------------------------------------------------------------------------
ARCHITRAVE = [(0.0, -0.02), (0.0, 0.055), (0.035, 0.065), (0.05, 0.04), (0.13, 0.05), (0.15, 0.09), (0.19, 0.10), (0.20, 0.08), (0.20, 0.0)]


def small_window(F):
    """The ground storey's: 0.68 by 1.0, an eared stone frame, a shell over it."""
    w, h = 0.68, FT.W1[1] - FT.W1[0]
    frame(F, w, h, 0.13, [(0.0, -0.02), (0.0, 0.05), (0.03, 0.06), (0.10, 0.06), (0.13, 0.03), (0.13, 0.0)], FT.STONE, 0.07)
    bev(F, -0.42, 0.42, h + 0.13, h + 0.19, 0, 0.09, FT.STONE, 0.01)
    put_here(SHELL_S, F, 0, h + 0.18, 0.0)
    F2 = Face(F.p(0, 0, -0.22), F.U)
    sash(F2, w, h, 1, 2)


def put_here(what, F, u, v, d=0.0, s=1.0, tint=1.0, mirror=False):
    """A part within a part: into the geometry in hand, not the pile."""
    global BULK
    keep, BULK = BULK, {}
    put(what, F, u, v, d, s, tint, mirror)
    for kind, chunks in BULK.items():
        e = G.d.setdefault(kind, ([], [], [], []))
        for P, N, C, U in chunks:
            if kind == "Glass":
                C = C.copy()
                C[:, 3] = 0.9
            for i, a in enumerate((P, N, C, U)):
                e[i].extend(list(a))
    BULK = keep


def tall_window(F):
    """The second storey's: 1.36 by 3.28, ragged jambs, a flat arch of long stones and a bracketed cornice."""
    w, h = 1.36, FT.W2[1] - FT.W2[0]
    c = FT.STONE
    a = w / 2
    n = 7
    for s in (-1, 1):
        for i in range(n):
            v0, v1 = h * i / n, h * (i + 1) / n
            x = sorted((s * a, s * (a + (0.36 if i % 2 else 0.22))))
            bev(F, x[0], x[1], v0 + 0.004, v1 - 0.004, -0.25, 0.055, c, 0.014, tint=0.05)
    k, top = 7, 0.56                                               # the flat arch
    for i in range(k):
        t0, t1 = -1 + 2 * i / k, -1 + 2 * (i + 1) / k
        q = [(a * t0 * 1.0, 0), (a * t1 * 1.0, 0), (a * t1 * 1.36, top), (a * t0 * 1.36, top)]
        d = 0.12 if i == k // 2 else 0.055 + 0.02 * (i % 2)
        cc = tone(c, 0.05)
        q = [(x + (0.004 if j in (0, 3) else -0.004), h + v) for j, (x, v) in enumerate(q)]
        F.poly("Stone", [(*p, d) for p in q], cc, 0.2)
        for j, wt in ((0, (0, -1, 0)), (1, (1, 0, 0)), (3, (-1, 0, 0))):
            p0, p1 = q[j], q[(j + 1) % 4]
            F.poly("Stone", [(*p0, -0.25 if j == 0 else 0), (*p1, -0.25 if j == 0 else 0), (*p1, d), (*p0, d)], cc * 0.86, 0.2, want=wt)
    z = h + top
    mould(F, -1.02, 1.02, [(0.05, z), (0.07, z + 0.05), (0.07, z + 0.12), (0.12, z + 0.15), (0.13, z + 0.19)] + [(x, z + 0.19 + y) for x, y in curve((0.13, 0), (0.27, 0.13), -0.3, 4)] + [(0.33, z + 0.33), (0.33, z + 0.40), (0.37, z + 0.45), (0.0, z + 0.49)], c, wear=0.55, base=0.10)
    for s in (-1, 1):
        put_here(BRACKET, Face(F.p(s * 0.93, 0, 0.0), F.U), 0, h + 0.10, 0.04, 0.95)
    F2 = Face(F.p(0, 0, -0.24), F.U)
    casement(F2, w, h, 2, 2, 5, 2.62, 0.09)


def square_window(F):
    """The third storey's: 1.36 by 1.62, an eared architrave with a shell on it."""
    w, h = 1.36, FT.W3[1] - FT.W3[0]
    frame(F, w, h, 0.20, ARCHITRAVE, FT.STONE, 0.10, foot=False)
    jambs(F, -w / 2, w / 2, 0, h, 0.0, -0.24, FT.STONE, "Stone", "LRT")
    bev(F, -0.80, 0.80, h + 0.20, h + 0.255, 0, 0.12, FT.STONE, 0.012, wear=0.3)
    put_here(SHELL, F, 0, h + 0.24, 0.02)
    F2 = Face(F.p(0, 0, -0.22), F.U)
    casement(F2, w, h, 2, 2, 4, None, 0.09)


def guttae(F):
    """Three pegs under the string course."""
    for i in (-1, 0, 1):
        bev(F, i * 0.085 - 0.032, i * 0.085 + 0.032, -0.17, 0.0, 0, 0.075, FT.STONE, 0.012)
    bev(F, -0.14, 0.14, -0.005, 0.05, 0, 0.09, FT.STONE, 0.01)


def dentil(F):
    """One of the great cornice's blocks: a small modillion."""
    bev(F, -0.115, 0.115, 0, 0.29, 0, 0.36, FT.STONE, 0.018, tint=0.0)
    bev(F, -0.085, 0.085, 0.04, 0.17, 0.35, 0.40, FT.STONE, 0.02, tint=0.0)


def pierced_panel(F, w=1.10, h=0.78):
    """The parapet's: scrolls and a ring cut right through a slab, in a frame."""
    c = L(FT.STONE)
    n, m = 40, 28
    a, d0, d1 = 0.045, -0.10, 0.0
    X, Y = np.meshgrid((np.arange(n) + 0.5) / n, (np.arange(m) + 0.5) / m)
    x, y = (X - 0.5) * w, (Y - 0.5) * h
    ax, ay = np.abs(x), np.abs(y)
    ring_ = lambda cx, cy, r, t: np.abs(np.hypot(ax - cx, ay - cy) - r) < t  # noqa: E731
    S = ring_(0, 0, 0.15, 0.045) | (np.hypot(ax, ay) < 0.055)
    S |= ring_(0.33, 0.0, 0.14, 0.04) | (np.hypot(ax - 0.33, ay) < 0.05)
    S |= ring_(0.17, 0.26, 0.10, 0.035) | ring_(0.43, 0.27, 0.085, 0.032) | ring_(0.0, 0.34, 0.07, 0.03)
    S |= (np.abs(ay - 0.06) < 0.018) & (ax > 0.12) & (ax < 0.22)
    S |= (ax > w / 2 - a) | (ay > h / 2 - a)
    dx, dy = w / n, h / m
    for j in range(m):
        for i in range(n):
            if not S[j, i]:
                continue
            u0, v0 = -w / 2 + i * dx, j * dy
            for d, s in ((d1, 1), (d0, -1)):
                F.poly("Stone", [(u0, v0, d), (u0 + dx, v0, d), (u0 + dx, v0 + dy, d), (u0, v0 + dy, d)], c, 0.2, want=(0, 0, s))
            for di, dj, p, q, wnt in ((-1, 0, (u0, v0), (u0, v0 + dy), (-1, 0, 0)), (1, 0, (u0 + dx, v0), (u0 + dx, v0 + dy), (1, 0, 0)), (0, -1, (u0, v0), (u0 + dx, v0), (0, -1, 0)), (0, 1, (u0, v0 + dy), (u0 + dx, v0 + dy), (0, 1, 0))):
                if 0 <= i + di < n and 0 <= j + dj < m and not S[j + dj, i + di]:
                    F.poly("Stone", [(*p, d0), (*q, d0), (*q, d1), (*p, d1)], c * 0.72, 0.2, want=wnt)


def iron_rail(F, half, h, bow):
    """The balcony over the door: a bowed rail of turned iron bars."""
    k = FT.IRON
    n = 19
    at = lambda i: (-half + 2 * half * i / (n - 1), 0.12 + bow * math.sin(PI * i / (n - 1)) ** 0.7)  # noqa: E731
    for v, r in ((0.05, 0.018), (h * 0.80, 0.014), (h, 0.024)):
        F.tube("Enamel", [(at(i)[0], v, at(i)[1]) for i in range(n)], r, k, 0.4, 6)
    for i in range(n):
        u, d = at(i)
        q = Face(F.p(u, 0, d), F.U)
        spin(q, [(0.009, 0.05), (0.009, 0.22), (0.022, 0.26), (0.030, 0.33), (0.018, 0.40), (0.010, 0.44), (0.010, h)], k, 6, kind="Enamel", alpha=0.4)
        if i % 6 == 0:
            spin(q, [(0.018, 0.0), (0.018, h), (0.030, h + 0.03), (0.032, h + 0.06), (0.012, h + 0.10), (0.0, h + 0.17)], k, 8, kind="Enamel", alpha=0.4)


def cherub(F):
    """A winged boy sitting on the pediment's shoulder, elbows on his knees: 1.35 m."""
    mb = bpy.data.metaballs.new("boy")
    mb.resolution, mb.threshold = 0.045, 0.6
    ob = bpy.data.objects.new("boy", mb)
    scene.collection.objects.link(ob)

    def ball(x, y, z, r, a=1.0, b=1.0, c=1.0):
        q = mb.elements.new(type="ELLIPSOID")
        q.co, q.radius = (x, y, z), r * 1.7
        q.size_x, q.size_y, q.size_z = a, b, c

    def limb(p, q, r0, r1, n=5):
        for i in range(n + 1):
            t = i / n
            ball(*[p[j] + (q[j] - p[j]) * t for j in range(3)], r0 + (r1 - r0) * t)
    limb((0, 0.10, 0.52), (0, 0.02, 0.92), 0.165, 0.15, 5)                 # the body, leaning out a little (-y)
    ball(0, -0.05, 0.62, 0.13)
    ball(0, 0, 1.17, 0.135, 0.9, 1.0, 1.08)
    ball(0, 0.02, 1.24, 0.13)
    ball(0, -0.12, 1.14, 0.045)
    ball(0, 0.0, 1.03, 0.07)
    for s in (-1, 1):
        limb((0.09 * s, 0.05, 0.50), (0.15 * s, -0.32, 0.52), 0.115, 0.085)
        limb((0.15 * s, -0.33, 0.50), (0.12 * s, -0.27, 0.12), 0.080, 0.055)
        ball(0.12 * s, -0.36, 0.05, 0.055, 0.8, 1.6, 0.7)
        limb((0.19 * s, 0.02, 0.93), (0.24 * s, -0.10, 0.70), 0.070, 0.058)
        limb((0.24 * s, -0.12, 0.70), (0.10 * s, -0.30, 0.66), 0.055, 0.045)
    me = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    me.calc_loop_triangles()
    V, N = np.array([v.co for v in me.vertices]), np.array([v.normal for v in me.vertices])
    lo = V[:, 2].min()
    k = 1.35 / (V[:, 2].max() - lo)
    c = L((236, 227, 214))
    M = np.array([[F.U[0], -F.n[0]], [F.U[1], -F.n[1]]])
    for t in me.loop_triangles:
        i = list(t.vertices)
        P = []
        for j in i:
            x, y = M @ (V[j][:2] * k)
            P.append((x + F.o[0], y + F.o[1], (V[j][2] - lo) * k))
        nn = [np.array([*(M @ N[j][:2]), N[j][2]]) for j in i]
        G.poly("Stone", P, [c * (0.80 + 0.20 * max(0, min(1, 0.6 + 0.6 * N[j][2]))) for j in i], 0.2, normals=nn, want=sum(nn))
    bpy.data.objects.remove(ob)
    for s in (-1, 1):                                                    # wings, folded behind him
        for i in range(6):
            q = i / 5
            F.tube("Stone", [(s * 0.08, 0.92, -0.16), (s * (0.24 + 0.05 * q), 1.02 - 0.12 * q, -0.24), (s * (0.36 - 0.06 * q), 0.80 - 0.20 * q, -0.25), (s * (0.36 - 0.12 * q), 0.52 - 0.12 * q, -0.22)], [0.05, 0.06, 0.05, 0.018], c * (0.86 + 0.05 * (i % 2)), 0.2, 6)
    F.bar("Stone", -0.27, 0.27, -0.02, 0.42, -0.30, 0.10, c * 0.92, 0.2, "FLRTK")


def quatre(a, b, n=48):
    """A four-lobed outline, anticlockwise: lobes of radius b, a out from the middle."""
    out = []
    for i in range(n):
        t = 2 * PI * i / n
        q = (t + PI / 4) % (PI / 2) - PI / 4
        r = a * math.cos(q) + math.sqrt(max(0.0, b * b - (a * math.sin(q)) ** 2))
        out.append((r * math.cos(t), r * math.sin(t)))
    return out


def quatrefoil(F):
    """The windows either side of the middle: a stone frame of four lobes, barred glass."""
    lo = quatre(0.36, 0.275)
    pts = lo[::-1]
    pts = lo                                                              # (out is on the right, going anticlockwise)
    sweep(F, pts, [(0.0, -0.02), (0.0, 0.05), (0.03, 0.07), (0.06, 0.05), (0.10, 0.06), (0.13, 0.13), (0.18, 0.14), (0.21, 0.10), (0.22, 0.0)], FT.STONE, closed=True, wear=0.3)
    d = -0.22
    sweep(F, pts, [(-0.055, d - 0.08), (-0.055, d), (0.02, d)], FT.FRAME, closed=True, kind="Enamel", alpha=0.42)
    for t in tessellate_polygon([[Vector((q[0], q[1], 0)) for q in lo]]):
        F.poly("Glass", [(lo[i][0], lo[i][1], d - 0.05) for i in t], PANE, 0.9, want=(0, 0, 1))
    for x in (-0.20, 0.20):
        y = 0.55 if abs(x) < 0.25 else 0.2
        F.bar("Enamel", x - 0.012, x + 0.012, -y, y, d - 0.05, d - 0.015, FT.FRAME, 0.42, "FLR")
        F.bar("Enamel", -y, y, x - 0.012, x + 0.012, d - 0.05, d - 0.015, FT.FRAME, 0.42, "FTB")


def shaft_window(F, h=1.5):
    """The shaft's: 1.13 wide, two over two, a sill, a flat stucco margin."""
    w = 1.13
    F2 = Face(F.p(0, 0, -0.17), F.U)
    sash(F2, w, h, 2, 2)
    mould(F, -w / 2 - 0.10, w / 2 + 0.10, [(0.0, -0.11), (0.08, -0.095), (0.09, -0.075), (0.09, -0.03), (0.075, -0.005), (-0.10, 0.015)], FT.TRIM, wear=0.5)


def corbel_arch(F, w=1.36):
    """One bay of the scalloped corbel under the walk: a small round arch springing from two brackets, a flower in it."""
    c = L(FT.TRIM)
    H = FT.CORN2[0] - FT.CORBEL
    n = 12
    half = w / 2 - 0.09
    out = 0.24
    pts = [(-half, 0.0)] + [(half * -math.cos(PI * i / n), 0.10 + 0.27 * math.sin(PI * i / n)) for i in range(n + 1)] + [(half, 0.0)]
    for i in range(1, len(pts) - 2):                                      # the face over the arch
        a, b = pts[i], pts[i + 1]
        F.poly("Stone", [(a[0], a[1], out), (b[0], b[1], out), (b[0], H, out), (a[0], H, out)], c, 0.2, want=(0, 0, 1))
        F.poly("Stone", [(a[0], a[1], out), (b[0], b[1], out), (b[0], b[1], 0), (a[0], a[1], 0)], [c * 0.92, c * 0.92, c * 0.7, c * 0.7], 0.2, normals=[(-a[0], -a[1] + 0.1, 0), (-b[0], -b[1] + 0.1, 0), (-b[0], -b[1] + 0.1, 0), (-a[0], -a[1] + 0.1, 0)], want=(-(a[0] + b[0]), -0.2, 0))
    sweep(F, [(p[0], p[1]) for p in pts[1:-1]][::-1], [(0.0, 0.0), (0.0, 0.03), (0.05, 0.03), (0.06, 0.0)], FT.TRIM, d=out)
    for s in (-1, 1):
        x = sorted((s * half, s * w / 2))
        F.poly("Stone", [(x[0], 0.12, out), (x[1], 0.12, out), (x[1], H, out), (x[0], H, out)], c, 0.2)


def corbel_foot(F):
    """The bracket between two arches: a pendant drop."""
    c = L(FT.TRIM)
    rows = [(0.02, -0.46, 0.02), (0.04, -0.36, 0.05), (0.06, -0.24, 0.08), (0.065, -0.13, 0.13), (0.09, -0.03, 0.20), (0.11, 0.02, 0.26), (0.11, 0.10, 0.26)]
    for (w0, v0, d0), (w1, v1, d1) in zip(rows[:-1], rows[1:]):
        F.poly("Stone", [(-w0, v0, d0), (w0, v0, d0), (w1, v1, d1), (-w1, v1, d1)], c, 0.2)
        for s in (-1, 1):
            F.poly("Stone", [(s * w0, v0, 0), (s * w0, v0, d0), (s * w1, v1, d1), (s * w1, v1, 0)], c * 0.88, 0.2, want=(s, 0, 0))
    F.poly("Stone", [(-0.11, 0.10, 0), (0.11, 0.10, 0), (0.11, 0.10, 0.26), (-0.11, 0.10, 0.26)], c, 0.2, want=(0, 1, 0))
    put_here(SHELL_S, F, 0, 0.12, 0.25, 0.55)


def lantern_lamp(F):
    """A wrought-iron wall lantern."""
    k = FT.IRON
    F.tube("Enamel", [(0, 0.25, 0.0), (0, 0.42, 0.10), (0, 0.46, 0.24), (0, 0.38, 0.32)], 0.014, k, 0.4, 6)
    q = Face(F.p(0, 0, 0.32), F.U)
    spin(q, [(0.0, 0.40), (0.05, 0.34), (0.13, 0.27), (0.12, 0.25)], k, 6, kind="Enamel", alpha=0.4)
    spin(q, [(0.075, -0.10), (0.11, 0.25)], (255, 226, 180), 6, kind="Glass", alpha=0.6)
    spin(q, [(0.0, -0.18), (0.04, -0.14), (0.085, -0.12), (0.085, -0.09)], k, 6, kind="Enamel", alpha=0.4)
    for i in range(6):
        t = 2 * PI * i / 6
        q.tube("Enamel", [(0.077 * math.sin(t), -0.10, 0.077 * math.cos(t)), (0.112 * math.sin(t), 0.25, 0.112 * math.cos(t))], 0.007, k, 0.4, 4)


def flood(F):
    """One of the drum-shaped floodlights on the ledges, looking up."""
    c = (176, 178, 174)
    F.bar("Enamel", -0.20, 0.20, 0.0, 0.04, -0.12, 0.12, (90, 92, 90), 0.5, "FLRTK")
    for s in (-1, 1):
        F.bar("Enamel", s * 0.21 - 0.012, s * 0.21 + 0.012, 0.0, 0.32, -0.03, 0.03, (90, 92, 90), 0.5, "FLRTK")
    a = np.array([0, 0.82, -0.57])
    p = [np.array([0, 0.27, 0.05]) + a * t for t in (-0.20, -0.16, -0.05, 0.12, 0.17, 0.19)]
    F.tube("Enamel", [tuple(q) for q in p], [0.03, 0.12, 0.19, 0.20, 0.21, 0.18], c, 0.45, 14)
    q = [tuple(p[-1] + 0.175 * (math.cos(t) * np.array([1, 0, 0]) + math.sin(t) * np.array([0, 0.57, 0.82]))) for t in np.linspace(0, 2 * PI, 13)[:-1]]
    F.poly("Glass", q, (235, 235, 225), 0.6, want=tuple(a))


def make_parts():
    global BALUSTER, BALUSTER_P, SHELL, SHELL_S, BRACKET, SMALL, TALL, SQUARE, GUTTAE, DENTIL, PIERCED, CHERUB, QUATRE, ROSETTE, SHAFT_W, SHAFT_T, ARCHLET, DROP, LAMP, FLOOD
    global OB, OB_L, OB_S, OB_B, URN, COL_CAP, FLAT_CAP, CART_BELL, CART_S, CONSOLE_B
    BALUSTER_P = part(baluster, 0.72, FT.STONE)
    BALUSTER = part(baluster, 0.72, FT.TRIM)
    SHELL, SHELL_S = part(shell, 0.92, 0.36, 0.11), part(shell, 0.60, 0.28, 0.08)
    BRACKET = part(bracket, 0.17, 0.52, 0.30, FT.STONE)
    CONSOLE_B = part(bracket, 0.30, 0.62, 0.78, FT.STONE)
    ROSETTE = part(lambda F: F.relief("Stone", -0.2, -0.2, 0.4, 0.4, lambda X, Y: rosette(X, Y, 0.5, 0.5, 0.48, 0.09, 8), 14, 14, 0.0, FT.TRIM, 0.2))
    SMALL, TALL, SQUARE, GUTTAE, DENTIL, PIERCED, CHERUB, QUATRE = (part(f) for f in (small_window, tall_window, square_window, guttae, dentil, pierced_panel, cherub, quatrefoil))
    SHAFT_W, SHAFT_T = part(shaft_window), part(shaft_window, 1.20)
    ARCHLET, DROP, LAMP, FLOOD = part(corbel_arch), part(corbel_foot), part(lantern_lamp), part(flood)
    OB, OB_L = part(obelisk, 1.95, 0.72), part(obelisk, 1.72, 0.62)
    OB_B, OB_S = part(obelisk, 2.55, 0.80, FT.TRIM), part(obelisk, 1.35, 0.40, FT.TRIM)
    URN = part(urn, FT.URN - FT.LRAIL)
    COL_CAP = part(corinthian, 0.315, 1.0, FT.STONE)
    FLAT_CAP = part(flat_capital, 0.76, 1.02, FT.TRIM)
    CART_BELL, CART_S = part(cartouche, 1.75, 2.45, 0.34, FT.TRIM), part(cartouche, 0.72, 0.62, 0.12, FT.TRIM, 20, 18)


# --- The base --------------------------------------------------------------------------------------------------------
def banner(F, u0, u1, v0, v1, d, words, size):
    """A navy banner with white letters running up it."""
    c = L(FT.NAVY)
    n = 26
    wave = lambda v: 0.012 * math.sin(v * 2.3 + u0) + 0.007 * math.sin(v * 5.9 + 1)  # noqa: E731
    for i in range(n):
        a, b = v0 + (v1 - v0) * i / n, v0 + (v1 - v0) * (i + 1) / n
        F.poly("Fabric", [(u0, a, d + wave(a)), (u1, a, d + wave(a)), (u1, b, d + wave(b)), (u0, b, d + wave(b))], c * (0.94 + 0.12 * vn(i * 0.7)), 0.8)
        for u, s in ((u0, -1), (u1, 1)):
            F.poly("Fabric", [(u, a, d - 0.03), (u, b, d - 0.03), (u, b, d + wave(b)), (u, a, d + wave(a))], c * 0.8, 0.8, want=(s, 0, 0))
    for v in (v0, v1):
        F.tube("Enamel", [(u0 - 0.05, v, d - 0.01), (u1 + 0.05, v, d - 0.01)], 0.022, (150, 150, 148), 0.4, 6)
        for u in (u0, u1):
            F.tube("Enamel", [(u, v, d - 0.01), (u, v, d - 0.24)], 0.014, (110, 110, 108), 0.4, 5)
    white = (236, 236, 232)
    tris, w = text_shape(words, "Arial Bold.ttf")
    um, vm = (u0 + u1) / 2, (v0 + v1) / 2
    size = min(size, (v1 - v0 - 2.6) / w)
    for t in tris:
        q = [(um - (y - 0.5) * size, vm + (x - w / 2) * size) for x, y in t]
        F.poly("Fabric", [(a, b, d + wave(b) + 0.004) for a, b in q], white, 0.8, want=(0, 0, 1))
    for v in (v0 + 0.72, v1 - 0.72):
        if "TOWER" in words:                                              # a disc with the tower on it
            r = 0.27
            loop = [(um + r * math.cos(t), v + r * math.sin(t)) for t in np.linspace(0, 2 * PI, 25)[:-1]]
            F.shape("Fabric", [loop], d + wave(v) + 0.005, L(white), 0.8)
            for x, y0, y1 in ((0.15, -0.17, -0.10), (0.07, -0.10, 0.08), (0.045, 0.08, 0.14), (0.016, 0.14, 0.21)):
                F.flat("Fabric", um - x, um + x, v + y0, v + y1, d + wave(v) + 0.009, c, 0.8)
        else:                                                            # the college's cut M
            s = 0.25
            for q in ([(-1, 0.9), (-1, -0.35), (0.10, -0.35)], [(-0.62, 0.9), (0.18, 0.9), (0.18, -0.02)], [(0.30, 0.9), (0.62, 0.9), (0.62, -0.35), (0.30, -0.35)], [(0.68, 0.86), (0.93, 0.66), (1.0, 0.28), (0.93, -0.10), (0.68, -0.32)]):
                F.shape("Fabric", [[(um + x * s, v + y * s) for x, y in q]], d + wave(v) + 0.006, L(white), 0.8)
            for i, line in enumerate(("Miami Dade", "College")):
                letters(F, line, um, v - 0.21 - 0.11 * i, 0.075, lambda a, b: d + wave(b) + 0.006, white, "Fabric", 0.8, "Arial Bold.ttf")


def pilaster(F, u0, u1, inner, wall_left, wall_right):
    """One of the great pilasters: scored stone with ragged edges, a moulded foot and cap, the frieze broken forward over it."""
    c, P = FT.STONE, 0.17
    z0, z1 = 1.55, 13.05
    lk = "c"
    scored(F, u0, u1, z0, z1, (), (lk, lk), c, 0.62, 3.0, tops=((13.05, 2.2),), foot=1.5, d=P)
    for u, s, on in ((u0, -1, wall_left), (u1, 1, wall_right)):
        F.poly("Stone", [(u, z0, -0.02), (u, z1, -0.02), (u, z1, P), (u, z0, P)], L(c) * 0.92, 0.2, want=(s, 0, 0))
        if on:
            quoins(F, u, s, 5.2, z1, 0.07, c, 0.44, 0.22, 0.56, clear=((FT.STRING[0], FT.STRING[1]),))
    b = 0.10
    mould(F, u0 - 0.12, u1 + 0.12, [(P + b, 0.0), (P + b, 0.95), (P + b - 0.02, 0.97)] + [(P + b - 0.02 - 0.01 + x, 1.0 + y) for x, y in curve((0.05, 0), (0.0, 0.20), 0.5, 5)] + [(P + 0.02, 1.24)] + [(P + x, 1.28 + y) for x, y in curve((0.05, 0), (0.05, 0.12), 0.6, 4)] + [(P, 1.45), (P, 1.56), (P - 0.1, 1.56)], c, wear=0.5, base=0.08)
    # the cap
    mould(F, u0 - 0.03, u1 + 0.03, [(P, 13.05), (P + 0.05, 13.08), (P + 0.05, 13.14), (P + 0.01, 13.17), (P + 0.01, 13.42), (P + 0.05, 13.45), (P + 0.05, 13.50)] + [(x, 13.50 + y) for x, y in curve((P + 0.05, 0), (P + 0.17, 0.12), -0.25, 4)] + [(P + 0.20, 13.64), (P + 0.20, 13.74), (P + 0.17, 13.77), (0.0, 13.77)], c, wear=0.4, base=0.05)


ENTAB = [(0.03, FT.ARCH), (0.05, FT.ARCH + 0.02), (0.05, FT.ARCH + 0.16), (0.08, FT.ARCH + 0.18), (0.08, FT.ARCH + 0.32), (0.12, FT.ARCH + 0.36), (0.12, FT.FRIEZE - 0.02), (0.06, FT.FRIEZE)] + \
    [(0.06 + x, FT.FRIEZE + y) for x, y in curve((0, 0), (0, FT.DENT - 0.10 - FT.FRIEZE), 0.16, 7)] + [(0.10, FT.DENT - 0.08), (0.13, FT.DENT - 0.03), (0.13, FT.DENT), (0.13, FT.CORN)]
# from the cornice's bed at z = CORN: (out from the wall, up)
CORNICE = [(0.13, 0.0), (0.56, 0.0), (0.58, 0.03), (0.60, 0.10)] + curve((0.60, 0.10), (0.72, 0.22), -0.3, 4) + [(0.86, 0.24), (0.86, 0.40), (0.88, 0.42)] + curve((0.88, 0.42), (1.02, 0.66), -0.12, 3) + curve((1.0, 0.66), (0.98, 0.77), 0.3, 3) + [(0.60, FT.PARAPET - FT.CORN + 0.04), (0.0, FT.PARAPET - FT.CORN + 0.06)]
SW_R, SW_C = FT.ATTIC - FT.CORN, 4.05        # the cornice's upward sweep: its lower edge's radius, about (+-4.05, 18.05)


def base_side(F, sgn, z_door=False):
    """A return: three bays between two pilasters. u runs back from the corner (sgn = 1) or towards it (-1)."""
    E = FT.RETURN
    a, b = sorted((0.0, sgn * E))
    bays = [sgn * v for v in FT.SIDE]
    w1 = [(u - 0.34, u + 0.34, *FT.W1) for u in bays]
    doors = []
    if z_door:                                                          # the south side: two doors and a small window
        doors = [(u - 0.55, u + 0.55, 0.15, 2.55) for u in (bays[0], bays[2])]
        w1 = [w1[1]]
    scored(F, a, b, 0.0, FT.BELT[0], w1 + doors, ("c", "c"), FT.STONE, tops=((4.1, 1.2), (4.95, 0.5)), foot=0.0)
    big = [(u - 0.68, u + 0.68, *FT.W2) for u in bays] + [(u - 0.68, u + 0.68, *FT.W3) for u in bays]
    sheet(F, a, b, FT.BELT[0], FT.ARCH + 0.05, [q if q[2] > FT.BELT[0] else (*q[:2], FT.BELT[0], q[3]) for q in big], tops=((13.55, 1.6), (10.85, 1.5), (8.1, 0.7)), deep=0.24, sides="LRT")
    lo, hi = sorted((sgn * 1.55, sgn * 11.15))
    belts(F, lo, hi)
    strings(F, lo, hi, bays)
    for u in bays:
        if not z_door or u == bays[1]:
            put(SMALL, F, u, FT.W1[0])
        put(TALL, F, u, FT.W2[0])
        put(SQUARE, F, u, FT.W3[0])
        balcony(F, u - 0.98, u + 0.98, [(u - 0.98, u - 0.72), (u + 0.72, u + 0.98)], (u - 0.80, u + 0.80), 0.85)
        put(FLOOD, F, u + 0.55, FT.W2[0] + 0.02, 0.62, 0.8)
    for u0, u1, *_ in doors:
        door_brown(F, (u0 + u1) / 2, 0.15, 1.1, 2.4)
    if z_door:
        for s in (-1, 1):
            put(LAMP, F, bays[1] + s * 1.45, 2.65, 0.02, 1.25)
    p0, p1 = sorted((sgn * 0.02, sgn * 1.55))
    pilaster(F, p0, p1, True, sgn < 0, sgn > 0)
    p0, p1 = sorted((sgn * 11.15, sgn * E))
    pilaster(F, p0, p1, True, sgn > 0, sgn < 0)
    n = int(E / 0.42)
    for i in range(n):
        put(DENTIL, F, sgn * (0.25 + (E - 0.35) * i / (n - 1)), FT.DENT + 0.02, 0.10, 1.0, RNG.uniform(0.94, 1.04))
    parapet(F, lo + 0.35, hi - 0.35, sgn)
    for v in ((0.45, 1.18), (11.35, 12.05)):
        pedestal(F, [sgn * q for q in v])


def door_brown(F, u, v, w, h):
    """A panelled mahogany door in a stone frame."""
    F2 = Face(F.p(u, 0, 0), F.U, F.seed)
    F2.o = F2.o + np.array([0, 0, v])
    frame(F2, w, h, 0.16, [(0.0, -0.02), (0.0, 0.05), (0.04, 0.07), (0.12, 0.07), (0.16, 0.03), (0.16, 0.0)], FT.STONE, 0.08, foot=False)
    c = L(FT.WOOD)
    F2.bar("Enamel", -w / 2, w / 2, 0, h, -0.25, -0.18, c, 0.38, "F")
    for s in (-1, 1):
        for y0, y1 in ((0.10, 0.75), (0.85, 1.55), (1.65, h - 0.10)):
            x0, x1 = sorted((s * 0.05, s * (w / 2 - 0.08)))
            bev(F2, x0 + 0.03, x1 - 0.03, y0, y1, -0.18, -0.145, c * 1.12, 0.03, "Enamel", 0.36, tint=0.03)
    F2.bar("Enamel", -0.012, 0.012, 0, h, -0.18, -0.150, c * 0.7, 0.4, "FLR")
    F2.tube("Enamel", [(0.09, 1.02, -0.10), (0.09, 1.22, -0.10)], 0.013, (150, 120, 70), 0.3, 6)


def belts(F, a, b, cut=()):
    z0, z1 = FT.BELT
    for u0, u1 in runs(a, b, cut):
        mould(F, u0, u1, [(0.0, z0 - 0.04), (0.05, z0), (0.06, z0 + 0.10)] + [(0.06 + x, z0 + 0.10 + y) for x, y in curve((0, 0), (0.07, 0.07), -0.3, 3)] + [(0.14, z1 - 0.05), (0.13, z1), (0.0, z1 + 0.04)], FT.STONE, ends=(False, False), wear=0.5, base=0.08)


def strings(F, a, b, bays, cut=()):
    z0, z1 = FT.STRING
    for u0, u1 in runs(a, b, cut):
        mould(F, u0, u1, [(0.0, z0), (0.045, z0 + 0.01), (0.045, z0 + 0.13), (0.085, z0 + 0.17), (0.10, z0 + 0.22), (0.10, z1 - 0.02), (0.08, z1), (0.0, z1 + 0.02)], FT.STONE, ends=(False, False), wear=0.5, base=0.06)
    for u in bays:
        for s in (-1, 1):
            put(GUTTAE, F, u + s * 0.80, z0 + 0.01, 0.0)
        bev(F, u - 0.92, u + 0.92, z0 + 0.13, z1 + 0.03, 0, 0.13, FT.STONE, 0.014, wear=0.2)


def runs(a, b, cut):
    out, x = [], a
    for c0, c1 in sorted(cut):
        if c1 <= a or c0 >= b:
            continue
        if c0 > x:
            out.append((x, c0))
        x = max(x, c1)
    if x < b:
        out.append((x, b))
    return out


def balcony(F, u0, u1, dies, feet, out):
    """A stone balcony: a moulded slab on consoles, and its balustrade."""
    c = FT.STONE
    z = FT.W2[0] - 0.02
    P = lambda u, d: tuple(F.p(u, 0, d)[:2])  # noqa: E731
    ring([P(u0 - 0.03, -0.02), P(u0 - 0.03, out - 0.05), P(u1 + 0.03, out - 0.05), P(u1 + 0.03, -0.02)],
         [(-0.12, z - 0.30), (-0.05, z - 0.28), (-0.04, z - 0.21), (0.03, z - 0.15), (0.06, z - 0.12), (0.06, z - 0.03), (0.03, z)], c, False, 0.5, 0.5, base=0.06, caps=False)
    F.poly("Stone", [(u0, z, 0), (u1, z, 0), (u1, z, out), (u0, z, out)], dirty(L(c), 0.25), 0.2, want=(0, 1, 0))
    F.poly("Stone", [(u0 + 0.06, z - 0.30, 0), (u1 - 0.06, z - 0.30, 0), (u1 - 0.06, z - 0.30, out - 0.15), (u0 + 0.06, z - 0.30, out - 0.15)], L(c) * 0.86, 0.2, want=(0, -1, 0))
    for u in feet:
        put(CONSOLE_B, F, u, z - 0.91, 0.0)
    h = 5.14 - z
    rail(F, u0, u1, z, h, c, dies, 0.22, out, 0.20, BALUSTER_P)
    for u, s in ((u0, 1), (u1, -1)):                                    # and its two short ends
        F2 = Face(F.p(u, 0, 0), F.n if s > 0 else -F.n, F.seed + u)
        w = out - 0.22
        q = (0.0, w) if s > 0 else (-w, 0.0)
        rail(F2, *q, z, h, c, (), 0.22, 0.0 if s < 0 else 0.0, 0.20, BALUSTER_P)


def parapet(F, a, b, sgn=1):
    """The pierced balustrade over the cornice: panels in pairs between piers."""
    c = FT.STONE
    z, h = FT.PARAPET, FT.RAIL - FT.PARAPET
    t = 0.26
    back = -0.02
    P = lambda u, d: tuple(F.p(u, 0, d)[:2])  # noqa: E731
    box = [P(a, back - t), P(a, back), P(b, back), P(b, back - t)]
    ring(box, [(0.03, z), (0.03, z + 0.17), (0.0, z + 0.21)], c, True, 0.5, 0.5, base=0.08, seed=F.seed)
    ring(box, [(-0.02, z + h - 0.27), (0.03, z + h - 0.24), (0.05, z + h - 0.16), (0.10, z + h - 0.12), (0.10, z + h - 0.03), (0.05, z + h)], c, True, 0.5, 0.6, base=0.12, seed=F.seed + 9)
    F.poly("Stone", [(a, z + h, back - t - 0.04), (b, z + h, back - t - 0.04), (b, z + h, back + 0.04), (a, z + h, back + 0.04)], dirty(L(c), 0.4), 0.2, want=(0, 1, 0))
    n = max(1, int(round((b - a) / 3.15)))
    p = (b - a) / n
    lo, hi = z + 0.20, z + h - 0.26
    for i in range(n):
        m = a + p * (i + 0.5)
        for s in (-1, 1):
            put(PIERCED, F, m + s * 0.70, lo + (hi - lo - 0.78) / 2, back - 0.08, 1.0, RNG.uniform(0.95, 1.03))
        F.poly("Stone", [(m - 1.3, lo, back - 0.07), (m + 1.3, lo, back - 0.07), (m + 1.3, lo + 0.02, back - 0.07), (m - 1.3, lo + 0.02, back - 0.07)], L(c), 0.2)
        for q0, q1 in ((-0.15, 0.15), (-p / 2, -1.25), (1.25, p / 2)):
            bev(F, m + q0, m + q1, lo - 0.02, hi + 0.02, back - t + 0.02, back - (0.0 if abs(q0) > 0.2 else 0.03), c, 0.012, faces="LR")
            F.poly("Stone", [(m + q0, lo, back - t + 0.02), (m + q1, lo, back - t + 0.02), (m + q1, hi, back - t + 0.02), (m + q0, hi, back - t + 0.02)], L(c) * 0.95, 0.2, want=(0, 0, -1))


def pedestal(F, us, top=None, d=-0.02, dd=0.62, part_=None):
    """A pair of obelisks side by side on a pier with two sunk strips."""
    c = FT.STONE
    top = top or FT.ATTIC - 0.05
    z = FT.PARAPET
    a, b = min(us) - 0.42, max(us) + 0.42
    P = lambda u, q: tuple(F.p(u, 0, q)[:2])  # noqa: E731
    box = [P(a, d - dd), P(a, d), P(b, d), P(b, d - dd)]
    ring(box, [(0.08, z), (0.08, z + 0.22), (0.05, z + 0.27), (0.02, z + 0.30), (0.02, top - 0.36), (0.05, top - 0.33), (0.06, top - 0.24), (0.14, top - 0.15), (0.14, top - 0.05), (0.10, top)], c, True, 0.5, 0.55, base=0.06, seed=F.seed + a)
    F.poly("Stone", [(a - 0.1, top, d - dd - 0.1), (b + 0.1, top, d - dd - 0.1), (b + 0.1, top, d + 0.1), (a - 0.1, top, d + 0.1)], dirty(L(c), 0.35), 0.2, want=(0, 1, 0))
    for u in us:
        bev(F, u - 0.29, u + 0.29, z + 0.30, top - 0.36, d + 0.01, d + 0.075, c, 0.015)
        frame_at(F, u - 0.18, u + 0.18, z + 0.42, top - 0.48, d + 0.075, c)
        put(part_ or OB, F, u, top, d - dd / 2, (0.95 if part_ is None else 1.0), RNG.uniform(0.94, 1.04))


def base():
    c = FT.STONE
    X = FT.C
    bays = [s * u for s in (-1, 1) for u in FT.WINS]
    small = [(u - 0.34, u + 0.34, *FT.W1) for u in bays + [-3.7, 3.7]]
    way = (-1.75, 1.75, 0.0, FT.BELT[0])                                # the doorway and its stone frame
    scored(FRONT, -X, X, 0.0, FT.BELT[0], small + [way], ("c", "c"), c, tops=((4.1, 1.2), (4.95, 0.5)), foot=0.0, deep=0.3)
    tall = [(u - 0.68, u + 0.68, *FT.W2) for u in bays]
    sq = [(u - 0.68, u + 0.68, *FT.W3) for u in bays]
    qf = [(s * 3.32 - 0.9, s * 3.32 + 0.9, 11.38, 13.2) for s in (-1, 1)]
    up = (-1.0, 1.0, 10.4, 13.5)
    head = (-1.75, 1.75, FT.BELT[0], 7.6)
    sheet(FRONT, -X, X, FT.BELT[0], FT.ARCH + 0.05, [q if q[2] > FT.BELT[0] else (*q[:2], FT.BELT[0], q[3]) for q in tall] + sq + qf + [up, head], tops=((13.55, 1.6), (10.85, 1.5), (8.1, 0.7)))
    for q in tall + sq:
        jambs(FRONT, *q, 0.0, -0.24, FT.STUCCO, sides="LRT")
    for q in qf:
        m = (q[0] + q[1]) / 2, 12.29
        fill(FRONT, q, [(m[0] + a, m[1] + b) for a, b in quatre(0.36, 0.275)], FT.STUCCO, deep=0.3, rim=FT.STONE)
        put(QUATRE, FRONT, *m)
    skip = [(FT.PIL_IN[0], FT.PIL_IN[1]), (-FT.PIL_IN[1], -FT.PIL_IN[0]), (-3.1, 3.1)]
    lim = FT.PIL_OUT[0]
    belts(FRONT, -lim, lim, skip)
    strings(FRONT, -lim, lim, bays, skip[:2] + [(-1.95, 1.95)])
    for u in bays:
        put(SMALL, FRONT, u, FT.W1[0])
        put(TALL, FRONT, u, FT.W2[0])
        put(SQUARE, FRONT, u, FT.W3[0])
    for s in (-1, 1):
        put(SMALL, FRONT, s * 3.7, FT.W1[0])
        dies = [sorted((s * (u - 0.13), s * (u + 0.13))) for u in (7.08, 9.02, 10.24, 12.18, 13.45, 15.39)]
        a, b = sorted((s * 6.95, s * 15.52))
        balcony(FRONT, a, b, [tuple(q) for q in dies], [s * u for u in (7.2, 8.9, 10.35, 12.05, 13.58, 15.27)], 0.95)
        for u in FT.WINS:
            put(FLOOD, FRONT, s * u + 0.35, FT.W2[0], 0.62, 0.8)
        for (p0, p1), words in ((FT.PIL_IN, "MIAMI DADE COLLEGE"), (FT.PIL_OUT, "FREEDOM TOWER")):
            q0, q1 = sorted((s * p0, s * p1))
            outer = p1 > 17
            pilaster(FRONT, q0, q1, not outer, not (outer and s < 0), not (outer and s > 0))
            m = (q0 + q1) / 2 + (0.03 * s if outer else 0)
            banner(FRONT, m - 0.475, m + 0.475, 2.70, 12.62, 0.40, words, 0.56)
    base_side(NORTH_, 1)
    base_side(SOUTH_, -1, True)
    entablature()
    # the walls' tops, and the roof behind them
    deck([(-X, 0), (X, 0), (X, FT.RETURN), (-X, FT.RETURN)], FT.PARAPET + 0.02, (150, 146, 138))
    for F, a, b in ((Face((X, FT.RETURN, 0), (-1, 0), 55.0), 0.0, 2 * X),):      # the ornate block's back, above the wing
        sheet(F, a, b, 15.0, FT.PARAPET + 0.03, colour=FT.PLAIN)


def entablature():
    c = FT.STONE
    X, E = FT.C, FT.RETURN
    left = [(-X, E), (-X, 0.0), (-SW_C, 0.0)]
    right = [(SW_C, 0.0), (X, 0.0), (X, E)]
    for pts in (left, right):
        ring(pts, ENTAB, c, False, 0.45, 0.5, base=0.03, caps=False, seed=pts[0][0])
        ring(pts, lifted(CORNICE, FT.CORN), c, False, 0.4, 0.75, base=0.10, caps=True, seed=pts[0][0] + 5)
    for F, q0, q1 in [(FRONT, s * a, s * b) for s in (-1, 1) for a, b in (FT.PIL_IN, FT.PIL_OUT)] + [(NORTH_, 0.02, 1.55), (NORTH_, 11.15, E), (SOUTH_, -1.55, -0.02), (SOUTH_, -E, -11.15)]:
        q0, q1 = sorted((q0, q1))                                         # the frieze breaks forward over the pilasters
        mould(F, q0, q1, [(d + 0.14, z) for d, z in ENTAB if z > FT.FRIEZE - 0.2 and z < FT.CORN], c, wear=0.4, base=0.03)
    n = int((X - SW_C) / 0.42)
    for s in (-1, 1):
        for i in range(n):
            put(DENTIL, FRONT, s * (SW_C + 0.1 + (X - SW_C - 0.35) * i / (n - 1)), FT.DENT + 0.02, 0.10, 1.0, RNG.uniform(0.94, 1.04))
    # the middle: the wall runs up between two sweeps of the cornice
    zc = FT.ATTIC
    arc = [(SW_C - SW_R * math.sin(t), zc - SW_R * math.cos(t)) for t in np.linspace(0, PI / 2, 15)]       # from (4.05, CORN) up to (1.28, 18.05)
    # the stone wall behind the sweeps, up to the gable's shoulders
    r = SW_R - 0.35
    inner = [(SW_C - r * math.sin(t), zc - r * math.cos(t)) for t in np.linspace(0, PI / 2, 15)]
    loop = [(-SW_C, FT.ARCH), (SW_C, FT.ARCH)] + inner + [(-u, v) for u, v in reversed(inner)]
    FRONT.shape("Stone", [loop, [(-0.52, 15.95), (0.52, 15.95), (0.52, 17.2), (-0.52, 17.2)]], 0.03, mottled(FRONT, c, ((16.0, 1.2),)), 0.2)
    FRONT.bar("Stone", -SW_C, SW_C, FT.ARCH - 0.02, FT.ARCH, 0, 0.03, L(c), 0.2, "B")
    prof = [(z, d) for d, z in CORNICE[:-1]]
    k = [1 - 0.42 * i / 14 for i in range(15)]
    sweep(FRONT, arc, prof, c, wear=0.7, scale=k, caps=True)
    sweep(FRONT, [(-u, v) for u, v in reversed(arc)], prof, c, wear=0.7, scale=k[::-1], caps=True)
    for i in range(9):                                                   # its blocks go up with it
        t = (i + 0.6) / 9.4 * PI / 2
        for s in (-1, 1):
            u, v = s * (SW_C - (SW_R + 0.30) * math.sin(t)), zc - (SW_R + 0.30) * math.cos(t)
            a = -s * t
            for kind, (P, N, C_, U) in DENTIL.items():
                cs, sn = math.cos(a), math.sin(a)
                R = np.array([[cs, 0, sn], [0, 1, 0], [-sn, 0, cs]]) if True else None
                q = {kind: ((P * [1, 1 - 0.42 * i / 9, 1]) @ np.array([[cs, 0, -sn], [0, 1, 0], [sn, 0, cs]]).T, N @ np.array([[cs, 0, -sn], [0, 1, 0], [sn, 0, cs]]).T, C_, U)}
                put(q, FRONT, u, v, 0.06, 1.0, RNG.uniform(0.94, 1.03))
    gable()
    for s in (-1, 1):                                                    # the attic's piers over the inner pilasters, and the rail's ramp down
        us = [s * 5.24, s * 6.02]
        pedestal(FRONT, us, part_=OB)
        a, b = sorted((s * 4.02, s * 4.84))
        bev(FRONT, a, b, FT.PARAPET, FT.ATTIC - 0.30, -0.36, -0.10, c, 0.015, wear=0.1)
        mould(FRONT, a, b, [(-0.10, FT.ATTIC - 0.32), (-0.04, FT.ATTIC - 0.25), (0.02, FT.ATTIC - 0.18), (0.02, FT.ATTIC - 0.08), (-0.02, FT.ATTIC - 0.05)], c, back=0.4, wear=0.5)
        FRONT.flat("Stone", a, b, FT.ATTIC - 0.05, FT.ATTIC - 0.05, 0, L(c))
        ramp = [(s * (6.46 + 0.80 * (1 - math.cos(t))), FT.ATTIC - 0.06 - (FT.ATTIC - 0.06 - FT.RAIL) * math.sin(t)) for t in np.linspace(0, PI / 2, 9)]
        ramp = ramp[::-1] if s > 0 else ramp
        sweep(FRONT, ramp, [(-0.26, -0.28), (-0.26, -0.02), (-0.10, 0.05), (-0.10, 0.08), (0.0, 0.08), (0.02, 0.0), (0.02, -0.32)], c, wear=0.6)
        lo = [(q[0], q[1] - 0.2) for q in ramp]
        x = sorted((s * 6.46, s * 7.26))
        poly = [(x[0], FT.PARAPET), (x[1], FT.PARAPET)] + sorted(lo, key=lambda q: -q[0])
        FRONT.shape("Stone", [poly], -0.04, L(c), 0.2)
        a, b = sorted((s * 7.10, s * 16.0))
        parapet(FRONT, a, b)
        pedestal(FRONT, [s * 16.72, s * 17.46])
        lathe_ball(FRONT, s * 7.0, FT.RAIL, -0.15, 0.12, c)
        for u in (3.35, 4.42):
            put(FLOOD, FRONT, s * u, FT.PARAPET + (0.02 if u > 4 else 0.12), 0.34, 1.0)


def lathe_ball(F, u, v, d, r, c):
    q = Face(F.p(u, 0, d), F.U)
    spin(q, [(r * 0.55, v - 0.02), (r * 0.55, v + 0.04)] + [(r * math.sin(t), v + 0.04 + r - r * math.cos(t)) for t in (0.6, 1.0, 1.57, 2.1, 2.7)] + [(0, v + 0.04 + 2 * r)], L(c), 12)


def gable():
    """The curled gable at the middle of the front, over its own window."""
    c = FT.STONE
    F = FRONT
    z0 = FT.ATTIC - 0.55
    half = smooth_line([(1.46, z0), (1.44, 17.95), (1.27, 18.30), (1.10, 18.62), (0.98, 18.98), (0.82, 19.24)], 4)
    side_ = half
    loop = [(-1.46, 17.3), (1.46, 17.3)] + side_ + [(-u, v) for u, v in reversed(side_)]
    F.shape("Stone", [loop], 0.16, mottled(F, c, ((19.2, 0.8),)), 0.2)
    F.bar("Stone", -1.46, 1.46, 17.28, 17.3, 0.0, 0.16, L(c) * 0.8, 0.2, "B")
    back = -0.34
    F.shape("Stone", [loop], back, L(c), 0.2)
    path = side_ + [(-u, v) for u, v in reversed(side_)]                     # up the north side, over, down the south
    prof = [(-0.16, 0.16), (-0.15, 0.24), (-0.08, 0.26), (-0.06, 0.34), (0.02, 0.40), (0.06, 0.40), (0.07, 0.30), (0.07, back - 0.02)]
    sweep(F, path, prof, c, wear=0.55)
    mould(F, -0.86, 0.86, [(0.30, 19.20), (0.40, 19.24), (0.44, 19.30), (0.44, 19.38), (0.40, 19.43), (0.2, 19.44)], c, back=0.36, wear=0.8, base=0.2)
    F.poly("Stone", [(-0.86, 19.44, back), (0.86, 19.44, back), (0.86, 19.44, 0.40), (-0.86, 19.44, 0.40)], dirty(L(c), 0.4), 0.2, want=(0, 1, 0))
    # the inner ogee over the window
    og = smooth_line([(0.92, 17.02), (0.90, 17.52), (0.70, 17.92), (0.46, 18.16), (0.26, 18.42), (0.0, 18.66)], 4)
    path = [(0.92, 15.95)] + og + [(-u, v) for u, v in reversed(og[:-1])] + [(-0.92, 15.95)]
    sweep(F, path, [(-0.15, 0.16), (-0.13, 0.21), (-0.06, 0.21), (-0.04, 0.27), (0.03, 0.30), (0.05, 0.17)], c, wear=0.4)
    F2 = Face(F.p(-0.55, 0, 0.17), F.U)
    F2.o = F2.o + np.array([0, 0, 17.36])
    leafage(F2, 1.10, 0.82, 0.075, c, 26, 20, 4, lambda X, Y: np.abs(X - 0.5) < 0.50 * (1 - 0.80 * Y), 0.16)
    # the window, and its sill on the cartouche below
    w, h = 1.04, 1.25
    O = Face(F.p(0, 0, 0.03), F.U)
    O.o = O.o + np.array([0, 0, 15.95])
    frame(O, w, h, 0.14, [(0.0, -0.02), (0.0, 0.12), (0.03, 0.14), (0.09, 0.14), (0.13, 0.18), (0.14, 0.12), (0.14, 0.0)], c, foot=False)
    jambs(O, -w / 2, w / 2, 0, h, 0.0, -0.24, c, "Stone")
    sash(Face(O.p(0, 0, -0.2), F.U), w, h, 2, 2)
    mould(F, -0.86, 0.86, [(0.02, 15.58), (0.12, 15.62), (0.16, 15.72), (0.24, 15.80), (0.27, 15.84), (0.27, 15.92), (0.22, 15.96), (0.0, 15.97)], c, wear=0.6, base=0.08)
    for s in (-1, 1):                                                    # the shoulders' piers and obelisks
        a, b = sorted((s * 1.36, s * 2.14))
        P = lambda u, d: tuple(F.p(u, 0, d)[:2])  # noqa: E731
        box = [P(a, -0.42), P(a, 0.12), P(b, 0.12), P(b, -0.42)]
        ring(box, [(0.0, 17.55), (0.0, 17.86), (0.05, 17.90), (0.09, 17.97), (0.09, 18.05), (0.04, 18.09), (0.0, 18.10), (0.0, 18.24)], c, True, 0.5, 0.5, base=0.06)
        F.poly("Stone", [(a, 18.24, -0.42), (b, 18.24, -0.42), (b, 18.24, 0.12), (a, 18.24, 0.12)], L(c), 0.2, want=(0, 1, 0))
        F.poly("Stone", [(a, 17.55, -0.42), (b, 17.55, -0.42), (b, 17.55, 0.12), (a, 17.55, 0.12)], L(c) * 0.7, 0.2, want=(0, -1, 0))
        put(OB, F, s * 1.75, 18.24, -0.15, 0.98)
    put(FLOOD, F, 0.05, 19.44, 0.05, 1.1)


# --- The portal --------------------------------------------------------------------------------------------------------------
def volute(F, u, v, r, d0, d1, s, colour, turns=2.1):
    """The rolled end of a pediment's arm: a drum with a spiral on its face."""
    c = L(colour)
    n = 26
    loop = [(u + r * math.cos(2 * PI * i / n), v + r * math.sin(2 * PI * i / n)) for i in range(n)]
    for i in range(n):
        a, b = loop[i], loop[(i + 1) % n]
        F.poly("Stone", [(*a, d1), (*b, d1), (*b, d0), (*a, d0)], c * 0.95, 0.2, normals=[(a[0] - u, a[1] - v, 0), (b[0] - u, b[1] - v, 0), (b[0] - u, b[1] - v, 0), (a[0] - u, a[1] - v, 0)], want=((a[0] + b[0]) / 2 - u, (a[1] + b[1]) / 2 - v, 0))
    F.shape("Stone", [loop], d1 - 0.05, c * 0.74, 0.2)
    path, rad = [], []
    for i in range(44):
        t = i / 43
        a = PI / 2 - s * 0 + s * t * turns * 2 * PI
        q = r * (1 - 0.84 * t) * 0.93
        path.append((u + q * math.cos(a), v + q * math.sin(a), d1 - 0.035))
        rad.append(0.085 * r / 0.35 * (1 - 0.55 * t))
    F.tube("Stone", path, rad, c, 0.2, 6)
    lathe_out(F, u, v, [(0.13 * r / 0.35 * 0.8, d1 - 0.05), (0.08 * r / 0.35, d1 + 0.03), (0, d1 + 0.05)], c, "Stone", 10, 0.2)


def portal():
    c = FT.STONE
    F = FRONT
    fl = FT.FLOOR
    half, spring = 1.06, 5.62
    # the doorway: an arch through a stone screen standing a little proud of the wall
    S = 0.12
    loop = arch_loop(0, half, 0.0, spring, 28)
    col = mottled(F, c, ((7.4, 1.0),))
    F.shape("Stone", [[(-1.80, 0.0), (1.80, 0.0), (1.80, 7.65), (-1.80, 7.65)], [(u, max(v, 0.001)) for u, v in loop]], S, col, 0.2)
    for s in (-1, 1):
        F.poly("Stone", [(s * 1.80, 0, -0.02), (s * 1.80, 7.65, -0.02), (s * 1.80, 7.65, S), (s * 1.80, 0, S)], L(c) * 0.9, 0.2, want=(s, 0, 0))
    tunnel(F, loop[1:] + loop[:1], S, -0.85, c, "Stone")
    n = 11                                                               # the jambs' and arch's blocks, plain and carved by turns
    for s in (-1, 1):
        for i in range(8):
            v0, v1 = fl + (spring - fl) * i / 8, fl + (spring - fl) * (i + 1) / 8
            a, b = sorted((s * (half + 0.04), s * (half + 0.46)))
            bev(F, a, b, v0 + 0.005, v1 - 0.005, S, S + (0.12 if i % 2 else 0.07), c, 0.03 if i % 2 else 0.014, tint=0.05)
        a, b = sorted((s * (half - 0.04), s * (half + 0.58)))
        mould(F, a, b, [(S + 0.06, spring - 0.28), (S + 0.12, spring - 0.25), (S + 0.13, spring - 0.17), (S + 0.20, spring - 0.10), (S + 0.20, spring - 0.03), (S + 0.10, spring)], c, back=0.7, wear=0.3)
        a, b = sorted((s * 1.02, s * 1.80))
        mould(F, a, b, [(0.24, 0.0), (0.24, fl + 0.22), (0.20, fl + 0.30), (S, fl + 0.34)], c, back=0.7, wear=0.4)
    pts = [(math.cos(t) * half, spring + math.sin(t) * half) for t in np.linspace(0, PI, 33)]
    sweep(F, pts, [(0.0, -0.05), (0.0, 0.06), (0.05, 0.08), (0.08, 0.04), (0.11, 0.04)], c, d=S)
    m = 15
    for i in range(m):                                                   # the archivolt, in blocks
        a0, a1 = PI * i / m + 0.008, PI * (i + 1) / m - 0.008
        d = 0.13 if i % 2 else 0.06
        cc = tone(c, 0.06)
        q0, q1 = half + 0.11, half + 0.52
        q = [(q0 * math.cos(a0), spring + q0 * math.sin(a0)), (q1 * math.cos(a0), spring + q1 * math.sin(a0)), (q1 * math.cos(a1), spring + q1 * math.sin(a1)), (q0 * math.cos(a1), spring + q0 * math.sin(a1))]
        b = 0.018
        mid = np.mean(q, 0)
        q2 = [tuple(np.array(p) + (mid - p) * b / 0.17) for p in q]
        F.poly("Stone", [(*p, S + d) for p in q2], cc, 0.2, want=(0, 0, 1))
        for j in range(4):
            p, r = q[j], q[(j + 1) % 4]
            pi, ri = q2[j], q2[(j + 1) % 4]
            w = ((p[0] + r[0]) / 2 - mid[0], (p[1] + r[1]) / 2 - mid[1])
            F.poly("Stone", [(*p, S + d - b), (*r, S + d - b), (*ri, S + d), (*pi, S + d)], cc * 0.95, 0.2, want=(*w, 0.2))
            F.poly("Stone", [(*p, S), (*r, S), (*r, S + d - b), (*p, S + d - b)], cc * 0.85, 0.2, want=(*w, 0))
        if i % 2:
            F3 = Face(F.p(mid[0], 0, S + d), F.U)
            F3.o = F3.o + np.array([0, 0, mid[1]])
            lathe_out(F3, 0, 0, [(0.10, -0.01), (0.10, 0.02), (0.05, 0.05), (0, 0.055)], cc, "Stone", 8, 0.2)
    sweep(F, [(math.cos(t) * (half + 0.52), spring + math.sin(t) * (half + 0.52)) for t in np.linspace(0, PI, 33)], [(0.0, 0.06), (0.02, 0.14), (0.07, 0.17), (0.12, 0.15), (0.13, 0.0)], c, d=S, wear=0.3)
    # the carved wall over it, from the arch to the entablature
    W_, V0, V1 = 1.82, spring + 0.1, 9.30
    F2 = Face(F.p(-W_, 0, S), F.U)
    F2.o = F2.o + np.array([0, 0, V0])
    R = half + 0.64

    def over(X, Y):
        return np.hypot((X - 0.5) * 2 * W_, Y * (V1 - V0) + V0 - spring) > R - 0.05
    F.shape("Stone", [[(-W_, 7.6), (W_, 7.6), (W_, V1), (-W_, V1)]], S - 0.012, L(c) * 0.9, 0.2)
    leafage2(F2, 2 * W_, V1 - V0, c, over)
    O = Face(F.p(0, 0, S + 0.10), F.U)
    O.o = O.o + np.array([0, 0, 8.45])
    cartouche(O, 1.75, 2.75, 0.42, c, 46, 64)
    # the door itself
    D = -0.85
    k = L(FT.WOOD)
    zt = 4.85
    F.bar("Enamel", -half, half, zt, zt + 0.42, D - 0.05, D + 0.08, k, 0.36, "FTB")
    mould(F, -half, half, [(D + 0.08, zt + 0.36), (D + 0.14, zt + 0.40), (D + 0.17, zt + 0.46), (D + 0.10, zt + 0.50)], k, ends=(False, False), kind="Enamel", alpha=0.36, wear=0)
    for s in (-1, 1):
        a, b = sorted((s * (half - 0.13), s * half))
        F.bar("Enamel", a, b, fl, zt, D - 0.05, D + 0.10, k, 0.36, "FLR")
        for u0, u1 in ((0.02, 0.92),):
            a, b = sorted((s * u0, s * u1))
            for x0, x1, y0, y1 in ((a, a + 0.11, fl, zt), (b - 0.11, b, fl, zt), (a, b, fl, fl + 0.32), (a, b, zt - 0.14, zt), (a, b, fl + 1.02, fl + 1.14)):
                F.bar("Enamel", x0, x1, y0, y1, D - 0.03, D + 0.03, k * RNG.uniform(0.9, 1.1), 0.36, "FLRTB")
            F.flat("Glass", a + 0.1, b - 0.1, fl + 0.3, zt - 0.12, D - 0.01, PANE, room(True, "dark"))
            F.tube("Enamel", [(s * 0.17, fl + 0.85, D + 0.10), (s * 0.17, fl + 1.35, D + 0.10)], 0.018, (168, 134, 74), 0.25, 8)
    F.poly("Stone", [(-half, fl, D - 0.2), (half, fl, D - 0.2), (half, fl, S + 0.2), (-half, fl, S + 0.2)], L((168, 150, 134)), 0.2, want=(0, 1, 0))
    fz = zt + 0.46                                                       # the fan of cast iron over it
    rr = half
    fan = [(rr * math.cos(t), spring + rr * math.sin(t)) for t in np.linspace(0, PI, 25)]
    pl = [(-rr, fz), (rr, fz)] + fan
    F.shape("Glass", [pl], D - 0.03, L(PANE), room(True, "dark"))
    iron = FT.IRON
    for i in range(1, 12):
        a = PI * i / 12
        tip = min(rr * 0.97, 9)
        F.tube("Enamel", [(0.20 * math.cos(a), spring - 0.25 + 0.20 * math.sin(a), D + 0.01), (tip * math.cos(a), spring + (tip * math.sin(a)) * 1.0 - 0.25 * (1 - math.sin(a)) * 0, D + 0.01)], 0.013, iron, 0.4, 5)
        for q in (0.45, 0.72):
            x, y = tip * q * math.cos(a), spring - 0.25 * (1 - q) + tip * q * math.sin(a)
            F.tube("Enamel", [(x + 0.075 * q * math.cos(t), y + 0.075 * q * math.sin(t), D + 0.01) for t in np.linspace(0, 2 * PI, 9)], 0.009, iron, 0.4, 4)
    for q in (0.26, 0.60, 0.88):
        F.tube("Enamel", [(rr * q * math.cos(t), spring - 0.25 * (1 - q) + rr * q * math.sin(t), D + 0.01) for t in np.linspace(0, PI, 19)], 0.013, iron, 0.4, 5)
    F.tube("Enamel", [(rr * math.cos(t) * 0.97, spring + rr * math.sin(t) * 0.97, D + 0.02) for t in np.linspace(0, PI, 25)], 0.045, k, 0.36, 6)
    F.poly("Enamel", [(-half, fl, D - 0.06), (half, fl, D - 0.06), (half, spring + half, D - 0.06), (-half, spring + half, D - 0.06)], (12, 10, 9), 0.8)
    # the columns
    dc = 0.78
    for s in (-1, 1):
        O = Face(F.p(s * 2.27, 0, dc), F.U)
        for a, z0, z1 in ((0.56, 0.0, 0.42), (0.52, 0.42, 1.62)):
            bev(O, -a, a, z0, z1, -dc, a, c, 0.02, wear=0.05)
        frame_at(O, -0.38, 0.38, 0.58, 1.48, 0.52, c, 0.05, 0.02)
        mould(O, -0.52, 0.52, [(0.52, 1.60), (0.57, 1.63), (0.60, 1.70), (0.60, 1.78), (0.55, 1.82), (0.40, 1.83)], c, back=dc, wear=0.4, base=0.05)
        spin(O, [(0.47, 1.82), (0.47, 1.90)] + curve((0.47, 1.90), (0.43, 2.03), 0.6, 5) + curve((0.40, 2.05), (0.385, 2.12), -0.4, 3) + curve((0.41, 2.13), (0.385, 2.22), 0.6, 4) + [(0.37, 2.26)], L(c), 24)
        t = [(z, 0.365 - 0.055 * ((z - 2.26) / 4.75) ** 1.7) for z in np.linspace(2.26, 6.98, 9)]
        spin(O, [(r_, z) for z, r_ in t], L(c), 28)
        put(COL_CAP, O, 0, 6.97, 0, 1.03)
        # the entablature, broken forward over it
        a, b = -0.50, 0.50
        prof = [(0.44, 8.00), (0.46, 8.02), (0.46, 8.14), (0.50, 8.16), (0.50, 8.28), (0.56, 8.34), (0.45, 8.36), (0.45, 8.78), (0.52, 8.82), (0.55, 8.88), (0.62, 8.93), (0.66, 8.95), (0.86, 8.98), (0.86, 9.12), (0.90, 9.15), (0.98, 9.28), (0.98, 9.33), (0.0, 9.36)]
        P = lambda u, d: tuple(O.p(u, 0, d)[:2])  # noqa: E731
        ring([P(-0.02, -dc), P(-0.02, 0.0), P(0.02, 0.0), P(0.02, -dc)], prof, c, False, 0.4, 0.5, base=0.05, caps=False)
        O.poly("Stone", [(-0.46, 8.0, -dc), (0.46, 8.0, -dc), (0.46, 8.0, 0.44), (-0.46, 8.0, 0.44)], L(c) * 0.8, 0.2, want=(0, -1, 0))
        q = Face(O.p(0, 0, 0.45), O.U)
        for i in (-1, 0, 1):
            lathe_out(q, i * 0.27, 8.57, [(0.09, 0), (0.09, 0.02), (0.05, 0.05), (0, 0.055)], L(c), "Stone", 8, 0.2)
        O2 = Face(F.p(s * 2.27, 0, 0), F.U)                                    # and a pilaster on the wall behind
        scored(O2, -0.42, 0.42, 0.0, 8.0, d=0.08, high=0.62, length=2.0)
        for x in (-0.42, 0.42):
            O2.poly("Stone", [(x, 0, 0), (x, 8.0, 0), (x, 8.0, 0.08), (x, 0, 0.08)], L(c) * 0.9, 0.2, want=(x, 0, 0))
    mould(F, -1.85, 1.85, [(S + 0.02, 8.78), (S + 0.09, 8.84), (S + 0.13, 8.93), (S + 0.30, 8.98), (S + 0.30, 9.12), (S + 0.36, 9.28), (S + 0.36, 9.33), (0.0, 9.36)], c, ends=(False, False), wear=0.4)
    # the broken pediment, rolled at its ends
    for s in (-1, 1):
        pts = smooth_line([(3.44, 9.36), (2.95, 9.44), (2.42, 9.72), (1.98, 10.18), (1.62, 10.62), (1.22, 10.88), (0.94, 10.86)], 5)
        prof = [(0.0, 0.0), (0.0, 1.10), (0.05, 1.14), (0.06, 1.26)] + [(0.06 + y, 1.26 + x) for x, y in curve((0, 0), (0.14, 0.12), -0.3, 3)] + [(0.20, 1.42), (0.27, 1.44), (0.31, 1.50), (0.36, 1.52), (0.40, 1.48), (0.42, 0.0)]
        base_ = [(u, v - 0.42) for u, v in pts]
        base_[0] = (3.44, 9.34 - 0.36)
        q = [(s * u, v) for u, v in base_]
        q = q if s > 0 else q[::-1]
        sc = [0.98 - 0.12 * i / (len(q) - 1) for i in range(len(q))]
        sweep(F, q, prof, c, wear=0.55, scale=sc if s > 0 else sc[::-1], caps=True)
        for i in range(1, 9):                                                # the little blocks under it
            u, v = q[int(i / 9 * (len(q) - 1))] if s > 0 else q[len(q) - 1 - int(i / 9 * (len(q) - 1))]
            bev(F, u - 0.07, u + 0.07, v - 0.12, v + 0.03, 0.4, 1.10, c, 0.012)
        volute(F, s * 1.02, 10.48, 0.30, 0.1, 1.36, -s, c)
        fillp = [(u, v) for u, v in base_ if v > 9.3]
        lp = [(s * 3.2, 9.34), (s * 1.3, 9.34), (s * 1.1, 10.3)] + [(s * u, v + 0.1) for u, v in reversed(fillp)]
        lp = lp[::-1] if s > 0 else lp
        F.shape("Stone", [lp], 0.55, L(c) * 0.92, 0.2)
        O = Face(F.p(s * 2.27, 0, 1.0), F.U)
        bev(O, -0.36, 0.36, 9.78, 10.16, -0.75, 0.12, c, 0.02, wear=0.1)
        put(CHERUB, O, 0, 10.14, -0.28, 1.06, 1.04, s > 0)


def leafage2(F, w, h, colour, mask):
    """The spandrels: two great scrolls either side, garlands, a mask at the crown."""
    def height(X, Y):
        x, y = np.abs(X - 0.5) * w, Y * h
        Z = np.zeros_like(x)
        for cx, cy, r, st, hd in ((1.42, 2.05, 0.30, 0.4, 1), (1.10, 2.62, 0.30, 3.6, -1), (1.50, 3.05, 0.22, 1.2, 1), (0.95, 3.22, 0.20, 0.2, 1), (1.58, 1.35, 0.20, 2.4, -1), (1.62, 0.75, 0.15, 0.9, 1), (0.95, 1.98, 0.17, 5.0, 1)):
            Z = np.maximum(Z, coil(x, y, cx, cy, r, 1.4, st, hd, 0.075, 0.13))
            Z = np.maximum(Z, rosette(x, y, cx, cy, r * 0.42, 0.13, 6))
            for k in range(6):
                a = 1.05 * k + st
                dx, dy = x - cx - 1.22 * r * math.cos(a), y - cy - 1.22 * r * math.sin(a)
                ca, sa = math.cos(a + 0.9), math.sin(a + 0.9)
                Z = np.maximum(Z, 0.10 * np.sqrt(np.clip(1 - ((dx * ca + dy * sa) / (0.40 * r)) ** 2 - ((-dx * sa + dy * ca) / (0.17 * r)) ** 2, 0, None)))
        return Z
    F.relief("Stone", 0, 0, w, h, height, 104, 100, -0.01, colour, 0.2, mask)


def niche():
    """The arched window over the door: its frame of scrolls and fruit, its own broken pediment, the iron balcony."""
    c = FT.STONE
    F = FRONT
    half, v0, spring = 0.75, 10.5, 12.66
    S = 0.20
    box = (-1.0, 1.0, 10.4, 13.5)
    loop = arch_loop(0, half, v0, spring, 24)
    out = [(-1.20, 10.4), (1.20, 10.4), (1.20, 13.62)] + [(1.20 * math.cos(t) * 1.0, 13.62 + 0.62 * math.sin(t)) for t in np.linspace(0, PI, 13)[1:-1]] + [(-1.20, 13.62)]
    F.shape("Stone", [out, loop], S, mottled(F, c, ((14.3, 1.0),)), 0.2)
    for s in (-1, 1):
        F.poly("Stone", [(s * 1.20, 10.4, 0), (s * 1.20, 13.62, 0), (s * 1.20, 13.62, S), (s * 1.20, 10.4, S)], L(c) * 0.9, 0.2, want=(s, 0, 0))
    tunnel(F, loop, S, -0.32, c, "Stone")
    arched_sash(Face(F.p(0, 0, -0.22), F.U), half, v0, spring, 4, 5, 6)
    pts = [(half, v0)] + [(half * math.cos(t), spring + half * math.sin(t)) for t in np.linspace(0, PI, 25)] + [(-half, v0)]
    sweep(F, pts, [(0.0, -0.03), (0.0, 0.06), (0.05, 0.09), (0.08, 0.04), (0.16, 0.05), (0.20, 0.12), (0.26, 0.14), (0.28, 0.0)], c, d=S, wear=0.25)
    for s in (-1, 1):                                                      # beside it: a scroll, an obelisk on it, fruit hanging, a scroll above
        O = Face(F.p(s * 1.48, 0, 0.0), F.U)
        O.o = O.o + np.array([0, 0, 11.10])

        def height(X, Y, s=s):
            x, y = (X * 0.86 - 0.43) * s, Y * 2.72
            Z = np.where((np.abs(x) < 0.30) & (y < 0.95), 0.07, 0)
            Z = np.maximum(Z, coil(x, y, 0.05, 0.42, 0.33, 1.7, 2.0, 1, 0.075, 0.20))
            Z = np.maximum(Z, coil(x, y, -0.10, 2.32, 0.24, 1.6, 4.0, -1, 0.06, 0.18))
            return np.maximum(Z, np.where((np.abs(x + 0.17) < 0.10) & (y > 0.9) & (y < 2.2), 0.06, 0))
        O.relief("Stone", -0.43, 0, 0.86, 2.72, height, 26, 74, -0.004, c, 0.2)
        put(part(garland, 1.25, 0.24, c, 5), F, s * 1.33, 13.22, 0.10)
        put(OB, F, s * 1.68, 11.98, 0.16, 0.46)
        # the arm of its pediment
        pts = smooth_line([(1.88, 14.40), (1.55, 14.46), (1.24, 14.74), (1.00, 15.12), (0.66, 15.40)], 5)
        q = [(s * u, v) for u, v in pts]
        q = q if s > 0 else q[::-1]
        prof = [(-0.24, 0.0), (-0.24, 0.30), (-0.20, 0.34), (-0.18, 0.44), (-0.08, 0.54), (-0.02, 0.56), (0.02, 0.50), (0.04, 0.0)]
        sweep(F, q, prof, c, wear=0.5, caps=True)
        lp = [(s * 1.80, 14.20), (s * 1.15, 13.95), (s * 0.60, 14.25), (s * 0.60, 15.10)] + [(s * u, v - 0.2) for u, v in reversed(pts)]
        F.shape("Stone", [lp[::-1] if s > 0 else lp], 0.16, L(c) * 0.95, 0.2)
        put(OB, F, s * 1.50, 14.55, 0.24, 0.60)
    O = Face(F.p(0, 0, 0.22), F.U)
    O.o = O.o + np.array([0, 0, 14.72])
    cartouche(O, 1.30, 1.35, 0.30, c, 36, 38)
    for (v0_, w0, d0), (v1_, w1, d1) in zip([(13.42, 0.17, 0.32), (13.62, 0.20, 0.42), (13.95, 0.28, 0.50), (14.18, 0.33, 0.42)][:-1], [(13.62, 0.20, 0.42), (13.95, 0.28, 0.50), (14.18, 0.33, 0.42)]):       # its long keystone
        F.poly("Stone", [(-w0, v0_, d0), (w0, v0_, d0), (w1, v1_, d1), (-w1, v1_, d1)], L(c), 0.2)
        for s in (-1, 1):
            F.poly("Stone", [(s * w0, v0_, 0.1), (s * w0, v0_, d0), (s * w1, v1_, d1), (s * w1, v1_, 0.1)], L(c) * 0.88, 0.2, want=(s, 0, 0))
    F.poly("Stone", [(-0.17, 13.42, 0.1), (0.17, 13.42, 0.1), (0.17, 13.42, 0.32), (-0.17, 13.42, 0.32)], L(c) * 0.7, 0.2, want=(0, -1, 0))
    # the balcony: a moulded corbel and the iron
    P = lambda u, d: tuple(F.p(u, 0, d)[:2])  # noqa: E731
    bow = [P(-0.98, 0.0)] + [P(-0.95 + 1.9 * i / 10, 0.30 + 0.42 * math.sin(PI * i / 10) ** 0.7) for i in range(11)] + [P(0.98, 0.0)]
    ring(bow, [(-0.42, 9.86), (-0.30, 9.90), (-0.24, 10.02), (-0.24, 10.10), (-0.10, 10.18), (-0.06, 10.28), (-0.05, 10.34), (0.02, 10.38), (0.02, 10.47), (-0.02, 10.50)], c, False, 0.5, 0.4, base=0.05, caps=False)
    q = [(-0.95, 0.0)] + [(-0.95 + 1.9 * i / 10, 0.28 + 0.42 * math.sin(PI * i / 10) ** 0.7) for i in range(11)] + [(0.95, 0.0)]
    for t in tessellate_polygon([[Vector((a, b, 0)) for a, b in q]]):
        F.poly("Stone", [(q[i][0], 10.50, q[i][1]) for i in t], L(c) * 0.9, 0.2, want=(0, 1, 0))
        F.poly("Stone", [(q[i][0], 9.86, max(0, q[i][1] - 0.4)) for i in t], L(c) * 0.7, 0.2, want=(0, -1, 0))
    put(part(iron_rail, 0.90, 0.86, 0.40), F, 0, 10.50, 0.12)


# --- The shaft ------------------------------------------------------------------------------------------------------------------
def shaft():
    c = FT.TRIM
    for k in range(4):
        h, w = (FT.HY, FT.HX) if k % 2 == 0 else (FT.HX, FT.HY)
        F = side(k, h)
        r = w / FT.HX
        us = [-3.33 * r, 0.0, 3.33 * r]
        pier = 1.42 * (0.55 + 0.45 * r)
        x0 = w - pier
        z0 = 15.9
        rows = list(FT.SHAFT)
        if k == 0:
            rows = [(16.4, 17.62)] + rows
        holes = [(u - 0.565, u + 0.565, a, b) for a, b in rows for u in us]
        if k == 0:                                                       # (the gable stands before the middle one)
            holes = [q for q in holes if not (abs(q[0] + 0.565) < 0.1 and q[2] < 17)]
        if k == 2:
            holes = [q for q in holes if q[2] > 24.9]
        sheet(F, -x0, x0, z0, FT.CORN2[0], holes, FT.FIELD, tops=((44.86, 1.8), (47.0, 1.0)) + tuple((a - 0.1, 0.8) for a, _ in rows), foot=16.5 if k == 0 else None, much=0.22, deep=0.17, sides="LRT", cell=0.8)
        for a, b in rows:
            for u in us:
                if (u - 0.565, u + 0.565, a, b) in holes:
                    global BLINDS
                    BLINDS = (45, 47, 8)
                    put(SHAFT_W, F, u, a, 0.0, 1.0) if b - a > 1.4 else put(SHAFT_T, F, u, a, 0.0, 1.0)
                    BLINDS = (84, 12, 4)
        top = FT.LEDGE[0]
        for s in (-1, 1):                                                # broad strips between the windows
            a, b = sorted((s * 0.94 * r, s * 2.42 * r))
            strip(F, a, b, z0 if k != 2 else 24.0, top, 0.13, FT.FIELD)
            # the corners' piers, dressed stone with a ragged edge
            a, b = sorted((s * x0, s * w))
            sheet(F, a, b, z0, FT.CORN2[0], (), c, "Trowel", 0.7, ((47.0, 2.0),), None, 0.2, 0.12)
            F.poly("Trowel", [(s * x0, z0, 0), (s * x0, FT.CORN2[0], 0), (s * x0, FT.CORN2[0], 0.12), (s * x0, z0, 0.12)], L(c) * 0.92, 0.3, want=(-s, 0, 0))
            F.poly("Trowel", [(s * w, z0, 0), (s * w, FT.CORN2[0], 0), (s * w, FT.CORN2[0], 0.12), (s * w, z0, 0.12)], L(c) * 0.96, 0.3, want=(s, 0, 0))
            F.poly("Trowel", [(s * w, z0, 0.12), (s * w, FT.CORN2[0], 0.12), (s * (w + 0.12), FT.CORN2[0], 0.0), (s * (w + 0.12), z0, 0.0)], L(c) * 0.98, 0.3, want=(s, 0, 1))
            quoins(F, s * x0, -s, 17.9, top - 0.1, 0.075, c, 0.30, 0.12, 0.44)
            m = s * (x0 + w) / 2
            frame_at(F, m - 0.42 * r, m + 0.42 * r, 18.6, 45.0, 0.12, c, 0.05, 0.016)
            put(CART_S, F, m, 46.15, 0.12, 1.0)
        mould(F, -x0, x0, [(0.0, top - 0.02), (0.05, top), (0.09, top + 0.06), (0.16, top + 0.12), (0.16, top + 0.19), (0.12, top + 0.22), (0.0, top + 0.24)], c, wear=0.4, base=0.04, ends=(False, False))
        for i in range(-3, 4):                                             # little blocks beneath it, and panels over
            bev(F, i * 1.5 * r - 0.07, i * 1.5 * r + 0.07, top - 0.16, top, 0, 0.08, c, 0.012)
        for s in (-1, 1):
            u = s * 1.68 * r
            frame_at(F, u - 0.55 * r, u + 0.55 * r, 45.25, 46.10, 0.0, c, 0.05, 0.03)
        # the corbel table
        n = 7
        p = 2 * (w + 0.0) / n
        for i in range(n):
            u = -w + p * (i + 0.5)
            q = {kk: (P * [p / 1.36, 1, 1], N, C_, U) for kk, (P, N, C_, U) in ARCHLET.items()}
            put(q, F, u, FT.CORBEL, 0.11, 1.0, RNG.uniform(0.96, 1.02))
        for i in range(n + 1):
            put(DROP, F, -w + p * i, FT.CORBEL, 0.11, 1.0)
        F.flat("Stone", -w - 0.1, w + 0.1, FT.CORBEL + 0.1, FT.CORN2[0], 0.125, L(c) * 0.85)
    box = [(FT.HX, FT.AY + FT.HY), (-FT.HX, FT.AY + FT.HY), (-FT.HX, FT.AY - FT.HY), (FT.HX, FT.AY - FT.HY)]
    a, b = FT.CORN2
    ring(box, [(0.10, a - 0.02), (0.47, a - 0.02), (0.50, a + 0.04), (0.50, a + 0.13), (0.56, a + 0.17)] + [(0.56 + x, a + 0.17 + y) for x, y in curve((0, 0), (0.10, 0.16), -0.2, 3)] + [(0.70, a + 0.36), (0.70, a + 0.47), (0.64, b), (0.0, b + 0.02)], c, True, 0.5, 0.55, base=0.05)
    deck(box, b + 0.02, (176, 164, 146))


def strip(F, a, b, z0, z1, d, c):
    sheet(F, a, b, z0, z1, (), c, "Trowel", 0.8, ((z1, 1.8),), None, 0.2, d)
    for u, s in ((a, -1), (b, 1)):
        F.poly("Trowel", [(u, z0, 0), (u, z1, 0), (u, z1, d), (u, z0, d)], L(c) * 0.94, 0.3, want=(s, 0, 0))


def walk():
    """The walk round the bell stage: a parapet with balusters, small obelisks, a turret at each corner."""
    c = FT.TRIM
    z, h = FT.DECK2, FT.RAIL2 - FT.DECK2
    for k in range(4):
        H, w = (FT.HY, FT.HX) if k % 2 == 0 else (FT.HX, FT.HY)
        F = side(k, H)
        r = w / FT.HX
        ends_ = w - 1.35
        dies, panels = [], []
        for s in (-1, 1):
            for a, b in ((0.72, 0.95), (2.38 * r, 2.62 * r), (4.05 * r, 4.05 * r + 0.24)):
                dies.append(tuple(sorted((s * a, s * b))))
            panels.append(tuple(sorted((s * 0.95, s * 2.38 * r))))
            panels.append(tuple(sorted((s * (4.05 * r + 0.24), s * ends_))))
        rail(F, -ends_, ends_, z, h, c, dies, 0.30, 0.42, 0.24, None, panels=panels)
        for s in (-1, 1):
            for u in (0.83, 2.5 * r, 4.17 * r):
                put(OB_S, F, s * u, z + h, 0.27, 1.0, RNG.uniform(0.96, 1.03))
            put(FLOOD, F, s * 1.7, z + 0.02, -0.12, 0.9)
    for sx in (-1, 1):
        for sy in (-1, 1):
            turret(sx * (FT.HX - 0.72), FT.AY + sy * (FT.HY - 0.72))


def octagon(cx, cy, a, turn_=PI / 8):
    """Eight corners, anticlockwise, a from the middle to each side."""
    R = a / math.cos(PI / 8)
    return [(cx + R * math.cos(turn_ + PI / 4 * i), cy + R * math.sin(turn_ + PI / 4 * i)) for i in range(8)]


def turret(x, y):
    c = FT.TRIM
    z, a = FT.DECK2, 1.16
    pts = octagon(x, y, a)
    t = FT.TURRET
    ring(pts, [(0.04, z), (0.04, z + 0.16), (0.0, z + 0.20), (0.0, z + 1.02), (0.03, z + 1.05), (0.08, z + 1.13), (0.08, z + 1.20), (0.02, z + 1.24)], c, True, 0.5, 0.5, base=0.05)
    deck(pts, z + 1.24, c, "Stone", 0.2)
    inner = octagon(x, y, a - 0.10)
    z0, z1 = z + 1.24, t - 0.42
    for i in range(8):
        F, ln = between(inner[i], inner[(i + 1) % 8], i)
        m = ln / 2
        open_ = i % 2 == 1                                                # openings on the four square sides
        if open_:
            loop = arch_loop(m, 0.27, z0 + 0.12, z1 - 0.60, 12)
            F.shape("Stone", [[(0, z0), (ln, z0), (ln, z1), (0, z1)], loop], 0.0, mottled(F, c), 0.2)
            tunnel(F, loop, 0.0, -0.22, c, "Stone")
            F.shape("Stone", [[(0.08, z0), (ln - 0.08, z0), (ln - 0.08, z1), (0.08, z1)], loop], -0.22, L((150, 108, 72)), 0.2)
            B = Face(F.p(ln / 2, 0, -0.22), -F.U)
            B.shape("Stone", [[(-ln / 2, z0), (ln / 2, z0), (ln / 2, z1), (-ln / 2, z1)], [(q[0] - m, q[1]) for q in loop]], 0.0, L((168, 124, 84)), 0.2)
            sweep(F, [(m + 0.27, z0 + 0.12)] + [(m + 0.27 * math.cos(q), z1 - 0.60 + 0.27 * math.sin(q)) for q in np.linspace(0, PI, 13)] + [(m - 0.27, z0 + 0.12)], [(0.0, 0.0), (0.0, 0.03), (0.05, 0.035), (0.06, 0.0)], c)
        else:
            F.flat("Stone", 0, ln, z0, z1, 0, L(c))
            B = Face(F.p(ln / 2, 0, -0.22), -F.U)
            B.flat("Stone", -ln / 2, ln / 2, z0, z1, 0, L((168, 124, 84)))
            frame_at(F, m - 0.24, m + 0.24, z0 + 0.2, z1 - 0.15, 0.0, c, 0.04, 0.02)
            for v in (z0 + 0.55, z0 + 1.05, z0 + 1.5):
                lathe_out(F, m, v, [(0.10, 0), (0.10, 0.02), (0.05, 0.04), (0, 0.045)], L(c), "Stone", 8, 0.2)
    ring(inner, [(0.0, z1 - 0.02), (0.05, z1), (0.05, z1 + 0.09), (0.02, z1 + 0.12), (0.02, z1 + 0.18), (0.12, z1 + 0.26), (0.20, z1 + 0.32), (0.20, z1 + 0.39), (0.17, t)], c, True, 0.5, 0.4, base=0.04)
    G.poly("Stone", [(*q, z1) for q in octagon(x, y, a + 0.12)], (150, 108, 72), 0.2, want=(0, 0, -1))         # its ceiling
    copper_roof(octagon(x, y, a - 0.10), [(0.24, t - 0.01), (0.25, t + 0.03), (-0.10, t + 0.22), (-0.45, t + 0.48), (-0.72, t + 0.78), (-0.90, t + 0.95)], (74, 66, 58), 0.022)
    f = FT.TURRET_TIP - t
    k = (88, 122, 104)
    lathe("Enamel", (x, y), [(0.20, t + 0.93), (0.20, t + 1.0), (0.11, t + 1.05), (0.10, t + 1.10), (0.22, t + 1.18), (0.25, t + 1.28), (0.20, t + 1.38), (0.07, t + 1.45), (0.05, t + 1.6), (0.03, t + f - 0.1), (0.0, t + f)], k, 0.6, 10)
    for j in range(3):
        v = t + 1.62 + 0.27 * j
        for q in range(6):
            a_ = 2 * PI * q / 6 + j
            r = 0.19 - 0.045 * j
            tube("Enamel", [(x, y, v), (x + r * 0.7 * math.cos(a_), y + r * 0.7 * math.sin(a_), v + 0.03), (x + r * math.cos(a_), y + r * math.sin(a_), v + 0.17), (x + r * 0.75 * math.cos(a_), y + r * 0.75 * math.sin(a_), v + 0.23)], [0.02, 0.028, 0.022, 0.006], k, 0.6, 4)


def verdigris(base_, u, z, much=1.0):
    """Copper's colour: green where it is washed, dark in the runs."""
    c = L(base_)
    s = 0.5 * vn(u * 6.1 + 17) + 0.3 * vn(u * 17.0 + z * 1.3) + 0.2 * vn(z * 7.0 + u * 2.0)
    return c * (1 - 0.62 * much * max(0.0, s - 0.42) * 1.9) * (0.92 + 0.16 * vn(z * 3.1 + u * 0.8))


def copper_roof(points, prof, colour, seam=0.03, rib=0.045, ribc=None):
    """An eight-sided roof of lapped sheets: prof [(d, z)] going up from the eave, rolls along its hips."""
    m = len(points)
    cen = np.mean(np.array(points), 0)
    a0 = np.linalg.norm((np.array(points[0]) + points[1]) / 2 - cen)
    q = []
    for (d0, z0), (d1, z1) in zip(prof[:-1], prof[1:]):
        n = max(1, int(round(math.hypot(d1 - d0, z1 - z0) / 0.24)))
        for i in range(n):
            q.append((d0 + (d1 - d0) * i / n, z0 + (z1 - z0) * i / n, d0 + (d1 - d0) * (i + 1) / n, z0 + (z1 - z0) * (i + 1) / n))
    for i in range(m):
        A, B = np.array(points[i]) - cen, np.array(points[(i + 1) % m]) - cen
        tang = (B - A) / np.linalg.norm(B - A)
        out = np.array([tang[1], -tang[0]])
        for j, (d0, z0, d1, z1) in enumerate(q):
            k0, k1 = (a0 + d0 + seam) / a0, (a0 + d1) / a0
            ln = np.linalg.norm(B - A)
            n = max(2, int(ln / 0.16))
            nz = np.array([out[0] * (z1 - z0), out[1] * (z1 - z0), d0 - d1])
            f = RNG.uniform(0.90, 1.08)
            for s in range(n):
                t0, t1 = s / n, (s + 1) / n
                P = [(*(cen + (A + (B - A) * t) * k), z) for t, k, z in ((t0, k0, z0), (t1, k0, z0), (t1, k1, z1), (t0, k1, z1))]
                cs = [verdigris(colour, 13.7 * i + t * ln, z) * f for t, z in ((t0, z0), (t1, z0), (t1, z1), (t0, z1))]
                G.poly("Enamel", P, cs, 0.62, want=nz)
                if j:                                                        # the lap's edge
                    k_ = (a0 + d0) / a0
                    P = [(*(cen + (A + (B - A) * t) * k), z0) for t, k in ((t0, k_), (t1, k_), (t1, k0), (t0, k0))]
                    G.poly("Enamel", P, cs[0] * 0.45, 0.7, want=(0, 0, -1))
        tube("Enamel", [(*(cen + A * (a0 + d + 0.012) / a0), z) for d, z in prof], rib, L(ribc or colour) * 0.8, 0.6, 6)


# --- The bell stage ----------------------------------------------------------------------------------------------------------------
def bell():
    c = FT.TRIM
    z0 = FT.DECK2
    cap0, cap1 = FT.BCAP
    for k in range(4):
        h, w = (FT.BY, FT.BX) if k % 2 == 0 else (FT.BX, FT.BY)
        F = side(k, h - 0.10)
        r = w / FT.BX
        spring, R = FT.BARCH
        wins = [(s * 3.28 * r - 0.49, s * 3.28 * r + 0.49, *FT.BWIN) for s in (-1, 1)]
        big = (-1.72, 1.72, z0, spring + 1.62)
        sheet(F, -w + 0.1, w - 0.1, z0, FT.BARC, wins + [big], c, "Trowel", 0.7, ((55.3, 1.2), (53.3, 0.8)), None, 0.2, deep=0.22)
        loop = arch_loop(0, R, z0, spring, 24)
        F.shape("Trowel", [[(-1.72, z0), (1.72, z0), (1.72, spring + 1.62), (-1.72, spring + 1.62)], [(u, max(v, z0 + 0.001)) for u, v in loop]], 0.0, mottled(F, c), 0.3)
        deep = 0.55
        tunnel(F, loop[1:] + loop[:1], 0.0, -deep, c, "Stone")
        B = Face(F.p(0, 0, -deep), F.U, F.seed + 5)
        aw = arch_loop(0, 0.53, 53.10, 53.95, 14)
        B.shape("Trowel", [loop, aw], 0.0, mottled(B, c, ((53.1, 0.8),)), 0.3)
        tunnel(B, aw, 0.0, -0.2, c, "Stone")
        arched_sash(Face(B.p(0, 0, -0.13), F.U), 0.53, 53.10, 53.95, 3, 2, 4)
        mould(B, -R, R, [(0.0, 52.72), (0.05, 52.76), (0.12, 52.86), (0.16, 52.90), (0.16, 52.98), (0.12, 53.02), (0.0, 53.06)], c, ends=(False, False), wear=0.4)
        disc(B, 0, 51.55, 0.50, c)
        frame_at(B, -R + 0.22, R - 0.22, 50.75, 52.50, 0.0, c, 0.06, 0.03)
        # the arch's own mouldings, on narrow piers of carving
        pts = [(math.cos(t) * R, spring + math.sin(t) * R) for t in np.linspace(0, PI, 31)]
        sweep(F, pts, [(0.0, -0.04), (0.0, 0.06), (0.06, 0.08), (0.10, 0.04), (0.18, 0.05), (0.22, 0.12), (0.28, 0.14), (0.30, 0.0)], c, wear=0.25)
        for s in (-1, 1):
            a, b = sorted((s * (R - 0.02), s * (R + 0.40)))
            mould(F, a, b, [(0.02, spring - 0.34), (0.08, spring - 0.30), (0.09, spring - 0.20), (0.17, spring - 0.10), (0.17, spring - 0.03), (0.08, spring)], c, back=0.4, wear=0.3)
            O = Face(F.p(a + 0.05, 0, 0.02), F.U)
            O.o = O.o + np.array([0, 0, 49.6])
            leafage(O, 0.30, 3.05, 0.07, c, 9, 70, 7, None, 0.13)
            u = s * 3.28 * r
            disc(F, u, 51.45, 0.46, c)
            frame_at(F, u - 0.60 * r, u + 0.60 * r, 50.55, 52.45, 0.0, c, 0.05, 0.03)
            mould(F, u - 0.66 * r, u + 0.66 * r, [(0.0, 53.12), (0.05, 53.16), (0.10, 53.24), (0.14, 53.30), (0.14, 53.38), (0.10, 53.42), (0.0, 53.44)], c, wear=0.5)
            put(part(sash, 0.98, FT.BWIN[1] - FT.BWIN[0], 2, 2), F, u, FT.BWIN[0], -0.15)
            frame_at(F, u - 0.60, u + 0.60, FT.BWIN[0] - 0.02, FT.BWIN[1] + 0.12, 0.0, c, 0.10, 0.03)
            for m in (4.42 * r + (w - 4.42 * r - 0.43 if False else 0), 2.17 * r):      # the pilasters
                hw = 0.38 if r > 0.95 else 0.36
                m = min(m, w - hw - 0.02)
                x0, x1 = s * m - hw, s * m + hw
                bev(F, x0, x1, z0 + 0.9, cap0 + 0.02, 0, 0.13, c, 0.015, tint=0.02)
                frame_at(F, x0 + 0.09, x1 - 0.09, z0 + 1.1, cap0 - 0.15, 0.13, c, 0.04, 0.012)
                mould(F, x0 - 0.05, x1 + 0.05, [(0.21, z0), (0.21, z0 + 0.62), (0.18, z0 + 0.70), (0.20, z0 + 0.78), (0.16, z0 + 0.86), (0.13, z0 + 0.92)], c, wear=0.2)
                put(FLAT_CAP, F, s * m, cap0, 0.13, 1.0, RNG.uniform(0.97, 1.03))
            # carving in the spandrels
            O = Face(F.p(s * 1.70 if s < 0 else 0.55, 0, 0.0), F.U)
            O.o = O.o + np.array([0, 0, spring + 0.30])
            a0 = -1.70 if s < 0 else 0.55
            leafage(O, 1.15, FT.BARC - spring - 0.32, 0.10, c, 28, 46, 11 + k, lambda X, Y, a0=a0: np.hypot(a0 + X * 1.15, 0.30 + Y * (FT.BARC - spring - 0.32)) > R + 0.30, 0.26)
        put(CART_BELL, F, 0, 55.42, 0.42, 1.0)
        F.bar("Stone", -0.5, 0.5, 54.9, 56.1, 0, 0.42, L(c) * 0.9, 0.2, "LRB")
    # the entablature, its middle set back on every side
    hx, hy = FT.BX, FT.BY

    def broken(e):
        out = []
        for k in range(4):
            h, w = (hy, hx) if k % 2 == 0 else (hx, hy)
            m = 1.62
            out += [FT.turn(k, u, d) for u, d in ((-m, h + e), (-m, h + e - 0.24), (m, h + e - 0.24), (m, h + e), (w + e, h + e))]
        return out
    A = FT.BARC
    b0, b1 = FT.BCORN
    ring(broken(0.0), [(-0.5, A), (0.06, A), (0.06, A + 0.12), (0.10, A + 0.15), (0.10, A + 0.26), (0.15, A + 0.30), (0.05, A + 0.32), (0.05, b0 - 0.14), (0.10, b0 - 0.10), (0.10, b0 + 0.12)], c, True, 0.5, 0.3, base=0.03)
    ring(broken(0.0), [(0.10, b0 + 0.10), (0.30, b0 + 0.12), (0.33, b0 + 0.18)] + [(0.33 + x, b0 + 0.18 + y) for x, y in curve((0, 0), (0.12, 0.12), -0.3, 3)] + [(0.66, b0 + 0.33), (0.66, b0 + 0.50), (0.70, b0 + 0.53)] + [(0.70 + x, b0 + 0.53 + y) for x, y in curve((0, 0), (0.15, 0.20), -0.2, 4)] + [(0.86, b0 + 0.79), (0.84, b1), (-0.6, b1 + 0.03)], c, True, 0.45, 0.5, base=0.05)
    pts = broken(0.0)
    for i in range(len(pts)):                                              # its dentils
        F, ln = between(pts[i], pts[(i + 1) % len(pts)])
        if ln < 0.5:
            continue
        n = int(ln / 0.215)
        for j in range(n):
            u = ln * (j + 0.5) / n
            F.bar("Stone", u - 0.058, u + 0.058, b0 - 0.08, b0 + 0.11, 0.08, 0.22, L(c), 0.2, "FLRB")
    for k in range(4):                                                      # shields and scrolls in the frieze over the windows
        h, w = (hy, hx) if k % 2 == 0 else (hx, hy)
        F = side(k, h)
        for s in (-1, 1):
            put(CART_S, F, s * 3.28 * w / hx, A + 0.54, 0.05, 0.72)
    deck([FT.turn(k, w, h) for k, w, h in ((0, hx, hy), (1, hy, hx), (2, hx, hy), (3, hy, hx))], b1 + 0.02, (170, 160, 144))
    # the balustrade and its obelisks
    e = -0.02
    h = FT.BRAIL - b1
    for k in range(4):
        H, w = (hy, hx) if k % 2 == 0 else (hx, hy)
        F = side(k, H + e)
        r = w / hx
        us = [-w + 0.42, -2.18 * r, 0.0, 2.18 * r, w - 0.42]
        rail(F, -w + 0.02, w - 0.02, b1, h, c, [(u - 0.27, u + 0.27) for u in us], 0.34, 0.0, 0.225)
        for i, u in enumerate(us):
            z = b1 + h
            if i in (0, 4):
                continue
            bev(F, u - 0.30, u + 0.30, z - 0.02, z + 0.18, -0.46, 0.12, c, 0.02)
            put(OB_B, F, u, z + 0.17, -0.17, (FT.OB_TIP - z - 0.17) / 2.55, RNG.uniform(0.97, 1.03))
        for s in (-1, 1):                                                 # the corners carry one for each side
            u = s * (w - 0.86)
            bev(F, u - 0.30, u + 0.30, z - 0.02, z + 0.18, -0.46, 0.12, c, 0.02)
            bev(F, u - 0.27, u + 0.27, b1 + 0.16, z - 0.21, -0.32, -0.02, c, 0.01)
            put(OB_B, F, u, z + 0.17, -0.17, (FT.OB_TIP - z - 0.17) / 2.55, RNG.uniform(0.97, 1.03))
            put(FLOOD, F, s * 1.9, b1 + 0.03, -0.75, 0.8)


def disc(F, u, v, r, c):
    """A plain round boss in a moulded ring."""
    lathe_out(F, u, v, [(r, 0.0), (r, 0.06), (r * 0.94, 0.09), (r * 0.80, 0.09), (r * 0.74, 0.05), (r * 0.70, 0.03), (0.0, 0.03)], L(c), "Stone", 28, 0.2)


# --- The lantern ------------------------------------------------------------------------------------------------------------------------
def round_corners(a, out_, half):
    """The eight sides at a from the axis, with a block breaking out at each corner to `out_` from it."""
    pts = []
    n22, s22 = math.cos(PI / 8), math.sin(PI / 8)
    for i in range(8):
        t = PI / 8 + PI / 4 * i
        e, q = np.array([math.cos(t), math.sin(t)]), np.array([-math.sin(t), math.cos(t)])
        s = (a - half * s22) / n22
        for x, y in ((s, -half), (out_, -half), (out_, half), (s, half)):
            p = e * x + q * y
            pts.append((p[0], FT.AY + p[1]))
    return pts


def crown():
    c = FT.TRIM
    ax = (0.0, FT.AY)
    z0 = FT.BCORN[1]
    a = 2.42                                                                # its walls, from the axis
    col_r = 2.98
    pl = octagon(*ax, 3.06)
    ring(pl, [(0.10, z0), (0.10, z0 + 0.5), (0.0, z0 + 0.6), (0.0, 59.9), (0.05, 59.95), (0.05, 60.1), (0.16, 60.22), (0.24, 60.32), (0.24, 60.50), (0.18, 60.56), (0.18, FT.LPLINTH - 0.02), (0.14, FT.LPLINTH)], c, True, 0.5, 0.5, base=0.05)
    deck(octagon(*ax, 3.22), FT.LPLINTH, c, "Stone", 0.2)
    z1, (zc, zi) = FT.LCOL, FT.LCAP
    A, B = FT.LCORN
    wall_ = octagon(*ax, a)
    spring = 65.95
    for i in range(8):
        F, ln = between(wall_[i], wall_[(i + 1) % 8], i)
        m = ln / 2
        half = 0.60
        loop = arch_loop(m, half, FT.LPLINTH, spring, 18)
        F.shape("Trowel", [[(0, FT.LPLINTH), (ln, FT.LPLINTH), (ln, zi), (0, zi)], [(u, max(v, FT.LPLINTH + 0.001)) for u, v in loop]], 0.0, mottled(F, c, ((68.6, 1.5),)), 0.3)
        tunnel(F, loop[1:] + loop[:1], 0.0, -0.26, c, "Stone")
        N_ = Face(F.p(m, 0, -0.26), F.U, F.seed)
        lp = [(u - m, v) for u, v in loop]
        if i % 2 == 0:
            eye = [(0.33 * math.cos(t), 65.35 + 0.33 * math.sin(t)) for t in np.linspace(0, 2 * PI, 21)[:-1]]
            N_.shape("Trowel", [lp, eye], 0.0, mottled(N_, c), 0.3)
            tunnel(N_, eye, 0.0, -0.20, c, "Stone")
            sweep(N_, eye, [(0.0, 0.0), (0.0, 0.03), (0.06, 0.04), (0.08, 0.0)], c, closed=True)
            N_.shape("Glass", [eye], -0.14, L(PANE), room(None, "dark"))
            for t in (0, PI / 2):
                N_.tube("Enamel", [(-0.33 * math.cos(t), 65.35 - 0.33 * math.sin(t), -0.12), (0.33 * math.cos(t), 65.35 + 0.33 * math.sin(t), -0.12)], 0.014, FT.FRAME, 0.42, 4)
        else:
            N_.shape("Trowel", [lp], 0.0, mottled(N_, c), 0.3)
        # the arch on little piers, a shield hanging over it, carved spandrels
        sweep(F, [(m + half * math.cos(t), spring + half * math.sin(t)) for t in np.linspace(0, PI, 21)], [(0.0, -0.03), (0.0, 0.05), (0.05, 0.07), (0.08, 0.04), (0.13, 0.06), (0.15, 0.0)], c)
        for s in (-1, 1):
            u = m + s * (half + 0.09)
            bev(F, u - 0.09, u + 0.09, FT.LPLINTH, spring - 0.2, 0, 0.06, c, 0.012, tint=0.02)
            mould(F, u - 0.13, u + 0.13, [(0.03, spring - 0.22), (0.09, spring - 0.17), (0.13, spring - 0.10), (0.13, spring - 0.04), (0.06, spring)], c, back=0.05, wear=0.3)
        O = Face(F.p(m - 0.86, 0, 0.005), F.U)
        O.o = O.o + np.array([0, 0, spring])
        leafage(O, 1.72, zc + 0.12 - spring, 0.07, c, 40, 40, 21 + i % 2, lambda X, Y: np.hypot(X * 1.72 - 0.86, Y * (zc + 0.12 - spring)) > half + 0.17, 0.22)
        S = Face(F.p(m, 0, 0.0), F.U)
        shield(S, 66.75, 69.35, c)
        rail(S, -0.72, 0.72, FT.LPLINTH, 0.95, c, (), 0.18, 0.46, 0.21)
    for i in range(8):                                                       # the columns at the corners
        t = PI / 8 + PI / 4 * i
        q = (ax[0] + col_r * math.cos(t), ax[1] + col_r * math.sin(t))
        O = Face((q[0], q[1], 0), (-math.sin(t), math.cos(t)))               # (faces out along the corner)
        bev(O, -0.40, 0.40, FT.LPLINTH - 0.01, z1 + 0.16, -0.5, 0.40, c, 0.015)
        spin(O, [(0.38, z1 + 0.15)] + curve((0.38, z1 + 0.15), (0.35, z1 + 0.30), 0.6, 4) + [(0.33, z1 + 0.34)] + [(0.315 - 0.045 * x ** 1.6, z1 + 0.34 + (zc - z1 - 0.34) * x) for x in np.linspace(0, 1, 7)] + [(0.31, zc + 0.02), (0.31, zc + 0.07), (0.275, zc + 0.09), (0.275, zc + 0.20)] + curve((0.29, zc + 0.20), (0.36, zc + 0.30), 0.3, 3), L(c), 22)
        bev(O, -0.40, 0.40, zc + 0.29, zc + 0.42, -0.7, 0.40, c, 0.012)
        bev(O, -0.36, 0.36, zc + 0.42, zi + 0.02, -0.8, 0.36, c, 0.012)
        bev(O, -0.34, 0.34, zi, A, -0.8, 0.34, c, 0.012)
        frame_at(O, -0.24, 0.24, zi + 0.08, A - 0.08, 0.34, c, 0.04, 0.02)
        lathe_out(O, 0, (zi + A) / 2, [(0.12, 0.34), (0.10, 0.38), (0, 0.40)], L(c), "Stone", 4, 0.2)
    ring(wall_, [(0.0, zi - 0.02), (0.05, zi), (0.05, zi + 0.12), (0.09, zi + 0.15), (0.0, zi + 0.18), (0.0, A)], c, True, 0.5, 0.2)
    pts = round_corners(a, col_r + 0.34, 0.36)
    ring(pts, [(0.0, A - 0.06), (0.05, A - 0.04), (0.07, A + 0.04), (0.12, A + 0.08)] + [(0.12 + x, A + 0.08 + y) for x, y in curve((0, 0), (0.10, 0.12), -0.3, 3)] + [(0.34, A + 0.23), (0.34, A + 0.42), (0.38, A + 0.45)] + [(0.38 + x, A + 0.45 + y) for x, y in curve((0, 0), (0.12, 0.25), -0.2, 4)] + [(0.51, A + 0.76), (0.48, B), (-0.7, B + 0.04)], c, True, 0.4, 0.6, base=0.06)
    deck(octagon(*ax, a + 0.35), B + 0.04, c, "Stone", 0.2)
    # the balustrade over it, urns at its corners
    h = FT.LRAIL - B
    rr = octagon(*ax, 2.62)
    for i in range(8):
        F, ln = between(rr[i], rr[(i + 1) % 8], i)
        rail(F, 0.24, ln - 0.24, B + 0.02, h - 0.12, c, (), 0.24, 0.0, 0.235)
        t = PI / 8 + PI / 4 * i
        q = (ax[0] + 2.80 * math.cos(t), ax[1] + 2.80 * math.sin(t))
        O = Face((q[0], q[1], 0), (-math.sin(t), math.cos(t)))
        P = lambda u, d: tuple(O.p(u, 0, d)[:2])  # noqa: E731
        s = 0.31
        ring([P(-s, -s), P(-s, s), P(s, s), P(s, -s)], [(0.05, B), (0.05, B + 0.20), (0.0, B + 0.25), (0.0, B + h - 0.24), (0.04, B + h - 0.20), (0.06, B + h - 0.12), (0.10, B + h - 0.08), (0.10, B + h - 0.02), (0.06, B + h)], c, True, 0.5, 0.4, base=0.04)
        O.poly("Stone", [(-s - 0.05, B + h, -s - 0.05), (s + 0.05, B + h, -s - 0.05), (s + 0.05, B + h, s + 0.05), (-s - 0.05, B + h, s + 0.05)], L(c), 0.2, want=(0, 1, 0))
        frame_at(O, -0.20, 0.20, B + 0.36, B + h - 0.34, s, c, 0.04, 0.015)
        put(URN, O, 0, B + h, 0, 1.0)
        if i % 2 == 0:
            put(FLOOD, F, ln / 2, B + 0.06, -0.42, 0.75)
    # the drum
    dr = octagon(*ax, 2.02)
    D = FT.DRUM
    for i in range(8):
        F, ln = between(dr[i], dr[(i + 1) % 8], i)
        m = ln / 2
        w = 0.62
        hole = (m - w / 2, m + w / 2, 72.45, 73.15)
        sheet(F, 0, ln, B, D - 0.2, [hole], c, "Trowel", 0.5, ((74.1, 0.8),), deep=0.14)
        O = Face(F.p(m, 0, -0.10), F.U)
        put(part(sash, w, 0.70, 2, 1, False), O, 0, 72.45)
    ring(dr, [(0.0, D - 0.36), (0.04, D - 0.34), (0.05, D - 0.24), (0.12, D - 0.16), (0.17, D - 0.12), (0.17, D - 0.03), (0.13, D)], c, True, 0.4, 0.5, base=0.05)
    deck(octagon(*ax, 2.16), D, c, "Stone", 0.2)
    # the dome, and the copper lantern on it
    dome = [(-0.02, D - 0.01)] + [(-2.02 + 2.02 * (1 - 0.47 * (1 - math.cos(t)) / 1.0) - 0.0, D + (FT.DOME - D) * math.sin(t) ** 1.0) for t in np.linspace(0.05, PI / 2, 10)]
    copper_roof(dr, dome, FT.COPPER, 0.016, 0.055, (92, 128, 112))
    k = (74, 92, 82)
    top = FT.DOME
    ln_ = octagon(*ax, 0.78)
    ring(octagon(*ax, 1.02), [(0.0, top - 0.10), (0.08, top - 0.04), (0.10, top + 0.04), (0.02, top + 0.12), (-0.10, top + 0.16), (-0.12, top + 0.26), (-0.06, top + 0.31), (-0.10, top + 0.35)], k, True, 0.3, 0.5, "Enamel", 0.62)
    deck(octagon(*ax, 0.95), top + 0.34, k, "Enamel", 0.62)
    r0, r1 = FT.COP_ROOF
    for i in range(8):
        F, ln = between(ln_[i], ln_[(i + 1) % 8], i)
        m = ln / 2
        loop = arch_loop(m, 0.17, top + 0.34, r0 - 0.36, 10)
        cc = L(k) * RNG.uniform(0.85, 1.1)
        F.shape("Enamel", [[(0, top + 0.34), (ln, top + 0.34), (ln, r0), (0, r0)], [(u, max(v, top + 0.341)) for u, v in loop]], 0.0, cc, 0.62)
        tunnel(F, loop[1:] + loop[:1], 0.0, -0.10, cc * 0.6, "Enamel", alpha=0.62)
        F.flat("Enamel", m - 0.2, m + 0.2, top + 0.34, r0 - 0.1, -0.10, L((14, 18, 17)), 0.8)
        t = PI / 8 + PI / 4 * i
        q = (ax[0] + 0.90 * math.cos(t), ax[1] + 0.90 * math.sin(t))
        lathe("Enamel", q, [(0.085, top + 0.34), (0.085, top + 0.42), (0.06, top + 0.46), (0.05, r0 - 0.20), (0.075, r0 - 0.15), (0.085, r0 - 0.08), (0.085, r0)], L(k) * 0.9, 0.6, 8)
    ring(ln_, [(0.10, r0 - 0.08), (0.20, r0 - 0.03), (0.21, r0 + 0.07), (0.26, r0 + 0.12), (0.30, r0 + 0.20), (0.30, r0 + 0.27), (0.24, r0 + 0.32)], k, True, 0.3, 0.6, "Enamel", 0.62)
    copper_roof(octagon(*ax, 0.95), [(0.08, r0 + 0.31), (-0.18, r1 - 0.02), (-0.36, r1 + 0.28), (-0.55, r1 + 0.52), (-0.74, FT.COP_TOP - 0.04), (-0.78, FT.COP_TOP)], (86, 98, 88), 0.01, 0.03)
    vane()


def vane():
    """The weather vane: a turned stem and ball, four arms with letters, a galleon in full sail, heading north-east."""
    k = FT.DARKCOPPER
    x, y = 0.0, FT.AY
    z, b = FT.COP_TOP, FT.BALL
    s = FT.SHIP
    lathe("Enamel", (x, y), [(0.24, z - 0.03), (0.22, z + 0.05), (0.10, z + 0.12), (0.09, z + 0.22), (0.20, z + 0.32), (0.24, z + 0.42), (0.18, z + 0.52), (0.08, z + 0.60), (0.07, b - 0.33)] + [(0.29 * math.sin(t), b - 0.29 * math.cos(t)) for t in np.linspace(0.35, PI - 0.35, 9)] +
          [(0.07, b + 0.33), (0.07, b + 0.42), (0.16, b + 0.48), (0.17, b + 0.56), (0.08, b + 0.62), (0.05, b + 0.70), (0.04, s - 0.45)], k, 0.5, 16)
    zz = b + 0.10
    for i, l_ in enumerate("NWSE"):                                          # x is north, y west
        t = i * PI / 2
        d = np.array([math.cos(t), math.sin(t)])
        tube("Enamel", [(x + d[0] * 0.2, y + d[1] * 0.2, zz), (x + d[0] * 1.12, y + d[1] * 1.12, zz)], 0.018, k, 0.5, 5)
        tube("Enamel", [(x + d[0] * 1.02, y + d[1] * 1.02, zz), (x + d[0] * 1.22, y + d[1] * 1.22, zz)], [0.055, 0.002], k, 0.5, 5)
        for sg in (1, -1):
            F = Face((x + d[0] * 0.72, y + d[1] * 0.72, 0), d * sg)
            letters(F, l_, 0, zz - 0.13, 0.27, 0.012, k, "Enamel", 0.5, "Arial Bold.ttf")
    a = math.radians(28)
    U = np.array([math.cos(a), math.sin(a)])
    F = Face((x, y, 0), U)
    F.o = F.o + np.array([0, 0, s])
    # the hull, lofted: (along, half beam, keel, deck)
    st = [(-0.98, 0.03, 0.06, 0.34), (-0.82, 0.13, -0.10, 0.33), (-0.55, 0.19, -0.27, 0.15), (-0.2, 0.22, -0.36, 0.04), (0.15, 0.21, -0.36, 0.02), (0.45, 0.17, -0.28, 0.08), (0.66, 0.10, -0.14, 0.20), (0.80, 0.03, 0.04, 0.24)]
    hull = []
    for u, w, lo, hi in st:
        hull.append([(u, hi, w)] + [(u, lo + (hi - lo) * (1 - math.cos(q)) * 0.6, w * math.sin(q) ** 0.6) for q in (1.2, 0.8, 0.4)] + [(u, lo, 0.0)])
    c = L(k)
    for A, B in zip(hull[:-1], hull[1:]):
        for m in (1, -1):
            for i in range(4):
                q = [A[i], B[i], B[i + 1], A[i + 1]]
                F.poly("Enamel", [(p[0], p[1], p[2] * m) for p in q], c * (0.9 + 0.2 * (i % 2)), 0.5, want=(0, -0.3, m))
        F.poly("Enamel", [(A[0][0], A[0][1], -A[0][2]), (B[0][0], B[0][1], -B[0][2]), (B[0][0], B[0][1], B[0][2]), (A[0][0], A[0][1], A[0][2])], c * 0.8, 0.5, want=(0, 1, 0))
    F.tube("Enamel", [(0.72, 0.16, 0), (1.18, 0.42, 0)], [0.025, 0.012], k, 0.5, 5)
    for u, top in ((-0.62, 1.05), (0.02, 1.52), (0.50, 1.12)):
        F.tube("Enamel", [(u, 0.0, 0), (u, top, 0)], [0.024, 0.010], k, 0.5, 6)
    F.tube("Enamel", [(-0.1, 0.0, 0.0), (-0.1, FT.TIP - s, 0.0)], [0.02, 0.006], (150, 110, 74), 0.35, 5)      # the lightning rod
    for u, z0, z1, w0, w1 in ((-0.62, 0.42, 0.88, 0.42, 0.30), (0.02, 0.22, 0.80, 0.62, 0.50), (0.02, 0.86, 1.28, 0.46, 0.32), (0.50, 0.30, 0.72, 0.48, 0.38), (0.50, 0.76, 1.02, 0.34, 0.24)):
        n = 6
        for i in range(n):                                                   # sails set across the hull, bellied forward
            for j in range(n):
                q = []
                for a_, b_ in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                    t, v = a_ / n * 2 - 1, b_ / n
                    w = (w0 + (w1 - w0) * v) * 0.62
                    q.append((u + 0.05 + 0.20 * (1 - t * t) * math.sin(PI * min(1, v * 0.9 + 0.08)), z0 + (z1 - z0) * v, t * w))
                for sg in (1, -1):
                    F.poly("Enamel", [(p[0] + 0.004 * sg, p[1], p[2]) for p in q], c * (1.0 + 0.25 * (j / n)), 0.5, want=(sg, 0, 0))
        F.tube("Enamel", [(u + 0.03, z1, -w1 * 0.66), (u + 0.03, z1, w1 * 0.66)], 0.013, k, 0.5, 4)
    for p, q in (((1.16, 0.41, 0), (0.50, 1.12, 0)), ((0.50, 1.12, 0), (0.02, 1.50, 0)), ((0.02, 1.50, 0), (-0.62, 1.04, 0)), ((-0.62, 1.04, 0), (-0.96, 0.34, 0))):
        F.tube("Enamel", [p, q], 0.007, k, 0.5, 3)
    for u, z0 in ((0.02, 1.50), (0.50, 1.10)):
        for sg in (1, -1):
            F.poly("Enamel", [(u, z0, 0.004 * sg), (u - 0.30, z0 + 0.05, 0.004 * sg), (u, z0 + 0.12, 0.004 * sg)], c, 0.5, want=(0, 0, sg))


def shield(F, v0, v1, c):
    """The long shields hung on the lantern's frieze: a console at the foot, a field with charges on it."""
    h, w = v1 - v0 - 0.62, 0.62
    O = Face(F.p(0, 0, 0.05), F.U)
    O.o = O.o + np.array([0, 0, v0 + 0.62])

    def height(X, Y):
        x, y = (X - 0.5) * w, Y * h
        edge = np.minimum(np.minimum(w / 2 - np.abs(x), h - y), y + 0.12 - np.abs(x) * 0.36)
        Z = 0.17 + 0.05 * np.clip(1 - (edge / 0.06), 0, 1)
        for cy, r in ((0.35, 0.10), (0.72, 0.11), (1.10, 0.12)):
            Z = np.maximum(Z, 0.17 + rosette(x, y, 0, cy * h / 1.98 * 1.15, r, 0.06, 5))
            Z = np.maximum(Z, 0.17 + 0.05 * np.sqrt(np.clip(1 - ((y - (cy * h / 1.98 * 1.15 + 0.17)) / 0.03) ** 2 - (x / 0.18) ** 2, 0, None)))
        return Z
    O.relief("Stone", -w / 2, 0, w, h, height, 18, 44, 0.0, c, 0.2)
    O.bar("Stone", -w / 2, w / 2, 0, h, -0.1, 0.17, L(c), 0.2, "LRTB")
    put(part(bracket, 0.32, 0.66, 0.34, c), F, 0, v0, 0.02)


# --- Behind: the plain wing and the tiled block ------------------------------------------------------------------------------------------------
def steel(F, w, h, lights, cols, rows, transom):
    casement(F, w, h, lights, cols, rows, transom, 0.12, 0.07)


def louvres(F, w, h, leaves=1):
    c = L((34, 48, 52))
    F.flat("Enamel", -w / 2, w / 2, 0, h, -0.14, c * 0.25, 0.7)
    for x0, x1, y0, y1 in ((-w / 2, w / 2, 0, 0.07), (-w / 2, w / 2, h - 0.07, h), (-w / 2, -w / 2 + 0.07, 0, h), (w / 2 - 0.07, w / 2, 0, h)) + (((-0.05, 0.05, 0, h),) if leaves == 2 else ()):
        F.bar("Enamel", x0, x1, y0, y1, -0.13, 0.0, c, 0.45, "FLRTB")
    n = int((h - 0.14) / 0.085)
    for i in range(n):
        y = 0.07 + (h - 0.14) * i / n
        F.poly("Enamel", [(-w / 2 + 0.07, y, -0.02), (w / 2 - 0.07, y, -0.02), (w / 2 - 0.07, y + 0.07, -0.10), (-w / 2 + 0.07, y + 0.07, -0.10)], [c * 1.1, c * 1.1, c * 0.5, c * 0.5], 0.45, want=(0, 0.4, 1))


def tile_slope(p0, p1, r1, r0, colour=(196, 108, 62)):
    """A slope of barrel tiles from the eave p0-p1 (left to right, seen from outside) up to the ridge r0-r1, with real rolls."""
    p0, p1, r0, r1 = (np.array(q, float) for q in (p0, p1, r0, r1))
    along = (p1 - p0) / np.linalg.norm(p1 - p0)
    W_ = np.linalg.norm(p1 - p0)
    up = r0 - p0
    up = up - along * (up @ along)
    S = np.linalg.norm(up)
    up /= S
    n = np.cross(along, up)
    a0, a1 = (r0 - p0) @ along, W_ - (r1 - p0) @ along
    pitch, row = 0.30, 0.42
    m = int(W_ / pitch)
    pitch = W_ / m
    rows = int(S / row)
    row = S / rows
    c = L(colour)
    G.poly("Stucco", [p0, p1, r1, r0], c * 0.45, 0.5, want=n)
    for j in range(rows):
        s0, s1 = row * j, row * (j + 1)
        lo, hi = a0 * (s0 + row / 2) / S, W_ - a1 * (s0 + row / 2) / S
        for i in range(m):
            u = pitch * (i + 0.5)
            if not lo - 0.05 < u < hi + 0.05:
                continue
            cc = c * RNG.uniform(0.74, 1.14) * np.array([1, RNG.uniform(0.92, 1.05), RNG.uniform(0.85, 1.05)])
            cc = dirty(cc, 0.28 * RNG.random() ** 2, (70, 62, 54))
            r0_, r1_ = 0.095, 0.078
            ang = (0, PI / 3, 2 * PI / 3, PI)
            for q0, q1 in zip(ang[:-1], ang[1:]):
                P, N_ = [], []
                for t, s, r in ((q0, s0 - 0.03, r0_), (q1, s0 - 0.03, r0_), (q1, s1, r1_), (q0, s1, r1_)):
                    P.append(p0 + along * (u + r * math.cos(t)) + up * s + n * (r * math.sin(t) + (0.03 if s < s1 else 0.0)))
                    N_.append(along * math.cos(t) + n * math.sin(t))
                G.poly("Stucco", P, cc, 0.5, normals=N_, want=N_[0] + N_[1])
            f = p0 + along * u + up * (s0 - 0.03) + n * 0.03
            G.poly("Stucco", [f + along * r0_, f + along * r0_ / 2 + n * r0_ * 0.87, f - along * r0_ / 2 + n * r0_ * 0.87, f - along * r0_], cc * 0.35, 0.6, want=-up)


def ridge(a, b, colour=(188, 104, 62)):
    a, b = np.array(a, float), np.array(b, float)
    n = max(1, int(np.linalg.norm(b - a) / 0.42))
    for i in range(n):
        p, q = a + (b - a) * i / n, a + (b - a) * (i + 1.06) / n
        tube("Stucco", [p, q], [0.145, 0.12], L(colour) * RNG.uniform(0.8, 1.1), 0.5, 8)


def wing():
    c = FT.PLAIN
    Y0 = FT.RETURN
    top_s, top_n = 16.0, 17.7
    # the south side, in three planes
    tall = part(steel, 2.14, 4.25, 2, 4, 6, 3.10)
    pair = part(steel, 1.12, 1.9, 1, 3, 4, None)
    big = part(steel, 2.75, 4.1, 2, 4, 6, None)
    trip = part(steel, 0.87, 1.8, 1, 3, 4, None)
    y = Y0
    for n, (X, y1) in enumerate(FT.SOUTH):
        F = Face((X, 0, 0), (0, -1), 500.0 + 70 * n)
        holes, put_ = [], []
        if n == 0:
            for v in (13.85, 18.05, 22.5, 27.0):
                holes.append((-v - 1.07, -v + 1.07, 4.3, 8.55))
                put_.append((tall, -v, 4.3))
                for s in (-0.74, 0.74):
                    holes.append((-v + s - 0.56, -v + s + 0.56, 10.8, 12.7))
                    put_.append((pair, -v + s, 10.8))
                holes.append((-v - 1.1, -v + 1.1, 1.45, 2.55))
                put_.append((LOUV_A, -v, 1.45))
        elif n == 1:
            for v in (33.4, 38.6):
                holes.append((-v - 1.375, -v + 1.375, 4.4, 8.5))
                put_.append((big, -v, 4.4))
                for s in (-1.4, 0, 1.4):
                    holes.append((-v + s - 0.435, -v + s + 0.435, 10.5, 12.3))
                    put_.append((trip, -v + s, 10.5))
            holes.append((-34.55, -31.75, 1.3, 2.45))
            put_.append((LOUV_B, -33.15, 1.3))
            holes.append((-39.0, -36.9, 0.0, 2.35))
            put_.append((LOUV_D, -37.95, 0.0))
            for z in (3.4, 6.9, 10.4):
                holes.append((-42.75, -42.05, z, z + 1.3))
                put_.append((SLIT, -42.4, z))
        else:
            for v in (46.5, 50.5):
                holes.append((-v - 1.375, -v + 1.375, 4.4, 8.5))
                put_.append((big, -v, 4.4))
        t = top_s if n < 2 else 14.6
        sheet(F, -y1, -y, 0.0, t, holes, c, tops=((t, 2.4), (10.5, 0.9), (4.3, 0.9)), foot=0.0, much=0.34, deep=0.26, cell=0.75)
        for w_, u, z in put_:
            put(w_, F, u, z, -0.20)
        for q in holes:
            if q[2] > 4:
                mould(F, q[0] - 0.07, q[1] + 0.07, [(0.0, q[2] - 0.13), (0.06, q[2] - 0.11), (0.07, q[2] - 0.03), (0.03, q[2]), (-0.05, q[2] + 0.02)], c, wear=0.6, kind="Stucco", alpha=0.3)
        plinth = [(0.05, 0.0), (0.05, 1.28), (0.0, 1.33)]
        for a, b in runs(-y1, -y, [(-39.05, -36.85)] if n == 1 else []):
            mould(F, a, b, plinth, L(c) * 0.93, ends=(False, False), wear=0.3, base=0.10, kind="Stucco", alpha=0.35)
        mould(F, -y1, -y, [(0.0, t - 0.22), (0.04, t - 0.20), (0.05, t - 0.02), (0.02, t), (-0.35, t + 0.02)], c, ends=(False, False), wear=0.6, kind="Stucco", alpha=0.35)
        nxt = FT.SOUTH[n + 1][0] if n < 2 else None
        if nxt is not None:                                                  # the jog
            a, b = sorted((X, nxt))
            J = Face((a, y1, 0), (1, 0), 611.0) if nxt < X else Face((b, y1, 0), (-1, 0), 612.0)
            sheet(J, 0, b - a, 0, top_s, (), c, tops=((top_s, 2.4),), foot=0.0, cell=0.9)
        y = y1
    J = Face((-FT.C, Y0, 0), (-1, 0))                                       # the ornate block stands 0.25 m proud of it
    sheet(Face((-FT.SOUTH[0][0] * -1, Y0, 0), (-1, 0), 9.0), 0, 0.27, 0, 16.0, (), FT.STONE, "Stone")
    # its pipes, box and signs
    F = Face((FT.SOUTH[0][0], 0, 0), (0, -1), 500)
    F.tube("Enamel", [(-29.3, 0.1, 0.09), (-29.3, 15.6, 0.09)], 0.055, L(c) * 0.95, 0.5, 8)
    for z in (2, 5, 8, 11, 14):
        F.bar("Enamel", -29.38, -29.22, z, z + 0.05, 0, 0.15, L(c) * 0.8, 0.5, "FLRTB")
    F.bar("Enamel", -25.15, -23.95, 0.35, 1.95, 0.03, 0.42, (150, 154, 152), 0.5, "FLRTB")
    F.bar("Enamel", -24.56, -24.54, 0.38, 1.92, 0.42, 0.43, (90, 94, 92), 0.5, "FLR")
    for u in (-24.7, -24.35):
        F.tube("Enamel", [(u, 1.95, 0.16), (u, 4.3, 0.16)], 0.035, (206, 194, 170), 0.5, 6)
    red = (176, 34, 34)
    F.bar("Enamel", -26.5, -26.0, 2.1, 2.42, 0, 0.012, red, 0.4, "FLRTB")
    for i, s in enumerate(("FIRE PUMP", "TEST HEADER")):
        letters(F, s, -26.25, 2.29 - 0.12 * i, 0.062, 0.016, (240, 240, 236), "Enamel", 0.4, "Arial Bold.ttf")
    F.bar("Enamel", -16.0, -15.6, 2.0, 2.3, 0, 0.012, red, 0.4, "FLRTB")
    letters(F, "FDC", -15.8, 2.09, 0.13, 0.016, (240, 240, 236), "Enamel", 0.4, "Arial Bold.ttf")
    for u in (-26.2, -15.8):
        F.tube("Enamel", [(u, 1.05, 0.0), (u, 1.05, 0.22)], 0.07, (150, 120, 74), 0.35, 10)
        for s in (-1, 1):
            F.tube("Enamel", [(u, 1.05, 0.2), (u + 0.13 * s, 1.05, 0.34)], [0.055, 0.06], (164, 40, 36), 0.4, 8)
    put(LAMP, Face((FT.SOUTH[1][0], 0, 0), (0, -1)), -40.2, 2.7, 0.02, 1.3)
    # the north side
    N_ = Face((FT.NORTH, 0, 0), (0, 1), 700.0)
    sq = part(steel, 0.98, 1.3, 1, 3, 4, None)
    holes, put_ = [], []
    for i in range(9):
        v = 13.4 + 1.42 * (i % 2) + 9.3 * (i // 2)
        if v > 52:
            continue
        for z, h, w_ in ((11.45, 1.3, sq), (16.0, 0.9, LOWP)):
            holes.append((v - 0.49, v + 0.49, z, z + h))
            put_.append((w_, v, z))
    for v in (17.5, 22.2, 27.0, 31.8, 36.6, 41.4, 46.2, 50.8):
        holes.append((v - 1.07, v + 1.07, 4.3, 8.55))
        put_.append((tall, v, 4.3))
    sheet(N_, Y0, FT.BACK, 0.0, top_n, holes, c, tops=((top_n, 2.2), (11.4, 0.9)), foot=0.0, deep=0.26, cell=0.8, much=0.34)
    for w_, u, z in put_:
        put(w_, N_, u, z, -0.2)
    mould(N_, Y0, FT.BACK, [(0.0, top_n - 0.22), (0.04, top_n - 0.20), (0.05, top_n - 0.02), (0.02, top_n), (-0.35, top_n + 0.02)], c, ends=(False, False), wear=0.6, kind="Stucco", alpha=0.35)
    J = Face((FT.C, Y0, 0), (-1, 0), 31.0)
    sheet(J, 0, FT.C - FT.NORTH, 0, FT.PARAPET, (), FT.STONE, "Stone")
    # the north part stands higher than the south: the wall between, and its front over the ornate block
    sheet(Face((FT.NORTH, Y0 + 0.1, 0), (1, 0), 41.0), -10.3, 0, 15.8, top_n, (), c, cell=1.0)
    M = Face((6.5, 0, 0), (0, -1), 77.0)
    sheet(M, -FT.BACK, -30.6, 15.9, top_n, (), c, cell=1.0)
    # the back
    B = Face((0, FT.BACK, 0), (-1, 0), 800.0)
    holes = [(u - 1.375, u + 1.375, 4.4, 8.5) for u in (-12.5, -6.5, 0, 6.5, 12.5)] + [(u - 0.98, u + 0.98, 10.5, 12.4) for u in (-12.5, -6.5, 0, 6.5, 12.5)] + [(-9.9, -8.8, 0.0, 2.3)]
    sheet(B, -FT.NORTH, -FT.SOUTH[2][0], 0, 14.6, holes, c, tops=((14.6, 2.2),), foot=0.0, deep=0.26, cell=0.9)
    pb = part(steel, 1.96, 1.9, 2, 3, 4, None)
    for u in (-12.5, -6.5, 0, 6.5, 12.5):
        put(big, B, u, 4.4, -0.2)
        put(pb, B, u, 10.5, -0.2)
    put(part(louvres, 1.1, 2.3), B, -9.35, 0, -0.1)
    sheet(B, -FT.NORTH, 6.5, 14.6, top_n, (), c, cell=1.0)
    sheet(B, 6.5, -FT.SOUTH[2][0], 14.5, top_s, (), c, cell=1.0)
    X = [q[0] for q in FT.SOUTH]
    deck([(-17.75, Y0), (6.5, Y0), (6.5, FT.BACK), (X[2], FT.BACK), (X[2], 43.8), (X[1], 43.8), (X[1], 29.5), (X[0], 29.5)], top_s - 0.04, (158, 154, 146))
    deck([(6.5, Y0), (FT.NORTH, Y0), (FT.NORTH, FT.BACK), (6.5, FT.BACK)], top_n - 0.04, (158, 154, 146))
    # the block behind the shaft, four storeys, under barrel tiles
    x0, x1, y0, y1, ze, zr = -10.9, 10.6, 11.9, 30.7, 20.9, 24.6
    lines = ((Face((0, y0, 0), (1, 0), 900.0), x0, x1, ((-9.0, -7.6), (7.6, 9.0))), (Face((x1, 0, 0), (0, 1), 930.0), y0, y1, None), (Face((0, y1, 0), (-1, 0), 960.0), -x1, -x0, None), (Face((x0, 0, 0), (0, -1), 990.0), -y1, -y0, None))
    wn = part(steel, 1.2, 1.9, 2, 2, 4, None)
    for F, a, b, only in lines:
        if only:
            us = [(p + q) / 2 for p, q in only]
        else:
            n = int((b - a) / 3.0)
            us = [a + (b - a) * (i + 0.5) / n for i in range(n)]
        holes = [(u - 0.6, u + 0.6, 17.95, 19.85) for u in us]
        sheet(F, a, b, 15.8, ze, holes, FT.STUCCO, tops=((ze, 1.4), (17.9, 0.8)), deep=0.24, cell=0.9)
        for u in us:
            put(wn, F, u, 17.95, -0.18)
            mould(F, u - 0.7, u + 0.7, [(0.0, 17.80), (0.07, 17.83), (0.08, 17.92), (0.0, 17.96)], FT.TRIM, wear=0.5)
        mould(F, a, b, [(0.0, ze - 0.45), (0.05, ze - 0.42), (0.10, ze - 0.30), (0.22, ze - 0.16), (0.34, ze - 0.08), (0.34, ze + 0.0)], FT.TRIM, ends=(False, False), wear=0.4)
    e = 0.45
    q = [(x0 - e, y0 - e, ze), (x1 + e, y0 - e, ze), (x1 + e, y1 + e, ze), (x0 - e, y1 + e, ze)]
    d = (y1 - y0) / 2 * 0.86
    ym = (y0 + y1) / 2
    ra, rb = (x0 + d, ym, zr), (x1 - d, ym, zr)
    tile_slope(q[0], q[1], rb, ra)
    tile_slope(q[1], q[2], rb, rb)
    tile_slope(q[2], q[3], ra, rb)
    tile_slope(q[3], q[0], ra, ra)
    for a, b in ((ra, rb), (q[0], ra), (q[3], ra), (q[1], rb), (q[2], rb)):
        ridge(a, b)
    G.poly("Stucco", [q[3], q[2], q[1], q[0]], FT.PLAIN, 0.4, want=(0, 0, -1))
    a0, a1, b0, b1 = -7.1, 5.2, 30.7, 52.8                                   # and its lower tail
    z2, z3 = 18.6, 20.7
    for F, a, b in ((Face((a1, 0, 0), (0, 1), 71.0), b0, b1), (Face((a0, 0, 0), (0, -1), 72.0), -b1, -b0), (Face((0, b1, 0), (-1, 0), 73.0), -a1, -a0)):
        sheet(F, a, b, 15.8, z2, (), FT.PLAIN, cell=1.0, tops=((z2, 1.0),))
    m = (a0 + a1) / 2
    e = 0.35
    tile_slope((a1 + e, b0, z2), (a1 + e, b1 + e, z2), (m, b1 - 5.2, z3), (m, b0, z3))
    tile_slope((a0 - e, b1 + e, z2), (a0 - e, b0, z2), (m, b0, z3), (m, b1 - 5.2, z3))
    tile_slope((a1 + e, b1 + e, z2), (a0 - e, b1 + e, z2), (m, b1 - 5.2, z3), (m, b1 - 5.2, z3))
    ridge((m, b0, z3), (m, b1 - 5.2, z3))
    for x in (a0 - e, a1 + e):
        ridge((x, b1 + e, z2), (m, b1 - 5.2, z3))
    # plant on the roof: a duct with a hood, and boxes
    lathe("Enamel", (11.6, 14.8), [(0.42, 17.6), (0.42, 18.6), (0.50, 18.62), (0.50, 19.0), (0.0, 19.15)], (176, 180, 180), 0.35, 16)
    for x, y_, w_, d_, h in ((12.6, 24.0, 2.2, 3.0, 1.6), (12.4, 31.0, 2.0, 2.2, 1.3), (-13.6, 34.0, 2.6, 3.2, 1.7), (-13.4, 20.0, 1.8, 2.4, 1.2)):
        z = (top_n if x > 6.5 else top_s) + 0.15
        block_(x - w_ / 2, x + w_ / 2, y_ - d_ / 2, y_ + d_ / 2, z, z + h, L((168, 170, 168)), 0.5, "Enamel")


# --- The street in front -------------------------------------------------------------------------------------------------------------------------
def planter_wall(pts, seed):
    """The terrace's low wall of the same stone: a sloped plinth, big blocks, a moulded coping."""
    c = FT.STONE
    for i in range(len(pts) - 1):
        F, ln = between(pts[i], pts[i + 1], seed + i)
        courses(F, 0, ln, [0.62, 1.02, 1.42], [], [], 1.6, SCORED, c, weather(F, ((1.42, 0.6),), 0.0, 0.5), ("c", "c"))
    ring(pts, [(0.13, -0.05), (0.13, 0.42), (0.10, 0.47)] + [(0.10 - x, 0.47 + y) for x, y in curve((0, 0), (0.10, 0.12), 0.25, 4)] + [(0.0, 0.63)], c, False, 0.45, 0.45, base=0.14, caps=False, seed=seed)
    ring(pts, [(0.0, 1.41), (0.06, 1.43), (0.09, 1.49), (0.09, 1.60), (0.05, 1.65), (-0.38, 1.66), (-0.40, 1.45)], c, False, 0.45, 0.6, base=0.12, caps=False, seed=seed + 3)


def leaves(x0, x1, y0, y1, z, dens, size, seed, colours, high=0.30):
    """Ground cover: small leaves by the thousand over dark earth."""
    r = np.random.RandomState(seed)
    n = int((x1 - x0) * (y1 - y0) * dens)
    P = np.stack([r.uniform(x0, x1, n), r.uniform(y0, y1, n), z + high * r.uniform(0.15, 1, n) ** 0.7], 1)
    P[:, 2] += 0.09 * (np.array([vn(q[0] * 1.7 + q[1] * 2.3 + seed) for q in P]) - 0.5)
    out = r.normal(0, 0.6, (n, 3)) + [0, 0, 1.0]
    out /= np.linalg.norm(out, axis=1, keepdims=True)
    ax = np.cross(out, r.normal(0, 1, (n, 3)))
    ax /= np.linalg.norm(ax, axis=1, keepdims=True)
    bx = np.cross(out, ax)
    s = r.uniform(0.7, 1.3, n)[:, None] * size
    tip, foot, a, b = P + ax * s, P - ax * s, P + bx * s * 0.45, P - bx * s * 0.45
    tri = np.stack([foot, b, tip, foot, tip, a], 1).reshape(-1, 3)
    pick = np.array([L(q) for q in colours])[r.randint(0, len(colours), n)] * (r.uniform(0.6, 1.2, n) * (0.45 + 0.55 * np.clip((P[:, 2] - z) / high, 0, 1)))[:, None]
    C = np.concatenate([np.repeat(pick, 6, 0), np.full((6 * n, 1), 0.5)], 1)
    BULK.setdefault("Leaf", []).append((tri, np.repeat(out, 6, 0), C, np.zeros((6 * n, 2))))


def palm(x, y, z, h, seed, n=11, spread=1.75, crown=0.85, thick=0.085, trunk=(168, 160, 146)):
    """A feather palm: a ringed trunk, a green crownshaft, arching fronds of drooping leaflets."""
    r = random.Random(seed)
    lean = (r.uniform(-0.05, 0.05), r.uniform(-0.05, 0.05))
    m = 16
    path = [(x + lean[0] * h * (i / m) ** 2, y + lean[1] * h * (i / m) ** 2, z + h * i / m) for i in range(m + 1)]
    rad = [thick * (1.55 - 0.55 * min(1, i / m * 5) - 0.12 * i / m) * (1.0 + (0.05 if i % 2 else -0.02)) for i in range(m + 1)]
    tube("Stucco", path, rad, L(trunk), 0.6, 12)
    top = np.array(path[-1])
    tube("Enamel", [top - [0, 0, 0.02], top + [0, 0, crown * 0.5], top + [0, 0, crown]], [thick * 1.05, thick * 0.95, thick * 0.45], (120, 146, 72), 0.4, 10)
    c0 = top + np.array([0, 0, crown * 0.92])
    T, N_, C = [], [], []
    for i in range(n):
        a = 2 * PI * i / n * 2.0 * (1 + 0.0) + r.uniform(-0.2, 0.2) + (i // 2) * 0.4
        up = r.uniform(0.35, 1.15) if i > 1 else 1.4
        ln = spread * r.uniform(0.88, 1.08)
        d, side_ = np.array([math.cos(a), math.sin(a), 0]), np.array([-math.sin(a), math.cos(a), 0])
        P = []
        for j in range(13):
            t = j / 12
            P.append(c0 + d * ln * (t * math.cos(up * 0.55) + 0.05) + np.array([0, 0, ln * (t * math.sin(up) * 0.95 - (0.72 + 0.25 * up) * t ** 2.3)]))
        tube("Leaf", P, [0.020 * (1 - 0.8 * j / 12) * spread / 1.75 for j in range(13)], (122, 142, 66), 0.5, 5)
        tone_ = r.uniform(0.8, 1.15)
        for j in range(46):
            t = 0.10 + 0.90 * j / 45
            k = min(11, int(t * 12))
            f = t * 12 - k
            p = P[k] * (1 - f) + P[k + 1] * f
            ax = P[k + 1] - P[k]
            ax /= np.linalg.norm(ax)
            l_ = 0.40 * spread / 1.75 * math.sin(PI * min(1, 0.16 + 0.80 * t)) ** 0.8 * r.uniform(0.9, 1.1)
            for s in (-1, 1):
                v = side_ * s * 0.80 + ax * 0.55 + np.array([0, 0, 0.22])
                v /= np.linalg.norm(v)
                mid, tip = p + v * l_ * 0.55, p + v * l_ * 0.92 + np.array([0, 0, -0.30 * l_])
                w = ax * 0.020 * spread / 1.75
                nn = np.cross(ax, v) * s
                nn = nn if nn[2] > 0 else -nn
                g = L((96, 128, 44)) * tone_ * r.uniform(0.8, 1.2)
                for q in ((p - w * 0.5, mid - w, mid + w), (p - w * 0.5, mid + w, p + w * 0.5), (mid - w, tip, mid + w)):
                    T += list(q)
                    N_ += [nn] * 3
                    C += [np.append(g, 0.5)] * 3
    BULK.setdefault("Leaf", []).append((np.array(T), np.array(N_), np.array(C), np.zeros((len(T), 2))))


def street():
    c = FT.STONE
    X, T, S = FT.C, -FT.TERR, FT.STAIR
    # the planters, either side of the steps, round the south-east corner
    for s in (-1, 1):
        if s > 0:
            pts = [(S, 0.3), (S, T), (X + 1.0, T), (X + 1.0, 0.0)]
        else:
            pts = [(-X - 1.0, 0.0), (-X - 1.0, T), (-S, T), (-S, 0.3)]
        planter_wall(pts, 50.0 * s + 60)
        a, b = sorted((s * S, s * (X + 1.0)))
        G.poly("Ground", [(a, T, 1.36), (b, T, 1.36), (b, 0, 1.36), (a, 0, 1.36)], (62, 46, 34), 0.9, want=(0, 0, 1))
        leaves(a + 0.45, b - 0.45, T + 0.45, -0.32, 1.36, 560, 0.075, 5 + s, ((96, 122, 50), (120, 140, 62), (78, 104, 44), (150, 152, 78)), 0.34)
        for i, u in enumerate((6.55, 9.75, 12.9)):
            palm(s * u, -2.1, 1.36, 4.1 + 0.3 * ((i * 7 + s) % 3), 20 + 5 * i + s)
    # the steps up to the door
    n = 6
    d0 = 1.75
    tread = 0.31
    for i in range(n):
        z1 = FT.FLOOR * (n - i) / n
        z0 = FT.FLOOR * (n - i - 1) / n
        d = d0 + tread * i
        us = [-S] + sorted(RNG.uniform(-0.15, 0.15) + (k + 0.5 * (i % 2)) * 1.6 for k in range(-2, 3) if abs((k + 0.5 * (i % 2)) * 1.6) < S - 0.4) + [S]
        for a, b in zip(us[:-1], us[1:]):
            cc = dirty(tone(FT.STEP, 0.06), 0.06 + 0.2 * vn(a * 1.3 + i))
            g = 0.004
            FRONT.poly("Stone", [(a + g, z0, d), (b - g, z0, d), (b - g, z1 - 0.02, d), (a + g, z1 - 0.02, d)], [cc * 0.62, cc * 0.62, cc * 0.88, cc * 0.88], 0.3)
            FRONT.poly("Stone", [(a + g, z1 - 0.02, d), (b - g, z1 - 0.02, d), (b - g, z1, d - 0.02), (a + g, z1, d - 0.02)], cc * 1.05, 0.3, want=(0, 1, 1))
            back = -0.0 if i == 0 else d - tread - 0.03
            FRONT.poly("Stone", [(a + g, z1, d - 0.02), (b - g, z1, d - 0.02), (b - g, z1, back), (a + g, z1, back)], [cc, cc, cc * 0.84, cc * 0.84], 0.3, want=(0, 1, 0))
        FRONT.poly("Stone", [(-S, z1 - 0.013, d - 0.02), (S, z1 - 0.013, d - 0.02), (S, z1 - 0.013, -0.02), (-S, z1 - 0.013, -0.02)], L((90, 78, 68)), 0.3, want=(0, 1, 0))
        FRONT.poly("Stone", [(-S, z0, d - 0.012), (S, z0, d - 0.012), (S, z1 - 0.013, d - 0.012), (-S, z1 - 0.013, d - 0.012)], L((90, 78, 68)), 0.3)
    for s in (-1, 1):                                                         # bronze handrails
        for u in (1.45,):
            q = [(s * u, 1.90, 0.9), (s * u, 1.90, 1.5), (s * u, 1.90, d0 - 0.05), (s * u, 0.93, d0 + tread * (n - 1) + 0.1), (s * u, 0.90, d0 + tread * n + 0.25)]
            FRONT.tube("Enamel", q, 0.022, (92, 78, 58), 0.35, 8)
            for v, z, d in ((1.90, 1.0, 0.95), (1.88, 1.0, d0 - 0.1), (0.95, 0.0, d0 + tread * n + 0.05)):
                FRONT.tube("Enamel", [(s * u, z, d), (s * u, v, d)], 0.018, (92, 78, 58), 0.35, 6)
    # paving: big pale squares of concrete, a kerb, a strip of trees
    walk_ = [(202, 196, 184), (194, 188, 176), (208, 202, 190), (188, 182, 172)]
    ke, ks = FT.KERB_E, FT.KERB_S
    cuts = sorted(set([ks, -20.4, 24.0] + list(FT.KERB_X) + [round(float(q), 3) for q in np.arange(-20.4, 24.0, 1.5)]))
    for a, c in zip(cuts[:-1], cuts[1:]):
        if c - a < 0.02:
            continue
        z = FT.WALK_UP if a >= -20.4 else 0.0                                    # (west of that is NE 6th Street's road)
        ya, yc = FT.kerb(a), FT.kerb(c)
        rows = max(1, int(round((T - (ya + yc) / 2) / 1.52)))
        for i in range(rows):
            t0, t1 = i / rows, (i + 1) / rows
            q = [(a + 0.004, ya + 0.16 + (T - ya - 0.16) * t0), (c - 0.004, yc + 0.16 + (T - yc - 0.16) * t0),
                 (c - 0.004, yc + 0.16 + (T - yc - 0.16) * t1 - 0.007), (a + 0.004, ya + 0.16 + (T - ya - 0.16) * t1 - 0.007)]
            G.poly("Stucco", [(x, y, z) for x, y in q], tone(walk_[RNG.randrange(len(walk_))], 0.05), 0.45, want=(0, 0, 1))
        k = L((186, 180, 168))
        G.poly("Stucco", [(a, ya, z + 0.012), (c, yc, z + 0.012), (c, yc + 0.16, z + 0.012), (a, ya + 0.16, z + 0.012)], k, 0.45, want=(0, 0, 1))
        G.poly("Stucco", [(a, ya, -0.15), (c, yc, -0.15), (c, yc, z + 0.012), (a, ya, z + 0.012)], k * 0.8, 0.45, want=(0, -1, 0))
    slabs(-S, S, T, -0.1, 0.0, 1.45, walk_, 0.05, "Stucco", 0.45, None, 0.007)
    slabs(ks + 0.16, -X - 1.0, T, 0.0, 0.0, 1.5, walk_, 0.05, "Stucco", 0.45, None, 0.007)
    slabs(ks + 0.16, -17.5, 0.0, 56.0, 0.0, 1.52, walk_, 0.05, "Stucco", 0.45, None, 0.007)
    for a, b, y0, y1 in ((ks, ks + 0.16, FT.kerb(ks), 56.0),):
        block_(a, b, y0, y1, -0.15, 0.012, L((186, 180, 168)), 0.45)
    # the north garden: earth and ground cover under the trees, to the railway's fence
    G.poly("Ground", [(X, 0.0, 0.01), (24.0, 0.0, 0.01), (24.0, 56.0, 0.01), (FT.NORTH, 56.0, 0.01), (FT.NORTH, 0.0, 0.01)], (92, 78, 58), 0.9, want=(0, 0, 1))
    G.poly("Ground", [(X + 1.0, T, 0.01), (24.0, T, 0.01), (24.0, 0.0, 0.01), (X, 0.0, 0.01)], (92, 78, 58), 0.9, want=(0, 0, 1))
    leaves(18.9, 23.6, 0.6, 54.0, 0.02, 240, 0.075, 77, ((88, 116, 48), (110, 134, 58), (72, 96, 42)), 0.38)
    # squares of earth round the street's trees
    for x, y in ((q[0], q[1]) for q in FT.TREES[:3]):
        block_(x - 0.8, x + 0.8, y - 0.8, y + 0.8, 0.0, FT.WALK_UP + 0.02, L((70, 54, 40)), 0.9, "Ground")
    for i, v in enumerate((16.0, 25.0, 34.5, 44.0)):                         # royal palms along NE 6th Street
        palm(ks + 1.5, v, 0.0, 7.4 + 0.5 * (i % 3), 60 + i, 13, 3.1, 1.6, 0.20)
        block_(ks + 0.7, ks + 2.3, v - 0.8, v + 0.8, 0.0, 0.03, L((70, 54, 40)), 0.9, "Ground")
    for x, y in FT.STREET_LAMPS:                                              # tall aluminium masts, a drum lamp on an arm toward the road
        lathe("Enamel", (x, y), [(0.20, 0.0), (0.20, 0.35), (0.13, 0.42), (0.11, 1.0), (0.065, 9.0), (0.0, 9.02)], (172, 172, 166), 0.45, 12)
        tube("Enamel", [(x, y, 8.7), (x, y - 0.5, 8.98), (x, y - 1.5, 9.02)], [0.04, 0.035, 0.03], (172, 172, 166), 0.45, 8)
        lathe("Enamel", (x, y - 1.75), [(0.0, 9.16), (0.24, 9.14), (0.27, 9.10), (0.27, 8.84), (0.25, 8.82)][::-1], (190, 190, 184), 0.4, 16)
        lathe("Glass", (x, y - 1.75), [(0.0, 8.83), (0.25, 8.83)], (240, 236, 220), 0.6, 16)
    # the wooden mast with a gilt ball at the corner planter
    lathe("Enamel", (-X + 0.4, T + 1.0), [(0.13, 1.3), (0.12, 5.0), (0.075, 12.6), (0.10, 12.65), (0.10, 12.72), (0.05, 12.76)], (112, 76, 48), 0.5, 12)
    lathe("Enamel", (-X + 0.4, T + 1.0), [(0.15 * math.sin(t), 12.90 - 0.15 * math.cos(t)) for t in np.linspace(0, PI, 9)], (206, 164, 70), 0.25, 12)


def flags():
    """On the base's roof: the Stars and Stripes to the south, Cuba's flag to the north."""
    for n, x in enumerate((-15.4, 15.4)):
        y, z, top = 3.6, FT.PARAPET, 26.2
        lathe("Enamel", (x, y), [(0.16, z), (0.16, z + 0.3), (0.075, z + 0.4), (0.07, z + 3), (0.04, top)], (226, 226, 222), 0.35, 12)
        lathe("Enamel", (x, y), [(0.10 * math.sin(t), top + 0.09 - 0.10 * math.cos(t)) for t in np.linspace(0.2, PI, 7)], (206, 164, 70), 0.25, 10)
        w, h = 2.9, 1.75
        nu, nv = 38, 26
        a = math.radians(-64 + 6 * n)                                         # the sea breeze, from the south-east

        def at(u, v):
            q = u / w
            d = 0.17 * math.sin(q * 7.4 + v * 0.9 + n) * q ** 0.7 + 0.05 * math.sin(q * 15 + v * 2)
            r = u * 0.90
            b = math.radians(58)
            return np.array([x + 0.06 + r * math.cos(b) - d * math.sin(b), y + r * math.sin(b) + d * math.cos(b), top - 0.2 - h + v - 0.36 * q ** 1.5 - 0.10 * math.sin(q * 5)])
        for i in range(nu):
            for j in range(nv):
                u0, u1, v0, v1 = w * i / nu, w * (i + 1) / nu, h * j / nv, h * (j + 1) / nv
                um, vm = (i + 0.5) / nu, (j + 0.5) / nv
                if n == 0:
                    c = (176, 30, 44) if (j // 2) % 2 == 0 else (240, 238, 232)
                    if um < 0.4 and j >= 12:
                        c = (40, 44, 92)
                        if (i % 3 == 1) and (j % 3 == 1):
                            c = (225, 225, 232)
                else:
                    c = (0, 42, 143) if int(vm * 5) % 2 == 0 else (240, 238, 232)
                    k = 0.48 * (1 - abs(vm - 0.5) * 2)
                    if um < k:
                        c = (203, 21, 21)
                        s, t = (um - 0.155) * w, (vm - 0.5) * h
                        rr, aa = math.hypot(s, t), math.atan2(s, t) % (2 * PI / 5)
                        if rr < 0.115 / max(0.42, math.cos(aa - PI / 5) if False else 0.45 + 0.55 * abs(aa - PI / 5) / (PI / 5) * -1 + 0.55):
                            c = (244, 244, 240)
                q = [at(u0, v0), at(u1, v0), at(u1, v1), at(u0, v1)]
                nn = np.cross(q[1] - q[0], q[3] - q[0])
                G.poly("Fabric", q, c, 0.6, want=nn)
                back = nn / np.linalg.norm(nn) * 0.006
                G.poly("Fabric", [p - back for p in q], c, 0.6, want=-nn)


def louvre_parts():
    global LOUV_A, LOUV_B, LOUV_D, SLIT, LOWP
    LOUV_A, LOUV_B, LOUV_D = part(louvres, 2.2, 1.1), part(louvres, 2.8, 1.15), part(louvres, 2.1, 2.35, 2)
    SLIT, LOWP = part(steel, 0.7, 1.3, 1, 2, 3, None), part(steel, 0.98, 0.9, 1, 3, 2, None)


# --- All of it --------------------------------------------------------------------------------------------------------------------------------
def model(only=None):
    import time
    t = time.time()
    for f in (make_parts, louvre_parts, base, portal, niche, shaft, walk, bell, crown, wing, street, flags):
        if only and f.__name__ not in only + ["make_parts", "louvre_parts"]:
            continue
        f()
        print("%-12s %5.1f s  %8d triangles" % (f.__name__, time.time() - t, sum(G.count().values()) + sum(len(c[0]) // 3 for v in BULK.values() for c in v)), flush=True)


def everything():
    """All of it, by material, moved to freedom_tower.py's frame."""
    out = G.arrays()
    for kind, chunks in BULK.items():
        more = [np.concatenate([c[i] for c in chunks]) for i in range(4)]
        out[kind] = [np.concatenate([a, b]) for a, b in zip(out[kind], more)] if kind in out else more
    for a in out.values():
        a[0] = a[0] + [FT.C, 0, 0]
    return out


def export(data):
    os.makedirs(os.path.join(HERE, "models"), exist_ok=True)
    np.savez_compressed(FT.GEOMETRY, **{kind + s: v.astype(np.float32) for kind, arrays in data.items() for s, v in zip(("_P", "_N", "_C", "_U"), arrays)})
    print("GEOMETRY", {k: len(v[0]) // 3 for k, v in data.items()}, "total", sum(len(v[0]) // 3 for v in data.values()))


# --- Pictures of that data ---------------------------------------------------------------------------------------------------------------------
SUN = {"morning": (0.30, -0.74, 0.62), "noon": (-0.42, -0.50, 0.76)}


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
    asphalt = (0.115, 0.115, 0.115)

    def lay(name, x0, y0, z0, x1, y1, z1, col, kind=None):
        block(name, (x0 + FT.C, y0, z0), (x1 + FT.C, y1, z1), col, kind=kind)
    lay("ground", -700, -700, -0.17, 700, 700, -0.17, (0.20, 0.19, 0.17))
    lay("biscayne", -700, -52.0, -0.14, 700, FT.KERB_E, -0.14, asphalt)
    lay("ne6", FT.KERB_S - 12.5, -52, -0.135, FT.KERB_S, 700, -0.135, asphalt)
    for i in range(-24, 24):                                                    # lane lines
        for y in (-15.2, -18.8, -22.4):
            lay("line", i * 9.0, y - 0.06, -0.13, i * 9.0 + 3.0, y + 0.06, -0.13, (0.62, 0.62, 0.60))
    lay("median", 6, -31.0, -0.15, 400, -26.0, 0.0, (0.20, 0.26, 0.10))
    for name, *q, col in (("n1", 60, 30, 0, 84, 60, 120, (0.42, 0.48, 0.55)), ("n2", 95, -10, 0, 130, 20, 36, (0.62, 0.62, 0.60)), ("s1", -90, 30, 0, -62, 66, 92, (0.50, 0.52, 0.54)),
                          ("w1", -20, 120, 0, 20, 150, 110, (0.45, 0.50, 0.55)), ("s2", -150, -20, 0, -110, 40, 60, (0.55, 0.52, 0.48))):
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
        o.rotation_euler = (-Vector(SUN["noon"])).to_track_quat("-Z", "Y").to_euler()
    else:
        bg.inputs["Color"].default_value = (0.010, 0.014, 0.040, 1)
        bg.inputs["Strength"].default_value = 1.0
        for q in FT.lights():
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


# The solved Google cameras (freedom_tower.py): place, yaw and two small tilts, about the front's middle.
PANOS = {"e": (-3.735, -29.416, 2.5, -1.976, -0.003, -0.034), "ne": (55.552, -9.15, 2.448, -0.439, 0.544, -0.341), "se": (-16.431, -54.565, 1.684, -1.913, -0.076, 0.208),
         "sc": (-23.336, -5.974, 2.104, -0.427, -1.854, 0.85), "s": (-23.3, 24.9, 2.4, -1.9, 0.0, 0.0)}


def street_view(where, fov, head, tilt, size=(1323, 896)):
    x, y, z, yaw, a, b = PANOS[where]
    yaw, a, b, h, t = (math.radians(q) for q in (yaw, a, b, head, tilt - 90))
    Rz = np.array([[math.cos(yaw), -math.sin(yaw), 0], [math.sin(yaw), math.cos(yaw), 0], [0, 0, 1]])
    Rx = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    Ry = np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]])
    f = np.array([math.sin(h) * math.cos(t), math.cos(h) * math.cos(t), math.sin(t)])
    r = np.array([math.cos(h), -math.sin(h), 0])
    u = np.cross(r, f)
    M = np.stack([Rz @ Rx @ Ry @ np.array([q[1], -q[0], q[2]]) for q in (r, u, -f)], 1)
    return (x, y, z), M, fov, size


def camera(eye, at, fov, size):
    d = bpy.data.cameras.new("cam")
    d.sensor_fit = "VERTICAL"
    d.angle_y = math.radians(fov)
    d.clip_end = 5000
    o = bpy.data.objects.new("cam", d)
    scene.collection.objects.link(o)
    o.location = [eye[0] + FT.C, eye[1], eye[2]]
    if isinstance(at, np.ndarray):
        o.rotation_euler = Matrix(at.tolist()).to_euler()
    else:
        o.rotation_euler = (Vector(at) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    scene.camera = o
    scene.render.resolution_x, scene.render.resolution_y = size


VIEWS = {
    "day": ((-46.0, -92.0, 7.0), (-1.0, 6.0, 40.0), 50, (1300, 1700)),
    "front": ((0.0, -170.0, 26.0), (0.0, 0.0, 41.5), 30, (1100, 1700)),
    "street": ((13.5, -17.5, 1.7), (-3.0, 0.0, 9.0), 72, (1600, 1150)),
    "door": ((-3.2, -13.0, 1.75), (0.0, 0.0, 7.4), 60, (1300, 1500)),
    "gable": ((2.5, -26.0, 14.0), (0.0, 0.0, 14.6), 24, (1500, 1300)),
    "bay": ((14.0, -19.0, 6.0), (10.8, 0.0, 9.2), 42, (1600, 1300)),
    "crown": ((-42.0, -62.0, 52.0), (0.0, 6.0, 64.5), 32, (1300, 1600)),
    "lantern": ((-30.0, -38.0, 58.0), (0.0, 6.0, 71.0), 30, (1200, 1500)),
    "bell": ((-24.0, -34.0, 44.0), (0.0, 4.0, 53.0), 34, (1500, 1300)),
    "south": ((-30.5, 34.0, 1.8), (-15.0, 6.0, 8.5), 72, (1600, 1100)),
    "aerial": ((-74.0, -62.0, 62.0), (0.0, 16.0, 26.0), 42, (1600, 1400)),
    "back": ((-52.0, 104.0, 40.0), (0.0, 28.0, 26.0), 44, (1500, 1400)),
    "match": street_view("e", 90, 270, 110), "match_base": street_view("e", 30, 270, 100), "match_mid": street_view("e", 30, 270, 125), "match_up": street_view("e", 15, 272, 152),
    "match_se": street_view("se", 90, 285, 115), "match_se_up": street_view("se", 20, 285, 133), "match_ne": street_view("ne", 90, 200, 110), "match_ne_up": street_view("ne", 20, 195, 135),
    "match_sc": street_view("sc", 75, 330, 125), "match_door": street_view("e", 15, 272, 109), "match_s": street_view("s", 75, 45, 115),
}
AFAR = ("day", "front", "crown", "lantern", "bell", "aerial", "back", "gable", "bay")


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if "--only" in args:
        only = args.pop(args.index("--only") + 1).split(",")
    else:
        only = None
    if "--reuse" in args:                                      # pictures only, of the geometry last written
        d = np.load(FT.GEOMETRY)
        data = {k[:-2]: [d[k[:-2] + t].astype(float) for t in ("_P", "_N", "_C", "_U")] for k in d.files if k.endswith("_P")}
    else:
        model(only)
        data = everything()
        if not only:
            export(data)
    if "--render" not in args:
        return
    os.makedirs(SHOTS, exist_ok=True)
    wanted = [a for a in args if not a.startswith("--")]
    samples = 20 if "--draft" in args else 96
    scene.render.resolution_percentage = 50 if "--draft" in args else 100
    for night in (False, True):
        names = [w for w in wanted if w.startswith("night") == night]
        if not names:
            continue
        picture_scene(data, night, "--bare" not in args)
        plain = lambda n: n[6:] if n.startswith("night_") else ("day" if n == "night" else n)  # noqa: E731
        for name in sorted(names, key=lambda n: plain(n) in AFAR):
            for o in NEIGHBOURS:
                o.hide_render = plain(name) in AFAR
            camera(*VIEWS[plain(name)])
            render(name, samples)
    if "--save" in args:                                       # the scene by day, to open and look round
        if not any(not w.startswith("night") for w in wanted):
            picture_scene(data, False)
        camera(*VIEWS["day"])
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SHOTS, "freedom_tower.blend"), compress=True)


main()
