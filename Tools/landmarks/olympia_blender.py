"""Models the Olympia Theater and Office Building (olympia.py has its dimensions and
sources) in Blender and writes what the game takes: triangles by landmark material
with their colours.

  blender -b --factory-startup -P Tools/landmarks/olympia_blender.py [-- --render day night street match ...]

Writes models/olympia_geo.npz and, with --render, pictures of exactly that data to
Saved/Landmarks/olympia/ (and olympia.blend there, to look round it).

The frame is olympia.py's: x along the front from its east corner (to the right as
one faces it from Flagler Street), y into the lot, z up. The brick front is built as
a grid of cells round its windows (no ear clipping, so no slivers).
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
import olympia as OL  # noqa: E402
from kit import lin  # noqa: E402
from letters import lay_out  # noqa: E402

PROJECT = os.path.dirname(os.path.dirname(HERE))
SHOTS = os.path.join(PROJECT, "Saved", "Landmarks", "olympia")
TEXTURES = os.path.join(PROJECT, "Tools", "textures", "ground")

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
RNG = random.Random(1926)
W, MID = OL.W, OL.MID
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

    def quad(self, kind, pts, want, colour, alpha=0.1, shade=1.0, vscale=1.0, uvs=None):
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
                e[2].append(rgb + [alpha])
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
D_ = OL.D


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


CREAM, CREAMD = OL.CREAM, OL.CREAM_DARK


def window(xc, zc, w, h, lit_room, row):
    """A double-hung sash window in the front (1 over 1), with sill and lintel."""
    x0, x1, z0, z1 = xc - w / 2, xc + w / 2, zc - h / 2, zc + h / 2
    d = OL.REVEAL
    # glass, a little behind the sash
    r = room(lit_room)
    G.quad("Glass", [(x0, d, z0), (x1, d, z0), (x1, d, z1), (x0, d, z1)], np.array([0, -1.0, 0]), OL.GLASS, r)
    fw = 0.065
    sash = OL.SASH
    yb, yf = d - 0.09, d - 0.01
    # outer frame
    box("Enamel", (x0, yb, z0), (x0 + fw, yf, z1), sash, 0.55, "xXyz")
    box("Enamel", (x1 - fw, yb, z0), (x1, yf, z1), sash, 0.55, "xXyz")
    box("Enamel", (x0, yb, z1 - fw), (x1, yf, z1), sash, 0.55, "yzZ")
    box("Enamel", (x0, yb, z0), (x1, yf, z0 + fw * 1.4), sash, 0.55, "yzZ")
    # meeting rail and the lower sash's top rail
    zm = z0 + h * 0.5
    box("Enamel", (x0, yb - 0.02, zm - 0.03), (x1, yf + 0.02, zm + 0.05), sash, 0.55, "yzZ")
    # sill and lintel in cream terra-cotta
    box("Stucco", (x0 - 0.06, -0.09, z0 - 0.13), (x1 + 0.06, d, z0), CREAM, stain(zc, 0.12), "yzZxX")


def crown_window(xc, zc, w, h, lit_room):
    x0, x1, z0, z1 = xc - w / 2, xc + w / 2, zc - h / 2, zc + h / 2
    d = OL.REVEAL * 0.8
    r = room(lit_room)
    G.quad("Glass", [(x0, d, z0), (x1, d, z0), (x1, d, z1), (x0, d, z1)], np.array([0, -1.0, 0]), OL.GLASS, r)
    fw = 0.055
    sash = OL.SASH
    yb, yf = d - 0.08, d - 0.01
    box("Enamel", (x0, yb, z0), (x0 + fw, yf, z1), sash, 0.55, "xXyz")
    box("Enamel", (x1 - fw, yb, z0), (x1, yf, z1), sash, 0.55, "xXyz")
    box("Enamel", (x0, yb, z1 - fw), (x1, yf, z1), sash, 0.55, "yzZ")
    box("Enamel", (x0, yb, z0), (x1, yf, z0 + fw), sash, 0.55, "yzZ")
    box("Enamel", (x0, yb, (z0 + z1) / 2 - 0.025), (x1, yf, (z0 + z1) / 2 + 0.025), sash, 0.55, "yzZ")
    # the cream surround, sill, and the cartouche tablet above
    sm = 0.14
    box("Stucco", (x0 - sm, -0.08, z0 - 0.14), (x1 + sm, d, z0), CREAM, stain(zc), "yzZ")
    box("Stucco", (x0 - sm, -0.08, z0), (x0, d, z1), CREAM, stain(zc), "yxXz")
    box("Stucco", (x1, -0.08, z0), (x1 + sm, d, z1), CREAM, stain(zc), "yxXz")
    box("Stucco", (x0 - sm, -0.08, z1), (x1 + sm, d, z1 + 0.16), CREAM, stain(zc), "yzZxX")
    # tablet with a shield
    box("Stucco", (xc - 0.55, -0.10, z1 + 0.34), (xc + 0.55, 0.0, z1 + 1.00), CREAM, stain(zc), "yzZxX")
    box("Stucco", (xc - 0.32, -0.15, z1 + 0.44), (xc + 0.32, -0.10, z1 + 0.90), CREAMD, stain(zc, 0.2), "yzZxX")
    tablet_x = (xc - 0.55, xc + 0.55)
    return tablet_x


# --- The front -----------------------------------------------------------------------------------
def ground_openings():
    """(x0, x1, kind) of the arcade's openings, from the Street View shots."""
    return [(0.6, 3.3, "store"), (3.7, 6.3, "store"), (6.7, 9.5, "store"),
            (9.8, 17.2, "lobby"), (19.1, 22.4, "shutter"), (23.0, 27.2, "grille"), (27.4, 28.6, "door")]


