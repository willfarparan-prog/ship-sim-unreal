"""Models the Gesu Catholic Church (gesu.py has its dimensions and sources) in
Blender and writes what the game takes: triangles by landmark material with their
colours.

  blender -b --factory-startup -P Tools/landmarks/gesu_blender.py [-- --render day night street ...]

Writes models/gesu_geo.npz and, with --render, pictures of exactly that data to
Saved/Landmarks/gesu/ (and gesu.blend there, to look round it).

The frame: x south along the west front from its north corner, y east into the lot,
z up. A Wall has u along it to the viewer's right, d in from its face, z up.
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
import gesu as GS  # noqa: E402
from kit import lin  # noqa: E402

PROJECT = os.path.dirname(os.path.dirname(HERE))
SHOTS = os.path.join(PROJECT, "Saved", "Landmarks", "gesu")
TEX = os.path.join(HERE, "models", "dyer_tex")          # the Dyer's roof tile, laid the same way

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
RNG = random.Random(1925)

Z = np.array([0.0, 0.0, 1.0])
SALMON, RED, WHITE, EAVE_C, TILE = GS.SALMON, GS.RED, GS.WHITE, GS.EAVE_C, GS.TILE
IRON, BRASS, GLASS = GS.IRON, GS.BRASS, GS.GLASS
XC = GS.XC
PITCH_COS = math.cos(math.atan2(GS.RIDGE - (GS.EAVE + 0.55), (GS.NAVE[1] - GS.NAVE[0]) / 2 + 1.1))


# --- Triangle store -----------------------------------------------------------------------
class Geo:
    """Triangles by landmark material: positions, normals, colour (linear rgb + alpha), uv."""

    def __init__(self):
        self.d = {}
        self._lin = {}

    def colour(self, c):
        if c not in self._lin:
            self._lin[c] = lin(c)
        return self._lin[c]

    def quad(self, kind, pts, want, colour, alpha=0.1, shade=1.0, vscale=1.0, uv=None):
        """A quad (3 or 4 points, any order round) facing `want`."""
        p = [np.asarray(q, float) for q in pts]
        n = np.cross(p[1] - p[0], p[2] - p[0])
        ln = np.linalg.norm(n)
        if ln < 1e-9:
            return
        n /= ln
        flip = np.dot(n, want) < 0
        if flip:
            p = p[::-1]
            n = -n
            if uv is not None:
                uv = uv[::-1]
        if uv is None:
            if abs(n[2]) > 0.7:
                uv = [(q[0], q[1]) for q in p]
            else:
                t = np.array([-n[1], n[0], 0.0])
                uv = [(float(q @ t), q[2] * vscale) for q in p]
        rgb = [v * shade for v in self.colour(colour)]
        va = [float(alpha(q[2])) if callable(alpha) else float(alpha) for q in p]
        e = self.d.setdefault(kind, ([], [], [], []))
        tris = ((0, 1, 2),) if len(p) == 3 else ((0, 1, 2), (0, 2, 3))
        for tri in tris:
            for k in tri:
                e[0].append(p[k])
                e[1].append(n)
                e[2].append(rgb + [va[k]])
                e[3].append(uv[k])

    def tris(self):
        return sum(len(v[0]) // 3 for v in self.d.values())

    def arrays(self):
        return {k: [np.array(a, float) for a in v] for k, v in self.d.items() if v[0]}


G = Geo()


def jitter(c, amount=0.03):
    """A colour a little off, per panel."""
    f = 1.0 + RNG.uniform(-amount, amount)
    g = 1.0 + RNG.uniform(-amount * 0.5, amount * 0.5)
    return (min(255, int(c[0] * f)), min(255, int(c[1] * f * g)), min(255, int(c[2] * f * g * g)))


def stain_fn(base=0.10):
    """Grime on stucco as a function of height: more near the pavement, a little
    everywhere, varied bay by bay."""
    f = 0.6 + 0.9 * RNG.random()
    return lambda z: min(1.0, (base + 0.28 * max(0.0, 1.0 - z / 7.0)) * f)


def lit(r, on=0.55):
    return (r * 7.31 + 0.17) % 1.0 >= 1.0 - on


def room(want):
    for _ in range(64):
        r = 0.79 + 0.21 * RNG.random()
        if lit(r) == want:
            return r
    return r


# --- Walls --------------------------------------------------------------------------------------
class Wall:
    def __init__(self, origin, n):
        self.o = np.array([origin[0], origin[1], 0.0])
        self.n = np.array([n[0], n[1], 0.0])
        self.t = np.array([-n[1], n[0], 0.0])

    def p(self, u, d, z):
        return self.o + self.t * u - self.n * d + Z * z

    def q(self, kind, pts_udz, want, colour, alpha, shade=1.0, vscale=1.0):
        G.quad(kind, [self.p(*a) for a in pts_udz], want, colour, alpha, shade, vscale)

    def face(self, kind, which, u0, u1, d0, d1, z0, z1, colour, alpha, shade=1.0):
        """One face of a box: F front (d0, out), B back (d1), L (u0), R (u1), D bottom, U top."""
        if which == "F":
            pts, want = [(u0, d0, z0), (u1, d0, z0), (u1, d0, z1), (u0, d0, z1)], self.n
        elif which == "B":
            pts, want = [(u0, d1, z0), (u1, d1, z0), (u1, d1, z1), (u0, d1, z1)], -self.n
        elif which == "L":
            pts, want = [(u0, d0, z0), (u0, d1, z0), (u0, d1, z1), (u0, d0, z1)], -self.t
        elif which == "R":
            pts, want = [(u1, d0, z0), (u1, d1, z0), (u1, d1, z1), (u1, d0, z1)], self.t
        elif which == "D":
            pts, want = [(u0, d0, z0), (u1, d0, z0), (u1, d1, z0), (u0, d1, z0)], -Z
        else:
            pts, want = [(u0, d0, z1), (u1, d0, z1), (u1, d1, z1), (u0, d1, z1)], Z
        self.q(kind, pts, want, colour, alpha, shade)

    def box(self, kind, u0, u1, d0, d1, z0, z1, colour, alpha=0.12, faces="F", inner=0.7):
        """d0 < d1: d0 is the outer face (negative = standing proud of the wall plane)."""
        for w in faces:
            self.face(kind, w, u0, u1, d0, d1, z0, z1, colour, alpha, 1.0 if w == "F" else inner)


def box(kind, lo, hi, colour, alpha=0.12, faces="xXyYzZ", shade=1.0, inner=0.75):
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


def prism(kind, cx, cy, r, z0, z1, colour, alpha=0.1, n=14, caps="Z", taper=0.0):
    """A round column: n-sided, radius r at the bottom and r*(1-taper) at the top."""
    r1 = r * (1 - taper)
    for k in range(n):
        a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        pts = [(cx + r * math.cos(a0), cy + r * math.sin(a0), z0), (cx + r * math.cos(a1), cy + r * math.sin(a1), z0),
               (cx + r1 * math.cos(a1), cy + r1 * math.sin(a1), z1), (cx + r1 * math.cos(a0), cy + r1 * math.sin(a0), z1)]
        am = (a0 + a1) / 2
        G.quad(kind, pts, np.array([math.cos(am), math.sin(am), 0.0]), colour, alpha)
    if "Z" in caps:
        for k in range(n):
            a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
            G.quad(kind, [(cx, cy, z1), (cx + r1 * math.cos(a0), cy + r1 * math.sin(a0), z1), (cx + r1 * math.cos(a1), cy + r1 * math.sin(a1), z1)], Z, colour, alpha)


# --- Openings in a wall -------------------------------------------------------------------------
class Hole:
    """A rectangular or round-arched opening: u in [uc-hw, uc+hw], from zlo up to zhi
    (rect) or to a semicircle springing at zspring (arch). d is the reveal's depth."""

    def __init__(self, uc, hw, zlo, zhi=None, zspring=None, d=0.4):
        self.uc, self.hw, self.zlo, self.d = uc, hw, zlo, d
        self.zspring = zspring
        self.zhi = zhi if zspring is None else zspring + hw
        self.u0, self.u1 = uc - hw, uc + hw

    def top(self, u):
        if self.zspring is None:
            return self.zhi
        x = min(abs(u - self.uc), self.hw)
        return self.zspring + math.sqrt(max(0.0, self.hw ** 2 - x ** 2))

    def breaks(self, n=14):
        if self.zspring is None:
            return [self.u0, self.u1]
        return [self.u0 + 2 * self.hw * k / n for k in range(n + 1)]


