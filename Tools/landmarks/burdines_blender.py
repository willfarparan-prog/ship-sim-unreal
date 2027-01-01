"""Models the Burdines flagship (now Ross), 22 East Flagler Street (burdines.py has its
dimensions and sources) in Blender and writes what the game takes: triangles by landmark
material with their colours.

  blender -b --factory-startup -P Tools/landmarks/burdines_blender.py [-- --render day night street match ...]

Writes models/burdines_geo.npz and, with --render, pictures of exactly that data to
Saved/Landmarks/burdines/ (and burdines.blend there, to look round it).

The frame is burdines.py's: x along the front from its east corner (to the right as one
faces it from Flagler Street), y into the lot, z up. The concrete front is built as a grid
of cells round its openings (no ear clipping, so no slivers).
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
import burdines as BU  # noqa: E402
OL = BU
from kit import lin  # noqa: E402
from letters import lay_out  # noqa: E402

PROJECT = os.path.dirname(os.path.dirname(HERE))
SHOTS = os.path.join(PROJECT, "Saved", "Landmarks", "burdines")
TEXTURES = os.path.join(PROJECT, "Tools", "textures", "ground")

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
RNG = random.Random(1926)
W = BU.W
MID = W / 2
Z = np.array([0.0, 0.0, 1.0])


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

    def quad(self, kind, pts, want, colour, alpha=0.1, shade=1.0, vscale=1.0, uvs=None, alphas=None):
        """A quad (4 points, in order round) facing `want`."""
        p = [np.asarray(q, float) for q in pts]
        n = np.cross(p[1] - p[0], p[2] - p[0])
        ln = np.linalg.norm(n)
        if ln < 1e-9:
            n = np.cross(p[2] - p[0], p[3] - p[0])
            ln = np.linalg.norm(n)
            if ln < 1e-9:
                return
        n /= ln
        order = [0, 1, 2, 3]
        if np.dot(n, want) < 0:
            order = [3, 2, 1, 0]
            n = -n
        p = [p[i] for i in order]
        al = [alphas[i] for i in order] if alphas is not None else [alpha] * 4
        if abs(n[2]) > 0.7:
            uv = [(q[0], q[1]) for q in p]
        else:
            t = np.array([-n[1], n[0], 0.0])
            uv = [(float(q @ t), q[2] * vscale) for q in p]
        rgb = [v * shade for v in self.colour(colour)]
        e = self.d.setdefault(kind, ([], [], [], []))
        for tri in ((0, 1, 2), (0, 2, 3)):
            for k in tri:
                e[0].append(p[k])
                e[1].append(n)
                e[2].append(rgb + [al[k]])
                e[3].append(uv[k])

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
            uv = [(q[0], q[1]) for q in p]
        else:
            t = np.array([-n[1], n[0], 0.0])
            uv = [(float(q @ t), q[2]) for q in p]
        rgb = [v * shade for v in self.colour(colour)]
        e = self.d.setdefault(kind, ([], [], [], []))
        for k in range(3):
            e[0].append(p[k])
            e[1].append(n)
            e[2].append(rgb + [alpha])
            e[3].append(uv[k])

    def tris(self):
        return sum(len(v[0]) // 3 for v in self.d.values())

    def arrays(self):
        return {k: [np.array(a, float) for a in v] for k, v in self.d.items() if v[0]}


G = Geo()


def jitter(c, amount=0.04):
    f = 1.0 + RNG.uniform(-amount, amount)
    return (min(255, int(c[0] * f)), min(255, int(c[1] * f)), min(255, int(c[2] * f)))


def box(kind, lo, hi, colour, alpha, faces="xXyYzZ", shade=1.0):
    """An axis-aligned box in the frame: lower-case face = the low side of that axis."""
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


def prism(kind, ring, z0, z1, colour, alpha, caps="ZzS", shade=1.0, cx=None):
    """A convex plan ring [(x, y)] extruded from z0 to z1 (the sides S, top Z, bottom z)."""
    ring = [np.array(p, float) for p in ring]
    c = np.mean(ring, 0) if cx is None else np.array(cx, float)
    n = len(ring)
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        out = np.array([(a + b)[0] / 2 - c[0], (a + b)[1] / 2 - c[1], 0.0])
        if "S" in caps:
            G.quad(kind, [(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)], out, colour, alpha, shade)
        if "Z" in caps:
            G.tri(kind, [(a[0], a[1], z1), (b[0], b[1], z1), (c[0], c[1], z1)], Z, colour, alpha, shade)
        if "z" in caps:
            G.tri(kind, [(a[0], a[1], z0), (b[0], b[1], z0), (c[0], c[1], z0)], -Z, colour, alpha, shade)


def prism_y(kind, ring_xz, y0, y1, colour, alpha, shade=1.0):
    """A convex outline in the x-z plane extruded along y (front face at y0)."""
    ring = [np.array(p, float) for p in ring_xz]
    c = np.mean(ring, 0)
    n = len(ring)
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        out = np.array([(a + b)[0] / 2 - c[0], 0.0, (a + b)[1] / 2 - c[1]])
        G.quad(kind, [(a[0], y0, a[1]), (b[0], y0, b[1]), (b[0], y1, b[1]), (a[0], y1, a[1])], out, colour, alpha, shade)
        G.tri(kind, [(a[0], y0, a[1]), (b[0], y0, b[1]), (c[0], y0, c[1])], -np.array([0, 1.0, 0]), colour, alpha, shade)
        G.tri(kind, [(a[0], y1, a[1]), (b[0], y1, b[1]), (c[0], y1, c[1])], np.array([0, 1.0, 0]), colour, alpha, shade)


def tube(kind, path, r, colour, alpha, sides=6, shade=1.0):
    """A round bar along a 3D polyline."""
    path = [np.array(p, float) for p in path]
    path = [p for i, p in enumerate(path) if i == 0 or np.linalg.norm(p - path[i - 1]) > 1e-4]
    if len(path) < 2:
        return
    rings = []
    for i, p in enumerate(path):
        t = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)])
        t /= np.linalg.norm(t)
        a = np.cross(t, [0, 0, 1.0])
        if np.linalg.norm(a) < 1e-6:
            a = np.cross(t, [1.0, 0, 0])
        a /= np.linalg.norm(a)
        b = np.cross(t, a)
        rings.append([p + r * (math.cos(2 * math.pi * k / sides) * a + math.sin(2 * math.pi * k / sides) * b) for k in range(sides)])
    for i in range(len(path) - 1):
        for k in range(sides):
            q = [rings[i][k], rings[i][(k + 1) % sides], rings[i + 1][(k + 1) % sides], rings[i + 1][k]]
            mid = (q[0] + q[2]) / 2 - (path[i] + path[i + 1]) / 2
            G.quad(kind, q, mid, colour, alpha, shade)


# --- Rooms behind the glass (waldorf.py's M_LandmarkGlass rule) ---------------------------------
def lit(r, on=0.55):
    return (r * 7.31 + 0.17) % 1.0 >= 1.0 - on


def room(want):
    for _ in range(64):
        r = 0.79 + 0.21 * RNG.random()
        if lit(r) == want:
            return r
    return r


def stain(z, top=0.0):
    """Grime: more near the pavement, a little everywhere, a drip under the ledges."""
    return 0.10 + 0.34 * max(0.0, 1.0 - z / 14.0) + top


# --- Walls: a plane with holes -------------------------------------------------------------------
class Plane:
    """A wall plane: pt(u, v) -> 3D, `want` its outward normal. u to the viewer's right, v up."""

    def __init__(self, fn, want):
        self.fn = fn
        self.want = np.array(want, float)

    def p(self, u, v):
        return self.fn(u, v)