OPEN_Z = (0.15, 4.1)


def front():
    holes = []
    for x0, x1, kind in ground_openings():
        holes.append((x0, x1, OPEN_Z[0], OPEN_Z[1]))
    for k, zc in enumerate(OL.row_z()):
        for off in OL.COLUMNS:
            holes.append((MID + off - OL.WIN_W / 2, MID + off + OL.WIN_W / 2, zc - OL.WIN_H / 2, zc + OL.WIN_H / 2))
    for off in OL.COLUMNS:
        holes.append((MID + off - OL.CROWN_W / 2, MID + off + OL.CROWN_W / 2,
                      OL.CROWN_ROW - OL.CROWN_H / 2, OL.CROWN_ROW + OL.CROWN_H / 2))
    wall(FRONT, 0.0, W, 0.0, OL.FRIEZE[1], holes, "Brick", (255, 255, 255), 0.05)
    # reveals
    for h in holes:
        if h[2] < OPEN_Z[1] - 0.01:
            continue
        crown = h[2] > 30
        reveal(FRONT, h, OL.REVEAL * (0.8 if crown else 1.0), "Brick", (214, 214, 214))
    # windows
    tablets = []
    for k, zc in enumerate(OL.row_z()):
        for off in OL.COLUMNS:
            window(MID + off, zc, OL.WIN_W, OL.WIN_H, RNG.random() < 0.22, k)
    for off in OL.COLUMNS:
        tablets.append(crown_window(MID + off, OL.CROWN_ROW, OL.CROWN_W, OL.CROWN_H, RNG.random() < 0.15))
    # the belts across the whole front
    for (z0, z1), proj in ((OL.BELT, 0.2), (OL.BELT2, 0.28)):
        box("Stucco", (-0.06, -proj, z0), (W + 0.06, 0.0, z1), CREAM, stain(z0, 0.1), "yzZxX")
        box("Stucco", (-0.06, -proj * 0.5, z0 - 0.18), (W + 0.06, 0.0, z0), CREAMD, stain(z0, 0.2), "yzxX")
    # the ground storey's lintel course and base
    box("Stucco", (-0.06, -0.14, 5.45), (W + 0.06, 0.0, OL.GROUND), CREAM, stain(5.5, 0.12), "yzZxX")
    box("Stucco", (-0.06, -0.10, 0.0), (W + 0.06, 0.0, 0.55), CREAMD, 0.5, "yZxX")
    # frieze under the cornice: a cream band with panels
    zf0, zf1 = OL.FRIEZE
    box("Stucco", (-0.06, -0.08, zf0), (W + 0.06, 0.0, zf1), CREAM, stain(zf0), "yxX")
    for k in range(int(W / 1.5)):
        xc = 0.75 + k * 1.5 + (W - int(W / 1.5) * 1.5) / 2
        box("Stucco", (xc - 0.48, -0.13, zf0 + 0.2), (xc + 0.48, -0.08, zf1 - 0.2), CREAMD, stain(zf0, 0.2), "yzZxX")
    # pilaster strips between groups, a touch of relief up the front (brick quoin strips)
    for xs in (0.0, W - 0.9):
        box("Brick", (xs, -0.07, OL.GROUND), (xs + 0.9, 0.0, OL.CORNICE[0] - 1.1), (240, 236, 230), 0.1, "yxXZ")
    # the cornice
    zc0, zc1 = OL.CORNICE
    steps = [(zc0, zc0 + 0.35, 0.30), (zc0 + 0.35, zc0 + 0.80, 0.52), (zc0 + 0.80, zc0 + 1.15, 0.55),
             (zc0 + 1.15, zc1, OL.CORNICE_OUT)]
    for (a, b, o) in steps:
        box("Stucco", (-o, -o, a), (W + o, D_ + o, b), CREAM, stain(a, 0.1), "xXyYzZ" if b == zc1 else "xXyYz")
    # dentils
    for k in range(int((W + 1.0) / 0.34)):
        x = -0.5 + k * 0.34
        box("Stucco", (x, -0.46, zc0 + 0.40), (x + 0.17, -0.30, zc0 + 0.78), CREAMD, stain(zc0, 0.2), "yzZxX")
    # parapet over the cornice, the pediment in the middle
    box("Brick", (-0.1, -0.1, zc1), (W + 0.1, 0.45, OL.PARAPET_TOP), (240, 236, 230), 0.1, "xXyYZ")
    box("Stucco", (-0.16, -0.16, OL.PARAPET_TOP), (W + 0.16, 0.55, OL.PARAPET_TOP + 0.12), CREAM, stain(40), "xXyYZ")
    pts = []
    hw = 3.5
    for i in range(0, 25):
        t = i / 24
        x = MID - hw + 2 * hw * t
        s = abs(2 * t - 1)
        z = OL.PEDIMENT_TOP - (OL.PEDIMENT_TOP - zc1 - 0.65) * (s ** 2.2) * 0.95
        pts.append((x, z))
    ring = [(MID - hw, zc1)] + pts + [(MID + hw, zc1)]
    prism_y("Stucco", ring, -0.22, 0.42, CREAM, stain(41), 1.0)
    prism_y("Stucco", [(MID - 1.9, zc1 + 0.5), (MID + 1.9, zc1 + 0.5), (MID + 1.9, OL.PEDIMENT_TOP - 0.75),
                       (MID, OL.PEDIMENT_TOP - 0.2), (MID - 1.9, OL.PEDIMENT_TOP - 0.75)], -0.30, -0.22, CREAMD, stain(41, 0.2))
    # a shield on the pediment
    box("Stucco", (MID - 0.45, -0.34, zc1 + 0.75), (MID + 0.45, -0.30, zc1 + 1.35), CREAM, stain(41, 0.1), "yzZxX")
    return tablets


