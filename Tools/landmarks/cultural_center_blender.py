"""Models the Miami-Dade Cultural Center (cultural_center.py has its dimensions and
sources) in Blender and writes what the game takes: triangles by landmark material,
with their colours, the baked soft shadow and the weathering in them.

  blender -b --factory-startup -P Tools/landmarks/cultural_center_blender.py [-- --render day night street plaza ...]
  (--reuse pictures the last model again; --quick takes fewer samples)

Writes models/cultural_center_geo.npz and, with --render, pictures of exactly that
data to Saved/Landmarks/cultural_center/ (and cultural_center.blend there).

The frame: x east along Flagler Street, y north, z up. A Wall has u along it to the
viewer's right, d in from its face, z up.
"""
import math
import os
import random
import sys
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cultural_center as T  # noqa: E402
from kit import lin  # noqa: E402

PROJECT = os.path.dirname(os.path.dirname(HERE))
sys.stdout.reconfigure(line_buffering=True)
SHOTS = os.path.join(PROJECT, "Saved", "Landmarks", "cultural_center")
GROUND_TEX = os.path.join(PROJECT, "Tools", "textures", "ground")
BASS_TEX = os.path.join(HERE, "models", "bass_tex")
DYER_TEX = os.path.join(HERE, "models", "dyer_tex")

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
RNG = random.Random(1983)
X, Y, Z = np.eye(3)
CREAM, TRIM, IRON = T.CREAM, T.TRIM, T.IRON
PI = math.pi


# --- Triangle store -------------------------------------------------------------------------
class Geo:
    """Triangles by (material, casts baked shadow): positions, normals, linear colour + alpha, uv
    (nan: worked out in bake())."""

    def __init__(self):
        self.d = {}

    def add(self, kind, P, N, colour, alpha=0.1, occ=True, uv=None):
        P, N = np.asarray(P, float).reshape(-1, 3), np.asarray(N, float).reshape(-1, 3)
        t, n = P.reshape(-1, 3, 3), N.reshape(-1, 3, 3)
        face = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        keep = np.linalg.norm(face, axis=1) > 1e-10
        t, n, face = t[keep].copy(), n[keep].copy(), face[keep]
        w = np.full((len(t), 3, 2), np.nan) if uv is None else np.asarray(uv, float).reshape(-1, 3, 2)[keep].copy()
        flip = (face * n.sum(1)).sum(1) < 0
        t[flip] = t[flip][:, [0, 2, 1]]
        n[flip] = n[flip][:, [0, 2, 1]]
        w[flip] = w[flip][:, [0, 2, 1]]
        if not len(t):
            return
        n = n.reshape(-1, 3)
        n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
        C = np.empty((len(n), 4))
        C[:, :3], C[:, 3] = lin(colour), alpha
        self.d.setdefault((kind, occ), []).append((t.reshape(-1, 3), n, C, w.reshape(-1, 2)))

    def quad(self, kind, pts, want, colour, alpha=0.1, occ=True):
        """A flat polygon (convex, 3 or more points in order) facing `want`."""
        p = np.array(pts, float)
        n = np.cross(p[1] - p[0], p[2] - p[0])
        if np.linalg.norm(n) < 1e-10 and len(p) > 3:
            n = np.cross(p[2] - p[0], p[3] - p[0])
        if np.dot(n, want) < 0:
            n = -n
        tri = np.array([p[[0, i, i + 1]] for i in range(1, len(p) - 1)])
        self.add(kind, tri, np.tile(n, (len(tri) * 3, 1)), colour, alpha, occ)

    def grid(self, kind, P, N, colour, alpha=0.1, occ=True, uv=None):
        """A sheet of quads P[i][j] with its own normals N[i][j] (smooth)."""
        P, N = np.asarray(P, float), np.asarray(N, float)

        def tris(A):
            a, b, c, d = A[:-1, :-1], A[1:, :-1], A[1:, 1:], A[:-1, 1:]
            return np.stack([a, b, c, a, c, d], 2).reshape(-1, A.shape[-1])
        self.add(kind, tris(P), tris(N), colour, alpha, occ, None if uv is None else tris(np.asarray(uv, float)))

    def sheet(self, kind, P, want, colour, alpha=0.1, occ=True, both=False):
        """As grid, its normals worked out and turned toward `want` (a direction, or one per point)."""
        P = np.asarray(P, float)
        n = np.cross(np.gradient(P, axis=0), np.gradient(P, axis=1))
        w = np.broadcast_to(np.asarray(want, float), n.shape)
        n = n * np.where((n * w).sum(-1, keepdims=True) < 0, -1, 1)
        self.grid(kind, P, n, colour, alpha, occ)
        if both:
            self.grid(kind, P - n / (np.linalg.norm(n, axis=-1, keepdims=True) + 1e-12) * 0.004, -n, colour, alpha, occ)


G = Geo()


def jitter(c, amount=0.03):
    f, g = 1.0 + RNG.uniform(-amount, amount), 1.0 + RNG.uniform(-amount / 2, amount / 2)
    return (min(255, c[0] * f), min(255, c[1] * f * g), min(255, c[2] * f * g * g))


def tone(c, f):
    return tuple(min(255, v * f) for v in c)


def lit_room(want):
    """A Glass alpha for a dark room (0.78 up) that is lit at night, or not (the material's rule)."""
    while True:
        r = RNG.uniform(0.79, 0.995)
        f = (r * 7.31 + 0.17) % 1.0                                          # clear of the threshold: the game keeps 8 bits
        if (0.50 < f < 0.96) if want else (0.04 < f < 0.40):
            return r


def box(kind, lo, hi, colour, alpha=0.12, faces="xXyYzZ", occ=True):
    lo, hi = np.array(lo, float), np.array(hi, float)
    for ch in faces:
        ax, high = "xyz".index(ch.lower()), ch.isupper()
        o = [i for i in range(3) if i != ax]
        pts = []
        for i, j in ((0, 0), (1, 0), (1, 1), (0, 1)):
            p = lo.copy()
            p[ax] = (hi if high else lo)[ax]
            p[o[0]], p[o[1]] = (hi if i else lo)[o[0]], (hi if j else lo)[o[1]]
            pts.append(p)
        G.quad(kind, pts, np.eye(3)[ax] * (1 if high else -1), colour, alpha, occ)


def solid(kind, plan, z0, z1, colour, alpha=0.12, top=True, plan1=None):
    """A prism on a plan polygon; plan1 = its outline at the top, if it tapers."""
    p0, p1 = np.array(plan, float), np.array(plan if plan1 is None else plan1, float)
    c = p0.mean(0)
    z0 = np.broadcast_to(z0, len(p0))
    z1 = np.broadcast_to(z1, len(p0))
    for i in range(len(p0)):
        j = (i + 1) % len(p0)
        m = (p0[i] + p0[j]) / 2 - c
        e = p0[j] - p0[i]
        out = np.array([e[1], -e[0]])
        out = out if out @ m > 0 else -out
        G.quad(kind, [(*p0[i], z0[i]), (*p0[j], z0[j]), (*p1[j], z1[j]), (*p1[i], z1[i])], (*out, 0), colour, alpha)
    if top:
        G.quad(kind, [(*q, z) for q, z in zip(p1, z1)], Z, colour, alpha)


def lathe(kind, at, prof, colour, alpha=0.1, n=16, a0=0.0, a1=2 * PI, occ=True):
    """A turned shape about a vertical axis: prof = [(radius, z)], going up; crisp at its corners."""
    a = np.linspace(a0, a1, n + 1)
    dirs = np.stack([np.cos(a), np.sin(a), 0 * a], 1)
    at = np.array([at[0], at[1], at[2] if len(at) > 2 else 0.0])
    pr = np.array(prof, float)
    seg = np.diff(pr, axis=0)
    nrm = np.stack([seg[:, 1], -seg[:, 0]], 1)
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-12
    for i in range(len(seg)):
        n0 = nrm[i] + (nrm[i - 1] if i and nrm[i] @ nrm[i - 1] > 0.75 else 0)
        n1 = nrm[i] + (nrm[i + 1] if i + 1 < len(seg) and nrm[i] @ nrm[i + 1] > 0.75 else 0)
        P = np.stack([at + dirs * pr[i, 0] + Z * pr[i, 1], at + dirs * pr[i + 1, 0] + Z * pr[i + 1, 1]])
        G.grid(kind, P, np.stack([dirs * n0[0] + Z * n0[1], dirs * n1[0] + Z * n1[1]]), colour, alpha, occ)


def tube(kind, path, r, colour, alpha=0.4, n=8, occ=True):
    """A round bar along a path of 3-D points; r a number or one per point."""
    p = np.array(path, float)
    r = np.broadcast_to(np.asarray(r, float), len(p))
    t = np.gradient(p, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-12
    ref = Z if abs(t[0][2]) < 0.9 else X
    P, N = [], []
    a = np.linspace(0, 2 * PI, n + 1)
    for q, d, rr in zip(p, t, r):
        s = np.cross(d, ref)
        s /= np.linalg.norm(s) + 1e-12
        b = np.cross(d, s)
        ring = np.outer(np.cos(a), s) + np.outer(np.sin(a), b)
        P.append(q + ring * rr)
        N.append(ring)
    G.grid(kind, P, N, colour, alpha, occ)


# --- Shapes in a wall's plane: loops of (u, z), all running anticlockwise --------------------------
def ccw(loop):
    q = np.array(loop, float)
    area = np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1])
    return q if area > 0 else q[::-1]


def rect(u0, u1, z0, z1):
    return np.array([(u0, z0), (u1, z0), (u1, z1), (u0, z1)], float)


def arch(uc, hw, z0, zs, n=14, rise=None):
    """A round-headed opening springing at zs (rise: its height, if not a semicircle)."""
    a = np.linspace(0, PI, n + 1)
    head = np.stack([uc + hw * np.cos(a), zs + (hw if rise is None else rise) * np.sin(a)], 1)
    return np.concatenate([[(uc - hw, z0), (uc + hw, z0)], head])


def disc(uc, zc, r, n=32):
    a = np.arange(n) * 2 * PI / n
    return np.stack([uc + r * np.cos(a), zc + r * np.sin(a)], 1)


def inside(pts, loop):
    x, y = pts[:, 0], pts[:, 1]
    a, b = loop, np.roll(loop, -1, 0)
    out = np.zeros(len(pts), bool)
    for (x0, y0), (x1, y1) in zip(a, b):
        cross = (y0 > y) != (y1 > y)
        if cross.any():
            out ^= cross & (x < (x1 - x0) * (y - y0) / ((y1 - y0) or 1e-12) + x0)
    return out


def triangulate(outer, holes=()):
    loops = [ccw(outer)] + [ccw(h) for h in holes]
    verts, edges = [], []
    for loop in loops:
        s = len(verts)
        verts += [Vector((float(a), float(b))) for a, b in loop]
        edges += [(s + i, s + (i + 1) % len(loop)) for i in range(len(loop))]
    v, _, f, *_ = delaunay_2d_cdt(verts, edges, [], 0, 1e-6)
    v = np.array([tuple(p) for p in v])
    f = np.array([t for t in f if len(t) == 3])
    mid = v[f].mean(1)
    ok = inside(mid, loops[0])
    for h in loops[1:]:
        ok &= ~inside(mid, h)
    return v[f[ok]]