FRONT = Plane(lambda u, v: (u, 0.0, v), (0, -1, 0))
D_ = BU.D


def wall(plane, u0, u1, v0, v1, holes, kind="Brick", colour=(255, 255, 255), tint=0.04, alpha=0.1):
    """Fills [u0,u1] x [v0,v1] with quads round the rectangular holes (u0, u1, v0, v1)."""
    vs = sorted({v0, v1} | {h[2] for h in holes} | {h[3] for h in holes})
    vs = [v for v in vs if v0 - 1e-9 <= v <= v1 + 1e-9]
    for a, b in zip(vs[:-1], vs[1:]):
        if b - a < 1e-6:
            continue
        cover = sorted([h for h in holes if h[2] <= a + 1e-6 and h[3] >= b - 1e-6], key=lambda h: h[0])
        cur = u0
        for h in cover:
            if h[0] > cur + 1e-6:
                _cell(plane, cur, h[0], a, b, kind, colour, tint, alpha)
            cur = max(cur, h[1])
        if cur < u1 - 1e-6:
            _cell(plane, cur, u1, a, b, kind, colour, tint, alpha)


def _cell(plane, ua, ub, va, vb, kind, colour, tint, alpha):
    c = jitter(colour, tint)
    G.quad(kind, [plane.p(ua, va), plane.p(ub, va), plane.p(ub, vb), plane.p(ua, vb)], plane.want, c, alpha)


def reveal(plane, hole, depth, kind="Brick", colour=(236, 236, 236)):
    """The four faces of a window opening, going back `depth` (the plane's inward normal)."""
    u0, u1, v0, v1 = hole
    off = -plane.want * depth
    a, b, c, d = (np.array(plane.p(u0, v0), float), np.array(plane.p(u1, v0), float),
                  np.array(plane.p(u1, v1), float), np.array(plane.p(u0, v1), float))
    ctr = (a + b + c + d) / 4 + off / 2
    for (p, q) in ((a, b), (b, c), (c, d), (d, a)):
        quad = [p, q, q + off, p + off]
        mid = sum(quad) / 4
        G.quad(kind, quad, ctr - mid, colour, 0.1)



# --- Dirt: per-vertex stain for the concrete -----------------------------------------------------
def noise(x, z):
    return (0.5 + 0.25 * math.sin(x * 1.7 + z * 0.9 + 1.3) * math.cos(z * 0.7 - x * 0.5)
            + 0.25 * math.sin(x * 4.3 + 0.7) * math.sin(z * 0.35 + 1.1))


def dirt(x, z):
    streak = max(0.0, math.sin(x * 5.3) * math.sin(x * 1.9 + 0.7))
    return float(np.clip(0.18 + 0.32 * max(0.0, 1.0 - z / 11.0) + 0.36 * noise(x, z) + 0.30 * streak * min(1.0, z / 14.0), 0.0, 0.9))


def _cell(plane, ua, ub, va, vb, kind, colour, tint, alpha):
    """A wall cell, cut into pieces about 0.9 m with the stain by vertex (the same at shared corners)."""
    nu = max(1, int(math.ceil((ub - ua) / 0.9)))
    nv = max(1, int(math.ceil((vb - va) / 0.9)))
    panel = kind == "Stucco" and colour == BU.PANEL
    for i in range(nu):
        u0, u1 = ua + (ub - ua) * i / nu, ua + (ub - ua) * (i + 1) / nu
        for j in range(nv):
            v0, v1 = va + (vb - va) * j / nv, va + (vb - va) * (j + 1) / nv
            c = jitter(colour, 0.02) if kind == "Stucco" else colour
            if panel:
                al = [0.06 + 0.22 * max(0.0, 1.0 - v / 1.4) for (u, v) in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))]
            elif kind == "Stucco":
                al = [dirt(u + plane.seed, v) for (u, v) in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))]
            else:
                al = [alpha] * 4
            G.quad(kind, [plane.p(u0, v0), plane.p(u1, v0), plane.p(u1, v1), plane.p(u0, v1)], plane.want, c, alpha, alphas=al)


_plane_init = Plane.__init__


def _pinit(self, fn, want, seed=0.0):
    _plane_init(self, fn, want)
    self.seed = seed


Plane.__init__ = _pinit
FRONT = Plane(lambda u, v: (u, 0.0, v), (0, -1, 0))


# --- Pieces ---------------------------------------------------------------------------------------
def flat(kind, x0, x1, y, z0, z1, colour, alpha, want=(0, -1, 0)):
    G.quad(kind, [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], np.array(want, float), colour, alpha)


def blocks(x0, x1, z0, z1, y, tint, want=(0, -1, 0), axis="x"):
    """A panel of glass blocks (8 in), each its own tone (alpha), on a mortar backing."""
    nx = max(1, round((x1 - x0) / BU.BLOCK))
    nz = max(1, round((z1 - z0) / BU.BLOCK))
    bx, bz = (x1 - x0) / nx, (z1 - z0) / nz
    w = np.array(want, float)
    if axis == "x":
        P = lambda a, b, yy: (a, yy, b)  # noqa: E731
    else:
        P = lambda a, b, yy: (yy, a, b)  # noqa: E731
    off = 0.02 * (1 if (want[1] if axis == "x" else want[0]) > 0 else -1)   # the mortar lies behind the blocks
    G.quad("Stucco", [P(x0, z0, y - off), P(x1, z0, y - off), P(x1, z1, y - off), P(x0, z1, y - off)], w, (190, 188, 180), 0.12)
    for i in range(nx):
        for j in range(nz):
            a0, a1 = x0 + i * bx + 0.008, x0 + (i + 1) * bx - 0.008
            b0, b1 = z0 + j * bz + 0.008, z0 + (j + 1) * bz - 0.008
            # the game's block glass: alpha is the tone and (by frac(alpha * 7.7)) the night glow:
            # most blocks stay dim, one in ten shows a lit room behind it
            f = RNG.uniform(0.72, 0.98) if RNG.random() < 0.10 else RNG.uniform(0.0, 0.18)
            va = min(1.0, (RNG.randrange(0, 7) + f) / 7.7)
            G.quad("BlockDim", [P(a0, b0, y), P(a1, b0, y), P(a1, b1, y), P(a0, b1, y)], w, jitter(tint, 0.07), va)