# --- The ground storey ------------------------------------------------------------------------------
BRONZE = (74, 66, 58)
SHUTTER = (100, 60, 44)
STEEL = (150, 150, 148)


def ground_floor():
    for x0, x1, kind in ground_openings():
        z0, z1 = OPEN_Z
        reveal(FRONT, (x0, x1, z0, z1), 0.5 if kind != "lobby" else 2.2, "Brick", (200, 200, 200))
        if kind == "store":
            d = 0.55
            # a shop window in a bronze frame, a bulkhead under it, a transom over
            r = room(False)                   # closed shops: dark behind the glass
            G.quad("Glass", [(x0, d, 0.9), (x1, d, 0.9), (x1, d, 3.3), (x0, d, 3.3)], np.array([0, -1.0, 0]), OL.GLASS, r)
            box("Stone", (x0, d - 0.05, z0), (x1, d, 0.9), (170, 164, 150), 0.35, "yZ")
            box("Bronze", (x0, d - 0.1, 3.3), (x1, d, 3.5), BRONZE, 0.3, "yzZ")
            n = max(2, round((x1 - x0) / 1.3))
            for k in range(n + 1):
                x = x0 + (x1 - x0) * k / n
                box("Bronze", (x - 0.04, d - 0.1, 0.9), (x + 0.04, d, 3.5), BRONZE, 0.3, "yxX")
            # the roll-down grille behind the glass's upper part
            G.quad("Enamel", [(x0, d + 0.05, 0.9), (x1, d + 0.05, 0.9), (x1, d + 0.05, 3.5), (x0, d + 0.05, 3.5)],
                   np.array([0, -1.0, 0]), (60, 62, 62), 0.7)
            G.quad("Enamel", [(x0, d + 0.1, 3.5), (x1, d + 0.1, 3.5), (x1, d + 0.1, z1), (x0, d + 0.1, z1)],
                   np.array([0, -1.0, 0]), (50, 46, 42), 0.8)
        elif kind == "lobby":
            d = 2.2
            n = 6
            for k in range(n):
                xa = x0 + (x1 - x0) * k / n
                xb = x0 + (x1 - x0) * (k + 1) / n
                r = room(False)
                G.quad("Glass", [(xa + 0.05, d, 0.2), (xb - 0.05, d, 0.2), (xb - 0.05, d, 3.5), (xa + 0.05, d, 3.5)],
                       np.array([0, -1.0, 0]), (28, 30, 34), r)
            for k in range(n + 1):
                x = x0 + (x1 - x0) * k / n
                box("Bronze", (x - 0.06, d - 0.12, 0.15), (x + 0.06, d, 3.6), BRONZE, 0.3, "yxX")
            box("Bronze", (x0, d - 0.12, 3.5), (x1, d, 3.65), BRONZE, 0.3, "yzZ")
            box("Bronze", (x0, d - 0.12, 0.15), (x1, d, 0.45), BRONZE, 0.3, "yZ")
            # the lobby ceiling and floor
            G.quad("Stucco", [(x0, 0, z1), (x1, 0, z1), (x1, d, z1), (x0, d, z1)], -Z, (86, 70, 54), 0.5)
            G.quad("Stone", [(x0, 0, 0.05), (x1, 0, 0.05), (x1, d, 0.05), (x0, d, 0.05)], Z, (150, 140, 124), 0.3)
        elif kind == "shutter":
            d = 0.4
            h = z1 - z0
            n = int(h / 0.16)
            for k in range(n):
                za = z0 + h * k / n
                zb = z0 + h * (k + 1) / n
                box("Enamel", (x0, d - 0.03, za), (x1, d, zb - 0.012), jitter(SHUTTER, 0.04), 0.7, "y")
            box("Enamel", (x0, d - 0.12, z1 - 0.18), (x1, d, z1), (84, 52, 40), 0.7, "yZ")
        elif kind == "grille":
            d = 0.4
            G.quad("Glass", [(x0, d + 0.1, 0.2), (x1, d + 0.1, 0.2), (x1, d + 0.1, 3.9), (x0, d + 0.1, 3.9)],
                   np.array([0, -1.0, 0]), (26, 28, 30), room(False))
            n = int((x1 - x0) / 0.12)
            for k in range(n + 1):
                x = x0 + (x1 - x0) * k / n
                box("Enamel", (x - 0.01, d - 0.03, z0), (x + 0.01, d, z1), STEEL, 0.5, "yxX")
            for zz in np.arange(z0 + 0.1, z1, 0.14):
                box("Enamel", (x0, d - 0.03, zz), (x1, d, zz + 0.012), STEEL, 0.5, "y")
            box("Enamel", (x0, d - 0.12, z1 - 0.2), (x1, d, z1), (96, 96, 94), 0.5, "yZ")
        else:   # door
            d = 0.5
            G.quad("Glass", [(x0, d, 0.2), (x1, d, 0.2), (x1, d, 3.9), (x0, d, 3.9)], np.array([0, -1.0, 0]), (14, 16, 14), room(False))
            box("Bronze", (x0 + 0.1, d - 0.1, 0.2), (x0 + 0.2, d, 3.9), BRONZE, 0.3, "yxX")
    # the piers between the openings: a cream base, brick above (already in the wall)
    # the poster case in the pier east of the shutter (an arched niche, the festival poster)
    px0, px1 = 17.5, 18.9
    box("Stone", (px0 - 0.1, -0.12, 0.55), (px1 + 0.1, 0.0, 0.9), (190, 182, 166), 0.3, "yzZxX")
    box("Enamel", (px0, -0.08, 0.9), (px1, 0.0, 3.0), (30, 42, 38), 0.4, "yxXzZ")
    box("Enamel", (px0 + 0.08, -0.09, 1.0), (px1 - 0.08, -0.085, 2.9), (150, 104, 76), 0.6, "y")
    box("Enamel", (px0 + 0.08, -0.09, 1.5), (px1 - 0.08, -0.085, 2.3), (62, 120, 108), 0.6, "y")


