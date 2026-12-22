"""Models Trinity Episcopal Cathedral (trinity_cathedral.py has its dimensions and
sources) in Blender and writes what the game takes: triangles by landmark material,
with their colours, the baked soft shadow and the weathering in them.

  blender -b --factory-startup -P Tools/landmarks/trinity_cathedral_blender.py [-- --render day night street match ...]

Writes models/trinity_cathedral_geo.npz and, with --render, pictures of exactly that
data to Saved/Landmarks/trinity_cathedral/ (and trinity_cathedral.blend there).

The frame: x south from the nave's axis, y east from the west front, z up. A Wall has
u along it to the viewer's right, d in from its face, z up.
"""
import math
import os
import random
import sys
import time

import bpy
import numpy as np
from mathutils import Vector, noise
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import trinity_cathedral as T  # noqa: E402
from kit import lin  # noqa: E402

PROJECT = os.path.dirname(os.path.dirname(HERE))
sys.stdout.reconfigure(line_buffering=True)
SHOTS = os.path.join(PROJECT, "Saved", "Landmarks", "trinity_cathedral")
GROUND_TEX = os.path.join(PROJECT, "Tools", "textures", "ground")

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
RNG = random.Random(1925)
X, Y, Z = np.eye(3)
CREAM, TRIM, SHADE, COPPER, PIPE, IRON = T.CREAM, T.TRIM, T.SHADE, T.COPPER, T.PIPE, T.IRON
PI = math.pi


# --- Triangle store -------------------------------------------------------------------------
class Geo:
    """Triangles by (material, casts baked shadow): positions, normals, linear colour + alpha."""

    def __init__(self):
        self.d = {}

    def add(self, kind, P, N, colour, alpha=0.1, occ=True):
        P, N = np.asarray(P, float).reshape(-1, 3), np.asarray(N, float).reshape(-1, 3)
        t, n = P.reshape(-1, 3, 3), N.reshape(-1, 3, 3)
        face = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        keep = np.linalg.norm(face, axis=1) > 1e-10
        t, n, face = t[keep].copy(), n[keep].copy(), face[keep]
        flip = (face * n.sum(1)).sum(1) < 0
        t[flip] = t[flip][:, [0, 2, 1]]
        n[flip] = n[flip][:, [0, 2, 1]]
        if not len(t):
            return
        n = n.reshape(-1, 3)
        n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
        C = np.empty((len(n), 4))
        C[:, :3], C[:, 3] = lin(colour), alpha
        self.d.setdefault((kind, occ), []).append((t.reshape(-1, 3), n, C))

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

    def grid(self, kind, P, N, colour, alpha=0.1, occ=True):
        """A sheet of quads P[i][j] with its own normals N[i][j] (smooth)."""
        P, N = np.asarray(P, float), np.asarray(N, float)

        def tris(A):
            a, b, c, d = A[:-1, :-1], A[1:, :-1], A[1:, 1:], A[:-1, 1:]
            return np.stack([a, b, c, a, c, d], 2).reshape(-1, 3)
        self.add(kind, tris(P), tris(N), colour, alpha, occ)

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


def foil(uc, zc, r, k=4, rot=PI / 4, n=9):
    """A k-foil: lobes of radius ~r/2 round a centre, r to their tips."""
    pts, lobe, off = [], r * 0.46, r * 0.54
    for i in range(k):
        a = rot + i * 2 * PI / k
        c = np.array([uc + off * math.cos(a), zc + off * math.sin(a)])
        span = PI * 0.66
        for t in np.linspace(-span, span, n):
            pts.append(c + lobe * np.array([math.cos(a + t), math.sin(a + t)]))
    return np.array(pts)


def lens(p, q, bulge, n=8):
    """A leaf shape between two points."""
    p, q = np.array(p, float), np.array(q, float)
    e = q - p
    m = np.array([-e[1], e[0]])
    t = np.linspace(0, 1, n + 1)[:, None]
    side = p + e * t + m * bulge * 4 * t * (1 - t)
    back = p + e * t - m * bulge * 4 * t * (1 - t)
    return ccw(np.concatenate([side, back[::-1][1:-1]]))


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


# --- Carving ---------------------------------------------------------------------------------------
def acanthus(foot, up, out, h, w, curl=0.45, colour=TRIM, nu=6, nv=5, alpha=0.14):
    """A carved leaf standing at `foot`, growing `up` and curling `out`, its edge lobed."""
    up, out = np.array(up, float), np.array(out, float)
    side = np.cross(up, out)
    s = np.linspace(0, 1, nu)[:, None]
    t = np.linspace(-1, 1, nv)[None, :]
    half = w / 2 * (0.75 + 0.35 * np.sin(PI * np.clip(s, 0, 1) * 0.9)) * (1 - 0.72 * s ** 4) * (1 + 0.10 * np.cos(s * 6 * PI))
    rise = h * (s - 0.16 * s ** 5 * curl * 2)
    lean = h * curl * s ** 2.6 + 0.10 * w * (1 - t ** 2) + 0.06 * w * np.abs(np.sin(t * PI)) * (1 - s)
    P = (np.array(foot) + (half * t)[..., None] * side + (rise * np.ones_like(t))[..., None] * up + lean[..., None] * out)
    G.sheet("Stucco", P, out + 0.2 * up, colour, alpha, both=True)


def corinthian(at, r, z0, z1, colour=TRIM, square=0.0, leaves=8):
    """A Corinthian column: attic base on a plinth, a shaft with entasis, a leafed capital."""
    x, y = at
    H = z1 - z0
    cap = min(0.40, H * 0.16)
    b = r * 1.05
    q = r * 1.42
    box("Stucco", (x - q, y - q, z0), (x + q, y + q, z0 + b * 0.45), colour, 0.2, "xXyYZ")
    base = [(r * 1.38, 0.45), (r * 1.42, 0.55), (r * 1.38, 0.68), (r * 1.18, 0.74), (r * 1.13, 0.86), (r * 1.2, 0.94), (r * 1.25, 1.02), (r * 1.2, 1.1), (r * 1.03, 1.16)]
    zb, zt = z0 + b * 1.16, z1 - cap
    shaft = [(r * (1.0 - 0.14 * t ** 1.8), zb + (zt - zb) * t) for t in np.linspace(0, 1, 6)]
    lathe("Stucco", (x, y), [(a, z0 + b * c) for a, c in base] + shaft, colour, 0.14, 18)
    rt = r * 0.86
    lathe("Stucco", (x, y), [(rt, zt), (rt * 1.14, zt + 0.012), (rt * 1.14, zt + 0.032), (rt, zt + 0.042), (rt * 1.02, zt + cap * 0.55), (rt * 1.4, z1 - cap * 0.17)], colour, 0.2, 14)
    for row, (hh, k, cu) in enumerate(((0.44, leaves, 0.42), (0.72, leaves, 0.36))):
        for i in range(k):
            a = 2 * PI * (i + row / 2) / k
            o = np.array([math.cos(a), math.sin(a), 0])
            acanthus(np.array([x, y, zt + 0.04]) + o * rt * 1.0, Z, o, cap * hh, rt * 2.2 * PI / k * 1.05, cu, colour, 5, 5)
    for i in range(4):                                                       # the corner volutes
        a = PI / 4 + i * PI / 2
        o = np.array([math.cos(a), math.sin(a), 0])
        c = np.array([x, y, z1 - cap * 0.32]) + o * rt * 1.5
        s = np.cross(Z, o)
        sp = [c + (o * math.cos(t) + Z * math.sin(t)) * cap * 0.16 * (1 - 0.12 * t) for t in np.linspace(-0.6, 5.2, 11)]
        sp = [np.array([x, y, z1 - cap * 0.7]) + o * rt * 1.12] + sp[::-1]
        for sgn in (-1, 1):
            tube("Stucco", np.array(sp) + s * sgn * 0.014, 0.017, colour, 0.14, 5)
    q = rt * 1.62
    solid("Stucco", [(x - q, y - q * 0.86), (x - q * 0.86, y - q), (x + q * 0.86, y - q), (x + q, y - q * 0.86), (x + q, y + q * 0.86), (x + q * 0.86, y + q), (x - q * 0.86, y + q), (x - q, y + q * 0.86)],
          z1 - cap * 0.17, z1, colour, 0.14, top=False)
    G.quad("Stucco", [(x - q, y - q, z1 - cap * 0.17), (x + q, y - q, z1 - cap * 0.17), (x + q, y + q, z1 - cap * 0.17), (x - q, y + q, z1 - cap * 0.17)], -Z, colour, 0.2)


def colonnette(W, u, d, r, z0, z1, colour=TRIM, n=10):
    """A small column against a wall: a base, a shaft, a bell capital with a square abacus."""
    if z1 - z0 < 0.2:
        return
    c = W.p(u, d, 0)
    k = min(1.0, (z1 - z0) / 1.2)
    cz = max(0.10, 2.6 * r) * k
    lathe("Stucco", c, [(r * 1.7, z0), (r * 1.7, z0 + r * 0.7 * k), (r * 1.25, z0 + r * 1.1 * k), (r * 1.4, z0 + r * 1.5 * k), (r, z0 + r * 1.9 * k),
                        (r * 0.94, z1 - cz), (r * 1.2, z1 - cz * 0.95), (r * 0.98, z1 - cz * 0.85), (r * 1.2, z1 - cz * 0.45), (r * 1.75, z1 - cz * 0.2)], colour, 0.14, n)
    q = r * 1.85
    W.box(u - q, u + q, d - q, d + q, z1 - cz * 0.2, z1, colour, 0.12)


def leaf_band(W, uc, zc, r, h, pitch, a0=0.0, a1=PI, proud=0.03, curl=0.32):
    """Carved leaves round an arch, pointing outward."""
    k = max(3, int(round((a1 - a0) * (r + h / 2) / pitch)))
    for i in range(k):
        a = a0 + (a1 - a0) * (i + 0.5) / k
        up = W.t * math.cos(a) + Z * math.sin(a)
        acanthus(W.p(uc + r * math.cos(a), -proud, zc + r * math.sin(a)), up, W.n, h, pitch * 0.98, curl, TRIM, 5, 5)


def studs(W, a, b, size, pitch, proud=0.04, colour=TRIM, off=0.0):
    """Diamond bosses along a line (a, b in (u, z)), as in the friezes."""
    a, b = np.array(a, float), np.array(b, float)
    L = np.linalg.norm(b - a)
    k = max(1, int(L / pitch))
    for i in range(k):
        c = a + (b - a) * (i + 0.5) / k
        r = size / 2
        tip = W.p(c[0], -proud, c[1])
        e = [W.p(c[0] + du, -0.004, c[1] + dz) for du, dz in ((r, 0), (0, r), (-r, 0), (0, -r))]
        for q in range(4):
            m = (e[q] + e[(q + 1) % 4]) / 2 - W.p(c[0], -0.004, c[1])
            G.quad("Stucco", [e[q], e[(q + 1) % 4], tip], m + W.n * r, colour, 0.12)


def dentils(W, a, b, w, h, pitch, proud, colour=TRIM):
    """Small blocks along a line, hanging below it."""
    a, b = np.array(a, float), np.array(b, float)
    L = np.linalg.norm(b - a)
    e = (b - a) / L
    m = np.array([e[1], -e[0]])
    m = m if m[1] < 0 else -m
    k = int(L / pitch)
    for i in range(k):
        c = a + e * L * (i + 0.5) / k
        W.slab([c - e * w / 2, c + e * w / 2, c + e * w / 2 + m * h, c - e * w / 2 + m * h], (), -proud, 0.0, colour, 0.12)


def corbels(W, u0, u1, z, h=0.34, pitch=0.42, proud=0.07, colour=TRIM):
    """The clerestory's corbel table: square panels between short bars, each bar ending in a drop."""
    k = max(1, int(round((u1 - u0) / pitch)))
    p = (u1 - u0) / k
    W.mould([(u0, z - h), (u1, z - h)], [(0, 0), (0, proud), (.05, proud), (.05, 0)], colour, .16)
    for i in range(k):
        c = u0 + (i + .5) * p
        W.box(c - .045, c + .045, -proud, 0, z - h + .05, z, colour, .12)
        W.box(c - .065, c + .065, -proud - .03, 0, z - h - .11, z - h, colour, .14)


def arcade(W, arches, top, sill, depth=0.28, r=0.055, colour=TRIM, glazed=(), ends=True, lead=True):
    """A blind arcade let into a wall (its opening already cut): arches = [(uc, hw, spring)], in order;
    top and sill give the opening's upper and lower edge at u. Colonnettes carry the arches."""
    u0 = arches[0][0] - arches[0][1] - r * (1.6 if ends else 0)
    u1 = arches[-1][0] + arches[-1][1] + r * (1.6 if ends else 0)
    low = [(u0, arches[0][2])]
    for i, (uc, hw, zs) in enumerate(arches):
        low += [(uc + hw * math.cos(t), zs + hw * math.sin(t)) for t in np.linspace(PI, 0, 9)]
        if i + 1 < len(arches):
            nxt = arches[i + 1]
            low += [(uc + hw, min(zs, nxt[2])), (nxt[0] - nxt[1], min(zs, nxt[2]))]
    low.append((u1, arches[-1][2]))
    clean = [low[0]]
    for q in low[1:]:
        if abs(q[0] - clean[-1][0]) + abs(q[1] - clean[-1][1]) > 1e-5:
            clean.append(q)
    us = np.linspace(u1, u0, 13)
    outer = clean + [(u, top(u)) for u in us]
    W.plate(outer, (), 0.03, colour, 0.12)
    lo = np.array(clean)
    for a, b in zip(lo[:-1], lo[1:]):
        e = b - a
        m = np.array([e[1], -e[0]])
        G.quad("Stucco", [W.p(a[0], 0.03, a[1]), W.p(b[0], 0.03, b[1]), W.p(b[0], depth, b[1]), W.p(a[0], depth, a[1])], W.t * m[0] + Z * m[1], colour, 0.16)
    back = [(u0, sill(u0)), (u1, sill(u1))] + [(u, top(u)) for u in us]
    W.plate(back, (), depth, SHADE, 0.3)
    G.quad("Stucco", [W.p(u0, 0, sill(u0)), W.p(u1, 0, sill(u1)), W.p(u1, depth, sill(u1)), W.p(u0, depth, sill(u0))], Z, colour, 0.3)
    for u, s in ((u0, 1), (u1, -1)):
        G.quad("Stucco", [W.p(u, 0, sill(u)), W.p(u, depth, sill(u)), W.p(u, depth, top(u)), W.p(u, 0, top(u))], W.t * s, colour, 0.16)
    seats = [(arches[0][0] - arches[0][1] - r * 0.6, arches[0][2])]
    for a, b in zip(arches[:-1], arches[1:]):
        seats.append(((a[0] + a[1] + b[0] - b[1]) / 2, min(a[2], b[2])))
    seats.append((arches[-1][0] + arches[-1][1] + r * 0.6, arches[-1][2]))
    for u, z in seats[0 if ends else 1:len(seats) if ends else -1]:
        colonnette(W, u, 0.03 + r * 1.6, r, sill(u), z, colour)
    for i in glazed:
        uc, hw, zs = arches[i]
        pane = arch(uc, hw * 0.92, sill(uc) + 0.03, zs, 8)
        W.plate(pane, (), depth - 0.03, T.GLASS, lit_room(RNG.random() < 0.35), "Glass")
        if lead:
            leading(W, uc - hw * 0.9, uc + hw * 0.9, sill(uc) + 0.05, zs + hw * 0.7, depth - 0.045, 0.13)


def leading(W, u0, u1, z0, z1, d, pitch, colour=(70, 74, 82), w=0.011):
    """The lead lattice of a stained-glass light: diamonds."""
    L, H = u1 - u0, z1 - z0
    for sgn in (1, -1):
        k = int((L + H) / pitch) + 1
        for i in range(k + 1):
            s = i * pitch
            a = (max(0.0, s - H), min(H, s))
            b = (min(L, s), max(0.0, s - L))
            if b[0] - a[0] < 0.03:
                continue
            q = [(u0 + (p[0] if sgn > 0 else L - p[0]), z0 + p[1]) for p in (a, b)]
            e = np.array(q[1]) - np.array(q[0])
            m = np.array([-e[1], e[0]]) / np.linalg.norm(e) * w / 2
            W.plate([q[0] - m, q[1] - m, q[1] + m, q[0] + m], (), d, colour, 0.5, "Enamel", False)


def relief(W, u0, u1, z0, z1, f, proud=0.05, nu=20, nv=18, colour=TRIM):
    """A carved panel: f(a, b) = 0..1 over the unit square, sunk in a frame."""
    a, b = np.meshgrid(np.linspace(0, 1, nu), np.linspace(0, 1, nv), indexing="ij")
    h = np.clip(f(a, b), 0, 1) * proud
    W.mould([(u0, z0), (u1, z0), (u1, z1), (u0, z1)], [(0, 0), (0.0, 0.022), (0.022, 0.022), (0.03, 0.0)], colour, 0.12, True)
    P = W.at(np.stack([u0 + 0.03 + (u1 - u0 - 0.06) * a, z0 + 0.03 + (z1 - z0 - 0.06) * b], -1), -0.003 - h)
    G.sheet("Stucco", P, W.n, colour, 0.2)


def blob(a, b, ca, cb, ra, rb, rot=0.0):
    c, s = math.cos(rot), math.sin(rot)
    x, y = (a - ca) * c + (b - cb) * s, -(a - ca) * s + (b - cb) * c
    return np.sqrt(np.clip(1 - (x / ra) ** 2 - (y / rb) ** 2, 0, 1))


def beast(kind):
    """The lintel's winged creatures and crosses, simply massed."""
    def f(a, b):
        if kind == "cross":
            return np.maximum((np.abs(a - .5) < .09) * (np.abs(b - .5) < .38), (np.abs(b - .56) < .10) * (np.abs(a - .5) < .32)) * 0.8
        if kind == "text":
            row = (np.sin(b * 2 * PI * 4.5) > 0.1) * (np.sin(a * 41 + np.floor(b * 4.5) * 2) > -0.5) * (np.abs(a - .5) < .42)
            return row * 0.35
        if kind == "vine":
            return np.clip(np.exp(-((a - .5 - .22 * np.sin(b * 6 * PI)) / .09) ** 2) + 0.7 * np.exp(-((a - .5 + .2 * np.sin(b * 6 * PI)) / .14) ** 2) * (np.cos(b * 12 * PI) > 0), 0, 1)
        body = blob(a, b, .5, .42, .28, .15)
        head = blob(a, b, .78 if kind != "eagle" else .55, .66, .12, .14)
        legs = np.max([blob(a, b, x, .22, .045, .18) for x in (.3, .42, .62, .73)], 0) * (kind != "eagle")
        wing = np.max([blob(a, b, .38 - .05 * i, .66 + .05 * i, .2, .055, 0.5 + .25 * i) for i in range(3)], 0) * 0.8
        other = blob(a, b, .72, .6, .2, .1, -0.7) * (kind == "eagle")
        halo = (np.abs(np.hypot((a - (.78 if kind != "eagle" else .55)), (b - .66)) - .2) < .02) * 0.4
        return np.max([body, head, legs, wing, other, halo], 0)
    return f


def latin_cross(W, uc, z0, h, arm, w, d0, d1, flare=0.0, zarm=0.68, colour=TRIM):
    """A cross with flared ends."""
    t, za, f = w / 2, z0 + h * zarm, flare
    top = z0 + h
    pts = [(uc - t, z0), (uc + t, z0), (uc + t, za - t), (uc + arm - f, za - t), (uc + arm - f, za - t - f), (uc + arm, za - t - f), (uc + arm, za + t + f),
           (uc + arm - f, za + t + f), (uc + arm - f, za + t), (uc + t, za + t), (uc + t, top - f), (uc + t + f, top - f), (uc + t + f, top),
           (uc - t - f, top), (uc - t - f, top - f), (uc - t, top - f), (uc - t, za + t), (uc - arm + f, za + t), (uc - arm + f, za + t + f),
           (uc - arm, za + t + f), (uc - arm, za - t - f), (uc - arm + f, za - t - f), (uc - arm + f, za - t), (uc - t, za - t)]
    clean = [p for i, p in enumerate(pts) if abs(p[0] - pts[i - 1][0]) + abs(p[1] - pts[i - 1][1]) > 1e-6]
    W.slab(clean, (), d0, d1, colour, 0.1)
    return clean


# --- Windows ------------------------------------------------------------------------------------------
def hood(W, uc, hw, zs, z0, w=0.20, proud=0.07, leaves=False):
    """The moulding round an arched window, down its jambs to small stops."""
    path = [(uc + hw, z0)] + [(uc + hw * math.cos(t), zs + hw * math.sin(t)) for t in np.linspace(0, PI, 25)] + [(uc - hw, z0)]
    W.mould(path[::-1], [(0, 0), (0, proud * .6), (w * .35, proud * .6), (w * .45, proud), (w * .85, proud), (w, 0)], TRIM, 0.1)