def frame_box(x0, x1, z0, z1, y0, y1, colour=None, alpha=0.5):
    box("Enamel", (x0, y0, z0), (x1, y1, z1), colour or BU.SASH, alpha, "yYxXzZ")


def sash_pair(x0, x1, z0, z1, y):
    """Two steel casement sashes, white, with venetian blinds behind the glass."""
    t = 0.05
    xm = (x0 + x1) / 2
    r = room(RNG.random() < 0.3)
    G.quad("Casement", [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], np.array([0, -1.0, 0]), BU.GLASS, r)
    frame_box(x0 - 0.03, x1 + 0.03, z0 - 0.04, z0 + t, y - 0.06, y + 0.02)
    frame_box(x0 - 0.03, x1 + 0.03, z1 - t, z1 + 0.04, y - 0.06, y + 0.02)
    for xx in (x0 - 0.03, xm - 0.04, x1 - 0.02):
        frame_box(xx, xx + (0.08 if xx == xm - 0.04 else 0.05), z0, z1, y - 0.06, y + 0.02)
    for (a, b) in ((x0, xm), (xm, x1)):
        frame_box(a + 0.05, b - 0.05, z0 + 0.07, z0 + 0.07 + t, y - 0.04, y)
        frame_box(a + 0.05, b - 0.05, z1 - 0.07 - t, z1 - 0.07, y - 0.04, y)
        frame_box(a + 0.05, a + 0.05 + t, z0 + 0.07, z1 - 0.07, y - 0.04, y)
        frame_box(b - 0.05 - t, b - 0.05, z0 + 0.07, z1 - 0.07, y - 0.04, y)


def band(x0, x1, rc, sash, plane_y=0.0):
    """One ribbon band of glass blocks with its sash pair, recessed in the wall."""
    bh = BU.BAND_H0 if rc == BU.ROWS[0] else BU.BAND_H
    z0, z1 = rc - bh / 2, rc + bh / 2
    y = plane_y + BU.REVEAL
    reveal(FRONT, (x0, x1, z0, z1), BU.REVEAL, "Stucco", (200, 196, 186))
    s0, s1 = sash
    blocks(x0, s0, z0, z1, y - 0.04, BU.BLOCK_C)
    blocks(s1, x1, z0, z1, y - 0.04, BU.BLOCK_C)
    sash_pair(s0, s1, z0, z1, y)
    box("Stucco", (x0 - 0.04, -0.09, z0 - 0.10), (x1 + 0.04, 0.0, z0), BU.STUCCO_CAP, 0.35, "xXyzZ")
    box("Stucco", (x0 - 0.04, y - 0.07, z0), (x0, y, z1), (230, 226, 214), 0.2, "xX")


def strip_windows():
    x0, x1 = BU.STRIP
    cw = (x1 - x0) / BU.STRIP_COLS
    holes = []
    for c in range(BU.STRIP_COLS):
        for k in range(BU.STRIP_FLOORS):
            z0 = BU.STRIP_Z0 + k * BU.STRIP_PITCH
            holes.append((x0 + c * cw + 0.08, x0 + (c + 1) * cw - 0.08, z0, z0 + BU.STRIP_PANE_H))
    return holes


def strip_fill():
    for (a, b, z0, z1) in strip_windows():
        reveal(FRONT, (a, b, z0, z1), 0.30, "Stucco", (196, 192, 182))
        blocks(a, b, z0, z1, 0.26, BU.STRIP_C)
        box("Stucco", (a - 0.03, -0.07, z0 - 0.08), (b + 0.03, 0.0, z0), BU.STUCCO_CAP, 0.3, "xXyzZ")


# --- The front ------------------------------------------------------------------------------------
def front_holes():
    holes = []
    for (x0, x1, s0, s1) in BU.BANDS:
        for rc in BU.ROWS:
            bh = BU.BAND_H0 if rc == BU.ROWS[0] else BU.BAND_H
            holes.append((x0, x1, rc - bh / 2, rc + bh / 2))
    for rc in BU.ROWS:
        holes.append((BU.SLIT_X - BU.SLIT[0] / 2, BU.SLIT_X + BU.SLIT[0] / 2, rc - BU.SLIT[1] / 2, rc + BU.SLIT[1] / 2))
    holes += strip_windows()
    return holes


def front():
    holes = front_holes()
    top_l = BU.ROOF_L
    xs = 19.0
    wall(FRONT, 0.0, xs, BU.CANOPY[1], top_l, [h for h in holes if h[1] <= xs + 1e-6], "Stucco", BU.STUCCO, 0.0)
    wall(FRONT, xs, BU.FRONT_W, BU.CANOPY[1], BU.ROOF, [h for h in holes if h[0] >= xs - 1e-6], "Stucco", BU.STUCCO, 0.0)
    # the step in the parapet
    G.quad("Stucco", [(xs, 0.0, BU.ROOF), (xs, 0.0, top_l), (xs, 0.4, top_l), (xs, 0.4, BU.ROOF)], np.array([1.0, 0, 0]), BU.STUCCO, 0.3)
    for (x0, x1, s0, s1) in BU.BANDS:
        for rc in BU.ROWS:
            band(x0, x1, rc, (s0, s1))
    for rc in BU.ROWS:                      # the narrow slits at the east end
        a, b = BU.SLIT_X - BU.SLIT[0] / 2, BU.SLIT_X + BU.SLIT[0] / 2
        z0, z1 = rc - BU.SLIT[1] / 2, rc + BU.SLIT[1] / 2
        reveal(FRONT, (a, b, z0, z1), BU.REVEAL, "Stucco", (200, 196, 186))
        blocks(a, b, z0, z1, BU.REVEAL - 0.04, BU.BLOCK_C)
    strip_fill()
    # the parapets' caps
    box("Stucco", (-0.08, -0.10, top_l), (xs, 0.42, top_l + 0.12), BU.STUCCO_CAP, 0.3, "xXyYZz")
    box("Stucco", (xs, -0.10, BU.ROOF), (BU.FRONT_W + 0.1, 0.42, BU.ROOF + 0.12), BU.STUCCO_CAP, 0.3, "xXyYZz")
    # the splayed corner and the plain wall on Miami Avenue's side
    ring = [(BU.FRONT_W, 0.0), (BU.W, BU.SPLAY)]
    for z0, z1 in ((0.0, BU.CANOPY[0]),):
        G.quad("Stucco", [(ring[0][0], ring[0][1], z0), (ring[1][0], ring[1][1], z0), (ring[1][0], ring[1][1], z1), (ring[0][0], ring[0][1], z1)], np.array([0.5, -0.8, 0]), BU.PANEL, 0.1)
    for a in range(0, 1):
        for zz0, zz1 in ((BU.CANOPY[1], BU.ROOF),):
            for k in range(0, 3):
                pass
            q = [(ring[0][0], ring[0][1], zz0), (ring[1][0], ring[1][1], zz0), (ring[1][0], ring[1][1], zz1), (ring[0][0], ring[0][1], zz1)]
            G.quad("Stucco", q, np.array([0.5, -0.8, 0]), BU.STUCCO, 0.35)
    G.quad("Stucco", [(ring[0][0], ring[0][1], BU.CANOPY[0]), (ring[1][0], ring[1][1], BU.CANOPY[0]), (ring[1][0], ring[1][1], BU.CANOPY[1]), (ring[0][0], ring[0][1], BU.CANOPY[1])], np.array([0.5, -0.8, 0]), BU.CANOPY_C, 0.3)