def marquee():
    x0, x1 = OL.MARQUEE_X
    z0, z1 = OL.MARQUEE_Z
    o = OL.MARQUEE_OUT
    G_ = OL.GREEN
    # body: a pale green box, its soffit, the dark changeable-letter board in front
    box("Enamel", (x0, -o, z0), (x1, 0.0, z1), G_, 0.45, "xXyYzZ")
    box("Enamel", (x0 - 0.06, -o - 0.1, z1 - 0.38), (x1 + 0.06, 0.0, z1), jitter(G_, 0.03), 0.4, "xXyZz")
    box("Enamel", (x0 - 0.06, -o - 0.1, z0), (x1 + 0.06, 0.0, z0 + 0.28), jitter(G_, 0.03), 0.4, "xXyz")
    # the board: dark panel with a lit end panel
    box("Enamel", (x0 + 0.35, -o - 0.14, z0 + 0.36), (x1 - 1.5, -o - 0.09, z1 - 0.46), OL.GREEN_DARK, 0.3, "y")
    box("Neon", (x1 - 1.35, -o - 0.15, z0 + 0.36), (x1 - 0.35, -o - 0.09, z1 - 0.46), (180, 186, 178), 0.5, "y")
    # a gold trim under the soffit
    box("Bronze", (x0, -o - 0.05, z0 - 0.07), (x1, 0.0, z0), OL.GOLD, 0.4, "yz")
    # chains up to the wall
    for x in (x0 + 0.6, (x0 + x1) / 2, x1 - 0.6):
        tube("Bronze", [(x, -o + 0.1, z1), (x, -0.05, z1 + 1.2)], 0.025, (60, 56, 50), 0.4, 4)
    # bulbs round the front edges
    for xs in np.arange(x0 + 0.1, x1, 0.27):
        box("Neon", (xs - 0.05, -o - 0.19, z1 - 0.09), (xs + 0.05, -o - 0.10, z1 - 0.01), (255, 230, 170), 0.5, "yYXxZ")
        box("Neon", (xs - 0.05, -o - 0.19, z0 + 0.18), (xs + 0.05, -o - 0.10, z0 + 0.27), (255, 230, 170), 0.5, "yYXxZ")
    for zs in np.arange(z0 + 0.45, z1 - 0.3, 0.27):
        for xe in (x0 + 0.1, x1 - 0.1):
            box("Neon", (xe - 0.05, -o - 0.19, zs - 0.05), (xe + 0.05, -o - 0.10, zs + 0.05), (255, 230, 170), 0.5, "yYXxZ")
    # the sign: a raised panel over the middle with S-curved shoulders, the letters on it
    sx0, sx1 = OL.SIGN_X
    top = OL.SIGN_TOP
    pts = []
    n = 14
    for i in range(n + 1):                        # left shoulder: a quarter S from the marquee's top up
        t = i / n
        pts.append((sx0 - 0.5 + 0.9 * t, z1 + (top - z1 - 0.15) * (3 * t * t - 2 * t * t * t)))
    ring = [(sx0 - 0.5, z1)] + pts + [(sx1 + 0.5 - (p[0] - (sx0 - 0.5)) , p[1]) for p in pts[::-1]] + [(sx1 + 0.5, z1)]
    ring = [(sx0 - 0.5, z1)] + pts + [(sx0 + 0.4 + (sx1 - sx0 - 0.8) * 1.0, top - 0.15)] + [(sx1 + 0.5 - (p[0] - (sx0 - 0.5)), p[1]) for p in pts[::-1]] + [(sx1 + 0.5, z1)]
    prism_y("Enamel", ring, -o + 0.4, -o + 0.8, G_, 0.45)
    # the dark inset and its letters
    inset = [(sx0 + 0.1, z1 + 0.16), (sx1 - 0.1, z1 + 0.16), (sx1 - 0.35, top - 0.28), (sx0 + 0.35, top - 0.28)]
    prism_y("Enamel", inset, -o + 0.34, -o + 0.4, OL.GREEN_DARK, 0.3)
    glyphs, width = lay_out("OLYMPIA", 0.27, gap=0.2, wide=0.78)
    letter_h = 0.62
    zc = (z1 + 0.16 + top - 0.28) / 2 - letter_h / 2 + 0.02
    scale = letter_h
    total = width * scale
    ux0 = (sx0 + sx1) / 2 - total / 2
    sw = 0.27 * scale
    for gx, strokes in glyphs:
        for line, closed in strokes:
            pts2 = list(line) + ([line[0]] if closed else [])
            for (a, b) in zip(pts2[:-1], pts2[1:]):
                A = np.array([ux0 + (gx + a[0]) * scale, zc + a[1] * scale])
                B = np.array([ux0 + (gx + b[0]) * scale, zc + b[1] * scale])
                t = B - A
                L = np.linalg.norm(t)
                if L < 1e-6:
                    continue
                t /= L
                nrm = np.array([-t[1], t[0]])
                ext = sw / 2
                a2, b2 = A - t * ext * 0.5, B + t * ext * 0.5
                q = [a2 + nrm * sw / 2, b2 + nrm * sw / 2, b2 - nrm * sw / 2, a2 - nrm * sw / 2]
                yf, yb = -o + 0.2, -o + 0.34
                front_q = [(p[0], yf, p[1]) for p in q]
                G.quad("Neon", front_q, np.array([0, -1.0, 0]), OL.LETTER, 1.0)
                for i in range(4):
                    p, r = q[i], q[(i + 1) % 4]
                    G.quad("Neon", [(p[0], yb, p[1]), (r[0], yb, r[1]), (r[0], yf, r[1]), (p[0], yf, p[1])],
                           np.array([(p[0] + r[0]) / 2 - sum(v[0] for v in q) / 4, 0, (p[1] + r[1]) / 2 - sum(v[1] for v in q) / 4]), OL.LETTER, 1.0)
    # a warm tube round the sign's edge and studs along it
    tube("Neon", [(p[0], -o + 0.36, p[1]) for p in ring] + [(ring[0][0], -o + 0.36, ring[0][1])], 0.03, (255, 214, 140), 1.0, 5)
    for p in ring[::2]:
        box("Neon", (p[0] - 0.05, -o + 0.30, p[1] - 0.05), (p[0] + 0.05, -o + 0.40, p[1] + 0.05), (255, 230, 170), 0.5, "yY")
    # a tube along the marquee's face under the board and over it, as on the real one
    for zz in (z0 + 0.31, z1 - 0.42):
        box("Neon", (x0 + 0.1, -o - 0.15, zz - 0.02), (x1 - 0.1, -o - 0.11, zz + 0.02), (255, 214, 140), 1.0, "yY")