def wall_fill(W, u0, u1, z0, z1, holes, colour, alpha, kind="Stucco", d=0.0, jit=0.0, stainfn=True):
    """The wall's face between u0..u1 and z0..z1 at depth d, with its openings cut out."""
    cuts = {u0, u1}
    for h in holes:
        for u in h.breaks():
            if u0 <= u <= u1:
                cuts.add(round(u, 6))
    cuts = sorted(cuts)
    for ua, ub in zip(cuts[:-1], cuts[1:]):
        if ub - ua < 1e-6:
            continue
        mid = (ua + ub) / 2
        cov = sorted((h for h in holes if h.u0 < mid < h.u1), key=lambda h: h.zlo)
        cur_a = cur_b = z0
        for h in cov:
            if h.zlo > cur_a + 1e-6:
                col = jitter(colour, jit) if jit else colour
                W.q(kind, [(ua, d, cur_a), (ub, d, cur_b), (ub, d, h.zlo), (ua, d, h.zlo)], W.n, col, stain_fn() if alpha is None else alpha)
            cur_a, cur_b = h.top(ua), h.top(ub)
        if z1 > min(cur_a, cur_b) + 1e-6:
            col = jitter(colour, jit) if jit else colour
            W.q(kind, [(ua, d, cur_a), (ub, d, cur_b), (ub, d, z1), (ua, d, z1)], W.n, col, stain_fn() if alpha is None else alpha)


def reveal(W, h, colour, alpha, glass=None, d0=0.0, mullions=True, glass_colour=GLASS, frame=IRON, lit_p=0.55):
    """The jambs, sill and head of an opening, its glass at depth h.d and its bars."""
    d1 = h.d
    # jambs
    for u, want in ((h.u0, W.t), (h.u1, -W.t)):
        W.q("Stucco", [(u, d0, h.zlo), (u, d1, h.zlo), (u, d1, h.zspring if h.zspring else h.zhi), (u, d0, h.zspring if h.zspring else h.zhi)],
            want, colour, alpha, 0.72)
    W.q("Stucco", [(h.u0, d0, h.zlo), (h.u1, d0, h.zlo), (h.u1, d1, h.zlo), (h.u0, d1, h.zlo)], Z, colour, alpha, 0.85)
    if h.zspring is None:
        W.q("Stucco", [(h.u0, d0, h.zhi), (h.u1, d0, h.zhi), (h.u1, d1, h.zhi), (h.u0, d1, h.zhi)], -Z, colour, alpha, 0.6)
    else:
        for ua, ub in zip(h.breaks()[:-1], h.breaks()[1:]):
            ma = (ua + ub) / 2
            toward = W.t * (h.uc - ma) + Z * (h.zspring - h.top(ma))
            W.q("Stucco", [(ua, d0, h.top(ua)), (ub, d0, h.top(ub)), (ub, d1, h.top(ub)), (ua, d1, h.top(ua))], toward, colour, alpha, 0.65)
    if glass is None:
        return
    # glass, in slabs, and its bars
    r = room(RNG.random() < lit_p) if glass == "room" else glass
    for ua, ub in zip(h.breaks()[:-1], h.breaks()[1:]):
        W.q("Glass", [(ua, d1, h.zlo), (ub, d1, h.zlo), (ub, d1, h.top(ub)), (ua, d1, h.top(ua))], W.n, glass_colour, r)
    if mullions:
        mid_z = h.zspring if h.zspring else (h.zlo + h.zhi) / 2
        W.box("Enamel", h.uc - 0.03, h.uc + 0.03, d1 - 0.12, d1, h.zlo, h.top(h.uc), frame, 1.0, "FLR")
        W.box("Enamel", h.u0, h.u1, d1 - 0.12, d1, mid_z - 0.03, mid_z + 0.03, frame, 1.0, "FUD")
        if h.zspring:
            for ua, ub in zip(h.breaks()[:-1], h.breaks()[1:]):
                W.q("Enamel", [(ua, d1 - 0.12, h.top(ua) - 0.05), (ub, d1 - 0.12, h.top(ub) - 0.05), (ub, d1 - 0.12, h.top(ub)), (ua, d1 - 0.12, h.top(ua))],
                    W.n, frame, 1.0)


def archivolt(W, h, width=0.34, proud=0.09, colour=WHITE, jambs=True, keystone=True):
    """A white moulding round an arched or square opening, standing proud of the wall."""
    a = jitter(colour, 0.01)
    if h.zspring is None:
        w = width
        for (ua, ub, za, zb) in ((h.u0 - w, h.u0, h.zlo, h.zhi + w), (h.u1, h.u1 + w, h.zlo, h.zhi + w),
                                 (h.u0, h.u1, h.zhi, h.zhi + w), (h.u0, h.u1, h.zlo - w * 0.7, h.zlo)):
            W.box("Stucco", ua, ub, -proud, 0.0, za, zb, a, 0.06, "FLRU")
        return
    n = 16
    r0, r1 = h.hw, h.hw + width
    for k in range(n):
        t0, t1 = math.pi * k / n, math.pi * (k + 1) / n
        pa = [(h.uc + r0 * math.cos(t0), -proud, h.zspring + r0 * math.sin(t0)), (h.uc + r1 * math.cos(t0), -proud, h.zspring + r1 * math.sin(t0)),
              (h.uc + r1 * math.cos(t1), -proud, h.zspring + r1 * math.sin(t1)), (h.uc + r0 * math.cos(t1), -proud, h.zspring + r0 * math.sin(t1))]
        W.q("Stucco", pa, W.n, a, 0.06)
        tm = (t0 + t1) / 2
        pb = [(h.uc + r1 * math.cos(t0), -proud, h.zspring + r1 * math.sin(t0)), (h.uc + r1 * math.cos(t1), -proud, h.zspring + r1 * math.sin(t1)),
              (h.uc + r1 * math.cos(t1), 0.0, h.zspring + r1 * math.sin(t1)), (h.uc + r1 * math.cos(t0), 0.0, h.zspring + r1 * math.sin(t0))]
        W.q("Stucco", pb, W.t * math.cos(tm) + Z * math.sin(tm), a, 0.06, 0.8)
    if jambs:
        for (ua, ub) in ((h.u0 - width, h.u0), (h.u1, h.u1 + width)):
            W.box("Stucco", ua, ub, -proud, 0.0, h.zlo - 0.25, h.zspring, a, 0.06, "FLR")
    if keystone:
        W.box("Stucco", h.uc - 0.22, h.uc + 0.22, -proud - 0.05, 0.0, h.zspring + r0 - 0.05, h.zspring + r1 + 0.28, a, 0.06, "FLRU")


# --- Roofs ---------------------------------------------------------------------------------------
def roof_quad(pts, eave_a, eave_b):
    """A tile roof plane: pts round, its eave running from eave_a to eave_b (both points of pts).
    UV in metres along the eave (u) and up the slope (v), as the tile is laid."""
    p = [np.asarray(q, float) for q in pts]
    a, b = np.asarray(eave_a, float), np.asarray(eave_b, float)
    e = (b - a) / np.linalg.norm(b - a)
    n = np.cross(p[1] - p[0], p[2] - p[0])
    n /= np.linalg.norm(n)
    if n[2] < 0:
        n = -n
    up = np.cross(n, e)
    if up[2] < 0:
        up = -up
    uv = [(float((q - a) @ e), float((q - a) @ up)) for q in p]
    G.quad("Terracotta", p, n, jitter(TILE, 0.05), 1.0, uv=uv)
    # the roof's underside, so the eaves are not see-through
    G.quad("Enamel", p, -n, EAVE_C, 1.0, 0.6)