# --- The ground storey ---------------------------------------------------------------------------------
STEELF = (92, 96, 100)
BOLLARD = (26, 60, 150)


def poster(x0, x1, z0, z1, y, hue):
    G.quad("Enamel", [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], np.array([0, -1.0, 0]), hue, 0.6)
    G.quad("Enamel", [(x0 + 0.08, y - 0.01, z0 + 0.08), (x1 - 0.08, y - 0.01, z0 + 0.08), (x1 - 0.08, y - 0.01, z1 - 0.08), (x0 + 0.08, y - 0.01, z1 - 0.08)],
           np.array([0, -1.0, 0]), (jitter(hue, 0.25)), 0.5)


def storefront(x0, x1, y, zt, leaves, lit_door=True):
    """Glazed doors in a steel frame (a row of leaves), a transom over them."""
    zd = 2.15
    n = leaves
    lw = (x1 - x0) / n
    for i in range(n):
        a, b = x0 + i * lw, x0 + (i + 1) * lw
        r = room(lit_door)
        G.quad("Glass", [(a + 0.07, y, 0.30), (b - 0.07, y, 0.30), (b - 0.07, y, zd - 0.1), (a + 0.07, y, zd - 0.1)], np.array([0, -1.0, 0]), BU.GLASS, r)
        frame_box(a, a + 0.07, 0.0, zd, y - 0.05, y + 0.04, STEELF)
        frame_box(b - 0.07, b, 0.0, zd, y - 0.05, y + 0.04, STEELF)
        frame_box(a, b, 0.0, 0.30, y - 0.05, y + 0.04, STEELF)
        frame_box(a, b, zd - 0.1, zd, y - 0.05, y + 0.04, STEELF)
        if i % 2 == 0 and i + 1 < n or True:
            xh = a + 0.18 if i % 2 else b - 0.18
            tube("Bronze", [(xh, y - 0.09, 0.9), (xh, y - 0.09, 1.2)], 0.012, (190, 190, 186), 0.3, 4)
    # transom
    r = room(True)
    G.quad("Glass", [(x0 + 0.05, y, zd), (x1 - 0.05, y, zd), (x1 - 0.05, y, zt), (x0 + 0.05, y, zt)], np.array([0, -1.0, 0]), BU.GLASS, r)
    frame_box(x0, x1, zd - 0.02, zd + 0.1, y - 0.05, y + 0.04, STEELF)
    for k in range(1, n * 2):
        xx = x0 + (x1 - x0) * k / (n * 2)
        frame_box(xx - 0.025, xx + 0.025, zd, zt, y - 0.04, y + 0.03, STEELF)


def recess(x0, x1, depth, zt):
    """The sides, back wall's soffit of a recessed entry."""
    box("Stucco", (x0 - 0.02, 0.0, 0.0), (x0, depth, zt), BU.PANEL, 0.08, "X")
    box("Stucco", (x1, 0.0, 0.0), (x1 + 0.02, depth, zt), BU.PANEL, 0.08, "x")
    G.quad("Stucco", [(x0, 0, zt), (x1, 0, zt), (x1, depth, zt), (x0, depth, zt)], -Z, (220, 214, 200), 0.3)
    G.quad("Ground", [(x0, 0, 0.02), (x1, 0, 0.02), (x1, depth, 0.02), (x0, depth, 0.02)], Z, (160, 156, 150), 0.35)
    # the store behind the glass: a dark back wall and ceiling, so nothing shows through the gaps
    G.quad("Stucco", [(x0, depth + 0.12, 0.0), (x1, depth + 0.12, 0.0), (x1, depth + 0.12, zt), (x0, depth + 0.12, zt)], np.array([0, -1.0, 0]), (58, 56, 54), 0.05)


def ross_oval(xc, zc):
    n = 28
    rx, rz = 0.62, 0.34
    for (a, b, colour, kind, al) in ((1.0, 0.0, BU.ROSS_BLUE, "Enamel", 0.45),):
        pts = [(xc + rx * math.cos(2 * math.pi * k / n), -0.03, zc + rz * math.sin(2 * math.pi * k / n)) for k in range(n)]
        for k in range(n):
            G.tri(kind, [(xc, -0.03, zc), pts[k], pts[(k + 1) % n]], np.array([0, -1.0, 0]), colour, al)
    pts = [(xc + (rx - 0.07) * math.cos(2 * math.pi * k / n), -0.04, zc + (rz - 0.07) * math.sin(2 * math.pi * k / n)) for k in range(n)]
    for k in range(n):
        G.tri("Enamel", [(xc, -0.04, zc), pts[k], pts[(k + 1) % n]], np.array([0, -1.0, 0]), (236, 238, 242), 0.45)
    pts = [(xc + (rx - 0.12) * math.cos(2 * math.pi * k / n), -0.05, zc + (rz - 0.12) * math.sin(2 * math.pi * k / n)) for k in range(n)]
    for k in range(n):
        G.tri("Enamel", [(xc, -0.05, zc), pts[k], pts[(k + 1) % n]], np.array([0, -1.0, 0]), BU.ROSS_BLUE, 0.45)
    glyph_text("ROSS", xc - 0.38, xc + 0.38, zc - 0.11, zc + 0.11, -0.06, -0.075, "Enamel", (236, 238, 242), 0.45, slant=0.2, sw=0.3)