def obox(c, ang, u, d, z, kind, colour, alpha, faces="uUdDzZ"):
    """A box standing on a plan edge: centre c, `ang` = the direction of the edge's tangent (radians),
    u = (u0, u1) along it, d = (d0, d1) outward from the edge's own line, z = (z0, z1)."""
    t = np.array([math.cos(ang), math.sin(ang)])
    n = np.array([t[1], -t[0]])                      # outward when the ring runs anticlockwise (y down the lot)
    c = np.array(c, float)

    def P(uu, dd, zz):
        q = c + t * uu + n * dd
        return (q[0], q[1], zz)
    uu, dd, zz = list(u), list(d), list(z)
    for ch in faces:
        ax = "udz".index(ch.lower())
        hi = ch.isupper()
        rng = [uu, dd, zz]
        corners = []
        o = [0, 1, 2]
        o.remove(ax)
        for (i, j) in ((0, 0), (1, 0), (1, 1), (0, 1)):
            v = [0, 0, 0]
            v[ax] = rng[ax][1] if hi else rng[ax][0]
            v[o[0]] = rng[o[0]][i]
            v[o[1]] = rng[o[1]][j]
            corners.append(P(*v))
        want = np.zeros(3)
        if ax == 0:
            want[:2] = t * (1 if hi else -1)
        elif ax == 1:
            want[:2] = n * (1 if hi else -1)
        else:
            want[2] = 1 if hi else -1
        G.quad(kind, corners, want, colour, alpha)


def curl(cu, cz, r0, a0, turns, n=16):
    """Points of an inward spiral in a flat (u, z) plane, starting at angle a0 (degrees), counter-clockwise."""
    out = []
    for i in range(n + 1):
        t = i / n
        a = math.radians(a0) + turns * 2 * math.pi * t
        r = r0 * (1.0 - 0.82 * t)
        out.append((cu + r * math.cos(a), cz + r * math.sin(a)))
    return out


def on_face(mid, ang, d, pts):
    """(u, z) points on a plan edge's face, d out from the edge's plane, as 3D points."""
    t = np.array([math.cos(ang), math.sin(ang)])
    n = np.array([t[1], -t[0]])
    return [(mid[0] + t[0] * u + n[0] * d, mid[1] + t[1] * u + n[1] * d, z) for (u, z) in pts]


def disc(mid, ang, d, uc, zc, r, kind, colour, alpha=0.5, sides=14):
    t = np.array([math.cos(ang), math.sin(ang)])
    n = np.array([t[1], -t[0]])
    ctr = on_face(mid, ang, d, [(uc, zc)])[0]
    ring = on_face(mid, ang, d, [(uc + r * math.cos(2 * math.pi * k / sides), zc + r * math.sin(2 * math.pi * k / sides)) for k in range(sides)])
    for k in range(sides):
        G.tri(kind, [ctr, ring[k], ring[(k + 1) % sides]], np.array([n[0], n[1], 0.0]), colour, alpha)


def scroll_s(mid, ang, d, uc, zc, size, kind, colour, alpha=0.4, r=0.011):
    """An S-scroll: two opposite spirals joined, as on the kiosk's frieze."""
    a = size
    left = curl(uc - 0.75 * a, zc + 0.35 * a, 0.6 * a, -30, 1.25)
    right = curl(uc + 0.75 * a, zc - 0.35 * a, 0.6 * a, 150, 1.25)
    tube(kind, on_face(mid, ang, d, left[::-1] + right), r, colour, alpha, 5)


def volute_pair(mid, ang, d, uc, z0, size, kind, colour, alpha=0.45, r=0.014):
    """Two scrolls back to back on a short stem: the cresting's leaf."""
    a = size
    l = curl(uc - 0.55 * a, z0 + 0.8 * a, 0.5 * a, 0, 1.2)
    rr = [(2 * uc - u, z) for (u, z) in curl(uc - 0.55 * a, z0 + 0.8 * a, 0.5 * a, 0, 1.2)]
    stem = [(uc, z0), (uc, z0 + 0.35 * a)]
    tube(kind, on_face(mid, ang, d, l[::-1] + [(uc, z0 + 0.3 * a)] + rr), r, colour, alpha, 5)
    tube(kind, on_face(mid, ang, d, stem), r * 1.3, colour, alpha, 5)