def fascia(a, b, z0, z1, out, colour=EAVE_C):
    """A dark board along an eave from a to b (frame x,y), dropping from z1 to z0, out the way `out` faces."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    G.quad("Enamel", [(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)], np.array([out[0], out[1], 0.0]), colour, 1.0)


# --- The church ----------------------------------------------------------------------------------
NX0, NX1 = GS.NAVE
NY0, NY1 = GS.NAVE_Y
FRIEZE = 11.0
ZE = GS.EAVE + 0.55                  # the top of the cornice: where the tile starts
RIDGE = GS.RIDGE
PITCH = 21.0                         # degrees, for the tile's v scale only
WIN_Y = [10.6 + 4.6 * k for k in range(7)]      # the nave windows, along y
DOOR_Y = 44.0                        # the side door with its hood


def face_walls(x0, x1, y0, y1):
    """The four faces of a rectangle in plan: Walls with u along each (W, N, S, E) and their lengths."""
    return {
        "W": (Wall((x0, y0), (0, -1)), x1 - x0),
        "N": (Wall((x0, y1), (-1, 0)), y1 - y0),
        "S": (Wall((x1, y0), (1, 0)), y1 - y0),
        "E": (Wall((x1, y1), (0, 1)), x1 - x0),
    }


def roundel(W, u, z, r, colour=WHITE):
    """A white disc with a rim, on a wall."""
    n = 16
    for k in range(n):
        a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        W.q("Stucco", [(u, -0.05, z), (u + r * math.cos(a0), -0.05, z + r * math.sin(a0)), (u + r * math.cos(a1), -0.05, z + r * math.sin(a1))], W.n, colour, 0.06)


def nave_side(north):
    L = NY1 - NY0
    if north:
        W = Wall((NX0, NY1), (-1, 0))
        conv = lambda y: NY1 - y
    else:
        W = Wall((NX1, NY0), (1, 0))
        conv = lambda y: y - NY0
    uw = [conv(y) for y in WIN_Y]
    ud = conv(DOOR_Y)
    # the red base, with its small barred basement windows and the side door
    base = [Hole(u, 0.5, 1.0, 2.1, d=0.35) for u in uw] + [Hole(ud, 0.8, 0.0, 2.75, d=0.5)]
    wall_fill(W, 0, L, 0, GS.BASE, base, RED, None)
    for h in base[:-1]:
        reveal(W, h, RED, 0.2, glass=0.97, mullions=False)
        for k in range(5):                                         # the iron bars
            u = h.u0 + 0.1 + k * (2 * h.hw - 0.2) / 4
            W.box("Enamel", u - 0.015, u + 0.015, h.d - 0.12, h.d - 0.1, h.zlo, h.zhi, IRON, 1.0, "F")
    door = base[-1]
    reveal(W, door, RED, 0.2, glass=None)
    W.q("Enamel", [(door.u0, 0.5, 0), (door.u1, 0.5, 0), (door.u1, 0.5, 2.75), (door.u0, 0.5, 2.75)], W.n, (66, 40, 30), 1.0)
    W.box("Enamel", ud - 0.03, ud + 0.03, 0.44, 0.5, 0.0, 2.75, IRON, 1.0, "F")
    # the hood over the door: a dark half-dome on brackets
    W.box("Enamel", ud - 1.2, ud + 1.2, -0.9, 0.0, 3.0, 3.25, EAVE_C, 1.0, "FLRUD")
    W.box("Enamel", ud - 1.0, ud + 1.0, -0.7, -0.1, 3.25, 3.75, EAVE_C, 1.0, "FLRU")
    # string course, then the wall with its seven tall arched windows
    W.box("Stucco", 0, L, -0.14, 0.0, GS.BASE, GS.BASE + 0.3, WHITE, 0.06, "FUD")
    holes = [Hole(u, 0.95, 3.7, zspring=9.7, d=0.5) for u in uw]
    wall_fill(W, 0, L, GS.BASE + 0.3, FRIEZE, holes, SALMON, None, jit=0.015)
    for h in holes:
        reveal(W, h, SALMON, 0.1, glass="room", lit_p=0.6)
        archivolt(W, h, width=0.34)
        W.box("Stucco", h.u0 - 0.34, h.u1 + 0.34, -0.12, 0.0, h.zlo - 0.32, h.zlo - 0.02, WHITE, 0.06, "FUD")      # the sill
    # the frieze, the white bed moulding and the dark cornice, with a white roundel between the windows
    wall_fill(W, 0, L, FRIEZE, GS.EAVE, [], SALMON, None)
    for ua, ub in zip(uw[:-1], uw[1:]):
        roundel(W, (ua + ub) / 2, 10.3, 0.3)
    W.box("Stucco", 0, L, -0.16, 0.0, FRIEZE, FRIEZE + 0.22, WHITE, 0.06, "FU")
    W.box("Stucco", 0, L, -0.2, 0.0, GS.EAVE - 0.25, GS.EAVE, WHITE, 0.06, "FD")


def nave_ends():
    """The east end of the nave, the front wall behind the portico and its gable, the cornice all round."""
    # east wall (the alley side): plain, a few high windows
    W = Wall((NX1, NY1), (0, 1))
    L = NX1 - NX0
    wall_fill(W, 0, L, 0, GS.BASE, [], RED, None)
    holes = [Hole(L / 2 + k * 4.6, 0.8, 5.0, 8.6, d=0.4) for k in (-2, -1, 0, 1, 2)]
    wall_fill(W, 0, L, GS.BASE, GS.EAVE, holes, SALMON, None)
    for h in holes:
        reveal(W, h, SALMON, 0.1, glass="room", lit_p=0.4)
        archivolt(W, h, width=0.25)
    # the front wall (y = 5.2): from the portico's floor to the eave, then the gable
    Wf = Wall((NX0, NY0), (0, -1))
    Lf = NX1 - NX0
    x = lambda xx: xx - NX0
    centre = x(11.22)
    portals = [Hole(centre, 1.5, 0.9, zspring=4.9, d=0.7), Hole(x(4.74), 0.95, 0.9, zspring=3.9, d=0.6), Hole(x(17.7), 0.95, 0.9, zspring=3.9, d=0.6)]
    # outside the portico (x < 0 and x > 22.44) the wall comes down to the ground
    wall_fill(Wf, 0, x(0.0), 0, GS.BASE, [], RED, None)
    wall_fill(Wf, x(22.44), Lf, 0, GS.BASE, [], RED, None)
    for (u0, u1) in ((0, x(0.0)), (x(22.44), Lf)):
        side_h = [Hole((u0 + u1) / 2, 0.5, 5.6, zspring=8.2, d=0.4)]
        wall_fill(Wf, u0, u1, GS.BASE, GS.EAVE, side_h, SALMON, None)
        reveal(Wf, side_h[0], SALMON, 0.1, glass="room", lit_p=0.5)
        archivolt(Wf, side_h[0], width=0.28)
    # inside the portico
    wall_fill(Wf, x(0.0), x(22.44), 0.9, GS.BASE, portals, SALMON, None)
    wall_fill(Wf, x(0.0), x(22.44), GS.BASE, GS.EAVE, [], SALMON, None)
    wall_fill(Wf, x(0.0), x(22.44), 0.0, 0.9, [], RED, None)
    for k, h in enumerate(portals):
        reveal(Wf, h, SALMON, 0.1, glass="room", lit_p=0.8, mullions=False)
        archivolt(Wf, h, width=0.3, proud=0.07)
        # the doors, in the lower part of each portal
        leaf_top = h.zspring - 0.35
        Wf.q("Enamel", [(h.u0 + 0.05, h.d - 0.05, h.zlo), (h.u1 - 0.05, h.d - 0.05, h.zlo), (h.u1 - 0.05, h.d - 0.05, leaf_top),
                        (h.u0 + 0.05, h.d - 0.05, leaf_top)], Wf.n, (62, 38, 28), 1.0)
        Wf.box("Enamel", h.uc - 0.03, h.uc + 0.03, h.d - 0.1, h.d - 0.05, h.zlo, leaf_top, IRON, 1.0, "F")
        for fz0, fz1 in ((h.zlo + 0.25, h.zlo + 1.6), (h.zlo + 1.9, leaf_top - 0.3)):
            for fu0, fu1 in ((h.u0 + 0.2, h.uc - 0.12), (h.uc + 0.12, h.u1 - 0.2)):
                Wf.box("Enamel", fu0, fu1, h.d - 0.1, h.d - 0.05, fz0, fz1, (50, 30, 22), 1.0, "F")
    # the rose window over the central portal
    cu, cz, rr = centre, 8.3, 0.95
    pts = [(cu + rr * math.cos(2 * math.pi * k / 20), cz + rr * math.sin(2 * math.pi * k / 20)) for k in range(21)]
    for (ua, za), (ub, zb) in zip(pts[:-1], pts[1:]):
        Wf.q("Glass", [(cu, 0.05, cz), (ua, 0.05, za), (ub, 0.05, zb)], Wf.n, GLASS, room(True))
        Wf.q("Stucco", [(ua, -0.07, za), (ub, -0.07, zb), (cu + (rr + 0.3) * (ub - cu) / rr, -0.07, cz + (rr + 0.3) * (zb - cz) / rr),
                        (cu + (rr + 0.3) * (ua - cu) / rr, -0.07, cz + (rr + 0.3) * (za - cz) / rr)], Wf.n, WHITE, 0.06)
    for ang in (0, 45, 90, 135):
        a = math.radians(ang)
        Wf.q("Enamel", [(cu - rr * math.cos(a) - 0.03 * math.sin(a), 0.0, cz - rr * math.sin(a) + 0.03 * math.cos(a)),
                        (cu + rr * math.cos(a) - 0.03 * math.sin(a), 0.0, cz + rr * math.sin(a) + 0.03 * math.cos(a)),
                        (cu + rr * math.cos(a) + 0.03 * math.sin(a), 0.0, cz + rr * math.sin(a) - 0.03 * math.cos(a)),
                        (cu - rr * math.cos(a) + 0.03 * math.sin(a), 0.0, cz - rr * math.sin(a) - 0.03 * math.cos(a))], Wf.n, IRON, 1.0)
    # the gable above the eave (mostly hidden by the towers)
    mid = Lf / 2
    Wf.q("Stucco", [(0, 0, GS.EAVE), (Lf, 0, GS.EAVE), (Lf, 0, ZE), (0, 0, ZE)], Wf.n, SALMON, 0.15)
    Wf.q("Stucco", [(-1.1, 0, ZE), (Lf + 1.1, 0, ZE), (mid, 0, RIDGE)], Wf.n, SALMON, 0.15)
    # the cornice, all round the nave (the portico's own is below)
    for lo, hi in (((NX0 - 1.1, NY0 - 1.1, GS.EAVE), (NX0, NY1 + 1.1, ZE)), ((NX1, NY0 - 1.1, GS.EAVE), (NX1 + 1.1, NY1 + 1.1, ZE)),
                   ((NX0 - 1.1, NY1, GS.EAVE), (NX1 + 1.1, NY1 + 1.1, ZE))):
        box("Enamel", lo, hi, EAVE_C, 1.0, "xXyYzZ")


def nave_roof():
    ze = ZE
    x0, x1 = NX0 - 1.1, NX1 + 1.1
    ye0, ye1 = NY0 - 0.5, NY1 + 1.1
    yr = ye1 - (XC - x0)
    # north and south slopes (trapezoids), the east hip (a triangle)
    roof_quad([(x0, ye0, ze), (x0, ye1, ze), (XC, yr, RIDGE), (XC, ye0, RIDGE)], (x0, ye0, ze), (x0, ye1, ze))
    roof_quad([(x1, ye1, ze), (x1, ye0, ze), (XC, ye0, RIDGE), (XC, yr, RIDGE)], (x1, ye1, ze), (x1, ye0, ze))
    roof_quad([(x0, ye1, ze), (x1, ye1, ze), (XC, yr, RIDGE)], (x0, ye1, ze), (x1, ye1, ze))
    # the ridge cap and the hips' caps, a little proud
    box("Terracotta", (XC - 0.18, ye0, RIDGE - 0.02), (XC + 0.18, yr, RIDGE + 0.2), jitter(TILE, 0.05), 1.0, "xXzZ")
    # the octagonal skylight on the east end
    cx, cy, rr = XC, 41.0, 1.7
    for k in range(8):
        a0, a1 = 2 * math.pi * (k + 0.5) / 8, 2 * math.pi * (k + 1.5) / 8
        p0, p1 = (cx + rr * math.cos(a0), cy + rr * math.sin(a0)), (cx + rr * math.cos(a1), cy + rr * math.sin(a1))
        zb = RIDGE - 1.0 - (yr - cy) * 0.0
        zb = ZE + (RIDGE - ZE) * (1.0 - (cy - yr) / (ye1 - yr)) - 0.3
        G.quad("Stucco", [(p0[0], p0[1], zb), (p1[0], p1[1], zb), (p1[0], p1[1], zb + 0.9), (p0[0], p0[1], zb + 0.9)],
               np.array([math.cos((a0 + a1) / 2), math.sin((a0 + a1) / 2), 0.0]), WHITE, 0.08)
        G.quad("Glass", [(p0[0], p0[1], zb + 0.9), (p1[0], p1[1], zb + 0.9), (cx, cy, zb + 1.5)], Z, GLASS, 0.96)


def portico():
    x0, x1 = 0.0, GS.W
    # the arcade's face: three arches, red below the base line, salmon above
    Wp = Wall((x0, 0.0), (0, -1))
    arches = [Hole(uc, 2.44, 0.9, zspring=6.76, d=1.0) for uc in (4.74, 11.22, 17.7)]
    wall_fill(Wp, 0, x1, 0, GS.BASE, arches, RED, None)
    wall_fill(Wp, 0, x1, GS.BASE, GS.EAVE, arches, SALMON, None, jit=0.01)
    for h in arches:
        reveal(Wp, h, SALMON, 0.1, glass=None)
        archivolt(Wp, h, width=0.36, proud=0.1, jambs=False)
        for s in (-1, 1):                                       # the impost blocks
            u = h.uc + s * h.hw
            Wp.box("Stucco", u - 0.45, u + 0.45, -0.22, 0.0, h.zspring - 0.28, h.zspring + 0.12, WHITE, 0.06, "FLRU")
    # the entablature: a white band, the dark cornice, the terrace and its balustrade
    Wp.box("Stucco", 0, x1, -0.12, 0.0, 10.1, 11.5, WHITE, 0.06, "FUD")
    Wp.box("Stucco", 0, x1, -0.2, 0.0, 11.5, GS.EAVE, WHITE, 0.06, "F")
    box("Enamel", (-0.9, -0.9, GS.EAVE), (x1 + 0.9, 5.2, ZE), EAVE_C, 1.0, "xXyYz")
    G.quad("Stucco", [(-0.9, -0.9, ZE), (x1 + 0.9, -0.9, ZE), (x1 + 0.9, 5.2, ZE), (-0.9, 5.2, ZE)], Z, (186, 116, 98), 0.3)
    # the parapet round the terrace: a solid wall with a white coping and white relief panels (as in the photographs)
    def parapet(pa, pb, out):
        (ax, ay), (bx, by) = pa, pb
        lo = [min(ax, bx), min(ay, by)]
        hi = [max(ax, bx), max(ay, by)]
        for i in (0, 1):
            if abs(hi[i] - lo[i]) < 1e-6:
                lo[i] -= 0.2
                hi[i] += 0.2
            else:
                lo[i] -= 0.2
                hi[i] += 0.2
        box("Stucco", (lo[0], lo[1], ZE), (hi[0], hi[1], ZE + 1.0), jitter(SALMON, 0.01), 0.18, "xXyYzZ")
        box("Stucco", (lo[0] - 0.07, lo[1] - 0.07, ZE + 1.0), (hi[0] + 0.07, hi[1] + 0.07, ZE + 1.14), WHITE, 0.06, "xXyYzZ")
        L = math.hypot(bx - ax, by - ay)
        n = max(1, int(L / 2.1))
        d = np.array([(bx - ax) / L, (by - ay) / L])
        for k in range(n):
            c = np.array([ax, ay]) + d * (L * (k + 0.5) / n)
            half = min(0.75, L / n / 2 - 0.2)
            p0, p1 = c - d * half, c + d * half
            shift = np.array(out) * 0.22
            for (z0, z1) in ((ZE + 0.2, ZE + 0.82),):
                box("Stucco", (min(p0[0], p1[0]) + shift[0] - (0.03 if out[0] == 0 else 0), min(p0[1], p1[1]) + shift[1] - (0.03 if out[1] == 0 else 0), z0),
                    (max(p0[0], p1[0]) + shift[0] + (0.03 if out[0] == 0 else 0.0), max(p0[1], p1[1]) + shift[1] + (0.03 if out[1] == 0 else 0.0), z1), WHITE, 0.06,
                    "xXyYzZ")
    parapet((-0.45, -0.45), (x1 + 0.45, -0.45), (0, -1))
    parapet((-0.45, -0.45), (-0.45, 5.0), (-1, 0))
    parapet((x1 + 0.45, -0.45), (x1 + 0.45, 5.0), (1, 0))
    # the arcade's depth, the ceiling and the floor
    G.quad("Stucco", [(0, 0, 10.0), (x1, 0, 10.0), (x1, 5.2, 10.0), (0, 5.2, 10.0)], -Z, (236, 226, 208), 0.2)
    G.quad("Ground", [(0, 0, 0.9), (x1, 0, 0.9), (x1, 5.2, 0.9), (0, 5.2, 0.9)], Z, (216, 208, 196), 0.45)
    # the sides: one arch each, the same height as the front's
    for north in (True, False):
        W = Wall((0.0, 5.2), (-1, 0)) if north else Wall((x1, 0.0), (1, 0))
        h = Hole(2.6, 1.8, 0.9, zspring=7.4, d=1.0)
        wall_fill(W, 0, 5.2, 0, GS.BASE, [h], RED, None)
        wall_fill(W, 0, 5.2, GS.BASE, GS.EAVE, [h], SALMON, None)
        reveal(W, h, SALMON, 0.1, glass=None)
        archivolt(W, h, width=0.34, proud=0.1, jambs=False)
        W.box("Stucco", 0, 5.2, -0.12, 0.0, 10.1, 11.5, WHITE, 0.06, "FUD")
    # the supports: round white columns before the two inner piers, on plinths
    for cx in (7.98, 14.46):
        box("Stucco", (cx - 0.55, -1.05, 0.9), (cx + 0.55, 0.05, 1.45), WHITE, 0.06, "xXyYzZ")
        prism("Stucco", cx, -0.5, 0.44, 1.45, 6.5, WHITE, 0.06, n=16, taper=0.1)
        box("Stucco", (cx - 0.62, -1.12, 6.5), (cx + 0.62, 0.12, 6.95), WHITE, 0.06, "xXyYzZ")
    # steps across the front: red risers, pale treads, five of them
    for s in range(5):
        y_out = -0.36 * (5 - s)
        z_top = 0.9 - 0.18 * (5 - s - 1) - 0.18 * 0
        z_bot = z_top - 0.18
        z_top = 0.18 * (s + 1)
        z_bot = 0.18 * s
        for xa, xb in ((2.3, 20.14),):
            G.quad("Stucco", [(xa, y_out, z_bot), (xb, y_out, z_bot), (xb, y_out, z_top), (xa, y_out, z_top)], np.array([0.0, -1.0, 0.0]), RED, 0.15)
            G.quad("Ground", [(xa, y_out, z_top), (xb, y_out, z_top), (xb, y_out + 0.36, z_top), (xa, y_out + 0.36, z_top)], Z, (214, 208, 198), 0.45)
    # the front's plinth: the sloping stair to the floor level (0.9 m)
    for xa, xb in ((2.3, 20.14),):
        for s in range(5):
            pass


def corner_tower(x0, x1, y0=5.05, y1=10.8):
    """A corner tower: shaft, belfry with paired arches, a row of lattice slits, the cornice and the tile hip."""
    z0, z1, z2, z3 = GS.EAVE, 17.4, 21.0, 22.3
    faces = face_walls(x0, x1, y0, y1)
    for name, (W, L) in faces.items():
        wall_fill(W, 0, L, z0, z1, [], SALMON, None)
        W.box("Stucco", 0, L, -0.1, 0.0, z1 - 0.25, z1, WHITE, 0.06, "FUD")
        arches = [Hole(L * 0.30, 0.55, 18.1, zspring=19.5, d=1.1), Hole(L * 0.70, 0.55, 18.1, zspring=19.5, d=1.1)]
        slits = [Hole(L * (0.2 + 0.15 * k), 0.2, 21.4, 22.0, d=0.3) for k in range(5)]
        wall_fill(W, 0, L, z1, z3, arches + slits, SALMON if name != "W" else SALMON, None)
        for h in arches:
            reveal(W, h, SALMON, 0.1, glass=None)
            archivolt(W, h, width=0.24, proud=0.06, jambs=False, keystone=False)
            W.q("Enamel", [(h.u0, 1.15, h.zlo), (h.u1, 1.15, h.zlo), (h.u1, 1.15, h.zspring), (h.u0, 1.15, h.zspring)], W.n, (26, 22, 22), 1.0)
        W.box("Stucco", L * 0.5 - 0.1, L * 0.5 + 0.1, -0.1, 0.9, 18.1, 19.6, WHITE, 0.06, "FLR")                 # the mullion
        for h in slits:
            reveal(W, h, SALMON, 0.1, glass=0.97, mullions=False)
        W.box("Stucco", 0, L, -0.14, 0.0, z2 - 0.1, z2 + 0.15, WHITE, 0.06, "FUD")
        # the cornice
    box("Enamel", (x0 - 0.5, y0 - 0.5, z3), (x1 + 0.5, y1 + 0.5, z3 + 0.55), EAVE_C, 1.0, "xXyYzZ")
    # the tile hip: a pyramid
    zb, za = z3 + 0.55, z3 + 4.0
    c = ((x0 + x1) / 2, (y0 + y1) / 2)
    cs = [(x0 - 0.9, y0 - 0.9), (x1 + 0.9, y0 - 0.9), (x1 + 0.9, y1 + 0.9), (x0 - 0.9, y1 + 0.9)]
    for k in range(4):
        a, b = cs[k], cs[(k + 1) % 4]
        roof_quad([(a[0], a[1], zb), (b[0], b[1], zb), (c[0], c[1], za)], (a[0], a[1], zb), (b[0], b[1], zb))
    box("Bronze", (c[0] - 0.06, c[1] - 0.06, za), (c[0] + 0.06, c[1] + 0.06, za + 1.0), (200, 200, 196), 1.0, "xXyYzZ")


def clock_disc(W, cu, cz, rr):
    n = 28
    for k in range(n):
        a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        pa = (cu + rr * math.cos(a0), cz + rr * math.sin(a0))
        pb = (cu + rr * math.cos(a1), cz + rr * math.sin(a1))
        W.q("Enamel", [(cu, -0.05, cz), (pa[0], -0.05, pa[1]), (pb[0], -0.05, pb[1])], W.n, (28, 26, 28), 1.0)
        W.q("Stucco", [(pa[0], -0.1, pa[1]), (pb[0], -0.1, pb[1]), (cu + (rr + 0.18) * math.cos(a1), -0.1, cz + (rr + 0.18) * math.sin(a1)),
                       (cu + (rr + 0.18) * math.cos(a0), -0.1, cz + (rr + 0.18) * math.sin(a0))], W.n, WHITE, 0.06)
    for ang, ln in ((100, 0.62 * rr), (-20, 0.85 * rr)):
        a = math.radians(ang)
        W.q("Bronze", [(cu - 0.03 * math.sin(a), -0.09, cz + 0.03 * math.cos(a)), (cu + ln * math.cos(a) - 0.03 * math.sin(a), -0.09, cz + ln * math.sin(a) + 0.03 * math.cos(a)),
                       (cu + ln * math.cos(a) + 0.03 * math.sin(a), -0.09, cz + ln * math.sin(a) - 0.03 * math.cos(a)), (cu + 0.03 * math.sin(a), -0.09, cz - 0.03 * math.cos(a))],
            W.n, BRASS, 1.0)
    for k in range(12):
        a = 2 * math.pi * k / 12
        c0, s0 = math.cos(a), math.sin(a)
        W.q("Bronze", [(cu + 0.82 * rr * c0 - 0.025, -0.09, cz + 0.82 * rr * s0 - 0.025), (cu + 0.9 * rr * c0 + 0.025, -0.09, cz + 0.9 * rr * s0 - 0.025),
                       (cu + 0.9 * rr * c0 + 0.025, -0.09, cz + 0.9 * rr * s0 + 0.025), (cu + 0.82 * rr * c0 - 0.025, -0.09, cz + 0.82 * rr * s0 + 0.025)], W.n, BRASS, 1.0)


def central_tower():
    xa, xb, ya, yb = 7.9, 14.05, 5.05, 11.35
    # stage 1: the base with its three little windows
    faces = face_walls(xa, xb, ya, yb)
    for name, (W, L) in faces.items():
        holes = []
        if name == "W":
            holes = [Hole(L / 2 + k * 1.25, 0.34, 14.9, 16.9, d=0.5) for k in (-1, 0, 1)]
        wall_fill(W, 0, L, GS.EAVE, 18.3, holes, SALMON, None)
        for h in holes:
            reveal(W, h, SALMON, 0.1, glass="room", lit_p=0.5)
            archivolt(W, h, width=0.18, proud=0.05)
        for u in (0, L - 0.45):
            W.box("Stucco", u, u + 0.45, -0.1, 0.0, GS.EAVE, 18.3, WHITE, 0.06, "FLR")
        W.box("Stucco", 0, L, -0.14, 0.0, 18.0, 18.3, WHITE, 0.06, "FUD")
    # a white cartouche panel on the west face
    Wp = faces["W"][0]
    Wp.box("Stucco", 1.1, 5.05, -0.08, 0.0, 13.6, 14.3, WHITE, 0.06, "FUD")
    # stage 2: the belfry, three open arches on every face, a dark void behind
    for name, (W, L) in faces.items():
        arches = [Hole(L / 2 + k * 1.9, 0.6, 19.6, zspring=21.3, d=1.05) for k in (-1, 0, 1)]
        wall_fill(W, 0, L, 18.3, 23.6, arches, SALMON, None)
        for h in arches:
            reveal(W, h, SALMON, 0.1, glass=None)
            archivolt(W, h, width=0.22, proud=0.06, jambs=False, keystone=False)
            W.q("Enamel", [(h.u0, 1.15, h.zlo), (h.u1, 1.15, h.zlo), (h.u1, 1.15, h.zspring), (h.u0, 1.15, h.zspring)], W.n, (26, 22, 22), 1.0)
        for k in (-0.5, 0.5):
            W.box("Stucco", L / 2 + k * 1.9 - 0.09, L / 2 + k * 1.9 + 0.09, -0.05, 0.9, 19.6, 21.3, WHITE, 0.06, "FLR")
        for u in (0, L - 0.45):
            W.box("Stucco", u, u + 0.45, -0.1, 0.0, 18.3, 23.6, WHITE, 0.06, "FLR")
    box("Enamel", (xa - 0.5, ya - 0.5, 23.6), (xb + 0.5, yb + 0.5, 24.2), EAVE_C, 1.0, "xXyYzZ")
    # stage 3: the clock stage, narrower
    xa3, xb3, ya3, yb3 = 8.55, 13.4, 5.9, 10.65
    faces3 = face_walls(xa3, xb3, ya3, yb3)
    for name, (W, L) in faces3.items():
        holes = [] if name == "W" else [Hole(L / 2, 0.5, 26.4, zspring=28.3, d=0.9)]
        wall_fill(W, 0, L, 24.2, 31.6, holes, SALMON, None)
        for h in holes:
            reveal(W, h, SALMON, 0.1, glass=None)
            W.q("Enamel", [(h.u0, 1.0, h.zlo), (h.u1, 1.0, h.zlo), (h.u1, 1.0, h.zspring), (h.u0, 1.0, h.zspring)], W.n, (26, 22, 22), 1.0)
            archivolt(W, h, width=0.22, proud=0.06, jambs=False, keystone=False)
        for u in (0, L - 0.35):
            W.box("Stucco", u, u + 0.35, -0.1, 0.0, 24.2, 31.6, WHITE, 0.06, "FLR")
    clock_disc(faces3["W"][0], faces3["W"][1] / 2, 28.3, 1.1)
    box("Enamel", (xa3 - 0.45, ya3 - 0.45, 31.6), (xb3 + 0.45, yb3 + 0.45, 32.2), EAVE_C, 1.0, "xXyYzZ")
    # stage 4: the lantern, then the pyramid roof and the cross
    xa4, xb4, ya4, yb4 = 9.3, 12.65, 6.6, 9.95
    for name, (W, L) in face_walls(xa4, xb4, ya4, yb4).items():
        h = Hole(L / 2, 0.5, 33.0, zspring=35.2, d=0.8)
        wall_fill(W, 0, L, 32.2, 37.2, [h], SALMON, None)
        reveal(W, h, SALMON, 0.1, glass=None)
        W.q("Enamel", [(h.u0, 0.9, h.zlo), (h.u1, 0.9, h.zlo), (h.u1, 0.9, h.zspring), (h.u0, 0.9, h.zspring)], W.n, (26, 22, 22), 1.0)
        archivolt(W, h, width=0.2, proud=0.05, jambs=False, keystone=False)
    box("Enamel", (xa4 - 0.4, ya4 - 0.4, 37.2), (xb4 + 0.4, yb4 + 0.4, 37.75), EAVE_C, 1.0, "xXyYzZ")
    zb, za = 37.75, 40.3
    c = ((xa4 + xb4) / 2, (ya4 + yb4) / 2)
    cs = [(xa4 - 0.6, ya4 - 0.6), (xb4 + 0.6, ya4 - 0.6), (xb4 + 0.6, yb4 + 0.6), (xa4 - 0.6, yb4 + 0.6)]
    for k in range(4):
        a, b = cs[k], cs[(k + 1) % 4]
        roof_quad([(a[0], a[1], zb), (b[0], b[1], zb), (c[0], c[1], za)], (a[0], a[1], zb), (b[0], b[1], zb))
    box("Stucco", (c[0] - 0.11, c[1] - 0.11, za), (c[0] + 0.11, c[1] + 0.11, GS.CROSS_TOP), WHITE, 0.06, "xXyYzZ")
    box("Stucco", (c[0] - 0.11, c[1] - 0.7, 41.9), (c[0] + 0.11, c[1] + 0.7, 42.2), WHITE, 0.06, "xXyYzZ")


# --- The rectory (three storeys, a gable to NE 2nd Street, a hip to the south) -----------------------
RX0, RX1, RY0, RY1 = GS.RECTORY
R_EAVE, R_TOP, R_RIDGE = 11.4, 11.95, 14.9


def window_set(W, holes, colour=SALMON, trim=True, lit_p=0.5, glass="room"):
    for h in holes:
        reveal(W, h, colour, 0.1, glass=glass, lit_p=lit_p)
        if trim:
            archivolt(W, h, width=0.22, proud=0.06, keystone=h.zspring is not None and h.hw > 0.5)
            W.box("Stucco", h.u0 - 0.2, h.u1 + 0.2, -0.1, 0.0, h.zlo - 0.22, h.zlo - 0.02, WHITE, 0.06, "FUD")


def rectory():
    faces = face_walls(RX0, RX1, RY0, RY1)
    # the north gable, to NE 2nd Street: a door with its gate and two lanterns, windows over it
    W, L = faces["N"]
    c = L / 2
    door = Hole(c, 0.85, 0.0, zspring=2.45, d=0.7)
    side = [Hole(c + s * 3.1, 0.55, 1.4, zspring=2.9, d=0.45) for s in (-1, 1)]
    f2 = [Hole(c + k * 2.9, 0.62, 4.6, zspring=6.4, d=0.5) for k in (-1, 0, 1)]
    f3 = [Hole(c + k * 2.9, 0.55, 8.2, zspring=9.8, d=0.45) for k in (-1, 0, 1)]
    holes = [door] + side + f2 + f3
    wall_fill(W, 0, L, 0, 1.2, [door], RED, None)
    wall_fill(W, 0, L, 1.2, R_TOP, holes, SALMON, None, jit=0.015)
    window_set(W, side + f2 + f3)
    reveal(W, door, SALMON, 0.1, glass=None)
    archivolt(W, door, width=0.3, proud=0.08)
    # the door and its iron gate
    W.q("Enamel", [(door.u0, 0.65, 0), (door.u1, 0.65, 0), (door.u1, 0.65, door.zspring), (door.u0, 0.65, door.zspring)], W.n, (60, 38, 28), 0.7)
    for k in range(9):
        u = door.u0 + 0.1 + k * (2 * door.hw - 0.2) / 8
        W.box("Enamel", u - 0.018, u + 0.018, 0.12, 0.17, 0.0, door.zspring + math.sqrt(max(0.0, door.hw ** 2 - (u - door.uc) ** 2)) - 0.1, IRON, 0.4, "FLR")
    W.box("Enamel", door.u0, door.u1, 0.12, 0.17, 1.0, 1.06, IRON, 0.4, "FUD")
    # the sign panel and the lanterns by the door
    W.box("Stucco", c - 1.3, c + 1.3, -0.07, 0.0, 3.6, 4.15, WHITE, 0.06, "FUDLR")
    for s in (-1, 1):
        u = c + s * 1.35
        W.box("Bronze", u - 0.09, u + 0.09, -0.3, -0.12, 2.5, 3.05, BRASS, 0.4, "FLRUD")
        W.box("Bronze", u - 0.03, u + 0.03, -0.12, 0.0, 2.7, 2.78, BRASS, 0.4, "F")
    # the balcony rail across the middle window of the second storey
    W.box("Stucco", c - 0.9, c + 0.9, -0.55, 0.0, 4.2, 4.45, WHITE, 0.06, "FLRUD")
    for k in range(9):
        u = c - 0.8 + k * 0.2
        W.box("Enamel", u - 0.02, u + 0.02, -0.5, -0.47, 4.45, 5.4, IRON, 0.4, "FLR")
    W.box("Enamel", c - 0.9, c + 0.9, -0.52, -0.46, 5.4, 5.48, IRON, 0.4, "FUD")
    # string courses between the storeys and the gable's moulding
    for z in (3.9, 7.7):
        W.box("Stucco", 0, L, -0.13, 0.0, z, z + 0.22, WHITE, 0.06, "FUD")
    # the gable above, with its three little arches
    zb0 = R_TOP + (R_RIDGE - R_TOP) * 0.9 / 5.65
    gh = [Hole(c + k * 1.3, 0.38, zb0 + 0.25, zspring=zb0 + 1.05, d=0.4) for k in (-1, 0, 1)]
    W.q("Stucco", [(0, 0, zb0), (L, 0, zb0), (L, 0, R_TOP), (0, 0, R_TOP)], W.n, SALMON, stain_fn())
    # the triangle with the three arches cut out as a strip fill: left, between, right
    apex = R_RIDGE
    W.q("Stucco", [(0, 0, zb0), (L, 0, zb0), (c, 0, apex)], W.n, SALMON, stain_fn(0.12))
    # (the arches are drawn as dark insets on the triangle)
    for h in gh:
        W.q("Enamel", [(h.u0, -0.04, h.zlo), (h.u1, -0.04, h.zlo), (h.u1, -0.04, h.zspring), (h.u0, -0.04, h.zspring)], W.n, (44, 28, 24), 0.7)
        for ua, ub in zip(h.breaks()[:-1], h.breaks()[1:]):
            W.q("Enamel", [(ua, -0.04, h.top(ua)), (ub, -0.04, h.top(ub)), (h.uc, -0.04, h.zspring)], W.n, (44, 28, 24), 0.7)
        archivolt(W, Hole(h.uc, h.hw, h.zlo, zspring=h.zspring, d=0.0), width=0.14, proud=0.07, jambs=True, keystone=False)
    # the other three faces: windows by storey
    for name in ("W", "E", "S"):
        W, L = faces[name]
        n_cols = max(2, int(L // 3.0))
        pitch = L / n_cols
        holes = []
        for k in range(n_cols):
            u = pitch * (k + 0.5)
            holes += [Hole(u, 0.5, 1.4, zspring=3.0, d=0.45), Hole(u, 0.6, 4.6, zspring=6.5, d=0.5), Hole(u, 0.55, 8.2, zspring=9.8, d=0.45)]
        wall_fill(W, 0, L, 0, 1.2, [], RED, None)
        wall_fill(W, 0, L, 1.2, R_TOP, holes, SALMON, None, jit=0.015)
        window_set(W, holes, lit_p=0.45)
        for z in (3.9, 7.7):
            W.box("Stucco", 0, L, -0.13, 0.0, z, z + 0.22, WHITE, 0.06, "FUD")
        if name == "S":
            W.box("Stucco", 0, L, -0.13, 0.0, 1.2, 1.4, WHITE, 0.06, "FUD")
    # the cornice all round and the roof: a N-S ridge, gabled at the north, hipped at the south
    box("Enamel", (RX0 - 0.9, RY0 - 0.9, R_EAVE), (RX1 + 0.9, RY1 + 0.9, R_TOP), EAVE_C, 0.6, "xXyYz")
    xn, xs = RX0 - 0.9, RX1 + 0.9
    yw, ye, yc = RY0 - 0.9, RY1 + 0.9, (RY0 + RY1) / 2
    xh = xs - (yc - yw)
    roof_quad([(xn, yw, R_TOP), (xs, yw, R_TOP), (xh, yc, R_RIDGE), (xn, yc, R_RIDGE)], (xn, yw, R_TOP), (xs, yw, R_TOP))
    roof_quad([(xs, ye, R_TOP), (xn, ye, R_TOP), (xn, yc, R_RIDGE), (xh, yc, R_RIDGE)], (xs, ye, R_TOP), (xn, ye, R_TOP))
    roof_quad([(xs, yw, R_TOP), (xs, ye, R_TOP), (xh, yc, R_RIDGE)], (xs, yw, R_TOP), (xs, ye, R_TOP))
    box("Terracotta", (xn, yc - 0.18, R_RIDGE - 0.02), (xh, yc + 0.18, R_RIDGE + 0.2), jitter(TILE, 0.05), 1.0, "xXyYzZ")
    # the gable's raking board
    for s in (-1, 1):
        G.quad("Enamel", [(xn, yc + s * (yc - yw), R_TOP), (xn, yc, R_RIDGE), (xn, yc, R_RIDGE + 0.2), (xn, yc + s * (yc - yw), R_TOP + 0.2)], np.array([-1.0, 0, 0]), EAVE_C, 0.6)
    # a chimney, a stack on the ridge near the middle
    box("Stucco", (9.0, yc - 0.5, R_RIDGE - 0.8), (10.0, yc + 0.5, R_RIDGE + 1.8), SALMON, 0.3, "xXyYzZ")
    box("Enamel", (8.85, yc - 0.65, R_RIDGE + 1.8), (10.15, yc + 0.65, R_RIDGE + 2.0), EAVE_C, 0.6, "xXyYzZ")


# --- The roof's small parts: dormers on the nave -------------------------------------------------
def dormers():
    """Four small gabled dormers, two on each long slope (the Earth nadir shows them near the ends)."""
    x0 = NX0 - 1.1
    run = XC - x0
    slope = (RIDGE - ZE) / run
    for north in (True, False):
        for y in (14.0, 34.0):
            xw = 2.2                                   # distance in from the eave to the dormer's face
            if north:
                xf = x0 + xw
            else:
                xf = NX1 + 1.1 - xw
            zb = ZE + slope * xw
            sgn = -1 if north else 1
            # the little room: a box with a window, a gabled roof sloping both ways
            hw = 0.8
            W = Wall((xf, y), (sgn, 0))
            W.box("Stucco", -hw, hw, 0.0, 1.4, zb, zb + 1.9, SALMON, 0.2, "F")
            h = Hole(0.0, 0.42, zb + 0.35, zspring=zb + 1.1, d=0.3)
            W.q("Glass", [(h.u0, 0.3, h.zlo), (h.u1, 0.3, h.zlo), (h.u1, 0.3, h.zspring), (h.u0, 0.3, h.zspring)], W.n, GLASS, room(True))
            for ua, ub in zip(h.breaks()[:-1], h.breaks()[1:]):
                W.q("Glass", [(ua, 0.3, h.top(ua)), (ub, 0.3, h.top(ub)), (h.uc, 0.3, h.zspring)], W.n, GLASS, room(True))
            W.box("Stucco", -hw, -hw + 0.08, -0.02, 1.4, zb, zb + 1.9, SALMON, 0.2, "LR")
            W.box("Stucco", hw - 0.08, hw, -0.02, 1.4, zb, zb + 1.9, SALMON, 0.2, "LR")
            # gabled roof back to the main roof
            zt = zb + 1.9
            for sgn2 in (-1, 1):
                a = W.p(sgn2 * (hw + 0.2), -0.15, zt - 0.1)
                b = W.p(sgn2 * (hw + 0.2), 1.6, zt - 0.1)
                top_a = W.p(0.0, -0.15, zt + 0.55)
                top_b = W.p(0.0, 1.6, zt + 0.55)
                roof_quad([a, b, top_b, top_a], a, b)
            front = [W.p(-hw - 0.2, -0.15, zt - 0.1), W.p(hw + 0.2, -0.15, zt - 0.1), W.p(0.0, -0.15, zt + 0.55)]
            G.quad("Stucco", front, W.n, SALMON, 0.2)


# --- The ground ----------------------------------------------------------------------------------
GROUND_CONCRETE, GROUND_PAVERS, GROUND_LAWN, GROUND_MULCH = 0.45, 0.25, 0.05, 0.95


def ground_quad(x0, y0, x1, y1, z, alpha, colour=(205, 200, 190)):
    G.quad("Ground", [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], Z, colour, alpha)


def ground():
    """The sidewalks round the block (NE 1st Avenue in front, NE 2nd Street along the north side), the
    apron of pavers before the steps, a strip of lawn and hedge, the south alley."""
    SW = 4.5
    ground_quad(-12.0, -SW, 33.0, 0.0, 0.02, GROUND_CONCRETE)                        # the avenue's sidewalk
    ground_quad(-3.5 - SW, -SW, -3.5, 68.0, 0.02, GROUND_CONCRETE)                   # NE 2nd Street's
    ground_quad(25.45, -SW, 33.0, 68.0, 0.02, GROUND_CONCRETE)                       # south: the alley and the sidewalk
    ground_quad(-3.5, 59.4, 25.45, 68.0, 0.02, GROUND_CONCRETE)
    ground_quad(2.0, -2.4, 20.5, -1.8, 0.02, GROUND_PAVERS, (206, 196, 180))
    ground_quad(-3.5, -1.8, 2.0, 0.0, 0.03, GROUND_LAWN, (120, 140, 90))
    ground_quad(20.5, -1.8, 25.45, 0.0, 0.03, GROUND_LAWN, (120, 140, 90))
    # low hedges along the portico's flanks and the front of the towers
    for (xa, xb) in ((-3.5, 1.9), (20.55, 25.45)):
        box("Enamel", (xa, -1.7, 0.03), (xb, -0.7, 0.75), (52, 84, 44), 0.95, "xXyYzZ")
    # the steps' side cheeks
    for xa, xb in ((2.1, 2.3), (20.14, 20.34)):
        box("Stucco", (xa, -1.8, 0.0), (xb, 0.0, 0.95), WHITE, 0.2, "xXyYzZ")
    # the footing: the church stands on a plinth 0.15 m proud
    # the rectory's front steps
    box("Stucco", (-2.2 - 1.2, 53.2, 0.0), (-2.2, 56.1, 0.28), WHITE, 0.2, "xyYzZ")


# --- The whole -----------------------------------------------------------------------------------
def model():
    nave_side(True)
    nave_side(False)
    nave_ends()
    nave_roof()
    portico()
    corner_tower(NX0, NX0 + 6.2)
    corner_tower(NX1 - 6.2, NX1)
    central_tower()
    rectory()
    dormers()
    ground()
    print("TRIANGLES", G.tris(), {k: len(v[0]) // 3 for k, v in G.d.items()})


# --- The game's data ---------------------------------------------------------------------------
def export(data):
    os.makedirs(os.path.join(HERE, "models"), exist_ok=True)
    np.savez_compressed(GS.GEOMETRY, **{kind + s: v.astype(np.float32)
                                       for kind, arrays in data.items() for s, v in zip(("_P", "_N", "_C", "_U"), arrays)})
    print("GEOMETRY", {k: len(v[0]) // 3 for k, v in data.items()}, "total", sum(len(v[0]) // 3 for v in data.values()))


# --- Pictures of that data ---------------------------------------------------------------------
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


GROUND_TEX = os.path.join(PROJECT, "Tools", "textures", "ground")


def preview_material(kind, night):
    g = Nodes(kind)
    b = g.bsdf
    col = g.new("ShaderNodeAttribute", attribute_name="col")
    colour, alpha = col.outputs["Color"], col.outputs["Alpha"]
    b.inputs["Roughness"].default_value = {"Stucco": 0.85, "Ground": 0.9, "Leaf": 0.7}.get(kind, 0.55)
    base = colour
    if kind == "Stucco":
        noise = g.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 11.0
        noise.inputs["Detail"].default_value = 7.0
        mixn = g.mix(0.32, colour, noise.outputs["Color"], "MULTIPLY")
        # grime: darker, browner where the vertex alpha (the stain) is high
        grime = g.mix(g.math("MULTIPLY", g.math("MINIMUM", alpha, 0.5), 1.1), mixn, (0.30, 0.25, 0.20, 1.0)) if False else mixn
        dirt = g.new("ShaderNodeRGB")
        dirt.outputs[0].default_value = (0.38, 0.31, 0.26, 1)
        base = g.mix(g.math("MULTIPLY", g.math("MINIMUM", alpha, 0.5), 0.9), mixn, dirt.outputs[0])
        bump = g.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.25
        bump.inputs["Distance"].default_value = 0.01
        g.link(noise.outputs["Fac"], bump.inputs["Height"])
        g.link(bump.outputs[0], b.inputs["Normal"])
    elif kind == "Terracotta":
        tile = g.image(os.path.join(TEX, "tile_c.png"), vector=scaled_uv(g, 1.2, 1.25))
        base = g.times(colour, tile.outputs["Color"])
        g.link(g.normal(os.path.join(TEX, "tile_n.png"), 1.0, 1.0, vector=scaled_uv(g, 1.2, 1.25)), b.inputs["Normal"])
        g.link(tile.outputs["Alpha"], b.inputs["Roughness"])
    elif kind == "Ground":
        c = g.image(os.path.join(GROUND_TEX, "T_Walk_C.png"), per=2.0)
        base = g.times(colour, c.outputs["Color"])
        g.link(g.normal(os.path.join(GROUND_TEX, "T_Walk_N.png"), 2.0, 1.0), b.inputs["Normal"])
        g.link(c.outputs["Alpha"], b.inputs["Roughness"])
    elif kind == "Enamel":
        g.link(alpha, b.inputs["Roughness"])
    elif kind == "Bronze":
        b.inputs["Metallic"].default_value = 0.6
        b.inputs["Roughness"].default_value = 0.35
    elif kind == "Glass":
        # the game's Glass: a dark room behind, a lit room by the vertex alpha at night
        b.inputs["Roughness"].default_value = 0.08
        dark = g.new("ShaderNodeRGB")
        dark.outputs[0].default_value = (0.03, 0.035, 0.04, 1)
        base = g.mix(0.6, g.times(colour, 0.3), dark.outputs[0])
        if night:
            frac = g.math("FRACT", g.math("MULTIPLY_ADD", alpha, 7.31, 0.17))
            on = g.math("GREATER_THAN", frac, 0.45)
            warm = g.new("ShaderNodeRGB")
            warm.outputs[0].default_value = (1.0, 0.55, 0.24, 1)
            cool = g.new("ShaderNodeRGB")
            cool.outputs[0].default_value = (1.0, 0.78, 0.5, 1)
            pick = g.math("GREATER_THAN", g.math("FRACT", g.math("MULTIPLY", alpha, 13.7)), 0.6)
            mx = g.new("ShaderNodeMix", data_type="RGBA")
            g.link(pick, mx.inputs[0])
            g.link(warm.outputs[0], mx.inputs[6])
            g.link(cool.outputs[0], mx.inputs[7])
            g.link(mx.outputs[2], b.inputs["Emission Color"])
            g.link(g.math("MULTIPLY", on, 1.6), b.inputs["Emission Strength"])
    g.link(base, b.inputs["Base Color"])
    return g.m


def new_object(name, verts, faces, c, rough=0.9):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (c, c, c, 1)
    m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = rough
    me.materials.append(m)
    return o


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
    # the streets round it and the neighbours
    asphalt = 0.045
    for name, (x0, y0, x1, y1), c in (("ground", (-300, -300, 300, 300), 0.18),
                                      ("avenue", (-300, -22.5, 300, -4.5), asphalt),
                                      ("second", (-27.0, -22.5, -8.0, 300), asphalt),
                                      ("alley", (25.45, 62.0, 30.0, 300), asphalt)):
        new_object(name, [(x0, y0, -0.03), (x1, y0, -0.03), (x1, y1, -0.03), (x0, y1, -0.03)], [(0, 1, 2, 3)], c)
    # the neighbours: the 15 m block south of it across the street, the buildings north of NE 2nd Street
    for name, lo, hi, c in (("south", (30.0, 0.0, 0.0), (46.0, 44.0, 15.0), 0.24),
                            ("northA", (-70.0, -10.0, 0.0), (-36.0, 20.0, 17.0), 0.2),
                            ("northB", (-70.0, 30.0, 0.0), (-36.0, 70.0, 12.0), 0.26)):
        x0, y0, z0 = lo
        x1, y1, z1 = hi
        v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        new_object(name, v, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], c)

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
        sky.sun_elevation = math.radians(38)
        sky.sun_rotation = math.radians(150)
        sky.sun_disc = False
        nt.links.new(sky.outputs[0], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 1.0
        d = bpy.data.lights.new("sun", "SUN")
        d.energy, d.color, d.angle = 2.8, (1.0, 0.95, 0.86), math.radians(0.53)
        o = bpy.data.objects.new("sun", d)
        scene.collection.objects.link(o)
        # the sun to the south-west, about 38 degrees up (+x is south, +y east)
        o.rotation_euler = (-Vector((0.45, -0.62, 0.62))).to_track_quat("-Z", "Y").to_euler()
    else:
        bg.inputs["Color"].default_value = (0.010, 0.014, 0.040, 1)
        bg.inputs["Strength"].default_value = 1.0
        for L in GS.lights():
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
                d.shadow_soft_size = 0.15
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


def earth_view(target, dist, heading, tilt, fov=35.0, size=(1401, 681)):
    """Google Earth's camera (target in the frame, range, compass heading, tilt from straight down).
    The frame's +x is south and +y east."""
    t, h = math.radians(tilt), math.radians(heading)
    e, n = math.sin(h), math.cos(h)
    look = Vector((-n * math.sin(t), e * math.sin(t), -math.cos(t)))
    eye = Vector(target) - look * dist
    return eye, Vector(target), fov, size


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
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = -0.9
    scene.render.filepath = os.path.join(SHOTS, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", scene.render.filepath)


MID = (11.0, 26.0, 16.0)
VIEWS = {
    "day": ((6.0, -92.0, 6.0), (11.0, 5.0, 20.5), 40, (1200, 1500)),
    "street": ((-15.0, -26.0, 1.7), (11.0, 4.0, 13.0), 64, (1400, 1100)),
    "front": ((11.0, -38.0, 1.7), (11.0, 5.0, 14.0), 62, (1400, 1100)),
    "north": ((-31.0, 28.0, 2.5), (0.0, 28.0, 9.0), 70, (1600, 900)),
    "northcorner": ((-25.0, -14.0, 1.7), (-2.0, 12.0, 8.0), 66, (1400, 1100)),
    "rectory": ((-24.0, 66.0, 1.7), (-2.0, 54.0, 7.0), 60, (1400, 1100)),
    "aerial": ((-85.0, -85.0, 85.0), (10.0, 28.0, 8.0), 34, (1600, 1000)),
    "nadir": earth_view((11.0, 30.0, 20.0), 160, 0, 0),
    "earthN": earth_view((11.0, 25.0, 20.0), 100, 180, 72, size=(1401, 681)),
    "earthW": earth_view((11.0, 20.0, 20.0), 100, 90, 72, size=(1401, 681)),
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
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SHOTS, "gesu.blend"))


main()