def lancets(W, uc, hw, sill, zs, count, blind=False, depth=0.42, night=0.35):
    """A round-headed traceried window: `count` lancets on colonnettes, an oculus over them."""
    outer = arch(uc, hw, sill, zs, 24)
    W.rim(outer, 0.0, depth, CREAM, 0.2)
    k = count
    pitch = 2 * (hw - 0.05) / k
    lhw = pitch / 2 - 0.065
    zl = zs + (0.02 if k == 2 else -0.12)                       # the lancets' springing
    holes = [arch(uc + (i - (k - 1) / 2) * pitch, lhw, sill + 0.10, zl, 12) for i in range(k)]
    tops = zl + lhw
    if k == 2:
        rr = hw * 0.265
        holes.append(disc(uc, zs + hw - rr - 0.10, rr, 24))
        side = [(uc + s * hw * 0.60, zs + hw * 0.60) for s in (-1, 1)]
        holes += [lens((c[0] - s * 0.05, c[1] + 0.15), (c[0] + s * 0.20, c[1] - 0.14), 0.17) for c, s in zip(side, (-1, 1))]
    else:
        rr = hw * 0.33
        holes.append(disc(uc, zs + hw - rr - 0.10, rr, 24))
        holes += [lens((uc + s * hw * 0.42, zs + hw * 0.78), (uc + s * hw * 0.80, zs + hw * 0.36), 0.2) for s in (-1, 1)]
    plate = arch(uc, hw - 0.005, sill, zs, 24)
    d0 = depth - 0.16
    W.plate(plate, holes, d0, TRIM, 0.12)
    for h in holes:
        W.rim(h, d0, depth, TRIM, 0.2)
    c = holes[k]
    W.ring(uc, zs + hw - rr - 0.10, [(rr, -d0), (rr, -d0 + 0.035), (rr + 0.05, -d0 + 0.035), (rr + 0.07, -d0)], 0, 2 * PI, 24)
    for i in range(k):
        u = uc + (i - (k - 1) / 2) * pitch
        W.ring(u, zl, [(lhw, -d0), (lhw, -d0 + 0.03), (lhw + 0.045, -d0 + 0.03), (lhw + 0.06, -d0)], 0, PI, 12)
    for i in range(k + 1):
        u = uc + (i - k / 2) * pitch
        u += 0.05 * (i == 0) - 0.05 * (i == k)
        colonnette(W, u, d0 - 0.02, 0.042, sill + 0.08, zl, TRIM, 8)
    if blind:
        W.plate(plate, (), depth, SHADE, 0.25)
    else:
        lit = lit_room(RNG.random() < night)
        W.plate(plate, (), depth - 0.01, T.GLASS, lit, "Glass")
        for i in range(k):
            u = uc + (i - (k - 1) / 2) * pitch
            leading(W, u - lhw, u + lhw, sill + 0.1, tops - lhw * 0.3, depth - 0.03, 0.21)
            for zz in np.arange(sill + 0.75, zl, 0.72):
                W.box(u - lhw, u + lhw, depth - 0.05, depth - 0.02, zz - 0.012, zz + 0.012, (58, 60, 66), 0.5, "Enamel")
    hood(W, uc, hw, zs, sill + 0.02)
    W.mould([(uc - hw - 0.24, sill - 0.20), (uc + hw + 0.24, sill - 0.20)], [(0, 0), (0.03, 0.08), (0.12, 0.13), (0.17, 0.13), (0.20, 0.0)], TRIM, 0.2)
    G.quad("Stucco", [W.p(uc - hw, 0, sill), W.p(uc + hw, 0, sill), W.p(uc + hw, depth, sill), W.p(uc - hw, depth, sill)], Z, TRIM, 0.35)
    return outer


def sash(W, u0, u1, z0, z1, depth=0.16, bars=1, head=None, night=0.3, frame=(232, 230, 224), rise=None):
    """A double-hung window in white frames (head: the springing, if its top is round)."""
    hole = rect(u0, u1, z0, z1) if head is None else arch((u0 + u1) / 2, (u1 - u0) / 2, z0, head, 14, rise)
    W.rim(hole, 0.0, depth, CREAM, 0.2)
    W.plate(hole, (), depth, (58, 66, 72), lit_room(RNG.random() < night), "Glass")
    f = 0.055
    loop = hole + 0.0
    c = np.array([(u0 + u1) / 2, (loop[:, 1].min() + loop[:, 1].max()) / 2])
    s = 1 - np.array([2 * f / (u1 - u0), 2 * f / (loop[:, 1].max() - loop[:, 1].min())])
    W.slab(loop, [c + (loop - c) * s], depth - 0.06, depth, frame, 0.45, "Enamel")
    top = head if head is not None else z1
    mid = (z0 + loop[:, 1].max()) / 2 if head is None else (z0 + top) / 2 + 0.08
    W.box(u0 + f, u1 - f, depth - 0.05, depth, mid - 0.03, mid + 0.03, frame, 0.45, "Enamel")
    for i in range(1, bars):
        u = u0 + (u1 - u0) * i / bars
        W.box(u - 0.02, u + 0.02, depth - 0.04, depth, z0 + f, top, frame, 0.45, "Enamel")
    return hole


def downpipe(W, u, z0, z1, d=-0.09):
    """A copper pipe with its straps."""
    tube("Enamel", [W.p(u, d, z1), W.p(u, d, z0)], 0.048, jitter(PIPE, .04), 0.42, 8)
    for z in np.arange(z0 + 0.5, z1, 1.6):
        W.box(u - 0.075, u + 0.075, d - 0.06, 0.0, z - 0.025, z + 0.025, tone(PIPE, 0.86), 0.45, "Enamel")


# --- Metal roofs ------------------------------------------------------------------------------------------
def clip(poly, lo, hi):
    """The part of a convex (s, t) polygon with lo <= s <= hi."""
    for sgn, lim in ((1, lo), (-1, -hi)):
        out = []
        for i, q in enumerate(poly):
            p = poly[i - 1]
            a, b = sgn * p[0] - lim, sgn * q[0] - lim
            if a * b < 0:
                out.append(p + (q - p) * a / (a - b))
            if b >= 0:
                out.append(q)
        poly = out
        if len(poly) < 3:
            return []
    return poly


def metal(pts, eave_a, eave_b, colour=COPPER, pitch=0.43, seam=0.045, soffit=None, occ=True):
    """A standing-seam roof plane (convex), its seams running up from the eave a-b, each pan its own shade."""
    p = np.array(pts, float)
    a, b = np.array(eave_a, float), np.array(eave_b, float)
    e = (b - a) / np.linalg.norm(b - a)
    n = np.cross(p[1] - p[0], p[2] - p[0])
    n = n / np.linalg.norm(n) * (1 if n[2] > 0 else -1)
    up = np.cross(n, e)
    up = up if up[2] > 0 else -up
    st = [np.array([(q - a) @ e, (q - a) @ up]) for q in p]
    s0, s1 = min(q[0] for q in st), max(q[0] for q in st)
    k = max(1, int(round((s1 - s0) / pitch)))
    w = (s1 - s0) / k
    at = lambda q, h=0.0: a + e * q[0] + up * q[1] + n * h
    for i in range(k):
        part = clip(st, s0 + i * w, s0 + (i + 1) * w)
        if len(part) >= 3:
            G.quad("Enamel", [at(q) for q in part], n, jitter(colour, 0.055), RNG.uniform(0.38, 0.5), occ)
    for i in range(k + 1):
        s = min(max(s0 + i * w, s0 + 0.02), s1 - 0.02)
        strip = clip(st, s - 0.004, s + 0.004)
        if len(strip) < 3:
            continue
        t0, t1 = min(q[1] for q in strip), max(q[1] for q in strip)
        if t1 - t0 < 0.08:
            continue
        c = tone(jitter(colour, 0.04), 0.93)
        r = 0.013
        A, B = [(s - r, t0), (s - r, t1), (s + r, t1), (s + r, t0)], None
        G.quad("Enamel", [at(q, seam) for q in A], n, tone(c, 1.06), 0.4, False)
        for sg in (-1, 1):
            G.quad("Enamel", [at((s + sg * r, t0)), at((s + sg * r, t1)), at((s + sg * r, t1), seam), at((s + sg * r, t0), seam)], e * sg, c, 0.45, False)
        G.quad("Enamel", [at((s - r, t0)), at((s + r, t0)), at((s + r, t0), seam), at((s - r, t0), seam)], -up, c, 0.45, False)
    if soffit is not None:
        G.quad("Stucco", p - n * 0.05, -n, soffit, 0.3)


def ridge_cap(a, b, colour=COPPER, r=0.07):
    tube("Enamel", [a, b], r, jitter(tone(colour, 0.95), 0.03), 0.42, 8, False)


def gutter(a, b, out, colour=PIPE, h=0.15, w=0.13):
    """A box gutter hung at an eave from a to b (its top outer edge the roof's), and the boxed soffit behind."""
    a, b, out = np.array(a, float), np.array(b, float), np.array([out[0], out[1], 0.0])
    c = jitter(colour, 0.03)
    A, B = a + out * w, b + out * w
    dn = -Z * h
    G.quad("Enamel", [A, B, B + dn, A + dn], out, c, 0.42)
    G.quad("Enamel", [a + dn, b + dn, B + dn, A + dn], -Z, tone(c, 0.8), 0.5)
    G.quad("Enamel", [a - Z * 0.03, b - Z * 0.03, B - Z * 0.03, A - Z * 0.03], Z, tone(c, 0.55), 0.6)
    G.quad("Enamel", [A + Z * 0.012, B + Z * 0.012, B - out * 0.02 + Z * 0.012, A - out * 0.02 + Z * 0.012], Z, tone(c, 1.08), 0.4)
    e = (b - a) / np.linalg.norm(b - a)
    for q, s in ((a, -1), (b, 1)):
        G.quad("Enamel", [q, q + out * w, q + out * w + dn, q + dn], e * s, c, 0.42)


# --- Lettering -----------------------------------------------------------------------------------------------
def text(W, words, uc, z, size, d, colour, kind="Enamel", alpha=0.5, align="CENTER"):
    cu = bpy.data.curves.new("t", "FONT")
    cu.body, cu.size, cu.align_x, cu.resolution_u = words, size, align, 3
    o = bpy.data.objects.new("t", cu)
    scene.collection.objects.link(o)
    me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    me.calc_loop_triangles()
    v = np.array([q.co[:2] for q in me.vertices])
    f = np.array([t.vertices[:] for t in me.loop_triangles])
    bpy.data.objects.remove(o)
    if len(f):
        t = v[f] + np.array([uc, z])
        G.add(kind, W.at(t, d), np.tile(W.n, (f.size, 1)), colour, alpha, False)


# --- Mosaics --------------------------------------------------------------------------------------------------
GOLD = [(226, 178, 58), (240, 200, 92), (204, 150, 40), (232, 188, 74)]