def kiosk():
    """The ticket kiosk, after the close-up of 166 E Flagler: a white base with a stone coping, eight
    bays of wood-framed windows (maroon blinds below, slatted transoms above) between painted
    pilasters, a coral frieze with gold scrolls, a teal dentilled cornice and a scrolled cresting
    with gold onion finials."""
    cx, cy = OL.KIOSK
    R = OL.KIOSK_R
    Rc = R / math.cos(math.pi / 8)
    ring = [(cx + Rc * math.cos(math.radians(22.5 + 45 * k)), cy + Rc * math.sin(math.radians(22.5 + 45 * k))) for k in range(8)]
    teal, tealD = (98, 148, 132), (70, 112, 102)
    gold, coral, cream = (204, 166, 92), (184, 108, 90), (214, 206, 180)
    wood, maroon = (118, 96, 78), (108, 38, 52)
    side = 2 * R * math.tan(math.pi / 8)
    # the base: white painted, a stone coping that overhangs
    prism("Stucco", ring, 0.0, 1.40, (234, 230, 218), 0.35, "SZ")
    # edges are built per side below, in the side's own frame (d = 0 is the flat's plane)
    for k in range(8):
        a, b = np.array(ring[k]), np.array(ring[(k + 1) % 8])
        mid = (a + b) / 2
        ang = math.atan2(b[1] - a[1], b[0] - a[0])
        h = side / 2
        obox(mid, ang, (-h - 0.04, h + 0.04), (-0.02, 0.10), (1.40, 1.48), "Stone", (228, 224, 212), 0.12)
        obox(mid, ang, (-h - 0.02, h + 0.02), (-0.02, 0.08), (1.48, 1.58), "Enamel", coral, 0.5)
        # the window bay: a wooden frame (sill, mullions, head) with maroon blinds and a slatted transom
        obox(mid, ang, (-h + 0.14, h - 0.14), (-0.02, 0.05), (1.58, 3.05), "Enamel", wood, 0.7)
        obox(mid, ang, (-h + 0.19, h - 0.19), (0.03, 0.065), (1.66, 2.62), "Enamel", maroon, 0.85, "dD")
        for zb in np.arange(1.68, 2.60, 0.045):                     # the blinds' slats
            obox(mid, ang, (-h + 0.19, h - 0.19), (0.055, 0.075), (zb, zb + 0.02), "Enamel", (132, 52, 66), 0.5, "dDzZ")
        obox(mid, ang, (-h + 0.14, h - 0.14), (0.0, 0.08), (2.62, 2.70), "Enamel", wood, 0.7)    # the transom bar
        obox(mid, ang, (-h + 0.19, h - 0.19), (0.02, 0.05), (2.70, 3.04), "Glass", (40, 62, 90), room(False), "dD")
        for ub in np.arange(-h + 0.22, h - 0.2, 0.065):           # the transom's white slats
            obox(mid, ang, (ub, ub + 0.022), (0.04, 0.075), (2.70, 3.04), "Enamel", (236, 238, 232), 0.45, "dDuUzZ")
        obox(mid, ang, (-h + 0.14, h - 0.14), (0.0, 0.08), (3.04, 3.12), "Enamel", wood, 0.7)
    for k in range(8):
        px, py = ring[k]
        ang = math.atan2(cy - py, cx - px)                         # the corner's pilaster, looking out along the radius
        for (z0, z1, col, al) in ((1.58, 1.88, teal, 0.5), (1.88, 2.02, coral, 0.5), (2.02, 2.30, teal, 0.5),
                                  (2.30, 3.02, cream, 0.5), (3.02, 3.12, teal, 0.5)):
            obox((px, py), ang + math.pi / 2, (-0.095, 0.095), (-0.095, 0.095), (z0, z1), "Enamel", col, al, "uUdDz")
        # a rounded coral ring and a gold flame up the shaft
        obox((px, py), ang + math.pi / 2, (-0.05, 0.05), (-0.11, 0.11), (2.43, 2.88), "Enamel", gold, 0.5, "uUdDz")
        obox((px, py), ang + math.pi / 2, (-0.13, 0.13), (-0.13, 0.13), (3.12, 3.27), "Bronze", gold, 0.4, "uUdDzZ")     # the capital
    # the frieze: coral with gold scrolls and teal discs, then the teal cornice with its dentils
    for k in range(8):
        a, b = np.array(ring[k]), np.array(ring[(k + 1) % 8])
        mid = (a + b) / 2
        ang = math.atan2(b[1] - a[1], b[0] - a[0])
        h = side / 2
        obox(mid, ang, (-h - 0.03, h + 0.03), (-0.03, 0.09), (3.27, 3.62), "Enamel", coral, 0.5)
        for u0 in (-h * 0.5, h * 0.5):                                  # gold S-scrolls between the teal discs
            scroll_s(mid, ang, 0.10, u0, 3.445, 0.10, "Bronze", gold)
        for u0 in (-h + 0.14, 0.0, h - 0.14):
            disc(mid, ang, 0.095, u0, 3.445, 0.07, "Enamel", teal)
            disc(mid, ang, 0.10, u0, 3.445, 0.032, "Enamel", cream)
        obox(mid, ang, (-h + 0.04, h - 0.04), (0.09, 0.105), (3.29, 3.31), "Bronze", gold, 0.4, "dD")     # gold fillets
        obox(mid, ang, (-h + 0.04, h - 0.04), (0.09, 0.105), (3.59, 3.61), "Bronze", gold, 0.4, "dD")
        obox(mid, ang, (-h - 0.06, h + 0.06), (-0.06, 0.16), (3.62, 3.74), "Enamel", teal, 0.5)
        for u0 in np.arange(-h - 0.02, h, 0.10):
            obox(mid, ang, (u0, u0 + 0.05), (0.16, 0.20), (3.62, 3.70), "Enamel", cream, 0.5, "dDuUz")
        obox(mid, ang, (-h - 0.10, h + 0.10), (-0.10, 0.22), (3.74, 3.82), "Enamel", tealD, 0.5)
        # the cresting: a cream rail with a leaf of paired scrolls over each bay's middle and corners
        tube("Enamel", on_face(mid, ang, 0.08, [(-h, 3.83), (h, 3.83)]), 0.014, cream, 0.45, 5)
        for u0 in (-h * 0.62, 0.0, h * 0.62):
            volute_pair(mid, ang, 0.08, u0, 3.83, 0.15, "Enamel", cream if u0 else teal)
    # the roof: a low white dome behind the cresting and the finials: onion of gold over a teal-and-cream post
    prism("Enamel", [(cx + (x - cx) * 0.82, cy + (y - cy) * 0.82) for x, y in ring], 3.82, 3.95, (222, 222, 214), 0.5, "SZz")
    for k in range(8):
        px, py = ring[k]
        tube("Enamel", [(px, py, 3.82), (px, py, 4.12)], 0.035, teal, 0.5, 6)
        tube("Enamel", [(px, py, 4.0), (px, py, 4.04)], 0.06, cream, 0.5, 8)
        tube("Bronze", [(px, py, 4.12), (px, py, 4.26)], 0.055, gold, 0.4, 8)
        tube("Bronze", [(px, py, 4.26), (px, py, 4.36)], 0.025, gold, 0.4, 6)