def glyph_text(text, x0, x1, z0, z1, yb, yf, kind, colour, alpha, slant=0.0, sw=0.27):
    """Letters as flat strokes standing from yb out to yf (yf < yb): over x0..x1, z0..z1, slanted."""
    glyphs, width = lay_out(text, sw, gap=0.2, wide=0.78)
    h = z1 - z0
    xs = (x1 - x0) / (width * h)
    s = h
    st = sw * s
    for gx, strokes in glyphs:
        for line, closed in strokes:
            pts2 = list(line) + ([line[0]] if closed else [])
            for (a, b) in zip(pts2[:-1], pts2[1:]):
                A = np.array([x0 + ((gx + a[0]) * s + a[1] * s * slant) * xs, z0 + a[1] * s])
                B = np.array([x0 + ((gx + b[0]) * s + b[1] * s * slant) * xs, z0 + b[1] * s])
                t = B - A
                L = np.linalg.norm(t)
                if L < 1e-6:
                    continue
                t /= L
                nrm = np.array([-t[1], t[0]])
                a2, b2 = A - t * st * 0.25, B + t * st * 0.25
                q = [a2 + nrm * st / 2, b2 + nrm * st / 2, b2 - nrm * st / 2, a2 - nrm * st / 2]
                ctr = sum(q) / 4
                G.quad(kind, [(p[0], yf, p[1]) for p in q], np.array([0, -1.0, 0]), colour, alpha)
                for i in range(4):
                    p, r = q[i], q[(i + 1) % 4]
                    G.quad(kind, [(p[0], yb, p[1]), (r[0], yb, r[1]), (r[0], yf, r[1]), (p[0], yf, p[1])],
                           np.array([(p[0] + r[0]) / 2 - ctr[0], 0, (p[1] + r[1]) / 2 - ctr[1]]), colour, alpha)


def ground_floor():
    g_top = BU.CANOPY[0]
    sd, dr, dp = BU.SIDE_DOOR, BU.DOORS, BU.DISPLAY
    holes = [(sd[0], sd[1], 0.0, g_top), (dr[0], dr[1], 0.0, g_top), (dp[0], dp[1], 0.0, g_top)]
    wall(FRONT, 0.0, BU.FRONT_W, 0.0, g_top, holes, "Stucco", BU.PANEL, 0.0)
    # the panels' joints
    for x in np.arange(0.9, BU.FRONT_W, 1.22):
        if any(h[0] - 0.05 < x < h[1] + 0.05 for h in holes):
            continue
        box("Stucco", (x - 0.012, -0.02, 0.0), (x + 0.012, 0.0, g_top), (98, 98, 104), 0.08, "yxX")
    box("Stucco", (0.0, -0.05, 0.0), (BU.FRONT_W, 0.0, 0.18), (92, 92, 98), 0.2, "yZ")    # a plinth
    # the side entry: recessed with posters on its piers and a door pair
    recess(sd[0], sd[1], 1.1, g_top)
    storefront(sd[0] + 0.5, sd[1] - 0.5, 1.1, g_top, 2, lit_door=False)
    poster(sd[0], sd[0] + 0.5, 0.5, 2.5, 0.02, (188, 96, 70))
    poster(sd[1] - 0.5, sd[1], 0.5, 2.5, 0.02, (60, 80, 150))
    # the main doors: two pairs round a white pier
    recess(dr[0], dr[1], 1.2, g_top)
    storefront(dr[0] + 0.1, 20.7, 1.2, g_top, 2)
    flat("Stucco", 20.7, 21.8, 1.2, 0.0, g_top, (232, 228, 216), 0.15)
    storefront(21.8, dr[1] - 0.1, 1.2, g_top, 2)
    box("Stucco", (20.7 - 0.02, 0.0, 0.0), (21.8 + 0.02, 1.2, g_top), (232, 228, 216), 0.12, "xX")
    # the display window with its posters
    recess(dp[0], dp[1], 0.7, g_top)
    G.quad("Glass", [(dp[0], 0.7, 0.5), (dp[1], 0.7, 0.5), (dp[1], 0.7, g_top - 0.1), (dp[0], 0.7, g_top - 0.1)], np.array([0, -1.0, 0]), BU.GLASS, room(True))
    box("Enamel", (dp[0], 0.0, 0.0), (dp[1], 0.7, 0.5), BU.ROSS_BLUE, 0.45, "yZ")
    for k, hue in enumerate(((196, 104, 76), (232, 220, 206), (60, 70, 120))):
        w = (dp[1] - dp[0] - 0.4) / 3
        poster(dp[0] + 0.2 + k * w + 0.05, dp[0] + 0.2 + (k + 1) * w - 0.05, 0.6, 2.6, 0.62, hue)
    for x in (dp[0], dp[1] - 0.06):
        frame_box(x, x + 0.06, 0.0, g_top, 0.0, 0.2, STEELF)
    for xo in BU.OVALS:
        ross_oval(xo, 1.55)
    # the canopy: a flat cream slab with a fascia, a drip lip and a few lamps under it
    cx0, cx1 = BU.CANOPY_X
    z0, z1 = BU.CANOPY
    box("Stucco", (cx0, -BU.CANOPY_OUT, z0), (cx1, 0.0, z1), BU.CANOPY_C, 0.30, "xXyYzZ")
    box("Stucco", (cx0 - 0.04, -BU.CANOPY_OUT - 0.06, z1 - 0.12), (cx1 + 0.04, -BU.CANOPY_OUT + 0.02, z1 + 0.10), BU.STUCCO_CAP, 0.4, "xXyYZ")
    for x in (3.0, 8.0, 13.0, 21.4, 29.0, 34.0, 39.0):
        box("Neon", (x - 0.4, -BU.CANOPY_OUT + 0.3, z0 - 0.04), (x + 0.4, -BU.CANOPY_OUT + 0.6, z0), (255, 240, 218), 0.5, "z")
    # the Ross sign: blue channel letters on the wall above the canopy
    # (blue enamel faces, so they read by day; an LED glow round their edges for the night)
    glyph_text("ROSS", BU.SIGN_X[0], BU.SIGN_X[1], BU.SIGN_Z[0], BU.SIGN_Z[1], 0.0, -0.20, "Enamel", (22, 66, 190), 0.45, slant=0.28, sw=0.30)
    glyph_text("ROSS", BU.SIGN_X[0], BU.SIGN_X[1], BU.SIGN_Z[0], BU.SIGN_Z[1], 0.0, -0.10, "Neon", (70, 120, 255), 0.5, slant=0.28, sw=0.40)
    # bollards
    for x in (18.2, 19.7, 21.7, 24.4, 31.7, 36.3):
        tube("Enamel", [(x, -0.9, 0.02), (x, -0.9, 0.95)], 0.07, BOLLARD, 0.5, 8)
        box("Enamel", (x - 0.075, -0.975, 0.92), (x + 0.075, -0.825, 0.99), BOLLARD, 0.5, "xXyYZ")