def mosaic(W, uc, zc, r, h, d, scene_fn, cell=0.019):
    """A half-round picture in tesserae: scene_fn(a, b) -> colour, a in -1..1, b in 0..1."""
    nu, nv = int(2 * r / cell), int(h / cell)
    rnd = np.random.RandomState(int(abs(uc) * 100) + 7)
    byc = {}
    for i in range(nu):
        for j in range(nv):
            a, b = -1 + 2 * (i + .5) / nu, (j + .5) / nv
            if a * a + b * b > 0.985:
                continue
            c = scene_fn(a, b, rnd)
            c = tuple(int(np.clip(v * f, 0, 255)) // 6 * 6 for v, f in zip(c, [rnd.uniform(.84, 1.12)] * 3))
            u, z = uc + a * r, zc + b * h
            g = cell * 0.46
            tilt = W.n + W.t * rnd.uniform(-.10, .10) + Z * rnd.uniform(-.10, .10)
            q = [(u - g, z - g), (u + g, z - g), (u + g, z + g), (u - g, z + g)]
            P = [W.p(x, d, y) for x, y in q]
            byc.setdefault(c, ([], []))
            for k in (0, 1, 2, 0, 2, 3):
                byc[c][0].append(P[k])
                byc[c][1].append(tilt)
    for c, (P, N) in byc.items():
        G.add("Enamel", P, N, c, 0.28, False)
    W.plate(arch(uc, r, zc, zc, 24, h), (), d + 0.004, (150, 138, 116), 0.8, "Enamel", False)


def clouds(a, b, rnd):
    s = math.sin(a * 9 + 3 * math.sin(b * 7)) + math.sin(b * 23 + a * 5) * 0.7
    return ((176, 184, 190), (208, 212, 212), (142, 156, 170), (228, 228, 222))[int((s + 1.7) * 1.18) % 4]


def figure(a, b, x, y, h, robe, cloak):
    """A standing figure at (x, y), h tall: halo, head, robe in folds."""
    da, db = (a - x) * 0.97, b - y
    if not -0.02 <= db <= h * 1.16:
        return None
    hy = db - h * 0.9
    rr = math.hypot(da, hy)
    if rr < h * .085:
        return (206, 158, 118) if hy < h * .03 else (96, 62, 40)
    if rr < h * .15:
        return (248, 216, 120) if rr < h * .13 else (150, 84, 36)
    if db < h * .82:
        half = h * (.19 - .07 * (db / h))
        if abs(da) < half:
            fold = math.sin((da / half) * 7 + db * 9)
            c = cloak if (da / half + 0.35 * math.sin(db * 6)) > 0.15 else robe
            return tuple(v * (0.82 + 0.2 * (fold > 0)) for v in c)
    return None


def scene_ascension(a, b, rnd):
    robes = [((178, 42, 40), (150, 30, 36)), ((60, 120, 66), (188, 150, 60)), ((170, 44, 60), (196, 60, 60)), ((56, 96, 176), (88, 130, 200)), ((192, 118, 50), (170, 92, 40)), ((58, 128, 70), (40, 104, 60))]
    for i, (r, c) in enumerate(robes):
        f = figure(a, b, -.24 + i * .115, .24 + .015 * (i % 2), .44, r, c)
        if f:
            return f
    edge = .30 + .20 * abs(a) + .07 * math.sin(a * 11)
    if b < edge or (a < -.45 and b < .72 - .3 * (a + 1)):
        return clouds(a, b, rnd)
    return GOLD[int(rnd.randint(4))] if a > -.2 else tuple(v * .86 for v in GOLD[int(rnd.randint(4))])


def scene_christ(a, b, rnd):
    da, db = a, b - .08
    hy = b - .74
    rr = math.hypot(a, hy)
    if rr < .078:                                                            # a pale face framed by hair and a short beard
        if math.hypot(a / .046, (hy + .004) / .060) < 1:
            return (150, 104, 72) if hy < -.040 else (224, 182, 146)
        return (128, 86, 58)
    if rr < .150:
        return (252, 228, 150) if rr < .130 else (206, 128, 58)
    if 0 <= db < .62:
        half = .24 - .16 * (db / .62) + .05 * (db < .12)
        if abs(a) < half:
            return (222, 220, 210) if abs(a) < .05 + .02 * math.sin(db * 12) else ((52, 88, 168) if math.sin(a * 34 + db * 11) > -.2 else (38, 66, 138))
    if .44 < b < .62 and abs(a) < .30 - (b - .44):
        return (66, 104, 184)
    if b < .20 + .22 * a * a + .05 * math.sin(a * 13):
        return clouds(a, b, rnd)
    ray = math.atan2(b - .55, a)
    if math.sin(ray * 14 + .5) > .1:
        return GOLD[int(rnd.randint(4))]
    return ((206, 120, 50), (188, 98, 44))[int(rnd.randint(2))] if b > .3 else (120, 150, 176)


def scene_pentecost(a, b, rnd):
    cols = [((170, 50, 44), (200, 90, 50)), ((60, 90, 160), (90, 120, 180)), ((190, 140, 60), (160, 110, 50)), ((70, 120, 80), (110, 150, 90)), ((150, 60, 110), (120, 50, 90)), ((196, 178, 140), (150, 130, 100))]
    for row, (y, n, hh) in enumerate(((.14, 8, .36), (.34, 6, .34))):
        for i in range(n):
            x = (-.70 + 1.40 * i / (n - 1)) * (1 - .22 * row)
            f = figure(a, b, x, y, hh, *cols[(i * 5 + row * 2) % 6])
            if f:
                return f
    if b < .16 + .08 * math.sin(a * 10):
        return clouds(a, b, rnd)
    r = math.hypot(a, b - .92)
    if r < .09:
        return (240, 240, 236)
    if math.sin(math.atan2(b - .92, a) * 18) > .55 and r < .5:
        return (214, 104, 44)
    g = GOLD[int(rnd.randint(4))]
    return g if b > .5 else tuple(v * .8 for v in g)


# --- The west front --------------------------------------------------------------------------------------------
FL = T.FLOOR
GW = Wall((0, T.GABLE_Y), (0, -1))          # the gable's face: u = x
PW = Wall((0, T.PORCH_Y), (0, -1))          # the porch's
TOP = lambda u: 20.02 - 0.5 * abs(u)        # the underside of the coping's cap
MID = lambda u: 17.55 - 0.565 * abs(u)      # the top of the lower raking moulding


def rose():
    """The window: two rings of tracery behind the great cross."""
    c, z = (0.0, T.ROSE_Z), T.ROSE_Z
    GW.ring(0, z, [(2.42, -0.30), (2.46, -0.12), (2.50, -0.02), (2.50, 0.05), (2.55, 0.05), (2.57, 0.10), (2.62, 0.08), (2.64, 0.05), (2.66, 0.10),
                   (2.88, 0.10), (2.90, 0.15), (2.97, 0.15), (2.99, 0.10), (2.99, 0.0)], 0, 2 * PI, 72)
    leaf_band(GW, 0, z, 2.675, 0.185, 0.20, 0, 2 * PI, 0.085, .10)
    k = 150
    for i in range(k):                                                       # the bead moulding inside it
        a = 2 * PI * i / k
        GW.box(2.525 * math.cos(a) - .016, 2.525 * math.cos(a) + .016, -0.075, -0.045, z + 2.525 * math.sin(a) - .016, z + 2.525 * math.sin(a) + .016, TRIM, 0.12)
    holes, rc, rr = [], 2.045, 0.372
    for i in range(16):
        a = PI / 2 + i * PI / 8
        u, v = rc * math.cos(a), z + rc * math.sin(a)
        if i % 2:
            holes.append(foil(u, v, rr * 1.02, 4, a + PI / 4))
        else:
            corner = [(u + rr * 1.0 * math.cos(a + q * PI / 2 + PI / 4), v + rr * 1.0 * math.sin(a + q * PI / 2 + PI / 4)) for q in range(4)]
            for q in range(4):
                holes.append(lens(corner[q], corner[(q + 1) % 4], 0.185))
            s = 0.075
            holes.append(np.array([(u + s * math.cos(a + q * PI / 2), v + s * math.sin(a + q * PI / 2)) for q in range(4)]))
        b = a + PI / 16                                                      # the little triangles between the circles
        for rad, sz in ((2.335, 0.082), (1.755, 0.066)):
            p = np.array([rad * math.cos(b), z + rad * math.sin(b)])
            t = b if rad > 2 else b + PI
            holes.append(ccw([p + sz * np.array([math.cos(t + g), math.sin(t + g)]) for g in (PI, PI / 3 * 0.8, -PI / 3 * 0.8)]))
    d0, d1 = 0.10, 0.34
    inner = disc(0, z, 1.60, 64)
    GW.plate(disc(0, z, 2.47, 72), holes + [inner], d0, TRIM, 0.12)
    for h in holes:
        GW.rim(h, d0, d1, TRIM, 0.22)
        c0 = h.mean(0)
        if len(h) > 4:
            GW.mould(np.array(ccw(h)), [(0.0, -d0), (0.006, -d0 + 0.030), (0.026, -d0 + 0.030), (0.036, -d0)], TRIM, 0.12, True)
    GW.rim(inner, d0, d1, TRIM, 0.2)
    GW.ring(0, z, [(1.60, -d0), (1.60, -d0 + .05), (1.68, -d0 + .05), (1.70, -d0)], 0, 2 * PI, 64)
    for step, w, up in ((2, .085, .0), (3, .060, .012)):                     # the star: two squares and the long chords
        for i in range(8):
            a, b = i * PI / 4, (i + step) * PI / 4
            GW.bar((1.61 * math.cos(a), z + 1.61 * math.sin(a)), (1.61 * math.cos(b), z + 1.61 * math.sin(b)), w, d0 + .02 + up + .003 * (i % 2), d1, TRIM, .14)
    GW.plate(disc(0, z, 2.47, 48), (), d1 - 0.01, (42, 48, 66), lit_room(False), "Glass")
    for q in range(-9, 10):                                                  # leads
        s = q * 0.25
        h = math.sqrt(max(0, 2.4 ** 2 - s * s))
        GW.box(s - .008, s + .008, d1 - .03, d1 - .012, z - h, z + h, (62, 66, 76), .5, "Enamel")
        GW.box(-h, h, d1 - .03, d1 - .012, z + s - .008, z + s + .008, (62, 66, 76), .5, "Enamel")
    latin_cross(GW, 0, 7.7, 5.30, 1.63, .74, -.26, .30, .15, (11.32 - 7.7) / 5.30)
    q = .25
    GW.slab([(-q, 7.75), (q, 7.75), (q, 11.32 - q), (1.36, 11.32 - q), (1.36, 11.32 + q), (q, 11.32 + q), (q, 12.78), (-q, 12.78), (-q, 11.32 + q), (-1.36, 11.32 + q),
             (-1.36, 11.32 - q), (-q, 11.32 - q)], (), -.285, -.26, tone(TRIM, 1.01), .1)


def west_gable():
    hw = 6.45
    z0 = 6.4
    band = [(-6.17, MID(6.17)), (0, MID(0)), (6.17, MID(6.17)), (6.17, TOP(6.17) - .05), (0, TOP(0) - .05), (-6.17, TOP(6.17) - .05)]
    side = [rect(s * 4.475 - 1.735, s * 4.475 + 1.735, 7.72, 9.45) for s in (-1, 1)]
    a = np.linspace(PI + 0.659, 2 * PI - 0.659, 21)
    under = np.concatenate([[(2.238, 7.05)], np.stack([2.83 * np.cos(a), T.ROSE_Z + 2.83 * np.sin(a)], 1)[::-1], [(-2.238, 7.05)]])
    GW.plate([(-hw, z0), (hw, z0), (hw, TOP(hw)), (0, TOP(0)), (-hw, TOP(hw))], [band, disc(0, T.ROSE_Z, 2.5, 72), under] + side, 0, CREAM, 0.12)
    # its back, seen over the nave's roof
    GW.moved(0.75).plate([(-hw, 13.0), (hw, 13.0), (hw, TOP(hw)), (0, TOP(0)), (-hw, TOP(hw))], (), 0, CREAM, 0.2)
    back = Wall((0, T.GABLE_Y + 0.62), (0, 1))
    back.plate([(-hw, 13.0), (hw, 13.0), (hw, TOP(hw)), (0, TOP(0)), (-hw, TOP(hw))], (), 0, CREAM, 0.2)
    # the raked blind arcade: twelve arches a side and a niche in the middle
    p = (6.16 - 0.42) / 12
    for s in (-1, 1):
        us = [s * (0.42 + p * (i + .5)) for i in range(12)]
        ar = sorted((u, p * 0.33, TOP(u) - 0.33 - p * .33) for u in us)
        arcade(GW, ar, lambda u: TOP(u) - .05, MID, 0.30, 0.058)
    GW.plate([(-.42, MID(.42)), (0, MID(0)), (.42, MID(.42)), (.42, TOP(.42)), (0, TOP(0)), (-.42, TOP(.42))], [arch(0, .17, 17.75, 19.05)], 0.0, TRIM, .12)
    niche(GW, 0, .17, 17.75, 19.05, 0.26)
    # the raking mouldings, the coping and the cross
    path = [(-6.3, MID(6.3) - .34), (0, MID(0) - .34), (6.3, MID(6.3) - .34)]
    GW.mould(path, [(0, 0), (.02, .05), (.08, .07), (.10, .11), (.24, .11), (.27, .20), (.34, .20), (.37, 0)], TRIM, .12)
    for s in (-1, 1):
        dentils(GW, (s * 6.2, MID(6.2) - .17), (0, MID(0) - .17), .09, .10, .19, .145)
        dentils(GW, (s * 6.2, TOP(6.2) + .03), (0, TOP(0) + .03), .10, .11, .24, .09)
    path = [(-6.45, TOP(6.45)), (0, TOP(0)), (6.45, TOP(6.45))]
    GW.mould(path, [(-.02, 0), (0, .10), (.06, .14), (.08, .20), (.20, .20), (.23, .16)], TRIM, .15)
    for s in (-1, 1):
        q = [(0, .23), (6.45, .23)]
        G.quad("Stucco", [(s * 6.45, T.GABLE_Y - .16, TOP(6.45) + .257), (0, T.GABLE_Y - .16, TOP(0) + .257), (0, T.GABLE_Y + .72, TOP(0) + .257), (s * 6.45, T.GABLE_Y + .72, TOP(6.45) + .257)], Z, TRIM, .45)
        G.quad("Stucco", [(s * 6.45, T.GABLE_Y + .72, TOP(6.45) + .257), (0, T.GABLE_Y + .72, TOP(0) + .257), (0, T.GABLE_Y + .72, TOP(0)), (s * 6.45, T.GABLE_Y + .72, TOP(6.45))], Y, TRIM, .3)
    cy = T.GABLE_Y + .2
    solid("Stucco", [(-.50, cy - .40), (.50, cy - .40), (.50, cy + .40), (-.50, cy + .40)], 19.7, 20.38, TRIM, .2)
    solid("Stucco", [(-.30, cy - .27), (.30, cy - .27), (.30, cy + .27), (-.30, cy + .27)], 20.38, 20.70, TRIM, .2)
    for w, zz in ((Wall((0, cy - .12), (0, -1)), 1), (Wall((0, cy + .12), (0, 1)), 1)):
        latin_cross(w, 0, 20.66, 2.34, .66, .24, 0, .12, .055, .70)
    # the glazed colonnades either side of the rose
    for s in (-1, 1):
        uc = s * 4.475
        p = 3.44 / 7
        ar = [(uc - 1.72 + p * (i + .5), p * .33, 9.02) for i in range(7)]
        glass = (2, 3, 4, 5, 6) if s < 0 else (0, 1, 2, 3, 4)
        arcade(GW, ar, lambda u: 9.45, lambda u: 7.72, .32, .062, glazed=glass)
        GW.mould([(uc - 1.95, 9.45), (uc + 1.95, 9.45)], [(0, 0), (.02, .06), (.09, .08), (.11, .13), (.19, .13), (.23, 0)], TRIM, .15)
        GW.mould([(uc - 1.95, 7.55), (uc + 1.95, 7.55)], [(0, 0), (.03, .09), (.13, .13), (.17, 0)], TRIM, .2)
    # blind colonnettes under the rose
    p = 4.5 / 9
    circ = lambda u: T.ROSE_Z - math.sqrt(max(0.01, 2.83 ** 2 - min(abs(u), 2.8) ** 2))
    ar = [(-2.25 + p * (i + .5), p * .30, circ(-2.25 + p * (i + .5)) - .30) for i in range(9)]
    arcade(GW, ar, lambda u: circ(u) + .12, lambda u: 7.05, .30, .055)
    rose()


def niche(W, uc, hw, z0, zs, depth, colour=SHADE):
    """An arched niche (its hole already cut) with a moulded edge."""
    loop = arch(uc, hw, z0, zs)
    W.rim(loop, 0, depth, TRIM, .2)
    W.plate(loop, (), depth, colour, .35)
    hood(W, uc, hw, zs, z0, .10, .05)


def porch():
    """The three-arched porch: the arches, the mosaics, the lintel, the columns and the glass doors."""
    fr, hw = 0.55, 6.32
    doors = [(-4.36, 1.13, 4.36), (0.0, 1.50, 4.30), (4.36, 1.13, 4.36)]
    top = lambda u: 6.42 + max(0.0, (2.0 - abs(u)) * 0.6)
    zl = 4.15
    outer = [(-hw, zl), (hw, zl), (hw, top(hw)), (2.0, top(2.0)), (0, top(0)), (-2.0, top(2.0)), (-hw, top(hw))]
    heads = []
    for uc, r, zs in doors:
        a = np.linspace(0, PI, 29)
        heads.append(np.concatenate([[(uc - r, zl + .004), (uc + r, zl + .004)], np.stack([uc + r * np.cos(a), zs + r * np.sin(a)], 1)]))
    PW.plate(outer, heads, 0, CREAM, .1)
    scenes = [scene_ascension, scene_christ, scene_pentecost]
    for (uc, r, zs), h, sc in zip(doors, heads, scenes):
        big = r > 1.3
        band = .33 if big else .30
        PW.rim(h, 0, .30, TRIM, .14)
        PW.ring(uc, zs, [(r, 0), (r, .05), (r + .03, .07), (r + .05, .045), (r + band - .05, .045), (r + band - .03, .09), (r + band, .09), (r + band + .02, 0)], 0, PI, 40)
        leaf_band(PW, uc, zs, r + .055, band - .10, .155 if big else .15, 0, PI, .046)
        for s in (-1, 1):                                                    # the stilts below the springing
            u0, u1 = sorted((uc + s * r, uc + s * (r + band)))
            PW.box(u0, u1, -.045, 0, zl, zs, TRIM, .12)
        if big:                                                              # an inner order with a bead moulding
            loop1 = np.concatenate([[(uc - 1.27, zl), (uc + 1.27, zl)], [(uc + 1.27 * math.cos(t), zs + 1.27 * math.sin(t)) for t in np.linspace(0, PI, 29)]])
            PW.plate(h, [loop1 + np.array([0, .006])], .22, TRIM, .14)
            PW.ring(uc, zs, [(1.27, -.22), (1.27, -.17), (1.33, -.15), (1.36, -.19), (1.40, -.19), (1.43, -.16), (1.49, -.22)], 0, PI, 36)
            for i in range(44):
                t = PI * (i + .5) / 44
                u, z = uc + 1.38 * math.cos(t), zs + 1.38 * math.sin(t)
                PW.box(u - .017, u + .017, .155, .19, z - .017, z + .017, TRIM, .12)
            PW.rim(loop1, .22, .55, TRIM, .2)
            PW.plate(loop1, (), .55, TRIM, .12)
        else:
            PW.rim(h, .30, .55, TRIM, .2)
            PW.plate(h, (), .55, TRIM, .12)
        zc = 4.42
        PW.ring(uc, zc, [(.96, -.55), (.96, -.53), (.985, -.525), (1.01, -.55)], 0, PI, 32)
        PW.box(uc - 1.0, uc + 1.0, .50, .55, zc - .05, zc, TRIM, .14)
        mosaic(PW, uc, zc, .955, .955, .542, sc)
        # the plain lintel over the doors, its rope moulding and its row of stars
        a0, a1 = uc - 1.02, uc + 1.02
        PW.box(a0 - .4, a1 + .4, .10, .6, 3.66, 4.06, TRIM, .12)
        PW.mould([(a0 - .4, 4.0), (a1 + .4, 4.0)], [(0, -.10), (.02, -.05), (.05, -.02), (.11, -.02), (.14, -.05), (.155, -.30)], TRIM, .14)
        G.quad("Stucco", [PW.p(a0 - .3, .05, 4.155), PW.p(a1 + .3, .05, 4.155), PW.p(a1 + .3, .56, 4.155), PW.p(a0 - .3, .56, 4.155)], Z, TRIM, .4)
        for i in range(6):
            PW.slab(foil(a0 + (a1 - a0) * (i + .5) / 6, 3.84, .032, 4, 0, 5), (), .08, .10, (120, 104, 90), .3)
        G.quad("Stucco", [PW.p(a0 - .4, .10, 3.66), PW.p(a1 + .4, .10, 3.66), PW.p(a1 + .4, .7, 3.66), PW.p(a0 - .4, .7, 3.66)], -Z, TRIM, .3)
        door(uc, 1.0, FL, 3.62, .70)
    # the entablature over each group of columns, carved, and the wall behind them
    groups = [(-6.32, -5.36, (-6.10, -5.60)), (-3.33, -1.26, (-3.02, -2.27, -1.55)), (1.26, 3.33, (1.55, 2.27, 3.02)), (5.36, 6.32, (5.60, 6.10))]
    for gi, (a, b, cols) in enumerate(groups):
        PW.box(a, b, -.16, .6, 3.66, 4.04, TRIM, .12)
        G.quad("Stucco", [PW.p(a, -.16, 3.66), PW.p(b, -.16, 3.66), PW.p(b, .55, 3.66), PW.p(a, .55, 3.66)], -Z, TRIM, .3)
        PW.mould([(a, 3.98), (b, 3.98)], [(0, .16), (.02, .20), (.05, .235), (.12, .235), (.15, .20), (.175, 0)], TRIM, .16)
        k = int((b - a) / .07)
        for i in range(k):                                                   # the rope on it
            u = a + (b - a) * (i + .5) / k
            PW.bar((u - .025, 4.03), (u + .025, 4.10), .022, -.25, -.23, TRIM, .12)
        PW.mould([(a, 3.66), (b, 3.66)], [(0, .16), (0, .185), (.045, .185), (.06, .16)], TRIM, .12)
        subjects = {0: ("cross", "ox"), 1: ("text", "lion", "ox"), 2: ("eagle", "lion", "text"), 3: ("ox", "cross")}[gi]
        PWb = PW.moved(-.16)
        for u, sb in zip(cols, subjects):
            relief(PWb, u - .20, u + .20, 3.74, 3.965, beast(sb), .035, 26, 20)
        PW.plate(rect(a - .02, b + .02, FL - .1, 3.70), (), .50, CREAM, .16)
        for s, u in ((-1, a), (1, b)):                                       # the jambs beside the doors
            if abs(u) < 6.3:
                G.quad("Stucco", [PW.p(u, .5, FL), PW.p(u, .8, FL), PW.p(u, .8, 3.7), PW.p(u, .5, 3.7)], PW.t * s, TRIM, .2)
        PWr = PW.moved(.50)
        for z in (FL + .62, FL + .86):
            PWr.mould([(a, z), (b, z)], [(0, 0), (.015, .03), (.055, .03), (.075, 0)], TRIM, .2)
        for u in cols:
            y = T.PORCH_Y + .13
            solid("Stucco", [(u - .235, y - .235), (u + .235, y - .235), (u + .235, y + .235), (u - .235, y + .235)], FL - .1, FL + .20, TRIM, .3)
            solid("Stucco", [(u - .19, y - .19), (u + .19, y - .19), (u + .19, y + .19), (u - .19, y + .19)], FL + .20, FL + .66, TRIM, .2)
            solid("Stucco", [(u - .20, y - .20), (u + .20, y - .20), (u + .20, y + .20), (u - .20, y + .20)], FL + .66, FL + .72, TRIM, .2,
                  plan1=[(u - .24, y - .24), (u + .24, y - .24), (u + .24, y + .24), (u - .24, y + .24)])
            solid("Stucco", [(u - .24, y - .24), (u + .24, y - .24), (u + .24, y + .24), (u - .24, y + .24)], FL + .72, FL + .77, TRIM, .3)
            corinthian((u, y), .142, FL + .77, 3.66)
    for s in (-1, 1):                                                        # vine strips beside the middle door
        u0, u1 = sorted((s * 1.0, s * 1.28))
        PW.box(u0, u1, .56, .82, FL - .1, 3.68, TRIM, .16)
        relief(PW.moved(.56), s * 1.14 - .085, s * 1.14 + .085, 1.55, 3.50, beast("vine"), .03, 10, 60)
    # the coping, and the little winged corbels
    path = [(-hw, top(hw)), (-2.0, top(2.0)), (0, top(0)), (2.0, top(2.0)), (hw, top(hw))]
    PW.mould(path, [(-.16, 0), (-.14, .04), (-.06, .05), (-.04, .10), (.10, .10), (.13, .14), (.20, .14), (.23, .08)], TRIM, .16)
    q = np.array(path)
    for a, b in zip(q[:-1], q[1:]):
        G.quad("Stucco", [PW.p(a[0], -.10, a[1] + .23), PW.p(b[0], -.10, b[1] + .23), PW.p(b[0], .32, b[1] + .23), PW.p(a[0], .32, a[1] + .23)], Z, TRIM, .5)
        G.quad("Stucco", [PW.p(a[0], .32, a[1] + .23), PW.p(b[0], .32, b[1] + .23), PW.p(b[0], .32, 6.0), PW.p(a[0], .32, 6.0)], Y, CREAM, .3)
    for s in (-1, 1):
        u = s * 2.45
        solid("Stucco", [(u - .11, T.PORCH_Y - .14), (u + .11, T.PORCH_Y - .14), (u + .11, T.PORCH_Y), (u - .11, T.PORCH_Y)], 5.18, 5.23, TRIM, .2)
        lathe("Stucco", (u, T.PORCH_Y - .06), [(.03, 5.02), (.06, 5.08), (.09, 5.18)], TRIM, .2, 8)
        lathe("Stucco", (u, T.PORCH_Y - .08), [(.05, 5.23), (.075, 5.30), (.06, 5.40), (.035, 5.44), (.045, 5.49), (.0, 5.54)], TRIM, .2, 8)
        for k in (-1, 1):
            acanthus((u + k * .045, T.PORCH_Y - .05, 5.28), Z * .92 + X * k * .4, -Y, .30, .10, .15)
    # the lean-to roof behind the parapet
    for x0, x1 in ((-6.3, -2.72), (2.72, 6.3)):
        metal([(x0, T.PORCH_Y + .3, 6.55), (x1, T.PORCH_Y + .3, 6.55), (x1, T.GABLE_Y, 7.55), (x0, T.GABLE_Y, 7.55)], (x0, T.PORCH_Y + .3, 6.55), (x1, T.PORCH_Y + .3, 6.55))
    metal([(-2.3, T.PORCH_Y + .3, 6.7), (2.3, T.PORCH_Y + .3, 6.7), (2.3, T.GABLE_Y, 7.05), (-2.3, T.GABLE_Y, 7.05)], (-2.3, T.PORCH_Y + .3, 6.7), (2.3, T.PORCH_Y + .3, 6.7))
    # the raking buttresses either side of the rose, and the small floodlights on them
    for s in (-1, 1):
        for x0, x1, zt in ((2.32, 2.70, 8.75),):
            a, b = sorted((s * x0, s * x1))
            prof = [(T.GABLE_Y, 6.4), (T.PORCH_Y + .1, 6.4), (T.PORCH_Y + .1, 6.98), (T.PORCH_Y + .45, 7.02), (T.GABLE_Y, zt)]
            fin(a, b, prof)
        lathe("Enamel", (s * 3.6, T.PORCH_Y + .2, 0), [(.05, 6.68), (.05, 6.84)], IRON, .5, 8)
        tube("Enamel", [(s * 3.6, T.PORCH_Y + .12, 6.84), (s * 3.55, T.PORCH_Y + .36, 7.02)], .065, IRON, .5, 8)


def fin(x0, x1, prof, colour=CREAM, cope=True):
    """A wall across the front, x0..x1 thick, its outline prof in (y, z); its sloping top coped."""
    for x, n in ((x0, -1), (x1, 1)):
        w = Wall((x, 0), (n, 0))
        q = [(y * n, z) for y, z in prof]
        w.plate(q, (), 0, colour, .14)
    q = ccw(prof)
    for a, b in zip(q, np.roll(q, -1, 0)):
        m = np.array([0, b[1] - a[1], -(b[0] - a[0])])
        if m[2] < -.5 * np.linalg.norm(m):
            continue
        G.quad("Stucco", [(x0, *a), (x1, *a), (x1, *b), (x0, *b)], m, colour, .3)
        if cope and m[2] > .3 * np.linalg.norm(m):
            k = m / np.linalg.norm(m)
            o = .045
            lo, hi = (x0 - o, x1 + o)
            top = [np.array((lo, *a)) + k * .09, np.array((hi, *a)) + k * .09, np.array((hi, *b)) + k * .09, np.array((lo, *b)) + k * .09]
            G.quad("Stucco", top, m, TRIM, .45)
            for i, j, d in ((0, 3, -X), (1, 2, X)):
                G.quad("Stucco", [top[i], top[j], top[j] - k * .13, top[i] - k * .13], d, TRIM, .2)
            e = (np.array((0, *a)) - np.array((0, *b)))
            for i, j, d in ((0, 1, e), (3, 2, -e)):
                G.quad("Stucco", [top[i], top[j], top[j] - k * .13, top[i] - k * .13], d, TRIM, .2)


def door(uc, hw, z0, z1, d):
    """A pair of glass doors in aluminium, the church's lit vestibule behind them."""
    W_ = PW.moved(d)
    W_.plate(rect(uc - hw, uc + hw, z0, z1), (), .05, (56, 64, 70), lit_room(True), "Glass")
    f = .055
    al = T.ALU
    W_.slab(rect(uc - hw - .02, uc + hw + .02, z0, z1 + .06), [rect(uc - hw + f, uc + hw - f, z0 + .02, z1 - f)], -.05, .06, al, .32, "Enamel")
    for s in (-1, 1):
        a, b = sorted((uc + s * .012, uc + s * (hw - f)))
        W_.slab(rect(a, b, z0 + .02, z1 - f), [rect(a + .055, b - .055, z0 + .17, z1 - f - .07)], -.01, .045, al, .32, "Enamel")
        u = uc + s * .13
        tube("Enamel", [W_.p(u, -.09, z0 + .75), W_.p(u, -.09, z0 + 1.65)], .016, (214, 214, 212), .25, 8)
        for z in (z0 + .85, z0 + 1.55):
            tube("Enamel", [W_.p(u, -.09, z), W_.p(u, 0, z)], .010, (214, 214, 212), .25, 6)
    box("Stucco", (uc - hw - .05, T.PORCH_Y + d - .15, z0 - .1), (uc + hw + .05, T.PORCH_Y + d + .1, z0 + .015), (150, 148, 142), .3, "yZ")


def front_piers():
    """The low niche piers at the porch's ends and the turrets over them."""
    for s in (-1, 1):
        x0, x1 = sorted((s * 6.28, s * 8.40))
        xc = (x0 + x1) / 2
        y0, y1 = T.PIER_Y, T.GABLE_Y + .5
        w = Wall((xc, y0), (0, -1))
        h = (x1 - x0) / 2
        # the battered base with its sloped top moulding
        o = .10
        solid("Stucco", [(x0 - o, y0 - o), (x1 + o, y0 - o), (x1 + o, y1), (x0 - o, y1)], -.3, 3.62, CREAM, .2, top=False)
        solid("Stucco", [(x0 - o, y0 - o), (x1 + o, y0 - o), (x1 + o, y1), (x0 - o, y1)], 3.62, 4.12, TRIM, .2, top=False, plan1=[(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
        solid("Stucco", [(x0 - o - .06, y0 - o - .06), (x1 + o + .06, y0 - o - .06), (x1 + o + .06, y1), (x0 - o - .06, y1)], -.3, .95, CREAM, .3)
        # the shaft: a sunk middle panel between two strips, the niche, the gable
        gable = [(-h, 4.12), (h, 4.12), (h, 8.72), (0, 9.28), (-h, 8.72)]
        panel = rect(-.52, .52, 4.30, 8.40)
        w.plate(gable, [arch(0, .52, 4.30, 8.10)], 0, CREAM, .12)
        w.rim(arch(0, .52, 4.30, 8.10), 0, .09, TRIM, .14)
        w.plate(arch(0, .52, 4.30, 8.10), [arch(0, .36, 6.72, 8.06)], .09, CREAM, .12)
        loop = arch(0, .36, 6.72, 8.06)
        w.rim(loop, .09, .50, TRIM, .25)
        w.plate(loop, (), .50, SHADE, .35)
        w.moved(.5).slab(arch(0, .15, 6.72, 8.02), (), -.035, 0, tone(SHADE, .86), .4)
        w.moved(.09).ring(0, 8.06, [(.36, 0), (.36, .03), (.42, .04), (.45, 0)], 0, PI, 20)
        w.mould([(-.52, 6.50), (.52, 6.50)], [(0, -.09), (.03, -.03), (.10, 0.02), (.15, .02), (.18, -.09)], TRIM, .2)
        for k in (-1, 1):
            latin_cross(w, k * .78, 6.55, .34, .12, .07, -.02, 0, .02, .62)
        path = [(-h - .05, 8.72), (0, 9.28), (h + .05, 8.72)]
        w.mould(path, [(-.12, 0), (-.10, .05), (0, .07), (.03, .12), (.13, .12), (.16, .06)], TRIM, .2)
        for k in (-1, 1):
            G.quad("Stucco", [(xc + k * (h + .08), y0 - .1, 8.86), (xc, y0 - .1, 9.46), (xc, y1, 9.46), (xc + k * (h + .08), y1, 8.86)], Z + X * k * .4, TRIM, .45)
            ws = Wall((xc + k * h, 0), (k, 0))
            a, b = sorted((k * y0, k * y1))
            ws.plate([(a, 4.12), (b, 4.12), (b, 8.74), (a, 8.74)], (), 0, CREAM, .16)
            ws.mould([(a, 8.62), (b, 8.62)], [(0, 0), (.02, .05), (.10, .07), (.14, .10), (.24, .10)], TRIM, .2)
        turret(s, T.TURRET_Y, -1)
    # the sign on the north pier, the plaque on the south
    sg = Wall((-7.34, T.PIER_Y - .1), (0, -1))
    sg.slab(rect(-.53, .53, 1.42, 3.36), (), -.05, 0, T.NAVY, .4, "Enamel")
    sg.slab(rect(-.56, .56, 1.39, 3.39), [rect(-.52, .52, 1.43, 3.35)], -.065, 0, (60, 62, 74), .4, "Enamel")
    wh = (236, 236, 240)
    shield = [(0, 2.88), (.10, 2.98), (.15, 3.12), (.15, 3.28), (-.15, 3.28), (-.15, 3.12), (-.10, 2.98)]
    sg.plate(shield, (), -.053, wh, .5, "Enamel", False)
    sg.box(-.025, .025, -.058, -.05, 2.91, 3.28, (188, 40, 46), .5, "Enamel")
    sg.box(-.15, .15, -.058, -.05, 3.10, 3.15, (188, 40, 46), .5, "Enamel")
    sg.box(-.15, -.025, -.057, -.05, 3.15, 3.28, (92, 150, 206), .5, "Enamel")
    text(sg, "TRINITY CATHEDRAL", 0, 2.72, .098, -.053, wh)
    text(sg, "AN EPISCOPAL COMMUNITY", 0, 2.64, .044, -.053, wh)
    for k, (t, z, sz) in enumerate((("SUNDAY WORSHIP", 2.44, .064), ("8:00 AM   HOLY EUCHARIST", 2.33, .048), ("10:30 AM   CHORAL EUCHARIST", 2.25, .048), ("6:00 PM   SANTA EUCARISTIA", 2.17, .048),
                                    ("WEDNESDAY WORSHIP", 1.98, .056), ("12:05 PM   HOLY EUCHARIST", 1.88, .046), ("www.trinitymiami.org", 1.55, .062))):
        text(sg, t, 0, z, sz, -.053, wh)
    pq = Wall((7.34, T.PIER_Y - .1), (0, -1))
    pq.slab(rect(-.30, .30, 2.05, 2.98), (), -.05, 0, (30, 30, 32), .4, "Enamel")
    pq.slab(rect(-.27, .27, 2.08, 2.95), [rect(-.255, .255, 2.095, 2.935)], -.058, -.05, (196, 160, 80), .35, "Enamel")
    latin_cross(pq, 0, 3.0, .26, .08, .03, -.04, 0, .015, .62, IRON)
    for t, z, sz in (("Trinity", 2.70, .15), ("Cathedral", 2.50, .12), ("1896", 2.26, .12)):
        text(pq, t, 0, z, sz, -.053, (222, 190, 110))


def turret(s, yf, fy, xin=6.30, xout=8.22, base_z=5.0):
    """A corner turret: a square shaft with stepped buttresses, a niche stage, a ledge and a chamfered cap.
    s: its side of the axis; yf: its front face; fy: which way that faces (-1 west, 1 east)."""
    x0, x1 = sorted((s * xin, s * xout))
    yb = yf - fy * 2.0
    ya, yz = sorted((yf, yb))
    xc, yc, h = (x0 + x1) / 2, (ya + yz) / 2, (x1 - x0) / 2
    hd = (yz - ya) / 2
    # the two faces seen from outside have sunk panels between strips; the others are plain
    for w, half, deco in ((Wall((xc, yf), (0, fy)), h, True), (Wall((xc + s * h, yc), (s, 0)), hd, True),
                          (Wall((xc, yb), (0, -fy)), h, False), (Wall((xc - s * h, yc), (-s, 0)), hd, False)):
        full = [(-half, base_z), (half, base_z), (half, 16.55), (-half, 16.55)]
        if not deco:
            w.plate(full, (), 0, CREAM, .16)
            continue
        slot = rect(-.40, .40, 8.6, 14.05)
        nh = arch(0, .24, 14.55, 15.95)
        w.plate(full, [slot, arch(0, .40, 14.38, 15.95)], 0, CREAM, .12)
        w.rim(slot, 0, .16, TRIM, .2)
        w.plate(slot, (), .16, CREAM, .2)
        w.rim(arch(0, .40, 14.38, 15.95), 0, .07, TRIM, .16)
        w.plate(arch(0, .40, 14.38, 15.95), [nh], .07, TRIM, .14)
        w.rim(nh, .07, .34, TRIM, .3)
        w.plate(nh, (), .34, SHADE, .4)
        for k in (-1, 1):
            colonnette(w, k * .20, .12, .045, 14.55, 15.90, TRIM, 8)
            # the strips step out as buttresses below, with sloped shoulders
            a, b = sorted((k * .40, k * half))
            w.box(a, b, -.13, 0, base_z, 13.55, CREAM, .14)
            G.quad("Stucco", [w.p(a, -.13, 13.55), w.p(b, -.13, 13.55), w.p(b, 0, 14.15), w.p(a, 0, 14.15)], w.n + Z * .3, TRIM, .3)
            for u, sg in ((a, -1), (b, 1)):
                G.quad("Stucco", [w.p(u, -.13, 13.55), w.p(u, 0, 13.55), w.p(u, 0, 14.15)], w.t * sg, TRIM, .2)
    # the wider outer buttress, to z 13.45
    a, b = sorted((s * xout, s * (xout + .5)))
    cy = (yf - fy * .55, yf - fy * 1.45)
    c0, c1 = min(cy), max(cy)
    solid("Stucco", [(a, c0), (b, c0), (b, c1), (a, c1)], base_z, [13.45 if (x == b) == (s > 0) else 14.05 for x in (a, b, b, a)], CREAM, .16)
    # the ledge and the cap
    def ring(o, inset=0.0):
        return [(x0 - o, ya - o), (x1 + o, ya - o), (x1 + o, yz + o), (x0 - o, yz + o)]
    solid("Stucco", ring(0), 16.45, 16.60, TRIM, .2, plan1=ring(.09), top=False)
    solid("Stucco", ring(.09), 16.60, 16.74, TRIM, .3, top=False)

    def octagon(r, c):
        return [(xc - r, yc - c), (xc - c, yc - r), (xc + c, yc - r), (xc + r, yc - c), (xc + r, yc + c), (xc + c, yc + r), (xc - c, yc + r), (xc - r, yc + c)]
    o0, o1 = octagon(h + .09, h + .089), octagon(.74, .33)
    solid("Stucco", o0, 16.74, 17.08, TRIM, .45, plan1=o1, top=False)
    solid("Stucco", o1, 17.08, 17.88, CREAM, .2, top=False)
    solid("Stucco", octagon(.79, .35), 17.88, 17.98, TRIM, .3)
    solid("Stucco", octagon(.76, .33), 17.98, 18.12, TRIM, .5, plan1=octagon(.5, .2))
    for w in (Wall((xc, yc - .74), (0, -1)), Wall((xc, yc + .74), (0, 1)), Wall((xc - .74, yc), (-1, 0)), Wall((xc + .74, yc), (1, 0))):
        w.slab(foil(0, 17.42, .13, 4, PI / 4, 6), (), -.02, 0, TRIM, .15)
        w.slab(disc(0, 17.42, .05, 10), (), -.035, 0, TRIM, .15)


def aisle_fronts():
    """The aisles' west ends: half gables with a raked blind arcade, and the small canted bays before them."""
    for s in (-1, 1):
        zt = lambda x: 9.62 - .545 * (abs(x) - 8.3)
        w = Wall((0, T.GABLE_Y), (0, -1))
        a, b = sorted((s * 8.3, s * 10.25))
        q = [(a, 3.0), (b, 3.0), (b, zt(b)), (a, zt(a))]
        us = [s * (8.92 + .40 * i) for i in range(3)]
        us = sorted(us)
        opening = [(us[0] - .2, zt(us[0] - .2) - 1.72), (us[-1] + .2, zt(us[-1] + .2) - 1.72), (us[-1] + .2, zt(us[-1] + .2) - .28), (us[0] - .2, zt(us[0] - .2) - .28)]
        w.plate(q, [opening], 0, CREAM, .14)
        arcade(w, [(u, .13, zt(u) - .56) for u in us], lambda u: zt(u) - .28, lambda u: zt(u) - 1.72, .26, .05)
        path = [(a, zt(a)), (b, zt(b))]
        w.mould(path, [(-.10, 0), (-.08, .05), (0, .07), (.03, .12), (.15, .12), (.18, .06)], TRIM, .2)
        k = np.array([.545 * s, 0, 1.0])
        G.quad("Stucco", [(a, T.GABLE_Y - .1, zt(a) + .2), (b, T.GABLE_Y - .1, zt(b) + .2), (b, T.GABLE_Y + .4, zt(b) + .2), (a, T.GABLE_Y + .4, zt(a) + .2)], k, TRIM, .45)
        w.moved(.4).plate(q, (), 0, CREAM, .2)
        G.quad("Stucco", [(s * 10.25, T.GABLE_Y, 3), (s * 10.25, T.GABLE_Y + .4, 3), (s * 10.25, T.GABLE_Y + .4, zt(10.25) + .2), (s * 10.25, T.GABLE_Y, zt(10.25) + .2)], X * s, CREAM, .2)
        # the canted bay
        yw = T.GABLE_Y
        plan = [(s * 8.3, -2.6), (s * 9.42, -2.6), (s * 10.55, -1.72), (s * 10.55, yw)]
        lowp = [(s * 8.3, -2.68), (s * 9.46, -2.68), (s * 10.63, -1.77), (s * 10.63, yw)]
        for (p, q_), (l0, l1), wins in zip(zip(plan[:-1], plan[1:]), zip(lowp[:-1], lowp[1:]), (((.52, .30),), ((.72, .24),), ())):
            p, q_, l0, l1 = (np.array(v) for v in (p, q_, l0, l1))
            e = q_ - p
            L = np.linalg.norm(e)
            n = np.array([e[1], -e[0]]) / L * s
            wl = Wall((l0 + l1) / 2, n)
            up = Wall((p + q_) / 2, n)
            Ll = np.linalg.norm(l1 - l0)
            holes = [sash(wl, (c - .5) * Ll * (1 if s > 0 else -1) - hw_, (c - .5) * Ll * (1 if s > 0 else -1) + hw_, 2.10, 3.02, .12, 1, 2.98, rise=.07) for c, hw_ in wins]
            wl.plate(rect(-Ll / 2, Ll / 2, -.3, 3.42), holes, 0, CREAM, .2)
            G.quad("Stucco", [(*l0, 3.42), (*l1, 3.42), (*q_, 3.82), (*p, 3.82)], (*n, .4), TRIM, .3)
            up.plate(rect(-L / 2, L / 2, 3.82, 5.30), (), 0, CREAM, .14)
            up.mould([(-L / 2, 5.10), (L / 2, 5.10)], [(0, 0), (.02, .05), (.1, .07), (.13, .12), (.2, .12)], TRIM, .2)
            o = np.array(n) * .22
            A, B = (*(p + o), 5.42), (*(q_ + o), 5.42)
            top = (s * 9.0, yw, 6.62)
            top2 = (s * 8.3, yw, 6.62) if wins and wins[0][0] == .52 else top
            pts = [A, B, top] if top2 is top else [A, B, top, top2]
            metal(pts, A, B, pitch=.38)
            gutter(A, B, n)


# --- The nave and the aisles --------------------------------------------------------------------------------------
BAYS = [T.BAY0 + T.BAY * k for k in range(10)]
JOINTS = [T.BAY0 + T.BAY * (k + .5) for k in range(9)]


def frieze(W, u0, u1, z, pitch=.42):
    """The aisles' frieze: diamonds between two fillets, a small cornice over them."""
    W.mould([(u0, z), (u1, z)], [(0, 0), (.01, .04), (.05, .04), (.07, 0)], TRIM, .18)
    studs(W, (u0, z + .19), (u1, z + .19), .19, pitch, .05)
    dentils(W, (u0, z), (u1, z), .10, .09, pitch, .06)
    W.mould([(u0, z + .40), (u1, z + .40)], [(0, 0), (.02, .06), (.08, .08), (.11, .14), (.22, .14), (.24, .10)], TRIM, .2)


def sides():
    for s in (-1, 1):
        uy = lambda y: s * y
        W = Wall((s * T.NAVE_X, 0), (s, 0))
        y0, y1 = 0.6, 47.6
        a, b = sorted((uy(y0), uy(y1)))
        # the clerestory
        hw = 1.10
        holes = [lancets(W, uy(y), hw, 9.72, 11.88, 3, blind=k >= 8, night=.25) for k, y in enumerate(BAYS)]
        W.plate(rect(a, b, 8.9, 14.75), holes, 0, CREAM, .12)
        for k, y in enumerate(JOINTS):
            u = uy(y)
            W.box(u - .30, u + .30, -.12, 0, 9.2, 13.0, CREAM, .14)
            G.quad("Stucco", [W.p(u - .30, -.12, 13.0), W.p(u + .30, -.12, 13.0), W.p(u + .30, 0, 13.3), W.p(u - .30, 0, 13.3)], W.n + Z, TRIM, .3)
        corbels(W, a, b, 14.32, .42, .42)
        W.mould([(a, 14.32), (b, 14.32)], [(0, 0), (.03, .07), (.10, .09), (.14, .16), (.24, .16), (.40, .20)], TRIM, .2)
        ex = s * (T.NAVE_X + .30)
        gutter((ex, y0 - .4, 14.93), (ex, y1, 14.93), (s, 0))
        metal([(ex, y0 - .7, 14.93), (ex, y1 + .3, 14.93), (0, y1 + .3, T.NAVE_RIDGE), (0, y0 - .7, T.NAVE_RIDGE)], (ex, y0 - .7, 14.93), (ex, y1 + .3, 14.93))
        for k in (1, 3, 5, 7):
            u = uy(JOINTS[k] + .55)
            downpipe(W, u, 9.75, 14.8)
        # the aisle
        A = Wall((s * T.AISLE_X, 0), (s, 0))
        a, b = sorted((uy(-.4), uy(47.8)))
        holes = []
        skip = {0, 6} if s < 0 else {0, 6}
        for k, y in enumerate(BAYS):
            if k in skip:
                continue
            if k >= 8 and s < 0:
                holes.append(star_window(A, uy(y), 5.76, .55))
            elif k == 7 and s < 0:
                for i in range(4):
                    holes.append(sash(A, uy(y + 1.15 - i * .92) - .27, uy(y + 1.15 - i * .92) + .27, 2.15, 3.95, .22, 1, 3.93))
            else:
                holes.append(lancets(A, uy(y), 1.05, 2.42, 5.45, 2, night=.4))
        A.plate(rect(a, b, .72, 8.3), holes, 0, CREAM, .16)
        A.box(a, b, -.10, 0, -.3, .72, CREAM, .4)
        G.quad("Stucco", [A.p(a, -.10, .72), A.p(b, -.10, .72), A.p(b, 0, .82), A.p(a, 0, .82)], A.n + Z, TRIM, .4)
        for y in JOINTS:
            if 27.6 < y < 34.0:
                continue
            u = uy(y)
            A.box(u - .34, u + .34, -.14, 0, .72, 6.9, CREAM, .16)
            G.quad("Stucco", [A.p(u - .34, -.14, 6.9), A.p(u + .34, -.14, 6.9), A.p(u + .34, 0, 7.25), A.p(u - .34, 0, 7.25)], A.n + Z, TRIM, .3)
        frieze(A, a, b, 7.72)
        ex = s * (T.AISLE_X + .30)
        gutter((ex, -.4, T.AISLE_EAVE), (ex, 47.9, T.AISLE_EAVE), (s, 0))
        metal([(ex, -.4, T.AISLE_EAVE), (ex, 47.9, T.AISLE_EAVE), (s * T.NAVE_X, 47.9, 9.62), (s * T.NAVE_X, -.4, 9.62)], (ex, -.4, T.AISLE_EAVE), (ex, 47.9, T.AISLE_EAVE))
        for k in (1, 3, 7, 8):
            downpipe(A, uy(JOINTS[k] + .52), .15, 8.4)
    ridge_cap((0, -.1, T.NAVE_RIDGE + .02), (0, 47.9, T.NAVE_RIDGE + .02))


def star_window(W, uc, zc, r):
    """The round windows at the aisle's east end: a ring and a six-pointed tracery."""
    loop = disc(uc, zc, r, 32)
    W.rim(loop, 0, .34, CREAM, .25)
    W.ring(uc, zc, [(r, 0), (r, .05), (r + .10, .07), (r + .13, .10), (r + .21, .10), (r + .24, 0)], 0, 2 * PI, 40)
    holes = [foil(uc, zc, .19, 6, 0, 4)]
    for i in range(6):
        a = PI / 6 + i * PI / 3
        holes.append(foil(uc + .345 * math.cos(a), zc + .345 * math.sin(a), .135, 3, a, 6))
    W.plate(disc(uc, zc, r + .01, 32), holes, .16, TRIM, .14)
    for h in holes:
        W.rim(h, .16, .33, TRIM, .25)
    W.plate(loop, (), .33, T.GLASS, lit_room(False), "Glass")
    return loop


def gable_hood(W, uc, z, w, out, roof=COPPER, rise=.42, board=(150, 82, 52), carved=True):
    """A small gabled copper hood on brackets over a door: carved bargeboards, a timber soffit."""
    f = lambda u, d, zz: W.p(uc + u, -d, zz)
    for s in (-1, 1):
        pts = [f(s * w, 0, z), f(s * w, out, z), f(0, out, z + rise), f(0, 0, z + rise)]
        metal(pts, pts[0], pts[1], roof, .34, .035)
        G.quad("Enamel", [p - Z * .07 for p in pts], -Z, tone(board, .8), .6)
        q = [f(s * w, out, z - .16), f(0, out, z + rise - .16), f(0, out, z + rise + .01), f(s * w, out, z + .01)]
        G.quad("Enamel", q, W.n, board, .55)
        G.quad("Enamel", [p - W.n * .05 for p in q], -W.n, board, .55)
        G.quad("Enamel", [f(s * w, out, z - .16), f(0, out, z + rise - .16), f(0, out - .05, z + rise - .16), f(s * w, out - .05, z - .16)], -Z, tone(board, .7), .6)
        G.quad("Enamel", [f(s * w, 0, z - .12), f(s * w, out, z - .12), f(s * w, out, z + .02), f(s * w, 0, z + .02)], W.t * s, board, .55)
        if carved:
            for i in range(7):
                t = (i + .5) / 7
                c = f(s * w * (1 - t), out + .012, z - .08 + rise * t)
                G.quad("Enamel", [c + W.t * .05, c + Z * .05, c - W.t * .05, c - Z * .05], W.n, tone(board, 1.3), .5)
        # the bracket: a curved arm
        b = [f(s * (w - .18), 0.02 + (out - .1) * math.sin(t), z - .75 + .66 * (1 - math.cos(t))) for t in np.linspace(0, PI / 2, 9)]
        tube("Enamel", b, .055, board, .55, 6)
        tube("Enamel", [f(s * (w - .18), .03, z - .85), f(s * (w - .18), .03, z - .05)], .055, board, .55, 6)
        tube("Enamel", [f(s * (w - .18), .0, z - .07), f(s * (w - .18), out - .05, z - .07)], .055, board, .55, 6)


def oak_doors(W, uc, hw, z0, z1, d, cols=2, rows=7):
    oak = (112, 74, 46)
    W.plate(rect(uc - hw, uc + hw, z0, z1), (), d, tone(oak, .8), .5, "Enamel")
    for s in (0, 1):
        a = uc - hw + s * hw
        for i in range(cols):
            for j in range(rows):
                u0, u1 = a + hw * (i + .12) / cols, a + hw * (i + .88) / cols
                v0, v1 = z0 + (z1 - z0) * (j + .1) / rows, z0 + (z1 - z0) * (j + .9) / rows
                W.mould([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], [(0, -d), (.0, -d + .03), (.02, -d + .03), (.05, -d + .005)], jitter(oak, .08), .5, True, kind="Enamel")
    W.box(uc - .012, uc + .012, d - .035, d, z0, z1, tone(oak, .6), .5, "Enamel")
    for s in (-1, 1):
        lathe("Bronze", W.p(uc + s * .10, d - .05, 0), [(.0, z0 + 1.0), (.03, z0 + 1.02), (.035, z0 + 1.05), (.03, z0 + 1.08), (0, z0 + 1.1)], (190, 150, 80), .3, 8)


def side_blocks():
    """The north porch, the garden pavilion on the south, and the door at 464."""
    for s, x_out, y0, y1, eave in ((-1, 14.4, 28.2, 33.5, 8.30), (1, 11.9, 29.3, 33.6, 7.10)):
        cx = (T.AISLE_X + x_out) / 2
        hy, hx = (y1 - y0) / 2, (x_out - T.AISLE_X) / 2
        yc = (y0 + y1) / 2
        N = Wall((s * x_out, yc), (s, 0))
        Wt = Wall((s * cx, y0), (0, -1))
        E = Wall((s * cx, y1), (0, 1))
        dz = eave - .62
        if s < 0:
            big = lancets(N, uy_(s, 30.85 - yc), 1.32, 2.95, 5.45, 2, night=.6)
            N.plate(rect(-hy, hy, .7, dz + .2), [big], 0, CREAM, .16)
            uw = 0.45                                                        # toward the wall, in the west face's u
            head = arch(uw, .98, .55, 3.62)
            Wt.plate(rect(-hx, hx, .7 - .4, dz + .2), [head], 0, CREAM, .16)
            north_doorway(Wt, uw)
            E.plate(rect(-hx, hx, .3, dz + .2), [lancets(E, .15, 1.05, 2.85, 5.15, 2, night=.5)], 0, CREAM, .16)
        else:
            head = arch(0, .85, .35, 2.75)
            N.plate(rect(-hy, hy, .3, dz + .2), [head], 0, CREAM, .16)
            N.rim(head, 0, .45, TRIM, .25)
            oak_doors(N, 0, .85, .35, 2.75, .44)
            N.plate(arch(0, .85, 2.75, 2.75), (), .43, SHADE, .3)
            hood(N, 0, .85, 2.75, .35)
            gable_hood(N, 0, 3.98, 1.45, 1.1, carved=False)
            for w in (Wt, E):
                h = arch(0, .42, 2.6, 5.0)
                w.plate(rect(-hx, hx, .3, dz + .2), [h], 0, CREAM, .16)
                w.rim(h, 0, .3, TRIM, .2)
                w.plate(h, (), .3, T.GLASS, lit_room(False), "Glass")
                leading(w, -.42, .42, 2.6, 5.3, .28, .2)
                hood(w, 0, .42, 5.0, 2.6, .14)
        for w, h in ((N, hy), (Wt, hx), (E, hx)):
            w.box(-h - .0, h, -.10, 0, -.3, .7, CREAM, .4)
            G.quad("Stucco", [w.p(-h, -.10, .7), w.p(h, -.10, .7), w.p(h, 0, .8), w.p(-h, 0, .8)], w.n + Z, TRIM, .4)
            frieze(w, -h, h, dz)
        for yy, n in ((y0, -1), (y1, 1)):                                    # the corner strips
            w = Wall((s * x_out, yy), (s, 0))
            a, b = sorted((0, -n * .42 * s))
            w.box(a, b, -.09, 0, .7, dz - .3, CREAM, .16)
        o = .32
        X0, X1, Y0, Y1 = s * T.NAVE_X, s * (x_out + o), y0 - o, y1 + o
        rz = eave + (hy + o) * .42
        r1 = (s * (x_out + o - (hy + o)), yc, rz)
        r0 = (X0, yc, rz)
        for pts in ([(X1, Y0, eave), (X1, Y1, eave), r1], [(X0, Y0, eave), (X1, Y0, eave), r1, r0], [(X0, Y1, eave), (X1, Y1, eave), r1, r0]):
            metal(pts, pts[0], pts[1])
        ridge_cap(r0, r1)
        for q in ((X1, Y0, eave), (X1, Y1, eave)):
            ridge_cap(q, r1, r=.05)
        gutter((X1, Y0, eave), (X1, Y1, eave), (s, 0))
        gutter((s * (T.AISLE_X + .3), Y0, eave), (X1, Y0, eave), (0, -1))
        gutter((s * (T.AISLE_X + .3), Y1, eave), (X1, Y1, eave), (0, 1))
        downpipe(Wt, -hx + .25 if s < 0 else hx - .25, .2, eave - .1)
        steps_y = y0 if s < 0 else None
        if s < 0:
            for i in range(3):
                box("Stucco", (s * cx + uw - 1.5 - .0, y0 - 1.0 - .32 * i, -.2), (s * cx + uw + 1.5, y0 - .0, .52 - .17 * i), (196, 186, 170), .4, "xXyZ")
        else:
            for i in range(2):
                box("Stucco", (x_out, yc - 1.4, -.2), (x_out + .9 + .32 * i, yc + 1.4, .33 - .16 * i), (196, 186, 170), .4, "XyYZ")
    # 464: the office door at the aisle's east end, in a little gabled porch on paired columns
    yd, hw, xf = 45.75, 1.02, -(T.AISLE_X + 1.2)
    A = Wall((-T.AISLE_X, yd), (-1, 0))
    F = Wall((xf, yd), (-1, 0))
    A.slab(arch(0, .72, .3, 2.95), (), -.03, 0, SHADE, .3)
    oak_doors(A, 0, .62, .3, 2.75, -.035)
    hood(A, 0, .72, 2.95, .3, .14)
    a = np.linspace(PI, 0, 17)
    front = [(-hw, 2.98), (-.64, 2.98)] + [(.64 * math.cos(t), 2.98 + .64 * math.sin(t)) for t in a[1:-1]] + [(.64, 2.98), (hw, 2.98), (hw, 3.86), (0, 4.34), (-hw, 3.86)]
    F.slab(front, (), 0, .22, CREAM, .16)
    F.ring(0, 2.98, [(.64, 0), (.64, .04), (.74, .05), (.78, 0)], 0, PI, 20)
    for k in (-1, 1):
        x0, x1 = xf, -T.AISLE_X
        solid("Stucco", sorted_plan(x0, x1, yd + k * hw, yd + k * (hw - .20)), 2.98, 3.86, CREAM, .16, top=False)
        G.quad("Stucco", [(x0, yd + k * hw, 2.98), (x1, yd + k * hw, 2.98), (x1, yd + k * (hw - .2), 2.98), (x0, yd + k * (hw - .2), 2.98)], -Z, TRIM, .3)
        box("Stucco", (x0 - .04, yd + min(k * (hw + .04), k * .60), 2.86), (x0 + .30, yd + max(k * (hw + .04), k * .60), 2.98), TRIM, .2)
        for u in (.70, .92):
            colonnette(F, k * u, .12, .062, .72, 2.86, TRIM, 12)
        box("Stucco", (x0 - .03, yd + min(k * 1.04, k * .58), -.1), (x0 + .28, yd + max(k * 1.04, k * .58), .72), TRIM, .3, "xXyYZ")
        o = .16
        e0, e1 = (x0 - .22, yd + k * (hw + o), 3.82), (x1, yd + k * (hw + o), 3.82)
        metal([e0, e1, (x1, yd, 4.44), (x0 - .22, yd, 4.44)], e0, e1, pitch=.34, seam=.035)
        gutter(e0, e1, (0, k), h=.10, w=.06)
        G.quad("Stucco", [(x0 - .22, yd + k * (hw + o), 3.78), (x1, yd + k * (hw + o), 3.78), (x1, yd, 4.40), (x0 - .22, yd, 4.40)], -Z, TRIM, .3)
        G.quad("Enamel", [(x0 - .22, yd + k * (hw + o), 3.72), (x0 - .22, yd, 4.34), (x0 - .22, yd, 4.45), (x0 - .22, yd + k * (hw + o), 3.83)], -X, tone(COPPER, .9), .45)
    G.quad("Stucco", [(xf, yd - hw, 3.80), (-T.AISLE_X, yd - hw, 3.80), (-T.AISLE_X, yd + hw, 3.80), (xf, yd + hw, 3.80)], -Z, TRIM, .3)
    ridge_cap((xf - .22, yd, 4.45), (-T.AISLE_X, yd, 4.45), r=.045)
    box("Stucco", (xf - .55, yd - 1.35, -.2), (-T.AISLE_X, yd + 1.35, .16), (196, 186, 170), .4, "xyYZ")
    box("Stucco", (xf - .15, yd - 1.15, .16), (-T.AISLE_X, yd + 1.15, .30), (196, 186, 170), .4, "xyYZ")


def uy_(s, y):
    return s * y


def north_doorway(W, uc):
    """The carved doorway under its copper hood: zigzag arch, clustered columns, a gold mosaic, oak doors."""
    zs, r, z0 = 3.62, .98, .55
    loop = arch(uc, r, z0, zs, 20)
    W.rim(loop, 0, .75, TRIM, .25)
    W.plate(arch(uc, r, 3.05, zs, 20), (), .70, TRIM, .2)
    k = 26
    for ring, (ri, p) in enumerate(((r + .02, .05), (r - .16, -.18))):
        W.ring(uc, zs, [(ri, p - .05), (ri, p), (ri + .05, p + .03), (ri + .15, p + .03), (ri + .19, p), (ri + .19, p - .1)], 0, PI, 26)
        for i in range(k):
            a, b = PI * i / k, PI * (i + 1) / k
            m = (a + b) / 2
            q = [(uc + rr * math.cos(t), zs + rr * math.sin(t)) for rr, t in ((ri + .05, a), (ri + .15, m), (ri + .05, b))]
            W.slab(ccw(q), (), -p - .055, -p - .03, TRIM, .14)
    mosaic(W, uc, 3.16, .74, .74 + .38, .68, lambda a, b, rnd: figure(a, b, 0, .18, .62, (226, 222, 214), (60, 96, 176)) or (GOLD[int(rnd.randint(4))] if b > .2 else clouds(a, b, rnd)), .03)
    W.box(uc - .82, uc + .82, .45, .75, 2.92, 3.12, TRIM, .15)
    oak_doors(W, uc, .80, z0, 2.92, .72)
    for s in (-1, 1):
        for du, dd in ((.88, .34), (1.05, .08), (1.24, -.12)):
            c = W.p(uc + s * du, dd, 0)
            corinthian(c[:2], .072, z0 + .55, 3.55, leaves=6)
            box("Stucco", (c[0] - .11, c[1] - .11, 0), (c[0] + .11, c[1] + .11, z0 + .55), TRIM, .25, "xXyYZ")
        a, b = sorted((uc + s * .78, uc + s * 1.36))
        W.box(a, b, -.22, .5, 3.55, 3.68, TRIM, .15)
    gable_hood(W, uc, 4.95, 1.75, 1.25, rise=.85)


# --- The stair turret, the tower, the apse, the east end ----------------------------------------------------------------
def stair_turret():
    c, ap = np.array([-11.75, 1.50]), 2.45
    R = ap / math.cos(PI / 8)
    ring = lambda r, z: [np.array([c[0] + r * math.cos(PI / 8 + i * PI / 4), c[1] + r * math.sin(PI / 8 + i * PI / 4), z]) for i in range(8)]
    side = 2 * ap * math.tan(PI / 8)
    for i in range(8):
        a = PI / 4 * (i + 1)
        n = np.array([math.cos(a), math.sin(a)])
        if n[0] > .8:
            continue
        w = Wall(c + n * ap, n)
        h = side / 2
        holes = []
        if i == 5:                                                           # west: the louvre
            hole = rect(-.55, .5, 5.38, 5.98)
            w.rim(hole, 0, .12, TRIM, .2)
            w.plate(hole, (), .12, (60, 62, 66), .6, "Enamel")
            for z in np.arange(5.44, 5.96, .085):
                G.quad("Enamel", [w.p(-.55, .02, z), w.p(.5, .02, z), w.p(.5, .10, z + .06), w.p(-.55, .10, z + .06)], w.n + Z, (176, 178, 180), .45)
            holes.append(hole)
        elif i in (2, 3, 4):
            zz = {2: (4.7, 6.0), 3: (4.75, 6.55), 4: (3.9, 6.65)}[i]
            hw = {2: .22, 3: .46, 4: .36}[i]
            hole = arch(0, hw, zz[0], zz[1], 14)
            w.rim(hole, 0, .26, TRIM, .25)
            w.plate(hole, (), .26, T.GLASS, lit_room(False), "Glass")
            leading(w, -hw, hw, zz[0], zz[1] + hw * .6, .24, .16)
            hood(w, 0, hw, zz[1], zz[0], .13, .05)
            w.box(-hw - .16, hw + .16, -.07, 0, zz[0] - .14, zz[0], TRIM, .25)
            holes.append(hole)
            if i in (3, 4):
                holes.append(sash(w, -.34, .34, 1.35, 2.45 if i == 4 else 3.25, .16))
        w.plate(rect(-h, h, .7, 7.9), holes, 0, CREAM, .16)
        w.box(-h - .04, h + .04, -.10, 0, -.3, .7, CREAM, .4)
        G.quad("Stucco", [w.p(-h - .04, -.10, .7), w.p(h + .04, -.10, .7), w.p(h, 0, .8), w.p(-h, 0, .8)], w.n + Z, TRIM, .4)
        frieze(w, -h, h, 7.42, .3)
    hi, lo = ring(.62, 9.72), ring((ap + .30) / math.cos(PI / 8), 8.22)
    for i in range(8):
        a = PI / 4 * (i + 1)
        metal([lo[i], lo[(i + 1) % 8], hi[(i + 1) % 8], hi[i]], lo[i], lo[(i + 1) % 8], pitch=.40)
        gutter(lo[i], lo[(i + 1) % 8], (math.cos(a), math.sin(a)))
        ridge_cap(lo[i], hi[i], r=.045)
    G.quad("Enamel", ring(.62, 9.72), Z, tone(COPPER, 1.05), .42)
    box("Enamel", (c[0] - .32, c[1] - .32, 9.7), (c[0] + .32, c[1] + .32, 9.95), tone(COPPER, .95), .42, "xXyYZ")
    w = Wall(c + np.array([0, -ap]), (0, -1))
    downpipe(w, .8, 5.7, 8.1)
    # the old iron pipe on its west side
    tube("Enamel", [w.p(-.45, -.05, .2), w.p(-.45, -.05, 5.1)], .035, (118, 84, 62), .8, 8)


def tower():
    x0, x1, y0, y1 = T.TOWER
    xc, yc, hx, hy = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
    batter, hb, out, hh = .20, 2.10, .74, 1.93                               # the foot's lean; the boxes; the belfry's half
    dark = T.COPPER_DARK
    walls = [(Wall((xc, y0), (0, -1)), hx, .10), (Wall((x0, yc), (-1, 0)), hy, .25), (Wall((x1, yc), (1, 0)), hy, -.25), (Wall((xc, y1), (0, 1)), hx, None)]
    for w, h, uw in walls:
        holes = []
        if uw is not None:
            win = arch(uw, .64, 7.95, 11.25, 18)
            holes = [win]
            w.rim(win, 0, .55, TRIM, .3)
            w.plate(win, (), .55, (48, 60, 84), lit_room(False), "Glass")
            for z in np.arange(8.6, 11.5, .62):
                w.box(uw - .64, uw + .64, .48, .54, z - .025, z + .025, (70, 74, 82), .5, "Enamel")
            for u in (-.21, .21):
                w.box(uw + u - .02, uw + u + .02, .48, .54, 7.95, 11.7, (70, 74, 82), .5, "Enamel")
        w.plate([(-h, 7.0), (h, 7.0), (h, 19.12), (-h, 19.12)], holes, 0, CREAM, .14)
        t = np.linspace(0, 1, 7)                                             # below z 7 it leans out to its foot
        for k in range(6):
            za, zb = 7.0 * t[k] - .3 * (k == 0), 7.0 * t[k + 1]
            oa, ob = batter * (1 - t[k]), batter * (1 - t[k + 1])
            G.quad("Stucco", [w.p(-h - oa, -oa, za), w.p(h + oa, -oa, za), w.p(h + ob, -ob, zb), w.p(-h - ob, -ob, zb)], w.n, CREAM, .2 if k > 1 else .35)
        # the hanging box between the corner piers, on four long ribs with little feet
        soot = tone(CREAM, .86)
        prof = [(0, 9.95), (.14, 10.10), (.17, 11.0), (.22, 13.2), (.42, 14.35), (0, 14.35)]
        for u in (-1.26, -.76, .84, 1.30):
            for sg in (-1, 1):
                G.quad("Stucco", [w.p(u + sg * .12, -o, z) for o, z in prof], w.t * sg, soot, .55)
            for (o0, z_0), (o1, z_1) in zip(prof[:-2], prof[1:-1]):
                n = w.n * (z_1 - z_0) - Z * (o1 - o0)
                G.quad("Stucco", [w.p(u - .12, -o0, z_0), w.p(u + .12, -o0, z_0), w.p(u + .12, -o1, z_1), w.p(u - .12, -o1, z_1)], n, CREAM, .3)
            w.box(u - .17, u + .17, -.17, 0, 9.82, 9.98, TRIM, .3)
        f, g, zf, zs = hb - .56, hb + .06, 13.90, 14.72                      # its splayed soffit, the slab, the box, the cornice
        O = out + .08
        G.quad("Stucco", [w.p(-f, 0, zf), w.p(f, 0, zf), w.p(g, -O, zs), w.p(-g, -O, zs)], w.n * .5 - Z, tone(CREAM, .93), .45)
        for sg in (-1, 1):
            G.quad("Stucco", [w.p(sg * f, 0, zf), w.p(sg * g, -O, zs), w.p(sg * g, 0, zs)], w.t * sg * .6 - Z, tone(CREAM, .93), .45)
        w.box(-g, g, -O, 0, zs, 15.18, CREAM, .25)
        G.quad("Stucco", [w.p(-g, -O, 15.18), w.p(g, -O, 15.18), w.p(hb - .06, -out + .06, 15.30), w.p(-hb + .06, -out + .06, 15.30)], w.n + Z, TRIM, .5)
        w.box(-hb + .06, hb - .06, -out + .06, 0, 15.2, 17.90, CREAM, .12)
        w.box(-hb, hb, -out - .02, 0, 17.52, 17.90, TRIM, .2)
        w.box(-hb - .04, hb + .04, -out - .08, 0, 17.76, 17.90, TRIM, .2)
        # the roof's lower course, over the box: its cheeks are plain copper
        r, o0 = hb + .14, out + .30
        a, c_, u1, u0 = w.p(-r, -o0, 17.92), w.p(r, -o0, 17.92), w.p(r, -.16, 19.16), w.p(-r, -.16, 19.16)
        metal([a, c_, u1, u0], a, c_, dark, .30, .055)
        gutter(a, c_, w.n[:2], tone(dark, .85), .09, .04)
        G.quad("Stucco", [a - Z * .04, c_ - Z * .04, w.p(r, 0, 17.88), w.p(-r, 0, 17.88)], -Z, tone(CREAM, .9), .4)
        for sg in (-1, 1):
            G.quad("Enamel", [w.p(sg * r, -o0, 17.90), w.p(sg * r, .02, 17.90), w.p(sg * r, .02, 19.16), w.p(sg * r, -.16, 19.16)], w.t * sg, tone(COPPER, 1.02), .5)
        # its upper course, right round, hipped over the corner piers
        o = .34
        a, c_ = w.p(-h - o, -o, 19.08), w.p(h + o, -o, 19.08)
        ins = h - hh - .08
        u0, u1 = w.p(-hh - .08, ins, 20.56), w.p(hh + .08, ins, 20.56)
        metal([a, c_, u1, u0], a, c_, dark, .30, .055)
        gutter(a, c_, w.n[:2], tone(dark, .85), .08, .03)
        ridge_cap(a, u0, dark, .06)
        G.quad("Stucco", [a - Z * .03, c_ - Z * .03, w.p(h, 0, 19.05), w.p(-h, 0, 19.05)], -Z, tone(CREAM, .9), .4)
        # the belfry: an arched louvre in each face
        wb = w.moved(h - hh)
        zb, zt = 20.45, 26.62
        op = arch(0, .60, 21.15, 24.60, 18)
        wb.plate(rect(-hh, hh, zb, zt), [op], 0, CREAM, .12)
        wb.rim(op, 0, .30, TRIM, .25)
        wb.plate(op, (), .30, (40, 44, 54), .7, "Enamel")
        for z in np.arange(21.22, 25.17, .115):
            half = .60 if z < 24.60 else math.sqrt(max(0, .36 - (z - 24.60) ** 2))
            if half > .06:
                G.quad("Enamel", [wb.p(-half, .06, z), wb.p(half, .06, z), wb.p(half, .22, z + .085), wb.p(-half, .22, z + .085)], w.n + Z, (104, 114, 134), .5)
        wb.mould([(-hh, zb), (hh, zb)], [(0, .09), (.12, .10), (.14, .15), (.26, .15), (.34, 0)], TRIM, .25)
        for sg in (-1, 1):
            wb.box(*sorted((sg * hh, sg * (hh + .15))), -.15, .0, zb + .12, zb + .26, TRIM, .25)
        wb.mould([(-hh, zt - .26), (hh, zt - .26)], [(0, 0), (.02, .05), (.10, .07), (.14, .13), (.24, .15)], TRIM, .2)
        e0, e1 = wb.p(-hh - .24, -.24, zt), wb.p(hh + .24, -.24, zt)
        ap = np.array([xc, yc, T.TOWER_TOP])
        metal([e0, e1, ap], e0, e1, dark, .30, .055)
        gutter(e0, e1, w.n[:2], tone(dark, .8), .07, .03)
        ridge_cap(e0, ap, dark, .06)
        G.quad("Stucco", [e0 - Z * .05, e1 - Z * .05, wb.p(hh, 0, zt - .05), wb.p(-hh, 0, zt - .05)], -Z, TRIM, .3)
    # the link to the church, with its tall window
    w = Wall((0, 1.2), (0, -1))
    win = arch(13.55, .62, 1.75, 6.50, 16)
    w.plate(rect(9.9, 14.95, -.3, 8.0), [win], 0, CREAM, .18)
    w.rim(win, 0, .35, TRIM, .3)
    w.plate(win, (), .35, T.GLASS, lit_room(True), "Glass")
    leading(w, 12.93, 14.17, 1.75, 6.9, .33, .24)
    hood(w, 13.55, .62, 6.50, 1.75, .18)
    w.box(12.75, 14.35, -.08, 0, 1.58, 1.75, TRIM, .3)
    frieze(w, 9.9, 14.7, 7.30)
    e = Wall((0, 4.2), (0, 1))
    e.plate(rect(-14.95, -9.0, -.3, 8.0), (), 0, CREAM, .18)
    for (a, c_, n) in (((9.4, .9, 8.02), (14.95, .9, 8.02), -1), ((9.4, 4.5, 8.02), (14.95, 4.5, 8.02), 1)):
        r0, r1 = (8.4, 2.7, 9.15), (14.95, 2.7, 9.15)
        metal([a, c_, r1, r0], a, c_)
        gutter(a, c_, (0, n))
    ridge_cap((8.4, 2.7, 9.17), (14.95, 2.7, 9.17))


def east_end():
    """The east gable, its turrets, the low piers and raked arcades, and the faceted apse."""
    w = Wall((0, T.EAST), (0, 1))
    top = lambda u: 19.55 - .47 * abs(u)
    hw = 6.45
    w.plate([(-hw, 8.5), (hw, 8.5), (hw, top(hw)), (0, top(0)), (-hw, top(hw))], (), 0, CREAM, .16)
    Wall((0, T.EAST - .55), (0, -1)).plate([(-hw, 13), (hw, 13), (hw, top(hw)), (0, top(0)), (-hw, top(hw))], (), 0, CREAM, .2)
    w.mould([(-hw, top(hw)), (0, top(0)), (hw, top(hw))], [(-.12, 0), (-.10, .06), (0, .08), (.03, .16), (.18, .16), (.22, .1)], TRIM, .2)
    for s in (-1, 1):
        dentils(w, (s * 6.3, top(6.3) - .06), (0, top(0) - .06), .10, .10, .24, .07)
        G.quad("Stucco", [(s * hw, T.EAST + .12, top(hw) + .245), (0, T.EAST + .12, top(0) + .245), (0, T.EAST - .65, top(0) + .245), (s * hw, T.EAST - .65, top(hw) + .245)], Z, TRIM, .5)
    solid("Stucco", [(-.42, T.EAST - .6), (.42, T.EAST - .6), (.42, T.EAST + .15), (-.42, T.EAST + .15)], 19.2, 20.15, TRIM, .3)
    solid("Stucco", [(-.2, T.EAST - .4), (.2, T.EAST - .4), (.2, T.EAST - .05), (-.2, T.EAST - .05)], 20.15, 20.75, TRIM, .3)
    for s in (-1, 1):
        turret(s, 49.65, 1, 5.80, 7.72, -.3)
        # the low pier and the raked arcade down to it
        xo = 10.35
        x0, x1 = sorted((s * 9.05, s * xo))
        y0, y1 = 47.95, 49.70
        xc, yc = (x0 + x1) / 2, (y0 + y1) / 2
        foot = [(x0 - .14, y0 - .12), (x1 + .14, y0 - .12), (x1 + .14, y1 + .14), (x0 - .14, y1 + .14)]
        solid("Stucco", foot, -.3, 3.55, CREAM, .2, top=False)
        solid("Stucco", foot, 3.55, 4.0, TRIM, .25, top=False, plan1=[(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
        n = Wall((s * xo, yc), (s, 0))
        hy = (y1 - y0) / 2
        nh = arch(0, .33, 6.75, 8.05)
        panel = rect(-.33, .33, 4.12, 6.42)
        n.plate([(-hy, 4.0), (hy, 4.0), (hy, 8.72), (0, 9.25), (-hy, 8.72)], [nh, panel], 0, CREAM, .14)
        n.rim(panel, 0, .10, TRIM, .2)
        n.plate(panel, (), .10, CREAM, .2)
        niche(n, 0, .33, 6.75, 8.05, .42)
        n.mould([(-hy - .04, 8.72), (0, 9.25), (hy + .04, 8.72)], [(-.1, 0), (-.08, .05), (0, .07), (.03, .12), (.13, .12), (.16, .06)], TRIM, .2)
        for k in (-1, 1):
            G.quad("Stucco", [(s * (xo + .1), yc + k * (hy + .06), 8.86), (s * (xo + .1), yc, 9.43), (s * 9.0, yc, 9.43), (s * 9.0, yc + k * (hy + .06), 8.86)], Z + Y * k * .5, TRIM, .5)
            a, b = sorted((k * .33, k * hy))                                 # the strips under the niche, with sloped shoulders
            n.box(a, b, -.10, 0, 3.9, 6.40, CREAM, .14)
            G.quad("Stucco", [n.p(a, -.10, 6.40), n.p(b, -.10, 6.40), n.p(b, 0, 6.72), n.p(a, 0, 6.72)], n.n + Z, TRIM, .3)
        for wl, q in ((Wall((xc, y1), (0, 1)), .65), (Wall((xc, y0), (0, -1)), .65), (Wall((s * 9.05, yc), (-s, 0)), hy)):
            wl.plate(rect(-q, q, 4.0, 8.85), (), 0, CREAM, .14)
        if s < 0:
            text(Wall((-(xo + .14), yc), (-1, 0)), "464", .1, 2.28, .20, -.02, IRON)
        E = Wall((0, 49.72), (0, 1))
        zt = lambda u: 9.62 - .56 * (max(abs(u), 7.3) - 7.6)
        a, b = sorted((-s * 5.9, -s * 9.1))
        ab = sorted((a, b, -s * 7.3))
        us = sorted(-s * (7.98 + d) for d in (0, .36, .72))
        op = [(us[0] - .19, zt(us[0] - .19) - 1.62), (us[-1] + .19, zt(us[-1] + .19) - 1.62), (us[-1] + .19, zt(us[-1] + .19) - .3), (us[0] - .19, zt(us[0] - .19) - .3)]
        E.plate([(a, -.3), (b, -.3)] + [(u, zt(u)) for u in ab[::-1]], [op], 0, CREAM, .14)
        arcade(E, [(u, .115, zt(u) - .60) for u in us], lambda u: zt(u) - .3, lambda u: zt(u) - 1.62, .24, .048)
        E.mould([(u, zt(u)) for u in ab], [(-.1, 0), (-.08, .05), (0, .07), (.03, .12), (.15, .12), (.18, .06)], TRIM, .2)
        Wall((0, 49.2), (0, -1)).plate([(-b, 7.5), (-a, 7.5)] + [(-u, zt(u) + .1) for u in ab], (), 0, CREAM, .2)
        for u0, u1 in zip(ab[:-1], ab[1:]):
            G.quad("Stucco", [(-u0, 49.84, zt(u0) + .22), (-u1, 49.84, zt(u1) + .22), (-u1, 49.15, zt(u1) + .22), (-u0, 49.15, zt(u0) + .22)], Z, TRIM, .5)
        solid("Stucco", sorted_plan(s * 5.9, s * 9.1, 47.6, 49.3), -.3, 8.2, CREAM, .2)
    # the apse: five facets of thirty degrees and two half ones
    c = np.array([0.0, T.APSE_Y])
    pt = lambda r, deg, z: np.array([c[0] + r * math.sin(math.radians(deg)), c[1] + r * math.cos(math.radians(deg)), z])
    R0, R1 = T.APSE_R, T.DRUM_R
    ck = math.cos(PI / 12)
    for deg in range(-90, 91, 30):
        n = (math.sin(math.radians(deg)), math.cos(math.radians(deg)))
        end = abs(deg) == 90
        # the ambulatory
        w = Wall(c + np.array(n) * R0 * ck, n)
        h = R0 * math.sin(PI / 12)
        zt = 7.55
        lims = (-h, h) if not end else ((-h, .35) if deg > 0 else (-.35, h))
        holes = []
        if not end:
            for i in range(3):
                u = (i - 1) * .80
                holes.append(sash(w, u - .32, u + .32, 4.62, 5.9, .24, 1, 5.86, night=.35))
                holes.append(sash(w, u - .32, u + .32, 2.10, 3.20, .20, 1))
                hood(w, u, .33, 5.86, 5.8, .10, .05)
            for i in range(4):
                colonnette(w, (i - 1.5) * .80, -.07, .055, 2.08, 5.82, TRIM, 10)
            for i in range(3):
                w.box((i - 1) * .8 - .36, (i - 1) * .8 + .36, -.06, 0, 4.50, 4.62, TRIM, .3)
            w.box(-1.32, 1.32, -.13, 0, 1.95, 2.08, TRIM, .35)
        w.plate(rect(lims[0], lims[1], .7, zt), holes, 0, CREAM, .16)
        w.box(lims[0], lims[1], -.12, 0, -.3, .7, CREAM, .4)
        G.quad("Stucco", [w.p(lims[0], -.12, .7), w.p(lims[1], -.12, .7), w.p(lims[1], 0, .82), w.p(lims[0], 0, .82)], w.n + Z, TRIM, .4)
        frieze(w, lims[0], lims[1], 7.10, .36)
        a, b = (deg - 15, deg + 15)
        if end:
            a, b = (deg - 15, deg + 1) if deg > 0 else (deg - 1, deg + 15)
        lo = [pt(R0 + .33, a, 7.85), pt(R0 + .33, b, 7.85)]
        hi = [pt(R1 - .1, b, 9.15), pt(R1 - .1, a, 9.15)]
        metal(lo + hi, lo[0], lo[1])
        gutter(lo[0], lo[1], n)
        # the drum
        w = Wall(c + np.array(n) * R1 * ck, n)
        h = R1 * math.sin(PI / 12)
        lims = (-h, h) if not end else ((-h, .3) if deg > 0 else (-.3, h))
        holes = []
        if not end:
            for i in range(3):
                u = (i - 1) * .66
                holes.append(sash(w, u - .29, u + .29, 11.72, 12.98, .18, 2, night=.3))
            head = arch(0, .84, 9.40, 10.65, 20)
            holes.append(head)
            w.rim(head, 0, .14, TRIM, .25)
            pair = [sash(w.moved(.14), k * .36 - .27, k * .36 + .27, 9.47, 10.77, .14, 1, 10.50, night=.3) for k in (-1, 1)]
            w.plate(head, pair, .14, TRIM, .16)
            hood(w, 0, .84, 10.65, 9.40, .14, .06)
            colonnette(w, 0, .10, .045, 9.45, 10.50, TRIM, 8)
            w.box(-1.0, 1.0, -.08, 0, 9.26, 9.40, TRIM, .3)
            w.box(-1.02, 1.02, -.07, 0, 11.60, 11.72, TRIM, .3)
        w.plate(rect(lims[0], lims[1], 8.6, 13.75), holes, 0, CREAM, .14)
        frieze(w, lims[0], lims[1], 13.25, .34)
        lo = [pt(R1 + .33, a, 14.0), pt(R1 + .33, b, 14.0)]
        ap = np.array([0, 48.05, 17.1])
        metal(lo + [ap], lo[0], lo[1])
        gutter(lo[0], lo[1], n)
        if deg < 90:                                                         # the hips and the buttresses
            v = deg + 15
            ridge_cap(pt(R1 + .33, v, 14.03), ap, r=.05)
            t = np.array([math.sin(math.radians(v)), math.cos(math.radians(v)), 0])
            sd = np.cross(Z, t)
            C = np.array([*c, 0.0])
            prof = [(R1 - .2, -.3), (R0 + .62, -.3), (R0 + .62, 3.05), (R0 + .34, 3.45), (R0 + .34, 8.30), (R0 + .16, 8.52), (R1 + .28, 9.95), (R1 + .10, 12.45), (R1 - .2, 12.75)]
            hw_ = .30
            for sg in (-1, 1):
                ww = Wall((C + sd * sg * hw_)[:2], (sd * sg)[:2])
                tri = triangulate(prof)
                P = C + sd * sg * hw_ + tri[..., :1] * t + tri[..., 1:] * Z
                G.add("Stucco", P, np.tile(sd * sg, (tri.size // 2, 1)), CREAM, .18)
            for (ra, za), (rb, zb) in zip(prof[1:-1], prof[2:]):
                m = t * (zb - za) - Z * (rb - ra)
                slope = m[2] / np.linalg.norm(m) > .3
                o = .05 if slope else 0
                G.quad("Stucco", [C + t * ra + Z * (za + o) - sd * (hw_ + o), C + t * ra + Z * (za + o) + sd * (hw_ + o), C + t * rb + Z * (zb + o) + sd * (hw_ + o), C + t * rb + Z * (zb + o) - sd * (hw_ + o)],
                       m, TRIM if slope else CREAM, .45 if slope else .2)


def sorted_plan(xa, xb, ya, yb):
    x0, x1 = sorted((xa, xb))
    return [(x0, ya), (x1, ya), (x1, yb), (x0, yb)]


# --- The grounds -------------------------------------------------------------------------------------------------------
LAWN, PAVE, PALE, CONC, FLAG, MULCH = .05, .25, .30, .45, .65, .95
LEAF = [(62, 98, 40), (78, 116, 46), (52, 84, 36), (94, 128, 52), (70, 106, 38)]


def flat(loop, z, alpha, colour, holes=()):
    t = triangulate(loop, holes)
    P = np.concatenate([t.reshape(-1, 2), np.full((t.size // 2, 1), z)], 1)
    G.add("Ground", P, np.tile(Z, (len(P), 1)), colour, alpha)


def slabs(x0, x1, y0, y1, z, size, colour, joint=.008):
    """Concrete cast in slabs: each its own shade, the joints a little lower and darker."""
    nx, ny = (max(1, round(abs(b - a) / size)) for a, b in ((x0, x1), (y0, y1)))
    G.quad("Stucco", [(x0, y0, z - .012), (x1, y0, z - .012), (x1, y1, z - .012), (x0, y1, z - .012)], Z, tone(colour, .70), .6, False)
    for i in range(nx):
        for j in range(ny):
            a, b = x0 + (x1 - x0) * i / nx + joint, x0 + (x1 - x0) * (i + 1) / nx - joint
            c, d = y0 + (y1 - y0) * j / ny + joint, y0 + (y1 - y0) * (j + 1) / ny - joint
            G.quad("Stucco", [(a, c, z), (b, c, z), (b, d, z), (a, d, z)], Z, jitter(colour, .05), RNG.uniform(.25, .5))


def pavers(loop, z, size, colour, holes=(), bed=.88):
    """Square concrete pavers filling an outline (their joints are the bed under them)."""
    zf = z if callable(z) else (lambda y: np.full(np.shape(y), z, float))
    t = triangulate(loop, holes).reshape(-1, 2)
    if callable(z):
        t = refine(np.concatenate([t, np.zeros((len(t), 1))], 1), np.tile(Z, (len(t), 1)), np.zeros((len(t), 4)), .5)[0][:, :2]
    G.add("Stucco", np.concatenate([t, zf(t[:, 1])[:, None] - .008], 1), np.tile(Z, (len(t), 1)), tone(colour, bed), .5, False)
    q = np.array(ccw(loop))
    for x in np.arange(q[:, 0].min(), q[:, 0].max(), size):
        for y in np.arange(q[:, 1].min(), q[:, 1].max(), size):
            c = rect(x + .006, x + size - .006, y + .006, y + size - .006)
            if inside(c, q).all() and not any(inside(c, np.array(h)).any() for h in holes):
                G.quad("Stucco", [(*p, float(zf(p[1]))) for p in c], Z, jitter(colour, .07), RNG.uniform(.25, .5))


def terrace_plan(k, o=.36):
    """The rounded steps' outline: k steps in from the bottom one."""
    x0, x1, y0, y1, r = -6.9 + o * k, 8.0 - o * k, -10.75 + o * k, -3.0, 3.6 - o * k
    a = np.linspace(0, PI / 2, 13)
    left = [(x0 + r - r * math.sin(t), y0 + r - r * math.cos(t)) for t in a[::-1]]
    right = [(x1 - r + r * math.sin(t), y0 + r - r * math.cos(t)) for t in a]
    return np.array([(x0, y1)] + left + right + [(x1, y1)])


def leaves(kind_c, centres, size, seed, up=.4, flatten=1.0):
    """Leaf cards, both faces."""
    rnd = np.random.RandomState(seed)
    c = np.asarray(centres, float)
    n = rnd.normal(size=c.shape) + np.array([0, 0, up])
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    t = np.cross(n, rnd.normal(size=c.shape))
    t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9
    b = np.cross(n, t)
    s = (size * rnd.uniform(.7, 1.3, len(c)))[:, None]
    w, up_ = -t * s * .22, n * s * .16                                    # folded along the midrib, widest near the stalk
    q = np.stack([c - t * s, c + b * s * .42 + w + up_, c + t * s, c - b * s * .42 + w + up_], 1)
    f = np.stack([np.cross(q[:, i] - q[:, 0], q[:, j] - q[:, 0]) for i, j in ((1, 2), (2, 3))], 1)
    f *= np.sign((f * n[:, None]).sum(-1, keepdims=True))
    f /= np.linalg.norm(f, axis=2, keepdims=True) + 1e-12
    pick = rnd.randint(len(kind_c), size=len(c))
    for i, col in enumerate(kind_c):
        m = pick == i
        if m.any():
            P = q[m][:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3)
            N = np.repeat(f[m].reshape(-1, 3), 3, 0)
            G.add("Leaf", P, N, col, 1.0, False)
            G.add("Leaf", P - N * .002, -N, col, 1.0, False)


def bush(x, y, rx, ry, h, n, seed, colours=LEAF, size=.09, z0=0.05):
    rnd = np.random.RandomState(seed)
    a, r = rnd.uniform(0, 2 * PI, n), np.sqrt(rnd.rand(n))
    z = h * np.sqrt(1 - r * r * .95) * rnd.uniform(.35, 1, n)
    leaves(colours, np.stack([x + rx * r * np.cos(a), y + ry * r * np.sin(a), z0 + z], 1), size, seed)


def hedge(x0, x1, y0, y1, h, seed, z0=.05, density=95, colours=LEAF):
    rnd = np.random.RandomState(seed)
    box("Leaf", (x0 + .08, y0 + .08, z0), (x1 - .08, y1 - .08, h - .08), (28, 44, 20), 1.0, "xXyYZ")
    pts = []
    for ax, lo, area in ((0, x0, (y1 - y0) * h), (0, x1, (y1 - y0) * h), (1, y0, (x1 - x0) * h), (1, y1, (x1 - x0) * h), (2, h, (x1 - x0) * (y1 - y0))):
        k = int(area * density)
        p = np.stack([rnd.uniform(x0, x1, k), rnd.uniform(y0, y1, k), rnd.uniform(z0, h, k)], 1)
        p[:, ax] = lo + rnd.normal(0, .035, k)
        pts.append(p)
    leaves(colours, np.concatenate(pts), .075, seed)


def turf(loop, n, seed, h=.06):
    """Mown grass as single blades, both faces, over the lawn's ground scan."""
    rnd, q = np.random.RandomState(seed), np.array(loop, float)
    p = rnd.uniform(q.min(0), q.max(0), (n * 2, 2))
    p = p[inside(p, q)][:n]
    n = len(p)
    a = rnd.uniform(0, 2 * PI, n)
    foot = np.concatenate([p, np.full((n, 1), .01)], 1)
    side = np.stack([np.cos(a), np.sin(a), 0 * a], 1) * rnd.uniform(.012, .022, n)[:, None]
    tip = foot + np.concatenate([rnd.normal(0, .025, (n, 2)), (h * rnd.uniform(.6, 1.3, n))[:, None]], 1)
    pick = rnd.randint(4, size=n)
    for i, c in enumerate(((78, 98, 40), (88, 106, 46), (70, 90, 36), (98, 108, 54))):
        k = pick == i
        P = np.stack([foot[k] - side[k], foot[k] + side[k], tip[k]], 1).reshape(-1, 3)
        N = np.cross(P[1::3] - P[::3], P[2::3] - P[::3])
        N /= np.linalg.norm(N, axis=1, keepdims=True)
        up = Z * 1.4                                                         # lit like the lawn they stand in
        G.add("Leaf", P, np.repeat(N + up, 3, 0), c, 1.0, False)
        G.add("Leaf", P, np.repeat(-N + up, 3, 0), c, 1.0, False)


def grasses(x0, x1, y0, y1, z, n, h, seed, colours=((58, 88, 40), (74, 104, 48), (44, 72, 34), (96, 118, 60))):
    """Liriope and the like: arching blades."""
    rnd = np.random.RandomState(seed)
    foot = np.stack([rnd.uniform(x0, x1, n), rnd.uniform(y0, y1, n), np.full(n, z)], 1)
    a = rnd.uniform(0, 2 * PI, n)
    o = np.stack([np.cos(a), np.sin(a), 0 * a], 1)
    s = np.stack([-np.sin(a), np.cos(a), 0 * a], 1) * .011
    H = (h * rnd.uniform(.6, 1.15, n))[:, None]
    m = foot + o * H * .22 + Z * H * .75
    tip = foot + o * H * .75 + Z * H * .85
    nrm = o * .5 + Z
    pick = rnd.randint(len(colours), size=n)
    P = np.stack([foot - s, foot + s, m + s, foot - s, m + s, m - s, m - s, m + s, tip], 1)
    N = np.repeat(nrm, 9, 0).reshape(n, 9, 3)
    for i, c in enumerate(colours):
        k = pick == i
        G.add("Leaf", P[k], N[k], c, 1.0, False)
        G.add("Leaf", P[k] - np.array([0, 0, .001]), -N[k], c, 1.0, False)


def palm(x, y, height, crown, seed, trunk_r=.19, royal=True, frond=3.0):
    """A royal palm (a smooth grey bole and a green crownshaft) or a coconut palm (thinner, leaning)."""
    rnd = random.Random(seed)
    lean = np.array([rnd.uniform(-.03, .03), rnd.uniform(-.03, .03), 1.0]) if royal else np.array([rnd.uniform(-.10, .10), rnd.uniform(-.1, .1), 1.0])
    t = np.linspace(0, 1, 16)
    path = np.array([x, y, 0.0]) + lean * (height * t)[:, None] + np.outer(np.sin(t * 2.4 + seed) * (.05 if royal else .22), X)
    path[:, :2] -= path[0, :2] - np.array([x, y])
    r = trunk_r * (1.0 + .22 * np.sin(PI * np.clip(t * 1.25, 0, 1)) - .28 * t) if royal else trunk_r * (.72 - .22 * t + .5 * np.exp(-t * 26))
    tube("Enamel", path, r, (150, 146, 138) if royal else (128, 116, 100), .9, 12)
    for k in range(int(height / .42)):
        q = path[0] + (path[-1] - path[0]) * ((k + .5) * .42 / height)
        i = min(14, int((k + .5) * .42 / height * 15))
        f = (k + .5) * .42 / height * 15 - i
        q = path[i] * (1 - f) + path[i + 1] * f
        rr = r[i] * (1 - f) + r[i + 1] * f
        lathe("Enamel", (*q[:2], q[2]), [(rr, -.02), (rr + .012, 0), (rr, .02)], (122, 116, 106), .9, 10, occ=False)
    top = path[-1].copy()
    if royal:
        tube("Leaf", [top, top + Z * .5, top + Z * 1.05], [r[-1] * 1.12, r[-1] * 1.05, r[-1] * .5], (104, 128, 62), 1.0, 10, False)
        top = top + Z * .95
    quads, cols = [], []
    for i in range(crown):
        a = 2 * PI * i * .382 + rnd.uniform(-.2, .2)
        f = i / crown
        lift = 1.25 - 1.55 * f + rnd.uniform(-.1, .1)
        L = frond * rnd.uniform(.88, 1.1) * (1 - .25 * (f < .15))
        da = np.array([math.cos(a), math.sin(a), 0])
        s = np.linspace(0, 1, 15)
        spine = top + np.outer(L * (s * (.55 + .4 * f) + .06 * s * s), da) + np.outer(L * (lift * s - (.62 + .25 * f) * s ** 2.1), Z)
        tube("Leaf", spine, .022 * (1 - .8 * s), (116, 126, 66), 1.0, 4, False)
        side = np.cross(da, Z)
        for j in range(1, 14):
            along = spine[j + 1] - spine[j] if j < 14 else spine[j] - spine[j - 1]
            along = along / np.linalg.norm(along)
            for sg in (-1, 1):
                for m in range(4):
                    b = spine[j] + (spine[min(14, j + 1)] - spine[j]) * m / 4
                    ll = L * (.27 if royal else .23) * math.sin(PI * min(1, (j + m / 4) / 14.6) ** .75) + .06
                    tip = b + (side * sg * .78 + along * .5) * ll + Z * (rnd.uniform(-.55, -.10) + (.10 if royal else 0)) * ll
                    w_ = along * (.036 if royal else .028)
                    quads.append([b - w_, b + w_, tip + w_ * .15, tip - w_ * .15])
                    cols.append(rnd.randrange(4))
    q, cols = np.array(quads), np.array(cols)
    n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
    n *= np.where(n[:, 2:] < 0, -1, 1)
    for i, c in enumerate(((70, 104, 42), (86, 120, 48), (58, 90, 38), (100, 126, 56))):
        m = cols == i
        P = q[m][:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3)
        N = np.repeat(n[m], 6, 0)
        G.add("Leaf", P, N, c, 1.0, False)
        G.add("Leaf", P, -N, c, 1.0, False)
    if not royal:
        for i in range(6):
            a = i * 1.1
            lathe("Leaf", top + np.array([.2 * math.cos(a), .2 * math.sin(a), -.3]), [(0, -.13), (.09, -.06), (.1, .02), (.05, .11), (0, .13)], (124, 122, 52), 1.0, 7, occ=False)


def tree(x, y, h, spread, n, seed):
    """A broad evergreen: a forked trunk and clouds of small leaves."""
    rnd = np.random.RandomState(seed)
    tops = []
    for i in range(6):
        a = 2 * PI * i / 6 + rnd.uniform(-.4, .4)
        r = spread * rnd.uniform(.25, .62)
        e = np.array([x + r * math.cos(a), y + r * math.sin(a), h * rnd.uniform(.55, .82)])
        m = np.array([x + r * .3 * math.cos(a), y + r * .3 * math.sin(a), h * .42])
        tube("Enamel", [(x, y, 0), (x + .05, y, h * .18), m, e], [.26, .2, .12, .04], (104, 90, 74), .95, 8)
        tops.append(e)
    c = []
    for i in range(26):
        e = tops[i % 6] + rnd.normal(size=3) * np.array([spread * .26, spread * .26, h * .12])
        s = spread * rnd.uniform(.20, .34)
        d = rnd.normal(size=(n // 26, 3))
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        c.append(e + d * s * rnd.uniform(.6, 1.0, (len(d), 1)) * np.array([1, 1, .72]))
    leaves([(58, 86, 34), (74, 102, 40), (46, 72, 30), (98, 116, 46)], np.concatenate(c), .105, seed)


def fence():
    """NE 16th Street's fence: stuccoed piers with pyramid caps, a low wall, white pickets, a gate."""
    x = -21.5
    stone = (150, 142, 128)
    ys = [-3.5, 1.7, 6.8, 12.58, 18.23, 23.88, 26.65, 32.26, 37.0, 40.6, 44.8, 50.0, 55.6, 61.2]
    white = (236, 236, 232)
    for y in ys:
        c = jitter(CREAM, .02)
        solid("Stucco", sorted_plan(x - .36, x + .36, y - .36, y + .36), -.1, 2.72, c, .35)
        solid("Stucco", sorted_plan(x - .42, x + .42, y - .42, y + .42), -.1, .32, c, .5)
        solid("Stucco", sorted_plan(x - .47, x + .47, y - .47, y + .47), 2.72, 2.86, stone, .6)
        cap = [np.array([x + a * .47, y + b * .47, 2.86]) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for i in range(4):
            p, q = cap[i], cap[(i + 1) % 4]
            G.quad("Stucco", [p, q, (x, y, 3.13)], (p + q) / 2 - np.array([x, y, 2.0]), stone, .6)
    for i, (a, b) in enumerate(zip(ys[:-1], ys[1:])):
        a, b = a + .36, b - .36
        if b - a < .5:
            continue
        if i == 5:                                                           # the gate, standing open
            foot, tip = np.array([x + .05, b, 0]), np.array([x + 1.75, b - .75, 0])
            for z in (.35, 1.2, 2.2):
                tube("Enamel", [foot + Z * z, tip + Z * z], .022, white, .4, 6)
            for k in range(14):
                q = foot + (tip - foot) * k / 13
                tube("Enamel", [q + Z * .15, q + Z * 2.4], .012, white, .4, 4)
            continue
        box("Stucco", (x - .13, a, -.1), (x + .13, b, .52), CREAM, .45, "xXyYZ")
        box("Stucco", (x - .17, a, .52), (x + .17, b, .60), stone, .6, "xXyYzZ")
        for z in (.78, 2.12):
            box("Enamel", (x - .02, a, z - .02), (x + .02, b, z + .02), white, .4, "xXzZ", False)
        k = int((b - a) / .138)
        for j in range(k + 1):
            y = a + (b - a) * j / k
            big = j % 12 == 6
            r = .035 if big else .0125
            box("Enamel", (x - r, y - r, .62), (x + r, y + r, 2.42 if not big else 2.38), white, .4, "xXyYZ", False)
            if not big:
                lathe("Enamel", (x, y, 0), [(.012, 2.40), (.024, 2.42), (.016, 2.45), (.034, 2.49), (.026, 2.53), (0, 2.55)], white, .4, 5, occ=False)


def handrail(pts, posts, r=.021, z=.92):
    """An iron rail with a curled end and balusters: pts along its foot."""
    p = np.array(pts, float)
    tube("Enamel", p + Z * z, r, IRON, .5, 8)
    tube("Enamel", p + Z * .14, r * .7, IRON, .5, 6)
    e = (p[0] - p[1]) / np.linalg.norm(p[0] - p[1])
    c = p[0] + Z * (z - .07)
    tube("Enamel", [c + Z * .07 * math.cos(t) + e * .11 * math.sin(t) for t in np.linspace(0, PI * 1.35, 10)], r * .85, IRON, .5, 6)
    n = max(2, posts)
    for i in range(n):
        s = i / (n - 1) * (len(p) - 1)
        j = min(int(s), len(p) - 2)
        q = p[j] + (p[j + 1] - p[j]) * (s - j)
        end = i in (0, n - 1)
        tube("Enamel", [q + Z * (0 if end else .14), q + Z * z], .019 if end else .010, IRON, .5, 6)


def floodlight(x, y, z, yaw=0.0):
    tube("Enamel", [(x, y, z - .5), (x, y, z + .28)], .04, IRON, .6, 8)
    box("Enamel", (x - .34, y - .05, z + .24), (x + .34, y + .05, z + .32), IRON, .6)
    for s in (-1, 1):
        a = np.array([x + s * .24, y + .0, z + .34])
        tube("Enamel", [a, a + Z * .12], .02, IRON, .6, 6)
        tube("Enamel", [a + np.array([0, -.10, .10]), a + np.array([0, .16, .36])], .095, IRON, .5, 10)
        G.quad("Enamel", [a + np.array([dx, .165 + dz * .7, .365 - dz * .7]) for dx, dz in ((-.07, -.07), (.07, -.07), (.07, .07), (-.07, .07))], (0, 1, 1), (236, 228, 200), .2)


def sandwich(x, y, yaw, words, face, ink, h=1.05, z0=0.0):
    ca, sa = math.cos(yaw), math.sin(yaw)
    n = np.array([sa, -ca])
    for s in (1, -1):
        w = Wall(np.array([x, y]) + n * s * .26, n * s)
        lean = .26
        for q, c, k in ((rect(-.32, .32, 0, h), (236, 236, 236), 0), (rect(-.27, .27, .12, h - .10), face, .004)):
            P = [w.p(u, lean * z / h * .95 - k, z + z0) for u, z in q]
            G.quad("Enamel", P, w.n + Z * .2, c, .4, k == 0)
            if k == 0:
                G.quad("Enamel", [p - w.n * .025 for p in P], -w.n, c, .4)
        for i, (t, z, sz) in enumerate(words):
            before = len(G.d.get(("Enamel", False), []))
            text(w, t, 0, z, sz, 0, ink)
            for e in G.d[("Enamel", False)][before:]:
                e[0][:] = e[0] - w.n * ((e[0][:, 2:] / h) * lean * .95 - .009) + Z * z0


def grounds():
    grey, pink = (196, 188, 184), (214, 190, 178)
    walk = (240, 236, 228)
    # the steps: three risers, their treads edged in grey tile
    zs = [.17, .34, .51]
    for k, z in enumerate(zs):
        loop = terrace_plan(k)
        for a, b in zip(loop[:-1], loop[1:]):
            m = (a + b) / 2 - np.array([.55, -5.0])
            e = b - a
            out = np.array([e[1], -e[0]])
            out = out if out @ m > 0 else -out
            G.quad("Stucco", [(*a, z - .17 - .1 * (k == 0)), (*b, z - .17 - .1 * (k == 0)), (*b, z - .035), (*a, z - .035)], (*out, 0), jitter((190, 178, 162), .05), .35)
            o = out / np.linalg.norm(out) * .025
            G.quad("Stucco", [(*(a + o), z - .035), (*(b + o), z - .035), (*(b + o), z), (*(a + o), z)], (*out, 0), jitter((172, 170, 168), .05), .3)
        inner = terrace_plan(k + 1 if k < 2 else k + .9)
        L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(loop, axis=0), axis=1))])
        n = int(L[-1] / .31)
        s = np.linspace(0, L[-1], n + 1)
        ring = lambda q: np.stack([np.interp(s, L, q[:, 0]), np.interp(s, L, q[:, 1])], 1)
        A, B = ring(loop), ring(inner)
        for i in range(n):
            G.quad("Stucco", [(*A[i], z), (*A[i + 1], z), (*B[i + 1], z + .004), (*B[i], z + .004)], Z, jitter((178, 176, 174) if i % 2 else (186, 178, 172), .06), .3)
    beds = [rect(-3.1, -.55, -9.55, -7.55), rect(1.65, 4.05, -9.55, -7.55)]
    top = terrace_plan(2.9)
    zt = lambda y: np.interp(y, [-9.7, -6.5, -3.0], [.515, .70, FL])
    G.quad("Stucco", [(-6.9, -2.99, -.1), (8.0, -2.99, -.1), (8.0, -2.99, FL - .01), (-6.9, -2.99, FL - .01)], -Y, (186, 178, 168), .35)   # the riser behind the steps' ends
    pavers(top, zt, .3, (196, 192, 190), [rect(b[0][0] - .12, b[2][0] + .12, b[0][1] - .12, b[2][1] + .12) for b in beds])
    for a, b in zip(top[:-1], top[1:]):                                      # the terrace's sides, above the top tread
        for f0, f1 in zip(np.linspace(0, 1, 7)[:-1], np.linspace(0, 1, 7)[1:]) if abs(b[1] - a[1]) > 1 else ((0, 1),):
            p, q = a + (b - a) * f0, a + (b - a) * f1
            out = np.array([q[1] - p[1], p[0] - q[0]])
            out = out if out @ ((p + q) / 2 - np.array([.55, -5.0])) > 0 else -out
            G.quad("Stucco", [(*p, .44), (*q, .44), (*q, float(zt(q[1]))), (*p, float(zt(p[1])))], (*out, 0), (186, 178, 168), .35)
    # the pink field in the paving, and the grey apron at the doors
    pink_z, grey_z = (lambda y: zt(y) + .006), (lambda y: zt(y) + .006)
    for x0, x1 in ((-5.2, -3.4), (-.3, 1.4), (4.3, 6.4)):
        pavers(rect(x0, x1, -9.0, -5.1), pink_z, .3, (218, 194, 182))
    pavers(rect(-5.84, 6.3, -4.9, -2.0), grey_z, .3, (164, 166, 174))
    pavers(rect(-6.9, -5.84, -3.0, -2.0), grey_z, .3, (164, 166, 174))
    for i, b in enumerate(beds):
        x0, y0, x1, y1 = b[0][0], b[0][1], b[2][0], b[2][1]
        for lo, hi in (((x0 - .12, y0 - .12), (x1 + .12, y0)), ((x0 - .12, y1), (x1 + .12, y1 + .12)), ((x0 - .12, y0), (x0, y1)), ((x1, y0), (x1 + .12, y1))):
            box("Stucco", (*lo, .3), (*hi, .68), (176, 172, 168), .3, "xXyYZ")
        G.quad("Ground", [(x0, y0, .60), (x1, y0, .60), (x1, y1, .60), (x0, y1, .60)], Z, (150, 128, 104), MULCH)
        grasses(x0, x1, y0, y1, .58, 1700, .44, 40 + i)
        xm = (x0 + x1) / 2
        floodlight(xm, y0 + .5, .95)
        tube("Enamel", [(xm + .75, y0 + .35, .5), (xm + .75, y0 + .35, 1.22)], .075, IRON, .5, 12)
        lathe("Enamel", (xm + .75, y0 + .35), [(.075, 1.22), (.085, 1.24), (.085, 1.30), (.05, 1.35), (0, 1.36)], IRON, .5, 12)
    # the handrails
    for x, a in ((-6.75, -.35), (-3.25, 0), (-.40, 0), (1.45, 0), (4.25, 0), (7.4, .35)):
        yb = -10.65 if abs(x) < 6 else -8.9
        handrail([(x + a, yb, .12), (x + a * .5, yb + .95, .50), (x, yb + 1.9, .60)], 8)
    # the planters at the porch's ends
    for x0, x1, y0, y1 in ((-10.1, -6.7, -5.6, -3.75), (8.6, 12.3, -5.4, -2.9)):
        for lo, hi in (((x0, y0), (x1, y0 + .18)), ((x0, y1 - .18), (x1, y1)), ((x0, y0), (x0 + .18, y1)), ((x1 - .18, y0), (x1, y1))):
            box("Stucco", (*lo, -.1), (*hi, .86), CREAM, .35, "xXyYZ")
        G.quad("Ground", [(x0, y0, .74), (x1, y0, .74), (x1, y1, .74), (x0, y1, .74)], Z, (150, 128, 104), MULCH)
        grasses(x0 + .25, x1 - .25, y0 + .25, y1 - .25, .72, 1500, .42, int(90 + x0))
        for i in range(3):
            bush(x0 + .8 + i * 1.1, (y0 + y1) / 2, .35, .35, .55, 170, int(200 + x0 + i), ((92, 118, 60), (120, 134, 78), (70, 100, 52)), .12, .72)
    # the ramp on the south side with its wall and rail
    q = [(8.0, -8.3), (13.6, -5.6), (15.6, -2.2)]
    for (a, b), (za, zb) in zip(zip(q[:-1], q[1:]), ((.95, 1.05), (1.05, 1.10))):
        a, b = np.array(a), np.array(b)
        e = (b - a) / np.linalg.norm(b - a)
        n = np.array([e[1], -e[0]]) * .1
        solid("Stucco", [a - n, b - n, b + n, a + n], -.1, [za, zb, zb, za], CREAM, .35)
        handrail([(*(a - n * 3), .1), (*(b - n * 3), .12)], 9, z=1.05)
    G.quad("Ground", [(8.0, -8.0, .05), (13.4, -5.4, .30), (12.4, -2.9, .5), (7.6, -5.0, .6)], Z, (188, 182, 180), PALE)
    # the paved apron, the sidewalks, the lawns
    pavers([(-9.4, -11.6), (12.8, -11.6), (12.8, -5.6), (9.5, -8.2), (8.0, -8.6), (-6.9, -7.4), (-6.9, -3.4), (-9.4, -3.4)], .016, .4, (222, 196, 182))
    slabs(-23.4, 29.0, -17.0, -11.6, .02, 1.8, (204, 199, 188))
    slabs(-23.4, -21.95, -11.6, 60.0, .02, 1.5, (204, 199, 188))
    flat(rect(-25.0, -23.4, -17.0, 60.0), .012, LAWN, (250, 255, 226))
    church = [(-9.4, -11.6), (-9.4, -3.4), (-6.9, -3.4), (-6.9, 50.0), (-7.2, 52.0), (0, 56.0), (7.2, 52.0), (6.9, 50.0), (6.9, -3.0), (12.8, -5.6), (12.8, -11.6)]
    # north and east lawns, the path from the gate to the porch, the south garden
    path = [(-21.95, 25.4), (-21.95, 27.0), (-13.8, 26.9), (-13.8, 28.4), (-10.6, 28.4), (-10.6, 25.2)]
    flat([(-21.95, -11.6), (-9.4, -11.6), (-9.4, -3.4), (-6.9, -3.4), (-6.9, 44.0), (-21.95, 44.0)], .015, LAWN, (250, 255, 226), [path])
    pavers(path, .03, .9, (204, 199, 188))
    # mown grass: blades standing in the lawns people walk past
    turf([(-21.0, -11.5), (-9.5, -11.5), (-9.5, -3.5), (-7.6, -3.5), (-7.6, 25.0), (-21.0, 25.0)], 14000, 61)
    turf([(13.0, -11.5), (20.4, -11.5), (20.4, -2.0), (13.0, -4.6)], 6000, 62)
    turf([(-24.9, -16.9), (-23.5, -16.9), (-23.5, 40.0), (-24.9, 40.0)], 4000, 63)
    flat([(-21.95, 44.0), (-6.9, 44.0), (-6.9, 50), (0, 55), (6.9, 50.0), (6.9, 44.0), (29, 44), (29, 60), (-21.95, 60)], .015, CONC, (112, 112, 114))
    for i in range(9):                                                       # parking bays along the east side
        box("Enamel", (-18.0 + i * 5.0, 57.0, .016), (-17.9 + i * 5.0, 60.0, .024), (226, 226, 220), .8, "Z", False)
    fc, fr = (19.8, 12.6), 3.1
    ring = disc(*fc, fr, 40)
    walkS = [(20.6, -11.6), (22.0, -11.6), (22.0, -1.6), (20.75, 9.75), (18.85, 9.75), (20.6, -1.6)]
    pathE = [(19.0, 15.75), (20.6, 15.75), (20.6, 27.0), (14.6, 32.4), (12.6, 32.4), (12.6, 30.6), (14.0, 30.6), (19.0, 26.2)]
    flat([(12.8, -11.6), (29, -11.6), (29, 44), (6.9, 44), (6.9, -3.0), (12.8, -5.6)], .015, LAWN, (250, 255, 226), [ring, walkS, pathE])
    G.quad("Ground", [(29, -11.6, .015), (31.4, -11.6, -1.0), (31.4, 60, -1.0), (29, 60, .015)], Z + X * .4, (250, 255, 226), LAWN)   # the bank down to the next lot
    for p in (walkS, pathE):
        pavers(p, .03, .24, (196, 158, 140))
    pavers(ring, .034, .24, (204, 168, 150))
    fountain(*fc)
    fence()
    # flagpole, planting
    tube("Enamel", [(-14.3, -6.0, 0), (-14.3, -6.0, 9.4)], [.055, .03], (92, 76, 60), .5, 10)
    lathe("Enamel", (-14.3, -6.0), [(0, 9.4), (.07, 9.46), (.07, 9.54), (0, 9.6)], (214, 180, 90), .3, 10)
    flag()
    hedge(-18.6, -12.6, -4.6, -3.7, .75, 11)
    hedge(-12.2, -10.9, -7.2, -5.9, .62, 12)
    bush(-20.6, -9.6, 1.2, 1.2, 1.15, 700, 13, ((96, 124, 52), (78, 108, 44), (116, 138, 66)), .16)
    for i, y in enumerate(np.arange(5.6, 27.0, 1.35)):                        # the bed along the north aisle
        bush(-9.95, y, .42, .5, RNG.uniform(.45, .85), 150, 300 + i, LEAF, .10)
        if i % 4 == 1:
            tube("Enamel", [(-10.6, y + .5, 0), (-10.6, y + .5, .35)], .03, IRON, .6, 6)
            tube("Enamel", [(-10.7, y + .5, .30), (-10.5, y + .5, .55)], .10, IRON, .6, 8)
    for i, y in enumerate(np.arange(35.0, 45.0, 1.25)):
        bush(-9.95, y, .42, .5, RNG.uniform(.4, .7), 130, 340 + i, LEAF, .10)
    for i, y in enumerate(np.arange(5.2, 28.6, 1.3)):
        bush(10.1, y, .55, .6, RNG.uniform(.6, 1.2), 190, 360 + i, LEAF, .12)
    for i, y in enumerate(np.arange(34.6, 47.0, 1.5)):
        bush(10.0, y, .45, .6, RNG.uniform(.4, .8), 130, 390 + i, LEAF, .11)
    for i in range(16):
        a = 2 * PI * i / 16
        if abs(math.sin(a)) < .93:
            bush(fc[0] + 3.9 * math.cos(a), fc[1] + 3.9 * math.sin(a), .5, .5, .6, 160, 420 + i, LEAF, .10)
    hedge(23.2, 28.4, -2.4, -1.2, 1.2, 14)
    bush(13.4, -3.6, .7, .7, 1.7, 300, 441, ((104, 50, 60), (130, 60, 66), (80, 60, 44), (96, 84, 50)), .22)    # the ti plants by the ramp
    bush(18.0, -3.4, 1.6, 1.0, 1.0, 420, 442)
    bush(20.0, -2.6, 1.2, 1.0, 1.4, 420, 443)
    # palms: the coconut palms on the north lawn, royals along the drive and in the garden
    palm(-10.9, 8.6, 9.0, 22, 1, .21, True, 3.9)
    palm(-15.6, -3.2, 3.6, 16, 2, .15, False, 2.5)
    palm(-18.4, 1.4, 5.4, 17, 3, .16, False, 2.8)
    palm(16.6, -13.0, 10.6, 18, 4, .27, True, 3.3)
    palm(25.6, -13.0, 9.6, 18, 5, .27, True, 3.3)
    palm(12.4, 8.6, 7.4, 17, 6, .2, True, 2.8)
    palm(12.8, 17.6, 6.6, 17, 7, .2, True, 2.8)
    palm(13.0, 24.4, 7.2, 17, 8, .2, True, 2.8)
    palm(23.8, 20.4, 7.0, 18, 9, .18, False, 3.0)
    palm(26.0, 8.0, 8.2, 18, 10, .18, False, 3.0)
    tree(26.6, -.6, 9.5, 4.6, 5200, 21)
    tree(26.4, 29.0, 8.5, 4.2, 4200, 22)
    sandwich(-.45, -11.2, .35, [("VOX", .78, .15), ("DEI", .62, .15), ("CHORAL EVENSONG", .42, .048), ("SUNDAY 5 PM", .33, .05)], (44, 50, 104), (236, 226, 206))
    sandwich(3.0, -4.1, .12, [("OPEN", .82, .15), ("for", .70, .09), ("PRAYER", .56, .12), ("and", .46, .08), ("TOURS", .32, .12)], (244, 244, 246), (52, 72, 130), z0=FL)


def flag():
    """The flag, hanging in light air."""
    n = 14
    o = np.array([-14.3, -6.0, 9.25])
    s, t = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, 14), indexing="ij")
    P = np.stack([o[0] + .03 + .55 * s + .05 * np.sin(s * 9 + t * 2), o[1] + .13 * np.sin(s * 10 + t * 1.5), o[2] - 1.0 * t - .85 * s ** .8], -1)
    for j in range(13):
        c = (178, 38, 48) if j % 2 == 0 else (236, 234, 228)
        G.sheet("Leaf", P[:, j:j + 2], (0, -1, .1), c, 1.0, False, True)
    q = P[:7, :8] + np.array([0, -.012, 0])
    G.sheet("Leaf", q, (0, -1, .1), (44, 52, 104), 1.0, False)
    G.sheet("Leaf", P[:7, :8] + np.array([0, .012, 0]), (0, 1, .1), (44, 52, 104), 1.0, False)


def fountain(x, y):
    st = (206, 196, 176)
    lathe("Stucco", (x, y), [(1.42, 0), (1.42, .10), (1.34, .14), (1.34, .44), (1.44, .50), (1.44, .58), (1.22, .58), (1.22, .18)], st, .45, 40)
    lathe("Glass", (x, y), [(1.23, .44), (0, .441)], (60, 86, 90), lit_room(False), 40)
    lathe("Stucco", (x, y), [(.26, .15), (.26, .52), (.16, .6), (.12, .95), (.20, 1.06), (.62, 1.24), (.70, 1.34), (.62, 1.34), (.2, 1.24)], st, .45, 28)
    lathe("Stucco", (x, y), [(.10, 1.2), (.08, 1.55), (.13, 1.62), (.36, 1.72), (.40, 1.79), (.33, 1.79), (.08, 1.74), (.06, 1.95), (.10, 2.03), (.05, 2.12), (0, 2.16)], st, .45, 20)
    # the brick ring round it
    lathe("Stucco", (x, y), [(1.9, .03), (1.9, .06), (1.42, .06)], (176, 126, 104), .45, 40)


# --- The whole ----------------------------------------------------------------------------------------------------------------
def model():
    for part in (west_gable, porch, front_piers, aisle_fronts, sides, side_blocks, stair_turret, tower, east_end, grounds):
        before, t0 = count(), time.time()
        part()
        print("PART %-14s %7d  %.1f s" % (part.__name__, count() - before, time.time() - t0))


def count():
    return sum(len(p[0]) // 3 for v in G.d.values() for p in v)


# --- The baked shadow and the weathering ------------------------------------------------------------------------------------------
REACH = 1.0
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


def refine(P, N, C, longest_ok):
    """Splits triangles' longest edges until all are under longest_ok."""
    out = [[], [], []]
    P, N, C = P.reshape(-1, 3, 3), N.reshape(-1, 3, 3), C.reshape(-1, 3, 4)
    while len(P):
        L = np.linalg.norm(P - np.roll(P, -1, 1), axis=2)
        i, big = L.argmax(1), L.max(1) > longest_ok
        for o, a in zip(out, (P, N, C)):
            o.append(a[~big].reshape(-1, a.shape[2]))
        if not big.any():
            break
        P, N, C, i = P[big], N[big], C[big], i[big]
        r = np.arange(len(P))
        j, k = (i + 1) % 3, (i + 2) % 3
        new = []
        for a in (P, N, C):
            m = (a[r, i] + a[r, j]) / 2
            new.append(np.concatenate([np.stack([a[r, i], m, a[r, k]], 1), np.stack([m, a[r, j], a[r, k]], 1)]))
        P, N, C = new
    return [np.concatenate(o) for o in out]


def weather(P, N, bvh):
    """Stucco's colour by place: broad patches, rain streaks under ledges, grime on tops and at the foot,
    the north side's warmer, dustier tone."""
    first, index = cells(P, N, .08)
    out = np.ones((len(first), 3))
    up = Vector((0, 0, 1))
    for n, row in enumerate(np.concatenate([P[first], N[first]], 1)):
        x, y, z, nx, ny, nz = row
        v = Vector((x * .31, y * .31, z * .24))
        f = 1 + .055 * noise.noise(v) + .035 * noise.noise(v * 4.1)
        c = np.array([f, f, f])
        warm = .5 + .5 * noise.noise(Vector((x * .17 + 9, y * .17, z * .2)))
        c *= (1, 1 - .012 * warm, 1 - .035 * warm)
        if nx < -.5:
            c *= (.975, .945, .895)
        if nz > .35:
            g = .22 + .16 * noise.noise(v * 6)
            c *= (1 - g, 1 - g * 1.03, 1 - g * 1.1)
        elif abs(nz) < .5 and z > 1.0:
            hit = bvh.ray_cast(Vector((x, y, z)) + Vector((nx, ny, nz)) * .02, up, 2.6)
            if hit[0] is not None and hit[3] > .02:
                along = x * abs(ny) + y * abs(nx)
                s = (1 - hit[3] / 2.6) * max(0, .5 + .9 * noise.noise(Vector((along * 2.6, 3.1, z * .10))) - .25)
                c *= (1 - .11 * s, 1 - .125 * s, 1 - .16 * s)
        g = max(0, 1 - max(z, 0) / 1.3) * (.13 + .10 * noise.noise(Vector((x * 1.3, y * 1.3, 0))))
        c *= (1 - g * .9, 1 - g, 1 - g * 1.2)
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
    P = np.concatenate([P, [(-60, -60, -.02), (90, -60, -.02), (90, 110, -.02), (-60, -60, -.02), (90, 110, -.02), (-60, 110, -.02)]])
    bvh = BVHTree.FromPolygons([tuple(p) for p in P], [(i, i + 1, i + 2) for i in range(0, len(P), 3)])
    print("BVH %.1f s" % time.process_time())
    out = {}
    for (kind, occ), (P, N, C) in joined.items():
        if kind == "Stucco":
            P, N, C = refine(P, N, C, 1.05)
        elif kind == "Ground":
            P, N, C = refine(P, N, C, 1.6)
        if kind in ("Stucco", "Ground") or (kind == "Enamel" and occ):
            o = openness(P, N, bvh)
            C = C.copy()
            C[:, :3] *= (1 - (.36 if kind == "Stucco" else .45) * (1 - o))[:, None]
        if kind == "Stucco":
            C[:, :3] *= weather(P, N, bvh)
        print("BAKED %-8s %7d  %.1f s" % (kind, len(P) // 3, time.process_time()))
        e = out.setdefault(kind, [[], [], [], []])
        for o_, a in zip(e, (P, N, C, world_uv(P))):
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

    def image(self, name, per, data=False):
        n = self.new("ShaderNodeTexImage")
        n.image = bpy.data.images.load(os.path.join(GROUND_TEX, name), check_existing=True)
        if data:
            n.image.colorspace_settings.name = "Non-Color"
        uv = self.new("ShaderNodeUVMap", uv_map="uv")
        s = self.new("ShaderNodeVectorMath", operation="SCALE")
        self.link(uv.outputs[0], s.inputs[0])
        s.inputs["Scale"].default_value = 1 / per
        self.link(s.outputs[0], n.inputs["Vector"])
        return n

    def normal(self, name, per, strength):
        n = self.image(name, per, True)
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
    elif kind == "Enamel":
        g.link(alpha, b.inputs["Roughness"])
    elif kind == "Leaf":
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
    # the city round it, plainly: the streets, the ground, the Marriott's garage, the towers (preview only)
    plain("ground", (-300, -300, -.6), (300, 300, -.02), .16)
    plain("apron", (-60, -26, -.3), (60, -17, -.012), (.50, .48, .44))
    plain("bayshore", (-300, -38, -.3), (300, -26, -.012), .05)
    plain("ne16", (-37, -300, -.3), (-25.0, 300, -.012), .05)
    plain("garage", (-72, -30, 0), (-42, 40, 15), .55)
    plain("hotel", (-110, 30, 0), (-80, 60, 80), .5)
    plain("grand", (-60, 130, 0), (20, 150, 110), .45)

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
    # an afternoon sky: blue above, pale at the horizon, and the sun in the south-west on the front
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


SUN = (.50, -.62, .72)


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
    """A solved Street View camera: its compass heading (corrected) against the nave's bearing, 89.2."""
    a, p = math.radians(heading - 89.2), math.radians(pitch)
    look = np.array([math.sin(a) * math.cos(p), math.cos(a) * math.cos(p), math.sin(p)])
    return eye, tuple(np.array(eye) + look), fov, (1547, 784)


PW_, PN_, PE_ = (-5.58, -20.01, 2.15), (-29.57, 18.51, 2.35), (-28.01, 70.94, 2.55)
VIEWS = {
    "day": ((-7.5, -31.0, 2.2), (2.6, 0.0, 10.4), 50, (1600, 1200)),
    "street": ((14.6, -17.0, 1.7), (-.6, 1.0, 8.0), 66, (1500, 1100)),
    "close": ((-3.2, -9.8, 2.3), (1.0, -2.6, 3.7), 48, (1500, 1050)),
    "rose": ((-2.0, -17.0, 8.0), (0.0, -.7, 12.4), 40, (1400, 1150)),
    "tower": ((6.0, -24.0, 8.0), (17.0, 1.0, 19.0), 42, (1050, 1400)),
    "garden": ((28.4, 21.5, 2.2), (7.0, 9.0, 6.6), 66, (1500, 1000)),
    "aerial": ((-42.0, -42.0, 44.0), (2.0, 20.0, 6.0), 38, (1600, 1100)),
    "aerial_se": ((52.0, 82.0, 42.0), (2.0, 26.0, 6.0), 38, (1600, 1100)),
    "match": pano(PW_, 89.89, 12, 90),
    "match_rose": pano(PW_, 93.89, 32, 35),
    "match_porch": pano(PW_, 93.89, 10, 35),
    "match_tower": pano(PW_, 120.89, 32, 28),
    "match_n": pano(PN_, 180.62, 8, 90),
    "match_n40": pano(PN_, 200.62, 11, 40),
    "match_ne": pano(PE_, 232.53, 13, 35),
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
    shade = name in ("match_n", "match_n40", "match_ne")                     # the north side, where the camera opens up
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
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SHOTS, "trinity_cathedral.blend"), compress=True)


main()