def shed():
    x0, x1 = OL.SHED_X
    out = OL.SHED_OUT
    z_top = OL.SHED_FASCIA[1]
    zb = OL.SHED_FASCIA[0]
    white = OL.WHITE
    # translucent roof (sloping a little to the street) and the fascia screen along the front
    G.quad("Enamel", [(x0, -out, z_top - 0.55), (x1, -out, z_top - 0.55), (x1, -0.08, z_top), (x0, -0.08, z_top)],
           Z, (222, 226, 226), 0.35)
    G.quad("Enamel", [(x0, -out, z_top - 0.62), (x1, -out, z_top - 0.62), (x1, -0.08, z_top - 0.06), (x0, -0.08, z_top - 0.06)],
           -Z, (214, 218, 218), 0.4)
    box("Enamel", (x0, -out - 0.05, zb), (x1, -out, z_top), (232, 236, 236), 0.3, "yYZ")
    box("Enamel", (x0, -out - 0.05, zb), (x1, -out + 0.02, zb + 0.08), white, 0.45, "yz")
    # the front beam and the back beam
    box("Enamel", (x0, -out + 0.02, zb - 0.16), (x1, -out + 0.16, zb), white, 0.5, "xXyYz")
    box("Enamel", (x0, -0.55, zb - 0.16), (x1, -0.38, zb), white, 0.5, "xXyYz")
    # posts and arched brackets
    pitch = 2.95
    n = int((x1 - x0) / pitch) + 1
    xs0 = x0 + 0.5
    for k in range(n):
        x = xs0 + k * pitch
        if x > x1 - 0.1:
            break
        for y in (-out + 0.09, -0.47):
            ring = [(x + 0.065 * math.cos(math.pi * 2 * i / 8), y + 0.065 * math.sin(math.pi * 2 * i / 8)) for i in range(8)]
            prism("Enamel", ring, 0.0, zb - 0.16, white, 0.45, "S")
            prism("Enamel", [(x + 0.09 * math.cos(math.pi * 2 * i / 8), y + 0.09 * math.sin(math.pi * 2 * i / 8)) for i in range(8)],
                  0.0, 0.18, (160, 160, 156), 0.4, "SZ")
        # the arches: from each post a curved arm up and out to the beam on either side (neighbours meet in a point)
        for y in (-out + 0.09, -0.47):
            for s_ in (-1, 1):
                for (rr, hh, rad) in ((pitch / 2, 1.3, 0.03), (0.8, 0.8, 0.022)):
                    path = [(x + s_ * rr * t, y, zb - 0.16 - hh * (1 - t) ** 2.2) for t in np.linspace(0.0, 1.0, 10)]
                    tube("Enamel", path, rad, white, 0.45, 5)


def ground_slab():
    G.quad("Ground", [(-3.0, -11.5, 0.01), (W + 3.0, -11.5, 0.01), (W + 3.0, 0.0, 0.01), (-3.0, 0.0, 0.01)], Z, (172, 168, 160), 0.45)