def furniture():
    """A double-globe black lamp post, a leafless street tree and planters in front."""
    def lamp(x, y):
        tube("Enamel", [(x, y, 0.0), (x, y, 0.35)], 0.17, (22, 22, 24), 0.4, 8)
        tube("Enamel", [(x, y, 0.35), (x, y, 3.2)], 0.075, (22, 22, 24), 0.4, 8)
        tube("Enamel", [(x - 0.55, y, 3.35), (x - 0.25, y, 3.2), (x, y, 3.2), (x + 0.25, y, 3.2), (x + 0.55, y, 3.35)], 0.03, (22, 22, 24), 0.4, 6)
        for sx in (-0.55, 0.55):
            tube("Enamel", [(x + sx, y, 3.35), (x + sx, y, 3.62)], 0.15, (222, 224, 218), 0.3, 10)
            tube("Neon", [(x + sx, y, 3.38), (x + sx, y, 3.60)], 0.11, (255, 226, 170), 0.5, 8)
    lamp(19.4, -3.0)
    lamp(40.0, -3.0)
    lamp(-4.0, -3.0)
    tree(24.9, -6.7)


def tree(x, y):
    """The street tree in front of the doors: bare-looking, rust-brown leaves."""
    r = random.Random(7)
    tube("Enamel", [(x, y, 0.0), (x + 0.05, y, 1.3), (x, y + 0.04, 2.6)], 0.08, (70, 54, 44), 0.7, 7)
    for k in range(7):
        a = 2 * math.pi * k / 7 + r.uniform(-0.3, 0.3)
        tip = np.array([x + math.cos(a) * r.uniform(0.9, 1.7), y + math.sin(a) * r.uniform(0.9, 1.7), r.uniform(4.0, 5.6)])
        mid = np.array([x + math.cos(a) * 0.5, y + math.sin(a) * 0.5, 3.3])
        tube("Enamel", [(x, y + 0.04, 2.5), tuple(mid), tuple(tip)], 0.045, (70, 54, 44), 0.7, 5)
        for _ in range(95):
            c = tip + np.array([r.uniform(-0.75, 0.75), r.uniform(-0.75, 0.75), r.uniform(-0.8, 0.5)]) * (0.6 + 0.5 * r.random())
            u = np.array([r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(-0.5, 0.5)])
            u /= np.linalg.norm(u)
            v = np.cross(u, [r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(-1, 1)])
            v /= np.linalg.norm(v)
            n = np.cross(u, v)
            q = [c - u * 0.085, c + v * 0.05, c + u * 0.085, c - v * 0.05]
            col = jitter((150, 82, 44), 0.25)
            G.quad("Leaf", q, n, col, 0.5)
            G.quad("Leaf", q, -n, col, 0.5)


def street_ground():
    G.quad("Ground", [(-34.0, -11.5, 0.01), (BU.W + 5.0, -11.5, 0.01), (BU.W + 5.0, 0.0, 0.01), (-34.0, 0.0, 0.01)], Z, (172, 168, 160), 0.45)


# --- The sides, the back, the wing, the roof -------------------------------------------------------------
def side_bands(plane, u0, u1, z_top, spans, name_x=True, y_face=None, axis="y"):
    """A wall of concrete with ribbon bands of glass block at each row (spans: (a, b) in u)."""
    holes = []
    for rc in BU.ROWS:
        if rc + BU.BAND_H / 2 + 0.4 > z_top:
            continue
        for (a, b) in spans:
            holes.append((a, b, rc - BU.BAND_H / 2, rc + BU.BAND_H / 2))
    wall(plane, u0, u1, 0.0, z_top, holes, "Stucco", BU.STUCCO, 0.0)
    return holes


def side_walls():
    D = BU.D
    # east wall (x = 0), seen from the alley: bands
    east = Plane(lambda u, v: (0.0, u, v), (-1, 0, 0), seed=31.0)
    spans = [(5.0, 11.0), (14.0, 22.0), (25.0, 32.0)]
    hs = side_bands(east, 0.0, D, BU.ROOF_L, spans)
    for h in hs:
        a, b, z0, z1 = h
        box("Stucco", (-0.05, a, z0 - 0.1), (0.0, b, z0), BU.STUCCO_CAP, 0.3, "xXyYZ")
        blocks(a, b, z0, z1, BU.REVEAL - 0.04, BU.BLOCK_C, want=(-1, 0, 0), axis="y")
        reveal(east, h, BU.REVEAL, "Stucco", (200, 196, 186))
    # west wall on Miami Avenue's side (x = W): from the splay to the wing's end
    west = Plane(lambda u, v: (BU.W, u, v), (1, 0, 0), seed=57.0)
    spans = [(6.0, 12.0), (15.0, 23.0), (26.0, 34.0)]
    hs = side_bands(west, BU.SPLAY, D, BU.ROOF, spans)
    for h in hs:
        a, b, z0, z1 = h
        blocks(a, b, z0, z1, BU.W - BU.REVEAL + 0.04, BU.BLOCK_C, want=(1, 0, 0), axis="y")
        reveal(west, h, BU.REVEAL, "Stucco", (200, 196, 186))
    wing_w = Plane(lambda u, v: (BU.W, u, v), (1, 0, 0), seed=83.0)
    wall(wing_w, D, BU.WING[1], 0.0, BU.WING_H, [], "Stucco", BU.STUCCO, 0.0)
    # the back of the tall block above the wing, and the plain parts of the wing
    back = Plane(lambda u, v: (BU.W - u, D, v), (0, 1, 0), seed=17.0)
    wall(back, 0.0, BU.W, BU.WING_H, BU.ROOF, [], "Stucco", BU.STUCCO, 0.0)
    wing_n = Plane(lambda u, v: (BU.WING[0] + u, D, v), (0, -1, 0), seed=5.0)
    wall(wing_n, 0.0, -BU.WING[0], 0.0, BU.WING_H, [], "Stucco", BU.STUCCO, 0.0)
    south = Plane(lambda u, v: (BU.W - u, BU.WING[1], v), (0, 1, 0), seed=41.0)
    wall(south, 0.0, BU.W - BU.WING[0], 0.0, BU.WING_H, [], "Stucco", BU.STUCCO, 0.0)
    eastw = Plane(lambda u, v: (BU.WING[0], BU.WING[1] - u, v), (-1, 0, 0), seed=9.0)
    wall(eastw, 0.0, BU.WING[1] - D, 0.0, BU.WING_H, [], "Stucco", BU.STUCCO, 0.0)
    # roofs
    zr = BU.ROOF - 0.7
    G.quad("Stucco", [(0, 0.42, zr), (BU.FRONT_W, 0.42, zr), (BU.FRONT_W, D, zr), (0, D, zr)], Z, BU.ROOF_C, 0.5)
    G.quad("Stucco", [(BU.FRONT_W, 0.42, zr), (BU.W, BU.SPLAY, zr), (BU.W, D, zr), (BU.FRONT_W, D, zr)], Z, BU.ROOF_C, 0.5)
    G.quad("Stucco", [(BU.FRONT_W, 0.0, BU.ROOF + 0.12), (BU.W, BU.SPLAY, BU.ROOF + 0.12), (BU.W, BU.SPLAY + 0.4, BU.ROOF + 0.12), (BU.FRONT_W, 0.4, BU.ROOF + 0.12)], Z, BU.STUCCO_CAP, 0.3)
    G.quad("Stucco", [(BU.WING[0], D, BU.WING_H), (BU.W, D, BU.WING_H), (BU.W, BU.WING[1], BU.WING_H), (BU.WING[0], BU.WING[1], BU.WING_H)], Z, BU.ROOF_C, 0.5)
    box("Stucco", (-0.08, 0.42, zr), (0.0, D, BU.ROOF_L), BU.STUCCO, 0.3, "xXZ")
    box("Stucco", (BU.W, BU.SPLAY, zr), (BU.W + 0.08, D, BU.ROOF), BU.STUCCO, 0.3, "xXZ")
    box("Stucco", (-0.08, D - 0.3, zr), (BU.W + 0.08, D, BU.ROOF), BU.STUCCO, 0.3, "xXyYZ")
    # parapet round the wing
    for (lo, hi) in (((BU.WING[0] - 0.1, BU.WING[1] - 0.3, BU.WING_H), (BU.W + 0.1, BU.WING[1], BU.WING_H + 0.7)),
                     ((BU.WING[0] - 0.1, D, BU.WING_H), (BU.WING[0] + 0.3, BU.WING[1], BU.WING_H + 0.7)),
                     ((BU.W - 0.3, D, BU.WING_H), (BU.W + 0.1, BU.WING[1], BU.WING_H + 0.7)),
                     ((BU.WING[0] - 0.1, D, BU.WING_H), (0.0, D + 0.3, BU.WING_H + 0.7))):
        box("Stucco", lo, hi, BU.STUCCO_CAP, 0.3, "xXyYZ")
    # on the roof: the patina-green penthouse at the west end of the tall front, the stair bulkhead, plant
    box("Stucco", (3.0, 3.0, zr), (9.5, 9.0, BU.ROOF_L + 1.2), (206, 202, 190), 0.4, "xXyYZ")
    box("Stucco", (2.8, 2.8, BU.ROOF_L + 1.2), (9.7, 9.2, BU.ROOF_L + 1.4), BU.PATINA, 0.4, "xXyYZ")
    box("Stucco", (12.0, 10.0, zr), (19.5, 17.0, BU.ROOF_L + 2.6), (210, 206, 194), 0.4, "xXyYZ")
    box("Enamel", (26.0, 12.0, zr), (30.0, 15.0, zr + 1.8), (150, 154, 156), 0.6, "xXyYZ")
    box("Enamel", (32.0, 20.0, zr), (35.0, 22.5, zr + 1.4), (150, 154, 156), 0.6, "xXyYZ")
    box("Enamel", (20.0, 26.0, zr), (23.0, 29.0, zr + 1.2), (150, 154, 156), 0.6, "xXyYZ")
    tube("Enamel", [(30.0, 24.0, zr), (30.0, 24.0, zr + 7.0)], 0.04, (110, 110, 112), 0.4, 4)