# --- Walls --------------------------------------------------------------------------------------------
class Wall:
    """An upright plane: u to the viewer's right, d in from its face (negative = proud), z up."""

    def __init__(self, origin, n):
        self.o = np.array([origin[0], origin[1], 0.0])
        n = np.array([n[0], n[1], 0.0])
        self.n = n / np.linalg.norm(n)
        self.t = np.array([-self.n[1], self.n[0], 0.0])

    def p(self, u, d, z):
        return self.o + self.t * u - self.n * d + Z * z

    def at(self, uz, d):
        uz = np.asarray(uz, float)
        d = np.broadcast_to(np.asarray(d, float), uz.shape[:-1])
        return self.o + uz[..., :1] * self.t - d[..., None] * self.n + uz[..., 1:] * Z

    def moved(self, d):
        return Wall((self.o - self.n * d)[:2], self.n[:2])

    def plate(self, outer, holes=(), d=0.0, colour=CREAM, alpha=0.12, kind="Stucco", occ=True):
        t = triangulate(outer, holes)
        G.add(kind, self.at(t, d), np.tile(self.n, (t.size // 2, 1)), colour, alpha, occ)

    def rim(self, loop, d0, d1, colour=CREAM, alpha=0.12, out=False, kind="Stucco", skip_bottom=False):
        """The edge of a loop between two depths: a hole's reveal, or (out) a plate's outer edge."""
        q = ccw(loop)
        e = np.roll(q, -1, 0) - q
        m = np.stack([-e[:, 1], e[:, 0]], 1) * (-1 if out else 1)
        m /= np.linalg.norm(m, axis=1, keepdims=True) + 1e-12
        for i in range(len(q)):
            j = (i + 1) % len(q)
            if np.linalg.norm(e[i]) < 1e-9 or (skip_bottom and abs(e[i][1]) < 1e-9 and q[i][1] <= q[:, 1].min() + 1e-6):
                continue
            na = m[i] + (m[i - 1] if m[i] @ m[i - 1] > 0.8 else 0)
            nb = m[i] + (m[j] if m[i] @ m[j] > 0.8 else 0)
            P = [[self.p(*_ud(q[i], d0)), self.p(*_ud(q[i], d1))], [self.p(*_ud(q[j], d0)), self.p(*_ud(q[j], d1))]]
            na, nb = (self.t * v[0] + Z * v[1] for v in (na, nb))
            G.grid(kind, P, [[na, na], [nb, nb]], colour, alpha)

    def slab(self, outer, holes=(), d0=-0.05, d1=0.0, colour=TRIM, alpha=0.1, kind="Stucco"):
        """A raised plate with its edges and its holes' reveals."""
        self.plate(outer, holes, d0, colour, alpha, kind)
        self.rim(outer, d0, d1, colour, alpha, True, kind)
        for h in holes:
            self.rim(h, d0, d1, colour, alpha, False, kind)

    def box(self, u0, u1, d0, d1, z0, z1, colour=TRIM, alpha=0.12, kind="Stucco"):
        self.slab(rect(u0, u1, z0, z1), (), d0, d1, colour, alpha, kind)

    def bar(self, a, b, w, d0, d1, colour=TRIM, alpha=0.1, kind="Stucco"):
        a, b = np.array(a, float), np.array(b, float)
        e = (b - a) / np.linalg.norm(b - a)
        m = np.array([-e[1], e[0]]) * w / 2
        self.slab([a - m, b - m, b + m, a + m], (), d0, d1, colour, alpha, kind)

    def mould(self, path, prof, colour=TRIM, alpha=0.1, closed=False, caps=True, kind="Stucco"):
        """A moulding along a path of (u, z): prof = [(offset to the path's left, proud)], left-most last."""
        q = np.array(path, float)
        k = len(q)
        e = np.roll(q, -1, 0) - q
        e /= np.linalg.norm(e, axis=1, keepdims=True) + 1e-12
        left = np.stack([-e[:, 1], e[:, 0]], 1)
        mitre = []
        for i in range(k):
            a = left[i - 1] if (closed or i) else left[i]
            b = left[i] if (closed or i < k - 1) else left[i - 1]
            m = a + b
            mitre.append(m / max(m @ m / 2, 0.2))
        mitre = np.array(mitre)
        order = list(range(k)) + ([0] if closed else [])
        for (o0, p0), (o1, p1) in zip(prof[:-1], prof[1:]):
            s = np.array([o1 - o0, p1 - p0])
            if np.linalg.norm(s) < 1e-9:
                continue
            s = s / np.linalg.norm(s)
            for i, j in zip(order[:-1], order[1:]):
                a, b = (mitre[i], mitre[j]) if left[i] @ left[i - 1] > 0.9 or left[i] @ left[(i + 1) % k] > 0.9 else (left[i], left[i])
                n = [[-s[1] * (self.t * v[0] + Z * v[1]) + s[0] * self.n] * 2 for v in (a, b)]
                P = [[self.p(*_ud(q[c] + mitre[c] * o0, -p0)), self.p(*_ud(q[c] + mitre[c] * o1, -p1))] for c in (i, j)]
                G.grid(kind, P, n, colour, alpha)
        if caps and not closed:
            for i, sgn in ((0, -1), (k - 1, 1)):
                ee = e[min(i, k - 2)] * sgn
                pts = [self.p(*_ud(q[i] + mitre[i] * o, -p)) for o, p in prof]
                for a, b in zip(pts[1:-1], pts[2:]):
                    G.quad(kind, [pts[0], a, b], self.t * ee[0] + Z * ee[1], colour, alpha)

    def ring(self, uc, zc, prof, a0=0.0, a1=PI, n=24, colour=TRIM, alpha=0.1, kind="Stucco"):
        """A moulding round an arch or a circle: prof = [(radius, proud)], inner first."""
        full = abs(a1 - a0 - 2 * PI) < 1e-6
        a = np.linspace(a0, a1, n + 1)
        rad = np.outer(np.cos(a), self.t) + np.outer(np.sin(a), Z)
        c = self.p(uc, 0, zc)
        for (r0, p0), (r1, p1) in zip(prof[:-1], prof[1:]):
            s = np.array([r1 - r0, p1 - p0], float)
            s /= np.linalg.norm(s) + 1e-12
            N = -s[1] * rad + s[0] * self.n
            G.grid(kind, [c + rad * r0 + self.n * p0, c + rad * r1 + self.n * p1], [N, N], colour, alpha)
        return full


def _ud(q, d):
    return q[0], d, q[1]


# --- Lettering --------------------------------------------------------------------------------------
def text(W, words, uc, z, size, d, colour, kind="Enamel", alpha=0.5, align="CENTER", solid=0.0, squeeze=1.0, turn=None, bold=0.0):
    """Letters on a wall; solid = how far they stand proud; turn = (u, z) of the middle, running upward."""
    cu = bpy.data.curves.new("t", "FONT")
    cu.body, cu.size, cu.align_x, cu.resolution_u = words, size, align, 2
    if turn:
        cu.align_y = "CENTER"
    cu.extrude = solid / 2
    cu.offset = bold * size
    o = bpy.data.objects.new("t", cu)
    scene.collection.objects.link(o)
    me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    me.calc_loop_triangles()
    v = np.array([q.co[:] for q in me.vertices]).reshape(-1, 3)
    f = np.array([t.vertices[:] for t in me.loop_triangles])
    bpy.data.objects.remove(o)
    if not len(f):
        return
    v[:, 0] *= squeeze
    if turn:
        v = np.stack([-v[:, 1] + turn[0], v[:, 0] + turn[1], v[:, 2]], 1)
    else:
        v = v + np.array([uc, z, 0])
    P = W.o + v[:, :1] * W.t + v[:, 1:2] * Z + (v[:, 2:] + solid / 2 - (d if not solid else 0)) * W.n
    P = P[f]
    n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    if not solid:
        n = np.where((n @ W.n)[:, None] < 0, -n, n)
    G.add(kind, P.reshape(-1, 3), np.repeat(n, 3, 0), colour, alpha, False)


# --- Shared pieces ----------------------------------------------------------------------------------
LAWN, PAVE, PALE, CONC, FLAG, MULCH = .05, .25, .30, .45, .65, .95
LEAF = [(62, 98, 40), (78, 116, 46), (52, 84, 36), (94, 128, 52), (70, 106, 38)]
PL = T.PLAZA
DARK = (30, 28, 26)


def flat(kind, x0, x1, y0, y1, z, colour=(255, 255, 255), alpha=.5, up=1, occ=True):
    G.quad(kind, [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], Z * up, colour, alpha, occ)


def tiled(x0, x1, y0, y1, z=PL, colour=(255, 255, 255)):
    flat("Quarry", x0, x1, y0, y1, z, colour)


def ring_mould(x0, x1, y0, y1, z, prof, colour, alpha=.3, sides="snew", kind="Stucco"):
    """A cornice round a rectangle, mitred: prof = [(proud, height)] going up."""
    for (p0, h0), (p1, h1) in zip(prof[:-1], prof[1:]):
        a = [(x0 - p0, y0 - p0), (x1 + p0, y0 - p0), (x1 + p0, y1 + p0), (x0 - p0, y1 + p0)]
        b = [(x0 - p1, y0 - p1), (x1 + p1, y0 - p1), (x1 + p1, y1 + p1), (x0 - p1, y1 + p1)]
        for s, (i, j, o) in {"s": (0, 1, (0, -1)), "e": (1, 2, (1, 0)), "n": (2, 3, (0, 1)), "w": (3, 0, (-1, 0))}.items():
            if s in sides:
                want = np.array([o[0] * (h1 - h0), o[1] * (h1 - h0), -(p1 - p0)])
                G.quad(kind, [(*a[i], z + h0), (*a[j], z + h0), (*b[j], z + h1), (*b[i], z + h1)], want, colour, alpha)


def cove(size, h):
    """The big cavetto under the eaves."""
    a = np.linspace(0, PI / 2, 7)
    return [(0, 0), (.05, 0), (.05, .07)] + [(.05 + size * (1 - math.cos(t)), .07 + (h - .16) * math.sin(t)) for t in a] + [(size + .10, h - .09), (size + .10, h)]


PITCH, ROW = .25, .38
_prof_rows = [(0, 0), (.16, .006), (.32, .058), (.5, .076), (.68, .058), (.84, .006)]
_prof = [(0, 0), (.14, .004), (.24, .040), (.36, .066), (.5, .076), (.64, .066), (.76, .040), (.86, .004)]


def roof(a, b, inward, z0, tan, run, start=None, rows=False, tint=T.TILE, caps=True, lip=.07):
    """Barrel tile up a slope: the eave runs a -> b (plan), `inward` is the unit way up; run(u) and
    start(u) give the plan length from the eave to the top and the bottom at u along the eave."""
    a, b, up = np.array(a, float), np.array(b, float), np.array(inward, float)
    L = np.linalg.norm(b - a)
    t = (b - a) / L
    n = max(1, round(L / PITCH))
    p = L / n
    sec = math.hypot(1, tan)
    nrm = np.array([*(-up * tan), 1.0]) / sec
    T3 = np.array([*t, 0.0])
    pro = _prof_rows if rows else _prof
    fu = np.array([f for f, h in pro] + [1.0])
    fh = np.array([h for f, h in pro] + [0.0])
    fn = np.gradient(fh, fu * p)
    V = np.vectorize(run)
    S0 = np.vectorize(start) if start else (lambda u: np.zeros_like(u))

    def pt(u, v, h):
        return np.concatenate([a + np.outer(u, t) + np.outer(v, up), (z0 + v * tan + h)[:, None]], 1)
    if rows and caps:
        lo, hi = 0.0, L
        if start:
            while lo < L and start(lo) > .01:
                lo += .05
        eave(a + t * lo, b, up, z0, tan, 1.0)
    for k in range(n):
        u = (k + fu) * p
        e, s = np.maximum(V(u), 0), np.maximum(S0(u), 0)
        if (e - s).max() < .02:
            continue
        N = nrm - np.outer(fn, T3)
        col = jitter(tint, .05)
        U0 = (k + fu) * .2
        step = ROW / sec
        edges = [None] if not rows else range(int(np.floor(s.min() / step)), int(np.ceil(e.max() / step)))
        for r in edges:
            if r is None:
                v0, v1, l0, l1 = s, e, 0, 0
            else:
                v0, v1 = np.clip(r * step, s, e), np.clip((r + 1) * step, s, e)
                if (v1 - v0).max() < .01:
                    continue
                l0, l1 = .020, 0
                if r % 1 == 0:
                    col = jitter(tint, .07)
            P = np.stack([pt(u, v0, fh + l0), pt(u, v1, fh + l1)])
            uv = np.stack([np.stack([U0, v0 * sec / ROW * .25], 1), np.stack([U0, v1 * sec / ROW * .25], 1)])
            G.grid("Terracotta", P, np.stack([N, N]), col, 1.0, r is None, uv)
            if rows:                                                    # the butt of each course
                Q = np.stack([pt(u, v0, fh + l0), pt(u, v0, fh - .004)])
                w = np.array([*(-up), 0.1])
                G.grid("Terracotta", Q, np.broadcast_to(w, Q.shape), tone(tint, .62), 1.0, False,
                       np.stack([np.stack([U0, v0 * 0 + .1], 1)] * 2))
        if caps and (s < .01).all():                                    # the open ends along the eave
            Q = np.stack([pt(u, s, fh + (.02 if rows else 0)), pt(u, s, fh * 0 - lip)])
            w = np.array([*(-up), 0.0])
            G.grid("Terracotta", Q, np.broadcast_to(w, Q.shape), tone(tint, .60), 1.0, True, np.stack([np.stack([U0, u * 0 + .1], 1)] * 2))


def eave(a, b, inward, z0, tan, wide, colour=T.TRIM):
    """The boarded underside of a roof's overhang."""
    a, b, up = np.array(a, float), np.array(b, float), np.array(inward, float)
    G.quad("Stucco", [(*a, z0 - .075), (*b, z0 - .075), (*(b + up * wide), z0 - .075 + wide * tan), (*(a + up * wide), z0 - .075 + wide * tan)], -Z, tone(colour, .85), .4)


def capping(p, q, r=.13, tint=T.TILE):
    """The half-round tiles along a hip or a ridge."""
    p, q = np.array(p, float), np.array(q, float)
    n = max(1, int(np.linalg.norm(q - p) / .45))
    for i in range(n):
        a, b = p + (q - p) * i / n, p + (q - p) * (i + 1.08) / n
        tube("Terracotta", [a, b], [r, r * .86], jitter(tone(tint, .92), .07), 1.0, 8, True)


def hip_roof(x0, x1, y0, y1, z, tan, w, tint=T.TILE):
    """A tiled skirt w wide round a flat top; the outer edge is the eave."""
    top = z + w * tan
    for a, b, up, L in (((x0, y0), (x1, y0), (0, 1), x1 - x0), ((x1, y0), (x1, y1), (-1, 0), y1 - y0),
                        ((x1, y1), (x0, y1), (0, -1), x1 - x0), ((x0, y1), (x0, y0), (1, 0), y1 - y0)):
        roof(a, b, up, z, tan, lambda u, L=L: min(w, u, L - u), tint=tint)
    for (x, y), (i, j) in (((x0, y0), (1, 1)), ((x1, y0), (-1, 1)), ((x1, y1), (-1, -1)), ((x0, y1), (1, -1))):
        capping((x, y, z + .05), (x + i * w, y + j * w, top + .05))
    X0, X1, Y0, Y1 = x0 + w, x1 - w, y0 + w, y1 - w
    for a, b in (((X0, Y0), (X1, Y0)), ((X1, Y0), (X1, Y1)), ((X1, Y1), (X0, Y1)), ((X0, Y1), (X0, Y0))):
        capping((*a, top + .04), (*b, top + .04))
    box("Stucco", (X0, Y0, top - .45), (X1, Y1, top - .44), (206, 202, 192), .5, "Z")
    for W, L in ((Wall((X0, Y0), (0, 1)), None),):
        pass
    G.quad("Stucco", [(X0, Y0, top - .45), (X1, Y0, top - .45), (X1, Y0, top), (X0, Y0, top)], Y, (200, 192, 176), .5)
    G.quad("Stucco", [(X0, Y1, top - .45), (X1, Y1, top - .45), (X1, Y1, top), (X0, Y1, top)], -Y, (200, 192, 176), .5)
    G.quad("Stucco", [(X0, Y0, top - .45), (X0, Y1, top - .45), (X0, Y1, top), (X0, Y0, top)], X, (200, 192, 176), .5)
    G.quad("Stucco", [(X1, Y0, top - .45), (X1, Y1, top - .45), (X1, Y1, top), (X1, Y0, top)], -X, (200, 192, 176), .5)
    return top


def window(W, u0, u1, z0, z1, deep=.32, nx=2, nz=1, zbar=(), lit=.35, frame=.055, wall=None, sill=False):
    """A bronze window set back in its hole (the hole is cut by the wall): reveal, frame, bars, panes."""
    W.rim(rect(u0, u1, z0, z1), 0, deep, wall or T.CREAM, .3)
    c = T.BRONZE
    W.slab(rect(u0, u1, z0, z1), [rect(u0 + frame, u1 - frame, z0 + frame, z1 - frame)], deep - .07, deep, c, .42, "Enamel")
    us = np.linspace(u0 + frame, u1 - frame, nx + 1)
    zs = sorted([z0 + frame, z1 - frame] + (list(zbar) or [z0 + (z1 - z0) * i / nz for i in range(1, nz)]))
    for u in us[1:-1]:
        W.box(u - .025, u + .025, deep - .06, deep, z0, z1, c, .42, "Enamel")
    for z in zs[1:-1]:
        W.box(u0, u1, deep - .06, deep, z - .025, z + .025, c, .42, "Enamel")
    on = RNG.random() < lit
    for i in range(nx):
        for j in range(len(zs) - 1):
            W.plate(rect(us[i], us[i + 1], zs[j], zs[j + 1]), (), deep - .012, jitter(T.GLASS, .1), lit_room(on), "Glass", False)
    if sill:
        W.box(u0 - .10, u1 + .10, -.07, .05, z0 - .16, z0, T.TRIM, .4)


def fan_window(W, uc, hw, z0, zs, deep=.75, lit=True, balcony=False, wall=None):
    """A great arched window: fanlight with a half-round eye, a transom, five lights below."""
    loop = arch(uc, hw, z0, zs, 20)
    W.rim(loop, 0, deep, wall or T.CREAM, .3)
    c = T.BRONZE
    f = .08
    W.slab(loop, [arch(uc, hw - f, z0 + f, zs, 20)], deep - .10, deep, c, .42, "Enamel")
    W.box(uc - hw, uc + hw, deep - .13, deep, zs - .09, zs + .09, c, .42, "Enamel")
    r = hw * .34
    W.ring(uc, zs + .09, [(r - .03, 0), (r - .03, .07), (r + .03, .07), (r + .03, 0)], colour=c, kind="Enamel") if False else None
    M = W.moved(deep)
    M.ring(uc, zs + .06, [(r - .035, 0), (r - .035, .08), (r + .035, .08), (r + .035, 0)], colour=c, alpha=.42, kind="Enamel")
    for k in range(1, 6):
        a = PI * k / 6
        W.bar((uc + r * math.cos(a), zs + .06 + r * math.sin(a)), (uc + (hw - .04) * math.cos(a), zs + (hw - .04) * math.sin(a)), .05, deep - .08, deep, c, .42, "Enamel")
    us = np.linspace(uc - hw, uc + hw, 7)
    for u in us[1:-1]:
        W.box(u - .028, u + .028, deep - .08, deep, z0, zs, c, .42, "Enamel")
    zb = z0 + (zs - z0) * .34
    W.box(uc - hw, uc + hw, deep - .08, deep, zb - .03, zb + .03, c, .42, "Enamel")
    A = lit_room(lit)
    for i in range(6):
        for q0, q1 in ((z0, zb), (zb, zs)):
            W.plate(rect(us[i], us[i + 1], q0, q1), (), deep - .012, jitter(T.GLASS, .1), lit_room(lit), "Glass", False)
    a = np.linspace(0, PI, 21)
    W.plate(np.stack([uc + hw * np.cos(a), zs + hw * np.sin(a)], 1), (), deep - .012, T.GLASS, A, "Glass", False)


def grille(W, u0, u1, z0, z1, n=6):
    """A square hole with a woven iron grille, dark behind."""
    W.rim(rect(u0, u1, z0, z1), 0, .38, T.KEYSTONE, 1.0, kind="Coursed")
    W.plate(rect(u0, u1, z0, z1), (), .38, (20, 20, 21), lit_room(RNG.random() < .3), "Glass")
    for i in range(n + 1):
        u, z = u0 + (u1 - u0) * i / n, z0 + (z1 - z0) * i / n
        W.box(u - .014, u + .014, .16, .185, z0, z1, T.IRON, .5, "Enamel")
        W.box(u0, u1, .14, .165, z - .014, z + .014, T.IRON, .5, "Enamel")


def lattice(p, q, z0, h, zq=None, cell=.17, posts=1.4, colour=(74, 62, 48)):
    """The centre's bronze railing: a crossed lattice in a frame, along p -> q (plan); zq: the foot at q."""
    p, q = np.array(p, float), np.array(q, float)
    zq = z0 if zq is None else zq
    L = np.linalg.norm(q - p)
    t = np.array([*(q - p) / L, 0.0])
    slope = (zq - z0) / L
    o = np.array([*p, 0.0])
    side = np.array([-t[1], t[0], 0.0])

    def P(u, h_):
        return o + t * u + Z * (z0 + slope * u + h_)

    def strip(a, b, w):
        d = b - a
        d = d / (np.linalg.norm(d) + 1e-9)
        m = np.cross(side, d) * w / 2
        for s in (1, -1):
            G.quad("Enamel", [a - m + side * s * .006, b - m + side * s * .006, b + m + side * s * .006, a + m + side * s * .006], side * s, colour, .5, False)
    lo, hi = .10, h - .05
    H = hi - lo
    c0 = -math.ceil(H / cell) * cell
    for u in np.arange(c0, L, cell):
        for sg in (1, -1):
            u0, u1 = (u, u + H) if sg > 0 else (u + H, u)
            a, b = np.array([u0, lo]), np.array([u1, hi])
            t0, t1 = 0.0, 1.0
            if u0 != u1:
                ta, tb = sorted(((0 - u0) / (u1 - u0), (L - u0) / (u1 - u0)))
                t0, t1 = max(t0, ta), min(t1, tb)
            if t1 - t0 > .05:
                x, y = a + (b - a) * t0, a + (b - a) * t1
                strip(P(*x), P(*y), .013)
    for h_ in (lo, hi):
        tube("Enamel", [P(0, h_), P(L, h_)], .019, colour, .45, 5, False)
    n = max(1, round(L / posts))
    for i in range(n + 1):
        tube("Enamel", [P(L * i / n, 0), P(L * i / n, h)], .024, colour, .45, 6, False)


def lantern(x, y, z, drop=1.0):
    """A hanging iron lantern on its rod; z = the hook."""
    tube("Enamel", [(x, y, z), (x, y, z - drop)], .012, T.IRON, .5, 5, False)
    cage((x, y, z - drop - .62), .19, .52)


def cage(foot, r, h, n=6):
    """One lantern: a tapered cage of panes with a peaked cap; it glows at night (Neon at half)."""
    f = np.array(foot, float)
    lathe("Enamel", f, [(0, -.06), (r * .3, -.03), (r * .62, 0), (r * .62, .025), (0, .03)], T.IRON, .5, n, occ=False)
    lathe("Enamel", f, [(r * 1.12, h), (r * 1.18, h + .02), (r * .5, h + .16), (r * .3, h + .17), (r * .3, h + .22), (.0, h + .32)], T.IRON, .5, n, occ=False)
    lathe("Enamel", f, [(0, h - .002), (r * 1.12, h)], T.IRON, .5, n, occ=False)
    lathe("Glass", f, [(r * .60, .02), (r * .98, h)], (214, 206, 182), lit_room(True), n, occ=False)
    lathe("Neon", f, [(0, .10), (.035, .13), (.04, .24), (.02, .31), (0, .33)], (255, 196, 120), .5, 6, occ=False)
    for i in range(n):
        a = 2 * PI * i / n
        d = np.array([math.cos(a), math.sin(a), 0])
        tube("Enamel", [f + d * r * .62 + Z * .02, f + d * r * 1.02 + Z * h], .012, T.IRON, .5, 4, False)


def lamppost(x, y, z=PL):
    """The plaza's cast-iron standard: a fluted base, four lanterns on scrolls and one above."""
    c = (46, 40, 34)
    lathe("Enamel", (x, y, z), [(.30, 0), (.30, .10), (.24, .14), (.21, .42), (.23, .50), (.15, .60), (.105, .95), (.12, 1.0), (.10, 1.05), (.075, 3.0), (.095, 3.05), (.095, 3.12), (.06, 3.2), (.05, 3.95)], c, .5, 14)
    for i in range(4):
        a = PI / 4 + i * PI / 2
        d = np.array([math.cos(a), math.sin(a), 0])
        o = np.array([x, y, z])
        tube("Enamel", [o + Z * 3.10 + d * .06, o + Z * 3.02 + d * .28, o + Z * 3.12 + d * .50, o + Z * 3.34 + d * .56], .022, c, .5, 6, False)
        s = [o + d * (.30 + .11 * math.cos(q)) + Z * (3.24 + .11 * math.sin(q)) for q in np.linspace(-2.2, 3.4, 10)]
        tube("Enamel", s, .013, c, .5, 5, False)
        cage(o + d * .56 + Z * 3.40, .17, .46)
    cage((x, y, z + 3.98), .19, .52)


def leaves(kind_c, centres, size, seed, up=.4):
    rnd = np.random.RandomState(seed)
    c = np.asarray(centres, float)
    n = rnd.normal(size=c.shape) + np.array([0, 0, up])
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    t = np.cross(n, rnd.normal(size=c.shape))
    t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9
    b = np.cross(n, t)
    s = (size * rnd.uniform(.7, 1.3, len(c)))[:, None]
    q = np.stack([c - t * s, c + b * s * .46, c + t * s, c - b * s * .46], 1)
    pick = rnd.randint(len(kind_c), size=len(c))
    for i, col in enumerate(kind_c):
        m = pick == i
        if m.any():
            P = q[m][:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3)
            N = np.repeat(n[m], 6, 0)
            G.add("Leaf", P, N, col, 1.0, False)
            G.add("Leaf", P - N * .002, -N, col, 1.0, False)


def shrub(x, y, z, h, spread, n, seed, colours=LEAF, size=.085):
    """A potted ficus or sea grape: a few stems and loose clouds of leaf."""
    rnd = np.random.RandomState(seed)
    c = []
    for i in range(7):
        a, r = rnd.uniform(0, 2 * PI), spread * rnd.uniform(.15, .75)
        e = np.array([x + r * math.cos(a), y + r * math.sin(a), z + h * rnd.uniform(.55, .95)])
        m = np.array([x + r * .35 * math.cos(a), y + r * .35 * math.sin(a), z + h * .38])
        tube("Enamel", [(x, y, z), m, e], [.032, .022, .008], (112, 98, 80), .95, 5, False)
        d = rnd.normal(size=(n // 7, 3))
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        c.append(e + d * spread * rnd.uniform(.28, .5) * rnd.uniform(.3, 1.0, (len(d), 1)) * np.array([1, 1, .75]))
    leaves(colours, np.concatenate(c), size, seed)


def pot(x, y, r, h, seed, plant=2.2, z=0.0, n=420):
    """A big terracotta pot, rolled at the lip, with a shrub in it."""
    c = jitter(T.POT, .06)
    lathe("Stucco", (x, y, z), [(r * .74, 0), (r * .80, .05), (r * .97, h * .82), (r * .99, h * .84), (r * 1.07, h * .86), (r * 1.08, h * .97), (r * 1.03, h), (r * .93, h), (r * .92, h - .09)], c, .4, 22)
    lathe("Ground", (x, y, z + h - .09), [(r * .93, 0), (0, .02)], (120, 96, 74), MULCH, 14)
    shrub(x, y, z + h - .08, plant, r * 1.45, n, seed)


def palm(x, y, height, crown, seed, z=0.0):
    """A royal palm: a pale ringed bole, a green crownshaft, feather fronds."""
    rnd = random.Random(seed)
    t = np.linspace(0, 1, 12)
    lean = np.array([rnd.uniform(-.03, .03), rnd.uniform(-.03, .03), 1.0])
    path = np.array([x, y, z]) + lean * (height * t)[:, None]
    r = .215 * (1.0 + .30 * np.sin(PI * np.clip(t * 1.2, 0, 1)) - .30 * t + .35 * np.exp(-t * 22))
    tube("Enamel", path, r, (158, 150, 138), .92, 12)
    for k in range(int(height / .5)):
        f = (k + .5) * .5 / height
        q = path[0] + (path[-1] - path[0]) * f
        rr = np.interp(f, t, r)
        lathe("Enamel", q, [(rr - .003, -.03), (rr + .006, 0), (rr - .003, .03)], (140, 132, 119), .92, 12, occ=False)
    top = path[-1].copy()
    tube("Leaf", [top, top + Z * .7, top + Z * 1.35], [r[-1] * 1.05, r[-1] * 1.0, r[-1] * .45], (110, 132, 66), 1.0, 10, False)
    top = top + Z * 1.2
    quads, cols = [], []
    for i in range(crown):
        a = 2 * PI * i * .382 + rnd.uniform(-.2, .2)
        f = i / crown
        lift = 1.25 - 1.55 * f + rnd.uniform(-.1, .1)
        L = 3.2 * rnd.uniform(.88, 1.1) * (1 - .25 * (f < .15))
        da = np.array([math.cos(a), math.sin(a), 0])
        s = np.linspace(0, 1, 13)
        spine = top + np.outer(L * (s * (.55 + .4 * f) + .06 * s * s), da) + np.outer(L * (lift * s - (.62 + .25 * f) * s ** 2.1), Z)
        tube("Leaf", spine, .024 * (1 - .8 * s), (116, 126, 66), 1.0, 4, False)
        side = np.cross(da, Z)
        for j in range(1, 12):
            along = spine[j + 1] - spine[j]
            along = along / np.linalg.norm(along)
            for sg in (-1, 1):
                for m in range(4):
                    b = spine[j] + (spine[j + 1] - spine[j]) * m / 4
                    ll = L * .27 * math.sin(PI * min(1, (j + m / 4) / 12.6) ** .75) + .06
                    tip = b + (side * sg * .78 + along * .5) * ll + Z * rnd.uniform(-.45, .0) * ll
                    w_ = along * .040
                    quads.append([b - w_, b + w_, tip + w_ * .15, tip - w_ * .15])
                    cols.append(rnd.randrange(4))
    q, cols = np.array(quads), np.array(cols)
    n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
    n *= np.where(n[:, 2:] < 0, -1, 1)
    for i, c in enumerate(((78, 108, 44), (94, 122, 50), (64, 92, 40), (112, 132, 60))):
        m = cols == i
        P = q[m][:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3)
        N = np.repeat(n[m], 6, 0)
        G.add("Leaf", P, N, c, 1.0, False)
        G.add("Leaf", P - N * .002, -N, c, 1.0, False)


def bed(x, y, rx, ry, z=0.0):
    """A mulch oval in black edging, for a palm or a tree."""
    a = np.linspace(0, 2 * PI, 25)
    for r, h, kind, c, al in ((1.0, .10, "Enamel", (34, 32, 30), .7),):
        P = [[(x + rx * r * math.cos(t), y + ry * r * math.sin(t), z + q) for t in a] for q in (0, h)]
        P.append([(x + (rx - .06) * math.cos(t), y + (ry - .06) * math.sin(t), z + h) for t in a])
        for i in range(2):
            G.sheet(kind, [P[i], P[i + 1]], [[(math.cos(t), math.sin(t), .5) for t in a]] * 2, c, al)
    P = [(x + (rx - .06) * math.cos(t), y + (ry - .06) * math.sin(t), z + .10) for t in a[:-1]]
    for i in range(24):
        G.quad("Ground", [(x, y, z + .15), P[i], P[(i + 1) % 24]], Z, (176, 150, 122), MULCH)


def bin_(x, y, z=0.0):
    lathe("Stucco", (x, y, z), [(.27, 0), (.29, .05), (.29, .74), (.27, .78)], (158, 148, 132), .5, 16)
    lathe("Enamel", (x, y, z), [(.30, .78), (.31, .86), (.30, .98), (.22, 1.02), (.16, 1.02), (.15, .9)], (78, 74, 66), .6, 16)


def streetlight(x, y, aim, h=9.0):
    lathe("Enamel", (x, y, 0), [(.17, 0), (.17, .3), (.10, .4), (.075, h - .2)], (52, 50, 48), .5, 12)
    d = np.array([*aim, 0.0])
    o = np.array([x, y, h - .25])
    tube("Enamel", [o, o + d * .9 + Z * .30, o + d * 2.1 + Z * .42], .035, (52, 50, 48), .5, 6, False)
    e = o + d * 2.35 + Z * .42
    box("Enamel", e - .13, e + np.array([.13, .13, .02]), (60, 58, 56), .5, occ=False)


def table(x, y, a0, z=PL):
    c = (36, 58, 54)
    lathe("Enamel", (x, y, z), [(.56, .72), (.56, .745), (0, .745)], c, .5, 18, occ=False)
    lathe("Enamel", (x, y, z), [(.56, .72), (0, .719)][::-1], c, .5, 18, occ=False)
    tube("Enamel", [(x, y, z), (x, y, z + .72)], .03, c, .5, 6)
    lathe("Enamel", (x, y, z), [(.26, 0), (.26, .02), (0, .03)], c, .5, 12)
    for k in range(4):
        a = a0 + k * PI / 2
        d, s = np.array([math.cos(a), math.sin(a), 0]), np.array([-math.sin(a), math.cos(a), 0])
        o = np.array([x, y, z]) + d * .86
        for i in range(5):                                              # slatted seat and back
            q = o + d * (-.19 + .095 * i) + Z * .44
            G.quad("Enamel", [q - s * .21 - d * .04, q + s * .21 - d * .04, q + s * .21 + d * .04, q - s * .21 + d * .04], Z, c, .5)
            q = o + d * (.21 + .02 * i) + Z * (.52 + .075 * i)
            for f in (1, -1):
                G.quad("Enamel", [q - s * .20 - Z * .028 + d * f * .003, q + s * .20 - Z * .028 + d * f * .003, q + s * .20 + Z * .028 + d * f * .003, q - s * .20 + Z * .028 + d * f * .003], d * f, c, .5)
        for u in (-.2, .2):
            tube("Enamel", [o + s * u - d * .2, o + s * u - d * .2 + Z * .45], .013, c, .5, 5, False)
            tube("Enamel", [o + s * u + d * .24, o + s * u + d * .21 + Z * .45, o + s * u + d * .30 + Z * .86], .013, c, .5, 5, False)


def banner(W, u0, u1, z0, z1, colour, d=-.045):
    W.slab(rect(u0, u1, z0, z1), (), d, 0, colour, .75, "Enamel")


def vtext(W, words, uc, zc, size, d, colour, spin=1):
    """Lettering running up a tall banner."""
    text(W, words, 0, 0, size, d, colour, turn=(uc, zc))


def streaks(W, u0, u1, z, n, seed, strength=.30, long=2.6, c=T.CREAM, d=-.004):
    """Rain streaks run down from a ledge: soft-edged, dark at the top, fading out."""
    rnd = np.random.RandomState(seed)
    hot = rnd.uniform(u0, u1, max(1, n // 7))                              # they come in clusters
    for i in range(n):
        u = float(np.clip(rnd.choice(hot) + rnd.normal(0, 1.1), u0 + .1, u1 - .1))
        w, h, k = rnd.uniform(.10, .34), long * rnd.uniform(.25, 1.0) ** 1.4, strength * rnd.uniform(.35, 1.0)
        us, vs = np.array([-1, -.5, 0, .5, 1]) * w, np.linspace(0, 1, 6)
        P = np.array([[W.p(u + a * (1 - .5 * v), d - .0002 * (i % 14), z - h * v) for a in us] for v in vs])
        M = 1 - k * np.outer((1 - vs) ** 1.3, [0, .6, 1, .6, 0])
        G.grid("Stucco", P, np.broadcast_to(W.n, P.shape), c, .35, False, np.stack([M, M * 0 - 9], -1))


# --- The library ---------------------------------------------------------------------------------------
def panel_joints(W, L, zs, us, holes, z0, z1):
    """The stucco's scored panels: fine recessed lines, stopped at the openings."""
    def clear(a, b, fixed, vertical):
        cuts = []
        for h in holes:
            lo, hi = h.min(0), h.max(0)
            i = 0 if vertical else 1
            if lo[i] - .05 < fixed < hi[i] + .05:
                cuts.append((lo[1 - i] - .05, hi[1 - i] + .05))
        out, p = [], a
        for c, d in sorted(cuts):
            if c > p:
                out.append((p, min(c, b)))
            p = max(p, d)
        return out + ([(p, b)] if p < b else [])
    c = tone(T.CREAM, .74)
    for u in us:
        for a, b in clear(z0, z1, u, True):
            W.plate(rect(u - .009, u + .009, a, b), (), -.0025, c, .5, "Stucco", False)
    for z in zs:
        for a, b in clear(0, L, z, False):
            W.plate(rect(a, b, z - .009, z + .009), (), -.0025, c, .5, "Stucco", False)


def library_front(W, L, arcade, sill, tall, triple=None, balcony=False, fans=(), grilles=(), door=(), stone=(0, None)):
    """One side of the library, u from its left corner."""
    mid, n = L / 2, int(L / T.BAY)
    holes = []
    low = sill if arcade else T.STONE
    for u in arcade:
        holes.append(arch(u, T.ARCH_HW, sill, T.SPRING, 18))
    for u in fans:
        holes.append(arch(u, T.ARCH_HW, T.STONE, T.SPRING, 18))
    for u in tall:
        holes.append(rect(u - T.TALL[2], u + T.TALL[2], *T.TALL[:2]))
    if triple is not None:
        for u in triple:
            holes.append(arch(u, 1.55, 11.65, 14.75, 18))
    zf = T.FRIEZE[0] - .12
    W.plate(rect(0, L, low, zf), holes, 0, T.CREAM, .3)
    # the frieze, a shade yellower, set back over a small ledge
    k = np.arange(-40, 40) * T.BAY / 2 + mid + T.BAY / 4
    k = k[(k > 1.6) & (k < L - 1.6)]
    small = [rect(u - T.FRIEZE[2], u + T.FRIEZE[2], *T.FRIEZE[:2]) for u in k]
    W.box(-.05, L + .05, -.05, .06, zf - .05, zf + .05, T.TRIM, .4)
    W.plate(rect(0, L, zf, T.EAVE - .5), small, .05, T.FRIEZE_C, .3)
    M = W.moved(.05)
    for u in k:
        window(M, u - T.FRIEZE[2], u + T.FRIEZE[2], *T.FRIEZE[:2], deep=.42, nx=1, lit=.35, frame=.045, wall=T.FRIEZE_C)
    for u in tall:
        window(W, u - T.TALL[2], u + T.TALL[2], *T.TALL[:2], deep=.34, nx=2, zbar=(T.TALL[0] + 1.02,), lit=.45, sill=True)
    for u in fans:
        fan_window(W, u, T.ARCH_HW, T.STONE, T.SPRING)
    if triple is not None:
        for u in triple:
            fan_window(W, u, 1.55, 11.65, 14.75, .85)
            W.box(u - 1.62, u + 1.62, -.62, .02, 11.42, 11.60, (74, 66, 56), .5, "Enamel")
            for i in range(29):                                         # the balcony's bars
                q = u - 1.54 + 3.08 * i / 28
                W.box(q - .009, q + .009, -.585, -.565, 11.60, 12.52, T.IRON, .5, "Enamel")
            for s in (-1, 1):
                for i in range(5):
                    a = W.p(u + s * 1.55, -.58 + .12 * i, 11.6)
                    tube("Enamel", [a, a + Z * .92], .010, T.IRON, .5, 4, False)
                tube("Enamel", [W.p(u + s * 1.55, -.58, 12.52), W.p(u + s * 1.55, .05, 12.52)], .022, T.IRON, .5, 6, False)
            tube("Enamel", [W.p(u - 1.57, -.575, 12.52), W.p(u + 1.57, -.575, 12.52)], .024, T.IRON, .5, 6, False)
    # the string at the arches' springing, across the piers
    band = sorted([(u - T.ARCH_HW, u + T.ARCH_HW) for u in list(arcade) + list(fans)])
    if band:
        p = 0.0 if arcade else band[0][0] - 1.3
        for a, b in band + [(L if arcade else band[-1][1] + 1.3, None)]:
            if a - p > .05:
                W.slab(rect(p, a, T.SPRING - .07, T.SPRING + .07), (), -.045, 0, T.TRIM, .4)
            p = b
    us = [mid + i * T.BAY for i in range(-9, 10) if .4 < mid + i * T.BAY < L - .4]
    hz = [h for h in holes]
    panel_joints(W, L, (12.10, 15.52), us, hz, low, zf - .05)
    # the keystone base
    s0, s1 = stone[0], stone[1] or L
    if s1 > s0:
        gh = [rect(u - .62, u + .62, 1.72, 2.95) for u in grilles] + [rect(a, b, .02, c) for a, b, c in door]
        W.plate(rect(s0 - .03, s1 + .03, 0, T.STONE), gh, -.03, T.KEYSTONE, 1.0, "Coursed")
        G.quad("Coursed", [W.p(s0 - .03, -.03, T.STONE), W.p(s1 + .03, -.03, T.STONE), W.p(s1 + .03, .02, T.STONE), W.p(s0 - .03, .02, T.STONE)], Z, T.KEYSTONE, 0.0)
        for u in grilles:
            grille(W.moved(-.03), u - .62, u + .62, 1.72, 2.95)
        for a, b, c in door:
            D = W.moved(-.03)
            D.rim(rect(a, b, .02, c), 0, .45, T.KEYSTONE, 1.0, kind="Coursed", skip_bottom=True)
            m = (a + b) / 2
            for q0, q1 in ((a, m - .008), (m + .008, b)):
                D.slab(rect(q0 + .03, q1, .04, c - .03), (), .38, .45, (84, 78, 70), .5, "Enamel")
                D.box(q0 + .12, q1 - .10, .365, .385, c * .55, c - .2, (70, 65, 58), .5, "Enamel")
            D.plate(rect(a, b, .02, c), (), .44, DARK, .6, "Enamel")


def library():
    mid = T.LW / 2
    S, E = Wall((0, 0), (0, -1)), Wall((T.LW, 0), (1, 0))
    N, W = Wall((T.LW, T.LD), (0, 1)), Wall((0, T.LD), (-1, 0))
    em = T.LD / 2
    b = T.BAY
    s_arch = [mid + k * b for k in range(-6, 7)]
    e_arch = [em + k * b for k in range(-8, 9)]
    six = lambda c: [c + k * b for k in (-5, -3, -1, 1, 3, 5)]
    library_front(S, T.LW, s_arch, T.STONE, six(mid))
    library_front(E, T.LD, e_arch, PL, [em + k * b for k in (-7, -5, -3, 3, 5, 7)], [em - b, em, em + b], stone=(0, 15.4))
    library_front(N, T.LW, [], 0, six(mid), fans=[mid - b, mid, mid + b], grilles=[mid - b * 1.07, mid, mid + b * 1.07])
    library_front(W, T.LD, [], 0, [em + k * b for k in (-7, -5, -3, -1, 1, 3, 5, 7)], fans=[em - b, em, em + b],
                  grilles=[em - b * 1.07, em, em + b * 1.07], door=[(56.2, 57.9, 2.9), (24.3, 26.0, 2.6)])
    # the arcades: vaulted walks 4.4 m deep behind the arches
    deep, th = 4.4, .75
    for F, L, us, sill, start in ((S, T.LW, s_arch, T.STONE, 0), (E, T.LD, e_arch, PL, 0)):
        for u in us:
            F.rim(arch(u, T.ARCH_HW, sill, T.SPRING, 18), 0, th, T.CREAM, .35)
        F.plate(rect(0, L, PL, 10.2), [arch(u, T.ARCH_HW, max(sill, PL + .001), T.SPRING, 18) for u in us], th, T.CREAM, .3)   # seen from within
        d = G.d[("Stucco", True)].pop()
        G.add("Stucco", d[0], -d[1], T.CREAM, .3)
    x1, y0 = T.LW - deep, deep
    dy = [em - b, em, em + b]
    I = Wall((x1, 0), (1, 0))
    doors = [arch(u, 1.25, PL, 7.35, 16) for u in dy]
    I.plate(rect(y0, T.LD, PL, 10.2), doors, 0, T.WARM_WALL, .25)
    for u in dy:
        fan_window(I, u, 1.25, PL + .02, 7.35, .35, True, wall=T.WARM_WALL)
    J = Wall((0, y0), (0, -1))
    J.plate(rect(0, x1, PL, 10.2), (), 0, T.WARM_WALL, .25)
    for u in (em - 2 * b, em + 2 * b):                                      # notice frames by the doors
        I.slab(rect(u - .4, u + .4, 6.0, 7.2), (), -.05, 0, T.BRONZE, .5, "Enamel")
        I.plate(rect(u - .33, u + .33, 6.07, 7.13), (), -.055, (206, 204, 196), .5, "Enamel", False)
    G.quad("Stucco", [(0, th, 10.2), (T.LW - th, th, 10.2), (T.LW - th, y0, 10.2), (0, y0, 10.2)], -Z, T.CREAM, .2)
    G.quad("Stucco", [(x1, y0, 10.2), (T.LW - th, y0, 10.2), (T.LW - th, T.LD, 10.2), (x1, T.LD, 10.2)], -Z, T.CREAM, .2)
    G.quad("Stucco", [(.02, th, PL), (.02, y0, PL), (.02, y0, 10.2), (.02, th, 10.2)], X, T.CREAM, .3)
    G.quad("Stucco", [(x1, T.LD - .02, PL), (T.LW, T.LD - .02, PL), (T.LW, T.LD - .02, 10.2), (x1, T.LD - .02, 10.2)], -Y, T.CREAM, .3)
    tiled(0, T.LW, 0, y0)
    tiled(x1, T.LW, y0, T.LD)
    for u in s_arch:
        lattice((u - T.ARCH_HW, .35), (u + T.ARCH_HW, .35), T.STONE, .92, posts=1.66)
        lantern(u, 2.55, 10.2, 1.9)
    for u in e_arch:
        if u < 13.2:
            box("Coursed", (T.LW - .75, u - T.ARCH_HW, PL), (T.LW, u + T.ARCH_HW, T.STONE), T.KEYSTONE, 1.0, "xZ")
            lattice((T.LW - .35, u - T.ARCH_HW), (T.LW - .35, u + T.ARCH_HW), T.STONE, .92, posts=1.66)
        lantern(T.LW - 2.55, u, 10.2, 1.9)
    # the cornice and the roof
    o = .78
    ring_mould(0, T.LW, 0, T.LD, T.EAVE - .72, cove(.62, .66), T.TRIM, .5)
    for (a, b_, c, d) in ((-o, T.LW + o, -o, 0), (-o, T.LW + o, T.LD, T.LD + o), (-o, 0, 0, T.LD), (T.LW, T.LW + o, 0, T.LD)):
        flat("Stucco", a, b_, c, d, T.EAVE - .06, tone(T.TRIM, .9), .5, -1)
    top = hip_roof(-o, T.LW + o, -o, T.LD + o, T.EAVE, .42, 11.98)
    zt = top - .44
    # the two skylights on a paved terrace
    flat("Stucco", 28.5, 45.6, 34, 53, zt + .03, (196, 172, 146), .5)
    for x0, x1_, y0_, y1 in ((33, 41, 39.5, 50), (12.6, 20.6, 39.5, 48)):
        box("Stucco", (x0, y0_, zt), (x1_, y1, zt + 1.0), (214, 206, 190), .5, "xXyY")
        m = (x0 + x1_) / 2
        for s, xa in ((-1, x0), (1, x1_)):
            for i in range(8):
                a, c = y0_ + (y1 - y0_) * i / 8, y0_ + (y1 - y0_) * (i + 1) / 8
                G.quad("Glass", [(xa, a + .04, zt + 1), (xa, c - .04, zt + 1), (m, c - .04, zt + 2.6), (m, a + .04, zt + 2.6)], (s, 0, 2), (120, 136, 140), lit_room(True))
                tube("Enamel", [(xa, a, zt + 1.02), (m, a, zt + 2.63)], .045, (190, 188, 180), .5, 4)
        for y in (y0_, y1):
            G.quad("Glass", [(x0, y, zt + 1), (x1_, y, zt + 1), (m, y, zt + 2.6)], (0, -1 if y == y0_ else 1, 0), (120, 136, 140), lit_room(True))
    for x, y, s in ((25, 60, 2.2), (30, 62, 1.6), (22, 22, 2.0), (47, 26, 1.4)):
        box("Stucco", (x, y, zt), (x + s * 1.5, y + s, zt + s * .6), (178, 178, 172), .5, "xXyYZ")
    # lettering
    zc, zs = T.EAVE - .74, T.FRIEZE[0] - .19
    for F, L, n, k in ((N, T.LW, 90, .22), (W, T.LD, 100, .22), (S, T.LW, 34, .11), (E, T.LD, 34, .10)):
        streaks(F, 0, L, zs, n, 10 + n, k, 3.4)
    text(E, "MIAMI-DADE PUBLIC LIBRARY", em, 10.42, .52, -.05, T.IRON, solid=.05, bold=.012)
    text(W, "MAIN LIBRARY", 4.4, 2.72, .52, -.08, (54, 48, 42), solid=.05)
    text(N, "METRO-DADE", 13.1, 2.90, .42, -.07, (54, 48, 42), align="LEFT", solid=.04)
    text(N, "CULTURAL CENTER", 13.1, 2.48, .42, -.07, (54, 48, 42), align="LEFT", solid=.04)
    text(N, "MIAMI-DADE PUBLIC LIBRARY", 13.1, 2.12, .22, -.07, (54, 48, 42), align="LEFT", solid=.03)
    text(N, "HISTORYMIAMI", 13.1, 1.84, .22, -.07, (54, 48, 42), align="LEFT", solid=.03)
    art = [((66, 128, 72), (226, 226, 214)), ((44, 120, 150), (236, 232, 220)), ((196, 84, 52), (240, 226, 196)), ((92, 72, 120), (232, 228, 220))]
    for i, k in enumerate((-1.5, -.5, .5, 1.5, 2.5, 3.5)):                 # the banners on the piers
        c, w = art[i % 4]
        P = E.moved(-.55)
        u = em + k * b
        P.slab(rect(u - .36, u + .36, PL + 1.15, PL + 3.0), (), -.012, .012, w, .75, "Enamel")
        P.plate(rect(u - .36, u + .36, PL + 1.15, PL + 2.0), (), -.014, c, .75, "Enamel", False)
        P.plate(disc(u + .05, PL + 2.35, .24), (), -.015, tone(c, 1.25), .75, "Enamel", False)
        for z in (PL + 1.10, PL + 3.05):
            tube("Enamel", [E.p(u - .02, 0, z), E.p(u - .02, -.62, z)], .014, T.IRON, .5, 5, False)


# --- The museums ------------------------------------------------------------------------------------------
def north_museum():
    x0, x1, y0, y1 = T.NORTH
    ze, L, D = T.M_EAVE, x1 - x0, y1 - y0
    c = T.WARM_WALL
    S, E, N, W = Wall((x0, y0), (0, -1)), Wall((x1, y0), (1, 0)), Wall((x1, y1), (0, 1)), Wall((x0, y1), (-1, 0))
    um = [6.45, 9.55, 12.65]                                            # the three arches on the plaza
    hw, zs = 1.36, PL + 2.75
    holes = [arch(u, hw, PL + .001, zs, 18) for u in um]
    S.plate(rect(0, L, 0, ze - .7), holes, 0, c, .3)
    for i in range(1, 11):
        S.plate(rect(i * 4.8 - .008, i * 4.8 + .008, PL + (5 if i in (1, 2, 3) else .7), ze - .7), (), -.002, tone(c, .78), .5, "Stucco", False)
    for a, b in ((0, um[0] - hw), (um[2] + hw, L)):
        S.slab(rect(a, b, PL, PL + .55), (), -.04, 0, T.KEYSTONE, 1.0, "Coursed")
    th = .7
    for u in um:
        S.rim(arch(u, hw, PL + .001, zs, 18), 0, th, c, .3, skip_bottom=True)
    # the porch behind, and its doors
    I = Wall((x0, y0 + 3.4), (0, -1))
    I.plate(rect(um[0] - 2.2, um[2] + 2.2, PL, PL + 4.6), [rect(u - 1.1, u + 1.1, PL + .001, PL + 2.9) for u in um], 0, (206, 186, 152), .3)
    for u in um:
        I.rim(rect(u - 1.1, u + 1.1, PL, PL + 2.9), 0, .2, c, .3, skip_bottom=True)
        for s in (-1, 1):
            I.slab(rect(min(u, u + s * 1.08), max(u, u + s * 1.08), PL + .02, PL + 2.3), [rect(min(u + s * .1, u + s * .96), max(u + s * .1, u + s * .96), PL + .22, PL + 2.16)], .12, .18, T.BRONZE, .42, "Enamel")
            I.plate(rect(min(u + s * .1, u + s * .96), max(u + s * .1, u + s * .96), PL + .22, PL + 2.16), (), .165, T.GLASS, lit_room(True), "Glass", False)
            I.box(min(u + s * .13, u + s * .17), max(u + s * .13, u + s * .17), .05, .09, PL + .85, PL + 1.35, (170, 150, 110), .35, "Enamel")
        I.box(u - 1.1, u + 1.1, .12, .18, PL + 2.3, PL + 2.4, T.BRONZE, .42, "Enamel")
        I.plate(rect(u - 1.08, u + 1.08, PL + 2.4, PL + 2.88), (), .165, T.GLASS, lit_room(True), "Glass", False)
    xa, xb = x0 + um[0] - 2.2, x0 + um[2] + 2.2
    G.quad("Stucco", [(xa, y0 + th, PL + 4.6), (xb, y0 + th, PL + 4.6), (xb, y0 + 3.4, PL + 4.6), (xa, y0 + 3.4, PL + 4.6)], -Z, c, .2)
    for x, s in ((xa, 1), (xb, -1)):
        G.quad("Stucco", [(x, y0 + th, PL), (x, y0 + 3.4, PL), (x, y0 + 3.4, PL + 4.6), (x, y0 + th, PL + 4.6)], X * s, c, .3)
    d = triangulate(rect(xa, xb, PL, PL + 4.6), [arch(x0 + u, hw, PL + .001, zs, 18) for u in um])
    P = np.stack([d[..., 0], np.full(d.shape[:2], y0 + th), d[..., 1]], -1)
    G.add("Stucco", P, np.tile(Y, (d.shape[0] * 3, 1)), c, .3)
    tiled(xa, xb, y0, y0 + 3.4)
    for u in ((um[0] + um[1]) / 2, (um[1] + um[2]) / 2):                    # the columns between the arches
        for dd in (.17, th - .17):
            q = S.p(u, dd, 0)
            lathe("Coursed", (q[0], q[1], 0), [(.21, PL), (.21, PL + .10), (.17, PL + .16), (.185, PL + .22), (.15, PL + .28), (.135, zs - .32), (.155, zs - .29), (.15, zs - .25), (.21, zs - .10), (.22, zs - .10), (.22, zs)], T.KEYSTONE, 0.0, 14)
    # the name
    text(S, "H", 1.55 - .47 * 1.45, PL + 5.10, 1.45, -.05, (206, 52, 116), solid=.05, squeeze=.8, bold=.03)
    text(S, "M", 1.55 + .30 * 1.45, PL + 5.10, 1.45, -.05, (38, 150, 200), solid=.05, squeeze=.8, bold=.03)
    text(S, "HistoryMiami Museum", 2.55, PL + 5.55, .62, -.05, (38, 36, 36), align="LEFT", solid=.05, bold=.012)
    text(S, "North Building", 8.55, PL + 4.85, .46, -.05, (38, 36, 36), align="RIGHT", solid=.05, bold=.012)
    # NW 1st Street: the stone base, the blind arches, the 2026 banners
    bl = [6.7 + 1.95 * i for i in range(3)]
    N.plate(rect(0, L, T.STONE, ze - .7), [arch(u, .80, 11.0, 12.55, 14) for u in bl], 0, T.CREAM, .4)
    for u in bl:
        N.rim(arch(u, .80, 11.0, 12.55, 14), 0, .22, T.CREAM, .4)
        N.plate(arch(u, .80, 11.0, 12.55, 14), (), .22, tone(T.CREAM, .97), .4)
        N.ring(u, 12.55, [(.80, 0), (.80, .05), (.95, .05), (.95, 0)], colour=T.TRIM, alpha=.4)
    N.plate(rect(-.04, L + .04, 0, T.STONE), (), -.04, T.KEYSTONE, 1.0, "Coursed")
    box("Coursed", (x0 - .04, y1 - .02, 0), (x0, y1 + .04, T.STONE), T.KEYSTONE, 0.0, "xyZ")
    G.quad("Coursed", [N.p(0, -.04, T.STONE), N.p(L, -.04, T.STONE), N.p(L, .01, T.STONE), N.p(0, .01, T.STONE)], Z, T.KEYSTONE, 0.0)
    teal, pink = (70, 170, 170), (226, 112, 164)
    banner(N, .06, 1.95, T.STONE + .08, ze - .9, pink)
    text(N, "STEP INTO THE STORY", 0, 0, 1.12, -.05, (250, 240, 244), turn=(1.38, 11.2), bold=.012)
    banner(E, D - 1.95, D - .06, T.STONE + .08, ze - .9, teal)
    text(E, "MUSEUM OF MIAMI", 0, 0, 1.12, -.05, (28, 40, 48), turn=(D - .62, 11.2), bold=.012)
    for F, u, cc in ((N, 1.0, (250, 226, 90)), (E, D - 1.0, (240, 96, 130))):
        F.plate(np.array([(u - .5, 5.6), (u - .1, 5.6), (u + .5, 6.5), (u + .1, 6.5)]), (), -.05, cc, .7, "Enamel", False)
        F.plate(np.array([(u - .5, 5.6), (u - .15, 5.6), (u - .15, 6.5), (u - .5, 6.5)]), (), -.052, (250, 246, 240), .7, "Enamel", False)
    banner(N, 6.0, 11.9, 6.2, 10.6, teal)
    N.plate(np.array([(9.4, 6.2), (11.9, 6.2), (11.9, 10.6), (9.4, 10.6), (8.5, 8.4)]), (), -.048, (244, 244, 240), .7, "Enamel", False)
    for i, w in enumerate(("WE", "SPEAK", "FLUENT", "MIAMI.")):
        text(N, w, 6.25, 9.7 - i * .62, .74, -.052, (248, 248, 244), align="LEFT")
    for i, (cc, a) in enumerate((((226, 112, 164), 0), ((250, 200, 70), 1), ((70, 170, 170), 2), ((110, 84, 160), 3))):
        N.plate(disc(10.35 + .42 * i, 9.2 - .25 * (i % 2), .42, 20), (), -.050 - .001 * i, cc, .7, "Enamel", False)
    text(N, "MUSEUM OF MIAMI", 10.75, 7.9, .30, -.052, (40, 40, 48))
    for u in (12.6, 21.0):
        N.slab(rect(u, u + .55, 1.9, 2.5), (), -.06, 0, (226, 222, 212), .5)
    streaks(N, 0, L, ze - .76, 130, 31, .24, 5.5)
    streaks(S, 0, L, ze - .76, 24, 32, .10, 3.0, c)
    # the gables: a great lunette cut through a raked cornice
    ym, half = D / 2, D / 2
    tan = .47
    zr = ze + (half + .7) * tan
    rl = 3.25
    zl = ze + .55
    a = np.linspace(0, PI, 25)
    for F, side in ((E, 1), (W, -1)):
        lun = np.stack([ym + rl * np.cos(a), zl + rl * np.sin(a)], 1)
        gable = [(0, T.STONE if side > 0 else PL), (D, T.STONE if side > 0 else PL), (D, ze + .26), (ym, ze + half * tan + .26), (0, ze + .26)]
        F.plate(gable, [lun], 0, T.CREAM if side > 0 else c, .35)
        F.rim(lun, 0, .7, T.CREAM, .3)
        F.plate(lun, (), .7, (26, 27, 30), lit_room(True), "Glass")
        for k in range(1, 8):
            t = PI * k / 8
            F.bar((ym + .8 * math.cos(t), zl + .8 * math.sin(t)), (ym + rl * math.cos(t), zl + rl * math.sin(t)), .07, .58, .70, T.BRONZE, .45, "Enamel")
        F.moved(.7).ring(ym, zl, [(.77, 0), (.77, .1), (.85, .1), (.85, 0)], colour=T.BRONZE, alpha=.45, kind="Enamel")
        F.ring(ym, zl, [(rl, 0), (rl, .16), (rl + .30, .16), (rl + .36, 0)], colour=T.TRIM, alpha=.4)
        F.box(ym - rl, ym + rl, .5, .7, zl - .02, zl + .10, T.BRONZE, .45, "Enamel")
        prof = [(-.62, 0), (-.62, .10), (-.50, .14), (-.28, .30), (-.16, .55), (-.05, .62), (-.05, .70), (.02, .72)]
        cut = rl + .35
        for s in (-1, 1):
            u_in = ym + s * math.sqrt(max(.1, cut ** 2 - .8 ** 2))
            path = [(ym + s * half, ze + .25), (ym + s * 2.6, ze + (half - 2.6) * tan + .25)]
            path = path if s > 0 else path[::-1]
            F.mould(path[::-1] if s > 0 else path[::-1], prof, T.TRIM, .4) if False else None
            p0, p1 = (path if path[0][0] < path[1][0] else path[::-1])
            F.mould([p0, p1], prof, T.TRIM, .4)
            back = sorted((ym + s * half, ym + s * (cut + .1)))
            F.mould([(back[0], ze - .08), (back[1], ze - .08)], [(-.55, 0), (-.55, .10), (-.42, .16), (-.2, .45), (-.10, .62), (0, .66), (0, 0)], T.TRIM, .4)
        if side > 0:
            F.plate(rect(-.04, D + .04, 0, T.STONE), (), -.04, T.KEYSTONE, 1.0, "Coursed")
            for u, z in ((3.2, 12.6), (6.0, 9.6), (11.0, 7.4)):
                F.box(u, u + 2.4, -.06, 0, z, z + .10, T.TRIM, .5)
            F.box(2.0, 2.12, -.12, 0, .2, ze - .8, tone(T.CREAM, .93), .4)
        else:
            F.slab(rect(0, D, PL, PL + .55), (), -.04, 0, T.KEYSTONE, 1.0, "Coursed")
            F.slab(rect(D * .72, D * .72 + 1.6, PL + 1.0, PL + 3.4), (), -.05, 0, T.BRONZE, .5, "Enamel")
    ring_mould(x0, x1, y0, y1, ze - .74, cove(.56, .68), T.TRIM, .5, "sn")
    o = .72
    for y, up in ((y0 - o, (0, 1)), (y1 + o, (0, -1))):
        a_, b_ = ((x0 - o, y), (x1 + o, y)) if up[1] > 0 else ((x1 + o, y), (x0 - o, y))
        roof(a_, b_, up, ze, tan, lambda u: half + o)
        flat("Stucco", x0 - o, x1 + o, min(y, y + up[1] * o), max(y, y + up[1] * o), ze - .06, tone(T.TRIM, .9), .5, -1)
    capping((x0 - o, (y0 + y1) / 2, zr + .04), (x1 + o, (y0 + y1) / 2, zr + .04), .15)
    for x, s in ((x0 - o, -1), (x1 + o, 1)):                                # the verges
        for y, up in ((y0 - o, 1), (y1 + o, -1)):
            G.quad("Terracotta", [(x, y, ze - .07), (x, (y0 + y1) / 2, zr - .07), (x, (y0 + y1) / 2, zr + .05), (x, y, ze + .05)], X * s, tone(T.TILE, .7), 1.0)
            G.quad("Stucco", [(x, y, ze - .07), (x, (y0 + y1) / 2, zr - .07), (x - s * o, (y0 + y1) / 2, zr - .07), (x - s * o, y, ze - .07)], -Z, tone(T.TRIM, .9), .5)


def south_museum():
    x0, x1, y0, y1 = T.SOUTH
    ze, L, D = T.S_EAVE, x1 - x0, y1 - y0
    S, E, N, W = Wall((x0, y0), (0, -1)), Wall((x1, y0), (1, 0)), Wall((x1, y1), (0, 1)), Wall((x0, y1), (-1, 0))
    sq = [rect(u - .52, u + .52, 12.25, 13.55) for u in (12.9, 15.75, 18.6)]
    gr = [rect(u - .36, u + .36, 2.25, 3.05) for u in (25.8, 28.2, 30.6)]
    S.plate(rect(0, L, T.STONE, ze - .7), sq, 0, T.CREAM, .35)
    for u in (12.9, 15.75, 18.6):                                           # three blind windows
        S.rim(rect(u - .52, u + .52, 12.25, 13.55), 0, .18, T.CREAM, .35)
        S.plate(rect(u - .52, u + .52, 12.25, 13.55), (), .18, tone(T.CREAM, 1.0), .35)
        S.box(u - .60, u + .60, -.05, .02, 12.12, 12.25, T.TRIM, .4)
    S.plate(rect(-.04, L + .04, 0, T.STONE), gr, -.04, T.KEYSTONE, 1.0, "Coursed")
    for u in (25.8, 28.2, 30.6):
        grille(S.moved(-.04), u - .36, u + .36, 2.25, 3.05, 4)
    E.plate(rect(0, D, T.STONE, ze - .7), (), 0, T.CREAM, .35)
    E.plate(rect(-.04, D + .04, 0, T.STONE), (), -.04, T.KEYSTONE, 1.0, "Coursed")
    for F, L_ in ((S, L), (E, D)):
        G.quad("Coursed", [F.p(0, -.04, T.STONE), F.p(L_, -.04, T.STONE), F.p(L_, .01, T.STONE), F.p(0, .01, T.STONE)], Z, T.KEYSTONE, 0.0)
        for i in range(1, int(L_ / 4.7)):
            F.plate(rect(i * 4.7 - .008, i * 4.7 + .008, T.STONE, ze - .7), (), -.002, tone(T.CREAM, .78), .5, "Stucco", False)
        F.plate(rect(0, L_, 10.0, 10.016), (), -.002, tone(T.CREAM, .78), .5, "Stucco", False)
    dN = [arch(u, 1.3, PL + .001, PL + 2.6, 16) for u in (L - 4, L - 8, L - 12)]
    N.plate(rect(0, L, PL, ze - .7), dN, 0, T.WARM_WALL, .3)
    for u in (L - 4, L - 8, L - 12):
        fan_window(N, u, 1.3, PL + .02, PL + 2.6, .45, True, wall=T.WARM_WALL)
    W.plate(rect(0, D, PL, ze - .7), (), 0, T.WARM_WALL, .3)
    streaks(S, 0, L, ze - .76, 40, 33, .13, 3.0)
    streaks(E, 0, D, ze - .76, 36, 34, .18, 4.0)
    streaks(W, 0, D, ze - .76, 24, 35, .18, 2.6, T.WARM_WALL)
    # the medallion and the name, on the plaza side
    u, z = D - 21.5, PL + 7.2
    W.ring(u, z, [(.85, 0), (.85, .06), (1.0, .10), (1.12, .10), (1.18, .04), (1.18, 0)], 0, 2 * PI, 40, T.TRIM, .4)
    W.plate(disc(u, z, .86, 40), (), -.02, tone(T.TRIM, .94), .4)
    text(W, "H", D - 14.6 - .47 * 1.3, PL + 6.35, 1.3, -.05, (206, 52, 116), solid=.05, squeeze=.8, bold=.03)
    text(W, "M", D - 14.6 + .30 * 1.3, PL + 6.35, 1.3, -.05, (38, 150, 200), solid=.05, squeeze=.8, bold=.03)
    text(W, "HistoryMiami Museum", D - 13.7, PL + 6.75, .56, -.05, (38, 36, 36), align="LEFT", solid=.05)
    text(W, "South Building", D - 8.3, PL + 6.10, .42, -.05, (38, 36, 36), align="RIGHT", solid=.05, bold=.012)
    r = L - .55
    for i, (w, s) in enumerate((("MIAMI-DADE CULTURAL CENTER", .46), ("101 WEST FLAGLER STREET", .46))):
        text(S, w, r, 6.98 - i * .46, s, -.05, (104, 94, 84), align="RIGHT", solid=.04)
    text(S, "MAIN LIBRARY •", r, 6.02, .36, -.05, (104, 94, 84), align="RIGHT", solid=.04)
    text(S, "HISTORYMIAMI •", r, 5.68, .36, -.05, (104, 94, 84), align="RIGHT", solid=.04)
    ring_mould(x0, x1, y0, y1, ze - .74, cove(.56, .68), T.TRIM, .5)
    o = .72
    for (a, b, c, d) in ((x0 - o, x1 + o, y0 - o, y0), (x0 - o, x1 + o, y1, y1 + o), (x0 - o, x0, y0, y1), (x1, x1 + o, y0, y1)):
        flat("Stucco", a, b, c, d, ze - .06, tone(T.TRIM, .9), .5, -1)
    top = hip_roof(x0 - o, x1 + o, y0 - o, y1 + o, ze, .42, 9.9)
    box("Stucco", (127, 34.0, top - .44), (129.6, 35.2, top + .3), (176, 176, 170), .5, "xXyYZ")
    box("Stucco", (127, 27.5, top - .44), (127.9, 30.6, top + .5), (150, 150, 146), .5, "xXyYZ")


def square_post(x, y, z0, z1, w=.72, base=.5, colour=T.WARM_WALL):
    h = w / 2
    box("Stucco", (x - h, y - h, z0 + base), (x + h, y + h, z1), colour, .3, "xXyY")
    box("Coursed", (x - h - .035, y - h - .035, z0), (x + h + .035, y + h + .035, z0 + base), T.KEYSTONE, 0.0, "xXyYZ")


def loggia():
    """The low block between ramp and plaza, with the tiled L-shaped loggia on its plaza side."""
    x0, x1, y0, y1 = T.LOW
    zt, c = PL + 5.6, T.WARM_WALL
    box("Stucco", (x0, y0, 0), (x1, y1, zt), c, .35, "xXyY")
    flat("Stucco", x0 + .3, x1, y0 + .3, y1 - .3, zt - .35, (212, 208, 198), .6)
    for a, b, d, e in ((x0, x1, y0, y0 + .3), (x0, x1, y1 - .3, y1), (x0, x0 + .3, y0, y1)):
        box("Stucco", (a, d, zt - .35), (b, e, zt), c, .35, "xXyY")
        box("Stucco", (a - .05, d - .05, zt), (b + .05, e + .05, zt + .09), T.TRIM, .5, "xXyYzZ")
    box("Coursed", (x0 - .04, y0 - .04, 0), (x1, y1, 4.7), T.KEYSTONE, 1.0, "xy")
    box("Stucco", (103, 19, zt - .35), (104.6, 20.6, zt + .5), (176, 176, 172), .5, "xXyYZ")
    # the back wall: posters, a door, dark glass
    B = Wall((x1, y1), (0, 1))
    B.slab(rect(0, x1 - x0, PL, PL + .5), (), -.04, 0, T.KEYSTONE, 1.0, "Coursed")
    cols = [(70, 120, 150), (190, 120, 70), (90, 140, 96), (160, 70, 74), (210, 180, 110), (60, 74, 110)]
    for g0 in (5.2, 9.9):
        for i in range(4):
            u = g0 + i * .98
            B.slab(rect(u, u + .82, PL + 1.15, PL + 2.3), (), -.04, 0, (48, 44, 40), .5, "Enamel")
            B.plate(rect(u + .05, u + .77, PL + 1.20, PL + 2.25), (), -.043, jitter(tone(cols[(i + int(g0)) % 6], 1.15), .2), .5, "Enamel", False)
            B.plate(rect(u + .12, u + .7, PL + 1.27, PL + 1.5), (), -.045, (232, 228, 216), .5, "Enamel", False)
    B.slab(rect(15.2, 17.1, PL, PL + 2.4), (), -.05, 0, (214, 196, 160), .5, "Enamel")
    B.box(16.13, 16.17, -.055, 0, PL, PL + 2.4, (120, 106, 84), .5, "Enamel")
    # posts and beam; the wing turns north along the south museum
    yp, xp, ztop = 30.95, 111.65, PL + 2.95
    zb = PL + 3.55
    for x in (95.8, 101.08, 106.37):
        square_post(x, yp, PL, ztop)
    for y in (yp, 36.5):
        square_post(xp, y, PL, ztop, .86)
    square_post(115.7, 36.5, PL, ztop, .7)
    box("Stucco", (95.44, yp - .36, ztop), (xp + .43, yp + .36, zb), c, .3, "xXyYz")
    box("Stucco", (xp - .43, yp + .36, ztop), (xp + .43, 36.93, zb), c, .3, "xXyYz")
    box("Stucco", (xp + .43, 36.1, ztop), (x1, 36.93, zb), c, .3, "yYz")
    flat("Stucco", 95.44, x1, y1, yp, zb - .1, c, .3, -1)
    flat("Stucco", xp, x1, yp, 36.9, zb - .1, c, .3, -1)
    tan, o = .36, .28
    ye, xe = yp + .36 + o, xp + .43 - .86 - o
    ye2 = 36.93 + o
    run = ye - y1
    # main slope up to the block's wall; the wing up to the museum's
    corner = xe
    roof((x1, ye), (95.2, ye), (0, -1), zb + .04, tan, lambda u: run, start=lambda u: max(0.0, (x1 - corner) - u) if u < x1 - corner else 0.0, rows=True)
    rw = x1 - xe
    roof((xe, ye2), (xe, ye - .0), (1, 0), zb + .04, tan, lambda u: rw, rows=True)
    roof((xe, ye), (xe, ye - run), (1, 0), zb + .04, tan, lambda u: rw, start=lambda u: u, rows=True, caps=False)
    G.quad("Stucco", [(95.44, ye, zb), (95.44, y1, zb), (95.44, y1, zb + run * tan)], -X, c, .3)
    G.quad("Stucco", [(xe, ye2 - o, zb), (x1, ye2 - o, zb), (x1, ye2 - o, zb + rw * tan)], Y, c, .3)
    G.quad("Stucco", [(95.2, ye, zb - .03), (95.46, ye, zb - .03), (95.46, y1, zb - .03 + run * tan), (95.2, y1, zb - .03 + run * tan)], -Z, tone(T.TRIM, .85), .4)
    G.quad("Terracotta", [(95.2, ye, zb - .03), (95.2, y1, zb - .03 + run * tan), (95.2, y1, zb + .10 + run * tan), (95.2, ye, zb + .10)], -X, tone(T.TILE, .8), 1.0)
    tiled(95.0, x1, y1, 37.0)
    for x in (98.4, 103.7, 109.0):
        lantern(x, 28.7, zb - .1, .35)


def planter():
    """The raised lawn with its low stone wall and a bronze."""
    x0, x1, y0, y1 = 84.3, 94.9, 15.3, 25.6
    for a, b, c, d in ((x0, x1, y1 - .45, y1), (x0, x0 + .45, y0, y1 - .45), (x0, x1, y0, y0 + .4)):
        box("Coursed", (a, c, PL), (b, d, PL + .82), T.KEYSTONE, 1.0, "xXyY")
        box("Coursed", (a - .04, c - .04, PL + .82), (b + .04, d + .04, PL + .95), tone(T.KEYSTONE, 1.04), 0.0, "xXyYzZ")
    flat("Ground", x0 + .45, x1, y0 + .4, y1 - .45, PL + .78, (255, 255, 255), LAWN)
    rnd = np.random.RandomState(4)
    for s in range(5):
        shrub(x0 + 1.4 + s * .9, y0 + 1.5 + .5 * (s % 2), PL + .7, 1.4, .9, 260, 40 + s)
    x, y, z = 90.0, 21.0, PL + .78                                          # an abstract bronze on a plinth
    box("Coursed", (x - .7, y - .5, z), (x + .7, y + .5, z + .7), T.KEYSTONE, 0.0, "xXyYZ")
    a = np.linspace(0, 2 * PI, 40)
    tube("Bronze", np.stack([x + .75 * np.cos(a), y + .25 * np.sin(2 * a), z + 1.75 + .85 * np.sin(a)], 1), .16 + .05 * np.sin(a * 3), (150, 130, 104), .4, 12)


# --- The ramp on Flagler Street --------------------------------------------------------------------------------
def ramp():
    x0, x1, y0, y1 = T.RAMP
    c = T.WARM_WALL
    n = 5
    w = (x1 - T.RAMP_LEVEL) / n
    sec = [(x0, T.RAMP_LEVEL, 0)] + [(T.RAMP_LEVEL + i * w, T.RAMP_LEVEL + (i + 1) * w, i + 1) for i in range(n)]
    S = Wall((0, y0), (0, -1))
    N = Wall((0, y1), (0, 1))                                                  # u = -x
    tan, o = T.RAMP_TAN, .5
    th = .55
    xs = [T.RAMP_ARCH0 + k * T.RAMP_BAY for k in range(14)]
    for a, b, k in sec:
        e = T.RAMP_EAVE - k * T.RAMP_STEP
        sill, st = e - 2.90, e - 3.45
        mine = [x for x in xs if a < x < b]
        holes = [arch(x, .98, sill, sill + .92, 14) for x in mine]
        slots = [rect(x + s - .26, x + s + .26, 1.40, 3.55) for x in xs[:2] for s in (-.62, .52)] if k == 0 else []
        S.plate(rect(a, b, st, e), holes, 0, c, .3)
        S.plate(rect(a - (.03 if k == 0 else 0), b, 0, st), slots, -.03, T.KEYSTONE, 1.0, "Coursed")
        G.quad("Coursed", [S.p(a, -.03, st), S.p(b, -.03, st), S.p(b, .01, st), S.p(a, .01, st)], Z, T.KEYSTONE, 0.0)
        for h in slots:
            M = S.moved(-.03)
            M.rim(h, 0, .4, T.KEYSTONE, 1.0, kind="Coursed")
            (u0, z0), (u1, z1) = h.min(0), h.max(0)
            M.slab(h, [rect(u0 + .05, u1 - .05, z0 + .05, z1 - .05)], .25, .32, (40, 46, 42), .5, "Enamel")
            for i in range(22):
                z = z0 + .08 + (z1 - z0 - .16) * i / 21
                G.quad("Enamel", [M.p(u0 + .05, .26, z - .035), M.p(u1 - .05, .26, z - .035), M.p(u1 - .05, .34, z + .035), M.p(u0 + .05, .34, z + .035)], S.n + Z, (44, 52, 47), .5)
                G.quad("Enamel", [M.p(u0 + .05, .265, z - .042), M.p(u1 - .05, .265, z - .042), M.p(u1 - .05, .345, z + .028), M.p(u0 + .05, .345, z + .028)], -S.n - Z, (34, 40, 36), .5)
            M.plate(h, (), .39, (14, 14, 14), .7, "Enamel")
        for x in mine:
            h = arch(x, .98, sill, sill + .92, 14)
            S.rim(h, 0, th, c, .3)
            S.box(x - 1.12, x + 1.12, -.07, .1, sill - .13, sill, T.TRIM, .45)
        # the wall's inner face
        d = triangulate(rect(a, b, .1, e + .12), [arch(x, .98, sill, sill + .92, 14) for x in mine])
        P = np.stack([d[..., 0], np.full(d.shape[:2], y0 + th), d[..., 1]], -1)
        G.add("Stucco", P, np.tile(Y, (d.shape[0] * 3, 1)), c, .3)
        # the pool side: a parapet, square piers and a lintel; big openings
        zt = e + (y1 - y0) * tan - .15
        f0, f1 = T.ramp_floor(a), T.ramp_floor(b)
        op = []
        for x in mine:
            fl = T.ramp_floor(x)
            if k == 0 and x < 74:                                              # the way in from the plaza
                op.append(rect(-(x + 1.9), -(x - 1.9), PL + .001, PL + 3.2))
            else:
                op.append(rect(-(x + 1.95), -(x - 1.95), fl + .98, fl + 3.25))
        N.plate([(-b, 0), (-a, 0), (-a, zt), (-b, zt)], op, 0, c, .3)
        for h in op:
            N.rim(h, 0, .5, c, .3)
        d = triangulate([(-b, 0), (-a, 0), (-a, zt), (-b, zt)], op)
        P = np.stack([-d[..., 0], np.full(d.shape[:2], y1 - .5), d[..., 1]], -1)
        G.add("Stucco", P, np.tile(-Y, (d.shape[0] * 3, 1)), c, .3)
        # the soffit follows the roof
        G.quad("Stucco", [(a, y0 + th, e - .02 + th * tan - .16), (b, y0 + th, e - .02 + th * tan - .16), (b, y1 - .5, zt - .10), (a, y1 - .5, zt - .10)], -Z, tone(c, .95), .3)
        for x in mine:
            if x + T.RAMP_BAY / 2 < b - .4:
                q = x + T.RAMP_BAY / 2
                box("Stucco", (q - .2, y0 + th, e - .15), (q + .2, y1 - .5, e + .35), c, .3, "xXz")
        # the step in the gable between one roof and the next, and the roof
        ya, yb = y0 - o, y1 + .22
        roof((a - (.0 if k else .3), ya), (b + .16, ya), (0, 1), e + .02 - o * tan + .20, tan, lambda u: yb - ya, rows=True)
        z0r, z1r = e + .02 - o * tan + .20, e + .02 - o * tan + .20 + (yb - ya) * tan
        xb = b + .16
        G.quad("Terracotta", [(xb, ya, z0r - .10), (xb, yb, z1r - .10), (xb, yb, z1r + .07), (xb, ya, z0r + .07)], X, tone(T.TILE, .8), 1.0)
        G.quad("Stucco", [(b, ya, z0r - .10), (xb, ya, z0r - .10), (xb, yb, z1r - .10), (b, yb, z1r - .10)], -Z, tone(T.TRIM, .85), .4)
        capping((xb - .07, ya, z0r + .05), (xb - .07, yb, z1r + .05), .11)
        capping((a, yb, z1r + .03), (b, yb, z1r + .03), .12)
        G.quad("Stucco", [(a, yb, z1r - .02), (b, yb, z1r - .02), (b, y1, zt - .02), (a, y1, zt - .02)], (0, 1, -.6), c, .4)
        ez = e - T.RAMP_STEP if k < n else e - 3.0
        if k < n:
            G.quad("Stucco", [(b, y0, ez), (b, y1, ez + (y1 - y0) * tan), (b, y1, zt), (b, y0, e)], X, c, .35)
            G.quad("Stucco", [(b - .0, ya, z0r - .06), (b, y0, z0r - .06 + o * tan), (b, y0, e - .1)], X, c, .35)
            G.quad("Stucco", [(b - .12, y0 + th, ez - .3), (b - .12, y1 - .5, ez + (y1 - y0) * tan - .3), (b - .12, y1 - .5, zt + .2), (b - .12, y0 + th, e + .2)], -X, c, .35)
            G.quad("Stucco", [(b - .12, y0 + th, ez - .3), (b, y0 + th, ez - .3), (b, y1 - .5, ez + (y1 - y0) * tan - .3), (b - .12, y1 - .5, ez + (y1 - y0) * tan - .3)], -Z, c, .35)
            G.quad("Stucco", [(b, y0 + th, ez - .3), (b, y1 - .5, ez + (y1 - y0) * tan - .3), (b, y1 - .5, ez + (y1 - y0) * tan), (b, y0 + th, ez)], X, c, .35)
        flat("Stucco", a, b, ya, y0, e - .02, tone(c, .9), .4, -1)
        G.quad("Stucco", [(a, ya + .06, z0r - .07), (b, ya + .06, z0r - .07), (b, ya + .06, e - .02), (a, ya + .06, e - .02)], -Y, T.TRIM, .4)
        G.quad("Quarry", [(a, y0, f0), (b, y0, f1), (b, y1, f1), (a, y1, f0)], Z, (255, 255, 255), .5)
        if k == 0:
            rl = [(a + .2, PL), (b, PL)]
        for y in (y0 + th + .08, y1 - .58):                                     # handrails
            tube("Enamel", [(a, y, f0 + .9), (b, y, f1 + .9)], .022, T.BRONZE, .4, 6, False)
        for x in mine:
            lantern(x, (y0 + y1) / 2, e + .9, .35)
    # the west end, on the stair
    W = Wall((x0, y1), (-1, 0))
    D = y1 - y0
    e = T.RAMP_EAVE
    W.plate([(0, 5.6), (D, 5.6), (D, e), (0, e + D * tan)], (), 0, c, .3)
    W.plate(rect(0, D + .03, 0, 5.6), (), -.03, T.KEYSTONE, 1.0, "Coursed")
    G.quad("Stucco", [(x0 + .3, y0 + .1, PL), (x0 + .3, y1 - .1, PL), (x0 + .3, y1 - .1, e + D * tan - .1), (x0 + .3, y0 + .1, e)], X, c, .3)
    zv = e + .02 - .5 * tan + .20
    for zz, nn, kk in ((-.09, -Z, "Stucco"),):
        G.quad(kk, [(x0 - .3, y0 - .5, zv + zz), (x0 + .02, y0 - .5, zv + zz), (x0 + .02, y1 + .22, zv + zz + (D + .72) * tan), (x0 - .3, y1 + .22, zv + zz + (D + .72) * tan)], nn, tone(T.TRIM, .85), .4)
    G.quad("Terracotta", [(x0 - .3, y0 - .5, zv - .09), (x0 - .3, y1 + .22, zv - .09 + (D + .72) * tan), (x0 - .3, y1 + .22, zv + .06 + (D + .72) * tan), (x0 - .3, y0 - .5, zv + .06)], -X, tone(T.TILE, .8), 1.0)
    W.plate([(0, e + D * tan), (0, e + D * tan + .2), (D, e + .2), (D, e)], (), 0, c, .3)
    # the east end: an open gable over the entrance
    E = Wall((x1, y0), (1, 0))
    e = T.RAMP_EAVE - n * T.RAMP_STEP
    door = [(1.0, .10), (D - .75, .10), (D - .75, 3.75), (1.0, 3.75)]
    E.plate([(0, 1.35), (1.0, 1.35), (1.0, 3.75), (D - .75, 3.75), (D - .75, 1.35), (D, 1.35), (D, e + D * tan), (0, e)], (), 0, c, .3)
    for u0, u1 in ((0, 1.0), (D - .75, D)):
        E.plate(rect(u0, u1, 0, 1.35), (), -.03, T.KEYSTONE, 1.0, "Coursed")
        E.rim(rect(u0, u1, 0, 1.35), -.03, 0, T.KEYSTONE, 1.0, True, "Coursed")
    E.rim(door, 0, .6, c, .3, skip_bottom=True)
    IE = [(0, .02), (1.0, .02), (1.0, 3.75), (D - .75, 3.75), (D - .75, .02), (D, .02), (D, e + D * tan), (0, e)]
    q = triangulate(IE, [])
    G.add("Stucco", np.stack([np.full(q.shape[:2], x1 - .6), y0 + q[..., 0], q[..., 1]], -1), np.tile(-X, (q.shape[0] * 3, 1)), c, .3)
    text(E, "HISTORYMIAMI", 2.9, 4.45, .34, -.05, (60, 60, 64), solid=.03)
    text(E, "HM", .85, 4.35, .62, -.05, (60, 90, 130), solid=.03, squeeze=.78)
    # its lattice gate, folded open
    lattice((x1 + .05, y0 + 1.0), (x1 + 1.4, y0 + .35), .05, 2.2)
    lattice((x1 + .05, y1 - .8), (x1 + 1.5, y1 - .5), .05, 2.2)
    # the sign on the stone by the stair
    s = Wall((x0, y0), (0, -1))
    ink = (70, 62, 54)
    text(s, "METRO-DADE", .30, 3.42, .34, -.07, ink, align="LEFT", solid=.04, squeeze=.86)
    text(s, "CULTURAL CENTER", .30, 3.10, .34, -.07, ink, align="LEFT", solid=.04, squeeze=.62)
    text(s, "MIAMI-DADE PUBLIC LIBRARY", .30, 2.82, .17, -.07, ink, align="LEFT", solid=.03, squeeze=.72)
    text(s, "HISTORYMIAMI", .30, 2.62, .17, -.07, ink, align="LEFT", solid=.03, squeeze=.8)


def pool():
    """The court between ramp and plaza: dark water going down in ledges beside the ramp."""
    xa, xb, ya, yb = T.POOL_X, T.RAMP[1], T.RAMP[3], T.POOL_N + .5
    n = 6
    con = (186, 178, 164)
    ledge = [xa, 84.0, 94.5, 105.0, 115.5, 126.0, 136.5]
    for i in range(n):
        a, b = ledge[i], ledge[i + 1]
        z = PL - 1.15 - i * .56
        box("Enamel", (a, ya, z), (b, 12.4, z + .001), (22, 34, 34), .06, "Z")
        box("Stucco", (a, 12.4, 0), (b, yb, z + .22), con, .7, "yZ")
        box("Stucco", (b - .22, ya, z - .6), (b, 12.4, z + .10), con, .7, "xXZ")
        flat("Enamel", a, b - .3, 12.7, yb - .6, z + .235, (44, 54, 50), .10)
        G.quad("Enamel", [(b + .02, ya, z - .56), (b + .02, 12.4, z - .56), (b + .02, 12.4, z + .10), (b + .02, ya, z + .10)], X, (120, 134, 132), .15)
    z = PL - 1.15 - n * .56
    box("Stucco", (136.5, ya, 0), (xb, yb, z), con, .7, "xyZ")
    # its retaining walls: the plaza's edge, and the bridge from the stairhead
    box("Coursed", (xa - .3, ya, 0), (xa, yb, PL + .75), T.KEYSTONE, 1.0, "xXyY")
    box("Coursed", (xa - .34, ya, PL + .75), (xa + .04, yb, PL + .87), T.KEYSTONE, 0.0, "xXyYzZ")
    box("Coursed", (xa, yb - .4, 0), (84.3, yb, PL + .75), T.KEYSTONE, 1.0, "xXyY")
    box("Coursed", (xa, yb - .44, PL + .75), (84.3, yb + .04, PL + .87), T.KEYSTONE, 0.0, "xXyYzZ")
    # the low wall with its rail at the east end, on the lane
    box("Coursed", (xb, ya, 0), (xb + .4, yb, .75), T.KEYSTONE, 1.0, "xXyYZ")
    for y in np.arange(ya + .1, yb - .05, .125):
        tube("Enamel", [(xb + .2, y, .75), (xb + .2, y, 1.55)], .009, T.IRON, .5, 4, False)
    for q in (.85, 1.55):
        tube("Enamel", [(xb + .2, ya, q), (xb + .2, yb, q)], .018, T.IRON, .5, 5, False)


def stairs():
    x0, x1, y0, y1 = T.STAIR
    n, run, land = 29, .35, 1.4
    st, rise = (158, 152, 142), PL / 29
    y = y0
    for i in range(n):
        if i == 14:
            flat("Stucco", x0, x1, y, y + land, i * rise, st, .7)
            y += land
        c = jitter(st, .04)
        G.quad("Stucco", [(x0, y, i * rise), (x1, y, i * rise), (x1, y, (i + 1) * rise), (x0, y, (i + 1) * rise)], -Y, tone(c, .82), .7)
        flat("Stucco", x0, x1, y, y + run, (i + 1) * rise, c, .7)
        flat("Stucco", x0, x1, y + .02, y + .05, (i + 1) * rise + .002, tone(c, .72), .7, 1, False)
        y += run
    yl = y0 + 14 * run
    zl = 14 * rise
    br = (92, 76, 56)
    for x in (x0 + .32, x0 + 2.1, x0 + 3.9, x1 - .25):
        pts = [(x, y0 - .35, .9), (x, y0, .9), (x, yl, zl + .9), (x, yl + land, zl + .9), (x, y, PL + .9), (x, y + .4, PL + .9)]
        tube("Enamel", pts, .024, br, .4, 7, False)
        for i in range(9):
            q = y0 + (y - y0) * i / 8
            z = np.interp(q, [y0, yl, yl + land, y], [0, zl, zl, PL])
            tube("Enamel", [(x, q, z), (x, q, z + .9)], .018, br, .4, 6, False)
    # the lattice gates at the foot, one leaf open
    for a, b, ya, yb in ((x0 + .1, x0 + 1.5, y0 - .9, y0 - .8), (x0 + 1.55, x0 + 2.5, y0 - .8, y0 - .75), (x1 - 3.1, x1 - 1.6, y0 - .75, y0 - .8), (x1 - 1.55, x1 - .1, y0 - .8, y0 - .9)):
        lattice((a, ya), (b, yb), 0, 1.05, posts=1.5)


# --- The plaza ----------------------------------------------------------------------------------------------
def plaza():
    tiled(T.LW, T.POOL_X, T.STAIR[3], 15.3)
    tiled(T.STAIR[1], T.POOL_X, T.RAMP[3], T.STAIR[3])
    tiled(T.LW, 84.3, 15.3, 82.6)
    tiled(84.3, 95.0, 25.6, 82.6)
    tiled(95.0, T.SOUTH[0], 37.0, 62.0)
    G.quad("Coursed", [(T.STAIR[1] - .03, T.RAMP[3], 0), (T.STAIR[1] - .03, T.STAIR[3], 0), (T.STAIR[1] - .03, T.STAIR[3], PL + .9), (T.STAIR[1] - .03, T.RAMP[3], PL + .9)], -X, T.KEYSTONE, 1.0)
    box("Coursed", (T.STAIR[1] - .03, T.RAMP[3], PL), (T.STAIR[1] + .35, T.STAIR[3], PL + .9), T.KEYSTONE, 1.0, "XyYZ")
    for x, y in T.LAMPS:
        lamppost(x, y)
    for i, (x, y) in enumerate(((98.6, 34.3), (102.0, 35.2), (105.3, 33.8), (108.2, 35.6), (107.6, 39.0), (76.0, 67.6), (79.4, 67.0), (83.0, 67.9))):
        table(x, y, i * .7)
    for i, (x, y) in enumerate(((94.0, 32.6), (72.0, 19.2), (82.9, 19.0), (97.3, 60.7), (110.8, 60.7), (87.2, 69.0), (93.6, 27.2))):
        pot(x, y, .62, .62, 100 + i, 1.7, PL, 330)
    for x, y in ((68.4, 31), (68.4, 50), (93.6, 40)):
        lathe("Enamel", (x, y, PL), [(.29, 0), (.31, .06), (.31, .88), (.33, .92), (.28, .97), (.2, .97), (.19, .8)], (150, 40, 34), .5, 16)


def garden():
    """The court between the two museums, behind lattice gates on stone-balled piers."""
    x0, x1, y0, y1 = T.SOUTH[0], 148.0, T.SOUTH[3], T.NORTH[2]
    tiled(x0, x1, y0, y1, PL, (214, 196, 190))
    for i, y in enumerate((47.0, 51.2, 55.4, 59.6)):
        x = x0 - 1.2
        square_post(x, y, PL, PL + 2.05, .62, .35)
        box("Stucco", (x - .40, y - .40, PL + 2.05), (x + .40, y + .40, PL + 2.20), T.TRIM, .45, "xXyYzZ")
        lathe("Coursed", (x, y, PL + 2.2), [(.16, 0), (.12, .08), (.18, .12), (.27, .22), (.32, .38), (.27, .55), (.16, .66), (0, .70)], T.KEYSTONE, 0.0, 18)
        if i:
            lattice((x, y - 4.2 + .33), (x, y - 2.12), PL, 1.95) if i != 2 else lattice((x, y - 4.2 + .33), (x - 1.6, y - 3.3), PL, 1.95)
            lattice((x, y - 2.08), (x, y - .33), PL, 1.95) if i != 2 else lattice((x, y - .33), (x - 1.6, y - .9), PL, 1.95)
    for x in (122.5, 130.5, 138.5):                                                # stone benches and planted beds
        box("Coursed", (x, y0 + 4, PL), (x + 1.0, y1 - 3, PL + .55), T.KEYSTONE, 0.0, "xXyYZ")
        flat("Ground", x + .15, x + .85, y0 + 4.15, y1 - 3.15, PL + .56, (150, 122, 96), MULCH)
        for k in range(5):
            shrub(x + .5, y0 + 5 + k * 1.7, PL + .5, 1.1, .6, 150, 300 + int(x) + k)
    W = Wall((x1, y0), (1, 0))
    W.plate(rect(0, y1 - y0, 0, PL + 1.2), (), 0, T.CREAM, .35)
    W.plate(rect(0, y1 - y0, 0, T.STONE), (), -.03, T.KEYSTONE, 1.0, "Coursed")
    box("Stucco", (x1 - .35, y0, PL), (x1, y1, PL + 1.2), T.CREAM, .35, "xZ")


def pavilion():
    """The café pavilion: a tiled gable over red awnings."""
    x0, x1, y0, y1 = T.PAV
    c, ze = T.WARM_WALL, PL + 3.7
    S, E, W = Wall((x0, y0), (0, -1)), Wall((x1, y0), (1, 0)), Wall((x0, y1), (-1, 0))
    L, D = x1 - x0, y1 - y0
    posts = [0.0, 5.05, 10.1, L - .7]
    holes = [rect(a + .7, b, PL + .001, PL + 2.6) for a, b in zip(posts[:-1], posts[1:])]
    S.plate(rect(0, L, PL, ze), holes, 0, c, .3)
    tan = .42
    zr = ze + (D / 2 + .5) * tan
    e_open = rect(2.0, 5.2, PL + .001, PL + 2.6)
    for F, h in ((E, [e_open]), (W, [])):
        F.plate([(0, PL), (D, PL), (D, ze + .17), (D / 2, ze + D / 2 * tan + .17), (0, ze + .17)], h, 0, c, .3)
    E.rim(e_open, 0, .4, c, .3, skip_bottom=True)
    for h in holes:
        S.rim(h, 0, .5, c, .3, skip_bottom=True)
    for u in posts:
        S.slab(rect(u, u + .7, PL, PL + .42), (), -.035, 0, T.KEYSTONE, 0.0, "Coursed")
    NP = Wall((x1, y1), (0, 1))
    NP.plate(rect(0, L, PL, ze), (), 0, c, .35)
    NP.slab(rect(0, L, PL, PL + .42), (), -.035, 0, T.KEYSTONE, 0.0, "Coursed")
    I = Wall((x0, y0 + 3.0), (0, -1))
    I.plate(rect(0, L, PL, ze), (), 0, (120, 104, 84), .4)
    for u in (1.2, 6.4, 11.5):                                                      # the counters and roller shutters
        I.slab(rect(u, u + 3.4, PL + 1.05, PL + 2.5), (), -.05, 0, (92, 90, 86), .5, "Enamel")
        I.plate(rect(u + .1, u + 3.3, PL + 1.15, PL + 2.4), (), -.052, T.GLASS, lit_room(True), "Glass", False)
        I.box(u - .1, u + 3.5, -.45, 0, PL + .98, PL + 1.05, (150, 140, 126), .4, "Enamel")
    flat("Stucco", x0, x1, y0, y0 + 3, ze - .05, c, .3, -1)
    for x, s in ((x0 + .02, 1), (x1 - .02, -1)):
        G.quad("Stucco", [(x, y0 + .5, PL), (x, y0 + 3, PL), (x, y0 + 3, ze), (x, y0 + .5, ze)], X * s, c, .3)
    tiled(x0, x1, y0, y0 + 3)
    red = T.AWNING

    def awning(F, a, b, ztop, zlow, out):
        p = [F.p(a, 0, ztop), F.p(b, 0, ztop), F.p(b, -out, zlow), F.p(a, -out, zlow)]
        for s in (1, -1):
            G.quad("Fabric", [q + Z * .004 * s for q in p], (F.n * .4 + Z) * s, red, .8)
            v = [F.p(a, -out, zlow), F.p(b, -out, zlow), F.p(b, -out, zlow - .24), F.p(a, -out, zlow - .24)]
            G.quad("Fabric", [q + F.n * .004 * s for q in v], F.n * s, tone(red, .92), .8)
        for u in (a, b):
            for s in (1, -1):
                G.quad("Fabric", [F.p(u, 0, ztop) + F.t * .003 * s, F.p(u, -out, zlow) + F.t * .003 * s, F.p(u, -out, zlow - .24) + F.t * .003 * s, F.p(u, 0, ztop - .5) + F.t * .003 * s], F.t * s, tone(red, .95), .8)
    for a, b in zip(posts[:-1], posts[1:]):
        awning(S, a + .3, b + .4, PL + 2.95, PL + 2.35, 1.35)
    awning(E, 1.7, 5.5, PL + 2.95, PL + 2.35, 1.2)
    o = .5
    roof((x0 - .3, y0 - o), (x1 + .3, y0 - o), (0, 1), ze + .0, tan, lambda u: D / 2 + o, rows=True)
    roof((x1 + .3, y1 + o), (x0 - .3, y1 + o), (0, -1), ze + .0, tan, lambda u: D / 2 + o)
    capping((x0 - .3, (y0 + y1) / 2, zr + .04), (x1 + .3, (y0 + y1) / 2, zr + .04))
    for x, s in ((x0 - .3, -1), (x1 + .3, 1)):
        for y in (y0 - o, y1 + o):
            G.quad("Terracotta", [(x, y, ze - .08), (x, (y0 + y1) / 2, zr - .08), (x, (y0 + y1) / 2, zr + .06), (x, y, ze + .06)], X * s, tone(T.TILE, .8), 1.0)
            xi, ym = x - s * .32, (y0 + y1) / 2
            G.quad("Stucco", [(x, y, ze - .08), (xi, y, ze - .08), (xi, ym, zr - .08), (x, ym, zr - .08)], -Z, tone(T.TRIM, .85), .4)
    flat("Stucco", x0 - .3, x1 + .3, y0 - o, y0, ze - .04, c, .3, -1)
    flat("Stucco", x0 - .3, x1 + .3, y1, y1 + o, ze - .04, c, .3, -1)


# --- NW 1st Street ----------------------------------------------------------------------------------------------
def north_ramp():
    x0, x1, y0, y1 = T.NLOG
    c, th = T.WARM_WALL, .38
    N = Wall((0, y1), (0, 1))                                                           # u = -x
    # floor levels: three flights up from the street, going west
    prof = [(x1, .12), (113.8, .12), (111.2, 1.60), (108.4, 1.60), (105.7, 3.08), (103.0, 3.08), (100.3, PL), (x0, PL)]
    floor = lambda x: float(np.interp(x, [p[0] for p in prof[::-1]], [p[1] for p in prof[::-1]]))
    for (xa, za), (xb, zb) in zip(prof[:-1], prof[1:]):
        if za == zb:
            tiled(xb, xa, y0, y1, za)
        else:
            k = 9
            for i in range(k):
                q0, q1 = xa + (xb - xa) * i / k, xa + (xb - xa) * (i + 1) / k
                z = za + (zb - za) * (i + 1) / k
                box("Stucco", (q1, y0, z - .17), (q0, y1, z), (162, 154, 142), .7, "XZ")
    roofs = [(111.1, x1, 5.55), (105.55, 111.1, 6.55), (x0, 105.55, 7.75)]
    posts = [122.4, 116.45, 113.87, 111.1, 108.3, 105.55, 102.87, 100.33, 97.3, 94.8, 91.9, 89.05, 86.2]
    wids = [.3, .9, .32, .33, .3, .33, .3, .33, .55, .4, .4, .4, .4]
    sill = lambda x: floor(x) + (.95 if x < 100 else 1.02)
    outline = [(-x1, 0)]
    for a, b, zt in roofs[:]:
        pass
    # the street wall below its openings, following the stairs
    line = [(116.0, 0), (116.0, 1.14), (113.8, 1.14), (111.2, 2.62), (108.4, 2.62), (105.7, 4.10), (103.0, 4.10), (100.3, 5.55), (x0, 5.55), (x0, 0)]
    slots = [rect(-x - .11, -x + .11, 1.30, 3.35) for x in np.arange(92.55, 96.4, .53)]
    lower = [(-x, z) for x, z in line]
    N.plate(lower, slots, 0, c, .35)
    for h in slots:
        N.rim(h, 0, .35, c, .35)
        N.plate(h, (), .35, (22, 21, 20), .8, "Enamel")
    pl = [(-x, z) for x, z in line[1:9]]
    for a, b in zip(pl[:-1], pl[1:]):                                                   # its weathered coping
        A, B = np.array(a), np.array(b)
        P = [N.p(A[0], -.04, A[1]), N.p(B[0], -.04, B[1]), N.p(B[0], th + .04, B[1]), N.p(A[0], th + .04, A[1])]
        G.quad("Stucco", P, Z, tone(T.TRIM, .72), .9)
        N.plate([(A[0], A[1] - .09), (B[0], B[1] - .09), (B[0], B[1]), (A[0], A[1])], (), -.04, tone(T.TRIM, .8), .8)
        d = np.array([[A[0], .0], [B[0], .0], [B[0], B[1]], [A[0], A[1]]])
        G.quad("Stucco", [(-q[0], y1 - th, q[1]) for q in d], -Y, c, .3)
    N.slab(rect(-116.0, -x0, 0, .52), (), -.05, 0, T.KEYSTONE, 1.0, "Coursed")
    # the piers
    for x, w in zip(posts, wids):
        zt = next(z for a, b, z in roofs if a - .01 <= x <= b + .01) - .45
        zb = 0 if x > 116 else sill(x) - .1 if x > 100 else 5.5
        box("Stucco", (x - w / 2, y1 - th, zb), (x + w / 2, y1, zt), c, .3, "xXyY")
    # west of the open bays: the blind, recessed ones
    zt = 7.75 - .45
    bl = [rect(-(a + 2.45), -a, 5.62, 7.0) for a in (68.2, 71.15, 74.1, 77.05, 80.0, 82.95)]
    N.plate(rect(-86.0, -x0, 5.55, zt), bl, 0, c, .35)
    for h in bl:
        N.rim(h, 0, .3, c, .35)
        N.plate(h, (), .3, tone(c, .97), .35)
    # lintels, the roofs and the gable steps
    for i, (a, b, zt) in enumerate(roofs):
        N.slab(rect(-b, -a, zt - .45, zt), (), 0, th, c, .3)
        G.quad("Stucco", [(a, y1 - th, zt - .45), (b, y1 - th, zt - .45), (b, y1 - th, zt), (a, y1 - th, zt)], -Y, c, .3)
        tan, o = .30, .34
        roof((b + .14, y1 + o), (a, y1 + o), (0, -1), zt + .02, tan, lambda u: y1 + o - y0, rows=True)
        flat("Stucco", a, b, y1, y1 + o, zt - .02, tone(c, .9), .4, -1)
        zr = zt + .02 + (y1 + o - y0) * tan
        G.quad("Stucco", [(a, y0, zt + 1.0), (b, y0, zt + 1.0), (b, y1 - th, zt - .02), (a, y1 - th, zt - .02)], -Z, tone(c, .95), .3)
        G.quad("Stucco", [(b, y1, zt - 1.2 if i < 2 else zt - 1.3), (b, y1, zt), (b, y0, zr), (b, y0, zt - 1.2)], X, c, .35)
        G.quad("Terracotta", [(b + .14, y1 + o, zt - .08), (b + .14, y0, zr - .08), (b + .14, y0, zr + .07), (b + .14, y1 + o, zt + .07)], X, tone(T.TILE, .8), 1.0)
        capping((b + .08, y1 + o, zt + .06), (b + .08, y0, zr + .06), .11)
        capping((a, y0, zr + .03), (b, y0, zr + .03), .12)
        G.quad("Stucco", [(a, y0 - .02, zt + 1.01), (b + .14, y0 - .02, zt + 1.01), (b + .14, y0 - .02, zr + .06), (a, y0 - .02, zr + .06)], -Y, c, .35)
        G.quad("Stucco", [(b, y1 + o, zt - .08), (b + .14, y1 + o, zt - .08), (b + .14, y0, zr - .08), (b, y0, zr - .08)], -Z, tone(T.TRIM, .85), .4)
        for q in np.arange(a + 2.7, b - .5, 2.75):
            box("Stucco", (q - .15, y0, zt - .5), (q + .15, y1 - th, zt - .1), c, .3, "xXyz")
    # the keystone wall inside, with the name and a door; the entrance's side wall
    K = Wall((0, y0), (0, 1))
    K.plate(rect(-x1, -100.0, 0, 5.3), (), -.02, T.KEYSTONE, 1.0, "Coursed")
    K.plate(rect(-100.0, -95.4, PL, 7.9), (), -.02, c, .3)
    K.plate(rect(-x1, -95.4, 5.3, 8.6), (), -.015, c, .3)
    box("Stucco", (95.4, T.NORTH[3], PL), (x1, y0, 8.6), c, .35, "xXZ")                # the gap behind it, by the museum
    K.slab(rect(-118.9, -117.7, .12, 2.5), (), -.06, 0, (46, 42, 38), .5, "Enamel")
    ink = (54, 48, 42)
    text(K, "METRO-DADE", -115.75, 2.72, .27, -.07, ink, align="LEFT", solid=.04)
    text(K, "CULTURAL CENTER", -115.75, 2.46, .27, -.07, ink, align="LEFT", solid=.04)
    text(K, "HISTORYMIAMI", -115.75, 2.24, .16, -.07, ink, align="LEFT", solid=.03)
    E = Wall((x1, y0), (1, 0))
    eo = rect(.9, 2.35, 1.2, 2.45)
    E.plate(rect(0, y1 - y0, 0, 5.55), [eo], 0, c, .35)
    E.rim(eo, 0, .3, c, .3)
    E.plate(eo, (), .3, T.KEYSTONE, 1.0, "Coursed")
    q = triangulate([(0, 0), (y1 - y0, 0), (y1 - y0, 5.6), (0, 6.6)], [eo])
    G.add("Stucco", np.stack([np.full(q.shape[:2], x1 - .32), y0 + q[..., 0], q[..., 1]], -1), np.tile(-X, (q.shape[0] * 3, 1)), c, .35)
    G.quad("Coursed", [(x1 - .31, y0 + .9, 1.2), (x1 - .31, y0 + 2.35, 1.2), (x1 - .31, y0 + 2.35, 2.45), (x1 - .31, y0 + .9, 2.45)], -X, T.KEYSTONE, 1.0)
    G.quad("Stucco", [(x0, y1 - .32, PL), (86.0, y1 - .32, PL), (86.0, y1 - .32, 7.35), (x0, y1 - .32, 7.35)], -Y, c, .35)
    for a, b, zt in roofs[1:]:
        G.quad("Stucco", [(b - .12, y1, zt - 1.2), (b - .12, y1, zt), (b - .12, y0, zt + (y1 - y0) * .30), (b - .12, y0, zt - 1.2)], -X, c, .35)
        flat("Stucco", b - .12, b, y0, y1, zt - 1.2, c, .35, -1)
    G.quad("Stucco", [(x0 + .02, y0, PL), (x0 + .02, y1, PL), (x0 + .02, y1, 7.7), (x0 + .02, y0, 8.6)], X, c, .35)
    # the yellow conduit along it, as it is today
    yel = (206, 180, 70)
    runs = [(-x1 + .1, 5.0), (-111.35, 5.0), (-111.35, 6.05), (-105.8, 6.05), (-105.8, 4.55), (-84.0, 4.55)]
    tube("Enamel", [N.p(u, -.05, z) for u, z in runs[:2]], .028, yel, .5, 6, False)
    for p, q in zip(runs[1:-1], runs[2:]):
        tube("Enamel", [N.p(p[0], -.05, p[1]), N.p(q[0], -.05, q[1])], .028, yel, .5, 6, False)
    # west again: the plain wall under the bridge, a steel door, a louvred window, the parapet going down
    xs = 50.2
    door, lou = rect(-65.9, -64.0, .05, 2.9), rect(-58.6, -57.2, .95, 2.75)
    par = [(-x0, 0), (-xs, 0), (-xs, 1.05), (-61.0, PL + 1.0), (-x0, PL + 1.0)]
    N.plate(par, [door, lou], 0, c, .4)
    N.slab(rect(-64.0, -xs, 0, .45), (), -.05, 0, T.KEYSTONE, 1.0, "Coursed")
    N.rim(door, 0, .3, c, .4, skip_bottom=True)
    N.plate(door, (), .3, (60, 54, 48), .5, "Enamel")
    N.box(-64.98, -64.93, .285, .3, .05, 2.3, (34, 30, 28), .5, "Enamel")
    N.rim(lou, 0, .3, c, .4)
    for D_, z0, z1 in ((door, 2.35, 2.85), (lou, 1.0, 2.7)):
        for z in np.arange(z0, z1, .085):
            u0, u1 = D_.min(0)[0] + .05, D_.max(0)[0] - .05
            G.quad("Enamel", [N.p(u0, .20, z), N.p(u1, .20, z), N.p(u1, .29, z + .07), N.p(u0, .29, z + .07)], N.n + Z, (84, 78, 70), .5)
    N.plate(lou, (), .3, (18, 18, 18), .7, "Enamel")
    P = [(-x, z) for x, z in ((x0, PL + 1.0), (61.0, PL + 1.0), (xs, 1.05))]
    for (a, za), (b, zb) in zip(P[:-1], P[1:]):
        G.quad("Stucco", [N.p(a, -.05, za), N.p(b, -.05, zb), N.p(b, .35, zb), N.p(a, .35, za)], Z, tone(T.TRIM, .76), .9)
        G.quad("Stucco", [(-a, y1 - .3, 0), (-b, y1 - .3, 0), (-b, y1 - .3, zb), (-a, y1 - .3, za)], -Y, c, .3)
    N.slab(rect(-59.9, -59.4, 1.6, 2.0), (), -.06, 0, (190, 40, 36), .5, "Enamel")
    # the second stair, up the library's north wall
    for i in range(29):
        x = xs + .9 + i * .345
        z = (i + 1) * PL / 29
        box("Stucco", (x, T.LD, z - .16), (x + .35, y1 - .3, z), jitter((158, 150, 138), .04), .7, "xZ")
    tiled(xs + .9 + 29 * .345, x0, T.LD, y1 - .3)
    for y in (T.LD + .2, y1 - .5):
        tube("Enamel", [(xs + .7, y, .9), (xs + 10.9, y, PL + .9), (x0, y, PL + .9)], .023, (92, 76, 56), .4, 6, False)


def bridges():
    c = T.WARM_WALL
    # over NW 1st Street: a plain box girder with a parapet
    x0, x1 = 62.3, 67.0
    y0, y1 = 85.9, 106.5
    box("Stucco", (x0, y0, 4.05), (x1, y1, PL + 1.05), c, .4, "xX")
    G.quad("Stucco", [(x0, y0, 4.05), (x0 + .7, y0, 3.55), (x0 + .7, y1, 3.55), (x0, y1, 4.05)], (-.5, 0, -1), c, .5)
    G.quad("Stucco", [(x1, y0, 4.05), (x1 - .7, y0, 3.55), (x1 - .7, y1, 3.55), (x1, y1, 4.05)], (.5, 0, -1), c, .5)
    flat("Stucco", x0 + .7, x1 - .7, y0, y1, 3.55, c, .5, -1)
    box("Stucco", (x0 + .8, y0, 3.05), (x1 - .8, y0 + 1.5, 3.55), c, .5, "xXYz")
    for a, b in ((x0, x0 + .25), (x1 - .25, x1)):
        box("Stucco", (a, y0, PL), (b, y1, PL + 1.05), c, .4, "xXZ")
    tiled(x0, x1, 82.6, y1)
    box("Stucco", (x0 - .3, y1, 0), (x1 + .3, y1 + .9, PL + 1.05), c, .45, "xXyYZ")
    # over NW 2nd Avenue, from the library's corner: a girder and a ribbed vault, glazed at the sides
    y0, y1, xw = 1.7, 6.1, -20.5
    zf, zt = PL - .55, PL + 2.05
    S, N = Wall((xw, y0), (0, -1)), Wall((0, y1), (0, 1))
    L = -xw
    notch = [(L * f - 1.6, L * f + 1.6) for f in (.36, .72)]
    for F, mir in ((S, False), (N, True)):
        out = [(0, zf + .15), (L, zf + .15), (L, zt)]
        for a, b in (sorted([(L - b, L - a) for a, b in notch]) if mir else notch)[::-1]:
            out += [(b, zt), (b, zt - .95), (a, zt - .95), (a, zt)]
        out += [(0, zt)]
        F.plate(out, (), 0, c, .4)
        for a, b in (sorted([(L - b, L - a) for a, b in notch]) if mir else notch):
            F.rim([(a, zt - .95), (b, zt - .95), (b, zt), (a, zt)], 0, .2, c, .4)
        pan = [(i * L / 26, (i + 1) * L / 26) for i in range(26)]
        for a, b in pan:                                                    # the ribbon of glass
            F.plate(rect(a, b, zt - .95, zt + .85), (), .16, jitter((92, 104, 108), .08), lit_room(True), "Glass", False)
            F.box(a - .03, a + .03, .06, .16, zt - .95, zt + .85, (64, 62, 60), .5, "Enamel")
        for z in (zt + .02, zt + .42, zt + .82):
            F.box(0, L, .06, .16, z - .025, z + .025, (64, 62, 60), .5, "Enamel")
    flat("Stucco", xw, 0, y0, y1, zf + .15, c, .5, -1)
    for a, b, d in ((-3.2, 0, .5),):
        box("Stucco", (a, y0 + .3, zf - d), (b, y1 - .3, zf + .15), c, .5, "xXyYz")
    tiled(xw, 0, y0, y1, PL)
    a = np.linspace(0, PI, 15)
    m, r = (y0 + y1) / 2, (y1 - y0) / 2 + .06
    metal = (128, 130, 128)
    for i in range(18):
        xa, xb = xw + L * i / 18, xw + L * (i + 1) / 18
        cc = jitter(metal, .05)
        P = [[(x, m - r * math.cos(t), zt + .85 + r * .82 * math.sin(t)) for t in a] for x in (xa, xb)]
        Nn = [[(0, -math.cos(t), math.sin(t)) for t in a]] * 2
        G.grid("Enamel", P, Nn, cc, .5)
        tube("Enamel", [(xa, m - (r + .02) * math.cos(t), zt + .85 + (r + .02) * .82 * math.sin(t)) for t in a], .035, tone(metal, .85), .5, 5, False)
    G.quad("Stucco", [(xw, m - r * math.cos(t), zt + .85 + r * .8 * math.sin(t)) for t in a], -X, c, .4)
    box("Stucco", (xw - .9, y0 - .4, 0), (xw, y1 + .4, zt + 3.0), c, .45, "xXyYZ")
    text(S, "101 W. FLAGLER ST.", L * .55, zf + .75, .38, -.05, (52, 48, 44), solid=.035, bold=.02)
    S.slab(rect(L * .55 - 1.9, L * .55 + 1.9, zf + .62, zf + 1.12), (), -.012, 0, (206, 200, 188), .5, "Enamel")


# --- The sidewalks ------------------------------------------------------------------------------------------------------
def paving(x0, x1, y0, y1, size=1.55, colour=(190, 185, 174)):
    """Broom-finished concrete, cast in slabs of slightly different ages."""
    nx, ny = max(1, round((x1 - x0) / size)), max(1, round((y1 - y0) / size))
    flat("Stucco", x0, x1, y0, y1, .010, tone(colour, .62), .7, 1, False)
    j = .007
    for i in range(nx):
        for k in range(ny):
            a, b = x0 + (x1 - x0) * i / nx + j, x0 + (x1 - x0) * (i + 1) / nx - j
            c, d = y0 + (y1 - y0) * k / ny + j, y0 + (y1 - y0) * (k + 1) / ny - j
            flat("Stucco", a, b, c, d, .018, jitter(colour, .018), .6, 1, False)


def sidewalks():
    s, w, n = T.CURB_S, T.CURB_W, T.CURB_N
    cs, cw = s + .18, w + .18
    paving(cw, T.LW, cs, -.0)
    paving(T.LW, 151.6, cs, 2.0)
    paving(cw, 0, 0, n - .18)
    paving(0, T.NLOG[0], T.LD if False else 86.0, n - .18)
    paving(0, 50.4, T.LD, 86.0)
    paving(T.NLOG[0], 151.6, 86.0, n - .18)
    paving(T.NLOG[1], 151.6, T.NORTH[3], 86.0)
    paving(148.6, 151.6, 2.0, T.NORTH[3])
    paving(T.RAMP[1] + .4, 148.6, 2.0, 15.3)
    g = (188, 182, 170)
    for a, b, c, d in ((w, 151.6, s, cs), (w, cw, s, n), (w, 151.6, n - .18, n)):
        box("Stucco", (a, c, -.14), (b, d, .022), g, .7, "xXyYZ")
    # two staggered rows of royal palms on Flagler Street
    k = 0
    for i in range(12):
        x = 72.0 + i * 5.45
        palm(x, -1.9 - .9, 9.3 + 1.3 * math.sin(i * 2.3), 17, 500 + k)
        bed(x, -2.8, 1.45, 1.05)
        k += 1
        if i < 11:
            palm(x + 2.7, -6.7, 9.9 + 1.3 * math.cos(i * 1.7), 17, 600 + k)
            bed(x + 2.7, -6.7, 1.6, 1.15)
    for i in range(12):
        pot(74.6 + i * 5.45, .75, .74, .62, 700 + i, 2.3, 0, 560)
    for i, (x, y) in enumerate(((136.2, -4.4), (137.7, -4.1), (139.2, -4.2), (140.8, -4.0))):
        pot(x, y, .58, 1.05, 760 + i, 2.7, 0, 760)
    for i, (x, y, k) in enumerate(T.TREES):                               # their leaves are the game's own (T.props)
        bed(x, y, .95, .95)
        for path, rad in T.street_tree(i)[0]:
            tube("Enamel", path, rad, jitter((116, 104, 90), .06), .95, 9 if rad[0] > .09 else 5)
    for x, y in ((70.2, .7), (76.0, -.9), (60.4, -7.6), (145.6, -2.2), (143.8, 88.6), (3.0, -7.4)):
        bin_(x, y)
    for x, a in ((31.0, (0, -1)), (75.4, (0, -1)), (100.6, (0, -1)), (133.0, (0, -1))):
        streetlight(x, -9.4, a)
    for x in (24.0, 60.0, 98.6, 140.0):
        streetlight(x, 89.9, (0, 1))
    # the bikes' docks on NW 1st Street
    blue = (34, 76, 160)
    for i in range(15):
        x = 112.9 - i * .72
        box("Enamel", (x - .10, 87.0, 0), (x + .10, 87.35, .86), (88, 92, 98), .5)
        box("Enamel", (x - .11, 86.98, .86), (x + .11, 87.37, .98), blue, .4)
        if i in (0, 1, 3, 6, 11, 12, 14):
            bike(x, 87.95, blue)
    box("Enamel", (107.25, 87.0, 0), (107.75, 87.35, 2.1), (222, 226, 230), .4)
    box("Enamel", (107.23, 87.35, 1.0), (107.77, 87.37, 1.7), blue, .4)
    # wayfinding
    tube("Enamel", [(136.6, -5.2, 0), (136.6, -5.2, 2.5)], .05, (150, 154, 156), .4, 8)
    F = Wall((136.6 - .5, -5.26), (0, -1))
    F.slab(rect(0, 1.0, 2.0, 3.25), (), -.03, .03, (150, 160, 166), .5, "Enamel")
    F.plate(rect(0, 1.0, 3.12, 3.25), (), -.032, (196, 80, 96), .5, "Enamel", False)
    text(F, "HistoryMiami", .08, 2.82, .16, -.034, (240, 242, 244), align="LEFT")
    text(F, "Main Library", .08, 2.52, .16, -.034, (240, 242, 244), align="LEFT")


def bike(x, y, blue):
    dark = (28, 28, 30)
    a = np.linspace(0, 2 * PI, 21)
    for dy in (-.52, .52):
        tube("Enamel", np.stack([a * 0 + x, y + dy + .31 * np.cos(a), .33 + .31 * np.sin(a)], 1), .022, dark, .7, 5, False)
        for k in range(8):
            t = k * PI / 8
            tube("Enamel", [(x, y + dy - .30 * math.cos(t), .33 - .30 * math.sin(t)), (x, y + dy + .30 * math.cos(t), .33 + .30 * math.sin(t))], .003, (170, 172, 174), .4, 3, False)
    for p in ([(x, y - .52, .33), (x, y - .40, .98)], [(x, y - .44, .78), (x, y - .05, .36), (x, y + .14, .84)], [(x, y + .52, .33), (x, y + .02, .36)], [(x, y + .52, .33), (x, y + .12, .70)]):
        tube("Enamel", p, .026, blue, .35, 6, False)
    tube("Enamel", [(x - .28, y - .30, 1.04), (x, y - .40, 1.0), (x + .28, y - .30, 1.04)], .014, dark, .5, 5, False)
    box("Enamel", (x - .10, y + .04, .86), (x + .10, y + .30, .92), dark, .7, occ=False)
    box("Enamel", (x - .16, y - .78, .72), (x + .16, y - .50, .94), dark, .6, "xXyYz", False)


def base():
    """What is under the plaza's edges, so that nothing shows through."""
    box("Coursed", (T.LW, 81.0, 0), (T.LW + .1, 82.6, PL), T.KEYSTONE, 1.0, "X")


# --- The whole ----------------------------------------------------------------------------------------------------------------
PARTS = (library, north_museum, south_museum, loggia, planter, ramp, pool, stairs, plaza, garden, pavilion, north_ramp, bridges, sidewalks, base)


def model():
    for part in PARTS:
        before, t0 = count(), time.time()
        part()
        print("PART %-14s %7d  %.1f s" % (part.__name__, count() - before, time.time() - t0))


def count():
    return sum(len(p[0]) // 3 for v in G.d.values() for p in v)


# --- The baked shadow and the weathering ------------------------------------------------------------------------------------------
REACH = 1.6
RAYS = []
for k in range(16):
    z = math.sqrt(1 - (k + .5) / 16)
    RAYS.append((math.sqrt(1 - z * z) * math.cos(k * 2.39996), math.sqrt(1 - z * z) * math.sin(k * 2.39996), z))


def cells(P, N, size):
    """Points that share a cell and a facing are worked out once: (the first of each, which one each uses)."""
    q = np.concatenate([np.round(P / size), np.round(N * 3)], 1).astype(np.int64)
    key = np.zeros(len(q), np.int64)
    for i, m in enumerate((1 << 14, 1 << 14, 1 << 12, 8, 8, 8)):
        key = key * m + (q[:, i] + m // 2) % m
    _, first, index = np.unique(key, return_index=True, return_inverse=True)
    return first, index.reshape(-1)


def openness(P, N, bvh):
    """0..1 per corner: how much of the sky round each point is open within REACH."""
    first, index = cells(P, N, .025)
    value = np.ones(len(first))
    cast = bvh.ray_cast
    for n, row in enumerate(np.concatenate([P[first], N[first]], 1)):
        p, normal = Vector(row[:3]), Vector(row[3:]).normalized()
        t = normal.orthogonal().normalized()
        b = normal.cross(t)
        origin = p + normal * .008
        hit = 0.0
        for x, y, z in RAYS:
            where = cast(origin, t * x + b * y + normal * z, REACH)
            if where[0] is not None:
                hit += 1 - (where[3] / REACH) ** 2
        value[n] = 1 - hit / len(RAYS)
    return value[index]


def refine(P, N, C, U, longest_ok):
    """Splits triangles' longest edges until all are under longest_ok."""
    out = [[], [], [], []]
    P, N, C, U = P.reshape(-1, 3, 3), N.reshape(-1, 3, 3), C.reshape(-1, 3, 4), U.reshape(-1, 3, 2)
    while len(P):
        L = np.linalg.norm(P - np.roll(P, -1, 1), axis=2)
        i, big = L.argmax(1), L.max(1) > longest_ok
        for o, a in zip(out, (P, N, C, U)):
            o.append(a[~big].reshape(-1, a.shape[2]))
        if not big.any():
            break
        P, N, C, U, i = P[big], N[big], C[big], U[big], i[big]
        r = np.arange(len(P))
        j, k = (i + 1) % 3, (i + 2) % 3
        new = []
        for a in (P, N, C, U):
            m = (a[r, i] + a[r, j]) / 2
            new.append(np.concatenate([np.stack([a[r, i], m, a[r, k]], 1), np.stack([m, a[r, j], a[r, k]], 1)]))
        P, N, C, U = new
    return [np.concatenate(o) for o in out]

def weather(P, N, bvh, stone):
    """The walls' colour by place: broad patches, rain streaks and mildew under the ledges, heavier on
    the shaded north and west, grime on tops and at the foot."""
    first, index = cells(P, N, .08)
    out = np.ones((len(first), 3))
    up = Vector((0, 0, 1))
    for n, row in enumerate(np.concatenate([P[first], N[first]], 1)):
        x, y, z, nx, ny, nz = row
        v = Vector((x * .23, y * .23, z * .3))
        f = 1 + .045 * noise.noise(v) + .035 * noise.noise(v * 3.7)
        c = np.array([f, f, f])
        warm = .5 + .5 * noise.noise(Vector((x * .13 + 9, y * .13, z * .2)))
        c *= (1, 1 - .014 * warm, 1 - .045 * warm)
        shade = 1.0 if ny > .5 or nx < -.5 else .55
        if nz > .35 and not stone:
            g = .14 + .12 * noise.noise(v * 6)
            c *= (1 - g, 1 - g * 1.03, 1 - g * 1.08)
        elif abs(nz) < .5:
            along = x * abs(ny) + y * abs(nx)
            hit = bvh.ray_cast(Vector((x, y, z)) + Vector((nx, ny, nz)) * .03, up, 4.0)
            if hit[0] is not None and hit[3] > .02 and z > 5.2:
                s = (1 - hit[3] / 4.0) * max(0, .42 + 1.1 * noise.noise(Vector((along * 1.9, 3.1, z * .08))) - .2)
                s *= shade
                c *= (1 - .22 * s, 1 - .22 * s, 1 - .24 * s)
            # mildew in drifting horizontal smears, as on the north and west walls today
            m = noise.noise(Vector((along * .22, z * .75, 5.0))) + .55 * noise.noise(Vector((along * .8, z * 2.4, 1.0)))
            m = max(0, m - .22) * shade
            c *= (1 - .20 * m, 1 - .19 * m, 1 - .18 * m)
        foot = z - (T.PLAZA if 62.5 < x < 148 and 8.2 < y < 82.5 else 0)
        if abs(nz) < .5 and -.05 < foot < 1.4:
            g = (1 - max(foot, 0) / 1.4) * (.15 + .12 * noise.noise(Vector((x * 1.1, y * 1.1, 0))))
            c *= (1 - g * .92, 1 - g, 1 - g * 1.12)
        out[n] = c
    return np.clip(out, .4, 1.12)[index]


def world_uv(P):
    t = P.reshape(-1, 3, 3)
    flat_ = np.repeat(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), 3, 0)
    flat_ /= np.linalg.norm(flat_, axis=1, keepdims=True) + 1e-12
    up = np.abs(flat_[:, 2]) > .7
    U = np.empty((len(P), 2))
    U[up] = P[up][:, :2]
    s = ~up
    d = np.stack([-flat_[s, 1], flat_[s, 0]], 1)
    d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-12
    U[s] = np.stack([(P[s, :2] * d).sum(1), P[s, 2]], 1)
    return U

def bake():
    joined = {k: [np.concatenate(a) for a in zip(*v)] for k, v in G.d.items()}
    P = np.concatenate([v[0] for (kind, occ), v in joined.items() if occ and kind != "Glass"])
    P = np.concatenate([P, [(-60, -60, -.03), (220, -60, -.03), (220, 160, -.03), (-60, -60, -.03), (220, 160, -.03), (-60, 160, -.03)]])
    bvh = BVHTree.FromPolygons([tuple(p) for p in P], [(i, i + 1, i + 2) for i in range(0, len(P), 3)])
    print("BVH %.1f s" % time.process_time())
    out = {}
    for (kind, occ), (P, N, C, U) in joined.items():
        wet = U[:, 1] == -9                                              # streaks() passes its shade this way
        if wet.any():
            C[wet, :3] *= U[wet, :1]
            U[wet] = np.nan
        fine = {"Stucco": 1.7, "Coursed": 1.7, "Quarry": 1.6, "Ground": 2.0}.get(kind)
        if fine:
            P, N, C, U = refine(P, N, C, U, fine)
        if fine or (kind == "Enamel" and occ):
            o = openness(P, N, bvh)
            C = C.copy()
            C[:, :3] *= (1 - {"Quarry": .5, "Ground": .45}.get(kind, .38) * (1 - o))[:, None]
        if kind in ("Stucco", "Coursed"):
            C[:, :3] *= weather(P, N, bvh, kind == "Coursed")
        if kind == "Quarry":                                             # foot traffic: paler lanes, greyer corners
            q = np.array([noise.noise(Vector((x * .11, y * .11, 2))) + .5 * noise.noise(Vector((x * .5, y * .5, 7))) for x, y in P[:, :2]])
            C[:, :3] *= (1 + .09 * q)[:, None]
        W = world_uv(P) * (.9 if kind == "Coursed" else 1.0)
        if kind == "Quarry":
            W = W - np.array([T.LW, T.LD / 2])
        U = np.where(np.isnan(U), W, U)
        print("BAKED %-10s %7d  %.1f s" % (kind, len(P) // 3, time.process_time()))
        e = out.setdefault(kind, [[], [], [], []])
        for o_, a in zip(e, (P, N, C, U)):
            o_.append(a)
    return {k: [np.concatenate(a) for a in v] for k, v in out.items()}


# --- Pictures of that data -------------------------------------------------------------------------------------------------------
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

    def rgb(self, *c):
        n = self.new("ShaderNodeRGB")
        n.outputs[0].default_value = (*c, 1)
        return n.outputs[0]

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

    def image(self, name, per, data=False, folder=GROUND_TEX):
        n = self.new("ShaderNodeTexImage")
        n.image = bpy.data.images.load(os.path.join(folder, name), check_existing=True)
        if data:
            n.image.colorspace_settings.name = "Non-Color"
        uv = self.new("ShaderNodeUVMap", uv_map="uv")
        s = self.new("ShaderNodeVectorMath", operation="MULTIPLY")
        self.link(uv.outputs[0], s.inputs[0])
        px, py = per if isinstance(per, tuple) else (per, per)
        s.inputs[1].default_value = (1 / px, 1 / py, 1)
        self.link(s.outputs[0], n.inputs["Vector"])
        return n

    def normal(self, name, per, strength, folder=GROUND_TEX):
        n = self.image(name, per, True, folder)
        s, j = self.new("ShaderNodeSeparateColor"), self.new("ShaderNodeCombineColor")
        self.link(n.outputs[0], s.inputs[0])
        self.link(s.outputs[0], j.inputs[0])
        self.link(self.math("SUBTRACT", 1.0, s.outputs[1]), j.inputs[1])
        j.inputs[2].default_value = 1.0
        o = self.new("ShaderNodeNormalMap", uv_map="uv")
        o.inputs["Strength"].default_value = strength
        self.link(j.outputs[0], o.inputs["Color"])
        return o.outputs[0]

    def variation(self, name, per, amount):
        """The scan over its own mean, as the game's stucco takes it."""
        n = self.image(name, per)
        px = np.empty(len(n.image.pixels), np.float32)
        n.image.pixels.foreach_get(px)
        mean = px.reshape(-1, 4)[::97, :3]
        mean = np.where(mean > .04045, ((mean + .055) / 1.055) ** 2.4, mean / 12.92).mean(0)
        return self.mix(amount, 1.0, self.times(n.outputs[0], self.rgb(*(1 / max(float(v), .01) for v in mean))))

def preview_material(kind, night):
    g = Nodes(kind)
    b = g.bsdf
    col = g.new("ShaderNodeAttribute", attribute_name="col")
    colour, alpha = col.outputs["Color"], col.outputs["Alpha"]
    base = colour
    b.inputs["Roughness"].default_value = {"Stucco": .88, "Ground": .9, "Leaf": .6}.get(kind, .5)
    if kind == "Stucco":
        base = g.times(colour, g.variation("T_Stucco_C.png", 2.0, .6))
        g.link(g.normal("T_Stucco_N.png", 2.0, .8), b.inputs["Normal"])
    elif kind == "Ground":
        lawn = g.image("T_Lawn_C.png", 1.0).outputs[0]
        pav = g.image("T_Pavers_C.png", 2.0).outputs[0]
        grey = g.new("ShaderNodeRGBToBW")
        g.link(pav, grey.inputs[0])
        pale = g.times(g.mix(.55, pav, grey.outputs[0]), 1.85)
        walk = g.image("T_Walk_C.png", 2.0).outputs[0]
        mul = g.times(g.image("T_Keystone_C.png", 1.23).outputs[0], .35)
        base = lawn
        for lim, tex in ((.15, pav), (.28, pale), (.35, walk), (.9, mul)):
            base = g.mix(g.math("GREATER_THAN", alpha, lim), base, tex)
        base = g.times(colour, base)
        g.link(g.normal("T_Walk_N.png", 2.0, .7), b.inputs["Normal"])
    elif kind == "Coursed":                                                 # as M_LandmarkCoursed
        stone = g.image("stone_c.png", 2.0, folder=BASS_TEX)
        joints = g.image("joints_c.png", (3.76, 1.64), folder=BASS_TEX).outputs[0]
        base = g.times(g.times(colour, stone.outputs[0]), g.mix(alpha, 1.0, joints))
        g.link(stone.outputs[1], b.inputs["Roughness"])
        g.link(g.normal("joints_n.png", (3.76, 1.64), 1.0, BASS_TEX), b.inputs["Normal"])
    elif kind == "Terracotta":
        t = g.image("tile_c.png", (1.2, 1.25), folder=DYER_TEX)
        base = g.times(colour, t.outputs[0])
        g.link(t.outputs[1], b.inputs["Roughness"])
    elif kind == "Quarry":
        t = g.image("T_Quarry_C.png", 4.2672)
        base = g.times(colour, t.outputs[0])
        g.link(t.outputs[1], b.inputs["Roughness"])
        g.link(g.normal("T_Quarry_N.png", 4.2672, 1.0), b.inputs["Normal"])
    elif kind == "Neon":
        g.link(colour, b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = 14 if night else .15
    elif kind == "Enamel":
        g.link(alpha, b.inputs["Roughness"])
    elif kind in ("Leaf", "Fabric"):
        t = g.new("ShaderNodeBsdfTranslucent")
        g.link(g.times(colour, g.rgb(.9, 1.0, .45)), t.inputs[0])
        m = g.new("ShaderNodeMixShader")
        m.inputs[0].default_value = .3
        g.link(b.outputs[0], m.inputs[1])
        g.link(t.outputs[0], m.inputs[2])
        g.link(m.outputs[0], g.nt.nodes["Material Output"].inputs[0])
    elif kind == "Bronze":
        b.inputs["Metallic"].default_value, b.inputs["Roughness"].default_value = .35, .42
    elif kind == "Glass":
        base = g.mix(.55, g.times(colour, .12), g.rgb(.05, .05, .055))
        b.inputs["Roughness"].default_value = .06
        if night:
            on = g.math("GREATER_THAN", g.math("FRACT", g.math("MULTIPLY_ADD", alpha, 7.31, .17)), .45)
            g.link(g.rgb(1.0, .66, .36), b.inputs["Emission Color"])
            g.link(g.math("MULTIPLY", on, .62), b.inputs["Emission Strength"])
    g.link(base, b.inputs["Base Color"])
    return g.m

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


def set_out_trees():
    """The game's scanned boughs where T.props() puts them, from their source model."""
    have = {}
    for me, m in import_prop(os.path.join(PROJECT, "Tools", "plants", "polyhaven", "searsia_lucida", "searsia_lucida_2k.gltf"), 0):
        m = m.copy()
        m.translation = Vector((0, 0, 0))
        have.setdefault(me.name.split("lucida_")[1][0], []).append((me, m))
    for p in T.props():
        M = Matrix.Translation(Vector(p["at"])) @ Matrix.Rotation(math.radians(p["yaw"]), 4, "Z") @ Matrix.Scale(p["scale"], 4)
        for me, m in have[p["mesh"][-1]]:
            o = bpy.data.objects.new("bough", me)
            scene.collection.objects.link(o)
            o.matrix_world = M @ m


def plain(name, lo, hi, c, rough=.9):
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    s = m.node_tree.nodes["Principled BSDF"]
    s.inputs["Base Color"].default_value = (*(c if isinstance(c, tuple) else (c, c, c)), 1)
    s.inputs["Roughness"].default_value = rough
    me.materials.append(m)


def picture_scene(data, night):
    for o in list(scene.collection.objects):
        bpy.data.objects.remove(o)
    for kind, (P, N, C, U) in data.items():
        n = len(P) // 3
        me = bpy.data.meshes.new(kind)
        me.vertices.add(len(P))
        me.vertices.foreach_set("co", P.astype(np.float32).ravel())
        me.loops.add(len(P))
        me.loops.foreach_set("vertex_index", np.arange(len(P), dtype=np.int32))
        me.polygons.add(n)
        me.polygons.foreach_set("loop_start", np.arange(0, len(P), 3, dtype=np.int32))
        me.update(calc_edges=True)
        me.color_attributes.new("col", "FLOAT_COLOR", "POINT").data.foreach_set("color", C.astype(np.float32).ravel())
        me.uv_layers.new(name="uv").data.foreach_set("uv", U.astype(np.float32).ravel())
        me.polygons.foreach_set("use_smooth", np.ones(n, bool))
        me.normals_split_custom_set_from_vertices(N.astype(np.float32))
        me.materials.append(preview_material(kind, night))
        scene.collection.objects.link(bpy.data.objects.new(kind, me))
    set_out_trees()
    # the city round it, plainly (preview only)
    plain("ground", (-500, -500, -.7), (500, 500, -.16), .16)
    plain("flagler", (-300, -26, -.3), (400, -9.0, -.13), .055)
    plain("nw2", (-17, -300, -.3), (-4.7, 300, -.13), .055)
    plain("nw1st", (-300, 90.7, -.3), (400, 101.5, -.13), .055)
    plain("garage", (-60, -5, 0), (-21.6, 60, 17), .5)
    plain("tower", (30, 118, 0), (75, 150, 155), .55)
    plain("rail", (152.5, -200, 9.0), (161, 300, 10.6), .45)
    for y in range(-60, 140, 25):
        plain("pier%d" % y, (156, y, 0), (158, y + 2, 9), .45)
    plain("south", (0, -70, 0), (60, -36, 38), .5)
    plain("east", (175, 0, 0), (215, 80, 60), .5)
    world = bpy.data.worlds.new("sky")
    world.use_nodes = True
    scene.world = world
    nt = world.node_tree
    bg = nt.nodes["Background"]
    if night:
        bg.inputs["Color"].default_value = (.010, .014, .036, 1)
        for L in T.lights():
            if L["kind"] == "rect":
                d = bpy.data.lights.new("a", "AREA")
                d.shape, d.size, d.size_y, d.energy = "RECTANGLE", L["width"], L["height"], L["lumens"] * 1.5
            else:
                d = bpy.data.lights.new("p", "POINT")
                d.energy, d.shadow_soft_size = L["lumens"] * .45, .1
            d.color = lin(L["colour"])
            o = bpy.data.objects.new("l", d)
            scene.collection.objects.link(o)
            o.location = L["at"]
            if L["kind"] == "rect":
                o.rotation_euler = Vector(L["aim"]).to_track_quat("-Z", "Y").to_euler()
        return
    # a late-morning sky: blue above, pale at the horizon, the sun in the south-east
    grad = nt.nodes.new("ShaderNodeTexGradient")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    geo = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs[2], ramp.inputs[0])
    ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = (.62, .74, .88, 1), (.12, .27, .66, 1)
    ramp.color_ramp.elements[1].position = .7
    nt.links.new(ramp.outputs[0], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = .9
    d = bpy.data.lights.new("sun", "SUN")
    d.energy, d.color, d.angle = 4.2, (1.0, .94, .84), math.radians(.53)
    o = bpy.data.objects.new("sun", d)
    scene.collection.objects.link(o)
    o.rotation_euler = (-Vector(SUN)).to_track_quat("-Z", "Y").to_euler()


SUN = (.42, -.62, .74)


def camera(eye, at, fov, size):
    d = bpy.data.cameras.new("cam")
    d.sensor_fit, d.angle_y, d.clip_end = "VERTICAL", math.radians(fov), 3000
    o = bpy.data.objects.new("cam", d)
    scene.collection.objects.link(o)
    o.location = eye
    o.rotation_euler = (Vector(at) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    scene.camera = o
    scene.render.resolution_x, scene.render.resolution_y = size

def pano(eye, heading, pitch, fov):
    """A solved Street View camera; heading is in the frame (0 = +y, 90 = +x)."""
    a, p = math.radians(heading), math.radians(pitch)
    look = np.array([math.sin(a) * math.cos(p), math.cos(a) * math.cos(p), math.sin(p)])
    return eye, tuple(np.array(eye) + look), fov, (1547, 784)


VIEWS = {
    "day": ((50.0, -30.0, 9.0), (74.0, 8.0, 7.5), 62, (1800, 1000)),
    "street": ((146.5, -7.8, 1.7), (100.0, 4.0, 5.0), 60, (1600, 1000)),
    "stair": ((66.5, -12.0, 1.7), (65.0, 12.0, 8.0), 70, (1400, 1200)),
    "corner": ((-22.0, -20.0, 2.2), (22.0, 18.0, 9.5), 62, (1600, 1050)),
    "plaza": ((97.0, 50.0, 6.3), (60.0, 37.0, 11.0), 68, (1700, 1000)),
    "plaza_n": ((78.0, 34.0, 6.3), (104.0, 62.0, 9.5), 62, (1700, 1000)),
    "plaza_s": ((84.0, 56.0, 6.3), (108.0, 24.0, 8.5), 62, (1700, 1000)),
    "north": ((118.0, 103.0, 1.9), (90.0, 82.0, 7.0), 66, (1700, 1000)),
    "aerial": ((150.0, -75.0, 85.0), (74.0, 42.0, 4.0), 46, (1800, 1200)),
    "aerial_nw": ((-45.0, 150.0, 75.0), (72.0, 42.0, 6.0), 46, (1800, 1200)),
    "match_a": pano((-5.62, 101.59, 2.33), 136.96, 10.97, 90),
    "match_b": pano((-17.89, -14.16, 2.40), 46.64, 13.12, 90),
    "match_e": pano((140.13, -11.99, 2.24), 2.02, 6.53, 90),
    "match_f": pano((148.08, -15.35, 2.31), 331.95, 6.75, 70),
    "match_g": pano((108.80, 93.64, 2.35), 181.90, 6.88, 90),
    "match_i": pano((29.14, 94.62, 2.29), 181.74, 13.75, 90),
    "match_j": pano((159.17, 94.52, 2.34), 227.03, 10.79, 90),
    "match_k": pano((71.31, -12.46, 2.26), 21.65, 10.51, 80),
    "match_d": pano((80.9, -12.4, 2.3), 2.0, 10.8, 90),
    "match_c": pano((100.9, -12.2, 2.3), 2.0, 6.8, 90),
}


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
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "Standard"
    shade = name.replace("night_", "") in ("north", "match_g", "match_i", "match_j", "match_a")                     # the north side, where the camera opens up
    scene.view_settings.exposure = NIGHT_EV if name.startswith("night") else .55 if shade else 0
    if "sun" in bpy.data.objects:
        bpy.data.objects["sun"].rotation_euler = (-Vector((-.45, .30, .85) if shade else SUN)).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = os.path.join(SHOTS, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", scene.render.filepath)


NIGHT_EV = .3


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if "--reuse" in args:                                                    # picture the last model again
        z = np.load(T.GEOMETRY)
        pictures({k[:-2]: [z[k[:-2] + s] for s in ("_P", "_N", "_C", "_U")] for k in z.files if k.endswith("_P")}, args)
        return
    model()
    print("TRIANGLES", count())
    data = bake()
    os.makedirs(os.path.join(HERE, "models"), exist_ok=True)
    np.savez_compressed(T.GEOMETRY, **{k + s: v.astype(np.float32) for k, a in data.items() for s, v in zip(("_P", "_N", "_C", "_U"), a)})
    print("GEOMETRY", {k: len(v[0]) // 3 for k, v in data.items()}, "total", sum(len(v[0]) // 3 for v in data.values()))
    if "--render" in args:
        pictures(data, args)


def pictures(data, args):
    os.makedirs(SHOTS, exist_ok=True)
    wanted = [a for a in args if not a.startswith("--")]
    samples = 24 if "--quick" in args else 96
    for night in (True, False):
        names = [w for w in wanted if w.startswith("night") == night]
        if not names:
            continue
        picture_scene(data, night)
        for name in names:
            camera(*VIEWS[name[6:] if name.startswith("night_") else "day" if name == "night" else name])
            render(name, samples)
    if "--quick" not in args:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SHOTS, "cultural_center.blend"), compress=True)


main()