# --- The sides, the back and the roof ------------------------------------------------------------------
def side_walls():
    """East (x = 0) and west (x = W) walls, the back (y = D): brick with a plain grid of windows."""
    top = OL.CORNICE[0]
    ys = [3.5, 7.9, 12.3, 16.0]
    rows = OL.row_z()
    for side in ("E", "W"):
        if side == "E":
            plane = Plane(lambda u, v: (0.0, u, v), (-1, 0, 0))
        else:
            plane = Plane(lambda u, v: (W, u, v), (1, 0, 0))
        holes = []
        for yc in ys:
            for zc in rows:
                holes.append((yc - 0.7, yc + 0.7, zc - 0.95, zc + 0.95))
            holes.append((yc - 0.5, yc + 0.5, OL.CROWN_ROW - 0.6, OL.CROWN_ROW + 0.6))
        wall(plane, 0.0, D_, 0.0, top, holes, "Brick", (240, 236, 230), 0.05)
        for h in holes:
            reveal(plane, h, 0.28, "Brick", (196, 196, 196))
            xw = 0.0 if side == "E" else W
            s = -1.0 if side == "E" else 1.0
            r = room(RNG.random() < 0.15)
            yy0, yy1, z0, z1 = h
            ox = xw - s * 0.28
            G.quad("Glass", [(ox, yy0, z0), (ox, yy1, z0), (ox, yy1, z1), (ox, yy0, z1)], np.array([s, 0, 0]), OL.GLASS, r)
            box("Stucco", (min(xw, xw + s * 0.06), yy0 - 0.06, z0 - 0.12), (max(xw, xw + s * 0.06), yy1 + 0.06, z0), CREAM, 0.4, "xXzZ")
        wall_pl = plane  # noqa
    back = Plane(lambda u, v: (W - u, D_, v), (0, 1, 0))
    holes = []
    for k in range(8):
        xc = 2.4 + k * 3.6
        for zc in rows:
            holes.append((xc - 0.7, xc + 0.7, zc - 0.95, zc + 0.95))
    wall(back, 0.0, W, 0.0, top, holes, "Brick", (236, 232, 226), 0.05)
    for h in holes:
        reveal(back, h, 0.28, "Brick", (196, 196, 196))
        u0, u1, z0, z1 = h
        x0, x1 = W - u1, W - u0
        G.quad("Glass", [(x0, D_ - 0.28, z0), (x1, D_ - 0.28, z0), (x1, D_ - 0.28, z1), (x0, D_ - 0.28, z1)], np.array([0, 1.0, 0]), OL.GLASS, room(False))
    # roof: tar and gravel grey, parapets, a bulkhead, two masts
    zt = OL.CORNICE[1]
    G.quad("Stucco", [(0, 0.45, zt), (W, 0.45, zt), (W, D_, zt), (0, D_, zt)], Z, OL.ROOF_C, 0.3)
    box("Brick", (-0.1, D_ - 0.4, zt), (W + 0.1, D_, OL.PARAPET_TOP), (230, 226, 220), 0.1, "xXyYZ")
    box("Brick", (-0.1, 0.45, zt), (0.3, D_, OL.PARAPET_TOP), (230, 226, 220), 0.1, "xXyYZ")
    box("Brick", (W - 0.3, 0.45, zt), (W + 0.1, D_, OL.PARAPET_TOP), (230, 226, 220), 0.1, "xXyYZ")
    box("Brick", (MID - 5.5, 9.0, zt), (MID - 1.5, 13.5, zt + 3.2), (232, 228, 222), 0.1, "xXyYZ")
    box("Stucco", (MID - 5.7, 8.8, zt + 3.2), (MID - 1.3, 13.7, zt + 3.4), CREAMD, 0.4, "xXyYZ")
    box("Enamel", (MID + 3.0, 6.0, zt), (MID + 5.4, 8.0, zt + 1.5), (140, 144, 146), 0.5, "xXyYZ")
    for x in (MID - 0.2, MID + 4.2):
        tube("Enamel", [(x, 0.0, OL.PEDIMENT_TOP - 1.5), (x, 0.0, OL.PEDIMENT_TOP + 2.6)], 0.025, (120, 120, 120), 0.5, 4)


def model():
    front()
    ground_floor()
    marquee()
    kiosk()
    shed()
    side_walls()
    ground_slab()
    print("TRIANGLES", G.tris(), {k: len(v[0]) // 3 for k, v in G.d.items()})


# --- The game's data -----------------------------------------------------------------------------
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
        g.link(g.math("MULTIPLY", alpha, 0.6), dirt.inputs[0])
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
    for (x0, x1, h, c) in ((-30.0, -0.05, 21.0, (0.20, 0.17, 0.14)), (W + 0.05, W + 30.0, 24.0, (0.30, 0.28, 0.25))):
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
        sky.sun_elevation = math.radians(36)
        sky.sun_rotation = math.radians(250)
        sky.sun_disc = False
        nt.links.new(sky.outputs[0], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 1.0
        d = bpy.data.lights.new("sun", "SUN")
        d.energy, d.color, d.angle = 3.0, (1.0, 0.93, 0.82), math.radians(0.53)
        o = bpy.data.objects.new("sun", d)
        scene.collection.objects.link(o)
        # a low sun in the north-west (the front looks north: the street lights it only in the evening);
        # frame: +y is south, +x is west, so north-west is (+x, -y)
        o.rotation_euler = (-Vector((0.55, -0.55, 0.62))).to_track_quat("-Z", "Y").to_euler()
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


def street_view(pitch, fov, size=(1547, 784), heading_off=0.0):
    """The Street View camera (olympia.py's panorama: 19.60 m along, 12.41 m out, 2.5 m up), looking
    south (+y, turned 1.2 degrees to +x by the front's own angle), tilted `pitch` degrees up."""
    eye = Vector((19.60, -12.41, 2.5))
    yaw = math.radians(1.2 + heading_off)
    p = math.radians(pitch)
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
    scene.view_settings.exposure = (-0.55 if "night" not in name else -0.2)
    scene.render.filepath = os.path.join(SHOTS, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", scene.render.filepath)


VIEWS = {
    "day": ((MID, -75.0, 20.0), (MID, 0.0, 20.0), 34, (1000, 1300)),
    "street": ((-34.0, -26.0, 1.8), (MID + 3, 0.0, 17.0), 62, (1200, 1500)),
    "close": ((MID + 6, -14.0, 2.0), (MID - 2, 0.0, 5.0), 62, (1500, 1000)),
    "kiosk": ((MID + 4, -8.5, 1.7), (13.95, -1.1, 2.6), 36, (1500, 1000)),
    "marq": ((MID + 6, -12.0, 2.0), (MID - 2, -1.0, 8.0), 40, (1500, 1000)),
    "match": street_view(35, 90),
    "match100": street_view(5, 90),
    "matchcrown": street_view(72, 30),
    "aerial": ((MID - 40, -70.0, 60.0), (MID, 6.0, 25.0), 36, (1500, 1000)),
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
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SHOTS, "olympia.blend"))


main()