def model():
    front()
    ground_floor()
    furniture()
    side_walls()
    street_ground()
    print("TRIANGLES", G.tris(), {k: len(v[0]) // 3 for k, v in G.d.items()})


def export(data):
    os.makedirs(os.path.join(HERE, "models"), exist_ok=True)
    np.savez_compressed(OL.GEOMETRY, **{kind + s: v.astype(np.float32)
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


def preview_material(kind, night):
    g = Nodes(kind)
    b = g.bsdf
    col = g.new("ShaderNodeAttribute", attribute_name="col")
    colour, alpha = col.outputs["Color"], col.outputs["Alpha"]
    b.inputs["Roughness"].default_value = 0.6
    base = colour
    if kind == "Brick":
        uv = g.new("ShaderNodeUVMap")
        uv.uv_map = "uv"
        mapping = g.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = (1 / 1.26, -1 / 1.242, 1)
        g.link(uv.outputs[0], mapping.inputs["Vector"])
        tex = g.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(os.path.join(TEXTURES, "T_Brick_C.png"))
        tex.image.alpha_mode = "CHANNEL_PACKED"
        tex.interpolation = "Linear"
        g.link(mapping.outputs[0], tex.inputs["Vector"])
        mul = g.new("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        mul.inputs[0].default_value = 1.0
        g.link(tex.outputs["Color"], mul.inputs[6])
        g.link(colour, mul.inputs[7])
        base = mul.outputs[2]
        b.inputs["Roughness"].default_value = 0.85
        # the game's normal map is not carried: a little bump from the same image
        bump = g.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.5
        bump.inputs["Distance"].default_value = 0.01
        g.link(tex.outputs["Color"], bump.inputs["Height"])
        g.link(bump.outputs[0], b.inputs["Normal"])
    elif kind in ("Stucco", "Stone", "Ground"):
        noise = g.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 11.0
        noise.inputs["Detail"].default_value = 6.0
        mixn = g.new("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        mixn.inputs[0].default_value = 0.30
        g.link(colour, mixn.inputs[6])
        g.link(noise.outputs["Color"], mixn.inputs[7])
        base = mixn.outputs[2]
        b.inputs["Roughness"].default_value = 0.85
        # grime: darken by the stain in alpha
        dirt = g.new("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        g.link(g.math("MULTIPLY", alpha, 0.95), dirt.inputs[0])
        g.link(base, dirt.inputs[6])
        dirt.inputs[7].default_value = (0.45, 0.40, 0.34, 1)
        base = dirt.outputs[2]
    elif kind in ("Glass", "Curtain"):
        b.inputs["Roughness"].default_value = 0.04
        b.inputs["Specular IOR Level"].default_value = 0.6
        dark = g.new("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        dark.inputs[0].default_value = 1.0
        g.link(colour, dark.inputs[6])
        dark.inputs[7].default_value = (0.5, 0.55, 0.62, 1)
        base = dark.outputs[2]
        if night:
            frac = g.math("FRACT", g.math("MULTIPLY_ADD", alpha, 7.31, 0.17))
            on = g.math("GREATER_THAN", frac, 0.45)
            warm = g.new("ShaderNodeRGB")
            warm.outputs[0].default_value = (1.0, 0.66, 0.34, 1)
            g.link(warm.outputs[0], b.inputs["Emission Color"])
            g.link(g.math("MULTIPLY", on, 2.0), b.inputs["Emission Strength"])
    elif kind == "Neon":
        em = g.new("ShaderNodeMix", data_type="RGBA", blend_type="MIX")
        g.link(colour, b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = (16.0 if night else 0.35)
        b.inputs["Roughness"].default_value = 0.4
    elif kind in ("Block", "BlockDim", "Casement"):
        b.inputs["Roughness"].default_value = 0.22
        b.inputs["Specular IOR Level"].default_value = 0.5
        dark = g.new("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        dark.inputs[0].default_value = 1.0
        g.link(colour, dark.inputs[6])
        dark.inputs[7].default_value = ((0.30, 0.31, 0.31, 1) if kind != "Casement" else (0.30, 0.32, 0.31, 1))
        base = dark.outputs[2]
        if night:
            key = g.math("MULTIPLY", g.math("POWER", g.math("FRACT", g.math("MULTIPLY", alpha, 7.7)), 4.0), 0.9) if kind != "Casement" else g.math("GREATER_THAN", g.math("FRACT", g.math("MULTIPLY_ADD", alpha, 7.31, 0.17)), 0.45)
            warm = g.new("ShaderNodeRGB")
            warm.outputs[0].default_value = (1.0, 0.64, 0.32, 1)
            g.link(warm.outputs[0], b.inputs["Emission Color"])
            g.link(g.math("MULTIPLY", key, 1.3), b.inputs["Emission Strength"])
    elif kind == "Enamel":
        b.inputs["Roughness"].default_value = 0.45
    elif kind == "Bronze":
        b.inputs["Metallic"].default_value = 0.4
        b.inputs["Roughness"].default_value = 0.4
    elif kind == "Tile":
        b.inputs["Roughness"].default_value = 0.25
    g.link(base, b.inputs["Base Color"])
    return g.m


def picture_scene(data, night):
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
        me.materials.append(preview_material(kind, night))
        o = bpy.data.objects.new(kind, me)
        scene.collection.objects.link(o)
    # the street (Flagler's dark brick pavers) and a dark ground; the lot's far side, the neighbours' fronts
    def slab(name, x0, y0, x1, y1, z, c):
        me = bpy.data.meshes.new(name)
        me.from_pydata([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [], [(0, 1, 2, 3)])
        o = bpy.data.objects.new(name, me)
        scene.collection.objects.link(o)
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*c, 1)
        m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
        me.materials.append(m)
    slab("ground", -400, -400, 400, 400, -0.03, (0.10, 0.10, 0.10))
    slab("street", -400, -23, 400, -11.4, -0.01, (0.07, 0.07, 0.07))
    slab("walk", -400, -11.4, 400, 0.0, 0.0, (0.30, 0.29, 0.28))
    # neighbours: plain boxes either side (about 22 m), so the sun and sky meet something
    for (x0, x1, h, c) in ((-90.0, -31.4, 19.0, (0.20, 0.17, 0.14)), (W + 22.0, W + 60.0, 13.0, (0.34, 0.31, 0.27))):
        me = bpy.data.meshes.new("nb")
        v = [(x0, 0.0, 0), (x1, 0.0, 0), (x1, 17.0, 0), (x0, 17.0, 0), (x0, 0.0, h), (x1, 0.0, h), (x1, 17.0, h), (x0, 17.0, h)]
        f = [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        me.from_pydata(v, [], f)
        o = bpy.data.objects.new("nb", me)
        scene.collection.objects.link(o)
        m = bpy.data.materials.new("nb")
        m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*c, 1)
        m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
        me.materials.append(m)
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
        sky.sun_elevation = math.radians(62)
        sky.sun_rotation = math.radians(250)
        sky.sun_disc = False
        nt.links.new(sky.outputs[0], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 0.65
        d = bpy.data.lights.new("sun", "SUN")
        d.energy, d.color, d.angle = 3.0, (1.0, 0.93, 0.82), math.radians(0.53)
        o = bpy.data.objects.new("sun", d)
        scene.collection.objects.link(o)
        # the sun high in the south, behind the building (the front looks north, so it is in shade as in the photographs);
        # frame: +y is south, +x is west, so north-west is (+x, -y)
        o.rotation_euler = Vector((-0.25, -0.60, -0.75)).to_track_quat("-Z", "Y").to_euler()
    else:
        bg.inputs["Color"].default_value = (0.010, 0.014, 0.040, 1)
        bg.inputs["Strength"].default_value = 1.0
        for L in OL.lights():
            colour = L["colour"]
            if L["kind"] == "rect":
                d = bpy.data.lights.new("a", "AREA")
                d.shape = "RECTANGLE"
                d.size, d.size_y = L["width"], L["height"]
                d.energy, d.color = L["lumens"] * 0.22, lin(colour)
                o = bpy.data.objects.new("a", d)
                scene.collection.objects.link(o)
                o.location = L["at"]
                o.rotation_euler = Vector(L["aim"]).to_track_quat("-Z", "Y").to_euler()
            else:
                d = bpy.data.lights.new("p", "POINT")
                d.energy, d.color = L["lumens"] * 0.12, lin(colour)
                d.shadow_soft_size = 0.2
                o = bpy.data.objects.new("p", d)
                scene.collection.objects.link(o)
                o.location = L["at"]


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


def street_view(pitch, fov, size=(1456, 827), heading_off=0.0):
    """The Street View camera (burdines.py's panorama: 23.49 m along, 11.19 m out, 2.5 m up), looking
    south and 9 degrees toward the east end (-x), tilted `pitch` degrees up."""
    eye = Vector((23.49, -11.19, 2.5))
    yaw = math.radians(-9.0 + heading_off)
    p = math.radians(pitch - 5.0)
    look = Vector((math.sin(yaw) * math.cos(p), math.cos(yaw) * math.cos(p), math.sin(p)))
    return tuple(eye), tuple(eye + look * 10.0), fov, size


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
    scene.view_settings.exposure = (-1.0 if "night" not in name else -0.2)
    scene.render.filepath = os.path.join(SHOTS, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", scene.render.filepath)


VIEWS = {
    "day": ((MID, -68.0, 14.5), (MID, 0.0, 14.0), 34, (1500, 1000)),
    "street": ((-26.0, -24.0, 1.8), (MID - 2, 0.0, 14.0), 62, (1500, 1000)),
    "close": ((MID + 4, -12.0, 1.8), (MID - 6, 0.0, 3.6), 62, (1500, 1000)),
    "doors": ((24.0, -7.0, 1.7), (21.0, 0.0, 2.2), 55, (1500, 1000)),
    "west": ((60.0, -20.0, 1.8), (30.0, 0.0, 12.0), 62, (1500, 1000)),
    "match": street_view(35, 90),
    "match100": street_view(5, 90),
    "matchup": street_view(55, 45),
    "aerial": ((MID - 50.0, -80.0, 60.0), (MID, 8.0, 12.0), 36, (1500, 1000)),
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
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SHOTS, "burdines.blend"))


main()
